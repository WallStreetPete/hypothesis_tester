"""Build a single self-contained HTML viewer for NVDA price + all alt-data.

Output: alt_data_viewer.html (open in any browser, no server needed).

Each CSV becomes one or more toggle-able traces. All numeric series are rebased
to 100 at their first valid observation so they overlay on a shared y-axis.
"""
import csv
import json
import os
from collections import defaultdict
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
ALT_ROOT = os.path.join(ROOT, "alt_data")
PRICE_FILE = os.path.join(ROOT, "NVDA_5yr_polygon.csv")
OUT_HTML = os.path.join(ROOT, "alt_data_viewer.html")

# ============================================================
# Helpers
# ============================================================

def read_csv_dict(path):
    with open(path, encoding="utf-8") as f:
        r = csv.DictReader(f)
        return list(r)

def find_date_col(header):
    for cand in ("date", "filed_date", "transaction_date", "publication_date", "as_of"):
        if cand in header:
            return cand
    return None

def daily_count(rows, date_col):
    """Bucket rows by date -> count."""
    out = defaultdict(int)
    for r in rows:
        d = r.get(date_col, "")
        if len(d) == 10:
            out[d] += 1
    return out

def rebase_to_100(date_values):
    """date_values: dict[date]->value. Returns same dict rebased so first=100."""
    if not date_values:
        return {}
    sorted_dates = sorted(date_values.keys())
    base = None
    for d in sorted_dates:
        v = date_values[d]
        if v not in (None, "", 0) and isinstance(v, (int, float)):
            base = v
            break
    if not base:
        return date_values
    return {d: (v / base * 100) if isinstance(v, (int, float)) and v not in (None, "") else None
            for d, v in date_values.items()}

def cumulative(date_values):
    """date_values: dict[date]->count. Returns cumulative."""
    out = {}
    running = 0
    for d in sorted(date_values.keys()):
        running += date_values[d]
        out[d] = running
    return out

# ============================================================
# Build traces
# ============================================================

traces = []  # list of dicts: {name, group, x, y, mode, default_visible}

# ---- NVDA price (primary reference) -------------------------------------
nvda_rows = read_csv_dict(PRICE_FILE)
nvda_dates, nvda_close = [], []
for r in nvda_rows:
    nvda_dates.append(r["date"])
    nvda_close.append(float(r["close"]))
# Sort ascending
pairs = sorted(zip(nvda_dates, nvda_close))
nvda_dates = [p[0] for p in pairs]
nvda_close = [p[1] for p in pairs]
# Rebased
base = nvda_close[0]
nvda_rebased = [v / base * 100 for v in nvda_close]
traces.append({
    "name": "NVDA (rebased)",
    "group": "NVDA",
    "x": nvda_dates,
    "y": nvda_rebased,
    "mode": "lines",
    "visible": True,
    "raw_y": nvda_close,
})

# ---- Cross-asset prices -------------------------------------------------
xa_dir = os.path.join(ALT_ROOT, "cross_asset_prices")
for fn in sorted(os.listdir(xa_dir)):
    if not fn.endswith(".csv"):
        continue
    rows = read_csv_dict(os.path.join(xa_dir, fn))
    if not rows:
        continue
    label = fn[:-4]
    # Prefer adj_close, else close
    key = "adj_close" if "adj_close" in rows[0] and rows[0]["adj_close"] != "" else "close"
    dates, ys, raws = [], [], []
    for r in rows:
        d = r.get("date", "")
        v = r.get(key, "")
        if len(d) != 10:
            continue
        try:
            f = float(v)
            dates.append(d); raws.append(f)
        except (ValueError, TypeError):
            continue
    if len(dates) < 2:
        continue
    pairs = sorted(zip(dates, raws))
    dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
    base = raws[0] if raws[0] != 0 else next((v for v in raws if v), 1)
    ys = [v / base * 100 for v in raws]
    # Group by region
    if "FX_" in label:
        grp = "FX"
    elif label.startswith(("2", "3", "6")) or any(s in label for s in ("TSMC_TW", "ASE", "Hon_Hai", "Quanta", "Wistron", "Wiwynn", "Unimicron", "MediaTek", "UMC", "Delta_Electronics")):
        grp = "Taiwan supply chain"
    elif any(s in label for s in ("Tokyo_Electron", "Advantest", "Lasertec", "Shin_Etsu", "Sumco", "Disco")):
        grp = "Japan equipment"
    elif "Samsung" in label or "SK_Hynix" in label:
        grp = "Korea HBM"
    elif "Treasury" in label:
        grp = "Macro"
    elif any(s in label for s in ("SOX_", "NDX_", "SPX_", "VIX", "QQQ", "SPY")):
        grp = "Indices"
    else:
        grp = "US semis & related"
    traces.append({
        "name": label,
        "group": grp,
        "x": dates,
        "y": ys,
        "mode": "lines",
        "visible": "legendonly",
        "raw_y": raws,
    })

