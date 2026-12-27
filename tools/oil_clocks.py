#!/usr/bin/env python3
"""
oil_clocks.py — "Xenos clocks" del WTI (2026-11-29)

Quattro orizzonti letti SEPARATAMENTE (mai mediati tra loro), ognuno con un voto
0–100 e uno stato. Ogni voto = quota dei fattori rialzisti sul totale dei fattori
disponibili, tutti da dati reali già calcolati dal sito:

  Intraday      bias tecnico 1H con contesto 4H (stesso calcolo della pagina /analysis/wti-crude-oil)
  Swing         conteggio Elliott 4H (motore /ews-chart) + Futures Flow CME (curva, spread M1–M6, OI)
  Ciclo         conteggio Elliott Daily (motore /ews-chart) + COT CFTC (managed money, COT index)
  Fondamentali  ultimo report EIA (lettura del desk, stesse regole del bot) + Oil Options Monitor

Un fattore senza dati non entra nel conto; un orologio senza fattori non compare.
Nessun numero inventato; il "Desk read" è scritto da regole fisse, non dall'AI.
"""

import json
import re
import os
import urllib.parse as _up
import urllib.request as _ur

EW_URL = os.environ.get("EW_SERVER_URL", "https://waves-production-ddbf.up.railway.app")

STATES = (  # soglia minima del voto → (EN, IT, classe)
    (65, "Bullish", "Rialzista", "up"),
    (55, "Leaning bullish", "Tendenza rialzista", "up"),
    (46, "Mixed", "Misto", ""),
    (36, "Leaning bearish", "Tendenza ribassista", "dn"),
    (0, "Bearish", "Ribassista", "dn"),
)

def _intraday(b):
    """Bias tecnico 1H/4H. 2026-12-23: se il motore dice "neutral" l'orologio è 50/Mixed
    (prima +1/7 diventava "Leaning bullish" accanto a "Neutral" nella tabella della stessa pagina)."""
    sc = int(b["score"])
    dr = b.get("direction", "")
    return (0 if dr == "neutral" else sc, f"Technical bias 1H/4H: score {sc:+d}/7 ({dr})",
            f"Bias tecnico 1H/4H: punteggio {sc:+d}/7", 7)


def _flow_denied(day, pc):
    """2026-12-23: i dati Futures Flow sono della seduta PRECEDENTE. Se oggi il prezzo va almeno dell'1%
    nel verso opposto (ieri +3% con nuovi long, oggi −4%), quel segnale non vale più come voto."""
    return day is not None and pc is not None and abs(day) >= 1 and day * pc < 0


def _denied_txt(day):
    return (f"Previous session's futures flow not confirmed: price {day:+.1f}% today",
            f"Flusso futures della seduta precedente non confermato: prezzo {day:+.1f}% oggi")


CLOCKS = (  # chiave, EN, IT, orizzonte EN, orizzonte IT
    ("intraday", "Intraday", "Intraday", "hours · 1–2 days", "ore · 1–2 giorni"),
    ("swing", "Swing", "Swing", "1–3 weeks", "1–3 settimane"),
    ("cycle", "Cycle", "Ciclo", "1–6 months", "1–6 mesi"),
    ("fund", "Fundamentals", "Fondamentali", "EIA week · options", "settimana EIA · opzioni"),
)


def _ews(tf, symbol="OIL"):
    """Conteggio Elliott del motore sul timeframe dato (OIL = WTI); None se non disponibile."""
    try:
        q = _up.urlencode({"symbol": symbol, "tf": tf})
        with _ur.urlopen(f"{EW_URL}/ews-chart?{q}", timeout=120) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d if d.get("ok") else None
    except Exception as e:  # noqa: BLE001
        print(f"  ! oil clocks: EW {tf}: {e}")
        return None


