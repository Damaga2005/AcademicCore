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

Alcance del MNA directo: `R`, `L`, `C`, `V`, `I` independientes (la fase de la
fuente va en `parameters["phase"]`, en grados); una ω (rad/s); las `M` en henrios
(`Fraction`, `Decimal`, `int` o texto; con `M = k·√(L₁L₂)` el llamante decide la
precisión de la raíz).

Verificación (falla cerrado):

1. la matriz de inductancias tiene que ser **semidefinida positiva**: desde el
   2026-11-08 por LDLᵀ exacta en `Fraction` (`_ldl_psd`, n³; antes, todos los
   menores principales, 2^n, con tope de 10 bobinas, que se quitó);
2. el sistema se resuelve en alta precisión (`HIGH_PRECISION`, 50 cifras, también
   al montar los coeficientes desde el 2026-11-08: antes se montaban a 28 y una
   M = 1/3 se rechazaba en falso) y, cuando los datos son racionales y las fases
   caen en los ejes, **también en exacto** (`EXACT`); si difieren más de 10⁻³⁰ del
   módulo mayor, `InvarianteRota`;
3. el residuo del solver (`‖A·x − b‖`) debe ser ≤ 10⁻³⁰.

Desde el 2026-11-08 (L4), lo que antes se rehusaba va por el **equivalente exacto
por modos** (`equivalente_acoplado`: L = Λ·D·Λᵀ, una bobina por modo y
transformadores ideales; Λ y D racionales): dependientes E, G, H, F (también
controladas por la corriente de una bobina acoplada), op-amp ideal y T
(`solve_rps_acoplada`, en el MNA complejo del motor), varias frecuencias
(`solve_rps_acoplada_multi`), DC (`solve_dc_acoplada`) y transitorio
(`solve_transitorio_acoplado`). Siguen fuera los no lineales con acoplos.
Que pase en los casos probados no demuestra la corrección general.

La corriente de una bobina acoplada con |k| = 1 (no es variable de estado) tiene
tres caminos: `corriente_acoplada` (Laplace, un tramo), `corriente_acoplada_tramos`
(Laplace por tramos, fuentes DC) y, desde la decimosexta tanda (2026-11-10),
`corriente_acoplada_estado` (leída del estado en cada instante: ondas no DC y
diodos a tramos; nunca exacta).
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

__all__ = ["EquivalenteAcoplado", "InformeAcoplado", "SolucionAcoplada",
           "equivalente_acoplado", "solve_dc_acoplada", "solve_rps_acoplada",
           "solve_transient_acoplado", "TransitorioNumericoAcoplado",
           "solve_rps_acoplada_multi", "solve_transitorio_acoplado",
           "resolver_laplace_acoplado", "corriente_acoplada",
           "corriente_acoplada_tramos", "CorrienteAcopladaTramos",
           "corriente_acoplada_estado", "CorrienteAcopladaEstado"]

_TIPOS = frozenset({"R", "L", "C", "V", "I"})
_TOL = Decimal("1e-30")


@dataclass
class InformeAcoplado:
    omega: Decimal
    tensiones: dict = field(default_factory=dict)    # nodo -> DecimalComplex (pico, convenio e^{+jωt})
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


def _ldl_psd(m: list[list[Fraction]], refs: list) -> tuple:
    """`m = Λ·D·Λᵀ` exacta (Fraction), sin pivoteo, y decide si es semidefinida
    positiva (2026-11-08; antes, todos los menores principales: 2^n, con tope de 10
    bobinas). Sin pivoteo basta: los complementos de Schur de una semidefinida lo son,
    y en una semidefinida un pivote nulo obliga a que su columna restante sea nula.
    Así un pivote < 0, o nulo con algo debajo, prueba que no lo es; y si se llega al
    final, `Λ·D·Λᵀ = m` con `D ≥ 0` prueba que sí. Coste n³/3."""
    n = len(m)
    lam = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    D = [Fraction(0)] * n
    for j in range(n):
        D[j] = m[j][j] - sum(lam[j][k] ** 2 * D[k] for k in range(j))
        if D[j] < 0:
            raise EntradaInvalida(
                "la matriz de inductancias no es semidefinida positiva (pivote "
                f"{D[j]} H en {refs[j]}): alguna M excede √(Li·Lj) o la combinación de "
                "acoplos no es realizable")
        for i in range(j + 1, n):
            resto = m[i][j] - sum(lam[i][k] * lam[j][k] * D[k] for k in range(j))
            if D[j] == 0:
                if resto != 0:
                    raise EntradaInvalida(
                        "la matriz de inductancias no es semidefinida positiva (pivote "
                        f"nulo en {refs[j]} con acoplo restante {resto} H con {refs[i]}): "
                        "no es realizable")
            else:
                lam[i][j] = resto / D[j]
    return lam, D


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
    if any(c.type.upper() in ("D", "Q", "M", "J") for c in circuito.components):
        # 2026-11-09: antes se rehusaba el D (y Q, M, J); pequeña señal sobre el
        # equivalente por modos
        return _rps_pequena_senal(circuito, om, mutuas)
    if any(c.type.upper() not in _TIPOS for c in circuito.components):
        # 2026-11-08 (L4): dependientes, op-amp ideal y T por el equivalente por modos
        return _rps_por_modos(circuito, om, mutuas)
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
    inductancia = {r: Fraction(Decimal(ref_l[r].value.to_base())) for r in refs}
    for r, v in inductancia.items():
        if v <= 0:
            raise EntradaInvalida(f"{r}: L = {v} no es positiva")
    mat = [[inductancia[a] if a == b else lm.get(tuple(sorted((a, b))), Fraction(0)) for b in refs]
           for a in refs]
    _ldl_psd(mat, refs)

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

    from academic_core.domain.circuits.circuits.contrato import con_precision
    # 2026-11-08: los coeficientes racionales (M = 1/3) se pasaban a Decimal con la
    # precisión ambiente (28 cifras) y el HIGH_PRECISION resolvía una red perturbada
    # en 1e-28: no coincidía con el EXACT a 1e-30 y se rechazaba en falso
    with con_precision():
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


# --------------------------------------------------------------------------- #
# 2026-11-08 (L4): el equivalente exacto por modos y lo que se resuelve con él
# --------------------------------------------------------------------------- #

