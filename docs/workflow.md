# v10 workflow

## Incremental semester update

```sh
node bin/update-semester.mjs intake-26Fall
```

Drop the Workday Course Offerings workbook and any syllabus files or archives into the semester intake. Save confirmed decisions by source SHA-256 in `bin/syllabus-decisions.json`. The update command reads the semester from Workday, picks the latest Task 2 manifest and latest completed reconciliation for the same intake, and uses one local timestamp for the run. Pass `--version` to choose the timestamp, `--jobs` to change the extraction worker count, or `--refresh` to rerun extraction, such as after updating installed document tools. If a run fails after publishing its Task 2 manifest, a fresh version picks up its verified copies and the latest completed reconciliation.

Tasks 1–3 share a normalized Workday snapshot in `data/corpus.sqlite3` keyed by workbook digest and roster parser. An unchanged roster reuses the existing formatted workbook. Task 2 stores extracted sections, page and paragraph locators, links, probable table headings, OCR, and flags in SQLite by source digest, format, and extractor version. It still publishes and verifies the requested Markdown and JSON copies. It matches saved evidence again when the roster, matching rules, source context, or that syllabus's decision changes. A missing export can be regenerated from cached evidence. Existing edited artifacts surface for review. The first run from a legacy manifest verifies and seeds the cache from the previous pairs and checks their metadata once.

When a retained ZIP matches its journal entry, verify its unpacked members in place. Pass their verified fingerprints into inventory, and hash the file again only if its identity or modification stamps change. The incremental command keeps originals in intake. Use the separate explicit cleanup operation for verified archives. The manifest records reused member hashes, counts for reused pairs, rematched pairs, reexports from cached evidence, and source extractions, and elapsed times by format. Task 3 verifies saved exports and groups open items by course and issue in the coverage report. Repeat runs retain versioned outputs and preserve hash-keyed decisions and accepted unknowns.

Publish the current processed directory, reconciled workbook, and Markdown coverage report at the top of `cannonical<term>/`. After verifying a replacement, move older generated workbooks into `archived-workbooks/` and older Markdown coverage reports into `archived-reports/` in the same folder. Keep each versioned filename and update archived reports' workbook links. Task 2 manifests and reconciliation JSON stay under `reports/` for incremental runs and review continuity.

## Task 1 Intake

Run this task from the repository root at the start of semester processing.

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

1. Find the single top-level `.xlsx` file named for Course Offerings. The Fall 2026 trial uses `intake-26Fall/2026fall LAS course offerings.xlsx`. An exact workbook path can also be passed. A missing workbook is an error. If several workbooks match, pass the one to use. The Fall 2026 folder can be addressed as `intake-26Fall` or `intake-26F` when only one exists.
2. Read one academic period from the workbook. Each data sheet needs Course, Course Section, Academic Period, Academic Level, Meeting Type, Delivery Mode, Instructional Format, Instructor - Role 1, Meeting Patterns, Owning Academic Unit, and Number of Enrollments. Course and Course Section supply the course code, section ID, and section title. Use semester plus two-digit year for Academic Period, such as `Fall26`.
3. Keep one row per course code and section for that period. Combine distinct nonempty instructor and meeting-pattern values from repeated rows. If repeated rows disagree on another populated field, report the error before replacing an existing directory.
4. Route every unique section to exactly one tab. A course designation numbered 5000 or above takes priority and goes to **Graduate**.
5. Route undergraduate sections by Instructional Format first. Lab and Laboratory go to **Labs**, as does Discussion when a Lecture is offered under the same Workday course code. Experiential, Internship, Research, and Independent Study go to **Experiential**. Route any other undergraduate section with Meeting Type Arranged to **Experiential**. Remaining undergraduate sections go to **Undergraduate**.
6. Display the owning unit abbreviation from `bin/owning-unit-abbreviations.json`. For a new label, infer a code from the label or its course subjects and print it for confirmation. Show Standard Meeting Pattern as `Standard` in Meeting Type. Join multiple Meeting Pattern lines with ` · ` and omit blank lines. Keep section IDs as text and enrollments as numbers.
7. Sort each tab by the displayed owning unit, course code, then section. Add a filter and sort menu to every column. Use the edited Fall 2026 Undergraduate layout for every tab, including its column names and widths, 12-point Inter headers on gray, and 12-point Calibri body text. Alternate white and light gray (`#F2F2F2`) by course block. Use a narrow blank column A and bold course codes. Use fixed Excel row height 20 for data rows and height 10 for the separator before each owning-unit group. Save an opening window of 2400 × 1500 pixels. Frame units with dark horizontal and left edges and the black right edge from the edited sample. Use lighter horizontal course dividers inside each unit. When a course spans tabs, group its sections within each tab.
8. Save the resulting workbook as `cannonical<term>/offerings<term>processed_<version>.xlsx`, or use `--output` to choose a new path. Read back the saved rows before publishing. Standalone runs archive previous generated offerings workbooks after verification. The incremental command waits until reconciliation is published before rotating both workbooks.

