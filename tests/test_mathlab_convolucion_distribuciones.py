# SPDX-License-Identifier: MIT
"""Convolución de distribuciones con soporte compacto (ML-12, §5.1).

Cubre las identidades con δ⁽ⁿ⁾, el caso ordinario a trozos (rect ∗ rect =
triángulo), la additividad del soporte, un oráculo de cuadratura independiente
y los rechazos cerrados. Los casos de calculadora comprueban el contrato §5.9.
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import distribuciones_base
from academic_core.domain.circuits.mathlab import distribuciones_convolucion
from academic_core.domain.circuits.mathlab import distribuciones_derivada_integral
from academic_core.domain.circuits.mathlab import distribuciones_lectura
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError


def _rect(a=0, b=1):
    """Pulso rectangular de altura 1 en (a, b), como distribución."""
    return distribuciones_lectura.leer(f"u(t-{a})-u(t-{b})")


def _valor(dist: distribuciones_base.Distribucion, t: float, var="t") -> float:
    """Valor de la parte ordinaria en t (0 en los puntos de ruptura y fuera)."""
    e = dist.ordinaria(t)
    if e is None or distribuciones_base._es_cero(e):
        return 0.0
    v = mx.valor_real(e, {var: t})
    return float(v) if v is not None else 0.0


def _soporte(dist: distribuciones_base.Distribucion):
    """Extremos (min, max) de los tramos no nulos; supone soporte finito."""
    xs = []
    for tr in dist.tramos:
        if distribuciones_base._es_cero(tr.expr):
            continue
        assert tr.desde is not None and tr.hasta is not None
        xs += [tr.desde.x, tr.hasta.x]
    return (min(xs), max(xs)) if xs else None


def _cuadratura(f, a: float, b: float, n=50000) -> float:
    """Oráculo independiente: punto medio sobre una malla fina."""
    h = (b - a) / n
    return h * sum(f(a + (k + 0.5) * h) for k in range(n))


# ---------------------------------------------------------------------------
# identidades con deltas y sus derivadas
# ---------------------------------------------------------------------------


def test_f_por_delta_desplaza_la_funcion():
    f = mx.parse("t^2")
    A = distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(None, None, f),), ())
    r = distribuciones_convolucion.convolucion_distribuciones(A, distribuciones_lectura.leer("delta(t-2)"))
    assert abs(_valor(r, 4.0) - 4.0) < 1e-12      # (4−2)²
    assert abs(_valor(r, 3.0) - 1.0) < 1e-12      # (3−2)²
    # la firma histórica devuelve una sola expresión
    e = distribuciones_convolucion.convolucion_con_impulsos(f, distribuciones_lectura.leer("delta(t-2)"))
    assert abs(float(mx.valor_real(e, {"t": 3.0})) - 1.0) < 1e-12


def test_f_por_delta_prima_da_la_derivada_desplazada():
    e = distribuciones_convolucion.convolucion_con_impulsos(mx.parse("t^3"), distribuciones_lectura.leer("delta'(t-1)"))
    assert mx.text(e) == "3*(t - 1)^2"
    r = distribuciones_convolucion.convolucion_distribuciones(
        distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(None, None, mx.parse("t^3")),), ()),
        distribuciones_lectura.leer("delta'(t-1)"))
    assert abs(_valor(r, 3.0) - 12.0) < 1e-12      # 3·(3−1)²


def test_delta_por_delta_es_delta_en_la_suma_de_posiciones():
    assert distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("delta(t)"), distribuciones_lectura.leer("delta(t)")).texto() == "δ(t)"
    r = distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("delta(t-1)"), distribuciones_lectura.leer("2*delta(t+2)"))
    assert r.texto() == "2·δ(t + 1)"
    assert len(r.impulsos) == 1
    assert r.impulsos[0].posicion.x == -1 and r.impulsos[0].orden == 0
    assert abs(float(mx.valor_real(r.impulsos[0].area, {})) - 2.0) < 1e-12


def test_derivadas_de_delta_se_suman_en_el_orden():
    r = distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("delta'(t-1)"), distribuciones_lectura.leer("delta'(t-2)"))
    assert len(r.impulsos) == 1
    assert r.impulsos[0].orden == 2 and r.impulsos[0].posicion.x == 3
    # (f∗g)′ = f′∗g con dos pulsos: la derivada del rectángulo tiene deltas
    rect = _rect()
    derivada = distribuciones_derivada_integral.derivada(rect)
    r2 = distribuciones_convolucion.convolucion_distribuciones(derivada, rect)
    assert len(r2.impulsos) == 0
    for t, esperado in ((0.25, 1.0), (0.75, 1.0), (1.25, -1.0), (1.75, -1.0)):
        assert abs(_valor(r2, t) - esperado) < 1e-12


# ---------------------------------------------------------------------------
# parte ordinaria: triángulo, soporte y verificaciones
# ---------------------------------------------------------------------------


def test_rect_por_rect_da_el_triangulo_calculado_a_mano():
    r = distribuciones_convolucion.convolucion_distribuciones(_rect(), _rect())
    # rect[0,1]∗rect[0,1] = t en (0,1), 2−t en (1,2), 0 fuera
    for t, esperado in ((0.25, 0.25), (0.5, 0.5), (0.75, 0.75), (0.99, 0.99),
                        (1.01, 0.99), (1.25, 0.75), (1.5, 0.5), (1.75, 0.25),
                        (-0.5, 0.0), (2.5, 0.0)):
        assert abs(_valor(r, t) - esperado) < 1e-9, (t, _valor(r, t), esperado)
    assert _soporte(r) == (0.0, 2.0)


def test_longitud_del_soporte_es_aditiva():
    a, b = _rect(0, 2), _rect(3, 4)            # anchuras 2 y 1
    r = distribuciones_convolucion.convolucion_distribuciones(a, b)
    assert _soporte(r) == (3.0, 6.0)
    cargo = distribuciones_convolucion.convolucion_distribuciones(_rect(0, 1), distribuciones_lectura.leer("delta(t-5)"))
    assert _soporte(cargo) == (5.0, 6.0)


def test_identidad_de_la_derivada_frente_a_derivar_los_factores():
    rect = _rect()
    fg = distribuciones_convolucion.convolucion_distribuciones(rect, rect)
    d_fg = distribuciones_derivada_integral.derivada(fg)
    df_g = distribuciones_convolucion.convolucion_distribuciones(distribuciones_derivada_integral.derivada(rect), rect)
    f_dg = distribuciones_convolucion.convolucion_distribuciones(rect, distribuciones_derivada_integral.derivada(rect))
    for t in (0.25, 0.5, 0.75, 1.25, 1.5, 1.75):
        esperado = 1.0 if t < 1 else -1.0
        assert abs(_valor(d_fg, t) - esperado) < 1e-12
        assert abs(_valor(df_g, t) - esperado) < 1e-12
        assert abs(_valor(f_dg, t) - esperado) < 1e-12


def test_cuadratura_numerica_como_oraculo_secundario():
    a, b = _rect(), _rect()
    r = distribuciones_convolucion.convolucion_distribuciones(a, b)
    for t in (0.3, 0.7, 1.2, 1.6):
        num = _cuadratura(lambda u: _valor(a, u) * _valor(b, t - u), 0.0, 2.0)
        assert abs(num - _valor(r, t)) < 1e-4, (t, num, _valor(r, t))


def test_la_masa_de_la_convolucion_es_el_producto_de_masas():
    a = distribuciones_lectura.leer("2*u(t)-2*u(t-1)")
    b = _rect(2, 5)
    r = distribuciones_convolucion.convolucion_distribuciones(a, b)
    masa_r = distribuciones_convolucion._masa(r)
    assert masa_r is not None
    assert abs(float(mx.valor_real(masa_r, {})) - 6.0) < 1e-12   # 2·1 · 3


def test_un_compacto_por_un_no_compacto_si_esta_definido():
    """rect[0,1] ∗ u(t) = rampa: 0 antes de 0, t en (0,1), 1 después."""
    r = distribuciones_convolucion.convolucion_distribuciones(_rect(), distribuciones_lectura.leer("u(t)"))
    for t, esperado in ((0.5, 0.5), (1.5, 1.0), (5.0, 1.0)):
        assert abs(_valor(r, t) - esperado) < 1e-12
    assert abs(_valor(r, -0.5)) < 1e-12


# ---------------------------------------------------------------------------
# calculadora (contrato §5.9)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("entrada,esperado", [
    (dict(calculo="convolucion", expr="delta(t-1)+2*delta(t+1)", f="t^2"),
     "2*t + 3*t^2 + 3"),
    (dict(calculo="convolucion", expr="delta'(t-1)", f="t^3"), "3*(t - 1)^2"),
    (dict(calculo="convolucion", expr="u(t)-u(t-1)", f="1"), "1"),
    (dict(calculo="convolucion", expr="u(t)-u(t-1)", f="t"), "t + -1/2"),
])
def test_calculadora_convolucion_cumple_el_contrato(entrada, esperado):
    r = ML.calcular(ML.Peticion("distribucion", entrada))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    assert r.exacto == esperado
    assert r.sello.verdict == "verificado"


# ---------------------------------------------------------------------------
# rechazos cerrados y autoverificación
# ---------------------------------------------------------------------------


def test_tren_infinito_de_deltas_se_rechaza():
    with pytest.raises(UnsupportedError, match="tren infinito"):
        distribuciones_convolucion.convolucion_distribuciones(distribuciones_convolucion.Tren(F(1)), _rect())
    with pytest.raises(UnsupportedError, match="tren infinito"):
        distribuciones_convolucion.convolucion_distribuciones(_rect(), distribuciones_convolucion.Tren(F(2)))


def test_dos_partes_ordinarias_no_compactas_se_rechazan():
    """u ∗ u no está definida: ningún factor tiene soporte compacto."""
    with pytest.raises(UnsupportedError, match="soporte compacto"):
        distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("u(t)"), distribuciones_lectura.leer("u(t)"))
    with pytest.raises(UnsupportedError, match="soporte compacto"):
        distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("u(t)"), distribuciones_lectura.leer("exp(-t)*u(t)"))


def test_integral_indecidida_falla_cerrado():
    """sin(u³) sobre soporte compacto: el integrador no da una primitiva exacta."""
    a = distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(distribuciones_base.Punto(0), distribuciones_base.Punto(1), mx.parse("sin(t^3)")),), ())
    b = distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(distribuciones_base.Punto(0), distribuciones_base.Punto(1), mx.parse("1")),), ())
    with pytest.raises(UnsupportedError, match="indecidida"):
        distribuciones_convolucion.convolucion_distribuciones(a, b)


def test_parte_ordinaria_y_delta_se_suman_en_la_firma_antigua():
    """f ∗ (rect + δ) = f∗rect + f∗δ; sigue cabiendo en una sola expresión."""
    e = distribuciones_convolucion.convolucion_con_impulsos(mx.parse("t"), distribuciones_lectura.leer("u(t)-u(t-1)+delta(t-3)"))
    assert abs(float(mx.valor_real(e, {"t": 0.0})) + 3.5) < 1e-12   # 2·t − 7/2
    assert abs(float(mx.valor_real(e, {"t": 2.0})) - 0.5) < 1e-12


def test_derivada_cuarta_de_delta_respeta_el_orden_maximo():
    """rect ∗ δ⁽⁴⁾ = rect⁽⁴⁾ = δ‴(t) − δ‴(t−1); ∫δ⁽ⁿ⁾ = 0 para n ≥ 1."""
    r = distribuciones_convolucion.convolucion_distribuciones(_rect(), distribuciones_lectura.leer("delta''''(t)"))
    assert r.texto() == "δ‴(t) − δ‴(t − 1)"
    with pytest.raises(UnsupportedError, match="orden"):
        distribuciones_convolucion.convolucion_distribuciones(distribuciones_lectura.leer("delta'''(t)"), distribuciones_lectura.leer("delta''(t)"))


def test_integral_divergente_falla_cerrado():
    """1/t sobre (0,1) no tiene integral exacta en el solape: se rechaza."""
    a = distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(distribuciones_base.Punto(0), distribuciones_base.Punto(1), mx.parse("1/t")),), ())
    b = distribuciones_base.Distribucion("t", (distribuciones_base.Tramo(distribuciones_base.Punto(0), distribuciones_base.Punto(1), mx.parse("1")),), ())
    with pytest.raises(UnsupportedError, match="indecidida"):
        distribuciones_convolucion.convolucion_distribuciones(a, b)


def test_verificacion_interna_de_identidades_pasa():
    assert distribuciones_convolucion.verificar_convolucion() is True
