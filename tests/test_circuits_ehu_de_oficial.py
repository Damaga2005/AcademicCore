# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Casos EHU_DE (UPV/EHU, Dispositivos Electrónicos) que no tenían prueba de regla 11 (2026-12-10).

Hasta esta fecha `docs/labs/ci9_ejercicios_reales/EHU_DE/CATALOGO.md` daba EHU-SEM-01,
EHU-DIO-01, EHU-DIO-02 y EHU-DIO-12 como «coincide», y otros cinco como «parcial» o
«no soportado», sin ninguna prueba que llevara su id. Aquí se transcriben el
enunciado (datos en sus unidades) y la respuesta oficial, y el motor hace la cuenta.

Fuentes (OCW UPV/EHU): `00_DE_semiconductores.pdf` / `01…_sol_.pdf` (SEM),
`02_DE_diodo.pdf` / `03_DE_diodo_sol_.pdf` (DIO), `06_DE_fet.pdf` / `07_DE_fet_sol_.pdf` (FET);
página y ejercicio de cada uno en el catálogo.

Tolerancias (las del catálogo, con su motivo):
- EHU-SEM-01: relativa 1e-6 (la solución da `p0 ≈ NA` y `n0 = ni²/NA`).
- EHU-DIO-01: relativa 5 %. La solución usa `kT = 0,025 eV`, que el enunciado no da; el
  motor usa kT/q a 300 K (25,85 mV). Además la solución no es autoconsistente: su
  `l(0) = 0,933 µm` corresponde a ≈25,85 mV. Peor desviación: `ΦT`, +3,3 %.
- EHU-DIO-02 y 02b: relativa 2 %. La solución da 2-3 cifras y usa `VT = 25 mV`, que se pasa
  como dato (`vt=`). Peor desviación: +1,45 %, en la fila 0,2 V.
- EHU-DIO-05: relativa 1 % (2 cifras: 0,88 µA; «1/11 aproximadamente»).
- EHU-DIO-12: relativa 1 % (3 cifras).
- PARCIALES: EHU-SEM-02 (solo la fila de 300 K, relativa 0,5 %: la solución imprime `111`
  con 3 cifras, y el 0,1 % del catálogo lo incumplía por poco: 111,11 es +0,10 %) y EHU-FET-05 (punto Q,
  relativa 1 %). Se prueban, pero el caso entero no cuenta como resuelto: a SEM-02 le faltan
  la ionización parcial y `ni(T)`; a FET-05, `Av`. Además, la tarjeta SPICE de FET-05 no
  se usa aquí, porque su BETA está derivada de los datos.

Datos dados en otra forma, que la calculadora acepta tal cual (sin cuentas en el test):
- EHU-DIO-01: `ni² = 6·10²⁶ cm⁻⁶` → `ni2=` (2026-12-10).
- EHU-DIO-02 y 05: `τn` y `τp` en lugar de `Ln` y `Lp` → `tau_n=`, `tau_p=` (2026-12-10).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as cd
from academic_core.domain.circuits.circuits import dispositivos_ext as dx
from academic_core.domain.circuits.circuits.fisica_semiconductores import (
    calc_portadores, calc_union_perfil,
)

SEM01 = lambda: calc_portadores("Si", "300 K", "0 cm-3", "1e17 cm-3", ni="1.5e10 cm-3")  # noqa: E731
SEM02_300 = lambda: calc_portadores("Si", "300 K", "1e17 cm-3", "1e18 cm-3", ni="1e10 cm-3")  # noqa: E731


def DIO01(v):
    return lambda: calc_union_perfil("abrupta", na="5e14 cm-3", nd="1e16 cm-3", v=v, area="1 cm2",
                                     ni2="6e26 cm-6", eps_r="16.3")


def DIO02(v):
    return lambda: dx.calc_is_diodo("6 cm2/s", "15 cm2/s", None, None, "1e18 cm-3", "1e14 cm-3", "0.5 cm2",
                                    ni="1.5e10 cm-3", v=v, vt="25 mV", tau_n="0.5 ms", tau_p="50 us")


DIO05 = lambda: dx.calc_is_diodo("50 cm2/s", "50 cm2/s", None, None, "6.25e16 cm-3", "6.25e15 cm-3",  # noqa: E731
                                 "1e-2 cm2", ni="2.5e13 cm-3", vt="25 mV", tau_n="2 us", tau_p="2 us")
DIO12 = lambda: cd.calc_diodo(is_="100 nA", vcc="15 V", r="100 ohm")  # noqa: E731
FET05 = lambda: cd.calc_jfet(idss="3 mA", vp="2.4 V", rs="470 ohm", rd="12 kohm", vcc="30 V")  # noqa: E731

