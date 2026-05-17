"""Phase 4: Event studies. Test specific event types for predictive power.

For each event type, look at NVDA's return in [-5, +20] day windows around
event days, vs random control days. Report mean abnormal return, t-stat,
and proportion of positive windows.

Event types:
  E1. Insider mega-sells (top 5% daily insider sell value)
  E2. Insider buying days (rare)
  E3. BIS policy event days (Federal Register)
  E4. VIX spike days (VIX up >10% one-day)
  E5. NVDA earnings vicinity (proxied by EDGAR-mentions spikes)
  E6. News volume spikes (Exa +2σ)
  E7. Wikipedia attention spikes (z30 > 3)
"""
import os
import json
import warnings
import numpy as np
import pandas as pd
from scipy.stats import ttest_1samp

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned.parquet"))
close = df["nvda_close"]
ret_1d = df["nvda_logret_1d"]

# Pre-compute forward and backward return windows
def event_window_returns(event_dates, before=5, after=20):
    """For each event date, compute cumulative log return from t-before to t+k for k in 0..after."""
    rows = []
    for ed in event_dates:
        if ed not in close.index:
            continue
        i = close.index.get_loc(ed)
        if i < before or i + after >= len(close):
            continue
        base = close.iloc[i]  # event-day close
        # Cumulative log returns relative to event day
        out = {}
        for k in range(-before, after + 1):
            j = i + k
            if 0 <= j < len(close):
                out[f"t{k:+d}"] = float(np.log(close.iloc[j] / base))
        rows.append(out)
    return pd.DataFrame(rows)


def report_event(name, event_series, threshold_high=None, threshold_low=None,
                 binary=False, before=5, after=20):
    """Identify event dates and report stats."""
    s = event_series.dropna()
    if threshold_high is not None:
        event_dates = s[s >= threshold_high].index
    elif threshold_low is not None:
        event_dates = s[s <= threshold_low].index
    elif binary:
        event_dates = s[s > 0].index
    else:
        event_dates = s.index

    if len(event_dates) < 10:
        print(f"  {name}: only {len(event_dates)} events, skip")
        return None

    win = event_window_returns(event_dates, before, after)
    if win.empty:
        print(f"  {name}: empty window")
        return None

    # Compute abnormal returns: subtract mean return over the full sample
    daily_mean = ret_1d.mean()
    abnormal_per_day = {}
    for k in range(-before, after + 1):
        col = f"t{k:+d}"
        if col not in win.columns:
            continue
        # Adjust cumulative return for the expected baseline cumulative return
        adj = win[col] - daily_mean * k
        # t-stat against 0
        if adj.notna().sum() > 5:
            t, p = ttest_1samp(adj.dropna(), 0)
            abnormal_per_day[k] = {
                "mean_ret": float(adj.mean()),
                "median_ret": float(adj.median()),
                "t_stat": float(t),
                "p_value": float(p),
                "pct_positive": float((adj > 0).mean()),
                "n": int(adj.notna().sum()),
            }

    summary = {
        "event_name": name,
        "n_events": int(len(event_dates)),
        "ret_t0_to_t5":  abnormal_per_day.get(5,  {}).get("mean_ret", np.nan),
        "ret_t0_to_t20": abnormal_per_day.get(20, {}).get("mean_ret", np.nan),
        "t_stat_t5":     abnormal_per_day.get(5,  {}).get("t_stat",   np.nan),
        "t_stat_t20":    abnormal_per_day.get(20, {}).get("t_stat",   np.nan),
        "pct_positive_t5":  abnormal_per_day.get(5,  {}).get("pct_positive", np.nan),
        "pct_positive_t20": abnormal_per_day.get(20, {}).get("pct_positive", np.nan),
        "p_value_t5":  abnormal_per_day.get(5,  {}).get("p_value", np.nan),
        "p_value_t20": abnormal_per_day.get(20, {}).get("p_value", np.nan),
    }
    return summary, abnormal_per_day, event_dates


# ==============================
# Define events
# ==============================
events_results = []

