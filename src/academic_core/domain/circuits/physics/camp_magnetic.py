"""Módulo de Campo Magnético, Fuerza de Lorentz y Dinámica de Cargas — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 26: "El camp magnètic" (pp. 887–916).
- Fuerza de Lorentz sobre partículas libres F = q(v x B) y sobre elementos de corriente F = I(L x B).
- Movimiento circular y helicoidal en campo magnético uniforme (radio y frecuencia de ciclotrón).
- Selector de velocidades de Wien (camps encreuats v = E / B).
- Medida clásica de la relación q/m del electrón mediante el experimento de Thomson (1897).
- Espectrómetro de masas y separación espacial de isótopos con detección diametral 2r.
- Ciclotrón de Lawrence: resonancia, ganancia de energía cinética K_max y número de vueltas.
- Momento dipolar magnético mu = NIA, par de fuerzas tau = mu x B y energía potencial U = -mu * B.
- Efecto Hall clásico (voltaje VH, coeficiente RH) y constante de Von Klitzing (Hall cuántico).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import avanzar, contraste
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
    vector,
)

from academic_core.domain.circuits.physics.constantes import valor as _cte
E_CHARGE = _cte("e")       # C
M_ELECTRON = 9.1093837015e-31    # kg
M_PROTON = 1.67262192369e-27     # kg
R_VON_KLITZING_90 = _cte("r_k90")   # Ohm (patrón convencional exacto de resistencia)


def _carga_con_masa(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """La fuerza con vectores, q(E + v × B), y lo que hace con la masa: aceleración y, si solo hay campo magnético, el giro."""
    q, m = num(entrada, "q"), num(entrada, "m_kg")
    if not q:
        raise error("BAD_INPUT", "sin carga no hay fuerza: la carga tiene que ser distinta de cero")
    if m <= 0:
        raise error("BAD_INPUT", "la masa tiene que ser mayor que cero")
    v, B, E = (vector(entrada, k) for k in ("v_vec", "B_vec", "E_vec"))
    v, B, E = ([*u, 0.0, 0.0, 0.0][:3] for u in (v, B, E))
    vB = [v[1] * B[2] - v[2] * B[1], v[2] * B[0] - v[0] * B[2], v[0] * B[1] - v[1] * B[0]]
    mv, mB, mE = (math.hypot(*u) for u in (v, B, E))
    vB = [0.0 if abs(c) <= 1e-14 * mv * mB else c for c in vB]
    F = [q * (e + c) for e, c in zip(E, vB, strict=True)]
    F = [0.0 if abs(f) <= 1e-13 * abs(q) * (mE + mv * mB) else f for f in F]
    modulo, a = math.hypot(*F), [f / m for f in F]
    valores: dict[str, Any] = {"F_x_N": F[0], "F_y_N": F[1], "F_z_N": F[2], "F_modul_N": modulo, "aceleracion_x_m_s2": a[0], "aceleracion_y_m_s2": a[1], "aceleracion_z_m_s2": a[2], "aceleracion_modulo_m_s2": modulo / m}
    unidades = {**{k: "N" for k in ("F_x_N", "F_y_N", "F_z_N", "F_modul_N")}, **{k: "m/s²" for k in valores if k.startswith("aceleracion")}}
    letras = {"q": ("q", q)} | LF.componentes("v", "v", tuple(v)) | LF.componentes("B", "B", tuple(B))
    traza.add(kind="metodo", rule="lorentz.particula.vectorial", label="Fuerza sobre la carga", before="", after=f"|F| = {modulo:.4e} N",
              why="Es q por el producto vectorial de la velocidad y el campo" if not mE else "A la fuerza magnética se le suma la eléctrica, q·E",
              latex=LF.ec_vector(r"\vec{F}", r"q\,\vec{v}\times\vec{B}", [f"«q»·({p})" for p in LF.plantillas_cruz("v", "B")], letras, tuple(F), "N") if not mE else r"\vec{F} = q\,(\vec{E} + \vec{v}\times\vec{B})")
    traza.add(kind="metodo", rule="lorentz.aceleracion", label="Aceleración", before="", after=f"|a| = {modulo / m:.4e} m/s²", why="Segunda ley de Newton",
              latex=LF.ec("a", r"\frac{«F»}{«m»}", {"F": ("F", modulo), "m": ("m", m)}, modulo / m, "m/s²"))
    pares = [(sum(f * u for f, u in zip(F, v, strict=True)), q * sum(e * u for e, u in zip(E, v, strict=True)), abs(q) * mv * (mE + mv * mB)),
             (sum(f * b for f, b in zip(F, B, strict=True)), q * sum(e * b for e, b in zip(E, B, strict=True)), abs(q) * mB * (mE + mv * mB))]
    avisos = []
    if mv > 0.1 * _cte("c"):
        avisos.append("va a más de la décima parte de la velocidad de la luz: la masa y el radio reales son mayores que los de esta cuenta")
    if not mE and mv and mB:
        recta = [-c if c else 0.0 for c in vB]
        for eje, c in zip("xyz", recta, strict=True):
            valores[f"campo_electrico_para_ir_recta_{eje}_V_m"], unidades[f"campo_electrico_para_ir_recta_{eje}_V_m"] = c, "V/m"
        valores["campo_electrico_para_ir_recta_modulo_V_m"], unidades["campo_electrico_para_ir_recta_modulo_V_m"] = math.hypot(*recta), "V/m"
        traza.add(kind="metodo", rule="lorentz.recta", label="Campo eléctrico para que siga recta", before="", after=f"|E| = {math.hypot(*recta):.4e} V/m", why="La fuerza eléctrica tiene que ser la contraria de la magnética", latex=r"\vec{E} = -\vec{v}\times\vec{B}")
        cruzada = math.hypot(*vB) / mB                       # la parte de la velocidad perpendicular al campo
        if cruzada:
            radio, periodo = m * cruzada / (abs(q) * mB), 2 * math.pi * m / (abs(q) * mB)
            valores |= {"radio_del_giro_m": radio, "periodo_s": periodo, "frecuencia_Hz": 1 / periodo}
            unidades |= {"radio_del_giro_m": "m", "periodo_s": "s", "frecuencia_Hz": "Hz"}
            traza.add(kind="metodo", rule="lorentz.radio", label="Radio del giro", before="", after=f"r = {radio:.4e} m", why="La fuerza magnética es la que hace girar: |q|·v⊥·B = m·v⊥²/r. Solo cuenta la parte de la velocidad perpendicular al campo",
                      latex=LF.ec("r", r"\frac{«m»·«v»}{|«q»|·«B»}", {"m": ("m", m), "v": (r"v_\perp", cruzada), "q": ("q", q), "B": ("B", mB)}, radio, "m"))
            traza.add(kind="metodo", rule="lorentz.periodo", label="Periodo", before="", after=f"T = {periodo:.4e} s", why="Una vuelta de longitud 2πr a la rapidez v⊥; no depende de la velocidad",
                      latex=LF.ec("T", r"\frac{2\pi·«m»}{|«q»|·«B»}", {"m": ("m", m), "q": ("q", q), "B": ("B", mB)}, periodo, "s"))
            pares += [(m * cruzada**2 / radio, modulo, modulo), (2 * math.pi * radio / periodo, cruzada, cruzada)]
            a_lo_largo = abs(sum(x * y for x, y in zip(v, B, strict=True))) / mB
            if a_lo_largo > 1e-12 * mv:
                valores["paso_de_la_helice_m"], unidades["paso_de_la_helice_m"] = a_lo_largo * periodo, "m"
                traza.add(kind="metodo", rule="lorentz.paso", label="Lo que avanza en cada vuelta", before="", after=f"p = {a_lo_largo * periodo:.4e} m", why="A lo largo del campo no hay fuerza: gira y avanza a la vez, una hélice", latex=r"p = v_\parallel\, T")
    return {"valores": valores, "unidades": unidades, "avisos": avisos,
            "sello": contraste("la fuerza magnética no trabaja", "la potencia de la fuerza es solo la del campo eléctrico, y la fuerza basta para el giro", *pares, rel=1e-9),
            "hipotesis": (("velocidad mucho menor que la de la luz", "supuesta"), ("no se cuenta el peso", "supuesta"))}


def forca_lorentz_particula_i_fil(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fuerza magnética de Lorentz sobre carga libre o sobre conductor rectilíneo (Tipler §26.1)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "particula_con_masa":
        return _carga_con_masa(entrada, traza)
    if mode == "particula":
        q = num(entrada, "q")
        if "v_vec" in entrada and "B_vec" in entrada:
            vx, vy, vz = [float(x) for x in entrada["v_vec"]]
            bx, by, bz = [float(x) for x in entrada["B_vec"]]

            fx = q * (vy * bz - vz * by)
            fy = q * (vz * bx - vx * bz)
            fz = q * (vx * by - vy * bx)
            f_mod = math.sqrt(fx**2 + fy**2 + fz**2)

            dot_v = fx * vx + fy * vy + fz * vz
            dot_b = fx * bx + fy * by + fz * bz
            v_mod = math.sqrt(vx**2 + vy**2 + vz**2)
            b_mod = math.sqrt(bx**2 + by**2 + bz**2)
            dot_vb = vx * bx + vy * by + vz * bz
            cos_theta = dot_vb / (v_mod * b_mod) if (v_mod > 0 and b_mod > 0) else 1.0
            cos_theta = max(-1.0, min(1.0, cos_theta))
            sin_theta = math.sqrt(max(0.0, 1.0 - cos_theta**2))
            f_mod_camino2 = abs(q) * v_mod * b_mod * sin_theta

            tope = abs(q) * v_mod * b_mod
            sello = contraste("lorentz.particula.vectorial", f"F_mod={f_mod:.4e}, dot_v={dot_v:.2e}",
                              (f_mod, f_mod_camino2, 20.0 * tope), (dot_v, 0.0, tope * v_mod), (dot_b, 0.0, tope * b_mod))

            traza.add(
                kind="metodo",
                rule="lorentz.particula.vectorial",
                latex=LF.ec_vector(r"\vec{F}", r"q\,\vec{v}\times\vec{B}",
                            [f"«q»·({p})" for p in LF.plantillas_cruz("v", "B")],
                            LF.componentes("v", "v", (vx, vy, vz)) | LF.componentes("B", "B", (bx, by, bz)) | {"q": ("q", q)},
                            (fx, fy, fz), "N"),
                label="Fuerza de Lorentz sobre carga puntual",
                before=f"q={q:.2e} C, v=[{vx:.2e}, {vy:.2e}, {vz:.2e}], B=[{bx:.2e}, {by:.2e}, {bz:.2e}]",
                after=f"F=[{fx:.4e}, {fy:.4e}, {fz:.4e}] N (|F|={f_mod:.4e} N, F.v=0)",
                why="Producto vectorial directo q*(v x B) y condición de trabajo nulo (Tipler Ec. 26.1).",
            )
            return {
                "valores": {
                    "F_x_N": fx,
                    "F_y_N": fy,
                    "F_z_N": fz,
                    "F_modul_N": f_mod,
                    "potencia_mecanica_W": dot_v,
                },
                "unidades": {
                    "F_x_N": "N",
                    "F_y_N": "N",
                    "F_z_N": "N",
                    "F_modul_N": "N",
                    "potencia_mecanica_W": "W",
                },
                "sello": sello,
                "hipotesis": (("trabajo_magnetico_nulo", "cumplida"),),
            }
        else:
            v_mod = num(entrada, "v")
            b_mod = num(entrada, "B")
            theta_deg = num(entrada, "theta_deg")
            theta_rad = math.radians(theta_deg)
            f_mod = abs(q * v_mod * b_mod * math.sin(theta_rad))

            # v × B con B a lo largo de x: solo cuenta la parte de v que no va con B
            sello = contraste("lorentz.particula.escalar", f"F={f_mod:.4e}", (f_mod, _transversal(q, v_mod, b_mod, theta_rad), 20.0 * q * v_mod * b_mod))
            traza.add(
                kind="metodo",
                rule="lorentz.particula.escalar",
                latex=LF.ec("F", r"|«q»|·«v»·«B»·\operatorname{sen} «th»",
                      {"q": ("q", q), "v": ("v", v_mod), "B": ("B", b_mod), "th": (r"\theta", theta_deg, "°")}, f_mod, "N"),
                label="Fuerza de Lorentz escalar",
                before=f"q={q:.2e} C, v={v_mod:.2e} m/s, B={b_mod} T, theta={theta_deg}°",
                after=f"F={f_mod:.4e} N",
                why="Módulo de la fuerza magnética Tipler Ec. 26.1.",
            )
            return {
                "valores": {"F_modul_N": f_mod},
                "unidades": {"F_modul_N": "N"},
                "sello": sello,
                "hipotesis": (("regimen_no_relativista", "cumplida"),),
            }

    elif mode == "fil":
        corrent = num(entrada, "I")
        if "L_vec" in entrada and "B_vec" in entrada:
            lx, ly, lz = [float(x) for x in entrada["L_vec"]]
            bx, by, bz = [float(x) for x in entrada["B_vec"]]

            fx = corrent * (ly * bz - lz * by)
            fy = corrent * (lz * bx - lx * bz)
            fz = corrent * (lx * by - ly * bx)
            f_mod = math.sqrt(fx**2 + fy**2 + fz**2)
            l_mod = math.sqrt(lx**2 + ly**2 + lz**2)
            b_mod = math.sqrt(bx**2 + by**2 + bz**2)
            dot_lb = lx * bx + ly * by + lz * bz
            cos_t = dot_lb / (l_mod * b_mod) if (l_mod > 0 and b_mod > 0) else 1.0
            sin_t = math.sqrt(max(0.0, 1.0 - cos_t**2))
            f_mod_camino2 = abs(corrent) * l_mod * b_mod * sin_t

            sello = contraste("lorentz.fil.vectorial", f"F={f_mod:.4e}", (f_mod, f_mod_camino2, 20.0 * corrent * l_mod * b_mod))
            traza.add(
                kind="metodo",
                rule="lorentz.fil.vectorial",
                latex=LF.ec_vector(r"\vec{F}", r"I\,\vec{L}\times\vec{B}",
                            [f"«I»·({p})" for p in LF.plantillas_cruz("L", "B")],
                            LF.componentes("L", "L", (lx, ly, lz)) | LF.componentes("B", "B", (bx, by, bz)) | {"I": ("I", corrent)},
                            (fx, fy, fz), "N"),
                label="Fuerza magnética sobre conductor rectilíneo",
                before=f"I={corrent} A, L=[{lx}, {ly}, {lz}], B=[{bx}, {by}, {bz}]",
                after=f"F=[{fx:.4e}, {fy:.4e}, {fz:.4e}] N (|F|={f_mod:.4e} N)",
                why="Fuerza de Lorentz sobre hilo conductor con corriente Tipler Ec. 26.4.",
            )
            return {
                "valores": {
                    "F_x_N": fx,
                    "F_y_N": fy,
                    "F_z_N": fz,
                    "F_modul_N": f_mod,
                },
                "unidades": {"F_x_N": "N", "F_y_N": "N", "F_z_N": "N", "F_modul_N": "N"},
                "sello": sello,
                "hipotesis": (("conductor_rectilineo_rigido", "cumplida"),),
            }
        else:
            L_mod = num(entrada, "L")
            b_mod = num(entrada, "B")
            theta_deg = num(entrada, "theta_deg")
            theta_rad = math.radians(theta_deg)
            f_mod = abs(corrent * L_mod * b_mod * math.sin(theta_rad))
            sello = contraste("lorentz.fil.escalar", f"F={f_mod:.4e}", (f_mod, _transversal(corrent, L_mod, b_mod, theta_rad), 20.0 * corrent * L_mod * b_mod))
            traza.add(
                kind="metodo",
                rule="lorentz.fil.escalar",
                latex=LF.ec("F", r"|«I»|·«L»·«B»·\operatorname{sen} «th»",
                      {"I": ("I", corrent), "L": ("L", L_mod), "B": ("B", b_mod), "th": (r"\theta", theta_deg, "°")}, f_mod, "N"),
                label="Fuerza sobre hilo escalar",
                before=f"I={corrent} A, L={L_mod} m, B={b_mod} T, theta={theta_deg}°",
                after=f"F={f_mod:.4e} N",
                why="Módulo F = I * L * B * sin(theta) Tipler Exemple 26.2.",
            )
            return {
                "valores": {"F_modul_N": f_mod},
                "unidades": {"F_modul_N": "N"},
                "sello": sello,
                "hipotesis": (("campo_homogeneo_a_lo_largo_del_hilo", "cumplida"),),
            }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def moviment_carrega_camp_magnetic(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Movimiento de una carga puntual en campo magnético uniforme (Tipler §26.2)."""
    m = num(entrada, "m")
    q = num(entrada, "q")
    B = num(entrada, "B")
    v_total = num(entrada, "v")
    theta_deg = num(entrada, "theta_deg")

    if m <= 0 or q == 0 or B <= 0:
        raise error("BAD_INPUT", "Masa y B deben ser mayores que cero, q != 0")

    theta_rad = math.radians(theta_deg)
    v_perp = abs(v_total * math.sin(theta_rad))
    v_para = v_total * math.cos(theta_rad)

    omega = abs(q) * B / m
    f_ciclotro = omega / (2.0 * math.pi)
    t_periodo = 1.0 / f_ciclotro
    r_radi = v_perp / omega
    pas_helix = v_para * t_periodo

    r_camino2 = (m * v_perp) / (abs(q) * B)
    # y la trayectoria, paso a paso: tras media vuelta está al otro lado, a un diámetro
    media = avanzar(lambda _t, y: (y[2], y[3], omega * y[3], -omega * y[2]), (0.0, 0.0, 0.0, v_perp), 0.5 * t_periodo)
    sello = contraste("moviment.ciclotronic.orbita", f"r={r_radi:.4f}", (r_radi, r_camino2), (2.0 * abs(r_radi), math.hypot(media[0], media[1])), rel=1e-8)

    traza.add(
        kind="metodo",
        rule="ciclotro.cinematica.circular",
        latex=LF.sistema(
            LF.ec(r"v_{\perp}", r"«v»·\operatorname{sen} «th»", {"v": ("v", v_total), "th": (r"\theta", theta_deg, "°")}, v_perp, "m/s"),
            LF.ec(r"\omega", r"\frac{|«q»|·«B»}{«m»}", {"q": ("q", q), "B": ("B", B), "m": ("m", m)}, omega, "rad/s"),
            LF.ec("r", r"\frac{«vp»}{«w»}", {"vp": (r"v_{\perp}", v_perp), "w": (r"\omega", omega)}, r_radi, "m"),
            LF.ec("T", r"\frac{2\pi}{«w»}", {"w": (r"\omega", omega)}, t_periodo, "s"),
            LF.ec("p", r"«v»·\cos «th»·«T»", {"v": ("v", v_total), "th": (r"\theta", theta_deg, "°"), "T": ("T", t_periodo)},
                  pas_helix, "m")),
        label="Órbita de ciclotrón y movimiento helicoidal",
        before=f"m={m:.2e} kg, q={q:.2e} C, B={B} T, v={v_total:.2e} m/s",
        after=f"r={r_radi:.4f} m, T={t_periodo:.4e} s, f={f_ciclotro/1e6:.3f} MHz, pas={pas_helix:.4f} m",
        why="Fuerza centrípeta magnética qvB = mv²/r e independencia de T respecto a v (Tipler Ecs. 26.6-26.8).",
    )

    e_cinetica_J = 0.5 * m * v_total**2
    e_cinetica_eV = e_cinetica_J / E_CHARGE

    return {
        "valores": {
            "radi_orbita_m": r_radi,
            "periode_s": t_periodo,
            "frequencia_Hz": f_ciclotro,
            "frequencia_MHz": f_ciclotro / 1e6,
            "omega_rad_s": omega,
            "pas_helix_m": pas_helix,
            "energia_cinetica_J": e_cinetica_J,
            "energia_cinetica_eV": e_cinetica_eV,
        },
        "unidades": {
            "radi_orbita_m": "m",
            "periode_s": "s",
            "frequencia_Hz": "Hz",
            "frequencia_MHz": "MHz",
            "omega_rad_s": "rad/s",
            "pas_helix_m": "m",
            "energia_cinetica_J": "J",
            "energia_cinetica_eV": "eV",
        },
        "sello": sello,
        "hipotesis": (
            ("campo_magnetico_uniforme", "cumplida"),
            ("regimen_no_relativista", "cumplida"),
        ),
    }


