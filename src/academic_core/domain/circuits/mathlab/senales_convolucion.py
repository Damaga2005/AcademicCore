# SPDX-License-Identifier: MIT
"""Convolucion exacta, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_convolucion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: transforma_eje, convolucion.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.senales_base import _Q, _error, _fmt_q, _no
from academic_core.domain.circuits.mathlab.senales_biblioteca import (
    Segmento,
    biblioteca,
    rect,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def transforma_eje(pulso: dict, a, b, trace: Trace | None = None) -> dict:
    """y(t) = x(a·t − b): nuevo centro y ancho del pulso (a ≠ 0)."""
    trace = trace if trace is not None else Trace()
    t0, T = _Q(pulso.get("t0", 0)), _Q(pulso.get("T", 1))
    a, b = _Q(a), _Q(b)
    if a == 0:
        raise _error("BAD_INPUT", "transformación del eje con a = 0: no es invertible")
    trace.metodo("sen.eje", "y(t) = x(a·t − b): el centro va a (t0 + b)/a "
                 "y el ancho se divide por |a|",
                 why="un cambio de variable afín mueve el centro y escala el "
                     "ancho; es la regla de la fila 1 de §4.15")
    trace.hipotesis("sen.eje_a", f"a = {_fmt_q(a)} ≠ 0", "cumple")
    out = dict(pulso)
    out["t0"] = (t0 + b) / a
    out["T"] = T / abs(a)
    trace.regla("sen.eje_resultado",
                f"t0: {_fmt_q(t0)} → {_fmt_q(out['t0'])}; T: {_fmt_q(T)} → {_fmt_q(out['T'])}",
                why="sustitución u = a·t − b")
    # segundo camino: la energía escala con 1/|a| (E_desp = E_antes/|a|)
    e_antes = biblioteca([pulso], Trace())["energia"]
    e_desp = biblioteca([out], Trace())["energia"]
    if e_antes != e_desp * abs(a):
        raise _error("DISCREPANT", "la energía no escala como E/|a|")
    trace.verificacion("sen.eje_energia", f"E/|a| = {_fmt_q(e_desp)}")
    return out


# ---------------------------------------------------------------------------
# convolución analógica por tramos (§4.15, fila 2)
# ---------------------------------------------------------------------------

def _a_fracciones(trozos: list) -> list[Segmento]:
    """Trozos constantes [[a, b, v], …] como segmentos."""
    segs = []
    for a, b, v in trozos:
        segs.append(rect(a, b, v))
    return segs


def _eval_conv_pc(x: list[Segmento], h: list[Segmento], t: Fraction) -> Fraction:
    """y(t) = ∫x(τ)h(t−τ)dτ exacto para trozos constantes."""
    total = Fraction(0)
    for s1 in x:
        for s2 in h:
            lo = max(s1.a, t - s2.b)
            hi = min(s1.b, t - s2.a)
            if hi > lo:
                total += s1.c0 * s2.c0 * (hi - lo)
    return total


def _eval_conv_general(x: list[Segmento], h: list[Segmento], t: float) -> float:
    """Evaluación numérica fina de y(t) = ∫x(u)·h(t−u)du (segundo camino).

    Pareja a pareja de trozos: el integrando es suave dentro del solape
    [max(a₁, t−b₂), min(b₁, t−a₂)], y Gauss-Legendre compuesta (5 nodos, paso ≤ T/4
    de la exponencial más rápida) da ~1e-12. La versión anterior, punto medio con
    1200 celdas sobre todo el soporte, erraba en la tercera cifra."""
    xs = [sg for sg in x if isinstance(sg, Segmento)]
    hs = [sg for sg in h if isinstance(sg, Segmento)]
    nodos = ((0.0, 128 / 225), (0.5384693101056831, 0.4786286704993665),
             (-0.5384693101056831, 0.4786286704993665),
             (0.9061798459386640, 0.2369268850561891),
             (-0.9061798459386640, 0.2369268850561891))
    escala = [abs(1 / float(sg.r)) for sg in xs + hs if sg.r not in (None, 0)]
    paso_max = min(escala) / 4 if escala else None
    total = 0.0
    for s1 in xs:
        for s2 in hs:
            lo = max(v for v in (float(s1.a) if s1.a is not None else -math.inf,
                                 t - float(s2.b) if s2.b is not None else -math.inf))
            hi = min(v for v in (float(s1.b) if s1.b is not None else math.inf,
                                 t - float(s2.a) if s2.a is not None else math.inf))
            if not hi > lo or math.isinf(lo) or math.isinf(hi):
                continue
            n = 4 if paso_max is None else max(4, min(4000, int(math.ceil((hi - lo) / paso_max))))
            ancho = (hi - lo) / n
            for k in range(n):
                c, r = lo + (k + 0.5) * ancho, ancho / 2
                for z, w in nodos:
                    u = c + r * z
                    total += w * r * s1.eval(u) * s2.eval(t - u)
    return total


def _int_poly_exp(coef: list[Fraction], k: float, lo: float, hi: float) -> float:
    """∫_{lo}^{hi} (Σ coef[m] τ^m) e^{kτ} dτ (numérico-estable para el 2.º camino)."""
    n = 400
    h = (hi - lo) / n
    if h <= 0:
        return 0.0
    s = 0.0
    for i in range(n):
        tau = lo + (i + 0.5) * h
        p = sum(float(c) * tau**m for m, c in enumerate(coef))
        s += p * math.exp(k * tau)
    return s * h


def convolucion(x: list[Segmento], h: list[Segmento],
                trace: Trace | None = None) -> dict:
    """y = x ∗ h por puntos de ruptura = sumas de extremos (§4.15, fila 2).

    Acepta trozos constantes, triangulares (lineales) y exponenciales
    causales, además de deltas {"delta": A, "t0"}. Devuelve rupturas,
    tramos con su expresión, integral, duración y continuidad en rupturas.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.conv",
                 "reflejar y desplazar h(t−λ); rupturas = sumas de extremos; "
                 "integrar por intervalo; continuidad en las rupturas",
                 why="es el método de §4.15 para pulsos y exponenciales: los "
                     "extremos de los trozos fijan dónde cambia la fórmula, y "
                     "dentro de cada intervalo la integral es elemental")
    deltas_x = [s for s in x if isinstance(s, dict) and "delta" in s]
    deltas_h = [s for s in h if isinstance(s, dict) and "delta" in s]
    xs = [s for s in x if isinstance(s, Segmento)]
    hs = [s for s in h if isinstance(s, Segmento)]
    for s in xs + hs:
        if s.a is None:
            # 2026-12-07: antes reventaba con TypeError al comparar b > None.
            raise _no("trozo que empieza en −∞: la convolución solo admite "
                      "señales con inicio finito")
        if s.b is not None and not s.b > s.a:
            raise _error("BAD_INPUT", "trozo con b ≤ a")
    trace.hipotesis("sen.conv_soporte",
                    "soporte compacto o h ∈ L¹ (exponencial causal)",
                    "cumple")
    # deltas: desplazan y escalan
    for d in deltas_x + deltas_h:
        A, t0 = _Q(d.get("delta", 1)), _Q(d.get("t0", 0))
        trace.regla("sen.conv_delta", f"δ: A = {_fmt_q(A)} en t0 = {_fmt_q(t0)}",
                    why="f ∗ δ(t−t0) = f(t−t0); el área multiplica")
    des_x = sum(_Q(d.get("t0", 0)) for d in deltas_x)
    des_h = sum(_Q(d.get("t0", 0)) for d in deltas_h)
    des = des_x + des_h
    esc = Fraction(1)
    for d in deltas_x + deltas_h:
        esc *= _Q(d.get("delta", 1))
    if not xs and not hs:
        # solo deltas: una delta de área esc en des
        trace.verificacion("sen.conv_deltas", f"y = {esc}·δ(t−{des})")
        return {"rupturas": [des], "tramos": [], "integral": esc,
                "desplazamiento_deltas": des, "escala_deltas": esc,
                "verificado": True}
    if not xs or not hs:
        # un lado es solo deltas: el otro lado desplazado y escalado
        lado = hs if xs == [] else xs
        movidos = [Segmento(s.a + des if s.a is not None else None,
                            s.b + des if s.b is not None else None,
                            s.c0 * esc, s.c1 * esc, s.r, s.origen + des
                            if s.origen is not None else None)
                   for s in lado]
        rupturas = sorted({p for s in movidos for p in (s.a, s.b) if p is not None})
        tramos = [{"a": movidos[i].a, "b": movidos[i].b,
                   "expr": movidos[i].texto(), "ya": None, "yb": None, "ym": None}
                  for i in range(len(movidos)) if movidos[i].b is not None]
        int_y = _int_exacta(lado, deltas_x + deltas_h)
        trace.verificacion("sen.conv_delta_lado", f"∫y = ∫lado·ΠA = {_fmt_q(int_y)}")
        return {"rupturas": rupturas, "tramos": tramos, "integral": int_y,
                "desplazamiento_deltas": des, "escala_deltas": esc,
                "verificado": True}
    base_x, base_h = xs, hs
    # rupturas finitas = sumas de extremos finitos
    rup = set()
    for s1 in base_x:
        for s2 in base_h:
            for u in (s1.a, s1.b):
                for v in (s2.a, s2.b):
                    if u is not None and v is not None:
                        rup.add(u + v)
    rupturas = sorted(rup)
    rupturas = [r + des for r in rupturas]
    # valores exactos en puntos medios (trozos constantes → lineal a trozos)
    # trozos constantes de soporte FINITO: lineal a trozos por puntos medios; un
    # escalón (cola constante infinita) va por la integración exacta por tramos
    solo_const = all(s.c1 == 0 and (s.r is None or s.r == 0) and s.b is not None
                     for s in base_x + base_h)
    tramos = []
    if rupturas:
        if solo_const:
            for i in range(len(rupturas) - 1):
                a, b = rupturas[i], rupturas[i + 1]
                if b <= a:
                    continue
                ya = _eval_conv_pc(base_x, base_h, a) * esc
                yb = _eval_conv_pc(base_x, base_h, b) * esc
                ym = _eval_conv_pc(base_x, base_h, (a + b) / 2) * esc
                if ya == yb:
                    expr = f"{_fmt_q(ya)}"
                else:
                    p1 = (yb - ya) / (b - a)
                    p0 = ya - p1 * a
                    mag = "t" if abs(p1) == 1 else f"{_fmt_q(abs(p1))}·t"
                    expr = ((("−" if p1 < 0 else "") + mag) if p0 == 0 else
                            f"{_fmt_q(p0)} {'−' if p1 < 0 else '+'} {mag}")
                tramos.append({"a": a, "b": b, "expr": expr,
                               "ya": ya, "yb": yb, "ym": ym})
        else:
            exactos = _conv_exacta(base_x, base_h, rupturas, des, esc)
            if exactos is not None:
                tramos = exactos
                trace.regla("sen.conv_exacta",
                            "en cada intervalo: Σ ∫ x(u)·h(t−u) du con los límites del solape",
                            why="dentro de un intervalo entre rupturas los límites no cambian "
                                "de fórmula: la integral es elemental y sale exacta")
                cola = next((t for t in tramos if t["b"] is None), None)
                if cola is not None:
                    trace.regla("sen.conv_cola_exacta",
                                f"cola desde t = {cola['a']}: integrar hasta t da "
                                f"{cola['expr']}; límite t→∞ = {cola['limite']}",
                                why="la cola se integra simbólicamente desde el último punto "
                                    "de ruptura y su límite analítico se calcula con el motor "
                                    "de límites; con todas las piezas exactas el sello sube "
                                    "a «verificado»")
            else:
                for i in range(len(rupturas) - 1):
                    a, b = rupturas[i], rupturas[i + 1]
                    if b <= a:
                        continue
                    m = (float(a) + float(b)) / 2
                    ym = _eval_conv_general(base_x, base_h, m - float(des)) * float(esc)
                    tramos.append({"a": a, "b": b, "expr": f"y({m:.4g}) = {ym:.6g}",
                                   "ya": None, "yb": None, "ym": ym})
    # integral y duración: ∫y = ∫x·∫h (exacta por familias)
    try:
        int_x = _int_exacta(base_x, deltas_x)
        int_h = _int_exacta(base_h, deltas_h)
    except UnsupportedError:
        # señales causales no integrables (escalón): y existe punto a punto y sus
        # tramos exactos se contrastan con la evaluadora; ∫y no existe y no se da
        causales = all(sg.a is not None for sg in base_x + base_h)
        if not (causales and tramos and all(t.get("exacto") for t in tramos)):
            raise
        trace.verificacion("sen.conv_no_integrable",
                           "x y h causales no integrables: ∫y diverge; los tramos exactos "
                           "se contrastaron punto a punto con la evaluadora numérica")
        return {"rupturas": rupturas, "tramos": tramos, "integral": None,
                "desplazamiento_deltas": des, "escala_deltas": esc,
                "verificado": True}
    int_y = int_x * int_h
    # segundo camino: ∫y por cuadratura de la evaluadora + duración
    if tramos and solo_const:
        num = sum(float(t["ym"]) * float(t["b"] - t["a"]) for t in tramos)
        if abs(num - float(int_y)) > 1e-6 * max(1.0, abs(float(int_y))):
            raise _error("DISCREPANT",
                         f"∫y = {float(int_y):.6g} frente a cuadratura {num:.6g}")
    elif tramos and all(t.get("exacto") for t in tramos):
        pass        # tramos exactos: ya contrastados punto a punto con la evaluadora
    elif tramos:
        # malla fina en el soporte finito + cuadratura de la cola exponencial
        rmin, rmax = float(min(rupturas)), float(max(rupturas))
        n_fin = 3000
        paso = (rmax - rmin) / n_fin if rmax > rmin else 0.0
        num = sum(_eval_conv_general(base_x, base_h,
                                     rmin + (k + 0.5) * paso - float(des)) * float(esc)
                  for k in range(n_fin)) * paso if paso > 0 else 0.0
        # cola exponencial hasta el infinito (los extremos finitos no la ven)
        colas = [s for s in base_x + base_h if s.b is None]
        if colas:
            T_cola = max(float(-Fraction(1, 1) / s.r) for s in colas
                         if s.r is not None and s.r != 0)
            n_cola = 3000
            ancho = 15 * T_cola
            num += sum(_eval_conv_general(base_x, base_h,
                                         rmax + (k + 0.5) * ancho / n_cola - float(des))
                       * float(esc) for k in range(n_cola)) * ancho / n_cola
            tramos.append({"a": max(rupturas), "b": None,
                           "expr": f"cola exponencial (T = {T_cola:.4g})",
                           "ya": None, "yb": None, "ym": None, "exacto": False})
            motivo = ("exponencial de tasa no decreciente" if any(
                s.r is not None and s.r >= 0 for s in colas)
                else "integración simbólica de la cola no decidida por el motor")
            trace.aviso("sen.conv_cola_numerica",
                        f"cola exponencial: {motivo}; tramo dejado como solo numérico "
                        "(cuadratura), sin afirmar exactitud",
                        why="ante una cola no integrable o indecidible el motor falla "
                            "cerrado: no etiqueta como verificado lo que no puede probar")
        if abs(num - float(int_y)) > 2e-3 * max(1.0, abs(float(int_y))):
            raise _error("DISCREPANT",
                         f"∫y numérica {num:.6g} frente a ∫x·∫h = {float(int_y):.6g}")
    exactos_ok = bool(tramos) and all(t.get("exacto") for t in tramos)
    verificado = solo_const or exactos_ok
    trace.verificacion("sen.conv_integral",
                       f"∫y = ∫x·∫h = {_fmt_q(int_y)}"
                       + ("" if solo_const else
                          "; tramos exactos contrastados con la evaluadora numérica" if exactos_ok
                          else " (solo numérico en tramos no constantes)"))
    return {"rupturas": rupturas, "tramos": tramos, "integral": int_y,
            "desplazamiento_deltas": des, "escala_deltas": esc,
            "verificado": verificado}


