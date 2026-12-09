"""DL-13 corte 18 (§16.2): mensajes del dominio con su plantilla y sus números aparte.

Un ``Mensaje`` es el texto español de siempre (``str``) y además guarda la clave de su
plantilla y sus campos. La interfaz (``TX.mensaje``) lo muestra con la plantilla del idioma en
uso y los campos numéricos con los separadores de la región; la notación (bits, «0.0(0011)»,
fracciones «a/b») va como texto y no se toca.

Cubre las calculadoras (corte 18: sellos de todas; IEEE 754, conversor y aritmética de bases,
tamaños, memoria, dimensionado y reloj. Corte 19: el resto de ``domain/digital/calc``, sus
errores y los de la fachada ``application/digital_calc``). No cubre el resto de los textos del
dominio: los cuenta ``test_inventario_de_textos_del_dominio`` (trinquete).
"""

from __future__ import annotations

import copy
import importlib
import pickle
import pkgutil
import re
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
from PySide6.QtCore import QLocale

import academic_core.domain.digital as DIG
from academic_core.domain.digital import mensajes as M
from academic_core.domain.digital.calc import bases as B
from academic_core.domain.digital.calc import ieee754 as I
from academic_core.domain.digital.calc import varias as V
from academic_core.ui import textos_digital as TX

ES = QLocale(QLocale.Language.Spanish, QLocale.Country.Spain)
SRC = Path(DIG.__file__).parent


@pytest.fixture
def en_espanol():
    antes = QLocale()
    QLocale.setDefault(ES)
    yield
    QLocale.setDefault(antes)


@pytest.fixture
def idioma_prueba():
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    yield
    TX.usar("es")
    del TX.TEXTOS["prueba"]


def _todos_los_modulos_digitales() -> None:
    for info in pkgutil.walk_packages(DIG.__path__, DIG.__name__ + "."):
        importlib.import_module(info.name)


# -- el objeto ------------------------------------------------------------------------------

def test_un_mensaje_es_el_texto_espanol_de_siempre():
    x = M.m("ieee.guardado", v=Fraction(1, 8))
    assert isinstance(x, str) and x == "valor guardado = 0.125"
    assert x.clave == "ieee.guardado" and x.campos == {"v": Fraction(1, 8)}
    for y in (pickle.loads(pickle.dumps(x)), copy.deepcopy(x), copy.copy(x)):
        assert y == x and y.clave == x.clave and y.campos == x.campos
    assert type(x + "!") is str                  # componerlo pierde la plantilla (declarado)


@pytest.mark.parametrize(("v", "numero", "texto"), [
    (3, True, "3"), (-12, True, "-12"), (Decimal("2.50"), True, "2.50"),
    (Fraction(5, 8), True, "0.625"), (Fraction(-1, 1024), True, "-0.0009765625"),
    (Fraction(7), True, "7"), (Fraction(1, 3), False, "1/3"), (True, False, "True"),
    ("0.0(0011)", False, "0.0(0011)"), ("1011", False, "1011"),
])
def test_que_campo_es_un_numero(v, numero, texto):
    assert M.es_numero(v) is numero
    assert M.texto_es(v) == texto


def test_decimal_exacto_igual_que_el_de_ieee754():
    """Dos caminos para la expansión decimal: el de ``mensajes`` y el de ``ieee754``."""
    for p in (0x3DCCCCCD, 0x00000001, 0x7F7FFFFF, 0xC2F6E979):
        v = I.valor_exacto(p, I.formato("single"))
        assert M.texto_es(v) == I.decimal_exacto(v)


def test_clave_repetida_con_otro_texto_es_un_error():
    M.registrar({"prueba.x": "uno"})
    M.registrar({"prueba.x": "uno"})             # el mismo texto: se acepta (reimportar)
    try:
        with pytest.raises(KeyError):
            M.registrar({"prueba.x": "dos"})
    finally:
        del M.PLANTILLAS["prueba.x"]


# -- el catálogo ----------------------------------------------------------------------------

