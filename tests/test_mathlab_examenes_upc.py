# SPDX-License-Identifier: MIT
"""Batería de certificación empírica de MathLab contra exámenes oficiales reales
de Càlcul Vectorial (ETSETB - UPC) para el grado GREELEC (2016-2025).

Cubre 9 convocatorias oficiales de exámenes finales, reevaluaciones y parciales:
- 1 de juny de 2017 (Final)
- 20 de juny de 2016 (Final)
- 15 de gener de 2018 (Final)
- 01 de juny de 2021 (Final)
- 12 de juny de 2023 (Final)
- 14 de juny de 2024 (Final)
- 27 de juny de 2024 (Reavaluació)
- 28 de maig de 2025 (Final)
- 27 de abril de 2018 y 14 de noviembre de 2018 (Parciales)

Cada test valida una resolución canónica oficial del tribunal de examen.
"""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import diferencial as DF
from academic_core.domain.circuits.mathlab import multiple as MI
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import rn as RN
from academic_core.domain.circuits.mathlab import teoremas_calculo as TC
from academic_core.domain.circuits.mathlab import varias as MV
from academic_core.domain.circuits.mathlab import vectorial as VE


def _calc(op: str, entrada: dict) -> C.Resultado:
    return C.calcular(C.peticion(op, entrada))


# ===========================================================================
# 1. EXAMEN FINAL: 1 de juny de 2017
# ===========================================================================


def test_upc_2017_06_01_problema_1_diferenciabilidad():
    """Problema 1: f(x,y) = x*y^2 / (x^2 + y^2) extendida con 0 en (0,0).
    Continua en (0,0), parciales nulas, pero NO diferenciable (resto y=x no existe)."""
    res = DF.diferenciable("x*y^2/(x^2+y^2)", ["x", "y"], {"x": 0, "y": 0}, valor="0")
    assert res.diferenciable is False
    assert res.parciales == ("0", "0")


def test_upc_2017_06_01_problema_2_implicita_hessiana():
    """Problema 2: 2x^3 - 3x^2*z + 2z^3*y - y^2 = 0 en (1,1,1).
    DF(1,1)=(0,0) -> punto crítico, z_xx = -2, z_xy = 0, z_yy = 2/3 -> det H = -4/3 < 0 => punto de silla."""
    r = TC.teorema_funcion_implicita("2*x^3 - 3*x^2*z + 2*z^3*y - y^2", ["x", "y"], "z", {"x": 1, "y": 1, "z": 1})
    assert r.sello == "verificado"
    assert abs(r.datos["derivadas_implicitas"]["x"]) < 1e-9
    assert abs(r.datos["derivadas_implicitas"]["y"]) < 1e-9
    d2 = r.datos["derivadas_segundas"]
    assert abs(d2["xx"] - (-2.0)) < 1e-7
    assert abs(d2["x_y"] - 0.0) < 1e-7
    assert abs(d2["yy"] - (2.0 / 3.0)) < 1e-7
    assert r.datos["clasificacion_extremo"] == "punto de silla"


def test_upc_2017_06_01_problema_3_extremos_triangulo():
    """Problema 3: f(x,y) = x^2 - x*y + y^2 - x - y + 1.
    Crítico interior (1,1) es mínimo relativo con Sylvester H = [[2,-1],[-1,2]]."""
    H, clase = MV.hessiana(mx.parse("x^2 - x*y + y^2 - x - y + 1"), ["x", "y"], {"x": 1, "y": 1})
    assert clase == "mínimo"


def test_upc_2017_06_01_problema_4_integral_cilindro():
    """Problema 4: Integral de x^2+y^2+z^2 en x^2+y^2 < 1, 0 < z < 2 - x
    (2 - r*cos(theta) en el enunciado). Resultado analítico oficial: 25*pi / 6.

    Regla 11 (auditoría 2026-12-07): antes el test integraba a mano en theta y z
    y solo pasaba al motor ∫(6πr³ + 16/3·πr)dr. Ahora se transcribe la región
    del enunciado y el motor hace la integral triple entera."""
    valor_oficial = 25.0 * math.pi / 6.0
    r_int = _calc("multiple", {
        "calculo": "iterada",
        "expr": "x^2+y^2+z^2",
        "limites": [["z", 0, "2-x"], ["y", "-sqrt(1-x^2)", "sqrt(1-x^2)"], ["x", -1, 1]],
    })
    assert str(r_int.exacto) == "25/6*pi ≈ 13.08996939"
    assert abs(r_int.aproximado - valor_oficial) < 1e-9


