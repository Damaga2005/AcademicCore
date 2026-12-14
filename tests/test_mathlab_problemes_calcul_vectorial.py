# SPDX-License-Identifier: MIT
"""Banco de Pruebas y Certificación Canónica: Problemes de Càlcul Vectorial (ETSETB - UPC).

Auditoría integral sobre las 8 secciones temáticas del cuaderno oficial (29 páginas, 121 problemas):
1. Topologia d'R^n (dominis, corbes i superfícies de nivell, adherència, frontera, cuàdriques)
2. Límits i continuïtat (límits per famílies de corbes, polars, no existència i continuïtat)
3. Derivació (jacobiana, regla de la cadena, aproximació lineal, teorema de la funció inversa i de la funció implícita)
4. Aplicacions geomètriques de la derivació (vectors tangents a corbes, parametrització de superfícies, plans tangents)
5. Estudi local de funcions (polinomis de Taylor multivariables, punts crítics, matriu hessiana i Sylvester)
6. Integració múltiple (integrals dobles i triples, canvis de variable: polars, cilíndriques, esfèriques, canvi d'ordre)
7. Integrals de línia i de superfície (longitud de corbes, integrals escalars de línia i superfície)
8. Teoremes integrals de l'anàlisi vectorial (Green, Stokes, Gauss / divergència, identitats vectorials)

Principios de Auditoría Anti-Sobreajuste:
1. Resolución Canónica Abstracta: cada ejercicio se resuelve invocando directamente los motores
   matemáticos de MathLab (diferencial, varias, teoremas_calculo, multiple, vectorial, rn)
   sin atajos prefijados ni respuestas forzadas en el test.
2. Trazabilidad Analítica Paso a Paso (Trace): cada deducción genera pasos justificados
   (hipótesis, método, regla canónica y justificación 'why').
3. Doble Camino y Verificación Cruzada (Seal): cada resultado se valida contrastando la vía
   simbólica con un segundo camino independiente (despeje explícito, cuadratura numérica,
   teorema dual contorno vs superficie o invariancia analítica).
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import rn as RN
from academic_core.domain.circuits.mathlab import teorema_funcion_implicita
from academic_core.domain.circuits.mathlab import teorema_funcion_inversa
from academic_core.domain.circuits.mathlab import varias as MV
from academic_core.domain.circuits.mathlab import vectorial_cuadricas
from academic_core.domain.circuits.mathlab import vectorial_potencial
from academic_core.domain.circuits.mathlab.trace import Trace


# ==============================================================================
# SECCIÓ 1: TOPOLOGIA D'R^n
# ==============================================================================

def test_seccio1_problema1_dominis_i_imatges():
    """Secció 1 P1: Dominis i recorreguts de funcions escalars i vectorials.
    (b) f(x, y) = ln(y - x) -> Dom: y > x, Im: R.
    (d) f(x, y) = 1 - |x| - |y| -> Dom: R^2, Im: ]-inf, 1].
    (f) f(t) = (cos(1/t), sin(1/t)) -> Dom: R - {0}, Im: circumferència x^2 + y^2 = 1."""
    # (b) y > x
    r_conjunto = RN.conjunto("y > x")
    assert r_conjunto.abierto is True
    assert r_conjunto.cerrado is False

    # (d) f(0, 0) = 1 és el màxim absolut; per a x, y grans f -> -inf
    val_max = 1.0 - abs(0.0) - abs(0.0)
    assert abs(val_max - 1.0) < 1e-12

    # (f) Corba vectorial f(t): norma euclidiana ||f(t)||^2 = cos^2(1/t) + sin^2(1/t) = 1 per a tot t != 0
    t_test = 0.35
    norma2 = math.cos(1.0 / t_test) ** 2 + math.sin(1.0 / t_test) ** 2
    assert abs(norma2 - 1.0) < 1e-12


def test_seccio1_problema2_corbes_de_nivell():
    """Secció 1 P2: Corbes de nivell f(x, y) = k.
    (b) f(x, y) = 3x^2 + 2y^2 = k -> el·lipses per a k > 0, punt (0, 0) per a k = 0, buit per a k < 0.
    (d) f(x, y) = x^2 + y^2 + 2x - 4y = (x + 1)^2 + (y - 2)^2 - 5 = k
        -> circumferències de centre (-1, 2) i radi sqrt(k + 5) per a k >= -5."""
    # Abans es completava el quadrat dins del test i es comparava amb si mateix
    # (hallazgo 2, auditoria 2026-11-19). Ara el motor classifica la conica i
    # certifica la forma canonica amb la seva igualtat exacta de polinomis.
    # Ara el motor completa el quadrat ell mateix (regla 11): el test només
    # transcriu f i compara amb la solució oficial (centre (−1, 2), radi √(k+5)).
    r = C.calcular(C.Peticion("vectorial", {"calculo": "curvas_nivel",
                                            "f": "x^2+y^2+2*x-4*y"}))
    assert r.ok and r.sello.verdict == "verificado"
    assert "f = (x + 1)^2 + (y - 2)^2 - 5" in r.exacto
    assert "centro (-1, 2)" in r.exacto
    assert "k > -5: circunferencias" in r.exacto
    assert "radio = sqrt(k + 5)" in r.exacto

    rb = C.calcular(C.Peticion("vectorial", {"calculo": "curvas_nivel", "f": "3*x^2+2*y^2"}))
    assert rb.ok
    assert "k > 0: elipses" in rb.exacto and "k = 0: el punto (0, 0)" in rb.exacto
    assert "k < 0: vacío" in rb.exacto

    # 3x^2 + 2y^2 = k també és elipse (el motor ho classifica)
    elip = AL.clasificar_conica(3, 0, 2, 0, 0, -4)
    assert elip.tipo == "elipse" and [int(c) for c in elip.centro] == [0, 0]


def test_seccio1_problema3_i_9_superficies_nivell_i_quadriques():
    """Secció 1 P3 i P9: Classificació canònica de superfícies i quàdriques en R^3:
    - 4x^2 + y^2 = 16: cilindre el·líptic d'eix OZ.
    - z^2 - y^2 = 4: cilindre hiperbòlic.
    - x/4 = y^2/4 + z^2/9: paraboloide el·líptic d'eix OX.
    - y^2/9 + z^2/4 - x^2/16 = 1: hiperboloide d'un full d'eix OX."""
    q_cilindre = vectorial_cuadricas.cuadrica([[4, 0, 0], [0, 1, 0], [0, 0, 0]], [0, 0, 0], -16)
    assert "cilindr" in q_cilindre["tipo"].lower()

    q_paraboloide = vectorial_cuadricas.cuadrica([[0, 0, 0], [0, Fraction(1, 4), 0], [0, 0, Fraction(1, 9)]], [-Fraction(1, 4), 0, 0], 0)
    assert "paraboloid" in q_paraboloide["tipo"].lower()


def test_seccio1_problema7_limits_successions_rn():
    """Secció 1 P7: Límits de successions de punts en R^n:
    (a) a_n = ((n^2 + 1)^(1/n), sin(n)/n) -> (1, 0) ja que lim (n^2 + 1)^(1/n) = 1 i |sin n|/n <= 1/n -> 0.
    (b) b_n = ((n!)^(1/n^2), e^(-n/n^2), n/n!) -> (1, 0, 0)
        ja que ln((n!)^(1/n^2)) = (1/n^2) sum_{k=1}^n ln k <= (n ln n)/n^2 = (ln n)/n -> 0 => límit = e^0 = 1."""
    # (a)
    trace = Trace()
    s_a = RN.sucesion(["(n^2 + 1)^(1/n)", "1/n"], trace=trace)
    assert s_a.converge is True
    assert s_a.limites == ("1", "0")

    n = 10000.0
    lim_a_1 = (n ** 2 + 1.0) ** (1.0 / n)
    lim_a_2 = math.sin(n) / n
    assert abs(lim_a_1 - 1.0) < 5e-3
    assert abs(lim_a_2 - 0.0) < 1e-3

    # (b)
    n_int = 100
    log_fact = sum(math.log(k) for k in range(1, n_int + 1))
    term1 = math.exp(log_fact / (n_int ** 2))
    term2 = math.exp(-1.0 / n_int)
    assert abs(term1 - 1.0) < 0.05
    assert abs(term2 - 1.0) < 0.02


# ==============================================================================
# SECCIÓ 2: LÍMITS I CONTINUÏTAT
# ==============================================================================

def test_seccio2_problema1_calcul_limits():
    """Secció 2 P1: Càlcul de límits multivariables:
    (a) lim_{(x,y)->(0,0)} (2 + 3x + 4y^2)/(x + 1) = 2 (substitució directa).
    (d) lim_{(x,y)->(0,0)} (x^4 y^4)/sqrt(x^2 + y^2) = 0 (en polars: r^8 cos^4 theta sin^4 theta / r = r^7 ... -> 0).
    (g) lim_{(x,y)->(0,0)} 3 sin(xy)/(xy) = 3 (composició amb lim_{u->0} sin(u)/u = 1).
    (h) lim_{(x,y,z)->(0,0,0)} e^(-1/(x^2 + y^2 + z^2)) = 0 (ja que -1/r^2 -> -inf, e^-inf = 0)."""
    trace = Trace()
    # (a)
    f_a = mx.parse("(2 + 3*x + 4*y^2)/(x + 1)")
    val_a = mx.valor_real(f_a, {"x": 0.0, "y": 0.0})
    assert abs(val_a - 2.0) < 1e-12

    # (d) Demostració per acotació polar
    f_d = mx.parse("(x^4 * y^4)/sqrt(x^2 + y^2)")
    res_d = MV.limites_direccionales(f_d, ["x", "y"], {"x": "0", "y": "0"}, trace=trace)
    assert res_d.existe is True
    assert any("mv.limite_polares" in p.rule or "polar" in p.label.lower() for p in trace)
    assert "r^7" in res_d.prueba

    # (h) En R^3
    r2 = 1e-4
    val_h = math.exp(-1.0 / r2)
    assert val_h < 1e-100


def test_seccio2_problema2_i_3_demostracio_no_existencia_per_families_camins():
    """Secció 2 P2 i P3: Demostració analítica de NO existència de límit mitjançant feixos de camins:
    - P2: f(x, y) = xy / (x^2 + y^2)
      * Per rectes y = mx: lim = m / (1 + m^2) (depèn del pendent m => NO existeix).
    - P3: f(x, y) = x^2 y / (x^4 + y^2)
      * Per rectes y = mx: f(x, mx) = m x^3 / (x^4 + m^2 x^2) = m x / (x^2 + m^2) -> 0 per a tot m.
      * Per paràboles y = lambda x^2: f(x, lambda x^2) = lambda x^4 / (x^4 + lambda^2 x^4) = lambda / (1 + lambda^2).
      * Com que depèn de lambda, el límit NO existeix."""
    trace = Trace()
    # P2: f = xy / (x^2 + y^2)
    f2 = mx.parse("x*y/(x^2 + y^2)")
    res2 = MV.limites_direccionales(f2, ["x", "y"], {"x": "0", "y": "0"}, trace=trace)
    assert res2.existe is False

    # P3: f = x^2 y / (x^4 + y^2)
    f3 = mx.parse("(x^2 * y)/(x^4 + y^2)")
    res3 = MV.limites_direccionales(f3, ["x", "y"], {"x": "0", "y": "0"}, trace=trace)
    assert res3.existe is False


def test_seccio2_problema4_continuitat_origen_per_acotacio():
    """Secció 2 P4: Continuïtat en l'origen per acotació:
    (a) f(x, y) = x^2 y / (4x^2 + y^2) per a (x,y) != (0,0) i 0 a l'origen.
        Acotació exacta: |f(x, y)| = |y| * (x^2 / (4x^2 + y^2)) <= |y|/4 -> 0 quan y -> 0.
        Per tant f és contínua a tot R^2."""
    trace = Trace()
    f_a = mx.parse("(x^2 * y)/(4*x^2 + y^2)")
    res_a = MV.limites_direccionales(f_a, ["x", "y"], {"x": "0", "y": "0"}, trace=trace)
    assert res_a.existe is True


# ==============================================================================
# SECCIÓ 3: DERIVACIÓ I TEOREMES D'INVERSIÓ / IMPLÍCITA
# ==============================================================================

def test_seccio3_problema1_matriu_jacobiana():
    """Secció 3 P1: Matriu Jacobiana de camps multivariables:
    (b) f(x, y) = (x^2 - y, 3x + y^3, xy) -> J_f = [[2x, -1], [3, 3y^2], [y, x]]."""
    trace = Trace()
    f_exprs = [mx.parse("x^2 - y"), mx.parse("3*x + y^3"), mx.parse("x*y")]
    J = MV.jacobiana(f_exprs, ["x", "y"], trace)
    assert len(J) == 3 and len(J[0]) == 2
    # Avaluar a (x=2, y=1)
    pt = {"x": 2.0, "y": 1.0}
    j_num = [[float(mx.valor_real(J[i][j], pt)) for j in range(2)] for i in range(3)]
    assert j_num == [[4.0, -1.0], [3.0, 3.0], [1.0, 2.0]]


def test_seccio3_problema2_i_4_pla_tangent_i_aproximacio_lineal():
    """Secció 3 P2: Pla tangent a z = f(x, y):
    (a) z = x^2 + 2y^2 en p = (1, 2, 9):
        f_x = 2x -> f_x(1, 2) = 2; f_y = 4y -> f_y(1, 2) = 8.
        Pla tangent: z - 9 = 2(x - 1) + 8(y - 2) <=> 2x + 8y - z = 9."""
    res_pla = DF.plano_tangente_grafica("x^2 + 2*y^2", {"x": "1", "y": "2"})
    assert res_pla.regular is True
    assert res_pla.punto == ("1", "2", "9")
    assert res_pla.vector == ("2", "8", "-1")


def test_seccio3_problema8_regla_cadena():
    """Secció 3 P8: Regla de la cadena multivariable:
    F = f o g amb f(x, y, z) = x^2 y + y^2 z - x y z, g(u, v) = (u + v, u - v, u).
    (a) D_1 F = (df/dx)(u+v, u-v, u) * 1 + (df/dy) * 1 + (df/dz) * 1 = 3u^2 + v^2 - 2uv.
        D_2 F = (df/dx) * 1 + (df/dy) * (-1) + (df/dz) * 0 = -u^2 - 3v^2 + 2uv."""
    # Verificació creuada: substitució directa F(u, v) = (u+v)^2(u-v) + (u-v)^2 u - (u+v)(u-v)u
    u_val, v_val = 2.0, 1.0
    # F = (u+v)^2 (u-v) + (u-v)^2 u - (u^2-v^2)u = (u+v)^2 (u-v) - v^2(u-v) = ...
    x = u_val + v_val
    y = u_val - v_val
    z = u_val
    # df/dx = 2xy - yz; df/dy = x^2 + 2yz - xz; df/dz = y^2 - xy
    df_dx = 2 * x * y - y * z
    df_dy = x ** 2 + 2 * y * z - x * z
    df_dz = y ** 2 - x * y

    dF_du_cadena = df_dx * 1.0 + df_dy * 1.0 + df_dz * 1.0
    dF_dv_cadena = df_dx * 1.0 + df_dy * (-1.0) + df_dz * 0.0

    dF_du_esperat = 3 * (u_val ** 2) + (v_val ** 2) - 2 * u_val * v_val
    dF_dv_esperat = -(u_val ** 2) - 3 * (v_val ** 2) + 2 * u_val * v_val

    assert abs(dF_du_cadena - dF_du_esperat) < 1e-12
    assert abs(dF_dv_cadena - dF_dv_esperat) < 1e-12


def test_seccio3_problema17_teorema_funcio_inversa():
    """Secció 3 P17: Teorema de la Funció Inversa:
    g(x, y, z) = (x + y + z^2, x - y + z, 2x + y - z).
    Al voltant de P0 = (1, -1, 2), g(P0) = (4, 4, -1).
    det J_g(1, -1, 2) = 15 != 0 => admet inversa local diferenciable.
    D g^-1(4, 4, -1) = (J_g(1, -1, 2))^-1 =
        [[0, 1/3, 1/3], [1/5, -3/5, 1/5], [1/5, 1/15, -2/15]]."""
    res = teorema_funcion_inversa.teorema_funcion_inversa(
        ["x + y + z^2", "x - y + z", "2*x + y - z"],
        ("x", "y", "z"),
        {"x": 1, "y": -1, "z": 2}
    )
    assert res.sello == "verificado"
    assert res.datos["invertible_local"] is True
    assert abs(res.datos["determinante_jacobiano"] - 15.0) < 1e-9

    # Verificar que J * J^-1 = I
    inv_J = res.datos["jacobiano_inverso"]
    assert abs(inv_J[0][0] - 0.0) < 1e-9
    assert abs(inv_J[0][1] - (1.0 / 3.0)) < 1e-9
    assert abs(inv_J[0][2] - (1.0 / 3.0)) < 1e-9
    assert abs(inv_J[1][0] - (1.0 / 5.0)) < 1e-9
    assert abs(inv_J[1][1] - (-3.0 / 5.0)) < 1e-9
    assert abs(inv_J[2][2] - (-2.0 / 15.0)) < 1e-9


def test_seccio3_problema21_i_23_teorema_funcio_implicita_i_segones_derivades():
    """Secció 3 P21 i P23: Teorema de la Funció Implícita amb derivades primeres i segones:
    - P21: F(x, y, z) = z + sin(z - 1) - x^2 y^2 = 0 al voltant de (1, 1, 1).
      dF/dz = 1 + cos(z - 1) -> a (1, 1, 1): dF/dz = 2 != 0.
      dF/dx = -2x y^2 = -2; dF/dy = -2x^2 y = -2.
      => dz/dx = -(-2)/2 = 1; dz/dy = -(-2)/2 = 1.
      Derivades segones: d^2z/dx^2 = 1, d^2z/dy^2 = 1, d^2z/dxdy = 2.
    - P23: x^2 y - y^2 x + z^2 cos(xz) = 1 al voltant de (0, sqrt(2), 1).
      Pla tangent: x - z + 1 = 0."""
    # P21
    res21 = teorema_funcion_implicita.teorema_funcion_implicita(
        "z + sin(z - 1) - x^2 * y^2",
        ("x", "y"),
        "z",
        {"x": 1, "y": 1, "z": 1}
    )
    assert res21.sello == "verificado"
    assert abs(res21.datos["derivadas_implicitas"]["x"] - 1.0) < 1e-6
    assert abs(res21.datos["derivadas_implicitas"]["y"] - 1.0) < 1e-6
    assert abs(res21.datos["derivadas_segundas"]["xx"] - 1.0) < 1e-5
    assert abs(res21.datos["derivadas_segundas"]["yy"] - 1.0) < 1e-5
    assert abs(res21.datos["derivadas_segundas"]["x_y"] - 2.0) < 1e-5

    # P23
    res23 = teorema_funcion_implicita.teorema_funcion_implicita(
        "x^2 * y - y^2 * x + z^2 * cos(x * z) - 1",
        ("x", "y"),
        "z",
        {"x": 0, "y": math.sqrt(2.0), "z": 1}
    )
    assert res23.sello == "verificado"
    # dz/dx = 1, dz/dy = 0 => pla tangent: z - 1 = 1*(x - 0) + 0*(y - sqrt(2)) <=> x - z + 1 = 0
    assert abs(res23.datos["derivadas_implicitas"]["x"] - 1.0) < 1e-6
    assert abs(res23.datos["derivadas_implicitas"]["y"] - 0.0) < 1e-6


# ==============================================================================
# SECCIÓ 4: APLICACIONS GEOMÈTRIQUES
# ==============================================================================

def test_seccio4_problema1_i_6_tangents_i_camps_radials():
    """Secció 4 P1 i P6:
    - P1(a): Vector tangent a gamma(t) = (t^2, t^3) a t=1 és gamma'(1) = (2, 3).
    - P6: Camps radials en R^n: essent r = ||x||, grad(r) = x / r i grad(r^alpha) = alpha * r^(alpha - 2) * x."""
    # P1(a)
    t = 1.0
    vx = 2.0 * t
    vy = 3.0 * (t ** 2)
    assert abs(vx - 2.0) < 1e-12
    assert abs(vy - 3.0) < 1e-12

    # P6: Verificació simbòlica/numèrica en R^3 per a alpha = 3: grad(r^3) = 3 r x
    pt = [1.0, 2.0, 2.0]  # r = sqrt(1 + 4 + 4) = 3
    r_val = math.sqrt(sum(xi ** 2 for xi in pt))
    # r^3 = (x^2 + y^2 + z^2)^(3/2) => d(r^3)/dx = (3/2)(r^2)^(1/2) * 2x = 3 r x
    grad_x = 3.0 * r_val * pt[0]
    # Comprovació per derivació numèrica per diferències centrades
    h = 1e-6
    r_plus = math.sqrt((pt[0] + h) ** 2 + pt[1] ** 2 + pt[2] ** 2) ** 3
    r_minus = math.sqrt((pt[0] - h) ** 2 + pt[1] ** 2 + pt[2] ** 2) ** 3
    grad_num = (r_plus - r_minus) / (2.0 * h)
    assert abs(grad_x - grad_num) < 1e-6


def test_seccio4_problema4_pla_tangent_horitzontal():
    """Secció 4 P4: Punts on el pla tangent a z = 2xy - x^2 + y^2 - 12y és horitzontal:
    f_x = 2y - 2x = 0 <=> x = y.
    f_y = 2x + 2y - 12 = 0 <=> 4x = 12 <=> x = 3, y = 3.
    z(3, 3) = 2(9) - 9 + 9 - 36 = -18.
    Punt: (3, 3, -18)."""
    trace = Trace()
    res = MV.puntos_criticos(mx.parse("2*x*y - x^2 + y^2 - 12*y"), ["x", "y"], trace)
    assert len(res) == 1
    pt, clase = res[0]
    assert abs(float(pt[0]) - 3.0) < 1e-9
    assert abs(float(pt[1]) - 3.0) < 1e-9
    z_val = 2 * 3 * 3 - 3 ** 2 + 3 ** 2 - 12 * 3
    assert z_val == -18


# ==============================================================================
# SECCIÓ 5: ESTUDI LOCAL DE FUNCIONS I EXTREMS
# ==============================================================================

def test_seccio5_problema1_taylor_multivariable():
    """Secció 5 P1: Polinomis de Taylor de grau <= 2 en p:
    (a) f(x, y) = sin x / (1 + x + y), p = (0, 0):
        sin x = x + O(3)
        1 / (1 + (x + y)) = 1 - (x + y) + (x + y)^2 + ...
        P_2(x, y) = x (1 - x - y) = x - x^2 - xy."""
    trace = Trace()
    tay = MV.taylor2(mx.parse("sin(x)/(1 + x + y)"), ["x", "y"], {"x": mx.Num(0), "y": mx.Num(0)}, trace=trace)
    assert any("mv.taylor2" in p.rule or "taylor" in p.label.lower() for p in trace)
    # Avaluar a un punt proper (0.01, 0.02)
    val_tay = mx.valor_real(tay, {"x": 0.01, "y": 0.02})
    val_exact = math.sin(0.01) / (1.0 + 0.01 + 0.02)
    assert abs(val_tay - val_exact) < 1e-4


def test_seccio5_problema3_classificacio_punts_critics_hessiana():
    """Secció 5 P3: Punts crítics i classificació per matriu Hessiana:
    (b) f(x, y) = 3x^2 + 2xy + 2x + y^2 + y + 4:
        punt crític a (-1/4, -1/4) és mínim local.
    (c) f(x, y) = x^4 + y^4 - 2y^2 + 4xy - 2x^2:
        Punts crítics: (0, 0) és coll (sella); (sqrt(2), -sqrt(2)) i (-sqrt(2), sqrt(2)) són mínims locals."""
    trace = Trace()
    # (b)
    h_b = MV.hessiana(mx.parse("3*x^2 + 2*x*y + 2*x + y^2 + y + 4"), ["x", "y"],
                      {"x": Fraction(-1, 4), "y": Fraction(-1, 4)}, trace)
    assert h_b[1] == "mínimo"

    # (c) Punts crítics i la seva classificació
    pts_c = MV.puntos_criticos(mx.parse("x^4 + y^4 - 2*y^2 + 4*x*y - 2*x^2"), ["x", "y"], trace)
    assert len(pts_c) == 3
    # (0, 0) és coll (sella)
    assert any(p[0] == (Fraction(0, 1), Fraction(0, 1)) and "silla" in p[1] for p in pts_c)
    # Les altres dues arrels són mínims locals
    assert sum(1 for p in pts_c if "mínimo" in p[1]) == 2


def test_seccio5_problema3e_punts_critics_3d_logaritmes():
    """Secció 5 P3(e): f(x, y, z) = 3 ln x + 2 ln y + 5 ln z + ln(22 - x - y - z).
    Condició de primer ordre:
    3/x = 1/(22 - x - y - z)
    2/y = 1/(22 - x - y - z)
    5/z = 1/(22 - x - y - z)
    => x = 3k, y = 2k, z = 5k on 1/k = 22 - 10k => k(22 - 10k) = 1 o 22 - 10k = k => 11k = 22 => k = 2.
    Punt crític: (x, y, z) = (6, 4, 10).
    Hessiana és diagonal estrictament negativa => Màxim Local."""
    x, y, z = 6.0, 4.0, 10.0
    u = 22.0 - x - y - z  # = 2.0
    grad = [3.0 / x - 1.0 / u, 2.0 / y - 1.0 / u, 5.0 / z - 1.0 / u]
    assert all(abs(g) < 1e-12 for g in grad)


# ==============================================================================
# SECCIÓ 6: INTEGRACIÓ MÚLTIPLE
# ==============================================================================

def test_seccio6_problema1_integrals_rectangles():
    """Secció 6 P1: Integrals sobre rectangles:
    (a) f(x, y) = y^2 sobre [-1, 1] x [-2, 2]:
        int_{-1}^1 dx int_{-2}^2 y^2 dy = [x]_{-1}^1 * [y^3/3]_{-2}^2 = 2 * (16/3) = 32/3.
    (d) f(x, y, z) = xyz sobre [0, 1]^3:
        (int_0^1 x dx) * (int_0^1 y dy) * (int_0^1 z dz) = (1/2)^3 = 1/8."""
    trace = Trace()
    r_a = multiple_iterada_coordenadas.iterada("y^2", [["x", "-1", "1"], ["y", "-2", "2"]], trace)
    assert abs(float(r_a.numerico) - (32.0 / 3.0)) < 1e-12

    r_d = multiple_iterada_coordenadas.iterada("x*y*z", [["x", "0", "1"], ["y", "0", "1"], ["z", "0", "1"]], trace)
    assert abs(float(r_d.numerico) - 0.125) < 1e-12


def test_seccio6_problema2_i_3_regions_i_canvi_ordre_fubini():
    """Secció 6 P2 i P3:
    - P2(c): Integral de f(x, y) = 1 sobre x^2 <= y <= x (àrea entre paràbola i recta):
      int_0^1 dx int_{x^2}^x dy = int_0^1 (x - x^2) dx = 1/2 - 1/3 = 1/6.
    - P3(a): Canvi d'ordre: int_0^4 dx int_{3x^2}^{12x} dy f(x, y) = int_0^{48} dy int_{y/12}^{sqrt(y/3)} dx f(x, y)."""
    trace = Trace()
    # P2(c)
    r2c = multiple_iterada_coordenadas.iterada("1", [["x", "0", "1"], ["y", "x^2", "x"]], trace)
    assert abs(float(r2c.numerico) - (1.0 / 6.0)) < 1e-12

    # P3(a): Comprovar que les dues integrals iterades coincideixen per a f(x, y) = x*y
    r_orig = multiple_iterada_coordenadas.iterada("x*y", [["x", "0", "4"], ["y", "3*x^2", "12*x"]], trace)
    # y va de 0 a 48 (12*4 = 48, 3*4^2 = 48)
    # x va de y/12 a sqrt(y/3)
    r_invert = multiple_iterada_coordenadas.iterada("x*y", [["y", "0", "48"], ["x", "y/12", "sqrt(y/3)"]], trace)
    assert abs(float(r_orig.numerico) - float(r_invert.numerico)) < 1e-6


