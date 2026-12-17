"""DL-11 corte 5: esquema de puertas leído (dominio ``lectura_esquema``) y su confirmación.

Dos clases de pruebas, las dos con un oráculo **ajeno al lector**:

1. **Geometría sintética.** La prueba elige al azar una red de puertas (tipos, quién alimenta
   a quién), la *dibuja* como la daría la visión (rectángulos con la forma de su símbolo,
   segmentos horizontales y verticales con un codo por cable, burbujas en las negadas) y
   comprueba que la expresión leída de cada salida da, **combinación a combinación**, lo que
   da la red elegida evaluada aquí directamente. Los cables se cruzan a menudo sin punto: si
   el lector los uniera, la función cambiaría.
2. **Caminos de fallo**, uno por uno: cada uno falla **cerrado** (sin expresión, con el
   motivo) o deja la lectura marcada; ninguno da una expresión sin avisar.

Y ``leer_lista`` (lo que se confirma) y ``esquema_a_diseno`` (al editor): el circuito que
se abre en el editor, simulado por el motor del editor, da la misma tabla que la expresión.
"""
from __future__ import annotations

import itertools
import random

import pytest

from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean.expr import evaluate

G = 3                                       # grosor del trazo en la geometría sintética
R = 5                                       # radio de una burbuja
SIMBOLO = {
    "&": (LE.SimboloE(14, 10, 14, 1),),
    "≥1": (LE.SimboloE(10, 8, 8, 0), LE.SimboloE(10, 9, 2, 0), LE.SimboloE(22, 3, 12, 0)),
    "=1": (LE.SimboloE(10, 9, 2, 0), LE.SimboloE(10, 9, 2, 0), LE.SimboloE(22, 3, 12, 0)),
    "1": (LE.SimboloE(18, 3, 12, 0),),
}
DE_TIPO = {v: k for k, v in LE.TIPOS.items()}          # "NAND" → ("&", True)
FUNC = {"AND": all, "OR": any, "XOR": lambda v: sum(v) % 2 == 1,
        "NAND": lambda v: not all(v), "NOR": lambda v: not any(v),
        "XNOR": lambda v: sum(v) % 2 == 0, "NOT": lambda v: not v[0], "BUF": lambda v: v[0]}


def _marco(x0, y0, x1, y1, texto, simbolo=None, conf=90):
    sim = tuple(LE.SimboloE(x0 + s.x0, s.ancho, s.alto, s.agujeros)
                for s in SIMBOLO[simbolo]) if simbolo else ()
    return LE.MarcoE(x0, y0, x1, y1, texto, conf, sim)


