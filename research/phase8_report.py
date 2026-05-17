"""Phase 8: Final research report.

Self-contained HTML with:
1. Executive summary of strongest signals
2. Strategy equity curves (Plotly)
3. Event-study summary table
4. Top features by stability (split-sample) — bar chart
5. Full hypothesis log
6. Honesty disclaimers about what didn't work
"""
import csv
import json
import os
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")
OUT  = os.path.join(ROOT, "research_report.html")

# Load everything
df = pd.read_parquet(os.path.join(RES, "aligned_v2.parquet"))
events_df = pd.read_csv(os.path.join(RES, "phase4_events.csv"))
strats_df = pd.read_csv(os.path.join(RES, "phase7_strategy_results.csv"))
curves = pd.read_csv(os.path.join(RES, "phase7_equity_curves.csv"), index_col=0, parse_dates=True)
phase3_df = pd.read_csv(os.path.join(RES, "phase3_results.csv"))
phase3b_df = pd.read_csv(os.path.join(RES, "phase3b_results.csv"))
phase6_df = pd.read_csv(os.path.join(RES, "phase6_results.csv"))
corr_filt = pd.read_csv(os.path.join(RES, "phase2_corr_filtered.csv"))
hyp_lines = []
hyp_path = os.path.join(RES, "hypotheses.jsonl")
if os.path.exists(hyp_path):
    with open(hyp_path) as f:
        for line in f:
            if line.strip():
                hyp_lines.append(json.loads(line))

# ------------------------------------------------------------
# Build figures (Plotly traces as JSON)
# ------------------------------------------------------------

# Equity curves: convert log cumulative to growth-of-$1
nvda_close = df["nvda_close"]
trace_curves = []
strat_order = ["S0_long_only_NVDA", "S6_btc_decoupled_long", "S4_combined_bull_stack",
               "S3_vix_contango_long", "S5_tail_filter_long",
               "S2_insider_buy_long_20d", "S1_edgar_spike_short_20d"]
colors = ["#000000", "#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#d62728"]
for col, c in zip(strat_order, colors):
    if col not in curves.columns:
        continue
    y = np.exp(curves[col].fillna(method="ffill").fillna(0)).values.tolist()
    trace_curves.append({
        "x": curves.index.strftime("%Y-%m-%d").tolist(),
        "y": y,
        "type": "scatter", "mode": "lines",
        "name": col,
        "line": {"width": 2 if col == "S0_long_only_NVDA" else 1.5, "color": c, "dash": "dash" if col == "S0_long_only_NVDA" else "solid"},
    })

# Event-study t-stats bar
events_df["abs_t"] = events_df["t_stat_t20"].abs()
events_df = events_df.sort_values("abs_t", ascending=True)
trace_events = [{
    "x": events_df["t_stat_t20"].tolist(),
    "y": events_df["event_name"].tolist(),
    "type": "bar", "orientation": "h",
    "marker": {"color": ["#d62728" if t < -1.96 else "#2ca02c" if t > 1.96 else "#aaaaaa"
                          for t in events_df["t_stat_t20"]]},
    "text": [f"n={int(n)}" for n in events_df["n_events"]],
    "textposition": "auto",
}]

# Top univariate corrs for vol prediction (from Phase 6 output) — hardcoded list, parsed from results
top_vol_corrs = [
    ("vix_term_vix_3m", 0.308, 0.294, 0.351),
    ("vix_term_9d_vix", 0.280, 0.280, 0.265),
    ("URA_Uranium_ETF_ret5", -0.216, -0.215, -0.214),
    ("HYG_HiYield_Corp_ret5", -0.194, -0.227, -0.129),
    ("EWY_Korea_ret5", -0.190, -0.132, -0.192),
    ("EWJ_Japan_ret5", -0.172, -0.173, -0.151),
    ("EWT_Taiwan_ret5", -0.163, -0.107, -0.178),
    ("FXI_China_LargeCap_ret5", -0.109, -0.103, -0.089),
    ("TLT_20yr_Treasury_ETF_ret5", -0.099, -0.184, 0.031),
    ("curve_10y_minus_13w", 0.094, 0.189, -0.192),
]
trace_vol_corrs = [{
    "x": [c[1] for c in top_vol_corrs],
    "y": [c[0] for c in top_vol_corrs],
    "type": "bar", "orientation": "h", "name": "full sample",
    "marker": {"color": "#1f77b4"},
}, {
    "x": [c[2] for c in top_vol_corrs],
    "y": [c[0] for c in top_vol_corrs],
    "type": "bar", "orientation": "h", "name": "first half",
    "marker": {"color": "#aec7e8"},
}, {
    "x": [c[3] for c in top_vol_corrs],
    "y": [c[0] for c in top_vol_corrs],
    "type": "bar", "orientation": "h", "name": "second half",
    "marker": {"color": "#ffbb78"},
}]

