"""DL-11: entradas asíncronas de los biestables, constantes 0/1, multiplexores sin el texto
«MUX», decodificadores, orden de pines leído de sus nombres y carreras/azares de los lazos.

Qué se prueba y con qué oráculo:

- **Lista** (``leer_lista``): constantes y biestables con PRE'/CLR' (activas a 0, como el
  editor y el 7474); al editor con ``set_flipflop(asincronas=True)`` y elementos constantes.
- **Texto de una caja**: tablas a mano de ``pin_asincrono``, ``biestable_por_texto``,
  ``pines_por_filas`` y ``decodificador_por_texto``.
- **Geometría sintética** (lo que daría la visión, construido a mano) e **imágenes** dibujadas
  con PIL al estilo de los libros (OCR real): el resultado se compara con la función que
  define el bloque (multiplexor: la entrada elegida por las selecciones; decodificador: un
  minitérmino por salida), escrita aparte en la prueba, no con el lector.
- **Carreras y azares** de un lazo (``LecturaEsquema.riesgos``): frente a hechos de los
  libros que no salen del motor: el latch SR de NOR con S y R bajando a la vez a 0 desde
  S = R = 1 no tiene final determinado; el latch D de multiplexor (Q = DG + G'Q) pierde el
  dato cuando G baja con D = Q = 1 si le falta el término de consenso DQ, y con él no tiene
  problemas cambiando una sola entrada.
- **Falla cerrado**: asíncronas sin nombre, latch con asíncronas, números de entrada que no
  cuadran, decodificador con salidas negadas o pines que no cuadran.

Lo que esto NO demuestra: nada sobre dibujos de otros (lo miden los recortes oficiales del
reservado 9, matriz DL-11 §3.17). Las carreras se analizan en el modelo binario de retardos
de puerta arbitrarios (``digital2.carreras``), con cambios de una entrada y, con 4 entradas
o menos, de dos a la vez; no hay retardos de cable, ni tiempos medidos, ni metaestabilidad.
"""
from __future__ import annotations

import io
import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import test_dl11_esquema as E
import test_dl11_esquema_secuencial as S

from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean.expr import evaluate, to_text
from academic_core.domain.digital.seq import biestables as B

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


def _vale(expr, **asig) -> int:
    return evaluate(expr, {v: asig[v] for v in asig})


def _imagen_o_salta():
    from test_dl11_vision import _hace_falta
    _hace_falta()
    if not Path(_FUENTE).exists():
        pytest.skip("sin la fuente DejaVu Sans")


def _leer_png(png: bytes):
    from academic_core.application import digital_lectura_imagen as LI
    return LI.leer_imagen(png, "esquema").lectura


# -- 1. lista: constantes y asíncronas ---------------------------------------------------------

def test_constantes_en_la_lista():
    lec = LE.leer_lista("G1 = AND(A, 1)\nG2 = OR(G1, 0)\nY = G2")
    assert lec.error is None and lec.entradas == ("A",)
    (_t, e), = lec.expresiones
    assert all(_vale(e, A=a) == a for a in (0, 1))


@pytest.mark.parametrize(("tipo", "datos"), [("DFF", "A"), ("TFF", "A"), ("JKFF", "A, B"), ("SRFF", "A, B")])
def test_biestable_con_asincronas_en_la_lista(tipo, datos):
    lec = LE.leer_lista(f"F1 = {tipo}({datos}, C, M, N)\nQ = F1")
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert to_text(e.pre) == "M" and to_text(e.clr) == "N" and to_text(e.reloj) == "C"
    assert any(a.clave == "dd.esquema.biestable_asincronas" for a in lec.avisos)
    # la ecuación síncrona no cambia por llevar asíncronas
    sin = LE.leer_lista(f"F1 = {tipo}({datos}, C)\nQ = F1")
    assert to_text(sin.estados[0].siguiente) == to_text(e.siguiente)


@pytest.mark.parametrize(("linea", "clave"), [
    ("L1 = DLATCH(D, G, M, N)", "dd.esquema.asincrona_latch"),
    ("F1 = DFF(D, C, M)", "dd.esquema.entradas_puerta"),       # solo PRE: falta CLR
    ("F1 = DFF(D, C, M, N, X)", "dd.esquema.entradas_puerta"),
])
def test_asincronas_mal_en_la_lista_fallan_cerrado(linea, clave):
    lec = LE.leer_lista(linea + "\nQ = " + linea.split()[0])
    assert lec.error is not None and lec.error.clave == clave


def test_al_editor_con_asincronas_y_constantes():
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital import drc
    d = LI.esquema_a_diseno(LE.leer_lista("G1 = AND(A, 1)\nF1 = DFF(G1, C, 1, N)\nQ = F1"))
    f1 = d.elements["F1"]
    assert f1["type"] == "DFF" and f1.get("asincronas") is True
    assert drc.pines_biestable(f1) == ("D", "CLK", "PRE'", "CLR'")
    k1 = [eid for eid, el in d.elements.items() if el["type"] == "CONST1"]
    assert len(k1) == 1
    assert (k1[0], "G1", 1) in d.wires and (k1[0], "F1", 2) in d.wires and ("N", "F1", 3) in d.wires


