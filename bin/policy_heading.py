"""Recognize standalone AI policy headings in extracted syllabus text."""

import re


HEADING = re.compile(r"^(?:(?:course|class)\s+)?(?:use of\s+)?(?:generative\s+)?"
                     r"(?:artificial intelligence(?:\s*\([^)]*\))?|gen\s*ai|ai)"
                     r"(?:\s+(?:use|usage|policy|tools?)){0,3}\s*[:.]?$", re.I)
