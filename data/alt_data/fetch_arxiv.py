"""arXiv daily AI paper counts, chunked by quarter to dodge the 10k-result cap."""
import csv
import os
import sys
import time
import xml.etree.ElementTree as ET

# Unbuffer stdout so progress is visible
sys.stdout.reconfigure(line_buffering=True)
from collections import defaultdict
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "arxiv_ai_papers")
CATEGORIES = ["cs.LG", "cs.AI", "cs.CV", "cs.CL"]
NS = {"atom": "http://www.w3.org/2005/Atom"}

os.makedirs(OUT_DIR, exist_ok=True)

# Build list of (year, quarter_start_str, quarter_end_str) for 2019Q1 → 2026Q2
chunks = []
for year in range(2019, 2027):
    for q_start_month in (1, 4, 7, 10):
        if year == 2026 and q_start_month > 4:
            break
        q_end_month = q_start_month + 2
        # Use the last day-ish; arXiv accepts YYYYMMDDHHMM
        end_day = {3: 31, 6: 30, 9: 30, 12: 31}[q_end_month]
        start = f"{year:04d}{q_start_month:02d}010000"
        end   = f"{year:04d}{q_end_month:02d}{end_day:02d}2359"
        if start > "202605152359":
            continue
        if end > "202605152359":
            end = "202605152359"
        chunks.append((f"{year}Q{(q_start_month-1)//3+1}", start, end))

print(f"Will query {len(chunks)} quarters × {len(CATEGORIES)} cats = {len(chunks)*len(CATEGORIES)} calls")
print(f"Estimated time at 3s pacing: {len(chunks)*len(CATEGORIES)*3/60:.1f} min")

counts_per_cat_per_day = {cat: defaultdict(int) for cat in CATEGORIES}
errors = []

for cat in CATEGORIES:
    print(f"\n=== {cat} ===")
    for label, start, end in chunks:
        # Paginate within quarter if needed (rare, but possible for big cats in big years)
        page = 0
        page_size = 1000
        chunk_total = 0
        while True:
            offset = page * page_size
            query = f"cat:{cat}+AND+submittedDate:[{start}+TO+{end}]"
            url = (f"http://export.arxiv.org/api/query?"
                   f"search_query={query}"
                   f"&start={offset}&max_results={page_size}"
                   f"&sortBy=submittedDate&sortOrder=ascending")
            try:
                body = fetch(url, ua="Mozilla/5.0").decode("utf-8", errors="replace")
                root = ET.fromstring(body)
            except Exception as e:
                errors.append((cat, label, page, str(e)))
                print(f"  {cat} {label} page {page}: error {e}")
                break
            entries = root.findall("atom:entry", NS)
            if not entries:
                break
            for entry in entries:
                p = entry.find("atom:published", NS)
                if p is not None and p.text:
                    day = p.text.strip()[:10]
                    counts_per_cat_per_day[cat][day] += 1
            chunk_total += len(entries)
            if len(entries) < page_size:
                break
            page += 1
            if page > 12:  # 12k cap per quarter is plenty
                break
            time.sleep(1.5)
        print(f"  {cat} {label}: {chunk_total} papers")
        time.sleep(3.1)

# Build merged daily CSV
all_days = set()
for cat in CATEGORIES:
    all_days.update(counts_per_cat_per_day[cat].keys())
all_days = sorted(d for d in all_days if "2019-01-01" <= d <= "2026-05-15")

out_path = os.path.join(OUT_DIR, "arxiv_daily_counts.csv")
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date"] + [c.replace(".", "_") for c in CATEGORIES] + ["total"])
    for d in all_days:
        row = [d]
        total = 0
        for cat in CATEGORIES:
            n = counts_per_cat_per_day[cat].get(d, 0)
            row.append(n)
            total += n
        row.append(total)
        w.writerow(row)

print(f"\nWrote {len(all_days)} day rows to {out_path}")
for cat in CATEGORIES:
    print(f"  {cat}: {sum(counts_per_cat_per_day[cat].values())} papers, {len(counts_per_cat_per_day[cat])} unique dates")
if errors:
    print(f"\n{len(errors)} errors")
