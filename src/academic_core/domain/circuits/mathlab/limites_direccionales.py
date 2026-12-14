# SPDX-License-Identifier: MIT
"""Limites por caminos y derivada direccional, en el bloque escindido de ``varias.py``.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``limites_direccionales.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Direccionales, limites_direccionales, derivada_direccional.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.varias_base import (
    _a_frac,
    _a_num,
    _d,
    _error,
    _eval_exacta,
    _no,
    _num,
    _reemplaza,
    _subexpresiones,
)
from academic_core.errors import UnsupportedError, ValidationError


@dataclass(frozen=True)
class Direccionales:
    existe: bool | None  # False probado; None = indicio; True = probado (cota/composición)
    caminos: tuple[tuple[str, str], ...]
    prueba: str = ""

    def texto(self) -> str:
        if self.existe is True:
            return f"límite = {self.caminos[0][1]} (existe: {self.prueba})"
        if self.existe is False:
            vals = "; ".join(f"{c}: {v}" for c, v in self.caminos)
            return f"no existe: {vals}"
        if not self.caminos:
            return ("ningún camino decidido: no se concluye nada "
                    "(todas las sustituciones quedaron sin límite exacto)")
        comun = self.caminos[0][1]
        return (f"límite {comun} en todos los caminos probados "
                f"({len(self.caminos)}): indicio, no prueba de existencia; "
                "un camino no probado podría dar otro valor (§5.4)")


_CAMINOS = [("y = 0", "recta"), ("x = 0", "recta"),
            ("y = x", "recta"), ("y = -x", "recta"),
            ("y = 2*x", "recta"), ("y = x/2", "recta"),
            ("y = x^2", "parábola"), ("y = -x^2", "parábola"),
            ("x = y^2", "parábola"), ("x = -y^2", "parábola"),
            ("y = x^3", "cúbica"), ("x = y^3", "cúbica")]


def limites_direccionales(f: mx.Expr, vars: list[str], punto: dict,
                          trace: Trace | None = None) -> Direccionales:
    """Límite por rectas y parábolas con el motor 1V exacto."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    trace = trace if trace is not None else Trace()
    if len(vars) != 2:
        raise _no("caminos solo en dos variables")
    x, y = vars
    ux, uy = f"u_{x}", f"u_{y}"
    F = mx.substitute(mx.substitute(f, x, mx.Add(mx.Sym(ux), _a_num(punto[x]))),
                      y, mx.Add(mx.Sym(uy), _a_num(punto[y])))
    trace.metodo("mv.limites_caminos", "rectas y parábolas por el punto, con el motor 1V",
                 why="si dos caminos dan distinto valor, el límite no existe (probado); "
                     "si coinciden, es solo un indicio")
    resultados: list[tuple[str, str]] = []
    for nombre, _ in _CAMINOS:
        expr = _camino(F, ux, uy, nombre)
        var = ux if mx.depends(expr, ux) else uy
        try:
            r = LM.limite(expr, var, "0")
        except Exception as exc:  # noqa: BLE001 - camino no decidido: no cuenta
            trace.regla("mv.camino", f"{nombre}: no decidido ({str(exc)[:60]})")
            continue
        veredictos = [LM.comprobacion_numerica(expr, var, "0", s, r) for s in (1, -1)]
        detalle = "; ".join(d for _, d in veredictos)
        trace.regla("mv.camino", f"{nombre}: {r.texto()} ({detalle})")
        if not all(ok for ok, _ in veredictos) and r.expr is not None:
            trace.aviso("mv.camino_num", f"{nombre}: el segundo camino no confirma")
            continue
        resultados.append((nombre, r.texto()))
    valores: dict[str, list] = {}
    for c, v in resultados:
        valores.setdefault(v, []).append(c)
    if len(valores) > 1:
        return Direccionales(False, tuple(resultados))
    prueba = None
    if resultados:
        try:
            prueba = _prueba_existencia(F, ux, uy, resultados[0][1], trace)
        except Exception:  # noqa: BLE001 - sin prueba: queda como indicio
            prueba = None
    if prueba is not None:
        return Direccionales(True, tuple(resultados), prueba)
    return Direccionales(None, tuple(resultados))


