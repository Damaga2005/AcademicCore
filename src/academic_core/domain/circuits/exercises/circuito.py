# SPDX-License-Identifier: MIT
"""CI-13 ola 3: pregunta ``circuito`` corregida por comportamiento (§15.4.3).

El alumno entrega la **red** (líneas SPICE, sin título) entre un nodo de
entrada, uno de salida y la referencia ``0``. El corrector pone él mismo el
estímulo (una fuente de 1 V de continua y 1∠0° de alterna entre la entrada y
``0``), así que el alumno no puede traer fuentes independientes, y compara la
tensión de salida con la de la red de referencia:

1. **Validez** (DRC): se lee sin dejar nada fuera (lo que el lector SPICE no
   trae, rehúsa la respuesta), tiene los nodos de los puertos, no deja pines
   colgando fuera de ellos y el motor la resuelve (sin lazos de fuentes de
   tensión, sin nodos sin camino a tierra…).
2. **Restricciones**: número máximo de componentes, tipos permitidos y serie
   E de R, L y C.
3. **Equivalencia funcional**: en continua (C abierto, L corto) y en alterna
   en cinco frecuencias (o las declaradas), con el MNA exacto/decimal del
   laboratorio. Se compara el fasor: ``|Hₐ − Hᵣ| ≤ max(tol·|Hᵣ|, tol_abs)``,
   que acota a la vez módulo y fase.
4. **Contraejemplo**: el primer punto donde difieren, con los dos valores.

Lo que el motor no resuelve (diodos, transistores…) queda ``no_verificado``:
sin puntos y para revisión, nunca «incorrecto» ni «correcto» por defecto.
**Transitorio (ola 11)**: con ``transitorio`` en el objetivo se compara también la
respuesta a un escalón de 1 V con **condiciones iniciales nulas** (C y L en 0) en
``instantes`` instantes (10 por defecto, §15.4.3.3) hasta ``tstop``, con el integrador
trapezoidal de paso fijo del laboratorio aplicado **igual** a la red del alumno y a la de
referencia: el error del método es el mismo en las dos y se compara con la tolerancia
del objetivo. Es una comparación numérica en esos instantes, no una demostración de
equivalencia temporal. Redes que el integrador no resuelve (no lineales) → ``no_verificado``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, CircuitError, Component
from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.domain.circuits.exercises.tipos import (
    Contraejemplo,
    NO_VERIFICADO, Resultado, _Invalido, _series, en_serie,
)
from academic_core.domain.circuits.units import Quantity, UnitError, parse_unit

TIPO = "circuito"
REF_ESTIMULO = "V99999"
#: Los que el lector SPICE trae y el MNA de continua y alterna resuelve. El
#: op-amp `O` no: en SPICE es un macromodelo y el lector lo rehúsa.
TIPOS_POR_DEFECTO = ("R", "L", "C", "E", "G", "H", "F")
#: Dispositivos no lineales: solo con ``tipos`` explícito; se comparan en continua (ola 11).
NOLINEALES = ("D", "Q", "M", "J")
ENTRADAS_POR_DEFECTO = ("-2 V", "-0.5 V", "0.5 V", "2 V")
_PASIVOS = ("R", "L", "C")
_TOL_ABS_DEFECTO = Decimal("1e-9")   # V: suelo para salidas casi nulas


def _norm(x) -> Fraction:
    return Fraction(x)


def _fasor(p) -> tuple:
    return _norm(p.re), _norm(p.im)


def _modulo(re: Fraction, im: Fraction) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        r = Decimal(re.numerator) / Decimal(re.denominator)
        i = Decimal(im.numerator) / Decimal(im.denominator)
        return (r * r + i * i).sqrt()


def _polar(re: Fraction, im: Fraction) -> str:
    """Solo para el mensaje (la comparación no usa coma flotante)."""
    m = float(_modulo(re, im))
    fase = math.degrees(math.atan2(float(im), float(re))) if m else 0.0
    return f"{m:.4g} ∠ {fase:.3g}°"


@dataclass(frozen=True)
class Red:
    """Una red leída: el circuito con el estímulo ya puesto."""
    circuito: Circuit
    componentes: tuple   # (ref, tipo, valor en base | None)
    avisos: tuple = ()   # del lector SPICE que cambian la lectura («M» es mili)


def lee_red(texto: str, entrada: str, salida: str, nolineal: bool = False) -> Red:
    """Lee la red del alumno o de la referencia. Rehúsa lo que no se trae
    entero o no tiene los puertos."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.spice import parse_spice
    if not isinstance(texto, str) or not texto.strip():
        raise RespuestaIlegible("red vacía")
    esquema = texto.lstrip().startswith("{")
    if len(texto) > (200000 if esquema else 20000):
        raise RespuestaIlegible("red demasiado larga")
    if esquema:
        # Entrega como esquema `circuits/1` (Anexo B.1): se compara lo que simula, no el dibujo.
        from academic_core.domain.circuits.circuits.schematic import SchematicDoc
        try:
            doc = SchematicDoc.from_json(texto)
            problemas = doc.valida()
            if problemas:
                raise RespuestaIlegible("esquema inválido: " + "; ".join(problemas[:3]))
            c = doc.to_circuit()
        except RespuestaIlegible:
            raise
        except (EntradaInvalida, CircuitError, UnitError, ValueError, KeyError, TypeError) as e:
            raise RespuestaIlegible(f"esquema ilegible: {e}") from None
        inf = None
    else:
        try:
            c, inf = parse_spice("* red\n" + texto)
        except (EntradaInvalida, CircuitError, UnitError, ValueError) as e:
            raise RespuestaIlegible(f"netlist ilegible: {e}") from None
        if inf.ignoradas:
            raise RespuestaIlegible("líneas que no se pueden leer: " + "; ".join(
                str(x) for x in inf.ignoradas[:3]))
        if inf.k_internas or (inf.modelos and not nolineal):
            raise RespuestaIlegible("acoplamientos o modelos no admitidos en esta pregunta")
    if not c.components:
        raise RespuestaIlegible("red sin componentes")
    nets = set(c.nets) | {str(v) for x in c.components
                          for k, v in (x.parameters or {}).items() if k in ("cp", "cn")}
    for n in (entrada, salida, "0"):
        if n not in nets:
            raise RespuestaIlegible(f"falta el nodo {n}")
    comps = tuple((x.ref, x.type.upper(), x.value.to_base() if x.value is not None else None)
                  for x in c.components)
    if any(t in ("V", "I") for _r, t, _v in comps):
        raise RespuestaIlegible("la red no puede traer fuentes independientes: "
                                "el estímulo lo pone el corrector")
    c.add(Component(REF_ESTIMULO, "V", Quantity(Decimal(1), parse_unit("V")),
                    {"+": entrada, "-": "0"}))
    avisos = tuple(a for a in (inf.avisos if inf else ()) if "MILI" in a)
    return Red(c, comps, avisos)


