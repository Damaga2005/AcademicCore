# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Resistividad → concentraciones contra soluciones oficiales (regla 11), 2026-12-10.

El test transcribe el enunciado (ρ, μ, ni, q en sus unidades) y la respuesta oficial; la
calculadora ``calc_dopado_desde_resistividad`` hace la cuenta.

Fuentes:
- EHU-SEM-04: UPV/EHU, Dispositivos Electrónicos, `00_DE_semiconductores.pdf`, pág. 4,
  ejercicio 4 (a); solución `01…`, pág. 4. Da `q = 1,6·10⁻¹⁹ C` como dato.
- MIT-612-04: MIT 6.012, examen 1 de otoño de 2009, problema 1(a) i–ii; solución
  `MIT6_012F09_exam1_sol.pdf`, pág. 1. No da `q`: se usa la del SI.

Tolerancia: relativa 0,5 %. Las respuestas oficiales se imprimen con 2 o 3 cifras
significativas (4,63·10¹⁴; 2,16·10⁵; 3,9·10¹³; 2,56·10⁶): media unidad de la última cifra
de 2,16 es 0,23 % y de 3,9, 1,3 %; 0,5 % deja pasar el redondeo de 3 cifras sin admitir un
error de una unidad en la tercera. Para 3,9·10¹³ (2 cifras) se usa la mitad de su última
cifra, 1,3 %.

Qué **no** cubre: `μp = 460 cm²/V·s` de EHU-SEM-04 sale de las gráficas del texto; el motor
no las tiene (su modelo de movilidad es empírico) y queda **no soportado**.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D

EHU = dict(rho="10 Ω·cm", tipo="n", mu_n="1350 cm^2/(V*s)", ni="1e10 cm^-3", q="1.6e-19 C")
MIT = dict(rho="100 Ω·cm", tipo="n", mu_n="1600 cm^2/(V*s)", ni="1e10 cm^-3")

# (id, fuente, llamada, magnitud, oficial en cm⁻³, tolerancia relativa)
CATALOGO = [
    ("EHU-SEM-04", "UPV/EHU DE semiconductores ej. 4a", EHU, "n_cm3", 4.63e14, 0.005),
    ("EHU-SEM-04", "UPV/EHU DE semiconductores ej. 4a", EHU, "p_cm3", 2.16e5, 0.005),
    ("MIT-612-04", "MIT 6.012 F09 examen 1, 1(a)", MIT, "n_cm3", 3.9e13, 0.013),
    ("MIT-612-04", "MIT 6.012 F09 examen 1, 1(a)", MIT, "p_cm3", 2.56e6, 0.005),
]
NO_SOPORTADOS = [("EHU-SEM-04", "μp = 460 cm²/V·s", "sale de las gráficas del texto")]


@pytest.mark.parametrize("ident, fuente, llamada, magnitud, oficial, tol", CATALOGO,
                         ids=[f"{c[0]}-{c[3]}" for c in CATALOGO])
def test_oficial(ident, fuente, llamada, magnitud, oficial, tol):
    r = D.calc_dopado_desde_resistividad(**llamada)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=tol)


def test_recuento():
    assert len(CATALOGO) == 4 and len(NO_SOPORTADOS) == 1
