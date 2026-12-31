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
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX

ES = QLocale(QLocale.Language.Spanish, QLocale.Country.Spain)
SRC = Path(DIG.__file__).parent
#: las trazas E0 de «Muéstrame por qué» del laboratorio digital (corte 21); ``execution/digital.py``
#: es la del motor F8-Q, compartida con el servicio de explicaciones: fuera
TRAZAS = tuple(SRC.parent / "execution" / f"{m}.py"
               for m in ("digital", "digital2", "digital_calc", "digital_fsm", "digital_logica", "digital_verif"))


@pytest.fixture(autouse=True)
def _region_c_por_defecto():
    """Fija la región C (punto decimal, sin separador de miles) como base en cualquier SO."""
    antes = QLocale()
    QLocale.setDefault(QLocale.c())
    yield
    QLocale.setDefault(antes)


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


def test_el_catalogo_importa_todo_modulo_que_registra_plantillas():
    """Sin depender de importaciones indirectas: cada fichero con ``registrar(TEXTOS)`` está
    en ``TX.MODULOS_CON_PLANTILLAS`` (y no sobra ninguno)."""
    raiz = SRC.parent.parent
    ficheros = [*SRC.rglob("*.py"), *(raiz / "application").glob("digital*.py"), *TRAZAS]
    con = {".".join(("academic_core", *f.relative_to(raiz).with_suffix("").parts))
           for f in ficheros
           if re.search(r"^registrar\(TEXTOS\)", f.read_text(encoding="utf-8"), re.M)}
    assert con == set(TX.MODULOS_CON_PLANTILLAS)

def test_toda_plantilla_se_usa_en_el_codigo():
    ficheros = [*SRC.rglob("*.py"), *(SRC.parent.parent / "application").glob("digital*.py"), *TRAZAS,
                SRC.parent.parent / "application" / "explain_service.py"]   # la explicación de una transición
    fuente = "\n".join(f.read_text(encoding="utf-8") for f in ficheros)
    dinamicas = ("ieee.clase.", "ieee.valor.",   # m(f"ieee.clase.{c}"), m(f"ieee.valor.{c}")
                 "sta.que.", "tmp.que.",          # _q(que, nombre): m(f"sta.que.{que}", ...)
                 "app.seq.t.ent_", "app.seq.t.sal_",   # m(f"app.seq.t.ent_{fl}", ...)
                 "fsm.e.repetidas_",                  # m(f"fsm.e.repetidas_{que}")
                 "app.seq.col.",                      # _col(c): m(f"app.seq.col.{c}")
                 "dd.msi.doc.",                        # la docstring de cada tipo MSI (ayuda)
                 "ex.dig.clase.",                     # el nombre de cada clase de estímulo (F8-Q)
                 "w.")                                # palabra(x): m(f"w.{x}") (palabras sueltas)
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


# -- corte 20: informes de temporización ----------------------------------------------------

_RED_UN_RELOJ = """entradas: A
salidas: Y
reg R1 tcd=0.5 tpd=2.5 ts=1 th=0.25
comb C tcd=1 tpd=3.75
reg R2 tcd=1 tpd=2 ts=1.5 th=1 reloj=0
A -> R1
R1 -> C
C -> R2
R2 -> Y"""

_RED_FASES = """reloj P periodo=10 subida=0 bajada=5
reloj K periodo=15 subida=2 bajada=9
ff A tcd=1 tpd=2 ts=1 th=1 reloj=P
ff B tcd=1 tpd=3 ts=2 th=1 reloj=K flanco=desc
latch L tcd=0 tpd=1 tcdq=0 tpdq=1 ts=1 th=0 reloj=P nivel=bajo
comb C tcd=1 tpd=4
entrada E reloj=P min=1 max=3
salida O reloj=K max=3 min=-1 flanco=desc
incertidumbre 1/2
entradas: X
E -> C
X -> A
A -> C
C -> B
B -> L
L -> A, O
metaestabilidad tau=2 t0=1 intervalo=100"""


def _hojas(x):
    """Las partes últimas de un texto compuesto (las de cada ``Compuesto``, recursivamente)."""
    if isinstance(x, M.Compuesto):
        for p in x.partes:
            yield from _hojas(p)
    else:
        yield x


def _informes_de_temporizacion():
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a, x = d.add_input(0, 0), d.add_input(0, 40)
    f1, f2 = d.add_gate("DFF", 100, 0), d.add_gate("DFF", 200, 0)
    for f in (f1, f2):
        d.connect(a, f, 1)
    d.connect(x, f1, 0)
    d.connect(f1, f2, 0)
    return [Q.temporizacion(Q._EJEMPLO_TEMPORIZACION, "10", "C"),
            Q.temporizacion(_RED_UN_RELOJ), Q.temporizacion(_RED_UN_RELOJ, "7.5", "R1"),
            Q.temporizacion(_RED_UN_RELOJ.replace("reloj=0", "reloj=0.5")),
            Q.temporizacion(Q._EJEMPLO_DOS_FASES), Q.temporizacion(Q._EJEMPLO_DOS_FASES, "1/3"),
            Q.temporizacion(_RED_FASES), Q.temporizacion(_RED_FASES, "40"),
            Q.temporizacion_lienzo(d, "20", "1", "0", metaestabilidad="tau=2, t0=1 intervalo=100")]


def test_los_informes_de_temporizacion_son_plantillas():
    """Cada línea (y cada trozo pegado a una línea) de los informes de temporización de un
    reloj, con fases y del lienzo es un ``Mensaje``; el informe es un ``Compuesto`` cuyo texto
    es el de siempre (comparado aparte con la versión anterior, ver la matriz §3.20)."""
    vistos = 0
    for inf in _informes_de_temporizacion():
        assert isinstance(inf, M.Compuesto) and inf.sep == "\n"
        for h in _hojas(inf):
            assert isinstance(h, M.Mensaje), h
            vistos += 1
        assert TX.mensaje(inf) == inf                  # español y región del contenedor
        assert pickle.loads(pickle.dumps(inf)) == inf
        assert pickle.loads(pickle.dumps(inf)).partes == inf.partes
        assert copy.deepcopy(inf).partes == inf.partes
    assert vistos > 100


def test_informe_de_temporizacion_con_otro_idioma(idioma_prueba):
    for inf in _informes_de_temporizacion():
        lineas = TX.mensaje(inf).split("\n")
        assert len(lineas) == len(inf.split("\n"))
        assert all(x.startswith("[") and x.endswith("]") for x in lineas), lineas