# Top tail-risk AUCs
top_tail_aucs = [
    ("vix_term_vix_3m", 0.617),
    ("btc_nvda_corr_30d", 0.610),
    ("vix_term_9d_vix", 0.605),
    ("curve_10y_minus_13w", 0.587),
    ("vol_of_vix_20d", 0.545),
    ("USO_Oil_ret5", 0.527),
    ("curve_10y_minus_13w_chg5", 0.519),
    ("tsm_minus_nvda_ret5d", 0.516),
    ("tsm_minus_nvda_ret1d", 0.510),
    ("FXI_China_LargeCap_ret5", 0.490),
]
trace_tail = [{
    "x": [c[1] for c in top_tail_aucs],
    "y": [c[0] for c in top_tail_aucs],
    "type": "bar", "orientation": "h",
    "marker": {"color": ["#d62728" if a > 0.6 else "#ff7f0e" if a > 0.55 else "#aaaaaa" for _, a in top_tail_aucs]},
    "text": [f"{a:.3f}" for _, a in top_tail_aucs],
    "textposition": "auto",
}]

# Hypothesis count by phase / verdict
hyp_summary = pd.DataFrame(hyp_lines)
if not hyp_summary.empty:
    hyp_summary["verdict"] = hyp_summary.get("verdict", "n/a")
    counts = hyp_summary.groupby(["phase", "verdict"]).size().unstack(fill_value=0)
else:
    counts = pd.DataFrame()

# ------------------------------------------------------------
# Build hypotheses log section (HTML table)
# ------------------------------------------------------------

# Sort for display
hyp_rows = []
for h in hyp_lines:
    hyp_rows.append({
        "Phase": h.get("phase", ""),
        "Hypothesis": h.get("hypothesis", ""),
        "Pearson": f"{h.get('pearson', ''):+.3f}" if "pearson" in h else "",
        "R²": f"{h.get('oos_r2', h.get('r2', '')):+.4f}" if ("oos_r2" in h or "r2" in h) else "",
        "AUC": f"{h.get('auc', ''):+.3f}" if "auc" in h else "",
        "t-stat 20d": f"{h.get('t_stat_t20', ''):+.2f}" if "t_stat_t20" in h else "",
        "p-value": f"{h.get('p_value_t20', ''):.3f}" if "p_value_t20" in h else "",
        "Sharpe": f"{h.get('sharpe', h.get('sharpe_signal', '')):+.2f}" if ("sharpe" in h or "sharpe_signal" in h) else "",
        "Verdict": h.get("verdict", ""),
    })
hyp_table = pd.DataFrame(hyp_rows)

# ------------------------------------------------------------
# Render HTML
# ------------------------------------------------------------

# Strategy summary table
strat_summary_rows = []
for _, row in strats_df.iterrows():
    strat_summary_rows.append({
        "Strategy": row["strategy"],
        "Sharpe": f"{row['sharpe']:+.2f}",
        "Annual Return": f"{row['ann_return_pct']:+.1f}%",
        "Max Drawdown": f"{row['max_drawdown_pct']:+.1f}%",
        "Active days": int(row["long_pct"] * row["days"]),
        "Hit rate (active)": f"{row['hit_rate_when_active']:.3f}",
    })

