# SPDX-License-Identifier: MIT
"""CI-2 (§4.7): un tramo lineal con N almacenadores y fuentes DC y senoidales.

Es la pieza común del transitorio senoidal de orden N y del transitorio con
diodos de orden N. Por **superposición** (red lineal):

    x(t) = x_p(t) + x_L(t − t₀),        t ≥ t₀

* `x_p` es el **régimen senoidal** de las fuentes `wave = sine`: una resolución
  fasorial (`solve_ac`, 50 cifras) por fuente, con las demás a cero; cada
  `va·sin(ω(t − td))` es `Re[A·(−j)·e^{−jω·td}·e^{jωt}]`. Las frecuencias pueden
  ser distintas (cada una en su resolución).
* `x_L` es el circuito con cada senoide cambiada por su offset `vo` y las DC,
  **resuelto por Laplace** desde `t₀` (escalón en `t₀`) con el estado
  `x(t₀) − x_p(t₀)` de **todos** los C y L como condición inicial.

Una magnitud es el estado de un almacenador (`("estado", ref)`), una diferencia
de tensiones (`("v", a, b)`) o la corriente de una rama con incógnita propia
(`("i", ref)`, de + a − por dentro, como el motor de DC).

**Segundos caminos.** La parte de Laplace, contra el MNA exacto en `s` real
(tensiones y corrientes de rama) y la recombinación exacta; el tramo entero, si
se pide, contra `solve_transient` (TR) con las mismas fuentes, el `td` corrido a
`t₀` y todas las `ic`.

Las fuentes en rampa (`V₀ + k·(t − t₀)`, parámetro ``rampa``) son los trozos
de una onda `step`/`pulse` que parte antes `transitorio_ondas`; Laplace las
toma como `V₀/s + k/s²`. Con diodos, el Zener añade el estado de ruptura
(BRK): OFF tiene dos holguras (Vγ − v_AK ≥ 0 hacia ON, v_AK + Vz ≥ 0 hacia
BRK) y BRK una (i(K→A) ≥ 0 hacia OFF).

El SFFM entra como la suma de sus componentes de Bessel (`componentes_sffm`), cada
una una senoide más.

**Fuera.** Ondas sin trocear que no sean `dc`, `sine`, `sffm` o `am`; elementos no lineales
(los diodos llegan ya sustituidos por su estado); resonancia (`jω` es un polo de la red: el
régimen senoidal no existe y la respuesta crece como `t·sin`); los topes de L7.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio_orden_n import (
    _antitransforma, almacenadores,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity, parse_unit

_CERO = Fraction(0)


def _D(x) -> Decimal:
    with con_precision():
        if isinstance(x, Decimal):
            return +x
        if isinstance(x, int):
            return Decimal(x)
        x = Fraction(x)
        return Decimal(x.numerator) / Decimal(x.denominator)


def _wave(c):
    return (c.parameters or {}).get("wave")


@dataclass(frozen=True)
class Seno:
    ref: str
    va: Decimal
    freq: Decimal
    td: Decimal

    @property
    def omega(self) -> Decimal:
        from academic_core.domain.circuits.math.trig import decimal_pi, make_context
        with con_precision():
            return 2 * decimal_pi(make_context()) * self.freq


#: cota de la cola de la serie de Bessel del SFFM, relativa a `va`. (2026-11-11,
#: vigesimosexta tanda) de 10⁻³⁰ a 10⁻⁵⁵, por debajo de las 50 cifras de trabajo:
#: la cola dejaba V(s) y v(t) del SFFM en ~10⁻²⁸ (más términos: con m = 1, N pasa
#: de 25 a 39)
COLA_SFFM = Decimal("1e-55")


def _spec_de(c) -> dict:
    """La onda normalizada a unidades base, con la validación de `solve_transient`."""
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.transient import _validate_wave
    try:
        return _validate_wave(c)
    except InvalidCircuitError as exc:
        raise EntradaInvalida(str(exc)) from exc


def bessel_j(n: int, m: Decimal) -> Decimal:
    """`J_n(m)` por su serie de potencias, con cifras de guarda por la cancelación.

    `Σ_k (−1)^k (m/2)^{2k+n} / (k!·(k+n)!)`; los términos crecen hasta ~e^{m/2}
    antes de decaer, así que se trabaja con `50 + m` cifras.
    """
    from decimal import localcontext
    signo = 1
    if n < 0:   # J_{−n} = (−1)^n·J_n
        n = -n
        signo = -1 if n % 2 else 1
    with localcontext() as ctx:
        ctx.prec = 60 + int(abs(m)) + n // 4
        x = Decimal(m) / 2
        term = Decimal(1)
        for k in range(1, n + 1):
            term = term * x / k
        total, k = term, 0
        x2 = x * x
        limite = Decimal(10) ** (-(ctx.prec - 5))
        while True:
            k += 1
            term = -term * x2 / (k * (k + n))
            total += term
            if abs(term) <= limite * max(Decimal(1), abs(total)) and k > x:
                break
    with con_precision():
        return +(signo * total)


def componentes_sffm(spec: dict) -> tuple:
    """`va·sin(ωc·t + φc + m·sin(ωs·t + φs)) = va·Σ J_n(m)·sin((ωc + nωs)t + φc + nφs)`.

    Devuelve `(dc, [(A, f, φ)], N, cota)`: el término de frecuencia 0 (si
    `fc/fs` es entero), los demás con `f > 0`, el orden de truncado `N`
    (`|n| ≤ N`) y la cota de la cola, `2·(m/2)^{N+1}/(N+1)!/(1 − (m/2)/(N+2))`,
    relativa a `va`, que es `≤ COLA_SFFM`.
    """
    from academic_core.domain.circuits.math.trig import decimal_sin, make_context
    m, fc, fs = spec["mdi"], spec["fc"], spec["fs"]
    with con_precision():
        x = m / 2
        n, potencia = 0, Decimal(1)   # (m/2)^{n+1}/(n+1)! con n = N
        while True:
            potencia = potencia * x / (n + 1)
            if n + 2 > x:
                cota = 2 * potencia / (1 - x / (n + 2))
                if cota <= COLA_SFFM:
                    break
            n += 1
        dc = Decimal(0)
        comps = []
        for k in range(-n, n + 1):
            j = bessel_j(k, m)
            if j == 0:
                continue
            f = fc + k * fs
            fase = spec["phc"] + k * spec["phs"]
            amp = spec["va"] * j
            if f == 0:
                dc += amp * decimal_sin(fase, make_context())
            elif f < 0:        # sin(−|ω|t + φ) = −sin(|ω|t − φ)
                comps.append((-amp, -f, -fase))
            else:
                comps.append((amp, f, fase))
    return dc, comps, n, cota


def componentes_am(spec: dict) -> tuple:
    """`va·(oc + sin ωm·τ)·sin ωc·τ` (τ = t − td) como `(dc, [(A, f, φ)])`, exacto:

    `va·oc·sin ωc·τ + (va/2)·cos((ωc − ωm)·τ) − (va/2)·cos((ωc + ωm)·τ)`, con
    `cos x = sin(x + π/2)`; la banda inferior con `fc < fm` se pliega
    (`cos` es par) y con `fc = fm` es la continua `va/2`.
    """
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    va, oc, fm, fc, td = spec["va"], spec["oc"], spec["fm"], spec["fc"], spec["td"]
    with con_precision():
        ctx = make_context()
        pi = decimal_pi(ctx)
        comps = []
        if oc:
            comps.append((va * oc, fc, -2 * pi * fc * td))
        dc = Decimal(0)
        inf = abs(fc - fm)
        if inf == 0:
            dc = va / 2
        else:
            comps.append((va / 2, inf, pi / 2 - 2 * pi * inf * td))
        comps.append((-va / 2, fc + fm, pi / 2 - 2 * pi * (fc + fm) * td))
    return dc, comps


def senos_de(circuito: Circuit) -> list:
    """Las fuentes senoidales (y las componentes de cada SFFM); rehúsa el resto."""
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    out = []
    for c in circuito.components:
        t = c.type.upper()
        if t in ("D", "Q", "M", "J"):
            raise UnsupportedElementError(
                f"{c.ref} no lineal: el tramo lineal llega con los diodos sustituidos")
        w = _wave(c)
        if w is None:
            continue
        if t not in ("V", "I"):
            raise EntradaInvalida(f"{c.ref}: 'wave' solo en fuentes V/I")
        tipo = str(w.get("type", "")).lower()
        if tipo == "dc":
            continue
        if tipo in ("sffm", "am"):
            if tipo == "sffm":
                _dc, comps, _n, _cota = componentes_sffm(_spec_de(c))
            else:
                _dc, comps = componentes_am(_spec_de(c))
            with con_precision():
                dos_pi = 2 * decimal_pi(make_context())
                for amp, f, fase in comps:
                    # va·sin(ωt + φ) = va·sin(ω(t − td)) con td = −φ/ω
                    out.append(Seno(c.ref.upper(), amp, f, -fase / (dos_pi * f)))
            continue
        if tipo != "sine":
            raise UnsupportedElementError(
                f"{c.ref}: onda {tipo!r} sin trocear: el tramo lineal admite dc, sine, "
                f"sffm, am, rampas y exponenciales (step/pulse/pwl/exp los parte antes "
                f"transitorio_ondas)")
        if Decimal(w["freq"]) <= 0:
            raise EntradaInvalida(f"{c.ref}: frecuencia no positiva")
        out.append(Seno(c.ref.upper(), Decimal(w["va"].to_base()), Decimal(w["freq"]),
                        Decimal(w.get("td", 0) or 0)))
    return out


def _extra_instante(params: dict, t: Decimal) -> Decimal:
    """Rampa y exponenciales de un trozo en `t`: `k·(t − t₀) + Σ A·e^{−a(t − t₀)}`."""
    with con_precision():
        v = Decimal(0)
        rampa = params.get("rampa")
        if rampa is not None:
            v += _D(rampa[0]) * (t - _D(rampa[1]))
        exps = params.get("exps")
        if exps is not None:
            t_ref = _D(exps[1])
            for A, a in exps[0]:
                v += _D(A) * (-_D(a) * (t - t_ref)).exp()
        return v


def copia_fuentes(circuito: Circuit, modo: str, activa: str | None = None,
                  t: Decimal | None = None) -> Circuit:
    """Copia con las fuentes V/I cambiadas.

    `modo`: ``"dc"`` (senoide → offset `vo`; SFFM → `vo` más su componente de
    frecuencia 0), ``"ac"`` (todo a 0 salvo la fuente `activa`, que vale **1**:
    `_fasores` escala por la amplitud de cada componente) o ``"instante"`` (cada
    fuente a su valor en `t`).
    """
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.transient import _wave_value
    out = Circuit(f"{circuito.name}-{modo}")
    for c in circuito.components:
        w = _wave(c)
        tipo = str(w.get("type", "")).lower() if w is not None else None
        oscila = tipo in ("sine", "sffm", "am")
        if c.type.upper() not in ("V", "I"):
            out.add(c)
            continue
        params = {k: v for k, v in (c.parameters or {}).items() if k != "wave"}
        unidad = parse_unit("V" if c.type.upper() == "V" else "A")
        if modo == "dc":
            if tipo == "sine":
                valor = w["vo"]
            elif tipo == "sffm":
                dc, _c, _n, _k = componentes_sffm(_spec_de(c))
                with con_precision():
                    valor = Quantity(Decimal(w["vo"].to_base()) + dc, unidad)
            elif tipo == "am":
                valor = Quantity(componentes_am(_spec_de(c))[0], unidad)
            else:
                valor = c.value
        elif modo == "ac":
            valor = Quantity(Decimal(1) if oscila and c.ref.upper() == activa else Decimal(0),
                             unidad)
            params.pop("rampa", None)
            params.pop("exps", None)
        else:
            extra = _extra_instante(params, t)
            params.pop("rampa", None)
            params.pop("exps", None)
            with con_precision():
                if oscila:
                    v = _wave_value(_spec_de(c), Decimal(c.value.to_base()), t,
                                    make_context())
                else:
                    v = Decimal(c.value.to_base()) + extra
            valor = Quantity(v, unidad)
        out.add(Component(c.ref, c.type, valor, dict(c.pins), params,
                          dict(c.metadata or {})))
    out.nets.update(circuito.nets)
    return out


@dataclass
class Respuesta:
    """Una magnitud en el tramo: Laplace desde `t0` más el régimen senoidal."""

    t0: Decimal
    terminos: tuple                 # sumandos de x_L(t − t0)
    senos: tuple = ()               # (ω, P_re, P_im): Re[P·e^{jωt}], t absoluto
    exacto: bool = True
    formula: str = ""
    polos: tuple = ()               # |p| de la parte de Laplace (escalas de tiempo)
    decaen: bool = True             # todos los polos con Re < 0 (salvo el escalón)
    sigma: float | None = None      # el decaimiento más lento (menor |Re p|)
    ritmos: tuple = ()              # (|p|, −Re p) de cada polo: muestreo adaptativo

    def evalua(self, t) -> Decimal:
        td = _D(t)
        with con_precision():
            x = sum((term.evalua(td - self.t0) for term in self.terminos), Decimal(0))
            if self.senos:
                x += suma_senos(self.senos, td)
            return x


#: (2026-11-11, vigesimoséptima) por encima de este número de senoides con
#: frecuencias en progresión, `suma_senos` usa la recurrencia
_SENOS_RECURRENCIA = 4
#: la recurrencia rehúsa (va seno a seno) si el desvío de una frecuencia respecto
#: de la progresión, por t, pasa de esto, o si el índice pasa de `_K_MAX`
_DESVIO_MAX = Decimal("1e-30")
_K_MAX = 4096


def suma_senos(senos, td: Decimal) -> Decimal:
    """Σ P_re·cos(ω·t) − P_im·sin(ω·t) de los `(ω, P_re, P_im)`, a 50 cifras.

    (2026-11-11, vigesimoséptima tanda) Con muchas senoides en progresión (el SFFM:
    ω_c + k·ω_s, 2N + 1 de ellas) el coste era un seno y un coseno a 50 cifras por
    senoide y por instante (el 60 % del SFFM lento). Ahora, con ω₀ la menor y Δ la
    menor diferencia entre frecuencias distintas: ω = ω₀ + k·Δ + d, y
    e^{jωt} = e^{jω₀t}·(e^{jΔt})^k·(1 + j·d·t), exacto salvo O((d·t)²) ≤ 10⁻⁶⁰ con
    |d·t| ≤ `_DESVIO_MAX`; las potencias, por productos con 15 cifras de guarda. Lo
    que no cumple (k > `_K_MAX` o d·t grande) va seno a seno, como antes."""
    from academic_core.domain.circuits.math.trig import (
        _GUARD_DIGITS, decimal_cos, decimal_sin, make_context,
    )
    g = make_context(_GUARD_DIGITS)
    td = g.plus(td)
    directos, plan = list(senos), []
    if len(senos) >= _SENOS_RECURRENCIA:
        ws = sorted({w for w, _a, _b in senos})
        if len(ws) >= 2:
            w0 = ws[0]
            delta = min(g.subtract(b, a) for a, b in zip(ws, ws[1:]))
            directos = []
            for w, pr, pi in senos:
                k = int(g.to_integral_value(g.divide(g.subtract(w, w0), delta)))
                d = g.subtract(g.subtract(w, w0), g.multiply(k, delta))
                dt = g.multiply(d, td)
                if 0 <= k <= _K_MAX and dt.copy_abs() <= _DESVIO_MAX:
                    plan.append((k, dt, pr, pi))
                else:
                    directos.append((w, pr, pi))
    total = g.plus(Decimal(0))
    if plan:
        e0 = (decimal_cos(g.multiply(w0, td), g), decimal_sin(g.multiply(w0, td), g))
        dd = (decimal_cos(g.multiply(delta, td), g), decimal_sin(g.multiply(delta, td), g))
        kmax = max(k for k, _dt, _pr, _pi in plan)
        pot = [e0]
        for _ in range(kmax):
            a, b = pot[-1]
            pot.append((g.subtract(g.multiply(a, dd[0]), g.multiply(b, dd[1])),
                        g.add(g.multiply(a, dd[1]), g.multiply(b, dd[0]))))
        for k, dt, pr, pi in plan:
            c, s = pot[k]
            # (c + j·s)·(1 + j·dt): coseno c − s·dt, seno s + c·dt
            cos_ = g.subtract(c, g.multiply(s, dt))
            sin_ = g.add(s, g.multiply(c, dt))
            total = g.add(total, g.subtract(g.multiply(pr, cos_), g.multiply(pi, sin_)))
    for w, pr, pi in directos:
        wt = g.multiply(w, td)
        total = g.add(total, g.subtract(g.multiply(pr, decimal_cos(wt, g)),
                                        g.multiply(pi, decimal_sin(wt, g))))
    return make_context().plus(total)


def _escalas(terminos) -> tuple:
    """(|p| de cada polo, todos decaen, menor |Re p| > 0, [(|p|, −Re p)]) de los sumandos.

    El último, para el muestreo adaptativo de `_segmento`: un polo con
    decaimiento `d > 0` deja de marcar el paso tras `DECAIDO/d` (2026-11-08).
    """
    import math
    rapidos, decaen, lentos, ritmos = [], True, [], []
    for term in terminos:
        resp = getattr(term, "resp", None)
        if resp is not None:   # numérico: polos de Aberth
            for p in resp.polos:
                re, im = float(p.re), float(p.im)
                m = math.hypot(re, im)
                if m:
                    rapidos.append(m)
                    ritmos.append((m, max(-re, 0.0)))
                if re >= 0 and m:
                    decaen = False
                if re < 0:
                    lentos.append(-re)
            continue
        k = term.kind
        if k in ("delta", "delta_n"):
            continue
        if k in ("exp", "t_exp"):
            a = float(term.params[1])
            if a:
                rapidos.append(abs(a))
                ritmos.append((abs(a), max(a, 0.0)))
            if a > 0:
                lentos.append(a)
            if a < 0 or (a == 0 and k == "t_exp"):
                decaen = False
        else:  # sen_cos / modo: polos σ ± j√w2 (o σ ± √|w2| reales)
            for _c, (re, im), m in term.modos_complejos():
                re, im = float(re), float(im)
                mag = math.hypot(re, im)
                rapidos.append(mag)
                ritmos.append((mag, max(-re, 0.0)))
                if re > 0 or (re == 0 and (im != 0 or m > 0)):
                    decaen = False
                elif re < 0:
                    lentos.append(-re)
    return tuple(rapidos), decaen, (min(lentos) if lentos else None), tuple(ritmos)


def _fasores(circuito: Circuit, seno: Seno, cantidades: list) -> list:
    """`[(P_re, P_im)]` de cada magnitud con solo `seno` activa (convención e^{jωt})."""
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.math.linsolve.problem import NumericMode
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, make_context
    sol = solve_ac(copia_fuentes(circuito, "ac", seno.ref), f"{seno.freq} Hz",
                   NumericMode.HIGH_PRECISION)
    if sol.status != ACStatus.SOLVED:
        raise UnsupportedElementError(
            f"sin régimen senoidal a {seno.freq} Hz ({sol.status.value}: "
            f"{'; '.join(sol.diagnostics)}): resonancia (jω es un polo de la red) "
            f"o red sin solución en alterna")
    alm = almacenadores(circuito)

    def v(n):
        p = sol.voltage_of(n)
        return (Decimal(0), Decimal(0)) if p is None else (Decimal(p.re), Decimal(p.im))

    with con_precision():
        g = seno.omega * seno.td
        cg, sg = decimal_cos(g, make_context()), decimal_sin(g, make_context())
        out = []
        for q in cantidades:
            if q[0] == "estado" and alm[q[1]][0] == "C":
                a, b = alm[q[1]][2]
                (ar, ai), (br, bi) = v(a), v(b)
                re, im = ar - br, ai - bi
            elif q[0] == "v":
                (ar, ai), (br, bi) = v(q[1]), v(q[2])
                re, im = ar - br, ai - bi
            else:
                i = sol.current_of(q[1])
                if i is None:
                    raise InvarianteRota(f"el AC no da la corriente de {q[1]}")
                re, im = Decimal(i.re), Decimal(i.im)
            # va·sin(ω(t − td)) = Re[va·(−j)·e^{−jω·td}·e^{jωt}]; la fuente se
            # resolvió con amplitud 1 (lineal): ×va
            re, im = re * seno.va, im * seno.va
            r1, i1 = im, -re                 # ×(−j)
            out.append((r1 * cg + i1 * sg, i1 * cg - r1 * sg))   # ×e^{−jω·td}
        return out


def _en_s(circuito: Circuit, iniciales: dict, cantidades: list) -> tuple:
    """`X(s)` de cada magnitud y lo que se contrasta en `s` real."""
    _n, _f, matriz, rhs, indice, ref = LC._mna_en_s(circuito, iniciales, True)
    alm = almacenadores(circuito)
    cache: dict = {}

    def x_de(k):
        if k == ref:
            return LC.Racional.const(0)
        if k not in cache:
            cache[k] = LC._resuelve_nudo(matriz, rhs, indice[k])
        return cache[k]

    out = []
    for q in cantidades:
        if q[0] == "estado":
            t, valor, (a, b) = alm[q[1]]
            dv = x_de(a) - x_de(b)
            if t == "C":
                out.append(dv)
            else:
                y = LC.Racional(*LC._normaliza((Fraction(1),), (valor, _CERO)))
                out.append(dv * y + LC.Racional.en_s(iniciales.get(q[1], _CERO)))
        elif q[0] == "v":
            out.append(x_de(q[1]) - x_de(q[2]))
        else:
            out.append(x_de(q[1]))
    return out, cache


def _contrasta(circuito: Circuit, cache: dict, iniciales: dict) -> str:
    """Las incógnitas usadas (tensiones y corrientes) contra el MNA exacto en `s` real."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    vistos = 0
    for s in LC.PUNTOS_S:
        try:
            objetivo = {k: v.evalua(s) for k, v in cache.items()}
        except ZeroDivisionError:
            continue
        sol = resolver_dc(LC.circuito_en_s(circuito, s, iniciales, True), metodo="MNA").solucion
        for k, x in objetivo.items():
            dado = sol.tensiones.get(k)
            if dado is None:
                dado = sol.corrientes.get(k.upper(), _CERO)
            if not LC._coincide(x, Fraction(dado)):
                raise InvarianteRota(
                    f"{k}(s={s}) = {float(x):g} no coincide con el MNA exacto en s "
                    f"real ({float(dado):g}): el tramo no se muestra")
        vistos += 1
    if vistos == 0:
        raise InvarianteRota("ningún punto de s real comparable: sin segundo camino")
    return f"{len(cache)} incógnita(s) = MNA exacto en {vistos} punto(s) reales de s"


