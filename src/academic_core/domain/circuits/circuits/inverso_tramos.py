# SPDX-License-Identifier: MIT
"""Problemas inversos con diodos y BJT a tramos (2026-12-09).

Dos entradas públicas:

* :func:`despeja_fuentes` (o :func:`despeja`): el valor de fuentes independientes
  **desconocidas** (V o I) o de resistencias desconocidas (desde el 2026-12-09) a partir de medidas del circuito (tensiones entre nodos, corrientes de R, fuentes y diodos).
  Es el problema «el circuito se ha probado en el laboratorio; determinar V1 y V2». Exacto:
  se enumeran todos los estados de diodos y BJT (como ``solve_piecewise_bjt``). En cada uno el
  circuito es lineal, así que cada medida es **afín** en las incógnitas. Con ``k`` incógnitas
  se resuelven ``k + 1`` circuitos (todas a 0, y cada una a 1 con las demás a 0), en
  ``Fraction``, y se plantea el sistema lineal de las medidas. Lo resuelve una eliminación
  gaussiana exacta:
    - rango menor que ``k``: el estado es **indeterminado** (las medidas no fijan las
      incógnitas) y se dice, no se elige una;
    - ecuaciones de sobra que no cuadran: el estado queda refutado.
  Con la solución de cada estado se resuelve el circuito **de nuevo**, con las fuentes ya
  puestas. Segundo camino: ``solve_piecewise_bjt``, o el MNA exacto si no hay nada no lineal.
  Se exige el mismo estado y que las medidas se reproduzcan. Se devuelven **todas** las
  soluciones consistentes.

* :func:`identifica_parametros`: parámetros desconocidos del modelo a tramos (``β``,
  ``V_BE,on``, ``V_CE,sat``…), valores de R o de fuentes, a partir de especificaciones de la
  característica de transferencia de un inversor (``VOH``, ``VOL``, ``VIL``, ``VIH``, ``NML``,
  ``NMH``, ``NM``, ``TW``, ``LS``). También admite relaciones entre ellas
  (``NMH = 4·NML``). Las especificaciones dependen de forma no lineal de los parámetros (por
  ejemplo, ``VIH`` lleva ``1/β``), así que se usa Newton:
    - el jacobiano es por diferencias, y cada evaluación es la característica exacta de
      ``caracteristica_bjt`` con ``niveles_logicos``;
    - después se intenta una fracción sencilla de cada parámetro (``limit_denominator`` hasta
      10⁹) que anule **exactamente** todos los residuos;
    - si ninguna lo hace, se devuelve la solución en coma flotante con su residuo exacto, y
      solo si es ≤ ``TOLERANCIA_IDENTIFICA``; si no, se rechaza (``ModeloInconsistente``).

Límites honestos:

* ``despeja_fuentes`` despeja fuentes independientes y resistencias (una R se sustituye por una
  fuente de corriente incógnita, así que el sistema sigue siendo lineal); no despeja parámetros de
  modelo y no admite MOS. Un valor que no es decimal finito (p. ej. 10/3) entra en el circuito redondeado a
  28 cifras (``Quantity`` es ``Decimal``): la comprobación final usa entonces una tolerancia
  de 1e-20.
* ``identifica_parametros`` da **una** solución, la que alcanza Newton desde el valor inicial
  (el que traen los modelos y el circuito). No prueba que sea la única: lo dice
  ``unicidad_probada = False``.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo, ModeloInconsistente, _nuevo_ref, _qty,
)
from academic_core.domain.circuits.circuits.tramos_bjt import (
    ModeloBJTTramos, estados_bjt, SolucionTramosBJT, _comprueba, _equivalente, _kcl, _tension, caracteristica_bjt, niveles_logicos, solve_piecewise_bjt,
)
from academic_core.domain.circuits.circuits.tramos import _estados_de

#: tolerancia de la comprobación final de ``despeja_fuentes`` cuando algún valor despejado
#: no es un decimal finito y entra redondeado a 28 cifras
TOLERANCIA_REDONDEO = Fraction(1, 10**20)
#: residuo máximo (V) que ``identifica_parametros`` acepta si no encuentra fracción exacta
TOLERANCIA_IDENTIFICA = Fraction(1, 10**9)
NIVELES = ("voh", "vol", "vil", "vih", "nml", "nmh", "nm", "tw", "ls")
CONSUMOS = ("consumo_entrada_alta", "consumo_entrada_baja")


# --------------------------------------------------------------------------- #
# Despeje de fuentes a partir de medidas
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Medida:
    """Una medida del enunciado: ``tension`` V(p)−V(n), o ``corriente`` de un elemento con la
    convención de ``SolucionTramosBJT.corriente`` (R: pin 1→2; fuente: +→− por dentro;
    diodo: A→K)."""

    tipo: str
    donde: tuple
    valor: Fraction

    @staticmethod
    def tension(p: str, n: str, valor) -> "Medida":
        return Medida("tension", (p, n), Fraction(valor))

    @staticmethod
    def corriente(ref: str, valor) -> "Medida":
        return Medida("corriente", (ref.upper(),), Fraction(valor))


@dataclass
class SolucionInversa:
    """Resultado de :func:`despeja_fuentes`."""

    #: fuente -> valor despejado (V o A, exacto) de la primera solución, en la convención del
    #: componente del motor (``parse_spice`` guarda una I con el signo opuesto al de la línea)
    valores: dict
    #: el circuito resuelto con esos valores (todas las lecturas: tensiones, potencias…)
    solucion: SolucionTramosBJT
    #: todas las soluciones consistentes: [(estados, valores)]; más de una = no única
    todas: tuple = ()
    #: estados en que las medidas no fijan las incógnitas (rango insuficiente)
    indeterminados: tuple = ()
    refutados: tuple = ()
    traza: Traza = field(default_factory=Traza)
    #: el circuito con los valores despejados (para seguir analizándolo)
    circuito: Circuit | None = None


def _valor_de(c: Component) -> Fraction:
    return Fraction(c.value.value)


def _con_valores(circuito: Circuit, valores: dict) -> Circuit:
    """El circuito con los componentes ``valores`` (ref -> Fraction, unidad base)."""
    nuevo = Circuit(circuito.name)
    for c in circuito.components:
        r = c.ref.upper()
        if r in valores:
            unidad = {"V": "V", "I": "A", "R": "ohm"}[c.type.upper()]
            nuevo.add(Component(c.ref, c.type, _qty(Fraction(valores[r]), unidad),
                                dict(c.pins), dict(c.parameters or {})))
        else:
            nuevo.add(c)
    nuevo.nets.update(circuito.nets)
    return nuevo


def _mide(m: Medida, t: dict, i: dict, equiv, sust, diodos) -> Fraction | None:
    if m.tipo == "tension":
        return _tension(t, equiv, m.donde[0], m.donde[1])
    r = m.donde[0]
    if r in diodos:
        return i.get(sust[r]["v"]) if r in sust else Fraction(0)
    return i.get(r)


def _sistema(filas: list, k: int):
    """Eliminación gaussiana exacta de ``[a_1..a_k | b]``: ``("unica", x)``,
    ``("indeterminado", rango)`` o ``("incompatible", None)``."""
    m = [list(f) for f in filas]
    piv_cols, fila = [], 0
    for col in range(k):
        p = next((r for r in range(fila, len(m)) if m[r][col] != 0), None)
        if p is None:
            continue
        m[fila], m[p] = m[p], m[fila]
        piv = m[fila][col]
        m[fila] = [x / piv for x in m[fila]]
        for r in range(len(m)):
            if r != fila and m[r][col] != 0:
                fac = m[r][col]
                m[r] = [a - fac * b for a, b in zip(m[r], m[fila])]
        piv_cols.append(col)
        fila += 1
    if any(all(x == 0 for x in f[:k]) and f[k] != 0 for f in m):
        return "incompatible", None
    if len(piv_cols) < k:
        return "indeterminado", len(piv_cols)
    x = [Fraction(0)] * k
    for r, col in enumerate(piv_cols):
        x[col] = m[r][k]
    return "unica", x


def _resuelve_lineal(circ: Circuit, diodos, bjts, est):
    equiv, sust = _equivalente(circ, diodos, bjts, est)
    inf = resolver_dc(equiv)
    _kcl(equiv, inf)
    t = {k: Fraction(v) for k, v in inf.solucion.tensiones.items()}
    i = {k: Fraction(v) for k, v in inf.solucion.corrientes.items()}
    return equiv, sust, t, i


def _clasifica_inverso(circuito: Circuit, modelos: dict):
    comps = {c.ref.upper(): c for c in circuito.components}
    diodos, bjts = {}, {}
    for r, mod in modelos.items():
        ru = r.upper()
        c = comps.get(ru)
        if c is None:
            raise EntradaInvalida(f"no hay ningún {r} en {circuito.name}")
        if isinstance(mod, ModeloDiodo) and c.type.upper() == "D":
            diodos[ru] = mod
        elif isinstance(mod, ModeloBJTTramos) and c.type.upper() == "Q":
            bjts[ru] = mod
        else:
            raise EntradaInvalida(f"{r}: modelo {type(mod).__name__} no corresponde a un {c.type}")
    sin = [c.ref for c in circuito.components
           if c.type.upper() in ("D", "Q", "M", "J") and c.ref.upper() not in modelos]
    if sin:
        raise EntradaInvalida("elementos no lineales sin modelo a tramos: " + ", ".join(sin)
                              + " (MOS y JFET no se admiten en el despeje)")
    return diodos, bjts


def _solucion_lineal(circ: Circuit) -> SolucionTramosBJT:
    """Lecturas de un circuito sin nada no lineal (MNA exacto) con la forma de
    ``SolucionTramosBJT`` (sin estados)."""
    equiv, sust, t, i = _resuelve_lineal(circ, {}, {}, {})
    pines = {c.ref.upper(): dict(c.pins) for c in circ.components}
    corr = {c.ref.upper(): i[c.ref.upper()] for c in circ.components
            if c.type.upper() in ("R", "V", "I") and c.ref.upper() in i}
    vals = {c.ref.upper(): _valor_de(c) for c in circ.components
            if c.type.upper() == "V" and c.value is not None}
    return SolucionTramosBJT(estados={}, tensiones=t, corrientes=corr, pines=pines, valores_v=vals)


def _medida_en_solucion(m: Medida, sol: SolucionTramosBJT) -> Fraction:
    if m.tipo == "tension":
        return sol.v(m.donde[0]) - sol.v(m.donde[1])
    return sol.corriente(m.donde[0])


def despeja_fuentes(circuito: Circuit, modelos: dict, incognitas, medidas,
                    traza: Traza | None = None) -> SolucionInversa:
    """Despeja el valor de las ``incognitas`` (refs de fuentes V o I, o de resistencias R) para
    que el circuito reproduzca ``medidas`` (lista de :class:`Medida`). ``modelos``: los
    modelos a tramos de diodos y BJT (vacío si el circuito es lineal).

    Una R desconocida se sustituye por una fuente de corriente de valor desconocido (su propia
    corriente): el sistema sigue siendo lineal en las incógnitas. Resuelto, ``R = V/I`` en sus
    bornes. Si ``I = 0`` el estado queda indeterminado (las medidas no fijan R), y si ``R ≤ 0``
    el estado se refuta."""
    traza = Traza() if traza is None else traza
    comps = {c.ref.upper(): c for c in circuito.components}
    incs = [r.upper() for r in incognitas]
    if not incs:
        raise EntradaInvalida("sin incógnitas no hay nada que despejar")
    if len(set(incs)) != len(incs):
        raise EntradaInvalida("incógnita repetida")
    for r in incs:
        c = comps.get(r)
        if c is None or c.type.upper() not in ("V", "I", "R"):
            raise EntradaInvalida(f"{r}: solo se despejan fuentes independientes V o I y resistencias")
    medidas = list(medidas)
    if len(medidas) < len(incs):
        raise EntradaInvalida(f"{len(medidas)} medidas para {len(incs)} incógnitas: faltan datos")
    for m in medidas:
        if m.tipo not in ("tension", "corriente"):
            raise EntradaInvalida(f"medida de tipo {m.tipo!r}: son tension o corriente")
        if m.tipo == "corriente" and m.donde[0] not in comps:
            raise EntradaInvalida(f"no hay ningún {m.donde[0]} en {circuito.name}")
    diodos, bjts = _clasifica_inverso(circuito, modelos)
    refs = sorted(diodos) + sorted(bjts)
    listas = [_estados_de(diodos[r]) if r in diodos else estados_bjt(bjts[r]) for r in refs]
    k = len(incs)
    # cada R incógnita se sustituye por una fuente de corriente (+ en el pin 1): su corriente
    # +→− por dentro es la de la R del pin 1 al 2
    usados = set(comps)
    sust_r = {}
    trabajo = Circuit(circuito.name)
    for c in circuito.components:
        r = c.ref.upper()
        if r in incs and c.type.upper() == "R":
            nuevo = _nuevo_ref(usados, "I")
            usados.add(nuevo.upper())
            sust_r[r] = nuevo.upper()
            trabajo.add(Component(nuevo, "I", _qty(Fraction(0), "A"),
                                  {"+": c.pins["1"], "-": c.pins["2"]}))
        else:
            trabajo.add(c)
    trabajo.nets.update(circuito.nets)
    lin = [sust_r.get(r, r) for r in incs]
    medidas_t = [Medida(m.tipo, (sust_r[m.donde[0]],), m.valor)
                 if m.tipo == "corriente" and m.donde[0] in sust_r else m for m in medidas]
    base = _con_valores(trabajo, {r: 0 for r in lin})
    unos = [_con_valores(trabajo, {s: (1 if s == r else 0) for s in lin}) for r in lin]
    traza.anade("CLASSIFY", "INVERSO", f"{k} incógnita(s) ({', '.join(incs)}) y "
                f"{len(medidas)} medida(s); {len(refs)} elemento(s) a tramos",
                motivo="en cada estado el circuito es lineal: medidas afines en las incógnitas")
    validas, indeterminados, refutados = [], [], []
    for ts in itertools.product(*listas):
        est = dict(zip(refs, ts))
        texto = ", ".join(f"{r}={e}" for r, e in est.items()) or "lineal"
        try:
            sols = [_resuelve_lineal(c, diodos, bjts, est) for c in [base] + unos]
        except Exception as exc:
            refutados.append((dict(est), f"el equivalente no resuelve ({exc})"))
            continue
        filas, ok = [], True
        for m in medidas_t:
            vals = [_mide(m, t, i, eq, su, diodos) for (eq, su, t, i) in sols]
            if any(v is None for v in vals):
                ok = False
                break
            m0 = vals[0]
            filas.append([v - m0 for v in vals[1:]] + [m.valor - m0])
        if not ok:
            refutados.append((dict(est), "una medida no se puede leer en el equivalente"))
            continue
        tipo, x = _sistema(filas, k)
        if tipo == "incompatible":
            refutados.append((dict(est), "las medidas son incompatibles en este estado"))
            continue
        if tipo == "indeterminado":
            indeterminados.append((dict(est), f"rango {x} < {k}: las medidas no fijan las incógnitas"))
            traza.anade("CHECK_ASSUMPTION", "INVERSO", "estado " + texto,
                        despues=f"INDETERMINADO (rango {x} < {k})",
                        motivo="no se elige una solución entre infinitas")
            continue
        circ = _con_valores(trabajo, dict(zip(lin, x)))
        exacto = all(_pot25(v.denominator) == v.denominator for v in x)
        tol = Fraction(0) if exacto else TOLERANCIA_REDONDEO
        valores = {r: v for r, v in zip(incs, x) if r not in sust_r}
        try:
            equiv, sust, t, i = _resuelve_lineal(circ, diodos, bjts, est)
            ok, motivo = _comprueba(circuito, diodos, bjts, est, equiv, sust, t, i, tol)
            for r, fuente in sust_r.items():
                v = _tension(t, equiv, comps[r].pins["1"], comps[r].pins["2"])
                ir = i.get(fuente)
                if v is None or ir is None or ir == 0:
                    ok, motivo = None, f"{r}: corriente nula, las medidas no fijan R"
                    break
                if v / ir <= 0:
                    ok, motivo = False, f"{r} = {v / ir} no es positiva"
                    break
                valores[r] = v / ir
        except Exception as exc:
            ok, motivo = False, f"el circuito con las fuentes despejadas no resuelve ({exc})"
        if ok is None:
            indeterminados.append((dict(est), motivo))
            continue
        if ok:
            valores = {r: valores[r] for r in incs}
        if not all(_pot25(v.denominator) == v.denominator for v in valores.values()):
            tol = TOLERANCIA_REDONDEO
        traza.anade("CHECK_ASSUMPTION", "INVERSO", "estado " + texto,
                    despues=("CONFIRMADA: " if ok else f"REFUTADA: {motivo}; ")
                    + ", ".join(f"{r} = {v}" for r, v in valores.items()),
                    motivo="incógnitas del sistema lineal y condiciones del estado con ellas")
        if ok:
            validas.append((dict(est), valores, tol))
        else:
            refutados.append((dict(est), motivo))
    if not validas:
        extra = f"; {len(indeterminados)} estado(s) indeterminado(s)" if indeterminados else ""
        raise ModeloInconsistente("ningún estado reproduce las medidas" + extra,
                                  tuple(refutados) + tuple(indeterminados))
    if indeterminados:
        traza.anade("ASSUME", "INVERSO", f"{len(indeterminados)} estado(s) indeterminado(s)",
                    motivo="en ellos podría haber más soluciones: se avisa")
    est, valores, tol = validas[0]
    circ = _con_valores(circuito, valores)
    # segundo camino: el circuito con las fuentes despejadas se resuelve de nuevo
    sol = solve_piecewise_bjt(circ, modelos) if refs else _solucion_lineal(circ)
    if refs and sol.estados != est:
        raise ModeloInconsistente(f"el circuito con las fuentes despejadas da el estado "
                                  f"{sol.estados}, no {est}", ())
    for m in medidas:
        d = abs(_medida_en_solucion(m, sol) - m.valor)
        if d > tol:
            raise ModeloInconsistente(f"la medida {m} no se reproduce (diferencia {d})", ())
    traza.anade("VERIFY", "INVERSO", "el circuito con las fuentes despejadas reproduce las medidas",
                motivo="se resuelve de nuevo desde cero"
                + (" con la enumeración de estados" if refs else " con el MNA exacto"))
    return SolucionInversa(valores=valores, solucion=sol,
                           todas=tuple((e, v) for e, v, _t in validas),
                           indeterminados=tuple(indeterminados), refutados=tuple(refutados),
                           traza=traza, circuito=circ)


def _pot25(d: int) -> int:
    """La parte de ``d`` hecha de 2 y 5 (si es todo ``d``, la fracción es decimal finita)."""
    p = 1
    for f in (2, 5):
        while d % f == 0:
            d //= f
            p *= f
    return p


# --------------------------------------------------------------------------- #
# Identificación de parámetros a partir de la característica de un inversor
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Incognita:
    """Un parámetro desconocido: un campo del modelo a tramos de ``ref`` (``beta``,
    ``vbe_on``, ``vce_sat``, ``vbe_sat``, ``vbc_on``; en un diodo ``vgamma``, ``rs``) o, si
    ``ref`` no tiene modelo, el valor (``"valor"``) de una R, V o I del circuito. El valor
    inicial de Newton es el que trae el modelo o el circuito."""

    ref: str
    campo: str = "valor"
    #: otras R que conservan su cociente con ``ref`` (p. ej. ``RBB/RC = 5``: al cambiar RC,
    #: RBB cambia en la misma proporción). Solo con ``campo = "valor"`` de una R.
    proporcionales: tuple = ()


@dataclass(frozen=True)
class Objetivo:
    """Una especificación: ``a = valor`` o, con ``b``, ``a = factor·b``. ``a`` y ``b`` son
    nombres de nivel lógico (voh, vol, vil, vih, nml, nmh, nm, tw, ls) o de consumo estático
    (``consumo_entrada_alta``, ``consumo_entrada_baja``: potencia que entrega la alimentación con
    la entrada a VOH o a VOL; necesitan ``alimentacion`` en :func:`identifica_parametros`)."""

    a: str
    valor: Fraction | None = None
    b: str | None = None
    factor: Fraction = Fraction(1)

    @staticmethod
    def igual(a: str, valor) -> "Objetivo":
        return Objetivo(a.lower(), Fraction(valor))

    @staticmethod
    def relacion(a: str, b: str, factor) -> "Objetivo":
        return Objetivo(a.lower(), None, b.lower(), Fraction(factor))


@dataclass
class Identificacion:
    """Resultado de :func:`identifica_parametros`."""

    valores: dict              # (ref, campo) -> Fraction
    modelos: dict              # los modelos con los parámetros identificados
    circuito: Circuit          # el circuito con los valores identificados
    caracteristica: object     # CaracteristicaBJT con los valores identificados
    niveles: object            # NivelesLogicos con los valores identificados
    exacto: bool               # True: los residuos son exactamente 0
    residuo: Fraction          # máximo |residuo| (V) con los valores devueltos
    iteraciones: int
    unicidad_probada: bool = False
    unicidad_local: bool = False
    det_jacobiano: Fraction | None = None
    traza: Traza = field(default_factory=Traza)


_CAMPOS_BJT = ("beta", "vbe_on", "vce_sat", "vbe_sat", "vbc_on")
_CAMPOS_DIODO = ("vgamma", "rs")


def _aplica(circuito, modelos, incs, p, prop=None):
    mods = dict(modelos)
    comp_vals = {}
    comps = {c.ref.upper(): c for c in circuito.components}
    for (ref, campo), v in zip(incs, p):
        if ref in mods:
            mods[ref] = replace(mods[ref], **{campo: Fraction(v)})
        else:
            comp_vals[ref] = Fraction(v)
            for otra in (prop or {}).get(ref, ()):
                # conserva el cociente otra/ref del circuito dado
                comp_vals[otra] = _valor_de(comps[otra]) * Fraction(v) / _valor_de(comps[ref])
    circ = _con_valores(circuito, comp_vals) if comp_vals else circuito
    return circ, mods


def _dec(x: float) -> Fraction:
    """Un float como decimal finito de 15 cifras: así entra exacto en el circuito
    (``Quantity`` es ``Decimal`` a 28 cifras) y coincide con el modelo."""
    return Fraction(f"{x:.15g}")


def _residuos(circuito, modelos, incs, objs, p, fuente, salida, desde, hasta,
              alimentacion=None, prop=None):
    from academic_core.domain.circuits.circuits.tramos_bjt import consumo_estatico
    circ, mods = _aplica(circuito, modelos, incs, p, prop)
    car = caracteristica_bjt(circ, mods, fuente, salida, desde, hasta)
    niv = niveles_logicos(car)
    cons = None
    if any(n in CONSUMOS for o in objs for n in (o.a, o.b)):
        cons = consumo_estatico(circ, mods, alimentacion, fuente, niv)

    def val(nombre):
        if nombre == "consumo_entrada_alta":
            return cons.entrada_alta
        if nombre == "consumo_entrada_baja":
            return cons.entrada_baja
        return getattr(niv, nombre)
    r = []
    for o in objs:
        r.append(val(o.a) - (o.valor if o.b is None else o.factor * val(o.b)))
    return r, circ, mods, car, niv


def identifica_parametros(circuito: Circuit, modelos: dict, fuente: str, salida: str,
                          desde, hasta, incognitas, objetivos, max_iter: int = 60,
                          alimentacion: str | None = None,
                          traza: Traza | None = None) -> Identificacion:
    """Parámetros ``incognitas`` (:class:`Incognita`) tales que la característica
    ``V(salida)`` frente a ``fuente`` en ``[desde, hasta]`` cumple ``objetivos``
    (:class:`Objetivo`). Tantos objetivos como incógnitas. ``alimentacion``: la fuente cuya
    potencia es el consumo estático (solo si algún objetivo es de consumo)."""
    traza = Traza() if traza is None else traza
    mods_u = {r.upper(): m for r, m in modelos.items()}
    comps = {c.ref.upper(): c for c in circuito.components}
    incs, p0, prop = [], [], {}
    for inc in incognitas:
        ref = inc.ref.upper()
        if ref in mods_u:
            mod = mods_u[ref]
            permitidos = _CAMPOS_BJT if isinstance(mod, ModeloBJTTramos) else _CAMPOS_DIODO
            if inc.campo not in permitidos:
                raise EntradaInvalida(f"{ref}: campo {inc.campo!r}; se admiten {permitidos}")
            ini = getattr(mod, inc.campo)
            if ini is None:
                ini = mod.vbe_s if inc.campo == "vbe_sat" else mod.vbc_umbral
        else:
            c = comps.get(ref)
            if c is None or c.type.upper() not in ("R", "V", "I") or inc.campo != "valor":
                raise EntradaInvalida(f"{ref}: incógnita no admitida (campo de un modelo a "
                                      "tramos, o el valor de una R, V o I)")
            if c.ref.upper() == fuente.upper():
                raise EntradaInvalida(f"{ref} es la fuente barrida: no puede ser incógnita")
            ini = _valor_de(c)
        if inc.proporcionales:
            if ref in mods_u or comps[ref].type.upper() != "R":
                raise EntradaInvalida(f"{ref}: solo una R arrastra a otras en proporción")
            for o in inc.proporcionales:
                co = comps.get(o.upper())
                if co is None or co.type.upper() != "R":
                    raise EntradaInvalida(f"{o}: lo proporcional a {ref} debe ser una R del circuito")
            prop[ref] = tuple(o.upper() for o in inc.proporcionales)
        incs.append((ref, inc.campo))
        p0.append(float(ini))
    if len(set(incs)) != len(incs):
        raise EntradaInvalida("incógnita repetida")
    objs = list(objetivos)
    for o in objs:
        for n in (o.a, o.b):
            if n is not None and n not in NIVELES + CONSUMOS:
                raise EntradaInvalida(f"especificación {n!r}: son {', '.join(NIVELES + CONSUMOS)}")
            if n in CONSUMOS and alimentacion is None:
                raise EntradaInvalida(f"{n} necesita la fuente de alimentación (alimentacion=…)")
    if len(objs) != len(incs) or not incs:
        raise EntradaInvalida(f"{len(objs)} especificaciones para {len(incs)} incógnitas: "
                              "deben ser tantas como incógnitas (y al menos una)")
    k = len(incs)

    def f(p):
        try:
            r = _residuos(circuito, mods_u, incs, objs, [_dec(x) for x in p],
                          fuente, salida, desde, hasta, alimentacion, prop)[0]
        except (EntradaInvalida, ModeloInconsistente, ValueError, ZeroDivisionError, KeyError,
                StopIteration):
            return None
        return [float(x) for x in r]

    p = list(p0)
    r = f(p)
    if r is None:
        raise EntradaInvalida("con los valores iniciales la característica no se puede evaluar "
                              "(o no es la de un inversor): da otros valores iniciales")
    it = 0
    for it in range(1, max_iter + 1):
        norma = max(abs(x) for x in r)
        if norma < 1e-13:
            break
        jac = [[0.0] * k for _ in range(k)]
        for j in range(k):
            h = 1e-7 * max(1.0, abs(p[j]))
            q = list(p)
            q[j] += h
            rq = f(q)
            if rq is None:
                q[j] = p[j] - h
                rq = f(q)
                h = -h
            if rq is None:
                raise ModeloInconsistente(f"jacobiano no evaluable en {p}", ())
            for i in range(k):
                jac[i][j] = (rq[i] - r[i]) / h
        tipo, d = _sistema([[Fraction(x) for x in fila] + [Fraction(-ri)]
                            for fila, ri in zip(jac, r)], k)
        if tipo != "unica":
            raise ModeloInconsistente(f"jacobiano singular en {p}: las especificaciones no "
                                      "fijan las incógnitas (o no dependen de ellas)", ())
        paso = 1.0
        while paso > 1e-9:
            q = [pi + paso * float(di) for pi, di in zip(p, d)]
            rq = f(q)
            if rq is not None and max(abs(x) for x in rq) < norma:
                p, r = q, rq
                break
            paso /= 2
        else:
            raise ModeloInconsistente(f"Newton se estanca en {p} (residuo {norma:g})", ())
    traza.anade("SOLVE", "INVERSO", f"Newton: {it} iteraciones",
                despues=", ".join(f"{a}.{b} ≈ {v:.12g}" for (a, b), v in zip(incs, p)),
                motivo="especificaciones no lineales en los parámetros (VIH lleva 1/β)")
    # búsqueda de una fracción sencilla que anule exactamente los residuos
    elegido, exacto = None, False
    for den in (10, 100, 1000, 10**4, 10**5, 10**6, 10**7, 10**8, 10**9):
        cand = [Fraction(x).limit_denominator(den) for x in p]
        if any(_pot25(c.denominator) != c.denominator for c in cand):
            continue   # no entra exacto en el circuito (Quantity es Decimal)
        try:
            rr = _residuos(circuito, mods_u, incs, objs, cand, fuente, salida, desde, hasta,
                           alimentacion, prop)
        except (EntradaInvalida, ModeloInconsistente, ValueError, ZeroDivisionError, KeyError,
                StopIteration):
            continue
        if all(x == 0 for x in rr[0]):
            elegido, exacto = (cand, rr), True
            break
    if elegido is None:
        cand = [_dec(x) for x in p]
        elegido = (cand, _residuos(circuito, mods_u, incs, objs, cand, fuente, salida, desde, hasta,
                                   alimentacion, prop))
    cand, (rr, circ, mods, car, niv) = elegido
    residuo = max(abs(x) for x in rr)
    if residuo > TOLERANCIA_IDENTIFICA:
        raise ModeloInconsistente(f"Newton no alcanza las especificaciones (residuo {residuo})", ())
    traza.anade("VERIFY", "INVERSO",
                "residuos exactos con los parámetros " + ("racionales" if exacto else "en coma flotante"),
                despues=f"máx |residuo| = {residuo}",
                motivo="se recalcula la característica exacta con los valores devueltos")
    # Certificado de unicidad local por el teorema de la función implícita: det(J(cand)) ≠ 0
    det_jac: Fraction | None = None
    unicidad_loc = False
    try:
        p_fin = [float(x) for x in cand]
        r_fin = f(p_fin)
        if r_fin is not None:
            j_fin = [[Fraction(0)] * k for _ in range(k)]
            ok_j = True
            for j in range(k):
                h = 1e-7 * max(1.0, abs(p_fin[j]))
                q_p, q_m = list(p_fin), list(p_fin)
                q_p[j] += h
                q_m[j] -= h
                rp, rm = f(q_p), f(q_m)
                if rp is not None and rm is not None:
                    for i in range(k):
                        j_fin[i][j] = Fraction((rp[i] - rm[i]) / (2.0 * h))
                elif rp is not None:
                    for i in range(k):
                        j_fin[i][j] = Fraction((rp[i] - r_fin[i]) / h)
                else:
                    ok_j = False
                    break
            if ok_j:
                # Determinante exacto en Fraction por eliminación gaussiana con pivoteo
                mat = [list(fila) for fila in j_fin]
                det_v = Fraction(1)
                for col in range(k):
                    piv = next((r_i for r_i in range(col, k) if mat[r_i][col] != 0), None)
                    if piv is None:
                        det_v = Fraction(0)
                        break
                    if piv != col:
                        mat[col], mat[piv] = mat[piv], mat[col]
                        det_v = -det_v
                    det_v *= mat[col][col]
                    for r_i in range(col + 1, k):
                        fac = mat[r_i][col] / mat[col][col]
                        for c_i in range(col, k):
                            mat[r_i][c_i] -= fac * mat[col][c_i]
                det_jac = det_v
                unicidad_loc = abs(det_v) > Fraction(1, 10**18)
                traza.anade(
                    "VERIFY", "INVERSO",
                    "certificado de unicidad local por Jacobiano (teorema de la función implícita)",
                    despues=f"det(J) = {float(det_v):.6g} → unicidad local {'certificada' if unicidad_loc else 'no probada'}",
                    motivo="un Jacobiano invertible en la solución garantiza aislamiento local (no unicidad global)",
                )
    except Exception:  # noqa: BLE001
        pass
    return Identificacion(valores=dict(zip(incs, cand)), modelos=mods, circuito=circ,
                          caracteristica=car, niveles=niv, exacto=exacto, residuo=residuo,
                          iteraciones=it, unicidad_local=unicidad_loc, det_jacobiano=det_jac,
                          traza=traza)


#: nombre general: despeja fuentes y resistencias
despeja = despeja_fuentes

__all__ = ["Medida", "SolucionInversa", "despeja_fuentes", "despeja", "Incognita", "Objetivo",
           "Identificacion", "identifica_parametros", "NIVELES", "CONSUMOS", "TOLERANCIA_REDONDEO",
           "TOLERANCIA_IDENTIFICA"]
