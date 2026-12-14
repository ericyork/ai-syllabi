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

The semester Course Offerings workbook is the first required input. Save the formatted course directory at the root of the semester’s canonical folder. Task 1 makes a sortable directory with every unique section represented in one tab. Graduate status takes priority. Within undergraduate courses, Instructional Format controls the Independent Study, Labs, and Experiential and Internship tabs. Remaining Arranged sections go to Experiential and Internship. The [Task 1 contract](docs/workflow.md#task-1-intake) records the detailed rules and revised Fall 2026 counts.

The user's Fall 2026 Undergraduate tab supplies the formatting for future workbooks. Apply its fonts, gray palette, widths, and short labels to every tab. The dark gray border follows each owning-unit group's perimeter, with lighter course dividers inside and white and light gray striping by course. Display owning unit abbreviations, sort by those abbreviations, and separate meeting times with a middle dot. All 42 Fall 2026 owning units matched the existing project key.

## Task 2 Duplicate

Task 2 creates a structured Markdown and JSON pair per byte-unique syllabus, starting with legacy Word, then PDF, then DOCX and other Word materials. Mirror the retained source paths under `cannonical<term>/markdown/` and `cannonical<term>/json/`. Move graduate syllabi, including cross-listed undergraduate and graduate documents, into `grad/` at their source folder level. Keep one path per content hash. Use Task 1 metadata and preserve the source evidence for uncertain matches. Verify both copies. Leave excluded spreadsheets and images in intake. Use explicit cleanup mode for ZIP archives after verified unpacking.

The Fall 2026 run verified 496 canonical pairs from 546 intake files. The user designated the Workday Course Offerings report as authoritative for matched course and section data in reports. Keep syllabus wording intact, record explicit all-sections coverage, leave uncertain sections unknown, retain partial matches, and assign term from the intake. Preserve the extracted Board of Regents versions and exclude them from review and all syllabus statistics. The Fall 2026 unmatched-course review is complete. The eligible set has 27 section-unknown flags. Prefer the course designator and retain other course references as source evidence. The [Task 2 contract](docs/workflow.md#task-2-duplicate) records the schema, cleanup, and results.

For future syllabus reports, list confirmed syllabus course codes absent from the semester’s Workday Course Offerings separately. Use the confirmed source evidence in canonical JSON and count those codes separately from Workday coverage.

## Task 3 Reconcile

Task 3 applies the agreed review rules to verified canonical evidence, records Workday section matches and separate confirmed syllabus codes, and surfaces any remaining decisions. The initial Fall 2026 run is saved in `reports/reconciliation-F26.json`. Keep one-off decisions by content hash and version changes to reusable review rules. See the [Task 3 contract](docs/workflow.md#task-3-reconcile).
