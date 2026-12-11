"""DL-13 corte 23: lo que el corte 22 dejó sin demostrar en las plantillas.

Cada prueba usa un idioma de prueba (cada plantilla entre corchetes, ``[...]``): un texto que
sale con la plantilla se ve entre corchetes; uno que se quedó en español plano, no. Así se
comprueba que el texto *se traduciría*, sin depender de ninguna traducción concreta.

- recortes de las trazas (``Recorte``/``recorta``) y los informes partidos en líneas;
- nombres de las clases de estímulo en las trazas E0;
- la ayuda de los componentes MSI (sus docstrings) como plantillas;
- regresiones de los textos que el corte 23 pasó a plantilla: el sello de la reducción, las
  etiquetas de versión, el enunciado de un ejercicio guardado, los tipos de contenido, el
  tramo de la onda y palabras sueltas que iban como dato («ninguno», «expresión»,
  «estático», «función», «constante»...).
"""

from __future__ import annotations

import json
import pickle
from decimal import Decimal

import pytest

from academic_core.domain.digital import mensajes as MM
from academic_core.ui import textos_digital as TX


@pytest.fixture
def corchetes():
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        yield
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


# -- recortes y líneas -----------------------------------------------------------------------

def _largo(n: int = 100):
    return MM.lineas([MM.m("dd.bool.simplify.w.ninguno")] * n)


def test_recorta_deja_igual_lo_que_cabe():
    x = MM.m("dd.bool.simplify.w.ninguno")
    assert MM.recorta(x) is x
    assert MM.recorta("a" * 500) == "a" * 500


def test_recorte_en_espanol_es_el_corte_de_siempre():
    x = _largo()
    r = MM.recorta(x)
    assert isinstance(r, MM.Recorte)
    assert str(r) == str(x)[:497] + "…"
    assert len(r) == 498
    assert pickle.loads(pickle.dumps(r)) == r
    assert pickle.loads(pickle.dumps(r)).texto == x


def test_recorte_se_traduce_y_se_recorta_despues(corchetes):
    x = _largo()
    r = MM.recorta(x)
    entero = TX.mensaje(x)
    assert entero.startswith("[ninguno]\n[ninguno]")
    assert TX.mensaje(r) == entero[:497] + "…"
    # con un texto traducido que sí cabe, no se recorta
    corto = MM.Recorte(MM.m("dd.bool.simplify.w.ninguno"), 500, 497)
    assert TX.mensaje(corto) == "[ninguno]"


def test_partir_lineas_guarda_las_plantillas(corchetes):
    x = MM.lineas([MM.m("dd.bool.simplify.w.ninguno"), MM.m("dd.testbench.w.expresion")])
    partes = MM.partir_lineas(x)
    assert partes == ["ninguno", "expresión"] == str(x).split("\n")
    assert [TX.mensaje(p) for p in partes] == ["[ninguno]", "[expresión]"]
    # un texto plano, o un compuesto con saltos dentro de sus partes: el split de siempre
    assert MM.partir_lineas("a\nb") == ["a", "b"]
    y = MM.lineas(["a\nb", "c"])
    assert MM.partir_lineas(y) == ["a", "b", "c"]


# -- nombres de las clases de estímulo --------------------------------------------------------

def test_clase_de_estimulo_con_plantilla(corchetes):
    from academic_core.domain.circuits.digital.core import LogicState
    from academic_core.domain.circuits.digital.stimuli import (
        ConstantStimulus,
        ToggleStimulus,
    )
    from academic_core.domain.execution import digital as XD

    c = ConstantStimulus("s1", "n1", LogicState.HIGH)
    t = ToggleStimulus("s2", "n1", LogicState.LOW, Decimal(0), Decimal(10), 3)
    for x, n in ((c, "ConstantStimulus"), (t, "ToggleStimulus")):
        k = XD._clase(x)
        assert k == n and isinstance(k, MM.Mensaje)
        assert TX.mensaje(k) == f"[{n}]"

    class Otro:
        pass
    assert XD._clase(Otro()) == "Otro" and not isinstance(XD._clase(Otro()), MM.Mensaje)


