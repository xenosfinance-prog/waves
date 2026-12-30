#!/usr/bin/env python3
"""
gen_gamma.py — XenosFinance Gamma Monitor (2026-12-01)

Gamma dei dealer (GEX) su S&P 500 e Nasdaq 100, da catene di opzioni reali:
  S&P 500     = opzioni SPX + SPY (SPY riportato in punti indice)
  Nasdaq 100  = opzioni NDX + QQQ (QQQ riportato in punti indice; su NDX Yahoo ha poche quotazioni valide)

Metodo (tutto calcolato qui, nessun numero esterno o inventato):
  1. Forward per scadenza dalla parità put-call (strike dove |C−P| è minimo), come nel metodo VIX del CBOE.
  2. Volatilità implicita propria da Black-76 sul prezzo medio bid/ask, usando l'opzione OTM di ogni strike
     (la IV di Yahoo è spesso inutilizzabile); strike senza quotazione = interpolazione tra strike quotati.
  3. Gamma per contratto, dollar gamma per movimento dell'1%: Γ · OI · 100 · S² · 1%.
     Convenzione standard: dealer lunghi le call (+) e corti le put (−).
  4. Profilo: GEX totale ricalcolato a prezzi ipotetici (−8%…+8%, volatilità per strike invariata);
     Zero Gamma = dove il profilo cambia segno, il più vicino al prezzo.
  5. Call wall / put wall = strike (raggruppati) con il gamma call / put più grande entro ±10%.
Qualità: si usano solo i contratti con IV da quotazioni reali; la pagina mostra la copertura dell'open interest.
Se la copertura scende sotto il 60%, quel mercato non viene aggiornato (resta l'ultimo dato buono).

Output: gamma/index.html (/gamma/), gamma/latest.json (bot), gamma/history.json (storico), sitemap.
Eseguito da .github/workflows/gamma.yml (giorni feriali, sessione USA).
"""

import json
import math
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import gen_analysis_pages as G  # noqa: E402
import page_i18n as PI  # noqa: E402

SITE = "https://xenosfinance.com"
OUT_DIR = os.path.join(ROOT, "gamma")
NY = ZoneInfo("America/New_York")
L = PI.L
MIN_T = 0.5 / 24 / 365          # 30 minuti: pavimento per le 0DTE (gamma non esplode)
GRID = np.round(np.arange(-0.08, 0.0801, 0.001), 4)
MIN_COVERAGE = 0.60
NEAR_DAYS = 35            # scadenze usate per call/put wall e grafico per strike
# 2026-12-01: in pagina solo l'S&P 500 (allineato con fonti indipendenti). Il Nasdaq 100 viene calcolato
# ma salvato a parte (gamma/shadow_ndx.json) per il confronto, finché non torna con le altre fonti.
PUBLIC = ("spx",)

MARKETS = {
    "spx": {"name": ("S&P 500", "S&P 500"), "index": "^SPX", "etf": "SPY", "bucket": 25, "dec": 0,
            "roots_am": ("SPX",), "short": "SPX"},
    "ndx": {"name": ("Nasdaq 100", "Nasdaq 100"), "index": "^NDX", "etf": "QQQ", "bucket": 100, "dec": 0,
            "roots_am": ("NDX",), "short": "NDX"},
    # 2026-12-04: mercati con catene di opzioni liquide su Yahoo (solo ETF/azione, livelli nel loro prezzo).
    # Vanno in pagina SOLO dopo QUALITY_RUNS corse consecutive che superano i controlli di qualità (vedi _quality).
    "gld":  {"name": ("Gold", "Oro"), "index": None, "etf": "GLD", "bucket": None, "dec": 2,
             "roots_am": (), "short": "GLD", "ref": ("GC=F", "gold futures", "future oro"), "volx": "^GVZ"},
    "uso":  {"name": ("WTI Oil", "Petrolio WTI"), "index": None, "etf": "USO", "bucket": None, "dec": 2,
             "roots_am": (), "short": "USO", "ref": ("CL=F", "WTI futures", "future WTI"), "volx": "^OVX"},
    # 2026-12-06: indici al posto delle singole azioni (Nvidia, Apple, Tesla tolte), più argento, Brent e gas.
    # Russell 2000 e Dow: catena dell'ETF (IWM, DIA) riportata in punti indice con il rapporto dei prezzi live
    # (su Yahoo le catene di ^RUT e ^DJX hanno troppe poche quotazioni valide). Stessi controlli di qualità.
    "rut":  {"name": ("Russell 2000", "Russell 2000"), "index": None, "etf": "IWM", "px_index": "^RUT", "bucket": 10,
             "dec": 0, "roots_am": (), "short": "RUT"},
    "dji":  {"name": ("Dow Jones", "Dow Jones"), "index": None, "etf": "DIA", "px_index": "^DJI", "bucket": 250,
             "dec": 0, "roots_am": (), "short": "DJI"},
    "slv":  {"name": ("Silver", "Argento"), "index": None, "etf": "SLV", "bucket": None, "dec": 2,
             "roots_am": (), "short": "SLV", "ref": ("SI=F", "silver futures", "future argento"), "volx": "^VXSLV"},
    "bno":  {"name": ("Brent Oil", "Petrolio Brent"), "index": None, "etf": "BNO", "bucket": None, "dec": 2,
             "roots_am": (), "short": "BNO", "ref": ("BZ=F", "Brent futures", "future Brent")},
    "ung":  {"name": ("Natural Gas", "Gas naturale"), "index": None, "etf": "UNG", "bucket": None, "dec": 2,
             "roots_am": (), "short": "UNG", "ref": ("NG=F", "natural gas futures", "future gas naturale")},
}
_ORDER = ("spx", "ndx", "rut", "dji", "gld", "slv", "uso", "bno", "ung")
MARKETS = {k: MARKETS[k] for k in _ORDER}
CUR_DEC = 0                 # decimali del mercato in corso di rendering

# Controlli di qualità per i mercati nuovi (l'S&P 500 resta sempre pubblico come prima)
NEVER_AUTO = ("ndx",)       # Nasdaq 100: escluso a mano (non allineato con fonti indipendenti), mai promosso da solo
QUALITY_RUNS = 3            # corse consecutive buone prima di andare in pagina
Q_MIN_COVERAGE = 0.80
Q_MIN_CONTRACTS = 1500
Q_MIN_OI = 300_000
Q_MAX_ZERO_JUMP = 0.03      # zero gamma che salta più del 3% del prezzo tra due corse con prezzo fermo (<1%) = instabile


def _auto_bucket(S):
    step = S * 0.005
    for b in (0.5, 1, 2, 2.5, 5, 10, 25, 50, 100):
        if b >= step:
            return b
    return 100


# ───────────────────────────── matematica ─────────────────────────────

def _ncdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))


def _npdf(x):
    return np.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def b76(F, K, T, r, sig, is_call):
    s = sig * np.sqrt(T)
    d1 = (np.log(F / K) + 0.5 * s * s) / s
    d2 = d1 - s
    df = np.exp(-r * T)
    c = df * (F * _ncdf(d1) - K * _ncdf(d2))
    p = df * (K * _ncdf(-d2) - F * _ncdf(-d1))
    return np.where(is_call, c, p)


