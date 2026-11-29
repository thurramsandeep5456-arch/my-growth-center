# Growth Center — RISA Labs Growth APM submission (Challenge A: Attendee Growth)

Author: Divyanth Penki, IIT (BHU) Varanasi. Primary outcome: **unique external people who actually attend** (verified).
Historical event: CampusFest 2025 (fictional, 12–13 Apr 2025). Proposed festival: **Bengaluru** (labelled PLAN everywhere).

## Delivery route (read first)
| Item | Status |
|---|---|
| 3-slide PDF + editable deck | Delivered: `slides/RISA_Growth_APM_Divyanth_Penki.pdf` (3 pages, checked) and `.pptx` |
| Working product | **Runnable local demo** (not deployed; no public link, no screen recording) |
| Embedded AI analyst | Built; **local deterministic path tested**; external LLM path **written but not live-tested** (no API key/network in the build environment) |

## Run it (30 seconds, no installs)
```
cd growth-center
python3 -m app.server          # or ./run.sh   -> http://localhost:8000
python3 -m unittest discover -s tests -p "test_core.py"      # 26 automated tests
python3 scripts/crosscheck.py                                  # independent pandas check (needs pandas, openpyxl)
python3 tests/e2e_ui.py                                        # browser test (needs playwright + chromium)
python3 scripts/import_data.py                                 # re-imports data/Attendee_Dataset.xlsx -> data/seed/*.csv
```
Python 3.10+ standard library only for the app. Demo edits persist in `demo.db` (SQLite). "Demo workflow" tab has a Reset button.

## Stack, and what I reused
Python stdlib HTTP server + SQLite + one vanilla-JS page (no React/Tailwind). I chose it because it runs with zero installs and I could test it fully offline; the brief allows any stack. Deck built with pptxgenjs and exported with LibreOffice. Built with Claude (AI assistant) writing and running the code; nothing is copied from a template. Tools/plans: all free/open-source; no paid plan used.

## Architecture
- `data/Attendee_Dataset.xlsx` (original, untouched) → `scripts/import_data.py` → `data/seed/*.csv` + `import_report.json` (row counts, retries removed, conflicts flagged: **0 conflicts**; retries removed: check-ins 20, history 4, daily 2).
- `app/metrics.py` — the ONE metrics layer (dashboard + analyst + tests). `app/decisions.py` — scale/hold/change rules. `app/plan.py` — planning model for slides and what-if tool. `app/store.py` — SQLite for demo edits only. `app/analyst.py` — tools + brains. `app/server.py` — JSON API + UI.
- The historical baseline is read-only. Demo spend, target overrides, assumptions, campaign edits, tasks are separate tables, tagged "demo", and can be hidden with Data view → "Historical baseline only".

## Definitions (documented metrics layer)
- **As-of date** = end of that day, Asia/Kolkata (23:59:59.999999). Source `+05:30` offsets are stripped; all compared in IST.
- **Dedup**: exact repeats by `event_id` / `history_id` / `activity_id` removed; same ID with different content would be flagged (none exist). Names are never used as keys.
- **Active target/budget**: latest Targets row with `effective_at` ≤ cutoff (14 Mar → launch plan: goal 1,800, ₹2.4L; 15 Mar 09:00 onward → revised: goal 2,200, ₹3.0L). Before 15 Jan: none.
- **Registration record** = row in Registrations with `registered_at` ≤ cutoff. **Registered people** = distinct external persons with one. **Eligible registrant** = latest history status at cutoff is `confirmed` (interested, waitlisted, cancelled are not eligible).
- **Verified external visitor** = distinct external `person_id` with ≥1 check-in that is `admitted` + `verified`, inside the event window, ≤ cutoff. Excluded (20 Apr): 40 internal/staff/test admissions, 50 denied, 30 pending/unverified. Multiple attempts and both days count once.
- **Registered show-up** = eligible ∩ visitors ÷ eligible. **Walk-ins** (125) = visitors with no registration; shown separately, excluded from show-up.
- **Platform numbers** (impressions, reach, clicks, sessions, anonymous form starts) are shown separately and never used as people. Summed daily reach is not unique reach.
- **Spend** = net posted INR including 4 credit rows (−₹1,000, −₹3,000, −₹2,000, −₹500). Total ₹2,74,000. Spend after the cutoff is excluded (₹2,52,900 at 5 Apr).
- **Attribution** = registration-source campaign, else fixed first-touch campaign, else none (walk-ins). The two agree for every registered person (0 mismatches). Campaign sums equal festival totals (2,050 visitors incl. the 125 unattributed; ₹2,74,000). Attribution is not incrementality.
- **Projection (pre-event)** = (eligible now + 14-day run-rate × days left) × show-up assumption + walk-in assumption. Default show-up **70%** is an assumption (no earlier event in the workbook); at 5 Apr it forecasts 1,761 vs the actual 2,050, i.e. conservative. Editable in Management.

