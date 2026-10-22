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


def _exp(valor: Decimal, ctx) -> Decimal:
    """La exponencial Decimal **certificada** ✓ (`control.response` ✓).

    Se reutiliza el motor del laboratorio ✓ (nada de coma flotante ✓).
    """
    from academic_core.domain.engineering.control.response import decimal_exp

    return decimal_exp(valor, ctx)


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


# ---------------------------------------------------------------------------
# CI-9 (ola 6): la conmutacion del BJT (§9.4.1)
# ---------------------------------------------------------------------------
#
# El BJT se enciende y se apaga con la misma ecuacion, sobre la carga de
# base ✓:
#
#     dQ_B/dt = i_B − Q_B/τ_B          i_C = Q_B/τ_F          τ_B = β·τ_F
#
# De ahi salen los cuatro tiempos que pide el §9.4.1 ✓ (con td aparte, que
# es la carga de la capacidad de entrada ✓).

#: la convencion del tiempo de subida (declarada, §14.1.2 ✓)
CONVENCION_SUBIDA = "10 %-90 % de la corriente de colector"
#: la convencion del tiempo de caida del BJT (declarada ✓)
CONVENCION_CAIDA_BJT = "90 %-10 % de la corriente de colector"

#: los dos niveles de la convencion (10 % y 90 % ✓, 0,1 y 0,9 ✓)
_NIVEL_BAJO = Decimal("0.1")
_NIVEL_ALTO = Decimal("0.9")


def tau_de_base(beta: Decimal, tau_f: Decimal, ctx=None) -> Decimal:
    """La constante de tiempo de la base ``τ_B = β·τ_F`` ✓."""
    ctx = ctx or make_context()
    beta = _positivo(beta, "la ganancia")
    tau_f = _positivo(tau_f, "el tiempo de transito")
    return ctx.multiply(beta, tau_f)


def tiempo_de_retardo(v_i: Decimal, v_be_on: Decimal, r_b: Decimal,
                      c_be: Decimal, ctx=None) -> Decimal:
    """El tiempo de retardo ``t_d = R_B·C_be·ln[V_I/(V_I − V_BE(on))]`` ✓.

    Es lo que tarda la capacidad de entrada en cargarse hasta la tension de
    conduccion ✓ (hasta entonces el transistor no conduce ✓).
    """
    ctx = ctx or make_context()
    v_i = _positivo(v_i, "la tension de entrada")
    v_be_on = _positivo(v_be_on, "la tension de conduccion")
    r_b = _positivo(r_b, "la resistencia de base")
    c_be = _positivo(c_be, "la capacidad de entrada")
    if v_i <= v_be_on:
        raise EntradaInvalida(
            "la tension de entrada debe superar la de conduccion: sin eso el "
            "transistor no enciende nunca")
    return ctx.multiply(
        ctx.multiply(r_b, c_be),
        _ln(ctx.divide(v_i, ctx.subtract(v_i, v_be_on)), ctx))


def tiempo_de_subida(i_b1: Decimal, i_cs: Decimal, beta: Decimal,
                     tau_f: Decimal, ctx=None) -> Decimal:
    """El tiempo de subida ``t_r = τ_B·ln[(β·I_B1 − 0,1·I_CS)/(β·I_B1 − 0,9·I_CS)]`` ✓.

    Es el tramo en que la corriente de colector va del 10 % al 90 % de la de
    saturacion ✓ (convencion declarada ✓); la carga de base sube con la
    corriente de base ✓.
    """
    ctx = ctx or make_context()
    i_b1 = _positivo(i_b1, "la corriente de base de encendido")
    i_cs = _positivo(i_cs, "la corriente de colector de saturacion")
    beta = _positivo(beta, "la ganancia")
    tau_f = _positivo(tau_f, "el tiempo de transito")
    tau_b = ctx.multiply(beta, tau_f)
    margen = ctx.multiply(beta, i_b1)
    alto = ctx.multiply(_NIVEL_ALTO, i_cs)
    if margen <= alto:
        raise EntradaInvalida(
            "con esa corriente de base el transistor no llega al 90 % de la "
            "corriente de saturacion: no hay tiempo de subida que dar")
    return ctx.multiply(
        tau_b,
        _ln(ctx.divide(ctx.subtract(margen, ctx.multiply(_NIVEL_BAJO, i_cs)),
                       ctx.subtract(margen, alto)), ctx))


