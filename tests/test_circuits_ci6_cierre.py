# SPDX-License-Identifier: MIT
"""CI-6 (§8): segundos caminos independientes y pruebas de aceptación T8.

* Regresión: `simulacion._con_valor` escribía el valor de un barrido (en
  unidades base) con la unidad de la pieza; `R1 = 2 kohm` barrida a 1000 Ω
  quedaba a 1000 kΩ. Lo destapó el nuevo segundo camino del paramétrico.
* WORST/SENS/PARAM: el segundo camino es la tubería exacta de CI-1 (otro
  motor, fracciones); antes eran «el estado no es INVALID» o nada.
* T8-1, T8-4, T8-5, T8-6 y T8-7 de §8.16 contra oráculos independientes
  (soluciones a mano del banco canónico, fórmulas cerradas, propagación
  teórica, señal sintética). T8-2/T8-3 están en otras pruebas (ver gate).
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import canonicos as K
from academic_core.domain.circuits.circuits import simulacion as SIM
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*piezas) -> Circuit:
    c = Circuit("t")
    for ref, tipo, valor, pines in piezas:
        c.add(Component(ref, tipo, q(valor), pines))
    return c


def divisor(v="12 V", r1="2 kohm", r2="4 kohm"):
    return _c(("V1", "V", v, {"+": "n1", "-": "0"}),
              ("R1", "R", r1, {"1": "n1", "2": "n2"}),
              ("R2", "R", r2, {"1": "n2", "2": "0"}))


# ------------------------------------------------- regresión del defecto ----

def test_parametrico_con_prefijo_ya_no_escala_mal():
    r = corre(divisor(), Analisis("PARAM", {"barre": "R1", "desde": 1000, "hasta": 3000,
                                            "paso": 1000, "mira": ["n2"]}))
    # 12·4k/(1k+4k) = 9,6 V y 12·4k/(3k+4k) = 48/7 V
    assert r.puntos[0][1] == Decimal("9.6")
    assert abs(r.puntos[-1][1] - Decimal(48) / 7) < Decimal("1e-20")
    assert "extremos" in r.segundo


def test_barrido_dc_de_fuente_en_milivoltios():
    c = divisor(v="500 mV")
    r = corre(c, Analisis("DC", {"barre": "V1", "desde": "0.1", "hasta": "0.5",
                                 "paso": "0.1", "mira": ["n2"]}))
    assert abs(r.puntos[-1][1] - Decimal("0.5") * 2 / 3) < Decimal("1e-20")


# ------------------------------------------------------------- WORST ----

def test_peor_caso_coincide_con_las_esquinas_a_mano():
    r = corre(divisor(), Analisis("WORST", {"vars": {"R1": (1900, 2100), "R2": (3800, 4200)},
                                            "mira": ["n2"]}))
    # mínimo: R1 alto y R2 bajo; máximo: al revés (monótono en ambos)
    lo = Fraction(12) * 3800 / (2100 + 3800)
    hi = Fraction(12) * 4200 / (1900 + 4200)
    assert abs(r.medidas["y_min"] - Decimal(lo.numerator) / lo.denominator) < Decimal("1e-20")
    assert abs(r.medidas["y_max"] - Decimal(hi.numerator) / hi.denominator) < Decimal("1e-20")
    assert r.medidas["esquina_min"] == "R1.value=high|R2.value=low"
    assert "las 4 esquinas" in r.segundo


def test_peor_caso_con_muchos_parametros_solo_recalcula_los_extremos():
    piezas = [("V1", "V", "10 V", {"+": "a0", "-": "0"})]
    for i in range(7):
        piezas.append((f"R{i + 1}", "R", "1 kohm", {"1": f"a{i}", "2": f"a{i + 1}"}))
    piezas.append(("R9", "R", "1 kohm", {"1": "a7", "2": "0"}))
    c = _c(*piezas)
    vars_ = {f"R{i + 1}": (900, 1100) for i in range(7)}
    r = corre(c, Analisis("WORST", {"vars": vars_, "mira": ["a7"]}))
    assert "dos esquinas" in r.segundo and r.medidas["esquinas"] == 128


def test_peor_caso_falla_cerrado_si_el_segundo_camino_discrepa(monkeypatch):
    monkeypatch.setattr(SIM, "_exacto", lambda c, n: Decimal(0))
    with pytest.raises(InvarianteRota, match="segundo camino"):
        corre(divisor(), Analisis("WORST", {"vars": {"R1": (1900, 2100)}, "mira": ["n2"]}))


# -------------------------------------------------------------- SENS ----

def test_sensibilidad_absoluta_relativa_y_semirrelativa():
    r = corre(divisor(), Analisis("SENS", {"vars": ["R1", "R2"], "mira": ["n2"]}))
    v, r1, r2 = Fraction(12), Fraction(2000), Fraction(4000)
    d1 = -v * r2 / (r1 + r2) ** 2                   # ∂V/∂R1 a mano
    d2 = v * r1 / (r1 + r2) ** 2
    m = r.medidas
    assert abs(m["R1"]["absoluta"] - Decimal(d1.numerator) / d1.denominator) < Decimal("1e-20")
    assert abs(m["R2"]["absoluta"] - Decimal(d2.numerator) / d2.denominator) < Decimal("1e-20")
    assert abs(m["R1"]["relativa"] - Decimal(-1) / 3) < Decimal("1e-20")
    assert abs(m["R1"]["semirrelativa"] - Decimal(-8) / 3) < Decimal("1e-20")
    assert set(m["pareto"]) == {"R1", "R2"}
    assert "diferencias finitas" in r.segundo


def test_sensibilidad_falla_cerrado_si_la_derivada_numerica_discrepa(monkeypatch):
    real = SIM._exacto
    monkeypatch.setattr(SIM, "_exacto", lambda c, n: real(c, n) * Decimal("1.001"))
    with pytest.raises(InvarianteRota, match="diferencias finitas"):
        corre(divisor(), Analisis("SENS", {"vars": ["R1"], "mira": ["n2"]}))


# ------------------------------------------------- errores (§8.14) ----

def test_circuito_sin_solucion_da_ac_sim_001_con_la_causa():
    c = divisor()
    c.add(Component("R3", "R", q("1 kohm"), {"1": "isla", "2": "isla2"}))   # sin camino a tierra
    with pytest.raises(SIM.SimulacionSinSolucion) as e:
        corre(c, Analisis("OP"))
    assert e.value.code == "AC-SIM-001"
    assert "E-FLOTANTE" in str(e.value) and "Qué hacer" in str(e.value)


# --------------------------------------------- T8-1 OP vs analítico ----

def _canonicos():
    return {
        "malla_simple": (_c(("V1", "V", "2 V", {"+": "a", "-": "0"}),
                            ("R1", "R", "2 ohm", {"1": "a", "2": "b"}),
                            ("R2", "R", "4 ohm", {"1": "b", "2": "0"})),
                         {"b": "V2"}),
        "divisor_cargado": (_c(("V1", "V", "12 V", {"+": "a", "-": "0"}),
                               ("R1", "R", "2 kohm", {"1": "a", "2": "s"}),
                               ("R2", "R", "4 kohm", {"1": "s", "2": "0"}),
                               ("R3", "R", "4 kohm", {"1": "s", "2": "0"})),
                            {"s": "V_sal"}),
        "puente_desbalanceado": (_c(("V1", "V", "12 V", {"+": "A", "-": "0"}),
                                    ("R1", "R", "4 ohm", {"1": "A", "2": "B"}),
                                    ("R2", "R", "6 ohm", {"1": "B", "2": "0"}),
                                    ("R3", "R", "6 ohm", {"1": "A", "2": "C"}),
                                    ("R4", "R", "3 ohm", {"1": "C", "2": "0"})),
                                 {"B": "V_B", "C": "V_C"}),
    }


@pytest.mark.parametrize("nombre", ["malla_simple", "divisor_cargado", "puente_desbalanceado"])
def test_t8_1_op_contra_la_solucion_a_mano_del_banco(nombre):
    circuito, mapa = _canonicos()[nombre]
    espera = K.busca(nombre).espera                 # calculado a mano, no con el motor
    puntos = dict(corre(circuito, Analisis("OP")).puntos)
    for nudo, clave in mapa.items():
        e = espera[clave]
        assert abs(puntos[nudo] - Decimal(e.numerator) / e.denominator) < Decimal("1e-9")


# ----------------------------------- T8-4 transitorio vs exacto (h = τ/200) ----

def _tran(c, tstop, h, nudo):
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    cfg = TransientConfig(method="TR", tstop=tstop, h_init=h, h_min=h, h_max=h,
                          reltol=Decimal("1e-9"), abstol=Decimal("1e-12"), adaptive=False)
    r = solve_transient(c, cfg)
    assert r.status == TransientStatus.COMPLETED
    return [float(t) for t in r.times], [float(v) for v in r.node_trajectory(nudo)]


def _con_ic(c: Circuit, ics: dict) -> Circuit:
    out = Circuit(c.name)
    for x in c.components:
        p = dict(x.parameters)
        if x.ref in ics:
            p["ic"] = q(ics[x.ref])
        out.add(Component(x.ref, x.type, x.value, dict(x.pins), p))
    return out


def test_t8_4_rc_primer_orden():
    c = _con_ic(_c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
                   ("R1", "R", "1 kohm", {"1": "a", "2": "o"}),
                   ("C1", "C", "1 uF", {"1": "o", "2": "0"})), {"C1": "0 V"})
    tau = 1e-3
    ts, vs = _tran(c, Decimal("0.005"), Decimal(str(tau / 200)), "o")
    peor = max(abs(v - 5 * (1 - math.exp(-t / tau))) for t, v in zip(ts, vs) if t > 0)
    assert peor / 5 < 1e-3                          # < 0,1 % del salto


@pytest.mark.parametrize("r, regimen", [("100 ohm", "sub"), ("2 kohm", "critico"),
                                        ("5 kohm", "sobre")])
def test_t8_4_rlc_serie_en_los_tres_regimenes(r, regimen):
    # L = 1 H, C = 1 µF → ω0 = 1000 rad/s; crítico con R = 2√(L/C) = 2 kΩ
    c = _con_ic(_c(("V1", "V", "1 V", {"+": "a", "-": "0"}),
                   ("R1", "R", r, {"1": "a", "2": "b"}),
                   ("L1", "L", "1 H", {"1": "b", "2": "o"}),
                   ("C1", "C", "1 uF", {"1": "o", "2": "0"})), {"C1": "0 V", "L1": "0 A"})
    R, L, C = float(q(r).to_base()), 1.0, 1e-6
    a, w0 = R / (2 * L), 1 / math.sqrt(L * C)
    tau = 1 / max(a, w0) if regimen != "sobre" else 1 / (a + math.sqrt(a * a - w0 * w0))
    ts, vs = _tran(c, Decimal("0.01"), Decimal(str(tau / 200)), "o")

    def exacto(t):                                  # vC(t) al escalón, de la EDO
        if regimen == "sub":
            wd = math.sqrt(w0 * w0 - a * a)
            return 1 - math.exp(-a * t) * (math.cos(wd * t) + a / wd * math.sin(wd * t))
        if regimen == "critico":
            return 1 - math.exp(-a * t) * (1 + a * t)
        s1, s2 = -a + math.sqrt(a * a - w0 * w0), -a - math.sqrt(a * a - w0 * w0)
        return 1 - (s2 * math.exp(s1 * t) - s1 * math.exp(s2 * t)) / (s2 - s1)

    peor = max(abs(v - exacto(t)) for t, v in zip(ts, vs))
    assert peor < 1e-3, (regimen, peor)


# -------------------------------- T8-5 Monte Carlo vs propagación teórica ----

def test_t8_5_monte_carlo_contra_la_propagacion_lineal():
    tol = Decimal("0.01")                            # 1 %, σ = tol/3
    d = {r: {"media": v, "dev": v * tol / 3, "min": v * (1 - tol), "max": v * (1 + tol)}
         for r, v in (("R1", Decimal(2000)), ("R2", Decimal(4000)))}
    r = corre(divisor(), Analisis("MC", {"vars": d, "n": 1000, "semilla": 11,
                                         "mira": ["n2"], "limites": (7.9, 8.1)}))
    m = r.medidas
    # propagación de primer orden (independiente del muestreo)
    v, r1, r2 = 12.0, 2000.0, 4000.0
    s1, s2 = 2000 * 0.01 / 3, 4000 * 0.01 / 3
    d1, d2 = -v * r2 / (r1 + r2) ** 2, v * r1 / (r1 + r2) ** 2
    sigma = math.sqrt((d1 * s1) ** 2 + (d2 * s2) ** 2) * 0.98659  # normal truncada a ±3σ
    lo, hi = m["ic99_media"]
    assert float(lo) <= 8.0 <= float(hi)              # la media teórica, dentro del IC 99 %
    # σ muestral frente a la teórica: banda χ² al 99 % con n = 1000 (≈ ±5,8 %)
    assert 0.94 < float(m["sigma"]) / sigma < 1.06
    assert m["correlacion"]["R1"] < -0.5 < 0.5 < m["correlacion"]["R2"]
    assert Decimal(0) <= m["rendimiento"] <= 1 and m["cpk"] <= m["cp"]
    assert m["n"] + m["rechazadas_por_truncado"] == 1000
    # reproducible con la semilla
    r2_ = corre(divisor(), Analisis("MC", {"vars": d, "n": 1000, "semilla": 11, "mira": ["n2"]}))
    assert r2_.digest == r.digest


def test_mc_uniforme_y_ley_incompleta_se_dice():
    r = corre(divisor(), Analisis("MC", {"vars": {"R1": {"tipo": "uniforme", "min": 1900,
                                                         "max": 2100}},
                                         "n": 400, "semilla": 3, "mira": ["n2"]}))
    assert 7.8 < float(r.medidas["min"]) and float(r.medidas["max"]) < 8.2
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    # 2026-11-12: la triangular ya está hecha (`sim_mc`); incompleta, se dice qué falta
    with pytest.raises(EntradaInvalida, match="triangular necesita min, moda, max"):
        corre(divisor(), Analisis("MC", {"vars": {"R1": {"tipo": "triangular"}}}))
    with pytest.raises(EntradaInvalida, match="ley 'rara'"):
        corre(divisor(), Analisis("MC", {"vars": {"R1": {"tipo": "rara"}}}))


# ------------------------------------------ T8-6 ruido térmico √(4kTR) ----

K_B = 1.380649e-23


@pytest.mark.parametrize("r1, r2", [("10 kohm", "10 kohm"), ("1 kohm", "47 kohm")])
def test_t8_6_divisor_ruidoso(r1, r2):
    from academic_core.domain.circuits.circuits.ruido_circuito import analiza_ruido
    c = _c(("V1", "V", "0 V", {"+": "a", "-": "0"}),
           ("R1", "R", r1, {"1": "a", "2": "o"}), ("R2", "R", r2, {"1": "o", "2": "0"}))
    a, b = float(q(r1).to_base()), float(q(r2).to_base())
    banda = 10000.0
    esperado = math.sqrt(4 * K_B * 300 * (a * b / (a + b)) * banda)
    obtenido = float(analiza_ruido(c, "o", "1", str(1 + banda)).total_rms)
    assert abs(obtenido - esperado) / esperado < 1e-3


# -------------------------------------------------- T8-7 THD conocido ----

@pytest.mark.parametrize("h2, h3", [(0.1, 0.0), (0.05, 0.02), (0.001, 0.0)])
def test_t8_7_thd_de_senoidal_con_distorsion_conocida(h2, h3):
    f0, n, ciclos = 1000.0, 2000, 5
    paso = ciclos / f0 / n
    ts = [i * paso for i in range(n)]
    vs = [math.sin(2 * math.pi * f0 * t) + h2 * math.sin(4 * math.pi * f0 * t + 0.3)
          + h3 * math.sin(6 * math.pi * f0 * t) for t in ts]
    r = SIM.thd(ts, vs, f0)
    esperado_db = 20 * math.log10(math.hypot(h2, h3))
    assert abs(r["thd_db"] - esperado_db) < 0.5
    assert abs(r["thd"] - math.hypot(h2, h3)) < 1e-9
    assert abs(r["armonicos"][1] - 1) < 1e-9 and abs(r["armonicos"][2] - h2) < 1e-9


def test_thd_se_niega_sin_ciclos_enteros():
    ts = [i * 1e-5 for i in range(1000)]
    vs = [math.sin(2 * math.pi * 1234.5 * t) for t in ts]
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida, match="ciclos"):
        SIM.thd(ts, vs, 1234.5)
