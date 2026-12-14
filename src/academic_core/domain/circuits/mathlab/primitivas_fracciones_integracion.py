# SPDX-License-Identifier: MIT
"""Fracciones simples, hermite, repetidos y despacho de integracion, en el bloque escindido de ``primitivas.py``.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``primitivas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Fracciones, fracciones_simples.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.primitivas_base import (
    _desplaza,
    _mul,
    _no,
    _num,
    _poly_expr,
    _pow,
    _resta,
    _tex_desc,
    _tex_division,
    _tex_fact,
    _tex_frac,
)
from academic_core.domain.circuits.mathlab.primitivas_extension_cuartico import (
    _es_cubico,
    _integra_bicuadrada_ext,
    _integra_cuartico_factor,
    _integra_cubico,
    _integra_cubico_puro,
    _termino_raices,
)
from academic_core.domain.circuits.mathlab.primitivas_factorizacion import (
    _coef_txt,
    _como_elem,
    _factoriza_extension,
    _raiz_racional,
    _resuelve_campo,
    factoriza,
)
from academic_core.domain.circuits.mathlab.primitivas_sustitucion import (
    _integra_cuadratico_repetido,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _mas_entera(entera, primitiva, x: str):
    """Le suma a una primitiva la de la parte entera de la división.

    Hace falta porque quien llama divide N/D antes de elegir camino, y los caminos
    de Hermite y del cúbico recibían solo el resto: la parte entera se perdía y la
    respuesta salía con un término de menos. El camino de la extensión externa ya
    la sumaba por su cuenta; este es el mismo cálculo para los otros dos.
    """
    if not any(entera):
        return primitiva
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    return expresiones_ast.Add(_poly_expr(integral, x), primitiva)


def _fracciones_cubico(entera, N, D, x: str, trace) -> "Fracciones":
    """N/D con D un cúbico mónico irreducible sobre ℚ, envuelto en el mismo tipo
    que el camino de ℚ.

    Primero se prueban las potencias (x³+a)^m, que solo tienen la forma cerrada
    cuando ∛(−a) es radical —casi siempre—; y si no, el cúbico general, que
    cubre x³+x+1 y el *casus irreducibilis* de Cardano con su forma
    trigonométrica.
    """
    cubo = _cubic_puro_de(D)
    if cubo is not None:
        a, m = cubo
        primitiva = _integra_cubico_potencia(a, N, m, x, trace)
        if primitiva is None:
            raise _no("la potencia " + str(m) + " de " +
                      mvexpr_presentacion.text(_poly_expr([a, Fraction(0), Fraction(0), Fraction(1)], x)) +
                      " no se deja reducir por Hermite")
        desc = f"({mvexpr_presentacion.text(_poly_expr(N, x))})/({mvexpr_presentacion.text(_poly_expr(D, x))})"
        trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                    latex=_tex_desc(entera, N, D, x, desc))
        primitiva = _mas_entera(entera, primitiva, x)
        trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                    latex=_tex_frac(entera, N, D, x, primitiva),
                    why="una raíz cúbica exacta y la tabla del cuadrático que queda")
        return Fracciones(list(entera), [("cubico", list(D), list(N), m)], primitiva)
    if not _es_cubico(D):
        return None
    primitiva = _integra_cubico(D, N, x, trace)
    if primitiva is None:
        return None
    desc = f"({mvexpr_presentacion.text(_poly_expr(N, x))})/({mvexpr_presentacion.text(_poly_expr(D, x))})"
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(entera, N, D, x, desc))
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="una raíz real exacta del cúbico y la tabla del cuadrático que queda")
    return Fracciones(list(entera), [("cubico", list(D), list(N), 1)], primitiva)


def _inv_mod(a: list[Fraction], m: list[Fraction]) -> list[Fraction] | None:
    """a⁻¹ módulo m sobre ℚ (Euclides extendido); None si no son coprimos."""
    r0, r1 = RZ._recorta(list(m)), RZ._recorta(list(a))
    s0, s1 = [Fraction(0)], [Fraction(1)]
    while any(r1):
        q, r = RZ._divmod(r0, r1)
        r0, r1 = r1, RZ._recorta(r)
        prod = _mul(q, s1)
        n = max(len(s0), len(prod))
        s0, s1 = s1, RZ._recorta([(s0[k] if k < len(s0) else 0) - (prod[k] if k < len(prod) else 0)
                                  for k in range(n)])
    if len(RZ._recorta(r0)) != 1:
        return None
    c = r0[0]
    _, inv = RZ._divmod([v / c for v in s0], m)
    return RZ._recorta(inv)


def _fracciones_mixtas(entera, N, D, x: str, trace) -> "Fracciones | None":
    """D libre de repeticiones con factores irreducibles sobre ℚ de grado ≤ 3 y al
    menos un cúbico: (x − 1)(x³ + x² − 2x − 1).

    factoriza() se niega porque no sabe qué hacer con el cúbico, y el camino del
    cúbico solo acepta un cúbico solo. Aquí se parte N/D = Σ Nᵢ/Fᵢ sobre ℚ con
    Bézout (Nᵢ = N·(D/Fᵢ)⁻¹ mod Fᵢ, única porque los Fᵢ son coprimos) y cada
    pieza se integra con su camino: logaritmo, la tabla del cuadrático o Cardano.
    """
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    lider = D[-1]
    Dm = [c / lider for c in D]
    Nm = [c / lider for c in N]
    try:
        factores = AL.factores_irreducibles(Dm)
    except Exception:  # noqa: BLE001
        return None
    if any(m != 1 for _, m in factores):
        return None
    fs = [[Fraction(c) / Fraction(q[-1]) for c in q] for q, _ in factores]
    grados = [len(f) - 1 for f in fs]
    if len(fs) < 2 or 3 not in grados or max(grados) > 3:
        return None
    primitiva: expresiones_ast.Expr | None = None
    terminos: list[tuple] = []
    for f in fs:
        resto, _ = RZ._divmod(Dm, f)
        inv = _inv_mod(resto, f)
        if inv is None:
            return None
        _, Ni = RZ._divmod(_mul(Nm, inv), f)
        Ni = RZ._recorta(Ni) or [Fraction(0)]
        if not any(Ni):
            continue
        if len(f) == 2:
            r = -f[0]
            A = Ni[0]
            term = expresiones_ast.Mul(_num(A), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (_desplaza(expresiones_ast.Sym(x), r),)),)))
            terminos.append(("lineal", r, 1, A))
        elif len(f) == 3:
            sub = fracciones_simples(Ni, f, x, Trace())
            term = sub.primitiva
            terminos.extend(sub.terminos)
        else:
            term = _integra_cubico(f, Ni + [Fraction(0)] * (3 - len(Ni)), x, trace)
            if term is None:
                return None
            terminos.append(("cubico", list(f), list(Ni), 1))
        primitiva = term if primitiva is None else expresiones_ast.Add(primitiva, term)
    if primitiva is None:
        return None
    desc = " + ".join(f"({mvexpr_presentacion.text(_poly_expr(list(t[2]), x))})/({mvexpr_presentacion.text(_poly_expr(list(t[1]), x))})"
                      if t[0] == "cubico" else t[0] for t in terminos)
    trace.regla("fracciones.mixtas",
                "denominador = " + " · ".join(f"({mvexpr_presentacion.text(_poly_expr(f, x))})" for f in fs),
                after=desc,
                why="factores coprimos sobre ℚ: N/D = Σ Nᵢ/Fᵢ con Nᵢ = N·(D/Fᵢ)⁻¹ mod Fᵢ "
                    "(Bézout); cada pieza por su camino, el cúbico por Cardano")
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="suma de las primitivas de cada factor")
    return Fracciones(list(entera), terminos, primitiva)


def _fracciones_raices(entera, N, D, x: str, trace) -> "Fracciones":
    """N/D con D libre de repeticiones que nadie sabe partir, envuelto en el mismo
    tipo que el camino de ℚ.

    Es el último recurso del fallback: factoriza no lo parte (o lo parte con un
    resto grande), no es cúbico, no tiene repeticiones que quitar y la extensión
    tampoco lo parte. La suma sobre las raíces no necesita partir nada, así que
    aquí sale lo que en todos los demás caminos es imposible por forma.
    """
    primitiva = _termino_raices(D, N, x, trace)
    desc = f"({mvexpr_presentacion.text(_poly_expr(N, x))})/({mvexpr_presentacion.text(_poly_expr(D, x))})"
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(entera, N, D, x, desc))
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada raíz aporta su residuo por su logaritmo, sin desarrollar")
    return Fracciones(list(entera), [("raices", list(D), 1, *N)], primitiva)


def _fracciones_hermite_extension(entera, N, D, x: str, trace) -> "Fracciones":
    """Denominador repetido cuya parte libre de repeticiones solo se parte sobre una
    extensión: (x⁸+1)² es el caso.

    Se reduce **sobre ℚ** antes de factorizar, y aquí está el motivo: con D = (x⁸+1)²
    sale D_s = D_r = x⁸+1, así que

        N/D = (X/D_s)′ + Y/D_r,   y por tanto  ∫N/D = X/D_s + ∫Y/D_r

    y lo que queda, Y/(x⁸+1), es un denominador libre de repeticiones que el camino
    de la extensión ya resuelve. No hace falta descomponer un factor repetido sobre
    ℚ(√d), que es lo caro: basta con quitar la repetición antes.

    X/D_s entra en la respuesta **sin integrar**, por el mismo motivo que en
    _integra_cubico_potencia: integrarlo cambiaría (X/D_s)′ por X/D_s.

    Devuelve None si D no tiene repeticiones o si la parte reducida tampoco se sabe
    integrar; quien llama sigue con su camino.
    """
    reducto = _hermite(list(N), list(D))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    try:
        resto = fracciones_simples(Y, Dr, x, trace)
    except UnsupportedError:
        return None
    dX = expresiones_ast.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    primitiva = resto.primitiva if dX is None else expresiones_ast.Add(dX, resto.primitiva)
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.hermite_extension",
                f"∫ {mvexpr_presentacion.text(_poly_expr(N, x))}/({mvexpr_presentacion.text(_poly_expr(D, x))}) = "
                f"{mvexpr_presentacion.text(dX) if dX is not None else '0'} + "
                f"∫ {mvexpr_presentacion.text(_poly_expr(Y, x))}/({mvexpr_presentacion.text(_poly_expr(Dr, x))})",
                why="la repetición se quita antes de factorizar: lo que queda es un "
                    "denominador libre de repeticiones, que es lo que sabe integrar "
                    "el camino de la extensión. X/D_s entra sin integrar, porque es la "
                    "parte que ya es una derivada exacta")
    frac = Fracciones(list(entera), [("hermite_ext", list(X), list(Ds), list(Y), list(Dr))],
                      primitiva)
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="una derivada exacta más la parte libre de repeticiones")
    return frac


def _cubic_puro_de(D):
    """(a, m) si D = (x³ + a)^m con a racional, a ≠ 0 y la raíz ∛(−a) irracional.

    El a se estima en coma flotante y se **verifica exacto**: se compara
    (x³ + a)^m contra DEntero, así que una estimación perdida no da un resultado
    raro, da None. El signo no sale de D[0] —con (x³−2)² el término independiente
    es +4, no −4—, así que se prueban los dos y gana el que cuadra. Y si
    ∛(−a) sale racional se devuelve None, porque ese caso ya lo cubre el camino
    normal de raíz racional.
    """
    n = len(D) - 1
    if n == 0 or n % 3 or n // 3 > 4:
        return None                      # cota de trabajo: (x³+2)⁵ no entra
    m = n // 3
    if D[0] == 0:
        return None
    objetivo = RZ._recorta(list(D))
    magnitud = Fraction(abs(D[0]) ** (1.0 / m)).limit_denominator(10 ** 6)
    for a in (magnitud, -magnitud):
        if _pow([a, Fraction(0), Fraction(0), Fraction(1)], m) != objetivo:
            continue
        if _raiz_racional(-a) is not None:
            return None                  # raíz racional: lo cubre el camino normal
        return a, m
    return None


def _integra_cubico_potencia(a, N, m: int, x: str, trace):
    """∫ N/(x³ + a)^m. Para m = 1 va por la tabla; para m > 1, por Hermite.

    La reducción de Hermite da, con D = (x³+a)^m, que D_s = (x³+a)^(m−1) y
    D_r = x³+a — el **mismo** cúbico en las dos mitades—, así que

        N/(x³+a)^m = X/D_s + [Y/(x³+a)]′  … no:  = (X/D_s)′ + Y/D_r

    y por tanto

        ∫ N/(x³+a)^m dx = X/D_s + ∫ Y/(x³+a) dx

    Ojo al primer término: en la respuesta entra **X/D_s tal cual**, no su
    integral. Integrarlo también —que es lo primero que se le ocurre— cambia la
    derivada de X/D_s por X/D_s y el resultado discrepa, sin que ninguna de las
    dos mitades se vea mal por separado. Es la misma razón por la que
    _integra_repetido devuelve el cociente sin integrar.

    No hace falta una torre cúbica: la raíz entra como radical escrito y lo que
    queda, Y/(x³+a), lo integra _integra_cubico_puro, que ya lo sabe hacer.
    """
    cubo = [a, Fraction(0), Fraction(0), Fraction(1)]
    if m == 1:
        return _integra_cubico_puro(cubo, N, x, trace)
    reducto = _hermite(list(N), _pow(cubo, m))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    if RZ._recorta(list(Dr)) != cubo:
        return None                      # la reducción no salió como se esperaba
    dX = expresiones_ast.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    resto = _integra_cubico_potencia(a, Y, 1, x, trace)
    if resto is None:
        return None
    total = resto if dX is None else expresiones_ast.Add(dX, resto)
    trace.regla("fracciones.hermite_cubico",
                f"∫ {mvexpr_presentacion.text(_poly_expr(list(N), x))}/({mvexpr_presentacion.text(_poly_expr(cubo, x))})^{m} = "
                f"{mvexpr_presentacion.text(dX) if dX is not None else '0'} + "
                f"∫ {mvexpr_presentacion.text(_poly_expr(Y, x))}/({mvexpr_presentacion.text(_poly_expr(Dr, x))})",
                why="una potencia mayor que uno no tiene tabla propia: la parte que es "
                    "derivada exacta se separa como derivada de un cociente —y ese "
                    "cociente entra en la respuesta sin integrar— y lo que queda es el "
                    "mismo cúbico con la tabla de siempre")
    return total


def _fracciones_cubico_puro(N, D, x: str, trace) -> "Fracciones":
    """N/D con D = (x³ + a)^m, envuelto en el mismo tipo que el camino de ℚ."""
    cubic = _cubic_puro_de(D)
    if cubic is None:
        return None
    a, m = cubic
    primitiva = _integra_cubico_potencia(a, N, m, x, trace)
    if primitiva is None:
        raise _no("la potencia " + str(m) + " de " +
                  mvexpr_presentacion.text(_poly_expr([a, Fraction(0), Fraction(0), Fraction(1)], x)) +
                  " no se deja reducir por Hermite")
    desc = (f"({mvexpr_presentacion.text(_poly_expr(N, x))})/({mvexpr_presentacion.text(_poly_expr(D, x))})")
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(None, N, D, x, desc))
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(None, N, D, x, primitiva),
                why="una raíz cúbica exacta y la tabla del cuadrático que queda")
    return Fracciones([Fraction(0)], [("cubico", list(D), list(N), m)], primitiva)


def _fracciones_extension(N, D, x: str, trace):
    """Descompone N/D en fracciones parciales simples sobre ℚ(√d), y las integra.

    Solo cubre lo que _factoriza_extension sabe encontrar, y solo integra factores
    de grado 4, que es donde el camino algebraico está escrito. El resto —parte
    entera, factores repetidos, grados 2, 6 y 8— dice que no, en vez de devolver
    algo a medias.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

    n = len(D) - 1
    if len(N) >= len(D):
        raise _no("la parte entera todavía no está cubierta sobre la extensión")
    Dm = [c / D[-1] for c in D]
    Nm = [c / D[-1] for c in N]
    partes = _factoriza_extension(Dm)
    if partes is None:
        # No es solo que no se encuentre la partición: aunque se encontrara, el
        # camino de integración de aquí abajo solo cubre cuárticos, así que un
        # factor de grado 3 o más no saldría igual. Decir las dos cosas evita que
        # el mensaje sugiera que basta con ampliar la búsqueda.
        raise _no("el denominador no se parte sobre las extensiones cuadráticas que "
                  "se prueban, y su integral además necesitaría las raíces de un "
                  "factor de grado 3 o más, que aquí no hay")
    torre = partes[0].poli[0].t
    # que el producto de los factores sea justo D: si no, la descomposición de abajo
    # no representa la misma función y la respuesta saldría verificada sólo en el papel
    producto = [AL.Elem.racional(torre, 1)]
    for f in partes:
        producto = _mul(producto, list(f.poli))
    if len(producto) != len(Dm) or any(
            producto[k] != _como_elem(Dm[k], torre) for k in range(len(Dm))):
        raise _no("los factores encontrados no reproducen el denominador")
    for f in partes:
        if len(f.poli) != 5:
            raise _no("la integración sobre la extensión cubre cuárticos, y este "
                      f"factor es de grado {len(f.poli) - 1}")

    texto = " · ".join(f"({mvexpr_presentacion.text(_poly_expr(list(f.poli), x))})" for f in partes)
    trace.regla("fracciones.factorizacion_extension", f"denominador = {texto}",
                why="irreducible sobre ℚ, pero no sobre una extensión cuadrática")

    incognitas = [(f, j) for f in partes for j in range(4)]
    columnas = []
    for f, j in incognitas:
        resto, _ = RZ._divmod(Dm, list(f.poli))
        col = _mul(resto, [Fraction(0)] * j + [Fraction(1)])
        columnas.append((col + [Fraction(0)] * n)[:n])
    filas = [[columnas[c][k] for c in range(len(incognitas))] for k in range(n)]
    b = (Nm + [Fraction(0)] * n)[:n]
    valores = _resuelve_campo(filas, b, torre)
    if valores is None:
        raise _no("el sistema de coeficientes sobre la extensión no tiene solución única")
    trace.regla("fracciones.sistema_extension",
                f"igualando coeficientes: sistema lineal de {len(incognitas)} incógnitas "
                f"en {torre}, resuelto exacto",
                why="dos polinomios son iguales si lo son sus coeficientes")

    bloques = []
    i = 0
    for f in partes:
        num = valores[i:i + 4]
        i += 4
        if any(num):
            bloques.append((list(f.poli), num))
    if not bloques:
        raise _no("la descomposición sobre la extensión salió nula, que no puede ser")
    sumas = []
    for poli, num in bloques:
        term = _integra_bicuadrada_ext(poli, num, x, trace)
        if term is None:
            raise _no("el factor " + mvexpr_presentacion.text(_poly_expr(list(poli), x)) +
                      " se sale del camino algebraico: sus discriminantes no caben "
                      "en la torre")
        sumas.append(term)
    primitiva = sumas[0]
    for t in sumas[1:]:
        primitiva = expresiones_ast.Add(primitiva, t)
    desc = " + ".join(f"({mvexpr_presentacion.text(_poly_expr(num, x))})/({mvexpr_presentacion.text(_poly_expr(poli, x))})"
                      for poli, num in bloques)
    trace.regla("fracciones.descomposicion_extension", f"integrando = {desc}")
    return bloques, primitiva


