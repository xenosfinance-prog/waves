#!/usr/bin/env python3
"""
gen_macro_matrix.py — tabella "Macro Matrix" della home (2026-12-23)

Prima i valori erano scritti a mano in index.html e restavano fermi per mesi.
Ora: data/macro_matrix.json, rigenerato ogni giorno da fonti ufficiali gratuite:
  Rate%  tassi delle banche centrali   BIS WS_CBPOL (giornaliero)
  CPI%   inflazione annua mensile      BIS WS_LONG_CPI (771 = var. % annua);
         se manca → media dell'anno IMF (asterisco in tabella)
  GDP%, Unemp, Debt                    IMF World Economic Outlook, anno in corso
Un dato che manca o è troppo vecchio diventa null ("—" in tabella): mai un numero inventato.
Se una fonte non risponde si tiene il valore già salvato, finché la sua data è valida.
"""
import csv
import io
import json
import os
import sys
import time
import zipfile
from datetime import date, datetime, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "macro_matrix.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; XenosFinance/1.0; +https://xenosfinance.com)"}

# nome → (bandiera, codice BIS, codice BIS per il tasso, codice IMF)
C = {
    "United States": ("🇺🇸", "US", "US", "USA"), "China": ("🇨🇳", "CN", "CN", "CHN"),
    "Euro Area": ("🇪🇺", "XM", "XM", "EURO"), "United Kingdom": ("🇬🇧", "GB", "GB", "GBR"),
    "Japan": ("🇯🇵", "JP", "JP", "JPN"), "Canada": ("🇨🇦", "CA", "CA", "CAN"),
    "Australia": ("🇦🇺", "AU", "AU", "AUS"), "Switzerland": ("🇨🇭", "CH", "CH", "CHE"),
    "Germany": ("🇩🇪", "DE", "XM", "DEU"), "France": ("🇫🇷", "FR", "XM", "FRA"),
    "Italy": ("🇮🇹", "IT", "XM", "ITA"), "Spain": ("🇪🇸", "ES", "XM", "ESP"),
    "Netherlands": ("🇳🇱", "NL", "XM", "NLD"), "Poland": ("🇵🇱", "PL", "PL", "POL"),
    "Sweden": ("🇸🇪", "SE", "SE", "SWE"), "Norway": ("🇳🇴", "NO", "NO", "NOR"),
    "India": ("🇮🇳", "IN", "IN", "IND"), "South Korea": ("🇰🇷", "KR", "KR", "KOR"),
    "Singapore": ("🇸🇬", "SG", None, "SGP"), "Taiwan": ("🇹🇼", None, None, "TWN"),
    "Hong Kong": ("🇭🇰", "HK", "HK", "HKG"), "Brazil": ("🇧🇷", "BR", "BR", "BRA"),
    "Mexico": ("🇲🇽", "MX", "MX", "MEX"), "South Africa": ("🇿🇦", "ZA", "ZA", "ZAF"),
    "Turkey": ("🇹🇷", "TR", "TR", "TUR"), "Russia": ("🇷🇺", "RU", "RU", "RUS"),
    "Saudi Arabia": ("🇸🇦", "SA", "SA", "SAU"), "UAE": ("🇦🇪", "AE", None, "ARE"),
    "Indonesia": ("🇮🇩", "ID", "ID", "IDN"),
}
TABS = {
    "major": ["United States", "China", "Euro Area", "United Kingdom", "Japan", "Canada", "Australia", "Switzerland"],
    "europe": ["Germany", "France", "Italy", "Spain", "Netherlands", "Poland", "Sweden", "Norway"],
    "asia": ["Japan", "China", "India", "South Korea", "Singapore", "Taiwan", "Hong Kong", "Australia"],
    "em": ["Brazil", "Mexico", "South Africa", "Turkey", "Russia", "Saudi Arabia", "UAE", "Indonesia"],
}
MAX_AGE = {"rate": 45, "cpi": 200}      # giorni: oltre, il dato non si mostra


def _get(url, tries=3, **kw):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={**UA, **kw}, timeout=60)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(4 * (i + 1))
    raise err


def _parse(fh, areas, want):
    """CSV BIS (API o file completo: intestazioni "REF_AREA" oppure "REF_AREA:Reference area")."""
    out, code = {}, lambda x: (x or "").split(":")[0].strip()
    rd = csv.reader(fh)
    col = {code(h).lstrip("\ufeff"): i for i, h in enumerate(next(rd))}
    for row in rd:
        try:
            a, p, v = code(row[col["REF_AREA"]]), row[col["TIME_PERIOD"]].strip(), float(row[col["OBS_VALUE"]])
            if a not in areas or v != v or any(k in col and code(row[col[k]]) != w for k, w in want.items()):
                continue
        except (ValueError, IndexError):
            continue
        if a not in out or p > out[a][1]:
            out[a] = (v, p)
    if not out:
        raise RuntimeError("no rows")
    return out


