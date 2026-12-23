"""DL-11: latches, biestables y multiplexores 2ⁿ:1 en el lector de esquemas.

Qué se prueba y con qué oráculo:

- **Lista** (``leer_lista``): las ecuaciones de estado siguiente que da el lector se
  comparan, para todas las combinaciones, con las funciones del dominio secuencial DL-8
  (``seq.biestables``: ``caracteristica``, ``latch_sr_nor``, ``latch_sr_nand``,
  ``latch_d``), que no comparten código con el lector.
- **Geometría sintética** (lo que daría la visión, construido a mano): caja de biestable con
  los nombres de sus pines, reloj con burbuja, Q y Q'; multiplexor 4:1 y 8:1 con «MUX».
- **Imagen** (OCR real): latches de NOR/NAND y biestables D, T, JK y SR **exportados por el
  editor de esta app** (DL-10), leídos y comparados con el diseño de partida. Que se lean
  los dibujos de esta app no dice nada de los de otros: eso solo lo miden los recortes
  oficiales (matriz DL-11 §3).
- **Falla cerrado**: un lazo que oscila, un lazo que no se corta en un punto, pines que no
  cuadran, un latch D al editor.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import test_dl11_esquema as E

from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean.expr import evaluate, to_text
from academic_core.domain.digital.seq import biestables as B


def _sig(lec, nombre=None):
    (e,) = [x for x in lec.estados if nombre is None or x.nombre == nombre]
    return e


def _vale(expr, **asig) -> int:
    return evaluate(expr, asig)


# -- 1. lista: ecuaciones de estado frente al dominio DL-8 -------------------------------------

@pytest.mark.parametrize(("tipo", "linea"), [("D", "DFF(A, C)"), ("T", "TFF(A, C)"),
                                             ("JK", "JKFF(A, B, C)"), ("SR", "SRFF(A, B, C)")])
def test_biestable_por_flanco_igual_que_su_tabla_caracteristica(tipo, linea):
    lec = LE.leer_lista(f"F1 = {linea}\nQ = F1")
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert (e.nombre, e.clase, e.elemento) == ("Q", tipo + "FF", "F1")
    assert e.reloj is not None and to_text(e.reloj) == "C"
    pines = B.PINES[tipo]
    comparadas = 0
    for q, *vs in itertools.product((0, 1), repeat=1 + len(pines)):
        esperado = B.caracteristica(tipo, q, dict(zip(pines, vs)))
        if esperado is None:                     # S = R = 1: prohibido (se avisa)
            assert tipo == "SR"
            continue
        asig = dict(zip("AB", vs)) | {"Q": q}
        assert _vale(e.siguiente, **asig) == esperado
        comparadas += 1
    assert comparadas == 2 ** (1 + len(pines)) - (2 if tipo == "SR" else 0)
    assert dict(lec.expresiones)["Q"] == LE.Var("Q")
    assert any("prohibido" in str(a) for a in lec.avisos) == (tipo == "SR")


@pytest.mark.parametrize("tipo", ["NOR", "NAND"])
def test_latch_sr_de_puertas_cruzadas(tipo):
    # NOR: Q = NOR(R, Q'), Q' = NOR(S, Q); NAND: Q = NAND(S', Q'), Q' = NAND(R', Q)
    a, b = ("R", "S") if tipo == "NOR" else ("S", "R")
    lec = LE.leer_lista(f"G2 = {tipo}({b}, G1)\nG1 = {tipo}({a}, G2)\nP = G2\nQ = G1")
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert (e.nombre, e.clase, e.elemento) == ("Q", f"LATCH_SR_{tipo}", "G1")
    oraculo = B.latch_sr_nor if tipo == "NOR" else B.latch_sr_nand
    for s, r, q in itertools.product((0, 1), repeat=3):
        assert _vale(e.siguiente, S=s, R=r, Q=q) == oraculo(s, r, q)[0], (s, r, q)
    aviso = next(str(x) for x in lec.avisos if "cruzadas" in str(x))
    assert ("S = S, R = R" in aviso) if tipo == "NOR" else ("S' = S, R' = R" in aviso)
    # Q' = la otra puerta, en función del estado
    p = dict(lec.expresiones)["P"]
    for s, r, q in itertools.product((0, 1), repeat=3):
        assert _vale(p, S=s, R=r, Q=q) == (1 - (s or q) if tipo == "NOR" else 1 - (r and q))


def test_latch_d_con_habilitacion_de_cuatro_nand():
    lec = LE.leer_lista("G1 = NAND(D, G)\nN = NOT(D)\nG2 = NAND(N, G)\nG3 = NAND(G1, G4)\n"
                        "G4 = NAND(G2, G3)\nQ = G3")
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert e.clase == "LATCH_SR_NAND"
    for g, d, q in itertools.product((0, 1), repeat=3):
        assert _vale(e.siguiente, G=g, D=d, Q=q) == B.latch_d(g, d, q)


def test_latch_d_de_mux_con_lazo_es_un_lazo_generico():
    lec = LE.leer_lista("N1 = NOT(G)\nA1 = AND(D, G)\nA2 = AND(G1, N1)\nG1 = OR(A1, A2)\nQ = G1")
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert e.clase == "LAZO" and e.nombre == "Q"
    for g, d, q in itertools.product((0, 1), repeat=3):
        assert _vale(e.siguiente, G=g, D=d, Q=q) == B.latch_d(g, d, q)
    assert any("lazo" in str(a) for a in lec.avisos)


def test_latch_con_not_de_salida_fuera_del_lazo_el_estado_es_q():
    # Q llega por un NOT fuera del lazo (medido: UCI P2b a x4): el corte cae en el nodo del
    # lazo (G5) pero el estado toma el nombre de la terminal Q, con la funcion del dibujo
    lec = LE.leer_lista("N1 = AND(R, C)\nN2 = AND(S, C)\nG3 = OR(N1, G6)\nG4 = OR(G5, N2)\n"
                        "G5 = NOT(G3)\nG6 = NOT(G4)\nB1 = NOT(G5)\nQ = B1\nP = G6")
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert e.nombre == "Q" and e.clase == "LAZO"
    for r, s, c, q in itertools.product((0, 1), repeat=4):
        # Q(t+) = G3(t) con G5(t) = Q'(t): RC + Q*(SC)'
        assert _vale(e.siguiente, R=r, S=s, C=c, Q=q) == int(bool(r and c) or (q and not (s and c)))


def test_caja_latch_d_por_nivel():
    lec = LE.leer_lista("L1 = DLATCH(D, G)\nQ = L1")
    e = _sig(lec)
    assert e.clase == "DLATCH" and e.reloj is None
    for g, d, q in itertools.product((0, 1), repeat=3):
        assert _vale(e.siguiente, G=g, D=d, Q=q) == B.latch_d(g, d, q)


def test_contador_con_realimentacion_a_traves_del_biestable():
    lec = LE.leer_lista("G1 = NOT(F1)\nF1 = DFF(G1, C)\nQ = F1")
    assert lec.error is None
    e = _sig(lec)
    assert to_text(e.siguiente) == "Q'"                 # divide por dos
    assert not any("lazo" in str(a) for a in lec.avisos)


def test_dos_biestables_en_cadena():
    lec = LE.leer_lista("F1 = DFF(A, C)\nF2 = DFF(F1, C)\nX = F1\nY = F2")
    assert lec.error is None
    assert {(e.nombre, to_text(e.siguiente)) for e in lec.estados} == {("X", "A"), ("Y", "X")}


@pytest.mark.parametrize(("texto", "clave"), [
    ("G1 = AND(A, G2)\nG2 = NOT(G1)\nY = G2", "dd.esquema.lazo_oscila"),
    ("G1 = NOT(G3)\nG2 = NOT(G1)\nG3 = NOT(G2)\nY = G3", "dd.esquema.lazo_oscila"),
    ("G1 = NOR(A, G2, G4)\nG2 = NOR(G1, B)\nG3 = NOR(G2, G4)\nG4 = NOR(G3, C)\nY = G4",
     "dd.esquema.lazo_sin_corte"),
    ("F1 = DFF(A)\nQ = F1", "dd.esquema.entradas_puerta"),
    ("F1 = JKFF(A, B)\nQ = F1", "dd.esquema.entradas_puerta"),
    ("F1 = TFF(A, B, C)\nQ = F1", "dd.esquema.entradas_puerta"),
])
def test_secuencial_que_no_se_lee_falla_cerrado(texto, clave):
    lec = LE.leer_lista(texto)
    assert lec.error is not None and lec.error.clave == clave, lec.error
    assert not lec.expresiones and not lec.estados


def test_lazo_con_demasiadas_variables_falla_cerrado():
    fs = ", ".join(f"x{i}" for i in range(LE.MAX_VARIABLES_LAZO + 1))
    lec = LE.leer_lista(f"G1 = AND({fs}, G2)\nG2 = OR(G1, y)\nY = G2")
    assert lec.error is not None and lec.error.clave == "dd.esquema.lazo_grande"


def test_combinacional_sigue_sin_estados():
    lec = LE.leer_lista("G1 = AND(A, B)\nY = G1")
    assert lec.error is None and not lec.estados and not lec.secuencial


# -- 2. texto de una caja de biestable ---------------------------------------------------------

@pytest.mark.parametrize(("texto", "esperado"), [
    ("DFF", ("DFF", ("D", "CLK"))), ("JKFF", ("JKFF", ("J", "K", "CLK"))),
    ("D Q CLK Q", ("DFF", ("D", "CLK"))), ("1D C1 Q", ("DFF", ("D", "CLK"))),
    ("J Q CLK K Q'", ("JKFF", ("J", "CLK", "K"))), ("J Q K Q", ("JKFF", ("J", "CLK", "K"))),
    ("T Q > Q", ("TFF", ("T", "CLK"))), ("S Q C R Q", ("SRFF", ("S", "CLK", "R"))),
    ("D Q EN Q", ("DLATCH", ("D", "G"))), ("D Q G", ("DLATCH", ("D", "G"))),
    ("D", None), ("Q", None), ("D Q", None),            # sin reloj ni habilitación: ambiguo
    ("S Q R Q", None),                                   # latch SR en caja: no se adivina
    ("D Q CLK EN", None), ("J K D Q CLK", None), ("D Q CLK X", None), ("A", None), ("", None),
])
def test_biestable_por_texto(texto, esperado):
    assert LE.biestable_por_texto(texto) == esperado


# -- 3. geometría sintética --------------------------------------------------------------------

def _caja_biestable(texto, pines_y, salidas=("Q", "P"), burbuja_reloj=None):
    """Caja (300, 40)-(380, 180); un terminal de entrada por pin y uno de salida por Q/Q'."""
    d = E.Dibujo()
    d.marcos.append(LE.MarcoE(300, 40, 380, 180, texto, 90, ()))
    nombres = "ABC"
    for j, y in enumerate(pines_y):
        d.terminal(nombres[j], 0, y - 12)
        fin = 300
        if burbuja_reloj == j:
            d.anillos.append((300 - E.R, y, E.R))
            fin = 300 - 2 * E.R
        d.segmentos.append(LE.SegmentoE(40, y, fin, y))
    for j, nombre in enumerate(salidas):
        y = 70 + 80 * j
        d.terminal(nombre, 600, y - 12, entrada=False)
        d.segmentos.append(LE.SegmentoE(380, y, 600, y))
    return d