def test_asincronas_frente_al_dominio_dl8():
    """PRE' y CLR' que da el lector, metidas en ``seq.biestables.paso_asincrono`` (DL-8): a 0
    ponen Q a 1 o a 0 sin reloj (oráculo: el dominio secuencial, no el lector)."""
    lec = LE.leer_lista("F1 = DFF(D, C, M, N)\nQ = F1")
    (e,) = lec.estados
    motivos = {(0, 1): "preset", (1, 0): "clear", (0, 0): "prohibida"}
    for m, n, q in itertools.product((0, 1), repeat=3):
        pre_n, clr_n = _vale(e.pre, M=m), _vale(e.clr, N=n)
        q1, _qn, motivo = B.paso_asincrono("D", q, 0, 0, {"D": 1}, pre_n, clr_n)
        assert motivo == motivos.get((m, n), "conserva")
        if (m, n) == (0, 1):
            assert q1 == 1
        elif (m, n) == (1, 0):
            assert q1 == 0


# -- 2. texto de una caja ----------------------------------------------------------------------

@pytest.mark.parametrize(("palabra", "esperado"), [
    ("PRE", "PRE"), ("PRE'", "PRE'"), ("/PR", "PRE'"), ("~SET", "PRE'"), ("SD", "PRE"),
    ("CLR", "CLR"), ("CLR'", "CLR'"), ("RESET", "CLR"), ("RD", "CLR"), ("/RST", "CLR'"),
    ("D", None), ("CLK", None), ("PREX", None), ("", None),
])
def test_pin_asincrono(palabra, esperado):
    assert LE.pin_asincrono(palabra) == esperado


@pytest.mark.parametrize(("texto", "esperado"), [
    ("PRE D Q CLK Q CLR", ("DFF", ("D", "CLK", "PRE", "CLR"))),
    ("J K CLK Q /PR /CLR", ("JKFF", ("J", "CLK", "K", "PRE'", "CLR'"))),
    ("D CLK Q CLR'", ("DFF", ("D", "CLK", "CLR'"))),
    ("D Q > R", ("DFF", ("D", "CLK", "CLR"))),  # la R IEC junto a un D es el reset
    ("D G Q RST", ("DLATCH", ("D", "G", "CLR"))),
    ("D CLK Q PRE PRE", None), ("D CLK Q CLR RESET", None), ("PRE CLR", None),
])
def test_biestable_por_texto_con_asincronas(texto, esperado):
    assert LE.biestable_por_texto(texto) == esperado


@pytest.mark.parametrize(("texto", "esperado"), [
    ("PRE' | D Q | > | CLR'", ("D", "CLK", "PRE'", "CLR'")),
    ("> | D Q", ("CLK", "D")),                       # el reloj arriba: así se lee
    ("J Q | > | K Q", ("J", "CLK", "K")),
    ("CLR | D Q | >", ("D", "CLK", "CLR")),
    ("D Q | > | R", ("D", "CLK", "CLR")),       # idem, por filas (ETSETB 3.1, res. 16)
    ("D Q CLK", None),                               # sin filas no hay orden
    ("D > | Q", None),                               # dos pines de entrada en una fila
])
def test_pines_por_filas(texto, esperado):
    assert LE.pines_por_filas(texto) == esperado


@pytest.mark.parametrize(("texto", "esperado"), [
    ("DEC", (None, None, None, False)), ("2:4", (2, None, None, False)), ("3 x 8", (3, None, None, False)),
    ("3X8", (3, None, None, False)), ("3 X 8 | decoder | msb | Isb | EN", (3, None, None, True)),
    ("24", (2, None, None, False)), ("38", (3, None, None, False)),
    ("DEC | 0 | A1 | 1 | 2 | A0 | 3", (None, (1, 0), (0, 1, 2, 3), False)),
    ("DEC | 0 | AL | 1 | 2 | AO | 3", (None, (1, 0), (0, 1, 2, 3), False)),  # «1» y «0» mal leídos
    ("2:4 | Y3 | S0 | Y2 | Y1 | S1 | Y0", (2, (0, 1), (3, 2, 1, 0), False)),
    ("2:4 | 0 | 1 | 2", (2, None, None, False)),          # faltan salidas: el orden no se lee
    ("2:5", None), ("DFF", None), ("DEC Q", None), ("", None), ("A", None),
])
def test_decodificador_por_texto(texto, esperado):
    assert LE.decodificador_por_texto(texto) == esperado


# -- 3. geometría sintética: asíncronas ---------------------------------------------------------

def _caja_asincrona(texto, *, arriba=True, abajo=True, burbujas=False, pines_y=(70, 150)):
    """La caja de ``S._caja_biestable`` con cables verticales al borde de arriba (desde «M») y
    al de abajo (desde «N»)."""
    d = S._caja_biestable(texto, pines_y, salidas=("Q",))
    for hay, nombre, y_t, borde, signo in ((arriba, "M", 0, 40, -1), (abajo, "N", 200, 180, 1)):
        if not hay:
            continue
        d.terminal(nombre, 0, y_t)
        y = y_t + 12
        fin = borde
        if burbujas:
            d.anillos.append((340, borde + signo * E.R, E.R))
            fin = borde + signo * 2 * E.R
        d.segmentos.append(LE.SegmentoE(40, y, 340, y))
        d.segmentos.append(LE.SegmentoE(340, min(y, fin), 340, max(y, fin)))
    return d


@pytest.mark.parametrize(("texto", "burbujas", "pre", "clr"), [
    ("PRE D Q CLK Q CLR", True, "M", "N"),          # burbuja: activas a 0, sin NOT
    ("PRE' D Q CLK Q CLR'", False, "M", "N"),       # la prima dice lo mismo
    ("PRE D Q CLK Q CLR", False, "M'", "N'"),       # activas a 1: NOT al pin del editor
    ("CLR | D Q | CLK | PRE", True, "N", "M"),      # por filas: CLR es el de arriba
])
def test_caja_con_asincronas(texto, burbujas, pre, clr):
    lec = _caja_asincrona(texto, burbujas=burbujas).leer()
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert (to_text(e.pre), to_text(e.clr)) == (pre, clr)
    assert to_text(e.siguiente) == "A" and to_text(e.reloj) == "B"


