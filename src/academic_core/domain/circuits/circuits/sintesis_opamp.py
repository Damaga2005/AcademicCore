# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, cuarta tanda): op-amps reales en la síntesis, exacto.

`materializa` monta las etapas con op-amps ideales (O). Aquí cada O se sustituye
por el **macromodelo de un polo** (ganancia en lazo abierto finita y producto
ganancia-ancho de banda finito):

    A(s) = A0 / (1 + s/ωp),   ωp = GBW/A0   (GBW en rad/s)

montado con elementos que el MNA en s ya estampa exacto: una E de ganancia A0
controlada por (v+ − v−) hacia un nodo interno, una R de 1 Ω y una C = A0/GBW F a
masa (el polo), y una E de ganancia 1 que copia ese nodo a la salida (salida de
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

Desde la quinta tanda (2026-11-09): segundo polo (`polo2`), resistencia de
entrada diferencial (`rin`) y de salida (`rout`). Desde la séptima: valores
distintos en cada O (`por_opamp`).

Desde la octava: **offset en DC** (`offset_opamp`): tensión de offset de entrada
Vos y corrientes de polarización Ib/Ios, lineales en DC, con la contribución exacta
de cada una a la salida y el peor caso exacto (Σ|coeficiente|·valor).

Desde la décima: **saturación y slew rate** (`con_limites`): el macromodelo de un
polo con la tensión del polo sujeta a [Vsat−, Vsat+] y la corriente de su C a
±SR·C por diodos ideales a tramos (lineal a trozos: lo resuelven `tramos` en DC y
el transitorio con diodos de `transitorio_ondas` en el tiempo, a 50 cifras).

Con `rout` desde la undécima y con `polo2` y `rin` desde la duodécima. Desde la
decimotercera, la deriva térmica lineal del offset (`tc_vos`, `tc_ib`, `tc_ios`,
`delta_t` en `offset_opamp`).

Fuera: impedancia de modo común; el ruido; la recuperación de saturación (el
modelo sale de ella sin retardo); un modelo térmico (la deriva la da quien llama).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["RangoLineal", "rango_lineal", "ConLimites", "EfectoOpamp", "OffsetOpamp", "aplica_opamp", "con_limites",
           "con_opamp_real", "dc_con_limites", "efecto_opamp", "offset_opamp",
           "transitorio_con_limites", "ConRecuperacion", "transitorio_con_recuperacion"]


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


def _parametros(a0, gbw, polo2, rin, rout):
    """(ganancia, capacidades de los polos, resistencias, exacto) de un O."""
    a0 = _fr(a0, "A0")
    if a0 <= 0:
        raise EntradaInvalida("A0 > 0")
    g, exacto = _dec(a0)
    if not exacto:
        raise EntradaInvalida(f"A0 = {a0} no es decimal finito")
    celdas = []                         # capacidad de cada polo (Decimal)
    if gbw is not None:
        gbw = _fr(gbw, "GBW")
        if gbw <= 0:
            raise EntradaInvalida("GBW > 0 (rad/s)")
        cp, ex = _dec(a0 / gbw)
        exacto = exacto and ex
        celdas.append(cp)
    if polo2 is not None:
        if gbw is None:
            raise EntradaInvalida("el segundo polo exige GBW (el primero)")
        polo2 = _fr(polo2, "polo2")
        if polo2 <= 0:
            raise EntradaInvalida("polo2 > 0 (rad/s)")
        c2, ex = _dec(1 / polo2)
        exacto = exacto and ex
        celdas.append(c2)
    resis = {}
    for nombre, v in (("rin", rin), ("rout", rout)):
        if v is not None:
            v = _fr(v, nombre)
            if v <= 0:
                raise EntradaInvalida(f"{nombre} > 0 (Ω)")
            d, ex = _dec(v)
            if not ex:
                raise EntradaInvalida(f"{nombre} = {v} no es decimal finito")
            resis[nombre] = d
    return g, celdas, resis, exacto


CLAVES = ("a0", "gbw", "polo2", "rin", "rout")


def con_opamp_real(circuito, a0, gbw=None, *, polo2=None, rin=None, rout=None,
                   por_opamp=None):
    """Copia de ``circuito`` con cada O cambiado por el macromodelo.

    Sin `gbw`: ganancia finita A0. Con `gbw` (rad/s): un polo en GBW/A0. Con
    `polo2` (rad/s, exige `gbw`; quinta tanda): un segundo polo,
    A(s) = A0/((1 + s·A0/GBW)(1 + s/ω₂)), por otra celda R = 1 Ω, C = 1/ω₂ F y un
    seguidor. `rin` (Ω): resistencia entre + y −. `rout` (Ω): en serie con la
    salida. `por_opamp` (séptima tanda): ref de un O → dict con algunas de esas
    claves, que mandan sobre las comunes en ese O (op-amps distintos; `None` quita
    el valor común, p. ej. ``{"gbw": None}`` deja ese O sin polo).

    Devuelve ``(circuito, exacto, internos)``; ``exacto`` es False si A0/GBW o
    1/ω₂ no son decimales finitos (la C va a 50 cifras); ``internos``, las refs
    de los elementos del macromodelo (numeradas tras las del circuito)."""
    import re
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    comun = dict(zip(CLAVES, (a0, gbw, polo2, rin, rout)))
    refs_o = {c.ref.upper() for c in circuito.components if c.type.upper() == "O"}
    por = {}
    for r, d in (por_opamp or {}).items():
        if str(r).upper() not in refs_o:
            raise EntradaInvalida(f"por_opamp: {r} no es un O del circuito")
        if not isinstance(d, dict) or set(d) - set(CLAVES):
            raise EntradaInvalida(f"por_opamp[{r}]: un dict con claves de {', '.join(CLAVES)}")
        por[str(r).upper()] = dict(d)
    _parametros(**comun)                # los comunes se validan aunque un O los cambie
    params = {r: _parametros(**{**comun, **por.get(r, {})}) for r in sorted(refs_o)}
    exacto = all(p[3] for p in params.values())
    uno, ohm = parse_unit("1"), parse_unit("ohm")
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
        g, celdas, resis, _ = params[ref]
        nudos = [f"{ref}_{x}" for x in ("a", "p", "q", "p2", "r")]
        if any(n in nets for n in nudos):
            raise EntradaInvalida(f"los nodos internos {'/'.join(nudos)} ya existen en el circuito")
        if "rin" in resis:
            nuevo.add(Component(ref_nueva("R"), "R", Quantity(resis["rin"], ohm),
                                {"1": mas, "2": menos}))
        final = f"{ref}_r" if "rout" in resis else sal
        # E de ganancia A0 a la primera celda (o al final si no hay polos)
        cur = f"{ref}_a" if celdas else final
        nuevo.add(Component(ref_nueva("E"), "E", Quantity(g, uno), {"+": cur, "-": "0"},
                            {"cp": mas, "cn": menos}))
        for k, cap in enumerate(celdas):
            p = f"{ref}_p" if k == 0 else f"{ref}_p2"
            nuevo.add(Component(ref_nueva("R"), "R", Quantity(Decimal(1), ohm), {"1": cur, "2": p}))
            nuevo.add(Component(ref_nueva("C"), "C", Quantity(cap, parse_unit("F")),
                                {"1": p, "2": "0"}))
            cur = final if k == len(celdas) - 1 else f"{ref}_q"
            nuevo.add(Component(ref_nueva("E"), "E", Quantity(Decimal(1), uno),
                                {"+": cur, "-": "0"}, {"cp": p, "cn": "0"}))
        if "rout" in resis:
            nuevo.add(Component(ref_nueva("R"), "R", Quantity(resis["rout"], ohm),
                                {"1": final, "2": sal}))
    if not hay:
        raise EntradaInvalida("el circuito no tiene op-amps (O)")
    nuevo.nets.update(circuito.nets)
    return nuevo, exacto, internos


def aplica_opamp(circuito, opamp):
    """``opamp``: ``(A0, GBW)`` o un dict con las claves de `con_opamp_real`
    (``a0``, ``gbw``, ``polo2``, ``rin``, ``rout``, ``por_opamp``)."""
    if isinstance(opamp, dict):
        extra = set(opamp) - {"a0", "gbw", "polo2", "rin", "rout", "por_opamp"}
        if extra or "a0" not in opamp:
            raise EntradaInvalida(f"op-amp: claves {sorted(opamp)}; hace falta a0 "
                                  "y solo gbw, polo2, rin, rout, por_opamp")
        o = dict(opamp)
        return con_opamp_real(circuito, o.pop("a0"), o.pop("gbw", None), **o)
    return con_opamp_real(circuito, *opamp)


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


def efecto_opamp(circuito, salida: str, a0, gbw, frecuencias, **extra) -> EfectoOpamp:
    """``extra``: ``polo2``, ``rin``, ``rout`` de `con_opamp_real`."""
    from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
    from academic_core.domain.circuits.circuits.contrato import con_precision
    ws = tuple(Fraction(w) for w in frecuencias)
    if not ws or any(w <= 0 for w in ws):
        raise EntradaInvalida("hace falta al menos una ω > 0")
    real_c, exacto, _ = con_opamp_real(circuito, a0, gbw, **extra)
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
    otros = "".join(f", {k} = {v}" for k, v in extra.items() if v is not None)
    notas = [f"macromodelo (A0 = {a0}, GBW = {gbw} rad/s{otros}); H real "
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


@dataclass
class OffsetOpamp:
    salida: str
    coeficientes: dict              # (O, "vos" | "ib" | "ios") → ∂V_salida/∂x, exacto (V/V, V/A)
    valores: dict                   # (O, clave) → |x| máximo dado
    peor: Fraction                  # máx |V_salida| con |x| ≤ valor, signos libres: Σ|c|·x
    comprobaciones: list = field(default_factory=list)

    def salida_con(self, signos: dict) -> Fraction:
        """V de salida con cada x = signo·valor (signos: (O, clave) → ±1; falta = +1)."""
        return sum((c * self.valores[k] * signos.get(k, 1) for k, c in self.coeficientes.items()),
                   Fraction(0))


def offset_opamp(circuito, salida: str, vos=0, ib=0, ios=0, *, opamp=None,
                 por_opamp=None, tc_vos=0, tc_ib=0, tc_ios=0, delta_t=0) -> OffsetOpamp:
    """Error de DC en ``salida`` por el offset de los op-amps (octava tanda).

    Cada O lleva una fuente Vos en serie con su entrada + (v+ efectiva = v+ + Vos)
    y una corriente que **entra** en cada entrada, Ib+ = Ib + Ios/2 e
    Ib− = Ib − Ios/2 (Ios = Ib+ − Ib−). Las fuentes de señal se anulan (V en
    cortocircuito, I abierta) y se resuelve en s = 0 con el MNA en s exacto (la C del
    polo del macromodelo no estampa en s = 0: su redondeo no entra). Por
    linealidad, V = Σ c·x con c exacto, y el peor caso con |x| ≤ valor y signos
    libres es Σ|c|·valor, **exacto** (sin muestrear esquinas).

    **Deriva térmica** (decimotercera tanda): ``tc_vos`` (V/K), ``tc_ib`` y
    ``tc_ios`` (A/K) y ``delta_t`` (K, ≥ 0, la desviación máxima de la temperatura
    de referencia): cada máximo pasa a valor + |tc|·ΔT (el peor caso de una deriva
    lineal en [T₀ − ΔT, T₀ + ΔT], de signo libre); la salida sigue siendo lineal en
    ellos y el peor caso, exacto. La deriva lineal es la que da quien llama (la de
    la hoja de datos): no es un modelo térmico.

    ``vos`` (V), ``ib`` e ``ios`` (A): valores máximos, comunes a todos los O;
    ``por_opamp``: ref → dict con algunas de esas claves. ``opamp``: el macromodelo
    de `aplica_opamp` (A0 finita; sin él, O ideal). Sin camino de DC (un
    integrador ideal) el offset no tiene valor finito: se rehúsa."""
    import dataclasses as dc
    import re
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from academic_core.domain.circuits.units import Quantity, parse_unit
    claves = ("vos", "ib", "ios")
    tcs = ("tc_vos", "tc_ib", "tc_ios")
    comun = {k: _fr(v, k) for k, v in zip(claves + tcs, (vos, ib, ios, tc_vos, tc_ib, tc_ios))}
    delta_t = _fr(delta_t, "delta_t")
    if delta_t < 0:
        raise EntradaInvalida("delta_t ≥ 0 (K): la desviación máxima de temperatura")
    os_ = [c for c in circuito.components if c.type.upper() == "O"]
    if not os_:
        raise EntradaInvalida("el circuito no tiene op-amps (O)")
    refs_o = {c.ref.upper() for c in os_}
    por = {}
    for r, d in (por_opamp or {}).items():
        if str(r).upper() not in refs_o:
            raise EntradaInvalida(f"por_opamp: {r} no es un O del circuito")
        if not isinstance(d, dict) or set(d) - set(claves + tcs):
            raise EntradaInvalida(f"por_opamp[{r}]: un dict con claves de "
                                  f"{', '.join(claves + tcs)}")
        por[str(r).upper()] = {k: _fr(v, k) for k, v in d.items()}
    valores = {}
    for r in sorted(refs_o):
        for k in claves:
            v = por.get(r, {}).get(k, comun[k])
            if v < 0:
                raise EntradaInvalida(f"{k} de {r}: el valor máximo, ≥ 0 (el signo es libre)")
            v = v + abs(por.get(r, {}).get(f"tc_{k}", comun[f"tc_{k}"])) * delta_t
            if not _dec(v)[1]:
                raise EntradaInvalida(f"{k} de {r} = {v} no es decimal finito")
            valores[(r, k)] = v
    nets = {n for c in circuito.components for n in c.pins.values()}
    siguiente = {}
    for c in circuito.components:
        m = re.match(r"^([A-Z])(\d+)$", c.ref.upper())
        if m:
            siguiente[m.group(1)] = max(siguiente.get(m.group(1), 0), int(m.group(2)))

    def ref_nueva(t):
        siguiente[t] = siguiente.get(t, 0) + 1
        return f"{t}{siguiente[t]}"
    voltio, amperio = parse_unit("V"), parse_unit("A")
    cero_v = Quantity(Decimal(0), voltio)
    base, fuentes = Circuit(circuito.name), {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "I":
            continue                                      # señal anulada: abierta
        if t == "V":
            base.add(Component(c.ref, "V", cero_v, dict(c.pins)))     # señal anulada: corto
            continue
        if t != "O":
            base.add(c)
            continue
        r = c.ref.upper()
        nudo = f"{r}_os"
        if nudo in nets:
            raise EntradaInvalida(f"el nodo interno {nudo} ya existe en el circuito")
        base.add(dc.replace(c, pins={**c.pins, "+": nudo}))
        fv, fp, fm = ref_nueva("V"), ref_nueva("I"), ref_nueva("I")
        fuentes[(r, "vos")] = fv
        fuentes[(r, "i+")], fuentes[(r, "i-")] = fp, fm
        base.add(Component(fv, "V", cero_v, {"+": nudo, "-": c.pins["+"]}))
        # una I de «+» a «−» inyecta en «+»: de la entrada a masa = corriente que entra en el O
        base.add(Component(fp, "I", Quantity(Decimal(0), amperio), {"+": "0", "-": c.pins["+"]}))
        base.add(Component(fm, "I", Quantity(Decimal(0), amperio), {"+": "0", "-": c.pins["-"]}))
    base.nets.update(circuito.nets)

    def respuesta(ref_fuente) -> Fraction:
        circ = Circuit(base.name)
        for c in base.components:
            if c.ref == ref_fuente:
                c = dc.replace(c, value=Quantity(Decimal(1), c.value.unit))
            circ.add(c)
        circ.nets.update(base.nets)
        if opamp is not None:
            circ, _ex, _int = aplica_opamp(circ, opamp)
        h = LC.tension_en_s(circ, salida, escalon=False)
        num, den = h.num, h.den           # canónica: sin factores comunes (tampoco s)
        if Fraction(den[-1]) == 0:
            raise EntradaInvalida(f"{salida}: sin camino de DC desde {ref_fuente} (p. ej. un "
                                  "integrador ideal): el offset no tiene valor finito (satura)")
        return Fraction(num[-1]) / Fraction(den[-1])
    coef = {}
    for r in sorted(refs_o):
        gp, gm = respuesta(fuentes[(r, "i+")]), respuesta(fuentes[(r, "i-")])
        coef[(r, "vos")] = respuesta(fuentes[(r, "vos")])
        coef[(r, "ib")] = gp + gm
        coef[(r, "ios")] = (gp - gm) / 2
    peor = sum((abs(c) * valores[k] for k, c in coef.items()), Fraction(0))
    notas = [f"offset en DC (s = 0) de {len(refs_o)} O, {3 * len(refs_o)} resoluciones exactas "
             "(superposición: una fuente de offset a 1 y las demás a 0, señal anulada); peor "
             "caso exacto Σ|c|·valor (lineal, signos libres)",
             "op-amp " + ("ideal" if opamp is None else "con el macromodelo (A0 finita; la C "
                          "de los polos no estampa en s = 0)")]
    return OffsetOpamp(salida, coef, valores, peor, notas)


@dataclass
class ConLimites:
    circuito: object                # con cada O cambiado por el macromodelo con límites
    modelos: dict                   # ref de diodo → tramos.ModeloDiodo (IDEAL)
    polos: dict                     # ref del O → ref de la C de su polo (su salida = v_C)
    salidas: dict                   # ref del O → nodo de su salida
    comprobaciones: list = field(default_factory=list)
    #: ref del O → (nodo c, ref de la C sujeta | None, ((diodo, Vsat+), (diodo, Vsat−)))
    sujeciones: dict = field(default_factory=dict)


def con_limites(circuito, a0, gbw=None, *, vsat, vsat_neg=None, slew=None,
                rout=None, polo2=None, rin=None) -> ConLimites:
    """Cada O como el macromodelo de un polo con **saturación** y **slew rate**
    (décima tanda), lineal a trozos con diodos ideales:

    * E de ganancia A0 (de v+ − v−) → R 1 Ω → nodo b → R 1 Ω → nodo c, con
      C = A0/(2·GBW) de c a masa: sin límites, A(s) = A0/(1 + s·A0/GBW) igual que
      en `con_opamp_real` (la R del polo es 2 Ω); la salida copia c (E de ganancia
      1);
    * **saturación**: c sujeto a [Vsat−, Vsat+] por dos diodos a dos fuentes;
    * **slew rate** (con ``slew``, V/s): b sujeto a c ± SR·C por dos diodos a dos
      fuentes sobre una copia de c (E de ganancia 1, que se lleva la corriente del
      diodo a masa en vez de a la C), así que la corriente de la C, (b − c)/1 Ω, no pasa
      de SR·C y |dv_c/dt| ≤ SR.

    Sin ``gbw`` (sin polo) solo cabe la saturación, y en DC: E → R 1 Ω → c sujeto.
    ``rout`` (Ω, undécima tanda): en serie con la salida, tras el seguidor (la
    tensión sujeta es la interna: con carga, la salida satura por debajo de Vsat).
    ``polo2`` (rad/s, exige ``gbw``; duodécima): otra celda tras la sujeción, una
    copia de c → R 1 Ω → C = 1/ω₂, así que A(s) = A0/((1 + s·A0/GBW)(1 + s/ω₂)) y la
    salida, filtrada de una señal acotada, queda también en [Vsat−, Vsat+]; la C
    de la salida (la de ω₂) es entonces la de ``polos``. ``rin`` (Ω): entre + y −.
    ``vsat_neg`` por defecto −vsat. Todo decimal finito (A0/(2·GBW) incluido)."""
    import re
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
    from academic_core.domain.circuits.units import Quantity, parse_unit
    a0 = _fr(a0, "A0")
    if a0 <= 0 or not _dec(a0)[1]:
        raise EntradaInvalida("A0 > 0 y decimal finito")
    vp = _fr(vsat, "vsat")
    vn = -vp if vsat_neg is None else _fr(vsat_neg, "vsat_neg")
    # 2026-11-28: basta Vsat− < Vsat+ (antes Vsat− < 0 < Vsat+): un op-amp de alimentación
    # única (rieles en 0 y 10 V, MIT 6.01 F10) tiene un riel en 0
    if not vn < vp:
        raise EntradaInvalida("Vsat− < Vsat+")
    cap = None
    if gbw is not None:
        gbw = _fr(gbw, "GBW")
        if gbw <= 0:
            raise EntradaInvalida("GBW > 0 (rad/s)")
        cap = a0 / (2 * gbw)
    if slew is not None:
        if cap is None:
            raise EntradaInvalida("el slew rate exige GBW (la C del polo)")
        slew = _fr(slew, "slew")
        if slew <= 0:
            raise EntradaInvalida("slew > 0 (V/s)")
    if rout is not None:
        rout = _fr(rout, "rout")
        if rout <= 0:
            raise EntradaInvalida("rout > 0 (Ω)")
    if rin is not None:
        rin = _fr(rin, "rin")
        if rin <= 0:
            raise EntradaInvalida("rin > 0 (Ω)")
    cap2 = None
    if polo2 is not None:
        if cap is None:
            raise EntradaInvalida("el segundo polo exige GBW (el primero)")
        polo2 = _fr(polo2, "polo2")
        if polo2 <= 0:
            raise EntradaInvalida("polo2 > 0 (rad/s)")
        cap2 = 1 / polo2
    for nombre, v in (("vsat", vp), ("vsat_neg", vn), ("A0/(2·GBW)", cap), ("rout", rout),
                      ("rin", rin), ("1/ω₂", cap2),
                      ("SR·C", None if slew is None else slew * cap)):
        if v is not None and not _dec(v)[1]:
            raise EntradaInvalida(f"{nombre} = {v} no es decimal finito")
    voltio, ohm, uno = parse_unit("V"), parse_unit("ohm"), parse_unit("1")
    nets = {n for comp in circuito.components for n in comp.pins.values()}
    siguiente = {}
    for comp in circuito.components:
        m = re.match(r"^([A-Z])(\d+)$", comp.ref.upper())
        if m:
            siguiente[m.group(1)] = max(siguiente.get(m.group(1), 0), int(m.group(2)))

    def nueva(t):
        siguiente[t] = siguiente.get(t, 0) + 1
        return f"{t}{siguiente[t]}"

    def q(x, u):
        return Quantity(_dec(x)[0], u)
    nuevo = Circuit(circuito.name)
    modelos, polos, salidas, sujeciones = {}, {}, {}, {}
    for comp in circuito.components:
        if comp.type.upper() != "O":
            nuevo.add(comp)
            continue
        r = comp.ref.upper()
        mas, menos, sal = comp.pins["+"], comp.pins["-"], comp.pins["o"]
        a, b, c = f"{r}_a", f"{r}_b", f"{r}_c"
        hi, lo, sh, sl, cc = f"{r}_hi", f"{r}_lo", f"{r}_sh", f"{r}_sl", f"{r}_cc"
        ro, q2, p2 = f"{r}_r", f"{r}_q", f"{r}_p2"
        if any(n in nets for n in (a, b, c, hi, lo, sh, sl, cc, ro, q2, p2)):
            raise EntradaInvalida(f"los nodos internos de {r} ({a}, …) ya existen en el circuito")
        if rin is not None:
            nuevo.add(Component(nueva("R"), "R", q(rin, ohm), {"1": mas, "2": menos}))
        nuevo.add(Component(nueva("E"), "E", q(a0, uno), {"+": a, "-": "0"},
                            {"cp": mas, "cn": menos}))
        c_sujeta = None
        if cap is None:
            nuevo.add(Component(nueva("R"), "R", q(Fraction(1), ohm), {"1": a, "2": c}))
        else:
            nuevo.add(Component(nueva("R"), "R", q(Fraction(1), ohm), {"1": a, "2": b}))
            nuevo.add(Component(nueva("R"), "R", q(Fraction(1), ohm), {"1": b, "2": c}))
            rc = nueva("C")
            nuevo.add(Component(rc, "C", q(cap, parse_unit("F")), {"1": c, "2": "0"}))
            polos[r] = rc
            c_sujeta = rc
        # saturación: c ≤ Vsat+ (D de c a hi) y c ≥ Vsat− (D de lo a c)
        pareja = []
        for anodo, catodo, nudo_v, v in ((c, hi, hi, vp), (lo, c, lo, vn)):
            d = nueva("D")
            nuevo.add(Component(d, "D", None, {"A": anodo, "K": catodo}))
            modelos[d] = ModeloDiodo(d, "IDEAL", Fraction(0))
            nuevo.add(Component(nueva("V"), "V", q(v, voltio), {"+": nudo_v, "-": "0"}))
            pareja.append((d, v))
        sujeciones[r] = (c, c_sujeta, tuple(pareja))
        if slew is not None:
            k = slew * cap                       # |b − c| ≤ SR·C (corriente de la C ≤ SR·C)
            # las fuentes del límite van sobre una copia de c (E de ganancia 1): si
            # fueran sobre c, la corriente del diodo volvería a la C y no la limitaría
            nuevo.add(Component(nueva("E"), "E", q(Fraction(1), uno), {"+": cc, "-": "0"},
                                {"cp": c, "cn": "0"}))
            for anodo, catodo, nudo_v, signo in ((b, sh, sh, 1), (sl, b, sl, -1)):
                d = nueva("D")
                nuevo.add(Component(d, "D", None, {"A": anodo, "K": catodo}))
                modelos[d] = ModeloDiodo(d, "IDEAL", Fraction(0))
                nuevo.add(Component(nueva("V"), "V", q(signo * k, voltio), {"+": nudo_v, "-": cc}))
        fin = sal if rout is None else ro
        sale = c
        if cap2 is not None:           # segunda celda, tras la sujeción
            nuevo.add(Component(nueva("E"), "E", q(Fraction(1), uno), {"+": q2, "-": "0"},
                                {"cp": c, "cn": "0"}))
            nuevo.add(Component(nueva("R"), "R", q(Fraction(1), ohm), {"1": q2, "2": p2}))
            rc2 = nueva("C")
            nuevo.add(Component(rc2, "C", q(cap2, parse_unit("F")), {"1": p2, "2": "0"}))
            polos[r] = rc2
            sale = p2
        nuevo.add(Component(nueva("E"), "E", q(Fraction(1), uno), {"+": fin, "-": "0"},
                            {"cp": sale, "cn": "0"}))
        if rout is not None:
            nuevo.add(Component(nueva("R"), "R", q(rout, ohm), {"1": ro, "2": sal}))
        salidas[r] = sal
    if not salidas:
        raise EntradaInvalida("el circuito no tiene op-amps (O)")
    nuevo.nets.update(circuito.nets)
    notas = [f"macromodelo con límites de {len(salidas)} O: A0 = {a0}"
             + (f", GBW = {gbw} rad/s" if gbw is not None else ", sin polo")
             + f", Vsat ∈ [{vn}, {vp}] V" + (f", SR = {slew} V/s" if slew is not None else "")
             + (f", Rout = {rout} Ω" if rout is not None else "")
             + (f", ω₂ = {polo2} rad/s" if polo2 is not None else "")
             + (f", Rin = {rin} Ω" if rin is not None else "")
             + f"; {len(modelos)} diodos ideales (lineal a trozos)"]
    return ConLimites(nuevo, modelos, polos, salidas, notas, sujeciones)


def dc_con_limites(circuito, a0, *, vsat, vsat_neg=None, rout=None, rin=None):
    """Punto de trabajo DC con saturación (sin polo): `tramos.solve_piecewise` sobre
    `con_limites` (estados comprobados; el resolver DC de CI-1, a 28 cifras)."""
    from academic_core.domain.circuits.circuits.tramos import solve_piecewise
    m = con_limites(circuito, a0, vsat=vsat, vsat_neg=vsat_neg, rout=rout, rin=rin)
    return m, solve_piecewise(m.circuito, m.modelos)


def transitorio_con_limites(circuito, opamp: str, t_fin, a0, gbw, *, vsat, vsat_neg=None,
                            slew=None, iniciales=None, rout=None, polo2=None, rin=None):
    """Transitorio de la salida del O ``opamp`` (= v de la C de su polo) con
    saturación y slew rate, de 0 a ``t_fin``, por el transitorio con diodos general
    (`transitorio_ondas.a_tramos` con los modelos de `con_limites`: estados
    comprobados en cada trozo, cruces localizados; a 50 cifras, no exacto).
    ``iniciales``: ref → v_C(0⁻) o i_L(0⁻) de los almacenadores del circuito; las C
    de los polos parten de 0 salvo que se den por ``"O1"`` (la salida inicial)."""
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos
    m = con_limites(circuito, a0, gbw, vsat=vsat, vsat_neg=vsat_neg, slew=slew, rout=rout,
                    polo2=polo2, rin=rin)
    o = str(opamp).upper()
    if o not in m.polos:
        raise EntradaInvalida(f"{opamp} no es un O del circuito")
    vals = {}
    for comp in m.circuito.components:
        if comp.type.upper() in ("C", "L"):
            vals[comp.ref] = Fraction(0)
    for k, v in (iniciales or {}).items():
        k = str(k).upper()
        ref = m.polos.get(k, k)
        if ref not in vals:
            raise EntradaInvalida(f"condición inicial de {k}: no es un almacenador ni un O")
        vals[ref] = _fr(v, f"inicial de {k}")
    sol = a_tramos([Tramo(m.circuito, Fraction(0), Fraction(t_fin))], m.polos[o],
                   EstadoInicial("valores", valores=vals), modelos=m.modelos)
    return m, sol


# --------------------------------------------------------------------------- #
# Recuperación de la saturación con retardo (decimonovena tanda, 2026-11-10)
# --------------------------------------------------------------------------- #

@dataclass
class ConRecuperacion:
    """Transitorio con saturación y **tiempo de recuperación** (`t_rec`).

    `eventos`: `(t_salida, O, V_sujeta, t_suelta)` por cada vez que un O deja de
    estar sobreexcitado; entre `t_salida` y `t_suelta` su nodo interno sigue
    sujeto a `V_sujeta`. `piezas`: ref → `[(t_ini, t_fin, solución | constante)]`."""

    modelo: ConLimites
    referencia: str
    piezas: dict
    eventos: tuple
    t_rec: Fraction
    comprobaciones: list = field(default_factory=list)

    def evalua(self, t, ref: str | None = None) -> Decimal:
        from academic_core.domain.circuits.circuits.contrato import con_precision
        if isinstance(t, float):
            raise EntradaInvalida(f"t llegó como float ({t!r}); el dominio calcula exacto")
        r = self.referencia if ref is None else str(ref).upper()
        r = self.modelo.polos.get(r, r)
        if r not in self.piezas:
            raise EntradaInvalida(f"{ref} no se pidió en `observa` (ni es la salida)")
        with con_precision():
            td = _dec(Fraction(t))[0] if not isinstance(t, Decimal) else t
            ultima = self.piezas[r][-1]
            for ini, fin, que in self.piezas[r]:
                if ini <= td < fin or (que is ultima[2] and td == fin):
                    return +que if isinstance(que, Decimal) else que.evalua(td)
        raise EntradaInvalida(f"t = {t} fuera de [0, t_fin]")


def _en_espera(m: ConLimites, espera: dict):
    """El macromodelo con los O de `espera` (ref → (t_suelta, V)) sujetos: su nodo
    interno c atado a V por una fuente, sin sus dos diodos de saturación y sin la
    C de su primer polo (una C en paralelo con una fuente no tiene dinámica)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if not espera:
        return m.circuito, dict(m.modelos)
    fuera, fuentes = set(), []
    for r, (_ts, v) in espera.items():
        c, c_sujeta, pareja = m.sujeciones[r]
        fuera.update(d for d, _v in pareja)
        if c_sujeta is not None:
            fuera.add(c_sujeta)
        fuentes.append((c, v))
    usados = {comp.ref.upper() for comp in m.circuito.components}
    nuevo = Circuit(m.circuito.name + " [recuperación]")
    for comp in m.circuito.components:
        if comp.ref not in fuera:
            nuevo.add(comp)
    k = 9500
    for c, v in fuentes:
        while f"V{k}" in usados:
            k += 1
        usados.add(f"V{k}")
        nuevo.add(Component(f"V{k}", "V", Quantity(_dec(v)[0], parse_unit("V")),
                            {"+": c, "-": "0"}))
    nuevo.nets.update(m.circuito.nets)
    return nuevo, {d: mod for d, mod in m.modelos.items() if d not in fuera}


def transitorio_con_recuperacion(circuito, opamp: str, t_fin, a0, gbw, *, vsat, t_rec,
                                 vsat_neg=None, slew=None, iniciales=None, rout=None,
                                 polo2=None, rin=None, observa=()) -> ConRecuperacion:
    """L14 (2026-11-10, decimonovena tanda): la **recuperación de la saturación con
    retardo**, que `transitorio_con_limites` no modela (ahí el O sale de la
    saturación en el mismo instante en que deja de estar sobreexcitado).

    Modelo (el de las hojas de datos, «overload recovery time»): cuando la
    excitación interna deja de empujar contra el límite (el diodo de sujeción
    pasaría a OFF, en `t_salida`), el nodo interno **sigue sujeto** a ese Vsat
    durante `t_rec` segundos, haga lo que haga la entrada; después se suelta y
    sigue con el macromodelo de siempre desde v = Vsat. `t_rec` es un dato (el
    mismo para los dos límites y para todos los O): no se deduce de nada.

    Se resuelve por fases con `transitorio_ondas.a_tramos`: una fase acaba cuando
    un O que no está en espera sale de la saturación o cuando a uno en espera le
    toca soltarse; el estado de todos los almacenadores pasa de fase a fase (50
    cifras, no exacto). `observa`: otros almacenadores (o un O, por su salida)
    cuya x(t) también se quiere; cada uno cuesta una resolución más por fase.

    Con `t_rec = 0` es `transitorio_con_limites`."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos
    t_rec = _fr(t_rec, "t_rec")
    if t_rec < 0:
        raise EntradaInvalida("t_rec ≥ 0 (s)")
    t_fin = _fr(t_fin, "t_fin")
    if t_fin <= 0:
        raise EntradaInvalida("t_fin > 0 (s)")
    if gbw is None:
        raise EntradaInvalida("la recuperación en el tiempo exige GBW (el polo)")
    m = con_limites(circuito, a0, gbw, vsat=vsat, vsat_neg=vsat_neg, slew=slew, rout=rout,
                    polo2=polo2, rin=rin)
    o = str(opamp).upper()
    if o not in m.polos:
        raise EntradaInvalida(f"{opamp} no es un O del circuito")
    estado = {comp.ref: Fraction(0) for comp in m.circuito.components
              if comp.type.upper() in ("C", "L")}
    for k, v in (iniciales or {}).items():
        k = str(k).upper()
        ref = m.polos.get(k, k)
        if ref not in estado:
            raise EntradaInvalida(f"condición inicial de {k}: no es un almacenador ni un O")
        estado[ref] = _fr(v, f"inicial de {k}")
    refs = [m.polos[o]]
    for k in observa:
        k = str(k).upper()
        ref = m.polos.get(k, k)
        if ref not in estado:
            raise EntradaInvalida(f"observa {k}: no es un almacenador ni un O")
        if ref not in refs:
            refs.append(ref)
    if t_rec == 0:
        piezas = {}
        for ref in refs:
            sol = a_tramos([Tramo(m.circuito, Fraction(0), t_fin)], ref,
                           EstadoInicial("valores", valores=dict(estado)), modelos=m.modelos)
            piezas[ref] = [(Decimal(0), _dec(t_fin)[0], sol)]
        return ConRecuperacion(m, refs[0], piezas, (), t_rec,
                               ["t_rec = 0: el transitorio con límites de siempre"])
    c_de = {r: suj[1] for r, suj in m.sujeciones.items()}
    piezas = {ref: [] for ref in refs}
    eventos, espera = [], {}
    t = Fraction(0)
    fases = 0
    while t < t_fin:
        fases += 1
        if fases > 10000:  # pragma: no cover - cada fase avanza t (t_rec > 0)
            raise EntradaInvalida("demasiadas fases de recuperación")
        circ, modelos = _en_espera(m, espera)
        fin = min([t_fin] + [ts for ts, _v in espera.values()])
        alm = sorted(comp.ref for comp in circ.components if comp.type.upper() in ("C", "L"))
        corte = None
        nuevo_estado = {}
        if alm:
            presentes = [r for r in refs if r in alm]
            principal = presentes[0] if presentes else alm[0]
            ini = EstadoInicial("valores", valores={r: estado[r] for r in alm})
            sols = {principal: a_tramos([Tramo(circ, t, fin)], principal, ini,
                                        modelos=modelos or None)}
            sol = sols[principal]
            libres = {r: suj for r, suj in m.sujeciones.items() if r not in espera}
            for k in range(1, len(sol.tramos)):
                antes, ahora = sol.tramos[k - 1].estados, sol.tramos[k].estados
                for r, (_c, _cs, pareja) in sorted(libres.items()):
                    for d, v in pareja:
                        if antes.get(d) == "ON" and ahora.get(d) == "OFF":
                            corte = (Fraction(sol.tramos[k].t_ini), r, v, sol.tramos[k])
                            break
                    if corte:
                        break
                if corte:
                    break
            if corte is not None and corte[0] >= fin:
                corte = None
            fin_real = corte[0] if corte is not None else fin
            if corte is not None:
                if not corte[3].iniciales:
                    raise EntradaInvalida(
                        "el transitorio no dejó el estado en el instante de salida de la "
                        "saturación (tramo resuelto por otro camino): no se sigue")
                nuevo_estado = {r: Fraction(v) for r, v in corte[3].iniciales.items()}
            else:
                final = getattr(sol, "estado_final", None)
                if final is None:
                    raise EntradaInvalida("el transitorio no dejó su estado final: no se sigue")
                nuevo_estado = {r: Fraction(v) for r, v in final.items() if r in alm}
            for r in presentes[1:]:
                sols[r] = a_tramos([Tramo(circ, t, fin)], r, ini, modelos=modelos or None)
        else:
            sols, fin_real = {}, fin
        d_ini, d_fin = _dec(t)[0], _dec(fin_real)[0]
        for ref in refs:
            if ref in sols:
                piezas[ref].append((d_ini, d_fin, sols[ref]))
            else:
                # la C del polo de un O en espera: sujeta a su Vsat
                dueno = next(r for r, cs in c_de.items() if cs == ref)
                piezas[ref].append((d_ini, d_fin, _dec(espera[dueno][1])[0]))
        estado.update(nuevo_estado)
        for r in [r for r, (ts, _v) in espera.items() if ts <= fin_real]:
            del espera[r]
        if corte is not None:
            _t, r, v, _tr = corte
            suelta = fin_real + t_rec
            espera[r] = (suelta, v)
            if c_de[r] is not None:
                estado[c_de[r]] = v
            eventos.append((fin_real, r, v, suelta))
        t = fin_real
    notas = [f"recuperación de la saturación: t_rec = {t_rec} s, {len(eventos)} salida(s) de "
             f"la saturación, {fases} fase(s); el estado pasa entre fases a 50 cifras"]
    return ConRecuperacion(m, refs[0], piezas, tuple(eventos), t_rec, m.comprobaciones + notas)


@dataclass(frozen=True)
class RangoLineal:
    """Valores de la fuente ``fuente`` con **todos** los op-amp en zona lineal."""

    minimo: Fraction | None     # None: sin cota por abajo
    maximo: Fraction | None     # None: sin cota por arriba
    salidas: dict               # O -> texto de V(salida) en función de la fuente
    comprobacion: str


def rango_lineal(circuito, fuente: str, *, vsat, vsat_neg) -> RangoLineal:
    """2026-11-29: el rango de la fuente independiente ``fuente`` (V o I) en el que ningún
    op-amp ideal (``O``) satura con salidas entre ``vsat_neg`` y ``vsat``.

    Camino 1: con op-amps ideales el circuito es lineal en la fuente; el MNA simbólico
    (:func:`mna_simbolico.solucion_mna`) da cada salida como ``a·x + b`` exacto y el rango es la
    intersección de ``vsat_neg ≤ a·x + b ≤ vsat``. Camino 2: ``dc_con_limites`` (A0 = 1e6) dentro
    del rango debe tener todos los límites «OFF» y justo fuera de cada extremo, alguno «ON»; si
    no, ``EntradaInvalida`` (no se da un rango sin comprobar).
    """
    from academic_core.domain.circuits.circuits import mna_simbolico as M
    vp, vn = _fr(vsat, "vsat"), _fr(vsat_neg, "vsat_neg")
    if not vn < vp:
        raise EntradaInvalida("Vsat− < Vsat+")
    objetivo = next((c for c in circuito.components if c.ref == fuente), None)
    if objetivo is None or objetivo.type.upper() not in ("V", "I"):
        raise EntradaInvalida(f"{fuente} no es una fuente independiente del circuito")
    opamps = [c for c in circuito.components if c.type.upper() == "O"]
    if not opamps:
        raise EntradaInvalida("el circuito no tiene op-amps ideales (O)")
    x = "x_" + fuente
    sol = M.solucion_mna(circuito, {fuente: x})
    if sol is None or sol.estado != "SOLVED":
        raise EntradaInvalida("el MNA simbólico no resuelve el circuito: "
                              + (sol.comprobacion if sol else "fuera de alcance"))
    lo, hi = None, None
    salidas = {}
    for o in opamps:
        r = sol.tensiones[o.pins["o"]]
        salidas[o.ref] = r.texto
        b = r.evalua({x: Fraction(0)})
        a = r.evalua({x: Fraction(1)}) - b
        if r.evalua({x: Fraction(7)}) != 7 * a + b:
            raise EntradaInvalida(f"V({o.pins['o']}) no es lineal en {fuente}")
        if a == 0:
            if not vn <= b <= vp:
                raise EntradaInvalida(f"{o.ref} satura para todo valor de {fuente}")
            continue
        c1, c2 = sorted(((vn - b) / a, (vp - b) / a))
        lo = c1 if lo is None else max(lo, c1)
        hi = c2 if hi is None else min(hi, c2)
    if lo is not None and hi is not None and lo > hi:
        raise EntradaInvalida("no hay ningún valor sin saturar")
    comp = _comprueba_rango(circuito, fuente, lo, hi, vp, vn)
    return RangoLineal(lo, hi, salidas, comp)


def _con_fuente(circuito, fuente: str, valor: Fraction):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c2 = Circuit(f"{circuito.name}·{fuente}")
    for c in circuito.components:
        if c.ref == fuente:
            unidad = parse_unit("V" if c.type.upper() == "V" else "A")
            c2.add(Component(c.ref, c.type, Quantity(_dec(valor)[0], unidad), dict(c.pins), dict(c.parameters)))
        else:
            c2.add(c)
    return c2


def _comprueba_rango(circuito, fuente, lo, hi, vp, vn) -> str:
    def lineal(v) -> bool:
        _m, s = dc_con_limites(_con_fuente(circuito, fuente, v), Fraction(10 ** 6), vsat=vp, vsat_neg=vn)
        return all(e == "OFF" for e in s.estados.values())
    ancho = (hi - lo) if (lo is not None and hi is not None) else Fraction(1)
    paso = max(ancho / 100, Fraction(1, 1000)) if ancho else Fraction(1, 1000)
    dentro = ((lo + hi) / 2 if lo is not None and hi is not None
              else (lo + 1 if lo is not None else (hi - 1 if hi is not None else Fraction(0))))
    if not lineal(dentro):
        raise EntradaInvalida(f"comprobación: con {fuente} = {dentro} algún op-amp satura")
    for borde, signo in ((lo, -1), (hi, 1)):
        if borde is None:
            continue
        if not lineal(borde - signo * paso):
            raise EntradaInvalida(f"comprobación: justo dentro de {borde} algún op-amp satura")
        if lineal(borde + signo * paso):
            raise EntradaInvalida(f"comprobación: justo fuera de {borde} ningún op-amp satura")
    return "coincide con dc_con_limites (A0 = 1e6) dentro del rango y justo fuera de cada extremo"
