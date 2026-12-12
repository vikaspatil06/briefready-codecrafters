"""BriefReady backend — FastAPI service (v3 engine, Round 3).

POST /analyse {"request": "<pasted client request>"}
Returns structured JSON: confirmed / unclear / missing items with evidence
quotes + confidence, extracted entities (dates, money, numbers, platforms),
detected project type, detected language, one-line summary, next steps,
deliverables checklist, prioritised client questions.

POST /followup {"original_request": "...", "answers": "..."}
Re-runs the analysis on the original request + the client's answers.
Missing gaps answered by the client move to Confirmed with the answer as
evidence; returns readiness before/after and the list of resolved gaps.

Extraction: LLM with structured JSON output when LLM_API_KEY is set
(Groq when the key starts with gsk_, Gemini otherwise); otherwise a
deterministic rule-based engine (clause-level splitting, entity extraction,
vague-term detection with confidence scoring) — now multilingual
(English / Hindi / Marathi / Hinglish).
Gap detection: fixed rule-based checklist + project-type-specific gaps.
No data is stored; the service is stateless. No accounts, no login.
"""
import json
import os
import re
import urllib.request

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="BriefReady API", version="3.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

ENGINE_VERSION = "v3"
MAX_REQUEST_CHARS = 8000
MAX_ANSWERS_CHARS = 8000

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

# Hindi / Marathi vague words (Devanagari) + common Hinglish spellings.
VAGUE_TERMS_HINDI_MARATHI = [
    "जल्दी", "जलद", "लवकर", "अच्छा", "छान", "बढ़िया", "बढिया", "सुंदर",
    "आसान", "सोपा", "सोपं", "आधुनिक", "मॉडर्न", "फास्ट", "जलद", "तुरंत",
    "थोडा", "थोड़ा", "कुछ", "सब कुछ", "सगळं", "सगळे", "बेस्ट", "टॉप",
    "प्रीमियम", "सस्ता", "स्वस्त", "महंगा", "जास्त", "कमी", "बड़ा", "मोठा",
    "छोटा", "लहान", "बेहतरीन", "शानदार", "सुविधाजनक", "आकर्षक",
    "जल्दी से", "जल्द से जल्द", "जितनी जल्दी हो सके",
]
VAGUE_TERMS_HINGLISH = [
    "jaldi", "achha", "accha", "badhiya", "badia", "sundar", "aasan",
    "aasan", "modern", "fast", "turant", "thoda", "kuch", "best",
    "premium", "sasta", "mehenga", "bada", "chota", "shandaar",
    "jaldi se", "jald se jald",
]

DEVANAGARI = re.compile(r"[\u0900-\u097F]")

DATE_PATTERN = re.compile(
    r"(\b\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
    r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b"
    r"|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\b20\d{2}\b"
    r"|\d{1,2}\s*(जानेवारी|फेब्रुवारी|मार्च|एप्रिल|मे|जून|जुलै|ऑगस्ट|सप्टेंबर|ऑक्टोबर|नोव्हेंबर|डिसेंबर|जनवरी|फरवरी|अप्रैल|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर)\b)",
    re.I)
MONEY_PATTERN = re.compile(
    r"(₹|rs\.?|inr|rupees?|रुपये|रु\.?)\s*[\d,]+(\.\d+)?\s*(k|hazaar|हजार|lakh|लाख|lakhs|crore|करोड|cr)?", re.I)
NUMBER_PATTERN = re.compile(r"\b\d+(\.\d+)?\s*(%|users?|customers?|students?|items?|products?|pages?|days?|weeks?|months?|batches|classes)?\b", re.I)
PLATFORMS = ["website", "web app", "android", "ios", "iphone", "whatsapp",
             "sms", "telegram", "instagram", "facebook", "desktop", "mobile app",
             "वेबसाइट", "व्हॉट्सअ‍ॅप", "व्हाट्सएप"]

# (key, settled-keywords, question, priority 1=blocking 2=important 3=normal)
GAP_CHECKLIST = [
    ("deadline", [], "What is the exact deadline or launch date?", 1),
    ("budget", ["budget", "rs", "₹", "inr", "cost", "quote", "बजट", "रुपये", "रु", "किंमत", "खर्च", "पैसे"],
     "What is the budget for this project?", 1),
    ("platform", ["website", "app", "android", "ios", "whatsapp", "sms", "web", "वेबसाइट", "अ‍ॅप"],
     "Which platform should this run on (website, app, WhatsApp, SMS)?", 1),
    ("definition_of_done", ["done", "complete", "final", "ready", "finished", "पूर्ण", "तयार"],
     "How will we know the work is complete and acceptable?", 1),
    ("content", ["content", "text", "photos", "images", "menu", "details", "data", "माहिती", "फोटो", "कंटेंट"],
     "Who will provide the content (text, photos, prices) and keep it updated?", 2),
    ("users", ["users", "customers", "students", "parents", "staff", "people",
               "members", "patients", "clients", "guests", "visitors", "employees",
               "ग्राहक", "विद्यार्थी", "पालक", "लोक"],
     "Who exactly will use this, and how many users are expected?", 2),
    ("payment", ["payment", "pay online", "upi", "cash", "card", "पेमेंट", "ऑनलाइन पेमेंट", "यूपीआय"],
     "How will payments be handled, if any?", 2),
    ("delivery", ["delivery", "pickup", "deliver", "shipping", "डिलिव्हरी", "डिलीवरी"],
     "Is it delivery, pickup, or both?", 2),
    ("login", ["login", "sign in", "account", "register", "लॉगिन", "खाते"],
     "Do users need accounts/login, or should it work without sign-in?", 3),
    ("language", ["english", "hindi", "marathi", "language", "हिंदी", "मराठी", "भाषा", "इंग्रजी"],
     "Which language(s) should the product use?", 3),
]

