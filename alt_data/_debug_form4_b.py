import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

data = json.loads(fetch("https://data.sec.gov/submissions/CIK0001045810.json", host="data.sec.gov").decode())
recent = data["filings"]["recent"]
forms = recent["form"]
prims = recent["primaryDocument"]
accs = recent["accessionNumber"]
dates = recent["filingDate"]

count = 0
for i, form in enumerate(forms):
    if form != "4":
        continue
    if dates[i] < "2025-01-01":
        break
    print(f"acc={accs[i]}  prim={prims[i]}")
    count += 1
    if count >= 5:
        break
