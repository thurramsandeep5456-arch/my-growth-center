"""Browser end-to-end test of the demo workflow (needs: pip install playwright && playwright install chromium). Starts its own server + temp DB."""
import os, sys, subprocess, tempfile, time, pathlib, json, urllib.request
ROOT = pathlib.Path(__file__).resolve().parents[1]; PORT = 8125; URL = f"http://localhost:{PORT}/"; SHOTS = ROOT / "docs"
env = {**os.environ, "GC_DB": tempfile.mktemp(suffix=".db"), "PORT": str(PORT)}; env.pop("ANALYST_API_KEY", None)
srv = subprocess.Popen([sys.executable, "-m", "app.server"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1.5)
res = []
def ok(name, cond): res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name)
def tasks(): return json.loads(urllib.request.urlopen(URL + "api/tasks").read())
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1366, "height": 850}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(URL); pg.wait_for_timeout(1200)
        ok("overview shows 2,050 verified visitors at default as-of", "2,050" in pg.inner_text("#kpis"))
        pg.fill("#asof", "2025-04-05"); pg.dispatch_event("#asof", "change"); pg.wait_for_timeout(1000)
        ok("pre-event: forecast labelled and visitors n/a-style note", "forecast" in pg.inner_text("#kpis").lower() and "Event not held yet" in pg.inner_text("#kpis"))
        ok("Paid Social flagged 'change' a week before event", "change" in pg.locator("#ctable tr", has_text="Paid Social").inner_text())
        pg.screenshot(path=str(SHOTS / "screen_overview_apr5.png"))
        pg.click("[data-t=analyst]")
        def ask(q):
            n = pg.locator("#chatlog .msg.a").count(); pg.fill("#q", q); pg.click("#send"); pg.wait_for_function(f"document.querySelectorAll('#chatlog .msg.a').length>{n}"); return pg.locator("#chatlog .msg.a").last.inner_text()
        a1 = ask("Which campaign is the bottleneck as of 5 April?"); ok("analyst ranks campaigns with evidence block", "Ranking by cost per eligible" in a1 and "Denominators" in a1)
        a2 = ask("What about paid social?"); ok("follow-up keeps date and campaign", "Paid Social at 2025-04-05" in a2)
        a3 = ask("If the budget is cut by 20%, what happens to attendance?"); ok("budget what-if computed in code", "1,934" in a3)
        a4 = ask("Create a task for that"); ok("proposal shown, not saved", "Task proposal" in a4 and len(tasks()) == 0)
        pg.screenshot(path=str(SHOTS / "screen_analyst_proposal.png"))
        btn = pg.locator("#chatlog button", has_text="Confirm"); btn.first.click(); pg.wait_for_timeout(600); ok("one task saved after Confirm", len(tasks()) == 1)
        pg.evaluate("fetch('/api/proposal/confirm',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({token:document.querySelector('[id^=prop-]').id.slice(5)})})"); pg.wait_for_timeout(400); ok("duplicate confirm creates no second task", len(tasks()) == 1)
        a5 = ask("Why did paid social cause fewer attendees?"); ok("causal question refused with evidence needed", "can't answer" in a5 and "holdout" in a5.lower())
        pg.reload(); pg.wait_for_timeout(800); pg.click("[data-t=manage]"); pg.wait_for_timeout(800)
        ok("task persists after refresh", "Cap Creator Partners" in pg.inner_text("#ttable"))
        pg.select_option("#ttable select >> nth=0", "in_progress"); pg.wait_for_timeout(400); pg.fill("#asof", "2025-04-20"); pg.dispatch_event("#asof", "change"); pg.click("[data-t=overview]"); pg.wait_for_timeout(900)
        ok("task status change does not move visitors", "2,050" in pg.inner_text("#kpis"))
        pg.click("[data-t=manage]"); pg.select_option("#sp_c", "C02"); pg.fill("#sp_d", "2025-04-05"); pg.fill("#sp_a", "40000"); pg.click("#sp_save"); pg.wait_for_timeout(700)
        pg.click("[data-t=overview]"); pg.wait_for_timeout(800)
        ok("spend input recomputed (₹3,14,000) + demo banner", "3,14,000" in pg.inner_text("#kpis") and pg.is_visible("#demobanner"))
        pg.select_option("#view", "1"); pg.wait_for_timeout(800); ok("baseline view untouched (₹2,74,000)", "2,74,000" in pg.inner_text("#kpis")); pg.select_option("#view", "0")
        pg.click("#kpis a:has-text('trace') >> nth=0"); pg.wait_for_timeout(500); ok("trace dialog opens with definition", "Definition" in pg.inner_text("#dlgbody")); pg.keyboard.press("Escape")
        pg.click("[data-t=analyst]"); a6 = ask("Compare campaigns as of 5 April"); ok("same question after input change shows new Paid Social cost", "Paid Social INR 226" in a6)
        pg.screenshot(path=str(SHOTS / "screen_analyst_after_edit.png"))
        ok("no JS errors", not errs); print("JS errors:", errs); b.close()
finally: srv.terminate()
print(f"{sum(1 for _, c in res if c)}/{len(res)} browser checks passed"); sys.exit(0 if all(c for _, c in res) else 1)
