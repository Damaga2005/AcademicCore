# SPDX-License-Identifier: MIT
"""Rederivacion de raices, en el bloque escindido de ``pruebas.py``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``pruebas_raiz.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _estructura_raiz, _tiene_raiz, _raiz_bloque, _signo_raiz, _diferencia_exacta, _raiz_rederivada.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.pruebas_base import (
    LIMITE_GRADO,
    LIMITE_RAIZ_ATOMOS,
    _grado_polinomio,
    _Raiz,
    _rechazar,
    _term,
)
from academic_core.domain.circuits.mathlab.pruebas_canon_recurrencia import (
    _equiv_triestado,
    _exacto_seguro,
)


def _estructura_raiz(e: mx.Expr, *, permitir_raiz: bool,
                     contador: list[int] | None = None) -> bool:
    """Aritmética exacta; como mucho una sqrt cerrada como átomo en ``R``."""
    if isinstance(e, (mx.Num, mx.Sym)):
        return True
    if isinstance(e, mx.Neg):
        return _estructura_raiz(e.arg, permitir_raiz=permitir_raiz, contador=contador)
    if isinstance(e, mx.Pow):
        return (_estructura_raiz(e.base, permitir_raiz=permitir_raiz, contador=contador) and
                _estructura_raiz(e.exponent, permitir_raiz=permitir_raiz, contador=contador))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return (_estructura_raiz(e.left, permitir_raiz=permitir_raiz, contador=contador) and
                _estructura_raiz(e.right, permitir_raiz=permitir_raiz, contador=contador))
    if permitir_raiz and isinstance(e, mx.Root):
        if contador is not None:
            contador[0] += 1
            if contador[0] > LIMITE_RAIZ_ATOMOS:
                return False
        return e.degree == 2 and isinstance(e.radicand, mx.Num)
    return False


def _tiene_raiz(e: mx.Expr) -> bool:
    return any(isinstance(n, mx.Root) for n in mx._walk(e))


def _raiz_bloque(e: mx.Expr, var: str | None, *, permitir_raiz: bool, que: str) -> None:
    """Acota E/R a polinomios de grado ≤ 8 en ≤ 1 variable, sin cálculo."""
    if mx.constants(e):
        _rechazar(f"{que}: contiene constantes libres (π, e, i)")
    if not _estructura_raiz(e, permitir_raiz=permitir_raiz, contador=[0]):
        _rechazar(f"{que}: sólo aritmética exacta; se rechazan funciones (abs, ln, ...), "
                  f"constantes, nodos de cálculo, raíces no cerradas y más de "
                  f"{LIMITE_RAIZ_ATOMOS} raíz en R")
    libres = mx.variables(e)
    if var is None and libres:
        _rechazar(f"{que}: aparece una variable fuera del dominio cerrado")
    if var is not None and libres - {var}:
        _rechazar(f"{que}: usa variables distintas de «{var}»")
    if libres and _tiene_raiz(e):
        _rechazar(f"{que}: raíz con variable: el signo y el grado no son acotables")
    if libres:
        try:
            grado = _grado_polinomio(e, var)
        except Exception as exc:  # noqa: BLE001
            _rechazar(f"{que}: no se puede acotar el grado ({exc})")
        if grado is None or grado > LIMITE_GRADO:
            _rechazar(f"{que}: no es un polinomio de grado ≤ {LIMITE_GRADO} en «{var}» "
                      f"(o usa división por la variable)")


def _signo_raiz(R: mx.Expr, *, que: str) -> bool | None:
    """True = ≥ 0 decidido, False = < 0 decidido, None = indecidible.

    La raíz principal de radicando no negativo es no negativa (raíz par); un
    número exacto se decide por ``Fraction``. Todo lo demás fail closed.
    """
    valor = _exacto_seguro(R)
    if valor is not None:
        return valor >= 0
    if isinstance(R, mx.Root) and R.degree % 2 == 0:
        radicando = _exacto_seguro(R.radicand)
        if radicando is not None and radicando >= 0:
            return True
    return None


def _diferencia_exacta(a: mx.Expr, b: mx.Expr, var: str | None, que: str
                       ) -> bool | None:
    """True = igual, False = distinto, None = indecidible, por forma normal."""
    diff = mx.Sub(a, b)
    if var is None:
        valor = _exacto_seguro(diff)
        if valor is not None:
            return valor == 0
        return None
    try:
        coefs = mx._coeficientes(diff, var)
    except Exception:  # noqa: BLE001
        return None
    if coefs is None:
        return None
    return all(c == 0 for c in coefs)


def _raiz_rederivada(antes, *, que: str) -> _Raiz:
    """Re-deriva ``sqrt(E) = R``; devuelve su valor lógico, nunca lo lee.

    No hay invocación anidada de reglas: ``antes`` es una sola igualdad y sus
    lados son expresiones ``mx``. Las raíces anidadas se rechazan por la cota
    estructural (una raíz cerrada como átomo en R, ninguna en E).

    Dos rutas, ambas sin métodos numéricos:

    1. la general, que exige decidir el signo de ``R`` por ruta exacta;
    2. el caso acotado ``sqrt(S²) = |S|``, en el que el signo de ``S`` es
       indecidible pero el de ``|S|`` NO necesita decidirse: es una REGLA
       SEMÁNTICA DECLARADA del kernel (el nodo ``abs`` denota el valor absoluto,
       que es ≥ 0 por definición). No es un cómputo ni un muestreo; se anota
       también en la traza de la calculadora.
    """
    stmt = _term(antes, que=que)
    if not isinstance(stmt, tuple):
        _rechazar(f"{que}: se esperaba una igualdad «sqrt(E) = R» en «antes»")
    lhs, R = stmt
    if not isinstance(lhs, mx.Root) or lhs.degree != 2:
        _rechazar(f"{que}: el lado izquierdo debe ser sqrt(E) o E^(1/2)")
    E = lhs.radicand
    libres = mx.variables(E) | mx.variables(R)
    if len(libres) > 1:
        _rechazar(f"{que}: E y R pueden usar a lo sumo una variable")
    var = next(iter(libres)) if libres else None

    # --- caso acotado sqrt(S²) = |S| ----------------------------------------
    # Sólo si el lado derecho es EXACTAMENTE el nodo abs de un único argumento:
    # un envoltorio (Neg(abs(...)), abs(...)+1, ...) NO activa la excepción y
    # cae en la ruta general, que rechaza el nodo abs (fail closed). Lo mismo
    # vale para un abs con aridad distinta de 1.
    es_abs = isinstance(R, mx.Call) and R.name == "abs" and len(R.args) == 1
    if es_abs:
        S = R.args[0]
        # S queda sujeta al MISMO dominio acotado que E/R en la regla general:
        # ≤ 1 variable (ya comprobada arriba), grado ≤ 8, sin nodos de cálculo,
        # sin funciones (en particular, sin abs anidado) y sin raíces (ni
        # siquiera una cerrada: |sqrt(2)| no es una forma admitida aquí).
        # El orden S → E sólo hace más claro el motivo de rechazo para el
        # caso «abs de grado > 8»; ambas deben pasar.
        _raiz_bloque(S, var, permitir_raiz=False, que=f"{que} (S en abs)")
        _raiz_bloque(E, var, permitir_raiz=False, que=f"{que} (E)")
        cuadrado = mx.Pow(R, mx.Num(Fraction(2)))
        # |S|² ≡ S² se RE-DERIVA con el comparador exacto (mismo helper que el
        # resto del kernel); se rechaza cualquier método numérico. Como E debe
        # equivaler a |S|², esto fuerza E ≡ S² (cubre «S·S» y «S^2» y descarta
        # cualquier otro radicando por ruta exacta).
        if not _equiv_triestado(cuadrado, E, f"{que}: cuadrado del valor absoluto"):
            _rechazar(f"{que}: |S|² no coincide con E por ruta exacta; fail closed")
        # Declaración semántica, NO cómputo: por definición del nodo abs del
        # kernel, |S| ≥ 0 para todo S real. Es el mismo tipo de regla declarada
        # que «raíz principal de radicando ≥ 0 es no negativa» en _signo_raiz.
        # No se decide el signo de S y no se evalúa numéricamente ningún punto.
        return _Raiz(lhs, E, R, True)

    # --- ruta general: signo decidible por ruta exacta ----------------------
    _raiz_bloque(E, var, permitir_raiz=False, que=f"{que} (E)")
    _raiz_bloque(R, var, permitir_raiz=True, que=f"{que} (R)")

    cuadrado = mx.Pow(R, mx.Num(Fraction(2)))
    if not _equiv_triestado(cuadrado, E, f"{que}: cuadrado de la raíz"):
        decidido = _diferencia_exacta(cuadrado, E, var, que)
        if decidido is None:
            _rechazar(f"{que}: no se puede decidir por ruta exacta si R² coincide con E")
        if decidido is False:
            # Si sqrt(E) = R entonces R² = E; como R² ≠ E, la igualdad es falsa.
            return _Raiz(lhs, E, R, False)

    signo = _signo_raiz(R, que=que)
    if signo is None:
        _rechazar(f"{que}: el signo de R no es decidible exactamente; fail closed")
    return _Raiz(lhs, E, R, bool(signo))
