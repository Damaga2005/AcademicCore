# SPDX-License-Identifier: MIT
"""``calc_dopado_desde_resistividad``: fórmula cerrada, ida y vuelta con ``calc_semiconductor``
(otra fórmula, la directa), tipo p, conductividad, límites y rechazos (2026-12-10)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def test_ida_y_vuelta_con_la_directa():
    # para varios dopados: ρ directa con calc_semiconductor → inversa → el mismo dopado
    for nd in ("1e20", "1e21", "3e22", "1e24"):
        directa = D.calc_semiconductor("300 K", nd, "0", ni="1e16", mu_n="0.135", mu_p="0.048")
        inv = D.calc_dopado_desde_resistividad(rho=str(directa.valor["rho"]), tipo="n",
                                               mu_n="0.135", mu_p="0.048", ni="1e16")
        assert abs(inv.valor["N"] - Decimal(nd)) <= Decimal(nd) * Decimal("1e-25")
    for na in ("1e21", "5e23"):
        directa = D.calc_semiconductor("300 K", "0", na, ni="1e16")
        inv = D.calc_dopado_desde_resistividad(sigma=str(directa.valor["sigma"]), tipo="p",
                                               ni="1e16")
        assert abs(inv.valor["N"] - Decimal(na)) <= Decimal(na) * Decimal("1e-25")
        assert inv.valor["p"] > inv.valor["n"]


def test_aproximacion_de_mayoritarios_y_cota():
    # muy dopado: n ≈ 1/(ρ·q·μn) y la cota de minoritarios es diminuta
    r = D.calc_dopado_desde_resistividad(rho="0.01 Ω·m", tipo="n", ni="1e16", q="1.6e-19 C",
                                         mu_n="0.1", mu_p="0.05")
    aprox = 1 / (Decimal("0.01") * Decimal("1.6e-19") * Decimal("0.1"))
    assert abs(r.valor["n"] - aprox) / aprox <= r.valor["cota_minoritarios"] * 2
    # p·μp/(n·μn) con n = 6.25e21, p = ni²/n = 1.6e10: 1.6e10·0.05/(6.25e21·0.1) = 1.28e-12
    assert abs(r.valor["cota_minoritarios"] - Decimal("1.28e-12")) < Decimal("1e-20")


def test_en_la_frontera_del_intrinseco():
    # σ = q·ni·(μn + μp): las raíces son ni y ni·μp/μn; la mayor, ni: n = p = ni, N = 0.
    # Un poco por debajo, la raíz mayor queda bajo ni y no hay tipo n: se rechaza
    q, ni, mn, mp = Decimal("1.6e-19"), Decimal("1e16"), Decimal("0.135"), Decimal("0.048")
    s_int = q * ni * (mn + mp)
    r = D.calc_dopado_desde_resistividad(sigma=str(s_int), tipo="n", ni="1e16", q="1.6e-19 C")
    assert abs(r.valor["n"] - ni) <= ni * Decimal("1e-25") and abs(r.valor["N"]) <= Decimal("1e-6")
    with pytest.raises(EntradaInvalida, match="intrínseco"):
        D.calc_dopado_desde_resistividad(sigma=str(s_int * Decimal("0.999")), tipo="n",
                                         ni="1e16", q="1.6e-19 C")
    with pytest.raises(EntradaInvalida, match="intrínseco"):     # por debajo del mínimo de σ(n)
        D.calc_dopado_desde_resistividad(sigma=str(s_int / 10), tipo="n", ni="1e16", q="1.6e-19 C")


@pytest.mark.parametrize("kw", [
    {},                                                    # ni ρ ni σ
    {"rho": "1", "sigma": "1"},                            # las dos
    {"rho": "1", "tipo": "x"},
    {"rho": "-1"},
    {"rho": "1 furlong"},                                  # unidad no admitida
    {"rho": "1", "mu_n": "0"},
    {"rho": "1", "ni": "0"},
    {"rho": "abc"},
])
def test_rechazos(kw):
    with pytest.raises(EntradaInvalida):
        D.calc_dopado_desde_resistividad(**kw)


def test_unidades_equivalentes():
    a = D.calc_dopado_desde_resistividad(rho="10 Ω·cm", mu_n="1350 cm^2/(V*s)", ni="1e10 cm^-3")
    b = D.calc_dopado_desde_resistividad(rho="0.1", mu_n="0.135", ni="1e16")
    assert a.valor["n"] == b.valor["n"] and a.valor["n_cm3"] == b.valor["n_cm3"]
    assert abs(a.valor["n_cm3"] * Decimal(10**6) - a.valor["n"]) <= a.valor["n"] * Decimal("1e-26")
