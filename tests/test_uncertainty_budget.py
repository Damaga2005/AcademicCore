# SPDX-License-Identifier: MIT
"""El presupuesto de incertidumbre contra ejemplos publicados y contra cuentas hechas aparte con NumPy y SciPy.

Los ejemplos publicados (GUM H.2 y EA-4/02 S9) se escriben como los datos de la pantalla. En H.2 el enunciado da φ en
radianes con más cifras de las que salen de sus lecturas redondeadas: los límites de cada comparación están escritos."""

from __future__ import annotations

import math
import re
from decimal import Decimal

import pytest

from academic_core.application import circuit_tools as T
from academic_core.application import uncertainty_budget as U
from academic_core.domain.circuits import gum
from academic_core.domain.circuits.metrology import o7_montecarlo as mc

np = pytest.importorskip("numpy")
stats = pytest.importorskip("scipy.stats")

BY = {e[0]: e for e in U.EXAMPLES}


def _run(name: str) -> U.Budget:
    found = U.study(BY[name][2], list(BY[name][3]))
    assert found.error == ""
    return found


def _num(text: str) -> float:
    return float(text.replace("−", "-").replace(",", ".").split()[0])


def _kpi(b: U.Budget, name: str) -> float:
    return _num(next(k["value"] for k in b.kpi if k["name"] == name))


def _one(eq: str, *rows, **top) -> U.Budget:
    return U.study({"y": "Y", "eq": eq, "unit": ""} | top, list(rows))


# -- ejemplos publicados ---------------------------------------------------------------------------------
def test_gum_h2_simultaneous_readings():
    """JCGM 100:2008, H.2: R = 127,732 Ω y u(R) = 0,071 Ω con los coeficientes de correlación de sus lecturas."""
    b = _run("impedance")
    assert b.said.startswith("R = (127,73 ±") and _kpi(b, "u_c") == pytest.approx(0.071, abs=0.0005)
    said = next(x["text"] for x in b.steps if x["title"] == "Correlación")
    assert [round(_num(x), 2) for x in re.findall(r"= (\S+?)(?:;|$)", said)] == [-0.36, 0.86, -0.65]
    assert _kpi(b, "ν efectivos") == 4 and _kpi(b, "k") == pytest.approx(stats.t.ppf(0.975, 4), abs=5e-4)


def test_ea_4_02_s9_multimeter_at_100_v():
    """EA-4/02 M:2022, S9: E = 0,1 V, u(E) = 0,030 V; domina la resolución de 0,1 V con reparto rectangular."""
    b = _run("meter")
    assert _kpi(b, "E") == 0.1 and _kpi(b, "u_c") == pytest.approx(0.030, abs=0.0005)
    assert b.rows[0]["name"] == "Vx" and b.rows[0]["what"] == "Resolución" and b.rows[0]["percent"] > 90
    assert b.verdict["ok"] and any("simulación" in n for n in b.notes)


# -- contra una cuenta aparte ----------------------------------------------------------------------------
def test_voltage_over_current_against_a_calculation_by_hand():
    v, i = np.array([5.003, 5.001, 5.004, 5.002, 5.003]), np.array([2.01, 2.00, 2.01, 2.02, 2.01]) * 1e-3
    parts = [(1 / i.mean(), v.std(ddof=1) / 5 ** .5, 4), (1 / i.mean(), 0.001 / 12 ** .5, math.inf), (1 / i.mean(), (0.005 * v.mean() + 0.002) / 3 ** .5, math.inf)]
    slope = v.mean() / i.mean() ** 2
    parts += [(slope, i.std(ddof=1) / 5 ** .5, 4), (slope, 1e-5 / 12 ** .5, math.inf), (slope, (0.01 * i.mean() + 3e-5) / 3 ** .5, math.inf)]
    uc = sum((c * u) ** 2 for c, u, _n in parts) ** .5
    nu = uc ** 4 / sum((c * u) ** 4 / n for c, u, n in parts)
    b = _run("ohm")
    assert _kpi(b, "R") == pytest.approx(v.mean() / i.mean(), abs=0.5) and _kpi(b, "u_c") == pytest.approx(uc, rel=5e-4)
    assert _kpi(b, "ν efectivos") == pytest.approx(nu, rel=1e-3) and _kpi(b, "k") == pytest.approx(stats.t.ppf(0.975, nu), abs=1e-3)
    assert sum(r["percent"] for r in b.rows) == pytest.approx(100, abs=1e-6)


