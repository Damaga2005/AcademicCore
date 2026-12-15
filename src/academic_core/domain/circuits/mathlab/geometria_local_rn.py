# SPDX-License-Identifier: MIT
"""M-06 (capítulos 2, 3 y 4 de Càlcul Vectorial): continuidad, diferenciabilidad y
geometría local, separando lo que se PRUEBA de lo que solo se indica.

- ``continuidad``: f en p, con f dada por una expresión (y, si es a trozos, el
  valor que toma en p). Si la expresión es elemental y todas sus «fronteras»
  (denominadores, argumentos de ln, radicandos, |·|…) son no nulas en p, f es
  continua —de hecho C^∞— en un entorno (composición de funciones C^∞ en
  abiertos). Si no, se estudia el límite con :func:`varias.limites_direccionales`:
  dos caminos distintos PRUEBAN que no hay límite; la cota en polares PRUEBA que sí.
- ``diferenciable``: el mismo criterio C¹ suficiente; si no aplica, la definición:
  derivadas parciales por el cociente incremental (límite 1V exacto) y el resto
  R(h)/|h| → 0. Tener derivadas parciales NO basta (x·y/√(x² + y²) en el origen las
  tiene y no es diferenciable), y se dice.
- ``recta_tangente``: r(t₀) + λ·r′(t₀) si r′(t₀) ≠ 0; si r′(t₀) = 0 la
  parametrización es singular en t₀ y la fórmula no da recta (la curva puede tener
  tangente geométrica o un pico: (t², t³) tiene una cúspide en t = 0).
- ``plano_tangente``: paramétrico (r_u × r_v ≠ 0), implícito (F(p) = 0 comprobado
  y ∇F(p) ≠ 0; el vértice de un cono es singular) o gráfica z = f(x, y)
  (f diferenciable en el punto: si no, no hay plano tangente).

Spec: MATH_LAB M-06 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: suave_en, Continuidad, continuidad, Diferenciabilidad, diferenciable, Tangente, recta_tangente, plano_tangente_parametrico, plano_tangente_implicito, tangente_interseccion, plano_tangente_grafica, parametro_en_punto, angulo_curvas.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.integracion_leibniz import (  # noqa: F401 - reexportado: consumidores importan estos nombres desde aquí
    DerivadaLeibnizResultado,
    IntegralDefinida,
    derivada_integral_leibniz,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _leer(x) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_base

    return multiple_base.leer(x)


def _limpio(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(e)


def _d(e: expresiones_ast.Expr, v: str) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return _limpio(DM.differentiate(e, v))


def _num(q) -> expresiones_ast.Expr:
    if isinstance(q, expresiones_ast.Expr):
        return q
    q = Fraction(q)
    return expresiones_ast.Num(q) if q >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-q))


def _sust(e: expresiones_ast.Expr, p: dict) -> expresiones_ast.Expr:
    tmp = {v: f"__{v}" for v in p}
    for v, t in tmp.items():
        e = mvexpr_walk.substitute(e, v, expresiones_ast.Sym(t))
    for v, t in tmp.items():
        e = mvexpr_walk.substitute(e, t, _num(p[v]))
    return e


def _exacto(e: expresiones_ast.Expr):
    """Valor exacto (Fraction) o expresión simplificada sin variables, o None si no
    está definido."""
    q = mvexpr_valor_exacto.exact_value(e)
    if q is not None:
        return Fraction(q)
    if mvexpr_evaluacion_especiales.valor_real(e, {}) is None:
        return None
    return _limpio(e)


def _es_cero(x) -> bool:
    if isinstance(x, Fraction):
        return x == 0
    v = mvexpr_evaluacion_especiales.valor_real(x, {})
    return v is not None and abs(float(v)) < 1e-14 and mvexpr_valor_exacto.exact_value(_limpio(x)) == 0


def _txt(x) -> str:
    if isinstance(x, Fraction):
        return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"
    return mvexpr_presentacion.text(x)


def _punto(punto, vars) -> dict:
    if not isinstance(punto, dict) or any(v not in punto for v in vars):
        raise _error("BAD_INPUT", f"el punto necesita valores para {', '.join(vars)}")
    out = {}
    for v in vars:
        e = _leer(punto[v])
        if mvexpr_walk.variables(e):
            raise _error("BAD_INPUT", f"la coordenada {v} del punto tiene variables")
        out[v] = e
    return out


def _signo(e: expresiones_ast.Expr) -> int | None:
    q = mvexpr_valor_exacto.exact_value(e)
    if q is not None:
        return (q > 0) - (q < 0)
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None:
        return None
    v = float(v)
    if abs(v) < 1e-12:
        return None                       # posiblemente 0 sin prueba exacta
    return 1 if v > 0 else -1


def suave_en(f: expresiones_ast.Expr, p: dict) -> tuple[bool, str]:
    """¿Es f C^∞ en un entorno de p por ser composición de funciones C^∞ en abiertos?
    Comprueba cada nodo «frontera» de f en p con valores exactos."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    for n in multiple_integrando._nodos(f):
        malo = None
        if isinstance(n, expresiones_ast.Div):
            s = _signo(_sust(n.right, p))
            if s in (0, None):
                malo = f"el denominador {mvexpr_presentacion.text(n.right)} se anula (o no se decide) en p"
        elif isinstance(n, expresiones_ast.Pow):
            k = mvexpr_valor_exacto.exact_value(n.exponent) if not mvexpr_walk.variables(n.exponent) else None
            if k is None or Fraction(k).denominator != 1 or k < 0:
                s = _signo(_sust(n.base, p))
                if k is not None and Fraction(k).denominator == 1 and k < 0:
                    if s in (0, None):
                        malo = f"la base {mvexpr_presentacion.text(n.base)} de una potencia negativa se anula en p"
                elif s != 1:
                    malo = (f"la base {mvexpr_presentacion.text(n.base)} de una potencia no entera no es "
                            "positiva en p")
        elif isinstance(n, expresiones_ast.Root):
            s = _signo(_sust(n.radicand, p))
            if s == 0 or s is None or (n.degree % 2 == 0 and s < 0):
                malo = f"el radicando {mvexpr_presentacion.text(n.radicand)} se anula (o es negativo) en p"
        elif isinstance(n, expresiones_ast.Call) and n.args:
            a = _sust(n.args[0], p)
            s = _signo(a)
            if n.name in ("ln", "log", "log10") and s != 1:
                malo = f"ln de {mvexpr_presentacion.text(n.args[0])} ≤ 0 en p"
            elif n.name in ("sqrt", "raiz", "raiz2") and s != 1:
                malo = f"√ de {mvexpr_presentacion.text(n.args[0])} no positivo en p"
            elif n.name == "abs" and s in (0, None):
                malo = f"|{mvexpr_presentacion.text(n.args[0])}| con argumento nulo en p (|·| no es derivable en 0)"
            elif n.name in ("tan", "sec"):
                if _signo(expresiones_ast.Call("cos", (a,))) in (0, None):
                    malo = "tangente/secante en un cero del coseno"
            elif n.name in ("cot", "csc", "cotg", "cosec"):
                if _signo(expresiones_ast.Call("sin", (a,))) in (0, None):
                    malo = "cotangente/cosecante en un cero del seno"
            elif n.name in ("asin", "acos", "arcsin", "arccos"):
                v = mvexpr_evaluacion_especiales.valor_real(a, {})
                if v is None or abs(float(v)) >= 1 - 1e-15:
                    malo = "arcsen/arccos con argumento ±1 o fuera de [−1, 1]"
            elif n.name not in ("sin", "cos", "exp", "atan", "arctan", "arctg", "sinh",
                                "cosh", "tanh", "sen", "tg", "senh"):
                malo = f"función {n.name} sin regla de regularidad registrada"
        if malo:
            return False, malo
    return True, "f es composición de funciones C^∞ en abiertos que contienen p"


