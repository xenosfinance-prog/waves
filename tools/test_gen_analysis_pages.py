"""28/12/2026: il testo AI non deve attribuire all'onda di Elliott la direzione del bias quando è opposta
(DAX: "The overall bullish bias is underpinned by Minor Wave 3" con l'onda 3 ribassista).
Lancio: python tools/test_gen_analysis_pages.py"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location("gap", os.path.join(HERE, "gen_analysis_pages.py"))
gap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gap)

DAX = {"live": 26314.42, "indicators": {},
       "elliott": {"wave": "3", "desc": "Wave 3 — impulse in progress (bearish view)", "invalidation": 26419.69}}
DAX_SUMMARY = ("DAX 40 trades at 26,314.42, marking a 1.4% gain on the day. Price sits comfortably above the "
               "previous day's high of 26,069 after climbing from the swing low of 25,842.73 to 26,419.69. "
               "The overall bullish bias is underpinned by Minor Wave 3 in progress on the 4-hour chart, "
               "which maintains an invalidation level at 26,419.69.")


def test_direction():
    assert gap._ew_dir(DAX["elliott"], DAX["live"]) == "down"
    assert gap._ew_dir({"desc": "Wave iii — impulse in progress (bullish view)"}, 1) == "up"
    assert gap._ew_dir({"desc": "Wave v — final impulse (no directional view)", "invalidation": 2.5}, 3) is None
    assert gap._ew_dir({"desc": "Wave 3", "invalidation": 110}, 100) == "down"      # senza vista: dall'invalidazione
    assert gap._ew_dir(None, 100) is None


def test_wrong_direction_flagged():
    errs = gap._ai_ew_dir_errors(DAX_SUMMARY, DAX)
    assert len(errs) == 1 and "bearish" in errs[0], errs


def test_correct_or_conditional_not_flagged():
    ok = [
        "On the 4-hour chart, the Minor Wave 3 impulse remains in progress with its invalidation at 26,419.69.",
        "The 4-hour Elliott count points the other way: wave 3 is bearish below 26,419.69.",
        "Despite the bullish bias, wave 3 on the 4-hour chart keeps a bearish structure.",
        "A break above 26,419.69 would invalidate wave 3 and turn the 4-hour count bullish.",
        "Price holds above all key moving averages, keeping the bullish tone intact.",   # niente onda
    ]
    for s in ok:
        assert gap._ai_ew_dir_errors(s, DAX) == [], s
    bull = {"live": 5.49, "elliott": {"wave": "iii", "desc": "Wave iii — impulse in progress (bullish view)",
                                       "invalidation": 5.409}}
    assert gap._ai_ew_dir_errors("Wave iii on the 4-hour chart keeps the bullish structure intact.", bull) == []
    assert gap._ai_ew_dir_errors("The bearish bias is confirmed by wave iii on the 4-hour chart.", bull)
    assert gap._ai_ew_dir_errors("Bearish wave talk.", {"live": 1, "elliott": None}) == []


def test_fix_ai_drops_section_and_restates_wave():
    ai = {"headline": "DAX 40 Presses Resistance as Minor Wave 3 Continues", "summary": DAX_SUMMARY,
          "trend": "Price holds above all key moving averages.", "momentum": "", "structure": "", "outlook": ""}
    out = gap._fix_ai(ai, dict(DAX, change_pct_day=1.4), "Indices", "DAX 40", 2)
    assert "underpinned" not in out["summary"]
    assert "wave 3" in out["summary"] and "below 26,419.69" in out["summary"], out["summary"]
    assert out["trend"]


def test_bad_tick():
    """31/12/2026: rame +16.75% (6.4230) con ATR oraria 0.092 e volume ×0.38 = dato sbagliato."""
    cu = {"live": 6.423, "atr": 0.092, "change_pct_day": 16.75, "indicators": {"volume_ratio": 0.38}}
    assert gap._bad_tick(cu)
    assert not gap._bad_tick({**cu, "change_pct_day": 0.57})                          # giorno normale
    assert not gap._bad_tick({**cu, "indicators": {"volume_ratio": 2.4}})             # crollo vero, con volume
    assert not gap._bad_tick({"live": 2.75, "atr": 0.05, "change_pct_day": 9.0,       # gas: 5 ATR, plausibile
                              "indicators": {"volume_ratio": 0.8}})
    assert not gap._bad_tick({"live": 1, "atr": None, "change_pct_day": 20})
    # 1/1/2027: stesso +9% già nella pagina precedente (6.0360) → nessun salto, la pagina si rigenera
    hg = {"live": 6.026, "atr": 0.0615, "change_pct_day": 9.36, "indicators": {"volume_ratio": 0.28}}
    assert gap._bad_tick(hg)
    assert not gap._bad_tick(hg, prev=6.036)
    assert gap._bad_tick(cu, prev=5.477)                                             # salto vero sulla pagina


def test_prev_live():
    px = gap._prev_live("copper")                                                    # pagina pubblicata
    assert px is None or (isinstance(px, float) and px > 0)
    assert gap._prev_live("does-not-exist") is None


if __name__ == "__main__":
    test_direction()
    test_wrong_direction_flagged()
    test_correct_or_conditional_not_flagged()
    test_fix_ai_drops_section_and_restates_wave()
    test_bad_tick()
    test_prev_live()
    print("ok")