# ---- Treasury yields from fred_macro folder -----------------------------
fred_dir = os.path.join(ALT_ROOT, "fred_macro")
for fn in sorted(os.listdir(fred_dir)):
    if not fn.endswith(".csv"):
        continue
    rows = read_csv_dict(os.path.join(fred_dir, fn))
    if not rows:
        continue
    label = fn[:-4]
    dates, ys = [], []
    for r in rows:
        d = r.get("date", "")
        v = r.get("value", "")
        if len(d) != 10:
            continue
        try:
            ys.append(float(v)); dates.append(d)
        except (ValueError, TypeError):
            continue
    if len(dates) < 2:
        continue
    pairs = sorted(zip(dates, ys))
    dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
    base = raws[0] if raws[0] != 0 else next((v for v in raws if v != 0), 1)
    ys = [v / base * 100 for v in raws]
    traces.append({
        "name": label,
        "group": "Macro",
        "x": dates,
        "y": ys,
        "mode": "lines",
        "visible": "legendonly",
        "raw_y": raws,
    })

# ---- FINRA short volume -------------------------------------------------
short_path = os.path.join(ALT_ROOT, "finra_short_volume", "nvda_finra_short_volume.csv")
if os.path.exists(short_path):
    rows = read_csv_dict(short_path)
    dates, ratios, vols = [], [], []
    for r in rows:
        d = r.get("date", "")
        if len(d) != 10:
            continue
        try:
            ratios.append(float(r["short_ratio"]))
            vols.append(int(r["short_volume"]))
            dates.append(d)
        except (ValueError, TypeError):
            continue
    pairs = sorted(zip(dates, ratios, vols))
    dates = [p[0] for p in pairs]
    ratios = [p[1] for p in pairs]
    vols = [p[2] for p in pairs]
    traces.append({"name": "NVDA short ratio", "group": "Positioning",
                   "x": dates, "y": [r * 100 for r in ratios],  # show as %
                   "mode": "lines", "visible": "legendonly", "raw_y": ratios,
                   "y_unit": "%"})
    base_v = vols[0] or next((v for v in vols if v), 1)
    traces.append({"name": "NVDA short volume (rebased)", "group": "Positioning",
                   "x": dates, "y": [v / base_v * 100 for v in vols],
                   "mode": "lines", "visible": "legendonly", "raw_y": vols})

# ---- NVDA Form 4 insider net activity -----------------------------------
form4_path = os.path.join(ALT_ROOT, "nvda_form4", "nvda_form4_transactions.csv")
if os.path.exists(form4_path):
    rows = read_csv_dict(form4_path)
    # Net shares sold = code=S (acquired_disposed=D) minus P
    daily_net = defaultdict(float)
    daily_value = defaultdict(float)
    for r in rows:
        d = r.get("transaction_date", "")
        if len(d) != 10:
            continue
        try:
            shares = float(r.get("shares") or 0)
            price = float(r.get("price_per_share") or 0)
        except ValueError:
            continue
        ad = r.get("acquired_disposed", "")
        sign = -1 if ad == "D" else 1 if ad == "A" else 0
        daily_net[d] += sign * shares
        daily_value[d] += sign * shares * price
    sorted_dates = sorted(set(daily_net.keys()))
    cum_shares = []
    running = 0
    for d in sorted_dates:
        running += daily_net[d]
        cum_shares.append(running)
    traces.append({"name": "Insider cumulative net shares",
                   "group": "Positioning",
                   "x": sorted_dates, "y": cum_shares,
                   "mode": "lines", "visible": "legendonly", "raw_y": cum_shares,
                   "y_unit": "shares"})

