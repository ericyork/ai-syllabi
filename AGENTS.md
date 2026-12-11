# AI syllabus policy agent

## Current scope

Build a local Node.js pipeline for faithful extraction and structured storage of AI policy evidence from Word and PDF syllabi. Pilot with roughly 200 documents and support roughly 2,000 per semester. Analysis and reporting are later phases. Model inference and the primary unit of comparison are open decisions.

## Intake and retention

- Run the project from this repository. Use semester intake folders such as `intake-26F/`. The existing fall folder is `intake-26Fall/` and has a Desktop alias. Accept both spellings for that term.
- Accept ZIPs, directories with nested subfolders, and individual files through the same ingestion pipeline. Walk nested folders, preserve relative paths, and unpack archives into temporary staging. Reject archive entries that escape staging.
- Accept files as dropped. Derive term and unit from available metadata and record uncertainty for review. Word and PDF are the target formats. Report unsupported formats and partial extraction.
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
