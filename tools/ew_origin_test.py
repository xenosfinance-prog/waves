"""Conteggi EW storici (D1 e 4H, ~2 anni): esito dei gruppi secondo la posizione dello 0. Una riga per conteggio diverso."""
import sys, os, logging, collections, multiprocessing as mp
sys.path.insert(0, "_botrepo/ew-server"); logging.disable(logging.CRITICAL)
import numpy as np, pandas as pd
import ews_engine as E
SY = ["EURUSD","GBPUSD","AUDUSD","NZDUSD","USDCAD","USDCHF","USDJPY","EURGBP","EURJPY","GBPJPY","AUDJPY","CADJPY","EURCHF",
      "AUDCAD","DXY","GOLD","SILVER","OIL","NGAS","SPX","NASDAQ","DJI","BTCUSD","ETHUSD","AAPL","MSFT","NVDA","AMZN","GOOGL",
      "JPM","GS","WMT","CAT","MCD"]
E.yf_front = lambda y: y      # storico: contratto continuo
WIN, HOR = 300, 60

def prior(h, l, i0, up, back):
    a = max(0, i0 - back)
    return (float(l[a:i0].min()) if up else float(h[a:i0].max())) if i0 > a else None

def job(a):
    sym, tf = a; out = []
    try:
        df = E.fetch_data(sym, 1500 if tf == "D1" else 720, "1d" if tf == "D1" else "1h")
        if df is None: return a, "no data", []
        if tf == "H4": df = E.resample_4h_tv(df, E.MARKETS[sym]["yf"])
    except Exception as e: return a, str(e)[:80], []
    H, L, C = (df[k].astype(float).values for k in ("high", "low", "close")); seen = set()
    for t in range(WIN, len(df) - 5, 3):
        w = df.iloc[t-WIN:t+1]
        try: ds = E.count_elliott_waves_engine(w, None)
        except Exception: continue
        e = ds.get("engine")
        if not e or e.get("triangle"): continue
        d, inv, ct, p = ds.get("trade_dir", 0), ds.get("invalidation"), ds.get("conservative_target"), float(C[t])
        if not d or inv is None or ct is None or (ct-p)*d <= 0 or (p-inv)*d <= 0: continue
        key = (e["wave"], d, round(float(inv), 6), str(e["pivots"][0]["i"] + t - WIN))
        if key in seen: continue
        seen.add(key)
        P = e["pivots"]; i0 = P[0]["i"]; up = e["dir"] > 0; p0 = float(P[0]["p"]); w1 = abs(float(P[1]["p"]) - p0)
        hh, ll = w["high"].values, w["low"].values
        g = {"A": e.get("origin_ok") is not False}
        for b in (40, 80, 160):
            x = prior(hh, ll, i0, up, b)
            g[f"B{b}"] = x is None or ((p0 - x) if up else (x - p0)) <= 0.236 * w1
        rk, rw = (p-inv)*d, (ct-p)*d; r = None
        for j in range(t+1, min(len(df), t+1+HOR)):
            if (L[j] <= inv) if d > 0 else (H[j] >= inv): r = -1.0; break
            if (H[j] >= ct) if d > 0 else (L[j] <= ct): r = rw/rk; break
        if r is None: r = (float(C[min(len(df)-1, t+HOR)]) - p)*d/rk
        out.append((tf, str(df.index[t])[:7], e["wave"], g, r, rk/(rk+rw), rw/rk))
    return a, f"{len(df)} barre", out

if __name__ == "__main__":
    jobs = [(s, tf) for tf in ("D1", "H4") for s in SY]
    with mp.Pool(4) as pool: res = pool.map(job, jobs, 1)
    for a, m, o in res: print(a, m, len(o))
    R = [x for _, _, o in res for x in o]
    def line(n, q):
        if not q: print(f"  {n:34s} 0"); return
        r = np.array([x[4] for x in q]); w = np.array([x[4] > 0 for x in q]); b = np.array([x[5] for x in q])
        cap = np.clip(r, -1, 3)
        print(f"  {n:34s} n={len(q):5d} vinti {100*w.mean():5.1f}% attesi a caso {100*b.mean():5.1f}% diff {100*(w.mean()-b.mean()):+5.1f}pt +/-{196*np.std(w-b)/np.sqrt(len(q)):4.1f} | R medio {cap.mean():+.3f} +/-{1.96*cap.std()/np.sqrt(len(q)):.3f}")
    for tf in ("D1", "H4", None):
        Q = [x for x in R if tf is None or x[0] == tf]; print("\n==", tf or "TUTTI", len(Q)); line("tutti", Q)
        line("A ok (regola di oggi)", [x for x in Q if x[3]["A"]]); line("A bloccati (regola di oggi)", [x for x in Q if not x[3]["A"]])
        for b in (40, 80, 160):
            line(f"A ok e B{b} ok", [x for x in Q if x[3]["A"] and x[3][f"B{b}"]]); line(f"A ok ma B{b} bloccherebbe", [x for x in Q if x[3]["A"] and not x[3][f"B{b}"]])
    m = sorted(x[1] for x in R); mid = m[len(m)//2] if m else ""
    for n, f in (("prima meta (<%s)" % mid, lambda x: x[1] < mid), ("seconda meta", lambda x: x[1] >= mid)):
        Q = [x for x in R if f(x)]; print("\n==", n, len(Q))
        line("A ok e B80 ok", [x for x in Q if x[3]["A"] and x[3]["B80"]]); line("A ok ma B80 bloccherebbe", [x for x in Q if x[3]["A"] and not x[3]["B80"]]); line("A bloccati", [x for x in Q if not x[3]["A"]])
