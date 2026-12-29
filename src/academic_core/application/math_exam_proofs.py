# SPDX-License-Identifier: MIT
"""Demostrador formal y verificador simbólico para exámenes de Matemáticas (fail-closed).

Cubre 4 familias verificables:
1. Catálogo axiomático de 16 teoremas universitarios (Cálculo, Álgebra Lineal, PPE, EDT/Señales, Vectorial).
2. Demostración por inducción matemática con verificación simbólica del caso base y paso inductivo (SymPy).
3. Verificación simbólica de soluciones de EDOs de 1.er y 2.º orden (sustitución exacta en SymPy).
4. Verificación simbólica de identidades (algebraicas, trigonométricas, derivadas d/dx) y desigualdades
   reducibles a suma de cuadrados en SymPy.

Cualquier afirmación falsa o fuera de estas familias falla cerrado (nunca inventa demostraciones).
"""

from __future__ import annotations

import re

from academic_core.application.exam_solver import ExamPartResult, ExamQuantity, ExamStep

_SUP_MAP = str.maketrans({"²": "**2", "³": "**3", "⁴": "**4", "·": "*", "−": "-", "^": "**"})


def _to_ascii_expr(s: str) -> str:
    return s.translate(_SUP_MAP).strip()


_PROOF_VERB_RE = re.compile(
    r"(?i)\b(?:demuestra|demostreu|demostrar|prueba\s+que|prova\s+que|verifica\s+la\s+identidad|"
    r"comprueba\s+que|comproveu\s+que|enuncia\s+y\s+demuestra|justifica\s+que)\b"
)

# 6 teoremas axiomáticos de Cálculo Vectorial (Pau Martín 2022) ya presentes en domain/
_VECTOR_THEOREM_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(?:schwarz|clairaut|derivad[ae]s\s+creuad[ae]s|derivadas\s+cruzadas)\b"), "schwarz"),
    (re.compile(r"(?i)\b(?:multiplicador(?:e?s)?\s+de\s+lagrange|teorema\s+5\.?17)\b"), "lagrange_teorema_5_17"),
    (re.compile(r"(?i)\b(?:funci[oó]n?\s+inversa|teorema\s+de\s+la\s+inversa)\b"), "funcion_inversa"),
    (re.compile(r"(?i)\b(?:funci[oó]n?\s+impl[ií]cita|teorema\s+de\s+la\s+impl[ií]cita)\b"), "funcion_implicita"),
    (re.compile(r"(?i)\b(?:prop(?:osici[oó]n?)?\s*3\.?15|parcial(?:e?s)?\s+cont[ií]nu[ae]s.*diferenciab)\b"), "prop_3_15"),
    (re.compile(r"(?i)\b(?:prop(?:osici[oó]n?)?\s*5\.?15|criteri(?:o)?\s+de\s+la\s+hessiana|hessiana\s+definida\s+positiva)\b"), "prop_5_15_hessiana"),
)

