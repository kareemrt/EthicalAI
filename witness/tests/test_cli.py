import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from witness import Trail
from witness.cli import main

KEY = "cli-key"


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(list(argv))
    return code, out.getvalue()


@mock.patch.dict(os.environ, {"WITNESS_KEY": KEY})
class CliTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = str(Path(self.dir.name) / "log.jsonl")
        trail = Trail(self.log, key=KEY)
        for i in range(25):
            trail.record(model="m", decision="deny", reviewer="solo",
                         review_seconds=2, overridden=False, sealed={"id": i})
        self.anchor = trail.anchor

    def tearDown(self):
        self.dir.cleanup()

    def test_verify_ok(self):
        code, out = run("verify", self.log, "--anchor", self.anchor)
        self.assertEqual(code, 0)
        self.assertIn("intact", out)

    def test_verify_tampered_json(self):
        text = Path(self.log).read_text().replace('"decision":"deny"', '"decision":"approve"', 1)
        Path(self.log).write_text(text)
        code, out = run("verify", self.log, "--json")
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["ok"])

    def test_anchor(self):
        self.assertEqual(run("anchor", self.log), (0, self.anchor + "\n"))

    def test_oversight_flags_exit_nonzero(self):
        code, out = run("oversight", self.log)
        self.assertEqual(code, 1)
        self.assertIn("rubber-stamp", out)
        self.assertIn("single reviewer", out)

    def test_prove(self):
        self.assertEqual(run("prove", self.log, "--seq", "4", "--field", "id", "--value", "3")[0], 0)
        self.assertEqual(run("prove", self.log, "--seq", "4", "--field", "id", "--value", "9")[0], 1)
        self.assertEqual(run("prove", self.log, "--seq", "99", "--field", "id", "--value", "1")[0], 2)

    def test_missing_file(self):
        self.assertEqual(run("verify", "/nonexistent/log.jsonl")[0], 2)


if __name__ == "__main__":
    unittest.main()
