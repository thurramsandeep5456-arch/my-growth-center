import os, sys, tempfile, shutil, csv, pathlib, unittest, json, threading, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
os.environ["GC_DB"] = tempfile.mktemp(suffix=".db")
from app import metrics as M, store, analyst as A, plan as P, decisions as DEC
SEED = ROOT / "data" / "seed"

class TestMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls): M.reset_data(str(SEED)); store.reset_demo()
    def test_headline_actuals(self):
        r = M.compute("2025-04-20", include_overlay=False); f = r["funnel"]
        self.assertEqual(f["unique_external_visitors"], 2050); self.assertEqual(f["eligible_registrants"], 2500)
        self.assertEqual(f["registered_people"], 2800); self.assertEqual(f["registered_showups"], 1925); self.assertEqual(f["identifiable_walkins"], 125)
        self.assertEqual(r["spend"]["total_inr"], 274000); self.assertEqual(f["identified_people"], 3625)
        self.assertEqual(f["visitors_per_day"], {"2025-04-12": 1430, "2025-04-13": 1345})
    def test_exact_retry_deduped(self):
        d = tempfile.mkdtemp(); shutil.copytree(SEED, d, dirs_exist_ok=True)
        for name, key in (("checkins", "event_id"), ("history", "history_id"), ("daily", "activity_id")):
            rows = list(csv.reader(open(f"{d}/{name}.csv", newline="")))
            rows += [rows[5], rows[6], rows[7]]            # exact import retries
            csv.writer(open(f"{d}/{name}.csv", "w", newline="")).writerows(rows)
        try:
            M.reset_data(d); r = M.compute("2025-04-20", include_overlay=False)
            self.assertEqual(r["funnel"]["unique_external_visitors"], 2050); self.assertEqual(r["spend"]["total_inr"], 274000)
        finally: M.reset_data(str(SEED))
    def test_repeated_admissions_count_once(self):
        D = M.data(); ext = {p for p, v in D.people.items() if v["person_type"] == "external"}
        rows = [c for c in D.checkins if c["person_id"] in ext and c["result"] == "admitted" and c["verification"] == "verified"]
        per = {}; [per.__setitem__(c["person_id"], per.get(c["person_id"], 0) + 1) for c in rows]
        self.assertGreater(max(per.values()), 1); self.assertGreater(len(rows), len(per))
        self.assertEqual(M.compute("2025-04-20", include_overlay=False)["funnel"]["unique_external_visitors"], len(per))
    def test_non_qualifying_excluded(self):
        e = M.compute("2025-04-20", include_overlay=False)["visitor_exclusions"]
        self.assertEqual((e["denied"], e["pending_or_unverified"], e["internal_staff_test"]), (50, 30, 40))
    def test_status_as_of_before_changes(self):
        D = M.data(); c = M.cutoff
        self.assertEqual(D.status_at("R0001", c("2025-03-02")), "interested"); self.assertEqual(D.status_at("R0001", c("2025-03-05")), "confirmed")
        self.assertEqual(D.status_at("R0001", c("2025-03-10")), "cancelled"); self.assertEqual(D.status_at("R0001", c("2025-03-15")), "confirmed")
        self.assertIsNone(D.status_at("R0001", c("2025-03-01")))
    def test_target_as_of(self):
        a = M.compute("2025-03-14", include_overlay=False)["target"]; b = M.compute("2025-03-15", include_overlay=False)["target"]
        self.assertEqual((a["unique_external_visitors_goal"], a["marketing_budget_inr"]), (1800, 240000)); self.assertEqual((b["unique_external_visitors_goal"], b["marketing_budget_inr"]), (2200, 300000))
        self.assertIsNone(M.compute("2025-01-14", include_overlay=False)["target"])   # before any plan
    def test_no_future_outcomes_in_snapshot(self):
        r = M.compute("2025-04-05", include_overlay=False); self.assertEqual(r["funnel"]["unique_external_visitors"], 0)
        self.assertEqual(r["funnel"]["identifiable_walkins"], 0); self.assertEqual(r["phase"], "pre_event")
        self.assertEqual(r["spend"]["total_inr"], 252900)   # credits dated after 5 April not included
    def test_empty_denominator(self):
        r = M.compute("2025-01-16", "C01", include_overlay=False)
        self.assertIsNone(r["conversions"]["identified_to_registered"]["value"]); self.assertEqual(r["conversions"]["identified_to_registered"]["den"], 0)
        self.assertIsNone(r["cost_per_attendee"])
        r2 = M.compute("2025-04-05", "C01", include_overlay=False); self.assertIsNone(r2["conversions"]["registered_show_up"]["value"])
    def test_walkins_have_no_campaign(self):
        r = M.compute("2025-04-20", "none", include_overlay=False); self.assertEqual(r["funnel"]["unique_external_visitors"], 125); self.assertEqual(r["funnel"]["registered_people"], 0)
    def test_campaign_sums_match_festival(self):
        r = M.compute("2025-04-20", include_overlay=False)
        self.assertEqual(sum(c["visitors"] for c in r["campaigns"]), 2050); self.assertEqual(sum(c["spend_inr"] for c in r["campaigns"]), 274000)
    def test_changed_input_recomputes_and_baseline_untouched(self):
        store.reset_demo(); b = M.compute("2025-04-20", include_overlay=False)["spend"]["total_inr"]
        store.add_spend("C02", "2025-04-05", 40000, "t"); ov = store.overlay()
        self.assertEqual(M.compute("2025-04-20", overlay=ov)["spend"]["total_inr"], b + 40000)
        self.assertEqual(M.compute("2025-04-20", overlay=ov, include_overlay=False)["spend"]["total_inr"], b)
        self.assertEqual(M.compute("2025-04-04", overlay=ov)["spend"]["demo_adjustments_inr"], 0)   # dated after
        self.assertEqual(M.compute("2025-04-20", overlay=ov)["funnel"]["unique_external_visitors"], 2050)  # spend never fabricates attendees
        store.set_scenario("target.unique_external_visitors_goal", 2500); self.assertEqual(M.compute("2025-04-20", overlay=store.overlay())["target"]["unique_external_visitors_goal"], 2500); store.reset_demo()
    def test_decision_rule_flags_paid_and_creators_before_event(self):
        s = {c["campaign_id"]: c for c in DEC.signals("2025-04-05")["campaigns"]}
        self.assertEqual(s["C02"]["decision"], "change"); self.assertEqual(s["C03"]["decision"], "change"); self.assertEqual(s["C05"]["decision"], "scale")
        self.assertAlmostEqual(s["C02"]["cost_ratio"], 1.73, places=2); self.assertAlmostEqual(s["C03"]["cost_ratio"], 2.46, places=2)

