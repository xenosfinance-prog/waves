"""Confronto oggettivo dei segnali PUBBLICATI per fonte (2026-12-04).
Stesse regole per tutti: ingresso al prezzo di pubblicazione (se l'ingresso pubblicato è lontano dal
prezzo → ordine limit, valido solo se toccato entro 24 ore), stop = SL/invalidazione, uscita tutta al
PRIMO target, candela oraria che tocca stop e target = stop, scadenza per orizzonte (M15/H1 5 giorni,
H4 10, D1 30, EWS 21, MKO 5) chiusa all'ultimo prezzo. Candele orarie reali Yahoo."""
import json, glob, re, math, sys
from datetime import datetime, timezone, timedelta
import yfinance as yf
import pandas as pd

def ysym(name):
    n = re.sub(r"[^A-Z0-9]", "", str(name or "").upper())
    M = {"XAUUSD": "GC=F", "GOLD": "GC=F", "XAGUSD": "SI=F", "SILVER": "SI=F", "USOIL": "CL=F", "OIL": "CL=F",
         "CRUDEOIL": "CL=F", "WTI": "CL=F", "UKOIL": "BZ=F", "BRENT": "BZ=F", "NGAS": "NG=F", "NATGAS": "NG=F",
         "US500": "^GSPC", "SPX": "^GSPC", "NAS100": "^NDX", "NASDAQ": "^NDX", "US30": "^DJI", "DJI": "^DJI",
         "GER40": "^GDAXI", "DAX": "^GDAXI", "UK100": "^FTSE", "FRA40": "^FCHI", "JPN225": "^N225", "HK50": "^HSI",
         "APPLE": "AAPL", "AMAZON": "AMZN", "COPPER": "HG=F", "DXY": "DX-Y.NYB"}
    if n in M: return M[n]
    m = re.fullmatch(r"([A-Z]{2,6})USDT?", n)
    if m and m.group(1) not in ("EUR", "GBP", "AUD", "NZD", "CAD", "CHF", "JPY"): return m.group(1) + "-USD"
    if re.fullmatch(r"[A-Z]{6}", n): return n + "=X"
    return n

CACHE = {}
def candles(sym):
    if sym not in CACHE:
        try:
            df = yf.download(sym, period="730d", interval="1h", progress=False, auto_adjust=False)
            if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
            df = df.dropna(subset=["High", "Low", "Close"])
            df.index = pd.to_datetime(df.index, utc=True)
            CACHE[sym] = df
        except Exception as e:
            print("no data", sym, e); CACHE[sym] = None
    return CACHE[sym]

def sim(sig):
    df = candles(sig["y"])
    if df is None or not len(df): return None
    t0 = pd.Timestamp(sig["ts"], unit="s", tz="UTC")
    after = df[df.index >= t0]
    if len(after) < 2: return None
    end = t0 + pd.Timedelta(days=sig["days"])
    if end > df.index[-1]: return "running"
    buy = sig["dir"] == "BUY"
    e, sl, tp = sig["entry"], sig["sl"], sig["tp"]
    risk = abs(e - sl)
    if not (risk > 0) or (buy and not (sl < e < tp)) or (not buy and not (tp < e < sl)): return None
    px0 = float(after["Close"].iloc[0])
    win = after[after.index <= end]
    start = 0
    if abs(px0 - e) > 0.25 * risk:               # ingresso lontano → limit entro 24 ore
        fill = None
        for k, (ts, row) in enumerate(win.iterrows()):
            if ts > t0 + pd.Timedelta(hours=24): break
            if (row["High"] >= tp) if buy else (row["Low"] <= tp): return "nofill"
            if row["Low"] <= e <= row["High"]: fill = k; break
        if fill is None: return "nofill"
        start = fill
    for k in range(start, len(win)):
        row = win.iloc[k]
        hit_sl = row["Low"] <= sl if buy else row["High"] >= sl
        hit_tp = row["High"] >= tp if buy else row["Low"] <= tp
        if hit_sl: return -1.0
        if hit_tp: return abs(tp - e) / risk
    last = float(win["Close"].iloc[-1])
    return ((last - e) if buy else (e - last)) / risk

def ts_of(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception: return None

SIGS = []
DAYS = {"M15": 5, "H1": 5, "H4": 10, "D1": 30}
for f in glob.glob("signals_cfd/*.json"):
    x = json.load(open(f))
    src = x.get("source") or ("Signal Engine" if re.match(r"\d{4}-", f.split("/")[-1]) else "Setup (/pub)")
    if src == "MKO": continue                      # gli MKO li prendo dal loro track completo
    try:
        SIGS.append({"src": src, "y": ysym(x.get("pair")), "dir": x.get("direction"), "entry": float(x["entry"]),
                     "sl": float(x["sl"]), "tp": float(x["tp"]), "ts": ts_of(x.get("saved_at") or x.get("timestamp")),
                     "days": DAYS.get(x.get("timeframe"), 10), "tf": x.get("timeframe")})
    except Exception: pass
for r in json.load(open("data/mko_track.json")):
    try:
        d = "BUY" if str(r.get("dir")).upper() in ("BUY", "LONG") else "SELL"
        SIGS.append({"src": "MKO", "y": ysym(r["sym"]), "dir": d, "entry": float(r["entry"]), "sl": float(r["sl"]),
                     "tp": float(r["tp1"]), "ts": float(r["ts"]), "days": 5, "tf": "H1"})
    except Exception: pass
for r in json.load(open("data/ews_track.json")):
    try:
        e = r.get("entry") if r.get("entry") is not None else r.get("entry_plan")
        SIGS.append({"src": "EWS (/ews)", "y": ysym(r["sym"]), "dir": r["dir"], "entry": float(e), "sl": float(r["inv"]),
                     "tp": float(r["targets"][0]), "ts": float(r["ts"]), "days": 21, "tf": "H4"})
    except Exception: pass
for x in json.load(open("ew_signals/signals.json")):
    b = str(x.get("bias", "")).upper()
    if not any(w in b for w in ("BULL", "BEAR", "LONG", "SHORT")): continue
    try:
        SIGS.append({"src": "EW (/elliott)", "y": ysym(x.get("ticker")), "dir": "BUY" if ("BULL" in b or "LONG" in b) else "SELL",
                     "entry": float(x["price"]), "sl": float(x["invalidation"]), "tp": float(x["target"]),
                     "ts": ts_of(x["timestamp"]), "days": 10, "tf": x.get("timeframe")})
    except Exception: pass

res = {}
for s in SIGS:
    if not s["ts"]: continue
    o = sim(s)
    b = res.setdefault(s["src"], {"r": [], "running": 0, "nofill": 0, "invalid": 0})
    if o is None: b["invalid"] += 1
    elif o == "running": b["running"] += 1
    elif o == "nofill": b["nofill"] += 1
    else: b["r"].append(o)
out = {}
for k, b in res.items():
    r = b["r"]; n = len(r)
    eq = pk = dd = 0.0
    for v in r: eq += v; pk = max(pk, eq); dd = max(dd, pk - eq)
    out[k] = {"closed": n, "win%": round(100 * sum(v > 0 for v in r) / n, 1) if n else 0,
              "avgR": round(sum(r) / n, 3) if n else 0, "totalR": round(sum(r), 1), "maxDD_R": round(dd, 1),
              "running": b["running"], "never_filled": b["nofill"], "skipped": b["invalid"]}
print("EVAL_JSON " + json.dumps(out))
