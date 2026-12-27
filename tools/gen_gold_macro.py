#!/usr/bin/env python3
"""
gen_gold_macro.py — XenosFinance Gold Macro Dashboard (2026-12-01)

Pagina /gold-macro: quadro macro dell'oro da dati reali e gratuiti, con il conteggio
Elliott del motore sopra. Nessun numero inventato, nessuna AI: il "Desk read" è scritto
da regole fisse sui valori calcolati qui.

Fonti (tutte gratuite):
  Tesoro USA            curve giornaliere nominale (2Y, 10Y) e reale (10Y TIPS); breakeven = differenza
  New York Fed          Fed funds effettivo (EFFR)   — FRED solo come riserva
  Yahoo                 oro GC=F, dollaro DX-Y.NYB, futures Fed Funds CBOT (ZQ) per le probabilità FOMC
  SPDR                  tonnellate d'oro detenute da GLD (flussi ETF)
  CFTC                  cot/latest.json (già generato da tools/gen_cot.py)
  Motore EW (Railway)   /ews-chart GOLD (Daily, 4H) e /analysis-data GC=F (livelli)

Macro score da −5 a +5 = somma di 5 fattori, ognuno −1 / 0 / +1, tutti visibili in pagina:
  dollaro, rendimenti reali, repricing Fed, posizionamento COT, flussi ETF.
Un fattore senza dati non entra nel conto (e la pagina lo dice). Il conteggio Elliott NON
entra nello score: è mostrato accanto, con l'allineamento macro/tecnico.

Output:
  gold-macro/index.html   → https://xenosfinance.com/gold-macro/
  gold-macro/latest.json  → per il bot Telegram (eventuale post)
  sitemap.xml             → voce /gold-macro/
Eseguito da .github/workflows/gold-macro.yml (giorni feriali, due volte al giorno).
"""

import calendar
import csv
import io
import json
import math
import os
import re
import sys
import urllib.parse as _up
import urllib.request as _ur
from datetime import date, datetime, timedelta, timezone

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import gen_analysis_pages as G  # noqa: E402  page shell, CSS, sitemap (same look as /analysis)
import page_i18n as PI  # noqa: E402

SITE = "https://xenosfinance.com"
OUT_DIR = os.path.join(ROOT, "gold-macro")
EW_URL = os.environ.get("EW_SERVER_URL", "https://waves-production-ddbf.up.railway.app")
UA = {"User-Agent": "Mozilla/5.0 (XenosFinance gold macro; xenosfinance.com)"}
L = PI.L

# Date delle decisioni FOMC (secondo giorno della riunione), fonte federalreserve.gov:
# calendario 2026 e calendario 2027 rivisto il 12/11/2026 (la riunione del 26–27 ottobre 2027
# è solo di strategia, senza decisione → esclusa). Aggiornare quando la Fed pubblica il 2028.
FOMC_DECISIONS = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09",
                  "2027-07-28", "2027-09-15", "2027-11-17", "2028-01-26"]
MONTH_CODE = "FGHJKMNQUVXZ"
WIN = 20            # finestra delle variazioni (giorni di borsa ≈ 1 mese)
CORR_WIN = 60       # finestra della correlazione oro / rendimenti reali


# ───────────────────────────── dati ─────────────────────────────

def fred(series_id, days=420):
    """Serie FRED giornaliera → [(YYYY-MM-DD, valore)], valori mancanti esclusi."""
    start = (date.today() - timedelta(days=days)).isoformat()
    key = os.environ.get("FRED_API_KEY")
    for attempt in (1, 2):
        try:
            if key:
                r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                                 params={"series_id": series_id, "api_key": key, "file_type": "json",
                                         "observation_start": start}, timeout=40, headers=UA)
                r.raise_for_status()
                out = [(o["date"], float(o["value"])) for o in r.json().get("observations", [])
                       if o.get("value") not in (".", "", None)]
            else:
                r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                                 params={"id": series_id, "cosd": start}, timeout=40, headers=UA)
                r.raise_for_status()
                out = []
                for row in list(csv.reader(io.StringIO(r.text)))[1:]:
                    if len(row) >= 2 and row[1] not in (".", ""):
                        try:
                            out.append((row[0][:10], float(row[1])))
                        except ValueError:
                            pass
            if out:
                return out
            raise ValueError("empty series")
        except Exception as e:  # noqa: BLE001
            print(f"  ! FRED {series_id} (try {attempt}): {e}")
    return []


TSY_URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           "{y}/all?type={t}&field_tdr_date_value={y}&page&_format=csv")


def treasury(curve, cols):
    """Curva ufficiale del Tesoro USA (anno corrente + precedente) → {colonna: [(data, valore)]}.
    curve = daily_treasury_yield_curve (nominale) o daily_treasury_real_yield_curve (TIPS)."""
    out = {c: {} for c in cols}
    y0 = date.today().year
    for y in (y0 - 1, y0):
        try:
            r = requests.get(TSY_URL.format(y=y, t=curve), timeout=60, headers=UA)
            r.raise_for_status()
            rows = list(csv.reader(r.text.splitlines()))
            hdr = [h.strip().lower() for h in rows[0]]
            for row in rows[1:]:
                try:
                    d = datetime.strptime(row[0].strip(), "%m/%d/%Y").strftime("%Y-%m-%d")
                except ValueError:
                    continue
                for c in cols:
                    if c in hdr:
                        v = row[hdr.index(c)].strip()
                        if v:
                            out[c][d] = float(v)
        except Exception as e:  # noqa: BLE001
            print(f"  ! Treasury {curve} {y}: {e}")
    return {c: sorted(v.items()) for c, v in out.items()}


def nyfed_effr():
    """Fed funds effettivo ufficiale (New York Fed) → [(data, %)]."""
    try:
        r = requests.get("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/300.json", timeout=40, headers=UA)
        r.raise_for_status()
        return sorted((x["effectiveDate"], float(x["percentRate"])) for x in r.json().get("refRates", [])
                      if x.get("percentRate") is not None)
    except Exception as e:  # noqa: BLE001
        print(f"  ! NY Fed EFFR: {e}")
        return []


def rates():
    """Tassi USA: Tesoro USA + New York Fed (fonti primarie); FRED solo come riserva."""
    nom = treasury("daily_treasury_yield_curve", ["2 yr", "10 yr"])
    rl = treasury("daily_treasury_real_yield_curve", ["10 yr"])
    dgs2, dgs10, real = nom["2 yr"], nom["10 yr"], rl["10 yr"]
    effr = nyfed_effr()
    src = "Treasury"
    if not (dgs2 and dgs10 and real):
        src = "FRED"
        dgs2, dgs10, real = dgs2 or fred("DGS2"), dgs10 or fred("DGS10"), real or fred("DFII10")
    if not effr:
        effr = fred("DFF")
    d10 = dict(dgs10)
    be = [(d, round(d10[d] - v, 2)) for d, v in real if d in d10]   # breakeven = nominale − reale
    return dgs2, dgs10, real, be, effr, src