def colgantes(red: Red, puertos: tuple) -> list:
    """Pines solos en su nodo, fuera de los puertos."""
    uso: dict = {}
    for x in red.circuito.components:
        for pin, net in x.pins.items():
            uso.setdefault(net, []).append(f"{x.ref}.{pin}")
    return sorted(p[0] for n, p in uso.items() if len(p) == 1 and n not in puertos)


def _dc(red: Red, salida: str):
    """(Fraction | None, diagnóstico). None si el motor no la resuelve."""
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.result import SolveStatus
    from academic_core.domain.circuits.mna.solver import solve_linear_dc
    try:
        r = solve_linear_dc(dc_equivalent(red.circuito))
    except (InvalidCircuitError, CircuitError) as e:
        return None, "invalid", str(e)
    if r.status != SolveStatus.SOLVED:
        estado = "unsupported" if r.status == SolveStatus.UNSUPPORTED else "invalid"
        return None, estado, "; ".join(r.diagnostics[:1])
    for nv in r.node_voltages:
        if nv.node == salida:
            return _norm(nv.voltage.to_base()), "ok", ""
    return None, "invalid", f"sin tensión en {salida}"


def _ac(red: Red, salida: str, f: str):
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.units import parse_quantity
    s = solve_ac(red.circuito, parse_quantity(f))
    if s.status != ACStatus.SOLVED:
        estado = "unsupported" if s.status == ACStatus.UNSUPPORTED else "invalid"
        return None, estado, "; ".join(s.diagnostics[:1])
    v = s.voltage_of(salida)
    if v is None:
        return None, "invalid", f"sin tensión en {salida}"
    return _fasor(v), "ok", ""


