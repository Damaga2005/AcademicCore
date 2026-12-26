# SPDX-License-Identifier: MIT
"""Raíces de complejos sin cosenos de arcotangentes, raíces y argumento con letras. Lo esperado, a mano o con la cuenta en complejos de Python."""

from __future__ import annotations

import cmath
import itertools

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import numeros_complejos_base as N
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real


def _raices(z, n):
    r = math_solver.solve("complejo", {"calculo": "raices", "expr": z, "n": n})
    assert r.seal["id"] == "ok"
    return [f["text"] for f in r.rows], r.notes


@pytest.mark.parametrize(("z", "n", "sale"), [
    ("3+4*i", 2, ["2 + i", "-2 - i"]),                                         # (2+i)² = 3+4i
    ("-7+24*i", 4, ["2 + i", "-1 + 2i", "-2 - i", "1 - 2i"]),                  # (2+i)⁴
    ("2+11*i", 3, ["2 + i", "-1/2·√3 - 1 + (√3 - 1/2)·i", "1/2·√3 - 1 - (√3 + 1/2)·i"]),
    ("1+2*i", 2, ["√(1/2·√5 + 1/2) + (√(1/2·√5 - 1/2))·i", "-√(1/2·√5 + 1/2) - (√(1/2·√5 - 1/2))·i"]),
    ("8*i", 3, ["√3 + i", "-√3 + i", "-2i"]),
    ("-4", 2, ["2i", "-2i"]),
    ("a^3*i", 3, ["a·√3/2 + a/2·i", "-a·√3/2 + a/2·i", "-a·i"]),
    ("a^2*(3+4*i)", 2, ["2·a + a·i", "-2·a - a·i"]),
    ("0", 3, ["0"]),
])
def test_las_raices(z, n, sale):
    assert _raices(z, n)[0] == sale


def test_con_una_letra_que_tiene_que_ser_positiva_se_dice():
    assert _raices("4*a*i", 2) == (["√2·√a + √2·√a·i", "-√2·√a - √2·√a·i"], ["Con a > 0"])


@pytest.mark.parametrize(("a", "b", "n"), [(a, b, n) for a, b in itertools.product((-7, -2, 0, 1, 3), (-24, -1, 0, 2, 11)) if a or b for n in (2, 3, 4, 6)])
def test_en_el_mismo_orden_que_de_moivre(a, b, n):
    """Son n, distintas, y la primera es la principal: la k-ésima tiene ángulo (θ + 2kπ)/n."""
    from academic_core.domain.circuits.mathlab.raices_de_un_complejo import exactas

    z = N.Complejo(mx.Num(a), mx.Num(b))
    sale = exactas(z, n) or N.de_moivre(z.modulo(), z.argumento(), n)
    r, t = cmath.polar(complex(a, b))
    assert len(sale) == n
    for k, w in enumerate(sale):
        assert abs(complex(valor_real(w.real, {}), valor_real(w.imag, {})) - cmath.rect(r ** (1 / n), (t + 2 * cmath.pi * k) / n)) < 1e-9


@pytest.mark.parametrize(("texto", "sale"), [
    ("√(3+4i)", "2 + i"), ("√(-4)", "2i"), ("(3+4*i)^(3/2)", "2 + 11i"), ("(3+4*i)^(-1/2)", "2/5 - 1/5i"),
])
def test_la_raiz_dentro_de_una_cuenta_es_la_principal(texto, sale):
    g = math_detect.detect(texto)
    assert g[0].op == "complejo"
    assert math_solver.solve(g[0].op, g[0].entry).rows[0]["text"] == sale


@pytest.mark.parametrize(("texto", "filas"), [
    ("módulo y argumento de a+bi", {"Módulo": "√(a² + b²)", "Argumento si a > 0": "arctan(b/a)", "Argumento si a < 0 y b ≥ 0": "arctan(b/a) + π",
                                    "Argumento si a < 0 y b < 0": "arctan(b/a) - π", "Argumento si a = 0 y b > 0": "π/2", "Argumento si a = 0 y b < 0": "-π/2"}),
    ("argumento de 1+ai", {"Argumento": "arctan(a)"}),
    ("forma polar de -a-ai", {"Módulo": "√2·|a|", "Argumento si a < 0": "1/4·π", "Argumento si a > 0": "-3/4·π"}),
    ("argumento de 1/a+i", {"Argumento si a > 0": "arctan(a)", "Argumento si a < 0": "arctan(a) + π"}),
])
def test_el_argumento_con_letras_por_casos(texto, filas):
    g = math_detect.detect(texto)
    assert g, texto
    assert {f["label"]: f["text"] for f in math_solver.solve(g[0].op, g[0].entry).rows} == filas


def test_la_suma_con_letras_se_rechaza():
    with pytest.raises(Exception, match="dependen del ángulo"):
        math_solver.solve("complejo", {"calculo": "raices", "expr": "a+b*i", "n": 2})
