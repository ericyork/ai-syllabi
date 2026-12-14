# v10 handoff

Updated December 14, 2026.

The checkout is on local branch `v10`, forked from `main` at `57aefd5`. The verified pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.

## Resume here

The latest Fall 2026 batch is `dec-14-26_2-32pm`. Task 2 added 324 verified Markdown–JSON pairs from `intake-26Fall/Engl Syllabi - E. York.zip` and reused the 496 previous pairs. The archive and the two non-syllabus log files remain in intake. The Workday workbook was unchanged and Task 1 reverified all 3,399 sections, so the existing formatted offerings workbook was reused.

Review of the English batch is complete. The verified `dec-14-26_3-20pm` run has zero open items, 27 accepted section unknowns, and 1,040 confirmed Workday sections across 493 distinct courses from 780 reporting-eligible syllabi. The 13 reviewed copies preserve their source sections and tables. Two pages flagged for missing text were verified blank in the original ZIP members.

For the next batch, use `reports/syllabus-extraction-F26_dec-14-26_3-20pm.json` as the previous Task 2 manifest and `reports/reconciliation-F26_dec-14-26_3-20pm.json` for Task 3 review continuity. The latest report and workbook are `reports/coursesF26reconciled_dec-14-26_3-20pm.md` and `cannonicalF26/dataF26reconciled_dec-14-26_3-20pm.xlsx`. If defining a new operation, record its contract in [the workflow spec](docs/workflow.md#contract-for-future-tasks).

The [efficiency proposal](CONTEXT.md#proposed-efficiency-work) records the measured bottlenecks, shared roster and evidence design, and December 14 replay criteria for future implementation.

The initial Fall 2026 unmatched-course review is complete. The baseline manifest at `reports/syllabus-extraction-F26.json` records 496 verified canonical pairs and 27 eligible cases with section unknowns. The user confirmed the decisions in `bin/syllabus-decisions.json` and accepted the initial extraction as saved, including both legacy Word comparisons. Use Workday Course Offerings as the authority for coverage and keep the extracted syllabus wording intact. Omit Board of Regents copies from review and statistics. See [the Task 2 contract](docs/workflow.md#task-2-duplicate).

The verified Fall 2026 directory is `cannonicalF26/offeringsF26processed.xlsx`. It contains all 3,399 unique sections across five tabs. The five tabs use the latest widths, gutter column, half-height unit separators, and revised borders. The current copy preserves the two title edits from the user workbook. The latest edited style reference is `work/archive/course-directory-Fall26-spacing-reference-2026-12-14.xlsx`. See the [workflow spec](docs/workflow.md#task-1-intake) for the source workbook, command, routing rules, and formatting.

After updating this handoff, run `node bin/checkpoint.mjs` to save it with the current session's chat transcript.

## Previous workflow

The previous workflow runs on `main`. Its corpus and reports are in `../ai-syllabi-pre-v10-archive/`, with their original relative paths and a verified checksum index. Its paused **Needs review** queue starts with ADVRT 3340. For its exact passages, evidence files, and review instructions, run `git show 57aefd5:HANDOFF.md`.
