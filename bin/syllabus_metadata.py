"""Resolve syllabus metadata against the semester course directory and retain evidence."""

from collections import defaultdict
import re

from xlsx_rows import workbook_rows


HEADERS = ("Owning Unit", "Course", "Section", "Section Title", "Instructor", "Format",
           "Delivery", "Meeting Type", "Meeting Pattern", "Semester", "Enrolled")
COLUMNS = "ABCDEFGHIJK"
ALIASES = {"BIOLOGY": "BIOL", "MUS": "MUSIC", "PMAT": "MATH", "M": "MATH", "USLS": "US LS"}
EXTRA_SUBJECTS = {"IE", "WFCE", "ENT", "BCB", "NREM", "PERF"}
COURSE_LABEL = re.compile(r"^course\s*(?:designat\w*|code|number|id|prefix and number)?\s*[:–—-]\s*", re.I)
BODY_LABEL = re.compile(r"^(?:course description|learning (?:outcomes|objectives)|prerequisites)\b", re.I)
SECTION_LABEL = re.compile(r"\bsec(?:tion)?s?\.?\s*[:#-]?\s+(\d{1,3}[A-Z]?|[A-Z]{1,3}\d{1,2})\b", re.I)
INSTRUCTOR = re.compile(r"^\s*(?:(?:course|lead)\s+)?(?:instructor|professor)s?\s*[:–—-]\s*(.*)$", re.I)
TITLE = re.compile(r"^\s*(?:course|section)\s+title\s*[:–—-]\s*(\S.*)$", re.I)
TERM = re.compile(r"\b(Fall|Spring|Summer|Winter)\s*(20\d{2})\b|\b(20\d{2})\s*(Fall|Spring|Summer|Winter)\b", re.I)


def distinct(values):
    return list(dict.fromkeys(value for value in values if value not in (None, "")))


def normalize_section(value):
    return re.sub(r"^0+(?=\d)", "", value.upper())