def _ew_factor(ew, tf_en, tf_it):
    """Fattore Elliott: +1 / −1 nel verso del conteggio, ±0.5 se l'onda è terminale (5 o C)."""
    if not ew or not ew.get("count") or ew.get("blocked"):   # 2026-12-27: bloccato dal controllo automatico = non pubblicato
        return None
    b = ew.get("bias")
    if b not in ("bullish", "bearish"):
        return (0, f"Elliott {tf_en}: no directional count", f"Elliott {tf_it}: nessun conteggio direzionale", 1)
    w = 0.5 if ew.get("terminal") else 1.0
    sgn = 1 if b == "bullish" else -1
    wave = ew.get("wave") or ew.get("wave_num") or "?"
    term_en = " (terminal wave)" if ew.get("terminal") else ""
    term_it = " (onda terminale)" if ew.get("terminal") else ""
    inv = ew.get("invalidation_txt")
    en = f"Elliott {tf_en}: wave {wave} {'up' if sgn > 0 else 'down'}{term_en}" + (f", invalidation {inv}" if inv else "")
    it = f"Elliott {tf_it}: onda {wave} {'al rialzo' if sgn > 0 else 'al ribasso'}{term_it}" + (f", invalidazione {inv}" if inv else "")
    return (sgn * w, en, it, 1)


def _score(factors):
    """factors: [(punti, en, it, peso)] con punti in [−peso, +peso]. Voto 0–100 o None."""
    fs = [f for f in factors if f is not None]
    tot = sum(f[3] for f in fs)
    if not fs or tot <= 0:
        return None, fs
    s = sum(f[0] for f in fs)
    return int(round(50 + 50 * s / tot)), fs


def _state(v):
    for thr, en, it, cls in STATES:
        if v >= thr:
            return en, it, cls
    return STATES[-1][1:]


