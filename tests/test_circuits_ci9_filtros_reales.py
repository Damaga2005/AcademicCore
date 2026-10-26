# SPDX-License-Identifier: MIT
"""CI-9 (olas 19, 20, 29 y 30): valores reales de los filtros activos (§10.11).

- **Series E**: las mantisas frente a la tabla de la norma IEC 60063 copiada
  aquí a mano (no derivada del código), el redondeo logarítmico y la
  especificación recomprobada con los valores de la serie, también por MNA.
- **Sensibilidades**: los valores clásicos de Sallen-Key, MFB y Tow-Thomas
  (derivados a mano de `ω0` y `Q` en función de los componentes) y la
  homogeneidad `ΣS^ω0_R = ΣS^ω0_C = −1`, `ΣS^Q = 0`.
- **GBW finita**: el macromodelo de un polo en el netlist frente a la
  expresión cerrada `A/(1+A)` del seguidor; con GBW muy alta el filtro
  coincide con el ideal y con GBW baja la verificación lo declara.
- **Netlist real del OTA (olas 29 y 30)**: la excursión y el slew de la
  salida de cada etapa, primero sobre la `H(s)` de diseño y después sobre la
  función de red racional del MNA con `ota_ro`/`ota_gbw` (Cramer + DFT
  inversa), con el muestreo como contraste y cierre en falso si la guarda
  densa ve más de lo que aisló la derivada logarítmica.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.filtros import (
    _coste_cascada,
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


def test_serie_global_no_empeora_el_coste_del_filtro_entero():
    """La búsqueda global se juzga sobre la cascada, no sección a sección."""
    base = disena_filtro("butterworth", serie_r="E24", serie_c="E12", **LP)
    glob = disena_filtro("butterworth", serie_r="E24", serie_c="E12",
                         serie_global=True, **LP)
    bordes_paso, bordes_rechazo = [Decimal(1000)], [Decimal(2000)]
    c_base = _coste_cascada(list(base.etapas_serie), base.etapas,
                            bordes_paso, bordes_rechazo, Decimal(1),
                            Decimal(40))
    c_glob = _coste_cascada(list(glob.etapas_serie), glob.etapas,
                            bordes_paso, bordes_rechazo, Decimal(1),
                            Decimal(40))
    assert c_glob <= c_base
    clave = ("la búsqueda global de la serie E no empeora el coste del "
             "filtro entero (violación de Ap/As en los bordes)")
    detalle = {n: (ok, d) for n, ok, d in glob.verificacion}
    assert clave in detalle and detalle[clave][0]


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


# -- 6. OTA: excursión y slew (ola 29) -----------------------------------------

OTA_LP = dict(fp="1000", fs="2000", ap_db="1", as_db="40", tecnologia="ota")

NOMBRE_SR_OTA = ("el slew rate del OTA cubre el necesario (exacto en la "
                 "salida de cada etapa cuando se certifica; muestreo en el "
                 "resto)")
NOMBRE_VSAT_OTA = ("ninguna salida del OTA pasa de Vsat (exacto en la salida "
                   "de cada etapa cuando se certifica; muestreo en el resto y "
                   "en los nudos internos)")


def _ver(filtro) -> dict:
    return {n: (ok, d) for n, ok, d in filtro.verificacion}


def test_ota_slew_rate_insuficiente_y_suficiente_se_declara():
    bajo = disena_filtro("butterworth", **OTA_LP, ota_sr="1")
    alto = disena_filtro("butterworth", **OTA_LP, ota_sr="1e9")
    assert _ver(bajo)[NOMBRE_SR_OTA][0] is False
    assert _ver(alto)[NOMBRE_SR_OTA][0] is True


def test_ota_vsat_insuficiente_y_suficiente_se_declara():
    bajo = disena_filtro("butterworth", **OTA_LP, ota_vsat="0.01")
    alto = disena_filtro("butterworth", **OTA_LP, ota_vsat="100")
    assert _ver(bajo)[NOMBRE_VSAT_OTA][0] is False
    assert _ver(alto)[NOMBRE_VSAT_OTA][0] is True


def test_ota_muestrea_la_salida_y_el_slew_no_es_cero():
    # El OTA registra un seguidor por etapa; su salida es el nudo `out`, que
    # se muestrea para el slew y la excursión.
    from academic_core.domain.engineering.circuits.filtros_opamp import (
        analiza_opamps,
    )
    with con_precision():
        filtro = disena_filtro("butterworth", **OTA_LP)
        info = analiza_opamps(
            filtro.etapas, circuito_etapa,
            (Decimal(100), Decimal(1000), Decimal(10000)),
            ajuste=filtro.ajuste, vin_pico=Decimal(1),
            vos=None, ib=None, en=None, bias=True)
    assert {n for _e, n, _a, _f in info.excursion} == {"out"}
    assert info.sr_necesario > 0
    exactas = {e: a for e, a, _f in info.excursion_exacta}
    for etapa, _nudo, amp, _f in info.excursion:
        # El máximo exacto recorre toda la banda; el muestreo solo 3 puntos.
        assert exactas[etapa] >= amp * (1 - Decimal("1e-9"))


def test_ota_sr_vsat_y_offset_solo_se_admiten_donde_se_modelan():
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", **LP, ota_sr="1e6")
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", **LP, ota_vsat="5")
    # El OTA no es un op-amp real: `sr`/`vsat` son ambiguos y el modelo gm-C
    # no incluye offset ni ruido de entrada.
    for kw in (dict(sr="1e6"), dict(vsat="5"), dict(vos="1e-3"),
               dict(ib="1e-9"), dict(en="1e-8"), dict(in_noise="1e-12")):
        with pytest.raises(EntradaInvalida):
            disena_filtro("butterworth", **OTA_LP, **kw)


def test_el_servicio_lleva_slew_y_vsat_del_ota():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.filtro(
        "butterworth", fp="1 kHz", fs="2 kHz", ap_db="1", as_db="40",
        tecnologia="ota", ota_sr="1 V/us", ota_vsat="100 V")
    assert vista.estado == "SOLVED"
    ok, detalle = _ver(vista)[NOMBRE_SR_OTA]
    assert ok and "SR = 1000000 V/s" in detalle
    assert any(f[0] == "OTA · slew rate necesario" for f in vista.filas)


# -- 7. Netlist real del OTA: excursión y slew exactos (ola 30) ----------------

def _fila(filtro, nombre):
    for n, v, _u, _d in filtro.filas:
        if n == nombre:
            return v
    return None


def test_funcion_de_red_coincide_con_el_mna_directo():
    """Cramer + DFT inversa reproduce `V(out)/V(V1)` fuera de su rejilla.

    La reconstrucción usa `m = reactivos + 1` puntos de una circunferencia;
    se contrasta en frecuencias reales que no forman parte de esa rejilla y
    con el sistema resuelto directamente por eliminación con término
    independiente (otro camino sobre las mismas ecuaciones de Kirchhoff).
    """
    from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OtaReal,
    )
    from academic_core.domain.engineering.control.tf import make_tf
    with con_precision():
        filtro = disena_filtro("butterworth", **OTA_LP, n=2)
        etapa = filtro.etapas[0]
        mna = MnaS(circuito_etapa(
            etapa, None, fuentes=True,
            ota_model=OtaReal(Decimal("1e5"), Decimal("1e7"))))
        num, den = mna.funcion_de_red(
            "out", "V1", Decimal(2) * decimal_pi() * Decimal(1000))
        assert len(den) == mna.reactivos + 1
        tf = make_tf(num, den)
        for f in ("13", "137", "731", "2731", "9127"):
            s = DecimalComplex(Decimal(0),
                               Decimal(2) * decimal_pi() * Decimal(f))
            h = mna.resuelve(s, {"V1": Decimal(1)})["out"]
            ht = tf.evaluate(s)
            assert (ht - h).modulus() <= Decimal("1e-25") * max(
                h.modulus(), Decimal(1))
        # La puerta de aceptación rechaza una función que no es la del MNA.
        from academic_core.domain.engineering.circuits.filtros_opamp import (
            _tf_coincide_con_mna,
        )
        rejilla = tuple(Decimal(10) ** (Decimal(k) / Decimal(20))
                        for k in range(20, 81))
        assert _tf_coincide_con_mna(tf, mna, rejilla)
        doble = make_tf(tuple(c * 2 for c in num), den)
        assert not _tf_coincide_con_mna(doble, mna, rejilla)


def test_el_netlist_real_da_excursion_y_slew_distintos_del_diseno():
    """Con `ro` fuerte la salida real cae: no es la `H(s)` de diseño.

    La fila «exacta» es el máximo de la `H(s)` diseñada (~1 V); la «exacta
    real» sale del netlist gm-C con `ro` y `gbw`, y el muestreo de `out`
    tiene que coincidir con ella (es el mismo netlist, en la rejilla).
    """
    filtro = disena_filtro("butterworth", **OTA_LP, n=2, ota_ro="1e5",
                           ota_gbw="1e7", ota_vsat="100", ota_sr="1e9")
    diseno = Decimal(_fila(filtro, "OTA · excursión etapa 1 (out, exacta)"))
    real = Decimal(_fila(filtro, "OTA · excursión etapa 1 (out, exacta real)"))
    muestra = Decimal(_fila(filtro, "OTA · excursión etapa 1 (out)"))
    assert real < Decimal("0.9") * diseno
    assert real <= muestra * (Decimal(1) + Decimal("1e-25"))
    assert abs(muestra - real) <= Decimal("1e-20") * real
    ok, detalle = _ver(filtro)[NOMBRE_SR_OTA]
    assert ok and "real = " in detalle
    # El slew necesario es el máximo de las tres lecturas, no solo la real.
    necesaria = Decimal(_fila(filtro, "OTA · slew rate necesario"))
    assert necesaria > Decimal("5000")


def test_el_muestreo_de_la_segunda_etapa_usa_las_tfs_reales():
    """La muestra de `out` de la etapa 2 lleva delante el netlist real de la 1.

    Con la `H(s)` de diseño de la etapa anterior la muestra daría 0,979 V
    (el exacto de diseño de la cascada); con el netlist real coincide con el
    exacto real de la etapa 2 (0,932 V).
    """
    filtro = disena_filtro("butterworth", **OTA_LP, n=4, ota_ro="1e6",
                           ota_gbw="1e7", ota_vsat="100", ota_sr="1e9")
    exacta = Decimal(_fila(filtro, "OTA · excursión etapa 2 (out, exacta real)"))
    muestra = Decimal(_fila(filtro, "OTA · excursión etapa 2 (out)"))
    diseno = Decimal(_fila(filtro, "OTA · excursión etapa 2 (out, exacta)"))
    assert abs(muestra - exacta) <= Decimal("1e-20") * exacta
    assert abs(muestra - diseno) > Decimal("1e-3") * exacta


def test_la_guarda_densa_rechaza_un_maximo_que_la_derivada_no_vio():
    """`_max_cascada_real` falla cerrado si la guarda ve más que el candidato.

    `A/B = 1/(1+x)` decrece en `[1, 3]`: su máximo es 0,5 en `x = 1`. Una
    guarda que observa 0,6 (un máximo que el aislamiento por derivada no vio)
    tiene que anular el resultado, no devolver 0,5.
    """
    from academic_core.domain.engineering.circuits.filtros_opamp import (
        _max_cascada_real,
    )
    ab4 = (([Decimal(1)], [Decimal(1), Decimal(1)],
            [Decimal(0)], [Decimal(1)]),)
    xs = [Decimal(1), Decimal(2), Decimal(3)]
    dlog = [-Decimal("0.5"), -Decimal("0.333333333333333333333333333333333"),
            -Decimal("0.25")]
    assert _max_cascada_real(ab4, dlog, xs, Decimal(1), Decimal(3),
                             [Decimal("0.6")], [Decimal(1)], False) is None
    assert _max_cascada_real(ab4, dlog, xs, Decimal(1), Decimal(3),
                             [Decimal("0.5")], [Decimal(1)], False) == (
                                 Decimal("0.5"), Decimal(1))


def test_la_puerta_rechaza_una_reconstruccion_que_no_es_la_del_mna(monkeypatch):
    """`_tf_real_de_mna` no acepta una función de red que no reproduce el MNA.

    Se duplica el numerador que devuelve `MnaS.funcion_de_red` en los cinco
    radios que prueba: ninguno pasa el contraste con la resolución directa,
    así que la etapa se declara sin función de red en vez de usarla. Es la
    llamada a la puerta (no solo la puerta suelta) la que se ejerce aquí.
    """
    from academic_core.domain.engineering.circuits import filtros_opamp as fo
    from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OtaReal,
    )
    with con_precision():
        filtro = disena_filtro("butterworth", **OTA_LP, n=2)
        mna = MnaS(circuito_etapa(
            filtro.etapas[0], None, fuentes=True,
            ota_model=OtaReal(Decimal("1e5"), Decimal("1e7"))))
        rejilla = tuple(Decimal(10) ** (Decimal(k) / Decimal(20))
                        for k in range(20, 81))
        real = MnaS.funcion_de_red

        def doblada(self, salida, fuente="V1", escala=None):
            num, den = real(self, salida, fuente, escala)
            return tuple(Decimal(2) * c for c in num), den

        monkeypatch.setattr(MnaS, "funcion_de_red", doblada)
        tf, motivo = fo._tf_real_de_mna(mna, rejilla)
        assert tf is None
        assert "no coincide" in motivo


def test_un_cero_del_netlist_real_en_la_banda_no_se_certifica(monkeypatch):
    """Un cero del netlist real en la banda corta el análisis y se declara.

    `_extremos_cascada_real` exige `A_j/B_j > 0` en toda la rejilla. Con una
    `H(s)` sintética `(s² + x)/(s² + 3s + 1)` cuyo cero cae justo en un punto
    de la rejilla (no un filtro físico) lanza `EntradaInvalida`; y con el cero
    en el borde inferior de la banda real, `analiza_opamps` lo declara en vez
    de reventar: sin `sr_real`, sin fila real y con el camino de diseño
    intacto.
    """
    from academic_core.domain.engineering.circuits import filtros_opamp as fo
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OtaReal,
    )
    from academic_core.domain.engineering.control.tf import make_tf
    with con_precision():
        rejilla = tuple(Decimal(10) ** (Decimal(k) / Decimal(20))
                        for k in range(20, 81))
        # Con n=3 la rejilla es [1, 2, 4]: el cero en x = 2 cae en un punto.
        medio = make_tf((Decimal(1), Decimal(0), Decimal(2)),
                        (Decimal(1), Decimal(3), Decimal(1)))
        with pytest.raises(EntradaInvalida):
            fo._extremos_cascada_real((medio,), Decimal(1), Decimal(4),
                                      Decimal(1), n=3, n_guarda=3)
        filtro = disena_filtro("butterworth", **OTA_LP, n=2)
        # El cero en el borde inferior de la banda del análisis real.
        x_lo = (Decimal(2) * decimal_pi() * min(rejilla)) ** 2
        cero = make_tf((Decimal(1), Decimal(0), x_lo),
                       (Decimal(1), Decimal(3), Decimal(1)))
        monkeypatch.setattr(fo, "_tf_real_de_mna",
                            lambda mna, freqs, salida="out": (cero, ""))
        info = fo.analiza_opamps(
            filtro.etapas, circuito_etapa, rejilla, ajuste=filtro.ajuste,
            vin_pico=Decimal(1), vos=None, ib=None, en=None, bias=True,
            ota_model=OtaReal(Decimal("1e5"), Decimal("1e7")))
        assert info.sr_real is None
        assert info.excursion_real == ()
        assert "cero o un polo" in info.real_motivo
        assert info.excursion_exacta  # el camino de diseño sigue
        assert info.sr_necesario > 0


def test_sin_ota_ro_ni_gbw_no_se_activa_el_netlist_real():
    filtro = disena_filtro("butterworth", **OTA_LP, n=2, ota_vsat="100",
                           ota_sr="1e9")
    assert _fila(filtro, "OTA · excursión etapa 1 (out, exacta real)") is None
    from academic_core.domain.engineering.circuits.filtros_opamp import (
        analiza_opamps,
    )
    with con_precision():
        rejilla = tuple(Decimal(10) ** (Decimal(k) / Decimal(20))
                        for k in range(20, 81))
        info = analiza_opamps(filtro.etapas, circuito_etapa, rejilla,
                              ajuste=filtro.ajuste, vin_pico=Decimal(1),
                              vos=None, ib=None, en=None, bias=True)
        assert info.excursion_real == ()
        assert info.sr_real is None
        assert info.real_motivo == ""
        assert info.excursion_exacta  # el camino de diseño sí sigue


def test_sr_real_solo_se_acepta_si_todas_las_etapas_lo_certifican(monkeypatch):
    """La composición del slew toma el máximo de muestreo, diseño y real.

    Se sustituye el cálculo del netlist real (lento) por valores conocidos:
    así se prueba la regla de composición y el cierre en falso cuando una
    etapa no certifica, sin depender de que exista un OTA físico que pegue
    más que el diseño.
    """
    from academic_core.domain.engineering.circuits import filtros_opamp as fo
    from academic_core.domain.engineering.circuits.filtros_topologias import (
        OtaReal,
    )
    with con_precision():
        filtro = disena_filtro("butterworth", **OTA_LP, n=4)
        rejilla = tuple(Decimal(10) ** (Decimal(k) / Decimal(20))
                        for k in range(20, 81))

        def extremos(tfs, x_lo, x_hi, vin_pico, n=2048, n_guarda=4096):
            return [(Decimal(5), Decimal(10), Decimal("1e9"))
                    for _tf in tfs]

        monkeypatch.setattr(fo, "_extremos_cascada_real", extremos)
        info = fo.analiza_opamps(filtro.etapas, circuito_etapa, rejilla,
                                 ajuste=filtro.ajuste, vin_pico=Decimal(1),
                                 vos=None, ib=None, en=None, bias=True,
                                 ota_model=OtaReal(Decimal("1e6"),
                                                   Decimal("1e7")))
        assert info.sr_real == Decimal("1e9")
        assert info.sr_necesario >= Decimal("1e9")
        assert [e for e, _a, _f in info.excursion_real] == [1, 2]
        assert all(a == Decimal(5) for _e, a, _f in info.excursion_real)

        def extremos_parciales(tfs, x_lo, x_hi, vin_pico, n=2048,
                               n_guarda=4096):
            valores = [(Decimal(5), Decimal(10), Decimal("1e9"))
                       for _tf in tfs]
            valores[-1] = (Decimal(5), Decimal(10), None)
            return valores

        monkeypatch.setattr(fo, "_extremos_cascada_real", extremos_parciales)
        info = fo.analiza_opamps(filtro.etapas, circuito_etapa, rejilla,
                                 ajuste=filtro.ajuste, vin_pico=Decimal(1),
                                 vos=None, ib=None, en=None, bias=True,
                                 ota_model=OtaReal(Decimal("1e6"),
                                                   Decimal("1e7")))
        assert info.sr_real is None
        assert "no se certificó" in info.real_motivo


def test_el_servicio_lleva_ro_y_gbw_del_ota():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.filtro(
        "butterworth", fp="1 kHz", fs="2 kHz", ap_db="1", as_db="40",
        tecnologia="ota", ota_ro="100 kOhm", ota_gbw="10 MHz",
        ota_sr="1e9 V/s", ota_vsat="100 V")
    assert vista.estado == "SOLVED"
    filas = {f[0]: f[1] for f in vista.filas}
    assert "OTA · excursión etapa 1 (out, exacta real)" in filas
    assert Decimal(filas["OTA · excursión etapa 1 (out, exacta real)"]) < Decimal(
        filas["OTA · excursión etapa 1 (out, exacta)"])
