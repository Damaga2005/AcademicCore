# SPDX-License-Identifier: MIT
"""DL-12 §15.3: corrector de ejercicios «circuito digital» (``domain/digital/ejercicios``).

Cubre la carga del enunciado (falla cerrado), cada veredicto y cada restricción, y contrasta
el corrector con un **oráculo independiente** escrito aquí: un evaluador puerta a puerta del
circuito plano (sin ``circuit_expr`` ni ``BoolExpr``), un recorrido propio para la
profundidad y, para la minimalidad, una búsqueda exhaustiva de la SOP de menos literales en
funciones de 3 variables (sin Quine-McCluskey). Los circuitos y las funciones aleatorias
llevan semilla fija.
"""

from __future__ import annotations

import itertools
import random

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import ejercicios as E
from academic_core.errors import ValidationError


def _ej(**kw) -> E.Ejercicio:
    base = {"esquema": E.ESQUEMA, "id": "t", "variables": ["A", "B"],
            "salidas": [{"nombre": "F", "expresion": "A xor B"}]}
    return E.cargar({**base, **kw})


def _xor_nand(nombres=("A", "B")) -> DigitalDesign:
    d = DigitalDesign("x")
    a, b = d.add_input(), d.add_input()
    d.rename(a, nombres[0])
    d.rename(b, nombres[1])
    g = [d.add_gate("NAND") for _ in range(4)]
    d.connect(nombres[0], g[0], 0)
    d.connect(nombres[1], g[0], 1)
    d.connect(nombres[0], g[1], 0)
    d.connect(g[0], g[1], 1)
    d.connect(g[0], g[2], 0)
    d.connect(nombres[1], g[2], 1)
    d.connect(g[1], g[3], 0)
    d.connect(g[2], g[3], 1)
    o = d.add_output()
    d.connect(g[3], o, 0)
    return d


# -- carga ----------------------------------------------------------------------------------

@pytest.mark.parametrize("cambio,mensaje", [
    ({"esquema": "otro/1"}, "esquema"),
    ({"extra": 1}, "claves desconocidas"),
    ({"id": ""}, "id"),
    ({"variables": []}, "variables"),
    ({"variables": ["A", "A"]}, "sin repetir"),
    ({"variables": [f"x{i}" for i in range(11)]}, "variables"),
    ({"salidas": [{"nombre": "F", "unos": [1], "indiferentes": [1]}]}, "a la vez"),
    ({"salidas": [{"nombre": "F", "unos": [4]}]}, "no existe"),
    ({"salidas": [{"nombre": "F", "unos": [True]}]}, "entero"),
    ({"salidas": [{"nombre": "F", "expresion": "A*C"}]}, "no están en el enunciado"),
    ({"salidas": [{"nombre": "F", "expresion": "A", "unos": [1]}]}, "una sola forma"),
    ({"salidas": [{"nombre": "F", "tabla": "01"}]}, "tabla"),
    ({"salidas": [{"nombre": "A", "unos": [1]}]}, "nombre de salida"),
    ({"salidas": [{"nombre": "F", "unos": [1]}, {"nombre": "F", "unos": [2]}]}, "repetidos"),
    ({"entrega": "foto"}, "entrega"),
    ({"restricciones": {"tipos": ["MUX"]}}, "tipos"),
    ({"restricciones": {"max_puertas": 0}}, "max_puertas"),
    ({"restricciones": {"max_fan_in": 1}}, "max_fan_in"),
    ({"restricciones": {"forma": "sop"}}, "entrega «expresion»"),
    ({"restricciones": {"otra": 1}}, "restricciones"),
    ({"entrega": "expresion", "restricciones": {"max_puertas": 3}}, "solo vale"),
    ({"entrega": "expresion", "salidas": [{"nombre": "F", "unos": [1]},
                                         {"nombre": "G", "unos": [2]}]}, "una salida"),
])
def test_carga_falla_cerrado(cambio, mensaje):
    with pytest.raises(ValidationError, match=mensaje):
        _ej(**cambio)


