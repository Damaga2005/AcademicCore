# SPDX-License-Identifier: MIT
"""Se dan unos datos de un tema y se halla lo que se pueda con sus fórmulas, despejando en cada una.

El camino es el de hacerlo a mano: mientras haya una fórmula a la que solo le falte una letra, se despeja. Si al despejar salen dos
valores posibles se siguen los dos. Al final los valores se ponen en **todas** las fórmulas que tienen ya sus letras, no solo en las
usadas; si alguna no se cumple, no hay resultado. Si sobra un dato y no casa con los demás, se dice cuál es la fórmula que falla.
"""

from __future__ import annotations

import ast
import math
import re
from functools import lru_cache
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.contraste import contraste
from academic_core.domain.circuits.physics.contrato import error, num
from academic_core.domain.circuits.physics.formulas_expresiones import expresiones
from academic_core.domain.circuits.physics.formulas_por_tema import CONSTANTES, ESCALA, TIEMPOS, Letra, Tema, signo, temas

_CASA, _EXACTO = 2e-3, 1e-9
_MAX_RAMAS = 4


def _admite(v: Letra, x: float) -> bool:
    if not math.isfinite(x):
        return False
    if v.signo == "+":
        return x > 0
    if v.signo == "0":
        return x >= 0
    if v.signo == "1":
        return 0 <= x <= 1
    if v.signo == ">":
        return x >= 1
    if v.signo == "<":
        return 0 < x < math.pi / 2
    if v.signo == "n":
        return 0 <= x <= math.pi / 2
    return 0 <= x <= math.pi + 1e-12 if v.signo == "o" else True


_DICE = {"+": "tiene que ser mayor que cero", "0": "no puede ser negativo", "1": "tiene que estar entre 0 y 1", ">": "tiene que ser 1 o más", "<": "tiene que estar entre 0° y 90°", "n": "tiene que estar entre 0° y 90°", "o": "tiene que estar entre 0° y 180°"}


@lru_cache(maxsize=None)
def _simbolos(ident: str) -> tuple[dict[str, Any], tuple[Any, ...]]:
    """Las letras del tema y sus fórmulas, para despejar."""
    import sympy as sp

    supuesto = {"+": {"positive": True}, "<": {"positive": True}, "0": {"nonnegative": True}, "1": {"nonnegative": True}, "n": {"nonnegative": True}, "o": {"nonnegative": True}, ">": {"positive": True}, "-": {"real": True}}
    tema = temas()[ident]
    letras = {v.letra: sp.Symbol(v.letra, **supuesto[v.signo]) for v in tema.letras}
    letras |= {k: sp.Symbol(k, positive=True) for k in CONSTANTES if k not in letras}
    lados = [f.split(" = ") for f in tema.formulas]
    return letras, tuple(sp.Eq(sp.sympify(a, locals=letras), sp.sympify(b, locals=letras), evaluate=False) for a, b in lados)


@lru_cache(maxsize=None)
def _de(ident: str, cual: int) -> frozenset[str]:
    letras, ecuaciones = _simbolos(ident)
    propias = {v.letra for v in temas()[ident].letras}
    return frozenset(str(s) for s in ecuaciones[cual].free_symbols) & propias


@lru_cache(maxsize=None)
def _despejada(ident: str, cual: int, letra: str) -> tuple[tuple[Any, Any], ...]:
    """Las formas de esa letra en la fórmula: (expresión, función que la calcula)."""
    import sympy as sp

    letras, ecuaciones = _simbolos(ident)
    orden = sorted(letras)
    salen = sp.solve(ecuaciones[cual], letras[letra])
    return tuple((s, sp.lambdify([letras[k] for k in orden], s, "math")) for s in salen)


def _numero(letra: str, valores: dict[str, float]) -> float:
    """El valor de una letra o de una constante; las que se van a despejar no se miran y valen cero."""
    return valores[letra] if letra in valores else CONSTANTES[letra][0] if letra in CONSTANTES else 0.0


def _calcula(ident: str, funcion: Any, valores: dict[str, float]) -> float | None:
    letras, _e = _simbolos(ident)
    try:
        x = funcion(*(_numero(k, valores) for k in sorted(letras)))
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    if isinstance(x, complex):
        return None
    return None if _es_infinito(ident, funcion, valores, float(x)) else float(x)


def _es_cero(ident: str, paso: tuple[int, str, Any], valores: dict[str, float]) -> bool:
    """Un número minúsculo que cambia del todo al mover un dato en la última cifra es un cero que el redondeo no ha dejado ver: sen(4π) da −5·10⁻¹⁶."""
    i, letra, expr = paso
    x = valores[letra]
    funcion = next((f for e, f in _despejada(ident, i, letra) if e == expr), None)
    if not x or funcion is None or abs(x) >= 1e-9 * max(abs(v) for v in valores.values()):
        return False
    letras, _e = _simbolos(ident)
    for k, v in valores.items():
        try:
            y = funcion(*(_numero(n, {**valores, k: v * (1 + 1e-13)}) for n in sorted(letras)))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        if not isinstance(y, complex) and abs(y - x) > 0.5 * abs(x):
            return True
    return False


