# AI syllabi project context

Updated December 12, 2026. See [AGENTS.md](AGENTS.md) for agent instructions, [README.md](README.md) for commands, and [HANDOFF.md](HANDOFF.md) for the current run status and restart point.

## Objectives and scope

- Build a persistent local research corpus from Word and PDF syllabi. The first phase is faithful extraction and clean structured storage of full syllabus text, course metadata, and traceable AI-policy evidence. The original pilot estimate was about 200 syllabi. The pipeline should handle a single file from the command line and roughly 2,000 syllabi in a typical semester.
- Start analysis by comparing dedicated AI policies with the applicable LAS template, identifying opportunities for shared language, selecting exemplary policies from AI refusal through broad permission, and comparing policies by course level, department, program, term, outcomes, assessment types, and modality.
- Improve consistency of communication while preserving instructors' policy choices. Evaluate exemplary wording independently of how permissive a policy is. Shared wording should preserve scope, permissions, obligations, and exceptions. Syllabi can support judgments about clarity and actionability. Student comprehension and compliance would require separate evidence.
- Reporting is a separate phase. The immediate operational deliverable is a readable intake report for each run. Detailed comparative reports, collections of exemplars, and shared-language resources come later.

## Architectural decisions and rationale

| Decision | Rationale and status |
| --- | --- |
| Work locally in `~/Documents/repos-git/ai-syllabi` and accept files as dropped | Department and unit folders arrive as Box links in Outlook. A semester drop folder with a Desktop alias lets the user deposit ZIPs, nested directories, and individual documents without manually organizing them. Automate traversal and processing from that point. The folder naming convention is `intake-26F`, with the current Fall 2026 folder named `intake-26Fall`. |
| Use Box as the original archive and retain local evidence | Full extraction, locators, source paths, hashes, and any available Box reference let later analyses run from local data. Local originals may eventually be purged after verification and reconciliation. Purge is pending. Partial, unresolved, and newly arrived inputs need to remain available. |
| Separate persisted evidence from interpretation | Keep exact source text and structure alongside normalized records, policy candidates, human corrections, and derived results. This lets future analyses reuse the evidence and lets reviewers revisit an interpretation without rewriting the extraction. Treat individual policy rules and their scope, conditions, and exceptions as separately addressable in the eventual data model. |
| Use Node.js for orchestration and Python and document utilities for extraction | Repeatable software handles file operations, extraction, counting, and validation. Interpretation and exploratory analysis can use additional methods later. LibreOffice converts legacy DOCs to temporary DOCX files so they can pass through the structured Word extractor. |
| Keep JSON extractions and plan for SQLite as the main corpus store | JSON is easy to inspect, exchange, and debug one file at a time. SQLite supports joins, indexing, uniqueness constraints, and transactional updates across repeated runs in a local database. MySQL would add a server to operate, with its strongest case arising if shared network access or concurrent writers become necessary. JSON is in use today and SQLite writes are pending. |
| Use confidence and human feedback to prioritize review | Queue consequential or below-threshold inferences and record the rule version and review outcome for later tuning. Confidence is ordinal. Routine spot checks were removed from the interactive queue at the user's request. Use **a** to accept a usable extraction, **x** to record a correction, and **u** to leave an item unresolved. |

## Approved evidence and reporting requirements

- Preserve the entire syllabus and its recoverable structure. Scan every extracted part for AI rules, including dedicated sections, academic integrity language, assignments, tables, and other locations. Capture verbatim wording, surrounding context where needed, and source locators.
- Save links to external policy guidance and retrieve the linked text when possible. Track links awaiting retrieval, unclear references, missing extraction, and cases with no detected policy as distinct outcomes.
- Collect course title, number, section, department, program, semester and year, modality, assessment types, and course outcomes. Preserve source wording where useful alongside normalized fields.
- Use the top-level semester course offerings workbook solely for roster coverage. Ignore other spreadsheet workbooks as syllabus inputs. Count distinct matched roster course codes for coverage and distinguish that count from files and distinct syllabi. The coverage denominator can include roster courses whose syllabi have yet to arrive.
- Give intake reports readable date-based filenames and place a timestamp through seconds on the date line in CST. Include syllabus, course, and department counts, roster coverage percentage, and policy counts once validated. Use the roster's owning-unit field for **Coverage by unit** (undergraduate) and **Graduate coverage by unit**. List every unit with roster courses at that level alphabetically by abbreviation, including zero captures. Save the abbreviation mapping for reuse. Show each unit as `(3 of 26 captured)` and end with `**Total: XXX of XXXX captured**`.
- Report undergraduate first. A syllabus for any explicitly covered course numbered 5000 or above counts as graduate, including a syllabus shared by a 4000-level and a 5000-level course. For roster coverage, assign each course code to its own level. Fall 2026 graduate courses are exempt from LAS template and AI-policy requirements. Keep collecting their evidence and revisit those requirements for later terms.
- Keep intake, extracted text, local reports and databases, binary source documents, credentials, dependencies, and macOS metadata out of Git. Keep durable instructions and project context in the repository documentation.

