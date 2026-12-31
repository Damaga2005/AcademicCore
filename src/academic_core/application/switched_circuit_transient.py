# SPDX-License-Identifier: MIT
"""Simulador transitorio MNA multi-malla para redes R-L-C lineales con conmutación arbitraria de topología.

Resuelve redes multipolo arbitrarias descritas por bloques de netlist por tramos (p. ej.
``NETLIST1: ...`` antes de ``t = 1 ms`` y ``NETLIST2: ...`` después de ``t = 1 ms``)
mediante Análisis Nodal Modificado (MNA) con regla trapezoidal (A-estable, orden 2),
preservando automáticamente la continuidad física de tensión en cada condensador C
y de corriente en cada bobina L al conmutar de una topología a otra.
"""

from __future__ import annotations

import math
import re

from typing import Any

from academic_core.application.exam_solver import ExamPartResult, ExamQuantity, ExamStep

_MULT = {"": 1.0, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}


def _parse_val(raw: str) -> float | None:
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*(meg|[fpnuµμmkMg]?)[ΩωVFHA]?", raw.strip(), re.I)
    if not m:
        return None
    u = m[2].lower()
    if m[2] == "M":
        u = "meg"
    return float(m[1]) * _MULT.get(u, 1.0)


def _parse_netlist_elements(block: str) -> list[tuple[str, str, str, float]]:
    """Extrae elementos (ref, n1, n2, valor_SI) de R, C, L, V, I y diodo D (V_gamma)."""
    elems: list[tuple[str, str, str, float]] = []
    for raw in block.replace(";", "\n").splitlines():
        toks = raw.strip().split()
        if len(toks) < 4:
            continue
        ref = toks[0].upper()
        if ref[0] not in ("R", "C", "L", "V", "I", "D"):
            continue
        val = _parse_val(toks[3])
        if val is None:
            if ref[0] == "D":
                val = 0.7
            else:
                continue
        elems.append((ref, toks[1], toks[2], val))
    return elems


def _build_mna(elems: list[tuple[str, str, str, float]]):
    """Construye (G, C_mat, b, node_idx, ind_idx) para MNA lineal: C_mat * dx/dt + G * x = b."""
    import numpy as np
    nodes = sorted({nd for _, n1, n2, _ in elems for nd in (n1, n2) if nd not in ("0", "GND", "gnd")})
    n_idx = {nd: i for i, nd in enumerate(nodes)}
    v_srcs = [e for e in elems if e[0].startswith("V")]
    inds = [e for e in elems if e[0].startswith("L")]
    n_nodes = len(nodes)
    dim = n_nodes + len(v_srcs) + len(inds)
    G = np.zeros((dim, dim), dtype=float)
    C_mat = np.zeros((dim, dim), dtype=float)
    b = np.zeros(dim, dtype=float)

    def _stamp_g(n1: str, n2: str, g: float) -> None:
        i = n_idx.get(n1)
        j = n_idx.get(n2)
        if i is not None:
            G[i, i] += g
        if j is not None:
            G[j, j] += g
        if i is not None and j is not None:
            G[i, j] -= g
            G[j, i] -= g

    def _stamp_c(n1: str, n2: str, c: float) -> None:
        i = n_idx.get(n1)
        j = n_idx.get(n2)
        if i is not None:
            C_mat[i, i] += c
        if j is not None:
            C_mat[j, j] += c
        if i is not None and j is not None:
            C_mat[i, j] -= c
            C_mat[j, i] -= c

    for ref, n1, n2, val in elems:
        lead = ref[0]
        if lead == "R" and val > 0:
            _stamp_g(n1, n2, 1.0 / val)
        elif lead == "C" and val > 0:
            _stamp_c(n1, n2, val)
        elif lead == "I":
            if n1 in n_idx:
                b[n_idx[n1]] -= val
            if n2 in n_idx:
                b[n_idx[n2]] += val

    for k, (_ref, n1, n2, val) in enumerate(v_srcs):
        row = n_nodes + k
        if n1 in n_idx:
            G[n_idx[n1], row] += 1.0
            G[row, n_idx[n1]] += 1.0
        if n2 in n_idx:
            G[n_idx[n2], row] -= 1.0
            G[row, n_idx[n2]] -= 1.0
        b[row] = val

    ind_idx: dict[str, int] = {}
    for k, (ref, n1, n2, val) in enumerate(inds):
        row = n_nodes + len(v_srcs) + k
        ind_idx[ref] = row
        if n1 in n_idx:
            G[n_idx[n1], row] += 1.0
            G[row, n_idx[n1]] += 1.0
        if n2 in n_idx:
            G[n_idx[n2], row] -= 1.0
            G[row, n_idx[n2]] -= 1.0
        C_mat[row, row] = -val

    return G, C_mat, b, n_idx, ind_idx


