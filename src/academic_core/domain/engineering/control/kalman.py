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

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.statespace import StateSpace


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
    from academic_core.domain.engineering.math import make_context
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

    # Intersección: vectores controlables que viven en el espacio observable.
    co = [v for v in controlables if _en_espacio(observables, v)]
    cu = [v for v in controlables if v not in co]

    # Parte observable que no es co, y resto (uu) completado con la base canónica.
    uo = []
    for v in observables:
        if not _en_espacio(co, v) and not _en_espacio(uo, v):
            uo.append(v)
    base_total = co + cu + uo
    uu = []
    for i in range(n):
        canonico = [Fraction(1) if j == i else Fraction(0) for j in range(n)]
        if not _en_espacio(base_total + uu, canonico):
            uu.append(canonico)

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