def test_informe_de_temporizacion_con_la_coma_de_la_region(en_espanol):
    from academic_core.application import digital_seq as Q
    txt = TX.mensaje(Q.temporizacion(_RED_UN_RELOJ, "7.5", "R1"))
    # setup: 0 + 2,5 + 3,75 + 1,5 − 0 = 7,75; hold: 0 + 0,5 + 1 − 1 − 0 = 0,5
    assert "Periodo mínimo: 7,75 (camino crítico R1→R2)" in txt
    assert "R1→R2: T ≥ 7,75  [0 + 2,5 + 3,75 + 1,5 − 0]" in txt
    assert "R1→R2: holgura 0,5 ✔" in txt
    assert "Con T = 7,5: setup falla (holgura -0,25)" in txt
    assert "7.75" not in txt and "2.5" not in txt
    fases = TX.mensaje(Q.temporizacion(Q._EJEMPLO_DOS_FASES, "1/3"))
    assert "Periodo T = 1/3" in fases                 # fracción que no termina: tal cual
    assert "0,15" in fases or "1/60" in fases


@pytest.mark.parametrize("v, es, region", [
    (Decimal("0.000006170490204333977"), "6.1705E-6", "6,1705E-6"),
    (Decimal("16205678.9"), "1.6206E+7", "1,6206E+7"),
    (Decimal("-0.5"), "-5.0000E-1", "-5,0000E-1"),
    (7, "7.0000E+0", "7,0000E+0"),
    (Decimal("Infinity"), "Infinity", "Infinity"),
    (Decimal("NaN"), "NaN", "NaN"),
])
def test_notacion_cientifica_con_la_region(en_espanol, v, es, region):
    """La probabilidad y el MTBF: en español, el texto de siempre (``format(v, ".4E")``); en
    la interfaz, la mantisa con la coma de la región y el exponente igual."""
    c = M.cientifico(v)
    assert c == es == format(Decimal(v), ".4E")
    assert TX.mensaje(c) == region
    assert pickle.loads(pickle.dumps(c)).mantisa == c.mantisa
    assert copy.deepcopy(c).exponente == c.exponente


def test_mtbf_del_sincronizador_con_la_region(en_espanol):
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import metaestabilidad as META
    texto = """reloj P periodo=20 subida=0 bajada=10
entradas: X
ff F1 tcd=1 tpd=1 ts=1 th=0 reloj=P
ff F2 tcd=1 tpd=1 ts=1 th=0 reloj=P
X -> F1
F1 -> F2
metaestabilidad tau=2 t0=1 intervalo=100"""
    inf = Q.temporizacion(texto)
    p = META.probabilidad_sin_resolver(Decimal(18), "2", "1", Decimal(20))
    assert f"= {p:.4E}; MTBF" in inf                   # español: el texto de siempre
    vista = TX.mensaje(inf)
    assert f"= {format(p, '.4E').replace('.', ',')}; MTBF" in vista   # 6,1705E-6
    m = META.mtbf_periodos(Decimal(20), "2", "1", "100", Decimal(18)).mtbf_s
    assert f"MTBF = {format(m, '.4E')} (" in inf
    assert f"MTBF = {format(m, '.4E').replace('.', ',')} (" in vista


@pytest.mark.parametrize("llamada, texto", [
    (lambda Q: Q.temporizacion("reg R tcd=3 tpd=2 ts=1 th=0"), "línea 1: R: tcd > tpd"),
    (lambda Q: Q.temporizacion("reg R tcd=1"),
     "línea 1: R necesita tcd, tpd, ts, th (y opcionalmente reloj)"),
    (lambda Q: Q.temporizacion("reloj P periodo=10 subida=0 bajada=5\nfoo bar"),
     "línea 2: no se entiende «foo bar»"),
    (lambda Q: Q.temporizacion("reg R tcd=1 tpd=2 ts=1 th=0\nR -> R", "x"), "periodo: un número"),
    (lambda Q: Q.temporizacion("comb C tcd=1 tpd=1\ncomb D tcd=1 tpd=1\nC -> D\nD -> C\n"
                               "reg R tcd=1 tpd=2 ts=1 th=0\nC -> R"),
     "bucle combinacional (sin registro) entre: C, D"),
])
def test_errores_de_temporizacion_con_plantilla(llamada, texto):
    from academic_core.application import digital_seq as Q
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError) as e:
        llamada(Q)
    assert e.value.message.split(": ", 1)[1] == texto
    assert isinstance(e.value.detalle, M.Mensaje) and e.value.detalle == texto


def test_externas_mal_escritas_no_repiten_el_prefijo():
    """Defecto anterior al corte 20: los errores de ``externas`` propios de la aplicación
    salían como «externas: externas: …» (el ``except`` buscaba el código del dominio)."""
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.errors import ValidationError
    d = DigitalDesign()
    a, x = d.add_input(0, 0), d.add_input(0, 40)
    f = d.add_gate("DFF", 60, 0)
    o = d.add_output(200, 0)
    d.connect(a, f, 1)
    d.connect(x, f, 0)
    d.connect(f, o, 0)
    nom = d.plano().origen
    ck, xn, on = nom.get(a, a), nom.get(x, x), nom.get(o, o)
    for ext, texto in [(f"{xn}: {ck} max=3", f"la entrada {xn} necesita min= y max="),
                       (f"{on}: {ck} min=1", f"la salida {on} necesita max= (y opcionalmente min=)"),
                       (f"QQ: {ck} min=1", "«QQ» no es una entrada de dato ni una salida del esquema"),
                       (f"{on}: {ck} max=3 min=5", None)]:
        with pytest.raises(ValidationError) as e:
            Q.temporizacion_lienzo(d, "10", "1", "0", externas=ext)
        assert e.value.message.count("externas:") == 1, e.value.message
        if texto is not None:
            assert e.value.message == f"INVALID_SEQ: externas: {texto}"


def test_la_vista_secuencial_muestra_la_temporizacion_en_el_idioma(qapp, en_espanol,
                                                                     idioma_prueba):
    from PySide6.QtWidgets import QPushButton

    from academic_core.ui.digital_seq_view import DigitalSeqView
    v = DigitalSeqView()
    v.temp_red.setPlainText(_RED_UN_RELOJ)
    v.temp_periodo.setText("7,5")
    boton = next(b for b in v.findChildren(QPushButton)
                 if b.text() == TX.t("seq.temporizacion_periodo_minimo_setup"))
    boton.click()
    lineas = v.bloq_txt.toPlainText().splitlines()
    assert lineas[0] == "[Periodo mínimo: 7,75 ([camino crítico R1→R2])]", lineas
    assert all(x.startswith("[") and x.endswith("]") for x in lineas), lineas
    v.temp_red.setPlainText("reg R tcd=3 tpd=2 ts=1 th=0")
    boton.click()
    assert v.bloq_txt.toPlainText() == "✘ [línea 1: [R: tcd > tpd]]"


# -- metaestabilidad y sincronizadores de la pestaña «Bloques» ------------------------------

def _informes_de_sincronizadores():
    from academic_core.application import digital_seq as Q
    return [Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9"),
            Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9", "10"),
            Q.metaestabilidad(1, "2e9", "1e7", "3e-10", "1e-10", "1e-10", "1e-10", "1e30"),
            Q.sincronizador_continuo("0", "9.9, 20, 30.3, 40.001", "10", "5", "1", "0.5", "0.5",
                                     "1", "0.1"),
            Q.sincronizador_continuo("1", "12.5", "10", "3", "1", "0.5", "0.5", "1"),
            Q.sincronizador("0", "9.9, 30.5", "10", "5", "2", "0.5", "0.2"),
            Q.sincronizador("0", "9.9, 30.5", "10", "5", "1", "0.5", "0.2"),
            Q.sincronizador("1", "3, 15", "10", "4", "2", "0.5", "0.2")]