# E1: Insider mega-sell days
sell = df["insider_sell_value"].fillna(0)
threshold = sell[sell > 0].quantile(0.95)
print(f"\nE1: Insider mega-sell threshold (95th pct): ${threshold:,.0f}")
r = report_event("E1_insider_mega_sell", sell, threshold_high=threshold)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E2: Insider buying days
buy = df["insider_net_shares"].fillna(0)
print(f"\nE2: Insider net-buying days")
r = report_event("E2_insider_net_buy", buy[buy > 0], binary=True)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E3: BIS policy days
bis = df["policy_BIS"].fillna(0)
print(f"\nE3: BIS policy publication days")
r = report_event("E3_bis_policy_day", bis, threshold_high=1)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E4: VIX spike days (VIX log-return > 0.15 = ~16% up move)
vix_chg = df["xa_VIX__logret_1d"]
print(f"\nE4: VIX spike days (>15% intraday move)")
r = report_event("E4_vix_spike", vix_chg, threshold_high=0.15)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E5: EDGAR-mentions spike days (cross-filer NVDA mentions burst)
em = df["edgar_mentions"].fillna(0)
em_z = (em - em.rolling(60, min_periods=20).mean()) / em.rolling(60, min_periods=20).std()
print(f"\nE5: EDGAR-mentions spike (z>2)")
r = report_event("E5_edgar_spike", em_z, threshold_high=2.0)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E6: Exa news spike
exa_z = df["exa_news_z30"]
print(f"\nE6: Exa news spike (z>2)")
r = report_event("E6_news_spike", exa_z, threshold_high=2.0)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E7: Wikipedia Nvidia attention spike
wnv = df["wiki_Nvidia__z30"]
print(f"\nE7: Wikipedia 'Nvidia' attention spike (z>3)")
r = report_event("E7_wiki_nvidia_spike", wnv, threshold_high=3.0)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E8: Short-volume spike
sr = df["short__ratio_z30"]
print(f"\nE8: Short ratio spike (z>2)")
r = report_event("E8_short_spike", sr, threshold_high=2.0)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E9: VIX crush days (VIX log-return < -0.10)
print(f"\nE9: VIX crush days (one-day VIX drop > 10%)")
r = report_event("E9_vix_crush", vix_chg, threshold_low=-0.10)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# E10: Insider sell + price-extension combo (insider sells when stock is up >20% trailing 60d)
trailing_60d_return = np.log(close / close.shift(60))
combo_mask = (sell > sell[sell > 0].quantile(0.90)) & (trailing_60d_return > 0.20)
print(f"\nE10: Insider mega-sell + stock up >20% in trailing 60d")
r = report_event("E10_insider_sell_extended", combo_mask, binary=True)
if r:
    events_results.append(r[0])
    print(f"  n={r[0]['n_events']}  t+5: {r[0]['ret_t0_to_t5']:+.4f} (t={r[0]['t_stat_t5']:+.2f})  "
          f"t+20: {r[0]['ret_t0_to_t20']:+.4f} (t={r[0]['t_stat_t20']:+.2f})")

# Save
ev_df = pd.DataFrame(events_results)
ev_df.to_csv(os.path.join(RES, "phase4_events.csv"), index=False)
print(f"\nSaved {len(ev_df)} event results.")

# Append to hypothesis log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    for e in events_results:
        h = dict(phase="phase4_events",
                 hypothesis=e["event_name"],
                 n_events=e["n_events"],
                 ret_t20=e["ret_t0_to_t20"],
                 t_stat_t20=e["t_stat_t20"],
                 p_value_t20=e["p_value_t20"],
                 verdict=("significant" if e["p_value_t20"] is not None and e["p_value_t20"] < 0.05
                          else "marginal"  if e["p_value_t20"] is not None and e["p_value_t20"] < 0.10
                          else "no_signal"))
        f.write(json.dumps(h) + "\n")

# Print summary
print("\n=== EVENT-STUDY SUMMARY (sorted by |t-stat at t+20|) ===")
ev_df["abs_t"] = ev_df["t_stat_t20"].abs()
for _, row in ev_df.sort_values("abs_t", ascending=False).iterrows():
    sig = "***" if row["p_value_t20"] < 0.01 else "**" if row["p_value_t20"] < 0.05 else "*" if row["p_value_t20"] < 0.10 else ""
    print(f"  {row['event_name']:<28} n={int(row['n_events']):<4} "
          f"t+5={row['ret_t0_to_t5']:+.4f} t+20={row['ret_t0_to_t20']:+.4f} "
          f"t-stat={row['t_stat_t20']:+.2f}  p={row['p_value_t20']:.3f}  {sig}")
