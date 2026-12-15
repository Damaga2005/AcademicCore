"""FEM termico: barras, placas 2D estacionarias y transitorias.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import math
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import make_context
from dataclasses import dataclass
from decimal import Decimal
from .fem_solids import _solve_linear_float
from .orbit_common import _D, _dec, _fail, _nonneg, _pos, _solve
from .orbit_perturbations import _steps_for
def _table_interp(pairs, x, label, status, mode="clamp"):
    # Fuera de rango según mode: "clamp" satura en el extremo (defecto;
    # el Picard puede iterar desde fuera de la tabla), "linear" prolonga
    # el segmento extremo y "error" lanza con `status`.
    if x <= pairs[0][0]:
        if mode == "linear" and len(pairs) > 1 and x < pairs[0][0]:
            (t0, h0), (t1, h1) = pairs[0], pairs[1]
            return h0 + (h1 - h0) * (x - t0) / (t1 - t0)
        if mode == "error" and x < pairs[0][0]:
            raise _fail(status, f"{label}: T fuera de la tabla")
        return pairs[0][1]
    if x >= pairs[-1][0]:
        if mode == "linear" and len(pairs) > 1 and x > pairs[-1][0]:
            (t0, h0), (t1, h1) = pairs[-2], pairs[-1]
            return h1 + (h1 - h0) * (x - t1) / (t1 - t0)
        if mode == "error" and x > pairs[-1][0]:
            raise _fail(status, f"{label}: T fuera de la tabla")
        return pairs[-1][1]
    for (t0, h0), (t1, h1) in zip(pairs, pairs[1:]):
        if t0 <= x <= t1:
            return h0 + (h1 - h0) * (x - t0) / (t1 - t0)
    return pairs[-1][1]


def _parse_tempdep(raw, t_ref, label):
    """Modelo de coeficiente dependiente de T (AE-THM-001, capa 284): escalar
    -> ("power", exp) como antes; tupla de pares (T, coef) -> ("table", pares
    normalizados por el valor en T_ref) con interpolación lineal. INVALID si
    la tabla tiene <2 nodos, T no creciente o T_ref fuera de rango."""
    if raw is None:
        return ("power", 0.0)
    if isinstance(raw, (tuple, list)):
        mode_str = "clamp"
        if len(raw) == 3 and isinstance(raw[0], str):
            if raw[0] != "table" or raw[2] not in ("clamp", "linear", "error"):
                raise _fail(ControlStatus.INVALID, f"{label}: modo tabular clamp/linear/error")
            mode_str = raw[2]
            raw = raw[1]
        pairs = []
        for pr in raw:
            try:
                tt, hh = pr
            except (TypeError, ValueError):
                raise _fail(ControlStatus.INVALID, f"{label}: tabla (T, coeficiente)")
            pairs.append((float(_dec(tt, "T tabla")),
                          float(_nonneg(hh, "coeficiente tabla"))))
        if len(pairs) < 2:
            raise _fail(ControlStatus.INVALID, f"{label}: tabla de 2+ nodos")
        pairs.sort()
        if any(pairs[i][0] >= pairs[i + 1][0] for i in range(len(pairs) - 1)):
            raise _fail(ControlStatus.INVALID, f"{label}: T de tabla estrictamente creciente")
        if not (pairs[0][0] <= float(t_ref) <= pairs[-1][0]):
            raise _fail(ControlStatus.INVALID, f"{label}: Tref fuera de la tabla")
        denom = _table_interp(pairs, float(t_ref), label, ControlStatus.INVALID)
        if denom <= 0:
            raise _fail(ControlStatus.INVALID, f"{label}: coeficiente en Tref debe ser > 0")
        return ("table", tuple((tt, hh / denom) for tt, hh in pairs), mode_str)
    return ("power", float(_nonneg(raw, label)))


def _tempdep_factor(mode, temp, t_ref):
    kind, val = mode[0], mode[1]
    if kind == "power":
        return (max(temp, 0.0) / t_ref) ** val if val > 0 else 1.0
    mode_str = mode[2] if len(mode) > 2 else "clamp"
    return _table_interp(val, temp, "coeficiente tabular",
                         ControlStatus.UNSUPPORTED, mode_str)


def _is_tempdep(mode):
    return mode[0] == "table" or mode[1] > 0




@dataclass(frozen=True)
class FemThermalResult:
    temperatures_k: tuple
    element_heat_flux_w_m2: tuple

def fem_thermal_bar_1d(*, elements: tuple, nodal_heat_sources_w: tuple,
                       fixed_temperatures_k: tuple = (),
                       convection_bc: tuple = ()) -> FemThermalResult:
    """FEM de conducción térmica estacionaria 1D (barra axial).

    Elementos (k_W_mK, A_m2, L_m) entre nodos consecutivos. Fuentes de calor nodales
    en W (positivas entrando). ``fixed_temperatures_k``: pares (nodo, T). BC de
    convección: ternas (nodo, hA_W_K, T_inf) que añaden hA·T al sistema y hA·T_inf
    al lado derecho. Flujos por elemento q'' = −k·dT/dx (constante por elemento)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_heat_sources_w) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuente de calor por nodo")
    ctx = make_context()
    elems = [(_pos(k, "k"), _pos(a, "A"), _pos(l, "L")) for k, a, l in elements]
    sources = [_dec(q, "fuente de calor") for q in nodal_heat_sources_w]
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    ks = []
    for idx, (k_cond, area, length) in enumerate(elems):
        g = ctx.divide(ctx.multiply(k_cond, area), length)
        ks.append(g)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], g)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], g)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], g)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], g)
    rhs = list(sources)
    for node, ha_raw, t_inf_raw in convection_bc:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {node}")
        ha = _nonneg(ha_raw, "hA")
        t_inf = _dec(t_inf_raw, "T_inf")
        stiff[node][node] = ctx.add(stiff[node][node], ha)
        rhs[node] = ctx.add(rhs[node], ctx.multiply(ha, t_inf))
    temps = [_D(0)] * n_nodes
    fixed = {}
    for node, t_raw in fixed_temperatures_k:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed[node] = _dec(t_raw, "temperatura fija")
    for node, val in fixed.items():
        temps[node] = val
    free = [i for i in range(n_nodes) if i not in fixed]
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        adj_rhs = []
        for i in free:
            adj = rhs[i]
            for j, val in fixed.items():
                adj = ctx.subtract(adj, ctx.multiply(stiff[i][j], val))
            adj_rhs.append(adj)
        sol = _solve(sub, adj_rhs, ctx)
        for node, val in zip(free, sol):
            temps[node] = val
    fluxes = []
    for idx, (k_cond, _area, length) in enumerate(elems):
        grad = ctx.divide(ctx.subtract(temps[idx + 1], temps[idx]), length)
        fluxes.append(ctx.minus(ctx.multiply(k_cond, grad)))
    return FemThermalResult(tuple(temps), tuple(fluxes))

