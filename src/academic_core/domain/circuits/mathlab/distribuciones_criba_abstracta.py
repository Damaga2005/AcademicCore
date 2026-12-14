# SPDX-License-Identifier: MIT
"""Criba y convolucion abstracta combinadas, en el bloque escindido de ``distribuciones.py``.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``distribuciones_criba_abstracta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: funcion_abstracta, necesita_criba_simbolica, criba_simbolica, convolucion_abstracta, tiene_convoluciones, convolucion_combinada.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.distribuciones_base import (
    Distribucion,
    Impulso,
    Punto,
    Tramo,
    _desplazado,
    _error,
    _es_cero,
    _limpio,
    _no,
    _normalizar,
    normaliza_escalon,
)
from academic_core.domain.circuits.mathlab.distribuciones_convolucion import (
    _mul_esc,
    _valor_en,
    convolucion_con_impulsos,
    convolucion_distribuciones,
)
from academic_core.domain.circuits.mathlab.distribuciones_lectura import _expandir, leer
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

# ---------------------------------------------------------------------------
# criba simbólica (2026-12-07): f ∗ Σ cᵢ·δ(t − τᵢ) = Σ cᵢ·f(t − τᵢ) con τᵢ
# simbólicos y f concreta o abstracta («f(t)»)
# ---------------------------------------------------------------------------

_ABSTRACTA = re.compile(r"^\s*([A-Za-z])\s*\(\s*([A-Za-z]\w*)\s*\)\s*$")
_MUESTRAS_CRIBA = (Fraction(1, 2), Fraction(3, 2), Fraction(7, 3))
_PRUEBAS_ABSTRACTA = ("sin(3*{v}) + {v}^2", "exp(-{v}^2/2)")


def funcion_abstracta(texto: str, var: str) -> str | None:
    """Nombre F si ``texto`` es exactamente «F(var)» con F no registrada."""
    m = _ABSTRACTA.match(str(texto))
    if not m or m.group(2) != var:
        return None
    try:
        mx.parse(str(texto))
    except Exception:  # noqa: BLE001 - no registrada: es abstracta
        return m.group(1)
    return None


_PRIMA = "zzprimaorden"


def _con_primas(texto: str) -> str:
    """«delta''(x)» → «zzprimaorden2*delta(x)»: mvexpr no lee el apóstrofo."""
    return re.sub(r"\b(delta|dirac)('+)\s*\(",
                  lambda m: f"{_PRIMA}{len(m.group(2))}*{m.group(1)}(", str(texto))


def _sin_primas(texto: str) -> str:
    return re.sub(_PRIMA + r"(\d+)\s*\*\s*(delta|dirac)\s*\(",
                  lambda m: "delta" + "'" * int(m.group(1)) + "(", texto)


def necesita_criba_simbolica(expr: str, f: str, var: str) -> bool:
    if funcion_abstracta(f, var) is not None:
        return True
    try:
        return bool(mx.variables(mx.parse(_con_primas(expr))) - {var}
                    - {f"{_PRIMA}{k}" for k in range(1, 10)})
    except Exception:  # noqa: BLE001 - el camino normal dará el error
        return False


def _sumandos_criba(e: mx.Expr, signo: int = 1):
    if isinstance(e, mx.Add):
        return _sumandos_criba(e.left, signo) + _sumandos_criba(e.right, signo)
    if isinstance(e, mx.Sub):
        return _sumandos_criba(e.left, signo) + _sumandos_criba(e.right, -signo)
    if isinstance(e, mx.Neg):
        return _sumandos_criba(e.arg, -signo)
    return [(signo, e)]


def _factores_criba(e: mx.Expr):
    """Factores de un producto (los divisores como 1/d)."""
    if isinstance(e, mx.Mul):
        return _factores_criba(e.left) + _factores_criba(e.right)
    if isinstance(e, mx.Div):
        return _factores_criba(e.left) + [mx.Div(mx.num(1), e.right)]
    return [e]


def _lineal_criba(arg: mx.Expr, var: str):
    """(α, τ) con arg = α·(var − τ), α racional ≠ 0 y τ sin ``var``; None si no."""
    def parte_var(x):
        if isinstance(x, mx.Sym) and x.name == var:
            return Fraction(1)
        if isinstance(x, mx.Mul):
            for a, b in ((x.left, x.right), (x.right, x.left)):
                if isinstance(b, mx.Sym) and b.name == var:
                    if isinstance(a, mx.Num):
                        return Fraction(a.value)
                    if isinstance(a, mx.Neg) and isinstance(a.arg, mx.Num):
                        return -Fraction(a.arg.value)
        if isinstance(x, mx.Neg):
            v = parte_var(x.arg)
            return -v if v is not None else None
        return None

    def opuesto(r):
        if isinstance(r, mx.Neg):
            return r.arg
        if isinstance(r, mx.Num):
            return mx.num(-Fraction(r.value))
        return mx.Neg(r)

    def cociente(r, alfa):                 # r/α limpio
        if alfa < 0:
            r, alfa = opuesto(r), -alfa
        return r if alfa == 1 else mx.Div(r, mx.num(alfa))

    al = parte_var(arg)
    if al is not None:
        return (al, mx.num(0)) if al else None
    if isinstance(arg, (mx.Add, mx.Sub)):
        sg = 1 if isinstance(arg, mx.Add) else -1
        al = parte_var(arg.left)
        if al and not mx.depends(arg.right, var):
            # α·t ± R = α·(t − (∓R/α))
            r = arg.right if sg < 0 else mx.Neg(arg.right)
            if isinstance(r, mx.Neg) and isinstance(r.arg, mx.Num):
                r = mx.num(-Fraction(r.arg.value))
            return al, cociente(r, al)
        al = parte_var(arg.right)
        if al and not mx.depends(arg.left, var):
            # R ± α·t = (±α)·(t − (−R/(±α)))
            al = al * sg
            r = mx.Neg(arg.left) if not isinstance(arg.left, mx.Num) else \
                mx.num(-Fraction(arg.left.value))
            return al, cociente(r, al)
    return None


def _impulsos_criba(termino: mx.Expr, var: str):
    """Reduce g(var)·c·δ⁽ᵏ⁾(α·var − β) a Σ cⱼ·δ⁽ᵏ⁻ʲ⁾(var − τ) (escala y Leibniz).

    δ⁽ᵏ⁾(α(t − τ)) = δ⁽ᵏ⁾(t − τ)/(|α|·αᵏ); g(t)·δ⁽ᵏ⁾(t − τ) =
    Σⱼ (−1)ʲ·C(k, j)·g⁽ʲ⁾(τ)·δ⁽ᵏ⁻ʲ⁾(t − τ). None si no tiene esa forma.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    deltas, orden, g = [], 0, []
    for fac in _factores_criba(termino):
        if isinstance(fac, mx.Call) and fac.name in ("delta", "dirac") and len(fac.args) == 1:
            deltas.append(fac)
        elif isinstance(fac, mx.Sym) and fac.name.startswith(_PRIMA):
            orden += int(fac.name[len(_PRIMA):])
        else:
            g.append(fac)
    if len(deltas) != 1 or orden > 3:
        return None
    lin = _lineal_criba(deltas[0].args[0], var)
    if lin is None:
        return None
    alfa, tau = lin
    escala = 1 / (abs(alfa) * alfa ** orden)
    G = mx.num(1)
    for fac in g:
        G = fac if (isinstance(G, mx.Num) and G.value == 1) else mx.Mul(G, fac)
    if not mx.depends(G, var):
        return [(G, escala, tau, orden)], False
    salida = []
    dG = G
    for j in range(orden + 1):
        cj = Fraction(math.comb(orden, j)) * (-1) ** j * escala
        salida.append((mx.substitute(dG, var, tau), cj, tau, orden - j))
        dG = DMV.differentiate(dG, var)
    return salida, True