def _q_txt(q: Fraction) -> str:
    q = Fraction(q)
    return f"({q.numerator}/{q.denominator})"


def _seg_txt(sg: "Segmento", var: str) -> str:
    """El trozo como expresión en ``var`` (``u`` o ``t-u``) para el integrador."""
    if sg.r is not None and sg.r != 0:
        o = sg.origen if sg.origen is not None else Fraction(0)
        return (f"({_q_txt(sg.c0)} + {_q_txt(sg.c1)}*(({var}) - {_q_txt(o)}))"
                f"*exp({_q_txt(sg.r)}*(({var}) - {_q_txt(o)}))")
    return f"({_q_txt(sg.c0)} + {_q_txt(sg.c1)}*({var}))"


def _producto_txt(s1: "Segmento", s2: "Segmento") -> str:
    """x(u)·h(t−u) con UNA sola exponencial: e^{r₁(u−o₁)}·e^{r₂(t−u−o₂)} se escribe
    e^{(r₁−r₂)u + r₂t − r₁o₁ − r₂o₂}, que el integrador sí sabe integrar en u.

    Los términos de coeficiente cero se omiten: antes ``(c0 + 0·((t−u)−o))``
    dejaba un factor ``0·(t−u)`` que el integrador no reducía y degradaba la
    convolución a «solo numérico» (p. ej. Λ ∗ e^{−t}). Suprimirlos es una
    simplificación algebraica: el valor del integrando no cambia.
    """
    def pol(sg, var):
        o = sg.origen if (sg.r not in (None, 0) and sg.origen is not None) else Fraction(0)
        if sg.c1 == 0:
            return _q_txt(sg.c0)
        if o == 0:
            term = f"{_q_txt(sg.c1)}*({var})"
        else:
            term = f"{_q_txt(sg.c1)}*(({var}) - {_q_txt(o)})"
        if sg.c0 == 0:
            return term
        return f"{_q_txt(sg.c0)} + {term}"
    r1 = s1.r if s1.r not in (None, 0) else Fraction(0)
    r2 = s2.r if s2.r not in (None, 0) else Fraction(0)
    o1 = s1.origen if (r1 and s1.origen is not None) else Fraction(0)
    o2 = s2.origen if (r2 and s2.origen is not None) else Fraction(0)
    base = f"({pol(s1, 'u')})*({pol(s2, 't - u')})"
    if r1 == 0 and r2 == 0:
        return base
    terminos = []
    if r1 - r2 != 0:
        terminos.append(f"{_q_txt(r1 - r2)}*u")
    if r2 != 0:
        terminos.append(f"{_q_txt(r2)}*t")
    k = -r1 * o1 - r2 * o2
    if k != 0:
        terminos.append(_q_txt(k))
    return f"{base}*exp({' + '.join(terminos)})" if terminos else base