def test_caja_con_una_sola_asincrona_ata_la_otra_a_1():
    lec = _caja_asincrona("D Q CLK Q CLR'", arriba=False).leer()
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert to_text(e.pre) == "1" and to_text(e.clr) == "N"
    assert any(a.clave == "dd.esquema.asincrona_sola" for a in lec.avisos)


def test_caja_con_asincronas_sin_cable_quedan_inactivas():
    # el simbolo de libro imprime PRE/CLR dentro de la caja aunque el dibujo no los
    # conecte (medido: las cajas FF de Toronto 2005 Q3): sin ningun cable, inactivas
    lec = _caja_asincrona("PRE D Q CLK Q CLR", arriba=False, abajo=False).leer()
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert e.pre is None and e.clr is None
    assert any(a.clave == "dd.esquema.asincrona_sin_cable" for a in lec.avisos)


@pytest.mark.parametrize(("texto", "kw", "clave"), [
    ("D Q CLK Q", {}, "dd.esquema.asincronas_dos"),                    # cables sin nombre
    ("PRE D Q CLK Q", {}, "dd.esquema.asincronas_dos"),                # dos cables, un nombre
    ("PRE D Q CLK Q CLR", {"abajo": False}, "dd.esquema.asincronas_dos"),
    ("D Q EN Q CLR", {"arriba": False}, "dd.esquema.asincrona_latch"),
])
def test_asincronas_que_no_cuadran_fallan_cerrado(texto, kw, clave):
    lec = _caja_asincrona(texto, **kw).leer()
    assert lec.error is not None and lec.error.clave == clave, lec.error


def test_caja_del_editor_con_cuatro_pines_son_pre_y_clr():
    d = E.Dibujo()
    d.marcos.append(LE.MarcoE(300, 40, 380, 220, "DFF", 90, ()))
    for j, (nombre, y) in enumerate(zip("ABMN", (60, 100, 140, 180))):
        d.terminal(nombre, 0, y - 12)
        d.segmentos.append(LE.SegmentoE(40, y, 300, y))
    d.terminal("Q", 600, 58, entrada=False)
    d.segmentos.append(LE.SegmentoE(380, 70, 600, 70))
    lec = d.leer()
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert (to_text(e.siguiente), to_text(e.reloj), to_text(e.pre), to_text(e.clr)) == ("A", "B", "M", "N")
    assert any(a.clave == "dd.esquema.orden_convencion" for a in lec.avisos)


# -- 4. geometría sintética: multiplexor sin «MUX» y orden leído -------------------------------

def _mux_codigos(bits, orden, *, binario=True, con_mux=False, sels=None, fuera=False):
    """El multiplexor de ``S._mux_n`` con el número de cada entrada escrito a su altura
    (dentro del trapecio o, con ``fuera``, justo a la izquierda) y, si acaso, «S0»/«S1»
    encima de cada selección."""
    d, rot, datos, ss = S._mux_n(bits)
    rot = rot if con_mux else []
    for j in range(2 ** bits):
        y = 40 + 40 * j
        txt = format(orden[j], f"0{bits}b") if binario and bits > 1 else str(orden[j])
        x0 = 280 if fuera else 303
        rot.append(LE.RotuloE(x0, y - 18, x0 + 6 * len(txt), y - 8 if fuera else y + 5, txt, 90, False))
    if sels:
        y1 = 20 + 40 * 2 ** bits
        for b, idx in enumerate(sels):
            x = 308 + 10 * b
            rot.append(LE.RotuloE(x - 4, y1 - 10, x + 4, y1 - 2, f"S{idx}", 90, False))
    return d, rot, datos, ss


def _comprobar_mux(e, datos, ss, orden, sels=None):
    """El dato elegido: el de la entrada cuyo número escrito es el de las selecciones (de
    más peso la de índice mayor si están nombradas; si no, la de la izquierda)."""
    peso = list(ss) if sels is None else [ss[sels.index(i)] for i in sorted(sels, reverse=True)]
    for vs in itertools.product((0, 1), repeat=len(datos) + len(ss)):
        a = dict(zip([*datos, *ss], vs))
        n = int("".join(str(a[s]) for s in peso), 2)
        assert evaluate(e, a) == a[datos[orden.index(n)]]


@pytest.mark.parametrize(("bits", "orden", "binario", "con_mux", "sels", "fuera"), [
    (1, [0, 1], False, False, None, False),
    (1, [1, 0], False, False, None, True),
    (2, [0, 1, 2, 3], True, False, None, False),
    (2, [3, 2, 1, 0], True, False, None, False),
    (2, [2, 0, 3, 1], False, True, None, False),
    (3, list(range(8)), True, False, None, False),
    (2, [0, 1, 2, 3], True, False, [0, 1], False),
    (2, [1, 3, 0, 2], True, False, [1, 0], False),
])
def test_mux_por_sus_numeros(bits, orden, binario, con_mux, sels, fuera):
    d, rot, datos, ss = _mux_codigos(bits, orden, binario=binario, con_mux=con_mux, sels=sels, fuera=fuera)
    lec = d.leer(rotulos=rot)
    assert lec.error is None, lec.error
    (_t, e), = lec.expresiones
    _comprobar_mux(e, datos, ss, orden, sels)
    leidos = [a for a in lec.avisos if a.clave == "dd.esquema.orden_leido"]
    assert leidos and "datos" in leidos[0]
    assert ("selecciones" in leidos[0]) == bool(sels)


