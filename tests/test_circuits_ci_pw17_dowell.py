# SPDX-License-Identifier: MIT
"""CI-PW-17: factor de Dowell (pérdidas de cobre con ``m`` capas) en ``calc_perdidas_magneticos``.

La fórmula cerrada de Dowell **no** se usa como oráculo de sí misma. Los oráculos
parten de la **ecuación de difusión** del campo en cada capa, ``H'' = γ²H`` con
``γ = (1+j)/δ``:

1. ``mpmath`` (40 dígitos): ``H(x) = [a₀·sinh γ(h−x) + a₁·sinh γx]/sinh γh`` (forma
   hiperbólica, distinta de la exponencial del módulo) y la pérdida de la capa como
   ``∫|H'|²dx`` con ``mp.quad``; ``F_R = (1/m)·Σ_p ∫|H'|²`` con las condiciones de
   contorno ``H(0) = p−1``, ``H(h) = p`` (la corriente de cada capa sube el campo en 1).
2. ``scipy``: la misma ecuación como problema de contorno por **diferencias finitas**
   (sin solución analítica), tolerancia relativa 1e-5.

Además, una comprobación de la fórmula cerrada escrita aparte en ``mpmath`` (no es
independiente del modelo, sí de la implementación en ``Decimal`` y de su cancelación
numérica para ``Δ`` muy pequeño), límites (``Δ → 0`` ⇒ 1; ``m = 1`` ⇒ solo efecto
pelicular; asintótico para ``Δ`` grande) y entradas inválidas.

Alcance: 1-D, sinusoidal, capas que llenan el ancho de la ventana, sin entrehierro
cercano ni efecto 2-D; el hilo redondo se trata por espesor equivalente ``d·√(π/4)`` y
porosidad ``η`` (aproximación de Dowell). No cubre armónicos ni formas no sinusoidales.
"""

from __future__ import annotations

import mpmath as mp
import numpy as np
import pytest
from scipy.linalg import solve_banded

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.magneticos import (
    calc_perdidas_magneticos,
    factor_dowell,
)

mp.mp.dps = 40
MP = mp.mpf
D = lambda x: MP(str(x))                 # Decimal/str → mpf sin pasar por float


def fr_difusion_mp(delta, m):
    """F_R por integral de la ecuación de difusión, forma hiperbólica (x en unidades de h)."""
    g = mp.mpc(1, 1) * MP(delta)
    tot = MP(0)
    for p in range(1, m + 1):
        a0, a1 = MP(p - 1), MP(p)
        dH = lambda x: g * (-a0 * mp.cosh(g * (1 - x)) + a1 * mp.cosh(g * x)) / mp.sinh(g)
        tot += mp.quad(lambda x: abs(dH(x)) ** 2, mp.linspace(0, 1, 9))
    return tot / m


def fr_fd(delta, m, n=6000):
    """F_R por diferencias finitas de ``H'' = (jΔ·√2... )``: ``H'' = γ²H`` con ``γh = (1+j)Δ``."""
    g2 = (1 + 1j) ** 2 * float(delta) ** 2          # (γh)² = 2jΔ²
    h = 1.0 / n
    tot = 0.0
    for p in range(1, m + 1):
        ab = np.zeros((3, n - 1), dtype=complex)
        ab[0, 1:] = 1
        ab[1, :] = -2 - g2 * h * h
        ab[2, :-1] = 1
        rhs = np.zeros(n - 1, dtype=complex)
        rhs[0] -= p - 1
        rhs[-1] -= p
        H = np.concatenate(([p - 1], solve_banded((1, 1), ab, rhs), [p]))
        dH = np.diff(H) / h
        tot += float(np.sum(np.abs(dH) ** 2) * h)
    return tot / m


def fr_cerrada_mp(delta, m):
    d = MP(delta)
    pel = d * (mp.sinh(2 * d) + mp.sin(2 * d)) / (mp.cosh(2 * d) - mp.cos(2 * d))
    prox = d * 2 * (m * m - 1) / 3 * (mp.sinh(d) - mp.sin(d)) / (mp.cosh(d) + mp.cos(d))
    return pel + prox


def _rel(a, b):
    return abs(a - b) / abs(b)


DELTAS = ["0.05", "0.3", "0.478513", "1", "1.8965", "3", "6"]


@pytest.mark.parametrize("m", [1, 2, 3, 5, 8])
@pytest.mark.parametrize("delta", DELTAS)
def test_dowell_contra_la_ecuacion_de_difusion_mpmath(delta, m):
    fr, _, _ = factor_dowell(__import__("decimal").Decimal(delta), m)
    assert _rel(D(fr), fr_difusion_mp(delta, m)) < MP("1e-20"), (delta, m)


@pytest.mark.parametrize("m,delta", [(1, "1"), (3, "0.6"), (6, "1.9"), (10, "2.5"), (4, "5")])
def test_dowell_contra_diferencias_finitas_de_la_difusion(m, delta):
    fr, _, _ = factor_dowell(__import__("decimal").Decimal(delta), m)
    assert _rel(float(fr), fr_fd(delta, m)) < 1e-5, (m, delta)


@pytest.mark.parametrize("delta", ["1e-25", "1e-12", "1e-6", "0.001", "0.7", "40", "300"])
@pytest.mark.parametrize("m", [1, 4])
def test_implementacion_decimal_contra_formula_en_mpmath(delta, m):
    # cubre la cancelación de sinhΔ−sinΔ ~ Δ³/3 y el desbordamiento de cosh con Δ grande
    mp.mp.dps = 120
    try:
        esp = fr_cerrada_mp(delta, m)
    finally:
        mp.mp.dps = 40
    fr, _, _ = factor_dowell(__import__("decimal").Decimal(delta), m)
    assert _rel(MP(str(fr)), esp) < MP("1e-40"), (delta, m)


