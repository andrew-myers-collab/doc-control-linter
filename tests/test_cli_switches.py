import contextlib
import io
import json
import unittest

import helpers
import helpers2
from dclint.cli import main
from dclint.sampledata import generate_extended


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main([*argv, "--today", "2026-03-01"])
    return code, out.getvalue()


class SwitchTests(helpers2.TmpCase, unittest.TestCase):
    def setUp(self):
        self.make_tmp()
        generate_extended(self.tmp)
        self.dir = self.tmp + "/extended"

    def ids_of(self, *extra):
        _, out = run("lint", self.dir, "--format", "json", *extra)
        return {(f["path"].rsplit("/", 1)[-1], f["id"]) for f in json.loads(out)["findings"]}

    def test_defaults_do_not_use_the_new_features(self):
        got = self.ids_of()
        self.assertIn(("TBL-1001.docx", "DC001"), got)
        self.assertNotIn(("CODE-1001.md", "DC010"), got)
        self.assertIn(("TRK-1001.docx", "DC091"), got)       # new finding, no switch
        self.assertIn(("TRK-1001.docx", "DC092"), got)
        self.assertIn(("BLD-1001.docx", "DC010"), got)

    def test_switches_on(self):
        got = self.ids_of("--skip-code", "--bold-headings", "--meta-table", "any")
        self.assertIn(("CODE-1001.md", "DC010"), got)
        self.assertNotIn(("TBL-1001.docx", "DC001"), got)
        self.assertNotIn(("BLD-1001.docx", "DC010"), got)

    def test_tracked_change_error_sets_exit_code(self):
        code, _ = run("lint", self.dir + "/TRK-1001.docx")
        self.assertEqual(code, 1)

    def test_profile_key_turns_a_feature_on(self):
        prof = self.write("p.json", json.dumps({"skip_code": True}).encode())
        got = self.ids_of("--profile", prof)
        self.assertIn(("CODE-1001.md", "DC010"), got)

    def test_bad_profile_value_exits_2(self):
        prof = self.write("bad.json", json.dumps({"metadata_table": "all"}).encode())
        code, _ = run("lint", self.dir, "--profile", prof)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
