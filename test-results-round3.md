# BriefReady — Test Results

**242 passed, 0 failed** (final run, 14 Dec 2026).

Tests run against the local rule-engine path (no `LLM_API_KEY` needed).
The AI path is verified separately on the live site, where the key is set.
All test data is synthetic — invented by the team, no real client data.

## How to run

```bash
cd backend && uvicorn main:app --port 8000   # start the server
python test-round3.py                        # from the project root
```

Exit code 0 means every check passed.

## What is covered

| Area | What is checked |
|---|---|
| Health | `/health` responds, engine v3 |
| Analyse (13 requests) | English, Hindi, Marathi and Hinglish requests return all brief fields, detect the right language, flag vague terms, generate ≥3 client questions, and never invent "confirmed" requirements |
| Multilingual | Hindi/Marathi/Hinglish budgets and deadlines are understood; the whole result follows the request language (Hindi request → Hindi brief, Marathi → Marathi) |
| Follow-up round | Client answers resolve gaps (budget, deadline, …), move to Confirmed with the answer as evidence, and readiness rises |
| Reliability | Empty, over-long (9,000 chars), malformed JSON, missing/null fields, gibberish and script-tag input never crash the API; exactly 8,000 chars works; repeat calls are consistent |
| 43 project types | Each type (bakery, kirana, pharmacy, coaching, hotel, salon, jewellery, …) asks its own domain questions when unanswered — and never re-asks what the request already answered |
| Extraction quality | Budget ranges ("40–50k", "2 lakh"), relative deadlines ("in 2 weeks", "2 hafte mein"), contact entities, and word-boundary matching ("app" inside "happy" settles nothing) |
| Brief quality | Readiness breakdown, quote-readiness check, risk flags, effort estimate, request stats |
| Homepage | Dashboard features, cost estimation card with controls, Questions & follow-up, EN/HI/MR strings, PWA manifest and offline service worker are served |

## Notes

- Regression cases found during development stay in the suite (for example:
  irrelevant follow-up answers must resolve no gaps).
- Final-day additions (14 Dec): mobile-ready layout, styled arrow cursor,
  readable modal, combined Questions & follow-up, automatic controllable
  cost estimation card, full Hindi/Marathi result language — deployed and
  verified live on Render.
