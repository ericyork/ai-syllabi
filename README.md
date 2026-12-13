# AI Syllabus Policy Agent

A local Node.js project for extracting AI policy language from Word and PDF syllabi and building a searchable research corpus. The first phase focuses on faithful text extraction, traceable policy passages, and course metadata. Later phases will compare policies with template language, identify exemplary policies and candidates for shared wording, and report patterns across courses and semesters.

## Local workspace

| Path | Purpose |
| --- | --- |
| `intake-26F/` | Convention for fall 2026 intake. The existing folder is `intake-26Fall/` and is accessible through the Desktop alias. |
| `data/` | Planned home of the SQLite database and retained text extractions. |
| `reports/` | Planned home of batch manifests and verification reports. |
| `work/` | Temporary staging for unpacking and extraction. |

Drop ZIPs, folders, and individual syllabi into the semester intake folder as received. The planned importer will traverse nested directories, track source locations and Box references when available, and verify results before inputs qualify for purge. Box is the archive for the originals.

## Inventory intake

Run a read-only inventory from the repository:

```sh
node bin/inventory.mjs intake-26Fall
node bin/inventory.mjs /path/to/drop.zip
node bin/inventory.mjs /path/to/syllabus.docx
```

The command prints JSON. It walks nested folders and lists ZIP members without extracting them. It identifies Word and PDF candidates by extension, including Word templates (`.dotx`). It skips spreadsheet workbooks and reports other unsupported or unreadable entries. A partial inventory exits with status 1 and still prints its report.

## Extract one syllabus

Use Python 3.11 or newer. For bordered PDF table recovery, create the local environment and install the table parser:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

PDF extraction uses Poppler’s `pdftotext` and `pdfinfo`, and legacy Word conversion uses LibreOffice’s `soffice`. Legacy `.doc` inputs are converted to a temporary `.docx` before extraction, then the temporary file is removed. The record retains the original source and fingerprint. When LibreOffice is unavailable, macOS `textutil` provides flagged plain text that can be reprocessed after installation.

```sh
python3 bin/extract.py /path/to/syllabus.docx
.venv/bin/python bin/extract.py /path/to/syllabus.pdf
python3 bin/extract.py /path/to/drop.zip --member "subfolder/syllabus.docx"
```

The command emits JSON with a SHA-256 digest, source path, text blocks, and review flags. DOCX blocks carry Word package part and paragraph locators and recover labels and destinations for external hyperlink elements and hyperlink fields. Word tables also carry explicit rows and cells, paragraph references, and merge markers. PDF blocks carry page numbers and any link targets reported by Poppler for that page. Bordered PDF tables include page coordinates, cell text, and row and column spans. Schedule continuations are linked only when weekday headers and adjacent-page border geometry support the match. Review the output against the source for reading order and completeness.

## Run the extraction pilot

```sh
node bin/pilot.mjs intake-26Fall
```

The pilot selects up to two candidates per format from the loose files and from each ZIP. It saves extractions under `data/extracted/` and one manifest per run under `reports/`. Unchanged sources with readable results are reused. The intake folder is retained.

## Process the available intake

```sh
node bin/pilot.mjs intake-26Fall --all
```

Rerun this as files arrive. The command prints a dated report in the terminal and saves the same report as Markdown alongside a JSON manifest in `reports/`. Reports use names such as `batch-12-12-26.md` and `pilot-12-12-26.md`. Another run of the same type on that date adds `-02`, then `-03`, and so on. Add `--json` for a machine-readable summary on stdout.

Put one `Course Offerings.xlsx` workbook at the top level of the semester intake folder. A filename can include the term and college, as in `2026fall LAS course offerings.xlsx`. Other workbooks are ignored. The roster must have `Course`, `Academic Period`, and `Owning Academic Unit` columns and cover one term.

The report divides distinct roster courses with a matched syllabus by all distinct courses in the workbook. It reports file counts separately, so duplicate documents and multiple sections cannot inflate the percentage. Course matches use explicit course labels, leading headings, or a clear filename. Unidentified and conflicting matches stay out of the numerator and are recorded in the manifest. The bottom of the report lists undergraduate courses in **Coverage by unit** and graduate courses in **Graduate coverage by unit**. Each section lists owning units alphabetically by abbreviation, including units with zero captured courses at that level, and gives a subtotal. Unit counts appear as `STAT (30 of 53 captured)`. The reusable key is `bin/owning-unit-abbreviations.json`, and the manifest retains the original roster labels. AI policy counts remain pending.

Full intake reports include a verified AI-policy template comparison above the coverage sections when the comparison was generated from the same undergraduate syllabus set.

The academic-level table lists undergraduate first. A syllabus covering any course numbered 5000 or above is graduate, including a shared 4000/5000 syllabus. The syllabus counts deduplicate by file content. The separate roster coverage column groups course codes by each code’s own number, so a shared syllabus can capture codes in both rows.