def test_limites():
    from decimal import Decimal
    # Δ → 0: F_R → 1 con cualquier m
    for m in (1, 7):
        fr, _, _ = factor_dowell(Decimal("1e-8"), m)
        assert abs(fr - 1) < Decimal("1e-15")
    # m = 1: no hay proximidad
    fr, pel, prox = factor_dowell(Decimal(2), 1)
    assert prox == 0 and fr == pel
    # Δ grande: F_R ≈ Δ·(1 + (2/3)(m²−1))
    fr, _, _ = factor_dowell(Decimal(200), 5)
    assert abs(fr / (200 * (1 + Decimal(2) / 3 * 24)) - 1) < Decimal("0.01")
    # monotonía: más capas, más pérdidas; más Δ, más pérdidas
    assert factor_dowell(Decimal(1), 3)[0] < factor_dowell(Decimal(1), 4)[0]
    assert factor_dowell(Decimal(1), 3)[0] < factor_dowell(Decimal("1.5"), 3)[0]


@pytest.mark.parametrize("delta", ["0", "-1", "1e-31"])
def test_delta_fuera_de_rango_se_rechaza(delta):
    from decimal import Decimal
    with pytest.raises(EntradaInvalida):
        factor_dowell(Decimal(delta), 2)


@pytest.mark.parametrize("m", [0, -1, 1.5, "2", True, None])
def test_capas_invalidas(m):
    from decimal import Decimal
    with pytest.raises(EntradaInvalida):
        factor_dowell(Decimal(1), m)


# -- a través de la calculadora: δ de la piel y la geometría ------------------------------------

MU0 = 4 * mp.pi * MP("1e-7")
SIGMA = MP("5.8e7")


def _delta_piel(f_hz):
    return mp.sqrt(2 / (2 * mp.pi * MP(f_hz) * MU0 * SIGMA))


@pytest.mark.parametrize("f,h,m", [("100 kHz", "0.1 mm", 4), ("50 kHz", "35 um", 6), ("1 MHz", "0.2 mm", 2)])
def test_calculadora_con_lamina(f, h, m):
    r = calc_perdidas_magneticos(f=f, capas=m, espesor=h, idc="3 A", rdc="0.2 ohm")
    assert r.sello.veredicto == "verificado"
    fhz = D({"kHz": 1e3, "MHz": 1e6}[f.split()[1]]) * D(f.split()[0])
    hm = D({"mm": "1e-3", "um": "1e-6"}[h.split()[1]]) * D(h.split()[0])
    delta = hm / _delta_piel(fhz)
    assert _rel(D(r.valor["Delta"]), delta) < MP("1e-15")
    assert _rel(D(r.valor["FR_dowell"]), fr_difusion_mp(delta, m)) < MP("1e-15")
    assert _rel(D(r.valor["Pcu_dowell"]), 9 * MP("0.2") * D(r.valor["FR_dowell"])) < MP("1e-30")
    suma = D(r.valor["FR_dowell_pelicular"]) + D(r.valor["FR_dowell_proximidad"])
    assert _rel(suma, D(r.valor["FR_dowell"])) < MP("1e-38")      # mp.dps = 40: resolución del oráculo


def test_calculadora_hilo_redondo_con_porosidad():
    r = calc_perdidas_magneticos(f="200 kHz", capas=5, diametro="0.4 mm", porosidad="0.7")
    assert r.sello.veredicto == "verificado"
    delta = MP("0.4e-3") * mp.sqrt(mp.pi / 4) * mp.sqrt(MP("0.7")) / _delta_piel(MP("2e5"))
    assert _rel(D(r.valor["Delta"]), delta) < MP("1e-15")
    assert _rel(D(r.valor["FR_dowell"]), fr_difusion_mp(delta, 5)) < MP("1e-15")


def test_la_porosidad_uno_es_la_lamina_equivalente():
    a = calc_perdidas_magneticos(f="100 kHz", capas=3, diametro="0.5 mm").valor
    b = calc_perdidas_magneticos(f="100 kHz", capas=3, espesor=f"{0.5 * float(mp.sqrt(mp.pi / 4))!r} mm").valor
    assert _rel(D(a["FR_dowell"]), D(b["FR_dowell"])) < MP("1e-12")


@pytest.mark.parametrize("kw", [
    dict(capas=0, espesor="0.1 mm"), dict(capas=2.5, espesor="0.1 mm"), dict(capas=True, espesor="0.1 mm"),
    dict(capas=3), dict(capas=3, espesor="0.1 mm", diametro="0.1 mm"),
    dict(capas=3, espesor="0 mm"), dict(capas=3, espesor="0.1 mm", porosidad="0"),
    dict(capas=3, espesor="0.1 mm", porosidad="1.2"), dict(espesor="0.1 mm"), dict(diametro="0.1 mm"),
])
def test_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_perdidas_magneticos(f="100 kHz", **kw)


def test_dowell_sin_frecuencia_se_rechaza():
    with pytest.raises(EntradaInvalida):
        calc_perdidas_magneticos(capas=3, espesor="0.1 mm")


def test_el_calculo_de_hilo_aislado_no_cambia():
    r = calc_perdidas_magneticos(f="100 kHz", a="0.25 mm", idc="1 A", rdc="1 ohm")
    assert r.sello.veredicto == "verificado" and "FR" in r.valor and "FR_dowell" not in r.valor
