"""DL-13 corte 24: **todas** las plantillas del dominio digital se ven renderizadas, también
las que ninguna prueba del motor llega a instanciar (580 en la batería del corte 23).

Cada plantilla se instancia con campos de prueba (un número con decimales y miles, y un texto
en mayúsculas que no es de ningún idioma) y se muestra en español y en inglés con
``TX.mensaje``. Comprueba, sin depender del motor que la usa:

- que se renderiza sin error y sin campos ``{…}`` sin rellenar;
- que en español es exactamente la plantilla con sus campos (el texto de siempre);
- que en inglés es la plantilla inglesa con sus campos, con el número de la región, y sin
  palabras españolas (detector de ``test_dl13_idioma_en``).

No comprueba que el motor llame a cada plantilla con los campos correctos ni que la frase
tenga sentido con datos reales: eso lo ven las pruebas del motor y las auditorías.
"""

from __future__ import annotations

import string
from decimal import Decimal

import pytest
from test_dl13_idioma_en import restos

from academic_core.domain.digital import mensajes as MM
from academic_core.ui import textos_digital as TX
from academic_core.ui.regional import numero

NUM = Decimal("1234.5")
TXT = "ZQX"


def _campos(plantilla: str) -> list[str]:
    return [f for _, f, _, _ in string.Formatter().parse(plantilla) if f is not None]


def _instancia(clave: str):
    fs = sorted(set(_campos(MM.PLANTILLAS[clave])))
    valores = {f: (NUM if i % 2 == 0 else TXT) for i, f in enumerate(fs)}
    return MM.m(clave, **valores), valores


def _sin_campos_huerfanos(texto: str, plantilla: str) -> bool:
    # una llave sola solo puede venir de una doblada en la plantilla ({{ → {)
    return texto.count("{") <= plantilla.count("{{") and texto.count("}") <= plantilla.count("}}")


@pytest.fixture(scope="module")
def todas():
    for n in TX.MODULOS_CON_PLANTILLAS:
        __import__(n)
    return sorted(MM.PLANTILLAS)


def test_inventario(todas):
    assert len(todas) >= 2795
    assert {f"mensaje.{k}" for k in todas} <= set(TX.TEXTOS["en"])


def test_todas_en_espanol(todas):
    TX.usar("es")
    malas = []
    for k in todas:
        x, valores = _instancia(k)
        esperado = MM.PLANTILLAS[k].format(**{f: numero(v) if isinstance(v, Decimal) else v
                                               for f, v in valores.items()})
        r = TX.mensaje(x)
        if r != esperado or not _sin_campos_huerfanos(r, MM.PLANTILLAS[k]):
            malas.append((k, r[:80], esperado[:80]))
    assert not malas, malas[:20]


def test_todas_en_ingles(todas):
    TX.usar("en")
    try:
        malas, con_espanol = [], []
        for k in todas:
            x, valores = _instancia(k)
            en = TX.TEXTOS["en"][f"mensaje.{k}"]
            esperado = en.format(**{f: numero(v) if isinstance(v, Decimal) else v
                                    for f, v in valores.items()})
            r = TX.mensaje(x)
            if r != esperado or not _sin_campos_huerfanos(r, en):
                malas.append((k, r[:80]))
            if restos(r):
                con_espanol.append((k, restos(r), r[:80]))
    finally:
        TX.usar("es")
    print(f"\n{len(todas)} plantillas renderizadas en inglés")
    assert not malas, malas[:20]
    assert not con_espanol, con_espanol[:20]


def test_el_numero_lleva_la_region(todas):
    """Al menos una plantilla con campo: el número sale con el formato de la región en uso
    (no ``1234.5`` sin más), en los dos idiomas."""
    con_campo = [k for k in todas if _campos(MM.PLANTILLAS[k])]
    assert len(con_campo) > 1000
    x, _ = _instancia(con_campo[0])
    for idioma in ("es", "en"):
        TX.usar(idioma)
        try:
            assert numero(NUM) in TX.mensaje(x)
        finally:
            TX.usar("es")


def test_llaves_dobladas_sin_campos_salen_sencillas():
    """Defecto del corte 23 encontrado aquí: una plantilla **sin campos** con llaves dobladas
    (12: descripciones de contenidos del proyecto y ayuda MSI) se mostraba con ``{{ }}``
    porque ``TX.mensaje`` no le aplicaba ``format``."""
    from academic_core.application import digital_proyectos as P

    x = P.TIPOS_CONTENIDO["banco_pruebas"]
    assert "{{" in MM.PLANTILLAS[x.clave]
    for idioma in ("es", "en"):
        TX.usar(idioma)
        try:
            r = TX.mensaje(x)
        finally:
            TX.usar("es")
        assert "{{" not in r and "{" in r
    assert TX.mensaje(x) == str(x)