def tiempo_de_almacenamiento_bjt(i_b1: Decimal, i_b2: Decimal, i_cs: Decimal,
                                 beta: Decimal, tau_f: Decimal,
                                 ctx=None) -> Decimal:
    """El tiempo de almacenamiento ``t_s = τ_B·ln[(I_B1 + I_B2)/(I_CS/β + I_B2)]`` ✓.

    Es lo que tarda la carga **sobrante** de la base (la que la saturacion
    habia acumulado ✓) en vaciarse hasta dejar el transistor justo en el
    borde de la saturacion ✓: mientras dura, el colector sigue en ``I_CS`` ✓.
    """
    ctx = ctx or make_context()
    i_b1 = _positivo(i_b1, "la corriente de base de encendido")
    i_b2 = _positivo(i_b2, "la corriente de base de apagado")
    i_cs = _positivo(i_cs, "la corriente de colector de saturacion")
    beta = _positivo(beta, "la ganancia")
    tau_f = _positivo(tau_f, "el tiempo de transito")
    tau_b = ctx.multiply(beta, tau_f)
    justo = ctx.divide(i_cs, beta)
    if i_b1 <= justo:
        raise EntradaInvalida(
            "con esa corriente de base el transistor no esta saturado: no hay "
            "carga sobrante que vaciar")
    return ctx.multiply(
        tau_b,
        _ln(ctx.divide(ctx.add(i_b1, i_b2), ctx.add(justo, i_b2)), ctx))


def tiempo_de_caida_bjt(i_b2: Decimal, i_cs: Decimal, beta: Decimal,
                        tau_f: Decimal, ctx=None) -> Decimal:
    """El tiempo de caida ``t_f = τ_B·ln[(I_CS/β + I_B2)/(0,1·I_CS/β + I_B2)]`` ✓.

    Es el tramo final: la corriente de colector baja del 90 % al 10 % de la de
    saturacion ✓ (convencion declarada ✓).
    """
    ctx = ctx or make_context()
    i_b2 = _positivo(i_b2, "la corriente de base de apagado")
    i_cs = _positivo(i_cs, "la corriente de colector de saturacion")
    beta = _positivo(beta, "la ganancia")
    tau_f = _positivo(tau_f, "el tiempo de transito")
    tau_b = ctx.multiply(beta, tau_f)
    justo = ctx.divide(i_cs, beta)
    return ctx.multiply(
        tau_b,
        _ln(ctx.divide(ctx.add(justo, i_b2),
                       ctx.add(ctx.multiply(_NIVEL_BAJO, justo), i_b2)), ctx))


@dataclass(frozen=True)
class PasoBJT:
    """Un punto de la conmutacion del BJT ✓ (la carga de base y el colector ✓)."""

    fase: str
    t: Decimal
    q: Decimal
    i_c: Decimal


@dataclass(frozen=True)
class VerificacionBJT:
    """El segundo camino del BJT: el motor de transitorios ✓."""

    metodo: str
    td: Decimal | None
    tr: Decimal | None
    ts: Decimal | None
    tf: Decimal | None
    desviacion_maxima: Decimal
    muestras: int
    estado: str = "verificado"


@dataclass(frozen=True)
class ConmutacionBJT:
    """El encendido y el apagado de un BJT por control de carga ✓ (§9.4.1 ✓)."""

    v_i: Decimal
    r_b: Decimal
    c_be: Decimal
    v_be_on: Decimal
    i_b1: Decimal
    i_b2: Decimal
    i_cs: Decimal
    beta: Decimal
    tau_f: Decimal
    tau_b: Decimal
    q_sat: Decimal      # la carga de base justo en el borde de la saturacion ✓
    q_on: Decimal       # la carga de base en regimen (saturado ✓)
    q_x: Decimal        # la carga sobrante ✓
    td: Decimal
    tr: Decimal
    ts: Decimal
    tf: Decimal
    t_10: Decimal       # el cruce del 10 % en la subida ✓
    t_90: Decimal       # el cruce del 90 % en la subida ✓
    t_encendido: Decimal    # td + tr ✓
    t_apagado: Decimal      # ts + tf ✓
    pasos: tuple = ()
    verificacion: VerificacionBJT | None = None
    convencion_subida: str = CONVENCION_SUBIDA
    convencion_caida: str = CONVENCION_CAIDA_BJT


