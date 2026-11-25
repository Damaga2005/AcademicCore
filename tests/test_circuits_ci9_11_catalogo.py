# SPDX-License-Identifier: MIT
"""CI-9.11 (ola 36): el catálogo CI-AN (§10.17) y los rangos del generador (§10.23).

1. **Ejemplos del spec**: cada ficha CI-AN-n que trae un ejemplo numérico se
   reproduce con el solver del dominio que la matriz enlaza. El oráculo es el
   número del temario (con las cifras con que lo da el spec). Las fichas sin
   ejemplo no aparecen aquí: su evidencia son sus pruebas propias.
2. **Completitud**: los 57 ítems CI-AN del spec están en la matriz trazable y
   todos sus símbolos se importan.
3. **Rangos del generador**: 200 semillas por familia; cada instancia cumple
   sus rangos y su restricción, que aquí se **recalcula** con fórmulas
   escritas en la prueba (no con el código que la comprobó al muestrear); la
   misma semilla da la misma instancia.

Hallazgos de esta ola que la prueba fija como regresión: `calc_orden_filtro`
evaluaba la atenuación con ε = 1 y salía «DIFIERE» con Ap = 1 dB (CI-AN-42);
`calc_sallen_key` con R4 = 0 no resolvía su segundo camino (CI-AN-43);
`calc_schmitt` llamaba «no inversor» a la fórmula del inversor (CI-AN-33).
"""

from __future__ import annotations

import importlib
import math
import re
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.rangos_generador import FAMILIAS, muestrea

C = "academic_core.domain.circuits.circuits."


def M(nombre):
    return importlib.import_module(C + nombre)


def _f(x) -> float:
    return float(x)


def _cerca(valor, esperado, rel):
    assert _f(valor) == pytest.approx(esperado, rel=rel), (valor, esperado)


# ---------------------------------------------------------------------------
# 1. Ejemplos del spec, ficha a ficha
# ---------------------------------------------------------------------------

def test_an01_efecto_de_carga():
    r = M("amplificacion").efecto_carga("100", "10k", "1k", "1k", "4k")
    assert all(ok for _t, ok, _d in r["verificacion"])
    _cerca(r["Avs"], 72.727, 1e-4)                         # 100·0,909·0,8
    assert round(_f(r["Avs_dB"]), 1) == 37.2


def test_an02_cascada_y_la_trampa_del_producto_en_vacio():
    r = M("amplificacion").cascada([("10", "10k", "5k"), ("20", "2k", "100")], "1k", "1k")
    assert all(ok for _t, ok, _d in r["verificacion"])
    esperado = 10 * (10 / 11) * (2 / 7) * 20 * (1000 / 1100)
    _cerca(r["Avs"], esperado, 1e-12)
    assert r["Av_vacio"] == 200 and _f(r["error_trampa"]) > 3


def test_an04_ec_con_y_sin_re():
    et = M("etapas")
    con = et.calc_ec_re_parcial("100", "1.324 mA", "2.2k", "inf", "0 ohm")
    sin = et.calc_ec_re_parcial("100", "1.324 mA", "2.2k", "inf", "1k")
    assert con.sello.ok and sin.sello.ok
    assert round(_f(con.valor["Gv"]), 1) == -112.7
    # El spec da ≈ −2,16 con la aproximación −RC/(re+RE); el exacto es −2,137.
    _cerca(sin.valor["Gv"], -2.16, 0.02)


def test_an12_polo_superior_por_miller():
    r = M("calc_dispositivos").calc_parasitas("51.2 mS", "15p", "2p", "56.3")
    assert r.sello.ok
    _cerca(r.valor["C_miller"], 114.6e-12, 1e-3)
    rth = 1000 * 2930 / (1000 + 2930)
    fh = 1 / (2 * math.pi * rth * (15e-12 + _f(r.valor["C_miller"])))
    assert round(fh / 1e6, 2) == 1.65


def test_an16_inversor():
    s = M("opamp_lab").resuelve_opamp("inversor", {"R1": "10k", "Rf": "100k"}, {"Vin": "1 V"})
    assert s.ganancia == -10


def test_an17_integrador_constante_rc():
    r = M("calc_integrador").calc_integrador("10k", "10n", "1 V", "13 V")
    assert r.sello.ok
    _cerca(1 / _f(r.valor["tau"]), 1e4, 1e-12)