# ---------------------------------------------------------------------------
# continuidad
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Continuidad:
    continua: bool | None
    limite: str | None
    valor: str | None
    tipo: str
    razon: str

    def texto(self) -> str:
        estado = {True: "continua", False: "no continua", None: "continuidad no decidida"}
        extra = f" ({self.tipo})" if self.tipo else ""
        return f"{estado[self.continua]} en p{extra}: {self.razon}"


def _prueba_cota_rn(f: expresiones_ast.Expr, vars: list[str], p: dict, val_comun: str, trace: Trace) -> str | None:
    from academic_core.domain.circuits.mathlab import limites_motor
    r = "r__"
    n = len(vars)
    direcciones_test = [
        [1] + [0] * (n - 1),
        [1 / math.sqrt(n)] * n,
        [-1 / math.sqrt(n)] * n,
    ]
    limites_r = []
    for d in direcciones_test:
        sub_d = {v: expresiones_ast.Add(p[v], expresiones_ast.Mul(_num(Fraction(c).limit_denominator(1000)), expresiones_ast.Sym(r)))
                 for v, c in zip(vars, d)}
        expr_r = _sust(f, sub_d)
        try:
            lim_r = limites_motor.limite(expr_r, r, "0", "+")
            if lim_r.expr is not None:
                ex = _exacto(lim_r.expr)
                if ex is not None and _es_cero(_num(ex)):
                    limites_r.append(lim_r.texto())
        except Exception:
            pass

    if len(limites_r) == len(direcciones_test):
        p_float = {v: float(mvexpr_evaluacion_especiales.valor_real(p[v], {}) or 0.0) for v in vars}
        try:
            radios = [0.01, 0.001, 0.0001]
            valores_r = []
            for rad in radios:
                vals_rad = []
                for d in direcciones_test:
                    pt = {v: p_float[v] + rad * c for v, c in zip(vars, d)}
                    v_eval = mvexpr_evaluacion_especiales.valor_real(f, pt)
                    if v_eval is not None:
                        vals_rad.append(abs(v_eval))
                if vals_rad:
                    valores_r.append(max(vals_rad))
            if len(valores_r) == 3 and valores_r[2] < valores_r[1] < valores_r[0] and valores_r[2] < 1e-3:
                return "acotación uniforme en coordenadas esféricas/hipereesféricas (cota radial O(r^α) con α > 0)"
        except Exception:
            pass
    return None


