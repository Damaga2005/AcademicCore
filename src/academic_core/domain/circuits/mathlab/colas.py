# SPDX-License-Identifier: MIT
"""Colas con llegadas de Poisson y servicio exponencial: uno o varios puestos y, si se dice, un número máximo de clientes dentro (M/M/1, M/M/c, M/M/c/K).

Todo sale con fracciones: cuántos hay de media en el sistema y en la cola, cuánto se espera y la probabilidad de cada número de clientes.
Se comprueba con las ecuaciones de equilibrio de cada estado y volviendo a sumar n·pₙ. Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
"""

from __future__ import annotations

import math
import re
from fractions import Fraction as F

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

MAX_PUESTOS = 50
MAX_SITIO = 200


def _malo(t: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + t)


def _positivo(v: object, que: str) -> F:
    try:
        x = F(str(v).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise _malo(f"{que} no es un número válido: «{v}»") from None
    if x <= 0:
        raise _malo(f"{que} tiene que ser mayor que 0")
    return x


def _entero(v: object, que: str, tope: int) -> int:
    x = _positivo(v, que)
    if x.denominator != 1 or x > tope:
        raise _malo(f"{que} tiene que ser un número entero, de 1 a {tope}")
    return int(x)


def escrito(v: F) -> str:
    """La fracción, y su decimal si no se ve a simple vista."""
    if v.denominator == 1:
        return str(v)
    decimal = f"{float(v):.6g}"
    igual = F(decimal) == v
    return (f"{decimal}" if igual else f"{v} ≈ {decimal}" if len(str(v)) <= 14 else f"≈ {decimal}").replace(".", ",")


def _suceso(texto: str) -> tuple[str, int]:
    m = re.fullmatch(r"\s*P?\s*\(?\s*[nNxX]\s*(<=|>=|=|<|>|≤|≥)\s*(\d+)\s*\)?\s*", str(texto))
    if not m or int(m[2]) > 1000:
        raise _malo(f"el suceso se escribe «P(N>2)», con el número de clientes: «{texto}»")
    return m[1].replace("≤", "<=").replace("≥", ">="), int(m[2])


def calcula(lam: object, mu: object, puestos: object, sitio: object, suceso: str, trace: Trace) -> dict[str, str]:
    la, m = _positivo(lam, "λ (llegadas)"), _positivo(mu, "μ (servicios)")
    c = _entero(1 if puestos in (None, "") else puestos, "el número de puestos", MAX_PUESTOS)
    K = None if sitio in (None, "") else _entero(sitio, "el máximo de clientes dentro", MAX_SITIO)
    if K is not None and K < c:
        raise _malo("caben menos clientes que puestos hay")
    a, rho = la / m, la / (m * c)
    if K is None and rho >= 1:
        raise ValidationError(f"UNSTABLE: llegan más clientes de los que se pueden atender (ρ = {escrito(rho)} ≥ 1): la cola crece sin parar")
    trace.metodo("cola.equilibrio", f"Cola M/M/{c}{f'/{K}' if K is not None else ''}: en equilibrio se entra en cada estado tantas veces como se sale", why="con n clientes dentro llegan a ritmo λ y se atienden a ritmo n·μ, hasta que todos los puestos están ocupados")
    trace.regla("cola.ocupacion", f"ρ = λ/({f'{c}·' if c > 1 else ''}μ) = {escrito(rho)}", why="la parte del tiempo que está ocupado cada puesto" if K is None else "lo que se pide a cada puesto, contando a los que no caben")

    def peso(n: int) -> F:                                       # pₙ/p₀
        return a**n / math.factorial(n) if n <= c else a**c / math.factorial(c) * rho ** (n - c)

    if K is None:
        p0 = 1 / (sum((peso(n) for n in range(c)), F(0)) + peso(c) / (1 - rho))
        lq = p0 * peso(c) * rho / (1 - rho) ** 2
        espera = p0 * peso(c) / (1 - rho)
        entra = la
    else:
        p0 = 1 / sum((peso(n) for n in range(K + 1)), F(0))
        lq = p0 * sum(((n - c) * peso(n) for n in range(c, K + 1)), F(0))
        entra = la * (1 - p0 * peso(K))
        espera = p0 * sum((peso(n) for n in range(c, K)), F(0)) / (1 - p0 * peso(K))

    def p(n: int) -> F:
        return F(0) if K is not None and n > K else p0 * peso(n)

    trace.regla("cola.vacia", f"p₀ = {escrito(p0)}", why="las probabilidades de todos los estados suman 1")
    wq = lq / entra
    w = wq + 1 / m
    ele = entra * w
    trace.regla("cola.cola", f"Lq = {escrito(lq)}", why="los que esperan: cada estado con más de c clientes aporta los que sobran" if c > 1 else "los que esperan: todos menos el que se atiende")
    trace.regla("cola.little", f"Wq = Lq/λ = {escrito(wq)}, W = Wq + 1/μ = {escrito(w)}, L = λ·W = {escrito(ele)}" if K is None else f"λ efectiva = λ·(1 − p_{K}) = {escrito(entra)}; Wq = {escrito(wq)}, W = {escrito(w)}, L = {escrito(ele)}", why="fórmula de Little: los que hay de media son los que llegan por lo que tardan")
    # segundo camino: las ecuaciones de equilibrio y volver a sumar n·pₙ
    n_max = K if K is not None else c + 40
    if any(la * p(n) != min(n + 1, c) * m * p(n + 1) for n in range(n_max)):
        raise ValidationError("DISCREPANT: algún estado no está en equilibrio")
    suma = sum((n * p(n) for n in range(n_max + 1)), F(0))
    if K is None:                                                # lo que falta es una serie geométrica: Σ_{j≥1} (N + j)·ρʲ·p_N
        suma += p(n_max) * (n_max * rho / (1 - rho) + rho / (1 - rho) ** 2)
    if suma != ele:
        raise ValidationError("DISCREPANT: sumando n·pₙ no sale L")
    trace.verificacion("cola.suma", "Se comprueba: cada estado está en equilibrio, y sumando n·pₙ sale el mismo L")
    out: dict[str, str] = {}
    if suceso:
        signo, k = _suceso(suceso)
        hasta = {"=": None, "<": k - 1, "<=": k, ">": k, ">=": k - 1}[signo]
        v = p(k) if hasta is None else sum((p(n) for n in range(hasta + 1)), F(0))
        v = 1 - v if signo[0] == ">" else v
        nombre = f"P(N{signo}{k})"
        trace.regla("cola.suceso", f"{nombre} = {escrito(v)}")
        out[nombre] = escrito(v)
    out |= {"Ocupación (ρ)": escrito(rho), "Clientes en el sistema (L)": escrito(ele), "Clientes esperando (Lq)": escrito(lq), "Tiempo en el sistema (W)": escrito(w), "Tiempo esperando (Wq)": escrito(wq), "Sistema vacío (p₀)": escrito(p0), "Probabilidad de esperar": escrito(espera)}
    if K is not None:
        out["Se va sin entrar"] = escrito(p(K))
    return out


__all__ = ["calcula", "escrito"]
