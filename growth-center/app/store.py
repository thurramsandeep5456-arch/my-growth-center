"""SQLite persistence for DEMO edits only. The historical baseline (data/seed/*.csv) is never written to.
Tables: spend_entries, scenario (target/budget/assumption overrides), campaigns_overlay, tasks, proposals (pending AI task confirmations), chat_log."""
import sqlite3, json, os, pathlib, uuid, datetime as dt, threading
ROOT = pathlib.Path(__file__).resolve().parents[1]
DB_PATH = os.environ.get("GC_DB", str(ROOT / "demo.db"))
_lock = threading.Lock()
SCHEMA = """
CREATE TABLE IF NOT EXISTS spend_entries(id INTEGER PRIMARY KEY AUTOINCREMENT, campaign_id TEXT, date TEXT, amount_inr INTEGER, note TEXT, created_at TEXT, is_demo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS scenario(key TEXT PRIMARY KEY, value TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS campaigns_overlay(campaign_id TEXT PRIMARY KEY, fields TEXT, is_new INTEGER, updated_at TEXT);
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, title TEXT, campaign_id TEXT, owner TEXT, deadline TEXT, status TEXT, source TEXT, rationale TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS proposals(token TEXT PRIMARY KEY, payload TEXT, status TEXT, task_id TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS chat_log(id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT, created_at TEXT);
"""
def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False); c.row_factory = sqlite3.Row; c.executescript(SCHEMA); return c
def now(): return dt.datetime.now().replace(microsecond=0).isoformat()

def overlay():
    with _lock, conn() as c:
        spend = [dict(r) for r in c.execute("SELECT campaign_id,date,amount_inr,note,id FROM spend_entries ORDER BY id")]
        sc = {r["key"]: json.loads(r["value"]) for r in c.execute("SELECT key,value FROM scenario")}
        camps = {r["campaign_id"]: {**json.loads(r["fields"]), "_new": bool(r["is_new"])} for r in c.execute("SELECT * FROM campaigns_overlay")}
    target = {k[7:]: v for k, v in sc.items() if k.startswith("target.")} or None
    scenario = {k[9:]: v for k, v in sc.items() if k.startswith("scenario.")}
    return {"spend": spend, "target": target, "campaigns": camps, "scenario": scenario}

def add_spend(campaign_id, date, amount_inr, note=""):
    with _lock, conn() as c:
        cur = c.execute("INSERT INTO spend_entries(campaign_id,date,amount_inr,note,created_at) VALUES(?,?,?,?,?)", (campaign_id, date, int(amount_inr), note, now()))
        return cur.lastrowid
def delete_spend(i):
    with _lock, conn() as c: c.execute("DELETE FROM spend_entries WHERE id=?", (i,))
def set_scenario(key, value):
    with _lock, conn() as c: c.execute("INSERT INTO scenario(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at", (key, json.dumps(value), now()))
def clear_scenario(prefix):
    with _lock, conn() as c: c.execute("DELETE FROM scenario WHERE key LIKE ?", (prefix + "%",))
def upsert_campaign(campaign_id, fields, is_new=False):
    with _lock, conn() as c:
        old = c.execute("SELECT fields,is_new FROM campaigns_overlay WHERE campaign_id=?", (campaign_id,)).fetchone()
        merged = {**(json.loads(old["fields"]) if old else {}), **fields}
        c.execute("INSERT INTO campaigns_overlay(campaign_id,fields,is_new,updated_at) VALUES(?,?,?,?) ON CONFLICT(campaign_id) DO UPDATE SET fields=excluded.fields, updated_at=excluded.updated_at", (campaign_id, json.dumps(merged), 1 if (is_new or (old and old["is_new"])) else 0, now()))
def next_campaign_id():
    with _lock, conn() as c:
        n = c.execute("SELECT COUNT(*) FROM campaigns_overlay WHERE is_new=1").fetchone()[0]
    return f"D{n+1:02d}"