def implied_vol(price, F, K, T, r, is_call):
    """IV Black-76 per bisezione vettoriale; NaN se il prezzo non è sopra il valore intrinseco scontato."""
    df = np.exp(-r * T)
    intr = np.where(is_call, np.maximum(F - K, 0), np.maximum(K - F, 0)) * df
    ok = price > intr + 1e-6
    lo, hi = np.full(price.shape, 0.005), np.full(price.shape, 5.0)
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        v = b76(F, K, T, r, mid, is_call)
        up = v > price
        hi = np.where(up, mid, hi)
        lo = np.where(up, lo, mid)
    iv = 0.5 * (lo + hi)
    bad = (~ok) | (iv < 0.0055) | (iv > 4.95)
    return np.where(bad, np.nan, iv)


def dollar_gamma(S, F, K, T, r, sig, oi):
    """Dollar gamma per 1% del sottostante: Γ_S · OI · 100 · S² · 0.01, con Γ_S da Black-76 sul forward."""
    s = sig * np.sqrt(T)
    d1 = (np.log(F / K) + 0.5 * s * s) / s
    gam = np.exp(-r * T) * _npdf(d1) * F / (S * S * s)
    return gam * oi * 100.0 * S * S * 0.01


# ───────────────────────────── dati ─────────────────────────────

def _expiry_dt(sym, exp, am_roots):
    """Scadenza: 09:30 NY per le opzioni AM (SPX/NDX mensili), altrimenti 16:00 NY."""
    root = "".join(ch for ch in sym if ch.isalpha())[:-1] if sym else ""
    hh, mm = (9, 30) if root in am_roots else (16, 0)
    d = datetime.strptime(exp, "%Y-%m-%d")
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=NY)


def load_chain(ticker, am_roots, now, r):
    """Catena completa da Yahoo → righe con IV propria. Ritorna (S, righe, statistiche)."""
    import yfinance as yf
    tk = yf.Ticker(ticker)
    exps = tk.options
    rows, S = [], None
    stats = {"contracts": 0, "oi": 0, "oi_used": 0, "expiries": 0, "quote_time": None}
    for exp in exps:
        try:
            ch = tk.option_chain(exp)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {ticker} {exp}: {e}")
            continue
        und = getattr(ch, "underlying", None) or {}
        if S is None and und.get("regularMarketPrice"):
            S = float(und["regularMarketPrice"])
            if und.get("regularMarketTime"):
                stats["quote_time"] = int(und["regularMarketTime"])
        recs = []
        for df_, is_call in ((ch.calls, True), (ch.puts, False)):
            for x in df_.itertuples(index=False):
                oi = float(x.openInterest) if x.openInterest == x.openInterest else 0.0
                bid = float(x.bid) if x.bid == x.bid else 0.0
                ask = float(x.ask) if x.ask == x.ask else 0.0
                recs.append((x.contractSymbol, float(x.strike), is_call, oi, bid, ask,
                             float(x.impliedVolatility) if x.impliedVolatility == x.impliedVolatility else float("nan")))
        if not recs:
            continue
        T = (_expiry_dt(recs[0][0], exp, am_roots) - now).total_seconds() / (365 * 86400)
        if T <= 0:
            # 2026-12-19: scadenza già passata (es. dopo le 16:00 NY del giorno di scadenza): fuori anche dal totale
            # di contratti e OI, altrimenti la copertura crolla (71-78% venerdì 18/12 dopo la scadenza trimestrale)
            # e i mercati spariscono dalla pagina per un falso "coverage" sotto soglia
            continue
        stats["contracts"] += len(recs)
        stats["oi"] += sum(rr[3] for rr in recs)
        T = max(T, MIN_T)
        stats["expiries"] += 1
        rows.append((exp, T, recs))
    if S is None:
        raise ValueError(f"{ticker}: no underlying price")
    out = []
    for exp, T, recs in rows:
        by_k = {}
        for sym, K, is_call, oi, bid, ask, yiv in recs:
            mid = 0.5 * (bid + ask) if bid > 0 and ask >= bid and (ask - bid) <= max(0.5 * (bid + ask), 0.05) else None
            by_k.setdefault(K, {})["c" if is_call else "p"] = (oi, mid, yiv)
        # forward dalla parità put-call
        par = [(abs(v["c"][1] - v["p"][1]), K, v["c"][1] - v["p"][1]) for K, v in by_k.items()
               if "c" in v and "p" in v and v["c"][1] is not None and v["p"][1] is not None]
        F = min(par)[1] + math.exp(r * T) * min(par)[2] if par else S * math.exp(r * T)
        if not (0.8 * S < F < 1.25 * S):
            F = S * math.exp(r * T)
        Ks = np.array(sorted(by_k))
        # IV per strike dall'opzione OTM (riserva: ITM), poi interpolazione sugli strike quotati
        px, isc = [], []
        for K in Ks:
            v = by_k[K]
            first, second = ("c", "p") if K >= F else ("p", "c")
            m = v.get(first, (0, None, 0))[1]
            side = first
            if m is None:
                m, side = v.get(second, (0, None, 0))[1], second
            px.append(np.nan if m is None else m)
            isc.append(side == "c")
        px, isc = np.array(px, float), np.array(isc, bool)
        iv = np.full(len(Ks), np.nan)
        okp = ~np.isnan(px)
        if okp.any():
            iv[okp] = implied_vol(px[okp], F, Ks[okp], T, r, isc[okp])
        # 2026-12-01: IV anomale (es. 130% su un ITM profondo con spread largo) → scartate e interpolate
        if (~np.isnan(iv)).sum() >= 5:
            med = float(np.nanmedian(iv))
            iv[(iv > 3 * med) | (iv < med / 3)] = np.nan
        good = ~np.isnan(iv)
        src = np.where(good, "q", "")
        if good.sum() >= 2:
            lo_k, hi_k = Ks[good].min(), Ks[good].max()
            inside = (~good) & (Ks > lo_k) & (Ks < hi_k)
            iv[inside] = np.interp(Ks[inside], Ks[good], iv[good])
            src = np.where(inside, "i", src)
        for j, K in enumerate(Ks):
            if np.isnan(iv[j]):
                continue
            for side in ("c", "p"):
                if side in by_k[K] and by_k[K][side][0] > 0:
                    out.append((exp, T, F, float(K), side == "c", by_k[K][side][0], float(iv[j])))
    stats["oi_used"] = sum(x[5] for x in out)
    return S, out, stats


# ───────────────────────────── calcolo ─────────────────────────────

class DataUnavailable(ValueError):
    """2026-12-29: la fonte (Yahoo) non ha dato il prezzo/catena — guasto della fonte, non dato di cattiva qualità."""


