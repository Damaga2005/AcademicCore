# SPDX-License-Identifier: MIT
"""Calculadoras de serie y taylor, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_series.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: serie, taylor.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
    _real_exacto,
    _una_variable,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _suma_uno_a_uno(peticion: C.Peticion, termino, k: str, a: int, N: int) -> C.Resultado:
    """1 + 1/4 + … + 1/100: sin fórmula cerrada, pero con fin; se suma con fracciones, y si no son fracciones, con decimales."""
    import math as _m

    trace = Trace()
    trace.metodo("suma.directa", "Se suman los términos uno a uno", why="no hay una fórmula cerrada para este término, pero son un número finito")
    exactos, valores = [], []
    for i in range(a, N + 1):
        t = mvexpr_walk.substitute(termino, k, expresiones_ast.Num(Fraction(i)))
        valor = mvexpr_evaluacion_especiales.valor_real(t, {})
        if valor is None or mvexpr_walk.variables(t):
            raise C.error("BAD_INPUT", f"el término no tiene valor en {k} = {i}")
        valores.append(valor)
        exactos.append(mvexpr_valor_exacto.exact_value(t))
    for i in range(min(3, len(valores))):
        trace.regla("suma.termino", f"{k} = {a + i}: {exactos[i] if exactos[i] is not None else format(valores[i], '.10g')}")
    aprox = _m.fsum(valores)
    if all(isinstance(x, Fraction) for x in exactos):
        total = sum(exactos, Fraction(0))
        if max(len(str(total.numerator)), len(str(total.denominator))) <= 25:
            bien = abs(float(total) - aprox) <= 1e-9 * max(1.0, abs(aprox))
            return _finalizar(peticion, trace, expresiones_ast.Num(total), aproximado=aprox, sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "la misma suma con decimales", f"{aprox:.10g}"))
    return _finalizar(peticion, trace, f"≈ {aprox:.12g}", aproximado=aprox, sello=V.Seal(V.NUMERIC_ONLY, "suma con decimales", f"{N - a + 1} términos"))


def _suma_letras(peticion: C.Peticion, termino, k: str, a: int, N) -> C.Resultado:
    """Σ rᵏ = (rⁿ⁺¹ − 1)/(r − 1); ``N`` None es infinito."""
    from academic_core.domain.circuits.mathlab import suma_con_letras as SL

    trace = Trace()
    trace.metodo("suma.letras", "las demás letras son números fijos", why="el índice es lo único que cambia de un término a otro")
    r, condiciones = SL.suma(termino, k, a, N, trace)
    bien = SL.comprueba(termino, k, a, N, r)
    trace.verificacion("suma.a_mano", "sumando uno a uno, con números en las letras, sale lo mismo" if bien else "sumando uno a uno no sale lo mismo")
    return _finalizar(peticion, trace, r, aproximado=None, avisos=tuple(condiciones),
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "sumando uno a uno con números en las letras", ""))


def _suma_finita(peticion: C.Peticion, e: dict) -> C.Resultado:
    """Σ_{k=a}^{N} P(k)·rᵏ en forma cerrada (Σk² = N(N+1)(2N+1)/6, Σk·2ᵏ…).

    Se busca la antidiferencia F(k) = Q(k)·rᵏ con F(k+1) − F(k) = P(k)·rᵏ: Q tiene el
    grado de P (r ≠ 1) o uno más (r = 1), y sus coeficientes salen de un sistema
    lineal exacto. Σ = F(N + 1) − F(a). Se comprueba sumando de verdad para N
    pequeños (auditoría 2026-10-12: no había sumatorios simbólicos)."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import raices as RZ
    from academic_core.domain.circuits.mathlab import convergencia_base

    k = str(e.get("var") or ("k" if "k" in str(e["termino"]) else "n"))
    termino = _expr(str(e["termino"]))
    a = _real_exacto(e.get("desde", e.get("n0", 1)), "el índice inicial")
    av = mvexpr_valor_exacto.exact_value(a)
    if not isinstance(av, Fraction) or av.denominator != 1:
        raise C.error("BAD_INPUT", "el índice inicial tiene que ser un entero")
    N = _expr(str(e.get("hasta", "n")))
    if mvexpr_walk.variables(termino) - {k}:
        return _suma_letras(peticion, termino, k, int(av), N)
    trace = Trace()
    trace.metodo("suma.antidiferencia", "antidiferencia: F(k + 1) − F(k) = término",
                 why="es el análogo discreto de la primitiva: con ella la suma es "
                     "telescópica, Σ = F(N + 1) − F(a)")
    T = convergencia_base.Termino(termino, (), k)
    try:
        lim = LM_limite_cociente(T)
    except Exception:  # noqa: BLE001
        lim = None
    r = lim if isinstance(lim, Fraction) and lim != 0 else Fraction(1)
    # P(k) = término / rᵏ: polinomio en k
    Pk = multiple_integrando._limpio(expresiones_ast.Div(termino, expresiones_ast.Pow(expresiones_ast.Num(r), expresiones_ast.Sym(k)))) if r != 1 else termino
    coefs = RZ._polinomio_de(Pk, k)
    if coefs is None:
        fin = mvexpr_valor_exacto.exact_value(N)
        if isinstance(fin, Fraction) and fin.denominator == 1 and 0 <= fin - av <= 1000:
            return _suma_uno_a_uno(peticion, termino, k, int(av), int(fin))
        if (cancela := _suma_que_se_cancela(peticion, termino, k, int(av), N)) is not None:
            return cancela
        raise C.unsupported(f"{C.NO_EXACT}: solo términos polinomio·rᵏ (con r racional)")
    coefs = RZ._recorta([Fraction(c) for c in coefs]) or [Fraction(0)]
    d = len(coefs) - 1
    m = d + 1 if r == 1 else d          # grado de Q
    # incógnitas q_0..q_m; r·Q(k+1) − Q(k) = P(k), coeficiente a coeficiente
    from math import comb

    filas = []
    for grado in range(m + 1):
        fila = []
        for j in range(m + 1):
            # coef. de k^grado en r·(k+1)^j − k^j
            c = r * comb(j, grado) if grado <= j else Fraction(0)
            if j == grado:
                c -= 1
            fila.append(c)
        filas.append(fila)
    objetivo = [coefs[g] if g <= d else Fraction(0) for g in range(m + 1)]
    if r == 1:
        # Q(0) = 0 fija la constante libre: se quita la incógnita q_0
        filas = [f[1:] for f in filas]
        Q = L.cuerpo("Q")
        sol = L.resolver_sistema(L.matriz([[str(x) for x in f] for f in filas], Q),
                                 [Fraction(x) for x in objetivo], Q, Trace())
        q = [Fraction(0)] + list(sol.particular)
    else:
        Q = L.cuerpo("Q")
        sol = L.resolver_sistema(L.matriz([[str(x) for x in f] for f in filas], Q),
                                 [Fraction(x) for x in objetivo], Q, Trace())
        q = list(sol.particular)
    def F(x: expresiones_ast.Expr) -> expresiones_ast.Expr:
        poli: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
        for j, c in enumerate(q):
            if c:
                poli = expresiones_ast.Add(poli, expresiones_ast.Mul(expresiones_ast.Num(c), expresiones_ast.Pow(x, expresiones_ast.Num(Fraction(j)))))
        return poli if r == 1 else expresiones_ast.Mul(poli, expresiones_ast.Pow(expresiones_ast.Num(r), x))
    suma = multiple_integrando._limpio(expresiones_ast.Sub(F(expresiones_ast.Add(N, expresiones_ast.Num(Fraction(1)))), F(a)))
    try:
        if r == 1 and len(mvexpr_walk.variables(suma)) == 1:
            v = next(iter(mvexpr_walk.variables(suma)))
            fact = _factoriza_texto(suma, v)
            if fact is not None:
                suma = fact
    except Exception:  # noqa: BLE001
        pass
    trace.regla("suma.antidiferencia", f"F({k}) = {mvexpr_presentacion.text(multiple_integrando._limpio(F(expresiones_ast.Sym(k))))}; "
                f"Σ = F(N + 1) − F({av}) = {mvexpr_presentacion.pretty(suma)}")
    # segundo camino: sumar de verdad
    bien = 0
    libres = mvexpr_walk.variables(N)
    for prueba in range(int(av), int(av) + 8):
        env = {v: Fraction(prueba) for v in libres}
        Nv = mvexpr_valor_exacto.exact_value(multiple_integrando._limpio(mvexpr_walk.substitute(N, next(iter(libres)), expresiones_ast.Num(Fraction(prueba)))) if libres else N)
        if not isinstance(Nv, Fraction):
            continue
        directa = Fraction(0)
        for j in range(int(av), int(Nv) + 1):
            directa += Fraction(mvexpr_valor_exacto.exact_value(multiple_integrando._limpio(mvexpr_walk.substitute(termino, k, expresiones_ast.Num(Fraction(j))))))
        cerrada = suma
        for v_, val in env.items():
            cerrada = mvexpr_walk.substitute(cerrada, v_, expresiones_ast.Num(val))
        cv = mvexpr_valor_exacto.exact_value(multiple_integrando._limpio(cerrada))
        if cv is None or Fraction(cv) != directa:
            return _finalizar(peticion, trace, mvexpr_presentacion.pretty(suma), aproximado=None, sello=V.Seal(
                V.DISCREPANT, "suma directa", f"N = {Nv}: {cv} ≠ {directa}"))
        bien += 1
        if not libres:
            break
    sello = V.Seal(V.VERIFIED, "antidiferencia exacta; suma directa para N pequeños",
                   f"{bien} valores de N coinciden")
    return _finalizar(peticion, trace, f"Σ_{{{k}={av}}}^{{{mvexpr_presentacion.text(N)}}} {mvexpr_presentacion.text(termino)} = "
                      f"{mvexpr_presentacion.pretty(suma)}", aproximado=None, sello=sello, expr=suma)


