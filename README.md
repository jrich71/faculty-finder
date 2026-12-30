# Faculty Finder

An agent that helps UCSF Institute for Global Health Sciences (IGHS) researchers and their global partners
build teams for funding opportunities. Give it a funding call, or ask it to find one. It works out the expertise
the call needs and suggests people, with evidence and a source for each. The scope is in [docs/prd.md](docs/prd.md).

## What it searches for

| Where | What it looks for |
|---|---|
| Funding calls | Expertise needed, who may lead, amount, length, deadline |
| UCSF profiles, partner bios, recorded talks | Evidence that someone has done or knows what the call needs, and where they work |
| Web | Funding opportunities, and public facts about funders and organizations |

## How many web searches it makes

| Situation | Web searches | Set by |
|---|---|---|
| The documents or talks answer the question | 0 | Instruction |
| It needs a fact from the web | 1, stopping if an organization's own page answers it | Instruction |
| Before saying "Not found" | At least 2, with different words | Code: fewer than 2 can't be "done" |
| Most for one question | 4 | Code: a fifth is refused |

A repeat of the same words is refused. The minimum of 2 does not apply to gaps in a suggested team, which are
about our own people, or to questions about who will win, which nobody can answer.

## Run it

Needs Python 3.12, and a `.env` file with `GOOGLE_API_KEY` and `TAVILY_API_KEY`.

    python3.12 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python search_index.py       # build the search index, once
    .venv/bin/python agent.py "Who has worked on hepatitis C?"
    .venv/bin/python run_questions.py      # all graded questions; the report goes to reports/

## Change to the graded questions

All 15 questions were written before the first graded run. Question 15 was replaced on Dec 30, 2026, after the third
run. It asked which researcher is most likely to win the Unitaid call, which nobody can know, so it was not a useful
test. The new one asks how many proposals the Unitaid call is likely to receive: a fair question from a researcher, but
neither the call nor the web pages we checked give a number. Reports up to run-20261230-1308 use the old
question.

Two expected answers were corrected on Dec 30, 2026, after the fifth run was marked:

- Question 10 (EDCTP3) said "generally no". A US university can take part, with limits, so it now says that first.
- Question 13 (EVAH) left out a condition: the call requires a clinical implementation partner.

The questions themselves did not change, and neither did the other 12.

## Known limits

- Only 8 UCSF researchers have profiles with grants or publications here. They tend to score higher than people with short bios.
- Captions are automatic, so names and terms in talk quotes can be misspelled.
- A score measures the evidence found, not the quality of the researcher.
- Asked about one organization, it can answer with facts about its country instead. Check the source.
