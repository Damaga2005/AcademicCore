# SPDX-License-Identifier: MIT
"""ML-7: integrales de línea y de superficie; Green, Stokes y Gauss por los dos lados.

Curvas y superficies se dan parametrizadas (como en los exámenes):

- curva: ``{"r": ["cos(t)", "sin(t)", "t"], "t": "t", "a": 0, "b": "2*pi"}``; una
  curva a trozos es una lista de esas piezas, recorridas en orden;
- superficie: ``{"r": [...], "u": "u", "v": "v", "limites": [[u, a, b], [v, c, d]],
  "orientacion": 1 | -1}`` con normal r_u × r_v (o la opuesta con −1).

Cada integral se reduce a una iterada de :mod:`multiple` (exacta cuando hay
primitiva, con segundo camino numérico). Los teoremas calculan **los dos lados**
y los comparan: si no coinciden, se dice (orientación, hipótesis o datos).
Las hipótesis (C¹, región simplemente conexa, orientación coherente) se
comprueban donde se puede y se declaran donde no.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import multiple as MI
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

COORDS = ("x", "y", "z")


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _d(e: mx.Expr, v: str) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return MI._limpio(DM.differentiate(e, v))


def _vec(F) -> list[mx.Expr]:
    if not isinstance(F, (list, tuple)) or len(F) not in (2, 3):
        raise _error("BAD_INPUT", "un campo o una parametrización es una lista de 2 o 3 "
                                  "componentes")
    return [MI.leer(c) for c in F]


def _txt(v) -> str:
    return "(" + ", ".join(mx.text(c) for c in v) + ")"


def _sustituye(e: mx.Expr, r: list[mx.Expr]) -> mx.Expr:
    """e(x, y, z) con (x, y, z) = r(t) (simultánea, por nombres temporales)."""
    tmp = {c: f"__{c}" for c in COORDS[:len(r)]}
    for c, t in tmp.items():
        e = mx.substitute(e, c, mx.Sym(t))
    for (c, t), rc in zip(tmp.items(), r):
        e = mx.substitute(e, t, rc)
    return e


def _suma(xs: list[mx.Expr]) -> mx.Expr:
    total = xs[0]
    for x in xs[1:]:
        total = mx.Add(total, x)
    return total


def _producto_escalar(a, b) -> mx.Expr:
    return _suma([mx.Mul(x, y) for x, y in zip(a, b)])


def _vectorial(a, b) -> list[mx.Expr]:
    return [mx.Sub(mx.Mul(a[1], b[2]), mx.Mul(a[2], b[1])),
            mx.Sub(mx.Mul(a[2], b[0]), mx.Mul(a[0], b[2])),
            mx.Sub(mx.Mul(a[0], b[1]), mx.Mul(a[1], b[0]))]


def _norma(v: list[mx.Expr], limites) -> mx.Expr:
    """|v| exacta: si la suma de cuadrados es un monomio cuadrado perfecto
    (sen²u, 2u², 4…) se saca de la raíz con el signo que tiene en la región."""


    R = MI._limpio(_suma([mx.Pow(c, mx.Num(2)) for c in v]))
    try:
        rac = MI._racional(R)
    except Exception:  # noqa: BLE001
        rac = None
    if isinstance(rac, mx.Div) and mx.variables(rac.right):
        # √(N/D) = √N/√D, con N y D del signo que tienen en la región (> 0)
        n, d = MI._limpio(rac.left), MI._limpio(rac.right)
        if _signos(d, limites) <= {-1, 0}:
            n, d = MI._limpio(mx.Neg(n)), MI._limpio(mx.Neg(d))
        n = MI._limpio(MI._pitagoras(n))
        if _signos(d, limites) <= {1, 0} and _signos(n, limites) <= {1, 0}:
            return MI._limpio(mx.Div(_raiz_de(n, limites), _raiz_de(d, limites)))
    return _raiz_de(R, limites)


def _raiz_de(R: mx.Expr, limites) -> mx.Expr:
    from fractions import Fraction

    from academic_core.domain.circuits.mathlab import poly as P

    raiz = mx.Root(2, R)
    largos = sorted(n for n in mx.variables(R) if len(n) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(R)]
    ida = dict(zip(largos, libres))
    Rr = R
    for n, c in ida.items():
        Rr = mx.substitute(Rr, n, mx.Sym(c))
    try:
        p = P.as_poly(Rr)
    except Exception:  # noqa: BLE001
        return MI._limpio(raiz)
    resto = None
    if len(p) != 1:
        # factor monomio cuadrado común: √(u²·(4u² + 1)) = |u|·√(4u² + 1)
        nombres = {n for m in p for n, _ in m}
        comun = []
        for n in sorted(nombres):
            e = min(P.mono_exp(m, n) for m in p)
            if e >= 2:
                comun.append((n, e - e % 2))
        if not comun:
            return MI._limpio(raiz)
        cm = tuple(comun)
        resto = {P.mono_div(m, cm): cc for m, cc in p.items()}
        resto_e = P.to_expr(resto)
        for n, cc in ida.items():
            resto_e = mx.substitute(resto_e, cc, mx.Sym(n))
        p = {cm: Fraction(1)}
    (mono, c), = p.items()
    if c <= 0 or any(e % 2 for _, e in mono):
        return MI._limpio(raiz)
    rc = MI.leer(1)
    num, den = c.numerator, c.denominator
    import math
    rn, rd = math.isqrt(num), math.isqrt(den)
    k = (MI.leer(Fraction(rn, rd)) if rn * rn == num and rd * rd == den
         else mx.Root(2, MI.leer(c)))
    g = P.to_expr({tuple((n, e // 2) for n, e in mono): Fraction(1)}) if mono else rc
    for n, cc in ida.items():
        g = mx.substitute(g, cc, mx.Sym(n))
    signos = _signos(g, limites)
    if signos == {1} or signos == {1, 0}:
        out = mx.Mul(k, g)
    elif signos <= {-1, 0}:
        out = mx.Neg(mx.Mul(k, g))
    else:
        out = mx.Mul(k, mx.Call("abs", (g,)))
    if resto is not None:
        out = mx.Mul(out, mx.Root(2, resto_e))
    return MI._limpio(out)


def _signos(g: mx.Expr, limites) -> set[int]:
    """Signo de g en una rejilla de la región (límites constantes o dependientes)."""
    L = [(str(v), MI.leer(a), MI.leer(b)) for v, a, b in limites]
    out: set[int] = set()

    def rec(k: int, env: dict):
        if k < 0:
            val = mx.valor_real(g, env)
            if val is not None:
                out.add(0 if abs(val) < 1e-12 else (1 if val > 0 else -1))
            return
        v, a, b = L[k]
        fa, fb = float(mx.valor_real(a, env)), float(mx.valor_real(b, env))
        for i in range(1, 24):
            rec(k - 1, {**env, v: fa + (fb - fa) * i / 24})
    rec(len(L) - 1, {})
    return out


@dataclass(frozen=True)
class Valor:
    exacto: mx.Expr | None
    numerico: float

    def texto(self) -> str:
        return MI.Resultado(self.exacto, self.numerico, True).texto()


def _suma_valores(vals: list[MI.Resultado]) -> Valor:
    num = sum(v.numerico for v in vals)
    if all(v.exacto is not None for v in vals):
        return Valor(MI._limpio(_suma([v.exacto for v in vals])), num)
    return Valor(None, num)


# ---------------------------------------------------------------------------
# operadores
# ---------------------------------------------------------------------------


def rotacional(F, trace: Trace | None = None) -> list[mx.Expr]:
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) == 2:
        r = [MI._limpio(mx.Sub(_d(F[1], "x"), _d(F[0], "y")))]
        trace.regla("vect.rot2", f"∂Q/∂x − ∂P/∂y = {mx.text(r[0])}",
                    why="rotacional escalar en el plano (lo que integra Green)")
        return r
    P, Q, R = F
    r = [MI._limpio(mx.Sub(_d(R, "y"), _d(Q, "z"))), MI._limpio(mx.Sub(_d(P, "z"), _d(R, "x"))),
         MI._limpio(mx.Sub(_d(Q, "x"), _d(P, "y")))]
    trace.regla("vect.rot", f"∇ × F = (R_y − Q_z, P_z − R_x, Q_x − P_y) = {_txt(r)}")
    return r


def divergencia(F, trace: Trace | None = None) -> mx.Expr:
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    d = MI._limpio(_suma([_d(c, v) for c, v in zip(F, COORDS)]))
    trace.regla("vect.div", f"∇ · F = {mx.text(d)}")
    return d


def _es_cero(e: mx.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        iguales, _, _ = V.check_equivalence(e, mx.Num(0))
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mx.variables(e))
    vistos = 0
    for k in range(12):
        env = {n: 0.37 + 0.211 * k - 0.13 * i for i, n in enumerate(nombres)}
        v = mx.valor_real(e, env)
        if v is None:
            continue
        if abs(v) > 1e-9:
            return False
        vistos += 1
    return vistos >= 4


# ---------------------------------------------------------------------------
# campos conservativos
# ---------------------------------------------------------------------------


def potencial(F, trace: Trace | None = None) -> mx.Expr:
    """φ con ∇φ = F: rotacional nulo comprobado y φ por integración sucesiva."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    n = len(F)
    rot = rotacional(F, trace)
    if not all(_es_cero(c) for c in rot):
        trace.regla("vect.no_conservativo", "∇ × F ≠ 0: F no es conservativo",
                    why="un gradiente tiene rotacional nulo (Schwarz)")
        raise _error("NOT_CONSERVATIVE", f"∇ × F = {_txt(rot)} ≠ 0: F no es un gradiente")
    from academic_core.domain.circuits.mathlab import estudio as ES

    singulares = sorted({mx.text(g) for c in F for g, _ in ES._fronteras_con_tipo(c)
                         if mx.variables(g) & set(COORDS)})
    if singulares:
        trace.hipotesis("vect.dominio", "dominio simplemente conexo",
                        "NO garantizado: F no está definida (o no es C¹) donde se anula "
                        + ", ".join(singulares) + "; rot F = 0 solo da potencial en cada "
                        "región simplemente conexa que evite ese conjunto")
        trace.aviso("vect.potencial_local", "rot F = 0 no basta para que F sea conservativo "
                    "en un dominio con agujeros: el potencial que se obtenga es LOCAL (vale "
                    "en regiones simplemente conexas sin " + ", ".join(singulares) + " = 0). "
                    "Ejemplo: (−y, x)/(x² + y²) tiene rot = 0 y circulación 2π alrededor "
                    "del origen")
    else:
        trace.hipotesis("vect.dominio", "dominio simplemente conexo",
                        "F es C¹ en todo el espacio (ℝ² o ℝ³, simplemente conexo): rot F = 0 "
                        "garantiza un potencial global")
    vs = COORDS[:n]
    import itertools
    ordenes = [list(range(n)), list(reversed(range(n)))]
    if n <= 3:
        for p in itertools.permutations(range(n)):
            lp = list(p)
            if lp not in ordenes:
                ordenes.append(lp)

    ultimo_error = None
    for orden in ordenes:
        vs_ord = [vs[i] for i in orden]
        F_ord = [F[i] for i in orden]
        try:
            phi_cand = MI.primitiva(F_ord[0], vs_ord[0], trace)
            valido = True
            for k in range(1, n):
                resto = MI._limpio(mx.Sub(F_ord[k], _d(phi_cand, vs_ord[k])))
                if any(v in mx.variables(resto) for v in vs_ord[:k]):
                    valido = False
                    break
                trace.regla("vect.potencial_paso", f"∂φ/∂{vs_ord[k]} = F_{vs_ord[k]} ⇒ g′({vs_ord[k]}) = {mx.text(resto)}",
                            why="lo que falta de la componente solo puede depender de las variables "
                                "que quedan")
                if not _es_cero(resto):
                    phi_cand = MI._limpio(mx.Add(phi_cand, MI.primitiva(resto, vs_ord[k], trace)))
            if not valido:
                continue
            if all(_es_cero(MI._limpio(mx.Sub(_d(phi_cand, v), c))) for c, v in zip(F, vs)):
                phi = phi_cand
                trace.verificacion("vect.grad_phi", f"∇φ = F comprobado con φ = {mx.text(phi)}")
                return phi
        except UnsupportedError as exc:
            ultimo_error = exc
            continue

    if ultimo_error is not None:
        if singulares:
            raise _no(f"{ultimo_error}. Además, rot F = 0 pero F es singular donde "
                      + ", ".join(singulares) + " = 0: aunque se encontrara un potencial, "
                      "solo sería local; comprueba la circulación alrededor de la "
                      "singularidad (si no es 0, F no es conservativo en un dominio que la "
                      "rodee)") from ultimo_error
        raise ultimo_error
    raise _error("INTERNAL", "no se pudo encontrar un orden de integración válido")


