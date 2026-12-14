# v10 handoff

Updated December 14, 2026.

The checkout is on local branch `v10`, forked from `main` at `57aefd5`. The verified pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.

## Resume here

Task 2 is implemented and its Fall 2026 run completed. `cannonicalF26/markdown/` and `cannonicalF26/json/` each hold 546 verified copies, including 65 syllabi in `grad/` at the source folder level. The subsequent Course Offerings pass marked 11 files **All sections** and assigned `Fall26` to all 546. `reports/syllabus-extraction-F26.json` records 41 section-only unknowns, 29 files with an unmatched course code, one Music section and instructor conflict, and a deferred BIOL/GEN 3130 Section 3 mismatch. Nine of the 29 have confirmed matches for other courses. See [the Task 2 contract](docs/workflow.md#task-2-syllabus-extraction) for the workflow. Leave the BIOL/GEN case for last.

The verified Fall 2026 directory is `reports/course-directory-Fall26-all-sections.xlsx`. It contains all 3,399 unique sections across five tabs. All 124 owning-unit outlines and all 42 owning-unit abbreviations were checked. The latest edited style reference is `work/archive/course-directory-Fall26-unit-border-reference-2026-12-13.xlsx`. See the [workflow spec](docs/workflow.md#task-1-semester-course-directory) for the source workbook, command, routing rules, and formatting.

After updating this handoff, run `node bin/checkpoint.mjs` to save it with the current session's chat transcript.

## Previous workflow

The previous workflow runs on `main`. Its corpus and reports are in `../ai-syllabi-pre-v10-archive/`, with their original relative paths and a verified checksum index. Its paused **Needs review** queue starts with ADVRT 3340. For its exact passages, evidence files, and review instructions, run `git show 57aefd5:HANDOFF.md`.
