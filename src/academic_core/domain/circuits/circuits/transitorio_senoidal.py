# SPDX-License-Identifier: MIT
"""CI-2: transitorio de primer orden con fuente sinusoidal (límite 2).

Levanta el límite 2 de `docs/labs/CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md`
**solo dentro del alcance siguiente** (todo lo demás se rehúsa en voz alta):

* un único almacenador (C o L) **tras reducir** serie y paralelo (N
  condensadores o N bobinas, anidados, sin tope de N; `reduccion_almacenadores.py`)
  y un único tramo que empieza en t = 0. La impedancia del equivalente se
  contrasta con la del grupo original en el MNA de alterna;
* fuentes V/I independientes DC (sin `wave` o `wave` de tipo `dc`) y
  sinusoidales (`wave` de tipo `sine`), todas a **la misma frecuencia**;
  `td` se trata, igual que en `solve_transient`, como un desfase puro
  `va·sin(ω(t − td))` válido para todo t ≥ 0 (no es un retardo de
  arranque). Desde 2026-11-07, `step`/`pulse` pasan a `transitorio_ondas`
  (a trozos) y varias frecuencias o almacenadores a `transitorio_general`;
* red lineal sin dependientes no resolubles por el Thevenin certificado.

Método (superposición + tres constantes generalizadas)::

    x(t) = x_dc + Re[ P·e^{jωt} ] + (x(0+) − x_ss(0))·e^{−t/τ},   t ≥ 0

* `x_dc`: permanente DC con cada senoide reducida a su offset `vo`
  (reutiliza `_permanente` de `transitorio.py`).
* `P`: fasor del almacenador con las fuentes DC a cero y cada senoide como
  `va·sin(ωt) = va·cos(ωt − 90°)`, resuelto por `solve_ac` (MNA complejo).
* `τ`: `Rth·C` o `L/Rth` con el Thevenin certificado (fuentes anuladas).
* `x_ss(0) = x_dc + Re P`.

Aritmética: τ, x_dc y x(0+) son exactos (`Fraction`); ω, P y las funciones
trigonométricas/exponencial van en Decimal de 50 dígitos (π no es racional,
por eso este camino no es el de `laplace.py`).

Verificación (falla cerrado): la fórmula se contrasta, antes de
devolverse, con `solve_transient` (regla trapezoidal, mismo circuito, mismas
fuentes y `ic = x(0+)`) en la rejilla del paso. Si se aparta más de
1·10⁻³ del pico, se lanza `InvarianteRota` y la fórmula no se muestra.
Esa verificación comparte con la fórmula la topología pero no el método
(EDO integrada paso a paso frente a solución cerrada).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.ac.solution import ACStatus
from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, OrdenSuperior, _D, _permanente, _redes_elemento, _reduce_tramos,
    _rth_vista, _solo_uno, Tramo,
)
from academic_core.domain.circuits.math.linsolve.problem import NumericMode
from academic_core.domain.circuits.math.trig import (
    decimal_cos, decimal_pi, decimal_sin, make_context,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity

__all__ = ["SolucionSenoidal", "solve_transitorio_senoidal"]

#: pasos máximos del gemelo numérico: **presupuesto de verificación**, no tope
#: del motor (la fórmula exacta vale en todo t; esto decide cuánto de ella se
#: contrasta con `solve_transient`, unos 3 periodos). El 2026-11-08 se probó a
#: quitarlo con paso adaptativo y el fichero de pruebas pasó de 1,5 a > 13 min
_PASOS_MAX = 2400
#: desvío máximo admitido frente al numérico, relativo al pico
_TOL_NUMERICA = Decimal("1e-3")


@dataclass
class SolucionSenoidal:
    elemento: str          # "C1" / "L1"
    tipo: str              # "C" | "L"
    unidad_x: str          # "V" | "A"
    freq: Decimal          # Hz
    omega: Decimal         # rad/s
    rth: Fraction
    tau: Fraction
    x0: Fraction           # x(0+)
    x_dc: Fraction         # permanente DC (senoides reducidas a su offset)
    fasor_re: Decimal      # P = fasor_re + j·fasor_im, convención e^{+jωt}
    fasor_im: Decimal
    x_ss0: Decimal         # x_ss(0) = x_dc + Re P
    formula: str
    traza: Traza = field(default_factory=Traza)
    #: el grupo reducido («C1 ∥ C2»); None si no hubo reducción
    reduccion: str | None = None
    #: False si x(t) es la del equivalente, no la del elemento pedido
    x_es_de_ref: bool = True

    def permanente(self, t) -> Decimal:
        """x_ss(t) = x_dc + Re[P·e^{jωt}] (solo el régimen permanente)."""
        td = self._tiempo(t)
        with con_precision():
            ctx = make_context()
            wt = self.omega * td
            c, s = decimal_cos(wt, ctx), decimal_sin(wt, ctx)
            return _frac(self.x_dc) + self.fasor_re * c - self.fasor_im * s

    def evalua(self, t) -> Decimal:
        """x(t), t ≥ 0, en Decimal de 50 dígitos."""
        td = self._tiempo(t)
        with con_precision():
            tau = _frac(self.tau)
            libre = (_frac(self.x0) - self.x_ss0) * (-td / tau).exp()
            return self.permanente(td) + libre

    @staticmethod
    def _tiempo(t) -> Decimal:
        if isinstance(t, float):
            raise EntradaInvalida(
                f"t llegó como float ({t!r}); el dominio calcula exacto")
        td = _D(t)
        if td < 0:
            raise EntradaInvalida(f"t = {t} < 0: el tramo empieza en 0")
        return td


def _frac(x: Fraction) -> Decimal:
    return Decimal(x.numerator) / Decimal(x.denominator)


def _a_decimal(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, Fraction):
        return _frac(x)
    return Decimal(x)


def _wave(c: Component):
    return (c.parameters or {}).get("wave")


class _FrecuenciasDistintas(UnsupportedElementError):
    """Senoides a varias ω: las resuelve `transitorio_general` por superposición."""


def _clasifica(circuito: Circuit) -> tuple[Decimal, list[str]]:
    """Frecuencia común y refs de las senoides; rehúsa el resto."""
    freq: Decimal | None = None
    senos: list[str] = []
    for c in circuito.components:
        t = c.type.upper()
        if t in ("D", "Q", "M", "J"):
            raise UnsupportedElementError(
                f"{c.ref} no lineal: sin transitorio senoidal por fórmula")
        w = _wave(c)
        if w is None:
            continue
        if t not in ("V", "I"):
            raise EntradaInvalida(f"{c.ref}: 'wave' solo en fuentes V/I")
        wt = str(w.get("type", "")).lower()
        if wt == "dc":
            continue
        if wt != "sine":
            raise UnsupportedElementError(
                f"{c.ref}: onda {wt!r} fuera de alcance (dc, sine, step, pulse)")
        if freq is None:
            freq = w["freq"]
        elif w["freq"] != freq:
            raise _FrecuenciasDistintas(
                f"{c.ref}: senoides a frecuencias distintas "
                f"({freq} y {w['freq']} Hz): sin superposición en frecuencia")
        senos.append(c.ref.upper())
    if not senos or freq is None:
        raise EntradaInvalida(
            "sin fuente sinusoidal: para excitación DC usa solve_transitorio")
    return freq, senos


def _copia(circuito: Circuit, nombre: str, modo: str,
           activa: str | None = None) -> Circuit:
    """`modo`: 'dc' (senoide→offset vo) o 'ac' (todo a 0 salvo la senoide
    `activa`, que vale `va`)."""
    out = Circuit(f"{circuito.name}-{nombre}")
    for c in circuito.components:
        w = _wave(c)
        es_sin = w is not None and str(w.get("type", "")).lower() == "sine"
        if c.type.upper() in ("V", "I"):
            params = {k: v for k, v in (c.parameters or {}).items()
                      if k != "wave"}
            if modo == "dc":
                valor = w["vo"] if es_sin else c.value
            elif es_sin and c.ref.upper() == activa:
                valor = w["va"]
            else:
                valor = Quantity(Decimal(0),
                                 w["va"].unit if es_sin else c.value.unit)
            out.add(Component(c.ref, c.type, valor, dict(c.pins), params,
                              dict(c.metadata or {})))
        else:
            out.add(c)
    out.nets.update(circuito.nets)
    return out


def _fasor_almacenador(circuito_ac: Circuit, freq: Decimal, tipo: str,
                       ref: str, redes: list) -> tuple[Decimal, Decimal]:
    """P (convención coseno) del almacenador con la senoide como `va∠0`."""
    sol = solve_ac(circuito_ac, f"{freq} Hz", NumericMode.HIGH_PRECISION)
    if sol.status != ACStatus.SOLVED:
        raise InvarianteRota(
            f"el AC no resuelve: {sol.status} ({sol.diagnostics})")
    if tipo == "C":
        va = vb = None
        for n in sol.node_voltages:
            if n.node == redes[0]:
                va = n.phasor
            if n.node == redes[1]:
                vb = n.phasor
        # el nodo de tierra no figura en la lista: vale 0
        ra = (_a_decimal(va.re), _a_decimal(va.im)) if va else (
            Decimal(0), Decimal(0))
        rb = (_a_decimal(vb.re), _a_decimal(vb.im)) if vb else (
            Decimal(0), Decimal(0))
        re, im = ra[0] - rb[0], ra[1] - rb[1]
    else:
        i = sol.current_of(ref)
        if i is None:
            raise InvarianteRota(f"el AC no da la corriente de {ref}")
        re, im = _a_decimal(i.re), _a_decimal(i.im)
    # va·sin(ωt) = va·cos(ωt − 90°): fasor ×(−j):  (re + j·im)(−j) = im − j·re
    return im, -re


def solve_transitorio_senoidal(circuito: Circuit, ref: str,
                               estado: EstadoInicial,
                               traza: Traza | None = None,
                               verifica: bool = True) -> SolucionSenoidal:
    """x(t), t ≥ 0, de un circuito de primer orden con fuente(s) senoidal(es).

    `verifica=False` existe solo para que las pruebas de mutación puedan
    medir qué atrapa cada capa; el uso normal es con verificación.
    """
    traza = Traza() if traza is None else traza
    original, estado_original = circuito, estado
    from academic_core.domain.circuits.circuits.transitorio_ondas import (
        ONDAS_A_TROZOS, a_tramos, hay_ondas,
    )
    if hay_ondas([Tramo(circuito, Fraction(0), None)], ONDAS_A_TROZOS + ("sffm", "am")):
        # 2026-11-07: step/pulse/pwl/exp (con o sin senoides) se resuelven a trozos;
        # el SFFM, por su serie de Bessel
        traza.anade("CLASSIFY", "TRES_CONSTANTES", "hay ondas step, pulse, pwl, exp, sffm o am",
                    motivo="pasa al transitorio a trozos (Laplace + fasores)")
        return a_tramos([Tramo(circuito, Fraction(0), None)], ref, estado, traza,
                        verifica=verifica)
    red = _reduce_tramos([Tramo(circuito, Fraction(0), None)], ref, estado, traza)
    circuito, estado = red.tramos[0].circuito, red.estado
    tipo, redes, valor = _redes_elemento(circuito, ref)
    try:
        _solo_uno(circuito, ref)
        freq, senos = _clasifica(circuito)
    except (OrdenSuperior, _FrecuenciasDistintas) as exc:
        # 2026-11-07: más de un almacenador, o senoides a varias frecuencias:
        # régimen senoidal por fasores + Laplace con el estado de todos
        traza.anade("CLASSIFY", "TRES_CONSTANTES", "no es de primer orden a una ω",
                    despues=str(exc), motivo="pasa al transitorio senoidal general")
        from academic_core.domain.circuits.circuits.transitorio_general import (
            senoidal_orden_n,
        )
        return senoidal_orden_n(original, ref, estado_original, traza, verifica)
    if freq <= 0:
        raise EntradaInvalida(f"frecuencia {freq} Hz no positiva")
    _mismo_previo(estado, ref, tipo, valor, redes)
    unidad = "V" if tipo == "C" else "A"
    with con_precision():
        omega = Decimal(2) * decimal_pi(make_context()) * freq
    traza.anade("ASSUME", "TRES_CONSTANTES",
                f"senoides {', '.join(senos)} a f = {freq} Hz "
                f"(ω = {omega} rad/s)",
                motivo="alcance declarado: una frecuencia, un tramo en t = 0, td = desfase")

    rth = _rth_vista(circuito, ref, redes, traza)
    tau = rth * valor if tipo == "C" else valor / rth
    if tau == 0:
        raise EntradaInvalida("τ = 0")
    if tau < 0:
        traza.anade("ASSUME", "TRES_CONSTANTES",
                    f"Rth negativa: τ = {tau} s",
                    motivo="se sigue, pero el transitorio diverge")

    if estado.kind == "valor":
        x0 = estado.valor
    else:
        x0 = _permanente(estado.circuito_previo, tipo, ref, redes, traza,
                         "previo")
    traza.anade("ASSUME", "TRES_CONSTANTES", f"x(0+) = {x0}",
                motivo="continuidad de V_C / I_L en t = 0")

    x_dc = _permanente(_copia(circuito, "dc", "dc"), tipo, ref, redes, traza,
                       "DC de las senoides (offset vo)")
    p_re = p_im = Decimal(0)
    for c in circuito.components:
        if c.ref.upper() not in senos:
            continue
        td = _wave(c)["td"]
        a_re, a_im = _fasor_almacenador(
            _copia(circuito, "ac", "ac", c.ref.upper()), freq, tipo, ref,
            redes)
        # va·sin(ω(t−td)) = Re[va·e^{−j(π/2+ω·td)}·e^{jωt}]; _fasor_almacenador
        # ya aplica −j (π/2), aquí solo el giro e^{−jω·td}
        with con_precision():
            ctx = make_context()
            g = omega * td
            cg, sg = decimal_cos(g, ctx), decimal_sin(g, ctx)
            p_re += a_re * cg + a_im * sg
            p_im += a_im * cg - a_re * sg
    with con_precision():
        x_ss0 = _frac(x_dc) + p_re
        signo = "−" if p_im < 0 else "+"
        formula = (f"x(t) = {x_dc} + Re[({p_re} {signo} j{abs(p_im)})"
                   f"·e^(jωt)] + "
                   f"({x0} − {x_ss0})·e^(−t/{tau}),  ω = {omega}")
    traza.anade("SOLVE", "TRES_CONSTANTES",
                f"τ = {tau} s, x_dc = {x_dc}, P = {p_re} + j{p_im}",
                despues=formula,
                motivo="superposición: permanente DC + fasor + libre")
    sol = SolucionSenoidal(ref, tipo, unidad, freq, omega, rth, tau, x0,
                           x_dc, p_re, p_im, x_ss0, formula, traza,
                           red.texto, red.x_es_de_ref)
    if verifica:
        _verifica_numerico(circuito, sol)
    return sol


def _mismo_previo(estado: EstadoInicial, ref: str, tipo: str, valor, redes
                  ) -> None:
    if estado.kind != "permanente":
        return
    tp, rp, vp = _redes_elemento(estado.circuito_previo, ref)
    if tp != tipo or vp != valor or rp != redes:
        raise EntradaInvalida(
            f"el circuito previo tiene {ref} en {rp} y el actual en {redes}: "
            f"la continuidad exige el mismo almacenador en los mismos nodos")


def _verifica_numerico(circuito: Circuit, sol: SolucionSenoidal) -> None:
    """La fórmula contra `solve_transient` (TR) con las mismas fuentes."""
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    from academic_core.domain.circuits.units import parse_unit
    tipo, ref = sol.tipo, sol.elemento
    gemelo = Circuit(f"{circuito.name}-num")
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            gemelo.add(Component(
                c.ref, c.type, c.value, dict(c.pins),
                {**(c.parameters or {}),
                 "ic": Quantity(_frac(sol.x0),
                                parse_unit(sol.unidad_x))},
                dict(c.metadata or {})))
        else:
            gemelo.add(c)
    with con_precision():
        periodo = Decimal(1) / sol.freq
        tau = abs(_frac(sol.tau))
        h = min(periodo / 800, tau / 20)
        dur = min(max(2 * periodo, min(5 * tau, 20 * periodo)),
                  _PASOS_MAX * h)
    cfg = TransientConfig(
        method="TR", tstop=dur, h_init=h, h_min=h, h_max=h,
        reltol=Decimal("1e-9"), abstol=Decimal("1e-12"), adaptive=False)
    num = solve_transient(gemelo, cfg)
    if num.status != TransientStatus.COMPLETED:
        raise InvarianteRota(
            f"el numérico no completa la verificación: {num.status} "
            f"({'; '.join(num.diagnostics)})")
    a, b = _redes_elemento(circuito, ref)[1]
    va = num.node_trajectory(a) or ()
    vb = num.node_trajectory(b) or ()
    ic = num.inductor_current(ref) if tipo == "L" else None
    pares = []
    for j, t in enumerate(num.times):
        xn = (va[j] - vb[j]) if tipo == "C" else ic[j]
        pares.append((sol.evalua(t), xn))
    if not pares:
        raise InvarianteRota("el numérico no devolvió muestras")
    escala = max(max(abs(xa), abs(xn)) for xa, xn in pares)
    escala = max(escala, Decimal("1e-30"))
    peor = max(abs(xa - xn) / escala for xa, xn in pares)
    if peor > _TOL_NUMERICA:
        raise InvarianteRota(
            f"la fórmula se aparta del numérico ({peor}): no se muestra")
    sol.traza.anade("VERIFY", "TRES_CONSTANTES",
                    "fórmula contra transitorio numérico (TR)",
                    despues=f"peor desvío relativo al pico {peor}, "
                            f"{len(pares)} muestras",
                    motivo="misma red, mismas fuentes, ic = x(0+)")