def yf_close(ticker, period="2y"):
    try:
        import yfinance as yf
        h = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
        if h is None or h.empty:
            return []
        return [(i.strftime("%Y-%m-%d"), float(v)) for i, v in zip(h.index, h["Close"]) if v == v]
    except Exception as e:  # noqa: BLE001
        print(f"  ! Yahoo {ticker}: {e}")
        return []


def _xlsx_series(content, col_word):
    """Prima colonna data + colonna la cui intestazione contiene col_word, in qualsiasi foglio."""
    import pandas as pd
    out = {}
    for _name, df in pd.read_excel(io.BytesIO(content), sheet_name=None, header=None).items():
        hdr_i = col = None
        for i in range(min(len(df), 40)):
            for j, c in enumerate(df.iloc[i].tolist()):
                if isinstance(c, str) and col_word in c.lower():
                    hdr_i, col = i, j
                    break
            if hdr_i is not None:
                break
        if hdr_i is None:
            continue
        for i in range(hdr_i + 1, len(df)):
            d0, v = df.iat[i, 0], df.iat[i, col]
            try:
                d = (d0.strftime("%Y-%m-%d") if hasattr(d0, "strftime")
                     else datetime.strptime(str(d0).strip(), "%d-%b-%Y").strftime("%Y-%m-%d"))
                v = float(str(v).replace(",", ""))
            except (TypeError, ValueError):
                continue
            if v > 0 and v == v:
                out[d] = v
        if out:
            break
    return sorted(out.items())


def gld_flows():
    """Flussi di GLD. 1) tonnellate d'oro nel trust (archivio storico SPDR, xlsx);
    2) riserva: azioni in circolazione (storico NAV di State Street, xlsx). → (serie, tipo)
    (2026-12-01: il vecchio CSV di SPDR ora restituisce un PDF della lista lingotti.)"""
    srcs = (("https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en",
             "tonnes", "tonnes"),
            ("https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/navhist-us-en-gld.xlsx",
             "shares outstanding", "shares"))
    for url, word, kind in srcs:
        try:
            r = requests.get(url, timeout=60, headers=UA)
            r.raise_for_status()
            if r.content[:2] != b"PK":
                raise ValueError(f"not an xlsx ({r.headers.get('content-type')})")
            res = _xlsx_series(r.content, word)
            if len(res) < WIN + 2:
                raise ValueError(f"only {len(res)} rows")
            return res[-400:], kind
        except Exception as e:  # noqa: BLE001
            print(f"  ! GLD {kind}: {e}")
    return [], None


def ews(tf, symbol="GOLD"):
    try:
        q = _up.urlencode({"symbol": symbol, "tf": tf})
        with _ur.urlopen(f"{EW_URL}/ews-chart?{q}", timeout=120) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d if d.get("ok") else None
    except Exception as e:  # noqa: BLE001
        print(f"  ! EW {symbol} {tf}: {e}")
        return None


def analysis_data():
    try:
        return G.E._ta_compute("GC=F", 2)
    except Exception as e:  # noqa: BLE001
        print(f"  ! analysis-data GC=F: {e}")
        return None


def cot_gold():
    try:
        d = json.load(open(os.path.join(ROOT, "cot", "latest.json"), encoding="utf-8"))
        for m in d.get("markets", []):
            if m.get("key") == "gold":
                m = dict(m)
                m["release_date"] = d.get("release_date")
                return m
    except Exception as e:  # noqa: BLE001
        print(f"  ! COT: {e}")
    return None


def _month_add(y, m, k):
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


def zq_strip(today, months=15):
    """Futures Fed Funds (CBOT ZQ) per mese: {(anno, mese): [(data, tasso implicito)]}."""
    out = {}
    for k in range(months):
        y, m = _month_add(today.year, today.month, k)
        sym = f"ZQ{MONTH_CODE[m - 1]}{y % 100:02d}.CBT"
        s = yf_close(sym, "6mo")
        s = [(d, round(100 - p, 4)) for d, p in s if 80 < p <= 100]
        if s:
            out[(y, m)] = s
    print(f"  ZQ contracts: {len(out)}/{months}")
    return out


# ───────────────────────────── calcoli ─────────────────────────────

def last(s):
    return s[-1] if s else (None, None)


def ago(s, n=WIN):
    return s[-1 - n] if len(s) > n else (None, None)


def sma(s, n):
    v = [x[1] for x in s[-n:]]
    return sum(v) / len(v) if len(v) == n else None


def pearson(a, b):
    n = len(a)
    if n < 10:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def corr_gold_real(gold, real):
    """Correlazione (60 sedute) tra rendimento % giornaliero dell'oro e variazione del 10Y TIPS."""
    g, r = dict(gold), dict(real)
    days = sorted(set(g) & set(r))
    xs, ys = [], []
    for a, b in zip(days, days[1:]):
        if g[a] > 0:
            xs.append((g[b] / g[a] - 1) * 100)
            ys.append(r[b] - r[a])
    xs, ys = xs[-CORR_WIN:], ys[-CORR_WIN:]
    return pearson(xs, ys), len(xs)


def effr_after_last_fomc(dff, strip, today, effr):
    """2026-12-10: l'EFFR ufficiale esce con un giorno di ritardo. Il giorno dopo una decisione FOMC
    l'ultimo dato è ancora quello PRIMA della mossa (3.89 dopo il rialzo del 9/12 a 4.00–4.25) e il
    percorso Fed partiva dal tasso vecchio: il rialzo già fatto veniva contato di nuovo ("74% di un
    rialzo da 50 pb il 27 gennaio"). Se l'ultimo EFFR non supera la data della decisione, il tasso
    nuovo si ricava dal future ZQ del mese della decisione (media mensile) e si arrotonda alla mossa
    da 25 pb più vicina."""
    if effr is None or not dff or not strip:
        return effr
    past = [datetime.strptime(x, "%Y-%m-%d").date() for x in FOMC_DECISIONS]
    past = [x for x in past if x < today]
    if not past:
        return effr
    d = max(past)
    if str(dff[-1][0])[:10] > d.isoformat():
        return effr                                   # l'EFFR riflette già la decisione
    s = strip.get((d.year, d.month))
    if not s:
        return effr
    n = calendar.monthrange(d.year, d.month)[1]
    frac = d.day / n
    if frac > 0.8:
        return effr
    r_new = (s[-1][1] - effr * frac) / (1 - frac)
    move = round((r_new - effr) / 0.25) * 0.25
    if move:
        print(f"  EFFR {effr:.2f} is from before the {d} FOMC decision: implied move {move * 100:+.0f} bp "
              f"→ starting rate {effr + move:.2f}")
    return round(effr + move, 2)


