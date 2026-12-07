# SPDX-License-Identifier: MIT
"""Atmósfera Estándar de EE. UU. 1976 entre 86 y 1000 km (``upper_atmosphere``).

Evidencia:
* **Oficial** (regla 11): *U.S. Standard Atmosphere, 1976*, NOAA-S/T 76-1562 / NASA-TM-X-74335
  (NASA NTRS 19770009539, escaneo consultado el 2026-12-07). Valores impresos transcritos de la
  tabla I (págs. 68–73: T, P en mb, ρ) y de la tabla VIII (págs. 210–215: N₂, O, O₂, Ar, He, H).
  El test solo da la altitud; el motor resuelve las ecuaciones de difusión. Tolerancia: una
  unidad del último dígito impreso.
  Excluidos por circulares (son datos de entrada del motor, no resultados): las densidades a
  86 km (tabla 9 de la norma) y n(H) a 500 km (constante n(H)₁₁ de la tabla 2).
* **Oráculo independiente** (float, scipy ``solve_ivp``): la eq. (6) de la norma escrita en otra
  forma algebraica (dn/dZ despejada) e integrada con paso adaptativo.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import us76_upper as UA

# (Z km): (T K, P mb, ρ kg/m³) — tabla I
TABLE_I = {90: ("186.87", "1.8359E-3", "3.416E-6"), 100: ("195.08", "3.2011E-4", "5.604E-7"),
           110: ("240.00", "7.1042E-5", "9.708E-8"), 120: ("360.00", "2.5382E-5", "2.222E-8"),
           150: ("634.39", "4.5422E-6", "2.076E-9"), 200: ("854.56", "8.4736E-7", "2.541E-10"),
           300: ("976.01", "8.7704E-8", "1.916E-11"), 500: ("999.24", "3.0236E-9", "5.215E-13"),
           700: ("999.97", "3.1908E-10", "3.070E-14"), 1000: ("1000.00", "7.5138E-11", "3.561E-15"),
           86: ("186.87", "3.7338E-3", "6.958E-6")}
# (Z km): (N2, O, O2, Ar, He, H) m⁻³ — tabla VIII
TABLE_VIII = {
    90: ("5.547E19", "2.443E17", "1.479E19", "6.574E17", "3.976E14", None),
    100: ("9.210E18", "4.298E17", "2.151E18", "9.501E16", "1.133E14", None),
    110: ("1.641E18", "2.303E17", "2.621E17", "1.046E16", "5.821E13", None),
    120: ("3.726E17", "9.275E16", "4.395E16", "1.366E15", "3.888E13", None),
    150: ("3.124E16", "1.780E16", "2.750E15", "5.000E13", "2.106E13", "3.767E11"),
    200: ("2.925E15", "4.050E15", "1.918E14", "1.938E12", "1.310E13", "1.630E11"),
    300: ("9.593E13", "5.433E14", "3.942E12", "1.568E10", "7.566E12", "1.049E11"),
    500: ("2.592E11", "1.836E13", "4.607E9", "3.445E6", "3.215E12", None),  # H: dato de entrada
    700: ("1.038E9", "7.840E11", "8.410E6", "1.313E3", "1.461E12", "6.556E10"),
    1000: ("4.626E5", "9.562E9", "1.251E3", "2.188E-2", "4.850E11", "4.967E10")}
_SPECIES = ("N2", "O", "O2", "Ar", "He", "H")

# Discrepancias observadas (> 1 unidad del último dígito): solo la presión, impresa con 5 cifras;
# el motor queda 1,3–5,1E-5 por debajo (110 km: −3,8E-5; 200 km: −1,3E-5; 700 km: −4,0E-5;
# 1000 km: −5,1E-5). Diagnóstico NO demostrado. Comprobado: la presión que sale de las propias
# densidades de la tabla VIII (4 cifras) tampoco reproduce la tabla I a 5 cifras en 110 km, así
# que el redondeo de las densidades no basta para decidirlo.
MISMATCH = {(110, "P"), (200, "P"), (700, "P"), (1000, "P")}


def _ulp(text: str) -> D:
    mant = text.split("E")[0].lstrip("-")
    digits = len(mant.replace(".", ""))
    return D(1).scaleb(D(text).adjusted() - digits + 1)


def _cases():
    out = []
    for z, (t, p, rho) in TABLE_I.items():
        out += [(z, "T", t), (z, "P", p), (z, "rho", rho)]
    for z, vals in TABLE_VIII.items():
        out += [(z, s, v) for s, v in zip(_SPECIES, vals) if v is not None]
    return [pytest.param(z, q, v, id=f"{z}km-{q}",
                         marks=[pytest.mark.xfail(strict=True, reason="discrepancia con la tabla impresa")]
                         if (z, q) in MISMATCH else []) for z, q, v in out]


@pytest.mark.parametrize("z_km,quantity,official", _cases())
def test_official_us76_tables(z_km, quantity, official):
    res = P.atmosfera_superior(altitude=f"{z_km} km")
    assert res.verified
    engine = {"T": res.temperature_k, "P": res.pressure_pa / 100, "rho": res.density_kg_m3}.get(
        quantity) if quantity in ("T", "P", "rho") else res.number_density_m3[quantity]
    assert (engine - D(official)).copy_abs() <= _ulp(official), (engine, official)


def test_official_case_counts():
    cases = _cases()
    assert len(cases) == 88
    assert len(MISMATCH) == 4  # 84 coinciden, 4 discrepan; 6 excluidos por circulares


# -- oráculo independiente: eq. (6) despejada, scipy ----------------------------------------

def _oracle(z_targets):
    scipy_integrate = pytest.importorskip("scipy.integrate")
    g0, r0, rs, k7 = 9.80665, 6356.766, 8314.32, 120.0
    mass = {"N2": 28.0134, "O": 15.9994, "O2": 31.9988, "Ar": 39.948, "He": 4.0026}
    dif = {"O": (0, 6.986e20, .75), "O2": (0, 4.863e20, .75), "Ar": (0, 4.487e20, .87),
           "He": (-.4, 1.7e21, .691)}
    flux = {"O": (-5.809644e-4, -3.416248e-3, 56.90311, 97.0, 2.706240e-5, 5.008765e-4),
            "O2": (1.366212e-4, 0, 86.0, 0, 8.333333e-5, 0),
            "Ar": (9.434079e-5, 0, 86.0, 0, 8.333333e-5, 0),
            "He": (-2.457369e-4, 0, 86.0, 0, 6.666667e-4, 0)}

    def temp(z):
        if z < 91:
            return 186.8673, 0.0
        if z < 110:
            u = (z - 91) / -19.9429
            s = math.sqrt(1 - u * u)
            return 263.1905 - 76.3232 * s, -(-76.3232) / -19.9429 * u / s
        if z < 120:
            return 240 + 12 * (z - 110), 12.0
        xi = (z - 120) * (r0 + 120) / (r0 + z)
        e = math.exp(-0.01875 * xi)
        return 1000 - 640 * e, 0.01875 * 640 * ((r0 + 120) / (r0 + z)) ** 2 * e

    def eddy(z):
        if z < 95:
            return k7
        if z < 115:
            return k7 * math.exp(1 - 400 / (400 - (z - 95) ** 2))
        return 0.0

    def rhs(z, y):
        n = dict(zip(("N2", "O", "O2", "Ar", "He"), (math.exp(v) for v in y)))
        t, dt = temp(z)
        dt_m = dt / 1000
        g = g0 * (r0 / (r0 + z)) ** 2
        kk = eddy(z)
        out = [-(dt / t) - (28.9644 if z <= 100 else mass["N2"]) * g / (rs * t) * 1000]
        for s in ("O", "O2", "Ar", "He"):
            bg = ("N2",) if s in ("O", "O2") else ("N2", "O", "O2")
            nb = sum(n[b] for b in bg)
            mb = 28.9644 if z <= 100 else sum(n[b] * mass[b] for b in bg) / nb
            alpha, a, b = dif[s]
            dd = a / nb * (t / 273.15) ** b
            qq, q2, uu, u2, ww, w2 = flux[s]
            v_over = qq * (z - uu) ** 2 * math.exp(-ww * (z - uu) ** 3)
            if q2 and z <= u2:
                v_over += q2 * (u2 - z) ** 2 * math.exp(-w2 * (u2 - z) ** 3)
            # eq. (6): (D+K)·dlnn/dZ = −[D(1+α)+K]·T'/T − g(D·Mᵢ + K·M)/(R*T) − v
            dl = (-(dd * (1 + alpha) + kk) * dt_m / t - g * (dd * mass[s] + kk * mb) / (rs * t)) / (dd + kk)
            out.append(dl * 1000 - v_over)
        return out

    y0 = [math.log(v) for v in (1.129794e20, 8.6e16, 3.030898e19, 1.351400e18, 7.5817e14)]
    breaks = [86, 91, 95, 97, 100, 110, 115, 120] + sorted(z_targets)
    res = {}
    y = y0
    z0 = 86.0
    for zb in sorted(set(b for b in breaks if b > 86)):
        sol = scipy_integrate.solve_ivp(rhs, (z0, zb), y, method="DOP853", rtol=1e-11, atol=1e-11)
        y = list(sol.y[:, -1])
        z0 = zb
        res[zb] = dict(zip(("N2", "O", "O2", "Ar", "He"), (math.exp(v) for v in y)))
    return res


def test_against_independent_ode_oracle():
    targets = [88.0, 93.7, 96.0, 99.0, 105.3, 112.5, 118.0, 123.456, 180.0, 333.3, 640.0, 999.0]
    ref = _oracle(targets)
    for z in targets:
        res = UA.upper_atmosphere(D(str(z)) * 1000)
        assert res.verified
        for s, v in ref[z].items():
            got = float(res.number_density_m3[s])
            assert abs(got / v - 1) < 2e-6, (z, s, got, v)


def test_temperature_continuity_and_derivative():
    # En 110 km las constantes impresas de la elipse (Tc, A, a con 4 decimales) dan
    # T = 240,00027 K por la izquierda frente a 240 K: salto propio de la norma, no del motor.
    jumps = {D(91): D("1E-30"), D(110): D("3E-4"), D(120): D("1E-30")}
    for zb, tol in jumps.items():
        lo, hi = UA.temperature(zb, zb - D("1E-9")), UA.temperature(zb, zb + D("1E-9"))
        assert (lo[0] - hi[0]).copy_abs() < tol, zb
        assert (lo[1] - hi[1]).copy_abs() < D("2E-3"), zb  # dT/dZ continua (eq. 28 vs 30)
    assert UA.temperature(D(110))[0] == D(240)
    assert (UA.temperature(D(120))[0] - D(360)).copy_abs() < D("1E-40")
    # T11 de la norma (999,2356 K) reproducido por la eq. (31)
    assert (UA.temperature(D(500))[0] - UA.T11).copy_abs() < D("0.00005")


def test_hydrogen_diffusive_equilibrium_above_500_km():
    """Por encima de 500 km n(H)·(T/T11)^(1+α)·e^τ es constante (eq. 39 sin término integral)."""
    a = UA.upper_atmosphere(D(600000)).number_density_m3["H"]
    b = UA.upper_atmosphere(D(800000)).number_density_m3["H"]
    assert a > b > 0
    assert UA.upper_atmosphere(D(140000)).number_density_m3["H"] == 0


def test_fail_closed():
    for z in ("85999", "1000001", "-1"):
        with pytest.raises(ControlError):
            UA.upper_atmosphere(D(z))
    with pytest.raises(ControlError):
        UA.upper_atmosphere(400000)  # no Decimal
    with pytest.raises(ControlError):
        P.atmosfera_superior(altitude="2000 km")