def split_name(value):
    return [token.casefold() for token in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|[A-Z]", value)]


def opening_lines(blocks):
    lines = []
    for block in blocks:
        if block.get("part", "word/document.xml") != "word/document.xml" or block.get("page", 1) != 1:
            continue
        location = {key: block[key] for key in ("page", "part", "paragraph") if key in block}
        text = block["text"] or block.get("ocr", {}).get("text", "")
        for number, line in enumerate(text.splitlines(), 1):
            if line.strip():
                lines.append((line.strip(), location | ({"line": number} if "page" in location else {})))
                if len(lines) == 45:
                    return lines
    return lines


class CourseDirectory:
    def __init__(self, workbook, semester):
        self.rows = defaultdict(list)
        for tab in workbook_rows(workbook.read_bytes(), collapse_whitespace=False):
            if not tab or tuple(tab[0].get(col) for col in COLUMNS) != HEADERS:
                raise ValueError(f"Expected Task 1 columns in {workbook}.")
            for source in tab[1:]:
                row = {field: source.get(col) or None for field, col in zip(HEADERS, COLUMNS)}
                if not row["Course"]:
                    continue
                if row["Semester"] != semester or not row["Section"]:
                    raise ValueError(f"Invalid section or semester in {workbook}.")
                row["Enrolled"] = int(row["Enrolled"]) if row["Enrolled"] is not None else None
                self.rows[row["Course"]].append(row)
        if not self.rows:
            raise ValueError(f"No course sections in {workbook}.")
        self.semester = semester
        self.subjects = {code.rsplit(" ", 1)[0] for code in self.rows} | EXTRA_SUBJECTS
        self.aliases = {key: value for key, value in ALIASES.items() if key not in self.subjects}
        subjects = sorted(self.subjects | self.aliases.keys(), key=lambda s: (-len(s), s))
        expr = "|".join(re.escape(subject) for subject in subjects)
        self.pattern = re.compile(rf"(?<![A-Z0-9])({expr})[ \t_.-]*(\d{{3,4}}[A-Z]{{0,2}})(?![A-Z0-9])", re.I)
        self.shared_subjects = re.compile(rf"((?:(?:{expr})\s*/\s*)+)$", re.I)

    def canonical(self, subject, number):
        subject = self.aliases.get(subject.upper(), subject.upper())
        number = number.upper()
        code = f"{subject} {number}"
        if re.match(r"^\d{3}(?!\d)", number):
            updated = f"{subject} {number[:3]}0{number[3:]}"
            if updated in self.rows and code not in self.rows:
                return updated
        return code

    def codes(self, text, math_context=False):
        found = []
        for match in self.pattern.finditer(text):
            subject, number = match.groups()
            if subject.upper() == "M" and not math_context:
                continue
            shared = self.shared_subjects.search(text[:match.start()])
            prefixes = [part.strip() for part in shared[1].split("/") if part.strip()] if shared else []
            numbers = [number]
            following = re.compile(r"\s*(?:/\s*(\d{3,4}[A-Z]{0,2})|[,–—-]\s*(\d{4}[A-Z]{0,2}))(?![A-Z0-9])", re.I)
            end = match.end()
            while extra := following.match(text, end):
                numbers.append(extra[1] or extra[2])
                end = extra.end()
            found.extend(self.canonical(prefix, num) for prefix in [*prefixes, subject] for num in numbers)
        return distinct(found)

    def identify(self, path, blocks):
        lines = opening_lines(blocks)
        filename = path.stem
        math_context = any("math" in part.casefold() for part in path.parts)
        filename_codes = self.codes(filename, math_context)
        folder_codes = self.codes(" / ".join(path.parts[:-1]), math_context)
        evidence = []
        leading = []
        for index, (line, location) in enumerate(lines):
            if BODY_LABEL.match(line):
                break
            explicit = COURSE_LABEL.match(line)
            if explicit and not line[explicit.end():].strip() and index + 1 < len(lines):
                line, location = lines[index + 1]
            value = line[explicit.end():] if explicit and explicit.end() < len(line) and COURSE_LABEL.match(line) else line
            found = self.codes(re.split(r"\b(?:pre|co)[- ]?requisites?\b", value, 1, flags=re.I)[0], math_context)
            if not found and explicit:
                other = re.match(r"^([A-Z][A-Z& ]{1,12})\s+(\d{4}[A-Z]{0,2})\b", value)
                if other:
                    found = [self.canonical(*other.groups())]
            first_code = self.pattern.search(line)
            starts_with_course = first_code and (not line[:first_code.start()].strip() or
                                 self.shared_subjects.fullmatch(line[:first_code.start()]))
            if found and (explicit or (index < 18 and len(line) <= 180 and
                          (starts_with_course or "syllabus" in line.casefold()))):
                item = {"method": "course_label" if explicit else "leading_heading",
                        "text": line, "location": location, "courses": found}
                if explicit:
                    evidence.append(item)
                    break
                leading.append(item)
        evidence = evidence or [item for item in leading if set(item["courses"]) & set(filename_codes)][:1] or leading[:1]
        text_codes = evidence[0]["courses"] if evidence else []
        # Some source heads use the older three-digit number while the filename supplies four digits.
        for index, course in enumerate(text_codes):
            updated = re.sub(r" (\d{3})([A-Z]{0,2})$", r" \g<1>0\2", course)
            if updated != course and updated in filename_codes:
                text_codes[index] = updated
        if filename_codes:
            evidence.append({"method": "filename", "text": filename, "courses": filename_codes})
        if folder_codes:
            evidence.append({"method": "folder", "text": str(path.parent), "courses": folder_codes})

        issues = []
        courses = text_codes or filename_codes or folder_codes
        if text_codes and filename_codes:
            shared = set(text_codes) & set(filename_codes)
            if not shared:
                issues.append("course_clues_disagree")
                # The syllabus heading takes precedence. Keep the disagreement for review.
            elif len(text_codes) > 1 and len(filename_codes) > 1:
                courses = distinct([*text_codes, *filename_codes])

        # A filename with a range can identify a second course when the opening title
        # identifies only the first. Keep that source distinction visible.
        if len(text_codes) == 1 and len(filename_codes) > 1 and text_codes[0] in filename_codes:
            if re.search(r"\d{4}[A-Z]{0,2}\s*[/–—-]\s*\d{4}", filename, re.I):
                courses = filename_codes

        semester = self.semester
        term_clues = distinct((m[1] or m[4]).title() + (m[2] or m[3])[-2:]
                              for line in [filename, *(text for text, _ in lines[:12])]
                              for m in TERM.finditer(line))
        if len(term_clues) == 1:
            semester = term_clues[0]
        if len(term_clues) > 1 or semester != self.semester:
            issues.append("semester_clues_disagree_with_intake")

        instructor_lines = []
        title_lines = []
        for index, (line, _) in enumerate(lines):
            if match := INSTRUCTOR.match(line):
                value = match[1].strip() or (lines[index + 1][0] if index + 1 < len(lines) else "")
                value = re.split(r"\s+(?:e-?mail|office|phone)\s*[:(]|\s*<[^>]+>", value, 1, flags=re.I)[0]
                if 1 < len(value.split()) <= 9 and "@" not in value:
                    instructor_lines.append(value)
            if match := TITLE.match(line):
                title_lines.append(match[1].strip())

        labeled = [m[1] for line, _ in lines[:25] for m in SECTION_LABEL.finditer(line)]
        labeled.extend(m[1] for m in SECTION_LABEL.finditer(filename))
        confirmed, possible, section_clues = [], [], []
        for course in courses:
            course_rows = self.rows.get(course, [])
            candidates = list(course_rows)
            course_sections = labeled.copy()
            for text in [*(item["text"] for item in evidence if item["method"] in {"course_label", "leading_heading"}), filename]:
                for match in self.pattern.finditer(text):
                    if self.canonical(*match.groups()) != course:
                        continue
                    suffix = re.match(r"[-_. ]+(\d{1,3}[A-Z]?|[A-Z]{1,3}\d{1,2})(?![A-Z0-9])",
                                      text[match.end():], re.I)
                    if suffix and not re.fullmatch(r"(?:F|FA|S|SP|SU|W|WI)\d{2}", suffix[1], re.I):
                        course_sections.append(suffix[1])
            course_sections = distinct(course_sections)
            section_clues.extend(course_sections)
            if course_sections and candidates:
                exact = [row for row in candidates if row["Section"].upper() in {value.upper() for value in course_sections}]
                normalized = [row for row in candidates if normalize_section(row["Section"]) in
                              {normalize_section(value) for value in course_sections}]
                candidates = exact or normalized
                if not candidates:
                    issues.append("section_clues_not_in_directory")
            elif len(candidates) > 1:
                names = set(split_name(" ".join(instructor_lines) or filename))
                instructor_matches = [row for row in candidates if any(
                    (parts := split_name(name)) and parts[-1] in names
                    for name in (row["Instructor"] or "").splitlines())]
                candidates = instructor_matches or candidates

            if semester == self.semester and len(term_clues) <= 1:
                if len(candidates) == 1 or (course_sections and candidates and
                   len({normalize_section(row["Section"]) for row in candidates}) == len(candidates)):
                    confirmed.extend(candidates)
                elif candidates:
                    possible.extend(candidates)

        if not courses:
            issues.append("course_unresolved")
        elif any(course not in self.rows for course in courses):
            issues.append("course_not_in_directory")
        if courses and not confirmed:
            issues.append("section_unresolved")

        metadata = dict.fromkeys(HEADERS)
        metadata["Semester"] = semester
        metadata["Course"] = one_or_many(courses)
        metadata["Section"] = one_or_many(distinct(row["Section"] for row in confirmed))
        if metadata["Section"] is None and len(distinct(section_clues)) == 1:
            metadata["Section"] = distinct(section_clues)[0]
        roster = confirmed + possible
        for field in ("Owning Unit", "Section Title", "Instructor", "Format", "Delivery", "Meeting Type", "Meeting Pattern", "Enrolled"):
            values = distinct(row[field] for row in roster)
            if len(values) == 1 and all(row[field] == values[0] for row in roster):
                metadata[field] = values[0]
        if instructor_lines:
            metadata["Instructor"] = one_or_many(distinct(instructor_lines))
        if title_lines:
            metadata["Section Title"] = one_or_many(distinct(title_lines))
        if not metadata["Section Title"] and courses:
            titles = distinct(row["Section Title"] for course in courses for row in self.rows.get(course, []))
            if len(titles) == 1:
                metadata["Section Title"] = titles[0]
        if not metadata["Owning Unit"] and courses:
            units = distinct(row["Owning Unit"] for course in courses for row in self.rows.get(course, []))
            if len(units) == 1:
                metadata["Owning Unit"] = units[0]
        known_level = courses or text_codes
        graduate = any(re.match(r"[5-9]\d{3}", code.rsplit(" ", 1)[-1]) for code in known_level)
        return metadata, {"course_evidence": evidence, "section_clues": distinct(section_clues),
                          "syllabus_instructor": distinct(instructor_lines), "syllabus_title": distinct(title_lines),
                          "semester_clues": term_clues, "directory_matches": confirmed,
                          "directory_candidates": [f'{row["Course"]}-{row["Section"]}' for row in possible],
                          "issues": distinct(issues)}, "graduate" if graduate else "undergraduate" if courses else "unclassified"


def one_or_many(values):
    return values[0] if len(values) == 1 else values or None
