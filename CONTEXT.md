# Project context

## Decision to rebuild

On December 13, 2026, the user started `v10` as an experimental rewrite of the AI syllabus policy agent. The user will specify the order of operations. Each operation should document its inputs, outputs, and completion criteria alongside the code that implements it. Keep the file tree small and make it possible to resume design and implementation from saved context.

Build in the existing local checkout with its Node.js and Python setup, document utilities, ignore rules, and data paths. Keep the prior implementation accessible while choosing which modules to reuse. The pre-v10 implementation, operating guide, project context, and handoff are pinned at Git commit `57aefd5` and bundled in `work/archive/pre-v10-57aefd5.bundle`.

After the Task 1 trial, the unused pre-v10 commands and modules were retired from the tracked v10 tree. Recover reusable implementation from `main` or the bundle as later tasks are specified. The v10 checkout uses the existing intake, checkpoints, and Python environment.

## Evidence carried forward

The Fall 2026 source files are in `intake-26Fall/`. The previous corpus, template baseline, review feedback, and reports are archived in `../ai-syllabi-pre-v10-archive/`. The archive keeps their original `data/` and `reports/` paths and includes a SHA-256 index of all 1,715 files. The predecessor handoff records their provenance and open work. See `git show 57aefd5:HANDOFF.md`. The existing workbook review is paused at ADVRT 3340, before any course decisions.

The standing evidence and retention requirements are in [AGENTS.md](AGENTS.md). Decisions about the new sequence, data contracts, and use of existing outputs belong in [the workflow spec](docs/workflow.md).

## Chat continuity

At project milestones and session transitions, save a dated summary with the full chat transcript. The user selected this format on December 13, 2026. Checkpoints are local and Git-ignored.

The user asked to save handoffs, bundled checkpoints, and Git updates about one-quarter as often. Batch routine review decisions and save continuity at larger milestones or an explicit pause.

## Task 1 Intake

