"""Resolve syllabus metadata against the semester's offerings and retain evidence."""

from collections import defaultdict
import re

from course_offerings import display_section, load_offerings, owning_unit_codes
from xlsx_rows import workbook_rows


HEADERS = ("Owning Unit", "Course", "Section", "Section Title", "Instructor", "Format",
           "Delivery", "Meeting Type", "Meeting Pattern", "Semester", "Enrolled")
ALIASES = {"BIOLOGY": "BIOL", "MUS": "MUSIC", "PMAT": "MATH", "M": "MATH", "USLS": "US LS", "I E": "IE"}
EXTRA_SUBJECTS = {"IE", "WFCE", "ENT", "BCB", "NREM", "PERF", "SUSAG"}
COURSE_LABEL = re.compile(r"^course\s*(?:designat\w*|code|number|id|prefix and number)?\s*[:–—-]\s*", re.I)
BODY_LABEL = re.compile(r"^(?:course description|learning (?:outcomes|objectives)|prerequisites)\b", re.I)
SECTION_LABEL = re.compile(r"\bsec(?:tion)?s?\.?\s*[:#-]?\s+(\d{1,3}[A-Z]?|[A-Z]{1,3}\d{1,2})\b", re.I)
INSTRUCTOR = re.compile(r"^\s*(?:(?:course|lead)\s+)?(?:instructor|professor)s?\s*[:–—-]\s*(.*)$", re.I)
TITLE = re.compile(r"^\s*(?:full\s+)?(?:course|section)\s+title(?:\s*[:–—-]\s*(.*)|\s*)$", re.I)
TERM = re.compile(r"\b(Fall|Spring|Summer|Winter)\s*(20\d{2})\b|\b(20\d{2})\s*(Fall|Spring|Summer|Winter)\b", re.I)
ALL_SECTIONS = re.compile(r"(?<![A-Za-z0-9])all[ _.\t-]+(?:(?:course|lab|lecture)\s+)?sections?(?![A-Za-z0-9])", re.I)
FILE_ALL = re.compile(r"(?:^|[ _.\t-])all(?:$|[ _.\t-])", re.I)
SYLLABUS_SCOPE = re.compile(r"^(?:(?:this\s+)?(?:course\s+)?syllabus\b.{0,65}|(?:course\s+)?sections?\s*[:–—-]?\s*)?"
                            r"all\b(?:\s|$)", re.I)
LAB_LABEL = re.compile(r"(?:^|[ _.-])lab(?:oratory|s)?(?=\d|[^A-Za-z]|$)", re.I)
DESIGNATOR_LINE = re.compile(r"^course\s+(?:designator|designation|code|number)\s*$", re.I)
REFERENCE_CLAUSE = re.compile(r"\b(?:pre[- ]?requisites?|co[- ]?requisites?|prior completion|"
                              r"(?:previous|former|old|prior)\s+course\s+(?:number|code|designator)|"
                              r"formerly\s+(?:listed|numbered|known|taught)\b|formerly\s+(?=[A-Z]{2,}\s*\d))\b", re.I)


def distinct(values):
    return list(dict.fromkeys(value for value in values if value not in (None, "")))


def filename_sections_after_course(tail):
    """Read compact section labels such as -Sec06&08 without treating Sec as a section prefix."""
    match = re.match(r"[-_. ]+sec(?:tion)?s?[ ._-]*(\d{1,3}[A-Z]?(?:\s*&\s*\d{1,3}[A-Z]?)*)(?![A-Z0-9])", tail, re.I)
    return re.split(r"\s*&\s*", match[1]) if match else []


def normalize_section(value):
    return re.sub(r"^0+(?=\d)", "", value.upper())