The revised Fall 2026 directory contains all 3,399 distinct source sections across **Undergraduate** (1,286), **Experiential** (424), **Labs** (1,003), and **Graduate** (686). See [HANDOFF.md](../HANDOFF.md) for the latest file. The user-edited style reference is saved locally at `work/archive/course-directory-Fall26-spacing-reference-2026-12-14.xlsx`.

Column B (**Unit**) uses the exact Excel width `13.83203125` saved on the user's edited December 15 **Reconciled** tab. Apply it to every sheet in the Intake and reconciliation workbooks.

## Task 2 Duplicate

```sh
.venv/bin/python -B bin/syllabus-extraction.py intake-26Fall
```

1. Read the semester intake, its top-level Course Offerings workbook, and its Task 1 course directory. The original offerings supply the roster rows for matching. Use the Task 1 column labels and check both workbooks for agreement on section IDs. Use `--semester` if the intake name does not encode its term. Local output directories follow the requested spelling and season prefixes, for example `cannonicalF26`, `cannonicalS27`, `cannonicalSu27`, and `cannonicalW27`.
2. Expand each ZIP into a folder beside it named for the archive stem. Verify all extracted files before discarding a ZIP in `--clean-intake` mode. Unsafe archives and conflicting destinations are listed for review. Preserve the extraction provenance under `work/syllabus-extraction/`.
3. Inventory the folders and files. Keep the top-level Course Offerings workbook for Task 1. Leave spreadsheets and images at their intake paths and ignore them for Markdown and JSON generation. Record unsupported files and skip filesystem metadata. Process `.doc`, then `.pdf`, then `.docx` and the remaining supported Word formats.
4. Read each document into its own source-located sections. Keep explicit Word headings and the underlying paragraph text, including header, footer, note, and text-box parts. Keep tables as plain text. Where column headings are probable, add a line such as `Date, Topic, Assignments (Table)` at the start of the table in Markdown. JSON stores the probable headings separately with their source page and text or OCR line, or Word paragraph. Use existing Word table markup or heading clues in PDF text and OCR. Keep PDF pages as source-ordered text, and run Tesseract on blank or sparse pages. Save recoverable hyperlink destinations with the relevant text or page.
5. Populate all course directory metadata keys from syllabus identifiers, section and instructor wording, filenames, folder clues, and Course Offerings matches. The Workday Course Offerings workbook is authoritative for matched courses, sections, instructors, and titles. When a stated section lists a different instructor in Workday and exactly one roster section for that course matches the syllabus instructor, record the Workday section and preserve the stated section in source evidence. Record **All sections** and attach the offered section rows when the filename or syllabus explicitly gives that scope. Leave Section null when the remaining rows are only possible matches. Keep confirmed sections for partially matched syllabi and list the unconfirmed courses or sections separately. Assign the intake semester to every copy and retain the source's own term wording as evidence. Any syllabus that explicitly covers a 5000-level or higher course goes into a `grad/` folder at the source file's level, including shared undergraduate and graduate syllabi. Prefer the course designator for syllabus identity. Preserve references to former course numbers and prerequisites as source evidence and omit them from unmatched-course counts. Persist user-confirmed course identities by source SHA-256 in syllabus-decisions.json. Keep confirmed course designations outside the offerings separate from matched Workday rows. Future reports should include a list of confirmed syllabus courses absent from Workday. An explicit coverage match can record the offered section while preserving the syllabus designation. Build Workday coverage reports from confirmed roster rows.
6. Hash the intake syllabi and keep one canonical Markdown–JSON pair and one manifest source path per SHA-256. Prefer a source folder consistent with the course or owning unit when selecting the first pair, and reuse a previously selected source when possible. Keep matching paths under `cannonical<term>/markdown/` and `cannonical<term>/json/`. Replace the source extension with `.md` or `.json`. For colliding stems, retain the source extension before the new one. Markdown starts with YAML metadata. JSON includes source identity and SHA-256, academic level, metadata and its evidence, section heading and text, source blocks, probable table headings, and review flags.
7. Verify both copies by reading them back. The manifest `reports/syllabus-extraction-<term>.json` lists the tree, canonical outputs, review flags, exclusions, and unresolved items. Reruns reuse verified pairs with the same source and processing inputs. `--refresh` requests re-extraction. `--metadata-only` reapplies metadata rules to unchanged sources with verified copies. Retire redundant generated pairs after checking their saved checksums and the retained pair. Surface locally edited outputs for review.
8. Keep Board of Regents syllabus copies for reference. Identify them by a BOR label in the filename or opening title, or by a public or compact version in a Board of Regents folder. An explicit BOR title identifies the version regardless of length. A folder-only match uses a public or short-form title or at most 750 extracted words. Set `include_in_statistics` to false and omit these copies from all issue reviews and syllabus statistics, including coverage. Keep extraction notes with the saved JSON for source fidelity. Operational file totals reconcile source paths and saved pairs.

