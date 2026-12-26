# SPDX-License-Identifier: MIT
"""Formateador y renderizador rico paso a paso en LaTeX / KaTeX para Circuitos.

Convierte de forma determinista (sin ``float`` y sin dependencias externas) las
expresiones, magnitudes, ``Paso``, ``Traza`` y ``Resultado`` del laboratorio de
Circuitos en:

- LaTeX listo para **KaTeX** (``ui/latex_view.py`` vía ``pasos_comunes.py``);
- desarrollo paso a paso en **Markdown + LaTeX** (``traza_a_markdown_latex``,
  ``resultado_a_markdown_latex``) con fórmulas en bloque ``$$ ... $$``,
  sustituciones, justificación física/matemática, hipótesis y sello;
- bloques **LaTeX** listos para informes PDF/LaTeX (``resultado_a_latex_doc``).
"""

from __future__ import annotations

import functools
import re
from decimal import Decimal
from fractions import Fraction

__all__ = [
    "FASE_ES",
    "numero_a_latex",
    "complejo_a_latex",
    "polinomio_a_latex",
    "funcion_transferencia_a_latex",
    "matriz_sistema_a_latex",
    "expresion_a_latex",
    "alinear_ecuaciones_latex",
    "paso_a_latex",
    "resumen_cajas_latex",
    "traza_a_markdown_latex",
    "resultado_a_markdown_latex",
    "resultado_a_latex_doc",
    "informe_dc_a_markdown_latex",
    "informe_dc_a_latex_doc",
    "fasorial_a_markdown_latex",
    "transitorio_a_markdown_latex",
    "documento_latex_completo",
    "guia_estudiante_markdown_latex",
    "guia_estudiante_latex_doc",
    "validar_latex",
]

FASE_ES: dict[str, str] = {
    "CLASSIFY": "Clasificación",
    "CHOOSE_METHOD": "Selección de método",
    "ASSUME": "Hipótesis",
    "FORMULATE": "Planteamiento",
    "SOLVE": "Resolución",
    "CHECK_ASSUMPTION": "Comprobación de hipótesis",
    "BACKTRACK": "Reconsideración",
    "RESULT": "Resultado",
    "VERIFY": "Verificación",
}

_GRIEGAS = (
    ("Δ", r"\Delta "),
    ("Ω", r"\Omega"),
    ("Ω", r"\Omega"),
    ("α", r"\alpha"),
    ("β", r"\beta"),
    ("γ", r"\gamma"),
    ("δ", r"\delta"),
    ("ε", r"\varepsilon"),
    ("η", r"\eta"),
    ("θ", r"\theta"),
    ("λ", r"\lambda"),
    ("μ", r"\mu"),
    ("µ", r"\mu"),
    ("π", r"\pi"),
    ("ρ", r"\rho"),
    ("σ", r"\sigma"),
    ("τ", r"\tau"),
    ("φ", r"\varphi"),
    ("ϕ", r"\phi"),
    ("ω", r"\omega"),
    ("∞", r"\infty"),
)

_OPERADORES_ASCII = (
    ("=>", r" \Rightarrow "),
    ("->", r" \Rightarrow "),
    ("<=", r" \le "),
    (">=", r" \ge "),
    ("!=", r" \ne "),
    ("||", r" \parallel "),
)
_OPERADORES_UNI = (
    ("⇒", r" \Rightarrow "),
    ("→", r" \to "),
    ("↔", r" \Leftrightarrow "),
    ("≤", r" \le "),
    ("≥", r" \ge "),
    ("≠", r" \ne "),
    ("≈", r" \approx "),
    ("±", r" \pm "),
    ("×", r" \times "),
    ("·", r" \cdot "),
    ("∥", r" \parallel "),
    ("‖", r" \parallel "),
    ("∠", r" \angle "),
    ("°", r"^\circ"),
    ("ᵀ", r"^{\mathsf{T}}"),
    ("∫", r"\int "),
    ("−", "-"),
)
_OPERADORES = _OPERADORES_ASCII + _OPERADORES_UNI

_SUPERINDICES = {
    "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
    "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9",
    "⁻": "-", "⁺": "+",
}
_RE_SUP = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
_RE_CIENTIFICA = re.compile(r"(?<![A-Za-z_])(-?\d+(?:\.\d+)?)[eE]([+-]?\d+)\b")
_RE_SQRT_PAR = re.compile(r"√\(([^()]+)\)")
_RE_SQRT_TOK = re.compile(r"√([A-Za-z0-9_\\]+)")
_RE_FRAC_PAR = re.compile(r"\(([^()]+)\)\s*/\s*\(([^()]+)\)")
_RE_SUB = re.compile(
    r"(\\(?:alpha|beta|gamma|Gamma|omega|Omega|theta|Theta|varphi|phi|Phi|tau|lambda|Lambda|mu|sigma|Sigma|Delta|delta|varepsilon|pi|Pi)|"
    r"(?<!\\)(?<![A-Za-z_])(?!lim_)[A-Za-z]{1,3})"
    r"_([A-Za-z0-9,]+(?:\.[A-Za-z0-9]+)?)"
)
_RE_UNIDADES = re.compile(
    r"(?<=\d)\s*(GHz|MHz|kHz|Hz|Mohm|kohm|mohm|ohm|M\\Omega|k\\Omega|m\\Omega|\\Omega|"
    r"mV|uV|\\mu V|kV|mA|uA|\\mu A|mW|kW|MW|mH|uH|\\mu H|nH|pF|nF|uF|\\mu F|mF|"
    r"dBm|dBV|dBu|dB|rad/s|A/V\^\{2\}|V|A|W|F|H|S|s|ms|us|\\mu s|ns|K)\b"
)

_SUB_GRIEGAS = {
    "pi": r"\pi",
    "mu": r"\mu",
    "beta": r"\beta",
    "alpha": r"\alpha",
    "theta": r"\theta",
    "omega": r"\omega",
    "tau": r"\tau",
    "gamma": r"\gamma",
}


