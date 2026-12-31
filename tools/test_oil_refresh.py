"""31/12/2026: report EIA aggiornato sul sito anche senza invio su Telegram; variazione WTI/Brent sul settlement.
Lancio: python tools/test_oil_refresh.py"""
import copy
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import gen_analysis_pages as G  # noqa: E402
import gen_oil_hub as OH  # noqa: E402

NOW = datetime(2026, 12, 31, 15, tzinfo=timezone.utc)
EV = [{"event": "Crude Oil Inventories", "country": "USD", "time": "2026-12-30T15:30:00Z", "estimate": "-2.1M"}]


def _rep(week, drop=None):
    st = {k: {"period": week, "value": 1.0, "change": 1.0} for k in OH.EIA_KEYS if k != drop}
    return {"week_ending": week, "stats": st, "crude_history": [{"period": week, "value": 1.0}]}


def test_refresh():
    old, OH.ROOT = OH.ROOT, tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(OH.ROOT, "data"))
        p = os.path.join(OH.ROOT, OH.EIA_FILE)
        base = {"last_week": "2026-12-18", "posted_at": "x", "forecast": None, "rep": _rep("2026-12-18")}
        json.dump(base, open(p, "w"))
        none = lambda: {}  # noqa: E731
        assert not OH.refresh_eia(NOW, lambda: _rep("2026-12-18"), EV, none)                    # non ancora uscito
        assert not OH.refresh_eia(NOW, lambda: _rep("2026-12-25", "cushing"), EV, none)         # incompleto
        assert not OH.refresh_eia(datetime(2026, 12, 29, tzinfo=timezone.utc), lambda: 1 / 0, EV, lambda: 1 / 0)   # troppo presto
        assert json.load(open(p)) == base
        # Worker in errore → file ufficiali
        assert OH.refresh_eia(NOW, lambda: {"error": "x"}, EV, lambda: _rep("2026-12-25"))
        st = json.load(open(p))
        assert st["rep"]["week_ending"] == "2026-12-25" and st["forecast"] == -2.1
        assert st["last_week"] == "2026-12-18" and st["posted_at"] == "x"                 # /eia può ancora inviarlo
    finally:
        OH.ROOT = old


def test_official():
    from datetime import timedelta
    csv = "Release_Date,Date,Description,Sourcekey,Frequency,Value,Units,Suppression_Flag\n" + "".join(
        f"2026-12-30,2026-12-25,x,{k},{f},{v},u,\n" for k, _, _ in OH.EIA_IR.values() for f, v in (("Weekly", 110.0), ("4-Week", 9.0)))
    rows, d = "", datetime(2026, 12, 18)
    while d.year > 2019:                       # 100 fisso, 90 nella settimana prima di Natale di ogni anno
        near = min(abs((d - datetime(y, 12, 25)).days) for y in range(2020, 2026))
        rows += f"<tr><td>{d:%Y-%b}</td><td>{d:%m/%d}</td><td>{'1,00' if near <= 3 else '90'}{'0' if near <= 3 else ''}</td></tr>"
        d -= timedelta(days=7)
    rep = OH.eia_official(None, lambda url, **kw: csv if url.endswith(".csv") else rows)
    assert rep["week_ending"] == "2026-12-25" and not OH._eia_bad(rep) and len(rep["crude_history"]) == 52
    c = rep["stats"]["crude"]
    assert (c["value"], c["prev"], c["change"]) == (110.0, 90.0, 20.0), c
    assert c["level_5y_avg"] == 1000.0 and c["change_5y_avg"] == 910.0, c


def test_settlement():
    ff = {"session": "2026-12-30", "products": [{"key": "cl", "active_price": 76.36}]}
    d = {"live": 81.06, "change_pct_day": 2.23}
    x = copy.copy(d); G._settle_change("wti-crude-oil", x, ff, NOW); assert x["change_pct_day"] == 6.16, x
    x = copy.copy(d); G._settle_change("wti-crude-oil", x, dict(ff, session="2026-12-29"), NOW); assert x == d
    x = copy.copy(d); G._settle_change("gold", x, ff, NOW); assert x == d
    # domenica sera: la seduta precedente è venerdì
    x = copy.copy(d)
    G._settle_change("wti-crude-oil", x, dict(ff, session="2026-12-18"), datetime(2026, 12, 21, 0, tzinfo=timezone.utc))
    assert x["change_pct_day"] == 6.16


if __name__ == "__main__":
    test_refresh(); test_official(); test_settlement(); print("ok")
