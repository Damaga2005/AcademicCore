"""DL-11: formas añadidas al lector al ajustarlo con el reservado 6
(``test_dl11_validacion_oficial_reservado6.py``, KTH IE1204), probadas aquí por separado con
casos construidos, contraejemplos y lo que debe fallar cerrado:

- esquema (dominio, sin OCR): el pin de entrada de Logisim (marco con «x1» y el nombre
  encima), el de salida (círculo visto como trazos cortos, con «1» o «x1» dentro y el nombre
  encima) y el bloque «MUX» (no se lee: falla cerrado con su motivo);
- tabla (dominio): «¥» leída en la cabecera se toma por «Y», marcada;
- mapa (aplicación, con la visión sustituida): cabecera con el nombre en cada celda
  («AB» encima de «01»);
- visión (OpenCV, sin Tesseract): las líneas de texto de una celda.

Lo que esto NO demuestra: que el OCR lea bien estas formas en otra tipografía ni en otros
programas de dibujo; solo fija el comportamiento de cada regla en los casos construidos aquí.
"""

from __future__ import annotations

import pytest
import test_dl11_esquema as E

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean import to_text

# -- pines de Logisim ------------------------------------------------------------------------


def _and_con_pines(rotulos_encima=("A", "B"), *, texto_pin="x1", salida_circulo=False, dentro="1"):
    """AND de dos entradas: cada entrada, un marco con «x1» y su nombre encima."""
    d = E.Dibujo()
    for i, nombre in enumerate(("A", "B")):
        d.terminal(nombre, 0, 80 * i + 40)
    d.puerta("G1", "AND", 300, 40, 2)
    rotulos = []
    for i, m in enumerate(list(d.marcos[:2])):
        d.marcos[i] = LE.MarcoE(m.x0, m.y0, m.x1, m.y1, texto_pin, 90, ())
    for i, r in enumerate(rotulos_encima):
        rotulos.append(LE.RotuloE(12, 80 * i + 20, 24, 80 * i + 36, r, 90, False))
    d.cable("A", ("G1", 0), 200)
    d.cable("B", ("G1", 1), 220)
    if salida_circulo:
        # el círculo del pin de salida, en trazos cortos, con «1» dentro y «Y» encima
        x, y = d.salida_xy["G1"]
        d.segmentos.append(LE.SegmentoE(x, y, x + 60, y))
        cx, cy = x + 76, y
        d.segmentos += [LE.SegmentoE(cx - 14, cy - 10, cx - 14, cy + 10),
                        LE.SegmentoE(cx + 14, cy - 10, cx + 14, cy + 10),
                        LE.SegmentoE(cx - 10, cy - 14, cx + 10, cy - 14),
                        LE.SegmentoE(cx - 10, cy + 14, cx + 10, cy + 14)]
        rotulos += [LE.RotuloE(cx - 3, cy - 6, cx + 3, cy + 6, dentro, 90, False),
                    LE.RotuloE(cx - 5, cy - 30, cx + 5, cy - 16, "Y", 90, False)]
    else:
        d.terminal("Y", 600, 50, entrada=False)
        d.cable("G1", ("Y", 0), 500)
    return d, rotulos


@pytest.mark.parametrize("texto_pin", ["x1", "x", "1", "X1"])
def test_pin_de_logisim_toma_el_nombre_de_encima(texto_pin):
    d, rotulos = _and_con_pines(texto_pin=texto_pin)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is None, lec.error
    (nombre, e), = lec.expresiones
    assert nombre == "Y" and to_text(e) in ("AB", "A·B", "A*B")


def test_pines_sin_nombre_encima_fallan_cerrado():
    d, _r = _and_con_pines(rotulos_encima=())
    lec = d.leer(rotulos=[])
    assert lec.error is not None and "x1" in lec.error


def test_pin_con_dos_nombres_encima_no_adivina():
    d, rotulos = _and_con_pines()
    # otro nombre a la misma altura sobre el primer pin: no se sabe cuál es
    rotulos.append(LE.RotuloE(30, 22, 40, 36, "Q", 90, False))
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None