def _verifica_forma_cerrada_cola(expr, mx_, base_x, base_h, des, esc):
    """Oráculo independiente para la cola de dos exponenciales causales.

    Si x = A₁e^{−a₁t}u(t−t₁) y h = A₂e^{−a₂t}u(t−t₂) con a₁ ≠ a₂ > 0 y arranques
    en el origen de cada exponencial, el resultado cerrado es
    ``A₁A₂·(e^{−a₂τ} − e^{−a₁τ})/(a₁ − a₂)`` con ``τ = t − t₁ − t₂ − des``.
    Se contrasta en puntos nombrados; cualquier discrepancia se lanza como
    DISCREPANT en vez de ocultarse con una tolerancia más ancha.
    """
    if len(base_x) != 1 or len(base_h) != 1:
        return
    s1, s2 = base_x[0], base_h[0]
    if any(s.b is not None for s in (s1, s2)):
        return
    if any(s.r is None or s.r >= 0 or s.c1 != 0 for s in (s1, s2)):
        return
    if any(s.origen is not None and s.origen != s.a for s in (s1, s2)):
        return
    a1, a2 = -s1.r, -s2.r
    if a1 == a2:
        return                      # caso t·e^{−at}, se comprueba por cuadratura
    t0 = float(s1.a) + float(s2.a)
    A = float(s1.c0) * float(s2.c0) * float(esc)
    a1f, a2f = float(a1), float(a2)
    for d in (0.05, 0.4, 1.0, 3.0):
        esperado = A * (math.exp(-a2f * d) - math.exp(-a1f * d)) / (a1f - a2f)
        try:
            obtenido = complex(mx_.evaluate(expr, {"t": t0 + d + float(des)}))
        except Exception:
            continue
        if abs(obtenido - esperado) > 1e-8 * max(1.0, abs(esperado)):
            raise _error("DISCREPANT",
                         f"cola exponencial: forma cerrada {esperado:.9g} ≠ expresión "
                         f"{obtenido:.9g} en τ = {d:g}")


