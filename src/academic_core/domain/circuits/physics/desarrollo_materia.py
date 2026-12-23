# SPDX-License-Identifier: MIT
"""Fórmulas de relatividad, física cuántica, núcleo, semiconductores y materiales (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .datos_nucleares import exceso_masa_keV
from .desarrollo import Ley

_C, _H, _HB, _E, _K, _ME = "c|=c|m/s", r"h|=h|J\cdot s", r"\hbar|=hbar|J\cdot s", "e|=e|C", "k_{B}|=k_B|J/K", "m_{e}|=m_e|kg"
_NUC = "calculadora_fisica_nuclear_i_particules"


def _reaccion(d: Mapping):
    a, b = len(d.get("masas_reactivos_u") or []), len(d.get("masas_productos_u") or [])
    s = {"I": r"\sum m_{r}|suma_masas_reactivos_u|u", "F": r"\sum m_{p}|suma_masas_productos_u|u", "D": r"\Delta m|defecto_masa_reaccion_u|u", "U": r"u\,c^{2}|=u_mev|MeV", "Q": "Q|energia_liberada_Q_MeV|MeV"}
    s |= {f"r{i}": f"m_{{r{i + 1}}}|masas_reactivos_u.{i}|u" for i in range(a)} | {f"p{i}": f"m_{{p{i + 1}}}|masas_productos_u.{i}|u" for i in range(b)}
    return s, [("Masas antes y después", "I", " + ".join(f"«r{i}»" for i in range(a))), ("", "F", " + ".join(f"«p{i}»" for i in range(b))), ("Masa que falta", "D", "«I» - «F»"), ("Energía que se libera", "Q", "«D»·«U»")]


def _radiactivo(d: Mapping):
    s = {"T": "T_{1/2}|periodo_semidesintegracion_s|s", "t": "t|t_tiempo_s|s", "N": "N_{0}|N0_nucleos_iniciales|", "l": r"\lambda|constante_radiactiva_lambda_s1|s^{-1}", "u": r"\tau|vida_media_tau_s|s", "n": "N|nucleos_restantes_N|", "A": "A_{0}|actividad_inicial_A0_Bq|Bq", "a": "A|actividad_actual_A_t_Bq|Bq"}
    return s, [("Constante de desintegración", "l", r"\frac{\ln\left(2\right)}{«T»}"), ("", "u", r"\frac{1}{«l»}"), ("Núcleos que quedan", "n", r"«N»·\exp\left(-«l»·«t»\right)"), ("Actividad", "A", "«l»·«N»"), ("", "a", "«l»·«n»")]


_BANDAS = {"g": "E_{g}|Eg_eV|eV", "f": r"\Phi_{m}|trabajo_metal_eV|eV", "x": r"\chi|afinidad_electronica_eV|eV", "p": r"\xi|posicion_fermi_desde_banda_eV|eV", "n": r"\phi_{Bn}|barrera_n_eV|eV", "q": r"\phi_{Bp}|barrera_p_eV|eV", "V": "V_{bi}|tension_incorporada_Vbi_eV|eV"}

_ROT = {
    "f": r"\nu|frecuencia_vibracion_Hz|Hz", "B": "B|constante_rotacional_Hz|Hz", "h": _H, "c": _C, "e": _E, "v": "v|v_inicial|", "J": "J|J_inicial|", "K": "J'|J_final|", "E": r"\Delta E|delta_E_J|J", "V": r"\Delta E|delta_E_eV|eV", "l": r"\lambda|lambda_m|m",
}

def _portadores(datos):
    """Primero el portador que abunda, como lo hace el motor."""
    hay, uno, otro = ("«D» - «A»", "n", "p") if datos["Nd_m3"] >= datos["Na_m3"] else ("«A» - «D»", "p", "n")
    return {"i": "n_{i}|ni_m3|m^{-3}", "n": "n|n_m3|m^{-3}", "p": "p|p_m3|m^{-3}", "D": "N_{d}|Nd_m3|m^{-3}", "A": "N_{a}|Na_m3|m^{-3}", "C": "N_{c}|Nc_m3|m^{-3}", "V": "N_{v}|Nv_m3|m^{-3}", "G": "E_{g}|Eg_eV|eV", "T": "T|T_K|K", "k": _K, "e": _E,
            "t": "k_{B}T||eV", "f": "E_{F} - E_{i}|EF_menos_Ei_eV|eV"}, [
        ("Portadores sin dopar", "t", r"\frac{«k»·«T»}{«e»}"), ("", "i", r"\sqrt{«C»·«V»}·\exp\left(-\frac{«G»}{2·«t»}\right)"), ("Neutralidad y acción de masas", "", r"n + N_{a}\;=\;p + N_{d},\quad n\,p\;=\;n_{i}^{2}"),
        ("", uno, rf"\frac{{{hay}}}{{2}} + \sqrt{{\left(\frac{{{hay}}}{{2}}\right)^{{2}} + «i»^{{2}}}}"), ("", otro, rf"\frac{{«i»^{{2}}}}{{«{uno}»}}"), ("Nivel de Fermi", "f", r"«t»·\ln\left(\frac{«n»}{«i»}\right)")]


def _valor_q(d):
    """Q con los excesos de masa de la tabla AME2020."""
    grupos = (("i", d["iniciales"]), ("f", d["finales"]))
    if sum(len(g) for _x, g in grupos) > 6:
        return {}, []
    s, partes, quien, k = {"Q": "Q|Q_MeV|MeV", "J": "Q|Q_J|J", "e": r"e|=e|C"}, {}, [], 0
    try:
        for letra, nucleos in grupos:
            for i, (a, z) in enumerate(nucleos):
                k += 1
                quien.append(rf"\Delta_{{{k}}} = \Delta({int(a)},{int(z)})")
                s[f"{letra}{i}"] = rf"\Delta_{{{k}}}|={exceso_masa_keV(int(a), int(z)) / 1000!r}|MeV"
                partes.setdefault(letra, []).append(f"«{letra}{i}»")
    except ValueError:
        return {}, []
    return s, [
        ("Energía que se libera: la masa que falta", "", r"Q\;=\;\left(\sum m_{antes} - \sum m_{después}\right)c^{2}"),
        ("Con los excesos de masa Δ(A, Z) de la tabla AME2020", "", r",\quad ".join(quien)), ("", "Q", " + ".join(partes["i"]) + "".join(f" - {x}" for x in partes["f"])), ("", "J", "«Q»·10^{6}·«e»"),
    ]


LEYES: list[Ley] = [
    # -- relatividad
    Ley("calculadora_fisica_relativista_especial", {
        "b": r"\beta|beta|", "m": "m_{0}|masa_en_reposo_kg|kg", "t": r"\tau|tiempo_propio_s|s", "L": "L_{0}|longitud_propia_m|m", "c": _C, "g": r"\gamma|factor_lorentz_gamma|", "v": "v|velocidad_m_s|m/s", "T": "t|tiempo_dilatado_s|s", "l": "L|longitud_contraida_m|m",
        "p": r"p|momento_lineal_relativista_kg_m_s|kg\cdot m/s", "r": "E_{0}|energia_en_reposo_J|J", "E": "E|energia_total_J|J", "k": "E_{c}|energia_cinetica_relativista_J|J"}, [
        ("Factor de Lorentz", "g", r"\frac{1}{\sqrt{1 - «b»^{2}}}"), ("", "v", "«b»·«c»"), ("El tiempo se alarga y la longitud se acorta", "T", "«g»·«t»"), ("", "l", r"\frac{«L»}{«g»}"), ("Cantidad de movimiento", "p", "«g»·«m»·«v»"),
        ("Energía", "r", "«m»·«c»^{2}"), ("", "E", "«g»·«r»"), ("", "k", "«E» - «r»")]),
    Ley("umbral_produccion_relativista", {
        "a": "m_{1}|masa_proyectil_kg|kg", "b": "m_{2}|masa_blanco_kg|kg", "M": "M|masa_total_productos_kg|kg", "c": _C, "E": "E_{u}|E_umbral_total_J|J", "K": "E_{c,u}|E_umbral_cinetica_J|J", "p": r"p_{u}|momento_en_umbral_kg_m_s|kg\cdot m/s"}, [
        ("Los productos quedan juntos en reposo en el centro de masas", "", r"s\;=\;\left(M\,c^{2}\right)^{2}"), ("", "E", r"\frac{«M»^{2} - «a»^{2} - «b»^{2}}{2·«b»}·«c»^{2}"), ("Energía cinética mínima", "K", "«E» - «a»·«c»^{2}"),
        ("Cantidad de movimiento", "p", r"\frac{\sqrt{«E»^{2} - \left(«a»·«c»^{2}\right)^{2}}}{«c»}")]),
    # -- cuántica
    Ley("calculadora_radiacio_cos_negre_planck", {
        "T": "T|temperatura_k|K", "e": r"\varepsilon|emisividad|", "A": "A|area_m2|m^{2}", "l": r"\lambda|lambda_eval_m|m", "h": _H, "c": _C, "k": _K, "b": r"b|=2.897771955e-3|m\cdot K", "s": r"\sigma|=sigma_sb|W/(m^{2}\cdot K^{4})", "L": r"\lambda_{max}|lambda_max_m|m",
        "M": "M|intensidad_total_w_m2|W/m^{2}", "P": "P|potencia_total_w|W", "x": "x||", "u": r"u_{\lambda}|u_planck_j_m4|J/m^{4}", "f": r"\nu_{pico}|frecuencia_pico_hz|Hz", "w": r"b'|=5.878925757e10|Hz/K"}, [
        ("Ley de Wien", "L", r"\frac{«b»}{«T»}"), ("El máximo en frecuencia tiene su propia constante", "f", "«w»·«T»"), ("Ley de Stefan-Boltzmann", "M", "«e»·«s»·«T»^{4}"), ("", "P", "«M»·«A»"), ("Ley de Planck", "x", r"\frac{«h»·«c»}{«l»·«k»·«T»}"),
        ("", "u", r"\frac{8·\pi·«h»·«c»}{«l»^{5}}·\frac{1}{\exp\left(«x»\right) - 1}")]),
    Ley("calculadora_efecte_fotoelectric_compton", {
        "l": r"\lambda|lambda_incidente_m|m", "W": "W|trabajo_extraccion_ev|eV", "t": r"\theta|angulo_compton_deg|°", "h": _H, "c": _C, "e": _E, "m": _ME, "E": "E|e_fot_ev|eV", "f": r"\nu_{0}|frecuencia_umbral_hz|Hz", "L": r"\lambda_{0}|lambda_umbral_nm*1e-9|m",
        "K": "E_{c,max}|k_max_ev|eV", "V": "V_{0}|potencial_frenado_v|V", "v": "v|velocidad_electron_m_s|m/s", "d": r"\Delta\lambda|delta_lambda_compton_pm*1e-12|m", "q": r"\lambda_{C}|=lambda_c_e|m"}, [
        ("Energía de cada fotón", "E", r"\frac{«h»·«c»}{«l»·«e»}"), ("Umbral", "f", r"\frac{«W»·«e»}{«h»}"), ("", "L", r"\frac{«c»}{«f»}"), ("Ecuación de Einstein", "K", "«E» - «W»"), ("", "V", "«K»"), ("Efecto Compton", "d", r"«q»·\left(1 - \cos «t»\right)")]),
    Ley("calculadora_schrodinger_pou_i_tunel", {
        "m": "m|masa_particula_kg|kg", "a": "a|ancho_pozo_nm*1e-9|m", "n": "n|nivel_n|", "V": "V_{0}|v0_barrera_ev|eV", "E": "E|e_particula_ev|eV", "L": "L|ancho_barrera_nm*1e-9|m", "h": _H, "b": _HB, "e": _E, "N": "E_{n}|energia_nivel_ev|eV",
        "k": r"\kappa|kappa_atenuacion_m_inv|m^{-1}", "T": "T|coeficiente_transmision_tunel|", "R": "R|coeficiente_reflexion|"}, [
        ("Niveles del pozo", "", r"\psi(0)\;=\;\psi(a)\;=\;0\;\Rightarrow\;k_{n}\,a\;=\;n\,\pi"), ("", "N", r"\frac{«n»^{2}·«h»^{2}}{8·«m»·«a»^{2}·«e»}"), ("Atenuación dentro de la barrera", "k", r"\frac{\sqrt{2·«m»·\left(«V» - «E»\right)·«e»}}{«b»}"),
        ("Probabilidad de atravesarla", "T", r"\frac{1}{1 + \frac{«V»^{2}·\sinh^{2}\left(«k»·«L»\right)}{4·«E»·\left(«V» - «E»\right)}}"), ("", "R", "1 - «T»")]),
    Ley("oscilador_cuantico_armonico", {
        "m": "m|masa_kg|kg", "f": r"\nu|frecuencia_Hz|Hz", "n": "n|n|", "h": _H, "b": _HB, "S": r"h\nu|separacion_entre_niveles_J|J", "Z": "E_{0}|energia_punto_cero_J|J", "E": "E_{n}|energia_nivel_J|J", "x": r"\Delta x|incertidumbre_posicion_m|m", "p": r"\Delta p|incertidumbre_momento_kg_m_s|kg\cdot m/s",
        "P": r"\Delta x\,\Delta p|producto_incertidumbre_J_s|J\cdot s"}, [
        ("Niveles igualmente separados", "S", "«h»·«f»"), ("", "E", r"\left(«n» + \frac{1}{2}\right)·«S»"), ("", "Z", r"\frac{«S»}{2}"), ("Principio de incertidumbre", "x", r"\sqrt{\frac{\left(2·«n» + 1\right)·«b»}{4·\pi·«m»·«f»}}"), ("", "p", r"\sqrt{\pi·\left(2·«n» + 1\right)·«b»·«m»·«f»}"), ("", "P", "«x»·«p»")]),
    Ley("operadores_escalera_armonico", {"n": "n|n|", "a": r"\left|\hat{a}\right|n|coeficiente_bajar|", "s": "c_{+}|coeficiente_subir|", "b": "c_{-}|coeficiente_bajar|"}, [
        ("Efecto de los operadores", "", r"\hat{a}\,\psi_{n}\;=\;\sqrt{n}\,\psi_{n-1},\quad \hat{a}^{\dagger}\,\psi_{n}\;=\;\sqrt{n+1}\,\psi_{n+1}"), ("", "b", r"\sqrt{«n»}"), ("", "s", r"\sqrt{«n» + 1}")]),
    Ley("operadores_momento_angular", {"l": "l|l|", "m": "m|m|", "b": _HB, "L": r"L^{2}|L2_valor_propio|J^{2}\cdot s^{2}", "z": r"L_{z}|Lz_valor_propio|J\cdot s", "p": r"c_{+}|coeficiente_Lmas|J\cdot s", "q": r"c_{-}|coeficiente_Lmenos|J\cdot s"}, [
        ("Valores propios", "L", r"«l»·\left(«l» + 1\right)·«b»^{2}"), ("", "z", "«m»·«b»"), ("Subir y bajar m", "p", r"«b»·\sqrt{«l»·\left(«l» + 1\right) - «m»·\left(«m» + 1\right)}"), ("", "q", r"«b»·\sqrt{«l»·\left(«l» + 1\right) - «m»·\left(«m» - 1\right)}")]),
    Ley("rotor_rigido_energetico", {"I": r"I|momento_inercia_kg_m2|kg\cdot m^{2}", "l": "l|l|", "b": _HB, "E": "E_{l}|energia_J|J", "g": "g|degeneracion|", "d": r"\Delta E|espaciado_al_anterior_J|J"}, [
        ("Energía del nivel", "E", r"\frac{«b»^{2}·«l»·\left(«l» + 1\right)}{2·«I»}"), ("Estados con la misma energía", "g", "2·«l» + 1"), ("Separación con el anterior", "d", r"\frac{«b»^{2}·«l»}{«I»}")]),
    Ley("particula_caja_3d", {
        "m": "m|masa_kg|kg", "a": "L_{x}|longitud_x_m|m", "b": "L_{y}|longitud_y_m|m", "c": "L_{z}|longitud_z_m|m", "x": "n_{x}|nx|", "y": "n_{y}|ny|", "z": "n_{z}|nz|", "h": _H, "e": _E, "E": "E|energia_J|J", "V": "E|energia_eV|eV"}, [
        ("Energía del estado", "E", r"\frac{«h»^{2}}{8·«m»}·\left(\frac{«x»^{2}}{«a»^{2}} + \frac{«y»^{2}}{«b»^{2}} + \frac{«z»^{2}}{«c»^{2}}\right)"), ("", "V", r"\frac{«E»}{«e»}")]),
    *(Ley("degeneracion_sistema_cuantico", {"n": f"{s}|{ruta}|", "g": "g|degeneracion|"}, [("Estados con la misma energía", "g", f)], {"sistema": t}) for t, s, ruta, f in (
        ("hidrogenoide", "n", "n_principal", "«n»^{2}"), ("hidrogenoide_con_espin", "n", "n_principal", "2·«n»^{2}"), ("oscilador_3d_isotropo", "N", "orden_total_N", r"\frac{\left(«n» + 1\right)·\left(«n» + 2\right)}{2}"), ("rotor_rigido", "l", "l", "2·«n» + 1"))),
    Ley("esperanzas_hidrogenoides", {
        "Z": "Z|Z|", "n": "n|n|", "l": "l|l|", "a": "a_{0}|radio_bohr_a0_m|m", "r": r"\left(r\right)_{med}|r_medio_m|m", "u": r"\left(\frac{1}{r}\right)_{med}|uno_sobre_r_medio_1_m|m^{-1}", "w": r"\left(\frac{1}{r^{2}}\right)_{med}|uno_sobre_r2_medio_1_m2|m^{-2}"}, [
        ("Distancia media al núcleo", "r", r"\frac{«a»}{2·«Z»}·\left(3·«n»^{2} - «l»·\left(«l» + 1\right)\right)"), ("Medias de las inversas", "u", r"\frac{«Z»}{«n»^{2}·«a»}"), ("", "w", r"\frac{«Z»^{2}}{«n»^{3}·\left(«l» + \frac{1}{2}\right)·«a»^{2}}")]),
    Ley("oscilador_3d_isotropo", {
        "m": "m|masa_kg|kg", "w": r"\omega|frecuencia_angular_rad_s|rad/s", "r": "n_{r}|nr|", "l": "l|l|", "b": _HB, "N": "N|numero_total_N|", "E": "E|energia_J|J", "B": "b|longitud_oscilador_b_m|m", "R": r"\left(r^{2}\right)_{med}|r2_medio_m2|m^{2}"}, [
        ("Orden del nivel", "N", "2·«r» + «l»"), ("Energía", "E", r"\left(«N» + \frac{3}{2}\right)·«b»·«w»"), ("Tamaño", "B", r"\sqrt{\frac{«b»}{«m»·«w»}}"), ("", "R", r"\left(«N» + \frac{3}{2}\right)·«B»^{2}")]),
    Ley("acoplamiento_momento_angular", {"a": "j_{1}|j1|", "b": "j_{2}|j2|", "m": "J_{min}|J_minimo|", "M": "J_{max}|J_maximo|", "n": "n|numero_valores_J|", "d": "d|dimension_total_producto|"}, [
        ("Valores que puede tomar J", "m", r"\left|«a» - «b»\right|"), ("", "M", "«a» + «b»"), ("", "n", "«M» - «m» + 1"), ("Número total de estados", "d", r"\left(2·«a» + 1\right)·\left(2·«b» + 1\right)")]),
    Ley("sistema_dos_estados_cuantico", {
        "a": "H_{11}|h11_J|J", "b": "H_{22}|h22_J|J", "c": "H_{12}|h12_J|J", "m": r"\overline{E}||J", "R": "R||J", "p": "E_{-}|energia_nivel_menos_J|J", "q": "E_{+}|energia_nivel_mas_J|J", "h": _HB, "w": r"\Omega|frecuencia_rabi_rad_s|rad/s"}, [
        ("Valores propios de la matriz", "", r"\left(H_{11} - E\right)\left(H_{22} - E\right) - H_{12}^{2}\;=\;0"), ("", "m", r"\frac{«a» + «b»}{2}"), ("", "R", r"\sqrt{\left(\frac{«a» - «b»}{2}\right)^{2} + «c»^{2}}"), ("", "p", "«m» - «R»"), ("", "q", "«m» + «R»"),
        ("Frecuencia con la que oscila", "w", r"\frac{«q» - «p»}{«h»}")]),
    Ley("niveles_atomicos_hidrogenoides", {"Z": "Z|Z|", "n": "n_{1}|n1|", "m": "n_{2}|n2|", "R": "E_{R}|=13.605693122994|eV", "a": "E_{1}|E_n1_eV|eV", "b": "E_{2}|E_n2_eV|eV", "D": r"\Delta E|delta_E_eV|eV", "h": _H, "c": _C, "e": _E, "l": r"\lambda|lambda_transicion_m|m", "f": r"\nu|frecuencia_Hz|Hz"}, [
        ("Niveles", "a", r"-\frac{«R»·«Z»^{2}}{«n»^{2}}"), ("", "b", r"-\frac{«R»·«Z»^{2}}{«m»^{2}}"), ("Fotón de la transición", "D", r"\left|«b» - «a»\right|"), ("", "f", r"\frac{«D»·«e»}{«h»}"), ("", "l", r"\frac{«c»}{«f»}")]),
    *(Ley("niveles_moleculares_rotovibracionales", _ROT, [
        ("La molécula sube un nivel de vibración y cambia de rotación", "", r"E(v,J)\;=\;h\nu\left(v + \frac{1}{2}\right) + h\,B\,J\left(J + 1\right)"), ("", "K", f"«J» {s} 1"),
        ("Energía del fotón", "E", r"«h»·«f» + «h»·«B»·\left(«K»·\left(«K» + 1\right) - «J»·\left(«J» + 1\right)\right)"), ("", "V", r"\frac{«E»}{«e»}"), ("", "l", r"\frac{«h»·«c»}{«E»}")], {"rama": r}) for r, s in (("R", "+"), ("P", "-"))),
    # -- núcleo
    Ley(_NUC, {
        "Z": "Z|Z_protones|", "A": "A|A_nucleones|", "M": "M|masa_nucleo_u|u", "N": "N|N_neutrones|", "p": "m_{p}|=1.007276466621|u", "n": "m_{n}|=1.00866491595|u", "S": "M_{sep}|masa_nucleones_separados_u|u", "D": r"\Delta m|defecto_masa_u|u",
        "U": r"u\,c^{2}|=u_mev|MeV", "E": "E_{b}|energia_enlace_total_MeV|MeV", "e": r"\frac{E_{b}}{A}|energia_enlace_por_nucleon_MeV|MeV"}, [
        ("Protones y neutrones por separado", "N", "«A» - «Z»"), ("", "S", "«Z»·«p» + «N»·«n»"), ("Masa que falta", "D", "«S» - «M»"), ("Energía de enlace", "E", "«D»·«U»"), ("", "e", r"\frac{«E»}{«A»}")], {"modo": "defecto_masa"}),
    Ley(_NUC, {
        "n": "n_{1}|n1|", "m": "n_{2}|n2|", "a": "a_{0}|=5.29177210903e-11|m", "r": "r_{1}|radio_orbita_n1_m|m", "s": "r_{2}|radio_orbita_n2_m|m", "A": "E_{1}|energia_nivel_n1_eV|eV", "B": "E_{2}|energia_nivel_n2_eV|eV", "D": r"\Delta E|delta_energia_eV|eV", "h": _H, "c": _C, "e": _E,
        "R": "E_{R}|=13.6056931|eV", "f": r"\nu|frecuencia_foton_hz|Hz", "l": r"\lambda|longitud_onda_foton_m|m"}, [
        ("Órbitas de Bohr", "r", "«n»^{2}·«a»"), ("", "s", "«m»^{2}·«a»"), ("Niveles", "A", r"-\frac{«R»}{«n»^{2}}"), ("", "B", r"-\frac{«R»}{«m»^{2}}"), ("Fotón de la transición", "D", r"\left|«B» - «A»\right|"), ("", "f", r"\frac{«D»·«e»}{«h»}"), ("", "l", r"\frac{«c»}{«f»}")], {"modo": "bohr"}),
    Ley(_NUC, {}, (), {"modo": "reaccion_nuclear"}, _reaccion),
    Ley(_NUC, {}, (), {"modo": "radiactividad"}, _radiactivo),
    Ley("energia_enlace_desde_ame", {"A": "A|A|", "Z": "Z|Z|", "N": "N|N|", "E": "E_{b}|energia_enlace_MeV|MeV", "e": r"\frac{E_{b}}{A}|energia_enlace_por_nucleon_MeV|MeV"}, [
        ("Neutrones", "N", "«A» - «Z»"), ("Con las masas de la tabla AME", "", r"E_{b}\;=\;\left(Z\,m_{H} + N\,m_{n} - M\right)c^{2}"), ("Por nucleón", "e", r"\frac{«E»}{«A»}")]),
    Ley("secciones_eficaces_reaccion", {
        "s": r"\sigma|seccion_eficaz_m2|m^{2}", "n": "n|numero_densidad_m3|m^{-3}", "x": "x|grosor_blanco_m|m", "l": r"\Lambda|camino_libre_medio_m|m", "P": "P|probabilidad_reaccion|"}, [
        ("Recorrido libre medio", "l", r"\frac{1}{«n»·«s»}"), ("Probabilidad de reaccionar", "P", r"1 - \exp\left(-\frac{«x»}{«l»}\right)")]),
    # -- semiconductores
    Ley("calculadora_semiconductors_fermi_i_dopatge", {
        "C": "N_{c}|nc_efectivo_m3|m^{-3}", "V": "N_{v}|nv_efectivo_m3|m^{-3}", "u": r"\mu_{n}|mu_n_movilidad|m^{2}/(V\cdot s)", "w": r"\mu_{p}|mu_p_movilidad|m^{2}/(V\cdot s)", "T": "T|temperatura_k|K", "G": "E_{g}|bandgap_ev|eV", "D": "N_{d}|nd_donantes_m3|m^{-3}",
        "A": "N_{a}|na_aceptores_m3|m^{-3}", "k": _K, "e": _E, "t": "k_{B}T||eV", "i": "n_{i}|concentracion_intrinseca_m3|m^{-3}", "n": "n|concentracion_electrones_m3|m^{-3}", "p": "p|concentracion_huecos_m3|m^{-3}", "F": "E_{F} - E_{i}|delta_ef_respecto_ei_ev|eV", "s": r"\sigma|conductividad_s_m|S/m", "r": r"\rho|resistividad_ohm_m|\Omega\cdot m"}, [
        ("Portadores sin dopar", "t", r"\frac{«k»·«T»}{«e»}"), ("", "i", r"\sqrt{«C»·«V»}·\exp\left(-\frac{«G»}{2·«t»}\right)"), ("Neutralidad y acción de masas", "", r"n + N_{a}\;=\;p + N_{d},\quad n\,p\;=\;n_{i}^{2}"),
        ("", "n", r"\frac{«D» - «A»}{2} + \sqrt{\left(\frac{«D» - «A»}{2}\right)^{2} + «i»^{2}}"), ("", "p", r"\frac{«i»^{2}}{«n»}"), ("Nivel de Fermi", "F", r"«t»·\ln\left(\frac{«n»}{«i»}\right)"), ("Conductividad", "s", r"«e»·\left(«n»·«u» + «p»·«w»\right)"), ("", "r", r"\frac{1}{«s»}")]),
    Ley("semiconductor_canonico", {}, (), segun=_portadores),
    Ley("transporte_semiconductor_canonico", {
        "n": "n|n_m3|m^{-3}", "p": "p|p_m3|m^{-3}", "u": r"\mu_{n}|movilidad_e_m2_Vs|m^{2}/(V\cdot s)", "w": r"\mu_{p}|movilidad_h_m2_Vs|m^{2}/(V\cdot s)", "e": _E, "E": "E|campo_e_V_m|V/m", "I": "I|corriente_A|A", "B": "B|B_T|T", "d": "d|espesor_m|m", "s": r"\sigma|conductividad_S_m|S/m",
        "r": r"\rho|resistividad_ohm_m|\Omega\cdot m", "v": "v_{d}|velocidad_deriva_electrones_m_s|m/s", "H": "R_{H}|coeficiente_hall_m3_C|m^{3}/C", "V": "V_{H}|voltaje_hall_V|V"}, [
        ("Conductividad", "s", r"«e»·\left(«n»·«u» + «p»·«w»\right)"), ("", "r", r"\frac{1}{«s»}"), ("Velocidad de arrastre", "v", "-«u»·«E»"), ("Efecto Hall", "H", r"\frac{«p»·«w»^{2} - «n»·«u»^{2}}{«e»·\left(«p»·«w» + «n»·«u»\right)^{2}}"), ("", "V", r"\frac{«H»·«I»·«B»}{«d»}")]),
    Ley("union_pn_canonica", {
        "D": "N_{d}|Nd_m3|m^{-3}", "A": "N_{a}|Na_m3|m^{-3}", "i": "n_{i}|ni_m3|m^{-3}", "T": "T|T_K|K", "k": _K, "e": _E, "U": "V_{R}|V_aplicada_V|V", "V": "V_{bi}|Vbi_V|V", "W": "W|anchura_W_m|m", "n": "x_{n}|xn_m|m", "p": "x_{p}|xp_m|m", "E": "E_{max}|Emax_V_m|V/m"}, [
        ("Potencial de contacto", "V", r"\frac{«k»·«T»}{«e»}·\ln\left(\frac{«D»·«A»}{«i»^{2}}\right)"), ("Reparto de la zona vacía", "", r"N_{d}\,x_{n}\;=\;N_{a}\,x_{p}"), ("", "n", r"«W»·\frac{«A»}{«A» + «D»}"), ("", "p", r"«W»·\frac{«D»}{«A» + «D»}"),
        ("Campo máximo", "E", r"\frac{2·\left(«V» + «U»\right)}{«W»}")]),
    Ley("heterounion_bandas", {"a": r"\chi_{1}|afinidad1_eV|eV", "b": r"\chi_{2}|afinidad2_eV|eV", "g": "E_{g1}|Eg1_eV|eV", "h": "E_{g2}|Eg2_eV|eV", "c": r"\Delta E_{c}|dEc_eV|eV", "v": r"\Delta E_{v}|dEv2_menos_Ev1_eV|eV"}, [
        ("Regla de Anderson", "c", "«a» - «b»"), ("", "v", "«a» + «g» - «b» - «h»")]),
    Ley("recombinacion_srh", {"i": "n_{i}|ni_m3|m^{-3}", "n": "n|n_m3|m^{-3}", "p": "p|p_m3|m^{-3}", "a": r"\tau_{n}|tau_n_s|s", "b": r"\tau_{p}|tau_p_s|s", "U": r"U|recombinacion_neta_m3_s|m^{-3}\cdot s^{-1}"}, [
        ("Shockley-Read-Hall con la trampa en el centro", "U", r"\frac{«n»·«p» - «i»^{2}}{«b»·\left(«n» + «i»\right) + «a»·\left(«p» + «i»\right)}")]),
    *(Ley("contacto_metal_semiconductor", _BANDAS, [("Alturas de barrera", "n", "«f» - «x»"), ("", "q", "«g» - «n»"), ("Potencial de contacto", "V", f"«{b}» - «p»")], {"tipo": t}) for t, b in (("n", "n"), ("p", "q"))),
    Ley("banda_parabolica_dos", {
        "r": r"\frac{m_{ef}}{m_{e}}|masa_efectiva_rel|", "M": _ME, "m": "m_{ef}||kg", "k": "k|k_m1|m^{-1}", "x": "E'|E_evaluacion_eV|eV", "q": "k'||m^{-1}", "b": _HB, "e": _E, "E": "E|energia_en_k_eV|eV", "v": "v_{g}|velocidad_grupo_m_s|m/s", "g": r"g(E')|dos_en_E_por_J_m3|J^{-1}\cdot m^{-3}"}, [
        ("Masa efectiva", "m", "«r»·«M»"), ("Energía del electrón", "E", r"\frac{«b»^{2}·«k»^{2}}{2·«m»·«e»}"), ("Velocidad de grupo", "v", r"\frac{«b»·«k»}{«m»}"), ("Estados por unidad de energía", "q", r"\frac{\sqrt{2·«m»·«x»·«e»}}{«b»}"), ("", "g", r"\frac{«m»·«q»}{\pi^{2}·«b»^{2}}")]),
    Ley("masas_efectivas_dos", {"N": "N_{c}|Nc_m3|m^{-3}", "T": "T|T_K|K", "h": _H, "k": _K, "M": _ME, "m": "m_{ef}|masa_dos_kg|kg", "r": r"\frac{m_{ef}}{m_{e}}|masa_dos_relativa_me|"}, [
        ("Despejar la masa de la densidad efectiva", "", r"N_{c}\;=\;2\left(\frac{2\pi\,m_{ef}k_{B}T}{h^{2}}\right)^{3/2}"), ("", "m", r"\frac{«h»^{2}}{2·\pi·«k»·«T»}·\left(\frac{«N»}{2}\right)^{\frac{2}{3}}"), ("", "r", r"\frac{«m»}{«M»}")]),
    Ley("cuasi_fermi_no_equilibrio", {"i": "n_{i}|ni_m3|m^{-3}", "n": "n|n_m3|m^{-3}", "p": "p|p_m3|m^{-3}", "T": "T|T_K|K", "k": _K, "e": _E, "t": "k_{B}T||eV", "a": "E_{Fn} - E_{i}|EF_n_menos_Ei_eV|eV", "b": "E_{i} - E_{Fp}|Ei_menos_EF_p_eV|eV", "D": r"\Delta E_{F}|delta_EF_eV|eV"}, [
        ("Un nivel de Fermi para cada portador", "t", r"\frac{«k»·«T»}{«e»}"), ("", "a", r"«t»·\ln\left(\frac{«n»}{«i»}\right)"), ("", "b", r"«t»·\ln\left(\frac{«p»}{«i»}\right)"), ("Separación", "D", "«a» + «b»")]),
    # -- materiales
    Ley("superconductor_criticos", {"c": "T_{c}|Tc_K|K", "T": "T|T_K|K", "B": "B_{c0}|Bc0_T|T", "l": r"\lambda_{0}|lambda0_nm|nm", "b": "B_{c}(T)|Bc_T|T", "L": r"\lambda_{L}(T)|lambda_L_T_nm|nm"}, [
        ("Campo crítico a esa temperatura", "b", r"«B»·\left(1 - \left(\frac{«T»}{«c»}\right)^{2}\right)"), ("Profundidad de penetración", "L", r"\frac{«l»}{\sqrt{1 - \left(\frac{«T»}{«c»}\right)^{4}}}")]),
    Ley("cristalografia_reticular", {"a": "a|constante_red_m|m", "h": "h|h|", "k": "k|k|", "l": "l|l|", "n": "n|atomos_por_celda|", "d": "d_{hkl}|espaciado_d_hkl_m|m", "N": "N|densidad_atomica_m3|m^{-3}"}, [
        ("Distancia entre planos", "d", r"\frac{«a»}{\sqrt{«h»^{2} + «k»^{2} + «l»^{2}}}"), ("Átomos por volumen", "N", r"\frac{«n»}{«a»^{3}}")]),
    Ley("difusion_arrhenius", {"d": "D_{0}|D0_m2_s|m^{2}/s", "Q": "Q|Q_J_mol|J/mol", "T": "T|T_K|K", "t": "t|t_s|s", "R": r"R|=R|J/(mol\cdot K)", "D": "D|D_m2_s|m^{2}/s"}, [("Ley de Arrhenius", "D", r"«d»·\exp\left(-\frac{«Q»}{«R»·«T»}\right)"), ("Perfil de concentración", "", r"\frac{C(x,t)}{C_{s}}\;=\;\operatorname{erfc}\left(\frac{x}{2\sqrt{D\,t}}\right)")]),
    Ley("vacantes_concentracion", {"H": "H|H_formacion_eV|eV", "S": "S|entropia_formacion_eV_K|eV/K", "T": "T|T_K|K", "N": "N|densidad_atomica_m3|m^{-3}", "k": _K, "e": _E, "t": "k_{B}T||eV", "f": "x_{v}|fraccion_vacantes|", "n": "n_{v}|numero_por_m3|m^{-3}"}, [
        ("Energía térmica", "t", r"\frac{«k»·«T»}{«e»}"), ("Fracción de huecos en equilibrio", "f", r"\exp\left(-\frac{«H» - «T»·«S»}{«t»}\right)"), ("", "n", "«N»·«f»")]),
    Ley("magnetizacion_langevin_brillouin", {"m": "m|momento_magnetico_medio_J_T|J/T", "B": "B|B_T|T", "T": "T|T_K|K", "S": "M_{s}|magnetizacion_saturacion_A_m|A/m", "k": _K, "a": r"\alpha|argumento_alpha|", "L": r"\frac{M}{M_{s}}|magnetizacion_relativa_M_sobre_Ms|", "M": "M|magnetizacion_A_m|A/m"}, [
        ("Campo frente a agitación térmica", "a", r"\frac{«m»·«B»}{«k»·«T»}"), ("Función de Langevin", "L", r"\frac{1}{\tanh\left(«a»\right)} - \frac{1}{«a»}"), ("", "M", "«S»·«L»")], {"modo": "langevin"}),
    Ley("magnetizacion_langevin_brillouin", {"J": "J|J|", "g": "g|factor_g|", "B": "B|B_T|T", "T": "T|T_K|K", "S": "M_{s}|magnetizacion_saturacion_A_m|A/m", "k": _K, "u": r"\mu_{B}|=mu_B|J/T", "a": r"\alpha|argumento_alpha|", "p": "p||", "q": "q||", "L": r"\frac{M}{M_{s}}|magnetizacion_relativa_M_sobre_Ms|", "M": "M|magnetizacion_A_m|A/m"}, [
        ("Campo frente a agitación térmica", "a", r"\frac{«g»·«u»·«J»·«B»}{«k»·«T»}"), ("Función de Brillouin", "p", r"\frac{2·«J» + 1}{2·«J»}"), ("", "q", r"\frac{1}{2·«J»}"), ("", "L", r"\frac{«p»}{\tanh\left(«p»·«a»\right)} - \frac{«q»}{\tanh\left(«q»·«a»\right)}"), ("", "M", "«S»·«L»")], {"modo": "brillouin"}),
    Ley("viscoelasticidad_kelvin_voigt", {"E": "E|modulo_elastico_Pa|Pa", "n": r"\eta|viscosidad_Pa_s|Pa\cdot s", "s": r"\sigma|tension_aplicada_Pa|Pa", "t": "t|t_s|s", "T": r"\tau|tau_relajacion_s|s", "a": r"\varepsilon_{\infty}|deformacion_asintotica|", "e": r"\varepsilon|deformacion|"}, [
        ("Muelle y amortiguador en paralelo", "", r"\sigma\;=\;E\,\varepsilon + \eta\,\dot{\varepsilon}"), ("", "T", r"\frac{«n»}{«E»}"), ("", "a", r"\frac{«s»}{«E»}"), ("", "e", r"«a»·\left(1 - \exp\left(-\frac{«t»}{«T»}\right)\right)")]),
    Ley("fracciones_fase_palanca", {"c": "c_{0}|composicion_global|", "a": r"c_{\alpha}|composicion_fase_alfa|", "b": r"c_{\beta}|composicion_fase_beta|", "A": r"f_{\alpha}|fraccion_alfa|", "B": r"f_{\beta}|fraccion_beta|"}, [
        ("Regla de la palanca", "A", r"\frac{«b» - «c»}{«b» - «a»}"), ("", "B", r"\frac{«c» - «a»}{«b» - «a»}")]),
    Ley("valor_q_ame", {}, (), segun=_valor_q),
    Ley("pozo_finito_1d_enlazados", {
        "m": "m|masa_kg|kg", "a": "a|semi_ancho_a_m|m", "V": "V_{0}|profundidad_v0_J|J", "h": r"\hbar|=hbar|J\cdot s", "e": _E, "s": "s|indice_estado_s|", "R": "R|parametro_R|", "x": r"\xi|xi|", "y": r"\eta|eta|",
        "k": "k|k_interior_1_m|m^{-1}", "q": r"\kappa|kappa_exterior_1_m|m^{-1}", "E": "E|energia_J|J", "F": "E + V_{0}|energia_desde_fondo_J|J", "W": "E|energia_eV|eV"}, [
        ("Tamaño del pozo", "R", r"\frac{«a»}{«h»}·\sqrt{2·«m»·«V»}"), ("La onda casa en el borde: se busca ξ probando", "", r"\xi\tan\left(\xi - \frac{s\pi}{2}\right)\;=\;\sqrt{R^{2} - \xi^{2}}"),
        ("", "y", r"\sqrt{«R»^{2} - «x»^{2}}"), ("", "y", r"«x»·\tan\left(«x» - \frac{«s»·\pi}{2}\right)"), ("Número de onda dentro y caída fuera", "k", r"\frac{«x»}{«a»}"), ("", "q", r"\frac{«y»}{«a»}"),
        ("Energía", "F", r"\frac{«h»^{2}·«k»^{2}}{2·«m»}"), ("", "E", "«F» - «V»"), ("", "E", r"-\frac{«h»^{2}·«q»^{2}}{2·«m»}"), ("", "W", r"\frac{«E»}{«e»}")]),
]

__all__ = ["LEYES"]
