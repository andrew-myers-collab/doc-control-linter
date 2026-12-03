"""Write the synthetic sample set for "Acme Demo Devices". All data is fake."""
import io
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from .register import COLUMNS, write_register
from .rules import DEFAULT_PROFILE

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>")
RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>')


def docx_bytes(blocks, parts=None):
    """Build a minimal .docx. blocks: ("h", level, text), ("p", text), ("t", rows), ("x", raw XML).

    parts: optional dict of extra package parts, such as {"word/comments.xml": xml}.
    """
    body = []
    for b in blocks:
        if b[0] == "h":
            body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading{b[1]}"/></w:pPr>'
                         f"<w:r><w:t>{escape(b[2])}</w:t></w:r></w:p>")
        elif b[0] == "p":
            body.append(f"<w:p><w:r><w:t>{escape(b[1])}</w:t></w:r></w:p>")
        elif b[0] == "x":
            body.append(b[1])
        else:
            rows = "".join("<w:tr>" + "".join(
                f"<w:tc><w:p><w:r><w:t>{escape(c)}</w:t></w:r></w:p></w:tc>" for c in r) + "</w:tr>" for r in b[1])
            grid = '<w:gridCol w:w="3000"/>' * max(len(r) for r in b[1])
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/></w:tblPr>'
                         f"<w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>")
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<w:document xmlns:w="{NS}"><w:body>{"".join(body)}</w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELS),
                           ("word/document.xml", document), *sorted((parts or {}).items())):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))  # fixed time: stable bytes
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, data.encode("utf-8"))
    return buf.getvalue()


STD = ["Purpose", "Scope", "Definitions", "Procedure", "Records", "References", "Revision History"]
BODY = {
    "Purpose": "This document sets the demo rules for one fictional activity at Acme Demo Devices.",
    "Scope": "This document applies to the demo line at the Acme Demo Devices sample site.",
    "Definitions": "Demo terms in this document have their plain meaning.",
    "Procedure": "Follow the steps in order. Record the result of each step.",
    "Records": "Keep the demo records for the time that the sample plan states.",
}


def _meta_rows(m):
    return [["Doc ID", m["doc_id"]], ["Title", m["title"]], ["Revision", m["revision"]],
            ["Effective Date", m["effective_date"]], ["Owner", m["owner"]],
            ["Review Cycle Months", m["review_cycle_months"]], ["Status", m["status"]]]


def _sections(order, omit, refs):
    secs = []
    for name in order:
        if name in omit:
            continue
        body = {"References": refs, "Revision History": None}.get(name, BODY.get(name))
        secs.append((name, body))
    return secs


def make_md(m, history, refs="None.", order=STD, omit=(), front=True):
    out = []
    if front:
        out += ["---"] + [f"{k}: {m[k]}" for k in
                          ("doc_id", "title", "revision", "effective_date", "owner",
                           "review_cycle_months", "status")] + ["---"]
    for n, (name, body) in enumerate(_sections(order, omit, refs), 1):
        out += [f"# {n} {name}", ""]
        if body is None:
            out += ["| Revision | Date | Description |", "|---|---|---|"]
            out += [f"| {r} | {d} | {t} |" for r, d, t in history]
        else:
            out.append(body)
        out.append("")
    return "\n".join(out)


def docx_blocks(m, history, refs="None.", order=STD, omit=(), heading=None):
    """Return the block list for a standard .docx. heading(n, name) may return a custom block."""
    blocks = [("t", _meta_rows(m))]
    for n, (name, body) in enumerate(_sections(order, omit, refs), 1):
        blocks.append(heading(n, name) if heading else ("h", 1, f"{n} {name}"))
        blocks.append(("t", [["Revision", "Date", "Description"]] + [list(r) for r in history])
                      if body is None else ("p", body))
    return blocks


def make_docx(m, history, refs="None.", order=STD, omit=()):
    return docx_bytes(docx_blocks(m, history, refs, order, omit))


def _m(doc_id, title, rev, eff, owner, cycle, status="effective"):
    return {"doc_id": doc_id, "title": title, "revision": rev, "effective_date": eff,
            "owner": owner, "review_cycle_months": str(cycle), "status": status}


