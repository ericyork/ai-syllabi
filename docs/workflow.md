# v10 workflow

## Task 1. Semester course directory

Run this task from the repository root at the start of semester processing.

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

1. Find the single top-level `.xlsx` file named for Course Offerings. The Fall 2026 trial uses `intake-26Fall/2026fall LAS course offerings.xlsx`. An exact workbook path can also be passed. A missing workbook is an error. If several workbooks match, pass the one to use. The Fall 2026 folder can be addressed as `intake-26Fall` or `intake-26F` when only one exists.
2. Read one academic period from the workbook. Each data sheet needs Course, Course Section, Academic Period, Academic Level, Meeting Type, Delivery Mode, Instructional Format, Instructor - Role 1, Meeting Patterns, Owning Academic Unit, and Number of Enrollments. Course and Course Section supply the course code, section ID, and section title. Use semester plus two-digit year for Academic Period, such as `Fall26`.
3. Keep one row per course code and section for that period. Combine distinct nonempty instructor and meeting-pattern values from repeated rows. If repeated rows disagree on another populated field, report the error before replacing an existing directory.
4. Route every unique section to exactly one tab. Graduate in Academic Level takes priority and goes to **Graduate**.
5. Route undergraduate sections by Instructional Format first. Independent Study goes to **Independent Study**, Lab and Laboratory to **Labs**, and Experiential and Internship to **Experiential and Internship**. Route any other undergraduate section with Meeting Type Arranged to **Experiential and Internship**. Remaining undergraduate sections go to **Undergraduate**.
6. Display the owning unit abbreviation from `bin/owning-unit-abbreviations.json`. For a new label, infer a code from the label or its course subjects and print it for confirmation. Show Standard Meeting Pattern as `Standard` in Meeting Type. Join multiple Meeting Pattern lines with ` · ` and omit blank lines. Keep section IDs as text and enrollments as numbers.
7. Sort each tab by the displayed owning unit, course code, then section. Add a filter and sort menu to every column. Use the edited Fall 2026 Undergraduate layout for every tab, including its column names and widths, 12-point Inter headers on gray, and 12-point Calibri body text. Alternate white and light gray (`#F2F2F2`) by course block. Draw a thin dark gray (`#404040`) outline around each owning-unit group and use the lighter course borders and vertical column dividers inside the outline. When a course spans tabs, group its sections within each tab.
8. Save the resulting workbook as `reports/course-directory-SemYY.xlsx`, or use `--output` to choose a path. Read back the saved rows and verify them before replacing the destination. A rerun rebuilds the directory from the offerings workbook.

The revised Fall 2026 directory contains all 3,399 distinct source sections across **Undergraduate** (1,743), **Experiential and Internship** (238), **Independent Study** (188), **Labs** (544), and **Graduate** (686). See `reports/course-directory-Fall26-all-sections.xlsx` for the formatted trial. The latest user-edited style reference is saved locally at `work/archive/course-directory-Fall26-unit-border-reference-2026-12-13.xlsx`.

## Contract for future tasks

| Field | What to specify |
| --- | --- |
| Purpose and trigger | Who or what starts the operation and what it accomplishes |
| Inputs | Source, format, required fields, and prerequisites |
| Outputs | Content, format, destination, and what the next operation consumes |
| Changes | Files or records created or updated, and behavior on rerun |
| Completion | Verification, treatment of partial results, and any point that needs a decision |

Record representative inputs and expected outputs with each operation when its contract is defined. Refer to [AGENTS.md](../AGENTS.md) for established evidence and retention requirements.
