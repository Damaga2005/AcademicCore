# SPDX-License-Identifier: MIT
"""CI-2 (L2): **gran señal** en régimen permanente: media, eficaz, armónicos y
distorsión de una salida de un circuito con no lineales y fuentes periódicas.

`fasores.solve_fasorial_multi` con no lineales da la **pequeña señal** alrededor
del punto de trabajo y rehúsa una onda sobre un diodo («armónicos que se
mezclan»). Aquí está la gran señal, por cinco caminos (todos numéricos y
rotulados `exacto = False`):

* **"caracteristica"** (decimoséptima tanda): diodos a tramos, una fuente `sine`,
  sin almacenadores. Con el estado de los diodos fijo la red es lineal: la salida
  es afín en la entrada, x = α + β·vi, entre dos rupturas (`tramos._recorre`, α y β
  exactos por el DC completo en `Fraction`). Con vi = vo + va·sin φ, cada ruptura
  corta el periodo en φ = asin((b − vo)/va) y π − asin(…), y en cada trozo
  x = A + B·sin φ: media, eficaz y coeficientes salen de **primitivas en forma
  cerrada**. Numérico solo por π, asin y senos (50 cifras) y por las rupturas
  (DC de CI-1, 28 cifras, que entran al cuadrado: la salida es continua en ellas).
* **"muestreo"** (decimoctava tanda): sin almacenadores, cualquier número de
  fuentes con ondas periódicas de periodo común (`sine`, `pulse` y `pwl` que se
  repiten, `sffm`, `am`; `transitorio_periodico.plan_periodico`). En cada t la red
  es resistiva: su DC con las fuentes a su valor da la salida. Con diodos a
  tramos, `tramos.solve_piecewise` decide el estado (único, o se rehúsa) y el DC
  es exacto; los cambios de estado se localizan por bisección (10⁻⁴⁴ del periodo)
  y la característica tiene que ser continua en ellos. Con diodos de Shockley o
  transistores (Q, M, J), el DC es el Newton de CI-9 (RTOL 10⁻⁹ por su criterio de
  parada; **la unicidad del punto de trabajo no se demuestra**). Los coeficientes
  salen por Gauss-Legendre **adaptativo** (dos órdenes por panel que tienen que
  coincidir; si no, el panel se parte; con tope de profundidad, falla cerrado).
* **"transitorio"** (decimoséptima, generalizado en la decimoctava): diodos a
  tramos con almacenadores. El transitorio con diodos sobre un tramo sin final
  cierra el régimen periódico (`transitorio_periodico`, cierre numérico a 10⁻²⁵);
  ahora con cualquier número de fuentes periódicas, de C y L y de diodos, y con
  **subarmónicos** (el régimen se repite cada q periodos de la fuente: la
  fundamental del informe es f/q). Los coeficientes, por Gauss-Legendre por trozos
  (cada trozo es analítico), con dos órdenes que tienen que coincidir.
* **"transitorio_estado"** (decimoctava tanda): lo mismo con una salida que no es
  variable de estado (un nudo o un par de nudos): un transitorio por almacenador
  y, en cada t, el DC de la red del instante (cada C como una V, cada L como una
  I, las fuentes a su valor y cada diodo en el estado que decidió el transitorio).
* **"tiro"** (decimoctava tanda): Shockley o transistores **con** almacenadores.
  Tiro sobre el mapa de un periodo, P(x₀) = x(T), integrado por `solve_transient`
  (TR a paso fijo), con Newton y jacobiano por diferencias; la órbita tiene que
  ser estable (radio espectral del jacobiano < 1; si no, el régimen no es ese y se
  rehúsa). Se repite con el paso a la mitad y los coeficientes de las dos
  resoluciones tienen que coincidir a `TOL_TIRO`: el error del integrador es
  O(h²) y se **estima**, no se acota.

Falla cerrado: una característica discontinua (histéresis), un estado de partida
o un estado de los diodos no único, una salida que la red no fija, el contraste
con `solve_piecewise` (camino "caracteristica"), los dos órdenes de cuadratura que
no coinciden, el tiro que no converge o da una órbita inestable.

Fuera: ondas que no se repiten (`exp`, `step`, `pwl` sin `r`, un pulso sin
periodo: no hay régimen periódico, salvo que acaben constantes), una mezcla de
diodos a tramos con Shockley o transistores, y con transistores o Shockley y
almacenadores, los subarmónicos (la órbita de periodo T inestable se rehúsa).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import Quantity, parse_unit

__all__ = ["Armonico", "InformeGranSenal", "solve_gran_senal"]


@dataclass(frozen=True)
class Armonico:
    """El armónico k: `a·cos(kφ) + b·sin(kφ)`, φ = 2πf·(t − td)."""

    k: int
    a: Decimal
    b: Decimal

    @property
    def amplitud(self) -> Decimal:
        with con_precision():
            return (self.a * self.a + self.b * self.b).sqrt()


@dataclass
class InformeGranSenal:
    """x(t) = media + Σ_k [a_k·cos(kφ) + b_k·sin(kφ)], φ = 2πf·(t − td)."""

    ref_entrada: str                # las fuentes con onda, separadas por comas
    salida: str
    #: Hz, la fundamental del régimen: 1/(q·T), T el periodo común de las fuentes
    frecuencia: Decimal
    td: Decimal                     # origen de fase: φ = 2π·frecuencia·(t − td)
    media: Decimal
    eficaz: Decimal                 # del periodo entero (no de la serie truncada)
    armonicos: tuple                # (Armonico, ...) k = 1..N
    #: "caracteristica" | "muestreo" | "transitorio" | "transitorio_estado" | "tiro"
    metodo: str
    #: sin almacenadores: ((vi_desde, vi_hasta, estados, α, β), ...) en Fraction
    tramos: tuple = ()
    detalle: str = ""
    #: con almacenadores: discrepancia entre los dos órdenes de cuadratura
    error_estimado: Decimal | None = None
    exacto: bool = False
    traza: Traza = field(default_factory=Traza)
    _onda: object = None
    #: el régimen se repite cada q periodos de las fuentes (q > 1: subarmónico)
    q: int = 1
    #: el periodo común de las fuentes (s)
    periodo_fuentes: Decimal | None = None

    @property
    def distorsion(self) -> Decimal | None:
        """THD = √(Σ_{k≥2} c_k²)/c_1, con **todos** los armónicos: por Parseval,
        Σ_{k≥2} c_k² = 2·(eficaz² − media²) − c_1². None si no hay fundamental."""
        with con_precision():
            c1 = self.armonicos[0].amplitud if self.armonicos else Decimal(0)
            if c1 == 0:
                return None
            resto = 2 * (self.eficaz ** 2 - self.media ** 2) - c1 * c1
            # un seno puro deja ~10⁻⁵⁰ de cualquier signo
            return (max(resto, Decimal(0))).sqrt() / c1

    def evalua(self, t) -> Decimal:
        """x(t) del régimen (la onda, no la serie truncada)."""
        if isinstance(t, float):
            raise EntradaInvalida(f"t llegó como float ({t!r}); el dominio calcula exacto")
        return self._onda(t)

    def serie(self, t) -> Decimal:
        """La serie truncada en los armónicos calculados."""
        from academic_core.domain.circuits.math.trig import (
            decimal_cos, decimal_pi, decimal_sin, make_context,
        )
        if isinstance(t, float):
            raise EntradaInvalida(f"t llegó como float ({t!r}); el dominio calcula exacto")
        with con_precision():
            ctx = make_context()
            tt = Fraction(t)
            phi = 2 * decimal_pi(ctx) * self.frecuencia * (
                Decimal(tt.numerator) / Decimal(tt.denominator) - self.td)
            return self.media + sum((h.a * decimal_cos(h.k * phi, ctx)
                                     + h.b * decimal_sin(h.k * phi, ctx)
                                     for h in self.armonicos), Decimal(0))


# --------------------------------------------------------------------------- #
# Entrada
# --------------------------------------------------------------------------- #

def _fuentes_onda(circuito: Circuit) -> list:
    """[(componente, spec)] de las fuentes con onda que no es DC, por ref."""
    from academic_core.domain.circuits.circuits.transitorio_ondas import _spec
    out = []
    for c in circuito.components:
        if c.type.upper() in ("V", "I") and (c.parameters or {}).get("wave") is not None:
            s = _spec(c)
            if s["type"] != "dc":
                out.append((c, s))
    if not out:
        raise EntradaInvalida("sin fuente con onda no hay régimen de gran señal (es un DC)")
    return sorted(out, key=lambda cs: cs[0].ref.upper())


def _seno_unico(fuentes: list):
    """(componente, spec) si la única fuente con onda es un `sine` (camino cerrado)."""
    if len(fuentes) != 1 or fuentes[0][1]["type"] != "sine":
        return None
    c, s = fuentes[0]
    if s["va"] == 0:
        raise EntradaInvalida(f"{c.ref}: amplitud 0: no hay señal")
    return c, s


def _periodo(circuito: Circuit) -> tuple:
    """(t_p, T): desde t_p todas las ondas se repiten con el periodo común T."""
    from academic_core.domain.circuits.circuits.transitorio_periodico import plan_periodico
    plan = plan_periodico(circuito, Decimal(0), None, con_senos=True)
    if plan is None:
        raise EntradaInvalida("las ondas no se repiten con un periodo común: sin régimen "
                              "periódico")
    t_p, periodo, _ = plan
    return t_p, periodo


def _origen(fuentes: list) -> Decimal:
    """El origen de fase: el `td` común si todas las fuentes con onda son `sine` con
    el mismo; si no, t = 0."""
    if all(s["type"] == "sine" for _c, s in fuentes):
        tds = {s["td"] for _c, s in fuentes}
        if len(tds) == 1:
            return tds.pop()
    return Decimal(0)


def _instante(circuito: Circuit, fuentes: list, t: Decimal) -> Circuit:
    """La red con cada fuente con onda en DC a su valor en t."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.transient import _wave_value
    with con_precision():
        ctx = make_context()
        valores = [(c.ref, _wave_value(s, Decimal(c.value.to_base()) if c.value is not None
                                       else Decimal(0), t, ctx)) for c, s in fuentes]
    out = circuito
    for ref, v in valores:
        out = _con_valor(out, ref, v)
    return out


