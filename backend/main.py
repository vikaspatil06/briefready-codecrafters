"""BriefReady backend — FastAPI service.

POST /analyse {"request": "<pasted client request>"}
Returns structured JSON: confirmed / unclear / missing items with evidence
quotes, deliverables checklist, prioritised client questions.

Extraction: LLM with structured JSON output when LLM_API_KEY is set;
otherwise a deterministic rule-based fallback so the demo never breaks.
Gap detection: fixed rule-based checklist (independent of the LLM).
No data is stored; the service is stateless.
"""
import json
import os
import re
import urllib.request

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="BriefReady API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

VAGUE_TERMS = [
    "modern", "simple", "easy", "fast", "asap", "as soon as possible",
    "soon", "nice", "good", "best", "like", "similar to", "something",
    "quick", "cheap", "user-friendly", "user friendly", "attractive",
    "professional", "basic", "advanced", "etc", "and so on",
    "premium", "pending", "sleek", "stunning", "seamless", "intuitive",
    "trendy", "eye-catching", "robust", "world-class", "cutting-edge",
    "state-of-the-art", "top-notch", "engaging", "compelling", "powerful",
    "flexible", "scalable", "latest", "beautiful", "smooth", "rich",
]

# A deadline only counts as settled when a concrete date is given
# ("before the festival rush" is exactly the vagueness BriefReady must flag).
DATE_PATTERN = re.compile(
    r"(\b\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
    r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b"
    r"|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\b20\d{2}\b)", re.I)

# Fixed gap checklist: (key, keywords that indicate it is settled, question)
# "deadline" is special-cased in gap_check() via DATE_PATTERN.
GAP_CHECKLIST = [
    ("deadline", [],
     "What is the exact deadline or launch date?"),
    ("budget", ["budget", "rs", "₹", "inr", "cost", "quote"],
     "What is the budget for this project?"),
    ("content", ["content", "text", "photos", "images", "menu", "details", "data"],
     "Who will provide the content (text, photos, prices) and keep it updated?"),
    ("users", ["users", "customers", "students", "parents", "staff", "people",
               "members", "patients", "clients", "guests", "visitors", "employees"],
     "Who exactly will use this, and how many users are expected?"),
    ("platform", ["website", "app", "android", "ios", "whatsapp", "sms", "web"],
     "Which platform should this run on (website, app, WhatsApp, SMS)?"),
    ("payment", ["payment", "pay online", "upi", "cash", "card"],
     "How will payments be handled, if any?"),
    ("delivery", ["delivery", "pickup", "deliver", "shipping"],
     "Is it delivery, pickup, or both?"),
    ("login", ["login", "sign in", "account", "register"],
     "Do users need accounts/login, or should it work without sign-in?"),
    ("definition_of_done", ["done", "complete", "final", "ready", "finished"],
     "How will we know the work is complete and acceptable?"),
    ("language", ["english", "hindi", "marathi", "language"],
     "Which language(s) should the product use?"),
]


class AnalyseIn(BaseModel):
    request: str


def rule_based_extract(text: str) -> dict:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    confirmed, unclear = [], []
    for s in sentences:
        hits = [t for t in VAGUE_TERMS if re.search(rf"\b{re.escape(t)}\b", s.lower())]
        if hits:
            unclear.append({"text": s, "evidence": s, "vague_terms": hits})
        else:
            confirmed.append({"text": s, "evidence": s})
    return {"confirmed": confirmed, "unclear": unclear}


def gap_check(text: str) -> list:
    low = text.lower()
    missing = []
    for key, keywords, question in GAP_CHECKLIST:
        if key == "deadline":
            if not DATE_PATTERN.search(text):
                missing.append({"key": key, "question": question})
        elif not any(k in low for k in keywords):
            missing.append({"key": key, "question": question})
    return missing


def llm_extract(text: str) -> dict | None:
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return None
    prompt = (
        "Analyse this client project request. Return ONLY JSON with keys "
        '"confirmed" and "unclear". Each item: {"text": "...", "evidence": "<exact quote from request>"}. '
        "Confirmed = stated clearly. Unclear = mentioned but vague (also include \"vague_terms\": [...]). "
        "Never invent requirements not in the text.\n\nREQUEST:\n" + text
    )
    body = json.dumps({
        "model": os.environ.get("LLM_MODEL", "gemini-2.0-flash"),
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(
        os.environ.get("LLM_API_URL", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
        return json.loads(data["choices"][0]["message"]["content"])
    except Exception:
        return None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyse")
def analyse(payload: AnalyseIn):
    text = payload.request.strip()
    extracted = llm_extract(text) or rule_based_extract(text)
    missing = gap_check(text)
    questions = [m["question"] for m in missing]
    for u in extracted.get("unclear", []):
        terms = ", ".join(u.get("vague_terms", [])) or "this wording"
        questions.append(f'What exactly do you mean by "{terms}" in: "{u["evidence"]}"?')
    checklist = [
        {"item": c["text"], "done": False} for c in extracted.get("confirmed", [])
    ]
    return {
        "original_request": text,
        "confirmed": extracted.get("confirmed", []),
        "unclear": extracted.get("unclear", []),
        "missing": missing,
        "deliverables_checklist": checklist,
        "client_questions": questions,
    }


# Serve the one-page frontend from the same service, so the deployed demo is
# a single link with no CORS or separate hosting. Mounted last so the API
# routes above always win.
from fastapi.staticfiles import StaticFiles

_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(_FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
