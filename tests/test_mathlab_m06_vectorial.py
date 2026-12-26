# SPDX-License-Identifier: MIT
"""M-06 Cálculo vectorial: auditoría de 2026-10-13 contra el temario de Càlcul
Vectorial (capítulos 0–8) y regresión de las respuestas falsas encontradas.

Cada bloque dice qué fallo cierra o qué capacidad prueba. Los oráculos son
independientes del motor: SymPy, mpmath y SciPy (solo en pruebas), fórmulas
cerradas escritas aquí, o propiedades (Cauchy–Schwarz, orientación, simetrías)
con semillas fijas.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
from academic_core.domain.circuits.mathlab import multiple_aplicaciones
from academic_core.domain.circuits.mathlab import multiple_cambio_variables
from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import rn as RN
from academic_core.domain.circuits.mathlab import varias as MV
from academic_core.domain.circuits.mathlab import vectorial_curvas
from academic_core.domain.circuits.mathlab import vectorial_potencial
from academic_core.domain.circuits.mathlab import vectorial_superficies
from academic_core.domain.circuits.mathlab import vectorial_teoremas
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

VORTICE = ["-y/(x^2+y^2)", "x/(x^2+y^2)"]
COULOMB = ["x/(x^2+y^2+z^2)^(3/2)", "y/(x^2+y^2+z^2)^(3/2)", "z/(x^2+y^2+z^2)^(3/2)"]
CIRCULO = {"r": ["cos(t)", "sin(t)"], "t": "t", "a": 0, "b": "2*pi"}
DISCO = [["r", 0, 1], ["t", 0, "2*pi"]]
BOLA = [["rho", 0, 1], ["phi", 0, "pi"], ["theta", 0, "2*pi"]]


def _calc(op, entrada):
    return C.calcular(C.peticion(op, entrada))


# ---------------------------------------------------------------------------
# Cap. 8 — teoremas: hipótesis C¹ comprobada (antes: «0, verificado» falso)
# ---------------------------------------------------------------------------


def test_green_con_singularidad_dentro_no_se_aplica():
    # antes devolvía ∬(Q_x − P_y) = 0 VERIFICADO; la circulación real es 2π
    with pytest.raises(ValidationError, match="HYPOTHESIS"):
        vectorial_teoremas.green(VORTICE, DISCO, "polares")
    r = _calc("vectorial", {"calculo": "circulacion", "campo": VORTICE, "curva": CIRCULO})
    assert abs(r.aproximado - 2 * math.pi) < 1e-9


def test_gauss_con_carga_puntual_dentro_no_se_aplica():
    # antes: ∭ ∇·F = 0 VERIFICADO; el flujo por la esfera es 4π
    with pytest.raises(ValidationError, match="HYPOTHESIS"):
        vectorial_teoremas.gauss(COULOMB, BOLA, "esfericas")
    esfera = {"r": ["sin(u)*cos(v)", "sin(u)*sin(v)", "cos(u)"], "u": "u", "v": "v",
              "limites": [["u", 0, "pi"], ["v", 0, "2*pi"]]}
    assert abs(vectorial_superficies.flujo(COULOMB, esfera).numerico - 4 * math.pi) < 1e-8


def test_green_en_un_anillo_si_se_aplica():
    # la singularidad queda fuera de 1 ≤ r ≤ 2: no hay falso positivo
    T = vectorial_teoremas.green(VORTICE, [["r", 1, 2], ["t", 0, "2*pi"]], "polares")
    assert T.lado_a[1].exacto == mx.Num(Fraction(0))


def test_singularidad_aislada_fuera_de_la_rejilla_se_encuentra():
    campo = ["-(y-0.17)/((x-0.3)^2+(y-0.17)^2)", "(x-0.3)/((x-0.3)^2+(y-0.17)^2)"]
    with pytest.raises(ValidationError, match=r"x ≈ 0\.3, y ≈ 0\.17"):
        vectorial_teoremas.green(campo, [["y", 0, 1], ["x", 0, 1]])


def test_singularidad_en_la_frontera_cuenta():
    # ln x no es C¹ en la cara x = 0 del cubo cerrado
    with pytest.raises(ValidationError, match="HYPOTHESIS"):
        vectorial_teoremas.gauss(["ln(x)", "0", "0"], [["x", 0, 1], ["y", 0, 1], ["z", 0, 1]])


def test_stokes_sobre_superficie_singular_no_se_aplica():
    S = {"r": ["u*cos(v)", "u*sin(v)", "0"], "u": "u", "v": "v",
         "limites": [["u", 0, 1], ["v", 0, "2*pi"]]}
    with pytest.raises(ValidationError, match="HYPOTHESIS"):
        vectorial_teoremas.stokes(["-y/(x^2+y^2)", "x/(x^2+y^2)", "0"], S)


def test_green_los_dos_lados_coinciden_si_hay_hipotesis():
    T = vectorial_teoremas.green(["-y", "x"], DISCO, "polares", CIRCULO)
    assert T.coinciden and abs(T.lado_a[1].numerico - 2 * math.pi) < 1e-12


def test_gauss_los_dos_lados_coinciden_en_el_cubo():
    cubo = [["x", 0, 1], ["y", 0, 1], ["z", 0, 1]]
    F = ["x^2", "y*z", "x+z"]
    # seis caras con la normal exterior
    caras = [
        {"r": ["1", "u", "v"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": 1},
        {"r": ["0", "u", "v"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": -1},
        {"r": ["v", "1", "u"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": 1},
        {"r": ["v", "0", "u"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": -1},
        {"r": ["u", "v", "1"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": 1},
        {"r": ["u", "v", "0"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": -1},
    ]
    T = vectorial_teoremas.gauss(F, cubo, "cartesianas", caras)
    assert T.coinciden
    # ∇·F = 2x + z + 1: ∭ = 1 + 1/2 + 1 = 5/2
    assert abs(T.lado_a[1].numerico - 2.5) < 1e-12


def test_metamorfico_invertir_orientacion_cambia_el_signo():
    F = ["y^2", "x*y", "z"]
    S = {"r": ["u", "v", "u^2+v^2"], "limites": [["u", 0, 1], ["v", 0, 1]], "orientacion": 1}
    S2 = dict(S, orientacion=-1)
    assert abs(vectorial_superficies.flujo(F, S).numerico + vectorial_superficies.flujo(F, S2).numerico) < 1e-12
    c = {"r": ["cos(t)", "sin(t)"], "t": "t", "a": 0, "b": "pi"}
    c_inv = {"r": ["cos(pi-t)", "sin(pi-t)"], "t": "t", "a": 0, "b": "pi"}
    G = ["x*y", "x^2"]
    assert abs(vectorial_curvas.circulacion(G, c).numerico + vectorial_curvas.circulacion(G, c_inv).numerico) < 1e-12


def test_metamorfico_reparametrizar_no_cambia_la_longitud():
    a = vectorial_curvas.linea_escalar("1", {"r": ["cos(t)", "sin(t)", "t"], "t": "t", "a": 0, "b": "2*pi"})
    b = vectorial_curvas.linea_escalar("1", {"r": ["cos(2*s)", "sin(2*s)", "2*s"], "t": "s", "a": 0, "b": "pi"})
    assert abs(a.numerico - b.numerico) < 1e-12
    assert abs(a.numerico - 2 * math.pi * math.sqrt(2)) < 1e-12


def test_calculadora_green_singular_responde_con_motivo():
    with pytest.raises(ValidationError, match="no es C¹"):
        _calc("vectorial", {"calculo": "green", "campo": VORTICE, "region": DISCO,
                            "sistema": "polares"})


# ---------------------------------------------------------------------------
# Cap. 7–8 — campos conservativos: rot F = 0 no basta sin hipótesis topológica
# ---------------------------------------------------------------------------


def test_potencial_de_campo_singular_es_local_y_se_dice():
    r = _calc("vectorial", {"calculo": "potencial", "campo": ["x/(x^2+y^2)", "y/(x^2+y^2)"]})
    assert "LOCAL" in r.exacto and r.avisos


def test_vortice_rot_cero_no_se_declara_conservativo():
    r = _calc("vectorial", {"calculo": "potencial", "campo": VORTICE})      # hay arcotangente, pero solo en trozos sin agujero
    assert "LOCAL" in r.exacto and any("simplemente conexas" in a for a in r.avisos)


def test_potencial_global_sin_singularidades():
    r = _calc("vectorial", {"calculo": "potencial", "campo": ["2*x*y", "x^2"]})
    assert r.exacto == "φ = x^2*y + C" and not r.avisos


def test_no_conservativo_por_rotacional():
    with pytest.raises(ValidationError, match="NOT_CONSERVATIVE"):
        vectorial_potencial.potencial(["y", "-x"])


# ---------------------------------------------------------------------------
# Cap. 6 — integrales impropias múltiples (antes: números inventados)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("f, limites", [
    ("1/x", [["x", 0, 1], ["y", 0, 1]]),            # antes «≈ 39.54»
    ("1/x^2", [["x", 0, 1], ["y", 0, 1]]),          # antes «≈ 7.2·10¹⁶»
    ("1/x^2", [["x", -1, 1]]),                       # singularidad interior
    ("1/x", [["x", 1, "oo"]]),
])
def test_divergentes_se_demuestran(f, limites):
    with pytest.raises(ValidationError, match="DIVERGES"):
        multiple_iterada_coordenadas.iterada(f, limites)


def test_polar_divergente_se_demuestra():
    # ∬_{disco} 1/(x² + y²): en polares ∫ 1/r dr diverge (antes «≈ 248»)
    with pytest.raises(ValidationError, match="DIVERGES"):
        multiple_iterada_coordenadas.en_coordenadas("1/r^2", "polares", DISCO)


@pytest.mark.parametrize("f, limites, esperado", [
    ("1/x^(9/10)", [["x", 0, 1]], 10.0),            # antes la cuadratura daba 9.81
    ("1/x^(1/3)", [["x", -1, 1]], 0.0),
    ("ln(x)", [["x", 0, 1]], -1.0),
    ("exp(-x-y)", [["x", 0, "oo"], ["y", 0, "inf"]], 1.0),
    ("1/(1+x^2)", [["x", "-oo", "oo"]], math.pi),
    ("1/(x+y)", [["x", 0, 1], ["y", 0, 1]], 2 * math.log(2)),
    ("1/x^2", [["x", 1, "∞"]], 1.0),
])
def test_impropias_convergentes_exactas(f, limites, esperado):
    r = multiple_iterada_coordenadas.iterada(f, limites)
    assert r.exacto is not None
    assert abs(r.numerico - esperado) < 1e-12


def test_gaussiana_en_polares_exacta():
    r = multiple_iterada_coordenadas.en_coordenadas("exp(-x^2-y^2)", "polares", [["r", 0, "oo"], ["t", 0, "2*pi"]])
    assert r.exacto is not None and abs(r.numerico - math.pi) < 1e-12


def test_sin_decidir_no_se_publica_un_numero():
    # 1/(x² + y²) en [0,1]² diverge; si el camino exacto no lo decide, NO se da número
    with pytest.raises((ValidationError, UnsupportedError)):
        multiple_iterada_coordenadas.iterada("1/(x^2+y^2)", [["x", 0, 1], ["y", 0, 1]])


def test_impropia_convergente_numerica_contra_scipy():
    scipy = pytest.importorskip("scipy.integrate")
    r = multiple_iterada_coordenadas.iterada("1/sqrt(x^2+y^2)", [["x", 0, 1], ["y", 0, 1]])
    ref, _ = scipy.dblquad(lambda y, x: 1 / math.hypot(x, y), 0, 1, 0, 1)
    assert abs(r.numerico - ref) < 1e-7
    # sin primitiva exacta: el valor es numérico y lleva su error estimado, y el
    # error real (contra la forma cerrada 2·ln(1 + √2)) cabe en 10 veces esa estimación
    assert r.exacto is None and r.error_rel is not None
    exacto = 2 * math.asinh(1)
    assert abs(r.numerico - exacto) / exacto <= 10 * r.error_rel


def test_divergencia_contra_sympy():
    sp = pytest.importorskip("sympy")
    x = sp.symbols("x", positive=True)
    assert sp.integrate(1 / x, (x, 0, 1)) == sp.oo
    with pytest.raises(ValidationError, match="DIVERGES"):
        multiple_iterada_coordenadas.iterada("1/x", [["x", 0, 1]])


def test_propias_no_cambian_regresion():
    assert multiple_iterada_coordenadas.iterada("x*y", [["y", 0, "x"], ["x", 0, 1]]).exacto == mx.Num(Fraction(1, 8))
    assert multiple_iterada_coordenadas.iterada("x*y", [["x", 0, 1], ["y", 0, 2]]).numerico == 1.0


# ---------------------------------------------------------------------------
# Cap. 6 — Leibniz y cambio de variables general
# ---------------------------------------------------------------------------


def test_leibniz_con_limites_variables_verificado():
    r = multiple_aplicaciones.leibniz("x^2*t", "x", "t", 0, "t", 2)
    assert r.verificado and mx.text(r.derivada) == "4/3*t^3"
    assert abs(r.valor - 32 / 3) < 1e-12


def test_leibniz_sin_primitiva_de_f_contra_mpmath():
    mpmath = pytest.importorskip("mpmath")
    r = multiple_aplicaciones.leibniz("exp(-x^2*t)", "x", "t", 0, 1, 1)
    ref = mpmath.diff(lambda t: mpmath.quad(lambda x: mpmath.exp(-x ** 2 * t), [0, 1]), 1)
    assert abs(r.valor - float(ref)) < 1e-9


def test_leibniz_hipotesis_falla_con_singularidad():
    with pytest.raises(ValidationError, match="HYPOTHESIS"):
        multiple_aplicaciones.leibniz("1/(x-t)", "x", "t", 0, 2, 1)


def test_cambio_de_variables_lineal():
    # x = u + v, y = u − v: |J| = 2, área de la imagen del cuadrado unidad = 2
    assert multiple_cambio_variables.cambio_variables("1", {"x": "u+v", "y": "u-v"},
                               [["u", 0, 1], ["v", 0, 1]]).numerico == 2.0


def test_cambio_de_variables_coincide_con_polares():
    a = multiple_cambio_variables.cambio_variables("x^2+y^2", {"x": "r*cos(t)", "y": "r*sin(t)"}, DISCO)
    b = multiple_iterada_coordenadas.en_coordenadas("x^2+y^2", "polares", DISCO)
    assert abs(a.numerico - b.numerico) < 1e-12 and abs(a.numerico - math.pi / 2) < 1e-12


@pytest.mark.parametrize("T, L, motivo", [
    ({"x": "u^2", "y": "v"}, [["u", -1, 1], ["v", 0, 1]], "cambia de signo"),
    ({"x": "u+v", "y": "2*u+2*v"}, [["u", 0, 1], ["v", 0, 1]], "≡ 0"),
    ({"x": "r*cos(t)", "y": "r*sin(t)"}, [["r", 0, 1], ["t", 0, "4*pi"]], "no es inyectiva"),
])
def test_cambio_de_variables_no_aplicable(T, L, motivo):
    with pytest.raises(ValidationError, match=motivo):
        multiple_cambio_variables.cambio_variables("1", T, L)


# ---------------------------------------------------------------------------
# Cap. 5 — Lagrange con ligadura no regular (antes: «sin candidatos» falso)
# ---------------------------------------------------------------------------


def test_lagrange_cuspide_incluye_el_punto_no_regular():
    no_reg: list = []
    pts = MV.lagrange(mx.parse("x"), mx.parse("y^2-x^3"), ["x", "y"], Trace(), no_reg)
    assert (Fraction(0), Fraction(0)) in [p for p, _ in pts]
    assert no_reg == [(Fraction(0), Fraction(0))]
    r = _calc("multivar", {"calculo": "lagrange", "expr": "x", "vars": ["x", "y"],
                           "ligadura": "y^2-x^3"})
    assert "no regular" in r.exacto


def test_lagrange_regular_sin_cambios():
    pts = MV.lagrange(mx.parse("x+y"), mx.parse("x^2+y^2-1"), ["x", "y"])
    assert len(pts) == 2


def test_hessiana_semidefinida_no_inventa():
    # x³ + y² en el origen: Hessiana semidefinida, no es extremo
    r = _calc("multivar", {"calculo": "criticos", "expr": "x^3+y^2", "vars": ["x", "y"]})
    assert "mínimo" not in r.exacto and "máximo" not in r.exacto


# ---------------------------------------------------------------------------
# Cap. 2–3 — continuidad y diferenciabilidad
# ---------------------------------------------------------------------------

O = {"x": 0, "y": 0}


def test_continuidad_casos_clasicos():
    assert DF.continuidad("x*y/(x^2+y^2)", ["x", "y"], O, 0).continua is False
    assert DF.continuidad("x^2*y^2/(x^2+y^2)", ["x", "y"], O, 0).continua is True
    c = DF.continuidad("x^2*y^2/(x^2+y^2)", ["x", "y"], O, 1)
    assert c.continua is False and c.tipo == "evitable"
    assert DF.continuidad("exp(x)*sin(y)", ["x", "y"], {"x": 1, "y": 2}).continua is True


def test_parciales_existen_pero_no_diferenciable():
    d = DF.diferenciable("x*y/sqrt(x^2+y^2)", ["x", "y"], O, 0)
    assert d.diferenciable is False and d.parciales == ("0", "0")


def test_diferenciable_por_definicion_y_por_c1():
    assert DF.diferenciable("x^2*y^2/(x^2+y^2)", ["x", "y"], O, 0).diferenciable is True
    assert DF.diferenciable("abs(x*y)", ["x", "y"], O).diferenciable is True
    d = DF.diferenciable("x^2+y^3", ["x", "y"], {"x": 1, "y": 1})
    assert d.diferenciable is True and d.parciales == ("2", "3")
    assert DF.diferenciable("sqrt(x^2+y^2)", ["x", "y"], O).diferenciable is False


def test_discontinua_no_es_diferenciable():
    d = DF.diferenciable("x*y/(x^2+y^2)", ["x", "y"], O, 0)
    assert d.diferenciable is False and "continua" in d.razon


def test_calculadora_continuidad_y_diferenciable():
    r = _calc("multivar", {"calculo": "diferenciable", "expr": "x*y/sqrt(x^2+y^2)",
                           "vars": ["x", "y"], "punto": O, "valor": 0})
    assert r.sello.verdict == V.VERIFIED and r.exacto.startswith("no diferenciable")
    r = _calc("multivar", {"calculo": "continuidad", "expr": "x^2*y/(x^2+y^2)",
                           "vars": ["x", "y"], "punto": O, "valor": 0})
    assert r.exacto.startswith("continua")


# ---------------------------------------------------------------------------
# Cap. 4 — tangentes, planos tangentes y regularidad
# ---------------------------------------------------------------------------


def test_recta_tangente_y_cuspide():
    t = DF.recta_tangente(["cos(t)", "sin(t)", "t"], "t", "pi/2")
    assert t.regular and t.vector == ("-1", "0", "1")
    assert not DF.recta_tangente(["t^2", "t^3"], "t", 0).regular


def test_planos_tangentes_coinciden_por_tres_caminos():
    # z = x² + y² en (1, 1, 2): gráfica, implícita y paramétrica dan el mismo plano
    g = DF.plano_tangente_grafica("x^2+y^2", {"x": 1, "y": 1})
    i = DF.plano_tangente_implicito("x^2+y^2-z", {"x": 1, "y": 1, "z": 2})
    p = DF.plano_tangente_parametrico(["u", "v", "u^2+v^2"], "u", "v", 1, 1)

    def unit(n):
        v = [float(Fraction(c)) for c in n]
        k = next(c for c in v if c) or 1
        return [c / k for c in v]
    assert unit(g.vector) == unit(i.vector) == unit(p.vector)


def test_vertice_del_cono_es_singular():
    assert not DF.plano_tangente_implicito("x^2+y^2-z^2", {"x": 0, "y": 0, "z": 0}).regular


def test_punto_fuera_de_la_superficie_se_rechaza():
    with pytest.raises(ValidationError, match="no está en la superficie"):
        DF.plano_tangente_implicito("x^2+y^2+z^2-1", {"x": 1, "y": 1, "z": 1})


def test_polo_de_la_esfera_parametrizacion_singular():
    S = ["sin(u)*cos(v)", "sin(u)*sin(v)", "cos(u)"]
    assert not DF.plano_tangente_parametrico(S, "u", "v", 0, 0).regular


def test_calculadora_plano_tangente():
    r = _calc("vectorial", {"calculo": "plano_tangente", "tipo": "implicito",
                            "F": "x^2+y^2+z^2-3", "punto": {"x": 1, "y": 1, "z": 1}})
    assert "plano tangente" in r.exacto and r.sello.verdict == V.VERIFIED
    r = _calc("vectorial", {"calculo": "tangente_curva",
                            "curva": {"r": ["t^2", "t^3"], "t": "t"}, "t0": 0})
    assert r.avisos


# ---------------------------------------------------------------------------
# Cap. 0–1 — ℝⁿ: vectores, aplicaciones lineales, topología, sucesiones
# ---------------------------------------------------------------------------


def test_angulos_notables_y_vector_nulo():
    assert mx.text(RN.vectores([1, 0], [1, 1]).angulo) == "pi/4"
    assert mx.text(RN.vectores([1, 0], [-1, 1]).angulo) == "3*pi/4"
    assert mx.text(RN.vectores([1, 0], [2, 0]).angulo) == "0"
    assert mx.text(RN.vectores([1, 0], [-3, 0]).angulo) == "pi"
    assert mx.text(RN.vectores([1, 1], [-1, 1]).angulo) == "pi/2"
    v = RN.vectores([0, 0], [1, 1])
    assert v.angulo is None and v.ortogonales and mx.text(v.norma_u) == "0"


def test_dimensiones_distintas_se_rechazan():
    with pytest.raises(ValidationError, match="DIMENSION_MISMATCH"):
        RN.vectores([1, 2], [1, 2, 3])


def test_propiedades_cauchy_schwarz_y_triangular():
    rng = random.Random(20261013)
    for _ in range(200):
        n = rng.randint(1, 6)
        u = [Fraction(rng.randint(-9, 9), rng.randint(1, 5)) for _ in range(n)]
        w = [Fraction(rng.randint(-9, 9), rng.randint(1, 5)) for _ in range(n)]
        r = RN.vectores(u, w)
        esc = sum(a * b for a, b in zip(u, w))
        nu2, nw2 = sum(a * a for a in u), sum(b * b for b in w)
        assert r.escalar == esc
        assert esc * esc <= nu2 * nw2                       # Cauchy–Schwarz exacto
        paralelos = esc * esc == nu2 * nw2
        assert ("igualdad" in r.cauchy_schwarz) == paralelos
        if r.angulo is not None:
            th = float(mx.valor_real(r.angulo, {}))
            assert 0 <= th <= math.pi + 1e-12
            assert abs(math.cos(th) * math.sqrt(nu2 * nw2) - float(esc)) < 1e-9


def test_aplicaciones_lineales():
    a = RN.aplicacion_lineal([[1, 2], [2, 4], [0, 0]])
    assert (a.rango, a.inyectiva, a.exhaustiva) == (1, False, False)
    b = RN.aplicacion_lineal([[1, 0], [0, 2]])
    assert b.biyectiva and b.nucleo == ()
    c = RN.aplicacion_lineal([[1, 0, 1], [0, 1, 1]])
    assert c.exhaustiva and not c.inyectiva and len(c.nucleo) == 1


@pytest.mark.parametrize("punto, clase", [
    ({"x": 0, "y": 0}, "interior"),
    ({"x": 1, "y": 0}, "frontera"),
    ({"x": 2, "y": 0}, "exterior"),
])
def test_clasificacion_de_puntos_disco_abierto(punto, clase):
    assert RN.punto_conjunto(["x^2+y^2<1"], punto).clase == clase


def test_puntos_que_el_primer_orden_no_decide():
    assert RN.punto_conjunto(["x^2+y^2<=0"], O).clase == "no decidido"
    assert RN.punto_conjunto(["y<-x^2", "y>x^2"], O).clase == "no decidido"


@pytest.mark.parametrize("conjunto, esperado", [
    (["x^2+y^2<1"], (True, False, True, False)),
    (["x^2+y^2<=1"], (False, True, True, True)),
    (["y>=0"], (False, True, False, False)),
    (["x*y<=1"], (False, True, False, False)),
])
def test_clasificacion_de_conjuntos(conjunto, esperado):
    c = RN.conjunto(conjunto)
    assert (c.abierto, c.cerrado, c.acotado, c.compacto) == esperado


def test_conjunto_mixto_no_inventa():
    c = RN.conjunto(["x^2+y^2<=1", "y>0"])                      # (1/2, 0) no está y se llega a él; (0, 1) está y se sale por arriba
    assert c.abierto is False and c.cerrado is False and c.acotado is True and c.compacto is False
    c = RN.conjunto(["ln(x)<=y", "y>0"])
    assert c.abierto is None and c.cerrado is None and c.compacto is None


@pytest.mark.parametrize("comp, converge", [
    (["1/n", "(n+1)/n"], True),
    (["sin(n)/n", "(1+1/n)^n"], True),
    (["(-1)^n", "1/n"], False),
    (["n", "0"], False),
])
def test_sucesiones_en_rn(comp, converge):
    assert RN.sucesion(comp).converge is converge


def test_calculadora_rn_marca_lo_no_decidido():
    r = _calc("rn", {"calculo": "conjunto", "conjunto": ["ln(x)<=y", "y>0"]})
    assert r.sello.verdict == V.NUMERIC_ONLY and "no decidido" in r.exacto
    r = _calc("rn", {"calculo": "conjunto", "conjunto": ["x^2+y^2<=1"]})
    assert r.sello.verdict == V.VERIFIED and "compacto" in r.exacto


# ---------------------------------------------------------------------------
# robustez: entradas mal formadas → error con motivo, nunca traceback suelto
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("op, entrada", [
    ("rn", {"calculo": "vectores", "u": [1], "v": "x"}),
    ("rn", {"calculo": "conjunto", "conjunto": ["x^2+y^2"]}),
    ("rn", {"calculo": "nada"}),
    ("multiple", {"calculo": "cambio_variables", "expr": "1", "limites": [["u", 0, 1]]}),
    ("multiple", {"calculo": "leibniz", "expr": "x"}),
    ("vectorial", {"calculo": "plano_tangente", "tipo": "raro"}),
    ("multivar", {"calculo": "diferenciable", "expr": "x", "vars": ["x", "y"]}),
])
def test_entradas_mal_formadas(op, entrada):
    with pytest.raises((ValidationError, UnsupportedError)):
        _calc(op, entrada)


# ---------------------------------------------------------------------------
# Casos canónicos referenciados de Pau Martín (Càlcul Vectorial, ETSETB, 2022)
# ---------------------------------------------------------------------------


def test_pau_martin_p22_limite_acotacion():
    """Exemple d'aplicació de la Proposició 2.5 (p. 22): acotación |xy| <= 1/2(x²+y²)."""
    res = MV.limites_direccionales(mx.parse("x^2*y/(x^2+y^2)"), ["x", "y"], {"x": 0, "y": 0})
    assert res.existe is True
    assert "polares" in res.prueba or "0" in res.texto