def _lee_numerico(dc, salida):
    """La salida en un DC de Newton (Decimal; tierra a 0)."""
    def v(n):
        return Decimal(0) if str(n) == "0" else dc.tension(str(n))
    if isinstance(salida, (tuple, list)):
        a, b = v(salida[0]), v(salida[1])
        return None if a is None or b is None else a - b
    return v(salida)


def _con_valor(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    """El circuito con la fuente `ref` en DC a `valor` (unidad base), sin su onda."""
    out = Circuit(circuito.name)
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            pars = {k: v for k, v in (c.parameters or {}).items() if k != "wave"}
            out.add(Component(c.ref, c.type,
                              Quantity(valor, parse_unit("V" if c.type.upper() == "V" else "A")),
                              dict(c.pins), pars))
        else:
            out.add(c)
    out.nets.update(circuito.nets)
    return out


def _lee(dc, salida) -> Fraction | None:
    """La salida en un DC completo: un nudo o la diferencia (a, b)."""
    if isinstance(salida, (tuple, list)):
        a, b = salida
        return dc.valor({f"V({a})": 1, f"V({b})": -1})
    return dc.valor({f"V({salida})": 1})


def _nombre(salida) -> str:
    return f"{salida[0]}−{salida[1]}" if isinstance(salida, (tuple, list)) else str(salida)


def _dec(x: Fraction) -> Decimal:
    with con_precision():
        return Decimal(x.numerator) / Decimal(x.denominator)


# --------------------------------------------------------------------------- #
# Sin almacenadores: característica afín a trozos y primitivas cerradas
# --------------------------------------------------------------------------- #

def _afin(circuito: Circuit, modelos: dict, ref: str, salida, est: dict, x: Decimal) -> tuple:
    """(α, β) exactos de la salida con el estado `est` fijo: x = α + β·vi."""
    from academic_core.domain.circuits.circuits.dc_completo import (
        SinSolucionDC, resuelve_dc_completo,
    )
    from academic_core.domain.circuits.circuits.tramos import _equivalente
    vals = []
    for vi in (x, x + 1):
        equiv, _s = _equivalente(_con_valor(circuito, ref, vi), modelos, est)
        equiv.nets.update(circuito.nets)
        try:
            v = _lee(resuelve_dc_completo(equiv), salida)
        except (SinSolucionDC, KeyError) as exc:
            raise EntradaInvalida(f"la salida {_nombre(salida)} no se resuelve en el estado "
                                  f"{est}: {exc}") from exc
        if v is None:
            raise EntradaInvalida(f"la red no fija la salida {_nombre(salida)} en el estado {est}")
        vals.append(Fraction(v))
    beta = vals[1] - vals[0]
    return vals[0] - beta * Fraction(x), beta


def _primitivas(k: int, phi: Decimal, ctx) -> tuple:
    """Las primitivas en φ de (cos kφ, sin kφ, sin φ·cos kφ, sin φ·sin kφ), k ≥ 1."""
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin
    c, s = decimal_cos, decimal_sin
    p_cos = s(k * phi, ctx) / k
    p_sin = -c(k * phi, ctx) / k
    if k == 1:
        p_s_cos = -c(2 * phi, ctx) / 4
        p_s_sin = phi / 2 - s(2 * phi, ctx) / 4
    else:
        p_s_cos = -c((1 + k) * phi, ctx) / (2 * (1 + k)) - c((1 - k) * phi, ctx) / (2 * (1 - k))
        p_s_sin = s((k - 1) * phi, ctx) / (2 * (k - 1)) - s((k + 1) * phi, ctx) / (2 * (k + 1))
    return p_cos, p_sin, p_s_cos, p_s_sin


def _sin_memoria(circuito: Circuit, modelos: dict, fuente, spec: dict, salida,
                 n_arm: int, traza: Traza) -> InformeGranSenal:
    from academic_core.domain.circuits.circuits import tramos as TR
    from academic_core.domain.circuits.math.trig import (
        decimal_asin, decimal_cos, decimal_pi, decimal_sin, make_context,
    )
    ref = fuente.ref.upper()
    vo, va = spec["vo"], spec["va"]
    with con_precision():
        lo, hi = vo - abs(va), vo + abs(va)
    base = _con_valor(circuito, ref, lo)
    pw = TR.solve_piecewise(base, modelos, traza)
    if pw.solucion is None or pw.alternativas:
        raise EntradaInvalida(
            f"en vi = {lo} el estado de los diodos no es único ({pw.alternativas} "
            "alternativa(s)): sin característica de la que partir")
    try:
        rupturas = TR._recorre(base, modelos, ref, lo, hi, dict(pw.estados))
    except TR._SinRecorrido as exc:
        raise EntradaInvalida(f"la característica no se recorre de {lo} a {hi}: {exc}") from exc
    cortes = [Fraction(r.valor) for r in rupturas]
    estados = [dict(pw.estados)] + [dict(r.despues) for r in rupturas]
    bordes = [Fraction(lo)] + cortes + [Fraction(hi)]
    afines = []
    for j, est in enumerate(estados):
        medio = _dec((bordes[j] + bordes[j + 1]) / 2)
        afines.append(_afin(base, modelos, ref, salida, est, medio))
    # continuidad en cada ruptura: si salta, hay histéresis (o una ruptura mal
    # localizada) y el recorrido de abajo arriba no es el régimen
    for j, b in enumerate(cortes):
        izq = afines[j][0] + afines[j][1] * b
        der = afines[j + 1][0] + afines[j + 1][1] * b
        escala = max(Fraction(1), abs(izq), abs(der))
        if abs(izq - der) > escala / 10 ** 18:
            raise EntradaInvalida(
                f"la característica salta en vi = {_dec(b)} ({_dec(izq)} frente a "
                f"{_dec(der)}): con histéresis el recorrido de abajo arriba no es el "
                "régimen periódico; va por el transitorio")
    traza.anade("FORMULATE", "GRAN_SEÑAL", f"característica {_nombre(salida)}({ref}) a tramos",
                despues=f"{len(estados)} tramo(s) afín(es), {len(cortes)} ruptura(s) en "
                        f"[{lo}, {hi}]",
                motivo="con el estado de los diodos fijo la red es lineal en la entrada")

    def indice(vi: Fraction) -> int:
        return sum(1 for b in cortes if b <= vi)

    with con_precision():
        ctx = make_context()
        pi = decimal_pi(ctx)
        angulos = {Decimal(0), 2 * pi}
        for b in cortes:
            s = (_dec(b) - vo) / va
            if abs(s) >= 1:
                continue
            a1 = decimal_asin(s, ctx)
            angulos.add(a1 if a1 >= 0 else a1 + 2 * pi)
            angulos.add(pi - a1)
        angulos = sorted(angulos)
        trozos = []          # (φ0, φ1, A, B): x = A + B·sin φ
        for p0, p1 in zip(angulos, angulos[1:]):
            if p1 - p0 <= Decimal("1e-45"):
                continue
            vi_m = vo + va * decimal_sin((p0 + p1) / 2, ctx)
            alfa, beta = afines[indice(Fraction(vi_m))]
            trozos.append((p0, p1, _dec(alfa) + _dec(beta) * vo, _dec(beta) * va))
        media = Decimal(0)
        cuad = Decimal(0)
        for p0, p1, A, B in trozos:
            media += A * (p1 - p0) - B * (decimal_cos(p1, ctx) - decimal_cos(p0, ctx))
            cuad += (A * A * (p1 - p0)
                     - 2 * A * B * (decimal_cos(p1, ctx) - decimal_cos(p0, ctx))
                     + B * B * ((p1 - p0) / 2
                                - (decimal_sin(2 * p1, ctx) - decimal_sin(2 * p0, ctx)) / 4))
        media /= 2 * pi
        eficaz = (cuad / (2 * pi)).sqrt()
        arm = []
        for k in range(1, n_arm + 1):
            a = b = Decimal(0)
            for p0, p1, A, B in trozos:
                c1, s1, sc1, ss1 = _primitivas(k, p1, ctx)
                c0, s0, sc0, ss0 = _primitivas(k, p0, ctx)
                a += A * (c1 - c0) + B * (sc1 - sc0)
                b += A * (s1 - s0) + B * (ss1 - ss0)
            arm.append(Armonico(k, a / pi, b / pi))

    def onda(t) -> Decimal:
        with con_precision():
            tt = Fraction(t)
            phi = 2 * pi * spec["freq"] * (Decimal(tt.numerator) / Decimal(tt.denominator)
                                           - spec["td"])
            vi = vo + va * decimal_sin(phi, make_context())
            alfa, beta = afines[indice(Fraction(vi))]
            return _dec(alfa) + _dec(beta) * vi

    # segundo camino: en puntos del periodo, `solve_piecewise` decide el estado por
    # su cuenta (enumeración o LCP, no el recorrido) y la salida se recalcula con él
    peor = Decimal(0)
    for j in range(7):
        with con_precision():
            phi = 2 * pi * (Decimal(2 * j + 1) / 14)
            vi = vo + va * decimal_sin(phi, ctx)
            alfa, beta = afines[indice(Fraction(vi))]
            mio = _dec(alfa) + _dec(beta) * vi
        otro = TR.solve_piecewise(_con_valor(circuito, ref, vi), modelos)
        if otro.solucion is None:
            raise InvarianteRota(f"`solve_piecewise` no resuelve en vi = {vi}")
        # el valor, con el estado que decidió `solve_piecewise` (su `SolucionDC`
        # omite los nudos de las ramas que cuelgan, así que no se lee de ella)
        a2, b2 = _afin(base, modelos, ref, salida, dict(otro.estados), vi)
        v2 = a2 + b2 * Fraction(vi)
        with con_precision():
            d = abs(mio - _dec(v2))
            escala = max(Decimal(1), abs(mio))
        if d > escala * Decimal("1e-20"):
            raise InvarianteRota(
                f"la característica a tramos y `solve_piecewise` discrepan en vi = {vi}: "
                f"{mio} frente a {_dec(v2)}")
        peor = max(peor, d)
    traza.anade("VERIFY", "GRAN_SEÑAL", "característica contra `solve_piecewise` en 7 puntos",
                despues=f"peor diferencia {peor:.3E}",
                motivo="el estado decidido por enumeración en cada punto, no por el recorrido")
    return InformeGranSenal(
        ref, _nombre(salida), spec["freq"], spec["td"], media, eficaz, tuple(arm),
        "caracteristica",
        tuple((bordes[j], bordes[j + 1], estados[j], afines[j][0], afines[j][1])
              for j in range(len(estados))),
        "primitivas en forma cerrada sobre la característica afín a tramos; rupturas "
        "por el DC de CI-1 (28 cifras), que entran al cuadrado porque la salida es "
        "continua en ellas; π, asin y senos a 50 cifras",
        traza=traza, _onda=onda, periodo_fuentes=_dec(1 / Fraction(spec["freq"])))


# --------------------------------------------------------------------------- #
# Entrada pública
# --------------------------------------------------------------------------- #

def solve_gran_senal(circuito: Circuit, modelos: dict, salida, armonicos: int = 10,
                     traza: Traza | None = None, estado=None) -> InformeGranSenal:
    """Régimen permanente de **gran señal**: media, eficaz, armónicos (a_k, b_k) y
    distorsión de `salida` (ver el docstring del módulo para los cinco caminos).

    `modelos`: ref del diodo → `tramos.ModeloDiodo` (diodos a tramos); vacío o
    None si los no lineales son diodos de Shockley (`Is`, `n`, `Vt`) o transistores
    (Q, M, J). No se mezclan los dos tipos.

    `salida`: un nudo o un par `(a, b)` (tensión diferencial); con almacenadores,
    también la ref de un C o una L (su tensión o su corriente: una ref de
    almacenador se lee como tal antes que como nudo). `estado` (solo con
    almacenadores): el `EstadoInicial` desde el que se llega al régimen (por
    defecto, reposo; en el tiro, el arranque del Newton); el régimen puede
    depender de él si hay más de uno.
    """
    traza = Traza() if traza is None else traza
    if not isinstance(armonicos, int) or isinstance(armonicos, bool) or armonicos < 1:
        raise EntradaInvalida("`armonicos` es un entero ≥ 1")
    modelos = {str(k).upper(): v for k, v in (modelos or {}).items()}
    transistores = sorted(c.ref for c in circuito.components
                          if c.type.upper() in ("Q", "M", "J"))
    diodos = [c for c in circuito.components if c.type.upper() == "D"]
    shockley = sorted(c.ref for c in diodos if c.ref.upper() not in modelos)
    hay_alm = any(c.type.upper() in ("C", "L") for c in circuito.components)
    mixto = bool(modelos and (transistores or shockley))
    if mixto:
        sin = sorted(c.ref for c in diodos if c.ref.upper() not in modelos
                     and not {"Is", "n", "Vt"} <= set((c.parameters or {})))
        if sin:
            raise EntradaInvalida(f"diodos sin modelo: {sin} (ni a tramos en `modelos` ni "
                                  "Is, n, Vt de Shockley)")
    if not modelos and not transistores and not diodos:
        raise EntradaInvalida("sin diodos ni transistores la red es lineal: es "
                              "`solve_fasorial` o `solve_fasorial_multi`")
    if not modelos:
        sin = sorted(c.ref for c in diodos
                     if not {"Is", "n", "Vt"} <= set((c.parameters or {})))
        if sin:
            raise EntradaInvalida(f"diodos sin modelo: {sin} (ni a tramos en `modelos` ni "
                                  "Is, n, Vt de Shockley)")
    fuentes = _fuentes_onda(circuito)
    if not hay_alm and estado is not None:
        raise EntradaInvalida("sin almacenadores no hay estado inicial que dar")
    if mixto and hay_alm:
        # (vigésima tanda) antes se rehusaba: el tiro, con un transitorio numérico
        # que lleva los dos modelos (ver `_corre_mixto`)
        return _tiro(circuito, fuentes, salida, armonicos, traza, estado, modelos)
    if mixto:
        return _muestreo(circuito, modelos, fuentes, salida, armonicos, traza, mixto=True)
    if modelos:
        if hay_alm:
            return _con_memoria(circuito, modelos, fuentes, salida, armonicos, traza, estado)
        unico = _seno_unico(fuentes)
        if unico is not None:
            return _sin_memoria(circuito, modelos, unico[0], unico[1], salida, armonicos,
                                traza)
        return _muestreo(circuito, modelos, fuentes, salida, armonicos, traza)
    if hay_alm:
        return _tiro(circuito, fuentes, salida, armonicos, traza, estado)
    return _muestreo(circuito, {}, fuentes, salida, armonicos, traza)


# --------------------------------------------------------------------------- #
# Con almacenadores: cierre periódico del transitorio y cuadratura
# --------------------------------------------------------------------------- #

#: los dos órdenes de Gauss-Legendre por trozo; tienen que coincidir
ORDENES = (40, 56)
#: discrepancia máxima entre los dos órdenes, relativa al eficaz
TOL_CUADRATURA = Decimal("1e-25")

_GL: dict = {}


def _gauss_legendre(n: int) -> tuple:
    """Nudos y pesos de Gauss-Legendre en [−1, 1] a 60 cifras (Newton sobre P_n)."""
    import math
    if n in _GL:
        return _GL[n]
    with con_precision(60):
        xs, ws = [], []
        for i in range(1, n + 1):
            x = Decimal(repr(math.cos(math.pi * (i - 0.25) / (n + 0.5))))
            for _ in range(12):
                p0, p1 = Decimal(1), x
                for j in range(2, n + 1):
                    p0, p1 = p1, ((2 * j - 1) * x * p1 - (j - 1) * p0) / j
                dp = n * (x * p1 - p0) / (x * x - 1)
                dx = p1 / dp
                x -= dx
                if abs(dx) < Decimal("1e-58"):
                    break
            else:  # pragma: no cover - Newton sobre P_n converge desde ese arranque
                raise InvarianteRota(f"Gauss-Legendre de orden {n}: Newton no converge")
            p0, p1 = Decimal(1), x
            for j in range(2, n + 1):
                p0, p1 = p1, ((2 * j - 1) * x * p1 - (j - 1) * p0) / j
            dp = n * (x * p1 - p0) / (x * x - 1)
            xs.append(x)
            ws.append(2 / ((1 - x * x) * dp * dp))
    _GL[n] = (tuple(xs), tuple(ws))
    return _GL[n]


def _acumula(acc: list, peso: Decimal, v: Decimal, phi: Decimal, n_arm: int, ctx) -> None:
    """Suma peso·[x, x², x·cos kφ, x·sin kφ (k = 1..N)] a `acc`."""
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin
    acc[0] += peso * v
    acc[1] += peso * v * v
    for k in range(1, n_arm + 1):
        acc[2 * k] += peso * v * decimal_cos(k * phi, ctx)
        acc[2 * k + 1] += peso * v * decimal_sin(k * phi, ctx)


def _discrepancia(bajo: list, alto: list, escala: Decimal) -> Decimal:
    """Mayor diferencia entre dos vectores de `_acumula`, relativa a la escala (x² a
    la escala al cuadrado)."""
    with con_precision():
        err = max((abs(x - y) for i, (x, y) in enumerate(zip(bajo, alto)) if i != 1),
                  default=Decimal(0)) / escala
        return max(err, abs(bajo[1] - alto[1]) / (escala * escala))


def _resultado(total: list, periodo_fund: Decimal, n_arm: int) -> tuple:
    """(media, eficaz, armónicos) de las integrales sobre un periodo fundamental."""
    with con_precision():
        media = total[0] / periodo_fund
        eficaz = (max(total[1], Decimal(0)) / periodo_fund).sqrt()
        arm = tuple(Armonico(k, 2 * total[2 * k] / periodo_fund,
                             2 * total[2 * k + 1] / periodo_fund)
                    for k in range(1, n_arm + 1))
    return media, eficaz, arm


def _estado_por_defecto(alm: list, estado):
    from academic_core.domain.circuits.circuits import transitorio as T
    if estado is None:
        return T.EstadoInicial("valores", valores={r: Fraction(0) for r in alm})
    return estado


def _con_memoria(circuito, modelos, fuentes, salida, n_arm, traza, estado):
    from academic_core.domain.circuits.circuits import transitorio as T
    from academic_core.domain.circuits.circuits.transitorio_periodico import _Bloque
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    alm = sorted(c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L"))
    es_estado = isinstance(salida, str) and salida.upper() in alm
    if not es_estado and not isinstance(salida, (str, tuple, list)):
        raise EntradaInvalida(f"salida {salida!r}: un nudo, un par de nudos o la ref de un "
                              "C o una L")
    _t_p, periodo = _periodo(circuito)
    tref = _origen(fuentes)
    estado = _estado_por_defecto(alm, estado)
    refs = [salida.upper()] if es_estado else alm
    bloques = {}
    for r in refs:
        sol = T.solve_con_diodos([T.Tramo(circuito, Fraction(0), None)], r, modelos, estado,
                                 traza if r == refs[0] else Traza())
        cierre = sol.tramos[-1]
        bloque = cierre.terminos[0] if cierre.terminos else None
        if cierre.t_fin is not None or not isinstance(bloque, _Bloque):
            raise EntradaInvalida(
                "el transitorio no cierra un régimen periódico (sigue bajo demanda): sin "
                "periodo que analizar")
        bloques[r] = bloque
    b0 = bloques[refs[0]]
    q = len(b0.sols)
    with con_precision():
        if abs(b0.periodo - periodo) > Decimal("1e-40") * periodo:
            raise InvarianteRota(f"el periodo del cierre ({b0.periodo}) no es el de las "
                                 f"fuentes ({periodo})")
        periodo_fund = q * periodo

    def firma(b):
        return [[(T._D(tr.t_ini), T._D(tr.t_fin),
                  tuple(sorted((str(k).upper(), v) for k, v in tr.estados.items())))
                 for tr in s.tramos] for s in b.sols]

    for r in refs[1:]:
        b = bloques[r]
        if (len(b.sols) != q or abs(b.inicio - b0.inicio) > Decimal("1e-40") * periodo
                or firma(b) != firma(b0)):
            raise InvarianteRota(
                f"los transitorios de {refs[0]} y {r} no cierran el mismo régimen (bloque, "
                "inicio o secuencia de estados de los diodos): no se combinan")
    if q > 1:
        traza.anade("CLASSIFY", "GRAN_SEÑAL", f"subarmónico: el régimen se repite cada {q} "
                    "periodos de las fuentes",
                    despues=f"fundamental 1/({q}·T) = {1 / periodo_fund} Hz",
                    motivo="el espectro tiene rayas entre los armónicos de las fuentes; los "
                           "armónicos del informe son los de f/q")

    if es_estado:
        def valor(j, t, est):
            return b0.sols[j].evalua(t)
    else:
        def valor(j, t, est):
            red = _red_estado(circuito, fuentes, t,
                              {r: bloques[r].sols[j].evalua(t) for r in alm}, modelos, est)
            return _valor_red(red, salida, t)

    trozos = []
    for j, s in enumerate(b0.sols):
        for tr in s.tramos:
            est = {str(k).upper(): v for k, v in tr.estados.items()}
            trozos.append((j, T._D(tr.t_ini), T._D(tr.t_fin), est))

    def integra(n: int) -> list:
        xs, ws = _gauss_legendre(n)
        with con_precision():
            ctx = make_context()
            w0 = 2 * decimal_pi(ctx) / periodo_fund
            acc = [Decimal(0)] * (2 + 2 * n_arm)
            for j, a, b, est in trozos:
                medio, semi = (a + b) / 2, (b - a) / 2
                if semi <= 0:
                    continue
                for x, w in zip(xs, ws):
                    t = medio + semi * x
                    _acumula(acc, w * semi, valor(j, t, est), w0 * (t - tref), n_arm, ctx)
            return acc

    bajo, alto = integra(ORDENES[0]), integra(ORDENES[1])
    media, eficaz, arm = _resultado(alto, periodo_fund, n_arm)
    with con_precision():
        error = _discrepancia(bajo, alto, max(eficaz, Decimal("1e-30"))) / periodo_fund
    if error > TOL_CUADRATURA:
        raise InvarianteRota(
            f"la cuadratura no cierra: los órdenes {ORDENES[0]} y {ORDENES[1]} "
            f"difieren {error:.3E} (relativo al eficaz); no se dan armónicos")
    traza.anade("VERIFY", "GRAN_SEÑAL", "cuadratura de Gauss-Legendre por trozos",
                despues=f"{len(trozos)} trozo(s); órdenes {ORDENES[0]} y {ORDENES[1]} "
                        f"coinciden a {error:.3E}",
                motivo="cada trozo del periodo es analítico (estado de los diodos fijo)")

    def onda(t) -> Decimal:
        # el bloque se repite hacia delante y hacia atrás: vale para cualquier t
        with con_precision():
            tt = Fraction(t)
            td = Decimal(tt.numerator) / Decimal(tt.denominator)
            dt = td - b0.inicio
            largo = q * periodo
            n = (dt / largo).to_integral_value(rounding="ROUND_FLOOR")
            tau = min(max(dt - n * largo, Decimal(0)), largo)
            j = min(int((tau / periodo).to_integral_value(rounding="ROUND_FLOOR")), q - 1)
            t_in = b0.inicio + tau
            if es_estado:
                return b0.sols[j].evalua(t_in)
            est = next((e for jj, a, b, e in trozos if jj == j and a <= t_in <= b),
                       trozos[-1][3])
            return valor(j, t_in, est)

    return InformeGranSenal(
        ", ".join(c.ref.upper() for c, _s in fuentes), salida.upper() if es_estado
        else _nombre(salida), _dec(1 / Fraction(periodo_fund)),
        tref, media, eficaz, arm, "transitorio" if es_estado else "transitorio_estado", (),
        f"régimen periódico por el cierre numérico del transitorio con diodos (estado "
        f"repetido a 10⁻²⁵, bloque de {q} periodo(s) desde t = {b0.inicio} s); "
        + ("" if es_estado else f"salida por el DC de la red del instante con el estado de "
           f"{len(alm)} almacenador(es); ")
        + f"coeficientes por Gauss-Legendre en {len(trozos)} trozo(s) analítico(s)",
        error_estimado=error, traza=traza, _onda=onda, q=q, periodo_fuentes=periodo)


def _red_estado(circuito: Circuit, fuentes: list, t: Decimal, xs: dict, modelos: dict,
                est: dict) -> Circuit:
    """La red resistiva del instante t: cada C como una V a su tensión, cada L como
    una I a su corriente, las fuentes a su valor y cada diodo en el estado `est`."""
    from academic_core.domain.circuits.circuits.tramos import _equivalente
    base = _instante(circuito, fuentes, t)
    red = Circuit(f"{circuito.name} [t = {t}]")
    usados = {c.ref.upper() for c in base.components}

    def libre(letra: str) -> str:
        k = 9700
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"

    for c in base.components:
        tipo = c.type.upper()
        if tipo == "C":         # v_C = V(1) − V(2)
            red.add(Component(libre("V"), "V", Quantity(xs[c.ref.upper()], parse_unit("V")),
                              {"+": c.pins["1"], "-": c.pins["2"]}))
        elif tipo == "L":       # i_L del pin 1 al 2 por dentro
            red.add(Component(libre("I"), "I", Quantity(xs[c.ref.upper()], parse_unit("A")),
                              {"+": c.pins["2"], "-": c.pins["1"]}))
        else:
            red.add(c)
    red.nets.update(base.nets)
    if modelos:
        red, _s = _equivalente(red, modelos, est)
        red.nets.update(base.nets)
    return red


def _valor_red(red: Circuit, salida, t) -> Decimal:
    """La salida en el DC exacto de una red lineal del instante t."""
    from academic_core.domain.circuits.circuits.dc_completo import (
        SinSolucionDC, resuelve_dc_completo,
    )
    try:
        v = _lee(resuelve_dc_completo(red), salida)
    except (SinSolucionDC, KeyError) as exc:
        raise EntradaInvalida(f"t = {t}: la salida {_nombre(salida)} no se resuelve en la "
                              f"red del instante: {exc}") from exc
    if v is None:
        raise EntradaInvalida(f"t = {t}: la red no fija la salida {_nombre(salida)}")
    return _dec(Fraction(v))


# --------------------------------------------------------------------------- #
# Sin almacenadores, cualquier onda periódica: muestreo del DC del instante
# --------------------------------------------------------------------------- #

#: órdenes de Gauss-Legendre por panel del muestreo (tienen que coincidir)
ORDENES_PANEL = (16, 24)
#: paneles iguales en los que se parte el periodo al empezar
PANELES_INICIALES = 16
#: un panel se parte a lo sumo tantas veces (si no cierra, falla cerrado)
PROFUNDIDAD_MAX = 60
#: discrepancia admitida entre los dos órdenes, relativa a la escala de la salida
#: y al periodo (por panel, en proporción a su largo)
TOL_MUESTREO_TRAMOS = Decimal("1e-28")
TOL_MUESTREO_NEWTON = Decimal("1e-12")
#: modo mixto: holgura de las condiciones de los diodos a tramos sobre un punto de
#: trabajo de Newton (RTOL 10⁻⁹), relativa a la mayor fuente
TOL_MIXTO = Decimal("1e-8")
#: un cambio de estado de los diodos se localiza a esta fracción del periodo
TOL_CORTE = Decimal("1e-44")
#: a esta fracción del periodo se miran los lados de un instante con dos estados
TOL_FRONTERA = Decimal("1e-30")


def _muestreo(circuito, modelos, fuentes, salida, n_arm, traza, mixto: bool = False):
    from academic_core.domain.circuits.circuits import tramos as TR
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    from academic_core.domain.circuits.circuits.transitorio_ondas import quiebres
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    if not isinstance(salida, (str, tuple, list)):
        raise EntradaInvalida(f"salida {salida!r}: un nudo o un par de nudos")
    t_p, periodo = _periodo(circuito)
    tref = _origen(fuentes)
    a_tramos = bool(modelos)
    tol = TOL_MUESTREO_TRAMOS if a_tramos and not mixto else TOL_MUESTREO_NEWTON
    #: lo que dos lados de un cambio de estado pueden diferir (continuidad)
    tol_salto = Decimal("1e-30") if not mixto else TOL_MIXTO
    cache: dict = {}

    def en_estado(t: Decimal, est: tuple) -> Decimal:
        red = _instante(circuito, fuentes, t)
        equiv, _s = TR._equivalente(red, modelos, dict(est))
        equiv.nets.update(red.nets)
        if mixto:
            v = _lee_numerico(resuelve_dc_completo(equiv), salida)
            if v is None:
                raise EntradaInvalida(f"t = {t}: la red no fija la salida {_nombre(salida)}")
            return Decimal(v)
        return _valor_red(equiv, salida, t)

    def valor_mixto(red, t) -> tuple:
        """Diodos a tramos junto a Shockley o transistores (decimonovena tanda): se
        prueban **todos** los estados de los diodos a tramos; en cada uno, el
        equivalente (ON: fuente Vγ; OFF: abierto) se resuelve con el Newton de
        CI-9 y vale si cumple sus holguras (ON: i(A→K) ≥ 0; OFF: v_AK ≤ Vγ). Tiene
        que valer al menos uno y, si valen varios, dar la misma salida."""
        from academic_core.domain.circuits.circuits.transitorio_general import (
            _estados_posibles,
        )
        validos = []
        for est in _estados_posibles(modelos):
            equiv, sust = TR._equivalente(red, modelos, est)
            equiv.nets.update(red.nets)
            try:
                dc = resuelve_dc_completo(equiv)
            except EntradaInvalida:
                continue                    # el estado no tiene solución (o no única)
            vale = True
            for d, mod in modelos.items():
                comp = next(c for c in circuito.components if c.ref.upper() == d)
                e = est[d]
                if e in ("ON", "BRK"):
                    i = dc.corriente(sust[d])
                    if i is None or Decimal(i) < -TOL_MIXTO * escala_i:
                        vale = False
                else:
                    va, vk = (Decimal(0) if comp.pins[x] == "0" else dc.tension(comp.pins[x])
                              for x in ("A", "K"))
                    if va is None or vk is None:
                        vale = False
                    else:
                        vg = Decimal(0) if mod.kind == "IDEAL" else _dec(mod.vgamma)
                        if Decimal(va) - Decimal(vk) > vg + TOL_MIXTO * escala_v:
                            vale = False
                        if mod.kind == "ZENER" and \
                                Decimal(va) - Decimal(vk) < -_dec(mod.vz) - TOL_MIXTO * escala_v:
                            vale = False
                if not vale:
                    break
            if not vale:
                continue
            v = _lee_numerico(dc, salida)
            if v is None:
                raise EntradaInvalida(f"t = {t}: la red no fija la salida {_nombre(salida)}")
            validos.append((tuple(sorted(est.items())), Decimal(v)))
        if not validos:
            raise EntradaInvalida(
                f"en t = {t} s ningún estado de los diodos a tramos es consistente con el "
                f"punto de trabajo de Newton")
        validos.sort()
        with con_precision():
            ref_v = validos[0][1]
            for _e, v in validos[1:]:
                if abs(v - ref_v) > 100 * TOL_MIXTO * max(Decimal(1), abs(ref_v), escala_v):
                    raise EntradaInvalida(
                        f"en t = {t} s valen varios estados de los diodos a tramos con "
                        f"salidas distintas ({ref_v} frente a {v}): no es único")
        return ref_v, validos[0][0]

    def estado_unico(red, t):
        pw = TR.solve_piecewise(red, modelos)
        if pw.solucion is None and not pw.alternativas:
            raise EntradaInvalida(f"en t = {t} s ningún estado de los diodos es consistente")
        if pw.alternativas:
            return None
        return tuple(sorted((str(k).upper(), v) for k, v in pw.estados.items()))

    def valor(t: Decimal) -> tuple:
        """(salida, firma): la firma es el estado de los diodos (None con Newton)."""
        if t in cache:
            return cache[t]
        red = _instante(circuito, fuentes, t)
        if mixto:
            out = valor_mixto(red, t)
        elif a_tramos:
            est = estado_unico(red, t)
            if est is None:
                # en una frontera aislada (un diodo ideal a 0 V y 0 A) valen los dos
                # estados: los de cada lado tienen que ser únicos y dar aquí la misma
                # salida; si la ambigüedad sigue a los lados, se rehúsa
                with con_precision():
                    d = TOL_FRONTERA * periodo
                lados = [estado_unico(_instante(circuito, fuentes, t + s), t + s)
                         for s in (-d, d)]
                if None in lados:
                    raise EntradaInvalida(
                        f"en t = {t} s el estado de los diodos no es único (tampoco a "
                        f"±{d} s): sin característica que muestrear")
                izq, der = en_estado(t, lados[0]), en_estado(t, lados[1])
                with con_precision():
                    if abs(izq - der) > max(Decimal(1), abs(izq)) * Decimal("1e-30"):
                        raise EntradaInvalida(
                            f"en t = {t} s el estado de los diodos no es único y la salida "
                            f"depende de cuál ({izq} frente a {der})")
                out = (izq, lados[0])
            else:
                out = (en_estado(t, est), est)
        else:
            v = _lee_numerico(resuelve_dc_completo(red), salida)
            if v is None:
                raise EntradaInvalida(f"t = {t}: la red no fija la salida {_nombre(salida)}")
            out = (Decimal(v), None)
        cache[t] = out
        return out

    # escalas de las holguras del modo mixto: la mayor fuente (V) y 1 A
    escala_v = max([Decimal(1)] + [abs(Decimal(c.value.to_base())) for c in
                                   circuito.components if c.type.upper() == "V"
                                   and c.value is not None]
                   + [abs(Decimal(s[k].to_base()) if hasattr(s[k], "to_base") else Decimal(s[k]))
                      for _c, s in fuentes for k in ("va", "v1", "v2", "vo") if k in s])
    # la holgura de corriente es absoluta, 10⁻¹² A (la ABSTOL del Newton): relativa a
    # 1 A, un diodo ON con −10⁻⁸ A «valía» junto al OFF y daban salidas distintas
    escala_i = Decimal("1e-4")
    with con_precision():
        ctx = make_context()
        fin = t_p + periodo
        w0 = 2 * decimal_pi(ctx) / periodo
        bordes = {t_p, fin}
        bordes |= {t_p + periodo * k / PANELES_INICIALES for k in range(1, PANELES_INICIALES)}
        for c, s in fuentes:
            if s["type"] in ("pulse", "pwl"):
                bordes |= {b for b in quiebres(s, t_p, fin, c.ref) if t_p < b < fin}
        bordes = sorted(bordes)
        escala = max([Decimal("1e-30")] + [abs(valor(b)[0]) for b in bordes])

    def panel(a: Decimal, b: Decimal, n: int) -> tuple:
        xs, ws = _gauss_legendre(n)
        with con_precision():
            medio, semi = (a + b) / 2, (b - a) / 2
            acc = [Decimal(0)] * (2 + 2 * n_arm)
            vistos = []
            for x, w in zip(xs, ws):
                t = medio + semi * x
                v, f = valor(t)
                vistos.append((t, f))
                _acumula(acc, w * semi, v, w0 * (t - tref), n_arm, ctx)
        return acc, vistos

    def localiza(t0, f0, t1, f1) -> tuple:
        """El instante del cambio f0 → f1 entre t0 y t1 por bisección del estado."""
        with con_precision():
            while t1 - t0 > TOL_CORTE * periodo:
                m = (t0 + t1) / 2
                fm = valor(m)[1]
                if fm == f0:
                    t0 = m
                else:
                    t1, f1 = m, fm
            return (t0 + t1) / 2, f1

    total = [Decimal(0)] * (2 + 2 * n_arm)
    error = Decimal(0)
    n_paneles = 0
    cortes = []
    hechos: set = set()
    pila = [(a, b, 0) for a, b in zip(bordes, bordes[1:])]
    while pila:
        a, b, prof = pila.pop()
        bajo, v1 = panel(a, b, ORDENES_PANEL[0])
        alto, v2 = panel(a, b, ORDENES_PANEL[1])
        with con_precision():
            despreciable = b - a <= 4 * TOL_CORTE * periodo
        if a_tramos and not despreciable:
            # también los extremos: un cambio justo en el borde de un panel no lo ven
            # los nudos (interiores) y se saltaría la comprobación de continuidad
            # (no los que ya son un corte localizado: ahí cambia el estado por definición)
            puntos = sorted(v1 + v2 + [(x, valor(x)[1]) for x in (a, b) if x not in hechos])
            cambio = next(((p, s) for p, s in zip(puntos, puntos[1:]) if p[1] != s[1]), None)
            if cambio is not None:
                (t0, f0), (t1, f1) = cambio
                s, f1 = localiza(t0, f0, t1, f1)
                # continuidad: con histéresis la característica salta y el estado del
                # instante no basta (el régimen depende de la historia)
                izq, der = en_estado(s, f0), en_estado(s, f1)
                with con_precision():
                    # (mixto: el corte se localiza con la holgura del Newton, así
                    # que los dos lados difieren lo que esa holgura deja)
                    if abs(izq - der) > (100 * TOL_MIXTO * escala_v if mixto
                                         else escala * tol_salto):
                        raise EntradaInvalida(
                            f"la característica salta en t = {s} s ({izq} frente a {der}): "
                            "con histéresis el estado del instante no decide el régimen")
                cortes.append(s)
                hechos.add(s)
                pila += [(a, s, prof), (s, b, prof)]
                continue
        with con_precision():
            err = _discrepancia(bajo, alto, escala) / periodo
            cabe = tol * (b - a) / periodo
        if err <= cabe or despreciable:
            with con_precision():
                total = [x + y for x, y in zip(total, alto)]
                error += err
            n_paneles += 1
        elif prof >= PROFUNDIDAD_MAX:
            raise InvarianteRota(
                f"la cuadratura no cierra en [{a}, {b}] s tras {prof} particiones "
                f"(discrepancia {err:.3E}): la salida no es suave a trozos ahí")
        else:
            with con_precision():
                m = (a + b) / 2
            pila += [(a, m, prof + 1), (m, b, prof + 1)]
    media, eficaz, arm = _resultado(total, periodo, n_arm)
    traza.anade("VERIFY", "GRAN_SEÑAL", "Gauss-Legendre adaptativo sobre el DC del instante",
                despues=f"{n_paneles} panel(es), {len(cache)} DC, {len(cortes)} cambio(s) de "
                        f"estado localizado(s); discrepancia {error:.3E}",
                motivo=("todos los estados de los diodos a tramos, cada uno con el Newton "
                        "de CI-9 y sus holguras comprobadas (numérico)" if mixto else
                        "estado de los diodos por `solve_piecewise` en cada instante, DC "
                        "exacto" if a_tramos else
                        "DC por el Newton de CI-9 en cada instante (numérico; la unicidad "
                        "del punto de trabajo no se demuestra)"))

    def onda(t) -> Decimal:
        with con_precision():
            tt = Fraction(t)
            td = Decimal(tt.numerator) / Decimal(tt.denominator)
            n = ((td - t_p) / periodo).to_integral_value(rounding="ROUND_FLOOR")
            return valor(td - n * periodo)[0]

    return InformeGranSenal(
        ", ".join(c.ref.upper() for c, _s in fuentes), _nombre(salida),
        _dec(1 / Fraction(periodo)), tref, media, eficaz, arm, "muestreo", (),
        ("diodos a tramos junto a Shockley o transistores: en cada instante, el estado "
         "a tramos que cumple sus holguras con el Newton de CI-9 (RTOL 10⁻⁹; se prueban "
         "todos los estados; unicidad del punto de Newton no demostrada)" if mixto else
         "DC exacto del instante con el estado de `solve_piecewise`" if a_tramos else
         "DC del instante por el Newton de CI-9 (RTOL 10⁻⁹; unicidad no demostrada)")
        + f"; Gauss-Legendre adaptativo de órdenes {ORDENES_PANEL[0]} y {ORDENES_PANEL[1]} "
          f"en {n_paneles} panel(es)",
        error_estimado=error, traza=traza, _onda=onda, periodo_fuentes=periodo)


# --------------------------------------------------------------------------- #
# Shockley o transistores con almacenadores: tiro sobre el periodo
# --------------------------------------------------------------------------- #

#: pasos (TR a paso fijo) por periodo de las dos resoluciones
PASOS_TIRO = (400, 800)
#: el tiro cierra si el estado cambia menos que esto en un periodo (relativo)
TOL_TIRO_CIERRE = Decimal("1e-10")
#: los coeficientes de las dos resoluciones tienen que coincidir a esto (relativo
#: al eficaz): es una estimación del error del integrador, no una cota
TOL_TIRO = Decimal("1e-4")
#: iteraciones de Newton del tiro
ITER_TIRO = 30
#: potencia del jacobiano del mapa cuya norma tiene que ser < 1 (estabilidad)
POTENCIA_ESTABLE = 256


def _resuelve_lineal(A: list, b: list) -> list:
    """A·x = b por eliminación con pivote parcial (Decimal); InvarianteRota si es
    singular."""
    n = len(b)
    with con_precision():
        M = [list(A[i]) + [b[i]] for i in range(n)]
        for c in range(n):
            p = max(range(c, n), key=lambda i: abs(M[i][c]))
            if M[p][c] == 0:
                raise InvarianteRota("el sistema del tiro (J − I) es singular: la órbita "
                                     "no es aislada")
            M[c], M[p] = M[p], M[c]
            for i in range(c + 1, n):
                f = M[i][c] / M[c][c]
                for k in range(c, n + 1):
                    M[i][k] -= f * M[c][k]
        x = [Decimal(0)] * n
        for i in range(n - 1, -1, -1):
            x[i] = (M[i][n] - sum(M[i][k] * x[k] for k in range(i + 1, n))) / M[i][i]
        return x


def _norma_potencia(J: list, k: int) -> Decimal:
    """‖J^k‖∞ (k potencia de 2, por cuadrados): < 1 implica radio espectral < 1."""
    n = len(J)
    with con_precision():
        P, e = J, 1
        while e < k:
            P = [[sum(P[i][m] * P[m][j] for m in range(n)) for j in range(n)]
                 for i in range(n)]
            e *= 2
        return max(sum(abs(v) for v in fila) for fila in P)


def _arranque_tiro(circuito, fuentes, t_p, alm, orden, traza) -> dict:
    """El arranque del Newton del tiro por defecto: el punto de trabajo de la red con
    las fuentes a su valor en t_p (C abiertas, L en corto). Desde reposo, con la
    fuente lejos de 0 en t_p, el DC inicial de `solve_transient` puede divergir (un
    diodo con varios voltios directos sobre un C a 0 V); si este DC no sale, reposo."""
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    try:
        dc = resuelve_dc_completo(_instante(circuito, fuentes, t_p))
        x = {}
        for r in orden:
            c = alm[r]
            if c.type.upper() == "C":
                a, b = (_lee_numerico(dc, c.pins[p]) for p in ("1", "2"))
                v = None if a is None or b is None else a - b
            else:
                v = dc.corriente(r)
            if v is None:
                raise EntradaInvalida(f"el punto de trabajo no fija {r}")
            x[r] = Decimal(v) if not isinstance(v, Fraction) else _dec(v)
    except EntradaInvalida as exc:
        traza.anade("ASSUME", "GRAN_SEÑAL", "arranque del tiro: reposo",
                    motivo=f"el punto de trabajo en t_p no sale ({exc})")
        return {r: Decimal(0) for r in orden}
    traza.anade("ASSUME", "GRAN_SEÑAL", f"arranque del tiro: punto de trabajo en t = {t_p} s",
                despues=", ".join(f"{k} = {v:.12g}" for k, v in sorted(x.items())),
                motivo="C abiertas, L en corto, fuentes a su valor en t_p")
    return x


def _signo_sensor() -> int:
    """El convenio de la H que lee la corriente de una fuente V, calibrado una vez
    con el propio DC: `+1` si V(sensor) = corriente(V) de `ConjuntoDC`, `−1` si no."""
    if "s" not in _SENSOR:
        from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
        c = Circuit("calibra sensor")
        c.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", Quantity(Decimal(2), parse_unit("ohm")),
                        {"1": "a", "2": "0"}))
        c.add(Component("H1", "H", Quantity(Decimal(1), parse_unit("ohm")),
                        {"+": "z", "-": "0"}, {"control_ref": "V1"}))
        dc = resuelve_dc_completo(c)
        i, v = Fraction(dc.corriente("V1")), Fraction(dc.tension("z"))
        if abs(v) != abs(i) or i == 0:
            raise InvarianteRota(f"el sensor de corriente no lee la corriente ({v} frente a {i})")
        _SENSOR["s"] = 1 if v == i else -1
    return _SENSOR["s"]


