# SPDX-License-Identifier: MIT
"""Tests para el motor de teoremas fundamentales de cálculo en R^n (MathLab Task 3).

Cubre los siete teoremas analíticos y multivariables:
1. Teorema de Schwarz / Clairaut (simetría de derivadas parciales cruzadas).
2. Matriz Hessiana en R^n (construcción y verificación de simetría H = H^T).
3. Teorema de la Función Implícita (TFI regular, cálculo de derivadas implícitas y singular/bifurcación).
4. Teorema de la Función Inversa (TInv regular con matriz Jacobiana inversa y singular det=0).
5. Teorema de Cauchy (Valor Medio Generalizado con punto intermedio c en (a, b)).
6. Teorema de Weierstrass en conjuntos compactos (máximos y mínimos globales).
7. Teorema del Valor Medio en R^n (punto intermedio c a lo largo del segmento r(t)).

Diseño defensivo integral con 0 excepciones no controladas y trazabilidad con PasoMatricial.
"""

from fractions import Fraction
import math
import pytest

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.matrices_avanzadas_base import PasoMatricial
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import HipotesisTeorema, ResultadoTeorema
from academic_core.domain.circuits.mathlab.matriz_hessiana import matriz_hessiana
from academic_core.domain.circuits.mathlab.teorema_cauchy import teorema_cauchy
from academic_core.domain.circuits.mathlab.teorema_funcion_implicita import teorema_funcion_implicita
from academic_core.domain.circuits.mathlab.teorema_funcion_inversa import teorema_funcion_inversa
from academic_core.domain.circuits.mathlab.teorema_schwarz import teorema_schwarz
from academic_core.domain.circuits.mathlab.teorema_valor_medio_rn import teorema_valor_medio_rn
from academic_core.domain.circuits.mathlab.teorema_weierstrass import teorema_weierstrass


# ============================================================================
# 1. TEOREMA DE SCHWARZ / CLAIRAUT
# ============================================================================


def test_schwarz_polinomio_2d():
    """f(x, y) = x^3*y^2 + 2*x*y^3. Verificación exacta de f_xy == f_yx."""
    res = teorema_schwarz("x^3*y^2 + 2*x*y^3", "x", "y")

    assert isinstance(res, ResultadoTeorema)
    assert res.teorema == "Schwarz/Clairaut"
    assert res.sello in ("verificado", "solo_numerico")
    assert res.datos["simetricas"] is True
    assert "f_ij" in res.datos
    assert "f_ji" in res.datos
    assert len(res.pasos) >= 2
    assert all(isinstance(p, PasoMatricial) for p in res.pasos)
    assert all(isinstance(h, HipotesisTeorema) for h in res.hipotesis)


def test_schwarz_trascendente():
    """f(x, y) = sin(x*y) + exp(x + y). Derivadas cruzadas simétricas analítica y numéricamente."""
    res = teorema_schwarz("sin(x*y) + exp(x + y)", "x", "y")

    assert res.datos["simetricas"] is True
    assert res.sello == "verificado"
    assert any("f_{xy}" in p.titulo or "cruzada" in p.titulo.lower() for p in res.pasos)


def test_schwarz_tres_variables():
    """f(x, y, z) = x*y*z + x^2*y*z^3. Comprobación cruzada de pares (x, z) y (y, z)."""
    res_xz = teorema_schwarz("x*y*z + x^2*y*z^3", "x", "z")
    assert res_xz.datos["simetricas"] is True

    res_yz = teorema_schwarz("x*y*z + x^2*y*z^3", "y", "z")
    assert res_yz.datos["simetricas"] is True


def test_schwarz_misma_variable():
    """Derivadas de segundo orden respecto a la misma variable (f_xx = f_xx)."""
    res = teorema_schwarz("x^4 + y^4", "x", "x")
    assert res.datos["simetricas"] is True


