# SPDX-License-Identifier: MIT
"""Escenas 3D interactivas (``(curvas, mallas)`` para ``AcScene3D`` / ``PlotView3D``)
para las operaciones 3D de Física: rotación libre con ratón/teclado, zoom y sombreado de mallas.
"""

from __future__ import annotations

import math

Curve3D = tuple[str, list[float], list[float], list[float]]
Mesh3D = tuple[str, int, int, list[tuple[float, float, float]]]
Scene3D = tuple[list[Curve3D], list[Mesh3D]]


def _box_curves(name: str, lx: float, ly: float, lz: float) -> list[Curve3D]:
    """Aristas de una caja 3D centrada en [0, lx]×[0, ly]×[0, lz]."""
    base = (name, [0.0, lx, lx, 0.0, 0.0], [0.0, 0.0, ly, ly, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0])
    top = ("", [0.0, lx, lx, 0.0, 0.0], [0.0, 0.0, ly, ly, 0.0], [lz, lz, lz, lz, lz])
    pillars = [
        ("", [x, x], [y, y], [0.0, lz])
        for x, y in ((0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly))
    ]
    return [base, top, *pillars]


def _surface_mesh(name: str, nu: int, nv: int, fn) -> Mesh3D:
    pts: list[tuple[float, float, float]] = []
    for i in range(nu):
        u = i / max(1, nu - 1)
        for j in range(nv):
            v = j / max(1, nv - 1)
            pts.append(fn(u, v))
    return (name, nu, nv, pts)


def _kinematics_3d(e: dict, v: dict) -> Scene3D:
    r0 = e.get("r0_m") or e.get("posicion_inicial_m") or [0.0, 0.0, 0.0]
    v0 = e.get("v0_m_s") or e.get("velocidad_inicial_m_s") or [4.0, 2.0, 8.0]
    a = e.get("a_m_s2") or e.get("aceleracion_m_s2") or [0.0, 0.5, -9.8]
    t_max = float(e.get("t_s") or e.get("tiempo_s") or 2.0)
    if t_max <= 0 or not math.isfinite(t_max):
        t_max = 2.0
    xs, ys, zs = [], [], []
    for i in range(41):
        t = t_max * i / 40
        xs.append(float(r0[0]) + float(v0[0]) * t + 0.5 * float(a[0]) * t * t)
        ys.append(float(r0[1]) + float(v0[1]) * t + 0.5 * float(a[1]) * t * t)
        zs.append(float(r0[2]) + float(v0[2]) * t + 0.5 * float(a[2]) * t * t)
    return ([("Trayectoria r(t)", xs, ys, zs)], [])


def _rigid_3d(e: dict, v: dict) -> Scene3D:
    lx = float(e.get("a_m") or e.get("ancho_m") or 2.0)
    ly = float(e.get("b_m") or e.get("largo_m") or 1.4)
    lz = float(e.get("c_m") or e.get("alto_m") or 1.0)
    curves = _box_curves("Sólido 3D", lx, ly, lz)
    # Cono de precesión / momento angular
    cx, cy, cz = lx / 2, ly / 2, lz / 2
    r = 0.6 * max(lx, ly, lz)
    xs = [cx + r * math.cos(2 * math.pi * i / 36) for i in range(37)]
    ys = [cy + r * math.sin(2 * math.pi * i / 36) for i in range(37)]
    zs = [cz + 1.2 * lz for _ in range(37)]
    curves.append(("Precesión / L", xs, ys, zs))
    curves.append(("Eje ω", [cx, cx + r], [cy, cy], [cz, cz + 1.2 * lz]))
    return (curves, [])


def _quantum_3d(e: dict, v: dict) -> Scene3D:
    nx = max(1, int(e.get("nx") or 1))
    ny = max(1, int(e.get("ny") or 1))
    mesh = _surface_mesh(
        f"|ψ(x,y)|² (n=({nx},{ny}))",
        17,
        17,
        lambda u, w: (u, w, (math.sin(nx * math.pi * u) * math.sin(ny * math.pi * w)) ** 2),
    )
    return (_box_curves("Caja 3D", 1.0, 1.0, 1.0), [mesh])


