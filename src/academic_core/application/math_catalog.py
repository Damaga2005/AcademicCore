# SPDX-License-Identifier: MIT
"""El catálogo de Matemáticas: qué operaciones hay, cómo se llaman, a qué bloque pertenecen y con qué ejemplos.

Las operaciones y sus muestras son las del motor (``contrato.operaciones`` y ``pulido.MUESTRAS``). Los demás ejemplos, uno por cada
cálculo distinto de una operación, están en ``resources/math_examples.json``: entradas que el motor resuelve y sus pruebas ya usaban.
"""

from __future__ import annotations

import importlib
import json
import pkgutil
import unicodedata
from functools import lru_cache
from pathlib import Path

from academic_core.domain.circuits import mathlab as _ml
from academic_core.domain.circuits.mathlab import contrato as C

#: §9: bloques 0 a 7 y los cuatro grupos de v2; cada operación en su bloque
BLOQUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("0 · Aritmética y álgebra", ("simplificar", "evaluar", "racional", "factorizar",
                                  "polinomios", "resolver",
                                  "resolver_inequidad", "igualdad", "transformar", "dimensional",
                                  "quintica", "porcentajes", "impuestos", "cotas", "sup_inf", "grupos", "verifica_demostracion")),
    ("1 · Funciones", ("ramas", "caracteristicas", "estudio", "soluciones", "transformacion_grafica",
                       "triangulo")),
    ("2 · Cálculo", ("derivar", "limite", "taylor", "integrar", "primitiva", "riemann", "impropia",
                     "tfc", "inversa", "teorema", "aplicacion_integral", "extremos_absolutos",
                     "a_trozos", "aproximar", "serie", "gamma", "diferenciabilidad",
                     "compleja", "residuo", "laurent", "integral_contorno", "sustitucion_euler")),
    ("3 · Álgebra lineal", ("algebra", "lineal", "matriz", "teorema_lineal", "espacios", "programacion_lineal",
                            "complejo")),
    ("4 · Vectorial", ("geometria", "rn", "gradiente", "multivar", "multiple", "vectorial", "vectores", "operadores",
                       "comprobar_gradiente")),
    ("5 · EDO y transformadas", ("edo", "laplace", "fourier", "transformada_z", "contorno",
                                 "distribucion", "edp", "especiales", "legendre", "armonicos", "bessel",
                                 "hilbert", "proyeccion_l2", "trayectorias", "trayectorias_ortogonales")),
    ("6 · Probabilidad", ("probabilidad", "variable_aleatoria", "vector_aleatorio",
                          "aproximacion_normal", "estadistica", "intervalo_confianza", "contraste",
                          "regresion", "estimador", "proceso", "tabla_estadistica", "comunicaciones",
                          "montecarlo", "cola_mm1", "grandes_numeros")),
    ("7 · Numéricos", ("metodo_numerico", "numericos", "ieee754", "ieee754_operacion", "matlab", "octave")),
    ("Discreta y códigos", ("discreta", "modular", "codigos", "informacion", "huffman", "grafo",
                            "demuestra", "gestion_proyectos", "cpm", "pert", "evm")),
    ("Datos e IA", ("markov", "refuerzo", "aprende", "finanzas", "ml_avanzado", "autograd", "vae", "gan", "atencion")),
    ("Señales y detección", ("senales", "deteccion", "fasor", "polarizacion", "robotica", "cinematica", "pid", "kalman")),
    ("Campos y física", ("campos", "fisica", "cristalografia", "bragg", "fiabilidad")),
)

BLOCKS = tuple((name.split(" · ", 1)[-1], ops) for name, ops in BLOQUES)
#: Fuera de los bloques: el generador de ejercicios (tiene su pantalla), la auditoría interna y las convenciones de dB.
_HIDDEN = frozenset({"ejercicio", "pulido", "convencion"})