@dataclass
class EquivalenteAcoplado:
    """La red sin acoplos que se comporta igual en DC, alterna y transitorio.

    `L = Λ·D·Λᵀ` (exacta en Fraction): el modo j con `D_j > 0` es una bobina `D_j`
    de un nodo propio a masa (`modos[j]`); cada bobina k es una V de 0 V
    (`amperimetros[k]`, mide su corriente del pin 1 al 2) en serie con los
    secundarios de transformadores ideales de razón `Λ_kj`. Entonces
    `v_k = Σ_j Λ_kj·D_j·m_j'` con `m = Λᵀ·i`: `v = L·i'`. Un modo con `D_j = 0`
    (|k| = 1) no lleva nada. Todo es racional: el equivalente es exacto."""

    circuito: Circuit
    bobinas: list
    lam: list
    D: list
    modos: dict = field(default_factory=dict)          # j -> ref de la bobina de modo
    amperimetros: dict = field(default_factory=dict)   # bobina -> ref de la V de 0 V
    internos: set = field(default_factory=set)         # nodos que añade el equivalente
    #: False si algún D_j o Λ_kj no es decimal finito (va redondeado a 50 cifras)
    exacto: bool = True

    def corrientes_de_modo(self, i: dict) -> dict:
        """m = Λᵀ·i: corriente inicial de cada bobina de modo desde las de las bobinas."""
        out = {}
        for j, ref in self.modos.items():
            out[ref] = sum((self.lam[k][j] * Fraction(i.get(b, 0))
                            for k, b in enumerate(self.bobinas)), Fraction(0))
        return out


def _matriz(circuito: Circuit, mutuas) -> tuple:
    """(bobinas acopladas ordenadas, matriz de inductancias en Fraction)."""
    ref_l = {c.ref.upper(): c for c in circuito.components if c.type.upper() == "L"}
    lm: dict = {}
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
    refs = sorted({x for par in lm for x in par})
    val = {r: Fraction(Decimal(ref_l[r].value.to_base())) for r in refs}
    for r, v in val.items():
        if v <= 0:
            raise EntradaInvalida(f"{r}: L = {v} no es positiva")
    mat = [[val[a] if a == b else lm.get(tuple(sorted((a, b))), Fraction(0)) for b in refs]
           for a in refs]
    return refs, mat


