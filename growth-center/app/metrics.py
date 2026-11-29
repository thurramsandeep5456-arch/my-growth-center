"""Single metrics layer shared by the dashboard API and the AI analyst. Stdlib only.
All timestamps in the source carry +05:30; we strip the offset and compare naive IST datetimes.
An 'as_of' date means END of that day in Asia/Kolkata (23:59:59.999999)."""
import csv, pathlib, datetime as dt, functools

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed"
DAY = dt.timedelta(days=1)

def _ts(s):
    if not s: return None
    s = s.replace("+05:30", "")
    return dt.datetime.fromisoformat(s) if "T" in s else dt.datetime.fromisoformat(s + "T00:00:00")

def _read(name):
    with open(SEED / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def cutoff(as_of):
    """End of selected day, IST."""
    d = dt.date.fromisoformat(as_of)
    return dt.datetime.combine(d, dt.time(23, 59, 59, 999999))

class Data:
    """Immutable historical baseline (already deduplicated by scripts/import_data.py).
    Re-dedupes defensively so a raw CSV with retries still gives the same numbers."""
    def __init__(self, seed_dir=None):
        global SEED
        if seed_dir: SEED = pathlib.Path(seed_dir)
        self.event = _read("event")[0]
        self.event_start = _ts(self.event["event_starts_at"]); self.event_end = _ts(self.event["event_ends_at"])
        self.targets = sorted(({**t, "effective_at": _ts(t["effective_at"])} for t in _read("targets")), key=lambda t: t["effective_at"])
        self.campaigns = {c["campaign_id"]: c for c in _read("campaigns")}
        self.daily = list({r["activity_id"]: r for r in _read("daily")}.values())
        self.people = {p["person_id"]: p for p in _read("people")}
        self.interactions = list({r["interaction_id"]: r for r in _read("interactions")}.values())
        self.registrations = {r["registration_id"]: r for r in _read("registrations")}
        hist = list({r["history_id"]: r for r in _read("history")}.values())
        self.history = {}
        for r in hist: self.history.setdefault(r["registration_id"], []).append((_ts(r["effective_at"]), r["status"], r["history_id"]))
        for v in self.history.values(): v.sort()
        self.checkins = list({r["event_id"]: r for r in _read("checkins")}.values())
        for p in self.people.values(): p["_seen"] = _ts(p["first_seen_at"])
        for r in self.registrations.values(): r["_at"] = _ts(r["registered_at"])
        for r in self.checkins: r["_at"] = _ts(r["occurred_at"])
        self.reg_by_person = {}
        for r in self.registrations.values(): self.reg_by_person.setdefault(r["person_id"], []).append(r)
        # attribution: registration source if registered, else fixed first-touch campaign, else None (walk-in)
        self.attr = {}
        for pid, p in self.people.items():
            regs = self.reg_by_person.get(pid)
            self.attr[pid] = (regs[0]["campaign_id"] if regs else None) or p["first_campaign_id"] or None
        self.import_report = {}
        rp = SEED / "import_report.json"
        if rp.exists():
            import json; self.import_report = json.loads(rp.read_text())

    # ---- helpers -------------------------------------------------------
    def status_at(self, reg_id, cut):
        last = None
        for at, st, _h in self.history.get(reg_id, []):
            if at <= cut: last = st
            else: break
        return last

    def target_at(self, cut):
        act = None
        for t in self.targets:
            if t["effective_at"] <= cut: act = t
        return act

_DATA = None
def data():
    global _DATA
    if _DATA is None: _DATA = Data()
    return _DATA
def reset_data(seed_dir=None):
    global _DATA
    _DATA = Data(seed_dir)
    return _DATA

# ---- the metrics function --------------------------------------------------
def compute(as_of, campaign=None, overlay=None, show_up_assumption=None, walkin_assumption=None, include_overlay=True):
    """Returns every KPI for one as-of date and optional campaign filter.
    overlay (dict) = demo edits: {'spend': [{campaign_id,date,amount_inr,note}], 'target': {...}|None,
                                  'campaigns': {id: {...}}, 'scenario': {'show_up':..,'walkin':..}}"""
    D = data(); cut = cutoff(as_of)
    ov = overlay if (overlay and include_overlay) else {"spend": [], "target": None, "campaigns": {}, "scenario": {}}
    sc = ov.get("scenario") or {}
    show_up_a = show_up_assumption if show_up_assumption is not None else sc.get("show_up", 0.70)
    walk_a = walkin_assumption if walkin_assumption is not None else sc.get("walkin", 0)
    def in_c(pid):
        if not campaign: return True
        return (D.attr.get(pid) or "none") == campaign
    ext = {pid for pid, p in D.people.items() if p["person_type"] == "external"}
    # --- identified external people (first seen on/before cutoff)
    ident = {pid for pid in ext if D.people[pid]["_seen"] <= cut and in_c(pid)}
    # --- registrations
    reg_rows = [r for r in D.registrations.values() if r["_at"] <= cut and r["person_id"] in ext and in_c(r["person_id"])]
    reg_people = {r["person_id"] for r in reg_rows}
    status_counts = {}
    eligible = set()
    for r in reg_rows:
        st = D.status_at(r["registration_id"], cut) or "none"
        status_counts[st] = status_counts.get(st, 0) + 1
        if st == "confirmed": eligible.add(r["person_id"])
    # --- verified external attendance in event window
    visitors, excl = set(), {"internal_staff_test": 0, "denied": 0, "pending_or_unverified": 0, "outside_event_window": 0, "after_as_of": 0}
    adm_rows = 0; per_day = {}
    for c in D.checkins:
        if c["_at"] > cut: excl["after_as_of"] += 1; continue
        pid = c["person_id"]
        if pid not in ext:
            if c["result"] == "admitted": excl["internal_staff_test"] += 1
            continue
        if not in_c(pid): continue
        if c["result"] == "denied": excl["denied"] += 1; continue
        if not (c["result"] == "admitted" and c["verification"] == "verified"): excl["pending_or_unverified"] += 1; continue
        if not (D.event_start <= c["_at"] <= D.event_end): excl["outside_event_window"] += 1; continue
        adm_rows += 1; visitors.add(pid); per_day.setdefault(c["_at"].date().isoformat(), set()).add(pid)
    walkins = {pid for pid in visitors if not D.reg_by_person.get(pid)}
    reg_showup_set = eligible & visitors
    # --- platform-reported (anonymous) -- NEVER mixed with identified people
    daily = [r for r in D.daily if r["activity_date"] <= as_of and (not campaign or r["campaign_id"] == campaign)]
    plat = {k: sum(int(r[k]) for r in daily) for k in ("impressions", "clicks", "reported_reach", "landing_page_sessions", "registration_starts")}
    spend_base = sum(int(r["marketing_spend_inr"]) for r in daily)
    spend_demo = sum(int(e["amount_inr"]) for e in ov["spend"] if e["date"] <= as_of and (not campaign or e["campaign_id"] == campaign))
    spend = spend_base + spend_demo
    # --- target/budget (latest eligible full state at cutoff, or demo override)
    tgt = D.target_at(cut); tgt_src = tgt["target_version"] if tgt else None
    tview = None
    if tgt: tview = {k: int(tgt[k]) for k in ("identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr")}; tview["version"] = tgt["target_version"]; tview["effective_at"] = tgt["effective_at"].isoformat()
    if ov.get("target"):
        base = tview or {}; tview = {**base, **{k: int(v) for k, v in ov["target"].items() if k in ("identified_external_people_goal","registration_goal","unique_external_visitors_goal","marketing_budget_inr")}}
        tview["version"] = "DEMO OVERRIDE on " + (tgt_src or "no plan"); tview["is_demo"] = True
    budget = tview["marketing_budget_inr"] if tview else None
    scope_budget_note = "Targets and budget are festival-wide; not split by campaign." if campaign else None
    # --- ratios with explicit denominators
    def ratio(n, d): return {"value": (n / d) if d else None, "num": n, "den": d, "note": None if d else "zero denominator"}
    funnel = {
        "identified_people": len(ident), "registration_records": len(reg_rows), "registered_people": len(reg_people),
        "eligible_registrants": len(eligible), "unique_external_visitors": len(visitors),
        "registered_showups": len(reg_showup_set), "identifiable_walkins": len(walkins),
        "visitors_per_day": {k: len(v) for k, v in sorted(per_day.items())}, "status_counts": status_counts,
    }
    conv = {
        "identified_to_registered": ratio(len(reg_people & ident), len(ident)),
        "registered_to_eligible": ratio(len(eligible), len(reg_people)),
        "registered_show_up": ratio(len(reg_showup_set), len(eligible)),
        "identified_to_visitor": ratio(len(visitors & ident), len(ident)),
        "platform_click_to_session": ratio(plat["landing_page_sessions"], plat["clicks"]),
    }
    phase = "pre_event" if cut < D.event_start else ("event_in_progress" if cut < D.event_end else "post_event")
    if phase == "pre_event":
        for k in ("registered_show_up", "identified_to_visitor"):
            conv[k] = {"value": None, "num": conv[k]["num"], "den": conv[k]["den"], "note": "event not held yet at this as-of date"}
    # --- projection (clearly labelled forecast)
    proj = {"phase": phase}
    if phase == "post_event":
        proj.update(value=len(visitors), kind="actual", note="Event finished; verified attendance is final for the covered records.")
    else:
        run = _eligible_runrate(D, cut, campaign, in_c, ext)
        days_left = max(0, (D.event_start.date() - cut.date()).days)
        el_final = len(eligible) + run * days_left
        remaining_expect = 0 if phase == "pre_event" else None
        if phase == "pre_event":
            val = el_final * show_up_a + walk_a
            proj.update(value=round(val), kind="forecast", eligible_now=len(eligible), eligible_runrate_per_day=round(run, 1), days_to_event=days_left,
                        eligible_at_event=round(el_final), show_up_assumption=show_up_a, walkin_assumption=walk_a,
                        note=f"FORECAST = (eligible now + {run:.1f}/day x {days_left} days) x {show_up_a:.0%} assumed show-up + {walk_a} walk-ins. Show-up is a planning assumption (no earlier event in this workbook).")
        else:
            val = len(visitors) + max(0, len(eligible) - len(reg_showup_set)) * show_up_a * 0.5
            proj.update(value=round(val), kind="forecast_partial", note="Event in progress: verified visitors so far plus a rough allowance for remaining eligible registrants. Treat as indicative.")
    # --- campaign table
    cmap = {**D.campaigns}
    for cid, c in ov["campaigns"].items():
        if cid not in cmap: cmap[cid] = {"campaign_id": cid, "campaign_name": c.get("campaign_name", cid), "channel": c.get("channel", ""), "owner_name": c.get("owner_name", ""), "_new": True}
    rows = []
    if not campaign:
        for cid in list(cmap) + ["none"]:
            sub = compute(as_of, cid, overlay, show_up_a, walk_a, include_overlay) if cid != "none" or True else None
            c = cmap.get(cid, {"campaign_name": "No campaign (walk-ins)", "channel": "n/a", "owner_name": ""})
            f = sub["funnel"]; sp = sub["spend"]["total_inr"]
            ov_meta = ov["campaigns"].get(cid, {})
            rows.append({"campaign_id": cid, "campaign_name": ov_meta.get("campaign_name", c["campaign_name"]), "channel": ov_meta.get("channel", c.get("channel", "")),
                "owner_name": ov_meta.get("owner_name", c.get("owner_name", "")), "status": ov_meta.get("status", "active" if cid != "none" else ""), "is_demo_record": bool(ov_meta) or c.get("_new", False),
                "identified": f["identified_people"], "registered": f["registered_people"], "eligible": f["eligible_registrants"], "visitors": f["unique_external_visitors"],
                "spend_inr": sp, "cost_per_attendee": (sp / f["unique_external_visitors"]) if f["unique_external_visitors"] else None,
                "cost_per_identified": (sp / f["identified_people"]) if f["identified_people"] else None,
                "id_to_reg": sub["conversions"]["identified_to_registered"]["value"], "show_up": sub["conversions"]["registered_show_up"]["value"],
                "share_of_spend": None, "share_of_visitors": None, "platform": sub["platform_reported"]})
        ts = sum(r["spend_inr"] for r in rows); tv = sum(r["visitors"] for r in rows)
        for r in rows:
            r["share_of_spend"] = r["spend_inr"] / ts if ts else None
            r["share_of_visitors"] = r["visitors"] / tv if tv else None
    return {
        "as_of": as_of, "cutoff_ist": cut.isoformat(), "timezone": "Asia/Kolkata", "campaign_filter": campaign, "phase": phase,
        "event": {"name": D.event["event_name"], "starts": D.event_start.isoformat(), "ends": D.event_end.isoformat(), "is_fictional": True},
        "funnel": funnel, "conversions": conv, "platform_reported": plat,
        "spend": {"baseline_inr": spend_base, "demo_adjustments_inr": spend_demo, "total_inr": spend, "budget_inr": budget, "budget_used": (spend / budget) if budget else None, "note": scope_budget_note},
        "cost_per_attendee": (spend / len(visitors)) if visitors else None,
        "cost_per_identified": (spend / len(ident)) if ident else None,
        "target": tview, "projection": proj, "campaigns": rows,
        "attribution_note": "Attribution = registration source campaign, else fixed first-touch campaign; walk-ins have none. Attribution is a source relationship, not proof of incremental impact.",
        "data_freshness": {"history_covers": [D.event["history_start"], D.event["history_end"]], "demo_overlay_active": bool(include_overlay and overlay and (overlay.get("spend") or overlay.get("target") or overlay.get("scenario") or overlay.get("campaigns")))},
        "visitor_exclusions": excl,
    }

def _eligible_runrate(D, cut, campaign, in_c, ext, window=14):
    def n_el(c):
        s = set()
        for r in D.registrations.values():
            if r["_at"] <= c and r["person_id"] in ext and in_c(r["person_id"]) and D.status_at(r["registration_id"], c) == "confirmed": s.add(r["person_id"])
        return len(s)
    now = n_el(cut); then = n_el(cut - window * DAY)
    return max(0.0, (now - then) / window)

def trace(kpi, as_of, campaign=None, limit=25):
    """Underlying records / calculation for one KPI so a reviewer can verify a surprising number."""
    D = data(); cut = cutoff(as_of); res = compute(as_of, campaign, include_overlay=False)
    ext = {pid for pid, p in D.people.items() if p["person_type"] == "external"}
    def c_ok(pid): return (not campaign) or (D.attr.get(pid) or "none") == campaign
    out = {"kpi": kpi, "as_of": as_of, "campaign": campaign, "source_tables": [], "definition": "", "value": None, "sample_ids": [], "exclusions": {}}
    if kpi == "unique_external_visitors":
        rows = [c for c in D.checkins if c["_at"] <= cut and c["person_id"] in ext and c_ok(c["person_id"]) and c["result"] == "admitted" and c["verification"] == "verified" and D.event_start <= c["_at"] <= D.event_end]
        ids = sorted({c["person_id"] for c in rows})
        out.update(value=len(ids), definition="Distinct person_id (person_type=external) with >=1 check-in where result=admitted AND verification=verified, occurred_at inside event window, on/before as-of. Multiple attempts/both days count once. Import-retry duplicates (same event_id) removed first.",
                   source_tables=["Check-ins", "People"], sample_ids=[{"person_id": i, "admission_events": [c["event_id"] for c in rows if c["person_id"] == i]} for i in ids[:limit]],
                   exclusions={**res["visitor_exclusions"], "qualifying_admission_rows": len(rows), "distinct_people": len(ids), "rows_per_person_max": max([sum(1 for c in rows if c["person_id"] == i) for i in ids[:200]] or [0])})
    elif kpi == "eligible_registrants":
        ids = sorted({r["person_id"] for r in D.registrations.values() if r["_at"] <= cut and r["person_id"] in ext and c_ok(r["person_id"]) and D.status_at(r["registration_id"], cut) == "confirmed"})
        out.update(value=len(ids), definition="External people whose registration's latest history version effective at or before end of as-of day has status=confirmed (interested/waitlisted/cancelled are not eligible).",
                   source_tables=["Registrations", "Registration History"], sample_ids=ids[:limit], exclusions=res["funnel"]["status_counts"])
    elif kpi == "spend":
        rows = [r for r in D.daily if r["activity_date"] <= as_of and (not campaign or r["campaign_id"] == campaign)]
        neg = [{"activity_id": r["activity_id"], "date": r["activity_date"], "amount": int(r["marketing_spend_inr"])} for r in rows if int(r["marketing_spend_inr"]) < 0]
        out.update(value=sum(int(r["marketing_spend_inr"]) for r in rows), definition="Sum of net posted marketing_spend_inr (debits minus credits) with activity_date on/before as-of; duplicate activity_ids removed.",
                   source_tables=["Daily Marketing"], sample_ids=neg, exclusions={"rows_summed": len(rows), "credit_rows_included": len(neg)})
    elif kpi == "registered_show_up":
        c = res["conversions"]["registered_show_up"]
        out.update(value=c["value"], definition="eligible registrants who are also verified external visitors / eligible registrants (cohort intersection; walk-ins excluded from numerator and denominator).",
                   source_tables=["Registration History", "Check-ins"], exclusions={"numerator": c["num"], "denominator": c["den"], "identifiable_walkins_separate": res["funnel"]["identifiable_walkins"]})
    else:
        out["error"] = "Unknown KPI. Try: unique_external_visitors, eligible_registrants, spend, registered_show_up."
    return out