def test_mux_con_numeros_que_no_cuadran_falla_cerrado():
    d, rot, _datos, _ss = _mux_codigos(2, [0, 1, 2, 3], con_mux=True)
    rot[-1] = LE.RotuloE(303, rot[-1].y0, 315, rot[-1].y1, "00", 90, False)   # «00» dos veces
    lec = d.leer(rotulos=rot)
    assert lec.error is not None and lec.error.clave == "dd.esquema.mux_codigos"


@pytest.mark.parametrize("bits", [1, 2])
def test_trozo_del_borde_inclinado_no_es_una_entrada_de_datos(bits):
    """Regresión (reservado 9, LSU P3c): un trozo horizontal corto que asoma del borde
    inclinado del trapecio hacia dentro, pegado al lado izquierdo, no es un cable de datos
    (contaba como una entrada más y el MUX dejaba de reconocerse)."""
    d, rot, datos, ss = _mux_codigos(bits, list(range(2 ** bits)))
    d.segmentos.append(LE.SegmentoE(300, 23, 304, 23))
    lec = d.leer(rotulos=rot)
    assert lec.error is None, lec.error
    (_t, e), = lec.expresiones
    _comprobar_mux(e, datos, ss, list(range(2 ** bits)))


def _mux_logisim(texto, y, conf=90):
    """El 2:1 de Logisim (A arriba, B abajo, selección S) con un solo número junto a una
    entrada, como lo escribe Logisim junto a la 0."""
    import test_dl11_lectura_formas_r6 as R6
    d, rot = R6._mux()
    return d, [rot[0], LE.RotuloE(304, y - 6, 310, y + 6, texto, conf, False)]


@pytest.mark.parametrize(("texto", "y", "conf", "arriba_es_0"), [
    ("0", 70, 90, True),        # el «0» de Logisim junto a la de arriba: leído, no supuesto
    ("0", 130, 90, False),      # el «0» abajo: la de abajo es la 0
    ("1", 70, 90, False),       # el «1» arriba: también se lee
    ("i", 70, 54, True),        # regresión (reservado 6, KTH 2025-04-25 P17): un «0» gris leído
                                # «i» al 54 % no cuenta y queda la convención
])
def test_mux_con_un_solo_numero(texto, y, conf, arriba_es_0):
    d, rot = _mux_logisim(texto, y, conf)
    lec = d.leer(rotulos=rot, umbral=80)
    assert lec.error is None, lec.error
    (_t, e), = lec.expresiones
    a0, a1 = ("A", "B") if arriba_es_0 else ("B", "A")
    for va, vb, vs in itertools.product((0, 1), repeat=3):
        v = {"A": va, "B": vb, "S": vs}
        assert evaluate(e, v) == v[a1 if vs else a0]
    claves = {a.clave for a in lec.avisos}
    assert ("dd.esquema.orden_leido" in claves) == (conf >= 80)


def test_mux_con_un_numero_que_no_cuadra_con_ningun_orden_falla_cerrado():
    # 4:1 con solo un «2» junto a la entrada de arriba: ni 0 (de arriba abajo) ni 3 (al revés)
    d, rot, _datos, _ss = _mux_codigos(2, [2, 0, 3, 1], binario=False, con_mux=True)
    lec = d.leer(rotulos=[rot[0], rot[1]])
    assert lec.error is not None and lec.error.clave == "dd.esquema.mux_codigos", lec.error


def test_mux_sin_numeros_avisa_de_la_convencion():
    d, rot, _datos, _ss = S._mux_n(2)
    lec = d.leer(rotulos=rot)
    assert lec.error is None
    assert any(a.clave == "dd.esquema.orden_convencion" for a in lec.avisos)
    assert not any(a.clave == "dd.esquema.orden_leido" for a in lec.avisos)


def test_constante_en_un_rotulo_de_entrada():
    d, rot, _datos, _ss = S._mux_n(2)
    # la entrada de arriba (A, la 0) pasa a ser la constante «1»
    d.marcos = [m for m in d.marcos if m.texto != "A"]
    rot.append(LE.RotuloE(10, 32, 22, 48, "1", 90, False))
    lec = d.leer(rotulos=rot)
    assert lec.error is None, lec.error
    assert "1" not in lec.entradas and "A" not in lec.entradas
    (_t, e), = lec.expresiones
    for vs in itertools.product((0, 1), repeat=5):
        a = dict(zip(["B", "C", "D", "S1", "S0"], vs))
        assert evaluate(e, a) == [1, a["B"], a["C"], a["D"]][2 * a["S1"] + a["S0"]]
    assert any(a.clave == "dd.esquema.constante" for a in lec.avisos)


# -- 5. carreras y azares de un lazo -----------------------------------------------------------

def test_latch_nor_con_s_y_r_bajando_a_la_vez_no_tiene_final_determinado():
    lec = LE.leer_lista("G1 = NOR(R, G2)\nG2 = NOR(S, G1)\nQ = G1")
    assert lec.error is None
    criticos = [r for r in lec.riesgos if r[0] in ("carrera", "oscilación")]
    assert criticos, lec.riesgos
    # todas con S y R cambiando a la vez desde S = R = 1 (la prohibida que se suelta)
    for tipo, desde, cambian, red in criticos:
        assert cambian == "R, S" and "R = 1, S = 1" in desde and red == "Q"
    # cambiando una sola entrada no hay ningún problema
    assert all(r[2].count(",") == 1 for r in lec.riesgos)


