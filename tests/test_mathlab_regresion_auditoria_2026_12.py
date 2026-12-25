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

import math

import pytest
import sympy as sp

from academic_core.domain.circuits.mathlab import contrato as C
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
    from academic_core.domain.circuits.mathlab import analisis_complejo as CP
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


def test_contorno_falla_cerrado_con_denominador_no_polinomico():
    with pytest.raises(UnsupportedError):
        _calc("integral_contorno", {"expr": "1/(sin(z)+2)", "radio": 1.0})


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


# ================================================================ 2.ª tanda
# Defectos abiertos cerrados después de la auditoría (2026-12-07, segunda
# pasada). Oráculos: SymPy (residuos, series) y mpmath (integral de contorno
# por cuadratura), que no comparten código con el motor.

def _contorno_mpmath(expr, centro, radio):
    mp = pytest.importorskip("mpmath")
    f = sp.lambdify(z, sp.sympify(expr.replace("^", "**")), "mpmath")
    c = complex(sp.N(sp.sympify(centro.replace("i", "I"))))
    return complex(mp.quad(lambda t: f(c + radio * mp.e ** (1j * t)) * 1j * radio
                           * mp.e ** (1j * t), [0, mp.pi / 2, mp.pi, 3 * mp.pi / 2, 2 * mp.pi]))


@pytest.mark.parametrize("expr, centro, radio, veredicto", [
    ("1/(z^2+z+1)", "0", 2.0, "verificado"),
    ("exp(z)/(z^2+z+1)", "0", 2.0, "verificado"),
    ("1/(z^2+2)", "i", 1.0, "verificado"),           # solo i·√2 dentro
    ("exp(z)/(z^2+2)^2", "i", 1.0, "verificado"),    # polo doble irracional
    ("1/((z^2+z+1)*(z-3))", "0", 2.0, "verificado"),
    ("1/(z^3-2)", "0", 2.0, "verificado"),           # factor de grado 3, todo dentro
    ("z^3/(z^4+1)", "0", 2.0, "verificado"),
    ("1/(z^3-2)", "1", 0.5, "solo_numerico"),        # una sola raíz de z³−2 dentro
    ("z^2/(z^3-z-1)", "0", 1.0, "solo_numerico"),
    ("exp(z)/(z^3-2)", "0", 2.0, "solo_numerico"),   # exp de una raíz cúbica
    ("1/((z^2+2)*(z^3-2))", "i", 1.0, "solo_numerico"),
])
def test_contorno_en_polos_algebraicos(expr, centro, radio, veredicto):
    r = _calc("integral_contorno", {"expr": expr, "centro": centro, "radio": radio})
    assert r.sello.verdict == veredicto
    assert (r.exacto is None) == (veredicto == "solo_numerico")
    if veredicto == "solo_numerico":
        assert r.error_acotado is not None
    assert abs(complex(r.aproximado) - _contorno_mpmath(expr, centro, radio)) < 1e-9


@pytest.mark.parametrize("expr, polo", [
    ("1/(z^2+2)", "i*sqrt(2)"),
    ("1/(z^2+2)^2", "i*sqrt(2)"),
    ("1/(z^2-2)", "sqrt(2)"),
    ("exp(z)/(z^2+z+1)", "-1/2+i*sqrt(3)/2"),
    ("z^2/(z^3-2)", "2^(1/3)"),
])
def test_residuo_en_polo_algebraico_coincide_con_sympy(expr, polo):
    r = _calc("residuo", {"expr": expr, "polo": polo})
    assert r.sello.verdict == "verificado" and r.exacto is not None
    ref = complex(sp.N(sp.residue(sp.sympify(expr.replace("^", "**")), z,
                                  sp.sympify(polo.replace("i", "I").replace("^", "**")))))
    assert abs(complex(r.aproximado) - ref) < 1e-12


def test_laurent_en_polo_irracional():
    from academic_core.domain.circuits.mathlab import analisis_complejo as CP
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    r = CP.serie_laurent("1/(z^2+2)", "z", "i*sqrt(2)", 1, 3)
    assert r.sello.verdict == "verificado"
    f, z0 = 1 / (z**2 + 2), sp.I * sp.sqrt(2)
    tiene = {t.potencia: complex(mx.evaluate(t.coeficiente, {}))
             for t in r.parte_principal + r.parte_analitica}
    for k in range(-1, 4):
        assert abs(tiene.get(k, 0) - _coef_sympy(f, z0, k)) < 1e-12, k


