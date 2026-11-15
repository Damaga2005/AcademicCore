# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 Quiz 1 (otono 2005): el MOTOR resuelve y se compara con la solucion oficial (AGENTS.md, regla 11).

Esperados: respuestas circuladas de la solucion manuscrita oficial ``q1_soln.pdf`` (leida como imagen; ver
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Ningun esperado sale del motor. ni = 1e10 cm^-3 (enunciado).
Entrada del motor: ``calc_dispositivos.calc_semiconductor`` (con ni dado), evaluada en puntos del perfil
Na(x) = ni 10^(6(x/L - 1/2)) (1e7 cm^-3 en x=0 a 1e13 cm^-3 en x=L).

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
    "P2(b)": ("VFB = -0,15 V", "NO SOPORTADO: el motor no tiene estructura MOS ni VFB"),
    "P3(a)-(c)": ("xd=100 nm, Cj=1,1e-7 F/cm^2, phiB=0,75 V, Na=1,3e17", "NO SOPORTADO: calc_pn es abrupta; no admite campo trapezoidal"),
    "P3(d)(e)": ("cualitativo", "NO SOPORTADO: respuesta cualitativa"),
    "P4(a)-(d)": ("p(0), C-V MOS, xd=58 nm, p(0)=3,5e15", "NO SOPORTADO: sin capacidad MOS"),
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


def test_catalogo_cuenta_honestamente():
    resueltos = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    no_sop = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(resueltos) == 2 and len(no_sop) == 7
    assert len(CATALOGO) == len(resueltos) + len(no_sop)
