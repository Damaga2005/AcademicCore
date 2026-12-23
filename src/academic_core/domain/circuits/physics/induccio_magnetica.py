"""Módulo de Inducción Magnética, Ley de Faraday-Lenz, Inductancia y Circuitos RL — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 28: "La inducció magnètica" (pp. 959–994).
- Ley de Faraday-Lenz y campo eléctrico inducido no conservativo circular.
- FEM de movimiento sobre conductores deslizantes y frenado magnético exponencial.
- Generador de CA, bobinas giratorias e integración de flujo por carga Q = Delta_Phi / R.
- Autoinducción de geometrías canónicas (solenoide, toroide rectangular, cable coaxial).
- Inductancia mutua entre solenoides coaxiales y acoplamiento magnético.
- Energía magnética Um = (1/2)*L*I^2 y densidad electromagnética u = (1/2)*eps0*E^2 + B^2/(2*mu0).
- Circuitos RL (establecimiento y corte con disipación integral) y cuantización del flujo magnético (fluxón).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import avanzar, contraste, integral
from academic_core.domain.circuits.physics.contrato import (
    Trace,
    error,
    falta,
    num,
    req,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
PLANCK_H = _cte("h")            # J * s
E_CHARGE = _cte("e")           # C
FLUXON_0 = PLANCK_H / (2.0 * E_CHARGE)  # ~2.067833848e-15 Wb


_MU = (r"\mu_{0}", MU_0)


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def llei_faraday_camp_induit_no_conservatiu(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ley de Faraday-Lenz y campo eléctrico inducido no conservativo (Tipler §§28.2, 28.3)."""
    # Los diámetros y el solenoide se admiten tal como los da un enunciado
    R_regio = num(entrada, "diametro_region_m") / 2.0 if "diametro_region_m" in entrada else num(entrada, "R_regio")
    if "dI_dt" in entrada and "dB_dt" not in entrada:  # solenoide largo: B = mu0 n I
        db_dt = 4e-7 * math.pi * num(entrada, "n_vueltas_por_m") * num(entrada, "dI_dt")
    else:
        db_dt = num(entrada, "dB_dt")
    r = num(entrada, "diametro_m") / 2.0 if "diametro_m" in entrada else num(entrada, "r")
    N = num(entrada, "N")

    if R_regio <= 0 or r < 0 or N <= 0:
        raise error("BAD_INPUT", "R_regio > 0, r >= 0 y N > 0 requeridos")

    if r <= R_regio:
        area_con_flux = math.pi * r**2
        e_nc = (r / 2.0) * abs(db_dt)
        ubicacio = "interior"
    else:
        area_con_flux = math.pi * R_regio**2
        e_nc = (R_regio**2 / (2.0 * r)) * abs(db_dt)
        ubicacio = "exterior"

    dphi_dt = area_con_flux * db_dt
    fem_mod = N * abs(dphi_dt)
    fem_camino2 = N * e_nc * (2.0 * math.pi * r) if r > 0 else 0.0

    sello = contraste("faraday.camp_induit", f"E_nc={e_nc:.4e}", (fem_mod, fem_camino2))

    traza.add(
        kind="metodo",
        rule="faraday.induccion.no_conservativo",
        latex=LF.sistema(
            LF.ec(r"E_{nc}", r"\frac{«r»}{2}·|«db»|", {"r": ("r", r), "db": (r"\frac{\mathrm{d}B}{\mathrm{d}t}", db_dt)}, e_nc, "V/m")
            if r <= R_regio else
            LF.ec(r"E_{nc}", r"\frac{«R»^{2}}{2·«r»}·|«db»|", {"R": ("R", R_regio), "r": ("r", r),
                  "db": (r"\frac{\mathrm{d}B}{\mathrm{d}t}", db_dt)}, e_nc, "V/m"),
            LF.ec(r"|\mathcal{E}|", r"«N»·\pi·«r»^{2}·|«db»|", {"N": ("N", N), "r": (r"\min(r, R)", min(r, R_regio)),
                  "db": (r"\frac{\mathrm{d}B}{\mathrm{d}t}", db_dt)}, fem_mod, "V")),
        label=f"Campo eléctrico inducido ({ubicacio})",
        before=f"R_regio={R_regio*1e2} cm, dB/dt={db_dt} T/s, r={r*1e2} cm",
        after=f"E_nc={e_nc:.4e} V/m, FEM={fem_mod:.4e} V",
        why="Circulación del campo no conservativo igual a la variación de flujo Tipler Ec. 28.6.",
    )

    return {
        "valores": {
            "FEM_modul_V": fem_mod,
            "E_nc_V_m": e_nc,
            "dPhi_dt_Wb_s": dphi_dt,
            "ubicacio_interior": (ubicacio == "interior"),
        },
        "unidades": {
            "FEM_modul_V": "V",
            "E_nc_V_m": "V/m",
            "dPhi_dt_Wb_s": "Wb/s",
        },
        "sello": sello,
        "hipotesis": (("geometria_cilindrica_simetrica", "cumplida"),),
    }