NAMES = {
    "simplificar": "Simplificar", "evaluar": "Evaluar en un punto", "racional": "Fracción algebraica", "factorizar": "Factorizar", "polinomios": "Polinomios", "resolver": "Resolver una ecuación",
    "resolver_inequidad": "Resolver una inecuación", "igualdad": "¿Son iguales?", "transformar": "Transformar una expresión", "dimensional": "Análisis dimensional", "quintica": "Ecuación de quinto grado",
    "porcentajes": "Porcentajes y regla de tres", "impuestos": "Impuestos por tramos", "cotas": "Demostrar una desigualdad", "sup_inf": "Supremo e ínfimo", "grupos": "Grupos", "verifica_demostracion": "Comprobar una demostración",
    "ramas": "Ramas de las inversas", "caracteristicas": "Características de una gráfica", "estudio": "Estudio completo de una función", "soluciones": "Soluciones reales", "transformacion_grafica": "Trasladar y escalar una gráfica", "triangulo": "Resolver un triángulo",
    "derivar": "Derivar", "limite": "Límite", "taylor": "Polinomio de Taylor", "integrar": "Integral definida", "primitiva": "Primitiva", "riemann": "Sumas de Riemann", "impropia": "Integral impropia", "tfc": "Teorema fundamental del cálculo",
    "inversa": "Derivada de la inversa", "teorema": "Teoremas de cálculo", "aplicacion_integral": "Áreas, volúmenes y longitudes", "extremos_absolutos": "Máximo y mínimo absolutos", "a_trozos": "Funciones a trozos", "aproximar": "Valor aproximado", "serie": "Series",
    "gamma": "Función gamma", "diferenciabilidad": "Diferenciabilidad", "compleja": "Variable compleja", "residuo": "Residuo", "laurent": "Serie de Laurent", "integral_contorno": "Integral de contorno", "sustitucion_euler": "Sustitución de Euler",
    "algebra": "Autovalores y descomposiciones", "lineal": "Determinantes y sistemas", "matriz": "Operaciones con matrices", "teorema_lineal": "Teoremas de álgebra lineal", "programacion_lineal": "Programación lineal", "espacios": "Espacios vectoriales", "complejo": "Números complejos",
    "geometria": "Rectas, planos y cónicas", "rn": "Conjuntos y vectores de ℝⁿ", "gradiente": "Gradiente", "multivar": "Funciones de varias variables", "multiple": "Integral múltiple", "vectorial": "Cálculo vectorial", "vectores": "Producto escalar y vectorial", "operadores": "Rotacional, divergencia y laplaciano",
    "comprobar_gradiente": "Comprobar un gradiente", "edo": "Ecuación diferencial", "laplace": "Transformada de Laplace", "fourier": "Fourier", "transformada_z": "Transformada Z", "contorno": "Problema de contorno", "distribucion": "Deltas y escalones",
    "edp": "Ecuación en derivadas parciales", "especiales": "Funciones especiales", "legendre": "Polinomios de Legendre", "armonicos": "Armónicos esféricos", "bessel": "Función de Bessel", "hilbert": "Aproximación en L²", "proyeccion_l2": "Proyección en L²",
    "trayectorias": "Familias de curvas", "trayectorias_ortogonales": "Trayectorias ortogonales", "probabilidad": "Probabilidad", "variable_aleatoria": "Variable aleatoria", "vector_aleatorio": "Vector aleatorio", "aproximacion_normal": "Aproximación por la normal",
    "estadistica": "Estadística descriptiva", "intervalo_confianza": "Intervalo de confianza", "contraste": "Contraste de hipótesis", "regresion": "Recta de regresión", "estimador": "Estimadores", "proceso": "Procesos estocásticos", "tabla_estadistica": "Tablas estadísticas",
    "comunicaciones": "Acceso al medio (ALOHA)", "montecarlo": "Montecarlo", "cola_mm1": "Colas de espera", "grandes_numeros": "Ley de los grandes números", "metodo_numerico": "Newton, bisección, Simpson…", "numericos": "Cálculo numérico", "ieee754": "Número en IEEE 754",
    "ieee754_operacion": "Operación en IEEE 754", "matlab": "Código MATLAB", "octave": "Código Octave", "discreta": "Lógica y complejidad", "modular": "Aritmética modular", "codigos": "Códigos y cifrado", "informacion": "Teoría de la información", "huffman": "Código de Huffman",
    "grafo": "Grafos", "demuestra": "Demostrar", "gestion_proyectos": "Gestión de proyectos", "cpm": "Camino crítico (CPM)", "pert": "PERT", "evm": "Valor ganado (EVM)", "markov": "Cadena de Markov", "refuerzo": "Aprendizaje por refuerzo", "aprende": "Descenso de gradiente y redes",
    "finanzas": "Finanzas", "ml_avanzado": "Modelos generativos", "autograd": "Derivación automática", "vae": "Pérdida de un VAE", "gan": "Pérdida de una GAN", "atencion": "Atención", "senales": "Señales", "deteccion": "Detección y estimación", "fasor": "Fasor",
    "polarizacion": "Polarización", "robotica": "Robótica", "cinematica": "Cinemática de un robot", "pid": "PID discreto", "kalman": "Filtro de Kalman", "campos": "Campos electromagnéticos", "fisica": "Mecánica", "cristalografia": "Cristalografía", "bragg": "Ley de Bragg",
    "fiabilidad": "Fiabilidad",
}
#: Palabras con las que también se busca una operación.
_ALSO = {
    "geometria": "geometria analitica punto recta plano distancia circunferencia elipse hiperbola parabola conica foco triangulo pendiente mediatriz",
    "derivar": "derivada diferenciar", "integrar": "integral area barrow", "primitiva": "integral indefinida antiderivada", "limite": "limites lhopital", "lineal": "determinante inversa rango cramer rouche sistema ecuaciones gauss", "algebra": "vectores propios svd diagonalizar",
    "matriz": "traspuesta traza qr adjunta potencia", "edo": "diferencial homogenea", "laplace": "transformada", "transformada_z": "transformada", "fourier": "transformada serie", "taylor": "maclaurin serie", "serie": "convergencia suma radio", "probabilidad": "bayes",
    "variable_aleatoria": "poisson normal binomial exponencial distribucion", "estadistica": "media varianza mediana desviacion", "regresion": "minimos cuadrados correlacion ajuste", "complejo": "modulo argumento polar", "resolver": "raices soluciones", "modular": "mcd euclides chino primo",
    "multivar": "maximos minimos hessiana lagrange direccional", "vectorial": "stokes gauss green flujo circulacion", "teorema": "rolle bolzano lagrange", "metodo_numerico": "newton biseccion simpson trapecios", "numericos": "interpolacion spline", "matlab": "codigo script", "codigos": "hamming cesar",
}