def _suma_que_se_cancela(peticion: C.Peticion, termino, k: str, a: int, N) -> C.Resultado | None:
    """Σ 1/(k(k + 1)) hasta n = n/(n + 1); None si los términos no se cancelan."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import suma_series
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
    from academic_core.errors import AcademicCoreError

    letras = mvexpr_walk.variables(N)
    trace = Trace()
    trace.metodo("suma.telescopica", "fracciones simples: al sumar, casi todo se cancela", why="cada término es una resta de dos vecinos")
    try:
        suma = suma_series.telescopica_hasta(termino, k, a, N, trace)
    except AcademicCoreError:
        return None
    if len(letras) != 1:
        return None
    razon = P.as_ratio(suma, next(iter(letras)))
    if razon is None:
        return None
    arriba, abajo = (_factoriza_texto(e, next(iter(letras))) or e for e in (P.to_expr(razon.numerator), P.to_expr(razon.denominator)))
    if isinstance(arriba, expresiones_ast.Div):
        arriba, abajo = arriba.left, expresiones_ast.Mul(arriba.right, abajo)
    junta = presentable(expresiones_ast.Div(arriba, abajo))
    n, bien, directa, hecho = next(iter(letras)), 0, Fraction(0), a - 1
    for prueba in range(a, a + 8):                          # segundo camino: sumar de verdad
        x = expresiones_ast.Num(Fraction(prueba))
        fin = mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(N, n, x))
        if not isinstance(fin, Fraction) or fin.denominator != 1 or fin < a:
            continue
        for j in range(hecho + 1, int(fin) + 1) if fin >= hecho else ():
            directa += Fraction(mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(termino, k, expresiones_ast.Num(Fraction(j)))))
        hecho = int(fin)
        if mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(junta, n, x)) != directa:
            return _finalizar(peticion, trace, mvexpr_presentacion.pretty(junta), aproximado=None, sello=V.Seal(V.DISCREPANT, "suma directa", f"{n} = {prueba}"))
        bien += 1
    if not bien:
        return None
    return _finalizar(peticion, trace, f"Σ_{{{k}={a}}}^{{{mvexpr_presentacion.text(N)}}} {mvexpr_presentacion.text(termino)} = {mvexpr_presentacion.pretty(junta)}", aproximado=None,
                      sello=V.Seal(V.VERIFIED, "suma directa para los primeros", f"{bien} valores de {n} coinciden"), expr=junta)


def LM_limite_cociente(T) -> Fraction | None:
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import convergencia_potencias

    lim = limites_motor.limite(convergencia_potencias.cociente(T), T.var, "oo")
    v = mvexpr_valor_exacto.exact_value(lim.expr) if lim.expr is not None else None
    return v if isinstance(v, Fraction) else None


def _factoriza_texto(e: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr | None:
    """Polinomio con todas sus raíces racionales, escrito factorizado:
    n·(n + 1)·(2·n + 1)/6, n²·(n + 1)²/4."""
    from collections import Counter

    from academic_core.domain.circuits.mathlab import raices as RZ

    c = RZ._polinomio_de(e, var)
    if c is None:
        return None
    resto = RZ._recorta([Fraction(x) for x in c])
    if len(resto) < 3:
        return None
    raices: Counter = Counter()
    while len(resto) > 1:
        hallada = next((r for r in _candidatas(resto) if RZ._eval(resto, r) == 0), None)
        if hallada is None:
            return None
        raices[hallada] += 1
        resto = RZ._divmod(resto, [-hallada, Fraction(1)])[0]
    lider = resto[0]
    x = expresiones_ast.Sym(var)
    cuerpo: expresiones_ast.Expr | None = None
    for rr, mult in sorted(raices.items(), key=lambda t: (t[0] != 0, -t[0])):
        p_, q_ = rr.numerator, rr.denominator
        lider /= Fraction(q_) ** mult            # (x − p/q) = (q·x − p)/q
        base = expresiones_ast.Mul(expresiones_ast.Num(Fraction(q_)), x) if q_ != 1 else x
        fac = base if p_ == 0 else (expresiones_ast.Sub(base, expresiones_ast.Num(Fraction(p_))) if p_ > 0
                                   else expresiones_ast.Add(base, expresiones_ast.Num(Fraction(-p_))))
        if mult > 1:
            fac = expresiones_ast.Pow(fac, expresiones_ast.Num(Fraction(mult)))
        cuerpo = fac if cuerpo is None else expresiones_ast.Mul(cuerpo, fac)
    if lider == 1:
        return cuerpo
    if lider.numerator == 1:
        return expresiones_ast.Div(cuerpo, expresiones_ast.Num(Fraction(lider.denominator)))
    return expresiones_ast.Mul(expresiones_ast.Num(lider), cuerpo)


def _candidatas(c: list[Fraction]) -> list[Fraction]:
    """Raíces racionales posibles ±p/q (p | a₀, q | aₙ) de un polinomio racional."""
    from math import lcm

    m = lcm(*(x.denominator for x in c))
    ent = [int(x * m) for x in c]
    if ent[0] == 0:
        return [Fraction(0)]
    def divisores(v):
        v = abs(v)
        return [d for d in range(1, min(v, 10 ** 5) + 1) if v % d == 0]
    out = set()
    for p_ in divisores(ent[0]):
        for q_ in divisores(ent[-1]):
            out.update((Fraction(p_, q_), Fraction(-p_, q_)))
    return sorted(out, key=abs)


def _serie(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T11): ``{"calculo": "convergencia"|"potencias"|"suma"|"suma_potencias", "termino": "1/n^2",
    "var": "n", "n0": 1, "x": "x"}``; factorials as ``n!`` or ``factorial(2*n)``."""
    from academic_core.domain.circuits.mathlab import convergencia_base
    from academic_core.domain.circuits.mathlab import convergencia_potencias
    from academic_core.domain.circuits.mathlab import suma_series

    e = peticion.entrada
    if not isinstance(e, dict) or "termino" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'termino': ...}")
    if str(e.get("calculo") or "convergencia") not in ("convergencia", "potencias", "suma", "suma_potencias", "suma_finita"):
        raise C.error("BAD_INPUT", f"cálculo desconocido «{e['calculo']}»; cálculos: convergencia, potencias, suma, suma_potencias, suma_finita")
    if str(e.get("calculo")) == "suma_finita" or e.get("hasta") is not None:
        return _suma_finita(peticion, e)
    if str(e.get("calculo")) == "suma":
        k = str(e.get("var") or "n")
        termino = _expr(str(e["termino"])) if "!" not in str(e["termino"]) else None
        if termino is not None and k in mvexpr_walk.variables(termino) and mvexpr_walk.variables(termino) - {k}:
            try:
                return _suma_letras(peticion, termino, k, int(e.get("n0", 1)), None)
            except UnsupportedError as exc:
                if "polinomios del índice" not in str(exc):         # xⁿ/n!, sen(nx)/n: por las series conocidas
                    raise
    T = convergencia_base.leer(str(e["termino"]), str(e.get("var") or "n"))
    n0 = int(e.get("n0", 1))
    calculo = str(e.get("calculo", "convergencia"))
    trace = Trace()
    trace.metodo(f"serie.{calculo}",
                 "criterios exactos de convergencia (comparación, Leibniz, "
                 "cociente) y, para el radio, el cociente de coeficientes",
                 why="estudiar la serie término a término no demuestra nada: "
                     "lo que decide es comparar con una serie conocida o "
                     "medir el cociente entre términos consecutivos, y ambos "
                     "dan la respuesta exacta en los casos en que se puede")
    if calculo == "convergencia":
        v = convergencia_potencias.convergencia(T, n0, trace)
        texto = v.texto()
        sello = V.Seal(V.VERIFIED, "criterio de comparación, Leibniz o cociente (exactos)", texto)
    elif calculo == "potencias":
        r = convergencia_potencias.potencias(T, str(e.get("x") or "x"), trace)
        texto = r.texto(str(e.get("x") or "x"))
        decididos = all(v.tipo != "no decidido" for _, v in r.extremos)
        sello = V.Seal(V.VERIFIED if decididos else V.NUMERIC_ONLY,
                       "radio por el cociente; extremos como series numéricas", texto)
    elif calculo == "suma":
        junto = suma_series.con_una_razon(T.expr, T.var)
        if junto != T.expr:
            trace.cambio("suma.una_base", "todas las potencias de n, con exponente n", why="a^(k·n + c) es a^c·(a^k)ⁿ", before=mvexpr_presentacion.text(T.expr), after=mvexpr_presentacion.text(junto))
            T = convergencia_base.Termino(junto, T.factoriales, T.var)
        try:
            valor = suma_series.suma(T, n0, trace)
        except UnsupportedError:
            valor = suma_series.suma_ampliada(T, n0, trace)
        if valor is None:
            try:
                veredicto = convergencia_potencias.convergencia(T, n0, Trace())
            except (UnsupportedError, ValidationError):
                veredicto = None
            if veredicto is not None and not veredicto.converge:
                trace.regla("serie.diverge", veredicto.criterio,
                            why="una serie divergente no tiene suma: se dice por qué")
                sello = V.Seal(V.VERIFIED, "criterio de convergencia", veredicto.texto())
                return _finalizar(peticion, trace, f"diverge: {veredicto.criterio}",
                                  aproximado=None, sello=sello)
            try:
                r = suma_series.suma_numerica(T, n0, trace)
            except UnsupportedError:
                r = suma_series.suma_por_cola_integral(T, n0, trace)
            euler = any(p.rule == "suma.euler" for p in trace.steps)
            metodo = ("aceleración de Euler: diferencias finitas, cota a₀/2^K"
                      if euler else "suma parcial y cota geométrica de la cola")
            sello = V.Seal(V.NUMERIC_ONLY, metodo, r.texto())
            return _finalizar(peticion, trace, r.texto(), aproximado=r.valor,
                              error=r.cota, sello=sello)
        objetivo = float(mvexpr_evaluacion_especiales.valor_real(valor, {}))
        texto = mvexpr_presentacion.pretty(valor) + ("" if isinstance(valor, expresiones_ast.Num) else f" ≈ {objetivo:.12g}")
        parcial = suma_series.suma_parcial(T, n0, n0 + 100000)
        if parcial is None:
            sello = V.Seal(V.NUMERIC_ONLY, "fórmula cerrada", "sumas parciales no evaluables")
        elif abs(parcial - objetivo) < 1e-4 * max(1.0, abs(objetivo)):
            sello = V.Seal(V.VERIFIED, "fórmula cerrada y suma parcial de 10⁵ términos",
                           f"S_N ≈ {parcial:.10g}")
            trace.verificacion("serie.parcial", f"S_N ≈ {parcial:.10g} con N = n₀ + 10⁵")
        else:
            sello = V.Seal(V.DISCREPANT, "suma parcial de 10⁵ términos", f"S_N ≈ {parcial:.10g}")
    elif calculo == "suma_potencias":
        xv = str(e.get("x") or "x")
        valor = convergencia_potencias.suma_potencias(T, xv, n0, trace)
        texto = mvexpr_presentacion.pretty(valor)
        sello = V.Seal(V.VERIFIED, "serie de Taylor reconocida y suma parcial",
                       f"Σ = {texto}")
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