def test_toda_plantilla_registrada_esta_en_el_catalogo():
    _todos_los_modulos_digitales()
    registradas = {f"mensaje.{k}": v for k, v in M.PLANTILLAS.items()}
    en_catalogo = {k: v for k, v in TX.ES.items() if k.startswith("mensaje.")}
    assert registradas == en_catalogo


def test_toda_plantilla_se_usa_en_el_codigo():
    ficheros = [*SRC.rglob("*.py"), *(SRC.parent.parent / "application").glob("digital*.py")]
    fuente = "\n".join(f.read_text(encoding="utf-8") for f in ficheros)
    dinamicas = ("ieee.clase.", "ieee.valor.")   # m(f"ieee.clase.{c}"), m(f"ieee.valor.{c}")
    sin_uso = [k for k in M.PLANTILLAS
               if f'"{k}"' not in fuente.replace(f'"{k}": ', "")
               and not k.startswith(dinamicas)]
    assert not sin_uso, sin_uso


def test_en_espanol_el_catalogo_da_el_mismo_texto_que_el_dominio():
    rs = [I.decodificar("0x3DCCCCCD"), I.decodificar("0x00000001"), I.decodificar("0x7FC00001"),
          I.codificar("0.1"), I.codificar("1e-45", "single", "rtz"), I.codificar("1e40"),
          I.operacion("0.1", "0.2"), I.operacion("inf", "-inf"), I.operacion("1", "0", "/"),
          I.operacion("0x7F800001", "1"), B.convertir("0.1", 10, 2), B.convertir("101.1", 2, 10),
          B.aritmetica("1011", "0110", "-", 2), B.aritmetica("777", "7", "*", 8),
          B.aritmetica("-1A", "5", "/", 16), V.tamanos(16), V.memoria(1000, 12), V.memoria(3, 1),
          V.dimensionado(5), V.reloj(frecuencia="240MHz", t_alto="1.5ns"), V.reloj(periodo="4ns"),
          V.frecuencia_maxima("1ns", "3.3ns", "0.2ns", "0.1ns", "0.2ns", "0.5ns"),
          V.ancho_de_banda(64, "133.33MHz", 2),
          # corte 19: coma fija, lógica, costes, retardos y convertidor
          V.coma_fija("0.1", 2, 4), V.coma_fija("100", 2, 3, desbordamiento="envolver"),
          V.coma_fija("-3.75", 2, 3, con_signo=False, redondeo="truncar"),
          V.fx_operacion("101.0101", "1.1"), V.fx_operacion("1.1", "0.11", "-", False),
          V.fx_operacion("101.01", "111.01", "*"), V.fx_operacion("101.01", "1.1", "/", x=3),
          V.formato_minimo("-3.2", "7.9", "0.01"), V.formato_minimo("0", "100", "0.5", False),
          V.logica("a+a'"), V.logica("a*a'"), V.logica("(a+b)*c'"), V.logica("a⊕b"),
          V.costes(*_circuito()), V.retardo(*_circuito()),
          V.retardo(*_circuito(), {"AND": "1.5", "NOT": "1/3"},
                    {"AND": "1", "NOT": "0.5", "XOR": "2"}, {"XOR": "0.25"}, "2"),
          V.convertir_expresion("a*b+c", "sop"), V.convertir_expresion("a*b+c", "pos"),
          V.convertir_expresion("a*b+c", "suma"), V.convertir_expresion("a*b+c", "producto")]
    expresiones = {id(r) for r in rs[-4:]}         # el valor es una expresión: notación
    vistos = 0
    for r in rs:
        for x in [r.titulo, r.valor, r.sello, *r.pasos, *r.avisos]:
            # un valor puede ser notación pura (bits, cifras, patrón): sin palabras
            assert isinstance(x, M.Mensaje) or (x is r.valor and (
                id(r) in expresiones or not re.search("[a-zñ]{3}", x))), (r.titulo, x)
            assert TX.mensaje(x) == x                # región por defecto del contenedor: punto
            vistos += 1
    assert vistos > 100


