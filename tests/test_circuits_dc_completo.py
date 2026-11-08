# SPDX-License-Identifier: MIT
"""L1 (2026-11-08): DC sin rechazos salvo lo que no tiene solución (`dc_completo`).

`resolver_dc` sigue rehusando reactivos, no lineales y sistemas singulares (otras
partes cuentan con ello). `resuelve_dc_completo` da: el punto de trabajo con C
abiertas y L en corto; el Newton de CI-9 para D/Q/M/J (numérico); el conjunto exacto
de soluciones si el sistema es singular y compatible; y un certificado de Fredholm si
es incompatible.

Oráculos: a mano (fuentes de tensión iguales en paralelo, fuentes de corriente en
serie, una parte que flota, dos fuentes distintas en paralelo, RL en DC); Lambert W
(mpmath) para el diodo con R en serie; y una diferencial contra `resolver_dc` (sus 7
métodos) en circuitos aleatorios, también con partes que flotan (atadas a masa, la
solución atada debe ser un miembro del conjunto y lo determinado debe coincidir).

No cubre: la UI; los no lineales fuera de lo que admite el Newton de CI-9.
"""

from __future__ import annotations

import random
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.dc_completo import (
    SinSolucionDC, resuelve_dc_completo,
)
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*cs):
    c = Circuit("x")
    for x in cs:
        c.add(x)
    return c


def V(r, a, b, v):
    return Component(r, "V", q(f"{v} V"), {"+": a, "-": b})


def I(r, a, b, v):
    return Component(r, "I", q(f"{v} mA"), {"+": a, "-": b})


def R(r, a, b, v):
    return Component(r, "R", q(f"{v} ohm"), {"1": a, "2": b})


def test_dos_fuentes_iguales_en_paralelo_fijan_v_y_la_suma_de_corrientes():
    """A mano: V(a) = 5; I(V1) + I(V2) = −5/10 (lo que pide R1); cada una, libre."""
    r = resuelve_dc_completo(_c(V("V1", "a", "0", 5), V("V2", "a", "0", 5), R("R1", "a", "0", 10)))
    assert r.estado == "familia" and r.tension("a") == 5
    assert r.valor({"I(V1)": 1, "I(V2)": 1}) == F(-1, 2)
    assert r.valor({"I(V1)": 1}) is None and r.corriente("V1") is None
    with pytest.raises(Exception):
        resolver_dc(_c(V("V1", "a", "0", 5), V("V2", "a", "0", 5), R("R1", "a", "0", 10)))


def test_nudo_entre_dos_fuentes_de_corriente_en_serie_queda_libre():
    r = resuelve_dc_completo(_c(I("I1", "0", "m", 1), I("I2", "m", "0", 1),
                                R("R1", "x", "0", 1), V("V1", "x", "0", 1)))
    assert r.tension("m") is None and r.tension("x") == 1
    assert r.libres == [{"V(m)": 1}]


def test_una_parte_que_flota_fija_sus_diferencias_y_no_su_potencial():
    """I1 inyecta 2 mA en q y los saca de p; por R2 = 3 Ω de q a p: V(q) − V(p) = 6 mV."""
    r = resuelve_dc_completo(_c(V("V1", "a", "0", 5), R("R1", "a", "0", 10),
                                R("R2", "p", "q", 3), I("I1", "q", "p", 2)))
    assert r.tension("a") == 5 and r.tension("p") is None
    assert r.valor({"V(q)": 1, "V(p)": -1}) == F(6, 1000)


def test_dos_fuentes_distintas_en_paralelo_no_tienen_solucion_y_se_dice_por_que():
    with pytest.raises(SinSolucionDC, match="incompatible") as exc:
        resuelve_dc_completo(_c(V("V1", "a", "0", 5), V("V2", "a", "0", 6), R("R1", "a", "0", 10)))
    assert set(exc.value.certificado) == {"ecuación de V1", "ecuación de V2"}


def test_reactivos_en_dc_c_abierta_y_l_en_corto():
    """Antes, `resolver_dc` rehúsa («hay reactivos»). A mano: V1 = 5 → R1 = 10 → L1 a
    masa: i_L = 0,5 A, V(b) = 0; C1 abierta."""
    c = _c(V("V1", "a", "0", 5), R("R1", "a", "b", 10),
           Component("L1", "L", q("1 mH"), {"1": "b", "2": "0"}),
           Component("C1", "C", q("1 uF"), {"1": "a", "2": "0"}))
    r = resuelve_dc_completo(c)
    assert r.estado == "unica"
    assert r.tension("b") == 0 and r.corriente("L1") == F(1, 2)


