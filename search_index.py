"""Split the documents and talks into passages, index them, and search them.

    python search_index.py     build (or rebuild) the index in data/index/

How we split, and why: each passage should answer one question on its own.
    partner list      one passage per person, so two people are never mixed
    profiles          by section; publication titles in groups of 10, without author lists
    funding calls     about 180 words with a 40-word overlap, labelled with the page or heading
    talks             about 60 seconds with a 15-second overlap, keeping a link every few seconds; "um" and "uh" removed
Search combines meaning (embeddings made on this computer, stored in Qdrant) with exact words (BM25), so names and acronyms are found.
"""

import glob
import json
import math
import os
import re
from collections import Counter, defaultdict
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()
HERE = os.path.dirname(os.path.abspath(__file__))
DOCS, VIDEOS = os.path.join(HERE, "data", "docs"), os.path.join(HERE, "data", "videos")
INDEX = os.path.join(HERE, "data", "index")
EMBED = os.environ.get("EMBED_MODEL", "BAAI/bge-small-en-v1.5")


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def windows(text, size=180, overlap=40):
    w = text.split()
    for i in range(0, max(1, len(w) - overlap), size - overlap):
        yield " ".join(w[i:i + size])


def read_doc(path):
    """Return (source link, body). The first lines, up to the blank line, are about the file, not in it."""
    head, _, body = open(path, encoding="utf-8").read().partition("\n\n")
    match = re.match(r"Source: (\S+)", head)
    return (match[1], body) if match else ("", head + "\n\n" + body)


def split_partners(body):
    lines = [l for l in body.splitlines() if l.strip()]
    for i in range(0, len(lines) - 3, 4):
        yield lines[i], " | ".join(lines[i:i + 3]) + "\n" + lines[i + 3]


SECTIONS = {"overview": "overview", "education and training": "education", "awards and honors": "awards",
            "keywords": "keywords", "research activities and funding": "funding",
            "collaboration interests": "collaboration interests", "publications": "publications"}
SKIP = {"clinical trials", "featured content", "bibliographic", "global health equity", "research", "biography"}


def split_profile(body):
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    start = lines.index("Return to Top") + 1 if "Return to Top" in lines else 0
    name, section, parts, seen = lines[start], None, defaultdict(list), set()
    for line in lines[start:]:
        low = line.lower()
        if low in SECTIONS and SECTIONS[low] not in seen:
            section = SECTIONS[low]
            if low != line or low == "publications":
                seen.add(section) if low == "publications" else None
            continue
        if low in SKIP:
            section = None if section != "publications" else section
            continue
        if section:
            parts[section].append(line)
    for section, content in parts.items():
        if section == "publications":
            titles = [l for l in content if re.search(r"\. (19|20)\d\d\b", l) and len(l) > 50]
            for i in range(0, len(titles), 10):
                yield f"publications {i + 1}-{min(i + 10, len(titles))}", name + ", publications:\n" + "\n".join(titles[i:i + 10])
        else:
            for part in windows(" ".join(content)):
                yield section, f"{name}, {section}:\n{part}"


def split_call(body):
    if "\f" in body:
        for n, page in enumerate(body.split("\f"), 1):
            for part in windows(page):
                if len(part.split()) > 15:
                    yield f"page {n}", part
        return
    heading, block = "top", []
    for line in body.splitlines() + ["\0"]:
        is_heading = line == "\0" or (3 < len(line) < 90 and line[0].isupper() and line.rstrip()[-1] not in ".,;%)")
        if is_heading and sum(len(l.split()) for l in block) > 60:
            for part in windows(" ".join(block)):
                yield heading, part
            heading, block = line, []
        block.append(line)


def load_passages():
    out = []
    for path in sorted(glob.glob(os.path.join(DOCS, "*.txt"))):
        name = os.path.basename(path)
        link, body = read_doc(path)
        split = split_partners if name.startswith("ighs-global") else split_profile if name.startswith("profile-") else split_call
        for section, text in split(body):
            out.append({"kind": "doc", "file": name, "section": section, "link": link, "text": text})
    for path in sorted(glob.glob(os.path.join(VIDEOS, "*.json"))):
        v = json.load(open(path, encoding="utf-8"))
        lines, cur = [], None
        for s in v["segments"]:                     # join captions into lines of about 8 seconds
            if cur and s["start"] - cur["start"] < 8:
                cur["text"] += " " + s["text"]
            else:
                cur = dict(s)
                lines.append(cur)
        i = 0
        while i < len(lines):
            block = [l for l in lines[i:] if l["start"] < lines[i]["start"] + 60]
            out.append({"kind": "video", "file": os.path.basename(path), "id": v["id"], "title": v["title"],
                        "speaker": v.get("speaker", ""), "date": v.get("date", ""), "works_at": v.get("works_at", ""), "start": block[0]["start"],
                        "lines": block, "text": re.sub(r"\b(?:uh|um)\b ?", "", " ".join(l["text"] for l in block))})
            if i + len(block) >= len(lines):
                break
            i = next(j for j in range(i + 1, len(lines)) if lines[j]["start"] >= lines[i]["start"] + 45)
    return out


