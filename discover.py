#!/usr/bin/env python3
"""Hourly public giveaway discovery using Mwmbl's no-key search endpoint.
Only public contest metadata is stored. Never store entrant personal data here.
"""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FEED = Path("docs/results.json")
HISTORY = Path("docs/search_state.json")
COUNTRY = "Canada"

SEARCHES = [
    "cash prize giveaway contest sweepstakes open to Canada residents",
    "win a car vehicle truck motorcycle giveaway Canada",
    "electronics phone computer gaming console giveaway Canada",
    "gift card giveaway contest Canada residents",
    "travel vacation holiday trip giveaway Canada residents",
    "tools equipment giveaway contest Canada residents",
    "international prize giveaway sweepstakes contest open worldwide",
]

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default

def call_search(query):
    url = "https://api.mwmbl.org/api/v2/search/?" + urllib.parse.urlencode({"q": query})
    req = urllib.request.Request(url, headers={"User-Agent": "GiveawayHunter/0.1 (public giveaway discovery)"})
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if isinstance(payload, list):
        return payload
    for key in ("results", "data", "items"):
        if isinstance(payload, dict) and isinstance(payload.get(key), list):
            return payload[key]
    return []

def normalize(item, query, now):
    if not isinstance(item, dict):
        return None
    url = item.get("url") or item.get("link")
    title = item.get("title") or item.get("name")
    if not url or not title or not str(url).startswith("http"):
        return None
    return {
        "id": str(url),
        "title": str(title)[:300],
        "url": str(url),
        "description": str(item.get("description") or item.get("snippet") or item.get("content") or "")[:1200],
        "search_query": query,
        "found_at": now,
        "residence_country": COUNTRY,
        "eligibility": "unverified",
        "entry_status": "not_entered",
        "source": "Mwmbl search"
    }

def main():
    now = datetime.now(timezone.utc).isoformat()
    state = read_json(HISTORY, {"last_index": -1})
    index = (int(state.get("last_index", -1)) + 1) % len(SEARCHES)
    query = SEARCHES[index]
    print(f"Searching category {index + 1}/{len(SEARCHES)}: {query}")
    try:
        results = call_search(query)
    except Exception as exc:
        print(f"Search failed: {exc}")
        raise

    existing = read_json(FEED, [])
    by_url = {x.get("url"): x for x in existing if isinstance(x, dict) and x.get("url")}
    added = 0
    for raw in results:
        item = normalize(raw, query, now)
        if item and item["url"] not in by_url:
            by_url[item["url"]] = item
            added += 1

    FEED.parent.mkdir(parents=True, exist_ok=True)
    # Keep newest first and cap the public feed to 500 records.
    feed = sorted(by_url.values(), key=lambda x: x.get("found_at", ""), reverse=True)[:500]
    FEED.write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    HISTORY.write_text(json.dumps({"last_index": index, "last_run": now, "last_query": query}, indent=2) + "\n", encoding="utf-8")
    print(f"Received {len(results)} results; added {added}; feed now has {len(feed)} unique links.")

if __name__ == "__main__":
    main()