def test_an18_instrumentacion():
    s = M("opamp_lab").resuelve_opamp("instrumentacion", {"R": "25k", "Rg": "1k", "R3": "10k", "R4": "10k"},
                                      {"V1": "0 V", "V2": "1 mV"})
    assert s.ganancia == 51


def test_an21_an22_gbw_y_plena_potencia():
    ol = M("opamp_lab")
    a = ol.analiza_opamp_real("no_inversor", "1k", "99k",
                              opamp={**ol.OPAMPS["741"], "gbw": "1e6", "sr": "0.5e6"}, vp="10 V")
    assert _f(a.fh) == 1e4
    assert round(_f(a.f_plena_potencia) / 1e3, 2) == 7.96


def test_an25_realimentacion():
    r = M("realimentacion").solve_realimentacion(Decimal("1e5"), Decimal("0.01"), "serie", "tension")
    assert r.t == 1000 and round(_f(r.af), 2) == 99.90
    _cerca(r.error, 0.001, 0.01)


def test_an29_margenes():
    e = M("estabilidad").solve_estabilidad("1000", ("1000", "1000000"))
    assert e.estable
    assert round(_f(e.margen_fase)) == 52
    _cerca(_f(e.omega_cruce_ganancia) / (2 * math.pi), 786e3, 0.005)
    assert round(_f(e.zeta_mf), 2) == 0.52
    # El spec da OS ≈ 15 % con ζ ≈ 0,52 (aproximación MF/100); con los polos
    # exactos ζ = 0,50 y OS = 16,3 %.
    _cerca(e.sobreimpulso, 16.28, 1e-3)


def test_an33_schmitt_inversor():
    r = M("calc_analogico").calc_schmitt("10k", "47k", "13 V")
    assert r.sello.ok and r.valor["tipo"] == "inversor"
    assert round(_f(r.valor["Vth"]), 2) == 2.28 and round(_f(r.valor["Vtl"]), 2) == -2.28
    ni = M("calc_analogico").calc_schmitt("10k", "47k", "13 V", tipo="no_inversor")
    assert ni.sello.ok
    _cerca(ni.valor["Vth"], 13 * 10 / 47, 1e-12)


def test_an36_wien():
    o = M("osciladores").disena_wien("10e3", "16e-9", "10e3", "25e3")
    assert round(_f(o.f0), 1) == 994.7
    assert o.magnitudes["Rf mínimo"] == 20000                  # Rf > 2Rg


def test_an37_desfase_rc():
    o = M("osciladores").disena_desfase_rc("10e3", "10e-9")
    assert round(_f(o.f0)) == 650 and o.ganancia_minima == 29


def test_an39_555():
    o = M("osciladores").disena_555_astable("4.7e3", "10e3", "10e-9")
    assert round(_f(o.magnitudes["f (1,44)"]) / 1e3, 2) == 5.83
    assert round(_f(o.duty) * 100, 1) == 59.5                   # duty como fracción
    m = M("osciladores").disena_555_monostable("10e3", "10e-9")
    _cerca(m.periodo, 1.1 * 10e3 * 10e-9, 1e-3)


def test_an41_colpitts():
    o = M("osciladores").disena_colpitts("10e-6", "1e-9", "1e-9")
    assert round(_f(o.f0) / 1e6, 2) == 2.25


def test_an42_orden_del_filtro():
    r = M("calc_analogico").calc_orden_filtro("1", "40", "1000", "2000")
    assert r.sello.ok, r.sello.detalle                            # regresión: decía DIFIERE
    assert r.valor["N"] == 8
    eps2 = 10 ** 0.1 - 1
    _cerca(r.valor["As_con_N-1"], 10 * math.log10(1 + eps2 * 2 ** 14), 1e-12)


def test_an43_sallen_key():
    r = M("analisis_filtros").calc_sallen_key("10k", "10k", "22n", "11n", "10k", "0 ohm")
    assert r.sello.ok, r.sello.detalle                            # regresión: R4 = 0
    assert round(_f(r.valor["f0"])) == 1023 and round(_f(r.valor["Q"]), 3) == 0.707


def test_an46_ruido_termico():
    r = M("calc_analogico").calc_ruido("10k", "300 K", "10 kHz")
    assert round(_f(r.valor["Vn"]) * 1e6, 2) == 1.29


def test_an48_bandgap():
    r = M("no_lineales_an").calc_bandgap()
    assert round(_f(r.valor["K_opt"]), 1) == 23.2
    assert round(_f(r.valor["Vref_opt"]), 2) == 1.25


