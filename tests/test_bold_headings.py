import unittest

import helpers
import helpers2
from dclint.parse import DclintError, parse_docx
from dclint.rules import DEFAULT_PROFILE, Profile
from docx_builders import build, para, run


def check(case, inner, **opts):
    path = case.write("b.docx", build([para(inner)]))
    doc, findings = helpers2.lint_docx(path, **opts)
    return [(b.kind, b.level) for b in doc.blocks]


class BoldHeadingTests(helpers2.TmpCase, unittest.TestCase):
    def setUp(self):
        self.make_tmp()

    def test_bold_scope_counts(self):
        self.assertEqual(check(self, run("Scope", True), bold_headings=True), [("h", 1)])
        self.assertEqual(check(self, run("2 Scope", True), bold_headings=True), [("h", 1)])

    def test_bold_sentence_does_not(self):
        self.assertEqual(check(self, run("Scope of this document.", True), bold_headings=True), [("p", 0)])
        self.assertEqual(check(self, run("Bold text that is not a section", True), bold_headings=True), [("p", 0)])

    def test_bold_val_zero_does_not(self):
        for val in ("0", "false"):
            self.assertEqual(check(self, run("Scope", val), bold_headings=True), [("p", 0)])

    def test_mixed_runs_do_not(self):
        self.assertEqual(check(self, run("Sco", True) + run("pe"), bold_headings=True), [("p", 0)])

    def test_off_by_default(self):
        self.assertEqual(check(self, run("Scope", True)), [("p", 0)])
        self.assertEqual(check(self, run("Scope", True), profile_data={"bold_headings": True}), [("h", 1)])
        with self.assertRaises(DclintError):
            Profile({**DEFAULT_PROFILE, "bold_headings": 1.5})


if __name__ == "__main__":
    unittest.main()
