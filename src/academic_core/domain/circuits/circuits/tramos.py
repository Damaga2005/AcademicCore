# SPDX-License-Identifier: MIT
"""CI-2 ola 2 (§4.6): diodos a tramos con estados comprobados.

Solo diodos (ideal, Vγ, Vγ+Rs y Zener, con o sin Rs desde el 2026-11-08); BJT/MOS/op-amp llegan con CI-9. El Zener
tiene un tercer estado, ``BRK`` (ruptura inversa: V(K)−V(A) = Vz, con i(K→A) ≥ 0), y
OFF exige −Vz ≤ V(A)−V(K) ≤ Vγ. Se enumeran
los estados (hasta 8 diodos y 256 combinaciones; por encima, el estado se busca
como complementariedad lineal por Lemke, `tramos_lcp.py`, y se comprueba igual; si
Lemke no concluye, o con `exhaustivo=True`, se enumeran todos sin tope), se ordenan con
heurística (el estado que sugiere el circuito con todos apagados va
primero), cada estado se resuelve lineal con CI-1 sellado y se comprueba su
condición con los números: ON exige i(A→K) ≥ 0, OFF exige v(A)−v(K) ≤ Vγ.
Lo que falla queda como REFUTADA con el valor que lo contradice («¿condueix
el díode? no, perquè i = −0,3 mA»); si nada cuadra, INCONSISTENT_MODEL con
los intentos (nunca se muestra un estado violado).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion,
)
from academic_core.domain.circuits.circuits.pasos import Hipotesis, Traza
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import (
    Quantity,
    parse_unit,
)


class ModeloInconsistente(ValueError):
    """Ningún estado a tramos es consistente (INCONSISTENT_MODEL §4.13).

    Lleva los intentos refutados: no es un callejón sin explicación.
    """

    def __init__(self, mensaje: str, refutados: tuple):
        super().__init__(mensaje)
        self.refutados = refutados


@dataclass(frozen=True)
class ModeloDiodo:
    """El modelo a tramos de un diodo."""

    ref: str
    kind: str = "VGAMMA"  # IDEAL | VGAMMA | VGAMMA_RS | ZENER
    vgamma: Fraction = Fraction(7, 10)
    rs: Fraction = Fraction(0)
    vz: Fraction = Fraction(0)   # solo ZENER: tensión de ruptura inversa (> 0)

    def __post_init__(self):
        if self.kind not in ("IDEAL", "VGAMMA", "VGAMMA_RS", "ZENER"):
            raise EntradaInvalida(
                f"modelo {self.kind!r} para {self.ref}; son IDEAL, VGAMMA, "
                f"VGAMMA_RS o ZENER")
        if self.kind == "ZENER":
            if self.vz <= 0:
                raise EntradaInvalida(f"ZENER {self.ref} sin Vz > 0")
        elif self.vz != 0:
            raise EntradaInvalida(f"{self.kind} {self.ref} no lleva Vz")
        if self.kind == "IDEAL" and (self.vgamma != 0 or self.rs != 0):
            raise EntradaInvalida("IDEAL no lleva Vγ ni Rs")
        if self.vgamma < 0 or self.rs < 0:
            raise EntradaInvalida("Vγ y Rs no son negativos")


def _estados_de(mod: "ModeloDiodo") -> tuple:
    """Estados posibles del diodo: OFF y ON; el Zener añade BRK (ruptura)."""
    return ("OFF", "ON", "BRK") if mod.kind == "ZENER" else ("OFF", "ON")


@dataclass
class SolucionTramos:
    estados: dict = field(default_factory=dict)  # ref -> "ON" | "OFF"
    solucion: SolucionDC | None = None
    refutados: tuple = ()          # ((estados, motivo), ...)
    alternativas: int = 0          # otros consistentes además del primero
    #: "enumeracion" (todas las combinaciones) | "lcp" (Lemke, más de 8 / 256)
    metodo: str = "enumeracion"
    #: "exhaustiva" (enumeración: `alternativas` es exacto) | "probada" (LCP
    #: con matriz P: único) | "enumerada" (LCP sin matriz P: todos los estados
    #: del LCP por ramas con poda por LP exacta, `alternativas` exacto; séptima
    #: ronda, antes "no_comprobada")
    unicidad: str = "exhaustiva"


def _qty(frac: Fraction, unidad: str) -> Quantity:
    """Fraction a Quantity: la división va en Decimal ambiente (Vγ y Rs
    habituales —0,7; 100— son exactos; una fracción no finita se redondea
    a 28 cifras, muy por debajo de cualquier tolerancia de comprobación)."""
    from decimal import Decimal
    return Quantity(Decimal(frac.numerator) / Decimal(frac.denominator),
                    parse_unit(unidad))


def _medio_libre(nets: set, ref: str) -> str:
    k = 0
    while f"{ref}_M{k}" in nets:
        k += 1
    return f"{ref}_M{k}"


def _nuevo_ref(usados: set, letra: str) -> str:
    k = 9000
    while f"{letra}{k}" in usados:
        k += 1
    usados.add(f"{letra}{k}")
    return f"{letra}{k}"


def _equivalente(circuito: Circuit, modelos: dict[str, ModeloDiodo],
                 estado: dict[str, str]):
    """El circuito lineal del estado + qué sustituta lleva cada diodo ON
    (para leer después su corriente A→K)."""
    etiqueta = ",".join(f"{r}={e}" for r, e in sorted(estado.items()) if r in modelos)
    copia = Circuit(f"{circuito.name} [{etiqueta}]")
    usados = {c.ref.upper() for c in circuito.components}
    sustitutas: dict[str, str] = {}
    for c in circuito.components:
        if c.ref.upper() not in modelos:
            copia.add(c)
            continue
        mod = modelos[c.ref.upper()]
        a, k = c.pins["A"], c.pins["K"]
        if estado[c.ref.upper()] == "OFF":
            continue
        if estado[c.ref.upper()] == "BRK":
            # ruptura inversa: V(K) − V(A) = Vz + Rs·i(K→A); la sustituta va + en
            # K, así que su corriente +→− es K→A (la que debe ser ≥ 0)
            positivo, negativo, valor = k, a, mod.vz
        elif mod.kind == "IDEAL":
            positivo, negativo, valor = a, k, Fraction(0)
        else:
            positivo, negativo, valor = a, k, mod.vgamma
        v = _nuevo_ref(usados, "V")
        if mod.rs:
            # Vγ + Rs (o Vz + Rs, desde el 2026-11-08 también el Zener): la
            # fuente y la resistencia en serie por un nodo intermedio nuevo
            medio = _medio_libre(set(copia.nets) | {a, k}, c.ref.upper())
            copia.add(Component(v, "V", _qty(valor, "V"),
                                {"+": positivo, "-": medio}))
            copia.add(Component(_nuevo_ref(usados, "R"), "R", _qty(mod.rs, "ohm"),
                                {"1": medio, "2": negativo}))
        else:
            copia.add(Component(v, "V", _qty(valor, "V"),
                                {"+": positivo, "-": negativo}))
        sustitutas[c.ref.upper()] = v
    return copia, sustitutas


def _vth_sin_diodo(circuito: Circuit, comp, quitar: set | None = None) -> Fraction:
    """Tensión en bornes del diodo con él quitado (lo que vería apagado).

    ``quitar`` son las referencias que también se quitan: con todos los diodos
    apagados los demás están abiertos y el análisis de Thevenin no admite
    diodos en el circuito. Quitar la rama puede dejar nodos flotando: entonces
    no hay Vth que mirar y el estado no se confirma por aquí.
    """
    fuera = {r.upper() for r in (quitar or ())} | {comp.ref.upper()}
    from academic_core.domain.circuits.thevenin import (
        TheveninPort, analyze_thevenin,
    )
    from academic_core.domain.circuits.thevenin.result import (
        EquivalentStatus,
    )
    base = Circuit(f"{circuito.name}-sin-{comp.ref}")
    for c in circuito.components:
        if c.ref.upper() not in fuera:
            base.add(c)
    base.nets.update(circuito.nets)
    res = analyze_thevenin(base, TheveninPort(comp.pins["A"], comp.pins["K"]))
    if res.status not in (EquivalentStatus.SOLVED, EquivalentStatus.VERIFIED):
        raise UnsupportedElementError(
            f"sin Vth en bornes de {comp.ref}: {res.status.value} "
            f"({'; '.join(res.diagnostics)})")
    return res._v_th_exact


def _adivina(circuito: Circuit, modelos: dict[str, ModeloDiodo],
             traza: Traza) -> dict[str, str]:
    """Heurística de orden: el que ve más de Vγ quitado supone ON. Es solo
    orden (la comprobación decide)."""
    sup = {}
    for r, mod in modelos.items():
        comp = next(c for c in circuito.components
                    if c.ref.upper() == r.upper())
        vgamma = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
        try:
            v = _vth_sin_diodo(circuito, comp)
        except Exception:
            sup[r] = "OFF"
            continue
        if v > vgamma:
            sup[r] = "ON"
        elif mod.kind == "ZENER" and v < -mod.vz:
            sup[r] = "BRK"
        else:
            sup[r] = "OFF"
    traza.anade("ASSUME", "TRAMOS", "orden con heurística",
                despues="; ".join(f"{r}={e}" for r, e in sup.items()),
                motivo="el que ya supera Vγ (o −Vz, si es Zener) quitado probablemente conduce")
    return sup


def _prueba_todo_off(circuito: Circuit, modelos: dict[str, ModeloDiodo],
                      est: dict, traza: Traza):
    """Todo apagado: cada diodo se mira por su puerto (Vth con él quitado).
    Sin resolver mutilados que flotan."""
    for r, mod in modelos.items():
        comp = next(c for c in circuito.components
                    if c.ref.upper() == r.upper())
        vgamma = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
        try:
            v = _vth_sin_diodo(circuito, comp, quitar=set(modelos))
        except Exception as exc:
            return False, f"{r} OFF sin Vth que mirar ({exc})", None, {}
        if v > vgamma:
            return False, (f"{r} OFF con V(A)−V(K) = {v} > {vgamma}: "
                            f"debería conducir"), None, {}
        if mod.kind == "ZENER" and v < -mod.vz:
            return False, (f"{r} OFF con V(A)−V(K) = {v} < {-mod.vz}: "
                            f"debería romper"), None, {}
    traza.anade("CHECK_ASSUMPTION", "TRAMOS", "estado " + _fmt_est(est),
                despues="todos bajo Vγ (y sobre −Vz los Zener) en sus puertos",
                motivo="apagados coherentes")
    return True, "", None, {}


def _prueba_mixto(circuito: Circuit, modelos: dict[str, ModeloDiodo],
                  est: dict, traza: Traza):
    equiv, sustitutas = _equivalente(circuito, modelos, est)
    try:
        inf = resolver_dc(equiv)
    except Exception as exc:
        return False, f"no resuelve: {exc}", None, {}
    traza.pasos.extend(inf.traza.pasos)
    ok, motivo = _comprueba_equiv(circuito, modelos, est, sustitutas, inf)
    return ok, motivo, inf, sustitutas


def _comprueba_equiv(circuito: Circuit, modelos: dict[str, ModeloDiodo],
                     estado: dict[str, str], sustitutas: dict, inf
                     ) -> tuple[bool, str]:
    """Condiciones con la solución del equivalente: ON con i(A→K) ≥ 0
    (la sustituta va + en A: su +→− ES A→K), OFF con V(A)−V(K) ≤ Vγ.
    Terminal ausente = no confirmable = REFUTADA (el 0 por defecto
    fingiría una comprobación)."""
    for r, mod in modelos.items():
        comp = next(c for c in circuito.components
                    if c.ref.upper() == r.upper())
        a, k = comp.pins["A"], comp.pins["K"]
        vgamma = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
        if estado[r] == "BRK":
            i = inf.solucion.corrientes.get(sustitutas[r])      # K→A
            if i is None or i < 0:
                return False, (f"{r} BRK con i(K→A) = {i}: la corriente "
                                f"va al revés")
        elif estado[r] == "ON":
            i = inf.solucion.corrientes.get(sustitutas[r])
            if i is None or i < 0:
                return False, (f"{r} ON con i(A→K) = {i}: la corriente "
                                f"va al revés")
        else:
            if a not in inf.solucion.tensiones or \
                    k not in inf.solucion.tensiones:
                return False, (f"{r} OFF sin tensión que mirar "
                                f"(nodo flotante)")
            v = inf.solucion.tensiones[a] - inf.solucion.tensiones[k]
            if v > vgamma:
                return False, (f"{r} OFF con V(A)−V(K) = {v} > "
                                f"{vgamma}: debería conducir")
            if mod.kind == "ZENER" and v < -mod.vz:
                return False, (f"{r} OFF con V(A)−V(K) = {v} < "
                                f"{-mod.vz}: debería romper")
    return True, ""


#: hasta aquí se enumeran todos los estados por defecto (decide la unicidad); por
#: encima va Lemke, con la enumeración de respaldo si no concluye y con
#: `exhaustivo=True` para pedirla siempre. No es un tope (2026-11-08).
TOPE_DIODOS = 8
TOPE_COMBINACIONES = 256


def _solve_lcp(circuito: Circuit, modelos: dict, combos: int,
               traza: Traza) -> SolucionTramos:
    """Más de 8 diodos o 256 combinaciones: Lemke y la comprobación de siempre."""
    from academic_core.domain.circuits.circuits.tramos_lcp import resuelve_lcp
    traza.anade("CLASSIFY", "TRAMOS",
                f"{len(modelos)} diodos, {combos} combinaciones",
                motivo=f"más de {TOPE_DIODOS} diodos o {TOPE_COMBINACIONES} "
                       f"combinaciones no se enumeran: complementariedad lineal")
    try:
        r = resuelve_lcp(circuito, modelos, traza)
        candidatos, unicidad = r[0], r[1]
        otros = r[2] if len(r) > 2 else 0
    except UnsupportedElementError as exc:
        # 2026-11-08: Lemke sin conclusión (rayo con M no semidefinida, sin
        # estado base que resuelva) ya no rehúsa: se enumeran todos los estados
        return _respaldo(circuito, modelos, traza, f"Lemke no concluye ({exc})")
    motivos = []
    for est in candidatos:
        if all(e == "OFF" for e in est.values()):
            ok, motivo, inf, sustitutas = _prueba_todo_off(circuito, modelos, est, traza)
        else:
            ok, motivo, inf, sustitutas = _prueba_mixto(circuito, modelos, est, traza)
        traza.anade("CHECK_ASSUMPTION", "TRAMOS", "estado " + _fmt_est(est),
                    despues=("CONFIRMADA" if ok else f"REFUTADA: {motivo}"),
                    motivo="el estado de Lemke se comprueba con el circuito "
                           "equivalente, como cualquier hipótesis",
                    hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA")
                                    for r, e in sorted(est.items())))
        if ok:
            break
        motivos.append(f"{_fmt_est(est)}: {motivo}")
    else:
        # el punto de Lemke no pasa el comprobador independiente: no se muestra;
        # decide la enumeración (que no usa Lemke)
        return _respaldo(circuito, modelos, traza,
                         "el punto de Lemke no pasa la comprobación con ninguna "
                         "etiqueta: " + "; ".join(motivos))
    sol = (_mapea_off(circuito, modelos, est, traza) if inf is None
           else _mapea(circuito, modelos, est, inf, sustitutas))
    return SolucionTramos(estados=dict(est), solucion=sol, refutados=(),
                          alternativas=otros, metodo="lcp", unicidad=unicidad)


def _respaldo(circuito: Circuit, modelos: dict, traza: Traza, motivo: str):
    """Sin conclusión de Lemke: enumeración exhaustiva, sin tope (2026-11-08)."""
    traza.anade("CLASSIFY", "TRAMOS", "enumeración exhaustiva de respaldo",
                antes=motivo,
                motivo="Lemke no decide: se prueban todos los estados (coste "
                       "exponencial en el número de diodos, sin tope)")
    return _enumera(circuito, modelos, traza)


def solve_piecewise(circuito: Circuit, modelos: dict[str, ModeloDiodo],
                    traza: Traza | None = None,
                    exhaustivo: bool = False) -> SolucionTramos:
    """Enumera estados, comprueba cada uno y devuelve el consistente.

    Hasta 8 diodos / 256 combinaciones se enumera; por encima, Lemke (y la
    enumeración si Lemke no concluye). Con ``exhaustivo`` se enumera siempre,
    sin tope: decide la unicidad (`alternativas` exacto) a coste exponencial.
    """
    traza = Traza() if traza is None else traza
    for r in modelos:
        comp = next((c for c in circuito.components
                     if c.ref.upper() == r.upper()), None)
        if comp is None:
            raise EntradaInvalida(f"no hay ningún {r} en {circuito.name}")
        if comp.type.upper() != "D":
            raise EntradaInvalida(f"{r} no es un diodo (es {comp.type})")
    if not modelos:
        raise EntradaInvalida("sin diodos no hay tramos que probar")
    combos = 1
    for r in modelos:
        combos *= len(_estados_de(modelos[r]))
    if not exhaustivo and (len(modelos) > TOPE_DIODOS or combos > TOPE_COMBINACIONES):
        return _solve_lcp(circuito, modelos, combos, traza)
    return _enumera(circuito, modelos, traza)


def _enumera(circuito: Circuit, modelos: dict, traza: Traza) -> SolucionTramos:
    """Todos los estados, uno a uno (sin lista entera en memoria)."""
    import itertools
    refs = sorted(modelos)
    sugerido = _adivina(circuito, modelos, traza)

    def estados():
        # el sugerido primero; el resto en orden lexicográfico determinista
        # (producto de las listas ordenadas = orden de la lista de etiquetas)
        yield dict(sugerido)
        for ts in itertools.product(*(sorted(_estados_de(modelos[r])) for r in refs)):
            e = dict(zip(refs, ts))
            if e != sugerido:
                yield e
    consistentes = []
    refutados = []
    for est in estados():
        if all(e == "OFF" for e in est.values()):
            ok, motivo, inf, sustitutas = _prueba_todo_off(
                circuito, modelos, est, traza)
        else:
            ok, motivo, inf, sustitutas = _prueba_mixto(
                circuito, modelos, est, traza)
        marca = "CONFIRMADA" if ok else "REFUTADA"
        traza.anade("CHECK_ASSUMPTION", "TRAMOS",
                    "estado " + _fmt_est(est),
                    despues=f"{marca}" + (f": {motivo}" if motivo else ""),
                    hipotesis=tuple(Hipotesis(f"{r} {e}", "SUPUESTA")
                                    for r, e in sorted(est.items())))
        if ok:
            consistentes.append((est, inf, sustitutas))
        else:
            refutados.append((dict(est), motivo))
    if not consistentes:
        raise ModeloInconsistente(
            "ningún estado a tramos cuadra; prueba un modelo con Rs "
            "(ideal + resistencia en serie suaviza la contradicción)",
            tuple(refutados))
    (est, inf, sustitutas), resto = consistentes[0], consistentes[1:]
    if resto:
        traza.anade("ASSUME", "TRAMOS",
                    f"{len(resto)} estado(s) también consistente(s)",
                    despues="; ".join(_fmt_est(e) for e, _i, _s in resto),
                    motivo="biestabilidad o frontera exacta: se muestra el "
                           "primero y se avisa, no se elige en silencio")
    if inf is None:
        # todo OFF confirmado por puertos: tensiones solo donde el resto
        # del circuito las fija (los flotantes sin el diodo no se inventan)
        sol = _mapea_off(circuito, modelos, est, traza)
    else:
        sol = _mapea(circuito, modelos, est, inf, sustitutas)
    return SolucionTramos(estados=dict(est), solucion=sol,
                          refutados=tuple(refutados),
                          alternativas=len(resto))


# --------------------------------------------------------------------------- #
# La caracteristica de transferencia vo(vi): el barrido con rupturas (§4.6)
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class PuntoCaracteristica:
    """Un punto de la caracteristica: la entrada, la salida y el estado."""

    entrada: Decimal
    salida: Decimal
    corriente: Decimal
    estados: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Ruptura:
    """Un punto de ruptura: donde el estado de un diodo cambia."""

    valor: Decimal
    antes: dict = field(default_factory=dict)
    despues: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SolucionBarrido:
    """El barrido completo: los puntos, las rupturas y lo que se declaro."""

    ref_entrada: str
    ref_salida: str
    puntos: tuple = ()
    rupturas: tuple = ()
    detalle: str = ""
    status: str = "SOLVED"

    @property
    def intervalos(self) -> tuple:
        """La tabla ``intervalo de vi -> estado -> vo(vi)`` (§4.6)."""
        filas = []
        cortes = [r.valor for r in self.rupturas]
        for punto in self.puntos:
            i = 0
            while i < len(cortes) and cortes[i] <= punto.entrada:
                i += 1
            filas.append((punto, i))
        return tuple(filas)


def _con_entrada(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    """El mismo circuito con la fuente de entrada al valor dado.

    ``valor`` va en la **unidad base** de la fuente (A, V… ✓): así el barrido
    no depende de cómo se haya escrito el valor original ✓.
    """
    nuevo = Circuit(circuito.name)
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            nuevo.add(Component(
                c.ref, c.type,
                Quantity(valor, parse_unit(c.value.unit.base))
                if c.value is not None else None,
                dict(c.pins), dict(c.parameters or {})))
        else:
            nuevo.add(c)
    return nuevo


def barrido_caracteristica(
    circuito: Circuit,
    modelos: dict,
    ref_entrada: str,
    ref_salida: str,
    valores: Sequence,
    ref_corriente: str | None = None,
    traza=None,
) -> SolucionBarrido:
    """La caracteristica ``vo(vi)`` del circuito con diodos, con sus rupturas.

    Para cada valor de la fuente de entrada se resuelve el **estado a tramos**
    (:func:`solve_piecewise`) ✓ y se lee la salida ✓.  Los **puntos de
    ruptura** —donde el estado de un diodo cambia ✓ — se localizan por
    **biseccion** sobre el cambio de estado ✓.

    Lo que el spec (§4.6, punto 7) pide es el punto de ruptura **simbolico**
    (el valor de ``vi`` donde la condicion pasa a igualdad ✗): aquí se localiza
    **numericamente**, con la tolerancia de la biseccion, y se declara ✓.
    """
    valores = [Decimal(str(v)) for v in valores]
    if len(valores) < 2:
        raise EntradaInvalida("el barrido necesita al menos dos valores")
    if ref_entrada not in {c.ref.upper() for c in circuito.components}:
        raise EntradaInvalida(f"no hay ninguna fuente {ref_entrada}")
    puntos = []
    for valor in valores:
        circuito_en = _con_entrada(circuito, ref_entrada, valor)
        estado = solve_piecewise(circuito_en, modelos, traza=traza)
        solucion = estado.solucion
        salida = Decimal(0)
        corriente = Decimal(0)
        if solucion is not None:
            salida = solucion.tensiones.get(ref_salida, Decimal(0))
            corriente = (solucion.corrientes.get(ref_corriente, Decimal(0))
                         if ref_corriente else Decimal(0))
        puntos.append(PuntoCaracteristica(valor, salida, corriente,
                                           dict(estado.estados)))
    try:
        rupturas = _recorre(circuito, modelos, ref_entrada, min(valores), max(valores),
                            dict(next(p for p in puntos if p.entrada == min(valores)).estados))
        detalle = ("(séptima ronda) rupturas por tramos afines: con el estado fijo la "
                   "red es lineal en vi, cada holgura es α + β·vi y la ruptura es "
                   "−α/β (despeje sobre DC a 28 cifras, no bisección); se recorre "
                   "todo el intervalo, así que también salen los cambios que van y "
                   "vuelven entre dos puntos del barrido")
    except _SinRecorrido as exc:
        rupturas = _biseca(circuito, modelos, ref_entrada, puntos, traza)
        detalle = (f"puntos de ruptura localizados por biseccion entre puntos con "
                   f"estados distintos (el recorrido afín no pudo: {exc})")
    return SolucionBarrido(ref_entrada, ref_salida, tuple(puntos),
                           tuple(rupturas), detalle)


def _biseca(circuito, modelos, ref_entrada, puntos, traza) -> list:
    rupturas = []
    for anterior, siguiente in zip(puntos, puntos[1:]):
        if anterior.estados == siguiente.estados:
            continue
        bajo, alto = anterior.entrada, siguiente.entrada
        for _ in range(60):
            medio = (bajo + alto) / 2
            estado_medio = solve_piecewise(
                _con_entrada(circuito, ref_entrada, medio), modelos, traza=traza)
            if estado_medio.estados == anterior.estados:
                bajo = medio
            else:
                alto = medio
        rupturas.append(Ruptura((bajo + alto) / 2, dict(anterior.estados),
                                dict(siguiente.estados)))
    return rupturas


class _SinRecorrido(Exception):
    """El recorrido afín no tiene con qué seguir (se vuelve a la bisección)."""


def _holguras(circuito: Circuit, modelos: dict, est: dict) -> list:
    """`[(diodo, cambio, h)]`: las holguras del estado (≥ 0 mientras vale) y el
    estado al que pasa el diodo si la suya cruza 0."""
    out = []
    if all(e == "OFF" for e in est.values()):
        for r, mod in sorted(modelos.items()):
            comp = next(c for c in circuito.components if c.ref.upper() == r.upper())
            try:
                v = Fraction(_vth_sin_diodo(circuito, comp, quitar=set(modelos)))
            except Exception as exc:  # noqa: BLE001
                raise _SinRecorrido(f"{r} sin Vth ({exc})") from exc
            out.append((r, "ON", (Fraction(0) if mod.kind == "IDEAL" else mod.vgamma) - v))
            if mod.kind == "ZENER":
                out.append((r, "BRK", v + mod.vz))
        return out
    equiv, sust = _equivalente(circuito, modelos, est)
    try:
        inf = resolver_dc(equiv)
    except Exception as exc:  # noqa: BLE001
        raise _SinRecorrido(f"el estado {_fmt_est(est)} no resuelve ({exc})") from exc
    sol = inf.solucion
    for r, mod in sorted(modelos.items()):
        comp = next(c for c in circuito.components if c.ref.upper() == r.upper())
        if est[r] in ("ON", "BRK"):
            i = sol.corrientes.get(sust[r])
            if i is None:
                raise _SinRecorrido(f"{r} sin corriente")
            out.append((r, "OFF", Fraction(i)))
        else:
            a, k = comp.pins["A"], comp.pins["K"]
            if a not in sol.tensiones or k not in sol.tensiones:
                raise _SinRecorrido(f"{r} OFF con un nodo flotante")
            v = Fraction(sol.tensiones[a]) - Fraction(sol.tensiones[k])
            out.append((r, "ON", (Fraction(0) if mod.kind == "IDEAL" else mod.vgamma) - v))
            if mod.kind == "ZENER":
                out.append((r, "BRK", v + mod.vz))
    return out


def _afines(circuito, modelos, ref_entrada, est, x: Fraction) -> list:
    """`[(diodo, cambio, h(x), pendiente)]`: con el estado fijo, h es afín en vi."""
    x2 = x + max(Fraction(1), abs(x))
    h1 = _holguras(_con_entrada(circuito, ref_entrada, _dec(x)), modelos, est)
    h2 = _holguras(_con_entrada(circuito, ref_entrada, _dec(x2)), modelos, est)
    return [(r, c, a, (b - a) / (x2 - x)) for (r, c, a), (_r, _c, b) in zip(h1, h2)]


def _dec(x: Fraction) -> Decimal:
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        return Decimal(x.numerator) / Decimal(x.denominator)


def _recorre(circuito, modelos, ref_entrada, desde: Decimal, hasta: Decimal,
             est0: dict) -> list:
    """De `desde` a `hasta`, estado a estado: en cada uno, la primera holgura que
    llega a 0 marca la ruptura (−α/β) y el estado siguiente es el que vale justo
    a la derecha (h ≥ 0 y, si h = 0, pendiente ≥ 0) entre los que cambian los
    diodos que llegan a 0 a la vez (primero de uno en uno)."""
    import itertools
    x, fin = Fraction(desde), Fraction(hasta)
    est = dict(est0)
    rupturas = []
    vistos = set()
    while True:
        hs = _afines(circuito, modelos, ref_entrada, est, x)
        escala = max([Fraction(1)] + [abs(a) for _r, _c, a, _p in hs])
        tol = escala / 10 ** 20
        if any(a < -tol for _r, _c, a, _p in hs):
            raise _SinRecorrido(f"el estado {_fmt_est(est)} no vale en vi = {_dec(x)}")
        raices = [(x - a / p, r, c) for r, c, a, p in hs if p < 0]
        raices = [z for z in raices if z[0] > x - tol]
        if not raices:
            return rupturas
        z = min(z[0] for z in raices)
        if z >= fin:
            return rupturas
        tolz = max(Fraction(1), abs(z)) / 10 ** 20
        justos = [(r, c) for zz, r, c in raices if zz - z <= tolz]
        nuevo = None
        for k in range(1, len(justos) + 1):
            for sub in itertools.combinations(justos, k):
                if len({r for r, _c in sub}) < k:
                    continue
                cand = dict(est)
                for r, c in sub:
                    cand[r] = c
                try:
                    hz = _afines(circuito, modelos, ref_entrada, cand, z)
                except _SinRecorrido:
                    continue
                if all(a >= -tol and (a > tol or p >= -tol) for _r, _c, a, p in hz):
                    nuevo = cand
                    break
            if nuevo is not None:
                break
        if nuevo is None:
            raise _SinRecorrido(f"en vi = {_dec(z)} ningún cambio de los diodos justos vale")
        clave = (z, tuple(sorted(nuevo.items())))
        if clave in vistos:  # pragma: no cover - falla cerrado
            raise _SinRecorrido(f"el recorrido vuelve a vi = {_dec(z)}")
        vistos.add(clave)
        rupturas.append(Ruptura(_dec(z), dict(est), dict(nuevo)))
        est, x = nuevo, z


@dataclass(frozen=True)
class SolucionCaracteristica:
    """La caracteristica I-V con su recta de carga y el punto de operacion."""

    ref_entrada: str
    ref_salida: str
    puntos: tuple = ()              # los puntos del barrido (PuntoCaracteristica)
    recta: tuple = ()               # los dos extremos de la recta de carga (i, v)
    interseccion: tuple | None = None   # el punto de operacion (i, v)
    rupturas: tuple = ()
    vth: Decimal = Decimal(0)
    rth: Decimal = Decimal(0)
    detalle: str = ""
    status: str = "SOLVED"


def _a_decimal(valor) -> Decimal:
    """El valor como ``Decimal`` (el motor a tramos trabaja en ``Fraction`` ✓)."""
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, Fraction):
        return Decimal(valor.numerator) / Decimal(valor.denominator)
    return Decimal(str(valor))


def _red_sin_excitacion(circuito: Circuit, refs_excitacion, refs_diodos) -> Circuit:
    """El circuito sin la fuente de excitacion ni los diodos ✓.

    El equivalente de Thevenin se ve desde la red que **rodea** al diodo ✓:
    la fuente que se barre es la excitacion (no cuenta ✓) y los diodos se
    quitan para que la red sea lineal ✓.
    """
    fuera = {r.upper() for r in refs_excitacion} | {r.upper() for r in refs_diodos}
    red = Circuit(f"{circuito.name}-red")
    for c in circuito.components:
        if c.ref.upper() in fuera:
            continue
        red.add(c)
    return red


def _thevenen_en(circuito: Circuit, puerto: tuple) -> tuple:
    """El equivalente de Thevenin visto desde el puerto, en Decimal."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    informe = resolver_dc(circuito, "THEVENIN", puerto=puerto)
    equivalente = informe.equivalente
    vth = equivalente["Vth"]
    rth = equivalente["Rth"]
    if isinstance(vth, Fraction):
        vth = Decimal(vth.numerator) / Decimal(vth.denominator)
    if isinstance(rth, Fraction):
        rth = Decimal(rth.numerator) / Decimal(rth.denominator)
    return Decimal(str(vth)), Decimal(str(rth))