class Dibujo:
    """Lo que daría la visión de un esquema, construido a mano."""

    def __init__(self):
        self.marcos: list[LE.MarcoE] = []
        self.segmentos: list[LE.SegmentoE] = []
        self.puntos: list[tuple[int, int, int]] = []
        self.anillos: list[tuple[int, int, int]] = []
        self.salida_xy: dict[str, tuple[int, int]] = {}     # nombre → punto de salida
        self.pin_xy: dict[tuple[str, int], tuple[int, int]] = {}

    def terminal(self, nombre, x, y, *, entrada=True, conf=90):
        self.marcos.append(_marco(x, y, x + 40, y + 24, nombre, conf=conf))
        if entrada:
            self.salida_xy[nombre] = (x + 40, y + 12)
        else:
            self.pin_xy[(nombre, 0)] = (x, y + 12)

    def puerta(self, nombre, tipo, x, y, n, *, ocr=None):
        sim, neg = DE_TIPO[tipo]
        alto = max(40, 20 * n + 10)
        self.marcos.append(_marco(x, y, x + 40, y + alto, sim if ocr is None else ocr, sim))
        sale = x + 40
        if neg:
            self.anillos.append((x + 40 + R, y + alto // 2, R))
            sale += 2 * R
        self.salida_xy[nombre] = (sale, y + alto // 2)
        for j in range(n):
            self.pin_xy[(nombre, j)] = (x, y + 15 + 20 * j)

    def cable(self, desde, hasta, xm):
        """De la salida ``desde`` al pin ``hasta`` con un codo vertical en ``xm``."""
        (x0, y0), (x1, y1) = self.salida_xy[desde], self.pin_xy[hasta]
        self.segmentos.append(LE.SegmentoE(x0, y0, xm, y0))
        if y0 != y1:
            self.segmentos.append(LE.SegmentoE(xm, min(y0, y1), xm, max(y0, y1)))
        self.segmentos.append(LE.SegmentoE(xm, y1, x1, y1))

    def leer(self, **kw):
        rnd = random.Random(len(self.segmentos))      # el orden de entrada no importa
        segs = list(self.segmentos)
        rnd.shuffle(segs)
        return LE.leer_esquema(self.marcos, segs, self.puntos, self.anillos, G, **kw)


def _red_al_azar(rnd: random.Random):
    """(entradas, puertas [(nombre, tipo, fuentes)], salidas [(nombre, origen)])."""
    entradas = rnd.sample("ABCDEFHJKLMNPQRSTUVW", rnd.randint(2, 4))
    fuentes = list(entradas)
    puertas = []
    for k in range(1, rnd.randint(2, 7)):
        tipo = rnd.choice(list(FUNC))
        n = 1 if tipo in LE.UNA_ENTRADA else rnd.randint(2, min(3, len(fuentes)))
        puertas.append((f"G{k}", tipo, tuple(rnd.sample(fuentes, n))))
        fuentes.append(f"G{k}")
    # salidas: la última puerta y, a veces, otra
    origenes = [puertas[-1][0]] + ([rnd.choice(puertas[:-1])[0]]
                                   if len(puertas) > 1 and rnd.random() < 0.5 else [])
    salidas = [(f"Y{i}", o) for i, o in enumerate(origenes)]
    return entradas, puertas, salidas


def _dibuja(entradas, puertas, salidas) -> Dibujo:
    d = Dibujo()
    for i, e in enumerate(entradas):
        d.terminal(e, 0, 40 * i)
    base = 40 * len(entradas) + 60
    for k, (nombre, tipo, fs) in enumerate(puertas):        # una puerta por columna y franja
        d.puerta(nombre, tipo, 300 + 300 * k, base + 100 * k, len(fs))
    xfin = 300 + 300 * len(puertas) + 200
    for i, (s, _o) in enumerate(salidas):
        d.terminal(s, xfin, base + 100 * len(puertas) + 40 * i, entrada=False)
    xm = 60
    for nombre, _t, fs in puertas:
        for j, f in enumerate(fs):
            xm += 8                                      # un codo propio por cable
            col = d.pin_xy[(nombre, j)][0]
            d.cable(f, (nombre, j), min(xm, col - 12) if d.salida_xy[f][0] < xm else
                    d.salida_xy[f][0] + 12 + 2 * j)
    for i, (s, o) in enumerate(salidas):
        d.cable(o, (s, 0), xfin - 30 - 6 * i)
    return d


def _evalua(puertas, asig: dict[str, int], nombre: str) -> int:
    por = {n: (t, fs) for n, t, fs in puertas}
    if nombre not in por:
        return asig[nombre]
    t, fs = por[nombre]
    return int(FUNC[t]([_evalua(puertas, asig, f) for f in fs]))


def _misma_funcion(lec, entradas, puertas, salidas) -> None:
    assert lec.error is None, lec.error
    assert set(lec.entradas) <= set(entradas)
    exprs = dict(lec.expresiones)
    assert set(exprs) == {s for s, _o in salidas}
    for bits in itertools.product((0, 1), repeat=len(entradas)):
        asig = dict(zip(entradas, bits))
        for s, o in salidas:
            assert evaluate(exprs[s], {v: asig[v] for v in lec.entradas}) == _evalua(puertas, asig, o), \
                (s, asig, lec.texto())


# -- 1. redes al azar --------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(60))
def test_red_al_azar_misma_funcion(semilla):
    entradas, puertas, salidas = _red_al_azar(random.Random(semilla))
    d = _dibuja(entradas, puertas, salidas)
    lec = d.leer()
    # las entradas que no usa ninguna puerta salen como aviso, no como error
    _misma_funcion(lec, entradas, puertas, salidas)
    assert not lec.dudosas
    # la lista que se muestra, confirmada tal cual, es la misma función
    _misma_funcion(LE.leer_lista(lec.texto()), entradas, puertas, salidas)


def test_nombres_por_columna_y_tipo_por_forma():
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "NAND", 200, 120, 2)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    lec = d.leer()
    assert lec.texto() == "G1 = NAND(A, B)\nY = G1"
    assert not lec.revisar


# -- 2. conexiones: cruce sin punto, unión con punto ---------------------------------------------

def _dos_cables_que_se_cruzan(con_punto: bool):
    """A va a G1.0 y B a G1.1, y el cable de A cruza el de B (una «+»)."""
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 200)
    d.terminal("C", 0, 400)
    d.puerta("G1", "AND", 400, 80, 2)
    d.puerta("G2", "OR", 400, 300, 2)
    d.terminal("Y", 700, 500, entrada=False)
    d.terminal("Z", 700, 600, entrada=False)
    d.cable("A", ("G2", 0), 200)        # baja por x=200 y cruza la horizontal de B
    d.cable("B", ("G1", 0), 250)
    d.cable("C", ("G1", 1), 300)
    d.cable("C", ("G2", 1), 300)
    d.cable("G1", ("Y", 0), 600)
    d.cable("G2", ("Z", 0), 620)
    if con_punto:
        d.puntos.append((200, 212, 3))  # donde la bajada de A cruza la horizontal de B
    return d


def test_cruce_sin_punto_no_une():
    lec = _dos_cables_que_se_cruzan(False).leer()
    assert lec.error is None, lec.error
    assert "G1 = AND(B, C)" in lec.texto() and "G2 = OR(A, C)" in lec.texto()


def test_cruce_con_punto_une_y_falla_cerrado():
    # con el punto, A y B quedan en la misma red: dos orígenes
    lec = _dos_cables_que_se_cruzan(True).leer()
    assert lec.error is not None and lec.error.clave == "dd.esquema.dos_origenes"
    assert not lec.expresiones


# -- 3. caminos de fallo -----------------------------------------------------------------------

def _base():
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "AND", 200, 120, 2)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    return d