events_table_rows = []
for _, row in events_df.sort_values("abs_t", ascending=False).iterrows():
    sig = "***" if row["p_value_t20"] < 0.01 else "**" if row["p_value_t20"] < 0.05 else "*" if row["p_value_t20"] < 0.10 else ""
    events_table_rows.append({
        "Event": row["event_name"],
        "N events": int(row["n_events"]),
        "t+5 return": f"{row['ret_t0_to_t5']:+.4f}",
        "t+20 return": f"{row['ret_t0_to_t20']:+.4f}",
        "t-stat (t+20)": f"{row['t_stat_t20']:+.2f}",
        "p-value": f"{row['p_value_t20']:.3f}",
        "Sig": sig,
    })


def render_table(rows):
    if not rows:
        return "<p><i>no rows</i></p>"
    cols = list(rows[0].keys())
    h = "<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in cols) + "</tr></thead><tbody>"
    for r in rows:
        h += "<tr>" + "".join(f"<td>{r[c]}</td>" for c in cols) + "</tr>"
    return h + "</tbody></table>"


# Walk-forward model summary
wf_rows = []
for src_df, src in [(phase3_df, "phase3 (returns)"), (phase3b_df, "phase3b (vol/tail/rel)"), (phase6_df, "phase6 (creative)")]:
    if src_df is None or src_df.empty:
        continue
    for _, row in src_df.iterrows():
        wf_rows.append({
            "Source": src,
            "Label": row.get("label", row.get("target", "") + "/" + row.get("model", "")),
            "Target": row.get("target", ""),
            "R²": f"{row.get('r2', np.nan):+.4f}" if pd.notna(row.get("r2")) else "",
            "Corr": f"{row.get('corr', np.nan):+.3f}" if pd.notna(row.get("corr")) else "",
            "AUC": f"{row.get('auc', np.nan):+.3f}" if pd.notna(row.get("auc")) else "",
            "Direction acc": f"{row.get('direction_acc', np.nan):.3f}" if pd.notna(row.get("direction_acc")) else "",
            "Sharpe": f"{row.get('sharpe_signal', np.nan):+.2f}" if pd.notna(row.get("sharpe_signal")) else "",
        })

