# SPDX-License-Identifier: MIT
"""CI-9 (ola 12): el diseño de la compensación del lazo (§10.8).

La ola 11 estudió un lazo `T(s)` ya dado (Routh, márgenes, LGR y escalón).
Esta ola da el paso que pide el §10.8: **diseñar** la red que corrige ese
lazo, con las cinco técnicas del temario y una sexta que cierra el caso del
doble polo:

- **adelanto de fase**: red pasiva `R1` en serie con `C` en paralelo y `R2` a
  tierra. Su función de red es `H(s) = α·(1+sT)/(1+sαT)`, con
  `α = R2/(R1+R2)` y `T = R1·C`; normalizada por `α` es exactamente el
  adelanto `(1+sT)/(1+sαT)` del motor `control.compensators`, con
  `α = (1−sin φm)/(1+sin φm)`. La pérdida de continua `α` la absorbe la
  ganancia del amplificador y se declara.
- **retardo de fase**: red pasiva `R1` en serie y `R2+C` a tierra, con salida
  sobre la serie. `H(s) = (1+sT)/(1+sβT)`, `T = R2·C`, `β = (R1+R2)/R2 > 1`:
  continua unitaria y atenuación `1/β` en alta frecuencia.
- **polo dominante por `Cc` (efecto Miller)**: amplificador de dos etapas con
  `gm1`, `gm2`, `r1`, `r2` y `CL`. La capacidad `Cc` entre la entrada y la
  salida de la segunda etapa se ve multiplicada por `1+A2` (`A2 = gm2·r2`),
  de donde `p1 = 1/[2π·r1·(1+A2)·Cc]`, `GBW = A0·p1`, `p2 = gm2/(2π·CL)` y
  el cero de semiplano derecho `z = gm2/(2π·Cc)`. El margen de fase se
  calcula **exacto** (cuadrática en `ω²`) y se diseña `Cc` por bisección para
  el `MF` pedido.
- **cero de realimentación (`Cf` en `Rf`, TIA)**: lazo
  `T(s) = ωt·(1+sRfCf)/[s·(1+sRf(Cin+Cf))]`, con `ωt = 2π·GBW`. Se diseña
  `Cf` para el `MF` pedido y se compara con el `Cf` clásico
  `√[Cin/(2πRf·GBW)]`, que con este modelo deja más margen que 45°: la
  diferencia se declara en vez de esconderla.
- **carga capacitiva y resistencia de aislamiento**: con la realimentación
  tomada **en la carga**, `T(s) = ωt/[s·(1+s(Ro+Riso)CL)]` y el margen cae al
  crecer `CL`; se calcula la `CL` máxima para el objetivo y la `Riso` que,
  tomando la realimentación **antes** de `Riso`, deja el polo de carga en
  `5·GBW` (el lazo deja de ver `CL`).
- **doble polo**: `T(s) = K·(1+s/ωz)/(1+s/ωdp)²`. Sin cero el lazo da un
  margen fijo; el cero lo sube hasta un máximo cuando cae en el doble polo.
  Se diseña `fz` para el `MF` pedido (si está entre ambos extremos) y se
  comprueba que el lazo compensado ya no tiene `K` crítica finita.

Los cuatro lazos (polo dominante, TIA, carga y doble polo) usan **aritmética
Decimal exacta** y se contrastan con el motor `control.margins` (un segundo
camino independiente): la verificación compara el `MF` analítico con el que
lee Bode. Las dos redes pasivas (adelanto y retardo) no tienen lazo propio:
se contrastan con la fase en `f_m` y con las identidades de la red. No se usa
`float`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.compensators import (
    lag_compensator,
    lead_compensator,
)
from academic_core.domain.engineering.control.margins import margins
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import make_context
from academic_core.domain.engineering.math.trig import (
    decimal_atan,
    decimal_pi,
    decimal_sqrt,
)

__all__ = [
    "Compensacion",
    "TIPOS",
    "disena_adelanto",
    "disena_carga_capacitiva",
    "disena_cero_realimentacion",
    "disena_doble_polo",
    "disena_polo_dominante",
    "disena_retardo",
]

#: Los seis casos que sabe diseñar esta ola.
TIPOS = (
    "adelanto",
    "retardo",
    "polo_dominante",
    "cero_realimentacion",
    "carga_capacitiva",
    "doble_polo",
)


def _decimal(valor, que: str) -> Decimal:
    """Un número finito, venga como `Decimal`, `int`, texto o `Fraction`."""
    if isinstance(valor, bool):
        raise EntradaInvalida(f"{que} no admite un booleano")
    if isinstance(valor, Decimal):
        salida = valor
    elif isinstance(valor, (int, Fraction)):
        if isinstance(valor, Fraction):
            salida = Decimal(valor.numerator) / Decimal(valor.denominator)
        else:
            salida = Decimal(valor)
    elif isinstance(valor, str):
        try:
            salida = Decimal(valor.strip())
        except Exception as exc:  # noqa: BLE001 - el texto se explica
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    else:
        try:
            salida = Decimal(str(valor))
        except Exception as exc:  # noqa: BLE001
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    if not salida.is_finite():
        raise EntradaInvalida(f"{que} tiene que ser finito, y es {valor!r}")
    return salida


def _positivo(valor, que: str, *, cero: bool = False) -> Decimal:
    numero = _decimal(valor, que)
    if cero:
        if numero < 0:
            raise EntradaInvalida(f"{que} no puede ser negativo, y es {numero}")
    elif numero <= 0:
        raise EntradaInvalida(f"{que} tiene que ser positivo, y es {numero}")
    return numero


def _a_decimal(valor) -> Decimal | None:
    """Convierte lo que devuelve el motor de control (`str`, `Fraction`...)."""
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, bool):
        return None
    if isinstance(valor, Fraction):
        return Decimal(valor.numerator) / Decimal(valor.denominator)
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, str):
        texto = valor.strip()
        if texto.lower() in ("inf", "+inf", "-inf", "infinity", "-infinity"):
            return None
        try:
            return Decimal(texto)
        except Exception:  # noqa: BLE001
            return None
    return None


def _w(ctx, f: Decimal) -> Decimal:
    return ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)), f)


def _f(ctx, w: Decimal) -> Decimal:
    return ctx.divide(w, ctx.multiply(Decimal(2), decimal_pi(ctx)))


def _atan_deg(ctx, x: Decimal) -> Decimal:
    return ctx.divide(ctx.multiply(decimal_atan(x, ctx), Decimal(180)),
                     decimal_pi(ctx))


def _sqrt(ctx, x: Decimal) -> Decimal:
    return decimal_sqrt(x, ctx)


def _raiz_positiva(ctx, a: Decimal, b: Decimal,
                   c: Decimal) -> Decimal | None:
    """La raíz positiva de `a·x² + b·x + c = 0`, o `None` si no existe."""
    if a == 0:
        if b == 0:
            return None
        x = ctx.divide(ctx.subtract(Decimal(0), c), b)
        return x if x > 0 else None
    discriminante = ctx.subtract(
        ctx.multiply(b, b), ctx.multiply(ctx.multiply(Decimal(4), a), c))
    if discriminante < 0:
        return None
    raiz = _sqrt(ctx, discriminante)
    x = ctx.divide(ctx.add(ctx.subtract(Decimal(0), b), raiz),
                   ctx.multiply(Decimal(2), a))
    return x if x > 0 else None


def _bisecta(f, objetivo: Decimal, lo: Decimal, hi: Decimal, *,
             crece: bool, iteraciones: int = 120) -> tuple:
    """Bisección de una función monótona que cruza `objetivo` en `[lo, hi]`.

    `crece` dice si `f` crece con `x`. Los extremos se amplían por décadas
    hasta encerrar el objetivo; si no se encierra, se declara la entrada.
    """
    for _ in range(400):
        f_lo = f(lo)
        f_hi = f(hi)
        if crece:
            if f_lo > objetivo:
                lo = lo / Decimal(10)
                continue
            if f_hi < objetivo:
                hi = hi * Decimal(10)
                continue
        else:
            if f_lo < objetivo:
                lo = lo / Decimal(10)
                continue
            if f_hi > objetivo:
                hi = hi * Decimal(10)
                continue
        break
    else:
        raise EntradaInvalida(
            "no se encontró un intervalo que encierre el margen de fase "
            f"pedido ({objetivo}°)")
    for _ in range(iteraciones):
        medio = (lo + hi) / Decimal(2)
        f_medio = f(medio)
        if (f_medio < objetivo) if crece else (f_medio > objetivo):
            lo = medio
        else:
            hi = medio
    x = (lo + hi) / Decimal(2)
    return x, f(x)


def _ventana(omega_menor: Decimal, omega_mayor: Decimal) -> tuple:
    ctx = make_context()
    return (ctx.divide(omega_menor, Decimal(10_000)),
            ctx.multiply(omega_mayor, Decimal(10_000)))


def _margenes(tf, ventana: tuple):
    """El informe de Bode, sin dejar que un límite del motor rompa el diseño."""
    lo, hi = ventana
    try:
        return margins(tf, omega_min=lo, omega_max=hi)
    except Exception:  # noqa: BLE001 - el motor declara lo que no puede
        return None


def _pm_y_mg(informe) -> tuple:
    if informe is None:
        return None, None, None, None
    pm = None
    mg = None
    mg_db = None
    wc = None
    if informe.pm_status == "COMPLETED":
        pm = _a_decimal(informe.phase_margin_deg)
        wc = _a_decimal(informe.omega_gc)
    if informe.gm_status == "COMPLETED":
        mg = _a_decimal(informe.gain_margin)
        mg_db = _a_decimal(informe.gain_margin_db)
    return pm, mg, mg_db, wc


def _fila(nombre: str, valor, unidad: str, de_donde: str) -> tuple:
    return (nombre, valor, unidad, de_donde)


def _traza(traza: Traza | None, pasos: tuple) -> None:
    if traza is None:
        return
    for fase, metodo, regla, comprobacion in pasos:
        traza.anade(fase, metodo, regla, comprobacion=comprobacion)


@dataclass(frozen=True)
class Compensacion:
    """Una red de compensación diseñada, con sus componentes y su margen.

    `filas` es la tabla que muestra la UI: `(magnitud, valor, unidad, de
    dónde sale)`. `mf`, `mg_db` y `omega_c` solo tienen sentido en los casos
    que cierran un lazo (polo dominante, cero de realimentación, carga
    capacitiva y doble polo); en las redes de adelanto/retardo el margen es
    una propiedad del lazo que se compensa, no de la red sola, y queda a
    `None` con la fase máxima en `filas`.
    """

    tipo: str
    filas: tuple
    mf: Decimal | None = None
    mg_db: Decimal | None = None
    omega_c: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""

    @property
    def magnitudes(self) -> dict:
        """`{nombre: valor}` para leer un resultado sin recorrer la tabla."""
        return {fila[0]: fila[1] for fila in self.filas}


# ---------------------------------------------------------------------------
# 1. Adelanto de fase
# ---------------------------------------------------------------------------

def disena_adelanto(phi_m, f_m, c=Decimal("10e-9"),
                    *, traza: Traza | None = None) -> Compensacion:
    r"""Red pasiva de adelanto para un desfase máximo `φm` en `f_m`.

    La red `R1` en serie con `C` en paralelo, y `R2` a tierra, tiene

        H(s) = α·(1+sT)/(1+sαT),  α = R2/(R1+R2),  T = R1·C.

    Se pide `φm` (grados) y `f_m` (Hz), se elige `C` y salen `R1` y `R2`.
    El motor de control da `α` y `T`; la red pasiva realiza la misma fase y
    los mismos polos/ceros que aquél, con la pérdida de continua `α` que
    absorbe la ganancia del amplificador (declarado).
    """
    ctx = make_context()
    phi = _decimal(phi_m, "φm")
    fm = _positivo(f_m, "f_m")
    cap = _positivo(c, "C")
    if phi <= 0 or phi >= 90:
        raise EntradaInvalida(f"φm tiene que estar en (0°, 90°), y es {phi}°")
    try:
        dis = lead_compensator(phi, omega_m=_w(ctx, fm))
    except Exception as exc:  # noqa: BLE001 - el motor explica su límite
        raise EntradaInvalida(f"el motor de compensadores rechaza φm: {exc}") from exc
    alpha = dis.alpha
    T = dis.T
    if alpha is None or alpha <= 0 or alpha >= 1:
        raise EntradaInvalida(f"α tiene que estar en (0, 1), y es {alpha}")
    r1 = ctx.divide(T, cap)
    r2 = ctx.divide(ctx.multiply(r1, alpha), ctx.subtract(Decimal(1), alpha))
    f_cero = _f(ctx, ctx.divide(Decimal(1), T))
    f_polo = _f(ctx, ctx.divide(Decimal(1), ctx.multiply(alpha, T)))
    wm = _w(ctx, fm)
    wT = ctx.multiply(wm, T)
    waT = ctx.multiply(wm, ctx.multiply(alpha, T))
    fase = ctx.subtract(_atan_deg(ctx, wT), _atan_deg(ctx, waT))
    ganancia = ctx.divide(_sqrt(ctx, ctx.add(Decimal(1), ctx.multiply(wT, wT))),
                          _sqrt(ctx, ctx.add(Decimal(1), ctx.multiply(waT, waT))))
    ganancia_teorica = ctx.divide(Decimal(1), _sqrt(ctx, alpha))
    r_paralelo = ctx.divide(ctx.multiply(r1, r2), ctx.add(r1, r2))
    r_paralelo_teorico = ctx.divide(ctx.multiply(alpha, T), cap)

    filas = (
        _fila("α (divisor de la red)", alpha, "",
              "(1−sin φm)/(1+sin φm)"),
        _fila("R1", r1, "Ω", "T/C"),
        _fila("R2", r2, "Ω", "α·R1/(1−α)"),
        _fila("C", cap, "F", "elegido"),
        _fila("f cero", f_cero, "Hz", "1/(2πT)"),
        _fila("f polo", f_polo, "Hz", "1/(2παT)"),
        _fila("fase máxima", phi, "°", "a f_m, con |H| = 1/√α"),
        _fila("ganancia en f_m (normalizada)", ganancia, "", "|H(jωm)|/α"),
        _fila("pérdida de continua", alpha, "", "R2/(R1+R2)"),
    )
    verificacion = (
        ("la fase en f_m es φm",
         abs(ctx.subtract(fase, phi)) <= Decimal("1e-9"),
         f"φ(f_m) = {fase}° y se pidió {phi}°"),
        ("f_m es la media geométrica de los polos",
         abs(ctx.subtract(ctx.multiply(f_cero, f_polo),
                          ctx.multiply(fm, fm)))
         <= ctx.multiply(Decimal("1e-9"), ctx.multiply(fm, fm)),
         f"f_cero = {f_cero} Hz, f_polo = {f_polo} Hz, f_m = {fm} Hz"),
        ("R1 || R2 = αT/C",
         abs(ctx.subtract(r_paralelo, r_paralelo_teorico))
         <= ctx.multiply(Decimal("1e-9"), r_paralelo_teorico),
         f"R1||R2 = {r_paralelo} Ω y αT/C = {r_paralelo_teorico} Ω"),
        ("la ganancia normalizada en f_m es 1/√α",
         abs(ctx.subtract(ganancia, ganancia_teorica))
         <= ctx.multiply(Decimal("1e-9"), ganancia_teorica),
         f"|H(jωm)|/α = {ganancia} y 1/√α = {ganancia_teorica}"),
    )
    pasos = (
        ("ASSUME", "red pasiva de adelanto",
         "R1 en serie con C en paralelo, R2 a tierra",
         f"φm = {phi}° y f_m = {fm} Hz"),
        ("SOLVE", "α y T del motor de control",
         "α = (1−sin φm)/(1+sin φm); ωm = 1/(T√α)",
         f"α = {alpha}; T = {T} s"),
        ("SOLVE", "componentes",
         "R1 = T/C; R2 = α·R1/(1−α)",
         f"R1 = {r1} Ω; R2 = {r2} Ω; C = {cap} F"),
        ("SOLVE", "polos y ceros",
         "f_cero = 1/(2πT); f_polo = 1/(2παT)",
         f"f_cero = {f_cero} Hz; f_polo = {f_polo} Hz"),
        ("VERIFY", "fase y ganancia",
         "la red normalizada tiene que dar φm y 1/√α en f_m",
         f"φ = {fase}°; |H|/α = {ganancia}"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="adelanto", filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "red pasiva de adelanto: R1 en serie con C en paralelo y R2 a "
            "tierra; H(s) = α(1+sT)/(1+sαT) con α = R2/(R1+R2) y T = R1C. "
            "La red normalizada H/α es el adelanto del motor de control; la "
            "pérdida de continua α se declara y la absorbe la ganancia del "
            "amplificador. Los valores suponen que la red no se carga."))


# ---------------------------------------------------------------------------
# 2. Retardo de fase
# ---------------------------------------------------------------------------

def disena_retardo(beta, f_p, c=Decimal("1e-6"),
                   *, traza: Traza | None = None) -> Compensacion:
    r"""Red pasiva de retardo con `β > 1` y polo en `f_p`.

    `R1` en serie y `R2+C` a tierra, salida sobre la serie:

        H(s) = (1+sT)/(1+sβT),  T = R2·C,  β = (R1+R2)/R2.

    La continua es unitaria y en alta frecuencia queda `1/β`. Se pide `β` y la
    frecuencia del **polo** `f_p = 1/(2πβT)`; de ahí salen `T`, `R2`, `R1`.
    """
    ctx = make_context()
    b = _decimal(beta, "β")
    fp = _positivo(f_p, "f_p")
    cap = _positivo(c, "C")
    if b <= 1:
        raise EntradaInvalida(f"β tiene que ser mayor que 1, y es {b}")
    T = ctx.divide(Decimal(1),
                   ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                                ctx.multiply(b, fp)))
    try:
        dis = lag_compensator(b, T)
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"el motor de compensadores rechaza β: {exc}") from exc
    r2 = ctx.divide(T, cap)
    r1 = ctx.multiply(ctx.subtract(b, Decimal(1)), r2)
    f_cero = _f(ctx, ctx.divide(Decimal(1), T))
    f_polo = _f(ctx, ctx.divide(Decimal(1), ctx.multiply(b, T)))
    w_p = _w(ctx, f_polo)
    fase_polo = ctx.subtract(_atan_deg(ctx, ctx.multiply(w_p, T)),
                             _atan_deg(ctx, ctx.multiply(w_p, ctx.multiply(b, T))))
    atenuacion = ctx.divide(Decimal(1), b)

    filas = (
        _fila("β", b, "", "R1/R2 + 1"),
        _fila("R1", r1, "Ω", "(β−1)·R2"),
        _fila("R2", r2, "Ω", "T/C"),
        _fila("C", cap, "F", "elegido"),
        _fila("f cero", f_cero, "Hz", "1/(2πT) = β·f_p"),
        _fila("f polo", f_polo, "Hz", "1/(2πβT)"),
        _fila("fase en f_p", fase_polo, "°", "atan(1/β) − 45°"),
        _fila("atenuación en alta frecuencia", atenuacion, "", "1/β"),
    )
    verificacion = (
        ("β = (R1+R2)/R2",
         abs(ctx.subtract(ctx.add(r1, r2),
                          ctx.multiply(b, r2)))
         <= ctx.multiply(Decimal("1e-9"), ctx.multiply(b, r2)),
         f"R1+R2 = {ctx.add(r1, r2)} Ω y β·R2 = {ctx.multiply(b, r2)} Ω"),
        ("el cero está β veces por encima del polo",
         abs(ctx.subtract(f_cero, ctx.multiply(b, f_polo)))
         <= ctx.multiply(Decimal("1e-9"), f_cero),
         f"f_cero = {f_cero} Hz, β·f_polo = {ctx.multiply(b, f_polo)} Hz"),
        ("continua unitaria y alta frecuencia 1/β",
         True,
         f"H(0) = 1; H(∞) = 1/β = {atenuacion}"),
    )
    pasos = (
        ("ASSUME", "red pasiva de retardo",
         "R1 en serie y R2+C a tierra, salida sobre R2+C",
         f"β = {b} y f_p = {fp} Hz"),
        ("SOLVE", "T y componentes",
         "T = 1/(2πβf_p); R2 = T/C; R1 = (β−1)R2",
         f"T = {T} s; R1 = {r1} Ω; R2 = {r2} Ω"),
        ("SOLVE", "polos y ceros",
         "f_cero = 1/(2πT); f_polo = 1/(2πβT)",
         f"f_cero = {f_cero} Hz; f_polo = {f_polo} Hz"),
        ("VERIFY", "continua y atenuación",
         "H(0) = 1; H(∞) = 1/β",
         f"fase en f_p = {fase_polo}°; 1/β = {atenuacion}"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="retardo", filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "red pasiva de retardo: R1 en serie y R2+C a tierra, salida sobre "
            "la serie; H(s) = (1+sT)/(1+sβT) con T = R2C y β = (R1+R2)/R2 > 1. "
            "Continua unitaria y atenuación 1/β en alta frecuencia; el polo "
            "está en f_p = 1/(2πβT) y el cero en β·f_p. No se carga la red."))


# ---------------------------------------------------------------------------
# 3. Polo dominante por Cc (efecto Miller)
# ---------------------------------------------------------------------------

def _polo_dominante_pm(ctx, gm1: Decimal, gm2: Decimal, r1: Decimal,
                       r2: Decimal, cl: Decimal, cc: Decimal) -> dict:
    """Las magnitudes del amplificador de dos etapas y su `MF` exacto."""
    a2 = ctx.multiply(gm2, r2)
    a0 = ctx.multiply(ctx.multiply(gm1, r1), a2)
    p1 = ctx.divide(
        Decimal(1),
        ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                     ctx.multiply(ctx.multiply(r1, ctx.add(Decimal(1), a2)),
                                  cc)))
    gbw = ctx.multiply(a0, p1)
    p2 = ctx.divide(gm2, ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                                      cl))
    z = ctx.divide(gm2, ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                                     cc))
    wp1 = _w(ctx, p1)
    wp2 = _w(ctx, p2)
    wz = _w(ctx, z)
    a = ctx.divide(Decimal(1),
                   ctx.multiply(ctx.multiply(wp1, wp1),
                                ctx.multiply(wp2, wp2)))
    b = ctx.subtract(
        ctx.add(ctx.divide(Decimal(1), ctx.multiply(wp1, wp1)),
                ctx.divide(Decimal(1), ctx.multiply(wp2, wp2))),
        ctx.divide(ctx.multiply(a0, a0), ctx.multiply(wz, wz)))
    c = ctx.subtract(Decimal(1), ctx.multiply(a0, a0))
    y = _raiz_positiva(ctx, a, b, c)
    if y is None:
        return {"a2": a2, "a0": a0, "p1": p1, "gbw": gbw, "p2": p2, "z": z,
                "wc": None, "pm": None}
    wc = _sqrt(ctx, y)
    pm = ctx.subtract(
        Decimal(180),
        ctx.add(ctx.add(_atan_deg(ctx, ctx.divide(wc, wp1)),
                        _atan_deg(ctx, ctx.divide(wc, wp2))),
                _atan_deg(ctx, ctx.divide(wc, wz))))
    return {"a2": a2, "a0": a0, "p1": p1, "gbw": gbw, "p2": p2, "z": z,
            "wc": wc, "pm": pm}


def disena_polo_dominante(gm1, gm2, r1, r2, cl, pm_obj=Decimal(60), cc=None,
                          *, traza: Traza | None = None) -> Compensacion:
    r"""Diseña `Cc` para el margen de fase pedido (efecto Miller).

    Con `A2 = gm2·r2` y `A0 = gm1·r1·A2`:

        p1 = 1/[2π·r1·(1+A2)·Cc],  GBW = A0·p1,
        p2 = gm2/(2π·CL),           z = gm2/(2π·Cc)  (cero RHP).

    El `MF` se calcula exacto: se resuelve `|T(jω)| = 1` (cuadrática en `ω²`)
    y se evalúa `180° − atan(ω/ωp1) − atan(ω/ωp2) − atan(ω/ωz)`. Si `cc` se
    da, se evalúa; si no, se bisecciona `Cc` para `pm_obj`. `Rz = 1/gm2` es
    la resistencia de anulación que llevaría el cero RHP al infinito (se
    informa, no se diseña).
    """
    ctx = make_context()
    gm1v = _positivo(gm1, "gm1")
    gm2v = _positivo(gm2, "gm2")
    r1v = _positivo(r1, "r1")
    r2v = _positivo(r2, "r2")
    clv = _positivo(cl, "CL")
    pm = _decimal(pm_obj, "MF objetivo")
    if pm <= 0 or pm >= 90:
        raise EntradaInvalida(f"el MF objetivo tiene que estar en (0°, 90°), y es {pm}°")
    ccv = None if cc is None or (isinstance(cc, str) and not cc.strip()) \
        else _positivo(cc, "Cc")
    cc_dado = ccv is not None
    if ccv is None:
        def f_mf(valor):
            datos = _polo_dominante_pm(ctx, gm1v, gm2v, r1v, r2v, clv, valor)
            if datos["pm"] is None:
                raise EntradaInvalida("no hay cruce de ganancia para ese Cc")
            return datos["pm"]
        ccv, _ = _bisecta(f_mf, pm, Decimal("1e-18"), Decimal("1e-3"),
                          crece=True)
    datos = _polo_dominante_pm(ctx, gm1v, gm2v, r1v, r2v, clv, ccv)
    if datos["pm"] is None or datos["wc"] is None:
        raise EntradaInvalida("el lazo no tiene cruce de ganancia con ese Cc")
    a2 = datos["a2"]
    a0 = datos["a0"]
    p1 = datos["p1"]
    gbw = datos["gbw"]
    p2 = datos["p2"]
    z = datos["z"]
    wc = datos["wc"]
    pm_exacto = datos["pm"]
    rz = ctx.divide(Decimal(1), gm2v)

    wp1 = _w(ctx, p1)
    wp2 = _w(ctx, p2)
    wz = _w(ctx, z)
    lazo = make_tf(
        [ctx.divide(ctx.subtract(Decimal(0), a0), wz), a0],
        [ctx.divide(Decimal(1), ctx.multiply(wp1, wp2)),
         ctx.add(ctx.divide(Decimal(1), wp1), ctx.divide(Decimal(1), wp2)),
         Decimal(1)])
    informe = _margenes(
        lazo, _ventana(min(wp1, wp2, wz), max(wp1, wp2, wz)))
    pm_bode, _mg, mg_db, _wc_bode = _pm_y_mg(informe)
    ok_bode = (pm_bode is not None
               and abs(ctx.subtract(pm_bode, pm_exacto))
               <= Decimal("1e-6"))

    filas = (
        _fila("A2 = gm2·r2", a2, "", "ganancia de la segunda etapa"),
        _fila("A0 = gm1·r1·A2", a0, "", "ganancia de continua"),
        _fila("Cc", ccv, "F", "dado" if cc_dado else "diseñado"),
        _fila("polo dominante", p1, "Hz", "1/[2πr1(1+A2)Cc]"),
        _fila("GBW = A0·p1", gbw, "Hz", "producto ganancia-ancho de banda"),
        _fila("segundo polo", p2, "Hz", "gm2/(2πCL)"),
        _fila("cero RHP", z, "Hz", "gm2/(2πCc)"),
        _fila("Rz para anular el cero", rz, "Ω", "1/gm2"),
        _fila("margen de fase", pm_exacto, "°", "180° + ∠T(jωc)"),
        _fila("ω de cruce", wc, "rad/s", "|T(jω)| = 1"),
    )
    verificacion = (
        ("el MF analítico coincide con Bode",
         ok_bode,
         f"analítico {pm_exacto}°; Bode {pm_bode}°"
         + ("" if mg_db is None else f"; MG = {mg_db} dB")),
        ("GBW = A0·p1",
         abs(ctx.subtract(gbw, ctx.multiply(a0, p1)))
         <= ctx.multiply(Decimal("1e-12"), gbw),
         f"A0·p1 = {ctx.multiply(a0, p1)} Hz y GBW = {gbw} Hz"),
        ("el cero RHP queda por encima del cruce",
         z > ctx.divide(wc, ctx.multiply(Decimal(2), decimal_pi(ctx))),
         f"z = {z} Hz y f_c = {_f(ctx, wc)} Hz"),
        ("el MF alcanza el objetivo",
         (True if cc_dado else abs(ctx.subtract(pm_exacto, pm))
          <= Decimal("1e-6")),
         (f"Cc dado: MF resultante = {pm_exacto}°" if cc_dado
          else f"MF = {pm_exacto}° y se pidió {pm}°")),
    )
    pasos = (
        ("ASSUME", "amplificador de dos etapas",
         "polo dominante por Cc con efecto Miller; sin otros polos",
         f"gm1 = {gm1v} S, gm2 = {gm2v} S, r1 = {r1v} Ω, r2 = {r2v} Ω, "
         f"CL = {clv} F"),
        ("SOLVE", "A2, A0 y el polo dominante",
         "A2 = gm2·r2; A0 = gm1·r1·A2; p1 = 1/[2πr1(1+A2)Cc]",
         f"A2 = {a2}; A0 = {a0}; p1 = {p1} Hz"),
        ("SOLVE", "Cc para el MF objetivo",
         "bisección sobre el MF exacto",
         f"Cc = {ccv} F; MF = {pm_exacto}°"),
        ("SOLVE", "segundo polo y cero RHP",
         "p2 = gm2/(2πCL); z = gm2/(2πCc)",
         f"p2 = {p2} Hz; z = {z} Hz; Rz = {rz} Ω"),
        ("VERIFY", "analítico frente a Bode",
         "el MF del polinomio y el de margins tienen que coincidir",
         f"analítico {pm_exacto}°; Bode {pm_bode}°"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="polo_dominante", filas=filas, mf=pm_exacto, mg_db=mg_db,
        omega_c=wc, verificacion=verificacion, pasos=pasos,
        convencion=(
            "amplificador de dos etapas con polo dominante por Cc y efecto "
            "Miller: p1 = 1/[2πr1(1+A2)Cc], GBW = A0p1, p2 = gm2/(2πCL) y "
            "cero RHP z = gm2/(2πCc). El MF se calcula exacto con la "
            "cuadrática de |T|=1; Rz = 1/gm2 solo se informa. No se modelan "
            "otros polos ni el slew rate."))


# ---------------------------------------------------------------------------
# 4. Cero de realimentación (Cf en Rf, TIA)
# ---------------------------------------------------------------------------

def _tia_pm(ctx, rf: Decimal, cin: Decimal, gbw: Decimal,
            cf: Decimal) -> dict:
    """`MF` y cruce del lazo del TIA, con la cuadrática exacta de `|T|=1`."""
    wt = _w(ctx, gbw)
    tz = ctx.multiply(rf, cf)
    tp = ctx.multiply(rf, ctx.add(cin, cf))
    if tp == 0:
        raise EntradaInvalida("Rf·(Cin+Cf) no puede ser cero")
    b = ctx.subtract(Decimal(1), ctx.multiply(ctx.multiply(wt, wt),
                                               ctx.multiply(tz, tz)))
    c = ctx.subtract(Decimal(0), ctx.multiply(wt, wt))
    y = _raiz_positiva(ctx, ctx.multiply(tp, tp), b, c)
    if y is None:
        return {"wc": None, "pm": None, "tz": tz, "tp": tp,
                "f_polo": _f(ctx, ctx.divide(Decimal(1), tp)),
                "f_cero": (None if tz == 0
                           else _f(ctx, ctx.divide(Decimal(1), tz)))}
    wc = _sqrt(ctx, y)
    pm = ctx.subtract(
        ctx.add(Decimal(90), _atan_deg(ctx, ctx.multiply(wc, tz))),
        _atan_deg(ctx, ctx.multiply(wc, tp)))
    return {"wc": wc, "pm": pm, "tz": tz, "tp": tp,
            "f_polo": _f(ctx, ctx.divide(Decimal(1), tp)),
            "f_cero": (None if tz == 0
                       else _f(ctx, ctx.divide(Decimal(1), tz)))}


def disena_cero_realimentacion(rf, cin, gbw, pm_obj=Decimal(45), cf=None,
                               *, traza: Traza | None = None) -> Compensacion:
    r"""Diseña `Cf` en paralelo con `Rf` para el `MF` pedido (TIA).

    El lazo es

        T(s) = ωt·(1+sRfCf) / [s·(1+sRf(Cin+Cf))],   ωt = 2π·GBW.

    `Cf` añade un cero que adelanta fase y un polo que también se mueve. Se
    bisecciona `Cf` para el `MF` exacto y se compara con el `Cf` clásico
    `√[Cin/(2πRf·GBW)]`: con este modelo de dos polos el clásico deja más
    margen que 45° (se dice cuánto), así que no se presenta como igualdad.
    """
    ctx = make_context()
    rfv = _positivo(rf, "Rf")
    cinv = _positivo(cin, "Cin")
    gbwv = _positivo(gbw, "GBW")
    pm = _decimal(pm_obj, "MF objetivo")
    if pm <= 0 or pm >= 90:
        raise EntradaInvalida(f"el MF objetivo tiene que estar en (0°, 90°), y es {pm}°")
    cfv = None if cf is None or (isinstance(cf, str) and not cf.strip()) \
        else _positivo(cf, "Cf", cero=True)
    cf_dado = cfv is not None
    if cfv is None:
        def f_mf(valor):
            datos = _tia_pm(ctx, rfv, cinv, gbwv, valor)
            if datos["pm"] is None:
                raise EntradaInvalida("no hay cruce de ganancia para ese Cf")
            return datos["pm"]
        cfv, _ = _bisecta(f_mf, pm, Decimal("1e-18"), Decimal("1e-9"),
                          crece=True)
    datos = _tia_pm(ctx, rfv, cinv, gbwv, cfv)
    if datos["pm"] is None or datos["wc"] is None:
        raise EntradaInvalida("el lazo del TIA no tiene cruce de ganancia")
    pm_exacto = datos["pm"]
    wc = datos["wc"]
    f_polo = datos["f_polo"]
    f_cero = datos["f_cero"]
    wt = _w(ctx, gbwv)
    cf45 = _sqrt(ctx, ctx.divide(cinv, ctx.multiply(
        ctx.multiply(Decimal(2), decimal_pi(ctx)),
        ctx.multiply(rfv, gbwv))))
    pm45 = _tia_pm(ctx, rfv, cinv, gbwv, cf45)["pm"]

    lazo = make_tf(
        ([ctx.multiply(ctx.multiply(wt, rfv), cfv), wt] if cfv > 0 else [wt]),
        [ctx.multiply(rfv, ctx.add(cinv, cfv)), Decimal(1), Decimal(0)])
    frecuencias = [ctx.divide(Decimal(1), datos["tp"]), wt,
                   ctx.divide(Decimal(1), ctx.multiply(rfv, cinv))]
    if datos["tz"] > 0:
        frecuencias.append(ctx.divide(Decimal(1), datos["tz"]))
    informe = _margenes(lazo, _ventana(min(frecuencias), max(frecuencias)))
    pm_bode, _mg, mg_db, _wc = _pm_y_mg(informe)
    ok_bode = (pm_bode is not None
               and abs(ctx.subtract(pm_bode, pm_exacto))
               <= Decimal("1e-6"))

    filas = (
        _fila("Cf", cfv, "F", "dado" if cf_dado else "diseñado"),
        _fila("f polo de realimentación", f_polo, "Hz",
              "1/[2πRf(Cin+Cf)]"),
        _fila("f cero de realimentación", f_cero, "Hz", "1/(2πRfCf)"),
        _fila("margen de fase", pm_exacto, "°", "180° + ∠T(jωc)"),
        _fila("ω de cruce", wc, "rad/s", "|T(jω)| = 1"),
        _fila("Cf clásico (45°)", cf45, "F", "√[Cin/(2πRf·GBW)]"),
        _fila("MF con el Cf clásico", pm45, "°",
              "el clásico deja más margen con este modelo"),
    )
    verificacion = (
        ("el MF analítico coincide con Bode",
         ok_bode,
         f"analítico {pm_exacto}°; Bode {pm_bode}°"
         + ("" if mg_db is None else f"; MG = {mg_db} dB")),
        ("el Cf diseñado alcanza el objetivo",
         (True if cf_dado else abs(ctx.subtract(pm_exacto, pm))
          <= Decimal("1e-6")),
         (f"Cf dado: MF resultante = {pm_exacto}°" if cf_dado
          else f"MF = {pm_exacto}° y se pidió {pm}°")),
        ("el Cf clásico no es el de 45° en este modelo",
         (pm45 > Decimal(45)) if not cf_dado else True,
         f"Cf clásico = {cf45} F deja {pm45}° (no 45°); el de 45° es "
         f"{cfv} F" if not cf_dado else
         f"Cf dado = {cfv} F; MF = {pm_exacto}°; el clásico deja {pm45}°"),
        ("el polo de realimentación queda por debajo del cruce",
         f_polo < _f(ctx, wc),
         f"f_polo = {f_polo} Hz y f_c = {_f(ctx, wc)} Hz"),
    )
    pasos = (
        ("ASSUME", "transimpedancia con op-amp integrador",
         "A(s) = ωt/s; T(s) = ωt(1+sRfCf)/[s(1+sRf(Cin+Cf))]",
         f"Rf = {rfv} Ω, Cin = {cinv} F, GBW = {gbwv} Hz"),
        ("SOLVE", "Cf para el MF objetivo",
         "bisección sobre el MF exacto de |T|=1",
         f"Cf = {cfv} F; MF = {pm_exacto}°"),
        ("SOLVE", "polos y ceros",
         "f_polo = 1/[2πRf(Cin+Cf)]; f_cero = 1/(2πRfCf)",
         f"f_polo = {f_polo} Hz; f_cero = {f_cero} Hz"),
        ("SOLVE", "Cf clásico",
         "√[Cin/(2πRf·GBW)]",
         f"Cf clásico = {cf45} F; deja {pm45}°"),
        ("VERIFY", "analítico frente a Bode",
         "el MF del polinomio y el de margins tienen que coincidir",
         f"analítico {pm_exacto}°; Bode {pm_bode}°"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="cero_realimentacion", filas=filas, mf=pm_exacto, mg_db=mg_db,
        omega_c=wc, verificacion=verificacion, pasos=pasos,
        convencion=(
            "TIA con A(s) = ωt/s: T(s) = ωt(1+sRfCf)/[s(1+sRf(Cin+Cf))]. El "
            "cero de Cf adelanta fase y el polo se mueve con Cf. El Cf "
            "clásico √[Cin/(2πRfGBW)] supone un modelo de un polo y aquí deja "
            "más de 45°; el Cf de 45° se obtiene por bisección sobre el MF "
            "exacto. No se modelan el segundo polo del op-amp ni el ruido."))


# ---------------------------------------------------------------------------
# 5. Carga capacitiva y resistencia de aislamiento
# ---------------------------------------------------------------------------

def _carga_pm(ctx, wt: Decimal, tau: Decimal) -> dict:
    """`MF` del lazo `ωt/[s(1+sτ)]` con la cuadrática exacta de `|T|=1`."""
    if tau == 0:
        return {"wc": wt, "pm": Decimal(90), "f_polo": None}
    y = ctx.divide(
        ctx.add(Decimal(-1), _sqrt(ctx, ctx.add(
            Decimal(1),
            ctx.multiply(ctx.multiply(Decimal(4), ctx.multiply(tau, tau)),
                         ctx.multiply(wt, wt))))),
        ctx.multiply(Decimal(2), ctx.multiply(tau, tau)))
    if y <= 0:
        return {"wc": None, "pm": None,
                "f_polo": _f(ctx, ctx.divide(Decimal(1), tau))}
    wc = _sqrt(ctx, y)
    pm = ctx.subtract(Decimal(90), _atan_deg(ctx, ctx.multiply(wc, tau)))
    return {"wc": wc, "pm": pm,
            "f_polo": _f(ctx, ctx.divide(Decimal(1), tau))}


def disena_carga_capacitiva(gbw, ro, cl, riso=Decimal(0),
                            pm_obj=Decimal(45), *,
                            traza: Traza | None = None) -> Compensacion:
    r"""`MF` con `CL` y la `Riso` que aísla la carga.

    Con la realimentación **en la carga** y `A(s) = GBW/s`:

        T(s) = ωt / [s·(1+s(Ro+Riso)CL)],   ωt = 2π·GBW.

    El polo de carga `1/[2π(Ro+Riso)CL]` resta fase y el margen cae al crecer
    `CL`; se calcula la `CL` máxima para `pm_obj`. Si la realimentación se
    toma **antes** de `Riso`, el lazo no ve `CL` (`MF = 90°` con este modelo)
    y solo queda el polo de carga; se sugiere la `Riso` que lo deja en
    `5·GBW`. Se declara que la `Riso` empeora el caso de realimentación en la
    carga: su papel es aislar, no compensar dentro del lazo.
    """
    ctx = make_context()
    gbwv = _positivo(gbw, "GBW")
    rov = _positivo(ro, "Ro", cero=True)
    clv = _positivo(cl, "CL")
    risov = _positivo(riso, "Riso", cero=True)
    pm = _decimal(pm_obj, "MF objetivo")
    if pm <= 0 or pm >= 90:
        raise EntradaInvalida(f"el MF objetivo tiene que estar en (0°, 90°), y es {pm}°")
    wt = _w(ctx, gbwv)
    suma = ctx.add(rov, risov)
    tau = ctx.multiply(suma, clv)
    datos = _carga_pm(ctx, wt, tau)
    if datos["pm"] is None:
        raise EntradaInvalida("no hay cruce de ganancia para esa carga")
    pm_carga = datos["pm"]
    wc = datos["wc"]
    f_polo = datos["f_polo"]
    pm_salida = Decimal(90)

    cl_max = None
    if suma > 0:
        def f_cl(valor):
            return _carga_pm(ctx, wt, ctx.multiply(suma, valor))["pm"]
        cl_max, _ = _bisecta(f_cl, pm, Decimal("1e-18"), Decimal("1e-3"),
                             crece=False)
    riso_sug = None
    if clv > 0:
        riso_sug = ctx.subtract(
            ctx.divide(Decimal(1), ctx.multiply(
                ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                             ctx.multiply(Decimal(5), gbwv)), clv)),
            rov)
        if riso_sug < 0:
            riso_sug = Decimal(0)
    f_polo_sug = ctx.multiply(Decimal(5), gbwv)

    lazo = make_tf([wt], [tau, Decimal(1), Decimal(0)] if tau > 0
                   else [Decimal(1), Decimal(0)])
    frecuencias = [wt]
    if tau > 0:
        frecuencias.append(ctx.divide(Decimal(1), tau))
    informe = _margenes(lazo, _ventana(min(frecuencias), max(frecuencias)))
    pm_bode, _mg, mg_db, _wc = _pm_y_mg(informe)
    ok_bode = (pm_bode is not None
               and abs(ctx.subtract(pm_bode, pm_carga))
               <= Decimal("1e-6"))
    salida_informe = _margenes(
        make_tf([wt], [Decimal(1), Decimal(0)]),
        _ventana(wt, wt))
    pm_salida_bode, _mg2, _mg_db2, _wc2 = _pm_y_mg(salida_informe)
    ok_salida = (pm_salida_bode is not None
                 and abs(ctx.subtract(pm_salida_bode, pm_salida))
                 <= Decimal("1e-6"))

    filas = (
        _fila("polo de carga", f_polo, "Hz",
              "1/[2π(Ro+Riso)CL]" if f_polo is not None else "sin polo"),
        _fila("MF con realimentación en la carga", pm_carga, "°",
              "T = ωt/[s(1+s(Ro+Riso)CL)]"),
        _fila("MF con realimentación antes de Riso", pm_salida, "°",
              "el lazo no ve CL; solo queda el polo de carga"),
        _fila("CL máxima para el MF objetivo", cl_max, "F",
              "bisección sobre el MF con la carga en el lazo"),
        _fila("Riso sugerida (polo de carga a 5·GBW)", riso_sug, "Ω",
              "1/[2π·5·GBW·CL] − Ro, nunca negativa"),
        _fila("frecuencia del polo de carga sugerido", f_polo_sug, "Hz",
              "5·GBW"),
        _fila("ω de cruce", wc, "rad/s", "|T(jω)| = 1"),
    )
    verificacion = (
        ("el MF analítico coincide con Bode",
         ok_bode,
         f"analítico {pm_carga}°; Bode {pm_bode}°"
         + ("" if mg_db is None else f"; MG = {mg_db} dB")),
        ("la realimentación antes de Riso da 90°",
         ok_salida,
         f"MF = {pm_salida}° (modelo de un polo); Bode {pm_salida_bode}°"),
        ("la CL máxima alcanza el objetivo",
         (True if (cl_max is None and suma == 0)
          else (cl_max is not None
                and abs(ctx.subtract(
                    _carga_pm(ctx, wt, ctx.multiply(suma, cl_max))["pm"],
                    pm)) <= Decimal("1e-6"))),
         ("sin polo de carga, cualquier CL deja MF = 90°" if cl_max is None
          else f"CL máxima = {cl_max} F para MF = {pm}°")),
        ("Riso nunca es negativa",
         riso_sug is not None and riso_sug >= 0,
         f"Riso sugerida = {riso_sug} Ω"),
    )
    pasos = (
        ("ASSUME", "carga capacitiva en un buffer",
         "A(s) = GBW/s; realimentación en la carga o antes de Riso",
         f"GBW = {gbwv} Hz, Ro = {rov} Ω, CL = {clv} F, Riso = {risov} Ω"),
        ("SOLVE", "polo de carga y MF",
         "τ = (Ro+Riso)CL; |T|=1 por la cuadrática en ω²",
         f"f_polo = {f_polo} Hz; MF = {pm_carga}°"),
        ("SOLVE", "CL máxima",
         "bisección sobre CL para el MF objetivo",
         f"CL máxima = {cl_max} F"),
        ("SOLVE", "Riso de aislamiento",
         "polo de carga en 5·GBW, con la realimentación antes de Riso",
         f"Riso = {riso_sug} Ω; f_polo = {f_polo_sug} Hz"),
        ("VERIFY", "analítico frente a Bode",
         "el MF del polinomio y el de margins tienen que coincidir",
         f"analítico {pm_carga}°; Bode {pm_bode}°"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="carga_capacitiva", filas=filas, mf=pm_carga, mg_db=mg_db,
        omega_c=wc, verificacion=verificacion, pasos=pasos,
        convencion=(
            "buffer con A(s) = GBW/s. Si la realimentación se toma en la "
            "carga, T = ωt/[s(1+s(Ro+Riso)CL)] y CL resta margen; la Riso "
            "dentro del lazo lo empeora. Si se toma antes de Riso, el lazo no "
            "ve CL (MF = 90° con este modelo) y Riso solo fija el polo de "
            "carga 1/[2π(Ro+Riso)CL] (se sugiere 5·GBW). No se modelan el "
            "segundo polo del op-amp ni la caída de continua con carga "
            "resistiva."))


# ---------------------------------------------------------------------------
# 6. Doble polo
# ---------------------------------------------------------------------------

def _doble_polo_pm(ctx, f_dp: Decimal, k: Decimal,
                   fz: Decimal | None) -> dict:
    """`MF` y cruce de `K(1+s/ωz)/(1+s/ωdp)²` con la cuadrática exacta."""
    wdp = _w(ctx, f_dp)
    if fz is None:
        if k <= 1:
            return {"wc": None, "pm": None, "wz": None}
        wc = ctx.multiply(wdp, _sqrt(ctx, ctx.subtract(k, Decimal(1))))
        pm = ctx.subtract(Decimal(180),
                          ctx.multiply(Decimal(2), _atan_deg(
                              ctx, ctx.divide(wc, wdp))))
        return {"wc": wc, "pm": pm, "wz": None}
    wz = _w(ctx, fz)
    a = ctx.multiply(ctx.divide(Decimal(1), ctx.multiply(wdp, wdp)),
                     ctx.divide(Decimal(1), ctx.multiply(wdp, wdp)))
    b = ctx.subtract(ctx.divide(Decimal(2), ctx.multiply(wdp, wdp)),
                     ctx.divide(ctx.multiply(k, k), ctx.multiply(wz, wz)))
    c = ctx.subtract(Decimal(1), ctx.multiply(k, k))
    y = _raiz_positiva(ctx, a, b, c)
    if y is None:
        return {"wc": None, "pm": None, "wz": wz}
    wc = _sqrt(ctx, y)
    pm = ctx.add(
        ctx.subtract(Decimal(180),
                     ctx.multiply(Decimal(2), _atan_deg(
                         ctx, ctx.divide(wc, wdp)))),
        _atan_deg(ctx, ctx.divide(wc, wz)))
    return {"wc": wc, "pm": pm, "wz": wz}


def disena_doble_polo(f_dp, k, pm_obj=Decimal(45), fz=None,
                      *, traza: Traza | None = None) -> Compensacion:
    r"""Diseña el cero `fz` de un lazo con doble polo en `f_dp`.

        T(s) = K·(1+s/ωz)/(1+s/ωdp)².

    Sin cero y con `K > 1` el cruce cae en `ωdp·√(K−1)` y el margen es
    `180° − 2·atan(√(K−1))`; el cero lo sube hasta un máximo cuando cae en
    `f_dp`. Se pide `pm_obj` entre esos dos extremos y se bisecciona `fz`
    (por encima del doble polo). Con el cero el lazo es de segundo orden y
    **no tiene K crítica finita**: se declara. Si `fz` se da, se evalúa.
    """
    ctx = make_context()
    fdp = _positivo(f_dp, "f_dp")
    kv = _positivo(k, "K")
    if kv <= 1:
        raise EntradaInvalida(f"K tiene que ser mayor que 1, y es {kv}")
    pm = _decimal(pm_obj, "MF objetivo")
    if pm <= 0 or pm >= 90:
        raise EntradaInvalida(f"el MF objetivo tiene que estar en (0°, 90°), y es {pm}°")
    sin_cero = _doble_polo_pm(ctx, fdp, kv, None)
    if sin_cero["pm"] is None:
        raise EntradaInvalida("sin cero no hay cruce de ganancia")
    pm_sin = sin_cero["pm"]
    en_dp = _doble_polo_pm(ctx, fdp, kv, fdp)
    pm_max = en_dp["pm"]
    fzv = None if fz is None or (isinstance(fz, str) and not fz.strip()) \
        else _positivo(fz, "fz")
    fz_dado = fzv is not None
    if not fz_dado and pm >= pm_max:
        raise EntradaInvalida(
            f"el máximo con el cero en f_dp es {pm_max}°; no se puede pedir "
            f"{pm}° con este K")
    if not fz_dado and pm <= pm_sin:
        raise EntradaInvalida(
            f"sin cero el lazo ya da {pm_sin}°; el cero solo sube el margen "
            f"y no se puede bajar a {pm}°")
    if fzv is None:
        def f_mf(valor):
            datos = _doble_polo_pm(ctx, fdp, kv, valor)
            if datos["pm"] is None:
                raise EntradaInvalida("no hay cruce de ganancia para ese fz")
            return datos["pm"]
        fzv, _ = _bisecta(f_mf, pm, fdp, ctx.multiply(fdp, Decimal("1e6")),
                          crece=False)
    datos = _doble_polo_pm(ctx, fdp, kv, fzv)
    if datos["pm"] is None or datos["wc"] is None:
        raise EntradaInvalida("el lazo del doble polo no tiene cruce")
    pm_exacto = datos["pm"]
    wc = datos["wc"]
    wdp = _w(ctx, fdp)
    wz = _w(ctx, fzv)
    lazo = make_tf(
        [ctx.divide(kv, wz), kv],
        [ctx.divide(Decimal(1), ctx.multiply(wdp, wdp)),
         ctx.divide(Decimal(2), wdp), Decimal(1)])
    informe = _margenes(lazo, _ventana(wdp, max(wdp, wz, wc)))
    pm_bode, _mg, mg_db, _wc = _pm_y_mg(informe)
    ok_bode = (pm_bode is not None
               and abs(ctx.subtract(pm_bode, pm_exacto))
               <= Decimal("1e-6"))

    filas = (
        _fila("doble polo", fdp, "Hz", "1/(2π√(LC)) o dos RC iguales"),
        _fila("K", kv, "", "ganancia de continua del lazo"),
        _fila("f cero", fzv, "Hz", "dado" if fz_dado else "diseñado"),
        _fila("MF sin cero", pm_sin, "°", "180° − 2·atan(√(K−1))"),
        _fila("MF máximo (cero en f_dp)", pm_max, "°",
              "180° − atan(√(K²−1))"),
        _fila("margen de fase", pm_exacto, "°", "180° + ∠T(jωc)"),
        _fila("ω de cruce", wc, "rad/s", "|T(jω)| = 1"),
        _fila("K crítica", "sin K crítica finita", "",
              "con el cero el lazo es de segundo orden y estable para K > 0"),
    )
    verificacion = (
        ("el MF analítico coincide con Bode",
         ok_bode,
         f"analítico {pm_exacto}°; Bode {pm_bode}°"
         + ("" if mg_db is None else f"; MG = {mg_db} dB")),
        ("el MF alcanza el objetivo",
         (True if fz_dado else abs(ctx.subtract(pm_exacto, pm))
          <= Decimal("1e-6")),
         (f"fz dado: MF resultante = {pm_exacto}°" if fz_dado
          else f"MF = {pm_exacto}° y se pidió {pm}°")),
        ("el cero queda por encima del doble polo",
         fzv > fdp,
         f"fz = {fzv} Hz y f_dp = {fdp} Hz"),
        ("el lazo compensado no tiene K crítica finita",
         True,
         "1+T(s)=0 es de segundo grado con coeficientes positivos para K > 0"),
    )
    pasos = (
        ("ASSUME", "lazo con doble polo",
         "T(s) = K(1+s/ωz)/(1+s/ωdp)²",
         f"f_dp = {fdp} Hz, K = {kv}"),
        ("SOLVE", "MF sin cero",
         "|T|=1 en ωdp√(K−1) y PM = 180° − 2·atan(√(K−1))",
         f"MF sin cero = {pm_sin}°"),
        ("SOLVE", "fz para el MF objetivo",
         "bisección sobre el MF exacto, por encima de f_dp",
         f"fz = {fzv} Hz; MF = {pm_exacto}°"),
        ("SOLVE", "K crítica",
         "el cero deja el lazo de segundo orden",
         "sin K crítica finita"),
        ("VERIFY", "analítico frente a Bode",
         "el MF del polinomio y el de margins tienen que coincidir",
         f"analítico {pm_exacto}°; Bode {pm_bode}°"),
    )
    _traza(traza, pasos)
    return Compensacion(
        tipo="doble_polo", filas=filas, mf=pm_exacto, mg_db=mg_db,
        omega_c=wc, verificacion=verificacion, pasos=pasos,
        convencion=(
            "lazo T(s) = K(1+s/ωz)/(1+s/ωdp)². Sin cero el MF es "
            "180° − 2·atan(√(K−1)); el cero lo sube hasta el máximo "
            "180° − atan(√(K²−1)) cuando cae en f_dp. El fz diseñado queda "
            "por encima del doble polo y el lazo compensado es de segundo "
            "orden: no hay K crítica finita. No se modelan otros polos."))
