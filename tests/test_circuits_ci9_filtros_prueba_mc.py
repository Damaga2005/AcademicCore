# SPDX-License-Identifier: MIT
"""CI-9 (olas 25 y 26): prueba exacta de bandas, bordes del rechazo de banda,
paso todo por retardo, Monte Carlo y serie E óptima.

- **Sturm** (`filtros_prueba`): demuestra las desigualdades en toda la banda;
  contraejemplos que debe rechazar (un Chebyshev con `Ap` algo menor cruza
  el límite tantas veces como rizos tiene).
- **Bordes del rechazo**: el orden coincide con `scipy.signal.buttord`,
  `cheb1ord`, `cheb2ord` y `ellipord` analógicos (que mueven los bordes de
  paso) en 12 casos, incluidos asimétricos donde sin optimizar sale mayor.
- **Retardo**: `τ(0)` del paso todo diseñado igual al pedido.
- **Monte Carlo**: reproducible con la semilla, rendimiento 1 sin
  tolerancias, y la dispersión de `f0` frente a la predicción lineal.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
import scipy.signal as ss

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import (
    disena_filtro,
    vecinos_serie,
)
from academic_core.domain.engineering.circuits.filtros_prueba import prueba_banda


def _detalle(filtro) -> dict:
    return {n: (ok, d) for n, ok, d in filtro.verificacion}


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


PASO = "demostrado en toda la banda de paso: la atenuación no pasa de Ap (Sturm, exacto)"
RECHAZO = ("demostrado en toda la banda de rechazo: la atenuación alcanza As "
           "(Sturm, exacto)")


@pytest.mark.parametrize("tipo,kw", [
    ("butterworth", dict(fp="1000", fs="2000")),
    ("chebyshev1", dict(fp="1000", fs="2000")),
    ("chebyshev2", dict(fp="2000", fs="1000", respuesta="paso_alto")),
    ("eliptico", dict(fp="900", fp2="1100", fs="600", fs2="1650",
                      respuesta="paso_banda")),
    ("eliptico", dict(fp="600", fs="900", fs2="1100", fp2="1650",
                      respuesta="rechazo_banda")),
])
def test_sturm_demuestra_las_bandas(tipo, kw):
    filtro = disena_filtro(tipo, ap_db="1", as_db="40", **kw)
    d = _detalle(filtro)
    assert d[PASO][0] and d[RECHAZO][0], (d[PASO], d[RECHAZO])


@pytest.mark.parametrize("tipo,rizos", [("chebyshev1", 5), ("eliptico", 4)])
def test_sturm_rechaza_un_limite_menor(tipo, rizos):
    # Con Ap = 0,99 dB el polinomio cruza el límite en cada rizo de la banda.
    filtro = disena_filtro(tipo, "1000", "1", "2000", "40")
    ok, raices, _t = prueba_banda(filtro.tf, Decimal(0), filtro.fp,
                                  Decimal("0.99"), "max")
    assert not ok and raices == rizos


def test_sturm_rechaza_orden_insuficiente():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40", n=5)
    d = _detalle(filtro)
    assert d[PASO][0] and not d[RECHAZO][0]


CASOS_RECHAZO = [(600, 900, 1100, 1650), (500, 950, 1050, 2000),
                 (100, 900, 1200, 3000)]
ORD = {"butterworth": ss.buttord, "chebyshev1": ss.cheb1ord,
       "chebyshev2": ss.cheb2ord, "eliptico": ss.ellipord}


@pytest.mark.parametrize("bordes", CASOS_RECHAZO)
@pytest.mark.parametrize("tipo", list(ORD))
def test_rechazo_optimizado_igual_que_scipy(bordes, tipo):
    fp1, fs1, fs2, fp2 = bordes
    w = 2 * np.pi
    n_scipy, _wn = ORD[tipo]([w * fp1, w * fp2], [w * fs1, w * fs2], 1, 40,
                             analog=True)
    filtro = disena_filtro(tipo, fp1, "1", fs1, "40", fs2=fs2, fp2=fp2,
                           respuesta="rechazo_banda", optimiza_bordes=True)
    assert filtro.orden_prototipo == n_scipy
    assert not _fallos(filtro), _fallos(filtro)
    a, b = (Decimal(x) for x in filtro.magnitudes["Bordes de paso optimizados"]
            .split(" – "))
    assert a >= fp1 and b <= fp2


def test_rechazo_asimetrico_baja_de_orden():
    sin = disena_filtro("butterworth", 100, "1", 900, "40", fs2=1200, fp2=3000,
                        respuesta="rechazo_banda")
    con = disena_filtro("butterworth", 100, "1", 900, "40", fs2=1200, fp2=3000,
                        respuesta="rechazo_banda", optimiza_bordes=True)
    assert (sin.orden_prototipo, con.orden_prototipo) == (5, 3)


def test_optimiza_bordes_solo_en_rechazo():
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40", optimiza_bordes=True)


@pytest.mark.parametrize("tipo,n", [("bessel", 4), ("butterworth", 3),
                                    ("chebyshev1", 5)])
def test_paso_todo_por_retardo(tipo, n):
    filtro = disena_filtro(tipo, None, "1", None, "40", n=n,
                           respuesta="paso_todo", retardo="0.002")
    tau = filtro.magnitudes["Retardo de grupo en continua"]
    assert abs(tau - Decimal("0.002")) <= Decimal("1e-40")
    assert not _fallos(filtro)


def test_retardo_solo_en_paso_todo():
    with pytest.raises(EntradaInvalida):
        disena_filtro("bessel", "1000", "1", "2000", "40", n=3, retardo="1e-3")


# -- Monte Carlo -------------------------------------------------------------------

def test_monte_carlo_reproducible_y_coherente():
    a = disena_filtro("chebyshev1", "1000", "1", "2000", "40", monte_carlo=200,
                      semilla=7)
    b = disena_filtro("chebyshev1", "1000", "1", "2000", "40", monte_carlo=200,
                      semilla=7)
    c = disena_filtro("chebyshev1", "1000", "1", "2000", "40", monte_carlo=200,
                      semilla=8)
    ma, mb, mc = a.magnitudes, b.magnitudes, c.magnitudes
    clave = "Monte Carlo · rendimiento"
    assert ma[clave] == mb[clave]
    assert ma["Monte Carlo · σ(Δf0/f0) de la etapa 1"] != \
        mc["Monte Carlo · σ(Δf0/f0) de la etapa 1"]
    assert _detalle(a)["Monte Carlo: la dispersión de f0 de la etapa 1 coincide "
                       "con la predicción lineal (±3/√(2N))"][0]


def test_monte_carlo_sin_tolerancias_rinde_uno():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40", n=9,
                           monte_carlo=20, tol_r="0", tol_c="0")
    assert filtro.magnitudes["Monte Carlo · rendimiento"] == 1


def test_monte_carlo_normal_mas_estrecha_que_uniforme():
    u = disena_filtro("chebyshev1", "1000", "1", "2000", "40", monte_carlo=300)
    n = disena_filtro("chebyshev1", "1000", "1", "2000", "40", monte_carlo=300,
                      distribucion="normal")
    clave = "Monte Carlo · σ(Δf0/f0) de la etapa 1"
    # σ = tol/√3 frente a tol/3.
    assert n.magnitudes[clave] < u.magnitudes[clave]


@pytest.mark.parametrize("kw", [dict(monte_carlo=5), dict(monte_carlo=50,
                                                         distribucion="lognormal")])
def test_monte_carlo_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40", **kw)


# -- Serie E óptima ----------------------------------------------------------------

def test_vecinos_de_la_serie():
    assert vecinos_serie(Decimal("4800"), "E12") == (Decimal("4.7E+3"), Decimal("5.6E+3"))
    assert vecinos_serie(Decimal("9.5"), "E6") == (Decimal("6.8"), Decimal("10"))
    assert vecinos_serie(Decimal("1000"), "E24") == (Decimal("1E+3"), Decimal("1E+3"))


def test_serie_optima_no_empeora_ninguna_seccion():
    base = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                         serie_r="E96", serie_c="E12")
    opt = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                        serie_r="E96", serie_c="E12", serie_optima=True)

    def peor(filtro):
        return [max(abs(a.f0 / b.f0 - 1), abs(a.q / b.q - 1) if b.q else 0)
                for a, b in zip(filtro.etapas_serie, filtro.etapas)]

    for x, y in zip(peor(opt), peor(base)):
        assert x <= y * (1 + Decimal("1e-30"))
    assert any(x < y for x, y in zip(peor(opt), peor(base)))


# -- Servicio (olas 21–26) ---------------------------------------------------------

def _app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_el_servicio_pasa_los_campos_nuevos():
    app = _app()
    sc = app.engineering.filtro("chebyshev1", fp="1 kHz", fs="2 kHz", ap_db="1",
                                as_db="40", tecnologia="sc", fclk="20 kHz",
                                lc="si", r0="50 Ω")
    assert sc.estado == "SOLVED", sc.motivo
    m = {f[0]: f[1] for f in sc.filas}
    assert m["Tecnología"] == "sc" and m["Escalera LC · Rs"] == Decimal(50)
    op = app.engineering.filtro("butterworth", fp="1 kHz", fs="2 kHz", ap_db="1",
                                as_db="40", sr="0.5 V/us", vos="1 mV",
                                en="10 nV/√Hz", monte_carlo="30", semilla="3")
    assert op.estado == "SOLVED", op.motivo
    m = {f[0]: f[1] for f in op.filas}
    assert "Op-amp real · ruido eficaz a la salida" in m
    assert m["Monte Carlo · muestras"] == 30
    todo = app.engineering.filtro("bessel", respuesta="paso_todo", n="4",
                                  retardo="2 ms")
    assert todo.estado == "SOLVED", todo.motivo
    rb = app.engineering.filtro("butterworth", respuesta="rechazo_banda",
                                fp="100 Hz", fs="900 Hz", fs2="1200 Hz",
                                fp2="3 kHz", optimiza_bordes="si")
    assert rb.estado == "SOLVED" and rb.orden == 6
    mal = app.engineering.filtro("butterworth", tecnologia="sc")
    assert mal.estado == "INVALID_INPUT" and "fclk" in mal.motivo