@pytest.mark.parametrize("texto, n", [("sin(_u)/_u^4", 3), ("sin(_u)", 3),
                                      ("cos(_u)/_u^3", 5), ("tan(_u)", 4),
                                      ("(sin(_u)-_u)/_u^3", 3), ("exp(sin(_u))", 6)])
def test_serie_del_limite_no_rellena_el_ultimo_coeficiente(texto, n):
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    u = sp.symbols("_u")
    serie = limites_motor._laurent(mx.parse(texto), n)
    assert len(serie.c) == n
    f = sp.sympify(texto.replace("^", "**"), locals={"_u": u})
    ref = sp.series(f, u, 0, serie.m + n + 1).removeO()
    for i, c in enumerate(serie.c):
        assert sp.nsimplify(ref.coeff(u, serie.m + i)) == sp.nsimplify(mx.text(c)), (i, c)


def test_bayes_no_confunde_evidencia_con_hipotesis():
    r = _calc("probabilidad", pulido.MUESTRAS["probabilidad"])
    assert "P(B | B)" not in str(r.exacto)
    with pytest.raises(ValidationError):
        _calc("probabilidad", {**pulido.MUESTRAS["probabilidad"], "evidencia": "A"})


@pytest.mark.parametrize("integrando", ["ln(x+3)/sin(x)", "1/x", "exp(x)/x^2"])
def test_integral_divergente_da_el_veredicto_y_no_justifica_con_continuidad(integrando):
    r = _calc("integrar", {"integrando": integrando, "var": "x", "desde": "0", "hasta": "1"})
    assert str(r.exacto).startswith("diverge") and r.aproximado is None
    assert "DIVERGE" in r.sello.detail
    assert not any("f continua" in (p.why or "") for p in r.traza.steps)


def test_bessel_es_aproximacion_con_cota_comprobada():
    mp = pytest.importorskip("mpmath")
    from academic_core.domain.circuits.mathlab import especiales as ES
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    r = _calc("bessel", {"n": 1, "k": 4})
    assert "≈" in r.exacto and "=" not in r.exacto.split("≈")[0]
    assert "resto" in r.exacto and r.sello.verdict == "verificado"
    e = ES.bessel_j(1, k_terminos=4)
    for x in (0.5, 1.0, 3.0):
        cota = (x / 2) ** 9 / (math.factorial(4) * math.factorial(5))
        assert abs(float(mx.valor_real(e.expr, {"x": x})) - float(mp.besselj(1, x))) <= cota


# ---------------------------------------------------------------- multiple

@pytest.mark.parametrize("expr, limites, oficial", [
    ("x^2", [["z", "-sqrt(x^2+y^2)", "sqrt(x^2+y^2)"],
             ["y", "-sqrt(4-x^2)", "sqrt(4-x^2)"], ["x", -2, 2]], 64 * sp.pi / 5),
    ("sqrt(x^2+y^2)", [["y", "0", "sqrt(1-x^2)"], ["x", 0, 1]], sp.pi / 6),
    ("exp(-(x^2+y^2))", [["y", "-sqrt(9-x^2)", "0"], ["x", -3, 3]],
     sp.pi / 2 * (1 - sp.exp(-9))),
])
def test_polares_automaticas_en_disco_cartesiano(expr, limites, oficial):
    r = _calc("multiple", {"calculo": "iterada", "expr": expr, "limites": limites})
    assert r.sello.verdict == "verificado"
    assert abs(r.aproximado - float(oficial)) < 1e-12
    assert any(p.rule == "multiple.polares_automatico" for p in r.traza.steps)