def numero_a_latex(valor) -> str:
    """Formatea un ``Fraction``, ``Decimal``, ``int`` o cadena numérica en LaTeX limpio."""
    if isinstance(valor, bool):
        return r"\text{sí}" if valor else r"\text{no}"
    if hasattr(valor, "re") and hasattr(valor, "im"):
        return complejo_a_latex(valor)
    if isinstance(valor, Fraction):
        if valor.denominator == 1:
            return str(valor.numerator)
        if valor.numerator < 0:
            return rf"-\frac{{{-valor.numerator}}}{{{valor.denominator}}}"
        return rf"\frac{{{valor.numerator}}}{{{valor.denominator}}}"
    if isinstance(valor, Decimal):
        if not valor.is_finite():
            return r"\infty" if valor > 0 else r"-\infty"
        if valor == 0:
            return "0"
        mag = abs(valor)
        if mag >= Decimal("1e5") or mag < Decimal("1e-3"):
            s = f"{valor:.6e}"
            mant, exp = s.split("e")
            mant = mant.rstrip("0").rstrip(".")
            return rf"{mant} \times 10^{{{int(exp)}}}"
        s = f"{valor:.6f}".rstrip("0").rstrip(".")
        return s or "0"
    if isinstance(valor, int):
        return str(valor)
    return expresion_a_latex(str(valor))


def complejo_a_latex(z, *, modo: str = "rect") -> str:
    """Formatea un complejo (``DecimalComplex``/``RationalComplex``) en forma rectangular o polar."""
    re_v = z.re
    im_v = z.im
    if modo == "polar":
        from academic_core.domain.circuits.math.trig import decimal_atan2, decimal_pi, make_context
        ctx = make_context()
        re_d = Decimal(re_v.numerator) / Decimal(re_v.denominator) if isinstance(re_v, Fraction) else Decimal(str(re_v))
        im_d = Decimal(im_v.numerator) / Decimal(im_v.denominator) if isinstance(im_v, Fraction) else Decimal(str(im_v))
        mag = ctx.sqrt(ctx.add(ctx.multiply(re_d, re_d), ctx.multiply(im_d, im_d)))
        ang_rad = decimal_atan2(im_d, re_d, ctx)
        ang_deg = ctx.divide(ctx.multiply(ang_rad, Decimal(180)), decimal_pi(ctx))
        return rf"{numero_a_latex(mag)} \angle {numero_a_latex(ang_deg)}^\circ"
    if im_v == 0:
        return numero_a_latex(re_v)
    if re_v == 0:
        if im_v == 1:
            return "j"
        if im_v == -1:
            return "-j"
        return f"j{numero_a_latex(im_v)}" if im_v > 0 else f"-j{numero_a_latex(-im_v)}"
    signo = "+" if im_v > 0 else "-"
    im_abs = im_v if im_v > 0 else -im_v
    im_txt = "j" if im_abs == 1 else f"j{numero_a_latex(im_abs)}"
    return f"{numero_a_latex(re_v)} {signo} {im_txt}"


def polinomio_a_latex(coefs, *, var: str = "s") -> str:
    """Formatea un polinomio (coeficientes en orden descendente de grado) en LaTeX."""
    n = len(coefs) - 1
    terminos: list[str] = []
    for idx, c in enumerate(coefs):
        grado = n - idx
        if c == 0:
            continue
        neg = c < 0
        c_abs = -c if neg else c
        if grado == 0:
            cuerpo = numero_a_latex(c_abs)
        else:
            pot = var if grado == 1 else f"{var}^{{{grado}}}"
            cuerpo = pot if c_abs == 1 else f"{numero_a_latex(c_abs)}{pot}"
        if not terminos:
            terminos.append(f"-{cuerpo}" if neg else cuerpo)
        else:
            terminos.append(f"- {cuerpo}" if neg else f"+ {cuerpo}")
    return " ".join(terminos) if terminos else "0"


def funcion_transferencia_a_latex(num, den, *, var: str = "s", nombre: str = "H") -> str:
    """Formatea una función de transferencia ``H(s) = N(s)/D(s)`` en LaTeX."""
    return rf"{nombre}({var}) = \frac{{{polinomio_a_latex(num, var=var)}}}{{{polinomio_a_latex(den, var=var)}}}"


def matriz_sistema_a_latex(A, incognitas, b) -> str:
    """Formatea un sistema lineal ``A·x = b`` (MNA, nodos o mallas) en ``bmatrix``."""
    filas_a = r" \\ ".join(" & ".join(numero_a_latex(v) for v in fila) for fila in A)
    col_x = r" \\ ".join(expresion_a_latex(str(v)) for v in incognitas)
    col_b = r" \\ ".join(numero_a_latex(v) for v in b)
    return (
        rf"\begin{{bmatrix}} {filas_a} \end{{bmatrix}} "
        rf"\begin{{bmatrix}} {col_x} \end{{bmatrix}} = "
        rf"\begin{{bmatrix}} {col_b} \end{{bmatrix}}"
    )


def _sub_latex(m: re.Match) -> str:
    base, sub = m.group(1), m.group(2)
    if sub in _SUB_GRIEGAS:
        return f"{base}_{{{_SUB_GRIEGAS[sub]}}}"
    if len(sub) == 1:
        return f"{base}_{{{sub}}}"
    return rf"{base}_{{\text{{{sub}}}}}"


def _sci_latex(m: re.Match) -> str:
    mant, exp = m.group(1), int(m.group(2))
    if mant in ("1", "1.0"):
        return rf"10^{{{exp}}}"
    return rf"{mant} \times 10^{{{exp}}}"


def _unidad_latex(m: re.Match) -> str:
    u = m.group(1)
    if u in ("kohm", r"k\Omega"):
        return r"\,\text{k}\Omega"
    if u in ("Mohm", r"M\Omega"):
        return r"\,\text{M}\Omega"
    if u in ("mohm", r"m\Omega"):
        return r"\,\text{m}\Omega"
    if u in ("ohm", r"\Omega"):
        return r"\,\Omega"
    if u.startswith(r"\mu "):
        return rf"\,\mu\text{{{u[4:]}}}"
    return rf"\,\text{{{u}}}"