# ---- tasks ---------------------------------------------------------------
VALID_STATUS = ("todo", "in_progress", "done", "blocked")
def create_task(title, campaign_id, owner, deadline, status="todo", source="manual", rationale=""):
    if status not in VALID_STATUS: raise ValueError("bad status")
    tid = "T-" + uuid.uuid4().hex[:8]
    with _lock, conn() as c: c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?)", (tid, title, campaign_id, owner, deadline, status, source, rationale, now(), now()))
    return tid
def update_task(tid, **f):
    allowed = {k: v for k, v in f.items() if k in ("title", "campaign_id", "owner", "deadline", "status", "rationale")}
    if "status" in allowed and allowed["status"] not in VALID_STATUS: raise ValueError("bad status")
    if not allowed: return
    with _lock, conn() as c:
        c.execute("UPDATE tasks SET " + ",".join(f"{k}=?" for k in allowed) + ", updated_at=? WHERE id=?", (*allowed.values(), now(), tid))
def list_tasks():
    with _lock, conn() as c: return [dict(r) for r in c.execute("SELECT * FROM tasks ORDER BY created_at DESC, id")]
def delete_task(tid):
    with _lock, conn() as c: c.execute("DELETE FROM tasks WHERE id=?", (tid,))

# ---- AI proposals: propose -> explicit confirm -> saved exactly once ---------
def create_proposal(payload):
    token = "P-" + uuid.uuid4().hex[:10]
    with _lock, conn() as c: c.execute("INSERT INTO proposals VALUES(?,?,?,?,?)", (token, json.dumps(payload), "pending", None, now()))
    return token
def get_proposal(token):
    with _lock, conn() as c:
        r = c.execute("SELECT * FROM proposals WHERE token=?", (token,)).fetchone()
    return None if not r else {**dict(r), "payload": json.loads(r["payload"])}
def confirm_proposal(token):
    """Idempotent: first call creates the task; repeats return the same task_id and created=False."""
    with _lock, conn() as c:
        r = c.execute("SELECT * FROM proposals WHERE token=?", (token,)).fetchone()
        if not r: return {"ok": False, "error": "unknown proposal"}
        if r["status"] == "confirmed": return {"ok": True, "created": False, "task_id": r["task_id"]}
        if r["status"] == "cancelled": return {"ok": False, "error": "proposal was cancelled; ask the analyst again"}
        p = json.loads(r["payload"]); tid = "T-" + uuid.uuid4().hex[:8]
        c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?)", (tid, p["title"], p.get("campaign_id"), p["owner"], p["deadline"], "todo", "ai_confirmed", p.get("rationale", ""), now(), now()))
        c.execute("UPDATE proposals SET status='confirmed', task_id=? WHERE token=?", (tid, token))
        return {"ok": True, "created": True, "task_id": tid}
def cancel_proposal(token):
    with _lock, conn() as c:
        r = c.execute("SELECT status FROM proposals WHERE token=?", (token,)).fetchone()
        if not r: return {"ok": False, "error": "unknown proposal"}
        if r["status"] == "confirmed": return {"ok": False, "error": "already confirmed; edit or delete the task instead"}
        c.execute("UPDATE proposals SET status='cancelled' WHERE token=?", (token,)); return {"ok": True}
def log_chat(role, content):
    with _lock, conn() as c: c.execute("INSERT INTO chat_log(role,content,created_at) VALUES(?,?,?)", (role, content, now()))
def chat_history(n=40):
    with _lock, conn() as c: return [dict(r) for r in c.execute("SELECT role,content FROM chat_log ORDER BY id DESC LIMIT ?", (n,))][::-1]
def reset_demo():
    with _lock, conn() as c:
        for t in ("spend_entries", "scenario", "campaigns_overlay", "tasks", "proposals", "chat_log"): c.execute(f"DELETE FROM {t}")