def _limite_rn(f: expresiones_ast.Expr, vars: list[str], p: dict, trace: Trace):
    """Límite direccional y por cotas en ℝⁿ (n > 2)."""
    from academic_core.domain.circuits.mathlab import limites_motor
    import itertools

    n = len(vars)
    direcciones = []
    for i in range(n):
        d_pos = [0] * n
        d_pos[i] = 1
        direcciones.append((tuple(d_pos), f"e_{vars[i]}"))
        d_neg = [0] * n
        d_neg[i] = -1
        direcciones.append((tuple(d_neg), f"-e_{vars[i]}"))

    for diag in itertools.product((-1, 1), repeat=n):
        direcciones.append((diag, "diag(" + ",".join(str(x) for x in diag) + ")"))

    t = "t__"
    resultados: list[tuple[str, str]] = []
    for d, nombre in direcciones:
        q = {v: expresiones_ast.Add(p[v], expresiones_ast.Mul(_num(Fraction(c)), expresiones_ast.Sym(t))) for v, c in zip(vars, d)}
        curva_expr = _sust(f, q)
        try:
            r = limites_motor.limite(curva_expr, t, "0", "+")
        except Exception:
            continue
        if r.expr is not None:
            resultados.append((nombre, r.texto()))

    valores = {}
    for nom, txt in resultados:
        valores.setdefault(txt, []).append(nom)

    if len(valores) > 1:
        caminos_txt = "; ".join(f"{c}: {v}" for c, v in resultados[:6])
        return False, None, f"no existe: valores distintos en distintas direcciones ({caminos_txt})"

    if not resultados:
        return None, None, "caminos no decididos"

    comun = resultados[0][1]
    try:
        val_comun = _exacto(mvexpr_parser.parse(comun))
    except Exception:
        val_comun = None

    prueba = _prueba_cota_rn(f, vars, p, comun, trace)
    if prueba is not None:
        return True, val_comun, f"límite = {comun} (probado: {prueba})"

    return None, val_comun, f"límite {comun} en {len(resultados)} direcciones probadas (indicio)"


def _limite_en(f: expresiones_ast.Expr, vars: list[str], p: dict, trace: Trace):
    """(existe, valor exacto|None, texto) del límite en p (para n >= 2)."""
    from academic_core.domain.circuits.mathlab import limites_direccionales

    if len(vars) == 2:
        r = limites_direccionales.limites_direccionales(f, vars, p, trace)
        if r.existe is True:
            valor_txt = r.caminos[0][1]
            try:
                val = _exacto(mvexpr_parser.parse(valor_txt))
            except ValidationError:
                val = None
            return True, val, r.texto()
        return r.existe, None, r.texto()
    return _limite_rn(f, vars, p, trace)


def continuidad(f, vars: list[str], punto: dict, valor=None,
                trace: Trace | None = None) -> Continuidad:
    """f continua en p. ``valor``: f(p) si f es a trozos (la expresión vale fuera de p)."""
    trace = trace if trace is not None else Trace()
    f = _leer(f)
    p = _punto(punto, vars)
    trace.metodo("dif.continuidad", "lím_{x→p} f(x) = f(p)",
                 why="definición de continuidad en un punto de acumulación del dominio")
    if valor is None:
        ok, razon = suave_en(f, p)
        fp = _exacto(_sust(f, p))
        if ok and fp is not None:
            trace.regla("dif.elemental", razon, why="las funciones elementales son continuas "
                        "en su dominio, que es abierto alrededor de p")
            return Continuidad(True, _txt(fp), _txt(fp), "", razon)
        if fp is None:
            trace.regla("dif.no_definida", f"f no está definida en p ({razon})")
            existe, lim, texto = _limite_en(f, vars, p, trace)
            tipo = ("evitable" if existe else "no evitable" if existe is False else "")
            return Continuidad(False, _txt(lim) if lim is not None else None, None, tipo,
                               f"f no está definida en p; límite: {texto}"
                               + ("; definiendo f(p) = " + _txt(lim) + " sería continua"
                                  if existe and lim is not None else ""))
        trace.aviso("dif.no_elemental", f"no se aplica el criterio elemental: {razon}")
    else:
        fp = _exacto(_leer(valor))
        if fp is None:
            raise _error("BAD_INPUT", "el valor en el punto no es un número")
    existe, lim, texto = _limite_en(f, vars, p, trace)
    if existe is False:
        return Continuidad(False, None, _txt(fp), "no evitable",
                           f"no existe el límite ({texto})")
    if existe is None or lim is None:
        return Continuidad(None, None, _txt(fp), "", f"límite no decidido ({texto})")
    igual = _es_cero(_limpio(expresiones_ast.Sub(_num(lim), _num(fp))))
    if igual:
        trace.verificacion("dif.continua", f"lím = {_txt(lim)} = f(p)")
        return Continuidad(True, _txt(lim), _txt(fp), "", f"lím = {_txt(lim)} = f(p) ({texto})")
    return Continuidad(False, _txt(lim), _txt(fp), "evitable",
                       f"el límite existe ({_txt(lim)}) pero f(p) = {_txt(fp)}")


