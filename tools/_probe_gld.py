import requests, io
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
for u in ["https://www.spdrgoldshares.com/assets/dynamic/GLD/GLD_US_archive_EN.csv",
          "https://www.spdrgoldshares.com/assets/dynamic/GLD/GLD_US_archive_EN.xlsx",
          "https://www.spdrgoldshares.com/usa/historical-data/",
          "https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en",
          "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/navhist-us-en-gld.xlsx",
          "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-gld.xlsx"]:
    try:
        r=requests.get(u,headers=UA,timeout=40)
        print("==",u,r.status_code,r.headers.get("content-type"),len(r.content)); print(repr(r.content[:200]))
        if r.content[:4]==b"%PDF":
            from pypdf import PdfReader
            pr=PdfReader(io.BytesIO(r.content)); print("pages",len(pr.pages)); print(pr.pages[0].extract_text()[:1500])
        if u.endswith(".xlsx") and r.ok and r.content[:2]==b"PK":
            import pandas as pd
            x=pd.read_excel(io.BytesIO(r.content),header=None); print(x.head(12).to_string()[:2500]); print(x.tail(3).to_string()[:800])
    except Exception as e: print("ERR",u,e)
