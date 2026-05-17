"""Phase 9: VIX term structure deep-dive.

Hypotheses:
  H1. VIX/VIX3M (continuous) → NVDA 5d return, 5d realized vol, tail risk
  H2. Backwardation regime (VIX/VIX3M > 1.0) is bearish; contango bullish
  H3. Day-over-day Δ in VIX/VIX3M is itself predictive (turning points)
  H4. Full curve shape: combine VIX9D/VIX and VIX/VIX3M (steep vs flat vs inverted)
  H5. Extreme-percentile thresholds (top/bottom decile of historical ratio)
  H6. Regime-conditional: does it work in both high-vol and low-vol periods?
  H7. Term-ratio overlay with insider buying / BTC corr
  H8. Vol-targeted exposure: position = clip(c / ratio, 0.2, 2.0)
  H9. Mean reversion of ratio itself — fade extremes

Strategy backtests across threshold sweeps, then walk-forward validation of best.
"""
import os
import json
import warnings
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr, ttest_1samp
from sklearn.metrics import roc_auc_score

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned_v2.parquet"))
close = df["nvda_close"]
ret_1d = df["nvda_logret_1d"]

vix     = df["xa_VIX__close"]
vix9d   = df["vix9d_close"]
vix3m   = df["vix3m_close"]
ratio_short = vix9d / vix          # >1 = ultra-short fear premium
ratio_long  = vix  / vix3m         # >1 = backwardation
slope       = vix3m - vix          # contango premium (vol points)
curve_curv  = (vix9d + vix3m)/2 - vix  # mid bar minus VIX, captures convexity

df["vix_ratio_long"]  = ratio_long
df["vix_ratio_short"] = ratio_short
df["vix_slope_3m"]    = slope
df["vix_curve_conv"]  = curve_curv

# Forward windows for return & vol
df["fret_5d"]  = np.log(close.shift(-5)  / close)
df["fret_20d"] = np.log(close.shift(-20) / close)
df["frv_5d"]   = ret_1d.rolling(5).std().shift(-5)
df["log_frv_5d"] = np.log(df["frv_5d"].replace(0, np.nan))
df["tail_5d"]  = (pd.concat([ret_1d.shift(-i) for i in range(1,6)], axis=1).min(axis=1) < -0.03).astype(int)

# ============================================================
# H1: VIX/VIX3M continuous → forward outcomes
# ============================================================
H1 = {}
for tgt in ["fret_5d", "fret_20d", "log_frv_5d", "tail_5d"]:
    data = df[["vix_ratio_long", tgt]].dropna()
    x = data["vix_ratio_long"].values
    y = data[tgt].values
    half = len(data)//2
    rp, _ = pearsonr(x, y)
    rs, _ = spearmanr(x, y)
    rp1, _ = pearsonr(x[:half], y[:half])
    rp2, _ = pearsonr(x[half:], y[half:])
    if tgt == "tail_5d":
        auc_full = roc_auc_score(y, x)
        auc_h1 = roc_auc_score(y[:half], x[:half])
        auc_h2 = roc_auc_score(y[half:], x[half:])
        H1[tgt] = {"pearson": rp, "spearman": rs, "h1": rp1, "h2": rp2,
                   "auc_full": auc_full, "auc_h1": auc_h1, "auc_h2": auc_h2, "n": len(data)}
    else:
        H1[tgt] = {"pearson": rp, "spearman": rs, "h1": rp1, "h2": rp2, "n": len(data)}

print("=== H1: VIX/VIX3M continuous vs forward outcomes ===")
for t, v in H1.items():
    extra = f"AUC_full={v['auc_full']:.3f} (h1 {v['auc_h1']:.3f}, h2 {v['auc_h2']:.3f})" if "auc_full" in v else ""
    print(f"  {t:<14} pearson={v['pearson']:+.3f}  spearman={v['spearman']:+.3f}  "
          f"halves=({v['h1']:+.3f}, {v['h2']:+.3f})  n={v['n']}  {extra}")

