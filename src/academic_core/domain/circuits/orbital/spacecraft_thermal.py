"""Redes térmicas nodales en transitorio y estacionario (Decimal).

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _dec, _fail, _pos


def _thermal_links(links, n_nodes):
    out = []
    for i, j, g in links:
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int):
            raise _fail(ControlStatus.INVALID, "enlaces: índices enteros de nodo")
        if not (0 <= i < n_nodes and 0 <= j < n_nodes) or i == j:
            raise _fail(ControlStatus.INVALID, "enlaces: nodo fuera de rango o autorreferencia")
        out.append((i, j, _pos(g, "conductancia")))
    return out

def _thermal_boundaries(boundaries, n_nodes):
    out = []
    for node, g, t_fixed in boundaries:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, "fronteras: nodo fuera de rango")
        out.append((node, _pos(g, "conductancia de frontera"), _dec(t_fixed, "T frontera")))
    return out

@dataclass(frozen=True)
class ThermalNetworkResult:
    final_temperatures_k: tuple
    steps: int

def thermal_node_network_transient(*, node_heat_capacities_j_k: tuple, links: tuple,
                                   boundaries: tuple, external_power_w: tuple,
                                   temperatures0_k: tuple, duration_s: object,
                                   step_s: object) -> ThermalNetworkResult:
    """Transitorio de red térmica de nodos concentrados: cada nodo intercambia
    por conducción con sus vecinos y con fronteras a T fija, más potencia
    externa constante por nodo. RK4 Decimal con el paso dado (capacidad como
    dato; la estabilidad exige paso acorde a C/g, no se adapta solo)."""
    caps = [_pos(c, "capacidad térmica") for c in node_heat_capacities_j_k]
    n = len(caps)
    if n == 0:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un nodo")
    ext = [_dec(p, "potencia externa") for p in external_power_w]
    temps = [_dec(t, "temperatura inicial") for t in temperatures0_k]
    if len(ext) != n or len(temps) != n:
        raise _fail(ControlStatus.INVALID, "una potencia y una T0 por nodo")
    lk = _thermal_links(links, n)
    bd = _thermal_boundaries(boundaries, n)
    duration = _dec(duration_s, "duración")
    if duration < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0")
    step = _pos(step_s, "paso")
    ctx = make_context()
    n_steps = int(ctx.divide(duration, step).to_integral_value(rounding="ROUND_CEILING")) \
        if duration > 0 else 0
    if n_steps > 200_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos térmicos")
    h = ctx.divide(duration, n_steps) if n_steps else Decimal(0)

    def deriv(state):
        out = []
        for i in range(n):
            q = ext[i]
            for a, b, g in lk:
                if a == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(state[b], state[a])))
                elif b == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(state[a], state[b])))
            for node, g, t_fixed in bd:
                if node == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(t_fixed, state[i])))
            out.append(ctx.divide(q, caps[i]))
        return out

    state = list(temps)
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.divide(h, 2), k1[i])) for i in range(n)]
        k2 = deriv(s2)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.divide(h, 2), k2[i])) for i in range(n)]
        k3 = deriv(s3)
        s4 = [ctx.add(state[i], ctx.multiply(h, k3[i])) for i in range(n)]
        k4 = deriv(s4)
        state = [ctx.add(state[i], ctx.multiply(
            ctx.divide(ctx.add(ctx.add(k1[i], ctx.multiply(2, k2[i])),
                               ctx.add(ctx.multiply(2, k3[i]), k4[i])), 6), h))
            for i in range(n)]
    return ThermalNetworkResult(tuple(state), n_steps)

@dataclass(frozen=True)
class ThermalSteadyResult:
    temperatures_k: tuple

def _solve_decimal(matrix, rhs):
    ctx = make_context()
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "sistema térmico singular (sin referencia a frontera)")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [ctx.divide(v, pv) for v in aug[col]]
        for row in range(n):
            if row != col and aug[row][col] != 0:
                factor = aug[row][col]
                aug[row] = [ctx.subtract(aug[row][j], ctx.multiply(factor, aug[col][j]))
                            for j in range(n + 1)]
    return [aug[i][n] for i in range(n)]

def thermal_node_network_steady_state(*, num_nodes: int, links: tuple, boundaries: tuple,
                                      external_power_w: tuple) -> ThermalSteadyResult:
    """Estacionario de la red térmica: A·T = P + Σ g·T_frontera. Singular sin
    ninguna frontera (la red flota): UNSUPPORTED, no se inventa referencia."""
    if isinstance(num_nodes, bool) or not isinstance(num_nodes, int) or num_nodes < 1:
        raise _fail(ControlStatus.INVALID, "num_nodes: entero >= 1")
    n = num_nodes
    ext = [_dec(p, "potencia externa") for p in external_power_w]
    if len(ext) != n:
        raise _fail(ControlStatus.INVALID, "una potencia externa por nodo")
    lk = _thermal_links(links, n)
    bd = _thermal_boundaries(boundaries, n)
    ctx = make_context()
    a_mat = [[Decimal(0)] * n for _ in range(n)]
    rhs = list(ext)
    for i, j, g in lk:
        a_mat[i][i] = ctx.add(a_mat[i][i], g)
        a_mat[j][j] = ctx.add(a_mat[j][j], g)
        a_mat[i][j] = ctx.subtract(a_mat[i][j], g)
        a_mat[j][i] = ctx.subtract(a_mat[j][i], g)
    for node, g, t_fixed in bd:
        a_mat[node][node] = ctx.add(a_mat[node][node], g)
        rhs[node] = ctx.add(rhs[node], ctx.multiply(g, t_fixed))
    return ThermalSteadyResult(tuple(_solve_decimal(a_mat, rhs)))
