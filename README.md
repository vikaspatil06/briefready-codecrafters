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

Then open http://localhost:8000 (React via CDN; the app JS is precompiled
from `frontend/app.jsx` and minified — no in-browser Babel).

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
- `backend/main.py` + `backend/packs.py` — FastAPI service; `packs.py`
  holds the 43 domain packs (detection keywords, gap questions,
  settled-gap keywords, Hindi/Marathi question text). Engine v3:
  LLM extraction (structured
  JSON) with automatic rule-engine fallback; fixed gap checklist +
  project-type gaps; language detection; `/followup` merge logic.
- `frontend/` — single-page dashboard (React via CDN; `app.js` is the
  precompiled+minified build of `app.jsx`, so there is no runtime transpiler):
  `index.html` shell + `styles.css` + `data.js` (samples, templates,
  UI strings) + `app.js` (components), plus PWA `manifest.webmanifest`
  and offline `sw.js`. Sidebar
  with New brief / My briefs / Samples, stats strip, readiness ring and
  verdict banner (Ready / Nearly there / Needs key answers / Too vague),
  live "strong request" completeness hints while typing, fill-in templates,
  one-click sample analysis, draft + follow-up answers auto-saved in the
  browser (refresh-safe), pinned briefs, undo for deletes, keyboard
  shortcuts (`Ctrl+Enter` analyse, `Alt+1/2/3` views, `?` help), history in
  localStorage, voice input, drag-and-drop .txt upload, dark mode (follows
  OS preference first visit), follow-up panel, share link, copy / WhatsApp /
  email, .txt + Markdown + JSON export, history backup export/import (JSON),
  follow-up comparison (resolved vs still-missing chips), print/PDF,
  checklist progress, per-question copy, interface language toggle
  (English / हिन्दी / मराठी, remembered), extracted-facts chips (dates,
  money, platforms, email, phone, URL), confidence badges, blocking-only
  filter, copyable client answer form, side-by-side brief comparison,
  sample search, colour-coded readiness verdict, mobile bottom action
  bar, installable PWA manifest, per-question follow-up answer boxes
  (auto-saved, combined into the follow-up round), renameable brief
  titles, duplicate-brief warning (open existing vs analyse anyway),
  and a "Why this score?" readiness breakdown (settled vs blocking).
  Backend detects 43 project types (ecommerce, restaurant, real-estate,
  healthcare, events, legal, fitness, salon, travel, manufacturing,
  logistics, agriculture, NGO, construction, photography, automotive,
  pet care, tuition, cleaning, tailoring, home services, printing,
  jewellery, furniture, grocery/kirana, pharmacy, optical, florist,
  mobile repair, laundry, coaching institute, bakery/cafe, catering,
  daycare/preschool, hotel/homestay, driving school, rental service,
  packers and movers and more),
  each with its
  own domain questions, and never re-asks a project question the request
  already answered (domain, pages, returns…). Extraction also understands
  relative deadlines ("in 2 weeks", "by next Friday", "2 hafte mein",
  "दोन आठवड्यात") and budget ranges ("40-50k", "2 lakh") — vague words
  like "soon"/"ASAP" still never settle a gap. Accessible: skip link, focus-visible rings, aria labels/live toast. Premium design system: animated
  aurora gradient background, glassmorphism cards with mouse-tracked border
  glow, 3D tilt on cards/stats, styled arrow cursor (brand-gradient SVG arrow,
  hover scale/tilt + glow, press shrink), magnetic buttons, animated counters, gradient hero typography.
  All effects are decoration-only (pointer-events: none), disabled on touch
  devices and under `prefers-reduced-motion`, and hidden when printing.

- **Quote check + image card:** every brief carries an additive
  `quote_readiness` (safe to quote? blocking decisions, scope items, open
  questions) shown as a 🧾 Quote check banner; briefs export as a shareable
  PNG image card (canvas-drawn, no library); the renamed brief title flows
  into print/PDF, share links, text/Markdown exports and the browser tab;
  pasted numbered client replies can be split into the per-question answer
  boxes; tour/quote/watch-out strings are localised (हिन्दी/मराठी); travel
  and manufacturing domain packs join the list; the premium FX layer now
  starts on idle and pauses in hidden tabs.
