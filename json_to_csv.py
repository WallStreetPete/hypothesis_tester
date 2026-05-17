import json, csv
from datetime import datetime, timezone

with open(r"C:\Users\Micro\Github\HypothesisTester\nvda_polygon_raw.json") as f:
    data = json.load(f)

rows = data["results"]
out_path = r"C:\Users\Micro\Github\HypothesisTester\NVDA_5yr_polygon.csv"
with open(out_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "open", "high", "low", "close", "vwap", "volume", "transactions"])
    for r in rows:
        date = datetime.fromtimestamp(r["t"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        w.writerow([date, r["o"], r["h"], r["l"], r["c"], r.get("vw", ""), int(r["v"]), r.get("n", "")])

print(f"wrote {len(rows)} rows to {out_path}")
print(f"adjusted: {data.get('adjusted')}")
print(f"first: {datetime.fromtimestamp(rows[-1]['t']/1000, tz=timezone.utc).strftime('%Y-%m-%d')}  close={rows[-1]['c']}")
print(f"last:  {datetime.fromtimestamp(rows[0]['t']/1000, tz=timezone.utc).strftime('%Y-%m-%d')}  close={rows[0]['c']}")