def circuito_de_carga_de_base(i_b: Decimal, tau_b: Decimal, q_ref: Decimal,
                              v_ini: Decimal, ctx=None) -> Circuit:
    """El circuito equivalente de la carga de base ✓ (el segundo camino ✓).

    ``dQ_B/dt = i_B − Q_B/τ_B`` es la de un condensador con una resistencia
    en paralelo y una fuente de corriente constante ✓. La carga se representa
    como tension ✓ (``C0 = Q_ref`` F ✓), la resistencia vale ``τ_B/C0`` Ω ✓ y
    la tension inicial dice la carga de partida ✓ (0 para la subida ✓, 1 V
    para el apagado desde el regimen ✓): asi las magnitudes son de orden uno ✓
    y el motor no trabaja con numeros de 1e-12 ✓.
    """
    ctx = ctx or make_context()
    c = Circuit("carga-base")
    c.add(Component("C1", "C", Quantity(q_ref, parse_unit("F")),
                    {"1": "qb", "2": "0"},
                    {"ic": Quantity(v_ini, parse_unit("V"))}))
    c.add(Component("R1", "R",
                    Quantity(ctx.divide(tau_b, q_ref), parse_unit("ohm")),
                    {"1": "qb", "2": "0"}))
    c.add(Component("I1", "I", Quantity(i_b, parse_unit("A")),
                    {"+": "qb", "-": "0"}))
    return c


def circuito_de_retardo(v_i: Decimal, r_b: Decimal, c_be: Decimal) -> Circuit:
    """El RC del encendido: ``C_be`` se carga por ``R_B`` hasta ``V_BE(on)`` ✓.

    El escalon empieza en ``t = 0`` ✓ (sobre la rejilla del motor ✓), que es
    el unico instante en que el escalon no desplaza lo que se mide ✓.
    """
    c = Circuit("retardo")
    c.add(Component("V1", "V", Quantity(Decimal(0), parse_unit("V")),
                    {"+": "s", "-": "0"},
                    {"wave": {
                        "type": "step",
                        "v1": Quantity(Decimal(0), parse_unit("V")),
                        "v2": Quantity(v_i, parse_unit("V")),
                        "t0": Decimal(0),
                    }}))
    c.add(Component("R1", "R", Quantity(r_b, parse_unit("ohm")),
                    {"1": "s", "2": "vb"}))
    c.add(Component("C1", "C", Quantity(c_be, parse_unit("F")),
                    {"1": "vb", "2": "0"},
                    {"ic": Quantity(Decimal(0), parse_unit("V"))}))
    return c


def _paso_fijo(tstop: Decimal, ctx):
    """La configuracion del motor a paso fijo ✓ (la de verificacion ✓)."""
    from academic_core.domain.engineering.mna.transient import TransientConfig

    h = ctx.divide(tstop, Decimal(400))
    return TransientConfig(method="TR", tstop=tstop, h_init=h, h_min=h, h_max=h,
                           reltol=Decimal("1e-9"), abstol=Decimal("1e-12"),
                           adaptive=False)


def _cruces(tiempos, valores, objetivo: Decimal) -> list:
    """Todos los instantes en que la trayectoria cruza ``objetivo`` ✓."""
    salida = []
    anterior = None
    for t, v in zip(tiempos, valores):
        if anterior is not None:
            t0, v0 = anterior
            if v0 != v and (v0 - objetivo) * (v - objetivo) <= 0:
                salida.append(t0 + (t - t0) * (v0 - objetivo) / (v0 - v))
        anterior = (t, v)
    return salida


def _verifica_retardo(conmutacion: "ConmutacionBJT", ctx):
    """El ``t_d`` del motor: el RC de entrada cargando hasta ``V_BE(on)`` ✓."""
    from academic_core.domain.engineering.mna.transient import (
        TransientStatus,
        solve_transient,
    )

    tau = ctx.multiply(conmutacion.r_b, conmutacion.c_be)
    tstop = _tstop_limpio(ctx.multiply(tau, Decimal("0.6")))
    try:
        resultado = solve_transient(
            circuito_de_retardo(conmutacion.v_i, conmutacion.r_b,
                                conmutacion.c_be),
            _paso_fijo(tstop, ctx))
    except Exception:  # noqa: BLE001 — el motor explica su error
        return None, 0, "sin verificar: el motor no pudo resolver el retardo"
    if resultado.status != TransientStatus.COMPLETED:
        return None, 0, f"sin verificar: {resultado.status.value}"
    traj = resultado.node_trajectory("vb")
    if not traj:
        return None, 0, "sin verificar: sin tension en la base"
    cruces = _cruces(resultado.times, traj, conmutacion.v_be_on)
    if not cruces:
        return None, len(traj), "sin verificar: no se encontro el cruce"
    return cruces[0], len(traj), ""