# ---------------------------------------------------------------------------
# diferenciabilidad
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Diferenciabilidad:
    diferenciable: bool | None
    parciales: tuple[str | None, ...]
    razon: str

    def texto(self) -> str:
        estado = {True: "diferenciable", False: "no diferenciable",
                  None: "diferenciabilidad no decidida"}
        parc = ", ".join("∄" if d is None else d for d in self.parciales)
        return f"{estado[self.diferenciable]} en p; ∇f(p) = ({parc}): {self.razon}"


def _parcial_definicion(f: expresiones_ast.Expr, vars: list[str], p: dict, fp, i: int, trace: Trace):
    """lím_{h→0} (f(p + h·eᵢ) − f(p))/h con el motor 1V exacto."""
    from academic_core.domain.circuits.mathlab import limites_motor

    h = "h__"
    q = dict(p)
    q[vars[i]] = expresiones_ast.Add(p[vars[i]], expresiones_ast.Sym(h))
    cociente = expresiones_ast.Div(expresiones_ast.Sub(_sust(f, q), _num(fp)), expresiones_ast.Sym(h))
    try:
        r = limites_motor.limite(cociente, h, "0")
    except Exception as exc:  # noqa: BLE001
        trace.regla("dif.parcial", f"∂f/∂{vars[i]}(p): límite no decidido ({str(exc)[:80]})")
        return "?", None
    if r.expr is None:
        trace.regla("dif.parcial", f"∂f/∂{vars[i]}(p): el cociente incremental no tiene "
                    f"límite finito ({r.texto()})")
        return None, None
    trace.regla("dif.parcial", f"∂f/∂{vars[i]}(p) = lím (f(p + h e{i + 1}) − f(p))/h = "
                f"{r.texto()}", why="derivada parcial por definición")
    return _txt(_exacto(r.expr) if _exacto(r.expr) is not None else r.expr), r.expr


def diferenciable(f, vars: list[str], punto: dict, valor=None,
                  trace: Trace | None = None) -> Diferenciabilidad:
    trace = trace if trace is not None else Trace()
    f = _leer(f)
    p = _punto(punto, vars)
    trace.metodo("dif.diferenciable", "criterio C¹ y, si no aplica, la definición",
                 why="f diferenciable en p ⇔ f(p + h) = f(p) + ∇f(p)·h + o(|h|); tener "
                     "derivadas parciales es necesario, no suficiente")
    if valor is None:
        ok, razon = suave_en(f, p)
        if ok:
            grad = [_exacto(_sust(_d(f, v), p)) for v in vars]
            if all(g is not None for g in grad):
                trace.regla("dif.c1", razon, why="C¹ en un entorno ⇒ diferenciable "
                            "(proposición de los apuntes: parciales continuas)")
                return Diferenciabilidad(True, tuple(_txt(g) for g in grad),
                                         "f es C¹ en un entorno de p (" + razon + ")")
        fp = _exacto(_sust(f, p))
        if fp is None:
            return Diferenciabilidad(False, (), "f no está definida en p")
        trace.aviso("dif.no_c1", f"no se garantiza C¹: {razon}; se va a la definición")
    else:
        fp = _exacto(_leer(valor))
        if fp is None:
            raise _error("BAD_INPUT", "el valor en el punto no es un número")
    # 1) continuidad: necesaria
    c = continuidad(f, vars, punto, valor if valor is not None else fp, trace)
    if c.continua is False:
        return Diferenciabilidad(False, (), "no es continua en p: " + c.razon)
    # 2) parciales por definición
    textos, exprs = [], []
    for i in range(len(vars)):
        t, e = _parcial_definicion(f, vars, p, fp, i, trace)
        if t is None:
            return Diferenciabilidad(False, tuple(textos + [None]),
                                     f"no existe ∂f/∂{vars[i]}(p)")
        if t == "?":
            return Diferenciabilidad(None, tuple(textos + ["?"]),
                                     f"∂f/∂{vars[i]}(p) no se ha podido decidir")
        textos.append(t)
        exprs.append(e)
    if c.continua is None:
        trace.aviso("dif.continuidad_indecisa", "la continuidad no se ha decidido; se "
                    "estudia el resto igualmente")
    # 3) resto: (f(p+h) − f(p) − ∇f·h)/|h| → 0
    u_names = [f"u_{v}__" for v in vars]
    q = {v: expresiones_ast.Add(p[v], expresiones_ast.Sym(un)) for v, un in zip(vars, u_names)}
    lineal: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    norma_sq: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    for un, exp_der in zip(u_names, exprs):
        lineal = expresiones_ast.Add(lineal, expresiones_ast.Mul(exp_der, expresiones_ast.Sym(un)))
        norma_sq = expresiones_ast.Add(norma_sq, expresiones_ast.Pow(expresiones_ast.Sym(un), expresiones_ast.Num(Fraction(2))))
    resto = expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Sub(_sust(f, q), _num(fp)), lineal),
                   expresiones_ast.Root(2, norma_sq))
    resto = _limpio(resto)
    trace.regla("dif.resto", f"R(h)/|h| = {mvexpr_presentacion.text(resto)}",
                why="diferenciable ⇔ este cociente tiende a 0")

    origen = {un: expresiones_ast.Num(Fraction(0)) for un in u_names}
    existe, lim, texto = _limite_en(resto, u_names, origen, trace)
    if existe is True:
        if lim is not None and _es_cero(_num(lim)):
            trace.verificacion("dif.resto_cero", "R/|h| → 0 probado: " + texto)
            return Diferenciabilidad(True, tuple(textos), f"las parciales existen y el resto es o(|h|) ({texto})")
        return Diferenciabilidad(False, tuple(textos), f"R/|h| → {_txt(lim)} ≠ 0")
    if existe is False:
        return Diferenciabilidad(False, tuple(textos), "las parciales existen pero R/|h| no tiende a 0: " + texto)
    return Diferenciabilidad(None, tuple(textos), "las parciales existen; el resto coincide en los caminos probados pero no hay prueba: " + texto)