def analyse(key, cfg, now, r):
    legs = []
    S_idx = None
    for tick in [t for t in (cfg["index"], cfg["etf"]) if t]:
        try:
            S, rows, st = load_chain(tick, cfg["roots_am"], now, r)
            print(f"  {tick}: S {S:.2f}, {st['contracts']} contracts, {st['expiries']} expiries, "
                  f"OI {st['oi']:,.0f}, used {st['oi_used']:,.0f}")
            legs.append((tick, S, rows, st))
            if tick == (cfg["index"] or cfg["etf"]):
                S_idx = S
        except Exception as e:  # noqa: BLE001
            print(f"  ! {tick}: {e}")
    if cfg.get("px_index") and legs:
        # indice senza catena utilizzabile: prezzo dell'indice, strike dell'ETF scalati in punti indice
        import yfinance as yf
        S_idx = float(yf.Ticker(cfg["px_index"]).fast_info["last_price"])
    if S_idx is None or not legs:
        raise DataUnavailable("index price unavailable")
    oi_tot = sum(st["oi"] for *_, st in legs)
    oi_used = sum(st["oi_used"] for *_, st in legs)
    cov = oi_used / oi_tot if oi_tot else 0
    if cov < MIN_COVERAGE:
        raise ValueError(f"coverage {cov:.0%} below {MIN_COVERAGE:.0%}")
    # tutto in punti indice: per gli ETF strike e forward scalati con il rapporto dei prezzi
    T_, F_, K_, C_, OI_, IV_, S_, X_ = [], [], [], [], [], [], [], []
    for tick, S, rows, st in legs:
        k = S_idx / S
        for exp, T, F, K, is_c, oi, iv in rows:
            T_.append(T); F_.append(F * k); K_.append(K * k); C_.append(is_c)
            OI_.append(oi); IV_.append(iv); S_.append(S); X_.append(k)
    T_, F_, K_, C_, OI_, IV_, S_, X_ = (np.array(a) for a in (T_, F_, K_, C_, OI_, IV_, S_, X_))
    # dollar gamma con lo spot di ogni sottostante (in $ è indipendente dalla scala)
    sign = np.where(C_, 1.0, -1.0)
    g_now = dollar_gamma(S_, F_ / X_, K_ / X_, T_, r, IV_, OI_) * sign
    total = float(g_now.sum())
    # profilo
    prof = []
    for x in GRID:
        g = dollar_gamma(S_ * (1 + x), F_ / X_ * (1 + x), K_ / X_, T_, r, IV_, OI_) * sign
        prof.append(float(g.sum()))
    prof = np.array(prof)
    zero = None
    cross = [i for i in range(len(GRID) - 1) if prof[i] == 0 or (prof[i] < 0) != (prof[i + 1] < 0)]
    if cross:
        i = min(cross, key=lambda j: abs(GRID[j]))
        x0 = GRID[i] - prof[i] * (GRID[i + 1] - GRID[i]) / (prof[i + 1] - prof[i])
        zero = S_idx * (1 + x0)
    # per strike (raggruppati)
    bw = cfg["bucket"] or _auto_bucket(S_idx)
    bk = np.round(K_ / bw) * bw
    # 2026-12-01: walls e grafico per strike solo sulle scadenze entro NEAR_DAYS (il gamma che i dealer coprono
    # adesso): con tutte le scadenze vinceva lo strike 8000 di SPX (+9%) per l'OI di marzo 2027 e dei LEAPS
    near = (np.abs(bk / S_idx - 1) <= 0.10) & (T_ <= NEAR_DAYS / 365)
    by = {}
    for b, g, c in zip(bk[near], g_now[near], C_[near]):
        e = by.setdefault(float(b), [0.0, 0.0])
        e[0 if c else 1] += g
    strikes = sorted(by)
    call_wall, put_wall = _walls(by, S_idx)
    magnet = max(strikes, key=lambda s: abs(by[s][0] + by[s][1])) if strikes else None
    # 0DTE: quota del gamma lordo sulle scadenze di oggi
    gross = np.abs(g_now)
    zdte = float(gross[T_ <= 1.0 / 365].sum() / gross.sum()) if gross.sum() else 0
    # movimento giornaliero implicito: IV ATM della scadenza più vicina a 30 giorni (come VIX/VXN), divisa per √252.
    # 2026-12-01: con la prima scadenza ≥ 1 giorno, prima dell'apertura gli spread larghi gonfiavano la IV (NDX 34%)
    em = None
    if len(T_):
        t0 = T_[np.argmin(np.abs(T_ - 30 / 365))]
        sel = (T_ == t0) & (np.abs(K_ / S_idx - 1) <= 0.02)
        if sel.any():
            atm_iv = float(np.median(IV_[sel]))
            em = {"iv": atm_iv, "pts": S_idx * atm_iv / math.sqrt(252), "days": round(float(t0) * 365)}
    profile = [{"x": float(x), "px": S_idx * (1 + float(x)), "gex": float(v)} for x, v in zip(GRID, prof)]
    return {"key": key, "dec": cfg.get("dec", 0), "bucket": bw, "spot": S_idx, "zero": zero, "total": total, "call_wall": call_wall, "put_wall": put_wall,
            "magnet": magnet, "zdte": zdte, "em": em, "coverage": cov,
            "contracts": int(sum(st["contracts"] for *_, st in legs)),
            "oi": oi_tot, "legs": [{"ticker": t, "spot": S, "contracts": st["contracts"], "expiries": st["expiries"],
                                    "oi": st["oi"], "oi_used": st["oi_used"]} for t, S, _, st in legs],
            "quote_time": max((st["quote_time"] or 0) for *_, st in legs) or None,
            "strikes": [{"k": s, "call": by[s][0], "put": by[s][1]} for s in strikes], "profile": profile}


def _walls(by, spot):
    """2026-12-10: call wall = strike con più gamma call SOPRA lo spot, put wall = strike con più gamma put SOTTO.
    Prima il massimo era cercato su tutti gli strike: GLD 9/12 call wall 350 con spot 352.71 ("resistenza" -0.8%),
    Dow put wall 51,000 sopra lo spot 50,735 — mentre la pagina dice "gli strike con più gamma sopra e sotto".
    by: {strike: [gamma call, gamma put (negativo)]}"""
    up = [s for s in by if s >= spot and by[s][0] > 0]
    dn = [s for s in by if s <= spot and by[s][1] < 0]
    cw = max(up, key=lambda s: by[s][0]) if up else None
    pw = min(dn, key=lambda s: by[s][1]) if dn else None
    return cw, pw


def regime(m):
    if m["zero"] is None:
        return ("pos" if m["total"] > 0 else "neg")
    d = (m["spot"] / m["zero"] - 1)
    if abs(d) < 0.003:
        return "flip"
    return "pos" if d > 0 else "neg"


REG = {"pos": ("Positive gamma", "Gamma positivo", "up"),
       "neg": ("Negative gamma", "Gamma negativo", "dn"),
       "flip": ("At the zero gamma", "Sulla Zero Gamma", "")}


def bn(v):
    # 2026-12-04: ETF e azioni hanno gamma in milioni: "+0.00B" sarebbe un dato sbagliato a vista
    return f"{v / 1e9:+.2f}B" if abs(v) >= 1e9 else f"{v / 1e6:+.0f}M"