def caracteristica_i_v(
    circuito: Circuit,
    modelos: dict,
    ref_entrada: str,
    ref_salida: str,
    valores: Sequence,
    puerto: tuple | None = None,
    ref_corriente: str | None = None,
    traza=None,
) -> SolucionCaracteristica:
    """La caracteristica I-V del circuito con diodos y su recta de carga ✓.

    ``puerto`` son los dos nodos desde los que se ve la red (los del diodo ✓);
    si no se da, se usan los del nodo de entrada y de salida ✓.
    """
    barrido = barrido_caracteristica(circuito, modelos, ref_entrada, ref_salida,
                                    valores, ref_corriente=ref_corriente,
                                    traza=traza)
    if puerto is None:
        puerto = (ref_entrada, "0")
    red = _red_sin_excitacion(circuito, (ref_entrada,), modelos)
    vth, rth = _thevenen_en(red, puerto)

    # La recta de carga en el plano (i, v): v = Vth - i*Rth ✓.  Se dibuja con
    # los extremos del rango de corriente del barrido ✓.
    corrientes = [p.entrada for p in barrido.puntos]
    if not corrientes:
        return SolucionCaracteristica(ref_entrada, ref_salida, status="UNSUPPORTED",
                                      detalle="el barrido no dio puntos")
    i_min, i_max = min(corrientes), max(corrientes)
    recta = ((i_min, vth - i_min * rth), (i_max, vth - i_max * rth))

    # El corte: donde la caracteristica cruza la recta ✓.
    interseccion = None
    anterior = None
    for punto in barrido.puntos:
        if anterior is not None:
            i_ant = _a_decimal(anterior.entrada)
            v_ant = _a_decimal(anterior.salida)
            i_act = _a_decimal(punto.entrada)
            v_act = _a_decimal(punto.salida)
            f_ant = v_ant - (vth - i_ant * rth)
            f_act = v_act - (vth - i_act * rth)
            if f_ant == 0:
                interseccion = (i_ant, v_ant)
                break
            if f_ant * f_act < 0:
                # Interpolacion lineal dentro del tramo ✓ (la caracteristica a
                # tramos es lineal a tramos ✓).
                t = f_ant / (f_ant - f_act)
                i_cruce = i_ant + t * (i_act - i_ant)
                v_cruce = vth - i_cruce * rth
                interseccion = (i_cruce, v_cruce)
                break
        anterior = punto
    detalle = ("el punto de operacion se busca por el cambio de signo y se "
               "interpola linealmente dentro del tramo (la caracteristica a "
               "tramos es lineal a tramos)")
    return SolucionCaracteristica(
        ref_entrada, ref_salida, barrido.puntos, recta, interseccion,
        barrido.rupturas, vth, rth, detalle, barrido.status)


