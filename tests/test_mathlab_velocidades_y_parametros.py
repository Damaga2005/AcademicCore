# SPDX-License-Identifier: MIT
"""Velocidades, consumos, repartos, baldosas y «para qué valores de k…». Lo esperado, a mano."""

from __future__ import annotations

import pytest

from academic_core.application import math_detect, math_solver


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


@pytest.mark.parametrize(("texto", "sale"), [
    ("Un ciclista recorre 60 km en 3 horas. ¿A qué velocidad va?", "20"),
    ("Un tren tarda 2 horas y media en recorrer 200 km. ¿Qué velocidad lleva?", "80"),
    ("¿Cuánto tarda en recorrer 150 km un coche que va a 100 km/h?", "3/2"),
    ("Un coche va a 90 km/h. ¿Qué distancia recorre en 2 horas y media?", "225"),
    ("Un coche gasta 6 litros cada 100 km. ¿Cuánto gasta en 250 km?", "15"),
    ("Tres amigos se reparten 60 euros en partes iguales. ¿Cuánto recibe cada uno?", "20"),
    ("Una habitación de 4 m por 3 m se cubre con baldosas de 20 cm de lado. ¿Cuántas baldosas hacen falta?", "300"),       # 20·15
    ("Halla el radio de una circunferencia de longitud 20", "10/π"),
    ("Halla el volumen en litros de un cilindro de radio 3 cm y altura 10 cm", "9/100·π"),                               # 90π cm³
])
def test_una_cuenta(texto, sale):
    assert _sale(texto)[""] == sale


@pytest.mark.parametrize("texto", [
    "Un coche va a 90 km/h. ¿Cuánto recorre en 20 minutos?",                                                              # las unidades no casan
    "¿Cuánto tarda en recorrer 150 m un coche que va a 100 km/h?",
    "Una habitación de 4 m por 3 m se cubre con baldosas de 35 cm de lado. ¿Cuántas baldosas hacen falta?",                # hay que cortar
    "Calcula el 15% de descuento de 80 euros",                                                                            # ¿lo que se quita o lo que queda?
    "discute k*x=2 según k",
])
def test_lo_dudoso_no_se_propone(texto):
    assert math_detect.detect(texto) == []


@pytest.mark.parametrize("texto", [
    "¿Para qué valores de k tiene solución real x² + kx + 4 = 0?",
    "¿Para qué valores de k la ecuación x^2+k*x+4=0 tiene dos soluciones?",
    "Halla k para que x^2+k*x+4=0 no tenga soluciones reales",
    "Halla k para que x² + kx + 4 tenga una raíz doble",
    "discute x^2+k*x+4=0 según los valores de k",
])
def test_cuantas_soluciones_segun_una_letra(texto):
    r = _sale(texto)
    assert (r["Una solución doble"], r["Ninguna solución real"]) == ("k = -4 o k = 4", "k ∈ (-4, 4)")                     # k² − 16
