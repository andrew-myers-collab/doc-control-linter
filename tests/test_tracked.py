import unittest

import helpers
import helpers2
from dclint.parse import parse_docx
from dclint.rules import lint_doc, load_profile
from dclint.sampledata import docx_blocks, make_docx
from docx_builders import DEL, INS, build, comments_part, para


def docx_with(extra, status="effective", parts=None):
    meta = {**helpers.META, "status": status}
    blocks = docx_blocks(meta, [("C", "2025-06-01", "Update")])
    blocks.append(para(extra))
    return build(blocks, parts)


class TrackedTests(helpers2.TmpCase, unittest.TestCase):
    def setUp(self):
        self.make_tmp()

    def check(self, data):
        doc = parse_docx(self.write("a.docx", data))
        return doc, lint_doc(doc, load_profile(), helpers.TODAY)

    def test_insert_counted(self):
        doc, f = self.check(docx_with(INS))
        self.assertEqual(doc.tracked_changes, 1)
        self.assertIn("1 tracked changes are still open", [x.message for x in f])

    def test_delete_counted(self):
        doc, _ = self.check(docx_with(DEL))
        self.assertEqual(doc.tracked_changes, 1)

    def test_both_together(self):
        doc, f = self.check(docx_with(INS + DEL + "<w:moveFrom/><w:moveTo/>"))
        self.assertEqual(doc.tracked_changes, 4)
        self.assertEqual(helpers.ids(f).count("DC091"), 1)

    def test_severity_by_status(self):
        _, eff = self.check(docx_with(INS, "effective"))
        _, drf = self.check(docx_with(INS, "draft"))
        sev = lambda fs: [x.severity for x in fs if x.id == "DC091"]
        self.assertEqual(sev(eff), ["ERROR"])
        self.assertEqual(sev(drf), ["WARN"])
        self.assertEqual([x.loc for x in eff if x.id == "DC091"], ["-"])

    def test_comments_counted(self):
        doc, f = self.check(docx_with(INS, parts=comments_part(2)))
        self.assertEqual(doc.comments, 2)
        found = [x for x in f if x.id == "DC092"]
        self.assertEqual((found[0].severity, found[0].message, found[0].loc),
                         ("WARN", "2 comments are still in the file", "-"))

    def test_clean_docx_fires_neither(self):
        doc, f = self.check(make_docx(helpers.META, [("C", "2025-06-01", "Update")]))
        self.assertEqual((doc.tracked_changes, doc.comments), (0, 0))
        self.assertFalse({"DC091", "DC092"} & set(helpers.ids(f)))

    def test_inserted_text_kept_and_deleted_text_ignored(self):
        doc, _ = self.check(docx_with(INS + DEL))
        self.assertEqual(doc.blocks[-1].text, "new")


if __name__ == "__main__":
    unittest.main()
