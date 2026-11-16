# SPDX-License-Identifier: MIT
"""CI-PW-19: red térmica de Cauer (escalera RC) y su Foster equivalente.

Convención (de la unión hacia el ambiente), ``n`` células ``(Rθ_k, Cθ_k)``::

    P → nudo 1 ──Rθ1── nudo 2 ──Rθ2── … ── nudo n ──Rθn── ambiente
          │              │                    │
         Cθ1            Cθ2                  Cθn      (cada Cθ a ambiente)

``Rθ`` en K/W y ``Cθ`` en J/K. Con ``x = T − T_a`` el sistema es
``C·ẋ = −G·x + e₁·P`` con ``G`` tridiagonal simétrica definida positiva
(``G₁₁ = g₁``, ``G_kk = g_{k−1} + g_k``, ``G_{k,k+1} = −g_k``, ``g = 1/Rθ``).

La impedancia de punto motriz de la unión es
``Z(s) = e₁ᵀ(sC + G)⁻¹e₁ = Σ_i w_i/(s + λ_i)``, con ``λ_i`` los autovalores de
``S = C^{-1/2}·G·C^{-1/2}`` (todos reales y positivos: red RC pasiva) y
``w_i = q_i(1)²/Cθ1``. Eso es **exactamente** una red de Foster de ``n``
células ``R_i = w_i/λ_i``, ``τ_i = 1/λ_i``: misma respuesta en la unión, así que el
transitorio, los pulsos y el régimen periódico se calculan con la ruta de Foster
ya existente. Los autovalores se aíslan por bisección con la cuenta de Sturm
de la tridiagonal (cada uno con ~55 cifras) y el primer componente del autovector
por la recurrencia de tres términos.

Alcance: hasta 12 células; solo la unión como punto motriz (la impedancia de
transferencia a otros nudos no se calcula); potencia aplicada en el nudo 1.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

MAX_CELULAS = 12
_PREC = 70
_ITER = 400


def valida_cauer(red) -> list:
    """Lista ``[(Rθ, Cθ)]`` de ``Decimal`` positivos, con 1 a ``MAX_CELULAS`` células."""
    if not red:
        raise EntradaInvalida("Cauer vacío: da al menos una célula (Rθ, Cθ)")
    if len(red) > MAX_CELULAS:
        raise EntradaInvalida(f"Cauer de {len(red)} células: el máximo es {MAX_CELULAS}")
    out = []
    for i, par in enumerate(red, 1):
        try:
            r, c = par
        except (TypeError, ValueError):
            raise EntradaInvalida(f"célula {i}: se espera (Rθ en K/W, Cθ en J/K)") from None
        # un float entra por su texto: Decimal(0.4) arrastraría el error binario de 0.4
        r, c = (Decimal(x) if isinstance(x, (int, Decimal)) else Decimal(str(x)) for x in (r, c))
        if not (r.is_finite() and c.is_finite()) or r <= 0 or c <= 0:
            raise EntradaInvalida(f"célula {i}: Rθ y Cθ deben ser finitos y positivos")
        out.append((r, c))
    return out


def z_cadena(s: Decimal, red: list) -> Decimal:
    """``Z(s)`` real por fracción continua: ``1/(sC1 + 1/(R1 + 1/(sC2 + … 1/(… + Rn))))``."""
    acum = None
    for r, c in reversed(red):
        rama = r if acum is None else r + acum          # R_k + (resto visto desde el nudo k+1)
        y = s * c + 1 / rama                            # admitancia del nudo k
        acum = 1 / y
    return acum


def _tridiagonal(red: list) -> tuple:
    g = [1 / r for r, _ in red]
    n = len(red)
    d, e = [], []
    for k in range(n):
        gk_1 = g[k - 1] if k > 0 else Decimal(0)
        d.append((gk_1 + g[k]) / red[k][1])
        if k < n - 1:
            e.append(-g[k] / (red[k][1] * red[k + 1][1]).sqrt())
    return d, e


def _menores_que(x: Decimal, d: list, e: list) -> int:
    """Cuenta de Sturm: autovalores de ``S`` estrictamente menores que ``x``."""
    cuenta = 0
    p = d[0] - x
    if p < 0:
        cuenta += 1
    for k in range(1, len(d)):
        if p == 0:
            p = Decimal("1e-60")
        p = d[k] - x - e[k - 1] ** 2 / p
        if p < 0:
            cuenta += 1
    return cuenta


def autovalores(red: list) -> list:
    """Autovalores ``λ_1 < … < λ_n`` de ``S`` (bisección con la cuenta de Sturm)."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = _PREC
        return _autovalores(red)