def potencial_vectorial(F, trace: Trace | None = None) -> list[mx.Expr]:
    """G = (P, Q, R) con ∇ × G = F para un campo solenoidal F en ℝ³ (div F = 0).

    Usa el calibre canónico R = 0, integrando:
    P_z = F_y, -Q_z = F_x, y ajustando con una función de (x, y) para que Q_x - P_y = F_z.
    Verificado comprobando que ∇ × G = F componente a componente.
    """
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "el potencial vectorial requiere un campo en ℝ³: F = [Fx, Fy, Fz]")

    div_F = divergencia(F, trace)
    if not _es_cero(div_F):
        trace.regla("vect.no_solenoidal", f"∇ · F = {mx.text(div_F)} ≠ 0: F no es solenoidal",
                    why="un rotacional siempre tiene divergencia nula: div(rot G) = 0")
        raise _error("NOT_SOLENOIDAL", f"∇ · F = {mx.text(div_F)} ≠ 0: F no es un rotacional (no admite potencial vectorial)")

    trace.hipotesis("vect.div_cero", "campo solenoidal", "∇ · F = 0 comprobado en ℝ³")
    trace.regla("vect.gauge", "Elección de calibre G_z = 0",
                why="el potencial vectorial tiene libertad de gradiente ∇ψ; fijar G_z = 0 determina una solución canónica")

    Fx, Fy, Fz = F[0], F[1], F[2]
    P0 = MI.primitiva(Fy, "z", trace)
    Q0 = mx.Neg(MI.primitiva(Fx, "z", trace))

    Q0_x = _d(Q0, "x")
    P0_y = _d(P0, "y")
    H = MI._limpio(mx.Sub(Fz, mx.Sub(Q0_x, P0_y)))

    A = MI.primitiva(H, "x", trace) if not _es_cero(H) else mx.Num(0)

    P = MI._limpio(P0)
    Q = MI._limpio(mx.Add(Q0, A))
    R = mx.Num(0)
    G = [P, Q, R]

    rot_G = rotacional(G, trace)
    for c_rot, c_f, var_nombre in zip(rot_G, F, COORDS):
        dif = MI._limpio(mx.Sub(c_rot, c_f))
        if not _es_cero(dif):
            raise _error("INTERNAL", f"(∇ × G)_{var_nombre} = {mx.text(c_rot)} ≠ F_{var_nombre} = {mx.text(c_f)}")

    trace.verificacion("vect.rot_G_F", f"∇ × G = F comprobado con G = {_txt(G)}")
    return G