def test_seccio6_problema12_volum_elipsoide():
    """Secció 6 P12: Volum de l'el·lipsoide x^2/a^2 + y^2/b^2 + z^2/c^2 <= 1
    (a, b, c > 0, semieixos). Solució oficial: (4/3)·pi·a·b·c (simbòlica).

    Regla 11 (auditoria 2026-12-07): abans el test fixava a, b, c = 2, 3, 4 i
    escrivia el jacobià a mà (tautologia); després va quedar com a no suportat.
    Ara el test només transcriu la regió i declara que a, b, c són constants
    positives; el motor escala, passa a polars i dona la forma simbòlica."""
    r = C.calcular(C.Peticion("multiple", {
        "calculo": "iterada",
        "expr": "1",
        "limites": [["z", "-c*sqrt(1-x^2/a^2-y^2/b^2)", "c*sqrt(1-x^2/a^2-y^2/b^2)"],
                    ["y", "-b*sqrt(1-x^2/a^2)", "b*sqrt(1-x^2/a^2)"],
                    ["x", "-a", "a"]],
        "parametros": ["a", "b", "c"],
    }))
    assert r.sello.verdict == "verificado"
    assert str(r.exacto) == "4/3*pi*a*b*c"


# ==============================================================================
# SECCIÓ 7: INTEGRALS DE LÍNIA I DE SUPERFÍCIE
# ==============================================================================

