"""Cross-asset prices via Yahoo Finance chart JSON API (free, no key).

Stooq fallback was retired because Stooq now requires a captcha-issued API key.
Yahoo's /v8/finance/chart endpoint is keyless and reliable for daily bars.
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "cross_asset_prices")
START_TS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp())
END_TS   = int(datetime(2026, 5, 16, tzinfo=timezone.utc).timestamp())

# Yahoo Finance symbol conventions:
#  US stocks/ETFs: just the ticker
#  Taiwan: code + .TW
#  Japan: code + .T
#  Korea: code + .KS (KOSPI)
#  Indices: ^prefix
#  FX: pair=X (e.g. TWD=X means USD/TWD)
TICKERS = {
    # US semis & related
    "TSM":   "TSM_TSMC_ADR",
    "AMD":   "AMD",
    "MU":    "MU_Micron",
    "AVGO":  "AVGO_Broadcom",
    "ASML":  "ASML",
    "ARM":   "ARM",
    "SMH":   "SMH_ETF",
    "SOXX":  "SOXX_ETF",
    "SOXL":  "SOXL_3x_ETF",
    "AIQ":   "AIQ_AI_ETF",
    "BOTZ":  "BOTZ_robotics_ETF",
    "QQQ":   "QQQ",
    "SPY":   "SPY",
    "NVDA":  "NVDA_yahoo",  # cross-check vs polygon
    # US indices
    "^SOX":  "SOX_PhilSemi_Index",
    "^NDX":  "NDX_Nasdaq100",
    "^GSPC": "SPX_SP500",
    "^VIX":  "VIX",
    "^IRX":  "Treasury_13W",
    # Taiwan supply chain
    "2330.TW":  "TSMC_TW",
    "3711.TW":  "ASE_Tech",
    "2317.TW":  "Hon_Hai_Foxconn",
    "2382.TW":  "Quanta",
    "3231.TW":  "Wistron",
    "6669.TW":  "Wiwynn",
    "3037.TW":  "Unimicron",
    "2454.TW":  "MediaTek",
    "2303.TW":  "UMC",
    "2308.TW":  "Delta_Electronics",
    # Japan (Yahoo uses .T)
    "8035.T":   "Tokyo_Electron",
    "6857.T":   "Advantest",
    "6920.T":   "Lasertec",
    "4063.T":   "Shin_Etsu",
    "3436.T":   "Sumco",
    "6146.T":   "Disco",
    # Korea (.KS for KOSPI)
    "005930.KS": "Samsung_Electronics",
    "000660.KS": "SK_Hynix",
    # FX — Yahoo uses pair=X. CCY=X means USD/CCY (1 USD = X CCY)
    "TWD=X":   "FX_USD_per_TWD",
    "KRW=X":   "FX_USD_per_KRW",
    "JPY=X":   "FX_USD_per_JPY",
    "CNY=X":   "FX_USD_per_CNY",
    "DX-Y.NYB": "FX_DXY_DollarIndex",
}

os.makedirs(OUT_DIR, exist_ok=True)

YAHOO_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

ok, fail = [], []
for sym, label in TICKERS.items():
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1={START_TS}&period2={END_TS}"
           f"&interval=1d&events=div%2Csplit")
    try:
        body = fetch(url, ua=YAHOO_UA).decode("utf-8")
        data = json.loads(body)
        result = data.get("chart", {}).get("result")
        if not result:
            err = data.get("chart", {}).get("error", {})
            fail.append((sym, label, f"empty: {err}"))
            continue
        r = result[0]
        timestamps = r.get("timestamp", [])
        quote = r.get("indicators", {}).get("quote", [{}])[0]
        opens   = quote.get("open",   [])
        highs   = quote.get("high",   [])
        lows    = quote.get("low",    [])
        closes  = quote.get("close",  [])
        volumes = quote.get("volume", [])
        adj = r.get("indicators", {}).get("adjclose", [{}])
        adj_closes = adj[0].get("adjclose", []) if adj else []

        if not timestamps:
            fail.append((sym, label, "no timestamps"))
            continue

        out_path = os.path.join(OUT_DIR, f"{label}.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close", "adj_close", "volume"])
            for i, ts in enumerate(timestamps):
                d = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                o = opens[i]   if i < len(opens)   else None
                h = highs[i]   if i < len(highs)   else None
                l = lows[i]    if i < len(lows)    else None
                c = closes[i]  if i < len(closes)  else None
                a = adj_closes[i] if i < len(adj_closes) else None
                v = volumes[i] if i < len(volumes) else None
                if c is None:
                    continue  # gaps
                w.writerow([d,
                            "" if o is None else round(o, 6),
                            "" if h is None else round(h, 6),
                            "" if l is None else round(l, 6),
                            round(c, 6),
                            "" if a is None else round(a, 6),
                            "" if v is None else int(v)])
        ok.append((sym, label, len(timestamps)))
        time.sleep(0.4)
    except Exception as e:
        fail.append((sym, label, str(e)))

print(f"OK:   {len(ok)} tickers")
for s, l, n in ok:
    print(f"   {s:<14} {l:<28} {n} rows")
if fail:
    print(f"\nFAIL: {len(fail)} tickers")
    for s, l, e in fail:
        print(f"   {s:<14} {l:<28} {e}")