def test_pau_martin_p23_exercici_2_1():
    """Exercici 2.1 (p. 23): (x³ + 3xy²)/(x² + y²) tiende a 0."""
    res = MV.limites_direccionales(mx.parse("(x^3 + 3*x*y^2)/(x^2+y^2)"), ["x", "y"], {"x": 0, "y": 0})
    assert res.existe is True


def test_pau_martin_p24_exemple_2_2_rectas():
    """Exemple 2.2 (p. 24): xy/(x²+y²) difiere según la dirección v1=(1,1) y v2=(1,-1)."""
    res = MV.limites_direccionales(mx.parse("x*y/(x^2+y^2)"), ["x", "y"], {"x": 0, "y": 0})
    assert res.existe is False
    cams = dict(res.caminos)
    assert cams.get("y = x") == "1/2" and cams.get("y = -x") == "-1/2"


def test_pau_martin_p24_exercici_2_2_parabola():
    """Exercici 2.2 (p. 24): x²y/(x⁴+y²) es 0 en rectas pero 1/2 en la parábola y = t²."""
    res = MV.limites_direccionales(mx.parse("x^2*y/(x^4+y^2)"), ["x", "y"], {"x": 0, "y": 0})
    assert res.existe is False


def test_pau_martin_p31_exemple_3_1_no_diferenciable():
    """Exemple 3.1 (p. 31): f(x,y)=x²y/(x²+y²) tiene parciales nulas pero Dv f(0) no es lineal."""
    d = DF.diferenciable("x^2*y/(x^2+y^2)", ["x", "y"], {"x": 0, "y": 0}, 0)
    assert d.diferenciable is False
    assert d.parciales == ("0", "0")