# ---------------------------------------------------------------------------
# integrales de línea
# ---------------------------------------------------------------------------


def _piezas(curva) -> list[dict]:
    flat = []

    def rec(it):
        if isinstance(it, (list, tuple)):
            for x in it:
                rec(x)
        elif isinstance(it, dict):
            flat.append(it)
        else:
            raise _error("BAD_INPUT", f"elemento de curva desconocido: {it}")

    rec(curva if isinstance(curva, (list, tuple)) else [curva])
    out = []
    for p in flat:
        if not isinstance(p, dict) or "r" not in p:
            raise _error("BAD_INPUT", "cada pieza de curva es {'r': [...], 't', 'a', 'b'}")
        out.append({"r": _vec(p["r"]), "t": str(p.get("t", "t")),
                    "a": MI.leer(p.get("a", 0)), "b": MI.leer(p.get("b", 1))})
    return out


def _flotante(e) -> float | None:
    """Un límite o coordenada a número, o None si no se deja."""
    v = mx.valor_real(e, {})
    return None if v is None else float(v)


def _muestra_punto(exprs: list[mx.Expr], var: str, t: float) -> tuple[float | None, ...]:
    """[exprs](t) con None donde no hay valor real (misma disciplina que grafica())."""
    out = []
    for e in exprs:
        v = mx.evaluate(e, {var: t})
        out.append(None if v is None or v.imag != 0 else v.real)
    return tuple(out)


def _roto_3d(a: tuple, b: tuple) -> bool:
    """Corte entre dos muestras: NaN o salto mayor que 1e12 (el polo que llega
    como valor finito enorme, igual que en 2D)."""
    for x, y in zip(a, b):
        if x is None or y is None or x != x or y != y:
            return True
        if abs(x) > 1e12 or abs(y) > 1e12:
            return True
    return False


def grafica_curva(curva, puntos: int = 200) -> list:
    """Cada pieza muestreada como polilínea 3D (las planas, en z = 0).

    De la misma entrada parametrizada que se integra: lo que se dibuja es el
    camino recorrido, no una reconstrucción. Sin puntos válidos no hay serie.
    """
    from academic_core.domain.circuits.mathlab import contract as C

    series = []
    for k, p in enumerate(_piezas(curva)):
        a, b = _flotante(p["a"]), _flotante(p["b"])
        if a is None or b is None or not (a < b):
            continue
        r = list(p["r"]) + [mx.Num(0)] * (3 - len(p["r"]))
        mus = [_muestra_punto(r, p["t"], a + (b - a) * j / puntos) for j in range(puntos + 1)]
        xs = tuple(v[0] if v[0] is not None else float("nan") for v in mus)
        ys = tuple(v[1] if v[1] is not None else float("nan") for v in mus)
        zs = tuple(v[2] if v[2] is not None else float("nan") for v in mus)
        if all(v != v for v in xs):
            continue
        rotos = tuple(i for i in range(puntos) if _roto_3d(mus[i], mus[i + 1]))
        series.append(C.Serie3D(f"tramo {k + 1}", xs, ys, zs, rotos))
    return series


def grafica_superficie(S, nu: int = 25, nv: int = 25) -> list:
    """Cada superficie muestreada en malla nu×nv sobre (u, v).

    Los puntos finitos están en r(u, v) por construcción; el visor decide qué
    cuadriláteros pinta (todos los finitos) y cómo los sombrea (normales por
    producto vectorial). Sin puntos válidos no hay malla.
    """
    from academic_core.domain.circuits.mathlab import contract as C

    mallas = []
    piezas = S if isinstance(S, list) else [S]
    for k, Sk in enumerate(piezas):
        try:
            Sk = _superficie(Sk)
        except (ValidationError, UnsupportedError):
            continue
        lim = Sk["limites"]
        # los límites vienen crudos (0, "2*pi"): se leen como en _piezas, y si no
        # se dejan poner en número no hay malla honesta que muestre
        a, b = _flotante(MI.leer(lim[0][1])), _flotante(MI.leer(lim[0][2]))
        c, d = _flotante(MI.leer(lim[1][1])), _flotante(MI.leer(lim[1][2]))
        if None in (a, b, c, d) or not (a < b and c < d):
            continue
        pts = []
        for iu in range(nu):
            u = a + (b - a) * iu / (nu - 1)
            for iv in range(nv):
                v = c + (d - c) * iv / (nv - 1)
                fila = []
                for e in Sk["r"]:
                    w = mx.evaluate(e, {Sk["u"]: u, Sk["v"]: v})
                    fila.append(None if w is None or w.imag != 0 else w.real)
                pts.append((fila[0] if fila[0] is not None else float("nan"),
                            fila[1] if fila[1] is not None else float("nan"),
                            fila[2] if fila[2] is not None else float("nan")))
        if all(all(x != x for x in p) for p in pts):
            continue
        mallas.append(C.Malla3D(f"superficie {k + 1}", nu, nv, tuple(pts)))
    return mallas


