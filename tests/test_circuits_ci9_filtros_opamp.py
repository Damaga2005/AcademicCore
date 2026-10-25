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
- **Camino real del op-amp (ola 31)**: la excursión exacta del netlist con
  macromodelo (`gbw`/`ro`/`cmrr`) se contrasta con el **muestreo del mismo
  netlist**, que es otro camino numérico (evaluación directa frente a
  Cramer + DFT inversa + derivada logarítmica), y con la `H(s)` de diseño
  para comprobar que el macromodelo la separa.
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


def test_offset_definido_en_el_fdnr_con_polarizacion():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           tecnologia="gic", vos="1e-3")
    offset = filtro.magnitudes["Op-amp real · offset a la salida (peor caso)"]
    assert offset != "no definido"
    assert Decimal(offset) > 0
    # Con op-amp real la polarización quita el polo en el origen: estable.
    real = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                         tecnologia="gic", gbw="1e7")
    detalle = {n: (ok, d) for n, ok, d in real.verificacion}
    clave = ("con el modelo real (macromodelo del op-amp, OTA no ideal y "
             "polarización del FDNR), cada etapa es estable")
    assert clave in detalle
    assert detalle[clave][0]
    assert "Re(p) máx = -" in detalle[clave][1]


def test_slew_rate_de_butterworth_2():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                           sr="1e9", vin_pico="1")
    w0 = 2 * math.pi * 1000
    obtenido = float(filtro.magnitudes["Op-amp real · slew rate necesario"])
    # Exacto en la salida de la etapa: máximo de ω·|H| en ω = ω0.
    assert obtenido == pytest.approx(w0 / math.sqrt(2), rel=1e-12)
    assert not _fallos(filtro)


def test_excursion_exacta_en_la_salida_de_la_etapa():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                           sr="1e9", vin_pico="1")
    exacta = {n: v for n, v, _u, _d in filtro.filas
              if "excursión" in n and "exacta" in n}
    assert exacta
    # A baja frecuencia el paso bajo vale 1; la excursión es ~Vp.
    valor = Decimal(exacta["Op-amp real · excursión etapa 1 (out, exacta)"])
    assert valor == pytest.approx(1, rel=1e-6)


def test_slew_rate_y_saturacion_insuficientes_se_declaran():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40", sr="1000",
                           vsat="0.5", vin_pico="1")
    fallos = _fallos(filtro)
    assert ("el slew rate del op-amp cubre el necesario (exacto en la "
            "salida de cada etapa cuando se certifica; muestreo en el "
            "resto)") in fallos
    assert ("ninguna salida de op-amp pasa de Vsat (exacto en la salida de "
            "cada etapa cuando se certifica; muestreo en el resto y en los "
            "nudos internos)") in fallos


def test_khn_registra_las_salidas_internas():
    filtro = disena_filtro("eliptico", "1000", "1", "2000", "40", vsat="15")
    nudos = [k for k in filtro.magnitudes if k.startswith("Op-amp real · excursión")]
    # Dos KHN con tres nudos internos cada uno (hp, bp y lp), más la salida
    # exacta de cada etapa.
    assert len([k for k in nudos if "exacta" not in k]) == 6
    assert len([k for k in nudos if "exacta" in k]) == 2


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
    clave = ("con el modelo real (macromodelo del op-amp, OTA no ideal y "
             "polarización del FDNR), cada etapa es estable")
    detalle = {n: (ok, d) for n, ok, d in filtro.verificacion}
    assert clave in detalle
    # Se informa; el resultado concreto depende del margen de fase del lazo.
    assert "Re(p) máx" in detalle[clave][1]


# -- Ola 27: CMRR, ro, corriente de ruido, OTA no ideal y polarización --------

def _h_etapa(etapa, opamp, f=Decimal(100)):
    from academic_core.domain.engineering.circuits.filtros import (
        _h_mna,
    )
    h, _m = _h_mna(circuito_etapa(etapa, opamp), (f,))[0]
    return h.modulus()


def test_cmrr_finito_desvia_la_ganancia():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"))
        ideal = _h_etapa(etapa, OpAmpReal(Decimal("1e5"), Decimal("1e12")))
        real = _h_etapa(etapa, OpAmpReal(Decimal("1e5"), Decimal("1e12"),
                                         None, None, Decimal("100")))
    rel = abs(real / ideal - 1)
    # El error de modo común es del orden de A0/CMRR / A0 = 1/CMRR.
    assert rel == pytest.approx(Decimal("0.01"), rel=Decimal("0.5"))


def test_ro_de_salida_desvia_la_ganancia():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"))
        ideal = _h_etapa(etapa, OpAmpReal(Decimal("1e5"), Decimal("1e12")))
        real = _h_etapa(etapa, OpAmpReal(Decimal("1e5"), Decimal("1e12"),
                                         None, Decimal("1e5")))
    assert real != ideal
    assert abs(real / ideal - 1) < Decimal("1e-4")