def _sin_palabras(x: str) -> bool:
    return not re.search("[a-zñáéíóú]{3}", x)


def test_todas_las_calculadoras_dan_mensajes():
    """Cada calculadora del registro, con los valores por defecto de su formulario (las del
    circuito, con el sumador de 4 bits de la galería): título, valor, sello, pasos y avisos
    son ``Mensaje`` o notación sin palabras. Excepciones nombradas: el valor del convertidor
    (una expresión) y los pasos de la síntesis NAND/NOR que vienen de ``boolean/synth``
    (aún sin plantilla: dentro de un ``Mensaje``, como campo de texto)."""
    from academic_core.application import digital_calc as D
    from academic_core.application.digital_galeria import ejemplo
    vistos, sueltos = 0, []
    for c in D.CALCULADORAS:
        vals = {campo[0]: campo[3] for campo in c.campos}
        r = D.calcular(c.id, vals, ejemplo("sumador4") if c.circuito else None)
        for x in [r.titulo, r.valor, r.sello, *r.pasos, *r.avisos]:
            vistos += 1
            if isinstance(x, M.Mensaje) or _sin_palabras(x):
                continue
            if c.id == "convertir" and x is r.valor:
                continue
            sueltos.append((c.id, x))
    assert vistos > 250
    assert not sueltos, sueltos


def test_sintesis_nand_nor_lo_que_falta():
    """El convertidor a NAND/NOR envuelve cada paso de ``boolean/synth`` en un ``Mensaje``
    (``varias.fila``) cuyos campos son textos de ``synth`` aún sin plantilla; la última línea
    de la explicación de ``synth`` va suelta. Se documenta aquí para que no pase inadvertido."""
    for destino in ("nand", "nor"):
        r = V.convertir_expresion("a*b+c", destino)
        sueltos = [x for x in r.pasos if not isinstance(x, M.Mensaje) and not _sin_palabras(x)]
        assert sueltos == [r.pasos[-1]], sueltos


def _circuito():
    el = {"a": {"type": "INPUT", "n": 0}, "b": {"type": "INPUT", "n": 0},
          "g1": {"type": "AND", "n": 2}, "g2": {"type": "NOT", "n": 1},
          "g3": {"type": "XOR", "n": 2}, "y": {"type": "OUTPUT", "n": 1}}
    w = [("a", "g1", 0), ("b", "g1", 1), ("g1", "g2", 0), ("g2", "g3", 0), ("a", "g3", 1),
         ("g3", "y", 0)]
    return el, w


@pytest.mark.parametrize("llamada, texto", [
    (lambda: V.coma_fija("0.5", 2, 3, redondeo="raro"),
     "redondeo desconocido «raro» (truncar, cero, cercano, par)"),
    (lambda: V.coma_fija("0.5", "x", 3), "m (bits enteros): «x» no es un entero"),
    (lambda: V.fx_operacion("1.", "1", "/"),
     "la división necesita x, el número de bits fraccionarios del cociente"),
    (lambda: V.formato_minimo("1", "0", "0.1"), "el mínimo no puede ser mayor que el máximo"),
    (lambda: V.reloj(frecuencia="0Hz"), "la frecuencia debe ser positiva"),
    (lambda: V.memoria(0, 8), "el número de palabras debe ser ≥ 1"),
])
def test_errores_con_plantilla(llamada, texto):
    """El error conserva su texto de siempre y además el ``Mensaje`` en ``detalle``."""
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError) as e:
        llamada()
    assert e.value.message == f"INVALID_CALC: {texto}"
    assert isinstance(e.value.detalle, M.Mensaje) and e.value.detalle == texto


def test_la_vista_muestra_los_errores_en_el_idioma(qapp, en_espanol, idioma_prueba):
    from academic_core.ui.digital_calc_view import DigitalCalcView
    v = DigitalCalcView()
    v.elegir("coma_fija")
    v.widgets["valor"].setText("abc")
    v.calcular()
    assert v.sello.text() == "✘ [[el número]: «abc» no es un número]"


