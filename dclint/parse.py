"""Read Markdown and .docx files into one simple document model."""
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass, field

FIELDS = ("doc_id", "title", "revision", "effective_date", "owner",
          "review_cycle_months", "status")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_TRACKED = tuple(W + t for t in ("ins", "del", "moveFrom", "moveTo"))
_HEAD = re.compile(r"^(#{1,3})\s+(.+)$")
_SEP = re.compile(r":?-+:?")
_RULE = re.compile(r"[-*_]{3,}")


class DclintError(Exception):
    """A fatal error. The CLI exits with code 2."""


@dataclass
class Block:
    kind: str            # "h" heading, "p" paragraph, "t" table
    loc: str             # line number (Markdown), p<N> or t<N> (.docx)
    text: str = ""
    level: int = 0
    rows: list = field(default_factory=list)


@dataclass
class Doc:
    path: str            # display path
    fs: str              # real path on disk
    meta: dict = None    # None means no metadata block
    meta_locs: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    error: str = None    # set for DC090
    tracked_changes: int = 0     # count of w:ins, w:del, w:moveFrom, w:moveTo (.docx)
    comments: int = 0            # count of w:comment elements (.docx)
    unclosed_fence: int = 0      # line number of a code fence that never closes (Markdown)


def norm_key(name):
    return re.sub(r"\s+", "_", name.strip().lower())


def _blank_code(lines, start):
    """Blank fenced code and HTML comment text. Keep line numbers. Return (lines, unclosed line)."""
    out = list(lines)
    fence = None         # (char, count, opening line number) while inside a fence
    in_comment = False
    for i in range(start, len(out)):
        line, s = out[i], out[i].strip()
        if fence:
            if s.startswith(fence[0] * fence[1]):
                fence = None
            out[i] = ""
            continue
        if not in_comment:
            m = re.match(r"(`{3,}|~{3,})", s)
            if m:
                fence = (m.group(1)[0], len(m.group(1)), i + 1)
                out[i] = ""
                continue
        kept = ""
        while line:
            if in_comment:
                end = line.find("-->")
                if end < 0:
                    line = ""
                else:
                    line, in_comment = line[end + 3:], False
            else:
                begin = line.find("<!--")
                if begin < 0:
                    kept, line = kept + line, ""
                else:
                    kept, line, in_comment = kept + line[:begin], line[begin + 4:], True
        out[i] = kept
    return out, (fence[2] if fence else 0)


def parse_markdown(text, path="", fs="", skip_code=False):
    lines = text.lstrip("﻿").splitlines()
    doc = Doc(path, fs or path)
    start = 0
    if lines and lines[0].strip() == "---":
        for end in range(1, len(lines)):
            if lines[end].strip() == "---":
                doc.meta = {}
                for k in range(1, end):
                    key, sep, val = lines[k].partition(":")
                    if sep:
                        doc.meta[norm_key(key)] = val.strip()
                        doc.meta_locs[norm_key(key)] = str(k + 1)
                start = end + 1
                break
    if skip_code:
        lines, doc.unclosed_fence = _blank_code(lines, start)
    i, n = start, len(lines)
    while i < n:
        s = lines[i].strip()
        m = _HEAD.match(s)
        if not s or _RULE.fullmatch(s):
            i += 1
        elif m:
            doc.blocks.append(Block("h", str(i + 1), m.group(2).strip(), len(m.group(1))))
            i += 1
        elif s.startswith("|"):
            first, rows = i, []
            while i < n and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                row = row[1:-1] if row.endswith("|") and len(row) > 1 else row[1:]
                cells = [c.strip() for c in row.split("|")]
                if not all(_SEP.fullmatch(c) for c in cells):
                    rows.append(cells)
                i += 1
            doc.blocks.append(Block("t", str(first + 1), " ".join(c for r in rows for c in r), rows=rows))
        else:
            doc.blocks.append(Block("p", str(i + 1), s))
            i += 1
    return doc


