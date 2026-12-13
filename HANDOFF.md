# v10 handoff

Updated December 13, 2026.

The checkout is on local branch `v10`, forked from `main` at `57aefd5`. The verified pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.

The revised Task 1 Fall 2026 directory is `reports/course-directory-Fall26-all-sections.xlsx`. It has all 3,399 unique sections across five tabs and applies the user's Undergraduate styling throughout, including the latest widths, owning-unit outlines, and lighter course stripes. All 42 owning units use abbreviations from the project key. The [workflow spec](docs/workflow.md#task-1-semester-course-directory) records the command, routing precedence, formatting, and trial counts. Resume with the user's feedback on the workbook or specification of Task 2.

After updating this handoff, run `node bin/checkpoint.mjs` to save it with the current session's chat transcript.

The previous workflow runs on `main`. Its corpus and reports are in `../ai-syllabi-pre-v10-archive/`, with their original relative paths and a verified checksum index. Its paused **Needs review** queue starts with ADVRT 3340. For its exact passages, evidence files, and review instructions, run `git show 57aefd5:HANDOFF.md`.
