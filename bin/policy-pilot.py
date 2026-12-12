"""Find and save reviewable AI-policy evidence from a varied syllabus sample."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile

from extract import extract_record, from_archive
from policy_heading import HEADING

ROOT = Path(__file__).resolve().parents[1]
AI = re.compile(
    r"\b(?:A\.?I\.?|gen[ -]?AI|(?:generative|artificial)[ \n]+intelligence|generative[ \n]+AI|"
    r"large language models?|LLMs?|Chat[ -]?GPT|Copilot|Grammarly|(?:Google[ \n]+)?Gemini|"
    r"AI[ -]generated|AI[ -]assisted|automated[ \n]+writing[ \n]+tools?)\b", re.IGNORECASE)
ADDITIONAL_AI = re.compile(
    r"\b(?:chat[ -]?bots?|text[ -]+generators?|generative[ -]+(?:tools?|models?)|"
    r"(?:text|image|code)[ -]+generation[ -]+tools?|GPT-?[345](?:\.\d)?|"
    r"Anthropic(?:[ \n]+Claude)?|Midjourney|DALL[ -]?E|QuillBot|"
    r"(?:software|tools?|programs?)[ \n]+that[ \n]+(?:draft|rewrite|paraphrase|generate)s?"
    r"(?:[ \n]+\w+){0,2}[ \n]+(?:text|writing|answers?|code|images?))\b", re.I)
BROAD_AI = re.compile(
    r"\b(?:automat(?:ion|ed|ic)|robots?|robotics|bots?|machine[ \n]+learning|"
    r"(?:writing|coding)[ \n]+assistants?)\b", re.I)
RULE_LANGUAGE = re.compile(
    r"\b(?:may|must|shall|cannot|prohibit\w*|allow\w*|forbid\w*|unauthori[sz]ed|"
    r"permit\w*|require\w*|disclos\w*|acknowledg\w*)\b", re.I)
COURSEWORK = re.compile(
    r"\b(?:assignments?|assessments?|coursework|submi\w+|exams?|quizzes?|essays?|"
    r"papers?|graded|homework|drafts?|reports?|projects?|student work)\b", re.I)
INDIRECT = re.compile(
    r"\b(?:unauthori[sz]ed[ \n]+(?:assistance|tools?|aid|collaboration|information|resources?)|"
    r"(?:all|submitted)[ \n]+work[ \n]+(?:must|should)[ \n]+be[ \n]+"
    r"(?:your[ \n]+own|completed[ \n]+independently))\b", re.IGNORECASE)
LINK_AI = re.compile(r"(?:chatgpt|generative[-_/+ ]?(?:ai|artificial)|(?:^|[/_-])ai(?:$|[/_.?#-]))", re.I)
PDF_PARAGRAPH = re.compile(r"(?m)^[ \t]*\S[^\n]*(?:\n(?![ \t]*(?:\n|$))[^\n]+)*")
LIST_ITEM = re.compile(r"(?m)^[ \t]*(?:[•●▪◦]|\d{1,2}[.)])\s+")
LIST_INTRO = re.compile(r"\b(?:acceptable uses|examples of|include|following)\b.*:\s*$",
                        re.IGNORECASE | re.DOTALL)
GAP_FLAGS = {
    "legacy_word_plain_text_only", "page_without_text_check_for_ocr",
    "page_with_sparse_text_check_for_ocr", "pdf_links_unavailable", "unresolved_word_link",
}


def passages(record):
    for index, block in enumerate(record["blocks"], 1):
        location = {key: block[key] for key in ("part", "paragraph", "page") if key in block}
        location["block"] = index
        text = block["text"]
        if "page" not in block:
            yield text, location, block.get("links", [])
            continue
        for match in PDF_PARAGRAPH.finditer(text):
            start = text.count("\n", 0, match.start()) + 1
            paragraph = match.group()
            boundaries = sorted({0, len(paragraph), *(item.start() for item in LIST_ITEM.finditer(paragraph))})
            for left, right in zip(boundaries, boundaries[1:]):
                chunk = paragraph[left:right].removesuffix("\n")
                line = start + paragraph.count("\n", 0, left)
                yield chunk, {**location, "lines": [line, line + chunk.count("\n")]}, []
        for link in block.get("links", []):
            yield "", location, [link]


def same_location(first, second):
    return all(first.get(key) == second.get(key) for key in ("part", "page"))


def expanded_match(units, index):
    text, location, links = units[index]
    if match := ADDITIONAL_AI.search(text):
        return {"trigger": match[0], "method": "additional_term"}
    for link in links:
        if match := ADDITIONAL_AI.search((link.get("label") or "") + " " + (link.get("url") or "").replace("-", " ")):
            return {"trigger": match[0], "method": "additional_link_term"}
    match = BROAD_AI.search(text)
    if not match:
        return None
    neighbors = [{"text": part, "location": where} for part, where, _ in
                 units[max(0, index - 1):index + 2] if same_location(location, where)]
    context = "\n".join(item["text"] for item in neighbors)
    if RULE_LANGUAGE.search(context) and COURSEWORK.search(context):
        return {"trigger": match[0], "method": "contextual_term", "context": neighbors}
    return None


def find_evidence(record, expanded=False):
    units = list(passages(record))
    candidates = []
    list_intro = None
    for index, (text, location, links) in enumerate(units):
        previous = units[index - 1] if index else None
        follows_heading = bool(previous and HEADING.fullmatch(previous[0].strip())
                               and previous[1].get("part") == location.get("part")
                               and previous[1].get("page") == location.get("page"))
        additional = expanded_match(units, index) if expanded else None
        selected_links = [
            {**link, "status": "not_fetched" if link.get("url") else "destination_unresolved"}
            for link in links if AI.search(link.get("label") or "")
            or LINK_AI.search(link.get("url") or "") or AI.search(text) or follows_heading
            or (additional and additional["method"] == "additional_link_term")
        ]
        follows_list_intro = bool(list_intro and "page" in location
                                  and location["page"] == list_intro["location"]["page"]
                                  and LIST_ITEM.match(text))
        if not follows_list_intro:
            list_intro = None
        if AI.search(text):
            kind = "explicit_ai_mention"
        elif follows_list_intro:
            kind = "ai_policy_list_item"
        elif follows_heading and (text.strip() or selected_links):
            kind = "under_ai_heading"
        elif selected_links:
            kind = "external_ai_reference"
        elif INDIRECT.search(text):
            kind = "potential_indirect_rule"
        elif additional:
            kind = "expanded_ai_candidate"
        else:
            continue
        context = previous if follows_heading else None
        candidates.append({"kind": kind, "text": text, "location": location, "links": selected_links,
                           **({"precedingHeading": {"text": context[0], "location": context[1]}}
                              if context else {}),
                           **({"listIntro": list_intro} if follows_list_intro else {}),
                           **({"expandedMatch": additional} if additional else {})})
        if "page" in location and kind in {"explicit_ai_mention", "under_ai_heading"} and LIST_INTRO.search(text):
            list_intro = {"text": text, "location": location}
    return candidates


def source_group(result):
    if result.get("archive"):
        return result["archive"]
    parts = Path(result["path"]).parts
    return parts[1] if len(parts) > 2 else "loose"


def select_sample(results):
    groups = {"explicit": [], "indirect_only": [], "no_candidate": []}
    seen = set()
    for result in results:
        if result["status"] == "failed" or result["sha256"] in seen:
            continue
        seen.add(result["sha256"])
        saved = json.loads((ROOT / result["output"]).read_text(encoding="utf-8"))["extraction"]
        evidence = find_evidence(saved)
        category = ("explicit" if any(item["kind"] != "potential_indirect_rule" for item in evidence)
                    else "indirect_only" if evidence else "no_candidate")
        groups[category].append(result)

    selected = []
    for category, limit in (("explicit", 6), ("indirect_only", 3), ("no_candidate", 3)):
        pool = groups[category].copy()
        by_source, by_format = Counter(), Counter()
        for _ in range(min(limit, len(pool))):
            entry = min(pool, key=lambda row: (by_source[source_group(row)], by_format[row["extension"]], row["path"]))
            pool.remove(entry)
            by_source[source_group(entry)] += 1
            by_format[entry["extension"]] += 1
            selected.append((category, entry))
    if len(selected) < 12:
        selected_ids = {entry["sha256"] for _, entry in selected}
        extras = ((category, entry) for category in ("indirect_only", "explicit", "no_candidate")
                  for entry in groups[category] if entry["sha256"] not in selected_ids)
        for item in extras:
            selected.append(item)
            if len(selected) == 12:
                break
    return selected


def review_record(result, category, refresh, level):
    archive = result.get("archive")
    saved = json.loads((ROOT / result["output"]).read_text(encoding="utf-8"))["extraction"]
    record = saved
    gaps = []
    if refresh:
        source = saved["source"]
        fresh = (from_archive(ROOT / (source.get("archive") or archive), source["path"])
                 if archive else extract_record(ROOT / source["path"], source))
        if fresh["sha256"] != saved["sha256"]:
            raise ValueError("Source changed after the intake run. Generate a fresh intake manifest.")
        record = fresh
    elif result["extension"] in {".doc", ".docx", ".dotx"} and not record.get("wordNotesScanned"):
        gaps.append("word_footnotes_and_endnotes_not_checked")
    gaps.extend(flag for flag in record["review_flags"] if flag in GAP_FLAGS)
    candidates = find_evidence(record)
    status = "candidates_found" if candidates else "source_incomplete" if gaps else "no_candidate_found"
    return {"source": {"path": result["path"], "archive": archive}, "sha256": result["sha256"],
            "intakeExtraction": result["output"], "refreshed": refresh, "sampleCategory": category,
            "academicLevel": level,
            "status": status, "gaps": gaps, "candidates": candidates}


def select_comparison(manifest, baseline):
    available = {(entry["path"], entry.get("archive"), entry["sha256"]): entry
                 for entry in manifest["results"] if entry["status"] != "failed"}
    sample = []
    for row in baseline["results"]:
        source = row["source"]
        entry = available.get((source["path"], source.get("archive"), row["sha256"]))
        if entry is None:
            raise ValueError(f"Baseline syllabus is missing or changed: {source['path']}")
        sample.append((row["sampleCategory"], entry))
    return sample


def passage_key(candidate):
    return json.dumps([candidate["location"], candidate["text"],
                       [link.get("url") for link in candidate["links"]]], sort_keys=True)


def compare_search(entry):
    saved = json.loads((ROOT / entry["output"]).read_text(encoding="utf-8"))["extraction"]
    before = {passage_key(candidate) for candidate in find_evidence(saved)}
    return [candidate for candidate in find_evidence(saved, expanded=True)
            if passage_key(candidate) not in before]


def save_search_comparison(manifest, baseline, results):
    date = datetime.now(timezone(timedelta(hours=-6))).strftime("%m-%d-%y")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    summary = {"selected": len(results), "newCandidates": sum(len(row["newCandidates"]) for row in results),
               "syllabiWithNewCandidates": sum(bool(row["newCandidates"]) for row in results)}
    for number in range(1, 1000):
        suffix = f"-{number:02}" if number > 1 else ""
        path = reports / f"policy-search-{date}{suffix}.json"
        try:
            stream = path.open("x", encoding="utf-8")
        except FileExistsError:
            continue
        with stream:
            json.dump({"intakeManifest": str(manifest), "baselineSample": str(baseline),
                       "summary": summary, "results": results}, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(json.dumps({"report": str(path.relative_to(ROOT)), **summary}))
        return
    raise RuntimeError("Too many policy search reports for this date.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--refresh", action="store_true", help="Re-extract the selected source documents")
    parser.add_argument("--compare", type=Path, help="Repeat a policy pilot sample with expanded search")
    args = parser.parse_args()
    if args.compare and args.refresh:
        parser.error("--compare uses the same saved extraction for both searches.")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    coverage = manifest.get("coverage") or {}
    levels = coverage.get("syllabusLevels", {})
    results = []
    if args.compare:
        baseline = json.loads(args.compare.read_text(encoding="utf-8"))
        try:
            sample = select_comparison(manifest, baseline)
        except ValueError as error:
            parser.error(str(error))
        results = [{"path": entry["path"], "archive": entry.get("archive"), "sha256": entry["sha256"],
                    "academicLevel": levels.get(entry["sha256"], "unclassified"),
                    "newCandidates": compare_search(entry)} for _, entry in sample]
        save_search_comparison(args.manifest, args.compare, results)
        return
    for category, entry in select_sample(manifest["results"]):
        level = levels.get(entry["sha256"], "unclassified")
        try:
            results.append(review_record(entry, category, args.refresh, level))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError,
                ET.ParseError, zipfile.BadZipFile) as error:
            results.append({"source": {"path": entry["path"], "archive": entry.get("archive")},
                            "sha256": entry["sha256"], "sampleCategory": category, "academicLevel": level,
                            "status": "source_incomplete", "gaps": [str(error)], "candidates": []})
    date = datetime.now(timezone(timedelta(hours=-6))).strftime("%m-%d-%y")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    summary = dict(Counter(item["status"] for item in results))
    fall_2026 = coverage.get("term", "").startswith("2026 Fall Semester")
    by_level = {}
    for level in ("undergraduate", "graduate", "unclassified"):
        rows = [item for item in results if item["academicLevel"] == level]
        if not rows and level == "unclassified":
            continue
        requirement = "unknown"
        if fall_2026 and level != "unclassified":
            requirement = "required" if level == "undergraduate" else "not_required"
        by_level[level] = {"syllabi": len(rows), "outcomes": dict(Counter(item["status"] for item in rows)),
                           "policyRequirement": requirement, "templateRequirement": requirement}
    for number in range(1, 1000):
        suffix = f"-{number:02}" if number > 1 else ""
        path = reports / f"policy-pilot-{date}{suffix}.json"
        try:
            stream = path.open("x", encoding="utf-8")
        except FileExistsError:
            continue
        with stream:
            json.dump({"intakeManifest": str(args.manifest), "summary": summary, "byLevel": by_level, "results": results},
                      stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(json.dumps({"report": str(path.relative_to(ROOT)), "selected": len(results), "summary": summary,
                          "byLevel": by_level}))
        return
    parser.exit(1, "Too many policy pilot reports for this date.\n")


if __name__ == "__main__":
    main()
