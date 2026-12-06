"""BriefReady backend — FastAPI service (v2 engine).

POST /analyse {"request": "<pasted client request>"}
Returns structured JSON: confirmed / unclear / missing items with evidence
quotes + confidence, extracted entities (dates, money, numbers, platforms),
detected project type, deliverables checklist, prioritised client questions.

Extraction: LLM with structured JSON output when LLM_API_KEY is set;
otherwise a deterministic rule-based engine (clause-level splitting,
entity extraction, vague-term detection with confidence scoring).
Gap detection: fixed rule-based checklist + project-type-specific gaps.
No data is stored; the service is stateless.
"""
import json
import os
import re
import urllib.request

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="BriefReady API", version="2.0")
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
    "minimal", "clean", "elegant", "awesome", "great", "perfect",
    "hurry", "urgent", "immediately", "quickly", "in time", "on time",
    "before the festival", "festival rush", "some", "few", "many",
    "proper", "properly", "well", "fully", "completely", "everything",
    "anything", "stuff", "things", "etcetera", "whatever",
]

DATE_PATTERN = re.compile(
    r"(\b\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
    r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b"
    r"|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\b20\d{2}\b)", re.I)
MONEY_PATTERN = re.compile(r"(₹|rs\.?|inr|rupees?)\s*[\d,]+(\.\d+)?\s*(k|lakh|lakhs|crore|cr)?", re.I)
NUMBER_PATTERN = re.compile(r"\b\d+(\.\d+)?\s*(%|users?|customers?|students?|items?|products?|pages?|days?|weeks?|months?|batches|classes)?\b", re.I)
PLATFORMS = ["website", "web app", "android", "ios", "iphone", "whatsapp",
             "sms", "telegram", "instagram", "facebook", "desktop", "mobile app"]

# (key, settled-keywords, question, priority 1=blocking 2=important 3=normal)
GAP_CHECKLIST = [
    ("deadline", [], "What is the exact deadline or launch date?", 1),
    ("budget", ["budget", "rs", "₹", "inr", "cost", "quote"],
     "What is the budget for this project?", 1),
    ("platform", ["website", "app", "android", "ios", "whatsapp", "sms", "web"],
     "Which platform should this run on (website, app, WhatsApp, SMS)?", 1),
    ("definition_of_done", ["done", "complete", "final", "ready", "finished"],
     "How will we know the work is complete and acceptable?", 1),
    ("content", ["content", "text", "photos", "images", "menu", "details", "data"],
     "Who will provide the content (text, photos, prices) and keep it updated?", 2),
    ("users", ["users", "customers", "students", "parents", "staff", "people",
               "members", "patients", "clients", "guests", "visitors", "employees"],
     "Who exactly will use this, and how many users are expected?", 2),
    ("payment", ["payment", "pay online", "upi", "cash", "card"],
     "How will payments be handled, if any?", 2),
    ("delivery", ["delivery", "pickup", "deliver", "shipping"],
     "Is it delivery, pickup, or both?", 2),
    ("login", ["login", "sign in", "account", "register"],
     "Do users need accounts/login, or should it work without sign-in?", 3),
    ("language", ["english", "hindi", "marathi", "language"],
     "Which language(s) should the product use?", 3),
]

PROJECT_TYPES = {
    "ecommerce": (["shop", "store", "order", "buy", "sell", "cart", "product", "bakery", "cake"],
                  [("catalogue", "Who maintains the product catalogue, prices and stock?"),
                   ("returns", "What is the return/refund policy for orders?")]),
    "booking": (["book", "appointment", "salon", "clinic", "schedule", "slot"],
                [("cancellation", "What are the cancellation/reschedule rules?"),
                 ("reminders", "Should customers get reminders before their slot?")]),
    "education": (["class", "student", "school", "coaching", "course", "fees", "batch"],
                  [("records", "Where are student/fee records maintained today?"),
                   ("privacy", "How will student/parent contact details be protected?")]),
    "portfolio": (["portfolio", "photographer", "designer", "artist", "freelancer"],
                  [("gallery", "How many works/photos should be shown, and in what order?"),
                   ("contact", "How should clients contact you (form, WhatsApp, email)?")]),
    "website": (["website", "web", "site", "page"],
                [("pages", "Which exact pages are needed (Home, About, Contact…)?"),
                 ("domain", "Do you already have a domain and hosting?")]),
    "mobile_app": (["app", "android", "ios", "iphone"],
                   [("stores", "Should the app be published on Play Store / App Store?"),
                    ("offline", "Must the app work without internet?")]),
}


