"""NVDA news headlines via Exa API (key in .env).

Exa supports date-bounded search. We chunk by quarter to get adequate coverage.
"""
import csv
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))

OUT_DIR = os.path.join(os.path.dirname(__file__), "exa_news")
os.makedirs(OUT_DIR, exist_ok=True)

# Load Exa key from .env
ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")
EXA_KEY = None
with open(ENV_PATH) as f:
    for line in f:
        if line.startswith("EXA_API_KEY="):
            EXA_KEY = line.split("=", 1)[1].strip()
            break
if not EXA_KEY:
    print("FATAL: no EXA_API_KEY in .env")
    sys.exit(1)

# Build quarter chunks 2019Q1 → 2026Q2
def quarter_chunks(year_start=2019, year_end=2026, last_month=5):
    chunks = []
    for y in range(year_start, year_end + 1):
        for q_start in (1, 4, 7, 10):
            q_end = q_start + 2
            if y == year_end and q_start > last_month:
                break
            from datetime import date
            d_start = f"{y}-{q_start:02d}-01"
            if q_end == 12:
                d_end = f"{y}-12-31"
            else:
                # last day of q_end
                eod = {3:31, 6:30, 9:30}[q_end]
                d_end = f"{y}-{q_end:02d}-{eod:02d}"
            if y == year_end and q_end > last_month:
                d_end = "2026-05-15"
            chunks.append((d_start, d_end))
    return chunks

chunks = quarter_chunks()
print(f"Querying {len(chunks)} quarters")

def exa_search(query, start_date, end_date, num=25):
    payload = {
        "query": query,
        "type": "auto",
        "startPublishedDate": f"{start_date}T00:00:00Z",
        "endPublishedDate":   f"{end_date}T23:59:59Z",
        "numResults": num,
    }
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        "https://api.exa.ai/search",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-api-key": EXA_KEY,
        },
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode())

QUERIES = [
    "NVIDIA earnings announcement",
    "NVIDIA data center revenue",
    "NVIDIA AI GPU shipment",
    "NVIDIA China export restriction",
    "NVIDIA hyperscaler customer deal",
]

all_rows = []
seen_urls = set()
for q in QUERIES:
    print(f"\n=== {q} ===")
    for d_start, d_end in chunks:
        try:
            data = exa_search(q, d_start, d_end, num=25)
            results = data.get("results", [])
            for r in results:
                u = r.get("url", "")
                if u in seen_urls:
                    continue
                seen_urls.add(u)
                published = (r.get("publishedDate") or "")[:10]
                all_rows.append({
                    "date": published,
                    "query": q,
                    "title": (r.get("title") or "").replace("\n", " ")[:300],
                    "url": u,
                    "score": r.get("score", ""),
                    "highlight": "",
                })
            print(f"  {d_start}..{d_end}: +{len(results)} (unique total {len(all_rows)})")
            time.sleep(0.5)
        except Exception as e:
            print(f"  {d_start}..{d_end}: error {e}")
            time.sleep(1.0)

# Save
raw_path = os.path.join(OUT_DIR, "exa_nvda_news.csv")
with open(raw_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "query", "title", "url", "score", "highlight"])
    w.writeheader()
    for r in sorted(all_rows, key=lambda x: x["date"]):
        w.writerow(r)

# Daily counts
from collections import defaultdict
daily = defaultdict(int)
for r in all_rows:
    if r["date"]:
        daily[r["date"]] += 1
daily_path = os.path.join(OUT_DIR, "exa_nvda_daily_counts.csv")
with open(daily_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "story_count"])
    for d in sorted(daily.keys()):
        w.writerow([d, daily[d]])

print(f"\nWrote {len(all_rows)} stories to {raw_path}")
print(f"Wrote {len(daily)} daily aggregates to {daily_path}")