def test_caja_d_con_q_y_q_negada():
    lec = _caja_biestable("D Q CLK Q", (70, 150)).leer()
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert (e.clase, to_text(e.siguiente), to_text(e.reloj)) == ("DFF", "A", "B")
    ex = dict(lec.expresiones)
    assert ex["Q"] == LE.Var("Q") and to_text(ex["P"]) == "Q'"
    assert lec.revisar and any("biestable" in str(a) for a in lec.avisos)
    assert any(p.dudosa for p in lec.puertas if p.tipo == "DFF")


def test_reloj_con_burbuja_es_flanco_de_bajada():
    lec = _caja_biestable("D Q CLK Q", (70, 150), burbuja_reloj=1).leer()
    assert lec.error is None, lec.error
    assert to_text(_sig(lec).reloj) == "B'"


def test_caja_jk_reloj_en_medio():
    lec = _caja_biestable("J Q CLK K Q", (60, 110, 160), salidas=("Q",)).leer()
    assert lec.error is None, lec.error
    e = _sig(lec)
    assert e.clase == "JKFF" and to_text(e.reloj) == "B"
    for j, k, q in itertools.product((0, 1), repeat=3):
        assert _vale(e.siguiente, A=j, C=k, Q=q) == B.caracteristica("JK", q, {"J": j, "K": k})


