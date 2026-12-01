import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import helpers
from dclint.cli import main
from dclint.sampledata import generate

PLANTED = {"DC001", "DC003", "DC010", "DC011", "DC021", "DC030", "DC031",
           "DC040", "DC041", "DC042", "DC051", "DC052"}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def lint_sample(self, *extra):
        generate(self.dir)
        return run("lint", str(self.dir / "docs"), "--register", str(self.dir / "register.csv"),
                   "--today", "2026-03-01", *extra)

    def test_exit_codes(self):
        docs = self.dir / "docs"
        docs.mkdir()
        (docs / "a.md").write_text(helpers.md(), encoding="utf-8")
        self.assertEqual(run("lint", str(docs), "--today", "2026-03-01")[0], 0)
        (docs / "b.md").write_text(helpers.md(revision="c1"), encoding="utf-8")
        self.assertEqual(run("lint", str(docs), "--today", "2026-03-01")[0], 1)
        self.assertEqual(run("lint", str(self.dir / "missing"))[0], 2)
        self.assertEqual(run("--today", "bad", "lint", str(docs))[0], 2)
        self.assertEqual(run("lint", str(docs), "--register", str(self.dir / "none.csv"))[0], 2)
        self.assertEqual(run()[0], 2)

    def test_json_shape(self):
        code, out, _ = self.lint_sample("--format", "json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data), ["files", "findings", "summary"])
        self.assertEqual(data["files"], 10)
        self.assertEqual(sorted(data["findings"][0]), ["id", "loc", "message", "path", "severity"])
        self.assertEqual(sum(data["summary"].values()), len(data["findings"]))

    def test_markdown_output(self):
        _, out, _ = self.lint_sample("--format", "md")
        self.assertTrue(out.startswith("# dclint report"))
        self.assertIn("| Path | Loc | ID | Severity | Message |", out)

    def test_sample_data_gives_every_planted_id(self):
        _, out, _ = self.lint_sample("--format", "json")
        found = {f["id"] for f in json.loads(out)["findings"]}
        self.assertTrue(PLANTED <= found, PLANTED - found)

    def test_clean_files_and_review_due(self):
        _, out, _ = self.lint_sample("--format", "json")
        dirty = {Path(f["path"]).name for f in json.loads(out)["findings"]}
        self.assertNotIn("SOP-1001.md", dirty)
        self.assertNotIn("WI-2002.docx", dirty)
        code, out, _ = run("review-due", "--register", str(self.dir / "register.csv"), "--today", "2026-03-01")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("OVERDUE"), 1)
        self.assertEqual(out.count("DUE SOON"), 1)

    def test_sample_data_is_byte_stable_and_register_command(self):
        a, b = self.dir / "a", self.dir / "b"
        generate(a)
        generate(b)
        for f in (a / "docs").iterdir():
            self.assertEqual(f.read_bytes(), (b / "docs" / f.name).read_bytes())
        code, out, err = run("register", str(a / "docs"), "--out", str(self.dir / "out" / "r.csv"))
        self.assertEqual(code, 0)
        self.assertIn("SOP-1005.md", err)  # no metadata: skipped
        self.assertIn("Wrote 9 rows", out)
        self.assertEqual(run("register", str(a / "docs"), "--out", str(a / "docs" / "r.csv"))[0], 2)


if __name__ == "__main__":
    unittest.main()