def rebasa_fuentes(circuito: Circuit, t0) -> Circuit:
    """Rampas y exponenciales de los trozos con origen en `t0`.

    `laplace_circuito` estampa `V₀/s + k/s² + Σ A/(s + a)` desde el inicio del
    segmento; si un segmento empieza a mitad de un trozo (un diodo que cambia de
    estado en la subida de un pulso), `V₀` pasa a `V₀ + k·(t0 − t_r)` y cada `A` a `A·e^{−a(t0 − t_r)}`
    (la fuente en `t0` es su suma).
    Sin esto el segmento arrancaba la rampa de cero (defecto del 2026-11-08,
    que el contraste numérico rechazaba).
    """
    t0 = _D(t0)
    cambia = False
    for c in circuito.components:
        p = c.parameters or {}
        r, e = p.get("rampa"), p.get("exps")
        if (r is not None and _D(r[1]) != t0) or (e is not None and _D(e[1]) != t0):
            cambia = True
            break
    if not cambia:
        return circuito
    out = Circuit(circuito.name)
    for c in circuito.components:
        p = dict(c.parameters or {})
        r, e = p.get("rampa"), p.get("exps")
        if r is None and e is None:
            out.add(c)
            continue
        with con_precision():
            # V₀ lleva solo la rampa: la exponencial la sigue llevando A′
            v = Decimal(c.value.to_base())
            if r is not None:
                v += _D(r[0]) * (t0 - _D(r[1]))
            if e is not None:
                dt = t0 - _D(e[1])
                p["exps"] = (tuple((Fraction(_D(A) * (-_D(a) * dt).exp()), Fraction(a))
                                   for A, a in e[0]), Fraction(t0))
        if r is not None:
            p["rampa"] = (Fraction(r[0]), Fraction(t0))
        unidad = parse_unit("V" if c.type.upper() == "V" else "A")
        out.add(Component(c.ref, c.type, Quantity(v, unidad), dict(c.pins), p))
    out.nets.update(circuito.nets)
    return out


