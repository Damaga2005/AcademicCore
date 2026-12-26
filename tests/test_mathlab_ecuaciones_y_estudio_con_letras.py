# SPDX-License-Identifier: MIT
"""Despejar, ecuaciones diferenciales, series de Fourier, tangentes, dominio y extremos con letras.

Lo que sale se comprueba fuera del motor: SciPy integra la ecuación diferencial y mide los coeficientes, y NumPy busca el máximo.
Los demás son resultados de libro escritos a mano. No hay ejercicios oficiales.
"""

from __future__ import annotations

import math
import re

import numpy as np
import pytest
from scipy.integrate import quad, solve_ivp

from academic_core.application import math_detect, math_solver
from academic_core.application.math_entry import tex
from academic_core.domain.circuits.mathlab import impropia_base, mvexpr_parser
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.errors import AcademicCoreError


def resuelve(texto: str):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok", r.seal
    return r


def filas(texto: str) -> list[str]:
    return [f"{f['label']}: {f['text']}" if f["label"] else f["text"] for f in resuelve(texto).rows]


def vale(expresion: str, **env: float) -> float:
    v = valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(expresion)), env)
    assert v is not None, expresion
    return float(v)


@pytest.mark.parametrize("texto, sale", [
    ("resuelve (x-a)(x-b)=0", ["x = a", "x = b"]),
    ("resuelve x²-(a+b)x+ab=0", ["x = a", "x = b"]),
    ("resuelve x³=a²x", ["x = 0", "x = -a", "x = a"]),
    ("resuelve x²-2ax+a²=0", ["x = a"]),
    ("resuelve a/x+b/x=c", ["x = (a + b)/c"]),
    ("resuelve sqrt(x+a)=b", ["x = b² - a"]),
    ("resuelve x^n=a", ["x = a^(1/n)"]),
    ("resuelve a^x=b", ["x = ln(b)/ln(a)"]),
    ("despeja g de T=2π√(L/g)", ["g = 4·π²·L/T²"]),
    ("despeja x de y=(ax+b)/(cx+d)", ["x = (b - d·y)/(c·y - a)"]),
])
def test_se_despeja(texto, sale):
    assert filas(texto) == sale


def test_una_solucion_que_anula_el_denominador_no_sale():
    assert filas("resuelve (x²-a²)/(x-a)=0") == ["x = -a"]


def test_las_condiciones_de_un_despeje():
    assert resuelve("resuelve sqrt(x+a)=b").notes == ["Si b ≥ 0"]
    assert resuelve("resuelve a^x=b").notes == ["Si b > 0", "Si a > 0", "Si a ≠ 1"]


@pytest.mark.parametrize("ecuacion, f, y0, env", [
    ("y'=ry(1-y/K), y(0)=P", lambda y, e: e["r"] * y * (1 - y / e["K"]), "P", {"r": 0.7, "K": 5.0, "P": 1.2}),
    ("y'=ay-by², y(0)=c", lambda y, e: e["a"] * y - e["b"] * y * y, "c", {"a": 1.3, "b": 0.4, "c": 0.5}),
    ("y'=C*y, y(0)=K", lambda y, e: e["C"] * y, "K", {"C": -0.8, "K": 2.5}),
    ("y'=k(A-y), y(0)=0", lambda y, e: e["k"] * (e["A"] - y), 0.0, {"k": 0.9, "A": 3.0}),
])
def test_la_edo_con_letras_frente_a_scipy(ecuacion, f, y0, env):
    texto = filas(ecuacion)[0].split(" = ", 1)[1]
    inicio = env[y0] if isinstance(y0, str) else y0
    s = solve_ivp(lambda _t, y: [f(y[0], env)], (0, 2), [inicio], rtol=1e-10, atol=1e-12, t_eval=[0.5, 1, 2])
    for t, y in zip(s.t, s.y[0]):
        assert vale(texto, t=t, **env) == pytest.approx(y, rel=1e-7)


@pytest.mark.parametrize("ecuacion, suya", [("y'=C*y", "C"), ("y'=K*y", "K"), ("y'=-C*y+K", "CK"), ("y'=ry(1-y/K)", "K")])
def test_la_constante_de_integracion_no_es_la_letra_del_enunciado(ecuacion, suya):
    """Antes y′ = C·y daba y = C·e^(C·t)."""
    texto = filas(ecuacion)[0].split(" = ", 1)[1]
    nuevas = set(re.findall(r"(?<![A-Za-z])[A-Z](?![A-Za-z])", texto)) - set(suya)
    assert len(nuevas) == 1
    c = nuevas.pop()
    env = {"C": 0.6, "K": 4.0, "r": 0.5, c: 1.7}
    y, h = (lambda t: vale(texto, t=t, **env)), 1e-5
    pendiente = {"y'=C*y": lambda v: 0.6 * v, "y'=K*y": lambda v: 4 * v, "y'=-C*y+K": lambda v: 4 - 0.6 * v, "y'=ry(1-y/K)": lambda v: 0.5 * v * (1 - v / 4)}[ecuacion]
    for t in (0.2, 0.7):
        assert (y(t + h) - y(t - h)) / (2 * h) == pytest.approx(pendiente(y(t)), rel=1e-6)


