# AI syllabus policy agent

Start v10 work from [HANDOFF.md](HANDOFF.md). Record user-specified operations and their input and output contracts in [docs/workflow.md](docs/workflow.md). Use the archived workflow on `main` to consult previous commands and implementation details.

## Current scope

Build a local Node.js pipeline for faithful extraction and structured storage of AI policy evidence from Word and PDF syllabi. Pilot with roughly 200 documents and support roughly 2,000 per semester. Analysis and reporting are later phases. Model inference and the primary unit of comparison are open decisions.

The active phase is ingestion, extraction, and evidence organization. Present relevant passages verbatim with source locations, course metadata, and linked guidance status. Review extraction accuracy and completeness as part of this phase. Defer interpretation of template edits, team decisions, judgments about exemplars, and shared-language recommendations until the analysis phase.

For the **Needs review** workbook queue, present one course at a time with each queued passage on its own line. Wait for **remove**, **skip**, or **save**. Keep decisions and queue order local and keyed to the source evidence. See HANDOFF.md for the current checkpoint.

## Intake and retention

- Run the project from this repository. Use semester intake folders such as `intake-26F/`. The existing fall folder is `intake-26Fall/` and has a Desktop alias. Accept both spellings for that term.
- Accept ZIPs, directories with nested subfolders, and individual files through the same ingestion pipeline. Walk nested folders, preserve relative paths, and unpack archives into temporary staging. Reject archive entries that escape staging.
- Accept files as dropped. Derive term and unit from available metadata and record uncertainty for review. Word and PDF are the target formats, including course-specific Word templates (`.dotx`). Skip spreadsheet workbooks as syllabus inputs, including those inside ZIPs. Use the top-level semester Course Offerings workbook as the input to Task 1 Intake and as the roster source for coverage. Report unsupported formats and partial extraction.
- Box holds the originals. Store the complete extracted text and structured records locally. Record the original filename, relative path, content hash, and Box reference when available.
- Keep one canonical copy and one source path per byte-identical syllabus. Use the content hash to count distinct syllabi and keep original intake files available.
- Write the SQLite corpus and extracted text under `data/`, run manifests and reconciliation JSON under `reports/`, and temporary staging under `work/`. Publish the current directory, reconciled workbook, and Markdown coverage report at the top of `cannonical<term>/`. Move superseded workbooks and coverage reports into `archived-workbooks/` and `archived-reports/` there after the new outputs verify. Keep corpus files, exports, and local credentials out of Git.
- Make retries safe and preserve human corrections. Reconcile each batch as imported, already present, intentionally skipped, or unresolved. Verify saved outputs by reading them back. Provide an explicit purge operation for verified inputs only. Preserve the intake folder and any new arrivals or unresolved items.

## Evidence and metadata

- Extract the complete document and preserve recoverable structure and source locations. Check PDF reading order and use OCR where necessary. Record gaps.
- Capture verbatim passages from dedicated AI sections and other relevant syllabus sections, including assignments and academic integrity. Keep context, scope, exceptions, and a source locator for each passage.
- Record links to external guidance and how the syllabus refers to them. Capture retrieved policy text and retrieval details when accessible. Track unavailable guidance separately from cases with no policy detected.
- Collect course title, number, section, department, program, semester, year, modality, assessment types, and course outcomes. Preserve source wording alongside normalized fields.
- Keep period-appropriate policy templates and their provenance available for later comparisons.
- Extract Board of Regents syllabus versions for source fidelity. Omit them from issue review, syllabus coverage, and other syllabus statistics.

## Later analysis

Compare policies with versioned templates, identify candidates for shared wording, and curate exemplars across policy positions using criteria to be developed. Examine patterns by level, department, program, term, outcomes, assessment types, and modality. Preserve evidence so analyses can be rerun without extracting the original documents again.

## Extraction and reporting requirements

- Convert legacy `.doc` inputs to a disposable `.docx` using LibreOffice. Keep the original source path and digest and check the converted output against the source. Flag plain-text fallback when the converter is unavailable.
- Preserve table contents as source-located plain text. When probable column headings are recoverable, label the beginning of the table with the comma-separated headings followed by `(Table)`. Use Word's existing table markup or clues in PDF page text and OCR. Skip PDF table geometry detection for new runs. Preserve external hyperlink labels and destinations in Word and flag fields without a recoverable destination.
- Keep extraction flags and raw evidence. Keep the default review preview short and allow full evidence to be paged. Record acceptances and corrections separately, and increment a rule's version when tuning it from feedback. Review archived PDF members with page-specific issues using original page numbers.
- Scan the entire extracted syllabus for policy evidence, including tables, text boxes, headers, footers, footnotes, and endnotes. Validate detection before reporting policy counts. Keep indirect language, source gaps, and unfetched external references visible.
- Compute coverage using distinct matched course codes and distinct roster course codes. Attribute coverage to the roster's owning units, including units with zero captures. Group the roster by each course code's own level. List units alphabetically by abbreviation and include a subtotal for each level. Keep ambiguous matches and distinguish file counts from course counts.
- Report undergraduate before graduate. Classify a syllabus as graduate when it explicitly covers a course numbered 5000 or above, including a shared 4000/5000 syllabus. Count each distinct syllabus once and leave uncertain levels unclassified. Fall 2026 graduate syllabi are exempt from the LAS template and AI-policy requirements and still need full extraction.
- Use the Workday Course Offerings report as the authority for confirmed course and section metadata in reports. Preserve conflicting syllabus wording as source evidence. Use confirmed roster matches for coverage and leave uncertain sections open.

## Project continuity

Read CONTEXT.md for project objectives, decisions and rationale, and open questions. Read HANDOFF.md for the latest working state and restart point. When conversation context grows long, before starting a fresh session, or after a significant decision or milestone, refresh CONTEXT.md and update HANDOFF.md if the restart point has changed.

On `v10`, run `node bin/checkpoint.mjs` after those updates to save a dated summary and the full chat transcript through that point. See [README.md](README.md#chat-checkpoints) for the transcript source and bundle location.