def selector_velocitats_wien(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Selector de velocidades de Wien en campos cruzados E y B (Tipler §26.2)."""
    E = num(entrada, "E")
    B = num(entrada, "B")

    if E <= 0 or B <= 0:
        raise error("BAD_INPUT", "Los campos E y B deben ser mayores que cero")

    v_sel = E / B
    v_particula = num(entrada, "v_particula")
    q = num(entrada, "q")
    if q == 0:
        raise error("BAD_INPUT", "la carga q no puede ser nula")

    f_elec = q * E
    f_magn = q * v_particula * B
    f_neta = f_magn - f_elec

    v_camino2 = abs(f_elec) / (abs(q) * B)
    sello = Seal(VERIFIED if math.isclose(v_sel, v_camino2, rel_tol=1e-12) else DISCREPANT, "selector.velocitats.wien", f"v={v_sel:.4e}")

    if abs(v_particula - v_sel) < 1e-9 * v_sel:
        desviacio = "sense_desviacio"
    elif v_particula > v_sel:
        desviacio = "desviacio_sentit_forca_magnetica"
    else:
        desviacio = "desviacio_sentit_forca_electrica"

    traza.add(
        kind="metodo",
        rule="selector.wien.camps_encreuats",
        latex=LF.sistema(
            r"q E = q v B \;\Longrightarrow\; v = \frac{E}{B}",
            LF.ec("v", r"\frac{«E»}{«B»}", {"E": ("E", E), "B": ("B", B)}, v_sel, "m/s")),
        label="Selector de velocidades de Wien",
        before=f"E={E:.2e} V/m, B={B} T",
        after=f"v_filtre={v_sel:.4e} m/s ({v_sel/1e3:.2f} km/s), estat={desviacio}",
        why="Equilibrio de fuerzas qE = qvB independiente de la masa y carga (Tipler Ec. 26.9).",
    )

    return {
        "valores": {
            "velocitat_selector_m_s": v_sel,
            "velocitat_selector_km_s": v_sel / 1e3,
            "forca_neta_N": f_neta,
            "desviacio_detectada": desviacio != "sense_desviacio",
        },
        "unidades": {
            "velocitat_selector_m_s": "m/s",
            "velocitat_selector_km_s": "km/s",
            "forca_neta_N": "N",
        },
        "sello": sello,
        "hipotesis": (("campos_ortogonales_perfectos", "cumplida"),),
    }


def _transversal(cuanto: float, largo: float, b: float, angulo: float) -> float:
    """|cuanto·(l × B)| con l en el plano xy y B a lo largo de x, por la identidad |l × B|² = l²B² − (l·B)²."""
    punto = largo * b * math.cos(angulo)
    return abs(cuanto) * math.sqrt(max(0.0, (largo * b - punto) * (largo * b + punto)))


def _desvio(qm: float, e: float, v0: float, x1: float, x2: float) -> float:
    """Lo que se desvía el haz, siguiendo su movimiento: entre las placas con aceleración y luego recto hasta la pantalla."""
    y, vy = avanzar(lambda _t, s: (s[1], qm * e), (0.0, 0.0), x1 / v0, 50)
    return y + vy * x2 / v0


def experiment_thomson_relacio_qm(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Experimento de Thomson para la determinación de la relación q/m del electrón (Tipler §26.2)."""
    E = num(entrada, "E")
    B = num(entrada, "B")
    x1 = num(entrada, "x1")
    x2 = num(entrada, "x2")

    if E <= 0 or B <= 0 or x1 <= 0 or x2 <= 0:
        raise error("BAD_INPUT", "E, B, x1 y x2 deben ser mayores que cero")

    v0 = E / B

    if "delta_y" in entrada:
        dy = float(entrada["delta_y"])
        factor_geom = x1 * (0.5 * x1 + x2)
        qm_exp = (dy * v0**2) / (E * factor_geom)
        sello = contraste("thomson.qm.mesura", f"qm={qm_exp:.4e}", (dy, _desvio(qm_exp, E, v0, x1, x2)))

        traza.add(
            kind="metodo",
            rule="thomson.qm.experimental",
            latex=LF.sistema(
                LF.ec("v_{0}", r"\frac{«E»}{«B»}", {"E": ("E", E), "B": ("B", B)}, v0, "m/s"),
                LF.ec(r"\frac{q}{m}", r"\frac{«dy»·«v0»^{2}}{«E»·«x1»·\left(\frac{«x1»}{2} + «x2»\right)}",
                      {"dy": (r"\Delta y", dy), "v0": ("v_{0}", v0), "E": ("E", E), "x1": ("x_{1}", x1), "x2": ("x_{2}", x2)},
                      qm_exp, "C/kg")),
            label="Medida de q/m de Thomson",
            before=f"E={E} V/m, B={B:.2e} T, x1={x1} m, x2={x2} m, Delta_y={dy*1e3} mm",
            after=f"v0={v0:.4e} m/s, q/m={qm_exp:.4e} C/kg",
            why="Determinación de la relación carga-masa del electrón (Tipler Ec. 26.10).",
        )
        return {
            "valores": {
                "v0_m_s": v0,
                "relacio_qm_C_kg": qm_exp,
                "valor_teoric_qm_e_me": E_CHARGE / M_ELECTRON,
                "error_percentatge": abs(qm_exp - (E_CHARGE / M_ELECTRON)) / (E_CHARGE / M_ELECTRON) * 100.0,
            },
            "unidades": {
                "v0_m_s": "m/s",
                "relacio_qm_C_kg": "C/kg",
                "valor_teoric_qm_e_me": "C/kg",
                "error_percentatge": "%",
            },
            "sello": sello,
            "hipotesis": (("trayectoria_parabolica_placas", "cumplida"),),
        }
    else:
        # Predicción sin Δy medido: la carga y la masa de la partícula son datos (antes se suponía un electrón).
        q_part = num(entrada, "q")
        m_part = num(entrada, "m")
        if m_part <= 0:
            raise error("BAD_INPUT", "la masa «m» debe ser > 0")
        qm_teorico = abs(q_part) / m_part
        dy1 = 0.5 * qm_teorico * (E / v0**2) * (x1**2)
        dy2 = qm_teorico * (E / v0**2) * x1 * x2
        dy_total = dy1 + dy2
        sello = contraste("thomson.desviacio.teorica", f"dy={dy_total*1e3:.2f} mm", (dy_total, _desvio(qm_teorico, E, v0, x1, x2)))

        traza.add(
            kind="metodo",
            rule="thomson.desviacio.teorica",
            latex=LF.sistema(
                LF.ec("v_{0}", r"\frac{«E»}{«B»}", {"E": ("E", E), "B": ("B", B)}, v0, "m/s"),
                LF.ec(r"\Delta y_{1}", r"\frac{1}{2}·«qm»·\frac{«E»}{«v0»^{2}}·«x1»^{2}",
                      {"qm": (r"\frac{|q|}{m}", qm_teorico), "E": ("E", E), "v0": ("v_{0}", v0), "x1": ("x_{1}", x1)}, dy1, "m"),
                LF.ec(r"\Delta y_{2}", r"«qm»·\frac{«E»}{«v0»^{2}}·«x1»·«x2»",
                      {"qm": (r"\frac{|q|}{m}", qm_teorico), "E": ("E", E), "v0": ("v_{0}", v0), "x1": ("x_{1}", x1),
                       "x2": ("x_{2}", x2)}, dy2, "m"),
                LF.ec(r"\Delta y", "«a» + «b»", {"a": (r"\Delta y_{1}", dy1), "b": (r"\Delta y_{2}", dy2)}, dy_total, "m")),
            label="Desviación del haz en el experimento de Thomson",
            before=f"E={E} V/m, B={B:.2e} T, x1={x1} m, x2={x2} m",
            after=f"v0={v0:.4e} m/s, dy1={dy1*1e3:.3f} mm, dy2={dy2*1e3:.3f} mm, dy_tot={dy_total*1e3:.2f} mm",
            why="Deflexión electrostática combinada dentro y fuera de placas Tipler Exemple 26.5.",
        )
        return {
            "valores": {
                "v0_m_s": v0,
                "delta_y1_mm": dy1 * 1e3,
                "delta_y2_mm": dy2 * 1e3,
                "delta_y_total_mm": dy_total * 1e3,
                "delta_y_total_m": dy_total,
            },
            "unidades": {
                "v0_m_s": "m/s",
                "delta_y1_mm": "mm",
                "delta_y2_mm": "mm",
                "delta_y_total_mm": "mm",
                "delta_y_total_m": "m",
            },
            "sello": sello,
            "hipotesis": (("regimen_no_relativista", "cumplida"),),
        }


def espectrometre_masses_separacio_isotops(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Espectrómetro de masas y resolución de separación isotópica (Tipler §26.2)."""
    delta_v = num(entrada, "Delta_V")
    B = num(entrada, "B")
    q = num(entrada, "q")
    m1 = num(entrada, "m1")
    m2 = num(entrada, "m2")

    if delta_v <= 0 or B <= 0 or q <= 0 or m1 <= 0 or m2 <= 0:
        raise error("BAD_INPUT", "Delta_V, B, q y masas deben ser mayores que cero")

    r1 = (1.0 / B) * math.sqrt(2.0 * m1 * delta_v / q)
    r2 = (1.0 / B) * math.sqrt(2.0 * m2 * delta_v / q)
    separacio_diametral = 2.0 * abs(r2 - r1)

    r2_camino2 = r1 * math.sqrt(m2 / m1)
    # energía: q·ΔV = ½·m·v², y en el imán r = m·v/(q·B)
    r1_camino2 = m1 * math.sqrt(2.0 * q * delta_v / m1) / (q * B)
    sello = contraste("espectrometre.masses.isotops", f"dx={separacio_diametral*1e3:.2f} mm", (r1, r1_camino2), (r2, r2_camino2))

    traza.add(
        kind="metodo",
        rule="espectrometre.masses.resolucio",
        latex=LF.sistema(
            LF.ec("r_{1}", r"\frac{1}{«B»}·\sqrt{\frac{2·«m1»·«V»}{«q»}}",
                  {"B": ("B", B), "m1": ("m_{1}", m1), "V": (r"\Delta V", delta_v), "q": ("q", q)}, r1, "m"),
            LF.ec("r_{2}", r"\frac{1}{«B»}·\sqrt{\frac{2·«m2»·«V»}{«q»}}",
                  {"B": ("B", B), "m2": ("m_{2}", m2), "V": (r"\Delta V", delta_v), "q": ("q", q)}, r2, "m"),
            LF.ec(r"\Delta x", r"2·\left|«r2» - «r1»\right|", {"r1": ("r_{1}", r1), "r2": ("r_{2}", r2)}, separacio_diametral, "m")),
        label="Separación isotópica en espectrómetro de masas",
        before=f"Delta_V={delta_v} V, B={B} T, m1={m1:.3e} kg, m2={m2:.3e} kg",
        after=f"r1={r1*1e2:.2f} cm, r2={r2*1e2:.2f} cm, Delta_x={separacio_diametral*1e3:.2f} mm",
        why="Aceleración electrostática y semicircunferencia magnética Tipler Ec. 26.12.",
    )

    return {
        "valores": {
            "r1_m": r1,
            "r2_m": r2,
            "separacio_radis_m": abs(r2 - r1),
            "separacio_radis_mm": abs(r2 - r1) * 1e3,
            "separacio_impacte_detector_mm": separacio_diametral * 1e3,
        },
        "unidades": {
            "r1_m": "m",
            "r2_m": "m",
            "separacio_radis_m": "m",
            "separacio_radis_mm": "mm",
            "separacio_impacte_detector_mm": "mm",
        },
        "sello": sello,
        "hipotesis": (("iones_simplemente_ionizados", "cumplida"),),
    }


def ciclotro_energia_i_frequencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Acelerador de partículas tipo ciclotrón de Lawrence (Tipler §26.2)."""
    m = num(entrada, "m")
    q = num(entrada, "q")
    B = num(entrada, "B")
    R = num(entrada, "R")
    delta_v_gap = num(entrada, "Delta_V_gap")

    if m <= 0 or q <= 0 or B <= 0 or R <= 0:
        raise error("BAD_INPUT", "Masa, carga, B y radio R deben ser mayores que cero")

    omega = q * B / m
    f_rf = omega / (2.0 * math.pi)
    t_periodo = 1.0 / f_rf

    v_max = q * B * R / m
    if v_max >= 2.99792458e8:
        raise error("PHYSICAL_LIMIT", "la velocidad clásica sale >= c: el ciclotrón no relativista no aplica")
    k_max_J = 0.5 * m * v_max**2
    k_max_eV = k_max_J / E_CHARGE
    k_max_MeV = k_max_eV / 1e6

    k_camino2 = (q**2 * B**2 * R**2) / (2.0 * m)
    sello = contraste("ciclotro.energia.frequencia", f"K_max={k_max_MeV:.3f} MeV", (k_max_J, k_camino2), (v_max * t_periodo, 2.0 * math.pi * R))

    traza.add(
        kind="metodo",
        rule="ciclotro.resonancia.energia",
        latex=LF.sistema(
            LF.ec("f", r"\frac{«q»·«B»}{2\pi·«m»}", {"q": ("q", q), "B": ("B", B), "m": ("m", m)}, f_rf, "Hz"),
            LF.ec(r"v_{\max}", r"\frac{«q»·«B»·«R»}{«m»}", {"q": ("q", q), "B": ("B", B), "R": ("R", R), "m": ("m", m)},
                  v_max, "m/s"),
            LF.ec(r"K_{\max}", r"\frac{1}{2}·«m»·«v»^{2}", {"m": ("m", m), "v": (r"v_{\max}", v_max)}, k_max_J, "J")),
        label="Ciclotrón de Lawrence",
        before=f"m={m:.2e} kg, q={q:.2e} C, B={B} T, R_dee={R} m",
        after=f"f_rf={f_rf/1e6:.3f} MHz, K_max={k_max_MeV:.3f} MeV ({k_max_J:.4e} J)",
        why="Condición de resonancia cíclica y energía cinética máxima Tipler Ec. 26.13.",
    )

    valores: dict[str, Any] = {
        "frequencia_Hz": f_rf,
        "frequencia_MHz": f_rf / 1e6,
        "periode_s": t_periodo,
        "v_max_m_s": v_max,
        "fraccio_c": v_max / 2.99792458e8,
        "K_max_J": k_max_J,
        "K_max_eV": k_max_eV,
        "K_max_MeV": k_max_MeV,
    }
    unidades: dict[str, str] = {
        "frequencia_Hz": "Hz",
        "frequencia_MHz": "MHz",
        "periode_s": "s",
        "v_max_m_s": "m/s",
        "fraccio_c": "adimensional",
        "K_max_J": "J",
        "K_max_eV": "eV",
        "K_max_MeV": "MeV",
    }

    if delta_v_gap > 0:
        delta_k_per_volta = 2.0 * q * delta_v_gap
        n_voltes = k_max_J / delta_k_per_volta
        valores["n_voltes_requerides"] = n_voltes
        unidades["n_voltes_requerides"] = "revoluciones"

    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": (
            ("resonancia_sincrona_RF", "cumplida"),
            ("regimen_no_relativista", "cumplida" if v_max < 0.1 * 2.99792458e8 else "no_valida_usar_relativista"),
        ),
    }


