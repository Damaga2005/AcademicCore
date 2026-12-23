"""Genera ``tests/fixtures/dl13_vocabulario_es.json``: cada palabra de los textos españoles del
catálogo digital (``ui/textos_digital.ES``), clasificada en «española» (no es inglés) o
«neutra» (también inglés, sigla, símbolo o identificador), con un oráculo independiente del
catálogo: las frecuencias de ``wordfreq`` (Speer et al., corpus de varias fuentes).

Regla: española si ``zipf_es >= 1.5``, ``zipf_en < 2.5`` y ``zipf_es > zipf_en + 1``; más las
palabras con tilde o ñ que no son inglés. El resto, neutra. Se excluye la sintaxis que se
escribe en español también en inglés (``SINTAXIS`` de ``test_dl13_idioma_en``).

Uso (necesita ``pip install wordfreq``; solo para regenerar, las pruebas leen el JSON):

    python tools/dl13_vocabulario_es.py
"""

from __future__ import annotations

import json
import sys
from importlib.metadata import version
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "tests")]

from test_dl13_idioma_en import SINTAXIS
from test_dl13_vocabulario_es import palabras
from wordfreq import zipf_frequency

from academic_core.ui import textos_digital as TX

#: palabras que el oráculo toma por españolas y son inglés técnico o símbolos
INGLES_TECNICO = {"subnormal", "tcq", "booth", "gray", "mealy", "moore"}


def clasificar() -> dict:
    voc = sorted({p.lower() for v in TX.ES.values() for p in palabras(v)})
    esp, neu = [], []
    for w in voc:
        ze, zn = zipf_frequency(w, "es"), zipf_frequency(w, "en")
        tilde = any(c in w for c in "áéíóúñü")
        espanola = (ze >= 1.5 and zn < 2.5 and ze > zn + 1) or (tilde and zn < 2.5)
        (esp if espanola and w not in SINTAXIS and w not in INGLES_TECNICO else neu).append(w)
    return {"generado_con": f"wordfreq {version('wordfreq')}",
            "regla": "zipf_es >= 1.5 y zipf_en < 2.5 y zipf_es > zipf_en + 1, o con tilde/ñ y zipf_en < 2.5",
            "espanol": esp, "neutras": neu}


if __name__ == "__main__":
    d = clasificar()
    (RAIZ / "tests" / "fixtures" / "dl13_vocabulario_es.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(d['espanol'])} españolas, {len(d['neutras'])} neutras")
