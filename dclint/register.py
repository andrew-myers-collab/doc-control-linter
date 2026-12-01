"""Document register: read, write, build, and check (DC050 to DC053)."""
import csv
from pathlib import Path

from .dates import days_left, parse_date, review_due, review_state
from .parse import DclintError
from .rules import Finding

COLUMNS = ["doc_id", "title", "revision", "status", "effective_date",
           "review_cycle_months", "owner", "path"]


def read_register(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or any(c not in reader.fieldnames for c in COLUMNS):
                raise DclintError(f"bad register {path}: header must contain {','.join(COLUMNS)}")
            return [{c: (r.get(c) or "").strip() for c in COLUMNS} for r in reader
                    if any((v or "").strip() for v in r.values())]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise DclintError(f"cannot read register {path}: {exc}")


def write_register(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def index_rows(rows):
    """Map doc_id to the first register row with that id."""
    idx = {}
    for r in rows:
        idx.setdefault(r["doc_id"], r)
    return idx


def build_register(docs, path_for):
    """Return (rows sorted by doc_id, skipped docs). Skip files without metadata."""
    rows, skipped = [], []
    for d in docs:
        if d.error or d.meta is None:
            skipped.append(d)
            continue
        row = {c: d.meta.get(c, "").strip() for c in COLUMNS if c != "path"}
        row["path"] = path_for(d)
        rows.append(row)
    return sorted(rows, key=lambda r: r["doc_id"]), skipped


def check_register(rows, reg_path):
    """DC050 duplicate ids and DC051 missing paths. The path is relative to the register folder."""
    out, seen = [], set()
    base = Path(reg_path).resolve().parent
    shown = Path(reg_path).as_posix()
    for r in rows:
        if r["doc_id"] in seen and not any(f.id == "DC050" and f.message.endswith(f'"{r["doc_id"]}"') for f in out):
            out.append(Finding(shown, "-", "DC050", "ERROR", f'duplicate doc_id in the register: "{r["doc_id"]}"'))
        seen.add(r["doc_id"])
        if not r["path"] or not (base / r["path"]).exists():
            out.append(Finding(shown, "-", "DC051", "ERROR",
                               f'register path does not exist for {r["doc_id"]}: "{r["path"]}"'))
    return out


def check_file(doc, by_id, rows, reg_path):
    """DC052 file not in the register and DC053 field differences."""
    meta = doc.meta or {}
    row = by_id.get(meta.get("doc_id", "").strip())
    if row is None and not meta.get("doc_id", "").strip():
        here = Path(doc.fs).resolve()
        base = Path(reg_path).resolve().parent
        row = next((r for r in rows if r["path"] and (base / r["path"]).resolve() == here), None)
    if row is None:
        return [Finding(doc.path, "-", "DC052", "WARN", "file is not in the register")]
    out = []
    for f in ("revision", "status", "effective_date"):
        mine = meta.get(f, "").strip()
        if mine and mine != row[f]:
            out.append(Finding(doc.path, doc.meta_locs.get(f, "-"), "DC053", "ERROR",
                               f'register {f} "{row[f]}" differs from file {f} "{mine}"'))
    return out


def review_items(rows, today, window):
    """Return (overdue, due_soon) lists of dicts for effective register rows."""
    items = []
    for r in rows:
        if r["status"] != "effective":
            continue
        eff, cyc = parse_date(r["effective_date"]), r["review_cycle_months"]
        if eff is None or not cyc.isdigit() or not 1 <= int(cyc) <= 60:
            raise DclintError(f'bad register row for {r["doc_id"]}: effective_date or review_cycle_months')
        due = review_due(eff, int(cyc))
        left = days_left(due, today)
        state = review_state(left, window)
        if state:
            items.append({"state": state, "doc_id": r["doc_id"], "revision": r["revision"],
                          "due": str(due), "days_left": left, "owner": r["owner"]})
    items.sort(key=lambda i: (i["days_left"], i["doc_id"]))
    return ([i for i in items if i["state"] == "overdue"], [i for i in items if i["state"] == "soon"])