def _specs():
    """Return (file name, metadata, kind, kwargs) for the ten documents."""
    qa, pl = "QA Manager", "Production Lead"
    return [
        ("SOP-1001.md", _m("SOP-1001", "Demo Label Inspection", "C", "2025-06-01", qa, 24), "md",
         dict(history=[("A", "2023-02-01", "Initial release"), ("B", "2024-03-15", "Added a step"),
                       ("C", "2025-06-01", "Updated the form")], refs="Use WI-2002 Rev A for the pallet label.")),
        ("SOP-1002.md", _m("SOP-1002", "Demo Receiving Inspection", "c1", "2025-09-10", qa, 24), "md",
         dict(history=[("c1", "2025-09-10", "Initial release")], refs="See SOP-1001 Rev B for label checks.")),
        ("SOP-1003.md", _m("SOP-1003", "Demo Storage Control", "A", "2025-04-01", qa, 36), "md",
         dict(history=[("A", "2025-04-01", "Initial release")], omit=("Records",),
              refs="See WI-9999 for the storage map.")),
        ("SOP-1004.md", _m("SOP-1004", "Demo Equipment Calibration", "A", "2023-01-15", qa, 24), "md",
         dict(history=[("A", "2023-01-15", "Initial release")])),
        ("SOP-1005.md", None, "md",
         dict(history=[("A", "2025-02-01", "Initial release")], front=False)),
        ("SOP-1006.md", _m("SOP-1006", "Demo Cleaning Control", "B", "2025-08-20", qa, 24), "md",
         dict(history=[("A", "2025-08-20", "Initial release")], refs="Complete form FRM-3001 after each clean.")),
        ("WI-2001.docx", _m("WI-2001", "Demo Packing Instruction", "B", "2025-03-20", pl, 12), "docx",
         dict(history=[("A", "2024-03-20", "Initial release"), ("B", "2025-03-20", "Added a photo step")])),
        ("WI-2002.docx", _m("WI-2002", "Demo Pallet Labeling", "A", "2025-10-01", pl, 24), "docx",
         dict(history=[("A", "2025-10-01", "Initial release")])),
        ("FRM-3001.docx", _m("FRM-3001", "Demo Inspection Form", "B", "2024-05-01", qa, 24, "obsolete"), "docx",
         dict(history=[("A", "2023-05-01", "Initial release"), ("B", "2024-04-15", "Replaced by FRM-3002")])),
        ("FRM-3002.docx", _m("FRM-3002", "Demo Nonconformance Form", "A", "2025-11-03", qa, 24), "docx",
         dict(history=[("A", "2025-11-03", "Initial release")],
              order=["Purpose", "Definitions", "Procedure", "Scope", "Records", "References", "Revision History"])),
    ]


def generate(out):
    """Write docs, register.csv and profile.json under out. Return the number of documents."""
    out = Path(out)
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, meta, kind, kw in _specs():
        target = docs / name
        if kind == "md":
            target.write_bytes(make_md(meta or _m("", "", "", "", "", 1), **kw).encode("utf-8"))
        else:
            target.write_bytes(make_docx(meta, **kw))
        if meta and name != "SOP-1005.md":
            rows.append({**{c: meta[c] for c in COLUMNS if c != "path"}, "path": f"docs/{name}"})
    # A register row whose file does not exist (DC051).
    rows.append({"doc_id": "SOP-1099", "title": "Demo Retired Procedure", "revision": "A", "status": "effective",
                 "effective_date": "2025-01-10", "review_cycle_months": "24", "owner": "QA Manager",
                 "path": "docs/SOP-1099.md"})
    write_register(sorted(rows, key=lambda r: r["doc_id"]), out / "register.csv")
    (out / "profile.json").write_text(json.dumps(DEFAULT_PROFILE, indent=2) + "\n", encoding="utf-8", newline="\n")
    return len(_specs())


def _bold(text):
    return f"<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{escape(text)}</w:t></w:r></w:p>"


def generate_extended(out):
    """Write the files for the opt-in features under out/extended. Return the file count."""
    out = Path(out) / "extended"
    out.mkdir(parents=True, exist_ok=True)
    qa = "QA Manager"
    hist = [("A", "2025-06-01", "Initial release")]
    # Markdown: the Records heading sits inside a code fence, with a reference to a missing document.
    m = _m("CODE-1001", "Demo Code Fence Example", "A", "2025-06-01", qa, 24)
    text = make_md(m, hist, omit=("Records",)) + "\n```\n# 5 Records\nSee WI-9999.\n```\n"
    (out / "CODE-1001.md").write_bytes(text.encode("utf-8"))
    # .docx: one tracked insert, one tracked delete and one comment.
    m = _m("TRK-1001", "Demo Tracked Changes Example", "A", "2025-06-01", qa, 24)
    blocks = docx_blocks(m, hist)
    blocks[2] = ("x", '<w:p><w:ins w:id="1" w:author="Demo Author"><w:r><w:t>This document sets the demo '
                      'rules.</w:t></w:r></w:ins><w:del w:id="2" w:author="Demo Author"><w:r><w:delText>Old '
                      'text.</w:delText></w:r></w:del></w:p>')
    comments = (f'<w:comments xmlns:w="{NS}"><w:comment w:id="0" w:author="Demo Author">'
                "<w:p><w:r><w:t>Check this wording.</w:t></w:r></w:p></w:comment></w:comments>")
    (out / "TRK-1001.docx").write_bytes(docx_bytes(blocks, {"word/comments.xml": comments}))
    # .docx: section names are bold paragraphs, not heading styles.
    m = _m("BLD-1001", "Demo Bold Heading Example", "A", "2025-06-01", qa, 24)
    blocks = docx_blocks(m, hist, heading=lambda n, name: ("x", _bold(f"{n} {name}")))
    (out / "BLD-1001.docx").write_bytes(docx_bytes(blocks))
    # .docx: the metadata sits in the second table.
    m = _m("TBL-1001", "Demo Second Table Example", "A", "2025-06-01", qa, 24)
    blocks = docx_blocks(m, hist)
    blocks.insert(0, ("t", [["Notice", "Demo cover table"]]))
    (out / "TBL-1001.docx").write_bytes(docx_bytes(blocks))
    return 4