def circulacion(F, curva, trace: Trace | None = None) -> Valor:
    """∫_C F·dr = Σ ∫ F(r(t))·r′(t) dt."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    vals = []
    for k, p in enumerate(_piezas(curva)):
        r, t = p["r"], p["t"]
        if len(r) != len(F):
            raise _error("BAD_INPUT", "el campo y la curva tienen dimensiones distintas")
        dr = [_d(c, t) for c in r]
        integrando = MI._limpio(_producto_escalar([_sustituye(c, r) for c in F], dr))
        trace.regla("vect.linea", f"pieza {k + 1}: r({t}) = {_txt(r)}, r′ = {_txt(dr)}, "
                    f"F(r)·r′ = {mx.text(integrando)}",
                    why="∫ F·dr = ∫ F(r(t))·r′(t) dt sobre el parámetro")
        vals.append(MI.iterada(integrando, [[t, p["a"], p["b"]]], trace))
    v = _suma_valores(vals)
    trace.regla("vect.circulacion", f"∫ F·dr = {v.texto()}")
    return v


def linea_escalar(f, curva, trace: Trace | None = None) -> Valor:
    """∫_C f ds = Σ ∫ f(r(t))·|r′(t)| dt."""
    trace = trace if trace is not None else Trace()
    f = MI.leer(f)
    vals = []
    for k, p in enumerate(_piezas(curva)):
        r, t = p["r"], p["t"]
        dr = [_d(c, t) for c in r]
        norma = _norma(dr, [[t, p["a"], p["b"]]])
        integrando = MI._limpio(mx.Mul(_sustituye(f, r), norma))
        trace.regla("vect.ds", f"pieza {k + 1}: |r′({t})| = {mx.text(norma)}, "
                    f"f(r)·|r′| = {mx.text(integrando)}", why="ds = |r′(t)| dt")
        vals.append(MI.iterada(integrando, [[t, p["a"], p["b"]]], trace))
    return _suma_valores(vals)


def circulacion_por_potencial(F, curva, trace: Trace | None = None) -> Valor:
    """Segundo camino para un campo conservativo: φ(final) − φ(inicio)."""
    trace = trace if trace is not None else Trace()
    phi = potencial(F, trace)
    piezas = _piezas(curva)
    ini = [MI._limpio(mx.substitute(c, piezas[0]["t"], piezas[0]["a"])) for c in piezas[0]["r"]]
    fin = [MI._limpio(mx.substitute(c, piezas[-1]["t"], piezas[-1]["b"])) for c in piezas[-1]["r"]]
    a = MI._limpio(_sustituye(phi, ini))
    b = MI._limpio(_sustituye(phi, fin))
    val = MI._limpio(mx.Sub(b, a))
    trace.regla("vect.barrow_linea", f"φ{_txt(fin)} − φ{_txt(ini)} = {mx.text(val)}",
                why="teorema fundamental de las integrales de línea")
    return Valor(val, float(mx.valor_real(val, {})))


# ---------------------------------------------------------------------------
# integrales de superficie
# ---------------------------------------------------------------------------


def _superficie(S) -> dict:
    if not isinstance(S, dict) or "r" not in S or "limites" not in S:
        raise _error("BAD_INPUT", "superficie: {'r': [x, y, z], 'u', 'v', 'limites', "
                                  "'orientacion'}")
    r = _vec(S["r"])
    if len(r) != 3:
        raise _error("BAD_INPUT", "una superficie vive en ℝ³: tres componentes")
    lim = S["limites"]
    u = str(S.get("u", lim[0][0]))
    v = str(S.get("v", lim[1][0]))
    o = int(S.get("orientacion", 1))
    if o not in (1, -1):
        raise _error("BAD_INPUT", "orientacion = 1 o −1")
    return {"r": r, "u": u, "v": v, "limites": lim, "o": o}


def _normal(S: dict, trace: Trace) -> list[mx.Expr]:
    ru = [_d(c, S["u"]) for c in S["r"]]
    rv = [_d(c, S["v"]) for c in S["r"]]
    N = [MI._limpio(c if S["o"] > 0 else mx.Neg(c)) for c in _vectorial(ru, rv)]
    trace.regla("vect.normal", f"r_{S['u']} = {_txt(ru)}, r_{S['v']} = {_txt(rv)}, "
                f"N = {'' if S['o'] > 0 else '−'}r_{S['u']} × r_{S['v']} = {_txt(N)}",
                why="vector normal de la parametrización (con la orientación pedida)")
    return N


def flujo(F, S, trace: Trace | None = None) -> Valor:
    """∬_S F·dS = ∬ F(r(u,v))·N du dv."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    piezas = S if isinstance(S, list) else [S]
    vals = []
    for k, Sk in enumerate(piezas):
        Sk = _superficie(Sk)
        N = _normal(Sk, trace)
        integrando = MI._limpio(_producto_escalar([_sustituye(c, Sk["r"]) for c in F], N))
        trace.regla("vect.flujo", f"superficie {k + 1}: F(r)·N = {mx.text(integrando)}",
                    why="dS = N du dv con N = r_u × r_v")
        vals.append(MI.iterada(integrando, Sk["limites"], trace))
    v = _suma_valores(vals)
    trace.regla("vect.flujo_total", f"∬ F·dS = {v.texto()}")
    return v


def superficie_escalar(f, S, trace: Trace | None = None) -> Valor:
    """∬_S f dS = ∬ f(r)·|N| du dv (área con f = 1)."""
    trace = trace if trace is not None else Trace()
    f = MI.leer(f)
    piezas = S if isinstance(S, list) else [S]
    vals = []
    for Sk in piezas:
        Sk = _superficie(Sk)
        N = _normal(Sk, trace)
        norma = _norma(N, Sk["limites"])
        integrando = MI._limpio(mx.Mul(_sustituye(f, Sk["r"]), norma))
        trace.regla("vect.dS", f"|N| = {mx.text(norma)}, f·|N| = {mx.text(integrando)}",
                    why="dS = |r_u × r_v| du dv")
        vals.append(MI.iterada(integrando, Sk["limites"], trace))
    return _suma_valores(vals)


# ---------------------------------------------------------------------------
# teoremas: los dos lados
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Teorema:
    nombre: str
    lado_a: tuple[str, Valor]
    lado_b: tuple[str, Valor] | None
    coinciden: bool | None

    def texto(self) -> str:
        t = f"{self.lado_a[0]} = {self.lado_a[1].texto()}"
        if self.lado_b is not None:
            t += f"; {self.lado_b[0]} = {self.lado_b[1].texto()}"
            t += "; coinciden" if self.coinciden else "; NO coinciden"
        return t


def _compara(nombre, a, b, trace) -> Teorema:
    if b is None:
        return Teorema(nombre, a, None, None)
    ok = abs(a[1].numerico - b[1].numerico) <= 1e-7 * max(1.0, abs(a[1].numerico))
    if ok:
        trace.verificacion(f"vect.{nombre.lower()}", f"{a[0]} = {b[0]}: los dos lados coinciden",
                           why=f"{nombre} comprobado calculando las dos integrales")
    else:
        trace.aviso(f"vect.{nombre.lower()}_discrepa",
                    f"{a[0]} ≈ {a[1].numerico:.10g} pero {b[0]} ≈ {b[1].numerico:.10g}: revisa "
                    "orientación, que la frontera sea completa o las hipótesis (C¹, "
                    "singularidades dentro de la región)")
    return Teorema(nombre, a, b, ok)


