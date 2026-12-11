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
- EHU-SEM-02 (desde 2026-12-10, las diez filas con `calc_portadores_ionizacion`, que toma la
  fracción ionizada y la `ni` de la tabla como datos): relativa 1 %. La solución imprime
  1-3 cifras y a veces trunca en vez de redondear (1,046·10¹⁹ → «1,05E19» es +0,4 %;
  9,56·10¹⁸ → «9,5E18» es −0,6 %). La fila «>500 K» no es una temperatura, pero la
  calculadora no la necesita: usa la `ni` de la tabla.
  **Discrepa** (xfail estricto) la fila de 251 K (100 %), `n = 0,0055`: la neutralidad exacta
  da `ni²/9·10¹⁷ = 0,005444`, un −1,0 %. Parece que la solución repite el valor de la
  fila del 99 % (0,005499).
- PARCIALES: EHU-FET-05 (punto Q, relativa 1 %). Se prueba, pero el caso entero no cuenta
  como resuelto: falta `Av`. Además, la tarjeta SPICE de FET-05 no
  se usa aquí, porque su BETA está derivada de los datos.

Casos de la segunda pasada (`EHU_DE_2/CATALOGO.md`), con prueba desde el 2026-12-10:
- EHU-SEM-09 (`00…`, pág. 7, ej. 9): `calc_barra_iluminada_contactos` con `a = 100 µm` (la
  mitad de `2a = 200 µm`, que es como la define el enunciado), `μp` y `kT/q` (Einstein) y
  `A`. La solución etiqueta `R_VOL`/`R_SUP` en «pares/cm²·s», pero sus cifras (4,77·10¹¹ y
  1,52·10¹²) son totales con `A = 10⁻⁴ cm²`, en pares/s: por unidad de área serían 10⁴
  veces mayores. Se compara con la salida total. Relativa 0,5 % (3 cifras). El perfil y el
  apartado e son simbólicos y se excluyen.
- EHU-DIO-10 (`02…`, pág. 8, ej. 10): `calc_zener_diseno`, zéner ideal. Relativa 0,5 %.

Datos dados en otra forma, que la calculadora acepta tal cual (sin cuentas en el test):
- EHU-DIO-01: `ni² = 6·10²⁶ cm⁻⁶` → `ni2=` (2026-12-10).
- EHU-DIO-02 y 05: `τn` y `τp` en lugar de `Ln` y `Lp` → `tau_n=`, `tau_p=` (2026-12-10).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as cd
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits import dispositivos_ext as dx
from academic_core.domain.circuits.circuits.fisica_semiconductores import (
    calc_portadores, calc_union_perfil,
)

SEM01 = lambda: calc_portadores("Si", "300 K", "0 cm-3", "1e17 cm-3", ni="1.5e10 cm-3")  # noqa: E731


def SEM02(ionizacion, ni):
    return lambda: cd.calc_portadores_ionizacion("1e17 cm^-3", "1e18 cm^-3", ni, ionizacion)


# filas de la tabla: (T, % ionizado, ni en cm⁻³, p oficial, n oficial)
FILAS_SEM02 = [
    ("0 K", "0 %", "0 cm^-3", 0, 0), ("200 K", "0 %", "1e5 cm^-3", 1e5, 1e5),
    ("248 K", "0 %", "7e7 cm^-3", 7e7, 7e7), ("249 K", "1 %", "7e7 cm^-3", 9e15, 0.54),
    ("250 K", "99 %", "7e7 cm^-3", 8.9e17, 0.0055), ("251 K", "100 %", "7e7 cm^-3", 9e17, 0.0055),
    ("300 K", "100 %", "1e10 cm^-3", 9e17, 111), ("400 K", "100 %", "6e12 cm^-3", 9e17, 4e7),
    ("500 K", "100 %", "3e14 cm^-3", 9e17, 1e11), (">500 K", "100 %", "1e19 cm^-3", 1.05e19, 9.5e18),
]
_SEM02_DISCREPA = {("251 K", "n")}