def _grafica_taylor(f: expresiones_ast.Expr, P: expresiones_ast.Expr, var: str, a, x0=None, n_puntos: int = 120) -> C.Graph | None:
    try:
        a_val = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
        if x0 is not None:
            x0_val = float(mvexpr_evaluacion_especiales.valor_real(x0, {}))
            delta = max(abs(x0_val - a_val) * 1.5, 2.0)
        else:
            delta = 2.5
        x_start = a_val - delta
        x_end = a_val + delta
        paso = (x_end - x_start) / (n_puntos - 1)
        xs, ys_f, ys_p = [], [], []
        rotos_f: list[int] = []
        for k in range(n_puntos):
            x = x_start + k * paso
            xs.append(x)
            vf = mvexpr_evaluacion_especiales.valor_real(f, {var: x})
            vp = mvexpr_evaluacion_especiales.valor_real(P, {var: x})
            ys_f.append(float("nan") if vf is None or vf != vf or abs(vf) > 1e8 else float(vf))
            ys_p.append(float("nan") if vp is None or vp != vp or abs(vp) > 1e8 else float(vp))
        for i in range(len(ys_f) - 1):
            if ys_f[i] != ys_f[i] or ys_f[i + 1] != ys_f[i + 1] or abs(ys_f[i]) > 1e6 or abs(ys_f[i + 1]) > 1e6:
                rotos_f.append(i)
        return C.Graph(
            series=(
                C.Serie(f"f({var}) = {mvexpr_presentacion.pretty(f)}", tuple(xs), tuple(ys_f), tuple(rotos_f)),
                C.Serie(f"P({var}) = {mvexpr_presentacion.pretty(P)}", tuple(xs), tuple(ys_p)),
            ),
            x_label=var,
            y_label="y",
            description=f"Aproximación de Taylor de {mvexpr_presentacion.pretty(f)} mediante {mvexpr_presentacion.pretty(P)} centrada en {var} = {mvexpr_presentacion.text(a)}",
        )
    except Exception:
        return None