def fed_path(effr, strip, today):
    """Probabilità FOMC in stile FedWatch dalla curva ZQ (media mensile del tasso effettivo).
    Ritorna (righe, nota) — righe vuote se mancano i contratti."""
    def cur(y, m):
        s = strip.get((y, m))
        return s[-1][1] if s else None

    decs = [datetime.strptime(x, "%Y-%m-%d").date() for x in FOMC_DECISIONS]
    decs = [x for x in decs if x >= today][:5]
    dec_months = {(x.year, x.month) for x in decs}
    rows, r_pre = [], effr
    for d in decs:
        n = calendar.monthrange(d.year, d.month)[1]
        frac = d.day / n                     # giorni del mese al tasso precedente
        ny, nm = _month_add(d.year, d.month, 1)
        r_post = None
        if (ny, nm) not in dec_months and cur(ny, nm) is not None:
            r_post = cur(ny, nm)
        elif cur(d.year, d.month) is not None and frac <= 0.8:
            r_post = (cur(d.year, d.month) - r_pre * frac) / (1 - frac)
        if r_post is None:
            break
        ch = (r_post - r_pre) * 100           # punti base
        cum = (r_post - effr) * 100
        # distribuzione su due esiti adiacenti (multipli di 25 pb), come FedWatch:
        # es. +27.5 pb → 90% +25 e 10% +50; +16 pb → 64% +25 e 36% fermo
        k = math.floor(ch / 25)
        hi_p = (ch - 25 * k) / 25
        dist = [(25 * k, 1 - hi_p), (25 * (k + 1), hi_p)]
        dist = sorted([(m, round(p * 100)) for m, p in dist if p >= 0.005], key=lambda x: -x[1])
        lead = dist[0][0]
        move = "cut" if lead < 0 else "hike" if lead > 0 else "hold"
        rows.append({"date": d.isoformat(), "rate_after": round(r_post, 3), "chg_bp": round(ch, 1),
                     "move": move, "prob": dist[0][1], "lead_bp": lead, "dist": dist, "cum_bp": round(cum, 1)})
        r_pre = r_post
    return rows


def fed_repricing(strip, today, dgs2):
    """Variazione in 20 sedute del tasso implicito ~6 mesi avanti (ZQ); riserva: rendimento 2 anni."""
    y, m = _month_add(today.year, today.month, 6)
    s = strip.get((y, m))
    if s and len(s) > WIN:
        return {"src": "zq", "contract": f"{calendar.month_abbr[m]} {y}", "now": s[-1][1],
                "then": s[-1 - WIN][1], "chg": s[-1][1] - s[-1 - WIN][1], "date": s[-1][0]}
    if len(dgs2) > WIN:
        return {"src": "2y", "now": dgs2[-1][1], "then": dgs2[-1 - WIN][1],
                "chg": dgs2[-1][1] - dgs2[-1 - WIN][1], "date": dgs2[-1][0]}
    return None


def factors(dxy, real, rep, cot, gld, gld_kind="tonnes"):
    """[(chiave, punti −1/0/+1, valore EN, valore IT, nota EN, nota IT)] — None se mancano i dati."""
    out = {}
    # 1) Dollaro: sopra/sotto la media 50 giorni E variazione 20 giorni oltre ±0.5%
    if len(dxy) > 55:
        lv, pv = dxy[-1][1], dxy[-1 - WIN][1]
        ch = (lv / pv - 1) * 100
        m50 = sma(dxy, 50)
        if lv > m50 and ch >= 0.5:
            pts, en, it = -1, "dollar rising", "dollaro in rialzo"
        elif lv < m50 and ch <= -0.5:
            pts, en, it = 1, "dollar falling", "dollaro in calo"
        else:
            pts, en, it = 0, "dollar without trend", "dollaro senza trend"
        out["dollar"] = {"pts": pts, "last": lv, "chg": ch, "date": dxy[-1][0],
                         "en": f"{en} ({ch:+.2f}% in 20 sessions, {'above' if lv > m50 else 'below'} the 50-day average {m50:.2f})",
                         "it": f"{it} ({ch:+.2f}% in 20 sedute, {'sopra' if lv > m50 else 'sotto'} la media 50 giorni {m50:.2f})"}
    # 2) Rendimento reale 10 anni (TIPS): ±10 punti base in 20 sedute
    if len(real) > WIN:
        lv, ch = real[-1][1], real[-1][1] - real[-1 - WIN][1]
        pts = 1 if ch <= -0.10 else -1 if ch >= 0.10 else 0
        w_en = "falling" if pts > 0 else "rising" if pts < 0 else "stable"
        w_it = "in calo" if pts > 0 else "in salita" if pts < 0 else "stabile"
        out["real"] = {"pts": pts, "last": lv, "chg": ch, "date": real[-1][0],
                       "en": f"10Y real yield {w_en}: {lv:.2f}% ({ch * 100:+.0f} bp in 20 sessions)",
                       "it": f"Rendimento reale 10 anni {w_it}: {lv:.2f}% ({ch * 100:+.0f} pb in 20 sedute)"}
    # 3) Repricing Fed: ±10 punti base in 20 sedute (tasso implicito ~6 mesi o 2 anni)
    if rep:
        ch = rep["chg"]
        pts = 1 if ch <= -0.10 else -1 if ch >= 0.10 else 0
        if rep["src"] == "zq":
            w_en = "more cuts priced" if pts > 0 else "cuts priced out" if pts < 0 else "rate path little changed"
            w_it = "più tagli prezzati" if pts > 0 else "tagli tolti dai prezzi" if pts < 0 else "percorso dei tassi quasi invariato"
            en = f"{w_en}: Fed funds implied for {rep['contract']} {rep['now']:.2f}% ({ch * 100:+.0f} bp in 20 sessions)"
            it = f"{w_it}: Fed funds impliciti per {rep['contract']} {rep['now']:.2f}% ({ch * 100:+.0f} pb in 20 sedute)"
        else:
            w_en = "dovish repricing" if pts > 0 else "hawkish repricing" if pts < 0 else "no repricing"
            w_it = "repricing accomodante" if pts > 0 else "repricing restrittivo" if pts < 0 else "nessun repricing"
            en = f"{w_en}: US 2-year {rep['now']:.2f}% ({ch * 100:+.0f} bp in 20 sessions)"
            it = f"{w_it}: rendimento USA 2 anni {rep['now']:.2f}% ({ch * 100:+.0f} pb in 20 sedute)"
        out["fed"] = {"pts": pts, "last": rep["now"], "chg": ch, "date": rep["date"], "src": rep["src"], "en": en, "it": it}
    # 4) Posizionamento CFTC (managed money): estremi = contrarian, altrimenti direzione delle 4 settimane
    if cot and cot.get("cot_index") is not None:
        ci, c4 = float(cot["cot_index"]), cot.get("chg4") or 0
        if ci <= 20:
            pts, en, it = 1, f"COT index {ci:.0f}: speculators near most short in 3 years (contrarian support)", \
                f"COT index {ci:.0f}: speculatori vicini al massimo short in 3 anni (supporto contrarian)"
        elif ci >= 80:
            pts, en, it = -1, f"COT index {ci:.0f}: crowded long (contrarian risk)", \
                f"COT index {ci:.0f}: long affollati (rischio contrarian)"
        else:
            pts = 1 if c4 > 0 else -1 if c4 < 0 else 0
            en = (f"COT index {ci:.0f}, managed money {'adding' if c4 > 0 else 'cutting'} net longs over 4 weeks "
                  f"({c4:+,.0f} contracts)")
            it = (f"COT index {ci:.0f}, managed money {'aumenta' if c4 > 0 else 'riduce'} i long netti in 4 settimane "
                  f"({c4:+,.0f} contratti)")
        out["cot"] = {"pts": pts, "last": ci, "chg": c4, "date": cot.get("date"), "en": en, "it": it}
    # 5) Flussi ETF: tonnellate GLD ±1% in 20 sedute
    if len(gld) > WIN:
        # azioni in circolazione: aggiornate a intervalli irregolari → confronto con il dato di ~1 mese prima
        if gld_kind == "shares":
            ref = [x for x in gld if x[0] <= (datetime.strptime(gld[-1][0], "%Y-%m-%d") - timedelta(days=28)).strftime("%Y-%m-%d")]
            pv = ref[-1][1] if ref else gld[0][1]
        else:
            pv = gld[-1 - WIN][1]
        lv = gld[-1][1]
        ch, dt = (lv / pv - 1) * 100, lv - pv
        pts = 1 if ch >= 1 else -1 if ch <= -1 else 0
        w_en = "inflows" if dt > 0 else "outflows" if dt < 0 else "no net flows"
        w_it = "afflussi" if dt > 0 else "deflussi" if dt < 0 else "flussi netti nulli"
        if gld_kind == "shares":
            en = f"GLD {w_en}: shares outstanding {lv / 1e6:,.1f}M ({ch:+.1f}% in about a month)"
            it = f"GLD, {w_it}: azioni in circolazione {lv / 1e6:,.1f} mln ({ch:+.1f}% in circa un mese)"
        else:
            en = f"GLD {w_en}: {lv:,.1f} t ({dt:+.1f} t, {ch:+.1f}% in 20 sessions)"
            it = f"GLD, {w_it}: {lv:,.1f} t ({dt:+.1f} t, {ch:+.1f}% in 20 sedute)"
        out["etf"] = {"pts": pts, "last": lv, "chg": ch, "date": gld[-1][0], "kind": gld_kind, "en": en, "it": it}
    return out


