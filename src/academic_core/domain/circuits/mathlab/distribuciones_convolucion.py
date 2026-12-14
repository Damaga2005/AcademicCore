# SPDX-License-Identifier: MIT
"""Convolucion ordinaria con impulsos, en el bloque escindido de ``distribuciones.py``.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``distribuciones_convolucion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: convolucion_distribuciones, verificar_convolucion, convolucion_con_impulsos, Tren.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.distribuciones_base import (
    MAX_ORDEN,
    Distribucion,
    Impulso,
    Punto,
    Tramo,
    _coef,
    _desplazado,
    _error,
    _es_cero,
    _limpio,
    _no,
    _normalizar,
    _primas,
    _suma,
)
from academic_core.domain.circuits.mathlab.distribuciones_derivada_integral import (
    _integral_ordinaria,
    derivada,
)
from academic_core.domain.circuits.mathlab.distribuciones_lectura import leer
from academic_core.domain.circuits.mathlab.trace import Trace

_VERIFICANDO = False       # evita recursión al verificar la identidad internamente
_VERIFICADO = False        # la autoverificación se hace una vez, de forma perezosa


def _mul_esc(e: mx.Expr, factor: mx.Expr) -> mx.Expr:
    """e · factor, con el factor 1 exacto eliminado."""
    if _es_cero(factor):
        return mx.num(0)
    if mx.exact_value(factor) == 1:
        return e
    return _limpio(mx.Mul(e, factor))


def _suma_punto(p: Punto, q: Punto) -> Punto:
    """p + q conservando la exactitud (o marcando el resultado como aproximado)."""
    if p.aproximado or q.aproximado:
        return Punto(mx.Num(Fraction(p.x + q.x)), aproximado=True)
    return Punto(mx.Add(p.expr, q.expr))


def _soporte_compacto(X: Distribucion) -> bool:
    """Todo tramo no nulo tiene ambos extremos finitos (las deltas son finitas)."""
    return all(_es_cero(t.expr) or (t.desde is not None and t.hasta is not None)
               for t in X.tramos)


def _como_distribucion(X, var: str) -> Distribucion:
    if isinstance(X, Distribucion):
        return X
    if isinstance(X, mx.Expr):
        return Distribucion(var, (Tramo(None, None, X),), ())
    raise _error("BAD_INPUT", "la convolución espera distribuciones o expresiones simbólicas")


def _var_libre(var: str, *exprs: mx.Expr) -> str:
    usados: set[str] = set()
    for e in exprs:
        usados.update(mx.variables(e))
    for candidata in ("u", "w", "z", "s", "q", "x"):
        if candidata != var and candidata not in usados:
            return candidata
    raise _no("no queda una variable libre para integrar el producto de los tramos")


def _conv_ordinaria(A: Distribucion, B: Distribucion, var: str,
                    trace: Trace) -> list[Tramo]:
    """Parte ordinaria ∗ parte ordinaria, integrada tramo a tramo.

    En (rᵢ, rᵢ₊₁) —entre sumas de extremos— los límites del solape son
    expresiones fijas en ``var``; el integrador las acepta como símbolos y da
    la expresión exacta del tramo. Si algún producto no se integra de forma
    exacta y verificada, se falla cerrado.
    """
    import academic_core.domain.circuits.mathlab as ML

    piezas: list[Tramo] = []
    for ta in A.tramos:
        if _es_cero(ta.expr):
            continue
        for tb in B.tramos:
            if _es_cero(tb.expr):
                continue
            # u ∈ [ta.desde, ta.hasta] ∩ [var − tb.hasta, var − tb.desde]
            lo_c: list[tuple[mx.Expr, str]] = []
            hi_c: list[tuple[mx.Expr, str]] = []
            if ta.desde is not None:
                lo_c.append((ta.desde.expr, mx.text(ta.desde.expr)))
            if tb.hasta is not None:
                lo_c.append((mx.Sub(mx.Sym(var), tb.hasta.expr),
                             f"({var} − ({mx.text(tb.hasta.expr)}))"))
            if ta.hasta is not None:
                hi_c.append((ta.hasta.expr, mx.text(ta.hasta.expr)))
            if tb.desde is not None:
                hi_c.append((mx.Sub(mx.Sym(var), tb.desde.expr),
                             f"({var} − ({mx.text(tb.desde.expr)}))"))
            if not lo_c or not hi_c:
                raise _no("los límites del solape no son finitos: no puedo decidir "
                          "exactamente la convolución de estas piezas ordinarias")
            cortes: set[Punto] = set()
            for p in (ta.desde, ta.hasta):
                for q in (tb.desde, tb.hasta):
                    if p is not None and q is not None:
                        cortes.add(_suma_punto(p, q))
            bordes = sorted(cortes, key=lambda p: p.x)
            infinito = any((t.desde is None or t.hasta is None) and not _es_cero(t.expr)
                           for X in (A, B) for t in X.tramos)
            # sin extremos finitos que sumar (un factor de soporte infinito)
            # hay un único intervalo, el de toda la recta
            if not bordes:
                intervalos = [(None, None)]
            else:
                intervalos = [(bordes[i], bordes[i + 1]) for i in range(len(bordes) - 1)
                              if bordes[i + 1] > bordes[i]]
                if infinito:
                    intervalos = [(None, bordes[0])] + intervalos + [(bordes[-1], None)]
            u = _var_libre(var, ta.expr, tb.expr)
            integrando = mx.Mul(mx.substitute(ta.expr, var, mx.Sym(u)),
                                mx.substitute(tb.expr, var, mx.Sub(mx.Sym(var), mx.Sym(u))))
            for ra, rb in intervalos:
                if ra is None and rb is None:
                    tm = 0.0
                elif ra is None:
                    tm = rb.x - 1
                elif rb is None:
                    tm = ra.x + 1
                else:
                    tm = (ra.x + rb.x) / 2
                lov = [(mx.valor_real(e, {var: tm}), s) for e, s in lo_c]
                hiv = [(mx.valor_real(e, {var: tm}), s) for e, s in hi_c]
                if any(v is None for v, _ in lov + hiv):
                    raise _no("no puedo decidir el orden de los límites del solape: "
                              "la convolución queda indecidida")
                lo, hi = max(lov, key=lambda z: z[0]), min(hiv, key=lambda z: z[0])
                if not hi[0] > lo[0]:
                    continue
                r = ML.calcular(ML.Peticion("integrar", {
                    "integrando": integrando, "var": u, "desde": lo[1], "hasta": hi[1]}))
                ex = r.exacto_expr if isinstance(r.exacto_expr, mx.Expr) else None
                if ex is None or r.sello.verdict != "verificado":
                    raise _no(f"no sé integrar exactamente ({mx.text(ta.expr)})·"
                              f"({mx.text(tb.expr)}) entre {lo[1]} y {hi[1]}: "
                              "la convolución queda indecidida")
                piezas.append(Tramo(ra, rb, ex))
                trace.regla("distribucion.conv_tramo",
                            f"∫ de {lo[1]} a {hi[1]} de ({mx.text(ta.expr)})·"
                            f"({mx.text(tb.expr)}) con {var} → {u}: {mx.text(ex)}",
                            why="entre rupturas (sumas de extremos) los límites del "
                                "solape son fijos: la integral es elemental y exacta")
    return piezas


def _desplazar(X: Distribucion, p: Punto, factor: mx.Expr):
    """factor · X(t − p): tramos e impulsos, listos para `_normalizar`."""
    def pos(q: Punto | None) -> Punto | None:
        return None if q is None else _suma_punto(q, p)

    def siguiente(e: mx.Expr) -> mx.Expr:
        return mx.substitute(e, X.var, mx.Sub(mx.Sym(X.var), p.expr))

    tramos = tuple(Tramo(pos(t.desde), pos(t.hasta), _mul_esc(siguiente(t.expr), factor))
                   for t in X.tramos)
    impulsos = tuple(Impulso(_suma_punto(i.posicion, p), _mul_esc(i.area, factor), i.orden)
                     for i in X.impulsos)
    return list(tramos), list(impulsos)


def _conv_ordinaria_por_delta(X: Distribucion, imp: Impulso, var: str,
                              piezas: list, impulsos: list, trace: Trace) -> None:
    """X ∗ A·δ⁽ⁿ⁾(var − p) = A·X⁽ⁿ⁾(var − p), con los saltos de X⁽ⁿ⁾ como deltas."""
    if not any(not _es_cero(t.expr) for t in X.tramos):
        return
    Y = X
    for _ in range(imp.orden):
        Y = derivada(Y, trace)
    tr, im = _desplazar(Y, imp.posicion, imp.area)
    piezas.extend(tr)
    impulsos.extend(im)
    trace.regla("distribucion.conv_delta_ordinaria",
                f"parte ordinaria ∗ {mx.text(imp.area)}·δ{_primas(imp.orden)}"
                f"({_desplazado(var, imp.posicion)}) = "
                f"{mx.text(imp.area)}·(parte ordinaria){_primas(imp.orden)}"
                f"({_desplazado(var, imp.posicion)})",
                why="f ∗ δ⁽ⁿ⁾ = f⁽ⁿ⁾; si f tiene saltos, f⁽ⁿ⁾ los convierte en deltas "
                    "con área el salto")


def _masa(X: Distribucion) -> mx.Expr | None:
    """∫ de X en toda la recta, o None si tiene soporte ordinario infinito."""
    total: mx.Expr = mx.num(0)
    for t in X.tramos:
        if _es_cero(t.expr):
            continue
        if t.desde is None or t.hasta is None:
            return None
        total = _suma(total, _integral_ordinaria(t.expr, X.var, t.desde, t.hasta))
    for i in X.impulsos:
        if i.orden == 0:            # ∫δ⁽ⁿ⁾ = 0 para n ≥ 1
            total = _suma(total, i.area)
    return total


def _extremos(X: Distribucion) -> tuple[float, float] | None:
    """Soporte finito (min, max) de X, o None si tiene una pieza infinita."""
    xs: list[float] = []
    for t in X.tramos:
        if _es_cero(t.expr):
            continue
        if t.desde is None or t.hasta is None:
            return None
        xs.extend((t.desde.x, t.hasta.x))
    xs.extend(i.posicion.x for i in X.impulsos if not _es_cero(i.area))
    return (min(xs), max(xs)) if xs else None


def _valor_en(X: Distribucion, var: str, t: float) -> float:
    e = X.ordinaria(t)
    if e is None or _es_cero(e):
        return 0.0
    v = mx.valor_real(e, {var: t})
    return float(v) if v is not None else 0.0


def _verificar_resultado(A: Distribucion, B: Distribucion, R: Distribucion,
                         var: str, trace: Trace) -> None:
    """Segundo camino independiente: masa, longitud del soporte y cuadratura."""
    import importlib

    C_ = importlib.import_module("academic_core.domain.circuits.mathlab.contract")

    def falla(razon: str) -> None:
        raise C_.error("DISCREPANT", f"verificación de la convolución: {razon}")

    mA, mB = _masa(A), _masa(B)
    if mA is not None and mB is not None:
        mR = _masa(R)
        esperado = mx.valor_real(_limpio(mx.Mul(mA, mB)), {})
        obtenido = mx.valor_real(mR, {}) if mR is not None else None
        if esperado is None or obtenido is None or abs(esperado - obtenido) > \
                1e-9 * max(1.0, abs(esperado)):
            falla(f"∫(f∗g) = {obtenido} frente a ∫f·∫g = {esperado}")

    eA, eB = _extremos(A), _extremos(B)
    eR = _extremos(R)
    if eA is not None and eB is not None and eR is not None:
        lo, hi = eA[0] + eB[0], eA[1] + eB[1]
        if abs(eR[0] - lo) > 1e-9 * max(1.0, abs(lo)) or \
                abs(eR[1] - hi) > 1e-9 * max(1.0, abs(hi)):
            falla(f"soporte de la convolución {eR} frente a la suma de soportes "
                  f"({lo}, {hi})")
        # oráculo numérico independiente: solo con dos factores ordinarios y un
        # resultado ordinario (una delta no se ve en los puntos muestreados)
        if not A.impulsos and not B.impulsos and not R.impulsos:
            a_lo, a_hi = eA
            for frac in (0.17, 0.37, 0.63, 0.83):
                t = lo + (hi - lo) * frac
                if t <= eR[0] or t >= eR[1]:
                    continue
                n = 400
                ancho = (a_hi - a_lo) / n if a_hi > a_lo else 0.0
                num = 0.0
                for k in range(n):
                    tau = a_lo + (k + 0.5) * ancho
                    num += ancho * _valor_en(A, var, tau) * _valor_en(B, var, t - tau)
                ex = _valor_en(R, var, t)
                if abs(num - ex) > 2e-4 * max(1.0, abs(num), abs(ex)):
                    falla(f"en t = {t:.6g} la convolución exacta da {ex:.6g} y la "
                          f"cuadratura {num:.6g}")
    trace.verificacion("distribucion.conv_verificada",
                       "masa = ∫f·∫g, soporte = suma de soportes y cuadratura en tres "
                       "puntos (cuando son aplicables)",
                       why="comprobaciones independientes del cálculo tramo a tramo")


def convolucion_distribuciones(A, B, trace: Trace | None = None) -> Distribucion:
    """A ∗ B cuando al menos uno tiene soporte compacto; si no, falla cerrado.

    Acepta ``Distribucion`` y ``mx.Expr`` (esta última como señal de soporte
    infinito). Rechaza explícitamente un ``Tren`` (tren infinito de deltas).
    """
    global _VERIFICADO
    trace = trace if trace is not None else Trace()
    if not _VERIFICANDO and not _VERIFICADO:
        verificar_convolucion()          # traza propia: no ensucia la del llamador
        _VERIFICADO = True

    for X, nombre in ((A, "primero"), (B, "segundo")):
        if isinstance(X, Tren):
            raise _no(f"el factor {nombre} es un tren infinito de deltas: su convolución "
                      "no está definida (soporte no compacto)")
    var = A.var if isinstance(A, Distribucion) else (B.var if isinstance(B, Distribucion) else "t")
    if isinstance(A, Distribucion) and isinstance(B, Distribucion) and A.var != B.var:
        raise _error("BAD_INPUT", f"las distribuciones usan variables distintas "
                                 f"({A.var} y {B.var})")
    A, B = _como_distribucion(A, var), _como_distribucion(B, var)

    cA, cB = _soporte_compacto(A), _soporte_compacto(B)
    trace.hipotesis("distribucion.conv_soporte",
                    "al menos un factor tiene soporte compacto",
                    "cumple" if cA or cB else "no cumple")
    if not cA and not cB:
        raise _no("ningún factor tiene soporte compacto (p. ej. u ∗ u): la convolución "
                  "de dos distribuciones arbitrarias no está definida")

    piezas: list[Tramo] = []
    impulsos: list[Impulso] = []
    # (i) deltas × deltas: δ⁽ᵐ⁾ ∗ δ⁽ⁿ⁾ = δ⁽ᵐ⁺ⁿ⁾ en la suma de posiciones
    for ia in A.impulsos:
        for ib in B.impulsos:
            orden = ia.orden + ib.orden
            if orden > MAX_ORDEN:
                raise _no(f"δ{_primas(ia.orden)} ∗ δ{_primas(ib.orden)} daría "
                          f"δ{_primas(orden)}, de orden > {MAX_ORDEN}")
            imp = Impulso(_suma_punto(ia.posicion, ib.posicion),
                          _limpio(mx.Mul(ia.area, ib.area)), orden)
            impulsos.append(imp)
            trace.regla("distribucion.conv_impulsos",
                        f"δ{_primas(ia.orden)}({_desplazado(var, ia.posicion)}) ∗ "
                        f"δ{_primas(ib.orden)}({_desplazado(var, ib.posicion)}) = "
                        f"δ{_primas(orden)}({_desplazado(var, imp.posicion)}) · "
                        f"{mx.text(imp.area)}",
                        why="δ⁽ᵐ⁾ ∗ δ⁽ⁿ⁾ = δ⁽ᵐ⁺ⁿ⁾ y las posiciones se suman")
    # (ii) ordinaria × deltas y (iii) deltas × ordinaria
    for imp in B.impulsos:
        _conv_ordinaria_por_delta(A, imp, var, piezas, impulsos, trace)
    for imp in A.impulsos:
        _conv_ordinaria_por_delta(B, imp, var, piezas, impulsos, trace)
    # (iv) ordinaria × ordinaria
    if any(not _es_cero(t.expr) for t in A.tramos) and \
            any(not _es_cero(t.expr) for t in B.tramos):
        piezas.extend(_conv_ordinaria(A, B, var, trace))

    R = _normalizar(var, piezas, impulsos)
    _verificar_resultado(A, B, R, var, trace)
    return R


def verificar_convolucion(trace: Trace | None = None) -> bool:
    """Contrasta el motor consigo mismo en tres casos con respuesta escrita a mano.

    Si alguna identidad falla, lanza ``C.error("DISCREPANT", motivo)``: nunca
    se devuelve un resultado no verificado (AGENTS.md, reglas 3, 5 y 6).
    """
    import importlib

    C_ = importlib.import_module("academic_core.domain.circuits.mathlab.contract")
    global _VERIFICANDO
    anterior = _VERIFICANDO
    _VERIFICANDO = True

    def falla(razon: str) -> None:
        raise C_.error("DISCREPANT", f"verificación interna de convolución: {razon}")

    try:
        # (1) desplazamiento: rect[0,1] ∗ δ(t−2) = rect[2,3]
        r1 = convolucion_distribuciones(leer("u(t)-u(t-1)"), leer("delta(t-2)"))
        if abs(_valor_en(r1, "t", 2.5) - 1) > 1e-12 or \
                abs(_valor_en(r1, "t", 1.5)) > 1e-12 or \
                abs(_valor_en(r1, "t", 3.5)) > 1e-12:
            falla("f ∗ δ(t−t₀) no desplaza f a t − t₀")
        # (2) derivada: t² ∗ δ′(t−1) = 2(t−1)
        A = Distribucion("t", (Tramo(None, None, mx.parse("t^2")),), ())
        r2 = convolucion_distribuciones(A, leer("delta'(t-1)"))
        if abs(_valor_en(r2, "t", 0.0) + 2) > 1e-12 or \
                abs(_valor_en(r2, "t", 5.0) - 8) > 1e-12:
            falla("f ∗ δ′ no da la derivada desplazada")
        # (3) rect ∗ rect = triánguloΛ(0,2): t en (0,1), 2−t en (1,2)
        r3 = convolucion_distribuciones(leer("u(t)-u(t-1)"), leer("u(t)-u(t-1)"))
        for t, esperado in ((0.25, 0.25), (0.5, 0.5), (0.99, 0.99),
                            (1.01, 0.99), (1.5, 0.5), (1.75, 0.25),
                            (-0.5, 0.0), (2.5, 0.0)):
            if abs(_valor_en(r3, "t", t) - esperado) > 1e-9:
                falla(f"rect ∗ rect no da el triángulo en t = {t} "
                      f"({_valor_en(r3, 't', t)} frente a {esperado})")
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, C_.ValidationError) and str(exc).startswith("DISCREPANT:"):
            raise
        falla(str(exc))
    finally:
        _VERIFICANDO = anterior
    return True


def convolucion_con_impulsos(f: mx.Expr, D: Distribucion,
                             trace: Trace | None = None) -> mx.Expr:
    """f ∗ D, con D una combinación finita de δ⁽ⁿ⁾ y/o piezas de soporte compacto.

    Se conserva la firma y el tipo de retorno históricos (una expresión): para
    eso el resultado debe ser una sola pieza o una suma de impulsos. Cuando el
    resultado es a trozos, se rechaza con un mensaje que indica la función
    ``convolucion_distribuciones``, que sí devuelve la distribución completa.
    """
    trace = trace if trace is not None else Trace()
    A = Distribucion(D.var, (Tramo(None, None, f),), ())
    R = convolucion_distribuciones(A, D, trace)
    if R.impulsos:
        raise _no("el resultado contiene deltas además de una parte ordinaria: use "
                  "convolucion_distribuciones para obtener la distribución completa")
    no_cero = [t for t in R.tramos if not _es_cero(t.expr)]
    if not no_cero:
        return mx.num(0)
    if len(no_cero) == 1 and no_cero[0].desde is None and no_cero[0].hasta is None:
        return _limpio(no_cero[0].expr)
    raise _no("el resultado es a trozos y no cabe en una sola expresión: use "
              "convolucion_distribuciones para obtener la distribución completa")


@dataclass(frozen=True)
class Tren:
    """Σₖ A·δ(t − k·T): its Fourier transform is another train."""

    periodo: Fraction
    area: Fraction = Fraction(1)
    convencion: str = "f"     # §5.11: ordinary frequency f or angular ω
    pasos: Trace = field(default_factory=Trace)

    def transformada(self) -> str:
        T, A = self.periodo, self.area
        if T <= 0:
            raise _error("BAD_INPUT", "el periodo tiene que ser positivo")
        self.pasos.convencion("frecuencia", f"frecuencia = {self.convencion}")
        k = f"k/{T}" if T.denominator == 1 else f"k·{1 / T}"
        if self.convencion == "f":
            altura = A / T
            texto = f"{_coef(altura)}Σₖ δ(f − {k})"
            why = "X(f) = ∫x·e^{−j2πft}dt: la serie de Fourier de un tren tiene todos los cₖ = A/T"
        else:
            # ω = 2πf and δ(f − k/T) = 2π·δ(ω − 2πk/T)
            altura = 2 * A / T
            texto = f"{_coef(altura)}π·Σₖ δ(ω − 2π·{k})".replace("1π", "π") if altura == 1 \
                else f"{_coef(altura)}π·Σₖ δ(ω − 2π·{k})"
            why = "con ω, δ(f − f₀) = 2π·δ(ω − ω₀): aparece el 2π en el área"
        self.pasos.regla("tren.fourier", texto, why=why)
        return texto
