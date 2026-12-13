# Project context

## Decision to rebuild

On December 13, 2026, the user started `v10` as an experimental rewrite of the AI syllabus policy agent. The user will specify the order of operations. Each operation should document its inputs, outputs, and completion criteria alongside the code that implements it. Keep the file tree small and make it possible to resume design and implementation from saved context.

Build in the existing local checkout with its Node.js and Python setup, document utilities, ignore rules, and data paths. Keep the prior implementation accessible while choosing which modules to reuse. The pre-v10 implementation, operating guide, project context, and handoff are pinned at Git commit `57aefd5` and bundled in `work/archive/pre-v10-57aefd5.bundle`.

After the Task 1 trial, retire the unused pre-v10 commands and modules from the tracked v10 tree. Recover reusable implementation from `main` or the bundle as later tasks are specified. The local intake, corpus, reports, checkpoints, and Python environment are shared by the checkout.

## Evidence carried forward

Fall 2026 intake, full-text extractions, policy search and review evidence, a verified template baseline, and the evidence workbook are available locally. The predecessor handoff records their provenance and open work. See `git show 57aefd5:HANDOFF.md`. The existing workbook review is paused at ADVRT 3340, before any course decisions.

The standing evidence and retention requirements are in [AGENTS.md](AGENTS.md). Decisions about the new sequence, data contracts, and use of existing outputs belong in [the workflow spec](docs/workflow.md).

## Chat continuity

At project milestones and session transitions, save a dated summary with the full chat transcript. The user selected this format on December 13, 2026. Checkpoints are local and Git-ignored.

## First v10 task

The semester Course Offerings workbook is the first required input. Task 1 makes the sortable course-section directory for the semester, with eligible undergraduate sections grouped by owning unit and course within each tab. Keep Online and Standard Meeting Pattern section rows. Route Experiential and Internship, and Lab and Laboratory, into their respective tabs by Instructional Format. Preserve graduate and other excluded rows in the source workbook. The Fall 2026 trial is complete. The [Task 1 contract](docs/workflow.md#task-1-semester-course-directory) records the detailed rules and counts.
