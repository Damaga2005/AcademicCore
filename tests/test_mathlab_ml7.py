# SPDX-License-Identifier: MIT
"""ML-7: línea, superficie, potencial y Green/Stokes/Gauss por los dos lados."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import vectorial_cuadricas
from academic_core.domain.circuits.mathlab import vectorial_curvas
from academic_core.domain.circuits.mathlab import vectorial_potencial
from academic_core.domain.circuits.mathlab import vectorial_superficies
from academic_core.domain.circuits.mathlab import vectorial_teoremas

CIRC = {"r": ["cos(t)", "sin(t)"], "t": "t", "a": 0, "b": "2*pi"}
HELICE = {"r": ["cos(t)", "sin(t)", "t"], "a": 0, "b": "2*pi"}
ESFERA = {"r": ["sin(u)*cos(v)", "sin(u)*sin(v)", "cos(u)"],
          "limites": [["u", 0, "pi"], ["v", 0, "2*pi"]]}


def _v(r):
    return float(mx.valor_real(r.exacto, {}))


def test_linea():
    assert abs(_v(vectorial_curvas.circulacion(["-y", "x"], CIRC)) - 2 * math.pi) < 1e-12
    assert abs(_v(vectorial_curvas.linea_escalar("1", HELICE)) - 2 * math.pi * math.sqrt(2)) < 1e-12
    assert abs(_v(vectorial_curvas.linea_escalar("x^2", {"r": ["2*cos(t)", "2*sin(t)"], "a": 0,
                                           "b": "2*pi"})) - 8 * math.pi) < 1e-12


def test_potencial():
    phi = vectorial_potencial.potencial(["2*x*y+z", "x^2", "x"])
    assert mx.text(phi) in ("x*z + x^2*y", "x^2*y + x*z")
    with pytest.raises(Exception, match="no es un gradiente"):
        vectorial_potencial.potencial(["-y", "x"])
    a = vectorial_curvas.circulacion(["2*x*y+z", "x^2", "x"], HELICE)
    b = vectorial_curvas.circulacion_por_potencial(["2*x*y+z", "x^2", "x"], HELICE)
    assert abs(a.numerico - b.numerico) < 1e-10 and abs(a.numerico - 2 * math.pi) < 1e-10


def test_superficie():
    assert abs(_v(vectorial_superficies.flujo(["x", "y", "z"], ESFERA)) - 4 * math.pi) < 1e-12
    assert abs(_v(vectorial_superficies.superficie_escalar("1", ESFERA)) - 4 * math.pi) < 1e-12
    par = {"r": ["u*cos(v)", "u*sin(v)", "u^2"], "limites": [["u", 0, 1], ["v", 0, "2*pi"]]}
    assert abs(_v(vectorial_superficies.superficie_escalar("1", par)) - math.pi / 6 * (5 ** 1.5 - 1)) < 1e-12


def test_teoremas_dos_lados():
    T = vectorial_teoremas.green(["-y", "x"], [["r", 0, 1], ["t", 0, "2*pi"]], "polares", CIRC)
    assert T.coinciden and abs(_v(T.lado_a[1]) - 2 * math.pi) < 1e-12
    tri = [{"r": ["t", "0"], "a": 0, "b": 1}, {"r": ["1-t", "t"], "a": 0, "b": 1},
           {"r": ["0", "1-t"], "a": 0, "b": 1}]
    assert vectorial_teoremas.green(["x*y", "x^2"], [["y", 0, "1-x"], ["x", 0, 1]], borde=tri).coinciden
    hemi = {"r": ["sin(u)*cos(v)", "sin(u)*sin(v)", "cos(u)"],
            "limites": [["u", 0, "pi/2"], ["v", 0, "2*pi"]]}
    assert vectorial_teoremas.stokes(["-y", "x", "z"], hemi, {"r": ["cos(t)", "sin(t)", "0"], "a": 0,
                                              "b": "2*pi"}).coinciden
    lat = {"r": ["cos(v)", "sin(v)", "u"], "limites": [["u", 0, 1], ["v", 0, "2*pi"]],
           "orientacion": -1}
    tapa = {"r": ["u*cos(v)", "u*sin(v)", "1"], "limites": [["u", 0, 1], ["v", 0, "2*pi"]]}
    fondo = {"r": ["u*cos(v)", "u*sin(v)", "0"], "limites": [["u", 0, 1], ["v", 0, "2*pi"]],
             "orientacion": -1}
    T = vectorial_teoremas.gauss(["x^3", "y^3", "z^2"], [["z", 0, 1], ["r", 0, 1], ["t", 0, "2*pi"]],
                 "cilindricas", [lat, tapa, fondo])
    assert T.coinciden and abs(_v(T.lado_a[1]) - 2.5 * math.pi) < 1e-12
    # orientación equivocada en el lateral: se detecta, no se tapa
    lat_mal = dict(lat, orientacion=1)
    T = vectorial_teoremas.gauss(["x^3", "y^3", "z^2"], [["z", 0, 1], ["r", 0, 1], ["t", 0, "2*pi"]],
                 "cilindricas", [lat_mal, tapa, fondo])
    assert T.coinciden is False


def test_calculadora_vectorial():
    import academic_core.domain.circuits.mathlab as ML

    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "green", "campo": ["-y", "x"],
                                              "region": [["r", 0, 1], ["t", 0, "2*pi"]],
                                              "sistema": "polares", "borde": CIRC}))
    assert r.sello.verdict == "verificado" and "coinciden" in r.exacto
    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "potencial",
                                              "campo": ["2*x*y", "x^2"]}))
    assert r.sello.verdict == "verificado" and "x^2*y" in r.exacto
    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "flujo", "campo": ["x", "y", "z"],
                                              "superficie": ESFERA}))
    assert r.sello.verdict == "verificado" and "4*pi" in r.exacto


def test_cuadrica_clasifica():
    import academic_core.domain.circuits.mathlab as ML

    assert vectorial_cuadricas.cuadrica([[1, 0, 0], [0, 1, 0], [0, 0, 1]], c=-1)[
        "tipo"] == "elipsoide"
    assert vectorial_cuadricas.cuadrica([[1, 0, 0], [0, 1, 0], [0, 0, -1]], c=-1)[
        "tipo"].startswith("hiperboloide de una hoja")
    assert vectorial_cuadricas.cuadrica([[1, 0, 0], [0, 1, 0], [0, 0, 0]], [0, 0, -1], 0)[
        "tipo"] == "paraboloide elíptico"
    assert vectorial_cuadricas.cuadrica([[4, 0, 0], [0, 1, 0], [0, 0, 0]])["tipo"] == "una recta"          # 4x² + y² = 0: solo el eje z (antes se esperaba un cilindro)
    assert vectorial_cuadricas.cuadrica([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0], 0)[
        "tipo"] == "un punto"                               # x² + y² + z² = 0: solo el origen (antes se esperaba un cono)
    r = ML.calcular(ML.Peticion(
        "vectorial", {"calculo": "cuadrica",
                      "matriz": [[4, 0, 0], [0, 1, 0], [0, 0, -1]], "c": -1}))
    assert r.sello.verdict == "verificado" and r.exacto["Tipo"] == "hiperboloide de una hoja"


def test_grafica_3d_curva_sobre_la_helice():
    series = vectorial_curvas.grafica_curva(HELICE)
    assert len(series) == 1
    s = series[0]
    assert len(s.xs) == 201 and not s.discontinuities
    for x, y, z in zip(s.xs, s.ys, s.zs):
        assert abs(x * x + y * y - 1) < 1e-9 and 0 <= z <= 2 * math.pi + 1e-9


def test_grafica_3d_curva_plana_va_en_z_cero():
    (s,) = vectorial_curvas.grafica_curva(CIRC)
    assert all(z == 0 for z in s.zs) and len(s.xs) == 201


def test_grafica_3d_curva_con_polo_se_parte():
    (s,) = vectorial_curvas.grafica_curva({"r": ["sqrt(t-1)", "t", "0"], "a": 0, "b": 3})
    assert s.discontinuities, "lo no real tiene que partir la polilínea, no cruzarlo"
    assert any(x != x for x in s.xs)


def test_grafica_3d_superficie_en_la_esfera():
    (m,) = vectorial_curvas.grafica_superficie(ESFERA)
    assert (m.nu, m.nv, len(m.puntos)) == (25, 25, 625)
    assert max(abs(x * x + y * y + z * z - 1) for x, y, z in m.puntos) < 1e-9


def test_grafica_3d_limites_malos_no_dan_nada():
    assert vectorial_curvas.grafica_curva({"r": ["t", "t", "t"], "a": 1, "b": 0}) == []
    assert vectorial_curvas.grafica_superficie({"r": ["u", "v", "0"],
                                  "limites": [["u", 0, 1], ["v", 0, 1]],
                                  "orientacion": 2}) == []


def test_calculadora_vectorial_emite_3d():
    import academic_core.domain.circuits.mathlab as ML

    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "circulacion",
                                              "campo": ["-y", "x", "0"], "curva": HELICE}))
    assert r.grafica is not None and len(r.grafica.series3d) == 1
    assert "tramo 1" in r.grafica.describe()
    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "flujo", "campo": ["x", "y", "z"],
                                              "superficie": ESFERA}))
    assert r.grafica is not None and len(r.grafica.mallas) == 1
    assert "25×25" in r.grafica.describe()
    r = ML.calcular(ML.Peticion("vectorial", {"calculo": "potencial",
                                              "campo": ["2*x*y", "x^2"]}))
    assert r.grafica is None


def test_parametriza_curvas():
    r = vectorial_cuadricas.parametriza({"tipo": "circunferencia", "r": 3})
    assert r["r"][0] == "0+3*cos(t)"
    r = vectorial_cuadricas.parametriza({"tipo": "segmento", "P": [0, 0, 0], "Q": [1, 2, 3]})
    assert r["t"] == ["0", "1"]
    import pytest as _pt
    with _pt.raises(Exception):
        vectorial_cuadricas.parametriza({"tipo": "interseccion"})