## Reference table (actuals) — also `docs/reference_table.csv`
| Item (as of 20 Apr 2025 unless stated) | Value | Source sheets |
|---|---|---|
| Identified external people | 3,625 (3,500 campaign + 125 walk-in); goal 3,600 | People |
| Registered people / records | 2,800 / 2,800; goal 3,200 | Registrations |
| Eligible (confirmed) | 2,500 (183 cancelled, 88 waitlisted, 29 interested of 2,800 records) | Registration History |
| Verified external visitors | **2,050** (Day 1: 1,430; Day 2: 1,345; 725 came both days); goal 2,200 → 93% | Check-ins |
| Registered show-up | 1,925 / 2,500 = 77.0% | |
| Spend / budget / cost per attendee | ₹2,74,000 / ₹3,00,000 (91%) / ₹133.7 | Daily Marketing, Targets |
| Snapshot 14 Mar | identified 2,329; registered 1,506; eligible 1,255; spend ₹1,89,575; launch plan | |
| Snapshot 5 Apr | identified 3,466; registered 2,581; eligible 2,192; spend ₹2,52,900; revised plan | |

| Campaign | Identified | Registered | Eligible | Visitors | Spend | ₹/attendee | Id→reg | Show-up |
|---|---|---|---|---|---|---|---|---|
| C01 Campus Ambassadors | 600 | 520 | 480 | 390 | 42,000 | 108 | 86.7% | 81.2% |
| C02 Paid Social | 960 | 680 | 580 | 340 | 93,000 | 274 | 70.8% | 58.6% |
| C03 Creator Partners | 490 | 350 | 290 | 175 | 59,000 | 337 | 71.4% | 60.3% |
| C04 College Partnerships | 500 | 450 | 420 | 385 | 31,000 | 81 | 90.0% | 91.7% |
| C05 Student Referrals | 410 | 350 | 320 | 275 | 19,000 | 69 | 85.4% | 85.9% |
| C06 Organic Search | 290 | 250 | 225 | 195 | 14,000 | 72 | 86.2% | 86.7% |
| C07 Community Groups | 250 | 200 | 185 | 165 | 16,000 | 97 | 80.0% | 89.2% |
| No campaign (walk-ins) | 125 | – | – | 125 | – | – | – | – |

**Bottleneck worth acting on:** top-of-funnel volume was fine (identified 3,625 vs goal 3,600). Visitors fell short mainly at show-up: Paid Social and Creators lose ~40% of eligible registrants and also convert fewer identified people to registrations (71% vs ~87%), at 3× the cost per attendee. 575 eligible registrants never came (23%).

**What the workbook cannot answer:** causal/incremental impact of any campaign (attribution only); college, city, age or gender of attendees (no such fields); audience pool sizes; venue capacity; why people cancelled/no-showed; creative- or platform-level results; revenue or sponsorship; whether walk-ins were influenced by marketing.