def test_corriente_de_ruido_anade_ruido():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"))
        rejilla = (Decimal(10), Decimal(100), Decimal(1000), Decimal(10000))
        sin = analiza_opamps((etapa,), circuito_etapa, rejilla,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None, temperatura=Decimal(0))
        con = analiza_opamps((etapa,), circuito_etapa, rejilla,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None,
                             in_noise=Decimal("1e-9"), temperatura=Decimal(0))
    assert sin.ruido_rms is None
    assert con.ruido_rms > 0
    assert con.ruido_incluye_corriente


def test_ota_no_ideal_cambia_la_respuesta_y_es_estable():
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OtaReal,
    )
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"), tecnologia="ota")
        ideal = _h_etapa(etapa, None)
        real = _h_etapa(etapa, None, Decimal(100))
        # El netlist real se construye con ota_model por el mismo camino.
        from academic_core.domain.engineering.circuits.filtros import (
            _h_mna,
        )
        h_real = _h_mna(circuito_etapa(etapa, None,
                                       ota_model=OtaReal(Decimal("1e6"),
                                                         Decimal("1e7"))),
                        (Decimal(100),))[0][0]
        real = h_real.modulus()
        polos, motivo = frecuencias_naturales(
            etapa, None, ota_model=OtaReal(Decimal("1e6"), Decimal("1e7")))
    assert real != ideal
    assert polos is not None, motivo
    assert max(p.re for p in polos) < 0


def test_polarizacion_del_fdnr_quita_el_polo_en_el_origen():
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OpAmpReal,
    )
    etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                         Decimal("1e-8"), tecnologia="gic")
    op = OpAmpReal(Decimal("1e5"), Decimal("1e7"))
    sin, _m = frecuencias_naturales(etapa, op)
    con, _m = frecuencias_naturales(etapa, op, bias=True)
    assert any(abs(p.re) <= Decimal("1e-18") for p in sin)
    assert all(p.re < 0 for p in con)


# -- Ola 31: camino real exacto con el macromodelo del op-amp -----------------

# Rejilla de la prueba: 13 puntos logarítmicos entre 10 Hz y 40 kHz.
_REJILLA_31 = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))


def _opamp_31() -> OpAmpReal:
    # A0 = 1e5, GBW = 100 kHz, ro = 10 kΩ y CMRR = 100: con R del orden de
    # 20 kΩ el macromodelo se separa del diseño en ~1 %.
    return OpAmpReal(Decimal("1e5"), Decimal("1e5"), None,
                     Decimal("10000"), Decimal("100"))


def test_excursion_real_del_opamp_se_separa_del_diseno_y_coincide_con_el_muestreo():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"))
        res = analiza_opamps((etapa,), circuito_etapa, _REJILLA_31,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None, opamp=_opamp_31())
    # Los dos caminos exactos existen: el de diseño y el del netlist real.
    assert len(res.excursion_exacta) == 1
    assert len(res.excursion_real) == 1
    _e, diseno, _f = res.excursion_exacta[0]
    _e, real, f_real = res.excursion_real[0]
    # El macromodelo separa la excursión real de la de diseño.
    assert abs(real / diseno - 1) > Decimal("0.005")
    # La muestra de `out` usa las TFs reales y coincide con el exacto real
    # salvo por la resolución de la rejilla.
    muestras = {nudo: amp for _e, nudo, amp, _f in res.excursion
                if nudo == "out"}
    assert muestras["out"] == pytest.approx(real, rel=Decimal("1e-3"))
    # El slew real se certifica y entra en el máximo; con ro y CMRR finitos
    # supera al de diseño por el polo de GBW y el término de modo común.
    assert res.sr_real is not None
    assert res.sr_necesario >= res.sr_real
    assert res.sr_necesario > res.sr_exacto
    assert res.real_motivo == ""
    assert f_real > 0


def test_sin_macromodelo_del_opamp_no_se_activa_el_camino_real():
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"),
                             Decimal("1e-8"))
        res = analiza_opamps((etapa,), circuito_etapa, _REJILLA_31,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None)
    # Sin gbw/ro/cmrr no hay netlist real: el exacto de diseño sigue.
    assert res.excursion_exacta
    assert res.excursion_real == ()
    assert res.sr_real is None
    assert res.real_motivo == ""


def test_el_servicio_pasa_el_macromodelo_al_camino_real():
    filtro = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                           sr="1e9", vin_pico="1", gbw="1e5", ro="10000",
                           cmrr="100")
    detalle = {n: d for n, _v, _u, d in filtro.filas}
    assert "Op-amp real · excursión etapa 1 (out, exacta real)" in detalle
    # Con macromodelo se conserva también la muestra de `out` (contraste).
    assert "Op-amp real · excursión etapa 1 (out)" in detalle
    assert "real = " in detalle["Op-amp real · slew rate necesario"]
    # Sin gbw/ro/cmrr el camino real no se activa ni se anuncia.
    sin = disena_filtro("butterworth", "1000", A3DB, "4000", "20", n=2,
                        sr="1e9", vin_pico="1")
    nombres = [n for n, _v, _u, _d in sin.filas]
    assert not any("exacta real" in n for n in nombres)
    detalle = {n: d for n, _v, _u, d in sin.filas}
    assert "real = " not in detalle["Op-amp real · slew rate necesario"]
