# SPDX-License-Identifier: MIT
"""Sumatorios, mochila y cambio de monedas, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: cerrar_sumatorio, mochila, cambio_monedas.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.discreta_base import _Q, _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


def cerrar_sumatorio(tipo: str, n, trace: Trace | None = None, **kw) -> dict:
    """Cerradas exactas + dominante. Aritmética y cuadrados de 1 a n;
    geométrica de 0 a n (n+1 términos), o los n primeros si se da a1."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.sumatorio", "fórmula cerrada exacta según la progresión",
                 why="contar lleva al sumatorio y cerrarlo da el dominante "
                     "para la cota (§4.8)")
    n = int(_Q(n))
    if n < 0:
        raise _error("BAD_INPUT", "n ≥ 0")
    if tipo == "aritmetica":
        a1, d = _Q(kw.get("a1", 1)), _Q(kw.get("d", 1))
        tot = Fraction(n) * (2 * a1 + (n - 1) * d) / 2
        num = sum(a1 + (k - 1) * d for k in range(1, n + 1))
        dom = "Θ(n²)" if d != 0 else "Θ(n)"
    elif tipo == "geometrica":
        r = _Q(kw.get("r", 2))
        if kw.get("a1") is not None:                        # con primer término, los n primeros: a₁ + a₁r + … + a₁rⁿ⁻¹
            a1 = _Q(kw["a1"])
            tot = n * a1 if r == 1 else a1 * (r**n - 1) / (r - 1)
            num = sum(a1 * r**k for k in range(n))
        elif r == 1:
            tot = Fraction(n + 1)
        else:
            tot = (r ** (n + 1) - 1) / (r - 1)
        if kw.get("a1") is None:
            num = sum(r ** k for k in range(n + 1))
        dom = f"Θ({r}ⁿ)" if r != 1 else "Θ(n)"
    elif tipo == "cuadrados":
        tot = Fraction(n) * (n + 1) * (2 * n + 1) / 6
        num = sum(Fraction(k * k) for k in range(1, n + 1))
        dom = "Θ(n³)"
    else:
        raise _error("BAD_INPUT", "suma aritmetica, geometrica o cuadrados")
    if num != tot:
        raise _error("DISCREPANT", "la cerrada no suma lo mismo")
    trace.verificacion("sen.sumatorio_suma", f"Σ = {tot} por suma directa")
    return {"suma": tot, "dominante": dom}


# ---------------------------------------------------------------------------
# mochila y cambio (PD exacta frente a voraz y fuerza bruta)
# ---------------------------------------------------------------------------

def mochila(pesos: list, valores: list, cap: int,
            trace: Trace | None = None) -> dict:
    """Mochila 0/1 por PD con tabla; fuerza bruta de 2ᴺ como segundo camino."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.mochila", "tabla PD por objetos y capacidad; 2ᴺ por "
                 "fuerza bruta comprueba",
                 why="N pequeño: la fuerza bruta es el oráculo exacto de la PD")
    ws = [int(_Q(w)) for w in pesos]
    vs = [_Q(v) for v in valores]
    cap = int(_Q(cap))
    if not (ws and len(ws) == len(vs) and cap >= 0):
        raise _error("BAD_INPUT", "listas no vacías de igual longitud y cap ≥ 0")
    N = len(ws)
    if N > 20:
        raise _no("N > 20: sin fuerza bruta de 2ᴺ (se dice)")
    dp = [[Fraction(0)] * (cap + 1) for _ in range(N + 1)]
    for i in range(1, N + 1):
        for c in range(cap + 1):
            dp[i][c] = dp[i - 1][c]
            if ws[i - 1] <= c:
                dp[i][c] = max(dp[i][c], dp[i - 1][c - ws[i - 1]] + vs[i - 1])
    mejor = max(sum(vs[i] for i in range(N) if (k >> i) & 1)
                if sum(ws[i] for i in range(N) if (k >> i) & 1) <= cap
                else Fraction(-1) for k in range(2 ** N))
    if dp[N][cap] != mejor:
        raise _error("DISCREPANT", "PD y fuerza bruta difieren")
    trace.verificacion("sen.mochila_fb", f"óptimo {dp[N][cap]} por los dos caminos")
    return {"optimo": dp[N][cap]}


def cambio_monedas(cantidad: int, sistema: list,
                   trace: Trace | None = None) -> dict:
    """Voraz frente a PD: óptimo solo con el sistema del euro (se avisa)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cambio", "voraz (la mayor primero) frente a PD exacta",
                 why="el voraz solo es óptimo con sistemas canónicos como el "
                     "euro: la PD decide (§4.8)")
    C = int(_Q(cantidad))
    S = sorted((int(_Q(m)) for m in sistema), reverse=True)
    if not (C >= 0 and S and S[-1] >= 1):
        raise _error("BAD_INPUT", "cantidad ≥ 0 y monedas de valor positivo")
    vor, resto = [], C
    for m in S:
        while resto >= m:
            vor.append(m)
            resto -= m
    INF = 10 ** 18
    dp = [0] + [INF] * C
    for c in range(1, C + 1):
        dp[c] = min((dp[c - m] + 1 for m in S if m <= c), default=INF)
    trace.hipotesis("sen.cambio_sistema", "sistema declarado: "
                    + ", ".join(str(m) for m in sorted(S)),
                    "óptimo solo si es canónico (euro: sí)")
    if dp[C] >= INF:
        trace.verificacion("sen.cambio_imposible", f"ninguna combinación de esas monedas suma {C}")
        return {"voraz": None, "optimo_pd": None, "monedas": None}
    monedas, c = [], C                                          # cuáles son: se deshace el camino
    while c:
        m = next(m for m in S if m <= c and dp[c - m] == dp[c] - 1)
        monedas.append(m)
        c -= m
    if resto:
        trace.aviso("sen.cambio_voraz_atascada", f"cogiendo siempre la mayor quedan {resto} sin devolver")
        return {"voraz": None, "optimo_pd": dp[C], "monedas": monedas}
    # segundo camino: la voraz suma la cantidad y la PD nunca usa más monedas
    if sum(vor) != C or dp[C] > len(vor):
        raise _error("DISCREPANT", "la voraz no suma la cantidad o la PD empeora")
    if dp[C] < len(vor):
        trace.aviso("sen.cambio_no_canonico",
                    f"sistema no canónico: la voraz usa {len(vor)} monedas y el óptimo {dp[C]}")
    trace.verificacion("sen.cambio_pd",
                       f"voraz {len(vor)} monedas; PD {dp[C]} monedas")
    return {"voraz": vor, "optimo_pd": dp[C], "monedas": monedas}