def test_las_soluciones_constantes_con_letras():
    assert "Soluciones constantes: y = K" in filas("y'=ry(1-y/K)")


def test_el_mensaje_de_una_edo_lleva_las_letras_del_enunciado():
    with pytest.raises(AcademicCoreError) as e:
        resuelve("y'=K*sin(y^2)+exp(t*y)")
    assert "Q" not in str(e.value)


@pytest.mark.parametrize("integral, env", [
    ("integral de 1/((x+a)(x+b))", {"a": 1.0, "b": 2.5}),
    ("integral de x/((x+a)(x+b))", {"a": 1.0, "b": 2.5}),
    ("integral de 1/(a²-x²)", {"a": 4.0}),
])
def test_fracciones_simples_con_letras_frente_a_scipy(integral, env):
    F = filas(integral)[0].removesuffix(" + C")
    f = integral.removeprefix("integral de ")
    esperado = quad(lambda x: vale(f, x=x, **env), 0.3, 2.0)[0]
    assert vale(F, x=2.0, **env) - vale(F, x=0.3, **env) == pytest.approx(esperado, rel=1e-9)


def test_un_menos_delante_de_un_producto_no_se_cuenta_dos_veces():
    arriba, abajo = impropia_base._factores_mul_div(mvexpr_parser.parse("-(a*b)"))
    assert math.prod(valor_real(x, {"a": 2.0, "b": 3.0}) for x in arriba) == -6 and not abajo


@pytest.mark.parametrize("f, desde, hasta, env", [
    ("x", "-L", "L", {"L": 1.7}), ("|x|", "-L", "L", {"L": 1.7}), ("x²", "-L", "L", {"L": 0.8}), ("|x-L/2|", "0", "L", {"L": 2.2}),
    ("A·sen(πx/L)", "0", "L", {"L": 1.7, "A": 3.0}), ("A·x+B", "-pi", "pi", {"A": 2.0, "B": 0.5}), ("A", "0", "L", {"L": 1.7, "A": 3.0}),
])
def test_la_serie_de_fourier_con_letras_frente_a_scipy(f, desde, hasta, env):
    g = math_detect.detect(f"serie de fourier de {f} en [{desde},{hasta}]")[0]
    r = dict(x["text"].split(" = ", 1) for x in math_solver.solve(g.op, g.entry).rows if " = " in x["text"])
    a, b = vale(desde, **env), vale(hasta, **env)
    T = b - a
    assert vale(r["T"], **env) == pytest.approx(T)
    for n in range(0, 5):
        for clave, onda in (("a", math.cos), ("b", math.sin)):
            if n == 0 and clave == "b":
                continue
            medido = 2 / T * quad(lambda x: vale(f, x=x, **env) * onda(2 * math.pi * n * x / T), a, b, points=[(a + b) / 2])[0]
            assert vale(r[clave + ("₀" if n == 0 else "ₙ")], n=n, **env) == pytest.approx(medido, abs=1e-8)


def test_la_tangente_con_letras():
    r = filas("recta tangente a y=ax² en x=b")
    assert "Recta tangente: y = 2·a·b·x - a·b²" in r and "Recta normal: y = -1/(2·a·b)·x + 1/(2·a) + a·b²" in r
    assert "Recta tangente: y = 1/a·x + ln(a) - 1" in filas("recta tangente a y=ln(x) en x=a")


@pytest.mark.parametrize("f, env, x, y, tipo", [
    ("x(L-x)", {"L": 3.0}, "L/2", "L²/4", "máximo"),
    ("A·x·e^(-kx)", {"A": 2.0, "k": 0.7}, "1/k", "A/(k·e)", "máximo"),
    ("x²·e^(-x/a)", {"a": 0.9}, "2·a", "4·a²/e²", "máximo"),
    ("x/(x²+a²)", {"a": 1.3}, "a", "1/(2·a)", "máximo"),
])
def test_el_maximo_con_letras_frente_a_una_busqueda(f, env, x, y, tipo):
    """Antes «máximo de x(L − x)» tomaba L como otra variable y contestaba «punto de silla en (0, 0)»."""
    assert f"{tipo} relativo en ({x}, {y})" in filas(f"máximo de {f}")[0]
    malla = np.linspace(0.01, 8, 4000)
    alturas = [vale(f, x=float(v), **env) for v in malla]
    i = int(np.argmax(alturas))
    assert vale(x, **env) == pytest.approx(malla[i], abs=0.003) and vale(y, **env) == pytest.approx(alturas[i], rel=1e-4)


