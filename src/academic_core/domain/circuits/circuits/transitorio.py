# SPDX-License-Identifier: MIT
"""CI-2 ola 1 (§4.7): transitorios de primer orden con conmutación.

Un solo almacenador (C o L) tras la reducción: N condensadores o N bobinas
en serie o en paralelo (anidados, sin tope de N) se reducen antes a un
equivalente (`reduccion_almacenadores.py`), cuya impedancia se contrasta con
la del grupo **original** en el MNA de alterna. Lo que no se reduce a uno
(un C y un L, dos C separados por una resistencia), y el grupo que cambia
entre tramos, es orden ≥ 2: `solve_transitorio` lo pasa a
`transitorio_orden_n` (Laplace por tramos con el vector de estado completo).
Con fuentes `sine`/`step`/`pulse` (2026-11-07), `solve_transitorio` pasa a
`transitorio_ondas` (a trozos, N almacenadores, varios tramos); `solve_con_diodos`
también, y con un Zener o más de un almacenador va al camino general. Cada tramo temporal trae su circuito:
la conmutación es un cambio de circuito, no un componente nuevo (el
interruptor como elemento llega con el editor, CI-4).

Por tramo: Rth vista por el almacenador (Thevenin certificado), τ, x(0+)
por continuidad o régimen previo, x(∞) por DC sellado de CI-1, fórmula de
tres constantes y verificación contra el transitorio numérico
(`solve_transient`) en puntos. Todo exacto salvo la exponencial, que va en
Decimal de 50 dígitos como el canónico `rc_escalon`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.metodo_comun import (
    a_fraccion,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.reduccion_almacenadores import (
    CLAVE_VALOR_EXACTO, reduce_almacenadores, verifica_grupo,
)
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.thevenin import (
    TheveninPort, analyze_thevenin,
)
from academic_core.domain.circuits.thevenin.result import EquivalentStatus

#: avisos que no paran (se registran en la traza)
AVISO_RTH_NEGATIVA = "Rth negativa (solo posible con dependientes)"


@dataclass(frozen=True)
class Tramo:
    """Un intervalo temporal con su topología."""

    circuito: Circuit
    t_ini: Fraction  # s, exacto
    t_fin: Fraction | None  # s, exacto; None = hasta el infinito

    def __post_init__(self):
        if self.t_ini < 0:
            raise EntradaInvalida("el tramo empieza en t < 0")
        if self.t_fin is not None and self.t_fin <= self.t_ini:
            raise EntradaInvalida("el tramo acaba antes de empezar")


@dataclass(frozen=True)
class EstadoInicial:
    """De dónde sale x(t0+): valor dado o permanente previo."""

    kind: str  # "valor" | "permanente" | "valores"
    valor: Fraction = Fraction(0)
    circuito_previo: Circuit | None = None
    #: solo "valores": ref → v_C(0⁻) o i_L(0⁻) de **cada** almacenador (orden N)
    valores: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.kind not in ("valor", "permanente", "valores"):
            raise EntradaInvalida(f"estado inicial {self.kind!r}")
        if self.kind == "valores" and not self.valores:
            raise EntradaInvalida("estado 'valores' sin valores")
        if self.kind == "permanente" and self.circuito_previo is None:
            raise EntradaInvalida("permanente previo sin circuito previo")


@dataclass
class TramoResuelto:
    t_ini: Fraction | Decimal
    t_fin: Fraction | Decimal | None
    rth: Fraction | None     # None en orden N (no hay una Rth que mire)
    tau: Fraction | None     # None en orden N (hay N polos, no una τ)
    x0: Decimal      # transitorio exacto salvo la exponencial: 50 dígitos
    xinf: Fraction | None    # None si no tiende a un valor (oscila o diverge)
    formula: str
    estados: dict = field(default_factory=dict)  # diodos en el subtramo
    #: orden N: los sumandos de x(t − t_ini) (laplace.Termino o numéricos)
    terminos: tuple = ()
    #: False si los sumandos vienen de Aberth (50 cifras, no exactos)
    exacto: bool = True
    #: orden N: el estado de todos los almacenadores al empezar el tramo
    iniciales: dict = field(default_factory=dict)


def _D(x) -> Decimal:
    """Tiempo a Decimal exacto (Fraction, Decimal o int; nunca float)."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, int):
        return Decimal(x)
    return Decimal(x.numerator) / Decimal(x.denominator)


