# SPDX-License-Identifier: MIT
"""CI-AN-44: etapas KHN (biquad de variable de estado con sumador) que sintetiza ``disena_filtro``.

Oráculo independiente: las **ecuaciones nodales del KHN escritas a mano** en ``mpmath`` (50
dígitos) a partir de los valores de componentes que devuelve el diseño, con op-amps ideales
(cortocircuito virtual y corriente de entrada nula). No usa la ``H(s)`` cerrada del módulo
(``filtros_topologias``), ni ``solve_ac``, ni el MNA del motor. Topología (la del netlist de
``filtros_topologias``): sumador no inversor ``Ra`` (entrada → p1), ``Rb`` (PB → p1), ``Rk1``
(PBj → n1), ``Rk2`` (PA → n1); dos integradores inversores ``Ri·C`` (PA → PB → PBj); sumador
de salida inversor ``−Rs·(V_PA/RH + V_PB/RB + V_PBj/RL)``.

Del sistema nodal se obtiene el **denominador** como ``det A(s)``, interpolado en tres puntos
(es un polinomio de grado 2, porque solo hay dos condensadores). De él se miden ``ω₀`` y ``Q``, y
se comparan con la especificación de la etapa (``etapa.f0``, ``etapa.q``) y con la ``H(jω)``
declarada (``etapa.tf``). También se comprueba la forma del numerador: ceros en ``±j·ω_z`` en
el notch, numerador ``s²`` en el paso alto, ``s`` en el paso banda y constante en el paso bajo.

Alcance: op-amp ideal; valores de componentes exactos (sin serie E). Lo que cubren estas
pruebas: los diseños de Chebyshev II y elíptico (paso bajo, alto, banda y rechazo), el
Butterworth de orden 8 con ``alta_q="khn"`` y el rechazo de banda ancho con ``Q < 1``.
"""

from __future__ import annotations

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.filtros import disena_filtro

mp.mp.dps = 50
LP = dict(fp="1000", fs="2000", ap_db="1", as_db="40")
HP = dict(fp="2000", fs="1000", ap_db="1", as_db="40", respuesta="paso_alto")
BP = dict(fs="600", fp="900", fp2="1100", fs2="1650", ap_db="1", as_db="40", respuesta="paso_banda")
BS = dict(fp="600", fs="900", fs2="1100", fp2="1650", ap_db="1", as_db="40", respuesta="rechazo_banda")
BP_ESTRECHO = dict(fs="900", fp="997.5", fp2="1002.5", fs2="1111.11", ap_db="1", as_db="40",
                   respuesta="paso_banda")
BS_ANCHO = dict(fp="100", fs="800", fs2="1250", fp2="10000", ap_db="1", as_db="20", respuesta="rechazo_banda")


def _m(x):
    return mp.mpf(str(x))


def nodal(v: dict, s):
    """Sistema A·x = b del KHN; x = [V_p1, V_PA, V_PB, V_PBj, V_out], entrada 1 V."""
    g = {k: 1 / _m(x) for k, x in v.items() if k.startswith("R")}
    c1, c2 = _m(v["C1"]), _m(v["C2"])
    A = mp.matrix(5, 5)
    b = mp.matrix(5, 1)
    # nudo p1 (no inversor del sumador): (Vi − Vp1)Ga + (V_PB − Vp1)Gb = 0
    A[0, 0], A[0, 2], b[0] = -(g["Ra"] + g["Rb"]), g["Rb"], -g["Ra"]
    # nudo n1 = Vp1 (cortocircuito virtual): (V_PBj − Vp1)Gk1 + (V_PA − Vp1)Gk2 = 0
    A[1, 0], A[1, 3], A[1, 1] = -(g["Rk1"] + g["Rk2"]), g["Rk1"], g["Rk2"]
    # integrador 1 (inversor a masa): V_PA·Gi1 + s·C1·V_PB = 0
    A[2, 1], A[2, 2] = g["Ri1"], s * c1
    # integrador 2: V_PB·Gi2 + s·C2·V_PBj = 0
    A[3, 2], A[3, 3] = g["Ri2"], s * c2
    # sumador de salida (inversor a masa): Σ V_X·G_X + V_out·Gs = 0
    A[4, 1], A[4, 2], A[4, 3], A[4, 4] = g.get("RH", 0), g.get("RB", 0), g.get("RL", 0), g["Rs"]
    return A, b


def h_nodal(v, s):
    A, b = nodal(v, s)
    return mp.lu_solve(A, b)[4]


def den_nodal(v):
    """det A(s) = a2·s² + a1·s + a0, interpolado en s = 0, 1, −1 (exacto para grado 2)."""
    d0, d1, dm = (mp.det(nodal(v, mp.mpf(x))[0]) for x in (0, 1, -1))
    return (d1 + dm) / 2 - d0, (d1 - dm) / 2, d0