_UNIDADES_FRAC = frozenset({
    "rad/s", "A/V", "V/A", "V/K", "eV/K", "J/K", "W/K", "W/m", "N/m",
    "S/Ω", "S/\\Omega", "V/s", "A/s", "dB/dec", "mA/V",
})
_B1 = r"\{[^{}]*\}"
_B2 = rf"\{{(?:[^{{}}]|{_B1})*\}}"
_BRACE_GRP = rf"\{{(?:[^{{}}]|{_B2})+\}}"
_TOK_ATOM = (
    rf"(?:\\sqrt{_BRACE_GRP}|"
    rf"(?!\\sqrt\b)\\[A-Za-z]+(?:_{_BRACE_GRP})?(?:\^{_BRACE_GRP})?|"
    rf"[A-Za-z0-9]+(?:_{_BRACE_GRP})?(?:\^{_BRACE_GRP})?)"
)
_RE_FRAC_TOK_PAR = re.compile(rf"({_TOK_ATOM})\s*/\s*\(([^()]+)\)")
_RE_FRAC_PAR_TOK = re.compile(rf"\(([^()]+)\)\s*/\s*({_TOK_ATOM})")
_RE_FRAC_TOK_TOK = re.compile(rf"({_TOK_ATOM})\s*/\s*({_TOK_ATOM})")


def _fin_paren(s: str, inicio: int) -> int:
    """Devuelve el índice del ')' que cierra el '(' en ``inicio``, o -1."""
    prof = 0
    for i in range(inicio, len(s)):
        if s[i] == "(":
            prof += 1
        elif s[i] == ")":
            prof -= 1
            if prof == 0:
                return i
    return -1


_FUNCIONES_TEX = (
    ("atan2", r"\operatorname{atan2}"),
    ("arcsin", r"\arcsin"),
    ("arccos", r"\arccos"),
    ("arctan", r"\arctan"),
    ("asin", r"\arcsin"),
    ("acos", r"\arccos"),
    ("atan", r"\arctan"),
    ("sinh", r"\sinh"),
    ("cosh", r"\cosh"),
    ("tanh", r"\tanh"),
    ("log10", r"\log_{10}"),
    ("log2", r"\log_{2}"),
    ("sin", r"\sin"),
    ("cos", r"\cos"),
    ("tan", r"\tan"),
    ("cot", r"\cot"),
    ("sec", r"\sec"),
    ("csc", r"\csc"),
    ("exp", r"\exp"),
    ("ln", r"\ln"),
    ("log", r"\log"),
    ("Re", r"\operatorname{Re}"),
    ("Im", r"\operatorname{Im}"),
    ("arg", r"\arg"),
    ("det", r"\det"),
    ("lim", r"\lim"),
)
_RE_FUNCIONES = re.compile(
    r"(?<!\\)\b(" + "|".join(k for k, _ in _FUNCIONES_TEX) + r")\s*(?=\()"
)
_MAP_FUNCIONES = dict(_FUNCIONES_TEX)
_RE_POW_PAR = re.compile(r"\^\(([^()]+)\)")
_RE_ABS_CALL = re.compile(r"(?<!\\)\babs\(([^()]+)\)")
_RE_SQRT_CALL = re.compile(r"(?<!\\)\bsqrt\(([^()]+)\)")
_RE_GRIEGAS_ASCII = re.compile(
    r"(?<!\\)(?<![A-Za-z_])(omega|Omega|varphi|phi|Phi|tau|theta|Theta|"
    r"alpha|beta|gamma|Gamma|delta|Delta|sigma|Sigma|lambda|Lambda|pi|Pi)(?![A-Za-z])"
)
_RE_HAT_COMB = re.compile(r"([A-Za-z])\u0302")
_RE_BARE_PCT = re.compile(r"(?<!\\)%")
_RE_OP_EXTRA = re.compile(r"(?<!\\)\b(lim(?=_)|ln(?=\|))")


_RE_PAR_SLASH_PAR = re.compile(r"\)\s*/\s*\(")
_RE_TOK_SLASH_OPEN = re.compile(rf"({_TOK_ATOM})\s*/\s*\(")
_RE_MULTI_SPACE = re.compile(r"\s{2,}")


def _autosize_parens(s: str) -> str:
    """Convierte ``(...)`` en ``\\left(...\\right)`` solo cuando encierra ``\\frac`` o ``\\sqrt``."""
    if "(" not in s or (r"\frac{" not in s and r"\sqrt{" not in s):
        return s
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "(" and (i == 0 or s[i - 1] != "\\"):
            fin = _fin_paren(s, i)
            if fin > i:
                inner = _autosize_parens(s[i + 1:fin])
                if r"\frac{" in inner or r"\sqrt{" in inner:
                    out.append(r"\left(" + inner + r"\right)")
                else:
                    out.append("(" + inner + ")")
                i = fin + 1
                continue
        out.append(s[i])
        i += 1
    return "".join(out)


def _aplica_fracciones(s: str) -> str:
    """Convierte divisiones algebraicas (incluidos paréntesis anidados) a \\frac{num}{den}."""
    if "/" not in s:
        return s
    # 1. (...)/(...) con soporte de paréntesis anidados a ambos lados
    if ")" in s and "(" in s:
        for _ in range(4):
            idx = s.find(")/(")
            if idx < 0:
                m_sp = _RE_PAR_SLASH_PAR.search(s)
                if not m_sp:
                    break
                close_l = m_sp.start()
                open_r = m_sp.end() - 1
            else:
                close_l = idx
                open_r = idx + 2
            prof = 0
            open_l = -1
            for k in range(close_l, -1, -1):
                if s[k] == ")":
                    prof += 1
                elif s[k] == "(":
                    prof -= 1
                    if prof == 0:
                        open_l = k
                        break
            close_r = _fin_paren(s, open_r)
            if open_l < 0 or close_r < 0:
                break
            num = s[open_l + 1:close_l]
            den = s[open_r + 1:close_r]
            s = s[:open_l] + rf"\frac{{{num}}}{{{den}}}" + s[close_r + 1:]
    # 2. tok / (...) con soporte de paréntesis anidados (ej: g_m / (2\pi(C_{\pi} + C_{\mu})))
    if "(" in s and "/" in s:
        for _ in range(4):
            m = _RE_TOK_SLASH_OPEN.search(s)
            if not m:
                break
            fin = _fin_paren(s, m.end() - 1)
            if fin < 0:
                break
            num = m.group(1)
            den = s[m.end():fin]
            s = s[:m.start()] + rf"\frac{{{num}}}{{{den}}}" + s[fin + 1:]
    # 3. (...)/tok
    if ")" in s and "/" in s:
        for _ in range(2):
            nuevo = _RE_FRAC_PAR_TOK.sub(r"\\frac{\1}{\2}", s)
            if nuevo == s:
                break
            s = nuevo

    if "/" not in s:
        return s

    # 4. tok/tok salvo pares de unidades conocidas
    def _rep_tok(m: re.Match) -> str:
        a, b = m.group(1), m.group(2)
        if f"{a}/{b}" in _UNIDADES_FRAC or (a in ("rad", "eV", "dB", "mA", "S", "A", "V") and b in ("s", "K", "V", "A", "dec", r"\Omega")):
            return m.group(0)
        return rf"\frac{{{a}}}{{{b}}}"

    return _RE_FRAC_TOK_TOK.sub(_rep_tok, s)


