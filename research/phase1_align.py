"""Phase 1: Build the master aligned feature dataset.

Loads NVDA polygon prices + every alt-data CSV. Aligns to NVDA trading days.
Computes raw, log-diff, % change, 7d/30d rolling stats, z-scores.
Computes targets: 1d/5d/20d forward log returns.
Saves to research/results/aligned.parquet.
"""
import os
import sys
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALT = os.path.join(ROOT, "alt_data")
OUT = os.path.join(ROOT, "research", "results")
os.makedirs(OUT, exist_ok=True)

# ============================================================
# Load NVDA price (target)
# ============================================================
nvda = pd.read_csv(os.path.join(ROOT, "NVDA_5yr_polygon.csv"), parse_dates=["date"])
nvda = nvda.sort_values("date").set_index("date")
# Use close as price; log returns
nvda["nvda_close"] = nvda["close"].astype(float)
nvda["nvda_logret_1d"] = np.log(nvda["nvda_close"] / nvda["nvda_close"].shift(1))
# FORWARD returns (these are the targets — value at time t is the return from t to t+h)
nvda["nvda_fret_1d"]  = np.log(nvda["nvda_close"].shift(-1)  / nvda["nvda_close"])
nvda["nvda_fret_5d"]  = np.log(nvda["nvda_close"].shift(-5)  / nvda["nvda_close"])
nvda["nvda_fret_20d"] = np.log(nvda["nvda_close"].shift(-20) / nvda["nvda_close"])

# Trading-day index (NVDA's calendar)
trading_days = nvda.index

print(f"NVDA: {len(nvda)} trading days, {trading_days.min().date()} -> {trading_days.max().date()}")

# ============================================================
# Feature loaders
# ============================================================

features = pd.DataFrame(index=trading_days)

def add_feature(name, series):
    """Add a series to features, aligned to trading_days, forward-filled across gaps."""
    s = pd.Series(series).copy()
    s = s.sort_index()
    s = s[~s.index.duplicated(keep="last")]
    # Reindex to trading days and forward-fill (typical for macro / less-frequent data)
    s_aligned = s.reindex(trading_days, method="ffill")
    features[name] = s_aligned

def load_price_series(path, label):
    df = pd.read_csv(path, parse_dates=["date"])
    df = df.sort_values("date").set_index("date")
    col = "adj_close" if "adj_close" in df.columns and df["adj_close"].notna().any() else "close"
    raw = df[col].astype(float)
    add_feature(f"{label}__close", raw)
    add_feature(f"{label}__logret_1d", np.log(raw / raw.shift(1)))
    add_feature(f"{label}__logret_5d", np.log(raw / raw.shift(5)))
    if "volume" in df.columns:
        try:
            v = df["volume"].astype(float)
            add_feature(f"{label}__volume_log", np.log1p(v))
            add_feature(f"{label}__volume_chg7d", np.log(v / v.rolling(7).mean()))
        except Exception:
            pass

# --- Cross-asset prices ---
xa = os.path.join(ALT, "cross_asset_prices")
for fn in sorted(os.listdir(xa)):
    if not fn.endswith(".csv"):
        continue
    label = fn[:-4]
    if label == "NVDA_yahoo":  # avoid leakage with target
        continue
    try:
        load_price_series(os.path.join(xa, fn), f"xa_{label}")
    except Exception as e:
        print(f"  xa {label}: {e}")

# --- Treasury yields from fred_macro ---
fred = os.path.join(ALT, "fred_macro")
for fn in sorted(os.listdir(fred)):
    if not fn.endswith(".csv"):
        continue
    label = fn[:-4]
    try:
        df = pd.read_csv(os.path.join(fred, fn), parse_dates=["date"])
        df = df.sort_values("date").set_index("date")
        v = pd.to_numeric(df["value"], errors="coerce")
        add_feature(f"macro_{label}__level", v)
        add_feature(f"macro_{label}__chg1d", v.diff(1))
        add_feature(f"macro_{label}__chg5d", v.diff(5))
    except Exception as e:
        print(f"  macro {label}: {e}")

# --- FINRA short volume ---
sh = os.path.join(ALT, "finra_short_volume", "nvda_finra_short_volume.csv")
if os.path.exists(sh):
    df = pd.read_csv(sh, parse_dates=["date"]).sort_values("date").set_index("date")
    add_feature("short__ratio", df["short_ratio"].astype(float))
    add_feature("short__ratio_z30", (df["short_ratio"] - df["short_ratio"].rolling(30).mean()) / df["short_ratio"].rolling(30).std())
    add_feature("short__vol_log", np.log1p(df["short_volume"].astype(float)))
    add_feature("short__vol_chg7d", np.log(df["short_volume"] / df["short_volume"].rolling(7).mean()))