def desk(m, name):
    f = lambda v: f"{v:,.{CUR_DEC}f}"  # noqa: E731
    rg = regime(m)
    en, it = [], []
    if m["zero"] is not None:
        # 2026-12-07: stessa percentuale della tabella (zero rispetto allo spot): prima Russell 2000 dava
        # "+4.9% from spot" in tabella e "4.7% below the zero gamma" qui
        d = -(m["zero"] / m["spot"] - 1) * 100
        if abs(d) < 0.05:
            en.append(f"{name[0]} at {f(m['spot'])}, right on the zero gamma ({f(m['zero'])}).")
            it.append(f"{name[1]} a {f(m['spot'])}, proprio sulla Zero Gamma ({f(m['zero'])}).")
        else:
            en.append(f"{name[0]} at {f(m['spot'])}, {abs(d):.1f}% {'above' if d > 0 else 'below'} the zero gamma "
                      f"({f(m['zero'])}).")
            it.append(f"{name[1]} a {f(m['spot'])}, {abs(d):.1f}% {'sopra' if d > 0 else 'sotto'} la Zero Gamma "
                      f"({f(m['zero'])}).")
    else:
        # 2026-12-07: senza Zero Gamma entro ±8% (es. argento) il testo partiva da "Positive gamma:" senza prezzo
        en.append(f"{name[0]} at {f(m['spot'])}, no zero gamma within ±8%: dealer gamma has the same sign across the range.")
        it.append(f"{name[1]} a {f(m['spot'])}, nessuna Zero Gamma entro ±8%: il gamma dei dealer ha lo stesso segno su tutto l'intervallo.")
    if rg == "pos":
        en.append("Positive gamma: dealer hedging works against the move (they sell rallies and buy dips), so swings "
                  "tend to be damped and price gravitates toward the large strikes.")
        it.append("Gamma positivo: le coperture dei dealer vanno contro il movimento (vendono i rialzi e comprano i "
                  "ribassi), quindi le oscillazioni tendono a smorzarsi e il prezzo gravita verso gli strike più carichi.")
    elif rg == "neg":
        en.append("Negative gamma: dealers hedge in the direction of the move, so moves can extend and intraday "
                  "ranges widen — in both directions.")
        it.append("Gamma negativo: i dealer si coprono nella direzione del movimento, quindi i movimenti possono "
                  "allungarsi e i range intraday allargarsi — in entrambe le direzioni.")
    else:
        en.append("Price is sitting on the zero gamma: a transition zone where the volatility regime can switch.")
        it.append("Il prezzo è sulla Zero Gamma: zona di transizione dove il regime di volatilità può cambiare.")
    if m["call_wall"] and m["call_wall"] == m["put_wall"]:
        en.append(f"{f(m['call_wall'])} carries both the largest call and the largest put gamma: a pin strike that "
                  "tends to attract price rather than a separate resistance and support.")
        it.append(f"{f(m['call_wall'])} concentra sia il gamma call sia il gamma put più grandi: uno strike di pin che "
                  "tende ad attirare il prezzo, non una resistenza e un supporto separati.")
    elif m["call_wall"] and m["put_wall"]:
        en.append(f"Call wall {f(m['call_wall'])}, put wall {f(m['put_wall'])}: the strikes with the most gamma above "
                  "and below, often resistance and support.")
        it.append(f"Call wall {f(m['call_wall'])}, put wall {f(m['put_wall'])}: gli strike con più gamma sopra e "
                  "sotto, spesso resistenza e supporto.")
    if m["em"]:
        # 2026-12-07: per gli ETF (GLD, SLV, USO…) il movimento è in dollari, non in punti
        _cfg = MARKETS.get(m.get("key"), {})
        _pts = _cfg.get("index") or _cfg.get("px_index")
        en.append(f"Options imply a daily move of about ±{'' if _pts else '$'}{f(m['em']['pts'])}{' points' if _pts else ''} "
                  f"(30-day ATM IV {m['em']['iv'] * 100:.1f}%).")
        it.append(f"Le opzioni implicano un movimento giornaliero di circa ±{'' if _pts else '$'}{f(m['em']['pts'])}{' punti' if _pts else ''} "
                  f"(IV ATM a 30 giorni {m['em']['iv'] * 100:.1f}%).")
    if m["zdte"] >= 0.25:
        en.append(f"0DTE options carry {m['zdte'] * 100:.0f}% of the gross gamma: levels can shift during the session.")
        it.append(f"Le opzioni 0DTE pesano il {m['zdte'] * 100:.0f}% del gamma lordo: i livelli possono spostarsi "
                  "durante la sessione.")
    return " ".join(en), " ".join(it)


# ───────────────────────────── grafici ─────────────────────────────

def svg_strikes(m, w=900, h=260):
    st = [s for s in m["strikes"] if abs(s["k"] / m["spot"] - 1) <= 0.06]
    if not st:
        return ""
    ks = [s["k"] for s in st]
    vmax = max(max(abs(s["call"]), abs(s["put"])) for s in st) or 1
    x0, x1 = min(ks), max(ks)
    sx = lambda k: 40 + (k - x0) / ((x1 - x0) or 1) * (w - 80)  # noqa: E731
    mid = h / 2
    bw = max(2.0, (w - 80) / len(st) * 0.7)
    out = [f'<line x1="30" y1="{mid}" x2="{w - 30}" y2="{mid}" stroke="#355281"/>']
    for s in st:
        x = sx(s["k"])
        hc = abs(s["call"]) / vmax * (mid - 22)
        hp = abs(s["put"]) / vmax * (mid - 22)
        out.append(f'<rect x="{x - bw / 2:.1f}" y="{mid - hc:.1f}" width="{bw:.1f}" height="{hc:.1f}" fill="#34d399" opacity=".75"/>')
        out.append(f'<rect x="{x - bw / 2:.1f}" y="{mid:.1f}" width="{bw:.1f}" height="{hp:.1f}" fill="#f87171" opacity=".75"/>')

    def vline(v, col, lab, y):
        if v is None or not (x0 <= v <= x1):
            return
        x = sx(v)
        out.append(f'<line x1="{x:.1f}" y1="14" x2="{x:.1f}" y2="{h - 14}" stroke="{col}" stroke-width="1.4" '
                   f'stroke-dasharray="4 3"/>')
        out.append(f'<text x="{x + 4:.1f}" y="{y}" font-family="IBM Plex Mono,monospace" font-size="11" fill="{col}">'
                   f'{lab} {v:,.{CUR_DEC}f}</text>')
    vline(m["spot"], "#edf2f8", "Spot", 14)
    vline(m["zero"], "#facc15", "Zero γ", h - 6)
    for i, k in enumerate(ks):
        if i % max(1, len(ks) // 8) == 0:
            out.append(f'<text x="{sx(k):.1f}" y="{h - 20}" text-anchor="middle" font-family="IBM Plex Mono,monospace" '
                       f'font-size="9" fill="#8aa2bb">{k:,.{CUR_DEC}f}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Gamma by strike">'
            + "".join(out) + "</svg>")


def svg_profile(m, w=900, h=220):
    pr = m["profile"]
    xs, ys = [p["px"] for p in pr], [p["gex"] for p in pr]
    lo, hi = min(ys), max(ys)
    lo, hi = min(lo, 0), max(hi, 0)
    sp = (hi - lo) or 1
    sx = lambda v: 40 + (v - xs[0]) / (xs[-1] - xs[0]) * (w - 80)  # noqa: E731
    sy = lambda v: 14 + (hi - v) / sp * (h - 40)  # noqa: E731
    pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs, ys))
    out = [f'<line x1="40" y1="{sy(0):.1f}" x2="{w - 40}" y2="{sy(0):.1f}" stroke="#355281"/>',
           f'<polyline points="{pts}" fill="none" stroke="#3b82f6" stroke-width="2"/>']
    for v, col, lab, yy in ((m["spot"], "#edf2f8", "Spot", 12), (m["zero"], "#facc15", "Zero γ", h - 8)):
        if v is not None and xs[0] <= v <= xs[-1]:
            out.append(f'<line x1="{sx(v):.1f}" y1="10" x2="{sx(v):.1f}" y2="{h - 20}" stroke="{col}" stroke-width="1.3" '
                       f'stroke-dasharray="4 3"/><text x="{sx(v) + 4:.1f}" y="{yy}" font-family="IBM Plex Mono,monospace" '
                       f'font-size="11" fill="{col}">{lab} {v:,.{CUR_DEC}f}</text>')
    for p in (xs[0], xs[len(xs) // 4], xs[len(xs) // 2], xs[3 * len(xs) // 4], xs[-1]):
        out.append(f'<text x="{sx(p):.1f}" y="{h - 22}" text-anchor="middle" font-family="IBM Plex Mono,monospace" '
                   f'font-size="9" fill="#8aa2bb">{p:,.{CUR_DEC}f}</text>')
    # etichette della scala a destra (a sinistra si sovrapponevano ai prezzi dell'asse)
    out.append(f'<text x="44" y="{sy(hi) + 10:.1f}" font-family="IBM Plex Mono,monospace" '
               f'font-size="9" fill="#8aa2bb">{bn(hi)}</text><text x="{w - 44}" y="{sy(lo) - 16:.1f}" text-anchor="end" '
               f'font-family="IBM Plex Mono,monospace" font-size="9" fill="#8aa2bb">{bn(lo)}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Gamma profile">'
            + "".join(out) + "</svg>")


def svg_history(hist, w=900, h=150):
    if len(hist) < 3:
        return ""
    xs = list(range(len(hist)))
    sp_ = [x["spot"] for x in hist]
    zr = [x["zero"] for x in hist if x.get("zero")]
    allv = sp_ + zr
    lo, hi = min(allv), max(allv)
    rg = (hi - lo) or 1
    sx = lambda i: 40 + i / (len(hist) - 1) * (w - 80)  # noqa: E731
    sy = lambda v: 10 + (hi - v) / rg * (h - 34)  # noqa: E731
    p1 = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in zip(xs, sp_))
    p2 = " ".join(f"{sx(i):.1f},{sy(x['zero']):.1f}" for i, x in zip(xs, hist) if x.get("zero"))
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Spot vs zero gamma history">'
            f'<polyline points="{p1}" fill="none" stroke="#edf2f8" stroke-width="1.6"/>'
            f'<polyline points="{p2}" fill="none" stroke="#facc15" stroke-width="1.6" stroke-dasharray="5 3"/>'
            f'<text x="40" y="{h - 4}" font-family="IBM Plex Mono,monospace" font-size="9" fill="#8aa2bb">{hist[0]["date"]}</text>'
            f'<text x="{w - 40}" y="{h - 4}" text-anchor="end" font-family="IBM Plex Mono,monospace" font-size="9" '
            f'fill="#8aa2bb">{hist[-1]["date"]}</text></svg>')