def _ptext(p):
    return "".join(t.text or "" for t in p.iter(W + "t"))


def _is_bold(run):
    b = run.find(f"{W}rPr/{W}b")
    return b is not None and b.get(W + "val", "").lower() not in ("0", "false")


def _bold_heading(p, text, names):
    """True when a paragraph with no heading style looks like a bold section heading."""
    from .rules import norm_heading
    runs = [r for r in p.iter(W + "r") if "".join(t.text or "" for t in r.iter(W + "t")).strip()]
    return (bool(runs) and all(_is_bold(r) for r in runs) and len(text.split()) <= 8
            and not text.endswith(".") and norm_heading(text) in names)


def parse_docx(fs, path=None, bold_names=None, meta_table="first"):
    """Read a .docx with zipfile and ElementTree. A bad file sets doc.error.

    bold_names: set of lower-case section names. When given, bold paragraphs that match are headings.
    meta_table: "first" or "any" (see the README).
    """
    doc = Doc(path or fs, fs)
    try:
        with zipfile.ZipFile(fs) as z:
            root = ET.fromstring(z.read("word/document.xml"))
            if "word/comments.xml" in z.namelist():
                doc.comments = sum(1 for _ in ET.fromstring(z.read("word/comments.xml")).iter(W + "comment"))
        body = root.find(W + "body")
        if body is None:
            raise ValueError("no w:body element")
    except (zipfile.BadZipFile, KeyError, ET.ParseError, ValueError, RuntimeError,
            NotImplementedError, zlib.error, EOFError) as exc:
        doc.error = f"cannot read .docx: {type(exc).__name__}: {exc}"
        return doc
    doc.tracked_changes = sum(1 for e in root.iter() if e.tag in _TRACKED)
    pn = tn = 0
    for el in body:
        if el.tag == W + "p":
            pn += 1
            text = _ptext(el).strip()
            style = el.find(f"{W}pPr/{W}pStyle")
            val = style.get(W + "val", "") if style is not None else ""
            m = re.fullmatch(r"heading\s*([1-3])", val, re.I)
            if text and m:
                doc.blocks.append(Block("h", f"p{pn}", text, int(m.group(1))))
            elif text and m is None and bold_names is not None and _bold_heading(el, text, bold_names):
                doc.blocks.append(Block("h", f"p{pn}", text, 1))
            elif text:
                doc.blocks.append(Block("p", f"p{pn}", text))
        elif el.tag == W + "tbl":
            tn += 1
            rows = [[" ".join(_ptext(p) for p in tc.findall(W + "p")).strip()
                     for tc in tr.findall(W + "tc")] for tr in el.findall(W + "tr")]
            doc.blocks.append(Block("t", f"t{tn}", " ".join(c for r in rows for c in r), rows=rows))
    tables = [b for b in doc.blocks if b.kind == "t"]
    for first in (tables[:1] if meta_table == "first" else tables):
        pairs = {norm_key(r[0]): r[1] for r in first.rows if len(r) >= 2}
        if sum(k in FIELDS for k in pairs) >= (1 if meta_table == "first" else 3):
            doc.meta = pairs
            doc.meta_locs = {k: first.loc for k in pairs}
            doc.blocks.remove(first)
            break
    return doc


def parse_file(fs, path=None, skip_code=False, bold_names=None, meta_table="first"):
    path = path or str(fs)
    low = str(fs).lower()
    try:
        if low.endswith(".docx"):
            return parse_docx(fs, path, bold_names, meta_table)
        if low.endswith(".md"):
            with open(fs, encoding="utf-8-sig") as fh:
                return parse_markdown(fh.read(), path, str(fs), skip_code)
    except (OSError, UnicodeDecodeError) as exc:
        raise DclintError(f"cannot read {path}: {exc}")
    raise DclintError(f"unsupported file type: {path}")