def _falla(lec, clave):
    assert lec.error is not None and lec.error.clave == clave, (lec.error, lec.texto())
    assert not lec.expresiones


def test_sin_marcos():
    _falla(LE.leer_esquema([], [], [], [], G), "dd.esquema.sin_marcos")


def test_marco_sin_entender():
    d = _base()
    d.marcos.append(_marco(800, 0, 840, 24, "?!"))
    _falla(d.leer(), "dd.esquema.marco_sin_entender")


def test_pin_sin_conectar():
    d = _base()
    d.segmentos = [s for s in d.segmentos if s.y0 != 155 and s.y1 != 155]   # fuera B → G1.1
    d.segmentos.append(LE.SegmentoE(150, 155, 200, 155))                     # cable suelto al pin
    _falla(d.leer(), "dd.esquema.sin_origen")


def test_puerta_con_una_entrada():
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.puerta("G1", "AND", 200, 120, 1)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("G1", ("Y", 0), 400)
    _falla(d.leer(), "dd.esquema.entradas_puerta")


def _tabla(lec, salida, entradas):
    e = dict(lec.expresiones)[salida]
    return [int(evaluate(e, dict(zip(entradas, b))))
            for b in itertools.product((0, 1), repeat=len(entradas))]


def test_burbuja_en_una_entrada_niega_esa_entrada():
    # la burbuja delante del pin de A (medido en UW CSE 369: una OR con una entrada negada)
    d = _base()
    d.anillos.append((200 - R, 135, R))
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 1, 0, 0]          # A'·B
    assert [p.tipo for p in lec.puertas].count("NOT") == 1