def _dc_nl(red: Red, salida: str, vin: Decimal):
    """Punto de trabajo con el Newton del laboratorio (sin suponer región) con la entrada a
    ``vin`` voltios. (Fraction | None, estado, diagnóstico); sin convergencia → ``unsupported``."""
    import copy
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    c = copy.deepcopy(red.circuito)
    import dataclasses
    for k, x in enumerate(c.components):
        if x.ref == REF_ESTIMULO:
            c.components[k] = dataclasses.replace(x, value=Quantity(vin, parse_unit("V")))
    try:
        # en continua los condensadores son circuitos abiertos y las bobinas cortocircuitos
        from academic_core.domain.circuits.ac.small_signal import _build_dc_equivalent_circuit
        r = solve_nonlinear_dc(_build_dc_equivalent_circuit(c))
    except (CircuitError, ValueError, ArithmeticError) as e:
        return None, "unsupported", str(e)
    if r.status != NonlinearStatus.CONVERGED:
        return None, "unsupported", f"el Newton no converge ({r.status.value})"
    for nv in r.node_voltages:
        if nv.node == salida:
            return _norm(nv.voltage.value), "ok", ""
    return None, "invalid", f"sin tensión en {salida}"


def _ss(red: Red, salida: str, vin: Decimal, f: str):
    """Pequeña señal alrededor del punto de trabajo con el estímulo a ``vin`` V de continua y
    1 V de alterna a ``f``: (fasor de ``salida`` | None, estado, diagnóstico). Usa el
    linealizador del laboratorio (`ac.small_signal`); sin convergencia → ``unsupported``."""
    import copy
    import dataclasses
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.units import parse_quantity
    c = copy.deepcopy(red.circuito)
    for k, x in enumerate(c.components):
        if x.ref == REF_ESTIMULO:
            c.components[k] = dataclasses.replace(
                x, value=Quantity(vin, parse_unit("V")),
                parameters={**(x.parameters or {}), "ac_mag": Quantity(Decimal(1), parse_unit("V"))})
    try:
        r = solve_small_signal_ac(c, parse_quantity(f))
    except (CircuitError, ValueError, ArithmeticError) as e:
        return None, "unsupported", str(e)
    if r.status != ACStatus.SOLVED:
        estado = "invalid" if r.status in (ACStatus.INVALID, ACStatus.SINGULAR) else "unsupported"
        return None, estado, "; ".join(r.diagnostics[-1:])
    v = r.voltage_of(salida)
    if v is None:
        return None, "invalid", f"sin tensión en {salida}"
    return _fasor(v), "ok", ""


def _tran(red: Red, salida: str, tstop: Decimal, instantes: int, pasos: int):
    """(lista de Fraction en los instantes k·tstop/instantes | None, estado, diagnóstico)."""
    import copy
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    c = copy.deepcopy(red.circuito)
    for x in c.components:
        if x.type.upper() == "C":
            x.parameters["ic"] = Quantity(Decimal(0), parse_unit("V"))
        elif x.type.upper() == "L":
            x.parameters["ic"] = Quantity(Decimal(0), parse_unit("A"))
    h = tstop / pasos
    cfg = TransientConfig("TR", tstop, h, h, h, Decimal("1e-3"), Decimal("1e-6"), adaptive=False)
    try:
        r = solve_transient(c, cfg)
    except (CircuitError, ValueError) as e:
        return None, "invalid", str(e)
    if r.status != TransientStatus.COMPLETED:
        estado = "unsupported" if r.status == TransientStatus.UNSUPPORTED else "invalid"
        return None, estado, "; ".join(r.diagnostics[-1:])
    tr = r.node_trajectory(salida)
    if tr is None or len(tr) < pasos + 1:
        return None, "invalid", f"sin tensión en {salida}"
    paso = pasos // instantes
    return [Fraction(tr[k * paso]) for k in range(1, instantes + 1)], "ok", ""


@dataclass(frozen=True)
class Punto:
    nombre: str          # "continua" o "1 kHz"
    frecuencia: str | None
    referencia: tuple    # (re, im) Fraction


