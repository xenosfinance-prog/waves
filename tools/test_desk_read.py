"""30/12/2026: con "Expiry roll" il motivo del bias non deve dire "open interest little changed".
Lancio: python tools/test_desk_read.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import desk_read  # noqa: E402
import page_i18n  # noqa: E402


def test():
    # Brent 29/12/2026: −0.92%, OI −4.0k (−2.9%) tutto sul contratto in scadenza
    _, _, why = desk_read.bias_flow({"key": "ng", "flow": "Expiry roll", "price_chg": -0.92, "oi_chg": -4000, "vol_ratio": 0.8})
    txt = [w for _, w in why]
    assert "price down; open-interest change is the expiry roll" in txt, txt
    assert not any("little changed" in w for w in txt), txt
    assert page_i18n.why_it(txt[0]).startswith("prezzo in discesa; la variazione di open interest è il roll")
    # OI davvero sotto soglia, nessun roll: frase di prima
    _, _, why = desk_read.bias_flow({"key": "ng", "flow": "", "price_chg": 0.8, "oi_chg": 300, "vol_ratio": 1.0})
    assert [w for _, w in why][0] == "price up with open interest little changed"
    _, _, why = desk_read.bias_flow({"key": "ng", "flow": "", "price_chg": -0.8, "oi_chg": None, "vol_ratio": 1.0})
    assert [w for _, w in why][0] == "price down without an open-interest reading"



def test_roll_without_oi():
    """02/01/2027: roll di scadenza con OI n/a → nei fatti per l'AI nessuna "open-interest change"."""
    r = {"key": "hg", "name": "Copper", "price_chg": 10.06, "oi_chg": None, "oi_total": 299870, "vol_ratio": 1.3,
         "flow": "", "structure": "contango", "m1": "HGH27", "m2": "HGJ27", "m6": "HGQ27", "spread_m1m2": -0.029,
         "spread_m1m6": -0.135, "spread_m1m6_chg": -0.0095, "dec": 4, "unit": "$/lb", "top_oi_move": None,
         "rolling": ["HGF27", "HGG27"], "m1_price": 6.031, "m1_chg": 10.06, "active": "HGH27", "active_price": 6.031}
    f = [x for x in desk_read.flow_facts([r]) if "Copper" in x][0]
    assert "open-interest change reflects the roll" not in f and "HGF27, HGG27 are near expiry" in f, f
    r["oi_chg"] = 1200
    f = [x for x in desk_read.flow_facts([r]) if "Copper" in x][0]
    assert "reflects the roll" in f


if __name__ == "__main__":
    test()
    test_roll_without_oi()
    print("ok")