def equivalente_acoplado(circuito: Circuit, mutuas) -> EquivalenteAcoplado:
    """La red con las bobinas acopladas sustituidas por su equivalente por modos."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.mna.errors import MissingReferenceError
    from academic_core.domain.circuits.mna.problem import _reference_net
    from academic_core.domain.circuits.units import Quantity, parse_unit
    mutuas = list(mutuas)
    refs, mat = _matriz(circuito, mutuas)
    lam, D = _ldl_psd(mat, refs)
    try:
        tierra = _reference_net(circuito)
    except MissingReferenceError as exc:
        raise EntradaInvalida(f"el equivalente por modos ata los modos a masa: {exc}") from exc
    usados = {c.ref.upper() for c in circuito.components}
    redes = set(circuito.nets)

    def libre(letra: str, base: int = 9500) -> str:
        while f"{letra}{base}" in usados:
            base += 1
        usados.add(f"{letra}{base}")
        return f"{letra}{base}"

    def nudo(nombre: str) -> str:
        k, n = 0, nombre
        while n in redes:
            k += 1
            n = f"{nombre}_{k}"
        redes.add(n)
        return n

    eq = EquivalenteAcoplado(Circuit(f"{circuito.name} [modos]"), refs, lam, D)
    por_ref = {c.ref.upper(): c for c in circuito.components}
    uh, uno, uv = parse_unit("H"), parse_unit("1"), parse_unit("V")

    def dec(f: Fraction) -> Decimal:
        # exacta si el denominador es de 2 y 5; si no, 50 cifras (y lo dice `exacto`)
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            d = Decimal(f.numerator) / Decimal(f.denominator)
        if Fraction(d) != f:
            eq.exacto = False
        return d

    piezas = []
    nudo_modo = {}
    for j in range(len(refs)):
        if D[j] == 0:
            continue
        nm = nudo(f"_modo{j}")
        nudo_modo[j] = nm
        r = libre("L")
        eq.modos[j] = r
        piezas.append(Component(r, "L", Quantity(dec(D[j]), uh), {"1": nm, "2": tierra},
                                metadata={"papel": f"modo {j}"}))
    for k, b in enumerate(refs):
        c = por_ref[b]
        p, q = c.pins["1"], c.pins["2"]
        am = libre("V")
        eq.amperimetros[b] = am
        a = nudo(f"_{b}_a")
        piezas.append(Component(am, "V", Quantity(Decimal(0), uv), {"+": p, "-": a},
                                metadata={"papel": f"corriente de {b}"}))
        dev = [j for j in range(k + 1) if D[j] != 0 and lam[k][j] != 0]
        if not dev:     # L_kk > 0 implica algún modo: no se llega aquí
            raise InvarianteRota(f"{b}: sin modo que la represente")  # pragma: no cover
        for m_, j in enumerate(dev):
            sig = q if m_ == len(dev) - 1 else nudo(f"_{b}_{m_}")
            piezas.append(Component(libre("T"), "T", Quantity(dec(lam[k][j]), uno),
                                    {"1": nudo_modo[j], "2": tierra, "3": a, "4": sig},
                                    metadata={"papel": f"{b}, modo {j}"}))
            a = sig
    import dataclasses
    for c in circuito.components:
        if c.ref.upper() in eq.amperimetros:
            continue
        if c.type.upper() in ("H", "F"):
            ctrl = str((c.parameters or {}).get("control_ref", "")).upper()
            if ctrl in eq.amperimetros:
                c = dataclasses.replace(c, parameters={**c.parameters,
                                                       "control_ref": eq.amperimetros[ctrl]})
        eq.circuito.add(c)
    for x in piezas:
        eq.circuito.add(x)
    eq.circuito.nets.update(circuito.nets)
    eq.internos = set(eq.circuito.nets) - set(circuito.nets)
    return eq


def _rps_pequena_senal(circuito: Circuit, om: Fraction, mutuas) -> InformeAcoplado:
    """(2026-11-09) Con D, Q, M o J a una ω: el equivalente por modos (lineal en
    las bobinas) en `fasores._pequena_senal` (punto de trabajo por el Newton de CI-9 y
    red incremental, con su segundo camino por `solve_ac`). Convenio de SPICE `.ac`:
    el valor de cada fuente es su polarización y la excitación va en `ac`/`ac_mag`.
    La pequeña señal pide f en Hz: f = ω/(2π) a 50 cifras, así que la ω usada difiere
    de la dada en ~10⁻⁴⁹ relativo; es numérico (`exacto = False`)."""
    from academic_core.domain.circuits.circuits import fasores as FA
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.pasos import Traza
    from academic_core.domain.circuits.math.decimal_complex import complex_from_polar
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    eq = equivalente_acoplado(circuito, list(mutuas))
    with con_precision():
        w = Decimal(om.numerator) / Decimal(om.denominator)
        f = w / (2 * decimal_pi(make_context()))
    inf = FA._pequena_senal(eq.circuito, f"{f} Hz", "pico", Traza())
    out = InformeAcoplado(omega=w)
    def z(par):
        mod, fase = par
        return complex_from_polar(Decimal(mod), Decimal(fase))
    out.tensiones = {n: z(v) for n, v in inf.tensiones.items() if n not in eq.internos}
    amp = {v: k for k, v in eq.amperimetros.items()}
    propios = {c.ref.upper() for c in circuito.components}
    for r, v in inf.corrientes.items():
        if r in amp:
            out.corrientes[amp[r]] = z(v)
        elif r in propios and r not in eq.bobinas:
            out.corrientes[r] = z(v)
    out.comprobaciones.append(
        f"pequeña señal (numérica: Newton de CI-9) a f = ω/2π = {f:.20} Hz; "
        f"PSD exacta (Λ·D·Λᵀ) de {len(eq.bobinas)} bobinas")
    return out


def _rps_por_modos(circuito: Circuit, om: Fraction, mutuas) -> InformeAcoplado:
    """RPS de lo que el MNA directo de arriba no estampa (E, G, H, F, O, T): el
    equivalente por modos en el MNA complejo del motor (`ac.problem`), a la ω dada
    (racional: el EXACT es posible), en HIGH_PRECISION y, si cabe, en EXACT."""
    import dataclasses
    from academic_core.domain.circuits.ac.operating_point import ACOperatingPoint
    from academic_core.domain.circuits.ac.problem import build_ac_problem
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac_problem
    from academic_core.domain.circuits.ac.errors import ACModeError
    from academic_core.domain.circuits.ac.topology import reference_net
    eq = equivalente_acoplado(circuito, mutuas)
    tierra = reference_net(eq.circuito.nets)
    w = Decimal(om.numerator) / Decimal(om.denominator)
    op = ACOperatingPoint.from_frequency("1 Hz", tierra)
    op = dataclasses.replace(op, omega=w)

    def resuelve(modo):
        try:
            prob = build_ac_problem(eq.circuito, op, modo)
        except ACModeError:
            return None
        return solve_ac_problem(prob, modo)
    hp = resuelve(NumericMode.HIGH_PRECISION)
    if hp is None or hp.status != ACStatus.SOLVED:
        raise InvarianteRota(f"el equivalente por modos no se resuelve: "
                             f"{getattr(hp, 'status', None)} ({getattr(hp, 'diagnostics', '')})")
    informe = InformeAcoplado(omega=w)
    ex = resuelve(NumericMode.EXACT) if w * om.denominator == om.numerator else None
    if ex is not None and ex.status == ACStatus.SOLVED:
        escala = max([abs(v.phasor.re) for v in hp.node_voltages]
                     + [abs(v.phasor.im) for v in hp.node_voltages] + [Decimal(1)])
        for a, b in zip(sorted(hp.node_voltages, key=lambda v: v.node),
                        sorted(ex.node_voltages, key=lambda v: v.node)):
            za, zb = a.phasor, b.phasor
            if abs(za.re - zb.re) > _TOL * escala or abs(za.im - zb.im) > _TOL * escala:
                raise InvarianteRota("EXACT y HIGH_PRECISION no coinciden (por modos)")
        informe.exacto = eq.exacto
        informe.comprobaciones.append(
            "por modos: EXACT = HIGH_PRECISION" + ("" if eq.exacto else
                                                   " (Λ o D redondeados a 50 cifras)"))
    else:
        informe.comprobaciones.append("por modos: sin segundo camino exacto")
    informe.comprobaciones.append(
        f"PSD exacta (Λ·D·Λᵀ) de {len(eq.bobinas)} bobinas; KCL {hp.kcl_max_residual}, "
        f"KVL {hp.kvl_max_residual}")
    informe.residuo = max(hp.kcl_max_residual or Decimal(0), hp.kvl_max_residual or Decimal(0))
    informe.tensiones = {v.node: v.phasor for v in hp.node_voltages if v.node not in eq.internos}
    informe.tensiones.setdefault("0", DecimalComplex.zero())
    amp = {v: k for k, v in eq.amperimetros.items()}
    for bc in hp.branch_currents:
        r = bc.ref.upper()
        if r in amp:
            informe.corrientes[amp[r]] = bc.current
        elif r in {c.ref.upper() for c in circuito.components}:
            informe.corrientes[r] = bc.current
    return informe


def solve_rps_acoplada_multi(circuito: Circuit, frecuencias: dict, mutuas,
                             amplitud: str = "pico"):
    """Varias frecuencias con acoplos: el equivalente por modos en
    `fasores.solve_fasorial_multi` (superposición; 0 Hz es DC). Los nodos internos
    del equivalente se quitan y la corriente de cada bobina acoplada es la de su
    amperímetro."""
    from academic_core.domain.circuits.circuits.fasores import solve_fasorial_multi
    eq = equivalente_acoplado(circuito, mutuas)
    # los amperímetros son V de 0 V: cualquier frecuencia; en todas valen 0
    f0 = next(iter(frecuencias.values()), "0 Hz")
    out = solve_fasorial_multi(eq.circuito, {**frecuencias,
                                             **{v: f0 for v in eq.amperimetros.values()}},
                               amplitud)
    amp = {v: k for k, v in eq.amperimetros.items()}
    propios = {c.ref.upper() for c in circuito.components}
    for inf in out.por_frecuencia.values():
        inf.tensiones = {n: v for n, v in inf.tensiones.items() if n not in eq.internos}
        corr = {}
        for r, v in inf.corrientes.items():
            if r in amp:
                corr[amp[r]] = v
            elif r in propios and r not in eq.bobinas:
                corr[r] = v
        inf.corrientes = corr
        inf.potencias = {r: v for r, v in inf.potencias.items() if r in propios}
    return out


def solve_dc_acoplada(circuito: Circuit, mutuas):
    """DC con acoplos: en DC las bobinas (acopladas o no) son cortos y las M no
    intervienen (v = L·i' con i' = 0). Se comprueba que la matriz es física y se
    resuelve con `dc_completo.resuelve_dc_completo` (exacto, o el conjunto de
    soluciones si es singular y compatible)."""
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    refs, mat = _matriz(circuito, list(mutuas))
    _ldl_psd(mat, refs)
    out = resuelve_dc_completo(circuito)
    out.traza.anade("ASSUME", "DC", f"acoplos entre {', '.join(refs)}",
                    motivo="en DC i' = 0: las M no cambian nada; cada bobina es un corto")
    return out


@dataclass
class TransitorioNumericoAcoplado:
    """(2026-11-09) `solve_transient` (numérico, BE/TR/BDF2) sobre el equivalente por
    modos: admite lo que admite ese motor, transistores (Q, M, J) y diodos de Shockley
    incluidos. `tension(nodo)` quita los nodos internos; `corriente(bobina)` es
    i = Λ⁻ᵀ·m con m las corrientes de las bobinas de modo (sin modos nulos)."""

    resultado: object
    equivalente: EquivalenteAcoplado

    @property
    def tiempos(self):
        return self.resultado.times

    def tension(self, nudo: str):
        if nudo in self.equivalente.internos:
            raise EntradaInvalida(f"{nudo} es un nodo interno del equivalente")
        return self.resultado.node_trajectory(nudo)

    def corriente(self, ref: str):
        eq, r = self.equivalente, ref.upper()
        if r not in eq.bobinas:
            return self.resultado.inductor_current(r)
        n = len(eq.bobinas)
        if len(eq.modos) != n:
            raise EntradaInvalida(f"{ref}: con |k| = 1 hay modos nulos y la corriente de "
                                  "cada bobina acoplada no es una variable de estado")
        k = eq.bobinas.index(r)
        x = [Fraction(0)] * n
        for i in range(n):
            x[i] = Fraction(int(i == k)) - sum(eq.lam[i][j] * x[j] for j in range(i))
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            pistas = [(Decimal(x[j].numerator) / Decimal(x[j].denominator),
                       self.resultado.inductor_current(eq.modos[j])) for j in range(n) if x[j]]
            return tuple(sum((c * tr[i] for c, tr in pistas), Decimal(0))
                         for i in range(len(self.resultado.times)))


def solve_transient_acoplado(circuito: Circuit, mutuas, config) -> TransitorioNumericoAcoplado:
    """Transitorio **numérico** con acoplos (2026-11-09): el equivalente por modos en
    `mna.transient.solve_transient`. Es el camino para transistores con acoplos (el
    exacto, `solve_transitorio_acoplado`, cubre lineales y diodos a tramos)."""
    from academic_core.domain.circuits.mna.transient import TransientStatus, solve_transient
    eq = equivalente_acoplado(circuito, list(mutuas))
    res = solve_transient(eq.circuito, config)
    if res.status != TransientStatus.COMPLETED:
        raise EntradaInvalida(f"transitorio numérico: {res.status.value} "
                              f"({'; '.join(res.diagnostics)})")
    return TransitorioNumericoAcoplado(res, eq)


@dataclass
class SolucionAcoplada:
    """La corriente de una bobina acoplada en el transitorio: `i = Λ^{-T}·m`, con m
    la corriente de cada bobina de modo (una `SolucionTransitorio` por modo)."""

    bobina: str
    coeficientes: dict      # ref del modo -> coeficiente de (Λ^{-T})
    modos: dict             # ref del modo -> SolucionTransitorio
    tipo: str = "L"
    unidad_x: str = "A"

    @property
    def exacto(self) -> bool:
        return all(s.exacto for s in self.modos.values())

    def evalua(self, t) -> Decimal:
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            return sum((Decimal(c.numerator) / Decimal(c.denominator) * self.modos[r].evalua(t)
                        for r, c in self.coeficientes.items() if c != 0), Decimal(0))


def solve_transitorio_acoplado(tramos: list, ref: str, mutuas, estado, traza=None,
                               modelos: dict | None = None):
    """Transitorio con bobinas acopladas: cada tramo por su equivalente por modos
    en `transitorio.solve_transitorio` (orden N por Laplace, exacto si las raíces lo
    son). Con `modelos` (diodos a tramos, 2026-11-09; antes «no lineales con
    acoplos» no tenía camino), por `transitorio.solve_con_diodos` sobre el mismo
    equivalente: el equivalente es lineal y los diodos quedan como estaban. El estado inicial «valores» da la corriente de cada bobina acoplada y se
    pasa a los modos (m = Λᵀ·i); «permanente» usa el equivalente del circuito previo.
    `ref`: un C o una L sin acoplar, o una bobina acoplada (entonces una resolución
    por modo e `i = Λ^{-T}·m`, que exige que no haya modos nulos: con |k| = 1 la
    corriente de cada bobina no es una variable de estado)."""
    import dataclasses
    from academic_core.domain.circuits.circuits import transitorio as T
    from academic_core.domain.circuits.circuits.pasos import Traza
    traza = Traza() if traza is None else traza
    mutuas = list(mutuas)
    eqs = [equivalente_acoplado(tr.circuito, mutuas) for tr in tramos]
    nuevos = [dataclasses.replace(tr, circuito=e.circuito) for tr, e in zip(tramos, eqs)]
    e0 = eqs[0]
    if estado.kind == "permanente":
        previo = equivalente_acoplado(estado.circuito_previo, mutuas)
        est = T.EstadoInicial("permanente", circuito_previo=previo.circuito)
    elif estado.kind == "valores":
        vals = {str(k).upper(): Fraction(v) for k, v in estado.valores.items()}
        dados = {b: vals.pop(b) for b in e0.bobinas if b in vals}
        if len(dados) != len(e0.bobinas):
            raise EntradaInvalida("estado «valores»: falta la corriente de alguna bobina "
                                  f"acoplada ({', '.join(b for b in e0.bobinas if b not in dados)})")
        vals.update(e0.corrientes_de_modo(dados))
        est = T.EstadoInicial("valores", valores=vals)
    else:
        if ref.upper() in e0.bobinas:
            raise EntradaInvalida("estado «valor» de una bobina acoplada: da «valores» "
                                  "con las corrientes de todas las acopladas")
        est = estado
    traza.anade("ASSUME", "TRANS", f"acoplos entre {', '.join(e0.bobinas)}",
                despues=f"{len(e0.modos)} modo(s), Λ y D racionales",
                motivo="L = Λ·D·Λᵀ exacta: una bobina por modo y transformadores ideales")
    if modelos:
        modelos = dict(modelos)
        def resuelve(tr, rf, es, tz):
            return T.solve_con_diodos(tr, rf, modelos, es, tz)
    else:
        resuelve = T.solve_transitorio
    r = ref.upper()
    if r not in e0.bobinas:
        return resuelve(nuevos, ref, est, traza)
    n = len(e0.bobinas)
    if len(e0.modos) != n:
        raise EntradaInvalida(
            f"{ref}: con |k| = 1 hay modos nulos y la corriente de cada bobina acoplada "
            "no es una variable de estado; pide la de un C, una L sin acoplar o un modo, "
            "o la corriente por Laplace con `corriente_acoplada` (un tramo, fuentes como "
            "escalón) o `corriente_acoplada_tramos` (varios tramos con fuentes DC), o "
            "leída del estado con `corriente_acoplada_estado` (ondas y diodos)")
    # Λ es triangular inferior unitaria: (Λᵀ)^{-1} exacta por sustitución
    k = e0.bobinas.index(r)
    lam = e0.lam
    # fila k de Λ^{-T}: x con Λ·x = e_k (x = columna k de Λ^{-1}; i_k = Σ_j x_j·m_j)
    x = [Fraction(0)] * n
    for i in range(n):
        x[i] = Fraction(int(i == k)) - sum(lam[i][j] * x[j] for j in range(i))
    # i = Λ^{-T}·m  ⇒  i_k = Σ_j (Λ^{-T})_kj·m_j = Σ_j (Λ^{-1})_jk·m_j
    coef = {e0.modos[j]: x[j] for j in range(n)}
    # (2026-11-09) cada modo deja sus pasos en la traza (antes se perdían: con
    # diodos, los cambios de estado no se veían)
    sols = {m: resuelve(nuevos, m, est, traza) for m, c in coef.items() if c != 0}
    return SolucionAcoplada(r, coef, sols)


def resolver_laplace_acoplado(circuito: Circuit, nodo: str, mutuas, condiciones=None,
                              escalon: bool = True, traza=None, numerico: bool = False):
    """L7 (2026-11-09, quinta tanda): el circuito transformado de Laplace **con
    bobinas acopladas** (antes `resolver_laplace` no tenía camino para las K).

    Las acopladas se sustituyen por el equivalente por modos (L = Λ·D·Λᵀ exacta:
    una bobina por modo y transformadores ideales, que el transformado ya
    estampa) y la red resultante va a `laplace_circuito.resolver_laplace`. Las
    condiciones iniciales de las bobinas acopladas (corriente del pin 1 al 2 en
    0⁻; las que no se dan valen 0, como en `resolver_laplace`) pasan a los modos
    por m = Λᵀ·i. Con |k| = 1 hay modos nulos: la parte de i en ese modo está en
    ker L, no lleva flujo (L·i no cambia) ni almacena energía, así que salta en 0
    sin impulso de tensión y no entra (lo dice la traza).

    Exacto si Λ y D son decimales finitos; si no, las L de modo van a 50 cifras y
    el informe lleva ``exacto = False`` y lo dice en `comprobacion`. El sello es el
    de `resolver_laplace` **sobre el equivalente** (MNA en s real del mismo
    equivalente): no es independiente del equivalente; el oráculo independiente
    está en las pruebas (mallas con M en s resueltas aparte)."""
    import dataclasses
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from academic_core.domain.circuits.circuits.pasos import Traza
    traza = Traza() if traza is None else traza
    mutuas = list(mutuas)
    eq = equivalente_acoplado(circuito, mutuas)
    if nodo in eq.internos:
        raise EntradaInvalida(f"{nodo!r} es un nodo interno del equivalente por modos")
    conds = {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}
    dadas = {b: conds.pop(b) for b in eq.bobinas if b in conds}
    choque = set(conds) & (set(eq.modos.values()) | set(eq.amperimetros.values()))
    if choque:
        raise EntradaInvalida(f"condiciones para refs internas del equivalente: {sorted(choque)}")
    conds.update({r: v for r, v in eq.corrientes_de_modo(dadas).items() if v != 0})
    nulos = len(eq.bobinas) - len(eq.modos)
    traza.anade("ASSUME", "LAPLACE", f"acoplos entre {', '.join(eq.bobinas)}",
                despues=f"{len(eq.modos)} modo(s)" + (f", {nulos} nulo(s) (|k| = 1)" if nulos else ""),
                sustitucion="m = Λᵀ·i(0⁻)" if dadas else "bobinas acopladas en reposo",
                motivo="L = Λ·D·Λᵀ exacta: una bobina por modo y transformadores ideales")
    inf = LC.resolver_laplace(eq.circuito, nodo, conds, escalon, traza, numerico)
    if not eq.exacto:
        nota = "equivalente por modos con Λ o D no decimales: L de modo a 50 cifras (no exacto)"
        inf = dataclasses.replace(inf, exacto=False,
                                  comprobacion="; ".join(x for x in (inf.comprobacion, nota) if x))
    return inf


def corriente_acoplada(circuito: Circuit, bobina: str, mutuas, condiciones=None,
                       traza=None, numerico: bool = False):
    """i(t) de una bobina acoplada por el circuito transformado (decimotercera tanda),
    **también con |k| = 1** (modos nulos), donde no es una variable de estado y el
    transitorio por tramos la rehúsa: una H de 1 Ω controlada por la bobina lleva su
    corriente a la tensión de un nodo nuevo y `resolver_laplace_acoplado` la
    resuelve (fuentes como escalón en t = 0, condiciones iniciales de las bobinas
    acopladas por m = Λᵀ·i). Devuelve el informe de Laplace: V(s) es I(s) en A.

    Con |k| = 1, i(0⁻) puede ser incompatible con la red (decimocuarta tanda): lo que
    se conserva es el flujo ψ = L·i(0⁻) = Λ·D·m; la parte de i(0⁻) en el modo nulo
    está en ker L, no lleva flujo y salta en 0 sin impulso, así que i(0⁺) sale de
    la red y de m = Λᵀ·i (contrastado a mano con flujos incompatibles)."""
    b = str(bobina).upper()
    comp = next((c for c in circuito.components if c.ref.upper() == b), None)
    if comp is None or comp.type.upper() != "L":
        raise EntradaInvalida(f"{bobina} no es una bobina del circuito")
    if not any(b in (str(m[0]).upper(), str(m[1]).upper()) for m in mutuas):
        raise EntradaInvalida(f"{bobina} no está acoplada: su corriente es una variable de "
                              "estado del transitorio")
    sonda, nudo = _con_sonda(circuito, b)
    return resolver_laplace_acoplado(sonda, nudo, mutuas, condiciones, True, traza, numerico)


def _con_sonda(circuito: Circuit, b: str) -> tuple:
    """Copia del circuito con una H de 1 Ω controlada por la corriente de `b` (pin 1
    → 2) que la lleva a la tensión de un nodo nuevo: (circuito, nodo)."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    usados = {c.ref.upper() for c in circuito.components}
    k = 9000
    while f"H{k}" in usados:
        k += 1
    nudo, j = f"i_{b}", 0
    while nudo in circuito.nets:
        j += 1
        nudo = f"i_{b}_{j}"
    sonda = Circuit(circuito.name)
    for c in circuito.components:
        sonda.add(c)
    sonda.nets.update(circuito.nets)
    sonda.add(Component(f"H{k}", "H", Quantity(Decimal(1), parse_unit("ohm")),
                        {"+": nudo, "-": "0"}, {"control_ref": b}))
    return sonda, nudo