@dataclass(frozen=True)
class ObjetivoCircuito:
    id: str
    puntos: Decimal
    pista: str
    entrada: str
    salida: str
    puntos_prueba: tuple   # Punto
    tol: Fraction
    tol_abs: Fraction
    max_componentes: int | None
    tipos: tuple
    serie: str | None
    tipo: str = TIPO
    transitorio: tuple | None = None     # (tstop, instantes, pasos, referencia: tuple[Fraction])
    entradas: tuple | None = None        # no lineal: ((vin Decimal, referencia Fraction), …)
    pequena_senal: tuple | None = None   # no lineal: (vin Decimal, (Punto, …)) alterna alrededor de Q

    def esperado(self) -> str:
        txt = "; ".join(f"{p.nombre}: {_polar(*p.referencia)}" for p in self.puntos_prueba)
        if self.entradas:
            txt += ("; " if txt else "") + "; ".join(
                f"Vin = {float(v):g} V: {float(r):.4g} V" for v, r in self.entradas)
        if self.pequena_senal:
            vin, pts = self.pequena_senal
            txt += ("; " if txt else "") + "; ".join(
                f"pequeña señal en Vin = {float(vin):g} V, {p.nombre}: {_polar(*p.referencia)}"
                for p in pts)
        if self.transitorio:
            tstop, n, _p, ref = self.transitorio
            txt += ("; " if txt else "") + f"transitorio: {n} instantes hasta {tstop} s, " \
                f"v(t_n) = {float(ref[-1]):.4g} V al final"
        return txt

    def restricciones(self, red: Red) -> list:
        notas = []
        if self.max_componentes is not None and len(red.componentes) > self.max_componentes:
            notas.append(f"{len(red.componentes)} componentes; como mucho {self.max_componentes}")
        for ref, t, v in red.componentes:
            if t not in self.tipos:
                notas.append(f"{ref}: tipo {t} no permitido (solo {', '.join(self.tipos)})")
            elif self.serie and t in _PASIVOS and not (v is not None and en_serie(v, self.serie)):
                notas.append(f"{ref}: valor fuera de la serie {self.serie}")
        return notas

    def _coincide(self, dado: tuple, ref: tuple) -> bool:
        dr, di = dado[0] - ref[0], dado[1] - ref[1]
        mod_ref2 = ref[0] ** 2 + ref[1] ** 2
        err2 = dr ** 2 + di ** 2
        # err ≤ max(tol·|ref|, tol_abs), en cuadrados y exacto con Fraction
        return err2 <= max(self.tol ** 2 * mod_ref2, self.tol_abs ** 2)

    def corrige(self, texto, _env):
        esp = self.esperado()
        try:
            red = lee_red(texto, self.entrada, self.salida, self.entradas is not None)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = list(red.avisos)
        n_avisos = len(notas)
        puertos = (self.entrada, self.salida, "0")
        sueltos = colgantes(red, puertos)
        if sueltos:
            notas.append("pines sin conectar: " + ", ".join(sueltos))
        notas.extend(self.restricciones(red))
        if len(notas) > n_avisos:
            return Resultado("incorrecto", Fraction(0), tuple(notas), esp)
        for p in self.puntos_prueba:
            if p.frecuencia is None:
                v, est, diag = _dc(red, self.salida)
                dado = (v, Fraction(0)) if v is not None else None
            else:
                dado, est, diag = _ac(red, self.salida, p.frecuencia)
            if est == "unsupported":
                return Resultado(NO_VERIFICADO, Fraction(0), tuple(notas) + (
                    f"{p.nombre}: el motor no resuelve esta red ({diag}); queda para revisión",), esp)
            if est != "ok":
                return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                    f"{p.nombre}: tu circuito no tiene solución ({diag})",), esp)
            if not self._coincide(dado, p.referencia):
                return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                    f"contraejemplo en {p.nombre}, nodo {self.salida}: se esperaba "
                    f"{_polar(*p.referencia)} y tu circuito da {_polar(*dado)}",), esp,
                    Contraejemplo("dc" if p.frecuencia is None else "ac", p.nombre,
                                  self.salida, _polar(*p.referencia), _polar(*dado)))
        extra = ""
        if self.entradas is not None:
            for vin, r in self.entradas:
                v, est, diag = _dc_nl(red, self.salida, vin)
                if est == "unsupported":
                    return Resultado(NO_VERIFICADO, Fraction(0), tuple(notas) + (
                        f"Vin = {float(vin):g} V: el motor no resuelve esta red ({diag}); "
                        "queda para revisión",), esp)
                if est != "ok":
                    return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                        f"Vin = {float(vin):g} V: tu circuito no tiene solución ({diag})",), esp)
                if abs(v - r) > max(self.tol * abs(r), self.tol_abs):
                    return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                        f"contraejemplo en Vin = {float(vin):g} V, nodo {self.salida}: se esperaba "
                        f"{float(r):.4g} V y tu circuito da {float(v):.4g} V",), esp,
                        Contraejemplo("dc_nl", f"Vin = {float(vin):g} V", self.salida,
                                      f"{float(r):.4g} V", f"{float(v):.4g} V"))
            extra = f" y en las {len(self.entradas)} entradas de continua no lineal"
        if self.pequena_senal:
            vin, pts = self.pequena_senal
            for p in pts:
                dado, est, diag = _ss(red, self.salida, vin, p.frecuencia)
                if est == "unsupported":
                    return Resultado(NO_VERIFICADO, Fraction(0), tuple(notas) + (
                        f"pequeña señal en {p.nombre}: el motor no resuelve esta red ({diag}); "
                        "queda para revisión",), esp)
                if est != "ok":
                    return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                        f"pequeña señal en {p.nombre}: tu circuito no tiene solución ({diag})",), esp)
                if not self._coincide(dado, p.referencia):
                    return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                        f"contraejemplo en pequeña señal (Vin = {float(vin):g} V, {p.nombre}), nodo "
                        f"{self.salida}: se esperaba {_polar(*p.referencia)} y tu circuito da "
                        f"{_polar(*dado)}",), esp,
                        Contraejemplo("ss", f"Vin = {float(vin):g} V, {p.nombre}", self.salida,
                                      _polar(*p.referencia), _polar(*dado)))
            extra += f" y en las {len(pts)} frecuencias de pequeña señal alrededor del punto de trabajo"
        if self.transitorio:
            tstop, n, pasos, ref = self.transitorio
            vals, est, diag = _tran(red, self.salida, tstop, n, pasos)
            if est == "unsupported":
                return Resultado(NO_VERIFICADO, Fraction(0), tuple(notas) + (
                    f"transitorio: el motor no resuelve esta red ({diag}); queda para revisión",), esp)
            if est != "ok":
                return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                    f"transitorio: tu circuito no tiene solución ({diag})",), esp)
            for k, (a, r) in enumerate(zip(vals, ref), start=1):
                if abs(a - r) > max(self.tol * abs(r), self.tol_abs):
                    t = Fraction(tstop) * k / n
                    return Resultado("incorrecto", Fraction(0), tuple(notas) + (
                        f"contraejemplo en t = {float(t):.4g} s, nodo {self.salida}: se esperaba "
                        f"{float(r):.4g} V y tu circuito da {float(a):.4g} V (escalón de 1 V, "
                        "condiciones iniciales nulas)",), esp,
                        Contraejemplo("tran", f"t = {float(t):.4g} s", self.salida,
                                      f"{float(r):.4g} V", f"{float(a):.4g} V"))
            extra = f" y en los {n} instantes del transitorio"
        return Resultado("correcto", Fraction(1), tuple(notas) + (
            f"misma respuesta en los {len(self.puntos_prueba)} puntos de prueba lineales{extra} "
            "(equivalencia en esos puntos, no en todas las frecuencias ni en todos los instantes)",), esp)