def _texto_coef(c: mx.Expr, k: Fraction) -> tuple[str, int]:
    """Texto del coeficiente k·c (simplificado) sin el signo, y el signo."""
    txt = mx.text(_limpio(mx.Mul(mx.num(k), c))).replace(" ", "")
    signo = 1
    if txt.startswith("-"):
        signo, txt = -1, txt[1:]
    if txt == "1":
        return "", signo
    return (txt if re.fullmatch(r"[\w./^]+(\([^()]*\))?", txt) else f"({txt})"), signo


def criba_simbolica(expr: str, f: str, var: str = "t",
                    trace: Trace | None = None) -> dict:
    """f ∗ Σ gᵢ(var)·cᵢ·δ⁽ᵏⁱ⁾(αᵢ·var − βᵢ) por la propiedad de criba (2026-12-07).

    ``expr``: suma de impulsos de orden k ≤ 3, argumento lineal en ``var`` con α
    racional ≠ 0 y β sin ``var`` (puede tener letras), pesos cᵢ sin ``var`` y
    factores gᵢ(var) suaves. Reglas: δ⁽ᵏ⁾(α(t − τ)) = δ⁽ᵏ⁾(t − τ)/(|α|αᵏ),
    g·δ⁽ᵏ⁾(t − τ) = Σⱼ (−1)ʲC(k,j)g⁽ʲ⁾(τ)δ⁽ᵏ⁻ʲ⁾(t − τ) y f ∗ δ⁽ᵐ⁾(t − τ) = f⁽ᵐ⁾(t − τ).
    ``f``: expresión en ``var`` o función abstracta «F(var)» (resultado con F′, F″…).
    Hipótesis declaradas: f de clase Cᵐ cerca de var − τ y g de clase Cᵏ cerca de τ.
    Segundo camino: con las letras sustituidas por racionales y la f abstracta por
    funciones de prueba, el resultado debe coincidir con la convolución concreta del
    motor (``leer`` + ``convolucion_con_impulsos``, implementación independiente de
    la escala y de Leibniz) en varios puntos.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    trace = trace if trace is not None else Trace()
    try:
        E = mx.parse(_con_primas(normaliza_escalon(expr)))
    except Exception as exc:  # noqa: BLE001
        raise _error("BAD_INPUT", f"expr no se lee: {exc}") from None
    impulsos = []          # (coef expr, coef racional, τ, orden)
    con_g = False
    for signo, t in _sumandos_criba(E):
        red = _impulsos_criba(t, var)
        if red is None:
            raise _no(f"la criba simbólica admite sumas de g({var})·c·δ⁽ᵏ⁾(α·{var} − β) con "
                      f"α racional ≠ 0, k ≤ 3; «{_sin_primas(mx.text(t))}» no lo es")
        lista, usa_g = red
        con_g |= usa_g
        impulsos += [(c, signo * k, tau, o) for c, k, tau, o in lista]
    letras = set()
    for c, _, tau, _ in impulsos:
        letras |= mx.variables(c) | mx.variables(tau)
    letras -= {var}
    abstracta = funcion_abstracta(f, var)
    if abstracta is None:
        try:
            F = mx.parse(str(f))
        except Exception as exc:  # noqa: BLE001
            raise _error("BAD_INPUT", f"f no se lee: {exc}") from None
        if mx.variables(F) - {var}:
            raise _no("f con letras además de la variable: fuera de alcance")
    orden_max = max(o for *_, o in impulsos)
    if abstracta is None:
        derivadas = [F]                      # solo hasta el orden que hace falta
        for _ in range(orden_max):
            derivadas.append(DMV.differentiate(derivadas[-1], var))
    piezas_txt = []
    for c, k, tau, o in impulsos:
        if k == 0:
            continue
        menos = None                        # τ = −m: var + m
        if isinstance(tau, mx.Num) and tau.value < 0:
            menos = mx.num(-Fraction(tau.value))
        elif isinstance(tau, mx.Neg):
            menos = tau.arg
        elif isinstance(tau, mx.Div) and isinstance(tau.left, mx.Neg):
            menos = mx.Div(tau.left.arg, tau.right)
        if isinstance(tau, mx.Num) and tau.value == 0:
            desplazado = mx.Sym(var)
        elif menos is not None:
            desplazado = mx.Add(mx.Sym(var), menos)
        else:
            desplazado = mx.Sub(mx.Sym(var), tau)
        if abstracta is not None:
            cuerpo = f"{abstracta}{chr(39) * o}({mx.text(desplazado)})"
        else:
            cuerpo = mx.text(mx.substitute(derivadas[o], var, desplazado))
        ct, sg = _texto_coef(c, k)
        piezas_txt.append(("-" if sg < 0 else "") + (cuerpo if not ct else f"{ct}*({cuerpo})"))
    resultado = " + ".join(piezas_txt).replace("+ -", "- ") or "0"
    trace.regla("distribucion.criba_simbolica",
                f"{f} ∗ ({_sin_primas(mx.text(E))}) = {resultado}",
                why="∫ f(t − λ)·δ⁽ᵐ⁾(λ − τ) dλ = f⁽ᵐ⁾(t − τ); δ⁽ᵏ⁾(αx) = δ⁽ᵏ⁾(x)/(|α|αᵏ); "
                    "g·δ⁽ᵏ⁾ por la regla de Leibniz")
    hip = f"f de clase C^{orden_max} cerca de {var} − τ" if orden_max else f"f continua en {var} − τ"
    if con_g:
        hip += "; los factores g de clase C^k cerca de τ"
    trace.hipotesis("distribucion.criba_continuidad", hip, "condición de la propiedad de criba")

    # segundo camino: instancias concretas por el motor ordinario
    pruebas = ([p.format(v=var) for p in _PRUEBAS_ABSTRACTA] if abstracta is not None
               else [str(f)])
    instancias = [dict(zip(sorted(letras), _MUESTRAS_CRIBA[i:] + _MUESTRAS_CRIBA[:i]))
                  for i in range(len(_MUESTRAS_CRIBA))] if letras else [{}]
    comprobadas = 0
    for prueba in pruebas:
        Fp = mx.parse(prueba)
        dFp = [Fp]
        for _ in range(orden_max):
            dFp.append(DMV.differentiate(dFp[-1], var))
        for valores in instancias:
            Ei = E
            for kk, v in valores.items():
                Ei = mx.substitute(Ei, kk, mx.num(v))
            D = leer(_sin_primas(mx.text(Ei)), var, Trace())
            concreta = convolucion_con_impulsos(Fp, D, Trace())
            for x in (-1.3, 0.4, 2.2):
                esperado = sum(
                    float(k) * float(_sust_criba(c, valores, numero=True)) *
                    mx.valor_real(dFp[o], {var: x - float(_sust_criba(tau, valores, numero=True))})
                    for c, k, tau, o in impulsos)
                if abs(mx.valor_real(concreta, {var: x}) - esperado) > 1e-9 * max(1, abs(esperado)):
                    raise _error("DISCREPANT", "la criba simbólica no coincide con la "
                                               "convolución concreta")
                comprobadas += 1
    trace.verificacion("distribucion.criba_contraste",
                       f"{comprobadas} puntos: instancias concretas (letras = "
                       f"{', '.join(map(str, _MUESTRAS_CRIBA))}"
                       + ("; f = funciones de prueba" if abstracta else "")
                       + ") coinciden con leer + convolucion_con_impulsos")
    return {"resultado": resultado, "abstracta": abstracta,
            "parametros": sorted(letras), "hipotesis": hip}


def _sust_criba(e: mx.Expr, valores: dict, numero: bool = False):
    for k, v in valores.items():
        e = mx.substitute(e, k, mx.num(v))
    if numero:
        return mx.valor_real(e, {})
    return mx.text(e)


# ---------------------------------------------------------------------------
# entrada abstracta ∗ núcleo a trozos, y sumas de convoluciones (2026-12-07)
# ---------------------------------------------------------------------------

def _simpson(fun, a: float, b: float, n: int = 2000) -> float:
    """∫ₐᵇ fun con Simpson compuesto; extremos infinitos con λ = c ± u/(1 − u)."""
    if a == b:
        return 0.0
    if math.isinf(a) and math.isinf(b):
        return _simpson(fun, a, 0.0, n) + _simpson(fun, 0.0, b, n)
    if math.isinf(b):
        g = lambda u: fun(a + u / (1 - u)) / (1 - u) ** 2
        return _simpson(g, 0.0, 1.0 - 1e-9, n)
    if math.isinf(a):
        g = lambda u: fun(b - u / (1 - u)) / (1 - u) ** 2
        return _simpson(g, 0.0, 1.0 - 1e-9, n)
    h = (b - a) / n
    total = fun(a) + fun(b)
    for i in range(1, n):
        total += (4 if i % 2 else 2) * fun(a + i * h)
    return total * h / 3


_PRUEBAS_INTEGRABLES = ("exp(-{v}^2)", "exp(-({v} - 1/3)^2)*(1 + {v}/2)")


def _texto_limite(var: str, p: Punto | None, infinito: str) -> str:
    if p is None:
        return infinito
    if p.aproximado:                      # posición solo numérica: ≈ con 12 cifras
        return f"{var} - {p.x:.12g}" if p.x >= 0 else f"{var} + {-p.x:.12g}"
    return _desplazado(var, p).replace("−", "-")


def convolucion_abstracta(expr: str, f: str, var: str = "t",
                          trace: Trace | None = None) -> dict:
    """x ∗ h con x = «F(var)» abstracta y h una distribución concreta (tramos e impulsos).

    Cada tramo (a, b) de h con expresión h(λ) aporta ∫_{var−b}^{var−a} h(var − s)·x(s) ds
    (cambio s = var − λ); si h es constante en el tramo, c·∫ x(s) ds. Cada impulso
    c·δ⁽ᵏ⁾(λ − p) aporta c·x⁽ᵏ⁾(var − p). Hipótesis declarada: x localmente integrable y
    las integrales convergen (y x de clase Cᵏ si hay δ⁽ᵏ⁾). Segundo camino: con x
    sustituida por dos funciones de prueba gaussianas, ∫ h(λ)·x(t − λ) dλ calculada en λ
    (tramo a tramo, cuadratura de Simpson) coincide con el resultado calculado en s.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    trace = trace if trace is not None else Trace()
    nombre = funcion_abstracta(f, var)
    if nombre is None:
        raise _no("convolucion_abstracta necesita una entrada abstracta «x(t)»")
    if _letras_nucleo(str(expr), var):
        return _conv_abstracta_letras(str(expr), nombre, f, var, trace)
    try:
        D = leer(normaliza_escalon(str(expr)), var, Trace())
    except (UnsupportedError, ValidationError) as exc:
        raise _no(f"h no se lee como distribución concreta: {exc}") from None
    aproximada = D.aproximada
    s = "s" if var != "s" else "τ"
    partes, terminos = [], []
    orden_max = 0
    for tr in D.tramos:
        if _es_cero(tr.expr):
            continue
        lo = _texto_limite(var, tr.hasta, "-∞")
        hi = _texto_limite(var, tr.desde, "+∞")
        K = _limpio(mx.substitute(tr.expr, var, mx.Sub(mx.Sym(var), mx.Sym(s))))
        integral = f"∫_{{{lo}}}^{{{hi}}} {nombre}({s}) d{s}"
        if not mx.depends(K, var) and not mx.depends(K, s):
            ct, sg = _texto_coef(K, Fraction(1))
            partes.append(("-" if sg < 0 else "") + (f"{ct}*{integral}" if ct else integral))
        else:
            partes.append(f"∫_{{{lo}}}^{{{hi}}} ({mx.text(K)})·{nombre}({s}) d{s}")
        terminos.append(("tramo", tr, K))
    for imp in D.impulsos:
        orden_max = max(orden_max, imp.orden)
        cuerpo = f"{nombre}{chr(39) * imp.orden}({_texto_limite(var, imp.posicion, '')})"
        if imp.posicion.aproximado and not mx.variables(imp.area):
            v = mx.valor_real(imp.area, {})
            ct, sg = f"{abs(v):.12g}", (-1 if v < 0 else 1)
        else:
            ct, sg = _texto_coef(imp.area, Fraction(1))
        partes.append(("-" if sg < 0 else "") + (f"{ct}*({cuerpo})" if ct else cuerpo))
        terminos.append(("impulso", imp, None))
    if not partes:
        return {"resultado": "0", "hipotesis": "ninguna", "aproximado": False}
    resultado = " + ".join(partes).replace("+ -", "- ")
    if aproximada:
        trace.aviso("distribucion.conv_abstracta_aprox",
                    "hay posiciones que solo se conocen numéricamente (raíces sin forma "
                    "cerrada): los límites y áreas marcados se dan con 12 cifras",
                    after="resultado aproximado")
    hip = f"{nombre} localmente integrable y las integrales convergen"
    if orden_max:
        hip += f"; {nombre} de clase C^{orden_max}"
    trace.regla("distribucion.conv_abstracta", f"{f} ∗ ({expr}) = {resultado}",
                why="(x ∗ h)(t) = ∫ h(λ)·x(t − λ) dλ; con s = t − λ cada tramo (a, b) de h da "
                    "∫_{t−b}^{t−a} h(t − s)·x(s) ds y cada δ⁽ᵏ⁾(λ − p) da x⁽ᵏ⁾(t − p)")
    trace.hipotesis("distribucion.conv_abstracta_hip", hip, "existencia de la convolución")

    comprobadas = 0
    for prueba in _PRUEBAS_INTEGRABLES:
        Fp = mx.parse(prueba.format(v=s))
        dF = [Fp]
        for _ in range(orden_max):
            dF.append(DMV.differentiate(dF[-1], s))
        xf = lambda y, k=0: mx.valor_real(dF[k], {s: y})
        for t0 in (-1.3, 0.4, 2.2):
            directo = en_s = 0.0
            for tipo, obj, K in terminos:
                if tipo == "tramo":
                    a = -math.inf if obj.desde is None else obj.desde.x
                    b = math.inf if obj.hasta is None else obj.hasta.x
                    directo += _simpson(lambda lam: mx.valor_real(obj.expr, {var: lam}) *
                                        xf(t0 - lam), a, b)
                    en_s += _simpson(lambda y: mx.valor_real(K, {var: t0, s: y}) * xf(y),
                                     t0 - b, t0 - a)
                else:
                    v = mx.valor_real(obj.area, {}) * xf(t0 - obj.posicion.x, obj.orden)
                    directo += v
                    en_s += v
            if abs(directo - en_s) > 1e-6 * max(1.0, abs(directo)):
                raise _error("DISCREPANT", "x ∗ h no coincide con la integral directa")
            comprobadas += 1
    trace.verificacion("distribucion.conv_abstracta_contraste",
                       f"{comprobadas} puntos: ∫ h(λ)x(t − λ) dλ (Simpson) = resultado en s, "
                       "con x gaussianas de prueba")
    return {"resultado": resultado, "hipotesis": hip, "aproximado": aproximada}