def resuelve_tramo(circuito: Circuit, t0, estado: dict, cantidades: list,
                   traza: Traza, etiqueta: str) -> list:
    """`[Respuesta]` de cada magnitud en el tramo lineal que empieza en `t0`."""
    t0 = _D(t0)
    circuito = rebasa_fuentes(circuito, t0)
    alm = almacenadores(circuito)
    faltan = sorted(set(alm) - set(estado))
    if faltan:
        raise EntradaInvalida(f"{etiqueta}: sin estado de {', '.join(faltan)}")
    senos = senos_de(circuito)
    estados_q = [("estado", r) for r in sorted(alm)]
    todas = estados_q + list(cantidades)
    # régimen senoidal de cada fuente
    p_por = [[] for _ in todas]
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, make_context
    for seno in senos:
        fas = _fasores(circuito, seno, todas)
        w = seno.omega
        for j, (pr, pi) in enumerate(fas):
            p_por[j].append((w, pr, pi))
    # agrupa por ω (suma de fasores de la misma frecuencia)
    agrupados = []
    for lista in p_por:
        d: dict = {}
        for w, pr, pi in lista:
            a = d.get(w, (Decimal(0), Decimal(0)))
            # a 50 cifras (2026-11-10): con el contexto ambiente (28) la suma
            # redondeaba cada fasor y el régimen senoidal quedaba en ~10⁻²⁹
            with con_precision():
                d[w] = (a[0] + pr, a[1] + pi)
        agrupados.append(tuple((w, pr, pi) for w, (pr, pi) in sorted(d.items())))

    def xp(j, t):
        with con_precision():
            ctx = make_context()
            return sum((pr * decimal_cos(w * t, ctx) - pi * decimal_sin(w * t, ctx)
                        for w, pr, pi in agrupados[j]), Decimal(0))

    iniciales = {}
    for j, q in enumerate(estados_q):
        iniciales[q[1]] = Fraction(estado[q[1]]) - Fraction(xp(j, t0))
    if senos:
        traza.anade("SOLVE", "TRANSITORIO", f"{etiqueta}: régimen senoidal",
                    antes=", ".join(f"{s.ref} a {s.freq} Hz" for s in senos),
                    despues="; ".join(f"{q[1]}_p({t0}) = {xp(j, t0)}"
                                      for j, q in enumerate(estados_q)),
                    motivo="un fasor por fuente (las demás a cero), a 50 cifras")
    circ_dc = copia_fuentes(circuito, "dc")
    try:
        xs, cache = _en_s(circ_dc, iniciales, todas)
    except UnsupportedElementError as exc:
        raise UnsupportedElementError(f"{etiqueta}, Laplace: {exc}") from exc
    traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: segundo camino en s",
                despues=_contrasta(circ_dc, cache, iniciales),
                motivo="en s real el transformado es resistivo y lo resuelve el DC "
                       "exacto, sin fracciones parciales")
    out = []
    for j, (q, x) in enumerate(zip(todas, xs)):
        terminos, exacto, formula, _p = _antitransforma(x, traza, f"{etiqueta}, {q}")
        rapidos, decaen, sigma, ritmos = _escalas(terminos)
        if agrupados[j]:
            formula = (f"{formula} + " + " + ".join(
                f"Re[({pr:.6g} + j{pi:.6g})·e^(j·{w:.6g}·t)]" for w, pr, pi in agrupados[j]))
        out.append(Respuesta(t0, terminos, agrupados[j], exacto and not agrupados[j],
                             formula, rapidos, decaen, sigma, ritmos))
    return out[:len(estados_q)], out[len(estados_q):]


#: presupuesto de pasos de TR por contraste (2026-11-08, sexta ronda)
_PASOS_CONTRASTE = 20000

#: pasos de TR por periodo de la senoide más rápida en el contraste (2026-11-10): el
#: error de TR en el régimen forzado es ≈ (ωh)²/12 de la respuesta por unidad de
#: sensibilidad d ln H/d ln ω; con 150 pasos, 1,5·10⁻⁴ (el umbral es 10⁻³)
PASOS_POR_PERIODO = 150
#: tope de pasos por senoides: por encima se contrasta solo el principio
PASOS_SENOS = 1500


def ventana_senoidal(senos, dur) -> tuple:
    """(duración que se contrasta, pasos mínimos, ¿recortada?) para un tramo con senoides.

    Antes (defecto hallado el 2026-11-10) el contraste iba siempre con 600 pasos:
    un tramo sin final con un polo lento se contrastaba en 40 periodos (15 pasos
    por periodo) y uno con final, en lo que durase; el TR se apartaba más de 10⁻³
    y un RC de 1 kΩ y 1 mF con 50 Hz **se rehusaba en falso**. Ahora se piden
    `PASOS_POR_PERIODO` por periodo de la senoide más rápida que pesa (amplitud ≥
    10⁻⁴ de la mayor) y, si eso pasa de `PASOS_SENOS`, se contrasta solo el
    principio (lo dice la traza). Sin senoides no cambia nada: (dur, 0, False).
    """
    import math
    dur = _D(dur)
    pesos = [(float(w), math.hypot(float(a), float(b))) for w, a, b in senos]
    mayor = max((m for _w, m in pesos), default=0.0)
    w = max((w for w, m in pesos if w > 0 and m >= 1e-4 * mayor and m > 0), default=0.0)
    if w <= 0 or dur <= 0:
        return dur, 0, False
    periodo = 2 * math.pi / w
    pasos = math.ceil(PASOS_POR_PERIODO * float(dur) / periodo)
    if pasos <= PASOS_SENOS:
        return dur, pasos, False
    corta = Decimal(repr(PASOS_SENOS / PASOS_POR_PERIODO * periodo))
    return corta, PASOS_SENOS, True


