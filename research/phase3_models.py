"""Phase 3: Walk-forward predictive models.

Three models — Ridge, LASSO, GradientBoostingRegressor — each trained with
expanding-window walk-forward CV. Predict NVDA 5d forward log return.

Honest metrics: out-of-sample R², direction accuracy, and a tradeable signal
strategy: hold long if predicted > 0, flat otherwise, vs. always-long benchmark.

Compare against a baseline that uses ONLY recent NVDA volatility + lagged return
(naive momentum/AR baseline) to show whether alt-data adds anything above price.
"""
import json
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, Lasso
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned.parquet"))
print(f"Loaded: {df.shape}")

# ============================================================
# Pick the horizon: 5d forward log return
# ============================================================

TARGET = "nvda_fret_5d"

# ============================================================
# Build feature universes
# ============================================================

# Universe 1: top 30 from phase2 (already screened for consistency)
corr_best = pd.read_csv(os.path.join(RES, "phase2_best_per_feature.csv"))
top_features = corr_best[corr_best["target"] == TARGET].head(30)
print(f"\nUniverse 1 (top-corr): {len(top_features)} features")

# Universe 2: hand-picked diverse set to test alt-data lift over price-only
PRICE_ONLY = [
    # NVDA self-momentum (NOT using NVDA's own price/returns to avoid leakage on this date,
    # but we DO use yesterday's NVDA logret — that's valid information at time t)
    "nvda_logret_1d",
    # Closely-correlated peers
    "xa_SMH_ETF__logret_5d", "xa_SOXX_ETF__logret_5d",
    "xa_TSM_TSMC_ADR__logret_5d", "xa_AMD__logret_5d",
    "xa_VIX__close",
    "xa_FX_DXY_DollarIndex__logret_5d",
]
ALT_DATA = [
    # Sentiment / attention
    "wiki_Nvidia__z30", "wiki_Jensen_Huang__z30", "wiki_OpenAI__views_log",
    "wiki_ChatGPT__views_log", "wiki_Generative_artificial_intelligence__z30",
    "hn_story_count_7d", "hn_total_points_z30",
    "exa_news_z30",
    # EDGAR / Policy
    "edgar_mentions_30d", "policy_events_30d", "policy_BIS_30d",
    # Insider
    "insider_sell_value_log", "insider_sell_value_30d",
    # Positioning
    "short__ratio", "short__ratio_z30", "short__vol_chg7d",
    # Macro
    "macro_10Y_Treasury_Yield_yahoo__chg5d",
    "macro_13W_Treasury_Yield_yahoo__chg5d",
    "xa_FX_USD_per_TWD__logret_5d", "xa_FX_USD_per_KRW__logret_5d",
    # Supply chain
    "xa_ASE_Tech__logret_5d", "xa_Hon_Hai_Foxconn__logret_5d",
    "xa_Advantest__logret_5d", "xa_Lasertec__logret_5d",
    "xa_Samsung_Electronics__logret_5d", "xa_SK_Hynix__logret_5d",
    # Indices / regime
    "xa_VIX__logret_1d",
]
# Filter to features that actually exist
PRICE_ONLY = [f for f in PRICE_ONLY if f in df.columns]
ALT_DATA   = [f for f in ALT_DATA if f in df.columns]
UNIVERSE_PRICE = PRICE_ONLY
UNIVERSE_ALT   = PRICE_ONLY + ALT_DATA
UNIVERSE_TOPCORR = ["nvda_logret_1d"] + top_features["feature"].dropna().tolist()
UNIVERSE_TOPCORR = [f for f in UNIVERSE_TOPCORR if f in df.columns]

print(f"Universe PRICE_ONLY:  {len(UNIVERSE_PRICE)}")
print(f"Universe PRICE+ALT:   {len(UNIVERSE_ALT)}")
print(f"Universe TOP_CORR:    {len(UNIVERSE_TOPCORR)}")

# ============================================================
# Walk-forward CV
# ============================================================

def walk_forward_eval(features, target_col, models, min_train=250, test_step=21):
    """Expanding-window walk-forward. Returns predictions per model + true target."""
    data = df[features + [target_col]].dropna()
    print(f"  After dropna: {len(data)} rows  ({data.index.min().date()} to {data.index.max().date()})")
    if len(data) < min_train + 100:
        print(f"  ! too few rows after dropna")
        return None
    n = len(data)
    preds = {name: pd.Series(index=data.index, dtype=float) for name in models}
    truth = pd.Series(index=data.index, dtype=float)
    t = min_train
    while t < n:
        train = data.iloc[:t]
        test  = data.iloc[t:t + test_step]
        if len(test) == 0:
            break
        X_tr = train[features].values
        y_tr = train[target_col].values
        X_te = test[features].values
        # standardize
        sc = StandardScaler()
        X_tr_s = sc.fit_transform(X_tr)
        X_te_s = sc.transform(X_te)
        for name, model_factory in models.items():
            m = model_factory()
            m.fit(X_tr_s, y_tr)
            p = m.predict(X_te_s)
            preds[name].iloc[t:t + len(p)] = p
        truth.iloc[t:t + len(test)] = test[target_col].values
        t += test_step
    return preds, truth

