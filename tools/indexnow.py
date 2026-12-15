#!/usr/bin/env python3
"""
XenosFinance — IndexNow (2026-11-14, SEO / AI search).

Avvisa Bing (e gli altri motori IndexNow: Yandex, Seznam, Naver…) delle pagine
nuove o aggiornate, così vengono indicizzate in ore invece che in settimane.
ChatGPT Search e Copilot si appoggiano all'indice di Bing.

Gratuito, nessun account: la "chiave" è il file /<KEY>.txt nella root del sito.

Uso:
  python tools/indexnow.py --state .indexnow/state.json        # file cambiati dall'ultimo invio (normale)
  python tools/indexnow.py --since "2 hours 15 minutes ago"   # file cambiati nei commit recenti
  python tools/indexnow.py --all                               # tutte le pagine principali (primo invio)

2026-12-15 (Bing: "Avoid IndexNow Batch Mode"): niente più lotti da 2-3 volte al giorno (fino a ~200
URL, con le stesse pagine /analysis reinviate a ogni giro). Il workflow parte subito dopo ogni
aggiornamento dei contenuti e, grazie a --state, invia solo gli URL davvero nuovi o non inviati di
recente: una pagina già segnalata non viene reinviata prima di MIN_GAP_H ore, un setup mai due volte.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://xenosfinance.com"
HOST = "xenosfinance.com"
ENDPOINT = "https://api.indexnow.org/indexnow"
LANGS = ("it", "es", "ru", "uk")
MIN_GAP_H = 12          # stessa pagina aggiornata (es. /analysis, 6 edizioni al giorno): al massimo ogni 12 h
KEEP_DAYS = 7           # quanto a lungo ricordare un URL inviato

STATIC = ["/", "/dashboard", "/calendar", "/elliottwave", "/XenosBlog", "/daily-education", "/analysis/",
          "/analysis/oil-market", "/cot/", "/futures-flow/", "/oil-options/", "/gold-macro/", "/gamma/", "/intelligence/", "/market-brief",
          "/trading-ideas", "/technical-summary", "/xenoswaves_charts", "/topics", "/support/"]
# 2026-12-11 (Bing "important new pages missing from your sitemaps"): IndexNow inviava anche URL che
# nelle sitemap non ci sono — /support (la sitemap ha /support/), llms.txt e pagine noindex (404,
# xf-admin-key, disclaimer). Ora si inviano solo pagine indicizzabili e con lo stesso URL della sitemap.


def key():
    keys = [os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ROOT, "*.txt"))
            if re.fullmatch(r"[0-9a-f]{32}", os.path.basename(p)[:-4])]
    if not keys:
        sys.exit("chiave IndexNow non trovata (file <32 hex>.txt nella root)")
    return keys[0]


def _noindex(path):
    """Pagina con <meta name="robots" content="noindex…"> → non va segnalata ai motori."""
    try:
        head = open(os.path.join(ROOT, path), encoding="utf-8", errors="ignore").read(6000).lower()
    except OSError:
        return False
    return bool(re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', head))


def url_for(path):
    """Percorso di un file del repo → URL pubblico (None se non è una pagina)."""
    p = path.replace("\\", "/")
    m = re.fullmatch(r"articles/([A-Za-z0-9_-]+)\.json", p)
    if m and m.group(1) != "index":
        return f"{SITE}/XenosBlog?slug={m.group(1)}"
    m = re.fullmatch(r"daily_education/(\d{4}-\d{2}-\d{2})\.json", p)
    if m:
        return f"{SITE}/daily-education?d={m.group(1)}"
    m = re.fullmatch(r"i18n/(it|es|ru|uk)/articles/([A-Za-z0-9_-]+)\.json", p)
    if m and m.group(2) != "index":
        return f"{SITE}/XenosBlog?slug={m.group(2)}&lang={m.group(1)}"
    m = re.fullmatch(r"i18n/(it|es|ru|uk)/daily_education/(\d{4}-\d{2}-\d{2})\.json", p)
    if m:
        return f"{SITE}/daily-education?d={m.group(2)}&lang={m.group(1)}"
    m = re.fullmatch(r"analysis/([a-z0-9-]+)\.html", p)
    if m:
        return f"{SITE}/analysis/" if m.group(1) == "index" else f"{SITE}/analysis/{m.group(1)}"
    for d in ("cot", "futures-flow", "intelligence", "oil-options", "gold-macro", "gamma"):
        if p == f"{d}/index.html":
            return f"{SITE}/{d}/"
    m = re.fullmatch(r"market-brief-archive/(\d{4}-\d{2}-\d{2})\.html", p)
    if m:                                   # brief del giorno → /market-brief/<data> (in sitemap-briefs.xml)
        return f"{SITE}/market-brief/{m.group(1)}"
    if p == "support/index.html":
        return f"{SITE}/support/"
    if p == "index.html":
        return f"{SITE}/"
    m = re.fullmatch(r"([A-Za-z0-9_-]+)\.html", p)
    if m and m.group(1) not in ("XenosBlogAdmin", "signals", "signalsarchive", "portfolio",
                                "stripe-frontend-snippet", "elliottwave-newbie", "elliottwave-pro") \
            and not _noindex(p):
        return f"{SITE}/{m.group(1)}"
    return None


TOPICS = ["stock-market", "forex", "commodities", "oil-market", "crypto", "macro", "geopolitics",
          "weekly-market-outlook", "technical-analysis", "pre-market-brief", "market-sentiment"]


def _setup_slug(s):
    """Stesso slug di functions/setups/[[path]].js e functions/sitemap-setups.xml.js."""
    t = re.sub(r"[^a-z0-9]+", "-", str(s.get("ticker") or s.get("name") or "setup").lower()).strip("-")
    sid = re.sub(r"[^a-z0-9]", "", str(s.get("id") or "").lower())[:8]
    side = "long" if re.match(r"^(BUY|LONG|BULL)", str(s.get("bias") or ""), re.I) else "short"
    return f"{t}-{side}-{str(s.get('timestamp') or '')[:10]}-{sid}"


def derived_urls(files, days=3):
    """2026-11-25: pagine generate dalle Pages Functions (nessun file .html nel repo):
    setup di trading (ideas.json) e pagine tema del blog (articles/index.json)."""
    out = []
    fs = set(files)
    if "trading_ideas/ideas.json" in fs:
        out.append(f"{SITE}/trade-setups")
        try:
            from datetime import datetime, timedelta, timezone
            cut = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
            ideas = json.load(open(os.path.join(ROOT, "trading_ideas", "ideas.json"), encoding="utf-8"))
            for s in ideas if isinstance(ideas, list) else []:
                if s.get("timestamp") and s.get("id") and str(s["timestamp"])[:10] >= cut:
                    out.append(f"{SITE}/setups/{_setup_slug(s)}")
        except Exception as e:
            print(f"::warning::ideas.json: {e}")
    if "articles/index.json" in fs:
        out.append(f"{SITE}/topics")
        out += [f"{SITE}/topics/{t}" for t in TOPICS]
    return out


def changed_since(since):
    """File cambiati da `since` a HEAD.
    2026-12-03: prima usava `git log --name-only` su un checkout shallow (fetch-depth 200): con
    300-500 commit dei bot al giorno il commit di confine risultava un "root" che aggiunge tutti i
    5.400 file, e ogni giro reinviava a Bing centinaia di pagine invariate (4,8K inviati, 150
    indicizzati). Ora: diff tra l'ultimo commit prima di `since` e HEAD; se la storia non arriva
    così indietro non si inventa nulla."""
    git = ["git", "-C", ROOT]
    base = subprocess.run(git + ["rev-list", "-1", f"--before={since}", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    if not base:
        print(f"::warning::storia git non abbastanza profonda per {since}: nessun invio")
        return []
    out = subprocess.run(git + ["diff", "--name-only", base, "HEAD"],
                         capture_output=True, text=True, check=True).stdout
    return sorted({f.strip() for f in out.splitlines() if f.strip()})


def all_urls():
    urls = [SITE + p for p in STATIC]
    files = glob.glob(os.path.join(ROOT, "analysis", "*.html"))
    files += glob.glob(os.path.join(ROOT, "articles", "*.json"))
    files += glob.glob(os.path.join(ROOT, "daily_education", "*.json"))
    urls += derived_urls(["trading_ideas/ideas.json", "articles/index.json"], days=60)
    for f in files:
        u = url_for(os.path.relpath(f, ROOT))
        if u:
            urls.append(u)
    return urls


def submit(urls):
    urls = list(dict.fromkeys(urls))
    if not urls:
        print("Nessuna pagina nuova da segnalare.")
        return True
    k = key()
    ok = True
    for i in range(0, len(urls), 9000):
        part = urls[i:i + 9000]
        body = json.dumps({"host": HOST, "key": k, "keyLocation": f"{SITE}/{k}.txt", "urlList": part}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print(f"IndexNow: {len(part)} URL inviati → HTTP {r.status}")
        except urllib.error.HTTPError as e:
            # 200/202 = ok; 403 = chiave non ancora raggiungibile sul sito; 422 = URL non del dominio; 429 = troppe richieste
            print(f"::warning::IndexNow HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:200]}")
            ok = False
        except Exception as e:
            print(f"::warning::IndexNow: {e}")
            ok = False
    for u in urls[:15]:
        print("  ", u)
    if len(urls) > 15:
        print(f"   … e altri {len(urls) - 15}")
    return ok


def _now():
    return datetime.now(timezone.utc)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)


def run_with_state(path):
    """Invio incrementale: diff dall'ultimo commit già segnalato a HEAD, senza reinvii ravvicinati."""
    try:
        st = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    sent = st.get("sent") or {}
    head = _git("rev-parse", "HEAD").stdout.strip()
    last = st.get("last_sha") or ""

    if last and _git("merge-base", "--is-ancestor", last, "HEAD").returncode == 0:
        out = _git("diff", "--name-only", last, "HEAD").stdout
        files = sorted({f.strip() for f in out.splitlines() if f.strip()})
        print(f"Changes since {last[:7]} → {head[:7]}: {len(files)} file")
    else:
        # primo giro o stato perso (cache scaduta): ultime 26 ore, come prima
        files = changed_since(_iso(_now() - timedelta(hours=26)))
        print(f"Nessuno stato valido: file cambiati nelle ultime 26 ore ({len(files)})")

    now = _now()
    candidates = list(dict.fromkeys([u for u in (url_for(f) for f in files) if u] + derived_urls(files)))
    todo, skipped = [], 0
    for u in candidates:
        prev = _parse(sent.get(u))
        if prev and ("/setups/" in u or now - prev < timedelta(hours=MIN_GAP_H)):
            skipped += 1             # setup già segnalato (pagina che non cambia) o inviato da poco
            continue
        todo.append(u)
    if skipped:
        print(f"{skipped} URL già segnalati di recente: non reinviati")

    if not submit(todo):
        sys.exit(1)                  # stato invariato: al prossimo giro si riprova dallo stesso commit
    for u in todo:
        sent[u] = _iso(now)
    cut = now - timedelta(days=KEEP_DAYS)
    sent = {u: t for u, t in sent.items() if (_parse(t) or now) >= cut}
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    json.dump({"last_sha": head, "updated": _iso(now), "sent": sent},
              open(path, "w", encoding="utf-8"), indent=0, sort_keys=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--state", default=None)
    a = ap.parse_args()
    if a.all:
        submit(all_urls())
    elif a.state:
        run_with_state(a.state)
    else:
        files = changed_since(a.since or "26 hours ago")
        submit([u for u in (url_for(f) for f in files) if u] + derived_urls(files))


if __name__ == "__main__":
    main()