def test_burbuja_de_entrada_sin_cable_no_se_admite():
    # una burbuja a la izquierda de la puerta a la que no llega ningún cable: falla cerrado
    d = _base()
    d.anillos.append((200 - R, 145, R))
    _falla(d.leer(), "dd.esquema.burbuja_entrada")


def test_circulo_de_un_terminal_no_es_burbuja():
    # el círculo de «(F)» (UW CSE 369) cae junto a la salida de la última puerta: no la niega
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "AND", 200, 120, 2)
    d.marcos.append(_marco(246, 133, 270, 157, "Y"))           # «(F)» pegado a la puerta
    d.pin_xy[("Y", 0)] = (246, 145)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.segmentos.append(LE.SegmentoE(240, 145, 246, 145))
    d.anillos.append((250, 145, 2 * R))                          # el círculo del terminal
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def _base_con_salto(hueco_x, cruza=True):
    """_base con el cable de A partido en x = 150 ± hueco/2; si ``cruza``, el cable de B
    pasa en vertical por x = 150 (un cable que salta sobre otro con un semicírculo)."""
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "AND", 200, 120, 2)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 150 if cruza else 110)
    d.cable("G1", ("Y", 0), 400)
    tramo = next(s for s in d.segmentos if s.y0 == s.y1 == 135)
    d.segmentos.remove(tramo)
    d.segmentos += [LE.SegmentoE(tramo.x0, 135, 150 - hueco_x // 2, 135),
                    LE.SegmentoE(150 + hueco_x // 2, 135, tramo.x1, 135)]
    return d


def test_salto_sobre_un_cable_une_los_dos_tramos():
    lec = _base_con_salto(20).leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def test_hueco_sin_cable_que_cruce_no_se_une():
    _falla(_base_con_salto(20, cruza=False).leer(), "dd.esquema.sin_origen")


def test_hueco_demasiado_largo_no_es_un_salto():
    # 5 veces el hueco de un trazo roto (2g+1 = 7) es el máximo: 40 px ya no se une
    _falla(_base_con_salto(40).leer(), "dd.esquema.sin_origen")


def test_cruce_sin_punto_con_un_cable_partido_no_une():
    # la visión parte el cable de A justo donde lo cruza el de B (UW CSE 369 Sp24): los dos
    # trozos tocan el vertical por los dos lados, pero es un cruce sin punto y no une
    lec = _base_con_salto(0).leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def test_trazo_suelto_que_cruza_un_cable_falla_cerrado():
    # tinta sin explicar sobre un cable (el fondo de un inversor que no se reconoció)
    d = _base()
    d.segmentos.append(LE.SegmentoE(150, 120, 150, 150))
    _falla(d.leer(), "dd.esquema.trazo_cruzado")


def test_trazo_suelto_que_no_cruza_nada_no_molesta():
    d = _base()
    d.segmentos.append(LE.SegmentoE(150, 300, 150, 330))
    assert d.leer().error is None


def test_arco_de_un_salto_no_es_un_trazo_suelto():
    # el semicírculo del salto deja un trozo recto paralelo al cable, dentro del hueco, que
    # cruza el cable que se salta (medido en UW CSE 369 Wi26)
    d = _base_con_salto(20)
    d.segmentos.append(LE.SegmentoE(144, 126, 156, 126))
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def test_cable_grueso_partido_a_lo_largo_es_uno():
    # dos tramos paralelos solapados a 2 px (< t): el mismo cable visto dos veces
    d = _base()
    tramo = next(s for s in d.segmentos if s.y0 == s.y1 == 12)
    d.segmentos.append(LE.SegmentoE(tramo.x0 + 5, 14, tramo.x1 - 5, 14))
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def test_cable_que_pasa_por_debajo_no_es_la_salida():
    # un cable que empieza junto al borde derecho de la puerta pero abajo del todo (UW CSE
    # 369: pasaba bajo una NOR) no es su salida; la salida sale a media altura
    d = _base()
    d.terminal("C", 0, 400)
    d.terminal("Z", 500, 400, entrada=False)
    # C → Z, con un ramal que sube y acaba junto a la esquina inferior derecha de G1
    d.segmentos += [LE.SegmentoE(40, 412, 500, 412), LE.SegmentoE(320, 168, 320, 412),
                    LE.SegmentoE(242, 168, 320, 168)]
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B", "C")) == [0, 0, 0, 0, 0, 0, 1, 1]
    assert _tabla(lec, "Z", ("A", "B", "C")) == [0, 1] * 4


def test_punto_de_union_pegado_a_la_entrada_es_un_pin():
    # el ramal del punto a la puerta es más corto que un trazo y no se ve (medido: fondo
    # cóncavo de una OR ANSI a escala 2,5): el punto, en un cable vertical, es el pin
    d = _base()
    d.segmentos = [s for s in d.segmentos if not (s.y0 == s.y1 == 155)]    # B → G1.1 corto
    d.segmentos = [s for s in d.segmentos if not (s.x0 == s.x1 == 110)]
    d.segmentos += [LE.SegmentoE(110, 52, 190, 52), LE.SegmentoE(190, 52, 190, 200)]
    d.puntos.append((190, 155, 2 * G))
    lec = d.leer()
    assert lec.error is None, lec.error
    assert _tabla(lec, "Y", ("A", "B")) == [0, 0, 0, 1]


def test_punto_lejos_de_la_puerta_no_es_un_pin():
    d = _base()
    d.segmentos = [s for s in d.segmentos if not (s.y0 == s.y1 == 155)]
    d.segmentos = [s for s in d.segmentos if not (s.x0 == s.x1 == 110)]
    d.segmentos += [LE.SegmentoE(110, 52, 160, 52), LE.SegmentoE(160, 52, 160, 200)]
    d.puntos.append((160, 155, 2 * G))
    _falla(d.leer(), "dd.esquema.entradas_puerta")


def test_recta_en_enteros():
    # la recta ajustada (mínimos cuadrados) y no la que pasa por la primera columna
    xs = LE.FRACCIONES
    baja = [1000 - x for x in xs]
    assert LE._recta(baja, 10, 900, 100)
    assert not LE._recta([1000] * len(xs), 10, 900, 100)            # no baja
    assert not LE._recta([y + (40 if i == 5 else 0) for i, y in enumerate(baja)], 10, 900, 100)
    assert not LE._recta(baja, 10, 990, 100)                         # empieza más abajo
    assert LE._recta([y - (1 if i in (0, len(xs) - 1) else 0) for i, y in enumerate(baja)],
                     10, 900, 100)                                   # puntas comidas


def test_realimentacion():
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.puerta("G1", "AND", 200, 120, 2)
    d.puerta("G2", "NOT", 500, 300, 1)
    d.terminal("Y", 800, 400, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("G1", ("G2", 0), 400)
    d.cable("G2", ("Y", 0), 700)
    # la salida de G2 vuelve a G1.1 por arriba (codo a la derecha de G2)
    xs, ys = d.salida_xy["G2"]
    xp, yp = d.pin_xy[("G1", 1)]
    d.segmentos += [LE.SegmentoE(xs, ys, 600, ys), LE.SegmentoE(600, 90, 600, ys),
                    LE.SegmentoE(150, 90, 600, 90), LE.SegmentoE(150, 90, 150, yp),
                    LE.SegmentoE(150, yp, xp, yp)]
    # Y = NOT(A·Y): con A = 1 no hay estado estable (oscila); no es un latch
    _falla(d.leer(), "dd.esquema.lazo_oscila")


def test_terminal_con_cables_a_los_dos_lados():
    d = _base()
    d.segmentos.append(LE.SegmentoE(500, 312, 560, 312))      # sale de Y por la derecha
    d.segmentos.append(LE.SegmentoE(540, 312, 600, 312))
    _falla(d.leer(), "dd.esquema.terminal_dos_lados")


def test_nombre_repetido_y_terminal_llamado_como_una_puerta():
    d = _base()
    d.terminal("A", 0, 400)
    _falla(d.leer(), "dd.esquema.nombre_repetido")
    d = _base()
    d.terminal("G1", 0, 400)
    _falla(d.leer(), "dd.esquema.nombre_repetido")


def test_sin_salidas():
    d = _base()
    d.segmentos = [s for s in d.segmentos if not s.x0 >= 240]
    _falla(d.leer(), "dd.esquema.sin_salidas")


def test_simbolo_dudoso_si_el_ocr_lee_otro():
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "AND", 200, 120, 2, ocr="=1")
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    lec = d.leer()
    assert lec.revisar and lec.dudosas and lec.puertas[0].dudosa
    assert lec.puertas[0].tipo == "AND"           # manda la forma


def test_ocr_igual_a_1_en_un_o_no_es_dudoso():
    # Tesseract no conoce «≥» y lee «=1»: esa pareja la decide la forma sin marcarla
    d = Dibujo()
    d.terminal("A", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "OR", 200, 120, 2, ocr="=1")
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    lec = d.leer()
    assert lec.puertas[0].tipo == "OR" and not lec.dudosas


def test_nombre_con_poca_confianza_es_dudoso():
    d = Dibujo()
    d.terminal("A", 0, 0, conf=40)
    d.terminal("B", 0, 40)
    d.puerta("G1", "AND", 200, 120, 2)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("A", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    lec = d.leer(umbral=60)
    assert lec.expresiones and lec.revisar
    assert [x.clave for x in lec.dudosas] == ["dd.esquema.nombre_dudoso"]
    assert not d.leer(umbral=0).dudosas


def test_avisos_entrada_y_puerta_sin_usar():
    d = _base()
    d.terminal("C", 0, 80)
    d.puerta("G2", "NOT", 200, 300, 1)
    d.cable("A", ("G2", 0), 120)
    lec = d.leer()
    assert lec.expresiones and lec.revisar
    claves = sorted(a.clave for a in lec.avisos)
    assert claves == ["dd.esquema.entrada_sin_usar", "dd.esquema.puerta_sin_usar"]


def test_entrada_que_no_vale_como_variable_se_renombra_con_aviso():
    d = Dibujo()
    d.terminal("in1", 0, 0)
    d.terminal("B", 0, 40)
    d.puerta("G1", "OR", 200, 120, 2)
    d.terminal("Y", 500, 300, entrada=False)
    d.cable("in1", ("G1", 0), 100)
    d.cable("B", ("G1", 1), 110)
    d.cable("G1", ("Y", 0), 400)
    lec = d.leer()
    assert [a.clave for a in lec.avisos] == ["dd.esquema.variable_renombrada"]
    (_y, e), = lec.expresiones
    for a, b in itertools.product((0, 1), repeat=2):
        assert evaluate(e, {"A": a, "B": b}) == (a | b)


# -- 4. la lista que se confirma ---------------------------------------------------------------

def test_lista_correcta():
    lec = LE.leer_lista("G1 = nand(A, B)\nG2 = NOT(G1)\n\nY = G2\nZ = G1")
    assert lec.error is None and lec.entradas == ("A", "B")
    ex = dict(lec.expresiones)
    for a, b in itertools.product((0, 1), repeat=2):
        assert evaluate(ex["Y"], {"A": a, "B": b}) == (a & b)
        assert evaluate(ex["Z"], {"A": a, "B": b}) == 1 - (a & b)


@pytest.mark.parametrize(("texto", "clave"), [
    ("", "dd.esquema.sin_lineas"),
    ("G1 = FOO(A, B)\nY = G1", "dd.esquema.linea_mal"),
    ("G1 = AND(A B)\nY = G1", "dd.esquema.linea_mal"),
    ("G1 = NOT(A, B)\nY = G1", "dd.esquema.entradas_puerta"),
    ("G1 = AND(A)\nY = G1", "dd.esquema.entradas_puerta"),
    ("G1 = AND(A, B)", "dd.esquema.sin_salidas"),
    ("Y = G7", "dd.esquema.nombre_desconocido"),
    ("G1 = AND(A, B)\nG1 = OR(A, B)\nY = G1", "dd.esquema.nombre_repetido"),
    ("G1 = AND(A, B)\nY = G1\nY = A", "dd.esquema.nombre_repetido"),
    ("G1 = AND(A, B)\nA = G1", "dd.esquema.nombre_repetido"),
    ("G1 = AND(A, G2)\nG2 = NOT(G1)\nY = G2", "dd.esquema.lazo_oscila"),
    ("G1 = AND(A, B) + 1\nY = G1", "dd.esquema.linea_mal"),
])
def test_lista_mal_falla_cerrado(texto, clave):
    lec = LE.leer_lista(texto)
    assert lec.error is not None and lec.error.clave == clave, lec.error
    assert not lec.expresiones


def test_lista_admite_puertas_en_cualquier_orden():
    lec = LE.leer_lista("G2 = NOT(G1)\nG1 = XOR(A, B)\nY = G2")
    assert lec.error is None and lec.entradas == ("A", "B")


# -- 5. al editor ------------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(25))
def test_al_editor_misma_tabla(semilla):
    from academic_core.application import digital_lectura_imagen as LI
    entradas, puertas, salidas = _red_al_azar(random.Random(1000 + semilla))
    texto = "\n".join([f"{n} = {t}({', '.join(fs)})" for n, t, fs in puertas]
                      + [f"{s} = {o}" for s, o in salidas])
    lec = LI.confirmar_esquema(texto)
    d = LI.esquema_a_diseno(lec)
    usadas = list(lec.entradas)
    for bits in itertools.product((0, 1), repeat=len(usadas)):
        asig = dict(zip(usadas, bits))
        sim = d.evaluar(asig)               # el motor del editor, no la expresión
        for s, o in salidas:
            assert sim[s] == _evalua(puertas, {**dict.fromkeys(entradas, 0), **asig}, o)
    # mismas puertas (un BUF es un cable)
    tipos = sorted(el["type"] for el in d.elements.values()
                   if el["type"] not in ("INPUT", "OUTPUT"))
    assert tipos == sorted(t for _n, t, _f in puertas if t != "BUF")


def test_confirmar_lista_mal_da_error():
    from academic_core.application import digital_lectura_imagen as LI
    with pytest.raises(ValueError, match="línea 1"):
        LI.confirmar_esquema("esto no")


def test_expresion_de_una_salida():
    from academic_core.application import digital_lectura_imagen as LI
    lec = LI.confirmar_esquema("G1 = AND(A, B)\nY = G1\nZ = A")
    assert LI.expresion_esquema(lec) == "Y = AB"
    assert LI.expresion_esquema(lec, "Z") == "Z = A"
    with pytest.raises(ValueError):
        LI.expresion_esquema(lec, "W")


def test_puerta_con_mas_entradas_que_el_editor_falla_cerrado():
    from academic_core.application import digital_lectura_imagen as LI
    args = ", ".join("ABCDEFGHJ")
    lec = LI.confirmar_esquema(f"G1 = AND({args})\nY = G1")
    with pytest.raises(Exception):  # noqa: B017 — el editor admite hasta 8 entradas
        LI.esquema_a_diseno(lec)


def test_trazo_fino_falla_cerrado():
    # por debajo del trazo mínimo medido, la lectura se niega
    d = _base()
    lec = LE.leer_esquema(d.marcos, d.segmentos, d.puntos, d.anillos, LE.GROSOR_MINIMO - 1)
    _falla(lec, "dd.esquema.trazo_fino")

def _valor_y(lec, **vals):
    assert lec.error is None, lec.error
    return evaluate(dict(lec.expresiones)["Y"], vals)


def test_constante_dibujada_mueve_su_cable():
    # una constante con simbolo (flecha VDD / tierra) entra por su punto de union al cable;
    # sin cable cerca no mueve nada y la entrada queda sin origen (falla cerrado)
    marcos = [_marco(0, 150, 40, 174, "B"), _marco(200, 80, 240, 140, "&", "&"),
              _marco(300, 98, 340, 122, "Y")]
    segs = [LE.SegmentoE(60, 95, 200, 95), LE.SegmentoE(40, 162, 150, 162),
            LE.SegmentoE(150, 115, 150, 162), LE.SegmentoE(150, 115, 200, 115),
            LE.SegmentoE(240, 110, 300, 110)]
    lec = LE.leer_esquema(marcos, segs, [], [], G, constantes=[(50, 85, 70, 105, "1", 80, 95)])
    assert _valor_y(lec, B=0) == 0 and _valor_y(lec, B=1) == 1
    lec = LE.leer_esquema(marcos, segs, [], [], G, constantes=[(400, 300, 420, 320, "1", 410, 310)])
    assert lec.error is not None and not lec.expresiones


def test_rotulo_repartido_entre_dos_selecciones():
    # "ab" escrito sobre dos cables verticales: una letra por cable (Toronto Q6(ii)-a)
    marcos = [_marco(200, 80, 240, 140, "&", "&"), _marco(300, 98, 340, 122, "Y")]
    segs = [LE.SegmentoE(215, 55, 215, 95), LE.SegmentoE(200, 95, 215, 95),
            LE.SegmentoE(235, 55, 235, 115), LE.SegmentoE(200, 115, 235, 115),
            LE.SegmentoE(240, 110, 300, 110)]
    lec = LE.leer_esquema(marcos, segs, [], [], G,
                          rotulos=[LE.RotuloE(205, 30, 245, 50, "ab", 90, False)])
    for a in (0, 1):
        for b in (0, 1):
            assert _valor_y(lec, a=a, b=b) == a & b


def test_cable_en_diagonal_y_cruce_sin_union():
    # la diagonal de A llega a su pin; el horizontal de C la cruza por el interior y no une
    marcos = [_marco(0, 0, 40, 24, "A"), _marco(0, 51, 40, 75, "C"), _marco(0, 160, 40, 184, "B"),
              _marco(200, 80, 240, 140, "&", "&"), _marco(300, 98, 340, 122, "Y")]
    segs = [LE.SegmentoE(40, 12, 200, 95),
            LE.SegmentoE(40, 63, 170, 63), LE.SegmentoE(170, 63, 170, 135),
            LE.SegmentoE(170, 135, 200, 135),
            LE.SegmentoE(40, 172, 150, 172), LE.SegmentoE(150, 115, 150, 172),
            LE.SegmentoE(150, 115, 200, 115), LE.SegmentoE(240, 110, 300, 110)]
    lec = LE.leer_esquema(marcos, segs, [], [], G)
    for a, b, c in itertools.product((0, 1), repeat=3):
        assert _valor_y(lec, A=a, B=b, C=c) == a & b & c


def test_not_hacia_arriba():
    # un NOT dibujado con la punta hacia arriba: entrada por la base, salida por el
    # vertice con burbuja (medido: UCSD CSE140 P4, el NOT de Q0')
    marcos = [_marco(0, 200, 40, 224, "A"), _marco(0, 20, 40, 44, "B"),
              _marco(260, 40, 300, 100, "&", "&"), _marco(360, 55, 400, 79, "Y")]
    segs = [LE.SegmentoE(40, 212, 180, 212), LE.SegmentoE(180, 180, 180, 212),
            LE.SegmentoE(140, 180, 220, 180),
            LE.SegmentoE(140, 180, 180, 100), LE.SegmentoE(180, 100, 220, 180),
            LE.SegmentoE(174, 94, 186, 94), LE.SegmentoE(174, 106, 186, 106),
            LE.SegmentoE(174, 94, 174, 106), LE.SegmentoE(186, 94, 186, 106),
            LE.SegmentoE(180, 55, 180, 100), LE.SegmentoE(180, 55, 260, 55),
            LE.SegmentoE(40, 32, 200, 32), LE.SegmentoE(200, 32, 200, 75),
            LE.SegmentoE(200, 75, 260, 75), LE.SegmentoE(300, 70, 360, 70)]
    lec = LE.leer_esquema(marcos, segs, [], [], G)
    for a, b in itertools.product((0, 1), repeat=2):
        assert _valor_y(lec, A=a, B=b) == (1 - a) & b