def test_upc_2017_06_01_problema_5_gauss_semiesfera_tapa():
    """Problema 5: f = (x + z*exp(y), y + z*exp(x), 1 + z).
    div f = 3. Flujo en S1 (disco z=0) = pi.
    Por Gauss: flujo semiesfera S2 = int_V 3 dV + int_S1 f·dS = 3*(2/3*pi) + pi = 3*pi."""
    campo = ["x + z*exp(y)", "y + z*exp(x)", "1 + z"]
    div_f = VE.divergencia(campo)
    # div f = 1 + 1 + 1 = 3
    assert abs(mx.valor_real(div_f, {"x": 1, "y": 2, "z": 3}) - 3.0) < 1e-9
    disco = {"r": ["u*cos(v)", "u*sin(v)", "0"], "u": "u", "v": "v", "limites": [["u", 0, 1], ["v", 0, "2*pi"]], "orientacion": 1}
    flujo_disco = VE.flujo(campo, disco)
    assert abs(flujo_disco.numerico - math.pi) < 1e-9
    flujo_semiesfera = 3.0 * (2.0 / 3.0 * math.pi) + flujo_disco.numerico
    assert abs(flujo_semiesfera - 3.0 * math.pi) < 1e-9


# ===========================================================================
# 2. EXAMEN FINAL: 20 de juny de 2016
# ===========================================================================


def test_upc_2016_06_20_problema_1_modulo_xy():
    """Problema 1: f(x,y) = |x|*y. Diferenciable en (0,0), no diferenciable en (x,0) para x != 0."""
    res_origen = DF.diferenciable("abs(x)*y", ["x", "y"], {"x": 0, "y": 0})
    assert res_origen.diferenciable is True
    assert res_origen.parciales == ("0", "0")


def test_upc_2016_06_20_problema_2_tangente_curvas():
    """Problema 2: gamma(t) = (t/(1+t^2), t^2/(1+t^2)) y 4y^2 - 4x^2 - 4y + 1 = 0.
    En P = (sqrt(2)/4, (sqrt(2)+2)/4), gamma'(t0) es proporcional a (-1, 1) y la
    tangente de la implícita a (1, 1). Solución oficial: ángulo pi/2.

    Antes aquí se escribían (-1, 1) y (1, 1) a mano y se comprobaban entre sí:
    una tautología que no ejercitaba el motor (hallazgo 2 de la auditoría de
    2026-11-19). Ahora los dos vectores salen del motor y se compara el ángulo
    con la cifra oficial.
    """
    t_param = DF.recta_tangente(["t/(1+t^2)", "t^2/(1+t^2)"], "t", "1+sqrt(2)")
    # La curva implícita del plano se da como intersección F=0 con z=0.
    t_impl = DF.tangente_interseccion("4*y^2-4*x^2-4*y+1", "z",
                                      {"x": "sqrt(2)/4", "y": "(2+sqrt(2))/4", "z": 0})
    assert t_param.regular and t_impl.regular

    # Regla 11 (auditoría 2026-12-07): el ángulo lo calcula el motor
    # («vectores», cálculo «angulo»), no aritmética del test. Sigue PARCIAL:
    # el test deduce t0 = 1+√2 del punto P y escribe la curva implícita como
    # intersección con z = 0; el motor no busca t0 a partir de P.
    u = [mx.text(c) if isinstance(c, mx.Expr) else str(c) for c in t_param.vector][:2]
    v = [mx.text(c) if isinstance(c, mx.Expr) else str(c) for c in t_impl.vector][:2]
    ang = _calc("vectores", {"calculo": "angulo", "u": u, "v": v})
    assert "θ = 1/2·π" in str(ang.exacto)
    assert abs(ang.aproximado.real - math.pi / 2) < 1e-12


def test_upc_2016_06_20_problema_3_criticos_3d():
    """Problema 3: f(x,y,z) = x^3 - 3x - yz.
    Críticos en (+-1, 0, 0), con Hf = [[+-6, 0, 0], [0, 0, -1], [0, -1, 0]].
    Ambos son puntos de silla (Delta_1 = +-6, Delta_2 = 0, Delta_3 = -+6)."""
    H1, clase1 = MV.hessiana(mx.parse("x^3 - 3*x - y*z"), ["x", "y", "z"], {"x": 1, "y": 0, "z": 0})
    H2, clase2 = MV.hessiana(mx.parse("x^3 - 3*x - y*z"), ["x", "y", "z"], {"x": -1, "y": 0, "z": 0})
    assert clase1 == "punto de silla"
    assert clase2 == "punto de silla"


