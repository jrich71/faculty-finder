"""Run your graded questions and write a report you mark by hand.

    python run_questions.py                 # every question in questions.json
    python run_questions.py q03 q07         # just these

Writes reports/run-<time>.json (every step) and reports/run-<time>.md (a table to mark).
Fill the "Correct?" and "Right moment?" columns yourself, against your expected answers.
"""

import asyncio
import json
import os
import re
import sys
import time

from agent import ask, check_key, tracing

HERE = os.path.dirname(os.path.abspath(__file__))
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


async def main(ids):
    path = os.path.join(HERE, "questions.json")
    if not os.path.exists(path):
        sys.exit("No questions.json yet: run `cp questions.example.json questions.json`, then write your own.")
    questions = json.load(open(path))
    questions = [q for q in questions if not ids or q["id"] in ids]
    slots = asyncio.Semaphore(int(os.environ.get("AT_ONCE", "1")))      # 1 suits the free plan; more needs billing

    async def run(q):
        async with slots:
            r = await ask(q["question"])            # a model error is recorded as failed; it never stops the run
            print(f"{q['id']} {r['status']} · {r['model']} · tools: {', '.join(s['tool'] for s in r['steps']) or 'none'}", flush=True)
            return {**q, **r}
    results = await asyncio.gather(*(run(q) for q in questions))

    os.makedirs(os.path.join(HERE, "reports"), exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    base = os.path.join(HERE, "reports", f"run-{stamp}")
    # Web pages can contain people's email addresses. Leave them out of the saved report.
    results = json.loads(EMAIL.sub("[email removed]", json.dumps(results, ensure_ascii=False)))
    json.dump(results, open(base + ".json", "w"), indent=2)
    clean = lambda s: " ".join(str(s).split()).replace("|", "\\|")
    rows = [f"| {r['id']} | {r['source']} | {clean(r['question'])} | {clean(r['expected'])} | {clean(r['answer'])} | "
            f"{', '.join(s['tool'] for s in r['steps'])} | {r['status']}: {clean(r['reason'])} | {r['model']} |  |  |" for r in results]
    head = ("| id | source | question | expected | answer | tools | status | model | Correct? | Right moment? |\n"
            "|---|---|---|---|---|---|---|---|---|---|")
    open(base + ".md", "w").write(f"# Run {stamp}\n\n{head}\n" + "\n".join(rows) + "\n")
    print(f"\nWrote {base}.md and .json")


if __name__ == "__main__":
    check_key()
    tracing()
    asyncio.run(main(sys.argv[1:]))
