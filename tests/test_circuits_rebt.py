# SPDX-License-Identifier: MIT
"""L15 (2026-11-10, decimonovena tanda): las tablas del REBT que publica el BOE.

Qué prueban estas pruebas y qué no:

* que `rebt_datos.py` es lo que el extractor saca del HTML (su huella) y que el
  módulo lo lee bien: casillas contadas a mano sobre el volcado del texto
  consolidado del 2026-11-10 (una por tabla), orden y monotonía de cada tabla, las
  dos filas anómalas, las ocho caídas de tensión y los rechazos;
* la relación J·√t ≈ k de las tablas de cortocircuito (identidad física: comprueba
  que filas y columnas no están cruzadas);
* de punta a punta con `linea.py`.

**No** prueban que el BOE no tenga erratas (hay dos filas sospechosas, declaradas),
ni que el texto siga vigente: eso lo mira la prueba `external`, que descarga el
texto del día y lo compara, y que no corre en la CI.
"""

from __future__ import annotations

import importlib.util
import pathlib
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import linea
from academic_core.domain.circuits.circuits import rebt as R
from academic_core.domain.circuits.circuits import rebt_datos as RD
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _extractor():
    ruta = pathlib.Path(__file__).with_name("circuits_rebt_extrae.py")
    spec = importlib.util.spec_from_file_location("circuits_rebt_extrae", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_la_huella_es_la_de_los_datos_y_la_fuente_esta_declarada():
    assert _extractor().huella(RD.DATOS) == RD.HUELLA
    assert R.FUENTE["url"] == "https://www.boe.es/buscar/act.php?id=BOE-A-2002-18099"
    assert R.FUENTE["descargado"] == "2026-11-10"
    assert len(R.FUENTE["sha256_html"]) == 64 and R.FUENTE["huella_datos"] == RD.HUELLA


# una casilla por tabla, leída del volcado del BOE (no del módulo)
@pytest.mark.parametrize("args, esperado", [
    (("Al", "XLPE", "unipolares", 16, "enterrada"), 97),
    (("Al", "PVC", "tripolar", 400, "enterrada"), 445),
    (("Al", "EPR", "unipolares", 630, "enterrada"), 680),
    (("Cu", "XLPE", "unipolares", 6, "enterrada"), 72),
    (("Cu", "PVC", "tripolar", 95, "enterrada"), 265),
    (("Cu", "EPR", "tripolar", 240, "enterrada"), 505),
    (("Al", "XLPE", "unipolares", 16, "aire"), 67),
    (("Al", "PVC", "tripolar", 300, "aire"), 335),
    (("Cu", "EPR", "unipolares", 630, "aire"), 915),
    (("Cu", "PVC", "tripolar", 6, "aire"), 36),
    (("cobre", "xlpe", "Unipolares", "50", "Enterrada"), 230),
])
def test_intensidades_casillas_del_boe(args, esperado):
    assert R.intensidad_admisible(*args) == esperado


def test_cada_tabla_crece_con_la_seccion_y_ordena_los_aislamientos():
    for mat in ("Cu", "Al"):
        for inst in ("enterrada", "aire"):
            for disp in ("unipolares", "tripolar"):
                tablas = {a: R.tabla_intensidades(mat, a, disp, inst, tal_cual=True)
                          for a in ("XLPE", "EPR", "PVC")}
                for a, t in tablas.items():
                    vals = list(t.values())
                    assert list(t) == sorted(t) and vals == sorted(vals), (mat, inst, disp, a)
                    assert len(t) == (16 if disp == "unipolares" else 14) - (mat == "Al") * 2
                anomalas = {s for _t, m, i, d, s, _x in R.ANOMALIAS
                            if (m, i, d) == (mat.upper(), inst.upper(), disp.upper())}
                for s in tablas["PVC"]:
                    if s not in anomalas:
                        assert tablas["XLPE"][s] >= tablas["EPR"][s] >= tablas["PVC"][s]
            # el cobre lleva más que el aluminio a igual sección
            cu = R.tabla_intensidades("Cu", "PVC", "unipolares", inst)
            al = R.tabla_intensidades("Al", "PVC", "unipolares", inst)
            assert all(cu[s] > al[s] for s in al)


def test_las_dos_filas_anomalas_se_rehusan_y_se_declaran():
    assert [(t, m, i, d, s) for t, m, i, d, s, _x in R.ANOMALIAS] == [
        ("ITC-BT-07, tabla 12", "CU", "AIRE", "TRIPOLAR", F(70)),
        ("ITC-BT-07, tabla 4", "AL", "ENTERRADA", "TRIPOLAR", F(70))]
    for aisl in ("XLPE", "EPR"):
        with pytest.raises(EntradaInvalida, match="Posible errata"):
            R.intensidad_admisible("Al", aisl, "tripolar", 70)
    assert R.intensidad_admisible("Al", "EPR", "tripolar", 70, tal_cual=True) == 220
    assert R.intensidad_admisible("Al", "XLPE", "tripolar", 70, tal_cual=True) == 205
    assert R.intensidad_admisible("Al", "PVC", "tripolar", 70) == 170       # el PVC no está en duda
    assert R.intensidad_admisible("Al", "EPR", "unipolares", 70) == 215     # ni la otra disposición
    assert F(70) not in R.tabla_intensidades("Cu", "EPR", "tripolar", "aire")
    assert F(70) in R.tabla_intensidades("Cu", "EPR", "tripolar", "aire", tal_cual=True)


def test_rechazos_de_las_intensidades():
    with pytest.raises(EntradaInvalida, match="no está tabulada"):
        R.intensidad_admisible("Cu", "XLPE", "unipolares", 60)
    with pytest.raises(EntradaInvalida, match="no está tabulada"):
        R.intensidad_admisible("Al", "XLPE", "unipolares", 6)       # el aluminio empieza en 16
    with pytest.raises(EntradaInvalida, match="sin valor"):
        R.intensidad_admisible("Cu", "XLPE", "tripolar", 500)
    assert F(500) not in R.tabla_intensidades("Cu", "XLPE", "tripolar")
    for malo in (("Fe", "XLPE", "unipolares", 16), ("Cu", "goma", "unipolares", 16),
                 ("Cu", "XLPE", "bipolar", 16)):
        with pytest.raises(EntradaInvalida):
            R.intensidad_admisible(*malo)
    with pytest.raises(EntradaInvalida, match="instalación"):
        R.intensidad_admisible("Cu", "XLPE", "unipolares", 16, "bandeja")
    with pytest.raises(EntradaInvalida, match="float"):
        R.intensidad_admisible("Cu", "XLPE", "unipolares", 16.0)


def test_factores_casillas_del_boe_y_condiciones_de_referencia():
    # en las condiciones de la tabla el factor es 1
    assert R.factor_temperatura("XLPE", 25) == 1 and R.factor_temperatura("PVC", 25) == 1
    assert R.factor_temperatura("EPR", 40, "aire") == 1
    assert R.factor_resistividad("unipolares", 1) == 1 and R.factor_profundidad("0,7") == 1
    assert R.factor_agrupacion(0, 1) == 1
    # casillas
    assert R.factor_temperatura("PVC", 40) == F(82, 100)
    assert R.factor_temperatura("XLPE", 10) == F(111, 100)
    assert R.factor_temperatura("PVC", 60, "aire") == F(58, 100)
    assert R.factor_temperatura("EPR", 10, "aire") == F(127, 100)
    assert R.factor_resistividad("tripolar", "1.40") == F(89, 100)
    assert R.factor_resistividad("unipolares", "2,80") == F(66, 100)
    assert R.factor_profundidad("1.20") == F(95, 100) and R.factor_profundidad("0.4") == F(103, 100)
    assert R.factor_agrupacion(0, 2) == F(80, 100) and R.factor_agrupacion("0.07", 6) == F(6, 10)
    assert R.factor_agrupacion("0.25", 12) == F(62, 100)
    # monotonía: más calor, más resistividad, más hondo o más cables, menos intensidad
    t6 = [R.factor_temperatura("PVC", t) for t in range(10, 55, 5)]
    assert t6 == sorted(t6, reverse=True)
    t8 = [R.factor_agrupacion("0.10", n) for n in (2, 3, 4, 5, 6, 8, 10, 12)]
    assert t8 == sorted(t8, reverse=True)
    assert all(R.factor_agrupacion("0.25", n) >= R.factor_agrupacion(0, n)
               for n in (2, 3, 4, 5, 6, 8, 10, 12))


def test_los_factores_no_se_interpolan():
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.factor_temperatura("PVC", 27)
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.factor_resistividad("tripolar", "1.5")
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.factor_agrupacion("0.12", 3)
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.factor_agrupacion(0, 7)
    with pytest.raises(EntradaInvalida, match="entero"):
        R.factor_agrupacion(0, 2.0)
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.factor_temperatura("PVC", 55)          # la tabla 6 acaba en 50; la 13 llega a 60


def test_temperaturas_maximas():
    assert R.temperatura_maxima("XLPE") == (90, 250) and R.temperatura_maxima("EPR") == (90, 250)
    assert R.temperatura_maxima("PVC", 300) == (70, 160)
    assert R.temperatura_maxima("PVC", 400) == (70, 140)
    with pytest.raises(EntradaInvalida, match="da la sección"):
        R.temperatura_maxima("PVC")


def test_cortocircuito_casillas_y_la_ley_adiabatica():
    assert R.densidad_cortocircuito("Cu", "XLPE", "0.1") == 449
    assert R.densidad_cortocircuito("Cu", "PVC", 3, 400) == 59
    assert R.densidad_cortocircuito("Al", "PVC", "0.5", 240) == 106
    assert R.densidad_cortocircuito("Al", "EPR", 1) == 93 == R.k_cortocircuito("Al", "EPR")
    with pytest.raises(EntradaInvalida, match="da la sección"):
        R.densidad_cortocircuito("Cu", "PVC", 1)
    with pytest.raises(EntradaInvalida, match="no se interpola"):
        R.densidad_cortocircuito("Cu", "XLPE", "0.4")
    # J(t)·√t = k salvo el redondeo a amperios enteros de la tabla (y un 2 % más en
    # 0,1 s, donde el reglamento redondea más): filas y columnas no están cruzadas
    for mat in ("Cu", "Al"):
        for aisl, sec in (("XLPE", None), ("PVC", 240), ("PVC", 400)):
            k = R.k_cortocircuito(mat, aisl, sec)
            for t in ("0.1", "0.2", "0.3", "0.5", "1.5", "2.0", "2.5", "3.0"):
                j = R.densidad_cortocircuito(mat, aisl, t, sec)
                assert abs(float(j) * float(F(t)) ** 0.5 - float(k)) < 0.03 * float(k), (mat, aisl, t)
    # el cobre aguanta más que el aluminio y el XLPE más que el PVC
    assert R.k_cortocircuito("Cu", "XLPE") > R.k_cortocircuito("Al", "XLPE")
    assert R.k_cortocircuito("Cu", "XLPE") > R.k_cortocircuito("Cu", "PVC", 240) \
        > R.k_cortocircuito("Cu", "PVC", 400)


def test_caidas_de_tension_y_sus_frases():
    assert R.caida_maxima("interior_vivienda") == F(3, 100)
    assert R.caida_maxima("interior_alumbrado") == F(3, 100)
    assert R.caida_maxima("interior_otros_usos") == F(5, 100)
    assert R.caida_maxima("lga_contadores_centralizados") == F(5, 1000)
    assert R.caida_maxima("lga_centralizaciones_parciales") == F(1, 100)
    assert R.caida_maxima("di_contadores_en_varios_lugares") == F(5, 1000)
    assert R.caida_maxima("di_contadores_concentrados") == F(1, 100)
    assert R.caida_maxima("di_un_solo_usuario") == F(15, 1000)
    assert "menor del 3 % de la tensión nominal" in R.CITAS["ITC-BT-19 2.2.2"]
    assert "0,5 por 100" in R.CITAS["ITC-BT-14"] and "1,5%" in R.CITAS["ITC-BT-15"]
    assert "0,70 m" in R.CITAS["ITC-BT-07 (condiciones de las tablas 4 y 5)"]
    with pytest.raises(EntradaInvalida, match="tramo"):
        R.caida_maxima("acometida")


def test_si_la_frase_cambia_no_se_inventa_la_cifra():
    with pytest.raises(EntradaInvalida, match="ya no dice"):
        R._pct("menor del tres por ciento", r"menor del (\d+) %", "interior_vivienda")


def test_de_punta_a_punta_con_linea():
    """25 kW trifásicos a 400 V y cos φ = 0,9 (40,09 A) en cable tripolar de Cu con
    PVC enterrado: la primera sección de la tabla 5 con I_z ≥ I_b es 6 mm² (56 A); con
    tres ternas en contacto (0,70) y terreno a 40 ºC (0,82) hacen falta 56·0,574 =
    32,1 A < I_b, así que 10 mm² (75·0,574 = 43,05 A)."""
    ib = linea.intensidad("trifasica", 400, 25000, "0.9")
    tabla = R.tabla_intensidades("Cu", "PVC", "tripolar")
    assert linea.seccion_por_intensidad(ib, tabla).normalizada_mm2 == 6
    f = R.factor_agrupacion(0, 3) * R.factor_temperatura("PVC", 40)
    assert f == F(70, 100) * F(82, 100)
    corregida = {s: i * f for s, i in tabla.items()}
    assert linea.seccion_por_intensidad(ib, corregida).normalizada_mm2 == 10
    # cortocircuito: 10 kA durante 0,5 s con k = 115 → S ≥ 61,5 mm² → 70 mm²
    s = linea.seccion_por_cortocircuito(10000, "0.5", R.k_cortocircuito("Cu", "PVC", 70))
    assert s.normalizada_mm2 == 70


@pytest.mark.external
def test_el_boe_de_hoy_da_los_mismos_datos():
    """Descarga el texto consolidado y vuelve a extraer. No corre en la CI."""
    import urllib.request
    ext = _extractor()
    with urllib.request.urlopen(ext.URL, timeout=60) as resp:
        doc = resp.read().decode("utf-8", errors="replace")
    assert ext.extrae(doc) == RD.DATOS
