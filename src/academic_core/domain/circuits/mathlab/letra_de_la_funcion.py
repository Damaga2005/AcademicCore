# SPDX-License-Identifier: MIT
"""Con qué letra está escrita una petición: ``t² > 4``, ``Σ 1/k²`` o ``e^(−2x)`` para Laplace, sin tener que decir cuál es la variable.

Cada operación de una variable espera la suya (x, n, t…). Escrita con otra, la tomaba por una constante y contestaba, con sello y todo,
«∅» a ``t² > 4`` y «diverge» a ``Σ 1/k²``. Aquí, si no se dice la variable y solo hay una letra, esa letra es la variable.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import funciones_pegadas, mvexpr_parser
from academic_core.errors import AcademicCoreError, ValidationError

#: operación, o (operación, cálculo) → la letra que espera y dónde va la función. Estas entienden ``var``
CON_VAR: dict[object, tuple[str, tuple[str, ...]]] = {
    **dict.fromkeys(("resolver",), ("x", ("ecuacion",))),
    **dict.fromkeys(("resolver_inequidad",), ("x", ("inequacion",))),
    **dict.fromkeys(("estudio", "soluciones", "taylor", "extremos_absolutos", "riemann", "impropia", "inversa", "metodo_numerico", "hilbert", "proyeccion_l2",
                     "sustitucion_euler", "transformacion_grafica", "quintica", "aplicacion_integral", "teorema", "caracteristicas"), ("x", ("expr", "f", "g"))),
    **{("numericos", c): ("x", ("expr",)) for c in ("secante", "raices")},
    **{("polinomios", c): ("x", ("p", "q")) for c in ("dividir", "mcd")},
    **{("demuestra", c): ("x", ("expr", "f", "g")) for c in ("punto_fijo", "desigualdad")},
    ("demuestra", "induccion"): ("n", ("igualdad", "termino")),
    ("diferenciabilidad", "global"): ("x", ("expr",)),
    "primitiva": ("x", ("expr",)),
    "a_trozos": ("x", ("izquierda", "derecha")),
    **dict.fromkeys(("residuo", "laurent", "integral_contorno"), ("z", ("expr",))),
    ("compleja", "residuo"): ("z", ("expr",)),
    "serie": ("n", ("termino",)),
    ("serie", "suma_potencias"): ("n", ()),
    "transformada_z": ("n", ("expr",)),
    ("transformada_z", "inversa"): ("n", ()),
    ("transformada_z", "diferencias"): ("n", ()),
    ("edo", "wronskiano"): ("t", ("funciones",)),
    "fasor": ("t", ("expr",)),
    "laplace": ("t", ("expr", "f")),
    ("laplace", "inversa"): ("t", ()),
    "distribucion": ("t", ("expr",)),
    ("discreta", "complejidad"): ("n", ("funciones",)),
}
#: estas tienen la letra fija: se cambia por la suya y se dice
FIJA: dict[object, tuple[str, tuple[str, ...]]] = {
    ("laplace", "inversa"): ("s", ("F",)),
    ("transformada_z", "inversa"): ("z", ("X",)),
    ("complejo", "lugar_geometrico"): ("z", ("ecuacion",)),
    ("numericos", "radio"): ("n", ("coef",)),
    ("rn", "sucesion"): ("n", ("componentes",)),
    ("discreta", "maestro"): ("n", ("f",)),
    ("contorno", "calor"): ("x", ("inicial",)),
}
#: aquí una letra de más no es un parámetro: la función no se puede evaluar, y salía «∅», «ninguna raíz» o «u(x, y) = 0» con sello
SIN_PARAMETROS: dict[object, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "caracteristicas": (("x",), ("expr", "expresion", "f")), ("numericos", "raices"): (("x",), ("expr",)),
    ("numericos", "secante"): (("x",), ("expr",)), "edp": (("x", "y"), ("f_arriba", "u_arriba", "u0")),
    ("discreta", "complejidad"): (("n",), ("funciones",)),
}
#: si hay varias letras, la variable es la única de estas que esté: en e^(a·x), la x
VARIABLES = {"x", "t", "n", "z"}
#: lo que se escribe a mano, sin diccionario
SUELTA = {"edo": "ecuacion", "resolver": "ecuacion", "resolver_inequidad": "inequacion"}
#: una letra; no [^\W\d_], que cuenta ² y ₁ como letras
_ABC = "A-Za-zÀ-ÖØ-öø-ÿΑ-ω"
_NUMEROS = {"pi", "e", "oo", "inf", "infinito", "C"}


def _letras(texto: str) -> set[str]:
    out: set[str] = set()
    for lado in re.split(r"[<>=≤≥≠∗]+", texto):
        if not lado.strip():
            continue
        try:
            out |= mx.variables(mx.parse(lado))
        except (AcademicCoreError, ValueError, RecursionError):      # u(t) − u(t − 1), |z| = 3…
            out |= {m[0] for m in re.finditer(rf"[{_ABC}]+", lado) if lado[m.end():].lstrip()[:1] not in ("(", "[")} - _NUMEROS - {"i", "j"}
    return out


def _textos(v: object) -> list[str]:
    return [v] if isinstance(v, str) else [str(w) for w in v if isinstance(w, str)] if isinstance(v, (list, tuple)) else []


def cambia(texto: str, de: str, a: str) -> str:
    return re.sub(rf"(?<![{_ABC}]){re.escape(de)}(?![{_ABC}])", a, texto)


def separa(texto: str, funcion: str) -> str:
    """«2xy» → «2x*y», «txy'» → «t*x*y'»: un grupo de dos o tres letras con la función dentro es un producto. «dy» se queda."""
    def parte(m: re.Match) -> str:
        w = m[0]
        return w if funcion not in w or "d" + funcion in w or w.count(funcion) > 1 or w.lower() in mvexpr_parser._SPELLING_TO_NAME else "*".join(w)
    texto = re.sub(rf"(?<![{_ABC}])[^\W\d_]{{2,3}}(?![{_ABC}(])", parte, texto)
    # rP(1 − P/K): r por P por el paréntesis
    texto = re.sub(rf"(?<![{_ABC}])([^\W\d_]{{1,2}}){re.escape(funcion)}\s*\((?=[^()]*(?<![{_ABC}]){re.escape(funcion)}(?![{_ABC}]))",
                   lambda m: m[0] if (m[1] + funcion).lower() in mvexpr_parser._SPELLING_TO_NAME else "*".join(m[1]) + f"*{funcion}*(", texto)
    # y(1 − y), x(1 − y) y k(y − T) son productos; y(0), y(x) o x(t), no
    return re.sub(rf"(?<![{_ABC}])({re.escape(funcion)}'*|[a-tv-zA-GI-VX-Z])\s*\((?=[^()]*(?<![{_ABC}]){re.escape(funcion)}(?![{_ABC}])[^()]*[-+*/^]|[^()]*[-+*/^][^()]*(?<![{_ABC}]){re.escape(funcion)}(?![{_ABC}]))", r"\1*(", texto)


_LETRA = rf"(?<![{_ABC}])"
_LEIBNIZ = re.compile(_LETRA + r"d\s*(?:\^\s*(\d)\s*)?([^\W\d_])\s*/\s*\(?\s*d\s*([^\W\d_])(?:\s*\^\s*\1)?(?![^\W\d_])(?:\s*\))?")
#: la variable, si no se dice: a, b, k, w… son constantes
_INDEPENDIENTES = "xsrz"


_DIFERENCIAL = re.compile(r"(?P<coef>.*?)\*?\s*d\s*(?P<v>[^\W\d_])\s*", re.S)


def _sumandos(texto: str) -> list[tuple[str, str]]:
    """(signo, término) de una suma, sin entrar en paréntesis."""
    out, hondo, desde, signo = [], 0, 0, "+"
    for i, c in enumerate(texto):
        hondo += (c in "([") - (c in ")]")
        if c in "+-" and not hondo and texto[desde:i].strip() and texto[:i].rstrip()[-1:] not in "*/^":
            out.append((signo, texto[desde:i].strip()))
            signo, desde = c, i + 1
        elif c in "+-" and not hondo and not texto[desde:i].strip():
            signo, desde = ("-" if signo != c else "+") if c == "-" else signo, i + 1
    return [*out, (signo, texto[desde:].strip())]


def _con_diferenciales(t: str) -> tuple[str, str, str] | None:
    """``(x² + y²)dx + 2xy dy = 0`` → (``(x²+y²) + (2xy)*y' = 0``, x, y)."""
    if "'" in t or t.count("=") != 1 or not re.search(rf"(?:^|[^{_ABC}])d\s*[^\W\d_]\s*(?:$|[-+=])", t):
        return None
    partes: dict[str, list[str]] = {}
    for lado, cambio in zip(t.split("="), ("", "-"), strict=True):
        if lado.strip() == "0":
            continue
        for signo, termino in _sumandos(lado):
            m = _DIFERENCIAL.fullmatch(termino)
            if not m:
                return None
            menos = (signo == "-") != bool(cambio)
            partes.setdefault(m["v"], []).append(f"{'-' if menos else '+'} ({m['coef'].strip() or '1'})")
    if len(partes) != 2:
        return None
    funcion = "y" if "y" in partes else next((v for v in partes if v not in "xt"), "x")
    var = next(v for v in partes if v != funcion)
    return f"({' '.join(partes[funcion])})*{funcion}' + ({' '.join(partes[var])}) = 0", var, funcion


def ecuacion_diferencial(texto: str, var: str = "", funcion: str = "") -> tuple[str, str, str]:
    """``dv/dt = −2v`` → (``v' = -2v``, la variable t, la función v). Sin variable a la vista, la vacía."""
    t = texto.replace("²", "^2").replace("³", "^3").replace("⁴", "^4").replace("’", "'").replace("′", "'").replace("″", "''")
    if halladas := {(m[2], m[3]) for m in _LEIBNIZ.finditer(t)}:
        if len(halladas) == 1:
            (f, v), = halladas
            funcion, var = funcion or f, var or v
            t = _LEIBNIZ.sub(lambda m: m[2] + "'" * int(m[1] or 1), t)
    elif suelta := _con_diferenciales(t):
        t, v, f = suelta
        funcion, var = funcion or f, var or v
    for f, v in sorted(set(re.findall(_LETRA + r"([^\W\d_])'+\s*\(\s*([^\W\d_])\s*\)", t))):      # y''(x) + y(x) = 0
        if funcion in ("", f) and var in ("", v):
            funcion, var = f, v
            t = re.sub(_LETRA + rf"({f}'*)\s*\(\s*{v}\s*\)", r"\1", t)
    if not funcion:
        primas = set(re.findall(_LETRA + r"([^\W\d_])'", t))
        funcion = primas.pop() if len(primas) == 1 else "y"
    if not var:
        sueltas = set(re.findall(_LETRA + r"([^\W\d_])(?![^\W\d_])", t)) - {funcion}
        var = "t" if "t" in sueltas or funcion == "x" else next((v for v in _INDEPENDIENTES if v in sueltas), "")
    return t, var, funcion


def _busca(tabla: dict, operacion: str, entrada: dict):
    calculo = entrada.get("calculo")
    return tabla.get((operacion, calculo)) or tabla.get(operacion)


def prepara(operacion: str, entrada: object) -> tuple[object, str]:
    """La petición con su variable puesta, y el aviso que haya que dar."""
    lista, aviso = _con_su_letra(operacion, entrada)
    cruda = dict(dict.items(lista)) if isinstance(lista, dict) else {SUELTA.get(operacion, "expr"): lista}
    if (regla := _busca(SIN_PARAMETROS, operacion, cruda)) is not None:
        suyas = {str(cruda["var"])} if cruda.get("var") else set(regla[0])
        if sobran := {v for k in regla[1] for t in _textos(cruda.get(k)) for v in _letras(t)} - suyas:
            raise ValidationError(f"BAD_INPUT: {'hay letras' if len(sobran) > 1 else 'hay una letra'} sin valor ({', '.join(sorted(sobran))}): esto solo se puede calcular con números")
    return (entrada if lista == entrada else lista), aviso           # si nada cambia, la misma: quien la pasa apunta qué datos se leen


def _con_su_letra(operacion: str, entrada: object) -> tuple[object, str]:
    dada = entrada
    if isinstance(entrada, str):
        entrada = {SUELTA.get(operacion, "expr"): entrada}
    if not isinstance(entrada, dict):
        return dada, ""
    entrada = dict(dict.items(entrada))                      # sin avisar a quien apunta qué datos se leen
    if entrada.get("vars"):
        return dada, ""
    aviso = ""
    if operacion == "serie" and not entrada.get("var") and isinstance(t := entrada.get("termino"), str) and not re.search(rf"(?<![{_ABC}])[nk](?![{_ABC}])", t):
        for i in ("i", "j"):                                 # Σ 1/i²: aquí la i es el índice, no √−1
            if cambia(t, i, "") != t:
                entrada = dada = {**entrada, "termino": cambia(t, i, "n")}
                aviso = f"el índice {i} se ha cambiado por n"
                break
    if operacion == "edo" and isinstance(entrada.get("ecuacion"), str):
        from academic_core.domain.circuits.mathlab import edo_datos_iniciales

        if entrada.get("calculo", "general") in ("general", "pvi", "primer_orden"):      # y' = 2y, y(1) = 3: los datos van con la ecuación
            sola, datos = edo_datos_iniciales.separa(entrada["ecuacion"])
            if datos:
                entrada = {**{k: v for k, v in entrada.items() if k not in ("inicial", "t0")}, "calculo": "pvi", "ecuacion": sola, "iniciales": datos}
        texto, var, funcion = ecuacion_diferencial(funciones_pegadas.en_texto(entrada["ecuacion"]), str(entrada.get("var") or ""), str(entrada.get("funcion") or ""))
        return {**entrada, "ecuacion": texto, **({"var": var} if var else {}), **({"funcion": funcion} if funcion != "y" else {})}, ""
    fija = _busca(FIJA, operacion, entrada)
    regla = fija or _busca(CON_VAR, operacion, entrada)
    if regla is None or entrada.get("var") and not fija:
        return dada, aviso
    suya, claves = regla
    letras = {v for k in claves for t in _textos(entrada.get(k)) for v in _letras(t)} - {str(p) for p in entrada.get("parametros") or () if isinstance(p, str)}
    if len(letras) > 1 and len(letras & VARIABLES) == 1 and not fija:
        letras &= VARIABLES
    if len(letras) != 1 or suya in letras:
        return dada, aviso
    letra, = letras
    if not fija:
        return {**entrada, "var": letra}, aviso
    nueva = {k: v if k not in claves else cambia(v, letra, suya) if isinstance(v, str) else [cambia(w, letra, suya) if isinstance(w, str) else w for w in v] if isinstance(v, (list, tuple)) else v
             for k, v in entrada.items()}
    return nueva, f"la letra {letra} se ha cambiado por {suya}"


__all__ = ["prepara", "cambia"]
