# SPDX-License-Identifier: MIT
"""CI-9 (ola 24): op-amp real en los filtros — excursión, slew rate, offset,
ruido y segundo polo.

Oráculos a mano (no salen del MNA):

- **Ruido de un RC con seguidor**: `∫ 4kTR/(1+(f/fc)²) df =
  4kTR·fc·[atan(f/fc)]` más `en²·Δf` del seguidor (ganancia 1).
- **Offset de un Sallen-Key de ganancia unidad**: `Vos` pasa con ganancia 1
  y la `Ib` de la entrada `+` cae en `R1 + R2`.
- **Offset de un MFB**: ganancia de ruido en continua `1 + R2/R1`.
- **Slew rate de un Butterworth de 2.º orden**: `máx ω·|H(jω)|` vale
  `ω0/√2` (en `ω = ω0`, con `Ap = 3,0103 dB`).
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.filtros import (
    circuito_etapa,
    disena_filtro,
    frecuencias_naturales,
)
from academic_core.domain.engineering.circuits.filtros_opamp import (
    BOLTZMANN,
    analiza_opamps,
)
from academic_core.domain.engineering.circuits.filtros_topologias import (
    OpAmpReal,
    disena_etapa,
)

A3DB = "3.0102999566398119521373889472449302676818988146211"


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


def test_ruido_de_un_rc_con_seguidor():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "10", n=1,
                           en="1e-8")
    etapa, = filtro.etapas
    r = float(etapa.magnitudes["R"])
    fc = 1000.0
    fmin, fmax = 1000 / 100, 4000 * 10
    kt = float(BOLTZMANN) * 300
    esperado = math.sqrt(4 * kt * r * fc * (math.atan(fmax / fc) - math.atan(fmin / fc))
                         + 1e-16 * (fmax - fmin))
    obtenido = float(filtro.magnitudes["Op-amp real · ruido eficaz a la salida"])
    # Trapecios en 60 puntos logarítmicos: error de integración < 2 %.
    assert obtenido == pytest.approx(esperado, rel=2e-2)


def test_densidad_de_ruido_en_continua_es_4ktr_mas_en2():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), None, Decimal("1e-8"))
        r = etapa.magnitudes["R"]
        res = analiza_opamps((etapa,), circuito_etapa, (Decimal("0.001"),),
                             ajuste=Decimal(1), vin_pico=Decimal(1), vos=None,
                             ib=None, en=Decimal("1e-8"))
        esperado = (4 * BOLTZMANN * 300 * r + Decimal("1e-16")).sqrt()
    assert abs(res.ruido_densidad[0][1] - esperado) <= Decimal("1e-9") * esperado


def test_offset_de_sallen_key():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                           vos="1e-3", ib="1e-7")
    etapa, = filtro.etapas
    assert etapa.topologia == "sallen-key"
    v = etapa.magnitudes
    esperado = Decimal("1e-3") + Decimal("1e-7") * (v["R1"] + v["R2"])
    obtenido = filtro.magnitudes["Op-amp real · offset a la salida (peor caso)"]
    assert abs(obtenido - esperado) <= Decimal("1e-25") * esperado


def test_offset_de_mfb_con_ganancia_de_ruido():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal(12), Decimal("1e-8"))
        assert etapa.topologia == "mfb"
        v = etapa.magnitudes
        res = analiza_opamps((etapa,), circuito_etapa, (Decimal(100),),
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=Decimal("1e-3"), ib=None, en=None)
    assert abs(res.offset - Decimal("1e-3") * (1 + v["R2"] / v["R1"])) <= Decimal("1e-40")


def test_offset_no_definido_en_el_fdnr():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           tecnologia="gic", vos="1e-3")
    assert filtro.magnitudes["Op-amp real · offset a la salida (peor caso)"] == "no definido"


def test_slew_rate_de_butterworth_2():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                           sr="1e9", vin_pico="1")
    w0 = 2 * math.pi * 1000
    obtenido = float(filtro.magnitudes["Op-amp real · slew rate necesario"])
    # Muestreo: el máximo de la rejilla no supera el analítico y queda cerca.
    assert obtenido <= w0 / math.sqrt(2) * (1 + 1e-12)
    assert obtenido >= 0.97 * w0 / math.sqrt(2)
    assert not _fallos(filtro)


def test_slew_rate_y_saturacion_insuficientes_se_declaran():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40", sr="1000",
                           vsat="0.5", vin_pico="1")
    fallos = _fallos(filtro)
    assert "el slew rate del op-amp cubre el necesario (muestreo)" in fallos
    assert "ninguna salida de op-amp pasa de Vsat (muestreo)" in fallos


def test_khn_registra_las_salidas_internas():
    filtro = disena_filtro("eliptico", "1000", "1", "2000", "40", vsat="15")
    nudos = [k for k in filtro.magnitudes if k.startswith("Op-amp real · excursión")]
    # Dos KHN: cuatro op-amps cada uno.
    assert len(nudos) == 8


def test_segundo_polo_anade_un_polo_por_op_amp():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"), Decimal("1e-8"))
        uno, _m = frecuencias_naturales(etapa, OpAmpReal(Decimal("1e5"), Decimal("1e7")))
        dos, _m = frecuencias_naturales(
            etapa, OpAmpReal(Decimal("1e5"), Decimal("1e7"), Decimal("2e7")))
    assert len(dos) == len(uno) + 1
    assert max(p.re for p in dos) < 0


def test_segundo_polo_bajo_desestabiliza_y_se_declara():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           alta_q="khn", gbw="1e7", f2="2e5", n=8)
    clave = ("con op-amps reales, cada etapa es estable (frecuencias naturales "
             "del circuito con el macromodelo)")
    detalle = {n: (ok, d) for n, ok, d in filtro.verificacion}
    assert clave in detalle
    # Se informa; el resultado concreto depende del margen de fase del lazo.
    assert "Re(p) máx" in detalle[clave][1]
