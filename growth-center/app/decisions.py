"""Scale / change / stop rules shared by dashboard badges, the AI analyst and slide 3. One definition, no drift."""
import statistics
from . import metrics as M

RULES = {
    "scale_cost_ratio": 0.8,    # cost per ELIGIBLE registrant <= 0.8x portfolio median AND id->registered >= median  => SCALE
    "stop_cost_ratio": 1.5,     # cost per eligible registrant >= 1.5x median  => CHANGE/CUT (protect budget)
    "min_eligible": 80,         # below this many eligible registrants a campaign is "too early to judge"
    "showup_floor": 0.70,       # post-event (or day-of): registered show-up below this => fix the reminder/fulfilment step
}

def signals(as_of, overlay=None):
    r = M.compute(as_of, overlay=overlay)
    rows = [c for c in r["campaigns"] if c["campaign_id"] != "none"]
    for c in rows:
        c["cost_per_eligible"] = (c["spend_inr"] / c["eligible"]) if c["eligible"] else None
        c["cancel_gap"] = (1 - c["eligible"] / c["registered"]) if c["registered"] else None
    valid = [c for c in rows if c["cost_per_eligible"] is not None and c["eligible"] >= RULES["min_eligible"]]
    med_cost = statistics.median(c["cost_per_eligible"] for c in valid) if valid else None
    med_conv = statistics.median(c["id_to_reg"] for c in valid) if valid else None
    for c in rows:
        if c["cost_per_eligible"] is None or c["eligible"] < RULES["min_eligible"] or med_cost is None:
            c["decision"] = "too_early"; c["why"] = f"fewer than {RULES['min_eligible']} eligible registrants or no spend (n={c['eligible']})"; continue
        ratio = c["cost_per_eligible"] / med_cost
        if ratio <= RULES["scale_cost_ratio"] and (c["id_to_reg"] or 0) >= med_conv:
            c["decision"] = "scale"
        elif ratio >= RULES["stop_cost_ratio"]:
            c["decision"] = "change"
        else:
            c["decision"] = "hold"
        c["why"] = f"cost per eligible registrant INR {c['cost_per_eligible']:.0f} = {ratio:.2f}x portfolio median INR {med_cost:.0f}; identified->registered {c['id_to_reg']:.0%} vs median {med_conv:.0%}"
        c["cost_ratio"] = ratio
        if r["phase"] == "post_event" and c["show_up"] is not None and c["show_up"] < RULES["showup_floor"]:
            c["decision"] = "change"; c["why"] += f"; registered show-up {c['show_up']:.0%} < {RULES['showup_floor']:.0%} floor"
    return {"as_of": as_of, "phase": r["phase"], "median_cost_per_eligible": med_cost, "median_id_to_reg": med_conv, "rules": RULES, "campaigns": rows}
