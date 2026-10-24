# SPDX-License-Identifier: MIT
"""CI-9 (ola 24): el op-amp real en los filtros, más allá de la GBW.

Con el MNA en `s` (`filtros_mna_s`) de cada etapa, con fuentes de prueba en
serie con la entrada `+` de cada op-amp (`componentes_netlist(fuentes=True)`):

- **Excursión y slew rate**: el módulo de la tensión en la salida de cada
  op-amp (también los internos del KHN o del Tow-Thomas) para una entrada
  senoidal de amplitud `Vp`, multiplicado por lo que dan las etapas de
  delante. Se **muestrea** en una rejilla logarítmica (evidencia en esos
  puntos). El slew rate que hace falta es `máx 2π·f·|V(f)|`.
- **Offset en continua** (`s = 0`): cada `Vos` y cada corriente de
  polarización `Ib` (entrando por las dos entradas) por separado, pasado por
  la ganancia en continua de las etapas siguientes; peor caso = suma de
  valores absolutos. Si una etapa no tiene camino de continua (FDNR), el
  sistema es singular y se dice.
- **Ruido**: densidad a la salida con la tensión de ruido `en` de cada
  op-amp (blanca) y el ruido térmico `4kTR` de cada resistencia del filtro;
  el valor eficaz se integra por trapecios en una rejilla logarítmica (una
  aproximación numérica, declarada).

Estos análisis usan op-amps **ideales** salvo por la fuente que se estudia
(el error de mezclar `Vos` o `en` con la GBW es de segundo orden): no hay
corriente de ruido, CMRR, PSRR ni resistencia de salida.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros_mna_s import (
    MnaS,
    SistemaSingular,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt

__all__ = ["BOLTZMANN", "AnalisisOpAmp", "analiza_opamps"]

#: Constante de Boltzmann (J/K), valor exacto del SI desde 2019.
BOLTZMANN = Decimal("1.380649e-23")

_CERO = Decimal(0)
_UNO = Decimal(1)


@dataclass(frozen=True)
class AnalisisOpAmp:
    excursion: tuple          # (etapa, nudo, amplitud máx V, frecuencia)
    sr_necesario: Decimal
    offset: Decimal | None    # V a la salida, peor caso
    offset_detalle: tuple     # (etapa, contribución V)
    offset_motivo: str
    ruido_densidad: tuple     # (f, V/√Hz)
    ruido_rms: Decimal | None
    ruido_motivo: str


def _jw(f: Decimal) -> DecimalComplex:
    return DecimalComplex(_CERO, Decimal(2) * decimal_pi() * f)


def _producto(etapas, hasta: int, s: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(_UNO, _CERO)
    for etapa in etapas[:hasta]:
        acc = acc * etapa.tf.evaluate(s)
    return acc


def _despues(etapas, desde: int, s: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(_UNO, _CERO)
    for etapa in etapas[desde:]:
        acc = acc * etapa.tf.evaluate(s)
    return acc


def analiza_opamps(etapas: tuple, circuito_etapa, frecuencias: tuple, *,
                   ajuste: Decimal, vin_pico: Decimal, vos: Decimal | None,
                   ib: Decimal | None, en: Decimal | None,
                   temperatura: Decimal = Decimal(300)) -> AnalisisOpAmp:
    """`circuito_etapa(etapa, None, fuentes=True, registro=dict)` da el netlist."""
    excursion = []
    sr = _CERO
    offset_total = _CERO
    offset_detalle = []
    offset_motivo = ""
    densidades = [_CERO] * len(frecuencias)
    ruido_motivo = ""
    dos_pi = Decimal(2) * decimal_pi()
    for i, etapa in enumerate(etapas):
        registro: dict = {}
        circuito = circuito_etapa(etapa, None, fuentes=True, registro=registro)
        mna = MnaS(circuito)
        opamps = registro.get("opamps", [])
        # Excursión y slew rate (entrada senoidal de amplitud vin_pico).
        maximos = {out: (_CERO, _CERO) for _f, _m, _n, out in opamps}
        for k, f in enumerate(frecuencias):
            s = _jw(f)
            delante = _producto(etapas, i, s).modulus() * vin_pico
            x = mna.resuelve(s, {"V1": _UNO})
            for _fuente, _mas, _menos, out in opamps:
                amplitud = x[out].modulus() * delante
                if amplitud > maximos[out][0]:
                    maximos[out] = (amplitud, f)
                sr = max(sr, dos_pi * f * amplitud)
            # Ruido: fuentes de la etapa, por lo que queda detrás.
            if en is not None:
                detras = (_despues(etapas, i + 1, s).modulus() * ajuste) ** 2
                for fuente, _mas, _menos, _out in opamps:
                    t = mna.resuelve(s, {fuente: _UNO})["out"].modulus()
                    densidades[k] += en * en * t * t * detras
                for comp in circuito.components:
                    if comp.type != "R":
                        continue
                    r = comp.value.to_base()
                    corriente = 4 * BOLTZMANN * temperatura / r   # A²/Hz
                    t = mna.resuelve(s, {}, ((comp.pins["1"], comp.pins["2"],
                                              _UNO),))["out"].modulus()
                    densidades[k] += corriente * t * t * detras
        for out, (amp, f) in maximos.items():
            excursion.append((i + 1, out, amp, f))
        # Offset en continua.
        if vos is not None or ib is not None:
            if offset_motivo:
                continue
            try:
                cero = DecimalComplex(_CERO, _CERO)
                detras = abs(_despues(etapas, i + 1, cero).re) * ajuste
                for fuente, mas, menos, _out in opamps:
                    if vos is not None:
                        v = mna.resuelve(cero, {fuente: vos})["out"].re
                        offset_detalle.append((i + 1, f"Vos {fuente}", v * detras))
                    if ib is not None:
                        for nudo in (mas, menos):
                            if nudo == "0":
                                continue
                            v = mna.resuelve(cero, {}, ((nudo, "0", ib),))["out"].re
                            offset_detalle.append((i + 1, f"Ib en {nudo}", v * detras))
            except SistemaSingular:
                offset_motivo = (f"la etapa {i + 1} ({etapa.topologia}) no tiene "
                                 "camino de continua: el offset no está definido")
    if not offset_motivo and (vos is not None or ib is not None):
        offset_total = sum((abs(c) for _e, _n, c in offset_detalle), _CERO)
    offset = None if offset_motivo or (vos is None and ib is None) else offset_total
    ruido = ()
    rms = None
    if en is not None:
        ruido = tuple((f, decimal_sqrt(d)) for f, d in zip(frecuencias, densidades))
        acc = _CERO
        for k in range(1, len(frecuencias)):
            acc += (densidades[k] + densidades[k - 1]) / 2 * (frecuencias[k]
                                                              - frecuencias[k - 1])
        rms = decimal_sqrt(acc)
        ruido_motivo = (f"trapecios en {len(frecuencias)} puntos de "
                        f"{frecuencias[0]:.4g} a {frecuencias[-1]:.4g} Hz")
    return AnalisisOpAmp(tuple(excursion), sr, offset, tuple(offset_detalle),
                         offset_motivo, ruido, rms, ruido_motivo)


def valida(vin_pico, sr, vsat, vos, ib, en) -> None:
    for nombre, valor in (("Vp", vin_pico), ("SR", sr), ("Vsat", vsat)):
        if valor is not None and valor <= 0:
            raise EntradaInvalida(f"{nombre} tiene que ser positivo")
    for nombre, valor in (("Vos", vos), ("Ib", ib), ("en", en)):
        if valor is not None and valor < 0:
            raise EntradaInvalida(f"{nombre} no puede ser negativo")