def test_el_vertice_depende_del_signo_de_a():
    assert filas("vértice de y=ax²+bx+c")[0] == "Extremos relativos: en (-b/(2·a), (4·a·c - b²)/(4·a)): mínimo si a > 0 y máximo si a < 0"


@pytest.mark.parametrize("texto, sale", [
    ("dominio de sqrt(x-a)", "Dominio: x ≥ a"), ("dominio de 1/(x-a)", "Dominio: x ≠ a"), ("dominio de 1/(x²+a²)", "Dominio: ℝ (si a² ≠ 0)"),
    ("dominio de sqrt(a²-x²)", "Dominio: Si a ≠ 0: -|a| ≤ x ≤ |a|; Si a = 0: x = 0"),
])
def test_el_dominio_con_letras(texto, sale):
    r = resuelve(texto)
    assert f"{r.rows[0]['label']}: {r.rows[0]['text']}" == sale
    assert any(f["label"] == "Asíntotas" and f["text"] for f in r.rows) or any("asíntotas" in n for n in r.notes)       # salen, o se dice que no


def test_varias_condiciones_a_la_vez():
    assert filas("dominio de ln(x-a)/x")[0] == "Dominio: (a, +∞)"          # con a > 0, que es lo que se dice en la nota
    with pytest.raises(AcademicCoreError, match="cuál va antes"):       # aquí depende de si a < b
        resuelve("dominio de sqrt(x-a)/(x-b)")


def test_dos_variables_siguen_siendo_dos():
    assert "punto de silla" in filas("máximo de x·y")[0]


def test_la_composicion_con_letras_pegadas():
    """Antes f(g(x)) con f = ax + b y g = x² daba a·x + b."""
    primero, segundo = math_detect.detect("composición de f(x)=ax+b y g(x)=x²")[:2]
    assert [math_solver.solve(g.op, g.entry).rows[0]["text"] for g in (primero, segundo)] == ["a·x² + b", "(a·x + b)²"]
    assert filas("composición de e^x y ln(ax)") == ["a·x"]


def test_el_impulso_y_los_subindices_salen_como_formula():
    assert tex("δ(ω - ω₀)") == r"\delta\left(\omega - \omega_{0}\right)"


@pytest.mark.parametrize("ecuacion, f, env", [
    ("y'=ax+by", lambda x, y, e: e["a"] * x + e["b"] * y, {"a": 0.8, "b": -0.6, "C": 1.1}),
    ("y'=at+by", lambda t, y, e: e["a"] * t + e["b"] * y, {"a": 0.8, "b": -0.6, "C": 1.1}),
    ("y'=-k(y-T)", lambda t, y, e: -e["k"] * (y - e["T"]), {"k": 0.8, "T": 20.0, "C": 1.1}),
])
def test_la_variable_pegada_a_su_coeficiente(ecuacion, f, env):
    """Antes en y′ = ax + by la x se tomaba como un número y se integraba respecto a t."""
    texto = filas(ecuacion)[0].split(" = ", 1)[1]
    v = "x" if "x" in ecuacion else "t"
    s = solve_ivp(lambda u, y: [f(u, y[0], env)], (0, 2), [vale(texto, **{v: 0.0}, **env)], rtol=1e-10, atol=1e-12, t_eval=[1, 2])
    for u, y in zip(s.t, s.y[0]):
        assert vale(texto, **{v: u}, **env) == pytest.approx(y, rel=1e-7)


@pytest.mark.parametrize("ecuacion, sale", [
    ("T'=-k(T-20), T(0)=90", "T = 70·exp(-k·t) + 20"), ("dN/dt=-kN", "N = C·exp(-k·t)"), ("LI'+RI=V", "I = V/R + C·exp(-R·t/L)"),
    ("Q'=-Q/(RC)", "Q = K·exp(-t/(R·C))"), ("C'=-kC", "C = K·exp(-k·t)"), ("P'=0.5P(1-P/100), P(0)=10", "P = 100·exp(t/2)/(exp(t/2) + 9)"),
])
def test_la_funcion_en_mayuscula(ecuacion, sale):
    """Soluciones de libro; se comparan por su valor, no por cómo están escritas."""
    letra, texto = filas(ecuacion)[0].split(" = ", 1)
    espera_letra, espera = sale.split(" = ", 1)
    assert letra == espera_letra
    env = {"k": 0.7, "R": 2.0, "L": 0.5, "C": 1.4, "K": 3.0, "V": 5.0}
    for t in (0.0, 0.4, 1.3):
        assert vale(texto, t=t, **env) == pytest.approx(vale(espera, t=t, **env))


def test_potencias_iguales_y_sumas_de_cuadrados():
    assert filas("resuelve x⁴-a⁴=0") == ["x = -a", "x = a"]
    assert filas("resuelve x²+a²=0") == ["sin solución en los números reales"]
