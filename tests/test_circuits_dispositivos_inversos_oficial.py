# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Calculadoras de dispositivos añadidas el 2026-12-10 contra soluciones oficiales (regla 11).

El test transcribe el enunciado (datos en sus unidades) y la respuesta oficial; la
calculadora hace la cuenta. Fuentes:

- EHU-SEM-03: UPV/EHU, Dispositivos Electrónicos, `00_DE_semiconductores.pdf`, págs. 3-4,
  ejercicio 3; solución `01…`, pág. 3.
- EHU-SEM-06: UPV/EHU, `00_DE_semiconductores.pdf`, págs. 5-6, ejercicio 6; solución `01…`, pág. 5.
  «Un tiempo τ después de apagar» se transcribe como `t_sobre_tau="1"`. La solución escribe
  «R(t = 63,6 µs)», pero su valor (123 kΩ) es el de t = τ = 6,36 µs. `R_ilum` y el cociente
  la solución los da como «R_osc/1000» (aproximado): el motor da 45,40 kΩ y 1001,6, que
  difieren −0,22 % y +0,16 %, dentro del 0,5 %. El apartado a (la expresión simplificada
  de U) es simbólico y se excluye.
- EHU-DIO-13: UPV/EHU, `02_DE_diodo.pdf`, pág. 9, ejercicio 13; solución `03…`, pág. 7.
- EHU-FET-01: UPV/EHU, `06_DE_fet.pdf`, pág. 3, ejercicio 1; solución `07_DE_fet_sol_.pdf`,
  pág. 3.
- EHU-BJT-06: UPV/EHU, `04_DE_bjt.pdf`, pág. 4, ejercicio 6; solución `05_DE_bjt_sol_.pdf`,
  pág. 3 (pnp: emisor p, base n, colector p; D y L son los de los minoritarios).
- MIT-612-07: MIT 6.012, examen 2 de primavera de 2006, problema 2; `MIT6_012F09_exam2_s06.pdf`,
  págs. 5-7 (solución `…_sol.pdf`, págs. 1-2). τ_min = ∞ se transcribe como `tau_min=None`; `VA`,
  `NDC`, `WC` y `AC` no intervienen en lo pedido. `δB = 0` exacto: tolerancia absoluta 1e-12.
  La solución no da `q`: el motor usa la del SI (con 1,6·10⁻¹⁹ saldría 1,0005·10¹⁷), y la
  diferencia en `NAB`/`NDE` es +0,20 %, dentro del 0,5 %.
- MIT-612-05: MIT 6.012, examen 1 de primavera de 2008, problema 1(b) i-ii; solución, pág. 1.
  El enunciado da φp = −0,36 V (regla de 60 mV), que entra tal cual (`phi_p=`), y en ii
  `Qox = 2·10⁻⁸ C/cm²` (`qox=`). Relativa 0,5 %.
- MIT-612-01 vi: MIT 6.012, examen 1 de primavera de 2006, problema 1(a) vi; solución, pág. 1.
  φp de la barra compensada (B = 2·10¹⁶, As = 10¹⁶ cm⁻³) con la regla de 60 mV/década que fijan
  los enunciados (`phi_decada="0.06 V"`). Relativa 0,5 %.
- MIT-612-14: MIT 6.012, examen 2 de primavera de 2008, problema 2(c);
  `MIT6_012F09_exam2_s08_sol.pdf`, pág. 2.

Tolerancia: relativa 0,5 % (las respuestas se imprimen con 2 o 3 cifras: 4,54·10³,
−1,75·10⁻⁶, 1,67, 2,5). Para `Vγ = 0,6 V` y `Rf = 2,5 Ω`, impresas con 1 y 2 cifras, la
misma 0,5 % es más estricta que media unidad de su última cifra. Para `γ`, `α_T` y `α` de
EHU-BJT-06 (impresas con 4 decimales y muy cerca de 1, donde una tolerancia relativa no
discrimina) la tolerancia es ABSOLUTA de 5·10⁻⁵, media unidad del cuarto decimal.

Discrepancias (``xfail`` estricto, se cuentan aparte):
- EHU-DIO-13 `I0 = 100 pA`: con los dos puntos dados, `I0 = I1/e^(V1/mVT)` da 142 pA
  (143 pA con m = 1,67 redondeada); el «100 pA» oficial no se reproduce con ningún
  redondeo de m. 2026-12-11 (`test_circuits_discrepancias_oficiales_auditoria.py`): con m
  exacta I0 no depende de VT, y ninguna m de 1,60 a 1,70 con VT de 25, 25,85 o 26 mV lo da.
