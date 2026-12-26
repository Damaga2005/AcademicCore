# SPDX-License-Identifier: MIT
"""M-06 (capítulos 0 y 1 de Càlcul Vectorial): ℝⁿ como espacio vectorial y como
espacio topológico, exacto donde se puede y diciendo «no decidido» donde no.

- ``vectores``: producto escalar, normas, distancia, ortogonalidad, ángulo (no
  definido si algún vector es nulo: se dice, no se devuelve NaN) y las
  desigualdades de Cauchy–Schwarz y triangular comprobadas en aritmética exacta,
  con su caso de igualdad (vectores paralelos).
- ``aplicacion_lineal``: f(x) = A·x de ℝⁿ en ℝᵐ; inyectiva ⇔ rango = n,
  exhaustiva ⇔ rango = m, biyectiva ⇔ ambas (y entonces m = n). Núcleo e imagen.
- ``punto_conjunto``: un conjunto dado por desigualdades gᵢ(x) ◁ 0 y un punto:
  interior, frontera, exterior o «no decidido» (cuando gᵢ(p) = 0 y ∇gᵢ(p) = 0
  el primer orden no decide: x² + y² ≤ 0 es un punto aislado).
- ``conjunto``: abierto / cerrado / acotado / compacto (Heine–Borel), con la
  razón de cada veredicto. Acotado se PRUEBA con una ligadura coerciva (forma
  cuadrática definida positiva) y no acotado con una dirección en la que todas
  las ligaduras polinómicas se cumplen para t grande (signo del coeficiente
  principal de gᵢ(t·d)); si no, «no decidido».
- ``sucesion``: límite de una sucesión de ℝⁿ componente a componente. Si
  lím_{x→∞} f(x) existe, la sucesión f(n) tiene ese límite; si dos
  subsucesiones (pares e impares) tienen límites distintos, NO converge. Que el
  límite continuo no exista no prueba nada sobre la sucesión (sen(πn) = 0), y
  así se dice.

Spec: MATH_LAB M-06 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Vectores, vectores, AplicacionLineal, aplicacion_lineal, Ligadura, Posicion, punto_conjunto, Clasificacion, Preimagen, conjunto, preimagen, Sucesion, sucesion.
"""

from __future__ import annotations

import re
import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import acotacion_de_conjuntos
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

MAX_DIM = 12
TOL = 1e-12


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _expr(x) -> expresiones_ast.Expr:
    if isinstance(x, expresiones_ast.Expr):
        return x
    if isinstance(x, bool):
        raise _error("BAD_INPUT", "un booleano no es un número")
    if isinstance(x, (int, Fraction)):
        q = Fraction(x)
        return expresiones_ast.Num(q) if q >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-q))
    if isinstance(x, float):
        if not math.isfinite(x):
            raise _error("BAD_INPUT", "componente no finita")
        return _expr(Fraction(x).limit_denominator(10 ** 12))
    try:
        return mvexpr_parser.parse(str(x))
    except ValidationError as exc:
        raise _error("BAD_INPUT", f"«{x}» no se entiende: {exc}") from None


def _q(x) -> Fraction:
    """Componente racional exacta (los vectores de este módulo son de ℚⁿ)."""
    e = _expr(x)
    if mvexpr_walk.variables(e):
        raise _error("BAD_INPUT", f"«{mvexpr_presentacion.text(e)}» tiene variables: se esperan números")
    v = mvexpr_valor_exacto.exact_value(e)
    if v is None:
        raise _no(f"«{mvexpr_presentacion.text(e)}» no es racional: este cálculo trabaja en ℚⁿ (exacto)")
    return Fraction(v)


def _vector(u, nombre: str) -> list[Fraction]:
    if not isinstance(u, (list, tuple)) or not u:
        raise _error("BAD_INPUT", f"{nombre} tiene que ser una lista de componentes")
    if len(u) > MAX_DIM:
        raise _error("EXPRESSION_LIMIT", f"dimensión mayor que {MAX_DIM}")
    return [_q(c) for c in u]


def _raiz(q: Fraction) -> expresiones_ast.Expr:
    """√q exacta y simplificada (q ≥ 0 racional): √(a²·b/c²) = (a/c)·√b."""
    if q < 0:
        raise _error("INTERNAL", "raíz de un negativo")
    if q == 0:
        return expresiones_ast.Num(Fraction(0))
    num, den = q.numerator, q.denominator
    # √(n/d) = √(n·d)/d
    m = num * den
    a, b = 1, m
    k = 2
    while k * k <= b:
        while b % (k * k) == 0:
            a *= k
            b //= k * k
        k += 1
    coef = Fraction(a, den)
    if b == 1:
        return expresiones_ast.Num(coef)
    raiz = expresiones_ast.Root(2, expresiones_ast.Num(Fraction(b)))
    return raiz if coef == 1 else expresiones_ast.Mul(expresiones_ast.Num(coef), raiz)


def _texto(q: Fraction) -> str:
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"


def _txt_vec(u: list[Fraction]) -> str:
    return "(" + ", ".join(_texto(c) for c in u) + ")"


