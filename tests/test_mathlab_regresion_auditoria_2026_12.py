"""Regresiones de la auditoría de MathLab del 2026-12-07.

Tres operaciones devolvían respuestas falsas con sello «verificado» y el
certificador (`pulido`) las daba por buenas porque no comparaba valores:

* ``fasor`` ignoraba la clave ``expr`` (3·cos(2t+π/4) salía 1·cos(0)) y
  truncaba la amplitud con ``int()``;
* ``laurent``/``residuo``/``integral_contorno`` reconocían el polo por la forma
  del denominador (o por **texto**): con z², z·(z−1) o 1/(z−2) daban divisiones
  entre 0 o integral 0;
* ``armonicos`` redondeaba la normalización a 4 decimales y aplicaba dos veces
  la fase de Condon-Shortley.

El oráculo es SymPy (camino independiente del motor). Validan solo los casos
nombrados (AGENTS.md, reglas 1-2).
"""

from __future__ import annotations

import cmath
import math

import pytest
import sympy as sp

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import pulido  # noqa: F401  (registra)
from academic_core.errors import UnsupportedError, ValidationError

z = sp.symbols("z")


def _calc(op, entrada):
    return C.calcular(C.Peticion(op, entrada))


# ---------------------------------------------------------------- fasor

@pytest.mark.parametrize("expr, modulo, fase", [
    ("3*cos(2*t+pi/4)", 3, sp.pi / 4),
    ("5*sin(t)", 5, -sp.pi / 2),
    ("-2*cos(t)", 2, sp.pi),
    ("cos(100*pi*t - pi/3)", 1, -sp.pi / 3),
])
def test_fasor_lee_la_senoide(expr, modulo, fase):
    r = _calc("fasor", {"expr": expr, "forma": "polar"})
    assert r.sello.verdict == "verificado"
    esperado = complex(sp.N(modulo * sp.exp(sp.I * fase)))
    # la forma polar se evalúa como número complejo exacto del texto
    texto = r.exacto.replace("·", "*").replace("π", "pi").replace("sen", "sin").replace("i*", "I*")
    obtenido = complex(sp.N(sp.sympify(texto)))
    assert abs(obtenido - esperado) < 1e-12


def test_fasor_muestra_del_certificador_ya_no_es_1_cos_0():
    r = _calc("fasor", pulido.MUESTRAS["fasor"])
    assert r.exacto != "1·cos(0)"
    assert r.exacto.startswith("3·cos(")


def test_fasor_rechaza_claves_desconocidas_y_no_trunca():
    with pytest.raises(ValidationError):
        _calc("fasor", {"amplitd": 3})
    r = _calc("fasor", {"amplitud": 2.5})
    assert abs(r.aproximado - 2.5) < 1e-15
    with pytest.raises(ValidationError):
        _calc("fasor", {"amplitud": 0.1})        # no es exacto: se pide fracción
    with pytest.raises(UnsupportedError):
        _calc("fasor", {"expr": "cos(t^2)"})      # argumento no lineal


# ---------------------------------------------------------------- Laurent

def _coef_sympy(f, z0, k):
    return complex(sp.N(sp.residue(f / (z - z0) ** (k + 1), z, z0)))


@pytest.mark.parametrize("expr, centro, neg, pos", [
    ("exp(z)/z^2", "0", 2, 3),
    ("1/(z*(z-1))", "0", 2, 3),
    ("sin(z)/z^4", "0", 3, 3),
    ("cos(z)/z^3", "0", 3, 4),
    ("1/(z^2+1)", "i", 2, 3),
    ("z/(z^2+4)", "2*i", 2, 2),
    ("1/(z^2+1)^2", "i", 2, 3),
    ("exp(z)/(z-1)^2", "1", 2, 1),
])
def test_laurent_coincide_con_sympy(expr, centro, neg, pos):
    from academic_core.domain.circuits.mathlab import compleja as CP
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    r = CP.serie_laurent(expr, "z", centro, neg, pos)
    assert r.sello.verdict == "verificado"
    f = sp.sympify(expr.replace("^", "**").replace("i", "I") if centro != "0"
                   else expr.replace("^", "**"))
    z0 = sp.sympify(centro.replace("i", "I"))
    tiene = {t.potencia: complex(mx.evaluate(t.coeficiente, {}))
             for t in r.parte_principal + r.parte_analitica}
    for k in range(-neg, pos + 1):
        assert abs(tiene.get(k, 0) - _coef_sympy(f, z0, k)) < 1e-12, k


@pytest.mark.parametrize("expr, radio, esperado", [
    ("1/(z-2)", 3.0, 2j * math.pi),
    ("z/(z^2+4)", 3.0, 2j * math.pi),
    ("exp(z)/z^2", 1.0, 2j * math.pi),
    ("1/(z^2+1)", 0.5, 0),
    ("exp(z)/(z^2+1)", 2.0, 2j * math.pi * math.sin(1)),
    ("1/(z^3-z)", 2.0, 0),
])
def test_integral_contorno(expr, radio, esperado):
    r = _calc("integral_contorno", {"expr": expr, "radio": radio})
    assert r.sello.verdict == "verificado"
    assert abs(complex(r.aproximado) - esperado) < 1e-12


def test_contorno_falla_cerrado_sin_polos_exactos():
    with pytest.raises(UnsupportedError):
        _calc("integral_contorno", {"expr": "1/sin(z)", "radio": 1.0})
    with pytest.raises(UnsupportedError):
        _calc("integral_contorno", {"expr": "1/(z^3-2)", "radio": 2.0})


def test_residuo_calcula_el_orden_y_rechaza_uno_falso():
    r = _calc("residuo", {"expr": "exp(z)/z^2", "polo": "0"})
    assert abs(complex(r.aproximado) - 1) < 1e-15
    with pytest.raises(ValidationError):
        _calc("residuo", {"expr": "exp(z)/(z-1)^3", "polo": "1", "orden": 1})


# ---------------------------------------------------------------- armónicos

@pytest.mark.parametrize("l, m", [(0, 0), (1, 0), (1, 1), (1, -1), (2, 1), (2, -2), (3, 2)])
def test_armonicos_coinciden_con_sympy(l, m):
    from academic_core.domain.circuits.mathlab import especiales as ES
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    r = ES.armonico_esferico(l, m)
    assert r.sello.verdict == "verificado"
    th, ph = sp.symbols("theta phi")
    ref = sp.Ynm(l, m, th, ph).expand(func=True)
    for t, p in ((0.4, 0.3), (1.3, 2.0), (2.5, -1.1)):
        a = complex(mx.evaluate(r.expr, {"theta": t, "phi": p}))
        b = complex(sp.N(ref.subs({th: t, ph: p})))
        assert abs(a - b) < 1e-12, (l, m, a, b)


def test_armonico_y10_es_exacto():
    r = _calc("armonicos", {"l": 1, "m": 0})
    assert "2443/5000" not in r.exacto
    assert "π" in r.exacto and "3/4" in r.exacto
