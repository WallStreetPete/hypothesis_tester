"""EDGAR filings index for NVDA's top customers/related companies."""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "edgar_customer_filings")
SINCE = "2019-01-01"
WANT_FORMS = {"10-K", "10-Q", "8-K", "DEF 14A"}

COMPANIES = {
    "MSFT":  "0000789019",
    "GOOGL": "0001652044",
    "AMZN":  "0001018724",
    "META":  "0001326801",
    "ORCL":  "0001341439",
    "TSLA":  "0001318605",
    "SMCI":  "0000895419",
    "DELL":  "0001571996",
    "HPE":   "0001645590",
    "VRT":   "0001674101",
    "ETN":   "0001551182",
}

os.makedirs(OUT_DIR, exist_ok=True)

summary = []
for ticker, cik in COMPANIES.items():
    cik_padded = cik.zfill(10)
    cik_int = cik.lstrip("0")
    sub_url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"
    try:
        data = json.loads(fetch(sub_url, host="data.sec.gov").decode())
    except Exception as e:
        print(f"{ticker}: FAIL fetching submissions: {e}")
        continue

    recent = data["filings"]["recent"]
    forms = recent["form"]
    dates = recent["filingDate"]
    accessions = recent["accessionNumber"]
    primary_docs = recent["primaryDocument"]
    report_dates = recent["reportDate"]

    rows = []
    for i, form in enumerate(forms):
        if form not in WANT_FORMS:
            continue
        if dates[i] < SINCE:
            continue
        acc = accessions[i]
        acc_nodash = acc.replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{primary_docs[i]}"
        rows.append({
            "date": dates[i],
            "form": form,
            "period_of_report": report_dates[i],
            "accession": acc,
            "primary_doc": primary_docs[i],
            "url": url,
        })

    # Also check older "files" array if present (paginated history)
    older_files = data["filings"].get("files", [])
    for ofile in older_files:
        try:
            older = json.loads(fetch(f"https://data.sec.gov/submissions/{ofile['name']}", host="data.sec.gov").decode())
            for i, form in enumerate(older["form"]):
                if form not in WANT_FORMS:
                    continue
                if older["filingDate"][i] < SINCE:
                    continue
                acc = older["accessionNumber"][i]
                acc_nodash = acc.replace("-", "")
                url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{older['primaryDocument'][i]}"
                rows.append({
                    "date": older["filingDate"][i],
                    "form": form,
                    "period_of_report": older["reportDate"][i],
                    "accession": acc,
                    "primary_doc": older["primaryDocument"][i],
                    "url": url,
                })
            time.sleep(0.15)
        except Exception as e:
            print(f"{ticker}: warn fetching older file {ofile.get('name')}: {e}")

    rows.sort(key=lambda r: r["date"], reverse=True)
    out_path = os.path.join(OUT_DIR, f"{ticker}_filings_index.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "form", "period_of_report", "accession", "primary_doc", "url"])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    by_form = {}
    for r in rows:
        by_form[r["form"]] = by_form.get(r["form"], 0) + 1
    summary.append((ticker, len(rows), by_form))
    print(f"{ticker}: {len(rows)} filings  {by_form}")
    time.sleep(0.15)

print()
print(f"Done. {len(summary)} companies indexed into {OUT_DIR}")