# ---- Wikipedia pageviews ------------------------------------------------
wiki_path = os.path.join(ALT_ROOT, "wikipedia_pageviews", "wikipedia_pageviews_wide.csv")
if os.path.exists(wiki_path):
    rows = read_csv_dict(wiki_path)
    header = list(rows[0].keys()) if rows else []
    pages = [h for h in header if h != "date"]
    for page in pages:
        dates, vals = [], []
        for r in rows:
            d = r.get("date", "")
            v = r.get(page, "")
            if len(d) != 10:
                continue
            try:
                vals.append(int(v)); dates.append(d)
            except (ValueError, TypeError):
                continue
        if len(dates) < 2:
            continue
        pairs = sorted(zip(dates, vals))
        dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
        base = next((v for v in raws if v), 1)
        ys = [v / base * 100 for v in raws]
        traces.append({"name": f"Wiki: {page}",
                       "group": "Attention (Wikipedia)",
                       "x": dates, "y": ys, "mode": "lines",
                       "visible": "legendonly", "raw_y": raws,
                       "y_unit": "views"})

# ---- Hacker News daily story counts -------------------------------------
hn_path = os.path.join(ALT_ROOT, "hackernews", "hn_nvidia_daily.csv")
if os.path.exists(hn_path):
    rows = read_csv_dict(hn_path)
    dates, sc, pt, cm = [], [], [], []
    for r in rows:
        d = r.get("date", "")
        if len(d) != 10:
            continue
        dates.append(d)
        sc.append(int(r["story_count"]))
        pt.append(int(r["total_points"]))
        cm.append(int(r["total_comments"]))
    pairs = sorted(zip(dates, sc, pt, cm))
    dates = [p[0] for p in pairs]; sc=[p[1] for p in pairs]; pt=[p[2] for p in pairs]; cm=[p[3] for p in pairs]
    # 7-day rolling sums to smooth (counts are spiky)
    def rolling(vals, w=7):
        out = []
        for i in range(len(vals)):
            out.append(sum(vals[max(0,i-w+1):i+1]))
        return out
    sc7 = rolling(sc); pt7 = rolling(pt); cm7 = rolling(cm)
    base = next((v for v in sc7 if v), 1)
    traces.append({"name": "HN: NVDA stories (7d sum, rebased)",
                   "group": "Attention (HN)",
                   "x": dates, "y": [v / base * 100 for v in sc7], "mode": "lines",
                   "visible": "legendonly", "raw_y": sc7, "y_unit": "stories"})
    base = next((v for v in pt7 if v), 1)
    traces.append({"name": "HN: NVDA points (7d sum, rebased)",
                   "group": "Attention (HN)",
                   "x": dates, "y": [v / base * 100 for v in pt7], "mode": "lines",
                   "visible": "legendonly", "raw_y": pt7, "y_unit": "points"})

# ---- Exa news daily counts ----------------------------------------------
exa_path = os.path.join(ALT_ROOT, "exa_news", "exa_nvda_daily_counts.csv")
if os.path.exists(exa_path):
    rows = read_csv_dict(exa_path)
    dates, vals = [], []
    for r in rows:
        d = r.get("date", "")
        if len(d) != 10:
            continue
        try:
            vals.append(int(r["story_count"])); dates.append(d)
        except ValueError:
            continue
    pairs = sorted(zip(dates, vals))
    dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
    base = next((v for v in raws if v), 1)
    traces.append({"name": "Exa: NVDA daily news (rebased)",
                   "group": "Attention (News)",
                   "x": dates, "y": [v / base * 100 for v in raws], "mode": "lines",
                   "visible": "legendonly", "raw_y": raws, "y_unit": "stories"})

# ---- Federal Register events --------------------------------------------
fr_path = os.path.join(ALT_ROOT, "federal_register", "federal_register_events.csv")
if os.path.exists(fr_path):
    rows = read_csv_dict(fr_path)
    # Daily count + cumulative
    daily = defaultdict(int)
    for r in rows:
        d = r.get("publication_date", "")
        if len(d) == 10:
            daily[d] += 1
    sorted_dates = sorted(daily.keys())
    counts = [daily[d] for d in sorted_dates]
    # 30d rolling sum to make trend visible
    def rolling(vals, w=30):
        out = []
        for i in range(len(vals)):
            out.append(sum(vals[max(0,i-w+1):i+1]))
        return out
    r30 = rolling(counts)
    base = next((v for v in r30 if v), 1)
    traces.append({"name": "FedReg: policy events (30d sum, rebased)",
                   "group": "Policy",
                   "x": sorted_dates, "y": [v / base * 100 for v in r30],
                   "mode": "lines", "visible": "legendonly", "raw_y": r30,
                   "y_unit": "events"})

