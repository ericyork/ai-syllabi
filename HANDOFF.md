# v10 handoff

Updated December 17, 2026.

## Resume here

Resume on `refactor/incremental-pipeline`, which tracks `origin/refactor/incremental-pipeline`. The branch contains the current extraction, workbook, reporting, and review changes, including `bin/output_archive.py`, `bin/table_headings.py`, and `bin/xlsx_layout.py`.

The latest verified Fall 2026 run is `dec-15-26_10-53am`. It has **891 verified syllabus pairs**, **851 reporting-eligible syllabi**, **1,656 covered Workday sections across 580 courses**, and **zero unresolved syllabi, unknown sections, or open reconciliation items**. Two unsupported intake files are English-batch `.log` files. The December 17 timestamp check found no new or changed intake files since this run.

- [Coverage report](cannonicalF26/coursesF26reconciled_dec-15-26_10-53am.md)
- [Reconciliation workbook](cannonicalF26/dataF26reconciled_dec-15-26_10-53am.xlsx)
- [Offerings directory](cannonicalF26/offeringsF26processed_dec-15-26_10-00am.xlsx)
- [Extraction manifest](reports/syllabus-extraction-F26_dec-15-26_10-53am.json) and [reconciliation JSON](reports/reconciliation-F26_dec-15-26_10-53am.json)

The report links off-roster codes to original intake files and canonical Markdown. Eleven of the 28 off-roster codes have a Workday equivalent that already counts under the roster code. The remaining 17 codes are on **Cancelled** as 20 syllabus section rows. Cancellation is recorded per user direction. These rows show **Copied? = Yes** and bold numeric zero enrollment. Some fields were inferred from the syllabus and roster conventions. The four Workday tabs show **Courses**, **Experiential**, **Labs**, and **Graduate**. Lecture-linked undergraduate discussion sections appear in **Labs** with their documented coverage basis.

For a new Fall 2026 batch, run `node bin/update-semester.mjs intake-26Fall`. The command discovers the latest manifests and retains the older workbooks and reports in the semester's `archived-workbooks/` and `archived-reports/` folders. Use [docs/workflow.md](docs/workflow.md) for the operation contracts and [CONTEXT.md](CONTEXT.md) for decisions and project scope. Human syllabus decisions are keyed by source hash in `bin/syllabus-decisions.json`.

## Earlier review queue

The pre-v10 evidence workbook's **Needs review** queue remains paused at **ADVRT 3340**, before any course decision. To resume that queue, use `git show 57aefd5:HANDOFF.md` for the exact passages and evidence paths. Present one course with each passage on its own line, then wait for **remove**, **skip**, or **save**. The archive is in `../ai-syllabi-pre-v10-archive/`, and the pre-v10 Git bundle is at `work/archive/pre-v10-57aefd5.bundle`.
