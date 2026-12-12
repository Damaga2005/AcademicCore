"""DL-11: formas y notaciones añadidas al lector al ajustarlo con el reservado 4
(``test_dl11_validacion_oficial_reservado4.py``), probadas aquí por separado con casos
sintéticos, contraejemplos y mutaciones (lo que **no** debe leerse así, o debe fallar):

- dominio (sin OCR): la función como lista de términos ``F(A,B,C) = Σm(…) + d(…)`` y
  ``ΠM(…)`` (con el signo mal leído, cifras tomadas por letras, fuera de rango), la serie de
  subíndices de las variables («X3 X2 X1 X9» → X0, marcado), el código Gray deducido de un
  mapa, nombres con número («X1X2»), mapas que solo escriben los unos (blancos = 0);
- visión (OpenCV, sin Tesseract): el «⊕» por su forma frente a «O», «+», «8» y un disco;
- aplicación: confirmar una lista de términos.

Lo que esto NO demuestra: que el OCR lea bien estas formas en otra tipografía; solo fija el
comportamiento de cada regla en los casos construidos aquí. El valor esperado sale de la
función que la prueba pone, no del lector.
"""

from __future__ import annotations

import itertools

import pytest

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital.boolean import parse_function

# -- lista de términos ---------------------------------------------------------------------


def _linea(texto: str, conf: int = 95) -> list[L.Glifo]:
    return [L.Glifo(ch, 10 * i, 0, 10 * i + 9, 20, conf, 0) for i, ch in enumerate(texto)]


def _unos(lec: L.LecturaExpresion, variables) -> set[int]:
    from academic_core.domain.digital.boolean.truth import truth_table
    t = truth_table(lec.expr, variables)
    return {i for i in range(2 ** len(variables)) if t.value(i) == 1}


@pytest.mark.parametrize("signo", ["Σ", "E", "2", "©", "", "∑"])
def test_lista_de_minterminos_con_el_signo_mal_leido(signo):
    lec = L.leer_terminos(_linea(f"F(A,B,C) = {signo}m(0,2,5) + {signo}d(3,6)"))
    assert lec is not None and lec.error is None
    assert lec.funcion == "F(A,B,C) = Σm(0, 2, 5) + d(3, 6)"
    assert _unos(lec, ("A", "B", "C")) == {0, 2, 5}
    assert lec.cambios                    # el signo se infiere y se dice
    spec = parse_function(lec.funcion)
    assert set(spec.indiferentes) == {3, 6}


def test_lista_de_maxterminos_da_el_complemento():
    lec = L.leer_terminos(_linea("G(A,B) = ΠM(1,2)"))
    assert lec is not None and lec.error is None
    assert lec.funcion == "G(A,B) = ΠM(1, 2)"
    assert _unos(lec, ("A", "B")) == {0, 3}


def test_letras_tomadas_por_cifras_se_cambian_y_se_marcan():
    lec = L.leer_terminos(_linea("F(A,B,C) = Σm(O,l,5)"))
    assert lec is not None and lec.error is None
    assert _unos(lec, ("A", "B", "C")) == {0, 1, 5}
    assert lec.dudosos                     # O→0 y l→1: para revisar


def test_lista_con_terminos_fuera_de_rango_falla_cerrado():
    lec = L.leer_terminos(_linea("F(A,B) = Σm(0,7)"))
    assert lec is not None and lec.expr is None and lec.error


@pytest.mark.parametrize("texto", [
    "F = A + B",                      # una expresión normal: no es una lista
    "F(A,B) = A(0,1)",                # otra letra delante del paréntesis
    "F = Σm(0,1)",                    # sin las variables no se sabe cuántas son
    "F(A,A) = Σm(0,1)",               # variable repetida
    "F(A,B) = Σm(0,x)",               # algo que no es un número
    "F(A,B) = Σm(0,1) = Σm(2)",       # dos signos «=»
])
def test_lo_que_no_es_una_lista_de_terminos_da_none(texto):
    assert L.leer_terminos(_linea(texto)) is None


def test_glifo_poco_seguro_queda_marcado():
    gs = _linea("F(A,B) = Σm(1,2)")
    gs[-2] = L.Glifo("2", gs[-2].x0, 0, gs[-2].x1, 20, 20, 0)
    lec = L.leer_terminos(gs)
    assert lec is not None and lec.dudosos


# -- subíndices seguidos -------------------------------------------------------------------