# ---------------------------------------------------------------------------
# vectores
# ---------------------------------------------------------------------------

#: cos θ exacto → θ exacto (los ángulos notables)
_ANGULOS = {Fraction(1): "0", Fraction(-1): "pi", Fraction(0): "pi/2",
            Fraction(1, 2): "pi/3", Fraction(-1, 2): "2*pi/3"}
#: cos² θ notables con cos irracional: (cos², signo) → θ
_ANGULOS_CUADRADO = {(Fraction(1, 2), 1): "pi/4", (Fraction(1, 2), -1): "3*pi/4",
                     (Fraction(3, 4), 1): "pi/6", (Fraction(3, 4), -1): "5*pi/6"}


@dataclass(frozen=True)
class Vectores:
    u: tuple[Fraction, ...]
    v: tuple[Fraction, ...]
    escalar: Fraction
    norma_u: expresiones_ast.Expr
    norma_v: expresiones_ast.Expr
    distancia: expresiones_ast.Expr
    ortogonales: bool
    angulo: expresiones_ast.Expr | None          # None: no definido (algún vector nulo)
    cauchy_schwarz: str
    triangular: str

    def texto(self) -> str:
        ang = ("no definido (vector nulo)" if self.angulo is None
               else mvexpr_presentacion.text(self.angulo))
        return (f"u·v = {_texto(self.escalar)}; |u| = {mvexpr_presentacion.text(self.norma_u)}; "
                f"|v| = {mvexpr_presentacion.text(self.norma_v)}; d(u, v) = {mvexpr_presentacion.text(self.distancia)}; "
                f"ángulo = {ang}; {'ortogonales' if self.ortogonales else 'no ortogonales'}; "
                f"{self.cauchy_schwarz}; {self.triangular}")


def vectores(u, v, trace: Trace | None = None) -> Vectores:
    trace = trace if trace is not None else Trace()
    U, W = _vector(u, "u"), _vector(v, "v")
    if len(U) != len(W):
        raise _error("DIMENSION_MISMATCH", f"u ∈ ℝ{len(U)} y v ∈ ℝ{len(W)}: dimensiones "
                     "distintas, no hay producto escalar")
    n = len(U)
    trace.metodo("rn.vectores", f"operaciones en ℝ{n} con aritmética racional exacta",
                 why="producto escalar euclídeo u·v = Σ uᵢvᵢ y norma |u| = √(u·u)")
    esc = sum((a * b for a, b in zip(U, W)), Fraction(0))
    nu2 = sum((a * a for a in U), Fraction(0))
    nv2 = sum((b * b for b in W), Fraction(0))
    d2 = sum(((a - b) ** 2 for a, b in zip(U, W)), Fraction(0))
    trace.regla("rn.escalar", f"u·v = {_texto(esc)}", why="Σ uᵢ·vᵢ")
    trace.regla("rn.norma", f"|u|² = {_texto(nu2)}, |v|² = {_texto(nv2)}",
                why="|u| = √(u·u) ≥ 0 y |u| = 0 ⇔ u = 0")
    ortog = esc == 0
    trace.regla("rn.ortogonal", "u ⊥ v" if ortog else "u y v no son ortogonales",
                why="ortogonales ⇔ u·v = 0 (el vector nulo es ortogonal a todos)")
    if nu2 == 0 or nv2 == 0:
        angulo = None
        trace.regla("rn.angulo", "ángulo no definido: "
                    + ("u" if nu2 == 0 else "v") + " es el vector nulo",
                    why="cos θ = u·v/(|u||v|) divide por |u||v| = 0")
    else:
        c2 = esc * esc / (nu2 * nv2)          # cos² θ, exacto
        signo = 1 if esc > 0 else -1 if esc < 0 else 0
        angulo = None
        if signo == 0:
            angulo = mvexpr_parser.parse("pi/2")
        elif c2 == 1:
            angulo = mvexpr_parser.parse("0" if signo > 0 else "pi")
        elif c2 == Fraction(1, 4):
            angulo = mvexpr_parser.parse("pi/3" if signo > 0 else "2*pi/3")
        elif (c2, signo) in _ANGULOS_CUADRADO:
            angulo = mvexpr_parser.parse(_ANGULOS_CUADRADO[(c2, signo)])
        else:
            cos = expresiones_ast.Div(expresiones_ast.Num(abs(esc)), expresiones_ast.Mul(_raiz(nu2), _raiz(nv2)))
            angulo = expresiones_ast.Call("acos", (cos if signo > 0 else expresiones_ast.Neg(cos),))
        trace.regla("rn.angulo", f"cos θ = u·v/(|u||v|), cos²θ = {_texto(c2)}: θ = "
                    f"{mvexpr_presentacion.text(angulo)}", why="θ ∈ [0, π]; Cauchy–Schwarz garantiza "
                    "|cos θ| ≤ 1, así que acos está definido")
    # Cauchy–Schwarz: (u·v)² ≤ |u|²|v|², exacto
    if esc * esc > nu2 * nv2:
        raise _error("INTERNAL", "Cauchy–Schwarz violada: error de aritmética")
    paralelos = esc * esc == nu2 * nv2
    cs = ("|u·v| = |u||v| (igualdad: u y v paralelos)" if paralelos
          else "|u·v| < |u||v| (Cauchy–Schwarz estricta: no paralelos)")
    trace.verificacion("rn.cauchy_schwarz", f"(u·v)² = {_texto(esc * esc)} ≤ |u|²|v|² = "
                       f"{_texto(nu2 * nv2)}", why="comprobado en ℚ, sin redondeo")
    # triangular: |u+v|² = |u|² + |v|² + 2u·v ≤ (|u|+|v|)²  ⇔  u·v ≤ |u||v|
    igual_tri = esc >= 0 and paralelos
    tri = ("|u + v| = |u| + |v| (igualdad: misma dirección y sentido o algún nulo)"
           if igual_tri else "|u + v| < |u| + |v|")
    trace.verificacion("rn.triangular", "|u+v|² = |u|² + |v|² + 2u·v ≤ (|u| + |v|)² ⇔ u·v ≤ "
                       "|u||v|, consecuencia de Cauchy–Schwarz",
                       why="igualdad solo si u = λv con λ ≥ 0 (o algún vector nulo)")
    return Vectores(tuple(U), tuple(W), esc, _raiz(nu2), _raiz(nv2), _raiz(d2), ortog,
                    angulo, cs, tri)