def compute(d_wti, futures_flow, cot, eia_rd, options):
    """d_wti = dati /analysis-data del WTI; gli altri = JSON già caricati (possono essere None)."""
    out = {}
    # ── Intraday: bias 1H/4H (punteggio −7..+7 del motore delle pagine /analysis)
    b = (d_wti or {}).get("bias") or {}
    if b.get("score") is not None:
        ind = d_wti.get("indicators") or {}
        f = [_intraday(b)]
        out["intraday"] = (f, [f"RSI {ind['rsi']}" if ind.get("rsi") is not None else None])
    # ── Swing: Elliott 4H + Futures Flow (curva e OI)
    # 2026-12-03: stesso conteggio 4H della pagina WTI (d_wti["elliott"]), non /ews-chart
    _f4 = _page_ew_factor((d_wti or {}).get("elliott"), (d_wti or {}).get("live"))
    sw = [_f4]
    p = None
    for x in (futures_flow or {}).get("products", []):
        if x.get("key") == "cl":
            p = x
    if p:
        stc = p.get("structure")
        if stc in ("backwardation", "contango"):
            sw.append((1 if stc == "backwardation" else -1,
                       f"Futures curve in {stc} (M1–M6 {p.get('spread_m1m6', 0):+.2f})",
                       f"Curva dei futures in {stc} (M1–M6 {p.get('spread_m1m6', 0):+.2f})", 1))
        ch6 = p.get("spread_m1m6_chg")
        day = (d_wti or {}).get("change_pct_day")
        denied = _flow_denied(day, p.get("price_chg"))
        if ch6 is not None and abs(ch6) >= 0.05 and not denied:
            sw.append((1 if ch6 > 0 else -1,
                       f"M1–M6 spread {'widening' if ch6 > 0 else 'narrowing'} ({ch6:+.2f}): prompt market {'tighter' if ch6 > 0 else 'looser'}",
                       f"Spread M1–M6 {'in allargamento' if ch6 > 0 else 'in restringimento'} ({ch6:+.2f}): mercato immediato {'più teso' if ch6 > 0 else 'più lasco'}", 1))
        oi, pc = p.get("oi_chg"), p.get("price_chg")
        if denied:
            sw.append((0, *_denied_txt(day), 1))
        elif oi is not None and pc is not None and abs(pc) >= 0.2:
            if oi > 0:
                sw.append((1 if pc > 0 else -1,
                           f"Open interest up with price {'up' if pc > 0 else 'down'}: new {'longs' if pc > 0 else 'shorts'}",
                           f"Open interest in aumento con prezzo {'in rialzo' if pc > 0 else 'in calo'}: nuovi {'acquisti' if pc > 0 else 'venditori'}", 1))
            else:
                sw.append((0, "Open interest falling: position closing, no new conviction",
                           "Open interest in calo: chiusure di posizioni, nessuna nuova convinzione", 1))
    out["swing"] = (sw, [f"CME session {futures_flow.get('session')}" if futures_flow and p else None])
    # ── Ciclo: Elliott Daily (peso 2) + COT
    cy = []
    efd = _ew_factor(_ews("D1"), "Daily", "Daily")
    if efd:
        cy.append((efd[0] * 2, efd[1], efd[2], 2))
    m = None
    for x in (cot or {}).get("markets", []):
        if x.get("key") == "wti":
            m = x
    if m:
        c4 = m.get("chg4")
        if c4 is not None:
            cy.append((1 if c4 > 0 else -1 if c4 < 0 else 0,
                       f"Managed money {'adding' if c4 > 0 else 'cutting'} net longs over 4 weeks ({c4:+,.0f})",
                       f"Managed money {'aumenta' if c4 > 0 else 'riduce'} i long netti in 4 settimane ({c4:+,.0f})", 1))
        ci = m.get("cot_index")
        if ci is not None:
            if ci <= 20:
                cy.append((1, f"COT index {ci:.0f}: speculators near most short in 3 years (contrarian support)",
                           f"COT index {ci:.0f}: speculatori vicini al massimo short in 3 anni (supporto contrarian)", 1))
            elif ci >= 80:
                cy.append((-1, f"COT index {ci:.0f}: crowded long (contrarian risk)",
                           f"COT index {ci:.0f}: long affollati (rischio contrarian)", 1))
            else:
                cy.append((0, f"COT index {ci:.0f}: positioning not extreme", f"COT index {ci:.0f}: posizionamento non estremo", 1))
    out["cycle"] = (cy, [f"CFTC {cot.get('report_date')}" if cot and m else None])
    # ── Fondamentali: EIA (peso 2) + opzioni
    fu = []
    if eia_rd and eia_rd.get("score") is not None:
        s = int(eia_rd["score"])
        pts = max(-2, min(2, s))
        fu.append((pts, f"EIA desk read: {eia_rd['bias'][1]} (score {s:+d})",
                   f"Lettura EIA del desk: {eia_rd['bias'][1]} (punteggio {s:+d})", 2))
    od = (options or {}).get("data") or {}
    sk = od.get("skew")
    if sk is not None:
        fu.append((1 if sk <= -1 else -1 if sk >= 1 else 0,
                   f"Options skew {sk:+.1f}: " + ("calls bid over puts" if sk <= -1 else "puts bid over calls" if sk >= 1 else "balanced"),
                   f"Skew delle opzioni {sk:+.1f}: " + ("call più richieste delle put" if sk <= -1 else "put più richieste delle call" if sk >= 1 else "equilibrato"), 1))
    pcv = od.get("pc_vol")
    if pcv is not None:
        fu.append((1 if pcv <= 0.7 else -1 if pcv >= 1.0 else 0,
                   f"Put/call volume {pcv:.2f}", f"Rapporto put/call sui volumi {pcv:.2f}", 1))
    out["fund"] = (fu, [f"EIA · options {options.get('session')}" if options and od else None])

    res = {}
    for key, *_ in CLOCKS:
        if key not in out:
            continue
        v, fs = _score(out[key][0])
        if v is None:
            continue
        en, it, cls = _state(v)
        res[key] = {"score": v, "state": en, "state_it": it, "cls": cls,
                    "factors": [{"pts": f[0], "en": f[1], "it": f[2]} for f in fs],
                    "src": [x for x in out[key][1] if x]}
    res["desk"] = desk_read(res)
    return res


