# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador con op-amp por tramos (lineal, slew, carril).

Oráculos independientes de `integrador_hibrido.py` y `derivador_hibrido.py`:

- las implementaciones de un tramo de `calc_integrador` (ideal, Rp, Vos/Ib,
  A0, GBW, slew con ganancia infinita) en los casos que comparten;
- soluciones analíticas escritas aquí con `mpmath` para la salida del carril
  tras un cambio de entrada (V− vuelve a Vos tras RC·ln((V−₀ − V∞)/(0 − V∞)))
  y para el retardo t_rec (salto al valor lineal);
- simulaciones en float con Euler explícito y paso fijo, sin eventos ni
  formas cerradas, del op-amp con limitador (A0 por un seguidor rápido,
  extrapolado en su velocidad; GBW tal cual, extrapolado en el paso);
- límites de libro del derivador: sin slew, la fundamental es |H(jω)|·Va;
  con slew total, la onda es triangular de pico SR·T/4 y THD √(Σ 1/n⁴).

Alcance: entrada DC con un escalón (integrador) y senoide en régimen
permanente (derivador con GBW). No cubre la recuperación del carril propia
de cada dispositivo más allá del retardo t_rec dado, ni la onda del derivador
con ganancia infinita (mal planteada; se rechaza con motivo en la traza).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.engineering.circuits import integrador_hibrido as ih
from academic_core.domain.engineering.circuits.calc_integrador import (
    calc_derivador, calc_integrador,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision

mp.mp.dps = 40
RC = mp.mpf("1e-4")


def _f(x) -> mp.mpf:
    return mp.mpf(str(x))


# -- integrador: el modelo por tramos frente a las rutas de un tramo -----------

@pytest.mark.parametrize("kw,t", [
    ({}, "0.0015"), ({"rp": "1 Mohm"}, "0.003"), ({"vos": "2 mV", "ib": "30 nA"}, "0.001"),
    ({"a0": "1000"}, "0.0009"), ({"gbw": "1 MHz"}, "0.0013"),
    ({"sr": "5000 V/s", "rp": "100 kohm"}, "0.003"), ({"sr": "5000 V/s"}, "0.003"),
    ({"sr": "5000 V/s", "rp": "100 kohm", "vos": "20 mV", "ib": "200 nA"}, "0.003"),
    ({"gbw": "1 MHz", "a0": "1000"}, "0.0013"),
])
def test_por_tramos_coincide_con_la_ruta_de_un_tramo(kw, t):
    ref = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", t=f"{t} s", **kw)
    from academic_core.domain.engineering.math.trig import decimal_pi
    with con_precision():
        p = ih.Parametros(r=D(10000), c=D("1e-8"), vs=D(12),
                          vos=D(kw["vos"].split()[0]) / 1000 if "vos" in kw else D(0),
                          ib=D(kw["ib"].split()[0]) * D("1e-9") if "ib" in kw else D(0),
                          rp=D({"1 Mohm": 10**6, "100 kohm": 10**5}[kw["rp"]]) if "rp" in kw else None,
                          a0=D(kw["a0"]) if "a0" in kw else None,
                          wt=2 * decimal_pi() * D(10**6) if "gbw" in kw else None,
                          sr=D(5000) if "sr" in kw else None)
        sim = ih.simula(p, D(0), D(1), D(t))
        _, vo, _ = sim.estado(D(t))
        assert sim.comprueba()
    assert abs(_f(vo) - _f(ref.valor["Vo"])) < mp.mpf("1e-9"), (vo, ref.valor["Vo"])
    if ref.valor["t_sat"] is not None and ref.valor["t_sat"] <= D(t):
        assert abs(_f(sim.t_sat) - _f(ref.valor["t_sat"])) < mp.mpf("1e-12")
    else:
        assert sim.t_sat is None


# -- integrador: salida del carril tras cambiar la entrada --------------------

def test_sale_del_carril_cuando_v_menos_vuelve_a_vos_formula_cerrada():
    # satura en −12 V a 1,2 ms; en el carril V− → Vi = 1 V con τ = RC; con
    # Vi2 = −1 V, V− vuelve a 0 tras RC·ln((V−(2ms) + 1)/1) y luego sube a 1e4 V/s
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-1 V", t_cambio="2 ms", t="3 ms")
    assert r.sello.ok
    vn2 = 1 - mp.exp(-(mp.mpf("0.002") - mp.mpf("0.0012")) / RC)     # V− al cambiar
    t_sale = mp.mpf("0.002") + RC * mp.log(vn2 + 1)
    assert abs(_f(r.valor["t_sale_carril"]) - t_sale) < mp.mpf("1e-35")
    assert abs(_f(r.valor["recuperacion"]) - (t_sale - mp.mpf("0.002"))) < mp.mpf("1e-35")
    assert abs(_f(r.valor["Vo"]) - (-12 + (mp.mpf("0.003") - t_sale) / RC)) < mp.mpf("1e-30")
    assert [m for m, _, _ in r.valor["tramos"]] == ["lineal", "carril-", "carril-", "lineal"]


def test_t_rec_retrasa_la_salida_y_la_salida_salta_al_valor_lineal():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-1 V", t_cambio="2 ms",
                        t="3 ms", t_rec="100 us")
    assert r.sello.ok
    vn2 = 1 - mp.exp(-mp.mpf("0.0008") / RC)
    t_deja = mp.mpf("0.002") + RC * mp.log(vn2 + 1)
    t_sale = t_deja + mp.mpf("1e-4")
    assert abs(_f(r.valor["t_deja_carril"]) - t_deja) < mp.mpf("1e-35")
    assert abs(_f(r.valor["t_sale_carril"]) - t_sale) < mp.mpf("1e-35")
    # durante t_rec, V− sigue hacia −1: V− = −1 + e^{−t_rec/RC}; al salir Vo = Vc = −12 − V−
    vn_sale = -1 + mp.exp(-1)
    vo_sale = -12 - vn_sale
    assert abs(_f(r.valor["Vo"]) - (vo_sale + (mp.mpf("0.003") - t_sale) / RC)) < mp.mpf("1e-30")


