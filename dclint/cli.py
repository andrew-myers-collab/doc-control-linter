"""Command line interface: lint, register, review-due, sample-data."""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import register as reg
from .dates import parse_date
from .parse import DclintError, parse_file
from .rules import lint_doc, load_profile, parse_options, sort_findings

EXTS = (".md", ".docx")


def collect_files(paths):
    """Return sorted (real path, display path) pairs for files and folders."""
    found = {}
    for p in paths:
        P = Path(p)
        if P.is_dir():
            cands = [f for f in P.rglob("*") if f.is_file()]
        elif P.is_file():
            if not P.name.lower().endswith(EXTS):
                raise DclintError(f"unsupported file type: {p}")
            cands = [P]
        else:
            raise DclintError(f"path not found: {p}")
        for f in cands:
            if f.name.lower().endswith(EXTS) and not f.name.startswith("~$"):
                found.setdefault(f.resolve(), f.as_posix())
    return sorted(found.items(), key=lambda kv: kv[1])


def _summary(findings):
    return {"ERROR": sum(f.severity == "ERROR" for f in findings),
            "WARN": sum(f.severity == "WARN" for f in findings)}


def _cell(text):
    return str(text).replace("|", "\\|")


def _print_lint(findings, nfiles, fmt):
    s = _summary(findings)
    if fmt == "json":
        print(json.dumps({"files": nfiles,
                          "findings": [{"path": f.path, "loc": f.loc, "id": f.id,
                                        "severity": f.severity, "message": f.message} for f in findings],
                          "summary": s}, indent=2))
        return
    head = f"Linted {nfiles} files: {s['ERROR']} ERROR, {s['WARN']} WARN"
    if fmt == "md":
        print("# dclint report\n\n" + head + "\n")
        print("| Path | Loc | ID | Severity | Message |\n|---|---|---|---|---|")
        for f in findings:
            print(f"| {_cell(f.path)} | {f.loc} | {f.id} | {f.severity} | {_cell(f.message)} |")
        return
    print(head)
    for f in findings:
        print(f"{f.path}:{f.loc}: {f.id} {f.severity} {f.message}")


def cmd_lint(a):
    prof = load_profile(a.profile)
    rows = reg.read_register(a.register) if a.register else None
    by_id = reg.index_rows(rows) if rows is not None else None
    files = collect_files(a.paths)
    opts = parse_options(prof, a.skip_code, a.bold_headings, a.meta_table)
    findings = []
    for fs, shown in files:
        doc = parse_file(fs, shown, **opts)
        findings += lint_doc(doc, prof, a.today, a.window, by_id)
        if rows is not None and not doc.error:
            findings += reg.check_file(doc, by_id, rows, a.register)
    if rows is not None:
        findings += reg.check_register(rows, a.register)
    findings = sort_findings(findings)
    _print_lint(findings, len(files), a.format)
    return 1 if _summary(findings)["ERROR"] else 0


def cmd_register(a):
    src = Path(a.dir)
    if not src.is_dir():
        raise DclintError(f"not a folder: {a.dir}")
    out = Path(a.out).resolve()
    if src.resolve() in out.parents:
        raise DclintError("refusing to write the register inside the linted folder")
    base = out.parent
    docs = [parse_file(fs, shown) for fs, shown in collect_files([a.dir])]
    rows, skipped = reg.build_register(docs, lambda d: os.path.relpath(d.fs, base).replace("\\", "/"))
    base.mkdir(parents=True, exist_ok=True)
    reg.write_register(rows, out)
    for d in skipped:
        print(f"skipped (no metadata block): {d.path}", file=sys.stderr)
    print(f"Wrote {len(rows)} rows to {Path(a.out).as_posix()}")
    return 0


def cmd_review_due(a):
    overdue, soon = reg.review_items(reg.read_register(a.register), a.today, a.window)
    if a.format == "json":
        print(json.dumps({"window": a.window, "overdue": overdue, "due_soon": soon}, indent=2))
    elif a.format == "md":
        print(f"# Review due (window {a.window} days)\n")
        print("| State | Doc | Rev | Due | Days | Owner |\n|---|---|---|---|---|---|")
        for i in overdue + soon:
            print(f"| {i['state'].upper()} | {i['doc_id']} | {i['revision']} | {i['due']} "
                  f"| {i['days_left']} | {_cell(i['owner'])} |")
    else:
        print(f"Review due (window {a.window} days)")
        width = max([len(i["doc_id"]) for i in overdue + soon] or [0])
        for label, items in (("OVERDUE", overdue), ("DUE SOON", soon)):
            for i in items:
                print(f"  {label:<10}{i['doc_id']:<{width}}  rev {i['revision']}  due {i['due']}"
                      f"  {i['days_left']:>4} days  {i['owner']}")
        if not overdue and not soon:
            print("  none")
    return 1 if overdue else 0


def cmd_sample_data(a):
    from .sampledata import generate
    n = generate(a.out)
    print(f"Wrote {n} documents, register.csv and profile.json to {Path(a.out).as_posix()}")
    return 0


def _date_arg(text):
    d = parse_date(text)
    if d is None:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {text}")
    return d


def _window_arg(text):
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"not a non-negative integer: {text}")
    return int(text)


def _globals(p, sub):
    """Add the global options. Sub-commands accept them too and keep the parent value."""
    d = argparse.SUPPRESS
    p.add_argument("--today", type=_date_arg, default=d if sub else None, help="YYYY-MM-DD (default: system date)")
    p.add_argument("--format", choices=["text", "json", "md"], default=d if sub else "text")


def build_parser():
    p = argparse.ArgumentParser(prog="dclint", description="Lint controlled documents and report review dates.")
    _globals(p, False)
    sp = p.add_subparsers(dest="command", required=True)

    def add(name, func, help_):
        s = sp.add_parser(name, help=help_)
        _globals(s, True)
        s.set_defaults(func=func)
        return s

    s = add("lint", cmd_lint, "lint files and folders")
    s.add_argument("paths", nargs="+", metavar="PATH")
    s.add_argument("--register")
    s.add_argument("--profile")
    s.add_argument("--window", type=_window_arg, default=30)
    s.add_argument("--skip-code", action="store_true", help="ignore fenced code and HTML comments in Markdown")
    s.add_argument("--bold-headings", action="store_true", help="treat bold section names in .docx as headings")
    s.add_argument("--meta-table", choices=["first", "any"], help="which .docx table holds the metadata")
    s = add("register", cmd_register, "build the register from document metadata")
    s.add_argument("dir", metavar="DIR")
    s.add_argument("--out", required=True)
    s = add("review-due", cmd_review_due, "list overdue and due-soon documents")
    s.add_argument("--register", required=True)
    s.add_argument("--window", type=_window_arg, default=30)
    s = add("sample-data", cmd_sample_data, "write the synthetic sample set")
    s.add_argument("--out", required=True)
    return p


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    args.today = args.today or date.today()
    try:
        return args.func(args)
    except DclintError as exc:
        print(f"dclint: error: {exc}", file=sys.stderr)
        return 2
