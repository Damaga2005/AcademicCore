# SPDX-License-Identifier: MIT
"""F8-P1 CI-CT-11: formas canónicas de estado (spec 13.3.8).

El spec pide el paso ``tf ↔ ss`` con formas canónicas **controlable**,
**observable** y **modal**. Este módulo da las tres, con la transformación que
las produce:

* :func:`controllable_canonical_form` — forma controlable (compañera) con
  ``B_c = e_n`` y los coeficientes del polinomio característico en la última
  fila. La transformación se obtiene de las matrices de controlabilidad:
  ``T = 𝒞·𝒞_c⁻¹``.
* :func:`observable_canonical_form` — la dual de la anterior, aplicada a
  ``(A^T, C^T)``.
* :func:`modal_canonical_form` — forma modal: bloques reales de 1×1 (autovalor
  real) y de 2×2 (par complejo). Solo es **exacta** si los autovalores están en
  ``Q(i)`` y son distintos; si no, el motor lo **declara** en vez de
  aproximar.

Todo exacto: la aritmética interna es ``Fraction`` (y pares de racionales para
los autovalores complejos) y el resultado sale en ``Decimal``.

Sin ``float`` en ninguna parte.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.poly import (
    Polynomial,
    durand_kerner_roots,
)
from academic_core.domain.circuits.control.statespace import StateSpace
from academic_core.domain.circuits.math import make_context


# --------------------------------------------------------------------------
# Aritmética racional
# --------------------------------------------------------------------------

def _frac(value: object, label: str = "entry") -> Fraction:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ControlError(ControlStatus.INVALID, label + " must be finite")
        return Fraction(value)
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        try:
            return Fraction(Decimal(value.strip()))
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad numeric string") from exc
    raise ControlError(ControlStatus.INVALID, label + " must be Fraction/Decimal/int/str")


def _matriz(matriz: Sequence[Sequence[object]]) -> list:
    filas = []
    for fila in matriz:
        if not isinstance(fila, (tuple, list)) or not fila:
            raise ControlError(ControlStatus.INVALID, "matrix must be non-empty rows")
        filas.append([_frac(v) for v in fila])
    ancho = len(filas[0])
    if any(len(fila) != ancho for fila in filas):
        raise ControlError(ControlStatus.INVALID, "matrix must be rectangular")
    return filas


def _identidad(n: int) -> list:
    return [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]


def _multiplica(a: list, b: list) -> list:
    columnas = len(b[0])
    return [[sum(a[i][k] * b[k][j] for k in range(len(b)))
             for j in range(columnas)] for i in range(len(a))]


def _inversa(matriz: list) -> list:
    """Inversa exacta por Gauss-Jordan."""
    n = len(matriz)
    ancho = len(matriz[0])
    if n != ancho:
        raise ControlError(ControlStatus.INVALID, "matrix must be square")
    tabla = [list(matriz[i]) + [Fraction(1) if i == j else Fraction(0) for j in range(n)]
             for i in range(n)]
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
                tabla[r] = [tabla[r][k] - factor * tabla[columna][k] for k in range(2 * n)]
    return [fila[n:] for fila in tabla]


def _decimal(matriz) -> tuple:
    ctx = make_context()
    if isinstance(matriz, list) and matriz and isinstance(matriz[0], list):
        return tuple(tuple(ctx.divide(Decimal(v.numerator), Decimal(v.denominator))
                           for v in fila) for fila in matriz)
    return tuple(ctx.divide(Decimal(v.numerator), Decimal(v.denominator)) for v in matriz)


def canonical_forms(ss: StateSpace) -> dict:
    """Las tres formas canónicas del modelo, con su transformación.

    Devuelve un diccionario con las claves ``"controlable"``,
    ``"observable"`` y ``"modal"``.  Cada valor es un :class:`CanonicalForm` con
    la forma (A', B', C', D'), la transformación ``T`` (con ``A' = T⁻¹AT``) y los
    polos.  Si alguna forma no existe (el par no es controlable/observable, o el
    espectro no se puede escribir exacto), su valor es ``None`` y el motivo
    queda en la forma disponible.
    """
    if not isinstance(ss, StateSpace):
        raise ControlError(ControlStatus.INVALID, "canonical forms need a StateSpace")
    salida = {}
    for nombre, funcion in (("controlable", controllable_canonical_form),
                            ("observable", observable_canonical_form),
                            ("modal", modal_canonical_form)):
        try:
            salida[nombre] = funcion(ss)
        except ControlError:
            salida[nombre] = None
    return salida


def rebuild(form: CanonicalForm):
    """El modelo original a partir de una forma canónica y su ``T``.

    Inversa de la transformación: ``A = T·A'·T⁻¹``, ``B = T·B'``, ``C = C'·T⁻¹``,
    ``D = D'``.  Es la comprobación de que la forma canónica describe el mismo
    sistema (ida y vuelta exacta).
    """
    if not isinstance(form, CanonicalForm):
        raise ControlError(ControlStatus.INVALID, "rebuild needs a CanonicalForm")
    if not form.transform:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "the form has no numeric transformation to invert")
    t = [[Fraction(v) for v in fila] for fila in form.transform]
    try:
        t_inversa = _inversa(t)
    except ControlError as exc:
        raise ControlError(ControlStatus.SINGULAR,
                           "the transformation is singular: " + str(exc)) from exc
    a_c = [[Fraction(v) for v in fila] for fila in form.a]
    b_c = [[Fraction(v) for v in fila] for fila in form.b]
    c_c = [[Fraction(v) for v in fila] for fila in form.c]
    a = _multiplica(_multiplica(t, a_c), t_inversa)
    b = _multiplica(t, b_c)
    c = _multiplica(c_c, t_inversa)
    d = [[Fraction(v) for v in fila] for fila in form.d]
    return (_decimal(a), _decimal(b), _decimal(c), _decimal(d))


def _char_poly(a: list) -> list:
    """Coeficientes ``[1, c1, ..., cn]`` del polinomio característico (Newton)."""
    n = len(a)
    potencias = _identidad(n)
    trazas = []
    for _ in range(n):
        potencias = _multiplica(potencias, a)
        trazas.append(sum(potencias[i][i] for i in range(n)))
    coefs = [Fraction(1)]
    for k in range(1, n + 1):
        acumulado = trazas[k - 1]
        for i in range(1, k):
            acumulado += coefs[i] * trazas[k - 1 - i]
        coefs.append(-acumulado / k)
    return coefs


def _controlabilidad(a: list, b: list) -> list:
    """``[B, AB, ..., A^{n-1}B]`` (columnas)."""
    n = len(a)
    columnas = [[b[i][0] for i in range(n)]]
    potencia = _identidad(n)
    for _ in range(1, n):
        potencia = _multiplica(a, potencia)
        columnas.append([sum(potencia[i][j] * columnas[0][j] for j in range(n))
                         for i in range(n)])
    return [[columnas[j][i] for j in range(n)] for i in range(n)]


# --------------------------------------------------------------------------
# Racionales complejas (a + b·i con a, b racionales)
# --------------------------------------------------------------------------

def _c(re: Fraction, im: Fraction = Fraction(0)) -> tuple:
    return (re, im)


def _c_add(x: tuple, y: tuple) -> tuple:
    return (x[0] + y[0], x[1] + y[1])


def _c_sub(x: tuple, y: tuple) -> tuple:
    return (x[0] - y[0], x[1] - y[1])


def _c_mul(x: tuple, y: tuple) -> tuple:
    return (x[0] * y[0] - x[1] * y[1], x[0] * y[1] + x[1] * y[0])


def _c_div(x: tuple, y: tuple) -> tuple:
    divisor = y[0] * y[0] + y[1] * y[1]
    if divisor == 0:
        raise ControlError(ControlStatus.SINGULAR, "division by zero in Q(i)")
    return ((x[0] * y[0] + x[1] * y[1]) / divisor,
            (x[1] * y[0] - x[0] * y[1]) / divisor)


def _c_cero(x: tuple) -> bool:
    return x[0] == 0 and x[1] == 0


# --------------------------------------------------------------------------
# Formas canónicas
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class CanonicalForm:
    """A canonical form of a state-space model and the change of basis.

    ``a``/``b``/``c``/``d`` are the transformed model and ``transform`` the
    matrix ``T`` with ``A' = T^-1 A T``; ``poles`` are the eigenvalues when
    they could be stated exactly.  When the spectrum is irrational the exact
    form comes in the text of ``blocks``/``columns`` (the body ``Q(alpha)``).
    """

    kind: str
    a: tuple
    b: tuple
    c: tuple
    d: tuple
    transform: tuple
    poles: tuple
    blocks: tuple = ()
    columns: tuple = ()
    detail: str = ""
    status: ControlStatus = ControlStatus.COMPLETED

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "a": [[str(v) for v in fila] for fila in self.a],
            "b": [[str(v) for v in fila] for fila in self.b],
            "c": [[str(v) for v in fila] for fila in self.c],
            "d": [[str(v) for v in fila] for fila in self.d],
            "transform": [[str(v) for v in fila] for fila in self.transform],
            "poles": [str(p) for p in self.poles],
            "blocks": [[str(x) for x in bloque] for bloque in self.blocks],
            "columns": [str(c) for c in self.columns],
            "detail": self.detail,
            "status": self.status.value,
        }


def _polos_exactos(a: list) -> tuple:
    """Autovalores exactos de una matriz racional, como texto.

    Se reutiliza el motor de ``mathlab.algebra``: racionales, cuadráticas en
    ``Q(sqrt(r))``, cúbicas por Cardano y cuarticas por Ferrari; un factor
    irreducible de grado >= 5 se declara ``UNSUPPORTED``.
    """
    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import factores_bloques
    try:
        valores = autovalores_exactos.autovalores(a)
    except Exception as exc:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "the exact spectrum is not available: " + str(exc))
    return tuple(autovalores_exactos.texto_autovalor(v) for v in valores)


def _polos_o_polinomio(a: list) -> tuple:
    """Autovalores exactos si se pueden; si no, el polinomio característico."""
    try:
        return _polos_exactos(a)
    except ControlError:
        coefs = _char_poly(a)
        return ("raíces de " + " + ".join(
            (str(c) + "·s^" + str(i)) if i > 1 else
            (str(c) if i == 1 else str(c))
            for i, c in enumerate(reversed(coefs)) if c != 0),)


def _modelo(ss: StateSpace) -> tuple:
    if not isinstance(ss, StateSpace):
        raise ControlError(ControlStatus.INVALID, "canonical form needs a StateSpace")
    a = _matriz(ss.a)
    b = _matriz(ss.b)
    c = _matriz(ss.c)
    d = _matriz(ss.d)
    n = len(a)
    if len(b) != n or any(len(fila) != 1 for fila in b):
        raise ControlError(ControlStatus.INVALID, "B must be n x 1")
    if len(c) != 1 or len(c[0]) != n:
        raise ControlError(ControlStatus.INVALID, "C must be 1 x n")
    return a, b, c, d, n


def _companion(a: list) -> tuple:
    """Forma controlable (alcanzable) y su ``B_c = e_1``."""
    n = len(a)
    coefs = _char_poly(a)
    a_c = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    for i in range(1, n):
        a_c[i][i - 1] = Fraction(1)
    for i in range(n):
        a_c[i][n - 1] = -coefs[n - i]
    b_c = [[Fraction(1) if i == 0 else Fraction(0)] for i in range(n)]
    return a_c, b_c, coefs


def _observabilidad(a: list, c: list) -> list:
    """``[C; CA; ...; CA^{n-1}]`` (filas)."""
    n = len(a)
    filas = [list(c[0])]
    potencia = _identidad(n)
    for _ in range(1, n):
        potencia = _multiplica(potencia, a)
        filas.append([sum(c[0][k] * potencia[k][j] for k in range(n)) for j in range(n)])
    return filas


def controllable_canonical_form(ss: StateSpace) -> CanonicalForm:
    """Controllable (reachable) canonical form of ``(A, B, C, D)``.

    ``B_c = e_1``, the subdiagonal of ``A_c`` is one and its last column holds
    the coefficients of the characteristic polynomial.  The change of basis is
    ``T = 𝒞·𝒞_c⁻¹``; the model is only similar to the canonical form when
    ``(A, B)`` is controllable, otherwise the engine declares ``SINGULAR``.
    """
    a, b, c, d, n = _modelo(ss)
    a_c, b_c, coefs = _companion(a)
    try:
        t = _multiplica(_controlabilidad(a, b), _inversa(_controlabilidad(a_c, b_c)))
        _inversa(t)          # la base debe ser invertible: (A, B) controlable
    except ControlError as exc:
        raise ControlError(ControlStatus.SINGULAR,
                           "the pair (A, B) is not controllable: " + str(exc))
    c_c = _multiplica(c, t)
    polos = _polos_o_polinomio(a)
    return CanonicalForm(
        kind="controlable", a=_decimal(a_c), b=_decimal(b_c), c=_decimal(c_c),
        d=_decimal(d), transform=_decimal(t), poles=polos,
        detail="forma controlable (alcanzable) con B_c = e_1")


def observable_canonical_form(ss: StateSpace) -> CanonicalForm:
    """Observable canonical form: ``C_o = e_1^T`` and the coefficients of the
    characteristic polynomial in the first column of ``A_o``.

    The change of basis is ``T = 𝒪⁻¹·𝒪_o`` with the observability matrices of
    the system and of the canonical pair; it needs ``(A, C)`` observable.
    """
    a, b, c, d, n = _modelo(ss)
    coefs = _char_poly(a)
    a_o = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        a_o[i][0] = -coefs[i + 1]
    for i in range(n - 1):
        a_o[i][i + 1] = Fraction(1)
    c_o = [[Fraction(1) if j == 0 else Fraction(0) for j in range(n)]]
    try:
        t = _multiplica(_inversa(_observabilidad(a, c)),
                        _observabilidad(a_o, c_o))
        _inversa(t)          # la base debe ser invertible: (A, C) observable
    except ControlError as exc:
        raise ControlError(ControlStatus.SINGULAR,
                           "the pair (A, C) is not observable: " + str(exc))
    b_o = _multiplica(_inversa(t), b)
    c_final = _multiplica(c, t)
    polos = _polos_o_polinomio(a)
    return CanonicalForm(
        kind="observable", a=_decimal(a_o), b=_decimal(b_o), c=_decimal(c_final),
        d=_decimal(d), transform=_decimal(t), poles=polos,
        detail="forma observable con C_o = e_1^T")


def _frac_cercano(x: Decimal, max_den: int = 1000):
    """Racional cercano a ``x`` (fracciones continuas) o ``None``."""
    try:
        return Fraction(x).limit_denominator(max_den)
    except Exception:
        return None


def _polinomio_cero(coefs: list, raiz: tuple) -> bool:
    """¿Es ``raiz`` una raíz exacta del polinomio ``coefs``? (Horner en Q(i))."""
    acumulado = _c(coefs[0])
    for coeficiente in coefs[1:]:
        acumulado = _c_add(_c_mul(acumulado, raiz), _c(coeficiente))
    return _c_cero(acumulado)


def _autovalores_racionales(a: list) -> list:
    """Autovalores **verificados** como pares de ``Q(i)``.

    Los autovalores numéricos sirven solo para proponer un racional cercano;
    el racional se **verifica** como raíz exacta del polinomio característico.
    Si no hay tal racional, el motor declara ``UNSUPPORTED`` (nunca aproxima
    un autovalor irracional).
    """
    ctx = make_context()
    coefs = _char_poly(a)
    res = durand_kerner_roots(Polynomial(coeffs=tuple(ctx.divide(
        Decimal(c.numerator), Decimal(c.denominator)) for c in coefs)))
    if res.status != ControlStatus.COMPLETED:
        raise ControlError(res.status, "the eigenvalue core did not converge")
    exactos = []
    for z in res.roots:
        if abs(z.im) < Decimal("1e-20"):
            candidato = _frac_cercano(z.re)
            if candidato is None or not _polinomio_cero(coefs, (candidato, Fraction(0))):
                raise ControlError(
                    ControlStatus.UNSUPPORTED,
                    "the eigenvalues are not rational: the modal form cannot be exact")
            exactos.append((candidato, Fraction(0)))
            continue
        real = _frac_cercano(z.re)
        imaginaria = _frac_cercano(z.im)
        if real is None or imaginaria is None:
            raise ControlError(
                ControlStatus.UNSUPPORTED,
                "the eigenvalues are not rational: the modal form cannot be exact")
        if not _polinomio_cero(coefs, (real, imaginaria)):
            raise ControlError(
                ControlStatus.UNSUPPORTED,
                "the eigenvalues are not rational: the modal form cannot be exact")
        exactos.append((real, imaginaria))
    return exactos


def _vector_propio(a: list, lam: tuple) -> list:
    """Vector propio de ``A`` para el autovalor ``lam`` (sobre ``Q(i)``)."""
    n = len(a)
    filas = [[_c_sub(_c(a[i][j]), lam if i == j else _c(Fraction(0)))
              for j in range(n)] for i in range(n)]
    pivotes = []
    fila = 0
    for columna in range(n):
        pivote = None
        for r in range(fila, n):
            if not _c_cero(filas[r][columna]):
                pivote = r
                break
        if pivote is None:
            continue
        filas[fila], filas[pivote] = filas[pivote], filas[fila]
        divisor = filas[fila][columna]
        filas[fila] = [_c_div(v, divisor) for v in filas[fila]]
        for r in range(n):
            if r != fila and not _c_cero(filas[r][columna]):
                factor = filas[r][columna]
                filas[r] = [_c_sub(filas[r][k], _c_mul(factor, filas[fila][k]))
                            for k in range(n)]
        pivotes.append(columna)
        fila += 1
    libres = [j for j in range(n) if j not in pivotes]
    if not libres:
        raise ControlError(ControlStatus.SINGULAR, "no eigenvector found")
    vector = [_c(Fraction(0))] * n
    vector[libres[0]] = _c(Fraction(1))
    for i, columna in enumerate(pivotes):
        acumulado = _c(Fraction(0))
        for j in libres:
            acumulado = _c_add(acumulado, _c_mul(filas[i][j], vector[j]))
        vector[columna] = _c_mul(_c(Fraction(-1)), acumulado)
    return vector


def modal_canonical_form(ss: StateSpace) -> CanonicalForm:
    """Modal (real Jordan) canonical form of ``(A, B, C, D)``.

    When the spectrum is rational the form is given numerically and exactly
    (diagonal, with a 2x2 block per complex pair).  When it is not, the exact
    form comes from the ``mathlab`` algebraic engine: the blocks over
    ``Q(alpha)`` (``Q(sqrt(r))`` for a quadratic, Cardano or Ferrari for a
    cubic or a quartic) and the chains of the change of basis, as text.
    """
    a, b, c, d, n = _modelo(ss)
    try:
        return _modal_racional(a, b, c, d, n)
    except ControlError as exc:
        if exc.status != ControlStatus.UNSUPPORTED:
            raise
    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import factores_bloques
    try:
        descomp = factores_bloques.descomponer(a)
    except Exception as exc:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "the exact modal form is not available: " + str(exc))
    return CanonicalForm(
        kind="modal", a=(), b=(), c=(), d=_decimal(d), transform=(),
        poles=tuple(bloque.valor for bloque in descomp.bloques),
        blocks=tuple((bloque.valor, bloque.tamano, bloque.veces)
                     for bloque in descomp.bloques),
        columns=tuple(descomp.columnas),
        detail=descomp.texto())


def _modal_racional(a: list, b: list, c: list, d: list, n: int) -> CanonicalForm:
    """Forma modal con el espectro racional (numérica y exacta)."""
    valores = _autovalores_racionales(a)
    bloques = []
    usados = [False] * len(valores)
    for i, lam in enumerate(valores):
        if usados[i]:
            continue
        if lam[1] == 0:
            bloques.append(("real", lam))
            usados[i] = True
            continue
        pareja = None
        for j in range(i + 1, len(valores)):
            if not usados[j] and valores[j] == (lam[0], -lam[1]):
                pareja = j
                break
        if pareja is None:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "the eigenvalues are not closed under conjugation")
        bloques.append(("complejo", lam))
        usados[i] = True
        usados[pareja] = True
    total = sum(1 if tipo == "real" else 2 for tipo, _ in bloques)
    if total != n:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "repeated eigenvalues need the Jordan chain: declared")
    # Un autovalor repetido daría dos bloques con la misma clave.
    claves = [(lam[0], abs(lam[1])) for _, lam in bloques]
    if len(set(claves)) != len(claves):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "repeated eigenvalues need the Jordan chain: declared")
    columnas = []
    a_modal = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    for tipo, lam in bloques:
        indice = len(columnas)              # una pareja compleja ocupa dos: no vale el número de bloque
        if tipo == "real":
            vector = _vector_propio(a, lam)
            columnas.append([v[0] for v in vector])
            a_modal[indice][indice] = lam[0]
        else:
            vector = _vector_propio(a, lam)
            real = [v[0] for v in vector]
            imaginaria = [v[1] for v in vector]
            columnas.append(real)
            columnas.append(imaginaria)
            # A p = a p - b q ; A q = b p + a q  ->  bloque [[a, b], [-b, a]]
            a_modal[indice][indice] = lam[0]
            a_modal[indice][indice + 1] = lam[1]
            a_modal[indice + 1][indice] = -lam[1]
            a_modal[indice + 1][indice + 1] = lam[0]
    transform = [[columnas[j][i] for j in range(n)] for i in range(n)]
    try:
        t_inversa = _inversa(transform)
    except ControlError as exc:
        raise ControlError(ControlStatus.SINGULAR,
                           "the modal basis is singular: " + str(exc))
    b_modal = _multiplica(t_inversa, b)
    c_modal = _multiplica(c, transform)
    polos = []
    for tipo, lam in bloques:
        if tipo == "real":
            polos.append(str(lam[0]))
        else:
            polos.append(str(lam[0]) + " + " + str(lam[1]) + " i")
    return CanonicalForm(
        kind="modal", a=_decimal(a_modal), b=_decimal(b_modal), c=_decimal(c_modal),
        d=_decimal(d), transform=_decimal(transform), poles=tuple(polos),
        detail="forma modal (bloques reales de 1x1 y 2x2)")