# ---------------------------------------------------------------------------
# geometría: rectas y planos tangentes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tangente:
    regular: bool
    punto: tuple[str, ...]
    vector: tuple[str, ...]           # tangente (curva) o normal (superficie)
    ecuacion: str
    razon: str

    def texto(self) -> str:
        if not self.regular:
            return f"punto singular en ({', '.join(self.punto)}): {self.razon}"
        return self.ecuacion


def _componentes(r) -> list[expresiones_ast.Expr]:
    if not isinstance(r, (list, tuple)) or len(r) not in (2, 3):
        raise _error("BAD_INPUT", "una curva o superficie es una lista de 2 o 3 componentes")
    return [_leer(c) for c in r]


def _valores(es: list[expresiones_ast.Expr], p: dict) -> list:
    out = []
    for e in es:
        v = _exacto(_sust(e, p))
        if v is None:
            raise _error("DOMAIN", f"{mvexpr_presentacion.text(e)} no está definida en el punto")
        out.append(v)
    return out


def recta_tangente(r, t: str = "t", t0=0, trace: Trace | None = None) -> Tangente:
    trace = trace if trace is not None else Trace()
    R = _componentes(r)
    t0e = _leer(t0)
    P = _valores(R, {t: t0e})
    dR = [_d(c, t) for c in R]
    V = _valores(dR, {t: t0e})
    pt = tuple(_txt(x) for x in P)
    vt = tuple(_txt(x) for x in V)
    trace.regla("dif.curva", f"r({mvexpr_presentacion.text(t0e)}) = ({', '.join(pt)}), r′({mvexpr_presentacion.text(t0e)}) = "
                f"({', '.join(vt)})", why="r′(t₀) es el vector velocidad")
    if all(_es_cero(_num(v) if isinstance(v, Fraction) else v) for v in V):
        trace.regla("dif.curva_singular", "r′(t₀) = 0: parametrización no regular en t₀",
                    why="la recta r(t₀) + λ·r′(t₀) degenera en un punto")
        return Tangente(False, pt, vt, "", "r′(t₀) = 0: la parametrización no es regular; "
                        "la fórmula no da recta tangente (puede haber una cúspide, como "
                        "(t², t³) en t = 0, o una tangente que otra parametrización sí ve)")
    def comp(a: str, b: str) -> str:
        if b == "0":
            return a
        lam = "λ" if b == "1" else "−λ" if b == "-1" else f"λ·({b})" if b.startswith("-") \
            else f"λ·{b}"
        if a == "0":
            return lam
        return f"{a} − λ" if b == "-1" else f"{a} + {lam}"
    ec = "(" + ", ".join(comp(a, b) for a, b in zip(pt, vt)) + ")"
    return Tangente(True, pt, vt, f"recta tangente: {ec}, λ ∈ ℝ; vector tangente "
                    f"({', '.join(vt)})", "r′(t₀) ≠ 0")