def _letras_nucleo(expr: str, var: str) -> set[str]:
    try:
        E = mx.parse(_con_primas(normaliza_escalon(_expandir(expr.replace("**", "^")))))
    except Exception:  # noqa: BLE001
        return set()
    return {v for v in mx.variables(E) if v != var and not v.startswith(_PRIMA)}


_ESCALONES = ("escalon", "heaviside", "u")


def _sumandos_letras(expr: str, var: str):
    """Términos de h con letras: [("esc", G, signo, α, τ)] o [("imp", c, k, τ, orden)].

    Cada término es G(var)·u(α·var − β) (un escalón como mucho; sin escalón, G en toda
    la recta) o g(var)·c·δ⁽ᵏ⁾(α·var − β), con α racional ≠ 0 y β sin ``var``."""
    E = mx.parse(_con_primas(normaliza_escalon(_expandir(expr.replace("**", "^")))))
    salida = []
    for signo, t in _sumandos_criba(E):
        facs = _factores_criba(t)
        if any(isinstance(f, mx.Call) and f.name in ("delta", "dirac") for f in facs):
            red = _impulsos_criba(t, var)
            if red is None:
                raise _no(f"término «{_sin_primas(mx.text(t))}»: la δ tiene que ser "
                          f"δ⁽ᵏ⁾(α·{var} − β), α racional ≠ 0, k ≤ 3")
            salida += [("imp", c, signo * k, tau, o) for c, k, tau, o in red[0]]
            continue
        escalones = [f for f in facs if isinstance(f, mx.Call) and f.name in _ESCALONES
                     and len(f.args) == 1]
        resto = [f for f in facs if f not in escalones]
        if len(escalones) > 1:
            raise _no(f"término «{mx.text(t)}»: con letras, un escalón por término")
        G = mx.num(1)
        for f in resto:
            G = f if (isinstance(G, mx.Num) and G.value == 1) else mx.Mul(G, f)
        if any(isinstance(n, mx.Call) and n.name in _ESCALONES for n in _nodos(G)):
            raise _no(f"término «{mx.text(t)}»: el escalón tiene que ser un factor")
        if not escalones:
            salida.append(("esc", G, signo, None, None))
            continue
        lin = _lineal_criba(escalones[0].args[0], var)
        if lin is None:
            raise _no(f"término «{mx.text(t)}»: el escalón tiene que ser u(α·{var} − β), "
                      "α racional ≠ 0 y β sin la variable")
        alfa, tau = lin
        salida.append(("esc", G, signo, alfa, tau))
    return salida


