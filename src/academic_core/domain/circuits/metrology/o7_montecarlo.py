"""CI-12.3 O7: el Monte Carlo sembrado que verifica el GUM (GUM-S1, §13.4.1).

El motor calcula la incertidumbre combinada ``u_c`` de forma **analítica** (GUM,
propagación de primer orden) y aquí se la **verifica por simulación**: el
Monte Carlo da su propia desviación típica ``u_MC`` y su intervalo de
cobertura.  Si no concuerdan, la linealización de primer orden no vale para ese
modelo — y eso hay que decirlo, no suponerlo.

Reutilización (aquí no se reescribe estadística):

* ``metrology.o3_circuit._cholesky`` — el factor de la matriz de correlación,
  en Decimal, para el muestreo gaussiano **correlacionado** ✓.
* ``mathlab.probabilidad.normal_std`` y ``mathlab.eventos.Generador`` — el
  muestreo normal y el uniforme **sembrado** (SplitMix64) ✓.
* ``mathlab.probabilidad.distribucion`` — la ley t de Student con su muestreo ✓.
* ``mathlab.estadistica.descriptiva`` — la media y la varianza **exactas** en
  `Fraction` ✓.

Lo **nuevo** (y es poco): el muestreo **no gaussiano** por entrada (uniforme,
triangular, en U) con su semi anchura deducida de la incertidumbre estándar, el
intervalo de cobertura por percentiles y el veredicto de concordancia.

Límite declarado: el correlacionado solo se aplica si las entradas que están
correlacionadas son gaussianas; si alguna no lo es, el muestreo es independiente y la
correlación se **declara no aplicada** (con aviso), porque una cópula gaussiana
no puede representar una suma de uniformes correlacionadas sin más trabajo.

El paquete ``metrology`` es **Decimal-only** y sin motor propio (guardas F8-O
O-033/O-060): aquí no se importa ``math`` ni se recalcula estadística.
"""

from __future__ import annotations

from academic_core.errors import limite_superado

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Mapping, Sequence

from academic_core.domain.circuits.gum import (
    CorrelationMatrix,
    GUMResult,
    InputQuantity,
    MeasurementModel,
)
from academic_core.domain.circuits.math.trig import decimal_sqrt, make_context
from academic_core.domain.circuits.mathlab.estadistica import descriptiva
from academic_core.domain.circuits.mathlab.eventos import Generador
from academic_core.domain.circuits.mathlab.probabilidad_distribuciones import distribucion as distribucion_ley, normal_std
from academic_core.domain.circuits.metrology.errors import (
    MetrologyError,
    MetrologyStatus,
)
from academic_core.domain.circuits.metrology.o3_circuit import (
    _cholesky,
)

#: Muestras por defecto.  GUM-S1 propone 10^6; 10^4 es el orden de magnitud con el que el
#: intervalo de cobertura se estabiliza al 1 %.
MUESTRAS_POR_DEFECTO = 10000

#: CI-16 E6 (§19.2): tope de muestras del GUM-S1 (1 000 000, el del spec para incertidumbre).
#: Antes el muestreo independiente no tenía ninguno: cualquier número se aceptaba y la memoria
#: crecía sin límite (~0,9 KB por muestra con dos entradas). Con el plazo de 60 s de
#: `application.plazo`, en la práctica una simulación se corta mucho antes del tope.
MAX_MUESTRAS_GUM = 1_000_000

#: Tolerancia con la que se acepta que la simulación confirma el GUM.
#: Con M = 10^4, el error de muestreo de la desviación típica es del orden
#: 1/sqrt(2M) ~ 0,7 %, así que un 5 % es holgado y no hace pasar por bueno
#: un desacuerdo real.
TOLERANCIA_CONCORDANCIA = Decimal("0.05")

#: Distribuciones que se muestrean con la cópula gaussiana.
_GAUSSIANAS = ("normal", "student_t", "explicit")

#: El factor que convierte la media anchura en la incertidumbre estándar.
_FACTORES = {
    "rectangular": "3",
    "triangular": "6",
    "ushape": "2",
}


@dataclass(frozen=True)
class ResultadoMonteCarlo:
    """Lo que el Monte Carlo dice del modelo de medida."""

    muestras: int
    semilla: int
    media: Decimal
    desviacion: Decimal
    intervalo: tuple[Decimal, Decimal]
    cobertura: Decimal
    u_analitica: Decimal
    diferencia_relativa: Decimal
    concordancia: bool
    avisos: tuple[str, ...] = ()
    valores: tuple[Decimal, ...] = ()

    @property
    def resumen(self) -> str:
        return (
            f"u_MC = {self.desviacion} ; u_c = {self.u_analitica} ; "
            f"diferencia relativa = {self.diferencia_relativa}"
        )