## Review a pilot batch

From the repository directory, run the short command to review the latest intake manifest. Pass a manifest path to review an older batch.

```sh
node syllabi-review
node syllabi-review reports/pilot-EXAMPLE.json
```

Choose **a** to accept the extraction as shown, **x** to record a correction, or **u** to save an unresolved item. If an outlying cell does not change the table’s meaning, choose **a**. Choose **o** to open the source, **e** to page through the full evidence, **s** to skip without recording anything, or **q** to quit.

For a PDF with affected pages, **o** opens a temporary excerpt and prints the original page numbers. When the source is in a ZIP, the reviewer stages only the selected member. Word files open in the default application, and a searchable label is shown when the evidence has one. Outcomes save as you go. Rerun the command to resume. The `list` and `record` commands below are also available for scripts or individual entries.

```sh
node syllabi-review list reports/pilot-EXAMPLE.json
node syllabi-review record reports/pilot-EXAMPLE.json REVIEW_ID confirmed
node syllabi-review record reports/pilot-EXAMPLE.json REVIEW_ID corrected "Describe the correction and its evidence"
node syllabi-review stats
```

The queue groups questions by document and puts failed or incomplete extractions first. Below-threshold inferences and nonempty cells outside a detected grid also get queued. The remaining observations stay in the extraction notes. Confidence is ordinal. Review findings accumulate under `data/review-feedback/`. A correction closes the queue item and records its details for future use. The extraction itself remains the original evidence.

Use the outcome counts to tune individual rules in `bin/review-rules.mjs`. Increment a rule's version when changing it so new decisions can be evaluated alongside historical results. Use `unresolved` to leave an issue open.

## Pilot AI-policy extraction

```sh
.venv/bin/python bin/policy-pilot.py reports/batch-12-12-26.json --refresh
```

The pilot selects up to 12 distinct syllabi from different sources and formats, including some with direct AI mentions, indirect wording, and no candidate found. It scans every extracted text block and saves exact candidate wording, source locations, and relevant link targets in a dated JSON report. `--refresh` reads the selected originals again to include Word footnotes and endnotes. The report identifies source gaps and unfetched links. Candidates need review before they are counted as policies. The pilot uses the intake manifest's syllabus-level classification and shows outcomes separately for undergraduate and graduate syllabi. For Fall 2026, graduate template and AI-policy requirements are marked not required. Other terms need their own requirement information.

To test expanded vocabulary on the same sample, run `.venv/bin/python bin/policy-pilot.py INTAKE_MANIFEST --compare POLICY_PILOT_REPORT`. It compares both searches against the same saved text and reports only additional candidates. Broad terms such as automation and robotics require nearby rule and coursework language.

## Export the evidence index

From the repository root, use the saved full policy-search report to build a filterable Excel workbook.

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python bin/evidence-index.py reports/policy-search-full-12-12-26.json \
  --ocr reports/stat-5279-ocr-12-12-26.json \
  --output reports/ai-policy-evidence-index-26F.xlsx
```

The **Passages** tab uses the edited Excel layout, starting with Level, Course, Verbatim passage, Heading, and Source file. It also shows the source location and course identification evidence. Linked guidance remains in the saved search report and on the review tabs where applicable. Standalone AI headings without linked guidance are omitted from the passage list. Headings and list introductions can still appear as context. Clear readings, schedule entries, assignment topics, and course descriptions appear on the **Course context** tab with the reason they were moved. Assignment instructions about how students may or must use AI stay in **Passages**. The **Needs review** tab retains ambiguous passages with their source locations, passage IDs, and reasons for review. Use `--include-ambiguous` to put those rows back in **Passages**. The **Syllabi** tab includes every distinct source in the search, with its passage count and extraction status. The optional `--ocr` argument adds a reference to a saved OCR supplement for that source. **Search match** describes how the passage was detected. The index uses saved evidence and can be regenerated after processing an updated intake. Course identifiers found in the document remain visible even when the roster has no match. Separate columns retain roster matches, course-like filename text, and the course identification status.

### Course-by-course evidence review

The planned review groups **Needs review** by course and presents one course at a time with one verbatim passage per line. At course level, **remove** clears those rows from the review tab, **skip** moves them to the end of the queue, and **save** places them in the matching course block on **Passages**. The review is paused at its first course. See [HANDOFF.md](HANDOFF.md) for the restart point and implementation status.

## Status

Inventory, single-document extraction, and a resumable local pilot are available. The fall 2026 pilot saved 14 extractions and reused all 14 on rerun. A prioritized queue supports confidence thresholds and recorded review outcomes. OCR, external document retrieval, database writes, and purge are pending.
