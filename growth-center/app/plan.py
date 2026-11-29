"""Planning model for the PROPOSED festival (Bengaluru). Inputs = observed CampusFest 2025 unit economics (historical)
+ labelled planning assumptions. One source of truth for slides, README and the app's scenario tool. Stdlib only."""
from . import metrics as M

ASSUMPTIONS = {
    "budget_inr": 300000,               # = latest approved CampusFest budget, reused as planning budget (assumption)
    "marginal_cost_multiplier": 1.6,    # extra rupees into a channel buy attendees at 1.6x its historical average cost (assumption: diminishing returns)
    "overlap_haircut": 0.85,            # net = 85% of summed gross initiative gains (assumption: overlap between initiatives)
    "showup_uplift_pp_base": 0.05, "showup_uplift_pp_stretch": 0.10,
    "recover_rate_base": 0.12,          # share of non-registered, non-opted-out identified people recovered (assumption)
    "walkin_base": 125, "walkin_stretch": 250,
    "venue_capacity_per_day": 2000,     # unique people/day (assumption; workbook has no capacity field)
    "day1_share": None,                 # filled from history
}
SEG_A = ["C01", "C04", "C05", "C06", "C07"]   # peer / community / organic networks
SEG_B = ["C02", "C03"]                        # paid social + creators

def history(as_of="2025-04-20"):
    r = M.compute(as_of, include_overlay=False)
    rows = {c["campaign_id"]: c for c in r["campaigns"]}
    def seg(ids):
        s = {k: sum(rows[i][k] for i in ids) for k in ("identified", "registered", "eligible", "visitors", "spend_inr")}
        s["showups"] = sum(M.compute(as_of, i, include_overlay=False)["funnel"]["registered_showups"] for i in ids)
        s["cost_per_identified"] = s["spend_inr"] / s["identified"]; s["id_to_visit"] = s["visitors"] / s["identified"]
        s["id_to_reg"] = s["registered"] / s["identified"]; s["reg_to_elig"] = s["eligible"] / s["registered"]; s["show_up"] = s["showups"] / s["eligible"]
        s["cpa"] = s["spend_inr"] / s["visitors"]; return s
    a, b = seg(SEG_A), seg(SEG_B)
    f = r["funnel"]; days = f["visitors_per_day"]
    return {"A": a, "B": b, "walkins": f["identifiable_walkins"], "visitors": f["unique_external_visitors"], "spend": r["spend"]["total_inr"],
            "eligible": f["eligible_registrants"], "registered": f["registered_people"], "showups": f["registered_showups"],
            "identified_campaign": f["identified_people"] - f["identifiable_walkins"], "day1_share": max(days.values()) / f["unique_external_visitors"],
            "peak_day_visitors": max(days.values()), "platform": r["platform_reported"], "rows": rows}

def initiatives(h=None, A=ASSUMPTIONS, realloc=70000, i1_budget=14000, i3_budget=10000, i5_budget=2000, i4_budget=0, showup_uplift=None, recover=None):
    """Five initiatives -> gross/net additional unique attendees. Pure arithmetic on history."""
    h = h or history(); a, b = h["A"], h["B"]; mult = A["marginal_cost_multiplier"]
    up = A["showup_uplift_pp_base"] if showup_uplift is None else showup_uplift
    rec = A["recover_rate_base"] if recover is None else recover
    # I1 show-up engine: uplift on every eligible registrant of the baseline cohort
    i1 = h["eligible"] * up
    # I2 rebalance: move realloc rupees from paid/creators (45:25) to ambassadors+referrals at marginal cost
    cut_c02 = realloc * 45 / 70; cut_c03 = realloc - cut_c02
    r = h["rows"]; loss = cut_c02 / r["C02"]["cost_per_attendee"] + cut_c03 / r["C03"]["cost_per_attendee"]
    ar = [r["C01"], r["C05"]]; a_cpa = sum(x["spend_inr"] for x in ar) / sum(x["visitors"] for x in ar)
    gain = realloc / (a_cpa * mult)
    i2 = gain - loss
    # I3 group-registration drive via college partnerships (C04), marginal cost; pilot = small budget
    c04_cpa = r["C04"]["cost_per_attendee"]; i3 = i3_budget / (c04_cpa * mult)
    # I4 on-campus walk-in capture: assumption-only
    i4 = i4_budget / 10000 * 60
    # I5 registration recovery: identified-but-unregistered, minus opt-outs (opt-out count from interactions)
    nonreg = h["identified_campaign"] - h["registered"]
    optout_nonreg = 160  # distinct opted_out people among never-registered (verified in docs/crosscheck)
    i5_regs = (nonreg - optout_nonreg) * rec
    i5 = i5_regs * (h["eligible"] / h["registered"]) * (h["showups"] / h["eligible"] + up)
    return {"I1_showup": i1, "I2_rebalance": i2, "I3_groups": i3, "I4_walkin": i4, "I5_recovery": i5,
            "detail": {"I2_loss": loss, "I2_gain": gain, "a_cpa": a_cpa, "c04_cpa": c04_cpa, "nonreg": nonreg}}