@pytest.mark.parametrize("expr, limites, params, oficial", [
    ("1", [["z", "-c*sqrt(1-x^2/a^2-y^2/b^2)", "c*sqrt(1-x^2/a^2-y^2/b^2)"],
           ["y", "-b*sqrt(1-x^2/a^2)", "b*sqrt(1-x^2/a^2)"], ["x", "-a", "a"]],
     ["a", "b", "c"], "4/3*pi*a*b*c"),
    ("x^2", [["y", "-b*sqrt(1-x^2/a^2)", "b*sqrt(1-x^2/a^2)"], ["x", "-a", "a"]],
     ["a", "b"], "1/4*pi*a^3*b"),
])
def test_integral_con_parametros_positivos(expr, limites, params, oficial):
    """Oráculo: SciPy integra la región ORIGINAL (sin el cambio de escala del
    motor) para dos juegos de parámetros y se compara con la fórmula del motor.
    (SymPy con a, b, c simbólicos tarda decenas de minutos en el elipsoide.)"""
    integrate = pytest.importorskip("scipy.integrate")
    r = _calc("multiple", {"calculo": "iterada", "expr": expr, "limites": limites,
                           "parametros": params})
    assert r.sello.verdict == "verificado" and r.exacto == oficial
    X, Y, Z = sp.symbols("x y z")
    pa = sp.symbols(" ".join(params), positive=True)
    pa = pa if isinstance(pa, tuple) else (pa,)
    loc = {**{str(p): p for p in pa}, "x": X, "y": Y, "z": Z, "pi": sp.pi}
    leer = lambda t: sp.sympify(str(t).replace("^", "**"), locals=loc)  # noqa: E731
    formula = leer(oficial)
    for valores in ((2.0, 3.0, 5.0), (0.7, 1.3, 2.2)):
        sub = dict(zip(pa, valores))
        f = sp.lambdify((Z, Y, X), leer(expr).subs(sub), "math")
        lims = [(sp.lambdify((Y, X), leer(lo).subs(sub), "math"),
                 sp.lambdify((Y, X), leer(hi).subs(sub), "math")) for _, lo, hi in limites]
        if len(limites) == 3:
            (zl, zh), (yl, yh), (xl, xh) = lims
            ref, _ = integrate.tplquad(f, xl(0, 0), xh(0, 0), lambda x: yl(0, x),
                                       lambda x: yh(0, x), lambda x, y: zl(y, x),
                                       lambda x, y: zh(y, x), epsabs=1e-11, epsrel=1e-11)
        else:
            g = sp.lambdify((Y, X), leer(expr).subs(sub), "math")
            (yl, yh), (xl, xh) = lims
            ref, _ = integrate.dblquad(g, xl(0, 0), xh(0, 0), lambda x: yl(0, x),
                                       lambda x: yh(0, x), epsabs=1e-12, epsrel=1e-12)
        assert abs(float(formula.subs(sub)) - ref) < 1e-7 * max(1.0, abs(ref))


def test_parametros_no_declarados_siguen_rechazandose():
    with pytest.raises(ValidationError, match="parametros"):
        _calc("multiple", {"calculo": "iterada", "expr": "1",
                           "limites": [["y", 0, "h"], ["x", 0, "R"]]})


@pytest.mark.parametrize("expr, limites", [
    ("x^2*sqrt(x^2+y^2)", [["y", -1, 1], ["x", -1, 1]]),
    ("x^2*sqrt(x^2+y^2)", [["y", -1, 2], ["x", -1, 1]]),
    ("sqrt(abs(x*y)+x^2+1)", [["y", -1, 1], ["x", -1, 1]]),
])
def test_error_estimado_no_es_optimista(expr, limites):
    """Oráculo: SciPy (QUADPACK) con los cuadrantes partidos en los ejes, donde
    el integrando no es derivable; mucho más preciso que la cota que se mide."""
    integrate = pytest.importorskip("scipy.integrate")
    from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas

    r = multiple_iterada_coordenadas.iterada(expr, limites)
    assert r.exacto is None and r.error_rel is not None
    X, Y = sp.symbols("x y")
    f = sp.lambdify((Y, X), sp.sympify(expr.replace("^", "**")), "math")
    (_, y0, y1), (_, x0, x1) = limites
    ref = 0.0
    for xa, xb in ((x0, 0), (0, x1)):
        for ya, yb in ((y0, 0), (0, y1)):
            ref += integrate.dblquad(f, xa, xb, ya, yb, epsabs=1e-13, epsrel=1e-13)[0]
    assert abs(r.numerico - ref) / abs(ref) <= r.error_rel