@pytest.mark.parametrize(("texto", "pines", "clave"), [
    ("D Q CLK Q", (70,), "dd.esquema.biestable_pines"),
    ("J Q CLK K Q", (60, 160), "dd.esquema.biestable_pines"),
])
def test_caja_con_pines_que_no_cuadran_falla_cerrado(texto, pines, clave):
    lec = _caja_biestable(texto, pines).leer()
    assert lec.error is not None and lec.error.clave == clave, lec.error


def test_caja_con_tres_salidas_falla_cerrado():
    d = _caja_biestable("D Q CLK Q", (70, 150))
    d.terminal("Z", 600, 98, entrada=False)
    d.segmentos.append(LE.SegmentoE(380, 110, 600, 110))
    lec = d.leer()
    assert lec.error is not None and lec.error.clave == "dd.esquema.biestable_salidas"


def _mux_n(bits: int, selecciones: int | None = None):
    """Multiplexor 2^bits:1: datos A, B, C… de arriba abajo; selecciones S1, S0… por abajo,
    de izquierda a derecha."""
    n = 2 ** bits
    sel = bits if selecciones is None else selecciones
    d = E.Dibujo()
    alto = 40 * n
    y0, y1 = 20, 20 + alto
    d.segmentos += [LE.SegmentoE(300, y0, 300, y1), LE.SegmentoE(340, y0 + 40, 340, y1 - 40)]
    datos = "ABCDEFHJ"[:n]
    for j, nombre in enumerate(datos):
        y = y0 + 20 + 40 * j
        d.terminal(nombre, 0, y - 12)
        d.segmentos.append(LE.SegmentoE(40, y, 300, y))
    ss = [f"S{sel - 1 - b}" for b in range(sel)]
    for b, nombre in enumerate(ss):
        x = 308 + 10 * b
        y = y1 + 40 + 30 * b
        d.terminal(nombre, 0, y - 12)
        d.segmentos += [LE.SegmentoE(40, y, x, y), LE.SegmentoE(x, y1 - 12 + 2 * b, x, y)]
    cy = (y0 + y1) // 2
    d.terminal("Y", 600, cy - 12, entrada=False)
    d.segmentos.append(LE.SegmentoE(340, cy, 600, cy))
    rotulos = [LE.RotuloE(305, cy - 6, 335, cy + 6, "MUX", 90, False)]
    return d, rotulos, datos, ss


