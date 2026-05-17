"""Wikipedia daily pageviews via Wikimedia REST API."""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "wikipedia_pageviews")
START = "20190101"
END   = "20260515"
PAGES = [
    "Nvidia",
    "Jensen_Huang",
    "Graphics_processing_unit",
    "Artificial_intelligence",
    "CUDA",
    "Generative_artificial_intelligence",
    "OpenAI",
    "ChatGPT",
    "Large_language_model",
    "Transformer_(deep_learning_architecture)",
]

os.makedirs(OUT_DIR, exist_ok=True)

# Pageviews API:
# https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/all-agents/{page}/daily/{start}/{end}

# Long-format CSV: date, page, views
all_rows = []
per_page_summary = {}
for page in PAGES:
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"en.wikipedia/all-access/all-agents/{page}/daily/{START}/{END}")
    try:
        data = json.loads(fetch(url, ua="HypothesisTester alt-data research").decode())
        items = data.get("items", [])
        for it in items:
            # timestamp like "2019010100"
            ts = it["timestamp"]
            d = f"{ts[0:4]}-{ts[4:6]}-{ts[6:8]}"
            all_rows.append({"date": d, "page": page, "views": it["views"]})
        per_page_summary[page] = len(items)
        print(f"{page}: {len(items)} daily values")
        time.sleep(0.25)
    except Exception as e:
        per_page_summary[page] = f"FAIL: {e}"
        print(f"{page}: FAIL {e}")

# Long format
long_path = os.path.join(OUT_DIR, "wikipedia_pageviews_long.csv")
with open(long_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "page", "views"])
    w.writeheader()
    for r in sorted(all_rows, key=lambda x: (x["date"], x["page"])):
        w.writerow(r)

# Wide format
all_dates = sorted({r["date"] for r in all_rows})
wide = {d: {} for d in all_dates}
for r in all_rows:
    wide[r["date"]][r["page"]] = r["views"]

wide_path = os.path.join(OUT_DIR, "wikipedia_pageviews_wide.csv")
with open(wide_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date"] + PAGES)
    for d in all_dates:
        w.writerow([d] + [wide[d].get(p, "") for p in PAGES])

print(f"\nWrote {len(all_rows)} rows to {long_path}")
print(f"Wrote {len(all_dates)} day rows to {wide_path}")
