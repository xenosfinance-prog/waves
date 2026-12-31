"""26/12/2026: nessuna seduta nuova (Natale) → il run non deve ripubblicare la seduta precedente.
Lancio: python tools/test_gen_futures_flow.py"""
import importlib.util
import os

spec = importlib.util.spec_from_file_location("ff", os.path.join(os.path.dirname(__file__), "gen_futures_flow.py"))
ff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ff)


def _snap(px, vol, oi):
    return {k: [{"sym": f"{k}1", "price": px, "vol": vol, "oi": oi},
                {"sym": f"{k}2", "price": px + 1, "vol": vol // 2, "oi": oi // 2}] for k in "abcdefgh"}


def test():
    prev = _snap(80.93, 1000, 50000)
    assert ff.no_new_session(_snap(80.93, 1000, 50000), prev)          # festivo: tutto identico
    assert not ff.no_new_session(_snap(81.10, 1200, 50300), prev)      # seduta normale
    part = _snap(80.93, 1000, 50000)
    part["a"][0]["vol"] = 1                                            # 7 su 8 fermi (come il 26/12)
    assert ff.no_new_session(part, prev)
    for k in "abc":
        part[k][0]["price"] = 79.0                                     # 5 su 8 fermi: seduta vera
    assert not ff.no_new_session(part, prev)
    assert not ff.no_new_session(prev, None)


def test_oi_missing():
    """31/12/2026: OI 0 su tutti i contratti → dato mancante (prima: -100% e "Long liquidation")."""
    prev = _snap(80.93, 1000, 50000)
    zero = _snap(78.0, 900, 0)
    assert ff.oi_missing(zero, prev)
    assert not ff.oi_missing(_snap(78.0, 900, 50300), prev)
    assert not ff.oi_missing(zero, None)
    ff.carry_oi(zero, prev)
    assert all(r["oi"] == p["oi"] for k in zero for r, p in zip(zero[k], prev[k]))
    assert ff.oi_not_updated(zero, prev)          # dopo il riporto: OI fermo → n/a
    assert ff.quadrant(-3.2, None, 0) == ""


if __name__ == "__main__":
    test()
    test_oi_missing()
    print("ok")