@functools.lru_cache(maxsize=2048)
def _expresion_a_latex_cached(s: str) -> str:
    es_ascii = s.isascii()
    # 1. Superíndices Unicode (², ⁻³, etc.), acento circunflejo combinante (x̂) y potencias ^(expr)
    if not es_ascii:
        s = _RE_HAT_COMB.sub(r"\\hat{\1}", s)
        s = _RE_SUP.sub(
            lambda m: "^{" + "".join(_SUPERINDICES[ch] for ch in m.group(0)) + "}",
            s,
        )
    if "^(" in s:
        s = _RE_POW_PAR.sub(r"^{\1}", s)
    # 2. Notación científica antes de sustituir letras griegas
    if "e" in s or "E" in s:
        s = _RE_CIENTIFICA.sub(_sci_latex, s)
    # 3. Raíces cuadradas y valor absoluto
    if "sqrt(" in s:
        s = _RE_SQRT_CALL.sub(r"\\sqrt{\1}", s)
    if not es_ascii and "√" in s:
        s = _RE_SQRT_PAR.sub(r"\\sqrt{\1}", s)
        s = _RE_SQRT_TOK.sub(r"\\sqrt{\1}", s)
    if "abs(" in s:
        s = _RE_ABS_CALL.sub(r"\\left|\1\\right|", s)
    # 4. Letras griegas (Unicode y nombres ASCII aislados)
    if not es_ascii:
        for uni, tex in _GRIEGAS:
            if uni in s:
                s = s.replace(uni, tex)
    s = _RE_GRIEGAS_ASCII.sub(lambda m: "\\" + m.group(1), s)
    # 5. Operadores y escape de porcentaje literal
    for op, tex in _OPERADORES_ASCII:
        if op in s:
            s = s.replace(op, tex)
    if not es_ascii:
        for op, tex in _OPERADORES_UNI:
            if op in s:
                s = s.replace(op, tex)
    if "%" in s:
        s = _RE_BARE_PCT.sub(r"\\%", s)
    # 6. Funciones matemáticas estándar (sin, cos, ln, log10, exp, atan2, Re, Im...)
    if "(" in s:
        s = _RE_FUNCIONES.sub(lambda m: _MAP_FUNCIONES[m.group(1)], s)
    if "lim_" in s or "ln|" in s:
        s = _RE_OP_EXTRA.sub(r"\\\1", s)
    # 7. Subíndices de circuitos antes de fracciones (para que I_C/V_T -> \frac{I_{C}}{V_{T}})
    if "_" in s:
        s = _RE_SUB.sub(_sub_latex, s)
    # 8. Fracciones algebraicas inteligentes (con paréntesis anidados)
    s = _aplica_fracciones(s)
    # 9. Delimitadores autoescalados \left( ... \right) cuando encierran \frac o \sqrt
    s = _autosize_parens(s)
    # 10. Unidades pegadas a números
    s = _RE_UNIDADES.sub(_unidad_latex, s)
    # Limpiar espacios dobles
    if "  " in s:
        s = _RE_MULTI_SPACE.sub(" ", s)
    return s.strip()


def expresion_a_latex(texto: str) -> str:
    """Convierte una expresión o ecuación textual de Circuitos a LaTeX de fidelidad editorial."""
    if not texto:
        return ""
    s = str(texto).strip()
    if not s:
        return ""
    return _expresion_a_latex_cached(s)


_RE_UNICODE_PENDIENTE = re.compile(r"[×·±≤≥≠√∞→⇒Ωωφτπλμ²³⁻⁰¹⁴⁵⁶⁷⁸⁹∠∥‖°−∫ᵀ\u0302]")


def validar_latex(tex: str) -> list[str]:
    """Comprueba invariantes sintácticos KaTeX/LaTeX: llaves, \\left/\\right, entornos,
    porcentajes sin escapar y ausencia de símbolos Unicode matemáticos residuales."""
    problemas: list[str] = []
    if not tex:
        return problemas
    limpio = tex.replace(r"\{", "").replace(r"\}", "")
    bal = 0
    for ch in limpio:
        if ch == "{":
            bal += 1
        elif ch == "}":
            bal -= 1
            if bal < 0:
                problemas.append("llaves desbalanceadas (cierre sin apertura)")
                break
    if bal > 0:
        problemas.append(f"llaves sin cerrar ({bal})")
    n_l = len(re.findall(r"\\left(?![A-Za-z])", tex))
    n_r = len(re.findall(r"\\right(?![A-Za-z])", tex))
    if n_l != n_r:
        problemas.append(f"\\left/\\right desbalanceados ({n_l} vs {n_r})")
    begins = re.findall(r"\\begin\{([^}]+)\}", tex)
    ends = re.findall(r"\\end\{([^}]+)\}", tex)
    if len(begins) != len(ends) or sorted(begins) != sorted(ends):
        problemas.append(f"entornos \\begin/\\end desbalanceados ({begins} vs {ends})")
    if re.search(r"(?<!\\)%", tex):
        problemas.append("porcentaje '%' sin escapar")
    if re.search(r"\\frac\{[^{}]*\}\{\\sqrt\}", tex):
        problemas.append("comando \\sqrt partido dentro de \\frac")
    stray = sorted(set(_RE_UNICODE_PENDIENTE.findall(tex)))
    if stray:
        problemas.append(f"símbolos Unicode residuales: {''.join(stray)}")
    return problemas


