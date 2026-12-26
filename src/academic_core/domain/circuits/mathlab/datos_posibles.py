# SPDX-License-Identifier: MIT
"""Datos que no pueden ser: una masa negativa, una desviación típica negativa, una «covarianza» que daría varianzas negativas.

Se miran antes de calcular. Con ellos la cuenta sale igual, y su resultado parecería bueno. Solo entra lo que no tiene ningún sentido: una carga, un
tipo de interés o una intensidad negativos sí lo tienen. Un dato con letras no se juzga. Spec: MATH_LAB §5.3 (`docs/labs/MATH_LAB.md`).
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.errors import ValidationError

#: (operación, cálculo o tipo) → datos mayores que 0
_MAYORES = {
    ("contraste", "media"): "s", ("edp", "laplace"): "a b", ("edp", "calor"): "k", ("edp", "ondas"): "c",
    ("deteccion", "detector"): "sigma", ("deteccion", "detector_map"): "sigma", ("deteccion", "wiener"): "sigma_d2", ("polarizacion", "multicapa"): "lambda0",
    ("finanzas", "futuro"): "S0", ("finanzas", "crr"): "S0 K T sigma", ("finanzas", "montecarlo"): "S0 K T sigma",
    ("fisica", "orbita"): "a M m", ("fisica", "circular"): "R",
    ("codigos", "dh"): "p", ("codigos", "dp"): "epsilon sensibilidad", ("codigos", "shamir_reconstruye"): "t p",
    ("aprende", "gd"): "eta pasos", ("aprende", "logistica"): "eta pasos", ("refuerzo", "reinforce"): "eta pasos",
    ("campos", "gauss"): "r0",
}
#: (operación, cálculo o tipo) → datos que pueden ser 0, pero no menos
_NO_MENORES = {
    ("edp", "calor"): "t", ("finanzas", "futuro"): "T", ("finanzas", "payoff"): "S K", ("contraste", "proporcion"): "exitos",
    ("discreta", "vandermonde"): "r s n", ("markov", ""): "simular", ("kalman", ""): "q r p0", ("proceso", "wiener"): "t1 t2",
    ("fisica", "circular"): "v",
}
_COVARIANZAS = {
    ("vector_aleatorio", "gauss_lineal"): "cov", ("vector_aleatorio", "gauss_condicional"): "cov",
    ("deteccion", "wiener"): "R", ("deteccion", "lms"): "R", ("deteccion", "gradiente"): "R", ("deteccion", "nlms"): "R",
    ("finanzas", "markowitz"): "Sigma", ("finanzas", "frontera"): "Sigma", ("probabilidad", "lmmse"): "cov_yy",
}
_AUTOCORRELACIONES = {("deteccion", "matriz_r"), ("deteccion", "psd")}


def _malo(mensaje: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {mensaje}")


def _numero(v) -> Fraction | None:
    if isinstance(v, bool):
        return None
    try:
        return Fraction(str(v).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return None


def _filas(M) -> list[list[Fraction]] | None:
    if not isinstance(M, (list, tuple)) or not all(isinstance(f, (list, tuple)) for f in M):
        return None
    filas = [[_numero(v) for v in f] for f in M]
    return None if any(v is None for f in filas for v in f) else filas


def covarianza(M, nombre: str) -> None:
    """Simétrica y sin varianzas negativas en ninguna dirección. Lo que no se pueda leer lo dirá quien la use."""
    from academic_core.domain.circuits.mathlab import cuadricas_por_ecuacion

    A = _filas(M)
    if not A or any(len(f) != len(A) for f in A):
        return
    if any(A[i][j] != A[j][i] for i in range(len(A)) for j in range(i)):
        raise _malo(f"«{nombre}» no puede ser una matriz de covarianzas: no es simétrica")
    holgura = max(abs(v) for f in A for v in f) / 10**9     # una matriz singular copiada con decimales no es un error
    if cuadricas_por_ecuacion.signos([[v + (holgura if i == j else 0) for j, v in enumerate(f)] for i, f in enumerate(A)])[1]:
        raise _malo(f"«{nombre}» no puede ser una matriz de covarianzas: alguna combinación tendría varianza negativa")


def _por_bloques(e: dict, arriba, cruzada, abajo, nombre: str) -> None:
    A, B, C = _filas(arriba), _filas(cruzada), _filas(abajo)
    if A and B and C and len(B) == len(A) and all(len(f) == len(C) for f in B):
        covarianza([[*a, *b] for a, b in zip(A, B, strict=True)] + [[*(f[j] for f in B), *c] for j, c in enumerate(C)], nombre)


def _tramos(tramos) -> None:
    antes = Fraction(0)
    for t in tramos if isinstance(tramos, (list, tuple)) else []:
        if not isinstance(t, (list, tuple)) or len(t) != 2:
            return
        hasta, tipo = _numero(t[0]), _numero(t[1])
        if tipo is not None and not 0 <= tipo <= 100:
            raise _malo(f"un tipo del {t[1]} % no puede ser: van de 0 a 100")
        if hasta is not None:
            if hasta <= antes:
                raise _malo("los tramos van de menor a mayor")
            antes = hasta


def revisa(operacion: str, entrada) -> None:
    if not isinstance(entrada, dict):
        return
    clave = (operacion, str(entrada.get("calculo") or entrada.get("tipo") or ""))
    for tabla, cumple, dicho in ((_MAYORES, lambda v: v > 0, "tiene que ser mayor que 0"), (_NO_MENORES, lambda v: v >= 0, "no puede ser negativo")):
        for campo in tabla.get(clave, "").split():
            v = _numero(entrada[campo]) if campo in entrada else None
            if v is not None and not cumple(v):
                raise _malo(f"«{campo}» {dicho}, y vale {entrada[campo]}")
    if (campo := _COVARIANZAS.get(clave)) and campo in entrada:
        covarianza(entrada[campo], campo)
    if clave == ("deteccion", "gauss_conjunto"):
        _por_bloques(entrada, entrada.get("K_t"), entrada.get("K_tx"), entrada.get("K_x"), "K")
    if clave == ("probabilidad", "lmmse"):
        _por_bloques(entrada, [[entrada.get("var_x")]], [entrada.get("cov_xy")], entrada.get("cov_yy"), "cov")
    if clave in _AUTOCORRELACIONES and isinstance(r := entrada.get("r"), (list, tuple)) and r:
        rs = [_numero(v) for v in r]
        if None not in rs and any(abs(v) > rs[0] for v in rs):
            raise _malo("en una autocorrelación ningún valor supera al primero, r[0]")
    if operacion == "impuestos":
        _tramos(entrada.get("tramos"))
    if operacion == "fisica" and isinstance(p := entrada.get("potencial"), dict) and (m := _numero(p.get("m", 1))) is not None and m <= 0:
        raise _malo(f"la masa tiene que ser mayor que 0, y vale {p['m']}")
