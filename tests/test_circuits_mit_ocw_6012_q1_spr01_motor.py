# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 Quiz 1 (primavera 2001): el MOTOR resuelve y se compara con la solucion oficial (AGENTS.md, regla 11).

Fuente de los valores esperados: solucion manuscrita oficial ``q1_spr01_soln.pdf`` (ver
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md); cifras tal como se leen impresas. Ningun esperado sale del motor.
Datos del enunciado: ni = 1e10 cm^-3 (= 1e16 m^-3).

Puntos de entrada del motor usados: ``calc_dispositivos.calc_semiconductor`` (con ni dado).
Tolerancias: las de la precision con la que la solucion imprime la cifra (2 cifras -> 1 %-5 %).

CATALOGO (abajo): resultado por apartado; lo que el motor no resuelve NO se omite.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D

CATALOGO = {
    "P1(a)": ("p=1e17, n=1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(b)": ("n=1e17, p=1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(c)": ("n=9e16, p=1,1e3 cm^-3", "motor: calc_semiconductor"),
    "P1(d)": ("E=2,9e3 V/cm (v/mu)", "NO SOPORTADO: el motor no tiene velocidad de saturacion/deriva"),
    "P2": ("R=40 ohm, rho=1e-3 ohm cm", "NO SOPORTADO: sin entrada de tabla V-I de una barra"),
    "P3": ("Jdif=7,2e-12 A/cm^2, E(x)", "NO SOPORTADO: sin difusion con perfil po(x)"),
    "P4": ("phi(0), n(0), xi, Qp", "NO SOPORTADO: calc_pn da Vbi/W/Cj con VT=25,85 mV y eps fijos, no phi(0), n(0), xi ni Qp"),
    "P5": ("VT, VGB, Eox, Es, C", "NO SOPORTADO: sin estructura MOS (VFB, VT con gamma, capacidad)"),
    "P6": ("Qn, ID, v(0)", "NO SOPORTADO: sin carga gradual en lineal con Qn(0) y v(0)"),
}

# resultado oficial (cm^-3) por apartado: (nd, na) en cm^-3, esperado (n, p)
_P1 = {"a": (0.0, 1e17, 1e3, 1e17), "b": (1e17, 0.0, 1e17, 1e3), "c": (1e17, 1e16, 9e16, 1.11e3)}


@pytest.mark.parametrize("ap", sorted(_P1))
def test_p1_concentraciones_las_calcula_el_motor(ap):
    nd, na, n_of, p_of = _P1[ap]
    # m^-3 = cm^-3 * 1e6; el enunciado da ni = 1e10 cm^-3
    r = D.calc_semiconductor("300 K", f"{nd * 1e6:.6g}", f"{na * 1e6:.6g}", ni="1e16")
    assert r.sello.veredicto == "verificado"
    n, p = float(r.valor["n"]) * 1e-6, float(r.valor["p"]) * 1e-6
    assert n == pytest.approx(n_of, rel=1e-2)
    assert p == pytest.approx(p_of, rel=1e-2 if ap != "c" else 5e-3)


def test_catalogo_cuenta_honestamente():
    resueltos = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    no_sop = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(resueltos) == 3 and len(no_sop) == 6
    assert len(CATALOGO) == len(resueltos) + len(no_sop)
