# SPDX-License-Identifier: MIT
"""Fórmulas de oscilaciones, ondas y acústica (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .desarrollo import Ley

_MAS = {
    "A": "A|amplitud_m|m", "t": "t|t_s|s", "p": r"\varphi_{0}|fase_inicial_deg|°", "k": "k|constante_elastica_k_N_m|N/m", "m": "m|masa_m_kg|kg", "L": "L|longitud_pendulo_L_m|m",
    "g": "g|g_m_s2|m/s^{2}", "w": r"\omega|frecuencia_angular_omega_rad_s|rad/s", "f": "f|frecuencia_hz|Hz", "T": "T|periodo_s|s", "x": "x|elongacion_x_m|m", "v": "v|velocidad_m_s|m/s",
    "a": "a|aceleracion_m_s2|m/s^{2}", "V": "v_{max}|velocidad_maxima_m_s|m/s", "M": "a_{max}|aceleracion_maxima_m_s2|m/s^{2}", "C": "E_{c}|energia_cinetica_J|J", "U": "E_{p}|energia_potencial_J|J",
    "E": "E|energia_mecanica_total_J|J",
}


def _mas(pulsacion: list, energia: bool = False) -> list:
    return [
        ("Pulsación", *pulsacion), ("Periodo y frecuencia", "T", r"\frac{2·\pi}{«w»}"), ("", "f", r"\frac{«w»}{2·\pi}"),
        ("Posición, velocidad y aceleración", "x", r"«A»·\cos\left(«w»·«t» + «p»\right)"), ("", "v", r"-«A»·«w»·\sin\left(«w»·«t» + «p»\right)"), ("", "a", "-«w»^{2}·«x»"),
        ("Valores máximos", "V", "«A»·«w»"), ("", "M", "«A»·«w»^{2}"),
        *([("Energía", "C", r"\frac{1}{2}·«m»·«v»^{2}"), ("", "U", r"\frac{1}{2}·«k»·«x»^{2}"), ("", "E", r"\frac{1}{2}·«k»·«A»^{2}")] if energia else []),
    ]


_ONDA = {
    "A": "A|amplitud_m|m", "x": "x|x_posicion_m|m", "t": "t|t_tiempo_s|s", "p": r"\varphi_{0}|fase_inicial_deg|°", "v": "v|velocidad_propagacion_m_s|m/s", "l": r"\lambda|longitud_onda_m|m",
    "f": "f|frecuencia_hz|Hz", "T": "T|periodo_s|s", "w": r"\omega|frecuencia_angular_omega_rad_s|rad/s", "k": "k|numero_onda_k_rad_m|rad/m", "y": "y|elongacion_y_m|m", "u": "v_{y}|velocidad_transversal_m_s|m/s",
    "a": "a_{y}|aceleracion_transversal_m_s2|m/s^{2}", "U": "v_{y,max}|velocidad_transversal_maxima_m_s|m/s", "W": r"\omega|omega_rad_s|rad/s", "K": "k|k_rad_m|rad/m",
}


def _onda(signo: str, w: str, k: str, primeras: list) -> list:
    fase = rf"\left({w}·«t» {signo} {k}·«x» + «p»\right)"
    return [
        *primeras, ("Forma de la onda", "", rf"y(x,t)\;=\;A\,\sin\left(\omega\,t {signo} k\,x + \varphi_{{0}}\right)"), ("", "y", rf"«A»·\sin{fase}"),
        ("Movimiento de un punto", "u", rf"«A»·{w}·\cos{fase}"), ("", "a", f"-{w}^{{2}}·«y»"), ("", "U", f"«A»·{w}"),
    ]


_DE_V = [("Frecuencia y periodo", "f", r"\frac{«v»}{«l»}"), ("", "T", r"\frac{1}{«f»}"), ("", "w", r"2·\pi·«f»"), ("Número de onda", "k", r"\frac{2·\pi}{«l»}"), ("Velocidad de propagación", "v", "«l»·«f»")]
_DE_WK = [("Frecuencia y longitud de onda", "f", r"\frac{«W»}{2·\pi}"), ("", "T", r"\frac{2·\pi}{«W»}"), ("", "l", r"\frac{2·\pi}{«K»}"), ("Velocidad de propagación", "v", r"\frac{«W»}{«K»}")]


def _optica(espejo: bool) -> tuple[dict, list]:
    s = {
        "s": "s|s_objeto_m|m", "f": "f'|focal_imagen_f_prime_m|m", "P": r"P|potencia_optica_dioptrias|D", "i": "s'|distancia_imagen_s_prime_m|m", "b": r"\beta|aumento_lateral_m|", "y": "y|y_objeto_m|m",
        "Y": "y'|altura_imagen_y_prime_m|m", "R": "R|radio_curvatura_R_m|m", "F": "f|distancia_focal_f_m|m",
    }
    if espejo:
        return s, [
            ("Focal del espejo", "F", r"\frac{«R»}{2}"), ("Ecuación del espejo", "", r"\frac{1}{s'} + \frac{1}{s}\;=\;\frac{1}{f}"), ("", "i", r"\frac{«s»·«F»}{«s» - «F»}"),
            ("Aumento y tamaño de la imagen", "b", r"-\frac{«i»}{«s»}"), ("", "Y", "«b»·«y»"),
        ]
    return s, [
        ("Potencia de la lente", "P", r"\frac{1}{«f»}"), ("Ecuación de la lente", "", r"\frac{1}{s'} - \frac{1}{s}\;=\;\frac{1}{f'}"), ("", "i", r"\frac{«s»·«f»}{«s» + «f»}"),
        ("Aumento y tamaño de la imagen", "b", r"\frac{«i»}{«s»}"), ("", "Y", "«b»·«y»"),
    ]


_VIB = "calculadora_vibracions_ones_harmonica_optica"


def _ruido(d: Mapping):
    n = [x[0] for x in d.get("niveles_banda_dB") or [] if isinstance(x, (list, tuple)) and x]
    s = {"L": "L|nivel_total_dB|dB", **{f"l{i}": f"L_{{{i + 1}}}|niveles_banda_dB.{i}.0|dB" for i in range(len(n))}}
    return s, [("Se suman las intensidades, no los decibelios", "L", r"10·\log_{10}\left(" + " + ".join(rf"10^{{\frac{{«l{i}»}}{{10}}}}" for i in range(len(n))) + r"\right)")]


def _transmisible(claves: Mapping[str, str], *extra) -> tuple[dict, list]:
    return dict(claves), [
        ("Relación de frecuencias", "r", r"\frac{«f»}{«n»}"),
        ("Transmisibilidad", "T", r"\sqrt{\frac{1 + \left(2·«z»·«r»\right)^{2}}{\left(1 - «r»^{2}\right)^{2} + \left(2·«z»·«r»\right)^{2}}}"), *extra,
    ]


LEYES: list[Ley] = [
    Ley(_VIB, _MAS, _mas(["w", r"\sqrt{\frac{«k»}{«m»}}"], True), {"modo": "mas"}, lambda d: (_MAS, _mas(
        ["w", r"\sqrt{\frac{«k»}{«m»}}"] if "constante_elastica_k_N_m" in d else ["w", r"\sqrt{\frac{«g»}{«L»}}"] if "longitud_pendulo_L_m" in d
        else ["w", r"\frac{2·\pi}{«T»}"] if "periodo_s" in d else ["w", r"2·\pi·«f»"], "constante_elastica_k_N_m" in d))),
    Ley(_VIB, {}, (), {"modo": "onda_armonica"}, lambda d: (_ONDA, _onda(
        "+" if d.get("sentido") == "-x" else "-", *(("«W»", "«K»", _DE_WK) if "omega_rad_s" in d else ("«w»", "«k»", _DE_V))))),
    Ley(_VIB, *_optica(False), {"modo": "optica_geometrica", "submodo": "lente"}),
    Ley(_VIB, *_optica(True), {"modo": "optica_geometrica", "submodo": "espejo"}),
    Ley("calculadora_ona_mecanica_corda", {
        "T": "T|tension_T_N|N", "mu": r"\mu|densidad_lineal_mu_kg_m|kg/m", "f": "f|frecuencia_hz|Hz", "A": "A|amplitud_A_m|m", "v": "v|velocidad_fase_m_s|m/s", "l": r"\lambda|longitud_onda_m|m",
        "k": "k|numero_onda_k_rad_m|rad/m", "w": r"\omega|frecuencia_angular_omega_rad_s|rad/s", "u": "u|densidad_energia_lineal_J_m|J/m", "P": "P|potencia_media_W|W"}, [
        ("Velocidad en la cuerda", "v", r"\sqrt{\frac{«T»}{«mu»}}"), ("Longitud de onda", "l", r"\frac{«v»}{«f»}"), ("", "k", r"\frac{2·\pi}{«l»}"), ("", "w", r"2·\pi·«f»"),
        ("Energía y potencia", "u", r"\frac{1}{2}·«mu»·«w»^{2}·«A»^{2}"), ("", "P", "«u»·«v»"),
    ]),
    *(Ley("calculadora_ones_estacionaries_tubs", {
        "L": "L|longitud_L_m|m", "v": "v|velocidad_propagacion_m_s|m/s", "n": "n|armonico_n|", "F": "f_{1}|frecuencia_fundamental_hz|Hz", "f": "f_{n}|frecuencia_armonico_hz|Hz", "l": r"\lambda_{n}|longitud_onda_armonico_m|m"}, [
        ("Lo que cabe entre los extremos", "", caben), ("", "F", r"\frac{«v»}{%d·«L»}" % q), ("Armónico pedido", "f", arm), ("", "l", r"\frac{«v»}{«f»}"),
    ], {"sistema": t}) for t, caben, q, arm in (
        ("tub_obert_obert", r"L\;=\;n\,\frac{\lambda_{n}}{2}", 2, "«n»·«F»"), ("corda_fixa_fixa", r"L\;=\;n\,\frac{\lambda_{n}}{2}", 2, "«n»·«F»"),
        ("tub_obert_tancat", r"L\;=\;\left(2n - 1\right)\frac{\lambda_{n}}{4}", 4, r"\left(2·«n» - 1\right)·«F»"))),
    Ley("calculadora_ones_estacionaries_tubs", {
        "L": "L|longitud_L_m|m", "T": "T|tension_N|N", "m": "m|masa_cuerda_kg|kg", "u": r"\mu|densidad_lineal_kg_m|kg/m", "v": "v|velocidad_propagacion_m_s|m/s", "n": "n|armonico_n|", "F": "f_{1}|frecuencia_fundamental_hz|Hz",
        "f": "f_{n}|frecuencia_armonico_hz|Hz", "l": r"\lambda_{n}|longitud_onda_armonico_m|m"}, [
        ("Velocidad en la cuerda", "u", r"\frac{«m»}{«L»}"), ("", "v", r"\sqrt{\frac{«T»}{«u»}}"), ("Lo que cabe entre los extremos", "", r"L\;=\;n\,\frac{\lambda_{n}}{2}"), ("", "F", r"\frac{«v»}{2·«L»}"),
        ("Armónico pedido", "f", "«n»·«F»"), ("", "l", r"\frac{«v»}{«f»}")], {"sistema": "corda_tensada"}),
    Ley("ondas_dispersion_viga", {
        "E": "E|E_Pa|Pa", "I": "I|I_m4|m^{4}", "r": r"\rho A|rhoA_kg_m|kg/m", "k": "k|k_m1|m^{-1}", "w": r"\omega|omega_rad_s|rad/s", "f": "f|frecuencia_Hz|Hz", "v": "v_{f}|velocidad_fase_m_s|m/s",
        "g": "v_{g}|velocidad_grupo_m_s|m/s", "l": r"\lambda|longitud_onda_m|m"}, [
        ("Relación de dispersión", "w", r"«k»^{2}·\sqrt{\frac{«E»·«I»}{«r»}}"), ("", "f", r"\frac{«w»}{2·\pi}"), ("Velocidades de fase y de grupo", "v", r"\frac{«w»}{«k»}"), ("", "g", "2·«v»"), ("Longitud de onda", "l", r"\frac{2·\pi}{«k»}"),
    ]),
    Ley("osciladores_acoplados_modos_normales", {
        "a": "m_{1}|m1_kg|kg", "b": "m_{2}|m2_kg|kg", "x": "k_{1}|k1_N_m|N/m", "c": "k_{2}|k2_N_m|N/m", "y": "k_{3}|k3_N_m|N/m", "p": "p||s^{-2}", "q": "q||s^{-2}", "D": "D||s^{-2}",
        "f": "f_{1}|frecuencia_modo1_Hz|Hz", "g": "f_{2}|frecuencia_modo2_Hz|Hz"}, [
        ("Ecuaciones de las dos masas", "", r"m_{1}\ddot{x}_{1}\;=\;-k_{1}x_{1} + k_{2}\left(x_{2} - x_{1}\right)"), ("", "", r"m_{2}\ddot{x}_{2}\;=\;-k_{3}x_{2} - k_{2}\left(x_{2} - x_{1}\right)"),
        ("Las dos masas a la misma frecuencia", "", r"\left(\omega^{2} - p\right)\left(\omega^{2} - q\right)\;=\;\frac{k_{2}^{2}}{m_{1}m_{2}}"), ("", "p", r"\frac{«x» + «c»}{«a»}"), ("", "q", r"\frac{«c» + «y»}{«b»}"),
        ("", "D", r"\sqrt{\left(«p» - «q»\right)^{2} + \frac{4·«c»^{2}}{«a»·«b»}}"),
        ("Modos normales", "f", r"\frac{1}{2·\pi}·\sqrt{\frac{«p» + «q» - «D»}{2}}"), ("", "g", r"\frac{1}{2·\pi}·\sqrt{\frac{«p» + «q» + «D»}{2}}"),
    ]),
    Ley("aislamiento_vibraciones_transmisibilidad", *_transmisible({
        "f": "f|frecuencia_excitacion_Hz|Hz", "n": "f_{n}|frecuencia_natural_Hz|Hz", "z": r"\zeta|amortiguamiento_relativo|", "r": "r|ratio_frecuencias|", "T": "T|transmisibilidad|", "d": "G|ganancia_dB|dB"},
        ("En decibelios", "d", r"20·\log_{10}\left(«T»\right)"))),
    Ley("transmisibilidad_vibracion", *_transmisible({"f": "f|f_excitacion_Hz|Hz", "n": "f_{n}|f_natural_Hz|Hz", "z": r"\zeta|zeta|", "r": "r|relacion_frecuencias|", "T": "T|transmisibilidad|"})),
    Ley("membrana_circular_modos", {
        "T": "T|tension_superficial_N_m|N/m", "s": r"\sigma|densidad_superficial_kg_m2|kg/m^{2}", "a": "a|radio_m|m", "c": "c|velocidad_onda_m_s|m/s", "j": "j_{m,n}|cero_de_bessel|", "w": r"\omega|omega_rad_s|rad/s", "f": "f|frecuencia_Hz|Hz"}, [
        ("Velocidad en la membrana", "c", r"\sqrt{\frac{«T»}{«s»}}"), ("El borde no se mueve", "", r"J_{m}\left(\frac{\omega a}{c}\right)\;=\;0"), ("", "w", r"\frac{«j»·«c»}{«a»}"), ("", "f", r"\frac{«w»}{2·\pi}"),
    ]),
    Ley("membrana_rectangular_modos", {
        "T": "T|tension_superficial_N_m|N/m", "s": r"\sigma|densidad_superficial_kg_m2|kg/m^{2}", "a": "a|ancho_m|m", "b": "b|alto_m|m", "m": "m|modo_m|", "n": "n|modo_n|", "c": "c|velocidad_onda_m_s|m/s",
        "w": r"\omega|omega_rad_s|rad/s", "f": "f|frecuencia_Hz|Hz"}, [
        ("Velocidad en la membrana", "c", r"\sqrt{\frac{«T»}{«s»}}"), ("Frecuencia del modo", "f", r"\frac{«c»}{2}·\sqrt{\left(\frac{«m»}{«a»}\right)^{2} + \left(\frac{«n»}{«b»}\right)^{2}}"), ("", "w", r"2·\pi·«f»"),
    ]),
    Ley("calculadora_acustica_i_decibels", {
        "g": r"\gamma|coeficiente_adiabatico_gamma|", "M": "M|masa_molar_kg_mol|kg/mol", "p": "p_{0}|presion_estatica_Pa|Pa", "T": "T|temperatura_K|K", "r": "r|distancia_m|m", "P": "P|potencia_acustica_W|W",
        "R": r"R|=R|J/(mol\cdot K)", "v": "v|velocidad_sonido_m_s|m/s", "d": r"\rho|densidad_aire_kg_m3|kg/m^{3}", "Z": r"Z|impedancia_acustica_Pa_s_m|Pa\cdot s/m", "I": "I|intensidad_I_W_m2|W/m^{2}",
        "q": "p_{rms}|presion_acustica_rms_Pa|Pa", "L": "L|nivel_intensidad_dB|dB", "i": "I_{0}|=1e-12|W/m^{2}"}, [
        ("Velocidad del sonido", "v", r"\sqrt{\frac{«g»·«R»·«T»}{«M»}}"), ("Densidad e impedancia del aire", "d", r"\frac{«p»·«M»}{«R»·«T»}"), ("", "Z", "«d»·«v»"),
        ("Intensidad a esa distancia", "I", r"\frac{«P»}{4·\pi·«r»^{2}}"), ("Presión acústica", "q", r"\sqrt{«I»·«Z»}"), ("Nivel en decibelios", "L", r"10·\log_{10}\left(\frac{«I»}{«i»}\right)"),
    ]),
    Ley("calculadora_doppler_acustic", {}, (), segun=lambda d: ({
        "v": "v|velocidad_sonido_m_s|m/s", "f": "f|frecuencia_fuente_hz|Hz", "o": "v_{o}|velocidad_observador_m_s|m/s", "s": "v_{f}|velocidad_fuente_m_s|m/s", "F": "f'|frecuencia_percibida_hz|Hz",
        "l": r"\lambda'|longitud_onda_aparente_m|m", "D": r"\Delta f|corrimiento_doppler_delta_f_hz|Hz"}, [
        ("Longitud de onda delante o detrás de la fuente", "l", rf"\frac{{«v» {'-' if d.get('fuente_se_acerca') else '+'} «s»}}{{«f»}}"),
        ("Frecuencia que oye el observador", "F", rf"«f»·\frac{{«v» {'+' if d.get('observador_se_acerca') else '-'} «o»}}{{«v» {'-' if d.get('fuente_se_acerca') else '+'} «s»}}"), ("", "D", "«F» - «f»")])),
    Ley("acustica_potencia_directividad", {
        "p": "p_{rms}|presion_rms_Pa|Pa", "r": "r|distancia_m|m", "d": r"\rho|densidad_kg_m3|kg/m^{3}", "c": "c|velocidad_sonido_m_s|m/s", "Q": "Q|factor_directividad|", "I": "I|intensidad_W_m2|W/m^{2}",
        "W": "W|potencia_fuente_W|W", "L": "L_{p}|nivel_presion_dB|dB", "K": "L_{W}|nivel_potencia_dB|dB", "a": "p_{0}|=2e-5|Pa", "b": "W_{0}|=1e-12|W"}, [
        ("Intensidad", "I", r"\frac{«p»^{2}}{«d»·«c»}"), ("Potencia de la fuente", "W", r"\frac{4·\pi·«r»^{2}·«I»}{«Q»}"), ("Niveles en decibelios", "L", r"20·\log_{10}\left(\frac{«p»}{«a»}\right)"), ("", "K", r"10·\log_{10}\left(\frac{«W»}{«b»}\right)"),
    ]),
    Ley("batidos_ondas", {
        "A": "A|A|", "f": "f_{1}|f1_Hz|Hz", "g": "f_{2}|f2_Hz|Hz", "b": "f_{b}|frecuencia_batido_Hz|Hz", "m": r"\overline{f}|frecuencia_media_Hz|Hz", "T": "T_{b}|periodo_batido_s|s"}, [
        ("Suma de las dos ondas", "", r"y\;=\;2A\,\cos\left(\pi\left(f_{2} - f_{1}\right)t\right)\sin\left(2\pi\overline{f}\,t\right)"), ("", "m", r"\frac{«f» + «g»}{2}"),
        ("Frecuencia del batido", "b", r"\left|«g» - «f»\right|"), ("", "T", r"\frac{1}{«b»}"),
    ]),
    Ley("espectro_ruido_acustico", {}, (), segun=_ruido),
]

__all__ = ["LEYES"]