def contrasta_numerico(circuito: Circuit, t0, t1, estado: dict, ref: str,
                       evalua, traza: Traza, etiqueta: str, ritmo: float = 0.0,
                       pasos_min: int = 0) -> bool:
    """El tramo contra `solve_transient` (TR): mismas fuentes (td corrido a t0), ic.

    Devuelve False si el numérico no arranca (lazos de C o cortes de L con `ic`);
    si arranca y se aparta más de 10⁻³ del pico, rompe.

    `ritmo` (el mayor |p| o ω del tramo) fija el paso (2026-11-08): el error de
    fase de TR acumulado en `dur` es ≈ ritmo³·h²·dur/12; se pide ≤ 10⁻⁴, con 600
    pasos como mínimo. Con 600 fijos, una oscilación que crece (resistencia
    negativa) se apartaba 1,3·10⁻³ del numérico y se rechazaba sin estar mal.

    `pasos_min` (2026-11-10): suelo de pasos que pone quien llama (`ventana_senoidal`:
    pasos por periodo de la senoide más rápida).
    """
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    t0, t1 = _D(t0), _D(t1)
    dur = t1 - t0
    if dur <= 0:
        return True
    alm = almacenadores(circuito)
    gemelo = Circuit(f"{circuito.name}-num")
    usados = {c.ref.upper() for c in circuito.components} | set(circuito.nets)
    for c in circuito.components:
        r = c.ref.upper()
        params = dict(c.parameters or {})
        if r in alm:
            unidad = parse_unit("V" if alm[r][0] == "C" else "A")
            params["ic"] = Quantity(_D(estado[r]), unidad)
        w = params.get("wave")
        tipo_w = str(w.get("type", "")).lower() if w is not None else None
        if tipo_w in ("sine", "am"):
            # td − t0 reducido a [0, P) con P el periodo (exacto en Fraction):
            # `solve_transient` no admite td < 0 y la onda es periódica
            if tipo_w == "sine":
                per = 1 / Fraction(Decimal(w["freq"]))
            else:
                a_, b_ = Fraction(Decimal(w["fc"])), Fraction(Decimal(w["fm"]))
                per = Fraction(math.lcm(a_.denominator, b_.denominator),
                               math.gcd(a_.numerator, b_.numerator))
            corr = (Fraction(Decimal(w.get("td", 0) or 0)) - Fraction(t0)) % per
            if corr > 10 ** 6 * dur:
                traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: sin contraste numérico",
                            motivo=f"{c.ref}: el periodo común ({float(per):.3g} s) es "
                                   f"demasiado largo para correr td en el numérico")
                return False
            with con_precision():
                params["wave"] = {**w, "td": Decimal(corr.numerator) / Decimal(corr.denominator)}
        if w is not None and str(w.get("type", "")).lower() == "sffm":
            from academic_core.domain.circuits.math.trig import decimal_pi, make_context
            with con_precision():
                dos_pi = 2 * decimal_pi(make_context())
                params["wave"] = {**w,
                                  "phc": Decimal(w.get("phc", 0)) + dos_pi * Decimal(w["fc"]) * t0,
                                  "phs": Decimal(w.get("phs", 0)) + dos_pi * Decimal(w["fs"]) * t0}
        exps = params.pop("exps", None)
        if exps is not None:
            pins, extra = _exps_gemelo(c, exps, t0, dur, gemelo, usados)
        else:
            pins, extra = dict(c.pins), []
        rampa = params.pop("rampa", None)
        if rampa is not None:
            # el trozo lineal, como un pulse de una sola subida que dura el tramo
            # (lo evalúa `solve_transient` por su cuenta, no esta rampa)
            unidad = parse_unit("V" if c.type.upper() == "V" else "A")
            with con_precision():
                k = _D(rampa[0])
                v0 = Decimal(c.value.to_base()) + k * (t0 - _D(rampa[1]))
                v1 = v0 + k * dur
            params["wave"] = {"type": "pulse", "v1": Quantity(v0, unidad),
                              "v2": Quantity(v1, unidad), "td": Decimal(0), "tr": dur,
                              "tf": Decimal(0), "width": dur, "period": Decimal(0)}
        gemelo.add(Component(c.ref, c.type, c.value, pins, params,
                             dict(c.metadata or {})))
        for e in extra:
            gemelo.add(e)
    gemelo.nets.update(circuito.nets)
    pasos = max(600, int(pasos_min))
    if ritmo > 0:
        import math as _m
        d = float(dur)
        pasos = max(pasos, _m.ceil(d * ritmo * _m.sqrt(ritmo * d / 1.2e-3)))
        if pasos > _PASOS_CONTRASTE:
            # presupuesto de verificación: los pasos crecen como dur^(3/2); se
            # contrasta solo el principio del tramo, y se dice
            corto = Decimal(repr(d * (_PASOS_CONTRASTE / pasos) ** (2 / 3)))
            traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: contraste numérico parcial",
                        motivo=f"con |p| = {ritmo:.3g} el TR pide {pasos} pasos para 10⁻⁴; "
                               f"se contrastan los primeros {float(corto):.3g} s de "
                               f"{d:.3g} s ({_PASOS_CONTRASTE} pasos)")
            dur, t1, pasos = corto, t0 + corto, _PASOS_CONTRASTE
    tipo, _v, (a, b) = alm[ref.upper()]

    def corre(dur_c, pasos_c):
        """`[(t, x_numérico)]` del TR a paso fijo, o None si no arranca."""
        h = dur_c / pasos_c
        cfg = TransientConfig(method="TR", tstop=dur_c, h_init=h, h_min=h, h_max=h,
                              reltol=Decimal("1e-9"), abstol=Decimal("1e-12"), adaptive=False)
        try:
            num = solve_transient(gemelo, cfg)
        except Exception:  # noqa: BLE001 - el numérico no arranca: se dice
            return None
        if num.status != TransientStatus.COMPLETED:
            return None
        va = num.node_trajectory(a) or ()
        vb = num.node_trajectory(b) or ()
        il = num.inductor_current(ref) if tipo == "L" else None
        out = []
        for j, s in enumerate(num.times):
            s = _D(s)
            if s > dur_c:
                continue
            out.append((s, (va[j] - vb[j]) if tipo == "C" else il[j]))
        return out

    def desvio(muestras, fin_c):
        pares = []
        for s, xn in muestras:
            with con_precision():   # a 50 cifras: con 28, t0 + s caía fuera de [t0, t1]
                tt = min(t0 + s, fin_c)
            pares.append((evalua(tt), xn))
        escala = max((max(abs(x), abs(y)) for x, y in pares), default=Decimal(0))
        escala = max(escala, Decimal("1e-30"))
        return max((abs(x - y) / escala for x, y in pares), default=Decimal(0)), len(pares)

    # 2026-11-10 (decimonovena tanda): cerca de una resonancia de Q alto el error
    # de fase del TR se amplifica y una respuesta correcta se rehusaba («se aparta
    # del numérico»: medido 4,4·10⁻³ en un RLC serie de Q = 100 a 0,1 % de su
    # resonancia). Antes de rehusar se pregunta **de quién es el desvío**, con una
    # segunda corrida al doble de pasos:
    #   * si las dos corridas coinciden entre sí (su diferencia/3 estima el error
    #     de la fina, orden 2) y el desvío es más de 4 veces eso, el numérico es
    #     fiable y la respuesta no cuadra: se rehúsa, como antes;
    #   * si el desvío baja como h² (≤ 0,35 del anterior) y el extrapolado de
    #     Richardson (4·x_2N − x_N)/3 cuadra a 10⁻³, el error era del TR;
    #   * si el numérico no ha convergido ni así, se prueba una ventana 4 veces
    #     más corta (hasta 3 veces) y la traza dice que el contraste es parcial.
    tol = Decimal("1e-3")
    dur_c, fin_c = dur, t1
    peor0 = None
    for vuelta in range(4):
        muestras = corre(dur_c, pasos)
        if muestras is None:
            if vuelta == 0:
                return False
            break
        peor, n_pares = desvio(muestras, fin_c)
        if peor0 is None:
            peor0 = peor
        como = "TR"
        aceptado = peor <= tol
        if not aceptado:
            fino = corre(dur_c, 2 * pasos)
            if fino is None or len(fino) != 2 * (len(muestras) - 1) + 1:
                break
            peor2, n2 = desvio(fino, fin_c)
            with con_precision():
                escala = max([abs(x) for _s, x in fino] + [Decimal("1e-30")])
                e2 = max(abs(fino[2 * j][1] - x) for j, (_s, x) in enumerate(muestras)) \
                    / escala / 3
            if peor2 <= tol:
                aceptado, peor, n_pares = True, peor2, n2
                como = f"TR con {2 * pasos} pasos (con {pasos} se apartaba más de 10⁻³)"
            elif peor2 > 4 * e2 + tol:
                raise InvarianteRota(
                    f"{etiqueta} se aparta del numérico ({peor2}; el TR de {pasos} y "
                    f"{2 * pasos} pasos coincide consigo mismo a {float(e2):.2g}): no se "
                    f"muestra")
            elif peor2 <= Decimal("0.35") * peor:
                with con_precision():
                    rich = [(s, (4 * fino[2 * j][1] - x) / 3)
                            for j, (s, x) in enumerate(muestras)]
                peor_r, n_r = desvio(rich, fin_c)
                if peor_r <= tol:
                    aceptado = True
                    como = (f"TR extrapolado por Richardson ({pasos} y {2 * pasos} pasos: "
                            f"desvíos {float(peor):.2g} y {float(peor2):.2g}, orden 2)")
                    peor, n_pares = peor_r, n_r
        if aceptado:
            if vuelta:
                traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta}: contraste numérico parcial",
                            motivo=f"el TR de {pasos} pasos se aparta {float(peor0):.2g} en "
                                   f"{float(dur):.3g} s y no converge al doblar pasos (error "
                                   f"de fase amplificado: resonancia de Q alto); se "
                                   f"contrastan los primeros {float(dur_c):.3g} s")
            traza.anade("VERIFY", "TRANSITORIO", f"{etiqueta} contra transitorio numérico",
                        despues=f"peor desvío relativo al pico {peor}, {n_pares} muestras",
                        motivo=f"misma red, mismas fuentes, todas las ic; {como}")
            return True
        with con_precision():
            dur_c = dur_c / 4
            fin_c = t0 + dur_c
    raise InvarianteRota(f"{etiqueta} se aparta del numérico ({peor0}): no se muestra")


