"""Shared test helpers."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dclint.parse import parse_markdown  # noqa: E402
from dclint.rules import lint_doc, load_profile  # noqa: E402
from dclint.sampledata import make_md  # noqa: E402

TODAY = date(2026, 3, 1)
META = {"doc_id": "TST-1001", "title": "Test Doc", "revision": "C", "effective_date": "2025-06-01",
        "owner": "QA Manager", "review_cycle_months": "24", "status": "effective"}


def md(history="auto", refs="None.", **kw):
    """Build a Markdown test document. Meta overrides go in kw. Use front=False to drop front matter."""
    meta = {**META, **{k: v for k, v in kw.items() if k in META}}
    if history == "auto":
        history = [(meta["revision"], meta["effective_date"], "Update")]
    extra = {k: v for k, v in kw.items() if k in ("order", "omit", "front")}
    return make_md(meta, history, refs, **extra)


def lint(text, reg=None, today=TODAY, window=30, profile=None):
    return lint_doc(parse_markdown(text, "t.md"), load_profile(profile), today, window, reg)


def ids(findings):
    return [f.id for f in findings]


def row(rev="A", status="effective"):
    return {"doc_id": "", "title": "", "revision": rev, "status": status, "effective_date": "",
            "review_cycle_months": "", "owner": "", "path": ""}
