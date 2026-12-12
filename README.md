# BriefReady — CodeCrafters India 2026, Round 3 (Team Skillzify)

Paste a vague client project request → get an editable draft brief with every
point labelled **Confirmed / Unclear / Missing**, evidence quotes, a
deliverables checklist and prioritised client questions.

**Round 3 improvements** (the three promised at Round 2):
1. **Multilingual understanding** — requests in English, Hindi, Marathi or
   mixed Hinglish are understood in their own language (AI prompt + rule
   fallback with Hindi/Marathi vague terms and keywords). The brief shows a
   detected-language badge.
2. **Shareable brief export** — one click copies a share link that opens the
   exact brief (the brief is encoded in the URL hash — nothing is stored on
   the server, no account needed), plus a clean Print / PDF layout.
3. **Follow-up round** — paste the client's answers to the generated
   questions and the brief updates itself: answered gaps move from Missing
   to Confirmed with the answer as evidence, and the readiness score rises
   (shown as before → after).

No accounts, no login, no database — by design. Nothing you paste is stored
on the server; brief history lives only in your browser (localStorage).

## Run locally
One service serves both the API and the page. Requires Python 3.10+.

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Then open http://localhost:8000 (React via CDN for the hackathon build).

## API
- `GET /health` → `{"status":"ok","engine":"v3","ai":true|false,"max_request_chars":8000}`
- `POST /analyse` `{"request": "..."}` → brief JSON (confirmed / unclear /
  missing, entities, project type, language, summary, next steps, readiness).
- `POST /followup` `{"original_request": "...", "answers": "..."}` → updated
  brief JSON with `readiness_before`, `readiness_after`, `resolved_gaps`.

Requests are limited to 8,000 characters; empty or over-long requests return
HTTP 400 with a clear message.

## Deploy (single web service)
Build: `pip install -r backend/requirements.txt`
Start: `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`

Optional env: `LLM_API_KEY` enables AI extraction (Groq when the key starts
with `gsk_`, Gemini otherwise; primary Groq model `openai/gpt-oss-120b` with
fallbacks). Without it, the multilingual rule-based engine runs and the demo
still works fully. Live demo: https://briefready-yv5k.onrender.com
(Free hosting — first load after idle can take ~50 seconds.)

## Architecture
- `backend/main.py` — FastAPI service. Engine v3: LLM extraction (structured
  JSON) with automatic rule-engine fallback; fixed gap checklist +
  project-type gaps; language detection; `/followup` merge logic.
- `frontend/index.html` — single-page dashboard (React via CDN): sidebar
  with New brief / My briefs / Samples, stats strip, readiness ring, history
  in localStorage, voice input, drag-and-drop .txt upload, dark mode,
  follow-up panel, share link, print/PDF.

## Testing
Synthetic test set (all requests invented by the team; no real client data):
10 original Round 2 requests + Hindi + Marathi + Hinglish requests +
a follow-up scenario. Results: `test-results-round3.md` in the repo root
of the project folder. Pass criteria: no invented requirements in Confirmed;
every vague term flagged; at least 3 sensible client questions; follow-up
raises readiness and resolves the answered gaps.

## Team
- Vikas Patil — Team Leader, backend, AI logic, deployment
- Srushti Kalyanshetti — Frontend, UI/UX
- Purva Zope — Research, testing, documentation, presentation

AI assistance used in development and disclosed per organiser rules. All test
requests are synthetic.

## Roadmap
- Saved briefs synced across devices (opt-in account, still free to use
  without one)
- Client-facing answer form: send the questions as a link, answers flow
  back into the brief automatically
- More languages (Tamil, Telugu, Bengali) and domain packs (legal, real estate)
- Export to Google Docs / Notion