def alinear_ecuaciones_latex(texto: str) -> str:
    """Si ``texto`` contiene varias ecuaciones separadas por ``;``, las apila en ``aligned``."""
    partes = [p.strip() for p in str(texto).split(";") if p.strip()]
    if len(partes) <= 1:
        return expresion_a_latex(texto)
    filas = []
    for p in partes:
        tex = expresion_a_latex(p)
        if "=" in tex and r"\le" not in tex and r"\ge" not in tex and r"\ne" not in tex:
            izq, der = tex.split("=", 1)
            filas.append(f"{izq.strip()} &= {der.strip()}")
        else:
            filas.append(f"& {tex}")
    return r"\begin{aligned} " + r" \\ ".join(filas) + r" \end{aligned}"


def paso_a_latex(paso) -> str:
    """Genera una fórmula LaTeX limpia para cualquier ``Paso`` (``contrato``, ``pasos`` o ``PasoE``)."""
    antes = getattr(paso, "antes", "") or ""
    despues = getattr(paso, "despues", "") or ""
    sust = getattr(paso, "sustitucion", "") or ""
    comp = getattr(paso, "comprobacion", "") or ""

    partes: list[str] = []
    if antes and despues:
        if ";" in antes:
            partes.append(alinear_ecuaciones_latex(antes))
            partes.append(rf"\Rightarrow\; {expresion_a_latex(despues)}")
        else:
            partes.append(rf"{expresion_a_latex(antes)} \;\Rightarrow\; {expresion_a_latex(despues)}")
    elif antes:
        partes.append(alinear_ecuaciones_latex(antes))
    elif despues:
        partes.append(alinear_ecuaciones_latex(despues))

    if sust:
        partes.append(rf"\text{{con }} {expresion_a_latex(sust)}")
    if comp:
        partes.append(rf"\text{{verif.: }} {expresion_a_latex(comp)}")

    if not partes:
        regla = getattr(paso, "regla", "") or ""
        return expresion_a_latex(regla)
    if len(partes) == 1:
        return partes[0]
    return r"\begin{aligned} " + r" \\ ".join(partes) + r" \end{aligned}"


def resumen_cajas_latex(valores: dict, *, max_items: int = 6) -> str:
    """Destaca las magnitudes principales de un dict de resultados en ``\\boxed{...}``."""
    pares = []
    for k, v in valores.items():
        if v is None or isinstance(v, (dict, list, tuple, bool)):
            continue
        pares.append(rf"{expresion_a_latex(k)} = {numero_a_latex(v)}")
        if len(pares) >= max_items:
            break
    if not pares:
        return ""
    if len(pares) == 1:
        return rf"\boxed{{{pares[0]}}}"
    return r"\boxed{\begin{aligned} " + r" \\ ".join(
        p.replace(" = ", " &= ", 1) for p in pares
    ) + r" \end{aligned}}"


def traza_a_markdown_latex(traza, *, titulo: str | None = None) -> str:
    """Renderiza una ``Traza`` (``contrato.Traza`` o ``pasos.Traza``) en Markdown con bloques LaTeX."""
    pasos = getattr(traza, "pasos", ()) or ()
    lineas: list[str] = []
    if titulo:
        lineas.append(f"## {titulo}")
        lineas.append("")
    for idx, p in enumerate(pasos, start=1):
        fase = getattr(p, "fase", "")
        metodo = getattr(p, "metodo", "")
        regla = getattr(p, "regla", "") or f"Paso {idx}"
        etiqueta = getattr(p, "etiqueta", "")
        cab = f"### Paso {idx} — {regla}"
        if fase and metodo:
            fase_es = FASE_ES.get(fase, fase)
            cab = f"### Paso {idx} — **{fase_es}** · {metodo}: {regla}"
        elif etiqueta:
            cab = f"### Paso {idx} — {regla} ({etiqueta})"
        lineas.append(cab)
        tex = paso_a_latex(p)
        if tex:
            lineas.append("")
            lineas.append("$$")
            lineas.append(tex)
            lineas.append("$$")
        sust = getattr(p, "sustitucion", "")
        if sust:
            lineas.append(f"- **Sustitución:** ${expresion_a_latex(sust)}$")
        motivo = getattr(p, "motivo", "")
        if motivo:
            lineas.append(f"- **Justificación:** {motivo}")
        motivo_no = getattr(p, "motivo_no", "")
        if motivo_no:
            lineas.append(f"- **Por qué no otros métodos:** {motivo_no}")
        for h in getattr(p, "hipotesis", ()) or ():
            txt = h.linea() if hasattr(h, "linea") else str(h)
            lineas.append(f"- **Hipótesis:** {txt}")
        comp = getattr(p, "comprobacion", "")
        if comp:
            lineas.append(f"- **Comprobación:** {comp}")
        lineas.append("")
    return "\n".join(lineas).strip()


def resultado_a_markdown_latex(res) -> str:
    """Renderiza un ``contrato.Resultado`` completo en Markdown + LaTeX paso a paso."""
    lineas: list[str] = []
    res_id = getattr(res, "id", "Cálculo")
    formula = getattr(res, "formula", "")
    lineas.append(f"# {res_id}")
    if formula:
        lineas.append("")
        lineas.append("$$")
        lineas.append(expresion_a_latex(formula))
        lineas.append("$$")
    traza = getattr(res, "traza", None)
    if traza is not None and getattr(traza, "pasos", ()):
        lineas.append("")
        lineas.append(traza_a_markdown_latex(traza, titulo="Desarrollo paso a paso"))
    valor = getattr(res, "valor", None)
    if isinstance(valor, dict) and valor:
        caja = resumen_cajas_latex(valor)
        if caja:
            lineas.append("")
            lineas.append("## Resultado final")
            lineas.append("")
            lineas.append("$$")
            lineas.append(caja)
            lineas.append("$$")
        lineas.append("")
        lineas.append("## Tabla de magnitudes")
        lineas.append("")
        lineas.append("| Magnitud | Valor |")
        lineas.append("|---|---|")
        for k, v in valor.items():
            if isinstance(v, (dict, list, tuple)):
                continue
            lineas.append(f"| ${expresion_a_latex(k)}$ | ${numero_a_latex(v)}$ |")
    hip = getattr(res, "hipotesis", ()) or ()
    if hip:
        lineas.append("")
        lineas.append("## Hipótesis")
        for h in hip:
            lineas.append(f"- {h}")
    sello = getattr(res, "sello", None)
    if sello is not None:
        estado = "✔ VERIFICADO" if getattr(sello, "ok", False) else f"⚠ {getattr(sello, 'veredicto', '')}"
        lineas.append("")
        lineas.append(f"**Sello de verificación:** {estado} — {getattr(sello, 'metodo', '')} ({getattr(sello, 'detalle', '')})")
    return "\n".join(lineas).strip()