@pytest.mark.parametrize("dentro", ["1", "x1", "vo"])
def test_pin_de_salida_en_circulo(dentro):
    # lo de dentro es el ancho y el OCR lo lee mal («vo» medido en KTH): manda el círculo
    d, rotulos = _and_con_pines(salida_circulo=True, dentro=dentro)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is None, lec.error
    (nombre, e), = lec.expresiones
    assert nombre == "Y" and set(to_text(e).replace("·", "").replace("*", "")) == {"A", "B"}


def test_circulo_sin_contorno_no_se_toma_por_pin():
    d, rotulos = _and_con_pines(salida_circulo=True)
    # sin los trazos del círculo, el «1» y la «Y» siguen siendo palabras sueltas
    d.segmentos = d.segmentos[:-4]
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None


def test_circulo_abierto_por_un_lado_no_se_toma_por_pin():
    d, rotulos = _and_con_pines(salida_circulo=True)
    # tres trazos cerca, pero ninguno a la derecha del texto: no lo rodea
    del d.segmentos[-3]
    d.segmentos.append(LE.SegmentoE(d.segmentos[-1].x0, d.segmentos[-1].y0 + 2,
                                    d.segmentos[-1].x1, d.segmentos[-1].y0 + 2))
    lec = d.leer(rotulos=rotulos)
    # el círculo no es el pin: o falla, o la salida se lee como «sin nombre» (con su aviso)
    assert lec.error is not None or any("no tiene nombre" in str(a) for a in lec.avisos)


@pytest.mark.parametrize("bloque", ["MUX", "mux", "DEC"])
def test_bloque_msi_falla_cerrado_con_su_motivo(bloque):
    d, rotulos = _and_con_pines()
    rotulos.append(LE.RotuloE(400, 200, 440, 214, bloque, 90, False))
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None and bloque in lec.error and not lec.expresiones


# -- multiplexor 2:1 de Logisim (trapecio con «MUX») -----------------------------------------


def _mux(*, sel_arriba=False, datos=2, sin_sel=False, derecho_largo=False):
    """A → entrada 0 (arriba), B → entrada 1 (abajo), S → selección; la salida, a Y."""
    d = E.Dibujo()
    d.terminal("A", 0, 58)
    d.terminal("B", 0, 118)
    d.terminal("S", 0, 200 if not sel_arriba else 0)
    d.terminal("Y", 600, 88, entrada=False)
    izq, der = (40, 160), ((70, 130) if not derecho_largo else (30, 170))
    d.segmentos += [LE.SegmentoE(300, izq[0], 300, izq[1]), LE.SegmentoE(340, der[0], 340, der[1]),
                    # los bordes inclinados, vistos como trazos cortos que asoman
                    LE.SegmentoE(300, 50, 343, 50), LE.SegmentoE(300, 150, 343, 150)]
    d.segmentos += [LE.SegmentoE(40, 70, 300, 70), LE.SegmentoE(40, 130, 300, 130)]
    if datos == 3:
        d.terminal("C", 0, 88)
        d.segmentos.append(LE.SegmentoE(40, 100, 300, 100))
    if not sin_sel:
        if sel_arriba:
            d.segmentos += [LE.SegmentoE(40, 12, 320, 12), LE.SegmentoE(320, 12, 320, 52)]
        else:
            d.segmentos += [LE.SegmentoE(40, 212, 320, 212), LE.SegmentoE(320, 148, 320, 212)]
    d.segmentos.append(LE.SegmentoE(340, 100, 600, 100))
    rotulos = [LE.RotuloE(305, 94, 335, 106, "MUX", 90, False),
               LE.RotuloE(304, 64, 310, 76, "0", 60, False)]
    return d, rotulos


def _tabla_de(e, nombres=("A", "B", "S")):
    from itertools import product

    from academic_core.domain.digital.boolean.expr import evaluate
    return [evaluate(e, dict(zip(nombres, v))) for v in product((0, 1), repeat=len(nombres))]


@pytest.mark.parametrize("sel_arriba", [False, True])
def test_mux_2a1_se_lee_como_puertas(sel_arriba):
    d, rotulos = _mux(sel_arriba=sel_arriba)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is None, lec.error
    (nombre, e), = lec.expresiones
    # Y = S'·A + S·B: la entrada 0 es la de arriba (un orden cambiado daría S'·B + S·A)
    assert nombre == "Y"
    assert _tabla_de(e) == [s and b or (not s and a) for a, b, s in
                            __import__("itertools").product((0, 1), repeat=3)]
    assert any("multiplexor" in str(a) for a in lec.avisos)
    assert lec.revisar


