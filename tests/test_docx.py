import tempfile
import unittest
from pathlib import Path

import helpers
from dclint.cli import collect_files
from dclint.parse import parse_docx
from dclint.rules import lint_doc, load_profile
from dclint.sampledata import docx_bytes, make_docx


def write(tmp, name, data):
    p = Path(tmp) / name
    p.write_bytes(data)
    return str(p)


class DocxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        hist = [("C", "2025-06-01", "Update")]
        self.path = write(self.tmp.name, "a.docx", make_docx(helpers.META, hist))

    def test_metadata_table(self):
        d = parse_docx(self.path)
        self.assertEqual(d.meta["doc_id"], "TST-1001")
        self.assertEqual(d.meta["effective_date"], "2025-06-01")
        self.assertEqual(d.meta["review_cycle_months"], "24")
        self.assertEqual(len([b for b in d.blocks if b.kind == "t"]), 1)  # history only

    def test_heading_styles(self):
        data = docx_bytes([("h", 1, "1 A"), ("h", 2, "1.1 B"), ("h", 3, "1.1.1 C"), ("p", "text")])
        d = parse_docx(write(self.tmp.name, "h.docx", data))
        self.assertEqual([(b.kind, b.level) for b in d.blocks], [("h", 1), ("h", 2), ("h", 3), ("p", 0)])
        self.assertIsNone(d.meta)

    def test_table_rows(self):
        data = docx_bytes([("t", [["Part", "Qty"], ["A", "2"]])])
        d = parse_docx(write(self.tmp.name, "t.docx", data))
        self.assertEqual(d.blocks[0].rows, [["Part", "Qty"], ["A", "2"]])

    def test_paragraph_numbers(self):
        data = docx_bytes([("p", "one"), ("t", [["x", "y"]]), ("h", 1, "Two"), ("p", "three")])
        d = parse_docx(write(self.tmp.name, "n.docx", data))
        self.assertEqual([b.loc for b in d.blocks], ["p1", "t1", "p2", "p3"])

    def test_bad_zip_gives_dc090(self):
        path = write(self.tmp.name, "bad.docx", b"not a zip file")
        d = parse_docx(path)
        findings = lint_doc(d, load_profile(), helpers.TODAY)
        self.assertEqual(helpers.ids(findings), ["DC090"])
        self.assertEqual(findings[0].severity, "ERROR")

    def test_lock_files_skipped(self):
        write(self.tmp.name, "~$a.docx", b"lock")
        write(self.tmp.name, "notes.txt", b"x")
        names = [Path(s).name for _, s in collect_files([self.tmp.name])]
        self.assertEqual(names, ["a.docx"])


if __name__ == "__main__":
    unittest.main()
