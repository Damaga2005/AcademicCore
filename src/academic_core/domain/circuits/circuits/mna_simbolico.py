# SPDX-License-Identifier: MIT
"""§4.11/§4.12: el MNA simbólico — la red que serie/paralelo no cierra.

`simbolico.py` reduce serie/paralelo y escribe `R1//R2+R3`; un **puente** no se
reduce y se declaraba `UNSUPPORTED`. Aquí se resuelve **exactamente** con el
método de los nudos (MNA) **simbólico**: cada elemento aporta su admitancia en
`s` (`R → 1/R1`, `L → 1/(s*L1)`, `C → s*C1`), la matriz se arma con esas
admitancias y el sistema se resuelve por la **regla de Cramer** sobre
**polinomios de Laurent** en `s` y en los símbolos (sumas de monomios con
coeficientes `Fraction`). No hay un CAS completo —no se factoriza, no hay GCD de
polinomios—, pero tampoco se aproxima: el resultado es una **razón de
polinomios** exacta, escrita en el mismo formato UPC que el resto (§4.11) y con
el mismo árbol de expresión (`Valor`, `Producto`, `Serie`, `Cociente`, `Neg`),
así que `texto`, `evalua` y los contrastes se reutilizan tal cual.

El segundo camino es el de siempre: en un `s` **real** toda impedancia es una
resistencia y el motor exacto (Thévenin para `Z`, el MNA para `H`) da el mismo
número; si no coincide, se declara. Vale para R, L, C y fuentes
**independientes** (las dependientes, `Av0` incluida, son la ola siguiente).

Sin tope de incógnitas ni de símbolos desde el 2026-11-08 (antes 12 y 12): hasta
`TOPE_DP` incógnitas el determinante va por programación dinámica, por encima por
Bareiss sin fracciones (coste polinómico; ver `_det_bareiss`). Sin Qt.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.dependent import VOLTAGE_BRANCH_TYPES
from academic_core.domain.circuits.circuits.simbolico import (
    Cociente, InformeSimbolico, Neg, Paso, Producto, Serie, Valor,
    _comprueba_h, _comprueba_z, _dec, _ohm_unit, _ref_libre, _valores_reales,
    evalua, simbolos_de, texto,
)
from academic_core.domain.circuits.units import Quantity, parse_quantity

#: Hasta aquí, `det` por programación dinámica sobre subconjuntos de columnas (`2^n·n`, antes
#: `n!`; medido el 2026-11-02 en la malla completa: 10 incógnitas 0,3 s; 12, 1,4 s; 14, 8 s; 16,
#: 44 s). Por encima, **sin tope** desde el 2026-11-08 (antes 12, `LIMIT_EXCEEDED`): eliminación
#: de Bareiss sin fracciones sobre los polinomios (`_det_bareiss`), de coste polinómico en `n`.
TOPE_DP = 12
_F = Fraction


# --------------------------------------------------------------------------- #
# Polinomios de Laurent en `s` y en los símbolos
# --------------------------------------------------------------------------- #
#: Un monomio es una tupla ``(("s", e), ("R1", e), ...)`` ordenada, sin ceros.
#: Un polinomio es un ``dict[monomio, Fraction]`` sin coeficientes nulos.

def _mono(pares) -> tuple:
    d: dict = {}
    for v, e in pares:
        if e:
            d[v] = d.get(v, 0) + e
    return tuple(sorted((v, e) for v, e in d.items() if e))


def _mul_m(a: tuple, b: tuple) -> tuple:
    d = dict(a)
    for v, e in b:
        d[v] = d.get(v, 0) + e
    return tuple(sorted((v, e) for v, e in d.items() if e))


def _suma(p, q):
    r = dict(p)
    for m, c in q.items():
        r[m] = r.get(m, 0) + c
    return {m: c for m, c in r.items() if c}


def _prod(p, q):
    r: dict = {}
    for m1, c1 in p.items():
        for m2, c2 in q.items():
            m = _mul_m(m1, m2)
            r[m] = r.get(m, 0) + c1 * c2
    return {m: c for m, c in r.items() if c}


def _neg(p):
    return {m: -c for m, c in p.items()}


def _const(k: Fraction):
    return {(): _F(k)} if k else {}


_UNO = _const(1)


def _dispersidad(A):
    """El número de términos no nulos de cada fila y de cada columna.

    La matriz del MNA es **dispersa**: cada elemento aporta dos términos y cada
    fuente una incógnita, así que las filas tienen pocas entradas no nulas.
    Expandir por la más dispersa (o por su columna) baja el coste del recursivo
    de `n!` a del orden del producto de las dispersidades.
    """
    n = len(A)
    filas = [sum(1 for x in fila if x) for fila in A]
    columnas = [sum(1 for i in range(n) if A[i][j]) for j in range(n)]
    return filas, columnas


def _det(A):
    """Determinante por expansión por filas **con memoización sobre las columnas usadas**.

    Sin divisiones: vale sobre polinomios. El estado es `(fila k, columnas ya
    usadas)`: el menor que queda depende solo de eso, así que cada subconjunto
    se resuelve una vez. Coste: a lo sumo `2^n · n` productos de polinomios
    (la cofactorización recursiva repite menores y cuesta `n!`); con la
    dispersión del MNA, muchos estados no se alcanzan. El signo de elegir la
    columna `j` en la fila `k` es `(−1)^(columnas usadas mayores que j)`: las
    inversiones con las filas anteriores.

    Se trabaja por la orientación (filas o columnas) con menos términos no nulos.
    `_det_cofactores` (el algoritmo anterior) queda como segundo camino.
    """
    n = len(A)
    if n == 0:
        return _UNO
    if n == 1:
        return {m: c for m, c in A[0][0].items() if c}
    filas, columnas = _dispersidad(A)
    if sum(columnas) < sum(filas):        # misma suma: el det no cambia al trasponer
        A = [[A[i][j] for i in range(n)] for j in range(n)]
    memo: dict = {}

    def resuelve(k: int, usadas: int):
        if k == n:
            return _UNO
        clave = (k, usadas)
        if clave in memo:
            return memo[clave]
        r: dict = {}
        fila = A[k]
        for j in range(n):
            if usadas >> j & 1 or not fila[j]:
                continue
            menor = resuelve(k + 1, usadas | (1 << j))
            if not menor:
                continue
            t = _prod(fila[j], menor)
            mayores = bin(usadas >> (j + 1)).count("1")
            r = _suma(r, t if mayores % 2 == 0 else _neg(t))
        memo[clave] = r
        return r

    return resuelve(0, 0)


def _det_cofactores(A):
    """Determinante por cofactores, **expandiendo por la línea más dispersa**.

    Sin divisiones: vale sobre polinomios. La expansión elige la fila o la
    columna con menos términos no nulos (la matriz del MNA es dispersa), así que
    el coste es del orden del producto de las dispersidades y no `n!`.
    """
    n = len(A)
    if n == 0:
        return _UNO
    if n == 1:
        return A[0][0]
    if n == 2:
        return _suma(_prod(A[0][0], A[1][1]), _neg(_prod(A[0][1], A[1][0])))
    filas, columnas = _dispersidad(A)
    min_fila = min(range(n), key=lambda i: filas[i])
    min_col = min(range(n), key=lambda j: columnas[j])
    if columnas[min_col] < filas[min_fila]:
        # Expande por la columna `min_col`: el cofactor es la misma matriz
        # menor con la columna retirada, y el signo lleva la transposición.
        r: dict = {}
        for i in range(n):
            if not A[i][min_col]:
                continue
            menor = [[A[k][c] for c in range(n) if c != min_col]
                     for k in range(n) if k != i]
            t = _prod(A[i][min_col], _det_cofactores(menor))
            signo = (min_col + i) % 2
            r = _suma(r, t if signo == 0 else _neg(t))
        return r
    r = {}
    for j in range(n):
        if not A[0][j]:
            continue
        menor = [[A[i][k] for k in range(n) if k != j] for i in range(1, n)]
        t = _prod(A[0][j], _det_cofactores(menor))
        r = _suma(r, t if j % 2 == 0 else _neg(t))
    return r


def _det_n(A):
    """El determinante: DP hasta `TOPE_DP` incógnitas, Bareiss por encima."""
    return _det(A) if len(A) <= TOPE_DP else _det_bareiss(A)


def _cramer(A, z, solo=None):
    """``(numeradores, denominador)``: ``x_i = num_i/den`` sin dividir.

    Con ``solo`` (un índice), solo ese numerador; los demás quedan vacíos.
    """
    n = len(A)
    den = _det_n(A)
    nums = []
    for i in range(n):
        if solo is not None and i != solo:
            nums.append({})
            continue
        Ai = [[(z[k] if j == i else A[k][j]) for j in range(n)] for k in range(n)]
        nums.append(_det_n(Ai))
    return nums, den


def _divide_exacta(p, d, variables):
    """`p/d` en polinomios (exponentes ≥ 0) cuando la división es exacta.

    División por el término líder en orden lexicográfico sobre `variables` (un
    buen orden en ℕⁿ: termina). Si sobra resto o un cociente pide exponentes
    negativos, la división no era exacta y se rompe (falla cerrado: en Bareiss
    toda división es exacta por el teorema de Sylvester).
    """
    def clave(m):
        e = dict(m)
        return tuple(e.get(v, 0) for v in variables)

    ld = max(d, key=clave)
    cd, kd = d[ld], clave(ld)
    resto, cociente = dict(p), {}
    while resto:
        lp = max(resto, key=clave)
        kp = clave(lp)
        dif = [a - b for a, b in zip(kp, kd)]
        if dif and min(dif) < 0:
            raise ArithmeticError("Bareiss: división no exacta (resto no nulo)")
        q = _mono(zip(variables, dif))
        c = resto[lp] / cd
        cociente[q] = cociente.get(q, 0) + c
        resto = _suma(resto, _neg(_prod({q: c}, d)))
    return {m: c for m, c in cociente.items() if c}


def _det_bareiss(A):
    """Determinante por **Bareiss sin fracciones** sobre polinomios de Laurent.

    Cada fila se multiplica antes por el monomio que deja sus exponentes ≥ 0
    (`det` sale multiplicado por el producto, que se deshace al final) y luego
    `a_ij ← (a_kk·a_ij − a_ik·a_kj)/a_(k−1)(k−1)`, con la división exacta de
    `_divide_exacta`; pivote no nulo por intercambio de filas (cambia el signo).
    Coste polinómico en `n` (no `2^n`); `_det` sigue hasta `TOPE_DP` y es el
    segundo algoritmo de las pruebas.
    """
    n = len(A)
    if n == 0:
        return _UNO
    variables = sorted({v for fila in A for x in fila for m in x for v, _e in m})
    B, factor = [], ()
    for fila in A:
        minimos = {}
        for x in fila:
            for m in x:
                for v, e in m:
                    minimos[v] = min(minimos.get(v, 0), e)
        corr = _mono((v, -e) for v, e in minimos.items() if e < 0)
        B.append([{_mul_m(m, corr): c for m, c in x.items()} for x in fila])
        factor = _mul_m(factor, corr)
    signo, previo = 1, _UNO
    for k in range(n - 1):
        piv = next((i for i in range(k, n) if B[i][k]), None)
        if piv is None:
            return {}
        if piv != k:
            B[k], B[piv] = B[piv], B[k]
            signo = -signo
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                t = _suma(_prod(B[k][k], B[i][j]), _neg(_prod(B[i][k], B[k][j])))
                B[i][j] = _divide_exacta(t, previo, variables) if t and previo != _UNO else t
            B[i][k] = {}
        previo = B[k][k]
    det = B[n - 1][n - 1]
    inverso = tuple((v, -e) for v, e in factor)
    return {_mul_m(m, inverso): (c if signo > 0 else -c) for m, c in det.items()}


def _mcd(a: int, b: int) -> int:
    """El máximo común divisor de dos enteros."""
    while b:
        a, b = b, a % b
    return abs(a)


def _mcd_rat(a: Fraction, b: Fraction) -> Fraction:
    """El máximo común divisor de dos racionales (el menor múltiplo común, dividido)."""
    num = _mcd(a.numerator, b.numerator)
    den = a.denominator * b.denominator // _mcd(a.denominator, b.denominator)
    return Fraction(num, den)


def _contenido(p) -> Fraction:
    """El contenido de un polinomio: el MCD de sus coeficientes, como racional."""
    num = 1
    den = 1
    for c in p.values():
        num = _mcd(num, abs(c.numerator))
        den = _mcd(den, c.denominator)
    return Fraction(num, den) if num and den else Fraction(1)


def _libre(p) -> bool:
    """¿El polinomio tiene algún símbolo libre aparte de `s`?"""
    return any(v != "s" for m in p for v, _e in m)


def _por_grado(p) -> dict:
    """Los coeficientes del polinomio agrupados por el exponente de `s`."""
    grados: dict = {}
    for m, c in p.items():
        e = dict(m).get("s", 0)
        grados[e] = grados.get(e, Fraction(0)) + c
    return grados


def _como_lista(p) -> list:
    """El polinomio como lista de coeficientes por grado de `s` (grado 0 primero)."""
    grados = _por_grado(p)
    if not grados:
        return []
    return [grados.get(e, Fraction(0))
            for e in range(min(grados), max(grados) + 1)]


def _resto_racional(a: list, b: list) -> list:
    """El resto de dividir `a` entre `b` (coeficientes racionales, exacto).

    La lista va de grado bajo a grado alto ✓, así que el coeficiente principal
    es el **último** ✓; los ceros de grado bajo se recortan en cada paso, que
    es lo que mantiene el bucle bien formado ✓.
    """
    r = list(a)
    while len(r) >= len(b) and any(r):
        k = r[-1] / b[-1]
        for i in range(len(b)):
            r[len(r) - len(b) + i] -= k * b[i]
        while r and r[-1] == 0:
            r.pop()
    return r


def _mcd_racionales(a: list, b: list) -> list:
    """El MCD de dos polinomios con coeficientes racionales (Euclides exacto)."""
    a, b = list(a), list(b)
    while any(b):
        a, b = b, _resto_racional(a, b)
    if a and a[-1]:
        k = a[-1]
        a = [x / k for x in a]
    return a


def _divide_racionales(p: list, g: list) -> list:
    """El cociente exacto de `p` entre `g` (los dos con coeficientes racionales)."""
    r = list(p)
    out = [Fraction(0)] * (len(r) - len(g) + 1)
    while len(r) >= len(g) and any(r):
        k = r[-1] / g[-1]
        pos = len(r) - len(g)
        out[pos] = k
        for i in range(len(g)):
            r[pos + i] -= k * g[i]
        while r and r[-1] == 0:
            r.pop()
    return out


def _de_lista_a_polinomio(lista: list, desplazamiento: int) -> dict:
    """De una lista de coeficientes por grado a polinomio (con `s` desplazado)."""
    out: dict = {}
    for i, c in enumerate(lista):
        if c:
            out[_mono([("s", i + desplazamiento)])] = c
    return out


def _cancela_comun(num, den):
    """Cancela el factor común de la razón: el contenido y, si no hay símbolos
    libres, el MCD en `s`.

    El contenido (el MCD de los coeficientes) se cancela siempre ✓: es lo que
    hace que `10/n1²` y `1/(1/10·n1·n1)` —la misma razón— se escriban igual ✓.
    El **MCD en `s`** solo se puede calcular exacto cuando los coeficientes son
    racionales (sin símbolos libres ✓); con símbolos libres el factor polinómico
    común puede quedar sin cancelar ✓, y eso se declara (§4.11).
    """
    if not den:
        return num, den
    cn, cd = _contenido(num), _contenido(den)
    comun = _mcd_rat(cn, cd)
    if comun != 1:
        num = {m: c / comun for m, c in num.items()}
        den = {m: c / comun for m, c in den.items()}
    if num and den and not _libre(num) and not _libre(den):
        # Sin símbolos libres los coeficientes son racionales: el MCD en `s`
        # es exacto y se puede cancelar.
        gn, gd = _por_grado(num), _por_grado(den)
        comun_s = _mcd_racionales(_como_lista(num), _como_lista(den))
        if len(comun_s) > 1:
            # El MCD es mónico y de grado ≥ 1: se divide exactamente (es un
            # factor común ✓) y se restituye el desplazamiento de cada lado.
            base_n = min(gn) if gn else 0
            base_d = min(gd) if gd else 0
            ord_n = _como_lista(num)
            ord_d = _como_lista(den)
            comun_ord = _mcd_racionales(ord_n, ord_d)
            if len(comun_ord) > 1:
                cn2 = _divide_racionales(ord_n, comun_ord)
                cd2 = _divide_racionales(ord_d, comun_ord)
                num = _de_lista_a_polinomio(cn2, base_n)
                den = _de_lista_a_polinomio(cd2, base_d)
    if num and den and (_libre(num) or _libre(den)):
        # Con símbolos libres el contenido entero no fija la unidad racional:
        # la forma **mónica** sí (el coeficiente principal del denominador a 1).
        principal = _lider(den)
        if principal and principal != 1:
            num = {m: c / principal for m, c in num.items()}
            den = {m: c / principal for m, c in den.items()}
    return num, den


def _normaliza(num, den):
    """Un solo desplazamiento: exponentes ≥ 0, sin monomio común y signo fijado.

    Multiplicar numerador y denominador por el **mismo** monomio no cambia la
    razón; con el mínimo exponente de cada variable (contando la ausencia como
    0) se limpian los negativos y se cancela el factor común de una vez. Además
    se cancela el **factor común polinómico**: el contenido (siempre ✓) y el MCD
    en `s` (cuando no hay símbolos libres ✓); con símbolos libres el factor
    polinómico puede quedar sin cancelar ✓, y se declara (§4.11).
    """
    if not den:
        return num, den
    # Primero el factor comun (contenido, MCD en `s` y forma monica) y despues
    # el monomio: al reves, `10/n1^2` y `1/(1/10*n1^2)` —la misma razon—
    #_acaban_ en dos textos distintos.
    num, den = _cancela_comun(num, den)
    monos = list(num) + list(den)
    # Mínimo exponente de cada variable contando la **ausencia como 0**: limpia
    # los negativos (ausencia → 0) y, si **todas** las llevan, cancela el monomio
    # común (`s/s` → `1`). Sin GCD, un factor común polinómico puede quedar.
    mins: dict = {}
    for v in {v for m in monos for v, _e in m}:
        mins[v] = min(dict(m).get(v, 0) for m in monos)
    esc = _mono([(v, -e) for v, e in mins.items() if e])
    if esc:
        num = _prod(num, {esc: _F(1)})
        den = _prod(den, {esc: _F(1)})
    ref = den if (den and den != _UNO) else num
    if ref and _lider(ref) < 0:
        num, den = _neg(num), _neg(den)
    return num, den


def _orden(m: tuple) -> tuple:
    """Orden de lectura: primero la potencia de `s`, luego el grado, luego el nombre."""
    return (-dict(m).get("s", 0), -sum(e for _v, e in m), m)


def _lider(p) -> Fraction:
    return p[sorted(p, key=_orden)[0]]


# --------------------------------------------------------------------------- #
# Del polinomio al árbol de expresión de `simbolico.py`
# --------------------------------------------------------------------------- #

def _num_txt(a: Fraction) -> str:
    return str(a.numerator) if a.denominator == 1 else f"{a.numerator}/{a.denominator}"


def _ast_vars(m: tuple):
    v = None
    for var, e in sorted(m, key=lambda ve: (0 if ve[0] == "s" else 1, ve[0])):
        for _ in range(e):
            v = Valor(var) if v is None else Producto(v, Valor(var))
    return v


def _ast_pos(m: tuple, a: Fraction):
    base = _ast_vars(m)
    if base is None:
        return Valor(_num_txt(a), a)
    return base if a == 1 else Producto(Valor(_num_txt(a), a), base)


def _ast_term(m: tuple, a: Fraction):
    return _ast_pos(m, a) if a > 0 else Neg(_ast_pos(m, -a))


def _ast_poli(p):
    nodo = None
    for m in sorted(p, key=_orden):
        term = _ast_term(m, p[m])
        nodo = term if nodo is None else Serie(nodo, term)
    return Valor("0", _F(0)) if nodo is None else nodo


def _ast_ratio(num, den):
    if not den or den == _UNO:
        return _ast_poli(num)
    if len(den) == 1 and () in den:
        # Denominador constante (red toda numérica): se divide exacto, para no
        # escribir `1/1/2000` (que se leería `(1/1)/2000`).
        c = den[()]
        return _ast_poli({m: v / c for m, v in num.items()})
    return Cociente(_ast_poli(num), _ast_poli(den))


# --------------------------------------------------------------------------- #
# El MNA
# --------------------------------------------------------------------------- #

def _ohm(c: Component) -> Fraction:
    return _F(c.value.to_base())


def _adm(c: Component, simbolos: dict):
    """Admitancia en `s` del elemento: ``R → 1/R1``, ``L → 1/(s*L1)``, ``C → s*C1``."""
    t, sym = c.type.upper(), simbolos.get(c.ref)
    if t == "R":
        return {_mono([(str(sym), -1)]): _F(1)} if sym else {(): _F(1) / _ohm(c)}
    if t == "L":
        return ({_mono([("s", -1), (str(sym), -1)]): _F(1)} if sym
                else {_mono([("s", -1)]): _F(1) / _ohm(c)})
    return ({_mono([("s", 1), (str(sym), 1)]): _F(1)} if sym
            else {_mono([("s", 1)]): _ohm(c)})


def _ganancia(c: Component, simbolos: dict):
    """La ganancia de una fuente dependiente: su símbolo o su número (una constante)."""
    sym = simbolos.get(c.ref)
    return {_mono([(str(sym), 1)]): _F(1)} if sym else {(): _ohm(c)}


class _Fuera(Exception):
    """Un caso que este módulo no cubre: se declara, no se aproxima."""


def _mna(circuito: Circuit, simbolos: dict, ref: str, activa: str | None = None):
    """Arma el MNA simbólico: nudos (menos la referencia) y una incógnita por rama.

    Una «rama» es cada elemento de ``VOLTAGE_BRANCH_TYPES`` (V, E, H, O): la
    fuente independiente V, las dependientes de salida de tensión **E** (VCVS) y
    **H** (CCVS) y el op-amp ideal **O**; todas ellas llevan su corriente
    auxiliar, como en el motor numérico. El **transformador ideal T** lleva
    **dos** incógnitas, una por devanado. Las dependientes de salida de
    corriente **G** (VCCS) y **F** (CCCS) se estampan al estilo Norton, sin
    incógnita nueva.
    Las fuentes **independientes** se anulan (tensión a corto, rama a 0 V;
    corriente a abierto), salvo ``activa`` —la de entrada de `H(s)`—, que impone
    1 V. El control (``cp``/``cn`` o ``control_ref``) se copia del motor.

    Devuelve ``(A, z, idx, kidx, nudos, ramas)``, o lanza :class:`_Fuera` si el
    caso (p. ej. un control por L, C, diodo o transformador) no entra.
    """
    nodos = [nn for nn in sorted(circuito.nets) if nn != ref]
    idx = {nn: i for i, nn in enumerate(nodos)}
    ramas: list = []
    for c in sorted(circuito.components, key=lambda cc: cc.ref.upper()):
        t = c.type.upper()
        if t in VOLTAGE_BRANCH_TYPES:
            ramas.append(c.ref)                 # una incógnita por rama (V/E/H/O)
        elif t == "T":
            ramas.append(f"{c.ref}:1")          # transformador: primario (1→2)
            ramas.append(f"{c.ref}:2")          # y secundario (3→4)
    kidx = {rr: len(nodos) + j for j, rr in enumerate(ramas)}
    n = len(nodos) + len(ramas)
    A = [[{} for _ in range(n)] for _ in range(n)]
    z = [{} for _ in range(n)]

    def st(i, j, p):
        if i is not None and j is not None:
            A[i][j] = _suma(A[i][j], p)

    def par(c: Component, clave: str) -> str:
        v = dict(c.parameters).get(clave)
        if not isinstance(v, str) or not v.strip():
            raise _Fuera(f"{c.ref}: falta el control {clave!r}")
        return v

    by_ref = {c.ref.upper(): c for c in circuito.components}
    resueltos: dict = {}

    def control(ref_up: str, activos: tuple = ()):
        """Forma lineal de la corriente de rama controlada: ``({nudo: coef}, {rama: coef}, const)``."""
        if ref_up in resueltos:
            return resueltos[ref_up]
        if ref_up in activos:
            raise _Fuera(f"control de corriente circular por {ref_up}")
        objetivo = by_ref.get(ref_up)
        if objetivo is None:
            raise _Fuera(f"control_ref {ref_up} no es un elemento del circuito")
        t = objetivo.type.upper()
        cero = {}
        if t in VOLTAGE_BRANCH_TYPES and t != "O":
            form = ({}, {objetivo.ref: _UNO}, cero)
        elif t == "O":
            form = ({}, {objetivo.ref: _neg(_UNO)}, cero)
        elif t == "R":
            y = _adm(objetivo, simbolos)
            a, b = objetivo.pins["1"], objetivo.pins["2"]
            form = ({a: y, b: _neg(y)}, {}, cero)
        elif t == "I":
            form = ({}, {}, cero)            # anulada: abierta, sin corriente
        elif t == "G":
            gm = _ganancia(objetivo, simbolos)
            form = ({par(objetivo, "cp"): _neg(gm), par(objetivo, "cn"): gm}, {}, cero)
        elif t == "F":
            beta = _ganancia(objetivo, simbolos)
            sub = control(par(objetivo, "control_ref").upper(), activos + (ref_up,))
            form = ({nn: _neg(_prod(beta, v)) for nn, v in sub[0].items()},
                    {rr: _neg(_prod(beta, v)) for rr, v in sub[1].items()},
                    _neg(_prod(beta, sub[2])))
        else:
            raise _Fuera(f"{objetivo.ref}: tipo {t} no puede llevar corriente de control")
        resueltos[ref_up] = form
        return form

    def aplica(fila, form, escala, *, negar: bool):
        nets, auxs, const = form
        s = -1 if negar else 1
        for nn, coef in nets.items():
            j = idx.get(nn)
            if j is not None:
                t_ = _prod(escala, coef)
                A[fila][j] = _suma(A[fila][j], t_ if s > 0 else _neg(t_))
        for rr, coef in auxs.items():
            kk = kidx.get(rr)
            if kk is not None:
                t_ = _prod(escala, coef)
                A[fila][kk] = _suma(A[fila][kk], t_ if s > 0 else _neg(t_))
        t_ = _prod(escala, const)            # rhs -= s·escala·const
        z[fila] = _suma(z[fila], _neg(t_) if s > 0 else t_)

    for c in circuito.components:
        t = c.type.upper()
        if t in ("R", "L", "C"):
            y = _adm(c, simbolos)
            i, j = idx.get(c.pins["1"]), idx.get(c.pins["2"])
            st(i, i, y)
            st(j, j, y)
            st(i, j, _neg(y))
            st(j, i, _neg(y))
        elif t in ("V", "E", "H"):
            i, j = idx.get(c.pins["+"]), idx.get(c.pins["-"])
            k = kidx[c.ref]
            st(i, k, _UNO)
            st(k, i, _UNO)
            st(j, k, _neg(_UNO))
            st(k, j, _neg(_UNO))
            if t == "V":
                if activa is not None and c.ref == activa:
                    z[k] = _suma(z[k], _UNO)
            elif t == "E":                    # V(+) - V(-) - μ·(Vcp - Vcn) = 0
                mu = _ganancia(c, simbolos)
                st(k, idx.get(par(c, "cp")), _neg(mu))
                st(k, idx.get(par(c, "cn")), mu)
            else:                             # H: V(+) - V(-) - r·Icontrol = 0
                r = _ganancia(c, simbolos)
                aplica(k, control(par(c, "control_ref").upper()), r, negar=True)
        elif t == "O":                        # V(+) - V(-) = 0, corriente i_o en "o"
            k = kidx[c.ref]
            st(idx.get(c.pins["o"]), k, _neg(_UNO))
            st(k, idx.get(c.pins["+"]), _UNO)
            st(k, idx.get(c.pins["-"]), _neg(_UNO))
        elif t == "G":                        # J = gm·(Vcp - Vcn) hacia "+"
            gm = _ganancia(c, simbolos)
            i, j = idx.get(c.pins["+"]), idx.get(c.pins["-"])
            icp, icn = idx.get(par(c, "cp")), idx.get(par(c, "cn"))
            st(i, icp, _neg(gm))
            st(i, icn, gm)
            st(j, icp, gm)
            st(j, icn, _neg(gm))
        elif t == "F":                        # J = β·Icontrol hacia "+"
            beta = _ganancia(c, simbolos)
            form = control(par(c, "control_ref").upper())
            i, j = idx.get(c.pins["+"]), idx.get(c.pins["-"])
            if i is not None:
                aplica(i, form, beta, negar=True)
            if j is not None:
                aplica(j, form, beta, negar=False)
        elif t == "T":
            # Transformador ideal (razón `n`, simbólica o numérica): dos incógnitas
            # de rama (i1: 1→2, i2: 3→4). Fila k1: V(3)-V(4) - n·(V(1)-V(2)) = 0;
            # fila k2: i1 + n·i2 = 0. Estampado **copiado** del motor numérico
            # (`mna/problem.py` §F8-G) para que no pueda divergir.
            n_ratio = _ganancia(c, simbolos)
            p1, p2 = idx.get(c.pins["1"]), idx.get(c.pins["2"])
            s1, s2 = idx.get(c.pins["3"]), idx.get(c.pins["4"])
            k1, k2 = kidx[f"{c.ref}:1"], kidx[f"{c.ref}:2"]
            st(p1, k1, _UNO)
            st(p2, k1, _neg(_UNO))
            st(s1, k2, _UNO)
            st(s2, k2, _neg(_UNO))
            st(k1, s1, _UNO)
            st(k1, s2, _neg(_UNO))
            st(k1, p1, _neg(n_ratio))
            st(k1, p2, n_ratio)
            st(k2, k1, _UNO)
            st(k2, k2, n_ratio)
        elif t == "I":
            continue                          # anulada: abierta
        else:
            raise _Fuera(f"{c.ref}: tipo {t} fuera del MNA simbólico")
    return A, z, idx, kidx, len(nodos), len(ramas)


def _en_alcance(circuito: Circuit, simbolos: dict) -> bool:
    """R, L, C (con valor), fuentes V/I, dependientes E/G/H/F/O y transformador T.

    Un tipo fuera de esta lista (diodo, transistor, bloque) no es del módulo y el
    informe del otro camino manda. El control se valida al armar
    (:class:`_Fuera`), no aquí.
    """
    syms: set = set()
    for c in circuito.components:
        t = c.type.upper()
        if t in ("R", "L", "C", "E", "G", "H", "F", "T"):
            if c.value is None:
                return False
            if simbolos.get(c.ref):
                syms.add(str(simbolos[c.ref]))
        elif t not in ("V", "I", "O"):
            return False
    return True                     # sin tope de símbolos desde el 2026-11-08 (antes 12)


def _valor_z(ast, circuito: Circuit, simbolos: dict) -> str:
    """La doble vista numérica, cuando no hay `s` y todos los símbolos tienen valor."""
    reales = _valores_reales(circuito, simbolos)
    syms = simbolos_de(ast)
    if "s" in syms or (syms - set(reales)):
        return ""
    try:
        return Quantity(_dec(evalua(ast, reales)), _ohm_unit()).format()
    except ZeroDivisionError:
        return ""


# --------------------------------------------------------------------------- #
# Las dos entradas (segundo camino del §4.11/§4.12)
# --------------------------------------------------------------------------- #

def equivalente_mna(circuito: Circuit, positivo: str, negativo: str,
                    simbolos: dict | None = None) -> InformeSimbolico | None:
    """`Z(s)` entre dos nudos por MNA simbólico; ``None`` si está fuera de alcance.

    Fuente de prueba de 1 A entre ``positivo`` y ``negativo``, fuentes anuladas.
    El segundo camino (Thévenin exacto en `s` real) decide: sin coincidencia, se
    declara. Devuelve ``None`` —no un informe— cuando el caso no es del módulo,
    para que el llamante conserve su propio motivo.
    """
    positivo, negativo = str(positivo).strip(), str(negativo).strip()
    if (not positivo or positivo == negativo
            or positivo not in circuito.nets or negativo not in circuito.nets):
        return None
    simbolos = dict(simbolos or {})
    if not _en_alcance(circuito, simbolos):
        return None
    try:
        A, z, idx, _k, nudos, ramas = _mna(circuito, simbolos, negativo)
    except _Fuera:
        return None
    n = len(A)
    if n == 0:
        return None
    ia = idx.get(positivo)
    z[ia] = _suma(z[ia], _UNO)          # 1 A inyectado: Z = V(positivo)
    nums, den = _cramer(A, z, solo=ia)
    if not den:
        return None                     # red abierta o desconexa: lo declara el otro camino
    num, den = _normaliza(nums[ia], den)
    ast = _ast_ratio(num, den)
    pasos = (Paso("MNA simbólico",
                  f"{n} incógnitas ({nudos} nudos + {ramas} ramas), "
                  "admitancias en s"),
             Paso("Cramer", "determinantes sobre monomios en s y símbolos"))
    comprobacion = _comprueba_z(circuito, positivo, negativo, ast, simbolos)
    if not comprobacion.startswith("coincide"):
        return InformeSimbolico("UNSUPPORTED", None,
                                f"el MNA simbólico no cuadra con el motor: {comprobacion}",
                                pasos, comprobacion)
    return InformeSimbolico("SOLVED", ast, texto(ast), pasos, comprobacion,
                            _valor_z(ast, circuito, simbolos))


def _preparada(circuito: Circuit, entrada: str, comun: str):
    """Copia para `H(s)`: la fuente de entrada a 1 V (`+` en ``entrada``), resto anulado.

    Devuelve ``(circuito, ref_fuente)``; ``(None, None)`` si la rama de entrada
    lleva **dos** fuentes de tensión (sería ambiguo).
    """
    fuentes = [c for c in circuito.components
               if c.type.upper() == "V" and set(c.pins.values()) == {entrada, comun}]
    if len(fuentes) > 1:
        return None, None
    puerto = fuentes[0].ref if fuentes else _ref_libre(circuito, "V")
    chk = Circuit(f"{circuito.name}·H")
    for c in circuito.components:
        t = c.type.upper()
        if t == "V" and c.ref == puerto:
            chk.add(Component(c.ref, "V", parse_quantity("1 V"),
                              {"+": entrada, "-": comun}))
        elif t == "V":
            chk.add(Component(c.ref, "V", parse_quantity("0 V"), dict(c.pins)))
        elif t == "I":
            # Se anula a 0 A, pero se conserva: un `control_ref` puede nombrarla.
            chk.add(Component(c.ref, "I", parse_quantity("0 A"),
                              dict(c.pins), dict(c.parameters)))
        else:
            chk.add(c)
    if not fuentes:
        chk.add(Component(puerto, "V", parse_quantity("1 V"),
                          {"+": entrada, "-": comun}))
    return chk, puerto


def transferencia_mna(circuito: Circuit, entrada: str, salida: str, comun: str,
                      simbolos: dict | None = None) -> InformeSimbolico | None:
    """`H(s) = V_salida/V_entrada` por MNA simbólico; ``None`` si está fuera de alcance.

    La fuente de la rama de entrada impone 1 V con `+` en ``entrada`` (el resto
    se anula, superposición) y el MNA da `H` como razón de polinomios. El segundo
    camino (MNA exacto del motor con fuente de prueba) decide.
    """
    entrada, salida, comun = str(entrada).strip(), str(salida).strip(), str(comun).strip()
    if (not entrada or not salida or not comun
            or len({entrada, salida, comun}) != 3
            or any(nn not in circuito.nets for nn in (entrada, salida, comun))):
        return None
    simbolos = dict(simbolos or {})
    if not _en_alcance(circuito, simbolos):
        return None
    chk, puerto = _preparada(circuito, entrada, comun)
    if chk is None:
        return None
    try:
        A, z, idx, _k, nudos, ramas = _mna(chk, simbolos, comun, activa=puerto)
    except _Fuera:
        return None
    n = len(A)
    if n == 0:
        return None
    isal = idx.get(salida)
    nums, den = _cramer(A, z, solo=isal if isal is not None else -1)
    if not den:
        return None
    num, den = _normaliza(nums[isal] if isal is not None else {}, den)
    ast = _ast_ratio(num, den)
    pasos = (Paso("MNA simbólico",
                  f"la entrada excita con 1 V; {n} incógnitas "
                  f"({nudos} nudos + {ramas} ramas)"),
             Paso("Cramer", "determinantes sobre monomios en s y símbolos"))
    comprobacion = _comprueba_h(chk, entrada, salida, comun, ast, simbolos)
    if not comprobacion.startswith("coincide"):
        return InformeSimbolico("UNSUPPORTED", None,
                                f"el MNA simbólico no cuadra con el motor: {comprobacion}",
                                pasos, comprobacion)
    return InformeSimbolico("SOLVED", ast, texto(ast), pasos, comprobacion)


__all__ = [
    "TOPE_DP", "equivalente_mna", "transferencia_mna",
]
