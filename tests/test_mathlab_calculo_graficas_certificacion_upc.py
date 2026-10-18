# SPDX-License-Identifier: MIT
"""Certificación integral de capacidades gráficas de MathLab para exámenes UPC (ETSETB / FIB / ETSEIAT).

Verifica que TODO cálculo de Cálculo y Álgebra que requiera representación gráfica
produce un contrato de Graph (2D / 3D / Malla) completo, exacto y renderizable en PlotView / PlotView3D,
sin artefactos de salto vertical sobre asíntotas y con preservación de discontinuidades exactas.
"""
from __future__ import annotations

import math
import pytest

import academic_core.domain.engineering.mathlab as ML
from academic_core.ui.math_lab import series_de, curvas_de_3d, mallas_de_3d


# ---------------------------------------------------------------------------
# 1. Estudio completo de funciones y representación gráfica (1D)
# ---------------------------------------------------------------------------


def test_grafica_estudio_racional_con_asintotas_verticales_y_oblicuas():
    """Examen Cálculo: f(x) = (x^2+1)/(x-1).
    Asíntota vertical x = 1, oblicua y = x + 1, extremos en 1 ± √2.
    """
    r = ML.calcular(ML.Peticion("estudio", {"expr": "(x^2+1)/(x-1)", "var": "x"}))
    assert r.sello.verdict in ("verificado", "solo_numerico")
    assert r.grafica is not None

    gr = r.grafica
    assert len(gr.series) >= 2  # curva f(x) + asíntota oblicua
    nombres = [s.name for s in gr.series]
    assert any("x - 1" in nom for nom in nombres)
    assert any("asíntota y = x + 1" in nom for nom in nombres)

    # Comprobar que la curva f(x) tiene marcada la discontinuidad en x = 1
    s_f = gr.series[0]
    assert len(s_f.discontinuities) > 0

    # Comprobar que series_de para PlotView parte la curva en 2 tramos y no cruza x = 1
    tramos = series_de(gr)
    assert len(tramos) >= 3  # 2 tramos de f + 1 de la asíntota
    tramos_f = [t for t in tramos if "asíntota" not in t[0]]
    assert len(tramos_f) == 2
    # El primer tramo termina antes de 1 y el segundo empieza después de 1
    assert max(tramos_f[0][1]) < 1.05
    assert min(tramos_f[1][1]) > 0.95


def test_grafica_estudio_cubica_asintota_oblicua_e_inflexion():
    """Examen Cálculo: f(x) = x^3/(x^2-1).
    Asíntotas verticales x = ±1, oblicua y = x, inflexión en (0, 0).
    """
    r = ML.calcular(ML.Peticion("estudio", {"expr": "x^3/(x^2-1)", "var": "x"}))
    assert r.grafica is not None
    gr = r.grafica
    assert len(gr.series) >= 2  # curva f(x) + asíntota oblicua y = x
    assert any("asíntota y = x" in s.name for s in gr.series)

    # 2 discontinuidades marcadas (en x = -1 y x = 1)
    s_f = gr.series[0]
    assert len(s_f.discontinuities) >= 2


def test_grafica_estudio_trascendente_asintota_horizontal_e_inflexion():
    """Examen Cálculo: f(x) = x*exp(-x).
    Asíntota horizontal y = 0, máximo relativo en (1, e^-1), inflexión en (2, 2e^-2).
    """
    r = ML.calcular(ML.Peticion("estudio", {"expr": "x*exp(-x)", "var": "x"}))
    assert r.grafica is not None
    gr = r.grafica
    assert len(gr.series) >= 2  # f(x) + asíntota y = 0
    assert any("asíntota y = 0" in s.name for s in gr.series)
    tramos = series_de(gr)
    assert len(tramos) >= 2