@lru_cache(maxsize=1)
def operations() -> tuple[str, ...]:
    """Todas las operaciones registradas (solo importa los módulos registradores ``calculadoras_*``)."""
    for m in pkgutil.iter_modules(_ml.__path__):
        if m.name.startswith("calculadoras_"):
            importlib.import_module(f"{_ml.__name__}.{m.name}")
    return C.operaciones()


def shown() -> tuple[str, ...]:
    return tuple(o for _n, ops in BLOCKS for o in ops)


def name(op: str) -> str:
    return NAMES.get(op, op.replace("_", " ").capitalize())


def also(op: str) -> str:
    """Otras palabras con las que se busca."""
    return _ALSO.get(op, "")


def block_of(op: str) -> int:
    return next((i for i, (_n, ops) in enumerate(BLOCKS) if op in ops), 0)


def sample(op: str) -> object:
    from academic_core.domain.circuits.mathlab import pulido

    return pulido.MUESTRAS.get(op, "")


@lru_cache(maxsize=1)
def _more() -> dict[str, list[list]]:
    return json.loads((Path(__file__).parents[1] / "resources" / "math_examples.json").read_text(encoding="utf-8"))


def examples(op: str) -> list[tuple[str, object]]:
    """(nombre, entrada): los distintos cálculos de una operación. El primero, la muestra del motor."""
    return [(n, e) for n, e in _more().get(op, [])] or [("Ejemplo", sample(op))]


def plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def search(text: str) -> list[tuple[int, str]]:
    """(bloque, operación) que contienen todas las palabras, en el nombre, el id, los sinónimos o sus cálculos."""
    words = plain(text).split()
    out = []
    for i, (block, ops) in enumerate(BLOCKS):
        for o in ops:
            where = plain(" ".join([name(o), o.replace("_", " "), _ALSO.get(o, ""), block, *(n for n, _e in examples(o))]))
            if all(w in where for w in words):
                out.append((i, o))
    return sorted(out, key=lambda f: not all(w in plain(name(f[1])) for w in words))


__all__ = ["BLOCKS", "BLOQUES", "NAMES", "also", "block_of", "examples", "name", "operations", "plain", "sample", "search", "shown"]
