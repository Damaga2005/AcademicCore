# SPDX-License-Identifier: MIT
"""Equilibrio químico a (T,P) y temperatura adiabática (núcleo tipo CEA, datos como entrada).

El motor NO embebe tablas de especies: cada especie entra con sus coeficientes NASA de
7 coeficientes (rango de validez incluido) como dato del enunciado/usuario, igual que
Cantera/CEA reciben sus bases de datos. La composición de equilibrio se obtiene
minimizando G(T,P) con balances atómicos: se resuelven los potenciales elementales π
con Newton amortiguado en Decimal. La temperatura adiabática es bisección sobre la
entalpía del equilibrio (H_eq(T) = H_reactantes(T_inicial)).

Convenciones NASA: Cp/R = a1+a2T+a3T²+a4T³+a5T⁴;
H/(RT) = a1 + a2T/2 + a3T²/3 + a4T³/4 + a5T⁴/5 + a6/T;
S/R = a1·lnT + a2T + a3T²/2 + a4T³/3 + a5T⁴/4 + a7.  G/(RT) = H/(RT) − S/R.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.advanced_orbit import _invert_matrix

EQUILIBRIUM_VERSION = "ae-chem-equilibrium/1"

_D = Decimal
_R_GAS = _D("8.31446261815324")  # J/(mol·K), CODATA


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v


@dataclass(frozen=True)
class SpeciesThermo:
    """Especie con composición (átomos por mol, alineada con la tupla de elementos del
    problema) y coeficientes NASA a1..a7 válidos en [t_min_k, t_max_k]."""
    name: str
    atoms: tuple
    nasa_coeffs: tuple
    t_min_k: Decimal
    t_max_k: Decimal

    def __post_init__(self):
        if len(self.nasa_coeffs) != 7:
            raise _fail(ControlStatus.INVALID, f"{self.name}: 7 coeficientes NASA")
        if _pos(self.t_max_k, "Tmax") <= _pos(self.t_min_k, "Tmin"):
            raise _fail(ControlStatus.INVALID, f"{self.name}: rango térmico vacío")


def nasa_h_over_rt(coeffs: tuple, temperature_k: object) -> Decimal:
    t = _pos(temperature_k, "T")
    a = tuple(_dec(c, "coeficiente NASA") for c in coeffs)
    ctx = make_context()
    t2 = ctx.multiply(t, t)
    return ctx.add(ctx.add(ctx.add(a[0], ctx.divide(ctx.multiply(a[1], t), 2)),
                           ctx.divide(ctx.multiply(a[2], t2), 3)),
                   ctx.add(ctx.divide(ctx.multiply(a[3], ctx.multiply(t2, t)), 4),
                           ctx.add(ctx.divide(ctx.multiply(a[4], ctx.multiply(t2, t2)), 5),
                                   ctx.divide(a[5], t))))


def nasa_s_over_r(coeffs: tuple, temperature_k: object) -> Decimal:
    t = _pos(temperature_k, "T")
    a = tuple(_dec(c, "coeficiente NASA") for c in coeffs)
    ctx = make_context()
    t2 = ctx.multiply(t, t)
    return ctx.add(ctx.add(ctx.add(ctx.multiply(a[0], ctx.ln(t)), ctx.multiply(a[1], t)),
                           ctx.divide(ctx.multiply(a[2], t2), 2)),
                   ctx.add(ctx.divide(ctx.multiply(a[3], ctx.multiply(t2, t)), 3),
                           ctx.add(ctx.divide(ctx.multiply(a[4], ctx.multiply(t2, t2)), 4), a[6])))


def species_enthalpy_j_mol(*, coeffs: tuple, temperature_k: object) -> Decimal:
    """Entalpía molar h = R·T·(H/RT) (J/mol) con los coeficientes NASA dados."""
    t = _pos(temperature_k, "T")
    ctx = make_context()
    return ctx.multiply(ctx.multiply(_R_GAS, t), nasa_h_over_rt(coeffs, t))


@dataclass(frozen=True)
class EquilibriumResult:
    species_names: tuple
    moles: tuple
    element_potentials: tuple
    gibbs_over_rt: Decimal
    iterations: int


def _check_species(species: tuple, n_elements: int, temperature: Decimal) -> None:
    if not species:
        raise _fail(ControlStatus.INVALID, "sin especies")
    for sp in species:
        if len(sp.atoms) != n_elements:
            raise _fail(ControlStatus.INVALID,
                        f"{sp.name}: composición no alineada con los elementos")
        tuple(_nonneg(a, f"átomos de {sp.name}") for a in sp.atoms)
        if not (sp.t_min_k <= temperature <= sp.t_max_k):
            raise _fail(ControlStatus.INVALID,
                        f"{sp.name}: T={temperature} fuera de [{sp.t_min_k}, {sp.t_max_k}] K")


def equilibrium_tp(*, species: tuple, elements: tuple, atom_balance: tuple,
                   temperature_k: object, pressure_bar: object,
                   max_iterations: int = 100) -> EquilibriumResult:
    """Composición de equilibrio a (T,P): minimiza G/RT = Σ n_i(γ_i + ln(n_i/N)) sujeto a
    A·n = b, con γ_i = g_i°(T)/(RT) + ln(P/1 bar). Newton amortiguado sobre (π, ln N)
    con continuación en la escala de γ (s·γ, s: 0.05→1) para robustez inicial."""
    temp = _pos(temperature_k, "T")
    press = _pos(pressure_bar, "presión (bar)")
    n_el = len(elements)
    if len(atom_balance) != n_el or n_el == 0:
        raise _fail(ControlStatus.INVALID, "balance atómico alineado con los elementos")
    bal = tuple(_nonneg(b, "átomo total") for b in atom_balance)
    if sum(bal, _D(0)) <= 0:
        raise _fail(ControlStatus.INVALID, "balance atómico nulo")
    _check_species(species, n_el, temp)
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    ctx = make_context()
    gamma = []
    for sp in species:
        g_over_rt = ctx.subtract(nasa_h_over_rt(sp.nasa_coeffs, temp),
                                 nasa_s_over_r(sp.nasa_coeffs, temp))
        gamma.append(ctx.add(g_over_rt, ctx.ln(press)))
    atoms = [tuple(_dec(a, "átomo") for a in sp.atoms) for sp in species]
    n_sp = len(species)
    bal_total = sum(bal, _D(0))

    def solve_stage(gamma_s, pot, lnn):
        def moles_of(p_, l_):
            out = []
            for i in range(n_sp):
                expo = ctx.subtract(ctx.subtract(l_, gamma_s[i]),
                                    sum((ctx.multiply(atoms[i][j], p_[j])
                                         for j in range(n_el)), _D(0)))
                if expo > 600:
                    raise _fail(ControlStatus.UNSUPPORTED, "exponente desbordado")
                out.append(ctx.exp(expo))
            return out

        def residuals(p_, l_):
            n = moles_of(p_, l_)
            res = [ctx.subtract(sum((ctx.multiply(atoms[i][j], n[i])
                                      for i in range(n_sp)), _D(0)), bal[j])
                   for j in range(n_el)]
            res.append(ctx.subtract(sum(n, _D(0)), ctx.exp(l_)))
            return res, n

        def cost(res):
            return sum((ctx.multiply(r, r) for r in res), _D(0))

        pot = list(pot)
        res, moles = residuals(pot, lnn)
        cur = cost(res)
        tol = ctx.multiply(_D("1E-24"), ctx.max(1, bal_total))
        for _it in range(max_iterations):
            if max(ctx.abs(r) for r in res) < tol:
                return pot, lnn, moles
            dim = n_el + 1
            jac = [[_D(0)] * dim for _ in range(dim)]
            for j in range(n_el):
                for k in range(n_el):
                    jac[j][k] = ctx.minus(sum(
                        (ctx.multiply(ctx.multiply(atoms[i][j], atoms[i][k]), moles[i])
                         for i in range(n_sp)), _D(0)))
                jac[j][n_el] = sum((ctx.multiply(atoms[i][j], moles[i])
                                    for i in range(n_sp)), _D(0))
            for k in range(n_el):
                jac[n_el][k] = ctx.minus(sum(
                    (ctx.multiply(atoms[i][k], moles[i]) for i in range(n_sp)), _D(0)))
            jac[n_el][n_el] = ctx.subtract(sum(moles, _D(0)), ctx.exp(lnn))
            inv = _invert_matrix([list(row) for row in jac], ctx)
            step = [ctx.minus(sum((ctx.multiply(inv[i][k], res[k])
                                   for k in range(dim)), _D(0))) for i in range(dim)]
            lam = _D(1)
            accepted = False
            for _halve in range(50):
                new_pot = [ctx.add(pot[j], ctx.multiply(lam, step[j])) for j in range(n_el)]
                new_lnn = ctx.add(lnn, ctx.multiply(lam, step[n_el]))
                try:
                    new_res, new_moles = residuals(new_pot, new_lnn)
                except ControlError:
                    lam = ctx.divide(lam, 2)
                    continue
                new_cost = cost(new_res)
                if new_cost <= cur:
                    pot, lnn, res, moles, cur = new_pot, new_lnn, new_res, new_moles, new_cost
                    accepted = True
                    break
                lam = ctx.divide(lam, 2)
            if not accepted:
                # Estancamiento en el suelo numérico Decimal: convergido si el residuo
                # ya es despreciable frente al balance (cancelación exp/sumas ~1e-27).
                if max(ctx.abs(r) for r in res) < ctx.multiply(_D("1E-20"),
                                                              ctx.max(1, bal_total)):
                    return pot, lnn, moles
                raise _fail(ControlStatus.UNSUPPORTED, "Newton de equilibrio sin descenso")
        raise _fail(ControlStatus.UNSUPPORTED, "etapa de continuación sin converger")

    pot = [_D(0)] * n_el
    lnn = ctx.ln(bal_total)
    s_cur = _D(0)
    s_next = _D("0.05")
    total_iters = 0
    moles = None
    while True:
        gamma_s = [ctx.multiply(s_next, g) for g in gamma]
        try:
            pot, lnn, moles = solve_stage(gamma_s, pot, lnn)
            total_iters += 1
        except ControlError:
            if ctx.subtract(s_next, s_cur) <= _D("0.002"):
                raise _fail(ControlStatus.UNSUPPORTED,
                            "continuación de equilibrio sin converger")
            s_next = ctx.divide(ctx.add(s_cur, s_next), 2)
            continue
        s_cur = s_next
        if s_cur >= 1:
            break
        s_next = min([ctx.add(s_cur, ctx.multiply(_D("0.8"), ctx.max(s_cur, _D("0.05")))), _D(1)])
    n_tot = sum(moles, _D(0))
    gibbs = _D(0)
    for i in range(n_sp):
        if moles[i] > 0:
            gibbs = ctx.add(gibbs, ctx.multiply(moles[i], ctx.add(
                gamma[i], ctx.ln(ctx.divide(moles[i], n_tot)))))
    return EquilibriumResult(tuple(sp.name for sp in species), tuple(moles),
                             tuple(pot), gibbs, total_iters)


@dataclass(frozen=True)
class AdiabaticFlameResult:
    temperature_k: Decimal
    equilibrium: EquilibriumResult
    reactant_enthalpy_j: Decimal
    product_enthalpy_j: Decimal


def adiabatic_equilibrium_temperature(*, species: tuple, elements: tuple,
                                      reactant_moles: tuple, reactant_temperature_k: object,
                                      pressure_bar: object, t_low_k: object, t_high_k: object,
                                      tolerance_k: object = _D("0.01")) -> AdiabaticFlameResult:
    """Temperatura adiabática a P constante por bisección: H_eq(T) = H_react(T_inicial),
    con los balances atómicos derivados de los moles de reactantes (especies del conjunto)."""
    n_el = len(elements)
    if len(reactant_moles) != len(species):
        raise _fail(ControlStatus.INVALID, "un mol inicial por especie")
    t_react = _pos(reactant_temperature_k, "T de reactantes")
    lo, hi = _pos(t_low_k, "T baja"), _pos(t_high_k, "T alta")
    tol = _pos(tolerance_k, "tolerancia")
    ctx = make_context()
    _check_species(species, n_el, t_react)
    moles_r = tuple(_nonneg(m, "mol inicial") for m in reactant_moles)
    bal = tuple(sum((ctx.multiply(_dec(species[i].atoms[j], "átomo"), moles_r[i])
                     for i in range(len(species))), _D(0)) for j in range(n_el))
    h_react = sum((ctx.multiply(moles_r[i],
                                species_enthalpy_j_mol(coeffs=species[i].nasa_coeffs,
                                                       temperature_k=t_react))
                   for i in range(len(species))), _D(0))

    def h_eq(temp):
        eq = equilibrium_tp(species=species, elements=elements, atom_balance=bal,
                            temperature_k=temp, pressure_bar=pressure_bar)
        h = sum((ctx.multiply(eq.moles[i],
                              species_enthalpy_j_mol(coeffs=species[i].nasa_coeffs,
                                                     temperature_k=temp))
                 for i in range(len(species))), _D(0))
        return h, eq

    h_lo, _ = h_eq(lo)
    h_hi, _ = h_eq(hi)
    if not (h_lo <= h_react <= h_hi):
        raise _fail(ControlStatus.UNSUPPORTED,
                    "H de reactantes fuera del intervalo [H_eq(Tbaja), H_eq(Talta)]")
    eq = None
    mid = lo
    h_mid = h_lo
    for _ in range(200):
        mid = ctx.divide(ctx.add(lo, hi), 2)
        h_mid, eq = h_eq(mid)
        if ctx.subtract(hi, lo) <= tol:
            break
        if h_mid < h_react:
            lo = mid
        else:
            hi = mid
    return AdiabaticFlameResult(mid, eq, h_react, h_mid)