# ---------------------------------------------------------------------------
# aplicaciones lineales (capítulo 0: inyectiva, exhaustiva, biyectiva)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AplicacionLineal:
    m: int
    n: int
    rango: int
    inyectiva: bool
    exhaustiva: bool
    nucleo: tuple[tuple[Fraction, ...], ...]

    @property
    def biyectiva(self) -> bool:
        return self.inyectiva and self.exhaustiva

    def texto(self) -> str:
        nuc = ("{0}" if not self.nucleo else
               "⟨" + ", ".join(_txt_vec(list(v)) for v in self.nucleo) + "⟩")
        return (f"f: ℝ{_sup(self.n)} → ℝ{_sup(self.m)}, rango {self.rango}; "
                f"{'inyectiva' if self.inyectiva else 'no inyectiva'}, "
                f"{'exhaustiva' if self.exhaustiva else 'no exhaustiva'}, "
                f"{'biyectiva' if self.biyectiva else 'no biyectiva'}; "
                f"Ker f = {nuc}; dim Im f = {self.rango}")


def _sup(n: int) -> str:
    return "".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(d)] for d in str(n))


def aplicacion_lineal(A, trace: Trace | None = None) -> AplicacionLineal:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    K = L.cuerpo("Q")
    M = L.matriz(A, K)
    m, n = len(M), len(M[0])
    r = L.rango(M, K, trace)
    base = L.nucleo(M, K, Trace())
    trace.metodo("rn.lineal", "rango por eliminación gaussiana exacta",
                 why="f(x) = A·x: Im f = espacio de columnas (dim = rango) y "
                     "dim Ker f = n − rango (teorema del rango)")
    iny, exh = r == n, r == m
    trace.regla("rn.inyectiva", f"rango {r} {'=' if iny else '<'} n = {n}: "
                + ("inyectiva" if iny else "no inyectiva (Ker f ≠ {0})"),
                why="lineal: inyectiva ⇔ Ker f = {0} ⇔ rango = n")
    trace.regla("rn.exhaustiva", f"rango {r} {'=' if exh else '<'} m = {m}: "
                + ("exhaustiva" if exh else "no exhaustiva"),
                why="exhaustiva ⇔ Im f = ℝᵐ ⇔ rango = m")
    if len(base) != n - r:
        raise _error("INTERNAL", "el teorema del rango no se cumple")
    trace.verificacion("rn.teorema_rango", f"dim Ker f + dim Im f = {len(base)} + {r} = {n}")
    for v in base:
        Av = [sum((Fraction(a) * Fraction(x) for a, x in zip(fila, v)), Fraction(0))
              for fila in M]
        if any(Av):
            raise _error("INTERNAL", "un vector del núcleo no se anula")
    return AplicacionLineal(m, n, r, iny, exh,
                            tuple(tuple(Fraction(x) for x in v) for v in base))


# ---------------------------------------------------------------------------
# conjuntos definidos por desigualdades
# ---------------------------------------------------------------------------

_OPS = ("<=", ">=", "≤", "≥", "<", ">", "==", "=")


@dataclass(frozen=True)
class Ligadura:
    g: expresiones_ast.Expr          # forma normalizada: g ◁ 0 con ◁ ∈ {<, ≤, =}
    op: str             # «<», «<=» o «=»
    texto: str