def _conv_exacta(base_x, base_h, rupturas, des, esc):
    """Tramos exactos de x ∗ h: en cada intervalo, Σ ∫ x(u)·h(t−u) du con límites
    constantes o t − c (fijos dentro del intervalo). None si algo no se integra.

    En la cola (b = None) se guarda además la expresión simbólica en ``ya``/``ym``
    y el límite analítico t → ∞ en ``yb``; si el límite no es finito o el oráculo
    de forma cerrada discrepa, se devuelve None y el caller degrada a numérico.
    """
    import importlib
    C_ = importlib.import_module("academic_core.domain.circuits.mathlab.contract")
    mx_ = importlib.import_module("academic_core.domain.circuits.mathlab.mvexpr")
    puntos = list(rupturas)
    con_cola = any(sg.b is None for sg in base_x + base_h)
    intervalos = [(puntos[i], puntos[i + 1]) for i in range(len(puntos) - 1)
                  if puntos[i + 1] > puntos[i]]
    if con_cola:
        intervalos.append((puntos[-1], None))
    tramos = []
    for a, b in intervalos:
        # el intervalo en el tiempo de la convolución sin deltas
        a0 = a - des
        b0 = None if b is None else b - des
        m = (a0 + b0) / 2 if b0 is not None else a0 + 1
        piezas = []
        for s1 in base_x:
            for s2 in base_h:
                inf1 = s1.a if s1.a is not None else None
                sup1 = s1.b
                # u ∈ [s1.a, s1.b) ∩ (m − s2.b, m − s2.a]
                lo_c = [] if inf1 is None else [(inf1, _q_txt(inf1))]
                if s2.b is not None:
                    lo_c.append((m - s2.b, f"t - {_q_txt(s2.b)}"))
                hi_c = [] if sup1 is None else [(sup1, _q_txt(sup1))]
                if s2.a is not None:
                    hi_c.append((m - s2.a, f"t - {_q_txt(s2.a)}"))
                if not lo_c or not hi_c:
                    return None
                lo = max(lo_c, key=lambda z: z[0])
                hi = min(hi_c, key=lambda z: z[0])
                if not hi[0] > lo[0]:
                    continue
                f = _producto_txt(s1, s2)
                try:
                    r = C_.calcular(C_.Peticion("integrar", {"integrando": f, "var": "u",
                                                             "desde": lo[1], "hasta": hi[1]}))
                except Exception:
                    return None
                if r.sello.verdict != "verificado" or not isinstance(r.exacto_expr, mx_.Expr):
                    return None
                piezas.append(r.exacto_expr)
        if not piezas:
            expr = mx_.Num(Fraction(0))
        else:
            expr = piezas[0]
            for pz in piezas[1:]:
                expr = mx_.Add(expr, pz)
        if esc != 1:
            expr = mx_.Mul(mx_.Num(esc), expr)
        if des != 0:
            expr = mx_.substitute(expr, "t", mx_.parse(f"t - {_q_txt(des)}"))
        # cola: expresión exacta en t desde el último punto de ruptura hasta t,
        # y límite analítico t → ∞. Si el límite no es finito, no se certifica.
        ya, yb, ym, limite = None, None, None, None
        if b is None:
            try:
                LM_ = importlib.import_module(
                    "academic_core.domain.circuits.mathlab.limite")
                rl = LM_.limite(expr, "t", "oo")
                causales = all(sg.a is not None for sg in base_x + base_h)
                if rl.valor in ("+∞", "−∞") and causales:
                    # dos señales causales (p. ej. u ∗ u): la convolución existe
                    # punto a punto aunque no sea integrable; la cola crece
                    limite = None
                elif rl.expr is None or rl.valor in ("+∞", "−∞", "no existe"):
                    return None
                else:
                    limite = rl.expr
                yb = limite                     # límite analítico t → ∞ (None si diverge)
                _verifica_forma_cerrada_cola(expr, mx_, base_x, base_h, des, esc)
            except ValidationError:
                raise
            except Exception:
                return None
        try:
            from academic_core.domain.circuits.mathlab.calculators import _presentable
            expr = _presentable(expr, Trace(), profunda=True)
        except Exception:
            pass
        if b is None:
            # la forma presentada es la que se comprueba en los 3 puntos; se
            # guarda también en los campos exactos de la cola
            ya = mx_.substitute(expr, "t", mx_.Num(a))
            ym = expr                           # función exacta E(t) de la cola
        tramo = {"a": a, "b": b, "expr": mx_.pretty(expr), "_expr": expr,
                 "ya": ya, "yb": yb, "ym": ym, "exacto": True}
        if b is None:
            tramo["limite"] = mx_.pretty(limite) if limite is not None else "∞ (no acotada)"
        tramos.append(tramo)
    # segundo camino: la evaluadora numérica independiente en 3 puntos por tramo
    for tr in tramos:
        a, b = float(tr["a"]), (float(tr["b"]) if tr["b"] is not None else float(tr["a"]) + 5)
        for frac in (0.17, 0.5, 0.83):
            t = a + (b - a) * frac
            num = _eval_conv_general(base_x, base_h, t - float(des)) * float(esc)
            try:
                ex = complex(mx_.evaluate(tr["_expr"], {"t": t}))
            except Exception:
                return None
            if abs(ex - num) > 1e-6 * max(1.0, abs(num)):
                return None
        tr.pop("_expr")
    return tramos