def test_con_otro_idioma_cada_texto_cambia(idioma_prueba):
    r = I.operacion("0.1", "0.2")
    for x in [r.titulo, r.sello, *r.pasos, *r.avisos]:
        y = TX.mensaje(x)
        assert y.startswith("[") and y.endswith("]"), y
    assert TX.mensaje(r.sello) == "[✔ Verificado ([propiedad del redondeo frente al resultado exacto])]"


# -- la región ------------------------------------------------------------------------------

def test_numeros_con_la_coma_de_la_region(en_espanol):
    r = I.decodificar("0x3DCCCCCD")
    assert TX.mensaje(r.valor) == "0,100000001490116119384765625"
    assert TX.mensaje(r.pasos[-1]) == "valor exacto = 0,100000001490116119384765625"
    assert TX.mensaje(B.convertir("101.1", 2, 10).valor) == "5,5"
    op = I.operacion("0.1", "0.2")
    assert TX.mensaje(op.valor) == "0x3E99999A = 0,300000011920928955078125"


def test_magnitudes_de_reloj_con_la_region(en_espanol):
    r = V.reloj(frecuencia="240MHz", t_alto="1.5ns")
    assert r.valor == "f = 240 MHz, T = 4.166666… ns"
    assert TX.mensaje(r.valor) == "f = 240 MHz, T = 4,166666… ns"
    assert TX.mensaje(r.pasos[1]) == "ciclo de trabajo = t_alto / T = 9/25 = 36 %"
    b = V.ancho_de_banda(64, "133.33MHz", 2)
    assert TX.mensaje(b.valor) == "17,06624 Gbit/s = 2,13328 GB/s"
    t = V.tamanos(16)
    assert TX.mensaje(t.valor) == ("valores distintos: 2^16 = 65.536; sin signo: [0, 65.535]; "
                                   "complemento a 2: [-32.768, 32.767]; "
                                   "signo-magnitud y C1: [-32.767, 32.767]")


def test_la_notacion_no_se_toca(en_espanol):
    """Lo que no es un número decimal sigue igual: cifras en base 2 con su periodo, fracciones
    «a/b», patrones y exponentes."""
    r = B.convertir("0.1", 10, 2)
    assert TX.mensaje(r.valor) == r.valor == "0.0(0011)"
    assert TX.mensaje(r.pasos[0]) == "Valor exacto: 1/10 (en base 10)"
    d = I.decodificar("0x3DCCCCCD")
    assert TX.mensaje(d.pasos[2]) == d.pasos[2]      # «× 13421773/8388608 × 2^-4»
    assert "13421773/8388608" in d.pasos[2]


def test_mil_numeros_al_azar_dan_el_valor_exacto(en_espanol):
    """Independiente del formato: quitar la coma de la región devuelve el valor exacto."""
    import random
    rnd = random.Random(7)
    for _ in range(1000):
        v = Fraction(rnd.randint(-10**9, 10**9), 2 ** rnd.randint(0, 40))
        texto = TX.mensaje(M.m("ieee.guardado", v=v)).removeprefix("valor guardado = ")
        assert Fraction(Decimal(texto.replace(".", "").replace(",", "."))) == v


# -- la vista -------------------------------------------------------------------------------

def test_la_vista_de_calculadoras_muestra_los_mensajes(qapp, en_espanol, idioma_prueba):
    from academic_core.ui.digital_calc_view import DigitalCalcView
    v = DigitalCalcView()
    v.elegir("ieee_dec")
    v.widgets["bits"].setText("0x3DCCCCCD")
    v.calcular()
    assert v.valor.text() == "[0,100000001490116119384765625]"   # «{v}» también es plantilla
    assert v.sello.text().startswith("[✔ Verificado ([")
    lineas = v.pasos.toPlainText().splitlines()
    assert lineas and all(x.startswith("[") and x.endswith("]") for x in lineas), lineas
    assert "[valor exacto = 0,100000001490116119384765625]" in lineas