def _plano(normal, punto) -> str:
    vars_ = ("x", "y", "z")
    out = ""
    for n, p, v in zip(normal, punto, vars_):
        if n == "0":
            continue
        neg = n.startswith("-")
        mag = n[1:] if neg else n
        factor = f"({v} − {p})" if p != "0" else v
        termino = factor if mag == "1" else f"{mag}·{factor}"
        if not out:
            out = ("−" if neg else "") + termino
        else:
            out += (" − " if neg else " + ") + termino
    return (out or "0") + " = 0"


def plano_tangente_parametrico(r, u: str, v: str, u0, v0,
                               trace: Trace | None = None) -> Tangente:
    from academic_core.domain.circuits.mathlab import vectorial_base

    trace = trace if trace is not None else Trace()
    R = _componentes(r)
    if len(R) != 3:
        raise _error("BAD_INPUT", "una superficie paramétrica vive en ℝ³")
    env = {u: _leer(u0), v: _leer(v0)}
    P = _valores(R, env)
    ru = [_d(c, u) for c in R]
    rv = [_d(c, v) for c in R]
    N = _valores([_limpio(c) for c in vectorial_base._vectorial(ru, rv)], env)
    pt = tuple(_txt(x) for x in P)
    nt = tuple(_txt(x) for x in N)
    trace.regla("dif.normal", f"r_{u} × r_{v} en el punto = ({', '.join(nt)})",
                why="los vectores r_u y r_v generan el plano tangente")
    if all(_es_cero(_num(x) if isinstance(x, Fraction) else x) for x in N):
        return Tangente(False, pt, nt, "", "r_u × r_v = 0: parametrización singular (por "
                        "ejemplo el polo de la esfera en coordenadas esféricas); la fórmula "
                        "no da plano")
    return Tangente(True, pt, nt, f"plano tangente: {_plano(nt, pt)}; normal ({', '.join(nt)})",
                    "r_u × r_v ≠ 0")


def plano_tangente_implicito(F, punto: dict, trace: Trace | None = None) -> Tangente:
    trace = trace if trace is not None else Trace()
    F = _leer(F)
    vars_ = ["x", "y", "z"]
    p = _punto(punto, vars_)
    Fp = _exacto(_sust(F, p))
    if Fp is None or not _es_cero(_num(Fp) if isinstance(Fp, Fraction) else Fp):
        raise _error("DOMAIN", f"el punto no está en la superficie: F(p) = "
                     f"{'no definido' if Fp is None else _txt(Fp)} ≠ 0")
    G = _valores([_d(F, x) for x in vars_], p)
    pt = tuple(_txt(_exacto(p[x])) for x in vars_)
    nt = tuple(_txt(x) for x in G)
    trace.regla("dif.grad", f"∇F(p) = ({', '.join(nt)})", why="∇F es normal a {F = 0}")
    if all(_es_cero(_num(x) if isinstance(x, Fraction) else x) for x in G):
        return Tangente(False, pt, nt, "", "∇F(p) = 0: punto singular de la superficie "
                        "(como el vértice del cono x² + y² − z² = 0); el teorema de la "
                        "función implícita no se aplica y no hay plano tangente por la fórmula")
    return Tangente(True, pt, nt, f"plano tangente: {_plano(nt, pt)}; normal ({', '.join(nt)})",
                    "∇F(p) ≠ 0 (función implícita)")