# (id, apartado, llamada, magnitud, oficial, tolerancia relativa)
CATALOGO = [
    ("EHU-SEM-01", "a: p0", SEM01, "p_cm3", 1e17, 1e-6),
    ("EHU-SEM-01", "a: n0", SEM01, "n_cm3", 2250, 1e-6),
    ("EHU-DIO-01", "a: ΦT", DIO01("0 V"), "Vbi", 0.226, 0.05),
    ("EHU-DIO-01", "b: l(0)", DIO01("0 V"), "W", 0.933e-6, 0.05),
    ("EHU-DIO-01", "b: Emax(0)", DIO01("0 V"), "Emax", 0.4845e6, 0.05),
    ("EHU-DIO-01", "b: l(−20)", DIO01("-20 V"), "W", 8.75e-6, 0.05),
    ("EHU-DIO-01", "b: Emax(−20)", DIO01("-20 V"), "Emax", 4.6231e6, 0.05),
    ("EHU-DIO-02", "I(0,2)", DIO02("0.2 V"), "I", 2.9e-7, 0.02),
    ("EHU-DIO-02", "I(0,4)", DIO02("0.4 V"), "I", 8.75e-4, 0.02),
    ("EHU-DIO-02", "I(0,6)", DIO02("0.6 V"), "I", 2.6, 0.02),
    ("EHU-DIO-02", "I(0,7)", DIO02("0.7 V"), "I", 142.5, 0.02),
    ("EHU-DIO-02", "I(−0,5)", DIO02("-0.5 V"), "I", -9.86e-11, 0.02),
    ("EHU-DIO-02b", "I(−10)", DIO02("-10 V"), "I", -9.86e-11, 0.02),
    ("EHU-DIO-05", "a: fracción de electrones", DIO05, "fraccion_electrones", 1 / 11, 0.01),
    ("EHU-DIO-05", "b: ISAT", DIO05, "IS", 0.88e-6, 0.01),
    ("EHU-DIO-12", "ID", DIO12, "Q_Id", 0.146, 0.01),
]
PARCIALES = [
    ("EHU-SEM-02", "fila 300 K: p", SEM02_300, "p_cm3", 9e17, 0.005),
    ("EHU-SEM-02", "fila 300 K: n", SEM02_300, "n_cm3", 111, 0.005),
    ("EHU-FET-05", "a: ID", FET05, "ID", 1.5e-3, 0.01),
    ("EHU-FET-05", "a: VGS", FET05, "VGS", -0.71, 0.01),
    ("EHU-FET-05", "a: VDS", FET05, "VDS", 11.3, 0.01),
]
# Apartados que siguen sin soporte (no se prueban: el motor no da la magnitud)
NO_SOPORTADOS = [
    ("EHU-SEM-02", "las otras nueve filas", "ionización parcial y ni(T) de la tabla"),
    ("EHU-FET-05", "b: Av", "calc_jfet da gm, no Av; la figura no dice si RS está desacoplada"),
]


@pytest.mark.parametrize("ident, apartado, llamada, magnitud, oficial, tol", CATALOGO,
                         ids=[f"{c[0]}-{c[1]}" for c in CATALOGO])
def test_oficial(ident, apartado, llamada, magnitud, oficial, tol):
    r = llamada()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=tol)


@pytest.mark.parametrize("ident, apartado, llamada, magnitud, oficial, tol", PARCIALES,
                         ids=[f"{c[0]}-{c[1]}" for c in PARCIALES])
def test_parte_que_coincide_de_un_caso_parcial(ident, apartado, llamada, magnitud, oficial, tol):
    r = llamada()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=tol)


def test_ehu_dio_12_con_el_netlist_transcrito():
    # segundo camino del motor: la malla serie de `redes/EHU-DIO-12.net`
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    red = "\n".join(["* EHU-DIO-12", "V1 1 0 15", "R1 1 2 100", "D1 2 0 D", ".model D D(IS=100n)", ".end"])
    c, _ = parse_spice(red)
    sol = solve_nonlinear_dc(c)
    assert sol.status.name == "CONVERGED"
    i = next(float(b.current.value) for b in sol.branch_currents if b.ref == "D1")
    assert i == pytest.approx(0.146, rel=0.01)


def test_recuento():
    casos = {c[0] for c in CATALOGO}
    assert casos == {"EHU-SEM-01", "EHU-DIO-01", "EHU-DIO-02", "EHU-DIO-02b", "EHU-DIO-05", "EHU-DIO-12"}
    assert (len(CATALOGO), len(PARCIALES), len(NO_SOPORTADOS)) == (16, 5, 2)