def _prueba_existencia(F, ux, uy, valor_txt: str, trace) -> str | None:
    """Existencia del límite en (0, 0) de F(u_x, u_y) = L, probada:
    1) composición: F = g(w) con una sola subexpresión w(u) → 0, y lím g = L en 1V;
    2) acotación en polares: |F − L| ≤ h(r) con h(r) → 0 (|cos t|, |sen t| ≤ 1)."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    if valor_txt in ("+∞", "−∞", "no existe"):
        return None
    L = MI.leer(valor_txt)
    if mx.valor_real(L, {}) is None:
        return None
    # 1) composición
    for w in _subexpresiones(F, {ux, uy}):
        g = _reemplaza(F, w, mx.Sym("w__"))
        if mx.depends(g, ux) or mx.depends(g, uy):
            continue
        w0 = mx.valor_real(mx.substitute(mx.substitute(w, ux, mx.Num(0)), uy, mx.Num(0)), {})
        if w0 is None:
            continue
        w0q = Fraction(w0).limit_denominator(1000)
        if abs(float(w0q) - w0) > 1e-14:
            continue
        wc = MI.compilar(w, [ux, uy])
        lado = ""
        try:
            muestras = [wc([0.01 * math.cos(a / 7), 0.01 * math.sin(a / 7)]) - w0
                        for a in range(44)]
            if all(m_ >= 0 for m_ in muestras):
                lado = "+"
            elif all(m_ <= 0 for m_ in muestras):
                lado = "-"
        except Exception:  # noqa: BLE001
            pass
        r = LM.limite(g, "w__", str(w0q), lado)
        if r.expr is not None and abs((mx.valor_real(r.expr, {}) or 0) -
                                      mx.valor_real(L, {})) < 1e-12:
            wt = MI._limpio(w)
            texto = (f"f = g(w) con w = {mx.text(wt).replace('u_', '')} → {w0q}"
                     f"{'⁺' if lado == '+' else '⁻' if lado == '-' else ''}, y lím g(w) = "
                     f"{r.texto()} en "
                     "una variable (composición con una función continua que tiende a "
                     f"{w0q})")
            trace.verificacion("mv.limite_composicion", texto,
                               why="si w(x, y) → w₀ y g(w) → L cuando w → w₀ (w ≠ w₀ donde f "
                                   "está definida), entonces f → L")
            return texto
    # 2) polares
    texto = _cota_polar(mx.Sub(F, L), ux, uy, valor_txt, trace)
    if texto is not None:
        return texto
    # 3) L = 0 y f = P/Q con Q suma de términos ≥ 0: Q ≥ cᵢmᵢ y Q ≥ 2√(cᵢmᵢ·cⱼmⱼ)
    if mx.valor_real(L, {}) != 0:
        return None
    G = MI._racional(MI._limpio(F))
    if not isinstance(G, mx.Div):
        return None
    try:
        q = Pm.as_poly(G.right)
    except Exception:  # noqa: BLE001
        return None
    terminos = list(q.items())
    if len(terminos) < 2 or any(c <= 0 or any(e % 2 for _, e in m) for m, c in terminos):
        return None
    try:
        pn = Pm.as_poly(G.left)
    except Exception:  # noqa: BLE001
        return None
    variables = (ux, uy)

    def exps(m):
        return tuple(Pm.mono_exp(m, v) for v in variables)
    cand = []
    for i, (mi, ci) in enumerate(terminos):
        cand.append((exps(mi), mx.Num(ci), f"Q ≥ {mx.text(Pm.to_expr({mi: ci}))}"))
        for mj, cj in terminos[i + 1:]:
            ei, ej = exps(mi), exps(mj)
            medio = tuple((a + b) // 2 for a, b in zip(ei, ej))
            if any((a + b) % 2 for a, b in zip(ei, ej)):
                continue
            cand.append((medio, MI._limpio(mx.Mul(mx.Num(2), mx.Root(2, mx.Num(ci * cj)))),
                         f"Q ≥ 2√({mx.text(Pm.to_expr({mi: ci}))}·"
                         f"{mx.text(Pm.to_expr({mj: cj}))}) (media aritmética ≥ geométrica)"))
    for b, d, porque in cand:
        grados = []
        for m, c in pn.items():
            a = exps(m)
            if any(Pm.is_atom(n) or n not in variables for n, _ in m) or \
                    any(x < y for x, y in zip(a, b)):
                break
            grados.append(sum(a) - sum(b))
        else:
            if grados and min(grados) > 0:
                k = min(grados)
                def mono_txt(c, a):
                    fs = [] if abs(c) == 1 else [str(abs(c))]
                    for nom, e_ in zip(("x", "y"), (a[0] - b[0], a[1] - b[1])):
                        if e_:
                            fs.append(f"|{nom}|" + (f"^{e_}" if e_ > 1 else ""))
                    return "·".join(fs) or "1"
                cota = " + ".join(mono_txt(c, exps(m)) for m, c in pn.items())
                if mx.exact_value(d) != 1:
                    cota = f"({cota})/{mx.text(d)}"
                texto = (f"|f| ≤ {cota} porque {porque.replace('u_', '')}: "
                         f"cada término es O(r^{k}) con r = √(x² + y²) (|x|, |y| ≤ r) → 0")
                trace.verificacion("mv.limite_cota", texto,
                                   why="sándwich: una cota de |f| que tiende a 0")
                return texto
    return None


def _cota_polar(G, ux, uy, valor_txt, trace) -> str | None:
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    r_, t_ = mx.Sym("r__"), mx.Sym("t__")
    G = mx.substitute(mx.substitute(G, ux, mx.Mul(r_, mx.Call("cos", (t_,)))),
                      uy, mx.Mul(r_, mx.Call("sin", (t_,))))
    G = _r_positivo(MI._limpio(MI._pitagoras(_r_positivo(MI._limpio(G)))))
    G = MI._racional(G)
    num, den = (G.left, G.right) if isinstance(G, mx.Div) else (G, mx.Num(1))
    den = MI._limpio(MI._pitagoras(den))
    if mx.depends(den, "t__"):
        return None
    # numerador: polinomio en r, cos t, sen t → |num| ≤ Σ|c|·r^k
    while isinstance(num, mx.Call) and num.name == "abs":
        num = num.args[0]
    if isinstance(num, mx.Mul) and isinstance(num.left, mx.Call) and num.left.name == "abs":
        num = mx.Mul(num.left.args[0], num.right)
    try:
        p = Pm.as_poly(MI._limpio(num))
    except Exception:  # noqa: BLE001
        return None
    cota: mx.Expr = mx.Num(0)
    for m, c in p.items():
        k = 0
        for nombre, e in m:
            if nombre == "r__":
                k = e
            elif Pm.is_atom(nombre) and (Pm.es_llamada(nombre, "cos") or
                                         Pm.es_llamada(nombre, "sin")) and \
                    Pm.atom_text(nombre)[4:-1] == "t__":
                continue
            else:
                return None
        cota = mx.Add(cota, mx.Mul(mx.Num(abs(c)), mx.Pow(r_, mx.Num(k))))
    h = MI._limpio(mx.Div(cota, mx.Call("abs", (den,))))
    lr = LM.limite(h, "r__", "0", "+")
    if lr.expr is None or mx.exact_value(lr.expr) != 0:
        return None
    hs = mx.text(h).replace("r__", "r")
    texto = (f"en polares |f − {valor_txt}| ≤ {hs} → 0 cuando r → 0⁺, sin depender "
             "del ángulo (|cos θ|, |sen θ| ≤ 1)")
    trace.verificacion("mv.limite_polares", texto,
                       why="criterio del sándwich con una cota que solo depende de r")
    return texto


def _r_positivo(e):
    """r ≥ 0 en polares: √(c·r^(2k)) = r^k·√c y |r| = r."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    if isinstance(e, mx.Root) and e.degree == 2 or (
            isinstance(e, mx.Call) and e.name == "sqrt"):
        R = _r_positivo(e.radicand if isinstance(e, mx.Root) else e.args[0])
        R = MI._limpio(MI._pitagoras(R))
        try:
            p = Pm.as_poly(R)
        except Exception:  # noqa: BLE001
            p = None
        if p:
            k = min(Pm.mono_exp(m, "r__") for m in p)
            k -= k % 2
            if k:
                resto = Pm.to_expr({Pm.mono_div(m, (("r__", k),)): c for m, c in p.items()})
                return mx.Mul(mx.Pow(mx.Sym("r__"), mx.Num(k // 2)), mx.Root(2, resto))
        return mx.Root(2, R)
    if isinstance(e, mx.Call) and e.name == "abs" and e.args[0] == mx.Sym("r__"):
        return mx.Sym("r__")
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_r_positivo(e.left), _r_positivo(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_r_positivo(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_r_positivo(e.base), e.exponent)
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_r_positivo(a) for a in e.args))
    return e






def _camino(F: mx.Expr, ux: str, uy: str, nombre: str) -> mx.Expr:
    X, Y = mx.Sym(ux), mx.Sym(uy)
    if nombre == "y = 0":
        return mx.substitute(F, uy, mx.Num(Fraction(0)))
    if nombre == "x = 0":
        return mx.substitute(F, ux, mx.Num(Fraction(0)))
    rectas = {"y = x": Fraction(1), "y = -x": Fraction(-1), "y = 2*x": Fraction(2),
              "y = x/2": Fraction(1, 2)}
    if nombre in rectas:
        m = rectas[nombre]
        return mx.substitute(F, uy, mx.Mul(_num(m), X))
    if nombre == "y = x^2":
        return mx.substitute(F, uy, mx.Pow(X, mx.Num(Fraction(2))))
    if nombre == "y = -x^2":
        return mx.substitute(F, uy, mx.Neg(mx.Pow(X, mx.Num(Fraction(2)))))
    if nombre == "x = y^2":
        return mx.substitute(F, ux, mx.Pow(Y, mx.Num(Fraction(2))))
    if nombre == "x = -y^2":
        return mx.substitute(F, ux, mx.Neg(mx.Pow(Y, mx.Num(Fraction(2)))))
    if nombre == "y = x^3":
        return mx.substitute(F, uy, mx.Pow(X, mx.Num(Fraction(3))))
    if nombre == "x = y^3":
        return mx.substitute(F, ux, mx.Pow(Y, mx.Num(Fraction(3))))
    raise _error("BAD_INPUT", f"camino desconocido «{nombre}»")


# ---------------------------------------------------------------------------
# derivada direccional, jacobiana, cadena, implícita
# ---------------------------------------------------------------------------


def _direccion_racional(direccion: list, trace: Trace) -> list:
    """Una dirección dada con radicales (``1/sqrt(2)``) proporcional a un vector
    racional se reduce a ese vector: û no cambia y el resto del cálculo sigue
    siendo exacto en ℚ. Si las razones entre componentes no son racionales, se
    deja tal cual y el rechazo de siempre explica por qué."""
    try:
        return [_a_frac(d, "la dirección") for d in direccion]
    except ValidationError:
        pass
    comps = [d if isinstance(d, mx.Expr) else mx.parse(str(d)) for d in direccion]
    base = next((c for c in comps if mx.exact_value(c) != 0 and
                 (mx.valor_real(c, {}) or 0) != 0), None)
    if base is None:
        return list(direccion)
    signo = 1 if mx.valor_real(base, {}) > 0 else -1
    razones = []
    from academic_core.domain.circuits.mathlab import numeros_complejos as K

    for c in comps:
        # razón exacta con el plegado verificado de radicales (√8/2 → √2…)
        q = mx.exact_value(K._fuerte(mx.Div(c, base)))
        if q is None:
            return list(direccion)
        razones.append(Fraction(q) * signo)
    trace.regla("mv.direccion_racional",
                f"dirección {[mx.text(c) for c in comps]} ∝ {[str(r) for r in razones]}",
                why="misma dirección unitaria û; se trabaja con el vector racional")
    return razones


def derivada_direccional(f: mx.Expr, vars: list[str], punto: dict, direccion: list,
                          trace: Trace | None = None):
    """Direccional: ∇f·û si el punto es diferenciable; si no, la definición.

    El camino rápido ∇f·û (comprobado por diferencias finitas) queda intacto en
    los puntos diferenciables. Cuando una parcial no es exacta en el punto o
    las diferencias finitas discrepan, se calcula D_û f(p) = lím
    [f(p+t·û) − f(p)]/t con sustitución exacta. Si el motor de límites tampoco
    da un valor, se rechaza con ambos motivos (fail closed).
    """
    trace = trace if trace is not None else Trace()
    direccion = _direccion_racional(direccion, trace)
    try:
        return _derivada_direccional_grad(f, vars, punto, direccion, trace)
    except (UnsupportedError, ValidationError) as exc:
        if isinstance(exc, ValidationError) and str(exc).startswith("BAD_INPUT:"):
            raise
        if not vars:
            raise
        pesos = [_a_frac(d, "la dirección") for d in direccion]
        if len(pesos) != len(vars):
            raise _error("BAD_INPUT", "la dirección tiene que tener tantas componentes "
                                      f"como variables ({len(vars)})")
        n2 = sum(d * d for d in pesos)
        if n2 <= 0:
            raise _error("BAD_INPUT", "la dirección no puede ser el vector nulo")
        import math as _math

        num_ok = _math.isqrt(n2.numerator) ** 2 == n2.numerator
        den_ok = _math.isqrt(n2.denominator) ** 2 == n2.denominator
        if num_ok and den_ok:
            inv_norma: mx.Expr = _num(Fraction(1, Fraction(
                _math.isqrt(n2.numerator), _math.isqrt(n2.denominator))))
        else:
            inv_norma = mx.Div(mx.Num(Fraction(1)), mx.Root(2, _num(n2)))
        motivo = f"{type(exc).__name__}: {exc}"
        return _direccional_por_definicion(f, vars, punto, pesos, inv_norma, trace, motivo)


def _direccional_por_definicion(f: mx.Expr, vars: list[str], punto: dict,
                                pesos: list, inv_norma: mx.Expr, trace: Trace,
                                motivo: str):
    """D_û f = lím [f(p+t·û) − f(p)]/t con û = pesos/|pesos| y sustitución exacta."""
    from academic_core.domain.circuits.mathlab import contrato as C

    t = mx.Sym("t")
    fptu = f
    for v, d in zip(vars, pesos):
        u = mx.Mul(_num(Fraction(d)), inv_norma)
        argumento = mx.Add(_a_num(punto[v]), mx.Mul(t, u))
        fptu = mx.substitute(fptu, v, argumento)
    fp = _eval_exacta(f, {v: punto[v] for v in vars})
    # Si f(p) no es exacta (p. ej. 0/0), se usa su extensión continua: cuando
    # el límite de la definición existe, fija él el valor de f(p) que restar.
    numerador = mx.Sub(fptu, fp) if fp is not None else fptu
    expr_txt = mx.text(mx.Div(numerador, t))
    trace.regla("mv.direccional_definicion",
                "∇f·û no disponible: D_û f = lím [f(p+t·û) − f(p)]/t = "
                f"lím ({expr_txt})",
                why=f"el camino ∇f·û falló ({motivo}); se aplica la definición por límite")
    try:
        r = C.calcular(C.Peticion("limite", {"expr": expr_txt, "var": "t", "punto": "0"}))
    except (UnsupportedError, ValidationError) as exc:
        raise _no("ni ∇f·û ni la definición por límite dan la derivada direccional: "
                  f"{motivo}; el límite también falló: {exc}") from exc
    val = r.exacto
    if (not r.ok or val is None or (isinstance(val, str) and
            (val.startswith("no existe") or val in ("+∞", "−∞", "inf", "-inf")))):
        raise _no("ni ∇f·û ni la definición por límite dan la derivada direccional: "
                  f"{motivo}; el límite dio {val!r}")
    try:
        e = mx.parse(str(val)) if isinstance(val, str) else _a_num(val)
    except Exception as exc:  # noqa: BLE001 - un texto no numérico se rechaza, no se parsea
        raise _no("ni ∇f·û ni la definición por límite dan la derivada direccional: "
                  f"{motivo}; el límite dio {val!r} sin forma exacta: {exc}") from exc
    ev = mx.exact_value(e)
    out = Fraction(ev) if ev is not None else e
    trace.verificacion("mv.direccional_definicion", f"límite por definición = {mx.text(out)}",
                       after=str(val))
    return out


def _derivada_direccional_grad(f: mx.Expr, vars: list[str], punto: dict, direccion: list,
                               trace: Trace | None = None):
    """∇f(p)·û con û unitario exacto; comprobada por diferencias finitas."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    trace = trace if trace is not None else Trace()
    grad = [_d(f, v, trace) for v in vars]
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    pesos = [_a_frac(d, "la dirección") for d in direccion]
    if len(pesos) != len(vars):
        raise _error("BAD_INPUT", "la dirección tiene que tener tantas componentes "
                                  f"como variables ({len(vars)})")
    n2 = sum(d * d for d in pesos)
    if n2 <= 0:
        raise _error("BAD_INPUT", "la dirección no puede ser el vector nulo")
    import math as _math

    # componentes del unitario exactas: d_i/√n2, con √n2 exacta si es cuadrado
    num_ok = _math.isqrt(n2.numerator) ** 2 == n2.numerator
    den_ok = _math.isqrt(n2.denominator) ** 2 == n2.denominator
    if num_ok and den_ok:
        inv_norma: mx.Expr = _num(Fraction(1, Fraction(
            _math.isqrt(n2.numerator), _math.isqrt(n2.denominator))))
    else:
        inv_norma = mx.Div(mx.Num(Fraction(1)), mx.Root(2, _num(n2)))
    total: mx.Expr = mx.Num(Fraction(0))
    penv = {v: punto[v] for v in vars}
    for g, v, d in zip(grad, vars, pesos):
        gv = _eval_exacta(g, penv)
        if gv is None:
            raise _no(f"∂f/∂{v} no es exacta en el punto")
        total = mx.Add(total, mx.Mul(_num(Fraction(gv) * d), inv_norma))
    total = LM._limpio(total)
    trace.regla("mv.direccional", f"D_u f = ∇f·û = {mx.text(total)}",
                why="derivada direccional: producto escalar con el unitario")
    _verifica_direccional(f, vars, punto, pesos, total, trace)
    v = mx.exact_value(total)
    return Fraction(v) if v is not None else total


def _verifica_direccional(f, vars, punto, pesos, total, trace) -> None:
    n2 = math.sqrt(sum(float(d) ** 2 for d in pesos))
    u = [float(d) / n2 for d in pesos]
    p = {}
    for v in vars:
        w = mx.valor_real(_a_num(punto[v]), {})
        if w is None:
            trace.verificacion("mv.direccional_num", "punto no evaluable numéricamente")
            return
        p[v] = float(w)
    h = 1e-6
    try:
        a = mx.valor_real(f, {v: p[v] + h * u[i] for i, v in enumerate(vars)})
        b = mx.valor_real(f, {v: p[v] - h * u[i] for i, v in enumerate(vars)})
        e = mx.valor_real(total, {})
    except (OverflowError, ValueError, ZeroDivisionError):
        a = b = e = None
    if None in (a, b, e):
        trace.verificacion("mv.direccional_num", "no evaluable numéricamente")
        return
    d = (a - b) / (2 * h)
    if abs(d - e) > 1e-4 * max(1.0, abs(e)):
        raise _error("DISCREPANT", f"diferencias finitas {d:.6g} ≠ {e:.6g}")
    trace.verificacion("mv.direccional_num", f"diferencias centradas ≈ {d:.10g}")
