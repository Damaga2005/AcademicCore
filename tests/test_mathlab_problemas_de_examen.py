"""Autovectores complejos, integrales en triángulos y esferas, suma de dados, complejos sin letras y primitivas sin √(x²)."""

import itertools
import math
import random
import re
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits import mathlab as C
from academic_core.domain.circuits.mathlab import autovectores_cuadraticos, trace
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as VAL
from academic_core.errors import AcademicCoreError


def calc(op, entrada):
    r = C.calcular(C.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", (op, entrada, r.sello)
    return r


def valor(op, entrada) -> float:
    """La parte exacta, que es la de delante de «≈»."""
    return VAL.valor_real(mx.parse(str(calc(op, entrada).exacto).split("≈")[0].strip()), {})


def numero(t: str) -> complex:
    t = re.sub(r"√\((.+?)\)", r"R(\1)", t.replace("−", "-"))
    t = re.sub(r"√(\d+)", r"R(\1)", t).replace("·", "*")
    t = re.sub(r"(?<=\d)i", "*1j", t)
    return complex(eval(re.sub(r"(?<![A-Za-z\d])i\b", "1j", t), {"R": math.sqrt}))


@pytest.mark.parametrize("semilla", range(120))
def test_autovectores_dos_por_dos(semilla):
    """A·v = λ·v con los números leídos de lo que se enseña, y ninguno se queda fuera."""
    g = random.Random(semilla)
    m = [[F(g.randint(-5, 5), g.choice([1, 1, 2])) for _ in range(2)] for _ in range(2)]
    disc = (m[0][0] - m[1][1]) ** 2 + 4 * m[0][1] * m[1][0]
    if disc == 0:
        return
    r = calc("algebra", {"calculo": "autovectores", "matriz": [[str(x) for x in f] for f in m]}).exacto
    assert len(r) == 2
    for nombre, v in r.items():
        lam = numero(nombre.removeprefix("λ = "))
        w = [numero(x) for x in v[1:-1].split(", ")]
        assert any(abs(x) > 1e-9 for x in w)
        for i in range(2):
            assert abs(sum(complex(m[i][k]) * w[k] for k in range(2)) - lam * w[i]) < 1e-9, (m, r)


def test_autovectores_complejos_de_tres_por_tres():
    r = autovectores_cuadraticos.vectores([[F(0), F(1), F(0)], [F(-2), F(0), F(0)], [F(0), F(0), F(3)]], trace.Trace())
    assert r == {"3": ["(0, 0, 1)"], "√2·i": ["(-√2/2·i, 1, 0)"], "−√2·i": ["(√2/2·i, 1, 0)"]}


@pytest.mark.parametrize("semilla", range(40))
def test_integral_en_un_triangulo_al_azar(semilla):
    """Contra la fórmula de los puntos medios de los lados, que es exacta hasta grado dos."""
    g = random.Random(semilla)
    a, b, c = [(F(g.randint(-4, 4)), F(g.randint(-4, 4), 2)) for _ in range(3)]
    k = [g.randint(-3, 3) for _ in range(5)]
    doble = abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))
    entrada = {"calculo": "triangulo", "expr": f"({k[0]})+({k[1]})*x+({k[2]})*y+({k[3]})*x*y+({k[4]})*x^2", "vertices": [[str(x) for x in p] for p in (a, b, c)]}
    if not doble:
        with pytest.raises(AcademicCoreError, match="no hay triángulo"):
            calc("multiple", entrada)
        return
    medios = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in itertools.combinations((a, b, c), 2)]
    esperado = doble / 6 * sum(k[0] + k[1] * x + k[2] * y + k[3] * x * y + k[4] * x * x for x, y in medios)
    assert valor("multiple", entrada) == pytest.approx(float(esperado), abs=1e-9)


def test_esfera_sin_decir_entre_que_z():
    r = valor("multiple", {"calculo": "iterada", "expr": "1", "region": {"desigualdades": ["x^2+y^2+z^2 < 9"]}})
    assert r == pytest.approx(36 * math.pi)
    # corrida: x² + y² + (z − 1)² < 4
    r = valor("multiple", {"calculo": "iterada", "expr": "z", "region": {"desigualdades": ["x^2+y^2+(z-1)^2 < 4"]}})
    assert r == pytest.approx(32 * math.pi / 3)
    # abierta por arriba: sigue sin poderse
    with pytest.raises(AcademicCoreError):
        calc("multiple", {"calculo": "iterada", "expr": "1", "region": {"desigualdades": ["x^2+y^2 < z"]}})


def test_suma_de_dados_contra_todas_las_tiradas():
    for dados, caras in ((1, 6), (2, 6), (3, 6), (4, 4), (2, 10)):
        todas = [sum(t) for t in itertools.product(range(1, caras + 1), repeat=dados)]
        for s in range(dados * caras + 2):
            r = calc("probabilidad", {"calculo": "suma_dados", "dados": dados, "suma": s, "caras": caras}).exacto
            assert F(r["Probabilidad"]) == F(todas.count(s), len(todas))


@pytest.mark.parametrize(("e", "sale"), [("(3+4*i)/(1-2*i)", "-1 + 2·i"), ("(1+i)*(2-i)", "3 + i"), ("i^2", "-1"), ("1/i", "-i"), ("i/2-i/2", "0"), ("sqrt(2)*i", "√2·i")])
def test_simplificar_opera_los_complejos(e, sale):
    assert mx.pretty(mx.parse(str(calc("simplificar", e).exacto))) == sale


def test_uno_entre_i():
    assert str(calc("complejo", "1/i").exacto) == "-i"


@pytest.mark.parametrize("f", ["x^2*atan(x)", "x^4*atan(x)", "x^2*asin(x)"])
def test_primitiva_sin_raiz_del_cuadrado(f):
    r = str(calc("primitiva", {"expr": f, "var": "x"}).exacto)
    assert "sqrt(x^2)" not in r and "√(x²)" not in r


def test_el_exponente_de_la_serie_se_lee():
    assert "n^(-1/2)" in str(calc("serie", {"calculo": "convergencia", "termino": "1/sqrt(n)"}).exacto)


def test_una_cantidad_grande_no_pierde_los_centimos():
    r = str(calc("finanzas", {"calculo": "interes", "C0": 1234567, "r": "0.05", "t": 1}).exacto)
    assert "1296295.35" in r.replace(",", ".")