# ───────────────────────────── pagina ─────────────────────────────

def panel(key, m, hist):
    esc = G.esc
    cfg = MARKETS[key]
    nm = cfg["name"]
    mono = 'style="font-family:var(--mono);font-size:10px;color:var(--muted)"'
    f = lambda v: "—" if v is None else f"{v:,.{CUR_DEC}f}"  # noqa: E731
    rg = regime(m)
    r_en, r_it, cls = REG[rg]
    b = [f'<div class="gpanel" id="g-{key}"{"" if key == "spx" else " hidden"}>']
    qt = ""
    if m.get("quote_time"):
        t = datetime.fromtimestamp(m["quote_time"], tz=timezone.utc).astimezone(NY)
        qt = L(f"quotes {t:%d %b %H:%M} New York", f"quotazioni {t.day} {PI.MONTHS_IT[t.month - 1][:3]} {t:%H:%M} New York")
    b.append(f'<div class="px">{L(nm[0], nm[1])} ({cfg["short"]}) <b>{f(m["spot"])}</b> <span {mono}>{qt}</span></div>')
    rf = m.get("ref")
    if rf and rf.get("ratio") and m.get("zero"):
        b.append(f'<p {mono}>' + L(
            f"Levels in {cfg['short']} price. With {rf['name_en']} at {rf['px']:,.2f}, the zero gamma "
            f"{f(m['zero'])} ≈ {m['zero'] * rf['ratio']:,.2f} on the future (live price ratio).",
            f"Livelli nel prezzo di {cfg['short']}. Con il {rf['name_it']} a {rf['px']:,.2f}, la Zero Gamma "
            f"{f(m['zero'])} ≈ {m['zero'] * rf['ratio']:,.2f} sul future (rapporto dei prezzi live).") + "</p>")
    b.append(f'<div class="bias {"bullish" if cls == "up" else "bearish" if cls == "dn" else "neutral"}">'
             f'<span>{L("Regime", "Regime")}</span><b>{L(r_en, r_it)}</b>'
             f'<span>{L("net gamma", "gamma netto")} {bn(m["total"])} {L("per 1% move", "per movimento dell’1%")}</span></div>')
    rows = [
        (L("Zero gamma (volatility flip)", "Zero Gamma (cambio di regime)"), f(m["zero"]) if m["zero"] else
         L("beyond ±8%", "oltre ±8%"),
         "" if not m["zero"] else (L("at spot", "sullo spot") if abs(m["zero"] / m["spot"] - 1) < 0.0005 else
                                   f'{(m["zero"] / m["spot"] - 1) * 100:+.1f}% ' + L("from spot", "dallo spot"))),
    ]
    # 2026-12-04: call wall e put wall sullo stesso strike = un nodo unico (pin), non due muri
    if m["call_wall"] and m["call_wall"] == m["put_wall"]:
        rows.append((L("Call & put wall (pin strike)", "Call e put wall (strike di pin)"), f(m["call_wall"]),
                     f'{(m["call_wall"] / m["spot"] - 1) * 100:+.1f}% · ' + L("largest call and put gamma on the same strike",
                                                                           "massimo gamma call e put sullo stesso strike")))
    else:
        rows += [
            (L("Call wall (resistance)", "Call wall (resistenza)"), f(m["call_wall"]),
             f'{(m["call_wall"] / m["spot"] - 1) * 100:+.1f}%' if m["call_wall"] else ""),
            (L("Put wall (support)", "Put wall (supporto)"), f(m["put_wall"]),
             f'{(m["put_wall"] / m["spot"] - 1) * 100:+.1f}%' if m["put_wall"] else ""),
        ]
    rows.append((L("Largest gamma strike", "Strike con più gamma"), f(m["magnet"]), ""))
    if m["em"]:
        rows.append((L("Implied daily move", "Movimento giornaliero implicito"), f'±{f(m["em"]["pts"])}',
                     L(f'30-day ATM IV {m["em"]["iv"] * 100:.1f}%', f'IV ATM a 30 giorni {m["em"]["iv"] * 100:.1f}%')))
    # 2026-12-04: l'open interest è quello di fine giornata precedente → le 0DTE aperte oggi non ci sono.
    # È la quota sull'open interest, NON sul volume (le 0DTE sono più di metà del volume SPX).
    rows.append((L("0DTE share of open-interest gamma", "Quota 0DTE del gamma da open interest"), f'{m["zdte"] * 100:.0f}%',
                 L("prior-day OI: today's 0DTE trades not included", "OI del giorno prima: le 0DTE aperte oggi non sono incluse")))
    t = f"<table><tr><th>{L('Level', 'Livello')}</th><th>{L('Value', 'Valore')}</th><th></th></tr>"
    for a, v, n in rows:
        t += f'<tr><td>{a}</td><td><b>{v}</b></td><td class="m">{n}</td></tr>'
    b.append(t + "</table>")
    b.append("<h2>Desk read</h2>")
    b.append(f"<p>{L(esc(m['desk'][0]), esc(m['desk'][1]))}</p>")
    b.append(f"<h2>{L('Gamma by strike', 'Gamma per strike')}</h2>")
    b.append(svg_strikes(m))
    _bw = m.get('bucket') or cfg['bucket'] or 0
    _isx = bool(cfg.get('index') or cfg.get('px_index'))
    _bwe, _bwi = (f"{_bw:g} points", f"{_bw:g} punti") if _isx else (f"${_bw:g}", f"{_bw:g} $")
    b.append(f'<p {mono}>' + L(
        f"Green = call gamma (dealers long) · red = put gamma (dealers short) · strikes grouped every {_bwe}, "
        f"±6% from spot · expiries within {NEAR_DAYS} days (what dealers are hedging now; the walls come from here) · "
        "dollar gamma per 1% move.",
        f"Verde = gamma delle call (dealer lunghi) · rosso = gamma delle put (dealer corti) · strike raggruppati ogni "
        f"{_bwi}, ±6% dallo spot · scadenze entro {NEAR_DAYS} giorni (quello che i dealer coprono adesso; da qui "
        "vengono le wall) · dollar gamma per movimento dell’1%.") + "</p>")
    b.append(f"<h2>{L('Gamma profile', 'Profilo del gamma')}</h2>")
    b.append(svg_profile(m))
    b.append(f'<p {mono}>' + L(
        "Total dealer gamma if the index moved to each price (−8% to +8%), today's open interest and volatility "
        "per strike. Where the line crosses zero is the zero gamma.",
        "Gamma totale dei dealer se l'indice si spostasse a ogni prezzo (da −8% a +8%), con l'open interest di oggi "
        "e la volatilità di ogni strike. Dove la linea attraversa lo zero c'è la Zero Gamma.") + "</p>")
    hs = svg_history(hist)
    if hs:
        b.append(f"<h2>{L('Spot vs zero gamma — history', 'Spot vs Zero Gamma — storico')}</h2>{hs}")
        b.append(f'<p {mono}>' + L("White = index, yellow dashed = zero gamma (one point per day).",
                                   "Bianco = indice, giallo tratteggiato = Zero Gamma (un punto al giorno).") + "</p>")
    # 2026-12-11: prima L("contracts", "contratti") finiva dentro un altro L() → span annidato e
    # escapato nell'attributo data-it (in italiano restava "contracts").
    lg_en = " · ".join(f'{x["ticker"].replace("^", "")} {x["contracts"]:,} contracts' for x in m["legs"])
    lg_it = " · ".join(f'{x["ticker"].replace("^", "")} {x["contracts"]:,} contratti' for x in m["legs"])
    b.append(f'<p {mono}>' + L(f"Data: {lg_en}; open interest covered {m['coverage'] * 100:.0f}%.",
                               f"Dati: {lg_it}; open interest coperto {m['coverage'] * 100:.0f}%.") + "</p>")
    b.append("</div>")
    return "\n".join(b)