# ------------------------------------------- regiones de revolución, cónicas, Z = X + Y
_r_, _t_, _z_ = sp.symbols("r t z", real=True)


@pytest.mark.parametrize("desig, f, sym_lims", [
    (["x^2+y^2 < z^2", "0 < z < 1"], "x^2+y^2+z^2", (0, _z_, 0, 1)),
    (["1 <= x^2+y^2", "x^2+y^2 <= 4-z", "0 <= z <= 2"], "z", (1, sp.sqrt(4 - _z_), 0, 2)),
    (["x^2+y^2 <= 4", "-1 <= z", "z <= 3"], "x^2*z", (0, 2, -1, 3)),
    (["x^2+y^2 <= 1-z", "0 <= z <= 1"], "1", (0, sp.sqrt(1 - _z_), 0, 1)),
])
def test_region_revolucion_contra_sympy(desig, f, sym_lims):
    """El motor deduce los límites de las desigualdades; sympy integra en
    cilíndricas con los límites escritos a mano (oráculo independiente)."""
    r = _calc("multiple", {"calculo": "iterada", "expr": f, "region": {"desigualdades": desig}})
    assert r.ok and r.sello.verdict == "verificado"
    x, y = _r_ * sp.cos(_t_), _r_ * sp.sin(_t_)
    fs = sp.sympify(f.replace("^", "**"), locals={"x": x, "y": y, "z": _z_}) * _r_
    ri, rs, za, zb = sym_lims
    ref = sp.integrate(fs, (_r_, ri, rs), (_t_, 0, 2 * sp.pi), (_z_, za, zb))
    assert abs(r.aproximado - float(ref)) < 1e-9 * max(1.0, abs(float(ref)))


@pytest.mark.parametrize("campo, desig", [
    (["x^3", "y^3", "z^3"], ["x^2+y^2 < z^2", "0 < z < 1"]),
    (["x", "y", "z^2"], ["1 <= x^2+y^2", "x^2+y^2 <= 4-z", "0 <= z <= 2"]),
    (["x*z", "y", "1"], ["x^2+y^2 <= 4", "-1 <= z", "z <= 3"]),
])
def test_gauss_region_revolucion_frontera_automatica(campo, desig):
    """Las piezas de frontera con normal exterior las construye el motor: la suma
    de flujos coincide con ∭ div F, que sympy calcula aparte en cilíndricas."""
    r = _calc("vectorial", {"calculo": "gauss", "campo": campo,
                            "region": {"desigualdades": desig}})
    assert r.ok and r.sello.verdict == "verificado" and "coinciden" in str(r.exacto)
    X, Y, Z = sp.symbols("x y z")
    F = [sp.sympify(c.replace("^", "**")) for c in campo]
    div = sum(sp.diff(Fi, v) for Fi, v in zip(F, (X, Y, Z)))
    div = div.subs({X: _r_ * sp.cos(_t_), Y: _r_ * sp.sin(_t_), Z: _z_}) * _r_
    lims = {0: (0, _z_, 0, 1), 1: (1, sp.sqrt(4 - _z_), 0, 2), 2: (0, 2, -1, 3)}
    ri, rs, za, zb = lims[[["x^3", "y^3", "z^3"], ["x", "y", "z^2"], ["x*z", "y", "1"]].index(campo)]
    ref = float(sp.integrate(div, (_r_, ri, rs), (_t_, 0, 2 * sp.pi), (_z_, za, zb)))
    assert abs(r.aproximado - ref) < 1e-9 * max(1.0, abs(ref))


@pytest.mark.parametrize("desig", [
    ["x^2+2*y^2 <= z", "0 <= z <= 1"],        # no es de revolución
    ["x^2+y^2 <= z", "z <= 1"],               # falta la cota inferior de z
    ["x+y^2 <= 1", "0 <= z <= 1"],
])
def test_region_no_revolucion_falla_cerrado(desig):
    with pytest.raises(UnsupportedError):
        _calc("multiple", {"calculo": "iterada", "expr": "1", "region": {"desigualdades": desig}})