def _autovalores(red: list) -> list:
    d, e = _tridiagonal(red)
    n = len(d)
    cota = max(d[k] + (abs(e[k - 1]) if k > 0 else 0) + (abs(e[k]) if k < n - 1 else 0)
               for k in range(n))
    out = []
    for j in range(1, n + 1):
        lo, hi = Decimal(0), cota * 2
        for _ in range(_ITER):
            mid = (lo + hi) / 2
            if _menores_que(mid, d, e) >= j:
                hi = mid
            else:
                lo = mid
            if hi - lo <= hi * Decimal("1e-60"):
                break
        out.append((lo + hi) / 2)
    return out


def _peso_primero(lam: Decimal, d: list, e: list) -> tuple:
    """``q(1)²`` del autovector unitario de ``S`` para ``λ`` y el residuo de la última ecuación."""
    v = [Decimal(1)]
    if len(d) > 1:
        v.append(-(d[0] - lam) / e[0])
        for k in range(1, len(d) - 1):
            v.append(-((d[k] - lam) * v[k] + e[k - 1] * v[k - 1]) / e[k])
    norma2 = sum((x * x for x in v), Decimal(0))
    ultimo = (d[-1] - lam) * v[-1] + (e[-1] * v[-2] if len(d) > 1 else 0)
    # escala: el tamaño de los sumandos de la ecuación (no de su diferencia, que debe ser ~0)
    escala = abs(d[-1] * v[-1]) + (abs(e[-1] * v[-2]) if len(d) > 1 else Decimal(0))
    return 1 / norma2, abs(ultimo) / escala


def cauer_a_foster(red) -> tuple:
    """``(foster, comprobaciones)``: ``[(R_i, τ_i)]`` por ``τ`` decreciente y su contraste.

    ``comprobaciones`` = ``{"suma_R": …, "rth_total": …, "residuo_autovector": …,
    "desviacion_z": …}``: la suma de las ``R_i`` debe ser ``ΣRθ`` (régimen), los
    autovectores deben cerrar su última ecuación y ``Z(s)`` de la fracción continua
    debe coincidir con la suma de Foster en varios ``s`` reales.
    """
    from decimal import localcontext
    red = valida_cauer(red)
    with localcontext() as ctx:
        ctx.prec = _PREC
        d, e = _tridiagonal(red)
        lams = autovalores(red)
        c1 = red[0][1]
        foster, peor_res = [], Decimal(0)
        for lam in lams:
            q2, res = _peso_primero(lam, d, e)
            peor_res = max(peor_res, res)
            w = q2 / c1
            foster.append((w / lam, 1 / lam))
        foster.sort(key=lambda p: -p[1])
        rth = sum((r for r, _ in red), Decimal(0))
        suma = sum((r for r, _ in foster), Decimal(0))
        desv = Decimal(0)
        tau_min, tau_max = min(t for _, t in foster), max(t for _, t in foster)
        for s in (Decimal(0), 1 / tau_max / 3, 1 / tau_max, 1 / tau_min, 5 / tau_min):
            zf = sum((r / (1 + s * t) for r, t in foster), Decimal(0))
            zc = z_cadena(s, red)
            desv = max(desv, abs(zf - zc) / zc)
        comp = {"suma_R": suma, "rth_total": rth, "residuo_autovector": peor_res,
                "desviacion_z": desv}
    return foster, comp


__all__ = ["MAX_CELULAS", "autovalores", "cauer_a_foster", "valida_cauer", "z_cadena"]
