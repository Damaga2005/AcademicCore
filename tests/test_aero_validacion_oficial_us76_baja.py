# SPDX-License-Identifier: MIT
"""Atmósfera Estándar de EE. UU. 1976 entre 0 y 86 km frente a la tabla I impresa de la norma (regla 11).

**Fuente.** *U.S. Standard Atmosphere, 1976*, NOAA-S/T 76-1562 / NASA-TM-X-74335 (NASA NTRS 19770009539), escaneo
consultado el 2026-12-07/08. Tabla I, «Geometric Altitude, Metric Units», págs. impresas 53-67 (páginas pares del PDF
68-82). Se leyeron en las imágenes las filas cuyo exponente es visible en la cabecera de su grupo: T (K), P (mb) y
ρ (kg/m³). El test solo da la altitud geométrica; el motor (``atmosfera_estandar``) integra las siete capas.

**Tolerancia:** una unidad del último dígito impreso.

**Temperatura entre 80 y 86 km.** La tabla imprime T = TM (págs. 9-10 de la norma: el usuario corrige con M/M0 de la
tabla 8). El motor da la misma columna, así que se compara con la cifra impresa.

**Discrepancias** (``xfail`` estricto): ρ a 84 y 85.5 km, 1.3 y 1.2 unidades del último dígito (relativo 1.3E-5 y
1.6E-5). En la banda de 80-86 km la diferencia relativa entre la tabla y ρ = P·M0/(R*·TM) oscila con los dos signos
(entre −2.3E-5 y +3.3E-5) mientras P y T coinciden. Se atribuye, sin confirmar, a cómo trató el programa de la norma
la interpolación de M/M0 en esa banda; no se ensancha la tolerancia.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


# Z (m): (T K, P mb, ρ kg/m³) — tabla I, altitud geométrica
TABLE_I = {
    0: ("288.150", "1.01325E3", "1.2250"), 50: ("287.825", "1.0072E3", "1.2191"),
    100: ("287.500", "1.0012E3", "1.2133"), 11000: ("216.774", "2.2699E2", "3.6480E-1"),
    11100: ("216.650", "2.2346E2", "3.5932E-1"), 19000: ("216.650", "6.4674E1", "1.0400E-1"),
    27000: ("223.536", "1.8799E1", "2.9298E-2"), 38000: ("244.818", "3.7713E0", "5.3666E-3"),
    50000: ("270.650", "7.9779E-1", "1.0269E-3"), 50500: ("270.650", "7.4973E-1", "9.6503E-4"),
    51000: ("270.650", "7.0458E-1", "9.0690E-4"), 54000: ("263.524", "4.8337E-1", "6.3901E-4"),
    60000: ("247.021", "2.1958E-1", "3.0968E-4"), 60500: ("245.647", "2.0514E-1", "2.9093E-4"),
    73000: ("212.308", "3.2802E-2", "5.3824E-5"), 75000: ("208.399", "2.3881E-2", "3.9921E-5"),
    79000: ("200.590", "1.2437E-2", "2.1600E-5"), 79500: ("199.614", "1.1443E-2", "1.9971E-5"),
    80000: ("198.639", "1.0524E-2", "1.8458E-5"), 80500: ("197.663", "9.6761E-3", "1.7054E-5"),
    81000: ("196.688", "8.8923E-3", "1.5750E-5"), 81500: ("195.713", "8.1687E-3", "1.4540E-5"),
    82000: ("194.739", "7.5009E-3", "1.3418E-5"), 82500: ("193.764", "6.8848E-3", "1.2378E-5"),
    83000: ("192.790", "6.3167E-3", "1.1414E-5"), 83500: ("191.815", "5.7930E-3", "1.0521E-5"),
    84000: ("190.841", "5.3105E-3", "9.6940E-6"), 84500: ("189.867", "4.8660E-3", "8.9282E-6"),
    85000: ("188.893", "4.4568E-3", "8.2196E-6"), 85500: ("187.920", "4.0802E-3", "7.5641E-6"),
}
XFAIL = {(84000, "rho"), (85500, "rho")}
GET = {"T": lambda x: x.temperature_k, "P": lambda x: x.pressure_mb, "rho": lambda x: x.density_kg_m3}


def _cases():
    out = []
    for z, vals in TABLE_I.items():
        for q, o in zip(("T", "P", "rho"), vals):
            cid = f"{z}m-{q}"
            if (z, q) in XFAIL:
                out.append(pytest.param(z, q, o, id=cid, marks=pytest.mark.xfail(
                    strict=True, reason="banda 80-86 km: dispersión de la tabla en ρ (±3E-5 relativo) con P y T exactas")))
            else:
                out.append(pytest.param(z, q, o, id=cid))
    return out


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("z,q,official", _cases())
def test_us76_tabla_i(z, q, official):
    x = P.atmosfera_estandar(altitude=f"{z} m")
    assert x.verified
    assert (D(GET[q](x)) - D(official)).copy_abs() <= _tol(official), (z, q, GET[q](x), official)


def test_discrepancias_acotadas():
    for z, q in XFAIL:
        o = TABLE_I[z][("T", "P", "rho").index(q)]
        assert (D(GET[q](P.atmosfera_estandar(altitude=f"{z} m"))) - D(o)).copy_abs() <= D("1.6") * _tol(o)


def test_recuento():
    assert (len(TABLE_I) * 3, len(XFAIL)) == (90, 2)