def DIO01(v):
    return lambda: calc_union_perfil("abrupta", na="5e14 cm-3", nd="1e16 cm-3", v=v, area="1 cm2",
                                     ni2="6e26 cm-6", eps_r="16.3")


def DIO02(v):
    return lambda: dx.calc_is_diodo("6 cm2/s", "15 cm2/s", None, None, "1e18 cm-3", "1e14 cm-3", "0.5 cm2",
                                    ni="1.5e10 cm-3", v=v, vt="25 mV", tau_n="0.5 ms", tau_p="50 us")


DIO05 = lambda: dx.calc_is_diodo("50 cm2/s", "50 cm2/s", None, None, "6.25e16 cm-3", "6.25e15 cm-3",  # noqa: E731
                                 "1e-2 cm2", ni="2.5e13 cm-3", vt="25 mV", tau_n="2 us", tau_p="2 us")
SEM09 = lambda: P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "100 um", "1e-5 s",  # noqa: E731
                                                 mu="400 cm^2/(V*s)", vt="25 mV", area="1e-4 cm2")
DIO10a = lambda: P.calc_zener_diseno("50 V", "5 mA", "40 mA", "200 V")  # noqa: E731
DIO10b = lambda: P.calc_zener_diseno("50 V", "5 mA", "40 mA", "200 V", il="25 mA")  # noqa: E731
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
    ("EHU-SEM-09", "R_VOL", SEM09, "R_vol", 4.77e11, 0.005),
    ("EHU-SEM-09", "R_SUP", SEM09, "R_sup", 1.52e12, 0.005),
    ("EHU-DIO-10", "a: R", DIO10a, "R", 3750, 0.005),
    ("EHU-DIO-10", "a: I_max", DIO10a, "IL_max", 35e-3, 0.005),
    ("EHU-DIO-10", "b: V_min", DIO10b, "V_min", 162.5, 0.005),
    ("EHU-DIO-10", "b: V_max", DIO10b, "V_max", 293.75, 0.005),
] + [("EHU-SEM-02", f"{t}: {m}", SEM02(f, ni), f"{m}_cm3", ofi, 0.01)
     for t, f, ni, op, on in FILAS_SEM02 for m, ofi in (("p", op), ("n", on)) if (t, m) not in _SEM02_DISCREPA]
DISCREPANCIAS = [("EHU-SEM-02", "251 K: n", SEM02("100 %", "7e7 cm^-3"), "n_cm3", 0.0055, 0.01)]
PARCIALES = [
    ("EHU-FET-05", "a: ID", FET05, "ID", 1.5e-3, 0.01),
    ("EHU-FET-05", "a: VGS", FET05, "VGS", -0.71, 0.01),
    ("EHU-FET-05", "a: VDS", FET05, "VDS", 11.3, 0.01),
]
# Apartados que siguen sin soporte (no se prueban: el motor no da la magnitud)
NO_SOPORTADOS = [
    ("EHU-SEM-09", "perfil p′(x) y apartado e", "simbólicos: sin valor numérico (excluidos)"),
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


@pytest.mark.xfail(strict=True, reason="cifra oficial no reproducible (ver docstring)")
@pytest.mark.parametrize("ident, apartado, llamada, magnitud, oficial, tol", DISCREPANCIAS,
                         ids=[f"{c[0]}-{c[1]}" for c in DISCREPANCIAS])
def test_discrepancia(ident, apartado, llamada, magnitud, oficial, tol):
    assert float(llamada().valor[magnitud]) == pytest.approx(oficial, rel=tol)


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
    assert casos == {"EHU-SEM-01", "EHU-SEM-02", "EHU-DIO-01", "EHU-DIO-02", "EHU-DIO-02b", "EHU-DIO-05",
                     "EHU-DIO-12", "EHU-SEM-09", "EHU-DIO-10"}
    assert (len(CATALOGO), len(DISCREPANCIAS), len(PARCIALES), len(NO_SOPORTADOS)) == (41, 1, 3, 2)