def test_las_tres_formas_de_la_salida_dan_lo_mismo():
    a = _ej(salidas=[{"nombre": "F", "expresion": "A'B + AB'"}])
    b = _ej(salidas=[{"nombre": "F", "unos": [2, 1, 1]}])
    c = _ej(salidas=[{"nombre": "F", "tabla": "0110"}])
    assert a.salidas == b.salidas == c.salidas
    assert a.digest == b.digest == c.digest
    assert _ej(salidas=[{"nombre": "F", "tabla": "01X0"}]).salidas[0].indiferentes == (2,)


# -- veredictos de circuito ------------------------------------------------------------------

def test_circuito_correcto_con_sus_medidas():
    r = E.corregir(_ej(restricciones={"tipos": ["NAND"], "max_puertas": 4, "max_fan_in": 2,
                                      "max_niveles": 3}), _xor_nand().datos_planos())
    assert r.veredicto == "correcto" and r.correcto and r.pistas == ()
    assert (r.medidas.puertas, r.medidas.por_tipo, r.medidas.fan_in_max, r.medidas.niveles) \
        == (4, (("NAND", 4),), 2, 3)


@pytest.mark.parametrize("restr,texto", [
    ({"tipos": ["NOR"]}, "solo NOR"),
    ({"max_puertas": 3}, "como mucho 3 puertas"),
    ({"max_niveles": 2}, "como mucho 2 niveles"),
])
def test_cada_restriccion_de_circuito_se_incumple_sola(restr, texto):
    r = E.corregir(_ej(restricciones=restr), _xor_nand().datos_planos())
    assert r.veredicto == "incumple" and r.funcion_correcta is True
    assert r.incumplimientos == (texto,)
    assert r.contraejemplo is None and len(r.pistas) >= 2


def test_fan_in_y_not_con_solo_nand():
    d = DigitalDesign("f")
    ids = [d.add_input() for _ in range(3)]
    for i, n in zip(ids, "ABC"):
        d.rename(i, n)
    g = d.add_gate("AND")
    d.set_arity(g, 3)
    for k, n in enumerate("ABC"):
        d.connect(n, g, k)
    nt = d.add_gate("NOT")
    d.connect(g, nt, 0)
    o = d.add_output()
    d.connect(nt, o, 0)
    ej = E.cargar({"esquema": E.ESQUEMA, "id": "n3", "variables": ["A", "B", "C"],
                   "salidas": [{"nombre": "F", "expresion": "(ABC)'"}],
                   "restricciones": {"tipos": ["NAND"], "max_fan_in": 2}})
    r = E.corregir(ej, d.datos_planos())
    assert r.veredicto == "incumple"
    assert r.incumplimientos == ("solo NAND", "fan-in ≤ 2")
    assert any("NAND (o una NOR) con las entradas unidas" in p for p in r.pistas)


def test_funcion_mal_da_el_contraejemplo_minimo_y_lista_las_restricciones():
    r = E.corregir(_ej(salidas=[{"nombre": "F", "unos": [1]}],
                       restricciones={"max_puertas": 3}), _xor_nand().datos_planos())
    assert r.veredicto == "incorrecto" and r.funcion_correcta is False
    c = r.contraejemplo
    assert (c.fila, dict(c.entradas), c.salida, c.esperado, c.dado) == \
        (2, {"A": 1, "B": 0}, "F", 0, 1)
    assert r.filas_erroneas == (("F", (2,)),)
    assert r.incumplimientos == ("como mucho 3 puertas",)
    assert len(r.pistas) == 3 and "Σm(1,2)" in r.pistas[2]


def test_indiferentes_no_cuentan():
    r = E.corregir(_ej(salidas=[{"nombre": "F", "unos": [1], "indiferentes": [2]}]),
                   _xor_nand().datos_planos())
    assert r.veredicto == "correcto"


def _con_bucle():
    d = DigitalDesign("b")
    a = d.add_input()
    d.rename(a, "A")
    g1, g2 = d.add_gate("NAND"), d.add_gate("NAND")
    d.connect("A", g1, 0)
    d.connect(g2, g1, 1)
    d.connect(g1, g2, 0)
    d.connect("A", g2, 1)
    o = d.add_output()
    d.connect(g1, o, 0)
    return d


def _pin_suelto():
    d = DigitalDesign("s")
    a = d.add_input()
    d.rename(a, "A")
    g = d.add_gate("AND")
    d.connect("A", g, 0)
    o = d.add_output()
    d.connect(g, o, 0)
    return d


