"""Read Markdown and .docx files into one simple document model."""
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass, field

FIELDS = ("doc_id", "title", "revision", "effective_date", "owner",
          "review_cycle_months", "status")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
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


def norm_key(name):
    return re.sub(r"\s+", "_", name.strip().lower())


def parse_markdown(text, path="", fs=""):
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


def parse_docx(fs, path=None):
    """Read a .docx with zipfile and ElementTree. A bad file sets doc.error."""
    doc = Doc(path or fs, fs)
    try:
        with zipfile.ZipFile(fs) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        body = root.find(W + "body")
        if body is None:
            raise ValueError("no w:body element")
    except (zipfile.BadZipFile, KeyError, ET.ParseError, ValueError, RuntimeError,
            NotImplementedError, zlib.error, EOFError) as exc:
        doc.error = f"cannot read .docx: {type(exc).__name__}: {exc}"
        return doc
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
            elif text:
                doc.blocks.append(Block("p", f"p{pn}", text))
        elif el.tag == W + "tbl":
            tn += 1
            rows = [[" ".join(_ptext(p) for p in tc.findall(W + "p")).strip()
                     for tc in tr.findall(W + "tc")] for tr in el.findall(W + "tr")]
            doc.blocks.append(Block("t", f"t{tn}", " ".join(c for r in rows for c in r), rows=rows))
    first = next((b for b in doc.blocks if b.kind == "t"), None)
    if first is not None:
        pairs = {norm_key(r[0]): r[1] for r in first.rows if len(r) >= 2}
        if any(k in FIELDS for k in pairs):
            doc.meta = pairs
            doc.meta_locs = {k: first.loc for k in pairs}
            doc.blocks.remove(first)
    return doc


def parse_file(fs, path=None):
    path = path or str(fs)
    low = str(fs).lower()
    try:
        if low.endswith(".docx"):
            return parse_docx(fs, path)
        if low.endswith(".md"):
            with open(fs, encoding="utf-8-sig") as fh:
                return parse_markdown(fh.read(), path, str(fs))
    except (OSError, UnicodeDecodeError) as exc:
        raise DclintError(f"cannot read {path}: {exc}")
    raise DclintError(f"unsupported file type: {path}")