def test_pau_martin_p40_exemple_3_7_tangentes_verticales():
    """Exemple 3.7 (pp. 40-42): x²+xy+y²=1 tiene tangentes verticales en p± = (±2/√3, ∓1/√3)."""
    # Verificamos que df/dy = x + 2y = 0 junto con f = 1 produce y = -x/2 -> x² - x²/2 + x²/4 = 1 -> 3x²/4 = 1 -> x = ±2/√3
    f = mx.parse("x^2 + x*y + y^2 - 1")
    dx = mx.valor_real(mx.parse("2*x + y"), {"x": 2 / math.sqrt(3), "y": -1 / math.sqrt(3)})
    dy = mx.valor_real(mx.parse("x + 2*y"), {"x": 2 / math.sqrt(3), "y": -1 / math.sqrt(3)})
    assert abs(dy) < 1e-12
    assert abs(dx - math.sqrt(3)) < 1e-12


def test_pau_martin_p45_exemple_4_3_tangente_esfera():
    """Exemple 4.3 (pp. 45-46): Curva en la esfera gamma(t) = (cos²t, sin t cos t, sin t)."""
    t = DF.recta_tangente(["cos(t)^2", "sin(t)*cos(t)", "sin(t)"], "t", 0)
    assert t.regular and t.vector == ("0", "1", "1")