def test_grafica_estudio_dominio_unilateral_ln_x_sobre_x():
    """Examen Cálculo: f(x) = ln(x)/x.
    Dominio (0, +∞), asíntota vertical x = 0, horizontal y = 0.
    """
    r = ML.calcular(ML.Peticion("estudio", {"expr": "ln(x)/x", "var": "x"}))
    assert r.grafica is not None
    gr = r.grafica
    s_f = gr.series[0]
    # Todos los puntos muestreados deben ser estrictamente positivos
    pts_reales = [x for x, y in zip(s_f.xs, s_f.ys) if not math.isnan(y)]
    assert len(pts_reales) > 50
    assert all(x > 0 for x in pts_reales)


def test_grafica_estudio_raiz_dominio_acotado():
    """Examen Cálculo: f(x) = sqrt(4 - x^2).
    Dominio [-2, 2].
    """
    r = ML.calcular(ML.Peticion("estudio", {"expr": "sqrt(4-x^2)", "var": "x"}))
    assert r.grafica is not None
    s_f = r.grafica.series[0]
    pts_reales = [(x, y) for x, y in zip(s_f.xs, s_f.ys) if not math.isnan(y)]
    assert len(pts_reales) > 50
    assert all(-2.01 <= x <= 2.01 for x, y in pts_reales)
    assert all(y >= -1e-6 for x, y in pts_reales)


# ---------------------------------------------------------------------------
# 2. Derivadas y Primitivas simultáneas
# ---------------------------------------------------------------------------


def test_grafica_derivar_superpone_f_y_derivada():
    """Calcula f' y devuelve ambas curvas sobre los mismos ejes."""
    r = ML.calcular(ML.Peticion("derivar", {"expr": "x^3 - 3*x", "var": "x"}))
    assert r.grafica is not None
    assert len(r.grafica.series) == 2
    nombres = [s.name for s in r.grafica.series]
    assert any("y =" in n for n in nombres)
    assert any("y' =" in n for n in nombres)


def test_grafica_primitiva_superpone_f_y_primitiva():
    """Calcula primitiva F(x) y devuelve f y F simultáneas."""
    r = ML.calcular(ML.Peticion("primitiva", {"expr": "(x+3)/(x^2-3*x+2)", "var": "x"}))
    assert r.grafica is not None
    assert len(r.grafica.series) == 2
    nombres = [s.name for s in r.grafica.series]
    assert any("f(x) =" in n for n in nombres)
    assert any("F(x) =" in n for n in nombres)


# ---------------------------------------------------------------------------
# 3. Integrales Definidas, Áreas y Sumas de Riemann
# ---------------------------------------------------------------------------


def test_grafica_integral_definida_area_bajo_la_curva():
    """Calcula ∫_0^2 x^2 dx y devuelve la gráfica del área acotada."""
    r = ML.calcular(ML.Peticion("integrar", {"expr": "x^2", "var": "x", "desde": "0", "hasta": "2"}))
    assert r.grafica is not None
    assert len(r.grafica.series) == 1
    assert "región bajo x²" in r.grafica.description
    assert "2.66667" in r.grafica.description
    # Los puntos deben estar en el intervalo [0, 2]
    xs = r.grafica.series[0].xs
    assert min(xs) >= 0.0 and max(xs) <= 2.0


def test_grafica_area_entre_dos_curvas():
    """Calcula el área entre f(x) = x^2 y g(x) = x en [0, 1]."""
    r = ML.calcular(ML.Peticion("aplicacion_integral", {
        "tipo": "area", "f": "x^2", "g": "x", "a": "0", "b": "1", "var": "x"
    }))
    assert r.grafica is not None
    assert len(r.grafica.series) == 2
    nombres = [s.name for s in r.grafica.series]
    assert any("f(x) = x²" in n for n in nombres)
    assert any("g(x) = x" in n for n in nombres)


