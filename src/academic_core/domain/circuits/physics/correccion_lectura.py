# SPDX-License-Identifier: MIT
"""Lee una resolución escrita a mano alzada: «QH = n R T_H ln 2 = 1501,6 J».

Solo entiende fórmulas y números, una igualdad por línea. No interpreta prosa: lo que no entiende
se devuelve como tal, nunca se adivina.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from academic_core.domain.circuits.physics import correccion_formato as formato
from academic_core.domain.circuits.physics import correccion_unidades as unidades

#: caracteres de una línea como mucho (también lo que admite el evaluador)
LARGO_MAXIMO = 300

_FUNCIONES = ("sqrt", "asin", "acos", "atan2", "atan", "sinh", "cosh", "tanh", "sin", "cos", "tan", "exp",
              "log10", "log", "ln", "abs", "radians", "degrees", "hypot")
_GRIEGAS = {"α": "alpha", "β": "beta", "γ": "gamma", "Δ": "delta", "δ": "delta", "ε": "epsilon",
            "θ": "theta", "λ": "lambda", "μ": "mu", "ν": "nu", "ρ": "rho", "σ": "sigma", "τ": "tau",
            "φ": "phi", "ω": "omega", "η": "eta", "κ": "kappa", "Φ": "Phi", "Ω": "Omega", "ħ": "hbar"}
_BAJOS = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ₊₋", "0123456789aehijklmnoprstuvx+-")
_ALTOS = {"²": "^2", "³": "^3"}
_PIEZA = re.compile(r"\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[^\W\d][\w]*|\*\*|[-+*/^(),])")
_NUMERO = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?(?:\s*(?:[eE]|[*]\s*10\s*\^)\s*\(?\s*[+-]?\d+\s*\)?)?)(?![\d.])"
                     r"\s*(.*?)\s*$")
_INICIO_UNIDAD = re.compile(r"^[A-Za-zµμΩ°%Å]")


@dataclass(frozen=True)
class LineaLeida:
    original: str
    nombre: str  # lo que hay a la izquierda del primer «=», normalizado
    expresiones: tuple[str, ...]  # lo escrito entre el nombre y el resultado
    valor: float | None  # el número final, si la línea acaba en un número
    unidad: str


def normalizar_nombre(nombre: str) -> str:
    """``η carnot``, ``eta_carnot`` y ``etacarnot`` son el mismo nombre."""
    # el punto de derivada (φ̇, r̈) se guarda como texto
    s = unicodedata.normalize("NFD", nombre).replace("\u0308", "ddot").replace("\u0307", "dot")
    s = "".join(_GRIEGAS[c] if c in _GRIEGAS else c for c in unicodedata.normalize("NFC", s))
    return re.sub(r"[\s_{}\\]", "", s.translate(_BAJOS))


#: como se escriben aquí en una libreta
_EN_LIBRETA = {"sen": "sin", "tg": "tan", "tag": "tan", "arcsen": "asin", "arcsin": "asin", "arccos": "acos", "arctg": "atan", "arctan": "atan", "raiz": "sqrt", "raíz": "sqrt"}
_LLAMADA = re.compile(r"(?<![^\W_])(" + "|".join(sorted(_EN_LIBRETA, key=len, reverse=True)) + r")(?=\s*\(|\s+[\dα-ωΑ-Ω]|[α-ωΑ-Ω])")


def _limpiar(texto: str) -> str:
    texto = _LLAMADA.sub(lambda m: _EN_LIBRETA[m[1]] + " ", texto)
    for escrito, leido in _ALTOS.items():
        texto = texto.replace(escrito, leido)
    texto = texto.translate(_BAJOS) if "=" not in texto else texto
    for escrito, leido in (("·", "*"), ("×", "*"), ("⋅", "*"), ("−", "-"), ("–", "-"), ("÷", "/"),
                           ("≈", "="), ("[", "("), ("]", ")"), ("{", "("), ("}", ")"), ("π", " pi "),
                           ("√", " sqrt ")):
        texto = texto.replace(escrito, leido)
    # coma decimal: 1501,6 (sin espacio; «atan2(1, 2)» conserva su coma)
    return re.sub(r"(?<=\d),(?=\d)", ".", texto)


def piezas(expresion: str) -> list[str] | None:
    """Trocea una expresión; ``None`` si tiene algo que no es matemáticas."""
    texto = "".join(_GRIEGAS[c] + " " if c in _GRIEGAS else c for c in _limpiar(expresion)).translate(_BAJOS)
    if "°" in texto:                                     # dentro de un seno son grados; fuera, solo la unidad
        en_seno = re.search(r"\b(?:sin|cos|tan)\b", texto)
        texto = re.sub(r"(\d+(?:\.\d+)?)\s*°", r"(\1*pi/180)" if en_seno else r"\1", texto)
    salida, i = [], 0
    while i < len(texto.rstrip()):
        m = _PIEZA.match(texto, i)
        if m is None:
            return None
        salida.append(m[1])
        i = m.end()
    return salida


def _es_nombre(pieza: str) -> bool:
    return pieza[0].isalpha() or pieza[0] == "_"


def en_grados(partes: list[str]) -> list[str] | None:
    """Las mismas piezas con la calculadora en grados: «cos(30)» es el coseno de 30°. ``None`` si no cambia nada."""
    salida: list[str] = []
    cierran: list[int] = []
    i = hondo = 0
    while i < len(partes):
        pieza = partes[i]
        salida.append(pieza)
        if pieza == "(":
            hondo += 1
        elif pieza == ")":
            if cierran and cierran[-1] == hondo:
                cierran.pop()
                salida[-1:] = [")", "*", "pi", "/", "180", ")"]
            hondo -= 1
        elif pieza in ("sin", "cos", "tan") and i + 1 < len(partes):
            if partes[i + 1] != "(":
                salida += ["(", partes[i + 1], "*", "pi", "/", "180", ")"]
                i += 1
            elif partes[i + 2:i + 3] != ["radians"] and "pi" not in partes[i:]:
                salida.append("(")
                cierran.append(hondo + 1)
        i += 1
    return None if salida == partes else salida


def a_python(partes: list[str], variables: dict[str, str]) -> str:
    """Las piezas como expresión de Python, con los productos implícitos puestos.

    ``variables`` traduce cada nombre escrito al identificador que usa el evaluador. ``log`` es el
    decimal, como en una libreta; ``ln`` el neperiano.
    """
    salida: list[str] = []
    cerrar: list[int] = []
    for i, pieza in enumerate(partes):
        anterior = salida[-1] if salida else ""
        cierra_valor = anterior == ")" or (anterior and (anterior[0].isdigit() or anterior.startswith("v_")
                                                         or anterior == "pi"))
        abre_valor = pieza == "(" or pieza[0].isdigit() or _es_nombre(pieza)
        if cierra_valor and abre_valor:
            salida.append("*")
        funcion = pieza in _FUNCIONES
        if funcion:
            salida.append({"ln": "log", "log": "log10"}[pieza] if pieza in ("ln", "log") else pieza)
            if i + 1 < len(partes) and partes[i + 1] != "(":  # «ln 2»
                salida.append("(")
                cerrar.append(i + 1)
            continue
        if _es_nombre(pieza):
            if pieza == "pi":
                salida.append("pi")
            elif pieza in variables:
                salida.append(variables[pieza])
            else:
                raise KeyError(pieza)
        else:
            salida.append("**" if pieza == "^" else pieza)
        if i in cerrar:
            salida.append(")")
    return "".join(salida)


def _es_unidad(resto: str) -> bool:
    """¿Lo que sigue al número es una unidad («kg*m/s^2», «julios») y no el resto de una operación?"""
    if not _INICIO_UNIDAD.match(resto) or "=" in resto or "pi" in resto.split():
        return False
    if unidades.leer(resto) is not None:
        return True
    return bool(re.fullmatch(r"[A-Za-zÁÉÍÓÚáéíóúñ]{3,}", resto)) and resto not in _FUNCIONES


def _numero(texto: str) -> tuple[float, str] | None:
    m = _NUMERO.match(texto)
    if m is None or (m[2] and not _es_unidad(m[2])):
        return None
    crudo = re.sub(r"\s*[*]\s*10\s*\^\s*", "e", m[1]).replace("(", "").replace(")", "").replace(" ", "")
    return float(crudo), m[2].strip()


def leer_linea(linea: str) -> LineaLeida | None:
    """``None`` si la línea no es una igualdad que se pueda leer."""
    original = linea.strip()
    if not original or len(original) > LARGO_MAXIMO:
        return None
    partes = [p.strip() for p in _limpiar(formato.canonica(original)).split("=")]
    if len(partes) < 2 or not partes[0] or not partes[-1]:
        return None
    nombre = normalizar_nombre(partes[0])
    if not re.fullmatch(r"[^\W\d]\w*'?", nombre):
        return None
    ultimo = _numero(partes[-1])
    if ultimo is None:
        return LineaLeida(original, nombre, tuple(partes[1:]), None, "")
    return LineaLeida(original, nombre, tuple(partes[1:-1]), ultimo[0], ultimo[1])