def _percentil(ordenados: Sequence[Decimal], p: Decimal) -> Decimal:
    """El percentil tipo 7 (interpolación lineal entre ordenados).

    ``mathlab.estadistica`` tiene el cuantil tipo 7, pero es privado; aquí se
    reimplementa con la misma definición (R-7, Hyndman & Fan) y se declara.
    """
    n = len(ordenados)
    if n == 0:
        raise MetrologyError(MetrologyStatus.INVALID, "el percentil necesita datos")
    if n == 1:
        return ordenados[0]
    h = Decimal(n - 1) * p
    j = int(h)
    if j >= n - 1:
        return ordenados[-1]
    g = h - Decimal(j)
    return (Decimal(1) - g) * ordenados[j] + g * ordenados[j + 1]


def _semianchura(entrada: InputQuantity) -> Decimal:
    """La semi anchura de la distribución declarada a partir de ``u_i``."""
    nombre = str(entrada.distribution).strip().lower()
    factor = _FACTORES.get(nombre)
    if factor is None:
        raise MetrologyError(
            MetrologyStatus.INVALID,
            f"distribución no muestreable: {entrada.distribution!r}",
        )
    ctx = make_context()
    return entrada.standard_uncertainty * ctx.sqrt(Decimal(factor))


def _muestra_gaussiana(entrada: InputQuantity, g: Generador, t_escalada: bool = True) -> Decimal:
    """Una muestra de una entrada gaussiana (normal o t)."""
    sigma = entrada.standard_uncertainty
    if str(entrada.distribution).strip().lower() == "student_t":
        nu = entrada.degrees_of_freedom
        if nu == float("inf") or nu <= 0:
            raise MetrologyError(
                MetrologyStatus.INVALID, "la t de Student necesita grados de libertad finitos"
            )
        ley = distribucion_ley("t", {"nu": Decimal(str(nu))})
        # La t muestrea con desviación típica nu/(nu-2): se escala para que la
        # entrada conserve su incertidumbre estándar declarada.
        factor = (decimal_sqrt(Decimal(str(nu - 2)) / Decimal(str(nu)), make_context())
                  if t_escalada and nu > 2 else Decimal(1))
        return Decimal(str(ley.muestra(g))) * sigma * factor
    return Decimal(str(normal_std(g))) * sigma


def _muestra_no_gaussiana(entrada: InputQuantity, g: Generador) -> Decimal:
    """Una muestra de una entrada uniforme, triangular o en U."""
    a = _semianchura(entrada)
    nombre = str(entrada.distribution).strip().lower()
    if nombre == "rectangular":
        return Decimal(str(g.uniforme() * 2 - 1)) * a
    if nombre == "triangular":
        return Decimal(str(g.uniforme() + g.uniforme() - 1)) * a
    # en U: la arcoseno del suplemento 1 del GUM (6.4.6), la de una magnitud que oscila entre -a y a.
    while True:                                              # el seno de un ángulo al azar, desde un punto al azar del círculo
        x, y = 2 * g.uniforme() - 1, 2 * g.uniforme() - 1
        if 0 < x * x + y * y <= 1:
            return Decimal(str((x * x - y * y) / (x * x + y * y))) * a


