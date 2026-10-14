# SPDX-License-Identifier: MIT
"""Pruebas unitarias para Optimización de Redes y Gestión de Proyectos (CPM, PERT, EVM)."""

import pytest
from academic_core.domain.engineering.mathlab import redes_gestion as RG
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.calculators import C
from academic_core.errors import ValidationError


def test_cpm_red_estandar():
    actividades = [
        {"id": "A", "duracion": 3, "precedencias": []},
        {"id": "B", "duracion": 4, "precedencias": ["A"]},
        {"id": "C", "duracion": 2, "precedencias": ["A"]},
        {"id": "D", "duracion": 5, "precedencias": ["B"]},
        {"id": "E", "duracion": 1, "precedencias": ["C"]},
        {"id": "F", "duracion": 2, "precedencias": ["D", "E"]},
    ]
    res = RG.cpm(actividades)
    assert res.sello.verdict == V.VERIFIED
    assert abs(res.duracion_proyecto - 14.0) < 1e-9

    # Camino crítico debe ser A -> B -> D -> F
    assert len(res.caminos_criticos) == 1
    assert res.caminos_criticos[0] == ["A", "B", "D", "F"]

    # Actividad C tiene holgura total positiva: LF=11, EF=5 -> HT=6
    act_c = res.actividades["C"]
    assert act_c.holgura_total > 0
    assert not act_c.critica

    # Actividad B es crítica
    act_b = res.actividades["B"]
    assert act_b.critica
    assert act_b.holgura_total == 0.0


def test_cpm_deteccion_ciclos():
    grafo_ciclico = [
        {"id": "A", "duracion": 2, "precedencias": ["C"]},
        {"id": "B", "duracion": 3, "precedencias": ["A"]},
        {"id": "C", "duracion": 4, "precedencias": ["B"]},
    ]
    with pytest.raises(ValidationError) as exc:
        RG.cpm(grafo_ciclico)
    assert "CICLO" in str(exc.value)


def test_pert_calculos_y_probabilidad():
    actividades = [
        {"id": "A", "a": 1, "m": 2, "b": 3, "precedencias": []},         # te = 2, var = (2/6)^2 = 1/9
        {"id": "B", "a": 2, "m": 4, "b": 6, "precedencias": ["A"]},     # te = 4, var = (4/6)^2 = 4/9
        {"id": "C", "a": 3, "m": 6, "b": 9, "precedencias": ["B"]},     # te = 6, var = (6/6)^2 = 1
    ]
    # Camino crítico único A -> B -> C: Te = 2 + 4 + 6 = 12
    # Varianza CP = 1/9 + 4/9 + 1 = 14/9 ~ 1.5556, sigma = sqrt(14)/3 ~ 1.2472
    res = RG.pert(actividades, plazo_objetivo=13.0)
    assert res.sello.verdict == V.VERIFIED
    assert abs(res.duracion_esperada - 12.0) < 1e-9
    assert abs(res.varianza_critica - (14.0 / 9.0)) < 1e-7

    # Si Td = 13 > 12, Z > 0 y probabilidad > 50%
    assert res.z_score is not None
    assert res.z_score > 0
    assert res.probabilidad_exito is not None
    assert 0.70 < res.probabilidad_exito < 0.90


def test_evm_metricas_y_diagnosticos():
    # PV=100, EV=90, AC=120, BAC=200
    res = RG.evm(pv=100.0, ev=90.0, ac=120.0, bac=200.0)
    assert res.sello.verdict == V.VERIFIED
    assert abs(res.cv - (-30.0)) < 1e-9
    assert abs(res.sv - (-10.0)) < 1e-9
    assert abs(res.cpi - 0.75) < 1e-9
    assert abs(res.spi - 0.90) < 1e-9
    assert abs(res.eac - (200.0 / 0.75)) < 1e-7
    assert "Sobrecoste" in res.diagnostico_coste
    assert "Retrasado" in res.diagnostico_plazo


def test_calculadora_redes_dispatch():
    actividades = [
        {"id": "A", "duracion": 2, "precedencias": []},
        {"id": "B", "duracion": 3, "precedencias": ["A"]},
    ]
    res_cpm = C.calcular(C.Peticion(operacion="cpm", entrada={"actividades": actividades}))
    assert res_cpm.sello.verdict == V.VERIFIED
    assert "Duración" in res_cpm.exacto

    res_evm = C.calcular(C.Peticion(operacion="evm", entrada={"pv": 100, "ev": 100, "ac": 100}))
    assert res_evm.sello.verdict == V.VERIFIED
    assert "CPI = 1.0000" in res_evm.exacto
