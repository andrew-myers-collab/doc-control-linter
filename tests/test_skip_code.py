import unittest

import helpers
from dclint.parse import parse_markdown
from dclint.rules import Profile, DEFAULT_PROFILE, lint_doc, load_profile
from dclint.parse import DclintError

REG = {"WI-2002": helpers.row()}


def doc_with_fence(fence_lines):
    """A document with no real Records heading and a fenced block."""
    text = helpers.md(omit=("Records",))
    return text + "\n" + "\n".join(fence_lines) + "\n"


def run(text, skip, reg=None):
    return lint_doc(parse_markdown(text, "t.md", skip_code=skip), load_profile(), helpers.TODAY, 30, reg)


class SkipCodeTests(unittest.TestCase):
    def test_backtick_fence(self):
        text = doc_with_fence(["```", "# Records", "See WI-9999.", "```"])
        self.assertNotIn("DC010", helpers.ids(run(text, False)))          # old limit
        self.assertIn("DC010", helpers.ids(run(text, True)))
        self.assertNotIn("DC040", helpers.ids(run(text, True, REG)))
        self.assertIn("DC040", helpers.ids(run(text, False, REG)))

    def test_tilde_fence(self):
        text = doc_with_fence(["~~~", "# Records", "~~~"])
        self.assertIn("DC010", helpers.ids(run(text, True)))

    def test_closing_fence_needs_same_character(self):
        text = doc_with_fence(["```", "# Records", "~~~", "# References", "```"])
        d = parse_markdown(text, "t.md", skip_code=True)
        self.assertEqual(d.unclosed_fence, 0)
        self.assertNotIn("# Records", [b.text for b in d.blocks])
        self.assertEqual([b.text for b in d.blocks if b.text == "References"], [])  # tilde line did not close

    def test_shorter_closing_fence_does_not_close(self):
        text = doc_with_fence(["````", "# Records", "```", "# Hidden", "````", "after fence"])
        d = parse_markdown(text, "t.md", skip_code=True)
        texts = [b.text for b in d.blocks]
        self.assertNotIn("Hidden", texts)
        self.assertIn("after fence", texts)
        self.assertEqual(d.unclosed_fence, 0)

    def test_multiline_html_comment(self):
        text = doc_with_fence(["<!-- start", "# Records", "end --> visible text"])
        d = parse_markdown(text, "t.md", skip_code=True)
        texts = [b.text for b in d.blocks]
        self.assertIn("visible text", texts)
        self.assertNotIn("Records", texts)
        self.assertIn("DC010", helpers.ids(run(text, True)))
        self.assertNotIn("DC010", helpers.ids(run(text, False)))

    def test_unclosed_fence_gives_dc014(self):
        text = doc_with_fence(["```", "# Records"])
        found = [f for f in run(text, True) if f.id == "DC014"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "WARN")
        self.assertRegex(found[0].message, r"^unclosed code fence opened at line \d+$")
        self.assertEqual(found[0].loc, str(len(text.splitlines()) - 1))
        self.assertNotIn("DC014", helpers.ids(run(text, False)))

    def test_old_limit_holds_without_switch(self):
        text = doc_with_fence(["```", "# Records", "```"])
        d = parse_markdown(text, "t.md")
        self.assertIn("Records", [b.text for b in d.blocks if b.kind == "h"])
        self.assertEqual(d.unclosed_fence, 0)

    def test_profile_key_and_bad_value(self):
        self.assertTrue(Profile({**DEFAULT_PROFILE, "skip_code": True}).skip_code)
        with self.assertRaises(DclintError):
            Profile({**DEFAULT_PROFILE, "skip_code": "yes"})


if __name__ == "__main__":
    unittest.main()
