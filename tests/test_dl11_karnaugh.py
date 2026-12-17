"""DL-11 §13.6: mapa de Karnaugh leído (dominio ``lectura.leer_karnaugh``).

Oráculo **ajeno al lector**: la prueba elige una función al azar (qué combinaciones valen
1, 0 o X), las variables, cómo se reparten entre filas y columnas y el orden Gray de los
códigos; dibuja con eso la rejilla de celdas y los rótulos en una de las tres formas
admitidas (códigos fuera con nombres, cabecera dentro, corchetes) y comprueba que la tabla
leída da, **combinación a combinación**, el valor que ella puso. El valor esperado sale de
la función elegida, no del lector.

Después, los caminos de fallo: cada uno tiene que **fallar cerrado** (sin tabla) o dejar la
lectura marcada para revisar; ninguno puede dar una tabla sin avisar.
"""
from __future__ import annotations

import random

import pytest

from academic_core.domain.digital import lectura as L

PASO = 60                     # tamaño de celda en las coordenadas sintéticas
X0 = Y0 = 200                 # esquina de la rejilla


def _gray(k: int) -> list[str]:
    return ["0", "1"] if k == 1 else ["00", "01", "11", "10"]


def _orden_gray(k: int, rnd: random.Random) -> list[str]:
    """Un orden Gray cíclico cualquiera: el reflejado girado y quizá al revés."""
    g = _gray(k)
    s = rnd.randrange(len(g))
    g = g[s:] + g[:s]
    return g[::-1] if rnd.random() < 0.5 else g


def _tramos(n: int, inicio: int) -> list[tuple[int, int]]:
    return [(inicio + PASO * i, inicio + PASO * (i + 1)) for i in range(n)]


def _funcion(nvars: int, rnd: random.Random) -> tuple[list[str], dict[tuple[int, ...], str]]:
    letras = rnd.sample("ABCDEFGHJKLMNPQRSTUVWYZ", nvars)
    valores = {}
    for i in range(2 ** nvars):
        bits = tuple((i >> (nvars - 1 - j)) & 1 for j in range(nvars))
        valores[bits] = rnd.choice("0011X")
    return letras, valores


def _valor(letras, valores, asig: dict[str, str]) -> str:
    return valores[tuple(int(asig[v]) for v in letras)]


def _comprueba(lec: L.LecturaKarnaugh, letras, valores) -> None:
    assert lec.tabla is not None, lec.error
    t = lec.tabla
    assert set(t.variables) == set(letras)
    for bits, v in valores.items():
        asig = dict(zip(letras, bits))
        i = int("".join(str(asig[x]) for x in t.variables), 2)
        if v == "X":
            assert i in t.dont_cares(), (asig, v)
        else:
            assert i not in t.dont_cares() and t.value(i) == int(v), (asig, v)


def _reparto(letras, rnd):
    n = len(letras)
    kc = {2: 1, 3: rnd.choice((1, 2)), 4: 2}[n]
    vs = letras[:]
    rnd.shuffle(vs)
    return vs[:kc], vs[kc:]


def _cuerpo(letras, valores, vc, vf, cc, cf, conf=95):
    return [[L.Celda(_valor(letras, valores, dict(zip(vc, c)) | dict(zip(vf, f))), conf)
             for c in cc] for f in cf]


def _e(texto, x, y, conf=95, w=20, h=20):
    return L.Etiqueta(texto, x, y, x + w, y + h, conf)