def _integrate_trapezoidal(
    G: Any,
    C_mat: Any,
    b: Any,
    x0: Any,
    t_dur: float,
    n_steps: int = 400,
    diodes: list[tuple[int | None, int | None, float]] | None = None,
) -> Any:
    import numpy as np
    if t_dur <= 0:
        return x0.copy()
    if diodes:
        # Integración Backward-Euler con iteración de punto fijo / Newton por diodo lineal a tramos (r_on=1e-2 Ω, r_off=1e7 Ω)
        h = t_dur / n_steps
        x = x0.copy()
        for _ in range(n_steps):
            state_on = [False] * len(diodes)
            for _it in range(8):
                G_eff = G.copy()
                b_eff = b.copy()
                for idx_d, (i_a, i_k, v_g) in enumerate(diodes):
                    g_d = 100.0 if state_on[idx_d] else 1e-7
                    if i_a is not None:
                        G_eff[i_a, i_a] += g_d
                    if i_k is not None:
                        G_eff[i_k, i_k] += g_d
                    if i_a is not None and i_k is not None:
                        G_eff[i_a, i_k] -= g_d
                        G_eff[i_k, i_a] -= g_d
                    if state_on[idx_d]:
                        # Fuente equivalente I = g_d * V_gamma en paralelo con g_d
                        if i_a is not None:
                            b_eff[i_a] += g_d * v_g
                        if i_k is not None:
                            b_eff[i_k] -= g_d * v_g
                try:
                    x_new = np.linalg.solve(C_mat + h * G_eff, C_mat @ x + h * b_eff)
                except np.linalg.LinAlgError:
                    return None
                new_on = [
                    ((x_new[i_a] if i_a is not None else 0.0) - (x_new[i_k] if i_k is not None else 0.0)) >= v_g
                    for i_a, i_k, v_g in diodes
                ]
                x = x_new
                if new_on == state_on:
                    break
                state_on = new_on
        return x

    h = t_dur / n_steps
    # Primer paso corto Backward-Euler para proyectar estado consistente tras conmutación
    h_init = h * 0.25
    lhs_be = C_mat + h_init * G
    try:
        x = np.linalg.solve(lhs_be, C_mat @ x0 + h_init * b)
    except np.linalg.LinAlgError:
        return None
    rem = t_dur - h_init
    steps = max(1, n_steps - 1)
    h = rem / steps
    lhs = C_mat + 0.5 * h * G
    rhs_m = C_mat - 0.5 * h * G
    try:
        lhs_inv = np.linalg.inv(lhs)
    except np.linalg.LinAlgError:
        return None
    hb = h * b
    for _ in range(steps):
        x = lhs_inv @ (rhs_m @ x + hb)
    return x