The semester Course Offerings workbook is the first required input. Save the formatted course directory at the root of the semester’s canonical folder. Task 1 makes a sortable directory with every unique section represented in one tab. Graduate status takes priority. Within undergraduate courses, Instructional Format and lecture-linked discussions determine routing into Undergraduate, Labs, or Experiential. Independent Study, Internship, Research, and remaining Arranged sections go to Experiential. The [Task 1 contract](docs/workflow.md#task-1-intake) records the detailed rules and revised Fall 2026 counts.

The user's Fall 2026 Undergraduate tab supplies the formatting for future workbooks. Apply its fonts, gray palette, widths, and short labels to every tab. The dark gray border follows each owning-unit group's perimeter, with lighter course dividers inside and white and light gray striping by course. Display owning unit abbreviations, sort by those abbreviations, and separate meeting times with a middle dot. All 42 Fall 2026 owning units matched the existing project key.

## Task 2 Duplicate

Task 2 creates a structured Markdown and JSON pair per byte-unique syllabus, starting with legacy Word, then PDF, then DOCX and other Word materials. Mirror the retained source paths under `cannonical<term>/markdown/` and `cannonical<term>/json/`. Move graduate syllabi, including cross-listed undergraduate and graduate documents, into `grad/` at their source folder level. Keep one path per content hash. Use Task 1 metadata and preserve the source evidence for uncertain matches. Verify both copies. Leave excluded spreadsheets and images in intake. Use explicit cleanup mode for ZIP archives after verified unpacking.

The Fall 2026 run verified 496 canonical pairs from 546 intake files. The user designated the Workday Course Offerings report as authoritative for matched course and section data in reports. Keep syllabus wording intact, record explicit all-sections coverage, leave uncertain sections unknown, retain partial matches, and assign term from the intake. Preserve the extracted Board of Regents versions and exclude them from review and all syllabus statistics. The Fall 2026 unmatched-course review is complete. The eligible set has 27 section-unknown flags. Prefer the course designator and retain other course references as source evidence. The [Task 2 contract](docs/workflow.md#task-2-duplicate) records the schema, cleanup, and results.

For future syllabus reports, list confirmed syllabus course codes absent from the semester’s Workday Course Offerings separately. Use the confirmed source evidence in canonical JSON and count those codes separately from Workday coverage.

## Task 3 Reconcile

Task 3 applies the agreed review rules to verified canonical evidence, records Workday section matches and separate confirmed syllabus codes, and surfaces any remaining decisions. The initial Fall 2026 run is saved in `reports/reconciliation-F26.json`. Keep one-off decisions by content hash and version changes to reusable review rules. See the [Task 3 contract](docs/workflow.md#task-3-reconcile).

For the additional Fall 2026 batch, the user requested timestamped versions of changed outputs and chose the local filename format `mmm-dd-yy_h-mm(am|pm)`. Use one timestamp per run and keep earlier outputs. Task 2 added 324 unique syllabi in the December 14 English batch. The user confirmed the first cases and authorized applying the same evidence checks to the remaining cases in the batch. All 13 items are resolved. The final reconciliation reports 1,040 Workday sections and 493 distinct courses, with 27 accepted section unknowns carried forward. See [HANDOFF.md](HANDOFF.md) for the versioned paths and restart point.

## Efficiency work

Keep Tasks 1–3 as workflow checkpoints. Have Task 1 normalize Workday into a shared semester roster snapshot and generate the formatted workbook from it. Have Task 2 retain extracted text, locators, tables, links, and OCR by source digest and extractor version. Have Task 3 match that evidence against the roster and store decisions separately. Local SQLite can hold the roster, evidence, and review state. Continue publishing the verified Markdown, JSON, and Excel outputs.

Use a single update command with separate reuse rules. A new source needs extraction and matching. A changed roster needs matching from stored evidence. A review decision needs to update only the affected syllabus. A formatting change needs to rerender the affected export. Reuse the archive journal on verified retries, and keep full checks for new or changed inputs, audits, and purge. Group similar review cases with their individual evidence before applying decisions.

The December 14 measurements put PDF work first for compute savings. Of 4,817 pages in 389 PDFs, 677 ran through OCR. Three heavily scanned samples spent 7–9 seconds each on OCR and 4–7 seconds on table detection, with no tables found. The 820-document metadata replay took about 1.1 seconds before source hashing and writes, even though only 13 pairs needed updates. Reconciliation and workbook read-back verification each took about half a second in isolation. An isolated retained-ZIP replay took about 1.3 seconds and wrote roughly 404 MiB of scratch data. These local measurements cover individual steps and a small PDF sample.

Start by splitting reuse rules and validating a replay of the December 14 review. It should reproduce 1,040 confirmed Workday sections across 493 courses while changing only the 13 affected pairs and calling no converters or OCR. Then time a fresh mixed batch and test cheaper PDF table detection against the existing page geometry and schedule continuation evidence before adopting it.

The incremental branch implements the single update command, shared SQLite roster and extraction snapshots, per-syllabus matching invalidation, archive journal reuse, and grouped reconciliation review. The controlled December 14 replay reused 807 pairs, updated only the 13 reviewed pairs, ran zero extractions, and reproduced the expected coverage. An isolated mixed batch also verified that a new PDF can be extracted while an existing Word syllabus is rematched, and that a missing export can be rebuilt from cached evidence. The line-based PDF table detector now skips pages with fewer than two borders in either orientation and releases each page's parsed objects after processing. Twelve sampled PDFs reproduced the saved table results. The final unchanged Fall 2026 run reused all 820 pairs.

The first fresh batch on the incremental branch added 32 Psychology syllabi at `dec-14-26_3-59pm` and reused all 820 prior pairs. PDF table detection remained the most expensive PDF substage in a separate serial check. The batch identified repeated archive-member hashing, an image schedule with flattened OCR, and two source term discrepancies. The observations and source links are in the [local batch notes](reports/batch-notes-F26_dec-14-26_3-59pm.md).

The user accepted both Psychology source date discrepancies for Fall 2026 reporting and chose plain-text tables for this project. Current exports add probable comma-separated column headings followed by `(Table)` and preserve the extracted text and OCR. The `dec-14-26_4-19pm` run migrated all 852 pairs from verified saved evidence without another extraction pass. Inventory reused 356 hashes verified in the archive phase. Earlier exports retain any table geometry they contained.

The user directed that every listed Workday candidate in the accepted Fall 2026 section exceptions count as covered. The scope is recorded for 26 syllabus hashes. The `dec-14-26_4-48pm` run added 218 covered sections and 30 covered courses, reaching 1,295 sections and 544 courses. The user then confirmed that Dishman's filename overstated what his syllabus covered. The `dec-14-26_4-55pm` run removed MUSIC 3180G from his coverage, retained the filename evidence and his five confirmed sections, and cleared the remaining accepted section unknown. Prior coverage of MUSIC 3180G-01 and -02 comes from independently matched syllabi. Section 03 remains uncovered.

The reconciled workbook uses the four Workday tabs **Courses**, **Experiential**, **Labs**, and **Graduate**. Each roster section appears once. **Copied?** is right-aligned on every tab, and all tabs share the user-approved Unit column width.

The user directed that undergraduate MATH Discussion sections go to **Labs** and count as covered when a verified lecture syllabus is available for the same course. Task 3 ruleset v2 records the supporting lecture section and pair. The December 15 9:00 a.m. run moved all 181 MATH discussions, added coverage for 177, and retained one direct match. The three MATH 2300 discussion sections have no covered lecture. The rebased layout preserves the existing display titles.

The user then extended discussion routing across units. Task 3 ruleset v3 applies the same lecture coverage rule to any undergraduate Discussion section with an offering in Lecture format under the exact same Workday course code. The 9:49 a.m. run moved 278 more sections to **Labs**. Across all 459 lecture-linked discussions, 16 have direct matches, 322 are covered through a lecture, and 121 remain uncovered. Total coverage reached 1,617 sections across 544 Workday courses.

The December 15 Criminal Justice and Sociology intake added 39 syllabi. The user confirmed all syllabus designations in this review with no Workday offering for the off-roster list and approved reporting SOC 2760X-01 for a syllabus that says SOC 2760. Ruleset v4 now checks future Workday X suffix matches against the syllabus title, instructor, and section scope while retaining the original designation. The review closed at `dec-15-26_10-23am` with 1,656 covered sections across 580 courses, 28 off-roster syllabus codes, and zero open items.

## December 17 restart

Before the December 17 intake, the verified Fall 2026 run was December 15 at 10:53 a.m. It has 891 verified syllabus pairs, 851 reporting-eligible syllabi, 1,656 covered Workday sections across 580 courses, and no unresolved syllabi, unknown sections, or open reconciliation items. The report links all 28 off-roster codes to canonical Markdown and original intake files. Eleven codes have Workday equivalents already counted under the roster code. The user directed that the other 17 codes be filed on **Cancelled**, which has 20 syllabus section rows with bold numeric zero enrollment and a copied status. The rows preserve the syllabus and any reviewed or inferred field values. Workday coverage excludes them.

The incremental workflow publishes the current workbooks and Markdown coverage report under `cannonicalF26/` and moves superseded exports into its archive folders after read-back verification. The active phase is ingestion, extraction, and evidence organization. The historical policy-passage workbook queue is still paused at ADVRT 3340. See [HANDOFF.md](HANDOFF.md) for the restart paths and branch state.

## December 17 BBMB and genetics intake

The snapshot now separates departments and programs below 5% course coverage and identifies partial coverage. The 12:50 p.m. run verified 937 pairs after adding 46 unique documents from 48 incoming files. Two new Board of Regents documents were excluded. The current 895 reporting records include a BCBIO 4900 sample agreement alongside its course document. Coverage is 1,685 sections across 604 courses. All extraction flags are clear after a targeted LibreOffice retry. The 12:52 p.m. run applied both approved section decisions for GEN 1100 and BBMB 3120, bringing coverage to 1,687 sections and 605 courses. Twelve metadata cases remain open. See HANDOFF.md for review evidence and current output links.

The December 17 12:57 p.m. run introduced **OutsideLAS** under Task 3 ruleset v6. GENET 5910 and GENET 6920 are absent from the LAS roster. Keep their three graduate documents and group both 6920 sources under 01. Leave the 5910 section and both enrollments blank. The extracted text, four Workday tabs and Cancelled tab matched the previous run. Coverage remains 605 courses and 1,687 sections. Nine review cases remain.

The 1:02 p.m. run added seven BBMB syllabi to OutsideLAS. Ownership remains unconfirmed. The BCB/BBMB 5920 syllabus supports two codes and counts as one document. All source text and Workday coverage stayed unchanged. GEN 6990 and GDCB 6900 remain open.

The December 17 1:03 p.m. run closed the batch. The user confirmed GEN 6990 as BBMB 6990-06 and GDCB 6900 as GDCB 6960-01, both graduate. Ruleset v7 preserves the BCBIO 4900 agreement as a supplement linked to its parent by source hash and excludes it from review and counts. The parent alone covers section 01. Only three pairs changed and the extracted texts were verified unchanged. Of 937 pairs, 894 syllabi count (805 undergraduate and 89 graduate). Workday coverage reached 1,689 sections across 607 courses with no open items.

## December 17 policy evidence pilot

The user approved starting Task 4 with a 50-syllabus development sample. Store all overlapping passage classifications for later searches. Distinguish AI use rules from subject matter, readings and activities, and AI-specific misconduct from general integrity. Capture disclosure requirements, methods, formats and verbatim wording, distinguishing silence from an express waiver. Use the August 2026 template for later comparison. Verbatim includes formatting changes and Independent absorbs unresolved cases with uncertainty retained. Stance uses five points and detail uses Low, Medium and High. Defer common-language and exemplar work until Tasks 4–7 are complete. The eventual matrix has three detail rows and five stance columns. See docs/workflow.md for the contract and validation plan.

For policy review, show page and paragraph within that page for both Word and PDF. Exclude headings and blank lines. Use the saved LibreOffice render for reproducible Word pagination and preserve the underlying evidence identifiers separately.

The four AI-related Categories are AI-related readings, Assignments about or with AI, AI as part of the course outcomes and AI Policies. Preserve scheduled assignments and recheck earlier removals for other uses. A removal applies to Policies only. The classifications attached to a policy are now Tags. Develop the detailed schema only for Policies for now. Retain the other categories with shared evidence fields until their schemas are designed.

GEOL 1000L established how to handle a single policy split across pages. Keep both original fragments and IDs, show one reviewed policy with the location range, and include the continuation in disclosure wording.

RUS 3700 p11, para4 establishes the Tag **Openness to policy revision** for expressed willingness to reconsider AI rules. It can coexist with Policy rationale.

INTST 2350 establishes the treatment of standalone policy headings. Preserve them as searchable structural metadata attached to the relevant passages and exclude them as independent policy records.

FRNCH 3010 establishes two policy Tags. Examples of acceptable use identifies concrete permitted practices. Pedagogical guidance captures advice on how to use AI to support learning. They can coexist with Policy rationale.

IE 3610 / STAT 3610 establishes the Data privacy and confidentiality Tag for restrictions on sharing client, personal, proprietary or otherwise protected information with AI tools.

LING 6300 / ENGL 6300 establishes Examples of prohibited use for specific restricted activities. A single policy can have both example Tags and also document an assignment. Preserve the raw OCR alongside reviewed corrections.

MUSIC 3020 establishes AI citation requirements, AI use limits and AI detection. Keep formal citation distinct from disclosure. An optional appendix and required APA references can apply to different parts of a course.

PSYCH 5600 establishes Unresolved template language and Potentially conflicting instructions. Save the evidence and related passage IDs while keeping the policy interpretation unresolved and the applicability of disclosure unclear.

The Task 4 development queue is complete. STAT 5101 established Independent mastery, AI verification and AI use assessed. Keep rubric criteria distinct from disclosure instructions. Its page 12 policy is one section with four ordered evidence records. Full-document and unseen-source validation remain open.