def desk_read(res):
    """Frase del desk da regole fisse: allineamento o disaccordo tra gli orizzonti."""
    names = {k: (en, it) for k, en, it, *_ in CLOCKS}
    if res.get("fund_label"):
        names["fund"] = res["fund_label"][:2]
    side = {k: (1 if r["score"] >= 55 else -1 if r["score"] <= 45 else 0)
            for k, r in res.items() if k in names and isinstance(r, dict)}
    if not side:
        return None
    ups = [k for k, s in side.items() if s > 0]
    dns = [k for k, s in side.items() if s < 0]
    j = lambda ks, i: ", ".join(names[k][i] for k in ks).lower()
    if ups and not dns:
        if len(ups) == len(side):
            return ("All horizons point higher: trend, structure and flows are aligned.",
                    "Tutti gli orizzonti puntano al rialzo: trend, struttura e flussi sono allineati.")
        return (f"Bullish on {j(ups, 0)}, the rest is neutral: no horizon argues for the downside.",
                f"Al rialzo su {j(ups, 1)}, il resto è neutro: nessun orizzonte spinge al ribasso.")
    if dns and not ups:
        if len(dns) == len(side):
            return ("All horizons point lower: trend, structure and flows are aligned.",
                    "Tutti gli orizzonti puntano al ribasso: trend, struttura e flussi sono allineati.")
        return (f"Bearish on {j(dns, 0)}, the rest is neutral: no horizon argues for the upside.",
                f"Al ribasso su {j(dns, 1)}, il resto è neutro: nessun orizzonte spinge al rialzo.")
    if ups and dns:
        # 2026-11-30: forma senza concordanze ("fondamentali rialzista" era sbagliato)
        return (f"Horizons disagree — bullish: {j(ups, 0)}; bearish: {j(dns, 0)}. "
                "The read depends on the timeframe you trade.",
                f"Orizzonti in disaccordo — al rialzo: {j(ups, 1)}; al ribasso: {j(dns, 1)}. "
                "La lettura dipende dall'orizzonte su cui si opera.")
    return ("No horizon has a clear edge: a market in balance, waiting for a catalyst.",
            "Nessun orizzonte ha un vantaggio chiaro: mercato in equilibrio, in attesa di un catalizzatore.")


CSS = """<style>
.clk{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0 10px}
.clk .c{background:var(--bg2);border:1px solid var(--border);padding:14px 14px 12px}
.clk .h{font-family:var(--mono);font-size:10px;letter-spacing:2px;text-transform:uppercase;color:var(--muted)}
.clk .hz{font-family:var(--mono);font-size:10px;color:var(--muted);margin-bottom:8px}
.clk .v{font-family:var(--mono);font-size:26px;font-weight:700;color:var(--ink)}
.clk .v small{font-size:12px;color:var(--muted);font-weight:400}
.clk .bar{height:6px;background:var(--bg3);margin:8px 0 6px;position:relative}
.clk .bar i{position:absolute;left:0;top:0;bottom:0;background:#64748b}
.clk .bar i.up{background:var(--green2)} .clk .bar i.dn{background:var(--red2)}
.clk .st{font-family:var(--mono);font-size:12px;font-weight:700}
.clk .st.up{color:var(--green2)} .clk .st.dn{color:var(--red2)}
.clk details{margin-top:8px} .clk summary{font-family:var(--mono);font-size:10px;color:var(--muted);cursor:pointer;letter-spacing:1px}
.clk ul{list-style:none;padding:0;margin:6px 0 0;font-size:12px;color:var(--ink2);line-height:1.5}
.clk li{padding:3px 0;border-top:1px dashed var(--border)} .clk li b{display:inline-block;width:14px}
.clk li b.up{color:var(--green2)} .clk li b.dn{color:var(--red2)}
.clkdesk{border-left:2px solid var(--gold);padding:8px 12px;margin:4px 0 8px;font-size:14px;color:var(--ink2)}
.clkdesk b{font-family:var(--mono);font-size:10px;letter-spacing:2px;text-transform:uppercase;color:var(--gold);display:block;margin-bottom:2px}
</style>"""


