# BriefReady — CodeCrafters India 2026, Round 2 (Team Skillzify)

Paste a vague client project request → get an editable draft brief with every
point labelled **Confirmed / Unclear / Missing**, evidence quotes, a
deliverables checklist and prioritised client questions. No accounts, no
integrations, nothing stored.

## Run locally
One service serves both the API and the page:
`cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000`
Then open http://localhost:8000 (React via CDN for the hackathon build).

Deploy (single web service): build `pip install -r backend/requirements.txt`,
start `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`.
Optional env: `LLM_API_KEY` (+ `LLM_MODEL`, `LLM_API_URL`) enables AI extraction;
without it, the rule-based engine runs and the demo still works fully.

## Team
- Vikas Patil — Team Leader, backend, AI logic, deployment
- Srushti Kalyanshetti — Frontend, UI/UX
- Purva Zope — Research, testing, documentation, presentation

AI assistance used in development and disclosed per organiser rules. All test
requests are synthetic.
