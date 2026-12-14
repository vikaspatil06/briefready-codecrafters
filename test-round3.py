"""BriefReady — automated test suite (242 checks).

What it covers
--------------
- /health and /analyse on 13 synthetic client requests (English, Hindi,
  Marathi, Hinglish): response fields, language detection, vague terms
  flagged, client questions generated, nothing invented as "confirmed".
- Multilingual behaviour: budgets/deadlines settled in Hindi, Marathi and
  Hinglish; the result follows the request language (full Hindi/Marathi
  briefs).
- /followup: client answers resolve gaps and readiness rises.
- Reliability: empty / over-long / malformed input, boundary sizes,
  repeat calls, gibberish — the API must not crash.
- All 43 project types: domain gaps are asked when unanswered and never
  re-asked when the request already answered them.
- Homepage markers: dashboard features, cost estimation card, PWA
  manifest, EN/HI/MR strings are served.

How to run
----------
Start the server first (rule-engine path; no LLM_API_KEY needed):

    cd backend && uvicorn main:app --port 8000

Then, from this folder:

    python test-round3.py

Exit code 0 means every check passed. All test data is synthetic.
"""
import json
import re
import urllib.error
import urllib.request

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

print("== extra synthetic + regression cases ==")
detailed = ("Build a website for my bakery. Budget is Rs 50,000. Deadline is 20 January 2027. "
            "It must work on mobile and desktop. We will provide all photos, menu and prices. "
            "Success means online orders working and tested before launch. Payment by UPI.")
s, d = post("/analyse", {"request": detailed})
keys = [m["key"] for m in d.get("missing", [])]
check("detailed request: budget/deadline/platform/content/payment settled",
      s == 200 and not any(k in keys for k in ("budget", "deadline", "platform", "content", "payment")), str(keys))
check("detailed request: definition_of_done settled by success/tested wording",
      "definition_of_done" not in keys, str(keys))
check("detailed request: readiness beats vague bakery request",
      d.get("readiness_score", 0) > before["readiness_score"],
      f'{d.get("readiness_score")} vs {before["readiness_score"]}')
s, d = post("/followup", {"original_request": orig,
                          "answers": "The weather is nice today and my cat is sleeping."})
check("irrelevant answers resolve no gaps (regression: 'rs' inside 'answers')",
      s == 200 and d.get("resolved_gaps") == [], str(d.get("resolved_gaps")))
s, d = post("/analyse", {"request": "I am happy with my first shop and want a page for it."})
check("'app' inside 'happy' / 'rs' inside 'first' settle nothing",
      s == 200 and any(m["key"] == "budget" for m in d["missing"]), str([m["key"] for m in d.get("missing", [])]))
s, d = post("/analyse", {"request": "<script>alert(1)</script> Need a website for my shop, budget Rs 20000."})
check("script-tag input -> 200, echoed as plain text, budget settled",
      s == 200 and "<script>" in d.get("original_request", "")
      and not any(m["key"] == "budget" for m in d["missing"]), f"HTTP {s}")
s, d = post("/analyse", {"request": "🎂🍰 Need a cake ordering page, budget 15000 rupees, deadline 5 February 2027."})
check("emoji input -> 200, budget+deadline settled",
      s == 200 and not any(m["key"] in ("budget", "deadline") for m in d["missing"]), f"HTTP {s}")
s, d = post("/analyse", {"request": "hi"})
check("tiny input -> 200 with questions, low readiness",
      s == 200 and len(d.get("client_questions", [])) >= 3 and d.get("readiness_score", 100) < 50, f"HTTP {s}")
s, d = post("/analyse", {"request": "x" * 8000})
check("exactly 8000 chars -> 200 (boundary)", s == 200, f"HTTP {s}")
s, d = post("/analyse", {})
check("missing request field -> 422 (no crash)", s == 422, f"HTTP {s}")
s, d = post("/analyse", {"request": None})
check("null request -> 422 (no crash)", s == 422, f"HTTP {s}")
s, d = post("/followup", {"original_request": "   ", "answers": "Budget Rs 40000"})
check("empty original in followup -> 400", s == 400, f"HTTP {s}")
# --- relative deadlines, budget ranges, wider keywords ---
print("== relative deadlines, budget ranges, wider keywords ==")
def missing_keys(d):
    return {m["key"] for m in d.get("missing", [])}

s, d = post("/analyse", {"request": "Need a website for my cafe in 2 weeks. Customers will see the menu."})
check("relative deadline 'in 2 weeks' settles deadline",
      s == 200 and "deadline" not in missing_keys(d) and any("2 weeks" in x for x in d["entities"]["dates"]), str(d.get("entities")))
s, d = post("/analyse", {"request": "Please finish the salon booking page by next Friday."})
check("'by next Friday' settles deadline", s == 200 and "deadline" not in missing_keys(d), str(missing_keys(d)))
s, d = post("/analyse", {"request": "Need a website for my cafe soon, ASAP please."})
check("vague 'soon/ASAP' does NOT settle deadline", s == 200 and "deadline" in missing_keys(d), str(missing_keys(d)))
s, d = post("/analyse", {"request": "Mujhe gym ke liye app chahiye, 2 hafte mein ready karna hai."})
check("Hinglish '2 hafte mein' settles deadline", s == 200 and "deadline" not in missing_keys(d), str(missing_keys(d)))
s, d = post("/analyse", {"request": "आमच्या दुकानासाठी वेबसाइट दोन आठवड्यात तयार पाहिजे."})
check("Marathi 'आठवड्यात' settles deadline", s == 200 and "deadline" not in missing_keys(d), str(missing_keys(d)))
s, d = post("/analyse", {"request": "Make an online store for my clothing shop. We can spend 40-50k on it."})
check("budget range '40-50k' settles budget + money entity",
      s == 200 and "budget" not in missing_keys(d) and any("40" in x and "50k" in x for x in d["entities"]["money"]), str(d.get("entities")))
s, d = post("/analyse", {"request": "Build a booking app for my clinic, around 2 lakh total."})
check("bare '2 lakh' settles budget", s == 200 and "budget" not in missing_keys(d), str(missing_keys(d)))
s, d = post("/analyse", {"request": "We expect 50k users on the website in the first month."})
check("'50k users' does NOT settle budget", s == 200 and "budget" in missing_keys(d), str(d.get("entities")))
s, d = post("/analyse", {"request": "Online store with Razorpay checkout and OTP login, in Tamil and English."})
check("razorpay/otp/tamil settle payment/login/language",
      s == 200 and not ({"payment", "login", "language"} & missing_keys(d)), str(missing_keys(d)))
s, d = post("/analyse", {"request": "Budget Rs 40000 for the website. Yes, budget Rs 40000 total."})
check("money entities de-duplicated", s == 200 and len(d["entities"]["money"]) == 1, str(d.get("entities")))
s, d = post("/followup", {"original_request": "Need a website for my bakery, simple and fast.",
                          "answers": "We can spend 40-50k and need it in 3 weeks."})
check("follow-up range+relative resolves budget+deadline",
      s == 200 and {"budget", "deadline"} <= set(d.get("resolved_gaps", [])), str(d.get("resolved_gaps")))

try:
    with urllib.request.urlopen(BASE + "/", timeout=30) as r:
        home = r.read().decode("utf-8", "replace")
    hs = r.status
    # Frontend is split into shell + styles.css + data.js + app.js;
    # feature-string checks run against the full served bundle.
    for asset in ("/styles.css", "/data.js", "/app.js"):
        with urllib.request.urlopen(BASE + asset, timeout=30) as r:
            home += r.read().decode("utf-8", "replace")
except Exception:
    hs, home = 0, ""