def _frecuencias(banda, n: int = 5) -> tuple:
    """n frecuencias logarítmicas entre los extremos, a 3 cifras."""
    a, b = (lee(str(x)) for x in banda)
    fa, fb = a.a_base(), b.a_base()
    if a.unidad is None or a.unidad.base != "Hz" or b.unidad is None or b.unidad.base != "Hz":
        raise _Invalido("la banda va en Hz")
    if not (0 < fa < fb):
        raise _Invalido("banda: 0 < f_min < f_max")
    out = []
    with localcontext() as ctx:
        ctx.prec = 30
        r = (fb / fa) ** (Decimal(1) / (n - 1))
        for k in range(n):
            f = fa * r ** k
            out.append(f"{Quantity(f, parse_unit('Hz')).format(3).replace(' ', '')}")
    return tuple(dict.fromkeys(out))


def carga(o: dict, base: dict, donde: str) -> ObjetivoCircuito:
    campos = {"id", "tipo", "puntos", "pista", "referencia", "entrada", "salida", "banda",
              "frecuencias", "dc", "tol", "tol_abs", "max_componentes", "tipos", "serie", "transitorio", "entradas",
              "pequena_senal"}
    extra = set(o) - campos
    if extra:
        raise _Invalido(f"{donde}: campos desconocidos {sorted(extra)}")
    entrada, salida = str(o.get("entrada", "IN")), str(o.get("salida", "OUT"))
    if entrada == salida or "0" in (entrada, salida):
        raise _Invalido(f"{donde}: entrada y salida distintas y distintas de 0")
    try:
        if "frecuencias" in o:
            fs = tuple(str(f) for f in o["frecuencias"])
            for f in fs:
                r = lee(f)
                if r.unidad is None or r.unidad.base != "Hz" or r.valor <= 0:
                    raise _Invalido(f"{donde}: frecuencia {f!r} inválida")
        else:
            fs = _frecuencias(o.get("banda", ["10 Hz", "100 kHz"]))
        tol = lee(str(o.get("tol", "1%")).replace("%", "").strip())
        tol_abs = lee(str(o.get("tol_abs", "1 nV")))
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: {e}") from None
    if not str(o.get("tol", "1%")).strip().endswith("%") or not (0 <= tol.valor < 100):
        raise _Invalido(f"{donde}: tol en %, en [0, 100)")
    if tol_abs.unidad is None or tol_abs.unidad.base != "V" or tol_abs.valor < 0:
        raise _Invalido(f"{donde}: tol_abs en V")
    dc = o.get("dc", True)
    if not isinstance(dc, bool):
        raise _Invalido(f"{donde}: dc debe ser true/false")
    tipos = tuple(str(t).upper() for t in o.get("tipos", TIPOS_POR_DEFECTO))
    if not tipos or set(tipos) - set(TIPOS_POR_DEFECTO) - set(NOLINEALES):
        raise _Invalido(f"{donde}: tipos admitidos: {TIPOS_POR_DEFECTO + NOLINEALES}")
    nolineal = bool(set(tipos) & set(NOLINEALES))
    maxc = o.get("max_componentes")
    if maxc is not None and (not isinstance(maxc, int) or isinstance(maxc, bool) or maxc < 1):
        raise _Invalido(f"{donde}: max_componentes debe ser un entero positivo")
    serie = o.get("serie")
    if serie is not None:
        serie = str(serie).upper()
        if serie not in _series():
            raise _Invalido(f"{donde}: serie {serie!r} desconocida")
    try:
        red = lee_red(str(o.get("referencia", "")), entrada, salida, nolineal)
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: referencia: {e}") from None
    ref_nl = any(x.type.upper() in NOLINEALES for x in red.circuito.components)
    if ref_nl and not nolineal:
        raise _Invalido(f"{donde}: la referencia lleva dispositivos no lineales: decláralos en tipos")
    if "entradas" in o and not nolineal:
        raise _Invalido(f"{donde}: entradas solo vale con dispositivos no lineales en tipos")
    if "pequena_senal" in o and not nolineal:
        raise _Invalido(f"{donde}: pequena_senal solo vale con dispositivos no lineales en tipos "
                        "(sin ellos, usa frecuencias)")
    previo = ObjetivoCircuito(base["id"], base["puntos"], base["pista"], entrada, salida, (),
                              Fraction(tol.valor) / 100, Fraction(tol_abs.a_base()),
                              maxc, tipos, serie)
    problemas = colgantes(red, (entrada, salida, "0")) + previo.restricciones(red)
    if problemas:
        raise _Invalido(f"{donde}: la referencia no cumple sus propias restricciones: "
                        + "; ".join(problemas))
    pts = []
    entradas = None
    if nolineal:
        try:
            vs = [lee(str(x)) for x in o.get("entradas", ENTRADAS_POR_DEFECTO)]
        except RespuestaIlegible as e:
            raise _Invalido(f"{donde}: entradas: {e}") from None
        if not vs or len(vs) > 20 or any(v.unidad is None or v.unidad.base != "V" for v in vs):
            raise _Invalido(f"{donde}: entradas: de 1 a 20 tensiones en V")
        entradas = []
        for v in vs:
            vin = v.a_base()
            val, est, diag = _dc_nl(red, salida, vin)
            if est != "ok":
                raise _Invalido(f"{donde}: la referencia no converge con Vin = {vin} V ({diag})")
            entradas.append((vin, val))
        entradas = tuple(entradas)
        if "frecuencias" in o or "banda" in o or o.get("dc", False):
            raise _Invalido(f"{donde}: con dispositivos no lineales solo se compara la continua "
                            "no lineal y el transitorio: quita dc, frecuencias y banda")
        dc = False
        fs = ()
    if dc:
        v, est, diag = _dc(red, salida)
        if est != "ok":
            raise _Invalido(f"{donde}: la referencia no se resuelve en continua ({diag})")
        pts.append(Punto("continua", None, (v, Fraction(0))))
    for f in fs:
        v, est, diag = _ac(red, salida, f)
        if est != "ok":
            raise _Invalido(f"{donde}: la referencia no se resuelve a {f} ({diag})")
        pts.append(Punto(f, f, v))
    tran = None
    if "transitorio" in o:
        tran = _carga_transitorio(o["transitorio"], red, salida, donde)
    ss = None
    if "pequena_senal" in o:
        ss = _carga_pequena_senal(o["pequena_senal"], red, salida, donde)
    return ObjetivoCircuito(base["id"], base["puntos"], base["pista"], entrada, salida,
                            tuple(pts), previo.tol, previo.tol_abs, maxc, tipos, serie, TIPO, tran,
                            entradas, ss)