def simular_gum(
    model: MeasurementModel,
    inputs: Mapping[str, InputQuantity],
    *,
    semilla: int,
    muestras: int = MUESTRAS_POR_DEFECTO,
    u_analitica: Decimal | None = None,
    cobertura: Decimal = Decimal("0.95"),
    correlation: CorrelationMatrix | None = None,
    resultado: GUMResult | None = None,
    t_escalada: bool = True,
) -> ResultadoMonteCarlo:
    """El Monte Carlo sembrado del GUM: ``u_MC`` frente a ``u_c`` y el intervalo.

    ``resultado`` (o ``u_analitica``) es la propagación analítica que se quiere
    verificar; si no se da, se toma la de ``resultado``.

    ``t_escalada=False`` muestrea la t como manda el suplemento 1 del GUM (6.4.9): sin encogerla para que su
    desviación típica sea ``u``. Es lo que hace falta para comparar intervalos de cobertura.
    """
    if isinstance(semilla, bool) or not isinstance(semilla, int) or semilla < 0:
        raise MetrologyError(
            MetrologyStatus.INVALID, "el Monte Carlo exige una semilla entera >= 0"
        )
    if isinstance(muestras, bool) or not isinstance(muestras, int):
        raise MetrologyError(MetrologyStatus.INVALID, "el número de muestras debe ser un entero")
    if muestras < 2:
        raise MetrologyError(MetrologyStatus.INVALID, "el Monte Carlo exige al menos 2 muestras")
    if muestras > MAX_MUESTRAS_GUM:
        mensaje = f"el Monte Carlo admite como mucho {MAX_MUESTRAS_GUM} muestras (pedidas {muestras})"
        raise limite_superado(MetrologyError(MetrologyStatus.INVALID, mensaje), mensaje)
    if not inputs:
        raise MetrologyError(MetrologyStatus.INVALID, "hace falta al menos una entrada")

    nombres = sorted(inputs)
    avisos: list[str] = []

    if u_analitica is None:
        if resultado is None:
            raise MetrologyError(
                MetrologyStatus.INVALID,
                "simular_gum necesita la u_c analítica (resultado o u_analitica)",
            )
        u_analitica = resultado.combined_standard_uncertainty

    def gaussiana(nombre: str) -> bool:
        return str(inputs[nombre].distribution).strip().lower() in _GAUSSIANAS

    todos_gaussianos = all(map(gaussiana, nombres))
    pares_correlacion: dict[tuple[str, str], Decimal] = {}
    if correlation is not None:
        for (v1, v2), valor in correlation.correlations.items():
            if v1 != v2 and valor != 0:
                pares_correlacion[(v1, v2)] = Decimal(str(valor))
    juntas = sorted({v for par in pares_correlacion for v in par} & set(nombres))
    if not all(map(gaussiana, juntas)):
        avisos.append(
            "la correlación no se aplica: hay entradas no gaussianas y la cópula "
            "gaussiana solo cubre el caso gaussiano"
        )
        pares_correlacion, juntas = {}, []

    triangular = _cholesky(
        [[Decimal(1) if a == b else pares_correlacion.get((a, b), Decimal(0)) for b in juntas] for a in juntas]
    ) if juntas else []
    comunes = {inputs[n].degrees_of_freedom for n in juntas if str(inputs[n].distribution).strip().lower() == "student_t"}
    # lecturas simultáneas: la t es conjunta, con el mismo divisor para todas
    nu_comun = int(min(comunes)) if not t_escalada and len(comunes) == 1 and min(comunes) <= 100 else 0

    g = Generador(semilla)
    muestras_por_iteracion = []
    for _ in range(muestras):
        fila: dict[str, Decimal] = {}
        if juntas:
            z = [Decimal(str(normal_std(g))) for _ in juntas]
            ensancha = Decimal(1)
            if nu_comun:
                ensancha = Decimal(str((nu_comun / sum(normal_std(g) ** 2 for _ in range(nu_comun))) ** 0.5))
            for i, nombre in enumerate(juntas):
                suma = sum((triangular[i][k] * z[k] for k in range(i + 1)), Decimal(0))
                fila[nombre] = inputs[nombre].nominal_value + inputs[nombre].standard_uncertainty * suma * ensancha
        for nombre in nombres:
            if nombre not in fila:
                entrada = inputs[nombre]
                valor = _muestra_gaussiana(entrada, g, t_escalada) if gaussiana(nombre) else _muestra_no_gaussiana(entrada, g)
                fila[nombre] = entrada.nominal_value + valor
        muestras_por_iteracion.append(fila)

    valores: list[Decimal] = []
    unidades = {nombre: inputs[nombre].unit for nombre in nombres}
    for fila in muestras_por_iteracion:
        try:
            valores.append(model.evaluate(dict(fila), input_units=unidades))
        except Exception as exc:  # noqa: BLE001 — el motor decide qué es INVALID
            raise MetrologyError(
                MetrologyStatus.NUMERIC_ERROR, f"el modelo no se pudo evaluar: {exc}"
            ) from exc

    ordenados = sorted(valores)
    descript = descriptiva([Fraction(v) for v in ordenados])
    media = Decimal(descript.media.numerator) / Decimal(descript.media.denominator)
    if descript.var_n is None:
        raise MetrologyError(MetrologyStatus.NUMERIC_ERROR, "la simulación no tiene varianza")
    varianza = Decimal(descript.var_n.numerator) / Decimal(descript.var_n.denominator)
    desviacion = decimal_sqrt(varianza, make_context())

    alfa = (Decimal(1) - cobertura) / Decimal(2)
    intervalo = (
        _percentil(ordenados, alfa),
        _percentil(ordenados, Decimal(1) - alfa),
    )

    if u_analitica > 0:
        diferencia = abs(desviacion - u_analitica) / u_analitica
    else:
        diferencia = Decimal(0) if desviacion == 0 else Decimal("Infinity")
    concordancia = diferencia <= TOLERANCIA_CONCORDANCIA

    if not todos_gaussianos:
        avisos.append(
            "hay entradas no gaussianas: la salida simulada puede no ser normal y la "
            "comparación con la u_c del GUM es solo orientativa"
        )
    if not concordancia:
        avisos.append(
            f"la simulación NO confirma el GUM: la diferencia relativa es "
            f"{diferencia} (tolerancia {TOLERANCIA_CONCORDANCIA})"
        )

    return ResultadoMonteCarlo(
        muestras=muestras,
        semilla=semilla,
        media=media,
        desviacion=desviacion,
        intervalo=intervalo,
        cobertura=cobertura,
        u_analitica=u_analitica,
        diferencia_relativa=diferencia,
        concordancia=concordancia,
        avisos=tuple(avisos),
        valores=tuple(valores),
    )
