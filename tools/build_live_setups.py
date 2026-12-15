#!/usr/bin/env python3
"""
build_live_setups.py — 2026-12-15

Indice della pagina Live Trade Setups (live-setups.html): legge signals_cfd/*.json e scrive
live_setups/index.json con i setup degli ultimi LOOKBACK_DAYS giorni (più recenti prima).

Fonti in signals_cfd/ (tutte scritte dopo una scelta esplicita di Manolis):
  · /ai e /elliott del bot        signal_zai_*.json   (source AI / EW)
  · /ews del bot con "+ MT5"      signal_zews_*.json  (source EWS)
  · /signal del bot               signal_PAIR_*.json  (source AI → mostrato come "Signal")
  · /pub del bot                  manual_*.json       (source MANUAL)
  · Signal Engine del sito        YYYY-MM-DD_*.json   (source Signal Engine)
Gli MKO restano in Trading Ideas (le loro copie qui, con idea_id, sono escluse).

Uso: python tools/build_live_setups.py
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "signals_cfd")
OUT = os.path.join(ROOT, "live_setups", "index.json")
LOOKBACK_DAYS = 30

KEEP = ("pair", "sym", "direction", "entry", "sl", "tp", "tp2", "rr", "timeframe", "pattern", "pattern_desc",
        "order_type", "outcome", "exit_price", "closed_at", "close_reason", "saved_at", "mt5", "confidence",
        "market_context", "ew_context", "backtest", "horizon", "closed_by")


def _ts(v):
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def _source(name, d):
    if name.startswith("signal_zews_"):
        return "EWS"
    if name.startswith("signal_zai_"):
        return "EW" if str(d.get("source", "")).upper() == "EW" else "AI"
    if name.startswith("manual_") or str(d.get("source", "")).upper() == "MANUAL":
        return "Manual"
    if re.match(r"\d{4}-\d{2}-\d{2}_", name) or d.get("source") == "Signal Engine":
        return "Signal Engine"
    if name.startswith("signal_"):
        return "Signal"
    return str(d.get("source") or "Setup")


def build():
    cut = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    out = []
    for name in sorted(os.listdir(SRC)) if os.path.isdir(SRC) else []:
        if not name.endswith(".json"):
            continue
        try:
            d = json.load(open(os.path.join(SRC, name), encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict) or d.get("idea_id"):      # copie degli MKO → Trading Ideas
            continue
        t = _ts(d.get("saved_at") or d.get("timestamp"))
        if t is None or t < cut:
            continue
        if not d.get("direction") or d.get("entry") in (None, "") or d.get("sl") in (None, ""):
            continue
        rec = {k: d.get(k) for k in KEEP if d.get(k) not in (None, "", "—")}
        rec["file"] = name
        rec["source"] = _source(name, d)
        rec["saved_at"] = t.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["outcome"] = str(d.get("outcome") or "open").lower()
        for k in ("market_context", "ew_context", "pattern_desc"):
            if isinstance(rec.get(k), str) and len(rec[k]) > 400:
                rec[k] = rec[k][:400].rsplit(" ", 1)[0] + "…"
        out.append(rec)
    out.sort(key=lambda r: r["saved_at"], reverse=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    new = json.dumps(out, ensure_ascii=False, indent=1)
    old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if new != old:
        open(OUT, "w", encoding="utf-8").write(new)
    print(f"live_setups/index.json: {len(out)} setup (ultimi {LOOKBACK_DAYS} giorni)")


if __name__ == "__main__":
    build()