@dataclass
class SolucionTransitorio:
    elemento: str    # "C1" / "L1"
    tipo: str        # "C" | "L"
    unidad_x: str    # "V" | "A"
    tramos: list = field(default_factory=list)
    #: si se redujeron almacenadores: el grupo («C1 ∥ C2 + C3»); None si no
    reduccion: str | None = None
    #: False si x(t) es la del equivalente y no la del elemento pedido
    #: (C en serie, L en paralelo: el reparto exige condiciones individuales)
    x_es_de_ref: bool = True
    #: almacenadores del problema: 1 = tres constantes; > 1 = por Laplace
    almacenadores: int = 1
    #: False si en alguna frontera varios estados de los diodos valían y daban
    #: respuestas distintas (séptima ronda: se sigue con el de menos cambios)
    continuacion_unica: bool = True

    @property
    def exacto(self) -> bool:
        """False si algún tramo se antitransformó por la vía numérica."""
        return all(tr.exacto for tr in self.tramos)

    def amplitud(self, tramo: int) -> Fraction:
        """2026-11-29: x∞ − x(t_ini⁺) del tramo ``tramo`` (primer orden)."""
        tr = self.tramos[tramo]
        if tr.xinf is None:
            raise EntradaInvalida("el tramo no tiende a un valor final")
        return tr.xinf - Fraction(tr.x0)

    def tension(self, circuito: Circuit, tramo: int, nodo: str, en: str = "inicio",
                modelos: dict | None = None) -> Fraction:
        """La tensión de ``nodo`` (ver :meth:`sonda`)."""
        return Fraction(self.sonda(circuito, tramo, en, modelos).tensiones.get(nodo, 0))

    def corriente(self, circuito: Circuit, tramo: int, ref: str, en: str = "inicio") -> Fraction:
        """La corriente del elemento ``ref`` (del pin 1 al 2; ver :meth:`sonda`)."""
        return Fraction(self.sonda(circuito, tramo, en).corrientes[ref])

    def sonda(self, circuito: Circuit, tramo: int, en: str = "inicio", modelos: dict | None = None):
        """2026-11-29: la solución del circuito del tramo ``tramo`` (``circuito``) en ``t_ini⁺``
        (``en="inicio"``) o en régimen (``"inf"``): el almacenador se sustituye por una fuente con su
        estado (C → V = v_C, L → I = i_L) y se resuelve el circuito resistivo exacto. Con diodos,
        ``modelos`` (``ref → ModeloDiodo``) y el estado del tramo (``tramo.estados``): ON → su
        modelo (V_γ y R_s), OFF → abierto; sin ``modelos`` un diodo se rehúsa."""
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        from academic_core.domain.circuits.units import Quantity, parse_unit
        tr = self.tramos[tramo]
        if en == "inicio":
            x = Fraction(tr.x0)
        elif en == "inf":
            if tr.xinf is None:
                raise EntradaInvalida("el tramo no tiende a un valor final")
            x = tr.xinf
        else:
            raise EntradaInvalida(f"en = {en!r}: «inicio» o «inf»")
        objetivo = next((c for c in circuito.components if c.ref == self.elemento), None)
        if objetivo is None:
            raise EntradaInvalida(f"{self.elemento} no está en el circuito del tramo")
        usados = {c.ref.upper() for c in circuito.components}

        def libre(letra: str) -> str:
            k_ = 700
            while f"{letra}{k_}" in usados:
                k_ += 1
            usados.add(f"{letra}{k_}")
            return f"{letra}{k_}"
        c2 = Circuit(f"{circuito.name}·sonda")
        for c in circuito.components:
            if c.ref == self.elemento:
                continue
            if c.type.upper() == "D":
                est = (tr.estados or {}).get(c.ref)
                md = (modelos or {}).get(c.ref)
                if est is None or md is None:
                    raise EntradaInvalida(f"{c.ref}: para sondear un tramo con diodos da sus modelos")
                if est == "OFF":
                    continue
                vg = md.vgamma if md.kind != "IDEAL" else Fraction(0)
                a, k_ = c.pins["A"], c.pins["K"]
                if md.kind == "VGAMMA_RS" and md.rs:
                    mid = f"{c.ref}_rs"
                    c2.add(Component(libre("R"), "R", Quantity(Decimal(md.rs.numerator) / Decimal(md.rs.denominator),
                                                            parse_unit("ohm")), {"1": mid, "2": k_}))
                    k_ = mid
                c2.add(Component(libre("V"), "V", Quantity(Decimal(vg.numerator) / Decimal(vg.denominator),
                                                        parse_unit("V")), {"+": a, "-": k_}))
                continue
            c2.add(c)
        d = Decimal(x.numerator) / Decimal(x.denominator)
        if self.tipo == "C":
            c2.add(Component(libre("V"), "V", Quantity(d, parse_unit("V")),
                             {"+": objetivo.pins["1"], "-": objetivo.pins["2"]}))
        else:                                    # i_L del pin 1 al 2: entra al circuito por el pin 2
            c2.add(Component(libre("I"), "I", Quantity(d, parse_unit("A")),
                             {"+": objetivo.pins["2"], "-": objetivo.pins["1"]}))
        return resolver_dc(c2).solucion

    def dual(self, tramo: int, en: str = "inicio") -> Fraction:
        """2026-11-29: la magnitud **dual** del almacenador en un extremo del tramo ``tramo``
        (0, 1…): i_C = (x∞ − x)/R_th para un condensador, v_L = R_th·(x∞ − x) para una bobina,
        con ``en`` = ``"inicio"`` (t_ini⁺, x = x0) o ``"fin"`` (t_fin⁻, x = x(t_fin)). Solo tramos
        de primer orden (con R_th); el resto, ``EntradaInvalida``. Exacta salvo la exponencial
        de ``"fin"`` (50 cifras)."""
        tr = self.tramos[tramo]
        if tr.rth is None or tr.xinf is None:
            raise EntradaInvalida("la magnitud dual solo está definida en tramos de primer orden")
        if en == "inicio":
            x = Fraction(tr.x0)
        elif en == "fin":
            if tr.t_fin is None:
                raise EntradaInvalida("el último tramo no tiene fin")
            x = Fraction(self.evalua(tr.t_fin))
        else:
            raise EntradaInvalida(f"en = {en!r}: «inicio» o «fin»")
        if self.tipo == "C":
            return (tr.xinf - x) / tr.rth
        return tr.rth * (tr.xinf - x)

    def evalua(self, t) -> Decimal:
        """x(t) en el tramo que toca (Decimal 50 dígitos si hay subida)."""
        from academic_core.domain.circuits.circuits.contrato import (
            con_precision,
        )
        if isinstance(t, float):
            raise EntradaInvalida(
                f"t llegó como float ({t!r}); el dominio calcula exacto")
        # a 50 cifras también la conversión: un t como 1/6000 no es decimal
        # exacto y con la precisión ambiente (28) perdía 22 cifras
        with con_precision():
            td = _D(t)
        for tr in self.tramos:
            with con_precision():
                ini = _D(tr.t_ini)
                fin = None if tr.t_fin is None else _D(tr.t_fin)
            if td >= ini and (fin is None or td <= fin):
                if tr.tau is None:  # orden N: suma de los sumandos de Laplace
                    with con_precision():
                        return sum((term.evalua(td - ini) for term in tr.terminos),
                                   Decimal(0))
                xinf = Decimal(tr.xinf.numerator) / Decimal(
                    tr.xinf.denominator)
                if tr.x0 == xinf:
                    return xinf  # clavado: la exponencial no cuenta
                if td == ini:
                    return tr.x0
                with con_precision():
                    dt = (td - ini) if td >= ini else Decimal(0)
                    tau = Decimal(tr.tau.numerator) / Decimal(tr.tau.denominator)
                    xinf = Decimal(tr.xinf.numerator) / Decimal(
                        tr.xinf.denominator)
                    exp = (-dt / tau).exp()
                    return xinf + (tr.x0 - xinf) * exp
        raise EntradaInvalida(f"t = {t} fuera de los tramos")


def _redes_elemento(circuito: Circuit, ref: str):
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            t = c.type.upper()
            if t in ("C", "L"):
                exacto = (c.metadata or {}).get(CLAVE_VALOR_EXACTO)
                valor = (Fraction(exacto) if exacto is not None
                         else a_fraccion(c.value, c.ref))
                return t, [c.pins["1"], c.pins["2"]], valor
            raise EntradaInvalida(f"{ref} no es C ni L (es {t})")
    raise EntradaInvalida(f"no hay ningún {ref} en {circuito.name}")


class OrdenSuperior(UnsupportedElementError):
    """Más de un almacenador tras reducir: lo resuelve `transitorio_orden_n`."""


class GrupoCambia(EntradaInvalida):
    """El grupo serie/paralelo cambia entre tramos (redistribución de golpe)."""