## Proposed festival: Bengaluru
Why: Bengaluru Urban has the most colleges of any district in India, 1,148 per AISHE 2023-24 ([Zee News](https://zeenews.india.com/education/50-districts-30-of-indias-colleges-the-hidden-geography-of-higher-education-3060810.html)); dense college clusters favour the peer channels that were cheapest here. Feasibility (venues, transit) is my judgment, not sourced. Average enrolment per college nationally was 680 in 2019-20 ([Hindu via inkl](https://www.inkl.com/news/karnataka-added-most-number-of-colleges-in-india-in-2019-20-survey)); 120 target colleges × 680 ≈ 81,600 students is a bottom-up planning assumption, not a measured audience. I could not verify a Bengaluru-specific student headcount, so none is used.

## Base / stretch arithmetic (`app/plan.py`)
Unit economics come from CampusFest (H); everything else is labelled assumption (A).
- Marginal cost multiplier 1.6× (extra rupees buy attendees at 1.6× a channel's historical average cost), overlap haircut 0.85 on summed gross gains, recovery rate 12%, show-up uplift +5pp base / +10pp stretch, capacity 2,000 unique/day, budget ₹3.0L (stretch ₹3.1L).
- I1 show-up: 2,500 × 5% = **125**. I2 rebalance ₹70k: gain 70,000 ÷ (₹91.7 × 1.6) = 477; loss 45,000/273.5 + 25,000/337.1 = 239; net **238**. I5 recovery: (700 − 160 opted out) × 12% = 64.8 registrants × 0.893 × (0.77 + 0.05) = **47**. I3 pilot ₹10k: 10,000 ÷ (80.5 × 1.6) = 78 (counted only in stretch). I4: 60 per ₹10k (assumption).
- **Base** = 2,050 + 0.85 × 411 = **2,399** (₹3.0L, ₹125/attendee). **Stretch**: gross 909 (I1 250, I2 238, I3 310 at ₹40k, I4 60, I5 50) minus 99 lost when ₹30k more leaves paid/creators = 810 × 0.85 = 689 → **2,738** (₹3.1L, ₹113).
- Capacity: Day 1 held 69.8% of uniques → 1,674 base / 1,910 stretch vs 2,000 assumed (96%).
- Stretch unlock: show-up uplift must double (+10pp) AND the group-code pilot must pass (together +339).
- Sensitivity: show-up uplift 0pp → 2,290; −10% budget → 2,036; −20% → 1,934 (cut taken from paid/creators first). I2 stays positive until marginal cost 3.2× (at 2.5× it nets +67).

## Prioritization
Rank = gross attendees at full scale × confidence (0.7/0.5/0.8/0.7/0.3 are my judgments): I2 rebalance 167, I3 group codes 155, I1 show-up 100, I5 recovery 33, I4 walk-in 18. Fund in rank order within ₹26k new money; confidence < 0.6 → pilot first. Result: fund I2 (₹0 new), pilot I3 (₹10k), fund I1 (₹14k) and I5 (₹2k), defer I4. 14 + 2 + 10 = 26k.

## Scale / change / stop thresholds
See slide 3. The dashboard and analyst use the same rule (`app/decisions.py`): cost per eligible registrant vs portfolio median → **scale** (≤ 0.8× and id→reg ≥ median), **change** (≥ 1.5×), else hold; < 80 eligible = too early; post-event show-up < 70% also → change. On 5 Apr it flags Paid Social (1.73×) and Creators (2.46×) a week before the event; the later show-up of 59%/60% is consistent with that, which is a retrospective check on one event, not proof.

## Embedded AI analyst
- **Tools** (all arithmetic in code): `get_metrics`, `compare_campaigns`, `trace_kpi`, `budget_scenario`, `list_tasks`, `propose_task`. Answers are split into Observed / Hypotheses / Proposed experiments / Cannot-be-answered / Evidence (as-of date, filters, denominators).
- **Local brain (default, no key)**: an intent + entity parser (dates like "5 April", "end of March", campaign names/aliases, metrics, budget amounts/percentages) that calls the tools. Follow-ups reuse state (date, campaign, metric, last recommendation). Wording it does not recognise falls back to a status summary; it can be brittle on very unusual phrasing.
- **LLM brain (optional)**: set `ANALYST_PROVIDER=anthropic`, `ANALYST_API_KEY`, optional `ANALYST_MODEL` (see `.env.example`); runs a tool-calling loop over the same tools. Keys stay server-side. Connection errors are shown in the chat and the local analyst answers instead. **Not tested against the live API.** Other providers are not implemented.
- **Tasks**: the analyst only proposes (pending record). It is saved once on Confirm (button or typing "confirm"); repeated confirms return the same task; Cancel discards; a cancelled proposal cannot be confirmed.

## Test evidence (run in the build environment)
| Check | Result |
|---|---|
| `tests/test_core.py` (26 tests) | **26 passed**: headline actuals; exact-retry rows injected into check-ins/history/daily give identical results; repeated admissions count once; denied/pending/internal excluded; status as-of before/after changes (R0001: interested → confirmed → cancelled → confirmed); target as-of 14/15 Mar and before any plan; no future outcomes at 5 Apr; zero denominators; walk-ins; campaign sums = festival; changed spend recomputes while baseline stays; task confirm exactly once / cancel / duplicate / status change moves no metric; analyst follow-up, refusal cases, budget what-if, missing key and failed provider; API flow |
| `scripts/crosscheck.py` | **0 mismatches** across 3 dates and 7 campaigns + walk-ins, via pandas on the original xlsx |
| `tests/e2e_ui.py` (Chromium) | **17/17 passed**: demo workflow end to end, refresh persistence, duplicate confirm, input change then same question, baseline view, trace dialog, no JS errors |
| Slide PDF | 3 pages (pdfinfo), pages rendered and inspected for clipping |
| Slide figure reconciliation | 2,399 / 2,738 / 349 all from `app/plan.py`; test asserts base = 2,050 + 0.85 × (I1+I2+I5) and budget what-if at ₹3.0L = base |
**Not verified:** deployed hosting; live LLM calls; non-Chromium browsers; mobile layout; slides opened in PowerPoint itself (rendered via LibreOffice); real-world accuracy of the planning assumptions.

## Two-minute demo script
1. Overview, set as-of **2025-04-05**: Paid Social and Creators show **change** (1.73× / 2.46× median) a week before the event; visitors show "not held yet", forecast is labelled.
2. AI analyst: "Which campaign is the bottleneck as of 5 April?" then "What about paid social?"
3. "If the budget is cut by 20%, what happens to attendance?" → 1,934 vs 2,399 base.
4. "Create a task for that" → review owner/deadline → Confirm (once). Reload; Management shows the task.
5. Management: add ₹40,000 spend to Paid Social dated 5 Apr → banner shows demo edits; ask "Compare campaigns as of 5 April" → Paid Social now ₹226 per eligible.
6. "Why did paid social cause fewer attendees?" → refuses, names the holdout needed. Also "how many sponsors signed?".

## Five likely reviewer questions
1. **Why 2,399 and not higher?** Only funded ideas count; the pilot adds nothing until its gate passes; 0.85 haircut for overlap. Stretch 2,738 needs show-up +10pp and the pilot.
2. **Is "show-up 77%" the right denominator?** Eligible = latest status confirmed (2,500); walk-ins (125) excluded from numerator and denominator.
3. **Why trust paid/creators are worse?** Observed: ₹274/₹337 per attendee, 59–60% show-up vs 77% overall. Whether they *caused* fewer attendees is not identifiable; slide 3 proposes a holdout.
4. **What if marginal cost is worse than 1.6×?** Rebalance nets +67 at 2.5× and breaks even at 3.2×; step 1 (₹35k) is a dated test with a stop rule.
5. **Is the chatbot just canned?** Answers come from tool calls on current data (change spend and the answer changes); it refuses causal and out-of-scope questions; the LLM path is optional and untested.

## Self-score against the rubric (my judgment)
Quantitative reasoning ~17/20 (every figure reproducible; planning assumptions are unvalidated and city sizing is thin). Ideas/tradeoffs ~16/20. Experimentation ~12/15 (thresholds calibrated on one event). Dashboard/management ~16/20 (no auth, single-user, no campaign-level budgets). AI utility ~14/20 (weakest: rule-based parser can miss unusual wording; LLM path untested). Ownership/communication ~4/5. Total ≈ 79/100. Fix applied for the weakest area: refusal guard, follow-up state, budget parser and failure handling were added and tested; the main remaining step is a live test of the LLM path with a key.

## Known limitations
No deployment, no recording. Windows/Mac untested. Demo edits are global (one user). Planning assumptions (1.6×, 0.85, confidences, 12%, 2,000/day) are mine. Show-up forecast default (70%) is conservative. The workbook is synthetic; no external benchmark validates its rates.