def build_page(res, hist, now):
    # 2026-12-19: titolo e descrizione seguono i mercati davvero in pagina (prima dicevano solo "S&P 500"
    # anche con Russell, Dow, oro, argento e WTI pubblicati: sembrava un monitor del solo S&P 500)
    names_en = [MARKETS[k]["name"][0] for k in MARKETS if k in res]
    names_it = [MARKETS[k]["name"][1] for k in MARKETS if k in res]
    if len(res) == 1:
        title = "S&P 500 Gamma Exposure (GEX): Zero Gamma, Call & Put Walls"  # 2026-12-11: ≤70 car.
        title_it = "Gamma Exposure (GEX) dell'S&P 500 — Zero Gamma, call e put wall | XenosFinance"
        desc = ("S&P 500 gamma exposure from real option chains: zero gamma level, call wall, put wall and "
                "whether dealers calm or amplify today's moves.")  # 2026-12-21 SEO: ≤160 car., oltre viene tagliata
    else:
        title = "Gamma Exposure (GEX): S&P 500, Indices, Gold, Oil — Zero Gamma"   # ≤70 car.
        title_it = "Gamma Exposure (GEX) di S&P 500, indici, oro e petrolio — Zero Gamma | XenosFinance"
        desc = ("Gamma exposure for " + ", ".join(names_en[:3]) + (" and more" if len(names_en) > 3 else "")
                + ": zero gamma, call wall, put wall and whether dealers calm or amplify moves.")  # 2026-12-21 SEO: ≤160 car., oltre viene tagliata
    tabs = "".join(
        f'<button class="gtab{" on" if k == "spx" else ""}" data-k="{k}">{L(MARKETS[k]["name"][0], MARKETS[k]["name"][1])}</button>'
        for k in MARKETS if k in res)
    b = [f'<div class="crumb"><a href="/">Home</a> › <a href="/dashboard">Dashboard</a> › Gamma Monitor</div>',
         f'<h1>{L("Gamma Monitor — S&amp;P 500", "Gamma Monitor — S&amp;P 500") if len(res) == 1 else "Gamma Monitor"}</h1>',
         "<p>" + L(
             "How option dealers are positioned and what that means for volatility. Above the zero gamma, dealer "
             "hedging dampens moves; below it, hedging amplifies them. Gamma tells you <b>how</b> the market is likely "
             "to move, not <b>where</b>: positive gamma is not bullish and negative gamma is not bearish.",
             "Come sono posizionati i dealer di opzioni e cosa significa per la volatilità. Sopra la Zero Gamma le "
             "coperture dei dealer smorzano i movimenti; sotto li amplificano. Il gamma dice <b>come</b> è probabile "
             "che si muova il mercato, non <b>dove</b>: gamma positivo non vuol dire rialzista e gamma negativo non "
             "vuol dire ribassista.") + "</p>",
         (f'<div class="gtabs" role="tablist">{tabs}</div>' if len(res) > 1 else "")]
    global CUR_DEC
    for k in MARKETS:
        if k in res:
            CUR_DEC = res[k].get("dec", MARKETS[k].get("dec", 0))
            b.append(panel(k, res[k], hist.get(k, [])))
    CUR_DEC = 0
    # 2026-12-06: metodo in punti brevi (prima un unico blocco di testo, con mercati non in pagina come BNO e UNG)
    idx_on = [MARKETS[k]["name"][0] for k in ("rut", "dji") if k in res]
    _cn = {"gld": ("gold", "oro"), "slv": ("silver", "argento"), "uso": ("WTI", "WTI"), "bno": ("Brent", "Brent"),
           "ung": ("natural gas", "gas naturale")}
    com_on = [(_cn[k], MARKETS[k]["short"]) for k in ("gld", "slv", "uso", "bno", "ung") if k in res]
    pts = [
        (("Data", "Dati"),
         ("Full option chains of SPX and SPY for the S&P 500 (SPY strikes converted to index points)"
          + (f"; {' and '.join(idx_on)} from the option chain of their ETF (IWM, DIA), converted to index points"
             if idx_on else "")
          + (f"; commodities from the ETF chain ({', '.join(f'{n[0]} {t}' for n, t in com_on)}), levels in the "
             "ETF price with the futures equivalent shown" if com_on else "") + ".",
          "Catene complete delle opzioni SPX e SPY per l'S&P 500 (strike di SPY convertiti in punti indice)"
          + (f"; {' e '.join(idx_on)} dalla catena del loro ETF (IWM, DIA), convertita in punti indice" if idx_on else "")
          + (f"; materie prime dalla catena dell'ETF ({', '.join(f'{n[1]} {t}' for n, t in com_on)}), livelli "
             "nel prezzo dell'ETF con l'equivalente sul future" if com_on else "") + ".")),
        (("Volatility", "Volatilità"),
         ("Computed by us from the bid/ask mid of the out-of-the-money option at each strike (Black-76), with the "
          "forward from put-call parity. Vendor IVs are not used.",
          "Calcolata da noi dal prezzo medio bid/ask dell'opzione OTM di ogni strike (Black-76), con il forward dalla "
          "parità put-call. Le IV del fornitore non vengono usate.")),
        (("Gamma", "Gamma"),
         (f"Gamma × open interest × 100 = dollar gamma per 1% move. Zero gamma and profile use every expiry; call "
          f"and put walls use expiries within {NEAR_DAYS} days.",
          f"Gamma × open interest × 100 = dollar gamma per movimento dell'1%. Zero Gamma e profilo usano tutte le "
          f"scadenze; call e put wall le scadenze entro {NEAR_DAYS} giorni.")),
        (("Convention", "Convenzione"),
         ("Dealers long calls and short puts: true on average for index options, not on every strike. Read the "
          "zero gamma as a zone, not a precise line.",
          "Dealer lunghi le call e corti le put: vero in media sulle opzioni su indici, non su ogni strike. La Zero "
          "Gamma va letta come una zona, non come una linea precisa.")),
        (("Timing", "Tempi"),
         ("Open interest is updated by the exchanges once a day; prices are delayed about 15 minutes. Index levels "
          "are cash: futures trade at a basis.",
          "L'open interest viene aggiornato dalle borse una volta al giorno; i prezzi hanno circa 15 minuti di "
          "ritardo. I livelli sono dell'indice cash: i futures quotano con una base.")),
        (("Quality", "Qualità"),
         ("A market appears only after several consecutive runs pass our checks (open-interest coverage, "
          "liquidity, stable zero gamma); otherwise it stays off the page.",
          "Un mercato compare solo dopo diverse corse consecutive che superano i nostri controlli (copertura "
          "dell'open interest, liquidità, Zero Gamma stabile); altrimenti resta fuori dalla pagina.")),
    ]
    li = "".join(f'<li style="margin:0 0 8px"><b>{L(h[0], h[1])}</b> — {L(t[0], t[1])}</li>' for h, t in pts)
    b.append(f'<div class="box"><p><b>{L("How it is calculated", "Come è calcolato")}</b></p>'
             f'<ul style="margin:6px 0 14px;padding-left:18px;line-height:1.65">{li}</ul>'
        f'<div class="cta"><a href="/analysis/sp500">{L("S&amp;P 500 analysis", "Analisi S&amp;P 500")}</a>'
        f'<a href="/cot/">{L("COT positioning", "Posizionamento COT")}</a>'
        f'<a href="/elliottwave">{L("Elliott Wave", "Onde di Elliott")}</a></div></div>')
    css = ("<style>.gtabs{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 10px}.gtab{font-family:var(--mono);font-size:12px;"
           "letter-spacing:1px;padding:9px 18px;background:var(--bg2);color:var(--ink2);border:1px solid var(--border2);"
           "cursor:pointer}.gtab.on{border-color:var(--gold);color:var(--ink);background:var(--bg3)}"
           ".gpanel svg{background:var(--bg2);border:1px solid var(--border);margin:4px 0}"
           "@media(max-width:600px){.gtabs{gap:6px}.gtab{padding:8px 11px;font-size:11px;letter-spacing:.5px}}</style>")
    js = ("<script>(function(){var t=document.querySelectorAll('.gtab');function s(k){t.forEach(function(b){"
          "b.classList.toggle('on',b.dataset.k===k)});document.querySelectorAll('.gpanel').forEach(function(p){"
          "p.hidden=p.id!=='g-'+k});try{localStorage.setItem('xf_gamma',k)}catch(e){}}t.forEach(function(b){"
          "b.addEventListener('click',function(){s(b.dataset.k)})});var h=(location.hash||'').replace('#','');"
          "var k=h||(function(){try{return localStorage.getItem('xf_gamma')}catch(e){return null}})();"
          "if(k&&document.getElementById('g-'+k))s(k)})();</script>")
    jsonld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
               "dateModified": now.isoformat(), "author": {"@type": "Person", "name": "Manolis Evlogimenos"},
               "publisher": {"@type": "Organization", "name": "XenosFinance"}, "mainEntityOfPage": f"{SITE}/gamma/"}]
    html = G.page_shell(title, desc, f"{SITE}/gamma/", css + "\n".join(b) + js, jsonld,
                        "gamma exposure, GEX, zero gamma, gamma flip, call wall, put wall, SPX gamma, SPY gamma, "
                        "dealer positioning, S&P 500 options, gold gamma, oil gamma, Russell 2000 gamma",
                        active="/dashboard", it_title=title_it)
    return html


