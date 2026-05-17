"""AI lab announcement timelines — OpenAI, Anthropic, DeepMind, xAI.

Most of these labs ship a JSON-API'd or RSS-able index. We try a few endpoints
per lab and fall back gracefully.
"""
import csv
import json
import os
import re
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "ai_lab_announcements")
os.makedirs(OUT_DIR, exist_ok=True)

all_rows = []

# --- OpenAI ----------------------------------------------------------------
# OpenAI's blog/news pages are JS-rendered. RSS not officially exposed.
# Fallback: just scrape the news index HTML for h2/h3 + dates.
def fetch_openai():
    rows = []
    try:
        body = fetch("https://openai.com/news/", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        # Look for JSON-LD or embedded data in the HTML
        # Heuristic: hrefs to /index/<slug>/ paired with a date string nearby
        # Pull from sitemap which is more reliable.
        sm = fetch("https://openai.com/sitemap.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        # Sitemap may list news/blog URLs with lastmod dates
        urls = re.findall(r"<loc>(https://openai\.com/index/[^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", sm)
        for u, d in urls:
            date_only = d[:10]
            slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
            rows.append({"date": date_only, "lab": "OpenAI", "title": slug, "url": u})
    except Exception as e:
        print(f"  OpenAI: error {e}")
    return rows

# --- Anthropic -------------------------------------------------------------
def fetch_anthropic():
    rows = []
    try:
        sm = fetch("https://www.anthropic.com/sitemap.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        # News URLs are like /news/<slug>
        urls = re.findall(r"<loc>(https://www\.anthropic\.com/news/[^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", sm)
        for u, d in urls:
            date_only = d[:10] if d else ""
            slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
            rows.append({"date": date_only, "lab": "Anthropic", "title": slug, "url": u})
    except Exception as e:
        print(f"  Anthropic: error {e}")
    return rows

# --- DeepMind --------------------------------------------------------------
def fetch_deepmind():
    rows = []
    try:
        sm = fetch("https://deepmind.google/sitemap.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        urls = re.findall(r"<loc>(https://deepmind\.google/(?:discover|blog|research)/[^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", sm)
        for u, d in urls:
            date_only = d[:10] if d else ""
            slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
            rows.append({"date": date_only, "lab": "DeepMind", "title": slug, "url": u})
    except Exception as e:
        print(f"  DeepMind: error {e}")
    return rows

# --- Meta AI ---------------------------------------------------------------
def fetch_meta_ai():
    rows = []
    try:
        sm = fetch("https://ai.meta.com/sitemap.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        urls = re.findall(r"<loc>(https://ai\.meta\.com/(?:blog|research)/[^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", sm)
        for u, d in urls:
            date_only = d[:10] if d else ""
            slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
            rows.append({"date": date_only, "lab": "MetaAI", "title": slug, "url": u})
    except Exception as e:
        print(f"  MetaAI: error {e}")
    return rows

# --- xAI -------------------------------------------------------------------
def fetch_xai():
    rows = []
    try:
        sm = fetch("https://x.ai/sitemap.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        urls = re.findall(r"<loc>(https://x\.ai/(?:news|blog)/[^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", sm)
        for u, d in urls:
            date_only = d[:10] if d else ""
            slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
            rows.append({"date": date_only, "lab": "xAI", "title": slug, "url": u})
    except Exception as e:
        print(f"  xAI: error {e}")
    return rows

# --- NVIDIA newsroom -------------------------------------------------------
def fetch_nvidia_news():
    rows = []
    try:
        sm = fetch("https://blogs.nvidia.com/sitemap_index.xml", ua="Mozilla/5.0").decode("utf-8", errors="replace")
        # sitemap_index lists child sitemaps; pull them
        child_urls = re.findall(r"<loc>([^<]+)</loc>", sm)
        for cu in child_urls[:20]:
            try:
                if not cu.endswith(".xml"):
                    continue
                ch = fetch(cu, ua="Mozilla/5.0").decode("utf-8", errors="replace")
                # Extract post URLs with lastmod
                for u, d in re.findall(r"<loc>(https://blogs\.nvidia\.com/blog/[^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", ch):
                    date_only = d[:10] if d else ""
                    slug = u.rstrip("/").split("/")[-1].replace("-", " ").title()
                    rows.append({"date": date_only, "lab": "NVIDIA_Blog", "title": slug, "url": u})
                time.sleep(0.3)
            except Exception:
                continue
    except Exception as e:
        print(f"  NVIDIA: error {e}")
    return rows

for name, fn in [("OpenAI", fetch_openai),
                 ("Anthropic", fetch_anthropic),
                 ("DeepMind", fetch_deepmind),
                 ("MetaAI", fetch_meta_ai),
                 ("xAI", fetch_xai),
                 ("NVIDIA", fetch_nvidia_news)]:
    r = fn()
    all_rows.extend(r)
    print(f"  {name}: {len(r)} posts")
    time.sleep(0.5)

# Filter to date range, dedupe by url
seen = {}
for r in all_rows:
    if "2019-01-01" <= r["date"] <= "2026-05-31":
        seen[r["url"]] = r

# Save raw
raw_path = os.path.join(OUT_DIR, "ai_lab_posts.csv")
with open(raw_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "lab", "title", "url"])
    w.writeheader()
    for r in sorted(seen.values(), key=lambda x: (x["date"], x["lab"])):
        w.writerow(r)

# Daily counts by lab
from collections import defaultdict
daily = defaultdict(lambda: defaultdict(int))
for r in seen.values():
    daily[r["date"]][r["lab"]] += 1

labs = sorted({r["lab"] for r in seen.values()})
daily_path = os.path.join(OUT_DIR, "ai_lab_posts_daily.csv")
all_dates = sorted(daily.keys())
with open(daily_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date"] + labs + ["total"])
    for d in all_dates:
        row = [d]
        total = 0
        for lab in labs:
            c = daily[d][lab]
            row.append(c)
            total += c
        row.append(total)
        w.writerow(row)

print(f"\nWrote {len(seen)} posts to {raw_path}")
print(f"Wrote {len(all_dates)} daily rows to {daily_path}")