def _ligadura(texto: str) -> Ligadura:
    t = str(texto).replace("≤", "<=").replace("≥", ">=")
    for op in ("<=", ">=", "==", "<", ">", "="):
        if op in t:
            izq, _, der = t.partition(op)
            if any(o in der for o in ("<", ">", "=")):
                raise _no(f"«{texto}»: desigualdades encadenadas; escríbelas por separado")
            a, b = _expr(izq), _expr(der)
            if op in (">", ">="):
                g, opn = expresiones_ast.Sub(b, a), "<" if op == ">" else "<="
            else:
                g, opn = expresiones_ast.Sub(a, b), "=" if op in ("=", "==") else op
            return Ligadura(g, opn, str(texto))
    raise _error("BAD_INPUT", f"«{texto}» no es una desigualdad (<, ≤, >, ≥, =)")


def _ligaduras(conjunto) -> list[Ligadura]:
    if isinstance(conjunto, str):
        conjunto = [conjunto]
    if not isinstance(conjunto, (list, tuple)) or not conjunto:
        raise _error("BAD_INPUT", "el conjunto es una lista de desigualdades")
    sueltas: list[str] = []
    for c in conjunto:                                      # 0 < x ≤ 1 son dos: 0 < x y x ≤ 1
        t = str(c).replace("≤", "<=").replace("≥", ">=").replace("==", "=")
        trozos = re.split(r"(<=|>=|<|>|=)", t)
        sueltas.extend([str(c)] if len(trozos) <= 3 or not all(x.strip() for x in trozos) else ["".join(trozos[i:i + 3]) for i in range(0, len(trozos) - 2, 2)])
    return [_ligadura(c) for c in sueltas]


def _continua_en_todo(g: expresiones_ast.Expr) -> bool:
    """g sin denominadores, logaritmos ni raíces pares: continua en todo ℝⁿ."""
    from academic_core.domain.circuits.mathlab import estudio_base

    return not any(mvexpr_walk.variables(h) for h, _ in estudio_base._fronteras_con_tipo(g))


def _valor(g: expresiones_ast.Expr, punto: dict[str, Fraction]):
    e = g
    for k, v in punto.items():
        e = mvexpr_walk.substitute(e, k, _expr(v))
    q = mvexpr_valor_exacto.exact_value(e)
    if q is not None:
        return Fraction(q)
    r = mvexpr_evaluacion_especiales.valor_real(e, {})
    return None if r is None else float(r)


def _d(g: expresiones_ast.Expr, v: str) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(DM.differentiate(g, v))


def _grad(g: expresiones_ast.Expr, vars: list[str]) -> list[expresiones_ast.Expr]:
    return [_d(g, v) for v in vars]


def _cero(x) -> bool:
    return x == 0 if isinstance(x, Fraction) else abs(x) <= TOL


@dataclass(frozen=True)
class Posicion:
    clase: str                      # interior, frontera, exterior, no decidido
    pertenece: bool | None
    razon: str
    acumulacion: bool | None = None

    def texto(self) -> str:
        per = ("∈ A" if self.pertenece else "∉ A" if self.pertenece is False
               else "pertenencia no decidida")
        acu = ("" if self.acumulacion is None else
               "; punto de acumulación de A" if self.acumulacion else
               "; punto aislado de A" if self.pertenece else
               "; no es punto de acumulación de A")
        return f"punto {self.clase} ({per}{acu}): {self.razon}"


