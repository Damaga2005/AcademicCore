# SPDX-License-Identifier: MIT
"""CI-2: régimen sinusoidal permanente con **acoplos múltiples** entre bobinas (límite 4).

`parse_spice` rechaza una bobina que aparece en dos `K` porque su equivalente
con transformador ideal es por parejas. Aquí las inductancias mutuas entran
**directas** en el MNA complejo: cada bobina es una rama con su corriente como
incógnita y la fila de la bobina `i` queda

    V_p − V_q − jω·Σ_j L_ij·I_j = 0           (L_ii = L_i, L_ij = M_ij)

con puntos en el primer pin de cada bobina (un `M > 0` es acoplo aditivo, como
en SPICE; el signo se da con `M`). Acepta |k| = 1 (la matriz de
inductancias puede ser singular), que el equivalente con `T` no admite.

Alcance (lo demás se rehúsa en voz alta):

* elementos `R`, `L`, `C`, `V`, `I` independientes (la fase de la fuente va en
  `parameters["phase"]`, en grados, como en el resto del motor);
* una sola frecuencia ω (rad/s);
* las `M` se dan en henrios (`Fraction`, `Decimal`, `int` o texto). Con
  `M = k·√(L₁L₂)` el llamante decide la precisión de la raíz.

Verificación (falla cerrado):

1. la matriz de inductancias (con las `M` dadas) tiene que ser **semidefinida
   positiva**: todos sus menores principales son ≥ 0, en aritmética exacta
   sobre los números dados. Una `M` demasiado grande no es físicamente
   realizable y se rechaza;
2. el sistema se resuelve en alta precisión (`HIGH_PRECISION`, 50 cifras) y,
   cuando los datos son racionales y las fases caen en los ejes, **también en
   exacto** (`EXACT`); si las dos soluciones difieren más de 10⁻³⁰ del módulo
   mayor, `InvarianteRota`;
3. el residuo del solver (`‖A·x − b‖`) debe ser ≤ 10⁻³⁰.

No cubre: transitorio, DC, dependientes, no lineales, varias frecuencias ni el
parser (`parse_spice` sigue rechazando varias `K`; esto es un camino explícito).
Que pase en los casos probados no demuestra la corrección general.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from itertools import combinations

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.math.decimal_complex import (
    DecimalComplex, complex_from_polar,
)
from academic_core.domain.circuits.math.linsolve.problem import (
    ComplexLinearProblem, NumericMode,
)
from academic_core.domain.circuits.math.linsolve.result import SolveStatus
from academic_core.domain.circuits.math.linsolve.solver import solve
from academic_core.domain.circuits.math.rational import RationalComplex
from academic_core.domain.circuits.math.trig import decimal_pi, make_context
from academic_core.domain.circuits.mna.errors import UnsupportedElementError

__all__ = ["InformeAcoplado", "solve_rps_acoplada"]

_TIPOS = frozenset({"R", "L", "C", "V", "I"})
_TOPE_BOBINAS = 10          # menores principales: 2^n subconjuntos
_TOL = Decimal("1e-30")


@dataclass
class InformeAcoplado:
    omega: Decimal
    tensiones: dict = field(default_factory=dict)    # nudo -> DecimalComplex (pico, convenio e^{+jωt})
    corrientes: dict = field(default_factory=dict)   # ref -> DecimalComplex, del pin 1 (o +) al 2 (o −)
    exacto: bool = False                             # ¿se resolvió también en EXACT y coincidió?
    residuo: Decimal = Decimal(0)
    comprobaciones: list = field(default_factory=list)


def _frac(x, nombre: str) -> Fraction:
    if isinstance(x, bool) or isinstance(x, float):
        raise EntradaInvalida(f"{nombre}: float/bool no se admite ({x!r}); da Fraction, Decimal, int o texto")
    try:
        return Fraction(Decimal(x)) if isinstance(x, (Decimal, str)) else Fraction(x)
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{nombre} no es un número: {x!r}") from exc


def _menores_no_negativos(m: list[list[Fraction]]) -> None:
    """Todos los menores principales ≥ 0 (semidefinida positiva), en Fraction."""
    n = len(m)
    for tam in range(1, n + 1):
        for idx in combinations(range(n), tam):
            sub = [[m[i][j] for j in idx] for i in idx]
            if _det(sub) < 0:
                raise EntradaInvalida(
                    "la matriz de inductancias no es semidefinida positiva "
                    f"(menor principal {tuple(i for i in idx)} negativo): alguna M excede "
                    "√(Li·Lj) o la combinación de acoplos no es realizable")


def _det(a: list[list[Fraction]]) -> Fraction:
    n = len(a)
    a = [fila[:] for fila in a]
    det = Fraction(1)
    for c in range(n):
        piv = next((r for r in range(c, n) if a[r][c] != 0), None)
        if piv is None:
            return Fraction(0)
        if piv != c:
            a[c], a[piv] = a[piv], a[c]
            det = -det
        det *= a[c][c]
        for r in range(c + 1, n):
            f = a[r][c] / a[c][c]
            if f:
                a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return det


def _fase_eje(grados: Decimal) -> int | None:
    """k tal que e^{jφ} = jᵏ, o None si la fase no cae en un eje."""
    if grados % 90 != 0:
        return None
    return int((grados / 90) % 4)


_J = (RationalComplex(Fraction(1), Fraction(0)), RationalComplex(Fraction(0), Fraction(1)),
      RationalComplex(Fraction(-1), Fraction(0)), RationalComplex(Fraction(0), Fraction(-1)))


def _fasor_fuente(comp, racional_posible: bool):
    """(valor RationalComplex | None si no es exacto, valor DecimalComplex)."""
    mag = Decimal(comp.value.to_base())
    fase = Decimal(str((comp.parameters or {}).get("phase", 0)))
    eje = _fase_eje(fase)
    dec = None
    exacto = None
    if eje is not None:
        z = _J[eje]
        exacto = RationalComplex(Fraction(mag) * z.re, Fraction(mag) * z.im)
        dec = DecimalComplex(Decimal(exacto.re.numerator) / Decimal(exacto.re.denominator),
                             Decimal(exacto.im.numerator) / Decimal(exacto.im.denominator))
    else:
        ctx = make_context()
        rad = ctx.divide(ctx.multiply(fase, decimal_pi(ctx)), Decimal(180))
        dec = complex_from_polar(mag, rad)
    return exacto, dec


def solve_rps_acoplada(circuito: Circuit, omega, mutuas) -> InformeAcoplado:
    """RPS con bobinas acopladas. `mutuas`: iterable de `(ref_L1, ref_L2, M_henrios)`."""
    om = _frac(omega, "omega")
    if om <= 0:
        raise EntradaInvalida(f"ω = {omega} no es positiva")
    for c in circuito.components:
        if c.type.upper() not in _TIPOS:
            raise UnsupportedElementError(
                f"{c.ref} ({c.type}) fuera de alcance: solo R, L, C, V, I")
    bobinas = [c for c in circuito.components if c.type.upper() == "L"]
    ref_l = {c.ref.upper(): c for c in bobinas}
    lm: dict[tuple[str, str], Fraction] = {}
    for a, b, m in mutuas:
        a, b = str(a).upper(), str(b).upper()
        if a not in ref_l or b not in ref_l:
            raise EntradaInvalida(f"acoplo {a}–{b}: no son bobinas del circuito")
        if a == b:
            raise EntradaInvalida(f"acoplo de {a} consigo misma")
        par = tuple(sorted((a, b)))
        if par in lm:
            raise EntradaInvalida(f"el acoplo {par[0]}–{par[1]} está dado dos veces")
        lm[par] = _frac(m, f"M({a},{b})")
    # matriz de inductancias y su realizabilidad
    refs = sorted(ref_l)
    if len(refs) > _TOPE_BOBINAS:
        raise EntradaInvalida(f"más de {_TOPE_BOBINAS} bobinas: fuera del alcance de la comprobación de PSD")
    inductancia = {r: Fraction(Decimal(ref_l[r].value.to_base())) for r in refs}
    for r, v in inductancia.items():
        if v <= 0:
            raise EntradaInvalida(f"{r}: L = {v} no es positiva")
    mat = [[inductancia[a] if a == b else lm.get(tuple(sorted((a, b))), Fraction(0)) for b in refs]
           for a in refs]
    _menores_no_negativos(mat)

    nudos = sorted({n for c in circuito.components for n in c.pins.values()} - {"0"})
    ix = {n: i for i, n in enumerate(nudos)}
    ramas = [c.ref.upper() for c in circuito.components if c.type.upper() in ("L", "V")]
    rx = {r: len(nudos) + i for i, r in enumerate(ramas)}
    n = len(nudos) + len(ramas)
    if n == 0:
        raise EntradaInvalida("circuito vacío")

    def pines(c):
        if c.type.upper() in ("V", "I"):
            return c.pins["+"], c.pins["-"]
        return c.pins["1"], c.pins["2"]

    # --- construcción genérica: se llama dos veces (decimal, y racional si cabe) ---
    def construye(racional: bool):
        cero = RationalComplex.zero() if racional else DecimalComplex.zero()
        A = [[cero for _ in range(n)] for _ in range(n)]
        b = [cero for _ in range(n)]

        def num(f: Fraction):
            if racional:
                return RationalComplex(f, Fraction(0))
            return DecimalComplex(Decimal(f.numerator) / Decimal(f.denominator), Decimal(0))

        def imag(f: Fraction):
            if racional:
                return RationalComplex(Fraction(0), f)
            return DecimalComplex(Decimal(0), Decimal(f.numerator) / Decimal(f.denominator))

        def suma(i, j, z):
            A[i][j] = A[i][j] + z
        for c in circuito.components:
            t = c.type.upper()
            p, q = pines(c)
            val = Fraction(Decimal(c.value.to_base())) if t in ("R", "L", "C") else None
            if t in ("R", "C"):
                if val <= 0:
                    raise EntradaInvalida(f"{c.ref}: valor {val} no es positivo")
                y = num(1 / val) if t == "R" else imag(om * val)
                for a_, b_, sg in ((p, p, 1), (q, q, 1), (p, q, -1), (q, p, -1)):
                    if a_ != "0" and b_ != "0":
                        suma(ix[a_], ix[b_], y if sg > 0 else -y)
            elif t in ("L", "V"):
                k = rx[c.ref.upper()]
                if p != "0":
                    suma(ix[p], k, num(Fraction(1)))
                    suma(k, ix[p], num(Fraction(1)))
                if q != "0":
                    suma(ix[q], k, num(Fraction(-1)))
                    suma(k, ix[q], num(Fraction(-1)))
                if t == "V":
                    ex, dec = _fasor_fuente(c, racional)
                    if racional:
                        if ex is None:
                            return None
                        b[k] = ex
                    else:
                        b[k] = dec
            else:  # I
                ex, dec = _fasor_fuente(c, racional)
                if racional and ex is None:
                    return None
                z = ex if racional else dec
                if p != "0":
                    b[ix[p]] = b[ix[p]] - z
                if q != "0":
                    b[ix[q]] = b[ix[q]] + z
        # parte inductiva: −jω·L_ij en la fila de la bobina i, columna de la bobina j
        for a_i, a in enumerate(refs):
            for b_i, bb in enumerate(refs):
                suma(rx[a], rx[bb], imag(-om * mat[a_i][b_i]))
        return A, b

    informe = InformeAcoplado(omega=Decimal(om.numerator) / Decimal(om.denominator))
    A, b = construye(False)
    res = solve(ComplexLinearProblem.from_sequences(A, b), NumericMode.HIGH_PRECISION)
    if res.status != SolveStatus.SOLVED:
        raise InvarianteRota(f"el sistema acoplado no se resuelve: {res.status} ({'; '.join(res.diagnostics)})")
    if res.residual_norm is not None and res.residual_norm > _TOL:
        raise InvarianteRota(f"residuo {res.residual_norm} > {_TOL}")
    informe.residuo = res.residual_norm or Decimal(0)
    sol = list(res.solution)

    rac = construye(True)
    if rac is not None:
        Ar, br = rac
        exacto = solve(ComplexLinearProblem.from_sequences(Ar, br), NumericMode.EXACT)
        if exacto.status != SolveStatus.SOLVED:
            raise InvarianteRota(f"EXACT no resuelve lo que HIGH_PRECISION sí: {exacto.status}")
        escala = max([abs(z.re) for z in sol] + [abs(z.im) for z in sol] + [Decimal(1)])
        for zd, ze in zip(sol, exacto.solution):
            zed = ze.to_decimal()
            if abs(zd.re - zed.re) > _TOL * escala or abs(zd.im - zed.im) > _TOL * escala:
                raise InvarianteRota("EXACT y HIGH_PRECISION no coinciden")
        informe.exacto = True
        informe.comprobaciones.append("EXACT = HIGH_PRECISION (< 1e-30 del módulo mayor)")
    else:
        informe.comprobaciones.append("sin segundo camino exacto (fase fuera de los ejes)")
    informe.comprobaciones.append(f"PSD de la matriz de inductancias ({len(refs)} bobinas)")
    informe.comprobaciones.append(f"residuo {informe.residuo}")

    v = {"0": DecimalComplex.zero()}
    for nodo in nudos:
        v[nodo] = sol[ix[nodo]]
    informe.tensiones = v
    for c in circuito.components:
        t = c.type.upper()
        p, q = pines(c)
        if t in ("L", "V"):
            informe.corrientes[c.ref.upper()] = sol[rx[c.ref.upper()]]
        elif t == "R":
            informe.corrientes[c.ref.upper()] = (v[p] - v[q]) / Decimal(c.value.to_base())
        elif t == "C":
            w = DecimalComplex(Decimal(0), informe.omega * Decimal(c.value.to_base()))
            informe.corrientes[c.ref.upper()] = w * (v[p] - v[q])
    return informe
