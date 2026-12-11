# AI Syllabus Policy Agent

A local Node.js project for extracting AI policy language from Word and PDF syllabi and building a searchable research corpus. The first phase focuses on faithful text extraction, traceable policy passages, and course metadata. Later phases will compare policies with template language, identify exemplary policies and candidates for shared wording, and report patterns across courses and semesters.

## Local workspace

| Path | Purpose |
| --- | --- |
| `intake-26F/` | Convention for fall 2026 intake. The existing folder is `intake-26Fall/` and is accessible through the Desktop alias. |
| `data/` | Planned home of the SQLite database and retained text extractions. |
| `reports/` | Planned home of batch manifests and verification reports. |
| `work/` | Temporary staging for unpacking and extraction. |

Drop ZIPs, folders, and individual syllabi into the semester intake folder as received. The planned importer will traverse nested directories, track source locations and Box references when available, and verify results before inputs qualify for purge. Box is the archive for the originals.

## Status

The repository is set up for development. The importer and purge command have yet to be implemented. The first milestone is to inventory a mixed intake batch, read one Word or PDF file through the same pipeline, and produce a verification report.
