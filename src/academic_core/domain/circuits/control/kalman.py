# SPDX-License-Identifier: MIT
"""F8-P1 CI-CT-11: descomposición de Kalman (spec 13.3.8).

La descomposición de Kalman parte el espacio de estados en cuatro
subespacios: **controlable-observable** (co), **controlable-no observable**
(cu), **no controlable-observable** (uo) y **no controlable-no observable**
(uu). Da la base de cada uno, la transformación ``T`` que lleva el sistema a
esa forma y las matrices transformadas ``T⁻¹AT``, ``T⁻¹B`` y ``CT``.

Todo es exacto: la aritmética interna es ``Fraction`` y el resultado se
devuelve en ``Decimal``.

Sin ``float`` en ninguna parte.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.statespace import StateSpace
from academic_core.domain.circuits.math import make_context


def _frac(value: object) -> Fraction:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, "matrix rejects bool")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        return Fraction(value)
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        try:
            return Fraction(Decimal(value.strip()))
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, "matrix bad string") from exc
    raise ControlError(ControlStatus.INVALID, "matrix entries must be Decimal/int/str")


def _matriz_fractions(matriz: Sequence[Sequence[object]]) -> list:
    filas = []
    for fila in matriz:
        if not isinstance(fila, (tuple, list)) or not fila:
            raise ControlError(ControlStatus.INVALID, "matrix must be non-empty rows")
        filas.append([_frac(v) for v in fila])
    return filas


def _decimal(matriz: Sequence[Sequence[Fraction]]) -> tuple:
    from academic_core.domain.circuits.math import make_context
    ctx = make_context()
    return tuple(tuple(ctx.divide(Decimal(v.numerator), Decimal(v.denominator))
                       for v in fila) for fila in matriz)


def _identidad(n: int) -> list:
    return [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]


def _multiplica(a: list, b: list) -> list:
    if not a or not b:
        raise ControlError(ControlStatus.INVALID, "empty matrix")
    columnas = len(b[0])
    return [[sum(a[i][k] * b[k][j] for k in range(len(b)))
             for j in range(columnas)] for i in range(len(a))]


def _resolver(matriz: list, rhs: list):
    """Resuelve ``M x = b`` (exacto). Devuelve ``(x, ok)``; ``x`` es ``None`` si
    el sistema es inconsistente."""
    n = len(matriz)
    m = len(matriz[0]) if n else 0
    filas = [list(matriz[i]) + [rhs[i]] for i in range(n)]
    pivotes = []
    fila = 0
    for columna in range(m):
        pivote = None
        for r in range(fila, n):
            if filas[r][columna] != 0:
                pivote = r
                break
        if pivote is None:
            continue
        filas[fila], filas[pivote] = filas[pivote], filas[fila]
        divisor = filas[fila][columna]
        filas[fila] = [v / divisor for v in filas[fila]]
        for r in range(n):
            if r != fila and filas[r][columna] != 0:
                factor = filas[r][columna]
                filas[r] = [filas[r][k] - factor * filas[fila][k]
                           for k in range(m + 1)]
        pivotes.append(columna)
        fila += 1
    for r in range(fila, n):
        if all(filas[r][c] == 0 for c in range(m)) and filas[r][m] != 0:
            return None, False
    x = [Fraction(0)] * m
    for i, columna in enumerate(pivotes):
        x[columna] = filas[i][m]
    return x, True


def _en_espacio(base: Sequence[Sequence[Fraction]], vector: Sequence[Fraction]) -> bool:
    """``True`` si ``vector`` está en el espacio generado por ``base``."""
    if not base:
        return all(v == 0 for v in vector)
    n = len(base[0])
    matriz = [[base[j][i] for j in range(len(base))] for i in range(n)]
    solucion, ok = _resolver(matriz, list(vector))
    return bool(ok)


def _base_por_columnas(matriz: list) -> list:
    """Columnas linealmente independientes de una matriz (en orden)."""
    base = []
    for j in range(len(matriz[0])):
        columna = [matriz[i][j] for i in range(len(matriz))]
        if not _en_espacio(base, columna):
            base.append(columna)
    return base


def _completa(base: list, candidatos: list) -> list:
    """Los ``candidatos`` que hacen falta para ampliar ``base`` al espacio de todos ellos."""
    nuevos: list = []
    for v in candidatos:
        if not _en_espacio(base + nuevos, v):
            nuevos.append(v)
    return nuevos


def _nucleo(filas: list, n: int) -> list:
    """Base de ``{x : fila·x = 0 para cada fila}``; ``filas`` son independientes."""
    tabla, pivotes = [list(f) for f in filas], []
    for columna in range(n):
        en = len(pivotes)
        pivote = next((r for r in range(en, len(tabla)) if tabla[r][columna] != 0), None)
        if pivote is None:
            continue
        tabla[en], tabla[pivote] = tabla[pivote], tabla[en]
        divisor = tabla[en][columna]
        tabla[en] = [v / divisor for v in tabla[en]]
        for r in range(len(tabla)):
            if r != en and tabla[r][columna] != 0:
                factor = tabla[r][columna]
                tabla[r] = [v - factor * w for v, w in zip(tabla[r], tabla[en])]
        pivotes.append(columna)
    base = []
    for libre in (j for j in range(n) if j not in pivotes):
        x = [Fraction(0)] * n
        x[libre] = Fraction(1)
        for r, columna in enumerate(pivotes):
            x[columna] = -tabla[r][libre]
        base.append(x)
    return base


def _interseccion(u: list, v: list) -> list:
    """Base de la intersección de los espacios de ``u`` y ``v`` (dos bases)."""
    if not u or not v:
        return []
    n = len(u[0])
    # Σ α·u − Σ β·v = 0: las α de cada solución dan un vector común
    columnas = u + [[-x for x in w] for w in v]
    filas = _base_filas([[w[i] for w in columnas] for i in range(n)])
    return [[sum(alfa[k] * u[k][i] for k in range(len(u))) for i in range(n)]
            for alfa in _nucleo(filas, len(columnas))]


def _base_filas(filas: list) -> list:
    return _completa([], filas)


@dataclass(frozen=True)
class HiddenModes:
    """Hidden (unobservable) modes and the detectability of the system.

    ``polynomial`` is the exact characteristic polynomial of the hidden
    subspace, ``verdict`` the Routh verdict of it (STABLE / MARGINAL /
    UNSTABLE) and ``detectable`` says whether every hidden mode is stable —
    that is, whether a self-cancellation is harmless.
    """

    polynomial: tuple
    verdict: str
    detectable: bool
    dimension: int
    detail: str = ""
    status: ControlStatus = ControlStatus.COMPLETED

    def to_dict(self) -> dict:
        return {
            "polynomial": [str(v) for v in self.polynomial],
            "verdict": self.verdict,
            "detectable": self.detectable,
            "dimension": self.dimension,
            "detail": self.detail,
            "status": self.status.value,
        }


def hidden_modes(ss: StateSpace) -> HiddenModes:
    """Unobservable modes of ``(A, B, C, D)`` and whether it is detectable.

    The hidden modes live in the part of the state space that the output does
    not see (the ``uo`` and ``uu`` subspaces of the Kalman decomposition).  A
    hidden mode that is stable is harmless: the system is then *detectable* and
    the self-cancellation can be ignored.  The verdict is the exact Routh one.
    """
    from academic_core.domain.circuits.control.canonical import _char_poly
    from academic_core.domain.circuits.control.poly import Polynomial
    from academic_core.domain.circuits.control.stability import routh_of_poly

    descomp = kalman_decomposition(ss)
    # Los modos ocultos viven en la parte no observable, «cu» + «uu», que es invariante:
    # su bloque de la A transformada es A restringida a ella.
    d = descomp.dimensions()
    donde = list(range(d["co"], d["co"] + d["cu"])) + list(range(ss.order - d["uu"], ss.order))
    n = len(donde)
    if n == 0:
        return HiddenModes(polynomial=(Decimal(1),), verdict="STABLE",
                           detectable=True, dimension=0,
                           detail="todo el estado es observable: no hay modos ocultos")
    t = [[v[i] for v in descomp.co + descomp.cu + descomp.uo + descomp.uu] for i in range(ss.order)]
    entera = _multiplica(_multiplica(_inversa_filas(t), _matriz_fractions(ss.a)), t)
    a_u = [[entera[i][j] for j in donde] for i in donde]
    coefs = _char_poly(a_u)
    ctx = make_context()
    polinomio = Polynomial(coeffs=tuple(ctx.divide(Decimal(c.numerator),
                                                 Decimal(c.denominator))
                                        for c in coefs))
    routh = routh_of_poly(polinomio)
    detectable = routh.verdict == "STABLE"
    detalle = ("modo(s) oculto(s) de dimensión " + str(n) + ": " + routh.verdict
               + ("; la autocancelación es inofensiva (sistema detectable)"
                  if detectable else
                  "; la autocancelación es dañina (hay un modo oculto inestable)"))
    return HiddenModes(polynomial=tuple(ctx.divide(Decimal(c.numerator),
                                               Decimal(c.denominator))
                                       for c in coefs),
                       verdict=routh.verdict, detectable=detectable, dimension=n,
                       detail=detalle)


def _inversa_filas(matriz: list) -> list:
    """Inversa exacta por Gauss-Jordan (coPIAtes racionales)."""
    n = len(matriz)
    ancho = len(matriz[0])
    if n != ancho:
        raise ControlError(ControlStatus.INVALID, "matrix must be square")
    tabla = [list(matriz[i]) + [Fraction(1) if i == j else Fraction(0)
                                for j in range(n)] for i in range(n)]
    for columna in range(n):
        pivote = None
        for r in range(columna, n):
            if tabla[r][columna] != 0:
                pivote = r
                break
        if pivote is None:
            raise ControlError(ControlStatus.SINGULAR, "singular matrix")
        tabla[columna], tabla[pivote] = tabla[pivote], tabla[columna]
        divisor = tabla[columna][columna]
        tabla[columna] = [v / divisor for v in tabla[columna]]
        for r in range(n):
            if r != columna and tabla[r][columna] != 0:
                factor = tabla[r][columna]
                tabla[r] = [tabla[r][k] - factor * tabla[columna][k]
                            for k in range(2 * n)]
    return [fila[n:] for fila in tabla]


@dataclass(frozen=True)
class KalmanDecomposition:
    """Kalman decomposition of a real state-space model.

    ``co``/``cu``/``uo``/``uu`` are the bases (as column vectors) of the
    controllable-observable, controllable-unobservable, uncontrollable-
    observable and uncontrollable-unobservable subspaces; ``transform`` is the
    change of basis and ``a``/``b``/``c`` the transformed model.
    """

    co: tuple
    cu: tuple
    uo: tuple
    uu: tuple
    transform: tuple
    a: tuple
    b: tuple
    c: tuple
    detail: str = ""
    status: ControlStatus = ControlStatus.COMPLETED

    def dimensions(self) -> dict:
        return {"co": len(self.co), "cu": len(self.cu),
                "uo": len(self.uo), "uu": len(self.uu)}

    def to_dict(self) -> dict:
        return {
            "co": [[str(v) for v in vec] for vec in self.co],
            "cu": [[str(v) for v in vec] for vec in self.cu],
            "uo": [[str(v) for v in vec] for vec in self.uo],
            "uu": [[str(v) for v in vec] for vec in self.uu],
            "transform": [[str(v) for v in fila] for fila in self.transform],
            "a": [[str(v) for v in fila] for fila in self.a],
            "b": [[str(v) for v in fila] for fila in self.b],
            "c": [[str(v) for v in fila] for fila in self.c],
            "detail": self.detail,
            "status": self.status.value,
        }


def kalman_decomposition(ss: StateSpace) -> KalmanDecomposition:
    """Kalman decomposition of ``(A, B, C, D)`` into its four subspaces.

    The model is transformed to the Kalman form with the basis order
    ``[co | cu | uo | uu]``; ``B`` only reaches the controllable part and
    ``C`` only sees the observable one.
    """
    if not isinstance(ss, StateSpace):
        raise ControlError(ControlStatus.INVALID, "kalman needs a StateSpace")
    n = ss.order
    a = _matriz_fractions(ss.a)
    b = _matriz_fractions(ss.b)
    c = _matriz_fractions(ss.c)

    # Base controlable: columnas independientes de [B, AB, ...].
    controlables = []
    potencia = _identidad(n)
    for _ in range(n):
        columna = [sum(potencia[i][j] * b[j][0] for j in range(n)) for i in range(n)]
        if not _en_espacio(controlables, columna):
            controlables.append(columna)
        potencia = _multiplica(a, potencia)

    # Base observable: filas independientes de [C; CA; ...] (transpuestas).
    observables = []
    potencia = _identidad(n)
    for _ in range(n):
        fila = [sum(c[0][k] * potencia[k][j] for k in range(n)) for j in range(n)]
        vector = list(fila)
        if not _en_espacio(observables, vector):
            observables.append(vector)
        potencia = _multiplica(potencia, a)

    # Lo que no se ve es el núcleo de la matriz de observabilidad; con lo controlable, los dos
    # subespacios invariantes de A que fijan la forma. (Hasta 2026-12-25 «co» eran los vectores
    # controlables que caían en el espacio fila de la observabilidad: solo valía si coincidían.)
    ocultos = _nucleo(observables, n)
    cu = _interseccion(controlables, ocultos)
    co = _completa(cu, controlables)
    uu = _completa(cu, ocultos)
    canonica = [[Fraction(1) if j == i else Fraction(0) for j in range(n)] for i in range(n)]
    uo = _completa(cu + co + uu, observables + canonica)

    columnas = co + cu + uo + uu
    if len(columnas) != n:
        raise ControlError(ControlStatus.SINGULAR, "the Kalman basis is not complete")
    transform = [[columnas[j][i] for j in range(n)] for i in range(n)]

    # T^-1 por Gauss-Jordan exacto.
    inversa = [list(transform[i]) + [Fraction(1) if i == j else Fraction(0)
                                    for j in range(n)] for i in range(n)]
    for columna in range(n):
        pivote = None
        for r in range(columna, n):
            if inversa[r][columna] != 0:
                pivote = r
                break
        if pivote is None:
            raise ControlError(ControlStatus.SINGULAR, "singular Kalman basis")
        inversa[columna], inversa[pivote] = inversa[pivote], inversa[columna]
        divisor = inversa[columna][columna]
        inversa[columna] = [v / divisor for v in inversa[columna]]
        for r in range(n):
            if r != columna and inversa[r][columna] != 0:
                factor = inversa[r][columna]
                inversa[r] = [inversa[r][k] - factor * inversa[columna][k]
                             for k in range(2 * n)]
    # Tras reducir [T | I] la izquierda es la identidad y la derecha T^-1.
    t_inversa = [fila[n:] for fila in inversa]

    a_prima = _multiplica(_multiplica(t_inversa, a), transform)
    b_prima = _multiplica(t_inversa, b)
    c_prima = _multiplica(c, transform)

    detalle = ("subespacios co/cu/uo/uu = "
               + "/".join(str(len(v)) for v in (co, cu, uo, uu))
               + "; forma de Kalman con la base [co | cu | uo | uu]")
    return KalmanDecomposition(
        co=tuple(tuple(v) for v in co), cu=tuple(tuple(v) for v in cu),
        uo=tuple(tuple(v) for v in uo), uu=tuple(tuple(v) for v in uu),
        transform=_decimal(transform), a=_decimal(a_prima), b=_decimal(b_prima),
        c=_decimal(c_prima), detail=detalle)