@pytest.mark.parametrize("bits", [2, 3])
def test_mux_4a1_y_8a1_se_leen_como_puertas(bits):
    d, rotulos, datos, ss = _mux_n(bits)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is None, lec.error
    (nombre, e), = lec.expresiones
    assert nombre == "Y"
    for vs in itertools.product((0, 1), repeat=len(datos) + bits):
        asig = dict(zip([*datos, *ss], vs))
        indice = int("".join(str(asig[s]) for s in ss), 2)       # S1 de más peso
        assert evaluate(e, asig) == asig[datos[indice]]
    assert any(f"{2 ** bits}:1" in str(a) for a in lec.avisos)
    assert lec.revisar


def test_mux_4a1_con_una_sola_seleccion_falla_cerrado():
    d, rotulos, _datos, _ss = _mux_n(2, selecciones=1)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None and lec.error.clave == "dd.esquema.bloque_msi"


# -- 4. al editor ------------------------------------------------------------------------------

def test_al_editor_biestables_y_latch_de_puertas():
    from academic_core.application import digital_lectura_imagen as LI
    d = LI.esquema_a_diseno(LE.leer_lista("F1 = JKFF(J, K, C)\nB1 = BUF(F1)\nQ = B1"))
    assert d.elements["F1"]["type"] == "JKFF"
    assert sorted(d.wires) == sorted([("J", "F1", 0), ("K", "F1", 1), ("C", "F1", 2), ("F1", "Q", 0)])
    d = LI.esquema_a_diseno(LE.leer_lista("G1 = NOR(R, G2)\nG2 = NOR(S, G1)\nQ = G1"))
    assert ("G2", "G1", 1) in d.wires and ("G1", "G2", 1) in d.wires


def test_latch_d_en_caja_no_va_al_editor():
    from academic_core.application import digital_lectura_imagen as LI
    with pytest.raises(ValueError, match="latch D"):
        LI.esquema_a_diseno(LE.leer_lista("L1 = DLATCH(D, G)\nQ = L1"))


# -- 5. imagen exportada por el editor (OCR real) ----------------------------------------------

def _diseno(construye):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_intercambio import _colocar
    d = DigitalDesign("x")
    for n in "ABC":
        e = d.add_input()
        d.rename(e, n)
    construye(d)
    _colocar(d)
    return d