# ───────────────────────────── main ─────────────────────────────

def _quality(m, last):
    """2026-12-04: (ok, motivo). Un mercato nuovo va in pagina solo se i dati reggono, corsa dopo corsa."""
    if m["coverage"] < Q_MIN_COVERAGE:
        return False, f"coverage {m['coverage']:.0%}"
    if m["contracts"] < Q_MIN_CONTRACTS:
        return False, f"{m['contracts']} contracts"
    if m["oi"] < Q_MIN_OI:
        return False, f"open interest {m['oi']:,.0f}"
    # 2026-12-06: niente Zero Gamma entro ±8% su una catena liquida è un dato vero (gamma tutto dello stesso segno,
    # la pagina mostra "oltre ±8%"), non un errore: prima bloccava l'argento (SLV) con 5,7 milioni di OI
    if not m["em"] or not (0.05 <= m["em"]["iv"] <= 1.0):
        return False, "implied volatility out of range"
    # IV calcolata da noi contro l'indice di volatilità ufficiale del CBOE (GVZ oro, OVX petrolio): oltre ±40% di
    # differenza le quotazioni della catena non sono affidabili
    if m.get("volx") and abs(m["em"]["iv"] / m["volx"] - 1) > 0.40:
        return False, f"IV {m['em']['iv']:.0%} vs CBOE index {m['volx']:.0%}"
    if not m["call_wall"] or not m["put_wall"]:
        return False, "no walls"
    bad = _inconsistent(m)
    if bad:
        return False, bad
    if m["zero"] and last.get("ok") and last.get("zero") and last.get("spot"):
        if abs(m["spot"] / last["spot"] - 1) < 0.01 and abs(m["zero"] - last["zero"]) / m["spot"] > Q_MAX_ZERO_JUMP:
            return False, "zero gamma unstable between runs"
    return True, ""


def _inconsistent(m):
    """2026-12-07: controlli di coerenza validi anche per i mercati sempre in pagina (SPX).
    Lunedì 05:40 UTC (catena Yahoo di domenica notte, bid/ask vuoti) l'S&P 500 è uscito con call wall 6,975
    sotto il prezzo, put wall 7,950 sopra, "Negative gamma" con net gamma +14M e senza IV ATM."""
    if not m.get("em") or not (0.05 <= m["em"]["iv"] <= 1.0):
        return "implied volatility missing or out of range"
    if m.get("zero"):
        d = m["spot"] / m["zero"] - 1
        # sopra la Zero Gamma il gamma totale è positivo, sotto è negativo: il contrario = profilo capovolto
        if abs(d) >= 0.003 and (d > 0) != (m["total"] > 0):
            return "gamma profile inverted (regime vs net gamma)"
    if m.get("call_wall") and m.get("put_wall") and m["call_wall"] < m["spot"] < m["put_wall"]:
        return "call wall below spot and put wall above spot"
    return ""


# 2026-12-29: borsa USA chiusa. Il 25/12/2026 il monitor ha ricalcolato 4 volte con le catene del 24/12 e ha
# scritto nello storico un giorno "2026-12-25" falso (stesso spot del 24). Da aggiornare ogni anno.
NYSE_HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
    "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
    "2027-09-06", "2027-11-25", "2027-12-24",
}


