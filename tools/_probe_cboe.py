import time
import yfinance as yf
for t in ("^SPX","^NDX"):
    try:
        tk=yf.Ticker(t); ex=tk.options; print("==",t,"expiries",len(ex),ex[:6],ex[-3:])
        ch=tk.option_chain(ex[0]); c=ch.calls; print(c.columns.tolist()); print(c[["contractSymbol","strike","openInterest","impliedVolatility","lastPrice","lastTradeDate"]].head(3).to_string())
        print("underlying", getattr(ch,"underlying",{}).get("regularMarketPrice") if hasattr(ch,"underlying") else None)
        tot=0; n=0; t0=time.time(); bad=0
        for e in ex:
            ch=tk.option_chain(e); n+=len(ch.calls)+len(ch.puts)
            tot+=int(ch.calls.openInterest.fillna(0).sum()+ch.puts.openInterest.fillna(0).sum())
            bad+=int((ch.calls.impliedVolatility<0.01).sum())
        print("contracts",n,"total OI",tot,"iv<1%",bad,"secs",round(time.time()-t0,1))
    except Exception as e: print("ERR",t,e)
