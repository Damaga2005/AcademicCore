# SPDX-License-Identifier: MIT
"""Calculadoras de limite, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_limites.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: limite.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expresion_de,
    _finalizar,
    _presentable,
    _saca_signo,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

_STIRLING_RESTO: list = []


def _ln_stirling(a: mx.Expr, con_resto: bool) -> mx.Expr:
    t = mx.text(a)
    base = f"({t})*ln({t}) - ({t}) + ln(2*pi*({t}))/2"
    return mx.parse(base + (f" + 1/(12*({t}))" if con_resto else ""))


def _ln_exp_fuera(e: mx.Expr) -> mx.Expr:
    """ln(exp(L)·u) → L + ln(u) en todo el árbol."""
    if isinstance(e, mx.Call) and e.name == "ln":
        return _ln_expande(_ln_exp_fuera(e.args[0]))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_ln_exp_fuera(e.left), _ln_exp_fuera(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_ln_exp_fuera(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_ln_exp_fuera(e.base), _ln_exp_fuera(e.exponent))
    return e


def _solo_en_ln(e: mx.Expr, nombre: str) -> bool:
    """Cada aparición de ``nombre`` está dentro de un ln cuyo argumento lo usa solo
    multiplicativamente."""
    if nombre not in mx.variables(e):
        return True
    if isinstance(e, mx.Call) and e.name == "ln":
        return _solo_multiplicativo(e.args[0], nombre)
    if isinstance(e, mx.Sym):
        return False
    hijos = [getattr(e, h) for h in ("left", "right", "arg", "base", "exponent", "radicand")
             if isinstance(getattr(e, h, None), mx.Expr)] + list(getattr(e, "args", ()) or ())
    return all(_solo_en_ln(h, nombre) for h in hijos)


def _con_de_moivre(texto: str) -> tuple[mx.Expr, str]:
    """n! → √(2πn)·(n/e)ⁿ (De Moivre) cuando los factoriales solo multiplican o dividen:
    en un cociente o producto la equivalencia asintótica conserva el límite."""
    from academic_core.domain.circuits.mathlab import convergencia_base

    T = convergencia_base.leer(texto, "n")
    expr = T.expr
    _STIRLING_RESTO.clear()
    for i, a in enumerate(T.factoriales):
        nombre = f"F_{i}"
        st = mx.parse(f"sqrt(2*pi*({mx.text(a)}))*(({mx.text(a)})/e)^({mx.text(a)})")
        if not _solo_multiplicativo(expr, nombre):
            # ln(n!) = ln(√(2πn)(n/e)ⁿ) + θ/(12n), 0 < θ < 1 (Stirling con resto):
            # dentro de un logaritmo la corrección es o(1), y se exige que el límite
            # no cambie al añadirla (auditoría: ln(n!)/(n·ln n) no se sabía)
            if not _solo_en_ln(expr, nombre):
                raise C.error("UNSUPPORTED", "un factorial sumado a otra cosa: De Moivre no "
                              "conserva el límite; agrupa los factoriales en un cociente")
            _STIRLING_RESTO.append((nombre, a, st))
            # en forma exp(ln k!): así ln(k!) queda k·ln k − k + ½·ln(2πk), sin potencias
            # de exponente variable que el logaritmo tendría que deshacer
            st = mx.Call("exp", (_ln_stirling(a, False),))
            expr = _ln_exp_fuera(mx.substitute(expr, nombre, st))
            try:
                from academic_core.domain.circuits.mathlab import multiple_integrando
                expr = multiple_integrando._limpio(expr)       # n·ln n − n·ln n se cancela antes del límite
            except Exception:  # noqa: BLE001
                pass
            continue
        expr = mx.substitute(expr, nombre, st)
        continue
        st = mx.parse(f"sqrt(2*pi*({mx.text(a)}))*(({mx.text(a)})/e)^({mx.text(a)})")
        expr = mx.substitute(expr, nombre, st)
    return expr, f"De Moivre: k! ~ √(2πk)·(k/e)^k ({len(T.factoriales)} factorial(es))"


def _ln_expande(e: mx.Expr) -> mx.Expr:
    """ln de un producto/cociente/potencia como suma (para límites de De Moivre)."""
    if isinstance(e, mx.Mul):
        return mx.Add(_ln_expande(e.left), _ln_expande(e.right))
    if isinstance(e, mx.Div):
        return mx.Sub(_ln_expande(e.left), _ln_expande(e.right))
    if isinstance(e, mx.Pow):
        if e.base == mx.Const("e"):
            return e.exponent
        return mx.Mul(e.exponent, _ln_expande(e.base))
    if isinstance(e, mx.Root):
        return mx.Div(_ln_expande(e.radicand), mx.Num(Fraction(e.degree)))
    if isinstance(e, mx.Call) and e.name == "exp":
        return e.args[0]
    if e == mx.Const("e"):
        return mx.Num(Fraction(1))
    q = mx.exact_value(e) if not mx.variables(e) else None
    if q is not None and q > 0 and isinstance(e, mx.Num):
        # ln(4) = 2·ln 2: logaritmos de primos, para que se cancelen exactos
        from academic_core.domain.circuits.mathlab import enteros as EN

        q = Fraction(q)
        if q == 1:
            return mx.Num(Fraction(0))
        if max(q.numerator, q.denominator) < 10 ** 12:
            total: mx.Expr = mx.Num(Fraction(0))
            for n_, signo in ((q.numerator, 1), (q.denominator, -1)):
                if n_ > 1:
                    for pr, k in EN.factorizacion(n_).items():
                        total = mx.Add(total, mx.Mul(mx.Num(Fraction(signo * k)),
                                                     mx.Call("ln", (mx.Num(Fraction(pr)),))))
            return total
    return mx.Call("ln", (e,))


def _limite_por_logaritmo(expr, var, punto, lado, trace):
    """lím f = exp(lím ln f) con ln f desarrollado en suma (f > 0)."""
    from academic_core.domain.circuits.mathlab import limites_base
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import multiple_integrando

    L = multiple_integrando._limpio(_ln_expande(expr))
    trace.regla("limite.logaritmo", f"ln f = {mx.text(L)}",
                why="los factores de De Moivre se combinan mejor como suma de logaritmos")
    try:
        rl = limites_motor.limite(L, var, punto, lado, trace)
    except limites_base.NoSe as exc:
        raise C.unsupported(f"{C.NO_EXACT}: {exc}") from None
    v = str(rl.valor)
    if "+∞" in v or v in ("oo", "+oo"):
        return limites_motor.Limite("+∞", None, (), "")
    if "−∞" in v or "-oo" in v or "-∞" in v:
        return limites_motor.Limite("0", mx.Num(Fraction(0)), (), "")
    val = multiple_integrando._limpio(mx.Call("exp", (rl.expr,)))
    return limites_motor.Limite(mx.text(val), val, (), "")


def _comprueba_factoriales(texto, var, r) -> tuple[bool, str]:
    """El término original con lgamma en n = 10³, 10⁴, 10⁵ frente al límite."""
    import math as _m

    from academic_core.domain.circuits.mathlab import convergencia_base

    T = convergencia_base.leer(texto, var)
    vals = []
    for n in (1000, 10000, 100000):
        lg = 0.0
        e = mx.substitute(T.expr, var, mx.Num(Fraction(n)))
        signo = 1
        for i, a in enumerate(T.factoriales):
            av = float(mx.valor_real(mx.substitute(a, var, mx.Num(Fraction(n))), {}))
            # el factorial entra como e^(lgamma): se sustituye por una variable y se
            # trabaja en logaritmos
            e = mx.substitute(e, f"F_{i}", mx.Call("exp", (mx.Sym(f"L_{i}"),)))
            lg = lg  # noqa: PLW0127
            vals_i = _m.lgamma(av + 1)
            e = mx.substitute(e, f"L_{i}", mx.Num(Fraction(vals_i)))
        try:
            from academic_core.domain.circuits.mathlab import multiple_integrando

            lnv = mx.valor_real(multiple_integrando._limpio(_ln_expande(e)), {})
        except Exception:  # noqa: BLE001
            lnv = None
        vals.append(lnv)
        _ = signo
    if any(v is None for v in vals):
        return False, "no se pudo evaluar"
    destino = str(r.valor)
    # divergencia del logaritmo: o ya es grande, o los saltos por década no se
    # encogen (−½·ln n salta lo mismo cada década; una convergencia a un valor finito
    # salta 10 veces menos cada década)
    d1, d2 = vals[1] - vals[0], vals[2] - vals[1]
    if "+∞" in destino:
        ok = vals[2] > vals[1] > vals[0] and (vals[2] > 5 or d2 > 0.5 * d1)
    elif destino == "0":
        ok = vals[2] < vals[1] < vals[0] and (vals[2] < -8 or d2 < 0.5 * d1)
    else:
        objetivo = _m.log(abs(float(mx.valor_real(r.expr, {}))))
        errs = [abs(v - objetivo) for v in vals]
        ok = errs[2] < errs[0] + 1e-12 and errs[2] < 1e-3
        if not ok and errs[2] < errs[1] < errs[0]:
            # se acerca, pero como 1/ln n: ni confirma ni contradice
            return None, ("no concluyente (convergencia lenta): ln|término| en n = 10³, 10⁴, "
                          "10⁵: " + ", ".join(f"{v:.6g}" for v in vals))
    return ok, "ln|término| en n = 10³, 10⁴, 10⁵: " + ", ".join(f"{v:.6g}" for v in vals)


def _solo_multiplicativo(e: mx.Expr, nombre: str) -> bool:
    if nombre not in mx.variables(e):
        return True
    if isinstance(e, mx.Sym):
        return True
    if isinstance(e, (mx.Mul, mx.Div)):
        return _solo_multiplicativo(e.left, nombre) and _solo_multiplicativo(e.right, nombre)
    if isinstance(e, mx.Pow):
        return nombre not in mx.variables(e.exponent) and _solo_multiplicativo(e.base, nombre)
    if isinstance(e, mx.Neg):
        return _solo_multiplicativo(e.arg, nombre)
    return False


def _limite_stirling(peticion: C.Peticion, texto: str, e: dict) -> C.Resultado | None:
    """ln(k!) sumado a otras cosas en n → ∞: la serie asintótica de ln k! con resto acotado.
    None si los factoriales solo multiplican (lo lleva De Moivre) o la forma no encaja."""
    from academic_core.domain.circuits.mathlab import convergencia_base
    from academic_core.domain.circuits.mathlab import stirling as ST

    if str(e["punto"]).replace(" ", "") not in ("oo", "+oo", "∞", "+∞", "inf"):
        return None
    try:
        T = convergencia_base.leer(texto, "n")
        if all(_solo_multiplicativo(T.expr, f"F_{i}") for i in range(len(T.factoriales))):
            return None
        r = ST.limite(texto)
    except (ST.NoAplica, ValidationError, UnsupportedError):
        return None
    trace = Trace()
    for etiqueta, porque in r.pasos:
        trace.regla("limite.stirling", etiqueta, why=porque)
    ok, detalle = ST.comprueba(texto, r.valor)
    trace.verificacion("limite.stirling.decimal", detalle)
    sello = (V.Seal(V.VERIFIED, "término original con k! exacto en n creciente", detalle)
             if ok else V.Seal(V.DISCREPANT, "término original con k! exacto", detalle))
    return _finalizar(peticion, trace, r.valor.texto, aproximado=None, sello=sello)




def _signos_limpios(e: mx.Expr) -> mx.Expr:
    """(−1)/(−π/2) → 1/(π/2): los signos de numerador y denominador se juntan."""
    if isinstance(e, mx.Div):
        s1, a = _saca_signo(_signos_limpios(e.left))
        s2, b = _saca_signo(_signos_limpios(e.right))
        if isinstance(b, mx.Mul) and isinstance(b.left, mx.Num) and b.left.value:
            # 1/(½·π) → 2/π
            a = mx.Mul(mx.Num(1 / b.left.value), a) if a != mx.ONE else mx.Num(1 / b.left.value)
            b = b.right
        d = mx.Div(a, b)
        return d if s1 * s2 > 0 else mx.Neg(d)
    for tipo, campos in ((mx.Mul, ("left", "right")), (mx.Add, ("left", "right")),
                         (mx.Sub, ("left", "right")), (mx.Pow, ("base", "exponent"))):
        if isinstance(e, tipo):
            return tipo(*(_signos_limpios(getattr(e, c)) for c in campos))
    if isinstance(e, mx.Neg):
        return mx.Neg(_signos_limpios(e.arg))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_signos_limpios(a) for a in e.args))
    return e


def _fraccion_delante(e: mx.Expr) -> mx.Expr:
    """½·π → π/2, −¾·π → −3π/4 (como se escribe a mano)."""
    q = mx.exact_value(e.left) if isinstance(e, mx.Mul) and not mx.variables(e.left) else None
    if isinstance(q, Fraction) and q.denominator != 1 and not mx.variables(e.right):
        num = e.right if abs(q.numerator) == 1 else mx.Mul(mx.Num(Fraction(abs(q.numerator))), e.right)
        d = mx.Div(_fraccion_delante(num), mx.Num(Fraction(q.denominator)))
        return mx.Neg(d) if q < 0 else d
    if isinstance(e, (mx.Add, mx.Sub)):
        return type(e)(_fraccion_delante(e.left), _fraccion_delante(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_fraccion_delante(e.arg))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_fraccion_delante(a) for a in e.args))
    return e


def _limite_presentable(r):
    """El valor exacto de un límite, simplificado para leerlo (exp(2·ln 3) → 9)."""
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import multiple_integrando

    if r.laterales:
        nuevos = []
        for lado_, v in r.laterales:
            try:
                v = mx.text(_fraccion_delante(mx.parse(v))) if "∞" not in v else v
            except Exception:  # noqa: BLE001
                pass
            nuevos.append((lado_, v))
        return limites_motor.Limite(r.valor, r.expr, tuple(nuevos), r.indeterminacion)
    if r.expr is None:
        return r
    try:
        nuevo = _presentable(multiple_integrando._limpio(_signos_limpios(r.expr)), Trace(), profunda=True)
        a, b = mx.valor_real(nuevo, {}), mx.valor_real(r.expr, {})
    except Exception:  # noqa: BLE001 - se queda la forma del motor
        return r
    if a is None or b is None or abs(a - b) > 1e-12 * max(1.0, abs(b)):
        return r
    nuevo = _fraccion_delante(nuevo)
    return limites_motor.Limite(mx.text(nuevo), nuevo, r.laterales, r.indeterminacion)


def _sin_internas(texto: str, var: str, punto: str) -> str:
    """Los mensajes del motor hablan de _w = 1/(x − p): al usuario, en su variable."""
    if "_w" not in texto and "_u" not in texto:
        return texto
    cuerpo = texto.split(":", 1)[-1].strip() if ":" in texto else texto
    if punto.lstrip("+-") in ("oo", "inf", "∞"):
        signo = "-" if punto.startswith("-") else ""
        return cuerpo.replace("_w", f"({signo}{var})" if signo else var).replace("_u", f"(1/{var})")
    return cuerpo.replace("_w", f"(1/({var} − {punto}))").replace("_u", f"({var} − {punto})")


def _limite_en_borde(expr, var, punto, lado, infinito, trace):
    """f no existe en ℝ a un lado del punto (√x en 0, ln x en −1): el límite se toma
    en el dominio, y si no queda ningún lado se dice que está fuera de él."""
    from academic_core.domain.circuits.mathlab import limites_motor

    lados = [lado] if lado else ["+", "-"]
    hallados, fuera = [], []
    for l in lados:
        try:
            hallados.append((l, limites_motor.limite(expr, var, punto, "" if infinito else l, Trace())))
        except ValidationError as exc:
            if "UNDEFINED" not in str(exc):
                raise
            fuera.append(l)
    nombre = {"+": "la derecha", "-": "la izquierda"}
    if not hallados:
        donde = ("cerca de" if len(fuera) > 1 or infinito else f"a {nombre[fuera[0]]} de")
        raise C.error("UNDEFINED", f"{mx.text(expr)} no está definida en ℝ {donde} "
                                   f"{var} = {punto}: el límite no existe (fuera del dominio)")
    l, r = hallados[0]
    if fuera:
        trace.regla("limite.dominio", f"{mx.text(expr)} solo existe en ℝ por {nombre[l]} de "
                                      f"{punto}: el límite es el lateral por {nombre[l]}",
                    why="un límite se toma dentro del dominio de la función; al otro lado "
                        "no hay puntos que aproximar")
    return limites_motor.Limite(r.valor, r.expr, (l,), r.indeterminacion)


def _limite_con_letras(peticion: C.Peticion, expr: mx.Expr, var: str, punto: str, lado: str, otras: list[str]) -> C.Resultado | None:
    """Con otras letras en la función o en el punto; None si no hay ninguna o no sale así."""
    from academic_core.domain.circuits.mathlab import limite_con_letras as L

    limpio = punto.replace(" ", "")
    if limpio.lstrip("+-") in ("oo", "inf", "∞") or limpio[-1:] in "+-":
        return None
    p = mx.parse(punto)
    letras = sorted(set(otras) | mx.variables(p) - {var})
    if not letras or var in mx.variables(p):
        return None
    trace = Trace()
    try:
        r = L.limite(expr, var, p, trace)
        bien = L.comprueba(expr, var, p, r.expr if r.expr is not None else r.texto, letras, lado)
    except (UnsupportedError, ValidationError) as exc:
        if mx.variables(p):                                 # el camino de siempre leería «(a² − a²)/(a − a)» como un valor
            raise C.unsupported(f"{C.NO_EXACT}: {str(exc).split(': ', 1)[-1]}") from None
        return None
    if bien is not True and not mx.variables(p):
        return None
    detalle = f"{', '.join(letras)} con varios valores, acercándose al punto"
    sello = V.Seal(V.DISCREPANT if bien is False else V.VERIFIED if bien and r.exacto else V.NUMERIC_ONLY, "evaluación numérica con valores en las letras", detalle)
    texto = r.texto
    if lado and texto.startswith("no existe"):
        texto = texto.split("derecha " if lado == "+" else "izquierda ")[1].split(",")[0]
    trace.verificacion("limite.letras.numerico", detalle)
    return _finalizar(peticion, trace, r.expr if r.expr is not None else texto, aproximado=None, sello=sello, avisos=r.condiciones)


def _repasa_casos(casos, expr: mx.Expr, var: str, punto: str, letra: str, lado: str) -> list[tuple[str, bool | None]]:
    """Los casos de un límite con parámetro que no aguantan ponerles números (False) o que no se han podido mirar (None)."""
    from academic_core.domain.circuits.mathlab import limite_con_letras as L

    fuera: list[tuple[str, bool | None]] = []
    infinito = punto.lstrip("+-") in ("oo", "inf", "∞")
    for c in casos:
        if c.condicion == "método" or c.condicion.startswith(f"{letra} = "):
            continue
        if c.valor.startswith("no lo sé"):
            fuera.append((c.condicion, None))
            continue
        vale = L.caso_vale(c.condicion, letra)
        try:
            v: object = c.valor if "∞" in c.valor else mx.parse(c.valor)
            bien = L.comprueba(expr, var, punto if infinito else mx.parse(punto), v, [letra], lado, vale) if vale else None
        except (ValidationError, UnsupportedError):
            bien = None
        if bien is False:
            fuera.append((c.condicion, False))
    return fuera


def _calc_limite(peticion: C.Peticion) -> C.Resultado:
    """ML-2 (T3): ``{"expr": "sin(x)/x", "var": "x", "punto": "0", "lado": "+"|"-"|""}``;
    ``punto`` may be ``oo`` or ``-oo``."""
    from academic_core.domain.circuits.mathlab import limites_base
    from academic_core.domain.circuits.mathlab import limites_motor

    e = peticion.entrada
    if not isinstance(e, dict) or "punto" not in e:
        raise C.error("BAD_INPUT", "se espera {'expr': ..., 'punto': ..., 'lado': ...}")
    texto_expr = str(e.get("expr") or e.get("f") or "")
    moivre = None
    if "!" in texto_expr:
        stirling = _limite_stirling(peticion, texto_expr, e)
        if stirling is not None:
            return stirling
        expr, moivre = _con_de_moivre(texto_expr)
    else:
        expr = _expresion_de(e, "expr", "f")
    libres = sorted(mx.variables(expr))
    var = str(e.get("var") or next((v for v in ("x", "t", "n", "z", "y") if v in libres),
                                   (libres or ["x"])[0]))
    otras = [v for v in libres if v != var]
    if e.get("vale") not in (None, ""):
        from academic_core.domain.circuits.mathlab import valores_de_una_letra

        trace, letra = Trace(), str(e.get("letra") or (otras or ["a"])[0])
        sale = valores_de_una_letra.limite(expr, var, str(e["punto"]), str(e.get("lado") or ""), mx.parse(str(e["vale"])), letra, trace)
        return _finalizar(peticion, trace, [f"{letra} = {t}" for t, _v in sale] or f"Ningún valor de {letra}", aproximado=sale[0][1] if len(sale) == 1 else None, sello=V.Seal(V.VERIFIED, "el límite rehecho con cada valor puesto" if sale else "ningún caso del límite da ese valor", ""))
    if not e.get("parametro") and moivre is None and (con_letras := _limite_con_letras(peticion, expr, var, str(e["punto"]), str(e.get("lado") or ""), otras)) is not None:
        return con_letras
    if len(otras) == 1 and not e.get("parametro"):
        # (a^x − 1)/x: la otra letra es un parámetro, y el límite se da según su valor
        e = dict(e, parametro=otras[0], var=var)
    punto, lado = str(e["punto"]).replace(" ", ""), str(e.get("lado", ""))
    # «0+», «2-», «0^+»: el lado escrito en el punto
    for marca, l in (("^+", "+"), ("^-", "-"), ("+", "+"), ("-", "-")):
        if punto.endswith(marca) and punto[:-len(marca)] not in ("", "oo", "+oo", "-oo"):
            punto, lado = punto[:-len(marca)], l
            break
    trace = Trace()
    if moivre:
        trace.regla("limite.moivre", moivre,
                    why="en productos y cocientes, sustituir por un equivalente no cambia el "
                        "límite (lím a/b = lím a′/b′ si a ~ a′ y b ~ b′)")
    if e.get("parametro"):
        alfa = str(e["parametro"])
        if not e.get("var"):
            # the variable is not the parameter, whatever the alphabet says
            otras = sorted(mx.variables(mx.parse(str(e.get("expr") or e.get("f")),
                                                 nombres={alfa})) - {alfa})
            var = otras[0] if otras else "x"
        expr = mx.parse(str(e.get("expr") or e.get("f")), nombres={alfa, var})
        casos = limites_motor.limite_con_parametro(expr, var, punto, alfa, lado, trace)
        texto = "; ".join(f"{c.condicion}: {c.valor}" for c in casos)
        barrido = any(c.condicion == "método" for c in casos)
        malos = []
        for c in casos:
            if c.condicion.startswith(f"{alfa} = "):
                v = mx.parse(c.condicion.split(" = ", 1)[1])
                g = mx.substitute(expr, alfa, v)
                try:
                    r1 = limites_motor.limite(g, var, punto, lado)
                    ok, _ = limites_motor.comprobacion_numerica(g, var, punto, 1 if lado != "-" else -1, r1)
                    if ok is False and not r1.valor.startswith("no existe"):
                        malos.append(c.condicion)
                except Exception:  # noqa: BLE001
                    pass
        dudosos = _repasa_casos(casos, expr, var, punto, alfa, lado)
        malos += [c for c, bien in dudosos if bien is False]
        barrido = barrido or bool(dudosos)
        sin_saber = [c.condicion for c in casos if c.valor.startswith("no lo sé")]
        sello = (V.Seal(V.DISCREPANT, "casos puntuales evaluados", ", ".join(malos)) if malos else
                 V.Seal(V.NUMERIC_ONLY, "falta por saber algún caso", ", ".join(sin_saber)) if sin_saber else
                 V.Seal(V.NUMERIC_ONLY, "algún caso no se ha podido comprobar", ", ".join(c for c, _b in dudosos)) if dudosos and not any(c.condicion == "método" for c in casos) else
                 V.Seal(V.NUMERIC_ONLY if barrido else V.VERIFIED,
                        "barrido exacto en el parámetro" if barrido else
                        "coeficientes que dependen del parámetro y sus ceros; casos comprobados "
                        "numéricamente", ""))
        return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)
    infinito_ = punto.lstrip("+-") in ("oo", "inf", "∞")
    aviso_dominio = ""
    try:
        try:
            r = limites_motor.limite(expr, var, punto, lado, trace)
        except ValidationError as exc:
            if "UNDEFINED" not in str(exc):
                raise
            lado_pedido = lado
            r = _limite_en_borde(expr, var, punto, lado, infinito_, trace)
            lado = r.laterales[0] if r.laterales else lado
            if not lado_pedido and lado and not infinito_:
                aviso_dominio = (f"límite lateral por {'la derecha' if lado == '+' else 'la izquierda'}"
                                 f": {mx.text(expr)} no está definida en ℝ al otro lado de "
                                 f"{var} = {punto}")
            r = limites_motor.Limite(r.valor, r.expr, (), r.indeterminacion)
    except limites_base.NoSe as exc:
        if not moivre:
            raise C.unsupported(f"{C.NO_EXACT}: {_sin_internas(str(exc), var, punto)}") from None
        r = _limite_por_logaritmo(expr, var, punto, lado, trace)
    if moivre and _STIRLING_RESTO:
        # ln de un factorial: el resto de Stirling está en (0, 1/(12k)); el límite
        # tiene que ser el mismo con el resto máximo
        from academic_core.domain.circuits.mathlab import limites_motor

        T2 = __import__("academic_core.domain.circuits.mathlab.series_numericas",
                        fromlist=["x"]).leer(texto_expr, "n")
        cota = T2.expr
        for i, a_ in enumerate(T2.factoriales):
            cota = mx.substitute(cota, f"F_{i}", mx.Call("exp", (_ln_stirling(a_, True),)))
        cota = _ln_exp_fuera(cota)
        try:
            from academic_core.domain.circuits.mathlab import multiple_integrando
            cota = multiple_integrando._limpio(cota)
        except Exception:  # noqa: BLE001
            pass
        try:
            r2 = limites_motor.limite(cota, var, punto, lado)
            igual = r2.valor == r.valor
        except Exception:  # noqa: BLE001
            igual = False
        if not igual:
            raise C.unsupported(f"{C.NO_EXACT}: el resto de la serie de ln k! cambia el límite")
        trace.regla("limite.stirling_resto", "con el resto de la serie de ln k! θ/(12k) el límite no "
                    "cambia", why="ln k! = ln(√(2πk)(k/e)^k) + θ/(12k), 0 < θ < 1")
    if moivre:
        ok, detalle = _comprueba_factoriales(texto_expr, var, r)
        sello = (V.Seal(V.VERIFIED, "factoriales evaluados con lgamma en n creciente", detalle)
                 if ok else V.Seal(V.NUMERIC_ONLY, "factoriales con lgamma", detalle) if ok is None
                 else V.Seal(V.DISCREPANT, "factoriales con lgamma", detalle))
        trace.verificacion("limite.lgamma", detalle)
        return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)
    r = _limite_presentable(r)
    infinito = punto.lstrip("+-") in ("oo", "inf", "∞")
    lados = [1] if infinito or lado == "+" else [-1] if lado == "-" else [1, -1]
    if r.valor.startswith("no existe"):
        sello = V.Seal(V.VERIFIED, "límites laterales distintos u oscilación",
                       r.texto())
    elif mx.variables(expr) - {var}:
        sello, aviso_letras = _con_numeros_en_las_letras(expr, var, punto, lados, r)
        abajo = sorted({mx.pretty(n.right) for n in (mx._walk(r.expr) if r.expr is not None else ()) if isinstance(n, mx.Div) and mx.variables(n.right)})
        aviso_dominio = ". ".join(t for t in (aviso_dominio, *(f"Si {d} ≠ 0" for d in abajo), aviso_letras) if t)
        if r.expr is not None and r.valor not in ("+∞", "−∞"):
            r = limites_motor.Limite(mx.pretty(r.expr), r.expr, r.laterales, r.indeterminacion)
    else:
        veredictos = [limites_motor.comprobacion_numerica(expr, var, punto, s, r) for s in lados]
        # un lado fuera del dominio real (acos x en 1 por la derecha) no se puede
        # evaluar: no cuenta, siempre que el otro lado sí confirme
        evaluables = [v for v in veredictos if v[1] != "no se puede evaluar cerca del punto"]
        if len(evaluables) < len(veredictos) and evaluables:
            veredictos = evaluables
        if all(ok for ok, _ in veredictos):
            sello = V.Seal(V.VERIFIED, "evaluación numérica acercándose al punto",
                           "; ".join(d for _, d in veredictos))
            trace.verificacion("limite.numerico", "; ".join(d for _, d in veredictos))
        elif not any(ok is False for ok, _ in veredictos):
            # convergencia logarítmica: los números no contradicen pero tampoco confirman
            sello = V.Seal(V.NUMERIC_ONLY, "evaluación numérica no concluyente",
                           "; ".join(d for _, d in veredictos))
        else:
            sello = V.Seal(V.DISCREPANT, "evaluación numérica acercándose al punto",
                           "; ".join(d for _, d in veredictos))
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello,
                      avisos=(aviso_dominio,) if aviso_dominio else ())


def _con_numeros_en_las_letras(expr, var: str, punto: str, lados: list[int], r) -> tuple[V.Seal, str]:
    """Con varias letras el límite se mide poniendo números en ellas, con todas las combinaciones de signos."""
    import itertools

    from academic_core.domain.circuits.mathlab import limites_motor

    letras = sorted(mx.variables(expr) - {var})
    if len(letras) > 4:
        return V.Seal(V.NUMERIC_ONLY, "sin comprobar con números", "demasiadas letras"), ""
    bien, mal, nada = [], [], 0
    for signos in itertools.product((1, -1), repeat=len(letras)):
        g, valor = expr, r.expr
        for i, (v, s) in enumerate(zip(letras, signos, strict=True)):
            k = mx.Num(Fraction(s * (3 + 2 * i), 2 + i))
            g, valor = mx.substitute(g, v, k), None if valor is None else mx.substitute(valor, v, k)
        try:
            veredictos = [limites_motor.comprobacion_numerica(g, var, punto, s, limites_motor.Limite(r.valor if r.valor in ("+∞", "−∞", "0") else "", valor)) for s in lados]
        except (AcademicCoreError, ArithmeticError, ValueError):
            nada += 1
            continue
        veredictos = [v for v in veredictos if v[1] != "no se puede evaluar cerca del punto"]
        if not veredictos or any(ok is None for ok, _ in veredictos):
            nada += 1
        else:
            (bien if all(ok for ok, _ in veredictos) else mal).append(signos)
    como = "evaluación numérica acercándose al punto, con números en las letras"
    if mal and not bien:
        return V.Seal(V.DISCREPANT, como, ""), ""
    if mal:
        casos = "; ".join(", ".join(f"{v} {'>' if s > 0 else '<'} 0" for v, s in zip(letras, c, strict=True)) for c in mal)
        return V.Seal(V.NUMERIC_ONLY, como, "no vale con cualquier signo"), f"El límite es otro con {casos}"
    if not bien:
        return V.Seal(V.NUMERIC_ONLY, como, "no se ha podido evaluar"), ""
    return V.Seal(V.VERIFIED, como, f"{len(bien)} combinaciones de signos"), "" if not nada else "Con algunos signos de las letras no se ha podido comprobar"


def _limite(peticion: C.Peticion) -> C.Resultado:
    """El límite, y si las letras no dejan decidirlo, según el signo de cada una."""
    try:
        return _calc_limite(peticion)
    except UnsupportedError:
        e = peticion.entrada
        if not isinstance(e, dict) or e.get("parametro") or e.get("vale") not in (None, "") or "!" in str(e.get("expr") or e.get("f") or "!"):
            raise
        from academic_core.domain.circuits.mathlab import limites_por_signos

        f = _expresion_de(e, "expr", "f")
        libres = sorted(mx.variables(f))
        var = str(e.get("var") or next((v for v in ("x", "t", "n", "z", "y") if v in libres), "x"))
        casos = limites_por_signos.casos(f, var, str(e["punto"]).replace(" ", ""), str(e.get("lado") or "")) if set(libres) - {var} else None
        if not casos:
            raise
        trace = Trace()
        trace.metodo("limite.signos", "Según el signo de las letras", why="el término que manda lleva una letra delante, y de su signo depende hacia dónde se va")
        for c, v in casos.items():
            trace.regla("limite.signos.caso", f"{c}: {v}" if c else v, why="calculado con números de ese signo, de varios tamaños")
        return _finalizar(peticion, trace, {f"Si {c}" if c else "Límite": v for c, v in casos.items()}, aproximado=None,
                          sello=V.Seal(V.NUMERIC_ONLY, "calculado con números de cada signo en las letras", "no es una demostración"),
                          avisos=("Con las letras distintas de 0",))


C.registrar("limite", _limite)
