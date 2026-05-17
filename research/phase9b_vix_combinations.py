"""Phase 9b: Push harder on VIX-term-based strategies.

Specifically:
  V1. Proper inverse-vol position sizing (position = target_vol / predicted_vol)
  V2. Tail-risk filter using VIX term — cash-out when stress signal extreme
  V3. Combine VIX term + BTC corr (best two stable signals)
  V4. Bullish-backwardation contrarian: long extra during extreme fear (ratio z-score top)
  V5. Lag scan on VIX term (test VIX-term 1-10 days ago)
  V6. Z-score-based VIX term (rather than raw ratio): normalize for drift
"""
import os
import json
import warnings
import numpy as np
import pandas as pd

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned_v2.parquet"))
close = df["nvda_close"]
ret_1d = df["nvda_logret_1d"]

# ============================================================
# V1: inverse-vol position sizing
# Predict vol with simple AR model: lagged abs return, lagged VIX/VIX3M
# Use lookahead-free 60d rolling vol
# ============================================================

print("=== V1: Inverse-vol position sizing ===")
realized_vol_60d = ret_1d.rolling(60).std()  # backward-looking 60d vol
# Position = target_vol / realized_vol, capped
target_vol_ann = 0.30  # 30% annualized = ~1.9% daily
target_vol_daily = target_vol_ann / np.sqrt(252)
pos_v1 = (target_vol_daily / realized_vol_60d).clip(0.0, 2.0)
pos_v1_lag = pos_v1.shift(1).fillna(0)
strat_v1 = pos_v1_lag * ret_1d

# Stats
def stats(strat, label):
    sd = strat.std()
    days = strat.notna().sum()
    sr = strat.mean()/sd*np.sqrt(252) if sd>0 else 0
    cum = strat.cumsum()
    eq = np.exp(cum.fillna(method="ffill").fillna(0))
    dd = (eq/eq.cummax() - 1).min()
    total_ret = cum.iloc[-1]
    ann_ret = np.exp(total_ret / (days/252)) - 1 if days > 0 else 0
    return {"label": label, "sharpe": float(sr), "max_dd": float(dd),
            "total_logret": float(total_ret), "ann_ret": float(ann_ret),
            "n_days": int(days)}

print(f"  V1 (vol-target 30% ann via 60d realized): {stats(strat_v1, 'V1')}")
# Variants with different target vols
for tv in (0.20, 0.25, 0.30, 0.40, 0.50):
    tdaily = tv / np.sqrt(252)
    p = (tdaily / realized_vol_60d).clip(0.0, 2.0).shift(1).fillna(0)
    s = p * ret_1d
    sd = s.std()
    sr = s.mean()/sd*np.sqrt(252) if sd>0 else 0
    print(f"    target_vol={tv:.0%}  Sharpe={sr:+.2f}  avg_pos={p.mean():.2f}  total_logret={s.sum():+.2f}")

# ============================================================
# V2: Tail-risk filter — cash-out on stress
# ============================================================
print("\n=== V2: Tail-risk filter via VIX term stress ===")
# Column names in aligned_v2.parquet are vix_term_9d_vix and vix_term_vix_3m
stress = (df["vix_term_9d_vix"] - 1) + (df["vix_term_vix_3m"] - 1)  # vix_stress from p6
# When stress > threshold, go to cash
for thr in (-0.10, -0.05, 0.0, 0.05, 0.10, 0.15):
    pos = (stress < thr).astype(float)
    pos_lag = pos.shift(1).fillna(0)
    s = pos_lag * ret_1d
    sd = s.std()
    sr = s.mean()/sd*np.sqrt(252) if sd>0 else 0
    cum = s.cumsum()
    days_long = (pos_lag > 0).sum()
    eq = np.exp(cum.fillna(method="ffill").fillna(0))
    dd = (eq/eq.cummax() - 1).min()
    print(f"  stress<{thr:+.2f}: SR={sr:+.2f}  logret={cum.iloc[-1]:+.2f}  DD={dd:+.2%}  long_days={days_long}")

# ============================================================
# V3: VIX term + BTC corr combo
# ============================================================
print("\n=== V3: VIX term + BTC corr combination ===")
btc_corr = df["btc_nvda_corr_30d"]
ratio = df["vix_term_vix_3m"]  # VIX / VIX3M
# Bullish stack: ratio < 1.0 AND btc_corr < 0.4
bullish = (ratio < 1.0) & (btc_corr < 0.4)
# Bearish stack: ratio > 1.05 AND btc_corr > 0.5 (rare)
bearish = (ratio > 1.05) & (btc_corr > 0.5)

pos = pd.Series(0.0, index=df.index)
pos[bullish] = 1.0
pos[bearish] = -0.5
pos_lag = pos.shift(1).fillna(0)
s = pos_lag * ret_1d
print(f"  V3 combined (long_bull/short_bear): {stats(s, 'V3_combo')}")
print(f"    long-days={(pos_lag>0).sum()}, short-days={(pos_lag<0).sum()}, flat-days={(pos_lag==0).sum()}")

# Variant: just long when bullish (no short)
pos2 = bullish.astype(float)
pos2_lag = pos2.shift(1).fillna(0)
s2 = pos2_lag * ret_1d
print(f"  V3b (only-long-bullish-stack): {stats(s2, 'V3_long_only')}")

# Variant: full-long otherwise, half on bullish overlay
pos3 = pd.Series(1.0, index=df.index)
pos3[~bullish & (ratio > 1.0)] = 0.5
pos3_lag = pos3.shift(1).fillna(0)
s3 = pos3_lag * ret_1d
print(f"  V3c (1.0 long default, 0.5 when backwardation): {stats(s3, 'V3_dampen')}")