class TestTasksAndAnalyst(unittest.TestCase):
    def setUp(self): store.reset_demo()
    def test_confirm_exactly_once(self):
        t = store.create_proposal({"title": "x", "owner": "A B", "deadline": "2025-04-07", "campaign_id": "C02"})
        self.assertEqual(len(store.list_tasks()), 0)
        r1 = store.confirm_proposal(t); r2 = store.confirm_proposal(t)
        self.assertTrue(r1["created"]); self.assertFalse(r2["created"]); self.assertEqual(r1["task_id"], r2["task_id"]); self.assertEqual(len(store.list_tasks()), 1)
    def test_cancel_then_confirm_blocked(self):
        t = store.create_proposal({"title": "x", "owner": "A B", "deadline": "2025-04-07"}); self.assertTrue(store.cancel_proposal(t)["ok"])
        self.assertFalse(store.confirm_proposal(t)["ok"]); self.assertEqual(len(store.list_tasks()), 0)
    def test_cannot_cancel_confirmed(self):
        t = store.create_proposal({"title": "x", "owner": "A B", "deadline": "2025-04-07"}); store.confirm_proposal(t); self.assertFalse(store.cancel_proposal(t)["ok"])
    def test_task_status_change_does_not_move_metrics(self):
        before = M.compute("2025-04-20", overlay=store.overlay())["funnel"]
        tid = store.create_task("t", "C02", "A B", "2025-04-07"); store.update_task(tid, status="done")
        self.assertEqual(M.compute("2025-04-20", overlay=store.overlay())["funnel"], before)
        with self.assertRaises(ValueError): store.update_task(tid, status="bogus")
    def test_tasks_persist_across_connections(self):
        tid = store.create_task("persist", "C01", "Meera Iyer", "2025-04-07"); self.assertIn(tid, [t["id"] for t in store.list_tasks()])
    def test_followup_and_state(self):
        a = A.answer("Which campaign is the bottleneck as of 5 April?", {}); b = A.answer("what about paid social?", a["state"])
        self.assertEqual(b["state"]["campaign"], "C02"); self.assertEqual(b["state"]["as_of"], "2025-04-05"); self.assertIn("get_metrics", b["tools_used"])
    def test_analyst_numbers_match_metrics(self):
        a = A.answer("Compare cost per attendee across campaigns after the festival", {}); self.assertIn("Paid Social INR 274", a["text"]); self.assertIn("Creator Partners INR 337", a["text"])
    def test_unanswerable(self):
        for q in ("Why did paid social cause fewer attendees?", "Which colleges had the most attendees?", "how many sponsors signed?"):
            a = A.answer(q, {}); self.assertTrue(a["cannot_answer"], q); self.assertTrue(a["text"].startswith("I can't answer"))
    def test_propose_confirm_cancel_via_chat(self):
        a = A.answer("Which campaign is the bottleneck as of 5 April?", {}); p = A.answer("Create a task for that", a["state"])
        self.assertIsNotNone(p["proposal"]); self.assertEqual(len(store.list_tasks()), 0)
        c = A.answer("confirm", p["state"]); self.assertEqual(len(store.list_tasks()), 1); self.assertIn("Saved task", c["text"])
        d = A.answer("confirm", c["state"]); self.assertEqual(len(store.list_tasks()), 1)       # nothing pending now
        p2 = A.answer("Create a task for that", a["state"]); x = A.answer("cancel", p2["state"]); self.assertEqual(len(store.list_tasks()), 1); self.assertIn("Cancelled", x["text"])
    def test_budget_whatif_and_changed_input(self):
        a = A.answer("If the budget is cut by 20% what happens?", {}); self.assertIn("1,934", a["text"])
        store.add_spend("C02", "2025-04-05", 40000, "t"); b = A.answer("Compare campaigns as of 5 April", {}); self.assertIn("Paid Social INR 226", b["text"])
        rows = {c["campaign_id"]: c for c in DEC.signals("2025-04-05", overlay=store.overlay())["campaigns"]}; self.assertGreater(rows["C02"]["cost_per_eligible"], 200)
    def test_missing_key_is_honest(self):
        os.environ["ANALYST_PROVIDER"] = "anthropic"; os.environ.pop("ANALYST_API_KEY", None)
        try: a = A.answer("how are we doing", {}); self.assertIn("ANALYST_API_KEY", a["connection_error"]); self.assertEqual(a["brain"], "local")
        finally: os.environ.pop("ANALYST_PROVIDER")
    def test_llm_failure_falls_back_with_error(self):
        os.environ.update(ANALYST_PROVIDER="anthropic", ANALYST_API_KEY="bad", ANALYST_MODEL="x")
        try: a = A.answer("how are we doing", {}); self.assertIn("unavailable", a["connection_error"]); self.assertEqual(a["brain"], "local")
        finally: [os.environ.pop(k) for k in ("ANALYST_PROVIDER", "ANALYST_API_KEY", "ANALYST_MODEL")]

