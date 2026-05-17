"""Walk every CSV under alt_data/ and validate the date column.

Reference format: YYYY-MM-DD (10 chars, matching NVDA_5yr_polygon.csv).
"""
import csv
import os
import re
from collections import defaultdict

ALT_ROOT = os.path.dirname(__file__)
DATE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Names of columns that are or should be the canonical date column.
DATE_COL_CANDIDATES = [
    "date", "filed_date", "transaction_date", "publication_date",
    "filed", "filing_date", "timestamp", "as_of",
]

results = []
for dirpath, dirs, files in os.walk(ALT_ROOT):
    for fname in files:
        if not fname.endswith(".csv"):
            continue
        path = os.path.join(dirpath, fname)
        rel = os.path.relpath(path, ALT_ROOT)
        try:
            with open(path, encoding="utf-8") as f:
                reader = csv.reader(f)
                header = next(reader, None)
                if not header:
                    results.append((rel, "empty", "", 0, 0))
                    continue
                # find first matching date column
                date_col = None
                for cand in DATE_COL_CANDIDATES:
                    if cand in header:
                        date_col = cand
                        break
                if date_col is None:
                    results.append((rel, "no_date_col", "|".join(header[:6]), 0, 0))
                    continue
                idx = header.index(date_col)
                bad = 0
                total = 0
                sample_bad = None
                for row in reader:
                    if not row or idx >= len(row):
                        continue
                    total += 1
                    v = row[idx]
                    if not v:
                        continue  # allow blank for some non-trading rows
                    if not DATE_RX.match(v):
                        bad += 1
                        if sample_bad is None:
                            sample_bad = v
                results.append((rel, "ok" if bad == 0 else "bad", date_col, total, bad))
        except Exception as e:
            results.append((rel, f"error:{e}", "", 0, 0))

# Group by folder
print(f"{'file':<70} {'date_col':<22} {'rows':>7} {'bad':>5}  status")
print("-" * 120)
ok_count = bad_count = nocol_count = 0
for rel, status, col, total, bad in sorted(results):
    if status == "ok":
        ok_count += 1
        marker = "OK"
    elif status == "no_date_col":
        nocol_count += 1
        marker = "no date column!"
    elif status.startswith("bad"):
        bad_count += 1
        marker = f"BAD ({bad} non-iso dates)"
    else:
        marker = status
    print(f"{rel:<70} {col:<22} {total:>7} {bad:>5}  {marker}")

print()
print(f"Total CSVs: {len(results)}  |  OK: {ok_count}  |  Bad format: {bad_count}  |  No date col: {nocol_count}")