def _us_options_session(now):
    """Catene di opzioni USA affidabili solo a mercato aperto (più l'ora dopo la chiusura delle 16:15).
    Fuori orario Yahoo dà bid/ask vuoti o vecchi e la IV non si calcola."""
    ny = now.astimezone(NY)
    if ny.weekday() >= 5 or ny.strftime("%Y-%m-%d") in NYSE_HOLIDAYS:
        return False
    hm = ny.hour * 60 + ny.minute
    return 9 * 60 + 30 <= hm <= 17 * 60 + 30


def _rate():
    try:
        d = json.load(open(os.path.join(ROOT, "gold-macro", "latest.json"), encoding="utf-8"))
        if d.get("effr"):
            return float(d["effr"]) / 100
    except Exception:  # noqa: BLE001
        pass
    return 0.04


def main():
    now = datetime.now(timezone.utc)
    r = _rate()
    print(f"rate {r:.4f}")
    os.makedirs(OUT_DIR, exist_ok=True)
    lp, hp = os.path.join(OUT_DIR, "latest.json"), os.path.join(OUT_DIR, "history.json")
    prev = {}
    try:
        prev = json.load(open(lp, encoding="utf-8")).get("markets", {})
    except Exception:  # noqa: BLE001
        pass
    hist = {}
    try:
        hist = json.load(open(hp, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    qp = os.path.join(OUT_DIR, "quality.json")
    try:
        qual = json.load(open(qp, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        qual = {}
    global CUR_DEC
    # 2026-12-07: fuori dalla sessione USA niente ricalcolo (dati notturni sbagliati, vedi _inconsistent):
    # la pagina viene solo ricostruita con l'ultimo dato buono, così le modifiche al testo vanno comunque online.
    if not _us_options_session(now) and os.environ.get("GAMMA_FORCE") != "1":
        print("Outside the US options session — data not recomputed, page rebuilt from the last good data.")
        if not prev:
            print("No previous data — page left unchanged.")
            return 0
        for k, m in prev.items():
            if k in MARKETS:
                CUR_DEC = m.get("dec", MARKETS[k].get("dec", 0))
                if m.get("strikes"):   # 2026-12-10: walls con le regole attuali (lato giusto dello spot)
                    m["call_wall"], m["put_wall"] = _walls({s["k"]: [s["call"], s["put"]] for s in m["strikes"]
                                                            if abs(s["k"] / m["spot"] - 1) <= 0.10}, m["spot"])
                m["desk"] = desk(m, MARKETS[k]["name"])   # testo con le regole attuali, numeri dell'ultimo dato buono
        CUR_DEC = 0
        # 2026-12-30 checkup: la ricostruzione notturna metteva dateModified = adesso (22:45, 00:58, 01:52 UTC)
        # con i dati delle 21:37: la pagina si dichiarava aggiornata senza nuovi dati → data dell'ultimo dato buono
        last = now
        try:
            gens = [datetime.fromisoformat(m["generated"]) for m in prev.values() if m.get("generated")]
            if gens:
                last = max(gens)
        except Exception:  # noqa: BLE001
            pass
        open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(build_page(prev, hist, last))
        return 0
    res = {}
    for k, cfg in MARKETS.items():
        print(f"→ {cfg['name'][0]}")
        try:
            m = analyse(k, cfg, now, r)
            CUR_DEC = m["dec"]
            if cfg.get("ref"):
                try:
                    import yfinance as yf
                    rp = float(yf.Ticker(cfg["ref"][0]).fast_info["last_price"])
                    m["ref"] = {"px": rp, "ratio": rp / m["spot"], "name_en": cfg["ref"][1], "name_it": cfg["ref"][2]}
                except Exception as e:  # noqa: BLE001
                    print(f"  ref {cfg['ref'][0]}: {e}")
            if cfg.get("volx"):
                try:
                    import yfinance as yf
                    m["volx"] = float(yf.Ticker(cfg["volx"]).fast_info["last_price"]) / 100
                except Exception as e:  # noqa: BLE001
                    print(f"  volx {cfg['volx']}: {e}")
            if k not in PUBLIC:
                ok, why = _quality(m, (qual.get(k) or [{}])[-1])
                ql = (qual.get(k) or []) + [{"t": now.isoformat(), "ok": ok, "why": why, "spot": m["spot"], "zero": m["zero"]}]
                qual[k] = ql[-20:]
                print(f"  quality: {'OK' if ok else 'FAIL — ' + why}")
            if k in PUBLIC:
                bad = _inconsistent(m)
                if bad:
                    raise ValueError(f"inconsistent data: {bad}")
            m["desk"] = desk(m, cfg["name"])
            m["regime"] = regime(m)
            m["generated"] = now.isoformat()
            res[k] = m
            print(f"  spot {m['spot']:.2f} zero {m['zero']} total {bn(m['total'])} CW {m['call_wall']} "
                  f"PW {m['put_wall']} cov {m['coverage']:.0%}")
            day = now.astimezone(NY).strftime("%Y-%m-%d")
            h = [x for x in hist.get(k, []) if x["date"] != day]
            h.append({"date": day, "spot": round(m["spot"], 2), "zero": round(m["zero"], 2) if m["zero"] else None,
                      "gex": round(m["total"] / 1e9, 6), "cw": m["call_wall"], "pw": m["put_wall"]})
            hist[k] = h[-90:]
        except Exception as e:  # noqa: BLE001
            print(f"  ! {k}: {e} — keeping the last good data")
            # 2026-12-29: un guasto della fonte (run 28/12 20:00 UTC, Yahoo senza prezzi) azzerava la serie di
            # QUALITY_RUNS corse buone e alla corsa dopo, con dati buoni, RUT/DJI/GLD/SLV/USO sparivano dalla pagina.
            # Fonte non disponibile: si tiene l'ultimo dato buono già in pagina e la serie di qualità non cambia.
            if k in prev and (k in PUBLIC or isinstance(e, DataUnavailable)):
                res[k] = prev[k]
            elif isinstance(e, DataUnavailable):
                pass
            elif k not in PUBLIC:
                qual[k] = ((qual.get(k) or []) + [{"t": now.isoformat(), "ok": False, "why": str(e)[:120]}])[-20:]
    CUR_DEC = 0
    qual = {k: v for k, v in qual.items() if k in MARKETS}
    json.dump(qual, open(qp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    live = set(PUBLIC) | {k for k, q in qual.items() if k not in NEVER_AUTO
                          and len(q) >= QUALITY_RUNS and all(x.get("ok") for x in q[-QUALITY_RUNS:])}
    print("published:", sorted(k for k in res if k in live))
    for k in [k for k in res if k not in live]:
        sh = res.pop(k)
        json.dump({"generated": now.isoformat(), "market": k, "data": sh},
                  open(os.path.join(OUT_DIR, f"shadow_{k}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    if not res:
        print("No market computed — page left unchanged.")
        return 1
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(build_page(res, hist, now))
    slim = {k: {kk: vv for kk, vv in v.items()} for k, v in res.items()}
    json.dump({"generated": now.isoformat(), "rate": r, "url": f"{SITE}/gamma/", "markets": slim},
              open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(hist, open(hp, "w", encoding="utf-8"), ensure_ascii=False)
    G.update_sitemap([f"{SITE}/gamma/"], now.strftime("%Y-%m-%d"))
    print("Done:", ", ".join(f"{k} {bn(v['total'])}" for k, v in res.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