_LATCH_MUX = "G1 = NOT(G)\nG2 = AND(D, G)\nG3 = AND(G4, G1)\nG4 = OR(G2, G3)\nQ = G4"
_LATCH_MUX_CONSENSO = "G1 = NOT(G)\nG2 = AND(D, G)\nG3 = AND(G4, G1)\nG5 = AND(D, G4)\nG4 = OR(G2, G3, G5)\nQ = G4"


def test_latch_d_de_multiplexor_sin_consenso_pierde_el_dato():
    lec = LE.leer_lista(_LATCH_MUX)
    assert lec.error is None
    # G baja con D = Q = 1: Q puede caer y quedarse a 0 (o no acabar) según los retardos
    malos = [r for r in lec.riesgos if r[2] == "G" and r[1] == "G = 1, D = 1, Q = 1"]
    assert malos and malos[0][0] in ("carrera", "oscilación"), lec.riesgos


def test_latch_d_de_multiplexor_con_consenso_no_falla_con_una_entrada():
    lec = LE.leer_lista(_LATCH_MUX_CONSENSO)
    assert lec.error is None
    assert lec.riesgos and all("," in r[2] for r in lec.riesgos)    # solo con D y G a la vez
    assert not any(r[2] in ("G", "D") for r in lec.riesgos)


def test_lazo_sin_problemas_lo_dice():
    lec = LE.leer_lista("G1 = OR(A, G1)\nY = G1")          # se queda a 1: un «cerrojo» de 1
    assert lec.error is None and not lec.riesgos
    assert any(a.clave == "dd.esquema.riesgos_sin_problema" for a in lec.avisos)


def test_lazo_con_biestables_o_grande_no_se_analiza_y_se_dice():
    lec = LE.leer_lista("F1 = DFF(D, C)\nG1 = NOR(R, G2)\nG2 = NOR(S, G1)\nQ = G1\nP = F1")
    assert lec.error is None and not lec.riesgos
    assert any(a.clave == "dd.esquema.riesgos_sin_analizar" for a in lec.avisos)
    grande = "\n".join([f"G{k} = AND(X{k}, X{k + 1})" for k in range(1, 8)]
                       + ["H1 = NOR(G1, H2)", "H2 = NOR(G7, H1)", "Q = H1"])
    lec = LE.leer_lista(grande)
    assert lec.error is None and not lec.riesgos
    assert any(a.clave == "dd.esquema.riesgos_sin_analizar" for a in lec.avisos)


def test_combinacional_no_lleva_analisis_de_lazos():
    lec = LE.leer_lista("G1 = AND(A, B)\nY = G1")
    assert not lec.riesgos and not any("riesgo" in a.clave for a in lec.avisos)


# -- 6. imágenes al estilo de los libros (OCR real) ---------------------------------------------

def _libro_asincrono(tipo="D", burbujas=True, primas=False, solo=None, invertido=False, escala=2):
    """Biestable de libro con PRE (arriba) y CLR (abajo) dentro de la caja, sus cables desde
    «M» y «N»; ``invertido`` pone el reloj **encima** del dato (orden poco habitual)."""
    from PIL import Image, ImageDraw, ImageFont
    e = escala
    F = ImageFont.truetype(_FUENTE, 14 * e)
    im = Image.new("L", (420 * e, 300 * e), 255)
    d = ImageDraw.Draw(im)
    w = 2 * e
    bx0, by0, bx1, by1 = 180 * e, 80 * e, 260 * e, 220 * e
    d.rectangle((bx0, by0, bx1, by1), outline=0, width=w)
    datos = {"D": ["D"], "T": ["T"], "JK": ["J", "K"]}[tipo]
    if len(datos) == 1:
        pins = [("CLK", 110 * e), (datos[0], 180 * e)] if invertido else [(datos[0], 110 * e), ("CLK", 180 * e)]
    else:
        pins = [(datos[0], 105 * e), ("CLK", 150 * e), (datos[1], 195 * e)]
    for j, (p, y) in enumerate(pins):
        if p == "CLK":
            d.line((bx0, y - 9 * e, bx0 + 12 * e, y), fill=0, width=w)
            d.line((bx0 + 12 * e, y, bx0, y + 9 * e), fill=0, width=w)
        else:
            d.text((bx0 + 6 * e, y - 9 * e), p, font=F, fill=0)
        d.line((60 * e, y, bx0, y), fill=0, width=w)
        d.text((44 * e, y - 9 * e), "ABC"[j], font=F, fill=0)
    d.text((bx1 - 18 * e, 110 * e - 9 * e), "Q", font=F, fill=0)
    d.line((bx1, 110 * e, 360 * e, 110 * e), fill=0, width=w)
    d.text((368 * e, 110 * e - 9 * e), "Y", font=F, fill=0)
    cx, r = 220 * e, 5 * e
    for lado, (txt, yl, nombre) in enumerate((("PRE", 40 * e, "M"), ("CLR", 260 * e, "N"))):
        if solo is not None and txt != solo:
            continue
        borde = by0 if lado == 0 else by1
        d.text((cx - 16 * e, (by0 + 4 * e) if lado == 0 else (by1 - 20 * e)), txt + ("'" if primas else ""),
               font=F, fill=0)
        fin = borde
        if burbujas:
            caja = (cx - r, borde - 2 * r, cx + r, borde) if lado == 0 else (cx - r, borde, cx + r, borde + 2 * r)
            d.ellipse(caja, outline=0, width=w)
            fin = borde - 2 * r if lado == 0 else borde + 2 * r
        d.line((60 * e, yl, cx, yl), fill=0, width=w)
        d.line((cx, min(yl, fin), cx, max(yl, fin)), fill=0, width=w)
        d.text((44 * e, yl - 9 * e), nombre, font=F, fill=0)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


