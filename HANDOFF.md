# AI syllabus project handoff

Updated December 12, 2026. Read AGENTS.md for project decisions and README.md for commands. This file records where to pick up.

## Current state

- The local pipeline inventories loose files, nested folders and ZIPs, extracts Word and PDF content, and saves structured JSON under `data/extracted/`. Reports and manifests live under `reports/`. The current intake is `intake-26Fall/`. Originals are still in intake and Box.
- The latest saved intake manifest is `reports/batch-12-12-26-02.json`. That run had 546 files, 496 distinct files by content hash, and 1,210 distinct roster course codes. A later check with the updated course matcher resolved the six unclassified syllabi. The saved manifest still uses the earlier results. The spring-dated GEOL syllabus in the Fall intake can be left as-is per the user's direction.
- The policy pilot's current evidence is `reports/policy-pilot-12-12-26-04.json` (12 distinct syllabi) and `reports/policy-pilot-12-12-26-03-comparison.md` (earlier manual comparison). That comparison found six syllabi with explicit rules, three with general academic-integrity language only, and three with no direct candidates. One external misconduct link remained unfetched.
- There are local Git changes, including the policy pilot script. Check `git status --short` before editing or committing.

## Resume here

1. Continue the 12-syllabus policy review, starting with undergraduates. Use the updated matcher for reporting levels and refresh the intake manifest when needed. A shared 4000/5000 syllabus counts once as graduate. See AGENTS.md for Fall 2026 requirements.
2. Review candidates across the entire extracted syllabus. Identify instructions that govern student AI use and record their source locations. Track mentions, generic academic-integrity text, and external references separately. Count each distinct syllabus with explicit rules once and report undergraduate results first.
3. Defer the expanded-vocabulary experiment until the full policy run on the available corpus. Keep pilot results separate from corpus-wide policy counts.