# -- ayuda de los componentes MSI -------------------------------------------------------------

def test_la_ayuda_msi_son_plantillas():
    from academic_core.domain.digital import msi as M

    TX.TEXTOS["vacio"] = {}
    try:
        falt = set(TX.faltan("vacio"))
    finally:
        del TX.TEXTOS["vacio"]
    claves = {f"mensaje.dd.msi.doc.{t}" for t in M.CATALOGO}
    assert len(claves) == len(M.CATALOGO) >= 37
    assert claves <= falt                   # un idioma nuevo tiene que traducirlas todas
    assert claves <= set(TX.TEXTOS["en"])   # y el inglés las tiene


def test_ayuda_msi_y_dialogo_en_el_idioma(corchetes):
    from academic_core.domain.digital import msi as M
    from academic_core.ui.digital_editor import _resumen_msi

    for t in M.CATALOGO:
        d = M.ayuda_doc(t)
        assert str(d) == " ".join((M.CATALOGO[t].__doc__ or "").split())
        r = _resumen_msi(t)
        assert r.startswith("[") and len(r) <= 160
        assert TX.mensaje(M.ayuda(t)).startswith("[")
    assert _resumen_msi("NO_EXISTE") == ""


# -- regresiones de los textos pasados a plantilla en el corte 23 -----------------------------

def test_sello_de_la_reduccion(corchetes):
    from academic_core.application import digital_lab as L

    v = L.reducir("A·B + A·B'")
    assert TX.mensaje(v.sello).startswith("[")          # el sello se traduce
    TX.usar("es")
    assert TX.mensaje(v.sello) == str(v.sello)


def test_sello_texto_igual_que_as_text():
    from academic_core.application import digital_lab as L

    v = L.reducir("A + A")
    # en español, el mismo texto que ``Seal.as_text()``
    from academic_core.domain.execution.digital_logica import resolver_simplificacion
    r = resolver_simplificacion("A + A", "sop")[0]
    assert str(v.sello) == r.resultado_contrato().sello.as_text()


def test_etiquetas_y_nota_de_version(corchetes):
    from academic_core.application import digital_proyectos as P

    for et in ("manual", "autoguardado", "antes de borrar", "restaurada"):
        x = P._etiqueta(et)
        assert x == et and TX.mensaje(x) == f"[{et}]"
    assert P._etiqueta("mi etiqueta") == "mi etiqueta"
    n = P._nota_guardada("restaurada", "desde la versión 3")
    assert n == "desde la versión 3" and TX.mensaje(n).startswith("[")
    # la nota que escribe la persona, tal cual
    assert TX.mensaje(P._nota_guardada("manual", "desde la versión 3")) == "desde la versión 3"


def test_enunciado_de_un_ejercicio_guardado(corchetes):
    from academic_core.application.digital_ejercicios import DigitalExercisesService

    svc = DigitalExercisesService()
    vistos = 0
    for plantilla, _ in svc.plantillas():
        g = svc.genera(plantilla, 11, 1)
        crudo = json.loads(json.dumps(g, ensure_ascii=False, default=str))
        assert type(crudo["enunciado"]) is str            # el JSON lo deja en texto plano
        e = svc.enunciado(crudo)
        assert e == g["enunciado"]
        if isinstance(g["enunciado"], MM.Mensaje):
            assert isinstance(e, MM.Mensaje) and TX.mensaje(e).startswith("[")
            vistos += 1
    assert vistos >= 5
    # uno cambiado a mano, o que no es generado: tal cual
    crudo["enunciado"] = "otro enunciado"
    assert svc.enunciado(crudo) == "otro enunciado"
    assert svc.enunciado({"id": "of:x", "enunciado": "e"}) == "e"
    assert svc.enunciado({"id": "gen:no_existe:1:3", "enunciado": "e"}) == "e"


