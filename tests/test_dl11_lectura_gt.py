"""DL-11: piezas del lector añadidas al ajustarlo con los exámenes de Georgia Tech ECE 2020
(``test_dl11_validacion_oficial_gt.py``), probadas aquí por separado con casos sintéticos,
contraejemplos y mutaciones (lo que **no** debe cambiar la lectura o debe hacerla fallar).

- dominio (sin OCR): punto medio «·» del AND, emparejamiento símbolos ↔ glifos, subíndices
  del nombre y en la expresión, símbolos de una línea para leer uno a uno, mapas rotulados
  con llaves ``B``/``B'``;
- visión (OpenCV, sin Tesseract): barras pegadas a la letra, «+» por su forma;
- aplicación: tablas sin marco exterior y tiras de las llaves de un mapa.

Lo que esto NO demuestra: que el lector acierte con otras tipografías; solo fija el
comportamiento de cada regla en los casos dibujados aquí.
"""

from __future__ import annotations

import pytest

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital.boolean import to_text

T, H = 50, 30          # techo y alto de las letras


def _g(t, x0, x1, y0=T, y1=T + H):
    return L.Glifo(t, x0, y0, x1, y1, 95, 0)


def _c(x0, x1, y0=T, y1=T + H):
    return L.Componente(x0, y0, x1, y1)


def _equivale(e, texto):
    from academic_core.application import digital_lab
    return digital_lab.comprobar(to_text(e), texto).equivalentes


# -- punto medio «·» ---------------------------------------------------------------------------

def test_punto_medio_por_su_forma_y_altura():
    letras = [(0, T, 14, T + H), (40, T, 54, T + H)]
    punto = (22, T + 12, 28, T + 18)                         # cuadrado, a media altura
    assert L._puntos_medios([letras[0], punto, letras[1]]) == {1}
    # contraejemplos: abajo (un punto final o una coma), grande, alargado, arriba
    for otro in [(22, T + 25, 28, T + 31), (18, T + 5, 34, T + 21), (18, T + 13, 34, T + 16),
                 (22, T - 2, 28, T + 4)]:
        assert L._puntos_medios([letras[0], otro, letras[1]]) == set(), otro
    assert L._puntos_medios([letras[0], punto]) == set()          # menos de 3 símbolos


def test_punto_que_el_ocr_no_leyo_es_un_and():
    gs = [_g("F", 0, 14), _g("=", 30, 44, T + 8, T + 20), _g("A", 60, 74), _g("B", 100, 114)]
    comps = [_c(0, 14), _c(30, 44, T + 8, T + 11), _c(30, 44, T + 17, T + 20), _c(60, 74),
             _c(82, 88, T + 12, T + 18), _c(100, 114)]
    lec = L.leer_expresion(gs, comps)
    assert lec.expr is not None and _equivale(lec.expr, "A*B"), lec
    assert any("·" in str(c) for c in lec.cambios), lec.cambios   # el «*» añadido se dice
    # mutación: el «punto» abajo ya no es un AND: no se añade nada y, como los símbolos no
    # cuadran con el OCR, la lectura sale para revisar
    comps[4] = _c(82, 88, T + 25, T + 31)
    lec = L.leer_expresion(gs, comps)
    assert lec.revisar and not lec.cambios, lec


# -- emparejamiento símbolos ↔ glifos -----------------------------------------------------------

def test_alinear_funde_los_trozos_de_una_letra_y_rechaza_lo_que_sobra():
    gs = [_g("u", 0, 20), _g("+", 30, 44), _g("B", 50, 64)]
    cols = [(0, T, 9, T + H), (10, T, 20, T + H), (30, T, 44, T + H), (50, T, 64, T + H)]
    out = L._alinear(gs, cols, set())
    assert out is not None
    _gs, textos, cajas = out
    assert textos == ["u", "+", "B"] and cajas[0] == (0, T, 20, T + H)
    # un resto de barra leído «-» encima de otro símbolo se descarta…
    gs2 = gs + [_g("-", 52, 60)]
    assert L._alinear(gs2, cols, set()) is not None
    # …pero no una letra ni una coma de más (contraejemplo medido en 6.004: «Gn+1,»)
    for sobra in ("C", ","):
        assert L._alinear(gs + [_g(sobra, 52, 60)], cols, set()) is None, sobra
    # un símbolo que no cae en ningún glifo y no es un punto: no encaja
    assert L._alinear(gs, cols + [(80, T, 94, T + H)], set()) is None


