"""Phase 9c: Stress-test the V6 z-scored VIX term contrarian.

1. Sensitivity to z-score window (30/60/90/120 days)
2. Sensitivity to z thresholds (1.5/2.0/2.5/3.0)
3. Year-by-year breakdown
4. Transaction cost analysis (bps per trade)
5. Walk-forward validation (in-sample optimize, out-of-sample test)
6. Position-frequency analysis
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
ret_1d = df["nvda_logret_1d"]
ratio = df["vix_term_vix_3m"]


def run_v6(window, z_high, z_low, scale_high=1.5, scale_low=0.5, tc_bps=0):
    """Run V6-style strategy and return stats."""
    z = (ratio - ratio.rolling(window, min_periods=20).mean()) / ratio.rolling(window, min_periods=20).std()
    pos = pd.Series(1.0, index=df.index)
    pos[z > z_high] = scale_high
    pos[z < z_low]  = scale_low
    pos_lag = pos.shift(1).fillna(0)
    # Transaction costs
    if tc_bps > 0:
        turnover = pos_lag.diff().abs().fillna(0)
        cost = turnover * tc_bps / 10000
    else:
        cost = 0
    strat = pos_lag * ret_1d - cost
    sd = strat.std()
    days = strat.notna().sum()
    sr = strat.mean() / sd * np.sqrt(252) if sd > 0 else 0
    cum = strat.cumsum()
    eq = np.exp(cum.fillna(method="ffill").fillna(0))
    dd = (eq / eq.cummax() - 1).min()
    total_ret = cum.iloc[-1]
    ann_ret = np.exp(total_ret / (days/252)) - 1 if days > 0 else 0
    n_trades = int((pos_lag.diff().abs() > 0.01).sum())
    return dict(sharpe=float(sr), max_dd=float(dd), total_logret=float(total_ret),
                ann_ret=float(ann_ret), n_trades=n_trades, avg_pos=float(pos_lag.mean()))


def benchmark_stats(tc_bps=0):
    # Long-only with no rebalancing (TC = 0 essentially)
    strat = ret_1d
    sd = strat.std()
    days = strat.notna().sum()
    sr = strat.mean() / sd * np.sqrt(252) if sd > 0 else 0
    cum = strat.cumsum()
    eq = np.exp(cum.fillna(method="ffill").fillna(0))
    dd = (eq / eq.cummax() - 1).min()
    return dict(sharpe=float(sr), max_dd=float(dd), total_logret=float(cum.iloc[-1]),
                ann_ret=float(np.exp(cum.iloc[-1]/(days/252))-1))


bench = benchmark_stats()
print(f"BENCHMARK long-only: SR={bench['sharpe']:+.2f}  logret={bench['total_logret']:+.2f}  "
      f"DD={bench['max_dd']:+.2%}  annret={bench['ann_ret']:+.1%}")

# ============================================================
# 1. Sensitivity to z-score window
# ============================================================
print("\n=== Sensitivity: z-score window (z_high=2, z_low=-2) ===")
for win in (20, 30, 60, 90, 120, 180, 252):
    r = run_v6(win, 2.0, -2.0)
    print(f"  window={win:>4}d: SR={r['sharpe']:+.2f}  logret={r['total_logret']:+.2f}  "
          f"DD={r['max_dd']:+.2%}  trades={r['n_trades']}  avg_pos={r['avg_pos']:.2f}")

# ============================================================
# 2. Sensitivity to z thresholds
# ============================================================
print("\n=== Sensitivity: z thresholds (window=60d) ===")
print(f"  {'z_high':>7} {'z_low':>7} {'sharpe':>7} {'logret':>8} {'maxDD':>8} {'trades':>7} {'avg_pos':>8}")
for zh in (1.0, 1.5, 2.0, 2.5, 3.0):
    for zl in (-1.0, -1.5, -2.0, -2.5):
        r = run_v6(60, zh, zl)
        print(f"  {zh:>7.1f} {zl:>7.1f} {r['sharpe']:>+7.2f} {r['total_logret']:>+8.2f} "
              f"{r['max_dd']:>+7.2%} {r['n_trades']:>7} {r['avg_pos']:>8.2f}")

# ============================================================
# 3. Year-by-year
# ============================================================
print("\n=== Year-by-year (window=60d, z=2/-2) ===")
z = (ratio - ratio.rolling(60, min_periods=20).mean()) / ratio.rolling(60, min_periods=20).std()
pos = pd.Series(1.0, index=df.index)
pos[z > 2.0] = 1.5
pos[z < -2.0] = 0.5
pos_lag = pos.shift(1).fillna(0)
strat = pos_lag * ret_1d

yr_rows = []
for yr in sorted(df.index.year.unique()):
    mask = df.index.year == yr
    s = strat[mask]; b = ret_1d[mask]
    s_sd = s.std(); b_sd = b.std()
    s_sr = s.mean()/s_sd*np.sqrt(252) if s_sd>0 else 0
    b_sr = b.mean()/b_sd*np.sqrt(252) if b_sd>0 else 0
    s_high = (pos_lag[mask] == 1.5).sum()
    s_low  = (pos_lag[mask] == 0.5).sum()
    print(f"  {yr}: strat ret={s.sum():+.3f} (SR {s_sr:+.2f}) | bench {b.sum():+.3f} (SR {b_sr:+.2f}) | "
          f"diff={s.sum()-b.sum():+.3f}  high-days={s_high}  low-days={s_low}")
    yr_rows.append({"year": yr, "strat_logret": float(s.sum()), "bench_logret": float(b.sum()),
                    "strat_sharpe": float(s_sr), "bench_sharpe": float(b_sr),
                    "high_days": int(s_high), "low_days": int(s_low)})

# ============================================================
# 4. Transaction costs
# ============================================================
print("\n=== Transaction cost sensitivity (window=60d, z=2/-2) ===")
for tc in (0, 1, 2, 5, 10, 20, 50):
    r = run_v6(60, 2.0, -2.0, tc_bps=tc)
    print(f"  TC={tc:>3} bps: SR={r['sharpe']:+.2f}  logret={r['total_logret']:+.2f}  "
          f"vs bench logret {bench['total_logret']:+.2f}")

# ============================================================
# 5. Walk-forward: optimize params on rolling 1-year window, apply OOS for next 21 days
# ============================================================
print("\n=== Walk-forward param re-optimization ===")
trade_dates = df.index
oos_returns = pd.Series(index=df.index, dtype=float)
oos_pos = pd.Series(0.0, index=df.index)
min_train = 252  # 1 year
step = 21

# Search grid
search_grid = [(w, zh, zl) for w in (30, 60, 90, 120) for zh in (1.5, 2.0, 2.5) for zl in (-1.5, -2.0, -2.5)]

t = min_train
while t < len(df):
    train_idx = df.index[:t]
    test_idx = df.index[t:t+step]
    if len(test_idx) == 0:
        break
    # On training set, find params that maximize Sharpe in this window
    best_sr = -np.inf
    best_params = (60, 2.0, -2.0)
    for w, zh, zl in search_grid:
        z = (ratio - ratio.rolling(w, min_periods=20).mean()) / ratio.rolling(w, min_periods=20).std()
        pos = pd.Series(1.0, index=df.index)
        pos[z > zh] = 1.5
        pos[z < zl] = 0.5
        pos_lag = pos.shift(1).fillna(0)
        s = pos_lag.loc[train_idx] * ret_1d.loc[train_idx]
        sd = s.std()
        sr = s.mean()/sd*np.sqrt(252) if sd > 0 else 0
        if sr > best_sr:
            best_sr = sr; best_params = (w, zh, zl)
    # Apply to test
    w, zh, zl = best_params
    z = (ratio - ratio.rolling(w, min_periods=20).mean()) / ratio.rolling(w, min_periods=20).std()
    pos = pd.Series(1.0, index=df.index)
    pos[z > zh] = 1.5
    pos[z < zl] = 0.5
    pos_lag = pos.shift(1).fillna(0)
    test_ret = pos_lag.loc[test_idx] * ret_1d.loc[test_idx]
    oos_returns.loc[test_idx] = test_ret
    oos_pos.loc[test_idx] = pos_lag.loc[test_idx]
    t += step

valid = oos_returns.notna()
oos_strat = oos_returns[valid]
sd = oos_strat.std()
sr = oos_strat.mean()/sd*np.sqrt(252) if sd>0 else 0
cum = oos_strat.cumsum()
eq = np.exp(cum)
dd = (eq/eq.cummax() - 1).min()
print(f"  OOS Sharpe={sr:+.2f}  total_logret={cum.iloc[-1]:+.2f}  DD={dd:+.2%}  days={len(oos_strat)}")
print(f"  OOS avg pos={oos_pos[valid].mean():.2f}")

# Compare to fixed params on the same OOS window
fixed = run_v6(60, 2.0, -2.0)
print(f"  Fixed params SR (full sample): {fixed['sharpe']:+.2f}")

# Plot data
v6_cum = strat.cumsum()
bench_cum = ret_1d.cumsum()

pd.DataFrame({
    "v6_fixed_params": v6_cum,
    "v6_walkforward_oos": oos_returns,
    "benchmark": ret_1d,
}).to_csv(os.path.join(RES, "phase9c_curves.csv"))
pd.DataFrame(yr_rows).to_csv(os.path.join(RES, "phase9c_yearly.csv"), index=False)

# Append to log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    f.write(json.dumps({"phase":"phase9c","hypothesis":"V6_fixed_params (60d, ±2σ)",
                        "sharpe": float(strat.mean()/strat.std()*np.sqrt(252)),
                        "logret": float(strat.sum()),
                        "max_dd": float(dd)})+"\n")
    f.write(json.dumps({"phase":"phase9c","hypothesis":"V6_walkforward_OOS",
                        "sharpe": float(sr), "logret": float(cum.iloc[-1]),
                        "max_dd": float(dd)})+"\n")