# ---------------------------------------------------------------------------
# partial fractions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Fracciones:
    entera: list[Fraction]
    terminos: list[tuple]           # ("lineal", r, j, A) or ("cuadratico", (q0, q1), j, B, C)
    primitiva: expresiones_ast.Expr

    def descomposicion(self, x: str) -> str:
        partes = []
        if any(self.entera):
            partes.append(mvexpr_presentacion.text(_poly_expr(self.entera, x)))
        for t in self.terminos:
            if t[0] == "lineal":
                _, r, j, A = t
                base = x if r == 0 else (f"({x} − {r})" if r > 0 else f"({x} + {-r})")
                partes.append(f"{_coef_txt(A)}/{base}" + (f"^{j}" if j > 1 else ""))
            elif t[0] == "cuartico":
                partes.append(f"({mvexpr_presentacion.text(_poly_expr(list(t[3:]), x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "raices":
                partes.append(f"({mvexpr_presentacion.text(_poly_expr(list(t[3:]), x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "ext":
                partes.append(f"({mvexpr_presentacion.text(_poly_expr(list(t[2]), x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "cubico":
                partes.append(f"({mvexpr_presentacion.text(_poly_expr(list(t[2]), x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "hermite_ext":
                _, X, Ds, Y, Dr = t
                partes.append(f"d/dx[({mvexpr_presentacion.text(_poly_expr(X, x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(Ds, x))})] + "
                              f"({mvexpr_presentacion.text(_poly_expr(Y, x))})/"
                              f"({mvexpr_presentacion.text(_poly_expr(Dr, x))})")
            else:
                _, q, j, B, C = t
                quad = mvexpr_presentacion.text(_poly_expr(list(q) + [Fraction(1)], x))
                num = mvexpr_presentacion.text(_poly_expr([C, B], x))
                num = num if B == 0 and C.denominator == 1 and C >= 0 else f"({num})"
                partes.append(f"{num}/({quad})" + (f"^{j}" if j > 1 else ""))
        return " + ".join(partes)


def fracciones_simples(N: list[Fraction], D: list[Fraction], x: str,
                       trace: Trace | None = None) -> Fracciones:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    N, D = RZ._recorta(list(N)), RZ._recorta(list(D))
    entera: list[Fraction] = [Fraction(0)]
    if len(N) >= len(D):
        N_original = list(N)
        entera, N = RZ._divmod(N, D)
        trace.regla("fracciones.division", f"división: cociente {mvexpr_presentacion.text(_poly_expr(entera, x))}, "
                                           f"resto {mvexpr_presentacion.text(_poly_expr(N, x))}",
                    why="el grado del numerador tiene que ser menor que el del denominador",
                    latex=_tex_division(N_original, D, entera, N, x))
    try:
        lider, factores = factoriza(D)
    except UnsupportedError:
        # irreducible sobre ℚ no significa irreducible en todas partes: x⁸+1 se
        # parte sobre ℚ(√2) y x³+2 tiene la raíz exacta ∛2. Y un factor repetido
        # puede no impedir nada si la repetición se quita antes. Se prueban las
        # cosas de la más específica a la más general, y lo último es la suma
        # sobre las raíces: vale para cualquier grado porque no necesita forma.
        cubico = _fracciones_cubico(entera, N, D, x, trace)
        if cubico is not None:
            return cubico
        mixtas = _fracciones_mixtas(entera, N, D, x, trace)
        if mixtas is not None:
            return mixtas
        con_repetidos = _fracciones_hermite_extension(entera, N, D, x, trace)
        if con_repetidos is not None:
            return con_repetidos
        try:
            return _fracciones_extension_externa(entera, N, D, x, trace)
        except UnsupportedError:
            return _fracciones_raices(entera, N, D, x, trace)
    texto_fact = " · ".join(
        f"({mvexpr_presentacion.text(_poly_expr(list(f.poli), x))})" + (f"^{f.multiplicidad}" if f.multiplicidad > 1 else "")
        for f in factores)
    trace.regla("fracciones.factorizacion", f"denominador = {lider}·{texto_fact}",
                latex=_tex_fact(D, x, lider, texto_fact),
                why="raíces racionales con su multiplicidad; el resto, cuadráticos sin raíces reales")
    # unknowns
    incognitas = []      # (kind, factor, potencia j, índice del numerador k)
    for f in factores:
        for j in range(1, f.multiplicidad + 1):
            if len(f.poli) == 2:
                incognitas.append(("A", f, j, 0))
            elif len(f.poli) == 5:
                # un numerador de grado < deg f por cada potencia, no uno solo: con
                # multiplicidad > 1 las columnas de dos potencias salían idénticas
                # —las dos usaban D/f— y el sistema quedaba singular sin motivo
                incognitas.extend(("Q", f, j, k) for k in range(4))
            elif len(f.poli) >= 7:
                # el resto grande (grado ≥ 6) que integra la suma sobre raíces:
                # d incógnitas, una por coeficiente del numerador sobre el factor
                incognitas.extend(("R", f, j, k) for k in range(len(f.poli) - 1))
            else:
                incognitas.append(("B", f, j, 0))
                incognitas.append(("C", f, j, 0))
    n = len(D) - 1
    columnas = []
    Dm = [c / lider for c in D]
    for kind, f, j, k in incognitas:
        resto, _ = RZ._divmod(Dm, _pow(list(f.poli), j))
        if kind in ("Q", "R"):
            col = _mul(resto, [Fraction(0)] * k + [Fraction(1)])
        else:
            col = _mul(resto, [Fraction(0), Fraction(1)]) if kind == "B" else resto
        col = col + [Fraction(0)] * (n - len(col))
        columnas.append(col[:n])
    filas = [[columnas[c][k] for c in range(len(incognitas))] for k in range(n)]
    Nm = [c / lider for c in N] + [Fraction(0)] * n
    Q = L.cuerpo("Q")
    sistema = L.resolver_sistema(filas, Nm[:n], Q, Trace())
    if sistema.particular is None or sistema.nucleo:
        raise _no("el sistema de coeficientes no tiene solución única")
    valores = sistema.particular
    trace.regla("fracciones.sistema", "igualando coeficientes: sistema lineal de "
                                      f"{len(incognitas)} incógnitas, resuelto exacto",
                why="dos polinomios son iguales si lo son sus coeficientes")
    terminos = []
    i = 0
    for kind, f, j, k in incognitas:
        if kind == "A":
            terminos.append(("lineal", -f.poli[0], j, valores[i]))
            i += 1
        elif kind == "B":
            terminos.append(("cuadratico", (f.poli[0], f.poli[1]), j, valores[i], valores[i + 1]))
            i += 2
        elif kind == "Q" and k == 0:
            terminos.append(("cuartico", list(f.poli), j, *valores[i:i + 4]))
            i += 4
        elif kind == "R" and k == 0:
            d = len(f.poli) - 1
            terminos.append(("raices", list(f.poli), j, *valores[i:i + d]))
            i += d
    terminos = [t for t in terminos if any(v != 0 for v in t[3:])]
    primitiva = _integra(entera, terminos, x, trace)
    frac = Fracciones(entera, terminos, primitiva)
    trace.regla("fracciones.descomposicion", f"integrando = {frac.descomposicion(x)}",
                latex=_tex_desc(entera, N, D, x, frac.descomposicion(x)))
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada fracción tiene primitiva de tabla: ln|x − r|, potencia, ln y arctan")
    return frac


# ---------------------------------------------------------------------------
# reducción de Hermite
# ---------------------------------------------------------------------------
#
# Un denominador con factores repetidos no se descompone en fracciones parciales
# simples —no hay solución única— pero sí se separa en dos: una derivada de un
# cociente y una fracción con denominador libre de repeticiones.
#
# Con D = ∏Pᵢ^mᵢ se pone  D_s = ∏Pᵢ^(mᵢ−1)  y  D_r = ∏Pᵢ = D / D_s, y se
# buscan X (grado < deg D_s) e Y (grado < deg D_r) tales que
#
#     N/D = (X/D_s)′ + Y/D_r
#
# que, multiplicando por D·D_s, es el sistema lineal
#
#     N·D_s = X′·D − X·D_s′·D_r + Y·D_s²
#
# con deg X + deg Y = deg D incógnitas. Para 1/(x⁴+1)² sale lo de siempre:
# D_s = D_r = x⁴+1, y todo tiene un factor x⁴+1 que se puede quitar de una vez.


def _resuelve_hermite(filas, b):
    """Resuelve un sistema con más ecuaciones que incógnitas, sobre ℚ.

    Devuelve la solución solo si satisface *todas* las ecuaciones. Un sistema
    sobredeterminado que se resuelve por la vía corta puede no tener solución
    ninguna, y dar la que salga de las primeras filas sin comprobarla devuelve
    una respuesta que parece buena y no lo es. Por eso la vuelta comprueba.
    """
    n = len(filas[0]) if filas else 0
    m = len(filas)
    if n == 0 or m < n or len(b) != m:
        return None
    A = [list(fila) for fila in filas]
    c = list(b)
    for col in range(n):
        pivote = next((r for r in range(col, m) if A[r][col] != 0), None)
        if pivote is None:
            return None                    # sin pivote: el sistema no fija la incógnita
        A[col], A[pivote] = A[pivote], A[col]
        c[col], c[pivote] = c[pivote], c[col]
        inv = A[col][col]
        A[col] = [v / inv for v in A[col]]
        c[col] = c[col] / inv
        for r in range(m):
            if r == col or A[r][col] == 0:
                continue
            f = A[r][col]
            A[r] = [u - f * v for u, v in zip(A[r], A[col])]
            c[r] = c[r] - f * c[col]
    sol = [Fraction(0)] * n
    for col in range(n):
        sol[col] = c[col]
    # la vuelta: toda fila, no solo las n que se pivaron
    for r in range(m):
        if sum(A[r][k] * sol[k] for k in range(n)) != c[r]:
            return None
    return sol


def _hermite(N, D):
    """N/D = (X/D_s)′ + Y/D_r, o None si D no tiene factores repetidos.

    Devuelve (X, D_s, Y, D_r) con X, Y listas de coeficientes sobre ℚ. Si el
    sistema no tiene solución única devuelve None, y quien llama sigue por su
    camino: una reducción a medias dejaría el denominador sin resolver y la
    primitiva mal.
    """
    Ds = RZ._mcd(D, RZ._deriv(D))
    if len(Ds) <= 1:
        return None                        # D libre de repeticiones: nada que hacer
    Dr, resto = RZ._divmod(D, Ds)
    if any(resto):
        return None
    nDs, nDr, n = len(Ds) - 1, len(Dr) - 1, len(D) - 1
    if nDs + nDr != n:
        return None                        # la cuenta no cuadra; no se fuerza
    Ds2 = _mul(Ds, Ds)
    Ds_prima_por_Dr = _mul(RZ._deriv(Ds), Dr)
    # columnas: una por cada monomio de X, luego una por cada monomio de Y
    columnas = []
    for k in range(nDs):
        X = [Fraction(0)] * nDs
        X[k] = Fraction(1)
        columnas.append(_resta(_mul(RZ._deriv(X), D), _mul(X, Ds_prima_por_Dr)))
    for k in range(nDr):
        Y = [Fraction(0)] * nDr
        Y[k] = Fraction(1)
        columnas.append(_mul(Y, Ds2))
    b = _mul(N, Ds)
    ancho = max(len(col) for col in columnas)
    for col in columnas:
        col.extend([Fraction(0)] * (ancho - len(col)))
    b = b + [Fraction(0)] * (ancho - len(b))
    filas = [[columnas[c][k] for c in range(len(columnas))] for k in range(ancho)]
    sol = _resuelve_hermite(filas, b)
    if sol is None:
        return None
    return sol[:nDs], Ds, sol[nDs:], Dr


def _integra_repetido(poli, N, exponente: int, x: str, trace) -> expresiones_ast.Expr:
    """∫ N/poli^m con m ≥ 2, por la reducción de Hermite.

    La descomposición en fracciones parciales de este término sí es única —por eso
    se puede mostrar tal cual—, lo que no es único es su integración. Lo que hace
    Hermite es sacar la parte que es una derivada exacta: ∫N/poli^m = X/D_s +
    ∫Y/D_r, y lo que queda ya no tiene repeticiones.

    Si la reducción no sale, se devuelve None. Probar la tabla con j ≥ 2 a ciegas
    daría una respuesta que parece primitiva y no lo es.
    """
    reducto = _hermite(list(N), _pow(list(poli), exponente))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    dX = expresiones_ast.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    trace.regla("fracciones.hermite",
                f"∫ {mvexpr_presentacion.text(_poly_expr(list(N), x))}/"
                f"({mvexpr_presentacion.text(_poly_expr(list(poli), x))})^{exponente} = "
                f"{mvexpr_presentacion.text(dX) if dX is not None else '0'} + "
                f"∫ {mvexpr_presentacion.text(_poly_expr(Y, x))}/({mvexpr_presentacion.text(_poly_expr(Dr, x))})",
                why="un factor repetido no se integra con la tabla de fracciones "
                    "parciales: la parte derivable se separa como derivada de un "
                    "cociente y lo que queda ya no tiene repeticiones")
    resto = fracciones_simples(Y, Dr, x, trace)
    return resto.primitiva if dX is None else expresiones_ast.Add(dX, resto.primitiva)



def _integra(entera, terminos, x: str, trace=None) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab.trace import Trace as _Trace

    trace = trace if trace is not None else _Trace()
    X = expresiones_ast.Sym(x)
    total: expresiones_ast.Expr | None = None
    # polynomial part
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    if any(integral):
        total = _poly_expr(integral, x)
    for t in terminos:
        if t[0] == "raices":
            _, poli, j, *N = t
            if j == 1:
                term = _termino_raices(poli, N, x, trace)
            else:
                term = _integra_repetido(poli, N, j, x, trace)
                if term is None:
                    raise _no("el factor repetido " + mvexpr_presentacion.text(_poly_expr(list(poli), x)) +
                              " no se deja reducir por Hermite")
        elif t[0] == "cuartico":
            _, poli, j, *N = t
            if j == 1:
                term = _integra_cuartico_factor(poli, N, x, trace)
            else:
                term = _integra_repetido(poli, N, j, x, trace)
                if term is None:
                    raise _no("el factor repetido " + mvexpr_presentacion.text(_poly_expr(list(poli), x)) +
                              " no se deja reducir por Hermite")
        elif t[0] == "lineal":
            _, r, j, A = t
            base = _desplaza(X, r)
            if j == 1:
                term = expresiones_ast.Mul(_num(A), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (base,)),)))
            else:
                term = expresiones_ast.Div(_num(-A / (j - 1)), base if j == 2 else
                              expresiones_ast.Pow(base, expresiones_ast.Num(Fraction(j - 1))))
        else:
            _, (q0, q1), j, B, C = t
            if j != 1:
                if 4 * q0 - q1 * q1 > 0:
                    term = _integra_cuadratico_repetido(q0, q1, j, B, C, x, trace)
                else:
                    # raíces reales irracionales (x² − 2)²: la cadena con arctan no
                    # vale porque el denominador no es irreducible sobre ℝ, pero la
                    # reducción de Hermite sí — lo que sobra es una derivada exacta
                    term = _integra_repetido([q0, q1, Fraction(1)], [C, B], j, x, trace)
                    if term is None:
                        raise _no("la potencia " + str(j) + " de " +
                                  mvexpr_presentacion.text(_poly_expr([q0, q1, Fraction(1)], x)) +
                                  " no se deja reducir por Hermite")
            else:
                quad = _poly_expr([q0, q1, Fraction(1)], x)
                delta = 4 * q0 - q1 * q1
                k = C - B * q1 / 2
                r = _raiz_racional(abs(delta))
                if delta < 0:
                    # raíces reales irracionales (x² − 2): no es un cuadrático irreducible,
                    # (C − Bp/2)/√Δ′·ln|(2x + p − √Δ′)/(2x + p + √Δ′)|
                    parte_ln = expresiones_ast.Mul(_num(B / 2), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (quad,)),)))
                    rd = expresiones_ast.Root(2, expresiones_ast.Num(-delta))
                    dos_x_p = _desplaza(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X), -q1)
                    atan = expresiones_ast.Mul(expresiones_ast.Div(_num(k), rd), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (
                        expresiones_ast.Div(expresiones_ast.Sub(dos_x_p, rd), expresiones_ast.Add(dos_x_p, rd)),)),)))
                elif r is not None:
                    # Δ cuadrado perfecto: atan((2x + p)/r) escrito ya simplificado
                    parte_ln = expresiones_ast.Mul(_num(B / 2), expresiones_ast.Call("ln", (quad,)))
                    atan = expresiones_ast.Mul(_num(2 * k / r),
                                  expresiones_ast.Call("atan", (_poly_expr([q1 / r, 2 / r], x),)))
                else:
                    raiz = expresiones_ast.Root(2, expresiones_ast.Num(delta))
                    parte_ln = expresiones_ast.Mul(_num(B / 2), expresiones_ast.Call("ln", (quad,)))
                    atan = expresiones_ast.Mul(expresiones_ast.Mul(_num(2 * k), expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), raiz)),
                                  expresiones_ast.Call("atan", (expresiones_ast.Div(_desplaza(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X),
                                                                    -q1), raiz),)))
                term = expresiones_ast.Add(parte_ln, atan) if k != 0 else parte_ln
                if B == 0:
                    term = atan
        total = term if total is None else expresiones_ast.Add(total, term)
    return LM._limpio(total) if total is not None else expresiones_ast.Num(Fraction(0))


def _fracciones_extension_externa(entera, N, D, x: str, trace) -> "Fracciones":
    """El camino sobre ℚ(√d), envuelto en el mismo tipo que el de ℚ para que quien
    llama no tenga que saber por dónde se resolvió."""
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    base = _poly_expr(integral, x) if any(integral) else expresiones_ast.Num(Fraction(0))
    bloques, ext = _fracciones_extension(N, D, x, trace)
    primitiva = expresiones_ast.Add(base, ext) if any(integral) else ext
    frac = Fracciones(entera, [("ext", tuple(poli), tuple(num)) for poli, num in bloques],
                      primitiva)
    trace.regla("fracciones.primitiva", f"∫ = {mvexpr_presentacion.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada fracción tiene primitiva de tabla, con los coeficientes "
                    "algebraicos 그대로 sobre la torre")
    return frac