_SENSOR: dict = {}
#: holguras del transitorio mixto: tensión (relativa a la mayor fuente) y corriente (A)
TOL_MIXTO_T_V = Decimal("1e-9")
TOL_MIXTO_T_I = Decimal("1e-12")
#: cambios de estado admitidos dentro de un paso de la malla (castañeteo)
CAMBIOS_POR_PASO = 12


def _corre_mixto(circuito, modelos, fuentes, alm, orden, t_p, periodo, escala_v):
    """La `corre(x, n)` del tiro cuando hay diodos **a tramos** junto a Shockley o
    transistores y almacenadores (vigésima tanda, 2026-11-10).

    Ningún transitorio del motor lleva los dos modelos: el exacto solo diodos a
    tramos y `solve_transient` solo Shockley y transistores. Aquí `solve_transient`
    integra la red con los diodos a tramos **fijos en un estado** (su equivalente:
    ON, fuente Vγ; OFF, abierto) y las holguras de cada uno se vigilan en cada paso
    de la malla: OFF, Vγ − v_AK (de los nudos); ON, la corriente, leída por una H de
    1 Ω sobre la fuente del equivalente (un nudo más: no cambia la red). Cuando una
    holgura se hace negativa entre dos pasos, el instante se sitúa por interpolación
    lineal, se avanza hasta él con el estado viejo, se cambia el diodo y se sigue.
    El estado inicial de los diodos se elige probando todos (2^N) sobre la red del
    instante con los almacenadores fijados.

    Numérico: TR a paso fijo y el cambio de estado a O(h²); el error se estima
    comparando dos mallas (lo hace `_tiro`), no se acota."""
    from academic_core.domain.circuits.circuits import tramos as TR
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    from academic_core.domain.circuits.circuits.transitorio_general import _estados_posibles
    from academic_core.domain.circuits.circuits.transitorio_numerico import (
        _con_ic, _lee as _lee_alm,
    )
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    signo = _signo_sensor()
    nudos = sorted({n for c in circuito.components for n in c.pins.values()} - {"0"})
    pines = {d: next(c for c in circuito.components if c.ref.upper() == d).pins
             for d in modelos}
    tol_v, tol_i = TOL_MIXTO_T_V * escala_v, TOL_MIXTO_T_I

    def equivalente(est: dict):
        equiv, sust = TR._equivalente(circuito, modelos, est)
        equiv.nets.update(circuito.nets)
        sensores = {}
        for d, v in sust.items():
            nodo = f"_i_{d.lower()}"
            equiv.add(Component(f"H97{len(sensores):02d}", "H",
                                Quantity(Decimal(1), parse_unit("ohm")),
                                {"+": nodo, "-": "0"}, {"control_ref": v}))
            sensores[d] = nodo
        return equiv, sensores

    def holguras(est: dict, v_de, i_de) -> dict:
        """`{(diodo, estado_nuevo): (holgura, tolerancia)}`; holgura ≥ 0 si vale."""
        out = {}
        for d, mod in modelos.items():
            e = est[d]
            if e in ("ON", "BRK"):
                out[(d, "OFF")] = (i_de(d), tol_i)
            else:
                vak = v_de(pines[d]["A"]) - v_de(pines[d]["K"])
                vg = Decimal(0) if mod.kind == "IDEAL" else _dec(mod.vgamma)
                out[(d, "ON")] = (vg - vak, tol_v)
                if mod.kind == "ZENER":
                    out[(d, "BRK")] = (vak + _dec(mod.vz), tol_v)
        return out

    def holguras_dc(est: dict, xx: dict, t_abs: Decimal):
        """Las holguras en un instante, con los almacenadores fijados (Newton)."""
        base = _red_estado(circuito, fuentes, t_abs, xx, {}, {})
        equiv, sust = TR._equivalente(base, modelos, est)
        equiv.nets.update(base.nets)
        try:
            dc = resuelve_dc_completo(equiv)
        except EntradaInvalida:
            return None

        def v_de(n):
            if n == "0":
                return Decimal(0)
            v = dc.tension(n)
            if v is None:
                raise EntradaInvalida(f"la red del instante no fija el nudo {n}")
            return Decimal(v) if not isinstance(v, Fraction) else _dec(v)

        def i_de(d):
            i = dc.corriente(sust[d])
            return Decimal(i) if not isinstance(i, Fraction) else _dec(i)
        try:
            return holguras(est, v_de, i_de)
        except EntradaInvalida:
            return None

    def estado_inicial(xx: dict, t_abs: Decimal) -> dict:
        for est in _estados_posibles(modelos):
            hs = holguras_dc(est, xx, t_abs)
            if hs is not None and all(h >= -100 * tol for h, tol in hs.values()):
                return dict(est)
        raise EntradaInvalida(f"en t = {t_abs} s ningún estado de los diodos a tramos es "
                              "consistente con el estado de los almacenadores")

    def integra(est: dict, xx: dict, t_rel: Decimal, dur: Decimal, pasos: int):
        equiv, sensores = equivalente(est)
        with con_precision():
            h = dur / pasos
        cfg = TransientConfig(method="TR", tstop=dur, h_init=h, h_min=h, h_max=h,
                              reltol=Decimal("1e-6"), abstol=Decimal("1e-9"), adaptive=False,
                              t_origin=t_p + t_rel)
        r = solve_transient(_con_ic(equiv, xx), cfg)
        if r.status != TransientStatus.COMPLETED:
            raise EntradaInvalida(f"solve_transient ({est}): {r.status.value}: "
                                  f"{'; '.join(r.diagnostics)}")

        def en(i: int) -> dict:
            def v_de(n):
                if n == "0":
                    return Decimal(0)
                tr = r.node_trajectory(n)
                if tr is None:
                    raise EntradaInvalida(f"el nudo {n} no está en la red con {est}")
                return tr[i]
            return holguras(est, v_de, lambda d: signo * v_de(sensores[d]))
        return r, en

    def corre(xx: dict, n: int):
        with con_precision():
            h = periodo / n
        est = estado_inicial(xx, t_p)
        tray = _Trayecto(alm)
        x = dict(xx)
        j = 0                                   # índice de la malla ya alcanzado
        primero = True
        eventos = 0
        while j < n:
            with con_precision():
                t_j = h * j
            r, en = integra(est, x, t_j, h * (n - j), n - j)
            if primero:
                tray.anota(r, 0, Decimal(0), nudos)
                primero = False
            m_mal = None
            previas = en(0)
            for m in range(1, n - j + 1):
                hs = en(m)
                if any(v < -tol for v, tol in hs.values()):
                    m_mal = m
                    break
                tray.anota(r, m, h * (j + m), nudos)
                previas = hs
            if m_mal is None:
                break
            # el paso (j + m_mal − 1, j + m_mal): se parte en el cruce
            base = j + m_mal - 1
            x = {k: _lee_alm(r, alm[k], m_mal - 1) for k in orden}
            with con_precision():
                ta, tb = h * base, h * (base + 1)
            s_a = previas
            for _ in range(CAMBIOS_POR_PASO):
                r1, en1 = integra(est, x, ta, tb - ta, 1)
                s_b = en1(1)
                malos = {k: v for k, (v, tol) in s_b.items() if v < -tol}
                if not malos:
                    tray.anota(r1, 1, tb, nudos)
                    x = {k: _lee_alm(r1, alm[k], 1) for k in orden}
                    break
                with con_precision():
                    thetas = {}
                    for k, vb in malos.items():
                        va = max(s_a[k][0], Decimal(0)) if s_a is not None and k in s_a \
                            else Decimal(0)
                        thetas[k] = va / (va - vb)
                    th = min(thetas.values())
                    cambian = [k for k, v in thetas.items() if v - th <= Decimal("1e-9")]
                    dt = th * (tb - ta)
                if dt > Decimal("1e-12") * h:
                    r0, _en0 = integra(est, x, ta, dt, 1)
                    x = {k: _lee_alm(r0, alm[k], 1) for k in orden}
                    with con_precision():
                        ta = ta + dt
                for d, nuevo in cambian:
                    est[d] = nuevo
                eventos += 1
                s_a = holguras_dc(est, x, t_p + ta)
            else:
                raise EntradaInvalida(
                    f"más de {CAMBIOS_POR_PASO} cambios de estado de los diodos a tramos "
                    f"dentro de un paso (t ≈ {t_p + ta} s): castañeteo o un paso demasiado "
                    "largo; no se sigue")
            j = base + 1
        tray.eventos = eventos
        return tray, {k: tray.final(k) for k in orden}

    return corre


