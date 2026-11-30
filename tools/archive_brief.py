#!/usr/bin/env python3
"""
archive_brief.py — archivio giornaliero del Market Brief (2026-11-30, SEO / ricerca AI)

market-brief.html viene riscritto più volte al giorno dalla pipeline allo stesso indirizzo.
Le ricerche "overnight stock market moves us europe asia <data>" (Google/Bing, spesso fatte
da assistenti AI) vogliono il brief di un giorno preciso: qui si salva l'ultima versione di
ogni giorno in market-brief-archive/<YYYY-MM-DD>.html, servita come /market-brief/<data>.
La data è quella scritta nel brief ("Sunday, 29 November 2026 — 16:03 UTC").
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "market-brief.html")
DIR = os.path.join(ROOT, "market-brief-archive")
IDX = os.path.join(DIR, "index.json")
DATE_RE = re.compile(r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,\s+(\d{1,2})\s+([A-Z][a-z]+)\s+(20\d\d)")


def main():
    html = open(SRC, encoding="utf-8").read()
    m = DATE_RE.search(html)
    if m:
        d = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %B %Y").date()
    else:
        d = datetime.now(timezone.utc).date()
    if len(html) < 5000:
        print("brief troppo corto, non archiviato"); return 0
    os.makedirs(DIR, exist_ok=True)
    key = d.isoformat()
    path = os.path.join(DIR, f"{key}.html")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != html:
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
    try:
        idx = json.load(open(IDX, encoding="utf-8"))
    except Exception:
        idx = {"dates": []}
    dates = sorted(set(idx.get("dates", [])) | {key}, reverse=True)
    with open(IDX, "w", encoding="utf-8") as f:
        json.dump({"dates": dates}, f, indent=1)
    print(f"archiviato {key} ({len(dates)} giorni)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
