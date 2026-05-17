import gzip
import json
import os
import time
import urllib.request
import zlib

CIK = "0001045810"
CIK_INT = CIK.lstrip("0")
SINCE = "2019-01-01"
WANT = {"10-K", "10-Q", "DEF 14A"}
OUT_DIR = r"C:\Users\Micro\Github\HypothesisTester\nvidia_filings"

# SEC requires a descriptive User-Agent identifying who you are.
HEADERS = {
    "User-Agent": "HypothesisTester thepeteryuanlu@gmail.com",
    "Accept-Encoding": "gzip, deflate",
    "Host": "www.sec.gov",
}

def fetch(url, host=None):
    req = urllib.request.Request(url)
    for k, v in HEADERS.items():
        if k == "Host":
            continue
        req.add_header(k, v)
    if host:
        req.add_header("Host", host)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
        enc = resp.headers.get("Content-Encoding", "")
        if enc == "gzip":
            return gzip.decompress(raw)
        if enc == "deflate":
            return zlib.decompress(raw)
        return raw

# 1) Get submission index
sub_url = f"https://data.sec.gov/submissions/CIK{CIK}.json"
print(f"Fetching submission index...")
data = json.loads(fetch(sub_url, host="data.sec.gov").decode())
recent = data["filings"]["recent"]

# 2) Iterate rows and pick matching filings
forms = recent["form"]
dates = recent["filingDate"]
accessions = recent["accessionNumber"]
primary_docs = recent["primaryDocument"]
report_dates = recent["reportDate"]

picked = []
for i, form in enumerate(forms):
    if form not in WANT:
        continue
    if dates[i] < SINCE:
        continue
    picked.append({
        "form": form,
        "filed": dates[i],
        "report_date": report_dates[i],
        "accession": accessions[i],
        "primary": primary_docs[i],
    })

print(f"Found {len(picked)} filings since {SINCE}:")
for p in picked:
    print(f"  {p['form']:<8} filed={p['filed']}  period={p['report_date']}  {p['primary']}")

# 3) Download each primary document
os.makedirs(OUT_DIR, exist_ok=True)
errors = []
for p in picked:
    acc_nodash = p["accession"].replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{CIK_INT}/{acc_nodash}/{p['primary']}"
    ext = os.path.splitext(p["primary"])[1] or ".htm"
    safe_form = p["form"].replace(" ", "_")
    fname = f"{safe_form}_{p['filed']}_{p['accession']}{ext}"
    out_path = os.path.join(OUT_DIR, fname)
    if os.path.exists(out_path):
        print(f"  skip (exists): {fname}")
        continue
    try:
        print(f"  downloading {fname}...")
        body = fetch(url, host="www.sec.gov")
        with open(out_path, "wb") as f:
            f.write(body)
        time.sleep(0.15)  # be polite — SEC rate limit ~10/sec
    except Exception as e:
        print(f"    ERROR: {e}")
        errors.append((fname, str(e)))

print()
print(f"Done. Downloaded into {OUT_DIR}")
if errors:
    print(f"{len(errors)} errors:")
    for f, e in errors:
        print(f"  {f}: {e}")
