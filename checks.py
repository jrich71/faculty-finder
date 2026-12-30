"""Checks made by code, not by the AI: the evidence score and the status line."""

import glob
import json
import os
import re
import unicodedata
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
POINTS = {"work": 3, "stated": 2, "keyword": 1}


def plain(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9%$]+", text.lower()))


@lru_cache(1)
def sources():
    """Every document and talk as plain text, by file name (talks also by video id)."""
    out = {}
    for path in glob.glob(os.path.join(HERE, "data", "docs", "*.txt")):
        out[os.path.basename(path)] = plain(open(path, encoding="utf-8").read())
    for path in glob.glob(os.path.join(HERE, "data", "videos", "*.json")):
        v = json.load(open(path, encoding="utf-8"))
        out[v["id"]] = plain(v["title"] + " " + v["speaker"] + " " + " ".join(s["text"] for s in v["segments"]))
    return out


def source_key(source):
    video = re.search(r"(?:youtu\.be/|v=)([\w-]{11})", source)
    if video:
        return video[1]
    name = os.path.basename(source.strip())
    return name if name in sources() else name + ".txt"


def surname(person):
    parts = plain(re.split(r",", person)[0]).split()
    return parts[-1] if parts else ""


def partner_entry(person):
    """The lines about one person in the partner list, so one partner's words can't be credited to another."""
    path = os.path.join(HERE, "data", "docs", "ighs-global-affiliates.txt")
    lines = [l for l in open(path, encoding="utf-8").read().partition("\n\n")[2].splitlines() if l.strip()]
    for i in range(0, len(lines) - 3, 4):
        if plain(lines[i].split(",")[0]) == plain(person.split(",")[0]):
            return plain(" ".join(lines[i:i + 4]))
    return ""


def score_team(requirements_json: str, matches_json: str) -> str:
    """Check and score suggested people for a funding call. Call this once, before you name a team.

    requirements_json: a JSON list of the call's expertise requirements, 3 to 6 short strings.
    matches_json: a JSON list of objects, one for each person and requirement they match:
        {"person": "full name", "requirement": "copied exactly from the list",
         "evidence": "work" (a grant, publication, project or talk), "stated" (bio, interests or country)
                     or "keyword" (only a related word appears),
         "quote": "6 to 30 words copied exactly from the source", "source": "file name or talk link"}
    Returns up to 10 people with scores, the matches that were rejected, and requirements nobody meets.
    """
    try:
        requirements, matches = json.loads(requirements_json), json.loads(matches_json)
        assert isinstance(requirements, list) and requirements and isinstance(matches, list)
    except (ValueError, AssertionError):
        return "Error: both arguments must be JSON lists."
    people, rejected = {}, []
    for m in matches:
        m = m if isinstance(m, dict) else {}
        person, need, quote = str(m.get("person", "")), m.get("requirement"), plain(m.get("quote", ""))
        key = source_key(str(m.get("source", "")))
        body = partner_entry(person) if key.startswith("ighs-global") else sources().get(key, "")
        why = ("unknown requirement" if need not in requirements else
               "unknown evidence type" if m.get("evidence") not in POINTS else
               "source not found, or the person is not in it" if not body or not surname(person) or surname(person) not in body else
               "quote too short" if len(quote.split()) < 3 else
               "quote is not in the source" if quote not in body else "")
        if why:
            rejected.append(f"{person or '?'} / {need}: {why}")
            continue
        entry = people.setdefault(plain(person.split(",")[0]), {"name": person, "needs": {}, "files": set()})
        entry["files"].add(key)
        points = POINTS[m["evidence"]]
        if points > entry["needs"].get(need, (0,))[0]:
            entry["needs"][need] = (points, m["quote"], m["source"])
    ranked = sorted(people.values(), key=lambda p: -sum(n[0] for n in p["needs"].values()))[:10]
    out = [f"Scores are out of {3 * len(requirements)}. They measure evidence found, not the quality of the researcher."]
    for n, p in enumerate(ranked, 1):
        full = any(surname(p["name"]) in plain(f) for f in sources() if f.startswith("profile-"))
        out.append(f"{n}. {p['name']}: {sum(x[0] for x in p['needs'].values())} of {3 * len(requirements)} "
                   f"({'full' if full else 'short'} profile)")
        out += [f"   {need}: {x[0]} | \"{x[1]}\" | {x[2]}" for need, x in p["needs"].items()]
    gaps = [r for r in requirements if not any(r in p["needs"] for p in ranked)]
    out.append("Requirements nobody meets: " + ("; ".join(map(str, gaps)) or "none"))
    if rejected:
        out.append("Rejected, do not use: " + "; ".join(rejected))
    return "\n".join(out)


