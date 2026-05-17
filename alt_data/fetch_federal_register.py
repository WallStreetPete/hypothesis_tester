"""Federal Register API for BIS, Commerce, USTR semiconductor-related actions.

Free, no key needed. Endpoint:
  https://www.federalregister.gov/api/v1/documents.json?...
"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "federal_register")
START = "2019-01-01"
END   = "2026-05-15"

os.makedirs(OUT_DIR, exist_ok=True)

# Query strategy: combine relevant agencies + topic terms. Pull one query per agency
# to keep result sets focused.

QUERIES = [
    {
        "label": "BIS_industry_security",
        "params": {
            "conditions[agencies][]": "industry-and-security-bureau",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "BIS_export_controls",
        "params": {
            "conditions[agencies][]": "industry-and-security-bureau",
            "conditions[term]": "export controls",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "USTR_tech",
        "params": {
            "conditions[agencies][]": "trade-representative-office-of-united-states",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "Commerce_semiconductor",
        "params": {
            "conditions[agencies][]": "commerce-department",
            "conditions[term]": "semiconductor",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "Treasury_OFAC_China",
        "params": {
            "conditions[agencies][]": "foreign-assets-control-office",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "CHIPS_Act",
        "params": {
            "conditions[term]": "CHIPS Act",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
    {
        "label": "AI_executive_orders",
        "params": {
            "conditions[term]": "artificial intelligence executive order",
            "conditions[publication_date][gte]": START,
            "conditions[publication_date][lte]": END,
        },
    },
]

def build_url(params, page=1, per_page=100):
    from urllib.parse import urlencode
    qs_pairs = list(params.items()) + [
        ("per_page", per_page),
        ("page", page),
        ("order", "newest"),
        ("fields[]", "document_number"),
        ("fields[]", "title"),
        ("fields[]", "publication_date"),
        ("fields[]", "type"),
        ("fields[]", "agency_names"),
        ("fields[]", "html_url"),
        ("fields[]", "abstract"),
    ]
    return "https://www.federalregister.gov/api/v1/documents.json?" + urlencode(qs_pairs, doseq=True)

all_rows_dedup = {}
for q in QUERIES:
    label = q["label"]
    page = 1
    total_pulled = 0
    while True:
        url = build_url(q["params"], page=page, per_page=100)
        try:
            body = fetch(url, ua="HypothesisTester alt-data").decode()
            data = json.loads(body)
        except Exception as e:
            print(f"  {label} page {page}: error {e}")
            break
        results = data.get("results", [])
        if not results:
            break
        for r in results:
            doc_id = r["document_number"]
            if doc_id in all_rows_dedup:
                # already have it from another query; just add this label to source
                all_rows_dedup[doc_id]["matched_queries"] += f";{label}"
            else:
                all_rows_dedup[doc_id] = {
                    "publication_date": r.get("publication_date") or "",
                    "document_number": doc_id,
                    "title": (r.get("title") or "").replace("\n", " "),
                    "type": r.get("type") or "",
                    "agencies": ";".join(r.get("agency_names") or []),
                    "abstract": (r.get("abstract") or "").replace("\n", " ")[:500],
                    "url": r.get("html_url") or "",
                    "matched_queries": label,
                }
        total_pulled += len(results)
        if data.get("next_page_url"):
            page += 1
            time.sleep(0.3)
        else:
            break
        if page > 30:
            print(f"  {label}: hit page cap")
            break
    print(f"  {label}: pulled {total_pulled} docs")

out_path = os.path.join(OUT_DIR, "federal_register_events.csv")
rows = sorted(all_rows_dedup.values(), key=lambda r: r["publication_date"])
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["publication_date", "document_number", "title",
                                       "type", "agencies", "abstract", "url",
                                       "matched_queries"])
    w.writeheader()
    for r in rows:
        w.writerow(r)

print(f"\nWrote {len(rows)} unique Federal Register documents to {out_path}")