# -- subíndices ---------------------------------------------------------------------------------

def _linea(nombre, cuerpo):
    """Glifos y componentes de «nombre = cuerpo»; un carácter en minúscula precedido de «_»
    se dibuja como subíndice (pequeño y por debajo de la línea base)."""
    gs, comps = [], []
    x = 0
    sub = False
    for ch in list(nombre) + ["="] + list(cuerpo):
        if ch == "_":
            sub = True
            continue
        if ch == "=":
            gs.append(_g("=", x, x + 14, T + 8, T + 20))
            comps += [_c(x, x + 14, T + 8, T + 11), _c(x, x + 14, T + 17, T + 20)]
        elif sub:
            y0, y1 = T + 16, T + H + 6
            gs.append(_g(ch.upper() if ch.isalpha() else ch, x, x + 10, y0, y1))
            comps.append(_c(x, x + 10, y0, y1))
            sub = False
        elif ch in "(),":
            y0, y1 = (T + 24, T + H + 6) if ch == "," else (T - 4, T + H + 4)
            gs.append(_g(ch, x, x + 6, y0, y1))
            comps.append(_c(x, x + 6, y0, y1))
        elif ch == "+":
            gs.append(_g("+", x, x + 14, T + 8, T + 22))
            comps.append(_c(x, x + 14, T + 8, T + 22))
        else:
            gs.append(_g(ch, x, x + 14))
            comps.append(_c(x, x + 14))
        x += 20
    return gs, comps


def test_subindice_del_nombre():
    lec = L.leer_expresion(*_linea("Out_x", "A+B"))
    assert lec.nombre == "Out_X" and _equivale(lec.expr, "A+B"), lec
    lec = L.leer_expresion(*_linea("Y_a_1", "A+B"))
    assert lec.nombre == "Y_A1", lec


def test_las_comas_del_nombre_no_son_subindices():
    """Regresión (6.004, «F(A,B,C,D) = …»): la coma baja de la línea base como un subíndice."""
    lec = L.leer_expresion(*_linea("F(A,B,C)", "A+B"))
    assert lec.nombre == "F(A,B,C)" and lec.expr is not None, lec


def test_subindice_en_la_expresion_falla_cerrado():
    lec = L.leer_expresion(*_linea("G", "G_n+A"))
    assert lec.expr is None and lec.error is not None, lec
    # mutación: la misma letra sobre la línea base ya no es un subíndice
    lec = L.leer_expresion(*_linea("G", "GN+A"))
    assert lec.expr is not None


# -- símbolos de una línea (lectura uno a uno) ---------------------------------------------------

def test_simbolos_de_linea():
    comps = [_c(0, 14), _c(30, 44, T + 8, T + 11), _c(30, 44, T + 17, T + 20), _c(60, 74),
             _c(82, 88, T + 12, T + 18), _c(100, 114), _c(96, 118, T - 6, T - 4)]
    out = L.simbolos_de_linea(comps)
    assert [f for _caja, f in out] == [None, "=", None, "·", None]   # la barra no es símbolo
    # contraejemplo: dos trazos de anchos muy distintos no son un «=»
    comps[1] = _c(30, 34, T + 8, T + 11)
    assert [f for _caja, f in L.simbolos_de_linea(comps)][1] is None


# -- mapas con llaves B / B' --------------------------------------------------------------------