# ============================================================
# H2: Backwardation regime
# ============================================================
print("\n=== H2: VIX/VIX3M > 1.0 = backwardation regime ===")
data = df[["vix_ratio_long", "fret_5d", "fret_20d"]].dropna()
back = data["vix_ratio_long"] > 1.0
print(f"  Backwardation: {back.sum()} days ({back.mean()*100:.1f}% of sample)")
for tgt in ["fret_5d", "fret_20d"]:
    in_back  = data[back][tgt]; out_back = data[~back][tgt]
    if len(in_back) < 10: continue
    t_stat, p = ttest_1samp(np.concatenate([in_back.values, -out_back.values]), 0)
    diff_mean = in_back.mean() - out_back.mean()
    print(f"  {tgt}: in-back mean={in_back.mean():+.4f} (n={len(in_back)})  "
          f"out-back mean={out_back.mean():+.4f} (n={len(out_back)})  diff={diff_mean:+.4f}")

# ============================================================
# H3: Δ VIX/VIX3M — turning points
# ============================================================
print("\n=== H3: Day-over-day change in VIX/VIX3M ===")
dratio = ratio_long.diff(1)
data = pd.concat([dratio.rename("dratio"), df["fret_5d"]], axis=1).dropna()
rp, _ = pearsonr(data["dratio"], data["fret_5d"])
rs, _ = spearmanr(data["dratio"], data["fret_5d"])
print(f"  Δ(VIX/VIX3M) vs fret_5d: pearson={rp:+.3f}, spearman={rs:+.3f}, n={len(data)}")

# Δ VIX/VIX3M as classifier for tail risk
data = pd.concat([dratio.rename("dratio"), df["tail_5d"]], axis=1).dropna()
auc = roc_auc_score(data["tail_5d"], data["dratio"])
print(f"  Δ(VIX/VIX3M) AUC for tail_5d: {auc:.3f}")

# ============================================================
# H4: Full curve combination
# ============================================================
print("\n=== H4: Curve shape (combine VIX9D/VIX and VIX/VIX3M) ===")
# Composite "stress score" = (VIX9D/VIX - 1) + (VIX/VIX3M - 1)
df["vix_stress"] = (ratio_short - 1) + (ratio_long - 1)
data = df[["vix_stress", "fret_5d", "log_frv_5d", "tail_5d"]].dropna()
for tgt in ["fret_5d", "log_frv_5d"]:
    rp, _ = pearsonr(data["vix_stress"], data[tgt])
    print(f"  vix_stress vs {tgt}: pearson={rp:+.3f}")
auc = roc_auc_score(data["tail_5d"], data["vix_stress"])
print(f"  vix_stress AUC for tail_5d: {auc:.3f}")

# ============================================================
# H5: Extreme-percentile thresholds
# ============================================================
print("\n=== H5: Extreme-percentile thresholds ===")
for pct in (5, 10, 25, 50, 75, 90, 95):
    threshold = df["vix_ratio_long"].quantile(pct/100)
    above = df["vix_ratio_long"] > threshold
    fret_5d_above = df.loc[above, "fret_5d"].dropna()
    fret_5d_below = df.loc[~above, "fret_5d"].dropna()
    if len(fret_5d_above) < 20: continue
    print(f"  threshold p{pct:>2} ({threshold:.3f}): "
          f"above mean={fret_5d_above.mean():+.4f} (n={len(fret_5d_above)})  "
          f"below mean={fret_5d_below.mean():+.4f} (n={len(fret_5d_below)})")

# ============================================================
# H6: Regime-conditional (high VIX vs low VIX)
# ============================================================
print("\n=== H6: Conditional on VIX regime (split at VIX=20) ===")
high_vix = df["xa_VIX__close"] > 20
for regime_name, mask in [("VIX≤20 (low vol)", ~high_vix), ("VIX>20 (high vol)", high_vix)]:
    data = df[mask][["vix_ratio_long", "fret_5d"]].dropna()
    if len(data) < 50:
        print(f"  {regime_name}: n={len(data)} (skipped)"); continue
    rp, _ = pearsonr(data["vix_ratio_long"], data["fret_5d"])
    print(f"  {regime_name}: corr(ratio, fret_5d)={rp:+.3f}, n={len(data)}")

