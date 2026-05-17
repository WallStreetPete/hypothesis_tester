"""Phase 7: Backtested strategies from the validated signals.

Strategies tested:
  S1. EDGAR-mention-spike short: short NVDA for 20 days after a z>2 spike
  S2. Insider net-buy long: long NVDA for 20 days after insider net buying
  S3. VIX-term-structure regime: long NVDA when VIX/VIX3M < 0.95 (contango)
  S4. Combined regime model: bullish stack vs bearish stack
  S5. Tail-risk filter overlay: long NVDA but cash-out when tail prob > threshold
  S6. Vol-targeting: scale exposure by inverse of predicted vol (proxy: VIX term)

For each, compute total return, Sharpe, max drawdown, hit rate, vs buy-and-hold.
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
dates = df.index

# ============================================================
# Helper: turn a position series into strategy returns + stats
# ============================================================
def evaluate(position, daily_ret, label):
    """position[t] is what we hold during day t (decided at t-1 close).
    daily_ret[t] is realized return on day t."""
    pos = position.fillna(0).clip(-1, 1).shift(1).fillna(0)  # apply T-1 decision
    strat = pos * daily_ret
    cum_strat = strat.cumsum()
    cum_bench = daily_ret.cumsum()
    days = strat.notna().sum()
    mean_ret = strat.mean()
    sd_ret = strat.std()
    sharpe = mean_ret / sd_ret * np.sqrt(252) if sd_ret > 0 else 0
    # Drawdown
    eq = np.exp(cum_strat)
    dd = eq / eq.cummax() - 1
    max_dd = dd.min()
    # Hit rate: when long, what % of days are positive
    nonzero = pos != 0
    hit = (strat[nonzero] > 0).mean() if nonzero.sum() > 0 else 0
    return {
        "strategy": label,
        "days": int(days),
        "long_pct": float((pos > 0).mean()),
        "short_pct": float((pos < 0).mean()),
        "total_log_ret": float(cum_strat.iloc[-1]),
        "total_log_bench": float(cum_bench.iloc[-1]),
        "ann_return_pct": float(np.exp(cum_strat.iloc[-1] / (days/252)) - 1) * 100,
        "ann_return_bench_pct": float(np.exp(cum_bench.iloc[-1] / (days/252)) - 1) * 100,
        "sharpe": float(sharpe),
        "max_drawdown_pct": float(max_dd) * 100,
        "hit_rate_when_active": float(hit),
        "cum_curve": cum_strat,  # for plotting
    }

# ============================================================
# S1: EDGAR-mention-spike short (20-day holding period)
# ============================================================
em = df["edgar_mentions"].fillna(0)
em_z = (em - em.rolling(60, min_periods=20).mean()) / em.rolling(60, min_periods=20).std()
events = (em_z > 2.0).astype(int)
# Position = -1 for 20 days following each event day (using max overlay = active if any in last 20 days)
pos_s1 = -1 * (events.rolling(20, min_periods=1).max() > 0).astype(float)
res_s1 = evaluate(pos_s1, ret_1d, "S1_edgar_spike_short_20d")

# ============================================================
# S2: Insider net-buy long (20-day holding)
# ============================================================
buy = (df["insider_net_shares"].fillna(0) > 0).astype(int)
pos_s2 = (buy.rolling(20, min_periods=1).max() > 0).astype(float)
res_s2 = evaluate(pos_s2, ret_1d, "S2_insider_buy_long_20d")

# ============================================================
# S3: VIX term structure regime: long NVDA when VIX/VIX3M < 0.95
# ============================================================
vt = df["vix_term_vix_3m"].copy()
pos_s3 = (vt < 0.95).astype(float)  # contango = bullish
res_s3 = evaluate(pos_s3, ret_1d, "S3_vix_contango_long")

# ============================================================
# S4: Combined bull stack (need ALL bullish conditions)
# ============================================================
# Bull stack: VIX contango + no recent EDGAR spike + 13W trend
cond_a = (vt < 1.0).astype(int)
cond_b = (events.rolling(20, min_periods=1).max() == 0).astype(int)  # no EDGAR spike
cond_c = (ret_1d.rolling(20).mean() > 0).astype(int)  # short-term momentum
pos_s4 = ((cond_a & cond_b & cond_c) > 0).astype(float)
res_s4 = evaluate(pos_s4, ret_1d, "S4_combined_bull_stack")

# ============================================================
# S5: Tail-risk filter overlay (long but cash-out when high tail-risk)
# ============================================================
# Use the best univariate AUC signal for tail risk: vix_term_vix_3m
# When VIX/VIX3M > 0.95 (backwardation = high tail risk), go to cash
pos_s5 = (vt < 0.95).astype(float) * 1.0 + (vt >= 0.95).astype(float) * 0.0
res_s5 = evaluate(pos_s5, ret_1d, "S5_tail_filter_long")

# ============================================================
# S6: BTC-NVDA correlation regime
# ============================================================
# When BTC-NVDA 30d corr is high (>0.4), NVDA is "risk-on coupled" → reduce exposure
btc_corr = df["btc_nvda_corr_30d"]
pos_s6 = (btc_corr < 0.4).astype(float)
res_s6 = evaluate(pos_s6, ret_1d, "S6_btc_decoupled_long")

# ============================================================
# Baseline
# ============================================================
res_bench = evaluate(pd.Series(1.0, index=dates), ret_1d, "S0_long_only_NVDA")

# ============================================================
# Report
# ============================================================
all_res = [res_bench, res_s1, res_s2, res_s3, res_s4, res_s5, res_s6]
rows = []
for r in all_res:
    rows.append({k: v for k, v in r.items() if k != "cum_curve"})
results = pd.DataFrame(rows)
results.to_csv(os.path.join(RES, "phase7_strategy_results.csv"), index=False)

print("\n=== PHASE 7 STRATEGY BACKTESTS ===")
print(f"{'strategy':<32} {'sharpe':>7} {'ann_ret':>9} {'maxDD':>8} {'days':>6} {'hit':>6}")
for r in all_res:
    print(f"  {r['strategy']:<32} {r['sharpe']:+7.2f} {r['ann_return_pct']:+8.2f}% {r['max_drawdown_pct']:+7.1f}% "
          f"{r['days']:>6} {r['hit_rate_when_active']:.3f}")

# Save equity curves for plotting
curves = pd.DataFrame({r["strategy"]: r["cum_curve"] for r in all_res})
curves.to_csv(os.path.join(RES, "phase7_equity_curves.csv"))

# Append to hypothesis log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    for r in all_res:
        h = {
            "phase": "phase7_strategies",
            "hypothesis": r["strategy"],
            "sharpe": r["sharpe"],
            "ann_return_pct": r["ann_return_pct"],
            "max_drawdown_pct": r["max_drawdown_pct"],
            "vs_bench_sharpe": r["sharpe"] - res_bench["sharpe"],
            "verdict": ("beats_bench" if r["sharpe"] > res_bench["sharpe"] else
                        "matches_bench" if r["sharpe"] > res_bench["sharpe"] - 0.1 else
                        "underperforms"),
        }
        f.write(json.dumps(h) + "\n")