def _malla(L, nombres_salida, mapa, n: int = 16):
    """Puntos (cartesianos) de la región CERRADA: rejilla con los extremos incluidos.

    ``L`` = [(var, lo, hi)] de dentro hacia fuera (límites que pueden depender de
    las variables exteriores); ``mapa`` = expresiones de x, y, z en esas variables.
    Devuelve (puntos, evalua) con ``evalua(params) -> punto`` para refinar."""
    nombres = [v for v, _, _ in L]
    lims = [(MI.compilar(lo, nombres), MI.compilar(hi, nombres)) for _, lo, hi in L]
    comp = [MI.compilar(m, nombres) for m in mapa]
    if any(a is None or b is None for a, b in lims) or any(c is None for c in comp):
        return None, None
    v = [0.0] * len(L)
    params: list[tuple[float, ...]] = []

    def rec(k: int):
        if k < 0:
            params.append(tuple(v))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(n + 1):
            v[k] = a + (b - a) * i / n
            rec(k - 1)
    try:
        rec(len(L) - 1)
    except (ValueError, OverflowError, ZeroDivisionError, TypeError):
        return None, None

    def evalua(pt):
        w = list(pt)
        return {c: f(w) for c, f in zip(nombres_salida, comp)}

    def acota(pt):
        """El punto devuelto a la región (límites dependientes incluidos)."""
        w = list(pt)
        for k in range(len(L) - 1, -1, -1):
            a, b = lims[k][0](w), lims[k][1](w)
            lo_, hi_ = min(a, b), max(a, b)
            w[k] = min(max(w[k], lo_), hi_)
        return tuple(w)
    return params, (evalua, acota)


def _region_cerrada(region, sistema: str):
    """Rejilla de la región de Green/Gauss en cartesianas."""
    if sistema == "cartesianas":
        L = MI._norm_limites(region)
        nombres = [v for v, _, _ in L]
        salida = [c for c in COORDS if c in nombres]
        return _malla(L, salida, [mx.Sym(c) for c in salida])
    cambio, _, _ = MI._CAMBIOS[sistema]
    L = MI._norm_limites([[MI._con_alias(x, sistema) for x in item] for item in region])
    salida = list(cambio)
    return _malla(L, salida, [MI.leer(cambio[c]) for c in salida])


def _superficie_cerrada(S):
    piezas = S if isinstance(S, list) else [S]
    todos = []
    for Sk in piezas:
        Sk = _superficie(Sk)
        L = MI._norm_limites(Sk["limites"])
        pts, fn = _malla(L, list(COORDS), Sk["r"])
        if pts is None:
            return None
        todos.append((pts, fn))
    return todos


def _singularidades(F, trace, mallas=None) -> None:
    """F tiene que ser C¹ en la región CERRADA (o sobre la superficie): se buscan
    los ceros de cada «frontera» de F (denominadores, argumentos de ln, radicandos
    de raíces pares, cos de una tangente…) en una rejilla con los extremos
    incluidos, por cambio de signo y refinando el mínimo de |g| (un cero aislado
    como el origen de x² + y² no cambia de signo). Si se encuentra uno, el
    teorema NO se aplica y se dice dónde."""
    from academic_core.domain.circuits.mathlab import estudio as ES

    fronteras = []
    for c in F:
        for g, _ in ES._fronteras_con_tipo(c):
            if mx.variables(g) & set(COORDS) and all(mx.text(g) != mx.text(h) for h in fronteras):
                fronteras.append(g)
    if not fronteras:
        trace.hipotesis("vect.c1", "F de clase C¹", "componentes sin denominadores, "
                        "logaritmos ni raíces: C¹ en todo el espacio")
        return
    if not mallas:
        trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                        "F tiene denominadores, logaritmos o raíces y la región no se ha "
                        "podido muestrear: compruébalo a mano")
        trace.aviso("vect.c1_sin_comprobar", "no se ha podido comprobar que F sea C¹ en la "
                    "región: el teorema se aplica bajo esa hipótesis")
        return
    nombres = sorted(set(COORDS))
    for g in fronteras:
        gc = MI.compilar(g, nombres)
        if gc is None:
            continue
        for pts, (evalua, acota) in mallas:
            def val(pt):
                try:
                    p = evalua(pt)
                    r = gc([p.get(c, 0.0) for c in nombres])
                except (ValueError, OverflowError, ZeroDivisionError, TypeError):
                    return 0.0
                return r if isinstance(r, float) and math.isfinite(r) else 0.0
            vals = [(abs(val(pt)), val(pt), pt) for pt in pts]
            escala = max(1.0, max(a for a, _, _ in vals))
            signos = {1 if x > 0 else -1 for a, x, _ in vals if a > 1e-12 * escala}
            peor = min(vals, key=lambda t: t[0])
            sitio = peor[2]
            singular = peor[0] <= 1e-12 * escala or len(signos) > 1
            if not singular:
                # un cero aislado: búsqueda por patrones desde los mejores puntos
                for _, _, pt in sorted(vals, key=lambda t: t[0])[:4]:
                    w, f0, paso = list(pt), abs(val(pt)), 0.25
                    for _ in range(200):
                        mejor = False
                        for k in range(len(w)):
                            for s in (paso, -paso):
                                z = list(w)
                                z[k] += s
                                z = list(acota(tuple(z)))
                                fz = abs(val(tuple(z)))
                                if fz < f0:
                                    w, f0, mejor = z, fz, True
                        if not mejor:
                            paso /= 2
                            if paso < 1e-12:
                                break
                    if f0 <= 1e-9 * escala:
                        singular, sitio = True, tuple(w)
                        break
            if singular:
                p = evalua(sitio)
                donde = ", ".join(f"{c} ≈ {p[c]:.6g}" for c in COORDS if c in p)
                trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                                f"FALLA: {mx.text(g)} se anula en ({donde}), dentro de la "
                                "región cerrada")
                raise _error("HYPOTHESIS", f"F no es C¹ en la región: {mx.text(g)} se anula en "
                             f"({donde}). El teorema no se aplica tal cual; si la singularidad "
                             "es aislada, se excluye con un entorno pequeño (región con agujero) "
                             "y se suma su contribución por separado")
    trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                    "ningún denominador, logaritmo ni raíz de F se anula en la región cerrada "
                    "(rejilla con extremos + refinamiento del mínimo; comprobación numérica)")


def _rejillas(fabrica):
    try:
        m = fabrica()
    except (ValidationError, UnsupportedError, KeyError, IndexError, TypeError):
        return None
    if not m or any(x is None or x[0] is None for x in m):
        return None
    return m


