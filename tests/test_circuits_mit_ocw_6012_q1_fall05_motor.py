# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Quiz 1 (otono 2005): el MOTOR resuelve y se compara con la solucion oficial (AGENTS.md, regla 11).

Esperados: respuestas circuladas de la solucion manuscrita oficial ``q1_soln.pdf`` (leida como imagen; ver
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Ningun esperado sale del motor. ni = 1e10 cm^-3 (enunciado).
Entrada del motor: ``calc_dispositivos.calc_semiconductor`` (con ni dado), evaluada en puntos del perfil
Na(x) = ni 10^(6(x/L - 1/2)) (1e7 cm^-3 en x=0 a 1e13 cm^-3 en x=L).

CONTRASTADO el 2026-11-15 sobre las imagenes de q1_soln.pdf (P1a-c, P2b, P3a-e, P4a-d): coinciden VFB = -0,15 V (con phi_n+ = 0,55 V FIJO:
el motor lo calcula del dopado, de ahi -0,173 V), Cj = 1,1e-7, phi_B = 0,75 V, Na = 1,3e17, 182 nF/cm2, 58 nm, 2,6e-2 V, 3,5e15.
OJO: el enunciado de P1 NO da el perfil Na(x) numerico; el de este test (1e7 a 1e13) es ilustrativo y solo se comprueban propiedades
cualitativas (maximos en x = L y x = 0), validas para cualquier perfil monotono.
Las respuestas de P1 son cualitativas (donde esta el maximo, signo): se comprueban sobre los valores que da el motor
en 41 puntos. No se comprueban derivadas, corrientes ni potencial (el motor no las ofrece).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D

CATALOGO = {
    "P1(a)": ("hueco maximo en x=L", "motor: calc_semiconductor"),
    "P1(b)": ("electron maximo en x=0", "motor: calc_semiconductor"),
    "P1(c)-(h)": ("sentidos de Jdif/Jdrift, E, potencial", "NO SOPORTADO: el motor no da gradientes, corrientes ni potencial de una barra"),
    "P1(i)-(k)": ("croquis", "NO SOPORTADO: respuesta grafica"),
    "P2(a)": ("croquis", "NO SOPORTADO: respuesta grafica"),
    "P2(b)": ("VFB = -0,15 V", "DISCREPANCIA: calc_vfb da -0,173 V (xfail estricto)"),
    "P3(a)-(c)": ("xd=100 nm, Cj=1,1e-7 F/cm^2, phiB=0,75 V, Na=1,3e17", "motor: calc_campo_lineal"),
    "P3(d)(e)": ("cualitativo", "NO SOPORTADO: respuesta cualitativa"),
    "P4(a)-(d)": ("p(0), xd=58 nm, Cj=182 nF/cm^2, phis=2,6e-2 V, p(0)=3,5e15", "motor: calc_semiconductor/calc_mos_punto"),
}

_L = 41


def _perfil():
    out = []
    for i in range(_L):
        na_cm3 = 1e10 * 10 ** (6 * (i / (_L - 1) - 0.5))
        r = D.calc_semiconductor("300 K", "0", f"{na_cm3 * 1e6:.12g}", ni="1e16")
        assert r.sello.veredicto == "verificado"
        out.append((float(r.valor["p"]) * 1e-6, float(r.valor["n"]) * 1e-6))
    return out


def test_p1a_p1b_maximos_de_huecos_y_electrones_los_calcula_el_motor():
    p_n = _perfil()
    ps, ns = [a for a, _ in p_n], [b for _, b in p_n]
    assert ps.index(max(ps)) == _L - 1          # oficial (1a): hueco maximo en x = L
    assert ns.index(max(ns)) == 0               # oficial (1b): electron maximo en x = 0
    assert all(b >= a for a, b in zip(ps, ps[1:]))      # p crece con x
    assert all(b <= a for a, b in zip(ns, ns[1:]))      # n decrece con x


from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F  # noqa: E402

_ES, _EOX = "1.05e-10", "3.45e-11"


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: oficial -0,15 V; el motor da -0,173 V con kT/q=0,025 V (ver test antiguo)")
def test_p2b_vfb_n_mas_sobre_n_oficial_vs_motor():
    r = F.calc_vfb("1e26", "n", "1e23", "n", vt="0.025 V", ni="1e16")
    assert float(r.valor["VFB"]) == pytest.approx(-0.15, abs=0.01)


def test_p3_union_con_campo_trapezoidal_la_calcula_el_motor():
    # E = 1e5 V/cm = 1e7 V/m hasta 50 nm; baja linealmente a 0 en 100 nm
    r = F.calc_campo_lineal("0:1e7;5e-8:1e7;1e-7:0", eps_s=_ES)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["phi_B"]) == pytest.approx(0.75, rel=1e-9)             # impreso 0,75 V
    assert float(r.valor["xd"]) * 1e9 == pytest.approx(100.0)                    # impreso 100 nm
    assert float(r.valor["Cj"]) * 1e-4 == pytest.approx(1.1e-7, rel=0.05)        # F/m^2 -> F/cm^2 (impreso 1,1e-7)
    d0, d1 = (float(x) for x in r.valor["dopado_tramos"])
    assert d0 == 0.0 and d1 * 1e-6 == pytest.approx(-1.3e17, rel=0.02)           # aceptores 1,3e17 cm^-3 (signo: carga negativa)


def test_p4_mos_los_calcula_el_motor():
    kw = dict(vt="0.025 V", ni="1e16", eps_s=_ES, eps_ox=_EOX)
    # (4b) umbral: n(0) = Na -> p(0) = ni^2/Na = 1e4 cm^-3
    r = D.calc_semiconductor("300 K", "1e22", "0", ni="1e16")
    assert float(r.valor["p"]) * 1e-6 == pytest.approx(1e4, rel=1e-6)
    # (4d) C = 50 nF/cm^2 = 5e-4 F/m^2, tox = 50 nm
    pt = F.calc_mos_punto("1e22", "5e-8", c="5e-4", **kw)
    assert pt.sello.veredicto == "verificado"
    assert float(pt.valor["Cj"]) * 1e-4 == pytest.approx(182e-9, rel=0.01)       # impreso 182 nF/cm^2
    assert float(pt.valor["xd"]) * 1e9 == pytest.approx(58.0, rel=0.01)          # impreso 58 nm
    assert float(pt.valor["phi_s"]) == pytest.approx(2.6e-2, rel=0.03)
    assert float(pt.valor["p_0"]) * 1e-6 == pytest.approx(3.5e15, rel=0.05)
    # (4c) caida de 0,5 V en el semiconductor: p(0) = Na e^{-0,5/0,025} = 2,1e7 cm^-3
    p4c = F.calc_mos_punto("1e22", "5e-8", phi_s="0.5", **kw)
    assert float(p4c.valor["p_0"]) * 1e-6 == pytest.approx(2.1e7, rel=0.03)


def test_catalogo_cuenta_honestamente():
    resueltos = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    no_sop = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    disc = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    assert (len(resueltos), len(disc), len(no_sop)) == (4, 1, 4)
    assert len(CATALOGO) == len(resueltos) + len(disc) + len(no_sop)