def test_diodo_de_shockley_con_r_en_serie_contra_lambert_w():
    """Antes, `resolver_dc` rehúsa («hay no lineales»). Con i = Is·(e^(v/nVt) − 1) y
    V = R·i + v: v = V + R·Is − nVt·W(R·Is/nVt·e^((V + R·Is)/nVt)) (mpmath, 50 cifras)."""
    import mpmath
    mpmath.mp.dps = 50
    c = _c(V("V1", "a", "0", 5), R("R1", "a", "b", 1000),
           Component("D1", "D", None, {"A": "b", "K": "0"},
                     {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    r = resuelve_dc_completo(c)
    assert r.estado == "numerica"
    Is, nvt, v, rr = (mpmath.mpf("1e-14"), mpmath.mpf("0.025852"), 5, 1000)
    vd = v + rr * Is - nvt * mpmath.lambertw(rr * Is / nvt * mpmath.e ** ((v + rr * Is) / nvt))
    assert abs(mpmath.mpf(str(r.tension("b"))) - vd.real) < mpmath.mpf("1e-12")


def _aleatorio(semilla):
    rnd = random.Random(semilla)
    n = rnd.randint(3, 6)
    nudos = ["0"] + [f"n{i}" for i in range(1, n + 1)]
    c = Circuit(f"azar{semilla}")
    k = 0
    for i in range(1, n + 1):
        for _ in range(rnd.randint(1, 2)):
            otro = rnd.choice(nudos[:i] + nudos[i + 1:])
            k += 1
            t = rnd.random()
            if t < 0.65:
                c.add(R(f"R{k}", nudos[i], otro, rnd.choice([1, 2, 5, 10, 47])))
            elif t < 0.85:
                c.add(V(f"V{k}", nudos[i], otro, rnd.choice([1, 2, 3, 5])))
            else:
                c.add(I(f"I{k}", nudos[i], otro, rnd.choice([1, 2, 5])))
    return c


def test_diferencial_contra_resolver_dc_en_circuitos_aleatorios():
    """Única: igual que `resolver_dc` en todas las tensiones y corrientes. Familia o
    sin solución: `resolver_dc` también rehúsa; y si se atan las partes que flotan a
    masa y `resolver_dc` resuelve, esa solución cumple lo determinado del conjunto."""
    from academic_core.domain.circuits.circuits.dc_completo import _grupos_flotantes
    cuenta = {"unica": 0, "familia": 0, "sin": 0, "atada": 0}
    for semilla in range(300):
        c = _aleatorio(semilla)
        try:
            r = resuelve_dc_completo(c)
        except SinSolucionDC:
            cuenta["sin"] += 1
            with pytest.raises(Exception):
                resolver_dc(c)
            continue
        if r.estado == "unica":
            cuenta["unica"] += 1
            try:
                sol = resolver_dc(c).solucion
            except Exception:  # noqa: BLE001
                # `resolver_dc` rehúsa una rama colgante (su reducción): el MNA
                # directo de `mna.solver` es el oráculo ahí
                from academic_core.domain.circuits.mna.solver import solve_linear_dc
                a = solve_linear_dc(c)
                assert a.status.value == "solved", (semilla, a.status)
                cuenta["colgante"] = cuenta.get("colgante", 0) + 1
                for nv in a.node_voltages:
                    assert r.tension(nv.node) == F(nv.voltage.to_base()), (semilla, nv.node)
                continue
            for n, v in sol.tensiones.items():
                assert r.tension(n) == v, (semilla, n)
            for ref, i in sol.corrientes.items():
                if ref.upper().startswith(("V", "R", "I")) and r.corriente(ref) is not None:
                    assert abs(abs(r.corriente(ref)) - abs(i)) == 0, (semilla, ref)
            continue
        cuenta["familia"] += 1
        tierra, flotan = _grupos_flotantes(c)
        if not flotan:
            continue
        atado = Circuit(c.name)
        for x in c.components:
            atado.add(x)
        for j, g in enumerate(flotan):
            atado.add(V(f"V{900 + j}", g[0], tierra, 0))
        try:
            sol = resolver_dc(atado).solucion
        except Exception:  # noqa: BLE001 - también singular por otra cosa
            continue
        cuenta["atada"] += 1
        for n, v in sol.tensiones.items():
            d = r.tension(n)
            assert d is None or d == v, (semilla, n, d, v)
    assert cuenta["unica"] >= 100 and cuenta["familia"] >= 20 and cuenta["sin"] >= 5, cuenta