@pytest.mark.parametrize("f, centro, m, tipo, radio", [
    ("x^2+y^2+2*x-4*y", (-1, 2), -5, "circunferencias", "sqrt(k + 5)"),
    ("2*x^2+2*y^2-4*x+1", (1, 0), -1, "circunferencias", "sqrt((k + 1)/2)"),
    ("3*x^2+2*y^2-6*y", (0, sp.Rational(3, 2)), sp.Rational(-9, 2), "elipses", None),
    ("x^2-y^2+2*y", (0, 1), 1, "hipérbolas", None),
    ("x^2+x*y+y^2+x", (sp.Rational(-2, 3), sp.Rational(1, 3)), sp.Rational(-1, 3), "elipses", None),
])
def test_curvas_nivel_contra_sympy(f, centro, m, tipo, radio):
    """Centro = cero del gradiente y m = f(centro), calculados por sympy."""
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    X, Y = sp.symbols("x y")
    fs = sp.sympify(f.replace("^", "**"))
    sol = sp.solve([sp.diff(fs, X), sp.diff(fs, Y)], [X, Y], dict=True)[0]
    assert (sol[X], sol[Y]) == tuple(sp.nsimplify(c) for c in centro)
    assert fs.subs(sol) == m
    r = AL.curvas_nivel(f)
    assert tuple(r.centro) == tuple(sp.Rational(c) for c in (sol[X], sol[Y]))
    assert r.valor_centro == sp.Rational(fs.subs(sol))
    assert any(t == tipo for _, t in r.familias)
    assert r.radio == radio
    assert sp.expand(sp.sympify(r.forma_canonica.replace("^", "**")) - fs) == 0


def test_curvas_nivel_rechaza_no_cuadraticas():
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    for f in ("x^3+y", "x+y", "x^2+2*x*y+y^2"):     # grado 3, grado 1, sin centro
        with pytest.raises((UnsupportedError, ValidationError)):
            AL.curvas_nivel(f)


@pytest.mark.parametrize("d1, d2, media, var", [
    ([["1", "-1/2", "1/2"]], [["1", "-1/2", "1/2"]], "0", "1/6"),
    ([["exp(-x)", "0", "oo"]], [["2*exp(-2*x)", "0", "oo"]], "3/2", "5/4"),
    ([["1", "0", "1"]], [["2*x", "0", "1"]], "7/6", "1/12 + 1/18"),
])
def test_convolucion_da_momentos_de_z(d1, d2, media, var):
    """E[Z] = E[X] + E[Y] y Var Z = Var X + Var Y (independencia): identidad que
    no usa la densidad convolucionada que integra el motor."""
    r = _calc("variable_aleatoria", {"densidad": d1, "calculo": "convolucion", "densidad2": d2})
    assert r.ok and r.sello.verdict == "verificado"
    assert sp.sympify(r.exacto["E[Z]"]) == sp.sympify(media)
    assert sp.simplify(sp.sympify(r.exacto["Var(Z)"]) - sp.sympify(var)) == 0


def test_decision_bayes_modelo_desconocido_falla_cerrado():
    """Antes daba NameError (``_no`` no estaba definido en prob_basica)."""
    from academic_core.domain.circuits.mathlab import prob_basica as PB

    with pytest.raises(UnsupportedError, match="modelo continuo"):
        PB.decision_bayes_umbral({"modelo": "weibull"})


def test_region_revolucion_radio_que_cambia_de_signo():
    """x² + y² < (z − ½)²: q = z − ½ se anula dentro de [0, 1] (Sturm), así que el
    radio no puede ser ±q; el volumen ∫π(z − ½)² dz = π/12 lo da SymPy."""
    r = _calc("multiple", {"calculo": "iterada", "expr": "1",
                           "region": {"desigualdades": ["x^2+y^2 < (z-1/2)^2", "0 < z < 1"]}})
    ref = sp.integrate(sp.pi * (_z_ - sp.Rational(1, 2))**2, (_z_, 0, 1))
    assert r.ok and r.sello.verdict == "verificado"
    assert abs(r.aproximado - float(ref)) < 1e-12
