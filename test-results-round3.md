# BriefReady Round 3 — Local Test Results (12 Dec 2026, 01:45 IST)

Engine v3, rule-engine path (no LLM_API_KEY set locally — the AI path is
verified separately on the live Render service, where the Groq key is set).
Test script: `test-round3.py` (run with the local server on :8000).

## Result: 81 passed, 0 failed

| Suite | Checks | Result |
|---|---|---|
| /health (engine v3) | 1 | PASS |
| /analyse — 10 synthetic Round 2 requests | 50 | PASS (all: 200, all fields, vague terms flagged, ≥3 questions, no invented requirements) |
| /analyse — Hindi, Marathi, Hinglish | 15 | PASS (language detected hi/mr/hinglish; Hindi "जल्दी" flagged; Hindi + Marathi budgets settled from रुपये amounts) |
| Multilingual specifics | 5 | PASS |
| /followup (bakery + budget/deadline/menu/delivery/UPI answers) | 4 | PASS — readiness rises, budget + deadline resolved, answered items appear in Confirmed with the answer as evidence |
| Reliability edge cases | 6 | PASS — empty request → 400, over-long (9,000 chars) → 400, bad JSON → 422 (no crash), empty follow-up answers → 400, same request twice → identical readiness, gibberish input → 200 |

## Notes
- Frontend served locally (HTTP 200) with the new dashboard strings present
  ("My briefs", "New brief", "Follow-up round", "Copy share link").
- One failure found during the run was a bug in the test script itself
  (it POSTed to GET-only /health); fixed, full suite re-run green.
- AI path (Groq gpt-oss-120b) was verified live in Round 2 and is unchanged
  in v3 except for the multilingual prompt additions and one retry on
  transient failures; it must be re-verified on Render after deploy.
- Not yet done: live deploy + verification, final PDF, submission form.