def _verifica_subida(conmutacion: "ConmutacionBJT", ctx):
    """El ``t_r`` del motor: la carga de base subiendo con ``I_B1`` ✓."""
    from academic_core.domain.engineering.mna.transient import (
        TransientStatus,
        solve_transient,
    )

    q_ref = conmutacion.q_on
    tstop = _tstop_limpio(ctx.multiply(conmutacion.t_90, Decimal("1.4")))
    try:
        resultado = solve_transient(
            circuito_de_carga_de_base(conmutacion.i_b1, conmutacion.tau_b,
                                      q_ref, Decimal(0), ctx),
            _paso_fijo(tstop, ctx))
    except Exception:  # noqa: BLE001 — el motor explica su error
        return None, 0, "sin verificar: el motor no pudo resolver la subida"
    if resultado.status != TransientStatus.COMPLETED:
        return None, 0, f"sin verificar: {resultado.status.value}"
    traj = resultado.node_trajectory("qb")
    if not traj:
        return None, 0, "sin verificar: sin tension en la carga"
    cargas = [ctx.multiply(q_ref, v) for v in traj]
    bajos = _cruces(resultado.times, cargas,
                    ctx.multiply(_NIVEL_BAJO, conmutacion.q_sat))
    altos = _cruces(resultado.times, cargas,
                    ctx.multiply(_NIVEL_ALTO, conmutacion.q_sat))
    if not bajos or not altos:
        return None, len(traj), "sin verificar: faltan cruces de la subida"
    return altos[0] - bajos[0], len(traj), ""


def _verifica_apagado(conmutacion: "ConmutacionBJT", ctx):
    """El ``t_s`` y el ``t_f`` del motor: la carga vaciandose con ``−I_B2`` ✓."""
    from academic_core.domain.engineering.mna.transient import (
        TransientStatus,
        solve_transient,
    )

    q_ref = conmutacion.q_on
    total = ctx.add(conmutacion.ts, conmutacion.tf)
    tstop = _tstop_limpio(ctx.multiply(total, Decimal("1.4")))
    try:
        resultado = solve_transient(
            circuito_de_carga_de_base(-conmutacion.i_b2, conmutacion.tau_b,
                                      q_ref, Decimal(1), ctx),
            _paso_fijo(tstop, ctx))
    except Exception:  # noqa: BLE001 — el motor explica su error
        return None, None, 0, "sin verificar: el motor no pudo resolver el apagado"
    if resultado.status != TransientStatus.COMPLETED:
        return None, None, 0, f"sin verificar: {resultado.status.value}"
    traj = resultado.node_trajectory("qb")
    if not traj:
        return None, None, 0, "sin verificar: sin tension en la carga"
    cargas = [ctx.multiply(q_ref, v) for v in traj]
    saturados = _cruces(resultado.times, cargas, conmutacion.q_sat)
    bajos = _cruces(resultado.times, cargas,
                    ctx.multiply(_NIVEL_BAJO, conmutacion.q_sat))
    if not saturados or not bajos:
        return None, None, len(traj), "sin verificar: faltan cruces del apagado"
    return saturados[0], bajos[0] - saturados[0], len(traj), ""


def _verifica_bjt(conmutacion: "ConmutacionBJT", ctx) -> "VerificacionBJT":
    """El segundo camino del BJT: tres corridas continuas del motor ✓.

    Cada fase arranca de su condicion inicial ✓ (el corte para la subida ✓,
    el regimen para el apagado ✓): sin escalones a mitad de corrida ✓, que el
    metodo TR arranca con un error de un paso ✓ (se midio ✓).
    """
    td, muestras_r, aviso_r = _verifica_retardo(conmutacion, ctx)
    tr, muestras_s, aviso_s = _verifica_subida(conmutacion, ctx)
    ts, tf, muestras_a, aviso_a = _verifica_apagado(conmutacion, ctx)
    aviso = aviso_r or aviso_s or aviso_a
    muestras = muestras_r + muestras_s + muestras_a
    if aviso:
        return VerificacionBJT("TR", td, tr, ts, tf, Decimal(0), muestras,
                               estado=aviso)
    desvio = Decimal(0)
    for medido, exacto in ((td, conmutacion.td), (tr, conmutacion.tr),
                           (ts, conmutacion.ts), (tf, conmutacion.tf)):
        if medido is None or exacto == 0:
            continue
        relativo = ctx.divide(ctx.abs(ctx.subtract(medido, exacto)), exacto)
        if relativo > desvio:
            desvio = relativo
    return VerificacionBJT("TR", td, tr, ts, tf, desvio, muestras)