def base_stretch(h=None, A=ASSUMPTIONS):
    h = h or history(); base_v = h["visitors"]
    ini = initiatives(h, A)
    funded = ini["I1_showup"] + ini["I2_rebalance"] + ini["I5_recovery"]
    base_net = funded * A["overlap_haircut"]
    base = base_v + base_net
    # stretch: pilots succeed -> I3 scaled to 40k (30k more moved from remaining C02/C03 at marginal cost), I4 funded, show-up uplift doubles
    s = initiatives(h, A, i3_budget=40000, i4_budget=10000, showup_uplift=A["showup_uplift_pp_stretch"])
    s_gross = s["I1_showup"] + s["I2_rebalance"] + s["I3_groups"] + s["I4_walkin"] + s["I5_recovery"]
    # extra 30k for I3 comes out of remaining C02/C03: subtract their lost attendees
    r = h["rows"]; extra_loss = 30000 * 0.5 / r["C02"]["cost_per_attendee"] + 30000 * 0.5 / r["C03"]["cost_per_attendee"]
    stretch = base_v + (s_gross - extra_loss) * A["overlap_haircut"]
    return {"observed": base_v, "base": base, "base_net": base_net, "base_gross": funded, "stretch": stretch, "stretch_gross": s_gross, "stretch_extra_loss": extra_loss, "ini": ini, "ini_stretch": s}

def sensitivity(h=None, A=ASSUMPTIONS):
    h = h or history(); out = {}
    for label, kw in {"base": {}, "show-up uplift 0pp (no reminders effect)": {"showup_uplift": 0.0}, "show-up uplift 2.5pp": {"showup_uplift": 0.025}}.items():
        ini = initiatives(h, A, **kw); g = ini["I1_showup"] + ini["I2_rebalance"] + ini["I5_recovery"]
        out[label] = h["visitors"] + g * A["overlap_haircut"]
    # budget cut: -20% of 300k means 60k less: first lose the 26k new money (I1,I5,I3 pilot) and then shrink reallocation
    out["budget -20% (INR 2.4L)"] = budget_scenario(240000, h=h)["attendees"]
    out["budget -10% (INR 2.7L)"] = budget_scenario(270000, h=h)["attendees"]
    return out

def budget_scenario(budget_inr, showup_pp=None, h=None, A=ASSUMPTIONS):
    """Bottom-up response of the BASE case to a different total budget / show-up uplift. Deterministic; used by UI + analyst.
    Funding queue for NEW money above the INR 2.74L already spent last time: I5 (2k) -> I1 (14k) -> I3 pilot (10k) -> I3 scale (+30k) -> I4 (10k).
    The I3 pilot (INR 10k) is spent for learning and counts 0 attendees until it passes its gate; I3_scale counts only if funded (assumes the pilot passed). The INR 70k I2 reallocation is budget-neutral and only happens if the budget covers the 2.74L baseline."""
    h = h or history(); r = h["rows"]; base_spend = h["spend"]; headroom = budget_inr - base_spend
    up = A["showup_uplift_pp_base"] if showup_pp is None else showup_pp
    left = max(headroom, 0); funded = {}
    for k, c in [("I5_recovery", 2000), ("I1_showup", 14000), ("I3_pilot", 10000), ("I3_scale", 30000), ("I4_walkin", 10000)]:
        take = c if left >= c else 0; funded[k] = take; left -= take
    realloc = 70000 if budget_inr >= base_spend else 0
    ini = initiatives(h, A, realloc=realloc or 1, i3_budget=funded["I3_scale"], i4_budget=funded["I4_walkin"],
                      showup_uplift=up if funded["I1_showup"] else 0.0, recover=A["recover_rate_base"] if funded["I5_recovery"] else 0.0)
    if realloc == 0: ini["I2_rebalance"] = 0.0
    gross = ini["I1_showup"] + ini["I2_rebalance"] + ini["I5_recovery"] + ini["I3_groups"] + ini["I4_walkin"]
    if funded["I3_scale"]:   # scaled I3 money is taken from remaining C02/C03 (50:50)
        gross -= funded["I3_scale"] * 0.5 / r["C02"]["cost_per_attendee"] + funded["I3_scale"] * 0.5 / r["C03"]["cost_per_attendee"]
    visitors = h["visitors"] + gross * A["overlap_haircut"]
    if budget_inr < base_spend:
        c = base_spend - budget_inr; lost = c * 45 / 70 / r["C02"]["cost_per_attendee"] + c * 25 / 70 / r["C03"]["cost_per_attendee"]
        visitors -= lost; ini["cut_loss"] = lost
    return {"budget_inr": budget_inr, "attendees": visitors, "funded": funded, "reallocation_inr": realloc, "components": ini,
            "vs_target_note": "Compare with the slide-1 base case; assumptions in ASSUMPTIONS."}

if __name__ == "__main__":
    h = history(); bs = base_stretch(h)
    print({k: round(v, 3) if isinstance(v, float) else v for k, v in h["A"].items()}); print({k: round(v, 3) if isinstance(v, float) else v for k, v in h["B"].items()})
    print("day1 share", h["day1_share"], "peak", h["peak_day_visitors"])
    print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in bs.items() if k not in ("ini", "ini_stretch")})
    print({k: round(v, 1) for k, v in bs["ini"].items() if k != "detail"}, {k: round(v, 1) for k, v in bs["ini"]["detail"].items()})
    print({k: round(v, 1) for k, v in bs["ini_stretch"].items() if k != "detail"})
    for b in (300000, 270000, 240000, 330000, 340000): print(b, round(budget_scenario(b)["attendees"]), budget_scenario(b)["funded"])
    print(sensitivity(h))
