# SPDX-License-Identifier: MIT
"""Ola 53: verificación de la correlación ``LOT``/``DEV`` (§7.5, opcional) contra el spec.

Ya había (ola CI-6) la prueba de la correlación teórica entre dos piezas de un
mismo grupo, ``ρ = lot²/(lot² + dev²)``, con intervalo de Fisher al 99 %. Aquí
lo que faltaba:

- dos **grupos distintos** son independientes (ρ ≈ 0);
- con ley **uniforme**, cada valor queda en ``nominal·(1 ± (lot + dev))`` y la
  diferencia entre dos piezas del mismo grupo en ``nominal·(± 2·dev)`` (el LOT
  se cancela: es lo que hace útil el apareado);
- **metamórfica**: con ``dev = 0`` las piezas de un grupo salen idénticas.

Oráculos: estadísticos (Fisher) y cotas exactas de la ley uniforme. Son
pruebas sobre muestras con semilla fija, no una demostración.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import sim_mc

Z99 = 2.5758


def _r(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sx = math.sqrt(sum((a - mx) ** 2 for a in xs))
    sy = math.sqrt(sum((b - my) ** 2 for b in ys))
    return sxy / (sx * sy)


def test_grupos_distintos_son_independientes():
    vars_ = {"R1": {"tipo": "lotdev", "nominal": 1000, "lot": "0.05", "dev": "0.01",
                    "grupo": "A", "ley": "normal"},
             "R2": {"tipo": "lotdev", "nominal": 1000, "lot": "0.05", "dev": "0.01",
                    "grupo": "B", "ley": "normal"}}
    filas = sim_mc.plan(vars_, 3000, 9)
    r = _r([float(f["R1"]) for f in filas], [float(f["R2"]) for f in filas])
    assert abs(math.atanh(r)) < Z99 / math.sqrt(len(filas) - 3)


@pytest.mark.parametrize("semilla", [1, 2, 3])
def test_uniforme_cotas_exactas_y_el_lot_se_cancela(semilla):
    lot, dev, nom = 0.05, 0.01, 1000
    vars_ = {r: {"tipo": "lotdev", "nominal": nom, "lot": str(lot), "dev": str(dev),
                 "grupo": "A", "ley": "uniforme"} for r in ("R1", "R2", "R3")}
    filas = sim_mc.plan(vars_, 2000, semilla)
    for f in filas:
        for r in vars_:
            assert abs(float(f[r]) / nom - 1) <= lot + dev + 1e-12
        assert abs(float(f["R1"] - f["R2"])) / nom <= 2 * dev + 1e-12
    # y el LOT sí se usa: la dispersión de cada pieza supera con mucho 2·dev
    xs = [float(f["R1"]) / nom - 1 for f in filas]
    assert max(xs) - min(xs) > 4 * dev


def test_sin_dev_las_piezas_del_grupo_son_iguales():
    vars_ = {r: {"tipo": "lotdev", "nominal": 2200, "lot": "0.1", "dev": "0",
                 "grupo": "G", "ley": "normal"} for r in ("R1", "R2")}
    for f in sim_mc.plan(vars_, 200, 4):
        assert f["R1"] == f["R2"]


def test_mezcla_con_variables_independientes():
    vars_ = {"R1": {"tipo": "lotdev", "nominal": 1000, "lot": "0.05", "dev": "0.01",
                    "grupo": "A"},
             "C1": {"tipo": "uniforme", "min": "0.9e-6", "max": "1.1e-6"}}
    filas = sim_mc.plan(vars_, 2000, 5)
    r = _r([float(f["R1"]) for f in filas], [float(f["C1"]) for f in filas])
    assert abs(math.atanh(r)) < Z99 / math.sqrt(len(filas) - 3)
    assert all(0.9e-6 <= float(f["C1"]) <= 1.1e-6 for f in filas)


def test_ley_rara_se_rehusa():
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    vars_ = {"R1": {"tipo": "lotdev", "nominal": 1, "lot": "0.1", "dev": "0.1",
                    "grupo": "A", "ley": "triangular"}}
    with pytest.raises(EntradaInvalida, match="LOT/DEV"):
        sim_mc.plan(vars_, 3, 1)