def test_schwarz_defensivo():
    """Entradas erróneas o expresiones mal formadas no lanzan excepción."""
    res = teorema_schwarz("", "x", "y")
    assert isinstance(res, ResultadoTeorema)
    assert res.sello == "invalido"
    assert res.datos["simetricas"] is False

    res_bad = teorema_schwarz("x + y", "", "y")
    assert res_bad.sello == "invalido"


# ============================================================================
# 2. MATRIZ HESSIANA EN R^n
# ============================================================================


def test_hessiana_2d_polinomio():
    """f(x, y) = x^2 + 3*x*y + 2*y^2 -> H = [[2, 3], [3, 4]], simétrica."""
    H, res = matriz_hessiana("x^2 + 3*x*y + 2*y^2", ("x", "y"))

    assert isinstance(H, list)
    assert len(H) == 2 and len(H[0]) == 2
    assert isinstance(res, ResultadoTeorema)
    assert res.teorema == "Matriz Hessiana"
    assert res.datos["simetrica"] is True
    assert res.datos["orden"] == 2
    assert "hessiana_texto" in res.datos
    assert len(res.pasos) >= 2


def test_hessiana_3d_simetria():
    """f(x, y, z) = x^2*y + y^2*z + z^2*x en R^3. Hessiana 3x3 simétrica."""
    H, res = matriz_hessiana("x^2*y + y^2*z + z^2*x", ("x", "y", "z"))

    assert len(H) == 3 and len(H[0]) == 3
    assert res.datos["simetrica"] is True
    assert res.datos["orden"] == 3


def test_hessiana_defensiva():
    """Variables vacías o expresión inválida devuelven matriz vacía y reporte seguro."""
    H, res = matriz_hessiana("x + y", ())
    assert H == []
    assert res.sello == "invalido"

    H_inv, res_inv = matriz_hessiana("((x++", ("x", "y"))
    assert H_inv == []
    assert res_inv.sello == "invalido"


# ============================================================================
# 3. TEOREMA DE LA FUNCIÓN IMPLÍCITA
# ============================================================================


def test_tfi_circunferencia_regular():
    """F(x, y) = x^2 + y^2 - 25 = 0 en P0 = (3, 4) con y dependiente.

    F(3, 4) = 0.
    F_y(3, 4) = 8 != 0.
    dy/dx = -F_x / F_y = -6 / 8 = -3/4.
    """
    punto = {"x": 3, "y": 4}
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", punto)

    assert res.teorema == "Función Implícita"
    assert res.datos["aplicable"] is True
    assert res.datos["singular"] is False
    assert res.sello == "verificado"
    assert "derivadas_implicitas" in res.datos
    deriv_x = res.datos["derivadas_implicitas"]["x"]
    assert pytest.approx(float(deriv_x), rel=1e-5) == -0.75
    assert "hiperplano_tangente" in res.datos


def test_tfi_singular_bifurcacion():
    """F(x, y) = x^2 + y^2 - 25 = 0 en P0 = (5, 0) con y dependiente.

    F(5, 0) = 0, pero F_y(5, 0) = 0. Punto singular/bifurcación (tangente vertical).
    """
    punto = {"x": 5, "y": 0}
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", punto)

    assert res.datos["aplicable"] is False
    assert res.datos["singular"] is True
    assert "singular" in res.tesis.lower() or "bifurcaci" in res.tesis.lower()
    assert res.sello == "no_aplicable"


def test_tfi_punto_fuera_de_curva():
    """F(x, y) = x^2 + y^2 - 25 != 0 en P0 = (1, 1). Hipótesis F(P0) = 0 violada."""
    punto = {"x": 1, "y": 1}
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", punto)

    assert res.datos["aplicable"] is False
    assert not res.hipotesis[0].cumplida
    assert res.sello == "no_aplicable"


