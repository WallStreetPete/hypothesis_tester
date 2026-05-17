"""FRED macro series via fredgraph CSV endpoint (no API key needed).

NOTE: FRED's TLS stack doesn't play nice with Python's ssl on Windows.
We shell out to curl with --tls-max 1.2 which works reliably.
"""
import csv
import io
import os
import subprocess
import time

OUT_DIR = os.path.join(os.path.dirname(__file__), "fred_macro")
START = "2019-01-01"
END   = "2026-05-15"

SERIES = {
    "DGS10":    "10Y_Treasury_Yield",
    "DTWEXBGS": "Trade_Weighted_USD_Broad",
    "DEXTAUS":  "USD_per_TWD",
    "DEXKOUS":  "USD_per_KRW",
    "DEXJPUS":  "USD_per_JPY",
    "DEXCHUS":  "USD_per_CNY",
    "INDPRO":   "Industrial_Production",
    "IPG3344S": "Semi_and_Electronic_Production",
    "VIXCLS":   "VIX_Close",
    "T10Y2Y":   "10Y_minus_2Y",
    "PPIIDC":   "PPI_Industrial",
    "WALCL":    "Fed_Balance_Sheet",
    "UNRATE":   "Unemployment_Rate",
    "CPIAUCSL": "CPI",
    "DFF":      "Fed_Funds_Effective",
    "M2SL":     "M2_Money_Supply",
}

os.makedirs(OUT_DIR, exist_ok=True)

for series_id, label in SERIES.items():
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START}&coed={END}"
    try:
        result = subprocess.run(
            ["curl", "-sk", "-m", "30", "--tls-max", "1.2",
             "-A", "Mozilla/5.0", url],
            capture_output=True, timeout=45,
        )
        body = result.stdout.decode("utf-8", errors="replace")
        if not body or "," not in body:
            print(f"{series_id} ({label}): empty response (stderr: {result.stderr[:200]!r})")
            continue
        reader = csv.reader(io.StringIO(body))
        rows = list(reader)
        if not rows or len(rows) < 2:
            print(f"{series_id} ({label}): empty")
            continue
        out_path = os.path.join(OUT_DIR, f"{series_id}_{label}.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", "value"])
            for r in rows[1:]:
                if len(r) >= 2:
                    w.writerow([r[0], r[1]])
        print(f"{series_id} ({label}): {len(rows)-1} rows")
        time.sleep(0.3)
    except subprocess.TimeoutExpired:
        print(f"{series_id} ({label}): timeout")
    except Exception as e:
        print(f"{series_id} ({label}): FAIL {e}")