- **Effort worksheet + proposal + offline:** every brief carries a transparent
  `effort_estimate` (working-day range from confirmed scope, contingency that
  grows with unclear/missing decisions, confidence level — a planning range,
  never a price), shown as an ⏱ Effort worksheet; a one-page client-ready
  📄 Proposal export (understood / still to decide / indicative effort / next
  steps); logistics and agriculture domain packs; an offline service worker
  (`frontend/sw.js`) caches only the app shell — API calls are never cached;
  accessibility pass (aria-current nav, progressbar readiness, landmarks,
  prefers-contrast and forced-colors support).
- **Version history + cost range + sample tags:** every analyse/follow-up
  adds a version snapshot to the brief (readiness, timestamp, confirmed/
  missing counts, source; latest 10 kept, identical repeats de-duplicated,
  old saved briefs without versions still load) shown as a 🕘 timeline in
  the Summary and as a count/progression in My briefs. A 💰 Cost range
  worksheet turns the effort estimate into an indicative ₹ low–high range
  from a user-entered, remembered day rate (contingency included, clearly
  "indicative only — not a quote"; also carried into the proposal export;
  Hindi/Marathi labels). Samples carry truthful tags (Vague / Detailed /
  Multilingual / Has budget / Has deadline) with a tag filter, templates
  are tagged too; `Alt+P` downloads the proposal and `Alt+L` copies the
  share link; print/PDF gets one-page polish (page margins, no orphan
  headings, tighter cards). Frontend-only run — backend API unchanged.
- **Watch-out flags + request stats:** every brief flags urgent-without-a-date,
  no budget/deadline, many vague terms or a very short request, with word/clause
  counts and the vague terms found. Domain packs now cover fitness/gym and
  salon/spa (plans, class timings, service menu, stylist capacity) alongside
  ecommerce, booking, education, portfolio, restaurant, real estate, healthcare,
  events and legal. A "How it works" tour, brief sorting/filtering and richer
  My-briefs stats (best readiness, ready count, languages) round out the dashboard.

- **Hindi/Marathi client questions + version diff + proposal print:**
  every brief now also carries `client_questions_i18n` — the exact client
  questions in हिन्दी and मराठी, parallel to the English list — and the
  questions card, missing-decisions card, answer boxes, copy/WhatsApp/email
  and the answer form all follow the interface language (replies labelled
  "आपका जवाब:" / "तुमचे उत्तर:" split back into answer boxes too); voice
  input listens in hi-IN/mr-IN when the interface is Hindi/Marathi. The
  version timeline gains a "What changed (v1 → latest)" diff line
  (readiness/confirmed/missing deltas). A 🖨 Proposal PDF button prints a
  clean one-page proposal (summary, quote check, effort/cost) without the
  full brief grid. NGO/charity (donation receipts, volunteer roles) and
  construction/interiors (site scope, material approval) domain packs join
  the list, with matching samples and templates.