# --- project types, settled project gaps, contact entities, hygiene ---
print("== project types, settled project gaps, contact entities, hygiene ==")
s, d = post("/analyse", {"request": "Hello! We run a restaurant with 24 tables. QR menu for customers, menu updated daily by staff, table booking on WhatsApp. Budget Rs 35000, in 3 weeks. hello@example.com, 98765 43210."})
check("restaurant type + menu/table gaps settled + greeting not a requirement",
      s == 200 and d.get("project_type") == "restaurant"
      and not ({"menu_updates", "table_capacity"} & missing_keys(d))
      and not any(c["text"].strip().lower().strip("!.") == "hello" for c in d["confirmed"]),
      f'{d.get("project_type")} {missing_keys(d)}')
check("email + phone entities extracted",
      "hello@example.com" in d["entities"].get("emails", [])
      and any("98765" in p for p in d["entities"].get("phones", [])), str(d.get("entities")))
s, d = post("/analyse", {"request": "Property broker needs a website: buyers search flats by location and BHK filter, we will upload listings. Budget 60-70k."})
check("real_estate type + listing/filter gaps settled",
      s == 200 and d.get("project_type") == "real_estate"
      and not ({"listings_source", "location_filters"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "I am a dentist, patients book appointment slots online, patient records stay private and confidential. Budget Rs 45000 by 15 February 2027."})
check("healthcare type + privacy/slot gaps settled",
      s == 200 and d.get("project_type") in ("healthcare", "booking")
      and "patient_privacy" not in missing_keys(d), f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Need a website for my shop. We already have a domain and hosting. Pages: Home, About, Contact page. Budget Rs 20000."})
check("domain/hosting + pages gaps settled when already answered",
      s == 200 and not ({"domain", "pages"} & missing_keys(d)), str(missing_keys(d)))
s, d = post("/analyse", {"request": "Requirements:\n- Online ordering on WhatsApp\n- Payment by UPI\n- Budget Rs 30000; deadline 20 January 2027"})
check("bullet + semicolon clauses parsed as separate requirements",
      s == 200 and len(d["confirmed"]) >= 3
      and not any(c["text"].strip().startswith("-") for c in d["confirmed"]),
      str([c["text"] for c in d.get("confirmed", [])]))
s, d = post("/analyse", {"request": "Website jaldi se jaldi chahiye, bilkul jaldi."})
term_lists = [u.get("vague_terms", []) for u in d.get("unclear", [])]
check("vague terms de-duplicated per clause (jaldi se subsumes jaldi)",
      s == 200 and all(len(tl) == len(set(tl)) for tl in term_lists)
      and not any("jaldi se" in tl and "jaldi" in tl for tl in term_lists), str(term_lists))
s, d = post("/analyse", {"request": "Need a website for my chair shop with online orders."})
check("'hai' inside 'chair' is not Hinglish", s == 200 and d.get("language") == "en", d.get("language"))
s, d = post("/analyse", {"request": "See our current site www.example-shop.in and build a better website, budget Rs 25000."})
check("URL entity extracted", s == 200 and any("example-shop" in u for u in d["entities"].get("urls", [])), str(d.get("entities")))
try:
    with urllib.request.urlopen(BASE + "/manifest.webmanifest", timeout=30) as r:
        manifest = r.read().decode("utf-8", "replace"); ms = r.status
except Exception:
    ms, manifest = 0, ""
check("PWA manifest serves", ms == 200 and "BriefReady" in manifest, f"HTTP {ms}")

# --- events/legal packs, readiness breakdown, Q/A follow-up ---
print("== events/legal packs, readiness breakdown, Q/A follow-up ==")
s, d = post("/analyse", {"request": "We are wedding planners. Couples should see our decor packages and enquire for their date. Make it premium, jaldi chahiye."})
check("events type + guest/venue gaps asked when unanswered",
      s == 200 and d.get("project_type") == "events"
      and {"guest_count", "venue_details"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Wedding planning website for our banquet venue, 400 guests expected, venue booked for the season, budget Rs 80,000, launch in 2 weeks."})
check("events gaps settled when guests/venue already stated",
      s == 200 and d.get("project_type") == "events"
      and not ({"guest_count", "venue_details"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "I am a lawyer and need a modern website for my law firm, clients should reach us easily."})
check("legal type + confidentiality/consultation gaps asked",
      s == 200 and d.get("project_type") == "legal"
      and {"confidentiality", "consultation"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Advocate needs a website: clients book a consultation online, case documents stay confidential and secure. Budget Rs 50,000."})
check("legal gaps settled when consultation/confidentiality stated",
      s == 200 and d.get("project_type") == "legal"
      and not ({"confidentiality", "consultation"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "I have a small bakery. I want people to order cakes through WhatsApp and pay online, simple and fast."})
bd = d.get("readiness_breakdown", {})
check("readiness_breakdown counts match the brief",
      s == 200 and bd.get("confirmed_count") == len(d["confirmed"])
      and bd.get("unclear_count") == len(d["unclear"])
      and bd.get("missing_count") == len(d["missing"])
      and "budget" in bd.get("blocking_missing", []), str(bd))
check("readiness_breakdown settled never overlaps missing",
      s == 200 and not (set(bd.get("settled", [])) & missing_keys(d))
      and "platform" in bd.get("settled", []), str(bd))
s, d = post("/followup", {"original_request": "I have a small bakery. I want people to order cakes through WhatsApp and pay online, simple and fast.",
                          "answers": "Q: What is the budget for this project?\nA: Budget is Rs 40,000.\n\nQ: What is the exact deadline or launch date?\nA: Deadline is 20 January 2027."})
check("per-question Q/A answers resolve budget + deadline",
      s == 200 and {"budget", "deadline"} <= set(d.get("resolved_gaps", [])),
      f'HTTP {s} {d.get("resolved_gaps")}')
check("homepage serves: events/legal packs",
      hs == 200 and all(x in home for x in ("Answer each question", "Why this score?",
                                            "Rename", "already have a brief",
                                            "Wedding event planner", "Law firm website",
                                            "Clear answer boxes", "Open existing brief")),
      f"HTTP {hs}")

# --- fitness/salon packs, request_stats, risk_flags ---
print("== fitness/salon packs, request_stats, risk_flags ==")
s, d = post("/analyse", {"request": "We run a gym. Members should book classes online, make it modern and fast, jaldi chahiye."})
check("fitness type + plan/schedule gaps asked when unanswered",
      s == 200 and d.get("project_type") == "fitness"
      and {"membership_plans", "class_schedule"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Gym app for our fitness studio: monthly and annual plans shown, class timings and trainer names listed, budget Rs 55,000, launch in 4 weeks."})
check("fitness gaps settled when plans/timings stated",
      s == 200 and d.get("project_type") == "fitness"
      and not ({"membership_plans", "class_schedule"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Need a modern booking page for my salon ASAP. Customers book haircut appointments online, premium look."})
check("salon type wins over booking + service/stylist gaps asked",
      s == 200 and d.get("project_type") == "salon"
      and {"service_menu", "stylist_capacity"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Salon website: services and prices listed, we have 6 stylists and clients can pick one, budget Rs 30,000."})
check("salon gaps settled when services/stylists stated",
      s == 200 and d.get("project_type") == "salon"
      and not ({"service_menu", "stylist_capacity"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Make a simple modern website fast, ASAP, premium and attractive."})
rs, rf = d.get("request_stats", {}), d.get("risk_flags", [])
check("request_stats counts words/clauses/vague terms",
      s == 200 and rs.get("words") == 10 and rs.get("vague_term_count", 0) >= 3
      and "asap" in rs.get("vague_terms", []), str(rs))
check("risk_flags: urgent without date + no budget + many vague",
      s == 200 and "urgent_without_date" in rf and "no_budget" in rf
      and "many_vague_terms" in rf and "no_deadline" not in rf, str(rf))
s, d = post("/analyse", {"request": "We need a website for our bakery showing the menu and prices. Customers order on WhatsApp and pay by UPI. Budget is Rs 40,000 and deadline is 20 January 2027. We will provide all photos. Success means online orders work and are tested."})
check("risk_flags empty on a complete request",
      s == 200 and d.get("risk_flags") == [], str(d.get("risk_flags")))
s, d = post("/analyse", {"request": "Need a website."})
check("risk_flags: very short request flagged",
      s == 200 and "very_short_request" in d.get("risk_flags", []),
      str(d.get("risk_flags")))
check("homepage serves: fitness/salon packs",
      hs == 200 and all(x in home for x in ("How it works", "Try a sample now",
                                            "Sort briefs", "Filter briefs",
                                            "Watch out", "Request size",
                                            "Gym fitness studio", "Salon and spa",
                                            "Best readiness", "Languages analysed")),
      f"HTTP {hs}")

# --- travel/manufacturing packs, quote_readiness, image/title/split ---
print("== travel/manufacturing packs, quote_readiness, image/title/split ==")
s, d = post("/analyse", {"request": "We run a travel agency. Customers should see our tour packages and enquire for their dates, premium and attractive, jaldi chahiye."})
check("travel type + itinerary/booking gaps asked when unanswered",
      s == 200 and d.get("project_type") == "travel"
      and {"itinerary_scope", "travel_booking"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Travel website for our tours: destinations and itinerary listed, 5 nights packages, group size 20, enquiry form with advance and cancellation rules, budget Rs 80,000."})
check("travel gaps settled when itinerary/advance stated",
      s == 200 and d.get("project_type") == "travel"
      and not ({"itinerary_scope", "travel_booking"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We manufacture plastic packaging at our factory. Distributors should see our wholesale catalogue and place bulk orders, professional and fast."})
check("manufacturing type + capacity/quality gaps asked when unanswered",
      s == 200 and d.get("project_type") == "manufacturing"
      and {"production_capacity", "quality_dispatch"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Factory website: capacity 5000 units per day, lead time 7 days, quality checks on every batch, we dispatch to Maharashtra and Gujarat, budget Rs 60,000."})
check("manufacturing gaps settled when capacity/quality stated",
      s == 200 and d.get("project_type") == "manufacturing"
      and not ({"production_capacity", "quality_dispatch"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Make a simple modern website fast, ASAP, premium and attractive."})
q = d.get("quote_readiness", {})
check("quote_readiness: vague request cannot be quoted, blockers named",
      s == 200 and q.get("can_quote") is False
      and {"budget", "deadline"} <= set(q.get("blockers", [])), str(q))
s, d = post("/analyse", {"request": "We need a website for our bakery showing the menu and prices. Customers order on WhatsApp and pay by UPI. Budget is Rs 40,000 and deadline is 20 January 2027. We will provide all photos. Success means online orders work and are tested."})
q = d.get("quote_readiness", {})
check("quote_readiness: complete request is safe to quote",
      s == 200 and q.get("can_quote") is True and q.get("blockers") == [], str(q))
check("quote_readiness counts scope items and open questions",
      q.get("scope_items") == len(d.get("confirmed", []))
      and q.get("open_questions") == len(d.get("missing", [])), str(q))
s, d = post("/followup", {"original_request": "Need a website for my shop, make it modern and fast.",
                          "answers": "Budget is Rs 40,000. Deadline is 20 January 2027. Success means online orders are tested and approved. We will provide all photos and prices."})
q = d.get("quote_readiness", {})
check("quote_readiness improves after follow-up answers",
      s == 200 and q.get("blockers") == [] and d.get("readiness_after", 0) > d.get("readiness_before", 0),
      f'{q} {d.get("readiness_before")}->{d.get("readiness_after")}')
check("homepage serves: travel/manufacturing packs",
      hs == 200 and all(x in home for x in ("Quote check", "Safe to quote",
                                            "Image card", "Split pasted replies into answer boxes",
                                            "Travel agency tours", "Manufacturing unit",
                                            "requestIdleCallback", "कोट जाँच", "कोट तपासणी")),
      f"HTTP {hs}")

# --- logistics/agriculture packs, effort_estimate, proposal, SW ---
print("== logistics/agriculture packs, effort_estimate, proposal, SW ==")
s, d = post("/analyse", {"request": "We run a logistics company with trucks across Maharashtra. Customers should book transport and track their shipment, jaldi chahiye, premium look."})
check("logistics type + fleet/tracking gaps asked when unanswered",
      s == 200 and d.get("project_type") == "logistics"
      and {"fleet_coverage", "tracking_proof"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Logistics website: routes across Maharashtra and Gujarat, fleet of 12 trucks up to 16 tonnes, live tracking with proof of delivery, budget Rs 90,000."})
check("logistics gaps settled when routes/tracking stated",
      s == 200 and d.get("project_type") == "logistics"
      and not ({"fleet_coverage", "tracking_proof"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We collect vegetables from farmers near Nashik and sell to hotels. Farmers should see rates and get payment details on WhatsApp. Budget is limited, need it soon."})
check("agriculture type + produce/collection gaps asked when unanswered",
      s == 200 and d.get("project_type") == "agriculture"
      and {"produce_season", "collection_payment"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Farm produce app: onion and tomato in rabi season, 400 quintals expected, collection centre at Nashik with grading, farmers paid within 3 days, budget Rs 50,000."})
check("agriculture gaps settled when season/collection stated",
      s == 200 and d.get("project_type") == "agriculture"
      and not ({"produce_season", "collection_payment"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Make a simple modern website fast, ASAP, premium and attractive."})
e = d.get("effort_estimate", {})
check("effort_estimate: vague request = low confidence + contingency",
      s == 200 and e.get("confidence") == "low"
      and e.get("contingency_percent", 0) > 0
      and e.get("high_days", 0) >= e.get("low_days", 0) > 0
      and len(e.get("lines", [])) == 3, str(e))
s, d = post("/analyse", {"request": "We need a website for our bakery showing the menu and prices. Customers order on WhatsApp and pay by UPI. Budget is Rs 40,000 and deadline is 20 January 2027. We will provide all photos. Success means online orders work and are tested."})
e = d.get("effort_estimate", {})
check("effort_estimate: complete request = no/low contingency, tighter range",
      s == 200 and e.get("confidence") in ("medium", "high")
      and e.get("contingency_percent", 99) <= 15
      and "not a" in e.get("note", ""), str(e))
try:
    with urllib.request.urlopen(BASE + "/sw.js", timeout=30) as r:
        sw = r.read().decode("utf-8", "replace"); sws = r.status
except Exception:
    sws, sw = 0, ""
check("offline service worker serves, API never cached",
      sws == 200 and "briefready-shell" in sw and "/analyse" in sw, f"HTTP {sws}")
check("homepage serves: logistics/agriculture packs",
      hs == 200 and all(x in home for x in ("Effort worksheet", "Proposal",
                                            "Logistics fleet tracking",
                                            "Farm produce collection",
                                            "serviceWorker", "sw.js",
                                            "prefers-contrast", "forced-colors",
                                            "aria-current", "progressbar",
                                            "मेहनत अनुमान", "कामाचा अंदाज")),
      f"HTTP {hs}")

# --- version history, cost range, sample tags, shortcuts, print ---
print("== version history, cost range, sample tags, shortcuts, print ==")
check("homepage serves: version history",
      hs == 200 and all(x in home for x in ("Version history", "versions",
                                            "follow-up", "latest",
                                            "संस्करण इतिहास", "आवृत्ती इतिहास")),
      f"HTTP {hs}")
check("homepage serves: cost-range worksheet",
      hs == 200 and all(x in home for x in ("Cost range", "Your day rate",
                                            "Indicative only", "not a quote",
                                            "br_day_rate", "लागत अनुमान",
                                            "खर्चाचा अंदाज")),
      f"HTTP {hs}")
s, d = post("/analyse", {"request": "We need a website for our bakery showing the menu and prices. Customers order on WhatsApp and pay by UPI. Budget is Rs 40,000 and deadline is 20 January 2027. We will provide all photos. Success means online orders work and are tested."})
e = d.get("effort_estimate", {})
check("cost-range inputs: numeric effort days + contingency present",
      s == 200 and isinstance(e.get("low_days"), (int, float))
      and isinstance(e.get("high_days"), (int, float))
      and e.get("high_days", 0) >= e.get("low_days", 0) > 0
      and isinstance(e.get("contingency_percent"), (int, float)), str(e))
check("homepage serves: sample tags + tag filter",
      hs == 200 and all(x in home for x in ("SAMPLE_TAGS", "Filter samples by tag",
                                            "Vague", "Detailed", "Multilingual",
                                            "Has budget", "Has deadline",
                                            "Template")),
      f"HTTP {hs}")
check("homepage serves: proposal/share shortcuts",
      hs == 200 and all(x in home for x in ("Download proposal (needs a brief)",
                                            "Copy share link (needs a brief)",
                                            "Alt+P", "Alt+L")),
      f"HTTP {hs}")
check("homepage serves: print polish",
      hs == 200 and all(x in home for x in ("@page", "break-after:avoid",
                                            "orphans:3", "widows:3")),
      f"HTTP {hs}")

# --- NGO/construction packs, HI/MR questions, version diff, print ---
print("== NGO/construction packs, HI/MR questions, version diff, print ==")
s, d = post("/analyse", {"request": "We run an NGO for street children. Donors should donate online and volunteers should sign up for weekend teaching. Make it premium and attractive, jaldi chahiye."})
check("ngo type + volunteer gap asked, donation settled by donate-online",
      s == 200 and d.get("project_type") == "ngo"
      and "volunteer_roles" in missing_keys(d)
      and "donation_receipts" not in missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Charity website: online donation with 80G tax receipt for donors, volunteer shifts managed by a coordinator, budget Rs 60,000."})
check("ngo gaps settled when 80G receipt + shifts stated",
      s == 200 and d.get("project_type") == "ngo"
      and not ({"donation_receipts", "volunteer_roles"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We do home interior renovation. Clients should see our past work and enquire for a site visit. Need a modern website soon, budget is limited."})
check("construction type + material gap asked, site settled by site visit",
      s == 200 and d.get("project_type") == "construction"
      and "material_approval" in missing_keys(d)
      and "site_scope" not in missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Interior project: 1200 sq ft, 3 rooms, materials approved by the client, stage-wise payment schedule agreed, budget Rs 8 lakh."})
check("construction gaps settled when area + approval stated",
      s == 200 and d.get("project_type") == "construction"
      and not ({"site_scope", "material_approval"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Need a modern website for my shop ASAP, premium and attractive."})
qi = d.get("client_questions_i18n", {})
check("client questions available in Hindi + Marathi, parallel to English",
      s == 200 and len(qi.get("hi", [])) == len(d.get("client_questions", [])) > 0
      and len(qi.get("mr", [])) == len(d.get("client_questions", []))
      and any("बजट" in q for q in qi.get("hi", []))
      and any("बजेट" in q for q in qi.get("mr", [])),
      str(qi)[:300])
check("homepage serves: NGO/construction packs",
      hs == 200 and all(x in home for x in ("NGO donations and volunteers",
                                            "Interior renovation studio",
                                            "client_questions_i18n", "What changed",
                                            "Proposal PDF", "print-proposal",
                                            "आपका जवाब", "तुमचे उत्तर",
                                            "hi-IN", "mr-IN")),
      f"HTTP {hs}")

# --- HI/MR summary+next steps, sparkline, per-brief rate, .ics ---
print("== HI/MR summary+next steps, sparkline, per-brief rate, .ics ==")
s, d = post("/analyse", {"request": "Need a modern website ASAP, premium and attractive."})
si, ni = d.get("summary_i18n", {}), d.get("next_steps_i18n", {})
check("summary + next steps available in Hindi + Marathi",
      s == 200 and "वेबसाइट" in si.get("hi", "") and "वेबसाइट" in si.get("mr", "")
      and len(ni.get("hi", [])) == len(d.get("next_steps", [])) > 0
      and len(ni.get("mr", [])) == len(d.get("next_steps", []))
      and any("बजट" in x for x in ni.get("hi", []))
      and any("बजेट" in x for x in ni.get("mr", [])),
      f'{si} {ni}'[:300])
s, d = post("/analyse", {"request": "Website with Home, About and Contact pages for our studio. Visitors and clients will use it in English. Budget Rs 45,000, launch by 20 January 2027. We provide all text and photos. Clients pay by UPI. No delivery, pickup only from the studio. No login needed. Domain and hosting already purchased. Success means the site is tested and approved by us."})
check("complete request next step says brief is ready (EN + HI + MR)",
      s == 200 and any("ready" in x for x in d.get("next_steps", []))
      and any("तैयार है" in x for x in d.get("next_steps_i18n", {}).get("hi", []))
      and any("तयार आहे" in x for x in d.get("next_steps_i18n", {}).get("mr", [])),
      f'{d.get("next_steps")} {d.get("next_steps_i18n")}'[:300])
check("homepage serves: HI/MR summary+next steps",
      hs == 200 and all(x in home for x in ("summary_i18n", "next_steps_i18n",
                                            "Follow-up reminder", ".ics",
                                            "Rate for this brief only",
                                            "Use my usual rate",
                                            "Readiness trend", "Alt+R",
                                            "BEGIN:VCALENDAR", "rateOverride")),
      f"HTTP {hs}")

# --- photography/automotive, health badge, questions link, presets ---
print("== photography/automotive, health badge, questions link, presets ==")
s, d = post("/analyse", {"request": "We are a wedding photography studio. Couples should see our packages and enquire for their date. Make it premium and attractive, jaldi chahiye."})
check("photography type + album gap asked, packages settled",
      s == 200 and d.get("project_type") == "photography"
      and "album_delivery" in missing_keys(d)
      and "shoot_packages" not in missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Wedding photography with 3 packages priced from Rs 50,000, edited photos delivered in 2 weeks, album included, budget Rs 60,000."})
check("photography gaps settled when packages + album stated",
      s == 200 and d.get("project_type") == "photography"
      and not ({"shoot_packages", "album_delivery"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a car service garage. Customers should book a service slot and see prices before coming. Need something simple and fast, budget is limited."})
check("automotive type + services/capacity gaps asked",
      s == 200 and d.get("project_type") == "automotive"
      and {"vehicle_services", "service_capacity"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Car repair garage: services and prices listed, 4 bays, 6 mechanics, pickup and drop available, budget Rs 80,000."})
check("automotive gaps settled when services + bays stated",
      s == 200 and d.get("project_type") == "automotive"
      and not ({"vehicle_services", "service_capacity"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We are a wedding photography studio. Couples should enquire for their date. Make it premium, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
check("new pack questions available in Hindi + Marathi",
      s == 200 and any("पैकेज" in q for q in qi.get("hi", []))
      and any("पॅकेज" in q for q in qi.get("mr", []))
      and "फ़ोटोग्राफ़ी" in d.get("summary_i18n", {}).get("hi", ""),
      f'{qi} {d.get("summary_i18n")}'[:300])
check("homepage serves: photography/automotive",
      hs == 200 and all(x in home for x in ("Wedding photography studio",
                                            "Car service garage",
                                            "Copy questions-only link",
                                            "#q=", "qonly",
                                            "Try follow-up answers",
                                            "SAMPLE_FOLLOWUPS",
                                            "healthbadge", "Healthy",
                                            "At risk", "Alt+Q",
                                            "Questions for the client")),
      f"HTTP {hs}")

# --- pet-care/tuition packs, reminder date choice, questions card ---
print("== pet-care/tuition packs, reminder date choice, questions card ==")
s, d = post("/analyse", {"request": "We run a pet grooming and boarding studio. Owners should book grooming slots for their dogs and see prices first. Make it premium and attractive, jaldi chahiye."})
check("pet_care type + services/capacity gaps asked",
      s == 200 and d.get("project_type") == "pet_care"
      and {"pet_services", "pet_capacity"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Pet grooming studio: services and prices listed, 12 slots per day, vaccination records checked, home pickup available, budget Rs 40,000."})
check("pet_care gaps settled when services + slots stated",
      s == 200 and d.get("project_type") == "pet_care"
      and not ({"pet_services", "pet_capacity"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run maths tuition classes for Classes 8 to 10. Parents should see the fees and enquire for a seat. Make it premium, jaldi chahiye."})
check("tuition type + batch/progress gaps asked",
      s == 200 and d.get("project_type") == "tuition"
      and {"batch_capacity", "progress_reports"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Maths tuition for Classes 8 to 10: batch size 15 students, batch timings 4-6 PM, monthly progress report to parents, fees by UPI, budget Rs 35,000."})
check("tuition gaps settled when batch size + report stated",
      s == 200 and d.get("project_type") == "tuition"
      and not ({"batch_capacity", "progress_reports"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a pet grooming studio. Owners should book slots for their dogs. Make it premium, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
check("pet/tuition questions available in Hindi + Marathi",
      s == 200 and any("पालतू" in q for q in qi.get("hi", []))
      and any("पाळीव" in q for q in qi.get("mr", []))
      and "पालतू देखभाल" in d.get("summary_i18n", {}).get("hi", ""),
      f'{qi} {d.get("summary_i18n")}'[:300])
check("homepage serves: pet-care/tuition packs",
      hs == 200 and all(x in home for x in ("Pet grooming and boarding",
                                            "Maths tuition classes",
                                            "Questions card", "print-questions",
                                            "Remind me", "In 3 days",
                                            "In 1 week", "br_reminder_days",
                                            "Questions & follow-up")),
      f"HTTP {hs}")

# --- cleaning/tailoring packs, duplicate merge ---
print("== cleaning/tailoring packs, duplicate merge ==")
s, d = post("/analyse", {"request": "We run a home cleaning service. Customers should book deep cleaning for their flats and see prices first. Make it premium and attractive, jaldi chahiye."})
check("cleaning type + scope/area gaps asked",
      s == 200 and d.get("project_type") == "cleaning"
      and {"cleaning_scope", "service_area_staff"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Home cleaning service: cleaning packages and price list ready, areas we cover are Baner and Hinjewadi, background verified staff, we bring equipment, budget Rs 45,000."})
check("cleaning gaps settled when packages + areas stated",
      s == 200 and d.get("project_type") == "cleaning"
      and not ({"cleaning_scope", "service_area_staff"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "I run a tailoring boutique. Customers should see what we stitch and enquire for blouse and dress orders. Need something simple and premium, jaldi chahiye."})
check("tailoring type + garment/fitting gaps asked",
      s == 200 and d.get("project_type") == "tailoring"
      and {"garment_types", "fitting_delivery"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Tailoring boutique: garments we stitch include blouse and dress, stitching price list ready, home measurement available, trial fitting included, ready in 7 days, budget Rs 25,000."})
check("tailoring gaps settled when garments + fitting stated",
      s == 200 and d.get("project_type") == "tailoring"
      and not ({"garment_types", "fitting_delivery"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a home cleaning service. Customers should book deep cleaning. Make it premium, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
check("cleaning/tailoring questions available in Hindi + Marathi",
      s == 200 and any("सफ़ाई" in q for q in qi.get("hi", []))
      and any("स्वच्छता" in q for q in qi.get("mr", []))
      and "सफ़ाई सेवा" in d.get("summary_i18n", {}).get("hi", ""),
      f'{qi} {d.get("summary_i18n")}'[:300])
check("homepage serves: cleaning/tailoring packs",
      hs == 200 and all(x in home for x in ("Home cleaning service",
                                            "Tailoring boutique",
                                            "Merge duplicates",
                                            "pinned first", "already have a brief",
                                            "डुप्लिकेट मिलाएँ",
                                            "डुप्लिकेट एकत्र करा")),
      f"HTTP {hs}")


# --- home-services / printing packs + bulk select ---
print("== home-services / printing packs + bulk select ==")
s, d = post("/analyse", {"request": "We run a plumbing and electrician home services team. Customers should book a visit and see charges before calling. Need something simple and fast, jaldi chahiye."})
check("home_services type + trade/visit gaps asked",
      s == 200 and d.get("project_type") == "home_services"
      and {"trade_services", "visit_charges"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Plumbing and electrician home services: services and charges are on our rate card, visit charge is Rs 299, same-day service available, budget Rs 30,000."})
check("home_services gaps settled when charges + visit stated",
      s == 200 and d.get("project_type") == "home_services"
      and not ({"trade_services", "visit_charges"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a printing press. Customers should order visiting cards and banners and enquire for bulk printing. Make it premium and attractive, jaldi chahiye."})
check("printing type + products/artwork gaps asked",
      s == 200 and d.get("project_type") == "printing"
      and {"print_products", "artwork_delivery"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Printing press: print price list ready for visiting cards and banners, client provides artwork as a print ready design file, proof approval by WhatsApp, budget Rs 35,000."})
check("printing gaps settled when price list + artwork stated",
      s == 200 and d.get("project_type") == "printing"
      and not ({"print_products", "artwork_delivery"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a plumbing and electrician home services team. Customers should book a visit. Make it premium, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
check("home_services/printing questions available in Hindi + Marathi",
      s == 200 and any("प्लंबिंग" in q for q in qi.get("hi", []))
      and any("प्लंबिंग" in q for q in qi.get("mr", []))
      and "घरगुती सेवा" in d.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {d.get("summary_i18n")}'[:300])
check("homepage serves: home-services / printing packs + bulk select",
      hs == 200 and all(x in home for x in ("Plumber and electrician service",
                                            "Printing press orders",
                                            "Export selected", "Delete selected",
                                            "Select all shown", "bulkcheck",
                                            "चुने हुए हटाएँ",
                                            "निवडलेले हटवा")),
      f"HTTP {hs}")

# --- jewellery / furniture packs + bulk pin/unpin ---
print("== jewellery / furniture packs + bulk pin/unpin ==")
s, d = post("/analyse", {"request": "We run a jewellery shop. Customers should see our gold and diamond designs and enquire for bridal sets. Make it premium and attractive, jaldi chahiye."})
check("jewellery type + collection/trust gaps asked",
      s == 200 and d.get("project_type") == "jewellery"
      and {"collection_pricing", "trust_services"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Jewellery shop: collections and prices listed with today's gold rate, BIS hallmarked pieces, old gold exchange policy clear, budget Rs 60,000."})
check("jewellery gaps settled when gold rate + hallmark stated",
      s == 200 and d.get("project_type") == "jewellery"
      and not ({"collection_pricing", "trust_services"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a furniture store. Customers should see our sofas and wardrobes and enquire for home delivery. Make it premium, jaldi chahiye."})
check("furniture type + range/delivery gaps asked",
      s == 200 and d.get("project_type") == "furniture"
      and {"furniture_range", "delivery_installation"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Furniture store: furniture catalogue with materials and prices, custom sizes available, free delivery in Pune, installation included, 5 year warranty, budget Rs 50,000."})
check("furniture gaps settled when catalogue + delivery stated",
      s == 200 and d.get("project_type") == "furniture"
      and not ({"furniture_range", "delivery_installation"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a jewellery shop. Customers should see our gold designs. Make it premium, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
check("jewellery/furniture questions available in Hindi + Marathi",
      s == 200 and any("आभूषण" in q for q in qi.get("hi", []))
      and any("दागिने" in q for q in qi.get("mr", []))
      and "दागिने" in d.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {d.get("summary_i18n")}'[:300])
check("homepage serves: jewellery / furniture packs + bulk pin/unpin",
      hs == 200 and all(x in home for x in ("Jewellery shop collections",
                                            "Furniture store catalogue",
                                            "Pin selected", "Unpin selected",
                                            "bulkPin",
                                            "चुने हुए पिन करें",
                                            "निवडलेले पिन करा")),
      f"HTTP {hs}")

# --- grocery / pharmacy packs + bulk archive + presets ---
print("== grocery / pharmacy packs + bulk archive + presets ==")
s, d = post("/analyse", {"request": "We run a kirana grocery store. Customers should order daily essentials online and get home delivery nearby. Make it simple and premium, jaldi chahiye."})
check("grocery type + catalogue/payments gaps asked",
      s == 200 and d.get("project_type") == "grocery"
      and {"catalogue_delivery", "payments_credit"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Kirana store online orders: categories and prices listed, home delivery within 3 km, delivery slots morning and evening, minimum order Rs 200, payment by UPI and cash, monthly khata credit for regulars, budget Rs 40,000."})
check("grocery gaps settled when delivery + khata stated (beats ecommerce)",
      s == 200 and d.get("project_type") == "grocery"
      and not ({"catalogue_delivery", "payments_credit"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a pharmacy medical store. Customers should order medicines online and get home delivery. Make it simple and premium, jaldi chahiye."})
check("pharmacy type + prescription/refill gaps asked",
      s == 200 and d.get("project_type") == "pharmacy"
      and {"prescription_handling", "delivery_refill"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Medical store home delivery: customers upload prescription for verification, valid prescription required for controlled medicines, delivery within 5 km, refill reminders on WhatsApp, cold-chain items packed separately, budget Rs 45,000."})
check("pharmacy gaps settled when prescription + refill stated (beats ecommerce)",
      s == 200 and d.get("project_type") == "pharmacy"
      and not ({"prescription_handling", "delivery_refill"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a kirana grocery store. Customers should order daily essentials online, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a pharmacy medical store. Customers should order medicines online, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("grocery/pharmacy questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("किराना" in q for q in qi.get("hi", []))
      and any("किराणा" in q for q in qi.get("mr", []))
      and "किराणा" in d.get("summary_i18n", {}).get("mr", "")
      and any("फ़ार्मेसी" in q for q in qi2.get("hi", []))
      and any("फार्मसी" in q for q in qi2.get("mr", []))
      and "फार्मसी" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: grocery / pharmacy packs + bulk archive + presets",
      hs == 200 and all(x in home for x in ("Kirana grocery store orders",
                                            "Pharmacy medical store delivery",
                                            "Archive selected",
                                            "Unarchive selected",
                                            "bulkArchive", "archivedBadge",
                                            "चुने हुए आर्काइव करें",
                                            "निवडलेले आर्काइव करा",
                                            "Grocery / kirana", "💊 Pharmacy")),
      f"HTTP {hs}")

# --- optical / florist packs + presets + archive counts ---
print("== optical / florist packs + presets + archive counts ==")
s, d = post("/analyse", {"request": "We run an optical eyewear store. Customers should browse frames and sunglasses and book an eye test. Make it premium and attractive, jaldi chahiye."})
check("optical type + frame/eye-test gaps asked",
      s == 200 and d.get("project_type") == "optical"
      and {"frame_catalogue", "eye_test_service"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Optical store catalogue: frames and prices listed with brands and prices, home trial for frames, in-store eye test free, prescription lenses ready in 2 days, budget Rs 50,000."})
check("optical gaps settled when frames + eye test stated (beats ecommerce)",
      s == 200 and d.get("project_type") == "optical"
      and not ({"frame_catalogue", "eye_test_service"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a florist flower shop. Customers should order bouquets for birthdays and weddings and get them delivered nearby. Make it premium, jaldi chahiye."})
check("florist type + range/freshness gaps asked",
      s == 200 and d.get("project_type") == "florist"
      and {"flower_range", "delivery_freshness"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Flower shop orders: arrangements and prices for occasions listed, fresh flowers daily, same-day delivery in Pune with delivery slots, message card included, budget Rs 35,000."})
check("florist gaps settled when range + same-day stated (beats ecommerce)",
      s == 200 and d.get("project_type") == "florist"
      and not ({"flower_range", "delivery_freshness"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run an optical eyewear store. Customers should browse frames, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a florist flower shop. Customers should order bouquets, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("optical/florist questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("ऑप्टिकल" in q for q in qi.get("hi", []))
      and any("ऑप्टिकल" in q for q in qi.get("mr", []))
      and "चष्मा" in d.get("summary_i18n", {}).get("mr", "")
      and any("फूलों" in q for q in qi2.get("hi", []))
      and any("फुलांच्या" in q for q in qi2.get("mr", []))
      and "फुलांचे" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: optical / florist packs + presets + archive counts",
      hs == 200 and all(x in home for x in ("Optical eyewear store",
                                            "Florist flower delivery",
                                            "Archive selected", "Include archived in search",
                                            "Archived briefs",
                                            "आर्काइव करें", "आर्काइव करा",
                                            "👓 Optical", "💐 Florist",
                                            "monthly khata credit for regulars",
                                            "refill reminders on WhatsApp")),
      f"HTTP {hs}")

# --- mobile_repair / laundry packs + presets + archived search ---
print("== mobile_repair / laundry packs + presets + archived search ==")
s, d = post("/analyse", {"request": "We run a mobile repair service. Customers should book phone repair and screen replacement and see charges before visiting. Make it premium and fast, jaldi chahiye."})
check("mobile_repair type + services/warranty gaps asked",
      s == 200 and d.get("project_type") == "mobile_repair"
      and {"repair_services", "warranty_parts"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Mobile repair bookings: repairs and prices listed for brands we repair, doorstep repair in Pune, repair warranty 3 months, genuine parts used, data safety assured, budget Rs 40,000."})
check("mobile_repair gaps settled when prices + warranty stated (beats booking)",
      s == 200 and d.get("project_type") == "mobile_repair"
      and not ({"repair_services", "warranty_parts"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a laundry and dry cleaning service. Customers should book laundry pickup and see rates before ordering. Make it premium, jaldi chahiye."})
check("laundry type + services/pickup gaps asked",
      s == 200 and d.get("project_type") == "laundry"
      and {"laundry_services", "pickup_delivery"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Laundry orders: wash and iron prices per kg listed, dry cleaning prices per piece, express laundry available, pickup and delivery in Baner with pickup slots, turnaround time 24 hours, minimum order Rs 150, budget Rs 30,000."})
check("laundry gaps settled when prices + pickup stated (beats cleaning)",
      s == 200 and d.get("project_type") == "laundry"
      and not ({"laundry_services", "pickup_delivery"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a mobile repair service. Customers should book phone repair, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a laundry and dry cleaning service. Customers should book laundry pickup, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("mobile_repair/laundry questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("मोबाइल रिपेयर" in q for q in qi.get("hi", []))
      and any("मोबाईल दुरुस्तीत" in q for q in qi.get("mr", []))
      and "मोबाईल दुरुस्ती" in d.get("summary_i18n", {}).get("mr", "")
      and any("लॉन्ड्री" in q for q in qi2.get("hi", []))
      and any("लॉन्ड्रीत" in q for q in qi2.get("mr", []))
      and "लॉन्ड्री" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: mobile_repair / laundry packs + presets + archived search",
      hs == 200 and all(x in home for x in ("Mobile repair service",
                                            "Laundry dry cleaning",
                                            "includeArchived",
                                            "Include archived in search",
                                            "खोज में आर्काइव भी शामिल करें",
                                            "शोधात आर्काइवही समाविष्ट करा",
                                            "📱 Mobile repair",
                                            "🧺 Laundry / dry cleaning",
                                            "home trial available",
                                            "freshness guarantee, message card included")),
      f"HTTP {hs}")

# --- coaching_institute / bakery_cafe packs + presets ---
print("== coaching_institute / bakery_cafe packs + presets ==")
s, d = post("/analyse", {"request": "We run a coaching institute for JEE and NEET. Students and parents should see our courses, batches and fees and enquire for admission. Make it premium, jaldi chahiye."})
check("coaching_institute type + courses/fees gaps asked",
      s == 200 and d.get("project_type") == "coaching_institute"
      and {"courses_batches", "fees_enquiry"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Coaching institute admissions: JEE and NEET courses listed, batch size 30 students, morning and evening batches, free demo class, fee structure with instalments, admission process starts with a counselling session and entrance test, budget Rs 70,000."})
check("coaching_institute gaps settled when courses + fees stated (beats education)",
      s == 200 and d.get("project_type") == "coaching_institute"
      and not ({"courses_batches", "fees_enquiry"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a cafe and bakery. Customers should see the menu, order custom cakes and book a table for weekends. Make it premium, jaldi chahiye."})
check("bakery_cafe type + menu/operations gaps asked",
      s == 200 and d.get("project_type") == "bakery_cafe"
      and {"menu_orders", "cafe_operations"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Cafe bakery orders: menu and prices listed, custom cake pre-orders 2 days in advance, seating for 20, takeaway available, opening hours 8 AM to 10 PM, daily specials updated, budget Rs 45,000."})
check("bakery_cafe gaps settled when menu + operations stated (beats restaurant/ecommerce)",
      s == 200 and d.get("project_type") == "bakery_cafe"
      and not ({"menu_orders", "cafe_operations"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a coaching institute for JEE and NEET, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a cafe and bakery, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("coaching_institute/bakery_cafe questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("कोचिंग संस्थान" in q for q in qi.get("hi", []))
      and any("कोचिंग संस्थेत" in q for q in qi.get("mr", []))
      and "कोचिंग संस्था" in d.get("summary_i18n", {}).get("mr", "")
      and any("बेकरी/कैफ़े" in q for q in qi2.get("hi", []))
      and any("बेकरी/कॅफेच्या" in q for q in qi2.get("mr", []))
      and "बेकरी/कॅफे" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: coaching_institute / bakery_cafe packs + presets",
      hs == 200 and all(x in home for x in ("Coaching institute admissions",
                                            "Cafe bakery menu orders",
                                            "🏫 Coaching institute",
                                            "☕ Bakery / cafe",
                                            "doorstep repair in Pune",
                                            "turnaround time 24 hours")),
      f"HTTP {hs}")

# --- catering / daycare_preschool packs + presets ---
print("== catering / daycare_preschool packs + presets ==")
s, d = post("/analyse", {"request": "We run a catering service for weddings and corporate events. Customers should see our menus and enquire for their date. Make it premium, jaldi chahiye."})
check("catering type + scope/tasting gaps asked",
      s == 200 and d.get("project_type") == "catering"
      and {"catering_scope", "tasting_booking"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Wedding catering bookings: menu packages listed with price per plate, minimum guests 100, food tasting offered, advance booking 3 weeks ahead, advance payment 30 percent, cancellation policy shared, budget Rs 60,000."})
check("catering gaps settled when menus + tasting stated (beats events)",
      s == 200 and d.get("project_type") == "catering"
      and not ({"catering_scope", "tasting_booking"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a daycare and preschool for toddlers. Parents should see our programmes and enquire for a seat. Make it premium, jaldi chahiye."})
check("daycare_preschool type + age/safety gaps asked",
      s == 200 and d.get("project_type") == "daycare_preschool"
      and {"age_capacity", "safety_pickup"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Daycare preschool enrolment: age groups 2 to 5 years, children per class 15, timings 8 AM to 6 PM, meals included, CCTV in classrooms, authorised pickup by parents only, daily updates on WhatsApp, fees per term Rs 18,000, budget Rs 50,000."})
check("daycare_preschool gaps settled when ages + safety stated (beats education)",
      s == 200 and d.get("project_type") == "daycare_preschool"
      and not ({"age_capacity", "safety_pickup"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a catering service for weddings, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a daycare and preschool, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("catering/daycare questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("केटरिंग सेवा" in q for q in qi.get("hi", []))
      and any("केटरिंग सेवा" in q for q in qi.get("mr", []))
      and "केटरिंग सेवा" in d.get("summary_i18n", {}).get("mr", "")
      and any("डे-केयर/प्रीस्कूल" in q for q in qi2.get("hi", []))
      and any("डे-केअर/प्रीस्कूल" in q for q in qi2.get("mr", []))
      and "डे-केअर/प्रीस्कूल" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: catering / daycare_preschool packs + presets",
      hs == 200 and all(x in home for x in ("Catering service",
                                            "Daycare and preschool",
                                            "🍽️ Catering",
                                            "🧸 Daycare / preschool",
                                            "free demo class for every student",
                                            "daily specials updated on WhatsApp")),
      f"HTTP {hs}")

# --- hotel_homestay / driving_school packs + presets ---
print("== hotel_homestay / driving_school packs + presets ==")
s, d = post("/analyse", {"request": "We run a hotel and homestay near Lonavala. Guests should see our rooms and enquire for their dates. Make it premium, jaldi chahiye."})
check("hotel_homestay type + rooms/policies gaps asked",
      s == 200 and d.get("project_type") == "hotel_homestay"
      and {"rooms_tariffs", "stay_policies"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Hotel homestay bookings: room types listed with tariff per night, occupancy 2 to 4 guests, breakfast included, check-in 12 noon, check-out 10 AM, free cancellation up to 3 days before, advance payment 25 percent, budget Rs 65,000."})
check("hotel_homestay gaps settled when tariffs + policies stated (beats travel/booking)",
      s == 200 and d.get("project_type") == "hotel_homestay"
      and not ({"rooms_tariffs", "stay_policies"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a driving school for car learners. Students should see our courses and enquire for a slot. Make it premium, jaldi chahiye."})
check("driving_school type + courses/vehicle gaps asked",
      s == 200 and d.get("project_type") == "driving_school"
      and {"courses_licence", "vehicle_slots"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Driving school admissions: car and bike courses, learner licence and permanent licence help with RTO test support, course fees listed, training vehicles are hatchbacks, lesson timings morning and evening slots, pickup points in Baner and Hinjewadi, budget Rs 45,000."})
check("driving_school gaps settled when courses + slots stated (beats education)",
      s == 200 and d.get("project_type") == "driving_school"
      and not ({"courses_licence", "vehicle_slots"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a hotel and homestay, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run a driving school, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("hotel/driving questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("होटल/होमस्टे" in q for q in qi.get("hi", []))
      and any("हॉटेल/होमस्टे" in q for q in qi.get("mr", []))
      and "हॉटेल/होमस्टे" in d.get("summary_i18n", {}).get("mr", "")
      and any("ड्राइविंग स्कूल" in q for q in qi2.get("hi", []))
      and any("ड्रायव्हिंग स्कूल" in q for q in qi2.get("mr", []))
      and "ड्रायव्हिंग स्कूल" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: hotel_homestay / driving_school packs + presets",
      hs == 200 and all(x in home for x in ("Hotel and homestay rooms",
                                            "Driving school courses",
                                            "🏨 Hotel / homestay",
                                            "🚗 Driving school",
                                            "cancellation policy shared on enquiry",
                                            "authorised pickup by parents only")),
      f"HTTP {hs}")

# --- rental_service / packers_movers packs + presets ---
print("== rental_service / packers_movers packs + presets ==")
s, d = post("/analyse", {"request": "We run a car rental service with self drive cars in Pune. Customers should see our cars and book for their trip. Make it premium, jaldi chahiye."})
check("rental_service type + fleet/deposit gaps asked",
      s == 200 and d.get("project_type") == "rental_service"
      and {"rental_fleet_rates", "deposit_terms"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Car rental service bookings: cars available listed with rental rates and per day rent, unlimited km, fuel included options, security deposit Rs 5,000 refundable deposit, driving licence required, late return charges and damage charges listed, budget Rs 60,000."})
check("rental_service gaps settled when rates + deposit stated (beats real estate)",
      s == 200 and d.get("project_type") == "rental_service"
      and not ({"rental_fleet_rates", "deposit_terms"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run packers and movers for house shifting in Pune. Customers should get a quote and book their move. Make it premium, jaldi chahiye."})
check("packers_movers type + scope/charges gaps asked",
      s == 200 and d.get("project_type") == "packers_movers"
      and {"shifting_scope", "charges_insurance"} <= missing_keys(d),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "Packers and movers for local and intercity household shifting, packing and unpacking included, loading and unloading by our team, charges by distance and house size after a free survey, transit insurance for goods available, advance booking with 20 percent advance, budget Rs 55,000."})
check("packers_movers gaps settled when scope + charges stated (beats logistics)",
      s == 200 and d.get("project_type") == "packers_movers"
      and not ({"shifting_scope", "charges_insurance"} & missing_keys(d)),
      f'{d.get("project_type")} {missing_keys(d)}')
s, d = post("/analyse", {"request": "We run a car rental service, jaldi chahiye."})
qi = d.get("client_questions_i18n", {})
s2, d2 = post("/analyse", {"request": "We run packers and movers, jaldi chahiye."})
qi2 = d2.get("client_questions_i18n", {})
check("rental/packers questions + summary labels in Hindi + Marathi",
      s == 200 and s2 == 200
      and any("किराये की सेवा" in q for q in qi.get("hi", []))
      and any("भाड्याच्या सेवेत" in q for q in qi.get("mr", []))
      and "भाड्याची सेवा" in d.get("summary_i18n", {}).get("mr", "")
      and any("पैकर्स एंड मूवर्स" in q for q in qi2.get("hi", []))
      and any("पॅकर्स अँड मूव्हर्स" in q for q in qi2.get("mr", []))
      and "पॅकर्स अँड मूव्हर्स" in d2.get("summary_i18n", {}).get("mr", ""),
      f'{qi} {qi2}'[:300])
check("homepage serves: rental_service / packers_movers packs + presets",
      hs == 200 and all(x in home for x in ("Car rental service",
                                            "Packers and movers",
                                            "🚙 Rental service",
                                            "📦 Packers and movers",
                                            "cancellation policy free up to 3 days before",
                                            "pickup points in Baner and Hinjewadi")),
      f"HTTP {hs}")

print("== dashboard + cost estimation ==")
check("homepage serves dashboard features",
      hs == 200 and all(x in home for x in ("BriefReady", "My briefs", "Follow-up round",
                                            "Copy share link", "Markdown", "Keyboard shortcuts",
                                            "Start from a template", "Draft auto-saved",
                                            "Export backup", "Import backup", "Still missing",
                                            "og:title", "rel=\"icon\"", "manifest.webmanifest",
                                            "Interface language", "हिन्दी", "मराठी",
                                            "Copy answer form", "Compare briefs",
                                            "Extracted facts", "mobilebar", "Blocking only",
                                            "Search samples", "Restaurant QR menu")),
      f"HTTP {hs}")

check("cost estimation card + controls served (EN/HI/MR, disclaimer, reset)",
      hs == 200 and all(x in home for x in ("Estimated cost", "अनुमानित लागत",
                                            "अंदाजे खर्च", "Estimate only — not a quote",
                                            "Reset to auto", "costcard",
                                            "br_cost_contingency", "br_cost_level")),
      f"HTTP {hs}")
check("cost estimate logic present (base ranges + budget parse)",
      hs == 200 and all(x in home for x in ("bakery_cafe", "mobile_app",
                                            "What drives this", "Client budget")),
      f"HTTP {hs}")

# --- Result language follows request language ---
print("== result language: Hindi/Marathi ==")
def has_devanagari(text):
    """True if the text contains Devanagari script (Hindi/Marathi)."""
    return bool(re.search(r"[\u0900-\u097F]", text or ""))
s, d = post("/analyse", {"request": "ग्राहकों को रोज़ाना टिफिन ऑर्डर करने की सुविधा चाहिए। ऑर्डर की डिलीवरी को ट्रैक करने की क्षमता चाहिए। ऐप को जल्दी बनाना है। बजट 30,000 रुपये है।"})
check("Hindi result: language hi + missing/questions/summary/next-steps in Hindi",
      s == 200 and d.get("language") == "hi"
      and d.get("missing") and all(has_devanagari(m.get("question_i18n", {}).get("hi")) for m in d["missing"])
      and all(has_devanagari(q) for q in d.get("client_questions_i18n", {}).get("hi", []))
      and has_devanagari(d.get("summary_i18n", {}).get("hi"))
      and all(has_devanagari(x) for x in d.get("next_steps_i18n", {}).get("hi", [])),
      f'{d.get("language")} {d.get("missing")}'[:300])
s, d = post("/analyse", {"request": "आमच्या कोचिंग क्लासेससाठी विद्यार्थ्यांची फी आणि हजेरी ट्रॅक करायची आहे. पालकांना SMS ने माहिती मिळावी. बजेट 25,000 रुपये आहे. वर्ग पुढच्या महिन्यात सुरू होतील."})
check("Marathi result: language mr + missing/questions/summary/next-steps in Marathi",
      s == 200 and d.get("language") == "mr"
      and d.get("missing") and all(has_devanagari(m.get("question_i18n", {}).get("mr")) for m in d["missing"])
      and all(has_devanagari(q) for q in d.get("client_questions_i18n", {}).get("mr", []))
      and has_devanagari(d.get("summary_i18n", {}).get("mr"))
      and all(has_devanagari(x) for x in d.get("next_steps_i18n", {}).get("mr", [])),
      f'{d.get("language")} {d.get("missing")}'[:300])
s, d = post("/followup", {"original_request": "ग्राहकों को रोज़ाना टिफिन ऑर्डर करने की सुविधा चाहिए। बजट 30,000 रुपये है।",
                          "answers": "Deadline is 20 January 2027. We will provide all content and photos. Online payment by UPI."})
check("Hindi follow-up keeps language hi + Hindi missing questions",
      s == 200 and d.get("language") == "hi"
      and all(has_devanagari(m.get("question_i18n", {}).get("hi")) for m in d.get("missing", [])),
      f'{d.get("language")}'[:200])
check("homepage serves result-language UI (RSTR hi/mr + auto-follow note)",
      hs == 200 and all(x in home for x in ("RSTR", "बाकी निर्णय", "रोकने वाला",
                                            "अडवणारा", "followIntro",
                                            "brief follows the request language")),
      f"HTTP {hs}")

print(f"\nRESULT: {passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