Task 2 uses the existing Python environment, Poppler, and LibreOffice. Tesseract with English language data supports PDF OCR. On macOS a plain-text fallback is available for legacy `.doc` when headless LibreOffice fails. Its results are flagged for review.

The Fall 2026 run verified 496 canonical pairs from 546 intake files. Seven ancillary workbooks are kept at their original intake paths. There were no ZIPs in the intake at the start of processing. LibreOffice converted both legacy Word files. An independent text comparison excluding raw hyperlink field instructions recovered over 98% of the source tokens in each conversion, and the structured copies retained 47 link records across those two files. Older untracked output variants are archived at `work/archive/canonical-variants-F26/`.

The Fall 2026 metadata pass reconciled all 3,399 section IDs between Course Offerings and the Task 1 directory. The unmatched-course review is complete. The eligible set has 27 section-unknown flags. Workday resolved the four stated Section 01 Music entries for Christensen to sections 02, 05, 02, and 02 for MUSIC 1190F, 2190F, 3190F, and 4190F, respectively. The original wording remains in the syllabus copies. The BIOL/GEN 3130 Section 3 syllabus is a BOR version and is outside review and statistics.

The user accepted the initial Fall 2026 extraction as saved. Those versions retain the PDF table geometry that was recovered at the time. Current exports retain page text and OCR supplements and use plain-text tables. Routine layout and sparse-page notes are retained as accepted extraction flags in JSON. The two converted legacy Word files were verified against 99.71% and 98.65% of visible source tokens after excluding raw hyperlink instructions. The initial manifest has zero open extraction flags.

## Task 3 Reconcile

The initial implementation reads the verified Task 2 manifest, canonical JSON, and semester Workday Course Offerings. Run it after regenerating the metadata when roster inputs or review decisions change.

```sh
.venv/bin/python -B bin/reconcile.py reports/syllabus-extraction-F26.json
```

The command verifies both canonical files and confirmed Workday rows. It writes `reports/reconciliation-F26.json` with source paths for matched sections, confirmed syllabus codes outside Workday, accepted section unknowns, and open review items.

It also copies the processed offerings workbook to `cannonicalF26/dataF26reconciled_<version>.xlsx`. The first worksheet, **Courses**, uses the **Undergraduate** Intake rows. **Experiential**, **Labs**, and **Graduate** carry their own rows. Each section appears on exactly one worksheet. Every tab adds a right-aligned **Copied?** column after Enrolled. **Yes** requires a verified Markdown and JSON pair and a confirmed Workday section match or a user-approved coverage assignment for that section. **No** covers the other offered sections. Excel colors the two values with conditional formatting. Verification checks the full roster and coverage across the four tabs.

The human-readable report is saved at `cannonicalF26/coursesF26reconciled_<version>.md`. It covers a snapshot, Workday coverage, syllabus courses outside Workday, and remaining exceptions. Section coverage counts each covered Workday course and section combination once. Course coverage counts each Workday code with at least one covered section once. The off-roster table links each designation to its canonical Markdown copy and original intake file, and shows its exact Workday equivalent when one is recorded. The snapshot lists **Departments not reporting** and **Programs not reporting** alphabetically by abbreviation. Workday owning unit names ending in ` Department` go on the department list and the remaining units go on the program list. Keep each program under its own Workday unit in the coverage table. Include a unit when fewer than 5% of its distinct Workday courses have a confirmed pair for at least one section, combining undergraduate and graduate courses. Show the covered count, total and percentage for listed units with partial coverage. Use `--report-only` to regenerate the Markdown from a reconcile workbook whose statuses still agree with the verified matches and Workday roster.

### Review ruleset v5