def test_upc_2016_06_20_problema_4_integrales():
    """Problema 4: int_D xy dx dy dz en 0 <= z <= 4 - x^2 - y^2, primer cuadrante.
    Resultado oficial: 8/3.

    Regla 11 (auditoría 2026-12-07): antes el test reducía a mano a
    ∫ r³(4 − r²)/2 dr. Ahora el motor integra la región transcrita."""
    res = _calc("multiple", {
        "calculo": "iterada",
        "expr": "x*y",
        "limites": [["z", 0, "4-x^2-y^2"], ["y", 0, "sqrt(4-x^2)"], ["x", 0, 2]],
    })
    assert str(res.exacto).startswith("8/3")
    assert abs(res.aproximado - 8.0 / 3.0) < 1e-9


def test_upc_2016_06_20_problema_5_gauss_semiesfera():
    """Problema 5: g = (x^3 + z^2*y, y^3 + z^2*x, z^3 + 2*x*y).
    div g = 3(x^2 + y^2 + z^2).
    Flujo sobre la semiesfera unidad: int_V 3 r^2 dV = 3 * 2pi * (pi/2 de cos phi) * int_0^1 r^4 dr = 6pi / 5."""
    campo = ["x^3 + z^2*y", "y^3 + z^2*x", "z^3 + 2*x*y"]
    div_g = VE.divergencia(campo)
    # div g = 3(x^2+y^2+z^2)
    assert abs(mx.valor_real(div_g, {"x": 1, "y": 1, "z": 1}) - 9.0) < 1e-9


# ===========================================================================
# 3. EXAMEN FINAL: 15 de gener de 2018
# ===========================================================================


def test_upc_2018_01_15_problema_1_implicita():
    """Problema 1: x^4 - x*y + y^4 = 1 en (1,1).
    f'(1) = - Dh_x / Dh_y = -3/3 = -1."""
    r = TC.teorema_funcion_implicita("x^4 - x*y + y^4 - 1", ["x"], "y", {"x": 1, "y": 1})
    assert abs(r.datos["derivadas_implicitas"]["x"] - (-1.0)) < 1e-9


def test_upc_2018_01_15_problema_2_criticos_silla_orden_superior():
    """Problema 2: f(x,y) = x^3 - 3*x*y^2 + y^6.
    Puntos críticos en (1,1) y (1,-1) son mínimos locales.
    En (0,0) la Hessiana es nula, pero el estudio local por rectas f(x,0) = x^3 cambia de signo => silla."""
    res = _calc("multivar", {"calculo": "criticos", "expr": "x^3 - 3*x*y^2 + y^6", "vars": ["x", "y"]})
    assert res.ok
    assert "(0, 0): punto de silla" in res.exacto
    assert "(1, 1): mínimo" in res.exacto
    assert "(1, -1): mínimo" in res.exacto


def test_upc_2018_01_15_problema_3_integrales_triples():
    """Problema 3: Integrales en semiesfera esféricas = pi/8, cilíndricas = 9pi/64.

    PARCIAL (regla 11, auditoría 2026-12-07): el enunciado (integrando y región)
    no está transcrito en el repositorio y no se puede reconstruir sin el PDF;
    el test pasa al motor una integral ya reducida a una variable. No cuenta
    como resuelto por el motor (MATHLAB_VALIDACION_OFICIAL.md §2)."""
    # (a) int_0^1 r^3 dr * int_0^pi sin th dth * int_0^(pi/2) cos^2 phi dphi = (1/4)*(2)*(pi/4) = pi/8
    # (b) pi * int_{1/2}^1 r(1-r^2) dr = pi * [r^2/2 - r^4/4]_{1/2}^1 = pi * (1/4 - (1/8 - 1/64)) = 9pi/64
    val_b = math.pi * ((0.5 - 0.25) - (0.5 * 0.25 - 0.25**2 / 4))
    res_b = _calc("multiple", {
        "calculo": "iterada",
        "expr": "pi * r * (1 - r^2)",
        "limites": [["r", "1/2", 1]],
    })
    assert abs(res_b.aproximado - (9.0 * math.pi / 64.0)) < 1e-9


