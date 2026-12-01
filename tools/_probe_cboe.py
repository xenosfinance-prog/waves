import requests, json
UA={"User-Agent":"Mozilla/5.0 (XenosFinance; xenosfinance.com)"}
for s in ("_SPX","_NDX","SPX","NDX"):
    u=f"https://cdn.cboe.com/api/global/delayed_quotes/options/{s}.json"
    try:
        r=requests.get(u,headers=UA,timeout=60); print("==",u,r.status_code,r.headers.get("content-type"),len(r.content))
        if r.ok:
            d=r.json(); print("keys",list(d.keys()), "ts", d.get("timestamp"))
            dd=d.get("data",{}); print("data keys",[k for k in dd.keys() if k!="options"])
            print({k:dd.get(k) for k in ("current_price","close","prev_day_close","last_trade_time","symbol")})
            o=dd.get("options",[]); print("n options",len(o)); print(json.dumps(o[:2])[:900])
            import collections; ex=collections.Counter(x["option"][len(s.strip("_")):len(s.strip("_"))+6] for x in o[:200000]); print(sorted(ex.items())[:8], len(ex))
            print("roots", collections.Counter(x["option"][:4] for x in o).most_common(5))
            print("oi>0", sum(1 for x in o if (x.get("open_interest") or 0)>0), "gamma>0", sum(1 for x in o if (x.get("gamma") or 0)>0))
    except Exception as e: print("ERR",u,e)
