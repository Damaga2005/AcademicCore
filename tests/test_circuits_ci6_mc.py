# SPDX-License-Identifier: MIT
"""CI-6 §8.7.2–§8.7.4: Monte Carlo ampliado, peor caso por sensibilidad,
sensibilidad en alterna y la tabla MC/WCA/GUM (`sim_mc`).

Oráculos: momentos teóricos de cada ley (media y varianza de la triangular,
de ln x en la log-normal), la propiedad de estratos del hipercubo latino, la
correlación teórica de LOT/DEV `σ_L²/(σ_L² + σ_D²)`, la propagación lineal de
un divisor escrita a mano y la derivada de |H| del RC en forma cerrada. Las
semillas son fijas: las bandas del 99 % son las de la teoría, y una prueba
que caiga fuera señala un defecto (o el 1 % de mala suerte con *esa* semilla,
que entonces se ve siempre igual).
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_mc
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def divisor(r1="2 kohm", r2="4 kohm"):
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q(r1), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q(r2), {"1": "n2", "2": "0"}))
    return c


def media_var(xs):
    n = len(xs)
    m = sum(xs) / n
    return m, sum((x - m) ** 2 for x in xs) / (n - 1)


Z99 = 2.5758


# ---------------------------------------------------------------- leyes ----

def test_triangular_media_y_varianza_teoricas():
    filas = sim_mc.plan({"R1": {"tipo": "triangular", "min": 900, "moda": 1000, "max": 1300}},
                        4000, 11)
    xs = [float(f["R1"]) for f in filas]
    m, v = media_var(xs)
    a, c, b = 900, 1000, 1300
    mu = (a + b + c) / 3
    var = (a * a + b * b + c * c - a * b - a * c - b * c) / 18
    assert abs(m - mu) < Z99 * math.sqrt(var / len(xs))
    assert 0.9 < v / var < 1.1                    # banda χ² del 99 % con n = 4000 ≈ ±6 %
    assert min(xs) >= a and max(xs) <= b


def test_lognormal_ln_x_es_normal():
    filas = sim_mc.plan({"R1": {"tipo": "lognormal", "nominal": 1000, "tol": "0.1"}}, 4000, 3)
    ln = [math.log(float(f["R1"])) for f in filas]
    m, v = media_var(ln)
    s = math.log(1.1) / 3
    assert abs(m - math.log(1000)) < Z99 * s / math.sqrt(len(ln))
    assert 0.9 < v / (s * s) < 1.1


def test_normal_truncada_por_la_inversa_respeta_los_limites():
    filas = sim_mc.plan({"R1": {"tipo": "normal", "media": 1000, "dev": 50, "min": 950,
                                "max": 1100}}, 2000, 5)
    xs = [f["R1"] for f in filas]
    assert min(xs) >= 950 and max(xs) <= 1100


def test_discreta_solo_da_valores_de_la_serie():
    vals = sim_mc.serie_e(D(1000), D("0.1"), "E24")
    assert vals == [D(910), D(1000), D(1100)]
    filas = sim_mc.plan({"R1": {"tipo": "discreta", "nominal": 1000, "tol": "0.1",
                                "serie": "E24"}}, 300, 2)
    xs = {f["R1"] for f in filas}
    assert xs == {D(910), D(1000), D(1100)}
    # E96 salta de 976 a 1000 y a 1020; 988 y 1010 son de E192
    assert sim_mc.serie_e(D(1000), D("0.02"), "E96") == [D(1000), D(1020)]
    assert sim_mc.serie_e(D(1000), D("0.02"), "E192") == [D(988), D(1000), D(1010), D(1020)]


def test_hipercubo_latino_un_valor_por_estrato():
    n = 50
    filas = sim_mc.muestras_uniformes(n, 3, 9, lhs=True)
    for j in range(3):
        estratos = sorted(int(f[j] * n) for f in filas)
        assert estratos == list(range(n))
    # las columnas se permutan por separado: no quedan correlacionadas entre sí
    c0 = [f[0] for f in filas]
    c1 = [f[1] for f in filas]
    m0, m1 = sum(c0) / n, sum(c1) / n
    r = sum((a - m0) * (b - m1) for a, b in zip(c0, c1)) / math.sqrt(
        sum((a - m0) ** 2 for a in c0) * sum((b - m1) ** 2 for b in c1))
    assert abs(r) < Z99 / math.sqrt(n - 1)
    simple = sim_mc.muestras_uniformes(n, 3, 9, lhs=False)
    assert sorted(int(f[0] * n) for f in simple) != list(range(n))


def test_lot_dev_correlacion_teorica_y_ratio_apareado():
    vars_ = {r: {"tipo": "lotdev", "nominal": 1000, "lot": "0.05", "dev": "0.01",
                 "grupo": "A", "ley": "normal"} for r in ("R1", "R2")}
    filas = sim_mc.plan(vars_, 3000, 4)
    x1 = [float(f["R1"]) for f in filas]
    x2 = [float(f["R2"]) for f in filas]
    m1, v1 = media_var(x1)
    m2, v2 = media_var(x2)
    cov = sum((a - m1) * (b - m2) for a, b in zip(x1, x2)) / (len(x1) - 1)
    r = cov / math.sqrt(v1 * v2)
    rho = 0.05 ** 2 / (0.05 ** 2 + 0.01 ** 2)
    # intervalo de Fisher al 99 %
    z, zr = math.atanh(r), math.atanh(rho)
    assert abs(z - zr) < Z99 / math.sqrt(len(x1) - 3)


def test_leyes_mal_dadas_se_rehusan():
    for d in ({"tipo": "triangular", "min": 2, "moda": 1, "max": 3},
              {"tipo": "discreta", "nominal": 1200, "tol": "0.001", "serie": "E6"},
              {"tipo": "rara"}):
        with pytest.raises(EntradaInvalida):
            sim_mc.plan({"R1": d}, 3, 1)


# ------------------------------------------------- estadísticas y salida ----

def test_mc_ampliado_por_corre_con_percentiles_histograma_y_reproducible():
    p = {"vars": {"R1": {"tipo": "triangular", "min": 1900, "moda": 2000, "max": 2100},
                  "R2": {"tipo": "normal", "nominal": 4000, "tol": "0.01"}},
         "mira": ["n2"], "n": 400, "semilla": 3, "lhs": True, "limites": (7.9, 8.1)}
    a = corre(divisor(), Analisis("MC", p))
    b = corre(divisor(), Analisis("MC", p))
    assert a.digest == b.digest
    m = a.medidas
    assert m["muestreo"] == "hipercubo latino" and m["n"] == 400
    assert m["p1"] <= m["p5"] <= m["p50"] <= m["p95"] <= m["p99"]
    h = m["histograma"]
    assert sum(h["cuentas"]) == 400 and abs(sum(h["esperadas"]) - 400) < 1e-6
    assert m["correlacion"]["R1"] < 0 < m["correlacion"]["R2"]   # V(n2) baja con R1
    assert 0 <= m["rendimiento"] <= 1


def test_percentil_tipo_7():
    xs = [D(k) for k in range(1, 11)]
    assert sim_mc.percentil(xs, D(50)) == D("5.5")
    assert sim_mc.percentil(xs, D(0)) == 1 and sim_mc.percentil(xs, D(100)) == 10


# ----------------------------------------------- tabla MC / WCA / GUM ----

def test_tabla_gum_coincide_con_la_propagacion_a_mano_y_con_el_mc():
    vars_ = {"R1": {"tipo": "uniforme", "min": 1980, "max": 2020},
             "R2": {"tipo": "uniforme", "min": 3960, "max": 4040}}
    t = sim_mc.compara(divisor(), vars_, sim_mc.medida_nudo("n2"), n=2000, semilla=8)
    # y = 12·R2/(R1+R2); ∂y/∂R1 = −12·R2/(R1+R2)², ∂y/∂R2 = 12·R1/(R1+R2)²
    s1, s2 = -12 * 4000 / 6000 ** 2, 12 * 2000 / 6000 ** 2
    u1, u2 = 20 / math.sqrt(3), 40 / math.sqrt(3)
    u = math.hypot(s1 * u1, s2 * u2)
    assert abs(float(t["gum_u"]) - u) < 1e-6 * u
    assert abs(float(t["sensibilidades"]["R1"]) - s1) < 1e-9
    # el σ del MC dentro de la banda χ² del 99 % (n = 2000: ±8 %)
    assert 0.92 < float(t["mc"]["sigma"]) / u < 1.08
    w = t["wca"]
    assert w["coincide_con_exhaustivo"]
    assert w["y_max"] == D(12) * 4040 / (1980 + 4040) or abs(
        w["y_max"] - D(12) * 4040 / (1980 + 4040)) < D("1e-20")
    # aquí |S1·a1| = |S2·a2| (12·4000·20 = 12·2000·40, sobre 6000²): cuotas a medias
    assert abs(w["cuota"]["R1"] - D("0.5")) < D("1e-6")
    assert [f["metodo"].split(" ")[0] for f in t["tabla"]] == ["WCA", "GUM", "MC"]


def test_la_pieza_que_domina():
    vars_ = {"R1": {"tipo": "uniforme", "min": 1900, "max": 2100},   # ±5 %
             "R2": {"tipo": "uniforme", "min": 3996, "max": 4004}}   # ±0,1 %
    t = sim_mc.compara(divisor(), vars_, sim_mc.medida_nudo("n2"), n=50, semilla=1)
    assert t["wca"]["domina"] == "R1" and t["wca"]["cuota"]["R1"] > D("0.9")


def test_la_tabla_rehusa_lot_dev():
    vars_ = {"R1": {"tipo": "lotdev", "nominal": 1, "lot": "0.1", "dev": "0.1", "grupo": "A"}}
    with pytest.raises(EntradaInvalida, match="LOT/DEV"):
        sim_mc.compara(divisor(), vars_, sim_mc.medida_nudo("n2"))


def test_mc_con_tabla_por_corre():
    r = corre(divisor(), Analisis("MC", {"vars": {
        "R1": {"tipo": "uniforme", "min": 1980, "max": 2020}}, "mira": ["n2"], "n": 50,
        "compara": True}))
    assert len(r.medidas["tabla"]) == 3 and "gum_u" in r.medidas


# --------------------------------------------- WORST por sensibilidad ----

def test_peor_caso_por_sensibilidad_y_dominante():
    r = corre(divisor(), Analisis("WORST", {"vars": {"R1": (1900, 2100), "R2": (3990, 4010)},
                                            "mira": ["n2"]}))
    ps = r.medidas["por_sensibilidad"]
    assert ps["coincide_con_esquinas"] and ps["domina"] == "R1"
    lo = Fraction(12) * 3990 / (2100 + 3990)
    assert abs(ps["y_min"] - D(lo.numerator) / lo.denominator) < D("1e-20")


# ------------------------------------------------------ sensibilidad AC ----

def test_sensibilidad_ac_del_rc_contra_la_derivada_cerrada():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    r = corre(c, Analisis("SENS", {"vars": ["R1", "C1"], "mira": ["out"], "f": 1000,
                                   "fuente": "V1", "entrada": "in"}))
    w, R, C = 2 * math.pi * 1000, 1000.0, 1e-6
    x = w * R * C
    d_r = -(w * C) ** 2 * R / (1 + x * x) ** 1.5
    d_c = -(w * R) ** 2 * C / (1 + x * x) ** 1.5
    assert abs(float(r.medidas["R1"]["d_magnitud"]) - d_r) < 1e-9 * abs(d_r)
    assert abs(float(r.medidas["C1"]["d_magnitud"]) - d_c) < 1e-9 * abs(d_c)
    # relativa: (R/|H|)·∂|H|/∂R = −x²/(1+x²), igual para R y C
    rel = -x * x / (1 + x * x)
    assert abs(float(r.medidas["R1"]["relativa"]) - rel) < 1e-9
    assert abs(float(r.medidas["C1"]["relativa"]) - rel) < 1e-9


def test_mc_de_cualquier_medida_la_fc_de_un_rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    r = corre(c, Analisis("MC", {
        "vars": {"R1": {"tipo": "uniforme", "min": 900, "max": 1100}}, "n": 6, "semilla": 2,
        "medida": {"analisis": {"tipo": "AC", "params": {
            "f1": 1, "f2": 100000, "n": 11, "fuente": "V1", "entrada": "in", "salida": "out"}},
            "clave": "metricas.fc"}}))
    # fc respecto a la ganancia a 1 Hz ≈ 1/(2πRC) con R en [900, 1100]
    lo, hi = 1 / (2 * math.pi * 1100e-6), 1 / (2 * math.pi * 900e-6)
    assert lo * 0.999 < float(r.medidas["min"]) and float(r.medidas["max"]) < hi * 1.001
    assert r.medidas["correlacion"]["R1"] < -0.99          # fc baja al subir R
