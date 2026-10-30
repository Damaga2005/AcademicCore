# SPDX-License-Identifier: MIT
"""CI-9 (ola 11): la estabilidad del lazo realimentado (§10.8).

El §10.8 pide estudiar un lazo de realimentación **a partir de su `T(s)`** y
responder cinco preguntas, todas con el motor `control/` ya certificado (no se
reimplementa nada):

- **¿es estable?** — el polinomio característico `1 + T(s) = 0` y la tabla de
  **Routh-Hurwitz** (`control.stability.routh_of_tf`, con sus casos especiales
  de `ε` y polinomio auxiliar ya resueltos) contrastada con las **raíces**
  (`pole_inventory`: Routh y Durand-Kerner tienen que coincidir);
- **¿cuánto margen queda?** — el **margen de fase** y el de **ganancia** por
  Bode (`control.margins.margins`), con sus frecuencias de cruce;
- **¿qué gana aguanta?** — el **rango de `K`** por Routh
  (`routh_gain_range`) y la `K` **crítica** por el cruce con el eje `jω`
  (`control.locus.jw_crossings`), que es un segundo camino independiente;
- **¿cómo se mueve el lazo?** — las **ramas, asíntotas, centroide, puntos de
  ruptura y cruces con el eje `jω`** del LGR (`asymptote_report`,
  `breakaway_points`, `jw_crossings`);
- **¿qué se ve en el escalón?** — **sobreimpulso**, pico, subida y
  asentamiento medidos (`step_specifications`) y su relación con `ζ` y con el
  margen de fase (`MF ≈ 100·ζ`, declarado como **aproximación**).

La entrada es la del temario: `T(s)` en la forma de constantes de tiempo

    T(s) = K · Π(1 + s/ωz) / Π(1 + s/ωp),      ω = 2π·f

con **polos y ceros reales** dados como frecuencias en hercios. Es la forma
del ejemplo del §10.8 —`T(s) = 1000/[(1+s/ω1)(1+s/ω2)]`— y la ganancia de
continua es `K`. La hipótesis declarada es `T(s)` **racional y de fase
mínima** (sin retardos; un retardo se aproximaría por Padé, que no entra en
esta ola) y **sin polos ni ceros en el origen** (`f = 0` cambia la forma
normalizada y se declara para la ola de control).

**Lo que NO hace esta ola** (declarado): el **diseño de la compensación**
(polo dominante `Cc` y efecto Miller, adelanto/retardo, cero de realimentación
`Cf` en `Rf`, doble polo y margen frente a carga capacitiva) se conecta al
motor `control.compensators` en la ola siguiente, junto con los filtros y los
osciladores (CI-9.9).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.control.errors import (
    ControlError,
    ControlStatus,
)
from academic_core.domain.engineering.control.locus import (
    asymptote_report,
    breakaway_points,
    jw_crossings,
)
from academic_core.domain.engineering.control.margins import margins
from academic_core.domain.engineering.control.response import (
    decimal_exp,
    step_specifications,
)
from academic_core.domain.engineering.control.stability import (
    pole_inventory,
    routh_gain_range,
)
from academic_core.domain.engineering.control.tf import (
    TransferFunctionTF,
    feedback,
    make_tf,
    tf_to_zpk,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import make_context
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt

__all__ = [
    "DIAGNOSTICOS",
    "Estabilidad",
    "solve_estabilidad",
]

#: Los tres diagnósticos del §10.8.
DIAGNOSTICOS = ("ESTABLE", "MARGINAL", "INESTABLE")

_DIAGNOSTICO = {
    "STABLE": "ESTABLE",
    "MARGINAL": "MARGINAL",
    "UNSTABLE": "INESTABLE",
}


def _decimal(valor, que: str) -> Decimal:
    if isinstance(valor, bool):
        raise EntradaInvalida(f"{que} no admite un booleano")
    if isinstance(valor, Decimal):
        salida = valor
    elif isinstance(valor, int):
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


def _secuencia_frecuencias(valores, que: str) -> tuple:
    """Una lista de frecuencias en Hz (`> 0`)."""
    if valores is None:
        return ()
    if isinstance(valores, (str, bytes)) or not isinstance(
            valores, (list, tuple)):
        raise EntradaInvalida(f"{que} tiene que ser una lista de frecuencias")
    salida = []
    for valor in valores:
        f = _decimal(valor, que)
        if f <= 0:
            raise EntradaInvalida(
                f"{que} tiene que ser una frecuencia positiva; f = 0 (el "
                f"origen) cambia la forma de T(s) y no entra en esta ola")
        salida.append(f)
    return tuple(salida)


def _multiplica(a: tuple, b: tuple) -> tuple:
    """Producto de dos polinomios en `s` con coeficientes **descendentes**."""
    salida = [Decimal(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        for j, cb in enumerate(b):
            salida[i + j] += ca * cb
    return tuple(salida)


def _polinomio(frecuencias: tuple, ctx) -> tuple:
    """`Π(1 + s/ω)`, en coeficientes descendentes; sin factores es `(1,)`.

    Es la forma del temario —`T(s) = K/[(1+s/ω1)(1+s/ω2)]`— así que la
    constante del polinomio es 1 y la ganancia de continua es `K` (una K de
    lazo, no la ganancia de la forma de Evans).
    """
    pi = decimal_pi(ctx)
    salida: tuple = (Decimal(1),)
    for f in frecuencias:
        omega = ctx.multiply(ctx.multiply(Decimal(2), pi), f)
        factor = (ctx.divide(Decimal(1), omega), Decimal(1))
        salida = _multiplica(salida, factor)
    return salida


def _a_decimal(valor) -> Decimal | None:
    """Convierte lo que devuelve el motor de control (`Fraction`, `str`...)."""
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


def _ventana(zpk) -> tuple:
    """La ventana de barrido derivada de los polos y ceros del lazo.

    El motor de márgenes barre por defecto `1e-6 … 1e6 rad/s`; un lazo de
    audio o de RF puede cruzar fuera de esa banda, así que aquí se pide la
    ventana que contiene sus singularidades con dos décadas de holgura.
    """
    ctx = make_context()
    magnitudes = []
    for z in tuple(zpk.poles) + tuple(zpk.zeros):
        modulo = z.modulus()
        if modulo > 0:
            magnitudes.append(modulo)
    if not magnitudes:
        return None, None
    menor = magnitudes[0]
    mayor = magnitudes[0]
    for m in magnitudes[1:]:
        if m < menor:
            menor = m
        if m > mayor:
            mayor = m
    cien = Decimal(100)
    w_min = ctx.divide(menor, cien)
    w_max = ctx.multiply(mayor, cien)
    if w_min <= 0:
        w_min = None
    return w_min, w_max


def _zeta_dominante(polos) -> Decimal | None:
    """`ζ` del par complejo dominante de los polos de lazo cerrado.

    Un polo se considera **real** cuando su parte imaginaria es despreciable
    frente a su módulo (residuo numérico de Durand-Kerner), no solo cuando es
    exactamente cero: si no, un polo real con `im ≈ 1e-96` daría `ζ = 1`.
    """
    ctx = make_context()
    tolerancia = Decimal("1e-12")
    candidatos = []
    for p in polos:
        modulo = p.modulus()
        if modulo == 0:
            continue
        if p.im.copy_abs() <= ctx.multiply(tolerancia, modulo):
            continue
        if p.re >= 0:
            continue
        candidatos.append(p)
    if not candidatos:
        return None
    dominante = candidatos[0]
    for p in candidatos[1:]:
        if p.re.copy_abs() < dominante.re.copy_abs():
            dominante = p
    modulo = dominante.modulus()
    if modulo == 0:
        return None
    return ctx.divide(dominante.re.copy_abs(), modulo)


def _sobreimpulso_de_zeta(zeta: Decimal | None) -> Decimal | None:
    """`OS = 100·exp(−πζ/√(1−ζ²))` para `0 < ζ < 1` (si no, se declara)."""
    if zeta is None or zeta <= 0 or zeta >= 1:
        return None
    ctx = make_context()
    pi = decimal_pi(ctx)
    z2 = ctx.multiply(zeta, zeta)
    raiz = decimal_sqrt(ctx.subtract(Decimal(1), z2), ctx)
    if raiz == 0:
        return None
    exponente = ctx.divide(
        ctx.subtract(Decimal(0), ctx.multiply(pi, zeta)), raiz)
    return ctx.multiply(Decimal(100), decimal_exp(exponente, ctx))


@dataclass(frozen=True)
class Estabilidad:
    """El lazo `T(s)` con su diagnóstico, sus márgenes y su escalón."""

    k: Decimal
    polos_hz: tuple
    ceros_hz: tuple
    diagnostico: str
    polos_cerrados: tuple = ()
    routh_veredicto: str = ""
    routh_cambios: int | None = None
    routh_tabla: tuple = ()
    margen_fase: Decimal | None = None
    margen_ganancia: Decimal | None = None
    margen_ganancia_db: Decimal | None = None
    omega_cruce_ganancia: Decimal | None = None
    omega_cruce_fase: Decimal | None = None
    k_critico: Decimal | None = None
    k_critico_bode: Decimal | None = None
    rango_k: tuple = ()
    cruces: tuple = ()
    asintotas: tuple = ()
    rupturas: tuple = ()
    zeta: Decimal | None = None
    zeta_mf: Decimal | None = None
    sobreimpulso: Decimal | None = None
    sobreimpulso_teorico: Decimal | None = None
    asentamiento: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = (
        "T(s) = K·Π(1+s/ωz)/Π(1+s/ωp) con ω = 2π·f, lazo unitario negativo; "
        "1+T(s)=0 se estudia por Routh y por sus raíces; el margen de fase se "
        "lee en |T|=1 y el de ganancia en ∠T=-180°; MF ≈ 100·ζ es una "
        "aproximación declarada, no una igualdad")
    motivo: str = ""

    @property
    def estable(self) -> bool:
        return self.diagnostico == "ESTABLE"

    @property
    def rango_k_texto(self) -> str:
        return "; ".join(self.rango_k) if self.rango_k else ""


def solve_estabilidad(k, polos, ceros=(), *, omega_min=None, omega_max=None,
                      traza: Traza | None = None) -> Estabilidad:
    r"""El lazo `T(s)` del §10.8: Routh, márgenes, LGR y escalón.

    `k` es la **ganancia de continua** (`> 0`) y `polos` y `ceros` son
    secuencias de **frecuencias en hercios** (`> 0`). El lazo es unitario y
    negativo:

        T(s) = K · Π(1 + s/ωz) / Π(1 + s/ωp),   ω = 2π·f

    El resultado trae el diagnóstico (estable / marginal / inestable), los
    polos de lazo cerrado, la tabla de Routh de `1+T`, el rango de `K` y su
    `K` crítica (por Routh y, cuando hay cruce, por Bode), los márgenes, las
    asíntotas y rupturas del LGR, y las medidas del escalón. Todo lo que el
    motor no puede dar queda a `None` y se declara: no se inventa un número.
    """
    ctx = make_context()
    k_val = _decimal(k, "la ganancia de lazo K")
    if k_val <= 0:
        raise EntradaInvalida(f"la ganancia de lazo K debe ser positiva, y es {k_val}")
    polos_hz = _secuencia_frecuencias(polos, "los polos")
    ceros_hz = _secuencia_frecuencias(ceros, "los ceros")
    if not polos_hz:
        raise EntradaInvalida("T(s) necesita al menos un polo")
    if len(ceros_hz) > len(polos_hz):
        raise EntradaInvalida(
            f"T(s) no es propia: {len(ceros_hz)} ceros y {len(polos_hz)} polos")
    if len(polos_hz) > 32:
        raise EntradaInvalida(
            f"el motor admite hasta 32 polos, y se piden {len(polos_hz)}")

    den = _polinomio(polos_hz, ctx)
    num_base = _polinomio(ceros_hz, ctx)
    num = tuple(ctx.multiply(k_val, c) for c in num_base)
    lazo = make_tf(num, den)
    cerrado = feedback(lazo)

    inventario = pole_inventory(cerrado)
    routh = inventario.routh
    diagnostico = _DIAGNOSTICO.get(routh.verdict, "INESTABLE")

    zpk = tf_to_zpk(lazo)
    w_min, w_max = _ventana(zpk)
    if omega_min is not None:
        w_min = _decimal(omega_min, "omega_min")
    if omega_max is not None:
        w_max = _decimal(omega_max, "omega_max")

    margen = None
    cruces = ()
    try:
        margen = margins(lazo, omega_min=w_min, omega_max=w_max)
    except (ControlError, EntradaInvalida):
        margen = None
    try:
        cruces = jw_crossings(lazo, omega_min=w_min, omega_max=w_max)
    except (ControlError, EntradaInvalida):
        cruces = ()

    margen_fase = None
    margen_ganancia = None
    margen_db = None
    omega_c = None
    omega_180 = None
    if margen is not None:
        if margen.pm_status == "COMPLETED":
            margen_fase = _a_decimal(margen.phase_margin_deg)
            omega_c = _a_decimal(margen.omega_gc)
        if margen.gm_status == "COMPLETED":
            margen_ganancia = _a_decimal(margen.gain_margin)
            margen_db = _a_decimal(margen.gain_margin_db)
            omega_180 = _a_decimal(margen.omega_pc)

    # La K crítica por Routh, sobre el lazo **sin** la K ya aplicada.
    rango_k: tuple = ()
    k_critico = None
    try:
        rango = routh_gain_range(den, num_base)
        k_critico = _a_decimal(rango.k_crit)
        for lo, hi in rango.ranges:
            lo_val = _a_decimal(lo)
            hi_val = _a_decimal(hi)
            # La K del lazo es positiva: se recorta el rango a K > 0.
            if hi_val is not None and hi_val <= 0:
                continue
            lo_txt = ("0" if lo_val is None or lo_val <= 0
                      else str(lo_val))
            hi_txt = "inf" if hi_val is None else str(hi_val)
            rango_k += (f"{lo_txt} < K < {hi_txt}",)
    except (ControlError, EntradaInvalida):
        k_critico = None

    cruces_txt = tuple((_a_decimal(cruce.omega),
                        ctx.multiply(k_val, _a_decimal(cruce.gain)))
                       for cruce in cruces
                       if _a_decimal(cruce.omega) is not None
                       and _a_decimal(cruce.gain) is not None)
    k_critico_bode = None
    for _omega, kc in cruces_txt:
        if k_critico_bode is None or kc < k_critico_bode:
            k_critico_bode = kc

    asintotas: tuple = ()
    if len(zpk.poles) > len(zpk.zeros):
        try:
            informe = asymptote_report(lazo)
            asintotas = (informe.centroid_re, informe.centroid_im,
                         tuple(informe.angles_deg))
        except (ControlError, EntradaInvalida):
            asintotas = ()

    rupturas: tuple = ()
    try:
        rupturas = breakaway_points(lazo).points
    except (ControlError, EntradaInvalida):
        rupturas = ()

    zeta = _zeta_dominante(inventario.poles)
    zeta_mf = (ctx.divide(margen_fase, Decimal(100))
               if margen_fase is not None else None)
    sobreimpulso_teorico = _sobreimpulso_de_zeta(zeta)

    sobreimpulso = None
    asentamiento = None
    escalon = None
    try:
        escalon = step_specifications(lazo)
    except (ControlError, EntradaInvalida):
        escalon = None
    if escalon is not None and escalon.status == ControlStatus.COMPLETED:
        sobreimpulso = _a_decimal(escalon.overshoot_pct)
        asentamiento = _a_decimal(escalon.settling_2pct)

    polos_txt = tuple((str(p.re), str(p.im)) for p in inventario.poles)

    verificacion: list = []
    ok_raices = (inventario.status == ControlStatus.COMPLETED
                 and inventario.agreement)
    verificacion.append((
        "Routh frente a las raíces de 1+T",
        bool(ok_raices),
        f"Routh: {routh.verdict} ({routh.sign_changes} cambio(s)); raíces: "
        f"{inventario.rhp_dk} en el semiplano derecho",
    ))
    if zeta is not None and zeta_mf is not None:
        diferencia = abs(ctx.subtract(zeta, zeta_mf))
        verificacion.append((
            "margen de fase frente a ζ",
            bool(diferencia <= Decimal("0.15")),
            f"MF/100 = {zeta_mf}, ζ de los polos = {zeta} "
            f"(diferencia {diferencia}; MF ≈ 100·ζ es aproximado)",
        ))
    else:
        verificacion.append((
            "margen de fase frente a ζ", False,
            "no hay par complejo dominante o no hay cruce de ganancia: la "
            "relación no se puede comprobar",
        ))
    if k_critico is not None and k_critico_bode is not None:
        relativo = ctx.divide(abs(ctx.subtract(k_critico, k_critico_bode)),
                              abs(k_critico))
        verificacion.append((
            "K crítica por Routh frente a Bode",
            bool(relativo <= Decimal("1e-6")),
            f"Routh: {k_critico}; Bode: {k_critico_bode} "
            f"(diferencia relativa {relativo})",
        ))
    elif k_critico is None and k_critico_bode is None:
        verificacion.append((
            "K crítica por Routh frente a Bode", True,
            "sin cruce con el eje jω y sin K crítica finita: los dos caminos "
            "coinciden en que el lazo no se vuelve inestable con K",
        ))
    else:
        verificacion.append((
            "K crítica por Routh frente a Bode", False,
            "los dos caminos no coinciden: Routh "
            f"{k_critico if k_critico is not None else 'no da K crítica'} y "
            f"Bode {k_critico_bode if k_critico_bode is not None else 'no da cruce'}",
        ))
    if sobreimpulso is not None and sobreimpulso_teorico is not None:
        if sobreimpulso_teorico == 0:
            ok_os = sobreimpulso == 0
            detalle_os = f"medido {sobreimpulso} %, teórico 0 %"
        else:
            relativo = ctx.divide(
                abs(ctx.subtract(sobreimpulso, sobreimpulso_teorico)),
                sobreimpulso_teorico)
            ok_os = bool(relativo <= Decimal("0.05"))
            detalle_os = (f"medido {sobreimpulso} %, teórico "
                          f"{sobreimpulso_teorico} % (diferencia relativa "
                          f"{relativo})")
        verificacion.append(("sobreimpulso del escalón frente a ζ", ok_os,
                             detalle_os))
    else:
        verificacion.append((
            "sobreimpulso del escalón frente a ζ", False,
            "sin escalón medible o sin par complejo: no se compara",
        ))

    pasos = (
        ("ASSUME", "lazo unitario negativo",
         "T(s) = K·Π(1+s/ωz)/Π(1+s/ωp) con ω = 2π·f",
         f"K = {k_val}; polos = {list(polos_hz)} Hz; ceros = {list(ceros_hz)} Hz"),
        ("SOLVE", "1 + T(s) = 0",
         "el polinomio característico de lazo cerrado",
         f"grado {len(den) - 1}"),
        ("SOLVE", "Routh-Hurwitz",
         "la tabla de signos de la primera columna",
         f"{routh.verdict} ({routh.sign_changes} cambio(s) de signo)"),
        ("SOLVE", "rango de K por Routh",
         "las desigualdades de la primera columna resueltas en K",
         "; ".join(rango_k) if rango_k else "sin rango finito"),
        ("SOLVE", "márgenes por Bode",
         "|T(jωc)| = 1 y ∠T(jω180) = -180°",
         f"MF = {margen_fase}°, MG = {margen_ganancia} "
         f"({margen_db} dB), ωc = {omega_c}, ω180 = {omega_180}"),
        ("SOLVE", "LGR",
         "ramas, asíntotas, rupturas y cruces con el eje jω",
         f"asíntotas = {asintotas}; rupturas = {rupturas}; "
         f"cruces = {cruces_txt}"),
        ("SOLVE", "escalón",
         "sobreimpulso, pico, subida y asentamiento medidos",
         f"OS = {sobreimpulso} %, ts(2 %) = {asentamiento} s, "
         f"ζ = {zeta} (ζ de MF = {zeta_mf})"),
        ("VERIFY", "los dos caminos",
         "Routh, raíces, Bode y escalón tienen que contar la misma historia",
         "; ".join(f"{nombre}: {'sí' if ok else 'no'}"
                   for nombre, ok, _detalle in verificacion)),
    )
    if traza is not None:
        for fase, metodo, regla, comprobacion in pasos:
            traza.anade(fase, metodo, regla, comprobacion=comprobacion)

    return Estabilidad(
        k=k_val, polos_hz=polos_hz, ceros_hz=ceros_hz,
        diagnostico=diagnostico, polos_cerrados=polos_txt,
        routh_veredicto=routh.verdict, routh_cambios=routh.sign_changes,
        routh_tabla=routh.table, margen_fase=margen_fase,
        margen_ganancia=margen_ganancia, margen_ganancia_db=margen_db,
        omega_cruce_ganancia=omega_c, omega_cruce_fase=omega_180,
        k_critico=k_critico, k_critico_bode=k_critico_bode,
        rango_k=rango_k, cruces=cruces_txt, asintotas=asintotas,
        rupturas=rupturas, zeta=zeta, zeta_mf=zeta_mf,
        sobreimpulso=sobreimpulso, sobreimpulso_teorico=sobreimpulso_teorico,
        asentamiento=asentamiento, verificacion=tuple(verificacion),
        pasos=pasos)
