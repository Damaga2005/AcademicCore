# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Calculadoras de dispositivos añadidas el 2026-12-10 contra soluciones oficiales (regla 11).

El test transcribe el enunciado (datos en sus unidades) y la respuesta oficial; la
calculadora hace la cuenta. Fuentes:

- EHU-SEM-03: UPV/EHU, Dispositivos Electrónicos, `00_DE_semiconductores.pdf`, págs. 3-4,
  ejercicio 3; solución `01…`, pág. 3.
- EHU-DIO-13: UPV/EHU, `02_DE_diodo.pdf`, pág. 9, ejercicio 13; solución `03…`, pág. 7.
- EHU-FET-01: UPV/EHU, `06_DE_fet.pdf`, pág. 3, ejercicio 1; solución `07_DE_fet_sol_.pdf`,
  pág. 3.
- MIT-612-14: MIT 6.012, examen 2 de primavera de 2008, problema 2(c);
  `MIT6_012F09_exam2_s08_sol.pdf`, pág. 2.

Tolerancia: relativa 0,5 % (las respuestas se imprimen con 2 o 3 cifras: 4,54·10³,
−1,75·10⁻⁶, 1,67, 2,5). Para `Vγ = 0,6 V` y `Rf = 2,5 Ω`, impresas con 1 y 2 cifras, la
misma 0,5 % es más estricta que media unidad de su última cifra.

Discrepancias (``xfail`` estricto, se cuentan aparte):
- EHU-DIO-13 `I0 = 100 pA`: con los dos puntos dados, `I0 = I1/e^(V1/mVT)` da 142 pA
  (143 pA con m = 1,67 redondeada); el «100 pA» oficial no se reproduce con ningún
  redondeo de m.
- EHU-FET-01 `RS = 320 Ω`: la ley cuadrática con `IDSS = 15 mA` y `VP = −8 V` da
  `VGS = −2,343 V` y `RS = 312,4 Ω` (2,4 % menos); la solución parece leer `VGS` de la
  gráfica (≈ −2,4 V); sin la gráfica no se puede confirmar.
Excluido: EHU-FET-01 `RG`: la solución no da valor («muy alta»).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P

SEM03 = lambda: D.calc_exceso_portadores("1e12 cm^-3s^-1", "100 us", t="1 ms",       # noqa: E731
                                         na="1e14 cm^-3", ni="1e10 cm^-3")
DIO13 = lambda: D.calc_diodo_ajuste("0.25 mA", "0.6 V", "100 mA", "0.85 V", "25 mV")  # noqa: E731
FET01 = lambda: D.calc_jfet_diseno("15 mA", "-8 V", "12 V", "9 V", fraccion_idss="1/2")  # noqa: E731
MIT14 = lambda: P.calc_mos_canal(None, "50 um", "10 um", None, None, "2.5 V", vt="1 V",  # noqa: E731
                                 tox="10 nm", eps_ox="3.5e-13 F/cm", vds_sat="5 V")

# (id, fuente, llamada, magnitud, oficial, tolerancia relativa)
CATALOGO = [
    ("EHU-SEM-03", "EHU DE semiconductores ej. 3a", SEM03, "exceso_cm3", 1e8, 0.005),
    ("EHU-SEM-03", "EHU DE semiconductores ej. 3b", SEM03, "exceso_t_cm3", 4.54e3, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13a", DIO13, "m", 1.67, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13b", DIO13, "Vgamma", 0.6, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13b", DIO13, "Rf", 2.5, 0.005),
    ("EHU-FET-01", "EHU DE FET ej. 1", FET01, "RD", 400, 0.005),
    ("MIT-612-14", "MIT 6.012 S08 examen 2, 2(c)", MIT14, "qN0_cm2", -1.75e-6, 0.005),
    ("MIT-612-14", "MIT 6.012 S08 examen 2, 2(c)", MIT14, "qNL_cm2", -8.75e-7, 0.005),
]
DISCREPANCIAS = [
    ("EHU-DIO-13", "EHU DE diodo ej. 13a", DIO13, "I0", 100e-12, 0.005),
    ("EHU-FET-01", "EHU DE FET ej. 1", FET01, "RS", 320, 0.005),
]
EXCLUIDOS = [("EHU-FET-01", "RG", "la solución no da valor: «muy alta»")]


@pytest.mark.parametrize("ident, fuente, llamada, magnitud, oficial, tol", CATALOGO,
                         ids=[f"{c[0]}-{c[3]}" for c in CATALOGO])
def test_oficial(ident, fuente, llamada, magnitud, oficial, tol):
    r = llamada()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=tol)


@pytest.mark.xfail(strict=True, reason="cifra oficial no reproducible (ver docstring)")
@pytest.mark.parametrize("ident, fuente, llamada, magnitud, oficial, tol", DISCREPANCIAS,
                         ids=[f"{c[0]}-{c[3]}" for c in DISCREPANCIAS])
def test_discrepancia(ident, fuente, llamada, magnitud, oficial, tol):
    assert float(llamada().valor[magnitud]) == pytest.approx(oficial, rel=tol)


def test_recuento():
    assert (len(CATALOGO), len(DISCREPANCIAS), len(EXCLUIDOS)) == (8, 2, 1)