- **Hindi/Marathi summary + next steps, sparkline, per-brief rate, reminder:**
  every brief now also carries `summary_i18n` and `next_steps_i18n` — the
  one-line summary and next steps in हिन्दी and मराठी, parallel to the
  English fields — and the Summary card follows the interface language.
  My briefs shows a readiness sparkline (trend across saved versions) per
  brief. The cost worksheet gains a per-brief day-rate override (saved on
  that brief, survives re-analyse and backup import/export; "Use my usual
  rate" clears it) on top of the usual rate. A 📅 Follow-up reminder button
  (Alt+R) downloads a calendar `.ics` for tomorrow 10:00 AM listing the
  open questions, with a 15-minute alarm — no account needed.
- **Accessibility contrast audit (measured, WCAG ratios):** body ink on
  white 17.75:1, muted text on white 5.93:1 and on the page background
  5.08:1, indigo buttons/links 5.62–6.29:1, violet kicker 5.10:1; dark
  mode ink 14.89:1, muted 7.46:1, ghost-button text 7.64:1. Every text
  pair passes WCAG AA (≥4.5:1) in both themes.

- **Photography/automotive packs, health badge, questions-only link,
  sample follow-up presets:** photography (shoot packages, album delivery)
  and automotive/garage (vehicle services, service capacity) domain packs
  join the list with Hindi/Marathi questions, samples and templates.
  My briefs shows a health badge per brief (🟢 Healthy / 🟡 Watch /
  🔴 At risk, from readiness + risk flags, flags named on hover). A
  **❓ Copy questions-only link** button (Alt+Q) shares a `#q=` link that
  shows the client only the questions — never the brief — with a copyable
  answer form. Four vague samples gain a **🔄 Try follow-up answers**
  preset: one click analyses the sample and loads ready-made client
  answers into the follow-up card so the readiness rise can be demoed
  end to end.

- **Pet-care/tuition packs, reminder date choice, printable questions
  card:** pet care (services/prices, pets-per-day/vaccination/pickup) and
  tuition (batch size/timings, parent progress reports/fees) domain packs
  join the list with Hindi/Marathi questions, samples and templates
  (23 project types). The follow-up reminder now asks **when** — tomorrow,
  in 3 days or in 1 week (choice remembered) — before downloading the
  `.ics`. A **🖨 Questions card** button prints just the client questions
  (localised) on a clean page for handing over in person.
- **Cleaning/tailoring packs, duplicate merge:** home-cleaning (services/
  prices, areas/verified staff/equipment) and tailoring/boutique (garments/
  stitching prices, measurement/fitting/delivery) domain packs with
  Hindi/Marathi questions, samples and templates (25 project types).
  **🧩 Merge duplicates** in My briefs combines briefs whose request text
  matches apart from case, spacing or trailing punctuation (e.g. after a
  backup import), keeping the highest-readiness copy, any pin, custom
  title and rate override, and the union of version snapshots — with Undo.
- **Home-services/printing packs, bulk select:** plumbing/electrician/AC
  home services (trades/charges, visit charge/area/emergency) and printing
  press (products/sizes/prices, artwork/proof/delivery) domain packs with
  Hindi/Marathi questions, samples and templates (27 project types).
  **☑ Bulk select** in My briefs: tick several briefs (or select all shown)
  to export just those as an importable JSON backup, or delete them in one
  go — with Undo. Labels in English/हिन्दी/मराठी; print-hidden.

- **Jewellery/furniture packs, bulk pin/unpin:** jewellery (collections/
  gold-rate pricing, BIS hallmark/exchange trust) and furniture (pieces/
  materials/custom sizes, delivery/installation/warranty) domain packs
  with Hindi/Marathi questions, samples and templates (29 project
  types). Bulk select gains **📌 Pin selected / Unpin selected**, so a
  whole shortlist can be pinned to the top of My briefs in one click
  (labels in English/हिन्दी/मराठी).

- **Grocery/pharmacy packs, bulk archive, sample presets:** kirana/
  grocery (categories & prices, delivery area/slots/minimum order, UPI/
  cash and monthly khata credit) and pharmacy/medical-store (prescription
  upload & verification, delivery area, refill reminders, cold-chain)
  domain packs with Hindi/Marathi questions, samples and templates
  (31 project types; both packs win over generic ecommerce, so "kirana
  store online orders" and "medical store home delivery" detect
  correctly). Bulk select gains **🗄 Archive selected / Unarchive
  selected**: archived briefs leave the default My-briefs list (and the
  sidebar) but stay saved and exportable under the new **🗄 Archived**
  filter, survive re-analyse and backup import/export, and are labelled
  in English/हिन्दी/मराठी. The jewellery and furniture samples gain
  **🔄 Try follow-up answers** presets whose answers settle their domain
  gaps, so judges can watch readiness jump in one click.

- **Optical/florist packs, per-brief archive, presets:** optical/eyewear
  (frames/lenses/brands & prices, home trial, in-store eye testing,
  prescription fitting) and florist (occasions & price ranges, fresh vs
  artificial, same-day delivery slots, freshness guarantee, message card)
  domain packs with Hindi/Marathi questions, samples and templates
  (33 project types; both win over generic ecommerce). Every brief row
  gains a one-click **🗄 Archive / Unarchive** button (no bulk select
  needed), the sidebar and Archived filter show live archive counts, and
  My briefs stats gain an **Archived briefs** card — all labelled in
  English/हिन्दी/मराठी. The kirana and pharmacy samples gain
  **🔄 Try follow-up answers** presets.

- **Mobile-repair/laundry packs, archived search, presets:** mobile/phone
  repair (devices/brands & repair prices, doorstep vs in-store, repair
  warranty, genuine vs compatible parts, data safety) and laundry/dry
  cleaning (wash/iron/dry-clean per-kg/per-piece prices, express option,
  pickup/delivery areas & slots, turnaround, minimum order) domain packs
  with Hindi/Marathi questions, samples and templates (35 project types;
  both win over generic ecommerce/booking/cleaning). My briefs gains an
  **Include archived in search** checkbox — ticked, archived briefs
  matching the search appear in the list (🗄 badge shown) without
  switching to the Archived filter, labelled in English/हिन्दी/मराठी and
  hidden in print. The optical and florist samples gain
  **🔄 Try follow-up answers** presets.

- **Coaching-institute/bakery-cafe packs, presets:** coaching institute
  (courses, batch timings/sizes, free demo class; fee structure and
  instalments, enquiry/admission flow with counselling/entrance test —
  institute/academy wording only, plain tuition still detects as tuition)
  and bakery/cafe (menu with prices, custom-cake pre-orders; seating/
  takeaway, opening hours, daily specials — the classic bakery sample now
  detects as bakery/cafe and its follow-up preset settles both new gaps)
  domain packs with Hindi/Marathi questions, samples and templates
  (37 project types). The mobile-repair and laundry samples gain
  **🔄 Try follow-up answers** presets.
- **Catering/daycare packs, presets, pre-commit cleanup:** catering
  (events/menus with per-plate prices and minimum guests; food tasting,
  advance booking/payment and cancellation terms — wins over generic
  events, plain wedding-planner wording still detects as events) and
  daycare/preschool (age groups, children per class, timings and meals;
  child safety, authorised pickup, CCTV/daily parent updates and fees
  per term — wins over generic education, plain tuition and coaching
  wording unchanged) domain packs with Hindi/Marathi questions, samples
  and templates (39 project types). The coaching-institute and
  cafe-bakery samples gain **🔄 Try follow-up answers** presets.
  Repository files beyond the original set: `frontend/manifest.webmanifest`
  (PWA manifest) and `frontend/sw.js` (offline service worker) — both
  are part of the repo and must be included in any commit/deploy.
- **Hotel/driving-school packs, presets:** hotel/homestay (room types
  with nightly tariffs and occupancy, meals included; check-in/check-out
  times, booking confirmation/advance payment and cancellation/refund
  policy — wins over generic travel/booking) and driving school
  (car/bike courses, learner/permanent licence help and RTO test
  support, fees per course; training vehicles, lesson timings/slots and
  pickup points/areas — wins over generic education) domain packs with
  Hindi/Marathi questions, samples and templates (41 project types).
  The catering and daycare/preschool samples gain
  **🔄 Try follow-up answers** presets.
- **Rental/packers-movers packs, presets:** rental service
  (vehicles/items with daily rental rates, fuel/km limit; security
  deposit, documents required and late-return/damage terms — wins over
  generic real-estate "rent") and packers and movers (local/intercity
  shifting with packing/unpacking and loading/unloading; charges by
  distance/house size after a survey, transit insurance for goods and
  advance booking — wins over generic logistics) domain packs with
  Hindi/Marathi questions, samples and templates (43 project types).
  The hotel/homestay and driving-school samples gain
  **🔄 Try follow-up answers** presets.

## Screenshots checklist (for the submission PDF)
Capture these five, in this order, on the live link:
1. Dashboard with the bakery sample analysed — readiness ring, verdict
   banner, quote check and effort/cost worksheets visible.
2. The same brief with the interface switched to **हिन्दी** — summary,
   next steps and client questions in Hindi.
3. Follow-up card with two answer boxes filled, then the updated brief
   showing the readiness rise and version timeline (v1 → v2).
4. My briefs with health badges, sparklines, a pinned brief and the
   bulk-select bar open.
5. Mobile width (or a phone): bottom action bar (Copy/Questions/Share/
   PDF) under a result.

## Judge demo script (2 minutes)
1. Open the link — no login. Click **🧭 How it works**, then
   **⚡ Try a sample now** (bakery WhatsApp ordering): readiness score,
   confirmed/unclear/missing split, quote check, effort + cost worksheets.
2. Switch the interface to **हिन्दी** (🌐 top bar): summary, next steps and
   the exact client questions all switch language.
3. In the follow-up card, answer two questions in their boxes (budget,
   deadline) and click **Update brief** — readiness rises, resolved gaps
   are named, version history shows v1 → v2 with a "What changed" line.
4. Export: **📄 Proposal**, **🖨 Proposal PDF**, **🖼 Image card**, share
   link, or **📅 Follow-up reminder (.ics)**. Refresh the page — draft,
   answers and My briefs (with sparkline) are still there.

## Testing
Synthetic test set (all requests invented by the team; no real client data):
10 original Round 2 requests + Hindi + Marathi + Hinglish requests +
a follow-up scenario + detailed/emoji/script-tag/tiny/boundary inputs and
keyword-boundary regressions (236 checks, all passing locally). Results: `test-results-round3.md` in the repo root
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
- Client-facing answer form link: answers flow back into the brief
  automatically (copyable answer form ships today)
- More languages (Tamil, Telugu, Bengali) and more domain packs
- Export to Google Docs / Notion
