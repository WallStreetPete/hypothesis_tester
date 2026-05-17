"""Yahoo-sourced macro substitutes for the FRED series we couldn't pull.

FRED's CSV endpoint reset connections / blocked our IP after a few requests.
Yahoo carries the daily-frequency macro signals we actually need for NVDA
prediction: treasury yields across the curve, plus the already-covered VIX/DXY/FX.
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "fred_macro")
os.makedirs(OUT_DIR, exist_ok=True)

START_TS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp())
END_TS   = int(datetime(2026, 5, 16, tzinfo=timezone.utc).timestamp())

TICKERS = {
    "^TNX":  "10Y_Treasury_Yield_yahoo",
    "^FVX":  "5Y_Treasury_Yield_yahoo",
    "^TYX":  "30Y_Treasury_Yield_yahoo",
    "^IRX":  "13W_Treasury_Yield_yahoo",  # also in cross-asset; keep for macro folder
}

YAHOO_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "Chrome/120.0.0.0 Safari/537.36")

for sym, label in TICKERS.items():
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1={START_TS}&period2={END_TS}&interval=1d")
    try:
        body = fetch(url, ua=YAHOO_UA).decode("utf-8")
        data = json.loads(body)
        r = data["chart"]["result"][0]
        ts_list = r.get("timestamp", [])
        closes = r["indicators"]["quote"][0].get("close", [])
        out_path = os.path.join(OUT_DIR, f"{label}.csv")
        n = 0
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", "value"])
            for i, ts in enumerate(ts_list):
                c = closes[i] if i < len(closes) else None
                if c is None:
                    continue
                d = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                w.writerow([d, round(c, 4)])
                n += 1
        print(f"{sym} ({label}): {n} rows")
        time.sleep(0.4)
    except Exception as e:
        print(f"{sym} ({label}): FAIL {e}")

# Compute yield-curve spread 10Y - 2Y as a derived feature using ^TNX and ^FVX
# (well, 5Y not 2Y — but 5Y is the closest Yahoo equivalent without scraping)
# Actually Yahoo doesn't carry a 2Y constant-maturity ticker; we'll skip the spread.
print("\nNote: T10Y2Y / monthly macros (CPI, IP, M2 etc) need FRED API key — skipped.")
