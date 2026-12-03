"""Profile loading and all per-document checks (DC001 to DC043, DC090 to DC092)."""
import json
import re
from dataclasses import dataclass

from .dates import add_months, days_left, parse_date, review_state
from .parse import FIELDS, DclintError

STATUSES = ("draft", "effective", "obsolete")
DEFAULT_PROFILE = {
    "required_sections": ["Purpose", "Scope", "Definitions?", "Procedure", "Records",
                          "References", "Revision History"],
    "revision_pattern": r"^([A-Z]{1,2}|\d{1,3})$",
    "reference_pattern": r"\b([A-Z]{2,5}-\d{3,5})(?:\s+Rev\.?\s*([A-Z]{1,2}|\d{1,3}))?\b",
}


@dataclass(frozen=True)
class Finding:
    path: str
    loc: str
    id: str
    severity: str
    message: str


def norm_heading(text):
    """Strip a leading number such as 1, 1.2 or 1.2. and lower-case the text."""
    return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", text.strip()).strip().lower()


class Profile:
    def __init__(self, data):
        try:
            secs = data["required_sections"]
            if not isinstance(secs, list) or not all(isinstance(s, str) and s.strip() for s in secs):
                raise ValueError("required_sections must be a list of names")
            self.sections = [(s.strip().rstrip("?").strip(), s.strip().endswith("?")) for s in secs]
            self.rev_re = re.compile(data["revision_pattern"])
            self.ref_re = re.compile(data["reference_pattern"])
            self.skip_code = data.get("skip_code", False)
            self.bold_headings = data.get("bold_headings", False)
            self.meta_table = data.get("metadata_table", "first")
            if not isinstance(self.skip_code, bool) or not isinstance(self.bold_headings, bool):
                raise ValueError("skip_code and bold_headings must be true or false")
            if self.meta_table not in ("first", "any"):
                raise ValueError("metadata_table must be first or any")
        except (KeyError, TypeError, ValueError, re.error) as exc:
            raise DclintError(f"bad profile: {exc!r}")


def parse_options(prof, skip_code=False, bold_headings=False, meta_table=None):
    """Return the parse_file keywords. A command line switch turns a feature on over the profile."""
    names = {norm_heading(n) for n, _ in prof.sections}
    return {"skip_code": skip_code or prof.skip_code,
            "bold_names": names if bold_headings or prof.bold_headings else None,
            "meta_table": meta_table or prof.meta_table}


def load_profile(path=None):
    if not path:
        return Profile(DEFAULT_PROFILE)
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise DclintError(f"cannot read profile {path}: {exc}")
    if not isinstance(data, dict):
        raise DclintError("bad profile: top level must be an object")
    return Profile({**DEFAULT_PROFILE, **data})


def _loc_key(loc):
    m = re.search(r"\d+", loc)
    return (0, 0, "") if loc == "-" else (1, int(m.group()) if m else 0, loc)


def sort_findings(findings):
    return sorted(findings, key=lambda f: (f.path, _loc_key(f.loc), f.id, f.message))


def _cycle(text):
    return int(text) if re.fullmatch(r"\d+", text or "") and 1 <= int(text) <= 60 else None


def _history(doc, heads, first):
    """Return (loc, rows) of the revision history table, or (loc, None)."""
    idx = first.get("revision history")
    if idx is None:
        return "-", None
    pos = doc.blocks.index(heads[idx])
    level = heads[idx].level
    for b in doc.blocks[pos + 1:]:
        if b.kind == "h" and b.level <= level:
            break
        if b.kind == "t":
            hdr = [c.strip().lower() for c in b.rows[0]] if b.rows else []
            if all(c in hdr for c in ("revision", "date", "description")) and len(b.rows) > 1:
                cols = [hdr.index(c) for c in ("revision", "date", "description")]
                rows = [tuple(r[c].strip() if c < len(r) else "" for c in cols) for r in b.rows[1:]]
                return b.loc, rows
    return heads[idx].loc, None


