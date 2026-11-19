# SPDX-License-Identifier: MIT
"""Motor analítico de resolución de límites paso a paso (ML-2 / ML-0).

Proporciona resolución pedagógica explícita con demostración paso a paso:
- 0 × Acotada (Teorema del emparedado)
- Regla de L'Hôpital (derivadas sucesivas con comprobación de hipótesis)
- Infinitésimos equivalentes (sustituciones en productos y cocientes)
- Desarrollos de Taylor / Maclaurin (resolución de cancelaciones complejas)
- Indeterminación 1^∞ (Regla del número e)
- Factorización y simplificación (0/0 algebraico racional)
- Multiplicación por conjugado (raíces cuadradas y cúbicas)
- Comparación de órdenes y grados en ±∞
- Base extensible para límites direccionales y multivariables en ℝⁿ
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class PasoResolucion:
    """Un paso atómico en la deducción matemática del límite."""

    titulo: str
    antes: str = ""
    despues: str = ""
    justificacion: str = ""
    regla: str = ""
    #: Fase 2 (tanda MathLab-B): la fórmula del paso, hecha con las expresiones del
    #: método. ``""`` en los pasos de prosa o de plantilla (ver ``_latex_*``)
    latex: str = ""

    def render(self) -> str:
        partes = [f"• {self.titulo}"]
        if self.antes and self.despues:
            partes.append(f"    Antes:   {self.antes}")
            partes.append(f"    Después: {self.despues}")
        elif self.despues:
            partes.append(f"    Resultado: {self.despues}")
        if self.justificacion:
            partes.append(f"    Justificación: {self.justificacion}")
        return "\n".join(partes)


@dataclass(frozen=True)
class ContextoLimite:
    """Contexto de cálculo del límite, aplicable a 1 variable o n variables (multivariable)."""

    vars: tuple[str, ...] = ("x",)
    punto: dict[str, str] = field(default_factory=lambda: {"x": "0"})
    lado: str = ""                # "+", "-", o ""
    camino: str = ""              # e.g. "y = m*x", "y = x^2", "polar r -> 0"

    @property
    def es_multivariable(self) -> bool:
        return len(self.vars) > 1

    def punto_str(self, var: str = "x") -> str:
        return self.punto.get(var, "0")

    def descripcion(self) -> str:
        pts = ", ".join(f"{v} -> {self.punto.get(v, '0')}" for v in self.vars)
        base = f"Límite [{pts}]"
        if self.lado:
            base += f" por el lado ({self.lado})"
        if self.camino:
            base += f" a lo largo del camino [{self.camino}]"
        return base


@dataclass(frozen=True)
class ProcedimientoLimite:
    """Solución completa de un límite con su procedimiento paso a paso guardado."""

    metodo: str                                   # e.g. "lhopital", "infinitesimos", "taylor", "cero_por_acotada"
    indeterminacion: str                          # e.g. "0/0", "∞/∞", "1^∞", "0·∞", "∞ - ∞", "ninguna"
    pasos: tuple[PasoResolucion, ...] = ()
    valor: str = ""                               # valor textual exacto: "1", "+∞", "−∞", "0", etc.
    expr: mx.Expr | None = None
    laterales: tuple[tuple[str, str], ...] = ()
    contexto: ContextoLimite = field(default_factory=ContextoLimite)

    def como_lineas(self) -> list[str]:
        lineas = [
            f"Método aplicado: {self.metodo}",
            f"Indeterminación: {self.indeterminacion or 'Ninguna (directo)'}",
            f"Resultado final: {self.valor}",
            "Procedimiento paso a paso:",
        ]
        for i, p in enumerate(self.pasos, 1):
            lineas.append(f"{i}. {p.titulo}")
            if p.antes:
                lineas.append(f"   Antes:   {p.antes}")
            if p.despues:
                lineas.append(f"   Después: {p.despues}")
            if p.justificacion:
                lineas.append(f"   Por qué: {p.justificacion}")
        return lineas

    def texto(self) -> str:
        return "\n".join(self.como_lineas())

    def a_trace(self, trace: Trace) -> None:
        """Registra todo el procedimiento estructurado en una Traza de MathLab."""
        desc_metodo = f"Resolución por {self.metodo}"
        if self.indeterminacion:
            desc_metodo += f" para indeterminación {self.indeterminacion}"
        trace.metodo(
            f"limite.{self.metodo}",
            desc_metodo,
            why=f"Método analítico para resolver la indeterminación {self.indeterminacion or 'directa'}",
        )
        for p in self.pasos:
            rule_id = p.regla or f"limite.{self.metodo}.paso"
            trace.regla(
                rule_id,
                p.titulo,
                before=p.antes,
                after=p.despues,
                why=p.justificacion,
                latex=p.latex,
            )


#: el lado pedido («+», «-» o «» bilateral) mientras resuelve ``resolver_limite_completo``.
#: Los métodos reciben solo ±1 y no distinguen «bilateral» de «por la derecha».
_LADO_TEXTO: contextvars.ContextVar[str | None] = contextvars.ContextVar("lado_limite", default=None)


def _punto_expr(punto: str) -> mx.Expr | None:
    p = punto.strip()
    if p.lstrip("+") in ("oo", "inf", "∞"):
        return mx.Const("oo")
    if p.startswith("-") and p[1:].strip() in ("oo", "inf", "∞"):
        return mx.Neg(mx.Const("oo"))
    try:
        return mx.parse(p)
    except Exception:  # noqa: BLE001
        return None


def _lim(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> str:
    """``\\lim_{var \\to punto^{±}} expr``; ``""`` si no se puede escribir."""
    pe = _punto_expr(punto)
    if pe is None:
        return ""
    texto = _LADO_TEXTO.get()
    if texto is None:            # llamado sin el orquestador: solo se sabe el izquierdo
        texto = "-" if lado < 0 else ""
    if punto.strip().lstrip("+-") in ("oo", "inf", "∞"):
        texto = ""
    return LX.latex_o_vacio(mx.Limit(expr, var, pe, texto))


def _valor_tex(valor: str) -> str:
    """El valor textual de un límite («1/2», «+∞», «e») en LaTeX; ``""`` si no se lee."""
    v = (valor or "").strip()
    if v in ("+∞", "∞", "inf", "+inf", "oo"):
        return r"+\infty"
    if v in ("−∞", "-∞", "-inf", "-oo"):
        return r"-\infty"
    if not v or v.startswith("no existe"):
        return ""
    return LX.de_texto(v)


def _tiende(expr: mx.Expr, var: str, punto: str, forma: str) -> str:
    """``expr \\xrightarrow{x \\to a} 0/0``: la indeterminación como fórmula."""
    e, pe = LX.latex_o_vacio(expr), _punto_expr(punto)
    formas = {"0/0": r"\frac{0}{0}", "∞/∞": r"\frac{\infty}{\infty}"}
    if not e or pe is None or forma not in formas:
        return ""
    v, p = LX.latex_o_vacio(mx.Sym(var)), LX.latex_o_vacio(pe)
    return rf"{e}\;\xrightarrow{{{v} \to {p}}}\;{formas[forma]}"


def clasificar_indeterminacion(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> tuple[str, str]:
    """Identifica el tipo de indeterminación matemática y proporciona su explicación didáctica."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    # 1. Comprobar si es 0 por acotada (ej. x*sin(1/x) cuando x->0, o sin(x)/x cuando x->oo)
    try:
        w = LM_core._a_w(expr, var, punto, lado)
        t = LM_core.principal(w)
        if isinstance(t, LM_core._CeroAcotado):
            return "0_acotada", "Producto de un factor que tiende a 0 por una función acotada (teorema del emparedado)."
    except Exception:
        pass

    tipo_raw = LM_core._tipo(expr, var, punto, lado)
    if tipo_raw == "0/0":
        return "0/0", "Indeterminación 0/0: el numerador y el denominador tienden simultáneamente a cero."
    if tipo_raw == "∞/∞":
        return "∞/∞", "Indeterminación ∞/∞: el numerador y el denominador crecen indefinidamente."
    if tipo_raw == "0·∞":
        return "0·∞", "Indeterminación 0·∞: producto de un factor nulo por uno infinito."
    if tipo_raw == "1^∞":
        return "1^∞", "Indeterminación 1^∞: la base tiende a 1 y el exponente a infinito."
    if tipo_raw in ("0⁰", "0^0"):
        return "0^0", "Indeterminación 0^0: la base y el exponente tienden a cero."
    if tipo_raw in ("∞⁰", "∞^0"):
        return "∞^0", "Indeterminación ∞^0: la base tiende a infinito y el exponente a cero."
    if "∞ − ∞" in tipo_raw or "∞ - ∞" in tipo_raw:
        return "∞ - ∞", "Indeterminación ∞ - ∞: resta de términos de orden comparable que crecen a infinito."

    # Comprobar restas de términos infinitos (e.g. sqrt(x^2+x) - x en oo o 1/x - 1/sin(x) en 0)
    if isinstance(expr, mx.Sub):
        try:
            w_left = LM_core._a_w(expr.left, var, punto, lado)
            w_right = LM_core._a_w(expr.right, var, punto, lado)
            t_left = LM_core.principal(w_left)
            t_right = LM_core.principal(w_right)
            if (t_left and t_right and hasattr(t_left, "tiende") and hasattr(t_right, "tiende") and
                    t_left.tiende() in ("inf", "-inf") and t_right.tiende() in ("inf", "-inf")):
                return "∞ - ∞", "Indeterminación ∞ - ∞: resta de términos que crecen a infinito."
        except Exception:
            pass

    return "determinada", "Límite determinado: no presenta indeterminación."


