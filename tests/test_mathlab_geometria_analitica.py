"""Rectas, planos y cónicas, contra cuentas hechas aquí aparte y con cónicas al azar montadas desde sus elementos."""

import math
import random
import re
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits import mathlab as C
from academic_core.domain.circuits.mathlab import conicas_elementos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError


def calc(**entrada):
    r = C.calcular(C.Peticion("geometria", entrada))
    assert r.sello.verdict == "verificado", (entrada, r.sello)
    return r.exacto


def linea(texto):
    """Los coeficientes de «2·x - y + 3 = 0»."""
    izquierda, derecha = texto.split("=")
    assert derecha.strip() == "0", texto
    s, out = izquierda.replace(" ", "").replace("·", "").replace("−", "-"), {"x": F(0), "y": F(0), "z": F(0), "": F(0)}
    for t in re.findall(r"[+-]?[^+-]+", s):
        letra = t[-1] if t[-1] in "xyz" else ""
        n = t.removesuffix(letra) if letra else t
        out[letra] += F(n + "1" if n in ("", "+", "-") else n)
    return out


def en(c, p):
    return sum(c[v] * F(x) for v, x in zip("xyz", p, strict=False)) + c[""]


def numero(texto):
    if "≈" in texto:
        return float(texto.split("≈")[1].strip(" °"))
    s = texto.replace("√(", "R(").replace("·", "*").replace("²", "**2")
    return float(eval(re.sub(r"√(\d+)", r"R(\1)", s), {"R": math.sqrt}))


@pytest.mark.parametrize("semilla", range(40))
def test_rectas_del_plano_al_azar(semilla):
    g = random.Random(semilla)
    a, b, p = ([g.randint(-9, 9) for _ in "xy"] for _ in range(3))
    if a == b:
        b[0] += 1
    out = calc(calculo="dos_puntos", A=a, B=b)
    r = linea(out["Ecuación general"])
    assert en(r, a) == en(r, b) == 0
    m = linea(out["Mediatriz"])
    medio = [F(x + y, 2) for x, y in zip(a, b, strict=True)]
    assert en(m, medio) == 0 and m["x"] * r["x"] + m["y"] * r["y"] == 0
    out = calc(calculo="punto_recta", P=p, recta=out["Ecuación general"].replace("·", "*"))
    assert numero(out["Distancia"]) == pytest.approx(abs(en(r, p)) / math.hypot(r["x"], r["y"]), abs=1e-7)


@pytest.mark.parametrize("semilla", range(40))
def test_planos_al_azar(semilla):
    g = random.Random(semilla)
    a, b, c, p = ([g.randint(-6, 6) for _ in "xyz"] for _ in range(4))
    u, v = ([y - x for x, y in zip(a, q, strict=True)] for q in (b, c))
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    if not any(n):                      # alineados: se mueve uno
        return
    out = calc(calculo="tres_puntos", A=a, B=b, C=c)
    r = linea(out["Plano"])
    assert en(r, a) == en(r, b) == en(r, c) == 0
    assert numero(out["Área del triángulo"]) == pytest.approx(math.hypot(*n) / 2, abs=1e-6)
    out = calc(calculo="punto_plano", P=p, plano=out["Plano"].replace("·", "*"))
    assert numero(out["Distancia"]) == pytest.approx(abs(en(r, p)) / math.hypot(r["x"], r["y"], r["z"]), abs=1e-7)


@pytest.mark.parametrize("semilla", range(60))
def test_conicas_al_azar_montadas_desde_sus_elementos(semilla):
    """Se elige el centro, los semiejes y el giro (con seno y coseno racionales), se escribe la ecuación y tienen que volver."""
    g = random.Random(semilla)
    a, b = g.sample(range(1, 8), 2)
    h, k = g.randint(-4, 4), g.randint(-4, 4)
    co, se = g.choice([(F(1), F(0)), (F(3, 5), F(4, 5)), (F(4, 5), F(3, 5)), (F(5, 13), F(12, 13))])
    signo = g.choice([1, -1])
    # (u/a)² ± (v/b)² = 1 con u, v las coordenadas en los ejes propios
    A, B = F(1, a * a), F(signo, b * b)
    xx, xy, yy = A * co**2 + B * se**2, 2 * (A - B) * co * se, A * se**2 + B * co**2
    dx, dy = -2 * xx * h - xy * k, -2 * yy * k - xy * h
    f = xx * h * h + xy * h * k + yy * k * k - 1
    con = conicas_elementos.analiza(f"({xx})*x^2 + ({xy})*x*y + ({yy})*y^2 + ({dx})*x + ({dy})*y + ({f}) = 0", Trace())
    assert con.tipo == ("elipse" if signo == 1 else "hipérbola")
    assert con.datos["Centro"] == f"({h}, {k})"
    if signo == 1:
        c, eje = math.sqrt(abs(a * a - b * b)), (co, se) if a > b else (-se, co)
    else:
        c, eje = math.hypot(a, b), (co, se)
    esperados = sorted((h + s * c * float(eje[0]), k + s * c * float(eje[1])) for s in (1, -1))
    for uno, otro in zip(sorted(con.focos), esperados, strict=True):
        assert uno == pytest.approx(otro, abs=1e-6)