def _solo_uno(circuito: Circuit, ref: str) -> None:
    otros = [c.ref.upper() for c in circuito.components
             if c.type.upper() in ("C", "L")
             and c.ref.upper() != ref.upper()]
    if otros:
        raise OrdenSuperior(
            f"hay {', '.join(sorted(otros))} además de {ref} y no se reducen a "
            f"uno por serie/paralelo: es orden 2 o más (Laplace/estado, no tres "
            f"constantes)")


def _sin_elemento(circuito: Circuit, ref: str) -> Circuit:
    copia = Circuit(f"{circuito.name}-sin-{ref}")
    for c in circuito.components:
        if c.ref.upper() != ref.upper():
            copia.add(c)
    return copia


def _orienta_norton(inn: Fraction, a: str, b: str) -> Fraction:
    """In de Norton al pin-orden 1→2 del L (a=pins["1"], b=pins["2"]).

    El Norton certificado da la corriente de cortocircuito entrando por el
    + del puerto; el L la quiere de 1 a 2. Se comprueba en tests contra MNA,
    no por convenio declarado.
    """
    return inn


def _permanente(circuito: Circuit, tipo: str, ref: str, redes: list,
                traza: Traza, que: str) -> Fraction:
    """Régimen permanente DC por el puerto del almacenador: C abierto ve su
    Vth; L en corto ve su In de Norton. El circuito abierto flotaría en MNA
    (nodo sin ramas: KCL 0=0), así que no se resuelve mutilado: se mide el
    puerto con Thevenin/Norton certificados."""
    from academic_core.domain.circuits.thevenin import (
        TheveninPort, analyze_norton, analyze_thevenin,
    )
    from academic_core.domain.circuits.thevenin.result import (
        EquivalentStatus,
    )
    base = _sin_elemento(circuito, ref)
    base.nets.update(circuito.nets)  # los nodos del elemento siguen existiendo
    a, b = redes
    if tipo == "C":
        res = analyze_thevenin(base, TheveninPort(a, b))
        if res.status not in (EquivalentStatus.SOLVED,
                              EquivalentStatus.VERIFIED):
            raise UnsupportedElementError(
                f"sin permanente para {ref}: {res.status.value} "
                f"({'; '.join(res.diagnostics)})")
        traza.anade("SOLVE", "TRES_CONSTANTES",
                    f"permanente {que}: C abierto",
                    despues=f"Vc(∞) = Vth = {res._v_th_exact} V",
                    motivo="sin corriente por el condensador en DC")
        return res._v_th_exact
    res = analyze_norton(base, TheveninPort(a, b))
    if res.status not in (EquivalentStatus.SOLVED,
                          EquivalentStatus.VERIFIED):
        raise UnsupportedElementError(
            f"sin permanente para {ref}: {res.status.value} "
            f"({'; '.join(res.diagnostics)})")
    traza.anade("SOLVE", "TRES_CONSTANTES",
                f"permanente {que}: L en corto",
                despues=f"Il(∞) = In = {res._i_n_exact} A",
                motivo="sin tensión en la bobina en DC")
    return _orienta_norton(res._i_n_exact, a, b)


def _rth_vista(circuito: Circuit, ref: str, redes: list, traza: Traza
               ) -> Fraction:
    base = _sin_elemento(circuito, ref)
    a, b = redes
    if a == b:
        raise EntradaInvalida(f"{ref} en corto consigo mismo")
    res = analyze_thevenin(base, TheveninPort(a, b))
    if res.status not in (EquivalentStatus.SOLVED,
                          EquivalentStatus.VERIFIED):
        raise UnsupportedElementError(
            f"sin Rth vista por {ref}: {res.status.value} "
            f"({'; '.join(res.diagnostics)})")
    if res._r_th_exact is None:
        raise UnsupportedElementError(
            f"sin Rth pasiva vista por {ref} "
            f"({res.resistance_kind}): red con dependientes sin equivalente")
    traza.anade("FORMULATE", "TRES_CONSTANTES",
                f"Rth vista por {ref} entre {a} y {b}",
                antes="fuentes independientes anuladas",
                despues=f"Rth = {res._r_th_exact} Ω",
                motivo="la constante la manda lo que ve el almacenador")
    return res._r_th_exact


def _mismo_almacen_previo(estado, ref: str, tipo, redes, valor) -> None:
    """El permanente previo se mide en los nodos del almacenador: si en el circuito
    previo está en otros nodos (o es otro), se mediría en otro sitio y la
    continuidad sería falsa sin aviso. Falla cerrado (como entre tramos)."""
    if estado.kind != "permanente" or estado.circuito_previo is None:
        return
    tipo_p, redes_p, valor_p = _redes_elemento(estado.circuito_previo, ref)
    if tipo_p != tipo or valor_p != valor or redes_p != redes:
        raise EntradaInvalida(
            f"el circuito previo tiene {ref} en {redes_p} y el tramo 0 en {redes}: "
            f"la continuidad exige el mismo almacenador en los mismos nodos "
            f"(lo que cambia es la red)")


@dataclass(frozen=True)
class _Reducidos:
    tramos: list            # tramos con el circuito reducido
    estado: EstadoInicial   # con el circuito previo reducido
    grupos: list            # Grupo de `ref` en cada tramo (original)
    texto: str | None       # None si no se redujo nada
    x_es_de_ref: bool


