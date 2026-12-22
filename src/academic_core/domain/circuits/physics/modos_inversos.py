# SPDX-License-Identifier: MIT
"""Planteamientos inversos: el enunciado da lo que normalmente se calcula.

Cada función la llama la operación de su tema cuando recibe esos datos. El sello solo sale
«verificado» si sustituir el resultado en la relación directa devuelve el dato de partida.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT, VERIFIED, Seal, error, num,
)

_N_A = 6.02214076e23


def _resultado(traza: Trace, regla: str, titulo: str, antes: str, despues: str, latex: str,
               valores: dict[str, float], unidades: dict[str, str], devuelto: float, dato: float,
               hipotesis: str) -> dict[str, Any]:
    cuadra = math.isclose(devuelto, dato, rel_tol=1e-9, abs_tol=1e-12)
    traza.add(kind="metodo", rule=regla, label=titulo, before=antes, after=despues, latex=latex,
              why="Se despeja la incógnita y se vuelve a sustituir para comprobar el dato.")
    return {"valores": valores, "unidades": unidades,
            "sello": Seal(VERIFIED if cuadra else DISCREPANT, regla,
                          f"la relación directa devuelve {devuelto:.6g} (dato {dato:.6g})"),
            "hipotesis": ((hipotesis, "supuesta"),)}


def _positivos(**datos: float) -> None:
    for nombre, valor in datos.items():
        if not valor > 0:
            raise error("BAD_INPUT", f"«{nombre}» debe ser mayor que cero")


def vuelo_vertical(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Lanzamiento vertical que vuelve a la altura de salida: dado el tiempo de vuelo."""
    t, g = num(entrada, "tiempo_vuelo_s"), num(entrada, "g")
    _positivos(tiempo_vuelo_s=t, g=g)
    v0 = g * t / 2
    t_max = t / 2
    h = v0 * t_max - g * t_max**2 / 2
    return _resultado(
        traza, "cinematica.vuelo_vertical", "Velocidad inicial a partir del tiempo de vuelo",
        f"T={t} s, g={g} m/s^2", f"v0={v0:.6g} m/s, h={h:.6g} m", r"0=v_0T-\tfrac12 gT^2,\quad h=v_0^2/2g",
        {"v0_m_s": v0, "altura_maxima_m": h, "tiempo_altura_maxima_s": t_max},
        {"v0_m_s": "m/s", "altura_maxima_m": "m", "tiempo_altura_maxima_s": "s"},
        2 * v0 / g, t, "sin rozamiento del aire y misma altura de salida y llegada")