def test_tfi_superficie_3d():
    """F(x, y, z) = x^2 + y^2 + z^2 - 1 = 0 en P0 = (0, 0, 1) con z dependiente.

    dz/dx = -F_x/F_z = 0, dz/dy = -F_y/F_z = 0.
    """
    punto = {"x": 0, "y": 0, "z": 1}
    res = teorema_funcion_implicita("x^2 + y^2 + z^2 - 1", ("x", "y"), "z", punto)

    assert res.datos["aplicable"] is True
    derivs = res.datos["derivadas_implicitas"]
    assert pytest.approx(float(derivs["x"]), abs=1e-5) == 0.0
    assert pytest.approx(float(derivs["y"]), abs=1e-5) == 0.0


def test_tfi_defensivo():
    """Manejo de variables no presentes en la expresión o expresiones inválidas."""
    res = teorema_funcion_implicita("x + y", ("x",), "w", {"x": 1, "y": 2})
    assert res.sello == "invalido"
    assert res.datos["aplicable"] is False


# ============================================================================
# 4. TEOREMA DE LA FUNCIÓN INVERSA
# ============================================================================


def test_tfinv_regular_2d():
    """F(x, y) = (x + y, x - y) en P0 = (1, 1).

    J_F = [[1, 1], [1, -1]], det = -2 != 0.
    Invertible localmente; J_{F^-1} = [[1/2, 1/2], [1/2, -1/2]].
    """
    F_exprs = ["x + y", "x - y"]
    punto = {"x": 1, "y": 1}
    res = teorema_funcion_inversa(F_exprs, ("x", "y"), punto)

    assert res.teorema == "Función Inversa"
    assert res.datos["invertible_local"] is True
    assert res.sello == "verificado"
    assert pytest.approx(float(res.datos["determinante_jacobiano"]), rel=1e-5) == -2.0
    assert "jacobiano_inverso" in res.datos
    J_inv = res.datos["jacobiano_inverso"]
    assert pytest.approx(float(J_inv[0][0]), rel=1e-5) == 0.5
    assert pytest.approx(float(J_inv[0][1]), rel=1e-5) == 0.5


def test_tfinv_singular():
    """F(x, y) = (x^2, y^2) en P0 = (0, 0).

    J_F = [[0, 0], [0, 0]], det = 0. Punto singular no invertible localmente.
    """
    F_exprs = ["x^2", "y^2"]
    punto = {"x": 0, "y": 0}
    res = teorema_funcion_inversa(F_exprs, ("x", "y"), punto)

    assert res.datos["invertible_local"] is False
    assert res.sello == "no_aplicable"
    assert "singular" in res.tesis.lower() or "det" in res.tesis.lower()


def test_tfinv_mismatched_dimensions():
    """Número de expresiones distinto al número de variables."""
    res = teorema_funcion_inversa(["x + y"], ("x", "y"), {"x": 1, "y": 1})
    assert res.sello == "no_aplicable"
    assert res.datos["invertible_local"] is False


# ============================================================================
# 5. TEOREMA DE CAUCHY (VALOR MEDIO GENERALIZADO)
# ============================================================================


def test_cauchy_polinomios():
    """f(x) = x^2, g(x) = x^3 en [1, 2].

    [f(2) - f(1)] / [g(2) - g(1)] = (4 - 1)/(8 - 1) = 3/7.
    f'(c)/g'(c) = 2c / (3c^2) = 2/(3c) = 3/7 -> c = 14/9 = 1.5555... in (1, 2).
    """
    res = teorema_cauchy("x^2", "x^3", 1, 2, var="x")

    assert res.teorema == "Cauchy (Valor Medio Generalizado)"
    assert res.datos["aplicable"] is True
    assert res.sello == "verificado"
    c_val = float(res.datos["c"])
    assert 1.0 < c_val < 2.0
    assert pytest.approx(c_val, rel=1e-4) == 14 / 9
    assert len(res.pasos) >= 2


