# AI Syllabus Policy Agent v10

`v10` is the experimental rewrite of the local syllabus policy agent. The rebuild starts with the ordered operations and their input and output contracts in [docs/workflow.md](docs/workflow.md). See [CONTEXT.md](CONTEXT.md) for decisions and [HANDOFF.md](HANDOFF.md) for the restart point.

## Find current reports

Open [outputs/F26](outputs/F26/) for Fall 2026. **Policy sample** is the formatted sample report. **Policy review** is the evidence workbook. The same folder links to **Course directory**, **Reconciled courses**, **Coverage** and **Validation**. Each shortcut opens the underlying file or folder. Edits affect the original.

New verified exports update these shortcuts. Find earlier policy workbooks under `outputs/archive/F26/` and older semester exports under `cannonicalF26/archived-workbooks/` and `cannonicalF26/archived-reports/`. See [output organization](docs/workflow.md#output-organization) for maintenance and recovery.

## Working group coverage report

The dated Markdown file in `outputs/F26/` combines reporting status, counts of distinct courses and the reconciliation Snapshot. Reconciliation publishes it automatically. To refresh it separately, run the following command.

```sh
.venv/bin/python -B bin/coverage_report.py F26
```

See [course coverage in Markdown](docs/workflow.md#course-coverage-in-markdown) for data sources and archiving.

## Local environment

| Path | Purpose |
| --- | --- |
| `package.json` | Node.js ES module configuration |
| `requirements.txt` and `.venv/` | Pinned Python dependencies and the local environment |
| `intake-26Fall/` | Current semester drop folder, also accessible through the Desktop alias |
| `data/` | Local SQLite roster snapshots and extracted evidence |
| `cannonical<term>/` | Formatted course directory and the Markdown and JSON syllabus trees |
| `outputs/<term>/` | Current report shortcuts |
| `reports/` | Run manifests, policy evidence, validation and archived run records |
| `work/` | Local staging and checkpoints |

Task 1 uses XlsxWriter from the existing Python environment. The established document utilities for future extraction work are Poppler's `pdftotext` and `pdfinfo` and LibreOffice's `soffice`.

## Update a semester

```sh
node bin/update-semester.mjs intake-26Fall
```

This runs Intake, Duplicate, and Reconcile together and uses the latest local manifests for continuity. New syllabi and review corrections can go through the same run. See [the incremental update contract](docs/workflow.md#incremental-semester-update) for versioning, reuse, and verification.

## Task 1 Intake

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

This writes `cannonicalF26/offeringsF26processed.xlsx` from the semester's Course Offerings workbook. See the [Task 1 contract](docs/workflow.md#task-1-intake) for the required columns, tab assignments, and verification.

## Task 2 Duplicate

```sh
.venv/bin/python -B bin/syllabus-extraction.py intake-26Fall
```

The [Task 2 contract](docs/workflow.md#task-2-duplicate) describes the canonical copies, the course metadata, and the intake cleanup. The Fall 2026 copies live in `cannonicalF26/` and the run manifest is `reports/syllabus-extraction-F26.json`.

## Task 3 Reconcile

```sh
.venv/bin/python -B bin/reconcile.py reports/syllabus-extraction-F26.json
```

This writes reconciliation data under `reports/` and publishes the timestamped workbook and human-readable coverage report at the top of `cannonicalF26/`. Older generated workbooks and coverage reports move to `archived-workbooks/` and `archived-reports/` inside that folder. Use `--report-only` to refresh the Markdown from an existing verified workbook. See the [Task 3 contract and review rules](docs/workflow.md#task-3-reconcile).

## Previous workflow

The baseline is commit `57aefd5` on `main`. A verified Git bundle of that baseline is in `work/archive/pre-v10-57aefd5.bundle`. It contains the tracked project history.

The previous corpus and reports are in the sibling `../ai-syllabi-pre-v10-archive/` directory, with their original `data/` and `reports/` paths and a verified `sha256.json` index. Run `git show 57aefd5:README.md` for the baseline operating guide. To resume that workflow, use `main` and restore the needed archived files to their original paths.

## Chat checkpoints

After a significant decision or milestone, and before a session handoff or context compaction, update [CONTEXT.md](CONTEXT.md) and [HANDOFF.md](HANDOFF.md), then run:

```sh
node bin/checkpoint.mjs
```

Each dated folder under `work/context/` contains `summary.md` and `transcript.jsonl`. The transcript includes the session's user and assistant messages through the time of capture. The command finds the current Codex CLI session by thread ID. To checkpoint a different session, pass its Codex session JSONL path as the only argument. The bundles are local and Git-ignored.