@pytest.mark.parametrize(("ecuacion", "tipo", "dato", "valor"), [
    ("x^2 + y^2 = 9", "circunferencia", "Radio", "3"),
    ("x^2 + y^2 - 4*x = 0", "circunferencia", "Centro", "(2, 0)"),
    ("y^2 = 8*x", "parábola", "Foco", "(2, 0)"),
    ("y = x^2 - 2*x + 3", "parábola", "Vértice", "(1, 2)"),
    ("x^2/9 + y^2/4 = 1", "elipse", "Focos", "(√5, 0), (-√5, 0)"),
])
def test_conicas_conocidas(ecuacion, tipo, dato, valor):
    out = calc(calculo="conica", ecuacion=ecuacion)
    assert out["Tipo"] == tipo and out[dato] == valor


def test_las_degeneradas_no_se_dan_por_curvas():
    tipos = {e: calc(calculo="conica", ecuacion=e)["Tipo"] for e in ("x^2 - y^2 = 0", "x^2 + y^2 = 0", "x^2 + y^2 = -1")}
    assert not {"circunferencia", "elipse", "hipérbola"} & set(tipos.values()), tipos


@pytest.mark.parametrize("entrada", [
    {"calculo": "dos_puntos", "A": [1, 2], "B": [1, 2]}, {"calculo": "dos_puntos", "A": [1, 2], "B": [1, 2, 3]}, {"calculo": "dos_puntos", "A": [1, 2]},
    {"calculo": "punto_recta", "P": [1, 2], "recta": "x*y = 1"}, {"calculo": "punto_recta", "P": [1, 2], "recta": "0*x = 1"}, {"calculo": "conica", "ecuacion": "x + y = 1"},
    {"calculo": "conica", "ecuacion": "x^3 + y = 1"}, {"calculo": "conica"}, {"calculo": "otra"}, {},
])
def test_lo_que_no_vale_se_dice(entrada):
    with pytest.raises(AcademicCoreError) as e:
        C.calcular(C.Peticion("geometria", entrada))
    assert str(e.value).startswith("BAD_INPUT"), str(e.value)


def test_posiciones():
    assert calc(calculo="dos_rectas", recta="y = 2*x + 1", recta2="y = 2*x - 1")["Posición"] == "rectas paralelas"
    assert calc(calculo="dos_rectas", recta="y = 2*x + 1", recta2="y = -x + 4")["Punto de corte"] == "(1, 3)"
    assert "cruzan" in calc(calculo="rectas_espacio", P=[0, 0, 0], u=[1, 0, 0], Q=[0, 0, 1], v=[0, 1, 0])["Posición"]


@pytest.mark.parametrize(("ecuacion", "tipo"), [
    ("x^2 - y^2 = 0", "dos rectas que se cortan"), ("x^2 = 4", "dos rectas paralelas"), ("(x+y)^2 = 3", "dos rectas paralelas"), ("x^2 + 2*x + 1 = 0", "una recta, contada dos veces"),
    ("x^2 + y^2 = 0", "un solo punto: (0, 0)"), ("x^2 + y^2 = -1", "no tiene ningún punto real"),
])
def test_las_degeneradas_se_prueban_en_la_ecuacion(ecuacion, tipo):
    con = conicas_elementos.analiza(ecuacion, Trace())
    assert con.datos["Tipo"] == tipo and con.comprobada


def test_una_recta_que_no_es_no_pasa():
    con = conicas_elementos.Conica("dos rectas", {"Tipo": "dos rectas", "Rectas": "y = x, y = 2·x"})
    with pytest.raises(AcademicCoreError, match="DISCREPANT"):
        conicas_elementos._sustituye(con, (1, 0, -1, 0, 0, 0), Trace())
    with pytest.raises(AcademicCoreError, match="DISCREPANT"):
        conicas_elementos._sustituye(conicas_elementos.Conica("ningún punto", {"Tipo": "nada"}), (1, 0, 1, 0, 0, -1), Trace())
