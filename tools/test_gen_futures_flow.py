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


if __name__ == "__main__":
    test()
    print("ok")