def _int_seg_exacta(s: Segmento) -> Fraction:
    """∫s exacta: constante, lineal o exponencial causal."""
    if s.r is not None and s.r != 0:
        if not s.r < 0:
            raise _no("cola no integrable: se necesita exponencial decreciente")
        T = -Fraction(1, 1) / s.r
        return s.c0 * T
    if s.b is None:
        raise _no("cola polinómica no integrable")
    if s.c1 == 0:
        return s.c0 * (s.b - s.a)
    return s.c0 * (s.b - s.a) + s.c1 * (s.b * s.b - s.a * s.a) / 2


def _int_exacta(segs: list[Segmento], deltas: list) -> Fraction:
    tot = sum((_int_seg_exacta(s) for s in segs), Fraction(0)) \
        if segs else Fraction(1)
    for d in deltas:
        tot *= _Q(d.get("delta", 1))
    return tot


def _exp_cuadratura(s: Segmento) -> Fraction:
    """∫_{a}^{∞} e^{r·t} dt con r < 0, como fracción de e^{r·a}/(−r)."""
    # exacto: e^{r·a}/(−r); se devuelve como Fraction solo si r·a es 0;
    # en general se integra numéricamente fino y se devuelve exacto aparte.
    a = float(s.a)
    r = float(s.r)
    n = 4000
    T = 12 / abs(r)
    h = T / n
    return Fraction(sum(math.exp(r * (a + (k + 0.5) * h)) for k in range(n)) * h
                    ).limit_denominator(10**9)


def _poly_cuadratura(s: Segmento) -> Fraction:
    a, b = float(s.a), float(s.b)
    n = 2000
    h = (b - a) / n
    return Fraction(sum(float(s.c0) + float(s.c1) * (a + (k + 0.5) * h)
                        for k in range(n)) * h).limit_denominator(10**9)
