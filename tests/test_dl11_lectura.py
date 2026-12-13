"""DL-11: la lectura del dominio (``domain/digital/lectura.py``), sin OCR ni imágenes.

Oráculo independiente para las barras: una maquetación propia de esta prueba dibuja una
expresión al azar como la imprimiría un libro (un glifo por carácter y una **barra** sobre
cada operando negado, apiladas según el anidamiento) y escribe aparte la misma expresión con
la notación ``'`` del lector de texto. La lectura de las barras tiene que dar **el mismo
árbol** que ``parse_expr`` sobre ese texto: dos caminos distintos (geometría de barras frente
al lector de texto) para la misma expresión.

Además: cada camino que falla cerrado (barra que tapa media letra, barras que se cruzan,
barra sobre caracteres no seguidos, número de símbolos que no cuadra), la normalización de
signos, la regla del asterisco, las cadenas ``F = X = Y`` y las tablas (con y sin rejilla).
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital.boolean import And, Not, Or, Var, parse_expr

# -- maquetación de la prueba ------------------------------------------------------------------

ANCHO, PASO = 14, 20          # ancho de un carácter y distancia entre caracteres
TECHO = 50                    # borde superior de las letras


def _al_azar(rng: random.Random, prof: int):
    if prof == 0 or rng.random() < 0.3:
        e = Var(rng.choice("ABCD"))
    else:
        tipo = rng.choice((And, Or))
        e = tipo(*(_al_azar(rng, prof - 1) for _ in range(rng.choice((2, 2, 3)))))
    if rng.random() < 0.4:
        e = Not(e)
        if rng.random() < 0.15:
            e = Not(e)                    # doble barra
    return e


def _maqueta(e):
    """(caracteres, barras [(i0, i1, nivel)], texto con «'»)."""
    chars: list[str] = []
    barras: list[tuple[int, int, int]] = []

    def nivel(i0, i1):
        return 1 + max((n for a, b, n in barras if i0 <= a and b <= i1), default=0)

    def emitir(x, padre):
        if isinstance(x, Var):
            chars.append(x.name)
            return x.name
        if isinstance(x, Not):
            i0 = len(chars)
            t = emitir(x.arg, Not)
            i1 = len(chars) - 1
            barras.append((i0, i1, nivel(i0, i1)))
            return f"{t}'" if isinstance(x.arg, Var) else f"({t})'"
        op = "*" if isinstance(x, And) else "+"
        parentesis = padre is And and isinstance(x, Or)
        if parentesis:
            chars.append("(")
        partes = []
        for k, a in enumerate(x.args):
            if k:
                chars.append(op)
            partes.append(emitir(a, type(x)))
        if parentesis:
            chars.append(")")
        t = op.join(partes)
        return f"({t})" if parentesis else t

    texto = emitir(e, None)
    return chars, barras, texto


def _geometria(chars, barras):
    glifos, comps = [], []
    for i, c in enumerate(chars):
        x0 = PASO * i
        if c in "()":
            y0, y1 = TECHO - 5, TECHO + 35
        elif c == "*":
            y0, y1 = TECHO + 2, TECHO + 12
        elif c in "+":
            y0, y1 = TECHO + 8, TECHO + 22
        else:
            y0, y1 = TECHO, TECHO + 30
        glifos.append(L.Glifo(c, x0, y0, x0 + ANCHO, y1, 95, 0))
        comps.append(L.Componente(x0, y0, x0 + ANCHO, y1))
    for i0, i1, n in barras:
        y1 = TECHO - 4 - 6 * (n - 1)
        comps.append(L.Componente(PASO * i0, y1 - 2, PASO * i1 + ANCHO, y1))
    return glifos, comps


@pytest.mark.parametrize("semilla", range(300))
def test_barras_frente_al_lector_de_texto(semilla):
    rng = random.Random(semilla)
    e = _al_azar(rng, rng.choice((1, 2, 3)))
    chars, barras, texto = _maqueta(e)
    glifos, comps = _geometria(chars, barras)
    lec = L.leer_expresion(glifos, comps)
    assert lec.error is None, (texto, lec.error)
    assert lec.barras == len(barras)
    assert lec.expr == parse_expr(texto), (texto, lec.texto)
    assert not lec.revisar


def test_la_maqueta_cubre_lo_que_importa():
    """Que la muestra al azar tenga barras anidadas, barras largas y dobles."""
    anid = largas = dobles = 0
    for s in range(300):
        rng = random.Random(s)
        _c, barras, _t = _maqueta(_al_azar(rng, rng.choice((1, 2, 3))))
        anid += any(n > 1 for *_r, n in barras)
        largas += any(b > a for a, b, _n in barras)
        dobles += any((a, b) == (c, d) and n != m for a, b, n in barras for c, d, m in barras)
    assert anid >= 30 and largas >= 60 and dobles >= 5, (anid, largas, dobles)


# -- caminos que fallan cerrado ----------------------------------------------------------------

def _linea(texto: str, barras=(), palabra=None):
    glifos, comps = _geometria(list(texto), [])
    if palabra:
        glifos = [L.Glifo(g.texto, g.x0, g.y0, g.x1, g.y1, g.confianza, palabra[i])
                  for i, g in enumerate(glifos)]
    for x0, x1 in barras:
        comps.append(L.Componente(x0, TECHO - 6, x1, TECHO - 4))
    return glifos, comps


def test_barra_que_tapa_media_letra_no_da_lectura():
    g, c = _linea("A*B", barras=[(0 + 7, 14 + 7)])          # tapa la mitad de «A»
    lec = L.leer_expresion(g, c)
    assert lec.expr is None and "parte" in lec.error and lec.revisar


def test_barras_que_se_cruzan_no_dan_lectura():
    g, c = _linea("A*B*C")
    c += [L.Componente(0, TECHO - 6, 2 * PASO + ANCHO, TECHO - 4),
          L.Componente(2 * PASO, TECHO - 12, 4 * PASO + ANCHO, TECHO - 10)]
    assert "cruzan" in L.leer_expresion(g, c).error


def test_las_posiciones_salen_de_la_tinta_y_no_de_las_cajas_del_ocr():
    # El OCR coloca el «*» muy a la derecha; con los componentes medidos, cada glifo toma
    # su columna de tinta en el orden de lectura, así que la barra (sobre las dos primeras
    # columnas) cae sobre «A*»: «(A*)'B» no es una expresión y no se da lectura.
    # (La comprobación «la barra cubre caracteres no seguidos» queda de defensa: con las
    # columnas ordenadas en x no se puede alcanzar; su mutante es equivalente.)
    g, c = _linea("A*B")
    g = [g[0], L.Glifo("*", 200, TECHO + 2, 214, TECHO + 12), g[2]]
    c = [L.Componente(x.x0, x.y0, x.x1, x.y1) for x in g]
    c.append(L.Componente(0, TECHO - 6, 2 * PASO + ANCHO, TECHO - 4))
    lec = L.leer_expresion(g, c)
    assert lec.expr is None and lec.error


def test_simbolos_que_no_cuadran():
    g, c = _linea("A*B", barras=[(0, 14)])
    lec = L.leer_expresion(g[:2], c)                 # el OCR «perdió» un carácter
    assert lec.expr is None and "situar" in lec.error
    g, c = _linea("A*B")
    lec = L.leer_expresion(g + [L.Glifo("C", 100, TECHO, 114, TECHO + 30)], c)
    assert lec.expr is not None and lec.revisar and "símbolos" in lec.avisos[0]


def test_raya_que_no_cubre_nada_se_ignora_y_el_igual_no_es_barra():
    g, c = _linea("F=A*B")
    c.append(L.Componente(300, TECHO - 6, 314, TECHO - 4))       # raya suelta
    lec = L.leer_expresion(g, c)
    assert lec.barras == 0 and lec.nombre == "F" and lec.expr == parse_expr("A*B")
    # el «=» de verdad son dos trazos a media altura: no son barras
    g, c = _linea("FxA")
    g[1] = L.Glifo("=", PASO, TECHO + 8, PASO + ANCHO, TECHO + 20)
    c[1:2] = [L.Componente(PASO, TECHO + 8, PASO + ANCHO, TECHO + 11),
              L.Componente(PASO, TECHO + 17, PASO + ANCHO, TECHO + 20)]
    lec = L.leer_expresion(g, c)
    assert lec.barras == 0 and lec.expr == parse_expr("A") and lec.nombre == "F"


def test_signos_normalizados_y_caracteres_raros():
    g, c = _linea("A·B’")
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("A*B'") and len(lec.cambios) == 2
    lec = L.leer_expresion(*_linea("A#B"))
    assert lec.expr is None and "«#»" in lec.error
    lec = L.leer_expresion([L.Glifo("AB", 0, 0, 10, 10)], ())
    assert lec.expr is None
    assert L.leer_expresion([], ()).error


def test_asterisco_leido_como_mayuscula():
    g, c = _linea("A*B")
    g[1] = L.Glifo("Y", g[1].x0, g[1].y0, g[1].x1, g[1].y1, 90.0)   # caja de «*»: pequeña y alta
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("A*B") and lec.revisar and "«Y»" in lec.cambios[0]
    # pequeña y **baja**: no se cambia, pero queda dudosa
    g, c = _linea("A+B")
    g[1] = L.Glifo("Y", g[1].x0, TECHO + 18, g[1].x1, TECHO + 30)
    c[1] = L.Componente(g[1].x0, TECHO + 18, g[1].x1, TECHO + 30)
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("AYB") and lec.dudosos and not lec.cambios


def test_confianza_baja_marca_dudoso():
    g, c = _linea("A+B")
    g[2] = L.Glifo("B", g[2].x0, g[2].y0, g[2].x1, g[2].y1, 40.0)
    lec = L.leer_expresion(g, c)
    assert lec.expr is not None and lec.revisar and "40" in lec.dudosos[0]
    assert lec.confianza == 40.0


def test_cadenas_y_nombres():
    lec = L.leer_expresion(*_linea("F=A+A*B=A"))
    assert lec.nombre == "F" and len(lec.igualdades) == 2 and not lec.avisos
    lec = L.leer_expresion(*_linea("F=A+B=A"))
    assert lec.revisar and "tramo 2" in lec.avisos[0]
    lec = L.leer_expresion(*_linea("F(A,B)=A*C"))
    assert lec.nombre == "F(A,B)" and "C" in lec.avisos[0]
    lec = L.leer_expresion(*_linea("A+B"))
    assert lec.nombre is None and lec.expr == parse_expr("A+B")
    assert "lado" in L.leer_expresion(*_linea("F==A")).error or \
        L.leer_expresion(*_linea("F==A")).expr is None
    lec = L.leer_expresion(*_linea("F=A+"))
    assert lec.expr is None and lec.error
    lec = L.leer_expresion(*_linea("A B", palabra=[0, 1, 2]))
    assert lec.texto == "A B" or lec.texto.replace(" ", "") == "AB"


# -- tablas ----------------------------------------------------------------------------------

def _celdas(filas):
    return [[L.Celda(x) for x in f] for f in filas]


def test_tabla_en_cualquier_orden_e_indiferentes():
    filas = [["A", "B", "F", "G"], ["1", "1", "1", "X"], ["0", "0", "0", "-"],
             ["1", "0", "1", "0"], ["0", "1", "0", "1"]]
    lec = L.leer_tabla(_celdas(filas))
    t = lec.tabla
    assert lec.error is None and t.variables == ("A", "B") and t.outputs == ("F", "G")
    assert t.ones == (0b1100, 0b0010) and t.dont_care == (0, 0b1001)
    assert lec.orden == (3, 0, 2, 1) and not lec.revisar


@pytest.mark.parametrize("filas, motivo", [
    ([["A", "F"], ["0", "1"]], "cabecera y al menos dos"),
    ([["A", "F"], ["0", "1"], ["1"]], "mismo número"),
    ([["A", "1F"], ["0", "1"], ["1", "0"]], "nombre de señal"),
    ([["A", "A"], ["0", "1"], ["1", "0"]], "repite"),
    ([["A", "B", "F"], ["0", "0", "1"], ["0", "1", "1"], ["1", "0", "0"]], "2^k"),
    ([["A", "F"], ["0", "1"], ["0", "0"]], "repetidas"),
    ([["A", "F"], ["0", "1"], ["X", "0"]], "entrada"),
    ([["A", "F"], ["0", "1"], ["1", ""]], "vacía"),
    ([["A", "F"], ["0", "1"], ["1", "7"]], "no es 0, 1 ni X"),
])
def test_tabla_que_no_se_lee(filas, motivo):
    lec = L.leer_tabla(_celdas(filas))
    assert lec.tabla is None and motivo in lec.error, lec.error


def test_tabla_confusiones_topologia_y_celdas_sin_leer():
    filas = [[L.Celda("A"), L.Celda("F")],
             [L.Celda("O"), L.Celda("l")],                      # O → 0, l → 1 (dudosos)
             [L.Celda("1", 95.0, (0,)), L.Celda("0", 95.0, (0,))]]  # un «0» sin hueco
    lec = L.leer_tabla(filas)
    assert lec.tabla.ones == (0b01,) and lec.revisar
    assert len(lec.cambios) == 2 and any("forma" in d for d in lec.dudosos)
    filas[2][1] = L.Celda("", 0.0)                              # tinta sin leer
    assert "no se ha podido leer" in L.leer_tabla(filas).error


def test_tabla_de_texto_con_separadores():
    def f(t, x, ag=None):
        return L.Ficha(t, x, x + 14, 95.0, ag)
    filas = [[f("A", 0), f("B", 40), f("|", 80), f("F", 120)],
             [f("|", 80)],                                      # la fila «====|===»
             [f("0", 0), f("0", 40), f("1", 81), f("1", 120)],  # «|» leído como «1»
             [f("0", 0), f("1", 40), f("|", 80), f("0", 120)],
             [f("1", 0), f("0", 40), f("|", 80), f("0", 120)],
             [f("1", 0), f("1", 40), f("1", 120)]]              # «|» sin leer: no estorba
    lec = L.leer_tabla_texto(filas)
    assert lec.error is None and lec.tabla.ones == (0b1001,)
    assert lec.entradas == ("A", "B") and lec.salidas == ("F",)
    malas = [filas[0], [f("0", 0), f("0", 40), f("1", 200)], filas[3]]
    assert "ninguna columna" in L.leer_tabla_texto(malas).error
    malas = [filas[0], [f("0", 0), f("0", 10), f("1", 120)], filas[3]]
    assert "dos cosas" in L.leer_tabla_texto(malas).error
    assert L.leer_tabla_texto([[f("A", 0)], [f("0", 0)], [f("1", 0)]]).error


# -- cotejo de lecturas de varios modos del OCR --------------------------------------------------

def _lec(texto):
    return L.leer_expresion([L.Glifo(c, 20 * i, 50, 20 * i + 14, 80)
                             for i, c in enumerate(texto)])


def test_elegir_lectura_solo_sin_aviso_si_todas_coinciden():
    a, b = _lec("A+B"), _lec("A+B")
    assert L.elegir_lectura([a, b]) is a and not a.revisar
    # distintas (aunque sean equivalentes): la mejor, con aviso
    r = L.elegir_lectura([_lec("A+B"), _lec("B+A")])
    assert r.expr == parse_expr("A+B") and r.revisar and "no coinciden" in r.avisos[-1]
    r = L.elegir_lectura([_lec("A+B"), _lec("A+H")])
    assert r.revisar and "«A+H»" in r.avisos[-1]
    # una falla y otra no: se propone la que se leyó, pero marcada
    falla = _lec("A+¥")
    assert falla.expr is None
    r = L.elegir_lectura([falla, _lec("A+B")])
    assert r.expr == parse_expr("A+B") and r.revisar and "solo una" in r.avisos[-1]
    # ninguna se lee: el error de la mejor (la primera)
    assert L.elegir_lectura([falla, _lec("#")]) is falla
    # entre dos iguales, la que tiene menos dudas
    dudosa = L.leer_expresion([L.Glifo("A", 0, 50, 14, 80, 30), L.Glifo("+", 20, 50, 34, 80),
                               L.Glifo("B", 40, 50, 54, 80)])
    limpia = _lec("A+B")
    assert L.elegir_lectura([dudosa, limpia]) is limpia
    with pytest.raises(ValueError):
        L.elegir_lectura([])


def test_sin_tinta_no_se_lee_lo_que_invente_el_ocr():
    # medido en Tesseract 5.3.4: una imagen en blanco devolvió «Oo» con 83 % de confianza
    gl = [L.Glifo("O", 0, 50, 14, 80, 90), L.Glifo("o", 20, 60, 34, 80, 90)]
    lec = L.leer_expresion(gl, [])
    assert lec.expr is None and "tinta" in lec.error
    assert L.leer_expresion(gl).expr is not None         # sin medir la imagen: no se sabe


def test_que_es_una_barra_y_que_no():
    # un bloque grueso sobre las letras (más de 1/4 del alto) no es una barra
    g, c = _linea("A*B")
    lec = L.leer_expresion(g, c + [L.Componente(0, TECHO - 14, 2 * PASO + ANCHO, TECHO - 4)])
    assert lec.barras == 0 and lec.revisar
    # una marca corta (2 veces más ancha que alta) sobre la «A» tampoco: no la niega
    g, c = _linea("A*B")
    lec = L.leer_expresion(g, c + [L.Componente(2, TECHO - 8, 10, TECHO - 4)])
    assert lec.barras == 0 and lec.expr == parse_expr("A*B"), lec


def test_barra_que_toca_un_cuarto_de_letra_no_la_cubre():
    # glifos de 16 px: la barra tapa la «A» entera y 4 px (justo el 25 %) del «*»
    g = [L.Glifo("A", 0, TECHO, 16, TECHO + 30), L.Glifo("*", 20, TECHO + 2, 36, TECHO + 12),
         L.Glifo("B", 40, TECHO, 56, TECHO + 30)]
    c = [L.Componente(x.x0, x.y0, x.x1, x.y1) for x in g]
    lec = L.leer_expresion(g, c + [L.Componente(0, TECHO - 6, 24, TECHO - 4)])
    assert lec.expr == parse_expr("A'*B") and lec.barras == 1, lec


# -- superposición (§13.4 paso 3): qué se marca en ámbar ----------------------------------------
#
# Oráculo: la geometría la escribe la prueba (``_linea``/``_geometria``), así que se sabe qué
# caja tiene cada carácter y qué glifo se ha hecho dudoso; la lectura solo tiene que devolver
# esas cajas y marcar exactamente esos.

def test_elementos_de_una_expresion_con_barra():
    chars, barras = list("A*B"), [(0, 0, 1)]
    g, c = _geometria(chars, barras)
    g[2] = L.Glifo("B", g[2].x0, g[2].y0, g[2].x1, g[2].y1, 40)      # poca confianza
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("A'*B")
    letras = [e for e in lec.elementos if e.texto != "barra"]
    assert [e.texto for e in letras] == chars
    assert [(e.x0, e.x1) for e in letras] == [(x.x0, x.x1) for x in g]
    assert [e.dudoso for e in letras] == [False, False, True]
    assert [e.confianza for e in letras] == [g_.confianza for g_ in g]
    (b,) = [e for e in lec.elementos if e.texto == "barra"]
    assert b.x0 <= g[0].x0 and g[0].x1 <= b.x1 and b.y1 <= g[0].y0 and not b.dudoso


def test_elementos_marcan_lo_que_hace_fallar_y_lo_corregido_por_forma():
    lec = L.leer_expresion(*_linea("A#B"))
    assert lec.expr is None
    assert [e.dudoso for e in lec.elementos] == [False, True, False]
    g, c = _linea("A*B", barras=[(7, 21)])                         # tapa media «A»
    lec = L.leer_expresion(g, c)
    assert lec.expr is None and [e.dudoso for e in lec.elementos] == [True, False, False]
    g, c = _linea("A*B")
    g[1] = L.Glifo("Y", g[1].x0, g[1].y0, g[1].x1, g[1].y1, 90)       # «*» leído «Y»
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("A*B")
    assert [(e.texto, e.dudoso) for e in lec.elementos] == [("A", False), ("*", True),
                                                             ("B", False)]
    assert L.leer_expresion([], ()).elementos == ()


def test_tabla_marcadas_en_la_rejilla():
    filas = [[L.Celda("A", 50), L.Celda("F")],                       # cabecera dudosa
             [L.Celda("O"), L.Celda("1")],                           # O → 0 (cambio)
             [L.Celda("1"), L.Celda("0", 95, (0,))]]                 # «0» sin hueco
    lec = L.leer_tabla(filas)
    assert lec.tabla is not None and set(lec.marcadas) == {(0, 0), (1, 0), (2, 1)}
    filas[2][1] = L.Celda("7")
    lec = L.leer_tabla(filas)
    assert lec.tabla is None and (2, 1) in lec.marcadas
    lec = L.leer_tabla(_celdas([["A", "1F"], ["0", "1"], ["1", "0"]]))
    assert lec.marcadas == ((0, 1),)
    lec = L.leer_tabla(_celdas([["A", "F"], ["0", "1"], ["1", ""]]))
    assert lec.marcadas == ((2, 1),)
    assert L.leer_tabla(_celdas([["A", "F"], ["0", "1"], ["1", "0"]])).marcadas == ()


def test_tabla_de_texto_marcadas_en_las_fichas_de_entrada():
    def f(t, x, conf=95):
        return L.Ficha(t, x, x + 14, conf, None)
    filas = [[f("A", 0), f("|", 80), f("F", 120)],
             [f("|", 80)],
             [f("0", 0), f("|", 80), f("1", 120, conf=30)],        # ficha (2, 2) dudosa
             [f("l", 0), f("|", 80), f("0", 120)]]                 # ficha (3, 0): l → 1
    lec = L.leer_tabla_texto(filas)
    assert lec.tabla is not None and set(lec.marcadas) == {(2, 2), (3, 0)}
    malas = [filas[0], [f("0", 0), f("1", 200)], filas[3]]
    assert L.leer_tabla_texto(malas).marcadas == ((1, 1),)
    malas = [filas[0], [f("0", 0), f("0", 10), f("1", 120)], filas[3]]
    assert set(L.leer_tabla_texto(malas).marcadas) == {(1, 0), (1, 1)}


def test_cifra_pequena_y_alta_es_un_asterisco_dudoso():
    # medido en una «foto»: el «*» de DejaVu Sans Mono (64 % del alto de las mayúsculas)
    # leído «7»; «B7» sería un nombre de variable y la lectura saldría errónea sin marcar
    g, c = _linea("A*B")
    alto = g[0].y1 - g[0].y0
    g[1] = L.Glifo("7", g[1].x0, TECHO, g[1].x1, TECHO + alto * 64 // 100, 87)
    c[1] = L.Componente(g[1].x0, g[1].y0, g[1].x1, g[1].y1)
    lec = L.leer_expresion(g, c)
    assert lec.expr == parse_expr("A*B") and lec.revisar and lec.elementos[1].dudoso
    # frontera: las mayúsculas miden 30; 22 < 3/4 · 30 se toca, 23 ya no
    assert alto == 30
    for h, tocado in ((22, True), (23, False)):
        g[1] = L.Glifo("7", g[1].x0, TECHO, g[1].x1, TECHO + h, 87)
        c[1] = L.Componente(g[1].x0, g[1].y0, g[1].x1, g[1].y1)
        lec = L.leer_expresion(g, c)
        assert lec.revisar is tocado and (lec.expr == parse_expr("A*B" if tocado else "A7B"))


def test_trazo_mucho_mas_alto_que_el_texto_avisa():
    # medido en una «foto» sin recortar: el canto de la hoja se funde con la letra y la
    # barra de negación no se ve; la lectura («B» en vez de «B'») no puede salir sin aviso
    g, c = _linea("B")
    alto = g[0].y1 - g[0].y0
    c.append(L.Componente(g[0].x0 - 3, TECHO - 2 * alto, g[0].x1 + 3, TECHO + 3 * alto))
    lec = L.leer_expresion(g, c)
    assert lec.revisar and "más grandes que el texto" in lec.avisos[0]
    c[-1] = L.Componente(g[0].x0 - 3, TECHO - 10, g[0].x1 + 3, TECHO + 2 * alto - 10)
    assert not L.leer_expresion(g, c).avisos                   # justo 2 veces: no


def test_fuera_de_la_linea_base_o_minuscula_del_alto_de_una_mayuscula():
    # medido en una «foto»: «B*C» leído «Br e» (91-98 %); «Br» es un nombre de variable
    g, c = _linea("ABC")
    g[1] = L.Glifo("r", g[1].x0, TECHO, g[1].x1, TECHO + 20, 91)    # alta, no llega abajo
    g[2] = L.Glifo("e", g[2].x0, TECHO, g[2].x1, TECHO + 30, 94)    # alta como «C»
    c[1] = L.Componente(g[1].x0, g[1].y0, g[1].x1, g[1].y1)
    lec = L.leer_expresion(g, c)
    assert lec.revisar and [e.dudoso for e in lec.elementos] == [False, True, True]
    assert any("línea" in d for d in lec.dudosos) and any("alto" in d for d in lec.dudosos)
    # fronteras: un cuarto del alto (30) por encima de la base, y 17/20 del alto
    for fondo, dudoso in ((TECHO + 22, True), (TECHO + 23, False)):
        g2, c2 = _linea("AxB")
        g2[1] = L.Glifo("x", g2[1].x0, fondo - 14, g2[1].x1, fondo, 95)
        c2[1] = L.Componente(g2[1].x0, g2[1].y0, g2[1].x1, g2[1].y1)
        assert L.leer_expresion(g2, c2).elementos[1].dudoso is dudoso, fondo
    for h, dudoso in ((26, True), (25, False)):
        g2, c2 = _linea("AxB")
        g2[1] = L.Glifo("x", g2[1].x0, TECHO + 30 - h, g2[1].x1, TECHO + 30, 95)
        c2[1] = L.Componente(g2[1].x0, g2[1].y0, g2[1].x1, g2[1].y1)
        assert L.leer_expresion(g2, c2).elementos[1].dudoso is dudoso, h
    # una minúscula normal sobre la línea base no se marca
    g2, c2 = _linea("AxB")
    g2[1] = L.Glifo("x", g2[1].x0, TECHO + 14, g2[1].x1, TECHO + 30, 95)
    c2[1] = L.Componente(g2[1].x0, g2[1].y0, g2[1].x1, g2[1].y1)
    lec = L.leer_expresion(g2, c2)
    assert not lec.revisar and lec.expr == parse_expr("AxB")


def test_apostrofo_a_media_altura_es_un_punto_dudoso():
    # medido: «A·B̄» girado 6° y enderezado, el «·» leído «'» (88 %) → «A'B̄», sin otra señal
    g, c = _linea("A'B")
    for y0, y1, esperado, dudoso in ((TECHO + 12, TECHO + 19, "A*B", True),   # media altura
                                     (TECHO - 2, TECHO + 6, "A'B", False),    # arriba: prima
                                     (TECHO + 24, TECHO + 30, "A'B", True)):  # abajo: ¿?
        g[1] = L.Glifo("'", g[1].x0, y0, g[1].x1, y1, 88)
        c[1] = L.Componente(g[1].x0, y0, g[1].x1, y1)
        lec = L.leer_expresion(g, c)
        assert lec.expr == parse_expr(esperado) and lec.elementos[1].dudoso is dudoso, (y0, lec)
        assert lec.revisar is dudoso
    # frontera del tercio superior (letras de 30: centro a 10 del techo no se toca, a 11 sí)
    for centro, dudoso in ((10, False), (11, True)):
        g[1] = L.Glifo("'", g[1].x0, TECHO + centro - 2, g[1].x1, TECHO + centro + 2, 88)
        c[1] = L.Componente(g[1].x0, g[1].y0, g[1].x1, g[1].y1)
        assert L.leer_expresion(g, c).elementos[1].dudoso is dudoso, centro


def _glifos_de(texto):
    return [L.Glifo(ch, 9 * i, 0, 9 * i + 8, 10, 95, 0) for i, ch in enumerate(texto)]


def _mascara(e, variables_):
    from academic_core.domain.digital.boolean.expr import evaluate
    n = len(variables_)
    return {m for m in range(1 << n)
            if evaluate(e, {v: (m >> (n - 1 - i)) & 1 for i, v in enumerate(variables_)})}


def test_terminos_sin_m():
    # medido: ETH 2018/2020/2021 y Michigan 2023 (reservado 10)
    casos = [
        ("Σ(3,5,7,11,13,15)", ["A", "B", "C", "D"], {3, 5, 7, 11, 13, 15}),
        ("E(3,5,7,11,13,15)", ["A", "B", "C", "D"], {3, 5, 7, 11, 13, 15}),
        ("Σ(0000,0100,0101,1000,1100,1101)", ["A", "B", "C", "D"], {0, 4, 5, 8, 12, 13}),
        ("A=Σ(W,X,Y,Z)=(1,3,4,6,7,8,12,13)+d(9,14)",
         ["W", "X", "Y", "Z"], {1, 3, 4, 6, 7, 8, 12, 13}),
    ]
    for texto, variables_, unos in casos:
        lec = L.leer_terminos(_glifos_de(texto))
        assert lec is not None and lec.expr is not None and lec.error is None, (texto, lec)
        assert _mascara(lec.expr, variables_) == unos, (texto, lec.expr)
    # la forma a secas supone las variables: sale para revisar
    assert L.leer_terminos(_glifos_de("Σ(3,5,7,11,13,15)")).revisar
    # no secuestra expresiones normales ni la forma con «m» existente
    assert L.leer_terminos(_glifos_de("(A+B)*C")) is None
    assert L.leer_terminos(_glifos_de("F=A+B")) is None
    lec = L.leer_terminos(_glifos_de("F(A,B,C) = Σm(0,2,5)"))
    assert lec is not None and _mascara(lec.expr, ["A", "B", "C"]) == {0, 2, 5}


def test_tabla_con_cabecera_de_grupo():
    # medido: ETH 2017, banda «Inputs/Outputs» sobre las columnas (reservado 10)
    def C(t):
        return L.Celda(t, 95)
    filas = [
        [C("Inputs"), C("Outputs")],
        [C("A"), C("B"), C("F")],
        [C("0"), C("0"), C("0")],
        [C("0"), C("1"), C("1")],
        [C("1"), C("0"), C("1")],
        [C("1"), C("1"), C("0")],
    ]
    lec = L.leer_tabla(filas)
    assert lec.error is None and lec.tabla is not None, lec
    assert lec.entradas == ("A", "B") and lec.salidas == ("F",)
    assert lec.tabla.ones == (0b0110,)
    assert lec.revisar                       # la banda se ignora, pero se dice
    # una cabecera con un nombre en blanco de verdad sigue fallando cerrado
    filas2 = [[C("A"), C(""), C("F")], *filas[2:]]
    assert L.leer_tabla(filas2).tabla is None