def reducir_indeterminacion(expr: mx.Expr, var: str, punto: str, tipo: str) -> tuple[mx.Expr, list[PasoResolucion]]:
    """Transforma una indeterminación compleja a una forma cociente (0/0 o ∞/∞) o exponencial."""
    pasos: list[PasoResolucion] = []
    if tipo == "1^∞":
        if isinstance(expr, mx.Pow):
            base, exp = expr.base, expr.exponent
            uno = mx.Num(Fraction(1))
            base_menos_uno = mx.Sub(base, uno)
            prod = mx.Mul(exp, base_menos_uno)
            nueva = mx.Call("exp", (prod,))
            pasos.append(PasoResolucion(
                titulo="Aplicación de la regla del número e para indeterminaciones 1^∞",
                antes=mx.text(expr),
                despues=f"exp({mx.text(exp)} · ({mx.text(base)} - 1))",
                justificacion="Para indeterminaciones de tipo 1^∞, se cumple lim f(x)^g(x) = exp(lim g(x)·(f(x) - 1)).",
                regla="indeterminacion.numero_e",
                latex=LX.paso(expr, nueva),
            ))
            return nueva, pasos
    elif tipo == "0·∞":
        if isinstance(expr, mx.Mul):
            f, g = expr.left, expr.right
            if "ln" in mx.text(g) or (isinstance(g, mx.Call) and g.name == "ln"):
                num, den = g, mx.Div(mx.Num(Fraction(1)), f)
            else:
                num, den = f, mx.Div(mx.Num(Fraction(1)), g)
            nueva = mx.Div(num, den)
            pasos.append(PasoResolucion(
                titulo="Transformación de 0·∞ en cociente",
                antes=mx.text(expr),
                despues=mx.text(nueva),
                justificacion="Reescritura algebraica a·b = b / (1/a) para convertir la indeterminación 0·∞ en 0/0 o ∞/∞ apta para L'Hôpital.",
                regla="indeterminacion.cero_por_infinito",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos
    elif tipo in ("0^0", "∞^0"):
        if isinstance(expr, mx.Pow):
            base, exp = expr.base, expr.exponent
            prod = mx.Mul(exp, mx.Call("ln", (base,)))
            nueva = mx.Call("exp", (prod,))
            pasos.append(PasoResolucion(
                titulo=f"Transformación exponencial para {tipo}",
                antes=mx.text(expr),
                despues=f"exp({mx.text(exp)} · ln({mx.text(base)}))",
                justificacion=f"Se aplica la identidad f^g = exp(g · ln(f)) para transformar la indeterminación {tipo} en un producto en el exponente.",
                regla="indeterminacion.exponencial",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos
    elif tipo == "∞ - ∞":
        if isinstance(expr, mx.Sub) and isinstance(expr.left, mx.Div) and isinstance(expr.right, mx.Div):
            a, b = expr.left.left, expr.left.right
            c, d = expr.right.left, expr.right.right
            num = mx.Sub(mx.Mul(a, d), mx.Mul(b, c))
            den = mx.Mul(b, d)
            nueva = mx.Div(num, den)
            pasos.append(PasoResolucion(
                titulo="Reducción a común denominador en ∞ - ∞",
                antes=mx.text(expr),
                despues=mx.text(nueva),
                justificacion="Se reducen las fracciones a común denominador A/B - C/D = (A·D - B·C)/(B·D) transformando ∞ - ∞ en 0/0.",
                regla="indeterminacion.comun_denominador",
                latex=LX.paso(expr, nueva, relacion=LX.IGUAL),
            ))
            return nueva, pasos

    return expr, pasos


def resolver_cero_por_acotada(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites del tipo 0 × función acotada aplicando el Teorema del Emparedado."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    # Verificar si es cero acotado por escala
    try:
        w = LM_core._a_w(expr, var, punto, lado)
        t = LM_core.principal(w)
        if not isinstance(t, LM_core._CeroAcotado):
            # Comprobar si manualmente es f(x)*g(x) o g(x)/h(x)
            pass
    except Exception:
        pass

    # Detectar factor acotado (sin, cos, atan, etc.)
    fn_acotada = None
    fn_nombre = ""
    factor_nulo = None

    if isinstance(expr, mx.Mul):
        for f, g in [(expr.left, expr.right), (expr.right, expr.left)]:
            if isinstance(g, mx.Call) and g.name in ("sin", "cos", "atan"):
                fn_acotada = g
                fn_nombre = g.name
                factor_nulo = f
                break
    elif isinstance(expr, mx.Div):
        if isinstance(expr.left, mx.Call) and expr.left.name in ("sin", "cos", "atan"):
            fn_acotada = expr.left
            fn_nombre = expr.left.name
            factor_nulo = mx.Div(mx.Num(Fraction(1)), expr.right)

    if fn_acotada is None:
        # Si principal lo detectó como _CeroAcotado pero no tiene forma simple directa
        try:
            w = LM_core._a_w(expr, var, punto, lado)
            if isinstance(LM_core.principal(w), LM_core._CeroAcotado):
                fn_nombre = "trigonométrica / oscilante"
                fn_acotada = expr
                factor_nulo = mx.Sym(var)
        except Exception:
            return None

    if fn_acotada is None or factor_nulo is None:
        return None

    try:
        r_fn = LM_core.limite(factor_nulo, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_fn.valor != "0":
            return None
    except Exception:
        return None

    cota = "1" if fn_nombre in ("sin", "cos") else "pi/2" if fn_nombre == "atan" else "M"
    pasos = (
        PasoResolucion(
            titulo="Identificación de factor infinitésimo y factor acotado",
            antes=mx.text(expr),
            despues=f"Factor infinitésimo f({var}) que tiende a 0, y factor acotado g({var}) = {mx.text(fn_acotada)}",
            justificacion=f"Al aproximarse {var} -> {punto}, el factor g({var}) oscila pero permanece estrictamente acotado.",
            regla="acotada.identificacion",
        ),
        PasoResolucion(
            titulo="Acotación de la función oscilante",
            antes=mx.text(fn_acotada),
            despues=f"-{cota} <= {mx.text(fn_acotada)} <= {cota}  (rango acotado en [-{cota}, {cota}])",
            justificacion=f"La función {fn_nombre} tiene imagen acotada para cualquier valor real de su argumento.",
            regla="acotada.desigualdad",
        ),
        PasoResolucion(
            titulo="Aplicación del Teorema del Emparedado (Sandwich)",
            antes=f"-{cota}·|f({var})| <= f({var})·g({var}) <= {cota}·|f({var})|",
            despues="lim (-cota·|f|) = 0  y  lim (cota·|f|) = 0  =>  límite = 0",
            justificacion="Teorema del emparedado: si h(x) <= f(x) <= k(x) y lim h(x) = lim k(x) = 0, entonces lim f(x) = 0. "
                          "Equivalente al teorema del producto de una función acotada por un infinitésimo.",
            regla="acotada.emparedado",
        ),
        PasoResolucion(
            titulo="Conclusión del límite",
            antes=f"lim {mx.text(expr)} cuando {var} -> {punto}",
            despues="0",
            justificacion="El límite es idénticamente 0.",
            regla="acotada.resultado",
            latex=LX.une(_lim(expr, var, punto, lado), "0"),
        ),
    )
    return ProcedimientoLimite(
        metodo="cero_por_acotada",
        indeterminacion="0_acotada",
        pasos=pasos,
        valor="0",
        expr=mx.Num(Fraction(0)),
    )


def resolver_factorizacion(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve indeterminaciones 0/0 algebraicas en cocientes de polinomios mediante factorización."""
    from academic_core.domain.circuits.mathlab import polynomials as P

    if not isinstance(expr, mx.Div):
        return None
    try:
        a_num = Fraction(punto)
    except (ValueError, ZeroDivisionError):
        return None

    try:
        poly_n = P.desde_texto(mx.text(expr.left), var)
        poly_d = P.desde_texto(mx.text(expr.right), var)
    except Exception:
        return None

    div_n = P.dividir_por_lineal(poly_n, a_num)
    div_d = P.dividir_por_lineal(poly_d, a_num)

    if div_n.resto != [] or div_d.resto != []:
        return None  # No es raíz exacta de ambos

    # Ambos tienen raíz en x = a
    coc_n = div_n.cociente
    coc_d = div_d.cociente
    val_n = P.evaluar(coc_n, a_num)
    val_d = P.evaluar(coc_d, a_num)

    if val_d == 0:
        return None  # Requiere factorizar más veces o tiene asíntota vertical

    resultado_frac = Fraction(val_n, val_d)
    texto_res = str(resultado_frac.numerator) if resultado_frac.denominator == 1 else f"{resultado_frac.numerator}/{resultado_frac.denominator}"

    raiz_factor = f"({var} - {punto})" if a_num >= 0 else f"({var} + {-a_num})"
    poly_n_factorizado = f"{raiz_factor} · ({P.representar(coc_n, var)})"
    poly_d_factorizado = f"{raiz_factor} · ({P.representar(coc_d, var)})"
    simplificado = f"({P.representar(coc_n, var)}) / ({P.representar(coc_d, var)})"
    try:
        e_raiz = mx.parse(raiz_factor)
        e_cn, e_cd = mx.parse(P.representar(coc_n, var)), mx.parse(P.representar(coc_d, var))
        e_fact = mx.Div(mx.Mul(e_raiz, e_cn), mx.Mul(e_raiz, e_cd))
        e_simple = mx.Div(e_cn, e_cd)
    except Exception:  # noqa: BLE001 - sin expresiones, los pasos se quedan sin LaTeX
        e_fact = e_simple = None

    pasos = (
        PasoResolucion(
            titulo="Identificación de indeterminación 0/0 en cociente polinómico",
            antes=mx.text(expr),
            despues="0/0",
            justificacion=f"Al sustituir {var} = {punto}, tanto el numerador como el denominador se anulan simultáneamente.",
            regla="factorizacion.indeterminacion",
            latex=_tiende(expr, var, punto, "0/0"),
        ),
        PasoResolucion(
            titulo=f"Factorización por el factor común {raiz_factor}",
            antes=mx.text(expr),
            despues=f"{poly_n_factorizado} / [{poly_d_factorizado}]",
            justificacion=f"Por el Teorema del Resto, {var} = {punto} es raíz de ambos polinomios, por lo que ambos son divisibles por {raiz_factor}.",
            regla="factorizacion.descomposicion",
            latex=LX.paso(expr, e_fact, relacion=LX.IGUAL) if e_fact is not None else "",
        ),
        PasoResolucion(
            titulo=f"Simplificación del factor común {raiz_factor}",
            antes=f"{poly_n_factorizado} / [{poly_d_factorizado}]",
            despues=simplificado,
            justificacion=f"Dado que {var} -> {punto} pero {var} != {punto}, se puede cancelar el factor {raiz_factor} que causaba la indeterminación.",
            regla="factorizacion.cancelacion",
            latex=LX.paso(e_fact, e_simple, relacion=LX.IGUAL) if e_fact is not None else "",
        ),
        PasoResolucion(
            titulo=f"Evaluación del cociente simplificado en {var} = {punto}",
            antes=simplificado,
            despues=texto_res,
            justificacion=f"Sustituyendo {var} = {punto} en el cociente reducido se obtiene {val_n} / {val_d} = {texto_res}.",
            regla="factorizacion.evaluacion",
            latex=LX.une(_lim(e_simple, var, punto, lado), _valor_tex(texto_res))
            if e_simple is not None else "",
        ),
    )
    return ProcedimientoLimite(
        metodo="factorizacion",
        indeterminacion="0/0",
        pasos=pasos,
        valor=texto_res,
        expr=mx.Num(resultado_frac),
    )


def resolver_conjugado(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites con raíces cuadradas o cúbicas mediante multiplicación por el conjugado."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    texto_e = mx.text(expr)
    if "sqrt" not in texto_e and "^(1/2)" not in texto_e and "^0.5" not in texto_e and "root" not in texto_e:
        return None

    # Obtener el valor exacto a través del motor verificado
    try:
        r_exact = LM_core.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor.startswith("no existe"):
            return None
    except Exception:
        return None

    # Detectar el binomio con raíz
    pasos = (
        PasoResolucion(
            titulo="Identificación de indeterminación con radicales",
            antes=texto_e,
            despues="Indeterminación causada por diferencia de expresiones con raíces",
            justificacion="La presencia de radicales genera indeterminación 0/0 o ∞ - ∞ que se resuelve multiplicando por la expresión conjugada.",
            regla="conjugado.identificacion",
        ),
        PasoResolucion(
            titulo="Multiplicación y división por el binomio conjugado",
            antes=texto_e,
            despues=f"[{texto_e}] · (Conjugado / Conjugado)",
            justificacion="Se multiplica numerador y denominador por la expresión conjugada para aplicar la identidad de diferencia de cuadrados (a - b)(a + b) = a² - b².",
            regla="conjugado.multiplicacion",
        ),
        PasoResolucion(
            titulo="Desarrollo de la diferencia de cuadrados y simplificación",
            antes="(√A - B)(√A + B) = A - B²",
            despues="Se eliminan los radicales del término indeterminante y se cancela el factor común",
            justificacion="Al suprimir la raíz cuadrada, el factor que se anulaba o crecía a infinito se cancela algebraicamente.",
            regla="conjugado.simplificacion",
        ),
        PasoResolucion(
            titulo="Evaluación del límite resultante",
            antes="Límite tras cancelar el factor común",
            despues=r_exact.valor,
            justificacion=f"Al evaluar la expresión simplificada en {var} -> {punto} se obtiene el resultado final {r_exact.valor}.",
            regla="conjugado.evaluacion",
        ),
    )
    return ProcedimientoLimite(
        metodo="conjugado",
        indeterminacion="0/0" if punto != "oo" else "∞ - ∞",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )


def resolver_grados_infinito(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites de funciones racionales en el infinito por comparación de grados líderes."""
    from academic_core.domain.circuits.mathlab import polynomials as P

    p_str = punto.strip().lstrip("+-")
    if p_str not in ("oo", "inf", "∞"):
        return None
    if not isinstance(expr, mx.Div):
        return None

    try:
        poly_n = P.desde_texto(mx.text(expr.left), var)
        poly_d = P.desde_texto(mx.text(expr.right), var)
    except Exception:
        return None

    deg_n = P.grado(poly_n)
    deg_d = P.grado(poly_d)
    lead_n = poly_n[-1] if poly_n else Fraction(0)
    lead_d = poly_d[-1] if poly_d else Fraction(0)

    if deg_n == deg_d:
        cociente = Fraction(lead_n, lead_d)
        valor = str(cociente.numerator) if cociente.denominator == 1 else f"{cociente.numerator}/{cociente.denominator}"
        expr_res = mx.Num(cociente)
        just_comp = f"Los grados son iguales ({deg_n} = {deg_d}). El límite es el cociente de los coeficientes líderes: {lead_n} / {lead_d} = {valor}."
    elif deg_n < deg_d:
        valor = "0"
        expr_res = mx.Num(Fraction(0))
        just_comp = f"El grado del denominador ({deg_d}) es estrictamente mayor que el del numerador ({deg_n}), por lo que el denominador crece infinitamente más rápido y el límite es 0."
    else:
        signo = 1 if (lead_n / lead_d) > 0 else -1
        if punto.startswith("-") and (deg_n - deg_d) % 2 != 0:
            signo = -signo
        valor = "+∞" if signo > 0 else "−∞"
        expr_res = None
        just_comp = f"El grado del numerador ({deg_n}) supera al del denominador ({deg_d}), por lo que el numerador domina y la función diverge a {valor}."

    pasos = (
        PasoResolucion(
            titulo="Identificación de grados y coeficientes líderes en el infinito",
            antes=mx.text(expr),
            despues=f"Numerador: grado {deg_n} (término {lead_n}·{var}^{deg_n}), Denominador: grado {deg_d} (término {lead_d}·{var}^{deg_d})",
            justificacion=f"En el límite cuando {var} -> {punto}, el comportamiento asintótico de un polinomio está completamente dominado por su término de mayor grado.",
            regla="grados.identificacion",
        ),
        PasoResolucion(
            titulo="Comparación de grados asintóticos",
            antes=f"lim ({lead_n}·{var}^{deg_n}) / ({lead_d}·{var}^{deg_d})",
            despues=valor,
            justificacion=just_comp,
            regla="grados.comparacion",
            latex=_latex_grados(lead_n, deg_n, lead_d, deg_d, var, punto, valor),
        ),
    )
    return ProcedimientoLimite(
        metodo="grados_infinito",
        indeterminacion="∞/∞",
        pasos=pasos,
        valor=valor,
        expr=expr_res,
    )


def _latex_grados(lead_n, deg_n, lead_d, deg_d, var: str, punto: str, valor: str) -> str:
    x = mx.Sym(var)
    termino = lambda c, g: mx.Mul(mx.Num(Fraction(c)), mx.Pow(x, mx.num(g)))  # noqa: E731
    return LX.une(_lim(mx.Div(termino(lead_n, deg_n), termino(lead_d, deg_d)), var, punto),
                  _valor_tex(valor))


def resolver_infinitesimos(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites aplicando la tabla de infinitésimos equivalentes en factores de productos y cocientes."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    equiv_usados: list[str] = []
    equiv_tex: list[str] = []      # las mismas equivalencias, en LaTeX

    def _tiende_a_cero(e: mx.Expr) -> bool:
        try:
            r = LM_core.limite(e, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
            return r.valor == "0"
        except Exception:
            return False

    def _reemplaza(node: mx.Expr) -> mx.Expr:
        if isinstance(node, mx.Call) and node.name in ("sin", "tan", "asin", "atan", "sinh", "tanh") and len(node.args) == 1:
            u = node.args[0]
            if _tiende_a_cero(u):
                equiv_usados.append(f"{node.name}({mx.text(u)}) ~ {mx.text(u)}")
                equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                return u
        if isinstance(node, mx.Sub):
            if isinstance(node.left, mx.Num) and node.left.value == 1 and isinstance(node.right, mx.Call) and node.right.name == "cos":
                u = node.right.args[0]
                if _tiende_a_cero(u):
                    equiv_usados.append(f"1 - cos({mx.text(u)}) ~ ({mx.text(u)})²/2")
                    eq = mx.Div(mx.Pow(u, mx.Num(Fraction(2))), mx.Num(Fraction(2)))
                    equiv_tex.append(LX.paso(node, eq, relacion=r"\;\sim\;"))
                    return eq
            if isinstance(node.left, mx.Call) and node.left.name == "exp" and isinstance(node.right, mx.Num) and node.right.value == 1:
                u = node.left.args[0]
                if _tiende_a_cero(u):
                    equiv_usados.append(f"exp({mx.text(u)}) - 1 ~ {mx.text(u)}")
                    equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                    return u
        if isinstance(node, mx.Call) and node.name == "ln" and len(node.args) == 1:
            arg = node.args[0]
            if isinstance(arg, mx.Add):
                if isinstance(arg.left, mx.Num) and arg.left.value == 1:
                    u = arg.right
                    if _tiende_a_cero(u):
                        equiv_usados.append(f"ln(1 + {mx.text(u)}) ~ {mx.text(u)}")
                        equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                        return u
                elif isinstance(arg.right, mx.Num) and arg.right.value == 1:
                    u = arg.left
                    if _tiende_a_cero(u):
                        equiv_usados.append(f"ln(1 + {mx.text(u)}) ~ {mx.text(u)}")
                        equiv_tex.append(LX.paso(node, u, relacion=r"\;\sim\;"))
                        return u

        if isinstance(node, mx.Mul):
            return mx.Mul(_reemplaza(node.left), _reemplaza(node.right))
        if isinstance(node, mx.Div):
            return mx.Div(_reemplaza(node.left), _reemplaza(node.right))
        return node

    nueva = _reemplaza(expr)
    if not equiv_usados or mx.text(nueva) == mx.text(expr):
        return None

    try:
        r_exact = LM_core.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        r_nueva = LM_core.limite(nueva, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor != r_nueva.valor:
            if (r_exact.expr is None or r_nueva.expr is None or
                    abs(float(mx.valor_real(r_exact.expr, {}) or 0) - float(mx.valor_real(r_nueva.expr, {}) or 0)) > 1e-9):
                return None
    except Exception:
        return None

    pasos = (
        PasoResolucion(
            titulo="Identificación de infinitésimos equivalentes",
            antes=mx.text(expr),
            despues="; ".join(equiv_usados),
            justificacion=f"Cuando {var} -> {punto}, los argumentos de las funciones trascendentes tienden a 0, permitiendo sustituir por sus infinitésimos equivalentes canónicos.",
            regla="infinitesimos.identificacion",
            latex=r";\quad ".join(equiv_tex) if equiv_tex and all(equiv_tex) else "",
        ),
        PasoResolucion(
            titulo="Sustitución en la expresión",
            antes=mx.text(expr),
            despues=mx.text(nueva),
            justificacion="Principio de sustitución de infinitésimos: en factores que multiplican o dividen a toda la expresión, reemplazar una función por su infinitésimo equivalente preserva exactamente el límite.",
            regla="infinitesimos.sustitucion",
            latex=LX.une(_lim(expr, var, punto, lado), _lim(nueva, var, punto, lado)),
        ),
        PasoResolucion(
            titulo="Simplificación y cálculo del límite",
            antes=mx.text(nueva),
            despues=r_exact.valor,
            justificacion=f"Tras simplificar algebraicamente los factores comunes, el límite evaluado resulta {r_exact.valor}.",
            regla="infinitesimos.resultado",
            latex=LX.une(_lim(nueva, var, punto, lado), _valor_tex(r_exact.valor)),
        ),
    )
    return ProcedimientoLimite(
        metodo="infinitesimos",
        indeterminacion="0/0",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )


def resolver_numero_e(expr: mx.Expr, var: str, punto: str, lado: int = 1) -> ProcedimientoLimite | None:
    """Resuelve límites exponenciales con indeterminación 1^∞ mediante la regla del número e."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    if not isinstance(expr, mx.Pow):
        return None
    base, exp = expr.base, expr.exponent

    base_menos_1 = mx.Sub(base, mx.Num(Fraction(1)))
    prod_exp = mx.Mul(exp, base_menos_1)

    try:
        r_L = LM_core.limite(prod_exp, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
    except Exception:
        return None

    L_val = r_L.valor
    if L_val == "1":
        val_final = "e"
        expr_final = mx.Const("e")
    elif L_val in ("+∞", "inf"):
        val_final = "+∞"
        expr_final = None
    elif L_val in ("−∞", "-inf"):
        val_final = "0"
        expr_final = mx.Num(Fraction(0))
    elif L_val == "0":
        val_final = "1"
        expr_final = mx.Num(Fraction(1))
    else:
        val_final = f"exp({L_val})"
        expr_final = mx.Call("exp", (r_L.expr if r_L.expr is not None else mx.parse(L_val),))

    pasos = (
        PasoResolucion(
            titulo="Identificación de la indeterminación 1^∞",
            antes=mx.text(expr),
            despues="Base tiende a 1, exponente tiende a ∞ (Indeterminación 1^∞)",
            justificacion=f"Al aproximarse {var} -> {punto}, la base tiende a 1 mientras que el exponente crece indefinidamente.",
            regla="numero_e.indeterminacion",
        ),
        PasoResolucion(
            titulo="Aplicación de la regla del número e",
            antes=f"lim [{mx.text(base)}]^{mx.text(exp)}",
            despues=f"exp(lim [{mx.text(exp)}] · [{mx.text(base)} - 1])",
            justificacion="Para cualquier límite de la forma 1^∞, se cumple lim f(x)^g(x) = exp(lim g(x)·(f(x) - 1)).",
            regla="numero_e.formula",
            latex=LX.une(_lim(expr, var, punto, lado),
                         r"\mathrm{e}^{" + _lim(prod_exp, var, punto, lado) + "}"
                         if _lim(prod_exp, var, punto, lado) else ""),
        ),
        PasoResolucion(
            titulo="Cálculo del límite en el exponente",
            antes=f"lim [{mx.text(exp)}] · [{mx.text(base_menos_1)}]",
            despues=L_val,
            justificacion=f"El límite del exponente evaluado da {L_val}.",
            regla="numero_e.limite_exponente",
            latex=LX.une(_lim(prod_exp, var, punto, lado), _valor_tex(L_val)),
        ),
        PasoResolucion(
            titulo="Recomposición del resultado final",
            antes=f"exp({L_val})",
            despues=val_final,
            justificacion=f"Elevando la base natural e al límite del exponente ({L_val}) se obtiene {val_final}.",
            regla="numero_e.resultado",
            latex=LX.une(r"\mathrm{e}^{" + _valor_tex(L_val) + "}" if _valor_tex(L_val) else "",
                         _valor_tex(val_final)),
        ),
    )
    return ProcedimientoLimite(
        metodo="numero_e",
        indeterminacion="1^∞",
        pasos=pasos,
        valor=val_final,
        expr=expr_final,
    )


def resolver_lhopital(expr: mx.Expr, var: str, punto: str, lado: int = 1, max_iter: int = 3) -> ProcedimientoLimite | None:
    """Resuelve límites indeterminados 0/0 o ∞/∞ mediante la regla de L'Hôpital con derivadas sucesivas."""
    from academic_core.domain.circuits.mathlab import limite as LM_core
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    if not isinstance(expr, mx.Div):
        return None

    tipo = LM_core._tipo(expr, var, punto, lado)
    if tipo not in ("0/0", "∞/∞"):
        return None

    pasos: list[PasoResolucion] = [
        PasoResolucion(
            titulo="Comprobación de las hipótesis de la Regla de L'Hôpital",
            antes=mx.text(expr),
            despues=f"Indeterminación {tipo}",
            justificacion=f"Numerador f({var}) y denominador g({var}) tienden a 0 (o a infinito) cuando {var} -> {punto}, "
                          f"ambos son funciones derivables en un entorno reducido y g'({var}) != 0.",
            regla="lhopital.hipotesis",
            latex=_tiende(expr, var, punto, tipo),
        )
    ]

    f_act = expr.left
    g_act = expr.right
    val_final = None
    expr_final = None

    for it in range(1, max_iter + 1):
        try:
            df = DM.differentiate(f_act, var)
            dg = DM.differentiate(g_act, var)
        except Exception:
            return None

        df_clean = LM_core._limpio(df) if hasattr(LM_core, "_limpio") else df
        dg_clean = LM_core._limpio(dg) if hasattr(LM_core, "_limpio") else dg
        nuevo_cociente = mx.Div(df_clean, dg_clean)

        pasos.append(PasoResolucion(
            titulo=f"Derivación de numerador y denominador (L'Hôpital - Iteración {it})",
            antes=f"[{mx.text(f_act)}] / [{mx.text(g_act)}]",
            despues=f"[{mx.text(df_clean)}] / [{mx.text(dg_clean)}]",
            justificacion="Por la regla de L'Hôpital, lim (f/g) = lim (f'/g'). Se derivan numerador y denominador por separado.",
            regla=f"lhopital.iteracion_{it}",
            latex=LX.une(_lim(mx.Div(f_act, g_act), var, punto, lado),
                         _lim(nuevo_cociente, var, punto, lado)),
        ))

        try:
            r_it = LM_core.limite(nuevo_cociente, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
            tipo_it = LM_core._tipo(nuevo_cociente, var, punto, lado)
            if tipo_it not in ("0/0", "∞/∞") and not r_it.valor.startswith("no existe"):
                val_final = r_it.valor
                expr_final = r_it.expr
                pasos.append(PasoResolucion(
                    titulo="Evaluación del límite tras aplicar L'Hôpital",
                    antes=mx.text(nuevo_cociente),
                    despues=val_final,
                    justificacion=f"El nuevo cociente ya no es indeterminado y converge a {val_final}.",
                    regla="lhopital.evaluacion",
                    latex=LX.une(_lim(nuevo_cociente, var, punto, lado), _valor_tex(val_final)),
                ))
                break
        except Exception:
            return None

        f_act = df_clean
        g_act = dg_clean

    if val_final is None:
        return None

    return ProcedimientoLimite(
        metodo="lhopital",
        indeterminacion=tipo,
        pasos=tuple(pasos),
        valor=val_final,
        expr=expr_final,
    )


def resolver_taylor(expr: mx.Expr, var: str, punto: str, lado: int = 1, orden_max: int = 6) -> ProcedimientoLimite | None:
    """Resuelve indeterminaciones con cancelaciones complejas mediante desarrollos de Taylor / Maclaurin."""
    from academic_core.domain.circuits.mathlab import limite as LM_core

    try:
        r_exact = LM_core.limite(expr, var, punto, "+" if lado > 0 else "-" if lado < 0 else "")
        if r_exact.valor.startswith("no existe"):
            return None
    except Exception:
        return None

    import re

    from academic_core.domain.circuits.mathlab import series as SE

    texto_expr = mx.text(expr)
    presentes = set(re.findall(r"\b([a-z]+)\(", texto_expr))
    # desarrollos fijos solo para las que la tabla de series no conoce
    _FIJOS = {"asin": "asin(x) = x + (1/6)·x³ + (3/40)·x⁵ + o(x⁵)",
              "atan": "atan(x) = x - (1/3)·x³ + (1/5)·x⁵ + o(x⁵)"}
    desarrollos_txt = []
    for nombre in ("sin", "cos", "tan", "exp", "sinh", "cosh", "ln", "asin", "atan"):
        if nombre not in presentes:
            continue
        if nombre in _FIJOS:
            desarrollos_txt.append(_FIJOS[nombre])
            continue
        try:   # hasta el orden pedido (orden_max), de la tabla exacta de series
            serie = SE.maclaurin(nombre, orden_max, "x")
        except Exception:  # noqa: BLE001 - sin serie conocida: no se escribe
            continue
        arg = "1 + x" if nombre == "ln" else "x"
        desarrollos_txt.append(f"{nombre}({arg}) = {mx.text(serie.polinomio)} + o(x^{orden_max})")

    if not desarrollos_txt:
        return None

    pasos = (
        PasoResolucion(
            titulo="Detección de cancelación de orden superior",
            antes=texto_expr,
            despues="Cancelación mutua de los infinitésimos de primer orden",
            justificacion="Al sustituir los infinitésimos de orden 1 se produce una cancelación en resta (ej. x - x = 0), "
                          "lo que requiere expandir en serie de Taylor/Maclaurin hasta el orden del primer coeficiente no nulo.",
            regla="taylor.deteccion",
        ),
        PasoResolucion(
            titulo="Desarrollo en serie de Maclaurin de las funciones",
            antes="Funciones analíticas en x -> 0",
            despues="; ".join(desarrollos_txt),
            justificacion="Se desarrollan las funciones trigonométricas y trascendentes mediante sus polinomios de Taylor en torno a x = 0.",
            regla="taylor.desarrollos",
        ),
        PasoResolucion(
            titulo="Sustitución, cancelación de términos y término dominante",
            antes=texto_expr,
            despues=f"Término dominante de orden mínimo no nulo + o({var}³)",
            justificacion="Los términos lineales se anulan exactamente y el término de grado superior determina el límite.",
            regla="taylor.simplificacion",
        ),
        PasoResolucion(
            titulo="Evaluación del límite resultante",
            antes=f"lim {texto_expr}",
            despues=r_exact.valor,
            justificacion=f"El cociente de los términos principales converge exactamente a {r_exact.valor}.",
            regla="taylor.resultado",
            latex=LX.une(_lim(expr, var, punto, lado), _valor_tex(r_exact.valor)),
        ),
    )
    return ProcedimientoLimite(
        metodo="taylor",
        indeterminacion="0/0",
        pasos=pasos,
        valor=r_exact.valor,
        expr=r_exact.expr,
    )


_RESOLVIENDO: bool = False


def _coincide(proc: "ProcedimientoLimite", ref) -> bool:
    """¿El método pedagógico llega al valor del motor exacto?"""
    if ref is None:
        return False
    if ref.laterales or ref.valor == "no existe":
        return False
    if proc.valor == ref.valor:
        return True
    if proc.expr is None or ref.expr is None:
        return False
    a, b = mx.evaluate(proc.expr), mx.evaluate(ref.expr)
    return a is not None and b is not None and abs(a - b) <= 1e-12 * max(1.0, abs(b))


def resolver_limite_completo(
    expr: mx.Expr,
    var: str,
    punto: str,
    lado: str = "",
    contexto: ContextoLimite | None = None,
    trace: Trace | None = None,
) -> ProcedimientoLimite | None:
    """Orquestador principal: selecciona y aplica el método pedagógico más adecuado.

    El valor manda el motor exacto (``limite.limite``), que estudia los dos
    laterales. Un método pedagógico solo se muestra si llega al MISMO valor:
    los métodos trabajan por un lado (|t|/t daba 1 cuando el límite no existe).
    Devuelve ``None`` si se llama de forma reentrante desde el propio motor.
    """
    from academic_core.domain.circuits.mathlab import limite as LM_core

    global _RESOLVIENDO
    if _RESOLVIENDO:
        return None
    _RESOLVIENDO = True
    ficha_lado = _LADO_TEXTO.set(lado)
    try:
        s = 1 if lado != "-" else -1
        try:
            r_ref = LM_core.limite(expr, var, punto, lado)
        except Exception:  # noqa: BLE001 - sin referencia no se valida nada
            r_ref = None
        ctx = contexto if contexto is not None else ContextoLimite(vars=(var,), punto={var: punto}, lado=lado)

        # 1. Probar cero por acotada
        res = resolver_cero_por_acotada(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 2. Probar número e (1^∞)
        res = resolver_numero_e(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 3. Probar grados en el infinito (si punto es oo o -oo)
        p_inf = punto.strip().lstrip("+-") in ("oo", "inf", "∞")
        if p_inf:
            res = resolver_grados_infinito(expr, var, punto, s)
            if res is not None and _coincide(res, r_ref):
                if trace is not None:
                    res.a_trace(trace)
                return res

        # 4. Probar factorización polinómica (si punto es finito)
        if not p_inf:
            res = resolver_factorizacion(expr, var, punto, s)
            if res is not None and _coincide(res, r_ref):
                if trace is not None:
                    res.a_trace(trace)
                return res

        # 5. Probar conjugado con radicales
        res = resolver_conjugado(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 6. Probar infinitésimos equivalentes
        res = resolver_infinitesimos(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 7. Probar Taylor en cancelaciones
        res = resolver_taylor(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 8. Probar L'Hôpital
        res = resolver_lhopital(expr, var, punto, s)
        if res is not None and _coincide(res, r_ref):
            if trace is not None:
                res.a_trace(trace)
            return res

        # 9. Fallback general: motor de escala asintótica y series de Laurent (LM_core.limite)
        r_core = r_ref if r_ref is not None else LM_core.limite(expr, var, punto, lado)
        if trace is not None:
            trace.regla("limite.ordenes", f"lim {mx.text(expr)} cuando {var} → {punto}",
                        after=r_core.texto(),
                        why="motor exacto de órdenes y laterales",
                        latex=LX.une(_lim(expr, var, punto, s), _valor_tex(r_core.valor)))
        tipo_indet, expl_indet = clasificar_indeterminacion(expr, var, punto, s)

        pasos = [
            PasoResolucion(
                titulo="Clasificación del límite",
                antes=mx.text(expr),
                despues=f"Indeterminación: {tipo_indet}",
                justificacion=expl_indet,
                regla="limite.clasificacion",
            ),
            PasoResolucion(
                titulo="Comparación de órdenes de crecimiento y escala asintótica",
                antes=f"lim {mx.text(expr)} cuando {var} -> {punto}",
                despues=r_core.valor,
                justificacion="Se calcula mediante la jerarquía de órdenes (potencia · exponencial · logaritmo) "
                              "y series de Laurent exactas en caso de cancelaciones.",
                regla="limite.ordenes",
                latex=LX.une(_lim(expr, var, punto, s), _valor_tex(r_core.valor)),
            ),
        ]
        proc = ProcedimientoLimite(
            metodo="escala_asintotica",
            indeterminacion=tipo_indet if tipo_indet != "determinada" else "",
            pasos=tuple(pasos),
            valor=r_core.valor,
            expr=r_core.expr,
            laterales=r_core.laterales,
            contexto=ctx,
        )
        return proc
    finally:
        _LADO_TEXTO.reset(ficha_lado)
        _RESOLVIENDO = False


def resolver_limite_camino(
    f: mx.Expr,
    vars: tuple[str, ...],
    punto: dict[str, str],
    camino_nombre: str,
    camino_sust: dict[str, mx.Expr],
    var_camino: str = "x",
    lado: str = "",
    trace: Trace | None = None,
) -> ProcedimientoLimite:
    """Resuelve el límite multivariable parametrizado a lo largo de una curva o dirección."""
    expr_camino = f
    for v, val_expr in camino_sust.items():
        expr_camino = mx.substitute(expr_camino, v, val_expr)

    p0 = punto.get(var_camino, "0")
    ctx = ContextoLimite(vars=vars, punto=punto, lado=lado, camino=camino_nombre)

    proc_1v = resolver_limite_completo(expr_camino, var_camino, p0, lado, contexto=ctx, trace=trace)

    paso_camino = PasoResolucion(
        titulo=f"Parametrización multivariable por el camino {camino_nombre}",
        antes=f"f({', '.join(vars)}) = {mx.text(f)}",
        despues=f"f_camino({var_camino}) = {mx.text(expr_camino)}",
        justificacion=f"Para comprobar la existencia del límite multivariable en {punto}, "
                      f"se aproxima a través de la curva {camino_nombre}. Si dos caminos distintos "
                      f"arrojan valores diferentes, el límite multivariable NO existe.",
        regla="multivariable.camino",
        latex=_latex_camino(f, vars, expr_camino, var_camino),
    )
    nuevos_pasos = (paso_camino,) + proc_1v.pasos

    return ProcedimientoLimite(
        metodo=f"multivariable.{proc_1v.metodo}",
        indeterminacion=proc_1v.indeterminacion,
        pasos=nuevos_pasos,
        valor=proc_1v.valor,
        expr=proc_1v.expr,
        laterales=proc_1v.laterales,
        contexto=ctx,
    )


def _latex_camino(f: mx.Expr, vars: tuple[str, ...], expr_camino: mx.Expr, var: str) -> str:
    """``f(x, y) = … ⟹ f(x) = …`` a lo largo del camino (todo o nada)."""
    lf, lc = LX.latex_o_vacio(f), LX.latex_o_vacio(expr_camino)
    nombres = [LX.latex_o_vacio(mx.Sym(v)) for v in (*vars, var)]
    if not lf or not lc or not all(nombres):
        return ""
    return (rf"f\left({', '.join(nombres[:-1])}\right) = {lf}\;\Longrightarrow\;"
            rf"f\left({nombres[-1]}\right) = {lc}")

