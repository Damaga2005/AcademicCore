# SPDX-License-Identifier: MIT
"""Lugares geométricos en ℂ. Lo esperado sale de la definición (circunferencia, elipse, mediatriz, circunferencia de Apolonio…), hecho a mano."""

from __future__ import annotations

import cmath
import math

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab.complejos_lugares import resolver_lugar_geometrico
from academic_core.domain.circuits.mathlab.lugares_del_plano_complejo import resuelve
from academic_core.domain.circuits.mathlab.trace import Trace


def _filas(t: str) -> dict:
    return resuelve(t, Trace()).filas


@pytest.mark.parametrize(("t", "centro", "radio"), [
    ("|z-1-2i|=3", "(1, 2)", "3"), ("|z+1-2i|=3", "(-1, 2)", "3"), ("|z-(1+2i)|=3", "(1, 2)", "3"), ("|2z-1|=3", "(1/2, 0)", "3/2"), ("|iz+1|=2", "(0, 1)", "2"), ("|z-1|=2|z+1|", "(-5/3, 0)", "4/3"),
    ("|z-3i|=|z|/2", "(0, 4)", "2"), ("z*conj(z)=4", "(0, 0)", "2"), ("|z|^2=2Re(z)", "(1, 0)", "1"), ("|z|=sqrt(2)", "(0, 0)", "√2 ≈ 1.414213562"), ("|(1+i)z-2|=4", "(1, -1)", "2·√2 ≈ 2.828427125"),
])
def test_circunferencias(t, centro, radio):
    f = _filas(t)
    assert f["Lugar"] == "una circunferencia" and f["Centro"] == centro and f["Radio"] == radio


@pytest.mark.parametrize(("t", "lugar", "mas"), [
    ("|z-1|+|z+1|=4", "una elipse", ("Ecuación reducida", "x²/4 + y²/3 = 1")), ("|z-1|+|z+1|=2", "un segmento entre (-1, 0) y (1, 0)", ("Ecuación", "y = 0")), ("|z-1|+|z+1|=1", "ningún punto", None),
    ("|z-1|-|z+1|=1", "una rama de hipérbola, la que rodea al foco (-1, 0)", None), ("|z+1|-|z-1|=1", "una rama de hipérbola, la que rodea al foco (1, 0)", None),
    ("|z-1|-|z+1|=2", "una semirrecta desde (-1, 0) que pasa por (-2, 0)", None), ("|z|=Re(z)", "una semirrecta desde (0, 0) que pasa por (1, 0)", None), ("|z-1|=Im(z)", "una semirrecta desde (1, 0) que pasa por (1, 1)", None),
    ("|z-1|=|z+i|", "una recta", ("Ecuación", "x + y = 0")), ("z+conj(z)=2", "una recta", ("Ecuación", "x = 1")), ("|z|=Re(z)+1", "una parábola", ("Foco", "(0, 0)")), ("Im(z^2)=1", "una hipérbola", ("Asíntotas", "x = 0, y = 0")),
    ("|z|=-1", "ningún punto", None), ("|z|=0", "un solo punto: z = 0", None), ("|z-1+2i|=0", "un solo punto: z = 1 - 2·i", None), ("|z|=|conj(z)|", "todo el plano: es una identidad", None),
])
def test_otras_curvas_y_casos_limite(t, lugar, mas):
    f = _filas(t)
    assert f["Lugar"] == lugar and (mas is None or f[mas[0]] == mas[1])


@pytest.mark.parametrize(("t", "condicion"), [
    ("|z-1|<2", "(x - 1)² + y² < 4"), ("|z|>=3", "x² + y² ≥ 9"), ("|z|<=|z-2i|", "y ≤ 1"), ("|z-i|>|z+1|", "x + y < 0"), ("Re(z)>1", "x > 1"), ("2<|z|", "x² + y² > 4"), ("|z-2|<|z+2|/3", "(x - 5/2)² + y² < 9/4"),
    ("1<|z|<2", "x² + y² > 1 y a la vez x² + y² < 4"), ("2>|z-i|>=1", "x² + (y - 1)² ≥ 1 y a la vez x² + (y - 1)² < 4"),
])
def test_regiones(t, condicion):
    assert _filas(t)["Condición"] == condicion


@pytest.mark.parametrize(("z0", "angulo", "sale"), [
    ("z", "pi/4", "y = x, con x > 0"), ("z", "-3*pi/4", "y = x, con x < 0"), ("z-1-i", "pi/2", "x = 1, con y > 1"), ("z", "pi", "y = 0, con x < 0"), ("z-1-i", "2*pi/3", "y = -√3·(x - 1) + 1, con x < 1"), ("z-i", "0", "y = 1, con x > 0"),
])
def test_argumento(z0, angulo, sale):
    assert _filas(f"arg({z0})={angulo}")["Ecuación"] == sale


@pytest.mark.parametrize(("t", "f"), [
    ("|z-1|=2|z+1|", lambda z: abs(z - 1) - 2 * abs(z + 1)), ("|z-1|+|z+1|=4", lambda z: abs(z - 1) + abs(z + 1) - 4), ("|z-1|-|z+1|=1", lambda z: abs(z - 1) - abs(z + 1) - 1),
    ("|z-1|+|z-i|=2", lambda z: abs(z - 1) + abs(z - 1j) - 2), ("|z|=Re(z)+1", lambda z: abs(z) - z.real - 1), ("arg(z-1-i)=pi/3", lambda z: cmath.phase(z - 1 - 1j) - math.pi / 3 if abs(z - 1 - 1j) > 1e-9 else 0),
])
def test_lo_que_se_dibuja_cumple_la_condicion(t, f):
    g = resuelve(t, Trace()).grafica
    pts = [complex(x, y) for s in g.series for x, y in zip(s.xs, s.ys, strict=True)]
    assert len(pts) > 1 and max(abs(f(z)) for z in pts) < 1e-6


@pytest.mark.parametrize("t", ["|z|=2*Re(z)", "|z|+|z-3|+|z+3|=9", "z=1+i", "|z|*|z-1|=2", "1/z=2", "|z|=2x", "arg(z^2)=1", "arg(z)=4", "|z-1|+|z+1|<4", "|z-1|", "x=2", "1<|z|>2"])
def test_lo_que_no_se_sabe_se_rechaza(t):
    with pytest.raises(Exception, match="BAD_INPUT|UNSUPPORTED"):
        resuelve(t, Trace())


def test_la_version_anterior_ya_no_confunde_signos_ni_sumas():
    assert "centro (1, 2)" in resolver_lugar_geometrico("|z-1-2i|=3").descripcion
    with pytest.raises(Exception):
        resolver_lugar_geometrico("|z-1|+|z+1|=4")


@pytest.mark.parametrize(("texto", "lugar"), [
    ("|z-1|=2 en el plano complejo", "una circunferencia"), ("representa en el plano complejo los números z que cumplen |z-1|+|z+1|=4", "una elipse"), ("lugar geométrico de los puntos z tales que |z-2i|=Im(z)", "una parábola"),
    ("z·z̄=4", "una circunferencia"), ("1<|z|<2", "una corona circular"), ("arg(z-i)=π/4", "una semirrecta que sale de (0, 1), sin ese punto"),
])
def test_escrito_con_palabras(texto, lugar):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.rows[0]["text"] == lugar and r.seal["id"] == "ok" and r.curves


def test_lo_que_es_una_ecuacion_sigue_siendolo():
    assert math_detect.detect("z^2=4")[0].entry["calculo"] == "ecuacion"