@dataclass(frozen=True)
class EstadoSupuesto:
    """La hipotesis sobre un elemento condicional y lo que el motor dice de ella ✓."""

    ref: str
    estado: str          # "ON" | "OFF" ✓
    veredicto: str        # "confirmada" | "refutada" ✓
    motivo: str = ""      # el contraejemplo numerico, si la refuta ✓
    estado_alterno: str = ""   # el otro estado (el boton de probar) ✓
    alternativa: str = ""      # el motivo de la alternativa ✓


def prueba_estado(circuito: Circuit, modelos: dict, estado: dict, traza=None):
    """Prueba una **hipotesis concreta** sobre los diodos ✓.

    Devuelve ``(confirmada, motivo)`` ✓; si no se confirma, el motivo lleva el
    **contraejemplo numerico** ✓ (la corriente o la tension que la contradice ✓).
    """
    traza = Traza() if traza is None else traza
    for ref, mod in modelos.items():
        comp = next((c for c in circuito.components
                     if c.ref.upper() == ref.upper()), None)
        if comp is None:
            return False, f"no hay ningun {ref} en el circuito", None, {}
    ref = sorted(modelos)[0]
    if ref in estado:
        ok, motivo, inf, sustitutas = _prueba_mixto(circuito, modelos, estado, traza)
        return ok, motivo, inf, sustitutas
    return False, "no se ha indicado ningun estado", None, {}