def test_tipos_de_contenido(corchetes):
    pytest.importorskip("PySide6")
    from academic_core.ui.digital_ejercicios_view import _tipo

    for t in ("expresion", "banco_pruebas", "fsm", "informe", "calculadora"):
        assert _tipo(t).startswith("[")
    assert _tipo("otro") == "otro"


def test_tramo_de_la_onda(corchetes):
    assert TX.t("onda.tramo", v="1", a="0", b="5") == "[1 de 0 a 5]"


def test_palabras_sueltas_como_plantilla(corchetes):
    from academic_core.domain.digital.boolean import techmap as TM
    from academic_core.domain.digital.digital2 import carreras as CA

    for w in ("estático", "dinámico", "función", "lógico"):
        assert CA.nombre(w) == w and TX.mensaje(CA.nombre(w)) == f"[{w}]"
    assert CA.nombre("otra") == "otra" and TX.mensaje(CA.nombre("otra")) == "otra"
    for w, k in TM._TIPO_ENTRADA.items():
        assert MM.m(k) == w and TX.mensaje(MM.m(k)) == f"[{w}]"


def test_ninguno_en_el_aviso_de_indiferentes(corchetes):
    from academic_core.domain.digital.boolean.simplify import simplificar_funcion

    r = simplificar_funcion(["A", "B"], [3], [0])
    # mínima A·B: ningún indiferente se toma como 1
    avisos = [a for a in r.avisos
              if getattr(a, "clave", "") == "dd.bool.simplify.indiferentes_tomados_como_1"]
    assert len(avisos) == 1 and "ninguno" in avisos[0]
    txt = TX.mensaje(avisos[0])
    assert "[ninguno]" in txt and "ninguno" not in txt.replace("[ninguno]", "")


def test_motor_expresion_del_banco(corchetes):
    from academic_core.domain.digital import testbench as TB

    inf = TB.InformeBanco.__new__(TB.InformeBanco)
    object.__setattr__(inf, "motor", "expresión")
    assert inf.nombre_motor == "expresión" and TX.mensaje(inf.nombre_motor) == "[expresión]"
    object.__setattr__(inf, "motor", "F8-Q")
    assert inf.nombre_motor == "F8-Q"


# -- palabras sueltas como campo (``palabra``) -----------------------------------------------

def test_palabra_solo_las_del_vocabulario(corchetes):
    for p in MM.PALABRAS:
        x = MM.palabra(p)
        assert x == p and isinstance(x, MM.Mensaje) and TX.mensaje(x) == f"[{p}]"
    # lo demás, tal cual: un nombre de la persona, un dato, otra palabra
    for p in ("clk", "otra", "Columnas", "", 3):
        assert not isinstance(MM.palabra(p), MM.Mensaje)
    assert TX.mensaje(MM.m("ieee.banderas", lista="x")) == "[banderas: x]"


def test_palabras_del_motor_en_ingles():
    from academic_core.domain.digital.boolean import truth as TT
    from academic_core.domain.digital.calc import ieee754 as IE
    from academic_core.errors import AcademicCoreError

    TX.usar("en")
    try:
        with pytest.raises(AcademicCoreError) as e:
            TT.truth_table_from_indices(["A", "B"], [7])
        assert "minterm 7" in TX.error(e.value)
        r = IE.codificar("0.1", "single")
        txt = " ".join(TX.mensaje(a) for a in r.avisos)
        assert "flags: inexact" in txt
        from academic_core.domain.digital.boolean.equiv import equivalencia
        from academic_core.domain.digital.boolean.parse import parse_expr
        v = equivalencia(parse_expr("A+B"), parse_expr("B+A"), metodo="tabla")
        assert "truth table" in TX.mensaje(v.explicacion())
    finally:
        TX.usar("es")