@pytest.mark.parametrize(("tipo", "burbujas", "primas", "pre", "clr"), [
    ("D", True, False, "M", "N"), ("D", False, True, "M", "N"), ("D", False, False, "M'", "N'"),
    ("JK", True, False, "M", "N"), ("T", True, True, "M", "N"),
])
def test_biestable_de_libro_con_pre_y_clr_desde_imagen(tipo, burbujas, primas, pre, clr):
    _imagen_o_salta()
    lec = _leer_png(_libro_asincrono(tipo, burbujas, primas))
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert e.clase == tipo + "FF" and to_text(e.reloj) == "B"
    assert (to_text(e.pre), to_text(e.clr)) == (pre, clr)
    datos = ("A", "C") if tipo == "JK" else ("A",)
    for q, *vs in itertools.product((0, 1), repeat=1 + len(datos)):
        esperado = B.caracteristica(tipo, q, dict(zip(B.PINES[tipo], vs)))
        assert _vale(e.siguiente, **dict(zip(datos, vs)), Y=q) == esperado
    assert any(a.clave == "dd.esquema.orden_leido" for a in lec.avisos)


def test_biestable_de_libro_solo_con_clr_desde_imagen():
    _imagen_o_salta()
    lec = _leer_png(_libro_asincrono("D", solo="CLR"))
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert (to_text(e.pre), to_text(e.clr)) == ("1", "N")


def test_reloj_encima_del_dato_se_lee_del_dibujo():
    """El orden de los pines sale de las filas del texto, no de la convención de los libros:
    con el reloj arriba, el reloj es A y el dato B."""
    _imagen_o_salta()
    lec = _leer_png(_libro_asincrono("D", invertido=True))
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert (to_text(e.siguiente), to_text(e.reloj)) == ("B", "A")


@pytest.mark.parametrize("tipo", ["DFF", "JKFF"])
@pytest.mark.parametrize("estilo", ["iec", "ansi"])
def test_biestable_del_editor_con_asincronas_desde_imagen(qapp, tipo, estilo):
    """El editor dibuja PRE' y CLR' a la izquierda, debajo del reloj, sin nombres: se leen
    por la convención del editor (y se avisa). Con ``qapp``: sin ella el renderizador crea una
    QGuiApplication y una prueba de widgets posterior en el mismo proceso se cae (medido en
    la batería completa)."""
    _imagen_o_salta()
    pytest.importorskip("PySide6")
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_intercambio import _colocar
    from academic_core.ui.digital_imagen import esquema_png
    d = DigitalDesign("x")
    nombres = [*("AE"[:len(LE.BIESTABLES[tipo])]), "C", "M", "N"]
    for n in nombres:
        d.rename(d.add_input(), n)
    d.rename(d.add_gate(tipo), "F1")
    d.set_flipflop("F1", asincronas=True)
    for i, n in enumerate(nombres):
        d.connect(n, "F1", i)
    d.rename(d.add_output(), "Q")
    d.connect("F1", "Q", 0)
    _colocar(d)
    lec = _leer_png(esquema_png(d, 2.0, estilo))
    assert lec.error is None, lec.error
    (e,) = lec.estados
    assert (to_text(e.reloj), to_text(e.pre), to_text(e.clr)) == ("C", "M", "N")
    assert any(a.clave == "dd.esquema.orden_convencion" for a in lec.avisos)


def _mux_imagen(bits=1, codigos=None, constantes=(), escala=2):
    """Trapecio sin «MUX» con el número de cada entrada dentro; entradas A, B… (o una
    constante), selecciones S, T… por abajo de izquierda a derecha."""
    from PIL import Image, ImageDraw, ImageFont
    e = escala
    F = ImageFont.truetype(_FUENTE, 13 * e)
    n = 2 ** bits
    alto = 40 * n + 40
    im = Image.new("L", (460 * e, (alto + 70 + 30 * bits) * e), 255)
    d = ImageDraw.Draw(im)
    w = 2 * e
    x0, x1, y0, y1, m = 200 * e, 270 * e, 30 * e, (30 + alto) * e, 20 * e
    d.line((x0, y0, x0, y1), fill=0, width=w)
    d.line((x1, y0 + m, x1, y1 - m), fill=0, width=w)
    d.line((x0, y0, x1, y0 + m), fill=0, width=w)
    d.line((x0, y1, x1, y1 - m), fill=0, width=w)
    if codigos is None:
        codigos = [format(v, f"0{bits}b") if bits > 1 else str(v) for v in range(n)]
    for j in range(n):
        y = y0 + (40 + 40 * j) * e
        d.line((60 * e, y, x0, y), fill=0, width=w)
        txt = constantes[j] if j < len(constantes) and constantes[j] else "ABCDEFHJ"[j]
        d.text((44 * e, y - 9 * e), txt, font=F, fill=0)
        d.text((x0 + 5 * e, y - 8 * e), codigos[j], font=F, fill=0)
    for b in range(bits):
        x = x0 + (25 + 22 * b) * e
        ybot = y1 - m * (x - x0) // (x1 - x0)
        yl = y1 + (30 + 28 * b) * e
        d.line((x, ybot, x, yl), fill=0, width=w)
        d.line((60 * e, yl, x, yl), fill=0, width=w)
        d.text((44 * e, yl - 9 * e), "STUV"[b], font=F, fill=0)
    yc = (y0 + y1) // 2
    d.line((x1, yc, 400 * e, yc), fill=0, width=w)
    d.text((408 * e, yc - 9 * e), "Y", font=F, fill=0)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


