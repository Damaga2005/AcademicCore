# SPDX-License-Identifier: MIT
"""Catalogo de vidrios SCHOTT (datos_vidrios) validado a traves del motor.

La op dispersion_vidrio_catalogo resuelve; el test transcribe ids de
catalogo y compara n/nd/Vd contra los valores de catalogo de la misma
fuente (refractiveindex.info specs/SCHOTT-optical = catalogo Zemax de
SCHOTT 2017-01-20b): es un control de transcripcion (nd a 5 decimales y
Vd a 2 en la fuente; de ahi las tolerancias 1e-5 y 0.02), no una
medicion independiente. Se declara asi.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.mathlab.verify import VERIFIED
from academic_core.domain.circuits.physics import datos_vidrios as dv
from academic_core.domain.circuits.physics.calculadoras import calcular


def _calc(op, entrada):
    return calcular({"operacion": op, "entrada": entrada})


def test_dataset_integridad_con_fuente():
    assert dv.PROCEDENCIA_TABLA["url"].startswith("https://refractiveindex.info/")
    assert dv.PROCEDENCIA_TABLA["excluido_declarado"].startswith("LF7")
    assert len(dv.VIDRIOS) == 156
    assert "LF7" not in dv.VIDRIOS
    for pid, e in dv.VIDRIOS.items():
        for k in ("B1", "C1", "B2", "C2", "B3", "C3", "lambda_min_um",
                  "lambda_max_um", "nd_fuente", "Vd_fuente"):
            assert e[k] is not None and math.isfinite(e[k]), (pid, k)
        # codigo de vidrio: la fuente lo omite en 2 YAML (P-SF68 y LASF35,
        # ambos standard); ahi el codigo es None y la op lo devuelve tal cual.
        assert e["codigo"] is None or math.isfinite(e["codigo"]), pid
        assert e["lambda_min_um"] < e["lambda_max_um"]
        # Las lineas F/d/C de Abbe caen dentro del rango declarado de todos.
        assert e["lambda_min_um"] <= 0.48613 and e["lambda_max_um"] >= 0.65627


def test_todos_reproducen_nd_vd_de_catalogo():
    for pid, e in dv.VIDRIOS.items():
        r = _calc("dispersion_vidrio_catalogo",
                  {"vidrio": pid, "longitud_onda_um": 0.58756})
        assert r.ok, pid
        assert r.sello.verdict == VERIFIED, pid
        assert r.valores["indice_n"] == pytest.approx(e["nd_fuente"], abs=1e-5)
        assert r.valores["nd_calculado"] == pytest.approx(e["nd_fuente"], abs=1e-5)
        assert r.valores["Vd_calculado"] == pytest.approx(e["Vd_fuente"], abs=0.02)


def test_spot_nbBK7_sf10_y_suma_sellmeier_a_mano():
    r = _calc("dispersion_vidrio_catalogo",
              {"vidrio": "N-BK7", "longitud_onda_um": 0.58756})
    assert r.ok
    assert r.valores["indice_n"] == pytest.approx(1.5168, abs=1e-5)
    assert r.valores["Vd_calculado"] == pytest.approx(64.17, abs=0.02)
    r2 = _calc("dispersion_vidrio_catalogo",
               {"vidrio": "N-SF10", "longitud_onda_um": 0.58756})
    assert r2.valores["indice_n"] == pytest.approx(1.72828, abs=1e-5)
    assert r2.valores["Vd_calculado"] == pytest.approx(28.53, abs=0.02)
    # Segundo camino aritmetico: suma de Sellmeier a mano desde los
    # coeficientes transcritos en la linea F (consistencia, no oraculo).
    e = dv.VIDRIOS["N-BK7"]
    l2 = 0.48613 ** 2
    nF_mano = math.sqrt(1.0 + e["B1"] * l2 / (l2 - e["C1"])
                        + e["B2"] * l2 / (l2 - e["C2"])
                        + e["B3"] * l2 / (l2 - e["C3"]))
    assert nF_mano == pytest.approx(dv.indice_n("N-BK7", 0.48613), rel=1e-12)


def test_fuera_de_rango_y_desconocido_fallan_cerrado():
    with pytest.raises(Exception):
        _calc("dispersion_vidrio_catalogo",
              {"vidrio": "NOEXISTE", "longitud_onda_um": 0.58756})
    with pytest.raises(Exception):
        _calc("dispersion_vidrio_catalogo",
              {"vidrio": "N-BK7", "longitud_onda_um": 0.2})
    with pytest.raises(Exception):
        _calc("dispersion_vidrio_catalogo",
              {"vidrio": "N-BK7", "longitud_onda_um": 3.0})
    with pytest.raises(Exception):
        _calc("dispersion_vidrio_catalogo",
              {"vidrio": "N-BK7", "longitud_onda_um": -1.0})
    with pytest.raises(Exception):
        _calc("dispersion_vidrio_catalogo", {"longitud_onda_um": 0.5})


def test_alimenta_aberracion_cromatica():
    # Transcripcion de la entrada: indices F/C del vidrio de catalogo a
    # traves del motor de dispersion; el motor cromatico resuelve solo.
    nf = _calc("dispersion_vidrio_catalogo",
               {"vidrio": "N-BK7", "longitud_onda_um": 0.48613}).valores["indice_n"]
    nc = _calc("dispersion_vidrio_catalogo",
               {"vidrio": "N-BK7", "longitud_onda_um": 0.65627}).valores["indice_n"]
    radio = 0.1
    r = _calc("aberracion_cromatica_lente",
              {"indice_azul": nf, "indice_rojo": nc,
               "radio_curvatura_m": radio, "altura_rayo_m": 0.02})
    assert r.ok
    assert r.valores["delta_focal_m"] == pytest.approx(
        radio / (nc - 1.0) - radio / (nf - 1.0), rel=1e-9)