def test_cauchy_lineal_y_cuadratica():
    """f(x) = x, g(x) = x^2 en [0, 2].

    (2 - 0) / (4 - 0) = 1/2.
    f'(c)/g'(c) = 1 / (2c) = 1/2 -> c = 1 in (0, 2).
    """
    res = teorema_cauchy("x", "x^2", 0, 2, var="x")
    assert res.datos["aplicable"] is True
    assert pytest.approx(float(res.datos["c"]), rel=1e-4) == 1.0


def test_cauchy_g_b_igual_g_a():
    """g(b) == g(a) viola la hipótesis del teorema de Cauchy."""
    res = teorema_cauchy("x", "x^2", -1, 1, var="x")
    assert res.datos["aplicable"] is False
    assert res.sello == "no_aplicable"


def test_cauchy_intervalo_invalido():
    """a >= b es un intervalo inválido."""
    res = teorema_cauchy("x", "x^2", 2, 1, var="x")
    assert res.sello == "invalido"
    assert res.datos["aplicable"] is False


# ============================================================================
# 6. TEOREMA DE WEIERSTRASS EN COMPACTOS
# ============================================================================


def test_weierstrass_1d_parabola():
    """f(x) = x^2 - 4*x + 3 en [0, 5].

    Vértice en x = 2: f(2) = -1 (mínimo global).
    Extremo en x = 5: f(5) = 8 (máximo global).
    """
    dominio = {"x": (0.0, 5.0)}
    res = teorema_weierstrass("x^2 - 4*x + 3", ("x",), dominio)

    assert res.teorema == "Weierstrass"
    assert res.datos["compacto"] is True
    assert res.sello in ("verificado", "solo_numerico")
    min_info = res.datos["minimo"]
    max_info = res.datos["maximo"]
    assert pytest.approx(float(min_info["valor"]), rel=1e-3) == -1.0
    assert pytest.approx(float(min_info["punto"]["x"]), rel=1e-3) == 2.0
    assert pytest.approx(float(max_info["valor"]), rel=1e-3) == 8.0
    assert pytest.approx(float(max_info["punto"]["x"]), rel=1e-3) == 5.0


def test_weierstrass_2d_paraboloide():
    """f(x, y) = x^2 + y^2 en [-1, 2] x [-1, 2].

    Mínimo global en (0, 0) con valor 0.
    Máximo global en (2, 2) con valor 8.
    """
    dominio = {"x": (-1.0, 2.0), "y": (-1.0, 2.0)}
    res = teorema_weierstrass("x^2 + y^2", ("x", "y"), dominio)

    assert res.datos["compacto"] is True
    min_info = res.datos["minimo"]
    max_info = res.datos["maximo"]
    assert pytest.approx(float(min_info["valor"]), abs=1e-3) == 0.0
    assert pytest.approx(float(min_info["punto"]["x"]), abs=1e-3) == 0.0
    assert pytest.approx(float(min_info["punto"]["y"]), abs=1e-3) == 0.0
    assert pytest.approx(float(max_info["valor"]), rel=1e-3) == 8.0


def test_weierstrass_dominio_invalido():
    """Intervalo con a >= b no es compacto estándar válido."""
    dominio = {"x": (2.0, 1.0)}
    res = teorema_weierstrass("x^2", ("x",), dominio)
    assert res.sello == "invalido"
    assert res.datos["compacto"] is False


def test_weierstrass_dominio_no_acotado_no_aplica():
    """Un intervalo infinito sí es una hipótesis que falla, no un dato malo."""
    res = teorema_weierstrass("x^2", ("x",), {"x": (0.0, float("inf"))})
    assert res.sello == "no_aplicable"
    assert res.datos["compacto"] is False


# ============================================================================
# 7. TEOREMA DEL VALOR MEDIO EN R^n
# ============================================================================


