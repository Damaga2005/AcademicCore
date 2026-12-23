"""DL-13 corte 24: detector de español **exhaustivo sobre el vocabulario del catálogo**.

El detector de ``test_dl13_idioma_en`` usa una lista fija de ~150 palabras. Este usa **todas**
las palabras de los textos españoles del catálogo digital, clasificadas por un oráculo
independiente (frecuencias de ``wordfreq`` en español y en inglés, ver
``tools/dl13_vocabulario_es.py``) en «españolas» y «neutras» (también inglés, siglas,
identificadores). Así:

- un texto español que se quedara sin traducir en el catálogo inglés se detecta, sea cual sea
  la palabra (todas sus palabras están clasificadas);
- si se añade al catálogo un texto con una palabra nueva, la prueba de inventario falla hasta
  regenerar la clasificación (no puede quedar una palabra sin clasificar).

Límites: la clasificación depende de las frecuencias del oráculo (una palabra española que
también es inglesa frecuente, como «error» o «general», cuenta como neutra); las palabras
pegadas a identificadores (``simular_ciclos``, ``mathlab.codigos``) son código y no cuentan.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from academic_core.ui import textos_digital as TX

DATOS = Path(__file__).parent / "fixtures" / "dl13_vocabulario_es.json"
#: lo que no es texto para leer: «citas», `código`, {campos}
_QUITAR = re.compile(r"«[^»]*»|``[^`]*``|`[^`]*`|\{[^}]*\}")
#: una palabra suelta, no pegada a un identificador (letras, _, ., /, \\ o cifras alrededor)
_PALABRA = re.compile(r"(?<![\w./\\])[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+(?![\w/\\]|\.\w)")


def palabras(texto: str) -> list[str]:
    return _PALABRA.findall(_QUITAR.sub(" ", texto))


def _vocabulario() -> dict:
    return json.loads(DATOS.read_text(encoding="utf-8"))


def test_toda_palabra_del_catalogo_esta_clasificada():
    v = _vocabulario()
    clasificadas = set(v["espanol"]) | set(v["neutras"])
    assert not set(v["espanol"]) & set(v["neutras"])
    sueltas = sorted({p.lower() for t in TX.ES.values() for p in palabras(t)} - clasificadas)
    assert not sueltas, f"regenerar con tools/dl13_vocabulario_es.py: {sueltas[:30]}"
    assert len(v["espanol"]) > 1000


def test_el_detector_ve_codigo_y_palabras():
    assert palabras("simulate it by cycles (simular_ciclos)") == ["simulate", "it", "by", "cycles"]
    assert palabras("from mathlab.codigos.sindrome") == ["from"]
    assert palabras("la tabla, de verdad.") == ["la", "tabla", "de", "verdad"]
    assert palabras("«circuito» `salida` {campo} entrada") == ["entrada"]


def test_ningun_texto_ingles_tiene_palabras_del_vocabulario_espanol():
    esp = set(_vocabulario()["espanol"])
    malos = {}
    for k, t in TX.TEXTOS["en"].items():
        r = [p for p in palabras(t) if p.lower() in esp and not p.isupper()]
        if r:
            malos[k] = r
    assert not malos, list(malos.items())[:20]


def test_el_detector_detecta_el_catalogo_espanol():
    """Control: el mismo detector sobre el catálogo español marca casi todas sus entradas
    con texto (si no, el vocabulario estaría vacío o mal hecho)."""
    esp = set(_vocabulario()["espanol"])
    con_texto = [t for t in TX.ES.values() if re.search(r"[a-zá-ú]{4}", t)]
    marcadas = [t for t in con_texto if any(p.lower() in esp for p in palabras(t))]
    assert len(marcadas) > 0.8 * len(con_texto)
