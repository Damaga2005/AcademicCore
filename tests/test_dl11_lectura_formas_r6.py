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


def _and_con_pines(rotulos_encima=("A", "B"), *, texto_pin="x1", salida_circulo=False):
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
        rotulos += [LE.RotuloE(cx - 3, cy - 6, cx + 3, cy + 6, "1", 90, False),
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


def test_pin_de_salida_en_circulo():
    d, rotulos = _and_con_pines(salida_circulo=True)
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


@pytest.mark.parametrize("bloque", ["MUX", "mux", "DEC"])
def test_bloque_msi_falla_cerrado_con_su_motivo(bloque):
    d, rotulos = _and_con_pines()
    rotulos.append(LE.RotuloE(400, 200, 440, 214, bloque, 90, False))
    lec = d.leer(rotulos=rotulos)
    assert lec.error is not None and bloque in lec.error and not lec.expresiones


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