# 10 teoremas universitarios clásicos adicionales (Cálculo 1D, Álgebra Lineal, PPE, EDT/Señales, Vectorial)
_EXTRA_THEOREMS: tuple[tuple[re.Pattern[str], str, str, tuple[str, ...], str], ...] = (
    (
        re.compile(r"(?i)\bteorema\s+de\s+rolle\b"),
        "Teorema de Rolle",
        "Si f es continua en [a, b], derivable en (a, b) y f(a) = f(b), existe c ∈ (a, b) tal que f'(c) = 0.",
        (
            "Por el teorema de Weierstrass, f alcanza un máximo M y un mínimo m absolutos en el compacto [a, b].",
            "Si M = m, entonces f es constante en [a, b] y f'(c) = 0 para todo c ∈ (a, b).",
            "Si M > m, como f(a) = f(b), al menos uno de los extremos absolutos se alcanza en un punto interior c ∈ (a, b).",
            "Por el teorema de Fermat para extremos interiores en un punto donde f es derivable, necesariamente f'(c) = 0.",
        ),
        "Q.E.D. Existe c ∈ (a, b) con f'(c) = 0.",
    ),
    (
        re.compile(r"(?i)\b(?:teorema\s+del\s+valor\s+med(?:io|i)|teorema\s+de\s+lagrange\s+1d|valor\s+mitj[aà])\b"),
        "Teorema del Valor Medio (Lagrange 1D)",
        "Si f es continua en [a, b] y derivable en (a, b), existe c ∈ (a, b) tal que f'(c) = (f(b) − f(a)) / (b − a).",
        (
            "Definimos la función auxiliar g(x) = f(x) − f(a) − [(f(b) − f(a)) / (b − a)]·(x − a).",
            "g es continua en [a, b] y derivable en (a, b) por ser combinación de f y un polinomio lineal.",
            "Evaluamos en los extremos: g(a) = 0 y g(b) = f(b) − f(a) − (f(b) − f(a)) = 0, luego g(a) = g(b).",
            "Por el Teorema de Rolle, existe c ∈ (a, b) tal que g'(c) = 0, es decir, f'(c) − (f(b) − f(a))/(b − a) = 0.",
        ),
        "Q.E.D. f'(c) = (f(b) − f(a)) / (b − a).",
    ),
    (
        re.compile(r"(?i)\b(?:teorema\s+fundamental\s+del\s+c[aàá]lcul(?:o)?|regla\s+de\s+barrow)\b"),
        "Teorema Fundamental del Cálculo",
        "Si f es continua en [a, b] y F(x) = ∫_a^x f(t) dt, entonces F es derivable en (a, b) y F'(x) = f(x).",
        (
            "Para h ≠ 0 pequeño, el cociente incremental es [F(x+h) − F(x)] / h = (1/h) ∫_x^{x+h} f(t) dt.",
            "Por el teorema del valor medio integral (f continua), existe c_h entre x y x+h tal que ∫_x^{x+h} f(t) dt = f(c_h)·h.",
            "Dividiendo por h se obtiene [F(x+h) − F(x)] / h = f(c_h).",
            "Al tomar h → 0, c_h → x y por continuidad de f resulta F'(x) = lim_{h→0} f(c_h) = f(x).",
        ),
        "Q.E.D. F'(x) = f(x) y ∫_a^b f(t) dt = G(b) − G(a) para toda primitiva G.",
    ),
    (
        re.compile(r"(?i)\b(?:desigualdad|desigualtat)\s+de\s+cauchy\s*-?\s*schwarz\b|\bcauchy\s*-?\s*schwarz\b"),
        "Desigualdad de Cauchy-Schwarz",
        "En un espacio prehilbertiano real, |⟨u, v⟩| ≤ ||u||·||v|| para todos u, v.",
        (
            "Si v = 0 ambos miembros son 0 y la desigualdad se cumple trivialmente.",
            "Si v ≠ 0, para todo λ ∈ ℝ consideramos p(λ) = ||u + λv||² = ||v||²·λ² + 2⟨u, v⟩·λ + ||u||² ≥ 0.",
            "Como p(λ) es un polinomio cuadrático en λ siempre no negativo con ||v||² > 0, su discriminante cumple Δ ≤ 0.",
            "Es decir, (2⟨u, v⟩)² − 4||v||²·||u||² ≤ 0 ⇒ ⟨u, v⟩² ≤ ||u||²·||v||², y tomando raíz cuadrada |⟨u, v⟩| ≤ ||u||·||v||.",
        ),
        "Q.E.D. |⟨u, v⟩| ≤ ||u||·||v|| (igualdad sii u y v son linealmente dependientes).",
    ),
    (
        re.compile(r"(?i)\b(?:rango\s*-?\s*nulidad|rang\s*-?\s*nul·litat|teorema\s+de\s+la\s+dimensi[oó]n?)\b"),
        "Teorema de Rango-Nulidad (Teorema de la Dimensión)",
        "Si T: V → W es lineal y dim(V) = n < ∞, entonces dim(V) = dim(ker T) + dim(Im T).",
        (
            "Sea {u_1, …, u_k} una base de ker(T) (k = dim ker T).",
            "Completamos a una base de V: {u_1, …, u_k, v_1, …, v_r} con k + r = n.",
            "Afirmamos que B = {T(v_1), …, T(v_r)} es base de Im(T): genera Im(T) porque T(u_i) = 0 para todo i.",
            "Es linealmente independiente: si ∑ c_j T(v_j) = 0 ⇒ T(∑ c_j v_j) = 0 ⇒ ∑ c_j v_j ∈ ker(T) ⇒ ∑ c_j v_j = ∑ d_i u_i ⇒ todos c_j = 0 por independencia de la base de V.",
            "Luego dim(Im T) = r y dim(ker T) + dim(Im T) = k + r = n = dim(V).",
        ),
        "Q.E.D. dim(V) = dim(ker T) + dim(Im T).",
    ),
    (
        re.compile(r"(?i)\b(?:desigualdad|desigualtat)\s+de\s+markov\b"),
        "Desigualdad de Markov",
        "Si X ≥ 0 es una variable aleatoria con E[X] < ∞ y a > 0, entonces P(X ≥ a) ≤ E[X] / a.",
        (
            "Definimos la variable indicadora I_{X ≥ a}, que vale 1 si X ≥ a y 0 si X < a.",
            "Como X ≥ 0, se cumple puntualmente la desigualdad a · I_{X ≥ a} ≤ X.",
            "Tomando esperanza en ambos lados (por monotonía y linealidad): a · E[I_{X ≥ a}] ≤ E[X].",
            "Como E[I_{X ≥ a}] = P(X ≥ a) y a > 0, dividimos por a: P(X ≥ a) ≤ E[X] / a.",
        ),
        "Q.E.D. P(X ≥ a) ≤ E[X] / a.",
    ),
    (
        re.compile(r"(?i)\b(?:desigualdad|desigualtat)\s+de\s+chebyshev\b|\btxebixev\b"),
        "Desigualdad de Chebyshev",
        "Si X tiene media μ y varianza finita σ², para todo ε > 0 se cumple P(|X − μ| ≥ ε) ≤ σ² / ε².",
        (
            "Definimos la variable no negativa Y = (X − μ)² ≥ 0, cuya esperanza es E[Y] = Var(X) = σ².",
            "El suceso {|X − μ| ≥ ε} equivale exactamente a {Y ≥ ε²} al ser ε > 0.",
            "Aplicando la Desigualdad de Markov a Y con umbral a = ε² > 0: P(Y ≥ ε²) ≤ E[Y] / ε².",
            "Sustituyendo E[Y] = σ² se obtiene P(|X − μ| ≥ ε) ≤ σ² / ε².",
        ),
        "Q.E.D. P(|X − μ| ≥ ε) ≤ σ² / ε².",
    ),
    (
        re.compile(r"(?i)\bteorema\s+de\s+bayes\b"),
        "Teorema de Bayes",
        "Si P(B) > 0, entonces P(A|B) = P(B|A)·P(A) / P(B).",
        (
            "Por definición de probabilidad condicionada: P(A ∩ B) = P(A|B)·P(B) y también P(A ∩ B) = P(B|A)·P(A).",
            "Igualando ambas expresiones de P(A ∩ B): P(A|B)·P(B) = P(B|A)·P(A).",
            "Como P(B) > 0, dividimos ambos miembros por P(B): P(A|B) = P(B|A)·P(A) / P(B).",
            "Si {A_i} forma una partición del espacio muestral, P(B) = ∑_i P(B|A_i)·P(A_i) por probabilidad total.",
        ),
        "Q.E.D. P(A|B) = P(B|A)·P(A) / P(B).",
    ),
    (
        re.compile(r"(?i)\blinealidad\s+de\s+la\s+transformada\s+de\s+(?:laplace|fourier)\b"),
        "Linealidad de la Transformada de Laplace / Fourier",
        "T{α·f(t) + β·g(t)} = α·T{f(t)} + β·T{g(t)} para constantes α, β ∈ ℂ.",
        (
            "Por definición integral: T{αf + βg}(s) = ∫ [α·f(t) + β·g(t)] · K(s, t) dt (con núcleo K(s,t) = e^{−st} o e^{−jωt}).",
            "Por linealidad del producto escalar e integral convergente en la región de convergencia común ROC(f) ∩ ROC(g):",
            "∫ [α·f(t)K(s,t) + β·g(t)K(s,t)] dt = α ∫ f(t)K(s,t) dt + β ∫ g(t)K(s,t) dt.",
            "Reconociendo cada integral como T{f} y T{g}, resulta α·T{f} + β·T{g}.",
        ),
        "Q.E.D. La transformada es un operador lineal en ROC(f) ∩ ROC(g).",
    ),
    (
        re.compile(r"(?i)\bteorema\s+de\s+(?:gauss\s*-?\s*ostrogradski|la\s+divergencia|green)\b"),
        "Teorema de la Divergencia (Gauss-Ostrogradski) / Green",
        "El flujo saliente de un campo C¹ F a través de ∂Ω coincide con la integral de div(F) sobre Ω: ∬_{∂Ω} F·n dS = ∭_Ω (∇·F) dV.",
        (
            "Descomponemos F = (P, Q, R) y probamos la identidad por componentes en una región elemental x-, y-, z-simple.",
            "Para la componente R(x,y,z) k̂, integrando ∂R/∂z respecto de z entre z_1(x,y) y z_2(x,y) por el Teorema Fundamental del Cálculo:",
            "∭_Ω (∂R/∂z) dV = ∬_D [R(x,y,z_2) − R(x,y,z_1)] dx dy = ∬_{S_sup} R k̂·n dS + ∬_{S_inf} R k̂·n dS = ∬_{∂Ω} R k̂·n dS.",
            "Análogamente para ∂P/∂x y ∂Q/∂y, y sumando las tres componentes resulta ∭_Ω (∇·F) dV = ∬_{∂Ω} F·n dS.",
        ),
        "Q.E.D. ∬_{∂Ω} F·n dS = ∭_Ω (∇·F) dV (en 2D se reduce al Teorema de Green).",
    ),
)