def _biestable():
    d = DigitalDesign("q")
    a, b = d.add_input(), d.add_input()
    d.rename(a, "A")
    d.rename(b, "B")
    f = d.add_gate("DFF")
    d.connect("A", f, 0)
    d.connect("B", f, 1)
    o = d.add_output()
    d.connect(f, o, 0)
    return d


@pytest.mark.parametrize("diseno,texto", [
    (_con_bucle, "bucle"),
    (_pin_suelto, ""),
    (_biestable, "biestables"),
    (lambda: _xor_nand(("in1", "B")), "llamarse como una variable"),
    (lambda: _xor_nand(("A", "C")), "llamarse como una variable"),
])
def test_ilegible(diseno, texto):
    r = E.corregir(_ej(), diseno().datos_planos())
    assert r.veredicto == "ilegible" and r.funcion_correcta is None
    assert texto in r.mensaje and r.pistas and r.digest


def test_salidas_por_nombre_con_varias():
    d = _xor_nand()
    (o,) = [k for k, e in d.elements.items() if e["type"] == "OUTPUT"]
    ej = _ej(salidas=[{"nombre": "F", "expresion": "A xor B"},
                      {"nombre": "G", "expresion": "A"}])
    r = E.corregir(ej, d.datos_planos())
    assert r.veredicto == "ilegible" and "llamarse como las del enunciado" in r.mensaje
    d.rename(o, "F")
    g = d.add_output()
    d.connect("A", g, 0)
    d.rename(g, "G")
    assert E.corregir(ej, d.datos_planos()).veredicto == "correcto"


def test_entrega_que_no_corresponde():
    with pytest.raises(ValidationError, match="se entrega como circuito"):
        E.corregir_expresion(_ej(), "A")
    with pytest.raises(ValidationError, match="se entrega como expresión"):
        E.corregir_circuito(_ej(entrega="expresion"), *_xor_nand().datos_planos())


# -- expresiones ------------------------------------------------------------------------------

def _ex(forma="libre", **kw):
    base = {"variables": ["A", "B", "C"], "entrega": "expresion",
            "salidas": [{"nombre": "F", "unos": [1, 3, 5, 7]}],
            "restricciones": {"forma": forma}}
    return _ej(**{**base, **kw})


@pytest.mark.parametrize("forma,texto,veredicto", [
    ("libre", "C", "correcto"),
    ("libre", "(A+B)C + A'B'C", "correcto"),
    ("sop", "(A+B)C + A'B'C", "incumple"),
    ("sop", "AC + A'C", "correcto"),
    ("sop_minima", "AC + A'C", "incumple"),
    ("sop_minima", "C", "correcto"),
    ("pos", "C(A+C)", "correcto"),
    ("pos_minima", "C(A+C)", "incumple"),
    ("pos", "C(A+A')", "incumple"),
    ("libre", "AB", "incorrecto"),
    ("libre", "C +", "ilegible"),
    ("libre", "C + D", "ilegible"),
    ("sop_minima", "0", "incorrecto"),
])
def test_expresiones(forma, texto, veredicto):
    assert E.corregir(_ex(forma), texto).veredicto == veredicto


def test_minima_con_indiferentes_y_constante():
    # F = Σm(0,1) + d(2,3) sobre A, B, C: la mínima es A' (usa los indiferentes)
    ej = _ex("sop_minima", salidas=[{"nombre": "F", "unos": [0, 1], "indiferentes": [2, 3]}])
    assert E.corregir(ej, "A'").veredicto == "correcto"
    r = E.corregir(ej, "A'B'")
    assert r.veredicto == "incumple" and "1 literal y 1 término" in r.pistas[1]
    uno = _ex("sop_minima", salidas=[{"nombre": "F", "tabla": "11111111"}])
    assert E.corregir(uno, "1").veredicto == "correcto"
    assert E.corregir(uno, "A + A'").veredicto == "incumple"


def test_minima_sin_certificar_falla_cerrado(monkeypatch):
    from academic_core.domain.digital.boolean import qm
    real = qm.quine_mccluskey

    def sin_certificar(*a, **k):
        import dataclasses
        return dataclasses.replace(real(*a, **k), certificado=False)
    monkeypatch.setattr(qm, "quine_mccluskey", sin_certificar)
    r = E.corregir(_ex("sop_minima"), "C")
    assert r.veredicto == "sin_verificar" and not r.correcto and r.pistas


