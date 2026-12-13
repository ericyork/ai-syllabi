# AI Syllabus Policy Agent v10

`v10` is the experimental rewrite of the local syllabus policy agent. The rebuild starts with the ordered operations and their input and output contracts in [docs/workflow.md](docs/workflow.md). See [CONTEXT.md](CONTEXT.md) for decisions and [HANDOFF.md](HANDOFF.md) for the restart point.

## Local environment

| Path | Purpose |
| --- | --- |
| `package.json` | Node.js ES module configuration |
| `requirements.txt` and `.venv/` | Pinned Python dependencies and the local environment |
| `intake-26Fall/` | Current semester drop folder, also accessible through the Desktop alias |
| `data/` | Local extractions, evidence, and reference materials |
| `reports/` | Local manifests, reports, and the evidence workbook |
| `work/` | Local staging and checkpoints |

The existing PDF extractor uses Poppler's `pdftotext` and `pdfinfo`. LibreOffice's `soffice` converts legacy Word files. The existing extractor can fall back to macOS `textutil` for plain text and flags the result for review. Local paths, environment settings, and ignore rules carry forward.

## Task 1. Build the semester course directory

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

This writes `reports/course-directory-Fall26.xlsx` from the semester's Course Offerings workbook. See the [Task 1 contract](docs/workflow.md#task-1-semester-course-directory) for the required columns, filtering rules, and verification.

## Previous workflow

The baseline is commit `57aefd5` on `main`. A verified Git bundle of that baseline is in `work/archive/pre-v10-57aefd5.bundle`. It contains the tracked project history. The local intake, corpus, reports, and environment stay in their existing directories.

The existing commands and modules remain available during design. To see the baseline operating guide, run `git show 57aefd5:README.md`. The [v10 workflow spec](docs/workflow.md) will identify which pieces the new process uses.

## Chat checkpoints

After a significant decision or milestone, and before a session handoff or context compaction, update [CONTEXT.md](CONTEXT.md) and [HANDOFF.md](HANDOFF.md), then run:

```sh
node bin/checkpoint.mjs
```

Each dated folder under `work/context/` contains `summary.md` and `transcript.jsonl`. The transcript includes the session's user and assistant messages through the time of capture. The command finds the current Codex CLI session by thread ID. To checkpoint a different session, pass its Codex session JSONL path as the only argument. The bundles are local and Git-ignored.
