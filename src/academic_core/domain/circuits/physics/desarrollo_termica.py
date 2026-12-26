# SPDX-License-Identifier: MIT
"""Fórmulas de calor, gases, ciclos y física estadística (ver ``desarrollo.py``)."""

from __future__ import annotations

from .desarrollo import Ley

_R = r"R|=R|J/(mol\cdot K)"
_KB = "k_{B}|=k_B|J/K"

_GAS = {
    "p": "p|p|Pa", "V": "V|V|m^{3}", "T": "T|T|K", "n": "n|n|mol", "R": _R, "N": "n|moles_n|mol", "P": "p|presion_Pa|Pa", "W": "V|volumen_m3|m^{3}", "Q": "T|temperatura_K|K", "A": r"N_{A}|=N_A|mol^{-1}", "M": "N|numero_moleculas_N|",
}

_PROC = {
    "p": "p_{1}|p1|Pa", "V": "V_{1}|V1|m^{3}", "W": "V_{2}|V2|m^{3}", "n": "n|n|mol", "R": _R, "f": "f|grados_libertad|", "m": "m|indice_politropico|", "q": "p_{2}|p2|Pa", "T": "T_{1}|T1_K|K", "P": "p_{2}|p2_Pa|Pa",
    "U": "T_{2}|T2_K|K", "g": r"\gamma||", "C": r"C_{V}||J/(mol\cdot K)", "w": "W_{gas}|trabajo_realizado_por_gas_J|J", "Q": "Q|calor_Q_J|J", "E": r"\Delta U|variacion_energia_interna_Delta_U_J|J", "S": r"\Delta S|variacion_entropia_gas_Delta_S_J_K|J/K",
}
_T1 = ("Estado inicial", "T", r"\frac{«p»·«V»}{«n»·«R»}")
_CV = ("", "C", r"\frac{«f»}{2}·«R»")
_DU = ("Energía interna", "E", r"«n»·«C»·\left(«U» - «T»\right)")
_DS = ("Entropía", "S", r"«n»·«C»·\ln\left(\frac{«U»}{«T»}\right) + «n»·«R»·\ln\left(\frac{«W»}{«V»}\right)")

_PRO = {
    "isotermo": [_T1, _CV, ("A temperatura constante", "P", r"«p»·\frac{«V»}{«W»}"), ("Trabajo del gas", "", r"W_{gas}\;=\;\int_{V_{1}}^{V_{2}} p\,\mathrm{d}V"), ("", "w", r"«n»·«R»·«T»·\ln\left(\frac{«W»}{«V»}\right)"),
                 ("Primer principio, con ΔU = 0", "Q", "«E» + «w»"), ("Entropía", "S", r"«n»·«R»·\ln\left(\frac{«W»}{«V»}\right)")],
    "isobaro": [_T1, _CV, ("A presión constante", "U", r"«T»·\frac{«W»}{«V»}"), ("Trabajo del gas", "w", r"«p»·\left(«W» - «V»\right)"), _DU, ("Primer principio", "Q", "«E» + «w»"), _DS],
    "isocoro": [_T1, _CV, ("A volumen constante", "U", r"«T»·\frac{«q»}{«p»}"), _DU, ("Primer principio, sin trabajo", "Q", "«E»"), ("Entropía", "S", r"«n»·«C»·\ln\left(\frac{«U»}{«T»}\right)")],
    "adiabatico": [_T1, _CV, ("Sin intercambio de calor", "", r"p\,V^{\gamma}\;=\;\mathrm{cte}"), ("", "g", r"1 + \frac{2}{«f»}"), ("", "P", r"«p»·\left(\frac{«V»}{«W»}\right)^{«g»}"), ("", "U", r"«T»·\left(\frac{«V»}{«W»}\right)^{«g» - 1}"),
                   _DU, ("Primer principio, con Q = 0", "w", "-«E»")],
    "politropico": [_T1, _CV, ("Ley del proceso", "", r"p\,V^{m}\;=\;\mathrm{cte}"), ("", "P", r"«p»·\left(\frac{«V»}{«W»}\right)^{«m»}"), ("", "U", r"\frac{«P»·«W»}{«n»·«R»}"), ("Trabajo del gas", "w", r"\frac{«p»·«V» - «P»·«W»}{«m» - 1}"),
                    _DU, ("Primer principio", "Q", "«E» + «w»"), _DS],
}

_NTU = {
    "a": "m_{c}|m_caliente_kg_s|kg/s", "b": r"c_{p,c}|cp_caliente_J_kgK|J/(kg\cdot K)", "c": "m_{f}|m_frio_kg_s|kg/s", "d": r"c_{p,f}|cp_frio_J_kgK|J/(kg\cdot K)", "H": "C_{c}||W/K", "K": "C_{f}||W/K", "U": "UA|UA_WK|W/K",
    "r": "C_{r}|relacion_capacidades_Cr|", "N": "NTU|NTU|", "e": r"\varepsilon|efectividad|", "T": "T_{c}|T_caliente_in_K|K", "t": "T_{f}|T_frio_in_K|K", "Q": "Q|Q_W|W", "S": "T_{c}'|T_caliente_out_K|K", "s": "T_{f}'|T_frio_out_K|K",
}