def resultado_a_latex_doc(res) -> str:
    """Genera un bloque LaTeX (``enumerate`` + ``align*``) listo para compilar con ``pdflatex``."""
    lineas: list[str] = []
    res_id = getattr(res, "id", "Calculo").replace("_", r"\_")
    formula = getattr(res, "formula", "")
    lineas.append(rf"\subsection*{{{res_id}}}")
    if formula:
        lineas.append(r"\[")
        lineas.append(expresion_a_latex(formula))
        lineas.append(r"\]")
    traza = getattr(res, "traza", None)
    pasos = getattr(traza, "pasos", ()) if traza is not None else ()
    if pasos:
        lineas.append(r"\begin{enumerate}")
        for p in pasos:
            regla = (getattr(p, "regla", "") or "Paso").replace("_", r"\_")
            motivo = (getattr(p, "motivo", "") or "").replace("_", r"\_")
            tex = paso_a_latex(p)
            lineas.append(rf"  \item \textbf{{{regla}}}")
            if tex:
                lineas.append(rf"  \[ {tex} \]")
            if motivo:
                lineas.append(rf"  \emph{{{motivo}}}")
        lineas.append(r"\end{enumerate}")
    valor = getattr(res, "valor", None)
    if isinstance(valor, dict) and valor:
        caja = resumen_cajas_latex(valor)
        if caja:
            lineas.append(rf"\[ {caja} \]")
    return "\n".join(lineas)


def informe_dc_a_markdown_latex(inf) -> str:
    """Renderiza un ``InformeDC`` completo en Markdown + LaTeX (pasos, tensiones, corrientes y sello)."""
    lineas = [f"# Resolución DC — {inf.objetivo} ({inf.metodo})", ""]
    if inf.traza and inf.traza.pasos:
        lineas.append(traza_a_markdown_latex(inf.traza, titulo="Desarrollo paso a paso"))
    sol = inf.solucion
    cajas: dict = {}
    if sol.tensiones:
        lineas.extend(["", "## Tensiones nodales", "", "| Nodo | Tensión |", "|---|---|"])
        for k in sorted(sol.tensiones):
            v = sol.tensiones[k]
            cajas[f"V_{k}"] = v
            lineas.append(f"| `{k}` | ${numero_a_latex(v)}\\,\\text{{V}}$ |")
    if sol.corrientes:
        lineas.extend(["", "## Corrientes de rama", "", "| Rama | Corriente |", "|---|---|"])
        for k in sorted(sol.corrientes):
            v = sol.corrientes[k]
            cajas[f"I_{k}"] = v
            lineas.append(f"| `{k}` | ${numero_a_latex(v)}\\,\\text{{A}}$ |")
    if inf.equivalente:
        lineas.extend(["", "## Equivalente", ""])
        for k in sorted(inf.equivalente):
            lineas.append(f"- ${expresion_a_latex(k)} = {numero_a_latex(inf.equivalente[k])}$")
    if cajas:
        lineas.extend(["", "$$", resumen_cajas_latex(cajas), "$$"])
    if inf.sello is not None:
        lineas.extend(["", f"**Sello:** {inf.sello.linea()}"])
    return "\n".join(lineas).strip()


def informe_dc_a_latex_doc(inf) -> str:
    """Bloque LaTeX completo para un ``InformeDC``."""
    lineas = [rf"\subsection*{{Resoluci\'on DC ({inf.metodo})}}"]
    if inf.traza and inf.traza.pasos:
        lineas.append(r"\begin{enumerate}")
        for p in inf.traza.pasos:
            regla = (p.regla or "Paso").replace("_", r"\_")
            lineas.append(rf"  \item \textbf{{{p.fase} · {p.metodo}}}: {regla}")
            tex = paso_a_latex(p)
            if tex:
                lineas.append(rf"  \[ {tex} \]")
            if p.motivo:
                lineas.append(r"  \emph{" + p.motivo.replace("_", r"\_") + "}")
        lineas.append(r"\end{enumerate}")
    cajas = {f"V_{k}": v for k, v in sorted(inf.solucion.tensiones.items())}
    cajas.update({f"I_{k}": v for k, v in sorted(inf.solucion.corrientes.items())})
    if cajas:
        lineas.append(rf"\[ {resumen_cajas_latex(cajas)} \]")
    return "\n".join(lineas)