def _cambia(e, regla):
    """``regla`` aplicada a cada trozo, de dentro afuera."""
    from dataclasses import fields, replace

    nuevos = {}
    for c in fields(e):
        v = getattr(e, c.name)
        nuevos[c.name] = _cambia(v, regla) if isinstance(v, expresiones_ast.Expr) else tuple(_cambia(x, regla) if isinstance(x, expresiones_ast.Expr) else x for x in v) if isinstance(v, tuple) else v
    return regla(replace(e, **nuevos))


def _e_como_exp(e):
    """e^x y exp(x) son lo mismo; con el segundo, las derivadas no llevan ln(e)."""
    return _cambia(e, lambda t: expresiones_ast.Call("exp", (t.exponent,)) if isinstance(t, expresiones_ast.Pow) and t.base == expresiones_ast.Const("e") and mvexpr_walk.variables(t.exponent) else t)


def _taylor(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T6): ``{"expr": "exp(x)", "centro": "0", "orden": 3, "x0": "1/2"}`` or
    ``{"expr", "centro", "x0", "tolerancia": 1e-6}`` for the least order."""
    from academic_core.domain.circuits.mathlab import taylor_lagrange as TL

    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "se espera {'expr', 'centro', 'orden', 'x0'}")
    f = _expresion_de(e, "expr", "f")
    var = str(e.get("var") or "x")
    # «punto» y «a» también nombran el centro: antes se ignoraban en silencio y el
    # desarrollo salía en 0 (ln x «en 1» fallaba con «ln(0)», auditoría 2026-10-12)
    centro = next((e[k] for k in ("centro", "punto", "a") if e.get(k) is not None), "0")
    if e.get("x0") is None and e.get("tolerancia") is None and not e.get("intervalo") and len(mvexpr_walk.variables(f) | mvexpr_walk.variables(_expr(str(centro))) | {var}) > 1:
        return _taylor_letras(peticion, f, var, _expr(str(centro)), int(e.get("orden", 3)))
    a = _real_exacto(centro, "el centro")
    x0 = _real_exacto(e["x0"], "el punto x0") if e.get("x0") is not None else None
    _una_variable(f, var)
    f = _e_como_exp(f)
    trace = Trace()
    trace.metodo("taylor.desarrollo",
                 "desarrollo de Taylor hasta el orden pedido, con el resto de "
                 "Lagrange",
                 why="los coeficientes son las derivadas en el centro, y el "
                     "resto de Lagrange dice cuánto vale la diferencia entre "
                     "el polinomio y la función: sin él, un polinomio que "
                     "aproxima mal y uno que aproxima bien se verían igual")
    if e.get("tolerancia") is not None:
        if x0 is None:
            raise C.error("BAD_INPUT", "el orden mínimo necesita el punto x0")
        r = TL.orden_minimo(f, var, a, x0, float(e["tolerancia"]), trace)
    else:
        intervalo = None
        if e.get("intervalo"):
            lo, hi = e["intervalo"]
            intervalo = (_expr(str(lo)), _expr(str(hi)))
        if x0 is None and intervalo is None:
            texto, sello, P = _taylor_polinomio(f, var, a, int(e.get("orden", 3)), trace)
            grafica = _grafica_taylor(f, P, var, a)
            return _finalizar(peticion, trace, texto, aproximado=None, sello=sello, expr=P, grafica=grafica)
        r = TL.aproximar(f, var, a, int(e.get("orden", 3)), x0, intervalo, trace)
    if x0 is not None:
        real = TL.error_real(f, var, r, x0)
        cota = float(mvexpr_evaluacion_especiales.valor_real(r.cota, {}))
        trace.verificacion("taylor.error_real", f"|f(x₀) − Pₙ(x₀)| = {real:.4g} ≤ {cota:.4g}")
        sello = (V.Seal(V.VERIFIED, "error real por debajo de la cota de Lagrange",
                        f"{real:.4g} ≤ {cota:.4g}") if real <= cota * (1 + 1e-12)
                 else V.Seal(V.DISCREPANT, "error real", f"{real:.4g} > {cota:.4g}"))
    else:
        sello = V.Seal(V.VERIFIED, "coeficientes exactos; M por Weierstrass", "")
    grafica = _grafica_taylor(f, r.P, var, a, x0)
    avisos = () if x0 is None or r.valor is None else (f"en {var} = {mvexpr_presentacion.pretty(x0)} el polinomio vale {mvexpr_evaluacion_especiales.valor_real(r.valor, {}):.10g} y se separa de la función en {real:.3g}; el resto de Lagrange asegura que no pasa de {cota:.3g}",)
    return _finalizar(peticion, trace, r.texto(var), aproximado=None, sello=sello, expr=r.P, grafica=grafica, avisos=avisos)


def _taylor_letras(peticion: C.Peticion, f, var: str, a, n: int) -> C.Resultado:
    """(1 + x)ⁿ = 1 + n·x + n·(n − 1)/2·x² + …"""
    from academic_core.domain.circuits.mathlab import taylor_con_letras as TC

    if var in mvexpr_walk.variables(a):
        raise C.error("BAD_INPUT", f"el centro no puede llevar la variable {var}")
    trace = Trace()
    trace.metodo("taylor.letras", "se opera con las series cortadas en el orden pedido", why="las demás letras son números fijos: los coeficientes salen como cuentas con ellas")
    P, coeficientes, condiciones = TC.polinomio(f, var, a, n)
    for k, c in enumerate(coeficientes):
        trace.regla("taylor.coeficiente", f"coeficiente de grado {k}: {mvexpr_presentacion.pretty(c)}")
    bien = TC.comprueba(f, P, var, a, n)
    trace.verificacion("taylor.letras_error", f"con números en las letras, al acercarse la mitad al centro el error baja como corresponde al orden {n}" if bien else "el error no baja como debería")
    donde = var if mvexpr_valor_exacto.exact_value(a) == 0 else f"({var} - {mvexpr_presentacion.text(a)})"
    resto = f"R_{n}({var}) = f^({n + 1})(ξ)/{n + 1}!·{donde}^{n + 1}, ξ entre {mvexpr_presentacion.text(a)} y {var}"
    return _finalizar(peticion, trace, f"P_{n}({var}) = {mvexpr_presentacion.pretty(P)}; {resto}", aproximado=None, expr=P, avisos=tuple(condiciones),
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "cómo baja el error al acercarse al centro", "con valores en las letras"))


def _por_grado(P, var):
    """1 + x + x²/2 + …, de menor a mayor, si los coeficientes son números."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM

    p = PM.as_poly(P)
    return PM.ordenado(p, ascendente=True) if PM.all_vars(p) == {var} else P


