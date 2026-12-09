"""Rebuild the sample images in examples/images/ (standard library only).

Each sample reproduces one real-world situation Disclose is meant to catch:

    python examples/make_samples.py
"""
from __future__ import annotations

import base64
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from disclose import containers, xmp  # noqa: E402

OUT = ROOT / "images"

# An 8x8 baseline JPEG, so we need no image library to make JPEG samples.
TINY_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABALDA4MChAODQ4SERATGCgaGBYWGDEjJR0oOjM9PDkzODdASFxOQERXRTc4UG1RV19iZ2hnPk1x"
    "eXBkeFxlZ2P/2wBDARESEhgVGC8aGi9jQjhCY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2NjY2P/wAAR"
    "CAAIAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEG"
    "E1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWG"
    "h4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEB"
    "AQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYk"
    "NOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0"
    "tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCOiiivVOU//9k="
)


def png(text_chunks: list[tuple[bytes, bytes]] = ()) -> bytes:
    """A 16x16 gradient PNG with optional extra chunks before the image data."""
    raw =b"".join(b"\x00" + b"".join(bytes((x * 16, y * 16, 160)) for x in range(16)) for y in range(16))
    chunks = [containers._png_chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0))]
    chunks += [containers._png_chunk(t, b) for t, b in text_chunks]
    chunks += [containers._png_chunk(b"IDAT", zlib.compress(raw)), containers._png_chunk(b"IEND", b"")]
    return containers.PNG_SIG + b"".join(chunks)


def exif(**tags: str) -> bytes:
    """An APP1 EXIF segment holding ASCII tags (Make, Model, Software, ...)."""
    ids = {v: k for k, v in containers.EXIF_TAGS.items()}
    items = sorted((ids[k], v.encode() + b"\x00") for k, v in tags.items())
    data_at = 8 + 2 + 12 * len(items) + 4
    entries, blob = b"", b""
    for tag, value in items:
        entries += struct.pack("<HHII", tag, 2, len(value), data_at + len(blob))
        blob += value
    tiff = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", len(items)) + entries + b"\x00" * 4 + blob
    payload = containers.EXIF_HEADER + tiff
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def mock_c2pa(source_type: str, generator: str) -> bytes:
    """An APP11 segment shaped like a C2PA manifest. Unsigned: for demos only."""
    actions = json.dumps({"actions": [{"action": "c2pa.created", "digitalSourceType":
                          xmp.DST_BASE + source_type}], "claim_generator": generator}).encode()
    jumbf = b"jumb" + b"jumdc2pa\x00" + actions
    payload = b"JP" + b"\x00\x01" + struct.pack(">I", 1) + jumbf
    return b"\xff\xeb" + struct.pack(">H", len(payload) + 2) + payload


def jpeg(*segments: bytes, label: str | None = None) -> bytes:
    data = TINY_JPEG[:2] + b"".join(segments) + TINY_JPEG[2:]
    return containers.write_xmp(data, xmp.labelled("", label)) if label else data


def build() -> dict[str, bytes]:
    sd_params = (b"parameters\x00a lighthouse at dusk, cinematic\n"
                 b"Steps: 30, Sampler: DPM++ 2M Karras, CFG scale: 7, Seed: 1234, Model: sdxl_base_1.0")
    comfy = b"workflow\x00\x00" + zlib.compress(json.dumps({"nodes": [{"type": "KSampler"}]}).encode())
    sd_render = png([(b"tEXt", sd_params)])
    return {
        # AI image straight out of a local Stable Diffusion UI: traces, no label.
        "sd_render.png": sd_render,
        # The same file after `disclose label`: now honestly labelled.
        "sd_render.labelled.png": containers.write_xmp(
            sd_render, xmp.labelled("", "trainedAlgorithmicMedia", "Stable Diffusion XL")),
        # ComfyUI export (compressed zTXt workflow): traces, no label.
        "comfy_poster.png": png([(b"zTXt", comfy)]),
        # Marketing asset from a commercial generator with a C2PA manifest.
        "campaign_hero.jpg": jpeg(exif(Software="Adobe Firefly"),
                                  mock_c2pa("trainedAlgorithmicMedia", "Adobe_Firefly")),
        # Camera photo, labelled as a digital capture.
        "newsroom_photo.jpg": jpeg(exif(Make="Canon", Model="Canon EOS R6"), label="digitalCapture"),
        # Photo whose label still says "camera" after generative fill was used.
        "retouched_portrait.jpg": jpeg(exif(Make="Sony", Software="Photoshop Generative Fill (Firefly)"),
                                       label="digitalCapture"),
        # Screenshot with all metadata stripped: Disclose cannot tell.
        "screenshot.png": png(),
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, data in build().items():
        (OUT / name).write_bytes(data)
        print(f"wrote {OUT.relative_to(ROOT.parent) / name} ({len(data)} bytes)")
