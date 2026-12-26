"""Valores esperados de las muestras canónicas de ``pulido`` (criterio 10).

Hasta la auditoría del 2026-12-07 el certificador comprobaba la **forma** de
cada resultado (traza, porqué, sello, accesibilidad, tiempo, determinismo) pero
no su **valor**: una derivada que devolviese «999·x» con sello «verificado»
pasaba. Este módulo da, para cada muestra, la respuesta correcta obtenida por un
camino independiente del motor:

* calculada a mano o con una fórmula cerrada escrita aquí (binomial, VAN,
  Bragg…), nunca copiada de la salida del motor;
* comprobada contra SymPy/mpmath en ``tests/test_mathlab_pulido_esperados.py``
  allí donde SymPy sabe hacerlo.

Las comprobaciones de texto buscan fragmentos de la respuesta (sin espacios) en
la salida, así que dependen del formato de presentación: si un cambio de formato
las rompe, se corrige el fragmento, **no** se copia la nueva salida sin volver a
derivar el valor. Una operación sin entrada aquí se cuenta aparte como «sin
valor esperado» (no suma como comprobada).

Spec: MATH_LAB ML-11, valores esperados de pulido (criterio 10) (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Esperado.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser


@dataclass(frozen=True)
class Esperado:
    comprueba: Callable[[C.Resultado], str | None]   # None = coincide; texto = motivo
    fuente: str


def _plano(s) -> str:
    return re.sub(r"\s+", "", str(s))


def _valor(r: C.Resultado) -> complex | None:
    if r.aproximado is not None:
        return complex(r.aproximado)
    if r.exacto_expr is not None:
        v = mvexpr_evaluacion_especiales.evaluate(r.exacto_expr, {})
        return None if v is None else complex(v)
    try:    # «1», «3/4·π»: el texto exacto, si es una constante legible
        v = mvexpr_evaluacion_especiales.evaluate(mvexpr_parser.parse(str(r.exacto).replace("·", "*").replace("π", "pi")), {})
    except Exception:  # noqa: BLE001
        return None
    return None if v is None else complex(v)


def _num(esperado, tol: float = 1e-9, fuente: str = "a mano") -> Esperado:
    def comprueba(r: C.Resultado) -> str | None:
        v = _valor(r)
        if v is None:
            return "sin valor numérico que comparar"
        e = complex(esperado)
        if abs(v - e) > tol * max(1.0, abs(e)):
            return f"vale {v:.12g}, se esperaba {e:.12g}"
        return None
    return Esperado(comprueba, fuente)


def _txt(*fragmentos: str, fuente: str = "a mano") -> Esperado:
    def comprueba(r: C.Resultado) -> str | None:
        salida = _plano(r.exacto)
        faltan = [f for f in fragmentos if _plano(f) not in salida]
        return f"falta {faltan} en «{str(r.exacto)[:120]}»" if faltan else None
    return Esperado(comprueba, fuente)


def _numero_tras(etiqueta: str, esperado: float, tol: float,
                 fuente: str = "fórmula cerrada") -> Esperado:
    def comprueba(r: C.Resultado) -> str | None:
        m = re.search(re.escape(etiqueta) + r"\s*=?\s*(-?[\d.]+)", str(r.exacto))
        if not m:
            return f"no aparece «{etiqueta}»"
        v = float(m.group(1))
        return None if abs(v - esperado) <= tol else f"{etiqueta} = {v}, se esperaba {esperado:.6g}"
    return Esperado(comprueba, fuente)


def _montecarlo(r: C.Resultado) -> str | None:
    # P(X = 2) con X ~ B(5, 1/2) = C(5,2)/2⁵ = 10/32; la estimación debe caer a
    # menos de 4 errores típicos (σ = √(p(1−p)/N) con N = 20000)
    p = Fraction(10, 32)
    sigma = math.sqrt(float(p * (1 - p)) / 20000)
    v = _valor(r)
    if v is None:
        return "sin estimación"
    return None if abs(v.real - float(p)) < 4 * sigma else f"{v.real} lejos de 5/16"


_BINOM_50_27 = Fraction(sum(math.comb(50, k) for k in range(28)), 2 ** 50)
_VAN = -1000 + sum(500 / 1.05 ** k for k in (1, 2, 3))
_BRAGG_2THETA = 2 * math.degrees(math.asin(1.54 / (2 * 4.0)))

# --- referencias añadidas el 2026-12-07 (antes «sin valor esperado») ---------

# arco de radio 1, λ = sen(θ/2), θ ∈ [0, 2π]: Q = R·m·(cos 0 − cos π) = 4;
# Ex = −K∫λ·cos θ dθ = 4K/3 (∫ sen(θ/2)cos θ = −4/3), Ey = 0, V = K·Q/R = 4K
_K_COULOMB = 1 / (4 * math.pi * 8.8541878128e-12)          # CODATA 2018
_ARCO = ("Q = 4 C", f"E(O) = ({4 * _K_COULOMB / 3:.4g}, 0)", f"V(O) = {4 * _K_COULOMB:.6g} V")


def _gd_cuadratica() -> str:
    # J = ½wᵀQw − bᵀw, Q = diag(2, 1), b = (1, 1), η = 0.4, w₀ = 0: cada
    # coordenada se acerca a w* = (1/2, 1) con razón (1 − ηλ); J − J* = ½Σλeᵢ²
    J_opt = -0.5 * (1 / 2 + 1)
    def J(k):
        return J_opt + 0.5 * (2 * (0.2 ** k * 0.5) ** 2 + 1 * (0.6 ** k * 1) ** 2)
    return f"J: {J(1):.6g} → {J(20):.6g}"   # la traza empieza tras el primer paso


def _kalman() -> Esperado:
    # recursión escalar escrita aquí: predicción P⁻ = P + q, K = P⁻/(P⁻ + r)
    xs, P = 0.0, 1.0
    for zk in (1.0, 1.1):
        Pm = P + 0.01
        K = Pm / (Pm + 0.1)
        xs, P = xs + K * (zk - xs), (1 - K) * Pm
    Pinf = (0.01 + math.sqrt(0.01 ** 2 + 4 * 0.01 * 0.1)) / 2   # P⁻ estacionaria
    return _txt(f"x̂ = {xs:.6f}", f"P = {P:.6e}", f"P_∞ = {Pinf:.6e}", f"K = {K:.6f}",
                fuente="recursión escalar de Kalman y Riccati estacionaria a mano")


# ‖eˣ − proyección sobre ℝ₂[x]‖² en L²[0, 1] = ‖f‖² − Σ ⟨f, φₖ⟩²/‖φₖ‖² con la
# base de Legendre desplazada φ = 1, x − ½, x² − x + ⅙ (‖φ‖² = 1, 1/12, 1/180)
_e = math.e
_HILBERT = ((_e ** 2 - 1) / 2 - ((_e - 1) ** 2 + 12 * (1 - (_e - 1) / 2) ** 2
                                 + 180 * ((7 * _e - 19) / 6) ** 2))

ESPERADOS: dict[str, Esperado] = {
    "derivar": _txt("3·x² + 2"),
    "gradiente": _txt("'x': '2·x·y'", "'y': 'x²'"),
    "simplificar": _num(1),
    "transformar": _txt("sen(x)·cos(y)", "cos(x)·sen(y)"),
    "modular": _txt("≡ 4 (mod 11)", fuente="3·4 = 12 ≡ 1"),
    "lineal": _txt("det = -2"),
    "matriz": _txt("[1, 2; 3, 4]", fuente="A·I = A"),
    "teorema_lineal": _txt("p(A) = 0"),
    "programacion_lineal": _txt("12, en x = 4, y = 0", "0, en x = 0, y = 0", fuente="f(0,0) = 0, f(4,0) = 12, f(3,1) = 11, f(0,2) = 4"),
    "diferenciabilidad": _txt("diferenciable: no",
                              fuente="derivada direccional en (1,1)/√2 = 1/(2√2) ≠ ∇f·u = 0"),
    "racional": _txt("s + 1"),
    "evaluar": _num(9),
    "igualdad": _txt("True"),
    "integrar": _num(Fraction(1, 3)),
    "resolver": _txt("'2'"),
    "resolver_inequidad": _txt("(1/6·π, 5/6·π)"),
    "ramas": _txt("π - x", "x ∈ [-1/2·π, 1/2·π]"),
    "aproximar": _num(math.sqrt(2), 1e-15),
    "complejo": _txt("2i"),
    "fasor": _txt("3·cos(1/4*pi + 2*t)"),
    "caracteristicas": _txt("ceros: -1, 1"),
    "edo": _txt("-1/2*cos(t)*t", fuente="yp = −t·cos t/2 (resonancia)"),
    "laplace": _txt("(s + 1)/s^2", "Re s > 0", fuente="L{t·u(t−1)} = e^{−s}(1/s² + 1/s)"),
    "fourier": _txt("aₙ = 0", "bₙ = -2*(-1)^n/n", fuente="f(t) = t en (−π, π)"),
    "transformada_z": _txt("2·z/(4·z^2 - 4·z + 1)", "|z| > 1/2",
                           fuente="Z{n·aⁿ} = a·z/(z − a)², a = 1/2"),
    "contorno": _txt("cos(x) + 2*sin(x)"),
    "distribucion": _txt("δ(t) − δ(t − 1)"),
    "dimensional": _txt("homogénea"),
    "comprobar_gradiente": _txt("'x': 'y'", "'y': 'x'"),
    "markov": _txt("π = (2/5, 3/5)", fuente="π₀/2 = π₁/3"),
    "cola_mm1": _txt("Clientes en el sistema (L)': '1'", "Tiempo en el sistema (W)': '1'"),
    "grafo": _txt("a → b → c"),
    "huffman": _txt("L = 3/2"),
    "convencion": _txt("6.0206 dB", fuente="20·log10(2)"),
    "limite": _num(1),
    "estudio": _txt("crece en: (−∞, -1) ∪ (1, +∞)", "decrece en: (-1, 1)"),
    "extremos_absolutos": _txt("máximo absoluto 4 en x = 2", "mínimo absoluto 0 en x = 0"),
    "soluciones": _txt("1 solución", fuente="x³ + x − 1 es creciente: una raíz real"),
    "impropia": _num(1),
    "serie": _txt("converge absolutamente"),
    "taylor": _txt("1 + x + 1/2·x² + 1/6·x³", "79/48"),
    "primitiva": _txt("-4·ln|x - 1| + 5·ln|x - 2|", fuente="fracciones simples"),
    "tfc": _txt("2*exp(-(x^2)^2)*x"),
    "inversa": _txt("= 1/4", fuente="f(1) = 2, f′(1) = 4"),
    "a_trozos": _txt("a = 2", "b = -1"),
    "teorema": _txt("c = 2"),
    "riemann": _txt("izquierda: 0.285", "derecha: 0.385", "punto medio: 0.3325",
                    "trapecio: 0.335", fuente="Σ i²/1000"),
    "metodo_numerico": _num(math.sqrt(2), 1e-12),
    "aplicacion_integral": _txt("= 1 ≈", fuente="1/6 + 5/6"),
    "algebra": _txt("λ = 1, 3"),
    "gamma": _num(24),
    "multivar": _txt("(0, 0): mínimo"),
    "numericos": _txt("R = 1", "[-1, 1)"),
    "operadores": _txt("∇²V = 0"),
    "vectorial": _txt("φ = x^2*y"),
    "geometria": _txt("y = 2·x", "(2, 4)", "2·√5"),
    "vectores": _txt("(-1, -1, 1)"),
    "factorizar": _txt("(x - 1)·(x + 1)·(x² + 1)"),
    "polinomios": _txt("cociente = x² + x + 3", "resto = 4"),
    "multiple": _num(Fraction(1, 8)),
    "rn": _txt("no abierto", "cerrado", "acotado", "compacto"),
    "quintica": _txt("resoluble", fuente="x⁵ − 5x + 12: grupo de Galois D₅"),
    "espacios": _txt("dim(F+G) = 3", "dim(F∩G) = 1"),
    "probabilidad": _txt("3/20", "1/3", "2/3", fuente="Bayes"),
    "variable_aleatoria": _num(3 * math.exp(-2)),
    "vector_aleatorio": _txt("'Cov': '1/16'", "'ρ²': '1/15'"),
    "aproximacion_normal": _txt(f"'exacta': '{_BINOM_50_27}'", fuente="Σ C(50,k)/2⁵⁰, k ≤ 27"),
    "estadistica": _txt("'media': '22/5'", "'varianza (n)': '66/25'",
                        "'cuasivarianza (n − 1)': '33/10'"),
    "intervalo_confianza": _txt("9.497", "10.902", fuente="10.2 ± t₁₉·1.5/√20"),
    "contraste": _txt("'estadístico': '2'", "no se rechaza"),
    "regresion": _txt("'a': '2/3'", "'b': '3/2'"),
    "estimador": _txt("'MV λ': '2'"),
    "proceso": _num(2 * math.exp(-2)),
    "tabla_estadistica": _num(1.959963984540054, 1e-9, fuente="Φ⁻¹(0.975)"),
    "comunicaciones": _num(math.exp(-1), fuente="S = G·e^{−G}"),
    "montecarlo": Esperado(_montecarlo, "B(5, 1/2): 10/32 ± 4σ"),
    "senales": _txt("[1, 3, 5, 3]"),
    "polarizacion": _txt("A = 1", "φ = 0"),
    "demuestra": _txt("c = 0"),
    "discreta": _txt("3 de 4 casos", "'p = V, q = F': 'falsa'"),
    "codigos": _txt("KROD"),
    "deteccion": _txt("1.5", "0.5"),
    "refuerzo": _txt("t = 2", "P(→0) = 1"),
    "finanzas": _numero_tras("VAN", _VAN, 1e-3),
    "ejercicio": _txt("'-12/5'"),                           # 3x − 7 = 8x + 5
    "compleja": _num(-0.5j),
    "residuo": _num(-0.5j),
    "laurent": _txt("1/z² + 1/z + 1/2 + 1/6·z"),
    "integral_contorno": _num(0, fuente="Res(i) + Res(−i) = 0"),
    "edp": _txt("= sen(πx)·senh(πy)/senh(π)"),
    "especiales": _txt("3/2·x² - 1/2"),
    "legendre": _txt("3/2·x² - 1/2"),
    "armonicos": _txt("√(3/4/π)·cos(theta)"),
    "bessel": _txt("-1/4·x² + 1/64·x⁴ + 1"),
    "gestion_proyectos": _txt("Duración del Proyecto: 2.00"),
    "cpm": _txt("Duración del Proyecto: 2.00"),
    "pert": _txt("Te: 2.00", "0.1111"),
    "evm": _txt("CPI = 0.8182", "SPI = 0.9000"),
    "ml_avanzado": _txt("Pérdida Total = 0.000000"),
    "vae": _txt("Pérdida Total = 0.000000"),
    "autograd": _txt("Salida [y] = 4.000000", "∂L/∂x = 4.000000"),
    "gan": _txt("0.210721", "2.302585", fuente="−2·ln 0.9, −ln 0.1"),
    "atencion": _txt("[2.0000]"),
    "triangulo": _num(35 * math.sqrt(3) / 4, 1e-12, fuente="½·5·7·sen 60°"),
    "porcentajes": _num(25),
    "impuestos": _num(7165.5, fuente="12450·19 % + 7750·24 % + 9800·30 %"),
    "transformacion_grafica": _txt("g(x) = -2*(x - 3)^2 + 1"),
    "ieee754": _txt("0x3F800000"),
    "ieee754_operacion": _num(3.0),
    "matlab": _txt("Resultado (numero_escalar): -2"),
    "octave": _txt("Resultado (numero_escalar): -2"),
    "robotica": _txt("x=1.0000", "y=0.0000"),
    "cinematica": _txt("x=1.0000", "y=0.0000"),
    "pid": _num(1.0),
    "cristalografia": _num(_BRAGG_2THETA, 1e-9, fuente="2θ = 2·asin(λ/2d)"),
    "bragg": _num(_BRAGG_2THETA, 1e-9, fuente="2θ = 2·asin(λ/2d)"),
    "fiabilidad": _num(0.9),
    "trayectorias_ortogonales": _txt("x^2 + y^2 = 2*K*y"),
    "trayectorias": _txt("x^2 + y^2 = 2*K*y"),
    "cotas": _txt("demostrada"),
    "sup_inf": _txt("sup = 3", "inf = 1/2"),
    "sustitucion_euler": _txt("ln|x + √(x² + 1)|"),
    "grandes_numeros": _txt("'cota': '5/16'", fuente="Var/(nε²) = (1/4)/(20/25)"),
    "grupos": _txt("'orden': 6"),
    "verifica_demostracion": _txt("'veredicto': 'probada'"),
    "campos": _txt(*_ARCO, fuente="arco λ = sen(θ/2): Q = 4, Ex = 4K/3, V = 4K"),
    "fisica": _txt("x = -1 (inestable)", "x = 1 (estable)",
                   fuente="U = x³ − 3x: U′ = 0 en ±1, U″ = 6x"),
    "informacion": _txt("H = 1.5 bits", fuente="½·1 + 2·¼·2"),
    "aprende": _txt(_gd_cuadratica(), fuente="razones (1 − ηλ) en la base propia"),
    "kalman": _kalman(),
    "hilbert": _num(_HILBERT, 1e-6, fuente="‖f‖² − Σ⟨f, φₖ⟩²/‖φₖ‖², Legendre desplazada"),
    "proyeccion_l2": _num(_HILBERT, 1e-6, fuente="‖f‖² − Σ⟨f, φₖ⟩²/‖φₖ‖², Legendre desplazada"),
}

#: muestras sin valor esperado independiente todavía, con el motivo
SIN_ESPERADO: dict[str, str] = {
    "pulido": "es el propio certificador (metaoperación): su valor es el informe de las demás",
}
