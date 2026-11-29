"""Independent cross-check: recomputes key metrics straight from the ORIGINAL xlsx with pandas (no shared code with app/metrics.py)
and compares with the app's metrics layer. Exit 1 on any mismatch. Needs pandas+openpyxl."""
import sys, pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app import metrics as M
x = pd.read_excel(ROOT / "data" / "Attendee_Dataset.xlsx", sheet_name=None)
p = x["People"]; ck = x["Check-ins"].drop_duplicates("event_id"); h = x["Registration History"].drop_duplicates("history_id")
r = x["Registrations"]; d = x["Daily Marketing"].drop_duplicates("activity_id"); tg = x["Targets"]
ext = set(p[p.person_type == "external"].person_id)
bad = 0
def chk(name, a, b):
    global bad; ok = abs(a - b) < 1e-9 if isinstance(a, float) or isinstance(b, float) else a == b; bad += (not ok); print(("OK  " if ok else "FAIL"), name, "pandas=", a, "app=", b)
for D in ["2025-03-14", "2025-04-05", "2025-04-20"]:
    cut = pd.Timestamp(D) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1); app = M.compute(D, include_overlay=False)
    hs = h[h.effective_at <= cut].sort_values("effective_at").groupby("registration_id").tail(1)
    rg = r[(r.registered_at <= cut) & r.person_id.isin(ext)]
    el = set(rg.merge(hs[["registration_id", "status"]], on="registration_id").query("status=='confirmed'").person_id)
    q = ck[(ck.occurred_at <= cut) & (ck.result == "admitted") & (ck.verification == "verified") & ck.person_id.isin(ext)]
    vis = set(q.person_id)
    chk(f"{D} identified", int(((p.person_type == "external") & (p.first_seen_at <= cut)).sum()), app["funnel"]["identified_people"])
    chk(f"{D} registered people", rg.person_id.nunique(), app["funnel"]["registered_people"]); chk(f"{D} eligible", len(el), app["funnel"]["eligible_registrants"])
    chk(f"{D} visitors", len(vis), app["funnel"]["unique_external_visitors"]); chk(f"{D} show-ups", len(el & vis), app["funnel"]["registered_showups"])
    chk(f"{D} spend", int(d[d.activity_date <= pd.Timestamp(D)].marketing_spend_inr.sum()), app["spend"]["total_inr"])
    t = tg[tg.effective_at <= cut].sort_values("effective_at").tail(1)
    chk(f"{D} visitor goal", int(t.unique_external_visitors_goal.iloc[0]) if len(t) else None, (app["target"] or {}).get("unique_external_visitors_goal"))
# per-campaign (post-event) via registration-source attribution
reg_src = r.drop_duplicates("person_id").set_index("person_id").campaign_id
app = M.compute("2025-04-20", include_overlay=False); vis = set(ck[(ck.result == "admitted") & (ck.verification == "verified") & ck.person_id.isin(ext)].person_id)
for row in app["campaigns"]:
    cid = row["campaign_id"]
    if cid == "none": chk("walk-in visitors", len([v for v in vis if v not in reg_src.index]), row["visitors"]); continue
    chk(f"{cid} visitors", sum(1 for v in vis if reg_src.get(v) == cid), row["visitors"]); chk(f"{cid} spend", int(d[d.campaign_id == cid].marketing_spend_inr.sum()), row["spend_inr"])
print("MISMATCHES:", bad); sys.exit(1 if bad else 0)