# ============================================================
# H7: Term-ratio overlay with insider buying
# ============================================================
print("\n=== H7: Combine VIX term + insider buying ===")
# Bullish setup: contango (ratio < 0.95) AND insider net buying in last 20d
buy = (df["insider_net_shares"].fillna(0) > 0).astype(int)
buy_recent = (buy.rolling(20, min_periods=1).max() > 0)
contango = df["vix_ratio_long"] < 0.95
combo = (contango & buy_recent)
data = df.loc[combo, "fret_20d"].dropna()
all_data = df["fret_20d"].dropna()
if len(data) > 20:
    print(f"  Combo (contango + recent buy): n={len(data)}, mean fret_20d={data.mean():+.4f}")
    print(f"  Baseline (all days):           n={len(all_data)}, mean fret_20d={all_data.mean():+.4f}")
    t, p = ttest_1samp(data, all_data.mean())
    print(f"  t-stat vs baseline mean: {t:+.2f}, p={p:.3f}")

# ============================================================
# H8: Vol-targeted exposure
# ============================================================
print("\n=== H8: Vol-targeted exposure ===")
# Position = clip(c / vix_ratio_long, 0.0, 2.0) where c is calibrated
# Idea: when contango (ratio<1), be more long; when backwardation, less.
for c in (0.85, 0.90, 0.95, 1.00, 1.05):
    pos = (c / df["vix_ratio_long"]).clip(0.0, 2.0)
    pos_lag = pos.shift(1).fillna(0)
    strat_ret = pos_lag * ret_1d
    sr = strat_ret.mean() / strat_ret.std() * np.sqrt(252) if strat_ret.std() > 0 else 0
    total = strat_ret.cumsum().iloc[-1]
    print(f"  c={c}: Sharpe={sr:+.2f}, total log-ret={total:+.3f}, avg pos={pos_lag.mean():.2f}")

# ============================================================
# H9: Mean reversion of the ratio itself
# ============================================================
print("\n=== H9: Mean reversion of VIX/VIX3M ===")
# Z-score the ratio with 60d rolling window, test if extremes predict ratio reversal
ratio_z60 = (df["vix_ratio_long"] - df["vix_ratio_long"].rolling(60).mean()) / df["vix_ratio_long"].rolling(60).std()
df["ratio_z60"] = ratio_z60

# When z>2 (extremely high backwardation), does NVDA bounce in next 5d?
extreme_high = ratio_z60 > 2
extreme_low  = ratio_z60 < -2
print(f"  z>2 (extreme stress): {extreme_high.sum()} days  → fret_5d mean: {df.loc[extreme_high, 'fret_5d'].mean():+.4f}")
print(f"  z<-2 (extreme calm):  {extreme_low.sum()} days  → fret_5d mean: {df.loc[extreme_low, 'fret_5d'].mean():+.4f}")

# ============================================================
# STRATEGY GRID: long when ratio < threshold, otherwise cash
# ============================================================

def backtest_threshold(threshold, mode="contango_long"):
    """mode: 'contango_long' = long when ratio < threshold; 'all_modes' tries variants."""
    if mode == "contango_long":
        pos = (df["vix_ratio_long"] < threshold).astype(float)
    elif mode == "contango_long_back_short":
        pos = ((df["vix_ratio_long"] < 0.95).astype(float)
               - (df["vix_ratio_long"] > threshold).astype(float))
    elif mode == "vol_target":
        pos = (0.95 / df["vix_ratio_long"]).clip(0.0, 2.0)
    pos_lag = pos.shift(1).fillna(0)
    strat = pos_lag * ret_1d
    cum = strat.cumsum()
    days = strat.notna().sum()
    sd = strat.std()
    sharpe = strat.mean() / sd * np.sqrt(252) if sd > 0 else 0
    eq = np.exp(cum)
    max_dd = (eq / eq.cummax() - 1).min()
    return {"threshold": threshold, "mode": mode, "sharpe": sharpe,
            "total_log_ret": cum.iloc[-1], "max_dd": max_dd,
            "avg_pos": pos_lag.mean(), "days_long": (pos_lag > 0).sum(),
            "days_short": (pos_lag < 0).sum()}

