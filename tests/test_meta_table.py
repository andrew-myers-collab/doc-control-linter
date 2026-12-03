import unittest

import helpers
import helpers2
from dclint.parse import DclintError
from dclint.rules import DEFAULT_PROFILE, Profile
from dclint.sampledata import docx_blocks
from docx_builders import build

HIST = [("C", "2025-06-01", "Update")]
COVER = ("t", [["Notice", "Demo cover table"]])


class MetaTableTests(helpers2.TmpCase, unittest.TestCase):
    def setUp(self):
        self.make_tmp()

    def lint(self, blocks, mode):
        return helpers2.lint_docx(self.write("m.docx", build(blocks)), meta_table=mode)

    def test_second_table_found_with_any(self):
        doc, f = self.lint([COVER] + docx_blocks(helpers.META, HIST), "any")
        self.assertEqual(doc.meta["doc_id"], "TST-1001")
        self.assertNotIn("DC001", helpers.ids(f))
        self.assertEqual(sum(b.kind == "t" for b in doc.blocks), 2)   # cover and history stay as body

    def test_second_table_not_found_with_first(self):
        doc, f = self.lint([COVER] + docx_blocks(helpers.META, HIST), "first")
        self.assertIsNone(doc.meta)
        self.assertIn("DC001", helpers.ids(f))

    def test_first_table_with_one_known_name_is_not_metadata_under_any(self):
        blocks = [("t", [["Title", "Cover"], ["Other", "x"]])] + docx_blocks(helpers.META, HIST)
        doc, _ = self.lint(blocks, "any")
        self.assertEqual(doc.meta["doc_id"], "TST-1001")
        doc, _ = self.lint(blocks, "first")          # first mode takes one known name
        self.assertNotIn("doc_id", doc.meta)

    def test_modes_agree_when_first_table_qualifies(self):
        blocks = docx_blocks(helpers.META, HIST)
        (a, fa), (b, fb) = self.lint(blocks, "first"), self.lint(blocks, "any")
        self.assertEqual(a.meta, b.meta)
        self.assertEqual(fa, fb)

    def test_profile_key_and_bad_value(self):
        self.assertEqual(Profile({**DEFAULT_PROFILE, "metadata_table": "any"}).meta_table, "any")
        with self.assertRaises(DclintError):
            Profile({**DEFAULT_PROFILE, "metadata_table": "all"})


if __name__ == "__main__":
    unittest.main()