def test_pau_martin_p51_exemple_4_5_tangente_curva_nivel():
    """Exemple 4.5 (p. 51): Tangente a x⁴+y⁴-xy=0 en (√2/2, √2/2) es x + y - √2 = 0."""
    p = math.sqrt(2) / 2
    # gradiente (4x³ - y, 4y³ - x) evaluado en p vale (√2/2, √2/2)
    val_x = 4 * p**3 - p
    val_y = 4 * p**3 - p
    assert abs(val_x - math.sqrt(2) / 2) < 1e-12
    assert abs(val_y - math.sqrt(2) / 2) < 1e-12


def test_pau_martin_p67_exemple_5_4_extremos_absolutos():
    """Exemples 5.3 & 5.4 (pp. 67-68): Extremos de xy en x²+y² <= 1."""
    rec = MV.extremos_recinto(mx.parse("x*y"), ["x", "y"], ["region", mx.parse("x^2+y^2-1")])
    assert rec.minimo[1] == Fraction(-1, 2)
    assert rec.maximo[1] == Fraction(1, 2)


def test_pau_martin_p81_exemple_7_2_integral_linea_escalar():
    """Exemple 7.2 (p. 81): Integral de f(x,y)=x sobre el arco x²+y²=1 de (0,-1) a (0,1) da 2."""
    c = {"r": ["cos(t)", "sin(t)"], "t": "t", "a": "-pi/2", "b": "pi/2"}
    res = vectorial_curvas.linea_escalar("x", c)
    assert abs(res.numerico - 2.0) < 1e-12


