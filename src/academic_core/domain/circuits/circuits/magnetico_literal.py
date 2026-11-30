# SPDX-License-Identifier: MIT
"""Circuito magnético literal: reluctancias en serie, inductancia, fuerza y tensión con geometría variable (2026-11-30).

Las respuestas de muchos problemas de inductores con entrehierro son **literales** (L = μ₀N²A/d). El motor las
da como razón exacta de polinomios de Laurent en los símbolos (la misma representación que `mna_simbolico`):

* :func:`inductancia_literal`: ℜ = Σ lᵢ/(μᵢAᵢ) de los tramos en serie, L = N²/ℜ; ``limites`` aplica μ → ∞ a un
  símbolo (se quitan de ℜ los términos con ese μ en el denominador: el tramo no almacena energía).
* :func:`deriva`: derivada exacta de una razón respecto de un símbolo (regla del cociente sobre Laurent).
* :func:`sustituye`: cambia un símbolo por una razón (p. ej. d → d·(1 + t/τ)).
* :func:`fuerza_literal`: f_x = (i²/2)·∂L/∂x a corriente constante (coenergía); f < 0 tiende a reducir x.
* :func:`tension_literal`: v = i·dL/dt con la geometría x(t) dada y la corriente constante.

Sin segundo camino interno: las derivadas son exactas (regla del cociente sobre polinomios de Laurent) y las
pruebas de dominio las contrastan con diferencias finitas centradas y la inductancia con la suma de reluctancias
evaluada a mano (``tests/test_circuits_capacidades_2026_11_30.py``).
Alcance: un solo camino magnético (tramos en serie), sin dispersión ni saturación.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _monomio(texto: str) -> dict:
    """«d», «mu0», «2», «1e-3»: símbolo o número → polinomio de un término."""
    t = str(texto).strip()
    try:
        return MS._const(Fraction(t))
    except ValueError:
        if not t.isidentifier():
            raise EntradaInvalida(f"{t!r} no es un símbolo ni un número")
        return {MS._mono([(t, 1)]): Fraction(1)}


def _inverso_monomio(p: dict) -> dict:
    if len(p) != 1:
        raise EntradaInvalida("solo se invierten monomios")
    (m, c), = p.items()
    return {MS._mono([(v, -e) for v, e in m]): 1 / c}


def _sin_infinitos(p: dict, limites: dict) -> dict:
    """Quita los términos que se anulan con los símbolos de ``limites`` → ∞ (exponente negativo)."""
    inf = {k for k, v in limites.items() if str(v).lower() in ("inf", "∞", "infinito")}
    return {m: c for m, c in p.items() if not any(v in inf and e < 0 for v, e in m)}


def inductancia_literal(tramos: list, n: str, limites: dict | None = None) -> MS.Razon:
    """L = N²/Σ(lᵢ/(μᵢAᵢ)); ``tramos`` = [(longitud, área, permeabilidad), …] como símbolos o números."""
    if not tramos:
        raise EntradaInvalida("sin tramos no hay circuito magnético")
    R: dict = {}
    for l_, a, mu in tramos:
        termino = MS._prod(_monomio(l_), MS._prod(_inverso_monomio(_monomio(a)), _inverso_monomio(_monomio(mu))))
        R = MS._suma(R, termino)
    R = _sin_infinitos(R, limites or {})
    if not R:
        raise EntradaInvalida("con esos límites la reluctancia es nula: L infinita")
    N = _monomio(n)
    return MS.Razon(MS._prod(N, N), R)


def _deriva_poli(p: dict, x: str) -> dict:
    out: dict = {}
    for m, c in p.items():
        e = dict(m).get(x, 0)
        if e:
            nm = MS._mono([(v, k - (1 if v == x else 0)) for v, k in m])
            out[nm] = out.get(nm, Fraction(0)) + c * e
    return {m: c for m, c in out.items() if c}


def deriva(r: MS.Razon, x: str) -> MS.Razon:
    """d(num/den)/dx = (num'·den − num·den')/den²."""
    num = MS._suma(MS._prod(_deriva_poli(r.num, x), r.den), MS._neg(MS._prod(r.num, _deriva_poli(r.den, x))))
    return MS.Razon(num, MS._prod(r.den, r.den))


def _potencia(r: MS.Razon, k: int) -> MS.Razon:
    num, den = MS._UNO, MS._UNO
    base_n, base_d = (r.num, r.den) if k >= 0 else (r.den, r.num)
    for _ in range(abs(k)):
        num, den = MS._prod(num, base_n), MS._prod(den, base_d)
    return MS.Razon(num, den)


def _sustituye_poli(p: dict, x: str, v: MS.Razon) -> MS.Razon:
    total = MS.Razon({}, MS._UNO)
    for m, c in p.items():
        e = dict(m).get(x, 0)
        resto = {MS._mono([(s, k) for s, k in m if s != x]): c}
        termino = _potencia(v, e)
        termino = MS.Razon(MS._prod(resto, termino.num), termino.den)
        total = MS.Razon(MS._suma(MS._prod(total.num, termino.den), MS._prod(termino.num, total.den)),
                         MS._prod(total.den, termino.den))
    return total


def sustituye(r: MS.Razon, x: str, v: MS.Razon) -> MS.Razon:
    """r con el símbolo ``x`` cambiado por la razón ``v`` (todas las apariciones a la vez)."""
    a, b = _sustituye_poli(r.num, x, v), _sustituye_poli(r.den, x, v)
    return MS.Razon(MS._prod(a.num, b.den), MS._prod(a.den, b.num))


def razon(texto_num: str, texto_den: str = "1") -> MS.Razon:
    """Razón desde dos polinomios escritos con +, −, · y potencias enteras (p. ej. ``razon("d*tau + d*t", "tau")``)."""
    from academic_core.domain.circuits.circuits.sfg_discreto import _poli
    return MS.Razon(_poli(texto_num), _poli(texto_den))


def fuerza_literal(L: MS.Razon, x: str, i: str = "i") -> MS.Razon:
    """f_x = (i²/2)·∂L/∂x (coenergía a corriente constante); negativa si tiende a reducir x."""
    dL = deriva(L, x)
    I = _monomio(i)
    return MS.Razon(MS._prod(MS._prod(I, I), dL.num), MS._prod(MS._const(Fraction(2)), dL.den))


def tension_literal(L: MS.Razon, x: str, x_de_t: MS.Razon, t: str = "t", i: str = "i") -> MS.Razon:
    """v = i·dL/dt con x = x(t) y la corriente constante."""
    Lt = sustituye(L, x, x_de_t)
    dLt = deriva(Lt, t)
    return MS.Razon(MS._prod(_monomio(i), dLt.num), dLt.den)


def devanados_nucleo_ideal(espiras: dict, tensiones: dict, carga: tuple) -> dict:
    """Núcleo de patas en paralelo entre dos yugos, una bobina por pata, reluctancias nulas (sin dispersión).

    Los flujos de las patas, orientados todos hacia el mismo yugo, suman cero; con Faraday v_k = N_k·dΦ_k/dt y
    los puntos en el mismo sentido: Σ v_k/N_k = 0. ``espiras`` = {devanado: N}, ``tensiones`` = {devanado: V}
    (amplitudes en fase) de todos menos el cargado, ``carga`` = (devanado, R). Devuelve la tensión del devanado
    cargado y la amplitud de su corriente |I| = |v|/R (con amplitudes positivas, v = −N·Σ V_k/N_k < 0)."""
    nombre, r = carga
    if set(tensiones) | {nombre} != set(espiras) or nombre in tensiones:
        raise EntradaInvalida("da la tensión de todos los devanados menos el cargado")
    suma = MS.Razon({}, MS._UNO)
    for k, v in tensiones.items():
        t = MS.Razon(_monomio(v), _monomio(espiras[k]))
        suma = MS.Razon(MS._suma(MS._prod(suma.num, t.den), MS._prod(t.num, suma.den)), MS._prod(suma.den, t.den))
    Nj = _monomio(espiras[nombre])
    v = MS.Razon(MS._neg(MS._prod(Nj, suma.num)), suma.den)
    i = MS.Razon(MS._prod(Nj, suma.num), MS._prod(_monomio(r), suma.den))
    return {"tension": v, "amplitud_corriente": i}


def fuerza_electrostatica_literal(C: MS.Razon, x: str, v: str = "V") -> MS.Razon:
    """f_x = (V²/2)·∂C/∂x a tensión constante (coenergía eléctrica); f < 0 tiende a reducir x."""
    dC = deriva(C, x)
    V = _monomio(v)
    return MS.Razon(MS._prod(MS._prod(V, V), dC.num), MS._prod(MS._const(Fraction(2)), dC.den))


__all__ = ["inductancia_literal", "deriva", "sustituye", "razon", "fuerza_literal", "tension_literal", "devanados_nucleo_ideal", "fuerza_electrostatica_literal"]
