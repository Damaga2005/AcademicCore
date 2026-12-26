# SPDX-License-Identifier: MIT
"""Nombres del código escritos como símbolos de física: en LaTeX y en texto.

Solo presentación: no cambia ningún valor. Si dos nombres de una misma operación darían el
mismo símbolo, ambos conservan su nombre completo (con subíndices) para no confundirlos.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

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
                 "Ω": r"\Omega", "ħ": r"\hbar"}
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
#: sufijos de unidad en las claves de datos y resultados (se prueba primero el más largo)
_UNIDADES = {
    "kg_m3": "kg/m^3", "kg_m2": "kg·m^2", "kg_m": "kg/m", "kg_m_s": "kg·m/s", "kg_s": "kg/s",
    "kg_mol": "kg/mol", "N_m": "N/m", "Pa_s": "Pa·s", "pa_s": "Pa·s", "Pa_m": "Pa/m", "m_s2": "m/s^2",
    "m_s": "m/s", "rad_s": "rad/s", "rad_s2": "rad/s^2", "rad_m": "rad/m", "Np_m": "Np/m", "S_m": "S/m",
    "J_kg": "J/kg", "J_kg_K": "J/(kg·K)", "J_kgK": "J/(kg·K)", "J_mol": "J/mol", "J_mol_K": "J/(mol·K)",
    "J_K": "J/K", "JK": "J/K", "eV_K": "eV/K", "W_m2": "W/m^2", "W_m_K": "W/(m·K)", "W_mK": "W/(m·K)",
    "W_m2K": "W/(m^2·K)", "WK": "W/K", "A_W": "A/W", "A_s": "A/s", "m2_s": "m^2/s", "m3_s": "m^3/s",
    "m3_s2": "m^3/s^2", "m3_kg": "m^3/kg", "cm2_Vs": "cm^2/(V·s)", "mJ_cm2": "mJ/cm^2", "V_m": "V/m",
    "C_m": "C/m", "C_m2": "C/m^2", "C_m3": "C/m^3", "A_m": "A/m", "A_m2": "A/m^2", "N_C": "N/C",
    "J_m3": "J/m^3", "J_m2": "J/m^2", "T_por_A_m": "T·m/A", "db_km": "dB/km", "ps_nm_km": "ps/(nm·km)",
    "g_ml": "g/mL", "deg_cm3_g_dm": "°·cm^3/(g·dm)", "1_m2": "1/m^2", "m1": "1/m", "m2": "m^2",
    "m3": "m^3", "m4": "m^4", "kg": "kg", "Pa": "Pa", "pa": "Pa", "MPa": "MPa", "Hz": "Hz", "hz": "Hz",
    "rad": "rad", "deg": "°", "eV": "eV", "ev": "eV", "MeV": "MeV", "ohm": "Ω", "Ohm": "Ω",
    "mol": "mol", "nm": "nm", "um": "µm", "mm": "mm", "dm": "dm", "km": "km", "uF": "µF", "pF": "pF",
    "uC": "µC", "dB": "dB", "dBm": "dBm", "m": "m", "s": "s", "J": "J", "K": "K", "N": "N", "C": "C",
    "V": "V", "A": "A", "W": "W", "T": "T", "F": "F", "H": "H", "Wb": "Wb",
}
_ORDENADAS = sorted(_UNIDADES.items(), key=lambda par: -len(par[0]))
#: claves cuyo final parece una unidad pero es parte del nombre (T_H es el foco caliente)
_PARTE_DEL_NOMBRE = {
    "T_A", "T_B", "T_C", "T_H", "C_A", "C_B", "R_T", "delta_T", "u_H", "paso_J", "parametro_V",
    "modulo_A", "indice_estado_s", "numero_valores_J", "numero_cuantico_m", "factor_Fr_sobre_F",
    "factor_increment_C",
}
#: claves cuya unidad no está escrita en el nombre
_UNIDAD_PROPIA = {"M_mol": ("M", "kg/mol"), "beta_K": ("beta", "1/K")}
_SUB = str.maketrans("0123456789+−", "₀₁₂₃₄₅₆₇₈₉₊₋")
_SUB_LETRAS = {"a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ", "k": "ₖ", "l": "ₗ", "m": "ₘ", "n": "ₙ",
               "o": "ₒ", "p": "ₚ", "r": "ᵣ", "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ"}
_SUBINDICES = {**{c: c.translate(_SUB) for c in "0123456789+−"}, **_SUB_LETRAS}
_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
_DE_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_SUPER = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


#: constantes del código -> (símbolo habitual, subíndices)
_CONSTANTES = {
    "R_GAS": ("R", ()), "K_COULOMB": ("k", ("e",)), "EPSILON_0": ("ε", ("0",)), "MU_0": ("μ", ("0",)),
    "ETA_0": ("η", ("0",)), "C_LIGHT": ("c", ()), "H_PLANCK": ("h", ()), "H_BAR": ("ħ", ()),
    "hbar": ("ħ", ()), "Q_E": ("e", ()), "E_CHARGE": ("e", ()), "K_B": ("k", ("B",)),
    "K_BOLTZMANN": ("k", ("B",)), "SIGMA_STEFAN": ("σ", ()), "SIGMA_SB": ("σ", ()),
    "CONSTANTE_WIEN": ("b", ()), "WIEN_B": ("b", ()), "G_GRAVITACIONAL": ("G", ()),
    "M_ELECTRON": ("m", ("e",)), "LAMBDA_COMPTON": ("λ", ("C",)), "M_PROTON_U": ("m", ("p",)),
    "M_NEUTRON_U": ("m", ("n",)), "I_0_ACOUSTIC": ("I", ("0",)), "P_0_ACOUSTIC": ("p", ("0",)),
}
#: nombres pegados del código: magnitud y su subíndice. Lista cerrada, leída del motor: una regla
#: general escribiría «dx» (un diferencial) como «d» con subíndice «x»
_PEGADOS = frozenset(
    "Ax Ay Az Ex Ey Ez Hx Hy Hz Fx Fy Fk fx fy fz ax ay bx by bz cx cy cz ex ey kx ky kz lx ly lz "
    "nx ny nz oy oz px py pz qx qy qz rx ry rz sx sy sz ty tz ux uy uz vx vy vz TH TC QH QC Ta Td "
    "Pa Pd Va Ua Ud Cp Cv cp cv ce Lp Up na nd nv ra rg rp vd Pb Pc Tb Tc Ub Uc Vb".split())


def es_constante(nombre: str) -> bool:
    """¿Es una constante del código (R_GAS, K_COULOMB…) y no una magnitud del problema?"""
    return nombre in _CONSTANTES


def _segun_nombre(nombre: str, sufijo: str, unidad: str) -> str:
    """El mismo final significa cosas distintas según la magnitud que nombra."""
    if sufijo == "m3" and not nombre.startswith(("volumen", "V_")):
        return "1/m^3"  # densidades de partículas: n_m3, Nd_m3
    if sufijo == "kg_m2" and nombre.startswith("densidad"):
        return "kg/m^2"
    if sufijo == "C" and nombre.startswith("temperatura"):
        return "°C"
    return unidad


@lru_cache(maxsize=4096)
def unidad_de_clave(clave: str) -> tuple[str, str]:
    """``("altura_canal_m") -> ("altura_canal", "m")``; sin sufijo reconocible, unidad vacía."""
    if clave in _UNIDAD_PROPIA:
        return _UNIDAD_PROPIA[clave]
    if clave in _PARTE_DEL_NOMBRE:
        return clave, ""
    for empieza, sufijo, unidad in (("mu", "H_m", "H/m"), ("eps", "F_m", "F/m"),
                                    ("momento_magnetico", "J_T", "J/T"),
                                    ("divergencia", "1_s", "1/s"), ("numero_onda", "1_m", "1/m")):
        if clave.startswith(empieza) and clave.endswith("_" + sufijo):
            return clave[: -len(sufijo) - 1], unidad
    for sufijo, unidad in _ORDENADAS:
        if clave.endswith("_" + sufijo) and len(clave) > len(sufijo) + 1:
            nombre = clave[: -len(sufijo) - 1]
            return nombre, _segun_nombre(nombre, sufijo, unidad)
    return clave, ""


def _partes(nombre: str, abreviar: bool) -> tuple[str, list[str], str]:
    """(cabeza, subíndices, prima)."""
    if abreviar and nombre in _CONSTANTES:
        cabeza, subs = _CONSTANTES[nombre]
        return cabeza, list(subs), ""
    trozos = [t for t in nombre.split("_") if t] or [nombre]
    pegado = abreviar and trozos[0] in _PEGADOS
    if pegado:  # TH -> T_H; Ez_aprox -> E_{z,aprox}
        trozos[:1] = [trozos[0][0], trozos[0][1]]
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


_DERIVADA = re.compile(r"d(2?)([A-Za-z]+)_dt(2?)")


def _derivada(nombre: str) -> tuple[str, int] | None:
    """``d2r_dt2`` → (r, 2): se escribe con puntos encima."""
    m = _DERIVADA.fullmatch(nombre)
    if m is None or m[1] != m[3]:
        return None
    return m[2], 2 if m[1] else 1


@lru_cache(maxsize=4096)
def latex(nombre: str, indice: str = "", abreviar: bool = True) -> str:
    derivada = _derivada(nombre)
    if derivada:
        base, orden = derivada
        punto = r"\ddot" if orden == 2 else r"\dot"
        return punto + "{" + latex(base, indice, abreviar) + "}"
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


#: nombre del motor → cómo lo llama quien enseña el problema, y otras formas de escribirlo
_PROPIOS: ContextVar[Mapping[str, tuple[str, ...]]] = ContextVar("nombres_propios", default={})


#: nombre del motor → la unidad que se enseña con su valor
_SUS_UNIDADES: ContextVar[Mapping[str, str]] = ContextVar("unidades_propias", default={})


@contextmanager
def con_nombres(nombres: Mapping[str, tuple[str, ...]], unidades: Mapping[str, str] | None = None) -> Iterator[None]:
    """Mientras dura, esos nombres se escriben (``texto``) y se leen (``propios``) como dice quien llama, con sus unidades."""
    puesto, suyas = _PROPIOS.set(nombres), _SUS_UNIDADES.set(unidades or {})
    try:
        yield
    finally:
        _PROPIOS.reset(puesto)
        _SUS_UNIDADES.reset(suyas)


def unidad_propia(nombre: str) -> str | None:
    """La unidad que se enseña; ``None`` si no se ha dicho."""
    unidades = _SUS_UNIDADES.get()
    return unidades[nombre] if nombre in unidades else None


def hay_propios() -> bool:
    return bool(_PROPIOS.get())


def propios(nombre: str) -> tuple[str, ...]:
    nombres = _PROPIOS.get()
    return nombres[nombre] if nombre in nombres else ()


def texto(nombre: str, abreviar: bool = True) -> str:
    suyos = propios(nombre)
    return suyos[0] if suyos else _texto(nombre, abreviar)


@lru_cache(maxsize=4096)
def _texto(nombre: str, abreviar: bool = True) -> str:
    derivada = _derivada(nombre)
    if derivada:
        base, orden = derivada
        return _texto(base, abreviar) + ("\u0308" if orden == 2 else "\u0307")
    cabeza, subs, prima = _partes(nombre, abreviar)
    salida, sueltos = cabeza + prima, []
    for s in subs:
        llano = s.translate(_SIN_TILDE)
        if llano and not sueltos and len(llano) <= 3 and all(c in _SUBINDICES for c in llano):
            salida += "".join(_SUBINDICES[c] for c in llano)
        elif not sueltos and len(llano) == 1 and llano.isalpha() and salida == cabeza and len(cabeza) == 1:
            salida += s  # sin subíndice Unicode (T_H, T_c): «T H» se leería como producto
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


@lru_cache(maxsize=4096)
def bonito(frase: str) -> str:
    """Texto del motor con exponentes, productos y subíndices en su sitio."""
    frase = re.sub(r"(?:\^|\*\*)\(?(-?\d+)\)?(?![\d.])", lambda m: m[1].translate(_SUPER), frase)
    frase = re.sub(r"(?<=[\w)\]²³ ])\*(?=[\w(\[ α-ω])", "·", frase)

    for escrito, leido in (("inf", "∞"), ("True", "sí"), ("False", "no"), ("None", "—"), ("degC", "°C")):
        frase = re.sub(rf"(?<![\w.]){escrito}(?!\w)", leido, frase)

    def cambia(m: re.Match) -> str:
        palabra = m[1]
        # m2 y s2 son potencias solo como unidad (tras un número, «/» o «·»); si no, masa 2
        if re.fullmatch(r"[ms][23]", palabra) and re.search(r"(?:\d\s?|[/·])$", m.string[: m.start()]):
            return palabra[0] + palabra[1].translate(_SUPER)
        if {"a", "de", "en", "por"} & set(palabra.split("_")[1:-1]):
            return palabra.replace("_", " ")  # es una frase (eliptica_a_derechas), no un símbolo
        return texto(palabra, abreviar=False)

    return _IDENT.sub(cambia, frase)
