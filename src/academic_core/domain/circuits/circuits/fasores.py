# SPDX-License-Identifier: MIT
"""CI-2 ola 5 (§4.9): régimen sinusoidal permanente con pasos.

El motor `solve_ac` (MNA complejo certificado) resuelve; aquí van la
declaración de convenio, las impedancias por rama, la vuelta al tiempo y
la potencia con balance. Segundo camino: modo EXACT contra HIGH_PRECISION
(racional contra Decimal) más conservación de potencia y residuales
KCL/KVL propios de la solución. Sin no lineales (van a CI-9).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, declara,
)
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.pasos import Sello, Traza
from academic_core.domain.circuits.ac.phasors import (
    magnitude, phase, rms_from_peak,
)
from academic_core.domain.circuits.ac.power import analyze_power
from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.ac.solution import ACStatus
from academic_core.domain.circuits.math.linsolve.problem import NumericMode
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity


_NO_LINEALES = ("D", "Q", "M", "J")


@dataclass
class InformeFasorial:
    frecuencia: str
    convenciones: dict = field(default_factory=dict)
    tensiones: dict = field(default_factory=dict)   # nodo -> (mod, fase)
    corrientes: dict = field(default_factory=dict)  # ref -> (mod, fase)
    potencias: dict = field(default_factory=dict)   # ref -> (P, Q)
    sello: Sello | None = None
    traza: Traza = field(default_factory=Traza)
    digest: str = ""


def solve_fasorial(circuito: Circuit, frecuencia: str,
                   amplitud: str = "pico", traza: Traza | None = None
                   ) -> InformeFasorial:
    """RPS a una frecuencia con pasos, convenio declarado y sello."""
    traza = Traza() if traza is None else traza
    if any(c.type.upper() in _NO_LINEALES for c in circuito.components):
        # 2026-11-08 (L2): antes se rehusaba («va por pequeña señal (CI-9)»)
        return _pequena_senal(circuito, frecuencia, amplitud, traza)
    conv = declara(valor_efectivo="V_ef" if amplitud in ("eficaz", "rms")
                   else "pico", exponencial="e^{+jwt}")
    traza.anade("ASSUME", "FASOR",
                f"RPS a {frecuencia}, amplitud {amplitud}, e^(+jωt)",
                motivo="sin convenio declarado no hay número que valga")
    f = parse_quantity(frecuencia)
    if f.dimension != parse_quantity("1 Hz").dimension:
        raise EntradaInvalida(f"{frecuencia!r} no es una frecuencia")
    # impedancias por rama con pasos
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t == "R":
            traza.anade("FORMULATE", "FASOR", f"Z({c.ref}) = R",
                        despues=f"Z = {c.value.format()}",
                        motivo="resistencia: sin fase")
        elif t in ("L", "C"):
            traza.anade("FORMULATE", "FASOR",
                        f"Z({c.ref}) = {'jωL' if t == 'L' else '1/(jωC)'}",
                        motivo="convención e^(+jωt)")
    sol_hp = solve_ac(circuito, frecuencia, NumericMode.HIGH_PRECISION)
    if sol_hp.status != ACStatus.SOLVED:
        raise InvarianteRota(
            f"el AC no resuelve: {sol_hp.status} ({sol_hp.diagnostics})")
    sol_ex = solve_ac(circuito, frecuencia, NumericMode.EXACT)
    segundo = None
    if sol_ex.status == ACStatus.SOLVED:
        segundo = _compara(sol_hp, sol_ex)
        traza.anade("VERIFY", "FASOR", "EXACT contra HIGH_PRECISION",
                    despues=segundo,
                    motivo="racional contra Decimal: dos aritméticas")
    ana = analyze_power(sol_hp)
    if not ana.conservation.passed:
        raise InvarianteRota(
            "la potencia compleja no conserva: "
            + "; ".join(ana.conservation.diagnostics))
    traza.anade("VERIFY", "FASOR", "balance de potencia compleja",
                despues=f"ΣS ≈ 0 ({ana.conservation.passed})",
                motivo="Tellegen en fasores")
    tensiones, corrientes, potencias = {}, {}, {}
    for v in sol_hp.node_voltages:
        tensiones[v.node] = _polar(v.phasor, amplitud)
    for b in sol_hp.branch_currents:
        corrientes[b.ref.upper()] = _polar(b.current, amplitud)
    for e in ana.elements:
        potencias[e.ref.upper()] = (e.active, e.reactive)
    traza.anade("RESULT", "FASOR", "vuelta al tiempo",
                despues="; ".join(
                    f"v({k}) = {m}·cos(ωt+{p})"
                    for k, (m, p) in sorted(tensiones.items()) if k != "0"),
                motivo="módulo y fase del fasor")
    sello = Sello("verificado",
                  "EXACT" if segundo else "conservación+residuales",
                  segundo or f"KCL {sol_hp.kcl_max_residual}, "
                             f"KVL {sol_hp.kvl_max_residual}")
    import hashlib
    digest = hashlib.sha256(
        (circuito.to_netlist() + frecuencia + amplitud
         + str(sorted(tensiones.items()))).encode()).hexdigest()[:16]
    return InformeFasorial(frecuencia, conv, tensiones, corrientes,
                           potencias, sello, traza, digest)


def _polar(fasor, amplitud: str):
    m = magnitude(fasor)
    p = phase(fasor)
    if amplitud in ("eficaz", "rms"):
        m = rms_from_peak(m)
    return m, p


def _compara(hp, ex) -> str:
    """EXACT frente a HIGH_PRECISION en módulos (tolerancia 1e-9)."""
    from decimal import Decimal as D
    malos = []
    for a, b in zip(sorted(hp.node_voltages, key=lambda v: v.node),
                    sorted(ex.node_voltages, key=lambda v: v.node)):
        ma, mb = magnitude(a.phasor), magnitude(b.phasor)
        if ma == 0 and mb == 0:
            continue
        if abs(ma - mb) / max(abs(ma), abs(mb)) > D("1e-9"):
            malos.append(a.node)
    if malos:
        raise InvarianteRota(
            f"EXACT discrepa de HIGH_PRECISION en {malos}")
    return f"{len(hp.node_voltages)} nodos coinciden"


__all__ = ["InformeFasorial", "InformeMultifrecuencia", "solve_fasorial", "solve_fasorial_multi"]


# --------------------------------------------------------------------------- #
# Varias frecuencias a la vez (2026-11-08, L2): superposición automática
# --------------------------------------------------------------------------- #

@dataclass
class InformeMultifrecuencia:
    """Una resolución por frecuencia, con las demás fuentes anuladas, y la suma.

    `por_frecuencia[f]` es el `InformeFasorial` de esa frecuencia (o, en 0 Hz, el
    DC con las C abiertas y las L en corto, como fasores de fase 0). La respuesta
    en el tiempo es la suma; la potencia media y el valor eficaz también se suman
    (por cuadrados) porque las frecuencias son distintas (ortogonales en un
    periodo común o en media temporal)."""

    frecuencias: tuple = ()            # Decimal en Hz, ordenadas
    por_frecuencia: dict = field(default_factory=dict)
    fuentes: dict = field(default_factory=dict)    # f -> refs de las fuentes
    amplitud: str = "pico"
    traza: Traza = field(default_factory=Traza)

    def _pico(self, m):
        from decimal import Decimal
        return m * Decimal(2).sqrt() if self.amplitud in ("eficaz", "rms") else m

    def _suma(self, clave, cual, t):
        from decimal import Decimal
        from academic_core.domain.circuits.circuits.contrato import con_precision
        from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, make_context
        with con_precision():
            ctx = make_context()
            t = Decimal(t) if not isinstance(t, Decimal) else t
            total = Decimal(0)
            for f in self.frecuencias:
                tabla = getattr(self.por_frecuencia[f], cual)
                if clave not in tabla:
                    continue
                m, p = tabla[clave]
                total += self._pico(m) * decimal_cos(2 * decimal_pi(ctx) * f * t + p, ctx)
            return total

    def tension(self, nodo: str, t) -> "Decimal":
        """v(nodo, t) = Σ_f M_f·cos(2πf·t + φ_f) (M de pico)."""
        return self._suma(nodo, "tensiones", t)

    def corriente(self, ref: str, t) -> "Decimal":
        return self._suma(ref.upper(), "corrientes", t)

    def eficaz(self, nodo: str) -> "Decimal":
        """√(Σ_f V_ef,f²): el valor eficaz de la suma (frecuencias distintas)."""
        from decimal import Decimal
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            s = Decimal(0)
            for f in self.frecuencias:
                tab = self.por_frecuencia[f].tensiones
                if nodo in tab:
                    m = self._pico(tab[nodo][0])
                    s += m * m if f == 0 else m * m / 2
            return s.sqrt()

    def potencia_media(self, ref: str) -> "Decimal":
        """P = Σ_f P_f (las de frecuencias distintas no se cruzan en media)."""
        from decimal import Decimal
        return sum((Decimal(self.por_frecuencia[f].potencias.get(ref.upper(), (0, 0))[0])
                    for f in self.frecuencias), Decimal(0))


def solve_fasorial_multi(circuito: Circuit, frecuencias: dict,
                         amplitud: str = "pico", traza: Traza | None = None
                         ) -> InformeMultifrecuencia:
    """RPS con fuentes de frecuencias distintas (antes: una sola ω por resolución,
    a superponer a mano). `frecuencias`: ref de cada fuente independiente → su
    frecuencia (texto, «50 Hz»; «0 Hz» es DC); la fuente es entonces su valor con
    su `phase`. En cada frecuencia se resuelve la red con cada fuente puesta a su
    componente de esa frecuencia (0 si no tiene: V en corto, I abierta), que es la
    superposición de una red lineal.

    Una fuente **sin frecuencia asignada** (2026-11-08; antes se rehusaba) toma su
    espectro de su onda `sine`, `sffm`, `am` o `dc` (`_espectro`). Con D, Q, M o J,
    pequeña señal alrededor de un punto de trabajo (`_multi_pequena_senal`)."""
    from decimal import Decimal
    import dataclasses
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    from academic_core.domain.circuits.math.decimal_complex import complex_from_polar
    traza = Traza() if traza is None else traza
    if any(c.type.upper() in _NO_LINEALES for c in circuito.components):
        return _multi_pequena_senal(circuito, frecuencias, amplitud, traza)
    fuentes = [c for c in circuito.components if c.type.upper() in ("V", "I")]
    mapa = {k.upper(): v for k, v in frecuencias.items()}
    hz = parse_quantity("1 Hz").dimension
    with con_precision():
        pi = decimal_pi(make_context())
    # espectro de cada fuente: f → fasor complejo de pico (DecimalComplex)
    espectros: dict = {}
    faltan = []
    for c in fuentes:
        r = c.ref.upper()
        if r in mapa:
            f = parse_quantity(mapa[r])
            if f.dimension != hz:
                raise EntradaInvalida(f"{c.ref}: {mapa[r]!r} no es una frecuencia")
            fb = f.to_base()
            if fb < 0:
                raise EntradaInvalida(f"{c.ref}: frecuencia negativa")
            fase = Decimal(str((c.parameters or {}).get("phase", 0)))
            with con_precision():
                espectros[r] = {fb: complex_from_polar(c.value.to_base(), fase * pi / 180)}
        elif (c.parameters or {}).get("wave"):
            espectros[r] = _espectro(c, pi, traza)
        else:
            faltan.append(c.ref)
    if faltan:
        raise EntradaInvalida(f"sin frecuencia para {', '.join(faltan)} (ni asignada ni "
                              "en una onda)")
    grupos: dict = {}
    for r, esp in espectros.items():
        for f in esp:
            grupos.setdefault(f, []).append(r)
    out = InformeMultifrecuencia(tuple(sorted(grupos)), {}, {}, amplitud, traza)
    traza.anade("CLASSIFY", "FASOR", f"{len(grupos)} frecuencia(s): superposición",
                despues=", ".join(f"{f} Hz: {', '.join(r)}" for f, r in sorted(grupos.items())[:12])
                + (" …" if len(grupos) > 12 else ""),
                motivo="red lineal: una resolución por frecuencia con cada fuente a su "
                       "componente de esa frecuencia, y la respuesta es la suma")
    for f, refs in sorted(grupos.items()):
        sub = Circuit(f"{circuito.name} [{f} Hz]")
        for c in circuito.components:
            r = c.ref.upper()
            if c.type.upper() in ("V", "I"):
                z = espectros[r].get(f)
                p = {k: v for k, v in (c.parameters or {}).items() if k not in ("wave", "phase")}
                if z is None:
                    c = dataclasses.replace(c, value=dataclasses.replace(c.value, value=Decimal(0)),
                                            parameters=p)
                elif f == 0:        # continua con signo
                    c = dataclasses.replace(c, value=dataclasses.replace(c.value, value=z.re),
                                            parameters=p)
                else:
                    from academic_core.domain.circuits.ac.phasors import magnitude, phase
                    with con_precision():
                        grados = phase(z) * 180 / pi
                    c = dataclasses.replace(c, value=dataclasses.replace(c.value, value=magnitude(z)),
                                            parameters={**p, "phase": grados})
            sub.add(c)
        sub.nets.update(circuito.nets)
        out.fuentes[f] = refs
        if f == 0:
            out.por_frecuencia[f] = _dc_como_fasores(sub, amplitud, traza)
        else:
            out.por_frecuencia[f] = solve_fasorial(sub, f"{f} Hz", amplitud, Traza())
            traza.anade("SOLVE", "FASOR", f"{f} Hz con {', '.join(refs)}",
                        despues=out.por_frecuencia[f].sello.veredicto
                        if out.por_frecuencia[f].sello else "",
                        motivo="cada fuente a su componente de esta frecuencia")
    return out


def _espectro(c, pi, traza: Traza) -> dict:
    """f → fasor de pico de una fuente con onda (2026-11-08). Las componentes
    `A·sin(2πf·t + φ)` y la continua salen de la onda como en `transitorio_general`
    (`componentes_sffm` con la cola acotada a 1e-30 de `va`, `componentes_am`
    exacta); `A·sin(x + φ) = A·cos(x + φ − π/2)`, es decir, el fasor `A·e^{j(φ−π/2)}`;
    las de la misma frecuencia se suman. Las ondas que no son suma finita de senos
    (`pulse`, `pwl`, `exp`, `step`) se rehúsan: su serie de Fourier no acaba (o no
    son periódicas) y van por el transitorio."""
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.transitorio_general import (
        _spec_de, componentes_am, componentes_sffm,
    )
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex, complex_from_polar,
    )
    spec = _spec_de(c)
    tipo = spec["type"]
    with con_precision():
        if tipo == "dc":
            dc, comps = c.value.to_base(), []
        elif tipo == "sine":
            dc = spec["vo"]
            comps = [(spec["va"], spec["freq"], -2 * pi * spec["freq"] * spec["td"])]
        elif tipo == "sffm":
            dc0, comps, _n, _cota = componentes_sffm(spec)
            dc = spec["vo"] + dc0
        elif tipo == "am":
            dc, comps = componentes_am(spec)
        else:
            raise EntradaInvalida(
                f"{c.ref}: onda {tipo!r} sin frecuencia asignada: no es una suma finita "
                "de senos (su serie de Fourier no acaba o no es periódica); va por el "
                "transitorio")
        esp: dict = {}
        if dc != 0 or not comps:
            esp[Decimal(0)] = DecimalComplex(Decimal(dc), Decimal(0))
        for a, f, fase in comps:
            z = complex_from_polar(Decimal(a), fase - pi / 2)
            esp[f] = esp[f] + z if f in esp else z
    traza.anade("FORMULATE", "FASOR", f"{c.ref}: onda {tipo} → {len(esp)} frecuencia(s)",
                despues=", ".join(f"{f} Hz" for f in sorted(esp)[:12])
                + (" …" if len(esp) > 12 else ""),
                motivo="la frecuencia sale de la onda: sin asignar no se rehúsa")
    return esp


def _multi_pequena_senal(circuito: Circuit, frecuencias: dict, amplitud: str,
                         traza: Traza):
    """Con no lineales: un solo punto de trabajo (el DC de todas las fuentes, Newton de
    CI-9) y, en cada frecuencia, la pequeña señal con solo las `ac` de las fuentes de
    esa frecuencia (las demás conservan su polarización y pierden su `ac`). La
    superposición vale porque la red incremental es lineal; la suma es la respuesta
    de pequeña señal, no la de gran señal (esa va por el transitorio, L10). En 0 Hz
    está el punto de trabajo."""
    import dataclasses
    from decimal import Decimal
    from academic_core.domain.circuits.ac.small_signal import (
        _build_dc_equivalent_circuit,
    )
    from academic_core.domain.circuits.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    hz = parse_quantity("1 Hz").dimension
    mapa = {k.upper(): v for k, v in frecuencias.items()}
    fuentes = [c for c in circuito.components if c.type.upper() in ("V", "I")]
    from academic_core.domain.circuits.mna.claves_fuente import comprueba_claves_fuente
    for c in fuentes:
        comprueba_claves_fuente(c)   # antes de leer `ac`/`ac_mag`: una errata, por su nombre
    grupos: dict = {}
    for c in fuentes:
        if c.ref.upper() not in mapa:
            if (c.parameters or {}).get("wave"):
                raise EntradaInvalida(
                    f"{c.ref}: una onda en un circuito con no lineales es gran señal "
                    "(armónicos que se mezclan): va por el transitorio (L10) o, en "
                    "régimen permanente con ondas periódicas, por "
                    "`fasores_gran_senal.solve_gran_senal`")
            grupos.setdefault(Decimal(0), []).append(c.ref.upper())   # solo polariza
            continue
        f = parse_quantity(mapa[c.ref.upper()])
        if f.dimension != hz or f.to_base() < 0:
            raise EntradaInvalida(f"{c.ref}: {mapa[c.ref.upper()]!r} no es una frecuencia ≥ 0")
        pars = c.parameters or {}
        if (f.to_base() > 0 and c.value is not None and c.value.to_base() != 0
                and not ("ac_mag" in pars or "ac" in pars or "phase" in pars)):
            # 2026-11-09: antes daba 0 en silencio (la pequeña señal sale de `ac`/
            # `ac_mag`), mientras que sin no lineales la misma llamada usa el valor
            # como amplitud (una fuente de 0 V/A, p. ej. un amperímetro, vale 0 en
            # los dos casos: no es ambigua)
            raise EntradaInvalida(
                f"{c.ref}: con no lineales el valor es la polarización; la amplitud de "
                f"pequeña señal a {mapa[c.ref.upper()]} va en `ac` o `ac_mag`")
        grupos.setdefault(f.to_base(), []).append(c.ref.upper())
    dc = solve_nonlinear_dc(_build_dc_equivalent_circuit(circuito))
    if dc.status != NonlinearStatus.CONVERGED:
        raise EntradaInvalida(f"punto de trabajo: {dc.status.value} ({'; '.join(dc.diagnostics)})")
    frec = tuple(sorted(set(grupos) | {Decimal(0)}))
    out = InformeMultifrecuencia(frec, {}, {}, amplitud, traza)
    traza.anade("CLASSIFY", "FASOR", f"no lineales: punto de trabajo y {len(frec) - 1} "
                "frecuencia(s) de pequeña señal",
                motivo="la red incremental es lineal: superposición por frecuencia")
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    pi = decimal_pi(make_context())

    def fasor(x):
        x = Decimal(x)
        m, p = (abs(x), Decimal(0) if x >= 0 else pi)
        return (rms_from_peak(m) if amplitud in ("eficaz", "rms") else m), p
    tens = {nv.node: fasor(nv.voltage.to_base()) for nv in dc.node_voltages}
    corr = {bc.ref.upper(): fasor(bc.current.to_base()) for bc in dc.branch_currents}
    out.por_frecuencia[Decimal(0)] = InformeFasorial(
        "0 Hz", {}, tens, corr, {}, Sello("numerico", "Newton de CI-9", "punto de trabajo"),
        Traza(), "")
    out.fuentes[Decimal(0)] = grupos.get(Decimal(0), [])
    for f in frec:
        if f == 0:
            continue
        sub = Circuit(f"{circuito.name} [{f} Hz]")
        for c in circuito.components:
            if c.type.upper() in ("V", "I") and c.ref.upper() not in grupos[f]:
                p = {k: v for k, v in (c.parameters or {}).items()
                     if k not in ("ac", "ac_mag", "ac_phase", "phase")}
                c = dataclasses.replace(c, parameters=p)
            sub.add(c)
        sub.nets.update(circuito.nets)
        out.por_frecuencia[f] = _pequena_senal(sub, f"{f} Hz", amplitud, Traza(), dc_result=dc)
        out.fuentes[f] = grupos[f]
    return out


def _dc_como_fasores(circuito: Circuit, amplitud: str, traza: Traza) -> InformeFasorial:
    """0 Hz: C abiertas, L en corto, DC exacto; como fasores de fase 0 (con signo:
    fase π si es negativo) para sumarse con los demás. Desde el 2026-11-08 por
    `dc_completo.resuelve_dc_completo` (antes `resolver_dc`, que rehusaba la rama
    que queda colgando cuando una C se abre: un RC serie con una senoide con offset).
    Si en DC algo queda sin determinar (una parte que flota), se rehúsa: la suma en
    el tiempo necesita un valor."""
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    conj = resuelve_dc_completo(circuito)
    if conj.estado == "familia":
        raise EntradaInvalida(f"0 Hz: el DC no queda determinado ({conj.detalle})")
    pi = decimal_pi(make_context())

    def dec(x):
        return Decimal(x.numerator) / Decimal(x.denominator) if hasattr(x, "numerator") else Decimal(x)

    def fasor(x):
        x = dec(x)
        m, p = (abs(x), Decimal(0) if x >= 0 else pi)
        return (rms_from_peak(m) if amplitud in ("eficaz", "rms") else m), p
    tens = {k[2:-1]: v for k, v in conj.determinadas.items() if k.startswith("V(")}
    corr_dc = {k[2:-1].upper(): v for k, v in conj.determinadas.items() if k.startswith("I(")}
    tensiones = {n: fasor(v) for n, v in tens.items()}
    corrientes = {}
    potencias = {}
    for c in circuito.components:
        r, t = c.ref.upper(), c.type.upper()
        if t == "C":
            corrientes[r] = (Decimal(0), Decimal(0))
        elif t == "R":
            i = (dec(tens[c.pins["1"]]) - dec(tens[c.pins["2"]])) / c.value.to_base()
            corrientes[r] = fasor(i)
            potencias[r] = (i * i * c.value.to_base(), Decimal(0))
        elif r in corr_dc:
            corrientes[r] = fasor(corr_dc[r])
    traza.anade("SOLVE", "FASOR", "0 Hz: DC exacto", motivo="C abiertas, L en corto")
    return InformeFasorial("0 Hz", {}, tensiones, corrientes, potencias,
                           Sello("verificado", "DC exacto", "dc_completo"), Traza(), "")


# --------------------------------------------------------------------------- #
# No lineales (2026-11-08, L2): pequeña señal alrededor del punto de trabajo
# --------------------------------------------------------------------------- #

def _pequena_senal(circuito: Circuit, frecuencia: str, amplitud: str, traza: Traza,
                   dc_result=None) -> InformeFasorial:
    """Con D, Q, M o J el fasor solo existe linealizando: el punto de trabajo DC por
    el Newton de CI-9 (numérico) y la red incremental en `ac.small_signal`. Convenio
    de `solve_small_signal_ac` (el de SPICE `.ac`): el valor de cada fuente es su
    polarización DC y la excitación es `ac`/`ac_mag` (con `ac_phase`).

    Segundo camino: la red incremental se monta aquí aparte (el diodo como su
    `r_d`; cada transistor como fuentes G de su jacobiano de terminales) y se
    resuelve con `solve_ac`; tienen que coincidir. Es **numérico** (Q por Newton)."""
    from decimal import Decimal
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    conv = declara(valor_efectivo="V_ef" if amplitud in ("eficaz", "rms")
                   else "pico", exponencial="e^{+jwt}")
    f = parse_quantity(frecuencia)
    if f.dimension != parse_quantity("1 Hz").dimension:
        raise EntradaInvalida(f"{frecuencia!r} no es una frecuencia")
    res = solve_small_signal_ac(circuito, frecuencia, dc_result=dc_result)
    if res.status != ACStatus.SOLVED:
        raise EntradaInvalida(f"pequeña señal: {res.status.value} "
                              f"({'; '.join(res.diagnostics)})")
    traza.anade("ASSUME", "FASOR", f"no lineales: pequeña señal a {frecuencia}",
                motivo="un fasor solo existe en una red lineal: se linealiza en el "
                       "punto de trabajo DC (Newton de CI-9, numérico); la fuente da "
                       "la polarización con su valor y la excitación con `ac`")
    for d in res.diode_parameters:
        traza.anade("FORMULATE", "FASOR", f"{d.ref}: r_d = 1/g_d",
                    despues=f"I_D0 = {d.i_d0:.6g} A, r_d = {d.r_d:.6g} Ω",
                    motivo="conductancia dinámica dI/dV en el punto de trabajo")
    for q in res.bjt_parameters:
        traza.anade("FORMULATE", "FASOR", f"{q.ref}: híbrido-π",
                    despues=f"I_C0 = {q.i_c0:.6g} A, g_m = {q.g_m:.6g} S, "
                            f"r_π = {q.r_pi:.6g} Ω",
                    motivo="jacobiano de terminales en el punto de trabajo")
    for m in list(res.mosfet_parameters) + list(res.jfet_parameters):
        traza.anade("FORMULATE", "FASOR", f"{m.ref}: g_m, g_ds",
                    despues=f"{m.region}: g_m = {m.g_m:.6g} S, g_ds = {m.g_ds:.6g} S",
                    motivo="jacobiano de terminales en el punto de trabajo")
    detalle = _contrasta_incremental(circuito, frecuencia, res)
    traza.anade("VERIFY", "FASOR", "red incremental montada aparte, por solve_ac",
                despues=detalle, motivo="otro montaje de la misma linealización")
    tensiones = {v.node: _polar(v.phasor, amplitud) for v in res.node_voltages}
    corrientes = {b.ref.upper(): _polar(b.current, amplitud) for b in res.branch_currents}
    potencias = {}
    tens_rama = {bv.ref.upper(): bv.voltage for bv in res.branch_voltages}
    for b in res.branch_currents:
        r = b.ref.upper()
        if r in tens_rama:
            s = tens_rama[r] * b.current.conjugate()
            potencias[r] = (s.re / 2, s.im / 2)
    sello = Sello("numerico", "red incremental aparte (solve_ac)",
                  f"{detalle}; KCL {res.kcl_max_residual}, KVL {res.kvl_max_residual}")
    import hashlib
    digest = hashlib.sha256((circuito.to_netlist() + frecuencia + amplitud
                             + str(sorted(tensiones.items()))).encode()).hexdigest()[:16]
    return InformeFasorial(frecuencia, conv, tensiones, corrientes, potencias, sello,
                           traza, digest)


def _contrasta_incremental(circuito: Circuit, frecuencia: str, res) -> str:
    """La red incremental montada a mano: fuentes con su `ac` (DC fuera), diodo →
    R = r_d (o nada si g_d = 0), transistor → una G por entrada no nula del
    jacobiano (corriente que entra en el terminal a = Σ_b J_ab·v_b). Se resuelve
    con `solve_ac` y se compara nodo a nodo (1e-30 del módulo mayor)."""
    import dataclasses
    from decimal import Decimal
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    from academic_core.domain.circuits.mna.problem import _reference_net
    tierra = _reference_net(circuito)
    inc = Circuit(f"{circuito.name} [incremental]")
    usados = {c.ref.upper() for c in circuito.components}

    def libre(letra):
        k = 9800
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"
    params = {d.ref: d for d in res.diode_parameters}
    jac = {}
    for q in res.bjt_parameters:
        jac[q.ref] = ((q.collector, q.base, q.emitter), q.jacobian)
    for m in res.mosfet_parameters:
        jac[m.ref] = ((m.drain, m.gate, m.source, m.bulk), m.jacobian)
    for m in res.jfet_parameters:
        jac[m.ref] = ((m.drain, m.gate, m.source), m.jacobian)
    us = parse_unit("S")
    for c in circuito.components:
        t = c.type.upper()
        if t in ("V", "I"):
            p = dict(c.parameters or {})
            amp = p.get("ac_mag", p.get("ac"))
            fase = p.get("ac_phase", p.get("phase", 0))
            if amp is True:
                amp = c.value.to_base() if c.value is not None else 0
            if amp is None:
                amp = 0
            if isinstance(amp, str):
                try:
                    amp = parse_quantity(amp).to_base()
                except Exception:  # noqa: BLE001
                    amp = Decimal(amp)
            if hasattr(amp, "to_base"):
                amp = amp.to_base()
            unidad = c.value.unit if c.value is not None else parse_unit("V" if t == "V" else "A")
            inc.add(dataclasses.replace(c, value=Quantity(Decimal(amp), unidad),
                                        parameters={"phase": fase,
                                                    **({"phase_unit": p["phase_unit"]}
                                                       if "phase_unit" in p else {})}))
        elif t == "D":
            d = params[c.ref]
            if d.g_d > 0:
                inc.add(Component(libre("R"), "R", Quantity(d.r_d, parse_unit("ohm")),
                                  {"1": c.pins["A"], "2": c.pins["K"]}))
        elif c.ref in jac:
            nudos, J = jac[c.ref]
            for a, fila in zip(nudos, J):
                for b, g in zip(nudos, fila):
                    if g != 0 and a != tierra:
                        # entra en a (sale del nodo a): G con + en masa y − en a
                        inc.add(Component(libre("G"), "G", Quantity(g, us),
                                          {"+": tierra, "-": a}, {"cp": b, "cn": tierra}))
        else:
            inc.add(c)
    inc.nets.update(circuito.nets)
    sol = solve_ac(inc, frecuencia, NumericMode.HIGH_PRECISION)
    if sol.status != ACStatus.SOLVED:
        raise InvarianteRota(f"la red incremental aparte no se resuelve: {sol.status} "
                             f"({sol.diagnostics})")
    a = {v.node: v.phasor for v in res.node_voltages}
    b = {v.node: v.phasor for v in sol.node_voltages}
    escala = max([abs(z.re) for z in a.values()] + [abs(z.im) for z in a.values()]
                 + [Decimal(1)])
    tol = Decimal("1e-30") * escala
    malos = [n for n in a if n in b and (abs(a[n].re - b[n].re) > tol
                                          or abs(a[n].im - b[n].im) > tol)]
    if malos:
        raise InvarianteRota(f"pequeña señal: la red incremental aparte discrepa en {malos}")
    return f"{len(a)} nodos coinciden (1e-30)"