def _es_infinito(ident: str, funcion: Any, valores: dict[str, float], x: float) -> bool:
    """Un número enorme que cambia del todo al mover un dato en la última cifra es un «dividido entre cero» que el redondeo ha tapado."""
    if abs(x) <= 1e9 * max((abs(v) for v in valores.values()), default=0.0):
        return False
    letras, _e = _simbolos(ident)
    for k, v in valores.items():
        try:
            y = funcion(*(_numero(n, {**valores, k: v * (1 + 1e-13)}) for n in sorted(letras)))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return True
        if isinstance(y, complex) or abs(y - x) > 0.05 * abs(x):
            return True
    return False


@lru_cache(maxsize=None)
def _lados(ident: str, cual: int) -> tuple[Any, tuple[Any, ...]]:
    """Función que da los sumandos de la fórmula con todo a un lado, para medir el error frente al mayor de ellos."""
    import sympy as sp

    letras, ecuaciones = _simbolos(ident)
    orden = [letras[k] for k in sorted(letras)]
    ec = ecuaciones[cual]
    sumandos = [*sp.Add.make_args(sp.expand(ec.lhs)), *(-t for t in sp.Add.make_args(sp.expand(ec.rhs)))]
    return sp.lambdify(orden, sumandos, "math"), tuple(sumandos)


def _error_de(ident: str, cual: int, valores: dict[str, float]) -> float:
    letras, _e = _simbolos(ident)
    try:
        partes = _lados(ident, cual)[0](*(_numero(k, valores) for k in sorted(letras)))
        mayor = max(abs(p) for p in partes)
        return 0.0 if not mayor else abs(math.fsum(partes)) / mayor
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return math.inf


def _dos_lados(ident: str, cual: int, valores: dict[str, float]) -> tuple[float, float, float]:
    """Lo que suma la parte positiva de la fórmula y lo que suma la negativa, con todo a un lado: tienen que ser iguales."""
    letras, _e = _simbolos(ident)
    partes = _lados(ident, cual)[0](*(_numero(k, valores) for k in sorted(letras)))
    return math.fsum(p for p in partes if p > 0), -math.fsum(p for p in partes if p < 0), max(abs(p) for p in partes)


def _cifra(x: float) -> str:
    base, _, exp = f"{x:.6g}".partition("e")
    texto = base.replace(".", "{,}")
    return texto if not exp else f"10^{{{int(exp)}}}" if base == "1" else rf"{texto}\cdot 10^{{{int(exp)}}}"


def _nombres(ident: str, valores: dict[str, float] | None) -> dict[str, str]:
    """Cada letra como se escribe, o su valor si se conoce."""
    suyas = {v.letra: v.latex for v in temas()[ident].letras}
    nombres = {k: tex for k, (_x, tex, _n) in CONSTANTES.items()} | suyas
    if valores is not None:
        nombres |= {k: _cifra(x) for k, (x, _t, _n) in CONSTANTES.items() if k not in suyas} | {k: _cifra(x) for k, x in valores.items()}
        nombres |= {v.letra: _cifra(valores[v.letra] / ESCALA["°"]) + r"^{\circ}" for v in temas()[ident].letras if v.unidad == "°" and v.letra in valores}
    return nombres


def _envuelta(texto: str) -> str:
    return rf"\left({texto}\right)"


def _tex(ident: str, expr: Any, valores: dict[str, float] | None = None) -> str:
    """Una expresión ya despejada."""
    import sympy as sp

    nombres = {k: _envuelta(t) if valores is not None and (t[0] == "-" or "10^" in t) else t for k, t in _nombres(ident, valores).items()}
    junta = sp.powsimp(expr, combine="base", force=True)
    texto = sp.latex(junta, symbol_names={x: nombres[str(x)] for x in junta.free_symbols}, mul_symbol="dot", inv_trig_style="full", ln_notation=True)
    return re.sub(r"\{\\left\(([^(){}]*(?:\{[^{}]*\}[^(){}]*)*)\\right\)\}", r"{\1}", texto)


_FUNCION = {"sin": r"\sin", "cos": r"\cos", "tan": r"\tan", "exp": r"\exp", "log": r"\ln"}


