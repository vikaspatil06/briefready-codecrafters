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

try:
    from packs import PROJECT_GAP_SETTLED, PROJECT_TYPES, QUESTION_I18N
except ImportError:  # run as a package from the repo root
    from backend.packs import PROJECT_GAP_SETTLED, PROJECT_TYPES, QUESTION_I18N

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
    r"((?:₹|rs\.?|inr|rupees?|रुपये|रु\.?)\s*[\d,]+(?:\.\d+)?\s*(?:k|hazaar|हजार|lakhs?|लाख|crore|करोड|cr)?"
    r"(?:\s*[-–]\s*(?:₹|rs\.?)?\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|crore|cr)?)?"
    r"|\b[\d,]+(?:\.\d+)?\s*[-–]\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|crore)\b"
    r"|\b[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|crore)\b"
    r"(?!\s*(?:users|customers|students|followers|views|downloads|members)))", re.I)
# Relative deadlines settle the deadline gap ("in 2 weeks", "by next Friday",
# "2 hafte mein", "दोन आठवड्यात") — but vague words (soon/ASAP) never do.
RELATIVE_DATE_PATTERN = re.compile(
    r"(\b(?:in|within|next)\s+\d+\s*(?:days?|weeks?|months?)\b"
    r"|\b(?:by|before|on)\s+(?:next\s+|this\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    r"|\b(?:tomorrow|next week|next month|this weekend|end of (?:the )?(?:week|month))\b"
    r"|\b\d+\s*(?:hafte|hafta|din|mahine|mahina)\s+(?:mein|me)\b"
    r"|\b(?:agle|agla|agli)\s+(?:hafte|mahine|hafta)\b"
    r"|(?:आठवड्यात|महिन्यात|दिवसांत|दिवसात|हफ्तों में|दिनों में|अगले हफ्ते|पुढच्या आठवड्यात))", re.I)
NUMBER_PATTERN = re.compile(r"\b\d+(\.\d+)?\s*(%|users?|customers?|students?|items?|products?|pages?|days?|weeks?|months?|batches|classes)?\b", re.I)
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s,)]+", re.I)
PHONE_PATTERN = re.compile(r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b")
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
    ("definition_of_done", ["done", "complete", "final", "ready", "finished",
     "success", "acceptance", "tested", "sign-off", "sign off", "approved", "पूर्ण", "तयार"],
     "How will we know the work is complete and acceptable?", 1),
    ("content", ["content", "text", "photos", "images", "menu", "details", "data", "logo", "brochure", "catalogue", "catalog", "माहिती", "फोटो", "कंटेंट"],
     "Who will provide the content (text, photos, prices) and keep it updated?", 2),
    ("users", ["users", "customers", "students", "parents", "staff", "people",
               "members", "patients", "clients", "guests", "visitors", "employees", "admin", "owner",
               "ग्राहक", "विद्यार्थी", "पालक", "लोक"],
     "Who exactly will use this, and how many users are expected?", 2),
    ("payment", ["payment", "pay online", "upi", "cash", "card", "razorpay", "stripe", "paytm", "phonepe", "gpay", "bank transfer", "advance payment", "पेमेंट", "ऑनलाइन पेमेंट", "यूपीआय"],
     "How will payments be handled, if any?", 2),
    ("delivery", ["delivery", "pickup", "deliver", "shipping", "courier", "डिलिव्हरी", "डिलीवरी"],
     "Is it delivery, pickup, or both?", 2),
    ("login", ["login", "sign in", "sign up", "signup", "account", "register", "otp", "password", "लॉगिन", "खाते"],
     "Do users need accounts/login, or should it work without sign-in?", 3),
    ("language", ["english", "hindi", "marathi", "tamil", "telugu", "bengali", "gujarati", "punjabi", "kannada", "malayalam", "urdu", "language", "हिंदी", "मराठी", "भाषा", "इंग्रजी"],
     "Which language(s) should the product use?", 3),
]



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
                "mala", "pahije", "kara", "kasa", "kuthe", "ahe", "aahe",
                "pahije", "karaycha", "karayche", "hava", "havi"]
    if any(_keyword_in(low, w) for w in hinglish):
        return "hinglish"
    return "en"