@dataclass(frozen=True)
class FemThermalPlate2dResult:
    temperatures_k: tuple
    dirichlet_reactions_w: tuple
    total_generated_w: float
    total_reaction_w: float

def _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol):
    """Ensambla rigidez Q4 y carga por generación uniforme (float)."""
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    stiff = [[0.0] * n_nodes for _ in range(n_nodes)]
    load = [0.0] * n_nodes
    a2, b2 = dx * dx, dy * dy
    s_sum = a2 + b2
    factor = kcond * thick / (6.0 * dx * dy)
    ke = [[factor * 2.0 * s_sum, factor * (a2 - 2.0 * b2),
           -factor * s_sum, factor * (b2 - 2.0 * a2)],
          [factor * (a2 - 2.0 * b2), factor * 2.0 * s_sum,
           factor * (b2 - 2.0 * a2), -factor * s_sum],
          [-factor * s_sum, factor * (b2 - 2.0 * a2),
           factor * 2.0 * s_sum, factor * (a2 - 2.0 * b2)],
          [factor * (b2 - 2.0 * a2), -factor * s_sum,
           factor * (a2 - 2.0 * b2), factor * 2.0 * s_sum]]
    elem_load = qvol * thick * dx * dy / 4.0
    for j in range(ny):
        for i in range(nx):
            nodes = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            for a in range(4):
                load[nodes[a]] += elem_load
                for b in range(4):
                    stiff[nodes[a]][nodes[b]] += ke[a][b]
    return stiff, load

