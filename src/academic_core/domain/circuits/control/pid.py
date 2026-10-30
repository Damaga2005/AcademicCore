"""F8-P1 PID compensators + Ziegler-Nichols tuning (NEW).

Parallel: C(s) = Kp + Ki/s + Kd s.
Ideal: C(s) = Kp (1 + 1/(Ti s) + Td s).
Series: C(s) = Kp (1 + 1/(Ti s)) (1 + Td s) (documented exact definition).
Ziegler-Nichols ultimate table with documented constants (not magic).

Sub-design resolution D-R1: a pure-derivative PID is mathematically
improper (numerator degree 2 over denominator degree 1) and therefore
cannot inhabit the proper-only TransferFunctionTF type. Compensators
live in the exact PIDController type; loop/closed-loop formation stays
exact rational arithmetic and yields proper TFs whenever the plant
provides enough relative degree. Derivative-free (P/PI) compensators
convert to TF exactly via as_tf().
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.margins import phase_crossover_bisection
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF,
    feedback,
    make_tf,
    series,
)
from academic_core.domain.engineering.math import decimal_pi, make_context


def _req_decimal(value: object, label: str) -> Decimal:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Decimal):
        out = value
    elif isinstance(value, int):
        out = Decimal(value)
    elif isinstance(value, str):
        try:
            out = Decimal(value.strip())
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/str")
    if not out.is_finite():
        raise ControlError(ControlStatus.INVALID, label + " must be finite")
    return out


@dataclass(frozen=True)
class PIDController:
    """Exact PID compensator (validation-only post-init).

    Parallel parametrisation (Kp, Ki, Kd) with the ideal/series source
    recorded in ``form`` plus (Ti, Td) when applicable. Pure-derivative
    forms are improper as rational functions; they convert to TF only
    through loop formation with a plant of sufficient relative degree.
    """

    kp: Decimal
    ki: Decimal
    kd: Decimal
    form: str = "parallel"
    ti: Decimal | None = None
    td: Decimal | None = None

    def __post_init__(self) -> None:
        for label, item in (("Kp", self.kp), ("Ki", self.ki), ("Kd", self.kd)):
            if isinstance(item, bool) or not isinstance(item, Decimal):
                raise ControlError(ControlStatus.INVALID, label + " must be Decimal")
            if not item.is_finite():
                raise ControlError(ControlStatus.INVALID, label + " must be finite")
        if self.form not in ("parallel", "ideal", "series", "ziegler-nichols"):
            raise ControlError(ControlStatus.INVALID, "unknown PID form")

    def is_proper_tf(self) -> bool:
        return self.kd == 0

    def as_tf(self) -> TransferFunctionTF:
        """Exact TF conversion (derivative-free P/PI only)."""
        if self.kd != 0:
            raise ControlError(
                ControlStatus.UNSUPPORTED,
                "pure-derivative PID is improper; form the loop with a plant instead",
            )
        return TransferFunctionTF.create((self.kp, self.ki), (Decimal(1), Decimal(0)))

    def loop_with(self, plant: TransferFunctionTF) -> TransferFunctionTF:
        """Exact loop L = C * P as a proper TF (plant must supply relative degree)."""
        if not isinstance(plant, TransferFunctionTF):
            raise ControlError(ControlStatus.INVALID, "loop formation needs a plant TF")
        from academic_core.domain.engineering.control.poly import make_polynomial

        if self.kd == 0:
            num_c = make_polynomial((self.kp, self.ki))
        else:
            num_c = make_polynomial((self.kd, self.kp, self.ki))
        den_c = make_polynomial((Decimal(1), Decimal(0)))
        num = num_c.multiply(plant.num)
        den = den_c.multiply(plant.den)
        # The proper-TF constructor re-validates: a plant without enough
        # relative degree yields INVALID here, never a silent improper loop.
        return TransferFunctionTF(num=num, den=den)

    def closed_with(self, plant: TransferFunctionTF) -> TransferFunctionTF:
        """Exact unity-feedback closed loop with this compensator."""
        return feedback(self.loop_with(plant))

    def to_dict(self) -> dict:
        return {
            "form": self.form,
            "kp": str(self.kp),
            "ki": str(self.ki),
            "kd": str(self.kd),
            "ti": "" if self.ti is None else str(self.ti),
            "td": "" if self.td is None else str(self.td),
        }


def pid_parallel(kp: object, ki: object, kd: object) -> PIDController:
    return PIDController(kp=_req_decimal(kp, "Kp"), ki=_req_decimal(ki, "Ki"),
                         kd=_req_decimal(kd, "Kd"), form="parallel")


def pid_ideal(kp: object, ti: object, td: object) -> PIDController:
    """Ideal form stored exactly as (Kp, Ki = Kp/Ti, Kd = Kp Td)."""
    p = _req_decimal(kp, "Kp")
    ti_d = _req_decimal(ti, "Ti")
    td_d = _req_decimal(td, "Td")
    if ti_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Ti > 0 required")
    if td_d < 0:
        raise ControlError(ControlStatus.INVALID, "Td >= 0 required")
    ctx = make_context()
    return PIDController(kp=p, ki=ctx.divide(p, ti_d), kd=ctx.multiply(p, td_d),
                         form="ideal", ti=ti_d, td=td_d)


def pid_series(kp: object, ti: object, td: object) -> PIDController:
    """Series form C = Kp (1 + 1/(Ti s))(1 + Td s), exact parallel equivalent."""
    p = _req_decimal(kp, "Kp")
    ti_d = _req_decimal(ti, "Ti")
    td_d = _req_decimal(td, "Td")
    if ti_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Ti > 0 required")
    if td_d < 0:
        raise ControlError(ControlStatus.INVALID, "Td >= 0 required")
    ctx = make_context()
    # Kp (Ti s + 1)(Td s + 1)/(Ti s): Ki = Kp/Ti, Kd = Kp Td, Kp' = Kp(1 + Td/Ti).
    kp_eff = ctx.multiply(p, ctx.add(Decimal(1), ctx.divide(td_d, ti_d)))
    ki_eff = ctx.divide(p, ti_d)
    kd_eff = ctx.multiply(p, td_d)
    return PIDController(kp=kp_eff, ki=ki_eff, kd=kd_eff,
                         form="series", ti=ti_d, td=td_d)


ZN_TABLE = {
    "P": {"kp": "0.5", "ti": "", "td": ""},
    "PI": {"kp": "0.45", "ti": "Tu/1.2", "td": ""},
    "PID": {"kp": "0.6", "ti": "Tu/2", "td": "Tu/8"},
}


@dataclass(frozen=True)
class ZieglerNicholsResult:
    kind: str
    kp: str
    ti: str
    td: str
    ki: str
    kd: str
    compensator: PIDController


def ziegler_nichols(ku: object, tu: object, kind: str) -> ZieglerNicholsResult:
    """Classic Z-N ultimate table (documented constants, Routh-derived Ku)."""
    if kind not in ("P", "PI", "PID"):
        raise ControlError(ControlStatus.INVALID, "Z-N kind in {P, PI, PID} required")
    ku_d = _req_decimal(ku, "Ku")
    tu_d = _req_decimal(tu, "Tu")
    if ku_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Ku > 0 required")
    if tu_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Tu > 0 required")
    ctx = make_context()
    if kind == "P":
        kp = ctx.multiply(Decimal("0.5"), ku_d)
        return ZieglerNicholsResult(
            kind=kind, kp=str(kp), ti="", td="",
            ki="", kd="",
            compensator=PIDController(kp=kp, ki=Decimal(0), kd=Decimal(0),
                                      form="ziegler-nichols"),
        )
    if kind == "PI":
        kp = ctx.multiply(Decimal("0.45"), ku_d)
        ti = ctx.divide(tu_d, Decimal("1.2"))
        ki = ctx.divide(kp, ti)
        return ZieglerNicholsResult(
            kind=kind, kp=str(kp), ti=str(ti), td="",
            ki=str(ki), kd="",
            compensator=PIDController(kp=kp, ki=ki, kd=Decimal(0),
                                      form="ziegler-nichols", ti=ti),
        )
    kp = ctx.multiply(Decimal("0.6"), ku_d)
    ti = ctx.divide(tu_d, Decimal(2))
    td = ctx.divide(tu_d, Decimal(8))
    ki = ctx.divide(kp, ti)
    kd = ctx.multiply(kp, td)
    return ZieglerNicholsResult(
        kind=kind, kp=str(kp), ti=str(ti), td=str(td),
        ki=str(ki), kd=str(kd),
        compensator=PIDController(kp=kp, ki=ki, kd=kd,
                                  form="ziegler-nichols", ti=ti, td=td),
    )


@dataclass(frozen=True)
class UltimatePoint:
    ku: str
    omega_u: str
    period_u: str
    detail: str = ""


def _partes_pares(coeffs) -> tuple:
    """Parte par e impar de un polinomio, en la variable ``x = w^2``.

    Devuelve ``(A, B)`` con ``p(j·w) = A(w^2) + j·w·B(w^2)``.  Los coeficientes
    del dominio van en orden **descendente**: se recorre al revés para que los
    índices sean los grados.
    """
    par: list = []
    impar: list = []
    for k, coeficiente in enumerate(reversed(coeffs)):
        if k % 2 == 0:
            par.append(coeficiente * (Fraction(-1) ** (k // 2)))
        else:
            impar.append(coeficiente * (Fraction(-1) ** ((k - 1) // 2)))
    return par, impar


def _poly_trim(p) -> list:
    """Quita los coeficientes nulos de la cima (orden ascendente)."""
    lista = list(p)
    while lista and lista[-1] == 0:
        lista.pop()
    return lista


def _poly_add(a, b) -> list:
    largo = max(len(a), len(b))
    return _poly_trim([(a[i] if i < len(a) else Fraction(0))
                       + (b[i] if i < len(b) else Fraction(0))
                       for i in range(largo)])


def _poly_mul(a, b) -> list:
    if not a or not b:
        return []
    salida = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        if ca == 0:
            continue
        for j, cb in enumerate(b):
            salida[i + j] += ca * cb
    return _poly_trim(salida)


def _poly_eval(p, x: Fraction) -> Fraction:
    total = Fraction(0)
    for coeficiente in reversed(p):
        total = total * x + coeficiente
    return total


def _texto_polinomio(coefs, variable: str = "x") -> str:
    """Un polinomio como texto legible (``x^2 + 3·x - 2``)."""
    partes = []
    grado = len(coefs) - 1
    for i, coeficiente in enumerate(coefs):
        if coeficiente == 0:
            continue
        exponente = grado - i
        magnitud = abs(coeficiente)
        if exponente == 0:
            termino = str(magnitud)
        elif exponente == 1:
            termino = variable if magnitud == 1 else str(magnitud) + "·" + variable
        else:
            termino = (variable + "^" + str(exponente) if magnitud == 1
                       else str(magnitud) + "·" + variable + "^" + str(exponente))
        partes.append((coeficiente, termino))
    if not partes:
        return "0"
    texto = ("-" if partes[0][0] < 0 else "") + partes[0][1]
    for coeficiente, termino in partes[1:]:
        texto += (" + " if coeficiente > 0 else " - ") + termino
    return texto


def _lazo_estable(plant: TransferFunctionTF, k: Fraction) -> bool:
    """¿Es estable el lazo cerrado ``den + K·num`` con esa ganancia?

    Criterio de Hurwitz **exacto** (los determinantes de la matriz de Hurwitz,
    en `Fraction`): comprueba que el lazo es estable para una ganancia dada.
    """
    from academic_core.domain.engineering.control.poly import make_polynomial
    from academic_core.domain.engineering.control.stability import (
        hurwitz_determinants,
    )
    den = [Fraction(c) for c in plant.den.coeffs]
    num = [Fraction(c) for c in plant.num.coeffs]
    largo = max(len(den), len(num))
    # Los coeficientes van en orden descendente: el más corto se rellena por
    # delante (los términos de baja grado van al final).
    den = [Fraction(0)] * (largo - len(den)) + den
    num = [Fraction(0)] * (largo - len(num)) + num
    coeffs = [c + k * m for c, m in zip(den, num)]
    while len(coeffs) > 1 and coeffs[-1] == 0:
        coeffs.pop()
    if len(coeffs) < 2:
        return False
    if coeffs[0] == 0:
        # El polinomio del lazo pierde grado (planta impropia): el lazo no es
        # estabilizable con ganancia proporcional.
        return False
    veredicto = hurwitz_determinants(make_polynomial(coeffs))
    return bool(veredicto.all_positive and veredicto.leading_positive)


def _candidatos_margen(plant: TransferFunctionTF) -> list:
    """Los candidatos al punto crítico: ``(x, K)`` con ``x = w^2``.

    La condición de margen es ``den(j·w) + K·num(j·w) = 0``.  Separando
    partes real e imaginaria y eliminando ``K`` se obtiene un polinomio racional
    ``q(x)`` en ``x = w^2``; sus raíces dan los candidatos y
    ``K = -A_d(x)/A_n(x)`` (o ``-B_d(x)/B_n(x)``).  Todo exacto salvo la
    búsqueda de las raíces de ``q``, que es numérica.
    """
    den = [Fraction(c) for c in plant.den.coeffs]
    num = [Fraction(c) for c in plant.num.coeffs]
    a_d, b_d = _partes_pares(den)
    a_n, b_n = _partes_pares(num)
    q = _poly_add(_poly_mul(a_d, b_n), [-c for c in _poly_mul(b_d, a_n)])
    if not q:
        return [], [], [], []
    from academic_core.domain.engineering.control.poly import (
        Polynomial,
        durand_kerner_roots,
    )
    ctx = make_context()
    # `Polynomial` espera los coeficientes en orden descendente; aquí se trabaja
    # en orden ascendente.
    raices = durand_kerner_roots(Polynomial(coeffs=tuple(
        ctx.divide(Decimal(c.numerator), Decimal(c.denominator))
        for c in reversed(q))))
    if raices.status != ControlStatus.COMPLETED:
        return q, a_d, a_n, []
    candidatos = []
    for raiz in raices.roots:
        x = Fraction(raiz.re)
        if raiz.im.copy_abs() > Decimal("1e-20") or x < 0:
            continue
        if a_n:
            k = -_poly_eval(a_d, x) / _poly_eval(a_n, x)
        elif b_n:
            k = -_poly_eval(b_d, x) / _poly_eval(b_n, x)
        else:
            continue
        candidatos.append((x, k))
    return q, a_d, a_n, candidatos


def _ganancia_critica_algebraica(plant: TransferFunctionTF, k_numerica) -> str:
    """El texto exacto de la ``K_u`` cuando su borde es irracional.

    La ``K`` es entonces una raíz algebraica: se dice exactamente lo que es
    (``-A_d(x)/A_n(x)`` con ``x`` la raíz de ``q(x) = 0`` en un intervalo
    aislante) en vez de dar solo el decimal.
    """
    q, a_d, a_n, candidatos = _candidatos_margen(plant)
    if not q or not candidatos:
        return ""
    ctx = make_context()
    mejor = min(candidatos, key=lambda par: abs(par[1] - Fraction(k_numerica)))
    x, k = mejor
    if _poly_eval(q, x) == 0:
        return ""                      # el borde es racional: ya se sabe exacto
    centro = ctx.divide(Decimal(x.numerator), Decimal(x.denominator))
    radio = (centro / Decimal(10 ** 9)) if centro != 0 else Decimal("1e-9")
    return ("K_u = −(" + _texto_polinomio(a_d) + ")/(" + _texto_polinomio(a_n)
            + ") con x la raíz de " + _texto_polinomio(q) + " = 0 en ("
            + str(centro - radio) + ", " + str(centro + radio) + ")")


def ultimate_gain(plant: TransferFunctionTF) -> UltimatePoint:
    """Ultimate gain from the loop phase crossover (Routh cross-checked by callers).

    Ku is the magnitude gain at the first -180 deg crossing of the plant
    seen as the loop, Wu its frequency, Tu = 2 pi / Wu. Plants without a
    phase crossover have no finite Ku -> UNSUPPORTED.

    The crossing is **verified**: the closed-loop polynomial
    ``den(jw) + Ku·num(jw)`` must vanish at the crossing.  Without that check a
    plant whose phase only *approaches* -180 deg (an integrator) would report a
    spurious critical gain at a negligible frequency.
    """
    if not isinstance(plant, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "ultimate gain needs a plant TF")
    found = phase_crossover_bisection(plant)
    if not found:
        raise ControlError(ControlStatus.UNSUPPORTED, "no phase crossover: Ku undefined")
    ordered = sorted(found, key=lambda kv: kv[0])
    wu, ku = ordered[0]
    ctx = make_context()
    if not _margen_estable(plant, wu, ku):
        raise ControlError(
            ControlStatus.UNSUPPORTED,
            "the phase crossing is not a critical gain: the closed loop is not "
            "marginally stable there")
    tu = ctx.divide(ctx.multiply(decimal_pi(ctx), Decimal(2)), wu)
    return UltimatePoint(ku=str(ku), omega_u=str(wu), period_u=str(tu),
                         detail="phase-crossover bisection (verified)")


def _margen_estable(plant: TransferFunctionTF, wu: Decimal, ku: Decimal) -> bool:
    """¿El lazo cerrado es marginalmente estable en ``(Ku, wu)``?

    Se evalúa ``den(j·wu) + Ku·num(j·wu)`` y se exige que sea nulo **relativo**
    a la magnitud de los coeficientes (el cruce puede haber salido de la
    bisección con una precisión finita).
    """
    from academic_core.domain.engineering.math import DecimalComplex
    ctx = make_context()
    s = DecimalComplex(Decimal(0), wu)
    valor = plant.den.evaluate(s) + plant.num.evaluate(s) * DecimalComplex(ku, Decimal(0))
    magnitud = valor.modulus()
    escala = Decimal(0)
    for coeficiente in plant.den.coeffs:
        escala = ctx.add(escala, abs(coeficiente))
    for coeficiente in plant.num.coeffs:
        escala = ctx.add(escala, abs(coeficiente))
    if escala == 0:
        return False
    return magnitud <= escala * Decimal("1e-9")


def _raices_racionales(p, pistas=()) -> list:
    """Las raíces racionales de un polinomio con coeficientes racionales.

    Se guía con las pistas numéricas (las raíces aproximadas): para cada
    pista se toma el racional más cercano con denominador acotado y se
    comprueba **exactamente** que es raíz.  Así el coste no depende del grado
    (enumerar los divisores del teorema de la raíz racional sí).
    """
    salida = []
    for pista in pistas:
        try:
            candidato = Fraction(pista).limit_denominator(1000)
        except Exception:
            continue
        if _poly_eval(p, candidato) == 0 and candidato not in salida:
            salida.append(candidato)
    return salida


def ultimate_gain_routh(plant: TransferFunctionTF) -> UltimatePoint:
    """Punto crítico **exacto** de la ganancia (y su frecuencia).

    El camino es la **eliminación de ω** sobre la condición de margen
    ``den(j·w) + K·num(j·w) = 0``: separando las partes real e imaginaria y
    eliminindo ``K`` se obtiene un polinomio racional ``q(x)`` en ``x = w^2``.
    Sus raíces **racionales** dan la ``K_u`` exacta; si no hay ninguna, la
    ``K_u`` es algebraica y se nombra como tal (la misma convención que la
    forma modal).

    Es el camino rápido (no reconstruye la tabla de Routh simbólica), así que
    aguanta plantas de orden alto.
    """
    if not isinstance(plant, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "ultimate gain needs a plant TF")
    q, a_d, a_n, candidatos = _candidatos_margen(plant)
    if not q:
        raise ControlError(
            ControlStatus.UNSUPPORTED,
            "no critical gain: the closed loop has no finite stability edge")
    ctx = make_context()
    # Raíces racionales de q: dan la K_u exacta.
    pistas = [x for x, _k in candidatos]
    exactas = []
    for x in _raices_racionales(q, pistas):
        if a_n:
            k = -_poly_eval(a_d, x) / _poly_eval(a_n, x)
        else:
            continue
        if k > 0:
            exactas.append((x, k))
    if exactas:
        x, ku = min(exactas, key=lambda par: par[1])
        if not _lazo_estable(plant, ku / 2):
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "the closed loop is unstable for every gain")
        omega = (Decimal(x.numerator) / Decimal(x.denominator)) ** Decimal("0.5")
        periodo = ctx.divide(ctx.multiply(decimal_pi(ctx), Decimal(2)), omega)
        return UltimatePoint(ku=str(ku), omega_u=str(omega),
                             period_u=str(periodo),
                             detail="Routh: K_u exacta (eliminación de w)")
    # Sin raíz racional: el borde es algebraico; se nombra.
    positivos = [par for par in candidatos if par[1] > 0]
    if not positivos:
        raise ControlError(
            ControlStatus.UNSUPPORTED,
            "no critical gain: the closed loop has no finite stability edge")
    x, ku = min(positivos, key=lambda par: par[1])
    if not _lazo_estable(plant, ku / 2):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "the closed loop is unstable for every gain")
    omega = (Decimal(x.numerator) / Decimal(x.denominator)) ** Decimal("0.5")
    periodo = ctx.divide(ctx.multiply(decimal_pi(ctx), Decimal(2)), omega)
    detalle = "Routh: K_u con borde irracional (aproximada)"
    algebraica = _ganancia_critica_algebraica(plant, ku)
    if algebraica:
        detalle += "; " + algebraica
    return UltimatePoint(ku=str(ctx.divide(Decimal(ku.numerator), Decimal(ku.denominator))),
                         omega_u=str(omega), period_u=str(periodo), detail=detalle)


def closed_loop(plant: TransferFunctionTF,
                compensator: object) -> TransferFunctionTF:
    if not isinstance(plant, TransferFunctionTF):
        raise ControlError(ControlStatus.INVALID, "closed loop needs a plant TF")
    if isinstance(compensator, PIDController):
        return compensator.closed_with(plant)
    if isinstance(compensator, TransferFunctionTF):
        return feedback(series(compensator, plant))
    raise ControlError(ControlStatus.INVALID, "closed loop needs a PIDController or TF compensator")


# --------------------------------------------------------------------------
# Ziegler-Nichols reaction curve (open loop): K, tau, L from the step
# --------------------------------------------------------------------------

#: Classic open-loop (reaction-curve) constants, as multiplicative factors.
ZN_REACTION_TABLE = {
    "P": {"kp": "1.0", "ti": "", "td": ""},
    "PI": {"kp": "0.9", "ti": "L/0.3", "td": ""},
    "PID": {"kp": "1.2", "ti": "2 L", "td": "0.5 L"},
}


def ziegler_nichols_reaction(k: object, tau: object, delay: object,
                             kind: str) -> ZieglerNicholsResult:
    """Z-N open-loop (reaction-curve) tuning from ``K``, ``tau`` and delay ``L``.

    Constants (documented, not magic):

        P    Kp = tau/(K L)
        PI   Kp = 0.9 tau/(K L),  Ti = L/0.3
        PID  Kp = 1.2 tau/(K L),  Ti = 2 L,  Td = 0.5 L
    """
    if kind not in ("P", "PI", "PID"):
        raise ControlError(ControlStatus.INVALID, "Z-N kind in {P, PI, PID} required")
    k_d = _req_decimal(k, "K")
    tau_d = _req_decimal(tau, "tau")
    l_d = _req_decimal(delay, "L")
    if k_d == 0:
        raise ControlError(ControlStatus.INVALID, "K must be non-zero")
    if tau_d <= 0:
        raise ControlError(ControlStatus.INVALID, "tau > 0 required")
    if l_d <= 0:
        raise ControlError(ControlStatus.INVALID, "L > 0 required")
    ctx = make_context()
    base = ctx.divide(tau_d, ctx.multiply(k_d, l_d))
    if kind == "P":
        kp = base
        return ZieglerNicholsResult(
            kind=kind, kp=str(kp), ti="", td="", ki="", kd="",
            compensator=PIDController(kp=kp, ki=Decimal(0), kd=Decimal(0),
                                      form="ziegler-nichols"),
        )
    if kind == "PI":
        kp = ctx.multiply(Decimal("0.9"), base)
        ti = ctx.divide(l_d, Decimal("0.3"))
        ki = ctx.divide(kp, ti)
        return ZieglerNicholsResult(
            kind=kind, kp=str(kp), ti=str(ti), td="", ki=str(ki), kd="",
            compensator=PIDController(kp=kp, ki=ki, kd=Decimal(0),
                                      form="ziegler-nichols", ti=ti),
        )
    kp = ctx.multiply(Decimal("1.2"), base)
    ti = ctx.multiply(Decimal(2), l_d)
    td = ctx.multiply(Decimal("0.5"), l_d)
    ki = ctx.divide(kp, ti)
    kd = ctx.multiply(kp, td)
    return ZieglerNicholsResult(
        kind=kind, kp=str(kp), ti=str(ti), td=str(td), ki=str(ki), kd=str(kd),
        compensator=PIDController(kp=kp, ki=ki, kd=kd,
                                  form="ziegler-nichols", ti=ti, td=td),
    )


# --------------------------------------------------------------------------
# Derivative filter (real PD) and anti-windup simulation
# --------------------------------------------------------------------------

def pid_with_derivative_filter(kp: object, ti: object, td: object,
                               n: object) -> TransferFunctionTF:
    """Ideal PID with a real derivative filter ``Td s/(1 + Td s / N)``.

    ``C(s) = Kp (1 + 1/(Ti s) + Td s/(1 + (Td/N) s))`` as an exact proper TF:
    numerator ``[Ti a + Ti Td, Ti + a, 1]`` over ``[Ti a, Ti, 0]`` with
    ``a = Td/N`` (so the filter pole is at ``-N/Td`` and the high-frequency
    gain tends to ``Kp (1 + N)``).
    """
    p = _req_decimal(kp, "Kp")
    ti_d = _req_decimal(ti, "Ti")
    td_d = _req_decimal(td, "Td")
    n_d = _req_decimal(n, "N")
    if ti_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Ti > 0 required")
    if td_d <= 0:
        raise ControlError(ControlStatus.INVALID, "Td > 0 required for the filter")
    if n_d <= 0:
        raise ControlError(ControlStatus.INVALID, "N > 0 required")
    ctx = make_context()
    a = ctx.divide(td_d, n_d)
    num = (ctx.add(ctx.multiply(ti_d, a), ctx.multiply(ti_d, td_d)),
           ctx.add(ti_d, a),
           Decimal(1))
    den = (ctx.multiply(ti_d, a), ti_d, Decimal(0))
    scaled_num = tuple(ctx.multiply(p, value) for value in num)
    return make_tf(scaled_num, den)


@dataclass(frozen=True)
class PIDSimulation:
    """Exact open-loop PID update over an error sequence, with optional saturation."""

    kp: Decimal
    ki: Decimal
    kd: Decimal
    dt: Decimal
    u_min: Decimal | None
    u_max: Decimal | None
    anti_windup: bool
    output: tuple
    unsaturated: tuple
    integral: tuple
    saturated: tuple
    mode: str = "conditional"
    tracking_time: Decimal | None = None
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "kp": str(self.kp),
            "ki": str(self.ki),
            "kd": str(self.kd),
            "dt": str(self.dt),
            "u_min": "" if self.u_min is None else str(self.u_min),
            "u_max": "" if self.u_max is None else str(self.u_max),
            "anti_windup": self.anti_windup,
            "mode": self.mode,
            "tracking_time": "" if self.tracking_time is None else str(self.tracking_time),
            "output": [str(v) for v in self.output],
            "unsaturated": [str(v) for v in self.unsaturated],
            "saturated": list(self.saturated),
        }


def simulate_pid(errors, kp: object, ki: object, kd: object, dt: object,
                 u_min: object | None = None, u_max: object | None = None,
                 anti_windup: bool = False, mode: str = "conditional",
                 tracking_time: object | None = None) -> PIDSimulation:
    """Clamped-integration PID update: shows windup and how anti-windup avoids it.

    The derivative is a backward difference of the error; the integral
    accumulates ``ki e dt``. With ``anti_windup = True`` there are two schemes:

    * ``mode = "conditional"`` — the integrator is **frozen** when the actuator
      is saturated and the error pushes further into saturation;
    * ``mode = "backcalc"`` — the integral is corrected by
      ``(dt/Tt) (u_sat - u_raw)``, pulling the raw command back towards the
      saturated value (``tracking_time = Tt`` required, ``Tt > 0``).
    """
    if not isinstance(errors, (tuple, list)) or len(errors) == 0:
        raise ControlError(ControlStatus.INVALID, "errors must be a non-empty sequence")
    if mode not in ("conditional", "backcalc"):
        raise ControlError(ControlStatus.INVALID, "mode in {conditional, backcalc} required")
    seq = tuple(_req_decimal(e, "errors") for e in errors)
    p = _req_decimal(kp, "Kp")
    i = _req_decimal(ki, "Ki")
    d = _req_decimal(kd, "Kd")
    step = _req_decimal(dt, "dt")
    if step <= 0:
        raise ControlError(ControlStatus.INVALID, "dt > 0 required")
    lo = None if u_min is None else _req_decimal(u_min, "u_min")
    hi = None if u_max is None else _req_decimal(u_max, "u_max")
    if lo is not None and hi is not None and lo > hi:
        raise ControlError(ControlStatus.INVALID, "u_min <= u_max required")
    tracking = None
    if anti_windup and mode == "backcalc":
        if tracking_time is None:
            raise ControlError(ControlStatus.INVALID, "backcalc needs tracking_time")
        tracking = _req_decimal(tracking_time, "tracking_time")
        if tracking <= 0:
            raise ControlError(ControlStatus.INVALID, "tracking_time > 0 required")
    ctx = make_context()

    def clamp(value: Decimal) -> Decimal:
        if lo is not None and value < lo:
            return lo
        if hi is not None and value > hi:
            return hi
        return value

    output: list = []
    unsaturated: list = []
    integral_seq: list = []
    saturated: list = []
    integral = Decimal(0)
    prev = Decimal(0)
    for index, error in enumerate(seq):
        derivative = (Decimal(0) if index == 0
                      else ctx.divide(ctx.subtract(error, prev), step))
        candidate = ctx.add(integral, ctx.multiply(ctx.multiply(i, error), step))
        raw = ctx.add(ctx.add(ctx.multiply(p, error), candidate),
                      ctx.multiply(d, derivative))
        clamped = clamp(raw)
        if not anti_windup:
            committed = candidate
        elif mode == "backcalc":
            correction = ctx.multiply(
                ctx.divide(step, tracking), ctx.subtract(clamped, raw))
            committed = ctx.add(candidate, correction)
        elif clamped != raw and ctx.multiply(ctx.subtract(raw, clamped), error) > 0:
            committed = integral            # conditional integration: freeze
        else:
            committed = candidate
        output.append(clamped)
        unsaturated.append(raw)
        integral_seq.append(committed)
        saturated.append(clamped != raw)
        integral = committed
        prev = error
    if not anti_windup:
        detail = "plain integrator (winds up)"
    elif mode == "backcalc":
        detail = "back-calculation with tracking time Tt = " + str(tracking)
    else:
        detail = ("conditional integration (freeze when saturated and the error "
                  "pushes further into saturation)")
    return PIDSimulation(
        kp=p, ki=i, kd=d, dt=step, u_min=lo, u_max=hi, anti_windup=anti_windup,
        mode=mode, tracking_time=tracking,
        output=tuple(output), unsaturated=tuple(unsaturated),
        integral=tuple(integral_seq), saturated=tuple(saturated), detail=detail,
    )
