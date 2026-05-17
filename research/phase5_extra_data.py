"""Phase 5: Pull additional data via Yahoo.

Adds to alt_data/:
- crypto/: BTC-USD, ETH-USD (GPU demand + risk sentiment proxy)
- vol_surface/: ^VIX9D, ^VIX3M (VIX term structure)
- bond_etfs/: TLT, HYG, LQD (rates + credit risk)
- commodities/: GLD, USO (real-asset / inflation hedge)
- sov_etf/: EWT (Taiwan), EWY (Korea), EWJ (Japan)  — cleaner than individual stocks
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "alt_data"))
from _http import fetch  # type: ignore

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_BASE = os.path.join(ROOT, "alt_data")

START_TS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp())
END_TS   = int(datetime(2026, 5, 16, tzinfo=timezone.utc).timestamp())
YAHOO_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "Chrome/120.0.0.0 Safari/537.36")

GROUPS = {
    "crypto": {
        "BTC-USD": "BTC_USD",
        "ETH-USD": "ETH_USD",
    },
    "vol_surface": {
        "^VIX9D":  "VIX9D",  # short-term VIX
        "^VIX3M":  "VIX3M",  # 3-month VIX
    },
    "bond_etfs": {
        "TLT":  "TLT_20yr_Treasury_ETF",
        "HYG":  "HYG_HiYield_Corp",
        "LQD":  "LQD_InvGrade_Corp",
        "IEF":  "IEF_7-10yr_Treasury",
    },
    "commodities": {
        "GLD":  "GLD_Gold",
        "USO":  "USO_Oil",
        "DBC":  "DBC_Commodities_Basket",
        "URA":  "URA_Uranium_ETF",  # power-demand proxy
    },
    "sov_etfs": {
        "EWT":  "EWT_Taiwan",
        "EWY":  "EWY_Korea",
        "EWJ":  "EWJ_Japan",
        "FXI":  "FXI_China_LargeCap",
        "MCHI": "MCHI_China",
    },
}

def fetch_yahoo(sym):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1={START_TS}&period2={END_TS}&interval=1d")
    body = fetch(url, ua=YAHOO_UA).decode("utf-8")
    import json as _json
    data = _json.loads(body)
    r = data["chart"]["result"][0]
    ts_list = r.get("timestamp", [])
    quote = r["indicators"]["quote"][0]
    adj = r["indicators"].get("adjclose", [{}])
    adj_closes = adj[0].get("adjclose", []) if adj else []
    rows = []
    for i, ts in enumerate(ts_list):
        d = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        c = quote.get("close", [None])[i] if i < len(quote.get("close", [])) else None
        if c is None:
            continue
        rows.append({
            "date": d,
            "open":  quote.get("open",   [None])[i] if i < len(quote.get("open",   [])) else None,
            "high":  quote.get("high",   [None])[i] if i < len(quote.get("high",   [])) else None,
            "low":   quote.get("low",    [None])[i] if i < len(quote.get("low",    [])) else None,
            "close": c,
            "adj_close": adj_closes[i] if i < len(adj_closes) else None,
            "volume":    quote.get("volume", [None])[i] if i < len(quote.get("volume", [])) else None,
        })
    return rows

for group, tickers in GROUPS.items():
    out_dir = os.path.join(OUT_BASE, group)
    os.makedirs(out_dir, exist_ok=True)
    print(f"\n== {group} ==")
    for sym, label in tickers.items():
        try:
            rows = fetch_yahoo(sym)
            if not rows:
                print(f"  {sym}: empty"); continue
            with open(os.path.join(out_dir, f"{label}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["date", "open", "high", "low", "close", "adj_close", "volume"])
                w.writeheader()
                for r in rows:
                    w.writerow(r)
            print(f"  {sym} ({label}): {len(rows)} rows")
            time.sleep(0.4)
        except Exception as e:
            print(f"  {sym}: FAIL {e}")
