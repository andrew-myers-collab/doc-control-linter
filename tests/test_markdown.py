import unittest

import helpers
from dclint.parse import parse_markdown
from dclint.rules import norm_heading


class MarkdownTests(unittest.TestCase):
    def test_front_matter(self):
        d = parse_markdown(helpers.md(), "t.md")
        self.assertEqual(d.meta["doc_id"], "TST-1001")
        self.assertEqual(d.meta["review_cycle_months"], "24")
        self.assertEqual(d.meta_locs["doc_id"], "2")

    def test_no_front_matter(self):
        self.assertIsNone(parse_markdown("# 1 Purpose\ntext\n", "t.md").meta)
        self.assertIsNone(parse_markdown("---\ndoc_id: X\n# 1 Purpose\n", "t.md").meta)

    def test_heading_numbers_stripped(self):
        for raw in ("1 Purpose", "1.2 Purpose", "1.2. Purpose", "Purpose"):
            self.assertEqual(norm_heading(raw), "purpose")

    def test_case_insensitive_match(self):
        text = helpers.md().replace("# 1 Purpose", "# 1 PURPOSE")
        self.assertNotIn("DC010", helpers.ids(helpers.lint(text)))

    def test_revision_table(self):
        d = parse_markdown(helpers.md(history=[("A", "2024-01-01", "One"), ("B", "2025-01-01", "Two")]), "t.md")
        table = [b for b in d.blocks if b.kind == "t"][0]
        self.assertEqual(table.rows[0], ["Revision", "Date", "Description"])
        self.assertEqual(table.rows[-1], ["B", "2025-01-01", "Two"])
        self.assertEqual(len(table.rows), 3)

    def test_body_text_detection(self):
        d = parse_markdown("# 1 Purpose\n\n# 2 Scope\nSome text.\n\n## 2.1 Sub\n", "t.md")
        kinds = [(b.kind, b.text) for b in d.blocks]
        self.assertEqual(kinds, [("h", "1 Purpose"), ("h", "2 Scope"), ("p", "Some text."), ("h", "2.1 Sub")])
        self.assertEqual([b.level for b in d.blocks if b.kind == "h"], [1, 1, 2])


if __name__ == "__main__":
    unittest.main()