def _try_induction_proof(asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Demuestra por inducción sumatorios cerrados: sum(a(k), k=k0..n) = F(n), verificando caso base y paso inductivo en SymPy."""
    if not re.search(r"(?i)\binducci[oó]n?\b", asks):
        return None
    m = re.search(
        r"(?i)(?:sum|∑)\s*\(\s*([^,]+?)\s*,\s*([a-z])\s*=\s*(\d+)\s*\.\.\s*([a-z])\s*\)\s*=\s*([^.;?\n]+)",
        asks,
    )
    if not m:
        return None

    import sympy as sp

    term_raw, idx_name, k0_str, n_name, rhs_raw = m[1].strip(), m[2], m[3], m[4], m[5].strip()
    src = f"apartado {label})" if label else "inducción"
    try:
        k = sp.Symbol(idx_name, integer=True)
        n = sp.Symbol(n_name, integer=True)
        k0 = int(k0_str)
        a_k = sp.sympify(_to_ascii_expr(term_raw), locals={idx_name: k, n_name: n})
        F_n = sp.sympify(_to_ascii_expr(rhs_raw), locals={idx_name: k, n_name: n})

        lhs_base = sp.simplify(a_k.subs(k, k0))
        rhs_base = sp.simplify(F_n.subs(n, k0))
        base_diff = sp.simplify(lhs_base - rhs_base)

        a_next = a_k.subs(k, n + 1)
        ind_lhs = sp.expand(F_n + a_next)
        ind_rhs = sp.expand(F_n.subs(n, n + 1))
        ind_diff = sp.simplify(sp.together(ind_lhs - ind_rhs))

        if base_diff != 0 or ind_diff != 0:
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths", inherited=inherited,
                error=f"Inducción no verificada (residuo base={base_diff}, residuo inductivo={ind_diff}).",
            )

        steps = (
            ExamStep(
                title=f"1. Caso base ({n_name} = {k0})",
                formula=f"a({k0}) = F({k0})",
                substitution=f"LHS = {lhs_base}, RHS = {rhs_base}",
                result=f"Verificado: {lhs_base} = {rhs_base}",
                source=src,
            ),
            ExamStep(
                title=f"2. Hipótesis de inducción (para {n_name})",
                formula=f"∑_{{{idx_name}={k0}}}^{n_name} ({term_raw}) = {rhs_raw}",
                result="Asumida cierta para n.",
                source=src,
            ),
            ExamStep(
                title=f"3. Paso inductivo ({n_name} → {n_name} + 1)",
                formula=f"F({n_name}) + a({n_name}+1) = F({n_name}+1)",
                substitution=f"({F_n}) + ({a_next}) = {F_n.subs(n, n + 1)}",
                result="Diferencia simbólica = 0 (Q.E.D.)",
                source=src,
            ),
        )
        return ExamPartResult(
            label=label, asks=asks, solved=True, domain="maths",
            summary=f"Demostrado por inducción (caso base {n_name}={k0} y paso {n_name}→{n_name}+1 verificados simbólicamente, Q.E.D.)",
            values=(ExamQuantity("induccion", "Inducción", "Q.E.D.", source=src),),
            steps=steps, inherited=inherited,
        )
    except Exception:  # noqa: BLE001
        return None


def _try_ode_solution_proof(asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Verifica simbólicamente si y(x) = ... es solución de una EDO de 1.er o 2.º orden (fail-closed)."""
    m = re.search(
        r"(?i)y\s*\(\s*([xt])\s*\)\s*=\s*([^,.;?\n]+?)\s+es\s+soluci[oó]n?\s+de\s+(?:la\s+edo\s+)?([^.;?\n]+?)\s*=\s*([^.;?\n]+)",
        asks,
    )
    if not m:
        return None

    import sympy as sp

    var_name, y_raw, ode_lhs_raw, ode_rhs_raw = m[1], m[2].strip(), m[3].strip(), m[4].strip()
    src = f"apartado {label})" if label else "demostrador EDO"
    try:
        v = sp.Symbol(var_name)
        y_expr = sp.sympify(_to_ascii_expr(y_raw), locals={var_name: v})
        yp_expr = sp.diff(y_expr, v)
        ypp_expr = sp.diff(yp_expr, v)

        def _prep_ode(s: str) -> str:
            t = _to_ascii_expr(s)
            t = re.sub(r"y''", "YPP", t)
            t = re.sub(r"y'", "YP", t)
            t = re.sub(r"\by\s*\(\s*" + re.escape(var_name) + r"\s*\)", "Y0", t)
            t = re.sub(r"\by\b", "Y0", t)
            return t

        loc = {var_name: v, "Y0": y_expr, "YP": yp_expr, "YPP": ypp_expr}
        lhs_val = sp.sympify(_prep_ode(ode_lhs_raw), locals=loc)
        rhs_val = sp.sympify(_prep_ode(ode_rhs_raw), locals=loc)
        diff = sp.simplify(sp.trigsimp(sp.expand(lhs_val - rhs_val)))

        if diff != 0:
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths", inherited=inherited,
                error=f"y({var_name}) = {y_raw} NO satisface la EDO (residuo: {diff} ≠ 0).",
            )

        steps = (
            ExamStep(title="Derivadas simbólicas", formula=f"y({var_name}) = {y_expr}", substitution=f"y' = {yp_expr}; y'' = {ypp_expr}", result="Calculadas", source=src),
            ExamStep(title="Sustitución en la EDO", formula=f"{ode_lhs_raw} = {ode_rhs_raw}", substitution=f"LHS − RHS = ({lhs_val}) − ({rhs_val})", result="0 (solución verificada, Q.E.D.)", source=src),
        )
        return ExamPartResult(
            label=label, asks=asks, solved=True, domain="maths",
            summary=f"Verificado simbólicamente: y({var_name}) = {y_raw} satisface {ode_lhs_raw} = {ode_rhs_raw} (Q.E.D.)",
            values=(ExamQuantity("edo_proof", "Residuo EDO", "0 (Q.E.D.)", source=src),),
            steps=steps, inherited=inherited,
        )
    except Exception:  # noqa: BLE001
        return None


