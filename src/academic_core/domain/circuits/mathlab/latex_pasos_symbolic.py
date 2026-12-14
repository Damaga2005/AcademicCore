# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-A: LaTeX de los pasos del motor E0.1 (``symbolic.steps.Step``).

``domain/circuits/symbolic/`` no se puede editar (gate de arquitectura), así que
sus pasos solo traen texto. Este módulo traduce **las formas de texto conocidas**
de E0.1 a LaTeX, fuera de ``symbolic/``:

- ``d/dV[EXPR]``: se escribe como derivada; el paso queda como igualdad
  ``\\frac{d}{dV}(EXPR) = DESPUÉS``;
- plantillas fijas de las reglas («u'·v + u·v'», «(u'·v - u·v')/v^2»,
  «a^u·log(a)·u'», «f'(u)·u'»): una tabla escrita a mano (``_PLANTILLAS``);
- identificación «u = E, v = E» y «exterior: F; interior: u = E»;
- cualquier otra cosa se lee como expresión **con el parser de E0.1** y se
  convierte nodo a nodo a ``mvexpr`` **sin plegar nada** (:func:`_literal`):
  ``2*x^(2 - 1)`` se escribe ``2 x^{2 - 1}``, como lo escribió la regla, y no
  ``2 x^{1}``. ``mx.from_symbolic`` no sirve aquí porque pliega los exponentes.
  Si el parser de E0.1 no lo lee, se prueba con el de ``mvexpr`` (mismo valor,
  quizá plegado).

Lo que no encaja en ninguna forma devuelve ``""``: el paso queda **no migrado**
y se ve en texto. No se adivina.

Cobertura: escrito y probado para los pasos de **derivación** y de
**simplificación** (``tests/test_mathlab_latex_pasos_derivada.py``) y, desde la
tanda MathLab-B, de **integración** (``∫… dx``, linealidad, cambio de variable,
partes, Barrow; ``tests/test_mathlab_latex_pasos_integral.py``). Los pasos de
ecuaciones de E0.1 no están verificados.

Spec: MATH_LAB Fase 2 (MathLab-A), LaTeX de los pasos del motor E0.1 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: expr, lado, paso.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import latex_expr as L
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.symbolic import expr as sx

#: plantillas literales de ``symbolic/derive.py`` → LaTeX (``log`` = neperiano)
_PLANTILLAS = {
    "u'·v + u·v'": r"u' v + u v'",
    "(u'·v - u·v')/v^2": r"\frac{u' v - u v'}{v^{2}}",
    "a^u·log(a)·u'": r"a^{u} \ln\left(a\right) u'",
    "f'(u)·u'": r"f'\left(u\right) u'",
    # symbolic/integrate.py (tanda MathLab-B)
    "u·v - ∫v du": r"u v - \int v\,\mathrm{d}u",
}

_DERIVADA = re.compile(r"^d/d([A-Za-z][A-Za-z0-9_]*)\[(.*)\]$", re.S)
_EXTERIOR = re.compile(r"^exterior: (.*); interior: ([A-Za-z][A-Za-z0-9_]*) = (.*)$", re.S)
_ASIGNA = re.compile(r"^([A-Za-z][A-Za-z0-9_]*'?) = (.*)$", re.S)
#: separa «u = …, v = …» solo en las comas seguidas de «nombre =»
_SEPARA = re.compile(r", (?=[A-Za-z][A-Za-z0-9_]*'? = )")
#: «∫cuerpo dx» de ``integrate._integral``
_INTEGRAL = re.compile(r"^∫(.+) d([A-Za-z][A-Za-z0-9_]*)$", re.S)
#: un valor que termina en diferencial: «1/(2*sqrt(x)) dx»
_CON_DIFERENCIAL = re.compile(r"^(.+) d([A-Za-z][A-Za-z0-9_]*)$", re.S)
#: Barrow: «F(1)» y «F(1) - F(0)»
_F_DE = re.compile(r"^F\(([^()]*)\)$")
_F_RESTA = re.compile(r"^F\(([^()]*)\) - F\(([^()]*)\)$")
#: suma o resta de trozos donde alguno es una integral: «∫a dx + ∫b dx», «w - ∫v dx»
_ANTES_DE_INTEGRAL = re.compile(r" ([+-]) (?=∫)")


def _literal(e) -> mx.Expr:
    """Árbol de E0.1 → árbol de ``mvexpr`` nodo a nodo, sin plegar ni simplificar."""
    if isinstance(e, sx.Num):
        return mx.Num(e.value)
    if isinstance(e, sx.Sym):
        return mx.PI if e.name == mx.PI_SIMBOLICO else mx.Sym(e.name)
    if isinstance(e, sx.Neg):
        return mx.Neg(_literal(e.arg))
    if isinstance(e, sx.Fn):
        a = _literal(e.arg)
        if e.name == "log":            # en E0.1, log es el neperiano
            return mx.Call("ln", (a,))
        if e.name == "sqrt":
            return mx.Root(2, a)
        if e.name == "exp":
            return mx.Pow(mx.E, a)
        return mx.Call(e.name, (a,))
    if isinstance(e, sx.Pow):
        return mx.Pow(_literal(e.base), _literal(e.exponent))
    tipo = {sx.Add: mx.Add, sx.Sub: mx.Sub, sx.Mul: mx.Mul, sx.Div: mx.Div}[type(e)]
    return tipo(_literal(e.left), _literal(e.right))


def expr(texto: str) -> str:
    """LaTeX de una expresión escrita por E0.1, sin plegar; ``""`` si no se lee."""
    try:
        return L.latex(_literal(sx.parse(texto)))
    except Exception:  # noqa: BLE001 - se prueba con el parser de mvexpr
        return L.de_texto(texto)


def _nombre(n: str) -> str:
    if re.fullmatch(r"d[A-Za-z]", n):          # du, dv: diferenciales
        return rf"\mathrm{{d}}{n[1]}"
    prima = n.endswith("'")
    base = L.latex(mx.Sym(n.rstrip("'")))
    return base + ("'" if prima else "")


def _integral(t: str) -> str:
    m = _INTEGRAL.match(t)
    if not m:
        return ""
    cuerpo = expr(m.group(1))
    if not cuerpo:
        return ""
    try:
        return L.latex(mx.Integral(_literal(sx.parse(m.group(1))), m.group(2)))
    except Exception:  # noqa: BLE001 - el cuerpo se leyó con mvexpr: se escribe a mano
        return rf"\int {cuerpo}\,\mathrm{{d}}{_nombre(m.group(2))}"


def _valor(t: str) -> str:
    """El valor de una asignación, con su diferencial si lo lleva («… dx»)."""
    m = _CON_DIFERENCIAL.match(t)
    if m and not _INTEGRAL.match(t):
        v = expr(m.group(1))
        return rf"{v}\,\mathrm{{d}}{m.group(2)}" if v else ""
    return lado(t)


def _es_asignacion(t: str) -> bool:
    return bool(t) and all(_ASIGNA.match(p) for p in _SEPARA.split(t))


def lado(texto: str) -> str:
    """LaTeX de un «antes» o un «después» de E0.1, o ``""`` si no se reconoce."""
    t = (texto or "").strip()
    if not t:
        return ""
    if t in _PLANTILLAS:
        return _PLANTILLAS[t]
    m = _DERIVADA.match(t)
    if m:
        try:
            return L.latex(mx.Derivative(_literal(sx.parse(m.group(2))), m.group(1)))
        except Exception:  # noqa: BLE001 - se prueba con el parser de mvexpr
            try:
                return L.latex(mx.Derivative(mx.parse(m.group(2)), m.group(1)))
            except Exception:  # noqa: BLE001
                return ""
    m = _F_RESTA.match(t)
    if m:
        a, b = expr(m.group(1)), expr(m.group(2))
        return rf"F\left({a}\right) - F\left({b}\right)" if a and b else ""
    m = _F_DE.match(t)
    if m:
        a = expr(m.group(1))
        return rf"F\left({a}\right)" if a else ""
    if "∫" in t:
        return _con_integrales(t)
    m = _EXTERIOR.match(t)
    if m:
        f, v, g = lado(m.group(1)), m.group(2), expr(m.group(3))
        if not f or not g:
            return ""
        return rf"\text{{exterior: }} {f};\quad \text{{interior: }} {_nombre(v)} = {g}"
    partes = _SEPARA.split(t)
    if all(_ASIGNA.match(p) for p in partes):
        trozos = []
        for p in partes:
            n, e = _ASIGNA.match(p).groups()
            le = _valor(e)
            if not le:
                return ""
            trozos.append(f"{_nombre(n)} = {le}")
        return r",\quad ".join(trozos)
    if " ; " in t:      # «linealidad: sumar las primitivas»: F₁ ; F₂
        trozos = [expr(x) for x in t.split(" ; ")]
        return r";\quad ".join(trozos) if all(trozos) else ""
    if " · " in t:      # producto escrito a mano («ángulo medio»)
        trozos = [expr(x) for x in t.split(" · ")]
        return r" \cdot ".join(trozos) if all(trozos) else ""
    return expr(t)


def _con_integrales(t: str) -> str:
    """Texto con alguna «∫… dx»: una integral, k·∫…, o sumas y restas de trozos."""
    m = _INTEGRAL.match(t)
    if m and "∫" not in m.group(1) and not _ANTES_DE_INTEGRAL.search(t):
        return _integral(t)
    if "·∫" in t and not _ANTES_DE_INTEGRAL.search(t):
        k, resto = t.split("·∫", 1)
        lk, li = expr(k), _integral("∫" + resto)
        return f"{lk} {li}" if lk and li else ""
    trozos = _ANTES_DE_INTEGRAL.split(t)       # [a, signo, b, signo, c…]
    salida = []
    for i, trozo in enumerate(trozos):
        if i % 2:
            salida.append(f" {trozo} ")
            continue
        lt = _integral(trozo) if trozo.startswith("∫") else expr(trozo)
        if not lt:
            return ""
        salida.append(lt)
    return "".join(salida)


def paso(step) -> str:
    """LaTeX de un paso de E0.1 (o de cualquier objeto con ``rule``/``before``/``after``).

    - antes ``d/dV[…]`` → ``\\frac{d}{dV}(…) = después``;
    - «derivar la exterior» (antes ``f(u)``) → ``\\frac{d}{du} f(u) = después``;
    - identificación («u = …», «exterior: …») → ``antes : después``;
    - antes ``∫… dx`` o ``F(b)`` (Barrow) → ``antes = después``;
    - asignación → asignación (``u = g`` → ``du = g' dx``) → ``antes ⟹ después``;
    - plantilla de sustitución o simplificación → ``antes = después``;
    - en otro caso → ``antes ⟶ después``.
    """
    antes, despues = (step.before or "").strip(), (step.after or "").strip()
    regla = getattr(step, "rule", "") or ""
    if regla.startswith("derivar la exterior") and antes and not _DERIVADA.match(antes):
        antes = f"d/du[{antes}]"
    la, ld = lado(antes), lado(despues)
    if (antes and not la) or (despues and not ld):
        return ""
    if not la or not ld:
        return la or ld
    if _DERIVADA.match(antes) or antes in _PLANTILLAS or _F_DE.match(antes) \
            or _F_RESTA.match(antes) or (antes.startswith("∫") and not _es_asignacion(despues)):
        rel = L.IGUAL
    elif _es_asignacion(antes) and _es_asignacion(despues):
        rel = r"\;\Longrightarrow\;"
    elif _EXTERIOR.match(despues) or _es_asignacion(despues):
        rel = r"\;:\;\;"
    elif getattr(step, "operation", "") == "simplificación":
        rel = L.IGUAL
    else:
        rel = L.TRANSFORMA
    return f"{la}{rel}{ld}"