# ============================================================
# V4: Bullish-backwardation contrarian — go EXTRA long during extreme fear
# ============================================================
print("\n=== V4: Bullish backwardation (go 1.5x long when ratio top-percentile) ===")
for pct in (90, 92, 95, 97):
    threshold = ratio.quantile(pct/100)
    pos = pd.Series(1.0, index=df.index)
    pos[ratio > threshold] = 1.5
    pos_lag = pos.shift(1).fillna(0)
    s = pos_lag * ret_1d
    sd = s.std()
    sr = s.mean()/sd*np.sqrt(252) if sd>0 else 0
    extra_days = (pos_lag == 1.5).sum()
    cum = s.cumsum()
    print(f"  ratio>p{pct} ({threshold:.3f}): SR={sr:+.2f}  logret={cum.iloc[-1]:+.2f}  extra_long_days={extra_days}")

# ============================================================
# V5: Lag scan on VIX term ratio
# ============================================================
print("\n=== V5: Lag scan on VIX/VIX3M for tail_5d and fret_5d ===")
# tail prediction
df["tail_5d"] = (pd.concat([ret_1d.shift(-i) for i in range(1,6)], axis=1).min(axis=1) < -0.03).astype(int)
from sklearn.metrics import roc_auc_score
for lag in range(0, 11):
    data = pd.concat([ratio.shift(lag).rename("x"), df["tail_5d"].rename("y")], axis=1).dropna()
    if len(data) < 100: continue
    auc = roc_auc_score(data["y"], data["x"])
    print(f"  lag={lag:>2}: AUC(tail_5d)={auc:.3f}, n={len(data)}")

# ============================================================
# V6: Z-scored VIX term
# ============================================================
print("\n=== V6: Z-scored VIX term (60d rolling z) ===")
ratio_z = (ratio - ratio.rolling(60, min_periods=20).mean()) / ratio.rolling(60, min_periods=20).std()
# Test corr
data = pd.concat([ratio_z, df["log_frv_5d"] if "log_frv_5d" in df.columns else
                  pd.Series(np.log(ret_1d.rolling(5).std().shift(-5).replace(0, np.nan)),
                            index=df.index, name="log_frv_5d")], axis=1).dropna()
data.columns = ["ratio_z", "log_frv_5d"]
print(f"  corr(ratio_z, log_frv_5d) = {data['ratio_z'].corr(data['log_frv_5d']):+.3f}, n={len(data)}")

# Strategy: short bias when ratio_z > 2 (extreme stress relative to recent history)
fret_5d = np.log(close.shift(-5) / close)
data = pd.concat([ratio_z.rename("z"), fret_5d.rename("y")], axis=1).dropna()
extreme_high = data["z"] > 2
extreme_low = data["z"] < -2
print(f"  z>+2 (extreme stress): n={extreme_high.sum()}, fret_5d mean={data.loc[extreme_high, 'y'].mean():+.4f}")
print(f"  z<-2 (extreme calm):  n={extreme_low.sum()}, fret_5d mean={data.loc[extreme_low, 'y'].mean():+.4f}")
print(f"  all days:             n={len(data)}, fret_5d mean={data['y'].mean():+.4f}")

# Strategy: 1.5x when extreme stress (contrarian), 1.0 when normal, 0.5 when extreme calm (mean revert)
pos_v6 = pd.Series(1.0, index=ratio_z.index)
pos_v6[ratio_z > 2.0] = 1.5
pos_v6[ratio_z < -2.0] = 0.5
pos_v6_lag = pos_v6.shift(1).fillna(0)
strat_v6 = pos_v6_lag * ret_1d
print(f"  V6 strategy: {stats(strat_v6, 'V6_zscore')}")

# ============================================================
# Compare to long-only
# ============================================================
print("\n=== BENCHMARK ===")
print(f"  long-only NVDA: {stats(ret_1d, 'benchmark')}")

# ============================================================
# Best of breed: combine V1 (vol-target) + V3b (bullish stack overlay)
# ============================================================
print("\n=== BEST-OF-BREED: vol-target + bullish stack overlay ===")
# Base position: V1 (inverse-vol)
target_vol_daily = 0.30 / np.sqrt(252)
base_pos = (target_vol_daily / realized_vol_60d).clip(0.0, 2.0)
# Boost when bullish stack flags
overlay = ((ratio < 1.0) & (btc_corr < 0.4)).astype(float) * 0.3  # +30% extra weight
final_pos = (base_pos + overlay).clip(0, 2.5)
final_pos_lag = final_pos.shift(1).fillna(0)
strat_final = final_pos_lag * ret_1d
print(f"  best-of-breed: {stats(strat_final, 'best_of_breed')}")
print(f"    avg pos: {final_pos_lag.mean():.2f}")

# Save best strategy curve
pd.DataFrame({
    "vol_target_30pct": strat_v1.cumsum(),
    "btc_decoupled_vix_contango": s2.cumsum(),
    "best_of_breed": strat_final.cumsum(),
    "benchmark": ret_1d.cumsum(),
}).to_csv(os.path.join(RES, "phase9b_strategies.csv"))

# Hypothesis log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    for label, strat in [("V1_voltarget_30pct", strat_v1),
                          ("V3_long_only_bullish_stack", s2),
                          ("V3_combo_long_short", s),
                          ("V6_zscore_dynamic", strat_v6),
                          ("BestOfBreed_vt_plus_overlay", strat_final)]:
        st = stats(strat, label)
        f.write(json.dumps({"phase":"phase9b_vix_combinations", **st})+"\n")