def render(res, L, esc, title=("WTI — what the market is saying now", "WTI — cosa dice il mercato ora"), with_css=True):
    """HTML del blocco (classi del sito, testi bilingui con L)."""
    if not res or not any(k in res for k, *_ in CLOCKS):
        return ""
    cards = []
    for key, en, it, hz_en, hz_it in CLOCKS:
        if key == "fund" and res.get("fund_label"):
            en, it, hz_en, hz_it = res["fund_label"]
        r = res.get(key)
        if not r:
            continue
        lis = "".join(
            f'<li><b class="{"up" if f["pts"] > 0 else "dn" if f["pts"] < 0 else ""}">'
            f'{"+" if f["pts"] > 0 else "−" if f["pts"] < 0 else "·"}</b>{L(esc(f["en"]), esc(f["it"]))}</li>'
            for f in r["factors"])
        cards.append(
            f'<div class="c"><div class="h">{L(en, it)}</div><div class="hz">{L(hz_en, hz_it)}</div>'
            f'<div class="v">{r["score"]}<small>/100</small></div>'
            f'<div class="bar"><i class="{r["cls"]}" style="width:{r["score"]}%"></i></div>'
            f'<div class="st {r["cls"]}">{L(r["state"], r["state_it"])}</div>'
            f'<details><summary>{L("What drives it", "Da cosa dipende")}</summary><ul>{lis}</ul></details></div>')
    desk = res.get("desk")
    desk_html = (f'<div class="clkdesk"><b>Desk read</b>{L(esc(desk[0]), esc(desk[1]))}</div>' if desk else "")
    note = L("Each horizon is read on its own and never averaged with the others: the score is the share of bullish "
             "factors among those available, all from market data and official releases.",
             "Ogni orizzonte è letto da solo e mai mediato con gli altri: il voto è la quota di fattori rialzisti su "
             "quelli disponibili, tutti da dati di mercato e pubblicazioni ufficiali.")
    return ((CSS if with_css else "") + f"<h2>{L(title[0], title[1])}</h2>"
            f'<div class="clk">{"".join(cards)}</div>{desk_html}<p class="src">{note}</p>')


def summary(res, live=None):
    """Versione compatta per la home (analysis/oil_clocks.json)."""
    return {"live": live,
            "clocks": [{"key": k, "en": en, "it": it, "score": res[k]["score"], "state": res[k]["state"],
                        "state_it": res[k]["state_it"], "cls": res[k]["cls"]}
                       for k, en, it, *_ in CLOCKS if k in res],
            "desk": res.get("desk")}


# ══════════════════════════════════════════════════════════════════════════════
# 2026-11-30 — orologi anche per Brent, gas naturale, oro e argento.
# Stessa logica del WTI: Intraday = bias 1H/4H della pagina /analysis; Swing = Elliott 4H del
# motore + Futures Flow CME; Ciclo = Elliott Daily (peso 2) + COT CFTC; quarto orologio specifico:
#   Brent       → bilancio del greggio USA (lettura EIA del desk)
#   Gas         → stoccaggi EIA (variazione vs media 5 anni e livello vs media 5 anni)
#   Oro/argento → macro: dollaro (Elliott Daily DXY, inverso) e rendimento USA 10 anni (inverso);
#                 per l'argento anche il rame (domanda industriale)
# ══════════════════════════════════════════════════════════════════════════════
MARKET_CFG = {
    "brent-crude-oil": {"ews": "UKOIL", "flow": "bz", "cot": "brent", "name": ("Brent", "Brent"),
                        "fund": ("US crude balance", "Bilancio greggio USA", "EIA week", "settimana EIA")},
    "natural-gas": {"ews": "NGAS", "flow": "ng", "cot": "natgas", "name": ("Natural gas", "Gas naturale"),
                    "fund": ("Storage", "Stoccaggi", "EIA week", "settimana EIA")},
    "gold": {"ews": "GOLD", "flow": "gc", "cot": "gold", "name": ("Gold", "Oro"),
             "fund": ("Macro", "Macro", "dollar · yields", "dollaro · rendimenti")},
    "silver": {"ews": "SILVER", "flow": "si", "cot": "silver", "name": ("Silver", "Argento"),
               "fund": ("Macro", "Macro", "dollar · yields · copper", "dollaro · rendimenti · rame")},
}


