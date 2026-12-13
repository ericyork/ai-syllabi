# v10 workflow

## Task 1. Semester course directory

Run this task from the repository root at the start of semester processing.

```sh
.venv/bin/python bin/semester-course-directory.py intake-26Fall
```

1. Find the single top-level `.xlsx` file named for Course Offerings. The Fall 2026 trial uses `intake-26Fall/2026fall LAS course offerings.xlsx`. An exact workbook path can also be passed. A missing workbook is an error. If several workbooks match, pass the one to use. The Fall 2026 folder can be addressed as `intake-26Fall` or `intake-26F` when only one exists.
2. Read one academic period from the workbook. Each data sheet needs Course, Course Section, Academic Period, Academic Level, Meeting Type, Delivery Mode, Instructional Format, Instructor - Role 1, Meeting Patterns, Owning Academic Unit, and Number of Enrollments. Course and Course Section supply the course code, section ID, and section title. Use semester plus two-digit year for Academic Period, such as `Fall26`.
3. Keep one row per course code and section for that period. Combine distinct nonempty instructor and meeting-pattern values from repeated rows. If repeated rows disagree on another populated field, report the error before replacing an existing directory.
4. Set aside rows marked Graduate in Academic Level. Among undergraduate rows, retain Meeting Type values Online and Standard Meeting Pattern. The excluded rows remain available in the source. The task prints their counts.
5. Route eligible sections by Instructional Format. Experiential and Internship go to **Experiential and Internship**. Lab and Laboratory go to **Labs**. Other eligible sections go to **Undergraduate**. Course tags do not control routing.
6. Sort each tab by owning academic unit, course code, then section. Add a filter and sort menu to every column. Give each course block one stripe and borders around the block, with vertical column dividers. When a course spans tabs, group its sections within each tab. Preserve the owning unit, section title, instructor, instructional format, delivery mode, meeting type, and meeting pattern. Store section IDs as text and enrollments as numbers.
7. Save the resulting workbook as `reports/course-directory-SemYY.xlsx`, or use `--output` to choose a path. Read back the saved rows and verify them before replacing the destination. A rerun rebuilds the directory from the offerings workbook.

The Fall 2026 trial reconciled all 3,399 source rows. The directory holds 2,329 undergraduate sections across **Undergraduate** (1,798), **Experiential and Internship** (1), and **Labs** (530). The source retains 686 graduate sections and 384 undergraduate Arranged sections outside the directory.

## Contract for future tasks

| Field | What to specify |
| --- | --- |
| Purpose and trigger | Who or what starts the operation and what it accomplishes |
| Inputs | Source, format, required fields, and prerequisites |
| Outputs | Content, format, destination, and what the next operation consumes |
| Changes | Files or records created or updated, and behavior on rerun |
| Completion | Verification, treatment of partial results, and any point that needs a decision |

Record representative inputs and expected outputs with each operation when its contract is defined. Refer to [AGENTS.md](../AGENTS.md) for established evidence and retention requirements.