def _reduce_tramos(tramos: list[Tramo], ref: str, estado: EstadoInicial,
                   traza: Traza) -> _Reducidos:
    """Reduce los almacenadores del grupo de `ref` en cada tramo y en el previo.

    Si en ningún tramo hay grupo, todo vuelve sin tocar. Si lo hay, el grupo
    tiene que ser **el mismo** en todos los tramos y en el previo: un
    condensador que entra en paralelo al conmutar redistribuye carga de golpe
    (impulso), y eso no es un problema de tres constantes.
    """
    reds = [reduce_almacenadores(t.circuito, ref) for t in tramos]
    previo = None
    if estado.kind == "permanente" and estado.circuito_previo is not None:
        previo = reduce_almacenadores(estado.circuito_previo, ref)
    todos = reds + ([previo] if previo is not None else [])
    if not any(r.reducido for r in todos):
        return _Reducidos(list(tramos), estado, [r.grupo for r in reds], None, True)
    textos = {r.grupo.texto() for r in todos}
    if len(textos) != 1:
        raise GrupoCambia(
            f"el grupo de almacenadores de {ref} cambia entre tramos "
            f"({' / '.join(sorted(textos))}): la conmutación redistribuye carga o "
            f"flujo de golpe y eso no es un transitorio de tres constantes")
    for r in todos:
        if r.reducido:
            verifica_grupo(r, traza)
    g = reds[0].grupo
    texto = g.texto()
    x_ref = g.x_es_de_ref(ref)
    magn = "tensión" if g.tipo == "C" else "corriente"
    traza.anade("FORMULATE", "TRES_CONSTANTES",
                f"reducción de almacenadores: {texto}",
                antes=f"{len(g.hojas())} {'condensadores' if g.tipo == 'C' else 'bobinas'}",
                despues=f"{ref}eq = {g.valor} {'F' if g.tipo == 'C' else 'H'} "
                        f"entre {g.a} y {g.b}",
                motivo=("en serie y en paralelo son un solo almacenador; "
                        + (f"x(t) es la {magn} del equivalente, la misma que la de {ref}"
                           if x_ref else
                           f"x(t) es la {magn} del equivalente: la de {ref} por "
                           f"separado depende de condiciones iniciales individuales")))
    nuevos = [Tramo(r.circuito, t.t_ini, t.t_fin) for r, t in zip(reds, tramos)]
    est = estado
    if previo is not None:
        est = EstadoInicial(estado.kind, estado.valor, previo.circuito)
    return _Reducidos(nuevos, est, [r.grupo for r in reds], texto, x_ref)


def dual_de_tramo(tramo: "TramoResuelto", tipo: str) -> Fraction:
    """2026-11-29: i_C(t_ini⁺) de un tramo de primer orden de un condensador (``tipo = "C"``) o
    v_L(t_ini⁺) de una bobina (``"L"``): ``(x∞ − x0)/R_th`` o ``R_th·(x∞ − x0)``. Lo mismo que
    :meth:`SolucionTransitorio.dual` para quien solo tiene el tramo."""
    if tramo.rth is None or tramo.xinf is None:
        raise EntradaInvalida("la magnitud dual solo está definida en tramos de primer orden")
    d = tramo.xinf - Fraction(tramo.x0)
    if tipo == "C":
        return d / tramo.rth
    if tipo == "L":
        return tramo.rth * d
    raise EntradaInvalida(f"tipo {tipo!r}: «C» o «L»")


def solve_transitorio(tramos: list[Tramo], ref: str,
                      estado: EstadoInicial, traza: Traza | None = None
                      ) -> SolucionTransitorio:
    """Tres constantes por tramo, con continuidad y verificación numérica."""
    from academic_core.domain.circuits.circuits.contrato import (
        con_precision,
    )
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    for i in range(1, len(tramos)):
        if tramos[i].t_ini != tramos[i - 1].t_fin:
            raise EntradaInvalida(
                f"hueco o solape entre tramos en t = {tramos[i].t_ini}")
    traza = Traza() if traza is None else traza
    originales, estado_original = list(tramos), estado
    from academic_core.domain.circuits.circuits.transitorio_numerico import (
        hay_transistores, solve_transitorio_numerico,
    )
    if hay_transistores(tramos):
        # 2026-11-09 (L5): Q/M/J no tienen modelo lineal a tramos; antes se
        # paraba en la Rth del almacenador. Ahora, numérico y rotulado
        return solve_transitorio_numerico(originales, ref, estado_original, traza)
    from academic_core.domain.circuits.circuits.transitorio_ondas import (
        a_tramos, hay_ondas,
    )
    if hay_ondas(tramos):
        # 2026-11-07: antes una onda sine/step/pulse se resolvía como su valor
        # DC y la verificación numérica la rechazaba; ahora se resuelve a trozos
        traza.anade("CLASSIFY", "TRES_CONSTANTES", "fuentes con onda (sine, step o pulse)",
                    motivo="pasa al transitorio a trozos (Laplace + fasores)")
        return a_tramos(originales, ref, estado_original, traza)
    try:
        red = _reduce_tramos(tramos, ref, estado, traza)
    except GrupoCambia as exc:
        traza.anade("CLASSIFY", "TRES_CONSTANTES", "no es de tres constantes",
                    despues=str(exc), motivo="pasa al transitorio de orden N")
        return _orden_n(originales, ref, estado_original, traza)
    orden_n = estado.kind == "valores" and red.texto is not None
    for tramo in red.tramos:
        try:
            _solo_uno(tramo.circuito, ref)
        except OrdenSuperior as exc:
            traza.anade("CLASSIFY", "TRES_CONSTANTES", "no es de tres constantes",
                        despues=str(exc), motivo="pasa al transitorio de orden N")
            orden_n = True
            break
    if orden_n:
        # sin reducir: cada almacenador con su propia condición inicial
        return _orden_n(originales, ref, estado_original, traza)
    if estado.kind == "valores":
        claves = {str(r).upper(): Fraction(v) for r, v in estado.valores.items()}
        if ref.upper() not in claves:
            raise EntradaInvalida(f"'valores' sin la condición de {ref}")
        estado = EstadoInicial("valor", claves[ref.upper()])
    tramos = red.tramos
    tipo, redes, valor = _redes_elemento(tramos[0].circuito, ref)
    _mismo_almacen_previo(estado, ref, tipo, redes, valor)
    unidad = "V" if tipo == "C" else "A"
    resueltos: list[TramoResuelto] = []
    x0: Decimal | None = None
    for k, tramo in enumerate(tramos):
        tipo_k, redes_k, valor_k = _redes_elemento(tramo.circuito, ref)
        if tipo_k != tipo or valor_k != valor or redes_k != redes:
            raise EntradaInvalida(
                f"el tramo {k} cambia el almacenador ({ref}): cada tramo "
                f"comparte elemento; lo que cambia es la red")
        _solo_uno(tramo.circuito, ref)
        try:
            rth = _rth_vista(tramo.circuito, ref, redes, traza)
        except UnsupportedElementError as exc:
            rth, sin_vista = None, exc
        if rth is None or rth == 0:
            traza.anade("CLASSIFY", "TRES_CONSTANTES", f"{ref} no ve una resistencia",
                        despues="no hay constante de tiempo: no es una exponencial",
                        motivo=("sin R en serie, una tensión fija hace crecer la corriente en línea recta y una corriente "
                                "fija se la impone" if tipo == "L"
                                else "sin R en paralelo, una corriente fija carga el condensador en línea recta" if rth is None
                                else "en los bornes de una tensión fija, el condensador tiene esa tensión")
                        + "; pasa al transitorio de orden N")
            try:
                return _orden_n(originales, ref, estado_original, traza)
            except EntradaInvalida:
                if rth is None:                  # tampoco por ahí: la red no fija su estado
                    raise sin_vista from None
                raise
        tau = rth * valor if tipo == "C" else valor / rth
        if tau <= 0:
            traza.anade("ASSUME", "TRES_CONSTANTES",
                        f"{AVISO_RTH_NEGATIVA}: Rth = {rth} Ω",
                        motivo="se sigue, pero el transitorio diverge")
        if tau == 0:
            raise EntradaInvalida(f"τ = 0 en el tramo {k}")
        if k == 0:
            if estado.kind == "valor":
                with con_precision():
                    x0 = Decimal(estado.valor.numerator) / Decimal(
                        estado.valor.denominator)
                traza.anade("ASSUME", "TRES_CONSTANTES",
                            f"estado inicial: x(0+) = {estado.valor} (dato)",
                            motivo="condición inicial del enunciado")
            else:
                v0 = _permanente(estado.circuito_previo, tipo, ref, redes,
                                 traza, "previo")
                with con_precision():
                    x0 = Decimal(v0.numerator) / Decimal(v0.denominator)
                traza.anade("ASSUME", "TRES_CONSTANTES",
                            f"estado inicial: x(0+) = {v0} (permanente previo por "
                            f"continuidad)",
                            motivo="V_C e I_L no saltan en la conmutación")
        xinf = _permanente(tramo.circuito, tipo, ref, redes, traza,
                           f"del tramo {k}")
        # 2026-11-27 (CI-14): τ racional va entre paréntesis; «(t−0)/1/1000» se lee t/10⁶
        tau_txt = f"({tau})" if tau.denominator != 1 else f"{tau}"
        with con_precision():
            formula = (f"x(t) = {xinf} + ({x0} − {xinf})·e^"
                       f"(−(t−{tramo.t_ini})/{tau_txt})")
        traza.anade("SOLVE", "TRES_CONSTANTES",
                    f"tramo {k}: τ = {tau} s, valor final x(∞) = {xinf}",
                    antes=(f"solución particular x_p = x(∞) = {xinf} (régimen permanente con "
                           f"excitación DC) + homogénea x_h = A·e^(−(t−{tramo.t_ini})/τ), "
                           f"con A = x({tramo.t_ini}⁺) − x(∞) = {x0} − {xinf}"),
                    despues=formula,
                    motivo="un almacenador + excitación DC a tramos")
        resueltos.append(TramoResuelto(tramo.t_ini, tramo.t_fin, rth, tau,
                                       x0, xinf, formula))
        # continuidad hacia el tramo siguiente (misma Decimal: igualdad)
        if tramo.t_fin is not None:
            sol_parcial = SolucionTransitorio(ref, tipo, unidad,
                                              resueltos[:])
            x0 = sol_parcial.evalua(tramo.t_fin)
    sol = SolucionTransitorio(ref, tipo, unidad, resueltos,
                              red.texto, red.x_es_de_ref)
    _verifica_numerico(tramos, sol, traza)
    return sol


