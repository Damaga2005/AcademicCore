# SPDX-License-Identifier: MIT
"""Pruebas unitarias para Deep Learning Matemático Avanzado (§17): Autograd DAG, VAE, GAN, Multi-Head Attention."""

import math
import pytest
from academic_core.domain.circuits.mathlab import grafo_computacion
from academic_core.domain.circuits.mathlab import modelos_generativos
from academic_core.domain.circuits.mathlab import redes_neuronales
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import C


def test_grafo_computacion_autograd():
    # f(x, y) = x^2 * y + sin(x)
    nodos = [
        {"id": "x", "op": "input"},
        {"id": "y", "op": "input"},
        {"id": "x2", "op": "sqr", "arg": "x"},
        {"id": "p", "op": "mul", "args": ["x2", "y"]},
        {"id": "s", "op": "sin", "arg": "x"},
        {"id": "out", "op": "add", "args": ["p", "s"]},
    ]
    vals = {"x": 2.0, "y": 3.0}
    res = grafo_computacion.grafo_computacion(nodos, vals, salida_id="out")

    # Forward: 2^2 * 3 + sin(2) = 12 + sin(2)
    esperado_out = 12.0 + math.sin(2.0)
    assert abs(res.salida_valor - esperado_out) < 1e-9

    # Backward:
    # df/dx = 2*x*y + cos(x) = 12 + cos(2)
    df_dx_esperado = 12.0 + math.cos(2.0)
    # df/dy = x^2 = 4.0
    df_dy_esperado = 4.0

    assert abs(res.gradientes["x"] - df_dx_esperado) < 1e-7
    assert abs(res.gradientes["y"] - df_dy_esperado) < 1e-7

    # Sello debe estar VERIFIED tras comprobar diferencias finitas centrales
    assert res.sello.verdict == V.VERIFIED


def test_vae_perdida_y_propiedades():
    # Caso ideal: mu=0, logvar=0 -> KL=0
    res_cero = modelos_generativos.vae_perdida(mu=[0.0, 0.0], logvar=[0.0, 0.0], x=[1.0, 2.0], x_recuperado=[1.0, 2.0])
    assert abs(res_cero.kl_divergencia) < 1e-9
    assert abs(res_cero.reconstruccion_mse) < 1e-9
    assert abs(res_cero.perdida_total) < 1e-9
    assert res_cero.sello.verdict == V.VERIFIED

    # Caso con divergencia: mu != 0
    res = modelos_generativos.vae_perdida(mu=[1.0, -0.5], logvar=[0.2, -0.3], x=[1.0, 2.0], x_recuperado=[0.8, 2.1])
    assert res.kl_divergencia > 0.0
    assert res.reconstruccion_mse > 0.0
    assert res.sello.verdict == V.VERIFIED


def test_gan_perdida():
    d_real = [0.9, 0.85, 0.95]
    d_fake = [0.1, 0.15, 0.05]
    res = modelos_generativos.gan_perdida(d_real=d_real, d_fake=d_fake)
    assert res.loss_discriminador > 0.0
    assert res.loss_generador > 0.0
    assert res.sello.verdict == V.VERIFIED


def test_multi_head_attention():
    # 2 tokens con dimensión d_k = 4
    q = [
        [1.0, 0.0, 1.0, 0.0],
        [0.0, 1.0, 0.0, 1.0],
    ]
    k = [
        [1.0, 0.0, 1.0, 0.0],
        [0.0, 1.0, 0.0, 1.0],
    ]
    # Valores con d_v = 3
    v = [
        [1.0, 2.0, 3.0],
        [4.0, 5.0, 6.0],
    ]
    res = redes_neuronales.multi_head_attention(q, k, v)
    assert res.sello.verdict == V.VERIFIED

    # Verificar suma de filas unitarias
    for fila in res.pesos_atencion:
        assert abs(sum(fila) - 1.0) < 1e-7
        for w in fila:
            assert 0.0 <= w <= 1.0

    # Token 1 está más alineado con k1 que con k2 -> w_11 > w_12
    assert res.pesos_atencion[0][0] > res.pesos_atencion[0][1]


def test_multi_head_attention_causal_mask():
    q = [[1.0, 0.0], [0.0, 1.0]]
    k = [[1.0, 0.0], [0.0, 1.0]]
    v = [[1.0, 2.0], [3.0, 4.0]]
    # Máscara causal: la posición (0, 1) debe tener peso 0
    mascara = [
        [0.0, -1e9],
        [0.0, 0.0],
    ]
    res = redes_neuronales.multi_head_attention(q, k, v, mascara=mascara)
    assert abs(res.pesos_atencion[0][1]) < 1e-6
    assert abs(res.pesos_atencion[0][0] - 1.0) < 1e-6


def test_calculadora_aprende_dispatch():
    # VAE dispatch
    res_vae = C.calcular(C.Peticion(operacion="vae", entrada={
        "mu": [0.0, 0.0], "logvar": [0.0, 0.0], "x": [1.0, 2.0], "x_rec": [1.0, 2.0]
    }))
    assert res_vae.sello.verdict == V.VERIFIED

    # Atencion dispatch
    res_att = C.calcular(C.Peticion(operacion="atencion", entrada={
        "q": [[1.0, 0.0]], "k": [[1.0, 0.0]], "v": [[5.0, 6.0]]
    }))
    assert res_att.sello.verdict == V.VERIFIED
    assert "Pesos de Atención" in res_att.exacto