def test_digest_determinista_y_sensible():
    ej = _ex("sop_minima")
    a, b = E.corregir(ej, "C"), E.corregir(ej, " C ")
    assert a.digest == b.digest
    assert E.corregir(ej, "A + C").digest != a.digest
    assert E.corregir(_ex("sop"), "C").digest != a.digest
    assert a.a_dict()["veredicto"] == "correcto"


# -- oráculo independiente: circuitos aleatorios -----------------------------------------------

_F = {"AND": lambda xs: int(all(xs)), "OR": lambda xs: int(any(xs)),
      "NAND": lambda xs: 1 - int(all(xs)), "NOR": lambda xs: 1 - int(any(xs)),
      "XOR": lambda xs: sum(xs) % 2, "XNOR": lambda xs: 1 - sum(xs) % 2,
      "NOT": lambda xs: 1 - xs[0]}


def _aleatorio(rng, n):
    """Circuito de puertas al azar sobre n entradas y su descripción para el oráculo."""
    d = DigitalDesign("r")
    nombres = list("ABCD"[:n])
    for v in nombres:
        d.rename(d.add_input(), v)
    fuentes = list(nombres)
    puertas = []
    for _ in range(rng.randint(1, 7)):
        t = rng.choice(list(_F))
        g = d.add_gate(t)
        if t != "NOT":
            d.set_arity(g, rng.choice((2, 2, 3)))
        k = d.elements[g]["n"] if t != "NOT" else 1
        ins = [rng.choice(fuentes) for _ in range(k)]
        for p, s in enumerate(ins):
            d.connect(s, g, p)
        fuentes.append(g)
        puertas.append((g, t, ins))
    o = d.add_output()
    d.connect(puertas[-1][0], o, 0)
    return d, nombres, puertas


