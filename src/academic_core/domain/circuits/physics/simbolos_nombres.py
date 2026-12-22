# SPDX-License-Identifier: MIT
"""Nombres del código escritos como símbolos de física: en LaTeX y en texto.

Solo presentación: no cambia ningún valor. Si dos nombres de una misma operación darían el
mismo símbolo, ambos conservan su nombre completo (con subíndices) para no confundirlos.
"""

from __future__ import annotations

import re

GRIEGAS = {
    "alpha": "α", "alfa": "α", "beta": "β", "gamma": "γ", "delta": "Δ", "epsilon": "ε", "eps": "ε",
    "theta": "θ", "th": "θ", "lambda": "λ", "lam": "λ", "mu": "μ", "nu": "ν", "pi": "π", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "phi": "φ", "omega": "ω", "eta": "η", "kappa": "κ", "chi": "χ",
    "psi": "ψ", "xi": "ξ", "Gamma": "Γ", "Phi": "Φ", "Omega": "Ω",
}
_LATEX_GRIEGA = {"α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "Δ": r"\Delta", "ε": r"\varepsilon",
                 "θ": r"\theta", "λ": r"\lambda", "μ": r"\mu", "ν": r"\nu", "π": r"\pi", "ρ": r"\rho",
                 "σ": r"\sigma", "τ": r"\tau", "φ": r"\varphi", "ω": r"\omega", "η": r"\eta",
                 "κ": r"\kappa", "χ": r"\chi", "ψ": r"\psi", "ξ": r"\xi", "Γ": r"\Gamma", "Φ": r"\Phi",
                 "Ω": r"\Omega"}
#: palabra del código -> símbolo habitual
MAGNITUDES = {
    "masa": "m", "energia": "E", "periodo": "T", "fuerza": "F", "velocidad": "v", "vel": "v",
    "rapidez": "v", "aceleracion": "a", "acel": "a", "radio": "R", "altura": "h", "distancia": "d",
    "dist": "d", "tiempo": "t", "frecuencia": "f", "freq": "f", "carga": "q", "potencia": "P",
    "trabajo": "W", "volumen": "V", "presion": "p", "temperatura": "T", "temp": "T", "densidad": "ρ",
    "longitud": "L", "area": "A", "corriente": "I", "intensidad": "I", "tension": "V", "voltaje": "V",
    "resistencia": "R", "capacidad": "C", "inductancia": "L", "amplitud": "A", "fase": "φ",
    "flujo": "Φ", "angulo": "θ", "posicion": "x",
}
#: trozos del nombre que se escriben de otra forma como subíndice
_TROZOS = {"max": "máx", "min": "mín", "medio": "med", "media": "med", "inicial": "0", "ini": "0",
           "final": "f", "fin": "f", "total": "tot", "numerico": "num", "plus": "+h", "minus": "−h",
           "instantaneas": "inst", "reconstruido": "rec", "reconstruida": "rec", "teorico": "teo",
           "analitico": "anl", "cinetica": "cin", "potencial": "pot"}
_PALABRAS = {"err": "error", "disc": "discrepancia", "dif": "diferencia", "res": "residuo",
             "num": "numérico", "aux": "aux"}
_COMA = {"camino2", "alt", "chk", "check", "comprobacion"}
_PLURALES = {"xs": "x", "ys": "y", "zs": "z", "ts": "t", "us": "U", "vs": "v"}
#: sufijos de unidad en las claves de datos y resultados (más largos primero)
_UNIDADES = {
    "kg_m3": "kg/m^3", "kg_m2": "kg·m^2", "N_m": "N/m", "Pa_s": "Pa·s", "Pa_m": "Pa/m", "m_s2": "m/s^2",
    "m_s": "m/s", "rad_s": "rad/s", "J_kg_K": "J/(kg·K)", "J_mol_K": "J/(mol·K)", "W_m2": "W/m^2",
    "W_m_K": "W/(m·K)", "m2_s": "m^2/s", "V_m": "V/m", "C_m": "C/m", "C_m2": "C/m^2", "C_m3": "C/m^3",
    "A_m": "A/m", "N_C": "N/C", "1_m": "1/m", "1_s": "1/s", "m2": "m^2", "m3": "m^3", "kg": "kg",
    "Pa": "Pa", "Hz": "Hz", "rad": "rad", "deg": "°", "eV": "eV", "ohm": "Ω", "mol": "mol", "m": "m",
    "s": "s", "J": "J", "K": "K", "N": "N", "C": "C", "V": "V", "A": "A", "W": "W", "T": "T", "F": "F",
    "H": "H", "Wb": "Wb",
}
_SUB = str.maketrans("0123456789+−", "₀₁₂₃₄₅₆₇₈₉₊₋")
_SUB_LETRAS = {"a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ", "k": "ₖ", "l": "ₗ", "m": "ₘ", "n": "ₙ",
               "o": "ₒ", "p": "ₚ", "r": "ᵣ", "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ"}
_SUBINDICES = {**{c: c.translate(_SUB) for c in "0123456789+−"}, **_SUB_LETRAS}
_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
_DE_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_SUPER = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


def unidad_de_clave(clave: str) -> tuple[str, str]:
    """``("altura_canal_m") -> ("altura_canal", "m")``; sin sufijo reconocible, unidad vacía."""
    for sufijo, unidad in _UNIDADES.items():
        if clave.endswith("_" + sufijo) and len(clave) > len(sufijo) + 1:
            return clave[: -len(sufijo) - 1], unidad
    return clave, ""


