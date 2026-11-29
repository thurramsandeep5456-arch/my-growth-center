"""Writes docs/reference_table.csv: actual values, dates, numerator/denominator definitions and source sheets (historical baseline only)."""
import sys, csv, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app import metrics as M, decisions as DEC
rows = [("metric", "as_of", "value", "numerator", "denominator", "definition", "source_sheets")]
def add(*a): rows.append(tuple(str(x) for x in a))
for D in ("2025-03-14", "2025-04-05", "2025-04-20"):
    r = M.compute(D, include_overlay=False); f = r["funnel"]; c = r["conversions"]; t = r["target"]
    add("identified external people", D, f["identified_people"], "", "", "distinct external person_id with first_seen_at <= end of day IST", "People")
    add("registered people", D, f["registered_people"], "", "", "distinct external people with a registration record registered_at <= cutoff (records: %d)" % f["registration_records"], "Registrations")
    add("eligible registrants", D, f["eligible_registrants"], "", "", "latest Registration History status at cutoff = confirmed", "Registrations; Registration History")
    add("verified external visitors", D, f["unique_external_visitors"], "", "", "distinct external person_id with admitted+verified check-in in event window", "Check-ins; People")
    add("registered show-up", D, "" if c["registered_show_up"]["value"] is None else round(c["registered_show_up"]["value"], 4), c["registered_show_up"]["num"], c["registered_show_up"]["den"], "eligible registrants who are also verified visitors / eligible registrants", "Registration History; Check-ins")
    add("identified to registered", D, round(c["identified_to_registered"]["value"], 4), c["identified_to_registered"]["num"], c["identified_to_registered"]["den"], "registered people among identified / identified", "People; Registrations")
    add("net marketing spend INR", D, r["spend"]["total_inr"], "", "", "sum of net posted marketing_spend_inr (credits included) with activity_date <= as-of", "Daily Marketing")
    add("active target plan", D, t["version"], "", "", f"visitor goal {t['unique_external_visitors_goal']}, registration goal {t['registration_goal']}, identified goal {t['identified_external_people_goal']}, budget INR {t['marketing_budget_inr']}; effective {t['effective_at']}", "Targets")
r = M.compute("2025-04-20", include_overlay=False)
add("cost per attendee INR", "2025-04-20", round(r["cost_per_attendee"], 2), r["spend"]["total_inr"], r["funnel"]["unique_external_visitors"], "net spend / verified external visitors (walk-ins included)", "Daily Marketing; Check-ins")
add("identifiable walk-ins", "2025-04-20", r["funnel"]["identifiable_walkins"], "", "", "verified external visitors with no registration record (People.first_touch_source=walk_in)", "People; Check-ins")
for k, v in r["platform_reported"].items(): add("platform " + k + " (summed, anonymous, not people)", "2025-04-20", v, "", "", "sum of daily campaign_daily values", "Daily Marketing")
for c in r["campaigns"]:
    add(f"campaign {c['campaign_id']} {c['campaign_name']}", "2025-04-20", c["visitors"], c["spend_inr"], c["visitors"], f"visitors by registration-source attribution; identified {c['identified']}, registered {c['registered']}, eligible {c['eligible']}, spend INR {c['spend_inr']}, cost/attendee {'' if c['cost_per_attendee'] is None else round(c['cost_per_attendee'],1)}", "People; Registrations; Check-ins; Daily Marketing")
for k, v in r["visitor_exclusions"].items(): add("excluded check-ins: " + k, "2025-04-20", v, "", "", "records not counted as external verified attendance", "Check-ins")
for k, v in M.data().import_report["tables"].items(): add("import: " + k, "", v["rows_loaded"], v["raw_rows"], "", f"raw {v['raw_rows']} -> loaded {v['rows_loaded']}; exact retries removed {v['exact_retry_duplicates_removed']}; conflicts flagged {len(v['conflicting_ids_flagged'])}", v["sheet"])
(ROOT / "docs").mkdir(exist_ok=True); csv.writer(open(ROOT / "docs" / "reference_table.csv", "w", newline="")).writerows(rows); print(len(rows), "rows")