def split_clauses(text: str) -> list:
    """Split into sentences, then into clauses on commas/and/but so a vague
    tail does not poison a clear requirement in the same sentence."""
    cleaned = "\n".join(
        re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s+", "", line) for line in text.splitlines())
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+|;\s*", cleaned) if s.strip()]
    clauses = []
    for s in sentences:
        parts = [p.strip() for p in re.split(r",\s+|\s+and\s+|\s+but\s+|\s+और\s+|\s+आणि\s+", s) if p.strip()]
        clauses.extend(parts if len(parts) > 1 else [s])
    return clauses


def _keyword_in(low: str, keyword: str) -> bool:
    """Keyword present as a word/phrase, not as a substring of another word.
    ASCII keywords need word boundaries ("rs" must not match "answers",
    "app" must not match "happy"); Devanagari keywords match as substrings
    because Hindi/Marathi words inflect without clear boundaries."""
    kw = keyword.lower()
    if kw.isascii() and any(c.isalnum() for c in kw):
        return re.search(r"\b" + re.escape(kw) + r"\b", low) is not None
    return kw in low


def extract_entities(text: str) -> dict:
    low = text.lower()
    def dedupe(items):
        seen, out = set(), []
        for it in items:
            k = it.strip().lower()
            if k and k not in seen:
                seen.add(k); out.append(it.strip())
        return out
    return {
        "dates": dedupe([m.group(0) for m in DATE_PATTERN.finditer(text)]
                         + [m.group(0) for m in RELATIVE_DATE_PATTERN.finditer(text)]),
        "money": dedupe([m.group(0) for m in MONEY_PATTERN.finditer(text)]),
        "numbers": [m.group(0).strip() for m in NUMBER_PATTERN.finditer(text)][:12],
        "platforms": sorted({p for p in PLATFORMS if _keyword_in(low, p)}),
        "emails": dedupe([m.group(0) for m in EMAIL_PATTERN.finditer(text)]),
        "phones": dedupe([m.group(0) for m in PHONE_PATTERN.finditer(text)]),
        "urls": dedupe([m.group(0) for m in URL_PATTERN.finditer(text)]),
    }


def detect_project_type(text: str) -> str:
    low = text.lower()
    best, best_score = "general", 0
    for name, (keywords, _) in PROJECT_TYPES.items():
        score = sum(1 for k in keywords if _keyword_in(low, k))
        if score > best_score:
            best, best_score = name, score
    return best


def _vague_hits(clause: str) -> list:
    low = clause.lower()
    hits = [t for t in VAGUE_TERMS if re.search(rf"\b{re.escape(t)}\b", low)]
    hits += [t for t in VAGUE_TERMS_HINDI_MARATHI if t in clause]
    hits += [t for t in VAGUE_TERMS_HINGLISH if re.search(rf"\b{re.escape(t)}\b", low)]
    unique = list(dict.fromkeys(hits))
    return [t for t in unique
            if not any(t != o and re.search(rf"\b{re.escape(t)}\b", o) for o in unique)]


GREETING = re.compile(
    r"^(hi|hello|hey|namaste|namaskar|good (morning|afternoon|evening)|"
    r"dear (sir|madam|team)|thanks|thank you|regards|धन्यवाद|नमस्कार)[\s!.,]*$", re.I)


def rule_based_extract(text: str) -> dict:
    confirmed, unclear = [], []
    for clause in split_clauses(text):
        if GREETING.match(clause.strip()):
            continue
        hits = _vague_hits(clause)
        concrete = bool(DATE_PATTERN.search(clause) or RELATIVE_DATE_PATTERN.search(clause)
                        or MONEY_PATTERN.search(clause)
                        or re.search(r"\d", clause))
        if hits:
            unclear.append({"text": clause, "evidence": clause, "vague_terms": hits,
                            "confidence": 0.35 if not concrete else 0.55})
        else:
            confirmed.append({"text": clause, "evidence": clause,
                              "confidence": 0.95 if concrete else 0.8})
    return {"confirmed": confirmed, "unclear": unclear}




URGENCY_TERMS = ["asap", "urgent", "urgently", "immediately", "jaldi",
                 "turant", "जल्दी", "तुरंत", "लवकर", "festival rush",
                 "before the festival", "hurry"]


def request_stats(text: str, extracted: dict, missing: list) -> dict:
    """Additive, deterministic facts about the request itself (no invention)."""
    vague = sorted({t for u in extracted.get("unclear", [])
                    for t in u.get("vague_terms", [])})
    return {
        "words": len(text.split()),
        "chars": len(text),
        "clauses": len(split_clauses(text)),
        "vague_terms": vague,
        "vague_term_count": len(vague),
    }


def risk_flags(text: str, missing: list, stats: dict) -> list:
    """Additive flags a freelancer should notice before quoting."""
    low = text.lower()
    missing_keys = {m["key"] for m in missing}
    flags = []
    if any(_keyword_in(low, t) for t in URGENCY_TERMS):
        flags.append("urgent_without_date" if "deadline" in missing_keys
                     else "urgent")
    if "budget" in missing_keys:
        flags.append("no_budget")
    if "deadline" in missing_keys and "urgent_without_date" not in flags:
        flags.append("no_deadline")
    if stats["vague_term_count"] >= 3:
        flags.append("many_vague_terms")
    if stats["words"] < 15:
        flags.append("very_short_request")
    return flags


def quote_readiness(missing: list, confirmed: list, readiness: int) -> dict:
    """Additive: can a freelancer safely quote yet, and what blocks it?
    Blocking = priority-1 gaps (budget/deadline/platform/definition of done)."""
    blockers = [m["key"] for m in missing if m["priority"] == 1]
    can = not blockers and readiness >= 50 and len(confirmed) >= 3
    return {
        "can_quote": can,
        "blockers": blockers,
        "scope_items": len(confirmed),
        "open_questions": len(missing),
        "note": ("Safe to quote from this brief." if can else
                 "Not safe to quote yet — settle the blocking decisions first."
                 if blockers else
                 "Almost there — a few more confirmed details before quoting."),
    }


def effort_estimate(confirmed: list, unclear: list, missing: list,
                    readiness: int) -> dict:
    """Additive planning worksheet — a transparent effort RANGE derived only
    from counts already in the brief. Never a price, never a promise: the
    contingency grows with every unclear/missing decision, and confidence
    stays low while blocking gaps are open."""
    scope = len(confirmed)
    lines = [
        {"item": "Discovery, setup and design", "low_days": 0.5, "high_days": 1.0},
        {"item": f"Build {scope} confirmed requirement(s)",
         "low_days": round(scope * 0.5, 1), "high_days": round(scope * 1.5, 1)},
        {"item": "Testing, fixes and handover", "low_days": 0.5, "high_days": 1.0},
    ]
    contingency = min(50, len(unclear) * 8 + len(missing) * 3)
    low = sum(l["low_days"] for l in lines)
    high = sum(l["high_days"] for l in lines)
    blockers = [m["key"] for m in missing if m["priority"] == 1]
    return {
        "lines": lines,
        "low_days": round(low * (1 + contingency / 100), 1),
        "high_days": round(high * (1 + contingency / 100), 1),
        "contingency_percent": contingency,
        "confidence": ("low" if blockers or readiness < 40 else
                       "medium" if readiness < 75 else "high"),
        "note": ("Planning range only — not a quote. Settle the blocking "
                 "decisions and re-run the follow-up round to tighten it."
                 if blockers else
                 "Planning range only — not a price; confirm scope before quoting."),
    }


def gap_check(text: str, project_type: str) -> list:
    low = text.lower()
    missing = []
    for key, keywords, question, priority in GAP_CHECKLIST:
        if key == "deadline":
            if not (DATE_PATTERN.search(text) or RELATIVE_DATE_PATTERN.search(text)):
                missing.append({"key": key, "question": question, "priority": priority})
        elif key == "budget":
            if not (any(_keyword_in(low, k) for k in keywords) or MONEY_PATTERN.search(text)):
                missing.append({"key": key, "question": question, "priority": priority})
        elif not any(_keyword_in(low, k) for k in keywords):
            missing.append({"key": key, "question": question, "priority": priority})
    if project_type in PROJECT_TYPES:
        for key, question in PROJECT_TYPES[project_type][1]:
            settled = PROJECT_GAP_SETTLED.get(key, [])
            if not any(_keyword_in(low, k) for k in settled):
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


# Hindi / Marathi project-type labels for the localised summary line.
PROJECT_TYPE_I18N = {
    "hi": {"ecommerce": "ई-कॉमर्स", "fitness": "फ़िटनेस", "salon": "सैलून",
           "travel": "यात्रा", "manufacturing": "विनिर्माण", "logistics": "लॉजिस्टिक्स",
           "agriculture": "कृषि", "ngo": "NGO", "construction": "निर्माण/इंटीरियर",
           "booking": "बुकिंग", "education": "शिक्षा", "portfolio": "पोर्टफ़ोलियो",
           "restaurant": "रेस्टोरेंट", "real_estate": "रियल एस्टेट",
           "healthcare": "स्वास्थ्य", "events": "इवेंट", "legal": "क़ानूनी",
           "website": "वेबसाइट", "mobile_app": "मोबाइल ऐप",
           "photography": "फ़ोटोग्राफ़ी", "automotive": "वाहन सेवा",
           "pet_care": "पालतू देखभाल", "tuition": "ट्यूशन",
           "cleaning": "सफ़ाई सेवा", "tailoring": "सिलाई/बुटीक",
           "home_services": "घरगुती सेवा", "printing": "छपाई",
           "jewellery": "आभूषण", "furniture": "फ़र्नीचर",
           "grocery": "किराना/ग्रोसरी", "pharmacy": "फ़ार्मेसी/मेडिकल स्टोर",
           "optical": "ऑप्टिकल/चश्मा", "florist": "फूलों की दुकान",
           "mobile_repair": "मोबाइल मरम्मत", "laundry": "लॉन्ड्री/ड्राई क्लीनिंग",
           "coaching_institute": "कोचिंग संस्थान", "bakery_cafe": "बेकरी/कैफ़े",
           "catering": "केटरिंग सेवा", "daycare_preschool": "डे-केयर/प्रीस्कूल",
           "hotel_homestay": "होटल/होमस्टे", "driving_school": "ड्राइविंग स्कूल",
           "rental_service": "किराये की सेवा", "packers_movers": "पैकर्स एंड मूवर्स"},
    "mr": {"ecommerce": "ई-कॉमर्स", "fitness": "फिटनेस", "salon": "सलून",
           "travel": "प्रवास", "manufacturing": "उत्पादन", "logistics": "लॉजिस्टिक्स",
           "agriculture": "शेती", "ngo": "NGO", "construction": "बांधकाम/इंटीरियर",
           "booking": "बुकिंग", "education": "शिक्षण", "portfolio": "पोर्टफोलिओ",
           "restaurant": "रेस्टॉरंट", "real_estate": "रिअल इस्टेट",
           "healthcare": "आरोग्य", "events": "इव्हेंट", "legal": "कायदेशीर",
           "website": "वेबसाइट", "mobile_app": "मोबाइल अॅप",
           "photography": "फोटोग्राफी", "automotive": "वाहन सेवा",
           "pet_care": "पाळीव काळजी", "tuition": "शिकवणी",
           "cleaning": "स्वच्छता सेवा", "tailoring": "शिवणकाम/बुटीक",
           "home_services": "घरगुती सेवा", "printing": "छपाई",
           "jewellery": "दागिने", "furniture": "फर्निचर",
           "grocery": "किराणा/ग्रोसरी", "pharmacy": "फार्मसी/मेडिकल स्टोर",
           "optical": "ऑप्टिकल/चष्मा", "florist": "फुलांचे दुकान",
           "mobile_repair": "मोबाईल दुरुस्ती", "laundry": "लॉन्ड्री/ड्राय क्लीनिंग",
           "coaching_institute": "कोचिंग संस्था", "bakery_cafe": "बेकरी/कॅफे",
           "catering": "केटरिंग सेवा", "daycare_preschool": "डे-केअर/प्रीस्कूल",
           "hotel_homestay": "हॉटेल/होमस्टे", "driving_school": "ड्रायव्हिंग स्कूल",
           "rental_service": "भाड्याची सेवा", "packers_movers": "पॅकर्स अँड मूव्हर्स"},
}


def make_summary_i18n(project_type: str, confirmed: list) -> dict:
    """Additive: summary_i18n mirrors make_summary in Hindi/Marathi."""
    out = {}
    for lang in ("hi", "mr"):
        label = PROJECT_TYPE_I18N[lang].get(
            project_type, project_type.replace("_", " ").title())
        if confirmed:
            first = confirmed[0]["text"]
            first = first[:110] + ("…" if len(first) > 110 else "")
            out[lang] = f"{label} प्रोजेक्ट — {first}" if lang == "hi" \
                else f"{label} प्रकल्प — {first}"
        else:
            out[lang] = (f"{label} प्रोजेक्ट — विवरण अभी तय होना बाकी है।"
                         if lang == "hi" else
                         f"{label} प्रकल्प — तपशील अजून निश्चित व्हायचा आहे.")
    return out


def make_next_steps_i18n(missing: list, unclear: list) -> dict:
    """Additive: next_steps_i18n mirrors make_next_steps in Hindi/Marathi,
    reusing the translated gap questions so wording stays consistent."""
    out = {}
    for lang in ("hi", "mr"):
        steps = []
        for m in missing[:3]:
            q = QUESTION_I18N[lang].get(m["key"], m["question"])
            steps.append(("जवाब दें: " if lang == "hi" else "उत्तर द्या: ") + q)
        if unclear:
            steps.append(
                f"ग्राहक से {len(unclear)} अस्पष्ट बिंदु स्पष्ट करें।"
                if lang == "hi" else
                f"ग्राहकाकडून {len(unclear)} अस्पष्ट मुद्दे स्पष्ट करा.")
        if not steps:
            steps.append(
                "ब्रीफ़ तैयार है — काम शुरू करें और ग्राहक के साथ साझा करें।"
                if lang == "hi" else
                "ब्रीफ तयार आहे — काम सुरू करा आणि ग्राहकासोबत शेअर करा.")
        out[lang] = steps
    return out


def llm_extract(text: str) -> dict | None:
    key = os.environ.get("LLM_API_KEY")
    if not key:
        return None
    lang = detect_language(text)
    prompt = (
        "You analyse client project requests for freelancers. Read the request and split it into requirements.\n"
        "The request may be in English, Hindi, Marathi, or mixed Hinglish. "
        "Understand it in its own language; write the 'text' of each requirement, the 'summary' and every 'next_steps' item "
        "in the SAME language as the request (Hindi request = Hindi summary and next steps; Marathi request = Marathi), "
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
    detected = detect_language(text)
    llm_lang = (llm_result or {}).get("language")
    # A Hindi/Marathi (Devanagari) request must report hi/mr even if the
    # model mislabels it, so the UI can present the whole brief in that
    # language. Hinglish stays hinglish (UI keeps the interface language).
    if detected in ("hi", "mr"):
        language = detected
    elif llm_lang in ("hi", "mr") and detected != "hinglish":
        language = llm_lang
    else:
        language = detected
    missing = gap_check(text, project_type)
    questions = [m["question"] for m in missing]
    questions_i18n = {
        lang: [QUESTION_I18N[lang].get(m["key"], m["question"]) for m in missing]
        for lang in ("hi", "mr")
    }
    for u in extracted.get("unclear", []):
        terms = ", ".join(u.get("vague_terms", [])) or "this wording"
        questions.append(f'What exactly do you mean by "{terms}" in: "{u["evidence"]}"?')
        for lang in ("hi", "mr"):
            questions_i18n[lang].append(
                QUESTION_I18N[lang]["_unclear"].format(
                    terms=terms, evidence=u["evidence"]))
    checklist = [
        {"item": c["text"], "done": False} for c in extracted.get("confirmed", [])
    ]
    total = len(extracted.get("confirmed", [])) + len(extracted.get("unclear", [])) + len(missing)
    readiness = round(len(extracted.get("confirmed", [])) / total * 100) if total else 0
    all_gap_keys = [g[0] for g in GAP_CHECKLIST] + \
        [k for k, _ in PROJECT_TYPES.get(project_type, ([], []))[1]]
    missing_keys = {m["key"] for m in missing}
    breakdown = {
        "confirmed_count": len(extracted.get("confirmed", [])),
        "unclear_count": len(extracted.get("unclear", [])),
        "missing_count": len(missing),
        "blocking_missing": [m["key"] for m in missing if m["priority"] == 1],
        "settled": [k for k in all_gap_keys if k not in missing_keys],
        "formula": "readiness = confirmed / (confirmed + unclear + missing)",
    }
    stats = request_stats(text, extracted, missing)
    summary = (llm_result or {}).get("summary") or make_summary(text, project_type, extracted.get("confirmed", []))
    next_steps = (llm_result or {}).get("next_steps") or make_next_steps(missing, extracted.get("unclear", []))
    summary_i18n = make_summary_i18n(project_type, extracted.get("confirmed", []))
    next_steps_i18n = make_next_steps_i18n(missing, extracted.get("unclear", []))
    # AI summary/next-steps are written in the request language (see prompt),
    # so for a Hindi/Marathi brief they are the localised versions.
    if language in ("hi", "mr") and llm_result:
        if llm_result.get("summary"):
            summary_i18n[language] = llm_result["summary"]
        if llm_result.get("next_steps"):
            next_steps_i18n[language] = llm_result["next_steps"]
    for m in missing:  # additive: per-item localised question text
        m["question_i18n"] = {lang: QUESTION_I18N[lang].get(m["key"], m["question"])
                              for lang in ("hi", "mr")}
    return {
        "original_request": text,
        "engine": engine_used,
        "engine_version": ENGINE_VERSION,
        "project_type": project_type,
        "language": language,
        "summary": summary,
        "summary_i18n": summary_i18n,
        "next_steps": next_steps,
        "next_steps_i18n": next_steps_i18n,
        "entities": extract_entities(text),
        "readiness_score": readiness,
        "readiness_breakdown": breakdown,
        "request_stats": stats,
        "risk_flags": risk_flags(text, missing, stats),
        "quote_readiness": quote_readiness(
            missing, extracted.get("confirmed", []), readiness),
        "effort_estimate": effort_estimate(
            extracted.get("confirmed", []), extracted.get("unclear", []),
            missing, readiness),
        "confirmed": extracted.get("confirmed", []),
        "unclear": extracted.get("unclear", []),
        "missing": missing,
        "deliverables_checklist": checklist,
        "client_questions": questions,
        "client_questions_i18n": questions_i18n,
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
    if before.get("language") in ("hi", "mr"):
        # The merged text mixes in English Q/A scaffolding; the brief still
        # belongs to the original Hindi/Marathi request.
        after["language"] = before["language"]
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