@pytest.mark.parametrize("cambio", [{"datos": 3}, {"sin_sel": True}, {"derecho_largo": True}])
def test_mux_que_no_cuadra_falla_cerrado(cambio):
    d, rotulos = _mux(**cambio)
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None and not lec.expresiones


# -- «¥» en la cabecera de una tabla ---------------------------------------------------------


def _tabla(cabecera, filas):
    return [[L.Celda(t, 95) for t in cabecera]] + [[L.Celda(t, 95) for t in f] for f in filas]


def test_yen_en_la_cabecera_se_toma_por_y_marcado():
    lec = L.leer_tabla(_tabla(["A", "B", "¥"], [["0", "0", "1"], ["0", "1", "0"],
                                                ["1", "0", "0"], ["1", "1", "1"]]))
    assert lec.tabla is not None and lec.salidas == ("Y",)
    assert (0, 2) in lec.marcadas and lec.dudosos


@pytest.mark.parametrize("signo", ["$", "€", "|"])
def test_otros_signos_en_la_cabecera_fallan(signo):
    lec = L.leer_tabla(_tabla(["A", "B", signo], [["0", "0", "1"], ["0", "1", "0"],
                                                  ["1", "0", "0"], ["1", "1", "1"]]))
    assert lec.tabla is None


# -- cabecera con el nombre en cada celda (aplicación, visión sustituida) -------------------


def _rejilla(n=5):
    from academic_core.infrastructure import vision as V
    return [[V.Caja(40 * k, 40 * r, 40 * k + 40, 40 * r + 40) for k in range(n)]
            for r in range(n)]


def _con_lineas(monkeypatch, nombres_col, nombres_fil, codigos, lineas=2):
    """La visión sustituida: cada celda de cabecera tiene ``lineas`` líneas; la de arriba
    dice el nombre y la de abajo el código."""
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.infrastructure import vision as V
    leidas: dict = {}

    def lineas_de_celda(_g, caja, **_k):
        r, k = caja.y0 // 40, caja.x0 // 40
        arriba = V.Caja(caja.x0 + 5, caja.y0 + 5, caja.x1 - 5, caja.y0 + 18)
        abajo = V.Caja(caja.x0 + 5, caja.y0 + 22, caja.x1 - 5, caja.y1 - 5)
        leidas[(arriba.y0, arriba.x0)] = nombres_col[k - 1] if r == 0 else nombres_fil[r - 1]
        leidas[(abajo.y0, abajo.x0)] = codigos[(k if r == 0 else r) - 1]
        return [arriba, abajo][:lineas]

    def releer_celda(_g, caja, _lista, **_k):
        return leidas[(caja.y0 + 3, caja.x0 + 3)], 90.0
    monkeypatch.setattr(V, "lineas_de_celda", lineas_de_celda)
    monkeypatch.setattr(V, "releer_celda", releer_celda)
    return LI._cabecera_con_nombres(None, _rejilla())


GRAY = ["00", "01", "11", "10"]


def test_cabecera_con_nombres_en_cada_celda(monkeypatch):
    nuevos = _con_lineas(monkeypatch, ["CD"] * 4, ["AB"] * 4, GRAY)
    assert nuevos[(0, 0)][0] == "CD AB"
    assert [nuevos[(0, k)][0] for k in range(1, 5)] == GRAY
    assert [nuevos[(r, 0)][0] for r in range(1, 5)] == GRAY


def test_cabecera_con_nombres_distintos_no_se_toma(monkeypatch):
    assert _con_lineas(monkeypatch, ["CD", "CD", "CB", "CD"], ["AB"] * 4, GRAY) is None


def test_cabecera_de_una_sola_linea_no_se_toma(monkeypatch):
    assert _con_lineas(monkeypatch, ["CD"] * 4, ["AB"] * 4, GRAY, lineas=1) is None