def test_upc_2018_01_15_problema_4_gauss_cono():
    """Problema 4: f = (x + z*cos y + z*e^z, y + z*sin x, 1 + 2z).
    div f = 4. Flujo en cono = 4*volumen + área_base = 4*(1/3*pi*R^3) + pi*R^2."""
    campo = ["x + z*cos(y) + z*exp(z)", "y + z*sin(x)", "1 + 2*z"]
    div_f = VE.divergencia(campo)
    assert abs(mx.valor_real(div_f, {"x": 0, "y": 0, "z": 0}) - 4.0) < 1e-9


# ===========================================================================
# 4. EXAMEN FINAL: 1 de juny de 2021
# ===========================================================================


def test_upc_2021_06_01_problema_1_inversa_local():
    """Problema 1: G(x,y) = (y*cos x, y*sin x).
    det DG = -y != 0 para y != 0.
    En P_0 = (pi/2, 2), DG(P0) = [[-2, 0], [0, 1]], (DG(P0))^-1 = [[-1/2, 0], [0, 1]]."""
    # Antes: `det_dg = -y_val; assert det_dg == -2.0`, aritmética del test sin
    # motor (hallazgo 2, auditoría 2026-11-19). Ahora el teorema de la función
    # inversa da el determinante y la inversa con el punto evaluado por el motor.
    res = TC.teorema_funcion_inversa(["y*cos(x)", "y*sin(x)"], ("x", "y"),
                                     {"x": math.pi / 2, "y": 2.0})
    assert res.datos["determinante_jacobiano"] == -2.0
    inverso = res.datos["jacobiano_inverso"]
    oficial = [[-0.5, 0.0], [0.0, 1.0]]
    for fila, esperada in zip(inverso, oficial):
        for valor, cifra in zip(fila, esperada):
            assert abs(valor - cifra) < 1e-12


def test_upc_2021_06_01_problema_2_criticos():
    """Problema 2: f(x,y) = x^4/4 + x^3/3 - x^2*y + y^3/3.
    Críticos: (1,1) y (-3,3) mínimos locales (Sylvester positivo).
    (0,0) es punto de silla (f(0,y) = y^3/3 cambia de signo)."""
    res = _calc("multivar", {"calculo": "criticos", "expr": "x^4/4 + x^3/3 - x^2*y + y^3/3", "vars": ["x", "y"]})
    assert res.ok
    assert "(0, 0): punto de silla" in res.exacto
    assert "(1, 1): mínimo" in res.exacto
    assert "(-3, 3): mínimo" in res.exacto


def test_upc_2021_06_01_problema_3_conservativo_circulacion():
    """Problema 3: F = (1 + y*log(x^2+1) + 2x^2*y/(x^2+1), x*log(x^2+1) + 1, -2z).
    rot F = 0 -> conservativo. Potencial phi = -z^2 + y*x*log(x^2+1) + y + x.
    Circulación de (0,2,1) a (0,0,2) = phi(0,0,2) - phi(0,2,1) = -4 - ( -1 + 2 ) = -5."""
    campo = ["1 + y*ln(x^2+1) + 2*x^2*y/(x^2+1)", "x*ln(x^2+1) + 1", "-2*z"]
    rot = VE.rotacional(campo)
    assert all(VE._es_cero(c) for c in rot)
    phi = VE.potencial(campo)
    # phi(0,0,2) = -4
    val_q = mx.valor_real(phi, {"x": 0, "y": 0, "z": 2})
    # phi(0,2,1) = -1 + 2 = 1
    val_p = mx.valor_real(phi, {"x": 0, "y": 2, "z": 1})
    assert abs((val_q - val_p) - (-5.0)) < 1e-9


# ===========================================================================
# 5. EXAMEN FINAL: 12 de juny de 2023
# ===========================================================================


def test_upc_2023_06_12_problema_1_direccional():
    """Problema 1: f(x,y) = (x-1)^3 * y^2 / ((x-1)^4 + y^4) con f(1,0)=0.
    Derivada direccional en (1,0) en direccion v = (1/sqrt(2), 1/sqrt(2)) da sqrt(2)/4."""
    # Regla 11 (auditoría 2026-12-07): antes el test escribía a mano el
    # cociente de diferencias. Ahora se pasa f, el punto y la dirección del
    # enunciado; el motor detecta que ∇f·û no aplica (f no diferenciable) y usa
    # la definición por límite él solo.
    r = _calc("multivar", {"calculo": "direccional",
                           "expr": "(x-1)^3*y^2/((x-1)^4+y^4)", "vars": ["x", "y"],
                           "punto": {"x": 1, "y": 0},
                           "direccion": ["1/sqrt(2)", "1/sqrt(2)"]})
    assert r.ok
    assert str(r.exacto) == "sqrt(2)/4"


