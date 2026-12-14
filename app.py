import os, sqlite3, hashlib, asyncio
from datetime import datetime, timezone
from typing import Optional
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from apscheduler.schedulers.asyncio import AsyncIOScheduler

DB_PATH = os.getenv("DATABASE_PATH", "./giveaways.db")
BRAVE_KEY = os.getenv("BRAVE_SEARCH_API_KEY", "")
INTERVAL = int(os.getenv("SEARCH_INTERVAL_MINUTES", "60"))

RESIDENCE_COUNTRY = os.getenv("RESIDENCE_COUNTRY", "Canada")

# Search both Canada-focused opportunities and international contests.
# Search discovery is not proof of eligibility; every result remains unverified
# until its official rules are checked.
PRIZE_SEARCHES = [
    "cash giveaway contest sweepstakes",
    "win a car vehicle truck motorcycle giveaway contest",
    "electronics phone computer gaming console giveaway",
    "gift card giveaway contest",
    "travel vacation holiday trip giveaway",
    "tools equipment giveaway contest",
    "prize giveaway sweepstakes contest open worldwide",
]
CATEGORIES = [
    f"{query} open to {RESIDENCE_COUNTRY} residents"
    for query in PRIZE_SEARCHES
] + [
    f"{query} international contest no geographic restrictions"
    for query in PRIZE_SEARCHES
]

app = FastAPI(title="Giveaway Hunter API", version="0.1.0")
scheduler = AsyncIOScheduler()

class StatusUpdate(BaseModel):
    status: str

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS contests (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT UNIQUE NOT NULL,
            description TEXT, category TEXT, source TEXT, found_at TEXT,
            status TEXT DEFAULT 'new', eligibility TEXT DEFAULT 'unverified'
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, contest_id TEXT,
            reason TEXT NOT NULL, status TEXT DEFAULT 'pending',
            created_at TEXT, FOREIGN KEY(contest_id) REFERENCES contests(id)
        )""")

async def brave_search(query: str):
    if not BRAVE_KEY:
        return []
    headers = {"Accept": "application/json", "X-Subscription-Token": BRAVE_KEY}
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": 10, "safesearch": "moderate"},
            headers=headers
        )
        response.raise_for_status()
        return response.json().get("web", {}).get("results", [])

async def run_discovery():
    init_db()
    if not BRAVE_KEY:
        print("Discovery skipped: BRAVE_SEARCH_API_KEY is not configured.")
        return
    now = datetime.now(timezone.utc).isoformat()
    for query in CATEGORIES:
        try:
            results = await brave_search(query)
        except Exception as exc:
            print(f"Search failed for {query!r}: {exc}")
            continue
        with db() as c:
            for item in results:
                url = item.get("url")
                title = item.get("title") or "Untitled giveaway"
                if not url or not url.startswith(("https://", "http://")):
                    continue
                cid = hashlib.sha256(url.encode()).hexdigest()[:24]
                desc = item.get("description", "")
                try:
                    c.execute("""INSERT OR IGNORE INTO contests
                        (id,title,url,description,category,source,found_at)
                        VALUES (?,?,?,?,?,?,?)""",
                        (cid, title, url, desc, query, "Brave Search", now))
                except sqlite3.Error as exc:
                    print(f"DB insert failed: {exc}")

@app.on_event("startup")
async def startup():
    init_db()
    scheduler.add_job(run_discovery, "interval", minutes=INTERVAL, id="hourly_discovery",
                      max_instances=1, replace_existing=True)
    scheduler.start()
    # Run once on startup as well.
    asyncio.create_task(run_discovery())

@app.on_event("shutdown")
async def shutdown():
    if scheduler.running:
        scheduler.shutdown()

@app.get("/health")
def health():
    return {"ok": True, "search_interval_minutes": INTERVAL,
            "residence_country": RESIDENCE_COUNTRY,
            "search_configured": bool(BRAVE_KEY)}

@app.get("/contests")
def contests(limit: int = 100):
    with db() as c:
        rows = c.execute("SELECT * FROM contests ORDER BY found_at DESC LIMIT ?",
                         (min(max(limit, 1), 300),)).fetchall()
    return [dict(r) for r in rows]

@app.get("/tasks")
def tasks():
    with db() as c:
        rows = c.execute("""SELECT tasks.*, contests.title, contests.url
            FROM tasks LEFT JOIN contests ON tasks.contest_id=contests.id
            WHERE tasks.status='pending' ORDER BY tasks.created_at DESC""").fetchall()
    return [dict(r) for r in rows]

@app.post("/contests/{contest_id}/request-review")
def request_review(contest_id: str):
    with db() as c:
        row = c.execute("SELECT id FROM contests WHERE id=?", (contest_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Contest not found")
        c.execute("""INSERT INTO tasks(contest_id,reason,created_at)
                     VALUES(?,?,?)""",
                  (contest_id, "Manual review requested", datetime.now(timezone.utc).isoformat()))
    return {"ok": True}

@app.post("/tasks/{task_id}/complete")
def complete_task(task_id: int):
    with db() as c:
        cur = c.execute("UPDATE tasks SET status='completed' WHERE id=? AND status='pending'",
                        (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Pending task not found")
    return {"ok": True}

@app.post("/search-now")
async def search_now():
    await run_discovery()
    return {"ok": True, "message": "Discovery run finished. Check /health for search configuration."}


@app.get("/settings")
def settings():
    return {
        "residence_country": RESIDENCE_COUNTRY,
        "search_interval_minutes": INTERVAL,
        "search_configured": bool(BRAVE_KEY),
        "automated_entries_enabled": False,
        "note": "Entries are not submitted automatically by this starter. Site-specific adapters require official-rules review."
    }
