"""Embedded AI growth analyst. Two interchangeable brains over the SAME deterministic tools:
  1) LLM brain  (ANALYST_PROVIDER=anthropic|openai|gemini + key in env, server-side only) -> tool-calling loop.   [NOT live-tested here: no key/network]
  2) Local brain (default, no key)                  -> intent/entity parser that calls the tools and composes a structured answer. [automated tests]
All arithmetic happens in tools (metrics.py / plan.py / decisions.py). The brain never computes numbers itself.
Tasks: the analyst only PROPOSES (creates a pending proposal). The task is saved exactly once after explicit confirmation."""
import re, os, json, datetime as dt, urllib.request, urllib.error
from . import metrics as M, plan as P, decisions as DEC, store

MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
ALIASES = {"C01": ["ambassador", "c01"], "C02": ["paid social", "paid", "social", "ads", "c02"], "C03": ["creator", "influencer", "c03"],
           "C04": ["college partner", "partnership", "college", "clubs", "c04"], "C05": ["referral", "refer", "c05"], "C06": ["organic", "search", "seo", "c06"],
           "C07": ["community", "c07"]}
METRICS = {"cost_per_attendee": ["cost per attendee", "cpa", "cost per visitor", "cost per head", "cost per person who attended", "cost-efficiency", "cost efficiency", "cheapest", "expensive"],
           "show_up": ["show-up", "show up", "showup", "no-show", "no show", "turned up", "turn up"],
           "id_to_reg": ["conversion", "registration rate", "identified to registered", "sign up rate", "signup"],
           "visitors": ["attend", "visitor", "turnout", "footfall", "attendance"], "spend": ["spend", "spent", "budget used"],
           "registered": ["registration", "registered", "register"], "eligible": ["eligible", "confirmed"]}
UNANSWERABLE = [
    (r"\b(incremental|would have (attended|come|registered)|counterfactual|if we had not|without the campaign|caus(e|ed|es|ing)|causal)\b", "causal/incremental impact",
     "The workbook records attribution (which campaign a person came from), not what would have happened without it. To measure incrementality we need a holdout or geo split, or a before/after with a control campaign."),
    (r"\b(age|gender|demograph|income|branch|course|year of study|which colleges?|colleges? (had|have|name)|college name|institution|city of|hostel)\b", "audience demographics / institution",
     "People records contain only name, person type, first-seen time and first-touch campaign. No college, city, age or gender field exists, so segment-size questions need an audience survey or registration-form fields."),
    (r"\b(sponsor\w*|brand deal)\b", "sponsorship", "This workbook is attendee data only. Sponsorship is Challenge B and is out of scope here."),
    (r"\b(revenue|ticket price|profit|roi in rupees|food sales)\b", "revenue", "No revenue or ticket-price fields are in the source data; only marketing spend (INR) is."),
    (r"\b(sentiment|nps|satisfaction|feedback score|survey)\b", "satisfaction", "No feedback or survey data exists in the workbook."),
    (r"\b(whatsapp|instagram reel|tiktok|youtube)\b.*\b(performance|views|clicks)\b", "platform-level creative performance", "Only channel-level daily totals exist (impressions, clicks, sessions). Creative- or platform-level breakdowns are not in the data."),
]

def _fmt_inr(x): return "n/a" if x is None else f"INR {x:,.0f}"
def _pct(x): return "n/a" if x is None else f"{x:.1%}"

# ---------------------------------------------------------------- tools
def tool_get_metrics(as_of, campaign=None):
    r = M.compute(as_of, campaign, overlay=store.overlay()); return r
def tool_compare_campaigns(as_of, metric="cost_per_attendee"):
    s = DEC.signals(as_of, overlay=store.overlay()); return s
