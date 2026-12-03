"""Helpers for the opt-in feature tests."""
import tempfile
from pathlib import Path

import helpers
from dclint.parse import parse_docx
from dclint.rules import lint_doc, load_profile, parse_options


class TmpCase:
    """Mixin: a temp folder and a writer."""

    def make_tmp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def write(self, name, data):
        p = Path(self.tmp) / name
        p.write_bytes(data)
        return str(p)


def lint_docx(path, profile_data=None, **opts):
    """Parse a .docx with the opt-in switches and lint it."""
    from dclint.rules import DEFAULT_PROFILE, Profile
    prof = Profile({**DEFAULT_PROFILE, **(profile_data or {})})
    doc = parse_docx(path, **{k: v for k, v in parse_options(prof, **opts).items() if k != "skip_code"})
    return doc, lint_doc(doc, prof, helpers.TODAY)
