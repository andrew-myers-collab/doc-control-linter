# doc-control-linter

[![ci](https://github.com/andrew-myers-collab/doc-control-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/doc-control-linter/actions/workflows/ci.yml)

Controlled documents (procedures, work instructions, forms) often miss required sections, carry a wrong revision block, pass their review date, or refer to documents that are obsolete or do not exist. `dclint` lints Markdown and .docx documents against a profile and a document register, and prints a review-due report. It uses only the Python standard library.

## Quick start

Needs Python 3.12 or later. No install step.

```
python demo.py
python -m dclint lint sample_data/docs --register sample_data/register.csv --today 2026-03-01
python -m dclint review-due --register sample_data/register.csv --today 2026-03-01
python -m dclint register my_docs --out register.csv
python -m unittest discover -s tests
python demo.py --extended
```

`lint` also takes `--skip-code`, `--bold-headings` and `--meta-table first|any` (see "Opt-in parsing switches"). `python demo.py --extended` lints the files in `sample_data/extended/` with and without them.

Global options: `--today YYYY-MM-DD` (default: system date) and `--format text|json|md` (default text). Exit codes: 0 = no ERROR findings, 1 = one or more ERROR findings (`review-due`: one or more OVERDUE), 2 = usage error, unreadable file, or bad register or profile.

## Sample output

Real output of `python demo.py`:

```
Linted 10 files: 8 ERROR, 5 WARN
docs/FRM-3001.docx:t2: DC022 WARN last revision history date "2024-04-15" differs from effective_date "2024-05-01"
docs/FRM-3002.docx:p7: DC011 WARN section "Scope" appears out of profile order
docs/SOP-1002.md:4: DC003 ERROR revision "c1" does not match the revision pattern
docs/SOP-1002.md:32: DC042 WARN reference SOP-1001 names revision B; the register has C
docs/SOP-1003.md:-: DC010 ERROR missing required section "Records"
docs/SOP-1003.md:28: DC040 ERROR referenced document WI-9999 is not in the register
docs/SOP-1004.md:5: DC030 ERROR review overdue: due 2025-01-15, 410 days ago
docs/SOP-1005.md:-: DC001 ERROR no metadata block found
docs/SOP-1005.md:-: DC052 WARN file is not in the register
docs/SOP-1006.md:32: DC041 ERROR referenced document FRM-3001 is obsolete
docs/SOP-1006.md:36: DC021 ERROR last revision history row "A" differs from metadata revision "B"
docs/WI-2001.docx:t1: DC031 WARN review due soon: due 2026-03-20 in 19 days
register.csv:-: DC051 ERROR register path does not exist for SOP-1099: "docs/SOP-1099.md"

Review due (window 30 days)
  OVERDUE   SOP-1004  rev A  due 2025-01-15  -410 days  QA Manager
  DUE SOON  WI-2001   rev B  due 2026-03-20    19 days  Production Lead
```

Text line format: `<path>:<line or ->: <ID> <SEVERITY> <message>`. In Markdown the location is the line number. In .docx it is the paragraph number (`p12`) or the table number (`t1`).

## Metadata block

All seven fields are required: `doc_id`, `title`, `revision`, `effective_date` (YYYY-MM-DD), `owner` (role), `review_cycle_months` (integer 1 to 60), `status` (`draft`, `effective`, or `obsolete`).

Markdown: a front-matter block between two `---` lines at the top, one `key: value` per line. The tool parses it by hand. It is not a full YAML parser.

```
---
doc_id: SOP-1001
title: Demo Label Inspection
revision: C
effective_date: 2025-06-01
owner: QA Manager
review_cycle_months: 24
status: effective
---
# 1 Purpose
```

.docx: the first table in the document. Column 1 holds the field name and column 2 the value. Names match without regard to case, and spaces count as `_` (`Effective Date` matches `effective_date`).

## Profile

`profile.json` is optional. This is the built-in default:

```json
{"required_sections": ["Purpose", "Scope", "Definitions?", "Procedure", "Records", "References", "Revision History"],
 "revision_pattern": "^([A-Z]{1,2}|\\d{1,3})$",
 "reference_pattern": "\\b([A-Z]{2,5}-\\d{3,5})(?:\\s+Rev\\.?\\s*([A-Z]{1,2}|\\d{1,3}))?\\b"}
```

- `required_sections`: the names and the order. A trailing `?` marks an optional section. The tool still checks the order of an optional section when it is present. Change the list to match your own document standard. Keys you leave out keep their default.
- `revision_pattern`: a regular expression for the revision value.
- `reference_pattern`: a regular expression for document references. Group 1 is the document ID. Optional group 2 is the revision.

Pass the file with `--profile profile.json`. Headings are `#` to `###` in Markdown and styles `Heading1` to `Heading3` in .docx. A leading number (`1`, `1.2`, `1.2.`) is ignored. Matching ignores case.

## Checks

| ID | Severity | Check |
|---|---|---|
| DC001 | ERROR | No metadata block |
| DC002 | ERROR | A required metadata field is missing or empty |
| DC003 | ERROR | `revision` does not match `revision_pattern` |
| DC004 | ERROR | Bad `effective_date`, `review_cycle_months`, or `status` |
| DC005 | WARN | Status is `effective` and `effective_date` is after today |
| DC010 | ERROR | A required section is missing |
| DC011 | WARN | Required sections are out of profile order |
| DC012 | WARN | A section heading appears twice |
| DC013 | WARN | A required section has no body text |
| DC020 | ERROR | No revision history table (columns `Revision`, `Date`, `Description`) |
| DC021 | ERROR | Last history revision differs from metadata `revision` |
| DC022 | WARN | Last history date differs from `effective_date` |
| DC014 | WARN | A Markdown code fence never closes (only with `--skip-code`) |
| DC023 | WARN | History dates are not in ascending order |
| DC030 | ERROR | Review overdue (`status = effective` only) |
| DC031 | WARN | Review due within the window (`status = effective` only) |
| DC040 | ERROR | Referenced document is not in the register |
| DC041 | ERROR | Referenced document is obsolete |
| DC042 | WARN | Reference names a revision that differs from the register |
| DC043 | WARN | Referenced document is a draft and this document is effective |
| DC050 | ERROR | Duplicate `doc_id` in the register |
| DC051 | ERROR | Register `path` does not exist |
| DC052 | WARN | A linted file is not in the register |
| DC053 | ERROR | Register revision, status, or effective_date differs from the file |
| DC090 | ERROR | A .docx file cannot be read (bad zip or no `word/document.xml`) |
| DC091 | ERROR / WARN | A .docx has open tracked changes (ERROR when `status` is `effective`, else WARN) |
| DC092 | WARN | A .docx still holds comments |

Reference checks (DC040 to DC043) and register checks (DC050 to DC053) run only with `--register`. Findings sort by path, then location, then ID.

## Opt-in parsing switches

Each switch is off by default. Without it, output and exit codes are the same as before. Turn a switch on with a `lint` option or with a profile key. A bad profile value exits with code 2.

| Option | Profile key | Effect |
|---|---|---|
| `--skip-code` | `"skip_code": true` | Markdown: ignore fenced code and HTML comments |
| `--bold-headings` | `"bold_headings": true` | .docx: a bold paragraph that names a profile section is a level 1 heading |
| `--meta-table first\|any` | `"metadata_table": "any"` | .docx: where the metadata table is |

**Code fences and comments (`--skip-code`).** A line that starts with three or more backticks or tildes opens a fence. The fence closes at a line that starts with the same character at least as many times. The fence lines and the lines between them produce no block. An HTML comment from `<!--` to the next `-->` (on one line or more) also produces no block. A fence that never closes drops the rest of the file and gives DC014. Front matter is read before this step. Example: a fence that holds the line `# Records` does not count as the Records heading, and a reference to a missing document inside the fence is not checked.

**Tracked changes and comments (DC091, DC092).** These two findings need no option. The tool counts `w:ins`, `w:del`, `w:moveFrom` and `w:moveTo` in `word/document.xml`, and `w:comment` in `word/comments.xml`. The tool lints the text as if all insertions were accepted and all deletions were done: `w:ins` text is included and `w:delText` is ignored. The location is `-`.

**Bold headings (`--bold-headings`).** A paragraph with no heading style is a level 1 heading when all of these are true: every run that has text is bold (`w:b`, and its `w:val` is not `0` or `false`); the text has at most 8 words; the text does not end with a period; and the text, without its leading number, equals a profile section name (any case). Other bold text stays body text.

**Metadata table (`--meta-table`).** `first` is the old rule: the first table, with at least one known field name. `any` takes the first table that has at least three known field names. The tool removes that table from the body, as before. If no table qualifies, DC001 fires.

## Review-due math

1. `add_months(date, m)` moves the month by `m` and clamps the day to the last day of the target month. 2024-01-31 + 1 month = 2024-02-29. 2025-01-31 + 1 month = 2025-02-28.
2. `review_due = add_months(effective_date, review_cycle_months)`. `days_left = review_due - today` in calendar days.

`days_left < 0` is overdue. `0 <= days_left <= window` is due soon. The default window is 30 days (`--window DAYS`).

## Register format

`register.csv` has these columns. The `path` is relative to the folder of the register file.

```
doc_id,title,revision,status,effective_date,review_cycle_months,owner,path
SOP-1001,Demo Label Inspection,C,effective,2025-06-01,24,QA Manager,docs/SOP-1001.md
```

`dclint register DIR --out FILE.csv` builds the register from the document metadata, sorted by `doc_id`. Files without a metadata block are skipped and listed on stderr. The command refuses to write into the folder it reads.

## Design notes

- The .docx reader uses `zipfile` and `xml.etree.ElementTree`. It reads `word/document.xml`, walks the `w:body` children in order, and reads `w:p` (text and `w:pStyle`) and `w:tbl` (rows of cell text). A bad file gives DC090 and the run continues.
- Output is deterministic: findings are sorted, and the sample .docx files use fixed zip timestamps, so they are byte-identical on every run.
- The tool never changes a document. It only reads the files it lints.
- The files in `sample_data/extended/` (`CODE-1001.md`, `TRK-1001.docx`, `BLD-1001.docx`, `TBL-1001.docx`) show the opt-in features. `generate_extended()` writes them. They are not part of the main sample set, so `python demo.py` is unchanged.
- The sample set includes planted defects. `FRM-3001.docx` also carries a DC022 warning, and `SOP-1001.md` and `WI-2002.docx` are the two clean files.

## Limits

- No .doc (old binary), no PDF, no editing or fixing. The tool reads tracked changes only as the DC091 count. It lints the accepted text.
- Headings need real heading styles (`Heading1` to `Heading3`), unless you use `--bold-headings`. Even then, only bold paragraphs that name a profile section count, and they count as level 1.
- By default only the first table of a .docx is the metadata table, and it needs at least one known field name. `--meta-table any` searches all tables.
- Markdown parsing is line-based. `--skip-code` skips fenced code and HTML comments. It does not skip indented code blocks or inline code.
- The register is a CSV that you control. It is not a controlled master list.

## Sources for the check topics

ISO 13485:2016 clause 4.2.4 (control of documents) and 4.2.5 (control of records). 21 CFR Part 820 (QMSR, 89 FR 7496), which incorporates ISO 13485:2016 by reference. The .docx elements follow ISO/IEC 29500-1 (Office Open XML).

All data is synthetic. "Acme Demo Devices" and every document ID, name, and date in `sample_data/` are made up.

This tool checks document structure. It does not make a document control process compliant.

## License

MIT. See `LICENSE`.
