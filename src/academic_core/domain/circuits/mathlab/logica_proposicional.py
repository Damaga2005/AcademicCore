# SPDX-License-Identifier: MIT
"""Logica proposicional y cuantificadores, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: tabla_verdad, equivalencia, negar_cuantificador.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab.discreta_base import _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


class _Lex:
    def __init__(self, s: str):
        self.toks, i = [], 0
        while i < len(s):
            c = s[i]
            if c.isspace():
                i += 1
            elif c in "()":
                self.toks.append(c)
                i += 1
            elif s.startswith("->", i) or s.startswith("=>", i):
                self.toks.append("->")
                i += 2
            elif s.startswith("<->", i) or s.startswith("<=>", i):
                self.toks.append("<->")
                i += 3
            elif c in "¬~!":
                self.toks.append("no")
                i += 1
            elif c in "∧&":
                self.toks.append("y")
                i += 1
            elif c in "∨|":
                self.toks.append("o")
                i += 1
            elif c.isalpha() or c == "_":
                j = i
                while j < len(s) and (s[j].isalnum() or s[j] == "_"):
                    j += 1
                w = s[i:j].lower()
                self.toks.append({"and": "y", "or": "o", "not": "no"}.get(w, s[i:j]))
                i = j
            else:
                raise _error("BAD_INPUT", f"carácter «{c}» en la fórmula")
        self.pos = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def next(self):
        t = self.peek()
        self.pos += 1
        return t


def _parse_logica(s: str):
    """Fórmula → ('var', nombre) | ('no', f) | ('y'/'o'/'->'/'<->', a, b)."""
    lx = _Lex(s)

    def equiv():
        a = impl()
        while lx.peek() == "<->":
            lx.next()
            a = ("<->", a, impl())
        return a

    def impl():
        a = disy()
        while lx.peek() == "->":
            lx.next()
            a = ("->", a, impl())
        return a

    def disy():
        a = conj()
        while lx.peek() == "o":
            lx.next()
            a = ("o", a, conj())
        return a

    def conj():
        a = neg()
        while lx.peek() == "y":
            lx.next()
            a = ("y", a, neg())
        return a

    def neg():
        if lx.peek() == "no":
            lx.next()
            return ("no", neg())
        if lx.peek() == "(":
            lx.next()
            a = equiv()
            if lx.next() != ")":
                raise _error("BAD_INPUT", "falta «)»")
            return a
        t = lx.next()
        if not isinstance(t, str) or t in ("y", "o", "no", "->", "<->", ")", None):
            raise _error("BAD_INPUT", "se esperaba una variable")
        return ("var", t)

    r = equiv()
    if lx.peek() is not None:
        raise _error("BAD_INPUT", f"sobra «{lx.peek()}» en la fórmula")
    return r


def _vars_logica(f) -> list[str]:
    if f[0] == "var":
        return [f[1]]
    if f[0] == "no":
        return _vars_logica(f[1])
    out = []
    for g in f[1:]:
        for v in _vars_logica(g):
            if v not in out:
                out.append(v)
    return out


def _eval_logica(f, env: dict) -> bool:
    if f[0] == "var":
        return env[f[1]]
    if f[0] == "no":
        return not _eval_logica(f[1], env)
    a, b = _eval_logica(f[1], env), _eval_logica(f[2], env)
    if f[0] == "y":
        return a and b
    if f[0] == "o":
        return a or b
    if f[0] == "->":
        return (not a) or b
    return a == b  # <->


def tabla_verdad(formula: str, trace: Trace | None = None) -> dict:
    """Tabla completa de 2ⁿ valoraciones (hasta 4 variables, si no leyes)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.logica_tabla", "enumerar las 2ⁿ valoraciones",
                 why="con ≤ 4 variables la tabla es el método directo y "
                     "exhaustivo (§4.8)")
    f = _parse_logica(formula)
    vs = _vars_logica(f)
    if len(vs) > 8:
        raise _no("más de 8 variables (256 filas): por leyes, no por tabla (se dice)")
    filas = []
    for k in range(2 ** len(vs)):
        env = {v: bool((k >> i) & 1) for i, v in enumerate(vs)}
        filas.append((env, _eval_logica(f, env)))
    trace.verificacion("sen.logica_exhaustiva",
                       f"{len(filas)} valoraciones: "
                       f"{'tautología' if all(v for _, v in filas) else 'contingencia' if any(v for _, v in filas) else 'contradicción'}")
    return {"vars": vs, "filas": filas}


def equivalencia(f_texto: str, g_texto: str, trace: Trace | None = None) -> dict:
    """¿Son equivalentes? Tablas frente a frente + leyes nombradas."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.logica_equiv", "misma tabla + ley que la explica",
                 why="coincidir en las 2ⁿ filas ES la equivalencia; la ley "
                     "nombrada (De Morgan, contrarrecíproco, definición de ⇒) "
                     "dice por qué")
    f, g = _parse_logica(f_texto), _parse_logica(g_texto)
    vs = sorted(set(_vars_logica(f)) | set(_vars_logica(g)))
    if len(vs) > 12:
        raise _no("más de 12 variables: por leyes")
    contra = None
    for k in range(2 ** len(vs)):
        env = {v: bool((k >> i) & 1) for i, v in enumerate(vs)}
        if _eval_logica(f, env) != _eval_logica(g, env):
            contra = env
            break
    ok = contra is None
    trace.verificacion("sen.logica_tablas",
                       f"las {2 ** len(vs)} valoraciones coinciden" if ok else
                       "difieren en " + ", ".join(f"{v} = {'V' if x else 'F'}"
                                                  for v, x in contra.items()))
    return {"equivalentes": ok, "contraejemplo": contra}


def negar_cuantificador(cuant: str, var: str, matriz: str,
                        trace: Trace | None = None) -> dict:
    """¬∀x·P ≡ ∃x·¬P (y dual): negación símbolo a símbolo."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.logica_cuant", "¬∀ es ∃¬ y ¬∃ es ∀¬, símbolo a símbolo",
                 why="dualidad de cuantificadores: la negación cruza el "
                     "cuantificador cambiándolo (§4.8)")
    if cuant not in ("forall", "exists"):
        raise _error("BAD_INPUT", "cuantificador forall o exists")
    dual = "exists" if cuant == "forall" else "forall"
    simbolo = "∃" if dual == "exists" else "∀"
    out = f"{simbolo}{var} ¬({matriz})"
    trace.hipotesis("sen.logica_dominio", "dominio del cuantificador explícito",
                    "cumple (lo da la entrada)")
    trace.verificacion("sen.logica_dual", out)
    return {"negacion": out}