def _nodos(e: mx.Expr):
    yield e
    for campo in getattr(e, "__dataclass_fields__", {}):
        v = getattr(e, campo)
        if isinstance(v, mx.Expr):
            yield from _nodos(v)
        elif isinstance(v, tuple):
            for w in v:
                if isinstance(w, mx.Expr):
                    yield from _nodos(w)


def _menos(var: str, tau) -> str:
    """Texto de var − τ."""
    if tau is None:
        return None
    if isinstance(tau, mx.Num) and tau.value == 0:
        return var
    if isinstance(tau, mx.Num) and tau.value < 0:
        return f"{var} + {mx.text(mx.num(-Fraction(tau.value)))}"
    if isinstance(tau, mx.Neg):
        return f"{var} + {mx.text(tau.arg)}"
    txt = mx.text(tau)
    return f"{var} - {txt}" if re.fullmatch(r"[\w.^/*]+", txt) else f"{var} - ({txt})"


def _conv_abstracta_letras(expr: str, nombre: str, f: str, var: str,
                           trace: Trace) -> dict:
    """x ∗ h con x abstracta y h con letras (2026-12-07), término a término:
    G(t)·u(t − τ) → ∫_{−∞}^{t−τ} G(t − s)·x(s) ds; G(t)·u(τ − t) → ∫_{t−τ}^{+∞};
    G sin escalón → ∫_{−∞}^{+∞}; dos términos ±G con escalones del mismo sentido se
    juntan en una integral orientada ∫_{t−τ₂}^{t−τ₁} (válida sea cual sea el orden de
    τ₁ y τ₂); c·δ⁽ᵏ⁾(t − τ) → c·x⁽ᵏ⁾(t − τ). Segundo camino: con las letras sustituidas
    por racionales, el núcleo concreto se lee con ``leer`` (que ordena los tramos) y
    ∫ h(λ)x(t − λ) dλ por Simpson coincide con el resultado evaluado en s."""
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    try:
        terminos = _sumandos_letras(expr, var)
    except (UnsupportedError, ValidationError):
        raise
    except Exception as exc:  # noqa: BLE001
        raise _no(f"h no se lee: {exc}") from None
    s = "s" if var != "s" else "τ"
    integrales = []     # (signo, K(var, s), lo τ|None, hi τ|None)  lo/hi como «var − τ»
    usados = set()
    escs = [(i, t) for i, t in enumerate(terminos) if t[0] == "esc"]
    for i, (_, G, sg, al, tau) in escs:
        if i in usados:
            continue
        usados.add(i)
        K = _limpio(mx.substitute(G, var, mx.Sub(mx.Sym(var), mx.Sym(s))))
        if al is None:
            integrales.append((sg, K, None, None))
            continue
        pareja = None
        for j, (_, G2, sg2, al2, tau2) in escs:
            if j in usados or al2 is None or sg2 != -sg or (al2 > 0) != (al > 0):
                continue
            if mx.text(_limpio(G2)) == mx.text(_limpio(G)):
                pareja = (j, tau2)
                break
        if pareja is not None:
            usados.add(pareja[0])
            tau2 = pareja[1]
            if al > 0:     # ∫_{−∞}^{t−τ} − ∫_{−∞}^{t−τ₂} = ∫_{t−τ₂}^{t−τ}
                integrales.append((sg, K, tau2, tau))
            else:          # ∫_{t−τ}^{∞} − ∫_{t−τ₂}^{∞} = ∫_{t−τ}^{t−τ₂}
                integrales.append((sg, K, tau, tau2))
        elif al > 0:
            integrales.append((sg, K, None, tau))
        else:
            integrales.append((sg, K, tau, None))
    impulsos = [(c, k, tau, o) for _, c, k, tau, o in (t for t in terminos if t[0] == "imp")
                if k != 0]
    partes = []
    for sg, K, lo, hi in integrales:
        lo_t = "-∞" if lo is None else _menos(var, lo)
        hi_t = "+∞" if hi is None else _menos(var, hi)
        integral = f"∫_{{{lo_t}}}^{{{hi_t}}} {nombre}({s}) d{s}"
        if not mx.depends(K, var) and not mx.depends(K, s):
            ct, sgc = _texto_coef(K, Fraction(sg))
            partes.append(("-" if sgc < 0 else "") + (f"{ct}*{integral}" if ct else integral))
        else:
            ct, sgc = _texto_coef(mx.num(1), Fraction(sg))
            partes.append(("-" if sgc < 0 else "") +
                          f"∫_{{{lo_t}}}^{{{hi_t}}} ({mx.text(K)})·{nombre}({s}) d{s}")
    orden_max = 0
    for c, k, tau, o in impulsos:
        orden_max = max(orden_max, o)
        cuerpo = f"{nombre}{chr(39) * o}({_menos(var, tau)})"
        ct, sgc = _texto_coef(c, k)
        partes.append(("-" if sgc < 0 else "") + (f"{ct}*({cuerpo})" if ct else cuerpo))
    if not partes:
        return {"resultado": "0", "hipotesis": "ninguna", "aproximado": False}
    resultado = " + ".join(partes).replace("+ -", "- ")
    letras = set()
    for _, K, lo, hi in integrales:
        for e in (K, lo, hi):
            if e is not None:
                letras |= mx.variables(e)
    for c, _, tau, _ in impulsos:
        letras |= mx.variables(c) | mx.variables(tau)
    letras -= {var, s}
    hip = (f"{nombre} localmente integrable y las integrales convergen; los límites "
           "son orientados (∫_a^b = −∫_b^a), así que vale sea cual sea el orden de las letras")
    if orden_max:
        hip += f"; {nombre} de clase C^{orden_max}"
    trace.regla("distribucion.conv_abstracta_letras", f"{f} ∗ ({expr}) = {resultado}",
                why="término a término: G(t)u(t − τ) da ∫_{−∞}^{t−τ} G(t − s)x(s) ds, "
                    "G(t)u(τ − t) da ∫_{t−τ}^{∞}, y c·δ⁽ᵏ⁾(t − τ) da c·x⁽ᵏ⁾(t − τ)")
    trace.hipotesis("distribucion.conv_abstracta_hip", hip, "existencia de la convolución")

    # segundo camino: letras → racionales, núcleo concreto por leer, integral directa
    muestras = [dict(zip(sorted(letras), _MUESTRAS_CRIBA[i:] + _MUESTRAS_CRIBA[:i]))
                for i in range(len(_MUESTRAS_CRIBA))]
    muestras.append(dict(zip(sorted(letras), reversed(_MUESTRAS_CRIBA))))
    comprobadas = 0
    texto_h = _con_primas(normaliza_escalon(_expandir(expr.replace("**", "^"))))
    for valores in muestras:
        Ei = mx.parse(texto_h)
        for kk, v in valores.items():
            Ei = mx.substitute(Ei, kk, mx.num(v))
        try:
            D = leer(_sin_primas(mx.text(Ei)), var, Trace())
        except (UnsupportedError, ValidationError):
            raise _no("la instancia concreta del núcleo no se lee: no se puede contrastar")
        sust = lambda e: None if e is None else float(_sust_criba(e, valores, numero=True))
        for prueba in _PRUEBAS_INTEGRABLES:
            Fp = mx.parse(prueba.format(v=s))
            dF = [Fp]
            for _ in range(orden_max):
                dF.append(DMV.differentiate(dF[-1], s))
            xf = lambda y, k=0: mx.valor_real(dF[k], {s: y})
            for t0 in (-1.3, 0.4, 2.2):
                directo = 0.0
                for tr in D.tramos:
                    if _es_cero(tr.expr):
                        continue
                    a = -math.inf if tr.desde is None else tr.desde.x
                    b = math.inf if tr.hasta is None else tr.hasta.x
                    directo += _simpson(lambda lam: mx.valor_real(tr.expr, {var: lam}) *
                                        xf(t0 - lam), a, b)
                for imp in D.impulsos:
                    directo += mx.valor_real(imp.area, {}) * xf(t0 - imp.posicion.x, imp.orden)
                en_s = 0.0
                for sg, K, lo, hi in integrales:
                    Ki = K
                    for kk, v in valores.items():
                        Ki = mx.substitute(Ki, kk, mx.num(v))
                    a = -math.inf if lo is None else t0 - sust(lo)
                    b = math.inf if hi is None else t0 - sust(hi)
                    en_s += sg * _simpson(lambda y: mx.valor_real(Ki, {var: t0, s: y}) *
                                          xf(y), a, b)
                for c, k, tau, o in impulsos:
                    en_s += float(k) * sust(c) * xf(t0 - sust(tau), o)
                if abs(directo - en_s) > 1e-6 * max(1.0, abs(directo)):
                    raise _error("DISCREPANT", "x ∗ h con letras no coincide con la "
                                               "instancia concreta")
                comprobadas += 1
    trace.verificacion("distribucion.conv_abstracta_letras_contraste",
                       f"{comprobadas} puntos: letras = racionales en {len(muestras)} "
                       "órdenes distintos; leer + ∫ h(λ)x(t − λ) dλ coincide con el resultado")
    return {"resultado": resultado, "hipotesis": hip, "aproximado": False,
            "parametros": sorted(letras)}