def punto_conjunto(conjunto, punto: dict, vars: list[str] | None = None,
                   trace: Trace | None = None) -> Posicion:
    """Interior / frontera / exterior de A = {x : gᵢ(x) ◁ 0} en p, por continuidad
    (estricta ⇒ un entorno entero cumple) y por primer orden (gᵢ(p) = 0 con
    ∇gᵢ(p) ≠ 0 ⇒ hay puntos con gᵢ > 0 y con gᵢ < 0 tan cerca como se quiera)."""
    trace = trace if trace is not None else Trace()
    ls = _ligaduras(conjunto)
    vars = list(vars) if vars else sorted({v for l in ls for v in mvexpr_walk.variables(l.g)})
    if not isinstance(punto, dict) or any(v not in punto for v in vars):
        raise _error("BAD_INPUT", f"el punto necesita valores para {', '.join(vars)}")
    p = {v: _q(punto[v]) for v in vars}
    trace.metodo("rn.punto_conjunto", "signo de cada gᵢ(p) y, si se anula, su gradiente",
                 why="g continua: g(p) < 0 ⇒ g < 0 en un entorno de p; g(p) = 0 con "
                     "∇g(p) ≠ 0 ⇒ g toma los dos signos en todo entorno de p")
    for l in ls:
        if not _continua_en_todo(l.g):
            vg = _valor(l.g, p)
            if vg is None:
                raise _error("DOMAIN", f"{l.texto}: no está definida en el punto")
            trace.aviso("rn.continuidad", f"{l.texto}: la función no es continua en todo "
                        "ℝⁿ; el razonamiento vale si lo es en un entorno del punto")
    valores = []
    for l in ls:
        v = _valor(l.g, p)
        if v is None:
            raise _error("DOMAIN", f"{l.texto} no está definida en el punto")
        valores.append(v)
        trace.regla("rn.signo", f"{l.texto}: g(p) = {v if isinstance(v, float) else _texto(v)}")
    # exterior: alguna ligadura violada estrictamente (por continuidad, en un entorno)
    for l, v in zip(ls, valores):
        if (l.op in ("<", "<=") and not _cero(v) and v > 0) or (l.op == "=" and not _cero(v)):
            return Posicion("exterior", False, f"{l.texto} falla estrictamente en p y, por "
                            "continuidad, en todo un entorno: p no es adherente", False)
    activas = [(l, v) for l, v in zip(ls, valores) if _cero(v)]
    pertenece = all(l.op != "<" for l, _ in activas)
    if not activas:
        return Posicion("interior", True, "todas las desigualdades son estrictas en p: "
                        "se cumplen en un entorno (continuidad)", True)
    # alguna activa: p no es interior si alguna activa tiene gradiente no nulo
    regular = {}
    for l, _ in activas:
        grad = [_valor(d, p) for d in _grad(l.g, vars)]
        if any(gi is None for gi in grad):
            return Posicion("no decidido", pertenece, f"{l.texto}: el gradiente no está "
                            "definido en p")
        regular[l.texto] = any(not _cero(gi) for gi in grad)
    if not any(regular.values()):
        return Posicion("no decidido", pertenece, "las desigualdades activas tienen ∇g(p) = 0: "
                        "el primer orden no decide (x² + y² ≤ 0 es un punto aislado, "
                        "−x² − y² ≤ 0 es todo el plano)")
    activa = next(l for l, _ in activas if regular[l.texto])
    if pertenece:
        unica = len(activas) == 1 and activa.op != "="
        return Posicion("frontera", True, f"p ∈ A y {activa.texto} se anula en p con "
                        "∇g(p) ≠ 0: en todo entorno hay puntos fuera de A", True if unica else None)
    if len(activas) == 1:
        return Posicion("frontera", False, f"{activa.texto} se anula en p con ∇g(p) ≠ 0 y las "
                        "demás se cumplen estrictamente: en todo entorno hay puntos de A y "
                        "puntos fuera, pero p ∉ A (desigualdad estricta)", True)
    return Posicion("no decidido", False, "p ∉ A con varias desigualdades activas: sin "
                    "más información no se sabe si p es adherente ({y < −x²} ∩ {y > x²} es "
                    "vacío y su «esquina» no es frontera)")


@dataclass(frozen=True)
class Clasificacion:
    abierto: bool | None
    cerrado: bool | None
    acotado: bool | None
    razones: tuple[str, ...] = field(default_factory=tuple)
    vacio: bool = False

    @property
    def compacto(self) -> bool | None:
        if self.cerrado is False or self.acotado is False:
            return False
        if self.cerrado and self.acotado:
            return True
        return None

    def texto(self) -> str:
        def s(x, si, no):
            return si if x else no if x is False else f"{si}: no decidido"
        return ("conjunto vacío; " if self.vacio else "") + (f"{s(self.abierto, 'abierto', 'no abierto')}; "
                f"{s(self.cerrado, 'cerrado', 'no cerrado')}; "
                f"{s(self.acotado, 'acotado', 'no acotado')}; "
                f"{s(self.compacto, 'compacto', 'no compacto')}")


@dataclass(frozen=True)
class Preimagen:
    abierto: bool | None
    cerrado: bool | None
    f_continua: bool
    intervalo_tipo: str
    razon: str
    teorema: str = "Proposició 2.15 / 2.16 (Pau Martín)"

    def texto(self) -> str:
        s_a = "abierto" if self.abierto else "no abierto" if self.abierto is False else "abierto: no decidido"
        s_c = "cerrado" if self.cerrado else "no cerrado" if self.cerrado is False else "cerrado: no decidido"
        return f"{s_a}; {s_c}. {self.razon}"


def _hessiana_constante(g: expresiones_ast.Expr, vars: list[str]):
    H = []
    for a in vars:
        fila = []
        for b in vars:
            h = _d(_d(g, a), b)
            q = mvexpr_valor_exacto.exact_value(h) if not mvexpr_walk.variables(h) else None
            if q is None:
                return None
            fila.append(Fraction(q))
        H.append(fila)
    return H


def _definida_positiva(H) -> bool:
    """Sylvester exacto: todos los menores principales > 0."""
    n = len(H)
    for k in range(1, n + 1):
        M = [list(fila[:k]) for fila in H[:k]]
        det = Fraction(1)
        for i in range(k):
            piv = next((r for r in range(i, k) if M[r][i] != 0), None)
            if piv is None:
                return False
            if piv != i:
                M[i], M[piv] = M[piv], M[i]
                det = -det
            det *= M[i][i]
            for r in range(i + 1, k):
                f = M[r][i] / M[i][i]
                for c in range(i, k):
                    M[r][c] -= f * M[i][c]
        if det <= 0:
            return False
    return True