def test_an50_pll():
    ko = str(2 * Decimal("3.14159265358979323846264338327950288") * 100000)
    r = M("sistemas_an").calc_pll("0.4", ko, "2 us")
    assert round(_f(r.valor["wn"]) / 1e5, 3) == 3.545 and round(_f(r.valor["zeta"]), 3) == 0.705


def test_an51_resolucion_y_enob():
    r = M("calc_analogico").calc_adc("12", "5 V", "68")
    assert round(_f(r.valor["SQNR_dB"])) == 74
    assert round(_f(r.valor["ENOB"]), 1) == 11.0
    assert round(_f(r.valor["LSB"]) * 1e3, 4) == 1.2207


def test_an52_dac_r2r():
    r = M("sistemas_an").calc_dac("r2r", "8", "5 V", "163")
    assert round(_f(r.valor["Vo_magnitud"]), 3) == 3.184


def test_an53_sar():
    r = M("conversion_ad").adc_sar("3.2", "5", 8)
    assert r.codigo == 163 and r.binario == "10100011"


# ---------------------------------------------------------------------------
# 2. Completitud del catálogo en la matriz
# ---------------------------------------------------------------------------

def test_los_57_items_ci_an_estan_enlazados_y_se_importan():
    spec = Path(__file__).resolve().parents[1] / "docs" / "labs" / "CIRCUITS_LAB.md"
    ids = set(re.findall(r"\*\*(CI-AN-\d{2}) —", spec.read_text(encoding="utf-8")))
    assert len(ids) == 57
    import importlib.util
    ruta = Path(__file__).with_name("circuits_matriz_datos.py")
    especificacion = importlib.util.spec_from_file_location("circuits_matriz_datos", ruta)
    datos = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(datos)
    enlaces = datos.ITEMS
    assert ids <= set(enlaces), sorted(ids - set(enlaces))
    base = "academic_core.domain.circuits"
    # CI-16 D10: los motores numpy del ciclo límite salieron del producto a
    # tests/oraculos; es la única excepción admitida y el ítem debe seguir
    # teniendo al menos un símbolo en el dominio.
    fuera_del_producto = {"or": "../../../../tests/oraculos"}
    for item in sorted(ids):
        simbolos, _limite = enlaces[item]
        assert simbolos, item
        en_dominio = 0
        for s in simbolos:
            modulo, nombre = s.split(":")
            corto, _, resto = modulo.partition(".")
            ruta = datos.PREFIJOS[corto]
            if ruta.startswith(".."):
                assert fuera_del_producto.get(corto) == ruta, (item, s)
                fichero = Path(__file__).parent / "oraculos" / (resto.replace(".", "/") + ".py")
                assert fichero.is_file(), (item, s)
                assert re.search(rf"^def {re.escape(nombre)}\(", fichero.read_text(encoding="utf-8"),
                                 re.MULTILINE), (item, s)
                continue
            en_dominio += 1                                    # CI-AN vive en el dominio
            modulo = ".".join(x for x in (base, ruta, resto) if x)
            assert hasattr(importlib.import_module(modulo), nombre), (item, s)
        assert en_dominio, item


# ---------------------------------------------------------------------------
# 3. Rangos del generador (§10.23)
# ---------------------------------------------------------------------------

def _en_rango(familia, inst):
    for nombre, (tipo, lo, hi, _u) in FAMILIAS[familia].items():
        v = inst.parametros[nombre]
        # La serie E puede redondear medio escalón fuera del rango continuo.
        holgura = Decimal("1.13") if nombre in ("R", "R1", "R2", "RC", "RE", "RL", "RG1", "RG2",
                                                 "RD", "RS", "C", "Rg") else Decimal(1)
        assert Decimal(lo) / holgura - Decimal("1e-9") <= v <= Decimal(hi) * holgura + Decimal("1e-9"), \
            (familia, nombre, v)


def _diodo_id(vs, r):
    # Shockley con I_S = 1e-14 A y V_T = 25,852 mV, resuelto aquí con brentq.
    from scipy.optimize import brentq
    vt, i_s = 0.025852, 1e-14
    vd = brentq(lambda v: r * i_s * (math.exp(v / vt) - 1) + v - vs, 0, vs, xtol=1e-15)
    return (vs - vd) / r