@pytest.mark.parametrize(("bits", "codigos"), [
    (1, None), (2, None), (2, ["11", "10", "01", "00"]), (2, ["2", "3", "0", "1"]),
])
def test_mux_sin_texto_mux_desde_imagen(bits, codigos):
    _imagen_o_salta()
    lec = _leer_png(_mux_imagen(bits, codigos))
    assert lec.error is None, lec.error
    (_t, e), = lec.expresiones
    n = 2 ** bits
    cods = codigos or [format(v, f"0{bits}b") if bits > 1 else str(v) for v in range(n)]
    orden = [int(c, 2) if len(c) == bits and bits > 1 else int(c) for c in cods]
    _comprobar_mux(e, list("ABCD"[:n]), list("ST"[:bits]), orden)


def test_mux_con_constante_desde_imagen():
    _imagen_o_salta()
    lec = _leer_png(_mux_imagen(2, constantes=("1", "", "1", "")))
    assert lec.error is None, lec.error
    (_t, e), = lec.expresiones
    for b, d_, s, t in itertools.product((0, 1), repeat=4):
        esperado = [1, b, 1, d_][2 * s + t]
        assert evaluate(e, {"B": b, "D": d_, "S": s, "T": t}) == esperado
    assert "1" not in lec.entradas


def test_letra_o_en_una_entrada_avisa_de_que_puede_ser_un_cero():
    _imagen_o_salta()
    lec = _leer_png(_mux_imagen(1, constantes=("", "0")))
    assert lec.error is None, lec.error
    if "O" in lec.entradas:                        # el OCR leyó la letra: se avisa
        assert any(a.clave == "dd.esquema.letra_o" for a in lec.avisos)


