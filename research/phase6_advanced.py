"""Phase 6: Advanced experiments using extra-data + creative features.

Adds new engineered features on top of aligned.parquet:
  - VIX term structure (VIX9D / VIX, VIX / VIX3M) — fear premium curve
  - BTC vs NVDA rolling correlation (risk regime)
  - TSM US-close vs NVDA US-close gap (Asia overnight info)
  - Semi sector dispersion (NVDA - mean(SOXX members))
  - Vol-of-vol on VIX
  - Yield curve features (10Y - 13W slope, change)
  - Insider 10b5-1 pattern deviation

Then re-runs walk-forward CV on best-performing targets (log RV, tail risk).
"""
import os
import json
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
ALT  = os.path.join(ROOT, "alt_data")

df = pd.read_parquet(os.path.join(RES, "aligned.parquet"))

# Load new datasets and merge
def load_yahoo_csv(path):
    if not os.path.exists(path):
        return None
    d = pd.read_csv(path, parse_dates=["date"]).sort_values("date").set_index("date")
    return d

new_series = {}

# Crypto
btc_p = load_yahoo_csv(os.path.join(ALT, "crypto", "BTC_USD.csv"))
eth_p = load_yahoo_csv(os.path.join(ALT, "crypto", "ETH_USD.csv"))
if btc_p is not None:
    new_series["btc_close"] = btc_p["close"].astype(float)
    new_series["btc_logret_1d"] = np.log(btc_p["close"].astype(float) / btc_p["close"].astype(float).shift(1))
if eth_p is not None:
    new_series["eth_close"] = eth_p["close"].astype(float)
    new_series["eth_logret_1d"] = np.log(eth_p["close"].astype(float) / eth_p["close"].astype(float).shift(1))

# VIX term structure
vix9d = load_yahoo_csv(os.path.join(ALT, "vol_surface", "VIX9D.csv"))
vix3m = load_yahoo_csv(os.path.join(ALT, "vol_surface", "VIX3M.csv"))
if vix9d is not None:
    new_series["vix9d_close"] = vix9d["close"].astype(float)
if vix3m is not None:
    new_series["vix3m_close"] = vix3m["close"].astype(float)

# Bond / Rates ETFs
for f in ("TLT_20yr_Treasury_ETF.csv", "HYG_HiYield_Corp.csv", "LQD_InvGrade_Corp.csv", "IEF_7-10yr_Treasury.csv"):
    d = load_yahoo_csv(os.path.join(ALT, "bond_etfs", f))
    if d is not None:
        label = f.replace(".csv", "")
        new_series[f"{label}_close"] = d["close"].astype(float)
        new_series[f"{label}_ret5"]  = np.log(d["close"] / d["close"].shift(5))

# Commodities
for f in ("GLD_Gold.csv", "USO_Oil.csv", "DBC_Commodities_Basket.csv", "URA_Uranium_ETF.csv"):
    d = load_yahoo_csv(os.path.join(ALT, "commodities", f))
    if d is not None:
        label = f.replace(".csv", "")
        new_series[f"{label}_close"] = d["close"].astype(float)
        new_series[f"{label}_ret5"]  = np.log(d["close"] / d["close"].shift(5))

# Sov ETFs
for f in ("EWT_Taiwan.csv", "EWY_Korea.csv", "EWJ_Japan.csv", "FXI_China_LargeCap.csv", "MCHI_China.csv"):
    d = load_yahoo_csv(os.path.join(ALT, "sov_etfs", f))
    if d is not None:
        label = f.replace(".csv", "")
        new_series[f"{label}_close"] = d["close"].astype(float)
        new_series[f"{label}_ret5"]  = np.log(d["close"] / d["close"].shift(5))

# Build new df
for k, v in new_series.items():
    df[k] = v.reindex(df.index, method="ffill")

# ============================================================
# Engineer creative features
# ============================================================

nvda_ret_1d = df["nvda_logret_1d"]

# VIX term structure ratios
if "vix9d_close" in df.columns and "xa_VIX__close" in df.columns:
    df["vix_term_9d_vix"] = df["vix9d_close"] / df["xa_VIX__close"]  # >1 = front-month fear
if "xa_VIX__close" in df.columns and "vix3m_close" in df.columns:
    df["vix_term_vix_3m"] = df["xa_VIX__close"] / df["vix3m_close"]  # >1 = backwardation = stress

# BTC-NVDA rolling 30d correlation
if "btc_logret_1d" in df.columns:
    df["btc_nvda_corr_30d"] = df["btc_logret_1d"].rolling(30).corr(nvda_ret_1d)

# TSM gap vs NVDA: TSM_TSMC_ADR close vs NVDA close (% change ratio)
if "xa_TSM_TSMC_ADR__close" in df.columns:
    tsm_ret = df["xa_TSM_TSMC_ADR__close"].pct_change()
    df["tsm_minus_nvda_ret1d"] = tsm_ret - df["nvda_close"].pct_change()
    df["tsm_minus_nvda_ret5d"] = (
        np.log(df["xa_TSM_TSMC_ADR__close"] / df["xa_TSM_TSMC_ADR__close"].shift(5))
        - np.log(df["nvda_close"] / df["nvda_close"].shift(5))
    )

