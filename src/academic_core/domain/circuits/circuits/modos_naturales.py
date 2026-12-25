# SPDX-License-Identifier: MIT
"""Los modos naturales de un circuito con condensadores y bobinas: cuánto tarda y con qué periodo oscila.

Con las fuentes a cero, si cada C se cambia por la corriente que absorbe ``C·v'`` y cada L por la tensión
``L·i'``, la red resistiva que queda da los estados a partir de sus derivadas: ``z = T·z'``. Los valores
propios ``λ`` de ``T`` son ``1/s``: ``τ = −1/Re(s)`` y ``periodo = 2π/|Im(s)|``. Se resuelve una vez por
estado con el motor rápido, sin invertir nada más. Si esa red no tiene solución única se mira en ``s = σ``. Con diodos o transistores se linealiza en el punto de
trabajo: vale para elegir la ventana de una simulación, no como resultado.
"""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.circuit import Circuit

MAX_ESTADOS = 24


def _caracteristico(t: list) -> list:
    """Coeficientes de det(λI − T), por Faddeev–LeVerrier."""
    n = len(t)
    m = [[0.0] * n for _ in range(n)]
    c = [1.0]
    for k in range(1, n + 1):
        m = [[sum(t[i][p] * m[p][j] for p in range(n)) + (c[-1] if i == j else 0.0) for j in range(n)] for i in range(n)]
        c.append(-sum(t[i][p] * m[p][i] for i in range(n) for p in range(n)) / k)
    return c


def _raices(c: list) -> list:
    """Raíces por Durand–Kerner (grado pequeño y coeficientes ya escalados)."""
    n = len(c) - 1
    z = [(0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(500):
        cambio = 0.0
        for i in range(n):
            p = 0j
            for a in c:
                p = p * z[i] + a
            q = 1 + 0j
            for j in range(n):
                if j != i:
                    q *= z[i] - z[j]
            d = p / q if q else 1e-6
            z[i] -= d
            cambio = max(cambio, abs(d))
        if cambio < 1e-14:
            break
    return z


def _lentos(sis, estados: list, filas: list, sigma: float) -> list[complex]:
    """Las frecuencias naturales, resolviendo la red en ``s = sigma``; con ``sigma = 0`` es la red de continua.

    En ``s = σ`` cada C lleva al lado una conductancia ``σC`` y cada L una resistencia en serie ``σL``, así que la red
    tiene solución aunque en continua no la tenga (bobinas en paralelo, un nudo que solo tiene condensadores). Los
    valores propios pasan a ser ``1/(σ − s)``."""
    from academic_core.domain.circuits.mna import rapido as R
    filas = [dict(f) for f in filas]
    for tipo, a, b, valor in estados:
        if tipo == "L":
            filas[a][a] = filas[a].get(a, 0) - sigma * valor
            continue
        for p, q in ((a, b), (b, a)):
            if p is not None:
                filas[p][p] = filas[p].get(p, 0) + sigma * valor
                if q is not None:
                    filas[p][q] = filas[p].get(q, 0) - sigma * valor
    lu = R.factoriza(filas)
    columnas = []
    for tipo, a, b, valor in estados:
        f = [0.0] * sis.n
        if tipo == "C":
            if a is not None:
                f[a] -= valor
            if b is not None:
                f[b] += valor
        else:
            f[a] += valor
        x = lu.resuelve(f)
        columnas.append([((x[p] if p is not None else 0) - (x[q] if q is not None else 0)).real if t == "C" else complex(x[p]).real
                         for t, p, q, _v in estados])
    # las unidades de los estados son dispares (V y A): se equilibra con la energía, que no cambia los valores propios
    peso = [math.sqrt(v) for _t, _a, _b, v in estados]
    t = [[columnas[j][i] * peso[i] / peso[j] for j in range(len(estados))] for i in range(len(estados))]
    escala = max(sum(abs(v) for v in fila) for fila in t)
    if not escala or not math.isfinite(escala):
        return []
    raices = _raices(_caracteristico([[v / escala for v in fila] for fila in t]))
    vivas = [r * escala for r in raices if abs(r) > 1e-9]
    # con desplazamiento, lo que no se mueve nunca (la corriente que da vueltas entre dos bobinas) sale como s ≈ 0: no es un modo que ver
    return sorted((z for z in (sigma + 1 / r for r in vivas) if not sigma or abs(z) > 1e-6 * sigma), key=abs)


def modos(circuito: Circuit) -> list[complex]:
    """Las frecuencias naturales ``s`` (rad/s), de la más lenta a la más rápida; ``[]`` si no se pueden sacar.

    Las que valen cero (carga o flujo que se queda como estaba) no se cuentan."""
    from academic_core.domain.circuits.mna import rapido as R
    sis = R.ensambla(circuito)
    estados = [("C", i1, i2, c) for _r, i1, i2, c in sis.caps] + [("L", k, None, l) for _r, k, l in sis.bobs]
    if not estados or len(estados) > MAX_ESTADOS:
        return []
    try:
        filas = R.matriz_ac(sis, 1e-12, R.op(sis) if sis.dispositivos else None)
    except R.SingularRapido:
        return []
    try:
        return _lentos(sis, estados, filas, 0.0)
    except R.SingularRapido:
        pass
    # en continua no tiene solución única: se mira en una escala de tiempo cualquiera y se repite en la suya
    sigma = 1e6
    for _ in range(6):
        try:
            found = _lentos(sis, estados, filas, sigma)
        except R.SingularRapido:
            return []
        if not found:
            sigma *= 1e-5
            continue
        mejor = abs(found[0])
        if 0.1 < mejor / sigma < 10:
            return found
        sigma = mejor
    return found


def duracion(circuito: Circuit) -> tuple[float, float]:
    """``(τ más lenta, periodo de oscilación más lento)`` en segundos; 0 donde no hay."""
    s = modos(circuito)
    lenta = max((-1 / z.real for z in s if z.real < -1e-9 * abs(z)), default=0.0)
    vaiven = max((2 * cmath.pi / abs(z.imag) for z in s if abs(z.imag) > 1e-6 * abs(z)), default=0.0)
    return lenta, vaiven


__all__ = ["duracion", "modos"]