- EHU-FET-01 `RS = 320 Ω`: la ley cuadrática con `IDSS = 15 mA` y `VP = −8 V` da
  `VGS = −2,343 V` y `RS = 312,4 Ω` (2,4 % menos); la solución parece leer `VGS` de la
  gráfica (≈ −2,4 V); sin la gráfica no se puede confirmar. 2026-12-11: hay una explicación
  más simple que reproduce la cifra exacta: √½ ≈ 0,7 da VGS = −8·0,3 = −2,4 V y
  RS = 2,4/7,5 mA = 320 Ω (hipótesis apoyada por los números, no confirmada).
- EHU-BJT-06 `β = 180,94`: la calculadora da `β = α/(1 − α) = 179,75` (0,66 % menos). β es
  muy sensible a α (1 − α ≈ 0,0055); el 180,94 oficial es lo que sale de 0,9953·0,9992
  redondeados (α = 0,99450), pero eso es una hipótesis: sin el desarrollo no se confirma
  (2026-12-11: comprobado en aritmética exacta que da 180,94 a ±0,005).
Nota EHU-BJT-06 `I_C0`: se compara la salida `I_C0_cm2` (minoritarios del colector con la
unión C en inversa fuerte, convención de corrientes entrando); el `I_CBO` de Ebers–Moll que
da también la calculadora (−1,88·10⁻¹¹ A/cm²) NO coincide con el oficial.
Excluido: EHU-FET-01 `RG`: la solución no da valor («muy alta»).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P

SEM03 = lambda: D.calc_exceso_portadores("1e12 cm^-3s^-1", "100 us", t="1 ms",       # noqa: E731
                                         na="1e14 cm^-3", ni="1e10 cm^-3")
SEM06 = lambda: P.calc_fotorresistencia("1 cm", "0.005 cm2", "1.5e10 cm^-3", "1350 cm^2/(V*s)",  # noqa: E731
                                        "480 cm^2/(V*s)", "3.18e-6 s", "2.36e18 cm^-3s^-1", t_sobre_tau="1")
DIO13 = lambda: D.calc_diodo_ajuste("0.25 mA", "0.6 V", "100 mA", "0.85 V", "25 mV")  # noqa: E731
FET01 = lambda: D.calc_jfet_diseno("15 mA", "-8 V", "12 V", "9 V", fraccion_idss="1/2")  # noqa: E731
BJT06 = lambda: P.calc_bjt_componentes(                                               # noqa: E731
    "pnp", "1e18 cm-3", "1e15 cm-3", "1e16 cm-3", "3 um", "2 um", "200 um",
    "5 cm2/s", "7 cm2/s", "6 cm2/s", "0.3 um", "50 um", "20 um", ni="1.5e10 cm-3", vt="25 mV")
MIT07 = lambda: P.calc_bjt_gummel("9.25 mA", "92.5 uA", "0.7 V", "1e-4 cm2", "0.25 um", "0.5 um",  # noqa: E731
                                  "20 cm2/s", "10 cm2/s", tau_min=None, ni="1e10 cm-3", vt="0.025 V")
MIT05i = lambda: P.calc_mos_estructura("1e16 cm^-3", "30 nm", phi_g="0.3 V", eps_ox="3.5e-13 F/cm",  # noqa: E731
                                       phi_p="-0.36 V")
MIT05ii = lambda: P.calc_mos_estructura("1e16 cm^-3", "30 nm", phi_g="0.3 V", eps_ox="3.5e-13 F/cm",  # noqa: E731
                                        phi_p="-0.36 V", qox="2e-8 C/cm^2")
MIT01vi = lambda: P.calc_potencial_equilibrio("1e16 cm^-3", "2e16 cm^-3", "1e10 cm^-3",  # noqa: E731
                                              phi_decada="0.06 V")
MIT14 = lambda: P.calc_mos_canal(None, "50 um", "10 um", None, None, "2.5 V", vt="1 V",  # noqa: E731
                                 tox="10 nm", eps_ox="3.5e-13 F/cm", vds_sat="5 V")