def bis(flow, freq, areas, tail=""):
    """{area: (valore, periodo)}: API v2, poi API v1, poi file completo pubblicato da BIS."""
    want = {"FREQ": freq, **({"UNIT_MEASURE": tail.strip(".")} if tail else {})}
    key = f"{freq}.{'+'.join(areas)}{tail}"
    for url in (f"https://stats.bis.org/api/v2/data/dataflow/BIS/{flow}/1.0/{key}?lastNObservations=6&format=csv",
                f"https://stats.bis.org/api/v1/data/{flow}/{key}/all?lastNObservations=6&detail=dataonly&format=csv"):
        try:
            return _parse(io.StringIO(_get(url, tries=1).text), areas, want)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {flow} API: {e}")
    z = zipfile.ZipFile(io.BytesIO(_get(f"https://data.bis.org/static/bulk/{flow}_csv_flat.zip").content))
    with z.open(z.namelist()[0]) as fh:
        return _parse(io.TextIOWrapper(fh, encoding="utf-8"), areas, want)


def official_rates(rates, today):
    """BIS arriva con qualche giorno di ritardo sulle decisioni: per BCE e Fed si legge il tasso
    in vigore oggi direttamente dalla fonte (deposit facility · limite alto del target Fed)."""
    out = {k: tuple(v) for k, v in rates.items()}
    if "US" in out:                                       # BIS dà il punto medio (4.125) → limite alto (4.25)
        out["US"] = (out["US"][0] + 0.125, out["US"][1])
    src = {"XM": ("https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?lastNObservations=1&format=csvdata",
                  "TIME_PERIOD", "OBS_VALUE"),
           "US": ("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFEDTARU", "observation_date", "DFEDTARU")}
    for area, (url, cp, cv) in src.items():
        try:
            rows = [(x[cp], float(x[cv])) for x in csv.DictReader(io.StringIO(_get(url, tries=2).text))
                    if x.get(cv) not in (None, "", ".")]
            rows = [x for x in rows if x[0] <= today.isoformat()]
            if rows and max(rows)[0] >= out.get(area, (0, ""))[1]:
                out[area] = (max(rows)[1], max(rows)[0])
        except Exception as e:  # noqa: BLE001
            print(f"  ! official rate {area}: {e}")
    return out


def imf(ind, year):
    d = _get(f"https://www.imf.org/external/datamapper/api/v1/{ind}?periods={year}").json()
    vals = (d.get("values") or {}).get(ind) or {}
    if not vals:
        raise RuntimeError(f"IMF {ind}: empty")
    return {k: v.get(str(year)) for k, v in vals.items()}


def _age(period, today):
    y, m, *d = (int(x) for x in period.split("-"))
    return (today - date(y, m, d[0] if d else 28)).days


def build(rates, cpi, weo, today):
    rows = {}
    for name, (flag, a_cpi, a_rate, iso) in C.items():
        r = rates.get(a_rate) if a_rate else None
        c = cpi.get(a_cpi) if a_cpi else None
        r = r if r and _age(r[1], today) <= MAX_AGE["rate"] else None
        c = c if c and _age(c[1], today) <= MAX_AGE["cpi"] else None
        row = {"f": flag, "n": name, "r": round(r[0], 2) if r else None, "r_p": r[1] if r else None,
               "cpi": round(c[0], 1) if c else None, "cpi_p": c[1] if c else None}
        if row["cpi"] is None and weo["PCPIPCH"].get(iso) is not None:
            row.update(cpi=round(weo["PCPIPCH"][iso], 1), cpi_p=f"{today.year} avg", cpi_avg=True)
        for k, ind, nd in (("gdp", "NGDP_RPCH", 1), ("u", "LUR", 1), ("debt", "GGXWDG_NGDP", 0)):
            v = weo[ind].get(iso)
            row[k] = None if v is None else (round(v, nd) if nd else int(round(v)))
        rows[name] = row
    return rows


def main():
    today = datetime.now(timezone.utc).date()
    try:
        old = json.load(open(OUT, encoding="utf-8")).get("raw") or {}
    except Exception:  # noqa: BLE001
        old = {}
    raw = {}

    def grab(k, fn):
        try:
            raw[k] = fn()
        except Exception as e:  # noqa: BLE001
            print(f"  ! {k}: {e}")
            raw[k] = old.get(k) or {}

    grab("rates", lambda: bis("WS_CBPOL", "D", sorted({v[2] for v in C.values() if v[2]})))
    grab("cpi", lambda: bis("WS_LONG_CPI", "M", sorted({v[1] for v in C.values() if v[1]}), ".771"))
    isos = {v[3] for v in C.values()}
    for ind in ("PCPIPCH", "NGDP_RPCH", "LUR", "GGXWDG_NGDP"):
        grab(f"{ind}:{today.year}", lambda ind=ind: {k: v for k, v in imf(ind, today.year).items() if k in isos})
    weo = {i: raw[f"{i}:{today.year}"] for i in ("PCPIPCH", "NGDP_RPCH", "LUR", "GGXWDG_NGDP")}
    rows = build(official_rates(raw["rates"], today), raw["cpi"], weo, today)
    for r in rows.values():
        print(r["n"], r["r"], r["r_p"], "|", r["cpi"], r["cpi_p"], "|", r["gdp"], r["u"], r["debt"])
    us = rows["United States"]
    if any(us[k] is None for k in ("r", "cpi", "gdp", "u", "debt")):
        sys.exit("Macro Matrix: US row incomplete, file not updated")
    json.dump({"year": today.year, "built": today.isoformat(),
               "tabs": {t: [rows[n] for n in ns] for t, ns in TABS.items()}, "raw": raw},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
