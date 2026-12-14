# SPDX-License-Identifier: MIT
"""Colas exponenciales exactas en la convolución de ML-14 (§4.15).

La cola de una convolución con señales causales exponenciales se integra
simbólicamente desde el último punto de ruptura hasta t; el campo ``ym`` guarda
la función exacta E(t), ``ya`` su valor en el arranque y ``yb`` el límite
analítico t→∞. Se comprueban con oráculos independientes: la forma cerrada
(e^{−bt}−e^{−at})/(a−b), la identidad ∫y = ∫x·∫h y la cuadratura de la
evaluadora numérica. Las colas no integrables o indecidibles quedan como
«solo numérico» y fallan cerrado.
"""

from __future__ import annotations

import importlib
import math
from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import senales_biblioteca
from academic_core.domain.circuits.mathlab import senales_convolucion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

mx = importlib.import_module("academic_core.domain.circuits.mathlab.mvexpr")


def pedir(entrada):
    r = ML.calcular(ML.Peticion("senales", entrada))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    return r


def _valor(expr, t):
    """Valor numérico de un mx.Expr exacto en el instante t."""
    return complex(mx.evaluate(expr, {"t": t})).real


def _cola(r):
    tramos = [t for t in r["tramos"] if t["b"] is None]
    assert len(tramos) == 1
    return tramos[0]


# ---------------------------------------------------------------------------
# forma cerrada y casos con nombre
# ---------------------------------------------------------------------------

def test_dos_exponenciales_tasas_distintas_forma_cerrada():
    # x = e^{−t}u(t), h = e^{−t/2}u(t): y = (e^{−t/2} − e^{−t})/(1 − 1/2)
    r = senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)])
    assert r["verificado"] is True
    assert r["integral"] == Fraction(2)
    cola = _cola(r)
    for t in (0.0, 0.5, 1.0, 2.5):
        esperado = (math.exp(-t / 2) - math.exp(-t)) / (1 - Fraction(1, 2))
        assert _valor(cola["ym"], t) == pytest.approx(float(esperado), rel=1e-9)


def test_tasas_iguales_da_t_por_exponencial():
    # e^{−t}u ∗ e^{−t}u = t·e^{−t}u, ∫ = 1
    r = senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 1, 1)])
    assert r["verificado"] is True
    assert r["integral"] == Fraction(1)
    cola = _cola(r)
    for t in (0.25, 1.0, 3.0):
        assert _valor(cola["ym"], t) == pytest.approx(t * math.exp(-t), rel=1e-9)


def test_constante_por_exponencial_cola_exacta():
    # Π[0,1] ∗ e^{−t/2}u: y(t) = 2(e^{−t/2+1/2} − e^{−t/2}) para t ≥ 1
    r = senales_convolucion.convolucion([senales_biblioteca.rect(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)])
    assert r["verificado"] is True
    assert r["integral"] == Fraction(2)
    cola = _cola(r)
    for t in (1.0, 1.5, 4.0):
        esperado = 2 * (math.exp(-t / 2 + 0.5) - math.exp(-t / 2))
        assert _valor(cola["ym"], t) == pytest.approx(esperado, rel=1e-9)


def test_amplitudes_respetan_identidad_integral():
    # ∫x = 2·1 = 2, ∫h = 3·(1/2) = 3/2 ⇒ ∫y = 3;
    # y(τ) = 2·3·(e^{−2τ} − e^{−τ})/(1 − 2) = 6(e^{−τ} − e^{−2τ})
    r = senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 2)], [senales_biblioteca.exp_causal(0, "1/2", 3)])
    assert r["integral"] == Fraction(3)
    assert r["verificado"] is True
    cola = _cola(r)
    for t in (0.0, 0.4, 1.0):
        esperado = 6 * (math.exp(-t) - math.exp(-2 * t))
        assert _valor(cola["ym"], t) == pytest.approx(esperado, rel=1e-9)


def test_arranques_distintos_respetan_la_forma_cerrada():
    # x arranca en 0, h en 1: τ = t − 1 y y = 2(e^{−τ/2} − e^{−τ})
    r = senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(1, 2, 1)])
    assert r["verificado"] is True
    cola = _cola(r)
    for t in (1.0, 2.0, 4.0):
        tau = t - 1.0
        esperado = 2 * (math.exp(-tau / 2) - math.exp(-tau))
        assert _valor(cola["ym"], t) == pytest.approx(esperado, rel=1e-9)


def test_cuadratura_independiente_de_la_cola():
    x, h = [senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)]
    cola = _cola(senales_convolucion.convolucion(x, h))
    for t in (0.7, 1.3, 2.2, 5.0):
        num = senales_convolucion._eval_conv_general(x, h, t)
        ex = _valor(cola["ym"], t)
        assert ex == pytest.approx(num, rel=1e-6, abs=1e-10)


def test_limite_analitico_de_la_cola_es_cero():
    cola = _cola(senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)]))
    assert cola["limite"] == "0"
    assert complex(mx.evaluate(cola["yb"], {})).real == pytest.approx(0.0, abs=1e-12)
    # la convolución arranca en 0: ya = E(0) = 0
    assert complex(mx.evaluate(cola["ya"], {})).real == pytest.approx(0.0, abs=1e-12)


def test_campos_de_la_cola_guardan_expresiones_exactas():
    cola = _cola(senales_convolucion.convolucion([senales_biblioteca.rect(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)]))
    for clave in ("ya", "yb", "ym"):
        assert isinstance(cola[clave], mx.Expr)
        assert cola[clave] is not None


# ---------------------------------------------------------------------------
# traza, calculadora y regresiones
# ---------------------------------------------------------------------------

