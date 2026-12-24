"""Regression tests for the distributable AtlasBench sample."""
import tempfile, unittest
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO

from atlas.archive import Archive, Board, load, sha
from atlas.contract import token
from bench.replay import HOME, PIN, run
from bench.build import create


class Bench(unittest.TestCase):
    def test_demo_archive_and_approval(self):
        initial = HOME / "AtlasBench.epro2"
        plan = load(HOME / "approved.json")
        self.assertEqual(token(plan), PIN)
        self.assertEqual(plan["source"], sha(initial.read_bytes()))
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "recreated.epro2"
            create(other)
            a, b = Archive(initial), Archive(other)
            self.assertEqual(a.rows, b.rows)
            self.assertEqual(a.other, b.other)
            brd = Board(b, "AtlasBench")
            self.assertEqual(len(brd.parts), 12)
            self.assertEqual(sum(len(x) for x in brd.nets.values()), 25)

    def test_five_cases_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            out = Path(tmp) / "new"
            run(out)
            for name, changes in zip(["normal","omission","extra","same","swap"], [11,10,12,11,13]):
                data = load(out / name / "result.json")
                self.assertEqual(data["diff"]["records"], changes)
                self.assertEqual(data["status"], "OFFLINE" if name == "normal" else "BLOCK")
                self.assertTrue((out / name / "report.html").is_file())
            report = load(out / "normal/result.json")
            self.assertEqual(report["mutation"]["positives"], 27)
            self.assertEqual(report["mutation"]["falseNegatives"], 0)
            self.assertEqual(report["mutation"]["falsePositives"], 0)
            record = load(HOME / "recorded.json")
            self.assertEqual(record["plan"], PIN)
            self.assertTrue(record["after"]["erc"] and record["after"]["drc"])
            self.assertEqual(record["matchingPads"], 25)
            self.assertEqual(record["after"]["ratlines"], 0)
            self.assertFalse((out / "native-check.json").exists())
            with self.assertRaises(FileExistsError):
                run(out)
