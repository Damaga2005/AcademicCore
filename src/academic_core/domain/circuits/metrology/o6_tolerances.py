"""CI-12.3 O6: la calculadora de tolerancias del spec §13.7.

Peor caso ``sum |c_i|*Delta_i``, RSS ``sqrt(sum (c_i*Delta_i)^2)``, Monte Carlo
con **distribución y semilla declaradas** y rendimiento ``P(especificación)``
con la normal y por simulación.  La misma calculadora sirve para tolerancias
de resistencias, ganancias, offsets y filtros, y para balances de medida.

Reutilización (no se reescribe estadística aquí):

* ``mathlab.eventos.Generador`` — el generador **sembrado** (SplitMix64) ✓.
* ``mathlab.probabilidad.Phi`` — la normal estándar acumulada ✓.
* ``mathlab.probabilidad.normal_std`` — el muestreo normal estándar ✓.
* ``engineering.math.trig.decimal_sqrt`` — la raíz cuadrada **exacta** ✓.

Lo **nuevo** (y es poco): el passage de una tolerancia a una desviación
típica según la distribución declarada (``Delta/sqrt(3)``, ``Delta/sqrt(6)``,
``Delta/sqrt(2)``, ``Delta/3`` para la normal con la convención «3σ»), el
rendimiento como probabilidad de cumplir la especificación, y el **aviso**
cuando la salida simulada no es normal (asimetría o curtosis fuera de rango):
la linealización de primer orden solo es válida si la salida se parece a una
normal, y eso hay que decirlo, no suponerlo.

El paquete ``metrology`` es **Decimal-only** y sin motor propio (guardas F8-O
O-033/O-060): aquí no se importa ``math`` ni se recalcula estadística.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from academic_core.domain.circuits.math.trig import decimal_sqrt, make_context
from academic_core.domain.circuits.mathlab.eventos import Generador
from academic_core.domain.circuits.mathlab.probabilidad_base import Phi
from academic_core.domain.circuits.mathlab.probabilidad_distribuciones import normal_std
from academic_core.domain.circuits.metrology.errors import (
    MetrologyError,
    MetrologyStatus,
)

#: Umbrales de la comprobación de normalidad de la salida simulada.
UMBRAL_ASIMETRIA = Decimal("0.5")
UMBRAL_CURTOSIS_MIN = Decimal("2")
UMBRAL_CURTOSIS_MAX = Decimal("4")

#: Muestras por defecto del Monte Carlo (GUM-S1 propone 10^6; aquí 10^4, que
#: es lo que el rendimiento necesita para resolverse en centésimas).
MUESTRAS_POR_DEFECTO = 10000


def _sqrt(expresion: str) -> Decimal:
    ctx = make_context()
    return ctx.sqrt(Decimal(expresion))


def _divisor(distribucion: str) -> Decimal:
    """El divisor que convierte la tolerancia (media anchura) en desviación típica."""
    nombre = str(distribucion).strip().lower()
    if nombre in ("uniforme", "rectangular"):
        return _sqrt("3")
    if nombre == "triangular":
        return _sqrt("6")
    if nombre in ("en u", "ushape", "u"):
        return _sqrt("2")
    if nombre == "normal":
        # Convención declarada: la tolerancia es ±3σ.
        return Decimal(3)
    raise MetrologyError(
        MetrologyStatus.INVALID,
        f"distribución de tolerancia desconocida: {distribucion!r} "
        "(use uniforme, triangular, en U o normal)",
    )


@dataclass(frozen=True)
class Tolerancia:
    """Una magnitud con su tolerancia (media anchura) y su sensibilidad.

    ``sensibilidad`` es ``c_i = dY/dx_i``; ``nominal`` es el valor nominal de
    ``x_i`` y ``semi_ancho`` la tolerancia ``Delta_i`` (la media anchura del
    intervalo de la magnitud).
    """

    nombre: str
    nominal: Decimal
    semi_ancho: Decimal
    sensibilidad: Decimal
    unidad: str = ""
    distribucion: str = "uniforme"

    def __post_init__(self) -> None:
        if not str(self.nombre).strip():
            raise MetrologyError(MetrologyStatus.INVALID, "la tolerancia necesita un nombre")
        if self.semi_ancho < 0:
            raise MetrologyError(
                MetrologyStatus.INVALID, "la tolerancia (media anchura) no puede ser negativa"
            )
        _divisor(self.distribucion)

    @property
    def sigma(self) -> Decimal:
        """La desviación típica de la magnitud según su distribución declarada."""
        return self.semi_ancho / _divisor(self.distribucion)

    @property
    def contribucion_peor_caso(self) -> Decimal:
        """``|c_i| * Delta_i`` — la contribución al peor caso."""
        return abs(self.sensibilidad) * self.semi_ancho

    @property
    def contribucion_rss(self) -> Decimal:
        """``c_i * Delta_i`` — la contribución al RSS de tolerancias."""
        return self.sensibilidad * self.semi_ancho

    @property
    def contribucion_sigma(self) -> Decimal:
        """``c_i * sigma_i`` — la contribución a la incertidumbre combinada."""
        return self.sensibilidad * self.sigma


@dataclass(frozen=True)
class ResultadoTolerancias:
    """El resultado de la calculadora de tolerancias (§13.7)."""

    nominal_salida: Decimal
    peor_caso: Decimal
    rss: Decimal
    sigma: Decimal
    distribucion: str
    convenciones: tuple[str, ...]
    limite: Decimal | None = None
    rendimiento_normal: Decimal | None = None
    rendimiento_simulado: Decimal | None = None
    muestras: int = 0
    avisos: tuple[str, ...] = ()

    @property
    def tiene_avisos(self) -> bool:
        return bool(self.avisos)


def analizar_tolerancias(
    entradas: Sequence[Tolerancia],
    limite: Decimal | float | int | str | None = None,
    semilla: int | None = None,
    muestras: int = MUESTRAS_POR_DEFECTO,
) -> ResultadoTolerancias:
    """La calculadora del spec §13.7: peor caso, RSS, sigma y rendimiento.

    ``entradas`` son las magnitudes con su tolerancia y su sensibilidad.  Si se
    da ``limite`` (la especificación), se calcula el rendimiento
    ``P(Y <= limite)`` con la normal y, si además se da ``semilla``, por
    simulación Monte Carlo.  La distribución de las tolerancias se declara
    una por entrada; la convención «±3σ» de la normal queda escrita en
    ``convenciones`` (es una convención, no una verdad: el solver la declara).
    """
    if not entradas:
        raise MetrologyError(MetrologyStatus.INVALID, "hace falta al menos una tolerancia")
    ctx = make_context()

    peor_caso = sum((e.contribucion_peor_caso for e in entradas), Decimal(0))
    rss = ctx.sqrt(sum((e.contribucion_rss ** 2 for e in entradas), Decimal(0)))
    sigma = ctx.sqrt(sum((e.contribucion_sigma ** 2 for e in entradas), Decimal(0)))
    nominal_salida = sum((e.sensibilidad * e.nominal for e in entradas), Decimal(0))

    distribuciones = sorted({str(e.distribucion).strip().lower() for e in entradas})
    convenciones = [
        f"tolerancia de cada magnitud = ±{distribuciones[0]}"
        if len(distribuciones) == 1
        else f"tolerancias por distribución: {', '.join(distribuciones)}"
    ]
    if "normal" in distribuciones:
        convenciones.append("convención declarada: en la normal, la tolerancia es ±3σ")

    limite_dec = Decimal(str(limite)) if limite is not None else None
    rendimiento_normal = None
    if limite_dec is not None:
        if sigma <= 0:
            # Sin dispersión no hay probabilidad de fallo: se dice, no se
            # inventa un 0 % o un 100 % sin motivo.
            rendimiento_normal = None
        else:
            z = (limite_dec - nominal_salida) / sigma
            rendimiento_normal = Decimal(str(Phi(float(z))))

    rendimiento_simulado = None
    avisos: list[str] = []
    if semilla is not None:
        fraccion, avisos_mc = _simular(
            entradas, nominal_salida, semilla, muestras, limite_dec
        )
        rendimiento_simulado = fraccion
        avisos.extend(avisos_mc)

    return ResultadoTolerancias(
        nominal_salida=nominal_salida,
        peor_caso=peor_caso,
        rss=rss,
        sigma=sigma,
        distribucion=", ".join(distribuciones),
        convenciones=tuple(convenciones),
        limite=limite_dec,
        rendimiento_normal=rendimiento_normal,
        rendimiento_simulado=rendimiento_simulado,
        muestras=muestras if semilla is not None else 0,
        avisos=tuple(avisos),
    )


def _muestra_magnitud(entrada: Tolerancia, g: Generador) -> Decimal:
    """Una muestra de la magnitud según su distribución declarada."""
    nombre = str(entrada.distribucion).strip().lower()
    delta = entrada.semi_ancho
    if nombre in ("uniforme", "rectangular"):
        return Decimal(str(g.uniforme() * 2 - 1)) * delta
    if nombre == "triangular":
        # La triangular es la suma de dos uniformes menos la anchura.
        return Decimal(str(g.uniforme() + g.uniforme() - 1)) * delta
    if nombre in ("en u", "ushape", "u"):
        # La «en U» es la inversa de la uniforme: |X| llega hasta a.
        signo = Decimal(1) if g.uniforme() < 0.5 else Decimal(-1)
        return signo * decimal_sqrt(Decimal(str(g.uniforme())), make_context()) * delta
    if nombre == "normal":
        return Decimal(str(normal_std(g))) * entrada.sigma
    raise MetrologyError(
        MetrologyStatus.INVALID, f"distribución de tolerancia desconocida: {entrada.distribucion!r}"
    )


def _simular(
    entradas: Sequence[Tolerancia],
    nominal_salida: Decimal,
    semilla: int,
    muestras: int,
    limite: Decimal | None,
) -> tuple[Decimal | None, list[str]]:
    """El Monte Carlo: el rendimiento por simulación y el aviso de no normalidad."""
    if isinstance(semilla, bool) or not isinstance(semilla, int) or semilla < 0:
        raise MetrologyError(
            MetrologyStatus.INVALID, "el Monte Carlo exige una semilla entera >= 0"
        )
    if muestras < 2:
        raise MetrologyError(MetrologyStatus.INVALID, "el Monte Carlo exige al menos 2 muestras")

    g = Generador(semilla)
    valores: list[Decimal] = []
    dentro = 0
    for _ in range(muestras):
        # Y = sum c_i·x_i con x_i = nominal_i + delta_i: el nominal ya está en
        # `nominal_salida`, aquí solo va la dispersión.
        salida = nominal_salida
        for entrada in entradas:
            salida += entrada.sensibilidad * _muestra_magnitud(entrada, g)
        valores.append(salida)
        if limite is not None and salida <= limite:
            dentro += 1

    fraccion = None
    if limite is not None:
        fraccion = Decimal(dentro) / Decimal(muestras)

    avisos = _avisos_normalidad(valores)
    return fraccion, avisos


def _avisos_normalidad(valores: Sequence[Decimal]) -> list[str]:
    """La salida simulada ¿se parece a una normal?  Si no, se avisa.

    Se usa la asimetría y la **curtosis** (la normal tiene curtosis 3).  Con
    menos de 8 muestras la curtosis no significa nada: se dice y no se juzga.
    """
    n = len(valores)
    if n < 8:
        return [f"con {n} muestras la normalidad de la salida no se juzga"]
    ctx = make_context()
    media = sum(valores, Decimal(0)) / Decimal(n)
    varianza = sum(((x - media) ** 2 for x in valores), Decimal(0)) / Decimal(n)
    if varianza <= 0:
        return ["la salida simulada no tiene dispersión: la normalidad no se juzga"]
    sigma = ctx.sqrt(varianza)
    tercer_momento = sum(((x - media) ** 3 for x in valores), Decimal(0)) / Decimal(n)
    cuarto_momento = sum(((x - media) ** 4 for x in valores), Decimal(0)) / Decimal(n)
    asimetria = tercer_momento / (sigma ** 3)
    curtosis = cuarto_momento / (varianza ** 2)

    avisos: list[str] = []
    if abs(asimetria) > UMBRAL_ASIMETRIA:
        avisos.append(
            f"la salida simulada no es normal (asimetría {asimetria:.3f}, "
            f"límite ±{UMBRAL_ASIMETRIA}): el rendimiento por la normal es solo aproximado"
        )
    if not (UMBRAL_CURTOSIS_MIN <= curtosis <= UMBRAL_CURTOSIS_MAX):
        avisos.append(
            f"la salida simulada no es normal (curtosis {curtosis:.3f}, "
            f"rango [{UMBRAL_CURTOSIS_MIN}, {UMBRAL_CURTOSIS_MAX}]): "
            "el rendimiento por la normal es solo aproximado"
        )
    return avisos
