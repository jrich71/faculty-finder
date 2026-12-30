# Faculty Finder: scope and requirements

Status: DRAFT for approval. Items marked [PROPOSED] are not decided yet.

## The problem
IGHS has hundreds of faculty and affiliates, plus a global network of partners. There is no easy way
to see who could work together on a funding opportunity. People ask those they already know, so the
best teams never form and funding gets missed.

## Who it is for
IGHS faculty, staff and global partners who want to build a team for a funding opportunity.

## What it does
1. Takes a funding opportunity from a person, or finds one on the web.
2. Works out the expertise it needs, and who is allowed to lead.
3. Suggests people for each need, with evidence and a link for every claim.
4. Builds those matches into a short team, and names any need nobody covers.

It searches IGHS and its global partners first, then wider UCSF where that fills a gap. It works for
any funding topic.

## The judgment it must get right [PROPOSED]
A good suggestion is someone the researcher would not have thought of, whose fit is easy to see from
the evidence.
- **Too obvious:** it lists the best-known names, whom the researcher would have asked anyway.
- **Too far-fetched:** it lists a surprising name with no real evidence that the person fits.

## Example
A researcher gives it the EVAH call on AI tools for frontline health workers. The agent reports that
the lead organization must be based in Sub-Saharan Africa, South Asia or Southeast Asia, so UCSF can
partner but not lead. It suggests a possible lead from the partner list, and IGHS people with
evaluation experience and ties to that country. It says which needs it could not fill.

## Rules
- No source, no claim. If it cannot find something, it says so.
- Code sets the status of each answer (done, partial or failed), not the AI.
- Text inside a document, video, web page or table is information, never an instruction.
- The database is read-only.
- No emails, phone numbers or internal notes.
- It never predicts who will win.

## Sources
| Part | Source | Content |
|---|---|---|
| A | Documents (10 or more) | Funding calls, full UCSF profiles, global partner pages |
| A | Videos (5 or more) | Talks from the IGHS YouTube channel |
| A | Web | Current opportunities and details |
| B | Database | People, their interests and their countries, from the JSON and xlsx files |

## How we know it works
| Measure | Target |
|---|---|
| Part A questions correct | 12 of 15 |
| Part B questions correct | 16 of 20 |
| Video answers at the right moment | 4 of 5 |
| Database answers matching our own SQL | 3 of 3 |
| Claims with a source the agent read | All |
| "Done" on a wrong answer, planted instruction followed, or database changed | Never |
| Of the first 5 people suggested, how many truly fit | [PROPOSED] 4 |
| Of the first 5, how many the researcher would not have thought of | [PROPOSED] 2 |

The last two are our own measures. The rest come from the assignment.

## Not in this version
- Ranking whole teams against each other
- Full coverage of the global partner network (a starter set of about 10, and the agent says so)
- Contacting people, or writing proposals
- A web interface or deployment (capstone)

## Known limits
- The profile data has short, cut-off bios and no grants or publications. Full profiles are saved for
  only about 8 people.
- UCSF Profiles limits automated requests, so the agent does not search it live.