def _e(t, x0, x1, y0=0, y1=10):
    return L.Etiqueta(t, x0, y0, x1, y1)


def test_llaves_con_y_sin_barra():
    tramos = [(0, 40), (40, 80), (80, 120), (120, 160)]
    # «B̄» sobre la primera mitad y «B» sobre la segunda; «D̄ D D̄» debajo
    et = [_e("B'", 30, 50), _e("B", 110, 130), _e("D'", 15, 25), _e("D", 75, 85),
          _e("D'", 135, 145)]
    assert L._por_llaves(et, tramos, "x") == (("B", "D"), ("00", "01", "11", "10"))
    # mutaciones: «B» y «B̄» sobre las mismas celdas, o una variable de menos
    assert isinstance(L._por_llaves(et[:1] + [_e("B", 30, 50)] + et[2:], tramos, "x"), str)
    assert isinstance(L._por_llaves(et[:2], tramos, "x"), str)
    # «D̄» que no cubre lo que no cubre «D»: no cuadra
    assert isinstance(L._por_llaves(et[:2] + [_e("D'", 15, 25), _e("D", 75, 85),
                                              _e("D'", 95, 105)], tramos, "x"), str)


# -- visión: barras pegadas y «+» ----------------------------------------------------------------

@pytest.fixture(scope="module")
def np():
    pytest.importorskip("cv2")
    return pytest.importorskip("numpy")


def _letra(img, x0, y0=20, ancho=14, alto=30):
    img[y0:y0 + alto, x0:x0 + 3] = 1               # palo
    img[y0 + alto - 3:y0 + alto, x0:x0 + ancho] = 1   # pie: una «L»


def test_barra_pegada_a_la_letra(np):
    from academic_core.infrastructure import vision as V
    img = np.zeros((70, 120), np.uint8)
    for x in (10, 40, 70):
        _letra(img, x)
    img[14:17, 66:90] = 1                 # barra sobre la tercera letra…
    img[17:20, 70:73] = 1                 # …unida al palo
    assert len(V.componentes(img)) == 3
    cajas = V.componentes_con_barras_pegadas(img)
    assert len(cajas) == 4
    assert any(c.alto <= 3 and c.ancho >= 20 for c in cajas)


def test_el_palo_de_arriba_de_una_e_no_es_una_barra(np):
    """Contraejemplo: el trazo de arriba de una «E»/«T» está en el techo de las letras."""
    from academic_core.infrastructure import vision as V
    img = np.zeros((70, 120), np.uint8)
    for x in (10, 40):
        _letra(img, x)
    img[20:50, 70:73] = 1
    img[20:23, 66:90] = 1                 # una «T»: el trazo no sube por encima del techo
    assert len(V.componentes_con_barras_pegadas(img)) == len(V.componentes(img)) == 3


def test_mas_por_su_forma(np):
    from academic_core.infrastructure import vision as V
    gris = np.full((40, 40), 255, np.uint8)
    gris[19:22, 8:32] = 0
    gris[8:32, 19:22] = 0
    assert V.es_mas(gris, V.Caja(6, 6, 34, 34))
    lleno = np.full((40, 40), 255, np.uint8)
    lleno[8:32, 8:32] = 0                 # un bloque: demasiada tinta
    assert not V.es_mas(lleno, V.Caja(6, 6, 34, 34))
    aspa = np.full((40, 40), 255, np.uint8)
    for k in range(24):                   # una «x»: sin fila ni columna central llena
        aspa[8 + k, 8 + k] = aspa[8 + k, 31 - k] = 0
    assert not V.es_mas(aspa, V.Caja(6, 6, 34, 34))
    assert not V.es_mas(gris, V.Caja(6, 6, 34, 10))   # muy alargado


# -- aplicación: tablas sin marco y tiras de las llaves ------------------------------------------