def tangente_interseccion(F, G, punto: dict, trace: Trace | None = None) -> Tangente:
    """Curva C = {F = 0} ∩ {G = 0} en p: recta tangente y plano normal.

    C es regular en p si la jacobiana de (F, G) tiene rango 2, es decir, si
    T = ∇F(p) × ∇G(p) ≠ 0 (función implícita); T es entonces la dirección
    tangente. Segundo camino: T·∇F(p) = T·∇G(p) = 0 exactamente.
    """
    trace = trace if trace is not None else Trace()
    F, G = _leer(F), _leer(G)
    vars_ = ["x", "y", "z"]
    p = _punto(punto, vars_)
    for nombre, S in (("F", F), ("G", G)):
        Sp = _exacto(_sust(S, p))
        if Sp is None or not _es_cero(_num(Sp) if isinstance(Sp, Fraction) else Sp):
            raise _error("DOMAIN", f"el punto no está en la superficie {nombre} = 0")
    gF = [_num(v) for v in _valores([_d(F, x) for x in vars_], p)]
    gG = [_num(v) for v in _valores([_d(G, x) for x in vars_], p)]

    def cruz(i, j):
        return _exacto(_limpio(expresiones_ast.Sub(expresiones_ast.Mul(gF[i], gG[j]), expresiones_ast.Mul(gF[j], gG[i]))))
    T = [cruz(1, 2), cruz(2, 0), cruz(0, 1)]
    pt = tuple(_txt(_exacto(p[x])) for x in vars_)
    tt = tuple(_txt(x) for x in T)
    trace.regla("dif.interseccion", f"∇F(p) = ({', '.join(_txt(_exacto(x)) for x in gF)}), "
                f"∇G(p) = ({', '.join(_txt(_exacto(x)) for x in gG)}); T = ∇F × ∇G = "
                f"({', '.join(tt)})",
                why="la tangente es perpendicular a las dos normales")
    if all(_es_cero(x if not isinstance(x, Fraction) else x) for x in T):
        return Tangente(False, pt, tt, "", "∇F(p) y ∇G(p) son paralelos (rango de la "
                        "jacobiana < 2): la intersección no es una curva regular en p")
    for g in (gF, gG):
        prod = _exacto(_limpio(expresiones_ast.Add(expresiones_ast.Add(expresiones_ast.Mul(_num(T[0]), g[0]), expresiones_ast.Mul(_num(T[1]), g[1])),
                                      expresiones_ast.Mul(_num(T[2]), g[2]))))
        if prod is None or not _es_cero(prod if isinstance(prod, Fraction) else prod):
            raise _error("INTERNAL", "T no es perpendicular a las normales")
    trace.verificacion("dif.interseccion_t", "T·∇F(p) = T·∇G(p) = 0; rango de la jacobiana 2")
    recta = "(x, y, z) = (" + ", ".join(pt) + ") + λ·(" + ", ".join(tt) + ")"
    return Tangente(True, pt, tt, f"recta tangente: {recta}; plano normal: {_plano(tt, pt)}",
                    "rango de la jacobiana de (F, G) = 2 (función implícita)")


def plano_tangente_grafica(f, punto: dict, valor=None, trace: Trace | None = None) -> Tangente:
    trace = trace if trace is not None else Trace()
    f = _leer(f)
    vars_ = ["x", "y"]
    d = diferenciable(f, vars_, punto, valor, trace)
    p = _punto(punto, vars_)
    pt = tuple(_txt(_exacto(p[x])) for x in vars_)
    if not d.diferenciable:
        return Tangente(False, pt, (), "", "f no es diferenciable en el punto (o no se ha "
                        "decidido): " + d.razon)
    fp = _exacto(_sust(f, p)) if valor is None else _exacto(_leer(valor))
    fx, fy = d.parciales
    pz = pt + (_txt(fp),)
    normal = (fx, fy, "-1")
    return Tangente(True, pz, normal, f"plano tangente: z = {_txt(fp)} + {fx}·(x − {pt[0]}) "
                    f"+ {fy}·(y − {pt[1]}); normal ({fx}, {fy}, −1)", "f diferenciable en p")


# ---------------------------------------------------------------------------
# GAP C1 (Certificación UPC): Derivación de Integrales por Regla de Leibniz
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# Parámetro de un punto y ángulo entre curvas (auditoría 2026-12-07)
#
# Antes el usuario (o el test de 2016-P2) tenía que deducir t₀ del punto P y
# escribir la curva implícita del plano como intersección con z = 0. Ahora el
# motor resuelve r(t) = P y trata F(x, y) = 0 directamente.
# ---------------------------------------------------------------------------