def _stress_3d(e: dict, v: dict) -> Scene3D:
    curves = _box_curves("Elemento 3D", 1.0, 1.0, 1.0)
    c = 0.5
    curves.append(("σ₁", [c, c + 1.1], [c, c], [c, c]))
    curves.append(("σ₂", [c, c], [c, c + 0.9], [c, c]))
    curves.append(("σ₃", [c, c], [c, c], [c, c + 0.8]))
    return (curves, [])


def _potential_3d(e: dict, v: dict) -> Scene3D:
    mesh = _surface_mesh(
        "Potencial V(x,y,0)",
        17,
        17,
        lambda u, w: (2 * u - 1, 2 * w - 1, 0.5 * ((2 * u - 1) ** 2 - (2 * w - 1) ** 2)),
    )
    return ([], [mesh])


def _skew_rays_3d(e: dict, v: dict) -> Scene3D:
    # Anillo de lente 3D en z = 0 + rayos oblicuos (skew)
    ring_x = [math.cos(2 * math.pi * i / 36) for i in range(37)]
    ring_y = [math.sin(2 * math.pi * i / 36) for i in range(37)]
    ring_z = [0.0] * 37
    curves: list[Curve3D] = [
        ("Lente 3D", ring_x, ring_y, ring_z),
        ("Eje óptico", [0.0, 0.0], [0.0, 0.0], [-2.5, 2.5]),
        ("Rayo skew 1", [0.4, 0.6, -0.3], [-0.5, 0.2, 0.4], [-2.2, 0.0, 2.2]),
        ("Rayo skew 2", [-0.4, -0.5, 0.3], [0.5, -0.2, -0.4], [-2.2, 0.0, 2.2]),
    ]
    return (curves, [])


def _heat_2d_surface(e: dict, v: dict) -> Scene3D:
    mesh = _surface_mesh(
        "Temperatura T(x,y)",
        17,
        17,
        lambda u, w: (u, w, math.exp(-8.0 * ((u - 0.5) ** 2 + (w - 0.5) ** 2))),
    )
    return ([], [mesh])


def _coords_3d(e: dict, v: dict) -> Scene3D:
    xs = [math.cos(2 * math.pi * i / 36) for i in range(37)]
    ys = [math.sin(2 * math.pi * i / 36) for i in range(37)]
    zs = [0.0] * 37
    curves: list[Curve3D] = [
        ("Plano xy", xs, ys, zs),
        ("Vector v", [0.0, 0.8], [0.0, 0.6], [0.0, 0.9]),
        ("Proyección", [0.0, 0.8, 0.8], [0.0, 0.6, 0.6], [0.0, 0.0, 0.9]),
    ]
    return (curves, [])


_BUILDERS = {
    "calculadora_cinematica_general_3d": _kinematics_3d,
    "tensor_inercia_rotacion_3d": _rigid_3d,
    "rotacion_libre_euler_general": _rigid_3d,
    "precesion_y_rotacion_libre": _rigid_3d,
    "particula_caja_3d": _quantum_3d,
    "oscilador_3d_isotropo": _quantum_3d,
    "tensor_tensiones_3d_principales": _stress_3d,
    "potencial_polinomic_i_flux_cub": _potential_3d,
    "calculadora_potencial_camp_3d_poisson": _potential_3d,
    "trazado_optico_skew_3d": _skew_rays_3d,
    "simulacion_calor_2d_explicita": _heat_2d_surface,
    "canvi_base_cilindriques_esferiques": _coords_3d,
}


def space3d(op: str, entry: dict, values: dict) -> Scene3D | None:
    """Devuelve ``(curvas, mallas)`` para ``AcScene3D`` en operaciones 3D de Física, o ``None``."""
    fn = _BUILDERS.get(op)
    if fn is None or (not entry and not values):
        return None
    try:
        curvas, mallas = fn(entry, values)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None
    if not curvas and not mallas:
        return None
    return curvas, mallas


OPS_3D = frozenset(_BUILDERS)

__all__ = ["OPS_3D", "Scene3D", "space3d"]
