# SPDX-License-Identifier: MIT
"""AE orientación de la Tierra: ejemplo resuelto oficial de la IAU (regla 11).

Fuente: IAU SOFA Board, *SOFA Tools for Earth Attitude*, software version 18, document
revision 1.7 (versión Fortran; la versión C trae el mismo texto y las mismas cifras),
§5 «Examples», §5.1-§5.2 «IAU 1976/1980/1982/1994, equinox based», pp. 17-21. Descargada de
<https://www.iausofa.org/cookbooks> el 2026-12-08. Es una publicación oficial de la Unión
Astronómica Internacional (servicio SOFA), con resultados numéricos impresos.

Datos del enunciado (§5): 2007 April 05, 12h 00m 00s.0 UTC; xp = +0″.0349282;
yp = +0″.4833163; UT1−UTC = −0s.072073685; dψ1980 = −0″.0550655; dε1980 = −0″.0063580. La fecha
se transcribe en formato ISO (mismo dato). El test solo transcribe y compara; el motor hace la
cuenta (``problems.orientacion_tierra_iau1980``). Tolerancia: una unidad del último dígito
impreso (la fuente avisa de que da «unrealistic precision, for comparison purposes»).

Fuera de alcance (excluidos con motivo): §5.3-§5.6 usan IAU 2000A/2006, que el motor no
implementa (``docs/labs/AEROSPACE_VALIDACION_OFICIAL_SOFA.md``).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def sofa_52():
    return P.orientacion_tierra_iau1980(
        date="2007-04-05 12:00:00", ut1_minus_utc="-0.072073685 s", xp="0.0349282 arcsec",
        yp="0.4833163 arcsec", dpsi="-0.0550655 arcsec", deps="-0.0063580 arcsec")


NPB = (("+0.999998403176203", "-0.001639032970562", "-0.000712190961847"),
       ("+0.001639000942243", "+0.999998655799521", "-0.000045552846624"),
       ("+0.000712264667137", "+0.000044385492226", "+0.999999745354454"))
C2T_NO_POLAR = (("+0.973104317592265", "+0.230363826166883", "-0.000703332813776"),
                ("-0.230363798723533", "+0.973104570754697", "+0.000120888299841"),
                ("+0.000712264667137", "+0.000044385492226", "+0.999999745354454"))
C2T = (("+0.973104317712772", "+0.230363826174782", "-0.000703163477127"),
       ("-0.230363800391868", "+0.973104570648022", "+0.000118545116892"),
       ("+0.000711560100206", "+0.000046626645796", "+0.999999745754058"))


def _m(name, i, j):
    return lambda r: getattr(r, name)[i][j]


CASES = [
    ("TT-fraccion", lambda r: r.tt_fraction, "0.500754444444444"),
    ("UT1-fraccion", lambda r: r.ut1_fraction, "0.499999165813831"),
    ("GST-grados", lambda r: r.gast_deg, "13.412402380740"),
    ("GST-h", lambda r: r.gast_hms[0], "0"),
    ("GST-min", lambda r: r.gast_hms[1], "53"),
    ("GST-s", lambda r: r.gast_hms[2], "38.976571378"),
]
for name, table, attr in (("NPB", NPB, "npb"), ("C2T-sin-polo", C2T_NO_POLAR, "c2t_no_polar"),
                          ("C2T", C2T, "c2t")):
    for i in range(3):
        for j in range(3):
            CASES.append((f"{name}[{i + 1}{j + 1}]", _m(attr, i, j), table[i][j]))

EXCLUDED = [
    ("§5.3", "IAU 2000A, CIO, ángulos clásicos: modelo no implementado"),
    ("§5.4", "IAU 2000A, equinoccio: modelo no implementado"),
    ("§5.5", "IAU 2006/2000A, CIO, ángulos clásicos: modelo no implementado"),
    ("§5.6", "IAU 2006/2000A, CIO, serie X, Y: modelo no implementado"),
]


def _tol(official: str) -> D:
    return D(1).scaleb(D(official).as_tuple().exponent)


@pytest.fixture(scope="module")
def result():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        return sofa_52()


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_sofa_52(result, cid, get, official):
    assert result.verified
    engine = D(get(result))
    assert (engine - D(official)).copy_abs() <= _tol(official), (cid, engine, official)


def test_counts():
    assert (len(CASES), len(EXCLUDED)) == (33, 4)
    assert len({c[0] for c in CASES}) == 33