def _decodificador(n=2, titulo="DEC", entradas=None, salidas=None, escala=2):
    """Caja con título, entradas desde A, B… a la izquierda y salidas a K, L… a la derecha;
    con los nombres de los pines dentro si se dan."""
    from PIL import Image, ImageDraw, ImageFont
    e = escala
    F = ImageFont.truetype(_FUENTE, 14 * e)
    m = 2 ** n
    alto = 40 * max(m, 3) + 40
    im = Image.new("L", (460 * e, (alto + 60) * e), 255)
    d = ImageDraw.Draw(im)
    w = 2 * e
    bx0, by0, bx1, by1 = 180 * e, 30 * e, 280 * e, (30 + alto) * e
    d.rectangle((bx0, by0, bx1, by1), outline=0, width=w)
    if titulo:
        d.text(((bx0 + bx1) // 2 - 16 * e, by0 + 6 * e), titulo, font=F, fill=0)
    for j in range(n):
        y = by0 + (by1 - by0) // (n + 1) * (j + 1)
        d.line((60 * e, y, bx0, y), fill=0, width=w)
        d.text((44 * e, y - 9 * e), "ABC"[j], font=F, fill=0)
        if entradas:
            d.text((bx0 + 6 * e, y - 9 * e), entradas[j], font=F, fill=0)
    for j in range(m):
        y = by0 + (by1 - by0) // (m + 1) * (j + 1)
        d.line((bx1, y, 400 * e, y), fill=0, width=w)
        d.text((408 * e, y - 9 * e), "KLMNTUVW"[j], font=F, fill=0)
        if salidas:
            d.text((bx1 - 16 * e, y - 9 * e), salidas[j], font=F, fill=0)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


@pytest.mark.parametrize(("kw", "pesos", "nums", "leido"), [
    ({"entradas": ["A1", "A0"], "salidas": ["0", "1", "2", "3"]}, (1, 0), (0, 1, 2, 3), True),
    ({"entradas": ["A0", "A1"], "salidas": ["3", "2", "1", "0"]}, (0, 1), (3, 2, 1, 0), True),
    ({"titulo": "2:4"}, (1, 0), (0, 1, 2, 3), False),
    ({"n": 1}, (0,), (0, 1), False),
    ({"n": 3, "titulo": "3:8"}, (2, 1, 0), tuple(range(8)), False),
])
def test_decodificador_desde_imagen(kw, pesos, nums, leido):
    """Cada salida es el minitérmino de su número escrito (o de su posición, por convención),
    con el peso de cada entrada el de su nombre (o, por convención, la de arriba la de más)."""
    _imagen_o_salta()
    lec = _leer_png(_decodificador(**kw))
    assert lec.error is None, lec.error
    n = len(pesos)
    ex = dict(lec.expresiones)
    entradas = list("ABC"[:n])
    for j, nombre in enumerate("KLMNTUVW"[:2 ** n]):
        for vs in itertools.product((0, 1), repeat=n):
            valor = sum(v << pesos[i] for i, v in enumerate(vs))
            assert evaluate(ex[nombre], dict(zip(entradas, vs))) == int(valor == nums[j]), (nombre, vs)
    claves = {a.clave for a in lec.avisos}
    assert "dd.esquema.decodificador_leido" in claves
    assert ("dd.esquema.orden_convencion" in claves) != leido or kw.get("entradas") is None


def _decodificador_sintetico(texto, n_in, n_out, burbujas=False):
    d = E.Dibujo()
    alto = 40 * max(n_out, 3) + 40
    d.marcos.append(LE.MarcoE(300, 20, 400, 20 + alto, texto, 90, ()))
    for j in range(n_in):
        y = 20 + alto // (n_in + 1) * (j + 1)
        d.terminal("ABCE"[j], 0, y - 12)
        d.segmentos.append(LE.SegmentoE(40, y, 300, y))
    for j in range(n_out):
        y = 20 + alto // (n_out + 1) * (j + 1)
        d.terminal(("K", "L", "M", "N", "T", "U", "V", "W", "Z0", "Z1", "Z2", "Z3", "Z4", "Z5", "Z6", "Z7")[j],
                   600, y - 12, entrada=False)
        x = 400
        if burbujas:
            d.anillos.append((400 + E.R, y, E.R))
            x += 2 * E.R
        d.segmentos.append(LE.SegmentoE(x, y, 600, y))
    return d


@pytest.mark.parametrize(("texto", "n_in", "n_out", "kw", "clave"), [
    ("2:4", 2, 3, {}, "dd.esquema.decodificador_pines"),
    ("2:4", 3, 8, {}, "dd.esquema.decodificador_pines"),       # el título dice 2 entradas
    ("DEC", 4, 16, {}, "dd.esquema.decodificador_pines"),       # más de 3 entradas
    ("DEC", 2, 4, {"burbujas": True}, "dd.esquema.decodificador_negado"),
])
def test_decodificador_que_no_cuadra_falla_cerrado(texto, n_in, n_out, kw, clave):
    lec = _decodificador_sintetico(texto, n_in, n_out, **kw).leer()
    assert lec.error is not None and lec.error.clave == clave, lec.error


def test_decodificador_sintetico_con_nombres_de_pines():
    lec = _decodificador_sintetico("DEC | Y3 | S0 | Y2 | Y1 | S1 | Y0", 2, 4).leer()
    assert lec.error is None, lec.error
    ex = dict(lec.expresiones)
    for j, (nombre, num) in enumerate(zip("KLMN", (3, 2, 1, 0))):
        for a, b in itertools.product((0, 1), repeat=2):
            assert evaluate(ex[nombre], {"A": a, "B": b}) == int(a + 2 * b == num)


def test_demux_1a2_trapecio_abierto_a_la_derecha():
    """Desmultiplexor 1:2 en trapecio (sin texto DEMUX, con códigos 0/1 dentro a la derecha)."""
    segs = [
        LE.SegmentoE(100, 120, 100, 160),   # lado izquierdo (corto)
        LE.SegmentoE(140, 100, 140, 180),   # lado derecho (largo)
        LE.SegmentoE(40, 140, 100, 140),    # entrada D
        LE.SegmentoE(140, 120, 200, 120),   # salida 0
        LE.SegmentoE(140, 160, 200, 160),   # salida 1
        LE.SegmentoE(120, 170, 120, 220),   # selección S por abajo
        LE.SegmentoE(40, 220, 120, 220),
    ]
    rots = [
        LE.RotuloE(10, 130, 35, 150, "A", 95, False),
        LE.RotuloE(10, 210, 35, 230, "B", 95, False),
        LE.RotuloE(205, 110, 235, 130, "Y0", 95, False),
        LE.RotuloE(205, 150, 235, 170, "Y1", 95, False),
        LE.RotuloE(125, 112, 136, 128, "0", 95, False),
        LE.RotuloE(125, 152, 136, 168, "1", 95, False),
    ]
    lec = LE.leer_esquema([], segs, [], [], 2, rotulos=rots)
    assert lec.error is None, lec.error
    ex = dict(lec.expresiones)
    for a, b in itertools.product((0, 1), repeat=2):
        assert evaluate(ex["Y0"], {"A": a, "B": b}) == int(a and not b)
        assert evaluate(ex["Y1"], {"A": a, "B": b}) == int(a and b)
    assert any(av.clave == "dd.esquema.demux_leido" for av in lec.avisos)


def test_demux_1a2_con_codigos_invertidos():
    """Si el trapecio lleva «1» arriba y «0» abajo, las salidas respetan los códigos leídos."""
    segs = [
        LE.SegmentoE(100, 120, 100, 160),
        LE.SegmentoE(140, 100, 140, 180),
        LE.SegmentoE(40, 140, 100, 140),
        LE.SegmentoE(140, 120, 200, 120),
        LE.SegmentoE(140, 160, 200, 160),
        LE.SegmentoE(120, 170, 120, 220),
        LE.SegmentoE(40, 220, 120, 220),
    ]
    rots = [
        LE.RotuloE(10, 130, 35, 150, "A", 95, False),
        LE.RotuloE(10, 210, 35, 230, "B", 95, False),
        LE.RotuloE(205, 110, 235, 130, "Y0", 95, False),
        LE.RotuloE(205, 150, 235, 170, "Y1", 95, False),
        LE.RotuloE(125, 112, 136, 128, "1", 95, False),
        LE.RotuloE(125, 152, 136, 168, "0", 95, False),
    ]
    lec = LE.leer_esquema([], segs, [], [], 2, rotulos=rots)
    assert lec.error is None, lec.error
    ex = dict(lec.expresiones)
    for a, b in itertools.product((0, 1), repeat=2):
        assert evaluate(ex["Y0"], {"A": a, "B": b}) == int(a and b)
        assert evaluate(ex["Y1"], {"A": a, "B": b}) == int(a and not b)
