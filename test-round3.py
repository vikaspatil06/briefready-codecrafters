"""Round 3 local test suite — rule-engine path (no LLM_API_KEY locally).
Covers: 10 synthetic Round 2 requests, Hindi, Marathi, Hinglish, follow-up,
and reliability edge cases (empty, over-long, bad JSON, repeat calls).
Run: python test-round3.py  (server must be running on :8000)
"""
import json, urllib.request, urllib.error

BASE = "http://localhost:8000"
passed, failed = 0, 0

def post(path, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
    except Exception as e:
        return 0, {"error": str(e)}

def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")

TESTS = [
    ("Bakery WhatsApp ordering", "I have a small bakery. I want people to order cakes through WhatsApp and pay online. Please make something simple and fast before the festival rush.", ["simple", "fast", "festival rush"]),
    ("Coaching fee reminders", "We teach Classes 9 and 10 in two batches. We need something that reminds parents about pending fees by SMS automatically every month. It should be easy for office staff to use.", ["easy"]),
    ("Salon booking page", "Need a modern website for my salon with online booking ASAP. It should look premium like other salons.", ["modern", "asap", "premium"]),
    ("Tiffin service app", "Make an app for my tiffin service. Customers should order daily meals and track delivery. Keep it basic for now.", ["basic"]),
    ("Event photo gallery", "I want a website to show my wedding photography portfolio. Clients should be able to see photos and contact me. Make it attractive.", ["attractive"]),
    ("Gym membership tracker", "We run a small gym. Need software to track members and send renewal reminders. Should be user-friendly.", ["user-friendly"]),
    ("Clinic appointment system", "Build a simple appointment booking for my dental clinic. Patients book slots, we confirm. Need it soon.", ["simple", "soon"]),
    ("Clothing store Instagram orders", "I sell clothes on Instagram. Want a system to take orders and manage sizes. Something like what big brands use.", ["something"]),
    ("Tuition class attendance", "Need attendance tracking for my tuition batches with parent notifications. Keep it easy for teachers.", ["easy"]),
    ("Restaurant table booking", "Make a table booking website for my restaurant, modern look, customers book and we get notified fast.", ["modern", "fast"]),
    ("Hindi — Tiffin service", "मेरी टिफिन सर्विस है। ग्राहक रोज़ाना खाना ऑर्डर करें और डिलीवरी ट्रैक कर सकें। ऐप जल्दी बनाना है, बजट 30000 रुपये है।", ["जल्दी"]),
    ("Marathi — Coaching classes", "आमच्या कोचिंग क्लासेससाठी विद्यार्थ्यांची फी आणि हजेरी ट्रॅक करायची आहे. पालकांना SMS ने माहिती मिळावी. बजेट 25000 रुपये आहे.", []),
    ("Hinglish — Gym app", "Mujhe apne gym ke liye ek app chahiye. Members ko renewal reminders milne chahiye, aur payment bhi online hona chahiye. Jaldi chahiye.", ["jaldi"]),
]

print("== /health ==")
try:
    with urllib.request.urlopen(BASE + "/health", timeout=30) as r:
        s, h = r.status, json.loads(r.read())
except urllib.error.HTTPError as e:
    s, h = e.code, {}
check("health ok, engine v3", s == 200 and h.get("engine") == "v3", str(h))

print("== /analyse: 13 requests ==")
for name, req_text, vague in TESTS:
    s, d = post("/analyse", {"request": req_text})
    if s != 200:
        check(name, False, f"HTTP {s} {d}")
        continue
    flagged = [t for u in d.get("unclear", []) for t in u.get("vague_terms", [])]
    conf_texts = " ".join(c["text"] for c in d.get("confirmed", []))
    # No invented requirements: every confirmed item must share words with the request
    invented = [c["text"] for c in d.get("confirmed", [])
                if not any(w.lower() in req_text.lower() for w in c["text"].split() if len(w) > 3)]
    check(f"{name}: 200 + fields", all(k in d for k in
          ("confirmed", "unclear", "missing", "client_questions", "language", "summary", "next_steps", "readiness_score", "engine_version")))
    check(f"{name}: language={d.get('language')}", d.get("language") in ("en", "hi", "mr", "hinglish"))
    check(f"{name}: vague terms flagged {vague}", all(any(v in f for f in flagged) for v in vague), f"flagged={flagged}")
    check(f"{name}: >=3 questions", len(d.get("client_questions", [])) >= 3, f"got {len(d.get('client_questions', []))}")
    check(f"{name}: no invented confirmed", not invented, str(invented))

print("== multilingual specifics ==")
s, d = post("/analyse", {"request": TESTS[10][1]})
check("Hindi: budget settled (Rs 30000 found)", not any(m["key"] == "budget" for m in d["missing"]), str([m["key"] for m in d["missing"]]))
check("Hindi: language=hi", d.get("language") == "hi", d.get("language"))
s, d = post("/analyse", {"request": TESTS[11][1]})
check("Marathi: language=mr", d.get("language") == "mr", d.get("language"))
check("Marathi: budget settled (25000 रुपये)", not any(m["key"] == "budget" for m in d["missing"]))
s, d = post("/analyse", {"request": TESTS[12][1]})
check("Hinglish: language=hinglish", d.get("language") == "hinglish", d.get("language"))

print("== /followup ==")
orig = TESTS[0][1]
s, before = post("/analyse", {"request": orig})
answers = ("Budget is Rs 40,000. Deadline is 20 January 2027. We will provide the menu "
           "and all prices by 10 January. Delivery only, no pickup. Payment by UPI.")
s, after = post("/followup", {"original_request": orig, "answers": answers})
check("followup 200", s == 200, f"HTTP {s}")
if s == 200:
    check("readiness rises", after["readiness_after"] > after["readiness_before"],
          f"{after['readiness_before']} -> {after['readiness_after']}")
    check("budget+deadline resolved", "budget" in after["resolved_gaps"] and "deadline" in after["resolved_gaps"],
          str(after["resolved_gaps"]))
    check("resolved items now confirmed", any("40,000" in c["text"] or "Rs 40,000" in c["evidence"] for c in after["confirmed"]),
          str([c["text"] for c in after["confirmed"]][:5]))

print("== reliability edge cases ==")
s, d = post("/analyse", {"request": "   "})
check("empty request -> 400", s == 400, f"HTTP {s}")
s, d = post("/analyse", {"request": "x" * 9000})
check("over-long request -> 400", s == 400, f"HTTP {s}")
s, d = post("/analyse", {}, raw=b"{not json")
check("bad JSON -> 422/400 (no crash)", s in (400, 422), f"HTTP {s}")
s, d = post("/followup", {"original_request": orig, "answers": "   "})
check("empty follow-up answers -> 400", s == 400, f"HTTP {s}")
s1, d1 = post("/analyse", {"request": orig})
s2, d2 = post("/analyse", {"request": orig})
check("same request twice -> identical readiness", s1 == s2 == 200 and d1["readiness_score"] == d2["readiness_score"])
s, d = post("/analyse", {"request": "!!! ??? ..."})
check("gibberish input -> 200, no crash", s == 200, f"HTTP {s}")

print(f"\nRESULT: {passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
