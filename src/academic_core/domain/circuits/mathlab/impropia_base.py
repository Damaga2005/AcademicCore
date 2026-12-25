# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``impropia.py``.

Procedencia: escisión por tema de ``impropia.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``impropia_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-2 (T10), integrales impropias (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Local, Convergencia.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _es_inf(t: str) -> int:
    t = t.strip().replace(" ", "")
    if t in ("oo", "+oo", "inf", "+inf", "∞", "+∞"):
        return 1
    if t in ("-oo", "-inf", "-∞"):
        return -1
    return 0


@dataclass(frozen=True)
class Local:
    punto: str
    lado: str                 # «+» (from the right), «-» (from the left), «» for ±∞
    converge: bool
    razon: str


def _motivos(razones: list[str]) -> str:
    """Basta un sitio donde diverja: los demás se cuentan."""
    otros = len(razones) - 1
    sitios = {re.split("[⁺⁻]", r)[0] for r in razones}
    if otros == 1 and len(sitios) == 1:
        return razones[0] + "; y por el otro lado, también"
    return razones[0] + ("" if not otros else "; y también en otro sitio" if otros == 1 else f"; y también en otros {otros} sitios")


@dataclass(frozen=True)
class Convergencia:
    converge: bool
    locales: tuple[Local, ...]
    valor: mx.Expr | None = None
    aproximado: float | None = None

    def texto(self) -> str:
        if not self.converge:
            return "diverge: " + _motivos([l.razon for l in self.locales if not l.converge])
        if self.valor is not None:
            from academic_core.domain.circuits.mathlab import calculators as K

            return f"converge y vale {mx.text(K._fraccion_delante(self.valor))}"
        return "converge"


def _oscila_sin_amortiguar(f: mx.Expr, var: str, inf: int) -> str | None:
    """f = A(x)·sin/cos(ωx + φ) con |A| que no tiende a 0: la integral no converge
    (cada semiperiodo aporta ≈ 2|A|/ω, que no se hace pequeño)."""
    from academic_core.domain.circuits.mathlab import convergencia_series as SN

    if _frecuencia(f, var) is None or not _fases_lineales(f, var):
        return None      # sin x·sin x² converge: con fases no lineales no vale el argumento
    cota = SN._mayorante(f)
    if cota is None:
        return None
    try:
        t = LM.principal(mx.substitute(LM._limpio(cota), var,
                                       mx.Sym(LM.W) if inf > 0 else mx.Neg(mx.Sym(LM.W))))
    except (UnsupportedError, ValidationError):
        return None
    if isinstance(t, LM.Termino) and not isinstance(t, LM._CeroAcotado) and \
            t.escala >= (0, 0, 0, 0) and _todo_es_amplitud(f, cota, var):
        return ("diverge: oscila con amplitud que no tiende a 0, así que las integrales "
                "parciales no tienen límite")
    return None


def _fases_lineales(f: mx.Expr, var: str) -> bool:
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    def rec(n) -> bool:
        if isinstance(n, mx.Call) and n.name in ("sin", "cos", "tan") and mx.depends(n, var):
            return Q._lineal(n.args[0], var) is not None
        hijos = [getattr(n, h) for h in ("left", "right", "arg", "base", "exponent", "radicand")
                 if isinstance(getattr(n, h, None), mx.Expr)] + \
            [a for a in (getattr(n, "args", ()) or ()) if isinstance(a, mx.Expr)]
        return all(rec(h) for h in hijos)
    return rec(f)


def _todo_es_amplitud(f, cota, var) -> bool:
    """Comprobación numérica de que |f| alcanza ≈ su cota en cada periodo (no es, por
    ejemplo, un sin·cos que se cancela)."""
    import math

    w = _frecuencia(f, var)
    for x0 in (50.0, 200.0, 1000.0):
        m = 0.0
        for k in range(200):
            x = x0 + k * (2 * math.pi / w) / 200
            v = mx.valor_real(f, {var: x})
            if v is not None:
                m = max(m, abs(v))
        c = mx.valor_real(cota, {var: x0})
        if c is None or m < 0.5 * abs(c):
            return False
    return True


def _cambio_fase(f: mx.Expr, var: str):
    """(f(u^(1/p))·u^(1/p − 1)/p, p) si f lleva sin/cos(c·x^p) con p racional > 1."""
    ps = set()

    def rec(n):
        if isinstance(n, mx.Call) and n.name in ("sin", "cos") and mx.depends(n, var):
            a = n.args[0]
            if isinstance(a, mx.Mul) and not mx.depends(a.left, var):
                a = a.right
            if isinstance(a, mx.Pow) and a.base == mx.Sym(var):
                q = mx.exact_value(a.exponent)
                if isinstance(q, Fraction) and q > 1:
                    ps.add(q)
                    return
            ps.add(None)
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                rec(c)
        for x in getattr(n, "args", ()) or ():
            if isinstance(x, mx.Expr) and not isinstance(n, mx.Call):
                rec(x)
    rec(f)
    if len(ps) != 1 or None in ps:
        return None
    p_ = ps.pop()
    u = mx.Sym(var)
    x_de_u = mx.Pow(u, mx.Num(1 / p_))
    def sust(n):
        # xᵖ → u tal cual (dentro de sin/cos); el resto de x → u^(1/p)
        if isinstance(n, mx.Pow) and n.base == mx.Sym(var) and mx.exact_value(n.exponent) == p_:
            return u
        if isinstance(n, mx.Sym) and n.name == var:
            return x_de_u
        if isinstance(n, mx.Call):
            return mx.Call(n.name, tuple(sust(a) for a in n.args))
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(n)(sust(n.left), sust(n.right))
        if isinstance(n, mx.Pow):
            return mx.Pow(sust(n.base), sust(n.exponent))
        if isinstance(n, mx.Neg):
            return mx.Neg(sust(n.arg))
        if isinstance(n, mx.Root):
            return mx.Root(n.degree, sust(n.radicand))
        return n
    g = mx.Mul(sust(f), mx.Div(mx.Pow(u, mx.Num(1 / p_ - 1)), mx.Num(p_)))
    from academic_core.domain.circuits.mathlab import multiple as MI

    return MI._limpio(g), p_


def _local(f: mx.Expr, var: str, punto: str, lado: str) -> Local:
    w = mx.Sym(LM.W)
    inf = _es_inf(punto)
    if inf:
        g = mx.substitute(f, var, w if inf > 0 else mx.Neg(w))
    else:
        c = mx.parse(punto)
        paso = mx.Div(mx.Num(Fraction(1)), w)
        x = mx.Add(c, paso) if lado == "+" else mx.Sub(c, paso)
        g = mx.Div(mx.substitute(f, var, x), mx.Pow(w, mx.Num(Fraction(2))))
    try:
        t = LM.principal(g)
    except LM.NoSe as exc:
        raise _no(f"no sé el comportamiento cerca de {punto}: {exc}") from None
    donde = f"en {'+∞' if inf > 0 else '−∞' if inf < 0 else _punto_leido(punto) + ('⁺' if lado == '+' else '⁻')}"
    if t is None or isinstance(t, LM._CeroAcotado):
        if isinstance(t, LM._CeroAcotado):
            # |e⁻ˣ·sin x| ≤ e⁻ˣ: convergencia absoluta por comparación, antes que Dirichlet
            from academic_core.domain.circuits.mathlab import convergencia_series as SN

            cota = SN._mayorante(f)
            if cota is not None:
                try:
                    loc = _local(LM._limpio(cota), var, punto, lado)
                except (UnsupportedError, ValidationError):
                    loc = None
                if loc is not None and loc.converge:
                    return Local(punto, lado, True,
                                 f"{donde} converge absolutamente: |f| ≤ "
                                 f"{mx.text(LM._limpio(cota))} (|sen|, |cos| ≤ 1), y {loc.razon}")
            d = _dirichlet(f, var, punto, inf)
            if d is not None:
                return Local(punto, lado, True, f"{donde} converge condicionalmente por "
                             f"Dirichlet: {d}")
            cambio = _cambio_fase(f, var) if inf else None
            if cambio is not None:
                # sin(x²): con u = x^p la fase es lineal y Dirichlet decide
                g, p_ = cambio
                loc = _local(g, var, punto, lado)
                return Local(punto, lado, loc.converge,
                             f"{donde}, con u = {var}^{p_}: {loc.razon}")
            raise _no(f"el integrando oscila {donde}: haría falta el criterio de Dirichlet")
        return Local(punto, lado, True, f"{donde} el integrando es idénticamente 0")
    if isinstance(t, LM.Acotada):
        d = _dirichlet(f, var, punto, inf)
        if d is not None:
            return Local(punto, lado, True, f"{donde} converge condicionalmente por "
                         f"Dirichlet: {d}")
        cambio = _cambio_fase(f, var) if inf else None
        if cambio is not None:
            g, p_ = cambio
            loc = _local(g, var, punto, lado)
            return Local(punto, lado, loc.converge, f"{donde}, con u = {var}^{p_}: {loc.razon}")
        no = _oscila_sin_amortiguar(f, var, inf)
        if no is not None:
            return Local(punto, lado, False, f"{donde} {no}")
        raise _no(f"el integrando oscila {donde}: la comparación no decide")
    q, p, r = t.escala[:3]
    if q != 0:
        conv = q < 0
        razon = f"{donde} se comporta como {_exponencial(q, p if inf else p + 2, var, inf, _punto_leido(punto))}: " + (
            "decae exponencialmente" if conv else "crece exponencialmente")
    else:
        conv = p < -1 or p == -1 and r < -1
        # con x = c ± 1/w el integrando es w²·g: cerca de c va como 1/|x − c|^(p+2); en ±∞, como 1/|x|^(−p)
        k = -p if inf else p + 2
        razon = f"{donde} se comporta como {_potencia_leida(_constante(t.c), k, r, var, '+' if inf > 0 else '-' if inf < 0 else _punto_leido(punto))}, cuya integral " + ("converge" if conv else "diverge")
        if k <= 0 and not conv:
            razon += " porque no tiende a 0"
        elif p != -1:
            razon += f" porque el exponente, {k}, es {'mayor' if k > 1 else 'menor'} que 1"
        elif r:
            razon += f" porque el exponente del logaritmo, {-r}, {'es mayor' if conv else 'no es mayor'} que 1"
        else:
            razon += " (sale un logaritmo, que no está acotado)"
    return Local(punto, lado, conv, razon)


def _exponencial(q: Fraction, p: Fraction, var: str, inf: int, punto: str) -> str:
    w = var if inf > 0 else f"|{var}|" if inf else f"1/{_potencia_leida('1', Fraction(-1), Fraction(0), var, punto)}"
    potencia = "" if not p else f"·{_elevado(w if inf else f'({w})', p)}"
    return f"e^({'-' if q < 0 else ''}{'' if abs(q) == 1 else f'{abs(q)}·'}{w}){potencia}"


def _elevado(base: str, k: Fraction) -> str:
    return base if k == 1 else f"{base}^{k}" if k.denominator == 1 else f"{base}^({k})"


def _potencia_leida(c: str, k: Fraction, r: Fraction, var: str, punto: str) -> str:
    """C/|x − c|^k (o C/x^k en ±∞) con su logaritmo, escrito en la variable del enunciado."""
    if punto in ("+", "-"):
        base = var if punto == "+" else f"|{var}|"
        dentro = base
    else:
        suma = re.search(r" [+−-] ", punto)                        # x − (π − 1), y no x − π − 1
        base = f"|{var}|" if punto == "0" else f"|{var} − ({punto})|" if suma else f"|{var} {'+' if punto.startswith('-') else '−'} {punto.removeprefix('-')}|"
        dentro = f"1/{base}"
    arriba = [_elevado(base, -k)] if k < 0 else []
    abajo = [_elevado(base, k)] if k > 0 else []
    if r:
        (arriba if r > 0 else abajo).append(_elevado(f"ln({dentro})", abs(r)))
    signo, c = ("-", c[1:]) if c.startswith("-") else ("", c)
    if (arriba or abajo) and re.search(r"[ +/]|(?<!^)-", c):
        c = f"({c})"
    if c != "1" or not arriba:
        arriba.insert(0, c)
    return signo + "·".join(arriba) + ("" if not abajo else f"/{abajo[0]}" if len(abajo) == 1 else f"/({'·'.join(abajo)})")


def _punto_leido(punto: str) -> str:
    """Como se escribe a mano: √2, y si solo se sabe con decimales, sin dieciséis cifras."""
    if re.fullmatch(r"-?\d+\.\d{7,}", punto):
        return f"{float(punto):.6g}"
    try:
        return mx.pretty(mx.parse(punto))
    except (UnsupportedError, ValidationError):
        return punto


def _constante(c: mx.Expr) -> str:
    """La constante del término principal; si exacta ocupa más de lo que se lee, con decimales."""
    texto = mx.pretty(c)
    if len(texto) <= 40:
        return texto
    v = mx.valor_real(c, {})
    return texto if v is None else f"{v:.6g}"


def _dirichlet(f: mx.Expr, var: str, punto: str, inf: int) -> str | None:
    """Criterio de Dirichlet en ±∞: f = g·h con g = sin(ax+b)/cos(ax+b) de
    primitiva acotada (|∫g| ≤ 2/|a|) y h → 0 monótona.

    Devuelve la justificación o None si no aplica. Cada hipótesis se comprueba:
    la forma afín del argumento, la acotación de la primitiva, el límite de h
    y su monotonía (signo de h′ en muestras grandes más término principal).
    """
    if not inf:
        return None
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    g, h = _parte_oscilante(f, var)
    if g is None or h is None:
        return None
    nombre, a = g[0], g[1]
    if a == 0:
        return None
    cota_g = 2.0 / abs(a)
    # h → 0 en el infinito correspondiente
    try:
        lh = LM.limite(h, var, "oo" if inf > 0 else "-oo")
    except Exception:  # noqa: BLE001 - sin límite probado no hay Dirichlet
        return None
    if lh.valor != "0":
        return None
    # h monótona desde un punto: h′ con signo constante en muestras grandes y
    # término principal que no cambia de signo
    try:
        dh = DM.differentiate(h, var)
    except Exception:  # noqa: BLE001
        return None
    signos = []
    for w0 in (10.0, 30.0, 100.0, 300.0, 1000.0):
        x0 = w0 if inf > 0 else -w0
        try:
            v = mx.valor_real(dh, {var: x0})
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
        if v is None or v == 0:
            return None
        signos.append(1 if v > 0 else -1)
    if any(s != signos[0] for s in signos):
        return None
    # valores de |h| decreciendo hacia 0 en las mismas muestras
    modulos = []
    for w0 in (10.0, 100.0, 1000.0, 10000.0):
        x0 = w0 if inf > 0 else -w0
        try:
            v = mx.valor_real(h, {var: x0})
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
        if v is None:
            return None
        modulos.append(abs(float(v)))
    if not all(b < a for a, b in zip(modulos, modulos[1:])):
        return None
    hv = mx.valor_real(h, {var: 10.0 if inf > 0 else -10.0})
    sentido = "decrece" if (hv or 0) > 0 > signos[0] or (hv or 0) < 0 < signos[0] else \
        "monótona"
    prim = f"−cos({mx.text(_arg_afin(g, var))})/{a}" if nombre == "sin" else \
        f"sin({mx.text(_arg_afin(g, var))})/{a}"
    return (f"{nombre}({mx.text(_arg_afin(g, var))}) con primitiva acotada {prim} "
            f"(|∫| ≤ {cota_g:.4g}) y {mx.text(h)} → 0 {sentido} (h′ con signo "
            f"{'negativo' if signos[0] < 0 else 'positivo'} en 10..1000)")


def _arg_afin(g, var: str) -> mx.Expr:
    return g[3]


def _parte_oscilante(f: mx.Expr, var: str) -> tuple | None:
    """(nombre, a, b, arg) de sin(a·var+b)/cos(a·var+b) y el cofactor h.

    Busca el factor oscilante en un producto/cociente; h es f con ese factor
    puesto a 1 (en el numerador). Si no hay exactamente un seno o coseno de
    argumento afín, devuelve (None, None).
    """

    nums, dens = _factores_mul_div(f)
    hallado, indice = None, -1
    for i, factor in enumerate(nums):
        c = _es_seno_coseno(factor, var)
        if c is not None:
            if hallado is not None:
                return None, None
            hallado, indice = c, i
    if hallado is None:
        return None, None
    resto = [x for j, x in enumerate(nums) if j != indice]
    h = resto[0] if resto else mx.Num(Fraction(1))
    for x in resto[1:]:
        h = mx.Mul(h, x)
    for x in dens:
        h = mx.Div(h, x)
    return hallado, LM._limpio(h)


def _frecuencia(f: mx.Expr, var: str) -> float | None:
    """ω si f lleva sin/cos(ω·x + φ) (la mayor ω); None si no oscila así."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    omegas = []

    def rec(n):
        if isinstance(n, mx.Call) and n.name in ("sin", "cos") and mx.depends(n, var):
            lin = Q._lineal(n.args[0], var)
            if lin is not None:
                w = mx.valor_real(lin[0], {})
                if w:
                    omegas.append(abs(float(w)))
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                rec(c)
        for x in getattr(n, "args", ()) or ():
            if isinstance(x, mx.Expr):
                rec(x)
    rec(f)
    return max(omegas) if omegas else None


def _es_seno_coseno(f: mx.Expr, var: str) -> tuple | None:
    """(nombre, a, b, arg) si f es sin/cos de argumento afín a·var + b."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    if not (isinstance(f, mx.Call) and f.name in ("sin", "cos") and len(f.args) == 1):
        return None
    arg = f.args[0]
    p = RZ._polinomio_de(arg, var)
    if p is None:
        return None
    p = RZ._recorta(p) + [Fraction(0)] * 2
    if any(c != 0 for c in p[2:]):
        return None
    b, a = p[0], p[1]
    return (f.name, float(a), float(b), arg)


def _factores_mul_div(e: mx.Expr) -> tuple[list, list]:
    if isinstance(e, mx.Mul):
        a1, b1 = _factores_mul_div(e.left)
        a2, b2 = _factores_mul_div(e.right)
        return a1 + a2, b1 + b2
    if isinstance(e, mx.Div):
        a1, b1 = _factores_mul_div(e.left)
        a2, b2 = _factores_mul_div(e.right)
        return a1 + b2, b1 + a2
    if isinstance(e, mx.Neg):
        n, d = _factores_mul_div(e.arg)
        return [mx.Neg(n[0]), *n[1:]], d                    # un solo menos: con dos factores se anulaba
    return [e], []