def _ff(tipo):
    def construye(d):
        f = d.add_gate(tipo)
        for k in range(len(B.PINES[tipo[:-2]]) + 1):
            d.connect("ABC"[k], f, k)
        o = d.add_output()
        d.rename(o, "Q")
        d.connect(f, "Q", 0)
    return construye


def _latch(tipo):
    def construye(d):
        a, b = d.add_gate(tipo), d.add_gate(tipo)
        d.connect("A", a, 0)
        d.connect(b, a, 1)
        d.connect("B", b, 0)
        d.connect(a, b, 1)
        for nombre, g in (("Q", a), ("Y", b)):
            o = d.add_output()
            d.rename(o, nombre)
            d.connect(g, nombre, 0)
    return construye


def _divisor(d):
    f = d.add_gate("DFF")
    n = d.add_gate("NOT")
    d.connect(f, n, 0)
    d.connect(n, f, 0)
    d.connect("A", f, 1)
    o = d.add_output()
    d.rename(o, "Q")
    d.connect(f, "Q", 0)


CASOS_IMAGEN = {"DFF": _ff("DFF"), "TFF": _ff("TFF"), "JKFF": _ff("JKFF"), "SRFF": _ff("SRFF"),
                "NOR": _latch("NOR"), "NAND": _latch("NAND"), "divisor": _divisor}


@pytest.mark.parametrize("estilo", ["iec", "ansi"])
@pytest.mark.parametrize("caso", list(CASOS_IMAGEN))
def test_secuencial_exportado_por_el_editor_se_lee(qapp, caso, estilo):
    from test_dl11_esquema_imagen import _sin_marca
    from test_dl11_vision import _hace_falta
    _hace_falta()
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.ui.digital_imagen import esquema_png
    d = _diseno(CASOS_IMAGEN[caso])
    r = LI.leer_imagen(_sin_marca(esquema_png(d, 2.0, estilo)), "esquema")
    lec = r.lectura
    assert lec.error is None, (lec.error, r.texto)
    e = _sig(lec, "Q")
    if caso in ("NOR", "NAND"):
        assert e.clase == f"LATCH_SR_{caso}"
        oraculo = B.latch_sr_nor if caso == "NOR" else B.latch_sr_nand
        # Q = puerta(A, Q'): en NOR A es R; en NAND, A es S'
        for x, y, q in itertools.product((0, 1), repeat=3):
            s, rr = (y, x) if caso == "NOR" else (x, y)
            assert _vale(e.siguiente, A=x, B=y, Q=q) == oraculo(s, rr, q)[0]
        return
    if caso == "divisor":
        assert (e.clase, to_text(e.siguiente), to_text(e.reloj)) == ("DFF", "Q'", "A")
        return
    tipo = caso[:-2]
    assert e.clase == caso and to_text(e.reloj) == "ABC"[len(B.PINES[tipo])]
    for q, *vs in itertools.product((0, 1), repeat=1 + len(B.PINES[tipo])):
        esperado = B.caracteristica(tipo, q, dict(zip(B.PINES[tipo], vs)))
        if esperado is not None:
            assert _vale(e.siguiente, **dict(zip("AB", vs)), Q=q) == esperado
    # y vuelve al editor con el mismo biestable y los mismos cables
    d2 = LI.esquema_a_diseno(LI.confirmar_esquema(r.texto))
    (fid,) = [k for k, v in d2.elements.items() if v["type"] == caso]
    assert sorted((s, p) for s, dst, p in d2.wires if dst == fid) == \
        sorted((s, p) for s, dst, p in d.wires if d.elements[dst]["type"] == caso)


def test_un_pin_por_extremo_de_cable():
    # dos extremos de la misma red muy juntos son un pin; de redes distintas, dos pines
    assert LE._por_pin([(12, 1), (10, 1)], 5) == [(10, 1)]
    assert LE._por_pin([(10, 1), (12, 2)], 5) == [(10, 1), (12, 2)]
    assert LE._por_pin([(10, 1), (30, 1)], 5) == [(10, 1), (30, 1)]      # J y K a la misma red