def paso_por_altura(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Proyectil: instante (el último) en que pasa por la altura dada y su velocidad."""
    v0, g = num(entrada, "v0"), num(entrada, "g")
    ang = math.radians(num(entrada, "angulo_deg"))
    dy = num(entrada, "altura_objetivo_m") - num(entrada, "y0")
    _positivos(v0=v0, g=g)
    vx, vy0 = v0 * math.cos(ang), v0 * math.sin(ang)
    disc = vy0**2 - 2 * g * dy
    if disc < 0:
        raise error("DOMAIN", "el proyectil no llega a esa altura")
    t = (vy0 + math.sqrt(disc)) / g
    if not t > 0:
        raise error("DOMAIN", "el proyectil no pasa por esa altura después del lanzamiento")
    vy = vy0 - g * t
    return _resultado(
        traza, "cinematica.paso_por_altura", "Paso del proyectil por una altura",
        f"v0={v0} m/s, ángulo={math.degrees(ang):.6g} deg, Δy={dy} m",
        f"t={t:.6g} s, v=({vx:.6g}, {vy:.6g}) m/s", r"\Delta y=v_0\sin\theta\,t-\tfrac12 gt^2",
        {"tiempo_s": t, "vx_m_s": vx, "vy_m_s": vy, "v_modulo_m_s": math.hypot(vx, vy),
         "angulo_velocidad_deg": math.degrees(math.atan2(vy, vx))},
        {"tiempo_s": "s", "vx_m_s": "m/s", "vy_m_s": "m/s", "v_modulo_m_s": "m/s", "angulo_velocidad_deg": "deg"},
        vy0 * t - g * t**2 / 2, dy, "sin rozamiento del aire")


def fusion_por_conduccion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Masa fundida por el calor que entra por conducción durante un tiempo."""
    s, dt_, e = num(entrada, "S"), num(entrada, "delta_T"), num(entrada, "espesor")
    k, t, lf = num(entrada, "conductividad"), num(entrada, "tiempo_s"), num(entrada, "calor_latente_J_kg")
    _positivos(S=s, delta_T=dt_, espesor=e, conductividad=k, tiempo_s=t, calor_latente_J_kg=lf)
    potencia = k * s * dt_ / e
    calor = potencia * t
    masa = calor / lf
    return _resultado(
        traza, "calor.conduccion.fusion", "Fusión por calor conducido",
        f"S={s}, ΔT={dt_}, e={e}, k={k}, t={t}, L={lf}", f"P={potencia:.6g} W, m={masa:.6g} kg",
        r"m=\frac{kS\,\Delta T\,t}{e\,L_f}",
        {"corriente_termica_I_W": potencia, "calor_J": calor, "masa_fundida_kg": masa},
        {"corriente_termica_I_W": "W", "calor_J": "J", "masa_fundida_kg": "kg"},
        masa * lf * e / (k * s * t), dt_, "régimen estacionario; el interior sigue a la temperatura de fusión")


def deriva_desde_material(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Velocidad de deriva cuando la densidad de portadores sale del material."""
    i, d = num(entrada, "I"), num(entrada, "diametro_m")
    rho, molar = num(entrada, "densidad_kg_m3"), num(entrada, "masa_molar_kg_mol")
    z, q = num(entrada, "portadores_por_atomo"), num(entrada, "q")
    _positivos(diametro_m=d, densidad_kg_m3=rho, masa_molar_kg_mol=molar, portadores_por_atomo=z, q=q)
    n = z * _N_A * rho / molar
    area = math.pi * (d / 2) ** 2
    vd = abs(i) / (n * q * area)
    return _resultado(
        traza, "corrent.deriva.material", "Velocidad de deriva a partir del material",
        f"I={i} A, diámetro={d} m, ρ={rho}, M={molar}", f"n={n:.6g} m^-3, v_d={vd:.6g} m/s",
        r"n=\frac{zN_A\rho}{M},\quad v_d=\frac{I}{nqA}",
        {"n_m3": n, "area_m2": area, "vd_m_s": vd, "densitat_corrent_J_A_m2": abs(i) / area},
        {"n_m3": "m^-3", "area_m2": "m^2", "vd_m_s": "m/s", "densitat_corrent_J_A_m2": "A/m^2"},
        n * q * area * vd, abs(i), "un tipo de portador y densidad uniforme")


def autoinduccion_desde_fem(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """L a partir de la fem autoinducida por una corriente que varía uniformemente."""
    fem, di, dt_ = num(entrada, "fem_V"), num(entrada, "delta_I_A"), num(entrada, "delta_t_s")
    vueltas, corriente = num(entrada, "N"), num(entrada, "corriente_A")
    if fem == 0 or di == 0:
        raise error("DOMAIN", "con fem o variación de corriente nulas no se determina L")
    _positivos(delta_t_s=dt_, N=vueltas)
    inductancia = abs(fem) / abs(di / dt_)
    flujo = inductancia * abs(corriente) / vueltas
    return _resultado(
        traza, "induccio.autoinduccion.fem", "Autoinducción a partir de la fem",
        f"fem={fem} V, ΔI={di} A en {dt_} s, N={vueltas}", f"L={inductancia:.6g} H, Φ={flujo:.6g} Wb",
        r"L=\frac{|\mathcal{E}|}{|dI/dt|},\quad \Phi=\frac{LI}{N}",
        {"L_H": inductancia, "flujo_por_espira_Wb": flujo}, {"L_H": "H", "flujo_por_espira_Wb": "Wb"},
        inductancia * abs(di / dt_), abs(fem), "variación uniforme de la corriente")


def empuje_por_intensidad(entrada: dict[str, Any], traza: Trace, factor: float, c: float) -> dict[str, Any]:
    """Fuerza y aceleración de una superficie iluminada con intensidad conocida."""
    intensidad, area, masa = num(entrada, "intensidad_W_m2"), num(entrada, "area_m2"), num(entrada, "massa_kg")
    _positivos(intensidad_W_m2=intensidad, area_m2=area, massa_kg=masa)
    presion = factor * intensidad / c
    fuerza = presion * area
    return _resultado(
        traza, "propulsio.fotonica.intensitat", "Presión de radiación desde la intensidad",
        f"I={intensidad} W/m^2, A={area} m^2, m={masa} kg", f"F={fuerza:.6g} N, a={fuerza / masa:.6g} m/s^2",
        r"F=(1\text{ ó }2)\frac{IA}{c},\quad a=F/m",
        {"presion_Pa": presion, "forca_fotonica_N": fuerza, "acceleracio_m_s2": fuerza / masa},
        {"presion_Pa": "Pa", "forca_fotonica_N": "N", "acceleracio_m_s2": "m/s^2"},
        fuerza * c / (factor * area), intensidad, "incidencia normal")


def longitud_onda_desde_franja(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Young: λ a partir del ángulo de la franja brillante de orden m."""
    d, m = num(entrada, "separacion_rendijas_d_m"), num(entrada, "orden_m")
    ang = math.radians(num(entrada, "angulo_franja_deg"))
    _positivos(separacion_rendijas_d_m=d, orden_m=m, angulo_franja_deg=ang)
    lam = d * math.sin(ang) / m
    return _resultado(
        traza, "optica.young.inversa", "Longitud de onda desde una franja",
        f"d={d} m, m={m}, θ={math.degrees(ang):.6g} deg", f"λ={lam:.6g} m", r"\lambda=\frac{d\sin\theta}{m}",
        {"longitud_onda_m": lam, "longitud_onda_nm": lam * 1e9},
        {"longitud_onda_m": "m", "longitud_onda_nm": "nm"},
        m * lam / d, math.sin(ang), "rendijas estrechas e iguales, pantalla lejana")


def rendija_desde_minimo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rendija simple: anchura a partir del ángulo del mínimo de orden m."""
    lam, m = num(entrada, "longitud_onda_m"), num(entrada, "orden_m")
    ang = math.radians(num(entrada, "angulo_minimo_deg"))
    _positivos(longitud_onda_m=lam, orden_m=m, angulo_minimo_deg=ang)
    a = m * lam / math.sin(ang)
    primero = math.degrees(math.asin(lam / a)) if lam <= a else float("nan")
    return _resultado(
        traza, "optica.rendija.inversa", "Anchura de la rendija desde un mínimo",
        f"λ={lam} m, m={m}, θ={math.degrees(ang):.6g} deg", f"a={a:.6g} m, θ1={primero:.6g} deg",
        r"a\sin\theta_m=m\lambda",
        {"ancho_rendija_a_m": a, "angulo_primer_minimo_deg": primero},
        {"ancho_rendija_a_m": "m", "angulo_primer_minimo_deg": "deg"},
        a * math.sin(ang) / m, lam, "difracción de Fraunhofer")


def numero_cuantico_caja_1d(entrada: dict[str, Any], traza: Trace, hbar: float) -> dict[str, Any]:
    """Caja 1D: número cuántico cuya energía es la cinética clásica de la partícula."""
    if any(entrada.get(k) is not None for k in ("longitud_y_m", "longitud_z_m", "nx", "ny", "nz")):
        raise error("BAD_INPUT", "con «rapidez_m_s» la caja es 1D: solo masa_kg, longitud_x_m y rapidez_m_s")
    m, largo, v = num(entrada, "masa_kg"), num(entrada, "longitud_x_m"), num(entrada, "rapidez_m_s")
    _positivos(masa_kg=m, longitud_x_m=largo, rapidez_m_s=v)
    cinetica = m * v**2 / 2
    e1 = (math.pi * hbar) ** 2 / (2 * m * largo**2)
    n = math.sqrt(cinetica / e1)
    return _resultado(
        traza, "cuantica.caja_1d_numero_cuantico", "Número cuántico de una caja 1D a partir de la rapidez",
        f"m={m} kg, L={largo} m, v={v} m/s", f"E1={e1:.4g} J, n={n:.4g}", r"\tfrac12 mv^2=n^2E_1,\quad E_1=\frac{\pi^2\hbar^2}{2mL^2}",
        {"numero_cuantico_n": n, "energia_fundamental_J": e1, "energia_cinetica_J": cinetica},
        {"numero_cuantico_n": "1", "energia_fundamental_J": "J", "energia_cinetica_J": "J"},
        n**2 * e1, cinetica, "pozo infinito 1D; n estimado, no redondeado a entero")
