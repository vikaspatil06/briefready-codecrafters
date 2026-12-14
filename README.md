# BriefReady

**Paste a vague client request. Get a clear brief.**

BriefReady turns messy project requests from clients into a structured brief:
what is **Confirmed**, what is **Unclear**, and what is **Missing** — with the
exact questions to ask the client next. Nothing is invented; gaps stay marked
"To be confirmed" until the client answers.

- **Live website:** https://briefready-yv5k.onrender.com
- **Code:** https://github.com/vikaspatil06/briefready-codecrafters
- Built for **CodeCrafters India 2026** (Round 3 finalist, Top 50 of 1,000+ teams)

## Team Skillzify

| Member | College | Role |
|---|---|---|
| Vikas Patil (Leader) | SIT Pune | Backend, AI logic, deployment |
| Srushti Kalyanshetti | SCOE Pune | Frontend, UI/UX |
| Purva Zope | Vishwakarma University | Research, testing, documentation |

Leader email: patil.vikas6306@gmail.com

## The problem

Freelancers and small teams receive requests like *"I need a website for my
bakery, something modern, budget flexible, need it soon."* Starting work from
that causes rework, wrong quotes and unhappy clients. BriefReady finds the
missing decisions before work begins.

## What it does

1. Paste the client's request — English, Hindi, Marathi or Hinglish, by
   typing, voice input, or dropping a `.txt` file. Or pick a sample.
2. Get a brief: confirmed requirements (with the client's own words as
   evidence), unclear wording, missing decisions, vague terms flagged, and a
   readiness score.
3. Ask the client the generated questions — copy them, or send them on
   WhatsApp/email.
4. Paste the client's answers back: the brief updates itself and the
   readiness score rises.
5. Export or share: share link, PDF, proposal, Markdown, JSON, image card.

## The three Round 2 improvements — delivered

1. **Multilingual understanding** — Hindi, Marathi and Hinglish requests are
   understood in their own language; summary, next steps and client questions
   are also generated in Hindi and Marathi, and the whole result follows the
   request language automatically — Hindi request, Hindi brief; Marathi
   request, Marathi brief (toggle still overrides manually).
   *(Verified live: a Hindi request is detected and analysed in Hindi.)*
2. **Shareable brief export** — one click copies a link that opens the exact
   brief, no account needed, plus clean PDF/print and other exports.
3. **Follow-up round** — client answers are merged into the brief: answered
   gaps move from Missing to Confirmed with the answer as evidence.
   *(Verified live: readiness rose 43% → 62% after one follow-up.)*

## Key features

- **43 project types** (bakery, kirana, pharmacy, coaching, hotel, salon,
  jewellery and more), each with its own domain questions — and it never
  re-asks something the request already answered
- AI analysis with an automatic rule-based fallback, so it always works
- Questions & follow-up in one section; follow-up stays hidden until needed
- Automatic, user-controllable cost estimation card (₹ range, confidence,
  day-rate / contingency / experience controls) plus effort and cost-range
  worksheets, quote-readiness check, watch-out flags
- Version history with readiness progression; My Briefs with search, pin,
  archive and bulk actions
- Exports: share link, questions-only link, PDF, proposal, PNG card,
  Markdown, JSON, calendar reminder
- Mobile-ready, dark mode, installable PWA with offline support, keyboard
  shortcuts, accessible (aria labels, focus states, reduced-motion support)

## How it works

- **Backend:** Python + FastAPI (`backend/main.py`, domain packs in
  `backend/packs.py`). AI extraction via Groq when a key is configured;
  a multilingual rule engine is the automatic fallback.
- **Frontend:** React single-page dashboard (`frontend/` — `index.html`,
  `styles.css`, `data.js`, precompiled `app.js` built from `app.jsx`).
- **Hosting:** one web service on Render serves both the API and the page.
- No database and no accounts: brief history lives only in your browser.

API: `GET /health`, `POST /analyse`, `POST /followup` (requests up to
8,000 characters).

## Run locally

Requires Python 3.10+.

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Open http://localhost:8000. Optional: set `LLM_API_KEY` to enable AI
extraction — without it, the rule engine runs and everything still works.
Frontend edits go in `frontend/app.jsx`; rebuild `app.js` from it.

## Testing

**242/242 automated checks passing**, all on synthetic requests invented by
the team (English, Hindi, Marathi, Hinglish, follow-up scenarios, edge
cases). Run them with `python test-round3.py`. Results are in
`test-results-round3.md`.

## Notes for judges

- **No login or demo account** — by design. Open the link and use it;
  nothing you paste is stored on the server.
- AI assistance was used in development and is disclosed here, per the
  organiser rules. All test data is synthetic; no real client data.
- **Limitations:** readiness is a guide, not a guarantee; cost ranges are
  indicative only, never a quote; very unusual project types fall back to
  general questions.
- **Roadmap:** client answer-form link that flows replies back automatically,
  optional cross-device sync, more languages, export to Google Docs/Notion.