def fem_thermal_plate_2d(*, nx: int, ny: int, dx_m: object, dy_m: object,
                         conductivity_w_mk: object, thickness_m: object,
                         dirichlet_temperatures_k: tuple = (),
                         volumetric_heat_w_m3: object = 0,
                         convection_bc: tuple = (),
                         radiation_bc: tuple = (),
                         edge_convection_bc: tuple = (),
                         edge_radiation_bc: tuple = ()
                         ) -> FemThermalPlate2dResult:
    """FEM térmico 2D estacionario de placa con elementos Q4 bilineales
    en malla rectangular (float declarado, como el FEM de viga del
    módulo): conducción k·∇²T + q''' = 0 con T de Dirichlet en nodos
    dados (i, j, T) y lados libres adiabáticos; conductividad y espesor
    uniformes. Devuelve temperaturas por filas (j) y reacciones en los
    nodos de Dirichlet. Acotado a nx, ny ≤ 20 (sistema denso)."""
    if isinstance(nx, bool) or not isinstance(nx, int) or not 1 <= nx <= 20:
        raise _fail(ControlStatus.INVALID, "nx: entero en [1, 20]")
    if isinstance(ny, bool) or not isinstance(ny, int) or not 1 <= ny <= 20:
        raise _fail(ControlStatus.INVALID, "ny: entero en [1, 20]")
    dx = float(_pos(dx_m, "paso x"))
    dy = float(_pos(dy_m, "paso y"))
    kcond = float(_pos(conductivity_w_mk, "conductividad"))
    thick = float(_pos(thickness_m, "espesor"))
    qvol = float(_dec(volumetric_heat_w_m3, "generación volumétrica"))
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    fixed = {}
    for entry in dirichlet_temperatures_k:
        try:
            i, j, t_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "Dirichlet: tupla (i, j, T)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo Dirichlet fuera de rango: {entry!r}")
        if nid(i, j) in fixed:
            raise _fail(ControlStatus.INVALID, f"nodo Dirichlet duplicado: {entry!r}")
        fixed[nid(i, j)] = float(_dec(t_raw, "temperatura Dirichlet"))
    stiff, load = _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol)

    def _node_area(i, j):
        return dx * (0.5 if i in (0, nx) else 1.0) \
            * dy * (0.5 if j in (0, ny) else 1.0)

    sigma_rad = 5.670374419e-8  # W/m²K⁴ (constante SI exacta)
    seen_cv = set()
    for entry in convection_bc:
        try:
            i, j, h_raw, tinf_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "convección: tupla (i, j, h, Tinf)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {entry!r}")
        if nid(i, j) in seen_cv:
            raise _fail(ControlStatus.INVALID, f"nodo de convección duplicado: {entry!r}")
        seen_cv.add(nid(i, j))
        h_conv = float(_nonneg(h_raw, "h de convección"))
        tinf = float(_dec(tinf_raw, "Tinf de convección"))
        area_n = _node_area(i, j)
        stiff[nid(i, j)][nid(i, j)] += h_conv * area_n
        load[nid(i, j)] += h_conv * area_n * tinf
    radiation = {}
    for entry in radiation_bc:
        try:
            i, j, eps_raw, tsur_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "radiación: tupla (i, j, ε, Tsur)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de radiación fuera de rango: {entry!r}")
        if nid(i, j) in radiation:
            raise _fail(ControlStatus.INVALID, f"nodo de radiación duplicado: {entry!r}")
        eps = float(_dec(eps_raw, "emisividad"))
        tsur = float(_dec(tsur_raw, "T de alrededores"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID, "radiación: ε en [0,1] y Tsur >= 0")
        radiation[nid(i, j)] = (eps, tsur, _node_area(i, j))
    # BC laterales continuas por arista (capa 106): segmentos de borde
    # con matriz consistente (h·L·t/6)[[2,1],[1,2]] y carga h·L·t·Tinf/2.
    def _edge_segments(edge_name):
        if edge_name == "left":
            return [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        if edge_name == "right":
            return [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        if edge_name == "bottom":
            return [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        if edge_name == "top":
            return [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")

    edge_rad_segments = []
    seen_edges = set()
    edge_conv_tempdep = []
    for entry in edge_convection_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento])")
        if len(_parts) == 3:
            edge_name, h_raw, tinf_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, h_raw, tinf_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, h_raw, tinf_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento[, exp]])")
        if edge_name in seen_edges:
            raise _fail(ControlStatus.INVALID,
                        f"arista de convección duplicada: {edge_name!r}")
        seen_edges.add(edge_name)
        h_conv = float(_nonneg(h_raw, "h lateral"))
        tinf = float(_dec(tinf_raw, "Tinf lateral"))
        segs_e = _edge_segments(edge_name)
        if coeffs_raw is None:
            coeffs_e = [h_conv] * len(segs_e)
        else:
            coeffs_e = [float(_nonneg(v, "h por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e):
                raise _fail(ControlStatus.INVALID,
                            "h por segmento: una por segmento de la arista")
        exp_e = _parse_tempdep(exp_raw, tinf, "exponente h(T)")
        if exp_e[0] == "power" and exp_e[1] > 0 and tinf <= 0:
            raise _fail(ControlStatus.INVALID, "h(T) requiere Tinf > 0")
        for (na, nb, seg_len), h_i in zip(segs_e, coeffs_e):
            if _is_tempdep(exp_e):
                edge_conv_tempdep.append((na, nb, seg_len, h_i, tinf, exp_e))
                continue
            factor = h_i * seg_len * thick / 6.0
            stiff[na][na] += 2.0 * factor
            stiff[nb][nb] += 2.0 * factor
            stiff[na][nb] += factor
            stiff[nb][na] += factor
            half_load = h_i * seg_len * thick * tinf / 2.0
            load[na] += half_load
            load[nb] += half_load
    for entry in edge_radiation_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento])")
        if len(_parts) == 3:
            edge_name, eps_raw, tsur_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, eps_raw, tsur_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, eps_raw, tsur_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento[, exp]])")
        if any(s[0] == edge_name for s in edge_rad_segments):
            raise _fail(ControlStatus.INVALID,
                        f"arista de radiación duplicada: {edge_name!r}")
        eps = float(_dec(eps_raw, "emisividad lateral"))
        tsur = float(_dec(tsur_raw, "T alrededores lateral"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: ε en [0,1] y Tsur >= 0")
        segs_e = _edge_segments(edge_name)
        if coeffs_raw is None:
            coeffs_e = [eps] * len(segs_e)
        else:
            coeffs_e = [float(_dec(v, "emisividad por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e) \
                    or any(not 0.0 <= v <= 1.0 for v in coeffs_e):
                raise _fail(ControlStatus.INVALID,
                            "ε por segmento: una por segmento en [0,1]")
        exp_e = _parse_tempdep(exp_raw, tsur, "exponente ε(T)")
        if exp_e[0] == "power" and exp_e[1] > 0 and tsur <= 0:
            raise _fail(ControlStatus.INVALID, "ε(T) requiere Tsur > 0")
        for (na, nb, seg_len), eps_i in zip(segs_e, coeffs_e):
            edge_rad_segments.append((edge_name, na, nb, seg_len, eps_i, tsur, exp_e))
    temps = [0.0] * n_nodes
    for node, val in fixed.items():
        temps[node] = val
    for node, (_eps, tsur, _area) in radiation.items():
        temps[node] = fixed.get(node, tsur)
    for _ename, na, nb, _seg_len, _eps_e, tsur_e, _exp_e in edge_rad_segments:
        temps[na] = fixed.get(na, tsur_e)
        temps[nb] = fixed.get(nb, tsur_e)
    for na, nb, _seg_len, _h_i, tinf_e, _exp_e in edge_conv_tempdep:
        temps[na] = fixed.get(na, tinf_e)
        temps[nb] = fixed.get(nb, tinf_e)
    free = [i for i in range(n_nodes) if i not in fixed]

    def _solve_linear_with(stiff_m, load_v):
        sub = [[stiff_m[i][j] for j in free] for i in free]
        rhs = []
        for i in free:
            adj = load_v[i]
            for j_node, val in fixed.items():
                adj -= stiff_m[i][j_node] * val
            rhs.append(adj)
        sol = _solve_linear_float(sub, rhs)
        for node, val in zip(free, sol):
            temps[node] = val

    if free and (radiation or edge_rad_segments or edge_conv_tempdep):
        converged = False
        for _it in range(100):
            stiff_r = [row[:] for row in stiff]
            load_r = list(load)
            for node, (eps, tsur, area_n) in radiation.items():
                tc = temps[node]
                h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
                stiff_r[node][node] += h_rad * area_n
                load_r[node] += h_rad * area_n * tsur
            for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments:
                t_mean = 0.5 * (temps[na] + temps[nb])
                h_rad_e = eps_e * sigma_rad * (t_mean + tsur_e) \
                    * (t_mean * t_mean + tsur_e * tsur_e)
                factor_e = h_rad_e * seg_len * thick / 6.0
                stiff_r[na][na] += 2.0 * factor_e
                stiff_r[nb][nb] += 2.0 * factor_e
                stiff_r[na][nb] += factor_e
                stiff_r[nb][na] += factor_e
                half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
                load_r[na] += half_load_e
                load_r[nb] += half_load_e
            for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep:
                tm = 0.5 * (temps[na] + temps[nb])
                h_t = h_i * _tempdep_factor(exp_e, tm, tinf_e)
                factor_t = h_t * seg_len * thick / 6.0
                stiff_r[na][na] += 2.0 * factor_t
                stiff_r[nb][nb] += 2.0 * factor_t
                stiff_r[na][nb] += factor_t
                stiff_r[nb][na] += factor_t
                half_load_t = h_t * seg_len * thick * tinf_e / 2.0
                load_r[na] += half_load_t
                load_r[nb] += half_load_t
            prev = list(temps)
            _solve_linear_with(stiff_r, load_r)
            if max(abs(temps[i] - prev[i]) for i in free) < 1e-10:
                converged = True
                break
        if not converged:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "radiación: Picard no converge en 100 iteraciones")
    elif free:
        _solve_linear_with(stiff, load)
    stiff_r = [row[:] for row in stiff]
    load_r = list(load)
    for node, (eps, tsur, area_n) in radiation.items():
        tc = temps[node]
        h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
        stiff_r[node][node] += h_rad * area_n
        load_r[node] += h_rad * area_n * tsur
    for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments:
        tm = 0.5 * (temps[na] + temps[nb])
        h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
        h_rad_e *= _tempdep_factor(exp_e, tm, tsur_e)
        factor_e = h_rad_e * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_e
        stiff_r[nb][nb] += 2.0 * factor_e
        stiff_r[na][nb] += factor_e
        stiff_r[nb][na] += factor_e
        half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
        load_r[na] += half_load_e
        load_r[nb] += half_load_e
    for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep:
        tm = 0.5 * (temps[na] + temps[nb])
        h_t = h_i * _tempdep_factor(exp_e, tm, tinf_e)
        factor_t = h_t * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_t
        stiff_r[nb][nb] += 2.0 * factor_t
        stiff_r[na][nb] += factor_t
        stiff_r[nb][na] += factor_t
        half_load_t = h_t * seg_len * thick * tinf_e / 2.0
        load_r[na] += half_load_t
        load_r[nb] += half_load_t
    reactions = []
    total_reaction = 0.0
    for node in sorted(fixed):
        r = sum(stiff_r[node][j] * temps[j] for j in range(n_nodes)) - load_r[node]
        reactions.append(((node % nxn, node // nxn), r))
        total_reaction += r
    total_generated = qvol * thick * (nx * dx) * (ny * dy)
    rows = tuple(tuple(temps[nid(i, j)] for i in range(nxn))
                 for j in range(nyn))
    return FemThermalPlate2dResult(rows, tuple(reactions), total_generated,
                                   total_reaction)

@dataclass(frozen=True)
class FemThermalPlate2dTransientResult:
    temperatures_k: tuple
    peak_temperatures_k: tuple
    steps_executed: int
    total_generated_w: float
    final_reactions_w: tuple
    total_final_reaction_w: float

def fem_thermal_plate_2d_transient(*, nx: int, ny: int, dx_m: object,
                                   dy_m: object, conductivity_w_mk: object,
                                   thickness_m: object,
                                   density_kg_m3: object,
                                   specific_heat_j_kg_k: object,
                                   initial_temperatures_k: tuple,
                                   dirichlet_temperatures_k: tuple = (),
                                   volumetric_heat_w_m3: object = 0,
                                   convection_bc: tuple = (),
                                   radiation_bc: tuple = (),
                                   edge_convection_bc: tuple = (),
                                   edge_radiation_bc: tuple = (),
                                   duration_s: object, step_s: object
                                   ) -> FemThermalPlate2dTransientResult:
    """Transitorio térmico 2D de placa Q4 (AE-THM-001, capa 88):
    backward Euler con masa concentrada diagonal (área nodal
    compartida), rigidez del estacionario `_thermal_plate2d_system`,
    Dirichlet constantes en el tiempo y paso ajustado a duration/n.
    Devuelve temperaturas finales, pico por nodo (incluye el inicial),
    pasos ejecutados y reacciones finales en Dirichlet."""
    if isinstance(nx, bool) or not isinstance(nx, int) or not 1 <= nx <= 20:
        raise _fail(ControlStatus.INVALID, "nx: entero en [1, 20]")
    if isinstance(ny, bool) or not isinstance(ny, int) or not 1 <= ny <= 20:
        raise _fail(ControlStatus.INVALID, "ny: entero en [1, 20]")
    dx = float(_pos(dx_m, "paso x"))
    dy = float(_pos(dy_m, "paso y"))
    kcond = float(_pos(conductivity_w_mk, "conductividad"))
    thick = float(_pos(thickness_m, "espesor"))
    rho = float(_pos(density_kg_m3, "densidad"))
    chet = float(_pos(specific_heat_j_kg_k, "calor específico"))
    qvol = float(_dec(volumetric_heat_w_m3, "generación volumétrica"))
    dur = float(_pos(duration_s, "duración"))
    dt_in = float(_pos(step_s, "paso de tiempo"))
    nxn, nyn = nx + 1, ny + 1
    n_nodes = nxn * nyn

    def nid(i, j):
        return j * nxn + i

    try:
        init_rows = tuple(tuple(row) for row in initial_temperatures_k)
    except TypeError:
        raise _fail(ControlStatus.INVALID, "temperaturas iniciales: filas")
    if len(init_rows) != nyn or any(len(r) != nxn for r in init_rows):
        raise _fail(ControlStatus.INVALID,
                    "temperaturas iniciales: forma (ny+1)x(nx+1)")
    temps = [float(_dec(v, "temperatura inicial"))
             for row in init_rows for v in row]
    fixed = {}
    for entry in dirichlet_temperatures_k:
        try:
            i, j, t_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "Dirichlet: tupla (i, j, T)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID,
                        f"nodo Dirichlet fuera de rango: {entry!r}")
        if nid(i, j) in fixed:
            raise _fail(ControlStatus.INVALID,
                        f"nodo Dirichlet duplicado: {entry!r}")
        fixed[nid(i, j)] = float(_dec(t_raw, "temperatura Dirichlet"))
    stiff, load = _thermal_plate2d_system(nx, ny, dx, dy, kcond, thick, qvol)
    edge_conv_tempdep_t = []

    def _node_area(i, j):
        return dx * (0.5 if i in (0, nx) else 1.0) \
            * dy * (0.5 if j in (0, ny) else 1.0)

    sigma_rad = 5.670374419e-8  # W/m²K⁴ (constante SI exacta)
    seen_cv = set()
    for entry in convection_bc:
        try:
            i, j, h_raw, tinf_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "convección: tupla (i, j, h, Tinf)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de convección fuera de rango: {entry!r}")
        if nid(i, j) in seen_cv:
            raise _fail(ControlStatus.INVALID, f"nodo de convección duplicado: {entry!r}")
        seen_cv.add(nid(i, j))
        h_conv = float(_nonneg(h_raw, "h de convección"))
        tinf = float(_dec(tinf_raw, "Tinf de convección"))
        area_n = _node_area(i, j)
        stiff[nid(i, j)][nid(i, j)] += h_conv * area_n
        load[nid(i, j)] += h_conv * area_n * tinf
    radiation = {}
    for entry in radiation_bc:
        try:
            i, j, eps_raw, tsur_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "radiación: tupla (i, j, ε, Tsur)")
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int) \
                or not (0 <= i <= nx and 0 <= j <= ny):
            raise _fail(ControlStatus.INVALID, f"nodo de radiación fuera de rango: {entry!r}")
        if nid(i, j) in radiation:
            raise _fail(ControlStatus.INVALID, f"nodo de radiación duplicado: {entry!r}")
        eps = float(_dec(eps_raw, "emisividad"))
        tsur = float(_dec(tsur_raw, "T de alrededores"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID, "radiación: ε en [0,1] y Tsur >= 0")
        radiation[nid(i, j)] = (eps, tsur, _node_area(i, j))
    for entry in edge_convection_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento])")
        if len(_parts) == 3:
            edge_name, h_raw, tinf_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, h_raw, tinf_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, h_raw, tinf_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "convección lateral: tupla (arista, h, Tinf[, h_por_segmento[, exp]])")
        h_conv = float(_nonneg(h_raw, "h lateral"))
        tinf = float(_dec(tinf_raw, "Tinf lateral"))
        if edge_name == "left":
            segs_e = [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        elif edge_name == "right":
            segs_e = [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        elif edge_name == "bottom":
            segs_e = [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        elif edge_name == "top":
            segs_e = [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        else:
            raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")
        if coeffs_raw is None:
            coeffs_e = [h_conv] * len(segs_e)
        else:
            coeffs_e = [float(_nonneg(v, "h por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e):
                raise _fail(ControlStatus.INVALID,
                            "h por segmento: una por segmento de la arista")
        exp_e = _parse_tempdep(exp_raw, tinf, "exponente h(T)")
        if exp_e[0] == "power" and exp_e[1] > 0 and tinf <= 0:
            raise _fail(ControlStatus.INVALID, "h(T) requiere Tinf > 0")
        for (na, nb, seg_len), h_i in zip(segs_e, coeffs_e):
            if _is_tempdep(exp_e):
                edge_conv_tempdep_t.append((na, nb, seg_len, h_i, tinf, exp_e))
                continue
            factor_e = h_i * seg_len * thick / 6.0
            stiff[na][na] += 2.0 * factor_e
            stiff[nb][nb] += 2.0 * factor_e
            stiff[na][nb] += factor_e
            stiff[nb][na] += factor_e
            half_load_e = h_i * seg_len * thick * tinf / 2.0
            load[na] += half_load_e
            load[nb] += half_load_e
    edge_rad_segments_t = []
    for entry in edge_radiation_bc:
        try:
            _parts = tuple(entry)
        except TypeError:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento])")
        if len(_parts) == 3:
            edge_name, eps_raw, tsur_raw = _parts
            coeffs_raw = None
            exp_raw = None
        elif len(_parts) == 4:
            edge_name, eps_raw, tsur_raw, coeffs_raw = _parts
            exp_raw = None
        elif len(_parts) == 5:
            edge_name, eps_raw, tsur_raw, coeffs_raw, exp_raw = _parts
        else:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: tupla (arista, ε, Tsur[, ε_por_segmento[, exp]])")
        if any(s[0] == edge_name for s in edge_rad_segments_t):
            raise _fail(ControlStatus.INVALID,
                        f"arista de radiación duplicada: {edge_name!r}")
        eps = float(_dec(eps_raw, "emisividad lateral"))
        tsur = float(_dec(tsur_raw, "T alrededores lateral"))
        if not 0.0 <= eps <= 1.0 or tsur < 0.0:
            raise _fail(ControlStatus.INVALID,
                        "radiación lateral: ε en [0,1] y Tsur >= 0")
        if edge_name == "left":
            segs_e = [(nid(0, j), nid(0, j + 1), dy) for j in range(ny)]
        elif edge_name == "right":
            segs_e = [(nid(nx, j), nid(nx, j + 1), dy) for j in range(ny)]
        elif edge_name == "bottom":
            segs_e = [(nid(i, 0), nid(i + 1, 0), dx) for i in range(nx)]
        elif edge_name == "top":
            segs_e = [(nid(i, ny), nid(i + 1, ny), dx) for i in range(nx)]
        else:
            raise _fail(ControlStatus.INVALID, f"arista desconocida: {edge_name!r}")
        if coeffs_raw is None:
            coeffs_e = [eps] * len(segs_e)
        else:
            coeffs_e = [float(_dec(v, "emisividad por segmento"))
                        for v in tuple(coeffs_raw)]
            if len(coeffs_e) != len(segs_e) \
                    or any(not 0.0 <= v <= 1.0 for v in coeffs_e):
                raise _fail(ControlStatus.INVALID,
                            "ε por segmento: una por segmento en [0,1]")
        exp_e = _parse_tempdep(exp_raw, tsur, "exponente ε(T)")
        if exp_e[0] == "power" and exp_e[1] > 0 and tsur <= 0:
            raise _fail(ControlStatus.INVALID, "ε(T) requiere Tsur > 0")
        for (na, nb, seg_len), eps_i in zip(segs_e, coeffs_e):
            edge_rad_segments_t.append((edge_name, na, nb, seg_len, eps_i, tsur, exp_e))
    mass = []
    for j in range(nyn):
        wy = dy * (0.5 if j in (0, ny) else 1.0)
        for i in range(nxn):
            wx = dx * (0.5 if i in (0, nx) else 1.0)
            mass.append(rho * chet * thick * wx * wy)
    n_steps = max(1, math.ceil(dur / dt_in - 1e-12))
    dt = dur / n_steps
    free = [i for i in range(n_nodes) if i not in fixed]
    peak = list(temps)
    for node, val in fixed.items():
        temps[node] = val
        peak[node] = max(peak[node], val)
    if free:
        amat = [[stiff[i][j] for j in free] for i in free]
        for a, node in enumerate(free):
            amat[a][a] += mass[node] / dt
        free_index = {node: a for a, node in enumerate(free)}
        for _step in range(n_steps):
            edge_terms = []
            for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments_t:
                tm = 0.5 * (temps[na] + temps[nb])
                h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
                h_rad_e *= _tempdep_factor(exp_e, tm, tsur_e)
                edge_terms.append((na, nb, h_rad_e * seg_len * thick / 6.0,
                                   h_rad_e * seg_len * thick * tsur_e / 2.0))
            for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep_t:
                tm = 0.5 * (temps[na] + temps[nb])
                h_t = h_i * _tempdep_factor(exp_e, tm, tinf_e)
                edge_terms.append((na, nb, h_t * seg_len * thick / 6.0,
                                   h_t * seg_len * thick * tinf_e / 2.0))
            rad_diag = {}
            for node, (eps, tsur, area_n) in radiation.items():
                if node in free_index:
                    tc = temps[node]
                    rad_diag[node] = eps * sigma_rad * (tc + tsur) \
                        * (tc * tc + tsur * tsur) * area_n
            rhs = []
            for a, node in enumerate(free):
                adj = load[node] + mass[node] / dt * temps[node]
                for j_node, val in fixed.items():
                    adj -= stiff[node][j_node] * val
                if node in rad_diag:
                    adj += rad_diag[node] * radiation[node][1]
                rhs.append(adj)
            amat_step = [row[:] for row in amat]
            for node, coeff in rad_diag.items():
                amat_step[free_index[node]][free_index[node]] += coeff
            for na, nb, factor_e, half_load_e in edge_terms:
                if na in free_index:
                    rhs[free_index[na]] += half_load_e
                    if nb in fixed:
                        rhs[free_index[na]] -= factor_e * fixed[nb]
                    amat_step[free_index[na]][free_index[na]] += 2.0 * factor_e
                if nb in free_index:
                    rhs[free_index[nb]] += half_load_e
                    if na in fixed:
                        rhs[free_index[nb]] -= factor_e * fixed[na]
                    amat_step[free_index[nb]][free_index[nb]] += 2.0 * factor_e
                if na in free_index and nb in free_index:
                    amat_step[free_index[na]][free_index[nb]] += factor_e
                    amat_step[free_index[nb]][free_index[na]] += factor_e
            sol = _solve_linear_float(amat_step, rhs)
            for node, val in zip(free, sol):
                temps[node] = val
                if val > peak[node]:
                    peak[node] = val
    stiff_r = [row[:] for row in stiff]
    load_r = list(load)
    for node, (eps, tsur, area_n) in radiation.items():
        tc = temps[node]
        h_rad = eps * sigma_rad * (tc + tsur) * (tc * tc + tsur * tsur)
        stiff_r[node][node] += h_rad * area_n
        load_r[node] += h_rad * area_n * tsur
    for _ename, na, nb, seg_len, eps_e, tsur_e, exp_e in edge_rad_segments_t:
        tm = 0.5 * (temps[na] + temps[nb])
        h_rad_e = eps_e * sigma_rad * (tm + tsur_e) * (tm * tm + tsur_e * tsur_e)
        h_rad_e *= _tempdep_factor(exp_e, tm, tsur_e)
        factor_e = h_rad_e * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_e
        stiff_r[nb][nb] += 2.0 * factor_e
        stiff_r[na][nb] += factor_e
        stiff_r[nb][na] += factor_e
        half_load_e = h_rad_e * seg_len * thick * tsur_e / 2.0
        load_r[na] += half_load_e
        load_r[nb] += half_load_e
    for na, nb, seg_len, h_i, tinf_e, exp_e in edge_conv_tempdep_t:
        tm = 0.5 * (temps[na] + temps[nb])
        h_t = h_i * _tempdep_factor(exp_e, tm, tinf_e)
        factor_t = h_t * seg_len * thick / 6.0
        stiff_r[na][na] += 2.0 * factor_t
        stiff_r[nb][nb] += 2.0 * factor_t
        stiff_r[na][nb] += factor_t
        stiff_r[nb][na] += factor_t
        half_load_t = h_t * seg_len * thick * tinf_e / 2.0
        load_r[na] += half_load_t
        load_r[nb] += half_load_t
    reactions = []
    total_reaction = 0.0
    for node in sorted(fixed):
        r = sum(stiff_r[node][j] * temps[j] for j in range(n_nodes)) - load_r[node]
        reactions.append(((node % nxn, node // nxn), r))
        total_reaction += r
    total_generated = qvol * thick * (nx * dx) * (ny * dy)
    return FemThermalPlate2dTransientResult(
        tuple(tuple(temps[nid(i, j)] for i in range(nxn)) for j in range(nyn)),
        tuple(tuple(peak[nid(i, j)] for i in range(nxn)) for j in range(nyn)),
        n_steps, total_generated, tuple(reactions), total_reaction)

@dataclass(frozen=True)
class FemThermalTransientResult:
    temperatures_k: tuple
    steps: int

def fem_thermal_bar_transient(*, elements: tuple, nodal_heat_sources_w: tuple,
                              initial_temperatures_k: tuple,
                              fixed_temperatures_k: tuple,
                              duration_s: object, step_s: object,
                              density_kg_m3: object,
                              specific_heat_j_kg_k: object) -> FemThermalTransientResult:
    """Conducción térmica transitoria 1D (Euler hacia atrás, matriz de masa consistente).

    (M/Δt + K)·T^{n+1} = (M/Δt)·T^n + Q con M_e = ρcAL/6·[[2,1],[1,2]] y K_e como en
    ``fem_thermal_bar_1d``. Dirichlet fijos constantes en el tiempo por eliminación."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_heat_sources_w) != n_nodes or len(initial_temperatures_k) != n_nodes:
        raise _fail(ControlStatus.INVALID, "fuentes e iniciales por nodo")
    duration = _nonneg(duration_s, "duración")
    dt = _pos(step_s, "paso temporal")
    rho_c = ctx_pos_rho(rho_c_value=density_kg_m3, spec_heat=specific_heat_j_kg_k)
    ctx = make_context()
    elems = [(_pos(k, "k"), _pos(a, "A"), _pos(l, "L")) for k, a, l in elements]
    sources = [_dec(q, "fuente") for q in nodal_heat_sources_w]
    temps = [_dec(t, "T inicial") for t in initial_temperatures_k]
    fixed = {}
    for node, t_raw in fixed_temperatures_k:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed[node] = _dec(t_raw, "temperatura fija")
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    mass = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    for idx, (k_cond, area, length) in enumerate(elems):
        g = ctx.divide(ctx.multiply(k_cond, area), length)
        mfac = ctx.divide(ctx.multiply(ctx.multiply(rho_c, area), length), 6)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], g)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], g)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], g)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], g)
        mass[idx][idx] = ctx.add(mass[idx][idx], ctx.multiply(2, mfac))
        mass[idx + 1][idx + 1] = ctx.add(mass[idx + 1][idx + 1], ctx.multiply(2, mfac))
        mass[idx][idx + 1] = ctx.add(mass[idx][idx + 1], mfac)
        mass[idx + 1][idx] = ctx.add(mass[idx + 1][idx], mfac)
    for node, val in fixed.items():
        temps[node] = val
    if duration == 0:
        return FemThermalTransientResult(tuple(temps), 0)
    steps = _steps_for(duration, dt)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos temporales")
    hh = ctx.divide(duration, steps)
    free = [i for i in range(n_nodes) if i not in fixed]
    for _step in range(steps):
        lhs = [[ctx.add(stiff[i][j], ctx.divide(mass[i][j], hh)) for j in free] for i in free]
        rhs = []
        for i in free:
            acc = sources[i]
            acc = ctx.add(acc, sum((ctx.multiply(ctx.divide(mass[i][j], hh), temps[j])
                                    for j in range(n_nodes)), _D(0)))
            for j, val in fixed.items():
                acc = ctx.subtract(acc, ctx.multiply(
                    ctx.add(stiff[i][j], ctx.divide(mass[i][j], hh)), val))
            rhs.append(acc)
        if free:
            sol = _solve(lhs, rhs, ctx)
            for node, val in zip(free, sol):
                temps[node] = val
    return FemThermalTransientResult(tuple(temps), steps)

def ctx_pos_rho(*, rho_c_value: object, spec_heat: object) -> Decimal:
    ctx_p = make_context()
    return ctx_p.multiply(_pos(rho_c_value, "densidad"), _pos(spec_heat, "calor específico"))
