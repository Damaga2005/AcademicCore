# SPDX-License-Identifier: MIT
"""Atmósfera Estándar de EE. UU. 1976 entre 86 y 1000 km (NOAA-S/T 76-1562, parte 1).

Implementa las ecuaciones de la norma:

* temperatura cinética T(Z) en cuatro tramos: isoterma 86–91 km (eq. 25), elipse 91–110 km
  (eq. 27), lineal 110–120 km (eq. 29) y exponencial 120–1000 km (eq. 31);
* densidad numérica de N₂ por la eq. (38) (M = M₀ hasta 100 km, M(N₂) por encima);
* O, O₂, Ar y He por la eq. (35) con f(Z) de la eq. (36), el término de flujo de la eq. (37),
  la difusión molecular de la eq. (8) y la turbulenta K(Z) de las eqs. (7a–c);
* H entre 150 y 1000 km por las eqs. (39–40);
* presión P = Σnᵢ·k·T (eq. 33c) y densidad ρ = Σnᵢ·Mᵢ/N_A (eq. 42).

Constantes de las tablas 2, 3, 5, 6, 7 y 9 de la norma. Integración: Simpson en una malla fija
(0,05 km hasta 120 km, 0,1 km hasta 150 km, 0,5 km por encima), con los cambios de régimen
(91, 95, 97, 100, 110, 115, 120, 150, 500 km) en nodos de la malla. Segundo camino: la misma
integral con paso doble (comprobación de convergencia), p = ρR*T/M y Σnᵢ = P·N_A/(R*·T).

Decisiones de lectura del texto (no son ajustes a las tablas):

* gas de fondo para la difusión de O y O₂: N₂ (densidad n(N₂), masa M(N₂) por encima de 100 km);
  para Ar y He: N₂ + O + O₂ (su suma y su masa media por encima de 100 km); M₀ por debajo de
  100 km en todos los casos (texto de la sección «The species O, O₂, Ar, and He»);
* gas de fondo para la difusión de H: la suma de N₂, O, O₂, Ar y He; por encima de 500 km el
  término integral de la eq. (39) se desprecia, como dice el texto de la norma;
* masas atómicas M(O) = M(O₂)/2 (apéndice A) y M(H) = M(H₂)/2 (por analogía; la norma no la
  imprime en las tablas consultadas).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare, compare_abs

UPPER_ATMOSPHERE_VERSION = "ae-us76-upper/1"

D = Decimal
# Tabla 2
K_BOLTZMANN = D("1.380622E-23")
N_AVOGADRO = D("6.022169E26")
R_STAR = D("8314.32")
G0 = D("9.80665")
R0_KM = D("6356.766")
# Tabla 3 y apéndice A
M0 = D("28.9644")
M_N2, M_O2, M_AR, M_HE = D("28.0134"), D("31.9988"), D("39.948"), D("4.0026")
M_O = M_O2 / 2
M_H = D("2.01594") / 2
MOLAR_MASS = {"N2": M_N2, "O": M_O, "O2": M_O2, "Ar": M_AR, "He": M_HE, "H": M_H}
# Tabla 9: densidades numéricas a 86 km (m⁻³)
N86 = {"N2": D("1.129794E20"), "O": D("8.6E16"), "O2": D("3.030898E19"),
       "Ar": D("1.351400E18"), "He": D("7.5817E14")}
# Tabla 6: (alfa, a [m⁻¹s⁻¹], b)
DIFFUSION = {"O": (D(0), D("6.986E20"), D("0.750")), "O2": (D(0), D("4.863E20"), D("0.750")),
             "Ar": (D(0), D("4.487E20"), D("0.870")), "He": (D("-0.40"), D("1.700E21"), D("0.691")),
             "H": (D("-0.25"), D("3.305E21"), D("0.500"))}
# Tabla 7: (Q, q, U, u, W, w) en km
FLUX = {"O": (D("-5.809644E-4"), D("-3.416248E-3"), D("56.90311"), D("97.0"), D("2.706240E-5"),
              D("5.008765E-4")),
        "O2": (D("1.366212E-4"), D(0), D("86.000"), None, D("8.333333E-5"), None),
        "Ar": (D("9.434079E-5"), D(0), D("86.000"), None, D("8.333333E-5"), None),
        "He": (D("-2.457369E-4"), D(0), D("86.000"), None, D("6.666667E-4"), None)}
# Temperatura (tabla 5, eqs. 25–32)
T7 = D("186.8673")
TC, A_ELL, a_ELL = D("263.1905"), D("-76.3232"), D("-19.9429")
T9, LK9, T10, TINF = D("240.0"), D("12.0"), D("360.0"), D("1000.0")
LAMBDA = D("0.01875")
K7 = D("1.2E2")
N_H_500 = D("8.0E10")
PHI_H = D("7.2E11")
T11 = D("999.2356")

_SEGMENTS = ((D(86), D(91), D("0.05")), (D(91), D(95), D("0.05")), (D(95), D(97), D("0.05")),
             (D(97), D(100), D("0.05")), (D(100), D(110), D("0.05")), (D(110), D(115), D("0.05")),
             (D(115), D(120), D("0.05")), (D(120), D(150), D("0.1")), (D(150), D(500), D("0.5")),
             (D(500), D(1000), D("0.5")))
_SPECIES = ("N2", "O", "O2", "Ar", "He")
_CONVERGENCE_TOL = D("1E-5")  # en ln n: 1E-5 relativo en la densidad (tablas: 4 cifras)


def temperature(z_km: Decimal, zr: Decimal | None = None) -> tuple:
    """(T [K], dT/dZ [K/km]) de la norma para 86 <= Z <= 1000 km.

    ``zr`` elige el tramo (por defecto el de ``z_km``): en una frontera da el límite de ese lado.
    Las constantes impresas de la elipse (4 cifras) dejan un salto de 2,7E-4 K en 110 km.
    """
    ctx = make_context()
    zr = z_km if zr is None else zr
    if zr < 91:
        return T7, D(0)
    if zr < 110:
        u = ctx.divide(ctx.subtract(z_km, D(91)), a_ELL)
        root = ctx.sqrt(ctx.subtract(D(1), ctx.multiply(u, u)))
        t = ctx.add(TC, ctx.multiply(A_ELL, root))
        dt = ctx.divide(ctx.multiply(ctx.divide(ctx.minus(A_ELL), a_ELL), u), root)
        return t, dt
    if zr < 120:
        return ctx.add(T9, ctx.multiply(LK9, ctx.subtract(z_km, D(110)))), LK9
    xi = ctx.divide(ctx.multiply(ctx.subtract(z_km, D(120)), ctx.add(R0_KM, D(120))),
                    ctx.add(R0_KM, z_km))
    e = ctx.exp(ctx.minus(ctx.multiply(LAMBDA, xi)))
    t = ctx.subtract(TINF, ctx.multiply(ctx.subtract(TINF, T10), e))
    ratio = ctx.divide(ctx.add(R0_KM, D(120)), ctx.add(R0_KM, z_km))
    dt = ctx.multiply(ctx.multiply(ctx.multiply(LAMBDA, ctx.subtract(TINF, T10)),
                                   ctx.multiply(ratio, ratio)), e)
    return t, dt


def _gravity(z_km: Decimal) -> Decimal:
    ctx = make_context()
    r = ctx.divide(R0_KM, ctx.add(R0_KM, z_km))
    return ctx.multiply(G0, ctx.multiply(r, r))


def _eddy(z_km: Decimal, zr: Decimal) -> Decimal:
    ctx = make_context()
    if zr < 95:
        return K7
    if zr < 115:
        d = ctx.subtract(z_km, D(95))
        den = ctx.subtract(D(400), ctx.multiply(d, d))
        if den <= 0:  # límite por la izquierda en 115 km: exp(−∞) = 0
            return D(0)
        return ctx.multiply(K7, ctx.exp(ctx.subtract(D(1), ctx.divide(D(400), den))))
    return D(0)


def _flux(species: str, z_km: Decimal, zr: Decimal) -> Decimal:
    """vᵢ/(Dᵢ + K) [km⁻¹], eq. (37); el término en q solo para O y Z <= 97 km."""
    ctx = make_context()
    q_big, q_small, u_big, u_small, w_big, w_small = FLUX[species]
    d = ctx.subtract(z_km, u_big)
    out = ctx.multiply(ctx.multiply(q_big, ctx.multiply(d, d)),
                       ctx.exp(ctx.minus(ctx.multiply(w_big, ctx.power(d, 3)))))
    if q_small != 0 and zr < u_small:
        e = ctx.subtract(u_small, z_km)
        out = ctx.add(out, ctx.multiply(ctx.multiply(q_small, ctx.multiply(e, e)),
                                        ctx.exp(ctx.minus(ctx.multiply(w_small, ctx.power(e, 3))))))
    return out


def _background(species: str, zr: Decimal, dens: dict) -> tuple:
    """(n de fondo [m⁻³], M de fondo [kg/kmol]) según la lectura documentada arriba."""
    ctx = make_context()
    if species in ("O", "O2"):
        names = ("N2",)
    elif species in ("Ar", "He"):
        names = ("N2", "O", "O2")
    else:  # H
        names = _SPECIES
    n = D(0)
    nm = D(0)
    for s in names:
        n = ctx.add(n, dens[s])
        nm = ctx.add(nm, ctx.multiply(dens[s], MOLAR_MASS[s]))
    if zr < 100:
        return n, M0
    return n, ctx.divide(nm, n)


def _f_species(species: str, z_km: Decimal, zr: Decimal, t: Decimal, dt_km: Decimal, g: Decimal,
               k_eddy: Decimal, dens: dict) -> Decimal:
    """Integrando de la eq. (35) sin el término T₇/T, en km⁻¹."""
    ctx = make_context()
    alpha, a, b = DIFFUSION[species]
    n_bg, m_bg = _background(species, zr, dens)
    diff = ctx.multiply(ctx.divide(a, n_bg),
                        ctx.exp(ctx.multiply(b, ctx.ln(ctx.divide(t, D("273.15"))))))
    dt_m = ctx.divide(dt_km, D(1000))
    bracket = ctx.add(MOLAR_MASS[species], ctx.divide(ctx.multiply(ctx.multiply(alpha, R_STAR), dt_m), g))
    if k_eddy != 0:
        bracket = ctx.add(bracket, ctx.divide(ctx.multiply(m_bg, k_eddy), diff))
    share = ctx.divide(diff, ctx.add(diff, k_eddy))
    f = ctx.multiply(ctx.multiply(ctx.divide(g, ctx.multiply(R_STAR, t)), share), bracket)
    return ctx.add(ctx.multiply(f, D(1000)), _flux(species, z_km, zr))


def _f_n2(zr: Decimal, t: Decimal, g: Decimal) -> Decimal:
    ctx = make_context()
    m = M0 if zr < 100 else M_N2
    return ctx.multiply(ctx.divide(ctx.multiply(m, g), ctx.multiply(R_STAR, t)), D(1000))


def _f_tau(t: Decimal, g: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.multiply(ctx.divide(ctx.multiply(g, M_H), ctx.multiply(R_STAR, t)), D(1000))


def _f_h_flux(z_km: Decimal, t: Decimal, tau_rel: Decimal, dens: dict) -> Decimal:
    """φ/D(H)·(T/T₁₁)^(1+α)·e^τ en m⁻³ por km (eq. 39)."""
    ctx = make_context()
    alpha, a, b = DIFFUSION["H"]
    n_bg, _ = _background("H", z_km, dens)
    diff = ctx.multiply(ctx.divide(a, n_bg), ctx.exp(ctx.multiply(b, ctx.ln(ctx.divide(t, D("273.15"))))))
    pw = ctx.exp(ctx.multiply(ctx.add(D(1), alpha), ctx.ln(ctx.divide(t, T11))))
    return ctx.multiply(ctx.multiply(ctx.multiply(ctx.divide(PHI_H, diff), pw), ctx.exp(tau_rel)), D(1000))




def _grid() -> list:
    ctx = make_context()
    pts = [D(86)]
    for a, b, h in _SEGMENTS:
        n = int(ctx.divide(ctx.subtract(b, a), h))
        if n % 4:  # pragma: no cover - invariante de la malla
            raise AssertionError("cada tramo debe tener un número de pasos múltiplo de 4")
        pts.extend(ctx.add(a, ctx.multiply(h, D(i))) for i in range(1, n + 1))
    return pts


def _cumulative(zs: list, f_hi: list, f_lo: list | None = None) -> tuple:
    """Integral acumulado: Simpson en los nodos pares, cuadrática h/12·(5f₀+8f₁−f₂) en los
    impares; y Simpson de paso doble en los nodos múltiplo de 4 (segundo camino).

    ``f_hi[i]`` es el integrando en el nodo i como inicio de panel (límite por encima) y
    ``f_lo[i]`` como final de panel (límite por debajo): distintos solo en las fronteras de
    régimen, donde el integrando salta (p. ej. M₀ → M(N₂) en 100 km).
    """
    ctx = make_context()
    f_lo = f_hi if f_lo is None else f_lo
    n = len(zs)
    fine = [D(0)] * n
    coarse = {0: D(0)}
    for i in range(0, n - 1, 2):
        h = ctx.subtract(zs[i + 1], zs[i])
        f0, f1, f2 = f_hi[i], f_hi[i + 1], f_lo[i + 2]
        fine[i + 1] = ctx.add(fine[i], ctx.multiply(ctx.divide(h, D(12)), ctx.subtract(
            ctx.add(ctx.multiply(D(5), f0), ctx.multiply(D(8), f1)), f2)))
        fine[i + 2] = ctx.add(fine[i], ctx.multiply(ctx.divide(h, D(3)),
                                                    ctx.add(ctx.add(f0, ctx.multiply(D(4), f1)), f2)))
        if (i + 2) % 4 == 0:
            j = i - 2
            coarse[i + 2] = ctx.add(coarse[j], ctx.multiply(ctx.divide(ctx.multiply(D(2), h), D(3)),
                                                            ctx.add(ctx.add(f_hi[j], ctx.multiply(D(4), f_hi[i])), f2)))
    return fine, coarse


def _density(species: str, t: Decimal, integral: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.multiply(ctx.multiply(N86[species], ctx.divide(T7, t)), ctx.exp(ctx.minus(integral)))


_BOUNDARIES = frozenset(b for _a, b, _h in _SEGMENTS[:-1])
_SIDE = D("1E-9")


def _species_f(species: str, z: Decimal, env: tuple, dens: dict) -> Decimal:
    t, dt, g, k, zr = env
    if species == "N2":
        return _f_n2(zr, t, g)
    return _f_species(species, z, zr, t, dt, g, k, dens)


def _env(z: Decimal, zr: Decimal | None = None) -> tuple:
    zr = z if zr is None else zr
    t, dt = temperature(z, zr)
    return t, dt, _gravity(z), _eddy(z, zr), zr


@lru_cache(maxsize=1)
def _profile() -> dict:
    """Malla de 86 a 1000 km: entorno, integrandos, integrales (fino y doble) y densidades."""
    ctx = make_context()
    zs = _grid()
    env_hi = [_env(z, ctx.add(z, _SIDE)) if z in _BOUNDARIES else _env(z) for z in zs]
    env_lo = [_env(z, ctx.subtract(z, _SIDE)) if z in _BOUNDARIES else e for z, e in zip(zs, env_hi)]
    dens = [dict() for _ in zs]
    f_hi, f_lo, fine, coarse = {}, {}, {}, {}
    for s in _SPECIES:
        f_hi[s] = [_species_f(s, z, e, d) for z, e, d in zip(zs, env_hi, dens)]
        f_lo[s] = [_species_f(s, z, e, d) if z in _BOUNDARIES else fh
                   for z, e, d, fh in zip(zs, env_lo, dens, f_hi[s])]
        fine[s], coarse[s] = _cumulative(zs, f_hi[s], f_lo[s])
        for i, (e, d) in enumerate(zip(env_hi, dens)):
            d[s] = _density(s, e[0], fine[s][i])
    # Hidrógeno desde 150 km: τ referido a 150 km y luego al nodo de 500 km.
    i150 = zs.index(D(150))
    i500 = zs.index(D(500))
    zh = zs[i150:]
    tau_f = [_f_tau(env_hi[i][0], env_hi[i][2]) for i in range(i150, len(zs))]
    tau, tau_c = _cumulative(zh, tau_f)
    tau500 = tau[i500 - i150]
    jf = [_f_h_flux(zs[i], env_hi[i][0], ctx.subtract(tau[i - i150], tau500), dens[i])
          for i in range(i150, len(zs))]
    jint, j_c = _cumulative(zh, jf)
    return {"z": zs, "env": env_hi, "dens": dens, "f": f_hi, "fine": fine, "coarse": coarse,
            "i150": i150, "tau": tau, "tau_c": tau_c, "tau_f": tau_f, "tau500": tau500,
            "j": jint, "j_c": j_c, "jf": jf, "j500": jint[i500 - i150]}


def _hydrogen(t: Decimal, tau: Decimal, j: Decimal, tau500: Decimal, j500: Decimal) -> Decimal:
    ctx = make_context()
    alpha = DIFFUSION["H"][0]
    pw = ctx.exp(ctx.multiply(ctx.add(D(1), alpha), ctx.ln(ctx.divide(T11, t))))
    return ctx.multiply(ctx.multiply(ctx.subtract(N_H_500, ctx.subtract(j, j500)), pw),
                        ctx.exp(ctx.minus(ctx.subtract(tau, tau500))))


@dataclass(frozen=True)
class UpperAtmosphere:
    altitude_m: Decimal
    temperature_k: Decimal
    pressure_pa: Decimal
    density_kg_m3: Decimal
    number_density_m3: dict     # N2, O, O2, Ar, He, H (H = 0 por debajo de 150 km)
    mean_molar_mass: Decimal
    checks: tuple
    hypotheses: tuple = (
        "Atmósfera Estándar de EE. UU. 1976, 86–1000 km (ecuaciones de la parte 1 de la norma)",
        "gas de fondo para la difusión: N₂ para O y O₂; N₂+O+O₂ para Ar y He; las cinco para H",
        "M(O) = M(O₂)/2 (apéndice A); M(H) = M(H₂)/2 (por analogía)",
        "Simpson con malla de 0,05/0,1/0,5 km; régimen medio (T∞ = 1000 K), sin variación solar")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)


def upper_atmosphere(altitude_m: Decimal) -> UpperAtmosphere:
    """T, P, ρ y densidades numéricas de la norma de 1976 para 86 km <= Z <= 1000 km."""
    if isinstance(altitude_m, bool) or not isinstance(altitude_m, Decimal) or not altitude_m.is_finite():
        raise ControlError(ControlStatus.INVALID, "altitud debe ser un Decimal finito")
    if not D(86000) <= altitude_m <= D(1000000):
        raise ControlError(ControlStatus.UNSUPPORTED, "atmósfera superior: solo 86–1000 km")
    ctx = make_context()
    z = ctx.divide(altitude_m, D(1000))
    p = _profile()
    zs = p["z"]
    # nodo base: el último nodo <= z
    lo, hi = 0, len(zs) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if zs[mid] <= z:
            lo = mid
        else:
            hi = mid - 1
    k = lo
    t, dt = temperature(z)
    dens: dict = {}
    if zs[k] == z:
        dens = dict(p["dens"][k])
        integ = {s: p["fine"][s][k] for s in _SPECIES}
    else:
        zm = ctx.divide(ctx.add(zs[k], z), D(2))
        env_m, env_z = _env(zm, zm), _env(z, zm)
        dm: dict = {}
        integ = {}
        length = ctx.subtract(z, zs[k])
        for s in _SPECIES:
            fk = p["f"][s][k]
            fm = _species_f(s, zm, env_m, dm)
            fz = _species_f(s, z, env_z, dens)
            half = ctx.divide(length, D(2))
            im = ctx.add(p["fine"][s][k], ctx.multiply(ctx.divide(half, D(12)), ctx.subtract(
                ctx.add(ctx.multiply(D(5), fk), ctx.multiply(D(8), fm)), fz)))
            iz = ctx.add(p["fine"][s][k], ctx.multiply(ctx.divide(length, D(6)),
                                                       ctx.add(ctx.add(fk, ctx.multiply(D(4), fm)), fz)))
            dm[s] = _density(s, env_m[0], im)
            dens[s] = _density(s, t, iz)
            integ[s] = iz
    # hidrógeno
    if z >= 150:
        j = k - p["i150"]
        if zs[k] == z:
            tau_z, j_z = p["tau"][j], p["j"][j]
        else:
            zm = ctx.divide(ctx.add(zs[k], z), D(2))
            length = ctx.subtract(z, zs[k])
            half = ctx.divide(length, D(2))
            tm, _ = temperature(zm)
            ftm, ftz, ftk = _f_tau(tm, _gravity(zm)), _f_tau(t, _gravity(z)), p["tau_f"][j]
            tau_m = ctx.add(p["tau"][j], ctx.multiply(ctx.divide(half, D(12)), ctx.subtract(
                ctx.add(ctx.multiply(D(5), ftk), ctx.multiply(D(8), ftm)), ftz)))
            tau_z = ctx.add(p["tau"][j], ctx.multiply(ctx.divide(length, D(6)),
                                                      ctx.add(ctx.add(ftk, ctx.multiply(D(4), ftm)), ftz)))
            dm2 = {}
            env_m = _env(zm, zm)
            for s in _SPECIES:  # densidades en el punto medio (de fondo para D(H))
                fk = p["f"][s][k]
                fm = _species_f(s, zm, env_m, dm2)
                fz = _species_f(s, z, _env(z, zm), {**dens})
                im = ctx.add(p["fine"][s][k], ctx.multiply(ctx.divide(half, D(12)), ctx.subtract(
                    ctx.add(ctx.multiply(D(5), fk), ctx.multiply(D(8), fm)), fz)))
                dm2[s] = _density(s, env_m[0], im)
            fjk = p["jf"][j]
            fjm = _f_h_flux(zm, tm, ctx.subtract(tau_m, p["tau500"]), dm2)
            fjz = _f_h_flux(z, t, ctx.subtract(tau_z, p["tau500"]), dens)
            j_z = ctx.add(p["j"][j], ctx.multiply(ctx.divide(length, D(6)),
                                                  ctx.add(ctx.add(fjk, ctx.multiply(D(4), fjm)), fjz)))
        if z > 500:
            # Norma, tras la eq. (40): por encima de 500 km D(H) es tan grande frente a φ que el
            # término integral «can be neglected» (H en equilibrio difusivo). Se aplica tal cual.
            j_z = p["j500"]
        dens["H"] = _hydrogen(t, tau_z, j_z, p["tau500"], p["j500"])
    else:
        dens["H"] = D(0)
    total = D(0)
    mass = D(0)
    for s, n in dens.items():
        total = ctx.add(total, n)
        mass = ctx.add(mass, ctx.multiply(n, MOLAR_MASS[s]))
    pressure = ctx.multiply(ctx.multiply(total, K_BOLTZMANN), t)
    rho = ctx.divide(mass, N_AVOGADRO)
    mbar = ctx.divide(mass, total)
    # Segundo camino: convergencia (paso doble) en el último nodo múltiplo de 4 <= z.
    k4 = k - (k % 4)
    conv = D(0)
    for s in _SPECIES:
        conv = max(conv, ctx.abs(ctx.subtract(p["fine"][s][k4], p["coarse"][s][k4])))
    if z >= 150:
        j4 = (k4 - p["i150"])
        if j4 >= 0:
            conv = max(conv, ctx.abs(ctx.subtract(p["tau"][j4], p["tau_c"][j4])))
    # Error estimado del paso fino por Richardson: |fino − doble|/15 (Simpson, orden 4).
    err = ctx.divide(conv, D(15))
    checks = (Check("convergencia de Simpson: |fino − paso doble|/15 en ln n", err <= _CONVERGENCE_TOL,
                    err, _CONVERGENCE_TOL),
              # Las constantes de la norma no son coherentes entre sí: k ≠ R*/N_A en 5,8E-6
              # relativo (lo dice la propia norma, tabla 2 y texto de R*); tolerancia 1E-5.
              compare("ρ = P·M/(R*·T)", rho,
                      ctx.divide(ctx.multiply(pressure, mbar), ctx.multiply(R_STAR, t)), D("1E-5")),
              Check("densidades positivas", all(n >= 0 for n in dens.values()) and total > 0, D(0), D(0)))
    return UpperAtmosphere(altitude_m, t, pressure, rho, dens, mbar, checks)