def _taylor_polinomio(f, var, a, n, trace):
    """Pₙ y el resto de Lagrange en forma simbólica (sin punto donde acotarlo);
    segundo camino: lím (f − Pₙ)/(x − a)ⁿ = 0, exacto."""
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import taylor_lagrange as TL

    crudo = TL.polinomio(f, var, a, n)
    P = _por_grado(multiple_integrando._limpio(crudo), var)
    # en potencias de (x − a), como se escribe un polinomio de Taylor: _limpio lo
    # expandía en potencias de x cuando el centro era racional ≠ 0
    if mvexpr_valor_exacto.exact_value(a) != 0:
        P = _cambia(crudo, lambda t: expresiones_ast.Const("e") if isinstance(t, expresiones_ast.Call) and t.name == "exp" and mvexpr_valor_exacto.exact_value(t.args[0]) == 1 else t)
    trace.regla("taylor.polinomio", f"P_{n}({var}) = {mvexpr_presentacion.text(P)}",
                why="coeficientes f⁽ᵏ⁾(a)/k! exactos")
    h = expresiones_ast.Sym(var) if mvexpr_valor_exacto.exact_value(a) == 0 else expresiones_ast.Sub(expresiones_ast.Sym(var), a)
    ht = mvexpr_presentacion.text(h) if isinstance(h, expresiones_ast.Sym) else f"({mvexpr_presentacion.text(h)})"
    resto = (f"R_{n}({var}) = f^({n + 1})(ξ)/{n + 1}!·{ht}^{n + 1}, "
             f"ξ entre {mvexpr_presentacion.text(a)} y {var}")
    trace.regla("taylor.resto", resto, why="forma de Lagrange del resto")
    pa = mvexpr_presentacion.text(a)
    try:
        lim = limites_motor.limite(expresiones_ast.Div(expresiones_ast.Sub(f, P), expresiones_ast.Pow(h, expresiones_ast.Num(Fraction(n)))), var, pa)
        ok = lim.valor == "0"
    except Exception:  # noqa: BLE001
        ok = False
    if ok:
        trace.verificacion("taylor.contacto", f"lím (f − P_{n})/{mvexpr_presentacion.text(h)}^{n} = 0: contacto de "
                           f"orden {n} comprobado", why="definición de polinomio de Taylor")
        sello = V.Seal(V.VERIFIED, "f − Pₙ = o((x − a)ⁿ) comprobado con el límite exacto", "")
    else:
        sello = V.Seal(V.NUMERIC_ONLY, "coeficientes exactos sin comprobación por límite", "")
    return f"P_{n}({var}) = {mvexpr_presentacion.pretty(P)}; {resto}", sello, P


C.registrar("serie", _serie)
C.registrar("taylor", _taylor)