def _try_derivative_or_inequality_proof(asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Verifica derivadas d/dx(f) = g o desigualdades reducibles a suma de cuadrados LHS >= RHS (fail-closed)."""
    import sympy as sp

    src = f"apartado {label})" if label else "demostrador"

    # 1) Derivada explícita: "Demuestra que d/dx(sin(x)*x) = ..."
    m_d = re.search(r"(?i)d\s*/\s*d([a-z])\s*\(\s*(.+?)\s*\)\s*=\s*([^.;?\n]+)", asks)
    if m_d:
        v_name, expr_raw, rhs_raw = m_d[1], m_d[2].strip(), m_d[3].strip()
        try:
            v = sp.Symbol(v_name)
            computed = sp.diff(sp.sympify(_to_ascii_expr(expr_raw), locals={v_name: v}), v)
            rhs = sp.sympify(_to_ascii_expr(rhs_raw), locals={v_name: v})
            diff = sp.simplify(sp.trigsimp(sp.expand(computed - rhs)))
            if diff == 0:
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"Derivada verificada simbólicamente: d/d{v_name}({expr_raw}) = {rhs_raw} (Q.E.D.)",
                    values=(ExamQuantity("derivada", "d/dx − RHS", "0 (Q.E.D.)", source=src),),
                    steps=(
                        ExamStep(title="Derivación simbólica", formula=f"d/d{v_name}({expr_raw})", result=str(computed), source=src),
                        ExamStep(title="Comparación con el segundo miembro", formula=f"({computed}) − ({rhs})", result="0 (Q.E.D.)", source=src),
                    ),
                    inherited=inherited,
                )
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths", inherited=inherited,
                error=f"Derivada no coincide (obtenido {computed}, diferencia residual: {diff} ≠ 0).",
            )
        except Exception:  # noqa: BLE001
            return None

    # 2) Desigualdad algebraica por cuadrado perfecto: "Demuestra que a^2 + b^2 >= 2*a*b"
    m_in = re.search(r"(?i)(?:demuestra|demostreu|prueba|prova|comprueba)\s+(?:que\s+)?([^.;?\n]+?)\s*(>=|≥)\s*([^.;?\n]+)", asks)
    if m_in:
        lhs_raw, rhs_raw = m_in[1].strip(), m_in[3].strip()
        try:
            lhs = sp.sympify(_to_ascii_expr(lhs_raw))
            rhs = sp.sympify(_to_ascii_expr(rhs_raw))
            diff = sp.factor(sp.expand(lhs - rhs))
            # Comprobar si diff es un cuadrado par con coeficiente positivo (p. ej. (a - b)**2 o c*(...)**2)
            coeff, rest = diff.as_coeff_Mul()
            is_nonneg_sq = (
                (diff.is_Pow and diff.exp.is_integer and int(diff.exp) % 2 == 0 and int(diff.exp) > 0)
                or (coeff.is_number and float(coeff) > 0 and rest.is_Pow and rest.exp.is_integer and int(rest.exp) % 2 == 0)
                or (diff.is_number and float(diff) >= 0)
            )
            if is_nonneg_sq:
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"Desigualdad demostrada: {lhs_raw} − ({rhs_raw}) = {diff} ≥ 0 (Q.E.D.)",
                    values=(ExamQuantity("desigualdad", "LHS − RHS", f"{diff} ≥ 0", source=src),),
                    steps=(
                        ExamStep(title="Trasladar al primer miembro", formula=f"({lhs_raw}) − ({rhs_raw}) ≥ 0", result=str(sp.expand(lhs - rhs)), source=src),
                        ExamStep(title="Factorización en cuadrado no negativo", formula=f"{diff} ≥ 0", result="Todo cuadrado real es ≥ 0 (Q.E.D.)", source=src),
                    ),
                    inherited=inherited,
                )
        except Exception:  # noqa: BLE001
            return None
    return None


def try_formal_proof_or_identity(asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Punto de entrada unificado para demostraciones formales y verificaciones simbólicas (fail-closed)."""
    if not _PROOF_VERB_RE.search(asks):
        return None
    src = f"apartado {label})" if label else "demostrador"

    # 1) Inducción matemática con verificación simbólica
    if (res := _try_induction_proof(asks, label, inherited)) is not None:
        return res

    # 2) Verificación de solución de EDO
    if (res := _try_ode_solution_proof(asks, label, inherited)) is not None:
        return res

    # 3) Derivada simbólica o desigualdad reducible a cuadrado perfecto
    if (res := _try_derivative_or_inequality_proof(asks, label, inherited)) is not None:
        return res

    # 4) Catálogo axiomático de Cálculo Vectorial (6 teoremas Pau Martín 2022)
    for pat, th_id in _VECTOR_THEOREM_MAP:
        if pat.search(asks):
            from academic_core.domain.circuits.mathlab.demostraciones_axiomaticas import demostracion_teorema

            dem = demostracion_teorema(th_id)
            steps = [ExamStep(title="Enunciado y lemas previos", formula=dem.enunciado, result="; ".join(dem.lemas_previos), source=src)]
            for idx, paso in enumerate(dem.pasos, start=1):
                steps.append(ExamStep(title=f"Paso axiomático {idx}", result=paso, source=src))
            steps.append(ExamStep(title="Conclusión", result=dem.conclusion, source=src))
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="maths",
                summary=f"{dem.nombre} — {dem.conclusion}",
                values=(ExamQuantity("teorema", dem.nombre, dem.conclusion, source=src),),
                steps=tuple(steps), inherited=inherited,
            )

    # 5) Catálogo ampliado de 10 teoremas universitarios clásicos
    for pat, title, stmt, pasos, concl in _EXTRA_THEOREMS:
        if pat.search(asks):
            steps = [ExamStep(title="Enunciado", formula=stmt, result="", source=src)]
            for idx, paso in enumerate(pasos, start=1):
                steps.append(ExamStep(title=f"Paso {idx}", result=paso, source=src))
            steps.append(ExamStep(title="Conclusión", result=concl, source=src))
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="maths",
                summary=f"{title} — {concl}",
                values=(ExamQuantity("teorema", title, concl, source=src),),
                steps=tuple(steps), inherited=inherited,
            )

    # 6) Verificación simbólica de identidad exacta: "Demuestra que <LHS> = <RHS>"
    m_id = re.search(
        r"(?i)(?:demuestra|demostreu|prueba|prova|comprueba|comproveu|verifica)\s+(?:la\s+identidad\s+)?(?:que\s+)?([^.;?\n]+?)\s*=\s*([^.;?\n]+)",
        asks,
    )
    if m_id:
        import sympy as sp

        lhs_raw, rhs_raw = m_id[1].strip(), m_id[2].strip()
        try:
            lhs = sp.sympify(_to_ascii_expr(lhs_raw))
            rhs = sp.sympify(_to_ascii_expr(rhs_raw))
            diff = sp.simplify(sp.trigsimp(sp.expand(lhs - rhs)))
            if diff != 0:
                diff = sp.simplify(sp.cancel(sp.together(lhs - rhs)))
            if diff == 0:
                steps = (
                    ExamStep(title="Planteamiento de la identidad", formula=f"{lhs_raw} = {rhs_raw}", result=f"Diferencia: ({lhs}) − ({rhs})", source=src),
                    ExamStep(title="Simplificación simbólica exacta (SymPy)", formula="simplify(trigsimp(expand(LHS − RHS)))", result="0 (identidad verificada)", source=src),
                )
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"Identidad verificada simbólicamente: {lhs_raw} = {rhs_raw} (LHS − RHS = 0)",
                    values=(ExamQuantity("identidad", "LHS − RHS", "0 (Q.E.D.)", source=src),),
                    steps=steps, inherited=inherited,
                )
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths", inherited=inherited,
                error=f"Identidad no verificada simbólicamente (diferencia residual: {diff} ≠ 0).",
            )
        except Exception:  # noqa: BLE001
            return None
    return None


__all__ = ["try_formal_proof_or_identity"]