# What the agent says when it did not find something. The instruction asks for "Not found:".
MISSING = re.compile(r"not found:|(?:could not|couldn't|cannot|can't|can not|unable to|did not|didn't) "
                     r"(?:find|predict|confirm|determine|verify|say who)|no (?:published|stated) ", re.I)


def check_status(answer: str, steps: list[dict]) -> tuple[str, str]:
    """Decide done, partial or failed from what the agent did. Every problem found is reported."""
    if not answer.strip():
        return "failed", "no answer"
    answer = answer.replace("’", "'")
    results = "\n".join(s["result"] for s in steps)
    read, body = plain(results), results.replace("\\n", "\n").replace("&amp;", "&")
    if not steps:
        return "failed", "answered without looking anything up"
    errors = [s["tool"] for s in steps if re.search(r"(?:Search error|^Error|'result': [\"']Error|not built yet)", s["result"])]
    empty = [s["tool"] for s in steps if "No results found" in s["result"] or not s["result"]]
    if len(errors) + len(empty) >= len(steps):
        return "failed", "every search failed or came back empty"
    problems = []
    urls = {u.rstrip(".,;:)]}>*_\"'") for u in re.findall(r"https?://[^\s)\]>\"|]+", answer)}
    problems += [f"link not in any result: {u}" for u in urls if u not in body]
    files = set(re.findall(r"\b((?:profile|evah|unitaid|ighs)-[\w.-]*?\w)(?:\.txt)?(?=[^\w.-]|\.?(?:\s|$)|\.txt)", answer))
    files = {f.removesuffix(".txt") for f in files if f.removesuffix(".txt") + ".txt" in sources() or f.endswith(".txt")}
    problems += [f"file not in any result: {f}" for f in files if f not in body]
    if not urls and not files:
        problems.append("no source is named")
    for quote in re.findall(r"[\"“]([^\"“”]{25,}?)[\"”]", answer):
        pieces = [plain(p) for p in re.split(r"\.\.\.|…|\[[^\]]*\]", quote)]
        if any(p and p not in read for p in pieces):
            problems.append(f"quote not in any result: {quote[:60]}")
    asked = " ".join(json.dumps(s["args"]) for s in steps if s["tool"] != "score_team")
    text = re.sub(r"https?://\S+|\b\d{1,2}:\d{2}(?::\d{2})?\b|(?m:^\s*\d+[.)])", " ", answer)
    text = re.sub(r"\b(?:%s)\S*" % "|".join(map(re.escape, files)), " ", text) if files else text
    have = set(re.findall(r"\d+(?:\.\d+)?", (results + " " + asked).replace(",", "")))
    for number in sorted(set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))):
        if len(number) > 1 and number not in have:
            problems.append(f"number not in any result: {number}")
    if errors:
        problems.append("a tool failed: " + ", ".join(sorted(set(errors))))
    if any(s["tool"] == "score_team" and "Rejected, do not use" in s["result"] for s in steps[-1:]):
        problems.append("some suggested matches were rejected")
    missing = bool(MISSING.search(answer))
    if missing and not urls and not files:
        return "failed", "it says it did not find the answer"
    if missing:
        problems.insert(0, "it says part of the answer was not found")
    return ("partial", "; ".join(problems[:5])) if problems else ("done", "every link, file, quote and number was in a result it read")