CASOS = [("union_pn", {}), ("diodo", {}), ("bjt", {}), ("bjt", {"saturacion": True}),
         ("mos", {}), ("mos", {"region": "triodo"}), ("mos", {"espuria": True}),
         ("etapa", {}), ("opamp", {}), ("filtro", {}), ("oscilador", {}), ("convertidor", {})]


@pytest.mark.parametrize("familia,opciones", CASOS)
def test_rangos_y_restricciones(familia, opciones):
    pytest.importorskip("scipy")
    vistos = set()
    for semilla in range(200):
        inst = muestrea(familia, semilla, **opciones)
        assert inst.familia == familia and inst.semilla == semilla and inst.version == 1
        _en_rango(familia, inst)
        p, d = inst.parametros, inst.derivados
        vistos.add(tuple(sorted(p.items())))
        if familia == "union_pn":
            vbi = 0.025852 * math.log(float(p["Na"]) * float(p["Nd"]) / 1e20)
            assert float(p["V"]) < vbi
            assert ("unilateral" in inst.etiquetas) == (max(p["Na"], p["Nd"]) / min(p["Na"], p["Nd"]) > 10)
        elif familia == "diodo":
            i_d = _diodo_id(float(p["Vs"]), float(p["R"]))
            assert 1e-4 <= i_d <= 0.02
            assert float(d["ID"]) == pytest.approx(i_d, rel=1e-9)
        elif familia == "bjt":
            sat = opciones.get("saturacion", False)
            assert (float(d["VCE"]) <= 0.3) == sat
            assert float(d["IC"]) > 0
        elif familia == "mos":
            k, vt = float(p["K"]), float(p["Vt"])
            i_d, vgs, vds = float(d["ID"]), float(d["VGS"]), float(d["VDS"])
            assert vgs > vt
            if vds >= vgs - vt:                               # saturación: ID = K(VGS−Vt)²
                assert opciones.get("region", "saturación") == "saturación"
                assert i_d == pytest.approx(k * (vgs - vt) ** 2, rel=1e-6)
            else:                                             # tríodo
                assert opciones.get("region") == "triodo"
                assert i_d == pytest.approx(k * (2 * (vgs - vt) * vds - vds ** 2), rel=1e-6)
            if opciones.get("espuria"):
                assert "raíz espuria" in inst.etiquetas
        elif familia == "etapa":
            rl = float(p["RC"]) * float(p["RL"]) / (float(p["RC"]) + float(p["RL"]))
            assert min(float(d["IC"]) * rl, float(d["VCE"]) - 0.2) >= 1
        elif familia == "opamp":
            assert p["G"] <= p["A0"] / 100
        elif familia == "filtro":
            assert p["GBW"] >= 20 * p["f0"] * p["Q"]
        elif familia == "oscilador":
            assert float(d["Rf"]) / float(p["Rg"]) >= 2.1                # Av ≥ 3·1,05 (5 %)
            f0 = 1 / (2 * math.pi * float(d["R"]) * float(p["C"]))
            assert float(d["f0"]) == pytest.approx(f0, rel=1e-12)
        elif familia == "convertidor":
            assert 4 <= int(p["N"]) <= 16
            assert float(d["LSB"]) == pytest.approx(float(p["Vref"]) / 2 ** int(p["N"]), rel=1e-15)
    assert len(vistos) > 150                                  # las semillas varían de verdad


@pytest.mark.parametrize("familia,opciones", CASOS)
def test_la_misma_semilla_da_la_misma_instancia(familia, opciones):
    a = muestrea(familia, 12345, **opciones)
    b = muestrea(familia, 12345, **opciones)
    assert a == b
    assert muestrea(familia, 12346, **opciones) != a


def test_resistencias_en_la_serie_pedida():
    from academic_core.domain.circuits.circuits.filtros import valores_serie
    e12 = set(valores_serie("E12"))
    for s in range(50):
        p = muestrea("bjt", s, serie="E12").parametros
        for nombre in ("R1", "R2", "RC", "RE"):
            mantisa = p[nombre].scaleb(-p[nombre].adjusted())
            assert mantisa.normalize() in {m.normalize() for m in e12} or mantisa == 10, (nombre, p[nombre])


def test_generador_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        muestrea("tiristor", 1)
    with pytest.raises(EntradaInvalida):
        muestrea("diodo", "1")
    with pytest.raises(EntradaInvalida):
        muestrea("mos", 1, region="corte")