# -- 6. biestable dibujado como en los libros (OCR real) ---------------------------------------
# caja con «D»/«T»/«J K» y «Q» dentro, el triángulo del reloj pegado al lado izquierdo, Q' con
# su raya, y el nombre del estado escrito encima del cable de Q (sin terminal de salida).
# Dibujado aquí con PIL: mide el estilo, no los dibujos de nadie en concreto.
def _buscar_dejavu() -> str:
    cands = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    try:
        import matplotlib
        cands.append(str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / "DejaVuSans.ttf"))
    except Exception:
        pass
    cands.append("C:/Windows/Fonts/arial.ttf")
    return next((c for c in cands if Path(c).exists()), cands[0])


_FUENTE = _buscar_dejavu()


def _libro(tipo="D", qn=False, burbuja=False, nombre_q="Y", escala=2):
    import io

    from PIL import Image, ImageDraw, ImageFont
    e = escala
    F = ImageFont.truetype(_FUENTE, 14 * e)
    im = Image.new("L", (420 * e, 220 * e), 255)
    d = ImageDraw.Draw(im)
    w = 2 * e
    bx0, by0, bx1, by1 = 180 * e, 30 * e, 260 * e, 170 * e
    d.rectangle((bx0, by0, bx1, by1), outline=0, width=w)
    datos = {"D": ["D"], "T": ["T"], "JK": ["J", "K"]}[tipo]
    pins = []
    if len(datos) == 1:
        pins = [(datos[0], 60 * e), ("CLK", 130 * e)]
    else:
        pins = [(datos[0], 55 * e), ("CLK", 100 * e), (datos[1], 145 * e)]
    letras = "ABC"
    for j, (p, y) in enumerate(pins):
        fin = bx0
        if p == "CLK":
            d.line((bx0, y - 9 * e, bx0 + 12 * e, y), fill=0, width=w)
            d.line((bx0 + 12 * e, y, bx0, y + 9 * e), fill=0, width=w)
            if burbuja:
                r = 5 * e
                d.ellipse((bx0 - 2 * r, y - r, bx0, y + r), outline=0, width=w)
                fin = bx0 - 2 * r
        else:
            d.text((bx0 + 6 * e, y - 9 * e), p, font=F, fill=0)
        d.line((60 * e, y, fin, y), fill=0, width=w)
        d.text((44 * e, y - 9 * e), letras[j], font=F, fill=0)
    d.text((bx1 - 18 * e, 60 * e - 9 * e), "Q", font=F, fill=0)
    d.line((bx1, 60 * e, 360 * e, 60 * e), fill=0, width=w)
    d.text((bx1 + 8 * e, 60 * e - 26 * e), nombre_q, font=F, fill=0)
    if qn:
        d.text((bx1 - 18 * e, 130 * e - 9 * e), "Q", font=F, fill=0)
        d.line((bx1 - 18 * e, 130 * e - 11 * e, bx1 - 8 * e, 130 * e - 11 * e), fill=0, width=e)
        d.line((bx1, 130 * e, 360 * e, 130 * e), fill=0, width=w)
        d.text((368 * e, 130 * e - 9 * e), "Z", font=F, fill=0)
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


@pytest.mark.parametrize("qn", [False, True])
@pytest.mark.parametrize("burbuja", [False, True])
@pytest.mark.parametrize("tipo", ["D", "T", "JK"])
def test_biestable_de_libro_desde_imagen(tipo, burbuja, qn):
    from test_dl11_vision import _hace_falta
    _hace_falta()
    if not Path(_FUENTE).exists():
        pytest.skip("sin la fuente DejaVu Sans")
    from academic_core.application import digital_lectura_imagen as LI
    r = LI.leer_imagen(_libro(tipo, qn=qn, burbuja=burbuja), "esquema")
    lec = r.lectura
    assert lec.error is None, (lec.error, r.texto)
    e = _sig(lec, "Y")
    assert e.clase == tipo + "FF"
    reloj = "B"                     # el reloj es el segundo pin: J, reloj, K (A, B, C)
    assert to_text(e.reloj) == (reloj + "'" if burbuja else reloj)
    datos = ("A", "C") if tipo == "JK" else ("A",)
    for q, *vs in itertools.product((0, 1), repeat=1 + len(datos)):
        esperado = B.caracteristica(tipo, q, dict(zip(B.PINES[tipo], vs)))
        assert _vale(e.siguiente, **dict(zip(datos, vs)), Y=q) == esperado
    if qn:
        assert to_text(dict(lec.expresiones)["Z"]) == "Y'"
    assert lec.revisar
