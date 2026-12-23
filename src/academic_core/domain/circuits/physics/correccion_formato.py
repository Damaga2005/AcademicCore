# SPDX-License-Identifier: MIT
"""Deja en forma canónica lo que escribe un alumno: viñetas, conectores, comentarios, LaTeX, potencias.

Solo cambia la escritura, nunca un número ni una operación. Lo que se muestra sigue siendo su texto.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.physics import correccion_unidades as unidades

_ALTOS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_BAJAR = str.maketrans(_ALTOS + "⁻⁺", "0123456789-+")
_CONECTOR = re.compile(r"^(?:por (?:lo )?tanto|por consiguiente|por ende|luego|entonces|así que|de aquí|de donde|"
                       r"se obtiene(?: que)?|obtenemos|resulta(?: que)?|queda|tenemos(?: que)?|sustituyendo|"
                       r"finalmente|y por tanto|y entonces)\b[,:]?\s+(?!\s*=)", re.IGNORECASE)
_VINETA = re.compile(r"^(?:[-•*]\s+|\(?(?:[a-z]|\d{1,2}|[ivx]{1,4})\)\s+|\d{1,2}\.\s+)(?=\S)")
_FLECHA = re.compile(r"^(?:⇒|⟹|→|⟶|∴|=>|->)\s*")
_LATEX = {r"\cdot": "*", r"\times": "*", r"\approx": "=", r"\simeq": "=", r"\ln": " ln ", r"\log": " log ",
          r"\sin": " sin ", r"\cos": " cos ", r"\tan": " tan ", r"\exp": " exp ", r"\pi": " π ",
          r"\left": "", r"\right": "", r"\,": " ", r"\;": " ", r"\!": "", r"\quad": " ", r"\ ": " "}
_GRIEGAS_LATEX = {"alpha": "α", "beta": "β", "gamma": "γ", "Delta": "Δ", "delta": "δ", "epsilon": "ε",
                  "theta": "θ", "lambda": "λ", "mu": "μ", "nu": "ν", "rho": "ρ", "sigma": "σ", "tau": "τ",
                  "phi": "φ", "omega": "ω", "eta": "η", "kappa": "κ", "Phi": "Φ", "Omega": "Ω", "hbar": "ħ"}
_SIMPLE = r"\{((?:[^{}]|\{[^{}]*\})*)\}"


def _latex(texto: str) -> str:
    if "\\" not in texto and "$" not in texto:
        return texto
    texto = texto.replace("$", "").replace(r"\[", "").replace(r"\]", "").replace(r"\(", "").replace(r"\)", "")
    texto = re.sub(r"\\(?:mathrm|text|mathit|operatorname|mathbf)" + _SIMPLE, r"\1", texto)
    for _ in range(4):  # fracciones y raíces anidadas, de dentro afuera
        texto = re.sub(r"\\[dt]?frac" + _SIMPLE + _SIMPLE, r"((\1)/(\2))", texto)
        texto = re.sub(r"\\sqrt" + _SIMPLE, r" sqrt(\1)", texto)
    for orden, escrito in _LATEX.items():
        texto = texto.replace(orden, escrito)
    texto = re.sub(r"\\([A-Za-z]+)", lambda m: (_GRIEGAS_LATEX[m[1]] if m[1] in _GRIEGAS_LATEX else m[0]) + " ", texto)
    return re.sub(r"([_^])\{([^{}]*)\}", r"\1\2", texto)


def _sin_comentario(texto: str) -> str:
    texto = re.split(r"\s+(?:←|<-|//|#)\s*", texto, maxsplit=1)[0]
    m = re.search(r"\s+[(\[]([^()\[\]=*/^+]*)[)\]]\s*\.?$", texto)
    # un paréntesis final con dos o más palabras es un comentario, no parte de la cuenta
    if m and len(re.findall(r"[^\W\d_]{2,}", m[1])) >= 2 and not re.search(r"\d\s*-|-\s*\d", m[1]):
        return texto[:m.start()]
    return texto


def canonica(linea: str) -> str:
    """La línea con la misma cuenta y sin adornos."""
    texto = linea.strip()
    if texto.startswith("**") and texto.endswith("**") and len(texto) > 4:
        texto = texto[2:-2].strip()
    texto = texto.replace("`", "").replace("{,}", ",")
    texto = _latex(texto).strip()
    for _ in range(3):
        texto = _FLECHA.sub("", _CONECTOR.sub("", _VINETA.sub("", texto))).strip()
    texto = _sin_comentario(texto).rstrip(" .;")
    for signo in ("≈", "≃", "≅", "≒"):
        texto = texto.replace(signo, "=")
    texto = re.sub(rf"(?<=10)([⁻⁺]?[{_ALTOS}]+)", lambda m: "^(" + m[1].translate(_BAJAR) + ")", texto)
    texto = re.sub(r"(?<=\d)\s*[x×·]\s*(?=10\s*\^)", "*", texto)
    # separador de millares solo cuando no hay duda: 3.457,9
    texto = re.sub(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?=,\d)", lambda m: m[0].replace(".", ""), texto)
    if "=" not in texto:
        texto = re.sub(r"^([^:=]{1,40}):\s*(?=[-+−]?\s*\d)", r"\1 = ", texto)
    return texto


def renglones(texto: str) -> list[str]:
    """Las cuentas que hay: une las que siguen en el renglón de abajo y separa «a = 1; b = 2»."""
    salida: list[str] = []
    for cruda in str(texto).splitlines():
        linea = cruda.strip()
        if not linea:
            continue
        if salida and linea.startswith(("=", "≈", "≃", "≅")):
            salida[-1] += " " + linea
            continue
        partes = [p.strip() for p in linea.split(";")]
        if len(partes) > 1 and all("=" in p and p.count("(") == p.count(")") for p in partes):
            salida.extend(partes)
        else:
            salida.append(linea)
    return salida


_UNIDAD = r"[A-Za-zµμΩ°]+(?:\^-?\d)?"
_CON_UNIDAD = re.compile(rf"(\d(?:\.\d+)?|\))\s+((?:{_UNIDAD})(?:[·*](?:{_UNIDAD}))*"
                         rf"(?:/(?:\([^()]*\)|{_UNIDAD}))?)(?=\s*(?:[*·×)]|$))")


def sin_unidades(expresion: str, es_variable) -> str:
    """«1 mol · 8,314 J/(mol·K) · 600 K» sin las unidades; no quita un nombre que sea una magnitud."""
    def quita(m: re.Match) -> str:
        trozo = m[2]
        if es_variable(trozo) or unidades.leer(trozo) is None:
            return m[0]
        return m[1]

    return _CON_UNIDAD.sub(quita, expresion)