def fasorial_a_markdown_latex(res_ac, *, titulo: str | None = None) -> str:
    """Renderiza una solución AC fasorial en Markdown + LaTeX (forma rectangular y polar)."""
    tit = titulo or "Análisis en régimen permanente senoidal (AC)"
    lineas = [f"# {tit}", ""]
    op = getattr(res_ac, "operating_point", None)
    freq = getattr(res_ac, "frequency", None) or (getattr(op, "frequency", None) if op is not None else None)
    if freq is not None:
        f_val = freq.to_base() if hasattr(freq, "to_base") else freq
        lineas.extend([
            "$$",
            rf"f = {numero_a_latex(f_val)}\,\text{{Hz}}, \qquad \omega = 2\pi f",
            "$$",
            "",
        ])
    raw_nodos = getattr(res_ac, "node_voltages", None) or ()
    if isinstance(raw_nodos, dict):
        pares = sorted(raw_nodos.items(), key=lambda kv: str(kv[0]))
    else:
        pares = sorted(
            ((getattr(np, "node", str(i)), getattr(np, "phasor", np)) for i, np in enumerate(raw_nodos)),
            key=lambda kv: str(kv[0]),
        )
    cajas: dict = {}
    if pares:
        lineas.extend([
            "## Tensiones fasoriales nodales",
            "",
            "| Nodo | Rectangular | Polar |",
            "|---|---|---|",
        ])
        for k, v in pares:
            cajas[f"V_{k}"] = v
            lineas.append(
                f"| `{k}` | ${complejo_a_latex(v, modo='rect')}\\,\\text{{V}}$ "
                f"| ${complejo_a_latex(v, modo='polar')}\\,\\text{{V}}$ |"
            )
    if cajas:
        lineas.extend(["", "$$", resumen_cajas_latex(cajas), "$$"])
    return "\n".join(lineas).strip()


def transitorio_a_markdown_latex(res_tran, *, titulo: str | None = None) -> str:
    """Renderiza un resumen paso a paso en Markdown + LaTeX de una simulación transitoria."""
    tit = titulo or "Análisis transitorio en el dominio del tiempo"
    tiempos = getattr(res_tran, "times", ()) or ()
    n_pts = len(tiempos)
    t_fin = tiempos[-1] if tiempos else Decimal(0)
    lineas = [
        f"# {tit}",
        "",
        "$$",
        rf"t \in \left[0,\; {numero_a_latex(t_fin)}\,\text{{s}}\right], \qquad N = {n_pts}\text{{ muestras}}",
        "$$",
    ]
    trazas = getattr(res_tran, "node_trajectories", None) or getattr(res_tran, "node_voltages", None) or {}
    cajas: dict = {}
    if trazas:
        lineas.extend([
            "",
            "## Evolución nodal ($t = 0$, máximo y $t_{\\text{fin}}$)",
            "",
            "| Nodo | $v(0)$ | $v_{\\max}$ | $v(t_{\\text{fin}})$ |",
            "|---|---|---|---|",
        ])
        for k in sorted(trazas):
            serie = trazas[k]
            if not serie:
                continue
            v0, vmax, vf = serie[0], max(serie), serie[-1]
            cajas[f"v_{k}(t_f)"] = vf
            lineas.append(
                f"| `{k}` | ${numero_a_latex(v0)}\\,\\text{{V}}$ "
                f"| ${numero_a_latex(vmax)}\\,\\text{{V}}$ "
                f"| ${numero_a_latex(vf)}\\,\\text{{V}}$ |"
            )
    if cajas:
        lineas.extend(["", "$$", resumen_cajas_latex(cajas), "$$"])
    return "\n".join(lineas).strip()


def documento_latex_completo(obj, *, titulo: str = "Resolución de circuito") -> str:
    """Genera un documento LaTeX completo y compilable con ``pdflatex`` para ``Resultado`` o ``InformeDC``."""
    cuerpo = obj.a_latex() if hasattr(obj, "a_latex") else resultado_a_latex_doc(obj)
    tit_esc = titulo.replace("_", r"\_")
    return "\n".join([
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[spanish]{babel}",
        r"\usepackage{amsmath,amssymb,booktabs}",
        r"\usepackage[margin=2.2cm]{geometry}",
        rf"\title{{{tit_esc}}}",
        r"\date{}",
        r"\begin{document}",
        r"\maketitle",
        cuerpo,
        r"\end{document}",
        "",
    ])


def _errores_tipicos_contexto(obj) -> list[str]:
    """Consejos de examen y errores típicos según el tipo de problema."""
    texto_id = str(getattr(obj, "id", "") or getattr(obj, "metodo", "") or type(obj).__name__).lower()
    consejos: list[str] = []
    if any(k in texto_id for k in ("ac", "fasor", "bode", "rf", "pll", "filtro", "reson")):
        consejos.append("No confundas frecuencia $f$ (Hz) con pulsación $\\omega = 2\\pi f$ (rad/s).")
        consejos.append("Comprueba si los datos están en valor eficaz (RMS) o de pico ($V_{\\text{RMS}} = V_p / \\sqrt{2}$ en senoidal).")
        consejos.append("En decibelios de tensión/corriente usa $20\\log_{10}$; en potencia usa $10\\log_{10}$.")
    if any(k in texto_id for k in ("bjt", "mos", "fet", "diodo", "tramo", "soa")):
        consejos.append("Tras suponer una región de operación (ON/OFF, activa/saturación/triodo/corte), verifica siempre la desigualdad de consistencia.")
        consejos.append("Revisa que la potencia disipada y las tensiones queden dentro del área de operación segura (SOA).")
    if any(k in texto_id for k in ("dc", "mna", "informe", "reciproc", "thevenin", "norton")):
        consejos.append("Verifica el balance de potencias ($\\sum P_{\\text{entregada}} = \\sum P_{\\text{absorbida}}$) y el signo del convenio pasivo en cada rama.")
        consejos.append("Con fuentes dependientes, no las apagues al calcular $R_{\\text{th}}$: inyecta una fuente de prueba.")
    if any(k in texto_id for k in ("tran", "rc", "rl", "rlc", "condens", "bobin")):
        consejos.append("Recuerda la continuidad de $v_C(t)$ en condensadores y de $i_L(t)$ en bobinas al instante de conmutación $t = 0^+$.")
    if any(k in texto_id for k in ("calibr", "trazab", "incertid", "metrolog", "gum")):
        consejos.append("Combina las incertidumbres estándar en cuadratura ($u_c = \\sqrt{u_A^2 + u_B^2}$), nunca sumándolas linealmente.")
    if not consejos:
        consejos.append("Comprueba siempre las unidades y órdenes de magnitud del resultado final antes de darlo por bueno.")
    return consejos