def _tex_formula(ident: str, texto: str, valores: dict[str, float] | None = None) -> str:
    """La fórmula tal como está escrita en el tema, sin reordenarla; con ``valores``, con los números puestos."""
    nombres = _nombres(ident, valores)
    por = r" \cdot " if valores is not None else r"\,"

    def ver(n: ast.AST, dentro: int = 0) -> str:                # dentro: 0 suelta, 1 sumando, 2 factor, 3 base de una potencia
        if isinstance(n, ast.Constant):
            return str(n.value)
        if isinstance(n, ast.Name):
            t = r"\pi" if n.id == "pi" else nombres[n.id]
            return _envuelta(t) if t[0] == "-" and dentro or dentro == 3 and "10^" in t else t
        if isinstance(n, ast.UnaryOp):
            t = "-" + ver(n.operand, 2)
            return _envuelta(t) if dentro else t
        if isinstance(n, ast.Call):
            if n.func.id == "sqrt":
                return rf"\sqrt{{{ver(n.args[0])}}}"
            if len(n.args) == 2:
                return rf"\log_{{{ver(n.args[1])}}}" + _envuelta(ver(n.args[0]))
            return _FUNCION[n.func.id] + _envuelta(ver(n.args[0]))
        a, b = n.left, n.right
        if isinstance(n.op, ast.Pow):
            if isinstance(a, ast.Call) and a.func.id in _FUNCION:
                return rf"{_FUNCION[a.func.id]}^{{{ver(b)}}}{_envuelta(ver(a.args[0]))}"
            return rf"{ver(a, 3)}^{{{ver(b)}}}"
        if isinstance(n.op, ast.Div):
            t = rf"\frac{{{ver(a)}}}{{{ver(b)}}}"
            return _envuelta(t) if dentro == 3 else t
        if isinstance(n.op, ast.Mult):
            t = ver(a, 0 if isinstance(a, ast.UnaryOp) else 2) + (r" \cdot " if isinstance(b, ast.Constant) else por) + ver(b, 2)
            return _envuelta(t) if dentro == 3 else t
        t = ver(a) + (" + " if isinstance(n.op, ast.Add) else " - ") + ver(b, 1 if isinstance(n.op, ast.Add) else 2)
        return _envuelta(t) if dentro > 1 else t
    return " = ".join(ver(ast.parse(lado, mode="eval").body) for lado in texto.split(" = "))


def _con_numeros(ident: str, cual: int, letra: str, valores: dict[str, float]) -> list[tuple[Any, float | None]]:
    """Cuando la expresión general dividiría entre cero (a = 0 en s = v₀t + at²/2), se despeja con los números ya puestos."""
    import sympy as sp

    letras, ecuaciones = _simbolos(ident)
    todos = {letras[k]: sp.nsimplify(_numero(k, valores), rational=True) for k in letras if k != letra and (k in valores or k in CONSTANTES)}
    ec = ecuaciones[cual].subs(todos)
    if ec in (sp.true, sp.false):
        return []
    try:
        salen = sp.solve(ec, letras[letra])
    except NotImplementedError:
        return []
    return [(s, float(s)) for s in salen if s.is_number and s.is_real]


def _siempre(ident: str, cual: int, letra: str, valores: dict[str, float]) -> bool:
    """¿Se cumple la fórmula valga lo que valga esa letra?"""
    return all(_error_de(ident, cual, {**valores, letra: x}) <= _EXACTO for x in (0.31, 0.77, 1.3))


def _seguir(tema: Tema, valores: dict[str, float], pasos: tuple, holgura: float, choques: list) -> list[tuple[dict[str, float], tuple]]:
    """Todas las maneras de acabar desde aquí; las que incumplen alguna fórmula se descartan."""
    por_letra = {v.letra: v for v in tema.letras}
    for i in range(len(tema.formulas)):
        faltan = _de(tema.ident, i) - valores.keys()
        if not faltan and _error_de(tema.ident, i, valores) > holgura:
            choques.append((len(pasos), f"no se cumple {_dicha(tema, i)}"))
            return []
        if len(faltan) != 1:
            continue
        letra = next(iter(faltan))
        salen: list[tuple[float, Any]] = []
        fuera: list = []
        formas = [(expr, _calcula(tema.ident, funcion, valores)) for expr, funcion in _despejada(tema.ident, i, letra)]
        if all(x is None for _e, x in formas):
            formas = _con_numeros(tema.ident, i, letra, valores)
        for expr, x in formas:
            if x is not None and x < 0 and por_letra[letra].signo == "0" and _error_de(tema.ident, i, {**valores, letra: 0.0}) <= _EXACTO:
                x = 0.0
            if x is not None and not _admite(por_letra[letra], x):
                v = por_letra[letra]
                fuera.append((len(pasos), f"al usar {_dicha(tema, i)}, {_en_minuscula(v.nombre)} saldría {_legible(_con_unidad(x, v))} {v.unidad}".rstrip() + f" y {_DICE[v.signo]}"))
            elif x is not None and not any(math.isclose(x, y, rel_tol=1e-9) for y, _e in salen):
                salen.append((x, expr))
        if not salen:                                       # si otra forma sí vale, la que no vale no explica nada
            choques += fuera
        out = []
        for x, expr in sorted(salen, key=lambda p: p[0])[:_MAX_RAMAS]:
            out += _seguir(tema, {**valores, letra: x}, (*pasos, (i, letra, expr)), holgura, choques)
        if salen or not _siempre(tema.ident, i, letra, valores):
            if not salen:
                clave = por_letra[letra].clave
                lejos = ("la imagen se forma en el infinito, porque el objeto está justo en el foco y los rayos salen paralelos: " if clave.startswith("distancia_imagen")
                         else "el rayo no sale por la segunda cara, se refleja entero hacia dentro (reflexión total): " if clave == "angulo_salida_deg" else "")
                choques.append((len(pasos), f"{lejos}ningún valor de {_en_minuscula(por_letra[letra].nombre)} cumple {_dicha(tema, i)}"))
            return out[:_MAX_RAMAS]
        # con estos datos esa fórmula se cumple valga lo que valga la letra: puede que otra sí la dé
    por_sistema = _resolver_sistema_nxn(tema, valores, pasos, holgura, choques)
    if por_sistema is not None:
        return por_sistema
    return [(valores, pasos)]