def _exps_gemelo(c, exps, t0, dur, gemelo, usados) -> tuple:
    """Cada `A·e^{−a(t − t₀)}` de un trozo, como una fuente `exp` nativa más.

    Una V se parte en serie (nodos intermedios nuevos); una I, en paralelo. La
    fuente `exp` de `solve_transient` con `v1 = A`, `v2 = 0`, `td1 = 0`, `τ1 = 1/a`
    y `td2` fuera del tramo vale `A·e^{−t/τ1}`: la evalúa él, no este trozo.
    """
    def libre(base):
        k = 9500
        while f"{base}{k}" in usados:
            k += 1
        usados.add(f"{base}{k}")
        return f"{base}{k}"

    letra = c.type.upper()
    unidad = parse_unit("V" if letra == "V" else "A")
    t_ref = _D(exps[1])
    extra = []
    pins = dict(c.pins)
    cabeza = c.pins["-"]
    for A, a in exps[0]:
        with con_precision():
            amp = _D(A) * (-_D(a) * (t0 - t_ref)).exp()
            onda = {"type": "exp", "v1": Quantity(amp, unidad), "v2": Quantity(Decimal(0), unidad),
                    "td1": Decimal(0), "tau1": 1 / _D(a), "td2": 2 * dur + 1,
                    "tau2": Decimal(1)}
        if letra == "V":
            medio = libre("n_exp")
            gemelo.nets.add(medio)
            extra.append(Component(libre("V"), "V", Quantity(Decimal(0), unidad),
                                   {"+": medio, "-": cabeza}, {"wave": onda}))
            cabeza = medio
        else:
            extra.append(Component(libre("I"), "I", Quantity(Decimal(0), unidad),
                                   dict(c.pins), {"wave": onda}))
    if letra == "V":
        pins = {"+": c.pins["+"], "-": cabeza}
    return pins, extra


@dataclass
class _TerminoDe:
    """Adaptador: `SolucionTransitorio.evalua` suma `term.evalua(t − t_ini)`."""

    resp: Respuesta
    t_ini: Decimal = field(default=Decimal(0))

    def evalua(self, dt) -> Decimal:
        with con_precision():
            return self.resp.evalua(self.t_ini + _D(dt))


# --------------------------------------------------------------------------- #
# Estado inicial de todos los almacenadores
# --------------------------------------------------------------------------- #

def estado_inicial(estado, alm: dict, ref: str, traza: Traza) -> dict:
    """`ref → Fraction` de todos los C y L (dato, permanente previo o un solo valor)."""
    from academic_core.domain.circuits.circuits.transitorio_orden_n import (
        permanente_de_todos,
    )
    if estado.kind == "valores":
        x = {str(r).upper(): Fraction(v) for r, v in estado.valores.items()}
        faltan = sorted(set(alm) - set(x))
        if faltan:
            raise EntradaInvalida(
                f"faltan condiciones iniciales de {', '.join(faltan)}: con varios "
                f"almacenadores se dan todas (no se supone reposo)")
        return x
    if estado.kind == "permanente":
        x = permanente_de_todos(estado.circuito_previo, traza)
        faltan = sorted(set(alm) - set(x))
        if faltan:
            raise EntradaInvalida(
                f"{', '.join(faltan)} no está(n) en el circuito previo: sin condición inicial")
        return x
    if len(alm) == 1:
        return {ref.upper(): Fraction(estado.valor)}
    raise EntradaInvalida(
        f"con {len(alm)} almacenadores la condición inicial de {ref} sola no basta: "
        f"usa EstadoInicial('valores', valores={{ref: valor, ...}}) o 'permanente'")


# --------------------------------------------------------------------------- #
# Senoidal de orden N (un tramo desde t = 0)
# --------------------------------------------------------------------------- #

def senoidal_orden_n(circuito: Circuit, ref: str, estado, traza: Traza,
                     verifica: bool = True):
    """x(t), t ≥ 0, con N almacenadores y senoides (una o varias frecuencias)."""
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )
    ref = ref.upper()
    alm = almacenadores(circuito)
    if ref not in alm:
        raise EntradaInvalida(f"no hay ningún {ref} (C o L) en {circuito.name}")
    senos = senos_de(circuito)
    if not senos:
        raise EntradaInvalida(
            "sin fuente sinusoidal: para excitación DC usa solve_transitorio")
    x0 = estado_inicial(estado, alm, ref, traza)
    traza.anade("CLASSIFY", "TRANSITORIO",
                f"{len(alm)} almacenador(es), {len(senos)} senoide(s)",
                motivo="superposición: régimen senoidal por fasores y el resto por "
                       "Laplace con el estado de todos los C y L")
    est, _ = resuelve_tramo(circuito, 0, x0, [], traza, "tramo 0")
    resp = est[sorted(alm).index(ref)]
    tipo = alm[ref][0]
    tr = TramoResuelto(Fraction(0), None, None, None, resp.evalua(0), None,
                       f"x(t) = {resp.formula}", terminos=(_TerminoDe(resp, Decimal(0)),),
                       exacto=False, iniciales=dict(x0))
    sol = SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", [tr], None, True,
                              almacenadores=len(alm))
    if verifica:
        periodo = 1 / max(float(s.freq) for s in senos)
        lento = 1 / resp.sigma if resp.sigma else 0.0
        dur = Fraction(max(3 * periodo, min(5 * lento, 40 * periodo))).limit_denominator(10 ** 9)
        if not contrasta_numerico(circuito, 0, dur, x0, ref, sol.evalua, traza, "tramo 0"):
            traza.anade("VERIFY", "TRANSITORIO", "tramo 0: sin contraste numérico",
                        motivo="solve_transient no arranca con estas ic (lazo de C o "
                               "corte de L); queda el contraste en s")
    return sol


# --------------------------------------------------------------------------- #
# Diodos con N almacenadores (y senoides): por segmentos
# --------------------------------------------------------------------------- #

#: un polo que ha decaído e^{−DECAIDO} deja de marcar el paso del muestreo
#: (2026-11-08: sustituye al tope de 20000 muestras por segmento, que recortaba
#: la resolución en redes con escalas muy distintas)
DECAIDO = 80
#: (2026-11-08) el castañeteo (Zeno) ya no se cuenta con un número fijo de
#: segmentos (antes 50): mientras el tiempo no avanza (segmentos de duración
#: ≤ 10⁻³⁰ relativa) los estados son finitos, así que o la cascada acaba o un
#: estado se repite; la repetición es el castañeteo y se rehúsa.


def _fijado(circuito: Circuit, x: dict, t: Decimal) -> Circuit:
    """Almacenadores fijados (C → V, L → I) y senoides a su valor en `t`."""
    base = copia_fuentes(circuito, "instante", t=t)
    out = Circuit(f"{circuito.name}-t={t}")
    usados = {c.ref.upper() for c in base.components}

    def libre(letra):
        k = 9300
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"

    for c in base.components:
        r = c.ref.upper()
        if r in x and c.type.upper() == "C":
            out.add(Component(libre("V"), "V", Quantity(_D(x[r]), parse_unit("V")),
                              {"+": c.pins["1"], "-": c.pins["2"]}))
        elif r in x and c.type.upper() == "L":
            out.add(Component(libre("I"), "I", Quantity(_D(x[r]), parse_unit("A")),
                              {"+": c.pins["2"], "-": c.pins["1"]}))
        else:
            out.add(c)
    out.nets.update(base.nets)
    return out