class TestPlan(unittest.TestCase):
    def test_reconciliation(self):
        b = P.base_stretch(); i = b["ini"]
        self.assertAlmostEqual(b["base"], 2050 + 0.85 * (i["I1_showup"] + i["I2_rebalance"] + i["I5_recovery"]), places=6)
        self.assertEqual(round(b["base"]), 2399); self.assertEqual(round(b["stretch"]), 2738)
        self.assertAlmostEqual(P.budget_scenario(300000)["attendees"], b["base"], places=6)
        self.assertLess(P.budget_scenario(240000)["attendees"], 2050)          # budget cut hurts
        self.assertGreater(P.budget_scenario(300000, 0.02)["attendees"], P.budget_scenario(300000, 0.0)["attendees"])
        self.assertLess(b["stretch"] * P.history()["day1_share"], P.ASSUMPTIONS["venue_capacity_per_day"])

class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import server; from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 8199), server.H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start(); time.sleep(.3)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def call(self, path, body=None, method=None):
        req = urllib.request.Request("http://127.0.0.1:8199" + path, json.dumps(body).encode() if body is not None else None, {"content-type": "application/json"}, method=method or ("POST" if body is not None else "GET"))
        try: return json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e: return {"_status": e.code, **json.loads(e.read())}
    def test_flow(self):
        self.call("/api/reset", {}); base = self.call("/api/metrics?as_of=2025-04-20")["spend"]["total_inr"]
        self.assertEqual(self.call("/api/spend", {"campaign_id": "C02", "date": "2025-04-05", "amount_inr": 5000})["note"][:5], "Saved")
        self.assertEqual(self.call("/api/metrics?as_of=2025-04-20")["spend"]["total_inr"], base + 5000)
        self.assertEqual(self.call("/api/metrics?as_of=2025-04-20&baseline=1")["spend"]["total_inr"], base)
        self.assertEqual(self.call("/api/spend", {"campaign_id": "ZZ", "date": "2025-04-05", "amount_inr": 5})["_status"], 400)
        self.assertEqual(self.call("/api/spend", {"campaign_id": "C02", "date": "bad", "amount_inr": 5})["_status"], 400)
        c = self.call("/api/campaigns", {"campaign_name": "Metro Posters", "channel": "print", "owner_name": "Dev Malhotra"}); self.assertEqual(c["campaign_id"], "D01")
        m = self.call("/api/metrics?as_of=2025-04-20&campaign=D01"); self.assertIsNone(m["cost_per_attendee"]); self.assertEqual(m["funnel"]["unique_external_visitors"], 0)
        a = self.call("/api/chat", {"question": "Which campaign is the bottleneck as of 5 April?", "state": {}}); p = self.call("/api/chat", {"question": "Create a task for that", "state": a["state"]})
        tok = p["proposal"]["proposal_token"]; self.assertEqual(len(self.call("/api/tasks")), 0)
        r1 = self.call("/api/proposal/confirm", {"token": tok}); r2 = self.call("/api/proposal/confirm", {"token": tok})
        self.assertTrue(r1["created"]); self.assertFalse(r2["created"]); self.assertEqual(len(self.call("/api/tasks")), 1)
        self.assertEqual(self.call("/api/trace?kpi=unique_external_visitors&as_of=2025-04-20")["value"], 2050)
        self.assertEqual(self.call("/api/assumptions", {"show_up": 3})["_status"], 400)
        self.call("/api/reset", {})
if __name__ == "__main__": unittest.main(verbosity=2)