# Semi sector dispersion
peers_close = [c for c in df.columns if c.startswith(("xa_AMD__close", "xa_MU_Micron__close",
                                                      "xa_AVGO_Broadcom__close", "xa_TSM_TSMC_ADR__close",
                                                      "xa_ASML__close"))]
if peers_close:
    peer_ret = pd.DataFrame({c: np.log(df[c] / df[c].shift(5)) for c in peers_close}).mean(axis=1)
    df["nvda_minus_peers_ret5"] = df["nvda_close"].apply(lambda x: 0)  # placeholder
    nvda_ret5 = np.log(df["nvda_close"] / df["nvda_close"].shift(5))
    df["nvda_minus_peers_ret5"] = nvda_ret5 - peer_ret

# Vol of VIX (vol-of-vol = noise of risk asset)
if "xa_VIX__close" in df.columns:
    vix_ret_1d = np.log(df["xa_VIX__close"] / df["xa_VIX__close"].shift(1))
    df["vol_of_vix_20d"] = vix_ret_1d.rolling(20).std()

# Yield curve slope (proxy: 13W vs 10Y from existing macro)
if "macro_10Y_Treasury_Yield_yahoo__level" in df.columns and "macro_13W_Treasury_Yield_yahoo__level" in df.columns:
    df["curve_10y_minus_13w"] = (df["macro_10Y_Treasury_Yield_yahoo__level"]
                                 - df["macro_13W_Treasury_Yield_yahoo__level"])
    df["curve_10y_minus_13w_chg5"] = df["curve_10y_minus_13w"].diff(5)

# Recompute targets
close = df["nvda_close"]
df["target_log_rv_5d"]  = np.log(nvda_ret_1d.rolling(5).std().shift(-5).replace(0, np.nan))
df["target_tail_5d"] = (pd.concat([nvda_ret_1d.shift(-i) for i in range(1, 6)], axis=1).min(axis=1) < -0.03).astype(int)
df["target_fret_5d"] = df["nvda_fret_5d"]  # alias
df["target_log_rv_20d"]  = np.log(nvda_ret_1d.rolling(20).std().shift(-20).replace(0, np.nan))

# ============================================================
# Define feature sets
# ============================================================

# Engineered creative features
FEATS_CREATIVE = [
    "vix_term_vix_3m", "vix_term_9d_vix",
    "btc_nvda_corr_30d", "btc_logret_1d", "eth_logret_1d",
    "tsm_minus_nvda_ret1d", "tsm_minus_nvda_ret5d",
    "nvda_minus_peers_ret5",
    "vol_of_vix_20d",
    "curve_10y_minus_13w", "curve_10y_minus_13w_chg5",
    "TLT_20yr_Treasury_ETF_ret5", "HYG_HiYield_Corp_ret5",
    "GLD_Gold_ret5", "USO_Oil_ret5", "URA_Uranium_ETF_ret5",
    "EWT_Taiwan_ret5", "EWY_Korea_ret5", "EWJ_Japan_ret5", "FXI_China_LargeCap_ret5",
]
FEATS_PRICE = [
    "nvda_logret_1d", "xa_VIX__close", "xa_VIX__logret_1d",
    "xa_SMH_ETF__logret_5d", "xa_FX_DXY_DollarIndex__logret_5d",
]
ALL_FEATS = [f for f in (FEATS_PRICE + FEATS_CREATIVE) if f in df.columns]
print(f"Total features available: {len(ALL_FEATS)}")
for f in ALL_FEATS:
    nn = df[f].notna().sum()
    print(f"  {f:<40} non-null: {nn}/{len(df)}")

# ============================================================
# Walk-forward CV
# ============================================================

def walk_forward_reg(features, target_col, min_train=250, step=21):
    data = df[features + [target_col]].dropna()
    n = len(data)
    if n < min_train + 60:
        return None, None
    preds = {"Ridge": pd.Series(index=data.index, dtype=float),
             "Lasso": pd.Series(index=data.index, dtype=float),
             "GBR":   pd.Series(index=data.index, dtype=float)}
    truth = pd.Series(index=data.index, dtype=float)
    t = min_train
    while t < n:
        train = data.iloc[:t]; test = data.iloc[t:t+step]
        if len(test) == 0: break
        X_tr = train[features].values; y_tr = train[target_col].values
        X_te = test[features].values
        sc = StandardScaler(); X_tr_s = sc.fit_transform(X_tr); X_te_s = sc.transform(X_te)
        for name, m in [
            ("Ridge", Ridge(alpha=1.0)),
            ("Lasso", Lasso(alpha=0.001, max_iter=10000)),
            ("GBR",   GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.03, random_state=42)),
        ]:
            m.fit(X_tr_s, y_tr); p = m.predict(X_te_s)
            preds[name].iloc[t:t+len(p)] = p
        truth.iloc[t:t+len(test)] = test[target_col].values
        t += step
    return preds, truth

