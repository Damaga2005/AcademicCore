# SPDX-License-Identifier: MIT
"""Fórmulas de mecánica: sistemas de partículas, choques, sólido rígido y dinámica (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .desarrollo import Ley

#: I = β·m·R²
BETA = {
    "esfera_maciza": 0.4, "esfera_solida": 0.4, "cilindro_macizo": 0.5, "cilindro_solido": 0.5, "anillo": 1.0, "aro": 1.0,
    "aro_o_corteza": 1.0, "esfera_hueca": 2 / 3,
}
_FRACCION = {0.4: r"\frac{2}{5}", 0.5: r"\frac{1}{2}", 1.0: "1", 2 / 3: r"\frac{2}{3}"}


def _beta(tipo: str) -> str:
    if tipo not in BETA:
        return r"I\;=\;\beta\,m\,R^{2}"
    return r"I\;=\;\beta\,m\,R^{2},\quad \beta\;=\;" + _FRACCION[BETA[tipo]]


def _centro_de_masas(d: Mapping):
    ps = d.get("particulas") or []
    s = {"M": "M|masa_total_MCM|kg", "M2": "M|masa_total_kg|kg"}
    for i in range(len(ps)):
        s[f"m{i}"] = f"m_{{{i + 1}}}|particulas.{i}.m|kg"
    masas = " + ".join(f"«m{i}»" for i in range(len(ps)))
    lineas = [("Masa total", "M", masas), ("", "M2", masas)]
    for nombre, clave, claves, u in (("Centro de masas", "r", ("r_CM", "posicion_cm_m"), "m"), ("Velocidad del centro de masas", "v", ("v_CM", "velocidad_cm_m_s"), "m/s")):
        primera = True
        for k, eje in enumerate("xyz"):
            if not any((p.get(clave) or [0, 0, 0])[k:k + 1] not in ([], [0], [0.0]) for p in ps):
                continue
            simbolo = f"{eje}" if clave == "r" else f"v_{{{eje}}}"
            for i in range(len(ps)):
                s[f"{clave}{k}{i}"] = f"{eje}_{{{i + 1}}}|particulas.{i}.{clave}.{k}|m" if clave == "r" else f"v_{{{eje},{i + 1}}}|particulas.{i}.{clave}.{k}|m/s"
            arriba = " + ".join(f"«m{i}»·«{clave}{k}{i}»" for i in range(len(ps)))
            for n, c in enumerate(claves):
                s[f"{clave}{k}_{n}"] = f"{simbolo}_{{CM}}|{c}.{k}|{u}" if clave == "r" else f"v_{{CM,{eje}}}|{c}.{k}|{u}"
                lineas.append((nombre if primera else "", f"{clave}{k}_{n}", rf"\frac{{{arriba}}}{{«M{'2' if n else ''}»}}"))
                primera = False
    return s, lineas


def _viga(d: Mapping):
    cargas = d.get("cargas") or []
    s = {"L": "L|L_m|m", "A": "R_{A}|reaccion_izquierda_N|N", "B": "R_{B}|reaccion_derecha_N|N", "x": "x|x_seccion_m|m",
         "V": "V(x)|cortante_en_x_N|N", "M": "M(x)|momento_en_x_N_m|N\\cdot m"}
    for i in range(len(cargas)):
        s[f"a{i}"], s[f"P{i}"] = f"x_{{{i + 1}}}|cargas.{i}.0|m", f"P_{{{i + 1}}}|cargas.{i}.1|N"
    antes = [i for i, c in enumerate(cargas) if c[0] < d["x_seccion_m"]]
    todas = range(len(cargas))
    return s, [
        ("Momentos respecto al apoyo izquierdo", "", r"\sum M_{A}\;=\;0"),
        ("", "B", rf"\frac{{{' + '.join(f'«P{i}»·«a{i}»' for i in todas)}}}{{«L»}}"),
        ("Suma de fuerzas verticales", "", r"\sum F_{y}\;=\;0"),
        ("", "A", " + ".join(f"«P{i}»" for i in todas) + " - «B»"),
        ("Esfuerzos en la sección", "V", "«A»" + "".join(f" - «P{i}»" for i in antes)),
        ("", "M", "«A»·«x»" + "".join(rf" - «P{i}»·\left(«x» - «a{i}»\right)" for i in antes)),
    ]


_CHOQUE = {
    "m1": "m_{1}|m1|kg", "m2": "m_{2}|m2|kg", "v1": "v_{1}|v1i|m/s", "v2": "v_{2}|v2i|m/s", "e": "e|e|", "V": "V_{CM}|V_CM|m/s",
    "f1": "v_{1}'|v1f|m/s", "f2": "v_{2}'|v2f|m/s", "E0": "E_{c}|energia_cinetica_inicial|J", "E1": "E_{c}'|energia_cinetica_final|J",
    "dE": r"\Delta E_{c}|variacion_energia_cinetica|J",
}
_CHOQUE_G = {
    **_CHOQUE, "m1": "m_{1}|m1_kg|kg", "m2": "m_{2}|m2_kg|kg", "v1": "v_{1}|v1_inicial_m_s|m/s", "v2": "v_{2}|v2_inicial_m_s|m/s",
    "e": "e|coeficiente_restitucion_e|", "V": "V_{CM}|velocidad_cm_m_s|m/s", "f1": "v_{1}'|v1_final_m_s|m/s", "f2": "v_{2}'|v2_final_m_s|m/s",
    "E0": "E_{c}|energia_cinetica_inicial_J|J", "E1": "E_{c}'|energia_cinetica_final_J|J", "dE": r"E_{perdida}|energia_disipada_choque_J|J",
    "J": r"J_{1}|impulso_transmitido_N_s|N\cdot s",
}
_LINEAS_CHOQUE = [
    ("Se conserva la cantidad de movimiento", "", r"m_{1}v_{1} + m_{2}v_{2}\;=\;m_{1}v_{1}' + m_{2}v_{2}'"),
    ("", "V", r"\frac{«m1»·«v1» + «m2»·«v2»}{«m1» + «m2»}"),
    ("Coeficiente de restitución", "", r"v_{2}' - v_{1}'\;=\;e\left(v_{1} - v_{2}\right)"),
    ("", "f1", r"«V» - \frac{«e»·«m2»·\left(«v1» - «v2»\right)}{«m1» + «m2»}"),
    ("", "f2", r"«V» + \frac{«e»·«m1»·\left(«v1» - «v2»\right)}{«m1» + «m2»}"),
    ("Balance de energía", "E0", r"\frac{1}{2}·«m1»·«v1»^{2} + \frac{1}{2}·«m2»·«v2»^{2}"),
    ("", "E1", r"\frac{1}{2}·«m1»·«f1»^{2} + \frac{1}{2}·«m2»·«f2»^{2}"),
]


def _rueda_plano(tipo: str, g: str, th: str, claves: Mapping[str, str]) -> tuple[dict, list]:
    s = {"g": f"g|{g}|m/s^{{2}}", "th": rf"\theta|{th}|°", "b": f"\\beta|={BETA[tipo]}|" if tipo in BETA else r"\beta|factor_inercia_beta|", **claves}
    return s, [
        ("Momento de inercia", "", _beta(tipo)), ("", "I", "«b»·«m»·«R»^{2}"),
        ("Rueda sin deslizar", "", r"m\,g\,\sin\theta - F_{r}\;=\;m\,a,\quad F_{r}\,R\;=\;I\,\frac{a}{R}"),
        ("", "a", r"\frac{«g»·\sin «th»}{1 + «b»}"), ("", "Fr", "«b»·«m»·«a»"),
        ("Condición para no deslizar", "", r"F_{r}\;\leq\;\mu\,N"), ("", "N", r"«m»·«g»·\cos «th»"),
        ("", "Fm", "«mu»·«N»"),
        ("", "tm", r"\arctan\left(\frac{«mu»·\left(1 + «b»\right)}{«b»}\right)"),
        ("Aceleración angular", "al", r"\frac{«a»}{«R»}"),
        ("Velocidad al bajar", "v", r"\sqrt{2·«a»·\frac{«h»}{\sin «th»}}"),
    ]


def _inversa(d: Mapping):
    n = len(d["posiciones_m"])
    s = {"m": "m|masa_kg|kg", "D": r"\Delta t||s", "a": "t_{1}|tiempos_s.0|s", "b": "t_{2}|tiempos_s.1|s", "v": "v_{ini}||m/s", "w": "v_{fin}||m/s", "E": r"\Delta E_{c}|delta_energia_cinetica_J|J", "F": "F_{max}|fuerza_maxima_abs_N|N", "A": "a_{max}|aceleracion_maxima_abs_m_s2|m/s^{2}"}
    s |= {f"x{i}": f"x_{{{i + 1}}}|posiciones_m.{i}|m" for i in (0, 2, n - 3, n - 1)}
    return s, [
        ("Velocidad y aceleración en cada punto, con sus dos vecinos", "", r"v_{i}\;=\;\frac{x_{i+1} - x_{i-1}}{2\,\Delta t},\quad a_{i}\;=\;\frac{x_{i+1} - 2x_{i} + x_{i-1}}{\Delta t^{2}}"), ("", "D", "«b» - «a»"), ("Fuerza máxima", "F", "«m»·«A»"),
        ("Del primer punto interior al último", "v", r"\frac{«x2» - «x0»}{2·«D»}"), ("", "w", rf"\frac{{«x{n - 1}» - «x{n - 3}»}}{{2·«D»}}"), ("El trabajo de la fuerza es lo que gana en energía cinética", "E", r"\frac{«m»}{2}·\left(«w»^{2} - «v»^{2}\right)"),
    ]


def _plastico(d: Mapping):
    p = d["puntos_tension_deformacion"]
    s = {"E": "E|E_Pa|Pa", "s": r"\sigma_{y}|limite_elastico_Pa|Pa", "u": "u_{e}|energia_elastica_J_m3|J/m^{3}", "U": "u|energia_por_unidad_volumen_J_m3|J/m^{3}", "e": r"\varepsilon_{y}|deformacion_fluencia|"}
    s |= {f"e{i}": rf"\varepsilon_{{{i + 1}}}|puntos_tension_deformacion.{i}.0|" for i in range(len(p))} | {f"s{i}": rf"\sigma_{{{i + 1}}}|puntos_tension_deformacion.{i}.1|Pa" for i in range(len(p))}
    j = next((i for i in range(1, len(p)) if p[i - 1][1] < d["limite_elastico_Pa"] <= p[i][1]), None)
    fluye = [("Donde la curva llega al límite elástico", "e", rf"«e{j - 1}» + \left(«e{j}» - «e{j - 1}»\right)·\frac{{«s» - «s{j - 1}»}}{{«s{j}» - «s{j - 1}»}}")] if j else []
    area = [("Energía por unidad de volumen: el área bajo la curva", "U", " + ".join(rf"\frac{{«s{i}» + «s{i + 1}»}}{{2}}·\left(«e{i + 1}» - «e{i}»\right)" for i in range(len(p) - 1)))] if len(p) <= 6 else []
    return s, [*fluye, *area, ("La parte que se recupera", "u", r"\frac{«s»^{2}}{2·«E»}")]


LEYES: list[Ley] = [
    Ley("centro_de_masas_discreto", {}, (), segun=_centro_de_masas),
    Ley("calculadora_sistemes_particules_colisions_general", {}, (), {"modo": "sistema_particulas"}, _centro_de_masas),
    Ley("calculadora_sistemes_particules_colisions_general", {
        "M": "M|masa_total_kg|kg", "x": "v_{CM,x}|velocidad_cm_m_s.0|m/s", "y": "v_{CM,y}|velocidad_cm_m_s.1|m/s", "z": "v_{CM,z}|velocidad_cm_m_s.2|m/s",
        "E": "E_{c}|energia_cinetica_total_J|J", "C": "E_{CM}|energia_cinetica_cm_J|J", "r": "E_{rel}|energia_cinetica_relativa_J|J",
    }, [
        ("Energía del centro de masas y energía interna", "C", r"\frac{1}{2}·«M»·\left(«x»^{2} + «y»^{2} + «z»^{2}\right)"), ("", "r", "«E» - «C»"),
    ], {"modo": "sistema_particulas"}),
    Ley("teorema_konig_energia", {"T": "E_{c}|energia_cinetica_total|J", "C": "E_{CM}|energia_cinetica_CM_orbital|J", "i": "E_{int}|energia_cinetica_interna_SCM|J"}, [
        ("Teorema de König", "", r"E_{c}\;=\;\frac{1}{2}\,M\,V_{CM}^{2} + E_{int}"), ("", "i", "«T» - «C»"),
    ]),
    Ley("calculadora_sistemes_particules_colisions_general", _CHOQUE_G, [
        *_LINEAS_CHOQUE, ("", "dE", "«E0» - «E1»"), ("Impulso sobre la primera", "J", r"«m1»·\left(«f1» - «v1»\right)"),
    ], {"modo": "colision_1d"}),
    Ley("colision_dos_cuerpos_1d", _CHOQUE, [*_LINEAS_CHOQUE, ("", "dE", "«E1» - «E0»")]),
    Ley("colision_masa_pesada", {"v": "v_{x}|v_xi|m/s", "y": "v_{y}|v_yi|m/s", "V": "V_{0}|V0_x|m/s", "e": "e|e|", "f": "v_{x}'|v_xf|m/s", "s": "v'|celeridad_final|m/s"}, [
        ("La masa grande no cambia de velocidad", "", r"v_{x}' - V_{0}\;=\;-e\left(v_{x} - V_{0}\right)"), ("", "f", r"«V» - «e»·\left(«v» - «V»\right)"),
        ("Rapidez final", "s", r"\sqrt{«f»^{2} + «y»^{2}}"),
    ]),
    Ley("choque_con_muelle_1d", {
        "m1": "m_{1}|m1|kg", "m2": "m_{2}|m2|kg", "v1": "v_{1}|v1i|m/s", "v2": "v_{2}|v2i|m/s", "k": "k|k|N/m", "V": "V_{CM}|velocidad_CM|m/s",
        "mu": r"\mu||kg", "E": "E_{int}|energia_interna_SCM_J|J", "x": r"x_{max}|compresion_maxima_muelle_m|m", "f1": "v_{1}'|velocidad_v1f_SLAB|m/s", "f2": "v_{2}'|velocidad_v2f_SLAB|m/s",
    }, [
        ("Velocidad común en la máxima compresión", "V", r"\frac{«m1»·«v1» + «m2»·«v2»}{«m1» + «m2»}"),
        ("Energía que puede guardar el muelle", "mu", r"\frac{«m1»·«m2»}{«m1» + «m2»}"), ("", "E", r"\frac{1}{2}·«mu»·\left(«v1» - «v2»\right)^{2}"),
        ("Compresión máxima", "", r"\frac{1}{2}\,k\,x_{max}^{2}\;=\;E_{int}"), ("", "x", r"\sqrt{\frac{2·«E»}{«k»}}"),
        ("Velocidades al separarse", "f1", "2·«V» - «v1»"), ("", "f2", "2·«V» - «v2»"),
    ]),
    Ley("centro_de_masas_continuo", {"R": "R|R|m", "y": "y_{CM}|y_CM|m"}, [
        ("Centro de masas de un arco", "", r"y_{CM}\;=\;\frac{1}{\pi R}\int_{0}^{\pi} R\,\sin\theta\;R\,\mathrm{d}\theta"), ("", "y", r"\frac{2·«R»}{\pi}")], {"geometria": "alambre_semicircular"}),
    Ley("centro_de_masas_continuo", {"R": "R|R|m", "y": "y_{CM}|y_CM|m"}, [
        ("Centro de masas de un semicírculo", "", r"y_{CM}\;=\;\frac{2}{\pi R^{2}}\int_{0}^{R}\int_{0}^{\pi} r\,\sin\theta\;r\,\mathrm{d}\theta\,\mathrm{d}r"), ("", "y", r"\frac{4·«R»}{3·\pi}")], {"geometria": "placa_semicircular"}),
    Ley("centro_masas_barra_no_uniforme", {"k": "k|k|m^{-1}", "L": "L|L|m", "M": "M|M|kg", "l": r"\lambda_{0}|lambda_0|kg/m", "x": "x_{CM}|x_CM|m"}, [
        ("La masa fija la densidad", "", r"M\;=\;\int_{0}^{L}\lambda_{0}\left(1 + k\,x\right)\mathrm{d}x"), ("", "l", r"\frac{«M»}{«L»·\left(1 + \frac{«k»·«L»}{2}\right)}"),
        ("Centro de masas", "", r"x_{CM}\;=\;\frac{1}{M}\int_{0}^{L} x\,\lambda(x)\,\mathrm{d}x"), ("", "x", r"\frac{«l»·«L»^{2}}{«M»}·\left(\frac{1}{2} + \frac{«k»·«L»}{3}\right)"),
    ]),
    Ley("masa_reducida_y_dos_cuerpos", {
        "m1": "m_{1}|m1|kg", "m2": "m_{2}|m2|kg", "k": "k|k|N/m", "d": r"\delta|delta|m", "mu": r"\mu|masa_reducida_mu|kg", "w": r"\omega|frecuencia_angular_omega|rad/s",
        "T": "T|periodo_T|s", "v": "v_{rel}|velocidad_relativa_maxima|m/s", "a": "v_{1}|v1_maxima|m/s", "b": "v_{2}|v2_maxima|m/s", "E": "E|energia_mecanica_total|J",
    }, [
        ("Masa reducida", "mu", r"\frac{«m1»·«m2»}{«m1» + «m2»}"), ("Oscilación relativa", "w", r"\sqrt{\frac{«k»}{«mu»}}"), ("", "T", r"\frac{2·\pi}{«w»}"),
        ("Velocidades máximas", "v", "«w»·«d»"), ("", "a", r"\frac{«m2»}{«m1» + «m2»}·«v»"), ("", "b", r"\frac{«m1»}{«m1» + «m2»}·«v»"), ("Energía", "E", r"\frac{1}{2}·«k»·«d»^{2}"),
    ], {"modo": "resorte_acoplado"}),
    Ley("masa_reducida_y_dos_cuerpos", {
        "m1": "M_{1}|M1|kg", "m2": "m_{2}|m2|kg", "R": "R|R|m", "G": r"G|=G|N\cdot m^{2}/kg^{2}", "mu": r"\mu|masa_reducida_mu|kg", "x": "r_{1}|distancia_CM_a_centro1_km|km", "T": "T|periodo_segundos|s",
    }, [
        ("Masa reducida", "mu", r"\frac{«m1»·«m2»}{«m1» + «m2»}"),
        ("Tercera ley de Kepler con las dos masas", "", r"T^{2}\;=\;\frac{4\pi^{2}R^{3}}{G\left(M_{1} + m_{2}\right)}"), ("", "T", r"2·\pi·\sqrt{\frac{«R»^{3}}{«G»·\left(«m1» + «m2»\right)}}"),
    ], {"modo": "gravitatorio"}),
    Ley("viga_biapoyada_cargas", {}, (), segun=_viga),
    Ley("equilibrio_general_2d", {
        "a": "u_{1x}|direcciones.0.0|", "b": "u_{1y}|direcciones.0.1|", "c": "u_{2x}|direcciones.1.0|", "d": "u_{2y}|direcciones.1.1|",
        "X": "F_{x}|suma_conocidas_x_N|N", "Y": "F_{y}|suma_conocidas_y_N|N", "D": "D||", "p": "n_{1}||", "q": "n_{2}||", "A": "F_{1}|magnitud_1_N|N", "B": "F_{2}|magnitud_2_N|N",
    }, [
        ("La suma de fuerzas es cero", "", r"F_{1}\,\frac{u_{1x}}{n_{1}} + F_{2}\,\frac{u_{2x}}{n_{2}} + F_{x}\;=\;0"), ("", "", r"F_{1}\,\frac{u_{1y}}{n_{1}} + F_{2}\,\frac{u_{2y}}{n_{2}} + F_{y}\;=\;0"),
        ("Largo de cada dirección (u no tiene por qué ser unitario)", "p", r"\sqrt{«a»^{2} + «b»^{2}}"), ("", "q", r"\sqrt{«c»^{2} + «d»^{2}}"),
        ("", "D", "«a»·«d» - «c»·«b»"), ("Despejar las dos fuerzas", "A", r"«p»·\frac{«c»·«Y» - «d»·«X»}{«D»}"), ("", "B", r"«q»·\frac{«b»·«X» - «a»·«Y»}{«D»}"),
    ]),
    Ley("dinamica_inversa_analitica", {"m": "m|masa_kg|kg", "v": "v|velocidad_m_s|m/s", "a": "a|aceleracion_m_s2|m/s^{2}", "F": "F|fuerza_N|N", "E": "E_{c}|energia_cinetica_J|J"}, [
        ("Derivar la posición", "", r"v\;=\;\frac{\mathrm{d}x}{\mathrm{d}t},\quad a\;=\;\frac{\mathrm{d}^{2}x}{\mathrm{d}t^{2}}"), ("Segunda ley de Newton", "F", "«m»·«a»"), ("Energía cinética", "E", r"\frac{1}{2}·«m»·«v»^{2}"),
    ]),
    # -- sólido rígido
    *(Ley("energia_solido_rodante", {
        "g": "g|g|m/s^{2}", "m": "m|m|kg", "R": "R|R|m", "h": "h|h|m", "b": f"\\beta|={BETA[t]}|", "v": "v|v_CM|m/s", "w": r"\omega|velocidad_angular_omega|rad/s",
        "U": "U|energia_potencial_inicial|J", "T": "E_{tras}|energia_cinetica_traslacion|J", "r": "E_{rot}|energia_cinetica_rotacion|J",
    }, [
        ("Momento de inercia", "", _beta(t)), ("Se conserva la energía", "", r"m\,g\,h\;=\;\frac{1}{2}\,m\,v^{2} + \frac{1}{2}\,I\,\omega^{2},\quad v\;=\;\omega R"), ("", "U", "«m»·«g»·«h»"),
        ("", "v", r"\sqrt{\frac{2·«g»·«h»}{1 + «b»}}"), ("", "w", r"\frac{«v»}{«R»}"),
        ("Reparto de la energía", "T", r"\frac{1}{2}·«m»·«v»^{2}"), ("", "r", r"\frac{1}{2}·«b»·«m»·«v»^{2}"),
    ], {"tipo": t}) for t in ("esfera_maciza", "cilindro_macizo", "anillo", "esfera_hueca")),
    *(Ley("rodadura_plano_inclinado", *_rueda_plano(t, "g", "theta_grados", {
        "m": "m|M|kg", "R": "R|R|m", "mu": r"\mu|mu|", "a": "a|aceleracion_CM|m/s^{2}", "Fr": "F_{r}|fuerza_rozamiento_Fr|N", "N": "N|fuerza_normal|N", "Fm": r"\mu\,N||N",
        "tm": r"\theta_{max}|angulo_maximo_rodadura_grados|°", "I": r"I||kg\cdot m^{2}", "al": r"\alpha||rad/s^{2}", "h": "h|_|m", "v": "v|_|m/s"}), {"tipo": t})
      for t in ("esfera_maciza", "cilindro_macizo", "aro_o_corteza", "esfera_hueca")),
    *(Ley("calculadora_solido_rigido_rodadura_general", *_rueda_plano(t, "gravedad_m_s2", "angulo_plano_deg", {
        "m": "m|masa_kg|kg", "R": "R|radio_m|m", "mu": r"\mu_{e}|coeficiente_rozamiento_estatico|", "a": "a|aceleracion_centro_masas_m_s2|m/s^{2}", "Fr": "F_{r}|fuerza_rozamiento_N|N",
        "N": "N||N", "Fm": r"\mu_{e}\,N||N", "tm": r"\theta_{max}||°", "I": r"I|momento_inercia_cm_kg_m2|kg\cdot m^{2}", "al": r"\alpha|aceleracion_angular_rad_s2|rad/s^{2}",
        "h": "h|altura_descenso_m|m", "v": "v|velocidad_tras_descenso_h_m_s|m/s"}), {"geometria": t})
      for t in ("esfera_solida", "cilindro_solido", "aro", "esfera_hueca", "otro")),
    *(Ley("momento_inercia_geometrias", {"M": "M|M|kg", "R": "R|R|m", "L": "L|L|m", "a": "a|a|m", "b": "b|b|m", "r": "R_{1}|R1|m", "s": "R_{2}|R2|m", "I": r"I|momento_inercia_I|kg\cdot m^{2}"}, [
        ("Momento de inercia", "", r"I\;=\;\int r^{2}\,\mathrm{d}m"), ("", "I", f)], {"tipo": t}) for t, f in {
            "esfera_maciza": r"\frac{2}{5}·«M»·«R»^{2}", "esfera_hueca": r"\frac{2}{3}·«M»·«R»^{2}", "cilindro_macizo_eje": r"\frac{1}{2}·«M»·«R»^{2}", "disco_eje": r"\frac{1}{2}·«M»·«R»^{2}",
            "disco_diametro": r"\frac{1}{4}·«M»·«R»^{2}", "cilindro_macizo_transversal": r"\frac{1}{4}·«M»·«R»^{2} + \frac{1}{12}·«M»·«L»^{2}", "corteza_cilindrica": "«M»·«R»^{2}",
            "cilindro_hueco": r"\frac{1}{2}·«M»·\left(«r»^{2} + «s»^{2}\right)", "barra_centro": r"\frac{1}{12}·«M»·«L»^{2}", "barra_extremo": r"\frac{1}{3}·«M»·«L»^{2}",
            "lamina_delgada": r"\frac{1}{12}·«M»·\left(«a»^{2} + «b»^{2}\right)", "cono_eje": r"\frac{3}{10}·«M»·«R»^{2}"}.items()),
    Ley("teorema_steiner", {"I": r"I_{CM}|I_CM|kg\cdot m^{2}", "M": "M|M|kg", "d": "d|d|m", "O": r"I_{O}|I_O|kg\cdot m^{2}"}, [("Teorema de Steiner", "O", "«I» + «M»·«d»^{2}")]),
    Ley("momento_inercia_compuesto", {
        "A": "M_{a}|M_anillo|kg", "m": "M_{r}|M_radio|kg", "N": "N|N_radios|", "R": "R|R|m", "a": r"I_{a}|I_anillo|kg\cdot m^{2}", "r": r"I_{r}|I_radios_total|kg\cdot m^{2}", "I": r"I|I_total|kg\cdot m^{2}",
        "M": "M|masa_total|kg", "k": "k|radio_de_giro|m"}, [
        ("El anillo", "a", "«A»·«R»^{2}"), ("Los radios, varillas por un extremo", "r", r"«N»·\frac{1}{3}·«m»·«R»^{2}"), ("Se suman los momentos de inercia", "I", "«a» + «r»"),
        ("Radio de giro", "M", "«A» + «N»·«m»"), ("", "k", r"\sqrt{\frac{«I»}{«M»}}"),
    ]),
    *(Ley("rodadura_rueda", {
        "M": "M|M|kg", "R": "R|R|m", "mu": r"\mu|mu|", "g": "g|g|m/s^{2}", "b": f"\\beta|={BETA[t]}|", "I": r"I_{CM}|I_CM|kg\cdot m^{2}", "O": r"I_{O}|I_O|kg\cdot m^{2}",
        "f": r"\frac{F_{r}}{F}|fraccion_rozamiento_Fr_sobre_F|", "r": "F_{r,max}|fuerza_rozamiento_maxima|N", "F": "F_{max}|fuerza_maxima_sin_deslizar|N", "a": "a_{max}|aceleracion_maxima_sin_deslizar|m/s^{2}"}, [
        ("Momento de inercia", "I", "«b»·«M»·«R»^{2}"), ("", "O", "«I» + «M»·«R»^{2}"),
        ("Rodar sin deslizar", "", r"F - F_{r}\;=\;M\,a,\quad F_{r}\,R\;=\;I_{CM}\,\frac{a}{R}"), ("", "f", r"\frac{«I»}{«O»}"),
        ("Límite del rozamiento", "r", "«mu»·«M»·«g»"), ("", "F", r"\frac{«r»}{«f»}"), ("", "a", r"\frac{«F» - «r»}{«M»}"),
    ], {"tipo_rueda": t}) for t in ("anillo", "cilindro_macizo")),
    Ley("frenado_zapata_cilindro", {
        "M": "M|M|kg", "R": "R|R|m", "n": "n|rpm|rpm", "mu": r"\mu|mu|", "F": "F|F|N", "I": r"I|momento_inercia_I|kg\cdot m^{2}", "f": "F_{r}|fuerza_friccion_Fr_N|N", "t": r"\tau|momento_frenado_tau_Nm|N\cdot m",
        "a": r"\alpha|aceleracion_angular_alpha_rad_s2|rad/s^{2}", "w": r"\omega_{0}||rad/s", "T": "t|tiempo_frenado_segundos|s", "p": r"\Delta\theta|angulo_girado_rad|rad", "v": "N|numero_vueltas|", "E": "E|energia_cinetica_disipada_J|J"}, [
        ("Rozamiento y momento de frenado", "f", "«mu»·«F»"), ("", "t", "«f»·«R»"), ("Segunda ley en rotación", "I", r"\frac{1}{2}·«M»·«R»^{2}"), ("", "a", r"\frac{«t»}{«I»}"),
        ("Hasta pararse", "w", r"«n»·\frac{2·\pi}{60}"), ("", "T", r"\frac{«w»}{«a»}"), ("", "p", r"\frac{«w»^{2}}{2·«a»}"), ("", "v", r"\frac{«p»}{2·\pi}"), ("Energía disipada", "E", r"\frac{1}{2}·«I»·«w»^{2}"),
    ]),
    Ley("atwood_con_inercia_polea", {
        "g": "g|g|m/s^{2}", "a1": "m_{1}|m1|kg", "a2": "m_{2}|m2|kg", "M": "M|M_polea|kg", "R": "R|R|m", "h": "h|h|m", "I": r"I|inercia_polea_I|kg\cdot m^{2}", "a": "a|aceleracion_a_m_s2|m/s^{2}",
        "T1": "T_{1}|tension_cuerda_m1_T1_N|N", "T2": "T_{2}|tension_cuerda_m2_T2_N|N", "v": "v|velocidad_final_v_m_s|m/s", "w": r"\omega|velocidad_angular_final_omega_rad_s|rad/s"}, [
        ("Momento de inercia de la polea", "I", r"\frac{1}{2}·«M»·«R»^{2}"),
        ("Las tres ecuaciones de movimiento", "", r"T_{1} - m_{1}g\;=\;m_{1}a"), ("", "", r"m_{2}g - T_{2}\;=\;m_{2}a"), ("", "", r"\left(T_{2} - T_{1}\right)R\;=\;I\,\frac{a}{R}"),
        ("Aceleración", "a", r"\frac{\left(«a2» - «a1»\right)·«g»}{«a1» + «a2» + \frac{«I»}{«R»^{2}}}"), ("Tensiones", "T1", r"«a1»·\left(«g» + «a»\right)"), ("", "T2", r"«a2»·\left(«g» - «a»\right)"),
        ("Velocidad tras recorrer h", "v", r"\sqrt{2·|«a»|·«h»}"), ("", "w", r"\frac{«v»}{«R»}"),
    ]),
    *(Ley("cilindro_deslizamiento_a_rodadura", {
        "g": "g|g|m/s^{2}", "v": "v_{0}|v0|m/s", "mu": r"\mu|mu|", "R": "R|R|m", "b": f"\\beta|={BETA[t]}|", "a": "a|aceleracion_lineal_deslizamiento|m/s^{2}", "al": r"\alpha|aceleracion_angular_deslizamiento|rad/s^{2}",
        "T": "t|tiempo_hasta_rodadura_s|s", "f": "v|velocidad_rodadura_final_m_s|m/s", "x": "x|distancia_deslizada_m|m", "w": r"\omega|velocidad_angular_final_rad_s|rad/s"}, [
        ("Momento de inercia", "", _beta(t)), ("El rozamiento frena y hace girar", "a", "-«mu»·«g»"), ("", "al", r"\frac{«mu»·«g»}{«b»·«R»}"),
        ("Deja de deslizar cuando v = ωR", "", r"v_{0} + a\,t\;=\;\alpha\,t\,R"), ("", "T", r"\frac{«b»·«v»}{\left(1 + «b»\right)·«mu»·«g»}"), ("", "f", "«v» + «a»·«T»"), ("", "w", r"\frac{«f»}{«R»}"),
        ("Distancia deslizando", "x", r"«v»·«T» + \frac{1}{2}·«a»·«T»^{2}"),
    ], {"tipo": t}) for t in ("cilindro_macizo", "esfera_maciza", "esfera_hueca", "anillo")),
    Ley("rodadura_billar", {"M": "M|M|kg", "R": "R|R|m", "h": "h|h|m", "F": "F|F|N", "r": "F_{r}|fuerza_rozamiento_Fr|N", "a": "a|aceleracion_CM|m/s^{2}", "p": "h_{0}|altura_punto_dulce_sin_friccion|m"}, [
        ("Traslación y giro de la bola", "", r"F + F_{r}\;=\;M\,a,\quad F\,h - F_{r}\,R\;=\;\frac{2}{5}\,M\,R^{2}\,\frac{a}{R}"), ("", "p", r"\frac{2}{5}·«R»"), ("", "a", r"\frac{5·«F»}{7·«M»}·\left(1 + \frac{«h»}{«R»}\right)"),
        ("Rozamiento", "r", "«M»·«a» - «F»"),
    ]),
    Ley("tensor_inercia_rotacion_3d", {
        "m": "m|masa_kg|kg", "a": "a|a_m|m", "b": "b|b_m|m", "c": "c|c_m|m", "x": r"\omega_{x}|omega_rad_s.0|rad/s", "y": r"\omega_{y}|omega_rad_s.1|rad/s", "z": r"\omega_{z}|omega_rad_s.2|rad/s",
        "X": r"I_{xx}|Ixx_kg_m2|kg\cdot m^{2}", "Y": r"I_{yy}|Iyy_kg_m2|kg\cdot m^{2}", "Z": r"I_{zz}|Izz_kg_m2|kg\cdot m^{2}", "A": r"L_{x}|Lx|kg\cdot m^{2}/s", "B": r"L_{y}|Ly|kg\cdot m^{2}/s", "C": r"L_{z}|Lz|kg\cdot m^{2}/s",
        "L": r"L|modulo_L|kg\cdot m^{2}/s", "E": "E_{rot}|energia_rotacional_J|J"}, [
        ("Momentos principales de un bloque", "X", r"\frac{«m»}{12}·\left(«b»^{2} + «c»^{2}\right)"), ("", "Y", r"\frac{«m»}{12}·\left(«a»^{2} + «c»^{2}\right)"), ("", "Z", r"\frac{«m»}{12}·\left(«a»^{2} + «b»^{2}\right)"),
        ("Momento angular", "A", "«X»·«x»"), ("", "B", "«Y»·«y»"), ("", "C", "«Z»·«z»"), ("", "L", r"\sqrt{«A»^{2} + «B»^{2} + «C»^{2}}"),
        ("Energía de rotación", "E", r"\frac{1}{2}·\left(«A»·«x» + «B»·«y» + «C»·«z»\right)"),
    ]),
    Ley("precesion_y_rotacion_libre", {
        "m": "m|masa_kg|kg", "d": "d|distancia_cm_m|m", "I": r"I_{3}|I3_kg_m2|kg\cdot m^{2}", "w": r"\omega_{s}|omega_spin_rad_s|rad/s", "g": "g|g_m_s2|m/s^{2}", "t": r"\tau|torque_gravitatorio_N_m|N\cdot m",
        "O": r"\Omega|frecuencia_precesion_rad_s|rad/s", "T": "T|periodo_precesion_s|s"}, [
        ("Momento del peso", "t", "«m»·«g»·«d»"), ("Precesión", "", r"\tau\;=\;\frac{\mathrm{d}L}{\mathrm{d}t}\;=\;\Omega\,I_{3}\,\omega_{s}"), ("", "O", r"\frac{«t»}{«I»·«w»}"), ("", "T", r"\frac{2·\pi}{«O»}"),
    ], {"modo": "peon"}),
    Ley("precesion_y_rotacion_libre", {
        "I": r"I_{1}|I1_kg_m2|kg\cdot m^{2}", "K": r"I_{3}|I3_kg_m2|kg\cdot m^{2}", "x": r"\omega_{1}|omega_inicial_rad_s.0|rad/s", "y": r"\omega_{2}|omega_inicial_rad_s.1|rad/s", "z": r"\omega_{3}|omega_inicial_rad_s.2|rad/s",
        "O": r"\Omega|frecuencia_precesion_cuerpo_rad_s|rad/s", "E": "E_{rot}|energia_rotacional_J|J"}, [
        ("Ecuaciones de Euler con dos momentos iguales", "O", r"\frac{«K» - «I»}{«I»}·«z»"), ("Energía de rotación", "E", r"\frac{1}{2}·«I»·\left(«x»^{2} + «y»^{2}\right) + \frac{1}{2}·«K»·«z»^{2}"),
    ], {"modo": "libre"}),
    Ley("dinamica_inversa_fuerza_variable", {}, (), segun=_inversa),
    Ley("plasticidad_endurecimiento_puntos", {}, (), segun=_plastico),
    Ley("rotacion_libre_euler_general", {
        **{f"I{i}": f"I_{{{i}}}|I{i}_kg_m2|kg\\cdot m^{{2}}" for i in (1, 2, 3)}, **{f"w{i}": rf"\omega_{{{i}}}|omega_inicial_rad_s.{i - 1}|rad/s" for i in (1, 2, 3)}, "E": "E|energia_rotacional_J|J", "L": r"L|modulo_L_kg_m2_s|kg\cdot m^{2}/s"}, [
        ("Ecuaciones de Euler: se integran paso a paso", "", r"I_{1}\dot\omega_{1} = \left(I_{2} - I_{3}\right)\omega_{2}\omega_{3},\quad I_{2}\dot\omega_{2} = \left(I_{3} - I_{1}\right)\omega_{3}\omega_{1},\quad I_{3}\dot\omega_{3} = \left(I_{1} - I_{2}\right)\omega_{1}\omega_{2}"),
        ("", "E", r"\frac{1}{2}·\left(«I1»·«w1»^{2} + «I2»·«w2»^{2} + «I3»·«w3»^{2}\right)"), ("Lo que no cambia al girar libre", "L", r"\sqrt{\left(«I1»·«w1»\right)^{2} + \left(«I2»·«w2»\right)^{2} + \left(«I3»·«w3»\right)^{2}}")]),
]

__all__ = ["LEYES"]