@lru_cache(1)
def embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(EMBED)


def embed(texts, query=False):
    """Runs on this computer: no key, no cost, and nothing is sent anywhere."""
    model = embedder()
    return [v.tolist() for v in (model.query_embed(texts) if query else model.embed(texts, batch_size=32))]


@lru_cache(1)
def store():
    from qdrant_client import QdrantClient
    client = QdrantClient(path=INDEX)
    if not client.collection_exists("passages"):
        raise FileNotFoundError("No index yet. Run: python search_index.py")
    points = client.scroll("passages", limit=100000)[0]
    passages = {p.id: p.payload for p in points}
    counts = {i: Counter(words(p["text"])) for i, p in passages.items()}
    df = Counter(w for c in counts.values() for w in c)
    return client, passages, counts, df


GROUPS = {"partners": ("ighs-global",), "profiles": ("profile-",), "calls": ("evah-", "unitaid-")}


def calls_named(text):
    """The funding calls a text names, by funder, such as {"unitaid-"}."""
    return {c for c in GROUPS["calls"] if c.strip("-") in words(text)}


def overviews(hits, seen):
    """The overview of each person whose profile is in the results, unless already shown."""
    out = []
    for name in dict.fromkeys(h["file"] for h in hits if h["file"].startswith("profile-")):
        for p in store()[1].values():
            if p["file"] == name and p["section"] == "overview" and p["text"] not in seen and p not in hits:
                seen.add(p["text"])
                out.append(p)
    return out


def search(query, kind, k=8, per_file=3, group="", speaker="", call=""):
    from qdrant_client import models
    client, passages, counts, df = store()
    only = models.Filter(must=[models.FieldCondition(key="kind", match=models.MatchValue(value=kind))])
    by_meaning = [p.id for p in client.query_points("passages", query=embed([query], query=True)[0], query_filter=only, limit=len(passages)).points]
    pool = [i for i, p in passages.items() if p["kind"] == kind and p["file"].startswith(GROUPS.get(group, ("",)))]
    named = calls_named(call) or calls_named(query)
    if named:        # never mix one funder's rules with another's
        others = tuple(set(GROUPS["calls"]) - named)
        pool = [i for i in pool if not passages[i]["file"].startswith(others)]
    if call and calls_named(call):
        pool = [i for i in pool if passages[i]["file"].startswith(tuple(named))] or pool
        per_file = k
    if speaker:      # only that person's talks, if we have any
        last = words(speaker)[-1:]
        pool = [i for i in pool if last and last[0] in words(passages[i].get("speaker", ""))] or pool
    allowed = set(pool)
    by_meaning = [i for i in by_meaning if i in allowed][:40]
    average = sum(sum(counts[i].values()) for i in pool) / len(pool)

    def bm25(i):
        c, size = counts[i], sum(counts[i].values())
        return sum(math.log(1 + (len(passages) - df[w] + .5) / (df[w] + .5)) * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * size / average))
                   for w in set(words(query)) if w in c)
    by_words = [i for i in sorted(pool, key=bm25, reverse=True)[:40] if bm25(i) > 0]
    score = Counter()
    for ranking in (by_meaning, by_words):
        for rank, i in enumerate(ranking):
            score[i] += 1 / (60 + rank)
    hits, used = [], Counter()
    for i, _ in score.most_common():
        p = passages[i]
        limit = k if p["file"].startswith("ighs-global") else per_file    # each partner is a separate person
        if used[p["file"]] < limit:
            used[p["file"]] += 1
            hits.append(p)
        if len(hits) == k:
            break
    return hits


def best_parts(question, page, k=3):
    """The parts of a long web page that best match the question, in page order."""
    parts = list(windows(page))
    counts = [Counter(words(p)) for p in parts]
    df = Counter(w for c in counts for w in c)
    ask = set(words(question))
    rough = sorted(range(len(parts)), key=lambda i: -sum(math.log(1 + len(parts) / df[w]) for w in ask if w in counts[i]))[:12]
    if len(rough) > k:
        q, vectors = embed([question], query=True)[0], embed([parts[i] for i in rough])
        meaning = sorted(range(len(rough)), key=lambda j: -sum(a * b for a, b in zip(q, vectors[j])))
        score = {rough[j]: 1 / (10 + j) + 1 / (10 + meaning.index(j)) for j in range(len(rough))}
        rough = sorted(rough, key=lambda i: -score[i])[:k]
    return [parts[i] for i in sorted(rough)]


def build():
    import shutil
    from qdrant_client import QdrantClient, models
    passages = load_passages()
    vectors = embed([p["text"] for p in passages])
    shutil.rmtree(INDEX, ignore_errors=True)
    client = QdrantClient(path=INDEX)
    client.create_collection("passages", vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
    client.upsert("passages", [models.PointStruct(id=i, vector=v, payload=p) for i, (p, v) in enumerate(zip(passages, vectors))])
    client.close()
    print(f"Indexed {len(passages)} passages: {dict(Counter(p['kind'] for p in passages))}")


if __name__ == "__main__":
    build()
