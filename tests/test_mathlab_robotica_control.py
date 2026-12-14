# SPDX-License-Identifier: MIT
"""Pruebas unitarias para Cinemática SE(2), PID Discreto y Filtro de Kalman 1D (§17)."""

import math
import pytest
from academic_core.domain.circuits.mathlab import control_pid
from academic_core.domain.circuits.mathlab import filtro_kalman
from academic_core.domain.circuits.mathlab import robotica_cinematica
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import C


def test_cinematica_diferencial_rectilinea():
    # 5 pasos a v=1 m/s en línea recta
    cmds = [{"v": 1.0, "omega": 0.0, "dt": 1.0} for _ in range(5)]
    res = robotica_cinematica.cinematica_diferencial(cmds)
    assert res.sello.verdict == V.VERIFIED
    assert abs(res.pose_final.x - 5.0) < 1e-9
    assert abs(res.pose_final.y - 0.0) < 1e-9
    assert abs(res.pose_final.theta - 0.0) < 1e-9
    assert abs(res.distancia_lineal_total - 5.0) < 1e-9


def test_cinematica_diferencial_arco_circular():
    # Cuarto de circunferencia: v=1, omega=1, dt=pi/2 -> radio R=1
    dt_cuarto = math.pi / 2.0
    cmds = [{"v": 1.0, "omega": 1.0, "dt": dt_cuarto}]
    res = robotica_cinematica.cinematica_diferencial(cmds)
    assert res.sello.verdict == V.VERIFIED
    # x = 1*sin(pi/2) = 1, y = 1*(1 - cos(pi/2)) = 1, theta = pi/2
    assert abs(res.pose_final.x - 1.0) < 1e-7
    assert abs(res.pose_final.y - 1.0) < 1e-7
    assert abs(res.pose_final.theta - (math.pi / 2.0)) < 1e-7


def test_pid_discreto_proporcional_y_tustin():
    # Solo proporcional
    res_p = control_pid.pid_discreto(error_historial=[5.0], kp=2.0, ki=0.0, kd=0.0)
    assert res_p.sello.verdict == V.VERIFIED
    assert abs(res_p.u - 10.0) < 1e-9

    # Integral creciente
    res_pi = control_pid.pid_discreto(error_historial=[1.0, 1.0, 1.0, 1.0], kp=1.0, ki=2.0, kd=0.0, ts=0.1, metodo="tustin")
    assert res_pi.integral > 0.0
    assert res_pi.sello.verdict == V.VERIFIED


def test_pid_discreto_saturacion():
    res_sat = control_pid.pid_discreto(error_historial=[10.0], kp=5.0, ki=0.0, kd=0.0, u_max=12.0)
    assert res_sat.saturado
    assert abs(res_sat.u - 12.0) < 1e-9


def test_kalman_1d_convergencia():
    # Serie de medidas ruidosas alrededor de 10.0
    medidas = [10.2, 9.8, 10.1, 9.9, 10.0, 10.3, 9.7, 10.1]
    res = filtro_kalman.kalman_1d(medidas, q=1e-3, r=1e-1, x0=0.0, p0=5.0)
    assert res.sello.verdict == V.VERIFIED

    # La covarianza final debe haber decrecido significativamente respecto a P0=5.0
    assert res.covarianza_final < 1.0
    # El estado estimado debe haberse acercado a 10.0 desde 0.0
    assert abs(res.valor_final - 10.0) < 1.0

    # P_estacionario de Riccati debe ser estrictamente positivo
    assert res.p_estacionario_riccati > 0.0


def test_calculadora_robotica_dispatch():
    res_cin = C.calcular(C.Peticion(operacion="cinematica", entrada={
        "comandos": [{"v": 2.0, "omega": 0.0, "dt": 1.0}]
    }))
    assert res_cin.sello.verdict == V.VERIFIED
    assert "Cinemática SE(2)" in res_cin.exacto

    res_pid = C.calcular(C.Peticion(operacion="pid", entrada={
        "error": [1.0, 0.5], "kp": 2.0, "ki": 0.1, "kd": 0.01
    }))
    assert res_pid.sello.verdict == V.VERIFIED

    res_kal = C.calcular(C.Peticion(operacion="kalman", entrada={
        "medidas": [5.1, 4.9, 5.0], "q": 0.01, "r": 0.1
    }))
    assert res_kal.sello.verdict == V.VERIFIED
    assert "Filtro de Kalman 1D" in res_kal.exacto