def test_grafica_sumas_de_riemann_rectangulos():
    """Visualización de rectángulos de aproximación de Riemann."""
    r = ML.calcular(ML.Peticion("riemann", {
        "expr": "x^2", "a": "0", "b": "2", "n": 4, "tipo": "medio"
    }))
    assert r.grafica is not None
    assert len(r.grafica.series) == 1
    assert "rectángulos" in r.grafica.series[0].name


# ---------------------------------------------------------------------------
# 4. Polinomios y Desarrollos de Taylor
# ---------------------------------------------------------------------------


def test_grafica_taylor_compara_f_y_polinomio():
    """Compara f(x) y su polinomio de Taylor P_n(x) centrado en a."""
    r = ML.calcular(ML.Peticion("taylor", {
        "expr": "exp(x)", "centro": "0", "orden": 3, "x0": "1"
    }))
    assert r.grafica is not None
    assert len(r.grafica.series) == 2
    nombres = [s.name for s in r.grafica.series]
    assert any("f(x) = exp(x)" in n for n in nombres)
    assert any("P(x) =" in n for n in nombres)


# ---------------------------------------------------------------------------
# 5. Lugares Geométricos en ℂ (Cónicas)
# ---------------------------------------------------------------------------


def test_grafica_lugar_geometrico_parabola():
    """Examen Álgebra/Cálculo: |z - 2i| = Im(z) -> Parábola."""
    r = ML.calcular(ML.Peticion("complejo", {
        "calculo": "lugar_geometrico", "ecuacion": "|z - 2i| = Im(z)"
    }))
    assert r.grafica is not None
    assert len(r.grafica.series) == 1
    assert r.grafica.x_label == "Re(z)"
    assert r.grafica.y_label == "Im(z)"
    assert len(r.grafica.series[0].xs) > 50


def test_grafica_lugar_geometrico_circunferencia():
    """Examen Álgebra/Cálculo: |z - (1 + 2i)| = 3 -> Circunferencia."""
    r = ML.calcular(ML.Peticion("complejo", {
        "calculo": "lugar_geometrico", "ecuacion": "|z - (1 + 2i)| = 3"
    }))
    assert r.grafica is not None
    assert len(r.grafica.series) == 1
    s = r.grafica.series[0]
    # Comprobar radio constante
    for x, y in zip(s.xs, s.ys):
        dist = math.hypot(x - 1.0, y - 2.0)
        assert abs(dist - 3.0) < 1e-4


# ---------------------------------------------------------------------------
# 6. Cálculo Vectorial 3D: Curvas y Mallas de Superficie
# ---------------------------------------------------------------------------


def test_grafica_vectorial_3d_curva_espacio():
    """Curva alabada en ℝ³: r(t) = (cos t, sin t, t)."""
    r = ML.calcular(ML.Peticion("vectorial", {
        "calculo": "linea_escalar",
        "campo": "x*y",
        "curva": {"r": ["cos(t)", "sin(t)", "t"], "t": "t", "a": "0", "b": "2*pi"}
    }))
    assert r.grafica is not None
    curvas = curvas_de_3d(r.grafica)
    assert len(curvas) == 1
    nombre, xs, ys, zs = curvas[0]
    assert len(xs) == 201
    assert abs(xs[0] - 1.0) < 1e-4
    assert abs(ys[0] - 0.0) < 1e-4


def test_grafica_vectorial_3d_malla_superficie():
    """Malla de superficie en ℝ³: cono r(u, v) = (u cos v, u sin v, u)."""
    r = ML.calcular(ML.Peticion("vectorial", {
        "calculo": "superficie_escalar",
        "campo": "z",
        "superficie": {
            "r": ["u*cos(v)", "u*sin(v)", "u"],
            "u": "u",
            "v": "v",
            "limites": [["u", "0", "1"], ["v", "0", "2*pi"]]
        }
    }))
    assert r.grafica is not None
    mallas = mallas_de_3d(r.grafica)
    assert len(mallas) == 1
    nombre, nu, nv, pts = mallas[0]
    assert nu == 25 and nv == 25
    assert len(pts) == 625