def con_diodos_orden_n(tramos: list, ref: str, modelos: dict, estado, traza: Traza,
                       diodos_ini: dict | None = None):
    """Transitorio con diodos a tramos, N almacenadores y fuentes DC o senoidales.

    Entre dos cambios de estado la red es lineal: cada segmento se resuelve con
    `resuelve_tramo`. El próximo cambio se busca muestreando las holguras de cada
    diodo (ON: i(A→K) ≥ 0; OFF: Vγ − v_AK ≥ 0) con un paso de 1/16 de la escala
    más rápida (polos y ω) y se localiza por bisección a 50 cifras. **No es un
    despeje**: un cambio que entra y sale entre dos muestras no se ve.
    """
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )
    from academic_core.domain.circuits.circuits.tramos import (
        _equivalente, solve_piecewise,
    )
    ref = ref.upper()
    todos: dict = {}
    for tramo in tramos:
        for r, v in almacenadores(tramo.circuito).items():
            if r in todos and todos[r][:2] != v[:2]:
                raise EntradaInvalida(f"{r} cambia de tipo o de valor entre tramos")
            todos[r] = v
    if ref not in todos:
        raise EntradaInvalida(f"no hay ningún {ref} (C o L)")
    x = estado_inicial(estado, todos, ref, traza)
    tipo = todos[ref][0]
    traza.anade("CLASSIFY", "DIODO_T",
                f"{len(todos)} almacenador(es), {len(modelos)} diodo(s)",
                motivo="entre cambios de estado la red es lineal: segmentos con "
                       "Laplace (y fasores si hay senoides); los cambios se localizan "
                       "por muestreo y bisección (numérico)")
    resueltos = []
    sol = SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", resueltos, None,
                              True, almacenadores=len(todos))
    for ti, tramo in enumerate(tramos):
        alm = almacenadores(tramo.circuito)
        for r, v in list(x.items()):
            if r not in alm and todos[r][0] == "L" and v != 0:
                raise EntradaInvalida(
                    f"{r} sale del circuito en el tramo {ti} con i = {v} A")
        t = _D(tramo.t_ini)
        fin = None if tramo.t_fin is None else _D(tramo.t_fin)
        hay_senos = any(_wave(c) and str(_wave(c).get("type", "")).lower()
                        in ("sine", "sffm", "am")
                        for c in tramo.circuito.components)
        if fin is None and hay_senos:
            # (séptima ronda: antes se pedía t_fin) senoides en un tramo sin final
            # que no se resuelve por periodos (p. ej. junto a una exponencial, que
            # no se repite): bajo demanda, en trozos de dos periodos de la más lenta
            if ti == 0 and diodos_ini:
                est_ini = dict(diodos_ini)
            else:
                est_ini = dict(solve_piecewise(
                    _fijado(tramo.circuito, {r: x[r] for r in alm}, t), modelos,
                    traza).estados)
            return _perezoso(sol, resueltos, tramo.circuito, ref, modelos, t, x, est_ini,
                             2 / _f_min(tramo.circuito), traza,
                             "senoides en un tramo sin final que no se repite por periodos")
        if ti == 0 and diodos_ini:
            estados = dict(diodos_ini)      # bajo demanda: sigue donde se quedó
        else:
            estados = dict(solve_piecewise(
                _fijado(tramo.circuito, {r: x[r] for r in alm}, t), modelos,
                traza).estados)
        sin_avanzar: set = set()      # estados vistos mientras t no avanza
        en_t: set = set()             # estados vistos por la frontera en este t
        # (2026-11-08) tramo sin final y autónomo (fuentes constantes): un ciclo
        # límite (oscilador con resistencia negativa) conmuta para siempre y antes
        # no acababa nunca. Cada cambio es una sección de Poincaré: se cierra
        # cuando el estado en la misma sección se repite (ver `_Ciclo`).
        poincare = _Poincare() if fin is None and _autonomo(tramo.circuito) else None
        elegido_en = None             # t donde se eligió el estado (séptima ronda)
        cambiado = False              # ¿el estado viene de un cambio (no del DC)?

        def elige(motivo):
            nonlocal estados, en_t, sin_avanzar, elegido_en
            if elegido_en == t:
                raise InvarianteRota(
                    f"tramo {ti}: el estado elegido en t = {t} vuelve a fallar al "
                    f"muestrear (las derivadas y la muestra no coinciden)")
            estados, unica = _elige(tramo.circuito, modelos, estados, t,
                                    {r: x[r] for r in alm}, traza, f"tramo {ti}",
                                    _equivalente, motivo)
            if not unica:
                sol.continuacion_unica = False
            en_t, sin_avanzar, elegido_en = set(), set(), t

        while True:
            try:
                seg = _segmento(tramo.circuito, modelos, estados, t, fin,
                                {r: x[r] for r in alm}, ref, traza,
                                f"tramo {ti} t={float(t):.6g} {estados}", _equivalente)
            except EntradaInvalida as exc:
                if not cambiado or "singular" not in str(exc):
                    raise
                # (séptima ronda) el cambio llevó a un estado sin solución (dos
                # diodos ideales iguales en paralelo: dos fuentes ideales)
                elige(f"el estado {estados} no tiene solución ({exc})")
                continue
            if seg["flip"] and seg["t_fin"] == t:
                # frontera al empezar: la dirección manda
                en_t.add(tuple(sorted(estados.items())))
                for d, nuevo in seg["flip"]:
                    estados[d] = nuevo
                cambiado = True
                if tuple(sorted(estados.items())) in en_t:
                    # (séptima ronda: antes se rehusaba; 2026-11-08: antes, más de
                    # 2N + 1 cambios en la frontera)
                    elige("cambiar los que fallan da vueltas en la frontera")
                    continue
                traza.anade("ASSUME", "DIODO_T", f"frontera en t = {t}: "
                            f"{', '.join(f'{d}→{e}' for d, e in seg['flip'])} cambia(n) ya",
                            despues=str(estados),
                            motivo="en el umbral manda la dirección de la holgura")
                continue
            en_t = set()
            resp = seg["estados"][sorted(alm).index(ref)]
            t1 = seg["t_fin"]
            resueltos.append(TramoResuelto(
                t, t1, None, None, resp.evalua(t), None,
                f"x(t) con {estados}: {resp.formula}", dict(estados),
                terminos=(_TerminoDe(resp, t),), exacto=False,
                iniciales={r: x[r] for r in alm}))
            sol.tramos = resueltos
            fin_num = t1 if t1 is not None else t + _D(seg["horizonte"])
            ritmo = max([max(e.polos, default=0.0) for e in seg["estados"]]
                        + [float(w) for e in seg["estados"] for w, _a, _b in e.senos],
                        default=0.0)
            if not contrasta_numerico(seg["equiv"], t, fin_num, {r: x[r] for r in alm},
                                      ref, sol.evalua, traza, f"tramo {ti} {estados}",
                                      ritmo=ritmo):
                traza.anade("VERIFY", "DIODO_T", f"tramo {ti} {estados}: sin contraste numérico",
                            motivo="solve_transient no arranca con estas ic")
            if seg.get("sigue"):
                # (séptima ronda) varias frecuencias sin pérdidas: antes se rehusaba;
                # el segmento vale hasta donde se certificó y el resto, bajo demanda
                x.update({r: Fraction(e.evalua(t1))
                          for r, e in zip(sorted(alm), seg["estados"])})
                return _perezoso(sol, resueltos, tramo.circuito, ref, modelos, t1, x,
                                 estados, t1 - t, traza,
                                 "oscilaciones sin pérdidas de varias frecuencias: no se "
                                 "decide si algún diodo cambia más adelante")
            if t1 is None or (fin is not None and t1 >= fin):
                if t1 is not None:
                    x.update({r: Fraction(e.evalua(t1))
                              for r, e in zip(sorted(alm), seg["estados"])})
                break
            # los que no están en el tramo conservan su estado (C desconectado)
            x.update({r: Fraction(e.evalua(t1)) for r, e in zip(sorted(alm), seg["estados"])})
            with con_precision():
                corto = t1 - t <= Decimal("1e-30") * max(Decimal(1), abs(t1))
            if not corto:
                sin_avanzar = set()
            sin_avanzar.add(tuple(sorted(estados.items())))
            for d, nuevo in seg["flip"]:
                estados[d] = nuevo
            cambiado = True
            if corto and tuple(sorted(estados.items())) in sin_avanzar:
                # (séptima ronda: antes se rehusaba como castañeteo de Zeno) los
                # cambios se acumulan en t1: se elige el estado que vale después
                t = t1
                elige(f"un estado se repite sin que avance t (tras {len(sin_avanzar)} "
                      f"estados): los cambios se acumulan en t = {t1}")
                continue
            traza.anade("ASSUME", "DIODO_T",
                        f"{', '.join(f'{d}→{e}' for d, e in seg['flip'])} cambia(n) de "
                        f"estado en t* = {t1} s",
                        despues=str(estados),
                        motivo="cruce del umbral localizado por bisección (numérico)")
            t = t1
            if len(seg["flip"]) >= 2:
                # (séptima ronda) varios diodos cambian a la vez: cambiar todos puede
                # no valer, o valer junto a otros estados con otra respuesta (sin
                # matriz P). Con un solo diodo no: su estado anterior ya no vale
                elige("varios diodos cambian a la vez: se comprueba qué estados valen")
            if poincare is not None:
                clave = (tuple(sorted(estados.items())), tuple(sorted(seg["flip"])))
                cierre = poincare.anota(clave, t, {r: x[r] for r in alm}, len(resueltos))
                if cierre is not None and cierre[0] == "perezoso":
                    # (séptima ronda) antes se rehusaba: sin ciclo demostrado
                    return _perezoso(sol, resueltos, tramo.circuito, ref, modelos, t, x,
                                     estados, cierre[1], traza, cierre[2])
                if cierre is not None:
                    q, (t_a, i_a), cambio = cierre
                    # 2026-11-10 (decimonovena tanda): el periodo a 50 cifras; antes
                    # `t − t_a` se restaba en el contexto ambiente y quedaba a 28
                    with con_precision():
                        periodo_ciclo = t - t_a
                    ciclo = SolucionTransitorio(ref, tipo, sol.unidad_x,
                                                list(resueltos[i_a:]), None, True,
                                                almacenadores=len(todos))
                    traza.anade("ASSUME", "DIODO_T",
                                f"ciclo límite: se repite desde t = {t} s con periodo "
                                f"{t - t_a} s" + (f" ({q} vueltas)" if q > 1 else ""),
                                despues=f"cambio relativo del estado en la sección {cambio}",
                                motivo=f"fuentes constantes: el estado en la misma sección "
                                       f"de Poincaré (mismo cambio de estado de los diodos) "
                                       f"se repite a {_TOL_CICLO} con la misma secuencia de "
                                       f"cambios; desde aquí se repite el último ciclo "
                                       f"(cierre numérico, no un despeje del periodo)")
                    resueltos.append(TramoResuelto(
                        t, None, None, None, sol.evalua(t), None,
                        f"x(t) = x(t − P) desde t = {t} s (ciclo límite, P = {t - t_a} s)",
                        dict(estados), terminos=(_Ciclo(ciclo, t_a, periodo_ciclo),),
                        exacto=False, iniciales={r: x[r] for r in alm}))
                    sol.tramos = resueltos
                    sol.estado_final = dict(x)
                    sol.diodos_final = dict(estados)
                    return sol
    # para quien encadena periodos (transitorio_periodico): dónde acaba
    sol.estado_final = dict(x)
    sol.diodos_final = dict(estados)
    return sol


_TOL_CICLO = Decimal("1e-25")


def _autonomo(circuito: Circuit) -> bool:
    """¿Solo fuentes constantes? (sin ondas, exponenciales ni rampas)"""
    for c in circuito.components:
        p = c.parameters or {}
        if p.get("wave") is not None or p.get("exps") or p.get("rampa") is not None:
            return False
    return True