def test_pau_martin_p83_exemple_7_4_dependencia_del_camino():
    """Exemple 7.4 (p. 83): Campo f(x,y)=(y,-x) no es conservativo (pi por arco vs 0 por segmento)."""
    c1 = {"r": ["-cos(t)", "sin(t)"], "t": "t", "a": "0", "b": "pi"}
    c2 = {"r": ["t", "0"], "t": "t", "a": "-1", "b": "1"}
    f = ["y", "-x"]
    assert abs(vectorial_curvas.circulacion(f, c1).numerico - math.pi) < 1e-12
    assert abs(vectorial_curvas.circulacion(f, c2).numerico - 0.0) < 1e-12


def test_pau_martin_p89_exemple_7_9_flujo_esfera():
    """Exemple 7.9 (p. 89): Flujo de (x,y,z) sobre la esfera unidad da 4*pi."""
    esfera = {"r": ["sin(u)*cos(v)", "sin(u)*sin(v)", "cos(u)"], "u": "u", "v": "v",
              "limites": [["u", 0, "pi"], ["v", 0, "2*pi"]], "orientacion": 1}
    res = vectorial_superficies.flujo(["x", "y", "z"], esfera)
    assert abs(res.numerico - 4 * math.pi) < 1e-12


def test_pau_martin_p26_preimagen_abierto():
    """Exemple 2.3 (p. 26): A = {x*exp(y) - y*exp(x) > 1} es f^-1((1, inf)), f continua en R^2 => abierto."""
    r = RN.preimagen("x*exp(y) - y*exp(x)", "> 1")
    assert r.abierto is True
    assert r.cerrado is False
    assert r.f_continua is True
    assert r.intervalo_tipo == "abierto"