# --- Form 4 insider activity (daily aggregated) ---
f4 = os.path.join(ALT, "nvda_form4", "nvda_form4_transactions.csv")
if os.path.exists(f4):
    df = pd.read_csv(f4)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
    df = df.dropna(subset=["transaction_date"])
    df["shares"] = pd.to_numeric(df["shares"], errors="coerce").fillna(0)
    df["price_per_share"] = pd.to_numeric(df["price_per_share"], errors="coerce").fillna(0)
    sign = df["acquired_disposed"].map({"A": 1, "D": -1}).fillna(0)
    df["signed_shares"] = sign * df["shares"]
    df["signed_value"] = df["signed_shares"] * df["price_per_share"]
    # only non-derivative + S-code real cash sells: code == "S"
    is_sell = (df["kind"] == "non_derivative") & (df["code"].isin(["S"]))
    df["sell_value"] = np.where(is_sell, df["shares"] * df["price_per_share"], 0)
    daily = df.groupby("transaction_date").agg(
        insider_net_shares=("signed_shares", "sum"),
        insider_net_value=("signed_value", "sum"),
        insider_sell_value=("sell_value", "sum"),
        insider_n_filings=("accession", "nunique"),
    )
    add_feature("insider_net_shares", daily["insider_net_shares"])
    add_feature("insider_net_value", daily["insider_net_value"])
    add_feature("insider_sell_value", daily["insider_sell_value"])
    add_feature("insider_sell_value_log", np.log1p(daily["insider_sell_value"].clip(lower=0)))
    add_feature("insider_n_filings", daily["insider_n_filings"])
    # 30d rolling sums of sell value
    rs = daily["insider_sell_value"].rolling(30, min_periods=1).sum()
    add_feature("insider_sell_value_30d", rs)

# --- Wikipedia pageviews (wide) ---
wp = os.path.join(ALT, "wikipedia_pageviews", "wikipedia_pageviews_wide.csv")
if os.path.exists(wp):
    df = pd.read_csv(wp, parse_dates=["date"]).sort_values("date").set_index("date")
    for col in df.columns:
        v = pd.to_numeric(df[col], errors="coerce")
        add_feature(f"wiki_{col}__views_log", np.log1p(v))
        # 7d rolling z-score (vs preceding 30d window) to capture spikes
        roll_mean = v.rolling(30, min_periods=10).mean()
        roll_std  = v.rolling(30, min_periods=10).std()
        add_feature(f"wiki_{col}__z30", (v - roll_mean) / roll_std)

# --- Hacker News daily ---
hn = os.path.join(ALT, "hackernews", "hn_nvidia_daily.csv")
if os.path.exists(hn):
    df = pd.read_csv(hn, parse_dates=["date"]).sort_values("date").set_index("date")
    for col in ("story_count", "total_points", "total_comments"):
        v = pd.to_numeric(df[col], errors="coerce").fillna(0)
        add_feature(f"hn_{col}_log", np.log1p(v))
        add_feature(f"hn_{col}_7d", v.rolling(7, min_periods=1).sum())
        roll_mean = v.rolling(30, min_periods=10).mean()
        roll_std  = v.rolling(30, min_periods=10).std()
        add_feature(f"hn_{col}_z30", (v - roll_mean) / roll_std)

# --- Exa news daily ---
ex = os.path.join(ALT, "exa_news", "exa_nvda_daily_counts.csv")
if os.path.exists(ex):
    df = pd.read_csv(ex, parse_dates=["date"]).sort_values("date").set_index("date")
    v = pd.to_numeric(df["story_count"], errors="coerce").fillna(0)
    add_feature("exa_news_log", np.log1p(v))
    add_feature("exa_news_z30", (v - v.rolling(30, min_periods=10).mean()) / v.rolling(30, min_periods=10).std())
    add_feature("exa_news_7d", v.rolling(7, min_periods=1).sum())

