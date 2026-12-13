# AI syllabus policy agent

On branch `v10`, record the user-specified operations and their contracts in [docs/workflow.md](docs/workflow.md). The commands below describe the pre-v10 pipeline and can be used when working with its existing outputs. Start v10 work from [HANDOFF.md](HANDOFF.md).

## Current scope

Build a local Node.js pipeline for faithful extraction and structured storage of AI policy evidence from Word and PDF syllabi. Pilot with roughly 200 documents and support roughly 2,000 per semester. Analysis and reporting are later phases. Model inference and the primary unit of comparison are open decisions.

The active phase is ingestion, extraction, and evidence organization. Present relevant passages verbatim with source locations, course metadata, and linked guidance status. Review extraction accuracy and completeness as part of this phase. Defer interpretation of template edits, team decisions, judgments about exemplars, and shared-language recommendations until the analysis phase.

For the **Needs review** workbook queue, present one course at a time with each queued passage on its own line. Wait for **remove**, **skip**, or **save**. Keep decisions and queue order local and keyed to the source evidence. See HANDOFF.md for the current checkpoint.

## Intake and retention

- Run the project from this repository. Use semester intake folders such as `intake-26F/`. The existing fall folder is `intake-26Fall/` and has a Desktop alias. Accept both spellings for that term.
- Accept ZIPs, directories with nested subfolders, and individual files through the same ingestion pipeline. Walk nested folders, preserve relative paths, and unpack archives into temporary staging. Reject archive entries that escape staging.
- Accept files as dropped. Derive term and unit from available metadata and record uncertainty for review. Word and PDF are the target formats, including course-specific Word templates (`.dotx`). Skip spreadsheet workbooks as syllabus inputs, including those inside ZIPs. Use one named course offerings workbook in the top level of the semester intake solely for coverage. Report unsupported formats and partial extraction.
- Box holds the originals. Store the complete extracted text and structured records locally. Record the original filename, relative path, content hash, and Box reference when available.
- Write the SQLite corpus and extracted text under `data/`, run reports under `reports/`, and temporary staging under `work/`. Keep corpus files, exports, and local credentials out of Git.
- Make retries safe and preserve human corrections. Reconcile each batch as imported, already present, intentionally skipped, or unresolved. Verify saved outputs by reading them back. Provide an explicit purge operation for verified inputs only. Preserve the intake folder and any new arrivals or unresolved items.

## Evidence and metadata

- Extract the complete document and preserve recoverable structure and source locations. Check PDF reading order and use OCR where necessary. Record gaps.
- Capture verbatim passages from dedicated AI sections and other relevant syllabus sections, including assignments and academic integrity. Keep context, scope, exceptions, and a source locator for each passage.
- Record links to external guidance and how the syllabus refers to them. Capture retrieved policy text and retrieval details when accessible. Track unavailable guidance separately from cases with no policy detected.
- Collect course title, number, section, department, program, semester, year, modality, assessment types, and course outcomes. Preserve source wording alongside normalized fields.
- Keep period-appropriate policy templates and their provenance available for later comparisons.

## Later analysis

Compare policies with versioned templates, identify candidates for shared wording, and curate exemplars across policy positions using criteria to be developed. Examine patterns by level, department, program, term, outcomes, assessment types, and modality. Preserve evidence so analyses can be rerun without extracting the original documents again.

## Current command

Run `node bin/inventory.mjs <folder-or-file>` to inspect a local intake batch. It emits JSON and lists ZIP members without extracting them. A partial result exits with status 1. Inventory identifies candidates by extension and does not establish file integrity, provenance, or eligibility for purge.

Run `python3 bin/extract.py <file>` to extract an individual syllabus, or add `--member <exact-path>` for a ZIP input. Treat extraction review flags as unresolved until the output has been checked against the source. PDF OCR and Word layout fidelity are still pending. DOCX hyperlink elements and hyperlink fields retain their labels and external targets. Fields without a recoverable destination are flagged for review.

Run `node bin/pilot.mjs intake-26Fall` for a resumable sample extraction. Verify the manifest and keep intake files until outstanding fidelity issues are resolved.

Convert legacy `.doc` inputs to a disposable `.docx` using LibreOffice before extracting. Keep the original source path and digest in the result and verify converted output against the legacy source. Flag plain-text fallback when the converter is unavailable.

Use the local Python environment with requirements.txt for bordered PDF tables. Keep PDF page text alongside table geometry, and verify inferred schedule continuations and outlying cells against the original.

Keep extraction flags as evidence. Routine checks stay in the notes. Use `node syllabi-review` for the latest interactive review, `node syllabi-review <manifest>` for a specific batch, `node syllabi-review list <manifest>` for JSON output, and `node syllabi-review stats` to inspect outcomes by rule version and confidence. When tuning a rule based on reviewed evidence, increment its version. A confirmed or corrected review closes the corresponding item without altering the raw extraction.

## Interactive source verification

- Press a to accept as extracted. This means the result is usable as shown. Record a correction when it needs a change. Keep the default evidence preview short and put complete evidence behind the paginated action.
- Open source opens a loose original or stages the selected ZIP member as a temporary copy. For PDF evidence with page numbers, open a temporary excerpt and display its original page numbers. Word link evidence provides a search label.
- When checking the interactive preview, include a PDF inside a ZIP with outlying cells across several pages.

Run `node bin/pilot.mjs intake-26Fall --all` to process the intake available so far. Print a dated report in the terminal and save Markdown and JSON manifests under `reports/`. Compute coverage as distinct matched course codes divided by distinct courses in the semester's top-level offerings workbook. Attribute courses to the roster's owning academic units and list units alphabetically by abbreviation at the bottom in **Coverage by unit** for undergraduate courses and **Graduate coverage by unit** for graduate courses. Include every unit with roster courses at that level, including zero captures, and end each section with a subtotal. Maintain the reusable roster-label key in `bin/owning-unit-abbreviations.json`. Keep ambiguous matches in the manifest and separate file counts from course counts. Mark policy counts pending until policy evidence is available.

For policy evidence, scan the entire extracted syllabus across every page and Word part, including tables, text boxes, headers, footers, footnotes, and endnotes. Use the policy pilot report to validate detection before publishing policy counts. Keep indirect language, source gaps, and unfetched external references visible.

Report undergraduate before graduate. Classify a syllabus as graduate when a course it explicitly covers is numbered 5000 or above, including a shared 4000/5000 syllabus. Count each distinct syllabus once. Separately group roster coverage by each course code’s own number. Keep uncertain syllabus levels unclassified. For Fall 2026, graduate syllabi are exempt from the LAS template and AI-policy requirements. Continue extracting them in full.

## Project continuity

Read CONTEXT.md for project objectives, decisions and rationale, and open questions. Read HANDOFF.md for the latest working state and restart point. When conversation context grows long, before starting a fresh session, or after a significant decision or milestone, refresh CONTEXT.md and update HANDOFF.md if the restart point has changed.

On `v10`, run `node bin/checkpoint.mjs` after those updates to save a dated summary and the full chat transcript through that point. See [README.md](README.md#chat-checkpoints) for the transcript source and bundle location.