def _flow_factors(futures_flow, key, day=None):
    p = None
    for x in (futures_flow or {}).get("products", []):
        if x.get("key") == key:
            p = x
    out = []
    if not p:
        return out
    stc = p.get("structure")
    # la curva conta solo per il greggio: per oro e argento il contango è il costo di carry (normale),
    # per il gas la forma della curva è soprattutto stagionale (inverno vs primavera)
    if key in ("cl", "bz") and stc in ("backwardation", "contango"):
        out.append((1 if stc == "backwardation" else -1,
                    f"Futures curve in {stc}", f"Curva dei futures in {stc}", 1))
    oi, pc = p.get("oi_chg"), p.get("price_chg")
    if _flow_denied(day, pc):
        out.append((0, *_denied_txt(day), 1))
    elif oi is not None and pc is not None and pc != 0:
        if oi > 0:
            out.append((1 if pc > 0 else -1,
                        f"Open interest up with price {'up' if pc > 0 else 'down'}: new {'longs' if pc > 0 else 'shorts'}",
                        f"Open interest in aumento con prezzo {'in rialzo' if pc > 0 else 'in calo'}: nuovi {'acquisti' if pc > 0 else 'venditori'}", 1))
        else:
            out.append((0, "Open interest falling: position closing, no new conviction",
                        "Open interest in calo: chiusure di posizioni, nessuna nuova convinzione", 1))
    return out


def _cot_factors(cot, key):
    m = None
    for x in (cot or {}).get("markets", []):
        if x.get("key") == key:
            m = x
    out = []
    if not m:
        return out
    c4 = m.get("chg4")
    if c4 is not None:
        out.append((1 if c4 > 0 else -1 if c4 < 0 else 0,
                    f"Managed money {'adding' if c4 > 0 else 'cutting'} net longs over 4 weeks ({c4:+,.0f})",
                    f"Managed money {'aumenta' if c4 > 0 else 'riduce'} i long netti in 4 settimane ({c4:+,.0f})", 1))
    ci = m.get("cot_index")
    if ci is not None:
        if ci <= 20:
            out.append((1, f"COT index {ci:.0f}: speculators near most short in 3 years (contrarian support)",
                        f"COT index {ci:.0f}: speculatori vicini al massimo short in 3 anni (supporto contrarian)", 1))
        elif ci >= 80:
            out.append((-1, f"COT index {ci:.0f}: crowded long (contrarian risk)",
                        f"COT index {ci:.0f}: long affollati (rischio contrarian)", 1))
        else:
            out.append((0, f"COT index {ci:.0f}: positioning not extreme", f"COT index {ci:.0f}: posizionamento non estremo", 1))
    return out


def _bias_factor(d, en, it, sign=1):
    """Direzione del bias tecnico di un altro mercato come fattore (sign=-1 se inverso)."""
    b = (d or {}).get("bias") or {}
    dr = b.get("direction")
    if dr not in ("bullish", "bearish", "neutral"):
        return None
    v = {"bullish": 1, "bearish": -1, "neutral": 0}[dr] * sign
    w_en = {"bullish": "rising", "bearish": "falling", "neutral": "flat"}[dr]
    w_it = {"bullish": "in rialzo", "bearish": "in calo", "neutral": "laterale"}[dr]
    return (v, f"{en} {w_en}", f"{it} {w_it}", 1)


