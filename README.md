# AI Syllabus Policy Agent v10

`v10` is the experimental rewrite of the local syllabus policy agent. The rebuild starts with the ordered operations and their input and output contracts in [docs/workflow.md](docs/workflow.md). See [CONTEXT.md](CONTEXT.md) for decisions and [HANDOFF.md](HANDOFF.md) for the restart point.

## Local environment

| Path | Purpose |
| --- | --- |
| `package.json` | Node.js ES module configuration |
| `requirements.txt` and `.venv/` | Pinned Python dependencies and the local environment |
| `intake-26Fall/` | Current semester drop folder, also accessible through the Desktop alias |
| `data/` | Reserved for future v10 corpus files |
| `reports/` | v10 outputs, starting with the semester course directory |
| `work/` | Local staging and checkpoints |

Task 1 uses XlsxWriter from the existing Python environment. The established document utilities for future extraction work are Poppler's `pdftotext` and `pdfinfo` and LibreOffice's `soffice`.

## Task 1. Build the semester course directory

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

This writes `reports/course-directory-Fall26.xlsx` from the semester's Course Offerings workbook. See the [Task 1 contract](docs/workflow.md#task-1-semester-course-directory) for the required columns, tab assignments, and verification. The revised Fall 2026 trial is `reports/course-directory-Fall26-all-sections.xlsx`.

## Task 2. Extract syllabi

```sh
.venv/bin/python -B bin/syllabus-extraction.py intake-26Fall \
  --course-directory reports/course-directory-Fall26-all-sections.xlsx --clean-intake
```

The [Task 2 contract](docs/workflow.md#task-2-syllabus-extraction) describes the canonical copies, the course metadata, and the intake cleanup. The Fall 2026 copies live in `cannonicalF26/` and the run manifest is `reports/syllabus-extraction-F26.json`.

## Previous workflow

The baseline is commit `57aefd5` on `main`. A verified Git bundle of that baseline is in `work/archive/pre-v10-57aefd5.bundle`. It contains the tracked project history.

The previous corpus and reports are in the sibling `../ai-syllabi-pre-v10-archive/` directory, with their original `data/` and `reports/` paths and a verified `sha256.json` index. Run `git show 57aefd5:README.md` for the baseline operating guide. To resume that workflow, use `main` and restore the needed archived files to their original paths.

## Chat checkpoints

After a significant decision or milestone, and before a session handoff or context compaction, update [CONTEXT.md](CONTEXT.md) and [HANDOFF.md](HANDOFF.md), then run:

```sh
node bin/checkpoint.mjs
```

Each dated folder under `work/context/` contains `summary.md` and `transcript.jsonl`. The transcript includes the session's user and assistant messages through the time of capture. The command finds the current Codex CLI session by thread ID. To checkpoint a different session, pass its Codex session JSONL path as the only argument. The bundles are local and Git-ignored.