def _partes_superiores(texto: str, ops: str) -> list[tuple[str, str]]:
    """Corta ``texto`` por los operadores de ``ops`` fuera de paréntesis; devuelve
    [(operador previo, trozo)]. Un «−»/«+» tras otro operador o al principio es unario."""
    out, prof, actual, op_prev = [], 0, "", "+"
    ultimo = ""
    for ch in texto:
        if ch == "(":
            prof += 1
        elif ch == ")":
            prof -= 1
        if prof == 0 and ch in ops and ultimo not in ("", "(", "*", "/", "^", "+", "-", "∗"):
            out.append((op_prev, actual))
            op_prev, actual = ch, ""
            ultimo = ch
            continue
        actual += ch
        if not ch.isspace():
            ultimo = ch
    out.append((op_prev, actual))
    return out


def _sin_parentesis_exteriores(t: str) -> str:
    t = t.strip()
    while t.startswith("(") and t.endswith(")"):
        prof = 0
        for i, ch in enumerate(t):
            prof += ch == "("
            prof -= ch == ")"
            if prof == 0 and i < len(t) - 1:
                return t
        t = t[1:-1].strip()
    return t


def tiene_convoluciones(texto: str) -> bool:
    return "∗" in str(texto)


def convolucion_combinada(texto: str, var: str = "t",
                          trace: Trace | None = None) -> Distribucion:
    """Σ ±(Aᵢ ∗ Bᵢ) con Aᵢ, Bᵢ distribuciones concretas («∗» = convolución, liga más que
    + y −). Cada producto por ``convolucion_distribuciones``; la suma por
    ``_normalizar``. Segundo camino: la suma evaluada en puntos coincide con la suma
    de los valores de cada convolución, y las áreas de los impulsos con la suma de áreas."""
    trace = trace if trace is not None else Trace()
    texto = normaliza_escalon(str(texto)).replace("−", "-")
    piezas, impulsos, resultados = [], [], []
    for op, termino in _partes_superiores(texto, "+-"):
        if not termino.strip():
            raise _error("BAD_INPUT", "término vacío en la suma de convoluciones")
        factores = _partes_superiores(termino, "∗")
        if len(factores) != 2:
            raise _no(f"cada término tiene que ser A ∗ B; «{termino.strip()}» no lo es")
        A = leer(_sin_parentesis_exteriores(factores[0][1]), var, Trace())
        B = leer(_sin_parentesis_exteriores(factores[1][1]), var, Trace())
        R = convolucion_distribuciones(A, B, trace)
        signo = mx.num(-1 if op == "-" else 1)
        resultados.append((op, R))
        piezas += [Tramo(t.desde, t.hasta, _mul_esc(t.expr, signo)) for t in R.tramos]
        impulsos += [Impulso(i.posicion, _mul_esc(i.area, signo), i.orden) for i in R.impulsos]
        trace.regla("distribucion.conv_termino",
                    f"{op} ({factores[0][1].strip()}) ∗ ({factores[1][1].strip()}) = {R.texto()}")
    S = _normalizar(var, piezas, impulsos)
    # segundo camino: evaluación puntual y áreas
    cortes = sorted({p.x for X in [S] + [r for _, r in resultados] for t in X.tramos
                     for p in (t.desde, t.hasta) if p is not None})
    puntos = [c + d for c in cortes for d in (-0.37, 0.41)] or [0.0]
    for x in puntos + [-50.3, 50.7]:
        suma = sum((-1 if op == "-" else 1) * _valor_en(R, var, x) for op, R in resultados)
        if abs(_valor_en(S, var, x) - suma) > 1e-9 * max(1.0, abs(suma)):
            raise _error("DISCREPANT", "la suma de convoluciones no coincide punto a punto")
    trace.verificacion("distribucion.conv_suma",
                       f"{len(puntos) + 2} puntos: la suma coincide con la suma de los términos")
    return S
