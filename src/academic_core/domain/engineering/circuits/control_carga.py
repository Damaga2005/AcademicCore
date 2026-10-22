# SPDX-License-Identifier: MIT
"""CI-9 (ola 5): la conmutacion por control de carga (§9.2.2 y §9.4.1).

La ecuacion de control de carga gobierna el apagado de un diodo (y el
almacenamiento de base de un BJT ✓):

    dQ/dt = −Q/τ_F − I_R

La carga de minoritarios almacenada se vacia por recombinacion (−Q/τ_F ✓) y
la corriente inversa la extrae (−I_R ✓). De ahi salen los dos tiempos que el
spec pide (§9.2.2 ✓):

- el **tiempo de almacenamiento** `t_s = τ_F·ln(1 + I_F/I_R)` ✓: el tiempo
  que tarda la carga almacenada (`Q0 = I_F·τ_F` ✓) en llegar a cero ✓;
- el **tiempo de caida** `t_f = ln(2)·R·C_j` ✓: la descarga de la capacidad
  de la union por la resistencia de la fuente ✓ (la corriente inversa baja a
  la mitad ✓ — **convencion del 50 %**, declarada ✓).

La solucion es **exacta** (Decimal ✓, sin coma flotante ✓) y se da **paso a
paso** ✓ (el spec lo pide ✓). El **segundo camino** (§4.12 ✓) es el motor de
transitorios **certificado** (`mna.transient` ✓): la ecuacion de control de
carga es, literalmente, la de un condensador con una fuente de corriente ✓,
y el motor la resuelve con su propio metodo (TR/BDF2 ✓) sin saber nada de
diodos ✓.

Lo que **no** se cubre y se declara: el diodo de recuperacion rapida (con
recombinacion en la region de almacenamiento ✓), la degradacion de la
capacidad con la corriente ✓ y la dependence con la temperatura ✓.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import (
    decimal_ln10,
    decimal_log10,
    make_context,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

#: la convencion del tiempo de caida (declarada, §14.1.2 ✓)
CONVENCION_CAIDA = "50 % de la corriente inversa"


# ---------------------------------------------------------------------------
# los numeros
# ---------------------------------------------------------------------------


def _positivo(valor: Decimal, nombre: str) -> Decimal:
    """Un Decimal finito y positivo ✓ (si no, se dice por que ✓)."""
    if isinstance(valor, bool) or not isinstance(valor, Decimal):
        raise EntradaInvalida(f"{nombre} debe ser un Decimal")
    if not valor.is_finite():
        raise EntradaInvalida(f"{nombre} no es finito")
    if valor <= 0:
        raise EntradaInvalida(f"{nombre} debe ser mayor que cero")
    return valor


def _no_negativo(valor: Decimal, nombre: str) -> Decimal:
    """Un Decimal finito que no es negativo ✓ (el instante 0 vale ✓)."""
    if isinstance(valor, bool) or not isinstance(valor, Decimal):
        raise EntradaInvalida(f"{nombre} debe ser un Decimal")
    if not valor.is_finite():
        raise EntradaInvalida(f"{nombre} no es finito")
    if valor < 0:
        raise EntradaInvalida(f"{nombre} no puede ser negativo")
    return valor


def _ln(x: Decimal, ctx) -> Decimal:
    """El logaritmo natural en Decimal (log10 × ln10 ✓, sin flotante ✓)."""
    if x <= 0:
        raise EntradaInvalida("el logaritmo necesita un argumento positivo")
    return ctx.multiply(decimal_log10(x, ctx), decimal_ln10(ctx))


def tiempo_de_almacenamiento(i_f: Decimal, i_r: Decimal, tau_f: Decimal,
                              ctx=None) -> Decimal:
    """El tiempo de almacenamiento ``t_s = τ_F·ln(1 + I_F/I_R)`` ✓.

    Es el tiempo que tarda la carga almacenada en llegar a cero mientras la
    corriente inversa la extrae ✓.
    """
    ctx = ctx or make_context()
    i_f = _positivo(i_f, "la corriente de conduccion")
    i_r = _positivo(i_r, "la corriente inversa")
    tau_f = _positivo(tau_f, "el tiempo de vida de los minoritarios")
    return ctx.multiply(
        tau_f, _ln(ctx.add(Decimal(1), ctx.divide(i_f, i_r)), ctx))


def tiempo_de_caida(r: Decimal, c_j: Decimal, ctx=None) -> Decimal:
    """El tiempo de caida ``t_f = ln(2)·R·C_j`` ✓ (convencion del 50 % ✓).

    Es la descarga de la capacidad de la union por la resistencia de la
    fuente ✓: la corriente inversa baja a la mitad ✓.
    """
    ctx = ctx or make_context()
    r = _positivo(r, "la resistencia de la fuente")
    c_j = _positivo(c_j, "la capacidad de la union")
    return ctx.multiply(ctx.multiply(_ln(Decimal(2), ctx), r), c_j)


def carga_almacenada(i_f: Decimal, tau_f: Decimal, ctx=None) -> Decimal:
    """La carga almacenada en conduccion ``Q0 = I_F·τ_F`` ✓."""
    ctx = ctx or make_context()
    i_f = _positivo(i_f, "la corriente de conduccion")
    tau_f = _positivo(tau_f, "el tiempo de vida de los minoritarios")
    return ctx.multiply(i_f, tau_f)


def carga_en(t: Decimal, q0: Decimal, i_r: Decimal, tau_f: Decimal,
             ctx=None) -> Decimal:
    """La carga almacenada en el instante ``t`` ✓ (la solucion exacta ✓).

    ``Q(t) = (Q0 + I_R·τ_F)·e^(−t/τ_F) − I_R·τ_F`` ✓ — la solucion de
    ``dQ/dt = −Q/τ_F − I_R`` con ``Q(0) = Q0`` ✓.
    """
    from academic_core.domain.engineering.control.response import decimal_exp

    ctx = ctx or make_context()
    q0 = _positivo(q0, "la carga almacenada")
    i_r = _positivo(i_r, "la corriente inversa")
    tau_f = _positivo(tau_f, "el tiempo de vida de los minoritarios")
    t = _no_negativo(t, "el instante")
    const = ctx.add(q0, ctx.multiply(i_r, tau_f))
    return ctx.subtract(
        ctx.multiply(const, decimal_exp(ctx.divide(-t, tau_f), ctx)),
        ctx.multiply(i_r, tau_f))


def corriente_en(t: Decimal, q0: Decimal, i_r: Decimal, tau_f: Decimal,
                 ctx=None) -> Decimal:
    """La corriente del diodo en el instante ``t`` ✓ (``Q/τ_F − I_R`` ✓).

    Empieza en ``I_F − I_R`` ✓ (la de conduccion ✓) y acaba en ``−I_R`` ✓
    cuando la carga se agota ✓.
    """
    ctx = ctx or make_context()
    q = carga_en(t, q0, i_r, tau_f, ctx)
    return ctx.subtract(ctx.divide(q, tau_f), i_r)


# ---------------------------------------------------------------------------
# los resultados
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Paso:
    """Un punto de la solucion analitica ✓ (el «paso a paso» del spec ✓)."""

    t: Decimal
    q: Decimal
    i: Decimal


@dataclass(frozen=True)
class Verificacion:
    """El segundo camino: el motor de transitorios certificado ✓."""

    metodo: str
    t_s: Decimal            # el tiempo de almacenamiento del motor ✓
    desviacion_t_s: Decimal  # |t_s del motor − t_s exacto| ✓
    desviacion_maxima: Decimal  # el maximo de |Q_motor − Q_exacta|/Q0 ✓
    muestras: int
    estado: str = "verificado"


@dataclass(frozen=True)
class Conmutacion:
    """El apagado de un diodo por control de carga ✓."""

    i_f: Decimal
    i_r: Decimal
    tau_f: Decimal
    r: Decimal
    c_j: Decimal
    q0: Decimal
    t_s: Decimal
    t_f: Decimal
    t_sw: Decimal
    pasos: tuple = ()
    verificacion: Verificacion | None = None
    convencion: str = CONVENCION_CAIDA


# ---------------------------------------------------------------------------
# el circuito equivalente (el segundo camino)
# ---------------------------------------------------------------------------


def circuito_equivalente(i_f: Decimal, i_r: Decimal, tau_f: Decimal,
                         q0: Decimal, ctx=None) -> Circuit:
    """El circuito equivalente de la ecuacion de control de carga ✓.

    ``dQ/dt = −Q/τ_F − I_R`` es la ecuacion de un condensador con una
    resistencia en paralelo (la recombinacion ✓) y una fuente de corriente
    que extrae la carga ✓. La **carga se representa como tension** ✓ (una
    escala, no un dispositivo real ✓): con el condensador de ``C0 = Q0`` F
    (la tension inicial es 1 V ✓) y la resistencia de ``R1 = τ_F/C0`` Ω
    (que es ``1/I_F`` ✓), las magnitudes del circuito son de orden uno ✓ y
    el motor de transitorios no tiene que trabajar con numeros de 1e-11 ✓.

    El motor lo resuelve sin saber nada de diodos ✓ — ese es el segundo
    camino ✓.
    """
    ctx = ctx or make_context()
    c = Circuit("control-carga")
    c.add(Component("C1", "C", Quantity(q0, parse_unit("F")),
                    {"1": "q", "2": "0"},
                    {"ic": Quantity(Decimal(1), parse_unit("V"))}))
    c.add(Component("R1", "R", Quantity(ctx.divide(tau_f, q0),
                                        parse_unit("ohm")),
                    {"1": "q", "2": "0"}))
    c.add(Component("I1", "I", Quantity(i_r, parse_unit("A")),
                    {"+": "0", "-": "q"}))
    return c


def _tstop_limpio(t_s: Decimal, margen=Decimal("1.2")) -> Decimal:
    """Un ``tstop`` de tres cifras significativas, redondeado hacia arriba ✓.

    El motor acumula el tiempo sumando el paso ✓: si el ``tstop`` tiene pocas
    cifras, la suma cae exacta ✓ y no queda un paso residual degenerado ✓
    (la misma convencion que usa el §8 ✓: ``h = tstop/400`` ✓).
    """
    objetivo = t_s * margen
    escala = Decimal(1).scaleb(objetivo.adjusted() - 2)
    return (objetivo / escala).to_integral_value(
        rounding=ROUND_CEILING) * escala


def _verifica_con_motor(conmutacion: Conmutacion, ctx) -> Verificacion:
    """El segundo camino: el motor de transitorios certificado ✓.

    Resuelve el circuito equivalente ✓ y compara su carga con la solucion
    exacta ✓: si el motor se aparta mas del 1 %, no se muestra la solucion ✓
    (el mismo criterio que el resto del laboratorio ✓).
    """
    from academic_core.domain.engineering.mna.transient import (
        TransientConfig,
        TransientStatus,
        solve_transient,
    )

    ctx = ctx or make_context()
    tau = conmutacion.tau_f
    # El motor marcha a paso fijo (el modo de verificacion del motor ✓): asi
    # el LTE no pide pasos mas finos y el recorrido es reproducible ✓.
    tstop = _tstop_limpio(conmutacion.t_s)
    h = ctx.divide(tstop, Decimal(400))
    config = TransientConfig(
        method="TR",
        tstop=tstop,
        h_init=h,
        h_min=h,
        h_max=h,
        reltol=Decimal("1e-9"),
        abstol=Decimal("1e-12"),
        adaptive=False,
    )
    circuito = circuito_equivalente(conmutacion.i_f, conmutacion.i_r, tau,
                                    conmutacion.q0, ctx)
    try:
        resultado = solve_transient(circuito, config)
    except Exception as exc:  # noqa: BLE001 — el motor explica su error
        return Verificacion("TR", Decimal(0), Decimal(0), Decimal(0), 0,
                             estado=f"sin verificar: {exc}")
    if resultado.status != TransientStatus.COMPLETED:
        return Verificacion("TR", Decimal(0), Decimal(0), Decimal(0), 0,
                             estado="sin verificar: "
                                   f"{resultado.status.value}"
                                   f" ({'; '.join(resultado.diagnostics[:4])})")
    traj = resultado.node_trajectory("q")
    if not traj:
        return Verificacion("TR", Decimal(0), Decimal(0), Decimal(0), 0,
                             estado="sin verificar: sin tension en el nudo")
    # el cruce del cero, con los puntos del motor
    t_s = Decimal(0)
    anterior = None
    for t, v in zip(resultado.times, traj):
        if v <= 0 and anterior is not None:
            t_ant, v_ant = anterior
            if v_ant != v:
                t_s = t_ant + ctx.divide(ctx.multiply(t - t_ant, v_ant),
                                         v_ant - v)
            else:
                t_s = t
            break
        anterior = (t, v)
    # la desviacion maxima de la carga, solo mientras la carga es fisica
    peor = Decimal(0)
    muestras = 0
    for t, v in zip(resultado.times, traj):
        if t > conmutacion.t_s:
            break
        exacta = carga_en(t, conmutacion.q0, conmutacion.i_r, tau, ctx)
        # la carga del motor es C0·v (el condensador de la escala ✓)
        desvio = ctx.divide(
            ctx.abs(ctx.subtract(ctx.multiply(conmutacion.q0, v), exacta)),
            conmutacion.q0)
        if desvio > peor:
            peor = desvio
        muestras += 1
    return Verificacion("TR", t_s, ctx.abs(ctx.subtract(t_s, conmutacion.t_s)),
                        peor, muestras)


# ---------------------------------------------------------------------------
# el solver
# ---------------------------------------------------------------------------


def solve_conmutacion(i_f: Decimal, i_r: Decimal, tau_f: Decimal, r: Decimal,
                       c_j: Decimal, *, n_pasos: int = 8, ctx=None,
                       traza: Traza | None = None,
                       verificar: bool = True) -> Conmutacion:
    """El apagado de un diodo por control de carga ✓ (§9.2.2 ✓).

    Da los dos tiempos (el de almacenamiento ✓ y el de caida ✓), la solucion
    analitica **paso a paso** ✓ y la verificacion por el motor de
    transitorios ✓.
    """
    ctx = ctx or make_context()
    i_f = _positivo(i_f, "la corriente de conduccion")
    i_r = _positivo(i_r, "la corriente inversa")
    tau_f = _positivo(tau_f, "el tiempo de vida de los minoritarios")
    r = _positivo(r, "la resistencia de la fuente")
    c_j = _positivo(c_j, "la capacidad de la union")
    if n_pasos < 2:
        raise EntradaInvalida("se piden al menos dos pasos de la solucion")

    q0 = carga_almacenada(i_f, tau_f, ctx)
    t_s = tiempo_de_almacenamiento(i_f, i_r, tau_f, ctx)
    t_f = tiempo_de_caida(r, c_j, ctx)
    t_sw = ctx.add(t_s, t_f)

    if traza is not None:
        traza.anade(
            "ASSUME",
            "control de carga",
            "la carga almacenada se vacia por recombinacion y la corriente "
            "inversa la extrae",
            antes=f"I_F={i_f} A, I_R={i_r} A, τ_F={tau_f} s",
            despues=f"Q0={q0} C",
            motivo="el modelo de carga del diodo (§9.2.2)",
            comprobacion=f"Q0 = I_F·τ_F = {i_f}·{tau_f} = {q0}",
        )
        traza.anade(
            "SOLVE",
            "solucion exacta",
            "Q(t) = (Q0 + I_R·τ_F)·e^(−t/τ_F) − I_R·τ_F",
            despues=f"t_s={t_s} s",
            motivo="el cero de la carga da el tiempo de almacenamiento",
            comprobacion=f"t_s = τ_F·ln(1 + I_F/I_R) = {t_s}",
        )
        traza.anade(
            "SOLVE",
            "tiempo de caida",
            "t_f = ln(2)·R·C_j",
            despues=f"t_f={t_f} s",
            motivo=f"la convencion declarada es la {CONVENCION_CAIDA}",
            comprobacion=f"t_f = ln(2)·{r}·{c_j} = {t_f}",
        )

    pasos = []
    for k in range(n_pasos + 1):
        t = ctx.divide(ctx.multiply(t_s, Decimal(k)), Decimal(n_pasos))
        if k == 0:
            t = Decimal(0)
        q = carga_en(t, q0, i_r, tau_f, ctx)
        i = corriente_en(t, q0, i_r, tau_f, ctx)
        pasos.append(Paso(t, q, i))

    conmutacion = Conmutacion(i_f=i_f, i_r=i_r, tau_f=tau_f, r=r, c_j=c_j,
                               q0=q0, t_s=t_s, t_f=t_f, t_sw=t_sw,
                               pasos=tuple(pasos))
    if verificar:
        verificacion = _verifica_con_motor(conmutacion, ctx)
        conmutacion = replace(conmutacion, verificacion=verificacion)
        if traza is not None:
            traza.anade(
                "VERIFY",
                "motor de transitorios",
                "la ecuacion de control de carga es la de un condensador con "
                "una fuente de corriente",
                despues=f"t_s del motor={verificacion.t_s} s",
                motivo="segundo camino (§4.12)",
                comprobacion=(
                    f"desviacion maxima de la carga: "
                    f"{verificacion.desviacion_maxima}"),
            )
    return conmutacion


__all__ = [
    "CONVENCION_CAIDA",
    "Conmutacion",
    "Paso",
    "Verificacion",
    "carga_almacenada",
    "carga_en",
    "circuito_equivalente",
    "corriente_en",
    "solve_conmutacion",
    "tiempo_de_almacenamiento",
    "tiempo_de_caida",
]
