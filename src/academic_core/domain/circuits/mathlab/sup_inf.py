# SPDX-License-Identifier: MIT
"""Supremo e ínfimo de conjuntos exactos del T1 (ML-24).

Formas: unión, valores finitos, intervalo, semirrecta, sucesión monótona y
(desde la validación oficial del 2026-12-07) imagen ``{f(x) : x ∈ I}`` de una
función racional con valores absolutos sobre un intervalo I, quizá abierto o no
acotado.

Spec: MATH_LAB ML-24 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: analiza.
"""
from __future__ import annotations

import math
from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cotas_racionales import Enclosure, compara, enclosure


def _mayor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]) -> tuple[str, Enclosure]:
    d = compara(a[1], b[1], ">")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b


def _menor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]) -> tuple[str, Enclosure]:
    d = compara(a[1], b[1], "<")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b


def analiza(datos: dict, orden: int = 6) -> dict:
    """Devuelve sup/inf, si se alcanzan, y las cotas exactas para combinaciones."""
    if "imagen" in datos:
        return _imagen(datos, orden)
    if "union" in datos:
        partes = [analiza(p, orden) for p in datos["union"]]
        sup = (partes[0]["sup"], partes[0]["_sup_e"])
        inf = (partes[0]["inf"], partes[0]["_inf_e"])
        for p in partes[1:]:
            sup = _mayor(sup, (p["sup"], p["_sup_e"]))
            inf = _menor(inf, (p["inf"], p["_inf_e"]))
        return {"sup": sup[0], "inf": inf[0], "sup_alcanzado": True,
                "inf_alcanzado": True, "_sup_e": sup[1], "_inf_e": inf[1],
                "forma": "unión"}
    if "valores" in datos:
        vals = [(v, enclosure(v, orden)) for v in datos["valores"]]
        may, men = vals[0], vals[0]
        for v in vals[1:]:
            may, men = _mayor(may, v), _menor(men, v)
        return {"sup": may[0], "inf": men[0], "sup_alcanzado": True,
                "inf_alcanzado": True, "_sup_e": may[1], "_inf_e": men[1], "forma": "finito"}
    if datos.get("hasta") == "oo":
        a = enclosure(str(datos["a"]), orden)
        return {"sup": "oo", "inf": str(datos["a"]), "sup_alcanzado": False,
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": None, "_inf_e": a, "forma": "seminfinito"}
    if "a" in datos and "b" in datos:
        a, b = enclosure(str(datos["a"]), orden), enclosure(str(datos["b"]), orden)
        return {"sup": str(datos["b"]), "inf": str(datos["a"]),
                "sup_alcanzado": not bool(datos.get("abierto_b")),
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": b, "_inf_e": a, "forma": "intervalo"}
    if "expr" in datos:
        expr, var = str(datos["expr"]), str(datos["var"])
        desde = int(datos.get("desde", 1))
        r = C.calcular(C.Peticion("limite", {"expr": expr, "var": var, "punto": "oo"}))
        if not r.ok or r.exacto is None:
            raise C.unsupported("el límite de la sucesión no se decide")
        limite = str(r.exacto)
        orden_s = str(datos.get("orden", "auto"))
        if orden_s == "auto":
            f = mx.parse(expr)
            diff = mx.Sub(mx.substitute(f, var, mx.Add(mx.Sym(var), mx.ONE)), f)
            muestras = [mx.valor_real(diff, {var: F(n)})
                        for n in (desde, desde + 1, desde + 2)]
            if any(v is None for v in muestras) or not (
                    all(v > 0 for v in muestras) or all(v < 0 for v in muestras)):
                raise C.unsupported("no se decide la monotonía de la sucesión")
            orden_s = "creciente" if muestras[0] > 0 else "decreciente"
        ec = {"expr": f"({expr}) - ({limite}) = 0", "var": var}
        r2 = C.calcular(C.Peticion("resolver", ec))
        alcanza_limite = not (isinstance(r2.exacto, list) and r2.exacto == ["sin solución"])
        pv = C.calcular(C.Peticion("evaluar", {"expr": expr, "valores": {var: desde}}))
        if pv.ok and pv.exacto is not None:
            primer = str(pv.exacto)
        else:
            primer = str(mx.valor_real(
                mx.substitute(mx.parse(expr), var, mx.Num(F(desde))), {}))
        if orden_s == "creciente":
            sup, sup_ok = limite, alcanza_limite
            inf, inf_ok = primer, True
        else:
            inf, inf_ok = limite, alcanza_limite
            sup, sup_ok = primer, True
        return {"sup": sup, "inf": inf, "sup_alcanzado": sup_ok,
                "inf_alcanzado": inf_ok,
                "_sup_e": enclosure(sup, orden) if sup != "oo" else None,
                "_inf_e": enclosure(inf, orden) if inf != "oo" else None,
                "forma": f"sucesión {orden_s}",
                "hipotesis": f"monotonía {orden_s} según el motor"}
    raise C.error("BAD_INPUT", "forma de conjunto no reconocida")


# ------------------------------------------------------------ imagen f(I)

_INF = {"oo", "+oo", "∞", "+∞"}
_MINF = {"-oo", "−oo", "-∞", "−∞"}


def _admitida(e: mx.Expr, var: str) -> None:
    """Solo funciones racionales con |·|: en ellas los puntos críticos, los
    ceros de los denominadores y los de los argumentos de |·| son raíces de
    polinomios, que ``resolver`` da exactas. Lo demás se rechaza (fail closed)."""
    if isinstance(e, mx.Num):
        return
    if isinstance(e, mx.Sym):
        if e.name != var:
            raise C.unsupported(f"parámetro {e.name}: la imagen solo se estudia sin parámetros")
        return
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        _admitida(e.left, var)
        _admitida(e.right, var)
        return
    if isinstance(e, mx.Neg):
        _admitida(e.arg, var)
        return
    if isinstance(e, mx.Pow) and mx.exact_integer(e.exponent) is not None:
        _admitida(e.base, var)
        return
    if isinstance(e, mx.Call) and e.name == "abs" and len(e.args) == 1:
        _admitida(e.args[0], var)
        return
    raise C.unsupported(f"imagen de {mx.text(e)}: solo funciones racionales con |·|")


def _recoge(e: mx.Expr, abs_args: list, dens: list) -> None:
    if isinstance(e, mx.Div):
        dens.append(e.right)
    if isinstance(e, mx.Pow) and (mx.exact_integer(e.exponent) or 0) < 0:
        dens.append(e.base)
    if isinstance(e, mx.Call) and e.name == "abs":
        abs_args.append(e.args[0])
    for hijo in ("left", "right", "arg", "base"):
        if hasattr(e, hijo):
            _recoge(getattr(e, hijo), abs_args, dens)
    if isinstance(e, mx.Call):
        for a in e.args:
            _recoge(a, abs_args, dens)


def _ceros(g: mx.Expr, var: str) -> list[F]:
    """Ceros reales de g, exactos; si alguno no es racional, se rechaza."""
    r = C.calcular(C.Peticion("resolver", {"expr": f"{mx.text(g)} = 0", "var": var}))
    if not r.ok or not isinstance(r.exacto, list):
        raise C.unsupported(f"no se resuelve {mx.text(g)} = 0")
    if r.exacto == ["sin solución"]:
        return []
    out = []
    for z in r.exacto:
        v = mx.exact_value(mx.parse(str(z)))
        if v is None:
            raise C.unsupported(f"raíz no racional {z} de {mx.text(g)} = 0: fuera de alcance")
        out.append(v)
    return out


def _quita_abs(e: mx.Expr, x: float, var: str) -> mx.Expr:
    """Sustituye cada |g| por ±g según el signo de g en x (constante en el tramo)."""
    if isinstance(e, mx.Call) and e.name == "abs":
        g = _quita_abs(e.args[0], x, var)
        v = mx.valor_real(g, {var: x})
        if v is None or v == 0:
            raise C.unsupported("signo de |·| no decidido en el tramo")
        return g if v > 0 else mx.Neg(g)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_quita_abs(e.left, x, var), _quita_abs(e.right, x, var))
    if isinstance(e, mx.Neg):
        return mx.Neg(_quita_abs(e.arg, x, var))
    if isinstance(e, mx.Pow):
        return mx.Pow(_quita_abs(e.base, x, var), e.exponent)
    return e


def _exacta(e: mx.Expr, var: str, z: F) -> F:
    """f(z) en ℚ para la gramática admitida (racional con |·|)."""
    if isinstance(e, mx.Num):
        return e.value
    if isinstance(e, mx.Sym):
        return z
    if isinstance(e, mx.Neg):
        return -_exacta(e.arg, var, z)
    if isinstance(e, mx.Call):
        return abs(_exacta(e.args[0], var, z))
    if isinstance(e, mx.Pow):
        return _exacta(e.base, var, z) ** mx.exact_integer(e.exponent)
    a, b = _exacta(e.left, var, z), _exacta(e.right, var, z)
    if isinstance(e, mx.Add):
        return a + b
    if isinstance(e, mx.Sub):
        return a - b
    if isinstance(e, mx.Mul):
        return a * b
    return a / b


def _extremo(texto: str) -> float | F:
    t = texto.strip()
    if t in _INF:
        return math.inf
    if t in _MINF:
        return -math.inf
    v = mx.exact_value(mx.parse(t))
    if v is None:
        raise C.unsupported(f"extremo {texto} no racional: fuera de alcance")
    return v


def _valor_limite(texto: str) -> float | F:
    t = str(texto).replace(" ", "")
    if t in _INF:
        return math.inf
    if t in _MINF:
        return -math.inf
    v = mx.exact_value(mx.parse(t))
    if v is None:
        raise C.unsupported(f"límite {texto} no racional: fuera de alcance")
    return v


def _texto(v: float | F) -> str:
    if v == math.inf:
        return "oo"
    if v == -math.inf:
        return "-oo"
    return str(v)


def _imagen(datos: dict, orden: int) -> dict:
    """sup/inf de {f(x) : x ∈ I}. Candidatos: puntos críticos interiores (f' = 0),
    puntos angulosos de |·|, extremos cerrados (alcanzados) y límites laterales en
    extremos abiertos o infinitos (no alcanzados salvo que otro candidato alcanzado
    dé el mismo valor). f debe ser continua en I: un polo dentro se rechaza. Una
    malla fina comprueba después que ningún valor de f supera el sup ni baja del inf."""
    var = str(datos.get("var", "x"))
    f = mx.parse(str(datos["imagen"]))
    _admitida(f, var)
    a, b = _extremo(str(datos.get("a", "-oo"))), _extremo(str(datos.get("b", "oo")))
    if not a < b:
        raise C.error("BAD_INPUT", "intervalo vacío o degenerado")
    abierto_a = a == -math.inf or bool(datos.get("abierto_a"))
    abierto_b = b == math.inf or bool(datos.get("abierto_b"))
    abs_args: list = []
    dens: list = []
    _recoge(f, abs_args, dens)

    def dentro(z) -> bool:
        return (a < z or (z == a and not abierto_a)) and (z < b or (z == b and not abierto_b))

    for d in dens:
        for z in _ceros(d, var):
            if dentro(z):
                raise C.unsupported(f"f no es continua en el intervalo: polo en {var} = {z}")
    angulos = sorted({z for g in abs_args for z in _ceros(g, var) if a < z < b})
    cand: list[tuple[float | F, bool]] = []      # (valor, alcanzado)

    def valor_en(z: F) -> F:
        try:
            return _exacta(f, var, z)
        except ZeroDivisionError:
            raise C.unsupported(f"f({z}) no está definida") from None

    for z in angulos:
        cand.append((valor_en(z), True))
    cortes = [a, *angulos, b]
    for lo, hi in zip(cortes, cortes[1:]):
        if lo == -math.inf and hi == math.inf:
            medio = 0.0
        elif lo == -math.inf:
            medio = float(hi) - 1.0
        elif hi == math.inf:
            medio = float(lo) + 1.0
        else:
            medio = (float(lo) + float(hi)) / 2
        g = _quita_abs(f, medio, var)
        r = C.calcular(C.Peticion("derivar", {"expr": mx.text(g), "var": var}))
        if not r.ok or r.exacto is None:
            raise C.unsupported(f"no se deriva {mx.text(g)}")
        for z in _ceros(mx.parse(str(r.exacto)), var):
            if lo < z < hi:
                cand.append((valor_en(z), True))
    for extremo, abierto, lado in ((a, abierto_a, "+"), (b, abierto_b, "-")):
        if not abierto:
            cand.append((valor_en(extremo), True))
            continue
        e = {"expr": mx.text(f), "var": var, "punto": _texto(extremo)}
        if math.isfinite(extremo):
            e["lado"] = lado
        r = C.calcular(C.Peticion("limite", e))
        if not r.ok or r.exacto is None:
            raise C.unsupported(f"límite en {_texto(extremo)} no decidido")
        cand.append((_valor_limite(str(r.exacto)), False))

    sup = max(v for v, _ in cand)
    inf = min(v for v, _ in cand)
    sup_ok = any(al and v == sup for v, al in cand)
    inf_ok = any(al and v == inf for v, al in cand)

    # comprobación independiente: malla en I (x = tan t para extremos infinitos)
    ta = -math.pi / 2 if a == -math.inf else math.atan(float(a))
    tb = math.pi / 2 if b == math.inf else math.atan(float(b))
    for k in range(1, 4000):
        x = math.tan(ta + (tb - ta) * k / 4000)
        y = mx.valor_real(f, {var: x})
        if y is None:
            continue
        if (sup != math.inf and y > float(sup) + 1e-9 * max(1.0, abs(float(sup)))) or \
                (inf != -math.inf and y < float(inf) - 1e-9 * max(1.0, abs(float(inf)))):
            raise C.error("DISCREPANT", f"f({x}) = {y} fuera de [{_texto(inf)}, {_texto(sup)}]")

    def encl(v):
        return None if not isinstance(v, F) else Enclosure(v, v)

    return {"sup": _texto(sup), "inf": _texto(inf), "sup_alcanzado": sup_ok,
            "inf_alcanzado": inf_ok, "_sup_e": encl(sup), "_inf_e": encl(inf),
            "forma": "imagen de una función en un intervalo",
            "hipotesis": "f racional con |·| y continua en el intervalo; candidatos: "
                         "f' = 0, puntos angulosos, extremos y límites laterales"}
