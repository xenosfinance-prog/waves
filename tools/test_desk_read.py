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


if __name__ == "__main__":
    test()
    print("ok")
