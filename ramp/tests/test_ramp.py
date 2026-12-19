"""Run with: python -m unittest discover -s tests   (no dependencies)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ramp import scan, scan_html  # noqa: E402
from ramp.cli import main  # noqa: E402
from ramp.color import contrast, parse_color  # noqa: E402
from ramp.report import FORMATS  # noqa: E402

SHELL = '<!doctype html><html lang="en"><head><title>T</title></head><body><h1>H</h1>{}</body></html>'


def rules(body: str, full: bool = False) -> list[str]:
    return [f.rule for f in scan_html(body if full else SHELL.format(body)).findings]


class Color(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_color("#fff"), (255, 255, 255))
        self.assertEqual(parse_color("rgb(10, 20, 30)"), (10, 20, 30))
        self.assertEqual(parse_color("Navy"), (0, 0, 128))
        self.assertIsNone(parse_color("rgba(0,0,0,.5)"))
        self.assertIsNone(parse_color("var(--x)"))

    def test_contrast_matches_wcag(self):
        self.assertAlmostEqual(contrast((0, 0, 0), (255, 255, 255)), 21.0, places=2)
        self.assertAlmostEqual(contrast((118, 118, 118), (255, 255, 255)), 4.54, places=2)


class Rules(unittest.TestCase):
    def test_clean_page_is_clean(self):
        self.assertEqual(rules('<p>Hello</p><img src="a.png" alt="Map of the park">'), [])

    def test_document_rules(self):
        found = rules("<html><body><p>x</p></body></html>", full=True)
        for r in ("html-lang", "page-title", "page-h1"):
            self.assertIn(r, found)

    def test_images(self):
        self.assertIn("img-alt", rules('<img src="a.png">'))
        self.assertEqual(rules('<img src="a.png" alt="">'), [])        # decorative is fine
        self.assertIn("alt-quality", rules('<img src="dsc_0042.jpg" alt="DSC_0042.jpg">'))
        self.assertIn("alt-quality", rules('<img src="a.png" alt="Picture of a dog">'))

    def test_labels(self):
        self.assertIn("form-label", rules('<input name="q" placeholder="Search">'))
        self.assertEqual(rules('<label for="q">Search</label><input id="q">'), [])
        self.assertEqual(rules('<label>Search <input></label>'), [])
        self.assertEqual(rules('<input aria-label="Search">'), [])
        self.assertEqual(rules('<span id="l">Search</span><input aria-labelledby="l">'), [])
        self.assertEqual(rules('<input type="hidden" name="csrf">'), [])

    def test_controls(self):
        self.assertIn("control-name", rules('<a href="/x"><i class="icon"></i></a>'))
        self.assertIn("control-name", rules('<button><svg><path/></svg></button>'))
        self.assertEqual(rules('<button><img src="x.png" alt="Close"></button>'), [])
        self.assertEqual(rules('<a name="anchor"></a>'), [])
        self.assertEqual(rules('<button><svg aria-label="Search"><use/></svg></button>'), [])
        self.assertIn("link-purpose", rules('<a href="/r">Read more</a>'))

    def test_headings(self):
        self.assertIn("heading-order", rules("<h3>skip</h3>"))
        self.assertEqual(rules("<h2>ok</h2><h3>ok</h3><h2>ok</h2>"), [])

    def test_contrast(self):
        self.assertIn("contrast", rules('<p style="color:#aaa">faint</p>'))
        self.assertEqual(rules('<p style="color:#767676">ok</p>'), [])
        # Large text only needs 3:1.
        self.assertEqual(rules('<p style="color:#949494;font-size:24px">big</p>'), [])
        # Inherited from a <style> class on an ancestor.
        html = ('<html lang="en"><head><title>t</title><style>.dark{background:#222}</style></head>'
                '<body class="dark"><h1 style="color:#fff">ok</h1><p>black on dark</p></body></html>')
        self.assertEqual(rules(html, full=True), ["contrast"])
        # Background images are unknowable: stay quiet.
        self.assertEqual(rules('<div style="background:url(x.jpg)"><p style="color:#eee">x</p></div>'), [])

    def test_operable(self):
        self.assertIn("tabindex", rules('<a href="/" tabindex="2">Home</a>'))
        self.assertIn("click-div", rules('<div onclick="go()">Go</div>'))
        self.assertIn("autoplay", rules('<video src="v.mp4" autoplay></video>'))
        self.assertEqual(rules('<video src="v.mp4" autoplay muted></video>'), [])
        self.assertIn("frame-title", rules('<iframe src="/m"></iframe>'))

    def test_meta(self):
        head = '<html lang="en"><head><title>t</title>{}</head><body><h1>x</h1></body></html>'
        self.assertIn("zoom-blocked", rules(head.format('<meta name="viewport" content="user-scalable=no">'), True))
        self.assertIn("meta-refresh", rules(head.format('<meta http-equiv="refresh" content="30">'), True))

    def test_hidden_content_ignored(self):
        self.assertEqual(rules('<div hidden><img src="x.png"><a href="/"></a></div>'), [])


class EndToEnd(unittest.TestCase):
    def test_examples(self):
        before, after = scan([str(ROOT / "examples/before.html"), str(ROOT / "examples/after.html")])
        self.assertGreaterEqual(before.errors, 10)
        self.assertLess(before.score, 30)
        self.assertEqual(after.findings, [])
        self.assertEqual(after.score, 100)

    def test_formats_render(self):
        res = scan([str(ROOT / "examples/before.html"), str(ROOT / "examples/after.html")])
        for name, fn in FORMATS.items():
            self.assertTrue(fn(res), name)
        data = json.loads(FORMATS["json"](res))
        self.assertEqual(len(data["pages"]), 2)

    def test_cli_exit_codes(self):
        self.assertEqual(main([str(ROOT / "examples/after.html"), "-f", "json", "-o", "/dev/null"]), 0)
        self.assertEqual(main([str(ROOT / "examples/before.html"), "-f", "json", "-o", "/dev/null"]), 1)
        self.assertEqual(main([str(ROOT / "examples/before.html"), "--fail-on", "never",
                               "-f", "json", "-o", "/dev/null"]), 0)


if __name__ == "__main__":
    unittest.main()