FACTOR_NAMES = (("dollar", "US dollar (DXY)", "Dollaro USA (DXY)"),
                ("real", "Real yields (10Y TIPS)", "Rendimenti reali (10Y TIPS)"),
                ("fed", "Fed repricing", "Repricing Fed"),
                ("cot", "Positioning (CFTC)", "Posizionamento (CFTC)"),
                ("etf", "ETF flows (GLD)", "Flussi ETF (GLD)"))


def verdict(score, n):
    """Bias dal punteggio, in proporzione ai fattori disponibili (soglia 40%)."""
    if n == 0:
        return None
    r = score / n
    if r >= 0.4:
        return ("bullish", "Bullish", "Rialzista")
    if r <= -0.4:
        return ("bearish", "Bearish", "Ribassista")
    return ("neutral", "Neutral", "Neutrale")


def ew_info(e):
    if not e or not e.get("count") or e.get("blocked"):   # 2026-12-27: bloccato dal controllo automatico = non pubblicato
        return None
    b = e.get("bias")
    return {"bias": b if b in ("bullish", "bearish") else "neutral",
            "wave": e.get("wave") or e.get("wave_num"), "terminal": bool(e.get("terminal")),
            "inv": e.get("invalidation_txt") or e.get("invalidation")}


def page_ew_h4(ad):
    """2026-12-16: Elliott 4H = lo STESSO conteggio della pagina /analysis/gold (sezione Struttura e orologio
    Swing, /analysis-data GC=F → d["elliott"]), come per gli orologi dal 2026-12-03. Prima veniva da
    /ews-chart GOLD H4 e sul sito c'erano due conteggi 4H diversi per l'oro (16/12: gold-macro "wave 3 up,
    invalidation 3,662.30", analysis/gold "wave 🅒 up, invalidation 3,669.63"). Niente conteggio sulla
    pagina = niente Elliott 4H anche qui. Verso dedotto dall'invalidazione (sotto il prezzo = rialzo)."""
    ew = (ad or {}).get("elliott") or {}
    live = (ad or {}).get("live")
    if ew.get("invalidation") is None or live is None:
        return None
    try:
        inv, live = float(ew["invalidation"]), float(live)
    except (TypeError, ValueError):
        return None
    if inv == live:
        return None
    desc = str(ew.get("desc") or "")
    wave = str(ew.get("wave") or "?")
    lab = re.split(r"\s+[—-]\s+", desc)[0].replace("Wave ", "").strip() or wave
    term = bool(re.search(r"final|completion|terminal", desc, re.I)) or wave in ("5", "C", "⑤", "🅒", "Ⓒ", "Ⓔ", "E")
    if ew.get("engine") == "ews":
        term = bool(ew.get("terminal"))
    return {"bias": "bullish" if inv < live else "bearish", "wave": lab, "terminal": term,
            "inv": G.fmt(inv, 2)}


def desk_read(fs, score, n, vd, corr, ew_d, fedrows):
    """Sintesi a regole fisse (EN, IT): solo valori calcolati sopra."""
    en, it = [], []
    pos = [k for k, *_ in FACTOR_NAMES if k in fs and fs[k]["pts"] > 0]
    neg = [k for k, *_ in FACTOR_NAMES if k in fs and fs[k]["pts"] < 0]
    nm = {k: (a, b) for k, a, b in FACTOR_NAMES}
    en.append(f"Macro score {score:+d} of ±{n}: {vd[1].lower()} backdrop for gold.")
    it.append(f"Macro score {score:+d} su ±{n}: contesto {vd[2].lower()} per l'oro.")
    if pos:
        en.append("Supportive: " + ", ".join(nm[k][0] for k in pos) + ".")
        it.append("A favore: " + ", ".join(nm[k][1] for k in pos) + ".")
    if neg:
        en.append("Against: " + ", ".join(nm[k][0] for k in neg) + ".")
        it.append("Contro: " + ", ".join(nm[k][1] for k in neg) + ".")
    if fedrows:
        f0 = fedrows[0]
        d0 = datetime.strptime(f0["date"], "%Y-%m-%d")
        dd_it = f"{d0.day} {PI.MONTHS_IT[d0.month - 1]}"
        if f0["move"] == "hold":
            en.append(f"Fed funds futures give {f0['prob']}% odds of a hold on {d0.day} {d0:%b} "
                      f"({f0['chg_bp']:+.0f} bp expected).")
            it.append(f"I futures sui Fed funds danno al {f0['prob']}% tassi fermi il {dd_it} ({f0['chg_bp']:+.0f} pb attesi).")
        else:
            w_en, w_it = ("cut", "taglio") if f0["move"] == "cut" else ("hike", "rialzo")
            sz = abs(f0["lead_bp"])
            en.append(f"Fed funds futures give {f0['prob']}% odds of a {sz} bp {w_en} on {d0.day} {d0:%b}.")
            it.append(f"I futures sui Fed funds danno al {f0['prob']}% un {w_it} di {sz} pb il {dd_it}.")
        fl = fedrows[-1]
        dl = datetime.strptime(fl["date"], "%Y-%m-%d")
        en.append(f"Cumulative {fl['cum_bp']:+.0f} bp priced by {dl:%b %Y}.")
        it.append(f"Cumulato {fl['cum_bp']:+.0f} pb prezzato entro {PI.MONTHS_IT[dl.month - 1]} {dl.year}.")
    c = corr[0]
    if c is not None:
        if c <= -0.3:
            en.append(f"Gold is trading on real yields again (60-day correlation {c:+.2f}): the rates factors carry weight.")
            it.append(f"L'oro torna a seguire i rendimenti reali (correlazione 60 giorni {c:+.2f}): i fattori sui tassi contano.")
        else:
            en.append(f"Real-yield link weak (60-day correlation {c:+.2f}): gold is driven mostly by flows and "
                      "positioning, so read the rates factors with caution.")
            it.append(f"Legame con i rendimenti reali debole (correlazione 60 giorni {c:+.2f}): l'oro si muove soprattutto "
                      "su flussi e posizionamento, i fattori sui tassi vanno letti con cautela.")
    if ew_d:
        b = ew_d["bias"]
        if b in ("bullish", "bearish") and vd[0] in ("bullish", "bearish"):
            if b == vd[0]:
                en.append(f"The Daily Elliott count (wave {ew_d['wave']}) points the same way: macro and technicals aligned.")
                it.append(f"Il conteggio Elliott Daily (onda {ew_d['wave']}) va nella stessa direzione: macro e tecnica allineate.")
            else:
                en.append(f"The Daily Elliott count (wave {ew_d['wave']}) points the other way: macro and technicals in "
                          "conflict, no clean edge.")
                it.append(f"Il conteggio Elliott Daily (onda {ew_d['wave']}) va nella direzione opposta: macro e tecnica in "
                          "conflitto, nessun vantaggio netto.")
        if ew_d.get("terminal"):
            en.append("The count is in a terminal wave: watch for exhaustion.")
            it.append("Il conteggio è in un'onda terminale: attenzione all'esaurimento.")
    return " ".join(en), " ".join(it)


