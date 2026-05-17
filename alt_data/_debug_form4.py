import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

url = "https://www.sec.gov/Archives/edgar/data/1045810/000119903926000003/wk-form4_1774386816.xml"
body = fetch(url, host="www.sec.gov")
print(f"Length: {len(body)}")
print(f"First 200 bytes: {body[:200]!r}")
print(f"---")
import xml.etree.ElementTree as ET
try:
    root = ET.fromstring(body)
    print(f"Parsed OK. Root tag: {root.tag}")
except ET.ParseError as e:
    print(f"Parse error: {e}")
    # show the offending area
    lines = body.decode(errors="replace").splitlines()
    print(f"Total lines: {len(lines)}")
    print(f"Line 29: {lines[28]!r}" if len(lines) > 28 else "no line 29")
    print(f"Line 30: {lines[29]!r}" if len(lines) > 29 else "no line 30")