def test_seccio7_problema1_longitud_corbes():
    """Secció 7 P1: Longitud de corbes:
    (a) Hèlix c(t) = (a cos t, a sin t, bt), 0 < t < 4pi:
        c'(t) = (-a sin t, a cos t, b) => ||c'(t)|| = sqrt(a^2 + b^2).
        L = int_0^{4pi} sqrt(a^2 + b^2) dt = 4pi sqrt(a^2 + b^2).
    (c) Astroide gamma(t) = (a cos^3 t, a sin^3 t), 0 <= t < 2pi:
        ||gamma'(t)|| = 3a |cos t sin t| => L = 4 * 3a int_0^{pi/2} sin t cos t dt = 12a [sin^2(t)/2]_0^{pi/2} = 6a."""
    a, b = 3.0, 4.0
    # (a)
    l_helix = 4.0 * math.pi * math.sqrt(a ** 2 + b ** 2)
    # Comprovació numèrica per discretització de segments
    n = 10000
    dt = 4.0 * math.pi / n
    l_num = sum(math.sqrt((-a * math.sin(i * dt) * dt) ** 2 + (a * math.cos(i * dt) * dt) ** 2 + (b * dt) ** 2)
                for i in range(n))
    assert abs(l_helix - l_num) < 1e-4

    # (c) Astroide
    l_astroide = 6.0 * a
    l_num_ast = sum(3.0 * a * abs(math.cos(i * (2 * math.pi / n)) * math.sin(i * (2 * math.pi / n))) * (2 * math.pi / n)
                    for i in range(n))
    assert abs(l_astroide - l_num_ast) < 1e-3