def _carga_pequena_senal(t, red: Red, salida: str, donde: str) -> tuple:
    """``{"vin": "5 V", "frecuencias": ["1 kHz", …]}`` → (vin, (Punto, …)) con la referencia
    calculada por el linealizador del laboratorio. Hasta 10 frecuencias, todas deben resolverse."""
    if not isinstance(t, dict) or set(t) - {"vin", "frecuencias", "banda"}:
        raise _Invalido(f"{donde}: pequena_senal es {{vin, frecuencias | banda}}")
    try:
        v = lee(str(t.get("vin", "0 V")))
        if v.unidad is None or v.unidad.base != "V":
            raise _Invalido(f"{donde}: pequena_senal.vin en V")
        if "frecuencias" in t:
            fs = tuple(str(f) for f in t["frecuencias"])
            for f in fs:
                r = lee(f)
                if r.unidad is None or r.unidad.base != "Hz" or r.valor <= 0:
                    raise _Invalido(f"{donde}: frecuencia {f!r} inválida")
        else:
            fs = _frecuencias(t.get("banda", ["100 Hz", "100 kHz"]), 3)
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: pequena_senal: {e}") from None
    if not fs or len(fs) > 10:
        raise _Invalido(f"{donde}: pequena_senal: de 1 a 10 frecuencias")
    vin = v.a_base()
    pts = []
    for f in fs:
        fas, est, diag = _ss(red, salida, vin, f)
        if est != "ok":
            raise _Invalido(f"{donde}: la referencia no se resuelve en pequeña señal a {f} ({diag})")
        pts.append(Punto(f, f, fas))
    return (vin, tuple(pts))


def _carga_transitorio(t, red: Red, salida: str, donde: str) -> tuple:
    if not isinstance(t, dict) or not set(t) <= {"tstop", "instantes", "pasos"} or "tstop" not in t:
        raise _Invalido(f"{donde}: transitorio: {{tstop, instantes?, pasos?}}")
    try:
        r = lee(str(t["tstop"]))
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: transitorio: {e}") from None
    if r.unidad is None or r.unidad.base != "s" or r.a_base() <= 0:
        raise _Invalido(f"{donde}: transitorio: tstop es un tiempo positivo")
    n = t.get("instantes", 10)
    pasos = t.get("pasos", 500)
    if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 50) \
            or not (isinstance(pasos, int) and not isinstance(pasos, bool) and 100 <= pasos <= 2000) \
            or pasos % n:
        raise _Invalido(f"{donde}: transitorio: instantes en 1–50, pasos en 100–2000 y múltiplo de instantes")
    tstop = r.a_base()
    vals, est, diag = _tran(red, salida, tstop, n, pasos)
    if est != "ok":
        raise _Invalido(f"{donde}: la referencia no se resuelve en el tiempo ({diag})")
    return (tstop, n, pasos, tuple(vals))