def test_cambio_de_entrada_en_slew_pasa_de_slew_menos_a_slew_mas():
    # SR = 5000 V/s < 1e4 V/s: se desliza desde 0; en slew V− → Vi + s·RC
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-1 V", t_cambio="2 ms",
                        t="3 ms", sr="5000 V/s")
    assert r.sello.ok
    sr = mp.mpf(5000)
    vn2 = mp.mpf("0.5") * (1 - mp.exp(-mp.mpf("0.002") / RC))          # V−(2 ms)
    tau = RC * mp.log((vn2 + mp.mpf("1.5")) / mp.mpf("1.5"))            # V− → −1,5, cruza 0
    vo = -sr * mp.mpf("0.002") - sr * tau + sr * (mp.mpf("0.001") - tau)
    assert abs(_f(r.valor["Vo"]) - vo) < mp.mpf("1e-28")
    assert [m for m, _, _ in r.valor["tramos"]] == ["slew-", "slew-", "slew+"]


def test_cambio_antes_de_saturar_es_lineal_a_trozos():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-0.5 V", t_cambio="0.5 ms",
                        t="1.5 ms")
    assert r.sello.ok and r.valor["t_sat"] is None
    assert abs(_f(r.valor["Vo"]) - (-mp.mpf(5) + mp.mpf("0.5") * mp.mpf("0.001") / RC)) < mp.mpf("1e-30")


# -- integrador: slew con A0 o GBW contra una simulación en float ------------------

def _sim_float(vi, sr, rp, t_fin, dt, a0=None, wt=None, kf=None, vi2=None, t_cambio=None,
               ib=0.0, salida=False):
    """Euler explícito: A0 por un seguidor de velocidad kf hacia A0·(Vos − V−);
    GBW con Vo' = ωt·(Vos − V−) − ωt·Vo/A0. Siempre limitado a ±SR y ±12 V."""
    R, C, vs = 1e4, 1e-8, 12.0
    vc = vo = 0.0
    t = 0.0
    t_sale = None
    for _ in range(int(round(t_fin / dt))):
        v_in = vi2 if (t_cambio is not None and t >= t_cambio) else vi
        if salida and t_sale is None and t_cambio is not None and t > t_cambio \
                and abs(vo) < vs:
            t_sale = t
        vn = vo - vc
        if wt is not None:
            dem = wt * (0.0 - vn) - (wt * vo / a0 if a0 else 0.0)
        else:
            dem = kf * (a0 * (0.0 - vn) - vo)
        dvo = max(-sr, min(sr, dem))
        vc += dt * (-(v_in - vn) / R + ib - (vc / rp if rp else 0.0)) / C
        vo = max(-vs, min(vs, vo + dt * dvo))
        t += dt
    return (vo, t_sale) if salida else vo


