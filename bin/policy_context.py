"""Identify clear course-content mentions in exported AI evidence."""

import re


AI_INSTRUCTION = re.compile(
    r"\b(?:prohibit\w*|forbid\w*|allow(?:ed|able)|permit(?:ted|s|ting)?|"
    r"unauthori[sz]ed|misconduct|cheat\w*|disclos\w*|attribut\w*|acknowledg\w*|"
    r"(?:may|must|should|can|cannot|could|will)\s+(?:not\s+)?(?:use|be used|rely on|consult|ask|submit|disclose)|"
    r"(?:do not|don['’]t|avoid|without)\s+(?:use|using|relying on)|"
    r"(?:use|ask|consult)\s+(?:(?:an?|the|external|generative|gen)\s+)*(?:AI|ChatGPT|LLMs?)\b|"
    r"if\s+(?:you|students?)\s+(?:ever\s+)?(?:use|are unsure)|"
    r"submit\s+(?:all\s+)?(?:your\s+)?(?:AI|prompts)|"
    r"(?:AI|ChatGPT|LLMs?)[^.!?]{0,50}\b(?:required|optional|encouraged|discouraged|prohibited)\b|"
    r"(?:no|never)\s+(?:(?:use|using)\s+of\s+)?(?:generative\s+|gen\s*)?(?:AI|ChatGPT)\b)",
    re.I,
)
READING = re.compile(
    r"^(?:[\"“']?(?:chapter|lesson)\s+\d+\s*[:(–—-]|"
    r"(?:textbook|readings?)\s*:\s*(?:read|review|see)\b|"
    r"(?:[A-Z][\w’'-]+,\s+[^.!?]+|[A-Z][\w’'-]+\s+et al\.)"
    r".{0,500}\b(?:19|20)\d{2}\b|"
    r"[\"“].{5,240}[\"”]\s+(?:from|in)\s+.+(?:\((?:video|article|reading|podcast)\)|\bPress\b))",
    re.I,
)
SCHEDULE = re.compile(
    r"^(?:week\s+(?:\d+|topic)|major activities\s*/\s*week|"
    r"module\s+\d+:|(?:mon|tue|wed|thu|fri)(?:day|sday|nesday|rsday)?\s*:|"
    r"(?:in[\s-]+class(?:\s+assignments?)?|AP)\s*:|"
    r"(?:weekly\s+response\s+due\s+)?consultation\s+on\b|"
    r".{1,95}\b(?:assignment|project|workflow)\b.{0,40}\bdue\b)",
    re.I,
)
ASSIGNMENT_TOPIC = re.compile(
    r"^(?:essay prompt\s+\d+\s*:|"
    r"(?:students\s+)?(?:will\s+also\s+)?complete\s+a\s+project\s+that\s+(?:critique\w*|examine\w*|analy[sz]\w*)\b|"
    r"(?:critical\s+)?AI\s+(?:project|assignment)(?:\s*[–—-]\s*\d+\s*%)?\s*$)",
    re.I,
)
COURSE_CONTENT = re.compile(
    r"^(?:full course title\b|course overview\s*:|"
    r"the final third of the course introduces\b|"
    r".{0,100}\s+\(AI\)\s*:\s*syllabus\s*$|"
    r"(?:identify|describe|recognize)\s+(?:the|how)\s+(?:relationship|assumptions|social|changing landscape)\b)",
    re.I,
)


def course_context(candidate):
    """Return the reason to move an unambiguous course mention out of Passages."""
    text = " ".join(candidate["text"].split())
    if (candidate["links"] or candidate.get("precedingHeading") or candidate.get("listIntro")
            or candidate["kind"] != "explicit_ai_mention" or AI_INSTRUCTION.search(text)):
        return ""
    if READING.search(text):
        return "Reading or citation"
    if SCHEDULE.search(text):
        return "Schedule or activity listing"
    if ASSIGNMENT_TOPIC.search(text):
        return "Assignment topic"
    if COURSE_CONTENT.search(text):
        return "Course title, objectives, or description"
    return ""

UNSELECTED_TEMPLATE = re.compile(r"^\[\s*\[?\s*(?:example|guidance|tbd)\b|^(?:tbd|n/?a)[.\s]*$", re.I)
UNRESOLVED_REFERENCE = re.compile(
    r"^(?:see\s+(?:the\s+)?(?:specific\s+)?(?:course\s+)?(?:AI\s+)?policy(?:\s+(?:above|below))?|"
    r"student code of conduct|\d{1,2})[.\s]*$", re.I,
)
POLICY_CLUE = re.compile(
    r"\b(?:rules?|polic(?:y|ies)|independent(?:ly)?|own work|citing|citation|cite|verif\w*|"
    r"responsib\w*|confirm|require\w*|only|never|must|should|refrain|acceptable|inappropriate|"
    r"submit\w*|ask|check|discuss|documen\w*|prompt\w*|quiz\w*|exam\w*|grading|assessment\w*)\b",
    re.I,
)
GENERAL_COMMENT = re.compile(
    r"^(?:this course will\s+\(?re\)?introduce|(?:properly used,\s*)?(?:generative\s+)?AI can be (?:helpful|a useful tool)|"
    r"currently,\s+generative AI does not work well|AI is at best|"
    r"(?:while\s+)?external AI tools.{0,100}\bcan be useful for general information\b)",
    re.I,
)

def review_reason(candidate):
    """Flag source text that needs context before treating it as a policy passage."""
    text = " ".join(candidate["text"].split())
    if UNSELECTED_TEMPLATE.search(text):
        return "Template guidance, example, or placeholder"
    if candidate["kind"] == "potential_indirect_rule":
        return "General integrity wording; AI connection unclear"
    if not text and candidate["links"]:
        return "Link without accompanying passage"
    if UNRESOLVED_REFERENCE.fullmatch(text):
        return "Cross-reference or extraction fragment"
    if candidate.get("listIntro") or AI_INSTRUCTION.search(text) or POLICY_CLUE.search(text):
        return ""
    if candidate["links"]:
        return "Linked reference; policy relevance unclear"
    if text.startswith(("•", "-", "–", "—")):
        return ""
    if len(text.split()) <= 8:
        return "Short label or fragment; scope unclear"
    if GENERAL_COMMENT.search(text):
        return "General comment; student expectation unclear"
    return ""