@pytest.mark.parametrize("entrada, salida, marcado", [
    (["X3", "X2", "X1", "X0"], ["X3", "X2", "X1", "X0"], False),
    (["X1", "X2", "X3", "X4"], ["X1", "X2", "X3", "X4"], False),
    (["X3", "X2", "X1", "X9"], ["X3", "X2", "X1", "X0"], True),     # medido: Toronto 2004
    (["X1", "X2", "X7", "X4"], ["X1", "X2", "X3", "X4"], True),
    (["X1", "X8", "X9", "X4"], ["X1", "X8", "X9", "X4"], True),     # dos fuera: no se corrige
    (["X0", "X0", "X2"], ["X0", "X0", "X2"], True),                 # repetido: no se corrige
    (["A", "B", "C"], ["A", "B", "C"], False),                      # sin números: nada
    (["X1", "Y2"], ["X1", "Y2"], False),                            # letras distintas: nada
])
def test_subindices_seguidos(entrada, salida, marcado):
    assert L._subindices_seguidos(entrada) == (salida, marcado)


def test_subindices_sin_pista_no_se_inventan():
    # «X1 X5»: 0…1 (X5→X0) o 1…2 (X5→X2); sin paso de serie, no se elige: se marca
    nuevos, marcado = L._subindices_seguidos(["X1", "X5"])
    assert marcado and nuevos == ["X1", "X5"]


# -- código Gray deducido y nombres con número ---------------------------------------------

GRAY4 = ["00", "01", "11", "10"]


@pytest.mark.parametrize("k", range(4))
@pytest.mark.parametrize("roto", [None, "1", "O1", "0"])
def test_completar_gray_deduce_el_unico_que_falta(k, roto):
    cods = {j: c for j, c in enumerate(GRAY4) if j != k}
    if roto is not None:
        cods[k] = roto                  # leído con otro largo o con una letra
    hecho = L._completar_gray(cods, 4)
    if roto is not None and len(roto) == 2:
        assert hecho is None            # «O1» tiene el largo bueno: no se toca aquí
    else:
        assert hecho == (k, GRAY4[k])


def test_completar_gray_no_inventa():
    assert L._completar_gray({0: "00", 1: "01"}, 4) is None              # faltan dos
    assert L._completar_gray({0: "00", 1: "00", 2: "11"}, 4) is None     # repetido
    assert L._completar_gray({0: "00", 1: "11", 3: "10"}, 4) is None     # no queda Gray
    assert L._completar_gray({0: "000", 1: "001"}, 8) is None            # solo 2 y 4
    assert L._completar_gray({0: "0"}, 2) == (1, "1")


@pytest.mark.parametrize("texto, nombres", [
    ("AB", ("A", "B")), ("X1X2", ("X1", "X2")), ("x3x4", ("X3", "X4")),
    ("A10", ("A10",)), ("C", ("C",)),
])
def test_nombres_de(texto, nombres):
    assert L._nombres_de(texto) == nombres


PASO, X0, Y0 = 60, 200, 200


def _tr(n, inicio):
    return [(inicio + PASO * i, inicio + PASO * (i + 1)) for i in range(n)]


def _e(t, x, y):
    return L.Etiqueta(t, x, y, x + 20, y + 20, 95)


