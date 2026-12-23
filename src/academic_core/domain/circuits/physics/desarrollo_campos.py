# SPDX-License-Identifier: MIT
"""Fórmulas de gravitación, fluidos, elasticidad y ondas electromagnéticas (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .desarrollo import Ley

_G = r"G|=G|N\cdot m^{2}/kg^{2}"
_KMU = {"M": "M|masa_central_kg|kg", "m": "m|masa_satelite_kg|kg", "G": _G, "u": r"\mu||m^{3}/s^{2}"}
_MU = ("Parámetro gravitatorio", "u", "«G»·«M»")

_SAT = {
    "G": r"G|G|N\cdot m^{2}/kg^{2}", "M": "M|M_central_kg|kg", "R": "R|R_cuerpo_m|m", "h": "h|altura_km*1000|m", "S": "T|periodo_sideral_s|s", "m": "m|m_satelite_kg|kg", "r": "r|radio_orbita_r_m|m", "H": "h|altura_h_m|m",
    "g": "g_{0}|gravedad_superficie_g0_m_s2|m/s^{2}", "k": "g|gravedad_altura_gh_m_s2|m/s^{2}", "v": "v|velocidad_orbital_m_s|m/s", "T": "T|periodo_orbital_s|s", "e": "v_{esc}|velocidad_escape_superficie_m_s|m/s", "E": "E_{c}|energia_cinetica_orbita_J|J",
    "U": "E_{p}|energia_potencial_orbita_J|J", "W": "E|energia_mecanica_orbita_J|J",
}
_SAT_FIN = [
    ("La gravedad es la fuerza centrípeta", "", r"\frac{G\,M\,m}{r^{2}}\;=\;\frac{m\,v^{2}}{r}"), ("", "v", r"\sqrt{\frac{«G»·«M»}{«r»}}"), ("", "T", r"\frac{2·\pi·«r»}{«v»}"), ("Gravedad en la superficie y en la órbita", "g", r"\frac{«G»·«M»}{«R»^{2}}"),
    ("", "k", r"\frac{«G»·«M»}{«r»^{2}}"), ("Velocidad de escape", "e", r"\sqrt{\frac{2·«G»·«M»}{«R»}}"), ("Energía en la órbita", "E", r"\frac{1}{2}·«m»·«v»^{2}"), ("", "U", r"-\frac{«G»·«M»·«m»}{«r»}"), ("", "W", "«E» + «U»"),
]


def _masas(d: Mapping):
    ms, p = d.get("masas") or [], d.get("punto_eval") or [0, 0, 0]
    s = {"G": r"G|G|N\cdot m^{2}/kg^{2}", "V": "V|potencial_gravitatorio_total_J_kg|J/kg", "g": "g|g_modulo_m_s2|m/s^{2}"}
    for k, eje in enumerate("xyz"):
        s[eje] = f"{eje}|punto_eval.{k}|m"
        s[f"g{eje}"] = f"g_{{{eje}}}|g_vector_m_s2.{k}|m/s^{{2}}"
    ejes = [k for k in range(3) if any(abs((m.get("pos") or [0, 0, 0])[k] - p[k]) > 0 for m in ms)]
    lineas = [("Distancias al punto", "", r"r_{i}\;=\;\left|\vec{r} - \vec{r}_{i}\right|")]
    for i in range(len(ms)):
        s[f"m{i}"], s[f"r{i}"] = f"m_{{{i + 1}}}|masas.{i}.m_kg|kg", f"r_{{{i + 1}}}||m"
        for k in ejes:
            s[f"p{k}{i}"] = f"{'xyz'[k]}_{{{i + 1}}}|masas.{i}.pos.{k}|m"
        lineas.append(("", f"r{i}", r"\sqrt{" + " + ".join(rf"\left(«{'xyz'[k]}» - «p{k}{i}»\right)^{{2}}" for k in ejes) + "}"))
    for n, k in enumerate(ejes):
        eje = "xyz"[k]
        lineas.append(("Suma de los campos" if n == 0 else "", f"g{eje}", r"-«G»·\left(" + " + ".join(rf"\frac{{«m{i}»·\left(«{eje}» - «p{k}{i}»\right)}}{{«r{i}»^{{3}}}}" for i in range(len(ms))) + r"\right)"))
    lineas += [("", "g", r"\sqrt{" + " + ".join(f"«g{'xyz'[k]}»^{{2}}" for k in ejes) + "}"),
               ("Potencial", "V", r"-«G»·\left(" + " + ".join(rf"\frac{{«m{i}»}}{{«r{i}»}}" for i in range(len(ms))) + r"\right)")]
    return s, lineas



def _apsides(d: Mapping) -> dict[str, str]:
    """El motor toma como periapsis la distancia menor, se escriba donde se escriba."""
    p, q = ("r_periapsis_m", "r_apoapsis_m") if d["r_periapsis_m"] <= d["r_apoapsis_m"] else ("r_apoapsis_m", "r_periapsis_m")
    return {"p": f"r_{{p}}|{p}|m", "q": f"r_{{a}}|{q}|m"}


_PULSO = {
    "T": "T_{fwhm}|T_fwhm_s|s", "U": "U|energia_pulso_J|J", "f": "f_{rep}|f_rep_hz|Hz", "A": "A|area_m2|m^{2}", "n": "n|n|", "c": "c|c|m/s", "d": "T_{ef}|duracion_efectiva_s|s", "P": "P_{pico}|potencia_pico_W|W",
    "M": r"\overline{P}|potencia_media_W|W", "F": "F|fluencia_J_m2|J/m^{2}", "S": "S_{pico}|densidad_poynting_pico_W_m2|W/m^{2}", "z": r"\eta||\Omega", "u": r"\mu_{0}|=1.25663706143591729e-6|H/m", "E": "E_{pico}|campo_E_pico_V_m|V/m", "H": "H_{pico}|campo_H_pico_A_m|A/m",
}



def _ciclo(d):
    p = d["puntos_H_B"]
    if len(p) > 6:
        return {}, []
    n = len(p)
    s = {"W": "w|perdida_por_ciclo_J_m3|J/m^{3}"} | {f"H{i}": f"H_{{{i + 1}}}|puntos_H_B.{i}.0|A/m" for i in range(n)} | {f"B{i}": f"B_{{{i + 1}}}|puntos_H_B.{i}.1|T" for i in range(n)}
    return s, [("Lo que se pierde en cada vuelta: el área del ciclo", "", r"w\;=\;\left|\oint H\,dB\right|"), ("", "W", r"\left|" + " + ".join(rf"\frac{{«H{i}» + «H{(i + 1) % n}»}}{{2}}·\left(«B{(i + 1) % n}» - «B{i}»\right)" for i in range(n)) + r"\right|")]


LEYES: list[Ley] = [
    # -- gravitación
    Ley("calculadora_gravitacio_kepler_orbites", {}, (), segun=lambda d: ({
        **_KMU, "r": "r|r_eval_m|m", **_apsides(d), "a": "a||m", "e": "e|excentricidad|", "T": "T|periodo_orbital_s|s", "v": "v|velocidad_eval_m_s|m/s", "x": "v_{p}|v_periapsis_m_s|m/s",
        "y": "v_{a}|v_apoapsis_m_s|m/s", "s": "v_{esc}|v_escape_eval_m_s|m/s", "E": r"\varepsilon|energia_especifica_j_kg|J/kg", "W": "E|energia_mecanica_total_j|J", "h": r"h|momento_angular_especifico_m2_s|m^{2}/s"}, [
        _MU, ("Forma de la órbita", "a", r"\frac{«p» + «q»}{2}"), ("", "e", r"\frac{«q» - «p»}{«q» + «p»}"), ("Tercera ley de Kepler", "T", r"2·\pi·\sqrt{\frac{«a»^{3}}{«u»}}"),
        ("Velocidad: ecuación de la energía", "v", r"\sqrt{«u»·\left(\frac{2}{«r»} - \frac{1}{«a»}\right)}"), ("", "x", r"\sqrt{«u»·\left(\frac{2}{«p»} - \frac{1}{«a»}\right)}"), ("", "y", r"\sqrt{«u»·\left(\frac{2}{«q»} - \frac{1}{«a»}\right)}"),
        ("", "s", r"\sqrt{\frac{2·«u»}{«r»}}"), ("Lo que se conserva", "E", r"-\frac{«u»}{2·«a»}"), ("", "W", "«m»·«E»"), ("", "h", "«p»·«x»")])),
    Ley("calculadora_maniobres_hohmann", {
        **_KMU, "p": "r_{1}|r_inicial_m|m", "q": "r_{2}|r_final_m|m", "v": "v_{1}|v_circ_inicial_m_s|m/s", "w": "v_{2}|v_circ_final_m_s|m/s", "a": "a_{t}||m", "x": "v_{t1}||m/s", "y": "v_{t2}||m/s", "d": r"\Delta v_{1}|delta_v1_m_s|m/s",
        "e": r"\Delta v_{2}|delta_v2_m_s|m/s", "D": r"\Delta v|delta_v_total_m_s|m/s", "T": "t|tiempo_transferencia_s|s"}, [
        _MU, ("Velocidades de las dos órbitas circulares", "v", r"\sqrt{\frac{«u»}{«p»}}"), ("", "w", r"\sqrt{\frac{«u»}{«q»}}"), ("Elipse de transferencia", "a", r"\frac{«p» + «q»}{2}"), ("", "x", r"\sqrt{«u»·\left(\frac{2}{«p»} - \frac{1}{«a»}\right)}"),
        ("", "y", r"\sqrt{«u»·\left(\frac{2}{«q»} - \frac{1}{«a»}\right)}"), ("Los dos impulsos", "d", r"\left|«x» - «v»\right|"), ("", "e", r"\left|«w» - «y»\right|"), ("", "D", "«d» + «e»"), ("Media vuelta de la elipse", "T", r"\pi·\sqrt{\frac{«a»^{3}}{«u»}}")]),
    Ley("calculadora_camp_gravitatori_newtonia", _SAT, [("Radio de la órbita", "r", "«R» + «h»"), *_SAT_FIN], {"modo": "satelite_orbita"}),
    Ley("calculadora_camp_gravitatori_newtonia", _SAT, [("Radio para ese periodo", "", r"T^{2}\;=\;\frac{4\pi^{2}r^{3}}{G\,M}"), ("", "r", r"\sqrt[3]{\frac{«G»·«M»·«S»^{2}}{4·\pi^{2}}}"), ("", "H", "«r» - «R»"), *_SAT_FIN], {"modo": "geoestacionario"}),
    Ley("calculadora_camp_gravitatori_newtonia", {}, (), {"modo": "superposicion_masas"}, _masas),
    Ley("mareas_potencial_efectivo", {"G": _G, "M": "M|M_fuente_kg|kg", "d": "d|distancia_m|m", "R": "R|radio_cuerpo_m|m", "a": "a_{eje}|aceleracion_marea_axial_m_s2|m/s^{2}", "t": "a_{trans}|aceleracion_marea_transversal_m_s2|m/s^{2}", "V": "V|potencial_marea_J_kg|J/kg",
        "x": "a_{exacta}|aceleracion_exacta_eje_m_s2|m/s^{2}"}, [
        ("Diferencia de atracción entre la cara y el centro", "x", r"«G»·«M»·\left(\frac{1}{\left(«d» - «R»\right)^{2}} - \frac{1}{«d»^{2}}\right)"), ("Aproximación para R mucho menor que d", "a", r"\frac{2·«G»·«M»·«R»}{«d»^{3}}"), ("", "t", r"\frac{«G»·«M»·«R»}{«d»^{3}}"),
        ("Potencial de marea", "V", r"\frac{«G»·«M»·«R»^{2}}{«d»^{3}}")]),
    Ley("potencial_efectivo_orbita", {
        "u": r"\mu|mu_m3_s2|m^{3}/s^{2}", "h": "h|h_especifico_m2_s|m^{2}/s", "E": r"\varepsilon|eps_energia_J_kg|J/kg", "r": "r|r_m|m", "U": "U_{ef}|U_efectivo_en_r_J_kg|J/kg", "e": "e|excentricidad|", "p": "r_{p}|r_periapsis_m|m", "q": "r_{a}|r_apoapsis_m|m"}, [
        ("Potencial efectivo", "U", r"\frac{«h»^{2}}{2·«r»^{2}} - \frac{«u»}{«r»}"), ("Puntos donde toda la energía es potencial", "e", r"\sqrt{1 + \frac{2·«E»·«h»^{2}}{«u»^{2}}}"), ("", "p", r"\frac{«h»^{2}}{«u»·\left(1 + «e»\right)}"), ("", "q", r"\frac{«h»^{2}}{«u»·\left(1 - «e»\right)}")]),
    # -- fluidos
    Ley("calculadora_hidrostatica_arquimedes", {}, (), segun=lambda d: ({
        "p": "p_{0}|presion_superficie_pa|Pa", "g": "g|gravedad_g_m_s2|m/s^{2}", "d": r"\rho|densidad_fluido_kg_m3|kg/m^{3}", "h": "h|profundidad_h_m|m", "V": "V|volumen_cuerpo_m3|m^{3}", "c": r"\rho_{c}|densidad_cuerpo_kg_m3|kg/m^{3}",
        "m": "p_{man}|presion_manometrica_kpa*1000|Pa", "a": "p|presion_absoluta_kpa*1000|Pa", "P": "P|peso_real_cuerpo_n|N", "E": "E|empuje_arquimedes_n|N", "x": "P_{ap}|peso_aparente_n|N", "s": "V_{s}|volumen_sumergido_m3|m^{3}"}, [
        ("Presión a esa profundidad", "m", "«d»·«g»·«h»"), ("", "a", "«p» + «m»"), ("Peso del cuerpo", "P", "«c»·«V»·«g»"),
        *([("Flota: el empuje iguala al peso", "s", r"\frac{«c»}{«d»}·«V»")] if d["densidad_cuerpo_kg_m3"] < d["densidad_fluido_kg_m3"] else [("Se hunde: desaloja todo su volumen", "s", "«V»")]),
        ("Empuje de Arquímedes", "E", "«d»·«s»·«g»"), ("", "x", "«P» - «E»")])),
    Ley("calculadora_hidrodinamica_bernoulli_poiseuille", {
        "g": "g|gravedad_g_m_s2|m/s^{2}", "a": "h_{1}|altura_1_m|m", "b": "h_{2}|altura_2_m|m", "d": r"\rho|densidad_fluido_kg_m3|kg/m^{3}", "u": r"\mu|viscosidad_dinamica_pa_s|Pa\cdot s", "D": "D_{1}|diametro_1_m|m", "E": "D_{2}|diametro_2_m|m",
        "v": "v_{1}|velocidad_1_m_s|m/s", "p": "p_{1}|presion_1_pa|Pa", "Q": "Q|caudal_m3_s|m^{3}/s", "w": "v_{2}|velocidad_2_m_s|m/s", "q": "p_{2}|presion_2_kpa*1000|Pa", "R": "Re|numero_reynolds_1|"}, [
        ("Caudal", "Q", r"\frac{\pi·«D»^{2}}{4}·«v»"), ("Continuidad", "w", r"«v»·\left(\frac{«D»}{«E»}\right)^{2}"), ("Bernoulli", "", r"p_{1} + \frac{1}{2}\rho v_{1}^{2} + \rho g h_{1}\;=\;p_{2} + \frac{1}{2}\rho v_{2}^{2} + \rho g h_{2}"),
        ("", "q", r"«p» + \frac{1}{2}·«d»·\left(«v»^{2} - «w»^{2}\right) + «d»·«g»·\left(«a» - «b»\right)"), ("Número de Reynolds", "R", r"\frac{«d»·«v»·«D»}{«u»}")]),
    Ley("fuerza_hidrostatica_plana", {
        "d": r"\rho|densidad_kg_m3|kg/m^{3}", "g": "g|g_m_s2|m/s^{2}", "b": "b|ancho_m|m", "L": "L|longitud_m|m", "h": "h_{c}|profundidad_centroide_m|m", "t": r"\theta|angulo_inclinacion_grados|°", "A": "A||m^{2}", "F": "F|fuerza_N|N", "y": "y_{c}||m",
        "s": "y_{p}|centro_presion_desde_superficie_m|m", "p": "h_{p}|profundidad_centro_presion_m|m"}, [
        ("Fuerza: la presión en el centro por el área", "A", "«b»·«L»"), ("", "F", "«d»·«g»·«h»·«A»"), ("Centro de presión", "y", r"\frac{«h»}{\sin «t»}"), ("", "s", r"«y» + \frac{«L»^{2}}{12·«y»}"), ("", "p", r"«s»·\sin «t»")]),
    Ley("vasos_comunicantes_estratificados", {
        "d": r"\rho_{1}|densidad_liquido_denso_kg_m3|kg/m^{3}", "l": r"\rho_{2}|densidad_liquido_ligero_kg_m3|kg/m^{3}", "a": "A_{1}|seccion_rama1_m2|m^{2}", "b": "A_{2}|seccion_rama2_m2|m^{2}", "V": "V_{1}|volumen_total_denso_m3|m^{3}",
        "W": "V_{2}|volumen_total_ligero_m3|m^{3}", "h": "h|altura_columna_ligera_m|m", "D": r"\Delta h|diferencia_niveles_m|m", "x": "h_{1}|altura_interfaz_rama1_m|m", "y": "h_{2}|altura_interfaz_rama2_m|m", "g": "g|=g_std|m/s^{2}", "p": "p|presion_manometrica_plano_interfaz_Pa|Pa"}, [
        ("Columna del líquido ligero", "h", r"\frac{«W»}{«b»}"), ("Misma presión a la altura de la interfaz", "", r"\rho_{1}\,g\,\Delta h\;=\;\rho_{2}\,g\,h"), ("", "D", r"\frac{«l»}{«d»}·«h»"), ("", "p", "«l»·«g»·«h»"),
        ("El líquido denso se reparte entre las dos ramas", "y", r"\frac{«V» - «a»·«D»}{«a» + «b»}"), ("", "x", "«y» + «D»")]),
    *(Ley("tension_superficial_presion", {"g": r"\gamma|gamma_N_m|N/m", "r": "r|radio_m|m", "p": r"\Delta p|presion_interior_exceso_Pa|Pa"}, [(t, "p", f)], {"modo": m}) for m, t, f in (
        ("gota", "Ley de Laplace: una superficie esférica", r"\frac{2·«g»}{«r»}"), ("burbuja_jabon", "Ley de Laplace: dos superficies esféricas", r"\frac{4·«g»}{«r»}"), ("chorro_cilindrico", "Ley de Laplace: solo una curvatura", r"\frac{«g»}{«r»}"))),
    *(Ley("perdida_carga_darcy", {
        "D": "D|diametro_m|m", "L": "L|longitud_m|m", "v": "v|velocidad_m_s|m/s", "d": r"\rho|densidad_kg_m3|kg/m^{3}", "u": r"\mu|viscosidad_dinamica_pa_s|Pa\cdot s", "g": "g|g_m_s2|m/s^{2}", "R": "Re|numero_reynolds|", "f": "f|factor_friccion|",
        "h": "h_{f}|perdida_carga_m|m", "p": r"\Delta p|caida_presion_Pa|Pa"}, [
        ("Número de Reynolds", "R", r"\frac{«d»·«v»·«D»}{«u»}"), *extra, ("Darcy-Weisbach", "h", r"«f»·\frac{«L»}{«D»}·\frac{«v»^{2}}{2·«g»}"), ("", "p", "«d»·«g»·«h»")], {"modo": m})
      for m, extra in (("laminar", [("Fricción en régimen laminar", "f", r"\frac{64}{«R»}")]), ("turbulento", []))),
    # -- elasticidad
    Ley("elasticidad_deformacion", {"N": "N|N|N", "L": "L|L_m|m", "A": "A|area_m2|m^{2}", "E": "E|E_Pa|Pa", "s": r"\sigma|tension_Pa|Pa", "e": r"\varepsilon|deformacion_unitaria|", "d": r"\Delta L|alargamiento_m|m", "U": "U|energia_deformacion_J|J"}, [
        ("Tensión", "s", r"\frac{«N»}{«A»}"), ("Ley de Hooke", "e", r"\frac{«s»}{«E»}"), ("", "d", "«e»·«L»"), ("Energía elástica", "U", r"\frac{1}{2}·«N»·«d»")], {"modo": "traccion"}),
    Ley("elasticidad_deformacion", {"T": r"T|torque_N_m|N\cdot m", "L": "L|L_m|m", "G": "G|G_Pa|Pa", "r": "r|radio_m|m", "J": "J||m^{4}", "t": r"\tau_{max}|tension_cortante_max_Pa|Pa", "p": r"\varphi|angulo_giro_rad|rad", "g": r"\gamma_{max}|distorsion_maxima|",
        "U": "U|energia_deformacion_J|J"}, [
        ("Momento polar de la sección", "J", r"\frac{\pi·«r»^{4}}{2}"), ("Tensión en la superficie", "t", r"\frac{«T»·«r»}{«J»}"), ("Ángulo girado", "p", r"\frac{«T»·«L»}{«G»·«J»}"), ("", "g", r"\frac{«t»}{«G»}"), ("Energía elástica", "U", r"\frac{1}{2}·«T»·«p»")], {"modo": "torsion"}),
    Ley("elasticidad_deformacion", {"F": "F|F_N|N", "L": "L|L_m|m", "E": "E|E_Pa|Pa", "I": "I|I_m4|m^{4}", "c": "c|c_m|m", "d": r"\delta|flecha_extremo_m|m", "M": r"M_{max}|momento_maximo_N_m|N\cdot m", "s": r"\sigma_{max}|tension_maxima_Pa|Pa", "U": "U|energia_deformacion_J|J"}, [
        ("Momento en el empotramiento", "M", "«F»·«L»"), ("Tensión en la fibra más alejada", "s", r"\frac{«M»·«c»}{«I»}"), ("Flecha en el extremo", "d", r"\frac{«F»·«L»^{3}}{3·«E»·«I»}"), ("Energía elástica", "U", r"\frac{1}{2}·«F»·«d»")], {"modo": "voladizo"}),
    Ley("elasticidad_poisson_corte", {"E": "E|E_Pa|Pa", "n": r"\nu|coeficiente_poisson|", "s": r"\sigma|tension_axial_Pa|Pa", "t": r"\tau|tension_cortante_Pa|Pa", "G": "G|modulo_corte_G_Pa|Pa", "K": "K|modulo_bulk_K_Pa|Pa", "a": r"\varepsilon_{ax}|deformacion_axial|",
        "l": r"\varepsilon_{lat}|deformacion_lateral|", "g": r"\gamma|distorsion_cortante|"}, [
        ("Módulos de cizalla y de compresión", "G", r"\frac{«E»}{2·\left(1 + «n»\right)}"), ("", "K", r"\frac{«E»}{3·\left(1 - 2·«n»\right)}"), ("Deformaciones", "a", r"\frac{«s»}{«E»}"), ("", "l", "-«n»·«a»"), ("", "g", r"\frac{«t»}{«G»}")]),
    Ley("tensor_tensiones_2d", {
        "x": r"\sigma_{x}|sigma_xx_Pa|Pa", "y": r"\sigma_{y}|sigma_yy_Pa|Pa", "t": r"\tau_{xy}|tau_xy_Pa|Pa", "a": r"\theta|angulo_grados|°", "c": r"\sigma_{m}||Pa", "R": "R||Pa", "p": r"\sigma_{1}|sigma1_Pa|Pa", "q": r"\sigma_{2}|sigma2_Pa|Pa",
        "X": r"\sigma_{x'}|sigma_x_prima_Pa|Pa", "T": r"\tau_{x'y'}|tau_xprima_yprima_Pa|Pa", "v": r"\sigma_{vM}|sigma_von_mises_Pa|Pa", "z": r"\sigma_{z}|sigma_zz_Pa|Pa"}, [
        ("Centro y radio del círculo de Mohr", "c", r"\frac{«x» + «y»}{2}"), ("", "R", r"\sqrt{\left(\frac{«x» - «y»}{2}\right)^{2} + «t»^{2}}"), ("Tensiones principales", "p", "«c» + «R»"), ("", "q", "«c» - «R»"),
        ("Tensiones en el plano girado", "X", r"«c» + \frac{«x» - «y»}{2}·\cos\left(2·«a»\right) + «t»·\sin\left(2·«a»\right)"), ("", "T", r"-\frac{«x» - «y»}{2}·\sin\left(2·«a»\right) + «t»·\cos\left(2·«a»\right)"),
        ("Tensión equivalente de von Mises", "v", r"\sqrt{\frac{\left(«p» - «q»\right)^{2} + \left(«q» - «z»\right)^{2} + \left(«z» - «p»\right)^{2}}{2}}")]),
    # -- electromagnetismo
    Ley("ona_electromagnetica_plana_relacions", {"C": "c|=c|m/s", "E": "E_{0}|E0|V/m", "f": "f|frequencia_Hz|Hz", "B": "B_{0}|B0_T|T", "e": "E_{rms}|E_rms_V_m|V/m", "b": "B_{rms}|B_rms_T|T", "l": r"\lambda|longitud_ona_m|m", "k": "k|k_rad_m|rad/m", "w": r"\omega|omega_rad_s|rad/s"}, [
        ("Campo magnético", "B", r"\frac{«E»}{«C»}"), ("Valores eficaces", "e", r"\frac{«E»}{\sqrt{2}}"), ("", "b", r"\frac{«B»}{\sqrt{2}}"), ("Longitud de onda y pulsación", "l", r"\frac{«C»}{«f»}"), ("", "k", r"\frac{2·\pi}{«l»}"), ("", "w", r"2·\pi·«f»")]),
    Ley("vector_poynting_i_intensitat", {"C": "c|=c|m/s", "o": r"\varepsilon_{0}|=eps0|F/m", "I": "I|I|W/m^{2}", "E": "E_{0}|E0_V_m|V/m", "B": "B_{0}|B0_T|T", "e": "E_{rms}|E_rms_V_m|V/m", "u": "u|densitat_energia_mitjana_J_m3|J/m^{3}"}, [
        ("De la intensidad al campo", "", r"I\;=\;\frac{1}{2}\,c\,\varepsilon_{0}\,E_{0}^{2}"), ("", "E", r"\sqrt{\frac{2·«I»}{«C»·«o»}}"), ("", "e", r"\frac{«E»}{\sqrt{2}}"), ("", "B", r"\frac{«E»}{«C»}"), ("Energía por volumen", "u", r"\frac{«I»}{«C»}")]),
    *(Ley("pressio_radiacio_i_propulsio_fotonica", {"C": "c|=c|m/s", "P": "P|potencia_W|W", "m": "m|massa_kg|kg", "d": "d|distancia_m|m", "F": "F|forca_fotonica_N|N", "a": "a|acceleracio_m_s2|m/s^{2}", "t": "t|temps_arribada_s|s", "v": "v|velocitat_final_mm_s*0.001|m/s"}, [
        (t, "F", f), ("Movimiento acelerado", "a", r"\frac{«F»}{«m»}"), ("", "t", r"\sqrt{\frac{2·«d»}{«a»}}"), ("", "v", "«a»·«t»")], {"superficie": s})
      for s, t, f in (("absorbent", "Cada fotón cede su cantidad de movimiento", r"\frac{«P»}{«C»}"), ("reflectant", "Al rebotar cede el doble", r"\frac{2·«P»}{«C»}"))),
    Ley("antena_dipol_radiacio_i_espectre", {"C": "c|=c|m/s", "r": "r|radi_espira_m|m", "E": "E_{rms}|E_rms|V/m", "f": "f|frequencia_Hz|Hz", "A": "A|area_espira_m2|m^{2}", "B": "B_{rms}|B_rms_T|T", "e": r"\varepsilon_{rms}|fem_rms_V|V"}, [
        ("Área de la espira", "A", r"\pi·«r»^{2}"), ("Campo magnético de la onda", "B", r"\frac{«E»}{«C»}"), ("Ley de Faraday", "e", r"2·\pi·«f»·«B»·«A»")], {"mode": "deteccio_espira"}),
    Ley("antena_dipol_radiacio_i_espectre", {"t": r"\theta|theta_deg|°", "r": "r|distancia_m|m", "M": "I_{1m}|I_max_1m|W/m^{2}", "I": "I|intensitat_W_m2|W/m^{2}", "f": r"\frac{I}{I_{max}}|fraccio_de_maxim|"}, [
        ("El dipolo no radia en su eje", "f", r"\sin^{2} «t»"), ("Cae con el cuadrado de la distancia", "I", r"\frac{«M»}{«r»^{2}}·«f»")], {"mode": "patro_angular_dipol"}),
    Ley("corrent_desplacament_camp_induit_condensador", {"R": "R|R_placa|m", "I": "I|I|A", "r": "r|r|m", "o": r"\varepsilon_{0}|=eps0|F/m", "u": r"\mu_{0}|=mu0|H/m", "e": "I_{d}(r)|Id_encerrada_r_A|A", "B": "B|B_T|T", "d": r"\frac{\mathrm{d}E}{\mathrm{d}t}|dE_dt_V_m_s|V/(m\cdot s)"}, [
        ("El campo entre las placas crece", "d", r"\frac{«I»}{«o»·\pi·«R»^{2}}"), ("Corriente de desplazamiento dentro de r", "e", r"«I»·\frac{«r»^{2}}{«R»^{2}}"), ("Ampère-Maxwell", "", r"\oint \vec{B}\cdot\mathrm{d}\vec{l}\;=\;\mu_{0}\,I_{d}(r)"), ("", "B", r"\frac{«u»·«e»}{2·\pi·«r»}")]),
    Ley("equacions_maxwell_sistema_integral", {"o": r"\varepsilon_{0}|=eps0|F/m", "u": r"\mu_{0}|=mu0|H/m", "c": "c|c_m_s|m/s", "z": r"\eta_{0}|impedancia_buit_eta0_Ohm|\Omega"}, [
        ("Las cuatro ecuaciones", "", r"\oint \vec{E}\cdot\mathrm{d}\vec{A}\;=\;\frac{q}{\varepsilon_{0}}"), ("", "", r"\oint \vec{B}\cdot\mathrm{d}\vec{A}\;=\;0"), ("", "", r"\oint \vec{E}\cdot\mathrm{d}\vec{l}\;=\;-\frac{\mathrm{d}\Phi_{B}}{\mathrm{d}t}"),
        ("", "", r"\oint \vec{B}\cdot\mathrm{d}\vec{l}\;=\;\mu_{0}I + \mu_{0}\varepsilon_{0}\frac{\mathrm{d}\Phi_{E}}{\mathrm{d}t}"), ("", "c", r"\frac{1}{\sqrt{«u»·«o»}}"), ("", "z", r"\sqrt{\frac{«u»}{«o»}}")]),
    Ley("espectre_freq_i_propagacio_medi", {"c": "c|c|m/s", "f": "f|frecuencia|Hz", "e": r"\varepsilon_{r}|epsilon_r|", "m": r"\mu_{r}|mu_r|", "u": r"\mu_{0}|=1.25663706143591729e-6|H/m", "l": r"\lambda_{0}|lambda_0_m|m", "n": "n|indice_refraccion|", "v": "v|velocidad_fase_m_s|m/s",
        "L": r"\lambda|lambda_medio_m|m", "k": "k|k_medio_rad_m|rad/m"}, [
        ("En el vacío", "l", r"\frac{«c»}{«f»}"), ("En el medio", "n", r"\sqrt{«e»·«m»}"), ("", "v", r"\frac{«c»}{«n»}"), ("", "L", r"\frac{«l»}{«n»}"), ("", "k", r"\frac{2·\pi}{«L»}")]),
    Ley("incidencia_normal_dielectric_reflexio_transmissio", {"C": "c|=c|m/s", "n": "n_{1}|n1|", "m": "n_{2}|n2|", "E": "E_{i}|E_inc_pic|V/m", "r": r"\rho|rho_reflexio|", "t": r"\tau|tau_transmissio|", "R": "R|reflectancia_R|", "T": "T|transmitancia_T|",
        "e": "E_{r}|E_ref_pic_V_m|V/m", "f": "E_{t}|E_tra_pic_V_m|V/m", "v": "v_{1}|v1_m_s|m/s", "w": "v_{2}|v2_m_s|m/s"}, [
        ("Coeficientes de Fresnel", "r", r"\frac{«n» - «m»}{«n» + «m»}"), ("", "t", "1 + «r»"), ("Campos", "e", "«r»·«E»"), ("", "f", "«t»·«E»"), ("Reparto de la potencia", "R", "«r»^{2}"), ("", "T", "1 - «R»"), ("Velocidad en cada medio", "v", r"\frac{«C»}{«n»}"), ("", "w", r"\frac{«C»}{«m»}")]),
    Ley("calculadora_medis_estratificats_slabs", {"c": "c|c|m/s", "a": "n_{0}|n0|", "b": "n_{1}|n1|", "d": "n_{2}|n2|", "D": "d|grosor_d_m|m", "E": "E_{i}|E_incidente_V|V", "r": r"\rho_{01}|rho_01|", "t": r"\tau_{01}|tau_01|", "R": "R_{01}|reflectancia_R01|", "q": r"\rho_{12}||",
        "T": "t_{ida}|tiempo_transito_ida_s|s", "x": "E_{r1}|amplitud_eco_r1_V|V", "y": "E_{r2}|amplitud_eco_r2_V|V", "z": "E_{t1}|amplitud_transmision_t1_V|V"}, [
        ("Primera cara", "r", r"\frac{«a» - «b»}{«a» + «b»}"), ("", "t", "1 + «r»"), ("", "R", "«r»^{2}"), ("Segunda cara", "q", r"\frac{«b» - «d»}{«b» + «d»}"), ("Tiempo en cruzar la lámina", "T", r"\frac{«b»·«D»}{«c»}"),
        ("Primeros ecos", "x", "«r»·«E»"), ("", "y", r"«t»·«q»·\left(1 - «r»\right)·«E»"), ("Primer pulso que pasa", "z", r"«t»·\left(1 + «q»\right)·«E»")]),
    Ley("escalfament_termic_pols_electromagnetic", {"c": r"c|calor_especific_J_kg_K|J/(kg\cdot K)", "r": "r|radi_cilindre_m|m", "h": "h|altura_H_m|m", "D": r"\Delta T|delta_T_K|K", "a": r"\eta|fraccio_absorbida|", "d": r"\rho|=1000|kg/m^{3}", "m": "m|massa_aigua_g*0.001|kg",
        "Q": "Q|calor_absorbit_J|J", "U": "U|energia_em_incident_J|J", "F": "F|fluencia_incident_J_m2|J/m^{2}"}, [
        ("Masa de agua", "m", r"«d»·\pi·«r»^{2}·«h»"), ("Calor para calentarla", "Q", "«m»·«c»·«D»"), ("Energía que hay que enviar", "U", r"\frac{«Q»}{«a»}"), ("", "F", r"\frac{«U»}{\pi·«r»^{2}}")]),
    Ley("profundidad_penetracion_em", {"f": "f|frecuencia_Hz|Hz", "s": r"\sigma|conductividad_S_m|S/m", "e": r"\varepsilon_{r}|permitividad_relativa|", "m": r"\mu_{r}|permeabilidad_relativa|", "u": r"\mu_{0}|=mu0|H/m", "o": r"\varepsilon_{0}|=eps0|F/m",
        "t": r"\tan\delta|tangente_perdidas|", "d": r"\delta_{0}|profundidad_aprox_conductor_m|m", "D": r"\delta|profundidad_penetracion_m|m", "a": r"\alpha|constante_atenuacion_1_m|m^{-1}"}, [
        ("¿Conductor o dieléctrico?", "t", r"\frac{«s»}{2·\pi·«f»·«e»·«o»}"), ("Aproximación de buen conductor", "d", r"\frac{1}{\sqrt{\pi·«f»·«m»·«u»·«s»}}"), ("Valor exacto", "D", r"\frac{1}{«a»}")]),
    Ley("campo_cercano_lejano_dipolo", {"l": r"\lambda|lambda_m|m", "r": "r|distancia_m|m", "D": "D|tamano_apertura_m|m", "k": "kr|kr|", "a": r"\frac{1}{kr}|termino_inductivo_relativo|", "b": r"\frac{1}{(kr)^{2}}|termino_capacitivo_relativo|", "F": "R_{F}|frontera_fraunhofer_m|m"}, [
        ("Distancia en longitudes de onda", "k", r"\frac{2·\pi·«r»}{«l»}"), ("Peso de los campos cercanos", "a", r"\frac{1}{«k»}"), ("", "b", r"\frac{1}{«k»^{2}}"), ("Frontera de Fraunhofer", "F", r"\frac{2·«D»^{2}}{«l»}")]),
    Ley("ona_plana_1d_harmonico_medi", {"c": "c|c|m/s", "f": "f|frecuencia|Hz", "n": "n|n|", "H": "H_{0}|amplitud_H0_A_m|A/m", "v": "v|velocidad_fase_m_s|m/s", "l": r"\lambda|longitud_onda_m|m", "k": "k|numero_onda_k_rad_m|rad/m", "z": r"\eta|impedancia_intrinseca_ohm|\Omega",
        "E": "E_{0}|amplitud_E0_V_m|V/m", "S": r"\overline{S}|densidad_potencia_media_W_m2|W/m^{2}"}, [
        ("Velocidad y longitud de onda", "v", r"\frac{«c»}{«n»}"), ("", "l", r"\frac{«v»}{«f»}"), ("", "k", r"\frac{2·\pi}{«l»}"), ("Impedancia del medio", "z", r"\frac{120·\pi}{«n»}"), ("", "E", "«z»·«H»"), ("Potencia media", "S", r"\frac{1}{2}·«E»·«H»")]),
    Ley("calculadora_polsos_electromagnetics", _PULSO, [
        ("Potencias", "P", r"\frac{«U»}{«d»}"), ("", "M", "«U»·«f»"), ("Por unidad de superficie", "F", r"\frac{«U»}{«A»}"), ("", "S", r"\frac{«P»}{«A»}")]),
    Ley("calculadora_emissio_superficial_corrent", {"K": "K_{0}|K0_A_m|A/m", "n": "n|n|", "H": "H|H_pico_A_m|A/m", "z": r"\eta||\Omega", "E": "E|E_pico_V_m|V/m", "S": "S|densidad_potencia_semiespacio_W_m2|W/m^{2}", "T": "S_{total}|densidad_potencia_total_W_m2|W/m^{2}"}, [
        ("La lámina emite a los dos lados", "H", r"\frac{«K»}{2}"), ("", "z", r"\frac{120·\pi}{«n»}"), ("", "E", "«z»·«H»"), ("Potencia", "S", "«E»·«H»"), ("", "T", "2·«S»")]),
    Ley("triangulacio_radar_directe_i_reflexio_terra", {
        "h": "H_{0}|H_torre_m|m", "p": r"\theta_{1}|theta1_deg|°", "q": r"\theta_{2}|theta2_deg|°", "L": "L|L_distancia_horitzontal_m|m", "H": "H|H_avio_m|m", "a": "d_{1}|longitud_raig_directe_m|m", "b": "d_{2}|longitud_raig_reflectit_m|m",
        "C": "c|c_m_s|m/s", "t": r"\Delta t|delta_T_s|s", "e": r"\Delta d|c_Delta_T_m|m", "D": r"\Delta d|diferencia_camins_m|m"}, [
        ("Diferencia de camino medida", "e", "«C»·«t»"), ("Rayo directo y rayo reflejado en el suelo", "a", r"\frac{«H» - «h»}{\sin «p»}"), ("", "b", r"-\frac{«H» + «h»}{\cos «q»}"), ("", "D", "«b» - «a»"), ("Distancia horizontal", "L", r"\frac{«H» - «h»}{\tan «p»}")]),
    Ley("histeresis_magnetica_puntos", {}, (), segun=_ciclo),
    Ley("enlace_optico_modulado", {
        "P": "P_{0}|potencia_fuente_dBm|dBm", "a": "A|atenuacion_fibra_dB|dB", "i": "L|perdida_insercion_dB|dB", "g": "G|ganancia_dB|dB", "O": "P|potencia_salida_dBm|dBm", "W": "P|potencia_salida_mW|mW", "m": "m|profundidad_modulacion|", "R": "R|responsividad_A_W|A/W",
        "I": r"\bar I|corriente_media_A|A", "M": "I_{max}|corriente_pico_A|A", "N": "I_{min}|corriente_valle_A|A"}, [
        ("Balance del enlace, en decibelios", "O", "«P» - «a» - «i» + «g»"), ("", "W", r"10^{\frac{«O»}{10}}"), ("Corriente del detector", "I", r"\frac{«W»·«R»}{1000}"), ("La modulación la hace oscilar", "M", r"«I»·\left(1 + «m»\right)"), ("", "N", r"«I»·\left(1 - «m»\right)")]),
]

__all__ = ["LEYES"]