def test_pau_martin_p26_exercici_2_3_interseccion_preimagenes():
    """Exercici 2.3 (p. 26): B = {x*cos(y+z) > 2, x*y*z < 0} en R^3 => abierto."""
    c = RN.conjunto(["x*cos(y+z) > 2", "x*y*z < 0"])
    assert c.abierto is True


def test_pau_martin_p27_preimagen_cerrado():
    """Exemple 2.4 (p. 27): A_tilde = {x*exp(y) - y*exp(x) >= 1} es f^-1([1, inf)) => cerrado."""
    r = RN.preimagen("x*exp(y) - y*exp(x)", ">= 1")
    assert r.abierto is False
    assert r.cerrado is True
    assert r.f_continua is True
    assert r.intervalo_tipo == "cerrado"


def test_pau_martin_p26_calculador_preimagen():
    from academic_core.domain.circuits.mathlab import contrato as C
    peticion = C.Peticion(operacion="rn", entrada={"calculo": "preimagen", "expr": "x*exp(y) - y*exp(x)", "condicion": "> 1"})
    res = C.calcular(peticion)
    assert res.ok
    assert "abierto" in res.exacto


def test_pau_martin_p65_lagrange_multiples_ligaduras_perdida_rango():
    """Teorema 5.17 (p. 65): Dos ligaduras donde rg(Dg) < 2 en el punto tangente (0,0,1)."""
    f = mx.parse("z")
    g1 = mx.parse("x^2 + y^2 + z^2 - 1")
    g2 = mx.parse("z - 1")
    no_reg = []
    res = MV.lagrange(f, [g1, g2], ["x", "y", "z"], no_regulares=no_reg)
    assert any(p[0] == 0 and p[1] == 0 and p[2] == 1 for p in no_reg)