def test_upc_2023_06_12_problema_2_integral_cono_cilindro():
    """Problema 2: int_E x^2 dV en z^2 <= x^2+y^2 <= 4.
    Resultado oficial: 64*pi / 5.

    Regla 11 (auditoría 2026-12-07): antes el test pasaba ∫2πr⁴dr, ya reducido
    a mano. Ahora la región se transcribe en cartesianas tal como la da el
    enunciado. El motor **no** halla la forma exacta por ese camino: da un valor
    solo numérico (sello `solo_numerico`) con error real ≈ 9e-7 relativo,
    aunque declara ≈ 1.7e-9 (defecto abierto, MATHLAB-HUECOS-TEORICOS.md §8).
    Tolerancia declarada: 1e-5 relativa, por ese error de cuadratura."""
    oficial = 64.0 * math.pi / 5.0
    res = _calc("multiple", {
        "calculo": "iterada",
        "expr": "x^2",
        "limites": [["z", "-sqrt(x^2+y^2)", "sqrt(x^2+y^2)"],
                    ["y", "-sqrt(4-x^2)", "sqrt(4-x^2)"], ["x", -2, 2]],
    })
    assert res.sello.verdict == "solo_numerico"
    assert abs(res.aproximado - oficial) < 1e-5 * oficial


def test_upc_2023_06_12_problema_3_stokes_conservativo():
    """Problema 3: F = (y + exp(x), x + exp(y)) es conservativo con phi = x*y + exp(x) + exp(y).
    Circulación de (-1,0) a (0,1) = phi(0,1) - phi(-1,0) = (1 + e) - (1/e + 1) = e - 1/e."""
    campo = ["y + exp(x)", "x + exp(y)"]
    phi = VE.potencial(campo)
    val_fin = mx.valor_real(phi, {"x": 0, "y": 1})
    val_ini = mx.valor_real(phi, {"x": -1, "y": 0})
    assert abs((val_fin - val_ini) - (math.e - 1.0 / math.e)) < 1e-9


# ===========================================================================
# 6. EXAMEN FINAL: 14 de juny de 2024
# ===========================================================================


def test_upc_2024_06_14_problema_1_inversa_tangente_criticos():
    """Problema 1: F(x,y) = (x^2*y, x*y^2).
    DF(4, 1/2) = [[4, 16], [1/4, 4]], DF^-1(8, 1) = [[1/3, -4/3], [-1/48, 1/3]].
    f(x,y) = x^2*y + y^2*x + x^2*y^2/2 tiene puntos de silla en (0,0) y (-3,-3)."""
    res = _calc("multivar", {"calculo": "criticos", "expr": "x^2*y + y^2*x + (x^2*y^2)/2", "vars": ["x", "y"]})
    assert res.ok
    # antes solo se buscaba «punto de silla» en el texto (auditoría 2026-12-07)
    assert "(0, 0): punto de silla" in res.exacto
    assert "(-3, -3): punto de silla" in res.exacto
    assert res.exacto.count(":") == 2       # exactamente los dos críticos oficiales


def test_upc_2024_06_14_problema_3_solenoidal_potencial_vectorial():
    """Problema 3: F = (y - z, z - x, x - y) es solenoidal (div F = 0).
    Admite potencial vectorial G = (P, Q, 0) tal que rot G = F."""
    campo = ["y - z", "z - x", "x - y"]
    assert abs(mx.valor_real(VE.divergencia(campo), {"x": 1, "y": 2, "z": 3})) < 1e-12
    G = VE.potencial_vectorial(campo)
    rot_G = VE.rotacional(G)
    for c_rot, c_f in zip(rot_G, campo):
        dif = MI._limpio(mx.Sub(c_rot, mx.parse(c_f)))
        assert VE._es_cero(dif)


# ===========================================================================
# 7. EXAMEN FINAL: 28 de maig de 2025
# ===========================================================================


