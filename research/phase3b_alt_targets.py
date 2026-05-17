"""Phase 3b: Try alternative targets that are more predictable than direction.

1. Realized volatility (next 5d) — known to be much more predictable than returns
2. Relative return NVDA vs SOXX (more stationary)
3. Tail risk: probability of any -3% day in next 5d (binary classification)
"""
import json
import os
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, Lasso, LogisticRegression
from sklearn.ensemble import GradientBoostingRegressor, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score, roc_auc_score

warnings.simplefilter("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(ROOT, "research", "results")

df = pd.read_parquet(os.path.join(RES, "aligned.parquet"))

# Compute new targets
nvda_close = df["nvda_close"]
soxx_close = df["xa_SOXX_ETF__close"]
nvda_ret_1d = df["nvda_logret_1d"]

# Forward realized vol over next 5d (std of daily returns)
df["target_rv_5d"] = nvda_ret_1d.rolling(5).std().shift(-5)
# log of RV is more normal
df["target_log_rv_5d"] = np.log(df["target_rv_5d"].replace(0, np.nan))

# Forward NVDA - SOXX 5d return (relative strength)
soxx_fret_5d = np.log(soxx_close.shift(-5) / soxx_close)
df["target_rel_nvda_soxx_5d"] = df["nvda_fret_5d"] - soxx_fret_5d

# Forward tail event: any close-to-close return < -3% in next 5 days
forward_returns = pd.concat([nvda_ret_1d.shift(-i) for i in range(1, 6)], axis=1)
df["target_tail_5d"] = (forward_returns.min(axis=1) < -0.03).astype(int)

# Features
FEATS_PRICE = [
    "nvda_logret_1d",
    "xa_SMH_ETF__logret_5d", "xa_SOXX_ETF__logret_5d",
    "xa_TSM_TSMC_ADR__logret_5d", "xa_AMD__logret_5d", "xa_MU_Micron__logret_5d",
    "xa_VIX__close", "xa_VIX__logret_1d",
    "xa_FX_DXY_DollarIndex__logret_5d",
    "xa_FX_USD_per_TWD__logret_5d", "xa_FX_USD_per_KRW__logret_5d",
    "macro_10Y_Treasury_Yield_yahoo__chg5d",
]
FEATS_ALT = [
    "wiki_Nvidia__z30", "wiki_OpenAI__views_log", "wiki_ChatGPT__views_log",
    "hn_total_points_z30", "hn_total_comments_z30",
    "exa_news_z30",
    "edgar_mentions_30d",
    "policy_events_30d", "policy_BIS_30d",
    "insider_sell_value_log",
    "short__ratio", "short__ratio_z30",
    "xa_ASE_Tech__logret_5d", "xa_Advantest__logret_5d",
    "xa_SK_Hynix__logret_5d", "xa_Samsung_Electronics__logret_5d",
]
# Existence check
FEATS_PRICE = [f for f in FEATS_PRICE if f in df.columns]
FEATS_ALT   = [f for f in FEATS_ALT   if f in df.columns]


def walk_forward_regression(features, target_col, min_train=250, test_step=21):
    data = df[features + [target_col]].dropna()
    n = len(data)
    if n < min_train + 100:
        return None
    preds = {"Ridge": pd.Series(index=data.index, dtype=float),
             "Lasso": pd.Series(index=data.index, dtype=float),
             "GBR":   pd.Series(index=data.index, dtype=float)}
    truth = pd.Series(index=data.index, dtype=float)
    t = min_train
    while t < n:
        train = data.iloc[:t]
        test  = data.iloc[t:t + test_step]
        if len(test) == 0:
            break
        X_tr = train[features].values; y_tr = train[target_col].values
        X_te = test[features].values
        sc = StandardScaler(); X_tr_s = sc.fit_transform(X_tr); X_te_s = sc.transform(X_te)
        for name, model in [
            ("Ridge", Ridge(alpha=1.0)),
            ("Lasso", Lasso(alpha=0.001, max_iter=10000)),
            ("GBR",   GradientBoostingRegressor(n_estimators=200, max_depth=3,
                                                learning_rate=0.03, random_state=42)),
        ]:
            model.fit(X_tr_s, y_tr)
            p = model.predict(X_te_s)
            preds[name].iloc[t:t + len(p)] = p
        truth.iloc[t:t + len(test)] = test[target_col].values
        t += test_step
    return preds, truth


def walk_forward_classification(features, target_col, min_train=250, test_step=21):
    data = df[features + [target_col]].dropna()
    n = len(data)
    if n < min_train + 100:
        return None
    preds = {"LogReg": pd.Series(index=data.index, dtype=float),
             "GBC":    pd.Series(index=data.index, dtype=float)}
    truth = pd.Series(index=data.index, dtype=float)
    t = min_train
    while t < n:
        train = data.iloc[:t]
        test  = data.iloc[t:t + test_step]
        if len(test) == 0:
            break
        X_tr = train[features].values; y_tr = train[target_col].astype(int).values
        X_te = test[features].values
        sc = StandardScaler(); X_tr_s = sc.fit_transform(X_tr); X_te_s = sc.transform(X_te)
        for name, model in [
            ("LogReg", LogisticRegression(C=1.0, max_iter=2000)),
            ("GBC",    GradientBoostingClassifier(n_estimators=200, max_depth=3,
                                                  learning_rate=0.03, random_state=42)),
        ]:
            if len(np.unique(y_tr)) < 2:
                continue
            model.fit(X_tr_s, y_tr)
            try:
                p = model.predict_proba(X_te_s)[:, 1]
            except Exception:
                p = model.predict(X_te_s).astype(float)
            preds[name].iloc[t:t + len(p)] = p
        truth.iloc[t:t + len(test)] = test[target_col].astype(int).values
        t += test_step
    return preds, truth


def report_reg(preds, truth, label):
    out = []
    for name, p in preds.items():
        valid = p.notna() & truth.notna()
        if valid.sum() < 50:
            continue
        y = truth[valid].values; x = p[valid].values
        r2 = r2_score(y, x)
        out.append({"label": f"{label}/{name}", "n": int(valid.sum()),
                    "r2": float(r2),
                    "corr": float(np.corrcoef(x, y)[0, 1])})
    return out

def report_cls(preds, truth, label):
    out = []
    for name, p in preds.items():
        valid = p.notna() & truth.notna()
        if valid.sum() < 50:
            continue
        y = truth[valid].astype(int).values; x = p[valid].values
        if len(np.unique(y)) < 2:
            continue
        auc = roc_auc_score(y, x)
        base = float(y.mean())
        out.append({"label": f"{label}/{name}", "n": int(valid.sum()),
                    "auc": float(auc), "base_rate": base})
    return out


all_results = []

print("\n=== TARGET 1: realized vol (log) next 5d ===")
for uni_name, feats in [("PRICE_ONLY", FEATS_PRICE),
                        ("PRICE_PLUS_ALT", FEATS_PRICE + FEATS_ALT)]:
    out = walk_forward_regression(feats, "target_log_rv_5d")
    if out is None:
        print(f"  {uni_name}: too few rows"); continue
    for r in report_reg(*out, label=f"VOL/{uni_name}"):
        print(f"  {r['label']:<35} R²={r['r2']:+.4f}  corr={r['corr']:+.4f}  n={r['n']}")
        all_results.append({**r, "target": "log_rv_5d"})

print("\n=== TARGET 2: relative return NVDA vs SOXX, 5d ===")
for uni_name, feats in [("PRICE_ONLY", FEATS_PRICE),
                        ("PRICE_PLUS_ALT", FEATS_PRICE + FEATS_ALT)]:
    out = walk_forward_regression(feats, "target_rel_nvda_soxx_5d")
    if out is None:
        print(f"  {uni_name}: too few rows"); continue
    for r in report_reg(*out, label=f"RELRET/{uni_name}"):
        print(f"  {r['label']:<35} R²={r['r2']:+.4f}  corr={r['corr']:+.4f}  n={r['n']}")
        all_results.append({**r, "target": "rel_nvda_soxx_5d"})

print("\n=== TARGET 3: tail-risk (any -3% day in next 5d) ===")
for uni_name, feats in [("PRICE_ONLY", FEATS_PRICE),
                        ("PRICE_PLUS_ALT", FEATS_PRICE + FEATS_ALT)]:
    out = walk_forward_classification(feats, "target_tail_5d")
    if out is None:
        print(f"  {uni_name}: too few rows"); continue
    for r in report_cls(*out, label=f"TAIL/{uni_name}"):
        print(f"  {r['label']:<35} AUC={r['auc']:.4f}  base={r['base_rate']:.3f}  n={r['n']}")
        all_results.append({**r, "target": "tail_5d"})

pd.DataFrame(all_results).to_csv(os.path.join(RES, "phase3b_results.csv"), index=False)

# Hypothesis log
with open(os.path.join(RES, "hypotheses.jsonl"), "a") as f:
    for r in all_results:
        h = dict(phase="phase3b_alt_targets", hypothesis=r["label"],
                 target=r["target"])
        for k in ("r2", "corr", "auc", "base_rate"):
            if k in r: h[k] = r[k]
        h["verdict"] = (
            "promising" if r.get("r2", 0) > 0.05 or r.get("auc", 0) > 0.58 else
            "weak"      if r.get("r2", 0) > 0.0  or r.get("auc", 0) > 0.55 else
            "no_signal"
        )
        f.write(json.dumps(h) + "\n")

print("\nDone.")
