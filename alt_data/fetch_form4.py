"""NVDA Form 4 insider transactions from EDGAR."""
import csv
import json
import os
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "nvda_form4")
SINCE = "2019-01-01"
CIK = "0001045810"
CIK_INT = CIK.lstrip("0")

os.makedirs(OUT_DIR, exist_ok=True)

# Step 1: collect Form 4 accession numbers
def collect_form4_indices():
    sub_url = f"https://data.sec.gov/submissions/CIK{CIK}.json"
    data = json.loads(fetch(sub_url, host="data.sec.gov").decode())
    indices = []

    def absorb(block):
        for i, form in enumerate(block["form"]):
            if form != "4":
                continue
            if block["filingDate"][i] < SINCE:
                continue
            indices.append({
                "filed": block["filingDate"][i],
                "accession": block["accessionNumber"][i],
                "primary": block["primaryDocument"][i],
            })

    absorb(data["filings"]["recent"])
    for ofile in data["filings"].get("files", []):
        older = json.loads(fetch(f"https://data.sec.gov/submissions/{ofile['name']}", host="data.sec.gov").decode())
        absorb(older)
        time.sleep(0.15)
    return indices

print("Collecting Form 4 indices...")
indices = collect_form4_indices()
print(f"Found {len(indices)} Form 4 filings since {SINCE}")

# Step 2: pull each Form 4 XML and parse
# Form 4 XML is typically named like "form4.xml" or "*-index.json" lists files;
# we'll just try to find an .xml in the filing folder

rows = []
errors = []

def parse_form4_xml(xml_bytes):
    """Parse Form 4 XML, return list of transaction dicts."""
    root = ET.fromstring(xml_bytes)
    # XPath helpers — Form 4 XML uses no namespaces
    def text(elem, path):
        n = elem.find(path)
        return (n.text or "").strip() if n is not None and n.text else ""

    def value(elem, path):
        n = elem.find(path)
        if n is None:
            return ""
        v = n.find("value")
        return (v.text or "").strip() if v is not None and v.text else ""

    insider_name = text(root, ".//reportingOwner/reportingOwnerId/rptOwnerName")
    is_director = text(root, ".//reportingOwner/reportingOwnerRelationship/isDirector")
    is_officer  = text(root, ".//reportingOwner/reportingOwnerRelationship/isOfficer")
    officer_title = text(root, ".//reportingOwner/reportingOwnerRelationship/officerTitle")
    is_ten_percent = text(root, ".//reportingOwner/reportingOwnerRelationship/isTenPercentOwner")

    role_bits = []
    if is_director == "1" or is_director.lower() == "true":
        role_bits.append("director")
    if is_officer == "1" or is_officer.lower() == "true":
        role_bits.append(f"officer:{officer_title}" if officer_title else "officer")
    if is_ten_percent == "1" or is_ten_percent.lower() == "true":
        role_bits.append("10pct")
    role = ";".join(role_bits)

    out = []
    # Non-derivative transactions (direct stock buys/sells)
    for tx in root.findall(".//nonDerivativeTable/nonDerivativeTransaction"):
        out.append({
            "transaction_date": value(tx, "transactionDate"),
            "insider": insider_name,
            "role": role,
            "kind": "non_derivative",
            "code": value(tx, "transactionCoding/transactionCode"),
            "shares": value(tx, "transactionAmounts/transactionShares"),
            "price_per_share": value(tx, "transactionAmounts/transactionPricePerShare"),
            "acquired_disposed": value(tx, "transactionAmounts/transactionAcquiredDisposedCode"),
            "shares_owned_after": value(tx, "postTransactionAmounts/sharesOwnedFollowingTransaction"),
        })
    # Derivative transactions (options exercises, RSU vests)
    for tx in root.findall(".//derivativeTable/derivativeTransaction"):
        out.append({
            "transaction_date": value(tx, "transactionDate"),
            "insider": insider_name,
            "role": role,
            "kind": "derivative",
            "code": value(tx, "transactionCoding/transactionCode"),
            "shares": value(tx, "transactionAmounts/transactionShares"),
            "price_per_share": value(tx, "transactionAmounts/transactionPricePerShare"),
            "acquired_disposed": value(tx, "transactionAmounts/transactionAcquiredDisposedCode"),
            "shares_owned_after": "",
        })
    return out

print(f"Downloading and parsing {len(indices)} filings...")
for i, idx in enumerate(indices):
    if i % 50 == 0 and i > 0:
        print(f"  progress: {i}/{len(indices)}")
    acc_nodash = idx["accession"].replace("-", "")
    # Look at the filing index to find the XML
    index_url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={CIK_INT}&type=4&dateb=&owner=include&count=40"
    # Form 4 usually has a doc like "wf-form4_XXX.xml" or "edgardoc.xml"
    # Easier: hit the filing folder's index.json
    folder_idx_url = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{acc_nodash}/"
    try:
        # Primary doc is often the XSLT-rendered HTML view: "xslF345X06/wk-form4_*.xml".
        # The raw XML sits at the same filename without the xsl*/ prefix.
        prim = idx["primary"]
        if "/" in prim:
            prim = prim.split("/", 1)[1]
        if prim.endswith(".xml"):
            url = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{acc_nodash}/{prim}"
            xml_body = fetch(url, host="www.sec.gov")
        else:
            # fetch the filing index page and find the xml file
            idx_json_url = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{acc_nodash}/index.json"
            idx_data = json.loads(fetch(idx_json_url, host="www.sec.gov").decode())
            xml_name = None
            for item in idx_data["directory"]["item"]:
                n = item["name"]
                if n.endswith(".xml") and "form4" in n.lower():
                    xml_name = n
                    break
            if not xml_name:
                # fallback: any xml that isn't FilingSummary
                for item in idx_data["directory"]["item"]:
                    n = item["name"]
                    if n.endswith(".xml") and "summary" not in n.lower() and "schema" not in n.lower():
                        xml_name = n
                        break
            if not xml_name:
                errors.append((idx["accession"], "no xml found"))
                continue
            url = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{acc_nodash}/{xml_name}"
            xml_body = fetch(url, host="www.sec.gov")
        txs = parse_form4_xml(xml_body)
        for tx in txs:
            tx["filed_date"] = idx["filed"]
            tx["accession"] = idx["accession"]
            rows.append(tx)
        time.sleep(0.12)
    except Exception as e:
        errors.append((idx["accession"], str(e)))

# Sort by transaction date ascending
rows.sort(key=lambda r: (r["transaction_date"] or "", r["insider"]))

fields = ["transaction_date", "filed_date", "insider", "role", "kind", "code",
          "shares", "price_per_share", "acquired_disposed", "shares_owned_after",
          "accession"]
out_path = os.path.join(OUT_DIR, "nvda_form4_transactions.csv")
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in fields})

print(f"Wrote {len(rows)} transactions to {out_path}")
if errors:
    print(f"{len(errors)} errors:")
    for a, e in errors[:10]:
        print(f"  {a}: {e}")
