# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, cuarta tanda): op-amps reales en la síntesis, exacto.

`materializa` monta las etapas con op-amps ideales (O). Aquí cada O se sustituye
por el **macromodelo de un polo** (ganancia en lazo abierto finita y producto
ganancia-ancho de banda finito):

    A(s) = A0 / (1 + s/ωp),   ωp = GBW/A0   (GBW en rad/s)

montado con elementos que el MNA en s ya estampa exacto: una E de ganancia A0
controlada por (v+ − v−) hacia un nudo interno, una R de 1 Ω y una C = A0/GBW F a
masa (el polo), y una E de ganancia 1 que copia ese nudo a la salida (salida de
impedancia nula). Sin `gbw`, solo la ganancia finita: una E de ganancia A0.

* H(jω) del circuito real sale **exacta** (MNA en s de `laplace_circuito` con ω
  racional) si A0 y A0/GBW son decimales finitos; si no, la C va redondeada a 50
  cifras y `exacto = False` (igual que en `materializa`).
* `efecto_opamp` da H ideal y real y la desviación en dB (|H|² exacto, logaritmo a
  50 cifras) y en fase (a 50 cifras).
* `sintesis_tolerancias.sensibilidad_tolerancias(..., opamp=(A0, GBW))` analiza
  las tolerancias **con** el op-amp real.

GBW va en **rad/s**: con f_t en Hz, ω_t = 2π·f_t es irracional y no entra exacto
(se rehúsa un float; quien llama redondea y lo dice).

Fuera: saturación, slew rate, offset, impedancias de entrada/salida finitas,
segundo polo; el ruido.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["EfectoOpamp", "con_opamp_real", "efecto_opamp"]


def _dec(x: Fraction) -> tuple[Decimal, bool]:
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        d = Decimal(x.numerator) / Decimal(x.denominator)
    return d, Fraction(d) == x


def _fr(x, nombre: str) -> Fraction:
    if isinstance(x, float):
        raise EntradaInvalida(f"{nombre} llegó como float ({x!r}); da un Fraction o un Decimal")
    try:
        return Fraction(x)
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida(f"{nombre} no es un número: {x!r}") from exc


def con_opamp_real(circuito, a0, gbw=None):
    """Copia de ``circuito`` con cada O cambiado por el macromodelo de un polo.

    Devuelve ``(circuito, exacto, internos)``; ``exacto`` es False si A0/GBW no es
    un decimal finito (la C del polo va a 50 cifras); ``internos``, las refs de
    los elementos del macromodelo (numeradas tras las del circuito)."""
    import re
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    a0 = _fr(a0, "A0")
    if a0 <= 0:
        raise EntradaInvalida("A0 > 0")
    g, exacto = _dec(a0)
    if not exacto:
        raise EntradaInvalida(f"A0 = {a0} no es decimal finito")
    cp = None
    if gbw is not None:
        gbw = _fr(gbw, "GBW")
        if gbw <= 0:
            raise EntradaInvalida("GBW > 0 (rad/s)")
        cp, exacto = _dec(a0 / gbw)
    uno = parse_unit("1")
    nuevo = Circuit(circuito.name)
    nets = {n for comp in circuito.components for n in comp.pins.values()}
    hay, internos = False, set()
    siguiente = {}
    for comp in circuito.components:
        m = re.match(r"^([A-Z])(\d+)$", comp.ref.upper())
        if m:
            siguiente[m.group(1)] = max(siguiente.get(m.group(1), 0), int(m.group(2)))

    def ref_nueva(t):
        siguiente[t] = siguiente.get(t, 0) + 1
        internos.add(f"{t}{siguiente[t]}")
        return f"{t}{siguiente[t]}"
    for comp in circuito.components:
        if comp.type.upper() != "O":
            nuevo.add(comp)
            continue
        hay = True
        mas, menos, sal = comp.pins["+"], comp.pins["-"], comp.pins["o"]
        ref = comp.ref.upper()
        if cp is None:
            nuevo.add(Component(ref_nueva("E"), "E", Quantity(g, uno), {"+": sal, "-": "0"},
                                {"cp": mas, "cn": menos}))
            continue
        a, b = f"{ref}_a", f"{ref}_p"
        if a in nets or b in nets:
            raise EntradaInvalida(f"los nudos internos {a}/{b} ya existen en el circuito")
        nuevo.add(Component(ref_nueva("E"), "E", Quantity(g, uno), {"+": a, "-": "0"},
                            {"cp": mas, "cn": menos}))
        nuevo.add(Component(ref_nueva("R"), "R", Quantity(Decimal(1), parse_unit("ohm")),
                            {"1": a, "2": b}))
        nuevo.add(Component(ref_nueva("C"), "C", Quantity(cp, parse_unit("F")), {"1": b, "2": "0"}))
        nuevo.add(Component(ref_nueva("E"), "E", Quantity(Decimal(1), uno), {"+": sal, "-": "0"},
                            {"cp": b, "cn": "0"}))
    if not hay:
        raise EntradaInvalida("el circuito no tiene op-amps (O)")
    nuevo.nets.update(circuito.nets)
    return nuevo, exacto, internos


@dataclass
class EfectoOpamp:
    frecuencias: tuple
    ideal: tuple                    # H(jω) con O ideales (RationalComplex)
    real: tuple                     # con el macromodelo
    desvio_db: tuple                # 20·log10(|H_real|/|H_ideal|), 50 cifras
    desvio_fase: tuple              # arg(H_real/H_ideal) en rad, 50 cifras
    exacto: bool = True
    comprobaciones: list = field(default_factory=list)

    @property
    def peor_db(self) -> Decimal:
        return max(abs(d) for d in self.desvio_db)


def efecto_opamp(circuito, salida: str, a0, gbw, frecuencias) -> EfectoOpamp:
    from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
    from academic_core.domain.circuits.circuits.contrato import con_precision
    ws = tuple(Fraction(w) for w in frecuencias)
    if not ws or any(w <= 0 for w in ws):
        raise EntradaInvalida("hace falta al menos una ω > 0")
    real_c, exacto, _ = con_opamp_real(circuito, a0, gbw)
    ideal = ST._h_en(circuito, salida, {}, ws)
    real = ST._h_en(real_c, salida, {}, ws)
    dbs, fases = [], []
    for hi, hr in zip(ideal, real):
        if hi.is_zero_exact():
            raise EntradaInvalida("H ideal = 0 en la rejilla: la desviación relativa no existe")
        q = hr / hi
        with con_precision():
            dbs.append(+(ST._db(hr) - ST._db(hi)))
            fases.append(_atan2(q.im, q.re))
    notas = [f"macromodelo de un polo (A0 = {a0}, GBW = {gbw} rad/s); H real "
             f"{'exacta' if exacto else 'con la C del polo a 50 cifras'} en {len(ws)} ω"]
    return EfectoOpamp(ws, ideal, real, tuple(dbs), tuple(fases), exacto, notas)


def _atan2(y: Fraction, x: Fraction) -> Decimal:
    """arg(x + jy) a 50 cifras (`math.trig.decimal_atan2` del motor)."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.math.trig import decimal_atan2
    with con_precision():
        yd = Decimal(y.numerator) / Decimal(y.denominator)
        xd = Decimal(x.numerator) / Decimal(x.denominator)
        return +decimal_atan2(yd, xd)
