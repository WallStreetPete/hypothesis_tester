"""Hacker News story mentions of NVIDIA via Algolia HN search (free, no auth).

Algolia HN docs: https://hn.algolia.com/api
Endpoint: https://hn.algolia.com/api/v1/search_by_date?query=nvidia&tags=story&numericFilters=created_at_i>...,created_at_i<...
"""
import csv
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "hackernews")
START_TS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp())
END_TS   = int(datetime(2026, 5, 16, tzinfo=timezone.utc).timestamp())

os.makedirs(OUT_DIR, exist_ok=True)

# Algolia caps to 1000 hits per query. Paginate by walking backwards through time:
# repeatedly fetch newest in window, narrow the window by setting END_TS to last result-1.

all_hits = []
seen_ids = set()
end = END_TS
batches = 0
while end > START_TS:
    url = (f"https://hn.algolia.com/api/v1/search_by_date?"
           f"query=nvidia&tags=story&hitsPerPage=1000"
           f"&numericFilters=created_at_i>={START_TS},created_at_i<{end}")
    try:
        data = json.loads(fetch(url).decode())
    except Exception as e:
        print(f"  batch {batches}: error {e}")
        time.sleep(2)
        continue
    hits = data.get("hits", [])
    if not hits:
        break
    new_hits = 0
    min_ts = end
    for h in hits:
        if h["objectID"] in seen_ids:
            continue
        seen_ids.add(h["objectID"])
        ts = h["created_at_i"]
        all_hits.append({
            "ts": ts,
            "id": h["objectID"],
            "title": h.get("title") or "",
            "points": h.get("points") or 0,
            "num_comments": h.get("num_comments") or 0,
            "author": h.get("author") or "",
            "url": h.get("url") or "",
        })
        new_hits += 1
        if ts < min_ts:
            min_ts = ts
    batches += 1
    print(f"  batch {batches}: +{new_hits} new (total {len(all_hits)}), oldest ts now {datetime.fromtimestamp(min_ts, tz=timezone.utc).date()}")
    if new_hits == 0:
        break
    end = min_ts  # next batch reaches further back
    time.sleep(0.5)
    if batches > 100:
        print("  hit batch cap")
        break

# Save raw stories
raw_path = os.path.join(OUT_DIR, "hn_nvidia_stories.csv")
with open(raw_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "ts", "id", "title", "points", "num_comments", "author", "url"])
    w.writeheader()
    for h in sorted(all_hits, key=lambda x: x["ts"]):
        d = datetime.fromtimestamp(h["ts"], tz=timezone.utc).strftime("%Y-%m-%d")
        w.writerow({"date": d, **{k: h[k] for k in ("ts", "id", "title", "points", "num_comments", "author", "url")}})

# Daily aggregates
daily = defaultdict(lambda: {"stories": 0, "points": 0, "comments": 0})
for h in all_hits:
    d = datetime.fromtimestamp(h["ts"], tz=timezone.utc).strftime("%Y-%m-%d")
    daily[d]["stories"] += 1
    daily[d]["points"]  += int(h["points"])
    daily[d]["comments"] += int(h["num_comments"])

daily_path = os.path.join(OUT_DIR, "hn_nvidia_daily.csv")
with open(daily_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "story_count", "total_points", "total_comments"])
    for d in sorted(daily.keys()):
        v = daily[d]
        w.writerow([d, v["stories"], v["points"], v["comments"]])

print(f"\nWrote {len(all_hits)} stories to {raw_path}")
print(f"Wrote {len(daily)} daily aggregates to {daily_path}")