class AnalyseIn(BaseModel):
    request: str


def split_clauses(text: str) -> list:
    """Split into sentences, then into clauses on commas/and/but so a vague
    tail does not poison a clear requirement in the same sentence."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    clauses = []
    for s in sentences:
        parts = [p.strip() for p in re.split(r",\s+|\s+and\s+|\s+but\s+", s) if p.strip()]
        clauses.extend(parts if len(parts) > 1 else [s])
    return clauses


def extract_entities(text: str) -> dict:
    low = text.lower()
    return {
        "dates": [m.group(0) for m in DATE_PATTERN.finditer(text)],
        "money": [m.group(0) for m in MONEY_PATTERN.finditer(text)],
        "numbers": [m.group(0).strip() for m in NUMBER_PATTERN.finditer(text)][:12],
        "platforms": sorted({p for p in PLATFORMS if p in low}),
    }


def detect_project_type(text: str) -> str:
    low = text.lower()
    best, best_score = "general", 0
    for name, (keywords, _) in PROJECT_TYPES.items():
        score = sum(1 for k in keywords if k in low)
        if score > best_score:
            best, best_score = name, score
    return best


def rule_based_extract(text: str) -> dict:
    confirmed, unclear = [], []
    for clause in split_clauses(text):
        hits = [t for t in VAGUE_TERMS if re.search(rf"\b{re.escape(t)}\b", clause.lower())]
        # Confidence: concrete entities raise it; vague terms lower it.
        concrete = bool(DATE_PATTERN.search(clause) or MONEY_PATTERN.search(clause)
                        or re.search(r"\d", clause))
        if hits:
            unclear.append({"text": clause, "evidence": clause, "vague_terms": hits,
                            "confidence": 0.35 if not concrete else 0.55})
        else:
            confirmed.append({"text": clause, "evidence": clause,
                              "confidence": 0.95 if concrete else 0.8})
    return {"confirmed": confirmed, "unclear": unclear}


def gap_check(text: str, project_type: str) -> list:
    low = text.lower()
    missing = []
    for key, keywords, question, priority in GAP_CHECKLIST:
        if key == "deadline":
            if not DATE_PATTERN.search(text):
                missing.append({"key": key, "question": question, "priority": priority})
        elif not any(k in low for k in keywords):
            missing.append({"key": key, "question": question, "priority": priority})
    if project_type in PROJECT_TYPES:
        for key, question in PROJECT_TYPES[project_type][1]:
            missing.append({"key": key, "question": question, "priority": 2})
    missing.sort(key=lambda m: m["priority"])
    return missing


def llm_extract(text: str) -> dict | None:
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return None
    prompt = (
        "You analyse client project requests for freelancers. Read the request and split it into requirements.\n"
        "Return ONLY JSON: {\"confirmed\": [...], \"unclear\": [...]}\n"
        "Each item: {\"text\": \"<the requirement, rewritten clearly in your own words>\", "
        "\"evidence\": \"<exact quote from the request>\", \"confidence\": 0.0-1.0}\n"
        "Confirmed = the client stated it clearly enough to act on. "
        "Unclear = mentioned but vague/ambiguous (also add \"vague_terms\": [the vague words]).\n"
        "Rewrite 'text' as a clean requirement (e.g. 'WhatsApp ordering for cakes'), keep 'evidence' verbatim. "
        "Never invent requirements that are not in the request. Ignore greetings and filler.\n\nREQUEST:\n" + text
    )
    import httpx
    last_err = None
    # Groq keys start with gsk_ — use Groq's OpenAI-compatible endpoint
    if key.startswith("gsk_"):
        models = [os.environ.get("LLM_MODEL", "openai/gpt-oss-120b"),
                  "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
        for model in dict.fromkeys(models):
            try:
                with httpx.Client(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
                    resp = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json={"model": model,
                              "messages": [{"role": "user", "content": prompt}],
                              "temperature": 0.2, "max_tokens": 1024},
                    )
                if resp.status_code != 200:
                    last_err = f"HTTP {resp.status_code} ({model}): " + resp.text[:250]
                    if resp.status_code not in (404, 400):
                        break
                    continue
                raw = resp.json()["choices"][0]["message"]["content"].strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and ("confirmed" in parsed or "unclear" in parsed):
                    return parsed
                last_err = "unexpected response shape"
            except Exception as e:
                last_err = f"{type(e).__name__}: {e}"[:300]
                break
        llm_extract.last_error = last_err
        return None
    # Gemini path
    models = [os.environ.get("LLM_MODEL", "gemini-flash-latest"),
              "gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.5-flash"]
    for model in dict.fromkeys(models):
        try:
            with httpx.Client(timeout=httpx.Timeout(90.0, connect=15.0)) as client:
                resp = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.2,
                            "maxOutputTokens": 1024,
                        },
                    },
                )
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code} ({model}): " + resp.text[:250]
                if resp.status_code not in (404, 400):
                    break
                continue
            data = resp.json()
            raw = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and ("confirmed" in parsed or "unclear" in parsed):
                return parsed
            last_err = "unexpected response shape: " + str(data)[:300]
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"[:300]
            break
    llm_extract.last_error = last_err
    return None


@app.get("/health")
def health():
    return {"status": "ok", "engine": "v2"}


@app.get("/llmtest3")
def llmtest3():
    """Diagnostic: Interactions API tiny test."""
    import httpx, time
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return {"error": "no key set"}
    t0 = time.time()
    try:
        with httpx.Client(timeout=httpx.Timeout(40.0, connect=10.0)) as client:
            resp = client.post(
                "https://generativelanguage.googleapis.com/v1beta/interactions",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"model": "gemini-flash-latest", "input": "Reply with exactly: OK"},
            )
        return {"status": resp.status_code, "after_s": round(time.time() - t0, 2),
                "body": resp.text[:600]}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:300], "after_s": round(time.time() - t0, 2)}


@app.get("/llmtest2")
def llmtest2():
    """Diagnostic: tiny streaming generation test."""
    import httpx, time
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return {"error": "no key set"}
    t0 = time.time()
    try:
        with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
            with client.stream(
                "POST",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:streamGenerateContent?alt=sse",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"contents": [{"parts": [{"text": "Reply with exactly: OK"}]}],
                      "generationConfig": {"maxOutputTokens": 16}},
            ) as resp:
                first = None
                chunks = []
                for line in resp.iter_lines():
                    if first is None:
                        first = round(time.time() - t0, 2)
                    chunks.append(line[:200])
                    if len(chunks) >= 5:
                        break
                return {"status": resp.status_code, "first_byte_s": first,
                        "total_s": round(time.time() - t0, 2), "chunks": chunks}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:300], "after_s": round(time.time() - t0, 2)}


@app.get("/llmtest")
def llmtest():
    """Diagnostic: list models this key can access (names only, no secrets)."""
    import httpx
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return {"error": "no key set"}
    if key.startswith("gsk_"):
        try:
            with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                resp = client.get("https://api.groq.com/openai/v1/models",
                                  headers={"Authorization": f"Bearer {key}"})
            if resp.status_code != 200:
                return {"status": resp.status_code, "body": resp.text[:400]}
            ids = [m.get("id", "") for m in resp.json().get("data", [])]
            return {"count": len(ids), "models": ids}
        except Exception as e:
            return {"error": f"{type(e).__name__}: {e}"[:300]}
    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            resp = client.get(
                "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
                headers={"x-goog-api-key": key},
            )
        if resp.status_code != 200:
            return {"status": resp.status_code, "body": resp.text[:400]}
        names = [m.get("name", "") for m in resp.json().get("models", [])]
        gen = [n for n in names if "generateContent" in str(resp.json().get("models", []))]
        return {"count": len(names), "models": names[:60]}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:300]}


@app.post("/analyse")
def analyse(payload: AnalyseIn):
    text = payload.request.strip()
    llm_result = llm_extract(text)
    extracted = llm_result or rule_based_extract(text)
    engine_used = "ai" if llm_result else "rules"
    project_type = detect_project_type(text)
    missing = gap_check(text, project_type)
    questions = [m["question"] for m in missing]
    for u in extracted.get("unclear", []):
        terms = ", ".join(u.get("vague_terms", [])) or "this wording"
        questions.append(f'What exactly do you mean by "{terms}" in: "{u["evidence"]}"?')
    checklist = [
        {"item": c["text"], "done": False} for c in extracted.get("confirmed", [])
    ]
    total = len(extracted.get("confirmed", [])) + len(extracted.get("unclear", [])) + len(missing)
    readiness = round(len(extracted.get("confirmed", [])) / total * 100) if total else 0
    return {
        "original_request": text,
        "engine": engine_used,
        "engine_debug": getattr(llm_extract, "last_error", None) if engine_used == "rules" else None,
        "project_type": project_type,
        "entities": extract_entities(text),
        "readiness_score": readiness,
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