def panel_hipotesis(circuito: Circuit, modelos: dict, traza=None) -> tuple:
    """El panel de hipotesis: por cada diodo, su estado y lo que el motor dice ✓.

    Devuelve la tupla de :class:`EstadoSupuesto` ✓ y el estado consistente ✓
    (el que el motor confirmo ✓).
    """
    solucion = solve_piecewise(circuito, modelos, traza=traza)
    consistente = dict(solucion.estados)
    refutados = {tuple(sorted(est)): motivo for est, motivo in solucion.refutados}
    lineas = []
    for ref in sorted(modelos):
        estado = consistente.get(ref, "")
        otros = [e for e in _estados_de(modelos[ref]) if e != estado]
        alternativo = otros[0] if otros else ""
        motivo = refutados.get(tuple(sorted({**consistente, ref: alternativo})), "")
        lineas.append(EstadoSupuesto(
            ref=ref,
            estado=estado,
            veredicto="confirmada" if estado else "sin confirmar",
            motivo="",
            estado_alterno=alternativo,
            alternativa=motivo,
        ))
    return tuple(lineas), consistente


def _fmt_est(est: dict) -> str:
    return ",".join(f"{r}={e}" for r, e in sorted(est.items()))


def _mapea_off(circuito: Circuit, modelos: dict[str, ModeloDiodo],
               estado: dict, traza: Traza) -> SolucionDC:
    """Todo OFF: intenta el circuito sin diodos; si flota, tensiones
    parciales (referencia + fuentes a ref) sin inventar el resto."""
    from academic_core.domain.circuits.circuits.metodo_comun import (
        halla_ref,
    )
    ref = halla_ref(circuito)
    base = Circuit(f"{circuito.name}-sin-diodos")
    for c in circuito.components:
        if c.ref.upper() not in modelos:
            base.add(c)
    try:
        inf = resolver_dc(base)
        traza.pasos.extend(inf.traza.pasos)
        tensiones = dict(inf.solucion.tensiones)
        corrientes = {c.ref.upper(): inf.solucion.corrientes[c.ref.upper()]
                      for c in circuito.components
                      if c.ref.upper() not in modelos}
    except Exception as exc:
        traza.anade("RESULT", "TRAMOS", "tensiones parciales",
                    despues=f"sin diodos no resuelve ({exc}): solo lo fijo",
                    motivo="los flotantes no se inventan")
        tensiones = {ref: Fraction(0)}
        corrientes = {}
        for c in circuito.components:
            if c.type.upper() == "V":
                p, m = c.pins["+"], c.pins["-"]
                if m == ref:
                    tensiones[p] = a_fraccion(c.value, c.ref)
    for r in modelos:
        corrientes[r] = Fraction(0)
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo="TRAMOS")


def _mapea(circuito: Circuit, modelos: dict[str, ModeloDiodo],
           estado: dict[str, str], inf, sustitutas: dict) -> SolucionDC:
    """Solución con refs originales: D lleva su A→K, el resto igual, y los
    artefactos del equivalente (sustitutas, nodos medios) no salen."""
    nets_orig = set(circuito.nets)
    tensiones = {k: v for k, v in inf.solucion.tensiones.items()
                 if k in nets_orig}
    corrientes = {}
    for c in circuito.components:
        r = c.ref.upper()
        if r in modelos:
            if estado[r] == "OFF":
                corrientes[r] = Fraction(0)
            elif estado[r] == "BRK":                     # i(A→K) = −i(K→A) < 0
                corrientes[r] = -inf.solucion.corrientes[sustitutas[r]]
            else:
                corrientes[r] = inf.solucion.corrientes[sustitutas[r]]
        elif r in inf.solucion.corrientes:
            # (2026-11-09) un T (dos corrientes) o un O no tienen una sola
            # corriente en la solución DC: no se inventa
            corrientes[r] = inf.solucion.corrientes[r]
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo="TRAMOS")


__all__ = ["ModeloDiodo", "ModeloInconsistente", "SolucionTramos",
           "solve_piecewise"]
