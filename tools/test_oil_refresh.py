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
        assert not OH.refresh_eia(NOW, lambda: _rep("2026-12-18"), EV)                    # non ancora uscito
        assert not OH.refresh_eia(NOW, lambda: _rep("2026-12-25", "cushing"), EV)         # incompleto
        assert not OH.refresh_eia(datetime(2026, 12, 29, tzinfo=timezone.utc), lambda: 1 / 0)   # troppo presto
        assert json.load(open(p)) == base
        assert OH.refresh_eia(NOW, lambda: _rep("2026-12-25"), EV)
        st = json.load(open(p))
        assert st["rep"]["week_ending"] == "2026-12-25" and st["forecast"] == -2.1
        assert st["last_week"] == "2026-12-18" and st["posted_at"] == "x"                 # /eia può ancora inviarlo
    finally:
        OH.ROOT = old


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
    test_refresh(); test_settlement(); print("ok")
