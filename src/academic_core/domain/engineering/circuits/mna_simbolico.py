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

Cap declarado: el MNA no pasa de `TOPE_MNA` incógnitas (la expansión de
determinantes es factorial) y respeta el tope de símbolos del §4.11. Sin Qt.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.mna.dependent import VOLTAGE_BRANCH_TYPES
from academic_core.domain.engineering.circuits.simbolico import (
    TOPE_SIMBOLOS, Cociente, InformeSimbolico, Neg, Paso, Producto, Serie, Valor,
    _comprueba_h, _comprueba_z, _dec, _ohm_unit, _ref_libre, _valores_reales,
    evalua, simbolos_de, texto,
)
from academic_core.domain.engineering.units import Quantity, parse_quantity

#: Tope de incógnitas del MNA: `det` expande por cofactores (`n!` términos).
TOPE_MNA = 8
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


def _det(A):
    """Determinante por cofactores (sin divisiones: vale sobre polinomios)."""
    n = len(A)
    if n == 0:
        return _UNO
    if n == 1:
        return A[0][0]
    if n == 2:
        return _suma(_prod(A[0][0], A[1][1]), _neg(_prod(A[0][1], A[1][0])))
    r: dict = {}
    for j in range(n):
        if not A[0][j]:
            continue
        menor = [[A[i][k] for k in range(n) if k != j] for i in range(1, n)]
        t = _prod(A[0][j], _det(menor))
        r = _suma(r, t if j % 2 == 0 else _neg(t))
    return r


def _cramer(A, z):
    """``(numeradores, denominador)``: ``x_i = num_i/den`` sin dividir."""
    n = len(A)
    den = _det(A)
    nums = []
    for i in range(n):
        Ai = [[(z[k] if j == i else A[k][j]) for j in range(n)] for k in range(n)]
        nums.append(_det(Ai))
    return nums, den


def _normaliza(num, den):
    """Un solo desplazamiento: exponentes ≥ 0, sin monomio común y signo fijado.

    Multiplicar numerador y denominador por el **mismo** monomio no cambia la
    razón; con el mínimo exponente de cada variable (contando la ausencia como
    0) se limpian los negativos y se cancela el factor común de una vez. Es todo
    lo que se puede cancelar sin GCD de polinomios (§ límite declarado): un factor
    común **polinómico** (no monomial) puede quedar sin cancelar.
    """
    if not den:
        return num, den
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
    return len(syms) <= TOPE_SIMBOLOS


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
    if n > TOPE_MNA:
        return InformeSimbolico(
            "LIMIT_EXCEEDED", None,
            f"el MNA simbólico no pasa de {TOPE_MNA} incógnitas ({n}); "
            "no se aproxima")
    ia = idx.get(positivo)
    z[ia] = _suma(z[ia], _UNO)          # 1 A inyectado: Z = V(positivo)
    nums, den = _cramer(A, z)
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
    if n > TOPE_MNA:
        return InformeSimbolico(
            "LIMIT_EXCEEDED", None,
            f"el MNA simbólico no pasa de {TOPE_MNA} incógnitas ({n}); "
            "no se aproxima")
    nums, den = _cramer(A, z)
    if not den:
        return None
    isal = idx.get(salida)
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
    "TOPE_MNA", "equivalente_mna", "transferencia_mna",
]