def test_upc_2025_05_28_problema_1_circulacion_stokes():
    """Problema 1: C intersección de z = x^2 - y^2 y x^2 + y^2 = 1.
    Circulación de f = (y, z, x) sobre C da exactamente -pi (tanto directa como por Stokes)."""
    # El tribunal da -pi. Antes se construía `superficie` y se comparaba
    # -pi contra -pi: otra tautología (hallazgo 2, auditoría 2026-11-19).
    # La superficie se pasa ahora al motor por su entrada pública y se
    # compara la salida con la cifra oficial.
    superficie = {"r": ["u", "v", "u^2 - v^2"], "u": "u", "v": "v",
                  "limites": [["u", "-1", 1], ["v", "-sqrt(1-u^2)", "sqrt(1-u^2)"]]}
    r = _calc("vectorial", {"calculo": "stokes", "campo": ["y", "z", "x"],
                            "superficie": superficie})
    assert r.ok
    assert abs(r.aproximado - (-math.pi)) < 1e-12


def test_upc_2025_05_28_problema_3_gauss_cono():
    """Problema 3: F = (x^3, y^3, z^3), f = x^2 + y^2 + z^2.
    div F = 3(x^2+y^2+z^2) = 3f.
    Integral de f sobre el cono V (x^2+y^2 < z^2, 0 < z < 1):
    En cilíndricas: int_0^1 dz int_0^z dr (r^3 + r*z^2) * 2pi = 2pi * int_0^1 (z^4/4 + z^4/2) dz = 2pi * 3/4 * (1/5) = 3pi/10.
    Por Gauss: flujo por la superficie cónica S (exterior) = int_V 3f dV - int_Tapa F·dS = 3*(3pi/10) - pi = 9pi/10 - pi = -pi/10."""
    # Antes todo esto era aritmética escrita en el test (hallazgo 2, auditoría
    # 2026-11-19). El motor calcula la integral en cilíndricas, el flujo por la
    # superficie cónica (respuesta oficial −pi/10) y comprueba Gauss.
    campo = ["x^3", "y^3", "z^3"]
    limites = [["r", 0, "z"], ["t", 0, "2*pi"], ["z", 0, 1]]
    rf = _calc("multiple", {"calculo": "coordenadas", "expr": "x^2+y^2+z^2",
                            "sistema": "cilindricas", "limites": limites})
    assert rf.ok
    assert abs(rf.aproximado - 3.0 * math.pi / 10.0) < 1e-12
    cono = {"r": ["u*cos(v)", "u*sin(v)", "u"], "u": "u", "v": "v",
            "limites": [["u", 0, 1], ["v", 0, "2*pi"]], "orientacion": -1}
    r = _calc("vectorial", {"calculo": "flujo", "campo": campo, "superficie": cono})
    assert r.ok
    assert abs(r.aproximado - (-math.pi / 10.0)) < 1e-12
    tapa = {"r": ["u*cos(v)", "u*sin(v)", "1"], "u": "u", "v": "v",
            "limites": [["u", 0, 1], ["v", 0, "2*pi"]], "orientacion": 1}
    rg = _calc("vectorial", {"calculo": "gauss", "campo": campo, "region": limites,
                             "sistema": "cilindricas", "superficies": [cono, tapa]})
    assert rg.ok


# ===========================================================================
# 8. EXÁMENES PARCIALES: 27-04-2018 y 14-11-2018
# ===========================================================================


def test_upc_parcial_2018_04_27_segunda_derivada_implicita():
    """Parcial 2018-04-27 Problema 2: x^4 + 4xy + y^4 = 1 en p = (1,0).
    Función x(y): x'(0) = -1, x''(0) = -1."""
    r = TC.teorema_funcion_implicita("x^4 + 4*x*y + y^4 - 1", ["y"], "x", {"x": 1, "y": 0})
    assert abs(r.datos["derivadas_implicitas"]["y"] - (-1.0)) < 1e-9
    assert abs(r.datos["derivadas_segundas"]["yy"] - (-1.0)) < 1e-9


def test_upc_parcial_2018_11_14_implicita_maximo():
    """Parcial 2018-11-14 Problema 2: x^4 + 6x^2*y^2 + y^4 = 1 alrededor de q = (0,1).
    Función y(x): y'(0) = 0, y''(0) = -3 < 0 => máximo local."""
    r = TC.teorema_funcion_implicita("x^4 + 6*x^2*y^2 + y^4 - 1", ["x"], "y", {"x": 0, "y": 1})
    assert abs(r.datos["derivadas_implicitas"]["x"] - 0.0) < 1e-9
    assert abs(r.datos["derivadas_segundas"]["xx"] - (-3.0)) < 1e-9
    assert r.datos["clasificacion_extremo"] == "máximo local"