def test_copiar_copia_lo_que_se_ve(qapp):
    """«Copiar» y «Copiar historial» dan lo mismo que se ve: con el español y el punto decimal,
    igual que ``Resultado.texto()`` de siempre; con la región española, con coma; con otro
    idioma, traducido."""
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.digital_calc_view import DigitalCalcView
    v = DigitalCalcView()
    v.elegir("ieee_dec")
    v.widgets["bits"].setText("0x3DCCCCCD")
    v.calcular()
    v.elegir("reloj")
    v.calcular()
    v.copiar()
    assert QApplication.clipboard().text() == v.ultimo.texto()       # región del contenedor
    assert v.texto_historial() == v.historial.texto()
    antes = QLocale()
    QLocale.setDefault(ES)
    try:
        v.elegir("ieee_dec")
        v.calcular()
        v.copiar()
        copia = QApplication.clipboard().text()
        assert "0,100000001490116119384765625" in copia and "0.1000" not in copia
        assert "0,100000001490116119384765625" in v.texto_historial()
        TX.TEXTOS["prueba"] = {k: f"[{v_}]" for k, v_ in TX.ES.items()}
        TX.usar("prueba")
        try:
            v.copiar()
            assert QApplication.clipboard().text().startswith("[[")
        finally:
            TX.usar("es")
            del TX.TEXTOS["prueba"]
    finally:
        QLocale.setDefault(antes)


# -- inventario de lo que falta -------------------------------------------------------------

#: textos armados del dominio y de la aplicación digitales fuera de ``Mensaje``: f-strings y
#: literales con palabras (no docstrings). Solo puede bajar (trinquete); lo que falta migrar.
TOPE_TEXTOS_SIN_PLANTILLA = 1698


def _textos_sin_plantilla(detalle: dict | None = None) -> int:
    """Cuenta los textos sin plantilla. Si se pasa ``detalle``, anota aparte cuántos de ellos
    son literales idénticos a un texto del catálogo (etiquetas que la interfaz traduce con
    ``TX.tr``): solo informa; el tope cuenta todos."""
    import ast
    catalogo = set(TX.ES.values())
    raiz = SRC.parent.parent
    ficheros = list(SRC.rglob("*.py")) + list((raiz / "application").glob("digital*.py"))
    n = 0
    for f in ficheros:
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        docs = {id(x.body[0].value) for x in ast.walk(arbol)
                if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
                and x.body and isinstance(x.body[0], ast.Expr)
                and isinstance(x.body[0].value, ast.Constant)}
        plantillas = set()
        for x in ast.walk(arbol):                   # los textos de los diccionarios TEXTOS
            if isinstance(x, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TEXTOS"
                                                 for t in x.targets):
                plantillas |= {id(c) for c in ast.walk(x.value)}
        for x in ast.walk(arbol):
            if id(x) in docs or id(x) in plantillas:
                continue
            if isinstance(x, ast.JoinedStr):
                lit = "".join(v.value for v in x.values if isinstance(v, ast.Constant))
                n += bool(re.search(r"[a-záéíóúñ]{3,} [a-záéíóúñ]{2,}", lit))
            elif isinstance(x, ast.Constant) and isinstance(x.value, str):
                if re.search(r"[a-záéíóúñ]{3,} [a-záéíóúñ]{3,} [a-záéíóúñ]{2,}", x.value):
                    n += 1
                    if detalle is not None and x.value in catalogo:
                        detalle["en_catalogo"] = detalle.get("en_catalogo", 0) + 1
    return n


def test_inventario_de_textos_del_dominio():
    detalle: dict = {}
    n = _textos_sin_plantilla(detalle)
    print(f"\ntextos del dominio y la aplicación digitales sin plantilla: {n} (de ellos, "
          f"{detalle.get('en_catalogo', 0)} literales idénticos a un texto del catálogo)")
    assert n <= TOPE_TEXTOS_SIN_PLANTILLA, n