def fem_moviment_vareta_rails_frenat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """FEM de movimiento sobre varilla deslizante, fuerza magnética y frenado exponencial (Tipler §28.4)."""
    B = num(entrada, "B")
    l_dist = num(entrada, "l")
    v = num(entrada, "v")
    R = num(entrada, "R")
    m = num(entrada, "m")

    if B <= 0 or l_dist <= 0 or R <= 0 or v < 0:
        raise error("BAD_INPUT", "B, l y R deben ser > 0, v >= 0")

    fem = B * l_dist * v
    corrent = fem / R
    fuerza_freno = (B**2 * l_dist**2 * v) / R
    potencia_joule = corrent**2 * R

    # lo que gasta la resistencia es lo que quita el freno; y si se suelta, frena según m·v′ = −F(v)
    pares = [(fuerza_freno * v, potencia_joule)]
    if m > 0 and v > 0:
        tau = m * R / (B**2 * l_dist**2)
        final = avanzar(lambda _t, y: (y[1], -(B * l_dist) ** 2 * y[1] / (R * m), (B * l_dist * y[1]) ** 2 / R), (0.0, v, 0.0), 40.0 * tau, 4000)
        pares += [(v * tau, final[0]), (0.5 * m * v**2, final[2])]
    sello = contraste("fem.moviment.rails", f"fem={fem:.4f} V", *pares, rel=1e-7)
    traza.add(
        kind="metodo",
        rule="fem.moviment.vareta",
        latex=LF.sistema(
            LF.ec(r"\mathcal{E}", "«B»·«l»·«v»", {"B": ("B", B), "l": ("l", l_dist), "v": ("v", v)}, fem, "V"),
            LF.ec("I", r"\frac{«e»}{«R»}", {"e": (r"\mathcal{E}", fem), "R": ("R", R)}, corrent, "A"),
            LF.ec("F", r"\frac{«B»^{2}·«l»^{2}·«v»}{«R»}", {"B": ("B", B), "l": ("l", l_dist), "v": ("v", v), "R": ("R", R)},
                  fuerza_freno, "N"),
            LF.ec("P", r"«I»^{2}·«R»", {"I": ("I", corrent), "R": ("R", R)}, potencia_joule, "W")),
        label="FEM de movimiento y transducción de potencia",
        before=f"B={B} T, l={l_dist} m, v={v} m/s, R={R} Ohm",
        after=f"fem={fem:.4f} V, I={corrent*1e3:.2f} mA, F_freno={fuerza_freno:.4e} N, P={potencia_joule:.4e} W",
        why="Trabajo de la fuerza de Lorentz sobre cargas libres Tipler Ec. 28.7.",
    )

    valores: dict[str, Any] = {
        "fem_V": fem,
        "corrent_A": corrent,
        "forca_frenat_N": fuerza_freno,
        "potencia_W": potencia_joule,
    }
    unidades: dict[str, str] = {
        "fem_V": "V",
        "corrent_A": "A",
        "forca_frenat_N": "N",
        "potencia_W": "W",
    }

    if m > 0 and v > 0:
        tau_freno = (m * R) / (B**2 * l_dist**2)
        distancia_parada = v * tau_freno
        e_cinetica_inicial = 0.5 * m * v**2
        valores["tau_frenat_s"] = tau_freno
        valores["distancia_parada_total_m"] = distancia_parada
        valores["energia_cinetica_inicial_J"] = e_cinetica_inicial
        unidades["tau_frenat_s"] = "s"
        unidades["distancia_parada_total_m"] = "m"
        unidades["energia_cinetica_inicial_J"] = "J"

    if "tau_frenat_s" not in valores:                        # sin masa o parada no hay frenado que dibujar
        return {"valores": valores, "unidades": unidades, "sello": sello, "hipotesis": (("resistencia_de_rails_negligible", "cumplida"),)}
    _tau_f = valores["tau_frenat_s"]
    _xs_g, _ys_g = _muestrear(lambda t: v * math.exp(-t / _tau_f), 0.0, 5.0 * _tau_f)
    grafica_fem = _grafica_xy([_serie_xy("v(t)", _xs_g, _ys_g)], "t (s)", "v (m/s)", "Frenado exponencial de la varilla en raíles")

    return {
        **({"grafica": grafica_fem} if grafica_fem is not None else {}),
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": (("resistencia_de_rails_negligible", "cumplida"),),
    }