class _Trayecto:
    """Lo que `_tiro` lee de un resultado de `solve_transient`, juntado de los
    trozos del transitorio mixto: `times`, `node_trajectory` e `inductor_current`."""

    def __init__(self, alm: dict):
        self.alm = alm
        self.times: list = []
        self.nodos: dict = {}
        self.bobinas: dict = {r: [] for r, c in alm.items() if c.type.upper() == "L"}
        self.eventos = 0

    def anota(self, r, i: int, t: Decimal, nudos: list) -> None:
        self.times.append(t)
        for n in nudos:
            tr = r.node_trajectory(n)
            self.nodos.setdefault(n, []).append(None if tr is None else tr[i])
        for ref in self.bobinas:
            self.bobinas[ref].append(r.inductor_current(ref)[i])

    def node_trajectory(self, n: str):
        tr = self.nodos.get(n)
        if tr is None or any(v is None for v in tr):
            return None
        return tr

    def inductor_current(self, ref: str):
        return self.bobinas.get(ref.upper(), self.bobinas.get(ref))

    def final(self, ref: str) -> Decimal:
        from academic_core.domain.circuits.circuits.transitorio_numerico import _lee
        return _lee(self, self.alm[ref])


def _tiro(circuito, fuentes, salida, n_arm, traza, estado, modelos=None):
    from academic_core.domain.circuits.circuits.transitorio_numerico import (
        _almacenadores, _con_ic, _lee as _lee_alm,
    )
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    alm = _almacenadores(circuito)
    orden = sorted(alm)
    es_estado = isinstance(salida, str) and salida.upper() in alm
    if not es_estado and not isinstance(salida, (str, tuple, list)):
        raise EntradaInvalida(f"salida {salida!r}: un nudo, un par de nudos o la ref de un "
                              "C o una L")
    t_p, periodo = _periodo(circuito)
    tref = _origen(fuentes)
    if estado is None and modelos:
        # con diodos a tramos el DC de arranque no los lleva: desde reposo
        x = {r: Decimal(0) for r in orden}
        traza.anade("ASSUME", "GRAN_SEÑAL", "arranque del tiro: reposo",
                    motivo="con diodos a tramos junto a Shockley o transistores")
    elif estado is None:
        x = _arranque_tiro(circuito, fuentes, t_p, alm, orden, traza)
    elif estado.kind == "valores":
        dados = {str(k).upper(): _dec(Fraction(v)) for k, v in estado.valores.items()}
        falta = sorted(set(orden) - set(dados))
        if falta:
            raise EntradaInvalida(f"'valores' sin la condición de {', '.join(falta)}")
        x = {r: dados[r] for r in orden}
    elif estado.kind == "valor" and len(orden) == 1:
        x = {orden[0]: _dec(Fraction(estado.valor))}
    else:
        raise EntradaInvalida("en el tiro el estado de partida es 'valores' (o 'valor' con "
                              "un solo almacenador): es el arranque del Newton")

    def corre(xx: dict, n: int):
        with con_precision():
            h = periodo / n
        cfg = TransientConfig(method="TR", tstop=periodo, h_init=h, h_min=h, h_max=h,
                              reltol=Decimal("1e-6"), abstol=Decimal("1e-9"), adaptive=False,
                              t_origin=t_p)
        r = solve_transient(_con_ic(circuito, xx), cfg)
        if r.status != TransientStatus.COMPLETED:
            raise EntradaInvalida(f"solve_transient: {r.status.value}: "
                                  f"{'; '.join(r.diagnostics)}")
        return r, {k: _lee_alm(r, alm[k]) for k in orden}

    if modelos:
        escala_v = max([Decimal(1)] + [abs(Decimal(v.to_base())) for _c, sp in fuentes
                                       for v in sp.values() if hasattr(v, "to_base")]
                       + [abs(Decimal(c.value.to_base())) for c in circuito.components
                          if c.type.upper() == "V" and c.value is not None])
        corre = _corre_mixto(circuito, modelos, fuentes, alm, orden, t_p, periodo, escala_v)

    def residuo(xx, fx) -> Decimal:
        with con_precision():
            escala = max([Decimal(1)] + [abs(v) for v in xx.values()]
                         + [abs(v) for v in fx.values()])
            return max(abs(fx[k] - xx[k]) for k in orden) / escala

    def jacobiano(xx, fx, n) -> list:
        cols = []
        for k in orden:
            with con_precision():
                d = Decimal("1e-6") * max(Decimal(1), abs(xx[k]))
            _r, fk = corre({**xx, k: xx[k] + d}, n)
            with con_precision():
                cols.append([(fk[i] - fx[i]) / d for i in orden])
        return [[cols[j][i] for j in range(len(orden))] for i in range(len(orden))]

    def dispara(xx: dict, n: int) -> tuple:
        r, fx = corre(xx, n)
        res = residuo(xx, fx)
        for it in range(ITER_TIRO):
            if res <= TOL_TIRO_CIERRE:
                return xx, r, it
            J = jacobiano(xx, fx, n)
            with con_precision():
                A = [[J[i][j] - (1 if i == j else 0) for j in range(len(orden))]
                     for i in range(len(orden))]
                g = [fx[k] - xx[k] for k in orden]
            paso = _resuelve_lineal(A, [-v for v in g])
            lam = Decimal(1)
            for _ in range(12):
                with con_precision():
                    nuevo = {k: xx[k] + lam * paso[i] for i, k in enumerate(orden)}
                r2, f2 = corre(nuevo, n)
                res2 = residuo(nuevo, f2)
                if res2 < res:
                    break
                lam /= 2
            else:
                raise EntradaInvalida(f"el tiro no baja el residuo ({res:.3E}) ni con el "
                                      "paso amortiguado: sin régimen periódico hallado")
            xx, r, fx, res = nuevo, r2, f2, res2
        raise EntradaInvalida(f"el tiro no cierra en {ITER_TIRO} iteraciones (residuo "
                              f"{res:.3E} > {TOL_TIRO_CIERRE})")

    def lee(r, i) -> Decimal:
        if es_estado:
            return _lee_alm(r, alm[salida.upper()], i)

        def v(nd):
            if str(nd) == "0":
                return Decimal(0)
            tr = r.node_trajectory(str(nd))
            if tr is None:
                raise EntradaInvalida(f"el nudo {nd} no está en el circuito")
            return tr[i]
        if isinstance(salida, (tuple, list)):
            return v(salida[0]) - v(salida[1])
        return v(salida)

    def coeficientes(r) -> tuple:
        with con_precision():
            ctx = make_context()
            w0 = 2 * decimal_pi(ctx) / periodo
            acc = [Decimal(0)] * (2 + 2 * n_arm)
            ys = [lee(r, i) for i in range(len(r.times))]
            for i in range(len(r.times) - 1):
                h = r.times[i + 1] - r.times[i]
                for j in (i, i + 1):
                    _acumula(acc, h / 2, ys[j], w0 * (t_p + r.times[j] - tref), n_arm, ctx)
        return acc, ys

    x1, r1, it1 = dispara(x, PASOS_TIRO[0])
    x2, r2, it2 = dispara(x1, PASOS_TIRO[1])
    _r, f2 = corre(x2, PASOS_TIRO[1])
    J = jacobiano(x2, f2, PASOS_TIRO[1])
    norma = _norma_potencia(J, POTENCIA_ESTABLE)
    if norma >= 1:
        raise EntradaInvalida(
            f"la órbita de periodo T no es estable (‖J^{POTENCIA_ESTABLE}‖ = {norma:.3E} ≥ 1): "
            "el régimen al que se llega no es ese (subarmónico, caos o una red sin "
            "pérdidas); no se da")
    traza.anade("SOLVE", "GRAN_SEÑAL", "tiro sobre el mapa de un periodo",
                despues=", ".join(f"{k} = {x2[k]:.12g}" for k in orden)
                + f"; {it1} + {it2} iteración(es) de Newton; ‖J^{POTENCIA_ESTABLE}‖ = "
                  f"{norma:.3E}",
                motivo="P(x₀) = x(T) por solve_transient (TR a paso fijo); Newton con el "
                       "jacobiano por diferencias; la órbita tiene que ser estable")
    bajo, _ys1 = coeficientes(r1)
    alto, ys2 = coeficientes(r2)
    media, eficaz, arm = _resultado(alto, periodo, n_arm)
    with con_precision():
        error = _discrepancia(bajo, alto, max(eficaz, Decimal("1e-30"))) / periodo
    if error > TOL_TIRO:
        raise InvarianteRota(
            f"con {PASOS_TIRO[0]} y {PASOS_TIRO[1]} pasos por periodo los coeficientes "
            f"difieren {error:.3E} (relativo al eficaz, > {TOL_TIRO}): el integrador no "
            "basta; no se dan")
    traza.anade("VERIFY", "GRAN_SEÑAL", "el tiro con el paso a la mitad",
                despues=f"coeficientes a {error:.3E} (relativo al eficaz)",
                motivo="error del integrador O(h²): estimado, no acotado")
    tiempos = r2.times

    def onda(t) -> Decimal:
        with con_precision():
            tt = Fraction(t)
            td = Decimal(tt.numerator) / Decimal(tt.denominator)
            n = ((td - t_p) / periodo).to_integral_value(rounding="ROUND_FLOOR")
            tau = td - t_p - n * periodo
            lo, hi = 0, len(tiempos) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if tiempos[mid] <= tau:
                    lo = mid
                else:
                    hi = mid
            if tiempos[hi] == tiempos[lo]:
                return ys2[lo]
            return ys2[lo] + (ys2[hi] - ys2[lo]) * (tau - tiempos[lo]) / (tiempos[hi]
                                                                       - tiempos[lo])

    return InformeGranSenal(
        ", ".join(c.ref.upper() for c, _s in fuentes),
        salida.upper() if es_estado else _nombre(salida), _dec(1 / Fraction(periodo)), tref,
        media, eficaz, arm, "tiro", (),
        f"tiro sobre el periodo con solve_transient (TR a paso fijo, {PASOS_TIRO[1]} pasos; "
        f"contraste con {PASOS_TIRO[0]}); coeficientes por trapecios sobre las muestras; "
        "numérico: el error del integrador se estima, no se acota"
        + (f"; diodos a tramos junto a Shockley o transistores: estado fijo por trozos, "
           f"holguras vigiladas en cada paso y el cambio situado por interpolación "
           f"({getattr(r2, 'eventos', 0)} cambio(s) en el periodo)" if modelos else ""),
        error_estimado=error, traza=traza, _onda=onda, periodo_fuentes=periodo)