@dataclass
class CorrienteAcopladaTramos:
    """i(t) de una bobina acoplada en varios tramos (decimoquinta tanda): un informe
    de Laplace por tramo, en el tiempo local t − t_ini; `estados` guarda las
    condiciones con las que empieza cada tramo."""

    bobina: str
    tramos: list            # [(t_ini, t_fin | None, InformeLaplace)]
    estados: list           # [dict ref -> Fraction] al empezar cada tramo
    exacto: bool
    unidad_x: str = "A"

    def informe_en(self, t) -> tuple:
        t = Fraction(t)
        for t0, t1, inf in self.tramos:
            if t >= t0 and (t1 is None or t <= t1):
                return t0, inf
        raise EntradaInvalida(f"t = {t} fuera de los tramos")

    def evalua(self, t) -> Decimal:
        """x(t); en un instante de conmutación, el valor al final del tramo que acaba
        (la corriente de una acoplada con |k| = 1 puede saltar ahí)."""
        t0, inf = self.informe_en(t)
        return inf.evalua(Fraction(t) - t0)


def corriente_acoplada_tramos(tramos: list, bobina: str, mutuas, condiciones=None,
                              traza=None, numerico: bool = False) -> CorrienteAcopladaTramos:
    """La corriente de una bobina acoplada **por tramos**, también con |k| = 1, donde
    `solve_transitorio_acoplado` la rehúsa (no es variable de estado y su `ref` solo
    admite almacenadores). Cada tramo va por el circuito transformado
    (`corriente_acoplada`, fuentes DC como escalón en su t_ini) con las condiciones
    iniciales que deja el anterior: la tensión de cada C, la corriente de cada L sin
    acoplar y la de cada acoplada, evaluadas al final del tramo (lo que se conserva
    es el flujo; la parte en el modo nulo no lleva flujo y da igual, decimocuarta
    tanda). Con un solo tramo es `corriente_acoplada`, exacta. Con más, el estado
    en cada conmutación se evalúa a 50 cifras y se pasa como racional: `exacto =
    False`. `numerico` pasa a cada resolución (raíces por Aberth, L9) cuando el
    denominador no factoriza exacto. Rehúsa ondas no DC, diodos y transistores (no
    tienen este camino; las ondas y los diodos a tramos van por
    `corriente_acoplada_estado`, decimosexta tanda)."""
    from academic_core.domain.circuits.circuits.transitorio_ondas import hay_ondas
    from academic_core.domain.circuits.circuits.pasos import Traza
    traza = Traza() if traza is None else traza
    tramos = list(tramos)
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    for i in range(1, len(tramos)):
        if tramos[i].t_ini != tramos[i - 1].t_fin:
            raise EntradaInvalida(f"hueco o solape entre tramos en t = {tramos[i].t_ini}")
    for tr in tramos[:-1]:
        if tr.t_fin is None:
            raise EntradaInvalida("solo el último tramo puede no tener final")
    if hay_ondas(tramos):
        raise EntradaInvalida("fuentes con onda no DC: este camino solo cubre fuentes DC "
                              "por tramo (escalón en cada t_ini); con ondas, "
                              "`corriente_acoplada_estado`")
    for tr in tramos:
        raros = sorted(c.ref for c in tr.circuito.components
                       if c.type.upper() in ("D", "Q", "M", "J"))
        if raros:
            raise EntradaInvalida(f"no lineales {raros}: sin camino por Laplace a tramos "
                                  "(con diodos a tramos, `corriente_acoplada_estado`)")
    b = str(bobina).upper()
    estado = {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}
    salida, estados, exacto = [], [], True
    for n, tr in enumerate(tramos):
        circ = tr.circuito
        almac = {c.ref.upper(): c for c in circ.components if c.type.upper() in ("C", "L")}
        extra = sorted(set(estado) - set(almac))
        if n == 0 and extra:
            raise EntradaInvalida(f"condiciones para refs que no son C ni L: {extra}")
        cond = {r: v for r, v in estado.items() if r in almac}
        estados.append(dict(cond))
        inf = corriente_acoplada(circ, b, mutuas, cond, traza, numerico)
        if not inf.ok:
            raise EntradaInvalida(f"tramo {n} (t = {tr.t_ini}): {inf.motivo}")
        exacto = exacto and inf.exacto
        salida.append((tr.t_ini, tr.t_fin, inf))
        if tr.t_fin is None:
            break
        dt = tr.t_fin - tr.t_ini
        nuevo = {}
        for r, c in almac.items():
            if c.type.upper() == "C":
                v = Fraction(0)
                for pin, sg in (("1", 1), ("2", -1)):
                    nodo = c.pins[pin]
                    if nodo == "0":
                        continue
                    i_n = resolver_laplace_acoplado(circ, nodo, mutuas, cond, True, traza,
                                                    numerico)
                    if not i_n.ok:
                        raise EntradaInvalida(f"tramo {n}: v({nodo}): {i_n.motivo}")
                    v += sg * Fraction(i_n.evalua(dt))
            else:
                sonda, nudo = _con_sonda(circ, r)
                i_r = resolver_laplace_acoplado(sonda, nudo, mutuas, cond, True, traza, numerico)
                if not i_r.ok:
                    raise EntradaInvalida(f"tramo {n}: i({r}): {i_r.motivo}")
                v = Fraction(i_r.evalua(dt))
            nuevo[r] = v
        estado = nuevo
        exacto = False          # el estado en la conmutación va a 50 cifras
        traza.anade("FORMULATE", "TRANS", f"conmutación en t = {tr.t_fin}",
                    despues=", ".join(f"{r} = {float(v):.6g}" for r, v in sorted(nuevo.items())),
                    motivo="estado al final del tramo (50 cifras) como condición del siguiente")
    return CorrienteAcopladaTramos(b, salida, estados, exacto)


