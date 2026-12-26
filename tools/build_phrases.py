#!/usr/bin/env python3
"""
XenosFinance — genera /i18n/phrases/<lingua>.js (2026-12-19).

Frasi tradotte a mano (testo inglese esatto → traduzione). xf-translate.js le usa
PRIMA del dizionario e del traduttore automatico, in tutte le pagine.
Fonti: tools/phrases_src/
  it_common_cal.py  elementi comuni + calendario economico (IT)
  it_ew1.py, it_ew2.py  pagina Elliott Wave (IT)
  guide.py          guida gratuita in PDF, pagina Education (IT/ES/RU/UK)
  short_other.py    etichette brevi ES/RU/UK + testi da non tradurre (ALL)
Uso: python tools/build_phrases.py
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "phrases_src")
IT = {}
for f in ["it_common_cal.py", "it_ew1.py", "it_ew2.py"]:
    g = {}; exec(open(os.path.join(SRC, f), encoding="utf-8").read(), g); IT.update(g["IT"])
g = {}; exec(open(os.path.join(SRC, "short_other.py"), encoding="utf-8").read(), g)
OTHER, ALL = g["OTHER"], g["ALL"]
g = {}; exec(open(os.path.join(SRC, "guide.py"), encoding="utf-8").read(), g)
IT.update(g["GUIDE"]["it"])
for _l in OTHER: OTHER[_l].update(g["GUIDE"].get(_l, {}))
out_dir = os.path.join(ROOT, "i18n", "phrases")
os.makedirs(out_dir, exist_ok=True)
head = ("// XenosFinance — frasi tradotte a mano (2026-12-19). Hanno la precedenza sul traduttore automatico\n"
        "// (xf-translate.js). Chiave = testo inglese esatto (spazi normalizzati). \"all\" = testi che non si traducono.\n"
        "// Generato da tools/build_phrases.py: modificare tools/phrases_src/, non questo file.\n")
for lang, d in {"it": IT, **OTHER}.items():
    body = ("(function(){var P=window.XF_PHRASES=window.XF_PHRASES||{};\n"
            f"P[{json.dumps(lang)}]=" + json.dumps(d, ensure_ascii=False, indent=0, sort_keys=True) + ";\n"
            "P.all=P.all||" + json.dumps({k: None for k in ALL}, ensure_ascii=False) + ";\n})();\n")
    with open(os.path.join(out_dir, f"{lang}.js"), "w", encoding="utf-8") as fh:
        fh.write(head + body)
    print(lang, len(d))