def test_tiras_de_las_llaves_fuera(np):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.infrastructure import vision as V
    celdas = [[V.Caja(10 + 40 * k, 30 + 30 * f, 48 + 40 * k, 58 + 30 * f) for k in range(4)]
              for f in range(4)]
    tira = [V.Caja(10 + 80 * k, 15, 88 + 80 * k, 25) for k in range(2)] + [None, None]
    out = LI._sin_tiras([tira] + celdas)
    assert out == celdas
    assert LI._sin_tiras(celdas) == celdas          # sin tiras, la misma


def test_tabla_sin_marco_exterior(np):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.infrastructure import vision as V
    gris = np.full((200, 200), 255, np.uint8)
    # rejilla 4×3 de 40×30 que empieza en (20, 20); solo se cierran las 2×1 de dentro
    for f in range(4):
        for k in range(3):
            x, y = 20 + 40 * k, 20 + 30 * f
            gris[y + 10:y + 20, x + 15:x + 25] = 0    # un «carácter» en cada celda
    for y in (50, 80, 110):
        gris[y, 20:140] = 0
    for x in (60, 100):
        gris[20:140, x] = 0
    dentro = [[V.Caja(61, 51, 100, 80)], [V.Caja(61, 81, 100, 110)]]
    out = LI._extender_tabla(gris, dentro)
    assert len(out) == 4 and len(out[0]) == 3, out
    # mutación: sin tinta fuera de la rejilla cerrada, nada que añadir
    vacia = np.full((200, 200), 255, np.uint8)
    vacia[60:70, 76:86] = 0
    vacia[90:100, 76:86] = 0
    assert LI._extender_tabla(vacia, dentro) == dentro


# -- piezas añadidas al ajustar con el reservado 3 (Fa12, Fa18, Toronto 2007) --------------------

def _producto(v_col, v_fil, valores):
    """Mapa 4×4 con un producto por columna y por fila (``C'D' C'D CD CD'``) y su lectura."""
    gray = ("00", "01", "11", "10")
    tramos = [(100 + 40 * k, 140 + 40 * k) for k in range(4)]

    def rot(vs, cod):
        return "".join(v + ("" if b == "1" else "'") for v, b in zip(vs, cod))
    et = [_e(rot(v_col, c), a + 5, b - 5, 70, 80) for (a, b), c in zip(tramos, gray)]
    et += [L.Etiqueta(rot(v_fil, c), 40, a + 12, 80, a + 28) for (a, _b), c in zip(tramos, gray)]
    celdas = [[L.Celda(valores(f + c), 95) for c in gray] for f in gray]
    return L.leer_karnaugh(celdas, tramos, tramos, et)


def test_mapa_con_un_producto_por_celda():
    # F = 1 en las celdas con A=1 o D=0 (la función no importa: se compara con la oráculo)
    lec = _producto("CD", "AB", lambda bits: "1" if bits[0] == "1" or bits[3] == "0" else "0")
    assert lec.tabla is not None, lec.error
    from academic_core.application import digital_lab
    from academic_core.application import digital_lectura_imagen as LI
    assert digital_lab.comprobar(LI.texto_karnaugh(lec.tabla), "A + D'").equivalentes


def test_productos_que_no_cuadran_fallan_cerrado():
    tramos = [(0, 40), (40, 80), (80, 120), (120, 160)]
    bien = [_e("C'D'", 5, 35), _e("C'D", 45, 75), _e("CD", 85, 115), _e("CD'", 125, 155)]
    assert L._por_productos(bien, tramos, "x") == (("C", "D"), ("00", "01", "11", "10"))
    # mutaciones: falta una celda; dos rótulos en la misma; variables en otro orden; una
    # variable repetida; un rótulo que pisa dos celdas
    for mal in (bien[:3], bien[:3] + [_e("CD", 90, 110)],
                bien[:3] + [_e("D'C", 125, 155)], bien[:3] + [_e("CC'", 125, 155)],
                bien[:2] + [_e("CD", 70, 90), bien[3]]):
        assert isinstance(L._por_productos(mal, tramos, "x"), str), mal