# ───────────────────────────── grafici ─────────────────────────────

def svg_dual(a, b, invert_b, lab_a, lab_b, w=460, h=150):
    """Due serie allineate per data (1 anno): a = oro (blu), b = driver (giallo, asse invertito se richiesto)."""
    da, db = dict(a), dict(b)
    days = [d for d in sorted(set(da) & set(db))][-252:]
    if len(days) < 30:
        return ""

    def path(vals, inv):
        lo, hi = min(vals), max(vals)
        sp = (hi - lo) or 1
        pts = []
        for i, v in enumerate(vals):
            x = i / (len(vals) - 1) * (w - 8) + 4
            y = (v - lo) / sp * (h - 30) + 18 if inv else h - 12 - (v - lo) / sp * (h - 30)
            pts.append(f"{x:.1f},{y:.1f}")
        return " ".join(pts)

    va, vb = [da[d] for d in days], [db[d] for d in days]
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" preserveAspectRatio="none" role="img" '
            f'aria-label="{G.esc(lab_a)} vs {G.esc(lab_b)}">'
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="none" stroke="#2e4570"/>'
            f'<polyline points="{path(va, False)}" fill="none" stroke="#3b82f6" stroke-width="1.7"/>'
            f'<polyline points="{path(vb, invert_b)}" fill="none" stroke="#facc15" stroke-width="1.3" opacity="0.85"/>'
            f'<text x="6" y="12" font-family="IBM Plex Mono,monospace" font-size="9" fill="#3b82f6">{G.esc(lab_a)}</text>'
            f'<text x="{w - 6}" y="12" text-anchor="end" font-family="IBM Plex Mono,monospace" font-size="9" '
            f'fill="#facc15">{G.esc(lab_b)}</text></svg>')


def svg_gauge(score, n, w=460, h=46):
    """Barra −n..+n con il punteggio."""
    if n == 0:
        return ""
    x = 10 + (score + n) / (2 * n) * (w - 20)
    ticks = "".join(f'<line x1="{10 + i / (2 * n) * (w - 20):.1f}" y1="18" x2="{10 + i / (2 * n) * (w - 20):.1f}" '
                    f'y2="28" stroke="#355281"/>' for i in range(2 * n + 1))
    col = "#34d399" if score > 0 else "#f87171" if score < 0 else "#facc15"
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Macro score {score:+d}">'
            f'<defs><linearGradient id="gg" x1="0" x2="1"><stop offset="0" stop-color="#f87171"/>'
            f'<stop offset="0.5" stop-color="#facc15"/><stop offset="1" stop-color="#34d399"/></linearGradient></defs>'
            f'<rect x="10" y="21" width="{w - 20}" height="4" fill="url(#gg)" opacity="0.6"/>{ticks}'
            f'<circle cx="{x:.1f}" cy="23" r="7" fill="{col}" stroke="#0f1724" stroke-width="2"/>'
            f'<text x="10" y="42" font-family="IBM Plex Mono,monospace" font-size="9" fill="#8aa2bb">−{n}</text>'
            f'<text x="{w / 2}" y="42" text-anchor="middle" font-family="IBM Plex Mono,monospace" font-size="9" fill="#8aa2bb">0</text>'
            f'<text x="{w - 10}" y="42" text-anchor="end" font-family="IBM Plex Mono,monospace" font-size="9" fill="#8aa2bb">+{n}</text></svg>')


# ───────────────────────────── pagina ─────────────────────────────

def _d_it(d):
    try:
        x = datetime.strptime(d, "%Y-%m-%d")
        return f"{x.day} {PI.MONTHS_IT[x.month - 1][:3]} {x.year}"
    except (TypeError, ValueError):
        return d or ""


def _d_en(d):
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return d or ""