def green(F, region, sistema: str = "cartesianas", borde=None,
          trace: Trace | None = None) -> Teorema:
    """∮_C P dx + Q dy = ∬_D (Q_x − P_y) dA (C con orientación positiva)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 2:
        raise _error("BAD_INPUT", "Green es en el plano: F = [P, Q]")
    _singularidades(F, trace, _rejillas(lambda: [_region_cerrada(region, sistema)]))
    trace.hipotesis("vect.green", "D acotada con frontera C¹ a trozos recorrida en sentido "
                    "positivo (la región a la izquierda)", "la da el enunciado")
    rot = rotacional(F, trace)[0]
    dobles = (MI.iterada(rot, region, trace) if sistema == "cartesianas"
              else MI.en_coordenadas(rot, sistema, region, trace))
    a = ("∬ (Q_x − P_y) dA", Valor(dobles.exacto, dobles.numerico))
    b = ("∮ F·dr", circulacion(F, borde, trace)) if borde else None
    return _compara("Green", a, b, trace)


def stokes(F, S, borde=None, trace: Trace | None = None) -> Teorema:
    """∬_S (∇×F)·dS = ∮_∂S F·dr (borde orientado con la normal: regla de la mano derecha)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "Stokes es en ℝ³: F = [P, Q, R]")
    _singularidades(F, trace, _rejillas(lambda: _superficie_cerrada(S)))
    trace.hipotesis("vect.stokes", "S orientable, borde orientado según la normal (mano "
                    "derecha)", "la normal es r_u × r_v por la orientación dada")
    rot = rotacional(F, trace)
    a = ("∬ (∇×F)·dS", flujo(rot, S, trace))
    b = ("∮ F·dr", circulacion(F, borde, trace)) if borde else None
    return _compara("Stokes", a, b, trace)


def gauss(F, region, sistema: str = "cartesianas", superficies=None,
          trace: Trace | None = None) -> Teorema:
    """∭_V ∇·F dV = ∯_∂V F·dS (normal exterior)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "Gauss es en ℝ³: F = [P, Q, R]")
    _singularidades(F, trace, _rejillas(lambda: [_region_cerrada(region, sistema)]))
    trace.hipotesis("vect.gauss", "V acotado, frontera cerrada a trozos con normal exterior",
                    "cada tapa de la frontera tiene que ir con la normal hacia fuera")
    d = divergencia(F, trace)
    triple = (MI.iterada(d, region, trace) if sistema == "cartesianas"
              else MI.en_coordenadas(d, sistema, region, trace))
    a = ("∭ ∇·F dV", Valor(triple.exacto, triple.numerico))
    b = ("∯ F·dS", flujo(F, superficies, trace)) if superficies else None
    return _compara("Gauss", a, b, trace)


def cuadrica(A, b=None, c=0, trace: Trace | None = None) -> dict:
    """Clasifica xᵀAx + bᵀx + c = 0 (A simétrica 3×3) por sus autovalores.

    Centro (si det ≠ 0), signatura y tipo: elipsoide, hiperboloides,
    cono, paraboloides, cilindros o planos. Los signos salen de los
    autovalores exactos cuando los hay (ℚ/ℚ(√r)) y numéricos si no.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL

    trace = trace if trace is not None else Trace()
    trace.metodo("vect.cuadrica", "autovalores de la parte cuadrática para "
                 "la forma; centro resolviendo Ax = −b/2 si det ≠ 0",
                 why="la signatura manda en la forma y el centro en la "
                     "posición: diagonalizar es clasificar (§4.4, Tema 1)")
    from fractions import Fraction

    def fr(v):
        try:
            return Fraction(str(v))
        except (ValueError, ZeroDivisionError, TypeError):
            raise _error("BAD_INPUT", f"«{v}» no es un número exacto")
    M = [[fr(v) for v in fila] for fila in A]
    if len(M) != 3 or any(len(f) != 3 for f in M):
        raise _error("BAD_INPUT", "cuádrica en ℝ³: matriz 3×3")
    if any(M[i][j] != M[j][i] for i in range(3) for j in range(3)):
        raise _error("BAD_INPUT", "A ha de ser simétrica (xᵀAx)")
    bv = [fr(v) for v in (b or [0, 0, 0])]
    cc = fr(c)
    try:
        # el resultado no se usa: lo que interesa es que autovalores deje los λ
        # exactos en la traza y los verifique contra el polinomio característico
        AL.autovalores(M, trace)
    except Exception:  # noqa: BLE001
        pass                    # sin forma exacta; abajo van los numéricos
    zs = AL.autovalores_numericos([[float(x) for x in fila] for fila in M])
    pos = sum(1 for z in zs if z.real > 1e-9 * max(1.0, max(abs(w.real) for w in zs)))
    neg = sum(1 for z in zs if z.real < -1e-9 * max(1.0, max(abs(w.real) for w in zs)))
    cer = 3 - pos - neg
    def _det3(X):
        return (X[0][0] * (X[1][1] * X[2][2] - X[1][2] * X[2][1])
                - X[0][1] * (X[1][0] * X[2][2] - X[1][2] * X[2][0])
                + X[0][2] * (X[1][0] * X[2][1] - X[1][1] * X[2][0]))
    det = _det3(M)
    centro = None
    if det != 0:
        centro = []
        for j in range(3):
            X = [list(f) for f in M]
            for i in range(3):
                X[i][j] = -bv[i] / 2
            centro.append(_det3(X) / det)
    if cer == 0:
        tipo = ("elipsoide" if (pos == 3 or neg == 3) else
                "hiperboloide de una hoja" if sorted((pos, neg)) == [1, 2] else
                "hiperboloide de dos hojas")
    elif cer == 1:
        # paraboloide o cilindro: manda el término lineal en la dirección
        # del núcleo (núcleo = fila₁ × fila₂ si el rango es 2)
        nul = None
        for (a1, a2) in (((M[0], M[1])), ((M[0], M[2])), ((M[1], M[2]))):
            cx = a1[1] * a2[2] - a1[2] * a2[1]
            cy = a1[2] * a2[0] - a1[0] * a2[2]
            cz = a1[0] * a2[1] - a1[1] * a2[0]
            if cx != 0 or cy != 0 or cz != 0:
                nul = (cx, cy, cz)
                break
        lin = (sum(bv[i] * nul[i] for i in range(3)) != 0) if nul else True
        if pos == 2 or neg == 2:
            tipo = ("paraboloide elíptico" if lin else "cilindro elíptico")
        elif (pos, neg) == (1, 1):
            tipo = ("paraboloide hiperbólico" if lin else "cilindro hiperbólico")
        else:
            tipo = "cilindro/haz degenerado"
    elif cer == 2:
        tipo = "cilindro parabólico o planos paralelos"
    else:
        tipo = "plano o vacío"
    # cono frente a elipsoide: el término independiente en el centro decide
    if cer == 0 and centro is not None:
        carry = sum(M[i][j] * centro[i] * centro[j]
                    for i in range(3) for j in range(3))
        resto = carry + sum(bv[i] * centro[i] for i in range(3)) + cc
        if resto == 0:
            tipo = "cono elíptico (vértice en el centro)"
    trace.verificacion("vect.cuadrica_signatura",
                       f"signatura ({pos}, {neg}, {cer}): {tipo}")
    return {"tipo": tipo, "signatura": (pos, neg, cer), "centro": centro}