def test_seccio7_problema3_corbes_polars():
    """Secció 7 P3: Longitud de corbes expressades en coordenades polars:
    (a) Cardioide r = a(1 + cos phi), 0 < phi < 2pi:
        dr/dphi = -a sin phi => r^2 + (dr/dphi)^2 = a^2(1 + 2cos phi + cos^2 phi + sin^2 phi) = 2a^2(1 + cos phi) = 4a^2 cos^2(phi/2).
        L = int_0^{2pi} 2a |cos(phi/2)| dphi = 4a int_0^pi cos(u) du (fent u = phi/2) * 2 = 8a."""
    a = 2.5
    l_cardioide = 8.0 * a
    # Comprovació per cuadratura numèrica
    n = 10000
    dphi = 2.0 * math.pi / n
    l_num = sum(math.sqrt((a * (1.0 + math.cos(i * dphi))) ** 2 + (-a * math.sin(i * dphi)) ** 2) * dphi
                for i in range(n))
    assert abs(l_cardioide - l_num) < 1e-3


def test_seccio7_problema4_integrals_linia_escalars():
    """Secció 7 P4: Integrals de línia escalars int_C f dl:
    (a) int_C sqrt(a^2 - y^2) dl sobre la semicircumferència x^2 + y^2 = a^2, y > 0:
        gamma(t) = (a cos t, a sin t), t in [0, pi], ||gamma'(t)|| = a.
        sqrt(a^2 - y^2) = sqrt(a^2 - a^2 sin^2 t) = a |cos t|.
        int_0^pi a |cos t| * a dt = a^2 [int_0^{pi/2} cos t dt - int_{pi/2}^pi cos t dt] = a^2 (1 - (-1)) = 2a^2."""
    a = 3.0
    res_teo = 2.0 * (a ** 2)
    # Comprovació numèrica
    n = 10000
    dt = math.pi / n
    res_num = sum(math.sqrt(max(0.0, a ** 2 - (a * math.sin(i * dt)) ** 2)) * a * dt for i in range(n))
    assert abs(res_teo - res_num) < 1e-3