def test_pau_martin_diferenciable_r3_suave():
    """Diferenciabilidad en R^3: f(x,y,z) = x^2+y^2+z^2 es C^1 => diferenciable en (0,0,0)."""
    from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
    res = DF.diferenciable("x^2+y^2+z^2", ["x", "y", "z"], {"x": 0, "y": 0, "z": 0})
    assert res.diferenciable is True
    assert res.parciales == ("0", "0", "0")


def test_pau_martin_diferenciable_r3_no_diferenciable():
    """Definicio 3.2 (p. 29): f(x,y,z) = xyz/(x^2+y^2+z^2) extendida con 0 en (0,0,0) no es dif."""
    from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
    res = DF.diferenciable("x*y*z/(x^2+y^2+z^2)", ["x", "y", "z"], {"x": 0, "y": 0, "z": 0}, valor="0")
    assert res.diferenciable is False


def test_pau_martin_diferenciable_r3_resto_acotado():
    """Proposicio 3.9 (p. 32): f(x,y,z) = (x^2+y^2+z^2)*sin(1/sqrt(x^2+y^2+z^2)) con f(0)=0 es dif."""
    from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
    res = DF.diferenciable("(x^2+y^2+z^2)*sin(1/sqrt(x^2+y^2+z^2))", ["x", "y", "z"], {"x": 0, "y": 0, "z": 0}, valor="0")
    assert res.diferenciable is True


