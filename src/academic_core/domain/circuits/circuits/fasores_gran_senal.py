# SPDX-License-Identifier: MIT
"""CI-2 (L2, 2026-11-10, decimoséptima tanda): **gran señal** en régimen permanente
con diodos a tramos: media, eficaz, armónicos y distorsión.

`fasores.solve_fasorial_multi` con no lineales da la **pequeña señal** alrededor
del punto de trabajo y rehúsa una onda sobre un diodo («armónicos que se
mezclan»). Aquí está la gran señal para lo que el motor sabe resolver a tramos:

* **Sin almacenadores** (`_sin_memoria`: rectificadores y recortadores resistivos).
  Con el estado de los diodos fijo la red es lineal: la salida es afín en la
  entrada, x = α + β·vi, entre dos rupturas (`tramos._recorre`, α y β exactos por
  el DC completo en `Fraction`). Con vi = vo + va·sin φ, φ = 2πf·(t − td), cada
  ruptura b corta el periodo en φ = asin((b − vo)/va) y π − asin(…), y en cada
  trozo x = A + B·sin φ: los coeficientes de Fourier, la media y el eficaz salen
  de **primitivas en forma cerrada** (no hay cuadratura ni serie truncada: la
  distorsión sale de Parseval con el eficaz exacto). Es numérico solo por π, asin
  y los senos (50 cifras) y por las rupturas (DC de CI-1, 28 cifras: como la
  salida es continua en ellas, su error entra al cuadrado).
* **Con almacenadores** (`_con_memoria`): el transitorio con diodos sobre un tramo
  sin final cierra el régimen periódico (`transitorio_periodico`, cierre numérico
  a 10⁻²⁵) y los coeficientes salen por cuadratura de Gauss-Legendre del último
  periodo, trozo a trozo (cada trozo es analítico), con dos órdenes que tienen que
  coincidir. Solo para la tensión de un C o la corriente de una L.

Falla cerrado: una característica discontinua (histéresis: el recorrido de abajo
arriba no es el régimen), un estado de partida no único, una salida que la red
no fija, el contraste con `solve_piecewise` en puntos del periodo, y los dos
órdenes de cuadratura que no coinciden.

Fuera: Shockley y transistores (siguen por el transitorio numérico), más de una
fuente con onda, ondas que no son `sine`, subarmónicos (el régimen que se repite
cada q > 1 periodos se rehúsa aquí), y con almacenadores una salida que no sea
una variable de estado.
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

    ref_entrada: str
    salida: str
    frecuencia: Decimal             # Hz, la de la fuente (la fundamental)
    td: Decimal
    media: Decimal
    eficaz: Decimal                 # del periodo entero (no de la serie truncada)
    armonicos: tuple                # (Armonico, ...) k = 1..N
    #: "caracteristica" (sin almacenadores, primitivas cerradas) | "transitorio"
    metodo: str
    #: sin almacenadores: ((vi_desde, vi_hasta, estados, α, β), ...) en Fraction
    tramos: tuple = ()
    detalle: str = ""
    #: con almacenadores: discrepancia entre los dos órdenes de cuadratura
    error_estimado: Decimal | None = None
    exacto: bool = False
    traza: Traza = field(default_factory=Traza)
    _onda: object = None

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

def _fuente_seno(circuito: Circuit) -> tuple:
    """(componente, spec) de la única fuente con onda, que tiene que ser `sine`."""
    from academic_core.domain.circuits.circuits.transitorio_ondas import _spec
    con_onda = [c for c in circuito.components
                if c.type.upper() in ("V", "I") and (c.parameters or {}).get("wave") is not None]
    con_onda = [(c, _spec(c)) for c in con_onda]
    con_onda = [(c, s) for c, s in con_onda if s["type"] != "dc"]
    if not con_onda:
        raise EntradaInvalida("sin fuente con onda no hay régimen de gran señal (es un DC)")
    if len(con_onda) > 1:
        raise EntradaInvalida(
            f"{', '.join(c.ref for c, _s in con_onda)}: más de una fuente con onda; la "
            "gran señal de aquí cubre una sola senoide (las demás fuentes, DC)")
    c, s = con_onda[0]
    if s["type"] != "sine":
        raise EntradaInvalida(f"{c.ref}: onda {s['type']!r}; la gran señal de aquí cubre `sine`")
    if s["va"] == 0:
        raise EntradaInvalida(f"{c.ref}: amplitud 0: no hay señal")
    return c, s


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
        traza=traza, _onda=onda)


# --------------------------------------------------------------------------- #
# Entrada pública
# --------------------------------------------------------------------------- #

def solve_gran_senal(circuito: Circuit, modelos: dict, salida, armonicos: int = 10,
                     traza: Traza | None = None, estado=None) -> InformeGranSenal:
    """Régimen permanente de **gran señal** de un circuito con diodos a tramos y una
    fuente senoidal: media, eficaz, armónicos (a_k, b_k) y distorsión de `salida`.

    `salida`: un nudo o un par `(a, b)` (tensión diferencial) si no hay
    almacenadores; con C o L, la ref de un almacenador (su tensión o su corriente).
    `modelos`: ref del diodo → `tramos.ModeloDiodo`. `estado` (solo con
    almacenadores): el `EstadoInicial` desde el que se llega al régimen (por
    defecto, reposo); el régimen puede depender de él si hay más de uno.
    """
    traza = Traza() if traza is None else traza
    if not isinstance(armonicos, int) or isinstance(armonicos, bool) or armonicos < 1:
        raise EntradaInvalida("`armonicos` es un entero ≥ 1")
    modelos = {str(k).upper(): v for k, v in (modelos or {}).items()}
    if not modelos:
        raise EntradaInvalida("sin diodos la red es lineal: es `solve_fasorial`")
    raros = sorted(c.ref for c in circuito.components if c.type.upper() in ("Q", "M", "J"))
    if raros:
        raise EntradaInvalida(f"transistores {raros}: la gran señal de aquí es de diodos a "
                              "tramos; va por el transitorio numérico")
    sin = sorted(c.ref for c in circuito.components
                 if c.type.upper() == "D" and c.ref.upper() not in modelos)
    if sin:
        raise EntradaInvalida(f"diodos sin modelo a tramos: {sin}")
    fuente, spec = _fuente_seno(circuito)
    if any(c.type.upper() in ("C", "L") for c in circuito.components):
        return _con_memoria(circuito, modelos, fuente, spec, salida, armonicos, traza, estado)
    if estado is not None:
        raise EntradaInvalida("sin almacenadores no hay estado inicial que dar")
    return _sin_memoria(circuito, modelos, fuente, spec, salida, armonicos, traza)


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


def _con_memoria(circuito, modelos, fuente, spec, salida, n_arm, traza, estado):
    from academic_core.domain.circuits.circuits import transitorio as T
    from academic_core.domain.circuits.circuits.transitorio_periodico import _Bloque
    from academic_core.domain.circuits.math.trig import (
        decimal_cos, decimal_pi, decimal_sin, make_context,
    )
    if isinstance(salida, (tuple, list)):
        raise EntradaInvalida("con almacenadores la salida es la ref de un C o una L "
                              "(su tensión o su corriente), no un par de nudos")
    ref = str(salida).upper()
    alm = sorted(c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L"))
    if ref not in alm:
        raise EntradaInvalida(
            f"con almacenadores la salida es una variable de estado ({', '.join(alm)}); "
            f"{salida!r} no lo es")
    if estado is None:
        estado = T.EstadoInicial("valores", valores={r: Fraction(0) for r in alm})
    sol = T.solve_con_diodos([T.Tramo(circuito, Fraction(0), None)], ref, modelos, estado,
                             traza)
    cierre = sol.tramos[-1]
    bloque = cierre.terminos[0] if cierre.terminos else None
    if cierre.t_fin is not None or not isinstance(bloque, _Bloque):
        raise EntradaInvalida(
            "el transitorio no cierra un régimen periódico (sigue bajo demanda): sin "
            "periodo que analizar")
    if len(bloque.sols) != 1:
        raise EntradaInvalida(
            f"el régimen se repite cada {len(bloque.sols)} periodos (subarmónico): su "
            "espectro tiene rayas entre los armónicos de la fuente; no se da aquí")
    with con_precision():
        periodo = 1 / spec["freq"]
        if abs(bloque.periodo - periodo) > Decimal("1e-40") * periodo:
            raise InvarianteRota(f"el periodo del cierre ({bloque.periodo}) no es 1/f")
    uno = bloque.sols[0]
    t_cierre = cierre.t_ini

    def integra(n: int) -> list:
        """[∫x, ∫x², ∫x·cos kφ, ∫x·sin kφ (k = 1..N)] sobre el periodo del bloque."""
        xs, ws = _gauss_legendre(n)
        with con_precision():
            ctx = make_context()
            dos_pi_f = 2 * decimal_pi(ctx) * spec["freq"]
            acc = [Decimal(0)] * (2 + 2 * n_arm)
            for tr in uno.tramos:
                a, b = T._D(tr.t_ini), T._D(tr.t_fin)
                medio, semi = (a + b) / 2, (b - a) / 2
                if semi <= 0:
                    continue
                for x, w in zip(xs, ws):
                    t = medio + semi * x
                    v = uno.evalua(t)
                    phi = dos_pi_f * (t - spec["td"])
                    peso = w * semi
                    acc[0] += peso * v
                    acc[1] += peso * v * v
                    for k in range(1, n_arm + 1):
                        acc[2 * k] += peso * v * decimal_cos(k * phi, ctx)
                        acc[2 * k + 1] += peso * v * decimal_sin(k * phi, ctx)
            return acc

    bajo, alto = integra(ORDENES[0]), integra(ORDENES[1])
    with con_precision():
        media = alto[0] / periodo
        eficaz = (alto[1] / periodo).sqrt()
        escala = max(eficaz, Decimal("1e-30"))
        error = max(abs(x - y) for x, y in zip(bajo, alto)) / (periodo * escala)
        # en x² la discrepancia va con el eficaz al cuadrado
        error = max(error, abs(bajo[1] - alto[1]) / (periodo * escala * escala))
        if error > TOL_CUADRATURA:
            raise InvarianteRota(
                f"la cuadratura no cierra: los órdenes {ORDENES[0]} y {ORDENES[1]} "
                f"difieren {error:.3E} (relativo al eficaz); no se dan armónicos")
        arm = tuple(Armonico(k, 2 * alto[2 * k] / periodo, 2 * alto[2 * k + 1] / periodo)
                    for k in range(1, n_arm + 1))
    traza.anade("VERIFY", "GRAN_SEÑAL", "cuadratura de Gauss-Legendre por trozos",
                despues=f"{len(uno.tramos)} trozo(s); órdenes {ORDENES[0]} y {ORDENES[1]} "
                        f"coinciden a {error:.3E}",
                motivo="cada trozo del periodo es analítico (estado de los diodos fijo)")

    def onda(t) -> Decimal:
        # el bloque se repite hacia delante y hacia atrás: vale para cualquier t
        with con_precision():
            tt = Fraction(t)
            return bloque.evalua(Decimal(tt.numerator) / Decimal(tt.denominator)
                                 - T._D(t_cierre))

    return InformeGranSenal(
        fuente.ref.upper(), ref, spec["freq"], spec["td"], media, eficaz, arm, "transitorio",
        (),
        f"régimen periódico por el cierre numérico del transitorio con diodos (estado "
        f"repetido a 10⁻²⁵, desde t = {t_cierre} s); coeficientes por Gauss-Legendre en "
        f"{len(uno.tramos)} trozo(s) analítico(s)",
        error_estimado=error, traza=traza, _onda=onda)