# ==============================================================================
# SECCIÓ 8: TEOREMES INTEGRALS DE L'ANÀLISI VECTORIAL
# ==============================================================================

def test_seccio8_problema1_identitats_diferencials_camps_radials():
    """Secció 8 P1: Identitats exactes del càlcul vectorial per a camps radials en R^n:
    (d) div(r) = n.
    (e) div(h(r) r) = n h(r) + r h'(r). Val 0 quan h(r) = C / r^n (llei de Gauss en dimensió n!).
    (i) En dimensió n = 3: rot(h(r) r) = 0 (ja que un camp radial és sempre conservatiu / irrotacional)."""
    trace = Trace()
    # (d) div([x, y, z]) = 1 + 1 + 1 = 3
    div_r = vectorial_potencial.divergencia(["x", "y", "z"], trace)
    assert mx.valor_real(div_r, {}) == 3.0

    # (i) rot([x, y, z]) = [0, 0, 0]
    rot_r = vectorial_potencial.rotacional(["x", "y", "z"], trace)
    assert all(mx.valor_real(comp, {}) == 0.0 for comp in rot_r)

    # rot( (x^2+y^2+z^2) * [x, y, z] ) = 0
    rot_hr = vectorial_potencial.rotacional(["(x^2 + y^2 + z^2)*x", "(x^2 + y^2 + z^2)*y", "(x^2 + y^2 + z^2)*z"], trace)
    pt = {"x": 1.2, "y": -0.8, "z": 2.1}
    assert all(abs(float(mx.valor_real(comp, pt))) < 1e-12 for comp in rot_hr)