def _resolver_lineal_pequeno(J: list[list[float]], rhs: list[float]) -> list[float] | None:
    """Resuelve J·dx = rhs para n = 2 o n = 3 con pivoteo parcial; devuelve None si es singular."""
    n = len(rhs)
    A = [row[:] + [rhs[i]] for i, row in enumerate(J)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < 1e-14:
            return None
        if piv != col:
            A[col], A[piv] = A[piv], A[col]
        d = A[col][col]
        for j in range(col, n + 1):
            A[col][j] /= d
        for r in range(n):
            if r != col and A[r][col]:
                f = A[r][col]
                for j in range(col, n + 1):
                    A[r][j] -= f * A[col][j]
    out = [A[i][n] for i in range(n)]
    return out if all(math.isfinite(x) for x in out) else None


def _semillas_variable(v: Letra, ejemplo_val: float | None) -> list[float]:
    """Semillas deterministas dentro del dominio declarado de la variable."""
    base: list[float] = []
    if ejemplo_val is not None and _admite(v, ejemplo_val):
        base.append(ejemplo_val)
    if v.signo in ("<", "n"):
        base += [0.35, 0.78, 1.2]
    elif v.signo == "o":
        base += [0.5, 1.57, 2.5]
    elif v.signo == "1":
        base += [0.25, 0.5, 0.8]
    elif v.signo == ">":
        base += [1.3, 2.0, 5.0]
    elif v.signo in ("+", "0"):
        base += [1.0, 10.0, 0.1, 100.0]
    else:
        base += [1.0, -1.0, 10.0, 0.1]
    dedup: list[float] = []
    for x in base:
        if _admite(v, x) and not any(math.isclose(x, y, rel_tol=1e-3, abs_tol=1e-6) for y in dedup):
            dedup.append(x)
    return dedup[:4]


def _limites_dominio(v: Letra) -> tuple[float, float]:
    """Límites (lb, ub) del dominio físico de una letra para optimización acotada."""
    if v.signo == "+":
        return 1e-12, 1e18
    if v.signo == "0":
        return 0.0, 1e18
    if v.signo == "1":
        return 0.0, 1.0
    if v.signo == ">":
        return 1.0, 1e18
    if v.signo == "<":
        return 1e-9, math.pi / 2 - 1e-9
    if v.signo == "n":
        return 0.0, math.pi / 2
    if v.signo == "o":
        return 0.0, math.pi
    return -1e18, 1e18


def _newton_sistema(tema: Tema, idxs: tuple[int, ...], incog: tuple[str, ...], valores: dict[str, float], ecs: list[Any], syms: list[Any], holgura: float) -> list[tuple[float, ...]]:
    """Newton-Raphson amortiguado multi-start + respaldo acotado least_squares (TRF) para sistemas N×N (fail-closed)."""
    import sympy as sp

    n = len(incog)
    por_letra = {v.letra: v for v in tema.letras}
    residuos = [ec.lhs - ec.rhs for ec in ecs]
    jac = [[sp.diff(r, s) for s in syms] for r in residuos]
    try:
        f_fn = sp.lambdify(syms, residuos, "math")
        j_fn = sp.lambdify(syms, jac, "math")
    except Exception:  # noqa: BLE001
        return []

    def eval_f(x: list[float]) -> list[float] | None:
        try:
            vals = [float(v) for v in f_fn(*x)]
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        return vals if all(math.isfinite(v) for v in vals) else None

    def eval_j(x: list[float]) -> list[list[float]] | None:
        try:
            mat = [[float(c) for c in row] for row in j_fn(*x)]
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        return mat if all(math.isfinite(c) for row in mat for c in row) else None

    por_clave_inv = {v.clave: v.letra for v in tema.letras}
    ejemplo_por_letra = {por_clave_inv[k]: val * _escala(por_letra[por_clave_inv[k]]) for k, val in tema.ejemplo.items() if k in por_clave_inv}
    listas = [_semillas_variable(por_letra[u], ejemplo_por_letra.get(u)) for u in incog]
    # Semillas deterministas acotadas para 2 <= n <= 6
    semillas: list[tuple[float, ...]] = []
    if n == 2:
        for a in listas[0]:
            for b in listas[1]:
                semillas.append((a, b))
    elif n == 3:
        for a in listas[0][:2]:
            for b in listas[1][:2]:
                for c in listas[2][:2]:
                    semillas.append((a, b, c))
    else:
        base0 = tuple(lst[0] for lst in listas)
        semillas.append(base0)
        for esc in (0.5, 2.0, 0.2, 5.0):
            cand = tuple(
                min(max(base0[k] * esc, _limites_dominio(por_letra[incog[k]])[0]), _limites_dominio(por_letra[incog[k]])[1])
                for k in range(n)
            )
            semillas.append(cand)
        for alt_idx in range(1, min(3, max(len(lst) for lst in listas))):
            semillas.append(tuple(lst[min(alt_idx, len(lst) - 1)] for lst in listas))

    encontradas: list[tuple[float, ...]] = []

    def _jacobiano_pleno(jx: list[list[float]]) -> bool:
        """Comprueba que el Jacobiano tiene rango completo (descarta sistemas subdeterminados/dependientes)."""
        mat: list[list[float]] = []
        for fila in jx:
            esc = max(abs(v) for v in fila)
            if not math.isfinite(esc) or esc == 0.0:
                return False
            mat.append([v / esc for v in fila])
        for col in range(n):
            piv = max(range(col, n), key=lambda r: abs(mat[r][col]))
            if abs(mat[piv][col]) < 1e-9:
                return False
            if piv != col:
                mat[col], mat[piv] = mat[piv], mat[col]
            pv = mat[col][col]
            for r in range(col + 1, n):
                fac = mat[r][col] / pv
                for c in range(col + 1, n):
                    mat[r][c] -= fac * mat[col][c]
        return True

    def _registrar(cand: list[float]) -> bool:
        if not all(_admite(por_letra[incog[k]], cand[k]) for k in range(n)):
            return False
        jx = eval_j(cand)
        if jx is None or not _jacobiano_pleno(jx):
            return False
        prueba = {**valores, **{incog[k]: cand[k] for k in range(n)}}
        if all(_error_de(tema.ident, idx, prueba) <= holgura for idx in idxs):
            tup = tuple(cand)
            if not any(all(math.isclose(tup[k], prev[k], rel_tol=1e-7, abs_tol=1e-10) for k in range(n)) for prev in encontradas):
                encontradas.append(tup)
            return True
        return False

    # Descarte rápido de sistemas algebraicamente dependientes (Jacobiano singular genéricamente)
    if semillas:
        s0 = list(semillas[0])
        s1 = [c * 1.37 + 0.23 if c >= 0 else c * 1.37 - 0.23 for c in s0]
        j0, j1 = eval_j(s0), eval_j(s1)
        if (j0 is not None and not _jacobiano_pleno(j0)) and (j1 is not None and not _jacobiano_pleno(j1)):
            return []

    for x0 in semillas:
        x = list(x0)
        fx = eval_f(x)
        if fx is None:
            continue
        norma = math.sqrt(sum(v * v for v in fx))
        for _ in range(50):
            if norma < 1e-13:
                break
            jx = eval_j(x)
            if jx is None:
                break
            dx = _resolver_lineal_pequeno(jx, [-v for v in fx])
            if dx is None:
                break
            paso = 1.0
            mejoro = False
            for _bt in range(12):
                cand = [x[k] + paso * dx[k] for k in range(n)]
                fc = eval_f(cand)
                if fc is not None:
                    nc = math.sqrt(sum(v * v for v in fc))
                    if nc < norma * (1.0 - 1e-4) or nc < 1e-13:
                        x, fx, norma = cand, fc, nc
                        mejoro = True
                        break
                paso *= 0.5
            if not mejoro:
                break
        _registrar(x)
        if len(encontradas) >= _MAX_RAMAS:
            return encontradas

    # Respaldo con Trust-Region Reflective (least_squares acotado al dominio físico) si Newton no convergió
    if not encontradas:
        try:
            from scipy.optimize import least_squares
        except Exception:  # noqa: BLE001
            least_squares = None
        if least_squares is not None:
            lbs = [_limites_dominio(por_letra[u])[0] for u in incog]
            ubs = [_limites_dominio(por_letra[u])[1] for u in incog]

            def res_vec(xv):
                vals = eval_f([float(c) for c in xv])
                return vals if vals is not None else [1e12] * n

            # Semillas con escalado automático por Jacobiano (maneja órdenes de magnitud muy dispares)
            trf_seeds = list(semillas[:4])
            # Añadir semillas log-espaciadas para variables positivas/no negativas si las escalas son dispares
            for exp_val in (-6, -2, 2, 6):
                scale = 10.0 ** exp_val
                cand_log = [
                    min(max(scale if por_letra[incog[k]].signo in ("+", "0") else semillas[0][k], lbs[k]), ubs[k])
                    for k in range(n)
                ]
                trf_seeds.append(tuple(cand_log))
            for x0 in trf_seeds:
                x_clamped = [min(max(x0[k], lbs[k]), ubs[k]) for k in range(n)]
                try:
                    sol = least_squares(res_vec, x_clamped, bounds=(lbs, ubs), method="trf", x_scale="jac", ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=400)
                except Exception:  # noqa: BLE001
                    continue
                if sol.success or sol.cost < 1e-18:
                    _registrar([float(c) for c in sol.x])
                    if len(encontradas) >= _MAX_RAMAS:
                        break
    return encontradas


def _resolver_sistema_nxn(tema: Tema, valores: dict[str, float], pasos: tuple, holgura: float, choques: list) -> list[tuple[dict[str, float], tuple]] | None:
    """Resuelve sistemas acoplados N×N de cualquier tamaño (2×2, 3×3 y componentes conexos N×N arbitrarios)
    mediante resolución algebraica exacta (n<=3) o Newton-Raphson + TRF acotado (fail-closed)."""
    from itertools import combinations
    import sympy as sp

    por_letra = {v.letra: v for v in tema.letras}
    faltantes = {i: frozenset(_de(tema.ident, i) - valores.keys()) for i in range(len(tema.formulas))}

    grupos: list[tuple[tuple[int, ...], tuple[str, ...]]] = []
    vistos_grupos: set[tuple[int, ...]] = set()
    # 1) Subsistemas compactos 2×2 y 3×3 (destraban primero la parte más pequeña)
    for tam in (2, 3, 4):
        candidatas = [i for i, f in faltantes.items() if 2 <= len(f) <= tam]
        if len(candidatas) < tam:
            continue
        anadidos = 0
        for comb in combinations(candidatas, tam):
            union: frozenset[str] = frozenset().union(*(faltantes[i] for i in comb))
            if len(union) == tam and comb not in vistos_grupos:
                vistos_grupos.add(comb)
                grupos.append((comb, tuple(sorted(union))))
                anadidos += 1
                if anadidos >= 40:
                    break

    # 2) Componentes conexos arbitrarios N×N (sin límite superior fijo en N)
    pendientes = {i for i, f in faltantes.items() if len(f) >= 2}
    visitados: set[int] = set()
    for inicio in sorted(pendientes):
        if inicio in visitados:
            continue
        comp_ecs: list[int] = []
        comp_vars: set[str] = set()
        cola = [inicio]
        visitados.add(inicio)
        while cola:
            ec_i = cola.pop()
            comp_ecs.append(ec_i)
            comp_vars |= faltantes[ec_i]
            for otro in pendientes:
                if otro not in visitados and (faltantes[otro] & comp_vars):
                    visitados.add(otro)
                    cola.append(otro)
        comp_ecs.sort()
        n_vars = len(comp_vars)
        if n_vars >= 2 and len(comp_ecs) >= n_vars:
            # Si sobran ecuaciones redundantes, tomamos un subconjunto mínimo de n_vars que cubra todas las incógnitas
            sel = tuple(comp_ecs[:n_vars])
            if len(frozenset().union(*(faltantes[i] for i in sel))) == n_vars and sel not in vistos_grupos:
                vistos_grupos.add(sel)
                grupos.append((sel, tuple(sorted(comp_vars))))
    if not grupos:
        return None

    letras, ecuaciones = _simbolos(tema.ident)
    conocidas = {letras[k]: sp.nsimplify(_numero(k, valores), rational=True) for k in letras if k in valores or k in CONSTANTES}
    trascendentes = (sp.sin, sp.cos, sp.tan, sp.exp, sp.log)

    for idxs, incog in grupos:
        n = len(incog)
        syms = [letras[u] for u in incog]
        ecs = [ecuaciones[idx].subs(conocidas) for idx in idxs]
        if any(ec in (sp.true, sp.false) for ec in ecs):
            continue
        es_trascendente = any(ec.has(fn) for ec in ecs for fn in trascendentes)
        salen: list[tuple[tuple[float, ...], tuple[Any, ...]]] = []

        subdeterminado = False
        if not es_trascendente and n <= 3:
            try:
                brutas = sp.solve(ecs, syms, dict=True)
            except (NotImplementedError, ValueError, TypeError):
                brutas = []
            if brutas and all(len(sol) < n for sol in brutas):
                subdeterminado = True
            for sol in brutas:
                if not all(s in sol for s in syms):
                    continue
                try:
                    coords_c = [complex(sol[s].evalf()) for s in syms]
                except (TypeError, ValueError):
                    continue
                if any(abs(c.imag) > 1e-11 for c in coords_c):
                    continue
                coords = tuple(float(c.real) for c in coords_c)
                if not all(_admite(por_letra[incog[k]], coords[k]) for k in range(n)):
                    continue
                prueba = {**valores, **{incog[k]: coords[k] for k in range(n)}}
                if any(_error_de(tema.ident, idx, prueba) > holgura for idx in idxs):
                    continue
                if not any(all(math.isclose(coords[k], prev[k], rel_tol=1e-9, abs_tol=1e-12) for k in range(n)) for prev, _e in salen):
                    salen.append((coords, tuple(sol[s] for s in syms)))

        if not salen and not subdeterminado:
            for coords in _newton_sistema(tema, idxs, incog, valores, ecs, syms, holgura):
                salen.append((coords, tuple(sp.Float(c) for c in coords)))

        if not salen:
            continue
        out: list[tuple[dict[str, float], tuple]] = []
        for coords, exprs in sorted(salen, key=lambda p: p[0])[:_MAX_RAMAS]:
            nuevos = {**valores, **{incog[k]: coords[k] for k in range(n)}}
            nuevos_pasos = (*pasos, *((idxs[k], incog[k], exprs[k]) for k in range(n)))
            out += _seguir(tema, nuevos, nuevos_pasos, holgura, choques)
        if out:
            return out[:_MAX_RAMAS]
    return None


def _en_minuscula(nombre: str) -> str:
    return nombre[:1].lower() + nombre[1:]


def _legible(x: float) -> str:
    return f"{x:.4g}".replace(".", ",").replace("-", "−") if 1e-3 <= abs(x) < 1e5 or not x else f"{x:.3e}"


def _dicha(tema: Tema, cual: int) -> str:
    """La fórmula en una línea, con las letras como se leen."""
    letras = {"sin": "sen", "sqrt": "√"} | {v.letra: signo(v) for v in tema.letras} | {k: t for k, t in (("hp", "h"), ("qe", "e"), ("Rg", "R"), ("mu0", "μ₀"), ("eps0", "ε₀"), ("I0", "I₀"), ("NA", "Nₐ"), ("me", "mₑ"), ("pi", "π"))}
    texto = re.sub(r"[A-Za-z]\w*", lambda m: letras[m[0]] if m[0] in letras else m[0], tema.formulas[cual])
    return texto.replace("**2", "²").replace("**3", "³").replace("*", "·")


def _escala(v: Letra) -> float:
    return ESCALA[v.unidad] if v.unidad in ESCALA else 1.0


def _con_unidad(x: float, v: Letra) -> float:
    return x / _escala(v)


def despejar_formulas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Halla lo que falta de un tema a partir de lo que se sabe. ``None`` o la clave ausente es «no lo sé»."""
    ident = str(entrada["tema"])
    if ident not in temas():
        raise error("BAD_INPUT", f"tema «{ident}» desconocido")
    tema = temas()[ident]
    por_clave = {v.clave: v for v in tema.letras}
    if raras := [k for k in entrada if k not in por_clave and k not in ("tema", "pide")]:
        raise error("BAD_INPUT", f"«{raras[0]}» no es un dato de «{tema.titulo}»")
    piden = [k for k in str(entrada.get("pide") or "").split(",") if k]      # lo que se pregunta, en orden: va delante en la respuesta
    if ajenas := [k for k in piden if k not in por_clave]:
        raise error("BAD_INPUT", f"«{ajenas[0]}» no es algo que se pueda hallar en «{tema.titulo}»")
    dados: dict[str, float] = {}
    for clave, v in por_clave.items():
        if entrada.get(clave) is None:
            continue
        x = num(entrada, clave) * _escala(v)
        if not _admite(v, x):
            raise error("BAD_INPUT", f"{v.nombre} {_DICE[v.signo]}")
        dados[v.letra] = x
    sobran = False
    for i in range(len(tema.formulas)):
        if _de(ident, i) <= dados.keys():
            sobran = True
            if _error_de(ident, i, dados) > _CASA:
                raise error("BAD_INPUT", f"los datos no casan entre sí: no se cumple {_dicha(tema, i)}. Deja en blanco el que quieras hallar")
    choques: list[tuple[int, str]] = []
    acaban = _seguir(tema, dados, (), _CASA if sobran else _EXACTO, choques)
    if not acaban and not sobran:                           # dos datos que dicen lo mismo, redondeados: casan aunque no hasta la última cifra
        acaban = _seguir(tema, dados, (), _CASA, [])
    if not acaban:
        porque = min(choques, key=lambda c: c[0])[1] if choques else "no casan entre sí"
        raise error("DOMAIN", f"con esos datos no hay solución: {porque}{_sin_cual(tema, dados)}" + (f". Aquí se supone: {tema.supone}" if tema.supone else ""))
    valores, pasos = acaban[0]
    if not pasos:
        raise error("MISSING_INPUT", "con esos datos no se puede hallar nada" if len(dados) < len(por_clave) else "están todos los datos: deja en blanco lo que quieras hallar")
    for pide in piden:
        if all(por_clave[pide].letra not in v for v, _p in acaban):
            raise error("MISSING_INPUT", f"con esos datos no se puede hallar {_en_minuscula(por_clave[pide].nombre)}: falta alguno")

    por_letra = {v.letra: v for v in tema.letras}
    halladas = [letra for _i, letra, _e in pasos]
    delante = [por_clave[k].letra for k in piden]
    halladas.sort(key=lambda x: delante.index(x) if x in delante else len(delante))
    salida: dict[str, Any] = {}
    unidades: dict[str, str] = {}
    for letra in halladas:
        v = por_letra[letra]
        vistos: list[float] = []
        for resultado, suyos in acaban:
            if letra in resultado and not any(math.isclose(resultado[letra], y, rel_tol=1e-9) for y in vistos):
                vistos.append(0.0 if any(p[1] == letra and _es_cero(ident, p, resultado) for p in suyos) else resultado[letra])
        for n, x in enumerate(vistos):
            clave = v.clave + (f"_{n + 1}a" if n else "")
            salida[clave], unidades[clave] = _con_unidad(x, v), v.unidad
            if v.unidad == "s" and (largo := next((t for t in TIEMPOS if x >= t[0]), None)):
                salida[f"{clave}_{largo[1]}"], unidades[f"{clave}_{largo[1]}"] = x / largo[3], largo[2]
    if ident != "sonidos_iguales" or "N" not in dados:       # si ya se dice cuántas son, no hay que contarlas
        extra = expresiones(ident, valores)
        unidades |= {clave: unidad for clave, (unidad, _x) in extra.items()}
        pedido = {k: x for k, x in salida.items() if any(k.startswith(p) for p in piden)}
        salida = pedido | {clave: x for clave, (_u, x) in extra.items()} | salida
    peor = 0.0
    cuentas = []
    for resultado, _p in acaban:
        for i in range(len(tema.formulas)):
            if _de(ident, i) <= resultado.keys():
                cuentas.append(_dos_lados(ident, i, resultado))
                peor = max(peor, _error_de(ident, i, resultado))
    for n, (resultado, suyos) in enumerate(acaban):
        for i, letra, expr in suyos:
            if n and (i, letra, expr) in acaban[0][1] and math.isclose(resultado[letra], valores[letra], rel_tol=1e-9):
                continue
            v = por_letra[letra]
            formula = tema.formulas[i]
            antes = {k: x for k, x in resultado.items() if k != letra}
            fin = rf"{_cifra(0.0 if _es_cero(ident, (i, letra, expr), resultado) else _con_unidad(resultado[letra], v))}" + (r"^\circ" if v.unidad == "°" else r"\ ^{\circ}\mathrm{C}" if v.unidad == "°C" else rf"\ \mathrm{{{_unidad_tex(v.unidad)}}}" if v.unidad else "")
            izquierda, derecha = formula.split(" = ")
            sola = izquierda == letra
            es_sistema = getattr(expr, "is_number", False) and not sola
            if sola:
                lineas = [_tex_formula(ident, formula), f"{v.latex} = {_tex_formula(ident, derecha, antes)} = {fin}"]
            elif es_sistema:
                lineas = [_tex_formula(ident, formula), f"{v.latex} = {fin}"]
            else:
                lineas = [_tex_formula(ident, formula), f"{v.latex} = {_tex(ident, expr)}", f"{v.latex} = {_tex(ident, expr, antes)} = {fin}"]
            traza.add(kind="metodo", rule=f"despeje.{ident}", label=v.nombre + (" (otra solución)" if n else ""), before="", after="",
                      latex=r"\begin{gathered}" + r" \\ ".join(lineas) + r"\end{gathered}",
                      why="Se sustituyen los datos" if sola else ("Se resuelve el sistema acoplado de ecuaciones" if es_sistema else "En esa fórmula solo falta ese dato: se despeja"))
    usadas = {str(s) for i, _l, _e in pasos for s in _simbolos(ident)[1][i].free_symbols} - {v.letra for v in tema.letras}
    if usadas:
        traza.add(kind="metodo", rule="constantes", label="Constantes", before="", after="; ".join(CONSTANTES[k][2] for k in CONSTANTES if k in usadas), latex="", why="Valores de las constantes que aparecen")
    avisos = (f"Hay {len(acaban)} soluciones: las dos cumplen todas las fórmulas" if len(acaban) == 2 else f"Hay {len(acaban)} soluciones, y todas cumplen las fórmulas",) if len(acaban) > 1 else ()
    return {"valores": salida, "unidades": unidades, "avisos": avisos,
            "sello": contraste("sustitución en todas las fórmulas del tema", f"{len(cuentas)} {'comprobación' if len(cuentas) == 1 else 'comprobaciones'} con los valores hallados; se cumplen con un error menor de {_tope(peor)}", *cuentas, rel=2 * _CASA),
            "hipotesis": ((tema.supone, "supuesta"),) if tema.supone else ()}


def _sin_cual(tema: Tema, dados: dict[str, float]) -> str:
    """Si quitando un dato todo cuadra, es que se contradicen: se dice cuáles, porque el error suele estar en uno de ellos."""
    if len(dados) < 3:
        return ""
    completa = len(tema.letras)
    sobra = []
    for v in tema.letras:
        if v.letra in dados:
            sin = _seguir(tema, {k: x for k, x in dados.items() if k != v.letra}, (), _EXACTO, [])
            if sin and v.letra in sin[0][0] and len(sin[0][0]) <= completa:
                sobra.append(f"«{_en_minuscula(v.nombre)}»")
    if not 1 < len(sobra) <= 5:
        return ""
    return f". Los datos se contradicen: sale si se deja en blanco {', '.join(sobra[:-1])} o {sobra[-1]}"


def _tope(x: float) -> str:
    return "una parte en un billón" if x < 1e-12 else "una parte en mil millones" if x < 1e-9 else f"{100 * x:.2g} %".replace(".", ",")


def _unidad_tex(unidad: str) -> str:
    for a, b in (("²", "^{2}"), ("³", "^{3}"), ("·", r"\cdot "), ("Ω", r"\Omega "), ("°C", r"^{\circ}C")):
        unidad = unidad.replace(a, b)
    return unidad


def ejemplo(ident: str) -> dict[str, Any]:
    """Todas las casillas del tema: las del ejemplo con su valor y las demás en blanco."""
    tema = temas()[ident]
    return {v.clave: tema.ejemplo.get(v.clave) for v in tema.letras}


__all__ = ["despejar_formulas", "ejemplo"]