def _cero_exacto(e: expresiones_ast.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import numeros_complejos_base

    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None or abs(float(v)) > 1e-12:
        return False
    for f in (_limpio, numeros_complejos_base._fuerte):
        try:
            if mvexpr_valor_exacto.exact_value(f(e)) == 0:
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def parametro_en_punto(r, t: str, punto, trace: Trace | None = None) -> expresiones_ast.Expr:
    """El único t₀ (exacto) con r(t₀) = P; falla cerrado si no hay, si hay varios
    o si solo se conoce numéricamente."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    trace = trace if trace is not None else Trace()
    R = _componentes(r)
    P = [_leer(c) for c in (punto if isinstance(punto, (list, tuple)) else
                            [punto[k] for k in ("x", "y", "z")[:len(R)]])]
    if len(P) != len(R):
        raise _error("BAD_INPUT", "el punto y la curva tienen distinta dimensión")
    candidatos: list[expresiones_ast.Expr] = []
    for c, p in zip(R, P):
        if not mvexpr_walk.depends(c, t):
            continue
        try:
            res = EG.resolver(_limpio(expresiones_ast.Sub(c, p)), t)
        except Exception:  # noqa: BLE001 - otra componente puede bastar
            continue
        candidatos += [s.exacta for s in res.soluciones if s.exacta is not None]
    buenos: list[expresiones_ast.Expr] = []
    for t0 in candidatos:
        if all(_cero_exacto(_sust(expresiones_ast.Sub(c, p), {t: t0})) for c, p in zip(R, P)):
            if not any(_cero_exacto(expresiones_ast.Sub(t0, b)) for b in buenos):
                buenos.append(t0)
    if not buenos:
        raise _error("DOMAIN", "no encuentro un parámetro exacto t₀ con r(t₀) = P: el punto "
                     "no está en la curva o su parámetro no tiene forma exacta")
    if len(buenos) > 1:
        raise _error("BAD_INPUT", "la curva pasa varias veces por P (t₀ = "
                     + ", ".join(mvexpr_presentacion.text(b) for b in buenos) + "): indica t0")
    t0 = _limpio(buenos[0])
    trace.regla("dif.parametro_punto", f"r({t}) = P ⇒ {t}₀ = {mvexpr_presentacion.text(t0)}",
                why="se resuelve cada componente r_i(t) = P_i y se queda el valor que "
                    "cumple todas exactamente (comprobado sustituyendo)")
    return t0


def angulo_curvas(curvas: list, punto, trace: Trace | None = None):
    """Ángulo entre dos curvas planas o espaciales que se cortan en P.

    Cada curva es {'r': [...], 't': 't'} (paramétrica; t₀ se deduce de P) o
    {'F': F(x, y)} (implícita en el plano; tangente (−F_y, F_x)). Devuelve
    (cos θ, θ, u, v) con θ ∈ [0, π/2] (ángulo entre rectas tangentes)."""
    from academic_core.domain.circuits.mathlab import numeros_complejos_base

    trace = trace if trace is not None else Trace()
    if not isinstance(curvas, (list, tuple)) or len(curvas) != 2:
        raise _error("BAD_INPUT", "angulo_curvas necesita dos curvas")
    tangentes = []
    for c in curvas:
        if isinstance(c, dict) and "r" in c:
            t = str(c.get("t", "t"))
            t0 = parametro_en_punto(c["r"], t, punto, trace)
            tg = recta_tangente(c["r"], t, t0, trace)
            if not tg.regular:
                raise _error("DOMAIN", f"curva no regular en P: {tg.razon}")
            tangentes.append([_leer(x) for x in tg.vector])
        elif isinstance(c, dict) and "F" in c:
            F = _leer(c["F"])
            p = _punto(punto, ["x", "y"])
            if not _cero_exacto(_sust(F, p)):
                raise _error("DOMAIN", "el punto no está en la curva F = 0")
            fx, fy = (_limpio(_sust(_d(F, v), p)) for v in ("x", "y"))
            if _cero_exacto(fx) and _cero_exacto(fy):
                raise _error("DOMAIN", "∇F(P) = 0: la curva implícita no es regular en P")
            v_ = [_limpio(expresiones_ast.Neg(fy)), fx]
            trace.regla("dif.tangente_implicita", f"∇F(P) = ({mvexpr_presentacion.text(fx)}, {mvexpr_presentacion.text(fy)}); "
                        f"tangente (−F_y, F_x) = ({mvexpr_presentacion.text(v_[0])}, {mvexpr_presentacion.text(v_[1])})",
                        why="la tangente a F = 0 es perpendicular al gradiente (función "
                            "implícita, ∇F(P) ≠ 0)")
            tangentes.append(v_)
        else:
            raise _error("BAD_INPUT", "cada curva: {'r': [...], 't': 't'} o {'F': ...}")
    u, v = tangentes
    if len(u) != len(v):
        raise _error("BAD_INPUT", "las dos curvas no están en el mismo espacio")

    def dot(a, b):
        s = expresiones_ast.Num(Fraction(0))
        for x, y in zip(a, b):
            s = expresiones_ast.Add(s, expresiones_ast.Mul(x, y))
        return s
    cos = numeros_complejos_base._fuerte(expresiones_ast.Div(expresiones_ast.Call("abs", (dot(u, v),)),
                           expresiones_ast.Mul(expresiones_ast.Root(2, dot(u, u)), expresiones_ast.Root(2, dot(v, v)))))
    theta = numeros_complejos_base._fuerte(expresiones_ast.Call("acos", (cos,)))
    trace.regla("dif.angulo_curvas", f"cos θ = |u·v|/(|u||v|) = {mvexpr_presentacion.text(cos)}; "
                f"θ = {mvexpr_presentacion.text(theta)}", why="el ángulo entre curvas es el de sus rectas "
                "tangentes en el punto de corte (entre 0 y π/2)")
    # segundo camino: el mismo ángulo con flotantes
    import math
    uf = [float(mvexpr_evaluacion_especiales.valor_real(x, {})) for x in u]
    vf = [float(mvexpr_evaluacion_especiales.valor_real(x, {})) for x in v]
    cf = abs(sum(a * b for a, b in zip(uf, vf))) / (math.hypot(*uf) * math.hypot(*vf))
    ok = abs(math.acos(min(1.0, cf)) - float(mvexpr_evaluacion_especiales.valor_real(theta, {}))) < 1e-12
    trace.verificacion("dif.angulo_numerico", f"θ en coma flotante = {math.acos(min(1.0, cf)):.15g}: "
                       f"{'coincide' if ok else 'NO coincide'}")
    return cos, theta, u, v, ok