# ---- EDGAR cross-filer NVDA mentions -----------------------------------
ef_path = os.path.join(ALT_ROOT, "edgar_fulltext_nvda", "edgar_nvda_mentions_daily.csv")
if os.path.exists(ef_path):
    rows = read_csv_dict(ef_path)
    dates, totals = [], []
    for r in rows:
        d = r.get("date", "")
        if len(d) != 10:
            continue
        try:
            totals.append(int(r["total"])); dates.append(d)
        except ValueError:
            continue
    pairs = sorted(zip(dates, totals))
    dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
    def rolling(vals, w=30):
        out=[]
        for i in range(len(vals)):
            out.append(sum(vals[max(0,i-w+1):i+1]))
        return out
    r30 = rolling(raws)
    base = next((v for v in r30 if v), 1)
    traces.append({"name": "EDGAR: cross-filer NVDA mentions (30d sum, rebased)",
                   "group": "Attention (EDGAR)",
                   "x": dates, "y": [v / base * 100 for v in r30],
                   "mode": "lines", "visible": "legendonly", "raw_y": r30,
                   "y_unit": "mentions"})

# ---- AI lab announcements -----------------------------------------------
ai_path = os.path.join(ALT_ROOT, "ai_lab_announcements", "ai_lab_posts_daily.csv")
if os.path.exists(ai_path):
    rows = read_csv_dict(ai_path)
    if rows:
        header = list(rows[0].keys())
        labs = [h for h in header if h not in ("date", "total")]
        for lab in labs:
            dates, vals = [], []
            for r in rows:
                d = r.get("date", "")
                v = r.get(lab, "")
                if len(d) != 10:
                    continue
                try:
                    vals.append(int(v)); dates.append(d)
                except (ValueError, TypeError):
                    continue
            pairs = sorted(zip(dates, vals))
            dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
            def rolling(vals, w=30):
                out=[]
                for i in range(len(vals)):
                    out.append(sum(vals[max(0,i-w+1):i+1]))
                return out
            r30 = rolling(raws)
            base = next((v for v in r30 if v), 1)
            traces.append({"name": f"AI lab posts: {lab} (30d, rebased)",
                           "group": "AI labs",
                           "x": dates, "y": [v / base * 100 for v in r30],
                           "mode": "lines", "visible": "legendonly", "raw_y": r30,
                           "y_unit": "posts"})

# ---- arXiv daily AI paper counts ----------------------------------------
ax_path = os.path.join(ALT_ROOT, "arxiv_ai_papers", "arxiv_daily_counts.csv")
if os.path.exists(ax_path):
    rows = read_csv_dict(ax_path)
    if rows:
        header = list(rows[0].keys())
        cats = [h for h in header if h not in ("date", "total")]
        for cat in cats:
            dates, vals = [], []
            for r in rows:
                d = r.get("date", "")
                v = r.get(cat, "")
                if len(d) != 10:
                    continue
                try:
                    vals.append(int(v)); dates.append(d)
                except (ValueError, TypeError):
                    continue
            if len(dates) < 2:
                continue
            pairs = sorted(zip(dates, vals))
            dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
            def rolling(vals, w=7):
                out=[]
                for i in range(len(vals)):
                    out.append(sum(vals[max(0,i-w+1):i+1]))
                return out
            r7 = rolling(raws)
            base = next((v for v in r7 if v), 1)
            traces.append({"name": f"arXiv: {cat} (7d sum, rebased)",
                           "group": "arXiv",
                           "x": dates, "y": [v / base * 100 for v in r7],
                           "mode": "lines", "visible": "legendonly", "raw_y": r7,
                           "y_unit": "papers"})

