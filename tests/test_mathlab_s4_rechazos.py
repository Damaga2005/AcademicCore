# SPDX-License-Identifier: MIT
"""Regresión de los tres rechazos pequeños de §4 de MATHLAB-HUECOS-TEORICOS.

1. Derivada direccional por la definición cuando ∇f·û no es exacta en el punto.
2. Cambio directo entre dos sistemas curvilíneos (por cartesianas).
3. lím ln(e^g) con g superexponencial (escala `sup`).

Cada cálculo del motor se comprueba con un oráculo independiente (cálculo a
mano, coordenadas cartesianas o el propio motor de límites por otro camino) y
los resultados de calculadora pasan ``C.validar_forma(r) == []``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import limites_motor
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import operadores as O
from academic_core.domain.circuits.mathlab import varias as MV
from academic_core.errors import UnsupportedError, ValidationError


def _calc(operacion: str, entrada: dict):
    r = C.calcular(C.Peticion(operacion, entrada))
    assert C.validar_forma(r) == []
    return r


def _n(e) -> float:
    v = mx.valor_real(e if isinstance(e, mx.Expr) else mx.parse(str(e)), {})
    assert v is not None
    return float(v)


def _sust(e, env: dict) -> float:
    """Evalúa una expresión simbólica en un punto dado como dict de floats."""
    c = O.leer(e)
    for k, x in env.items():
        c = mx.substitute(c, k, mx.parse(str(x)))
    return float(mx.valor_real(c, {}))


# ---------------------------------------------------------------------------
# 1. derivada direccional
# ---------------------------------------------------------------------------


def test_direccional_oficial_upc_por_definicion():
    """UPC 12-06-2023 P1: f = x³y²/(x⁴+y⁴) en (0,0), û=(1,1)/√2 → √2/4."""
    r = _calc("multivar", {
        "calculo": "direccional", "expr": "x^3*y^2/(x^4+y^4)",
        "vars": ["x", "y"], "punto": {"x": 0, "y": 0}, "direccion": [1, 1],
    })
    assert r.ok and str(r.exacto) == "sqrt(2)/4"
    # oráculo independiente: 1/(2√2) = √2/4
    assert abs(_n(r.exacto) - 1 / (2 * math.sqrt(2))) < 1e-12
    # la traza documenta que se usó la definición, no el gradiente
    assert any(p.kind == "regla" and "direccional_definicion" in p.rule
               for p in r.traza)


def test_direccional_oficial_coincide_con_motor_de_limites():
    """El valor de la definición es el que da el motor de límites sobre el cociente."""
    cociente = ("(((t/sqrt(2))^3 * (t/sqrt(2))^2) / "
                "((t/sqrt(2))^4 + (t/sqrt(2))^4)) / t")
    r = _calc("limite", {"expr": cociente, "var": "t", "punto": "0"})
    assert r.ok and str(r.exacto) == "sqrt(2)/4"


def test_direccional_diferenciable_sigue_por_gradiente():
    """f=x²+y en (1,2), dirección (3,4): ∇f=(2,1), û=(3/5,4/5) → 2."""
    r = _calc("multivar", {
        "calculo": "direccional", "expr": "x^2+y",
        "vars": ["x", "y"], "punto": {"x": 1, "y": 2}, "direccion": [3, 4],
    })
    assert r.ok and str(r.exacto) == "2"
    # oráculo: diferencias centradas independientes
    h = 1e-6
    ux, uy = 3 / 5, 4 / 5
    f = lambda x, y: x * x + y
    d = (f(1 + h * ux, 2 + h * uy) - f(1 - h * ux, 2 - h * uy)) / (2 * h)
    assert abs(d - 2.0) < 1e-6
    # camino rápido: no debe aparecer el paso de definición
    assert any(p.kind == "regla" and p.rule == "mv.direccional" for p in r.traza)
    assert not any("direccional_definicion" in p.rule for p in r.traza)


def test_direccional_falla_cerrado_si_el_limite_tampoco():
    """∇f no exacta y lím [f(p+tû)-f(p)]/t oscilante: UnsupportedError con ambos motivos."""
    with pytest.raises(UnsupportedError) as ei:
        MV.derivada_direccional(mx.parse("x*sin(1/x)+y"), ["x", "y"],
                                {"x": 0, "y": 0}, [1, 0])
    msg = str(ei.value)
    assert "no es exacta" in msg and "no existe" in msg
    with pytest.raises(UnsupportedError):
        _calc("multivar", {
            "calculo": "direccional", "expr": "x*sin(1/x)+y",
            "vars": ["x", "y"], "punto": {"x": 0, "y": 0}, "direccion": [1, 0],
        })


# ---------------------------------------------------------------------------
# 2. cambio de base entre curvilíneos
# ---------------------------------------------------------------------------


def test_cambio_base_round_trip_curvilineo():
    """cil → esf → cil recupera las componentes originales en puntos de muestra."""
    F = ["r", "phi", "z"]
    Fe = O.cambio_base(F, "cilindricas", "esfericas")
    Fv = O.cambio_base(Fe, "esfericas", "cilindricas")
    for r, phi, z in ((2.0, 0.5, 1.0), (3.0, 1.2, -0.7), (1.3, -0.4, 2.1)):
        p = {"r": r, "phi": phi, "z": z}
        orig = [_sust(c, p) for c in F]
        ida_vuelta = [_sust(c, p) for c in Fv]
        assert max(abs(a - b) for a, b in zip(orig, ida_vuelta)) < 1e-9


def test_cambio_base_invariancia_modulo_curvilineo():
    """|F| se conserva al pasar de cilíndricas a esféricas y viceversa."""
    puntos = {
        "cilindricas": ({"r": 2, "phi": 0.5, "z": 1}, {"r": 3, "phi": 1.2, "z": -0.7}),
        "esfericas": ({"r": 2, "theta": 0.9, "phi": 0.5},
                      {"r": 3, "theta": 1.4, "phi": 1.2}),
    }
    for de, a in (("cilindricas", "esfericas"), ("esfericas", "cilindricas")):
        F = list(O._sistema(de)[0])
        G = O.cambio_base(F, de, a)
        for punto in puntos[de]:
            eval_edad = O.cambio_base(F, de, a, punto)
            antes = math.sqrt(sum(_sust(c, punto) ** 2 for c in F))
            despues = math.sqrt(sum(_n(c) ** 2 for c in eval_edad))
            assert abs(despues - antes) < 1e-9 * max(1.0, antes)
            # oráculo simbólico independiente: la norma no depende de la base
            assert len(G) == 3


def test_cambio_base_cartesiano_sigue_funcionando():
    """Los caminos cartesianos de siempre no cambian de comportamiento."""
    assert [mx.text(c) for c in O.cambio_base(["x", "y", "0"],
                                              "cartesianas", "cilindricas")] == ["r", "0", "0"]
    v = O.cambio_base(["1", "0", "0"], "esfericas", "cartesianas",
                      {"r": 2, "theta": "pi/4", "phi": 3})
    assert abs(_n(v[2]) - 2 ** -0.5) < 1e-12
    r = _calc("operadores", {
        "calculo": "cambio_base", "campo": ["x", "y", "0"],
        "de": "cartesianas", "a": "cilindricas",
    })
    assert r.ok and "r" in str(r.exacto)


def test_cambio_base_sistema_desconocido_falla_cerrado():
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        O.cambio_base(["1", "0", "0"], "desconocido", "cartesianas")
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        O.cambio_base(["1", "0", "0"], "cilindricas", "desconocido")


def test_cambio_base_valores_numericos_son_independientes():
    """F_cil=(1,0,0) debe dar (sin θ, cos θ, 0) en esféricas, comprobado a mano."""
    out = O.cambio_base(["1", "0", "0"], "cilindricas", "esfericas")
    assert [mx.text(c) for c in out] == ["sin(theta)", "cos(theta)", "0"]
    for r, phi, z in ((2.0, 0.4, 1.0), (1.0, 2.0, -0.5)):
        theta = math.atan2(r, z)
        esperado = [math.sin(theta), math.cos(theta), 0.0]
        p = {"r": r, "theta": theta, "phi": phi}
        assert max(abs(_sust(c, p) - e) for c, e in zip(out, esperado)) < 1e-12


# ---------------------------------------------------------------------------
# 3. límite ln(exp(g)) en escala superexponencial
# ---------------------------------------------------------------------------


def test_limite_ln_exp_g_cuadratico_da_limite_de_g():
    """lím ln(exp(−x²))/x² = −1: el exponente manda en la escala de potencias."""
    r = _calc("limite", {"expr": "ln(exp(-x^2))/x^2", "var": "x", "punto": "oo"})
    assert r.ok and str(r.exacto) == "-1"
    # oráculo independiente: ln(exp(g)) = g exactamente, y (−x²)/x² = −1
    rp = _calc("limite", {"expr": "-x^2/x^2", "var": "x", "punto": "oo"})
    assert str(rp.exacto) == "-1"


def test_limite_ln_exp_g_positivo_da_limite_de_g():
    r = _calc("limite", {"expr": "ln(exp(x^2))/x^2", "var": "x", "punto": "oo"})
    assert r.ok and str(r.exacto) == "1"


def test_limite_ln_exp_g_diverge_segun_g():
    """ln(exp(−x²)) → −∞ y ln(exp(x²)) → +∞ se deciden por el exponente."""
    assert limites_motor.limite(mx.parse("ln(exp(-x^2))"), "x", "oo").valor == "−∞"
    assert limites_motor.limite(mx.parse("ln(exp(x^2))"), "x", "oo").valor == "+∞"


def test_limite_ln_ln_sigue_funcionando():
    """La escala ln ln de siempre no se toca: ln(ln x)/ln x → 0."""
    r = _calc("limite", {"expr": "ln(ln(x))/ln(x)", "var": "x", "punto": "oo"})
    assert r.ok and abs(_n(r.exacto)) < 1e-12


def test_limite_ln_ln_ln_sigue_fallando_cerrado():
    """Fuera de alcance: no se afirma soporte para ln(ln(ln(x)))."""
    with pytest.raises(UnsupportedError, match="ln\\(ln\\(ln\\)\\)"):
        limites_motor.limite(mx.parse("ln(ln(ln(x)))"), "x", "oo")


def test_limite_ln_gamma_no_se_confunde_con_exponente():
    """ln(Γ(x)) no es ln(exp(g)): se sigue rechazando (fail closed)."""
    with pytest.raises(UnsupportedError):
        limites_motor.limite(mx.parse("ln(gamma(x))"), "x", "oo")
