"""FINRA RegSHO daily short sale volume for NVDA.

Daily file URL: https://cdn.finra.org/equity/regsho/daily/CNMSshvol{YYYYMMDD}.txt
Pipe-separated. Filter to NVDA, save as CSV.
"""
import csv
import os
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "finra_short_volume")
START = date(2019, 1, 1)
END   = date(2026, 5, 15)
SYMBOL = "NVDA"

os.makedirs(OUT_DIR, exist_ok=True)

rows = []
missing_days = 0
total_days = 0

d = START
while d <= END:
    # Skip weekends quickly
    if d.weekday() >= 5:
        d += timedelta(days=1)
        continue
    total_days += 1
    yyyymmdd = d.strftime("%Y%m%d")
    url = f"https://cdn.finra.org/equity/regsho/daily/CNMSshvol{yyyymmdd}.txt"
    try:
        body = fetch(url, ua="Mozilla/5.0", retries=2, sleep=0.5).decode("utf-8", errors="replace")
        # Header: Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market
        lines = body.strip().splitlines()
        for ln in lines[1:]:
            parts = ln.split("|")
            if len(parts) >= 5 and parts[1] == SYMBOL:
                short_vol = int(parts[2]) if parts[2].isdigit() else 0
                short_exempt = int(parts[3]) if parts[3].isdigit() else 0
                total_vol = int(parts[4]) if parts[4].isdigit() else 0
                ratio = (short_vol / total_vol) if total_vol else 0.0
                rows.append({
                    "date": d.strftime("%Y-%m-%d"),
                    "short_volume": short_vol,
                    "short_exempt_volume": short_exempt,
                    "total_volume": total_vol,
                    "short_ratio": round(ratio, 6),
                })
                break
        time.sleep(0.08)
    except Exception as e:
        missing_days += 1
        # silently skip missing — could be holiday or 404
        pass
    d += timedelta(days=1)
    if total_days % 200 == 0:
        print(f"  ...processed {total_days} weekdays, {len(rows)} hits so far")

out_path = os.path.join(OUT_DIR, "nvda_finra_short_volume.csv")
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "short_volume", "short_exempt_volume", "total_volume", "short_ratio"])
    w.writeheader()
    for r in rows:
        w.writerow(r)

print(f"Wrote {len(rows)} days of NVDA short data to {out_path}")
print(f"  weekdays scanned: {total_days}")
print(f"  missing days:     {missing_days}")