def _orden_n(tramos, ref, estado, traza):
    from academic_core.domain.circuits.circuits.transitorio_orden_n import (
        solve_transitorio_orden_n,
    )
    return solve_transitorio_orden_n(tramos, ref, estado, traza)


def _verifica_pieza(circuito: Circuit, ref: str, tipo: str, redes: list,
                    t_ini, t_fin, x0: Decimal, tau, evalua_fn, traza: Traza,
                    etiqueta: str, ics: dict | None = None,
                    tolera_fallo: bool = False, ventanas=None) -> bool:
    """Un subintervalo contra su gemelo numérico (lineal + `ic`).

    Tiempos en Fraction o Decimal indistintamente; la comparación va
    desplazada (el numérico arranca en 0 con la misma condición).
    ``ics`` (orden N): la `ic` de cada almacenador, no solo la de `ref`.
    ``tolera_fallo``: si el numérico no arranca (matriz singular con `ic`)
    devuelve False en vez de romper; si arranca y no coincide, rompe igual.
    """
    from decimal import Decimal as D
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    ini, fin = _D(t_ini), None if t_fin is None else _D(t_fin)
    dur = (fin - ini) if fin is not None else 5 * _D(tau)
    if dur <= 0:
        return True
    ics = {ref.upper(): x0} if ics is None else {k.upper(): v for k, v in ics.items()}
    gemelo = Circuit(f"{circuito.name}-num")
    for c in circuito.components:
        if c.ref.upper() in ics:
            unidad = parse_unit("V" if c.type.upper() == "C" else "A")
            gemelo.add(Component(
                c.ref, c.type, c.value, dict(c.pins),
                {**(c.parameters or {}), "ic": Quantity(ics[c.ref.upper()], unidad)},
                dict(c.metadata or {})))
        else:
            gemelo.add(c)
    h = dur / 400
    cfg = TransientConfig(
        method="TR", tstop=dur, h_init=h, h_min=h, h_max=h,
        reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    def desvio(cfg_, desde=D(0)):
        """El peor desvío relativo contra el numérico (a partir de ``desde``); None si no arranca."""
        try:
            num = solve_transient(gemelo, cfg_)
        except Exception:  # solo se tolera si se pidió
            if tolera_fallo:
                return None
            raise
        if num.status != TransientStatus.COMPLETED:
            if tolera_fallo:
                return None
            raise InvarianteRota(
                f"el numérico no completa {etiqueta}: {num.status}")
        a, b = redes
        va = num.node_trajectory(a) or ()
        vb = num.node_trajectory(b) or ()
        ic = num.inductor_current(ref) if tipo == "L" else None
        pares = []
        for j, t_raw in enumerate(num.times):
            from academic_core.domain.circuits.circuits.contrato import (
                con_precision,
            )
            with con_precision():
                s = _D(t_raw)
                if s > dur or s < desde:
                    continue
                # s == dur es el borde exacto: fin sin aritmética intermedia
                # (con t_fin infinito no hay borde: ini+s siempre vale)
                xa = evalua_fn(ini + s) if fin is None else evalua_fn(
                    fin if s == dur else ini + s)
            xn = (va[j] - vb[j]) if tipo == "C" else ic[j]
            pares.append((xa, xn))
        # Desvío relativo al pico del tramo: si x cruza por cero (−3 V → 3 V),
        # el relativo punto a punto divide por ~0 y rechaza una fórmula buena.
        escala = max((max(abs(xa), abs(xn)) for xa, xn in pares), default=D(0))
        peor = D(0)
        for xa, xn in pares:
            if xa == 0 and xn == 0:
                continue
            denom = max(abs(xa), abs(xn), escala, D("1e-30"))
            peor = max(peor, abs(xa - xn) / denom)
        return peor

    peor, como = desvio(cfg), "TR de paso fijo"
    if peor is None:
        return False
    if peor > D("1e-3") and ventanas is not None:
        # 400 pasos iguales no siguen a la vez un modo rápido y uno lento, ni muchos ciclos de
        # una oscilación: el que se aparta es el gemelo. Se repite por ventanas, cada una con el
        # paso de lo que hay en ella; el umbral es el mismo y basta una que no coincida.
        def en_ventana(metodo, largo, n, desde):
            return desvio(TransientConfig(
                method=metodo, tstop=largo, h_init=largo / n, h_min=largo / n, h_max=largo / n,
                reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False), desde)
        otras = []
        for v in ventanas(dur):
            d = en_ventana(*v)
            for mas in (4, 16):
                # con el cuádruple de pasos el error del gemelo baja 16 veces; el de una fórmula
                # equivocada, no: en cuanto deja de bajar se para. El umbral no cambia.
                if d is None or d <= D("1e-3"):
                    break
                antes, d = d, en_ventana(v[0], v[1], mas * v[2], v[3])
                if d is not None and d > antes / 8:
                    break
            otras.append(d)
        if otras and None not in otras:
            peor = max(otras)
            como = "por ventanas: " + ", ".join(
                f"{metodo} hasta {float(largo):.3g} s" for metodo, largo, _n, _d in ventanas(dur))
    if peor > D("1e-3"):
        raise InvarianteRota(
            f"{etiqueta} se aparta del numérico ({peor}): "
            f"la fórmula no se muestra")
    traza.anade("VERIFY", "TRES_CONSTANTES",
                f"{etiqueta} contra transitorio numérico",
                despues=f"peor desvío relativo {peor}",
                motivo=f"misma EDO y condición con ic; {como}")
    return True


def _verifica_numerico(tramos: list[Tramo], sol: SolucionTransitorio,
                       traza: Traza) -> None:
    """Cada tramo contra `solve_transient` (TR, tolerancia estrecha).

    El gemelo numérico lleva la condición inicial del tramo (`ic` en
    parámetros, que el transitorio sí entiende) y se compara desplazando
    el tiempo: misma EDO, misma condición, misma red. Si se aparta más del
    0,1 %, la fórmula no se muestra.
    """
    for k, (tramo, res) in enumerate(zip(tramos, sol.tramos)):
        _verifica_pieza(tramo.circuito, sol.elemento, sol.tipo,
                        _redes_elemento(tramo.circuito,
                                        sol.elemento)[1],
                        res.t_ini, res.t_fin, res.x0, res.tau,
                        sol.evalua, traza,
                        f"tramo {k}")


def _sustituye_almacenador(circuito: Circuit, ref: str, tipo: str,
                           valor: Decimal) -> Circuit:
    """C→V(valor), L→I(valor): el almacenador fijado para un DC."""
    from academic_core.domain.circuits.units import Quantity, parse_unit
    copia = Circuit(f"{circuito.name}-fijo")
    for c in circuito.components:
        if c.ref.upper() != ref.upper():
            copia.add(c)
            continue
        if tipo == "C":
            a, b = c.pins["1"], c.pins["2"]
            copia.add(Component(_libre(copia, "V"), "V",
                                Quantity(valor, parse_unit("V")),
                                {"+": a, "-": b}))
        else:
            a, b = c.pins["1"], c.pins["2"]
            copia.add(Component(_libre(copia, "I"), "I",
                                Quantity(valor, parse_unit("A")),
                                {"+": b, "-": a}))
    return copia


def _libre(circuito: Circuit, letra: str) -> str:
    usados = {c.ref.upper() for c in circuito.components}
    k = 9100
    while f"{letra}{k}" in usados:
        k += 1
    return f"{letra}{k}"


def _sondas(equiv: Circuit, ref: str, tipo: str, x0: Decimal,
            xinf: Fraction, tramo, modelos: dict, estados: dict,
            sustitutas: dict):
    """Por diodo: (estado, u0, uinf, umbral, empuja), con u afín en Vc.

    Dos DC sellados (en Vc=x0 y Vc=xinf) dan a todos los diodos a la vez;
    `empuja` dice si en el umbral exacto la trayectoria entra en violación
    (OFF que sube, ON cuya corriente baja).
    """
    # 2026-11-10 (decimonovena tanda): el segundo punto de la recta se toma en el
    # decimal de 50 cifras más cercano a x∞ y la pendiente se calcula con ESE
    # punto (antes: el DC se hacía en x∞ redondeado a las 28 cifras del contexto
    # ambiente y la recta se trazaba como si fuera x∞ exacto, con lo que t* se
    # apartaba ~10⁻²⁸ relativo). u es afín en x: dos puntos exactos dan la recta
    # exacta, y u(x∞) sale de evaluarla en el x∞ racional.
    xb = _a_decimal(xinf)
    if xb == x0 and Fraction(x0) != xinf:
        xb = x0 + (Decimal(1) if x0 == 0 else abs(x0))
    dc_a = _sustituye_almacenador(equiv, ref, tipo, x0)
    dc_b = _sustituye_almacenador(equiv, ref, tipo, xb)
    inf_a = resolver_dc(dc_a)
    inf_b = resolver_dc(dc_b)
    if not inf_a.sello.ok or not inf_b.sello.ok:
        raise InvarianteRota("la sonda del diodo no se sella")
    vca, vcb = Fraction(x0), Fraction(xb)
    out = {}
    for rd, mod in modelos.items():
        comp_d = next(c for c in tramo.circuito.components
                      if c.ref.upper() == rd.upper())
        a, k = comp_d.pins["A"], comp_d.pins["K"]
        s = estados[rd]
        umbral = Fraction(0) if mod.kind == "IDEAL" else mod.vgamma
        if s == "ON":
            ua = inf_a.solucion.corrientes[sustitutas[rd]]
            ub = inf_b.solucion.corrientes[sustitutas[rd]]
        else:
            ua = (inf_a.solucion.tensiones[a] - inf_a.solucion.tensiones[k])
            ub = (inf_b.solucion.tensiones[a] - inf_b.solucion.tensiones[k])
        if vca == vcb:
            p, qq = ua, Fraction(0)
        else:
            qq = (ua - ub) / (vca - vcb)
            p = ua - qq * vca
        u0 = p + qq * vca
        uinf = p + qq * xinf
        empuja = (uinf > u0) if s == "OFF" else (uinf < u0)
        out[rd] = (s, u0, uinf, umbral, u0 == umbral and empuja)
    return out


def solve_con_diodos(tramos: list[Tramo], ref: str,
                     modelos: dict, estado: EstadoInicial,
                     traza: Traza | None = None) -> SolucionTransitorio:
    """Transitorio con diodos a tramos (§4.7.7): estados por
    `solve_piecewise` en cada instante de cambio, t* exacto por
    t* = tk + τ·ln[(u0−uinf)/(U*−uinf)], re-partido y continuación.

    Si x* nunca se alcanza, el estado es definitivo («el diodo no cambia
    nunca de estado»). Con más de 2·n+3 particiones en un tramo pasa al camino
    general (antes se rehusaba).
    """
    from academic_core.domain.circuits.circuits.contrato import (
        con_precision,
    )
    from academic_core.domain.circuits.circuits.tramos import (
        solve_piecewise,
    )
    from academic_core.domain.circuits.circuits.tramos import (
        _equivalente,
    )
    traza = Traza() if traza is None else traza
    if not tramos:
        raise EntradaInvalida("sin tramos no hay transitorio")
    for i in range(1, len(tramos)):
        if tramos[i].t_ini != tramos[i - 1].t_fin:
            raise EntradaInvalida(
                f"hueco o solape entre tramos en t = {tramos[i].t_ini}")
    originales, estado_original = list(tramos), estado

    def general(motivo):
        from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos
        traza.anade("CLASSIFY", "DIODO_T", "no es de un almacenador con DC",
                    despues=motivo, motivo="pasa al transitorio con diodos general")
        return a_tramos(originales, ref, estado_original, traza, modelos=modelos)

    # 2026-11-07: el Zener (tres estados: OFF, ON, ruptura) va al camino general
    if any(getattr(m, "kind", "") == "ZENER" for m in modelos.values()):
        return general("hay diodos Zener (estado de ruptura)")
    # 2026-11-07: una senoide antes se ignoraba en silencio (el DC tomaba el valor
    # de la fuente); ahora va al camino general, que la resuelve; step/pulse igual
    from academic_core.domain.circuits.circuits.transitorio_ondas import hay_ondas
    if hay_ondas(tramos):
        return general("hay fuentes con onda (sine, step o pulse)")
    try:
        red = _reduce_tramos(tramos, ref, estado, traza)
    except GrupoCambia as exc:
        return general(str(exc))
    for tramo in red.tramos:
        try:
            _solo_uno(tramo.circuito, ref)
        except OrdenSuperior as exc:
            return general(str(exc))
    if estado.kind == "valores":
        # 2026-11-10 (decimosexta tanda): antes un estado «valores» con un solo
        # almacenador se tomaba por «permanente» y reventaba (AttributeError
        # sobre `circuito_previo = None`); ahora, como en `solve_transitorio`
        if red.texto is not None:
            return general("estado «valores» con almacenadores que se reducen")
        claves = {str(r).upper(): Fraction(v) for r, v in estado.valores.items()}
        if ref.upper() not in claves:
            raise EntradaInvalida(f"'valores' sin la condición de {ref}")
        red = _Reducidos(red.tramos, EstadoInicial("valor", claves[ref.upper()]),
                         red.grupos, red.texto, red.x_es_de_ref)
    tramos, estado = red.tramos, red.estado
    if red.texto is not None:
        traza.anade("ASSUME", "DIODO_T",
                    "con diodos, la reducción no se contrasta con el circuito "
                    "original",
                    motivo="la verificación numérica de cada tramo usa el "
                           "equivalente; la identidad serie/paralelo es exacta")
    tipo, redes, valor = _redes_elemento(tramos[0].circuito, ref)
    _mismo_almacen_previo(estado, ref, tipo, redes, valor)
    unidad = "V" if tipo == "C" else "A"
    for tramo in tramos:
        _solo_uno(tramo.circuito, ref)
        t2, _r2, v2 = _redes_elemento(tramo.circuito, ref)
        if t2 != tipo or v2 != valor:
            raise EntradaInvalida("cada tramo comparte el almacenador")
    resueltos: list[TramoResuelto] = []
    sol = SolucionTransitorio(ref, tipo, unidad, resueltos,
                              red.texto, red.x_es_de_ref)
    x0 = _x0_inicial(tramos[0], ref, tipo, redes, modelos, estado, traza)
    for ti, tramo in enumerate(tramos):
        tk = _D(tramo.t_ini)
        tfin = None if tramo.t_fin is None else _D(tramo.t_fin)
        vistos: set = set()
        cruce = None  # (estados antes del cruce, diodo que cruzó)
        while True:
            recien = cruce[1] if cruce is not None else None
            if cruce is not None:
                # Tras un cruce estricto cambia el diodo que cruzó y los demás
                # siguen igual. No se re-deduce con solve_piecewise: x(t*) llega
                # redondeado a 50 cifras (4,2999… en vez de 4,3) y el estado
                # viejo seguía «valiendo», con lo que el cruce se perdía.
                estados = dict(cruce[0])
                estados[cruce[1]] = "ON" if estados[cruce[1]] == "OFF" else "OFF"
                traza.anade("ASSUME", "DIODO_T",
                            f"{cruce[1]} cambia de estado en t* = {tk} s",
                            despues=f"{cruce[1]} → {estados[cruce[1]]}",
                            motivo="cruce estricto del umbral: la trayectoria sigue "
                                   "más allá, el estado anterior ya no vale")
                cruce = None
            else:
                dc0 = _sustituye_almacenador(tramo.circuito, ref, tipo, x0)
                pw = solve_piecewise(dc0, modelos, traza)
                estados = dict(pw.estados)
            # frontera exacta: en el umbral decide la dirección (el que
            # empuja hacia dentro conduce; si no, el estado vale)
            for _ in range(len(modelos) + 1):
                equiv, sustitutas = _equivalente(tramo.circuito, modelos,
                                                 estados)
                rth = _rth_vista(equiv, ref, redes, traza)
                if tipo == "L" and rth == 0:
                    return general("bobina sin resistencia en serie: no hay constante de tiempo")
                tau = rth * valor if tipo == "C" else valor / rth
                xinf = _permanente(equiv, tipo, ref, redes, traza,
                                   f"tramo {ti} {estados}")
                if (tau <= 0 and _D(xinf) != x0 and recien is not None
                        and abs(_D(xinf) - x0) <= Decimal("1e-40") * max(Decimal(1), abs(x0))):
                    # justo tras un cruce, x(t*) llega redondeado a 50 cifras
                    # (6,999… en vez de 7): con τ = 0 eso no es movimiento
                    traza.anade("ASSUME", "DIODO_T",
                                f"x(t*) = x∞ = {xinf} salvo el redondeo",
                                despues=f"diferencia {abs(_D(xinf) - x0)}",
                                motivo="el cruce es exacto; la diferencia es la "
                                       "exponencial a 50 cifras")
                    x0 = _D(xinf)
                if tau <= 0 and _D(xinf) != x0:
                    raise EntradaInvalida(
                        f"τ ≤ 0 con {estados} y movimiento: Rth = {rth}")
                if tau <= 0:
                    traza.anade("SOLVE", "DIODO_T",
                                f"tramo {ti} clavado en {xinf}",
                                motivo="x0 == xinf: sin dinámica, τ no cuenta")
                if _D(xinf) == x0:
                    # plano: sin cruce posible (las sondas chocarían con las
                    # fuentes en paralelo del propio estado)
                    sondas = {rd: (estados[rd], Fraction(0), Fraction(0),
                                   Fraction(0) if mod.kind == "IDEAL"
                                   else mod.vgamma, False)
                              for rd, mod in modelos.items()}
                    break
                sondas = _sondas(equiv, ref, tipo, x0, xinf, tramo,
                                 modelos, estados, sustitutas)
                flips = {rd: ("ON" if s == "OFF" else "OFF")
                         for rd, (s, u0, _uinf, umbral, empuja)
                         in sondas.items() if u0 == umbral and empuja}
                if not flips:
                    break
                traza.anade("ASSUME", "DIODO_T",
                            "frontera exacta en " + ", ".join(sorted(flips)),
                            despues="; ".join(
                                f"{rd}→{flips[rd]}" for rd in sorted(flips)),
                            motivo="en el umbral manda la dirección, no el "
                                   "sorteo")
                estados.update(flips)
            traza.anade("SOLVE", "DIODO_T",
                        f"tramo {ti} en {estados}: τ = {tau} s",
                        motivo="tres constantes en el estado")
            clave = (ti, tuple(sorted(estados.items())), str(tk))
            if clave in vistos:
                raise InvarianteRota(
                    "los estados del diodo oscilan sin avanzar el tiempo")
            vistos.add(clave)
            if len(vistos) > 2 * len(modelos) + 3:
                # 2026-11-08: ya no se rehúsa por número de particiones; el camino
                # general no tiene tope de cambios (solo la guarda de Zeno)
                return general(f"más de {2 * len(modelos) + 3} cambios de estado en el "
                               f"tramo {ti}")
            # t* por diodo con las sondas ya calculadas
            mejor = None  # (t_estrella, ref_diodo)
            with con_precision():
                for rd, (s, u0, uinf, umbral, _e) in sondas.items():
                    frontera = umbral if s == "OFF" else Fraction(0)
                    if rd == recien:
                        # acaba de cambiar en su umbral: u0 está en él por
                        # definición; el resto es redondeo de x(t*) y daba un
                        # «cruce» espurio a 1e-55 s
                        u0 = frontera
                    arg = _arg_cruce(u0, uinf, frontera)
                    if arg is None:
                        continue
                    dt = Decimal(tau.numerator) / Decimal(
                        tau.denominator) * arg.ln()
                    te = tk + dt
                    if te <= tk or (tfin is not None and te >= tfin):
                        continue
                    if mejor is None or te < mejor[0]:
                        mejor = (te, rd)
            if mejor is None:
                traza.anade("VERIFY", "DIODO_T",
                            f"tramo {ti}: ningún cruce en el intervalo",
                            despues="el estado es definitivo",
                            motivo="x* fuera del alcance asintótico")
                resueltos.append(TramoResuelto(
                    tk, tramo.t_fin, rth, tau, x0, xinf,
                    f"x(t) con {estados}", dict(estados)))
                sol.tramos = resueltos
                _verifica_pieza(equiv, ref, tipo, redes, tk, tramo.t_fin,
                                x0, tau, sol.evalua, traza,
                                f"tramo {ti} {estados}")
                x0 = sol.evalua(_D(tramo.t_fin)) if tramo.t_fin is not None \
                    else x0
                break
            te, rd = mejor
            traza.anade("SOLVE", "DIODO_T",
                        f"{rd} cruza en t* = {te} s",
                        motivo=f"t* = tk + τ·ln (despeje exacto de {rd})")
            resueltos.append(TramoResuelto(
                tk, te, rth, tau, x0, xinf, f"x(t) con {estados}",
                dict(estados)))
            sol.tramos = resueltos
            _verifica_pieza(equiv, ref, tipo, redes, tk, te, x0, tau,
                            sol.evalua, traza, f"tramo {ti} {estados}")
            x0 = sol.evalua(te)
            tk = te
            cruce = (dict(estados), rd)
    return sol


def _arg_cruce(u0: Fraction, uinf: Fraction, umbral: Fraction):
    """(u0−uinf)/(U*−uinf) si hay cruce estricto; None si no.

    Cruce ⟺ (u0−U*) y (uinf−U*) con signos opuestos: entonces el cociente
    supera a 1 y t* = tk + τ·ln(cociente) cae dentro (tk, ∞).
    """
    from decimal import Decimal as D
    from academic_core.domain.circuits.circuits.contrato import (
        con_precision,
    )
    a = u0 - uinf
    b = umbral - uinf
    if b == 0 or a == 0:
        return None  # frontera exacta: no se parte
    if (a > 0) == (b > 0) and abs(a) > abs(b):
        with con_precision():
            return (D(a.numerator) / D(a.denominator)) / (
                D(b.numerator) / D(b.denominator))
    return None


def _x0_inicial(tramo: Tramo, ref: str, tipo: str, redes: list, modelos: dict,
                estado: EstadoInicial, traza: Traza) -> Decimal:
    from academic_core.domain.circuits.circuits.tramos import (
        solve_piecewise,
    )
    if estado.kind == "valor":
        return _a_decimal(estado.valor)
    # permanente previo con diodos: sin C + tramos
    base = _sin_elemento(estado.circuito_previo, ref)
    base.nets.update(estado.circuito_previo.nets)
    pw = solve_piecewise(base, modelos, traza)
    a, b = redes
    return _a_decimal(pw.solucion.tensiones.get(a, Fraction(0))
                      - pw.solucion.tensiones.get(b, Fraction(0)))


def _a_decimal(x: Fraction) -> Decimal:
    """El decimal de 50 cifras (`PRECISION`) más cercano; antes dividía en el
    contexto ambiente (28) y un x(0) = 1/3 entraba ya con error 10⁻²⁸."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        return Decimal(x.numerator) / Decimal(x.denominator)


__all__ = ["Tramo", "EstadoInicial", "TramoResuelto", "SolucionTransitorio",
           "solve_transitorio", "solve_con_diodos"]
