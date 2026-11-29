import json
import tempfile
import unittest
from pathlib import Path

from witness import Trail, matches, verify
from witness.chain import GENESIS, _last_line, parse_anchor

KEY = "test-key"


class ChainTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = Path(self.dir.name) / "log.jsonl"
        self.trail = Trail(self.log, key=KEY)
        for i in range(5):
            self.trail.record(model="m", decision="deny" if i % 2 else "approve", n=i)

    def tearDown(self):
        self.dir.cleanup()

    def lines(self):
        return self.log.read_text().splitlines()

    def write(self, lines):
        self.log.write_text("\n".join(lines) + "\n")

    def edit(self, index, fn):
        lines = self.lines()
        entry = json.loads(lines[index])
        fn(entry)
        lines[index] = json.dumps(entry)
        self.write(lines)

    # ── happy path ──
    def test_intact_chain_verifies(self):
        rep = verify(self.log, key=KEY)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(rep.entries, 5)
        self.assertEqual(rep.anchor, self.trail.anchor)

    def test_first_entry_links_to_genesis(self):
        self.assertEqual(json.loads(self.lines()[0])["prev"], GENESIS)

    def test_reopening_continues_chain(self):
        Trail(self.log, key=KEY).record(model="m", decision="approve")
        rep = verify(self.log, key=KEY)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(rep.seq, 6)

    def test_last_line_reads_long_lines(self):
        self.trail.record(blob="x" * 10_000)
        self.assertIn('"seq":6', _last_line(self.log))

    # ── tampering ──
    def test_edited_field_detected(self):
        self.edit(2, lambda e: e["data"].update(decision="flipped"))
        rep = verify(self.log, key=KEY)
        self.assertFalse(rep.ok)
        self.assertEqual(rep.problems[0].seq, 3)
        self.assertIn("hash mismatch", rep.problems[0].reason)

    def test_deleted_entry_detected(self):
        lines = self.lines()
        del lines[1]
        self.write(lines)
        reasons = " ".join(p.reason for p in verify(self.log, key=KEY).problems)
        self.assertIn("missing", reasons)
        self.assertIn("broken link", reasons)

    def test_reordered_entries_detected(self):
        lines = self.lines()
        lines[1], lines[2] = lines[2], lines[1]
        self.write(lines)
        self.assertFalse(verify(self.log, key=KEY).ok)

    def test_rehash_without_key_detected(self):
        # Attacker edits and recomputes plain SHA-256 hashes for the whole chain.
        from witness.chain import entry_hash
        lines, prev = self.lines(), GENESIS
        out = []
        for i, line in enumerate(lines):
            e = json.loads(line)
            if i == 2:
                e["data"]["decision"] = "approve"
            e["prev"] = prev
            e["hash"] = prev = entry_hash(e, None)
            out.append(json.dumps(e))
        self.write(out)
        self.assertTrue(verify(self.log).ok)          # keyless check is fooled…
        self.assertFalse(verify(self.log, key=KEY).ok)  # …the keyed one is not

    def test_wrong_key_fails(self):
        self.assertFalse(verify(self.log, key="other").ok)

    def test_truncation_caught_by_anchor(self):
        anchor = self.trail.anchor
        self.write(self.lines()[:3])
        self.assertTrue(verify(self.log, key=KEY).ok)  # a clean prefix looks fine…
        rep = verify(self.log, key=KEY, anchors=[anchor])
        self.assertFalse(rep.ok)                       # …until you check the anchor
        self.assertIn("truncated", rep.problems[0].reason)

    def test_garbage_line_reported(self):
        lines = self.lines()
        lines.insert(2, "not json")
        self.write(lines)
        rep = verify(self.log, key=KEY)
        self.assertEqual(rep.problems[0].reason, "not a valid log entry")

    def test_bad_anchor_rejected(self):
        with self.assertRaises(ValueError):
            parse_anchor("5:abc")


class SealTest(unittest.TestCase):
    def test_sealed_value_not_stored_but_provable(self):
        with tempfile.TemporaryDirectory() as d:
            trail = Trail(Path(d) / "log.jsonl", key=KEY)
            person = {"name": "Ada", "income": 41000}
            entry = trail.record(model="m", sealed={"applicant": person})
            raw = (Path(d) / "log.jsonl").read_text()
            self.assertNotIn("Ada", raw)
            self.assertTrue(matches(entry, "applicant", person, KEY))
            self.assertFalse(matches(entry, "applicant", {**person, "income": 1}, KEY))
            self.assertFalse(matches(entry, "applicant", person, "wrong-key"))
            self.assertFalse(matches(entry, "missing", person, KEY))


if __name__ == "__main__":
    unittest.main()
