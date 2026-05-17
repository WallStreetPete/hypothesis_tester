"""EDGAR full-text search: cross-filer NVDA mentions in 10-K/10-Q/8-K.

API: https://efts.sec.gov/LATEST/search-index?q={query}&forms={forms}&dateRange=custom&startdt=...&enddt=...
"""
import csv
import json
import os
import sys
import time
import urllib.parse
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "edgar_fulltext_nvda")
START = date(2019, 1, 1)
END   = date(2026, 5, 15)

os.makedirs(OUT_DIR, exist_ok=True)

# The EDGAR full-text endpoint returns max 100 hits per query / 1000 total per query.
# Chunk by month to keep windows small.

FORMS = "10-K,10-Q,8-K"
QUERY = '"nvidia"'

def fetch_month(year, month):
    d_start = date(year, month, 1)
    if month == 12:
        d_end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        d_end = date(year, month + 1, 1) - timedelta(days=1)
    if d_end > END:
        d_end = END
    hits = []
    from_ = 0
    while True:
        q_enc = urllib.parse.quote(QUERY)
        forms_enc = urllib.parse.quote(FORMS)
        url = ("https://efts.sec.gov/LATEST/search-index?"
               f"q={q_enc}&forms={forms_enc}"
               f"&dateRange=custom&startdt={d_start}&enddt={d_end}"
               f"&from={from_}")
        try:
            body = fetch(url, host="efts.sec.gov", ua="HypothesisTester alt-data").decode()
            data = json.loads(body)
        except Exception as e:
            print(f"  {year}-{month:02d} from={from_}: error {e}")
            break
        page_hits = data.get("hits", {}).get("hits", [])
        total = data.get("hits", {}).get("total", {}).get("value", 0)
        if not page_hits:
            break
        hits.extend(page_hits)
        from_ += len(page_hits)
        if from_ >= total or from_ >= 1000:
            break
        time.sleep(0.15)
    return hits

per_day = defaultdict(lambda: defaultdict(int))
per_day_count = defaultdict(int)
all_hits = []
months_done = 0
total_months = ((END.year - START.year) * 12 + END.month - START.month + 1)

y, m = START.year, START.month
while (y, m) <= (END.year, END.month):
    hits = fetch_month(y, m)
    for h in hits:
        src = h.get("_source", {})
        filed = src.get("file_date", "")  # YYYY-MM-DD
        form  = src.get("form", "")
        # ticker_or_cik field exists; not always populated. Just count by date+form.
        if filed:
            per_day[filed][form] += 1
            per_day_count[filed] += 1
            all_hits.append({
                "filed_date": filed,
                "form": form,
                "cik": (src.get("ciks") or [""])[0],
                "company": (src.get("display_names") or [""])[0],
                "accession": h.get("_id", ""),
                "score": h.get("_score", 0),
            })
    months_done += 1
    print(f"  {y}-{m:02d}: {len(hits)} hits  ({months_done}/{total_months})")
    if m == 12:
        y += 1; m = 1
    else:
        m += 1
    time.sleep(0.15)

# Save raw hits
raw_path = os.path.join(OUT_DIR, "edgar_nvda_mentions_raw.csv")
with open(raw_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["filed_date", "form", "cik", "company", "accession", "score"])
    w.writeheader()
    for h in sorted(all_hits, key=lambda x: x["filed_date"]):
        w.writerow(h)

# Daily aggregates
daily_path = os.path.join(OUT_DIR, "edgar_nvda_mentions_daily.csv")
all_dates = sorted(per_day.keys())
with open(daily_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "total", "10K", "10Q", "8K", "other"])
    for d in all_dates:
        forms_count = per_day[d]
        k = forms_count.get("10-K", 0)
        q = forms_count.get("10-Q", 0)
        e = forms_count.get("8-K", 0)
        other = sum(v for k2, v in forms_count.items() if k2 not in ("10-K", "10-Q", "8-K"))
        w.writerow([d, per_day_count[d], k, q, e, other])

print(f"\nWrote {len(all_hits)} hits to {raw_path}")
print(f"Wrote {len(all_dates)} daily aggregates to {daily_path}")
