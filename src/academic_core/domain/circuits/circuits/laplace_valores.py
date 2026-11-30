# SPDX-License-Identifier: MIT
"""Teoremas del valor inicial y final de una transformada de Laplace dada (2026-11-30).

X(s) = Σᵢ e^{−s·Tᵢ}·Nᵢ(s)/Dᵢ(s), con Tᵢ = 0 o un retardo positivo (símbolo o número > 0) y polinomios en s
escritos con +, −, · y potencias enteras (se desarrollan aquí, no en la prueba).

* Valor inicial: x(0⁺) = lím_{s→∞} s·X(s); un término con retardo positivo tiende a 0 (e^{−sT} → 0 más deprisa
  que cualquier potencia). Si s·R₀(s) no tiene límite finito (impropia), no se aplica.
* Valor final: x(∞) = lím_{s→0} s·X(s) solo si s·X(s) tiene todos sus polos en Re s < 0 (e^{−sT} no añade polos);
  se comprueba con el criterio de Routh–Hurwitz **exacto** sobre el denominador de s·X(s) tras cancelar el MCD
  con el numerador, y el veredicto se contrasta con las raíces numéricas (numpy) como segundo camino.
Si no se aplica, el resultado es ``None`` con el motivo (la «X» de los enunciados).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _coefs(texto: str) -> list:
    """Polinomio en s (texto) → coeficientes Fraction ascendentes."""
    from academic_core.domain.circuits.circuits.sfg_discreto import _poli
    p = _poli(texto)
    out: dict = {}
    for mono, c in p.items():
        d = dict(mono)
        if set(d) - {"s"}:
            raise EntradaInvalida(f"{texto!r}: solo se admite la variable s")
        e = d.get("s", 0)
        out[e] = out.get(e, Fraction(0)) + c
    n = max(out) if out else 0
    return [out.get(i, Fraction(0)) for i in range(n + 1)]


def _recorta(p: list) -> list:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _mul(a, b):
    r = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return _recorta(r)


def _suma(a, b):
    n = max(len(a), len(b))
    return _recorta([(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)])


def _divmod(a, b):
    a, b = _recorta(a), _recorta(b)
    q = [Fraction(0)] * max(1, len(a) - len(b) + 1)
    r = list(a)
    while len(r) >= len(b) and any(r):
        k = len(r) - len(b)
        c = r[-1] / b[-1]
        q[k] = c
        for i, y in enumerate(b):
            r[i + k] -= c * y
        r = _recorta(r[:-1]) if len(r) > 1 else [Fraction(0)]
        if len(r) < len(b):
            break
    return _recorta(q), _recorta(r)


def _mcd(a, b):
    a, b = _recorta(a), _recorta(b)
    while any(b):
        _, r = _divmod(a, b)
        a, b = b, r
    return [c / a[-1] for c in a]


def _hurwitz(p: list) -> bool:
    """True si todas las raíces de p (ascendente) tienen Re < 0 (Routh exacto, sin casos singulares)."""
    d = list(reversed(_recorta(p)))          # descendente
    if d[0] < 0:
        d = [-c for c in d]
    if len(d) == 1:
        return True
    if any(c <= 0 for c in d):
        return False
    filas = [d[0::2], d[1::2]]
    while len(filas[-1]) and len(filas) < len(d):
        a, b = filas[-2], filas[-1]
        if b[0] == 0:
            return False                     # fila con cero inicial: hay raíces con Re ≥ 0
        nueva = []
        for i in range(len(a) - 1):
            x = b[i + 1] if i + 1 < len(b) else Fraction(0)
            nueva.append((b[0] * a[i + 1] - a[0] * x) / b[0])
        if not nueva:
            break
        filas.append(nueva)
    return all(f[0] > 0 for f in filas if f)


@dataclass(frozen=True)
class ValoresIniciales:
    inicial: Fraction | None
    final: Fraction | None
    motivo_inicial: str
    motivo_final: str
    comprobacion: str


def valores_inicial_final(terminos: list) -> ValoresIniciales:
    """``terminos`` = [(numerador, denominador, retardo), …]; retardo «0» o un símbolo/número positivo."""
    import numpy as np
    if not terminos:
        raise EntradaInvalida("sin términos")
    num_total, den_total = [Fraction(0)], [Fraction(1)]        # s·Σ todos (para el final: e^{0} = 1)
    num0, den0 = [Fraction(0)], [Fraction(1)]                  # s·Σ los de retardo nulo (para el inicial)
    for num, den, ret in terminos:
        N, D = _coefs(num), _coefs(den)
        if not any(D):
            raise EntradaInvalida("denominador nulo")
        sN = _mul([Fraction(0), Fraction(1)], N)
        num_total, den_total = _suma(_mul(num_total, D), _mul(sN, den_total)), _mul(den_total, D)
        sin_retardo = str(ret).strip() in ("0", "")
        if not sin_retardo:
            try:
                if Fraction(str(ret)) <= 0:
                    raise EntradaInvalida("el retardo debe ser positivo")
            except ValueError:
                if not str(ret).strip().isidentifier():
                    raise EntradaInvalida(f"retardo {ret!r} no válido") from None
        if sin_retardo:
            num0, den0 = _suma(_mul(num0, D), _mul(sN, den0)), _mul(den0, D)
    # valor inicial
    n0, d0 = _recorta(num0), _recorta(den0)
    if len(n0) > len(d0):
        ini, mi = None, "s·X(s) es impropia: x(t) tiene impulsos en t = 0"
    elif len(n0) == len(d0):
        ini, mi = n0[-1] / d0[-1], "lím s·X(s) con s → ∞"
    else:
        ini, mi = Fraction(0), "lím s·X(s) con s → ∞"
    # valor final: cancelar el MCD y mirar los polos
    g = _mcd(num_total, den_total)
    nf, _ = _divmod(num_total, g)
    df, _ = _divmod(den_total, g)
    estable = _hurwitz(df)
    raices = np.roots([float(c) for c in reversed(df)]) if len(df) > 1 else []
    estable_num = all(r.real < -1e-9 for r in raices)
    if estable:
        fin, mf = nf[0] / df[0], "lím s·X(s) con s → 0 (polos de s·X(s) en Re s < 0)"
    else:
        hay_eje = any(abs(r.real) <= 1e-9 for r in raices)
        fin, mf = None, ("s·X(s) tiene polos en el eje jω: x(t) oscila o crece sin límite" if hay_eje
                         else "s·X(s) tiene polos con Re s > 0: x(t) crece")
    ok = estable == estable_num
    comp = ("Routh–Hurwitz exacto y raíces numéricas coinciden" if ok else "DIFIERE: Routh y raíces numéricas")
    if not ok:
        raise EntradaInvalida(comp)
    return ValoresIniciales(ini, fin, mi, mf, comp)


__all__ = ["ValoresIniciales", "valores_inicial_final"]