def test_mvt_rn_2d_cuadratica():
    """f(x, y) = x^2 + y^2 entre A=(0, 0) y B=(2, 2).

    f(B) - f(A) = 8 - 0 = 8.
    r(t) = (2t, 2t). g(t) = 8*t^2.
    g'(t) = 16*t = 8 -> t_c = 0.5.
    c = (1, 1). grad f(c) = (2, 2).
    grad f(c) · (B - A) = 2*2 + 2*2 = 8.
    """
    punto_a = {"x": 0, "y": 0}
    punto_b = {"x": 2, "y": 2}
    res = teorema_valor_medio_rn("x^2 + y^2", ("x", "y"), punto_a, punto_b)

    assert res.teorema == "Valor Medio en R^n"
    assert res.datos["aplicable"] is True
    assert res.sello == "verificado"
    assert pytest.approx(float(res.datos["t"]), rel=1e-3) == 0.5
    c_pt = res.datos["c"]
    assert pytest.approx(float(c_pt["x"]), rel=1e-3) == 1.0
    assert pytest.approx(float(c_pt["y"]), rel=1e-3) == 1.0
    assert pytest.approx(float(res.datos["delta_f"]), rel=1e-3) == 8.0
    assert pytest.approx(float(res.datos["grad_dot_delta"]), rel=1e-3) == 8.0


def test_mvt_rn_3d():
    """f(x, y, z) = x*y + y*z + z*x entre A=(0, 0, 0) y B=(1, 2, 3)."""
    punto_a = {"x": 0, "y": 0, "z": 0}
    punto_b = {"x": 1, "y": 2, "z": 3}
    res = teorema_valor_medio_rn("x*y + y*z + z*x", ("x", "y", "z"), punto_a, punto_b)

    assert res.datos["aplicable"] is True
    assert 0.0 < float(res.datos["t"]) < 1.0
    delta_f = float(res.datos["delta_f"])
    grad_dot = float(res.datos["grad_dot_delta"])
    assert pytest.approx(delta_f, rel=1e-4) == grad_dot


def test_mvt_rn_puntos_coincidentes():
    """A == B no define un segmento no trivial."""
    punto = {"x": 1, "y": 1}
    res = teorema_valor_medio_rn("x^2 + y^2", ("x", "y"), punto, punto)
    assert res.sello == "no_aplicable"
    assert res.datos["aplicable"] is False


def test_mvt_rn_defensivo():
    """Punto incompleto o variables erróneas."""
    res = teorema_valor_medio_rn("x^2", ("x", "y"), {"x": 0}, {"x": 1, "y": 1})
    assert res.sello == "invalido"
    assert res.datos["aplicable"] is False


# ============================================================================
# 8. TESTS ADICIONALES FIX ROUND 1 (SINGULARIDADES, TOLERANCIAS Y DOBLE VÍA)
# ============================================================================


def test_cauchy_discontinua():
    """f(x) = 1/x en [-1, 2] tiene una discontinuidad esencial en x = 0; Cauchy no aplicable."""
    res = teorema_cauchy("1/x", "x", -1, 2, var="x")
    assert res.datos["aplicable"] is False
    assert res.sello == "no_aplicable"
    assert not res.hipotesis[0].cumplida


def test_mvt_rn_discontinua():
    """f(x) = 1/x a través del origen [-1, 2] cruza una singularidad; TVM no aplicable."""
    punto_a = {"x": -1}
    punto_b = {"x": 2}
    res = teorema_valor_medio_rn("1/x", ("x",), punto_a, punto_b)
    assert res.datos["aplicable"] is False
    assert res.sello == "no_aplicable"
    assert not res.hipotesis[0].cumplida


def test_weierstrass_discontinua():
    """f(x) = 1/x en [-1, 1] no es continua (asíntota en x = 0); Weierstrass no aplicable."""
    dominio = {"x": (-1.0, 1.0)}
    res = teorema_weierstrass("1/x", ("x",), dominio)
    assert res.datos["compacto"] is True
    assert res.sello == "no_aplicable"
    assert res.datos.get("continua") is False
    assert not res.hipotesis[1].cumplida