def test_slew_con_a0_contra_simulacion_con_seguidor_rapido():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="100 kohm", t="2 ms",
                        sr="5000 V/s", a0="200")
    assert r.sello.ok
    a = _sim_float(1.0, 5000.0, 1e5, 0.002, 2e-9, a0=200.0, kf=1e7)
    b = _sim_float(1.0, 5000.0, 1e5, 0.002, 2e-10, a0=200.0, kf=1e8)
    ref = b + (b - a) / 9                                     # error ∝ 1/kf
    assert abs(float(r.valor["Vo"]) - ref) < 2e-4, (r.valor["Vo"], a, b)


def test_slew_con_gbw_contra_simulacion_de_paso_fijo():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="100 kohm", t="1.5 ms",
                        sr="5000 V/s", gbw="100 kHz")
    assert r.sello.ok and any(m.startswith("slew") for m, _, _ in r.valor["tramos"])
    wt = 2 * 3.141592653589793 * 1e5
    a = _sim_float(1.0, 5000.0, 1e5, 0.0015, 2e-8, wt=wt)
    b = _sim_float(1.0, 5000.0, 1e5, 0.0015, 1e-8, wt=wt)
    ref = 2 * b - a                                          # Euler: error ∝ dt
    assert abs(float(r.valor["Vo"]) - ref) < 2e-4, (r.valor["Vo"], a, b)


def test_cambio_de_entrada_con_gbw_contra_simulacion_de_paso_fijo():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-1 V", t_cambio="2 ms",
                        t="2.5 ms", gbw="100 kHz")
    assert r.sello.ok and r.valor["t_sale_carril"] is not None
    wt = 2 * 3.141592653589793 * 1e5
    a = _sim_float(1.0, 1e12, None, 0.0025, 2e-8, wt=wt, vi2=-1.0, t_cambio=0.002)
    b = _sim_float(1.0, 1e12, None, 0.0025, 1e-8, wt=wt, vi2=-1.0, t_cambio=0.002)
    assert abs(float(r.valor["Vo"]) - (2 * b - a)) < 2e-4, (r.valor["Vo"], a, b)


def test_carril_con_polarizacion_y_gbw_finito_contra_simulacion_de_paso_fijo():
    # Ib actúa en el tramo del carril (V− se mueve) y A0 en la demanda con GBW
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vi2="-1 V", t_cambio="2 ms",
                        t="2.5 ms", gbw="100 kHz", a0="2000", ib="20 uA")
    assert r.sello.ok and r.valor["t_sale_carril"] is not None
    wt = 2 * 3.141592653589793 * 1e5
    kw = dict(wt=wt, a0=2000.0, vi2=-1.0, t_cambio=0.002, ib=2e-5)
    # con 2e-8 aún no es asintótico (la salida del carril se cuantiza en dt)
    a = _sim_float(1.0, 1e12, None, 0.0025, 5e-9, **kw)
    b = _sim_float(1.0, 1e12, None, 0.0025, 2.5e-9, **kw)
    assert abs(float(r.valor["Vo"]) - (2 * b - a)) < 2e-5, (r.valor["Vo"], a, b)
    # el instante en que deja el carril (pendiente pedida = 0, con el término
    # ωt·Vo/A0): la simulación lo da con error del orden del paso
    _, t_sale = _sim_float(1.0, 1e12, None, 0.0025, 2.5e-9, salida=True, **kw)
    assert abs(float(r.valor["t_sale_carril"]) - t_sale) < 2e-8, (r.valor["t_sale_carril"], t_sale)


