# SPDX-License-Identifier: MIT
"""AE tiempo sidéreo local: ejemplo resuelto del curso Virginia Tech AOE 4134 (regla 11).

Fuente: Virginia Tech AOE 4134 *Astromechanics*, apuntes «13. Time Considerations - Local Sidereal
Time», pp. 1-6. Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/13LocalSiderealTime.pdf>.

**Enunciado transcrito.**
- Hora: 1:45:30.0 PM EST del 5 de diciembre de 2001. La fuente dice «add 5 hours» para pasar a GMT, así que se
  transcribe como 13:45:30.0 UTC−05:00.
- Lugar: Blacksburg, longitud 80° 24.5 min W.
- Método 1, dato del enunciado: θgST = 100.7147308° el 1 de enero de 2001 a las 0:0:0.0.

**Entradas públicas.** ``problems.tiempo_sidereo`` (método 2, GMST a 0 h con T) y
``problems.tiempo_sidereo_desde_epoca`` (método 1). Tolerancia: una unidad del último dígito impreso.

**Discrepancias** (``xfail`` estricto, con diagnóstico demostrado). Son defectos de la fuente, no del motor:
- **θgST0 y θgST del método 2:** la fuente redondea T a 0.01926078. Con ese T sale exactamente el
  793.8635304 impreso; con el T exacto, 0.0192607802874…, sale 73.8635407°. La diferencia es 1.03E-5°.
- **θgST, θLST y su forma horaria del método 1:** la propia expresión impresa de la fuente,
  100.7147308 + 1.00273790935·338.781597222·360, da 122396.0089197, es decir 356.0089197°, y no el 356.008896
  impreso. Es una errata del documento, y θLST y la forma horaria la arrastran. Las cifras de 4 decimales
  (122396.0089 y 275.6006) sí coinciden.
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


def m2():
    return P.tiempo_sidereo(date="2001-12-05 13:45:30.0 UTC-05:00", longitude="80 deg 24.5 arcmin W")


def m1():
    return P.tiempo_sidereo_desde_epoca(gst_epoch="100.7147308 deg", epoch="2001-01-01 00:00:00.0 UT",
                                        date="2001-12-05 13:45:30.0 UTC-05:00", longitude="80 deg 24.5 arcmin W")


RONDEO_T = pytest.mark.xfail(strict=True, reason="la fuente redondea T a 0.01926078 (ver docstring)")
ERRATA = pytest.mark.xfail(strict=True, reason="errata de la fuente: su expresión da 356.0089197 (ver docstring)")

CASES = [
    ("m2-JD0", m2, lambda r: r.jd0, "2452248.5"),
    ("m2-T_UT1", m2, lambda r: r.t_ut1, "0.01926078"),
    pytest.param("m2-thetaGST0", m2, lambda r: r.gmst0_deg, "73.8635304", marks=RONDEO_T, id="m2-thetaGST0"),
    pytest.param("m2-thetaGST", m2, lambda r: r.gmst_deg, "356.0089096", marks=RONDEO_T, id="m2-thetaGST"),
    ("m2-thetaLST", m2, lambda r: r.lst_deg, "275.6006"),
    ("m1-ED", m1, lambda r: r.elapsed_days, "338.78159722"),
    ("m1-thetaGST-sin-reducir", m1, lambda r: r.gst_unwrapped_deg, "122396.0089"),
    pytest.param("m1-thetaGST", m1, lambda r: r.gst_deg, "356.008896", marks=ERRATA, id="m1-thetaGST"),
    pytest.param("m1-thetaLST", m1, lambda r: r.lst_deg, "275.6005627", marks=ERRATA, id="m1-thetaLST"),
    pytest.param("m1-LST-s", m1, lambda r: r.lst_hms[2], "24.3506", marks=ERRATA, id="m1-LST-s"),
]


def _tol(official: str) -> D:
    return D(1).scaleb(D(official).as_tuple().exponent)


def _is_param(c):
    return hasattr(c, "marks")


def _ids(c):
    return c.id if _is_param(c) else c[0]


@pytest.mark.parametrize("cid,solve,get,official", CASES, ids=[_ids(c) for c in CASES])
def test_vt_sidereo(cid, solve, get, official):
    res = solve()
    assert res.verified
    engine = D(get(res))
    assert (engine - D(official)).copy_abs() <= _tol(official), (cid, engine, official)


def test_lst_horas_minutos_metodo1():
    h, m, _ = m1().lst_hms
    assert (h, m) == (18, 22)       # 18h 22′, impresos


def test_diagnostico_redondeo_de_t():
    # La fuente imprime T = 0.01926078; con ese T su polinomio da exactamente su 793.8635304
    t = D("0.01926078")
    assert D("100.4606184") + D("36000.77005361") * t + D("0.00038793") * t * t == D("793.863530377083774093624612")


def test_recuento():
    xf = [c for c in CASES if _is_param(c)]
    assert (len(CASES), len(xf)) == (10, 5)