def lint_doc(doc, prof, today, window=30, reg=None):
    """Return the findings for one parsed document. reg maps doc_id to a register row."""
    out = []

    def add(loc, id_, sev, msg):
        out.append(Finding(doc.path, loc, id_, sev, msg))

    if doc.error:
        add("-", "DC090", "ERROR", doc.error)
        return out
    if doc.unclosed_fence:
        add(str(doc.unclosed_fence), "DC014", "WARN", f"unclosed code fence opened at line {doc.unclosed_fence}")
    if doc.tracked_changes:
        add("-", "DC091", "ERROR" if doc.meta and doc.meta.get("status", "").strip() == "effective" else "WARN",
            f"{doc.tracked_changes} tracked changes are still open")
    if doc.comments:
        add("-", "DC092", "WARN", f"{doc.comments} comments are still in the file")
    meta = doc.meta
    get = (lambda k: meta.get(k, "").strip()) if meta is not None else (lambda k: "")
    loc_of = lambda k: doc.meta_locs.get(k, "-")

    # Metadata checks (rule 3).
    eff = parse_date(get("effective_date"))
    cycle = _cycle(get("review_cycle_months"))
    status = get("status")
    if meta is None:
        add("-", "DC001", "ERROR", "no metadata block found")
    else:
        for f in FIELDS:
            if not get(f):
                add(loc_of(f), "DC002", "ERROR", f'metadata field "{f}" is missing or empty')
        if get("revision") and not prof.rev_re.search(get("revision")):
            add(loc_of("revision"), "DC003", "ERROR",
                f'revision "{get("revision")}" does not match the revision pattern')
        if get("effective_date") and eff is None:
            add(loc_of("effective_date"), "DC004", "ERROR",
                f'effective_date "{get("effective_date")}" is not a valid YYYY-MM-DD date')
        if get("review_cycle_months") and cycle is None:
            add(loc_of("review_cycle_months"), "DC004", "ERROR",
                f'review_cycle_months "{get("review_cycle_months")}" is not an integer from 1 to 60')
        if status and status not in STATUSES:
            add(loc_of("status"), "DC004", "ERROR",
                f'status "{status}" is not one of {", ".join(STATUSES)}')
        if status == "effective" and eff and eff > today:
            add(loc_of("effective_date"), "DC005", "WARN",
                f"status is effective but effective_date {eff} is after {today}")

    # Section checks (rule 4).
    heads = [b for b in doc.blocks if b.kind == "h"]
    names = [norm_heading(b.text) for b in heads]
    first = {}
    for i, nm in enumerate(names):
        first.setdefault(nm, i)
    prof_names = [(norm_heading(n), n, opt) for n, opt in prof.sections]
    for nm, shown, opt in prof_names:
        if nm not in first and not opt:
            add("-", "DC010", "ERROR", f'missing required section "{shown}"')
    present = sorted((first[nm], pi, shown) for pi, (nm, shown, _) in enumerate(prof_names) if nm in first)
    top = -1
    for di, pi, shown in present:
        if pi < top:
            add(heads[di].loc, "DC011", "WARN", f'section "{shown}" appears out of profile order')
            break
        top = max(top, pi)
    seen = set()
    for i, nm in enumerate(names):
        if nm in seen and names[:i].count(nm) == 1:
            add(heads[i].loc, "DC012", "WARN", f'section heading "{heads[i].text}" appears more than once')
        seen.add(nm)
    for nm, shown, opt in prof_names:
        if opt or nm not in first:
            continue
        head = heads[first[nm]]
        has_body = False
        for b in doc.blocks[doc.blocks.index(head) + 1:]:
            if b.kind == "h" and b.level <= head.level:
                break
            if b.kind in ("p", "t"):
                has_body = True
                break
        if not has_body:
            add(head.loc, "DC013", "WARN", f'section "{shown}" has no body text')

    # Revision history checks (rule 5).
    loc, rows = _history(doc, heads, first)
    if rows is None:
        add(loc, "DC020", "ERROR", "no revision history table found")
    else:
        last_rev, last_date, _ = rows[-1]
        if meta is not None and get("revision") and last_rev != get("revision"):
            add(loc, "DC021", "ERROR",
                f'last revision history row "{last_rev}" differs from metadata revision "{get("revision")}"')
        if meta is not None and get("effective_date") and last_date != get("effective_date"):
            add(loc, "DC022", "WARN",
                f'last revision history date "{last_date}" differs from effective_date "{get("effective_date")}"')
        dates = [d for d in (parse_date(r[1]) for r in rows) if d]
        if any(b < a for a, b in zip(dates, dates[1:])):
            add(loc, "DC023", "WARN", "revision history dates are not in ascending order")

    # Review checks (rule 6).
    if status == "effective" and eff and cycle:
        due = add_months(eff, cycle)
        left = days_left(due, today)
        state = review_state(left, window)
        if state == "overdue":
            add(loc_of("effective_date"), "DC030", "ERROR", f"review overdue: due {due}, {-left} days ago")
        elif state == "soon":
            add(loc_of("effective_date"), "DC031", "WARN", f"review due soon: due {due} in {left} days")

    # Reference checks (rule 7).
    if reg is not None:
        own = get("doc_id")
        done = set()
        for b in doc.blocks:
            if b.kind == "h":
                continue
            texts = [c for r in b.rows for c in r] if b.kind == "t" else [b.text]
            for text in texts:
                for m in prof.ref_re.finditer(text):
                    ref = m.group(1)
                    rev = m.group(2) if prof.ref_re.groups >= 2 else None
                    if ref == own or (b.loc, ref, rev) in done:
                        continue
                    done.add((b.loc, ref, rev))
                    row = reg.get(ref)
                    if row is None:
                        add(b.loc, "DC040", "ERROR", f"referenced document {ref} is not in the register")
                        continue
                    if row["status"] == "obsolete":
                        add(b.loc, "DC041", "ERROR", f"referenced document {ref} is obsolete")
                    if rev and rev != row["revision"]:
                        add(b.loc, "DC042", "WARN",
                            f'reference {ref} names revision {rev}; the register has {row["revision"]}')
                    if row["status"] == "draft" and status == "effective":
                        add(b.loc, "DC043", "WARN", f"referenced document {ref} is a draft")
    return out