def evaluate(preds, truth, label=""):
    """Compute OOS R², directional accuracy, strategy Sharpe."""
    valid = truth.notna() & preds.notna()
    if valid.sum() < 50:
        return None
    y = truth[valid].values
    p = preds[valid].values
    r2 = r2_score(y, p)
    direction = np.mean(np.sign(p) == np.sign(y))
    # Strategy: scale position by predicted return, capped at +/-1
    # Daily return realized: when our prediction at time t is for return over [t, t+5],
    # we'd hold for 5 days. For simplicity compute daily-aggregate: position = sign(p)
    # and realized "alpha" = position * realized_5d_return.
    pos = np.sign(p)
    strategy_returns = pos * y
    long_only = y  # benchmark
    sharpe_strat = strategy_returns.mean() / strategy_returns.std() * np.sqrt(252 / 5)
    sharpe_bench = long_only.mean() / long_only.std() * np.sqrt(252 / 5)
    return {
        "label": label,
        "n_oos": int(valid.sum()),
        "r2": float(r2),
        "direction_acc": float(direction),
        "sharpe_signal": float(sharpe_strat),
        "sharpe_long_only": float(sharpe_bench),
        "mean_predicted": float(p.mean()),
        "mean_realized": float(y.mean()),
    }

# Models
MODELS = {
    "Ridge":  lambda: Ridge(alpha=1.0),
    "Lasso":  lambda: Lasso(alpha=0.001, max_iter=10000),
    "GBR":    lambda: GradientBoostingRegressor(n_estimators=200, max_depth=3,
                                                 learning_rate=0.03, random_state=42),
}

# ============================================================
# Run all (model, universe) combinations
# ============================================================

all_results = []
universe_preds = {}  # name -> dict[model -> series]
for uni_name, features in [
    ("PRICE_ONLY", UNIVERSE_PRICE),
    ("PRICE_PLUS_ALT", UNIVERSE_ALT),
    ("TOP_CORR", UNIVERSE_TOPCORR),
]:
    print(f"\n=== Universe: {uni_name} ({len(features)} feats) ===")
    out = walk_forward_eval(features, TARGET, MODELS)
    if out is None:
        continue
    preds, truth = out
    universe_preds[uni_name] = {"preds": preds, "truth": truth}
    for model_name, p_series in preds.items():
        ev = evaluate(p_series, truth, label=f"{uni_name}/{model_name}")
        if ev:
            print(f"  {model_name:<8}  n={ev['n_oos']:<4}  R²={ev['r2']:+.4f}  "
                  f"dir={ev['direction_acc']:.3f}  Sharpe={ev['sharpe_signal']:+.2f}  "
                  f"(long-only={ev['sharpe_long_only']:+.2f})")
            all_results.append(ev)

# Save results
result_df = pd.DataFrame(all_results)
result_df.to_csv(os.path.join(RES, "phase3_results.csv"), index=False)
print(f"\nWrote {os.path.join(RES, 'phase3_results.csv')}")

# Save predictions for plotting later
for uni_name, d in universe_preds.items():
    pdf = pd.DataFrame(d["preds"])
    pdf["truth"] = d["truth"]
    pdf.to_csv(os.path.join(RES, f"phase3_preds_{uni_name}.csv"))

# Append to hypothesis log
hyp_log = os.path.join(RES, "hypotheses.jsonl")
with open(hyp_log, "a") as f:
    for ev in all_results:
        h = {
            "phase": "phase3_walk_forward",
            "hypothesis": f"{ev['label']} predicts {TARGET}",
            "oos_r2": ev["r2"],
            "direction_acc": ev["direction_acc"],
            "sharpe_signal": ev["sharpe_signal"],
            "sharpe_long_only": ev["sharpe_long_only"],
            "verdict": "promising" if ev["r2"] > 0 and ev["sharpe_signal"] > ev["sharpe_long_only"] else "no_lift",
        }
        f.write(json.dumps(h) + "\n")

# ============================================================
# Best result summary
# ============================================================
result_df_sorted = result_df.sort_values("sharpe_signal", ascending=False)
print(f"\n=== TOP MODELS BY OUT-OF-SAMPLE SHARPE ===")
for _, row in result_df_sorted.head(10).iterrows():
    print(f"  {row['label']:<35}  R²={row['r2']:+.4f}  dir={row['direction_acc']:.3f}  "
          f"Sharpe={row['sharpe_signal']:+.2f}  (long={row['sharpe_long_only']:+.2f})")
