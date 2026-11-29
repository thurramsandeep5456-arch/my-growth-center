"""Stdlib HTTP server: JSON API + static single-page UI. Run: python3 -m app.server  (http://localhost:8000)"""
import json, os, pathlib, re, mimetypes, datetime as dt
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from . import metrics as M, plan as P, decisions as DEC, store, analyst as A
STATIC = pathlib.Path(__file__).parent / "static"
WEEK_DATES = None

def series(campaign=None, overlay=None):
    D = M.data(); out = []
    d = dt.date(2025, 1, 20)
    dates = []
    while d <= dt.date(2025, 4, 20): dates.append(d.isoformat()); d += dt.timedelta(days=7)
    for extra in ("2025-04-11", "2025-04-13", "2025-04-20"):
        if extra not in dates: dates.append(extra)
    for ds in sorted(dates):
        r = M.compute(ds, campaign, overlay=overlay)
        out.append({"date": ds, "identified": r["funnel"]["identified_people"], "registered": r["funnel"]["registered_people"], "eligible": r["funnel"]["eligible_registrants"],
                    "visitors": r["funnel"]["unique_external_visitors"], "spend": r["spend"]["total_inr"], "target_visitors": (r["target"] or {}).get("unique_external_visitors_goal"), "budget": r["spend"]["budget_inr"]})
    return out

