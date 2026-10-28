# SPDX-License-Identifier: MIT
"""Exponentes de Floquet por el método de Hill (gate CI9-50): utilidades de las pruebas.

Segundo camino, independiente del Newton sobre `det(I − D(λ)·T)` del
dominio: con las matrices del MNA de la red del balance, `A(s) = G + s·C`,
y la perturbación `δic = g(t)·(δvb − δve)` (`g = ic/VT`), cada armónico
`k = −K…K` cumple

    (G + (λ + jkω)·C)·X_k + Q·Σ_m g_{k−m}·rᵀ·X_m = 0,

con `Q` la inyección del transistor (colector a emisor y la base entre β) y
`r` la lectura de `vbe`. Es un problema de autovalores generalizado
`A·X = λ·B·X` de tamaño `(2K + 1)·n` (`scipy.linalg.eig`, en coma flotante):
da **todos** los exponentes truncados, no solo los que siguen al promediado.
Se quedan los finitos de la banda central `|Im λ| < ω/2`.

Límites: coma flotante (los exponentes lentos salen con error absoluto del
orden de `‖A‖·1e-16·cond`); los de los bordes de la truncación (`|k| ≈ K`)
no son fiables, por eso solo cuenta la banda central; `C` es singular (MNA
con nudos sin condensador), los autovalores infinitos se descartan.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np


def matrices(fl) -> tuple:
    """(G, C, Q, r) en coma flotante desde el `_Floquet` del dominio."""
    nb = fl.nb
    red = nb.red
    g = np.array([[float(z) for z in fila] for fila in red.g])
    c = np.array([[float(z) for z in fila] for fila in red.cap])
    n = red.n
    q = np.zeros(n)
    r = np.zeros(n)
    i_c, i_b, i_e = red._i("c"), red._i(getattr(nb, "base", "b")), red._i(nb.emisor)
    inv_b = float(nb.inv_b)
    # corriente externa de c a e (colector) y de b a e (base, entre β):
    # (G + sC)·X = b con b[c] −= δic, b[e] += δic ⇒ (G + sC)·X + Q·δic = 0.
    for nudo, peso in ((i_c, 1.0), (i_e, -1.0), (i_b, inv_b), (i_e, -inv_b)):
        if nudo is not None:
            q[nudo] += peso
    for nudo, peso in ((i_b, 1.0), (i_e, -1.0)):
        if nudo is not None:
            r[nudo] += peso
    return g, c, q, r


def h_hill(fl, s: complex) -> complex:
    """`vbe/ic` de las matrices de Hill: debe ser la `H` del dominio."""
    g, c, q, r = matrices(fl)
    x = np.linalg.solve(g + s * c, -q)
    return complex(r @ x)


def h_dominio(fl, s: complex) -> complex:
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    z = fl.nb.h(DC(Decimal(repr(s.real)), Decimal(repr(s.imag))), fl.w)
    return complex(float(z.re), float(z.im))


def exponentes(fl) -> np.ndarray:
    """Todos los exponentes finitos de la banda central (|Im λ| < ω/2)."""
    from scipy.linalg import eig
    g, c, q, r = matrices(fl)
    n = g.shape[0]
    k = fl.k
    w = float(fl.w)
    gn = {m: complex(float(z.re), float(z.im)) for m, z in fl.g.items()}
    dim = (2 * k + 1) * n
    a = np.zeros((dim, dim), dtype=complex)
    b = np.zeros((dim, dim), dtype=complex)
    qr = np.outer(q, r)
    for i, ki in enumerate(range(-k, k + 1)):
        blk = slice(i * n, (i + 1) * n)
        a[blk, blk] -= g + 1j * ki * w * c
        b[blk, blk] = c
        for j, kj in enumerate(range(-k, k + 1)):
            a[blk, slice(j * n, (j + 1) * n)] -= gn[ki - kj] * qr
    # Equilibrado de filas y columnas (D1·A·D2, D1·B·D2: mismos autovalores);
    # el MNA del cristal mezcla escalas (Ls, Cs, corrientes de rama).
    for _ in range(8):
        f = np.sqrt(np.maximum(np.abs(a).max(1), np.abs(b).max(1) * w))
        a, b = a / f[:, None], b / f[:, None]
        cc = np.sqrt(np.maximum(np.abs(a).max(0), np.abs(b).max(0) * w))
        a, b = a / cc[None, :], b / cc[None, :]
    lam = eig(a, b, right=False)
    lam = lam[np.isfinite(lam)]
    return lam[np.abs(lam.imag) < w / 2]