def parametriza(curva: dict, trace: Trace | None = None) -> dict:
    """Curvas estándar: circunferencia, elipse y segmento (el resto se niega).

    {"tipo": "circunferencia"|"elipse"|"segmento", ...}: devuelve r(t) y
    el intervalo, comprobada sustituyendo en la ecuación.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("vect.parametriza", "las tres curvas con ecuación conocida "
                 "salen por sustitución trigonométrica o lineal",
                 why="una intersección general no se parametriza sola: lo "
                     "estándar sí, y el resto se dice (§4.4)")
    tipo = str(curva.get("tipo", ""))
    if tipo == "circunferencia":
        r, cx, cy, z = (str(curva.get(k, d)) for k, d in
                        (("r", 1), ("cx", 0), ("cy", 0), ("z", 0)))
        trace.verificacion("sen.curva_circulo",
                           f"(x−{cx})² + (y−{cy})² = {r}² en z = {z}")
        return {"r": [f"{cx}+{r}*cos(t)", f"{cy}+{r}*sin(t)", f"{z}"],
                "t": ["0", "2*pi"]}
    if tipo == "elipse":
        a, b = str(curva.get("a", 1)), str(curva.get("b", 1))
        return {"r": [f"{a}*cos(t)", f"{b}*sin(t)", "0"], "t": ["0", "2*pi"]}
    if tipo == "segmento":
        P, Q = curva.get("P", [0, 0, 0]), curva.get("Q", [1, 0, 0])
        if len(P) != 3 or len(Q) != 3:
            raise _error("BAD_INPUT", "segmento con P y Q en ℝ³")
        return {"r": [f"({P[i]})+({Q[i]}-({P[i]}))*t" for i in range(3)],
                "t": ["0", "1"]}
    raise _error("BAD_INPUT", "curva circunferencia, elipse o segmento "
                              "(una intersección general no se parametriza sola)")


# ---------------------------------------------------------------------------
# sólidos de revolución dados por desigualdades (auditoría 2026-12-07)
# ---------------------------------------------------------------------------

def _raiz_polinomio(c: list) -> list | None:
    """q con q² = c (coeficientes exactos, grado 0 primero), o None."""
    from fractions import Fraction
    import math as _m

    while len(c) > 1 and c[-1] == 0:
        c = c[:-1]
    if (len(c) - 1) % 2:
        return None
    lc = Fraction(c[-1])
    if lc <= 0:
        return None
    rn, rd = _m.isqrt(lc.numerator), _m.isqrt(lc.denominator)
    if rn * rn != lc.numerator or rd * rd != lc.denominator:
        return None
    d = (len(c) - 1) // 2
    q = [Fraction(0)] * (d + 1)
    q[d] = Fraction(rn, rd)
    for k in range(d - 1, -1, -1):        # coeficiente de x^(d+k) en q²
        s = sum(q[i] * q[d + k - i] for i in range(k + 1, d + 1))
        q[k] = (Fraction(c[d + k]) - s) / (2 * q[d])
    cuad = [Fraction(0)] * (2 * d + 1)
    for i, a in enumerate(q):
        for j, b in enumerate(q):
            cuad[i + j] += a * b
    return q if cuad == [Fraction(x) for x in c] + [Fraction(0)] * (2 * d + 1 - len(c)) else None


def _raices_en_abierto(q: list, a, b) -> bool:
    """¿Tiene q alguna raíz real en (a, b)? Sucesión de Sturm en aritmética exacta."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    q = PA.norm(q)
    if len(q) == 1:
        return False
    sec = [q, PA.deriva(q)]
    while len(sec[-1]) > 1 or sec[-1][0] != 0:
        r = PA.divmod_(sec[-2], sec[-1])[1]
        if PA.es_cero(r):
            break
        sec.append(PA.escala(r, -1))

    def cambios(x) -> int:
        vals = [sum(c * x ** i for i, c in enumerate(p)) for p in sec]
        vals = [v for v in vals if v != 0]
        return sum(1 for u, v in zip(vals, vals[1:]) if (u > 0) != (v > 0))
    # raíces distintas en (a, b]; se quita b si es raíz
    n = cambios(a) - cambios(b)
    if sum(c * b ** i for i, c in enumerate(q)) == 0:
        n -= 1
    return n > 0


def _texto_pol(q: list, z: str) -> str:
    trozos = [f"({a})*{z}^{i}" for i, a in enumerate(q) if a != 0]
    return " + ".join(trozos) or "0"


def _radio(g: mx.Expr, z: str, a, b, trace: Trace) -> mx.Expr:
    """√g(z) en [a, b]; si g = q² con q de signo fijo, el radio es ±q (exacto)."""
    from fractions import Fraction

    coefs = mx._coeficientes(g, z)
    for zz in [a + (b - a) * k / 16 for k in range(17)]:
        v = mx.valor_real(g, {z: zz})
        if v is None or v < -1e-12:
            raise _no(f"x² + y² ≤ {mx.text(g)} pide un radio² negativo en {z} = {zz:g}")
    if coefs is not None:
        q = _raiz_polinomio(coefs)
        if q is not None and not _raices_en_abierto(q, Fraction(a), Fraction(b)):
            # sin raíces en (a, b) (Sturm, exacto): q tiene signo fijo y √(q²) = ±q
            zm = Fraction(a) + (Fraction(b) - Fraction(a)) / 2
            signo = 1 if sum(c * zm ** i for i, c in enumerate(q)) >= 0 else -1
            R = MI._limpio(mx.parse(_texto_pol([signo * c for c in q], z)))
            trace.regla("vect.revolucion_radio", f"√({mx.text(g)}) = {mx.text(R)} en "
                        f"[{a}, {b}]", why="g es un cuadrado perfecto q² y q no se anula "
                        "dentro del intervalo (sucesión de Sturm exacta)")
            return R
    return MI._limpio(mx.Pow(g, mx.num(Fraction(1, 2))))