def _tnx_factor():
    """Rendimento USA 10 anni (^TNX, giornaliero): in salita = −1 per i metalli, in calo = +1.
    Salita = chiusura sopra la media 20 giorni e +0.05 punti in 20 giorni (calo: il contrario)."""
    try:
        import yfinance as yf
        df = yf.download("^TNX", interval="1d", period="6mo", progress=False, auto_adjust=True)
        c = df["Close"]
        if hasattr(c, "columns"):
            c = c.iloc[:, 0]
        c = c.dropna()
        if len(c) < 25:
            return None
        last, sma, ch = float(c.iloc[-1]), float(c.tail(20).mean()), float(c.iloc[-1] - c.iloc[-21])
        if last > sma and ch >= 0.05:
            v, en, it = -1, "rising", "in salita"
        elif last < sma and ch <= -0.05:
            v, en, it = 1, "falling", "in calo"
        else:
            v, en, it = 0, "flat", "laterale"
        return (v, f"US 10-year yield {en} ({last:.2f}%, {ch:+.2f} pt in 20 days) — inverse for metals",
                f"Rendimento USA 10 anni {it} ({last:.2f}%, {ch:+.2f} punti in 20 giorni) — inverso per i metalli", 1)
    except Exception as e:  # noqa: BLE001
        print(f"  ! clocks: US 10Y: {e}")
        return None


def _page_ew_factor(ew, live):
    """Fattore Elliott 4H dal conteggio della pagina /analysis: verso dedotto dall'invalidazione
    (sotto il prezzo = rialzista, sopra = ribassista); peso dimezzato se l'onda è terminale (5 / C)."""
    if ew and ew.get("dir") == "neutral":
        return (0, "Elliott 4H: no directional count", "Elliott 4H: nessun conteggio direzionale", 1)
    if not ew or ew.get("invalidation") is None or live is None:
        return None
    inv, live = float(ew["invalidation"]), float(live)
    if inv == live:
        return None
    sgn = 1 if inv < live else -1
    desc = str(ew.get("desc") or "")
    wave = str(ew.get("wave") or "?")
    term = bool(re.search(r"final|completion|terminal", desc, re.I)) or wave in ("5", "C", "⑤", "🅒", "Ⓒ", "Ⓔ", "E")
    if ew.get("engine") == "ews":
        term = bool(ew.get("terminal"))
    w = 0.5 if term else 1.0
    lab = re.split(r"\s+[—-]\s+", desc)[0].replace("Wave ", "").strip() or wave
    inv_txt = f"{inv:,.{max(0, min(5, len(str(ew['invalidation']).split('.')[-1]) if '.' in str(ew['invalidation']) else 0))}f}"
    t_en, t_it = (" (terminal wave)", " (onda terminale)") if term else ("", "")
    en = f"Elliott 4H: wave {lab} {'up' if sgn > 0 else 'down'}{t_en}, invalidation {inv_txt}"
    it = f"Elliott 4H: onda {lab} {'al rialzo' if sgn > 0 else 'al ribasso'}{t_it}, invalidazione {inv_txt}"
    return (sgn * w, en, it, 1)


