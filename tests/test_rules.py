import json
import tempfile
import unittest
from pathlib import Path

from helpers import ids, lint, md


class RuleTests(unittest.TestCase):
    def check(self, rule, text):
        """The rule fires on the bad text, and the clean text gives no finding at all."""
        self.assertIn(rule, ids(lint(text)), rule)
        self.assertNotIn(rule, ids(lint(md())), rule)
        self.assertEqual(ids(lint(md())), [])

    def test_dc002(self):
        self.check("DC002", md().replace("owner: QA Manager\n", "owner:\n"))

    def test_dc003(self):
        self.check("DC003", md(revision="c1"))

    def test_dc004(self):
        self.check("DC004", md(effective_date="2025-13-01"))
        self.assertIn("DC004", ids(lint(md(review_cycle_months="61"))))
        self.assertIn("DC004", ids(lint(md(status="released"))))

    def test_dc005(self):
        self.check("DC005", md(effective_date="2026-04-01"))
        self.assertNotIn("DC005", ids(lint(md(effective_date="2026-04-01", status="draft"))))

    def test_dc010(self):
        self.check("DC010", md(omit=("Records",)))
        self.assertNotIn("DC010", ids(lint(md(omit=("Definitions",)))))  # optional section

    def test_dc011(self):
        order = ["Purpose", "Procedure", "Scope", "Definitions", "Records", "References", "Revision History"]
        self.check("DC011", md(order=order))
        found = [x for x in lint(md(order=order)) if x.id == "DC011"]
        self.assertEqual(len(found), 1)
        self.assertIn("Scope", found[0].message)

    def test_dc012(self):
        self.check("DC012", md() + "\n# 8 Scope\nAgain.\n")

    def test_dc013(self):
        empty = md().replace("This document sets the demo rules for one fictional activity at "
                             "Acme Demo Devices.", "")
        self.check("DC013", empty)

    def test_dc020(self):
        self.check("DC020", md(history=[]))

    def test_dc021(self):
        self.check("DC021", md(history=[("B", "2025-06-01", "Update")]))

    def test_dc022(self):
        self.check("DC022", md(history=[("C", "2025-05-01", "Update")]))

    def test_dc023(self):
        self.check("DC023", md(history=[("A", "2025-07-01", "One"), ("C", "2025-06-01", "Two")]))


class ReviewAndMetaTests(unittest.TestCase):
    def test_overdue_and_due_soon(self):
        self.assertIn("DC030", ids(lint(md(effective_date="2023-01-15", review_cycle_months="24"))))
        self.assertIn("DC031", ids(lint(md(effective_date="2025-03-20", review_cycle_months="12"))))

    def test_review_only_for_effective(self):
        text = md(effective_date="2023-01-15", status="obsolete")
        self.assertNotIn("DC030", ids(lint(text)))

    def test_window_option(self):
        text = md(effective_date="2025-04-30", review_cycle_months="12")  # due in 60 days
        self.assertNotIn("DC031", ids(lint(text)))
        self.assertIn("DC031", ids(lint(text, window=60)))

    def test_no_metadata_dc001(self):
        self.assertEqual(ids([f for f in lint(md(front=False)) if f.id == "DC001"]), ["DC001"])

    def test_custom_profile_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "p.json"
            p.write_text(json.dumps({"required_sections": ["Purpose", "Safety"]}), encoding="utf-8")
            found = [f.message for f in lint(md(), profile=str(p)) if f.id == "DC010"]
        self.assertEqual(found, ['missing required section "Safety"'])


if __name__ == "__main__":
    unittest.main()