## Implementation progress

- Recursive inventory, single-file and ZIP-member extraction, incremental batch processing, saved extraction JSON and manifests, roster coverage, and interactive review are available. Word extraction covers hyperlinks and tables, with footnotes and endnotes available in refreshed policy-pilot extractions. PDF extraction preserves page text and recovers bordered tables where supported.
- The Fall 2026 intake report covers 546 files, 496 distinct by hash, against 1,210 distinct roster course codes. The refreshed manifest classifies all 496 distinct syllabi by academic level. The user approved leaving the spring-dated GEOL syllabus in Fall intake as-is.
- The 12-syllabus policy pilot saves source-grounded candidate passages and links. An earlier manual comparison found six syllabi with explicit rules, three with general academic-integrity wording only, and three with no direct candidate. One contextual external link remained unfetched. These are pilot results.
- OCR, external policy retrieval, SQLite writes, verified purge, and validated corpus-wide policy counts remain pending. Some requested course metadata still needs structured extraction and validation.

## Open questions

- Choose the model inference approach and the primary unit of comparison later. Distinct syllabus files and roster course codes already serve different operational counts.
- Establish the position-neutral rubric for exemplars and the criteria for functional equivalence before recommending shared language. Decide how to handle assignment-specific rules and when to present them alongside course-level policies.
- Determine how to retrieve and version linked policies and term-specific LAS templates, and how to handle inaccessible sources. Confirm future graduate requirements by term.
- Decide how to validate policy detection, tune review thresholds, and measure extraction completeness before treating intake as purge-ready or reporting corpus-wide policy counts.

## Next steps

1. Continue ingesting available syllabi as new files arrive. Reconcile the intake manifest and roster coverage, and follow up on extraction failures or gaps.
2. Capture relevant AI-policy language across the whole syllabus and from linked guidance where accessible. Organize verbatim passages by syllabus using course metadata, source type, and source locators. Preserve context, link status, and unresolved extraction issues so the evidence can be checked.
3. Continue structuring course metadata and saving the evidence in the local corpus. Keep the processing report focused on what was collected, where it came from, and what remains incomplete.

## Needs review workflow

The user wants to resolve the workbook's **Needs review** queue during evidence collection. Present one course and all of its queued verbatim passages, one passage per line, then wait for a decision. **Remove** takes the course's queued rows out of the workbook review tab. **Skip** moves the course to the end of the queue. **Save** moves the queued rows into their sorted positions on **Passages** with the current column mapping and course formatting. Apply the decision to every queued passage shown for the course and retain source evidence and stable passage IDs in the local working files. Persist the decision and queue order so they can survive regeneration and a new session. The review was paused before any decisions were recorded.

## Deferred analysis

The team review of the 55 possible template edits belongs in the next phase. Save the verified matches and the evidence already assembled for that review. The Word worksheet was too wordy for team use. When team review resumes, design a concise view of the source wording, changes, and relevant context. Policy judgments and shared-language decisions are deferred alongside that review.

## Keeping context current

When the conversation grows long, before opening a fresh session, or after a significant project decision or milestone, update this file with the new decisions, rationale, progress, and open questions. Refresh HANDOFF.md when the restart point or evidence changes. Keep working commands in README.md and standing agent instructions in AGENTS.md.

### Fall 2026 full-review milestone

The refreshed intake manifest classified all 496 distinct syllabi and recorded 34.5% roster coverage. The expanded-vocabulary test yielded 24 additional passages, with zero additional rules after review. A syllabus-level review found 381 with explicit student AI-use rules. Keep unselected template examples, advice, employer policy referrals, and observed student instructions identifiable in later analysis. See HANDOFF.md for report links and the restart point.