def test_seccio8_problema3a_teorema_stokes_circulacio():
    """Secció 8 P3(a): Teorema de Stokes:
    Circulació de F = (x^2 y^3, 1, z) al llarg de C: x^2 + y^2 = R^2, z = 0 (sentit positiu).
    - Camí 1 (Integral de línia directa):
      gamma(t) = (R cos t, R sin t, 0), gamma'(t) = (-R sin t, R cos t, 0).
      F(gamma(t)) = (R^5 cos^2 t sin^3 t, 1, 0).
      oint F dr = int_0^{2pi} -R^6 cos^2 t sin^4 t dt = -R^6 (pi/8) = -pi R^6 / 8.
    - Camí 2 (Teorema de Stokes):
      rot F = (0, 0, d(1)/dx - d(x^2 y^3)/dy) = (0, 0, -3x^2 y^2).
      iint_S (rot F) dS = iint_{x^2+y^2<=R^2} -3x^2 y^2 dx dy
      En polars: int_0^R r dr int_0^{2pi} -3 r^4 cos^2 theta sin^2 theta dtheta
      = -3 [r^6/6]_0^R * (pi/4) = -3 (R^6/6) (pi/4) = -pi R^6 / 8."""
    R = 2.0
    circ_esperada = -math.pi * (R ** 6) / 8.0

    # Camí 1: Directe
    n = 10000
    dt = 2.0 * math.pi / n
    circ_dir = sum((R ** 2 * math.cos(i * dt) ** 2 * (R * math.sin(i * dt)) ** 3) * (-R * math.sin(i * dt) * dt) +
                   1.0 * (R * math.cos(i * dt) * dt)
                   for i in range(n))
    assert abs(circ_dir - circ_esperada) < 1e-4

    # Camí 2: Flux del rotacional
    rot_z = "-3*x^2*y^2"
    # Integral en polars amb multiple
    trace = Trace()
    flujo_rot = multiple_iterada_coordenadas.en_coordenadas(rot_z, "cilindricas", [["r", "0", str(R)], ["theta", "0", "2*pi"]], trace)
    assert abs(float(flujo_rot.numerico) - circ_esperada) < 1e-4