def split_name(value):
    return [token.casefold() for token in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|[A-Z]", value)]


def normalize_title(value):
    return " ".join(re.findall(r"[\w]+", (value or "").casefold()))


def matches_instructor(row, name_clues, explicit):
    for name in (row["Instructor"] or "").splitlines():
        tokens = split_name(name)
        if tokens and (tokens[-1] in name_clues or
                       (explicit and len(set(tokens) & name_clues) >= 2)):
            return True
    return False


def x_suffix_matches(rows, titles, instructors, sections, all_sections):
    if not rows or not titles or not instructors:
        return []
    def comparable_title(title):
        return normalize_title((title or "").replace("&", " and "))
    observed = {comparable_title(title) for title in titles}
    names = set(split_name(" ".join(instructors)))
    def same_instructor(row):
        return any(len(tokens) >= 2 and tokens[-1] in names and
                   (tokens[0] in names or tokens[0][0] in names)
                   for name in (row["Instructor"] or "").splitlines() if (tokens := split_name(name)))
    candidates = [row for row in rows if comparable_title(row["Section Title"]) in observed
                  and same_instructor(row)]
    if all_sections:
        return candidates if len(candidates) == len(rows) else []
    if sections:
        expected = {normalize_section(section) for section in sections}
        candidates = [row for row in candidates if normalize_section(row["Section"]) in expected]
        if len(candidates) == len(expected) and {normalize_section(row["Section"]) for row in candidates} == expected:
            return candidates
        return []
    return candidates if len(candidates) == 1 else []


def meeting_key(row):
    if row["Section Title"] and row["Instructor"] and row["Meeting Pattern"]:
        return (row["Section"], normalize_title(row["Section Title"]), row["Instructor"], row["Meeting Pattern"])
    return None


def contact_name(value):
    name = re.split(r"\s*(?:[,;/<(]|\t|\b(?:email|phone|office)\s*[:#])", value, 1, flags=re.I)[0].strip()
    if re.fullmatch(r"(?:Dr\.?\s+|Prof\.?\s+)?[A-Z][\w'’-]+(?: +[A-Z][\w.'’-]*){1,5}", name):
        return name
    return None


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
    def __init__(self, workbook, semester, offerings, *, snapshot=None):
        directory_keys = set()
        for tab in workbook_rows(workbook.read_bytes(), collapse_whitespace=False):
            columns = {label: col for col, label in tab[0].items()} if tab else {}
            if "Unit" in columns:
                columns["Owning Unit"] = columns["Unit"]
            if any(field not in columns for field in HEADERS):
                raise ValueError(f"Expected Task 1 columns in {workbook}.")
            for source in tab[1:]:
                row = {field: source.get(columns[field]) or None for field in HEADERS}
                if not row["Course"]:
                    continue
                if row["Semester"] != semester or not row["Section"]:
                    raise ValueError(f"Invalid section or semester in {workbook}.")
                directory_keys.add((row["Course"], row["Section"]))
        if not directory_keys:
            raise ValueError(f"No course sections in {workbook}.")
        period, records, raw_count = snapshot if snapshot is not None else load_offerings(offerings)
        if period != semester:
            raise ValueError(f"The Course Offerings workbook covers {period}, expected {semester}.")
        units, _ = owning_unit_codes(records)
        self.rows = defaultdict(list)
        for record in records:
            values = display_section(record, units)[:-1]
            self.rows[record.course].append({field: value if value != "" else None
                                             for field, value in zip(HEADERS, values, strict=True)})
        offers = {(record.course, record.section) for record in records}
        self.concordance = {"offerings_rows": raw_count, "offerings_sections": len(offers),
                            "directory_sections": len(directory_keys),
                            "only_in_offerings": sorted(offers - directory_keys),
                            "only_in_directory": sorted(directory_keys - offers)}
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
            following = re.compile(r"\s*(?:/\s*(\d{3,4}[A-Z]{0,2})|[–—-]\s*(\d{4}[A-Z]{0,2})|"
                                   r"(?:[_\-.]\d{1,3}[A-Z]?)?\s*,\s*(\d{4}[A-Z]{0,2}))(?![A-Z0-9])", re.I)
            end = match.end()
            while extra := following.match(text, end):
                numbers.append(next(value for value in extra.groups() if value))
                end = extra.end()
            found.extend(self.canonical(prefix, num) for prefix in [*prefixes, subject] for num in numbers)
        return distinct(found)

    def resolve_disagreement(self, text_codes, filename_codes, titles, filename):
        text_offered = [code for code in text_codes if code in self.rows]
        file_offered = [code for code in filename_codes if code in self.rows]
        if bool(text_offered) != bool(file_offered):
            return (text_codes, "syllabus_code_in_offerings") if text_offered else (
                filename_codes, "filename_code_in_offerings")
        if (LAB_LABEL.search(filename) and text_offered and all(code.endswith("L") for code in text_offered)
                and any(code[:-1] in file_offered for code in text_offered)):
            return text_codes, "syllabus_lab_code_in_offerings"

        # Equal descriptions and the same actual meeting can establish a cross-listing.
        def meetings(codes):
            return {key for code in codes for row in self.rows[code] if (key := meeting_key(row))}

        if text_offered and file_offered and meetings(text_offered) & meetings(file_offered):
            return distinct([*text_codes, *filename_codes]), "same_section_title_instructor_and_meeting"
        exact_titles = {normalize_title(title) for title in titles}
        matching = [code for code in distinct([*text_offered, *file_offered])
                    if any(normalize_title(row["Section Title"]) in exact_titles for row in self.rows[code])]
        if matching and set(matching) <= set(text_codes):
            return text_codes, "syllabus_title_matches_offerings"
        if matching and set(matching) <= set(filename_codes):
            return filename_codes, "syllabus_title_matches_offerings"
        return text_codes, None

    def identify(self, path, blocks, decision=None):
        if decision and "courses_covered" not in decision:
            decision = None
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
            explicit = COURSE_LABEL.match(line) or DESIGNATOR_LINE.match(line)
            if explicit and not line[explicit.end():].strip() and index + 1 < len(lines):
                line, location = lines[index + 1]
            value = line[explicit.end():] if explicit and explicit.end() < len(line) and COURSE_LABEL.match(line) else line
            designation, *references = REFERENCE_CLAUSE.split(value, maxsplit=1)
            found = self.codes(designation, math_context)
            if found and re.search(r"\d{4}\s+lab(?:oratory)?\b", designation, re.I):
                found = [code + "L" if code + "L" in self.rows else code for code in found]
            if not found and explicit:
                other = re.match(r"^([A-Z][A-Z& ]{1,12})\s+(\d{4}[A-Z]{0,2})\b", designation)
                if other:
                    found = [self.canonical(*other.groups())]
            first_code = self.pattern.search(line)
            starts_with_course = first_code and (not line[:first_code.start()].strip() or
                                 self.shared_subjects.fullmatch(line[:first_code.start()]))
            if found and (explicit or (index < 18 and len(line) <= 180 and
                          (starts_with_course or "syllabus" in line.casefold()))):
                item = {"method": "course_label" if explicit else "leading_heading",
                        "text": line, "location": location, "courses": found}
                if references:
                    referenced = [code for code in self.codes(references[0], math_context)
                                  if code not in found and code not in filename_codes]
                    if referenced:
                        item["referenced_courses"] = referenced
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
        semester = self.semester
        term_clues = distinct((m[1] or m[4]).title() + (m[2] or m[3])[-2:]
                              for line in [filename, *(text for text, _ in lines[:12])]
                              for m in TERM.finditer(line))

        instructor_lines = []
        title_lines = []
        for index, (line, _) in enumerate(lines):
            if match := INSTRUCTOR.match(line):
                value = match[1].strip() or (lines[index + 1][0] if index + 1 < len(lines) else "")
                value = re.split(r"\s+(?:e-?mail|office|phone)\s*[:(]|\s*<[^>]+>", value, 1, flags=re.I)[0]
                if 1 < len(value.split()) <= 9 and "@" not in value:
                    instructor_lines.append(value)
            elif line.casefold() == "instructor contact information" and index + 1 < len(lines):
                if name := contact_name(lines[index + 1][0]):
                    instructor_lines.append(name)
            if match := TITLE.match(line):
                value = (match[1] or "").strip() or (lines[index + 1][0] if index + 1 < len(lines) else "")
                if value:
                    title_lines.append(value)

        resolution = None
        if text_codes and filename_codes:
            if set(text_codes).isdisjoint(filename_codes):
                courses, resolution = self.resolve_disagreement(text_codes, filename_codes, title_lines, filename)
                if resolution is None:
                    issues.append("course_clues_disagree")
            elif len(text_codes) > 1 and len(filename_codes) > 1:
                courses = distinct([*text_codes, *filename_codes])
            elif len(text_codes) == 1 and re.search(r"\d{4}[A-Z]{0,2}\s*[/–—-]\s*\d{4}", filename, re.I):
                courses = filename_codes

        if decision:
            courses = decision["courses_covered"]
            resolution = "source_review" if decision.get("source_review") else "user_confirmed"
            issues = [issue for issue in issues if issue != "course_clues_disagree"]

        all_sections = [{"method": "syllabus", "text": line, "location": locator}
                        for line, locator in lines if SYLLABUS_SCOPE.match(line) and
                        (ALL_SECTIONS.search(line) or re.fullmatch(r"(?:course\s+)?sections?\s*[:–—-]\s*all[.!]?", line, re.I))]
        if FILE_ALL.search(filename) or ALL_SECTIONS.search(filename):
            all_sections.append({"method": "filename", "text": filename})

        labeled = [m[1] for line, _ in lines[:25] for m in SECTION_LABEL.finditer(line)]
        file_labeled = [m[1] for m in SECTION_LABEL.finditer(filename)]
        confirmed, possible, section_clues = [], [], []
        unmatched_courses, unconfirmed, unmatched_sections = [], [], []
        instructor_conflicts, section_resolutions = [], []
        x_equivalents = {}
        equivalent_designations = {}
        names = set(split_name(" ".join(instructor_lines) or filename))
        for course in courses:
            course_rows = self.rows.get(course, [])
            candidates = list(course_rows)
            syllabus_sections = labeled.copy()
            filename_sections = file_labeled.copy()
            sources = [(item["text"], syllabus_sections) for item in evidence
                       if item["method"] in {"course_label", "leading_heading"}]
            base = course[:-1] if (not decision and course.endswith("X") and course[:-1] in text_codes
                                    and course[:-1] not in self.rows) else None
            for text, declared in [*sources, (filename, filename_sections)]:
                for match in self.pattern.finditer(text):
                    if self.canonical(*match.groups()) not in (course, base):
                        continue
                    if declared is filename_sections:
                        compact = filename_sections_after_course(text[match.end():])
                        if compact:
                            declared.extend(compact)
                            continue
                    suffix = re.match(r"[-_. ]+(\d{1,3}[A-Z]?|[A-Z]{1,3}\d{1,2})(?![A-Z0-9])",
                                      text[match.end():], re.I)
                    if suffix and not re.fullmatch(r"(?:F|FA|S|SP|SU|W|WI)\d{2}", suffix[1], re.I):
                        declared.append(suffix[1])
                        following = re.match(r"(?:[_.,]+\d{1,3}(?![A-Z0-9]))+", text[match.end()+suffix.end():], re.I)
                        if following:
                            declared.extend(re.findall(r"\d+", following[0]))
            course_sections = distinct([*syllabus_sections, *filename_sections])
            section_clues.extend(course_sections)
            if decision and course in decision.get("sections", {}):
                course_sections = decision["sections"][course]
            if base:
                equivalent = x_suffix_matches(candidates, title_lines, instructor_lines, course_sections, all_sections)
                if equivalent:
                    confirmed.extend(row for row in equivalent if row not in confirmed)
                    x_equivalents[base] = [row["Section"] for row in equivalent]
                    equivalent_designations[course] = base
                    continue
            if not candidates:
                if not decision and course in text_codes and re.search(r"\d{4}$", course):
                    alternate = course + "X"
                    equivalent = x_suffix_matches(self.rows.get(alternate, []), title_lines, instructor_lines,
                                                  course_sections, all_sections)
                    if equivalent:
                        confirmed.extend(row for row in equivalent if row not in confirmed)
                        x_equivalents[course] = [row["Section"] for row in equivalent]
                        continue
                unmatched_courses.append(course)
                continue
            if decision and decision.get("sections", {}).get(course) == []:
                unconfirmed.append(course)
                continue
            if all_sections:
                confirmed.extend(candidates)
                continue
            if course_sections:
                # Confirm each explicitly named section independently so a valid row
                # can be kept alongside another stated section that is absent.
                for value in course_sections:
                    exact = [row for row in candidates if row["Section"].upper() == value.upper()]
                    matches = exact or [row for row in candidates
                                        if normalize_section(row["Section"]) == normalize_section(value)]
                    if len(matches) == 1:
                        stated = matches[0]
                        if (len({normalize_section(v) for v in course_sections}) == 1 and
                                instructor_lines and stated["Instructor"] and
                                not matches_instructor(stated, names, True) and
                                (alternatives := [row for row in candidates if matches_instructor(row, names, True)])):
                            if len(alternatives) == 1:
                                confirmed.extend(alternatives)
                                section_resolutions.append({"course": course, "stated_section": stated["Section"],
                                                            "stated_section_instructor": stated["Instructor"],
                                                            "matched_section": alternatives[0]["Section"],
                                                            "method": "syllabus_instructor_matches_offerings"})
                            else:
                                instructor_conflicts.append({"course": course, "stated_section": stated["Section"],
                                                             "listed_instructor": stated["Instructor"],
                                                             "sections_with_syllabus_instructor": [row["Section"] for row in alternatives]})
                        elif stated not in confirmed:
                            confirmed.append(stated)
                    elif matches:
                        possible.extend(matches)
                        unconfirmed.append(course)
                    else:
                        unmatched_sections.append({"course": course, "section": value})
                continue
            elif len(candidates) > 1:
                instructor_matches = [row for row in candidates if matches_instructor(row, names, instructor_lines)]
                candidates = instructor_matches or candidates

            if len(candidates) == 1:
                confirmed.extend(candidates)
            else:
                unconfirmed.append(course)
                possible.extend(candidates)

        # If a second, explicitly named code has the same rostered meeting as a
        # confirmed section, carry the section across that cross-listing.
        shared_meetings = {key for row in confirmed if row["Course"] in text_codes and (key := meeting_key(row))}
        for course in distinct(unconfirmed):
            alternatives = [row for row in possible if row["Course"] == course]
            related = [row for row in alternatives if meeting_key(row) in shared_meetings]
            if course in text_codes and len(related) == 1:
                confirmed.extend(related)
                possible = [row for row in possible if row["Course"] != course]
                unconfirmed = [candidate for candidate in unconfirmed if candidate != course]

        if not courses:
            issues.append("course_unresolved")
        if unmatched_courses and not decision:
            issues.append("course_not_in_directory")
        if unmatched_sections:
            issues.append("section_clues_not_in_directory")
        if instructor_conflicts:
            issues.append("section_instructor_conflicts_with_offerings")
        if unconfirmed:
            issues.append("section_unresolved")

        coverage = confirmed.copy()
        for course, sections in (decision or {}).get("coverage_sections", {}).items():
            for section in sections:
                matches = [row for row in self.rows.get(course, []) if row["Section"] == section]
                if len(matches) != 1:
                    issues.append("confirmed_coverage_row_not_in_offerings")
                elif matches[0] not in coverage:
                    coverage.extend(matches)

        metadata = dict.fromkeys(HEADERS)
        metadata["Semester"] = semester
        metadata["Course"] = one_or_many(distinct(equivalent_designations.get(course, course) for course in courses))
        metadata["Section"] = "All sections" if all_sections else one_or_many(distinct(row["Section"] for row in confirmed))
        if metadata["Section"] is None and not possible and not instructor_conflicts and len(distinct(section_clues)) == 1:
            metadata["Section"] = distinct(section_clues)[0]
        roster = confirmed + possible
        for field in ("Owning Unit", "Section Title", "Instructor", "Format", "Delivery", "Meeting Type", "Meeting Pattern", "Enrolled"):
            values = distinct(row[field] for row in roster)
            if len(values) == 1 and all(row[field] == values[0] for row in roster):
                metadata[field] = values[0]
        if len(confirmed) != 1 or possible or all_sections or unmatched_sections or instructor_conflicts:
            metadata["Enrolled"] = None
        for field, observed in (("Instructor", instructor_lines), ("Section Title", title_lines)):
            if metadata[field] is None and not any(row[field] for row in confirmed):
                metadata[field] = one_or_many(distinct(observed))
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
                          "semester_clues": term_clues, "semester_source": "intake",
                          "course_resolution": resolution, "all_sections_evidence": all_sections,
                          "directory_matches": coverage, "unmatched_courses": unmatched_courses if not decision else [],
                          **({("source_review" if decision.get("source_review") else "user_decision"): decision,
                              "confirmed_outside_offerings": unmatched_courses} if decision else {}),
                          **({"workday_x_equivalents": x_equivalents,
                              "confirmed_outside_offerings": list(x_equivalents)} if x_equivalents else {}),
                          "unmatched_sections": unmatched_sections, "sections_unconfirmed_for": distinct(unconfirmed),
                          "section_instructor_conflicts": instructor_conflicts, "section_resolutions": section_resolutions,
                          "directory_candidates": [f'{row["Course"]}-{row["Section"]}' for row in possible],
                          "issues": distinct(issues)}, "graduate" if graduate else "undergraduate" if courses else "unclassified"


def one_or_many(values):
    return values[0] if len(values) == 1 else values or None