def test_cabecera_con_codigo_que_no_es_binario_no_se_toma(monkeypatch):
    assert _con_lineas(monkeypatch, ["CD"] * 4, ["AB"] * 4, ["00", "O1", "11", "10"]) is None


# -- líneas de una celda (OpenCV) --------------------------------------------------------------


def test_lineas_de_celda():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from academic_core.infrastructure import vision as V
    g = np.full((80, 80), 255, np.uint8)
    cv2.rectangle(g, (0, 0), (79, 79), 0, 2)               # la rejilla: toca el borde
    cv2.rectangle(g, (25, 15), (55, 28), 0, -1)            # «AB»
    cv2.rectangle(g, (28, 45), (52, 60), 0, -1)            # «01»
    ls = V.lineas_de_celda(g, V.Caja(0, 0, 80, 80))
    assert len(ls) == 2 and ls[0].y1 <= ls[1].y0
    assert 13 <= ls[0].y0 <= 17 and 43 <= ls[1].y0 <= 47
    g2 = np.full((80, 80), 255, np.uint8)
    cv2.rectangle(g2, (25, 30), (55, 45), 0, -1)
    assert len(V.lineas_de_celda(g2, V.Caja(0, 0, 80, 80))) == 1
    assert V.lineas_de_celda(np.full((80, 80), 255, np.uint8), V.Caja(0, 0, 80, 80)) == []


# -- arco trasero de una XOR con el fondo casi recto (Logisim) -----------------------------


def _fondo_poco_curvo(*, arco: bool):
    """Imagen binaria: fondo de una OR que se curva 4 px (trazo 3) y, detrás, a 12 px, el
    arco paralelo (XOR) o un cable vertical recto."""
    import math

    import numpy as np
    alto, x0, y0 = 44, 40, 8
    b = np.zeros((60, 120), dtype=bool)
    relleno = np.zeros((alto, 40), dtype=bool)
    for fy in range(alto):
        c = round(4 * math.sin(math.pi * fy / alto))
        relleno[fy, c:] = True
        b[y0 + fy, x0 + c - 3:x0 + c] = True
        xa = x0 + c - 18 if arco else x0 - 18
        b[y0 + fy, xa:xa + 3] = True
    return b, relleno, x0, y0


def test_arco_detras_de_un_fondo_poco_curvo_es_xor():
    from academic_core.infrastructure import vision_esquema as VE
    b, relleno, x0, y0 = _fondo_poco_curvo(arco=True)
    assert VE._arco(b, 5, relleno, x0, y0) is not None


def test_cable_recto_detras_de_un_fondo_poco_curvo_no_es_arco():
    from academic_core.infrastructure import vision_esquema as VE
    b, relleno, x0, y0 = _fondo_poco_curvo(arco=False)
    assert VE._arco(b, 5, relleno, x0, y0) is None


def test_redondo_cortado_por_el_borde_no_rompe():
    """Un hueco redondo que llega al borde de la imagen no se comprueba (antes: IndexError,
    medido en la primera pasada del reservado 7)."""
    import numpy as np

    from academic_core.infrastructure import vision_esquema as VE
    b = np.zeros((40, 80), dtype=np.uint8)
    yy, xx = np.mgrid[0:40, 0:80]
    d = (yy - 31) ** 2 + (xx - 40) ** 2
    b[(d <= 12 ** 2) & (d >= 8 ** 2)] = 1          # anillo de radio 10 que toca el pie
    assert VE._redondos(b, 2) == []
    b2 = np.zeros((60, 80), dtype=np.uint8)
    yy, xx = np.mgrid[0:60, 0:80]
    d = (yy - 29) ** 2 + (xx - 40) ** 2
    b2[(d <= 12 ** 2) & (d >= 8 ** 2)] = 1         # el mismo, entero: sí es un redondo
    assert len(VE._redondos(b2, 2)) == 1


# -- «∨ ∧ ¬» por su forma (notación de Bristol COMSM1302) -----------------------------------