def test_los_informes_de_sincronizadores_son_plantillas():
    vistos = 0
    for inf in _informes_de_sincronizadores():
        assert isinstance(inf, M.Compuesto)
        for h in _hojas(inf):
            assert isinstance(h, M.Mensaje), h
            vistos += 1
        assert TX.mensaje(inf) == inf
        assert pickle.loads(pickle.dumps(inf)).partes == inf.partes
    assert vistos > 50


def test_sincronizadores_con_otro_idioma(idioma_prueba):
    for inf in _informes_de_sincronizadores():
        lineas = TX.mensaje(inf).split("\n")
        assert len(lineas) == len(inf.split("\n"))
        assert all(x.startswith("[") and x.endswith("]") for x in lineas), lineas


def test_sincronizadores_con_la_coma_de_la_region(en_espanol):
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import metaestabilidad as META
    inf = Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9", "10")
    r = META.mtbf_sincronizador(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9")
    vista = TX.mensaje(inf)
    for v, cifras in ((r.t_resolucion, 6), (r.tasa_capturas, 4), (r.mtbf_s, 4), (r.mtbf_anios, 4)):
        es = format(v, f".{cifras}E")
        assert es in inf and es.replace(".", ",") in vista, es
    assert f"t_r/τ = {r.exponente:.4f}".replace(".", ",") in vista      # 42,5000
    cont = TX.mensaje(Q.sincronizador_continuo("0", "9.9, 20, 30.3", "10", "4", "1", "0.5",
                                               "0.5", "1", "0.1"))
    assert "T − tcq − ts = 8,5" in cont and "Δ = -0,1" in cont
    assert "P(resuelve al nuevo) = 0," in cont
    assert "9.9" not in cont.split("\n", 1)[1]          # lo de después de la lista de flancos


def test_errores_de_metaestabilidad_con_plantilla(idioma_prueba):
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import metaestabilidad as META
    from academic_core.errors import ValidationError
    casos = [
        (lambda: META.mtbf_periodos("1", "1", "1", "x"),
         "intervalo entre cambios del dato «x» no es un número",
         "[[intervalo entre cambios del dato] «x» no es un número]"),
        (lambda: META.periodo_para_mtbf("1", "1", "1", "1", "1", "h"),
         "unidad del objetivo: «s» o «años»", "[unidad del objetivo: «s» o «años»]"),
        (lambda: Q.sincronizador("0", "5, 3", "10", "4", "2", "0.5", "0.2"),
         "los instantes de cambio tienen que ser estrictamente crecientes", None),
        (lambda: Q.sincronizador("x", "5", "10", "4", "2", "0.5", "0.2"),
         "valor inicial del dato: un número entero",
         "[[valor inicial del dato]: un número entero]"),
        (lambda: Q.sincronizador_continuo("0", "10", "10", "200", "1", "0.5", "0.5", "1"),
         "entre 1 y 64 flancos", "[entre 1 y 64 flancos]"),
    ]
    for llamada, texto, traducido in casos:
        with pytest.raises(ValidationError) as e:
            llamada()
        assert e.value.message.split(": ", 1)[1] == texto
        assert isinstance(e.value.detalle, M.Mensaje) and e.value.detalle == texto
        if traducido is not None:
            assert TX.mensaje(e.value.detalle) == traducido


def test_objetivo_que_no_es_un_numero():
    """Defecto anterior: un objetivo en años como «x» dejaba escapar
    ``decimal.InvalidOperation`` (no un error de la app)."""
    from academic_core.application import digital_seq as Q
    from academic_core.errors import ValidationError
    with pytest.raises(ValidationError, match="objetivo en años: «x» no es un número"):
        Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9", "x")


def test_la_vista_muestra_el_mtbf_en_el_idioma(qapp, en_espanol, idioma_prueba):
    from PySide6.QtWidgets import QPushButton

    from academic_core.ui.digital_seq_view import DigitalSeqView
    v = DigitalSeqView()
    boton = next(b for b in v.findChildren(QPushButton)
                 if b.text() == TX.t("seq.metaestabilidad_mtbf"))
    boton.click()
    lineas = v.bloq_txt.toPlainText().splitlines()
    assert lineas and all(x.startswith("[") and x.endswith("]") for x in lineas), lineas
    assert re.search(r"= \d,\d{6}E-\d+ s\]", lineas[0]), lineas[0]


# -- listas de números y valores escritos por el usuario -------------------------------------

def test_lista_de_numeros_con_la_region(en_espanol):
    xs = [Decimal("12.5"), Decimal("25.0"), 3, Fraction(1, 4), Fraction(1, 3), "X"]
    li = M.lista(xs)
    assert li == ", ".join(str(x) for x in xs)          # español: el texto de siempre
    assert TX.mensaje(li) == "12,5; 25,0; 3; 1/4; 1/3; X"   # «1/4»: su texto con str
    assert pickle.loads(pickle.dumps(li)).elementos == li.elementos
    assert copy.deepcopy(li) == li
    from academic_core.ui.regional import entrada_lista
    assert entrada_lista("12,5; 25,0; 3") == "12.5 25.0 3"   # lo que se ve se puede pegar


def test_lista_con_punto_decimal():
    antes = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    try:
        assert TX.mensaje(M.lista([Decimal("12.5"), 3])) == "12.5, 3"
    finally:
        QLocale.setDefault(antes)


def test_sincronizadores_listas_y_valores_escritos(en_espanol):
    from academic_core.application import digital_seq as Q
    cont = TX.mensaje(Q.sincronizador_continuo("0", "12.4, 30", "12.5", "4", "1", "0.5",
                                               "0.5", "1", "0.1"))
    assert cont.startswith("Flancos en 12,5; 25,0; 37,5; 50,0. La 2.ª etapa necesita la 1.ª "
                           "resuelta en T − tcq − ts = 11,0")
    assert "con ruido σ = 0,1:" in cont
    sinc = TX.mensaje(Q.sincronizador("0", "9.9, 30.5", "10", "5", "1", "0.5", "0.2"))
    assert sinc.startswith("Flancos en 10; 20; 30; 40; 50\n")
    meta = Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9", "0.5")
    assert "Etapas para un MTBF ≥ 0,5 años: 2" in TX.mensaje(meta)
    otro = Q.metaestabilidad(2, "100e6", "1e6", "1e-9", "0.5e-9", "0.2e-9", "0.1e-9", "1e6")
    assert "Etapas para un MTBF ≥ 1e6 años" in TX.mensaje(otro)   # no es un decimal simple


# -- máquinas de estados, contador, memorias, FIFO y maestro-esclavo (corte 20) ------------

_FSM_TXT = "tipo: moore\nentradas: X\nsalidas: Y\ninicial: S0\nS0 | S0 S1 | 0\nS1 | S0 S2 | 0\n" \
           "S2 | S0 S2 | 1\n"


def test_informes_de_fsm_con_plantilla(idioma_prueba):
    """Cada frase de los informes de la pestaña de máquinas de estados sale de su plantilla
    (el idioma de prueba la pone entre corchetes); las filas de las tablas son notación."""
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq.texto import a_texto
    texto_min, _ = Q.minimizacion(_FSM_TXT)
    mi = TX.mensaje(texto_min)
    assert mi.startswith("[Particiones (Moore 1956):]\n  [P0 (por salida)")
    assert "[Tabla de implicación (otro método):]" in mi
    assert "[✔ La reducida es equivalente a la original (búsqueda en anchura)]" in mi
    si = TX.mensaje(Q.sintesis(_FSM_TXT).texto)
    for frase in ("[Tabla de transición codificada:]", "[Ecuaciones (mínimo de Quine-McCluskey):]",
                  "[✔ Circuito de las ecuaciones equivalente a la FSM]"):
        assert frase in si
    sim = TX.mensaje(Q.simulacion(_FSM_TXT, "0 1 1 0").texto)
    assert sim.startswith("[ciclo]  [estado]  [entrada]  [salida]  [siguiente]\n")
    assert sim.endswith("[Estado final: S0 (salida 0)]")
    otra = a_texto(Q.plantilla(Q.plantillas()[0]))
    eq = TX.mensaje(Q.equivalencia(_FSM_TXT, otra))
    assert eq.startswith("[") and "\n[ciclo]  [A: estado/salida]  [B: estado/salida]" in eq
    assert TX.mensaje(Q.equivalencia(_FSM_TXT, _FSM_TXT)).startswith("[✔ Equivalentes")
    d = Q.Diagrama("moore", ["x"], ["y"], "", {}, [])
    a, b = d.nuevo_estado(0, 0), d.nuevo_estado(1, 1)
    d.nuevo_arco(a, b, "1")
    diag = TX.mensaje(Q.diagnostico_texto(Q.fsm_de_diagrama(d)[1], TX.textos_diagnostico_fsm()))
    lineas = diag.split("\n")
    assert lineas[0].startswith("[") and len(lineas) > 1
    assert all(x.startswith(("  [·", "[  · ")) for x in lineas[1:]), lineas


def test_bloques_con_plantilla(idioma_prueba):
    from academic_core.application import digital_seq as Q
    cont, _ = Q.contador_asincrono(3, "asc", 5, "1", "20", 8, "3")
    c = TX.mensaje(cont)
    assert c.startswith("[Contador asíncrono de 3 bits ([ascendente], módulo 5 con puesta a cero")
    assert "\n[Estados asentados (antes de cada flanco de subida de CLK): " in c
    assert "\n[Cambios: " in c
    mem = TX.mensaje(Q.memoria("4k × 8", "1k × 4", "6"))
    assert mem.startswith("[Memoria 4k × 8: 4096 palabras") and "\n[Con chips 1k × 4:" in mem
    fi = TX.mensaje(Q.fifo(2, 4, "push 5, push 6, push 7"))
    assert fi.startswith("[flanco]  [operación]") and "[sí]" in fi and "[no]" in fi
    assert "✘ [push con la FIFO llena]" in fi
    assert "[prohibido]" in TX.mensaje(Q.tablas_biestable("SR"))
    assert TX.mensaje(Q.ventana_maestro_esclavo("")).startswith("[D maestro-esclavo de puertas")
    assert "[✔ Coincide con el biestable D" in TX.mensaje(Q.maestro_esclavo("0110", "0101"))
    assert TX.mensaje(Q.maestro_esclavo_jk("0000", "0000", "0101")).endswith(
        "[Con estas entradas el de puertas y el de flanco de bajada coinciden.]")


def test_bloques_con_la_coma_de_la_region(en_espanol):
    from academic_core.application import digital_seq as Q
    cont, _ = Q.contador_asincrono(4, "asc", None, "1.5", "20", 4)
    c = TX.mensaje(cont)
    assert "), tpd = 1,5\n" in c
    assert "  t = 21,5: " in c or "t=21,5 " in c
    assert "." not in c.split("Cambios: ")[1]          # los instantes de los cambios, con coma
    ven = TX.mensaje(Q.ventana_maestro_esclavo("inv=1.5"))
    assert "rejilla de paso 0,25 " in ven
    assert TX.mensaje(Q.memoria("16M x 1", "", "")).startswith(
        "Memoria 16M × 1: 16.777.216 palabras")   # miles agrupados, como en la región


def test_errores_de_fsm_y_bloques_con_plantilla(idioma_prueba):
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import asincrono as A
    from academic_core.domain.digital.seq import biestables as B
    from academic_core.domain.digital.seq import memorias as MEM
    from academic_core.domain.digital.seq.texto import desde_texto
    casos = [(lambda: Q.plantilla("nada"), "[plantilla desconocida «nada»]"),
             (lambda: Q.Diagrama.desde_json("{}"), "[se esperaba "),
             (lambda: Q.simulacion(_FSM_TXT, "0 " * 5000), "[como mucho "),
             (lambda: Q.fifo(2, 4, "push"), "[«push»: push necesita un dato]"),
             (lambda: Q.maestro_esclavo("01", "0"), "[D y CLK son cadenas de bits"),
             (lambda: MEM.organizacion("3x"), "[organización «3x»: se espera"),
             (lambda: B.tipo_valido("Q"), "[biestable desconocido 'Q':"),
             (lambda: A.contador(0), "[entre 1 y "),
             (lambda: desde_texto("tipo: moore\nentradas: X\nsalidas: Y\ninicial: S9\n"
                                  "S0 | S0 S0 | 0\n"), "[el estado inicial «S9»")]
    for f, esperado in casos:
        with pytest.raises(AcademicCoreError) as e:
            f()
        assert TX.mensaje(M.detalle(e.value)).startswith(esperado), (esperado, e.value)


def test_tablas_alineadas_en_otro_idioma(idioma_prueba):
    """Las cabeceras traducidas son más largas (el idioma de prueba añade corchetes): la vista
    vuelve a medir las columnas y cada celda acaba donde acaba su cabecera."""
    from academic_core.application import digital_seq as Q

    def fin(linea, trozo):
        return linea.index(trozo) + len(trozo)

    sim = TX.mensaje(Q.simulacion(_FSM_TXT, "0 1 1 0").texto).split("\n")
    cab, filas = sim[0], sim[1:5]
    assert cab.startswith("[ciclo]  [estado]  [entrada]")
    for f in filas:                      # «estado» alineada a la derecha, como sus celdas
        assert f[:fin(cab, "[estado]")].endswith(("S0", "S1", "S2")), (cab, f)
    fi = TX.mensaje(Q.fifo(2, 4, "push 5, push 6, pop")).split("\n")
    for f in fi[1:]:
        assert f[:fin(fi[0], "[llena]")].endswith(("[sí]", "[no]")), (fi[0], f)
    me = TX.mensaje(Q.maestro_esclavo_jk("0100", "0000", "0110")).split("\n")
    assert me[0].startswith("[inst]  J  K  CLK  Qm  Q  [flanco↓]  [(maestro con")
    assert all(len(f) >= fin(me[0], "[flanco↓]") for f in me[1:5])
    assert TX.mensaje(Q.tablas_biestable("SR")).count("[prohibido]") == 2   # S = R = 1
    # en español el texto es el de siempre (anchos fijos del código)
    assert str(Q.simulacion(_FSM_TXT, "0").texto).startswith(
        "ciclo  estado  entrada  salida  siguiente\n    0      S0        0       0  S0")


def test_regresion_codigos_internos_y_errata():
    """Arreglos del corte 20: el código del error interior ya no se cuela en el mensaje
    (texto de la FSM, expresiones de circuitos y biestables asíncronos, FIFO) y «estados
    repetidos» concuerda."""
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import asincrono as A
    from academic_core.domain.digital.seq import circuito as C
    from academic_core.domain.digital.seq import fsm as F
    from academic_core.domain.digital.seq.texto import desde_texto
    errores = []
    for f in (lambda: desde_texto("tipo: moore\nentradas: X\nsalidas: Y\ninicial: S9\n"
                                  "S0 | S0 S0 | 0\n"),
              lambda: A.biestable("Q0", "T", "CLK", {"T": "a+"}),
              lambda: C.crear(["x"], [("Q0", "D", {"D": "x+"})], {})):
        with pytest.raises(AcademicCoreError) as e:
            f()
        errores.append(str(e.value))
    assert errores[0] == ("INVALID_FSM_TEXT: el estado inicial «S9» no está entre los "
                          "estados")
    assert errores[1] == "INVALID_ASYNC_SEQ: Q0.T: falta un operando después de «+» (posición 2)"
    assert errores[2] == ("INVALID_SEQ_CIRCUIT: Q0.D: falta un operando después de «+» "
                          "(posición 2)")
    assert "     0  ✘ pop con la FIFO vacía" in Q.fifo(2, 4, "pop")
    assert "     0  ✘ dato tiene que ser un entero entre 0 y 15 (es 999)" in Q.fifo(2, 4, "push 999")
    with pytest.raises(AcademicCoreError, match="hay estados repetidos$"):
        F.desde_tabla("moore", ["x"], ["y"], ["A", "A"], "A", {"A": ["A", "A"]}, {"A": "0"})


def test_vista_de_fsm_muestra_las_plantillas(qapp, idioma_prueba):
    from academic_core.ui.digital_seq_view import DigitalSeqView
    v = DigitalSeqView()
    v.tabla.setPlainText(_FSM_TXT)
    v.minimizar()
    assert v.min_txt.toPlainText().startswith("[Particiones (Moore 1956):]")
    v.secuencia.setText("0 1 1")
    v.simular()
    assert v.sim_txt.toPlainText().startswith("[ciclo]  [estado]")
    v.sintetizar()
    assert "[Tabla de transición codificada:]" in v.sint_txt.toPlainText()


# -- inventario de lo que falta -------------------------------------------------------------

#: textos armados del dominio y de la aplicación digitales fuera de ``Mensaje``: f-strings y
#: literales con palabras (no docstrings). Solo puede bajar (trinquete); lo que falta migrar.
#: Los 13 de DL-13 corte 21, a propósito: 5 errores de programación de ``mensajes.py`` y 2 de
#: ``seq/_distinguir_extraido.py`` (ValueError/KeyError internos), 2 contenidos del fichero
#: VCD, 2 salidas de herramientas externas que se comparan tal cual (``digital_externos``),
#: 1 metadato XML de la imagen marcada y 1 ``TEXTOS`` anotado de ``descripcion.py`` (ya se
#: traduce con ``TX.textos_descripcion``; el recuento solo reconoce ``TEXTOS = {...}``).
#: Corte 22: el alcance crece con ``execution/digital.py`` (la explicación de la captura del
#: analizador) y sus 6 errores en inglés del contrato E0 (``str(exc)``, que buscan las pruebas
#: E0.1; lo que ve la persona va con plantilla en ``detalle``): 13 + 6 = 19. Lo que ya estaba
#: en el alcance sigue en 13.
TOPE_TEXTOS_SIN_PLANTILLA = 19


_NO_DIGITAL_APP = {"digital_link_study.py"}  # SignalsLab (comunicaciones digitales: QPSK/APSK/ojo)


def _ficheros_digitales() -> list[Path]:
    raiz = SRC.parent.parent
    return [
        *SRC.rglob("*.py"),
        *(p for p in (raiz / "application").glob("digital*.py") if p.name not in _NO_DIGITAL_APP),
        *TRAZAS,
    ]


def _textos_sin_plantilla(detalle: dict | None = None) -> int:
    """Cuenta los textos sin plantilla. Si se pasa ``detalle``, anota aparte cuántos de ellos
    son literales idénticos a un texto del catálogo (etiquetas que la interfaz traduce con
    ``TX.tr``): solo informa; el tope cuenta todos."""
    import ast
    catalogo = set(TX.ES.values())
    ficheros = _ficheros_digitales()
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


#: segundo recuento, más amplio (DL-13 corte 21): también los textos cortos («la red», «usa sí o
#: no») y los f-strings cuyas palabras separan los campos («Grupo {n}: celdas {c}»), que el
#: primero no ve. Quedan fuera los literales idénticos a un texto del catálogo (etiquetas que la
#: interfaz traduce con ``TX.tr``), las claves y nombres sin espacios, las líneas de formatos de
#: fichero (``.latch``, LaTeX, XML) y los argumentos de comparaciones, índices, ``split``… y de
#: ``m``/``t``/``tr``. Solo puede bajar. Los 24 de corte 22, a propósito: 2 errores de
#: programación de ``mensajes.py``, 1 excepción interna del BDD (``INCONCLUSIVE``), 6 líneas
#: de cabecera del VCD (directivas del formato), 1 línea del informe de ``digital2/pasos.py``
#: que solo lleva el identificador del formato (`` `digital-trace/2` ``), 2 órdenes de
#: herramientas externas, 2 netlists de ejemplo que se cargan en un editor, 4 registros de
#: captura en inglés y los 6 errores en inglés del contrato E0 de ``execution/digital.py``
#: (nuevo en el alcance; lo que ve la persona va con plantilla en ``detalle``). Los informes
#: (``digital_informe.py``, 5), el informe de ``pasos.py`` (1) y las descripciones del
#: formato de proyecto (3) ya van con plantilla: 27 − 9 + 6 = 24.
TOPE_TEXTOS_CORTOS_SIN_PLANTILLA = 24

_NO_ARGS = {"startswith", "endswith", "split", "rsplit", "replace", "find", "rfind", "index",
            "strip", "lstrip", "rstrip", "join", "count", "partition", "rpartition",
            "removeprefix", "removesuffix", "compile", "match", "fullmatch", "search", "sub",
            "findall", "finditer", "get", "pop", "setdefault", "encode", "decode", "write",
            "getattr", "hasattr", "isinstance", "_m", "m", "t", "tr", "AssertionError",
            "RuntimeError", "TypeError", "KeyError", "NotImplementedError", "IndexError",
            "AttributeError", "SystemExit"}


def _textos_cortos_sin_plantilla(lista: list | None = None) -> int:
    import ast
    catalogo = {v for k, v in TX.ES.items() if not k.startswith("mensaje.")}
    raiz = SRC.parent.parent
    n = 0
    for f in _ficheros_digitales():
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        padres = {id(h): x for x in ast.walk(arbol) for h in ast.iter_child_nodes(x)}
        fuera = {id(x.body[0].value) for x in ast.walk(arbol)
                 if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
                 and x.body and isinstance(x.body[0], ast.Expr)
                 and isinstance(x.body[0].value, ast.Constant)}
        for x in ast.walk(arbol):
            if isinstance(x, (ast.Assign, ast.AnnAssign)):
                obj = x.targets if isinstance(x, ast.Assign) else [x.target]
                if any(isinstance(o, ast.Name) and o.id.startswith("TEXTOS") for o in obj):
                    fuera |= {id(c) for c in ast.walk(x.value)}
            if isinstance(x, ast.JoinedStr):              # las partes de un f-string
                fuera |= {id(v) for v in x.values}
        for x in ast.walk(arbol):
            if id(x) in fuera:
                continue
            if isinstance(x, ast.JoinedStr):
                lit = "".join(v.value for v in x.values if isinstance(v, ast.Constant))
            elif isinstance(x, ast.Constant) and isinstance(x.value, str):
                lit = x.value
                if lit in catalogo:
                    continue
            else:
                continue
            p = padres.get(id(x))
            if isinstance(p, (ast.Compare, ast.Assert, ast.FormattedValue)) or \
                    (isinstance(p, ast.Subscript) and p.slice is x) or \
                    (isinstance(p, ast.Dict) and any(k is x for k in p.keys)):
                continue
            if isinstance(p, ast.Call):
                fn = p.func
                nombre = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
                if nombre in _NO_ARGS:
                    continue
            if "{{" in lit or "xxx" in lit or "\\" in lit or "<" in lit or \
                    lit.lstrip()[:1] in "." or " " not in lit.strip():
                continue
            pal = re.findall(r"[A-Za-záéíóúñÁÉÍÓÚÑ]{2,}", lit)
            if len(pal) < 2 or not any(len(w) >= 3 and w[1:].islower() for w in pal):
                continue
            n += 1
            if lista is not None:
                lista.append(f"{f.relative_to(raiz)}:{x.lineno}: {lit[:60]!r}")
    return n


def test_inventario_amplio_de_textos_del_dominio():
    lista: list = []
    n = _textos_cortos_sin_plantilla(lista)
    print(f"\ntextos cortos sin plantilla (recuento amplio): {n}")
    assert n <= TOPE_TEXTOS_CORTOS_SIN_PLANTILLA, "\n".join(lista)

#: tercer recuento (DL-13 corte 22): las etiquetas de **una sola palabra** sin campos, que los
#: otros dos no ven («Prueba », « negada», «(nada)», «combinaciones»…). Cuenta un literal de una
#: palabra (3+ letras, con minúsculas) que no es del catálogo, ni de ``TEXTOS``/``__all__``, ni
#: una docstring, ni un argumento de comparaciones, índices, ``split``/``startswith``…, y que
#: **parece texto para personas**: va pegado con ``+``, es un campo de un ``Mensaje`` (dentro
#: de ``_v(…)`` o como argumento de ``_m``, también tras un ``x if c else y``) o empieza en
#: mayúscula / lleva espacios o «:» alrededor. Quedan fuera las directivas de un formato de
#: fichero (``.inputs ``, ``.ilb ``), trozos de código (``max(``, ``Notacion(``) y las etiquetas
#: de tipos internas (``Nil``, ``Pair``, ``BSeq``…; ``Cin``/``Cout`` son pines). Solo puede bajar.
TOPE_ETIQUETAS_SUELTAS = 0
_ETIQUETAS_INTERNAS = {"Nil", "Pair", "Cons", "Some", "Left", "Right", "Found", "Cont", "True",
                       "False", "None", "Infinity", "Cin", "Cout", "BSeq", "BTimeout"}


def _etiquetas_sueltas_sin_plantilla(lista: list | None = None) -> int:
    import ast
    catalogo = {v for k, v in TX.ES.items() if not k.startswith("mensaje.")}
    raiz = SRC.parent.parent
    n = 0
    for f in _ficheros_digitales():
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        padres = {id(h): x for x in ast.walk(arbol) for h in ast.iter_child_nodes(x)}
        fuera = {id(x.body[0].value) for x in ast.walk(arbol)
                 if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
                 and x.body and isinstance(x.body[0], ast.Expr)
                 and isinstance(x.body[0].value, ast.Constant)}
        for x in ast.walk(arbol):
            if isinstance(x, (ast.Assign, ast.AnnAssign)):
                obj = x.targets if isinstance(x, ast.Assign) else [x.target]
                if any(isinstance(o, ast.Name) and (o.id.startswith("TEXTOS") or o.id == "__all__")
                       for o in obj):
                    fuera |= {id(c) for c in ast.walk(x.value)}
            if isinstance(x, ast.JoinedStr):
                fuera |= {id(v) for v in x.values}
        for x in ast.walk(arbol):
            if id(x) in fuera or not (isinstance(x, ast.Constant) and isinstance(x.value, str)):
                continue
            lit = x.value
            pal = lit.strip(" :·.()")
            if not re.fullmatch(r"[A-Za-záéíóúñÁÉÍÓÚÑ]{3,}", pal) or not re.search(r"[a-záéíóúñ]{2}", pal) \
                    or pal in _ETIQUETAS_INTERNAS or lit in catalogo or lit.startswith(".") \
                    or lit.endswith("("):
                continue
            p = padres.get(id(x))
            if isinstance(p, ast.Tuple):                 # startswith(("a", "b"))
                p = padres.get(id(p))
            if isinstance(p, (ast.Compare, ast.Assert, ast.FormattedValue)) or \
                    (isinstance(p, ast.Subscript) and p.slice is x) or \
                    (isinstance(p, ast.Dict) and any(k is x for k in p.keys)):
                continue
            if isinstance(p, ast.Call):
                fn = p.func
                if (fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")) in _NO_ARGS:
                    continue
            h, q = x, padres.get(id(x))
            while isinstance(q, (ast.IfExp, ast.BoolOp)) and (not isinstance(q, ast.IfExp) or q.test is not h):
                h, q = q, padres.get(id(q))
            es_campo = (isinstance(q, ast.Call) and getattr(q.func, "id", "") in ("_v", "valor")
                        and q.args and q.args[0] is h) or \
                (isinstance(q, ast.keyword) and getattr(padres[id(q)].func, "id", "") in ("_m", "m"))
            pegado = isinstance(padres.get(id(x)), ast.BinOp) and isinstance(padres[id(x)].op, ast.Add)
            etiqueta = pal[0].isupper() or lit != lit.strip() or lit.endswith(":")
            if es_campo or pegado or etiqueta:
                n += 1
                if lista is not None:
                    lista.append(f"{f.relative_to(raiz)}:{x.lineno}: {lit!r}")
    return n


def test_inventario_de_etiquetas_de_una_palabra():
    lista: list = []
    n = _etiquetas_sueltas_sin_plantilla(lista)
    print(f"\netiquetas de una palabra sin plantilla: {n}")
    assert n <= TOPE_ETIQUETAS_SUELTAS, "\n".join(lista)


def test_inventario_de_textos_del_dominio():
    detalle: dict = {}
    n = _textos_sin_plantilla(detalle)
    print(f"\ntextos del dominio y la aplicación digitales sin plantilla: {n} (de ellos, "
          f"{detalle.get('en_catalogo', 0)} literales idénticos a un texto del catálogo)")
    assert n <= TOPE_TEXTOS_SIN_PLANTILLA, n


# -- corte 21: el resto del dominio y de la aplicación digitales, y sus vistas ---------------

def test_resto_del_dominio_con_plantilla(idioma_prueba):
    from academic_core.domain.digital import drc as DRC
    from academic_core.domain.digital import msi as MSI
    from academic_core.domain.digital.boolean import kmap as K
    from academic_core.domain.digital.boolean import parse as P
    from academic_core.domain.digital.boolean import qm as Q
    from academic_core.domain.digital.boolean import synth as S
    with pytest.raises(AcademicCoreError) as e:          # error de sintaxis (BoolParseError)
        P.parse_expr("A+")
    assert str(e.value) == "INVALID_EXPR: falta un operando después de «+» (posición 2)"
    assert TX.error(e.value) == "[falta un operando después de «+» (posición 2)]"
    with pytest.raises(AcademicCoreError) as e:          # parámetro de un bloque MSI
        MSI.multiplexor(0)
    assert TX.error(e.value) == ("[[el número de bits de selección] tiene que ser un entero "
                                 "entre 1 y 5]") or TX.error(e.value).startswith("[")
    m = K.mapa("ABC", [1, 3, 5, 7])
    imp = Q.quine_mccluskey(3, [1, 3, 5, 7]).soluciones[0].implicantes[0]
    g = K.explicar_grupo(m, imp, 1)                       # f-string corto (recuento amplio)
    assert g == "Grupo 1: celdas 1, 3, 5, 7 → C (A y B cambian dentro del grupo y se eliminan)"
    assert TX.mensaje(g) == ("[Grupo 1: celdas 1, 3, 5, 7 → C ([A y B cambian dentro del grupo "
                             "y se eliminan])]")
    h = DRC.check_design({"g1": {"type": "AND", "n": 9}}, [])[0]   # hallazgo y su arreglo
    assert (h.mensaje, h.arreglo) == ("AND con 9 entradas (admite 2 a 8)",
                                      "corrige el número de entradas")
    assert (TX.mensaje(h.mensaje), TX.mensaje(h.arreglo)) == (
        "[AND con 9 entradas (admite 2 a 8)]", "[corrige el número de entradas]")
    x = S.sintetizar("AB", [1, 2], objetivo="nand").explicacion()
    assert x.startswith("Síntesis solo NAND (desde la SOP mínima):\n1. ")
    assert TX.mensaje(x).startswith("[Síntesis [solo NAND (desde la SOP mínima)]:]\n1. ")


def test_resto_del_dominio_con_la_coma_de_la_region(en_espanol):
    from academic_core.domain.digital import drc as DRC
    h = DRC.check_design({"g1": {"type": "AND", "n": 12345}}, [])[0]
    assert h.mensaje == "AND con 12345 entradas (admite 2 a 8)"      # el español de siempre
    assert TX.mensaje(h.mensaje) == "AND con 12.345 entradas (admite 2 a 8)"  # repr → número


# -- DL-13 corte 22 -----------------------------------------------------------------------------

def test_ley_en_minusculas_y_notas_con_plantilla(idioma_prueba):
    """«… por idempotencia» y la nota de la ley salen en el idioma en uso (antes, en español
    dentro de la frase traducida)."""
    from academic_core.application import digital_lab as L
    texto = TX.mensaje(L.por_que("algebra", "F(A,B,C) = Σm(1,3,5,7)").texto)
    assert "[idempotencia]" in texto or "[absorción]" in texto or "[adyacencia (combinación)]" in texto
    x = M.NombreEnMinusculas("Idempotencia")
    assert x == "idempotencia" and x.original == "Idempotencia"
    assert pickle.loads(pickle.dumps(x)).original == "Idempotencia"
    assert TX.mensaje(x) == "[idempotencia]"
    assert TX.mensaje(M.NombreEnMinusculas("no está en el catálogo")) == "no está en el catálogo"


def test_capital_fijo_y_campo_de_un_mensaje(idioma_prueba):
    from academic_core.domain.digital import (
        ejercicios,  # noqa: F401 - registra sus plantillas
    )
    c = M.Capital(M.m("dd.ejercicios.w.prueba", contra="x"))
    assert c == "Prueba x." and pickle.loads(pickle.dumps(c)) == c
    assert TX.mensaje(c) == "[Prueba x.]"
    assert TX.mensaje(M.Capital(M.m("dd.ejercicios.w.combinaciones"))) == "[combinaciones]"
    assert M.fijo(87.4, ".0f") == Decimal(87) and M.fijo(5, "03b") == "101"
    assert M.fijo(255, "X") == "FF" and M.fijo(Decimal("2.5"), ".2f") == Decimal("2.50")
    y = M.m("dd.ejercicios.w.prueba", contra="z")
    assert M.campo(y) is y and M.campo(7) == 7 and M.campo(Decimal("1E+3")) == "1E+3"


def test_errores_del_dominio_llevan_plantilla_tambien_en_la_traza(idioma_prueba):
    """El mensaje de un error que la traza E0 anota guarda la plantilla (mismo texto), y la
    posición de un error tras la cabecera ``F(…) =`` se corre sin perderla."""
    from academic_core.application import digital_lab as L
    from academic_core.domain.digital.boolean import parse as P
    r = L.por_que("tabla", "A+")
    assert "✘ [falta un operando después de «+» (posición 2)]" in TX.mensaje(r.texto)
    with pytest.raises(P.BoolParseError) as e:
        P.parse_function("F(A,B) = A + + B")
    assert e.value.detalle == "falta un operando antes de «+» en la posición 14"
    assert TX.error(e.value) == "[falta un operando antes de «+» en la posición 14]"
    from academic_core.domain.digital.boolean import hazards as H
    with pytest.raises(Exception) as e2:
        H.riesgos_estaticos(P.parse_expr("A⊕B"))
    assert TX.error(e2.value).startswith("[la expresión tiene que ser")


def test_ficheros_e_informes_en_el_idioma(idioma_prueba):
    """El informe (md/tex/html), la demostración exportada y las descripciones de contenidos
    del proyecto: con ``texto=TX.mensaje``, en el idioma en uso; sin él, el español de siempre
    (y el formato del fichero intacto)."""
    from academic_core.application import digital_galeria as GAL
    from academic_core.application import digital_lab as L
    from academic_core.application.digital_informe import informe
    from academic_core.application.digital_proyectos import TIPOS_CONTENIDO
    d = GAL.ejemplo("semisumador")
    md = informe(d, "md", None, TX.mensaje)
    # (Markdown escapa los corchetes del idioma de prueba)
    assert "## \\[Resumen\\]" in md and "- \\[Entradas (2): A, B\\]" in md and "\\[Sin errores.\\]" in md
    assert "## Resumen" in informe(d, "md") and "Sin errores." in informe(d, "md")
    tex = informe(d, "tex", "e.pdf", TX.mensaje)
    assert "\\subsection*{[Esquema]}" in tex and tex.startswith("\\documentclass")
    assert "<h2>[Función lógica]</h2>" in informe(d, "html", "<svg/>", TX.mensaje)
    pasos = L.exportar_demostracion(L.preparar_paso_a_paso(d), "markdown", "paso", TX.mensaje)
    assert pasos.startswith("# [Simulación paso a paso]")
    assert "[Traza] `digital-trace/2`" in pasos and "[Arranque] (t = 0)" in pasos
    assert TX.mensaje(TIPOS_CONTENIDO["fsm"]).startswith("[diagrama de estados")
    assert TIPOS_CONTENIDO["informe"] == "{formato: md|tex|html, texto} (informes DL-10)"


def test_explicacion_de_la_captura_en_el_idioma(idioma_prueba):
    """La explicación de una transición del analizador lógico (execution/digital.py, que
    comparte ``explain_service``) sale del catálogo; sus errores, con plantilla en ``detalle``
    y ``str(exc)`` en inglés como antes."""
    from academic_core.application.digital_service import (
        AnalyzerRequest,
        DigitalAnalysisService,
    )
    from academic_core.application.explain_service import (
        ExplainService,
        transition_explanation,
    )
    from academic_core.domain.execution import digital as ED
    svc = DigitalAnalysisService()
    ex = ExplainService(None, digital=svc)
    tr = ex.capture_trace(AnalyzerRequest("half_adder", ("a", "b", "sum", "carry"), "0", "6"), True)
    x = transition_explanation(tr, "sum", 0)
    assert TX.mensaje(x.why).startswith("[Causa de") or TX.mensaje(x.why).startswith("[")
    assert all(TX.mensaje(c).split(": ", 1)[1].startswith("[") for c in x.checks)
    fuera = transition_explanation(tr, "sum", 999)
    assert TX.mensaje(fuera.why) == "[La transición no está detallada en la traza (fuera de rango o por encima del límite de detalle).]"
    with pytest.raises(Exception) as e:
        ED.explain_capture(None, None)
    assert "explain_capture needs a DigitalCircuit" in str(e.value)
    assert TX.error(e.value) == "[explain_capture necesita un DigitalCircuit y un CaptureConfig]"


def test_ayuda_msi_y_palabras_sueltas_en_el_idioma(idioma_prueba):
    from academic_core.domain.digital import msi as MSI
    a = TX.mensaje(MSI.ayuda("MUX"))
    assert a.startswith("[MUX — [2^k : 1. Entradas D") and "[Parámetros:" not in a.split("\n")[0]
    from academic_core.domain.digital import ejercicios as EJ
    from academic_core.domain.digital.digital2 import (
        carreras,  # noqa: F401 - sus plantillas
    )
    # las palabras que eran campos sueltos («combinaciones», «s» del plural, «pasa»/«falla»)
    for clave in ("dd.ejercicios.w.combinaciones", "dd.d2.carreras.w.plural", "ex.verif.w.pasa",
                  "dd.bool.kmap.w.valen", "app.lab.w.logico", "dd.drc.w.negada"):
        assert TX.mensaje(M.m(clave)) == f"[{M.PLANTILLAS[clave]}]"
    assert EJ is not None


def test_vistas_muestran_el_resto_con_plantilla(qapp, idioma_prueba):
    from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
    v = DigitalKarnaughView()
    v.entrada.setText("A+")
    v.resolver()
    assert v.estado.text() == "[falta un operando después de «+» (posición 2)]"
    v.entrada.setText("F(A,B,C) = Σm(1,3,5,7)")
    v.resolver()
    assert v.detalle.toPlainText().startswith("[Grupo 1: celdas 1, 3, 5, 7 → C")


def test_muestrame_por_que_con_plantilla(idioma_prueba):
    """Cada línea con palabras de «Muéstrame por qué» (tabla, canónica, Karnaugh, QM, álgebra,
    comprobación y todas las calculadoras que no usan el circuito) sale del catálogo."""
    from academic_core.application import digital_calc as C
    from academic_core.application import digital_lab as L
    casos = [lambda q=q, e=e: L.por_que(q, e)
             for q in ("tabla", "canonica", "karnaugh", "qm", "algebra")
             for e in ("F(A,B,C) = Σm(1,3,5,7)", "A'B + AB'", "F(A,B) = Σm(0,1,2,3)")]
    casos += [lambda q=q: L.por_que_comprobacion(q, a="A+B", b="B+A", texto_asercion="A -> A+B")
              for q in ("equivalencia", "asercion")]
    casos += [lambda c=c: C.por_que(c.id, {k[0]: k[3] for k in c.campos})
              for c in C.CALCULADORAS if not c.circuito]
    sueltas = []
    for f in casos:
        for linea in TX.mensaje(f().texto).split("\n"):
            s = re.sub(r"^[\s⚠✔✘·]*", "", linea)
            if s and not s.startswith("[") and re.search(r"[a-záéíóúñ]{3,}", s):
                sueltas.append(linea)
    assert len(casos) == 53
    assert not sueltas, sueltas[:5]


def test_nombre_del_catalogo_como_campo(idioma_prueba):
    from academic_core.application import digital_lab as L
    texto = L.por_que("algebra", "F(A,B) = Σm(0,1,2,3)").texto
    paso = texto.split("\n")[2]
    assert paso == "1. Idempotencia: A'B' + A'B + AB' + AB → A'B' + A'B' + A'B + AB' + AB"
    assert TX.mensaje(texto).split("\n")[2] == (
        "[1. [Idempotencia]: A'B' + A'B + AB' + AB → A'B' + A'B' + A'B + AB' + AB]")
    assert TX.mensaje(M.Nombre("no está en el catálogo")) == "no está en el catálogo"