# --- Federal Register policy events ---
fr = os.path.join(ALT, "federal_register", "federal_register_events.csv")
if os.path.exists(fr):
    df = pd.read_csv(fr)
    df["publication_date"] = pd.to_datetime(df["publication_date"], errors="coerce")
    df = df.dropna(subset=["publication_date"])
    # Daily count, by matched query subgroup
    daily = df.groupby("publication_date").size().rename("policy_events")
    add_feature("policy_events", daily)
    add_feature("policy_events_30d", daily.rolling(30, min_periods=1).sum())
    # BIS-specific (export-control related)
    bis_mask = df["matched_queries"].str.contains("BIS", na=False)
    bis_daily = df[bis_mask].groupby("publication_date").size().rename("policy_BIS")
    add_feature("policy_BIS", bis_daily)
    add_feature("policy_BIS_30d", bis_daily.rolling(30, min_periods=1).sum())

# --- EDGAR full-text cross-filer mentions ---
ef = os.path.join(ALT, "edgar_fulltext_nvda", "edgar_nvda_mentions_daily.csv")
if os.path.exists(ef):
    df = pd.read_csv(ef, parse_dates=["date"]).sort_values("date").set_index("date")
    v = pd.to_numeric(df["total"], errors="coerce").fillna(0)
    add_feature("edgar_mentions", v)
    add_feature("edgar_mentions_30d", v.rolling(30, min_periods=1).sum())

# --- AI lab announcements ---
al = os.path.join(ALT, "ai_lab_announcements", "ai_lab_posts_daily.csv")
if os.path.exists(al):
    df = pd.read_csv(al, parse_dates=["date"]).sort_values("date").set_index("date")
    for col in df.columns:
        if col == "date":
            continue
        v = pd.to_numeric(df[col], errors="coerce").fillna(0)
        add_feature(f"ailab_{col}_30d", v.rolling(30, min_periods=1).sum())

# --- arXiv daily counts ---
ax = os.path.join(ALT, "arxiv_ai_papers", "arxiv_daily_counts.csv")
if os.path.exists(ax):
    df = pd.read_csv(ax, parse_dates=["date"]).sort_values("date").set_index("date")
    for col in df.columns:
        if col == "date":
            continue
        v = pd.to_numeric(df[col], errors="coerce").fillna(0)
        add_feature(f"arxiv_{col}_7d", v.rolling(7, min_periods=1).sum())

# --- GitHub daily commits long ---
gh = os.path.join(ALT, "github_ai_repos", "github_daily_commits_long.csv")
if os.path.exists(gh):
    df = pd.read_csv(gh, parse_dates=["date"])
    pv = df.pivot_table(index="date", columns="repo", values="commits", aggfunc="sum").fillna(0)
    for col in pv.columns:
        safe = col.replace("/", "_")
        v = pv[col]
        add_feature(f"gh_{safe}_7d", v.rolling(7, min_periods=1).sum())

# --- Huggingface daily new models ---
hf = os.path.join(ALT, "huggingface_models", "huggingface_daily_new_models.csv")
if os.path.exists(hf):
    df = pd.read_csv(hf, parse_dates=["date"]).sort_values("date").set_index("date")
    v = pd.to_numeric(df["new_models"], errors="coerce").fillna(0)
    add_feature("hf_new_models", v)
    add_feature("hf_new_models_7d", v.rolling(7, min_periods=1).sum())

# ============================================================
# Combine + clean
# ============================================================

master = pd.concat([features,
                    nvda[["nvda_close", "nvda_logret_1d",
                          "nvda_fret_1d", "nvda_fret_5d", "nvda_fret_20d"]]], axis=1)

# Drop features that are all NaN (e.g. ARM listed only since 2023)
all_nan_cols = master.columns[master.isna().all()].tolist()
master = master.drop(columns=all_nan_cols)

# Replace inf with NaN
master = master.replace([np.inf, -np.inf], np.nan)

# Coverage report
non_null_pct = (master.notna().sum() / len(master)).sort_values(ascending=False)

print(f"\nMaster shape: {master.shape}  ({master.shape[1]} features, {len(master)} days)")
print(f"\nCoverage (% non-null) — top 20:")
print(non_null_pct.head(20).round(3).to_string())
print(f"\nCoverage — bottom 20:")
print(non_null_pct.tail(20).round(3).to_string())

# Save
out_parquet = os.path.join(OUT, "aligned.parquet")
out_csv     = os.path.join(OUT, "aligned.csv")
master.to_parquet(out_parquet)
master.to_csv(out_csv)
print(f"\nWrote {out_parquet}  ({os.path.getsize(out_parquet)/1024:.0f} KB)")
print(f"Wrote {out_csv}      ({os.path.getsize(out_csv)/1024:.0f} KB)")
