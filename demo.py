"""Regenerate the sample data in a temp folder, then run lint and review-due.

Add --extended to also lint the opt-in feature files, first with the defaults, then with the switches on.
"""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dclint.cli import main  # noqa: E402
from dclint.sampledata import generate_extended  # noqa: E402

if __name__ == "__main__":
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()):
            main(["sample-data", "--out", tmp])
        os.chdir(tmp)
        try:
            main(["lint", "docs", "--register", "register.csv", "--today", "2026-03-01"])
            print()
            main(["review-due", "--register", "register.csv", "--today", "2026-03-01"])
            if "--extended" in sys.argv[1:]:
                generate_extended(".")
                base = ["lint", "extended", "--today", "2026-03-01"]
                print()
                print("Extended files, default switches:")
                main(base)
                print()
                print("Extended files with --skip-code --bold-headings --meta-table any:")
                main(base + ["--skip-code", "--bold-headings", "--meta-table", "any"])
        finally:
            os.chdir(here)