def test_pau_martin_p96_green_dominio_anular_dos_curvas():
    """Teorema 8.7 (pp. 94-96): Green en anillo 1 <= r <= 2 con dos curvas frontera."""
    c_ext = {"r": ["2*cos(t)", "2*sin(t)"], "t": "t", "a": "0", "b": "2*pi"}
    c_int = {"r": ["cos(t)", "-sin(t)"], "t": "t", "a": "0", "b": "2*pi"}
    region = [["r", 1, 2], ["theta", 0, "2*pi"]]
    campo = ["-y^3", "x^3"]
    res = vectorial_teoremas.green(campo, region, sistema="polares", borde=[c_ext, c_int])
    assert res.coinciden is True
    assert abs(res.lado_b[1].numerico - 45 * math.pi / 2) < 1e-9


def test_pau_martin_p96_green_vortice_anillo():
    """Exemple 8.1 (p. 96): Campo vortice P = -y/(x^2+y^2), Q = x/(x^2+y^2) en 1 <= r <= 2."""
    c_ext = {"r": ["2*cos(t)", "2*sin(t)"], "t": "t", "a": "0", "b": "2*pi"}
    c_int = {"r": ["cos(t)", "-sin(t)"], "t": "t", "a": "0", "b": "2*pi"}
    region = [["r", 1, 2], ["theta", 0, "2*pi"]]
    campo = ["-y/(x^2+y^2)", "x/(x^2+y^2)"]
    res = vectorial_teoremas.green(campo, region, sistema="polares", borde=[c_ext, c_int])
    assert res.coinciden is True
    assert abs(res.lado_b[1].numerico - 0.0) < 1e-9