print("\n=== STRATEGY GRID (long-only when ratio < threshold) ===")
print(f"  {'threshold':>10} {'sharpe':>8} {'logret':>8} {'maxDD':>8} {'avg_pos':>9} {'long_days':>10}")
sweep_results = []
for thr in [0.80, 0.85, 0.88, 0.90, 0.92, 0.95, 0.98, 1.00, 1.02, 1.05]:
    r = backtest_threshold(thr, "contango_long")
    sweep_results.append(r)
    print(f"  {r['threshold']:>10.2f} {r['sharpe']:>+8.2f} {r['total_log_ret']:>+8.2f} "
          f"{r['max_dd']:>+7.2%} {r['avg_pos']:>9.2f} {r['days_long']:>10}")

# Long+short strategy
print(f"\n  long if ratio<0.95, short if ratio>X:")
for thr in [1.00, 1.05, 1.10, 1.15, 1.20, 1.30]:
    r = backtest_threshold(thr, "contango_long_back_short")
    print(f"  shrt>{thr}: sharpe={r['sharpe']:+.2f}  logret={r['total_log_ret']:+.2f}  "
          f"maxDD={r['max_dd']:+.2%}  long_days={r['days_long']}  short_days={r['days_short']}")

# Vol-targeted strategy
print(f"\n  vol-targeted (continuous):")
r = backtest_threshold(0.95, "vol_target")
print(f"    sharpe={r['sharpe']:+.2f}  logret={r['total_log_ret']:+.2f}  maxDD={r['max_dd']:+.2%}  avg_pos={r['avg_pos']:.2f}")

# ============================================================
# Year-by-year robustness
# ============================================================
print("\n=== YEAR-BY-YEAR ROBUSTNESS (vol-target c=0.95) ===")
pos = (0.95 / df["vix_ratio_long"]).clip(0.0, 2.0).shift(1).fillna(0)
strat = pos * ret_1d
bench = ret_1d
results = []
for yr in sorted(df.index.year.unique()):
    mask = df.index.year == yr
    s = strat[mask]; b = bench[mask]
    s_sd = s.std(); b_sd = b.std()
    s_sharpe = s.mean()/s_sd*np.sqrt(252) if s_sd>0 else 0
    b_sharpe = b.mean()/b_sd*np.sqrt(252) if b_sd>0 else 0
    diff_ret = s.sum() - b.sum()
    print(f"  {yr}: strat ret={s.sum():+.3f} (SR {s_sharpe:+.2f}) | bench ret={b.sum():+.3f} (SR {b_sharpe:+.2f}) | diff={diff_ret:+.3f}")
    results.append({"year": yr, "strat_logret": float(s.sum()), "bench_logret": float(b.sum()),
                    "strat_sharpe": float(s_sharpe), "bench_sharpe": float(b_sharpe)})

# ============================================================
# Save results
# ============================================================
yr_df = pd.DataFrame(results)
yr_df.to_csv(os.path.join(RES, "phase9_yearly.csv"), index=False)
sweep_df = pd.DataFrame(sweep_results)
sweep_df.to_csv(os.path.join(RES, "phase9_threshold_sweep.csv"), index=False)
print(f"\nSaved phase9 outputs.")

# Save the position series + equity curve for plotting in report
phase9_strat_curve = strat.cumsum()
benchmark_curve = bench.cumsum()
pd.DataFrame({"vol_target_strat": phase9_strat_curve,
              "benchmark_long_only": benchmark_curve}).to_csv(
    os.path.join(RES, "phase9_equity.csv"))

# Hypothesis log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    for h_name, h_data in H1.items():
        f.write(json.dumps({"phase":"phase9_vix_term","hypothesis":f"H1_VIX/VIX3M_vs_{h_name}",
                            **{k: float(v) if isinstance(v,(int,float,np.floating)) else v for k,v in h_data.items()}})+"\n")
    f.write(json.dumps({"phase":"phase9_vix_term","hypothesis":"vol_target_strategy",
                        "sharpe": float(strat.mean()/strat.std()*np.sqrt(252)),
                        "total_logret": float(strat.sum())})+"\n")
