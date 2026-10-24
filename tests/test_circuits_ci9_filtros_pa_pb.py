# SPDX-License-Identifier: MIT
"""CI-9 (ola 16): filtros activos paso alto y paso banda (§10.11).

Tres clases de evidencia, de caminos distintos:

- **oráculo externo**: `scipy.signal` (coma flotante, otra implementación)
  da el orden (`buttord`/`cheb1ord` analógicos), el prototipo (`buttap`,
  `cheb1ap`, `besselap`) y las transformaciones (`lp2hp_zpk`, `lp2bp_zpk`);
  se comparan polos, ganancia y `|H(jω)|` con los del dominio. Es evidencia
  para los casos medidos, no para todo el espacio de entrada.
- **MNA del circuito**: el dominio resuelve el netlist de cada etapa y de la
  cascada con el motor de alterna. Las pruebas de mutación comprueban que
  ese contraste **falla** cuando el circuito no es el diseñado (un
  componente desviado, un RC sin seguidor cargado por la etapa siguiente) y
  que falla cerrado si el MNA no puede.
- **valores a mano** del borde de la banda (`Ap` exacto en `fp`) y de la
  topología Sallen-Key paso alto.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import replace
from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuits import filtros as modulo
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import (
    RESPUESTAS,
    circuito_etapa,
    circuito_filtro,
    contrasta_mna,
    disena_filtro,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi

signal = pytest.importorskip("scipy.signal")
np = pytest.importorskip("numpy")

_PB = dict(fs="600", fp="900", fp2="1100", fs2="1650", ap_db="1",
           as_db="40", respuesta="paso_banda")
_PA = dict(fp="2000", fs="1000", ap_db="1", as_db="40",
           respuesta="paso_alto")


def _cerca(valor, esperado, relativo="1e-9") -> bool:
    return (abs(Decimal(valor) - Decimal(esperado))
            <= abs(Decimal(esperado)) * Decimal(relativo))


def _todas_ok(filtro, salvo=()) -> list:
    return [(nombre, detalle) for nombre, ok, detalle in filtro.verificacion
            if not ok and not any(s in nombre for s in salvo)]


def _w(f) -> float:
    return 2 * np.pi * float(f)


def _prototipo_scipy(tipo: str, n: int, ap: float):
    """Prototipo de scipy normalizado igual que el dominio (`Ωp = 1`)."""
    if tipo == "butterworth":
        z, p, k = signal.buttap(n)
        # El dominio pone `Ap` exactamente en `Ωp = 1`: escala los polos por
        # 1/(10^(Ap/10) − 1)^(1/(2n)); buttap los deja en el círculo unidad.
        factor = (10 ** (ap / 10) - 1) ** (1 / (2 * n))
        p = p / factor
        k = np.real(np.prod(-p))
        return z, p, k
    if tipo == "chebyshev1":
        return signal.cheb1ap(n, ap)
    return signal.besselap(n, norm="mag")


def _ordena(polos) -> list:
    return sorted(polos, key=lambda z: (round(z.real, 6), round(z.imag, 6)))


def _complejo(polo: DecimalComplex) -> complex:
    return complex(float(polo.re), float(polo.im))


def _h_dominio(filtro, f) -> complex:
    w = Decimal(2) * decimal_pi() * Decimal(str(f))
    return _complejo(filtro.tf.evaluate(DecimalComplex(Decimal(0), w)))


# -- 1. contra scipy: orden ------------------------------------------------

@pytest.mark.parametrize("tipo, ordenador", [
    ("butterworth", "buttord"), ("chebyshev1", "cheb1ord")])
def test_el_orden_del_paso_alto_y_del_paso_banda_coincide_con_scipy(
        tipo, ordenador):
    assert RESPUESTAS == ("paso_bajo", "paso_alto", "paso_banda",
                          "rechazo_banda", "paso_todo")
    orden = getattr(signal, ordenador)
    n_pa, _ = orden(_w(2000), _w(1000), 1, 40, analog=True)
    n_pb, _ = orden([_w(900), _w(1100)], [_w(600), _w(1650)], 1, 40,
                    analog=True)
    assert disena_filtro(tipo, **_PA).orden_prototipo == n_pa
    pb = disena_filtro(tipo, **_PB)
    assert pb.orden_prototipo == n_pb
    assert pb.orden == 2 * n_pb


def test_el_borde_de_rechazo_mas_exigente_manda_en_el_paso_banda():
    # fs1 queda mucho más cerca de la banda que fs2: Ωs lo fija fs1.
    asimetrico = dict(_PB, fs="800", fs2="5000")
    n_scipy, _ = signal.buttord([_w(900), _w(1100)], [_w(800), _w(5000)],
                                1, 40, analog=True)
    filtro = disena_filtro("butterworth", **asimetrico)
    assert filtro.orden_prototipo == n_scipy
    omega_s = filtro.magnitudes["Ωs del prototipo"]
    f02 = Decimal(900) * Decimal(1100)
    esperado = (f02 - Decimal(800) ** 2) / (Decimal(200) * Decimal(800))
    assert _cerca(omega_s, esperado, "1e-40")


# -- 2. contra scipy: polos, ganancia y |H| ---------------------------------

@pytest.mark.parametrize("tipo, n", [
    ("butterworth", 5), ("chebyshev1", 5), ("chebyshev1", 4), ("bessel", 4)])
def test_el_paso_alto_coincide_con_lp2hp_de_scipy(tipo, n):
    filtro = disena_filtro(tipo, n=n, **_PA)
    z, p, k = _prototipo_scipy(tipo, n, 1.0)
    zh, ph, kh = signal.lp2hp_zpk(z, p, k, wo=_w(2000))
    nuestros = _ordena([_complejo(polo) for polo in filtro.polos])
    suyos = _ordena(list(ph))
    assert len(nuestros) == len(suyos) == n
    for a, b in zip(nuestros, suyos):
        assert abs(a - b) <= 1e-9 * abs(b)
    for f in (300, 1000, 1500, 2000, 2500, 8000):
        _w_, h = signal.freqs_zpk(zh, ph, kh, worN=[_w(f)])
        ours = _h_dominio(filtro, f)
        assert abs(abs(ours) - abs(h[0])) <= 1e-9 * abs(h[0])


@pytest.mark.parametrize("tipo, n", [
    ("butterworth", 4), ("chebyshev1", 3), ("chebyshev1", 4), ("bessel", 3)])
def test_el_paso_banda_coincide_con_lp2bp_de_scipy(tipo, n):
    filtro = disena_filtro(tipo, n=n, **_PB)
    z, p, k = _prototipo_scipy(tipo, n, 1.0)
    w0 = np.sqrt(_w(900) * _w(1100))
    zb, pb, kb = signal.lp2bp_zpk(z, p, k, wo=w0, bw=_w(1100) - _w(900))
    nuestros = _ordena([_complejo(polo) for polo in filtro.polos])
    suyos = _ordena(list(pb))
    assert len(nuestros) == len(suyos) == 2 * n
    for a, b in zip(nuestros, suyos):
        assert abs(a - b) <= 1e-9 * abs(b)
    for f in (300, 600, 900, 994.98743710662, 1100, 1650, 4000):
        _w_, h = signal.freqs_zpk(zb, pb, kb, worN=[_w(f)])
        ours = _h_dominio(filtro, f)
        assert abs(abs(ours) - abs(h[0])) <= 1e-9 * abs(h[0])


# -- 3. bordes de la banda y verificación ------------------------------------

def test_paso_alto_butterworth_ap_exacto_en_fp_y_todo_verificado():
    filtro = disena_filtro("butterworth", **_PA)
    assert filtro.respuesta == "paso_alto"
    assert filtro.orden == 8
    assert _cerca(filtro.ap_real, "1", "1e-30")
    assert filtro.as_real >= Decimal(40)
    assert _todas_ok(filtro) == []
    assert all(e.topologia == "sallen-key-pa" for e in filtro.etapas)
    # La ganancia de alta frecuencia es la del prototipo en continua.
    assert filtro.magnitudes["Ganancia a alta frecuencia"] == Decimal(1)


def test_paso_alto_chebyshev_impar_lleva_cr_y_par_alto_q_lleva_mfb():
    impar = disena_filtro("chebyshev1", **_PA)
    assert impar.orden == 5
    assert [e.topologia for e in impar.etapas][0] == "cr"
    assert _todas_ok(impar) == []
    par = disena_filtro("chebyshev1", n=8, **_PA)
    assert par.etapas[-1].topologia == "mfb-pa"
    assert par.etapas[-1].q > Decimal(10)
    assert par.inversiones == 1
    # Orden par: la ganancia de referencia es 1/√(1+ε²) (el atenuador).
    assert _cerca(par.ganancia, "0.8912509381337455299531086810783", "1e-25")
    assert _todas_ok(par) == []


def test_paso_banda_butterworth_ap_exacto_en_los_dos_bordes():
    filtro = disena_filtro("butterworth", **_PB)
    assert filtro.respuesta == "paso_banda"
    assert filtro.orden_prototipo == 4 and filtro.orden == 8
    assert len(filtro.etapas) == 4
    assert all(e.topologia == "mfb-pbanda" for e in filtro.etapas)
    assert _cerca(filtro.f0 ** 2, Decimal(990000), "1e-45")
    assert filtro.ancho_banda == Decimal(200)
    for f in (Decimal(900), Decimal(1100)):
        # ω y el logaritmo con las 50 cifras del dominio, no con las 28 del
        # contexto por defecto.
        with localcontext() as ctx:
            ctx.prec = 50
            w = Decimal(2) * decimal_pi() * f
            modulo_h = filtro.tf.evaluate(
                DecimalComplex(Decimal(0), w)).modulus()
            atenuacion = -Decimal(20) * modulo_h.log10()
        assert _cerca(atenuacion, "1", "1e-30")
    # En el centro la ganancia es la del prototipo en continua (1).
    w0 = Decimal(2) * decimal_pi() * filtro.f0
    assert _cerca(filtro.tf.evaluate(
        DecimalComplex(Decimal(0), w0)).modulus(), "1", "1e-30")
    assert filtro.as_real >= Decimal(40)
    assert _todas_ok(filtro) == []
    qs = [s.q for s in filtro.secciones]
    assert qs == sorted(qs)


def test_bessel_en_paso_alto_dice_que_no_alcanza_as():
    filtro = disena_filtro("bessel", n=5, **_PA)
    assert _cerca(filtro.ap_real, "3.0102999566398119521", "1e-15")
    fallos = _todas_ok(filtro)
    assert [nombre for nombre, _d in fallos] == [
        "la atenuación en fs alcanza As",
        "en la banda de rechazo muestreada la atenuación alcanza As",
        # Ola 25: la prueba exacta de la banda lo confirma.
        "demostrado en toda la banda de rechazo: la atenuación alcanza As "
        "(Sturm, exacto)"]


def test_el_escalon_no_se_finge_en_paso_alto_ni_en_paso_banda():
    for kw in (_PA, _PB):
        filtro = disena_filtro("butterworth", **kw)
        assert filtro.metricas.sobreimpulso_pct is None
        assert filtro.metricas.motivo.startswith("no aplica")
        assert filtro.magnitudes["Escalón"] == "no aplica"


# -- 4. topologías: valores a mano ------------------------------------------

def test_sallen_key_paso_alto_de_orden_2_a_mano():
    # Butterworth n = 2 con Ap = 3,0103 dB: una sección con Q = 1/√2 y
    # f0 = fp. Con C = 10 nF: R1 = 1/(2Q·ω0·C) y R2 = 2Q/(ω0·C), R2/R1 = 4Q² = 2.
    # Ap se da con 20 cifras, así que f0 y Q solo pueden cuadrar a ~1e-18.
    filtro = disena_filtro("butterworth", fp="1000", fs="400",
                           ap_db="3.010299956639811952", as_db="20", n=2,
                           respuesta="paso_alto")
    etapa = filtro.etapas[0]
    assert etapa.topologia == "sallen-key-pa"
    assert _cerca(etapa.f0, "1000", "1e-18")
    assert _cerca(etapa.q, "0.70710678118654752440", "1e-18")
    r1, r2 = etapa.magnitudes["R1"], etapa.magnitudes["R2"]
    w0 = Decimal(2) * decimal_pi() * Decimal(1000)
    raiz2 = Decimal(2).sqrt()
    assert _cerca(r1, Decimal(1) / (raiz2 * w0 * Decimal("1e-8")), "1e-18")
    assert _cerca(r2 / r1, "2", "1e-18")
    # 11 253,95… Ω a mano: 1/(√2·2π·1000·10 nF).
    assert _cerca(r1, "11253.953951963826", "1e-12")


# -- 5. el contraste por MNA, y que de verdad detecta errores ----------------

@pytest.mark.parametrize("tipo, kw", [
    ("butterworth", dict(fp="1000", fs="2000", ap_db="1", as_db="40")),
    ("chebyshev1", dict(fp="1000", fs="2000", ap_db="1", as_db="40", n=8)),
    ("chebyshev1", dict(fp="1000", fs="2000", ap_db="1", as_db="40", n=5)),
    ("chebyshev1", dict(n=8, **_PA)),
    ("chebyshev1", dict(n=5, **_PA)),
    ("chebyshev1", dict(n=3, **_PB)),
])
def test_cada_etapa_y_la_cascada_coinciden_con_el_mna(tipo, kw):
    filtro = disena_filtro(tipo, **kw)
    topologias = {e.topologia for e in filtro.etapas}
    assert filtro.mna_etapas and filtro.mna_cascada
    for puntos in filtro.mna_etapas:
        assert all(p.coincide for p in puntos), puntos
    assert all(p.coincide for p in filtro.mna_cascada)
    assert max(p.error_relativo for p in filtro.mna_cascada) < Decimal("1e-20")
    assert topologias  # las seis topologías salen entre los casos


def test_las_seis_topologias_pasan_por_el_mna():
    vistas = set()
    for tipo, kw in (
            ("chebyshev1", dict(fp="1000", fs="2000", ap_db="1",
                                as_db="40", n=9)),
            ("chebyshev1", dict(n=9, **_PA)),
            ("butterworth", _PB)):
        filtro = disena_filtro(tipo, **kw)
        vistas |= {e.topologia for e in filtro.etapas}
        assert all(p.coincide for puntos in filtro.mna_etapas
                   for p in puntos)
    assert vistas == {"rc", "sallen-key", "mfb", "cr", "sallen-key-pa",
                      "mfb-pa", "mfb-pbanda"}


@pytest.mark.parametrize("kw", [_PA, _PB,
                                dict(fp="1000", fs="2000", ap_db="1",
                                     as_db="40")])
def test_un_componente_desviado_un_1_por_ciento_no_pasa_el_mna(kw):
    filtro = disena_filtro("butterworth", **kw)
    etapa = filtro.etapas[0]
    nombre, valor, unidad = etapa.componentes[0]
    mutada = replace(etapa, componentes=(
        (nombre, valor * Decimal("1.01"), unidad),) + etapa.componentes[1:])
    puntos = contrasta_mna(circuito_etapa(mutada), etapa.tf,
                           (filtro.fp, filtro.fs))
    assert not all(p.coincide for p in puntos)
    assert max(p.error_relativo for p in puntos) > Decimal("1e-4")


def test_un_rc_sin_seguidor_lo_carga_la_etapa_siguiente():
    # El dominio pone un seguidor tras el RC. Sin él (el RC directo a la
    # Sallen-Key siguiente), la cascada deja de ser el producto: el MNA lo
    # detecta. Es la suposición implícita de la ola 13 hecha explícita.
    from academic_core.domain.engineering.circuit import Circuit
    filtro = disena_filtro("chebyshev1", fp="1000", fs="2000", ap_db="1",
                           as_db="40", n=3)
    assert filtro.etapas[0].topologia == "rc"
    con_seguidor = circuito_filtro(filtro)
    sin = Circuit("sin-seguidor")
    for componente in con_seguidor.components:
        if componente.ref == "O1":   # el seguidor del RC
            continue
        pins = {pin: ("e1a" if red == "s1" else red)
                for pin, red in componente.pins.items()}
        sin.add(replace(componente, pins=pins))
    bien = contrasta_mna(con_seguidor, filtro.tf, (filtro.fp, filtro.fs))
    mal = contrasta_mna(sin, filtro.tf, (filtro.fp, filtro.fs))
    assert all(p.coincide for p in bien)
    assert not all(p.coincide for p in mal)


def test_si_el_mna_no_puede_la_verificacion_falla_cerrada(monkeypatch):
    def _rompe(*_args, **_kw):
        raise RuntimeError("motor de alterna no disponible")

    monkeypatch.setattr(modulo, "_h_mna", _rompe)
    filtro = disena_filtro("butterworth", **_PA)
    fallos = dict(_todas_ok(filtro))
    assert "cada etapa: su netlist resuelta por MNA reproduce su H(s)" in fallos
    assert "la cascada entera resuelta por MNA reproduce el H(s) ideal" in fallos
    assert "motor de alterna no disponible" in fallos[
        "la cascada entera resuelta por MNA reproduce el H(s) ideal"]


# -- 6. entradas -------------------------------------------------------------

def test_entradas_invalidas_del_paso_alto_y_del_paso_banda():
    for kw in (
            dict(fp="1000", fs="2000", ap_db="1", as_db="40",
                 respuesta="paso_alto"),                       # fs ≥ fp
            dict(fp="900", fs="600", ap_db="1", as_db="40",
                 respuesta="paso_banda"),                      # faltan bordes
            dict(_PB, fp2="800"),                              # fp2 < fp
            dict(_PB, fs2="1000"),                             # fs2 < fp2
            dict(_PB, fs="950"),                               # fs > fp
            dict(fp="1", fs="2", ap_db="1", as_db="40",
                 respuesta="rechazo_de_frecuencia")):          # desconocida
        with pytest.raises(EntradaInvalida):
            disena_filtro("butterworth", **kw)


def test_una_seccion_con_q_mayor_que_50_va_al_biquad_de_estado():
    # Banda del 0,5 %: Q de las secciones > 50. Hasta la ola 16 se rechazaba;
    # desde la 17 va al biquad de estado (KHN por defecto) y pasa el MNA.
    filtro = disena_filtro("butterworth", fs="900", fp="997.5", fp2="1002.5",
                           fs2="1111.11", ap_db="1", as_db="40",
                           respuesta="paso_banda")
    altas = [e for e in filtro.etapas if e.q > Decimal(50)]
    assert altas and all(e.topologia == "khn" for e in altas)
    assert _todas_ok(filtro) == []
    # Por encima de Q = 500 se declara.
    with pytest.raises(EntradaInvalida, match="supera el máximo"):
        disena_filtro("butterworth", fs="990", fp="999.95", fp2="1000.05",
                      fs2="1010.1", ap_db="1", as_db="40",
                      respuesta="paso_banda")


# -- 7. servicio y panel -------------------------------------------------------

def _app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_el_servicio_disena_paso_alto_y_paso_banda_con_unidades():
    app = _app()
    pa = app.engineering.filtro(
        "chebyshev1", respuesta="paso_alto", fp="2 kHz", fs="1 kHz",
        ap_db="1 dB", as_db="40 dB", n="", gbw="10 MHz", c="10 nF")
    assert pa.estado == "SOLVED" and pa.respuesta == "paso_alto"
    assert pa.orden == 5
    pb = app.engineering.filtro(
        "butterworth", respuesta="paso_banda", fs="600 Hz", fp="900 Hz",
        fp2="1100 Hz", fs2="1650 Hz", ap_db="1", as_db="40", n="")
    assert pb.estado == "SOLVED" and pb.respuesta == "paso_banda"
    assert pb.orden == 8
    assert all(ok for _n, ok, _d in pb.verificacion)
    assert "paso banda" in pb.convencion
    mal = app.engineering.filtro("butterworth", respuesta="rechazo",
                                 fp="1 kHz", fs="2 kHz")
    assert mal.estado == "INVALID_INPUT"
    assert "admitidas" in mal.motivo


def test_el_panel_muestra_un_paso_banda(qtbot):
    from academic_core.ui.filtros import FiltroPanel

    filtro = disena_filtro("butterworth", **_PB)
    panel = FiltroPanel()
    qtbot.addWidget(panel)
    panel.fijar(filtro)
    assert panel.tabla.rowCount() == len(filtro.filas)
    assert panel.bode.rowCount() == len(filtro.bode)
    texto = panel.verificacion.text()
    assert "MNA" in texto
    assert "Escalón: no aplica" in texto
    assert "paso banda" in panel.etiqueta.text()


def test_el_boton_anuncia_las_tres_respuestas(qtbot):
    app = _app()
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(app)
    consejo = panel.btn_filtros.toolTip()
    assert "paso alto" in consejo and "paso banda" in consejo
    assert "MNA" in consejo
