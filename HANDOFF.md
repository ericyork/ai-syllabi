# AI syllabus project handoff

Updated December 12, 2026. Read AGENTS.md for project decisions and README.md for commands. This file records where to pick up.

## Resume with the first course in Needs review

The user paused before the first decision. The queue has 111 passages across 57 course groups. Start with **ADVRT 3340**, showing these verbatim passages on separate lines.

> AI in Advertising

> and widespread use of AI in advertising.

Wait for **remove**, **skip**, or **save** before moving to the next course. No decision log or per-course workbook update mechanism has been implemented. Set up local persistence keyed by passage ID before regenerating a workbook with decisions. Preserve the saved search evidence. **Remove** clears the queued rows from the workbook, **skip** re-queues the course at the end, and **save** places the rows into the correct course block on **Passages**.

## Current priority

Stay in the processing phase. Work through the available intake and new arrivals, verify extraction, and organize relevant AI-policy wording and linked guidance with source locators and course metadata. Present the collected evidence in a form that is easy to browse. Save interpretation and team decisions about template edits and shared language for the analysis phase.

## Current state

- The local pipeline inventories loose files, nested folders and ZIPs, extracts Word and PDF content, and saves structured JSON under `data/extracted/`. Reports and manifests live under `reports/`. The current intake is `intake-26Fall/`. Originals are still in intake and Box.
- The latest saved intake manifest is `reports/batch-12-12-26-05.json`. That run had 546 files, 496 distinct files by content hash, and 1,210 distinct roster course codes. The updated matcher resolved the six previously unclassified syllabi. The intake report shows undergraduate and graduate unit coverage separately and includes the verified template comparison. The spring-dated GEOL syllabus in the Fall intake can be left as-is per the user's direction.
- The policy pilot's current evidence is `reports/policy-pilot-12-12-26-04.json` (12 distinct syllabi) and `reports/policy-pilot-12-12-26-03-comparison.md` (earlier manual comparison). That comparison found six syllabi with explicit rules, three with general academic-integrity language only, and three with no direct candidates. One external misconduct link remained unfetched.
- There are local Git changes, including the policy pilot script. Check `git status --short` before editing or committing.

## Pilot review completed

The [review](reports/policy-pilot-12-12-26-04-review.md) records decisions on all 12 syllabi. Using the corrected levels, six of nine undergraduate syllabi and zero of three graduate syllabi contained explicit AI-use rules. Next, refresh the intake manifest and run policy detection across the available corpus. Use the expanded vocabulary comparison on that run and review additional candidates before reporting corpus-wide policy counts.

## Full intake search completed

The refreshed intake manifest is `reports/batch-12-12-26-03.json`. All 496 distinct syllabi were classified by level. The [full search summary](reports/policy-search-full-12-12-26.md) and its companion JSON record both searches. Review of all 24 additional passages found zero additional student AI-use rules. The base search produced candidates in 425 syllabi. Next, validate base search candidates before reporting policy counts, and check the sparse PDF page in STAT 5279.

## Full policy review completed

The [review summary](reports/policy-review-full-12-12-26.md) and companion JSON record decisions for all 496 distinct syllabi. We found explicit student AI-use rules in 347 of 450 undergraduate syllabi and 34 of 46 graduate syllabi. OCR of all 18 STAT 5279 pages found course content about machine learning, automated proctoring, and general integrity language. The OCR and original extraction are both retained. Next, decide which term-specific LAS template materials and linked external policy sources to collect for comparison.

## Provisional undergraduate template comparison completed

The [comparison report](reports/template-comparison-12-12-26.md) checks 347 undergraduate syllabi with explicit rules against five identical examples retained in seven syllabus files. The Provost’s official Iowa State template link redirects to Box sign-in. Obtain the Fall 2026 DOCX from that link, confirm its version and example wording, and reconcile it with the comparison baseline. The Board of Regents template is a separate source.

## Template baseline verified

The user supplied the August 10, 2026 Iowa State University Canvas template. All five AI-policy example bodies match the provisional baseline word for word. See [the verified comparison](reports/template-comparison-12-12-26-verified.md). The template is stored under `data/reference-templates/26F/`, outside syllabus intake. The 55 possible edits are saved for the later analysis phase.

## Deferred template-edit review

The [Fall 2026 template edits digest](reports/ai-policy-review-digest-26F-template-edits.docx) records all 55 possible edits in 26 wording groups. The [Markdown copy](reports/ai-policy-review-digest-26F-template-edits.md) includes the same cases, source locations, related evidence, and decision prompts. The user found the Word worksheet too wordy. Retain both copies as working material for a later, shorter team review. No team decisions have been made.

## Browsable evidence index available

The [Fall 2026 evidence workbook](reports/ai-policy-evidence-index-26F.xlsx) contains 680 passages on the main tab, 111 on **Needs review**, 39 on **Course context**, and 496 distinct syllabus records. All four tabs have filters. The export omits 373 standalone headings without links. The two review tabs retain verbatim wording and passage IDs. Use `--include-ambiguous` to merge **Needs review** back into **Passages**. The Syllabi tab records extraction gaps and includes the saved STAT 5279 OCR supplement. Use the evidence-index command in README.md to regenerate the workbook after an updated search.

### Workbook layout at the save point

The Passages tab starts with Level (UG or G), Course, Verbatim passage, Heading, and Source file. The header is gray with 12-point text. Rows alternate white and light gray by course. Each course block has outer borders and vertical dividers, with internal horizontal dividers omitted for multi-row courses. The 26 unmatched syllabi retain the document and filename evidence for follow-up. The workbook and its input reports are local, Git-ignored artifacts.