def _partes(nombre: str, abreviar: bool) -> tuple[str, list[str], str]:
    """(cabeza, subíndices, prima)."""
    trozos = [t for t in nombre.split("_") if t] or [nombre]
    prima = "'" if len(trozos) > 1 and any(t in _COMA for t in trozos[1:]) else ""
    trozos = [trozos[0]] + [t for t in trozos[1:] if t not in _COMA and t not in ("val", "valor")]
    if trozos[:2] == ["uno", "sobre"] and len(trozos) > 2:
        cabeza, subs, p = _partes("_".join(trozos[2:]), abreviar)
        return "1/" + cabeza, subs, p
    base = trozos[0]
    subs = trozos[1:]
    if len(subs) > 1 and subs[-1] in ("plus", "minus") and subs[-2] == "h":
        subs = subs[:-2] + subs[-1:]  # v_h_plus es v en t+h: basta el subíndice «+h»
    cifras = ""
    while base and base[-1].isdigit():
        base, cifras = base[:-1], base[-1] + cifras
    if cifras:
        subs = [cifras, *subs]
    base = base or nombre
    delta = ""
    if base.startswith("delta") and len(base) > 5:
        delta, base = "Δ", base[5:]
    if base in ("delta", "d") and subs and abreviar:
        delta, base, subs = "Δ", subs[0], subs[1:]
    if base in GRIEGAS:
        base = GRIEGAS[base]
    elif abreviar and base in MAGNITUDES:
        base = MAGNITUDES[base]
    elif base in _PLURALES:
        base = _PLURALES[base]
    else:
        base = (_PALABRAS[base] if base in _PALABRAS else base)
    cambios = {**_TROZOS, **GRIEGAS}
    subs = [cambios[s] if s in cambios else s for s in subs]
    return delta + base, subs, prima


def _latex_palabra(p: str) -> str:
    if p in _LATEX_GRIEGA:
        return _LATEX_GRIEGA[p]
    if len(p) <= 1:
        return p
    for letra, con_tilde in (("á", r"\acute{a}"), ("í", r"\acute{\imath}"), ("é", r"\acute{e}")):
        p = p.replace(letra, "§" + con_tilde + "§")
    return "".join(t if t.startswith("\\") else rf"\mathrm{{{t}}}" for t in p.split("§") if t)


def latex(nombre: str, indice: str = "", abreviar: bool = True) -> str:
    cabeza, subs, prima = _partes(nombre, abreviar)
    inverso = cabeza.startswith("1/")
    cabeza = cabeza.removeprefix("1/")
    delta = cabeza.startswith("Δ") and len(cabeza) > 1
    cuerpo = (r"\Delta " if delta else "") + _latex_palabra(cabeza[1:] if delta else cabeza) + prima
    trozos = [r"{+}h" if s == "+h" else r"{-}h" if s == "−h" else _latex_palabra(s) for s in subs]
    if indice:
        trozos.append(indice)
    if trozos:
        cuerpo += "_{" + ",".join(trozos) + "}"
    return rf"\frac{{1}}{{{cuerpo}}}" if inverso else cuerpo


def texto(nombre: str, abreviar: bool = True) -> str:
    cabeza, subs, prima = _partes(nombre, abreviar)
    salida, sueltos = cabeza + prima, []
    for s in subs:
        llano = s.translate(_SIN_TILDE)
        if llano and not sueltos and all(c in _SUBINDICES for c in llano):
            salida += "".join(_SUBINDICES[c] for c in llano)
        else:
            sueltos.append(s)
    return " ".join([salida, *sueltos])


def sin_choques(nombres: set[str]) -> set[str]:
    """Nombres que, abreviados, darían el mismo símbolo que otro: esos no se abrevian."""
    vistos: dict[str, list[str]] = {}
    for n in nombres:
        vistos.setdefault(latex(n), []).append(n)
    return {n for grupo in vistos.values() if len(grupo) > 1 for n in grupo}


def unidad_latex(unidad: str) -> str:
    if "según" in unidad:  # no es una unidad: se escribe como frase
        return r"\text{(" + unidad + ")}"
    unidad = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+", lambda m: "^(" + m[0].translate(_DE_SUPER) + ")", unidad)
    if re.search(r"[áéíóúñ]", unidad):  # palabra con tilde: el exponente fuera del texto
        partes = re.split(r"\^\(?(-?\d+)\)?", unidad)
        return "".join(rf"{{}}^{{{p}}}" if i % 2 else rf"\text{{{p}}}" for i, p in enumerate(partes) if p)
    u = re.sub(r"\^\(?(-?\d+(?:\.\d+)?)\)?", r"^{\1}", unidad)
    u = u.replace("·", r"{\cdot}").replace("Ω", r"\Omega ").replace("µ", r"\mu ").replace("μ", r"\mu ")
    return r"\mathrm{" + u.replace("°", r"{}^{\circ}").replace("%", r"\%").replace(" ", r"\,") + "}"


_IDENT = re.compile(r"(?<![\w.\\])([A-Za-zα-ωΔ]+\d*(?:_[A-Za-z0-9]+)+|(?:%s)\d*|[A-Za-z]\d{1,2})(?![\w])"
                    % "|".join(sorted(GRIEGAS, key=len, reverse=True)))


def bonito(frase: str) -> str:
    """Texto del motor con exponentes, productos y subíndices en su sitio."""
    frase = re.sub(r"(?:\^|\*\*)\(?(-?\d+)\)?(?![\d.])", lambda m: m[1].translate(_SUPER), frase)
    frase = re.sub(r"(?<=[\w)\]²³ ])\*(?=[\w(\[ α-ω])", "·", frase)

    def cambia(m: re.Match) -> str:
        palabra = m[1]
        if re.fullmatch(r"[ms][23]", palabra):  # m2, s2: unidades, no subíndices
            return palabra[0] + palabra[1].translate(_SUPER)
        return texto(palabra, abreviar=False)

    return _IDENT.sub(cambia, frase)
