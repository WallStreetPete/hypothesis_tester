"""Hugging Face model upload velocity — daily counts of new models.

API: https://huggingface.co/api/models?sort=createdAt&direction=-1&limit=1000&full=false
Paginate via "Link" header or repeated requests with cursor/offset.
HF caps at 1000 per page; we paginate with `?cursor=` from previous response.
"""
import csv
import json
import os
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "huggingface_models")
START_DATE = "2019-01-01"
END_DATE   = "2026-05-15"

os.makedirs(OUT_DIR, exist_ok=True)

# HF's model listing is too large to paginate fully (millions of models).
# Strategy: fetch newest-first, save daily counts, stop when we cross START_DATE.
# For efficiency, just use limit=1000 sorted desc + cursor pagination via "Link" header.

import urllib.request

def fetch_with_link(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "HypothesisTester alt-data",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=45) as resp:
        body = resp.read().decode()
        link = resp.headers.get("Link", "")
    return body, link

# Extract next cursor URL from RFC 5988 Link header
def parse_next(link_header):
    if not link_header:
        return None
    parts = link_header.split(",")
    for p in parts:
        if 'rel="next"' in p:
            url_part = p.strip().split(";", 1)[0].strip()
            if url_part.startswith("<") and url_part.endswith(">"):
                return url_part[1:-1]
    return None

per_day = defaultdict(int)
seen = 0
url = "https://huggingface.co/api/models?sort=createdAt&direction=-1&limit=1000&full=false"
batches = 0
oldest_seen = "9999-99-99"

while url and oldest_seen > START_DATE and batches < 200:
    try:
        body, link = fetch_with_link(url)
        items = json.loads(body)
    except Exception as e:
        print(f"  batch {batches}: error {e}")
        break
    if not items:
        break
    for it in items:
        created = (it.get("createdAt") or "")[:10]
        if not created:
            continue
        if created < oldest_seen:
            oldest_seen = created
        if START_DATE <= created <= END_DATE:
            per_day[created] += 1
        seen += 1
    batches += 1
    print(f"  batch {batches}: +{len(items)} (total seen {seen}, oldest {oldest_seen})")
    url = parse_next(link)
    time.sleep(0.4)

# Output: date, new_models
out_path = os.path.join(OUT_DIR, "huggingface_daily_new_models.csv")
all_days = sorted(per_day.keys())
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "new_models"])
    for d in all_days:
        w.writerow([d, per_day[d]])

print(f"\nWrote {len(all_days)} day rows to {out_path}")
print(f"Coverage: {all_days[0] if all_days else 'none'} → {all_days[-1] if all_days else 'none'}")