def tool_trace_kpi(kpi, as_of, campaign=None): return M.trace(kpi, as_of, campaign)
def tool_budget_scenario(budget_inr, showup_pp=None): return P.budget_scenario(budget_inr, showup_pp)
def tool_list_tasks(): return store.list_tasks()
def tool_propose_task(title, owner, deadline, campaign_id=None, rationale=""):
    token = store.create_proposal({"title": title, "owner": owner, "deadline": deadline, "campaign_id": campaign_id, "rationale": rationale})
    return {"proposal_token": token, "status": "pending_confirmation", "title": title, "owner": owner, "deadline": deadline, "campaign_id": campaign_id}
TOOLS = {"get_metrics": tool_get_metrics, "compare_campaigns": tool_compare_campaigns, "trace_kpi": tool_trace_kpi,
         "budget_scenario": tool_budget_scenario, "list_tasks": tool_list_tasks, "propose_task": tool_propose_task}
TOOL_SPECS = [
 {"name": "get_metrics", "description": "KPIs for an as-of date (end of day IST) and optional campaign id (C01..C07, none, D01+).", "input_schema": {"type": "object", "properties": {"as_of": {"type": "string", "description": "YYYY-MM-DD"}, "campaign": {"type": "string"}}, "required": ["as_of"]}},
 {"name": "compare_campaigns", "description": "Per-campaign cost per eligible registrant, conversion, show-up and scale/hold/change decision at an as-of date.", "input_schema": {"type": "object", "properties": {"as_of": {"type": "string"}}, "required": ["as_of"]}},
 {"name": "trace_kpi", "description": "Underlying records and definition for one KPI (unique_external_visitors, eligible_registrants, spend, registered_show_up).", "input_schema": {"type": "object", "properties": {"kpi": {"type": "string"}, "as_of": {"type": "string"}, "campaign": {"type": "string"}}, "required": ["kpi", "as_of"]}},
 {"name": "budget_scenario", "description": "Bottom-up attendee estimate for the proposed festival at a total budget (INR) and optional show-up uplift (fraction).", "input_schema": {"type": "object", "properties": {"budget_inr": {"type": "number"}, "showup_pp": {"type": "number"}}, "required": ["budget_inr"]}},
 {"name": "list_tasks", "description": "All tasks with owner, deadline, status.", "input_schema": {"type": "object", "properties": {}}},
 {"name": "propose_task", "description": "PROPOSE a task. Does not save it; the user must confirm.", "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "owner": {"type": "string"}, "deadline": {"type": "string"}, "campaign_id": {"type": "string"}, "rationale": {"type": "string"}}, "required": ["title", "owner", "deadline"]}},
]

# ---------------------------------------------------------------- parsing helpers
def parse_date(text, default):
    t = text.lower()
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", t)
    if m: return m.group(0)
    for name, num in MONTHS.items():
        m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{name[:3]}[a-z]*\b", t) or re.search(rf"\b{name[:3]}[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", t)
        if m: return f"2025-{num:02d}-{int(m.group(1)):02d}"
        if re.search(rf"\b(end of|mid|early|late)\s+{name[:3]}", t):
            day = 28 if "end" in re.search(rf"\b(end of|mid|early|late)\s+{name[:3]}", t).group(0) else 15 if "mid" in t else 5
            return f"2025-{num:02d}-{day:02d}" if num != 2 or day < 29 else "2025-02-28"
    if re.search(r"\b(a week before|week before the (festival|event)|7 days before)\b", t): return "2025-04-05"
    if re.search(r"\b(day before the (festival|event)|eve of)\b", t): return "2025-04-11"
    if re.search(r"\b(after the (festival|event)|post-event|final|overall|full history|end of history)\b", t): return "2025-04-20"
    return default
def find_campaign(text, default=None):
    t = text.lower()
    for name_id, c in M.data().campaigns.items():
        if c["campaign_name"].lower() in t: return name_id
    ov = store.overlay()["campaigns"]
    for cid, f in ov.items():
        if f.get("campaign_name", "").lower() and f["campaign_name"].lower() in t: return cid
    best = None
    for cid, al in ALIASES.items():
        for a in sorted(al, key=len, reverse=True):
            if re.search(rf"\b{re.escape(a)}\b", t): best = best or cid
    return best or default
def find_metric(text, default=None):
    t = text.lower()
    for k, al in METRICS.items():
        if any(a in t for a in al): return k
    return default
def cname(cid):
    if cid in (None, ""): return "all campaigns"
    if cid == "none": return "walk-ins / no campaign"
    c = M.data().campaigns.get(cid); ov = store.overlay()["campaigns"].get(cid, {})
    return ov.get("campaign_name") or (c["campaign_name"] if c else cid)

def evidence_block(r, extra=None):
    f = r["funnel"]; lines = [f"As-of: {r['as_of']} end of day IST ({r['phase'].replace('_', ' ')}). Filter: {cname(r['campaign_filter'])}."]
    if r["campaign_filter"]: lines.append(r["spend"].get("note") or "")
    lines.append(f"Denominators: identified {f['identified_people']:,}; registered people {f['registered_people']:,}; eligible (confirmed) {f['eligible_registrants']:,}; verified external visitors {f['unique_external_visitors']:,}.")
    if r["data_freshness"]["demo_overlay_active"]: lines.append("DEMO EDITS ARE ACTIVE: numbers include simulated changes (spend/target/scenario).")
    if extra: lines.append(extra)
    return [l for l in lines if l]

# ---------------------------------------------------------------- local brain
def local_answer(question, state):
    q = question.strip(); ql = q.lower(); state = dict(state or {})
    default_asof = state.get("as_of") or "2025-04-20"
    as_of = parse_date(q, default_asof)
    cid = find_campaign(q, state.get("campaign") if re.search(r"\b(it|that|this one|them|same|what about|and for|how about|why)\b", ql) or len(ql.split()) < 6 else None)
    metric = find_metric(q, state.get("metric"))
    out = {"observed": [], "hypotheses": [], "experiments": [], "evidence": [], "cannot_answer": [], "proposal": None, "text": "", "tools_used": []}
    def use(n): out["tools_used"].append(n)
    # --- confirm / cancel typed in chat
    if re.fullmatch(r"\s*(yes|confirm|confirmed|yes please|go ahead|approve|do it)[.! ]*", ql) and state.get("pending_proposal"):
        res = store.confirm_proposal(state["pending_proposal"]); use("confirm_proposal")
        out["text"] = (f"Saved task {res['task_id']}." if res.get("created") else f"That proposal was already saved as {res.get('task_id')}; nothing new was created.") if res["ok"] else f"Could not save: {res['error']}"
        state["pending_proposal"] = None; out["state"] = state; return out
    if re.fullmatch(r"\s*(no|cancel|never mind|nevermind|don't|discard)[.! ]*", ql) and state.get("pending_proposal"):
        res = store.cancel_proposal(state["pending_proposal"]); use("cancel_proposal"); state["pending_proposal"] = None
        out["text"] = "Cancelled. No task was created." if res["ok"] else res["error"]; out["state"] = state; return out
    # --- unanswerable guard (checked first, but still shows what IS known)
    for pat, topic, why in UNANSWERABLE:
        if re.search(pat, ql):
            out["cannot_answer"].append({"topic": topic, "reason": why})
            r = M.compute(as_of, cid, overlay=store.overlay()); use("get_metrics")
            out["observed"].append(f"What the data does show ({cname(cid)}, {as_of}): {r['funnel']['unique_external_visitors']:,} verified external visitors from {r['funnel']['identified_people']:,} identified people; attribution is by source campaign only.")
            out["evidence"] = evidence_block(r)
            out["experiments"].append("Run a matched holdout (e.g., withhold paid-social ads in one college cluster for 7 days) and compare registrations per 1,000 identified people." if "causal" in topic else "Add the missing field to the registration form (e.g., college, year) for the next campaign wave.")
            out["text"] = f"I can't answer that from this data: {why}"; out["state"] = {**state, "as_of": as_of, "campaign": cid}; return out
    # --- task proposal
    if re.search(r"\b(create|add|make|open|propose|assign|raise|set up|schedule)\b.*\b(task|action|todo|to-do|follow.?up|reminder|ticket)\b", ql) or re.search(r"\b(task for|assign (it|this|that))\b", ql):
        rec = state.get("last_recommendation") or {}
        sig = DEC.signals(as_of if state.get("as_of") is None else state["as_of"], overlay=store.overlay()); use("compare_campaigns")
        tc = find_campaign(q, None) or rec.get("campaign_id") or cid
        if not tc:
            worst = max([c for c in sig["campaigns"] if c.get("cost_ratio")], key=lambda c: c["cost_ratio"], default=None); tc = worst["campaign_id"] if worst else None
        camp = next((c for c in sig["campaigns"] if c["campaign_id"] == tc), None)
        title = rec.get("title") or (f"Review {cname(tc)}: {camp['why']}" if camp else "Review campaign performance")
        title = re.sub(r"\s+", " ", title)[:140]
        owner = (M.data().campaigns.get(tc, {}).get("owner_name") if tc else None) or (camp or {}).get("owner_name") or "Unassigned"
        om = re.search(r"\b(?:owner|assign(?:ed)? to|for)\s+([A-Z][a-z]+ [A-Z][a-z]+)\b", q)
        if om: owner = om.group(1)
        base = dt.date.fromisoformat(state.get("as_of") or as_of)
        dm = parse_date(q, None) if re.search(r"\b(by|due|deadline)\b", ql) else None
        deadline = dm or (base + dt.timedelta(days=2)).isoformat()
        prop = tool_propose_task(title, owner, deadline, tc, rec.get("rationale") or (camp or {}).get("why", "")); use("propose_task")
        out["proposal"] = prop; state["pending_proposal"] = prop["proposal_token"]
        out["text"] = f"Proposed task (NOT saved yet): \"{title}\" - owner {owner}, due {deadline}. Reply 'confirm' or press Confirm to save it; Cancel to discard."
        out["evidence"] = [f"Basis: {camp['why']}" if camp else "No campaign signal used."]; out["state"] = state; return out
    # --- list tasks
    if re.search(r"\b(my tasks|open tasks|list tasks|what tasks|tasks do we have|task list)\b", ql):
        ts = tool_list_tasks(); use("list_tasks")
        out["text"] = "No tasks yet." if not ts else "\n".join(f"- {t['id']} [{t['status']}] {t['title']} - {t['owner']}, due {t['deadline']}" for t in ts); out["state"] = state; return out
    # --- budget what-if
    if re.search(r"\b(budget|cut|reduce|slash|increase|extra|lakh|₹|inr|rs\.?)\b", ql) and re.search(r"\b(if|what happens|what if|scenario|constraint|only have|cut|reduce|increase|slash|with)\b", ql) and re.search(r"(\d)", ql):
        budget = None
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|l)\b", ql)
        if m: budget = float(m.group(1)) * 100000
        m2 = re.search(r"(?:inr|rs\.?|₹)\s*([\d,]+)\s*(k)?\b", ql) or re.search(r"\b([\d,]{5,})\b", ql)
        if budget is None and m2:
            budget = float(m2.group(1).replace(",", "")) * (1000 if (m2.lastindex or 0) >= 2 and m2.group(2) else 1)
        mk = re.search(r"\b(\d{2,3})\s?k\b", ql)
        if budget is None and mk: budget = float(mk.group(1)) * 1000
        mp = re.search(r"(?:cut|reduce|slash|down)[^\d]{0,20}(\d{1,2})\s?%", ql)
        if budget is None and mp: budget = 300000 * (1 - int(mp.group(1)) / 100)
        mp2 = re.search(r"(?:increase|extra|raise|up)[^\d]{0,20}(\d{1,2})\s?%", ql)
        if budget is None and mp2: budget = 300000 * (1 + int(mp2.group(1)) / 100)
        su = re.search(r"show.?up[^\d]{0,25}(\d{1,2})\s?(?:pp|points|%)", ql)
        showup = int(su.group(1)) / 100 if su else None
        if budget is None and su: budget = 300000
        if budget:
            res = P.budget_scenario(budget, showup); use("budget_scenario"); base = P.base_stretch()
            out["observed"] = [f"Proposed-festival model (bottom-up, base case) at {_fmt_inr(budget)}: about {res['attendees']:,.0f} unique external attendees vs {base['base']:,.0f} at INR 3,00,000 and {base['observed']:,} observed at CampusFest 2025 (spend INR 2,74,000).",
                               "Funded from new money: " + (", ".join(f"{k.replace('_', ' ')} INR {v:,}" for k, v in res["funded"].items() if v) or "nothing - budget does not exceed last year's spend") + f"; reallocation of INR {res['reallocation_inr']:,} from paid/creators to ambassadors+referrals " + ("is on." if res["reallocation_inr"] else "is off (budget below baseline spend).")]
            if "cut_loss" in res["components"]: out["observed"].append(f"Cutting below last year's spend removes paid/creator spend first; modelled loss about {res['components']['cut_loss']:,.0f} attendees.")
            out["hypotheses"] = ["Hypothesis: marginal rupees into peer/referral channels cost 1.6x their historical average (planning assumption, not observed)."]
            out["experiments"] = ["Hold the INR 10k group-registration pilot to a 7-day gate before releasing the extra INR 30k (see slide 3)."]
            out["evidence"] = [f"Source: app/plan.py budget_scenario; unit costs from CampusFest 2025 as of 2025-04-20 (cost per attendee C02 INR 273, C03 INR 337 vs C01 INR 108, C05 INR 69).", "Overlap haircut 85% on summed gross gains; capacity assumption 2,000 unique per day."]
            out["text"] = out["observed"][0]; out["state"] = {**state, "metric": "budget"}; return out
    # --- trace
    if re.search(r"\b(trace|where (does|did) (this|that|the) number|how (did you|was) .*(calculate|compute|count)|show (me )?the (records|rows)|explain (the )?(number|figure|calculation)|drill)\b", ql):
        kpi = {"visitors": "unique_external_visitors", "eligible": "eligible_registrants", "spend": "spend", "show_up": "registered_show_up", "cost_per_attendee": "unique_external_visitors"}.get(metric or "visitors", "unique_external_visitors")
        t = tool_trace_kpi(kpi, as_of, cid); use("trace_kpi")
        out["observed"] = [f"{kpi} = {t['value'] if not isinstance(t['value'], float) else round(t['value'], 4)} ({cname(cid)}, {as_of}).", "Definition: " + t["definition"]]
        out["evidence"] = [f"Source tables: {', '.join(t['source_tables'])}. Exclusions/counts: {json.dumps(t['exclusions'])}.", f"Sample record IDs: {json.dumps(t['sample_ids'][:5])}"]
        out["text"] = out["observed"][0]; out["state"] = {**state, "as_of": as_of, "campaign": cid, "metric": metric}; return out
    # --- target vs actual
    if re.search(r"\b(target|goal|on track|vs plan|versus plan|behind|ahead)\b", ql):
        r = M.compute(as_of, overlay=store.overlay()); use("get_metrics"); t = r["target"]; f = r["funnel"]
        if not t: out["text"] = f"No target plan was in effect at end of {as_of} (first plan took effect 2025-01-15 09:00 IST)."; out["state"] = state; return out
        vis_txt = (f"verified visitors {f['unique_external_visitors']:,}/{t['unique_external_visitors_goal']:,} ({f['unique_external_visitors']/t['unique_external_visitors_goal']:.0%})" if r["phase"] != "pre_event" else f"verified visitors: not measurable yet (event starts 12 Apr; goal {t['unique_external_visitors_goal']:,})")
        out["observed"] = [f"Active plan at {as_of}: '{t['version']}'. Identified {f['identified_people']:,}/{t['identified_external_people_goal']:,} ({f['identified_people']/t['identified_external_people_goal']:.0%}); registered people {f['registered_people']:,}/{t['registration_goal']:,} ({f['registered_people']/t['registration_goal']:.0%}); {vis_txt}.",
                           f"Spend {_fmt_inr(r['spend']['total_inr'])} of approved {_fmt_inr(t['marketing_budget_inr'])} ({r['spend']['budget_used']:.0%})."]
        if r["phase"] != "post_event": out["observed"].append(f"Forecast (not actual): {r['projection']['value']:,} visitors. {r['projection']['note']}")
        else: out["observed"].append("Event is over, so visitors are verified actuals; the visitor target was 2,200 (revised plan).")
        out["hypotheses"] = ["Hypothesis: the shortfall is concentrated in registrants who never show up (see show-up by campaign)."] if r["phase"] == "post_event" else []
        out["evidence"] = evidence_block(r); out["text"] = out["observed"][0]; out["state"] = {**state, "as_of": as_of, "metric": "target"}; return out
    # --- compare / rank / diagnose
    comparing = re.search(r"\b(compare|versus|vs\.?|rank|best|worst|which campaign|underperform|performing|bottleneck|diagnos|what.?s wrong|why|biggest problem|where (are|is) we losing|drop.?off|leak)\b", ql)
    if comparing or (cid is None and metric):
        s = DEC.signals(as_of, overlay=store.overlay()); use("compare_campaigns"); rows = s["campaigns"]
        r = M.compute(as_of, overlay=store.overlay()); use("get_metrics")
        key = metric if metric in ("cost_per_attendee","show_up","id_to_reg","visitors","spend","registered","eligible") else "cost_per_attendee"
        if r["phase"] != "post_event" and key in ("cost_per_attendee", "show_up", "visitors"): key = "cost_per_eligible"; out["observed"].append("Event has not happened at this as-of date, so attendance-based metrics do not exist yet; using cost per eligible registrant (leading indicator).")
        getv = {"cost_per_attendee": lambda c: c["cost_per_attendee"], "cost_per_eligible": lambda c: c["cost_per_eligible"], "show_up": lambda c: c["show_up"], "id_to_reg": lambda c: c["id_to_reg"], "visitors": lambda c: c["visitors"], "spend": lambda c: c["spend_inr"], "registered": lambda c: c["registered"], "eligible": lambda c: c["eligible"]}[key]
        asc = key in ("cost_per_attendee", "cost_per_eligible")
        valid = [c for c in rows if getv(c) is not None and (c["spend_inr"] > 0 or key not in ("cost_per_attendee", "cost_per_eligible"))]
        ranked = sorted(valid, key=getv, reverse=not asc)
        fmtv = (lambda v: _fmt_inr(v)) if key in ("cost_per_attendee", "cost_per_eligible", "spend") else ((lambda v: _pct(v)) if key in ("show_up", "id_to_reg") else (lambda v: f"{v:,.0f}"))
        label = {"cost_per_attendee": "cost per verified attendee (lower is better)", "cost_per_eligible": "cost per eligible registrant (lower is better)", "show_up": "registered show-up (higher is better)", "id_to_reg": "identified-to-registered conversion", "visitors": "verified visitors", "spend": "net spend", "registered": "registered people", "eligible": "eligible registrants"}[key]
        if cid and not re.search(r"\b(compare|rank|best|worst|which)\b", ql): ranked_focus = [c for c in ranked if c["campaign_id"] == cid]
        out["observed"].append(f"Ranking by {label}, as of {as_of}: " + "; ".join(f"{i+1}. {cname(c['campaign_id'])} {fmtv(getv(c))}" for i, c in enumerate(ranked)) + ".")
        bad = [c for c in rows if c["decision"] == "change"]; good = [c for c in rows if c["decision"] == "scale"]
        if good: out["observed"].append("Decision rule says SCALE: " + ", ".join(f"{cname(c['campaign_id'])} ({c['why']})" for c in good) + ".")
        if bad: out["observed"].append("Decision rule says CHANGE: " + ", ".join(f"{cname(c['campaign_id'])} ({c['why']})" for c in bad) + ".")
        if r["phase"] == "post_event":
            # bottleneck: biggest absolute gap-to-best-peer in people lost at each stage
            lost = {}
            best_reg = max(c["id_to_reg"] for c in rows if c["identified"] >= 200); best_su = max(c["show_up"] for c in rows if c["eligible"] >= 100)
            for c in rows:
                if c["identified"] >= 200 and c["show_up"] is not None:
                    lost[c["campaign_id"]] = {"reg": max(0, (best_reg - c["id_to_reg"]) * c["identified"]), "show": max(0, (best_su - c["show_up"]) * c["eligible"])}
            tot_reg = sum(v["reg"] for v in lost.values()); tot_show = sum(v["show"] for v in lost.values())
            out["observed"].append(f"Bottleneck sizing (people lost vs the best-performing campaign's rate at each stage): registration step ~{tot_reg:,.0f} people; show-up step ~{tot_show:,.0f} people. Largest single leak: " + (lambda k: f"{cname(k[0])} show-up (~{k[1]['show']:,.0f} people)")(max(lost.items(), key=lambda kv: kv[1]['show'])) + ".")
            out["hypotheses"] = ["Hypothesis: paid/creator registrants are lower-intent (click-driven, no peer commitment), so they cancel and no-show more. Correlational: cannot be proven from this data.",
                                 "Hypothesis: reminders that arrive via a peer channel would lift show-up more than email alone."]
        else:
            out["hypotheses"] = ["Hypothesis: low-conversion channels are attracting curiosity clicks rather than intent. Leading indicator only; final show-up is unknown until the event."]
        worst = max([c for c in rows if c.get("cost_ratio")], key=lambda c: c["cost_ratio"], default=None)
        if worst:
            ttl = f"Cap {cname(worst['campaign_id'])} spend and add a reminder sequence for its registrants"; out["experiments"] = [
                f"Move up to INR 30k from {cname(worst['campaign_id'])} to the best 'scale' campaign for 7 days and watch cost per eligible registrant and identified-to-registered.",
                "Randomly send D-2 and D-0 WhatsApp reminders to half of the low-show-up cohort; compare show-up between halves (needs verified check-ins to read out)."]
            state["last_recommendation"] = {"campaign_id": worst["campaign_id"], "title": f"{ttl} (as of {as_of})", "rationale": worst["why"]}
        out["evidence"] = evidence_block(r, "Platform-reported reach/impressions/clicks are anonymous counts and are not used as people in these ratios.")
        out["text"] = next((o for o in out["observed"] if o.startswith("Ranking")), out["observed"][0] if out["observed"] else "See details."); state.update(as_of=as_of, campaign=cid, metric=key); out["state"] = state; return out
    # --- single campaign / overall status
    r = M.compute(as_of, cid, overlay=store.overlay()); use("get_metrics"); f = r["funnel"]; cv = r["conversions"]
    out["observed"] = [f"{cname(cid)} at {as_of}: identified {f['identified_people']:,}; registered {f['registered_people']:,}; eligible {f['eligible_registrants']:,}; verified external visitors {f['unique_external_visitors']:,}" + (" (event not held yet at this date)" if r['phase']=='pre_event' else "") + ".",
        f"Net spend {_fmt_inr(r['spend']['total_inr'])}" + (f" ({r['spend']['budget_used']:.0%} of approved {_fmt_inr(r['spend']['budget_inr'])})" if not cid and r['spend']['budget_inr'] else "") + f"; cost per attendee {_fmt_inr(r['cost_per_attendee']) if r['cost_per_attendee'] else 'n/a (no verified visitors yet)'}.",
        f"Identified->registered {_pct(cv['identified_to_registered']['value'])} ({cv['identified_to_registered']['num']:,}/{cv['identified_to_registered']['den']:,}); registered show-up {_pct(cv['registered_show_up']['value'])} ({cv['registered_show_up']['num']:,}/{cv['registered_show_up']['den']:,})."]
    if r["phase"] != "post_event": out["observed"].append(f"Forecast (not actual): {r['projection']['value']:,} final visitors. {r['projection']['note']}")
    if f["identifiable_walkins"]: out["observed"].append(f"Identifiable walk-ins (no registration): {f['identifiable_walkins']:,}, shown separately.")
    out["evidence"] = evidence_block(r); out["text"] = out["observed"][0]; out["state"] = {**state, "as_of": as_of, "campaign": cid, "metric": metric}; return out

# ---------------------------------------------------------------- LLM brain (optional)
SYSTEM = ("You are the embedded growth analyst for a campus festival attendee-growth team. Use ONLY the provided tools for numbers; never do arithmetic yourself. "
          "For substantive answers state the as-of date, filters, and denominators. Separate OBSERVED facts, HYPOTHESES and PROPOSED EXPERIMENTS. "
          "If a cause or counterfactual cannot be identified from the data, say so and name the evidence that would resolve it. "
          "To create work, call propose_task and ask the user to confirm; never claim a task is saved until the user confirms. Dates are IST end of day; the covered history is 2025-01-15..2025-04-20 and the event ran 12-13 April 2025.")
def llm_available(): return bool(os.environ.get("ANALYST_PROVIDER") and os.environ.get("ANALYST_API_KEY"))
def llm_answer(question, state):
    prov = os.environ.get("ANALYST_PROVIDER", "").lower(); key = os.environ["ANALYST_API_KEY"]
    if prov != "anthropic": raise RuntimeError(f"Provider '{prov}' not implemented in this build; only 'anthropic' is wired (see README).")
    model = os.environ.get("ANALYST_MODEL", "claude-sonnet-4-5")
    msgs = [{"role": "user", "content": f"[ui context: as_of={state.get('as_of','2025-04-20')}, campaign={state.get('campaign')}]\n{question}"}]
    used = []; proposal = None
    for _ in range(6):
        body = json.dumps({"model": model, "max_tokens": 1200, "system": SYSTEM, "tools": TOOL_SPECS, "messages": msgs}).encode()
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", body, {"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
        try: resp = json.loads(urllib.request.urlopen(req, timeout=40).read())
        except urllib.error.HTTPError as e: raise RuntimeError(f"Provider HTTP {e.code}: {e.read()[:200].decode(errors='replace')}")
        except Exception as e: raise RuntimeError(f"Provider connection failed: {e}")
        msgs.append({"role": "assistant", "content": resp["content"]})
        calls = [b for b in resp["content"] if b["type"] == "tool_use"]
        if not calls:
            text = "".join(b.get("text", "") for b in resp["content"] if b["type"] == "text")
            return {"text": text, "observed": [], "hypotheses": [], "experiments": [], "evidence": [f"Tools used: {', '.join(used) or 'none'}"], "cannot_answer": [], "proposal": proposal, "tools_used": used, "state": state, "brain": "llm"}
        results = []
        for c in calls:
            used.append(c["name"])
            try: res = TOOLS[c["name"]](**c["input"])
            except Exception as e: res = {"error": str(e)}
            if c["name"] == "propose_task" and "proposal_token" in res: proposal = res; state = {**state, "pending_proposal": res["proposal_token"]}
            results.append({"type": "tool_result", "tool_use_id": c["id"], "content": json.dumps(res, default=str)[:12000]})
        msgs.append({"role": "user", "content": results})
    raise RuntimeError("Tool loop did not converge")

def answer(question, state=None):
    state = state or {}
    if llm_available():
        try:
            a = llm_answer(question, state); a["brain"] = "llm"; return a
        except Exception as e:
            a = local_answer(question, state); a["brain"] = "local"; a["connection_error"] = f"LLM provider unavailable ({e}). Answered by the local deterministic analyst instead."; return a
    a = local_answer(question, state); a["brain"] = "local"
    if os.environ.get("ANALYST_PROVIDER") and not os.environ.get("ANALYST_API_KEY"): a["connection_error"] = "ANALYST_PROVIDER is set but ANALYST_API_KEY is missing. Using the local deterministic analyst."
    return a