@pytest.mark.parametrize("name", ["ohm", "rc", "shunt", "gain"])
def test_the_draw_agrees_with_numpy(name):
    """El intervalo del sorteo del motor, contra otro sorteo grande hecho con NumPy y las mismas leyes."""
    rng, n = np.random.default_rng(5), 400_000

    def flat(a):
        return rng.uniform(-a, a, n)

    def noisy(x):
        x = np.array(x)
        return x.mean() + x.std(ddof=1) / len(x) ** .5 * rng.standard_t(len(x) - 1, n)
    if name == "ohm":
        i = noisy([2.01, 2.00, 2.01, 2.02, 2.01])
        y = (noisy([5.003, 5.001, 5.004, 5.002, 5.003]) + flat(0.0005) + flat(0.005 * 5.0026 + 0.002)) / (i + flat(0.005) + flat(0.0201 + 0.03)) * 1e3
    elif name == "rc":
        y = 1 / (2 * np.pi * (1e4 + flat(100)) * (15e-9 + flat(0.75e-9)))
    elif name == "shunt":
        y = (noisy([48.12, 48.15, 48.11, 48.14]) + flat(0.005) + flat(0.0005 * 48.13 + 0.03)) / (9.998 + 0.002 * rng.standard_normal(n))
    else:
        y = 20 * np.log10((3.14 + flat(0.01) + flat(0.0942)) / (0.102 + flat(0.0005) + flat(0.00306)))
    b = _run(name)
    (lo, hi), width = b.marks[0], np.diff(np.percentile(y, [2.5, 97.5]))[0]
    assert [float(lo), float(hi)] == pytest.approx(list(np.percentile(y, [2.5, 97.5])), abs=0.03 * width)


def test_correlation_changes_the_result_as_the_formula_says():
    rows = {"name": "A", "obs": "3", "u": "0.1"}, {"name": "B", "obs": "2", "u": "0.2"}
    for eq, sign in (("A+B", 1), ("A-B", -1)):
        b = _one(eq, *rows, corr="A, B: 0.8")
        want = (0.01 + 0.04 + sign * 2 * 0.8 * 0.02) ** .5
        assert _kpi(b, "u_c") == pytest.approx(want, rel=5e-4)
        assert float(b.marks[0][1] - b.marks[0][0]) == pytest.approx(2 * 1.96 * want, rel=0.04)
    assert _kpi(_one("A+B", *rows), "u_c") == pytest.approx(0.05 ** .5, rel=5e-4)


# -- lo que estaba mal en el motor -----------------------------------------------------------------------
def test_prefixes_do_not_change_the_uncertainty():
    """V/I con I en mA daba una u_c mil veces menor que con I en A."""
    v = {"name": "V", "unit": "V", "obs": "5", "u": "0.01"}
    a, m = (U.study({"y": "R", "eq": "V/I", "unit": "Ω"}, [v, {"name": "I", "unit": unit, "obs": x, "u": u}]) for unit, x, u in (("A", "0.002", "0.00001"), ("mA", "2", "0.01")))
    want = 2500 * ((0.01 / 5) ** 2 + (0.01 / 2) ** 2) ** .5
    assert _kpi(a, "u_c") == _kpi(m, "u_c") == pytest.approx(want, rel=5e-4)


def _uc(eq: str, **values) -> float:
    model = gum.MeasurementModel(measurand="Y", equation=eq, input_names=tuple(values), output_unit="")
    return float(gum.evaluate_gum(model, {k: gum.InputQuantity(name=k, nominal_value=x, standard_uncertainty=u, unit="") for k, (x, u) in values.items()}).combined_standard_uncertainty)


@pytest.mark.parametrize(("eq", "values", "slopes"), [
    ("X*X", {"X": (3, 0.1)}, [6]),                                                     # la regla del producto suponía dos magnitudes distintas
    ("A*B/(A+C)", {"A": (1, 0.1), "B": (2, 0.1), "C": (3, 0.1)}, [2 * 3 / 16, 1 / 4, -2 / 16]),   # parece un divisor de tensión y no lo es
    ("A*B", {"A": (3e-12, 1e-13), "B": (2, 0.1)}, [2, 3e-12]),                          # un paso fijo de 1e-9 se comía el valor
    ("sin(A)", {"A": (2e-12, 1e-13)}, [1]),
])
def test_sensitivities_against_the_derivative_by_hand(eq, values, slopes):
    want = sum((c * u) ** 2 for c, (_x, u) in zip(slopes, values.values(), strict=True)) ** .5
    assert _uc(eq, **values) == pytest.approx(want, rel=1e-5)


def test_u_shaped_law_is_the_arcsine():
    """Una magnitud que oscila entre −a y a: reparto arcoseno, comprobado con Kolmogórov-Smirnov."""
    q = gum.InputQuantity(name="X", nominal_value=0, standard_uncertainty=1 / 2 ** .5, unit="", distribution="ushape")
    model = gum.MeasurementModel(measurand="Y", equation="X", input_names=("X",), output_unit="")
    found = mc.simular_gum(model, {"X": q}, resultado=gum.evaluate_gum(model, {"X": q}), muestras=4000, semilla=3)
    assert stats.kstest([float(x) for x in found.valores], stats.arcsine(-1, 2).cdf).pvalue > 0.01


