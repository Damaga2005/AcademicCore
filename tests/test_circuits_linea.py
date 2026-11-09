# SPDX-License-Identifier: MIT
"""L15 (2026-11-09): el modelo de línea (`circuits/linea.py`).

Oráculos: fórmulas a mano (R = L/(γS), momentos con y sin reactancia), una escalera
propia en complejos de mpmath (otra implementación que el MNA de `solve_fasorial`)
para `caida_circuito`, relaciones metamórficas (R ∝ 1/S, superposición de los
momentos, la aproximación tiende a la escalera cuando la carga se hace pequeña) y la
sección elegida contra la anterior de la lista.

No cubre: tablas del REBT (ITC-BT-06/07/19), γ por temperatura, criterios térmico y
de cortocircuito (no están en el módulo), la UI.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits import linea as L
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp = pytest.importorskip("mpmath")
F = Fraction
TRI = [(20000, F(8, 10), 100), (10000, F(9, 10), 150)]


def test_resistencia_exacta():
    assert L.resistencia(50, 10, 56) == F(50, 560)
    assert L.resistencia(F(1000), F(5, 2), 35) == F(1000) / (35 * F(5, 2))


def test_momentos_monofasica_a_mano():
    c = L.caida_momentos("monofasica", 230, [(5000, 1, 50)], 10, 56)
    esperado = Decimal(2 * 5000 * 50) / Decimal(560 * 230)
    assert abs(c.caida_v - esperado) < Decimal("1e-25")
    assert abs(c.caida_pct - 100 * esperado / 230) < Decimal("1e-25")


def test_momentos_trifasica_con_reactancia_a_mano():
    with mp.workdps(40):
        def term(p, cf, d):
            tg = mp.sqrt(1 - mp.mpf(cf) ** 2) / mp.mpf(cf)
            return p * (mp.mpf(d) / (56 * 16) + mp.mpf("0.08") * d / 1000 * tg)
        ref = sum(term(p, cf.numerator / mp.mpf(cf.denominator), d) for p, cf, d in TRI) / 400
        c = L.caida_momentos("trifasica", 400, TRI, 16, 56, F(8, 100))
        assert abs(mp.mpf(str(c.caida_v)) - ref) < mp.mpf("1e-25")


def test_superposicion_y_seccion_inversa():
    a = L.caida_momentos("trifasica", 400, TRI[:1], 16, 56).caida_v
    b = L.caida_momentos("trifasica", 400, TRI[1:], 16, 56).caida_v
    ab = L.caida_momentos("trifasica", 400, TRI, 16, 56).caida_v
    assert abs(a + b - ab) < Decimal("1e-25")
    doble = L.caida_momentos("trifasica", 400, TRI, 32, 56).caida_v
    assert abs(2 * doble - ab) < Decimal("1e-25")      # sin X, ΔU ∝ 1/S
    cap = L.caida_momentos("trifasica", 400, [L.Carga.de(20000, F(8, 10), 100, False)], 16, 56, F(8, 100))
    ind = L.caida_momentos("trifasica", 400, [L.Carga.de(20000, F(8, 10), 100, True)], 16, 56, F(8, 100))
    assert cap.caida_v < a < ind.caida_v               # la capacitiva compensa


def _escalera(sistema, u, cargas, s, g, x, f=50):
    """Escalera propia: por fase (trifásica, U/√3 y P/3), cargas Z = U²/S*, nudos
    resueltos por admitancias (sistema tridiagonal con mp.lu_solve)."""
    w = 2 * mp.pi * f  # noqa: F841  (las X van dadas en Ω/km, no hace falta ω)
    x = mp.mpf(F(x).numerator) / F(x).denominator
    vueltas, uf = (2, mp.mpf(u)) if sistema == "monofasica" else (1, mp.mpf(u) / mp.sqrt(3))
    cs = sorted(cargas, key=lambda c: c[2])
    n = len(cs)
    zt, yl, d0 = [], [], 0
    for p, cf, d in cs:
        cf = mp.mpf(cf.numerator) / cf.denominator if isinstance(cf, Fraction) else mp.mpf(cf)
        zt.append(vueltas * ((mp.mpf(d) - d0) / (g * s) + 1j * x * (mp.mpf(d) - d0) / 1000))
        pf = mp.mpf(p) if sistema == "monofasica" else mp.mpf(p) / 3
        sa = pf / cf
        z = uf ** 2 / sa * (cf + 1j * mp.sqrt(1 - cf ** 2))
        yl.append(1 / z)
        d0 = mp.mpf(d)
    a = mp.matrix(n, n)
    b = mp.matrix(n, 1)
    for i in range(n):
        a[i, i] = 1 / zt[i] + yl[i] + (1 / zt[i + 1] if i + 1 < n else 0)
        if i:
            a[i, i - 1] = -1 / zt[i]
        if i + 1 < n:
            a[i, i + 1] = -1 / zt[i + 1]
    b[0] = uf / zt[0]
    v = mp.lu_solve(a, b)
    k = 1 if sistema == "monofasica" else mp.sqrt(3)
    return [abs(v[i]) * k for i in range(n)]


@pytest.mark.parametrize("sistema,u,cargas,s,x", [
    ("monofasica", 230, [(5000, 1, 50)], 10, 0),
    ("monofasica", 230, [(3000, F(9, 10), 20), (2000, F(8, 10), 45)], 6, F(1, 10)),
    ("trifasica", 400, TRI, 16, F(8, 100)),
])
def test_caida_circuito_contra_escalera_propia(sistema, u, cargas, s, x):
    with mp.workdps(40):
        e = L.caida_circuito(sistema, u, cargas, s, 56, x)
        ref = _escalera(sistema, u, cargas, s, 56, x)
        for (d, v), r in zip(sorted(e.tensiones_v.items()), ref):
            assert abs(mp.mpf(str(v)) - r) < mp.mpf("1e-25") * r, (d, v, r)


def test_la_aproximacion_tiende_a_la_escalera_con_carga_pequena():
    """Con P → 0, la caída exacta y la de momentos coinciden a primer orden: el error
    relativo baja como P (se mide al dividir P por 10 dos veces)."""
    errs = []
    for k in (1, 10, 100):
        cargas = [(F(20000, k), F(8, 10), 100), (F(10000, k), F(9, 10), 150)]
        m = L.caida_momentos("trifasica", 400, cargas, 16, 56, F(8, 100)).caida_v
        e = L.caida_circuito("trifasica", 400, cargas, 16, 56, F(8, 100)).caida_v
        errs.append(abs(m - e) / e)
    assert errs[0] > errs[1] > errs[2]
    assert Decimal(5) < errs[0] / errs[1] < Decimal(20) and Decimal(5) < errs[1] / errs[2] < Decimal(20)


def test_seccion_por_caida():
    s = L.seccion_por_caida("trifasica", 400, TRI, 56, F(1, 2), F(8, 100))
    assert s.normalizada_mm2 == 120 and s.caida.caida_pct <= Decimal("0.5")
    anterior = L.SECCIONES_IEC[L.SECCIONES_IEC.index(s.normalizada_mm2) - 1]
    assert L.caida_momentos("trifasica", 400, TRI, anterior, 56, F(8, 100)).caida_pct > Decimal("0.5")
    assert Decimal(anterior.numerator) / anterior.denominator < s.calculada_mm2 <= s.normalizada_mm2


def test_rechazos():
    with pytest.raises(EntradaInvalida, match="sistema"):
        L.caida_momentos("bifasica", 230, [(1, 1, 1)], 1, 56)
    with pytest.raises(EntradaInvalida, match="cos"):
        L.Carga.de(1000, F(11, 10), 10)
    with pytest.raises(EntradaInvalida, match="float"):
        L.resistencia(1.5, 1, 56)
    with pytest.raises(EntradaInvalida, match="ninguna sección"):
        L.seccion_por_caida("trifasica", 400, [(100000, F(1, 2), 2000)], 56, F(1, 10), F(4, 10))
    with pytest.raises(EntradaInvalida, match="sin cargas"):
        L.caida_momentos("monofasica", 230, [], 1, 56)


# --- 2026-11-09: criterios térmico y de cortocircuito (datos normativos del que llama) ---

def test_intensidad_a_mano():
    # monofásica: 4600 W, 230 V, cos φ 1 → 20 A; trifásica: 400 V, cos φ 0,8, 30 kW → 30000/(√3·320)
    assert L.intensidad("monofasica", 230, 4600, 1) == 20
    with mp.workdps(50):
        ref = mp.mpf(30000) / (mp.sqrt(3) * 400 * mp.mpf("0.8"))
        assert abs(mp.mpf(str(L.intensidad("trifasica", 400, 30000, "0.8"))) - ref) < mp.mpf("1e-45")
    with pytest.raises(EntradaInvalida, match="cos"):
        L.intensidad("monofasica", 230, 100, "1.2")


def test_cortocircuito_adiabatico_a_mano_y_escala_con_raiz_de_t():
    # 10 kA, 0,1 s, k = 115 (dado por quien llama): S = 10000·√0,1/115 = 27,49… → 35 mm²
    s = L.seccion_por_cortocircuito(10000, "0.1", 115)
    with mp.workdps(50):
        assert abs(mp.mpf(str(s.calculada_mm2)) - 10000 * mp.sqrt(mp.mpf("0.1")) / 115) < mp.mpf("1e-45")
    assert s.normalizada_mm2 == 35
    # metamórfica: t × 4 → S × 2 exacto
    s4 = L.seccion_por_cortocircuito(10000, "0.4", 115)
    with mp.workdps(60):
        assert abs(mp.mpf(str(s4.calculada_mm2)) - 2 * mp.mpf(str(s.calculada_mm2))) < mp.mpf("1e-45")
    # más de 630 mm²: sin normalizada
    assert L.seccion_por_cortocircuito(10 ** 6, 1, 100).normalizada_mm2 is None


def test_termico_con_tabla_del_que_llama():
    tabla = {"1.5": 15, "2.5": 21, 4: 27, 6: 36}      # ilustrativa, no del REBT
    assert L.seccion_por_intensidad(20, tabla).normalizada_mm2 == F(5, 2)
    assert L.seccion_por_intensidad(21, tabla).normalizada_mm2 == F(5, 2)   # I_z = I_b vale
    assert L.seccion_por_intensidad(Decimal("21.0001"), tabla).normalizada_mm2 == 4
    assert L.seccion_por_intensidad(40, tabla).normalizada_mm2 is None
    with pytest.raises(EntradaInvalida, match="tabla"):
        L.seccion_por_intensidad(10, {})


def test_perdidas_y_la_que_manda():
    r = L.resistencia(100, 10, 56)                     # 100/(56·10) Ω
    # 2·R·I² = 800·5/28 = 1000/7 (no decimal: 50 cifras)
    assert abs(F(L.perdidas("monofasica", 20, r)) - 2 * 400 * r) < F(1, 10 ** 46)
    assert abs(F(L.perdidas("trifasica", 20, r)) - 3 * 400 * r) < F(1, 10 ** 46)
    caida = L.seccion_por_caida("monofasica", 230, [(4600, 1, 30)], 56, 3)
    termico = L.seccion_por_intensidad(20, {"2.5": 21, 4: 27, 6: 36, 10: 50})
    cc = L.seccion_por_cortocircuito(3000, "0.1", 115)
    m = L.seccion_minima(caida=caida, intensidad=termico, cortocircuito=cc)
    esperada = max(caida.normalizada_mm2, termico.normalizada_mm2, cc.normalizada_mm2)
    assert m.normalizada_mm2 == esperada
    assert m.por_criterio[m.manda].normalizada_mm2 == esperada
    with pytest.raises(EntradaInvalida, match="intensidad"):
        L.seccion_minima(caida=caida, intensidad=L.seccion_por_intensidad(99, {4: 27}))
