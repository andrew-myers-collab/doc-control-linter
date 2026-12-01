import unittest

from helpers import ids, lint, md, row

REG = {"SOP-2000": row("A", "effective"), "SOP-2001": row("A", "obsolete"), "SOP-2002": row("B", "draft")}


class RefTests(unittest.TestCase):
    def test_dc040_unknown(self):
        self.assertIn("DC040", ids(lint(md(refs="See WI-9999."), REG)))
        self.assertEqual(ids(lint(md(refs="See SOP-2000."), REG)), [])

    def test_dc041_obsolete(self):
        self.assertIn("DC041", ids(lint(md(refs="See SOP-2001."), REG)))

    def test_dc042_revision_differs(self):
        self.assertIn("DC042", ids(lint(md(refs="See SOP-2000 Rev B."), REG)))
        self.assertNotIn("DC042", ids(lint(md(refs="See SOP-2000 Rev A."), REG)))

    def test_dc043_draft_only_for_effective(self):
        self.assertIn("DC043", ids(lint(md(refs="See SOP-2002."), REG)))
        self.assertNotIn("DC043", ids(lint(md(refs="See SOP-2002.", status="draft"), REG)))

    def test_own_id_and_metadata_ignored(self):
        text = md(refs="This is TST-1001 itself.", title="Mentions FRM-0001 here")
        self.assertEqual(ids(lint(text, REG)), [])
        self.assertEqual(ids(lint(md(refs="See WI-9999."))), [])  # no register: no reference checks


if __name__ == "__main__":
    unittest.main()