def test_traza_nombra_la_integracion_de_la_cola():
    tr = Trace()
    senales_convolucion.convolucion([senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)], tr)
    pasos = [p for p in tr.steps if p.rule == "sen.conv_cola_exacta"]
    assert len(pasos) == 1
    assert "cola" in pasos[0].label and "límite" in pasos[0].label
    assert pasos[0].why


def test_soporte_finito_permanece_inalterado():
    r = senales_convolucion.convolucion([senales_biblioteca.rect(-1, 1, 1)], [senales_biblioteca.rect(-1, 1, 1)])
    assert r["rupturas"] == [Fraction(-2), Fraction(0), Fraction(2)]
    assert r["integral"] == Fraction(4)
    assert [t["expr"] for t in r["tramos"]] == ["2 + t", "2 − t"]
    # la rama de soporte finito conserva sus valores exactos en ya/yb/ym
    assert [(t["ya"], t["ym"], t["yb"]) for t in r["tramos"]] == [
        (Fraction(0), Fraction(1), Fraction(2)),
        (Fraction(2), Fraction(1), Fraction(0))]


def test_triangulo_por_exponencial_ya_no_degrada():
    # antes el factor 0·((t−u)−o) bloqueaba el integrador: Λ ∗ e^{−t} era numérico
    r = senales_convolucion.convolucion(senales_biblioteca.tri(0, 1, 1), [senales_biblioteca.exp_causal(0, 1, 1)])
    assert r["verificado"] is True
    assert all(t["exacto"] for t in r["tramos"])
    assert isinstance(_cola(r)["ym"], mx.Expr)


def test_calculadora_certifica_la_cola_exponencial():
    r = pedir({"calculo": "convolucion",
               "x": {"exps": [{"t0": 0, "T": 1, "A": 1}]},
               "h": {"exps": [{"t0": 0, "T": 2, "A": 1}]}})
    assert r.sello.verdict == V.VERIFIED
    assert "∫y" in str(r.exacto)


def test_calculadora_certifica_cola_con_soporte_finito():
    r = pedir({"calculo": "convolucion",
               "x": {"trozos": [[0, 1, 1]]},
               "h": {"exps": [{"t0": 0, "T": 2, "A": 1}]}})
    assert r.sello.verdict == V.VERIFIED
    assert "∫y" in str(r.exacto)


# ---------------------------------------------------------------------------
# falla cerrada: lo que no se puede probar no se certifica
# ---------------------------------------------------------------------------

def test_cola_causal_no_integrable_ya_se_resuelve():
    """Antes se rechazaba (2026-11-19). Desde el 2026-12-07 dos señales causales se
    convolucionan aunque y no sea integrable: e^t·u(t) ∗ rect[0,1] da e^t − 1 en
    [0,1] y e^t − e^(t−1) después (oráculo: la integral elemental a mano), con
    ∫y declarada divergente (None), nunca inventada."""
    creciente = senales_biblioteca.Segmento(Fraction(0), None, Fraction(1), Fraction(0), Fraction(1))
    r = senales_convolucion.convolucion([creciente], [senales_biblioteca.rect(0, 1, 1)])
    assert r["integral"] is None
    oraculo = lambda t: math.exp(t) - 1 if t <= 1 else math.exp(t) - math.exp(t - 1)
    for t in (0.2, 0.9, 1.5, 3.0):
        tramo = next(x for x in r["tramos"]
                     if x["a"] <= t and (x["b"] is None or t <= x["b"]))
        assert abs(mx.valor_real(mx.parse(tramo["expr"]), {"t": t}) - oraculo(t)) <= 1e-12


def test_senal_desde_menos_infinito_falla_cerrado():
    """Regresión: un trozo con inicio en −∞ reventaba con TypeError."""
    anti = senales_biblioteca.Segmento(None, Fraction(0), Fraction(1), Fraction(0), Fraction(-1))
    with pytest.raises(UnsupportedError, match="−∞"):
        senales_convolucion.convolucion([anti], [senales_biblioteca.rect(0, 1, 1)])


def test_cola_indecidida_permanece_numerica(monkeypatch):
    # simulamos un integrador que no decide: el motor debe degradar a numérico,
    # avisar explícitamente y no dejar campos exactos en la cola
    from academic_core.domain.circuits.mathlab import senales_convolucion as _SC
    monkeypatch.setattr(_SC, "_conv_exacta", lambda *a, **k: None)
    tr = Trace()
    r = senales_convolucion.convolucion([senales_biblioteca.rect(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)], tr)
    assert r["verificado"] is False
    cola = _cola(r)
    assert cola["ya"] is None and cola["yb"] is None and cola["ym"] is None
    avisos = [p for p in tr.steps if p.rule == "sen.conv_cola_numerica"]
    assert len(avisos) == 1 and "numérico" in avisos[0].label


def test_calculadora_no_certifica_cola_indecidida(monkeypatch):
    from academic_core.domain.circuits.mathlab import senales_convolucion as _SC
    monkeypatch.setattr(_SC, "_conv_exacta", lambda *a, **k: None)
    r = pedir({"calculo": "convolucion",
               "x": {"trozos": [[0, 1, 1]]},
               "h": {"exps": [{"t0": 0, "T": 2, "A": 1}]}})
    assert r.sello.verdict == V.NUMERIC_ONLY


def test_oraculo_de_forma_cerrada_detecta_discrepancia():
    # si la expresión de la cola no coincide con la forma cerrada, el motor
    # lanza DISCREPANT: la tolerancia nunca se ensancha para ocultar un error
    with pytest.raises(Exception, match="DISCREPANT"):
        senales_convolucion._verifica_forma_cerrada_cola(
            mx.parse("0"), mx,
            [senales_biblioteca.exp_causal(0, 1, 1)], [senales_biblioteca.exp_causal(0, 2, 1)],
            Fraction(0), Fraction(1))