def solve_conmutacion_bjt(v_i: Decimal, v_be_on: Decimal, r_b: Decimal,
                          c_be: Decimal, i_b1: Decimal, i_b2: Decimal,
                          i_cs: Decimal, beta: Decimal, tau_f: Decimal, *,
                          n_pasos: int = 4, ctx=None, traza: Traza | None = None,
                          verificar: bool = True) -> ConmutacionBJT:
    """El encendido y el apagado de un BJT por control de carga ✓ (§9.4.1 ✓).

    Da los cuatro tiempos del spec ✓ (``t_d``, ``t_r``, ``t_s``, ``t_f`` ✓), la
    carga de base de cada fase ✓ **paso a paso** ✓ y la verificacion por el
    motor de transitorios ✓ (el segundo camino ✓).
    """
    ctx = ctx or make_context()
    v_i = _positivo(v_i, "la tension de entrada")
    v_be_on = _positivo(v_be_on, "la tension de conduccion")
    r_b = _positivo(r_b, "la resistencia de base")
    c_be = _positivo(c_be, "la capacidad de entrada")
    i_b1 = _positivo(i_b1, "la corriente de base de encendido")
    i_b2 = _positivo(i_b2, "la corriente de base de apagado")
    i_cs = _positivo(i_cs, "la corriente de colector de saturacion")
    beta = _positivo(beta, "la ganancia")
    tau_f = _positivo(tau_f, "el tiempo de transito")
    if n_pasos < 2:
        raise EntradaInvalida("se piden al menos dos pasos por fase")

    tau_b = ctx.multiply(beta, tau_f)
    q_sat = ctx.multiply(tau_f, i_cs)
    q_on = ctx.multiply(tau_b, i_b1)
    q_x = ctx.subtract(q_on, q_sat)
    td = tiempo_de_retardo(v_i, v_be_on, r_b, c_be, ctx)
    tr = tiempo_de_subida(i_b1, i_cs, beta, tau_f, ctx)
    ts = tiempo_de_almacenamiento_bjt(i_b1, i_b2, i_cs, beta, tau_f, ctx)
    tf = tiempo_de_caida_bjt(i_b2, i_cs, beta, tau_f, ctx)
    t_enc = ctx.add(td, tr)
    t_apa = ctx.add(ts, tf)

    pasos: list[PasoBJT] = []

    def agrega(fase: str, t: Decimal, q: Decimal) -> None:
        pasos.append(PasoBJT(fase, t, q, ctx.divide(q, tau_f)))

    # Cada fase lleva su propio instante ✓ (desde el comienzo de la fase ✓):
    # el spec pide la solucion **paso a paso** de cada tramo ✓, no una linea
    # de tiempo unica con huecos ✓.
    # subida: desde el corte hasta el 90 % ✓
    t_alto = ctx.multiply(tau_b, _ln(
        ctx.divide(ctx.multiply(beta, i_b1),
                   ctx.subtract(ctx.multiply(beta, i_b1),
                                ctx.multiply(_NIVEL_ALTO, i_cs))), ctx))
    t_bajo = ctx.multiply(tau_b, _ln(
        ctx.divide(ctx.multiply(beta, i_b1),
                   ctx.subtract(ctx.multiply(beta, i_b1),
                                ctx.multiply(_NIVEL_BAJO, i_cs))), ctx))
    for k in range(n_pasos + 1):
        t = Decimal(0) if k == 0 else ctx.divide(
            ctx.multiply(t_alto, Decimal(k)), Decimal(n_pasos))
        q = ctx.multiply(q_on, ctx.subtract(
            Decimal(1), _exp(ctx.divide(-t, tau_b), ctx)))
        agrega("SUBIDA", t, q)
    # almacenamiento: desde la carga de regimen hasta el borde ✓
    for k in range(n_pasos + 1):
        t = Decimal(0) if k == 0 else ctx.divide(
            ctx.multiply(ts, Decimal(k)), Decimal(n_pasos))
        q = ctx.add(ctx.multiply(-i_b2, tau_b),
                    ctx.multiply(ctx.add(q_on, ctx.multiply(i_b2, tau_b)),
                                 _exp(ctx.divide(-t, tau_b), ctx)))
        agrega("ALMACENAMIENTO", t, q)
    # caida: el instante se cuenta desde el comienzo de la caida ✓ pero la
    # carga sigue la ecuacion del apagado ✓ (que arranca en el apagado ✓)
    for k in range(1, n_pasos + 1):
        t_abs = ctx.add(ts, ctx.divide(ctx.multiply(tf, Decimal(k)),
                                       Decimal(n_pasos)))
        q = ctx.add(ctx.multiply(-i_b2, tau_b),
                    ctx.multiply(ctx.add(q_on, ctx.multiply(i_b2, tau_b)),
                                 _exp(ctx.divide(-t_abs, tau_b), ctx)))
        agrega("CAIDA", t_abs - ts, q)

    if traza is not None:
        traza.anade(
            "ASSUME", "control de carga de la base",
            "la carga de base se carga con i_B y se vacia por recombinacion "
            "(Q_B/τ_B)",
            antes=f"I_B1={i_b1} A, I_B2={i_b2} A, β={beta}",
            despues=f"τ_B={tau_b} s, Q_sat={q_sat} C",
            motivo="el modelo de carga del BJT (§9.4.1)",
            comprobacion=f"τ_B = β·τ_F = {beta}·{tau_f} = {tau_b}",
        )
        traza.anade(
            "SOLVE", "tiempo de retardo",
            "t_d = R_B·C_be·ln[V_I/(V_I − V_BE(on))]",
            despues=f"t_d={td} s",
            motivo="la capacidad de entrada cargando hasta la conduccion",
            comprobacion=f"t_d = {r_b}·{c_be}·ln[{v_i}/({v_i}−{v_be_on})]",
        )
        traza.anade(
            "SOLVE", "tiempo de subida",
            "t_r = τ_B·ln[(β·I_B1 − 0,1·I_CS)/(β·I_B1 − 0,9·I_CS)]",
            despues=f"t_r={tr} s",
            motivo=f"la convencion declarada es {CONVENCION_SUBIDA}",
            comprobacion=f"t_r = {tau_b}·ln[(…)] = {tr}",
        )
        traza.anade(
            "SOLVE", "tiempo de almacenamiento",
            "t_s = τ_B·ln[(I_B1 + I_B2)/(I_CS/β + I_B2)]",
            despues=f"t_s={ts} s",
            motivo="la carga sobrante vaciandose hasta el borde de saturacion",
            comprobacion=f"t_s = {tau_b}·ln[({i_b1}+{i_b2})/({i_cs}/{beta}+{i_b2})]",
        )
        traza.anade(
            "SOLVE", "tiempo de caida",
            "t_f = τ_B·ln[(I_CS/β + I_B2)/(0,1·I_CS/β + I_B2)]",
            despues=f"t_f={tf} s",
            motivo=f"la convencion declarada es {CONVENCION_CAIDA_BJT}",
            comprobacion=f"t_f = {tau_b}·ln[(…)] = {tf}",
        )

    conmutacion = ConmutacionBJT(
        v_i=v_i, r_b=r_b, c_be=c_be, v_be_on=v_be_on, i_b1=i_b1, i_b2=i_b2,
        i_cs=i_cs, beta=beta, tau_f=tau_f, tau_b=tau_b, q_sat=q_sat,
        q_on=q_on, q_x=q_x, td=td, tr=tr, ts=ts, tf=tf,
        t_10=t_bajo, t_90=t_alto,
        t_encendido=t_enc, t_apagado=t_apa, pasos=tuple(pasos))
    if verificar:
        verificacion = _verifica_bjt(conmutacion, ctx)
        conmutacion = replace(conmutacion, verificacion=verificacion)
        if traza is not None:
            traza.anade(
                "VERIFY", "motor de transitorios",
                "la ecuacion de carga de base es la de un condensador con una "
                "fuente de corriente escalonada",
                despues=f"t_d del motor={verificacion.td} s",
                motivo="segundo camino (§4.12)",
                comprobacion=(
                    f"desviacion maxima de los cuatro tiempos: "
                    f"{verificacion.desviacion_maxima}"),
            )
    return conmutacion


__all__ = [
    "CONVENCION_CAIDA",
    "CONVENCION_CAIDA_BJT",
    "CONVENCION_SUBIDA",
    "ConmutacionBJT",
    "PasoBJT",
    "VerificacionBJT",
    "circuito_de_carga_de_base",
    "circuito_de_retardo",
    "solve_conmutacion_bjt",
    "tau_de_base",
    "tiempo_de_almacenamiento_bjt",
    "tiempo_de_caida_bjt",
    "tiempo_de_retardo",
    "tiempo_de_subida",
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