def _fuera(letras, valores, rnd):
    """Códigos Gray fuera de la rejilla y el rótulo con los nombres más afuera."""
    vc, vf = _reparto(letras, rnd)
    cc, cf = _orden_gray(len(vc), rnd), _orden_gray(len(vf), rnd)
    cols, fils = _tramos(len(cc), X0), _tramos(len(cf), Y0)
    arriba = rnd.random() < 0.7
    izq = rnd.random() < 0.7
    et = []
    for (a, b), c in zip(cols, cc):
        y = Y0 - 40 if arriba else Y0 + PASO * len(cf) + 15
        et.append(_e(c, (a + b) // 2 - 10, y))
    for (a, b), c in zip(fils, cf):
        x = X0 - 40 if izq else X0 + PASO * len(cc) + 15
        et.append(_e(c, x, (a + b) // 2 - 10))
    et.append(_e("".join(vc), X0 + 5, Y0 - 90 if arriba else Y0 + PASO * len(cf) + 60))
    et.append(_e("".join(vf), X0 - 100 if izq else X0 + PASO * len(cc) + 70, Y0 + 5))
    rnd.shuffle(et)
    return L.leer_karnaugh(_cuerpo(letras, valores, vc, vf, cc, cf), cols, fils, et)


def _dentro(letras, valores, rnd):
    """Cabecera dentro: esquina «AB C», primera fila y primera columna con los códigos."""
    vc, vf = _reparto(letras, rnd)
    cc, cf = _orden_gray(len(vc), rnd), _orden_gray(len(vf), rnd)
    cuerpo = _cuerpo(letras, valores, vc, vf, cc, cf)
    sep = rnd.choice((" ", "\\", "/", " \\ "))
    rej = [[L.Celda("".join(vc) + sep + "".join(vf), 95), *(L.Celda(c, 95) for c in cc)]]
    rej += [[L.Celda(c, 95), *fila] for c, fila in zip(cf, cuerpo)]
    return L.leer_karnaugh(rej, _tramos(len(cc) + 1, X0), _tramos(len(cf) + 1, Y0))


def _cubre(n: int, rnd) -> list[set[int]]:
    """Celdas donde vale 1 cada letra con corchete (una combinación válida al azar)."""
    if n == 2:
        return [{1}] if rnd.random() < 0.5 else [{0}]
    return [{1, 2}, rnd.choice(({0, 1}, {2, 3}))]


def _corchetes(letras, valores, rnd):
    vc, vf = _reparto(letras, rnd)
    nc, nf = 2 ** len(vc), 2 ** len(vf)
    cols, fils = _tramos(nc, X0), _tramos(nf, Y0)
    cubre_c, cubre_f = _cubre(nc, rnd), _cubre(nf, rnd)
    rnd.shuffle(cubre_c)
    rnd.shuffle(cubre_f)
    et = []
    for v, cub in zip(vc, cubre_c):
        x = (cols[min(cub)][0] + cols[max(cub)][1]) // 2 - 10
        y = Y0 - 50 if rnd.random() < 0.5 else Y0 + PASO * nf + 20
        et.append(_e(v, x, y))
    for v, cub in zip(vf, cubre_f):
        y = (fils[min(cub)][0] + fils[max(cub)][1]) // 2 - 10
        x = X0 - 50 if rnd.random() < 0.5 else X0 + PASO * nc + 20
        et.append(_e(v, x, y))
    cc = ["".join("1" if i in cub else "0" for cub in cubre_c) for i in range(nc)]
    cf = ["".join("1" if i in cub else "0" for cub in cubre_f) for i in range(nf)]
    lec = L.leer_karnaugh(_cuerpo(letras, valores, vc, vf, cc, cf), cols, fils, et)
    return lec


@pytest.mark.parametrize("forma", ["fuera", "dentro", "corchetes"])
def test_mapa_al_azar_da_la_funcion_que_se_dibujo(forma):
    rnd = random.Random(f"dl11-kmap-{forma}")
    hacer = {"fuera": _fuera, "dentro": _dentro, "corchetes": _corchetes}[forma]
    for _ in range(150):
        letras, valores = _funcion(rnd.choice((2, 3, 4)), rnd)
        lec = hacer(letras, valores, rnd)
        _comprueba(lec, letras, valores)
        assert lec.tabla.variables == tuple(sorted(letras))
        if forma == "corchetes":
            # deducir las variables por la posición de las letras siempre se marca
            assert lec.revisar and any("corchetes" in d for d in lec.dudosos)
        else:
            assert not lec.revisar, (lec.dudosos, lec.avisos)


# -- caminos de fallo ---------------------------------------------------------------------
def _rej_dentro(esquina="AB CD", cc=("00", "01", "11", "10"), cf=("00", "01", "11", "10"),
                cuerpo=None, conf=95):
    cuerpo = cuerpo or [["0"] * len(cc) for _ in cf]
    rej = [[esquina, *cc]] + [[c, *f] for c, f in zip(cf, cuerpo)]
    celdas = [[L.Celda(t, conf) for t in f] for f in rej]
    return celdas, _tramos(len(rej[0]), X0), _tramos(len(rej), Y0)


def test_codigos_que_no_son_gray_no_se_toman_por_cabecera():
    # 00 01 10 11 (binario): no es un mapa de Karnaugh; no se lee como cabecera y, sin
    # rótulos alrededor, falla cerrado
    lec = L.leer_karnaugh(*_rej_dentro(cc=("00", "01", "10", "11")))
    assert lec.tabla is None and lec.error


def test_codigos_fuera_que_no_son_gray_fallan():
    cols, fils = _tramos(4, X0), _tramos(2, Y0)
    et = [_e(c, a + 20, Y0 - 40) for (a, _b), c in zip(cols, ("00", "01", "10", "11"))]
    et += [_e(c, X0 - 40, a + 20) for (a, _b), c in zip(fils, ("0", "1"))]
    et += [_e("AB", X0, Y0 - 90), _e("C", X0 - 100, Y0)]
    cuerpo = [[L.Celda("0")] * 4 for _ in range(2)]
    lec = L.leer_karnaugh(cuerpo, cols, fils, et)
    assert lec.tabla is None and "Gray" in lec.error


def test_faltan_los_nombres_o_parte_de_los_codigos():
    cols, fils = _tramos(4, X0), _tramos(2, Y0)
    cod = [_e(c, a + 20, Y0 - 40) for (a, _b), c in zip(cols, ("00", "01", "11", "10"))]
    cod += [_e(c, X0 - 40, a + 20) for (a, _b), c in zip(fils, ("0", "1"))]
    cuerpo = [[L.Celda("0")] * 4 for _ in range(2)]
    lec = L.leer_karnaugh(cuerpo, cols, fils, cod + [_e("AB", X0, Y0 - 90)])
    assert lec.tabla is None and "variables" in lec.error
    lec = L.leer_karnaugh(cuerpo, cols, fils, cod[1:] + [_e("AB", X0, Y0 - 90),
                                                         _e("C", X0 - 100, Y0)])
    assert lec.tabla is None and "solo en parte" in lec.error
    # nombre con más letras que bits
    lec = L.leer_karnaugh(cuerpo, cols, fils, cod + [_e("AB", X0, Y0 - 90),
                                                     _e("CD", X0 - 100, Y0)])
    assert lec.tabla is None


def test_corchetes_que_no_cuadran():
    cols, fils = _tramos(4, X0), _tramos(2, Y0)
    cuerpo = [[L.Celda("0")] * 4 for _ in range(2)]
    # falta una letra sobre las columnas
    lec = L.leer_karnaugh(cuerpo, cols, fils, [_e("A", X0 + 110, Y0 - 50),
                                               _e("C", X0 - 50, Y0 + 70)])
    assert lec.tabla is None and "2 letras" in lec.error
    # la misma letra dos veces
    lec = L.leer_karnaugh(cuerpo, cols, fils, [_e("A", X0 + 110, Y0 - 50),
                                               _e("A", X0 + 50, Y0 - 50),
                                               _e("C", X0 - 50, Y0 + 70)])
    assert lec.tabla is None and "iguales" in lec.error
    # A sobre {0,1} y B sobre {2,3}: códigos repetidos, no es Gray
    lec = L.leer_karnaugh(cuerpo, cols, fils, [_e("A", X0 + 50, Y0 - 50),
                                               _e("B", X0 + 170, Y0 - 50),
                                               _e("C", X0 - 50, Y0 + 70)])
    assert lec.tabla is None and "Gray" in lec.error


def test_esquina_y_variables_repetidas():
    lec = L.leer_karnaugh(*_rej_dentro(esquina="ABCD"))
    assert lec.tabla is None and (0, 0) in lec.marcadas
    lec = L.leer_karnaugh(*_rej_dentro(esquina="AB C D"))      # tres trozos: no se adivina
    assert lec.tabla is None and (0, 0) in lec.marcadas
    lec = L.leer_karnaugh(*_rej_dentro(esquina="AB BC"))
    assert lec.tabla is None and "repetida" in lec.error
    # la esquina dice 1 variable para columnas de 2 bits
    lec = L.leer_karnaugh(*_rej_dentro(esquina="A CD"))
    assert lec.tabla is None and "Gray" in lec.error


@pytest.mark.parametrize("texto,motivo", [("", "vacía"), ("7", "no es 0, 1 ni X")])
def test_celda_vacia_o_que_no_es_valor(texto, motivo):
    cuerpo = [["0"] * 4 for _ in range(4)]
    cuerpo[2][1] = texto
    lec = L.leer_karnaugh(*_rej_dentro(cuerpo=cuerpo))
    assert lec.tabla is None and motivo in lec.error
    assert (3, 2) in lec.marcadas                 # fila 3 y columna 2 de la rejilla entera


def test_celda_dudosa_o_corregida_queda_marcada():
    cuerpo = [["0"] * 4 for _ in range(4)]
    celdas, cols, fils = _rej_dentro(cuerpo=cuerpo)
    celdas[1][1] = L.Celda("1", 40)                 # confianza baja
    lec = L.leer_karnaugh(celdas, cols, fils)
    assert lec.tabla is not None and lec.revisar and (1, 1) in lec.marcadas
    cuerpo[0][3] = "l"                              # «l» → 1: cambio dudoso
    lec = L.leer_karnaugh(*_rej_dentro(cuerpo=cuerpo))
    assert lec.revisar and (1, 4) in lec.marcadas and lec.cambios
    cuerpo = [["0"] * 4 for _ in range(4)]
    cuerpo[0][0] = "-"                              # «-» es indiferente
    lec = L.leer_karnaugh(*_rej_dentro(cuerpo=cuerpo))
    assert lec.tabla is not None and len(lec.tabla.dont_cares()) == 1


def test_codigo_con_signos_pegados_y_rotulo_poco_seguro():
    cols, fils = _tramos(4, X0), _tramos(2, Y0)
    et = [_e(c, a + 20, Y0 - 40) for (a, _b), c in zip(cols, ("(00", "01", "11", "10"))]
    et += [_e(c, X0 - 40, a + 20) for (a, _b), c in zip(fils, ("0", "1"))]
    et += [_e("AB", X0, Y0 - 90, conf=30), _e("C", X0 - 100, Y0)]
    cuerpo = [[L.Celda("1")] * 4 for _ in range(2)]
    lec = L.leer_karnaugh(cuerpo, cols, fils, et)
    assert lec.tabla is not None and lec.revisar
    assert any("(00" in c for c in lec.cambios)
    assert any("30 %" in d for d in lec.dudosos)
    # con todo lo demás seguro, el código con signos basta para dejarlo dudoso
    et[-2] = _e("AB", X0, Y0 - 90)
    lec = L.leer_karnaugh(cuerpo, cols, fils, et)
    assert lec.tabla is not None and lec.revisar
    assert any("(00" in d for d in lec.dudosos)


def test_rotulo_suelto_de_otro_largo_no_se_toma_por_nombre():
    """Una letra suelta encima (p. ej. un apartado «a») no impide ver «AB»: el nombre es el
    rótulo con tantas letras como bits tienen los códigos."""
    cols, fils = _tramos(4, X0), _tramos(2, Y0)
    et = [_e(c, a + 20, Y0 - 40) for (a, _b), c in zip(cols, ("00", "01", "11", "10"))]
    et += [_e(c, X0 - 40, a + 20) for (a, _b), c in zip(fils, ("0", "1"))]
    et += [_e("AB", X0, Y0 - 90), _e("Q", X0 + 200, Y0 - 140), _e("C", X0 - 100, Y0)]
    cuerpo = [[L.Celda("0")] * 4 for _ in range(2)]
    lec = L.leer_karnaugh(cuerpo, cols, fils, et)
    assert lec.tabla is not None and lec.columnas == ("A", "B") and lec.filas == ("C",)


def test_rejilla_mal_formada():
    lec = L.leer_karnaugh([[L.Celda("0")] * 2, [L.Celda("0")]], _tramos(2, X0), _tramos(2, Y0))
    assert lec.tabla is None and "rectangular" in lec.error
    lec = L.leer_karnaugh([[L.Celda("0")] * 2] * 2, _tramos(3, X0), _tramos(2, Y0))
    assert lec.tabla is None and "posiciones" in lec.error
    # sin rótulos de ninguna clase
    lec = L.leer_karnaugh([[L.Celda("0")] * 4] * 4, _tramos(4, X0), _tramos(4, Y0))
    assert lec.tabla is None


def test_rejilla_editable_vuelve_a_la_misma_funcion():
    """La rejilla que se muestra para editar, confirmada sin tocar, es la misma tabla."""
    from academic_core.application import digital_lectura_imagen as LI
    rnd = random.Random("dl11-kmap-rejilla")
    for forma in (_fuera, _dentro, _corchetes):
        for _ in range(40):
            letras, valores = _funcion(rnd.choice((2, 3, 4)), rnd)
            lec = forma(letras, valores, rnd)
            t = LI.confirmar_karnaugh(LI.rejilla_karnaugh(lec))
            assert t.same_function(lec.tabla)
    with pytest.raises(ValueError):
        LI.confirmar_karnaugh([["AB C", "00", "01", "10", "11"], ["0", "1", "1", "1", "1"],
                               ["1", "1", "1", "1", "1"]])