def build_page(r, now):
    esc = G.esc
    fs, score, n, vd = r["factors"], r["score"], r["n"], r["verdict"]
    mono = 'style="font-family:var(--mono);font-size:10px;color:var(--muted)"'
    title = "Gold Macro Dashboard: Dollar, Real Yields, Fed | XenosFinance"  # 2026-12-11: ≤70 car.
    title_it = "Dashboard macro dell'oro — Dollaro, rendimenti reali, Fed e posizionamento | XenosFinance"
    desc = ("What is driving gold today: dollar, real yields, Fed expectations, fund positioning and ETF flows "
            "in one score from −5 to +5, plus the Elliott Wave count.")  # 2026-12-21 SEO: ≤160 car., oltre viene tagliata
    gp = r.get("gold")
    b = [f'<div class="crumb"><a href="/">Home</a> › <a href="/dashboard">Dashboard</a> › '
         f'{L("Gold Macro", "Macro oro")}</div>',
         f'<h1>{L("Gold Macro Dashboard", "Dashboard macro dell’oro")}</h1>',
         "<p>" + L(
             "What drives gold right now, factor by factor: the dollar, real yields, what the Fed funds futures are "
             "pricing, how speculators are positioned and whether ETF investors are buying. Each factor scores −1, 0 or "
             "+1 for gold; the sum is the macro score. The Elliott Wave count from our engine sits on top, so you can "
             "see when macro and technicals agree.",
             "Cosa muove l'oro adesso, fattore per fattore: il dollaro, i rendimenti reali, cosa prezzano i futures "
             "sui Fed funds, come sono posizionati gli speculatori e se gli investitori in ETF comprano. Ogni fattore "
             "vale −1, 0 o +1 per l'oro; la somma è il macro score. Sopra c'è il conteggio di Elliott del nostro "
             "motore, per vedere quando macro e tecnica sono d'accordo.") + "</p>"]
    if gp:
        # 2026-12-17: la barra giornaliera Yahoo di GC=F non è una chiusura finché il Globex è aperto
        # (run delle 01:55 UTC: "close 16 Dec" 3,690.3 contro il settlement 3,638.8 di Futures Flow).
        # Si scrive "last" con l'ora del dato, non "close".
        _t, _dn = now.strftime("%H:%M"), now.strftime("%Y-%m-%d")
        b.append(f'<div class="px">{L("Gold", "Oro")} (GC) <b>{gp[1]:,.1f}</b> '
                 f'<span {mono}>{L("last " + _d_en(_dn) + ", " + _t + " UTC", "ultimo " + _d_it(_dn) + ", " + _t + " UTC")}</span></div>')
    # ── punteggio
    if vd:
        b.append(f'<div class="bias {vd[0]}"><span>{L("Macro bias", "Bias macro")}</span>'
                 f'<b>{L(vd[1], vd[2])}</b><span>{L("score", "punteggio")} {score:+d} / ±{n}</span></div>')
        b.append(svg_gauge(score, n))
        if n < 5:
            miss = [L(a, c) for k, a, c in FACTOR_NAMES if k not in fs]
            b.append(f'<p {mono}>' + L(f"{n} of 5 factors available today — missing: ",
                                       f"{n} fattori su 5 disponibili oggi — mancano: ") + ", ".join(miss) + "</p>")
    # ── desk read
    b.append("<h2>Desk read</h2>")
    b.append(f"<p>{L(esc(r['desk'][0]), esc(r['desk'][1]))}</p>")
    b.append(f'<p {mono}>' + L("Written by fixed rules from the figures on this page — no AI, no external opinion.",
                               "Scritto con regole fisse dai dati di questa pagina — nessuna AI, nessuna opinione esterna.") + "</p>")
    # ── fattori
    b.append(f"<h2>{L('Macro drivers', 'Driver macro')}</h2>")
    t = (f"<table><tr><th>{L('Factor', 'Fattore')}</th><th>{L('Reading', 'Lettura')}</th>"
         f"<th>{L('For gold', 'Per l’oro')}</th><th>{L('Data as of', 'Dati al')}</th></tr>")
    for k, en, itn in FACTOR_NAMES:
        f = fs.get(k)
        if not f:
            t += (f'<tr><td>{L(en, itn)}</td><td class="m">{L("no data today", "dati non disponibili oggi")}</td>'
                  f'<td class="m">—</td><td class="m"></td></tr>')
            continue
        cls = "up" if f["pts"] > 0 else "dn" if f["pts"] < 0 else ""
        sig = "+1 ▲" if f["pts"] > 0 else "−1 ▼" if f["pts"] < 0 else "0 –"
        t += (f'<tr><td>{L(en, itn)}</td><td>{L(esc(f["en"]), esc(f["it"]))}</td><td class="{cls}"><b>{sig}</b></td>'
              f'<td class="m">{L(_d_en(f["date"]), _d_it(f["date"]))}</td></tr>')
    b.append(t + "</table>")
    # ── tassi
    rt = r["rates"]
    if rt:
        b.append(f"<h2>{L('US rates', 'Tassi USA')}</h2>")
        t = (f"<table><tr><th>{L('Series', 'Serie')}</th><th>{L('Last', 'Ultimo')}</th>"
             f"<th>{L('20 sessions', '20 sedute')}</th><th>{L('Data as of', 'Dati al')}</th></tr>")
        for key, en, itn in (("effr", "Effective Fed funds", "Fed funds effettivo"),
                             ("dgs2", "US 2-year Treasury", "Treasury USA 2 anni"),
                             ("dgs10", "US 10-year Treasury", "Treasury USA 10 anni"),
                             ("real", "10-year real yield (TIPS)", "Rendimento reale 10 anni (TIPS)"),
                             ("be", "10-year breakeven inflation", "Inflazione breakeven 10 anni")):
            x = rt.get(key)
            if not x:
                continue
            ch = "" if x["chg"] is None else f"{x['chg'] * 100:+.0f} " + L("bp", "pb")
            # colore = effetto per l'oro: tassi in salita rosso, breakeven (inflazione attesa) in salita verde
            sg = 1 if key == "be" else -1
            cls = "" if x["chg"] is None or abs(x["chg"]) < 0.005 else "up" if x["chg"] * sg > 0 else "dn"
            t += (f'<tr><td>{L(en, itn)}</td><td>{x["last"]:.2f}%</td><td class="{cls}">{ch}</td>'
                  f'<td class="m">{L(_d_en(x["date"]), _d_it(x["date"]))}</td></tr>')
        b.append(t + "</table>")
        b.append(f'<p {mono}>' + L("Colours show the effect for gold: rising yields red, rising inflation expectations green.",
                                   "I colori indicano l'effetto per l'oro: rendimenti in salita in rosso, aspettative di "
                                   "inflazione in salita in verde.") + "</p>")
        if r.get("rates_src") == "Treasury":
            b.append(f'<p {mono}>' + L(
                "Sources: U.S. Department of the Treasury daily par yield and real yield curves (end of day); effective "
                "Fed funds from the Federal Reserve Bank of New York. Breakeven = 10-year nominal minus 10-year real.",
                "Fonti: curve giornaliere dei rendimenti nominali e reali del Dipartimento del Tesoro USA (fine giornata); "
                "Fed funds effettivo dalla Federal Reserve Bank di New York. Breakeven = 10 anni nominale meno 10 anni "
                "reale.") + "</p>")
        else:
            b.append(f'<p {mono}>' + L("Source: FRED, Federal Reserve Bank of St. Louis.",
                                       "Fonte: FRED, Federal Reserve Bank di St. Louis.") + "</p>")
    # ── Fed tracker
    b.append(f"<h2>{L('Fed tracker', 'Fed tracker')}</h2>")
    if r["fed"]:
        b.append("<p>" + L(
            "Rate path implied by CBOT 30-day Fed funds futures, meeting by meeting (same method as the CME "
            "FedWatch tool: each contract settles on the month's average effective rate).",
            "Percorso dei tassi implicito nei futures CBOT a 30 giorni sui Fed funds, riunione per riunione (stesso "
            "metodo del FedWatch di CME: ogni contratto liquida sulla media mensile del tasso effettivo).") + "</p>")
        t = (f"<table><tr><th>{L('FOMC decision', 'Decisione FOMC')}</th><th>{L('Implied rate after', 'Tasso implicito dopo')}</th>"
             f"<th>{L('Expected move', 'Mossa attesa')}</th><th>{L('Probability', 'Probabilità')}</th>"
             f"<th>{L('Cumulative vs today', 'Cumulato da oggi')}</th></tr>")
        mv = {"cut": ("cut", "taglio"), "hike": ("hike", "rialzo"), "hold": ("hold", "fermo")}
        for x in r["fed"]:
            cls = "up" if x["move"] == "cut" else "dn" if x["move"] == "hike" else ""
            def _o(m):
                if m == 0:
                    return L("hold", "fermo")
                return f'{m:+d} ' + L("bp", "pb")
            pr = " · ".join(f"{p}% {_o(m)}" for m, p in x["dist"])
            t += (f'<tr><td>{L(_d_en(x["date"]), _d_it(x["date"]))}</td><td>{x["rate_after"]:.2f}%</td>'
                  f'<td class="{cls}">{x["chg_bp"]:+.0f} {L("bp", "pb")}</td><td>{pr}</td>'
                  f'<td>{x["cum_bp"]:+.0f} {L("bp", "pb")}</td></tr>')
        b.append(t + "</table>")
        b.append(f'<p {mono}>' + L(
            "Green = easing (supportive for gold), red = tightening. Probabilities split the expected move between "
            f"the two nearest 25 bp outcomes; the starting point is the effective Fed funds rate ({r['effr']:.2f}%). "
            "FOMC dates: federalreserve.gov.",
            "Verde = allentamento (favorevole all'oro), rosso = stretta. Le probabilità dividono la mossa attesa tra i "
            f"due esiti da 25 pb più vicini; il punto di partenza è il Fed funds effettivo ({r['effr']:.2f}%). "
            "Date FOMC: federalreserve.gov.") + "</p>")
    else:
        b.append(f'<p class="m">' + L("Fed funds futures not available today: the Fed factor uses the US 2-year yield instead.",
                                      "Futures sui Fed funds non disponibili oggi: il fattore Fed usa il rendimento USA a 2 anni.") + "</p>")
    # ── regime
    c, nc = r["corr"]
    if c is not None:
        b.append(f"<h2>{L('Regime check', 'Verifica del regime')}</h2>")
        b.append("<p>" + L(
            f"Correlation between gold's daily moves and changes in the 10-year real yield over the last {nc} sessions: "
            f"<b>{c:+.2f}</b>. The textbook relationship is negative (real yields up, gold down). Since 2022 it has "
            "often broken down, with central-bank and Asian demand lifting gold even with high real yields — so this "
            "number tells you how much weight the rates factors deserve today.",
            f"Correlazione tra i movimenti giornalieri dell'oro e le variazioni del rendimento reale a 10 anni nelle "
            f"ultime {nc} sedute: <b>{c:+.2f}</b>. Da manuale la relazione è negativa (rendimenti reali su, oro giù). "
            "Dal 2022 si è rotta spesso, con la domanda delle banche centrali e dell'Asia che ha spinto l'oro anche con "
            "rendimenti reali alti — questo numero dice quanto peso meritano oggi i fattori sui tassi.") + "</p>")
    # ── grafici
    ch = []
    if r["charts"].get("real"):
        ch.append(f'<div><p><b>{L("Gold vs 10Y real yield (inverted)", "Oro vs rendimento reale 10 anni (invertito)")}</b></p>'
                  f'{r["charts"]["real"]}</div>')
    if r["charts"].get("dxy"):
        ch.append(f'<div><p><b>{L("Gold vs US dollar index (inverted)", "Oro vs indice del dollaro (invertito)")}</b></p>'
                  f'{r["charts"]["dxy"]}</div>')
    if ch:
        b.append(f"<h2>{L('One year of drivers', 'Un anno di driver')}</h2>")
        b.append('<div class="grid">' + "".join(ch) + "</div>")
        b.append(f'<p {mono}>' + L("Blue = gold. Yellow = driver on an inverted scale: when the lines move together, "
                                   "the classic relationship holds.",
                                   "Blu = oro. Giallo = driver su scala invertita: quando le linee si muovono insieme, "
                                   "la relazione classica funziona.") + "</p>")
    # ── tecnica
    b.append(f"<h2>{L('Technical overlay — Elliott Wave', 'Overlay tecnico — onde di Elliott')}</h2>")
    tr = ""
    for key, tf_en, tf_it in (("ew_d", "Daily", "Daily"), ("ew_h4", "4H", "4H")):
        e = r.get(key)
        if not e:
            continue
        cls = "up" if e["bias"] == "bullish" else "dn" if e["bias"] == "bearish" else ""
        w_en = {"bullish": "up", "bearish": "down", "neutral": "no direction"}[e["bias"]]
        w_it = {"bullish": "al rialzo", "bearish": "al ribasso", "neutral": "senza direzione"}[e["bias"]]
        term = L(" · terminal wave", " · onda terminale") if e["terminal"] else ""
        inv = f'{L("invalidation", "invalidazione")} {esc(str(e["inv"]))}' if e.get("inv") else ""
        tr += (f'<tr><td>Elliott {L(tf_en, tf_it)}</td><td class="{cls}">{L("wave", "onda")} {esc(str(e["wave"]))} '
               f'{L(w_en, w_it)}{term}</td><td>{inv}</td></tr>')
    ad = r.get("levels")
    if ad:
        f2 = lambda v: G.fmt(v, 2)  # noqa: E731
        sup = " · ".join(G.zone_txt(z, 2) for z in (ad.get("zones") or {}).get("supports", [])[:3])
        res = " · ".join(G.zone_txt(z, 2) for z in (ad.get("zones") or {}).get("resistances", [])[:3])
        if res:
            tr += f'<tr><td>{L("Resistances", "Resistenze")}</td><td colspan="2">{res}</td></tr>'
        if sup:
            tr += f'<tr><td>{L("Supports", "Supporti")}</td><td colspan="2">{sup}</td></tr>'
        for k, v in list((ad.get("fib") or {}).items())[:5]:
            tr += f"<tr><td>Fibonacci {esc(str(k))}% (1H)</td><td colspan=\"2\">{f2(v)}</td></tr>"
    if tr:
        b.append(f"<table><tr><th>{L('Element', 'Elemento')}</th><th>{L('Reading', 'Lettura')}</th><th></th></tr>{tr}</table>")
        b.append(f'<p {mono}>' + L("Counts and levels from the XenosFinance engine: Daily count as on the Elliott Wave page and the "
                                   "Telegram /ews chart; 4H count and levels as on the gold daily analysis page. "
                                   "The Elliott count is not part of the macro score.",
                                   "Conteggi e livelli dal motore XenosFinance: conteggio Daily come nella pagina Onde di "
                                   "Elliott e nel grafico /ews su Telegram; conteggio 4H e livelli come nella pagina di "
                                   "analisi giornaliera dell'oro. Il conteggio di Elliott non entra nel macro score.") + "</p>")
    else:
        b.append(f'<p class="m">' + L("Engine not reachable at build time.", "Motore non raggiungibile in questo momento.") + "</p>")
    # ── metodo
    b.append(f'<div class="box"><p><b>{L("How the score works", "Come funziona il punteggio")}</b></p><p>' + L(
        "Dollar: +1 if DXY is below its 50-day average and down at least 0.5% in 20 sessions, −1 in the opposite case. "
        "Real yields: +1 if the 10Y TIPS yield fell 10 bp or more in 20 sessions, −1 if it rose 10 bp or more. "
        "Fed: +1 if the Fed funds rate implied about six months out fell 10 bp or more in 20 sessions (more easing "
        "priced), −1 if it rose. Positioning: CFTC managed money — COT index below 20 is contrarian support (+1), above "
        "80 crowded (−1), otherwise the direction of the last 4 weeks. ETF flows: +1 if GLD's gold holdings (or, when SPDR's "
        "file is unavailable, its shares outstanding) rose 1% or more in about a month, −1 if they fell 1% or more. Bias: bullish when the score reaches 40% of the available factors "
        "(+2 of 5), bearish at −40%.",
        "Dollaro: +1 se il DXY è sotto la media 50 giorni e in calo di almeno lo 0,5% in 20 sedute, −1 nel caso "
        "opposto. Rendimenti reali: +1 se il rendimento del 10Y TIPS è sceso di 10 pb o più in 20 sedute, −1 se è salito "
        "di 10 pb o più. Fed: +1 se il tasso Fed funds implicito a circa sei mesi è sceso di 10 pb o più in 20 sedute "
        "(più allentamento prezzato), −1 se è salito. Posizionamento: managed money CFTC — COT index sotto 20 è supporto "
        "contrarian (+1), sopra 80 è affollato (−1), altrimenti conta la direzione delle ultime 4 settimane. Flussi ETF: "
        "+1 se l'oro detenuto da GLD (o, se il file di SPDR non è disponibile, le sue azioni in circolazione) è salito "
        "dell'1% o più in circa un mese, −1 se è sceso dell'1% o più. Bias: "
        "rialzista quando il punteggio arriva al 40% dei fattori disponibili (+2 su 5), ribassista a −40%.") + "</p><p>" + L(
        "This is a context tool, not a timing signal. Central-bank buying — a major driver since 2022 — is reported only "
        "quarterly and is not in the daily score.",
        "È uno strumento di contesto, non un segnale di timing. Gli acquisti delle banche centrali — un driver importante "
        "dal 2022 — escono solo trimestralmente e non sono nel punteggio giornaliero.") + "</p>"
        f'<div class="cta"><a href="/analysis/gold">{L("Gold technical analysis", "Analisi tecnica dell’oro")}</a>'
        f'<a href="/cot/">{L("COT positioning", "Posizionamento COT")}</a>'
        f'<a href="/elliottwave">{L("Elliott Wave", "Onde di Elliott")}</a>'
        f'<a href="/calendar">{L("Economic calendar", "Calendario economico")}</a></div></div>')
    jsonld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
               "dateModified": now.isoformat(), "author": {"@type": "Person", "name": "Manolis Evlogimenos"},
               "publisher": {"@type": "Organization", "name": "XenosFinance"}, "mainEntityOfPage": f"{SITE}/gold-macro/"}]
    return G.page_shell(title, desc, f"{SITE}/gold-macro/", "\n".join(b), jsonld,
                        "gold macro, gold outlook, real yields gold, TIPS, DXY gold, Fed rate cut probability, "
                        "gold positioning, GLD holdings, gold Elliott Wave", active="/dashboard", it_title=title_it)


