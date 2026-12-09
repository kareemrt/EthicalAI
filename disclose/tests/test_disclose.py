"""Run with:  python -m unittest discover -s tests"""
from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "examples"))

import make_samples  # noqa: E402
from disclose import containers, scan_file, signals, xmp  # noqa: E402
from disclose.cli import main  # noqa: E402

SAMPLES = make_samples.build()


def verdict(data: bytes) -> signals.Finding:
    return signals.inspect("x", containers.read(data))


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = main(list(argv))
    return code, out.getvalue()


class Verdicts(unittest.TestCase):
    EXPECTED = {
        "sd_render.png": signals.UNLABELLED,
        "sd_render.labelled.png": signals.LABELLED,
        "comfy_poster.png": signals.UNLABELLED,
        "campaign_hero.jpg": signals.LABELLED,
        "newsroom_photo.jpg": signals.NOT_AI,
        "retouched_portrait.jpg": signals.CONFLICT,
        "screenshot.png": signals.NO_SIGNAL,
    }

    def test_every_sample(self):
        for name, expected in self.EXPECTED.items():
            with self.subTest(name):
                self.assertEqual(verdict(SAMPLES[name]).verdict, expected)

    def test_c2pa_manifest_detected_and_source_type_read_from_it(self):
        f = verdict(SAMPLES["campaign_hero.jpg"])
        self.assertTrue(f.c2pa)
        self.assertEqual(f.source_type, "trainedAlgorithmicMedia")

    def test_generator_named_in_exif(self):
        f = verdict(make_samples.jpeg(make_samples.exif(Software="Midjourney v6")))
        self.assertEqual((f.verdict, f.generators), (signals.UNLABELLED, ["Midjourney"]))

    def test_ordinary_camera_software_is_not_flagged(self):
        f = verdict(make_samples.jpeg(make_samples.exif(Software="Adobe Lightroom 7.1", Make="Nikon")))
        self.assertEqual(f.verdict, signals.NO_SIGNAL)

    def test_unknown_format_is_no_signal(self):
        self.assertEqual(verdict(b"GIF89a....").verdict, signals.NO_SIGNAL)

    def test_truncated_file_does_not_crash(self):
        data = SAMPLES["retouched_portrait.jpg"]
        for cut in (3, 10, 40, 200):
            verdict(data[:cut])


class Containers(unittest.TestCase):
    def test_webp_chunks(self):
        packet = xmp.labelled("", "trainedAlgorithmicMedia").encode()
        body = b"XMP " + struct.pack("<I", len(packet)) + packet + b"\x00" * (len(packet) & 1)
        body += b"C2PA" + struct.pack("<I", 4) + b"c2pa"
        webp = b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body
        f = verdict(webp)
        self.assertEqual((f.format, f.verdict, f.c2pa), ("webp", signals.LABELLED, True))

    def test_png_label_keeps_image_and_text_chunks(self):
        before = containers.read(SAMPLES["sd_render.png"])
        after_bytes = containers.write_xmp(SAMPLES["sd_render.png"], xmp.labelled("", "trainedAlgorithmicMedia"))
        after = containers.read(after_bytes)
        self.assertEqual(after.text, before.text)
        self.assertIn("trainedAlgorithmicMedia", after.xmp)
        types = [c[0] for c in containers._png_chunks(after_bytes)]
        self.assertLess(types.index(b"iTXt"), types.index(b"IDAT"))

    def test_jpeg_relabel_replaces_rather_than_duplicates(self):
        once = containers.write_xmp(SAMPLES["newsroom_photo.jpg"],
                                    xmp.labelled(containers.read(SAMPLES["newsroom_photo.jpg"]).xmp, "digitalArt"))
        meta = containers.read(once)
        self.assertEqual(xmp.DST_PATTERN.findall(meta.xmp), ["digitalArt"])
        self.assertEqual(meta.text["Make"], "Canon")       # EXIF untouched
        self.assertTrue(once.endswith(b"\xff\xd9"))        # image data intact

    def test_webp_labelling_refused(self):
        with self.assertRaises(ValueError):
            containers.write_xmp(b"RIFF\x00\x00\x00\x00WEBP", "<x/>")


class Xmp(unittest.TestCase):
    EXISTING = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
                '<dc:creator>Ada</dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>')

    def test_merge_into_existing_packet_keeps_fields_and_is_valid_xml(self):
        merged = xmp.labelled(self.EXISTING, "trainedAlgorithmicMedia", 'Tool "A" & <B>')
        root = ET.fromstring(merged)
        desc = root.find(".//{http://www.w3.org/1999/02/22-rdf-syntax-ns#}Description")
        self.assertEqual(desc.get(f"{{{xmp.IPTC_NS}}}AISystemUsed"), 'Tool "A" & <B>')
        self.assertIn("<dc:creator>Ada</dc:creator>", merged)

    def test_fresh_packet_is_valid_xml(self):
        packet = xmp.labelled("", "digitalCapture")
        ET.fromstring(packet[packet.index("<x:xmpmeta"):packet.index("</x:xmpmeta>") + 12])


class Cli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, data in SAMPLES.items():
            (self.dir / name).write_bytes(data)

    def test_scan_exit_codes(self):
        self.assertEqual(run("scan", str(self.dir))[0], 2)
        self.assertEqual(run("scan", str(self.dir / "newsroom_photo.jpg"))[0], 0)
        self.assertEqual(run("scan", "--expect-ai", str(self.dir / "newsroom_photo.jpg"))[0], 2)
        self.assertEqual(run("scan", str(self.dir / "missing.png"))[0], 1)

    def test_json_and_markdown_outputs(self):
        md = self.dir / "report.md"
        code, out = run("scan", "--json", "--markdown", str(md), str(self.dir))
        rows = json.loads(out)
        self.assertEqual(len(rows), len(SAMPLES))
        self.assertEqual(sum(r["fails"] for r in rows), 3)
        self.assertIn("| File | Verdict |", md.read_text())

    def test_label_then_scan_passes(self):
        target = self.dir / "sd_render.png"
        self.assertEqual(run("label", "--in-place", "--tool", "SDXL", str(target))[0], 0)
        self.assertEqual(scan_file(target).verdict, signals.LABELLED)

    def test_label_skips_c2pa_files_unless_forced(self):
        src = self.dir / "campaign_hero.jpg"
        run("label", str(src))
        self.assertFalse((self.dir / "campaign_hero.labelled.jpg").exists())
        run("label", "--force", str(src))
        self.assertTrue((self.dir / "campaign_hero.labelled.jpg").exists())


if __name__ == "__main__":
    unittest.main()
