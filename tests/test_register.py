import tempfile
import unittest
from pathlib import Path

import helpers
from dclint import register as reg
from dclint.parse import DclintError, parse_file


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def make(self, name, **kw):
        p = self.dir / name
        p.write_text(helpers.md(**kw), encoding="utf-8")
        return parse_file(str(p), name)

    def test_build_sorted(self):
        docs = [self.make("b.md", doc_id="TST-2000"), self.make("a.md", doc_id="TST-1000"),
                self.make("c.md", front=False)]
        rows, skipped = reg.build_register(docs, lambda d: d.path)
        self.assertEqual([r["doc_id"] for r in rows], ["TST-1000", "TST-2000"])
        self.assertEqual([d.path for d in skipped], ["c.md"])
        out = self.dir / "r.csv"
        reg.write_register(rows, out)
        self.assertEqual(reg.read_register(out), rows)

    def test_dc050_duplicate(self):
        rows = [helpers.row(), helpers.row()]
        for r in rows:
            r.update(doc_id="TST-1", path="x.md")
        (self.dir / "x.md").write_text("x", encoding="utf-8")
        found = reg.check_register(rows, self.dir / "r.csv")
        self.assertEqual(helpers.ids(found), ["DC050"])

    def test_dc051_missing_path(self):
        r = helpers.row()
        r.update(doc_id="TST-1", path="gone.md")
        self.assertEqual(helpers.ids(reg.check_register([r], self.dir / "r.csv")), ["DC051"])

    def test_dc053_differs_and_dc052(self):
        doc = self.make("a.md")
        r = helpers.row("B", "draft")
        r.update(doc_id="TST-1001", effective_date="2024-01-01")
        found = reg.check_file(doc, reg.index_rows([r]), [r], self.dir / "r.csv")
        self.assertEqual(helpers.ids(found), ["DC053"] * 3)
        other = helpers.row()
        other.update(doc_id="TST-9")
        found = reg.check_file(doc, {"TST-9": other}, [other], self.dir / "r.csv")
        self.assertEqual(helpers.ids(found), ["DC052"])

    def test_bad_register_raises(self):
        bad = self.dir / "bad.csv"
        bad.write_text("a,b\n1,2\n", encoding="utf-8")
        with self.assertRaises(DclintError):
            reg.read_register(bad)


if __name__ == "__main__":
    unittest.main()