def test_tfi_verificacion_perturbacion():
    """Verifica que TFI registre la verificación por perturbación lineal de Taylor."""
    punto = {"x": 3, "y": 4}
    res = teorema_funcion_implicita("x^2 + y^2 - 25", ("x",), "y", punto)
    assert res.datos["aplicable"] is True
    assert "verificacion_perturbacion" in res.datos
    vp = res.datos["verificacion_perturbacion"]
    assert vp["valido"] is True
    assert pytest.approx(vp["delta_x"], abs=1e-5) == 1e-3
    assert abs(vp["F_perturbado"]) < 1e-4


def test_tfinv_identidad_verificada():
    """Verifica que TInv certifique J_F · J_{F^-1} = I_n."""
    F_exprs = ["x + y", "x - y"]
    punto = {"x": 1, "y": 1}
    res = teorema_funcion_inversa(F_exprs, ("x", "y"), punto)
    assert res.datos["invertible_local"] is True
    assert res.datos.get("identidad_verificada") is True
    assert res.sello == "verificado"


def test_tfi_tolerancia_estricta():
    """Punto con |F(P0)| >= 1e-6 es rechazado por tolerancia estricta."""
    punto = {"x": 0, "y": 0}
    res = teorema_funcion_implicita("x + y - 0.000005", ("x",), "y", punto)
    assert res.datos["aplicable"] is False
    assert not res.hipotesis[0].cumplida



# ============================================================================
# Sellos honestos (auditoría 2026-10-13)
# ============================================================================
def test_schwarz_contraejemplo_clasico_no_certifica_origen():
    """xy(x²−y²)/(x²+y²) no es C² en el origen: no se puede sellar como verificado."""
    res = teorema_schwarz("x*y*(x^2-y^2)/(x^2+y^2)", "x", "y")
    assert res.datos["c2_global"] is False
    assert res.sello == "no_aplicable"
    assert "teorema no garantiza" in res.tesis


def test_schwarz_polinomio_verificado_exacto():
    """Un polinomio es C² en todo ℝ²: igualdad exacta, sello verificado."""
    res = teorema_schwarz("x^3*y^2 + x*y", "x", "y")
    assert res.datos["c2_global"] is True
    assert res.sello == "verificado"


def test_schwarz_error_interno_es_invalido():
    res = teorema_schwarz(object(), "x", "y")
    assert res.sello == "invalido"


# ============================================================================
# M-06.24: Trazabilidad de Demostraciones del Cap. 9 (Pau Martín 2022)
# ============================================================================

def test_demostraciones_capitol_9_seis_teoremas():
    from academic_core.domain.circuits.mathlab.demostraciones_axiomaticas import demostracion_teorema
    teoremas = [
        "prop_3_15",
        "schwarz",
        "funcion_inversa",
        "funcion_implicita",
        "prop_5_15_hessiana",
        "lagrange_teorema_5_17",
    ]
    for tid in teoremas:
        dem = demostracion_teorema(tid)
        assert dem.id_teorema == tid
        assert len(dem.pasos) >= 5
        assert len(dem.lemas_previos) >= 1
        assert "Pau Martín" in dem.referencia
        txt = dem.texto()
        assert "Demostració formal:" in txt
        assert "Passos axiómatics:" in txt


def test_calculador_demostracion():
    from academic_core.domain.circuits.mathlab import contrato as C
    from academic_core.domain.circuits.mathlab import verify as V
    peticion = C.Peticion(operacion="teorema", entrada={"calculo": "demostracion", "teorema": "lagrange"})
    res = C.calcular(peticion)
    assert res.ok
    assert "Multiplicadors de Lagrange" in res.exacto
    # Es prosa de manual citada, no un paso re-derivado: nunca «verificado».
    assert res.sello.verdict == V.NUMERIC_ONLY
    assert res.sello.verdict != V.VERIFIED
    texto_sello = f"{res.sello.method} {res.sello.detail}"
    assert "no verificada" in texto_sello
    assert "traza axiomática citada de manual" in texto_sello