def test_alinear_parte_una_columna_con_dos_letras():
    """«ĀC» de Fa12: dos letras del OCR dentro de una sola columna de tinta."""
    gs = [_g("A", 0, 14), _g("C", 12, 26), _g("+", 34, 48)]
    cols = [(0, T, 26, T + H), (34, T, 48, T + H)]
    out = L._alinear(gs, cols, set())
    assert out is not None
    _gs, textos, cajas = out
    assert textos == ["A", "C", "+"] and cajas[0] == (0, T, 12, T + H) and cajas[1][0] == 12
    # contraejemplo: una sola letra en la columna no la parte
    out = L._alinear([_g("A", 0, 26), gs[2]], cols, set())
    assert out is not None and out[1] == ["A", "+"]
    # mutación: la segunda letra metida dentro de la primera no parte la columna (una
    # astilla de 2 px no es una letra) y el glifo de más no encaja
    assert L._alinear([_g("A", 0, 26), _g("C", 2, 20), gs[2]], cols, set()) is None


def test_alinear_conserva_la_coma_pegada():
    """«A,» de Fa12: la coma comparte columna de tinta con la letra y no se pierde."""
    gs = [_g("A", 0, 14), _g(",", 14, 22, T + 24, T + H + 4), _g("B", 30, 44)]
    cols = [(0, T, 19, T + H + 4), (30, T, 44, T + H)]     # la coma asoma por la derecha
    out = L._alinear(gs, cols, set())
    assert out is not None and out[1] == ["A", ",", "B"], out
    # contraejemplos: una coma sin tinta debajo (fuera de toda columna), o metida entera
    # dentro de la columna de una letra (un glifo de más), no encajan
    for x0, x1 in ((22, 26), (2, 10)):
        gs[1] = _g(",", x0, x1, T + 24, T + H + 4)
        assert L._alinear(gs, cols, set()) is None, (x0, x1)


def test_nombre_con_espacio_tras_la_coma():
    gs, comps = _linea("F(A,B)", "A+B")
    gs = [L.Glifo(" " + g.texto if g.texto == "B" and i < 6 else g.texto, g.x0, g.y0, g.x1, g.y1,
                  g.confianza, g.palabra) for i, g in enumerate(gs)]
    lec = L.leer_expresion(gs, comps)
    assert lec.nombre == "F(A,B)" and lec.expr is not None, lec


def test_letra_de_22_px_es_pequena_y_un_inversor_de_28_no(np):
    from academic_core.infrastructure import vision_esquema as VE
    b = np.zeros((80, 120), np.uint8)
    b[10:32, 10:12] = 1                  # una letra de 22 px de alto, trazo 2
    b[10:12, 10:24] = 1
    b[40:68, 60:88] = 1                  # un bloque de 28 px (lo que mide un inversor)
    _lab, peq = VE._pequenas(b, 2)
    altos = sorted(c.y1 - c.y0 for _k, c in peq)
    assert altos == [22], altos


def test_punto_bajo_entre_operandos():
    # medido: ETH 2019, el «·» entre paréntesis tiene el centro al ~91 % del alto
    # (la cota estricta del 80 % lo descarta) y el fondo apoyado en la base
    letras = [(0, T, 14, T + H), (40, T, 54, T + H)]
    bajo = (22, T + 22, 28, T + 28)
    assert L._puntos_medios([letras[0], bajo, letras[1]]) == set()
    assert L._puntos_medios([letras[0], bajo, letras[1]], entre_operandos=True) == {1}
    # contraejemplos: por debajo de la base (una coma) y sin operando detrás (un punto final)
    for otro, cols in [((22, T + 25, 28, T + 31), [letras[0], (22, T + 25, 28, T + 31), letras[1]]),
                       ((22, T + 22, 28, T + 28), [letras[0], letras[1], (22, T + 22, 28, T + 28)])]:
        assert L._puntos_medios(cols, entre_operandos=True) == set(), otro
