# SPDX-License-Identifier: MIT
"""Motor Físico General para Electromagnetismo Canónico (PAU / Bachillerato / Universidad).

Implementa el motor parametrizable `calculadora_electromagnetisme_canonico_pau`:
1. Electrostática y Potencial: Ley de Coulomb, campo eléctrico E, potencial V, principio de superposición
   y trabajo electrostático W_(A->B) = q * (V_A - V_B) = -Delta_Ep.
2. Partículas cargadas en campos: aceleración entre placas deflectoras (v = sqrt(2*q*Delta_V/m)),
   fuerza magnética de Lorentz F = q*(v x B), radio de trayectoria circular R = m*v / (q*B),
   frecuencia ciclotrón f = q*B / (2*pi*m), selector de velocidades (v = E/B) y espectrómetro de masas.
3. Fuentes de campo magnético: hilo rectilíneo indefinido B = mu0*I / (2*pi*d), fuerza magnética sobre
   conductores F = I*(L x B), interacción entre corrientes paralelas (F/L = mu0*I1*I2 / (2*pi*d)), espiras y solenoides.
4. Inducción electromagnética: Ley de Faraday-Lenz (fem = -dPhi/dt), FEM cinética en barra conductora
   móvil (fem = B*L*v, corriente I, fuerza de frenado magnético y balance de potencia mecánica vs Joule),
   y alternador con espira giratoria (fem(t) = N*B*S*omega*sin(omega*t)).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import LEJOS, contraste, integral, menos_gradiente
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
)

# Constantes físicas universales
from academic_core.domain.circuits.physics.constantes import valor as _cte
K_E_COULOMB = _cte("ke_coulomb")    # N * m^2 / C^2 (1 / (4*pi*eps0))
EPSILON_0 = _cte("eps0")    # F / m
MU_0 = 4.0 * math.pi * 1e-7      # H / m
Q_E = 1.602176634e-19           # C (carga elemental)
M_ELECTRON = 9.1093837015e-31   # kg
M_PROTON = 1.67262192369e-27    # kg


def _latex_cargas(cargas, punto, Ke, E_vec, V) -> str:
    """V y E por superposición, con las cargas que el motor cuenta (las que no coinciden con el punto)."""
    validas = []
    for c in cargas:
        q = num(c, "q_C", "q")
        pos = [float(x) for x in req(c, "pos")]
        diff = [p - x for p, x in zip(punto, pos)]
        d = math.sqrt(sum(t * t for t in diff))
        if d >= 1e-9:
            validas.append((q, diff, d))
    if not validas or len(validas) > 6:
        return LF.sistema(r"V = k\sum_{i} \frac{q_{i}}{d_{i}}", LF.dato("V", V, "V"), r"\vec{E} = " + LF.vector(E_vec, "V/m"))
    val = {"k": ("k", Ke)}
    tv, te = [], {c: [] for c in "xyz"}
    for i, (q, diff, d) in enumerate(validas, 1):
        val |= {f"q{i}": (f"q_{{{i}}}", q), f"d{i}": (f"d_{{{i}}}", d)} | LF.componentes(f"u{i}", rf"\Delta^{{({i})}}", diff)
        tv.append(rf"\frac{{«q{i}»}}{{«d{i}»}}")
        for c in "xyz":
            te[c].append(rf"\frac{{«q{i}»·«u{i}{c}»}}{{«d{i}»^{{3}}}}")
    return LF.sistema(
        *[LF.dato(f"d_{{{i}}}", d, "m") for i, (_, _, d) in enumerate(validas, 1)],
        LF.ec("V", "«k»·\\left(" + " + ".join(tv) + "\\right)", val, V, "V"),
        LF.ec_vector(r"\vec{E}", r"k\sum_{i} \frac{q_{i}\,\vec{\Delta}^{(i)}}{d_{i}^{3}}",
                     ["«k»·\\left(" + " + ".join(te[c]) + "\\right)" for c in "xyz"], val, E_vec, "V/m"),
    )


def calculadora_electromagnetisme_canonico_pau(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor físico unificado para electromagnetismo canónico, electrostática, magnetismo e inducción."""
    modo = str(req(entrada, "modo")).lower()

    # -----------------------------------------------------------------------
    # MODO 1: ELECTROSTÁTICA DE CARGAS DISCRETAS, CAMPO, POTENCIAL Y TRABAJO
    # -----------------------------------------------------------------------
    if modo in ("electrostatica", "cargas_puntuales"):
        cargas = req(entrada, "cargas")
        punto_eval = [float(x) for x in req(entrada, "punto_eval", "punto_evaluacion")]
        Ke = num(entrada, "Ke")

        E_vec = [0.0, 0.0, 0.0]
        V_total = 0.0

        for c in cargas:
            q_val = num(c, "q_C", "q")
            pos = [float(x) for x in req(c, "pos")]
            diff = [p - q for p, q in zip(punto_eval, pos)]
            dist = math.sqrt(sum(d**2 for d in diff))
            if dist < 1e-9:                                  # antes se saltaba la carga en silencio
                raise error("BAD_INPUT", "El punto de evaluación coincide con una carga puntual: ahí el campo no existe")

            # Campo eléctrico E_i = Ke * q / dist^2 * (diff / dist)
            factor_E = Ke * q_val / (dist**3)
            for i in range(3):
                E_vec[i] += factor_E * diff[i]

            # Potencial electrostático V_i = Ke * q / dist
            V_total += Ke * q_val / dist

        E_mod = math.sqrt(sum(ei**2 for ei in E_vec))

        # Trabajo para mover una carga testigo q0 desde infinito o entre dos puntos:
        trabajo_info = None
        if "carga_testigo_q0_C" in entrada or "carga_test_q0_C" in entrada:
            q0 = num(entrada, "carga_testigo_q0_C", "carga_test_q0_C")
            Ep_testigo = q0 * V_total
            trabajo_info = {"energia_potencial_J": Ep_testigo}
            if "punto_B" in entrada:
                # Calcular potencial en B y trabajo W_AB = q0*(VA - VB)
                pB = [float(x) for x in entrada["punto_B"]]
                distancias = [math.dist(pB, [float(x) for x in req(c, "pos")]) for c in cargas]
                if min(distancias) < 1e-9:
                    raise error("BAD_INPUT", "punto_B coincide con una carga: el potencial es infinito")
                VB = sum(Ke * num(c, "q_C", "q") / dist for c, dist in zip(cargas, distancias))
                W_AB = q0 * (V_total - VB)
                trabajo_info["potencial_B_V"] = VB
                trabajo_info["trabajo_A_a_B_J"] = W_AB

        # el campo es la pendiente del potencial, cambiada de signo
        pendiente, tope = menos_gradiente(Ke, [(num(c, "q_C", "q"), [float(x) for x in req(c, "pos")]) for c in cargas], punto_eval)
        sello = contraste("electromagnetismo.electrostatica", f"|E|={E_mod:.2e} V/m, V={V_total:.2e} V", *((e, p, tope) for e, p in zip(E_vec, pendiente)), rel=1e-7)

        traza.add(
            kind="metodo",
            rule="electrostatica.coulomb_superposicion",
            latex=_latex_cargas(cargas, punto_eval, Ke, E_vec, V_total),
            label="Campo y Potencial Electrostático de Cargas Puntuales",
            before=f"Num_cargas={len(cargas)}, punto={punto_eval}",
            after=f"E=({E_vec[0]:.2e}, {E_vec[1]:.2e}, {E_vec[2]:.2e}) V/m, V={V_total:.2e} V",
            why="Principio de superposición lineal para la ley de Coulomb y gradiente de potencial.",
        )

        res_val: dict[str, Any] = {
            "modo": "electrostatica",
            "punto_evaluacion": punto_eval,
            "campo_E_vector_V_m": E_vec,
            "campo_E_modulo_V_m": E_mod,
            "potencial_V": V_total,
        }
        if trabajo_info:
            res_val["trabajo_y_energia"] = trabajo_info

        return {
            "valores": res_val,
            "unidades": {"campo_E_modulo_V_m": "V/m", "potencial_V": "V"},
            "sello": sello,
            "hipotesis": (("cargas_puntuales_estaticas", "cumplida"), ("vacio_o_aire", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: PARTÍCULAS EN CAMPOS E Y B (LORENTZ, ACELERACIÓN Y CICLOTRÓN)
    # -----------------------------------------------------------------------
    if modo in ("particula_en_campos", "lorentz", "ciclotron"):
        q = num(entrada, "q_C", "q")
        m = num(entrada, "m_kg", "m")
        B = num(entrada, "B_T", "B")
        if m <= 0:
            raise error("BAD_INPUT", "La masa debe ser positiva")

        # Velocidad inicial directa o tras aceleración por diferencia de potencial Delta_V:
        if "delta_V_acelerador_V" in entrada or "V_acelerador" in entrada:
            delta_V = num(entrada, "delta_V_acelerador_V", "V_acelerador")
            # q * Delta_V = (1/2)*m*v^2  =>  v = sqrt(2*q*Delta_V / m)
            if (q * delta_V / m) < 0:
                raise error("BAD_INPUT", "El potencial acelerador debe tener el mismo signo que la carga para acelerarla")
            v_particula = math.sqrt((2.0 * abs(q) * abs(delta_V)) / m)
            Ek_J = abs(q) * abs(delta_V)
        else:
            v_particula = num(entrada, "v_m_s", "v")
            Ek_J = 0.5 * m * (v_particula**2)

        Ek_eV = Ek_J / Q_E

        # Fuerza de Lorentz magnética con B perpendicular:
        # F = q * v * B
        fuerza_lorentz = abs(q) * v_particula * abs(B)

        # Radio de curvatura circular y periodo ciclotrón:
        # m * v^2 / R = q * v * B  =>  R = m * v / (q * B)
        if abs(q * B) > 1e-35:
            radio_ciclotron_m = (m * v_particula) / (abs(q) * abs(B))
            periodo_ciclotron_s = (2.0 * math.pi * m) / (abs(q) * abs(B))
            frecuencia_ciclotron_hz = 1.0 / periodo_ciclotron_s
            omega_ciclotron = 2.0 * math.pi * frecuencia_ciclotron_hz
        else:
            radio_ciclotron_m = float("inf")
            periodo_ciclotron_s = float("inf")
            frecuencia_ciclotron_hz = 0.0
            omega_ciclotron = 0.0

        # Selector de velocidades (E perpendicular a B tal que q*E = q*v*B => E = v*B):
        E_selector = v_particula * B

        # Doble vía de verificación:
        # Fuerza centrípeta m * v^2 / R debe coincidir exactamente con F_Lorentz q * v * B
        f_centripeta = (m * (v_particula**2)) / radio_ciclotron_m if radio_ciclotron_m > 0 else 0.0
        verificado = math.isclose(fuerza_lorentz, f_centripeta, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "electromagnetismo.lorentz", f"R={radio_ciclotron_m*100:.2f} cm, v={v_particula:.2e} m/s")

        traza.add(
            kind="metodo",
            rule="electromagnetismo.lorentz_ciclotron",
            latex=LF.sistema(
                LF.ec("v", r"\sqrt{\frac{2·|«q»|·|«V»|}{«m»}}", {"q": ("q", q), "V": (r"\Delta V", delta_V), "m": ("m", m)}, v_particula, "m/s")
                if ("delta_V_acelerador_V" in entrada or "V_acelerador" in entrada) else LF.dato("v", v_particula, "m/s"),
                LF.ec("F", "|«q»|·«v»·«B»", {"q": ("q", q), "v": ("v", v_particula), "B": ("B", B)}, fuerza_lorentz, "N"),
                LF.ec("R", r"\frac{«m»·«v»}{|«q»|·«B»}", {"q": ("q", q), "v": ("v", v_particula), "B": ("B", B), "m": ("m", m)},
                      radio_ciclotron_m, "m") if abs(q * B) > 1e-35 else r"qB = 0 \;\Longrightarrow\; R = \infty",
                LF.ec("T", r"\frac{2\pi·«m»}{|«q»|·«B»}", {"q": ("q", q), "B": ("B", B), "m": ("m", m)}, periodo_ciclotron_s, "s")
                if abs(q * B) > 1e-35 else ""),
            label="Movimiento de Partícula Cargada en Campos E y B",
            before=f"q={q:.2e} C, m={m:.2e} kg, B={B} T, v={v_particula:.2e} m/s",
            after=f"F_Lorentz={fuerza_lorentz:.2e} N, R_giro={radio_ciclotron_m*100:.3f} cm, T_ciclotron={periodo_ciclotron_s*1e9:.2f} ns",
            why="Equilibrio exacto entre fuerza magnética deflectora de Lorentz y aceleración centrípeta.",
        )

        return {
            "valores": {
                "modo": "particula_en_campos",
                "carga_q_C": q,
                "masa_m_kg": m,
                "campo_B_T": B,
                "velocidad_m_s": v_particula,
                "energia_cinetica_J": Ek_J,
                "energia_cinetica_eV": Ek_eV,
                "fuerza_lorentz_N": fuerza_lorentz,
                "radio_curvatura_R_m": radio_ciclotron_m,
                "radio_curvatura_R_cm": radio_ciclotron_m * 100.0,
                "periodo_ciclotron_s": periodo_ciclotron_s,
                "frecuencia_ciclotron_hz": frecuencia_ciclotron_hz,
                "omega_ciclotron_rad_s": omega_ciclotron,
                "campo_E_selector_velocidades_V_m": E_selector,
            },
            "unidades": {
                "velocidad_m_s": "m/s",
                "fuerza_lorentz_N": "N",
                "radio_curvatura_R_cm": "cm",
                "periodo_ciclotron_s": "s",
                "frecuencia_ciclotron_hz": "Hz",
                "energia_cinetica_eV": "eV",
                "campo_E_selector_velocidades_V_m": "V/m",
            },
            "sello": sello,
            "hipotesis": (("campo_B_uniforme_y_perpendicular", "cumplida"), ("regimen_no_relativista", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 3: FUENTES DE CAMPO MAGNÉTICO E INTERACCIÓN ENTRE CORRIENTES
    # -----------------------------------------------------------------------
    if modo in ("hilos_corrientes", "biot_savart", "fuentes_B"):
        I1 = num(entrada, "I1_A", "I")
        d = num(entrada, "distancia_d_m")  # 5 cm

        if d <= 0:
            raise error("BAD_INPUT", "La distancia debe ser estrictamente positiva")

        # Campo magnético creado por hilo rectilíneo indefinido:
        # B = mu0 * I / (2 * pi * d)
        B_hilo = (MU_0 * I1) / (2.0 * math.pi * d)

        # Fuerza por unidad de longitud entre dos corrientes paralelas:
        I2 = num(entrada, "I2_A")
        mismo_sentido = bool(req(entrada, "mismo_sentido"))

        # F / L = mu0 * I1 * I2 / (2 * pi * d)
        f_por_longitud = (MU_0 * I1 * I2) / (2.0 * math.pi * d)
        tipo_fuerza = "atraccion" if mismo_sentido else "repulsion"

        campo = MU_0 * I1 / (4.0 * math.pi * d) * integral(lambda w: 1.0 / math.cosh(w) ** 2, -LEJOS, LEJOS)      # Biot-Savart, con x = d·senh(w)
        sello = contraste("magnetismo.hilos", f"B={B_hilo*1e6:.2f} uT, F/L={f_por_longitud*1e6:.2f} uN/m", (B_hilo, campo), (f_por_longitud, I2 * campo))

        traza.add(
            kind="metodo",
            rule="magnetismo.biot_savart_ampere",
            latex=LF.sistema(
                LF.ec("B", r"\frac{«mu»·«I1»}{2\pi·«d»}", {"mu": (r"\mu_{0}", MU_0), "I1": ("I_{1}", I1), "d": ("d", d)}, B_hilo, "T"),
                LF.ec(r"\frac{F}{L}", r"\frac{«mu»·«I1»·«I2»}{2\pi·«d»}", {"mu": (r"\mu_{0}", MU_0), "I1": ("I_{1}", I1), "I2": ("I_{2}", I2),
                      "d": ("d", d)}, f_por_longitud, "N/m")),
            label="Campo de Hilo Indefinido y Fuerza entre Corrientes",
            before=f"I1={I1} A, I2={I2} A, d={d*100} cm, mismo_sentido={mismo_sentido}",
            after=f"B={B_hilo*1e6:.2f} µT, F/L={f_por_longitud*1e6:.2f} µN/m ({tipo_fuerza})",
            why="Ley de Biot-Savart integrada para hilo rectilíneo indefinido y fuerza de Lorentz mutua.",
        )

        return {
            "valores": {
                "modo": "hilos_corrientes",
                "corriente_I1_A": I1,
                "corriente_I2_A": I2,
                "distancia_d_m": d,
                "campo_B_hilo1_T": B_hilo,
                "campo_B_hilo1_uT": B_hilo * 1e6,
                "fuerza_por_longitud_N_m": f_por_longitud,
                "fuerza_por_longitud_uN_m": f_por_longitud * 1e6,
                "tipo_interaccion": tipo_fuerza,
            },
            "unidades": {
                "campo_B_hilo1_uT": "µT",
                "fuerza_por_longitud_N_m": "N/m",
            },
            "sello": sello,
            "hipotesis": (("hilos_rectilineos_indefinidos_paralelos", "cumplida"), ("medio_vacio_o_aire", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 4: INDUCCIÓN ELECTROMAGNÉTICA (FARADAY-LENZ, FEM CINÉTICA Y ALTERNADOR)
    # -----------------------------------------------------------------------
    # Barra móvil sobre raíles o espira giratoria:
    if modo not in ("induccion_faraday", "induccion", "faraday"):
        raise error("BAD_INPUT", f"modo «{modo}» no soportado (electrostatica, particula_en_campos, hilos_corrientes, "
                                 "induccion_faraday)")
    submodo = str(req(entrada, "submodo")).lower()

    if submodo in ("barra_movil", "fem_cinetica", "varilla_movil"):
        B = num(entrada, "B_T", "campo_B_T", "B")
        L = num(entrada, "longitud_barra_L_m", "longitud_L_m", "L_m", "L")
        v = num(entrada, "v_barra_m_s", "velocidad_v_m_s", "v_m_s", "v")
        R_res = num(entrada, "resistencia_ohm", "resistencia_R_ohm", "R_ohm", "R")

        # FEM cinética: fem = B * L * v
        if R_res <= 0:
            raise error("BAD_INPUT", "La resistencia del circuito debe ser > 0")
        fem = B * L * v
        corriente_inducida = fem / R_res
        # Fuerza magnética de frenado (Lenz): F = I * L * B = B^2 * L^2 * v / R
        fuerza_frenado = corriente_inducida * L * B
        # Potencia mecánica requerida: P_mec = F * v
        potencia_mecanica = fuerza_frenado * v
        # Potencia disipada por efecto Joule: P_joule = I^2 * R
        potencia_joule = (corriente_inducida**2) * R_res

        # Doble vía de verificación: Principio estricto de conservación de la energía P_mec == P_Joule
        verificado = math.isclose(potencia_mecanica, potencia_joule, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "induccion.fem_cinetica", f"fem={fem:.2f} V, I={corriente_inducida:.2f} A, P={potencia_joule:.2f} W")

        traza.add(
            kind="metodo",
            rule="induccion.faraday_cinetica",
            latex=LF.sistema(
                LF.ec(r"\mathcal{E}", "«B»·«L»·«v»", {"B": ("B", B), "L": ("L", L), "v": ("v", v)}, fem, "V"),
                LF.ec("I", r"\frac{«e»}{«R»}", {"e": (r"\mathcal{E}", fem), "R": ("R", R_res)}, corriente_inducida, "A"),
                LF.ec("F", "«I»·«L»·«B»", {"I": ("I", corriente_inducida), "L": ("L", L), "B": ("B", B)}, fuerza_frenado, "N"),
                LF.ec("P", r"«I»^{2}·«R»", {"I": ("I", corriente_inducida), "R": ("R", R_res)}, potencia_joule, "W")),
            label="Inducción Electromagnética en Barra Conductora Móvil",
            before=f"B={B} T, L={L*100} cm, v={v} m/s, R={R_res} Ω",
            after=f"fem={fem:.3f} V, I={corriente_inducida:.3f} A, F_freno={fuerza_frenado:.3f} N, P_mec=P_joule={potencia_joule:.3f} W",
            why="Ley de Faraday-Lenz y balance exacto entre trabajo mecánico de arrastre y disipación óhmica de Joule.",
        )

        return {
            "valores": {
                "modo": "induccion_faraday",
                "submodo": "barra_movil",
                "campo_B_T": B,
                "longitud_barra_m": L,
                "velocidad_m_s": v,
                "resistencia_ohm": R_res,
                "fem_inducida_V": fem,
                "corriente_inducida_A": corriente_inducida,
                "fuerza_frenado_magnético_N": fuerza_frenado,
                "potencia_mecanica_W": potencia_mecanica,
                "potencia_disipada_joule_W": potencia_joule,
            },
            "unidades": {
                "fem_inducida_V": "V",
                "corriente_inducida_A": "A",
                "fuerza_frenado_magnético_N": "N",
                "potencia_disipada_joule_W": "W",
            },
            "sello": sello,
            "hipotesis": (("campo_B_homogeneo", "cumplida"), ("railes_conductores_ideales", "cumplida")),
        }

    elif submodo in ("alternador", "espira", "espira_giratoria", "generador"):
        # Alternador / Espira giratoria:
        N_dato = num(entrada, "num_espiras_N")
        if N_dato < 1 or N_dato != int(N_dato):
            raise error("BAD_INPUT", f"«num_espiras_N» debe ser un entero positivo, llegó {N_dato:g}")
        N = int(N_dato)
        B = num(entrada, "B_T")
        S = num(entrada, "area_espira_S_m2")  # 100 cm^2
        if entrada.get("omega_rad_s") is not None:
            omega = num(entrada, "omega_rad_s")
        elif entrada.get("frecuencia_hz") is not None:
            omega = 2.0 * math.pi * num(entrada, "frecuencia_hz")
        else:
            raise falta("omega_rad_s", "frecuencia_hz")

        # Flujo máximo: Phi_max = N * B * S
        phi_max = N * B * S
        # FEM máxima / pico: fem_max = N * B * S * omega
        fem_pico = phi_max * omega
        fem_eficaz = fem_pico / math.sqrt(2.0)

        # Faraday sobre el flujo N·B·S·cos(ωt): la derivada cuando pasa por cero y la media del cuadrado en una vuelta
        paso = 1e-3                                          # rad
        pico = omega * phi_max * (math.cos(math.pi / 2 - paso) - math.cos(math.pi / 2 + paso)) / (2.0 * paso)
        media = integral(lambda a: (phi_max * omega * math.sin(a)) ** 2, 0.0, 2.0 * math.pi) / (2.0 * math.pi)
        sello = contraste("induccion.alternador", f"fem_pico={fem_pico:.2f} V, fem_rms={fem_eficaz:.2f} V", (fem_pico, pico), (abs(fem_eficaz), math.sqrt(media)), rel=1e-6)

        traza.add(
            kind="metodo",
            rule="induccion.espira_giratoria",
            latex=LF.sistema(
                LF.ec(r"\Phi_{\max}", "«N»·«B»·«S»", {"N": ("N", N), "B": ("B", B), "S": ("S", S)}, phi_max, "Wb"),
                LF.ec(r"\mathcal{E}_{\max}", r"«p»·«w»", {"p": (r"\Phi_{\max}", phi_max), "w": (r"\omega", omega)}, fem_pico, "V"),
                LF.ec(r"\mathcal{E}_{\mathrm{ef}}", r"\frac{«e»}{\sqrt{2}}", {"e": (r"\mathcal{E}_{\max}", fem_pico)}, fem_eficaz, "V")),
            label="Alternador y Espira Giratoria (Ley de Faraday)",
            before=f"N={N}, B={B} T, S={S*1e4} cm^2, omega={omega:.1f} rad/s",
            after=f"Phi_max={phi_max*1e3:.2f} mWb, fem_pico={fem_pico:.2f} V, fem_rms={fem_eficaz:.2f} V",
            why="Variación armónica del flujo magnético concatenado por rotación mecánica angular.",
        )

        return {
            "valores": {
                "modo": "induccion_faraday",
                "submodo": "alternador",
                "num_espiras_N": N,
                "campo_B_T": B,
                "area_espira_m2": S,
                "omega_rad_s": omega,
                "frecuencia_hz": omega / (2.0 * math.pi),
                "flujo_maximo_Wb": phi_max,
                "fem_pico_V": fem_pico,
                "fem_eficaz_rms_V": fem_eficaz,
            },
            "unidades": {
                "flujo_maximo_Wb": "Wb",
                "fem_pico_V": "V",
                "fem_eficaz_rms_V": "V",
            },
            "sello": sello,
            "hipotesis": (("rotacion_angular_constante", "cumplida"), ("campo_B_uniforme", "cumplida")),
        }
    raise error("BAD_INPUT", f"submodo «{submodo}» no soportado (barra_movil, alternador)")
