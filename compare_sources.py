import csv

def load_av(path):
    out = {}
    with open(path) as f:
        r = csv.DictReader(f)
        for row in r:
            close = float(row["close"])
            adj_close = float(row["adjusted_close"])
            factor = adj_close / close if close else 1.0
            out[row["timestamp"]] = {
                "open":  float(row["open"])  * factor,
                "high":  float(row["high"])  * factor,
                "low":   float(row["low"])   * factor,
                "close": adj_close,
                "volume": int(row["volume"]),
            }
    return out

def load_poly(path):
    out = {}
    with open(path) as f:
        r = csv.DictReader(f)
        for row in r:
            out[row["date"]] = {
                "open":  float(row["open"]),
                "high":  float(row["high"]),
                "low":   float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row["volume"]),
            }
    return out

av   = load_av(r"C:\Users\Micro\Github\HypothesisTester\NVDA_5yr_adjusted.csv")
poly = load_poly(r"C:\Users\Micro\Github\HypothesisTester\NVDA_5yr_polygon.csv")

# Date set comparison
av_dates   = set(av.keys())
poly_dates = set(poly.keys())
only_av   = sorted(av_dates - poly_dates)
only_poly = sorted(poly_dates - av_dates)
common    = sorted(av_dates & poly_dates)

print(f"AV rows:    {len(av)}")
print(f"Poly rows:  {len(poly)}")
print(f"Common:     {len(common)}")
print(f"AV-only:    {len(only_av)}  {only_av[:5]}")
print(f"Poly-only:  {len(only_poly)}  {only_poly[:5]}")
print()

# Per-field diff stats
import statistics
fields = ["open","high","low","close","volume"]
print(f"{'field':<8} {'max_rel_diff':>14} {'date':>12} {'mean_rel':>12} {'>1%':>5}  {'>0.1%':>6}")
worst_overall = []
for fld in fields:
    rels = []
    dates_over_1pct = 0
    dates_over_pt1 = 0
    worst = (0, None, None, None)
    for d in common:
        a = av[d][fld]
        p = poly[d][fld]
        if p == 0: continue
        rel = abs(a - p) / abs(p)
        rels.append(rel)
        if rel > 0.01:  dates_over_1pct += 1
        if rel > 0.001: dates_over_pt1 += 1
        if rel > worst[0]:
            worst = (rel, d, a, p)
    print(f"{fld:<8} {worst[0]*100:>13.4f}% {worst[1]:>12} {statistics.mean(rels)*100:>11.4f}% {dates_over_1pct:>5}  {dates_over_pt1:>6}")
    worst_overall.append((fld, worst))

print()
print("Worst-diff examples:")
for fld, (rel, d, a, p) in worst_overall:
    print(f"  {fld:<6} {d}: AV={a:.4f}  Poly={p:.4f}  diff={rel*100:.4f}%")