# (id, fuente, llamada, magnitud, oficial, tolerancia: relativa, o ("abs", x) absoluta)
CATALOGO = [
    ("EHU-SEM-03", "EHU DE semiconductores ej. 3a", SEM03, "exceso_cm3", 1e8, 0.005),
    ("EHU-SEM-03", "EHU DE semiconductores ej. 3b", SEM03, "exceso_t_cm3", 4.54e3, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6b", SEM06, "tau", 6.36e-6, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6c", SEM06, "exceso_cm3", 1.5e13, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6d", SEM06, "R_oscuridad", 45.5e6, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6d", SEM06, "R_iluminada", 45.5e3, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6d", SEM06, "cociente", 1000, 0.005),
    ("EHU-SEM-06", "EHU DE semiconductores ej. 6e", SEM06, "R_t", 123e3, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13a", DIO13, "m", 1.67, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13b", DIO13, "Vgamma", 0.6, 0.005),
    ("EHU-DIO-13", "EHU DE diodo ej. 13b", DIO13, "Rf", 2.5, 0.005),
    ("EHU-FET-01", "EHU DE FET ej. 1", FET01, "RD", 400, 0.005),
    ("EHU-BJT-06", "EHU DE bjt ej. 6b", BJT06, "gamma", 0.9953, ("abs", 5e-5)),
    ("EHU-BJT-06", "EHU DE bjt ej. 6c", BJT06, "alfa_T", 0.9992, ("abs", 5e-5)),
    ("EHU-BJT-06", "EHU DE bjt ej. 6d", BJT06, "alfa", 0.9945, ("abs", 5e-5)),
    ("EHU-BJT-06", "EHU DE bjt ej. 6d", BJT06, "I_C0_cm2", -1.08e-11, 0.005),
    ("MIT-612-07", "MIT 6.012 S06 examen 2, 2", MIT07, "beta_F", 100, 0.005),
    ("MIT-612-07", "MIT 6.012 S06 examen 2, 2", MIT07, "delta_B", 0, ("abs", 1e-12)),
    ("MIT-612-07", "MIT 6.012 S06 examen 2, 2", MIT07, "r", 50, 0.005),
    ("MIT-612-07", "MIT 6.012 S06 examen 2, 2", MIT07, "NAB_cm3", 1e17, 0.005),
    ("MIT-612-07", "MIT 6.012 S06 examen 2, 2", MIT07, "NDE_cm3", 1e19, 0.005),
    ("MIT-612-05", "MIT 6.012 S08 examen 1, 1(b) i", MIT05i, "VFB", -0.66, 0.005),
    ("MIT-612-05", "MIT 6.012 S08 examen 1, 1(b) ii", MIT05ii, "VFB", -0.83, 0.005),
    ("MIT-612-01", "MIT 6.012 S06 examen 1, 1(a) vi", MIT01vi, "phi", -0.36, 0.005),
    ("MIT-612-14", "MIT 6.012 S08 examen 2, 2(c)", MIT14, "qN0_cm2", -1.75e-6, 0.005),
    ("MIT-612-14", "MIT 6.012 S08 examen 2, 2(c)", MIT14, "qNL_cm2", -8.75e-7, 0.005),
]
DISCREPANCIAS = [
    ("EHU-DIO-13", "EHU DE diodo ej. 13a", DIO13, "I0", 100e-12, 0.005),
    ("EHU-FET-01", "EHU DE FET ej. 1", FET01, "RS", 320, 0.005),
    ("EHU-BJT-06", "EHU DE bjt ej. 6d", BJT06, "beta", 180.94, 0.005),
]
EXCLUIDOS = [("EHU-FET-01", "RG", "la solución no da valor: «muy alta»"),
             ("EHU-SEM-06", "a: expresión de U", "apartado simbólico, sin valor numérico")]


def _aprox(oficial, tol):
    if isinstance(tol, tuple):
        return pytest.approx(oficial, rel=0, abs=tol[1])
    return pytest.approx(oficial, rel=tol)


@pytest.mark.parametrize("ident, fuente, llamada, magnitud, oficial, tol", CATALOGO,
                         ids=[f"{c[0]}-{c[3]}" for c in CATALOGO])
def test_oficial(ident, fuente, llamada, magnitud, oficial, tol):
    r = llamada()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == _aprox(oficial, tol)


@pytest.mark.xfail(strict=True, reason="cifra oficial no reproducible (ver docstring)")
@pytest.mark.parametrize("ident, fuente, llamada, magnitud, oficial, tol", DISCREPANCIAS,
                         ids=[f"{c[0]}-{c[3]}" for c in DISCREPANCIAS])
def test_discrepancia(ident, fuente, llamada, magnitud, oficial, tol):
    assert float(llamada().valor[magnitud]) == _aprox(oficial, tol)


def test_recuento():
    assert (len(CATALOGO), len(DISCREPANCIAS), len(EXCLUIDOS)) == (26, 3, 2)