# ---- GitHub commits long ------------------------------------------------
gh_path = os.path.join(ALT_ROOT, "github_ai_repos", "github_daily_commits_long.csv")
if os.path.exists(gh_path):
    rows = read_csv_dict(gh_path)
    by_repo = defaultdict(list)
    for r in rows:
        d = r.get("date", "")
        v = r.get("commits", "")
        if len(d) != 10:
            continue
        try:
            by_repo[r["repo"]].append((d, int(v)))
        except ValueError:
            continue
    for repo, pairs in sorted(by_repo.items()):
        pairs.sort()
        dates = [p[0] for p in pairs]
        raws = [p[1] for p in pairs]
        def rolling(vals, w=7):
            out=[]
            for i in range(len(vals)):
                out.append(sum(vals[max(0,i-w+1):i+1]))
            return out
        r7 = rolling(raws)
        base = next((v for v in r7 if v), 1)
        traces.append({"name": f"GH: {repo} (7d commits, rebased)",
                       "group": "GitHub AI repos",
                       "x": dates, "y": [v / base * 100 for v in r7],
                       "mode": "lines", "visible": "legendonly", "raw_y": r7,
                       "y_unit": "commits"})

# ---- Huggingface daily new models ---------------------------------------
hf_path = os.path.join(ALT_ROOT, "huggingface_models", "huggingface_daily_new_models.csv")
if os.path.exists(hf_path):
    rows = read_csv_dict(hf_path)
    dates, vals = [], []
    for r in rows:
        d = r.get("date", "")
        v = r.get("new_models", "")
        if len(d) != 10:
            continue
        try:
            vals.append(int(v)); dates.append(d)
        except ValueError:
            continue
    if len(dates) >= 2:
        pairs = sorted(zip(dates, vals))
        dates = [p[0] for p in pairs]; raws = [p[1] for p in pairs]
        base = next((v for v in raws if v), 1)
        traces.append({"name": "HF: new models per day (rebased)",
                       "group": "HuggingFace",
                       "x": dates, "y": [v / base * 100 for v in raws],
                       "mode": "lines", "visible": "legendonly", "raw_y": raws,
                       "y_unit": "models"})

# ============================================================
# Color assignment by group
# ============================================================

GROUP_COLORS = {
    "NVDA": "#76B900",  # NVDA green
    "US semis & related": "#1f77b4",
    "Taiwan supply chain": "#ff7f0e",
    "Japan equipment": "#d62728",
    "Korea HBM": "#9467bd",
    "Indices": "#8c564b",
    "FX": "#e377c2",
    "Macro": "#7f7f7f",
    "Positioning": "#bcbd22",
    "Attention (Wikipedia)": "#17becf",
    "Attention (HN)": "#aec7e8",
    "Attention (News)": "#ffbb78",
    "Attention (EDGAR)": "#98df8a",
    "Policy": "#ff9896",
    "AI labs": "#c5b0d5",
    "arXiv": "#c49c94",
    "GitHub AI repos": "#f7b6d2",
    "HuggingFace": "#dbdb8d",
}

# ============================================================
# Build plotly figure JSON
# ============================================================

plotly_traces = []
for i, t in enumerate(traces):
    color = GROUP_COLORS.get(t["group"], "#888888")
    plotly_traces.append({
        "type": "scatter",
        "mode": t["mode"],
        "name": t["name"],
        "x": t["x"],
        "y": t["y"],
        "visible": t["visible"],
        "legendgroup": t["group"],
        "legendgrouptitle": {"text": t["group"]},
        "line": {"width": 1.5, "color": color},
        "hovertemplate": "%{x|%Y-%m-%d}<br><b>%{y:.2f}</b> (rebased)<extra>%{fullData.name}</extra>",
    })

layout = {
    "title": {"text": f"NVDA + Alt-Data Viewer  ·  {len(traces)} series  ·  click legend to toggle",
              "x": 0.02, "xanchor": "left"},
    "xaxis": {
        "type": "date",
        "rangeslider": {"visible": True, "thickness": 0.05},
        "rangeselector": {
            "buttons": [
                {"count": 3, "label": "3M",  "step": "month", "stepmode": "backward"},
                {"count": 6, "label": "6M",  "step": "month", "stepmode": "backward"},
                {"count": 1, "label": "1Y",  "step": "year",  "stepmode": "backward"},
                {"count": 3, "label": "3Y",  "step": "year",  "stepmode": "backward"},
                {"step": "all", "label": "All"},
            ],
        },
    },
    "yaxis": {
        "title": "Rebased to 100 at first observation (log scale)",
        "type": "log",
    },
    "hovermode": "x unified",
    "legend": {
        "groupclick": "togglegroup",
        "orientation": "v",
        "x": 1.02,
        "y": 1.0,
        "xanchor": "left",
        "font": {"size": 10},
    },
    "margin": {"l": 70, "r": 350, "t": 60, "b": 60},
    "height": 800,
    "template": "plotly_white",
}

config = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}

# Sort traces alphabetically within group for nicer legend; NVDA first
plotly_traces.sort(key=lambda t: (0 if t["legendgroup"] == "NVDA" else 1, t["legendgroup"], t["name"]))

# ============================================================
# Emit HTML
# ============================================================

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>NVDA Alt-Data Viewer</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  body {{ font-family: -apple-system, system-ui, sans-serif; margin: 0; padding: 16px; background: #fafafa; }}
  h1 {{ font-size: 1.1rem; margin: 0 0 8px 0; }}
  .hint {{ color: #666; font-size: 0.85rem; margin-bottom: 12px; }}
  .controls {{ margin: 8px 0; }}
  .controls button {{
    padding: 4px 10px; margin: 2px; font-size: 12px; border: 1px solid #ccc;
    background: #fff; cursor: pointer; border-radius: 4px;
  }}
  .controls button:hover {{ background: #eee; }}
  #chart {{ width: 100%; min-height: 800px; }}
</style>
</head>
<body>
  <h1>NVDA + Alt-Data Viewer  &middot;  {len(traces)} series</h1>
  <div class="hint">
    Click any series in the legend to toggle visibility. Click a <b>group header</b>
    (e.g. &quot;Taiwan supply chain&quot;) to toggle the whole group on/off.
    All series rebased to 100 at first observation. Y-axis is log so wide-range
    series (e.g. cumulative counts) stay readable next to price.
  </div>
  <div class="controls">
    <button onclick="showOnly(['NVDA'])">Just NVDA</button>
    <button onclick="showOnly(['NVDA','US semis & related'])">NVDA + US semis</button>
    <button onclick="showOnly(['NVDA','Taiwan supply chain'])">NVDA + Taiwan</button>
    <button onclick="showOnly(['NVDA','FX'])">NVDA + FX</button>
    <button onclick="showOnly(['NVDA','Macro'])">NVDA + Macro</button>
    <button onclick="showOnly(['NVDA','Positioning'])">NVDA + Positioning</button>
    <button onclick="showOnly(['NVDA','Attention (Wikipedia)','Attention (HN)','Attention (News)','Attention (EDGAR)'])">NVDA + All attention</button>
    <button onclick="showOnly(['NVDA','Policy'])">NVDA + Policy</button>
    <button onclick="showOnly(['NVDA','AI labs','arXiv','GitHub AI repos','HuggingFace'])">NVDA + AI activity</button>
    <button onclick="showAll(true)">Show all</button>
    <button onclick="showAll(false)">Hide all (except NVDA)</button>
  </div>
  <div id="chart"></div>
<script>
const traces = {json.dumps(plotly_traces)};
const layout = {json.dumps(layout)};
const config = {json.dumps(config)};
Plotly.newPlot('chart', traces, layout, config);

function showOnly(groups) {{
  const upd = traces.map(t => groups.includes(t.legendgroup) ? true : 'legendonly');
  Plotly.restyle('chart', {{visible: upd}});
}}
function showAll(visible) {{
  const upd = traces.map(t => (t.legendgroup === 'NVDA' || visible) ? true : 'legendonly');
  Plotly.restyle('chart', {{visible: upd}});
}}
</script>
</body>
</html>
"""

with open(OUT_HTML, "w", encoding="utf-8") as f:
    f.write(html)

# Summary
by_group = defaultdict(int)
for t in traces:
    by_group[t["group"]] += 1
print(f"Wrote {OUT_HTML}")
print(f"Total traces: {len(traces)}")
print(f"By group:")
for g, n in sorted(by_group.items(), key=lambda x: -x[1]):
    print(f"  {g:<30} {n}")
print(f"\nHTML size: {os.path.getsize(OUT_HTML)/1024:.1f} KB")