def guia_estudiante_markdown_latex(
    obj,
    *,
    titulo: str | None = None,
    enunciado: str | None = None,
    datos: dict | None = None,
) -> str:
    """Hoja completa de estudio/examen en Markdown + LaTeX para cualquier resultado de Circuits
    (``Resultado``, ``InformeDC``, ``ACSolution`` o ``TransientResult``):
    1) Enunciado y datos de partida, 2) Fórmula/estrategia, 3) Desarrollo paso a paso,
    4) Resultado final en caja ``\\boxed``, 5) Comprobación independiente,
    6) Hipótesis, límites y errores típicos a evitar."""
    tit = titulo or str(getattr(obj, "id", "") or "Resolución paso a paso")
    lineas: list[str] = [f"# {tit}", ""]

    if enunciado:
        lineas.extend([f"> **Enunciado:** {enunciado}", ""])

    # 1. Datos de partida
    entradas = datos if datos is not None else getattr(obj, "entradas", None)
    if isinstance(entradas, dict) and entradas:
        lineas.extend([
            "## 1. Datos de partida",
            "",
            "| Parámetro | Valor |",
            "|---|---|",
        ])
        for k, v in entradas.items():
            if v is None or isinstance(v, (dict, list, tuple)):
                continue
            lineas.append(f"| ${expresion_a_latex(str(k))}$ | ${numero_a_latex(v)}$ |")
        lineas.append("")

    # 2. Fórmula principal y desarrollo paso a paso
    formula = getattr(obj, "formula", "")
    if formula:
        lineas.extend([
            "## 2. Ley / fórmula principal",
            "",
            "$$",
            expresion_a_latex(formula),
            "$$",
            "",
        ])

    if hasattr(obj, "node_voltages") and hasattr(obj, "operating_point"):
        lineas.append(fasorial_a_markdown_latex(obj, titulo="Resolución fasorial AC"))
    elif hasattr(obj, "node_trajectories") or hasattr(obj, "times"):
        lineas.append(transitorio_a_markdown_latex(obj, titulo="Resolución transitoria"))
    elif hasattr(obj, "solucion") and hasattr(obj, "traza"):
        lineas.append(informe_dc_a_markdown_latex(obj))
        lineas.append("")
    else:
        traza = getattr(obj, "traza", None)
        if traza is not None and getattr(traza, "pasos", ()):
            lineas.append(traza_a_markdown_latex(traza, titulo="3. Desarrollo paso a paso"))
            lineas.append("")
        valor = getattr(obj, "valor", None)
        if isinstance(valor, dict) and valor:
            caja = resumen_cajas_latex(valor)
            if caja:
                lineas.extend(["## 4. Resultado final", "", "$$", caja, "$$", ""])
            lineas.extend(["| Magnitud | Valor |", "|---|---|"])
            for k, v in valor.items():
                if v is None or isinstance(v, (dict, list, tuple)):
                    continue
                lineas.append(f"| ${expresion_a_latex(k)}$ | ${numero_a_latex(v)}$ |")
            lineas.append("")

    # 5. Comprobación independiente ("¿Cómo sé que está bien?")
    checks: list[str] = []
    sello = getattr(obj, "sello", None)
    if sello is not None:
        verd = getattr(sello, "veredicto", None)
        verd_txt = getattr(verd, "value", str(verd)) if verd is not None else ""
        if getattr(sello, "ok", False):
            checks.append(f"**Verificación independiente ({verd_txt}):** comprobado por segundo camino independiente.")
        elif verd_txt:
            checks.append(f"**Estado de verificación:** `{verd_txt}`.")
        nota = getattr(sello, "nota", "") or getattr(sello, "detalle", "")
        if nota:
            checks.append(f"Detalle: {nota}")
    verif = getattr(obj, "verificacion", None)
    if verif is not None:
        checks.append(
            f"**Balance físico:** KCL máx. = ${numero_a_latex(getattr(verif, 'residuo_kcl_max', 0))}\\,\\text{{A}}$, "
            f"KVL máx. = ${numero_a_latex(getattr(verif, 'residuo_kvl_max', 0))}\\,\\text{{V}}$, "
            f"potencia = ${numero_a_latex(getattr(verif, 'balance_potencia', 0))}\\,\\text{{W}}$."
        )
    if checks:
        lineas.extend(["## Comprobación («¿Cómo sé que está bien?»)", ""])
        for chk in checks:
            lineas.append(f"- {chk}")
        lineas.append("")

    # 6. Hipótesis, límites y errores típicos
    hip = list(getattr(obj, "hipotesis", ()) or ())
    avisos = list(getattr(obj, "avisos", ()) or ())
    if hip or avisos:
        lineas.extend(["## Hipótesis y límites de validez", ""])
        for h in hip:
            lineas.append(f"- **Hipótesis:** {h}")
        for av in avisos:
            lineas.append(f"- **Aviso / límite:** {av}")
        lineas.append("")

    errores = _errores_tipicos_contexto(obj)
    lineas.extend(["## Errores típicos a evitar en examen", ""])
    for err in errores:
        lineas.append(f"- {err}")

    return "\n".join(lineas).strip()


def guia_estudiante_latex_doc(
    obj,
    *,
    titulo: str = "Guía de resolución paso a paso",
    enunciado: str | None = None,
) -> str:
    """Versión LaTeX compilable (``pdflatex``) de la hoja de estudio del estudiante."""
    cuerpo = obj.a_latex() if hasattr(obj, "a_latex") else resultado_a_latex_doc(obj)
    bloques: list[str] = []
    if enunciado:
        en_esc = enunciado.replace("_", r"\_").replace("%", r"\%")
        bloques.append(rf"\noindent\textbf{{Enunciado:}} {en_esc}\par\medskip")
    bloques.append(cuerpo)
    errores = _errores_tipicos_contexto(obj)
    if errores:
        bloques.append(r"\subsection*{Errores t\'ipicos a evitar}")
        bloques.append(r"\begin{itemize}")
        for err in errores:
            bloques.append(rf"  \item {err}")
        bloques.append(r"\end{itemize}")
    tit_esc = titulo.replace("_", r"\_")
    return "\n".join([
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[spanish]{babel}",
        r"\usepackage{amsmath,amssymb,booktabs}",
        r"\usepackage[margin=2.2cm]{geometry}",
        rf"\title{{{tit_esc}}}",
        r"\date{}",
        r"\begin{document}",
        r"\maketitle",
        "\n".join(bloques),
        r"\end{document}",
        "",
    ])