| Rule | Evidence and outcome |
| --- | --- |
| One distinct syllabus | Use one canonical source per content hash. Omit Board of Regents versions from review, coverage, and syllabus statistics. |
| Course identity | Use the course designator before incidental mentions. Keep the syllabus wording and former course numbers in source evidence. |
| Workday authority | Use confirmed Workday rows for coverage. Keep a source designation and its confirmed Workday equivalent as separate facts. Use the intake semester. |
| Section scope | Use all offered sections when the source explicitly says all. Keep accepted unknown sections as unknown and retain any confirmed matches elsewhere in the same syllabus. |
| Discussion coverage | In any unit, count an undergraduate Discussion section as covered when a Lecture section with the same Workday course code has a verified syllabus pair. Preserve direct matches when available. Cite the lecture pair and its section ID in reconciliation JSON under `coverage_from_lecture`. A discussion row with no direct match and no covered lecture remains uncovered. |
| Workday X suffix | When an explicitly designated syllabus code is absent from Workday, check the same code plus `X`. Count its Workday sections when the title, instructor, and section scope agree. Keep the syllabus designation and record the Workday equivalents separately. Leave conflicting or ambiguous rows for review. |
| Cancelled sections | When the user classifies a syllabus course with no Workday equivalent as cancelled, record that status by syllabus hash and list its sections on **Cancelled**. Keep the source designation, use **Yes** in **Copied?**, and write bold numeric zero in **Enrolled**. Use syllabus fields and reviewed details. Use section 01 when the syllabus and decision supply no section, and infer the owning unit from Workday's use of the subject code. These rows are separate from Workday coverage. |
| User-directed coverage | When the user authorizes counting listed candidates, record the exact section list for each accepted syllabus hash in the decision log and identify those section assignments with `coverage_by_user_direction`. The reconciliation JSON marks each assignment with that basis. The report gives a count of sections covered solely through that direction. |
| Off-roster codes | List user-confirmed syllabus codes absent from Workday separately and show any explicit Workday equivalents. |
| Reusable decisions | Record one-off confirmations in `bin/syllabus-decisions.json` by source SHA-256. Promote recurring decisions into general rules when the evidence supports them, and increment the ruleset version when applying a changed rule. |
| PDF page review | Verify the source hash and render the original numbered page, including archive members. For a verified blank page, record the flag and finding under `extraction_review` in the hash-keyed decision. The saved JSON retains the original flag and the review finding. |

The Fall 2026 trial verifies 702 distinct Workday section matches from 456 reporting-eligible syllabi, with 18 confirmed syllabus codes outside Workday and 27 accepted section unknowns. The review list is empty.

### Additional intake batches

Use one local timestamp for a versioned run, for example `dec-14-26_3-30pm`. Verify Task 1 against Workday and reuse the existing formatted workbook when the roster is unchanged. When routing changes for the same roster, run the incremental command with `--refresh-directory` to rebuild the formatted workbook while retaining the previous directory's section titles. When using the individual commands after a roster change, use Task 1's `--output` to write a timestamped workbook and pass that path to Task 2 with `--course-directory`.

```sh
.venv/bin/python -B bin/syllabus-extraction.py intake-26Fall --version dec-14-26_3-30pm --previous-manifest reports/syllabus-extraction-F26.json
.venv/bin/python -B bin/reconcile.py reports/syllabus-extraction-F26_dec-14-26_3-30pm.json --version dec-14-26_3-30pm
```

Task 2 reads the previous manifest and verifies reusable pairs. New syllabi receive their usual mirrored paths. Changed pairs and the run manifest receive the timestamp before their extension. Task 3 writes a timestamped workbook and reports. Previously accepted section unknowns carry forward by syllabus hash and course, and new section unknowns remain open. For later batches, pass the preceding Task 2 manifest and use `--previous-reconciliation` to carry forward the preceding review state.

After recording review decisions for an ingested batch, run Task 2 with `--metadata-only`, a new `--version`, and the latest verified `--previous-manifest`. Run Task 3 with the same version and the previous reconciliation. The December 14 English review updated 13 pairs and confirmed 8 additional Workday sections. The verified final run has zero open items.

## Contract for future tasks

| Field | What to specify |
| --- | --- |
| Purpose and trigger | Who or what starts the operation and what it accomplishes |
| Inputs | Source, format, required fields, and prerequisites |
| Outputs | Content, format, destination, and what the next operation consumes |
| Changes | Files or records created or updated, and behavior on rerun |
| Completion | Verification, treatment of partial results, and any point that needs a decision |

Record representative inputs and expected outputs with each operation when its contract is defined. Refer to [AGENTS.md](../AGENTS.md) for established evidence and retention requirements.