def solve_switched_netlist_transient(
    asks: str, full_text: str, label: str, inherited: tuple[str, ...],
) -> ExamPartResult | None:
    """Resuelve transitorios multi-malla con cambio arbitrario de topología (NETLIST1 / NETLIST2 ...)."""
    blocks = list(re.finditer(r"(?is)\bNETLIST\s*(\d+)\s*:\s*(.+?)(?=\bNETLIST\s*\d+\s*:|\n\s*\n|en\s+t\s*=|a\s*\)|calcula|halla|$)", full_text))
    if len(blocks) < 2:
        return None

    t_scale = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "µs": 1e-6}
    sw_times = [
        float(m[1].replace(",", ".")) * t_scale[m[2].lower()]
        for m in re.finditer(r"(?:en\s+t\s*=\s*|conmuta\s+en\s+t\s*=\s*)(\d+(?:[.,]\d+)?)\s*(ms|us|µs|s)\b", full_text, re.I)
    ]
    if len(sw_times) < len(blocks) - 1:
        return None

    topologies = [_parse_netlist_elements(m[2]) for m in blocks]
    if any(len(top) < 2 for top in topologies):
        return None

    # Peticiones de evaluación: v(n2, 2 ms) o v_n2(2 ms) o i(L1, 2 ms)
    reqs: list[tuple[str, str, float]] = []
    for qm in re.finditer(r"\b([vi])\s*\(\s*([A-Za-z0-9_]+)\s*,\s*(\d+(?:[.,]\d+)?)\s*(ms|us|µs|s)?\s*\)", asks, re.I):
        tk = float(qm[3].replace(",", ".")) * t_scale[(qm[4] or "s").lower()]
        if tk > 0:
            reqs.append((qm[1].lower(), qm[2], tk))
    if not reqs:
        return None

    intervals: list[tuple[float, float, list[tuple[str, str, str, float]]]] = []
    t_prev = 0.0
    for idx, elems in enumerate(topologies):
        t_end = sw_times[idx] if idx < len(sw_times) else float("inf")
        intervals.append((t_prev, t_end, elems))
        t_prev = t_end

    def _eval_at(t_target: float) -> tuple[dict[str, float], dict[str, float]] | None:
        import numpy as np
        prev_node_v: dict[str, float] = {}
        prev_ind_i: dict[str, float] = {}
        cur_v: dict[str, float] = {}
        cur_i: dict[str, float] = {}
        for t0, t1, elems in intervals:
            if t_target <= t0:
                break
            G, C_mat, b, n_idx, ind_idx = _build_mna(elems)
            x0 = np.zeros(G.shape[0], dtype=float)
            for nd, idx in n_idx.items():
                x0[idx] = prev_node_v.get(nd, 0.0)
            for ref, idx in ind_idx.items():
                x0[idx] = prev_ind_i.get(ref, 0.0)
            dt = min(t_target, t1) - t0
            diodes = [
                (n_idx.get(n1), n_idx.get(n2), val)
                for ref, n1, n2, val in elems if ref.startswith("D")
            ]
            x_end = _integrate_trapezoidal(G, C_mat, b, x0, dt, diodes=diodes or None)
            if x_end is None or not np.all(np.isfinite(x_end)):
                return None
            cur_v = {nd: float(x_end[idx]) for nd, idx in n_idx.items()}
            cur_i = {ref: float(x_end[idx]) for ref, idx in ind_idx.items()}
            prev_node_v, prev_ind_i = cur_v, cur_i
            if t_target <= t1:
                return cur_v, cur_i
        return cur_v, cur_i

    src = f"apartado {label})" if label else "motor MNA"
    qs: list[ExamQuantity] = []
    steps: list[ExamStep] = [
        ExamStep(
            title=f"Simulación MNA multi-malla ({len(topologies)} topologías conmutadas)",
            formula="C·dx/dt + G·x = b (Trapezoidal A-estable + continuidad C/L)",
            result=f"Conmutación en t = {', '.join(f'{t:g} s' for t in sw_times[:len(topologies) - 1])}",
            source="cálculo previo",
        )
    ]
    for kind, target_name, tk in reqs:
        out = _eval_at(tk)
        if out is None:
            return None
        v_map, i_map = out
        if kind == "v" and target_name in v_map:
            val = v_map[target_name]
            qs.append(ExamQuantity(f"v_{target_name}_{tk:g}", f"v({target_name}, {tk:g} s)", val, "V", source=src))
            steps.append(ExamStep(title=f"Tensión nodal {target_name} en t = {tk:g} s", result=f"v = {val:.5g} V", source=src))
        elif kind == "i" and target_name.upper() in i_map:
            val = i_map[target_name.upper()]
            qs.append(ExamQuantity(f"i_{target_name}_{tk:g}", f"i({target_name}, {tk:g} s)", val, "A", source=src))
            steps.append(ExamStep(title=f"Corriente en {target_name.upper()} en t = {tk:g} s", result=f"i = {val:.5g} A", source=src))
        else:
            return None

    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs),
        values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


__all__ = ["solve_switched_netlist_transient"]