@dataclass
class CorrienteAcopladaEstado:
    """i(t) de una bobina acoplada leída **del estado** (decimosexta tanda): en cada
    t, la red del equivalente por modos con cada C como una V y cada L (de modo o
    sin acoplar) como una I a su valor, y las fuentes al suyo, es resistiva; la
    corriente de la bobina es la del amperímetro de 0 V del equivalente."""

    bobina: str
    tramos: list            # [(t_ini, t_fin | None, EquivalenteAcoplado)]
    soluciones: dict        # ref del almacenador del equivalente -> solución x(t)
    modelos: dict = field(default_factory=dict)
    unidad_x: str = "A"
    #: nunca exacta: el estado se evalúa a 50 cifras
    exacto: bool = False

    def _tramo(self, t: Fraction) -> tuple:
        for t0, t1, eq in self.tramos:
            if t >= t0 and (t1 is None or t <= t1):
                return t0, t1, eq
        raise EntradaInvalida(f"t = {t} fuera de los tramos")

    def red_en(self, t) -> Circuit:
        """La red resistiva del instante t (para inspeccionarla o resolverla aparte)."""
        return self._red(Fraction(t))[0]

    def _red(self, t: Fraction) -> tuple:
        from academic_core.domain.circuits.circuit import Component
        from academic_core.domain.circuits.circuits.contrato import con_precision
        from academic_core.domain.circuits.circuits.transitorio_ondas import _spec
        from academic_core.domain.circuits.math.trig import make_context
        from academic_core.domain.circuits.mna.transient import _wave_value
        from academic_core.domain.circuits.units import Quantity, parse_unit
        _t0, _t1, eq = self._tramo(t)
        circ = eq.circuito
        estados = {}
        if self.modelos:
            estados = _estado_diodos(self.soluciones, self.modelos, t)
            from academic_core.domain.circuits.circuits.tramos import _equivalente
            circ, _sust = _equivalente(circ, self.modelos, estados)
        red = Circuit(f"{circ.name} [t = {t}]")
        usados = {c.ref.upper() for c in circ.components}

        def libre(letra: str) -> str:
            k = 9800
            while f"{letra}{k}" in usados:
                k += 1
            usados.add(f"{letra}{k}")
            return f"{letra}{k}"

        with con_precision():
            ctx = make_context()
            td = Decimal(t.numerator) / Decimal(t.denominator)
            for c in circ.components:
                tipo = c.type.upper()
                if tipo in ("C", "L"):
                    x = self.soluciones[c.ref.upper()].evalua(t)
                    if tipo == "C":     # v_C = V(1) − V(2)
                        red.add(Component(libre("V"), "V", Quantity(x, parse_unit("V")),
                                          {"+": c.pins["1"], "-": c.pins["2"]}))
                    else:               # i_L del pin 1 al 2 por dentro
                        red.add(Component(libre("I"), "I", Quantity(x, parse_unit("A")),
                                          {"+": c.pins["2"], "-": c.pins["1"]}))
                elif tipo in ("V", "I") and (c.parameters or {}).get("wave") is not None:
                    spec = _spec(c)
                    val = _wave_value(spec, Decimal(c.value.to_base()), td, ctx)
                    resto = {k: v for k, v in c.parameters.items() if k != "wave"}
                    red.add(Component(c.ref, c.type, Quantity(val, parse_unit(tipo == "V" and "V" or "A")),
                                      dict(c.pins), resto))
                else:
                    red.add(c)
        red.nets.update(circ.nets)
        return red, eq, estados

    def evalua(self, t, bobina: str | None = None) -> Decimal:
        """i(t) del pin 1 al 2; en un instante de conmutación, con la red del tramo
        que acaba (la corriente de una acoplada con |k| = 1 puede saltar ahí). En un
        salto de una fuente dentro de un tramo vale el convenio de la onda (`step`: a
        la derecha). `bobina`: otra de las acopladas (el mismo estado sirve para
        todas; por defecto, la pedida al resolver)."""
        from academic_core.domain.circuits.circuits.contrato import con_precision
        from academic_core.domain.circuits.circuits.dc_completo import (
            SinSolucionDC, resuelve_dc_completo,
        )
        if isinstance(t, float):
            raise EntradaInvalida(f"t llegó como float ({t!r}); el dominio calcula exacto")
        t = Fraction(t)
        b = self.bobina if bobina is None else str(bobina).upper()
        red, eq, _est = self._red(t)
        if b not in eq.amperimetros:
            raise EntradaInvalida(f"{b} no es una bobina acoplada del circuito")
        try:
            dc = resuelve_dc_completo(red)
        except SinSolucionDC as exc:
            raise EntradaInvalida(f"t = {t}: la red del instante no tiene solución "
                                  f"({exc})") from exc
        i = dc.corriente(eq.amperimetros[b])
        if i is None:
            raise EntradaInvalida(
                f"t = {t}: el estado y las fuentes no fijan la corriente de {b} "
                f"({dc.detalle}); no se da un valor")
        with con_precision():
            return Decimal(i.numerator) / Decimal(i.denominator)