def _coef_rayo(g: expresiones_ast.Expr, vars: list[str], d: tuple[int, ...]):
    """Coeficientes (ascendentes) de g(t·d) como polinomio en t, o None."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    e = g
    for v, c in zip(vars, d):
        e = mvexpr_walk.substitute(e, v, expresiones_ast.Mul(_expr(c), expresiones_ast.Sym("t__")))
    try:
        coefs = RZ._polinomio_de(e, "t__")
    except Exception:  # noqa: BLE001 — no polinómico: no se decide por este camino
        return None
    if coefs is None:
        return None
    try:
        return [Fraction(c) for c in RZ._recorta(coefs)]
    except (TypeError, ValueError):
        return None


def _eventualmente(coefs: list[Fraction], op: str) -> bool:
    """¿g(t·d) ◁ 0 para todo t suficientemente grande?"""
    while coefs and coefs[-1] == 0:
        coefs = coefs[:-1]
    if not coefs:
        return op in ("<=", "=")           # g ≡ 0 en el rayo
    if op == "=":
        return False
    if len(coefs) == 1:
        c = coefs[0]
        return c < 0 or (c == 0 and op == "<=")
    return coefs[-1] < 0


def _direcciones(n: int) -> list[tuple[int, ...]]:
    import itertools

    out = []
    for d in itertools.product((-1, 0, 1), repeat=n):
        if any(d):
            out.append(d)
    return out


def conjunto(conjunto, vars: list[str] | None = None,
             trace: Trace | None = None) -> Clasificacion:
    trace = trace if trace is not None else Trace()
    ls = _ligaduras(conjunto)
    vars = list(vars) if vars else sorted({v for l in ls for v in mvexpr_walk.variables(l.g)})
    if not vars or len(vars) > 4:
        raise _error("BAD_INPUT", "entre 1 y 4 variables")
    razones: list[str] = []
    continuas = all(_continua_en_todo(l.g) for l in ls)
    trace.metodo("rn.conjunto", "preimágenes de abiertos/cerrados por funciones continuas, "
                 "Heine–Borel para la compacidad",
                 why="{g < 0} es abierto y {g ≤ 0}, {g = 0} son cerrados si g es continua en "
                     "todo ℝⁿ; intersecciones finitas conservan ambas propiedades")
    if not continuas:
        abierto = cerrado = None
        razones.append("alguna gᵢ no es continua en todo ℝⁿ (denominadores, ln, raíces): "
                       "abierto/cerrado no decidido por este camino")
    else:
        estrictas = all(l.op == "<" for l in ls)
        no_estrictas = all(l.op in ("<=", "=") for l in ls)
        abierto = True if estrictas else None
        cerrado = True if no_estrictas else None
        if estrictas:
            razones.append("todas las desigualdades son estrictas: intersección finita de "
                           "abiertos {gᵢ < 0}")
        if no_estrictas:
            razones.append("todas son ≤ o =: intersección finita de cerrados")
    # acotación: ligadura coerciva o rayo no acotado
    acotado = None
    for l in ls:
        if l.op in ("<", "<=", "="):
            H = _hessiana_constante(l.g, vars)
            if H is not None and _definida_positiva(H):
                acotado = True
                razones.append(f"{l.texto}: g cuadrática con Hessiana definida positiva, "
                               "g → +∞ cuando |x| → ∞: {g ◁ 0} está acotado")
                break
    if acotado is None:
        for d in _direcciones(len(vars)):
            coefs = [_coef_rayo(l.g, vars, d) for l in ls]
            if any(c is None for c in coefs):
                break
            if all(_eventualmente(c, l.op) for c, l in zip(coefs, ls)):
                acotado = False
                razones.append(f"todos los puntos t·{d} con t grande cumplen las "
                               "desigualdades (signo del coeficiente principal de "
                               "gᵢ(t·d)): no acotado")
                break
    leidas = acotacion_de_conjuntos.lee([(l.g, l.op) for l in ls], vars)
    vacio = False
    if leidas is not None:
        si, vacio, por = acotacion_de_conjuntos.acotado(leidas, vars)
        if vacio:
            razones = [f"{por}. El conjunto vacío es abierto, cerrado y acotado"]
            for r in razones:
                trace.regla("rn.conjunto", r)
            return Clasificacion(True, True, True, tuple(razones), vacio=True)
        if acotado is None and si is not None:
            acotado = si
            razones.append(por)
        for entrar in (True, False):
            if (cerrado if entrar else abierto) is None and (por := acotacion_de_conjuntos.borde(leidas, vars, entrar)):
                razones.append(por + (": no es cerrado" if entrar else ": no es abierto"))
                cerrado, abierto = (False, abierto) if entrar else (cerrado, False)
    if acotado is None:
        razones.append("acotación no decidida: ninguna ligadura coerciva cuadrática ni "
                       "dirección de escape en ±eᵢ y diagonales")
    # ℝⁿ es conexo: sus únicos abiertos-y-cerrados son ∅ y ℝⁿ
    dentro = _algun_punto(ls, vars, True)
    fuera = _algun_punto(ls, vars, False)
    if leidas is not None:
        dentro, fuera = (dado if dado is not None else (None if (x := acotacion_de_conjuntos.punto(leidas, vars, si_)) is None else dict(zip(vars, x)))
                         for dado, si_ in ((dentro, True), (fuera, False)))
    if dentro is not None and fuera is not None:
        testigos = f"{_txt_punto(dentro)} ∈ A y {_txt_punto(fuera)} ∉ A"
        if abierto and cerrado is None:
            cerrado = False
            razones.append(f"abierto, no vacío y distinto de ℝⁿ ({testigos}): como ℝⁿ es "
                           "conexo, no puede ser también cerrado")
        elif cerrado and abierto is None:
            abierto = False
            razones.append(f"cerrado, no vacío y distinto de ℝⁿ ({testigos}): como ℝⁿ es "
                           "conexo, no puede ser también abierto")
    elif dentro is None:
        razones.append("no se ha exhibido ningún punto de A (podría ser vacío: ∅ es abierto, "
                       "cerrado y compacto)")
    cls = Clasificacion(abierto, cerrado, acotado, tuple(razones))
    for r in razones:
        trace.regla("rn.conjunto", r)
    trace.regla("rn.compacto", cls.texto(), why="Heine–Borel: en ℝⁿ, compacto ⇔ cerrado y "
                "acotado; si algo no está decidido, la compacidad tampoco")
    return cls


def _cumple(l: Ligadura, v) -> bool | None:
    if v is None or isinstance(v, float):
        return None                      # solo se decide con valor exacto
    return v < 0 if l.op == "<" else v <= 0 if l.op == "<=" else v == 0


def _algun_punto(ls: list[Ligadura], vars: list[str], dentro: bool):
    """Un punto racional exacto de A (dentro) o de su complementario, o None."""
    import itertools

    valores = [Fraction(0), Fraction(1, 2), Fraction(-1, 2), Fraction(1), Fraction(-1),
               Fraction(2), Fraction(-2), Fraction(10), Fraction(-10)]
    for combo in itertools.islice(itertools.product(valores, repeat=len(vars)), 6561):
        p = dict(zip(vars, combo))
        try:
            ok = [_cumple(l, _valor(l.g, p)) for l in ls]
        except (ValidationError, UnsupportedError, ArithmeticError):
            continue
        if any(o is None for o in ok):
            continue
        if dentro and all(ok):
            return p
        if not dentro and not all(ok):
            return p
    return None


def _txt_punto(p: dict) -> str:
    return "(" + ", ".join(_texto(v) for v in p.values()) + ")"


def preimagen(expr, condicion_o_intervalo: str, vars: list[str] | None = None,
              trace: Trace | None = None) -> Preimagen:
    """Clasificación topológica de preimágenes f⁻¹(I) según las Proposiciones 2.15 y 2.16
    de Càlcul Vectorial (Pau Martín 2022, pp. 26-27).

    - Prop. 2.15: f continua en abierto U ⊂ ℝⁿ, V abierto en ℝᵐ ⇒ f⁻¹(V) abierto en ℝⁿ.
    - Prop. 2.16: f continua en ℝⁿ, F cerrado en ℝᵐ ⇒ f⁻¹(F) cerrado en ℝⁿ.
    """
    trace = trace if trace is not None else Trace()
    f = _expr(expr)
    cond = str(condicion_o_intervalo).strip()

    tipo_int = None
    for op in (">=", "<=", "==", ">", "<", "="):
        if cond.startswith(op):
            if op in (">", "<"):
                tipo_int = "abierto"
            elif op in (">=", "<=", "==", "="):
                tipo_int = "cerrado"
            break

    if tipo_int is None and (cond.startswith("(") or cond.startswith("[")) and (cond.endswith(")") or cond.endswith("]")):
        ini_char = cond[0]
        fin_char = cond[-1]
        partes = cond[1:-1].split(",")
        if len(partes) == 2:
            izq = partes[0].strip().lower()
            der = partes[1].strip().lower()
            izq_inf = izq in ("-oo", "-inf", "-∞", "−∞")
            der_inf = der in ("oo", "+oo", "inf", "+inf", "∞", "+∞")

            izq_ab = ini_char == "(" or izq_inf
            der_ab = fin_char == ")" or der_inf
            izq_ce = ini_char == "[" and not izq_inf
            der_ce = fin_char == "]" and not der_inf

            if izq_ab and der_ab:
                tipo_int = "abierto"
            elif (izq_ce or izq_inf) and (der_ce or der_inf):
                tipo_int = "cerrado"
            else:
                tipo_int = "semiabierto"

    if tipo_int is None:
        raise _error("BAD_INPUT", f"no se reconoce la condición o intervalo «{condicion_o_intervalo}»")

    continua = _continua_en_todo(f)
    if not continua:
        return Preimagen(None, None, False, tipo_int,
                         "f no es continua en todo ℝⁿ; la preimagen no se puede clasificar por continuidad global")

    if tipo_int == "abierto":
        abierto = True
        cerrado = False
        razon = ("Prop. 2.15 (Pau Martín): f es continua en ℝⁿ y el conjunto imagen es abierto en ℝ; "
                 "la preimagen f⁻¹(V) es un abierto de ℝⁿ.")
    elif tipo_int == "cerrado":
        abierto = False
        cerrado = True
        razon = ("Prop. 2.16 (Pau Martín): f es continua en ℝⁿ y el conjunto imagen es cerrado en ℝ; "
                 "la preimagen f⁻¹(F) es un cerrado de ℝⁿ.")
    else:
        abierto = False
        cerrado = False
        razon = f"el intervalo imagen es {tipo_int} (ni abierto ni cerrado en ℝ); su preimagen no es ni abierta ni cerrada."

    trace.regla("rn.preimagen", razon)
    return Preimagen(abierto, cerrado, continua, tipo_int, razon)


# ---------------------------------------------------------------------------
# sucesiones en ℝⁿ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Sucesion:
    converge: bool | None
    limites: tuple[str, ...]
    razon: str

    def texto(self) -> str:
        if self.converge:
            return "converge a (" + ", ".join(self.limites) + ")"
        if self.converge is False:
            return "no converge: " + self.razon
        return "no decidido: " + self.razon


def _limite_seq(e: expresiones_ast.Expr, n: str):
    """(valor, expr) de lím f(n): continuo si existe; si no, pares/impares."""
    from academic_core.domain.circuits.mathlab import limites_motor

    try:
        r = limites_motor.limite(e, n, "oo")
        return r.valor, r.expr, "límite de la función f(x) cuando x → ∞ (implica el de f(n))"
    except Exception:  # noqa: BLE001 — se prueban las subsucesiones
        pass
    k = expresiones_ast.Sym("k__")
    vals = []
    for sub in (expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), k),
                expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), k), expresiones_ast.Num(Fraction(1)))):
        s = _paridad(mvexpr_walk.substitute(e, n, sub))
        try:
            r = limites_motor.limite(s, "k__", "oo")
            vals.append((r.valor, r.expr))
        except Exception:  # noqa: BLE001
            vals.append(None)
    if all(v is not None for v in vals) and vals[0][0] != vals[1][0]:
        return None, None, (f"la subsucesión de pares tiende a {vals[0][0]} y la de impares "
                            f"a {vals[1][0]}: límites distintos")
    if all(v is not None for v in vals):
        return vals[0][0], vals[0][1], "pares e impares tienden al mismo límite"
    return "?", None, ("el límite continuo no existe o no se decide, y eso no prueba nada "
                       "sobre la sucesión (sen(πn) = 0 para todo n)")


def _paridad(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """(−1)^(2k) = 1 y (−1)^(2k+1) = −1, que el motor de límites no simplifica."""
    if isinstance(e, expresiones_ast.Pow) and mvexpr_valor_exacto.exact_value(e.base) == -1:
        ex = e.exponent
        dos_k = expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), expresiones_ast.Sym("k__"))
        if ex == dos_k:
            return expresiones_ast.Num(Fraction(1))
        if ex == expresiones_ast.Add(dos_k, expresiones_ast.Num(Fraction(1))):
            return expresiones_ast.Neg(expresiones_ast.Num(Fraction(1)))
    for tipo in (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div):
        if isinstance(e, tipo):
            return tipo(_paridad(e.left), _paridad(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_paridad(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_paridad(e.base), _paridad(e.exponent))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_paridad(a) for a in e.args))
    if isinstance(e, expresiones_ast.Root):
        return expresiones_ast.Root(e.degree, _paridad(e.radicand))
    return e


def sucesion(componentes, n: str = "n", trace: Trace | None = None) -> Sucesion:
    trace = trace if trace is not None else Trace()
    if isinstance(componentes, str):
        componentes = [componentes]
    if not isinstance(componentes, (list, tuple)) or not componentes:
        raise _error("BAD_INPUT", "la sucesión es una lista de componentes en n")
    if len(componentes) > MAX_DIM:
        raise _error("EXPRESSION_LIMIT", f"dimensión mayor que {MAX_DIM}")
    es = [_expr(c) for c in componentes]
    for e in es:
        if mvexpr_walk.variables(e) - {n}:
            raise _error("BAD_INPUT", f"{mvexpr_presentacion.text(e)} tiene variables distintas de {n}")
    trace.metodo("rn.sucesion", "componente a componente",
                 why="en ℝⁿ, xₖ → L ⇔ cada componente converge a la de L")
    limites, indecisas = [], []
    for i, e in enumerate(es):
        valor, _, razon = _limite_seq(e, n)
        trace.regla("rn.componente", f"componente {i + 1}: {mvexpr_presentacion.text(e)} → {valor} ({razon})")
        if valor is None:
            return Sucesion(False, (), f"componente {i + 1}: {razon}")
        if valor in ("+∞", "−∞", "-∞", "∞"):
            return Sucesion(False, (), f"componente {i + 1} tiende a {valor}: no acotada")
        if valor == "?":
            indecisas.append(i + 1)
            limites.append("?")
            continue
        limites.append(valor)
    if indecisas:
        return Sucesion(None, tuple(limites), "componente(s) " + ", ".join(
            map(str, indecisas)) + ": el límite continuo no se decide; sin prueba para la "
            "sucesión")
    trace.verificacion("rn.sucesion_unica", "límite único (ℝⁿ es de Hausdorff)")
    return Sucesion(True, tuple(limites), "")