def _lienzo(dibuja, alto=40, ancho=40):
    import numpy as np
    m = np.zeros((alto + 20, ancho + 20), dtype=bool)
    dibuja(m[10:10 + alto, 10:10 + ancho])
    gris = (255 - 255 * m).astype(np.uint8)
    from academic_core.infrastructure import vision as V
    ys, xs = np.nonzero(m)
    return V.signo_logico(gris, V.Caja(int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def _trazo(m, x0, y0, x1, y1, grueso=3):
    n = max(abs(x1 - x0), abs(y1 - y0)) + 1
    for k in range(n):
        x = x0 + (x1 - x0) * k // (n - 1)
        y = y0 + (y1 - y0) * k // (n - 1)
        m[max(0, y - grueso // 2):y + grueso // 2 + 1, max(0, x - grueso // 2):x + grueso // 2 + 1] = True


def _ve(m, inclina=0):
    h, w = m.shape
    _trazo(m, 1 + inclina, 1, w // 2, h - 2)
    _trazo(m, w - 2 + inclina, 1, w // 2, h - 2)


def test_o_logica_por_su_forma():
    assert _lienzo(_ve, 30, 26) == "∨"


def test_y_logica_por_su_forma():
    def dibuja(m):
        _ve(m)
        m[:] = m[::-1].copy()
    assert _lienzo(dibuja, 30, 26) == "∧"


def test_no_logica_por_su_forma():
    def dibuja(m):
        m[0:3, :] = True
        m[3:, -3:] = True
    assert _lienzo(dibuja, 13, 26) == "¬"


@pytest.mark.parametrize("nombre", ["guion", "a_con_barra", "v_inclinada", "v_torcida", "o"])
def test_lo_que_no_es_signo_logico(nombre):
    def guion(m):
        m[4:9, :] = True                 # un «-» grueso: sin gancho debajo

    def a_con_barra(m):
        _ve(m)
        m[:] = m[::-1].copy()
        m[18:21, 6:20] = True            # la barra de la «A»: deja un hueco

    def v_inclinada(m):
        h, w = m.shape
        _trazo(m, 9, 1, 4, h - 2)        # una «V» cursiva: el vértice no cae en el centro
        _trazo(m, w - 1, 1, 4, h - 2)

    def v_torcida(m):
        h, w = m.shape
        _trazo(m, 1, 1, 1, h - 8)        # un trazo baja recto y luego tuerce: no es simétrica
        _trazo(m, 1, h - 8, w // 2, h - 2)
        _trazo(m, w - 2, 1, w // 2, h - 2)

    def o(m):
        m[0:3, :] = m[-3:, :] = True
        m[:, 0:3] = m[:, -3:] = True
    alto, ancho = (13, 26) if nombre == "guion" else (30, 26)
    assert _lienzo(locals()[nombre], alto, ancho) is None


# -- salida sin nombre (diagramas de LSU EE 2720) -------------------------------------------


def _sin_nombre_de_salida(*, cable=True, otra_suelta=False, largo=80):
    d = E.Dibujo()
    d.terminal("A", 0, 40)
    d.terminal("B", 0, 120)
    d.puerta("G1", "AND", 300, 40, 2)
    d.cable("A", ("G1", 0), 200)
    d.cable("B", ("G1", 1), 220)
    if cable:
        x, y = d.salida_xy["G1"]
        d.segmentos.append(LE.SegmentoE(x, y, x + largo, y))
    if otra_suelta:
        d.puerta("G2", "OR", 300, 200, 2)
        d.cable("A", ("G2", 0), 240)
        d.cable("B", ("G2", 1), 260)
        x, y = d.salida_xy["G2"]
        d.segmentos.append(LE.SegmentoE(x, y, x + 80, y))
    return d


def test_salida_sin_nombre_se_lee_y_se_avisa():
    lec = _sin_nombre_de_salida().leer()
    assert lec.error is None, lec.error
    (nombre, e), = lec.expresiones
    assert nombre == "Y" and set(to_text(e).replace("·", "")) == {"A", "B"}
    assert lec.revisar and any("no tiene nombre" in str(a) for a in lec.avisos)


@pytest.mark.parametrize("cambio", [{"cable": False}, {"otra_suelta": True}, {"largo": 4}])
def test_salida_sin_nombre_ambigua_falla_cerrado(cambio):
    lec = _sin_nombre_de_salida(**cambio).leer()
    assert lec.error is not None and not lec.expresiones