def compute_market(slug, d, futures_flow, cot, eia_rd=None, eia_rep=None, macro=None):
    """Orologi per uno dei mercati di MARKET_CFG. macro = {"tnx": d_^TNX, "copper": d_copper}."""
    cfg = MARKET_CFG[slug]
    out = {}
    b = (d or {}).get("bias") or {}
    if b.get("score") is not None:
        out["intraday"] = [_intraday(b)]
    # 2026-12-03: l'Elliott 4H dell'orologio "Swing" è lo STESSO conteggio della sezione "Struttura"
    # della pagina (d["elliott"], /ew-chart H4). Prima veniva da /ews-chart e sulla stessa pagina
    # comparivano due conteggi diversi (NG: "wave 3 up, inv 3.35" sopra, "wave C, inv 3.647" sotto).
    f4 = _page_ew_factor((d or {}).get("elliott"), (d or {}).get("live"))
    # niente conteggio sulla pagina (motore senza onda valida) = niente Elliott 4H neanche qui
    out["swing"] = [f4] + _flow_factors(futures_flow, cfg["flow"], (d or {}).get("change_pct_day"))
    cy = []
    efd = _ew_factor(_ews("D1", cfg["ews"]), "Daily", "Daily")
    if efd:
        cy.append((efd[0] * 2, efd[1], efd[2], 2))
    out["cycle"] = cy + _cot_factors(cot, cfg["cot"])
    fu = []
    if slug == "brent-crude-oil":
        if eia_rd and eia_rd.get("score") is not None:
            s_ = int(eia_rd["score"])
            fu.append((max(-2, min(2, s_)), f"EIA US crude balance, desk read: {eia_rd['bias'][1]} (score {s_:+d})",
                       f"Bilancio del greggio USA (EIA), lettura del desk: {eia_rd['bias'][1]} (punteggio {s_:+d})", 2))
    elif slug == "natural-gas":
        ng = ((eia_rep or {}).get("stats") or {}).get("natgas") or {}
        if ng.get("change") is not None and ng.get("change_5y_avg") is not None:
            dg = ng["change"] - ng["change_5y_avg"]
            fu.append((1 if dg <= -10 else -1 if dg >= 10 else 0,
                       f"EIA storage {ng['change']:+.0f} Bcf vs 5-year average {ng['change_5y_avg']:+.0f} Bcf "
                       f"(week to {ng.get('period', '')})",
                       f"Stoccaggi EIA {ng['change']:+.0f} Bcf contro media 5 anni {ng['change_5y_avg']:+.0f} Bcf "
                       f"(settimana al {ng.get('period', '')})", 1))
        if ng.get("vs_5y_pct") is not None:
            pc = float(ng["vs_5y_pct"])
            fu.append((1 if pc <= -3 else -1 if pc >= 3 else 0,
                       f"Storage level {pc:+.1f}% vs 5-year average",
                       f"Livello degli stoccaggi {pc:+.1f}% rispetto alla media 5 anni", 1))
    else:   # oro, argento
        fdx = _ew_factor(_ews("D1", "DXY"), "Daily", "Daily")
        if fdx:
            fu.append((-fdx[0], fdx[1].replace("Elliott Daily", "US dollar (Elliott Daily)") + " — inverse for metals",
                       fdx[2].replace("Elliott Daily", "Dollaro USA (Elliott Daily)") + " — inverso per i metalli", 1))
        ftn = (macro or {}).get("tnx_factor")
        if ftn:
            fu.append(ftn)
        if slug == "silver":
            fcu = _bias_factor((macro or {}).get("copper"), "Copper (industrial demand)", "Rame (domanda industriale)")
            if fcu:
                fu.append(fcu)
    out["fund"] = fu

    res = {"fund_label": cfg["fund"]}
    for key, *_ in CLOCKS:
        if key not in out:
            continue
        v, fs = _score(out[key])
        if v is None:
            continue
        en, it, cls = _state(v)
        res[key] = {"score": v, "state": en, "state_it": it, "cls": cls,
                    "factors": [{"pts": f[0], "en": f[1], "it": f[2]} for f in fs], "src": []}
    res["desk"] = desk_read(res)
    return res


def render_market(slug, res, L, esc, with_css=True):
    n_en, n_it = MARKET_CFG[slug]["name"]
    return render(res, L, esc, (f"{n_en} — what the market is saying now", f"{n_it} — cosa dice il mercato ora"), with_css)