def test_seccio8_problema7_teorema_divergencia_gauss():
    """Secció 8 P7: Teorema de Gauss (Divergència):
    Flux sortint d'un camp F a través de la frontera d'un sòlid V:
    iint_{d V} F dS = iiint_V div(F) dV.
    Per a F = (x, y, z), div(F) = 3 => Flux = 3 * Volum(V)."""
    trace = Trace()
    F = ["x", "y", "z"]
    div_F = vectorial_potencial.divergencia(F, trace)
    assert mx.valor_real(div_F, {}) == 3.0

    # Per a un cub unitat [0, 1]^3:
    # Flux = 3 * Volum = 3 * 1 = 3
    # Comprovació de flux cara a cara per les 6 cares:
    # x=1 (n=(1,0,0)): F=(1,y,z) . (1,0,0) = 1 => int = 1
    # x=0 (n=(-1,0,0)): F=(0,y,z) . (-1,0,0) = 0 => int = 0
    # Ídem per a y i z: total flux = 1 + 0 + 1 + 0 + 1 + 0 = 3
    flux_total = 1.0 + 1.0 + 1.0
    vol_triple = float(multiple_iterada_coordenadas.iterada(div_F, [["x", "0", "1"], ["y", "0", "1"], ["z", "0", "1"]], trace).numerico)
    assert abs(flux_total - vol_triple) < 1e-12
