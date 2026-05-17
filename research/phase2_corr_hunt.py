"""Phase 2: Wide correlation hunt with lag scan + split-sample consistency.

For each feature, scan lags 0..20 days vs forward returns at horizons 1d, 5d, 20d.
At each (feature, lag, horizon), compute Pearson + Spearman corr on full sample,
then on first half and second half separately. The "consistency" filter keeps
only signals where both halves agree on direction AND both exceed a min threshold.

This dramatically reduces false positives from overfitting to one regime.
"""
import os
import json
import sys
import warnings
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, pearsonr

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned.parquet"))
print(f"Loaded: {df.shape}")

TARGETS = ["nvda_fret_1d", "nvda_fret_5d", "nvda_fret_20d"]
LAGS = [0, 1, 2, 3, 5, 7, 10, 15, 20]

FEATURES = [c for c in df.columns
            if c not in TARGETS + ["nvda_close", "nvda_logret_1d"]]

print(f"Targets: {TARGETS}")
print(f"Features: {len(FEATURES)}")
print(f"Lags: {LAGS}")

# Trim heads/tails where targets are NaN
results = []
n = len(df)
mid = n // 2

for feat in FEATURES:
    f = df[feat]
    if f.notna().sum() < 100:
        continue
    for tgt in TARGETS:
        y = df[tgt]
        for lag in LAGS:
            # feature lagged by `lag` days predicts forward return at t
            # i.e. correlate f[t-lag] with y[t]
            x = f.shift(lag)
            joint = pd.concat([x, y], axis=1).dropna()
            if len(joint) < 100:
                continue
            x_arr = joint.iloc[:, 0].values
            y_arr = joint.iloc[:, 1].values
            # Skip constant features
            if np.nanstd(x_arr) == 0:
                continue
            try:
                rp_full, _ = pearsonr(x_arr, y_arr)
                rs_full, _ = spearmanr(x_arr, y_arr)
            except Exception:
                continue
            # Split-sample
            half = len(joint) // 2
            try:
                rp1, _ = pearsonr(x_arr[:half], y_arr[:half])
                rp2, _ = pearsonr(x_arr[half:], y_arr[half:])
                rs1, _ = spearmanr(x_arr[:half], y_arr[:half])
                rs2, _ = spearmanr(x_arr[half:], y_arr[half:])
            except Exception:
                rp1 = rp2 = rs1 = rs2 = np.nan
            consistent = (np.sign(rp1) == np.sign(rp2)) and (np.sign(rp_full) == np.sign(rp1))
            min_half_corr = min(abs(rp1), abs(rp2)) if not (np.isnan(rp1) or np.isnan(rp2)) else 0
            results.append({
                "feature": feat,
                "target": tgt,
                "lag": lag,
                "n": len(joint),
                "pearson": rp_full,
                "spearman": rs_full,
                "pearson_h1": rp1,
                "pearson_h2": rp2,
                "spearman_h1": rs1,
                "spearman_h2": rs2,
                "consistent_sign": consistent,
                "min_half_abs_pearson": min_half_corr,
            })

R = pd.DataFrame(results)
print(f"\nComputed {len(R)} (feature × target × lag) cells")

R["abs_pearson"] = R["pearson"].abs()
R["abs_spearman"] = R["spearman"].abs()

# Save full
R.to_csv(os.path.join(RES, "phase2_corr_full.csv"), index=False)
print(f"Saved full grid: {os.path.join(RES, 'phase2_corr_full.csv')}")

# ============================================================
# Filter: significant + consistent across halves
# ============================================================

# A signal is "interesting" if:
#  - |pearson_full| > 0.07 (above noise for n~1200)
#  - sign matches in both halves
#  - min_half_abs > 0.04 (each half independently shows the effect)

filt = R[(R["abs_pearson"] > 0.07) &
         (R["consistent_sign"]) &
         (R["min_half_abs_pearson"] > 0.04)].copy()

filt = filt.sort_values("abs_pearson", ascending=False)

print(f"\n=== Top consistent signals ({len(filt)} pass filter) ===\n")
top = filt.head(40)
for _, row in top.iterrows():
    print(f"  {row['feature']:<55} tgt={row['target']:<14} lag={int(row['lag']):>2}  "
          f"r={row['pearson']:+.3f}  rho={row['spearman']:+.3f}  "
          f"h1/h2=({row['pearson_h1']:+.2f}, {row['pearson_h2']:+.2f})")

filt.to_csv(os.path.join(RES, "phase2_corr_filtered.csv"), index=False)

# Best-per-feature (pick best lag/target for each feature, then sort)
best_per_feat = (R[R["consistent_sign"]]
                 .sort_values("abs_pearson", ascending=False)
                 .drop_duplicates("feature")
                 .sort_values("abs_pearson", ascending=False))
best_per_feat.to_csv(os.path.join(RES, "phase2_best_per_feature.csv"), index=False)

print(f"\nTop 20 best-per-feature (any horizon, any lag, consistent sign):")
for _, row in best_per_feat.head(20).iterrows():
    print(f"  {row['feature']:<55} tgt={row['target']:<14} lag={int(row['lag']):>2}  "
          f"r={row['pearson']:+.3f}")

# Hypothesis log
hyp_log = os.path.join(RES, "hypotheses.jsonl")
with open(hyp_log, "a") as f:
    for _, row in top.head(30).iterrows():
        h = {
            "phase": "phase2_corr_hunt",
            "hypothesis": f"{row['feature']} at lag {int(row['lag'])} predicts {row['target']}",
            "pearson": float(row["pearson"]),
            "spearman": float(row["spearman"]),
            "consistent": bool(row["consistent_sign"]),
            "n": int(row["n"]),
            "verdict": "candidate" if abs(row["pearson"]) > 0.1 else "weak_but_consistent",
        }
        f.write(json.dumps(h) + "\n")

print(f"\nWrote hypotheses to {hyp_log}")