class _Poincare:
    """Secciones de Poincaré de un tramo autónomo sin final (2026-11-08).

    La sección es cada cambio de estado de los diodos (estado nuevo y qué diodos
    cambian). Por cada sección se guardan el estado de los almacenadores, el
    instante y la secuencia de cambios desde la vuelta anterior. Con fuentes
    constantes el sistema es invariante en el tiempo: si el estado en la sección
    se repite (a `_TOL_CICLO`, relativo) con la misma secuencia, se repite todo.
    Se vigila el cambio cada q vueltas (q = 1, y q ≤ n/4 si q = 1 no baja), con la
    misma guarda de convergencia que el periódico forzado: si en `VENTANA` vueltas
    el cambio no baja para ningún q, se rehúsa (caos, cuasiperiódico)."""

    def __init__(self):
        self.vueltas: dict = {}   # clave -> [(t, i_resueltos)], [x], [firma]
        self.desde: dict = {}     # clave -> cambios desde su última vuelta
        self.seguidos: dict = {}
        self.descartados: dict = {}
        self.buscados: set = set()

    def anota(self, clave, t, x, i_resueltos):
        from academic_core.domain.circuits.circuits.transitorio_periodico import (
            CONTRAE, VENTANA, _cambio, _converge,
        )
        for otra in self.desde:
            self.desde[otra].append(clave)
        if clave not in self.vueltas:
            self.vueltas[clave] = ([], [], [])
            self.seguidos[clave] = {1}
            self.descartados[clave] = set()
        ts, xs, firmas = self.vueltas[clave]
        ts.append((t, i_resueltos))
        xs.append(dict(x))
        firmas.append(tuple(self.desde.get(clave, ())))
        self.desde[clave] = []
        k = len(xs) - 1
        for q in sorted(self.seguidos[clave]):
            # firmas[0] es lo anterior a la primera vuelta: no cuenta
            if k - 2 * q + 1 < 1:
                continue
            cambio = _cambio(xs, firmas, k, q)
            if cambio is not None and cambio <= _TOL_CICLO:
                return q, ts[k - q], cambio
        n = k + 1
        if n >= 2 * VENTANA and n % VENTANA == 0 and n == max(
                len(v[1]) for v in self.vueltas.values()):
            fuera = self.descartados[clave]
            vivos = {q for q in self.seguidos[clave] if _converge(xs, firmas, k, q)}
            fuera |= self.seguidos[clave] - vivos
            if not vivos and clave not in self.buscados:
                self.buscados.add(clave)     # los q > 1 se buscan una sola vez
                vivos = {q for q in range(2, n // 4 + 1)
                         if q not in fuera and _converge(xs, firmas, k, q)}
                fuera |= set(range(2, n // 4 + 1)) - vivos
            if not vivos:
                # (séptima ronda: antes se rehusaba) sin ciclo demostrado
                return ("perezoso", t - ts[k - VENTANA][0],
                        f"fuentes constantes y los diodos conmutan sin parar, pero el "
                        f"estado en la sección de Poincaré no converge a un ciclo (en "
                        f"{VENTANA} vueltas el cambio no bajó a {CONTRAE} del anterior, "
                        f"ni cada q vueltas con los q buscados, tras {n} vueltas): "
                        f"caótico, cuasiperiódico o lento")
            self.seguidos[clave] = vivos
        return None


def _perezoso(sol, resueltos, circuito, ref, modelos, t, x, estados, paso, traza, motivo):
    """Cierra la solución con un tramo sin final que se calcula bajo demanda."""
    from academic_core.domain.circuits.circuits.transitorio import TramoResuelto
    with con_precision():
        x0 = Decimal(x[ref].numerator) / Decimal(x[ref].denominator) if isinstance(
            x.get(ref), Fraction) else _D(x[ref])
    traza.anade("ASSUME", "DIODO_T",
                f"desde t = {t} s, x(t) se calcula bajo demanda (trozos de {paso} s)",
                motivo=f"{motivo}: no hay un régimen demostrado que repetir; cada trozo se "
                       f"resuelve cuando se pide un t en él, con los mismos segmentos "
                       f"certificados (coste proporcional a t)")
    resueltos.append(TramoResuelto(
        t, None, None, None, x0, None,
        f"x(t) desde t = {t} s: bajo demanda (sin régimen demostrado)", dict(estados),
        terminos=(_Sigue(sol, circuito, ref, modelos, _D(t), dict(x), dict(estados),
                         _D(paso)),),
        exacto=False, iniciales=dict(x)))
    sol.tramos = resueltos
    sol.estado_final = dict(x)
    sol.diodos_final = dict(estados)
    return sol


def _f_min(circuito) -> Decimal:
    """La frecuencia más baja de las ondas periódicas del circuito (Hz)."""
    fs = []
    for c in circuito.components:
        w = _wave(c) or {}
        for k in ("freq", "fc", "fm", "fs"):
            if w.get(k) is not None:
                v = w[k]
                fs.append(_D(getattr(v, "value", v)))
    fs = [f for f in fs if f > 0]
    return min(fs) if fs else Decimal(1000)


class _Sigue:
    """(Séptima ronda) El resto de un tramo sin final, trozo a trozo bajo demanda.

    Cada trozo es un tramo con final desde el estado (almacenadores y diodos) donde
    acabó el anterior: los mismos segmentos, cruces certificados y contraste."""

    def __init__(self, sol, circuito, ref, modelos, inicio, x, estados, paso):
        self.sol, self.circuito, self.ref, self.modelos = sol, circuito, ref, modelos
        self.inicio, self.x, self.estados = inicio, x, estados
        self.paso = paso if paso > 0 else Decimal(1)
        self.trozos: list = []      # (a, b, SolucionTransitorio)

    def _extiende(self):
        from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
        with con_precision():
            a = self.trozos[-1][1] if self.trozos else self.inicio
            b = a + self.paso
        s = con_diodos_orden_n([Tramo(self.circuito, a, b)], self.ref, self.modelos,
                               EstadoInicial("valores", valores=dict(self.x)), Traza(),
                               diodos_ini=self.estados)
        if not s.continuacion_unica:
            self.sol.continuacion_unica = False
        self.x, self.estados = s.estado_final, s.diodos_final
        self.trozos.append((a, b, s))

    def evalua(self, dt) -> Decimal:
        with con_precision():
            t = self.inicio + _D(dt)
        while not self.trozos or self.trozos[-1][1] < t:
            self._extiende()
        for a, b, s in self.trozos:
            if t <= b:
                return s.evalua(max(t, a))
        raise InvarianteRota("bajo demanda: t fuera de los trozos")  # pragma: no cover


@dataclass
class _Ciclo:
    """El último ciclo, que se repite: `sol` cubre `[inicio, inicio + periodo]`."""

    sol: object
    inicio: Decimal
    periodo: Decimal

    def evalua(self, dt) -> Decimal:
        with con_precision():
            dt = _D(dt)
            n = (dt / self.periodo).to_integral_value(rounding="ROUND_FLOOR")
            tau = min(max(dt - n * self.periodo, Decimal(0)), self.periodo)
            return self.sol.evalua(self.inicio + tau)


def _estados_posibles(modelos: dict):
    """Todas las combinaciones de estados (ON/OFF; el Zener también BRK)."""
    import itertools
    nombres = sorted(modelos)
    opciones = [("ON", "OFF", "BRK") if modelos[d].kind == "ZENER" else ("ON", "OFF")
                for d in nombres]
    for combo in itertools.product(*opciones):
        yield dict(zip(nombres, combo))


def _signo_lex(jet: list, tol0: Decimal):
    """Signo de la primera derivada no nula (0 si todas son cero a 50 cifras)."""
    with con_precision():
        for j, (v, escala) in enumerate(jet):
            umbral = tol0 if j == 0 else Decimal("1e-30") * escala
            if abs(v) > umbral:
                return 1 if v > 0 else -1
    return 0


def _adelante(circuito, modelos, cand, t, x, _equivalente):
    """¿Vale el estado `cand` justo después de t? `(est, n_modos)` si sí, None si no.

    Vale si cada holgura es ≥ 0 en t y, si es 0, su primera derivada no nula es
    positiva (orden lexicográfico); todas nulas hasta el orden 2·modos + 1: la
    holgura es idénticamente 0 (una suma de m modos se anula con sus m derivadas)."""
    from academic_core.domain.circuits.circuits.cruces import chorro, modos
    try:
        equiv, sust = _equivalente(circuito, modelos, cand)
        monitores, diodos = _monitores(circuito, modelos, cand, sust)
        est, mon = resuelve_tramo(equiv, t, x, monitores, Traza(), "frontera")
    except EntradaInvalida:
        return None           # sin solución con ese estado (p. ej. dos fuentes ideales)
    for _d, km, signo, desplaza, _n in diodos:
        n = 2 * len(modos(mon[km])) + 1
        jet = chorro(mon[km], t, n)
        with con_precision():
            jet = [(_D(signo) * v, e) for v, e in jet]
            jet[0] = (jet[0][0] + _D(desplaza), jet[0][1] + abs(_D(desplaza)))
            tol0 = Decimal("1e-30") * max(Decimal(1), jet[0][1])
        if _signo_lex(jet, tol0) < 0:
            return None
    return est, sum(len(modos(e)) for e in est)


def _iguales(a, b, t) -> bool:
    """¿Las respuestas de los almacenadores de dos estados coinciden después de t?
    La diferencia es una suma de ≤ m_a + m_b modos: nula si lo son sus derivadas."""
    from academic_core.domain.circuits.circuits.cruces import chorro
    (ea, ma), (eb, mb) = a, b
    n = ma + mb + 1
    for ra, rb in zip(ea, eb):
        ja, jb = chorro(ra, t, n), chorro(rb, t, n)
        with con_precision():
            for (va, sa), (vb, sb) in zip(ja, jb):
                if abs(va - vb) > Decimal("1e-30") * max(Decimal(1), sa, sb):
                    return False
    return True


def _elige(circuito, modelos, estados, t, x, traza, etiqueta, _equivalente, motivo):
    """(Séptima ronda) En la frontera, en vez de cambiar a ciegas los diodos que
    fallan (puede dar vueltas o caer en un estado sin solución), se prueban
    **todos** los estados y se queda el que vale justo después de t. Devuelve
    `(estado, única)`; sin ninguno, el modelo no tiene solución que siga."""
    buenos = []
    for cand in _estados_posibles(modelos):
        r = _adelante(circuito, modelos, cand, t, x, _equivalente)
        if r is not None:
            cambios = sum(cand[d] != estados.get(d) for d in cand)
            buenos.append((cambios, sorted(cand.items()), cand, r))
    total = 1
    for d in modelos:
        total *= 3 if modelos[d].kind == "ZENER" else 2
    if not buenos:
        raise InvarianteRota(
            f"{etiqueta}: en t = {t} ningún estado de los diodos sigue valiendo (probados "
            f"los {total}: cada uno hace negativa alguna holgura justo después, por la "
            f"primera derivada no nula); el modelo a tramos no tiene solución que "
            f"avance ({motivo})")
    buenos.sort(key=lambda b: (b[0], b[1]))
    elegido = buenos[0]
    unica = all(_iguales(elegido[3], b[3], t) for b in buenos[1:])
    traza.anade("ASSUME", "DIODO_T",
                f"frontera en t = {t}: se elige {elegido[2]} entre {len(buenos)} de "
                f"{total} estados que valen",
                despues=("la respuesta de los almacenadores es la misma con todos"
                         if unica else "NO ÚNICA: los estados que valen dan respuestas "
                                       "distintas; se sigue con el de menos cambios"),
                motivo=f"{motivo}; se prueban todos los estados: cada holgura ≥ 0 o, si "
                       f"es 0, con la primera derivada no nula positiva")
    return dict(elegido[2]), unica


def _sin_repetir(cambios: list) -> list:
    """Un cambio por diodo (el Zener OFF tiene dos holguras: gana la primera)."""
    vistos, out = set(), []
    for d, nuevo in cambios:
        if d not in vistos:
            vistos.add(d)
            out.append((d, nuevo))
    return out


def _segmento(circuito, modelos, estados, t, fin, x, ref, traza, etiqueta, _equivalente):
    """Resuelve el segmento lineal y busca el primer cruce de alguna holgura."""
    equiv, sust = _equivalente(circuito, modelos, estados)
    monitores, diodos = _monitores(circuito, modelos, estados, sust)
    est, mon = resuelve_tramo(equiv, t, x, monitores, traza, etiqueta)
    return _busca_cruce(est, mon, diodos, equiv, t, fin, traza, etiqueta)


def _monitores(circuito, modelos, estados, sust):
    """Una magnitud por diodo y una o dos holguras (≥ 0 mientras vale el estado):
      ON  : i(A→K) ≥ 0 → si no, OFF       BRK: i(K→A) ≥ 0 → si no, OFF
      OFF : Vγ − v_AK ≥ 0 → si no, ON;    Zener, además v_AK + Vz ≥ 0 → si no, BRK"""
    monitores, diodos = [], []
    for d, mod in sorted(modelos.items()):
        comp = next(c for c in circuito.components if c.ref.upper() == d.upper())
        k = len(monitores)
        if estados[d] in ("ON", "BRK"):
            monitores.append(("i", sust[d]))
            diodos.append((d, k, Fraction(1), Fraction(0), "OFF"))
        else:
            monitores.append(("v", comp.pins["A"], comp.pins["K"]))
            vg = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
            diodos.append((d, k, Fraction(-1), vg, "ON"))
            if mod.kind == "ZENER":
                diodos.append((d, k, Fraction(1), mod.vz, "BRK"))
    return monitores, diodos


def _busca_cruce(est, mon, diodos, equiv, t, fin, traza, etiqueta):
    """El primer cruce de alguna holgura del segmento ya resuelto."""
    def holgura(k, tt):
        _d, km, signo, desplaza, _nuevo = diodos[k]
        return _D(signo) * mon[km].evalua(tt) + _D(desplaza)

    rapidos = [p for r in est + mon for p in r.polos]
    omegas = [float(w) for r in est + mon for w, _a, _b in r.senos]
    ritmo = max(rapidos + omegas, default=0.0)
    sigmas = [r.sigma for r in est + mon if r.sigma]
    decaen = all(r.decaen for r in est + mon) and not omegas
    horizonte = None
    if fin is None and decaen and not rapidos and not omegas:
        # ni polos ni senoides: todo es constante en el segmento (p. ej. el C
        # clavado por un Zener en ruptura); las holguras no cambian nunca
        traza.anade("ASSUME", "DIODO_T", f"{etiqueta}: sin dinámica",
                    motivo="ningún polo ni senoide: las magnitudes son constantes y "
                           "ningún diodo puede cambiar de estado")
        malos = _sin_repetir([(diodos[k][0], diodos[k][4]) for k in range(len(diodos))
                              if holgura(k, t + 1) < 0])
        return {"flip": malos, "t_fin": t if malos else None, "estados": est,
                "equiv": equiv, "horizonte": Decimal(1)}
    if fin is None:
        # 2026-11-08: con polos que no decaen ya no se rehúsa: la cola se certifica
        # (`cruces.Holgura.cola`) y el horizonte se dobla hasta decidir
        escalas = [x for x in sigmas if x > 0] or [x for x in rapidos if x > 0] or [1.0]
        horizonte = Decimal(repr(40 / min(escalas)))
        fin_busca = t + horizonte
    else:
        fin_busca = fin
    dur = fin_busca - t
    ritmos = [rp for r in est + mon for rp in r.ritmos]

    def paso(tau: float) -> Decimal:
        """1/16 de la escala más rápida que sigue viva a `tau` del inicio:
        las senoides siempre; un polo, hasta que ha decaído e^{−DECAIDO}."""
        vivos = [m for m, d in ritmos if d == 0 or d * tau < DECAIDO] + omegas
        r = max(vivos, default=0.0)
        return Decimal(repr(1 / (16 * r))) if r else dur / 100

    with con_precision():
        h0 = paso(0.0)
        tol = [Decimal("1e-30") * max(Decimal(1), abs(holgura(k, t)), _D(diodos[k][3]))
               for k in range(len(diodos))]
        # frontera al empezar: una holgura en 0 que se hace negativa cambia ya
        delta = min(h0, dur) / 1000
        malos = _sin_repetir([(diodos[k][0], diodos[k][4]) for k in range(len(diodos))
                              if holgura(k, t + delta) < -tol[k]])
    if malos:
        return {"flip": malos, "t_fin": t, "estados": est, "equiv": equiv,
                "horizonte": horizonte}
    if paso(float(dur)) > h0:
        traza.anade("ASSUME", "DIODO_T", f"{etiqueta}: muestreo adaptativo",
                    motivo=f"un polo que ha decaído e^-{DECAIDO} deja de marcar el paso "
                           f"(su resto es < 10^-34 de su amplitud inicial)")
    from academic_core.domain.circuits.circuits.cruces import Holgura
    hs = []
    for k, (_d, km, signo, desplaza, _n) in enumerate(diodos):
        hs.append(Holgura(mon[km], signo, desplaza, tol[k]))
    previo = t
    h_prev = [h(t) for h in hs]
    vueltas = 0
    while True:
        if fin is None:
            # la cola se intenta certificar desde donde ya está certificado: sin
            # pérdidas y con una sola frecuencia se decide sin muestrear nada
            veredictos = [h.cola(previo) for h in hs]
            if all(v == "seguro" for v in veredictos):
                traza.anade("ASSUME", "DIODO_T", f"{etiqueta}: sin cambio desde t = {t}",
                            despues=f"cola certificada desde t = {previo}",
                            motivo="cota de los modos que quedan: ninguna holgura vuelve "
                                   "a cruzar su umbral (no es un supuesto de 40 constantes "
                                   "de tiempo)")
                ventana = fin_busca - t
                if not decaen and ritmo:
                    # sin pérdidas, el contraste numérico (600 pasos de TR) solo vale
                    # unas pocas oscilaciones: con paso ωh = 1/64 el desfase de TR
                    # acumulado es 600·(ωh)³/12 ≈ 2·10⁻⁴ (el contraste admite 10⁻³)
                    with con_precision():
                        ventana = min(ventana, Decimal(repr(600 / (64 * ritmo))))
                return {"flip": [], "t_fin": None, "estados": est, "equiv": equiv,
                        "horizonte": ventana}
            if vueltas and "indecidible" in veredictos:
                # (séptima ronda: antes se rehusaba) certificado sin cruce hasta
                # `previo`; lo que sigue se calcula bajo demanda
                return {"flip": [], "t_fin": previo, "estados": est, "equiv": equiv,
                        "horizonte": None, "sigue": True}
            if vueltas:
                with con_precision():
                    fin_busca = t + 2 * (fin_busca - t)
        vueltas += 1
        while previo < fin_busca:
            with con_precision():
                tj = min(previo + paso(float(previo - t)), fin_busca)
            h_tj = [h(tj) for h in hs]
            # 2026-11-08: el intervalo entero se certifica (cota de |h'| y |h''|):
            # un cambio que entra y sale entre dos muestras ya no se pierde
            mejores = []
            for k, h in enumerate(hs):
                b = h.primer_cruce(previo, tj, h_prev[k], h_tj[k])
                if b is not None:
                    mejores.append((b, (diodos[k][0], diodos[k][4])))
            if mejores:
                t1 = min(b for b, _d in mejores)
                with con_precision():
                    flip = _sin_repetir([d for b, d in sorted(mejores, key=lambda z: z[0])
                                         if b - t1 <= Decimal("1e-40") * max(Decimal(1), abs(t1))])
                return {"flip": flip, "t_fin": t1, "estados": est, "equiv": equiv,
                        "horizonte": None if horizonte is None else fin_busca - t}
            previo, h_prev = tj, h_tj
        if fin is not None:
            return {"flip": [], "t_fin": fin, "estados": est, "equiv": equiv,
                    "horizonte": horizonte}