def _hall(metodo: str, detalle: str, vh: float, vd: float, n: float, q: float, corriente: float, b: float, grueso: float, ancho: float) -> Seal:
    """En equilibrio la fuerza eléctrica iguala a la magnética, y la corriente es la carga que pasa por la sección."""
    return contraste(metodo, detalle, (q * vh / ancho, q * vd * b), (abs(corriente), abs(n * q * vd * ancho * grueso)))


def moment_dipolar_magnetic_i_efecte_hall(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Momento dipolar magnético de espiras / bobinas y Efecto Hall de conductores (Tipler §§26.3, 26.4)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "dipol_espira":
        N = num(entrada, "N")
        I = num(entrada, "I")
        if "area" in entrada:
            A = float(entrada["area"])
        elif "radi" in entrada:
            r = float(entrada["radi"])
            A = math.pi * r**2
        elif "costat" in entrada:
            c = float(entrada["costat"])
            A = c**2
        else:
            raise falta("area", "radi", "costat")

        mu = N * I * A
        B = num(entrada, "B")
        theta_deg = num(entrada, "theta_deg")
        theta_rad = math.radians(theta_deg)

        tau = mu * B * math.sin(theta_rad)
        U = - mu * B * math.cos(theta_rad)

        paso = 1e-3                                          # el momento es la pendiente de la energía al girar
        pendiente = -mu * B * (math.cos(theta_rad + paso) - math.cos(theta_rad - paso)) / (2.0 * paso)
        sello = contraste("dipol.magnetic.espira", f"tau={tau:.4e} N*m", (tau, pendiente, mu * B), (math.hypot(tau, U), abs(mu * B)), rel=1e-6)
        traza.add(
            kind="metodo",
            rule="dipol.magnetic.torsio.energia",
            latex=LF.sistema(
                LF.ec(r"\mu", "«N»·«I»·«A»", {"N": ("N", N), "I": ("I", I), "A": ("A", A)}, mu, r"A\cdot m^{2}"),
                LF.ec(r"\tau", r"«mu»·«B»·\operatorname{sen} «th»", {"mu": (r"\mu", mu), "B": ("B", B), "th": (r"\theta", theta_deg, "°")},
                      tau, r"N\cdot m"),
                LF.ec("U", r"-«mu»·«B»·\cos «th»", {"mu": (r"\mu", mu), "B": ("B", B), "th": (r"\theta", theta_deg, "°")}, U, "J")),
            label="Momento magnético y par dipolar",
            before=f"N={N}, I={I} A, A={A:.4e} m2, B={B} T, theta={theta_deg}°",
            after=f"mu={mu:.4e} A*m2, tau={tau:.4e} N*m, U={U:.4e} J",
            why="Interacción dipolar en campo magnético uniforme Tipler Ecs. 26.14-26.16.",
        )
        return {
            "valores": {
                "moment_dipolar_mu_A_m2": mu,
                "parell_torsio_tau_N_m": tau,
                "energia_potencial_U_J": U,
            },
            "unidades": {
                "moment_dipolar_mu_A_m2": "A*m^2",
                "parell_torsio_tau_N_m": "N*m",
                "energia_potencial_U_J": "J",
            },
            "sello": sello,
            "hipotesis": (("campo_homogeneo_en_la_espira", "cumplida"),),
        }

    elif mode == "efecte_hall":
        t = num(entrada, "gruix_t")
        w = num(entrada, "amplada_w")
        I = num(entrada, "I")
        B = num(entrada, "B")
        q = num(entrada, "q")
        if t <= 0 or w <= 0 or B == 0 or q == 0 or I == 0:
            raise error("BAD_INPUT", "gruix y amplada positivos; I, B y q no nulos")

        if "VH" in entrada:
            vh = float(entrada["VH"])
            if vh == 0:
                raise error("BAD_INPUT", "VH no puede ser nulo")
            n = abs(I) * B / (t * q * vh)
            rh = 1.0 / (n * q)
            vd = vh / (B * w)
            sello = _hall("efecte.hall.densitat_n", f"n={n:.3e}", vh, vd, n, q, I, B, t, w)

            traza.add(
                kind="metodo",
                rule="efecte.hall.mesura_n",
                latex=LF.sistema(
                    LF.ec("n", r"\frac{|«I»|·«B»}{«t»·«q»·«VH»}", {"I": ("I", I), "B": ("B", B), "t": ("t", t), "q": ("q", q),
                          "VH": ("V_{H}", vh)}, n, "m^{-3}"),
                    LF.ec("R_{H}", r"\frac{1}{«n»·«q»}", {"n": ("n", n), "q": ("q", q)}, rh, "m^{3}/C"),
                    LF.ec("v_{d}", r"\frac{«VH»}{«B»·«w»}", {"VH": ("V_{H}", vh), "B": ("B", B), "w": ("w", w)}, vd, "m/s")),
                label="Medida de densidad de portadores Hall",
                before=f"VH={vh*1e6:.2f} uV, I={I} A, B={B} T, gruix={t*1e3} mm",
                after=f"n={n:.4e} m^-3, RH={rh:.4e} m^3/C, vd={vd:.4e} m/s",
                why="Equilibrio de fuerzas transversal Hall Tipler Ec. 26.19.",
            )
            return {
                "valores": {
                    "densitat_portadors_n_m3": n,
                    "coeficient_Hall_RH_m3_C": rh,
                    "velocitat_deriva_vd_m_s": vd,
                },
                "unidades": {
                    "densitat_portadors_n_m3": "m^-3",
                    "coeficient_Hall_RH_m3_C": "m^3/C",
                    "velocitat_deriva_vd_m_s": "m/s",
                },
                "sello": sello,
                "hipotesis": (("equilibrio_estacionario_hall", "cumplida"),),
            }
        else:
            n = num(entrada, "n")
            if n <= 0:
                raise error("BAD_INPUT", "la densidad n debe ser positiva")
            vh = (abs(I) * B) / (n * q * t)
            vd = vh / (B * w)
            rh = 1.0 / (n * q)
            sello = _hall("efecte.hall.voltatge", f"VH={vh*1e6:.2f} uV", vh, vd, n, q, I, B, t, w)

            traza.add(
                kind="metodo",
                rule="efecte.hall.voltatge_teoric",
                latex=LF.sistema(
                    LF.ec("V_{H}", r"\frac{|«I»|·«B»}{«n»·«q»·«t»}", {"I": ("I", I), "B": ("B", B), "n": ("n", n), "q": ("q", q),
                          "t": ("t", t)}, vh, "V"),
                    LF.ec("R_{H}", r"\frac{1}{«n»·«q»}", {"n": ("n", n), "q": ("q", q)}, rh, "m^{3}/C")),
                label="Voltaje Hall teórico",
                before=f"n={n:.2e} m^-3, I={I} A, B={B} T, gruix={t*1e3} mm",
                after=f"VH={vh*1e6:.4f} uV, RH={rh:.4e} m^3/C",
                why="Diferencia de potencial transversal Tipler Ec. 26.20.",
            )
            return {
                "valores": {
                    "voltatge_Hall_V": vh,
                    "voltatge_Hall_uV": vh * 1e6,
                    "coeficient_Hall_RH_m3_C": rh,
                    "velocitat_deriva_vd_m_s": vd,
                    "constant_Von_Klitzing_convencional_Ohm": R_VON_KLITZING_90,
                },
                "unidades": {
                    "voltatge_Hall_V": "V",
                    "voltatge_Hall_uV": "uV",
                    "coeficient_Hall_RH_m3_C": "m^3/C",
                    "velocitat_deriva_vd_m_s": "m/s",
                    "constant_Von_Klitzing_convencional_Ohm": "Ohm",
                },
                "sello": sello,
                "hipotesis": (("regimen_clasico_monovalente", "cumplida"),),
            }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")