# ───────────────────────────── main ─────────────────────────────

def _rate(s):
    if not s:
        return None
    d, v = s[-1]
    return {"last": v, "chg": (v - s[-1 - WIN][1]) if len(s) > WIN else None, "date": d}


def main():
    now = datetime.now(timezone.utc)
    today = now.date()
    print("→ US rates")
    dgs2, dgs10, real, be, dff, rsrc = rates()
    print(f"  rates source {rsrc}: 2Y {len(dgs2)}, 10Y {len(dgs10)}, real {len(real)}, EFFR {len(dff)}")
    print("→ Yahoo")
    gold = yf_close("GC=F")
    dxy = yf_close("DX-Y.NYB")
    if not dxy:
        dxy = fred("DTWEXBGS")
    strip = zq_strip(today)
    print("→ GLD holdings")
    gld, gld_kind = gld_flows()
    print(f"  GLD: {gld_kind}, {len(gld)} points")
    cot = cot_gold()
    print("→ EW engine")
    ew_d = ew_info(ews("D1"))
    levels = analysis_data()
    ew_h4 = page_ew_h4(levels)     # 2026-12-16: stesso conteggio 4H della pagina /analysis/gold

    effr = dff[-1][1] if dff else None
    effr = effr_after_last_fomc(dff, strip, today, effr)
    fedrows = fed_path(effr, strip, today) if effr is not None and strip else []
    rep = fed_repricing(strip, today, dgs2)
    fs = factors(dxy, real, rep, cot, gld, gld_kind)
    n = len(fs)
    if n < 3 or not gold:
        print(f"Too few inputs (factors {n}, gold {len(gold)}) — page left unchanged.")
        return 1
    score = sum(f["pts"] for f in fs.values())
    vd = verdict(score, n)
    corr = corr_gold_real(gold, real) if real else (None, 0)
    desk = desk_read(fs, score, n, vd, corr, ew_d, fedrows)
    r = {"factors": fs, "score": score, "n": n, "verdict": vd, "desk": desk, "corr": corr,
         "fed": fedrows, "effr": effr, "gold": gold[-1],
         "rates": {k: v for k, v in (("effr", _rate(dff)), ("dgs2", _rate(dgs2)), ("dgs10", _rate(dgs10)),
                                     ("real", _rate(real)), ("be", _rate(be))) if v},
         "charts": {"real": svg_dual(gold, real, True, "Gold", "10Y TIPS (inv.)") if real else "",
                    "dxy": svg_dual(gold, dxy, True, "Gold", "DXY (inv.)") if dxy else ""},
         "ew_d": ew_d, "ew_h4": ew_h4, "levels": levels, "rates_src": rsrc}
    os.makedirs(OUT_DIR, exist_ok=True)
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(build_page(r, now))
    latest = {"generated": now.isoformat(), "score": score, "factors_available": n,
              "bias": vd[0], "bias_en": vd[1], "bias_it": vd[2], "desk_read": desk[0], "desk_read_it": desk[1],
              "gold": {"date": gold[-1][0], "close": gold[-1][1]},
              "factors": fs, "fed": fedrows, "effr": effr, "corr_real_60d": corr[0],
              "elliott": {"daily": ew_d, "h4": ew_h4}, "url": f"{SITE}/gold-macro/"}
    json.dump(latest, open(os.path.join(OUT_DIR, "latest.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    G.update_sitemap([f"{SITE}/gold-macro/"], now.strftime("%Y-%m-%d"))
    print(f"Factors: {sorted(fs)}")
    print(f"Done: score {score:+d}/{n} ({vd[1]}), Fed rows {len(fedrows)}, GLD {'ok' if gld else 'missing'}, "
          f"EW D1 {'ok' if ew_d else 'missing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