def api(method, path, q, body):
    ov = store.overlay()
    if path == "/api/meta":
        D = M.data()
        camps = [{"campaign_id": c["campaign_id"], "campaign_name": ov["campaigns"].get(c["campaign_id"], {}).get("campaign_name", c["campaign_name"]), "channel": c["channel"], "owner_name": ov["campaigns"].get(c["campaign_id"], {}).get("owner_name", c["owner_name"]), "is_demo_edit": c["campaign_id"] in ov["campaigns"]} for c in D.campaigns.values()]
        camps += [{"campaign_id": k, "campaign_name": v.get("campaign_name", k), "channel": v.get("channel", ""), "owner_name": v.get("owner_name", ""), "is_demo_edit": True, "is_new": True} for k, v in ov["campaigns"].items() if v.get("_new")]
        owners = sorted({c["owner_name"] for c in D.campaigns.values()})
        return {"event": D.event, "campaigns": camps, "owners": owners, "rules": DEC.RULES, "history_range": [D.event["history_start"], D.event["history_end"]],
                "import_report": D.import_report, "ai": ai_status(), "targets": [{**t, "effective_at": t["effective_at"].isoformat()} for t in D.targets]}
    if path == "/api/metrics":
        return M.compute(q.get("as_of", "2025-04-20"), q.get("campaign") or None, overlay=ov, include_overlay=q.get("baseline") != "1")
    if path == "/api/signals": return DEC.signals(q.get("as_of", "2025-04-20"), overlay=ov if q.get("baseline") != "1" else None)
    if path == "/api/series": return series(q.get("campaign") or None, ov if q.get("baseline") != "1" else None)
    if path == "/api/trace": return M.trace(q["kpi"], q.get("as_of", "2025-04-20"), q.get("campaign") or None)
    if path == "/api/plan":
        h = P.history(); bs = P.base_stretch(h)
        return {"history": {k: v for k, v in h.items() if k != "rows"}, "base_stretch": bs, "sensitivity": P.sensitivity(h), "assumptions": P.ASSUMPTIONS}
    if path == "/api/scenario/budget": return P.budget_scenario(float(q["budget"]), float(q["showup"]) if q.get("showup") else None)
    if path == "/api/spend" and method == "POST":
        b = body; amt = int(b["amount_inr"]); cid = b["campaign_id"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", b["date"]): raise ValueError("date must be YYYY-MM-DD")
        valid = set(M.data().campaigns) | {k for k, v in ov["campaigns"].items() if v.get("_new")}
        if cid not in valid: raise ValueError("unknown campaign")
        return {"id": store.add_spend(cid, b["date"], amt, b.get("note", "")), "note": "Saved as a DEMO spend entry; historical baseline untouched."}
    m = re.fullmatch(r"/api/spend/(\d+)", path)
    if m and method == "DELETE": store.delete_spend(int(m.group(1))); return {"ok": True}
    if path == "/api/spend" and method == "GET": return ov["spend"]
    if path == "/api/targets" and method == "POST":
        for k in ("identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr"):
            if body.get(k) not in (None, ""):
                v = int(body[k])
                if v < 0: raise ValueError(k + " must be >= 0")
                store.set_scenario("target." + k, v)
        return {"ok": True}
    if path == "/api/targets" and method == "DELETE": store.clear_scenario("target."); return {"ok": True}
    if path == "/api/assumptions" and method == "POST":
        if body.get("show_up") not in (None, ""):
            v = float(body["show_up"])
            if not 0 <= v <= 1: raise ValueError("show_up must be between 0 and 1")
            store.set_scenario("scenario.show_up", v)
        if body.get("walkin") not in (None, ""): store.set_scenario("scenario.walkin", int(body["walkin"]))
        return {"ok": True}
    if path == "/api/assumptions" and method == "DELETE": store.clear_scenario("scenario."); return {"ok": True}
    if path == "/api/campaigns" and method == "POST":
        cid = body.get("campaign_id")
        fields = {k: body[k] for k in ("campaign_name", "channel", "owner_name", "status", "planned_start", "planned_end", "planned_budget_inr", "audience") if body.get(k) not in (None, "")}
        if cid:
            if cid not in M.data().campaigns and cid not in ov["campaigns"]: raise ValueError("unknown campaign")
            store.upsert_campaign(cid, fields)
        else:
            if not fields.get("campaign_name"): raise ValueError("campaign_name required")
            cid = store.next_campaign_id(); store.upsert_campaign(cid, fields, is_new=True)
        return {"campaign_id": cid}
    if path == "/api/tasks" and method == "GET": return store.list_tasks()
    if path == "/api/tasks" and method == "POST":
        for k in ("title", "owner", "deadline"):
            if not body.get(k): raise ValueError(k + " required")
        return {"id": store.create_task(body["title"], body.get("campaign_id"), body["owner"], body["deadline"], body.get("status", "todo"), "manual", body.get("rationale", ""))}
    m = re.fullmatch(r"/api/tasks/(T-[0-9a-f]+)", path)
    if m and method == "PATCH": store.update_task(m.group(1), **body); return {"ok": True}
    if m and method == "DELETE": store.delete_task(m.group(1)); return {"ok": True}
    if path == "/api/chat" and method == "POST":
        qn = (body.get("question") or "").strip()
        if not qn: raise ValueError("empty question")
        store.log_chat("user", qn); a = A.answer(qn, body.get("state") or {}); store.log_chat("assistant", a["text"]); return a
    if path == "/api/chat/history": return store.chat_history()
    if path == "/api/proposal/confirm" and method == "POST": return store.confirm_proposal(body["token"])
    if path == "/api/proposal/cancel" and method == "POST": return store.cancel_proposal(body["token"])
    if path == "/api/reset" and method == "POST": store.reset_demo(); return {"ok": True}
    if path == "/api/health": return {"ok": True, "ai": ai_status()}
    return None

def ai_status():
    if A.llm_available(): return {"brain": "llm", "provider": os.environ.get("ANALYST_PROVIDER"), "model": os.environ.get("ANALYST_MODEL", "claude-sonnet-4-5"), "note": "LLM path configured (live path not tested by the author without a key)."}
    msg = "No ANALYST_API_KEY set: using the local deterministic analyst (tools + intent parser)."
    if os.environ.get("ANALYST_PROVIDER"): msg = "ANALYST_PROVIDER set but ANALYST_API_KEY missing. Using local analyst."
    return {"brain": "local", "provider": None, "model": None, "note": msg}

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj, ctype="application/json"):
        data = obj if isinstance(obj, (bytes, bytearray)) else json.dumps(obj, default=str).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(data)
    def _handle(self, method):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path.startswith("/api/"):
            body = {}
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                try: body = json.loads(self.rfile.read(n) or b"{}")
                except Exception: return self._send(400, {"error": "invalid JSON"})
            try:
                res = api(method, u.path, q, body)
                return self._send(404, {"error": "not found"}) if res is None else self._send(200, res)
            except (ValueError, KeyError) as e: return self._send(400, {"error": f"bad request: {e}"})
            except Exception as e: return self._send(500, {"error": str(e)})
        fp = STATIC / ("index.html" if u.path in ("/", "") else u.path.lstrip("/"))
        if fp.exists() and STATIC in fp.resolve().parents or fp == STATIC / "index.html":
            return self._send(200, fp.read_bytes(), mimetypes.guess_type(str(fp))[0] or "text/plain")
        self._send(404, b"not found", "text/plain")
    def do_GET(self): self._handle("GET")
    def do_POST(self): self._handle("POST")
    def do_PATCH(self): self._handle("PATCH")
    def do_DELETE(self): self._handle("DELETE")
    def log_message(self, *a): pass

def main():
    port = int(os.environ.get("PORT", "8000")); print(f"Growth Center on http://localhost:{port}  (AI: {ai_status()['note']})")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
if __name__ == "__main__": main()