def _area(entrada: dict[str, Any]) -> float:
    """Área obligatoria: ``area`` (m²) o ``radi`` (m) de una espira circular."""
    if entrada.get("area") is not None:
        return num(entrada, "area")
    if entrada.get("radi") is not None:
        return math.pi * num(entrada, "radi") ** 2
    raise error("MISSING_INPUT", "falta el dato «area» (o radi)")


def generador_corrent_altern_i_bobina_giratoria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Generador elemental de CA y medida de campo magnético por bobina giratoria (Tipler §28.4)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "generador_ca":
        N = num(entrada, "N")
        if N <= 0:
            raise error("BAD_INPUT", "el número de espiras debe ser positivo")
        B = num(entrada, "B")
        A = _area(entrada)

        if "frequencia_Hz" in entrada:
            f = float(entrada["frequencia_Hz"])
            omega = 2.0 * math.pi * f
        elif "rev_s" in entrada:
            f = float(entrada["rev_s"])
            omega = 2.0 * math.pi * f
        else:
            if entrada.get("omega") is None:
                raise falta("frequencia_Hz", "rev_s", "omega")
            omega = num(entrada, "omega")
            f = omega / (2.0 * math.pi)

        fem_max = N * abs(B) * A * abs(omega)  # amplitud: el signo de B solo cambia la fase
        fem_rms = fem_max / math.sqrt(2.0)

        # Faraday sobre el flujo N·B·A·cos(ωt): la derivada cuando pasa por cero y la media del cuadrado en una vuelta
        paso = 1e-3                                          # rad
        pico = omega * N * B * A * (math.cos(math.pi / 2 - paso) - math.cos(math.pi / 2 + paso)) / (2.0 * paso) if omega else 0.0
        media = integral(lambda a: (N * B * A * omega * math.sin(a)) ** 2, 0.0, 2.0 * math.pi) / (2.0 * math.pi)
        sello = contraste("generador.ca.sinusoidal", f"fem_max={fem_max:.2f} V", (fem_max, abs(pico)), (abs(fem_rms), math.sqrt(media)), rel=1e-6)
        traza.add(
            kind="metodo",
            rule="generador.ca.rotacio",
            latex=LF.sistema(
                LF.ec(r"\mathcal{E}_{\max}", "«N»·«B»·«A»·«w»", {"N": ("N", N), "B": ("B", B), "A": ("A", A), "w": (r"\omega", omega)},
                      fem_max, "V"),
                LF.ec(r"\mathcal{E}_{\mathrm{ef}}", r"\frac{«e»}{\sqrt{2}}", {"e": (r"\mathcal{E}_{\max}", fem_max)}, fem_rms, "V")),
            label="Generador de CA sinusoidal",
            before=f"N={N}, B={B} T, A={A:.4e} m2, f={f:.1f} Hz",
            after=f"fem_max={fem_max:.4f} V, fem_rms={fem_rms:.4f} V",
            why="Ley de Faraday en espira rotante con velocidad angular constante Tipler Ec. 28.10.",
        )
        return {
            "valores": {
                "fem_max_V": fem_max,
                "fem_rms_V": fem_rms,
                "omega_rad_s": omega,
                "frequencia_Hz": f,
            },
            "unidades": {
                "fem_max_V": "V",
                "fem_rms_V": "V",
                "omega_rad_s": "rad/s",
                "frequencia_Hz": "Hz",
            },
            "sello": sello,
            "hipotesis": (("rotacion_mecanica_uniforme", "cumplida"),),
        }

    elif mode == "bobina_giratoria":
        N = num(entrada, "N")
        R_circuit = num(entrada, "R_circuit")
        angle_deg = num(entrada, "angle_deg")
        A = _area(entrada)
        B = num(entrada, "B")
        if R_circuit <= 0:
            raise error("BAD_INPUT", "La resistencia del circuito debe ser positiva")
        # Parte de normal ∥ B (Φ = NBA) y gira θ: ΔΦ = NBA·(1 − cos θ) (90° → 1, 180° → 2)
        factor_angle = 1.0 - math.cos(math.radians(angle_deg))
        delta_phi = factor_angle * N * B * A
        q_total = delta_phi / R_circuit

        # la carga es la corriente sumada mientras gira: ∫N·B·A·sen θ dθ/R
        giro = integral(lambda a: N * B * A * math.sin(a) / R_circuit, 0.0, math.radians(angle_deg), 200)
        sello = contraste("bobina.giratoria.integrador", f"Q={q_total*1e6:.2f} uC", (q_total, giro, 1e-5 * N * B * A / R_circuit))
        traza.add(
            kind="metodo",
            rule="bobina.giratoria.flux",
            latex=LF.sistema(
                LF.ec(r"\Delta\Phi", r"\left(1 - \cos«t»\right)·«N»·«B»·«A»",
                      {"t": (r"\theta", angle_deg, "°"), "N": ("N", N), "B": ("B", B), "A": ("A", A)},
                      delta_phi, "Wb"),
                LF.ec("Q", r"\frac{«dp»}{«R»}", {"dp": (r"\Delta\Phi", delta_phi), "R": ("R", R_circuit)}, q_total, "C")),
            label="Integración de flujo por bobina giratoria",
            before=f"N={N}, B={B} T, A={A:.4e} m2, R={R_circuit} Ohm, giro={angle_deg}°",
            after=f"Delta_Phi={delta_phi:.4e} Wb, Q={q_total*1e6:.2f} microC",
            why="Carga total inducida dependiente sólo del cambio de flujo Tipler Exemple 28.7.",
        )
        return {
            "valores": {
                "Q_total_C": q_total,
                "Q_total_uC": q_total * 1e6,
                "Delta_Phi_Wb": delta_phi,
            },
            "unidades": {
                "Q_total_C": "C",
                "Q_total_uC": "uC",
                "Delta_Phi_Wb": "Wb",
            },
            "sello": sello,
            "hipotesis": (("resistencia_total_del_circuito_conocida", "cumplida"),
                          ("orientacion_inicial_normal_paralela_a_B", "supuesta")),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def autoinduccio_geometries_canoniques(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Autoinducción L de geometrías canónicas de inductores (Tipler §28.6)."""
    if "fem_V" in entrada:
        return modos_inversos.autoinduccion_desde_fem(entrada, traza)
    tipo = str(req(entrada, "tipo")).lower()

    if tipo == "solenoide":
        N = num(entrada, "N")
        l_longitud = num(entrada, "l")
        if "area" in entrada:
            A = float(entrada["area"])
        elif "radi" in entrada:
            A = math.pi * float(entrada["radi"])**2
        else:
            raise falta("area", "radi")

        km = num(entrada, "Km")
        if N <= 0 or l_longitud <= 0 or A <= 0 or km <= 0:
            raise error("BAD_INPUT", "N, l, área y Km deben ser positivos")
        mu_efectiva = km * MU_0
        n = N / l_longitud
        L_ind = mu_efectiva * (n**2) * A * l_longitud

        # por la energía: con 1 A, U = B²/(2μ)·volumen = L/2
        campo = mu_efectiva * n
        sello = contraste("autoinduccio.solenoide", f"L={L_ind*1e3:.4f} mH", (L_ind, 2.0 * campo**2 / (2.0 * mu_efectiva) * A * l_longitud))
        traza.add(
            kind="metodo",
            rule="inductancia.solenoide.geometria",
            latex=LF.sistema(
                LF.ec("n", r"\frac{«N»}{«l»}", {"N": ("N", N), "l": ("l", l_longitud)}, n, "m^{-1}"),
                LF.ec("L", "«K»·«mu»·«n»^{2}·«A»·«l»", {"K": ("K_{m}", km), "mu": _MU, "n": ("n", n), "A": ("A", A), "l": ("l", l_longitud)},
                      L_ind, "H")),
            label="Autoinducción de solenoide compacto",
            before=f"N={N}, l={l_longitud} m, A={A:.4e} m2, Km={km}",
            after=f"L={L_ind*1e3:.4f} mH ({L_ind:.6e} H)",
            why="Inductancia del solenoide largo Tipler Ec. 28.13.",
        )
        return {
            "valores": {
                "L_H": L_ind,
                "L_mH": L_ind * 1e3,
                "n_espires_per_metre": n,
            },
            "unidades": {
                "L_H": "H",
                "L_mH": "mH",
                "n_espires_per_metre": "m^-1",
            },
            "sello": sello,
            "hipotesis": (("campo_homogeneo_interior", "cumplida"),),
        }

    elif tipo == "toroide_rectangular":
        N = num(entrada, "N")
        a = num(entrada, "a")
        b = num(entrada, "b")
        H = num(entrada, "H")

        if a <= 0 or b <= a or H <= 0 or N <= 0:
            raise error("BAD_INPUT", "0 < a < b, H > 0 y N > 0 requeridos")

        L_ind = (MU_0 * N**2 * H / (2.0 * math.pi)) * math.log(b / a)
        # por la energía: con 1 A, el campo μ₀N/(2πr) sumado en coronas; r = a·e^w
        energia = integral(lambda w: (MU_0 * N / (2.0 * math.pi * a * math.exp(w))) ** 2 / (2.0 * MU_0) * 2.0 * math.pi * (a * math.exp(w)) ** 2 * H, 0.0, math.log(b / a), 20)
        sello = contraste("autoinduccio.toroide_rectangular", f"L={L_ind*1e3:.4f} mH", (L_ind, 2.0 * energia))

        traza.add(
            kind="metodo",
            rule="inductancia.toroide.rectangular",
            latex=LF.ec("L", r"\frac{«mu»·«N»^{2}·«H»}{2\pi}·\ln\frac{«b»}{«a»}",
                  {"mu": _MU, "N": ("N", N), "H": ("H", H), "a": ("a", a), "b": ("b", b)}, L_ind, "H"),
            label="Autoinducción de toroide rectangular",
            before=f"N={N}, a={a*1e2} cm, b={b*1e2} cm, H={H*1e2} cm",
            after=f"L={L_ind*1e3:.4f} mH",
            why="Integración de flujo radial en toroide Tipler Problema 53.",
        )
        return {
            "valores": {
                "L_H": L_ind,
                "L_mH": L_ind * 1e3,
            },
            "unidades": {
                "L_H": "H",
                "L_mH": "mH",
            },
            "sello": sello,
            "hipotesis": (("espiras_toroidales_densas", "cumplida"),),
        }

    elif tipo == "cable_coaxial":
        r1 = num(entrada, "r1")
        r2 = num(entrada, "r2")
        if r1 <= 0 or r2 <= r1:
            raise error("BAD_INPUT", "0 < r1 < r2 requeridos para cable coaxial")

        l_per_metre = (MU_0 / (2.0 * math.pi)) * math.log(r2 / r1)
        # por la energía entre los dos conductores, con 1 A y por metro; r = r1·e^w
        energia = integral(lambda w: (MU_0 / (2.0 * math.pi * r1 * math.exp(w))) ** 2 / (2.0 * MU_0) * 2.0 * math.pi * (r1 * math.exp(w)) ** 2, 0.0, math.log(r2 / r1), 20)
        sello = contraste("autoinduccio.cable_coaxial", f"L/l={l_per_metre*1e6:.2f} uH/m", (l_per_metre, 2.0 * energia))

        traza.add(
            kind="metodo",
            rule="inductancia.coaxial.longitud",
            latex=LF.ec(r"\frac{L}{l}", r"\frac{«mu»}{2\pi}·\ln\frac{«b»}{«a»}", {"mu": _MU, "a": ("r_{1}", r1), "b": ("r_{2}", r2)},
                  l_per_metre, "H/m"),
            label="Autoinducción por unidad de longitud en cable coaxial",
            before=f"r1={r1*1e3} mm, r2={r2*1e3} mm",
            after=f"L/l = {l_per_metre*1e6:.4f} microH/m",
            why="Integración de energía magnética entre conductores Tipler Problemas 80, 81.",
        )
        return {
            "valores": {
                "L_per_metre_H_m": l_per_metre,
                "L_per_metre_uH_m": l_per_metre * 1e6,
            },
            "unidades": {
                "L_per_metre_H_m": "H/m",
                "L_per_metre_uH_m": "uH/m",
            },
            "sello": sello,
            "hipotesis": (("conductores_coaxiales_infinitos", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Tipo '{tipo}' no soportado")


def inductancia_mutua_solenoides(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Inductancia mutua entre solenoides coaxiales concéntricos (Tipler §28.6)."""
    l_long = num(entrada, "l")
    N1 = num(entrada, "N1")
    r1 = num(entrada, "r1")
    N2 = num(entrada, "N2")
    r2 = num(entrada, "r2")

    if l_long <= 0 or N1 <= 0 or N2 <= 0 or r1 <= 0 or r2 <= r1:
        raise error("BAD_INPUT", "0 < r1 < r2, l > 0, N1, N2 > 0 requeridos")

    n1 = N1 / l_long
    n2 = N2 / l_long
    a1 = math.pi * r1**2
    a2 = math.pi * r2**2

    M_mutua = MU_0 * n1 * n2 * a1 * l_long
    L1 = MU_0 * (n1**2) * a1 * l_long
    L2 = MU_0 * (n2**2) * a2 * l_long

    k_acoblament = M_mutua / math.sqrt(L1 * L2)
    # reciprocidad: el flujo en el de fuera cuando la corriente va por el de dentro, y al revés; y k = r1/r2 si miden lo mismo
    ida, vuelta = N2 * (MU_0 * n1) * a1, N1 * (MU_0 * n2) * a1
    sello = contraste("inductancia.mutua.coaxial", f"M={M_mutua*1e3:.4f} mH", (M_mutua, ida), (M_mutua, vuelta), (k_acoblament, r1 / r2))

    traza.add(
        kind="metodo",
        rule="inductancia.mutua.solenoides",
        latex=LF.sistema(
            LF.ec("M", r"«mu»·\frac{«N1»}{«l»}·\frac{«N2»}{«l»}·\pi·«r1»^{2}·«l»",
                  {"mu": _MU, "N1": ("N_{1}", N1), "N2": ("N_{2}", N2), "l": ("l", l_long), "r1": ("r_{1}", r1)}, M_mutua, "H"),
            LF.ec("L_{1}", r"«mu»·\left(\frac{«N1»}{«l»}\right)^{2}·\pi·«r1»^{2}·«l»",
                  {"mu": _MU, "N1": ("N_{1}", N1), "l": ("l", l_long), "r1": ("r_{1}", r1)}, L1, "H"),
            LF.ec("L_{2}", r"«mu»·\left(\frac{«N2»}{«l»}\right)^{2}·\pi·«r2»^{2}·«l»",
                  {"mu": _MU, "N2": ("N_{2}", N2), "l": ("l", l_long), "r2": ("r_{2}", r2)}, L2, "H"),
            LF.ec("k", r"\frac{«M»}{\sqrt{«L1»·«L2»}}", {"M": ("M", M_mutua), "L1": ("L_{1}", L1), "L2": ("L_{2}", L2)}, k_acoblament)),
        label="Inductancia mutua entre solenoides coaxiales",
        before=f"l={l_long} m, N1={N1}, r1={r1*1e2} cm, N2={N2}, r2={r2*1e2} cm",
        after=f"M={M_mutua*1e3:.4f} mH, k={k_acoblament:.4f}",
        why="Flujo mutuo limitado por la sección transversal del solenoide interno Tipler Ec. 28.18.",
    )

    return {
        "valores": {
            "M_H": M_mutua,
            "M_mH": M_mutua * 1e3,
            "L1_H": L1,
            "L2_H": L2,
            "coeficient_acoblament_k": k_acoblament,
        },
        "unidades": {
            "M_H": "H",
            "M_mH": "mH",
            "L1_H": "H",
            "L2_H": "H",
            "coeficient_acoblament_k": "adimensional",
        },
        "sello": sello,
        "hipotesis": (("solenoides_coaxiales_misma_longitud", "cumplida"),),
    }


def energia_densitat_magnetica_inductor(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía magnética en inductores y densidad de energía electromagnética (Tipler §28.7)."""
    if "L" in entrada and "I" in entrada:
        L = float(entrada["L"])
        I = float(entrada["I"])
        um_energia = 0.5 * L * I**2
        sello = contraste("energia.magnetica.inductor", f"Um={um_energia:.4f} J", (um_energia, integral(lambda i: L * i, 0.0, I, 4)))      # el trabajo de subir la corriente

        traza.add(
            kind="metodo",
            rule="energia.inductor.corrent",
            latex=LF.ec("U_{m}", r"\frac{1}{2}·«L»·«I»^{2}", {"L": ("L", L), "I": ("I", I)}, um_energia, "J"),
            label="Energía magnética almacenada en inductor",
            before=f"L={L} H, I={I} A",
            after=f"Um = (1/2)*L*I² = {um_energia:.6e} J",
            why="Trabajo necesario para establecer la corriente contra la f.c.e.m. Tipler Ec. 28.21.",
        )
        return {
            "valores": {"energia_magnetica_J": um_energia},
            "unidades": {"energia_magnetica_J": "J"},
            "sello": sello,
            "hipotesis": (("inductor_lineal_sin_saturacion", "cumplida"),),
        }
    else:
        B = num(entrada, "B")
        E = num(entrada, "E")
        volum = num(entrada, "volum")

        um = (B**2) / (2.0 * MU_0)
        ue = 0.5 * EPSILON_0 * (E**2)
        u_tot = ue + um
        energia_total = u_tot * volum
        # la magnética, como la eléctrica de un campo E = c·B; la suma, la norma de (E, cB)
        sello = contraste("densitat.energia.electromagnetica", f"u={u_tot:.2f} J/m3", (u_tot, 0.5 * EPSILON_0 * math.hypot(E, _cte("c") * B) ** 2), rel=1e-8)

        traza.add(
            kind="metodo",
            rule="densitat.electromagnetica.combinada",
            latex=LF.sistema(
                LF.ec("u_{e}", r"\frac{1}{2}·«e0»·«E»^{2}", {"e0": (r"\varepsilon_{0}", EPSILON_0), "E": ("E", E)}, ue, "J/m^{3}"),
                LF.ec("u_{m}", r"\frac{«B»^{2}}{2·«mu»}", {"B": ("B", B), "mu": _MU}, um, "J/m^{3}"),
                LF.ec("U", r"\left(«ue» + «um»\right)·«V»", {"ue": ("u_{e}", ue), "um": ("u_{m}", um), "V": ("V", volum)}, energia_total, "J")),
            label="Densidad de energía electromagnética",
            before=f"E={E:.2e} V/m, B={B} T, Volum={volum*1e3:.2f} L",
            after=f"ue={ue:.2f} J/m³, um={um:.2f} J/m³ => u_tot={u_tot:.2f} J/m³, U_tot={energia_total:.4f} J",
            why="Densidades combinadas de campos electrostático y magnetostático Tipler Ec. 28.22.",
        )
        return {
            "valores": {
                "densitat_electrica_J_m3": ue,
                "densitat_magnetica_J_m3": um,
                "densitat_total_J_m3": u_tot,
                "energia_volum_J": energia_total,
            },
            "unidades": {
                "densitat_electrica_J_m3": "J/m^3",
                "densitat_magnetica_J_m3": "J/m^3",
                "densitat_total_J_m3": "J/m^3",
                "energia_volum_J": "J",
            },
            "sello": sello,
            "hipotesis": (("campos_uniformes_en_el_volumen", "cumplida"),),
        }


def transitori_circuit_rl_i_superconductivitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transitorios en circuitos RL y cuantización de flujo magnético en superconductores (Tipler §§28.8, 28.9)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "transitori_rl":
        tipus = str(req(entrada, "tipus")).lower()
        L = num(entrada, "L")
        R = num(entrada, "R")
        t = num(entrada, "t")

        if L <= 0 or R <= 0 or t < 0:
            raise error("BAD_INPUT", "L y R deben ser > 0, t >= 0")

        tau = L / R

        if tipus not in ("establiment", "extincio", "descarrega", "desconnexio"):
            raise error("BAD_INPUT", f"tipus «{tipus}» no soportado (establiment, extincio)")
        if tipus == "establiment":
            fem = num(entrada, "fem")
            i_final = fem / R
            exp_f = math.exp(-t / tau)
            i_t = i_final * (1.0 - exp_f)
            di_dt = (fem / L) * exp_f
            v_l = L * di_dt
            v_r = i_t * R

            hasta = min(t, 40.0 * tau)
            otra = avanzar(lambda _t, y: ((fem - R * y[0]) / L,), (0.0,), hasta)[0]                  # la ecuación del circuito, paso a paso
            sello = contraste("transitori.rl.establiment", f"I(t)={i_t:.4f} A", (i_t, otra), (v_l + v_r, fem), rel=1e-7)
            traza.add(
                kind="metodo",
                rule="circuit.rl.establiment",
                latex=LF.sistema(
                    LF.ec(r"\tau", r"\frac{«L»}{«R»}", {"L": ("L", L), "R": ("R", R)}, tau, "s"),
                    LF.ec("I(t)", r"\frac{«e»}{«R»}·\left(1 - \mathrm{e}^{-«t»/«tau»}\right)",
                          {"e": (r"\mathcal{E}", fem), "R": ("R", R), "t": ("t", t), "tau": (r"\tau", tau)}, i_t, "A"),
                    LF.ec("V_{L}", r"«e»·\mathrm{e}^{-«t»/«tau»}", {"e": (r"\mathcal{E}", fem), "t": ("t", t), "tau": (r"\tau", tau)}, v_l, "V"),
                    LF.ec("V_{R}", "«I»·«R»", {"I": ("I(t)", i_t), "R": ("R", R)}, v_r, "V")),
                label="Establecimiento de corriente en circuito RL",
                before=f"L={L*1e3} mH, R={R} Ohm, fem={fem} V, t={t*1e3:.4f} ms",
                after=f"tau={tau*1e6:.1f} us, I(t)={i_t:.4f} A, VL={v_l:.4f} V, VR={v_r:.4f} V",
                why="Respuesta transitoria de circuito inductivo Tipler Ec. 28.25.",
            )
            return {
                "valores": {
                    "tau_s": tau,
                    "tau_us": tau * 1e6,
                    "I_final_A": i_final,
                    "I_t_A": i_t,
                    "V_L_V": v_l,
                    "V_R_V": v_r,
                    "dI_dt_A_s": di_dt,
                },
                "unidades": {
                    "tau_s": "s",
                    "tau_us": "us",
                    "I_final_A": "A",
                    "I_t_A": "A",
                    "V_L_V": "V",
                    "V_R_V": "V",
                    "dI_dt_A_s": "A/s",
                },
                "sello": sello,
                "hipotesis": (("resistencia_e_inductancia_lineales", "cumplida"),),
            }
        elif tipus in ("extincio", "descarrega", "desconnexio"):
            i0 = num(entrada, "I0")
            exp_f = math.exp(-t / tau)
            i_t = i0 * exp_f
            u_inicial = 0.5 * L * i0**2
            u_t = 0.5 * L * i_t**2
            w_dissipada = u_inicial - u_t
            hasta = min(t, 40.0 * tau)
            otra, calor = avanzar(lambda _t, y: (-R * y[0] / L, R * y[0] ** 2), (i0, 0.0), hasta)    # la ecuación del circuito, paso a paso
            sello = contraste("transitori.rl.desconnexio", f"I(t)={i_t:.4f} A", (i_t, otra, 0.1 * i0), (w_dissipada, calor), rel=1e-7)

            traza.add(
                kind="metodo",
                rule="circuit.rl.extincio",
                latex=LF.sistema(
                    LF.ec(r"\tau", r"\frac{«L»}{«R»}", {"L": ("L", L), "R": ("R", R)}, tau, "s"),
                    LF.ec("I(t)", r"«I0»·\mathrm{e}^{-«t»/«tau»}", {"I0": ("I_{0}", i0), "t": ("t", t), "tau": (r"\tau", tau)}, i_t, "A"),
                    LF.ec(r"W_{\mathrm{dis}}", r"\frac{1}{2}·«L»·\left(«I0»^{2} - «I»^{2}\right)", {"L": ("L", L), "I0": ("I_{0}", i0),
                          "I": ("I(t)", i_t)}, w_dissipada, "J")),
                label="Extinción de corriente RL y disipación",
                before=f"L={L*1e3} mH, R={R} Ohm, I0={i0} A, t={t*1e3:.4f} ms",
                after=f"I(t)={i_t:.4f} A, W_dissipada={w_dissipada:.4e} J",
                why="Disipación de toda la energía magnética como calor Joule Tipler Ec. 28.28.",
            )
            return {
                "valores": {
                    "tau_s": tau,
                    "I_t_A": i_t,
                    "energia_restant_J": u_t,
                    "energia_dissipada_J": w_dissipada,
                },
                "unidades": {
                    "tau_s": "s",
                    "I_t_A": "A",
                    "energia_restant_J": "J",
                    "energia_dissipada_J": "J",
                },
                "sello": sello,
                "hipotesis": (("disipacion_pura_en_resistencia", "cumplida"),),
            }

    elif mode == "fluxo_superconductor":
        n_quants = int(req(entrada, "n"))
        phi_total = n_quants * FLUXON_0
        sello = contraste("superconductor.fluxo", f"Phi={phi_total:.4e} Wb", (phi_total, n_quants * math.pi * _cte("hbar") / E_CHARGE))

        traza.add(
            kind="metodo",
            rule="superconductor.quantitzacio_flux",
            latex=LF.ec(r"\Phi", r"«n»·\frac{«h»}{2·«e»}", {"n": ("n", n_quants), "h": ("h", PLANCK_H), "e": ("e", E_CHARGE)},
                  phi_total, "Wb"),
            label="Cuantización de flujo en superconductor",
            before=f"n={n_quants} cuantos",
            after=f"Phi = n * (h/2e) = {phi_total:.6e} Wb (Phi0={FLUXON_0:.6e} Wb)",
            why="Cuantización topológica del flujo magnético por pares de Cooper Tipler Ec. 28.29.",
        )
        return {
            "valores": {
                "fluxo_elemental_Phi0_Wb": FLUXON_0,
                "flux_total_Wb": phi_total,
                "n_quants": n_quants,
            },
            "unidades": {
                "fluxo_elemental_Phi0_Wb": "Wb",
                "flux_total_Wb": "Wb",
                "n_quants": "quants",
            },
            "sello": sello,
            "hipotesis": (("superconductor_tipo_I_o_II_anular", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")