def _estado_diodos(soluciones: dict, modelos: dict, t: Fraction) -> dict:
    """El estado de cada diodo en t, el que decidió el transitorio con diodos (el
    mismo en la solución de cada almacenador; si discrepan, falla cerrado). En un
    cambio de estado, el del segmento que acaba."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.transitorio import _D
    with con_precision():
        td = _D(t)
    visto = None
    for ref, sol in sorted(soluciones.items()):
        est = None
        for tr in sol.tramos:
            with con_precision():
                ini = _D(tr.t_ini)
                fin = None if tr.t_fin is None else _D(tr.t_fin)
            if td >= ini and (fin is None or td <= fin):
                est = {str(k).upper(): v for k, v in tr.estados.items()}
                break
        if est is None:
            raise EntradaInvalida(f"t = {t} fuera de los tramos")
        if set(est) != {str(k).upper() for k in modelos}:
            raise InvarianteRota(f"{ref}: el transitorio no deja el estado de cada diodo en t = {t}")
        if visto is not None and est != visto:
            raise InvarianteRota(
                f"t = {t}: las soluciones de los almacenadores no coinciden en el estado "
                f"de los diodos ({visto} frente a {est})")
        visto = est
    if visto is None:
        raise InvarianteRota("sin almacenadores no hay estado de los diodos")  # pragma: no cover
    return visto


def corriente_acoplada_estado(tramos: list, bobina: str, mutuas, estado, traza=None,
                              modelos: dict | None = None) -> CorrienteAcopladaEstado:
    """La corriente de una bobina acoplada **con ondas no DC y con diodos**, también
    con |k| = 1 (decimosexta tanda), que `corriente_acoplada_tramos` rehúsa (solo
    cubre fuentes DC y redes lineales).

    Camino: el transitorio por tramos (`solve_transitorio_acoplado`, con sus ondas
    `sine`, `sffm`, `am`, `step`, `pulse`, `pwl` y `exp`, y con `modelos=` los
    diodos a tramos) da x(t) de **cada** almacenador del equivalente por modos (C,
    L sin acoplar y bobinas de modo). En cada t, con cada C como una fuente de
    tensión y cada L como una de corriente a su valor, las fuentes a su valor en t
    y cada diodo en el estado que decidió el transitorio, la red es resistiva y su
    DC exacto (`dc_completo`) da la corriente de la bobina (el amperímetro de 0 V
    del equivalente). Con |k| = 1 esa corriente no es una variable de estado: es
    una salida algebraica del estado **y de las fuentes**, y salta donde saltan las
    fuentes o cambia el circuito.

    `estado` es el `EstadoInicial` de `solve_transitorio_acoplado` («valores» con
    las corrientes de todas las acopladas, o «permanente»). Nunca es exacta (el
    estado se evalúa a 50 cifras). Falla cerrado si el estado y las fuentes no
    fijan la corriente (red del instante singular) o si no tiene solución.

    Límites: los de `solve_transitorio_acoplado` (lo que rehúsa el transitorio se
    rehúsa aquí, y su coste se paga una vez por almacenador); sin transistores; el
    conjunto de almacenadores no cambia entre tramos."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    traza = Traza() if traza is None else traza
    tramos = list(tramos)
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    mutuas = list(mutuas)
    b = str(bobina).upper()
    modelos = {str(k).upper(): v for k, v in (modelos or {}).items()}
    eqs = [equivalente_acoplado(tr.circuito, mutuas) for tr in tramos]
    if b not in eqs[0].bobinas:
        raise EntradaInvalida(f"{bobina} no es una bobina acoplada del circuito: su "
                              "corriente es una variable de estado del transitorio")
    for n, (tr, eq) in enumerate(zip(tramos, eqs)):
        raros = sorted(c.ref for c in tr.circuito.components
                       if c.type.upper() in ("Q", "M", "J"))
        if raros:
            raise EntradaInvalida(f"transistores {raros}: sin camino por el estado")
        sin = sorted(c.ref for c in tr.circuito.components
                     if c.type.upper() == "D" and c.ref.upper() not in modelos)
        if sin:
            raise EntradaInvalida(f"diodos sin modelo a tramos: {sin} (da `modelos`)")
    almac = [sorted(c.ref.upper() for c in eq.circuito.components
                    if c.type.upper() in ("C", "L")) for eq in eqs]
    if any(a != almac[0] for a in almac[1:]):
        raise EntradaInvalida("los almacenadores cambian entre tramos: sin camino por el estado")
    if not almac[0]:
        raise EntradaInvalida("sin almacenadores (todas las acopladas en modos nulos y nada "
                              "más): no hay transitorio; es un DC por instante")
    sols = {}
    for r in almac[0]:
        sols[r] = solve_transitorio_acoplado(tramos, r, mutuas, estado, traza,
                                             modelos or None)
    traza.anade("FORMULATE", "TRANS", f"corriente de {b} leída del estado",
                despues=f"{len(almac[0])} variable(s) de estado: {', '.join(almac[0])}",
                motivo="con |k| = 1 no es variable de estado: sale del DC de la red "
                       "del instante (C como V, L como I, fuentes a su valor en t)")
    return CorrienteAcopladaEstado(
        b, [(tr.t_ini, tr.t_fin, eq) for tr, eq in zip(tramos, eqs)], sols, modelos)