PROJECT_TYPES = {
    "ecommerce": (["shop", "store", "order", "buy", "sell", "cart", "product", "bakery", "cake", "दुकान", "ऑर्डर", "खरेदी"],
                  [("catalogue", "Who maintains the product catalogue, prices and stock?"),
                   ("returns", "What is the return/refund policy for orders?")]),
    "booking": (["book", "appointment", "salon", "clinic", "schedule", "slot", "बुकिंग", "अपॉइंटमेंट", "सलून", "क्लिनिक"],
                [("cancellation", "What are the cancellation/reschedule rules?"),
                 ("reminders", "Should customers get reminders before their slot?")]),
    "education": (["class", "student", "school", "coaching", "course", "fees", "batch", "क्लास", "विद्यार्थी", "शाळा", "कोचिंग", "फी"],
                  [("records", "Where are student/fee records maintained today?"),
                   ("privacy", "How will student/parent contact details be protected?")]),
    "portfolio": (["portfolio", "photographer", "designer", "artist", "freelancer", "पोर्टफोलिओ", "फोटोग्राफर"],
                  [("gallery", "How many works/photos should be shown, and in what order?"),
                   ("contact", "How should clients contact you (form, WhatsApp, email)?")]),
    "website": (["website", "web", "site", "page", "वेबसाइट"],
                [("pages", "Which exact pages are needed (Home, About, Contact…)?"),
                 ("domain", "Do you already have a domain and hosting?")]),
    "mobile_app": (["app", "android", "ios", "iphone", "अ‍ॅप", "ऍप"],
                   [("stores", "Should the app be published on Play Store / App Store?"),
                    ("offline", "Must the app work without internet?")]),
}


class AnalyseIn(BaseModel):
    request: str


class FollowupIn(BaseModel):
    original_request: str
    answers: str


def validate_text(text: str, max_chars: int, field: str) -> str:
    text = (text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail=f"{field} must not be empty.")
    if len(text) > max_chars:
        raise HTTPException(
            status_code=400,
            detail=f"{field} is too long ({len(text)} chars, max {max_chars}). "
                   "Please paste a shorter version.",
        )
    return text


def detect_language(text: str) -> str:
    """en / hi / mr / hinglish / mixed — Devanagari share + keyword hints."""
    dev = len(DEVANAGARI.findall(text))
    words = text.split()
    if not words:
        return "en"
    if dev / max(len(text), 1) > 0.02:
        low = text.lower()
        mr_markers = ["आहे", "करा", "पाहिजे", "मला", "तुम्हाला", "असेल", "होईल", "साठी"]
        hi_markers = ["है", "करें", "चाहिए", "मुझे", "होगा", "के लिए", "करना"]
        mr = sum(1 for m in mr_markers if m in low)
        hi = sum(1 for m in hi_markers if m in low)
        return "mr" if mr > hi else "hi"
    low = text.lower()
    hinglish = ["mujhe", "chahiye", "karna", "hai", "kya", "kab", "kitna",
                "mala", "pahije", "kara", "kasa", "kuthe"]
    if any(w in low for w in hinglish):
        return "hinglish"
    return "en"