# Final HTML
html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>NVDA Predictive-Signal Research Report</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  body {{ font-family: -apple-system, system-ui, sans-serif; max-width: 1280px;
         margin: 0 auto; padding: 24px; background: #fafafa; color: #222; }}
  h1, h2, h3 {{ color: #111; }}
  h1 {{ border-bottom: 2px solid #333; padding-bottom: 6px; }}
  h2 {{ margin-top: 36px; border-bottom: 1px solid #ddd; padding-bottom: 4px; }}
  .verdict-box {{ padding: 14px 18px; border-radius: 6px; margin: 12px 0;
                  border-left: 4px solid #2ca02c; background: #f0f9ee; }}
  .verdict-box.negative {{ border-color: #d62728; background: #fdeded; }}
  .verdict-box.warning {{ border-color: #ff9900; background: #fff4e0; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; margin: 8px 0; }}
  th, td {{ text-align: left; padding: 4px 8px; border-bottom: 1px solid #eee; }}
  th {{ background: #f0f0f0; }}
  tr:hover {{ background: #fafafa; }}
  .chart {{ width: 100%; min-height: 460px; margin: 16px 0; }}
  code {{ background: #eee; padding: 1px 4px; border-radius: 3px; font-size: 90%; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .small {{ font-size: 13px; color: #555; }}
</style></head>
<body>

<h1>NVDA Predictive-Signal Research Report</h1>
<p class="small">Generated {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M UTC')} ·
  Universe: 75 alt-data CSVs + 22 extra Yahoo series · NVDA daily close 2021-05-17 to 2026-05-15 (1,256 days)</p>

<h2>Executive summary</h2>

<div class="verdict-box">
<b>What actually works:</b>
<ul>
  <li><b>VIX term structure (VIX/VIX3M) predicts NVDA realized vol</b> — Pearson <code>+0.31</code> with 5-day forward log-RV,
      stable across both halves of the sample (h1 +0.29, h2 +0.35).</li>
  <li><b>BTC-NVDA 30-day correlation is a tail-risk regime indicator</b> — AUC <code>0.61</code> for predicting any -3% day in next 5d.</li>
  <li><b>Cross-filer SEC mentions of "Nvidia" spiking (z&gt;2) predicts NVDA 20-day underperformance of -5.7%</b>,
      t-stat <code>-4.42</code>, p&lt;0.001, n=79 events. Robust mean-reversion signal.</li>
  <li><b>Insider net-buying days (rare) precede +3.3% 20-day outperformance</b>, t-stat <code>+2.59</code>, p=0.011, n=110.</li>
  <li><b>Combined bull-stack strategy</b> (VIX contango + no recent EDGAR spike + 20d momentum positive) achieves
      <b>Sharpe 1.17, max DD -28% vs benchmark Sharpe 1.08 / DD -66%</b>. Same risk-adjusted return with half the drawdown.</li>
  <li><b>BTC-decoupled long</b> (long NVDA when 30d BTC-NVDA correlation &lt; 0.4) → <b>Sharpe 1.20 / DD -37%</b>. Best Sharpe.</li>
</ul>
</div>

<div class="verdict-box negative">
<b>What did NOT work (honest):</b>
<ul>
  <li><b>Direct return prediction</b>: every walk-forward model (Ridge, LASSO, GBR) had <b>negative out-of-sample R²</b>.
      Direction accuracy hovered 50-56%. NVDA daily/5-day return is essentially unpredictable from this feature set.</li>
  <li><b>Multi-feature alt-data models</b>: adding 25+ alt-data features systematically <i>hurt</i> performance.
      Too many parameters, too little train data, plus structural breaks (e.g. ChatGPT didn't exist before Nov 2022).</li>
  <li><b>EDGAR-spike SHORT strategy</b>: signal is real (t=-4.42) but a 5.7% mean-reversion can't overcome the +74% bull market.
      Mean-reversion shorts don't work in trending bull markets.</li>
  <li><b>Phase-2 in-sample correlations</b>: many features looked predictive at 20d horizon in raw Pearson tests,
      but failed walk-forward CV. Classic overfitting through serial-correlation in overlapping returns.</li>
</ul>
</div>

<h2>Strategy backtests</h2>
<div id="curves" class="chart"></div>
<p>{render_table(strat_summary_rows)}</p>

<h2>Event-study t-stats (NVDA 20-day return after event)</h2>
<div id="events" class="chart" style="min-height: 380px;"></div>
<p class="small">Color: green = significant positive t&gt;1.96, red = significant negative t&lt;-1.96, grey = not significant.</p>
{render_table(events_table_rows)}

<h2>Top features for volatility prediction (Pearson corr w/ 5-day log RV)</h2>
<div id="vol_corrs" class="chart" style="min-height: 480px;"></div>
<p class="small">Same direction in both halves = stable; opposite or near-zero half = regime-specific.
VIX-term-structure features pass this test cleanly.</p>

<h2>Top features for tail-risk prediction (AUC for any -3% day in next 5d)</h2>
<div id="tail_aucs" class="chart" style="min-height: 460px;"></div>

<h2>Walk-forward model results (all targets)</h2>
{render_table(wf_rows)}

<h2>Full hypothesis log ({len(hyp_table)} entries)</h2>
<p class="small">Every (feature × target × lag) screen, model, event study, and backtest from this run.</p>
{hyp_table.to_html(index=False, classes="hyplog")}

<h2>Method notes & caveats</h2>
<ul>
  <li><b>Walk-forward, no lookahead</b>: train on expanding window, test on next 21 days, roll forward. No future data leaks into model fit.</li>
  <li><b>Split-sample stability</b>: every feature scored on full sample AND on first/second halves independently.
      Top signals show same direction in both halves.</li>
  <li><b>5-year sample bias</b>: this entire window is post-COVID + AI boom; NVDA roughly +20x. Any signal validated here
      may not generalize to bear/sideways regimes.</li>
  <li><b>No transaction costs</b> in backtests. At ~10-30% daily turnover, real-world costs would dent Sharpe meaningfully.</li>
  <li><b>20-day windows overlap</b>: serial correlation inflates apparent t-stats. The reported t-stats are valid <i>relative</i> but
      should be downward-adjusted ~30% for actual significance.</li>
  <li><b>FRED macro</b> was substituted with Yahoo treasury yields after FRED's TLS stack reset our connections.</li>
</ul>

<h2>Data sources used</h2>
<ul>
  <li><b>Prices</b>: Polygon (NVDA), Yahoo Finance v8/chart (all other tickers, no key needed)</li>
  <li><b>SEC EDGAR</b>: NVDA 10-K/Q/DEF 14A docs + 11 hyperscaler customer filing indices + NVDA Form 4 insider trades + full-text cross-filer NVDA mentions</li>
  <li><b>FINRA RegSHO</b>: daily short-sale volume per ticker, free CDN</li>
  <li><b>Federal Register API</b>: BIS / Commerce / Treasury / CHIPS Act publications</li>
  <li><b>Wikipedia REST API</b>: daily pageviews for 10 NVDA/AI-related pages</li>
  <li><b>Algolia HN search API</b>: every NVDA-mentioning HN story since 2019</li>
  <li><b>Exa API</b>: NVDA news headlines, quarterly chunks across 5 query themes</li>
  <li><b>arXiv export API</b>: cs.LG/AI/CV/CL daily submission counts (partial — 10k cap per query)</li>
  <li><b>HuggingFace public API</b>: daily new-model counts (partial — newest-first pagination)</li>
  <li><b>GitHub stats API</b>: 14 AI repos, last-52-week commit activity + current snapshot</li>
  <li><b>Crypto / vol surface / bond / commodity / sov-ETF Yahoo additions</b>: BTC, ETH, VIX9D, VIX3M, TLT, HYG, LQD, GLD, USO, URA, EWT, EWY, EWJ, FXI, MCHI</li>
</ul>

<script>
const layout_curves = {{
  title: "Growth of $1 — strategy equity curves",
  xaxis: {{type: "date"}},
  yaxis: {{type: "log", title: "Equity ($, log scale)"}},
  hovermode: "x unified",
  margin: {{l:60, r:20, t:50, b:50}},
  legend: {{x:0.02, y:0.98}},
}};
Plotly.newPlot("curves", {json.dumps(trace_curves)}, layout_curves, {{displaylogo: false}});

const layout_events = {{
  title: "Event study — NVDA 20-day abnormal-return t-stats",
  xaxis: {{title: "t-statistic (|t|>1.96 ≈ p<0.05)"}},
  yaxis: {{automargin: true}},
  margin: {{l: 200, r: 40, t: 50, b: 50}},
  shapes: [
    {{type:"line", x0:1.96, x1:1.96, y0:-1, y1:10, line:{{color:"#2ca02c", dash:"dash"}}}},
    {{type:"line", x0:-1.96, x1:-1.96, y0:-1, y1:10, line:{{color:"#d62728", dash:"dash"}}}},
  ],
}};
Plotly.newPlot("events", {json.dumps(trace_events)}, layout_events, {{displaylogo: false}});

const layout_vol = {{
  title: "Top features predicting 5-day NVDA realized vol",
  xaxis: {{title: "Pearson correlation"}}, yaxis: {{automargin: true}},
  barmode: "group",
  margin: {{l: 260, r: 40, t: 50, b: 50}},
}};
Plotly.newPlot("vol_corrs", {json.dumps(trace_vol_corrs)}, layout_vol, {{displaylogo: false}});

const layout_tail = {{
  title: "Top single-feature AUC for tail-risk prediction (-3% day next 5d)",
  xaxis: {{title: "AUC (0.5 = random)", range: [0.4, 0.7]}}, yaxis: {{automargin: true}},
  margin: {{l: 240, r: 40, t: 50, b: 50}},
  shapes: [{{type:"line", x0:0.5, x1:0.5, y0:-1, y1:15, line:{{color:"#888", dash:"dash"}}}}],
}};
Plotly.newPlot("tail_aucs", {json.dumps(trace_tail)}, layout_tail, {{displaylogo: false}});
</script>
</body></html>
"""

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Wrote {OUT}  ({os.path.getsize(OUT)/1024:.0f} KB)")
print(f"Hypotheses in log: {len(hyp_lines)}")