def _intercambiador(efectividad: str):
    def con(d):
        caliente, frio = d["m_caliente_kg_s"] * d["cp_caliente_J_kgK"], d["m_frio_kg_s"] * d["cp_frio_J_kgK"]
        poco, mucho = ("«H»", "«K»") if caliente <= frio else ("«K»", "«H»")
        return _NTU, [
            ("Capacidades de los dos fluidos", "H", "«a»·«b»"), ("", "K", "«c»·«d»"), ("", "r", rf"\frac{{{poco}}}{{{mucho}}}"), ("Número de unidades de transferencia", "N", rf"\frac{{«U»}}{{{poco}}}"),
            ("Efectividad", "e", efectividad), ("Calor intercambiado", "Q", rf"«e»·{poco}·\left(«T» - «t»\right)"), ("Temperaturas de salida", "S", r"«T» - \frac{«Q»}{«H»}"), ("", "s", r"«t» + \frac{«Q»}{«K»}"),
        ]
    return con


_CARNOT = {
    "H": "T_{H}|T_H|K", "C": "T_{C}|T_C|K", "n": "n|n|mol", "r": r"\frac{V_{2}}{V_{1}}|razon_expansion|", "R": _R, "e": r"\eta|rendimiento_carnot|", "Q": "Q_{H}|calor_absorbido_QH_J|J", "q": "Q_{C}|calor_cedido_QC_J|J",
    "W": "W|trabajo_util_J|J", "a": "COP_{frio}|COP_refrigerador|", "b": "COP_{calor}|COP_bomba_calor|",
}

