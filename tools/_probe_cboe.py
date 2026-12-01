import time
import yfinance as yf
for t in ("SPY","QQQ","^NDX"):
    tk=yf.Ticker(t); ex=tk.options; t0=time.time(); n=oi=q=0
    for e in ex:
        ch=tk.option_chain(e)
        for df in (ch.calls,ch.puts):
            n+=len(df); oi+=int(df.openInterest.fillna(0).sum()); q+=int(((df.bid>0)&(df.ask>0)).sum())
    print("==",t,"expiries",len(ex),"contracts",n,"OI",oi,"with bid&ask",q,"secs",round(time.time()-t0,1), "px", ch.underlying.get("regularMarketPrice"))