# -- hojas de instrumento ---------------------------------------------------------------------------------
@pytest.mark.parametrize(("spec", "want"), [("0.5% + 2d", 0.027), ("0,5 % lectura + 2 dgt", 0.027), ("0.1%FS", 0.01), ("0.5% + 0.1% FS + 1d", 0.036), ("0.02", 0.02), ("±(1% + 3d)", 0.053)])
def test_specifications_as_the_data_sheets_write_them(spec, want):
    assert float(U.half_width(spec, Decimal(5), Decimal("0.001"), Decimal(10), "V")[0]) == pytest.approx(want)


def test_conformity_counts_the_uncertainty():
    x = {"name": "X", "obs": "9.9", "u": "0.1"}
    inside, near, out = (_one("X", x, lo="9", hi=h) for h in ("11", "10", "9.5"))
    assert inside.verdict["ok"] and not near.verdict["ok"] and not out.verdict["ok"]
    assert len({b.verdict["text"] for b in (inside, near, out)}) == 3
    assert _num(near.verdict["note"].split(": ")[-1]) == pytest.approx(100 * stats.norm.cdf(1), abs=0.01)


@pytest.mark.parametrize(("eq", "rows", "top"), [
    ("V+I", [{"name": "V", "unit": "V", "obs": "5", "u": "0.1"}, {"name": "I", "unit": "A", "obs": "1", "u": "0.1"}], {}),
    ("V/x", [{"name": "V", "obs": "5", "u": "0.1"}], {}), ("import os", [{"name": "V", "obs": "5", "u": "0.1"}], {}), ("V", [], {}), ("", [{"name": "V", "obs": "5", "u": "0.1"}], {}),
    ("V/(V-V)", [{"name": "V", "obs": "5", "u": "0.1"}], {}), ("V", [{"name": "V", "obs": "hola"}], {}), ("V", [{"name": "V", "obs": "5", "spec": "0.5% + 2d"}], {}),
    ("V", [{"name": "V", "obs": "5", "u": "-1"}], {}), ("V", [{"name": "V", "obs": "5", "u": "0.1"}], {"p": "150"}), ("V", [{"name": "V", "obs": "nan", "u": "0.1"}], {}), ("V", [{"name": "V", "obs": "1e999", "u": "0.1"}], {}),
    ("V*W", [{"name": "V", "obs": "5", "u": "0.1"}, {"name": "W", "obs": "5", "u": "0.1"}], {"corr": "V, W: 3"}), ("V", [{"name": "V", "obs": "5", "u": "0.1"}, {"name": "V", "obs": "5", "u": "0.1"}], {}),
])
def test_bad_data_gets_a_reason_and_no_result(eq, rows, top):
    b = _one(eq, *rows, **top)
    assert b.error and b.error[0].isupper() and not b.kpi and not b.rows and not b.bins
    assert not any(x in b.error for x in ("Traceback", "Decimal", "Error(", "dimension "))


# -- calculadoras: lo que se ha arreglado o añadido ---------------------------------------------------------
def _tool(name: str, **changes) -> dict[str, str]:
    r = T.run(name, {f["name"]: f["example"] for f in T.form("measurement", name)} | changes)
    return {v["key"]: v["value"] for v in r.values} | {"error": r.error, "checked": r.checked}


def test_dimensional_looks_at_both_sides():
    assert "V está en A" in _tool("dimensional", valores="V=12 A; I=3 A; R=4 ohm")["error"]
    assert _tool("dimensional")["coincide"] == "sí" and _tool("dimensional", valores="V=11 V; I=3 A; R=4 ohm")["coincide"] == "no"


@pytest.mark.parametrize(("value", "digits", "want"), [("12", "4", "12,00 V"), ("0.00999", "2", "0,010 V"), ("9.996", "3", "10,0 V"), ("12340000", "2", "1,2·10⁷ V"), ("-12.345", "4", "−12,35 V")])
def test_significant_digits_keep_their_zeros(value, digits, want):
    r = _tool("cifras", valor=value, cifras=digits)
    assert r["redondeo"] == want and r["checked"]


def test_all_the_e_series_and_their_neighbours():
    r = _tool("serie-e", valor="4.32k", serie="E96")
    assert r["nominal"] == "4,32 kΩ" and r["error_rel"] == "0 %"
    r = _tool("serie-e", valor="5k", serie="E24")
    assert (r["por_defecto"], r["por_exceso"]) == ("4,7 kΩ", "5,1 kΩ")


def test_an_ammeter_reads_amperes_and_outliers_are_counted_from_one():
    r = _tool("intrusismo", instrumento="amperimetro", rth="1k", valor="10")
    assert r["medida_A"] == "4,95 mA" and "medida" not in r
    assert _tool("aberrantes")["chauvenet"] == _tool("aberrantes")["iqr"] == "12,9 (n.º 6)"


def test_noise_densities_as_the_data_sheets_write_them():
    assert _tool("ruido", ew="10 nV/√Hz") == _tool("ruido", ew="10") == _tool("ruido", ew="0.01 uV/√Hz")