@pytest.mark.parametrize("kw", [
    {"vi2": "-1 V"}, {"t_cambio": "1 ms"}, {"vi2": "-1 V", "t_cambio": "1 ms"},
    {"vi2": "-1 V", "t_cambio": "0 s", "t": "2 ms"}, {"t_rec": "-1 us"},
])
def test_entradas_malas_del_cambio_de_entrada(kw):
    with pytest.raises(EntradaInvalida):
        calc_integrador("10 kohm", "10 nF", "1 V", "12 V", **kw)


# -- derivador: la onda deformada por slew ---------------------------------------

def test_sin_slew_la_fundamental_es_la_respuesta_en_frecuencia():
    lin = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz",
                         gbw="1 MHz", rs="1 kohm")
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz",
                       gbw="1 MHz", rs="1 kohm", sr="1e9 V/s")
    assert r.sello.ok and r.valor["fraccion_slew"] == 0
    assert abs(_f(r.valor["fundamental"]) - _f(lin.valor["ganancia"])) < mp.mpf("1e-30")
    assert _f(r.valor["thd"]) < mp.mpf("1e-30")


def test_slew_total_da_la_triangular_de_libro():
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz",
                       gbw="1 MHz", rs="1 kohm", sr="2000 V/s")
    assert r.sello.ok and _f(r.valor["fraccion_slew"]) > mp.mpf("0.999")
    pico = mp.mpf(2000) * mp.mpf("0.001") / 4                        # SR·T/4
    assert abs(_f(r.valor["Vo_pico_slew"]) - pico) < mp.mpf("2e-4")
    assert abs(_f(r.valor["fundamental"]) - 8 / mp.pi ** 2 * pico) < mp.mpf("2e-4")
    thd9 = mp.sqrt(sum(mp.mpf(1) / n ** 4 for n in (3, 5, 7, 9)))     # hasta el 9.º
    assert abs(_f(r.valor["thd"]) - thd9) < mp.mpf("2e-3")


def _derivador_float(sr, periodos=40, n=20000):
    """Euler explícito del mismo circuito (R, C, Rs, op-amp de un polo con
    limitador), paso T/n, muchos periodos; pico y fundamental del último."""
    import math
    R, C, Rs, wt, w = 1e4, 1e-8, 1e3, 2 * math.pi * 1e6, 2 * math.pi * 1e3
    T = 2 * math.pi / w
    dt = T / n
    vc = vo = 0.0
    t = 0.0
    ultimo = []
    for k in range(periodos * n):
        vin = math.sin(w * t)
        vn = (R * (vin - vc) + Rs * vo) / (R + Rs)
        dvc = (vin - vc - vo) / ((R + Rs) * C)
        dvo = max(-sr, min(sr, -wt * vn))
        vc += dt * dvc
        vo += dt * dvo
        t += dt
        if k >= (periodos - 1) * n:
            ultimo.append(vo)
    re = sum(v * math.cos(2 * math.pi * i / n) for i, v in enumerate(ultimo))
    im = sum(v * math.sin(2 * math.pi * i / n) for i, v in enumerate(ultimo))
    return max(abs(v) for v in ultimo), 2 * math.hypot(re, im) / n


def test_slew_parcial_contra_simulacion_de_paso_fijo():
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz",
                       gbw="1 MHz", rs="1 kohm", sr="3500 V/s")
    assert r.sello.ok and mp.mpf("0.1") < _f(r.valor["fraccion_slew"]) < mp.mpf("0.9")
    pico_a, fund_a = _derivador_float(3500.0, n=10000)
    pico_b, fund_b = _derivador_float(3500.0, n=20000)
    pico, fund = 2 * pico_b - pico_a, 2 * fund_b - fund_a        # Euler: error ∝ dt
    assert abs(float(r.valor["Vo_pico_slew"]) - pico) < 2e-3, (r.valor["Vo_pico_slew"], pico_a, pico_b)
    assert abs(float(r.valor["fundamental"]) - fund) < 2e-3, (r.valor["fundamental"], fund_a, fund_b)


def test_sin_gbw_la_onda_deformada_no_se_calcula_y_lo_dice():
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz", sr="1000 V/s")
    assert r.valor["slew_limitado"] and "Vo_pico_slew" not in r.valor
    assert any("no está bien planteado" in p.linea() for p in r.traza.pasos)