LEYES: list[Ley] = [
    Ley("radiacion_stefan_boltzmann", {}, (), segun=lambda d: ({
        "H": "T_{H}|temperatura_caliente_K|K", "C": "T_{C}|temperatura_fria_K|K", "h": "t_{H}|T_H|", "c": "t_{C}|T_C|", "r": "r|r|m", "l": "l|l|m", "e": r"\varepsilon|emisividad|", "s": r"\sigma|=sigma_sb|W/(m^{2}\cdot K^{4})",
        "A": "A|area_superficie_A|m^{2}", "E": "P_{emi}|potencia_emitida_W|W", "B": "P_{abs}|potencia_absorbida_W|W", "N": "P|potencia_neta_radiada_W|W"}, [
        *([] if d.get("en_kelvin") else [("En kelvin", "H", "«h» + 273.15"), ("", "C", "«c» + 273.15")]),
        ("Superficie", "A", r"2·\pi·«r»·«l» + 2·\pi·«r»^{2}"), ("Ley de Stefan-Boltzmann", "E", "«e»·«s»·«A»·«H»^{4}"), ("", "B", "«e»·«s»·«A»·«C»^{4}"), ("Potencia neta", "N", "«E» - «B»")])),
    Ley("equilibrio_termico_contacto", {}, (), segun=lambda d: ({
        "a": "C_{A}|C_A|J/K", "b": "C_{B}|C_B|J/K", "m": "m_{A}|masa_A_kg|kg", "c": r"c_{A}|calor_especifico_A_J_kgK|J/(kg\cdot K)", "M": "m_{B}|masa_B_kg|kg", "k": r"c_{B}|calor_especifico_B_J_kgK|J/(kg\cdot K)",
        "A": "C_{A}||J/K", "B": "C_{B}||J/K", "T": f"T_{{A}}|T_A{'' if d.get('en_kelvin') else '+273.15'}|K", "S": f"T_{{B}}|T_B{'' if d.get('en_kelvin') else '+273.15'}|K", "f": "T_{f}|temperatura_equilibrio_K|K",
        "Q": r"Q_{A}|calores_transferidos_J.A|J", "q": r"Q_{B}|calores_transferidos_J.B|J", "s": r"\Delta S|variacion_entropia_universo|J/K"}, [
        *([("Capacidad calorífica de cada cuerpo", "A", "«m»·«c»"), ("", "B", "«M»·«k»")] if "masa_A_kg" in d else []),
        ("El calor que cede uno lo toma el otro", "", r"C_{A}\left(T_{f} - T_{A}\right) + C_{B}\left(T_{f} - T_{B}\right)\;=\;0"),
        *(lambda A, B: [("", "f", rf"\frac{{{A}·«T» + {B}·«S»}}{{{A} + {B}}}"), ("Calor de cada uno", "Q", rf"{A}·\left(«f» - «T»\right)"), ("", "q", rf"{B}·\left(«f» - «S»\right)"),
                         ("Entropía del conjunto", "s", rf"{A}·\ln\left(\frac{{«f»}}{{«T»}}\right) + {B}·\ln\left(\frac{{«f»}}{{«S»}}\right)")])(*(("«A»", "«B»") if "masa_A_kg" in d else ("«a»", "«b»")))])),
    Ley("conduccion_termica_fourier", {
        "S": "S|S|m^{2}", "D": r"\Delta T|delta_T|K", "e": "e|espesor|m", "k": r"k|conductividad|W/(m\cdot K)", "R": "R|resistencia_termica_total|K/W", "I": "P|corriente_termica_I_W|W", "q": "q|flujo_por_unidad_area|W/m^{2}"}, [
        ("Resistencia térmica", "R", r"\frac{«e»}{«k»·«S»}"), ("Ley de Fourier", "I", r"\frac{«D»}{«R»}"), ("Por unidad de superficie", "q", r"\frac{«I»}{«S»}")]),
    Ley("conduccion_cilindrica_transitorio", {
        "d": r"\rho|densidad_fluido|kg/m^{3}", "c": r"c|calor_especifico_fluido|J/(kg\cdot K)", "a": "R_{1}|R1|m", "b": "R_{2}|R2|m", "L": "L|L|m", "k": r"k|conductividad|W/(m\cdot K)", "T": "T_{0}|T_inicial|", "E": "T_{ext}|T_exterior|",
        "R": "R|resistencia_termica|K/W", "m": "m|masa_fluido_kg|kg", "C": "C|capacidad_calorifica_fluido|J/K", "t": r"\tau|constante_tiempo_tau_s|s", "I": "P_{0}|corriente_termica_inicial_W|W"}, [
        ("Resistencia de la pared cilíndrica", "R", r"\frac{\ln\left(\frac{«b»}{«a»}\right)}{2·\pi·«k»·«L»}"), ("Capacidad del fluido", "m", r"«d»·\pi·«a»^{2}·«L»"), ("", "C", "«m»·«c»"),
        ("Constante de tiempo", "t", "«R»·«C»"), ("Potencia al empezar", "I", r"\frac{\left|«E» - «T»\right|}{«R»}")]),
    Ley("ley_desplazamiento_wien", {"b": r"b|=2.897771955e-3|m\cdot K", "T": "T|T|K", "l": r"\lambda_{max}|lambda_max|m", "L": r"\lambda_{max}|lambda_max_metros|m", "K": "T|temperatura_K|K", "f": "f|frecuencia_pico_Hz|Hz", "c": r"b'|=5.878925757e10|Hz/K"}, [
        ("Ley de Wien", "L", r"\frac{«b»}{«T»}"), ("", "K", r"\frac{«b»}{«l»}"), ("El máximo en frecuencia no está en c/λ_max: tiene su propia constante", "f", "«c»·«T»"), ("", "f", "«c»·«K»")]),
    Ley("conveccion_termica", {"h": r"h|h|W/(m^{2}\cdot K)", "S": "S|S|m^{2}", "H": "T_{H}|T_H|", "C": "T_{0}|T_0|", "D": r"\Delta T|salto_termico|K", "P": "P|potencia_convectiva_W|W", "R": "R|resistencia_convectiva|K/W"}, [
        ("Salto de temperatura", "D", "«H» - «C»"), ("Ley de Newton del enfriamiento", "P", "«h»·«S»·«D»"), ("Resistencia térmica", "R", r"\frac{1}{«h»·«S»}")]),
    Ley("gas_ideal_estado", _GAS, [
        ("Ecuación de estado", "", r"p\,V\;=\;n\,R\,T"), ("", "N", r"\frac{«p»·«V»}{«R»·«T»}"), ("", "P", r"\frac{«n»·«R»·«T»}{«V»}"), ("", "W", r"\frac{«n»·«R»·«T»}{«p»}"), ("", "Q", r"\frac{«p»·«V»}{«n»·«R»}"), ("Número de moléculas", "M", "«N»·«A»")]),
    Ley("equiparticion_energia_gas", {
        "f": "f|grados_libertad_f|", "n": "n|n|mol", "T": "T|T|K", "R": _R, "k": _KB, "v": r"C_{V}|cv_molar|J/(mol\cdot K)", "p": r"C_{p}|cp_molar|J/(mol\cdot K)", "g": r"\gamma|coeficiente_adiabatico_gamma|",
        "U": "U|energia_interna_U_J|J", "e": r"\overline{\varepsilon}|energia_media_por_particula_J|J"}, [
        ("Media de kT/2 por grado de libertad", "e", r"\frac{«f»}{2}·«k»·«T»"), ("Calores específicos", "v", r"\frac{«f»}{2}·«R»"), ("", "p", "«v» + «R»"), ("", "g", r"\frac{«p»}{«v»}"), ("Energía interna", "U", "«n»·«v»·«T»")]),
    *(Ley("proceso_termodinamico", _PROC, lineas, {"proceso": p}) for p, lineas in _PRO.items()),
    Ley("ciclo_carnot", _CARNOT, [
        ("Rendimiento", "e", r"1 - \frac{«C»}{«H»}"), ("Calor en las dos isotermas", "Q", r"«n»·«R»·«H»·\ln\left(«r»\right)"), ("", "q", r"-«n»·«R»·«C»·\ln\left(«r»\right)"), ("Trabajo neto", "W", "«Q» + «q»"),
        ("Al revés: frigorífico y bomba de calor", "a", r"\frac{«C»}{«H» - «C»}"), ("", "b", r"\frac{«H»}{«H» - «C»}")], {"en_kelvin": True}),
    Ley("calculadora_termodinamica_processos_cicles_general", {
        "H": "T_{H}|temperatura_alta_TH_K|K", "C": "T_{C}|temperatura_baja_TC_K|K", "V": "V_{1}|volumen_V1_m3|m^{3}", "W": "V_{2}|volumen_V2_m3|m^{3}", "n": "n|moles_n|mol", "R": _R,
        "e": r"\eta|rendimiento_termico|", "Q": "Q_{H}|calor_absorbido_Qin_J|J", "q": "Q_{C}|calor_cedido_Qout_J|J", "w": "W|trabajo_neto_W_J|J"}, [
        ("Calor en las dos isotermas", "Q", r"«n»·«R»·«H»·\ln\left(\frac{«W»}{«V»}\right)"), ("", "q", r"«n»·«R»·«C»·\ln\left(\frac{«W»}{«V»}\right)"), ("Trabajo neto", "w", "«Q» - «q»"), ("Rendimiento", "e", r"1 - \frac{«C»}{«H»}")], {"tipo": "ciclo_carnot"}),
    Ley("calculadora_termodinamica_processos_cicles_general", {
        "p": "p_{1}|presion_P1_Pa|Pa", "V": "V_{1}|volumen_V1_m3|m^{3}", "W": "V_{2}|volumen_V2_m3|m^{3}", "m": "m|exponente_politropico_m|", "n": "n|moles_n|mol", "R": _R, "P": "p_{2}|P2_Pa|Pa", "T": "T_{1}|T1_K|K", "U": "T_{2}|T2_K|K",
        "w": "W|trabajo_W_J|J", "E": r"\Delta U|variacion_energia_interna_J|J", "Q": "Q|calor_transferido_Q_J|J"}, [
        ("Ley del proceso", "", r"p\,V^{m}\;=\;\mathrm{cte}"), ("", "P", r"«p»·\left(\frac{«V»}{«W»}\right)^{«m»}"), ("Temperaturas", "T", r"\frac{«p»·«V»}{«n»·«R»}"), ("", "U", r"\frac{«P»·«W»}{«n»·«R»}"),
        ("Trabajo del gas", "w", r"\frac{«p»·«V» - «P»·«W»}{«m» - 1}"), ("Primer principio", "Q", "«E» + «w»")], {"tipo": "proceso_politropico"}),
    Ley("ciclo_otto", {
        "p": "p_{a}|Pa|Pa", "V": "V_{a}|Va|m^{3}", "T": "T_{a}|Ta|K", "r": "r|r|", "c": "T_{c}|Tc|K", "f": "f|grados_libertad|", "R": _R, "g": r"\gamma||", "n": "n|moles_n|mol", "b": "T_{b}|estados.b.T_K|K", "d": "T_{d}|estados.d.T_K|K",
        "v": r"C_{V}||J/(mol\cdot K)", "Q": "Q_{in}|calor_absorbido_Q_in_J|J", "q": "Q_{out}|calor_cedido_Q_out_J|J", "W": "W|trabajo_util_neto_J|J", "e": r"\eta|rendimiento_otto|"}, [
        ("El gas", "n", r"\frac{«p»·«V»}{«R»·«T»}"), ("", "g", r"1 + \frac{2}{«f»}"), ("", "v", r"\frac{«f»}{2}·«R»"), ("Compresión y expansión adiabáticas", "b", "«T»·«r»^{«g» - 1}"), ("", "d", r"\frac{«c»}{«r»^{«g» - 1}}"),
        ("Calor a volumen constante", "Q", r"«n»·«v»·\left(«c» - «b»\right)"), ("", "q", r"«n»·«v»·\left(«d» - «T»\right)"), ("Trabajo y rendimiento", "W", "«Q» - «q»"), ("", "e", r"1 - \frac{1}{«r»^{«g» - 1}}")]),
    Ley("oscilaciones_piston_gas", {
        "g": "g|g|m/s^{2}", "h": "h|h|m", "A": "A|A|m^{2}", "m": "m|m|kg", "k": r"\gamma|gamma|", "p": "p|presion_equilibrio_Pa|Pa", "w": r"\omega_{iso}|frecuencia_angular_isoterma_rad_s|rad/s", "T": "T_{iso}|periodo_isotermo_s|s",
        "W": r"\omega_{ad}|frecuencia_angular_adiabatica_rad_s|rad/s", "S": "T_{ad}|periodo_adiabatico_s|s"}, [
        ("Presión en equilibrio", "p", r"\frac{«m»·«g»}{«A»}"), ("El gas hace de muelle", "", r"m\,\ddot{x}\;=\;-\frac{p\,A}{h}\,x"), ("", "w", r"\sqrt{\frac{«p»·«A»}{«m»·«h»}}"), ("", "T", r"\frac{2·\pi}{«w»}"),
        ("Sin intercambio de calor", "W", r"\sqrt{«k»}·«w»"), ("", "S", r"\frac{2·\pi}{«W»}")]),
    Ley("variacion_entropia_gas_ideal", {
        "n": "n|n|mol", "T": "T_{1}|T1|K", "V": "V_{1}|V1|m^{3}", "U": "T_{2}|T2|K", "W": "V_{2}|V2|m^{3}", "f": "f|grados_libertad|", "R": _R, "v": r"C_{V}|Cv_molar|J/(mol\cdot K)", "S": r"\Delta S|delta_S_J_K|J/K"}, [
        ("Calor específico", "v", r"\frac{«f»}{2}·«R»"), ("Es función de estado", "", r"\mathrm{d}S\;=\;n\,C_{V}\,\frac{\mathrm{d}T}{T} + n\,R\,\frac{\mathrm{d}V}{V}"), ("", "S", r"«n»·«v»·\ln\left(\frac{«U»}{«T»}\right) + «n»·«R»·\ln\left(\frac{«W»}{«V»}\right)")]),
    Ley("entropia_boltzmann", {"n": "n|n|mol", "V": "V_{1}|V1|m^{3}", "W": "V_{2}|V2|m^{3}", "R": _R, "S": r"\Delta S|delta_S_J_K|J/K"}, [
        ("Cada molécula tiene más sitio", "", r"\Delta S\;=\;k_{B}\,\ln\left(\frac{V_{2}}{V_{1}}\right)^{N}"), ("", "S", r"«n»·«R»·\ln\left(\frac{«W»}{«V»}\right)")], {"modo": "expansion_volumen"}),
    Ley("entropia_boltzmann", {"k": _KB, "O": r"\Omega|Omega|", "S": "S|entropia_S_J_K|J/K"}, [("Entropía de Boltzmann", "S", r"«k»·\ln\left(«O»\right)")], {"modo": "microestados"}),
    Ley("entropia_boltzmann", {"k": _KB, "l": r"\ln\Omega|ln_Omega|", "S": "S|entropia_S_J_K|J/K"}, [
        ("Formas de repartir las partículas", "", r"\Omega\;=\;\frac{N!}{n_{1}!\,\left(N - n_{1}\right)!}"), ("Entropía de Boltzmann", "S", "«k»·«l»")], {"modo": "particion_dos_estados"}),
    Ley("distribucion_maxwell_boltzmann_velocidades", {
        "T": "T|T|K", "M": "M|M_mol|kg/mol", "v": "v|v|m/s", "R": _R, "p": "v_{p}|rapidez_mas_probable_v_p_m_s|m/s", "m": r"\overline{v}|rapidez_media_v_m_s|m/s", "r": "v_{rms}|rapidez_rms_m_s|m/s", "E": r"\overline{E}|energia_cinetica_molar_J_mol|J/mol",
        "f": "f(v)|densidad_probabilidad_f_v|s/m"}, [
        ("Rapidez más probable", "p", r"\sqrt{\frac{2·«R»·«T»}{«M»}}"), ("Rapidez media", "m", r"\sqrt{\frac{8·«R»·«T»}{\pi·«M»}}"), ("Rapidez cuadrática media", "r", r"\sqrt{\frac{3·«R»·«T»}{«M»}}"), ("Energía cinética de un mol", "E", r"\frac{3}{2}·«R»·«T»"),
        ("Densidad de probabilidad", "f", r"\frac{4}{\sqrt{\pi}}·\frac{«v»^{2}}{«p»^{3}}·\exp\left(-\frac{«v»^{2}}{«p»^{2}}\right)")], {"en_kelvin": True}),
    Ley("distribucion_maxwell_boltzmann_energias", {
        "k": _KB, "T": "T|T|K", "q": "e|=e|C", "t": "k_{B}T|k_B_T_J|J", "e": "k_{B}T|k_B_T_eV|eV", "U": "U_{0}|barrera_U0_eV|eV", "x": "x|razon_adimensional_x|", "p": "E_{p}|energia_mas_probable_eV|eV", "m": r"\overline{E}|energia_media_eV|eV", "a": "P|probabilidad_asintotica|"}, [
        ("Energía térmica", "t", "«k»·«T»"), ("", "e", r"\frac{«t»}{«q»}"), ("Energía más probable y media", "p", r"\frac{«e»}{2}"), ("", "m", r"\frac{3}{2}·«e»"), ("Altura de la barrera en kT", "x", r"\frac{«U»}{«e»}")]),
    Ley("atmosfera_barometrica_distribucion", {}, (), segun=lambda d: ({
        "M": "M|M_mol|kg/mol", "g": "g|g|m/s^{2}", "z": "z|z|m", "r": r"\rho_{0}|rho_0|kg/m^{3}", "t": "t|T|", "T": "T|temperatura_K|K", "K": "T|T|K", "R": _R, "H": "H|altura_escala_H_m|m", "d": r"\rho(z)|densidad_altura_rho_z|kg/m^{3}"}, [
        *([] if d.get("en_kelvin") else [("En kelvin", "T", "«t» + 273.15")]), ("Altura de escala", "H", rf"\frac{{«R»·«{'K' if d.get('en_kelvin') else 'T'}»}}{{«M»·«g»}}"), ("Fórmula barométrica", "d", r"«r»·\exp\left(-\frac{«z»}{«H»}\right)")])),
    Ley("niveles_poblacion_boltzmann", {
        "a": "g_{1}|g1|", "b": "g_{2}|g2|", "E": r"\Delta E|delta_E_J|J", "e": r"\Delta E|delta_E_eV|eV", "q": r"e|=e|C", "T": "T|T|K", "k": _KB, "N": "N_{1}|N1|", "x": "x|factor_adimensional_x|", "r": r"\frac{N_{2}}{N_{1}}|razon_poblaciones_N2_N1|", "M": "N_{2}|poblacion_superior_N2|"}, [
        ("Salto de energía", "E", "«e»·«q»"), ("", "x", r"\frac{«E»}{«k»·«T»}"), ("Reparto de Boltzmann", "r", r"\frac{«b»}{«a»}·\exp\left(-«x»\right)"), ("", "M", "«N»·«r»")], {"en_kelvin": True}),
    Ley("exergia_flujo_gas_ideal", {
        "T": "T|T_K|K", "p": "p|p_Pa|Pa", "U": "T_{0}|T0_K|K", "q": "p_{0}|p0_Pa|Pa", "c": r"c_{p}|cp_J_kgK|J/(kg\cdot K)", "R": r"R|R_J_kgK|J/(kg\cdot K)", "m": "m|m_kg|kg", "h": r"\Delta h|variacion_entalpia_especifica_J_kg|J/kg",
        "s": r"\Delta s|variacion_entropia_especifica_J_kgK|J/(kg\cdot K)", "x": "ex|exergia_especifica_J_kg|J/kg", "X": "Ex|exergia_total_J|J"}, [
        ("Entalpía respecto al ambiente", "h", r"«c»·\left(«T» - «U»\right)"), ("Entropía respecto al ambiente", "s", r"«c»·\ln\left(\frac{«T»}{«U»}\right) - «R»·\ln\left(\frac{«p»}{«q»}\right)"), ("Exergía", "x", "«h» - «U»·«s»"), ("", "X", "«m»·«x»")]),
    Ley("destruccion_exergia_proceso", {"T": "T_{0}|T0_K|K", "S": "S_{gen}|generacion_entropia_JK|J/K", "I": "Ex_{in}|exergia_entrada_J|J", "O": "Ex_{out}|exergia_salida_J|J", "W": "W|trabajo_util_J|J", "D": "Ex_{d}|destruccion_exergia_J|J", "B": "Ex_{d}|destruccion_por_balance_J|J"}, [
        ("Teorema de Gouy-Stodola", "D", "«T»·«S»"), ("Comprobar con el balance", "B", "«I» - «O» - «W»")]),
    Ley("ciclos_termicos_avanzados", {
        "a": "T_{1}|T1_K|K", "r": "r|relacion_compresion|", "k": "r_{c}|relacion_corte|", "g": r"\gamma|gamma|", "R": r"R|R_J_kgK|J/(kg\cdot K)", "v": r"c_{v}||J/(kg\cdot K)", "b": "T_{2}|T2_K|K", "c": "T_{3}|T3_K|K", "d": "T_{4}|T4_K|K",
        "Q": "q_{in}|q_in_J_kg|J/kg", "q": "q_{out}|q_out_J_kg|J/kg", "W": "w|trabajo_neto_J_kg|J/kg", "e": r"\eta|rendimiento|"}, [
        ("Compresión adiabática", "b", "«a»·«r»^{«g» - 1}"), ("Combustión a presión constante", "c", "«b»·«k»"), ("Expansión adiabática", "d", "«a»·«k»^{«g»}"), ("Calor", "v", r"\frac{«R»}{«g» - 1}"), ("", "Q", r"«g»·«v»·\left(«c» - «b»\right)"),
        ("", "q", r"«v»·\left(«d» - «a»\right)"), ("Trabajo y rendimiento", "W", "«Q» - «q»"), ("", "e", r"\frac{«W»}{«Q»}")], {"modo": "diesel"}),
    Ley("ciclos_termicos_avanzados", {
        "a": "T_{1}|T1_K|K", "r": "r_{p}|relacion_presiones|", "g": r"\gamma|gamma|", "p": r"c_{p}|cp_J_kgK|J/(kg\cdot K)", "b": "T_{2}|T2_K|K", "c": "T_{3}|T3_K|K", "d": "T_{4}|T4_K|K", "x": "x||",
        "Q": "q_{in}|q_in_J_kg|J/kg", "q": "q_{out}|q_out_J_kg|J/kg", "W": "w|trabajo_neto_J_kg|J/kg", "e": r"\eta|rendimiento|"}, [
        ("Compresor y turbina adiabáticos", "x", r"\frac{«g» - 1}{«g»}"), ("", "b", "«a»·«r»^{«x»}"), ("", "d", r"\frac{«c»}{«r»^{«x»}}"), ("Calor a presión constante", "Q", r"«p»·\left(«c» - «b»\right)"), ("", "q", r"«p»·\left(«d» - «a»\right)"),
        ("Trabajo y rendimiento", "W", "«Q» - «q»"), ("", "e", r"\frac{«W»}{«Q»}")], {"modo": "brayton"}),
    Ley("ciclos_termicos_avanzados", {"H": "T_{H}|T_caliente_K|K", "C": "T_{C}|T_fria_K|K", "Q": "Q_{H}|Q_caliente_J|J", "e": r"\eta|rendimiento|", "W": "W|trabajo_neto_J_kg|J", "q": "Q_{C}|q_out_J_kg|J"}, [
        ("Con regenerador ideal rinde como Carnot", "e", r"1 - \frac{«C»}{«H»}"), ("", "W", "«e»·«Q»"), ("", "q", "«Q» - «W»")], {"modo": "stirling"}),
    Ley("ciclos_termicos_avanzados", {
        "a": "h_{1}|h1_turbina_entrada_J_kg|J/kg", "b": "h_{2}|h2_turbina_salida_J_kg|J/kg", "c": "h_{3}|h3_bomba_entrada_J_kg|J/kg", "d": "h_{4}|h4_bomba_salida_J_kg|J/kg", "t": "w_{t}|trabajo_turbina_J_kg|J/kg", "p": "w_{b}|trabajo_bomba_J_kg|J/kg",
        "Q": "q_{in}|q_in_J_kg|J/kg", "W": "w|trabajo_neto_J_kg|J/kg", "e": r"\eta|rendimiento|"}, [
        ("Turbina y bomba", "t", "«a» - «b»"), ("", "p", "«d» - «c»"), ("Caldera", "Q", "«a» - «d»"), ("Trabajo y rendimiento", "W", "«t» - «p»"), ("", "e", r"\frac{«W»}{«Q»}")], {"modo": "rankine"}),
    Ley("intercambiador_calor_ntu", {}, (), {"tipo_flujo": "contracorriente"}, _intercambiador(r"\frac{1 - \exp\left(-«N»·\left(1 - «r»\right)\right)}{1 - «r»·\exp\left(-«N»·\left(1 - «r»\right)\right)}")),
    Ley("intercambiador_calor_ntu", {}, (), {"tipo_flujo": "paralelo"}, _intercambiador(r"\frac{1 - \exp\left(-«N»·\left(1 + «r»\right)\right)}{1 + «r»}")),
    Ley("aleta_e_intercambiador_cruzado", {}, (), {"modo": "ntu_cruzado"}, _intercambiador(r"1 - \exp\left(\frac{«N»^{0.22}}{«r»}·\left(\exp\left(-«r»·«N»^{0.78}\right) - 1\right)\right)")),
    Ley("aleta_e_intercambiador_cruzado", {
        "k": r"k|k_W_mK|W/(m\cdot K)", "P": "P|perimetro_m|m", "A": "A|area_transversal_m2|m^{2}", "L": "L|longitud_m|m", "h": r"h|h_W_m2K|W/(m^{2}\cdot K)", "B": "T_{b}|T_base_K|K", "F": r"T_{\infty}|T_fluido_K|K", "m": "m|parametro_m_1_m|m^{-1}",
        "l": "L_{c}||m", "Q": "Q|Q_aleta_W|W", "X": "Q_{max}|Q_max_con_longitud_corregida_W|W", "e": r"\eta|eficiencia_aleta|"}, [
        ("Parámetro de la aleta", "m", r"\sqrt{\frac{«h»·«P»}{«k»·«A»}}"), ("", "l", r"«L» + \frac{«A»}{«P»}"), ("Calor evacuado", "Q", r"\sqrt{«h»·«P»·«k»·«A»}·\left(«B» - «F»\right)·\tanh\left(«m»·«l»\right)"),
        ("Si toda estuviera a la temperatura de la base", "X", r"«h»·«P»·«l»·\left(«B» - «F»\right)"), ("", "e", r"\frac{«Q»}{«X»}")], {"modo": "aleta"}),
    Ley("balance_volumen_control", {
        "m": r"\dot{m}|mdot_in_kg_s|kg/s", "h": "h_{1}|h_in_J_kg|J/kg", "k": "e_{c1}|ke_in_J_kg|J/kg", "p": "e_{p1}|pe_in_J_kg|J/kg", "K": "e_{c2}|ke_out_J_kg|J/kg", "P": "e_{p2}|pe_out_J_kg|J/kg", "Q": r"\dot{Q}|Q_dot_W|W", "W": r"\dot{W}|W_dot_W|W", "H": "h_{2}|h_out_J_kg|J/kg"}, [
        ("Régimen permanente", "", r"\dot{Q} - \dot{W}\;=\;\dot{m}\left[\left(h_{2} + e_{c2} + e_{p2}\right) - \left(h_{1} + e_{c1} + e_{p1}\right)\right]"), ("", "H", r"«h» + «k» + «p» + \frac{«Q» - «W»}{«m»} - «K» - «P»")]),
    Ley("numeros_adimensionales", {
        "s": r"k_{s}|k_solido_W_mK|W/(m\cdot K)", "f": r"k_{f}|k_fluido_W_mK|W/(m\cdot K)", "L": "L|L_m|m", "h": r"h|h_W_m2K|W/(m^{2}\cdot K)", "d": r"\rho|densidad_kg_m3|kg/m^{3}", "c": r"c_{p}|cp_J_kgK|J/(kg\cdot K)", "u": r"\mu|viscosidad_dinamica_pa_s|Pa\cdot s",
        "v": "v|velocidad_m_s|m/s", "t": "t|tiempo_s|s", "b": r"\beta|beta_K|K^{-1}", "D": r"\Delta T|delta_T_K|K", "g": "g|g_m_s2|m/s^{2}", "a": r"\alpha|difusividad_termica_m2_s|m^{2}/s", "n": r"\nu|viscosidad_cinematica_m2_s|m^{2}/s",
        "B": "Bi|Biot|", "F": "Fo|Fourier|", "N": "Nu|Nusselt|", "P": "Pr|Prandtl|", "R": "Re|Reynolds|", "G": "Gr|Grashof|", "E": "Pe|Peclet|"}, [
        ("Propiedades del fluido", "a", r"\frac{«f»}{«d»·«c»}"), ("", "n", r"\frac{«u»}{«d»}"), ("Flujo forzado", "R", r"\frac{«v»·«L»}{«n»}"), ("", "P", r"\frac{«n»}{«a»}"), ("", "E", "«R»·«P»"), ("", "N", r"\frac{«h»·«L»}{«f»}"),
        ("Convección natural", "G", r"\frac{«g»·«b»·«D»·«L»^{3}}{«n»^{2}}"), ("Dentro del sólido", "B", r"\frac{«h»·«L»}{«s»}"), ("", "F", r"\frac{«a»·«t»}{«L»^{2}}")]),
    Ley("cambio_fase_energia", {
        "m": "m|m_kg|kg", "c": r"c_{1}|cp_liquido_J_kgK|J/(kg\cdot K)", "a": "T_{1}|T_inicial_K|K", "f": "T_{f}|T_fusion_K|K", "L": "L|calor_latente_J_kg|J/kg", "C": r"c_{2}|cp_vapor_J_kgK|J/(kg\cdot K)", "b": "T_{2}|T_final_K|K",
        "Q": "Q_{1}|Q_sensible_liquido_J|J", "q": "Q_{L}||J", "R": "Q_{2}|Q_sensible_vapor_J|J", "T": "Q|Q_total_J|J"}, [
        ("Calentar hasta el cambio de fase", "Q", r"«m»·«c»·\left(«f» - «a»\right)"), ("Cambiar de fase", "q", "«m»·«L»"), ("Seguir calentando", "R", r"«m»·«C»·\left(«b» - «f»\right)"), ("Total", "T", "«Q» + «q» + «R»")]),
    Ley("rankine_sobrecalentado", {
        "h": "h_{3}|entalpia_entrada_turbina_kJ_kg|kJ/kg", "i": "h_{4}|entalpia_salida_turbina_kJ_kg|kJ/kg", "t": "w_{t}|trabajo_turbina_kJ_kg|kJ/kg", "b": "w_{b}|trabajo_bomba_kJ_kg|kJ/kg", "w": "w|trabajo_neto_kJ_kg|kJ/kg", "q": "q|calor_suministrado_kJ_kg|kJ/kg",
        "j": "h_{1}||kJ/kg", "n": r"\eta|rendimiento|"}, [
        ("Entalpías de las tablas del vapor; la turbina no cambia la entropía", "", r"s_{4}\;=\;s_{3}\;=\;s_{f} + x\,s_{fg},\quad h_{4}\;=\;h_{f} + x\,h_{fg}"), ("", "t", "«h» - «i»"), ("Trabajo que queda tras mover la bomba", "w", "«t» - «b»"),
        ("Agua que vuelve a la caldera", "j", "«h» - «q» - «b»"), ("", "q", r"«h» - \left(«j» + «b»\right)"), ("Rendimiento", "n", r"\frac{«w»}{«q»}"), ("", "n", r"1 - \frac{«i» - «j»}{«q»}")]),
]

__all__ = ["LEYES"]