def _oraculo(nombres, puertas, fila):
    n = len(nombres)
    val = {v: (fila >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}
    for g, t, ins in puertas:
        val[g] = _F[t]([val[s] for s in ins])
    return val[puertas[-1][0]]


def _profundidad(puertas):
    p = {}
    for g, _t, ins in puertas:
        p[g] = 1 + max((p.get(s, 0) for s in ins), default=0)
    return p[puertas[-1][0]]


@pytest.mark.parametrize("semilla", range(4))
def test_circuitos_aleatorios_frente_al_oraculo(semilla):
    rng = random.Random(1200 + semilla)
    cuenta = {"correctos": 0, "incorrectos": 0, "incumple": 0}
    for _ in range(150):
        n = rng.randint(1, 4)
        d, nombres, puertas = _aleatorio(rng, n)
        filas = 1 << n
        tabla = [_oraculo(nombres, puertas, f) for f in range(filas)]
        # objetivo: la tabla del circuito con algunas filas cambiadas y otras indiferentes
        objetivo = list(tabla)
        for f in range(filas):
            r = rng.random()
            if r < 0.15:
                objetivo[f] = 1 - objetivo[f]
            elif r < 0.3:
                objetivo[f] = "X"
        lim = rng.choice([None, len(puertas), len(puertas) - 1]) or None
        restr = {} if lim is None else {"max_puertas": lim}
        ej = E.cargar({"esquema": E.ESQUEMA, "id": "r", "variables": nombres,
                       "salidas": [{"nombre": "F",
                                    "tabla": "".join(str(x) for x in objetivo)}],
                       "restricciones": restr})
        r = E.corregir(ej, d.datos_planos())
        malas = [f for f in range(filas) if objetivo[f] != "X" and objetivo[f] != tabla[f]]
        assert r.funcion_correcta is (not malas)
        assert r.filas_erroneas == (("F", tuple(malas)),)
        if malas:
            c = r.contraejemplo
            assert (c.fila, c.esperado, c.dado) == (malas[0], objetivo[malas[0]], tabla[malas[0]])
            assert r.veredicto == "incorrecto"
            cuenta["incorrectos"] += 1
        else:
            esperado = "incumple" if lim is not None and len(puertas) > lim else "correcto"
            assert r.veredicto == esperado
            cuenta["correctos" if esperado == "correcto" else "incumple"] += 1
        assert r.medidas.puertas == len(puertas)
        assert r.medidas.niveles == _profundidad(puertas)
        assert r.medidas.fan_in_max == max(len(i) for _g, _t, i in puertas)
        assert dict(r.medidas.por_tipo) == {
            t: sum(1 for _g, x, _i in puertas if x == t) for t in {x for _g, x, _i in puertas}}
    assert min(cuenta.values()) >= 10, cuenta


# -- oráculo independiente: minimalidad por búsqueda exhaustiva -------------------------------

def _literales_minimos(unos, dc, n=3):
    """Menos literales (y luego términos) de una SOP que cubre ``unos`` sin tocar ceros:
    búsqueda exhaustiva sobre conjuntos de cubos (sin QM)."""
    cubos = []
    for c in itertools.product((0, 1, None), repeat=n):
        filas = {f for f in range(1 << n)
                 if all(b is None or ((f >> (n - 1 - k)) & 1) == b for k, b in enumerate(c))}
        if filas <= set(unos) | set(dc):
            cubos.append((sum(b is not None for b in c), filas))
    if not unos:
        return 0, 0
    lmin = min(lit for lit, _f in cubos)
    mejor = None
    for k in range(1, len(unos) + 1):
        for sel in itertools.combinations(cubos, k):
            if set(unos) <= set().union(*(f for _l, f in sel)):
                clave = (sum(lit for lit, _f in sel), k)
                mejor = clave if mejor is None else min(mejor, clave)
        # con k términos hacen falta al menos k·(menor literal) literales; si ya no se puede
        # mejorar, más términos tampoco (cota exacta: cada cubo tiene ≥ lmin literales)
        if mejor is not None and (k + 1) * lmin > mejor[0]:
            break
    return mejor


def test_minima_frente_a_busqueda_exhaustiva():
    """Todas las funciones de 3 variables sin indiferentes y 60 con indiferentes: el
    corrector acepta una SOP como mínima si y solo si su coste es el mínimo exhaustivo."""
    rng = random.Random(1299)
    casos = [(tuple(i for i in range(8) if m >> i & 1), ()) for m in range(256)]
    for _ in range(60):
        t = [rng.choice("01X") for _ in range(8)]
        casos.append((tuple(i for i, c in enumerate(t) if c == "1"),
                      tuple(i for i, c in enumerate(t) if c == "X")))
    for unos, dc in casos:
        ej = _ex("sop_minima", salidas=[{"nombre": "F", "unos": list(unos),
                                         "indiferentes": list(dc)}])
        canonica = " + ".join(
            "".join(v if (f >> (2 - k)) & 1 else v + "'" for k, v in enumerate("ABC"))
            for f in unos) or "0"
        r = E.corregir(ej, canonica)
        lits = 3 * len(unos)
        es_minima = (lits, len(unos)) == _literales_minimos(unos, dc)
        assert r.funcion_correcta is True
        assert r.veredicto == ("correcto" if es_minima else "incumple"), (unos, dc)
        if not es_minima:
            lm, tm = _literales_minimos(unos, dc)
            assert f"la mínima tiene {E._lt(lm, tm)}" in r.pistas[1], (unos, dc, r.pistas)


def test_minima_exige_tambien_los_terminos_con_indiferentes():
    """Con 4 variables e indiferentes hay empates en literales con distinto número de
    términos (búsqueda exhaustiva de los 3^16 pares función-indiferentes: 1920). Uno de
    ellos: Σm(2, 6, 7) + d(0, 3, 4, 5, 8, 9, 10, 12, 13, 14, 15). «A'C» (2 literales, 1
    término) es la mínima; «D' + B» (2 literales, 2 términos) hace la función, pero no es
    mínima. Mata la mutación que compara solo los literales."""
    ej = E.cargar({"esquema": E.ESQUEMA, "id": "empate", "variables": list("ABCD"),
                   "entrega": "expresion", "restricciones": {"forma": "sop_minima"},
                   "salidas": [{"nombre": "F", "unos": [2, 6, 7],
                                "indiferentes": [0, 3, 4, 5, 8, 9, 10, 12, 13, 14, 15]}]})
    assert E.corregir_expresion(ej, "A'C").veredicto == "correcto"
    r = E.corregir_expresion(ej, "D' + B")
    assert r.veredicto == "incumple" and r.funcion_correcta
