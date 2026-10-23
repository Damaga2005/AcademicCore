# SPDX-License-Identifier: MIT
"""CI-9 (olas 19 y 20): valores reales de los filtros activos (§10.11).

- **Series E**: las mantisas frente a la tabla de la norma IEC 60063 copiada
  aquí a mano (no derivada del código), el redondeo logarítmico y la
  especificación recomprobada con los valores de la serie, también por MNA.
- **Sensibilidades**: los valores clásicos de Sallen-Key, MFB y Tow-Thomas
  (derivados a mano de `ω0` y `Q` en función de los componentes) y la
  homogeneidad `ΣS^ω0_R = ΣS^ω0_C = −1`, `ΣS^Q = 0`.
- **GBW finita**: el macromodelo de un polo en el netlist frente a la
  expresión cerrada `A/(1+A)` del seguidor; con GBW muy alta el filtro
  coincide con el ideal y con GBW baja la verificación lo declara.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import (
    _h_mna,
    circuito_etapa,
    disena_filtro,
    normaliza_serie,
    valores_serie,
)
from academic_core.domain.engineering.circuits.filtros_topologias import (
    OpAmpReal,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi

LP = dict(fp="1000", fs="2000", ap_db="1", as_db="40")


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


def _sens(filtro, etapa: int) -> dict:
    return {s.componente: s for s in filtro.sensibilidades if s.etapa == etapa}


def _cerca(a, b, tol="1e-15") -> bool:
    return abs(Decimal(a) - Decimal(b)) <= Decimal(tol)


# -- 1. series E -----------------------------------------------------------------

#: IEC 60063, copiadas a mano de la tabla de la norma.
E12_IEC = ("1.0", "1.2", "1.5", "1.8", "2.2", "2.7", "3.3", "3.9", "4.7", "5.6",
           "6.8", "8.2")
E96_IEC_INICIO = ("1.00", "1.02", "1.05", "1.07", "1.10", "1.13", "1.15", "1.18",
                  "1.21", "1.24", "1.27", "1.30", "1.33", "1.37", "1.40", "1.43")
E96_IEC_FINAL = ("8.25", "8.45", "8.66", "8.87", "9.09", "9.31", "9.53", "9.76")


def test_las_series_coinciden_con_la_tabla_de_la_norma():
    assert valores_serie("E12") == tuple(Decimal(v) for v in E12_IEC)
    assert valores_serie("E6") == tuple(Decimal(v) for v in E12_IEC[::2])
    assert len(valores_serie("E24")) == 24
    assert Decimal("9.1") in valores_serie("E24")
    e96 = valores_serie("E96")
    assert len(e96) == 96
    assert e96[:16] == tuple(Decimal(v) for v in E96_IEC_INICIO)
    assert e96[-8:] == tuple(Decimal(v) for v in E96_IEC_FINAL)
    assert len(valores_serie("E48")) == 48
    with pytest.raises(EntradaInvalida):
        valores_serie("E7")


@pytest.mark.parametrize("valor, serie, esperado", [
    ("4600", "E12", "4700"),
    ("10000.8477", "E24", "10000"),
    ("9600", "E12", "10000"),      # cruza la década
    ("1.04e-8", "E6", "1.0e-8"),
    ("1.04e-8", "E96", "1.05e-8"),
    ("0.0000000221", "E12", "2.2e-8"),
])
def test_el_redondeo_es_al_valor_mas_cercano_en_escala_logaritmica(
        valor, serie, esperado):
    assert normaliza_serie(Decimal(valor), serie) == Decimal(esperado)


def test_con_valores_de_la_serie_se_recomprueba_la_especificacion():
    filtro = disena_filtro("butterworth", serie_r="E96", serie_c="E12", **LP)
    assert len(filtro.etapas_serie) == len(filtro.etapas)
    for etapa in filtro.etapas_serie:
        for nombre, valor, _u in etapa.componentes:
            serie = "E96" if nombre.startswith("R") else "E12"
            mantisa = valor.scaleb(-valor.adjusted())
            assert mantisa in valores_serie(serie)
    nombres = [n for n, _ok, _d in filtro.verificacion]
    assert ("con valores de la serie, el netlist resuelto por MNA reproduce "
            "su H(s)") in nombres
    assert "con valores de la serie, el netlist resuelto por MNA reproduce su H(s)" \
        not in _fallos(filtro)
    # La atenuación en fp con los valores de la serie, recalculada aquí por
    # MNA del circuito redondeado (sin las fórmulas del dominio).
    from academic_core.domain.engineering.circuits.filtros import _circuito
    with localcontext() as ctx:
        ctx.prec = 50
        h, _m = _h_mna(_circuito(filtro.etapas_serie, "x"),
                       (Decimal(1000),))[0]
        atenuacion = -Decimal(20) * (h * DecimalComplex(filtro.ajuste,
                                                        Decimal(0))
                                     ).modulus().log10()
    assert abs(atenuacion - filtro.magnitudes["Serie · atenuación en fp"]) \
        <= Decimal("1e-20")


def test_una_serie_gruesa_puede_incumplir_y_se_dice():
    filtro = disena_filtro("chebyshev1", serie_r="E6", serie_c="E6", n=8, **LP)
    assert ("con valores de la serie se sigue cumpliendo Ap y As (bordes y "
            "muestreo)") in _fallos(filtro)


# -- 2. sensibilidades -----------------------------------------------------------

def test_sallen_key_de_r_iguales_tiene_las_sensibilidades_del_libro():
    # ω0 = 1/√(R1R2C1C2) ⇒ S^ω0 = −½ a cada uno. Q = √(R1R2C1C2)/(C2(R1+R2))
    # ⇒ S^Q_C1 = ½, S^Q_C2 = −½, S^Q_R1 = ½ − R1/(R1+R2) = 0 con R1 = R2.
    filtro = disena_filtro("butterworth", n=2, fp="1000", fs="2000",
                           ap_db="3.0102999566398119521", as_db="10")
    s = _sens(filtro, 1)
    for x in ("R1", "R2", "C1", "C2"):
        assert _cerca(s[x].s_w0, "-0.5")
    assert _cerca(s["C1"].s_q, "0.5") and _cerca(s["C2"].s_q, "-0.5")
    assert _cerca(s["R1"].s_q, "0") and _cerca(s["R2"].s_q, "0")


def test_mfb_y_tow_thomas_tienen_las_sensibilidades_del_libro():
    filtro = disena_filtro("chebyshev1", n=8, **LP)
    i_mfb = [i for i, e in enumerate(filtro.etapas, 1) if e.topologia == "mfb"][0]
    s = _sens(filtro, i_mfb)
    # MFB: ω0 = 1/√(R2R3C1C2): R1 no interviene.
    assert _cerca(s["R1"].s_w0, "0")
    for x in ("R2", "R3", "C1", "C2"):
        assert _cerca(s[x].s_w0, "-0.5")
    tt = disena_filtro("chebyshev1", n=8, alta_q="tow-thomas", **LP)
    i_tt = [i for i, e in enumerate(tt.etapas, 1)
            if e.topologia == "tow-thomas-pb"][0]
    s = _sens(tt, i_tt)
    # Tow-Thomas: ω0 = √(R6/(R5·R3·R4·C1·C2)), Q = ω0·R2·C1.
    for x, v in (("R3", "-0.5"), ("R4", "-0.5"), ("R5", "-0.5"), ("R6", "0.5"),
                 ("R1", "0"), ("R2", "0")):
        assert _cerca(s[x].s_w0, v)
    assert _cerca(s["R2"].s_q, "1") and _cerca(s["R1"].s_q, "0")


@pytest.mark.parametrize("tipo, kw", [
    ("eliptico", LP), ("chebyshev2", dict(LP, respuesta="paso_alto",
                                          fp="2000", fs="1000")),
    ("butterworth", dict(fs="600", fp="900", fp2="1100", fs2="1650",
                         ap_db="1", as_db="40", respuesta="paso_banda"))])
def test_homogeneidad_de_las_sensibilidades(tipo, kw):
    filtro = disena_filtro(tipo, **kw)
    for i, etapa in enumerate(filtro.etapas, 1):
        s = list(_sens(filtro, i).values())
        assert _cerca(sum(x.s_w0 for x in s if x.componente[0] == "R"), -1)
        assert _cerca(sum(x.s_w0 for x in s if x.componente[0] == "C"), -1)
        if etapa.q is not None:
            assert _cerca(sum(x.s_q for x in s if x.componente[0] == "R"), 0)
            assert _cerca(sum(x.s_q for x in s if x.componente[0] == "C"), 0)
    assert "las sensibilidades cumplen la homogeneidad (ΣS^ω0_R = ΣS^ω0_C = " \
           "−1, ΣS^Q = 0)" not in _fallos(filtro)


def test_el_peor_caso_lineal_es_la_suma_de_sensibilidad_por_tolerancia():
    filtro = disena_filtro("butterworth", n=2, fp="1000", fs="2000",
                           ap_db="3.0102999566398119521", as_db="10",
                           tol_r="0.01", tol_c="0.05")
    # |S^ω0| = ½ para dos R al 1 % y dos C al 5 % ⇒ 0,01 + 0,05 = 0,06.
    assert _cerca(filtro.magnitudes["Etapa 1 · Δf0/f0 peor caso"], "0.06",
                  "1e-14")
    # |S^Q| = ½ para las dos C ⇒ 0,05.
    assert _cerca(filtro.magnitudes["Etapa 1 · ΔQ/Q peor caso"], "0.05",
                  "1e-14")


# -- 3. GBW finita ---------------------------------------------------------------

def test_el_macromodelo_del_seguidor_coincide_con_a_entre_1_mas_a():
    filtro = disena_filtro("chebyshev1", n=3, **LP)
    rc = filtro.etapas[0]
    assert rc.topologia == "rc"
    opamp = OpAmpReal(Decimal("1e5"), Decimal("1e6"))
    with localcontext() as ctx:
        ctx.prec = 50
        f = Decimal(50000)
        h, _m = _h_mna(circuito_etapa(rc, opamp), (f,))[0]
        s = DecimalComplex(Decimal(0), Decimal(2) * decimal_pi() * f)
        uno = DecimalComplex(Decimal(1), Decimal(0))
        wa = Decimal(2) * decimal_pi() * opamp.gbw / opamp.a0
        a = DecimalComplex(opamp.a0, Decimal(0)) / (
            uno + s / DecimalComplex(wa, Decimal(0)))
        r, c = rc.magnitudes["R"], rc.magnitudes["C"]
        esperado = (uno / (uno + s * DecimalComplex(r * c, Decimal(0)))) * (
            a / (uno + a))
        assert (h - esperado).modulus() <= Decimal("1e-40")


def test_con_gbw_muy_alta_el_circuito_real_coincide_con_el_ideal():
    # A0 y GBW muy altas a la vez: con A0 = 1e5 el error de ganancia finita
    # (≈1/A0 por etapa) ya mueve 0,006 dB el borde de un Chebyshev.
    filtro = disena_filtro("chebyshev1", gbw="1e12", a0="1e12", **LP)
    reales = [(f, a) for f, a, _m in filtro.gbw_real]
    assert reales and all(a is not None for _f, a in reales)
    with localcontext() as ctx:
        ctx.prec = 50
        for f, a in reales:
            ideal = -Decimal(20) * filtro.tf.evaluate(DecimalComplex(
                Decimal(0), Decimal(2) * decimal_pi() * f)).modulus().log10()
            assert abs(a - ideal) <= Decimal("1e-6")
    assert ("con op-amps de GBW finita (un polo, MNA) se sigue cumpliendo la "
            "especificación") not in _fallos(filtro)


def test_con_gbw_baja_se_declara_que_no_cumple():
    filtro = disena_filtro("chebyshev1", gbw="20e3", **LP)
    assert ("con op-amps de GBW finita (un polo, MNA) se sigue cumpliendo la "
            "especificación") in _fallos(filtro)
    assert "la GBW disponible cubre 20·f0·Q" in _fallos(filtro)


def test_el_servicio_lleva_las_opciones_de_valores_reales():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.filtro(
        "eliptico", respuesta="rechazo_banda", fp="600 Hz", fs="900 Hz",
        fs2="1100 Hz", fp2="1650 Hz", ap_db="1", as_db="40", n="",
        gbw="10 MHz", a0="100000", alta_q="khn", serie_r="E96", serie_c="E12",
        tol_r="1 %", tol_c="5")
    assert vista.estado == "SOLVED"
    assert vista.respuesta == "rechazo_banda"
    assert vista.sensibilidades
    assert any(f[0].startswith("Serie ·") for f in vista.filas)
    mal = app.engineering.filtro("butterworth", fp="1 kHz", fs="2 kHz",
                                 serie_r="E7")
    assert mal.estado == "INVALID_INPUT"


def test_el_panel_enseña_la_pestaña_de_sensibilidad(qtbot):
    from academic_core.ui.filtros import FiltroPanel
    filtro = disena_filtro("eliptico", **LP)
    panel = FiltroPanel()
    qtbot.addWidget(panel)
    panel.fijar(filtro)
    assert panel.sensibilidad.rowCount() == len(filtro.sensibilidades)
    assert panel.pestanas.tabText(2) == "Sensibilidad"
