# v10 handoff

Updated December 14, 2026.

The checkout is on local branch `v10`, forked from `main` at `57aefd5`. The verified pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.

## Resume here

Task 3 Reconcile has an initial read-only pass and [review ruleset v1](docs/workflow.md#task-3-reconcile). The Fall 2026 report is `reports/reconciliation-F26.json`. It verifies Workday matches and lists confirmed syllabus codes absent from the roster, accepted section unknowns, and open cases.

The Fall 2026 unmatched-course review is complete. The manifest at `reports/syllabus-extraction-F26.json` records 496 verified canonical pairs and 27 eligible cases with section unknowns. The user confirmed the decisions in `bin/syllabus-decisions.json`. Use Workday Course Offerings as the authority for coverage, and keep the extracted syllabus wording intact. Omit Board of Regents copies from review and statistics. Future reports should list confirmed syllabus courses absent from Workday separately from coverage. The user accepted the extraction as saved. The manifest has zero open extraction flags. Both legacy Word comparisons were verified against visible source text. See [the Task 2 contract](docs/workflow.md#task-2-duplicate).

The verified Fall 2026 directory is `cannonicalF26/offeringsF26processed.xlsx`. It contains all 3,399 unique sections across five tabs. The five tabs use the latest widths, gutter column, half-height unit separators, and revised borders. The current copy preserves the two title edits from the user workbook. The latest edited style reference is `work/archive/course-directory-Fall26-spacing-reference-2026-12-14.xlsx`. See the [workflow spec](docs/workflow.md#task-1-intake) for the source workbook, command, routing rules, and formatting.

After updating this handoff, run `node bin/checkpoint.mjs` to save it with the current session's chat transcript.

## Previous workflow

The previous workflow runs on `main`. Its corpus and reports are in `../ai-syllabi-pre-v10-archive/`, with their original relative paths and a verified checksum index. Its paused **Needs review** queue starts with ADVRT 3340. For its exact passages, evidence files, and review instructions, run `git show 57aefd5:HANDOFF.md`.
