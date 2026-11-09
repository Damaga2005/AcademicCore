# SPDX-License-Identifier: MIT
"""CI-2, límite L10: diodos a tramos por encima de 8 diodos o 256 combinaciones.

Antes se rehusaba («el punto va por Newton sin pasos»). Ahora el estado se busca
como complementariedad lineal por Lemke (`tramos_lcp`) y se comprueba con el
mismo comprobador de hipótesis que la enumeración.

Oráculos:

* **diferencial contra la enumeración exhaustiva** (otro algoritmo): en circuitos
  aleatorios de hasta 6 diodos se fuerza el LCP (`TOPE_DIODOS = 0`) y se compara
  con lo que da enumerar todas las combinaciones: mismo estado y mismas
  tensiones si el estado es único; uno de los consistentes si no; inconsistente
  si la enumeración no encuentra ninguno;
* **forma cerrada** en cadenas de 20 a 40 diodos y en bancos de 12 Zener;
* la **unicidad** solo se afirma cuando la matriz es P (definida positiva).

No cubre: circuitos con dependientes por encima de 8 diodos (sin semidefinida no
hay prueba de inconsistencia: se rehúsa), ni tiempos garantizados.
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import tramos
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo, ModeloInconsistente, solve_piecewise,
)
from academic_core.domain.circuits.circuits.tramos_lcp import _lemke, _semidefinida
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def diodo(ref, a, k):
    return Component(ref, "D", q("0 V"), {"A": a, "K": k})


def _modelo(ref, rnd):
    t = rnd.choice(["IDEAL", "VGAMMA", "VGAMMA_RS", "ZENER"])
    if t == "IDEAL":
        return ModeloDiodo(ref, "IDEAL", F(0))
    if t == "VGAMMA":
        return ModeloDiodo(ref, "VGAMMA", F(rnd.choice([5, 6, 7]), 10))
    if t == "VGAMMA_RS":
        return ModeloDiodo(ref, "VGAMMA_RS", F(7, 10), F(rnd.choice([10, 50, 100])))
    return ModeloDiodo(ref, "ZENER", F(7, 10), vz=F(rnd.choice([2, 3, 5])))


def aleatorio(semilla):
    rnd = random.Random(semilla)
    n = rnd.randint(3, 6)
    nudos = ["0"] + [f"n{i}" for i in range(1, n + 1)]
    c = Circuit(f"azar{semilla}")
    c.add(comp("V1", "V", f"{rnd.choice([-12, -5, 3, 9, 15])} V", {"+": "n1", "-": "0"}))
    # un árbol de resistencias (todo nudo llega a masa sin diodos) y alguna más
    for i in range(2, n + 1):
        c.add(comp(f"R{i}", "R", f"{rnd.choice([100, 470, 1000, 2200])} ohm",
                   {"1": f"n{i}", "2": rnd.choice(nudos[:i])}))
    for j in range(rnd.randint(0, 2)):
        a, b = rnd.sample(nudos, 2)
        c.add(comp(f"R{90 + j}", "R", "1 kohm", {"1": a, "2": b}))
    if rnd.random() < 0.5:
        c.add(comp("V2", "V", f"{rnd.choice([2, 4, 6])} V",
                   {"+": rnd.choice(nudos[2:]), "-": "0"}))
    modelos = {}
    for d in range(1, rnd.randint(2, 6) + 1):
        a, k = rnd.sample(nudos, 2)
        c.add(diodo(f"D{d}", a, k))
        modelos[f"D{d}"] = _modelo(f"D{d}", rnd)
    return c, modelos


def _resultado(c, modelos):
    try:
        return "ok", solve_piecewise(c, modelos, Traza())
    except ModeloInconsistente as exc:
        return "inconsistente", exc
    except Exception as exc:  # noqa: BLE001 - se clasifica abajo
        return "otro", exc


def _consistentes(c, modelos):
    """Todos los estados consistentes, por enumeración directa."""
    import itertools
    refs = sorted(modelos)
    out = []
    for ts in itertools.product(*(tramos._estados_de(modelos[r]) for r in refs)):
        est = dict(zip(refs, ts))
        if all(e == "OFF" for e in ts):
            ok = tramos._prueba_todo_off(c, modelos, est, Traza())[0]
        else:
            ok = tramos._prueba_mixto(c, modelos, est, Traza())[0]
        if ok:
            out.append(est)
    return out


def _corrientes(c, modelos, est):
    """i(A→K) de cada diodo en el estado `est` (0 si está apagado)."""
    if all(e == "OFF" for e in est.values()):
        return {r: F(0) for r in modelos}
    _ok, _m, inf, sust = tramos._prueba_mixto(c, modelos, est, Traza())
    sol = tramos._mapea(c, modelos, est, inf, sust)
    return {r: sol.corrientes[r] for r in modelos}


def test_lcp_igual_que_la_enumeracion_en_circuitos_aleatorios(monkeypatch):
    comparados = unicos = 0
    for semilla in range(200):
        c, modelos = aleatorio(semilla)
        tipo_e, enum = _resultado(c, modelos)
        if tipo_e == "otro":
            continue  # la enumeración tampoco lo plantea (red degenerada)
        monkeypatch.setattr(tramos, "TOPE_DIODOS", 0)
        tipo_l, lcp = _resultado(c, modelos)
        monkeypatch.setattr(tramos, "TOPE_DIODOS", 8)
        assert tipo_l == tipo_e, (semilla, tipo_e, tipo_l, lcp)
        comparados += 1
        if tipo_e != "ok":
            continue
        assert lcp.metodo == "lcp" and enum.metodo == "enumeracion"
        if enum.alternativas == 0:
            unicos += 1
            assert lcp.estados == enum.estados, semilla
            for nudo, v in enum.solucion.tensiones.items():
                assert lcp.solucion.tensiones[nudo] == v, (semilla, nudo)
        else:
            todos = _consistentes(c, modelos)
            assert lcp.estados in todos, semilla
            if lcp.unicidad == "probada":
                # matriz P: el PUNTO es único; las etiquetas pueden diferir solo
                # en la frontera (i = 0 y v = Vγ a la vez): mismas corrientes
                for est in todos:
                    assert _corrientes(c, modelos, est) == _corrientes(
                        c, modelos, lcp.estados), (semilla, est)
    assert comparados == 200 and unicos >= 80, (comparados, unicos)


@pytest.mark.parametrize("n", [9, 20, 40])
def test_cadena_de_n_diodos_en_serie_forma_cerrada(n):
    c = Circuit("cadena")
    c.add(comp("V1", "V", "50 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "n0"}))
    modelos = {}
    for k in range(n):
        c.add(diodo(f"D{k}", f"n{k}", f"n{k + 1}" if k < n - 1 else "0"))
        modelos[f"D{k}"] = ModeloDiodo(f"D{k}", "VGAMMA", F(7, 10))
    sol = solve_piecewise(c, modelos, Traza())
    assert sol.metodo == "lcp"
    vd = F(7, 10) * n
    if vd < 50:
        assert set(sol.estados.values()) == {"ON"}
        assert sol.solucion.corrientes["D0"] == (50 - vd) / 1000
    else:
        assert set(sol.estados.values()) == {"OFF"}


def test_banco_de_12_zener_forma_cerrada():
    """V1 = 9 V; cada rama R_k + Z_k con Vz_k: rompe si 9 > Vz_k."""
    c = Circuit("zener")
    c.add(comp("V1", "V", "9 V", {"+": "a", "-": "0"}))
    modelos = {}
    for k in range(12):
        vz = F(k + 2, 1)
        c.add(comp(f"R{k}", "R", "1 kohm", {"1": "a", "2": f"m{k}"}))
        c.add(diodo(f"D{100 + k}", "0", f"m{k}"))   # cátodo arriba: polarización inversa
        modelos[f"D{100 + k}"] = ModeloDiodo(f"D{100 + k}", "ZENER", F(7, 10), vz=vz)
    sol = solve_piecewise(c, modelos, Traza())  # 3^12 = 531441 combinaciones
    assert sol.metodo == "lcp"
    for k in range(12):
        vz = F(k + 2)
        if 9 > vz:
            assert sol.estados[f"D{100 + k}"] == "BRK"
            assert sol.solucion.tensiones[f"m{k}"] == vz
            assert sol.solucion.corrientes[f"D{100 + k}"] == -(9 - vz) / 1000
        else:
            assert sol.estados[f"D{100 + k}"] == "OFF"


def test_unicidad_probada_con_rs_y_enumerada_en_paralelo():
    def red(rs, paralelo):
        c = Circuit("p")
        c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
        c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
        modelos = {}
        for k in range(10):
            c.add(diodo(f"D{k}", "b" if paralelo else f"b{k}", "0"))
            if not paralelo:
                c.add(comp(f"R{50 + k}", "R", "1 kohm", {"1": "b", "2": f"b{k}"}))
            modelos[f"D{k}"] = (ModeloDiodo(f"D{k}", "VGAMMA_RS", F(7, 10), F(rs)) if rs
                                else ModeloDiodo(f"D{k}", "VGAMMA", F(7, 10)))
        return c, modelos
    s1 = solve_piecewise(*red(10, True), Traza())
    assert s1.unicidad == "probada"
    s2 = solve_piecewise(*red(0, True), Traza())   # 10 Vγ ideales en paralelo
    # séptima ronda: antes "no_comprobada"; ahora se enumeran los estados del LCP.
    # A mano: vale uno cualquiera ON (los 10); con dos o más ON el reparto queda
    # indeterminado (fuentes ideales en paralelo) y, como en la enumeración, no cuenta
    assert s2.unicidad == "enumerada"
    assert s2.alternativas == 9
    assert sum(1 for e in s2.estados.values() if e == "ON") == 1
    e2 = solve_piecewise(*red(0, True), Traza(), exhaustivo=True)
    assert e2.alternativas == 9


def _con_dependiente(semilla):
    """El circuito aleatorio de siempre y, la mitad de las veces, una G que cruza
    dos nudos: M deja de ser semidefinida (la enumeración del LCP entra en juego)."""
    c, modelos = aleatorio(semilla)
    rnd = random.Random(1000 + semilla)
    if rnd.random() < 0.5:
        nudos = sorted({p for comp_ in c.components for p in comp_.pins.values()})
        a, b, cp, cn = (rnd.choice(nudos) for _ in range(4))
        if a != b and cp != cn:
            c.add(Component("G7", "G", q(f"{rnd.choice([-3, -1, 1, 3])} mS"),
                            {"+": a, "-": b}, {"cp": cp, "cn": cn}))
    return c, modelos


def test_estados_del_lcp_iguales_que_la_enumeracion_directa():
    """Séptima ronda. Diferencial: el conjunto de estados consistentes que da el LCP
    por ramas (poda por LP exacto, sin enumerar todo) contra el que da la enumeración
    directa (un DC por estado). 300 circuitos; en las dos medidas, 298 comparables
    (2 sin estado base: van a la enumeración)."""
    from academic_core.domain.circuits.circuits import tramos_lcp
    iguales = 0
    for semilla in range(300):
        c, modelos = _con_dependiente(semilla)
        try:
            lcp = tramos_lcp.estados_lcp(c, modelos)
        except UnsupportedElementError:
            continue
        clave = lambda lista: sorted(tuple(sorted(d.items())) for d in lista)  # noqa: E731
        assert clave(lcp) == clave(_consistentes(c, modelos)), semilla
        iguales += 1
    assert iguales >= 290, iguales


def test_frontera_de_zener_cuenta_dos_etiquetas_del_mismo_punto():
    """En el banco de 12 Zener, Vz = 9 V con 9 V: i = 0 y v = Vz a la vez; OFF y BRK
    cuadran (el mismo punto). A mano: 2 estados, el resto fijado por 9 ≷ Vz."""
    c = Circuit("zener")
    c.add(comp("V1", "V", "9 V", {"+": "a", "-": "0"}))
    modelos = {}
    for k in range(12):
        c.add(comp(f"R{k}", "R", "1 kohm", {"1": "a", "2": f"m{k}"}))
        c.add(diodo(f"D{100 + k}", "0", f"m{k}"))
        modelos[f"D{100 + k}"] = ModeloDiodo(f"D{100 + k}", "ZENER", F(7, 10), vz=F(k + 2))
    sol = solve_piecewise(c, modelos, Traza())
    assert (sol.unicidad, sol.alternativas) == ("enumerada", 1)


def test_inconsistente_por_rayo_con_semidefinida():
    """Nueve diodos ideales en paralelo con una fuente de 5 V: ninguno puede cumplir."""
    c = Circuit("imposible")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    modelos = {}
    for k in range(9):
        c.add(diodo(f"D{k}", "a", "0"))  # ideales en paralelo con la fuente: v = 5 > 0
        modelos[f"D{k}"] = ModeloDiodo(f"D{k}", "IDEAL", F(0))
    with pytest.raises(ModeloInconsistente):
        solve_piecewise(c, modelos, Traza())


def test_lemke_en_lcp_pequenos_con_solucion_conocida():
    # M = I: z = max(0, −q)
    assert _lemke([F(-1), F(2), F(-3)], [[F(int(i == j)) for j in range(3)] for i in range(3)],
                  100) == [F(1), F(0), F(3)]
    # M = [[2, 1], [1, 2]], q = (−5, −6): z = (4/3, 7/3)
    assert _lemke([F(-5), F(-6)], [[F(2), F(1)], [F(1), F(2)]], 100) == [F(4, 3), F(7, 3)]
    # sin solución: w = −1 + 0·z
    assert _lemke([F(-1)], [[F(0)]], 100) is None
    assert _semidefinida([[F(0)]], estricta=False)
    assert not _semidefinida([[F(1), F(2)], [F(2), F(1)]], estricta=False)


@pytest.mark.parametrize("n", [1, 3, 10])
def test_transitorio_con_n_diodos_en_serie_clava_en_t_estrella(n):
    """RC a 10 V con n diodos Vγ = 0,7 V en serie sobre C: clava en 0,7·n V.

    A mano: v_C = 10·(1 − e^{−t/τ}), τ = 1 ms, y t* = τ·ln(10/(10 − 0,7·n)).
    n = 10 va por el LCP. n = 1 es regresión de un defecto previo: tras el
    cruce, x(t*) llegaba redondeado a 50 cifras y el estado enclavado (τ = 0)
    se rehusaba por «movimiento» (con 5 V el redondeo caía justo y no se veía).
    """
    from decimal import Decimal

    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, Tramo, solve_con_diodos,
    )
    c = Circuit("clamp")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "d0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "d0", "2": "0"}))
    modelos = {}
    for k in range(n):
        c.add(diodo(f"D{k + 1}", f"d{k}", f"d{k + 1}" if k < n - 1 else "0"))
        modelos[f"D{k + 1}"] = ModeloDiodo(f"D{k + 1}", "VGAMMA", F(7, 10))
    sol = solve_con_diodos([Tramo(c, F(0), None)], "C1", modelos,
                           EstadoInicial("valor", F(0)), Traza())
    assert len(sol.tramos) == 2
    assert set(sol.tramos[1].estados.values()) == {"ON"}
    with con_precision():
        esperado = (Decimal(10) / (Decimal(10) - Decimal("0.7") * n)).ln() / 1000
    assert abs(Decimal(sol.tramos[0].t_fin) - esperado) < Decimal("1e-12")
    assert sol.evalua(F(10, 1000)) == Decimal("0.7") * n