def h_declarada(etapa, s):
    num = [_m(c) for c in etapa.tf.num.coeffs]
    den = [_m(c) for c in etapa.tf.den.coeffs]
    return mp.polyval(num, s) / mp.polyval(den, s)


def etapas_khn():
    casos = []
    for tipo in ("chebyshev2", "eliptico"):
        for nombre, kw in (("pb", LP), ("pa", HP), ("pbanda", BP), ("rechazo", BS)):
            casos.append((f"{tipo}-{nombre}", tipo, kw))
    casos += [("cheby1-8-pb-khn", "chebyshev1", dict(LP, n=8, alta_q="khn")),
              ("cheby1-8-pa-khn", "chebyshev1", dict(HP, n=8, alta_q="khn")),
              ("butter-pbanda-q>50", "butterworth", BP_ESTRECHO),
              ("rechazo-ancho-q<1", "butterworth", BS_ANCHO)]
    salida = []
    for ident, tipo, kw in casos:
        filtro = disena_filtro(tipo, **kw)
        for i, e in enumerate(filtro.etapas):
            if e.topologia == "khn":
                salida.append(pytest.param(e, id=f"{ident}-etapa{i}"))
    return salida


ETAPAS = etapas_khn()


def test_hay_etapas_khn_de_todas_las_formas_y_con_q_menor_que_1():
    formas = {p.values[0].forma for p in ETAPAS}
    assert {"pb", "pa", "pbanda", "notch"} <= formas, formas
    assert any(p.values[0].q < 1 for p in ETAPAS)
    assert len(ETAPAS) >= 20


@pytest.mark.parametrize("etapa", ETAPAS)
def test_w0_y_q_del_nodal_a_mano_coinciden_con_la_especificacion(etapa):
    a2, a1, a0 = den_nodal(etapa.magnitudes)
    w0 = mp.sqrt(a0 / a2)                     # det A(s) puede tener signo global negativo
    q = w0 / (a1 / a2)
    assert abs(w0 / (2 * mp.pi * _m(etapa.f0)) - 1) < mp.mpf("1e-25")
    assert abs(q / _m(etapa.q) - 1) < mp.mpf("1e-25")


@pytest.mark.parametrize("etapa", ETAPAS)
def test_h_del_nodal_a_mano_es_la_declarada_y_su_numerador_tiene_la_forma(etapa):
    w0 = 2 * mp.pi * _m(etapa.f0)
    puntos = [mp.mpc(0, w0 * _m(x)) for x in ("0.03", "0.5", "1", "1.7", "40")]
    pares = [(h_nodal(etapa.magnitudes, s), h_declarada(etapa, s)) for s in puntos]
    escala = max(abs(hd) for _, hd in pares)   # en el cero del notch |H| ≈ 1e-49: escala común
    for (hn, hd), s in zip(pares, puntos):
        assert abs(hn - hd) <= mp.mpf("1e-25") * escala, s
    # numerador N(s) = H(s)·D(s) con D del nodal: grado 2, se recupera en s = 0, 1, −1
    a2, a1, a0 = den_nodal(etapa.magnitudes)
    D = lambda s: a2 * s * s + a1 * s + a0
    n = [h_nodal(etapa.magnitudes, mp.mpf(x)) * D(mp.mpf(x)) for x in (0, 1, -1)]
    n2, n1, n0 = (n[1] + n[2]) / 2 - n[0], (n[1] - n[2]) / 2, n[0]
    escala = max(abs(n2) * w0 * w0, abs(n1) * w0, abs(n0))
    pequeno = lambda c: abs(c) <= mp.mpf("1e-25") * escala
    if etapa.forma == "pb":
        assert pequeno(n2 * w0 * w0) and pequeno(n1 * w0)
    elif etapa.forma == "pa":
        assert pequeno(n1 * w0) and pequeno(n0)
    elif etapa.forma == "pbanda":
        assert pequeno(n2 * w0 * w0) and pequeno(n0)
    elif etapa.forma == "notch":
        assert pequeno(n1 * w0)
        wz = mp.sqrt(n0 / n2)
        assert abs(wz / (2 * mp.pi * _m(etapa.fz)) - 1) < mp.mpf("1e-25")
    else:
        pytest.fail(f"forma no prevista en el KHN: {etapa.forma}")


@pytest.mark.parametrize("etapa", ETAPAS[:4])
def test_escalado_de_impedancia_no_cambia_h(etapa):
    """Metamórfica: R·α y C/α dejan H(s) igual (oráculo nodal, no el módulo)."""
    alfa = mp.mpf("7.3")
    v2 = {k: (_m(x) * alfa if k.startswith("R") else _m(x) / alfa) for k, x in etapa.magnitudes.items()}
    s = mp.mpc(0, 2 * mp.pi * _m(etapa.f0) * mp.mpf("0.8"))
    h1 = h_nodal(etapa.magnitudes, s)
    assert abs(h_nodal(v2, s) - h1) <= mp.mpf("1e-30") * abs(h1)