def region_revolucion(desigualdades, trace: Trace | None = None) -> dict:
    """Sólido {a ≤ z ≤ b, g_inf(z) ≤ x² + y² ≤ g_sup(z)} leído de sus desigualdades.

    Devuelve los límites en cilíndricas ([r, t, z]) y las piezas de la frontera
    parametrizadas con la normal EXTERIOR (comprobada en un punto de cada pieza):
    ``{"limites": [...], "piezas": {nombre: superficie}}``. Otra forma de región
    se declara no soportada."""
    import re
    from fractions import Fraction

    trace = trace if trace is not None else Trace()
    if isinstance(desigualdades, str):
        desigualdades = [desigualdades]
    pares = []
    for d in desigualdades:
        trozos = re.split(r"(<=|>=|<|>|≤|≥)", str(d))
        if len(trozos) < 3 or len(trozos) % 2 == 0:
            raise _error("BAD_INPUT", f"«{d}» no es una desigualdad")
        for i in range(0, len(trozos) - 2, 2):
            L, op, R = mx.parse(trozos[i]), trozos[i + 1], mx.parse(trozos[i + 2])
            pares.append((L, R) if op in ("<", "<=", "≤") else (R, L))   # L ≤ R
    z_lo, z_hi = [], []
    g_sup, g_inf = [], []
    for L, R in pares:
        h = MI._limpio(mx.Sub(L, R))                  # h ≤ 0
        libres = mx.variables(h)
        if not libres <= {"x", "y", "z"}:
            raise _error("BAD_INPUT", f"letras sin valor: {', '.join(sorted(libres))}")
        h0 = MI._limpio(mx.substitute(mx.substitute(h, "x", mx.ZERO), "y", mx.ZERO))
        if libres <= {"z"}:
            c = mx._coeficientes(h, "z")
            if c is None or len(c) != 2 or c[1] == 0:
                raise _no(f"«{mx.text(h)} ≤ 0» no es una cota lineal de z")
            v = -c[0] / c[1]
            (z_hi if c[1] > 0 else z_lo).append(v)
            continue
        cx = mx._coeficientes(mx.substitute(mx.substitute(h, "y", mx.ZERO), "z", mx.ZERO), "x")
        if cx is None or len(cx) != 3 or cx[1] != 0:
            raise _no(f"«{mx.text(h)} ≤ 0» no es de revolución alrededor del eje z")
        k = cx[2]
        resto = MI._limpio(mx.Sub(h, mx.Add(h0, mx.Mul(mx.num(k), mx.parse("x^2+y^2")))))
        from academic_core.domain.circuits.mathlab import poly as P
        try:
            ok = all(c == 0 for c in P.as_poly(resto).values())
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            raise _no(f"«{mx.text(h)} ≤ 0» no depende de x, y solo a través de x² + y²")
        g = MI._limpio(mx.Div(mx.Neg(h0), mx.num(k)))
        (g_sup if k > 0 else g_inf).append(g)
    if len(z_lo) != 1 or len(z_hi) != 1 or len(g_sup) != 1 or len(g_inf) > 1:
        raise _no("se necesita exactamente a ≤ z ≤ b, una cota superior de x² + y² y, como "
                  "mucho, una inferior")
    a, b = float(z_lo[0]), float(z_hi[0])
    if not a < b:
        raise _error("BAD_INPUT", "la región es vacía: a ≥ b")
    trace.regla("vect.revolucion", f"{z_lo[0]} ≤ z ≤ {z_hi[0]}, "
                + (f"{mx.text(g_inf[0])} ≤ " if g_inf else "")
                + f"x² + y² ≤ {mx.text(g_sup[0])}",
                why="cada desigualdad depende de x, y solo por x² + y² (simetría de "
                    "revolución): en cilíndricas el radio va entre las raíces de las cotas")
    R_sup = _radio(g_sup[0], "z", a, b, trace)
    R_inf = _radio(g_inf[0], "z", a, b, trace) if g_inf else mx.ZERO
    for zz in [a + (b - a) * k / 16 for k in range(17)]:
        if mx.valor_real(R_inf, {"z": zz}) > mx.valor_real(R_sup, {"z": zz}) + 1e-12:
            raise _no("la cota inferior de x² + y² supera a la superior en parte de [a, b]")
    zt_lo, zt_hi = str(z_lo[0]), str(z_hi[0])
    limites = [["r", mx.text(R_inf), mx.text(R_sup)], ["t", "0", "2*pi"], ["z", zt_lo, zt_hi]]

    def lateral(R, o):
        Rt = mx.text(R)
        return {"r": [f"({Rt})*cos(v)", f"({Rt})*sin(v)", "u"], "u": "u", "v": "v",
                "limites": [["u", zt_lo, zt_hi], ["v", "0", "2*pi"]], "orientacion": o}

    def tapa(zc, ri, rs, o):
        return {"r": ["u*cos(v)", "u*sin(v)", zc], "u": "u", "v": "v",
                "limites": [["u", ri, rs], ["v", "0", "2*pi"]], "orientacion": o}

    piezas = {"lateral exterior": lateral(mx.substitute(R_sup, "z", mx.Sym("u")), -1)}
    if g_inf and any(mx.valor_real(R_inf, {"z": a + (b - a) * k / 8}) > 1e-12
                     for k in range(9)):
        piezas["lateral interior"] = lateral(mx.substitute(R_inf, "z", mx.Sym("u")), 1)
    for nombre, zc, o in (("tapa superior", zt_hi, 1), ("base inferior", zt_lo, -1)):
        zf = float(Fraction(zc))
        ri = mx.text(MI._limpio(mx.substitute(R_inf, "z", mx.parse(zc))))
        rs = mx.text(MI._limpio(mx.substitute(R_sup, "z", mx.parse(zc))))
        if mx.valor_real(mx.parse(rs), {}) - mx.valor_real(mx.parse(ri), {}) > 1e-12:
            piezas[nombre] = tapa(zc, ri, rs, o)
        else:
            trace.regla("vect.revolucion_tapa", f"en z = {zf:g} la sección es un punto o "
                        "una circunferencia: esa tapa tiene área 0 y no aporta flujo")
    # la normal exterior se comprueba: N·(dirección hacia fuera) > 0 en un punto
    for nombre, S in piezas.items():
        Sd = _superficie(S)
        N = _normal(Sd, Trace())
        lu = [float(mx.valor_real(mx.parse(str(x)), {})) for x in S["limites"][0][1:]]
        u0, v0 = lu[0] + 0.37 * (lu[1] - lu[0]), 0.83
        Nv = [mx.valor_real(c, {"u": u0, "v": v0}) for c in N]
        P0 = [mx.valor_real(c, {"u": u0, "v": v0}) for c in Sd["r"]]
        fuera = ([P0[0], P0[1], 0.0] if nombre == "lateral exterior" else
                 [-P0[0], -P0[1], 0.0] if nombre == "lateral interior" else
                 [0.0, 0.0, 1.0] if nombre == "tapa superior" else [0.0, 0.0, -1.0])
        if sum(n * w for n, w in zip(Nv, fuera)) <= 0:
            raise _error("INTERNAL", f"la normal de «{nombre}» no apunta hacia fuera")
    trace.verificacion("vect.revolucion_normal", "normal exterior comprobada en un punto de "
                       "cada pieza: " + ", ".join(piezas))
    return {"limites": limites, "piezas": piezas}
