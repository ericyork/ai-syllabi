# v10 handoff

Updated December 14, 2026.

The checkout is on local branch `v10`, forked from `main` at `57aefd5`. The verified pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.

## Resume here

Task 2 is implemented and its Fall 2026 run completed. `cannonicalF26/markdown/` and `cannonicalF26/json/` each hold 496 verified copies, one per distinct source hash. For duplicate entries shared by Statistics and Economics, the retained copies use the Statistics path. Board of Regents copies are retained for reference and omitted from review and statistics. Use Workday Course Offerings as the authority for matched metadata and coverage reporting. Keep references to former numbers and prerequisites as source evidence. `reports/syllabus-extraction-F26.json` records 26 accepted section-only unknowns and 20 syllabi with a course code absent from Workday. The user confirmed that the STAT 4279 syllabus covers both STAT 4279 and STAT 5279. Its primary designation is STAT 4279, and its confirmed Workday row is STAT 5279-01. The user also confirmed the STAT 3020 syllabus maps to Workday STAT 3020X-01. See [the Task 2 contract](docs/workflow.md#task-2-syllabus-extraction) for the workflow.

The verified Fall 2026 directory is `reports/course-directory-Fall26-all-sections.xlsx`. It contains all 3,399 unique sections across five tabs. All 124 owning-unit outlines and all 42 owning-unit abbreviations were checked. The latest edited style reference is `work/archive/course-directory-Fall26-unit-border-reference-2026-12-13.xlsx`. See the [workflow spec](docs/workflow.md#task-1-semester-course-directory) for the source workbook, command, routing rules, and formatting.

After updating this handoff, run `node bin/checkpoint.mjs` to save it with the current session's chat transcript.

## Previous workflow

The previous workflow runs on `main`. Its corpus and reports are in `../ai-syllabi-pre-v10-archive/`, with their original relative paths and a verified checksum index. Its paused **Needs review** queue starts with ADVRT 3340. For its exact passages, evidence files, and review instructions, run `git show 57aefd5:HANDOFF.md`.