def walk_forward_cls(features, target_col, min_train=250, step=21):
    data = df[features + [target_col]].dropna()
    n = len(data)
    if n < min_train + 60:
        return None, None
    preds = {"LogReg": pd.Series(index=data.index, dtype=float),
             "GBC":    pd.Series(index=data.index, dtype=float)}
    truth = pd.Series(index=data.index, dtype=float)
    t = min_train
    while t < n:
        train = data.iloc[:t]; test = data.iloc[t:t+step]
        if len(test) == 0: break
        X_tr = train[features].values; y_tr = train[target_col].astype(int).values
        X_te = test[features].values
        sc = StandardScaler(); X_tr_s = sc.fit_transform(X_tr); X_te_s = sc.transform(X_te)
        for name, m in [
            ("LogReg", LogisticRegression(C=1.0, max_iter=2000)),
            ("GBC",    GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.03, random_state=42)),
        ]:
            if len(np.unique(y_tr)) < 2: continue
            m.fit(X_tr_s, y_tr)
            try:
                p = m.predict_proba(X_te_s)[:, 1]
            except Exception:
                p = m.predict(X_te_s).astype(float)
            preds[name].iloc[t:t+len(p)] = p
        truth.iloc[t:t+len(test)] = test[target_col].astype(int).values
        t += step
    return preds, truth

def report_reg(preds, truth, lbl, out):
    for name, p in preds.items():
        v = p.notna() & truth.notna()
        if v.sum() < 50: continue
        y = truth[v].values; x = p[v].values
        r2 = r2_score(y, x); cor = float(np.corrcoef(x, y)[0,1])
        print(f"  {lbl}/{name:<6}  R²={r2:+.4f}  corr={cor:+.4f}  n={v.sum()}")
        out.append({"target": lbl, "model": name, "r2": float(r2), "corr": cor, "n": int(v.sum())})

def report_cls(preds, truth, lbl, out):
    for name, p in preds.items():
        v = p.notna() & truth.notna()
        if v.sum() < 50: continue
        y = truth[v].astype(int).values; x = p[v].values
        if len(np.unique(y)) < 2: continue
        auc = roc_auc_score(y, x); base = float(y.mean())
        print(f"  {lbl}/{name:<6}  AUC={auc:.4f}  base={base:.3f}  n={v.sum()}")
        out.append({"target": lbl, "model": name, "auc": float(auc), "base_rate": base, "n": int(v.sum())})

results = []

print(f"\n=== TARGET: log_rv_5d ===")
preds, truth = walk_forward_reg(ALL_FEATS, "target_log_rv_5d")
if preds is not None:
    report_reg(preds, truth, "log_rv_5d", results)

print(f"\n=== TARGET: log_rv_20d ===")
preds, truth = walk_forward_reg(ALL_FEATS, "target_log_rv_20d")
if preds is not None:
    report_reg(preds, truth, "log_rv_20d", results)

print(f"\n=== TARGET: tail_5d ===")
preds, truth = walk_forward_cls(ALL_FEATS, "target_tail_5d")
if preds is not None:
    report_cls(preds, truth, "tail_5d", results)

print(f"\n=== TARGET: fret_5d ===")
preds, truth = walk_forward_reg(ALL_FEATS, "target_fret_5d")
if preds is not None:
    report_reg(preds, truth, "fret_5d", results)

# Per-feature univariate test on best targets — find which features carry signal
print(f"\n=== UNIVARIATE: each creative feature vs log_rv_5d ===")
for f in FEATS_CREATIVE:
    if f not in df.columns: continue
    data = df[[f, "target_log_rv_5d"]].dropna()
    if len(data) < 200: continue
    cor = data[f].corr(data["target_log_rv_5d"])
    half = len(data) // 2
    c1 = data[f].iloc[:half].corr(data["target_log_rv_5d"].iloc[:half])
    c2 = data[f].iloc[half:].corr(data["target_log_rv_5d"].iloc[half:])
    print(f"  {f:<35}  cor={cor:+.3f}  (h1={c1:+.3f}, h2={c2:+.3f})")

print(f"\n=== UNIVARIATE: each creative feature vs tail_5d (AUC) ===")
for f in FEATS_CREATIVE:
    if f not in df.columns: continue
    data = df[[f, "target_tail_5d"]].dropna()
    if len(data) < 200: continue
    if len(data["target_tail_5d"].unique()) < 2: continue
    try:
        auc = roc_auc_score(data["target_tail_5d"], data[f])
    except Exception:
        continue
    print(f"  {f:<35}  AUC={auc:+.3f} (vs 0.5)")

pd.DataFrame(results).to_csv(os.path.join(RES, "phase6_results.csv"), index=False)
df.to_parquet(os.path.join(RES, "aligned_v2.parquet"))
print(f"\nSaved enriched dataset: {os.path.join(RES, 'aligned_v2.parquet')}")