def split_clauses(text: str) -> list:
    """Split into sentences, then into clauses on commas/and/but so a vague
    tail does not poison a clear requirement in the same sentence."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", text) if s.strip()]
    clauses = []
    for s in sentences:
        parts = [p.strip() for p in re.split(r",\s+|\s+and\s+|\s+but\s+|\s+और\s+|\s+आणि\s+", s) if p.strip()]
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


def _vague_hits(clause: str) -> list:
    low = clause.lower()
    hits = [t for t in VAGUE_TERMS if re.search(rf"\b{re.escape(t)}\b", low)]
    hits += [t for t in VAGUE_TERMS_HINDI_MARATHI if t in clause]
    hits += [t for t in VAGUE_TERMS_HINGLISH if re.search(rf"\b{re.escape(t)}\b", low)]
    return hits


def rule_based_extract(text: str) -> dict:
    confirmed, unclear = [], []
    for clause in split_clauses(text):
        hits = _vague_hits(clause)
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


def make_summary(text: str, project_type: str, confirmed: list) -> str:
    if confirmed:
        first = confirmed[0]["text"]
        first = first[:110] + ("…" if len(first) > 110 else "")
        return f"{project_type.replace('_', ' ').title()} project — {first}"
    return f"{project_type.replace('_', ' ').title()} project — details still to be confirmed."


def make_next_steps(missing: list, unclear: list) -> list:
    steps = []
    for m in missing[:3]:
        steps.append("Answer: " + m["question"])
    if unclear:
        steps.append(f'Clarify {len(unclear)} vague point(s) with the client.')
    if not steps:
        steps.append("Brief is ready — start work and share it with the client.")
    return steps


def llm_extract(text: str) -> dict | None:
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return None
    lang = detect_language(text)
    prompt = (
        "You analyse client project requests for freelancers. Read the request and split it into requirements.\n"
        "The request may be in English, Hindi, Marathi, or mixed Hinglish. "
        "Understand it in its own language; write the 'text' of each requirement in the SAME language as the request, "
        "but keep 'evidence' as an exact quote from the request.\n"
        "Return ONLY JSON: {\"confirmed\": [...], \"unclear\": [...], \"language\": \"en|hi|mr|hinglish\", "
        "\"summary\": \"<one-line summary of the project>\", \"next_steps\": [\"<next step>\", ...]}\n"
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
            # One retry on transient failures (5xx / timeout / connection error).
            for attempt in (1, 2):
                try:
                    with httpx.Client(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
                        resp = client.post(
                            "https://api.groq.com/openai/v1/chat/completions",
                            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                            json={"model": model,
                                  "messages": [{"role": "user", "content": prompt}],
                                  "temperature": 0.2, "max_tokens": 4096,
                                  "reasoning_effort": "low"},
                        )
                    if resp.status_code != 200:
                        last_err = f"HTTP {resp.status_code} ({model}): " + resp.text[:250]
                        if resp.status_code not in (404, 400):
                            break
                        break
                    raw = resp.json()["choices"][0]["message"]["content"].strip()
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict) and ("confirmed" in parsed or "unclear" in parsed):
                        return parsed
                    last_err = "unexpected response shape"
                    break
                except Exception as e:
                    last_err = f"{type(e).__name__}: {e}"[:300]
                    if attempt == 1:
                        continue
                    break
            else:
                continue
            # move to next model only on 404/400; transient errors already retried
            if last_err and ("404" in last_err or "400" in last_err):
                continue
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
                            "maxOutputTokens": 2048,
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


def build_brief(text: str) -> dict:
    llm_result = llm_extract(text)
    extracted = llm_result or rule_based_extract(text)
    engine_used = "ai" if llm_result else "rules"
    project_type = detect_project_type(text)
    language = (llm_result or {}).get("language") or detect_language(text)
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
    summary = (llm_result or {}).get("summary") or make_summary(text, project_type, extracted.get("confirmed", []))
    next_steps = (llm_result or {}).get("next_steps") or make_next_steps(missing, extracted.get("unclear", []))
    return {
        "original_request": text,
        "engine": engine_used,
        "engine_version": ENGINE_VERSION,
        "project_type": project_type,
        "language": language,
        "summary": summary,
        "next_steps": next_steps,
        "entities": extract_entities(text),
        "readiness_score": readiness,
        "confirmed": extracted.get("confirmed", []),
        "unclear": extracted.get("unclear", []),
        "missing": missing,
        "deliverables_checklist": checklist,
        "client_questions": questions,
    }


@app.get("/health")
def health():
    return {"status": "ok", "engine": ENGINE_VERSION,
            "ai": bool(os.environ.get("LLM_API_KEY")),
            "max_request_chars": MAX_REQUEST_CHARS}


@app.post("/analyse")
def analyse(payload: AnalyseIn):
    text = validate_text(payload.request, MAX_REQUEST_CHARS, "request")
    return build_brief(text)


@app.post("/followup")
def followup(payload: FollowupIn):
    original = validate_text(payload.original_request, MAX_REQUEST_CHARS, "original_request")
    answers = validate_text(payload.answers, MAX_ANSWERS_CHARS, "answers")
    before = build_brief(original)
    # Merge: answers appended as the client's replies, re-analysed as one brief.
    merged_text = original + "\n\nClient's answers to the questions:\n" + answers
    after = build_brief(merged_text)
    before_keys = {m["key"] for m in before["missing"]}
    after_keys = {m["key"] for m in after["missing"]}
    resolved = sorted(before_keys - after_keys)
    after["original_request"] = original
    after["followup_answers"] = answers
    after["readiness_before"] = before["readiness_score"]
    after["readiness_after"] = after["readiness_score"]
    after["resolved_gaps"] = resolved
    after["missing_before"] = before["missing"]
    return after


# Serve the one-page frontend from the same service, so the deployed demo is
# a single link with no CORS or separate hosting. Mounted last so the API
# routes above always win.
from fastapi.staticfiles import StaticFiles

_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(_FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