def _mapa(cuerpo, cc=GRAY4, cf=GRAY4, ncols="X1X2", nfils="X3X4", conf=95):
    cols, fils = _tr(len(cc), X0), _tr(len(cf), Y0)
    et = [_e(c, (a + b) // 2 - 10, Y0 - 40) for (a, b), c in zip(cols, cc) if c is not None]
    et += [_e(c, X0 - 40, (a + b) // 2 - 10) for (a, b), c in zip(fils, cf) if c is not None]
    et += [_e(ncols, X0 + 5, Y0 - 90), _e(nfils, X0 - 100, Y0 + 5)]
    celdas = [[L.Celda(v, conf) for v in fila] for fila in cuerpo]
    return L.leer_karnaugh(celdas, cols, fils, et)


def _valores(lec):
    t = lec.tabla
    return {i: ("X" if i in t.dont_cares() else str(t.value(i))) for i in range(2 ** len(t.variables))}


def test_nombres_con_numero_en_un_mapa():
    cuerpo = [["1", "0", "0", "0"]] + [["0"] * 4 for _ in range(3)]
    lec = _mapa(cuerpo)
    assert lec.tabla is not None, lec.error
    assert set(lec.tabla.variables) == {"X1", "X2", "X3", "X4"}
    v = _valores(lec)
    assert [i for i, x in v.items() if x == "1"] == [0]


def test_mapa_con_un_codigo_sin_leer_lo_deduce_y_lo_marca():
    cuerpo = [[str((r * 4 + k) % 2) for k in range(4)] for r in range(4)]
    completo = _mapa(cuerpo)
    for leido in ("1", "O1", "l1"):          # algo leído en su sitio, pero no un código
        roto = _mapa(cuerpo, cc=["00", "01", leido, "10"])
        assert roto.tabla is not None, (leido, roto.error)
        assert _valores(roto) == _valores(completo)
        assert roto.dudosos and roto.revisar


def test_mapa_con_un_codigo_que_no_esta_escrito_falla():
    # donde no se leyó nada no se deduce: faltan códigos (fallo cerrado)
    cuerpo = [["0"] * 4 for _ in range(4)]
    assert _mapa(cuerpo, cc=["00", "01", None, "10"]).tabla is None


def test_mapa_con_dos_codigos_sin_leer_falla():
    cuerpo = [["0"] * 4 for _ in range(4)]
    assert _mapa(cuerpo, cc=["00", None, None, "10"]).tabla is None


# -- mapas que solo escriben los unos ------------------------------------------------------

def test_blancos_son_ceros_si_no_hay_ningun_cero_escrito():
    cuerpo = [["1", "1", "", ""], ["1", "", "", "X"], ["", "", "", ""], ["", "", "", "1"]]
    lec = _mapa(cuerpo)
    assert lec.tabla is not None, lec.error
    con_ceros = _mapa([[c or "0" for c in f] for f in cuerpo])
    assert _valores(lec) == _valores(con_ceros)
    assert lec.revisar and lec.avisos
    blancos = sum(1 for f in cuerpo for c in f if not c)
    assert len(lec.marcadas) >= blancos      # cada celda en blanco, marcada


def test_blanco_con_un_cero_escrito_falla_cerrado():
    cuerpo = [["1", "0", "", "1"]] + [["1"] * 4 for _ in range(3)]
    assert _mapa(cuerpo).tabla is None


def test_mapa_todo_en_blanco_o_solo_x_falla():
    assert _mapa([[""] * 4 for _ in range(4)]).tabla is None
    assert _mapa([["X", "", "", ""]] + [[""] * 4 for _ in range(3)]).tabla is None


# -- «⊕» por su forma ----------------------------------------------------------------------

def _lienzo(dibujar, lado=40):
    import cv2
    import numpy as np
    g = np.full((lado + 20, lado + 20), 255, np.uint8)
    dibujar(cv2, g, lado)
    return g


def _caja(g):
    import numpy as np

    from academic_core.infrastructure import vision as V
    ys, xs = np.nonzero(g < 128)
    return V.Caja(int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def _xor(cv2, g, n):
    c = 10 + n // 2
    cv2.circle(g, (c, c), n // 2, 0, 2)
    cv2.line(g, (c, 10), (c, 10 + n), 0, 2)
    cv2.line(g, (10, c), (10 + n, c), 0, 2)


def _o(cv2, g, n):
    cv2.circle(g, (10 + n // 2, 10 + n // 2), n // 2, 0, 2)


def _mas(cv2, g, n):
    c = 10 + n // 2
    cv2.line(g, (c, 10), (c, 10 + n), 0, 2)
    cv2.line(g, (10, c), (10 + n, c), 0, 2)


def _ocho(cv2, g, n):
    cv2.ellipse(g, (10 + n // 2, 10 + n // 4), (n // 3, n // 4), 0, 0, 360, 0, 2)
    cv2.ellipse(g, (10 + n // 2, 10 + 3 * n // 4), (n // 3, n // 4), 0, 0, 360, 0, 2)


def _disco(cv2, g, n):
    cv2.circle(g, (10 + n // 2, 10 + n // 2), n // 2, 0, -1)


def _circulo_y_raya(cv2, g, n):         # «Ø»: un hueco partido en dos, no en cuatro
    _o(cv2, g, n)
    cv2.line(g, (10 + n // 2, 10), (10 + n // 2, 10 + n), 0, 2)


@pytest.mark.parametrize("lado", [12, 20, 40])
def test_xor_por_su_forma(lado):
    from academic_core.infrastructure import vision as V
    g = _lienzo(_xor, lado)
    assert V.es_xor(g, _caja(g))


def _xor_abierto(cv2, g, n):            # el círculo roto en un cuadrante: 3 huecos, no 4
    c = 10 + n // 2
    cv2.ellipse(g, (c, c), (n // 2, n // 2), 0, 0, 290, 0, 2)
    cv2.line(g, (c, 10), (c, 10 + n), 0, 2)
    cv2.line(g, (10, c), (10 + n, c), 0, 2)


@pytest.mark.parametrize("dibujo", [_o, _mas, _ocho, _disco, _circulo_y_raya, _xor_abierto])
def test_lo_que_no_es_xor(dibujo):
    from academic_core.infrastructure import vision as V
    g = _lienzo(dibujo)
    assert not V.es_xor(g, _caja(g))


def test_xor_demasiado_pequeno_o_alargado_no():
    from academic_core.infrastructure import vision as V
    g = _lienzo(_xor, 5)
    assert not V.es_xor(g, _caja(g))
    import cv2
    g = _lienzo(_xor, 40)
    ancho = cv2.resize(g, None, fx=2.0, fy=1.0, interpolation=cv2.INTER_NEAREST)
    assert not V.es_xor(ancho, _caja(ancho))


# -- confirmar una lista de términos -------------------------------------------------------

def test_confirmar_lista_de_terminos():
    from academic_core.application import digital_lab
    from academic_core.application.digital_lectura_imagen import confirmar_expresion
    texto = "F(A,B,C) = Σm(0,2,5) + d(3,6)"
    c = confirmar_expresion(texto)
    assert c.texto == texto
    from academic_core.domain.digital.boolean import to_text
    assert digital_lab.comprobar(to_text(c.expr), "A'B'C' + A'BC' + AB'C").equivalentes


def test_confirmar_lista_de_terminos_fuera_de_rango_falla():
    from academic_core.application.digital_lectura_imagen import confirmar_expresion
    with pytest.raises(ValueError):
        confirmar_expresion("F(A,B) = Σm(0,9)")


def test_todas_las_listas_de_dos_variables_se_leen():
    # exhaustivo en su alcance finito: las 16 listas Σm de 2 variables
    for k in range(5):
        for lista in itertools.combinations(range(4), k):
            if not lista:
                continue
            lec = L.leer_terminos(_linea(f"F(A,B) = Σm({','.join(map(str, lista))})"))
            assert lec is not None and lec.error is None
            assert _unos(lec, ("A", "B")) == set(lista)


# -- reglas añadidas con el reservado 5 ------------------------------------------------------

def _texto_expr(texto):
    from academic_core.domain.digital.boolean import parse_expr
    return parse_expr(texto)


@pytest.mark.parametrize("texto, marcada", [
    ("(a + b*e + b'*c')*(a*b*c')'", True),     # medido: la «c» leída «e» (LSU EE 2720)
    ("a*o + a*b + b", True),                    # «o» una vez, «a» también sale
    ("A*B + C", False),                         # «C» una vez, nada que se le parezca
    ("C*E + C*E'", False),                      # las dos salen dos veces
    ("x*y + x*z + y*z", False),
])
def test_variable_suelta_parecida_a_otra(texto, marcada):
    assert bool(L._variables_sueltas([_texto_expr(texto)])) is marcada


def test_variable_suelta_marca_la_lectura_sin_cambiarla():
    lec = L.leer_expresion(_linea("(a+be+b'c')(abc')'"))
    assert lec.expr is not None and lec.revisar
    assert "e" in to_text_(lec.expr)


def to_text_(e):
    from academic_core.domain.digital.boolean import to_text
    return to_text(e)


def test_misma_letra_dos_veces_sobre_la_misma_tinta():
    gs = [L.Glifo("x", 0, 10, 30, 40, 94, 0), L.Glifo("X", 16, 0, 34, 50, 95, 0),
          L.Glifo("'", 40, 0, 48, 12, 90, 0), L.Glifo("y", 47, 10, 75, 50, 98, 0)]
    lec = L.leer_expresion(gs)
    assert lec.expr is not None and lec.texto.replace(" ", "") == "x'y" and lec.revisar
    # dos letras iguales **seguidas** (sin solaparse) no se tocan
    gs = [L.Glifo("x", 0, 10, 30, 40, 94, 0), L.Glifo("x", 32, 10, 62, 40, 95, 0)]
    assert L.leer_expresion(gs).texto.replace(" ", "") == "xx"


def _comps(cajas):
    return [L.Componente(*c) for c in cajas]


def test_primas_juntadas_por_el_ocr_se_ven_por_su_forma():
    # «(A′ + B′)»: el OCR mete la prima de B en la caja de la B y la última en la del «)»
    gs = [L.Glifo("(", 0, 13, 15, 58, 98, 0), L.Glifo("A", 26, 17, 54, 49, 98, 0),
          L.Glifo("'", 59, 13, 67, 27, 98, 0), L.Glifo("+", 82, 21, 110, 51, 99, 0),
          L.Glifo("B", 145, 13, 176, 49, 99, 0), L.Glifo(")", 180, 13, 206, 57, 90, 0)]
    comps = _comps([(0, 13, 15, 58), (26, 17, 54, 50), (59, 13, 67, 28), (82, 20, 112, 51),
                    (137, 17, 164, 50), (168, 13, 176, 28), (192, 13, 206, 58)])
    lec = L.leer_expresion(gs, comps)
    assert lec.expr is not None, lec.error
    assert lec.texto.replace(" ", "") == "(A'+B')" and lec.revisar


def test_un_trazo_que_no_es_una_prima_no_se_convierte():
    # un trozo alto (una «l» partida) no tiene la forma de una prima: sin emparejamiento
    gs = [L.Glifo("A", 26, 17, 54, 49, 98, 0), L.Glifo("B", 60, 13, 100, 49, 99, 0)]
    comps = _comps([(26, 17, 54, 50), (60, 17, 84, 50), (88, 13, 96, 50)])
    lec = L.leer_expresion(gs, comps)
    assert "'" not in lec.texto


def test_una_mota_arriba_no_es_una_prima():
    # regresión (GT ECE 2020 Sp14): una mota de 3 px en el borde de arriba, sobre la «B»
    gs = [L.Glifo("A", 26, 17, 54, 49, 98, 0), L.Glifo("B", 60, 13, 100, 49, 99, 0)]
    comps = _comps([(26, 17, 54, 50), (60, 17, 84, 50), (86, 0, 90, 3)])
    lec = L.leer_expresion(gs, comps)
    assert "'" not in lec.texto


def test_nombres_fuera_de_una_rejilla_con_la_cabecera_dentro():
    cc = cf = GRAY4
    rej = [[L.Celda("")] + [L.Celda(c) for c in cc]]
    rej += [[L.Celda(f)] + [L.Celda("1" if (r, k) == (0, 0) else "0") for k in range(4)]
            for r, f in enumerate(cf)]
    cols, fils = _tr(5, X0), _tr(5, Y0)
    et = [_e("c d", X0 + PASO * 2, Y0 - 40), _e("a b", X0 - 60, Y0 + PASO * 3)]
    lec = L.leer_karnaugh(rej, cols, fils, et)
    assert lec.tabla is not None, lec.error
    assert lec.columnas == ("C", "D") and lec.filas == ("A", "B") and lec.revisar
    # con dos candidatos a un lado no se elige: falla
    lec = L.leer_karnaugh(rej, cols, fils, et + [_e("xy", X0 + PASO * 3, Y0 - 40)])
    assert lec.tabla is None
    # con algo escrito en la esquina que no son nombres, tampoco
    rej[0][0] = L.Celda("g")
    assert L.leer_karnaugh(rej, cols, fils, et).tabla is None


def test_mapa_sin_numeros_supone_el_orden_gray_habitual():
    cuerpo = [["0", "1", "0", "0"], ["1", "1", "0", "1"], ["1", "0", "0", "1"], ["0", "1", "1", "0"]]
    cols, fils = _tr(4, X0), _tr(4, Y0)
    et = [_e("zw", X0 + 10, Y0 - 70), _e("xy", X0 - 50, Y0 - 30)]
    lec = L.leer_karnaugh([[L.Celda(v) for v in f] for f in cuerpo], cols, fils, et)
    assert lec.tabla is not None, lec.error
    assert lec.codigos_columnas == tuple(GRAY4) and lec.revisar and lec.avisos
    con = _mapa(cuerpo, ncols="ZW", nfils="XY")
    assert _valores(lec) == _valores(con)
    # el nombre de las filas junto a las filas (no en la esquina) no vale: falla
    et2 = [_e("zw", X0 + 10, Y0 - 70), _e("xy", X0 - 50, Y0 + PASO)]
    assert L.leer_karnaugh([[L.Celda(v) for v in f] for f in cuerpo], cols, fils, et2).tabla is None
