# SPDX-License-Identifier: MIT
"""Fórmulas de ondas planas, pulsos, incidencia y medios con pérdidas (ver ``desarrollo.py``)."""

from __future__ import annotations

import math

from .desarrollo import Ley

_ETA0 = f"\\eta_{{0}}|={120 * math.pi!r}|\\Omega"
_C = "c|c|m/s"
_CC = "c|=c|m/s"
_W = "W/m^{2}"


def _terna(nombre: str, letras: str, ruta: str, unidad: str = "", ejes: str = "xyz") -> dict[str, str]:
    """Tres símbolos para las componentes de un vector que el motor da como lista."""
    return {a: f"{nombre}_{{{e}}}|{ruta}.{i}|{unidad}" for i, (a, e) in enumerate(zip(letras, ejes, strict=True))}


def _campo(d, letras="ABCDEF", ruta="campo_E"):
    """Partes real e imaginaria de Ex, Ey, Ez, se den como número o como {re, im}. Devuelve símbolos y el módulo al cuadrado."""
    simbolos, suma = {}, []
    for i, eje in enumerate("xyz"):
        dado = d[ruta][f"E{eje}"]
        for k, parte in enumerate(("re", "im")):
            if isinstance(dado, dict) and dado[parte] == 0 or not isinstance(dado, dict) and (k or dado == 0):
                continue
            letra = letras[2 * i + k]
            simbolos[letra] = f"E_{{{eje},{parte}}}|{ruta}.E{eje}" + (f".{parte}" if isinstance(dado, dict) else "") + "|V/m"
            suma.append(f"«{letra}»^{{2}}")
    return simbolos, " + ".join(suma) or "0"


def _general(d):
    campo, cuadrado = _campo(d) if "campo_E" in d else ({}, "0")
    return {
        **campo, **_terna("k", "XYZ", "k_vec", "rad/m"), **_terna("n", "UVW", "superficie_flujo.normal"), **_terna("u", "uvw", "u_k"), "k": "k|k_modulo_rad_m|rad/m", "e": r"\varepsilon_{r}|epsilon_r|", "m": r"\mu_{r}|mu_r|", "n": "n|indice_refraccion|",
        "c": _C, "s": "v|velocidad_fase_m_s|m/s", "f": "f|frecuencia_hz|Hz", "l": r"\lambda|longitud_onda_m|m", "z": _ETA0, "N": r"\eta|impedancia_intrinseca_ohm|\Omega", "S": rf"S|densidad_potencia_media_W_m2|{_W}", "q": "E^{2}||V^{2}/m^{2}",
        "R": "A|superficie_flujo.area_m2|m^{2}", "P": "P|flujo_potencia_W|W",
    }, [
        ("Medio", "n", r"\sqrt{«e»·«m»}"), ("", "s", r"\frac{«c»}{«n»}"), ("", "N", r"\frac{«z»}{«n»}·«m»"),
        ("Vector de onda", "k", r"\sqrt{«X»^{2} + «Y»^{2} + «Z»^{2}}"), ("", "u", r"\frac{«X»}{«k»}"), ("", "v", r"\frac{«Y»}{«k»}"), ("", "w", r"\frac{«Z»}{«k»}"), ("", "l", r"\frac{«s»}{«f»}"),
        ("Densidad media de potencia, con H = u × E/η", "q", cuadrado), ("", "S", r"\frac{«q»}{2·«N»}"),
        ("Potencia que cruza la superficie", "P", r"«S»·«R»·\frac{\left|«u»·«U» + «v»·«V» + «w»·«W»\right|}{\sqrt{«U»^{2} + «V»^{2} + «W»^{2}}}"),
    ]


_POL = {
    "a": "A_{1}||V/m", "b": "A_{2}||V/m", "p": "a_{1}|E1_proyeccion.re|V/m", "q": "b_{1}|E1_proyeccion.im|V/m", "r": "a_{2}|E2_proyeccion.re|V/m", "s": "b_{2}|E2_proyeccion.im|V/m",
    "S": "S_{0}|stokes_S0|V^{2}/m^{2}", "T": "S_{1}|stokes_S1|V^{2}/m^{2}", "U": "S_{2}|stokes_S2|V^{2}/m^{2}", "V": "S_{3}|stokes_S3|V^{2}/m^{2}", "z": r"\eta|impedancia_intrinseca_ohm|\Omega", "P": rf"S|potencia_inicial_W_m2|{_W}",
    "R": "AR|relacion_axial_AR|",
}

_PULSO = {
    "T": "T_{FWHM}|T_fwhm_s|s", "t": "T_{0}|T0_s|s", "f": "f_{rep}|f_rep|Hz", "P": r"\bar P|potencia_mitjana_W|W", "U": "U|energia_pols_J|J", "p": "P_{pico}|potencia_pic_W|W", "D": "d|diametre_mm*1e-3|m", "A": "A||m^{2}",
    "F": "F|fluencia_J_m2|J/m^{2}", "S": rf"S_{{pico}}|densitat_poynting_pic_W_m2|{_W}", "n": "n|n|", "z": _ETA0, "N": r"\eta|eta_Ohm|\Omega", "E": "E_{pico}|E_pic_V_m|V/m", "H": "H_{pico}|H_pic_A_m|A/m", "c": _CC, "v": "v|v_prop_m_s|m/s",
}


def _pulso(ancho: str, energia: str):
    return [
        ("Ancho del pulso", "t", ancho), ("Medio", "v", r"\frac{«c»}{«n»}"), ("", "N", r"\frac{«z»}{«n»}"), ("Energía de cada pulso", "U", r"\frac{«P»}{«f»}"),
        ("Potencia de pico", "p", energia), ("Por unidad de superficie", "A", r"\frac{\pi·«D»^{2}}{4}"), ("", "F", r"\frac{«U»}{«A»}"), ("", "S", r"\frac{«p»}{«A»}"),
        ("Campos de pico", "E", r"\sqrt{«S»·«N»}"), ("", "H", r"\sqrt{\frac{«S»}{«N»}}"),
    ]


def _retardos(posiciones: str, salida: str, direccion: str):
    def con(d):
        simbolos = {**_terna("p", "abg", direccion), **_terna("u", "uvw", "u_p"), "n": "n|n|", "c": _C if "c" in d else _CC}
        lineas = [("Dirección de propagación" if x == "u" else "", x, rf"\frac{{«{y}»}}{{\sqrt{{«a»^{{2}} + «b»^{{2}} + «g»^{{2}}}}}}") for x, y in zip("uvw", "abg", strict=True)]
        for i, _p in enumerate(d[posiciones][:6]):
            simbolos |= {f"{e.upper()}{i}": f"{e}_{{{i + 1}}}|{posiciones}.{i}.{k}|m" for k, e in enumerate("xyz")} | {f"t{i}": rf"\tau_{{{i + 1}}}|{salida}.{i}|s"}
            lineas.append(("Retardo en cada sensor" if i == 0 else "", f"t{i}", rf"\frac{{«n»}}{{«c»}}·\left(«X{i}»·«u» + «Y{i}»·«v» + «Z{i}»·«w»\right)"))
        return simbolos, lineas
    return con


def _direccion(d):
    simbolos, lineas = _retardos("sensors_pos", "retards_sensors_s", "u_p")(d)
    # la dirección se da sin normalizar con el mismo nombre que la normalizada: se escribe solo el resultado
    simbolos |= {"E": "E_{0}|E0_V_m|V/m", "H": "H_{0}|H0_A_m|A/m", "z": _ETA0, "N": r"\eta|eta_Ohm|\Omega", "S": rf"S|densitat_poynting_W_m2|{_W}", "s": "v|v_prop_m_s|m/s"}
    return simbolos, [("Medio", "s", r"\frac{«c»}{«n»}"), ("", "N", r"\frac{«z»}{«n»}"), ("Campo y potencia", "H", r"\frac{«E»}{«N»}"), ("", "S", r"\frac{«E»^{2}}{«N»}"),
                      ("", "", r"\hat u_{h}\;=\;\hat u_{p}\times\hat u_{e}"), *[x for x in lineas if x[1].startswith("t")]]


_LAM = {
    "V": "V_{pico}|V_pic_V|V", "R": r"R|resistencia_generador_Ohm|\Omega", "I": "I_{pico}|I_pic_A|A", "L": "L|costat_lamina_m|m", "K": "K_{f}|K_pic_A_m|A/m", "H": "H|H_pic_0_A_m|A/m", "z": _ETA0, "E": "E|E_pic_0_V_m|V/m", "S": rf"S|poynting_pic_0_W_m2|{_W}",
    "c": _CC, "x": "z_{2}|z_sensor2_m|m", "y": "z_{3}|z_sensor3_m|m", "t": r"\tau_{2}|tau_retard_sensor2_s|s", "u": r"\tau_{3}|tau_retard_sensor3_s|s", "T": "T_{0}|T0_s|s", "A": "A|area_sensor_m2|m^{2}", "U": "U|energia_pols_sensor_J|J",
    "r": "T_{rep}|T_rep_s|s", "P": r"\bar P|potencia_promig_sensor_W|W", "v": "V_{sensor}|V_sensor_pic_CH2_V|V",
}


def _inversion(d):
    """k = b·(d₀ + c′·d₁) y E = E₀·(F + a′·G): se escriben con los números del enunciado, sean los que sean."""
    s = {"f": "f|frecuencia|Hz", "c": _C, "k": "k|k_modulo_rad_m|rad/m", "b": "b|parametro_b|rad/m", "C": "c'|parametro_c|", "A": "a'|parametro_a|", "D": "D||", "M": "M||",
         "S": rf"S|potencia_media|{_W}", "N": _ETA0, "E": "E_{0}|E0_V_m|V/m"}
    ejes, campo, lineas = [], [], []
    for i, eje in enumerate("xyz"):
        if d["direccion_fija"][i] or d["direccion_por_c"][i]:
            s |= {f"p{eje}": f"d_{{0{eje}}}|direccion_fija.{i}|", f"q{eje}": f"d_{{1{eje}}}|direccion_por_c.{i}|", f"u{eje}": f"u_{{{eje}}}|u_k.{i}|"}
            ejes.append((eje, rf"«p{eje}» + «C»·«q{eje}»"))
        for j, parte in enumerate(("re", "im")):
            if d["campo_fijo"][i][j] or d["campo_por_a"][i][j]:
                s |= {f"F{eje}{j}": f"F_{{{eje},{parte}}}|campo_fijo.{i}.{j}|", f"G{eje}{j}": f"G_{{{eje},{parte}}}|campo_por_a.{i}.{j}|"}
                campo.append(rf"\left(«F{eje}{j}» + «A»·«G{eje}{j}»\right)^{{2}}")
    lineas = [("Número de onda", "k", r"\frac{2·\pi·«f»}{«c»}"), ("Largo de la dirección de propagación", "D", r"\sqrt{" + " + ".join(rf"\left({x}\right)^{{2}}" for _e, x in ejes) + "}"),
              ("", "b", r"\frac{«k»}{«D»}")]
    lineas += [("", f"u{eje}", rf"\frac{{{x}}}{{«D»}}") for eje, x in ejes]
    return s, [*lineas, ("Tamaño del campo sin la amplitud", "M", r"\sqrt{" + " + ".join(campo) + "}"), ("Amplitud que da la potencia media", "E", r"\frac{\sqrt{2·«N»·«S»}}{«M»}")]


def _ajustada(d):
    s = {"e": r"\varepsilon_{r}|epsilon_r|", "n": "n|indice_refraccion|", "z": _ETA0, "N": r"\eta|impedancia_intrinseca_ohm|\Omega", "k": "k|k_y|rad/m", "c": _C, "f": "f|frecuencia_hz|Hz", "E": "E_{0}|E0_V_m|V/m",
         "S": rf"S|potencia_media_W_m2|{_W}", "r": r"\frac{S}{\eta}|potencia_sobre_eta|", "M": "M||"}
    campo = []
    for i, eje in enumerate("xyz"):
        for j, parte in enumerate(("re", "im")):
            if d["campo"][i][j]:
                s[f"F{eje}{j}"] = f"F_{{{eje},{parte}}}|campo.{i}.{j}|"
                campo.append(f"«F{eje}{j}»^{{2}}")
    pedida = [("La potencia pedida va en proporción a η", "S", "«r»·«N»")] if d.get("potencia_sobre_eta") is not None else []
    return s, [("Medio", "n", r"\sqrt{«e»}"), ("", "N", r"\frac{«z»}{«n»}"), ("Frecuencia", "f", r"\frac{\left|«k»\right|·«c»}{2·\pi·«n»}"), *pedida,
               ("Tamaño del campo sin la amplitud", "M", r"\sqrt{" + " + ".join(campo) + "}"), ("Amplitud que da la potencia media", "E", r"\frac{\sqrt{2·«N»·«S»}}{«M»}")]


def _fasor(d):
    simbolos, lineas = {}, []
    for e, amplitud, fase in (("x", "a", "p"), ("y", "b", "q"), ("z", "c", "r")):
        re, im = d[f"E{e}_re"], d[f"E{e}_im"]
        if re == im == 0:
            continue
        simbolos |= {f"R{e}": f"E_{{{e},re}}|E{e}_re|V/m", f"I{e}": f"E_{{{e},im}}|E{e}_im|V/m", amplitud: f"A_{{{e}}}|amplitud_A{e}|V/m", fase: rf"\varphi_{{{e}}}|fase_phi{e}_rad|rad"}
        lineas += [(f"Componente {e}", amplitud, rf"\sqrt{{«R{e}»^{{2}} + «I{e}»^{{2}}}}"),
                   ("", fase, rf"\arctan\left(\frac{{«I{e}»}}{{«R{e}»}}\right)" + (r" + \pi" if im >= 0 else r" - \pi") * (re < 0)) if re else ("", fase, (r"-" if im < 0 else "") + r"\frac{\pi}{2}")]
    lineas.append(("", "", r"E_{i}(t)\;=\;A_{i}\cos\left(\omega t + \varphi_{i}\right)"))
    return simbolos, lineas


def _suma_fasores(d):
    simbolos, reales, imaginarias = {"R": "F_{re}|fasor_real|V/m", "I": "F_{im}|fasor_imag|V/m", "A": "A|amplitud_fasor|V/m", "p": r"\varphi|fase_rad|rad"}, [], []
    for i, t in enumerate(d["terminos"]):
        simbolos |= {f"a{i}": f"A_{{{i + 1}}}|terminos.{i}.amplitud|V/m", f"f{i}": rf"\varphi_{{{i + 1}}}|terminos.{i}.fase|rad"}
        coseno, seno = rf"«a{i}»·\cos\left(«f{i}»\right)", rf"«a{i}»·\sin\left(«f{i}»\right)"
        reales.append(f"+ {seno if t['es_seno'] else coseno}")
        imaginarias.append(f"- {coseno}" if t["es_seno"] else f"+ {seno}")

    def junta(x):
        return " ".join(x).removeprefix("+ ")
    return simbolos, [("Un seno es un coseno retrasado un cuarto de vuelta", "", r"\sin\left(\omega t + \varphi\right)\;=\;\cos\left(\omega t + \varphi - \frac{\pi}{2}\right)"),
                      ("", "R", junta(reales)), ("", "I", junta(imaginarias)), ("Módulo y fase", "A", r"\sqrt{«R»^{2} + «I»^{2}}"), ("", "p", r"\arctan\left(\frac{«I»}{«R»}\right)")]


_VEC = {"c": _C, "n": "n|n|", "k": "k|k_modulo_rad_m|rad/m", "s": "v|velocidad_fase_m_s|m/s", "f": "f|frecuencia_hz|Hz", "l": r"\lambda|longitud_onda_m|m", "T": "T|periodo_s|s", "z": _ETA0, "N": r"\eta|impedancia_intrinseca_ohm|\Omega"}

_TRANS = {
    **_VEC, **_terna("k", "XYZ", "k_vec", "rad/m"), "A": "E_{y,re}|Ey_re|V/m", "B": "E_{y,im}|Ey_im|V/m", "C": "E_{z,re}|Ez_re|V/m", "D": "E_{z,im}|Ez_im|V/m", "R": "E_{x,re}|D_re|V/m", "I": "E_{x,im}|D_im|V/m", "S": rf"S|densidad_potencia_media_W_m2|{_W}",
}

_FLUX = {
    "X": "k_{x}|kx|rad/m", "Y": "k_{y}|ky|rad/m", "Z": "k_{z}|kz|rad/m", "k": "k|k_modulo_rad_m|rad/m", "c": _C, "f": "f|frecuencia_hz|Hz", "l": r"\lambda|longitud_onda_m|m", **_terna("u", "uvw", "u_k"), **_terna("n", "UVW", "normal_superficie"),
    "A": "A|area_m2|m^{2}", "P": "P|potencia_total_W|W", "g": r"\cos\theta||", "S": rf"S||{_W}", "z": _ETA0, "E": "E_{0}|E0_V_m|V/m",
}

_REC = {
    "f": "f|frecuencia|Hz", "c": _C, "k": "k_{0}|k0_rad_m|rad/m", "a": r"\alpha|angulo_y_rad|rad", "x": "u_{x}|u_k.0|", "y": "u_{y}|u_k.1|", "S": rf"S|potencia_media|{_W}", "z": _ETA0, "E": "E_{0}|E0_modulo_V_m|V/m",
    "X": "E_{x}|Ex_V_m|V/m", "Y": "E_{y}|Ey_V_m|V/m", "H": "H_{z}|Hz_A_m|A/m",
}

_CON = {
    "n": "n|n|", "f": "f|frecuencia|Hz", "c": _C, "k": "k|k_modulo_rad_m|rad/m", "a": r"\alpha|alpha_rad_m|rad/m", "z": _ETA0, "N": r"\eta||\Omega", "E": "E_{0}|E0|V/m", "S": rf"S|potencia_media|{_W}", "A": "A|modulo_A|", "X": "H_{x,im}|Hx_im|A/m", "Y": "H_{y,im}|Hy_im|A/m",
    "Z": "H_{z,im}|Hz_im|A/m",
}

_TRI = {
    **_terna("e", "ABC", "dir_E"), **_terna("h", "DEF", "dir_H"), "a": "u_{E,x}|u_E.0|", "b": "u_{E,y}|u_E.1|", "d": "u_{E,z}|u_E.2|", "p": "u_{H,x}|u_H.0|", "q": "u_{H,y}|u_H.1|", "r": "u_{H,z}|u_H.2|", "u": "u_{k,x}|u_k.0|", "v": "u_{k,y}|u_k.1|", "w": "u_{k,z}|u_k.2|",
    "f": "f|frecuencia|Hz", "c": _C, "k": "k|k_modulo_rad_m|rad/m", "z": _ETA0, "H": "H_{0}|H0_A_m|A/m", "G": "H_{0}|H0|A/m", "0": "E_{0}|E0_V_m|V/m", "S": rf"S|densidad_potencia_media_W_m2|{_W}",
}


def _metal(d):
    th, al = math.radians(d["angulo_incidencia_deg"]), math.radians(d["alpha_i_deg"])
    pared = abs(math.sin(al)) * math.sin(th) > math.hypot(math.cos(al), math.sin(al) * math.cos(th)) * (1.0 + 1e-12)      # el campo mayor está en la propia pared
    return _METAL, [
        ("Número de onda, por componentes", "x", r"\frac{2·\pi·«f»·«a»}{«c»}·\sin\left(«i»\right)"), ("", "y", r"\frac{2·\pi·«f»·«a»}{«c»}·\cos\left(«i»\right)"), ("Onda estacionaria frente al metal", "D", r"\frac{\pi}{«y»}"), ("", "d", "0" if pared else r"\frac{«D»}{2}"),
        ("Campo", "E", r"\sqrt{\frac{2·«z»·«S»}{«a»}}"), ("", "M", r"2·«E»·\sin\left(«p»\right)·\sin\left(«i»\right)" if pared else r"2·«E»·\sqrt{\cos^{2}\left(«p»\right) + \sin^{2}\left(«p»\right)·\cos^{2}\left(«i»\right)}"), ("Corriente en la superficie", "K", r"\frac{2·«E»·\sin\left(«p»\right)·«a»}{«z»}"), ("", "L", r"\frac{2·«E»·\cos\left(«p»\right)·«a»}{«z»}·\cos\left(«i»\right)"),
    ]


def _snell(d):
    th, n1, n2 = math.radians(d["angulo_incidencia_deg"]), d["n1"], d["n2"]
    s = {
        "a": "n_{1}|n1|", "b": "n_{2}|n2|", "i": r"\theta_{i}|angulo_incidencia_deg|°", "t": r"\theta_{t}|angulo_refraccion_deg|°", "C": r"\theta_{c}|angulo_critico_deg|°", "B": r"\theta_{B}|angulo_brewster_deg|°", "E": r"\rho_{TE}|rho_TE.re|", "M": r"\rho_{TM}|rho_TM.re|",
        "e": r"\tau_{TE}|tau_TE.re|", "m": r"\tau_{TM}|tau_TM.re|", "R": "R_{TE}|reflectividad_TE_R|", "S": "R_{TM}|reflectividad_TM_R|", "f": "f|frecuencia_hz|Hz", "c": _C, "k": "k_{1}|k1_rad_m|rad/m", "l": "k_{2}|k2_rad_m|rad/m", "g": r"\alpha_{2}|alpha2_evanescente_Np_m|Np/m",
        "d": r"\delta|profundidad_penetracion_m|m",
    }
    ondas = [("Números de onda", "k", r"\frac{2·\pi·«f»·«a»}{«c»}"), ("", "l", r"\frac{2·\pi·«f»·«b»}{«c»}")]
    especiales = [("Ángulo de Brewster", "B", r"\arctan\left(\frac{«b»}{«a»}\right)"), *([("Ángulo crítico", "C", r"\arcsin\left(\frac{«b»}{«a»}\right)")] if n1 > n2 else [])]
    if n1 * math.sin(th) > n2:
        return s, [*ondas, *especiales, ("Reflexión total: la onda se apaga en el segundo medio", "g", r"\frac{2·\pi·«f»}{«c»}·\sqrt{«a»^{2}·\sin^{2}\left(«i»\right) - «b»^{2}}"), ("", "d", r"\frac{1}{«g»}")]
    return s, [
        *ondas, ("Ley de Snell", "t", r"\arcsin\left(\frac{«a»·\sin\left(«i»\right)}{«b»}\right)"), *especiales,
        ("Campo E perpendicular al plano (TE)", "E", r"\frac{«a»·\cos\left(«i»\right) - «b»·\cos\left(«t»\right)}{«a»·\cos\left(«i»\right) + «b»·\cos\left(«t»\right)}"), ("", "e", "1 + «E»"), ("", "R", "«E»^{2}"),
        ("Campo E en el plano (TM)", "M", r"\frac{«a»·\cos\left(«t»\right) - «b»·\cos\left(«i»\right)}{«a»·\cos\left(«t»\right) + «b»·\cos\left(«i»\right)}"), ("", "m", r"\frac{«a»}{«b»}·\left(1 - «M»\right)"), ("", "S", "«M»^{2}"),
    ]


_METAL = {
    "a": "n_{1}|n1|", "i": r"\theta_{i}|angulo_incidencia_deg|°", "f": "f|frecuencia_hz|Hz", "c": _C, "x": "k_{x}|k1x_rad_m|rad/m", "y": "k_{z}|k1z_rad_m|rad/m", "D": r"\Delta z|distancia_entre_nulos_m|m", "d": "z_{max}|distancia_primer_maximo_m|m", "S": rf"S|potencia_incidente_W_m2|{_W}",
    "z": _ETA0, "E": "E_{0}||V/m", "M": "E_{max}|E_max_amplitud_V_m|V/m", "p": r"\alpha|alpha_i_deg|°", "K": "K_{x}|K_f_amplitud_x_A_m|A/m", "L": "K_{y}|K_f_amplitud_y_A_m|A/m",
}

_PERD = {
    "e": r"\varepsilon_{r}|epsilon_r|", "m": r"\mu_{r}|mu_r|", "u": "n_{1}|n1|", "t": r"\tan\delta|tan_delta|", "g": r"\sigma|conductividad_S_m|S/m", "f": "f|frecuencia_hz|Hz", "o": r"\varepsilon_{0}|=eps0|F/m", "i": r"\varepsilon''||", "N": "n_{r}|n_r|", "K": "n_{i}|n_i|", "c": _C, "A": r"\alpha|alpha_atenuacion_Np_m|Np/m",
    "B": r"\beta|beta_fase_rad_m|rad/m", "D": r"\alpha_{dB}|alpha_atenuacion_dB_m|dB/m", "l": r"\lambda|longitud_onda_medio_m|m", "p": r"\delta|profunditat_penetracio_m|m", "R": "R||", "r": r"\rho|coeficiente_reflexion_rho.modulo|", "V": "ROE|roe_vswr|", "z": _ETA0,
    "E": "E_{0}|E0_incidente_V_m|V/m", "S": rf"S_{{i}}|potencia_incidente_W_m2|{_W}", "T": rf"S_{{t}}|potencia_transmitida_z0_W_m2|{_W}", "x": "z|distancia_evaluacion_m|m", "P": rf"S_{{abs}}|potencia_absorbida_distancia_W_m2|{_W}", "L": "L|distancia_sensor_m|m", "Q": rf"S(L)|potencia_densidad_sensor_W_m2|{_W}",
    "d": "d|grosor_muro_m|m", "a": r"\tau||", "F": "E_{t}|amplitud_transmitida_V_m|V/m", "X": "R|ratio_potencia_reflejada|", "Y": "T|ratio_potencia_transmitida|",
}


def _medio(mu: str = ""):
    return [
        ("Pérdidas del material y de la conducción", "i", r"«e»·«t» + \frac{«g»}{2·\pi·«f»·«o»}"), ("Índice complejo", "N", rf"\sqrt{{{mu}\frac{{\sqrt{{«e»^{{2}} + «i»^{{2}}}} + «e»}}{{2}}}}"),
        ("", "K", rf"\sqrt{{{mu}\frac{{\sqrt{{«e»^{{2}} + «i»^{{2}}}} - «e»}}{{2}}}}"), ("Atenuación y fase", "A", r"\frac{2·\pi·«f»}{«c»}·«K»"), ("", "B", r"\frac{2·\pi·«f»}{«c»}·«N»"),
    ]


def _refleja(uno: str = "1"):
    return rf"\frac{{\left({uno} - «N»\right)^{{2}} + «K»^{{2}}}}{{\left({uno} + «N»\right)^{{2}} + «K»^{{2}}}}"



_DB = {
    "a": "d_{1}|grosor_fino_m|m", "b": "d_{2}|grosor_grueso_m|m", "D": r"\Delta L|delta_atenuacion_dB|dB", "d": r"\delta|skin_depth_delta_m|m", "f": "f|frecuencia_hz|Hz", "m": r"\mu_{0}|=1.2566370614359173e-6|H/m", "r": r"\mu_{r}|mu_r|", "g": r"\sigma|conductividad_g_S_m|S/m",
    "R": r"R_{s}|resistencia_lamina_Rs_ohm|\Omega", "L": "L|longitud_electrodos_m|m", "W": "w|ancho_electrodos_m|m", "Q": r"R|resistencia_electrodos_ohm|\Omega",
}

_ECOS = {
    "a": "n_{0}|n0|", "b": "n_{1}|n1|", "r": r"\rho_{01}|rho_01|", "t": r"\tau_{01}|tau_01|", "s": r"\rho_{10}|rho_10|", "u": r"\tau_{10}|tau_10|", "d": "d|grosor_d_m|m", "c": _CC, "T": "t_{m}|t_transito_muestra_s|s", "E": "E_{in}|E_in_V|V",
    "1": "E_{r1}|ecos_reflexio_CH1_V.0|V", "2": "E_{r2}|ecos_reflexio_CH1_V.1|V", "3": "E_{r3}|ecos_reflexio_CH1_V.2|V", "4": "E_{t1}|ecos_transmissio_CH2_V.0|V", "5": "E_{t2}|ecos_transmissio_CH2_V.1|V",
}

_RADAR = {
    "n": "n|n|", "c": "c|c_m_s|m/s", "v": "v|v_prop_m_s|m/s", "z": _ETA0, "N": r"\eta|eta_Ohm|\Omega", "E": "E_{pico}|E_pk_V_m|V/m", "T": "T_{FWHM}|T_fwhm_s|s", "F": "F|fluencia_tx_J_m2|J/m^{2}", "a": r"\alpha|alpha_Np_m|Np/m", "A": "A|area_rx_m2|m^{2}", "r": r"\rho|rho_target|", "U": "U_{min}|u_min_J|J",
    "L": "L_{max}|L_max_m|m", "t": "t|T_vol_max_s|s", "f": "f_{rep}|f_rep_max_Hz|Hz",
}


def _radar(d):
    pulso = r"\frac{\pi}{2·\ln\left(2\right)}" if d["fwhm_en_camp"] else r"\frac{\pi}{\ln\left(2\right)}"
    return _RADAR, [
        ("Medio", "v", r"\frac{«c»}{«n»}"), ("", "N", r"\frac{«z»}{«n»}"), ("Energía del pulso por unidad de superficie", "F", rf"\frac{{«E»^{{2}}}}{{«N»}}·\frac{{«T»}}{{2}}·\sqrt{{{pulso}}}"),
        ("Lo que vuelve tras ir y venir", "", r"U\;=\;\rho\,F A\,\mathrm{e}^{-4\alpha L}\;\geq\;U_{min}"), ("Alcance", "L", r"\frac{1}{4·«a»}·\ln\left(\frac{«r»·«F»·«A»}{«U»}\right)"),
        ("Tiempo de ida y vuelta", "t", r"\frac{2·«L»}{«v»}"), ("Repetición más rápida sin confundir ecos", "f", r"\frac{1}{«t»}"),
    ]


def _contorno(e, b, normal="normal", eps=True):
    """Los saltos en una interfaz, componente a componente, para una normal que es un eje."""
    def con(d):
        n = d[normal]
        eje = max(range(3), key=lambda i: abs(n[i]))
        if sum(1 for x in n if x) != 1:
            raise KeyError(normal)
        otros = [i for i in range(3) if i != eje]
        s = {f"{L}{m}{i}": f"{nombre}_{{{m}{'xyz'[i]}}}|{ruta.format(m=m)}.{i}|{u}" for L, nombre, ruta, u in (("E", "E", e, "V/m"), ("B", "B", b, "T")) for m in (1, 2) for i in range(3)}
        s |= {"x": r"\varepsilon_{1}|eps1_F_m|F/m", "y": r"\varepsilon_{2}|eps2_F_m|F/m", "g": r"\sigma_{f}|sigma_libre_C_m2|C/m^{2}", "R": r"\Delta E_{t}|residuo_E_tangencial_V_m|V/m", "D": r"\Delta D_{n} - \sigma_{f}|residuo_D_normal_C_m2|C/m^{2}", "N": r"\Delta B_{n}|residuo_B_normal_T|T"}
        return s, [
            ("El campo E tangencial no salta", "R", r"\sqrt{" + " + ".join(rf"\left(«E2{i}» - «E1{i}»\right)^{{2}}" for i in otros) + "}"),
            ("El campo D normal salta lo que la carga libre", "D", rf"\left|«y»·«E2{eje}» - «x»·«E1{eje}» - «g»\right|"), ("El campo B normal no salta", "N", rf"\left|«B2{eje}» - «B1{eje}»\right|"),
        ]
    return con


LEYES: list[Ley] = [
    Ley("calculadora_ona_plana_general", {}, (), segun=_general),
    Ley("calculadora_polaritzacio_i_cascada_retardadors", _POL, [
        ("Amplitud de cada componente", "a", r"\sqrt{«p»^{2} + «q»^{2}}"), ("", "b", r"\sqrt{«r»^{2} + «s»^{2}}"), ("Parámetros de Stokes", "S", "«a»^{2} + «b»^{2}"), ("", "T", "«a»^{2} - «b»^{2}"), ("", "U", "2·«p»·«r» + 2·«q»·«s»"), ("Su signo da el giro, mirando hacia donde va la onda: + a izquierdas, − a derechas", "V", "2·«p»·«s» - 2·«q»·«r»"),
        ("Densidad de potencia", "P", r"\frac{«S»}{2·«z»}"), ("Relación entre los ejes de la elipse", "R", r"\sqrt{\frac{«S» + \sqrt{«T»^{2} + «U»^{2}}}{«S» - \sqrt{«T»^{2} + «U»^{2}}}}"),
            ]),
    Ley("ona_pulsada_parametres_i_fwhm", _PULSO, _pulso(r"\frac{«T»}{2·\sqrt{\ln\left(2\right)}}", r"\frac{2·«U»}{«T»}·\sqrt{\frac{\ln\left(2\right)}{\pi}}"), si={"perfil": "gaussia"}),
    Ley("ona_pulsada_parametres_i_fwhm", _PULSO, _pulso(r"\frac{«T»}{2·\ln\left(1 + \sqrt{2}\right)}", r"\frac{«U»}{2·«t»}"), si={"perfil": "sech2"}),
    Ley("ona_plana_direccio_arbitraria_i_retards", {}, (), segun=_direccion),
    Ley("calculadora_sensors_triangulacio_multicami", {}, (), segun=_retardos("sensores_posiciones", "retardos_relativos_s", "direccion_onda"), si={"modo": "matriz_sensores"}),
    Ley("lamina_corrent_emissio_ones_hertz", _LAM, [
        ("Corriente en la lámina", "I", r"\frac{«V»}{«R»}"), ("", "K", r"\frac{«I»}{«L»}"), ("La mitad del salto de H va a cada lado", "H", r"\frac{«K»}{2}"), ("", "E", "«z»·«H»"), ("Potencia de pico", "S", "«E»·«H»"),
        ("Retardo hasta cada sensor", "t", r"\frac{\left|«x»\right|}{«c»}"), ("", "u", r"\frac{\left|«y»\right|}{«c»}"), ("Energía que recoge un sensor de un pulso sech", "U", "2·«T»·«S»·«A»"), ("", "P", r"\frac{«U»}{«r»}"), ("Tensión en el osciloscopio: el sensor es un cuadrado de área A", "v", r"«R»·«H»·\sqrt{«A»}"),
    ]),
    Ley("conversio_temporal_fasorial_i_poynting", {}, (), segun=_fasor, si={"modo": "fasor_a_temporal"}),
    Ley("conversio_temporal_fasorial_i_poynting", {}, (), segun=_suma_fasores, si={"modo": "temporal_a_fasor"}),
    Ley("ona_plana_3d_complexa_transversalitat", _TRANS, [
        ("Vector de onda", "k", r"\sqrt{«X»^{2} + «Y»^{2} + «Z»^{2}}"), ("", "s", r"\frac{«c»}{«n»}"), ("", "f", r"\frac{«k»·«s»}{2·\pi}"), ("", "l", r"\frac{2·\pi}{«k»}"), ("", "T", r"\frac{1}{«f»}"),
        ("El campo es perpendicular a la propagación", "", r"\vec k\cdot\vec E\;=\;0"), ("", "R", r"-\frac{«Y»·«A» + «Z»·«C»}{«X»}"), ("", "I", r"-\frac{«Y»·«B» + «Z»·«D»}{«X»}"),
        ("Densidad media de potencia", "N", r"\frac{«z»}{«n»}"), ("", "S", r"\frac{«R»^{2} + «I»^{2} + «A»^{2} + «B»^{2} + «C»^{2} + «D»^{2}}{2·«N»}"),
    ]),
    Ley("inversio_parametres_ona_plana_i_potencia", {}, (), segun=_inversion),
    Ley("ona_plana_medi_permetivitat_i_potencia_ajustada", {}, (), segun=_ajustada),
    Ley("ona_plana_triada_ortogonal_camp_i_propagacio", _TRI, [
        ("Direcciones de E y de H, con largo 1", "a", r"\frac{«A»}{\sqrt{«A»^{2} + «B»^{2} + «C»^{2}}}"), ("", "b", r"\frac{«B»}{\sqrt{«A»^{2} + «B»^{2} + «C»^{2}}}"), ("", "d", r"\frac{«C»}{\sqrt{«A»^{2} + «B»^{2} + «C»^{2}}}"),
        ("", "p", r"\frac{«D»}{\sqrt{«D»^{2} + «E»^{2} + «F»^{2}}}"), ("", "q", r"\frac{«E»}{\sqrt{«D»^{2} + «E»^{2} + «F»^{2}}}"), ("", "r", r"\frac{«F»}{\sqrt{«D»^{2} + «E»^{2} + «F»^{2}}}"),
        ("La onda va hacia E × H", "", r"\hat u_{k}\;=\;\hat u_{E}\times\hat u_{H}"), ("", "u", "«b»·«r» - «d»·«q»"), ("", "v", "«d»·«p» - «a»·«r»"), ("", "w", "«a»·«q» - «b»·«p»"),
        ("Número de onda, campo y potencia", "k", r"\frac{2·\pi·«f»}{«c»}"), ("", "0", "«z»·«G»"), ("", "S", r"\frac{«z»·«G»^{2}}{2}"),
    ]),
    Ley("flux_potencia_superficie_finita_apertura", _FLUX, [
        ("Vector de onda", "k", r"\sqrt{«X»^{2} + «Y»^{2} + «Z»^{2}}"), ("", "f", r"\frac{«k»·«c»}{2·\pi}"), ("", "l", r"\frac{«c»}{«f»}"), ("", "u", r"\frac{«X»}{«k»}"), ("", "v", r"\frac{«Y»}{«k»}"), ("", "w", r"\frac{«Z»}{«k»}"),
        ("Inclinación de la superficie", "g", r"\frac{\left|«u»·«U» + «v»·«V» + «w»·«W»\right|}{\sqrt{«U»^{2} + «V»^{2} + «W»^{2}}}"), ("Densidad de potencia y campo", "S", r"\frac{«P»}{«A»·«g»}"), ("", "E", r"\sqrt{2·«z»·«S»}"),
    ]),
    Ley("reconstruccio_ona_restriccions_geometriches", _REC, [
        ("Dirección de propagación", "x", r"\sin\left(«a»\right)"), ("", "y", r"\cos\left(«a»\right)"), ("", "k", r"\frac{2·\pi·«f»}{«c»}"), ("Amplitud", "E", r"\sqrt{2·«z»·«S»}"), ("E perpendicular a la propagación", "X", "«E»·«y»"), ("", "Y", "-«E»·«x»"),
        ("Campo magnético", "H", r"\frac{«x»·«Y» - «y»·«X»}{«z»}")]),
    Ley("ona_plana_condicions_contorn_fase_i_polaritzacio", _CON, [
        ("Número de onda", "k", r"\frac{2·\pi·«f»·«n»}{«c»}"), ("", "a", r"\frac{«k»}{2}"), ("Balance de potencia, con |E|² = E₀²·(|A|² + 4)", "N", r"\frac{«z»}{«n»}"), ("", "A", r"\sqrt{\frac{2·«N»·«S»}{«E»^{2}} - 4}"),
        ("Campo magnético", "X", r"-\frac{2·«E»}{«N»}"), ("", "Y", r"\frac{\sqrt{3}}{2}·\frac{«A»·«E»}{«N»}"), ("", "Z", r"-\frac{«A»·«E»}{2·«N»}")]),
    Ley("verificacion_contorno_interfaz", {}, (), segun=_contorno("E{m}_V_m", "B{m}_T")),
    Ley("calculadora_incidencia_oblicua_i_conductors", {}, (), segun=_snell, si={"tipo_medio_2": "dielectrico"}),
    Ley("calculadora_incidencia_oblicua_i_conductors", _METAL, (), segun=_metal, si={"tipo_medio_2": "conductor_perfecte"}),
    Ley("calculadora_medis_amb_perdues_general", _PERD, [
        *_medio("«m»·"), ("", "D", r"\frac{20}{\ln\left(10\right)}·«A»"), ("", "l", r"\frac{2·\pi}{«B»}"), ("", "p", r"\frac{1}{«A»}"), ("Reflexión en la entrada", "R", _refleja("«u»·«m»")), ("", "r", r"\sqrt{«R»}"), ("", "V", r"\frac{1 + «r»}{1 - «r»}"),
        ("Potencia", "S", r"\frac{«u»·«E»^{2}}{2·«z»}"), ("", "T", r"\left(1 - «R»\right)·«S»"), ("", "P", r"«T»·\left(1 - \exp\left(-2·«A»·«x»\right)\right)"), ("", "Q", r"«T»·\exp\left(-2·«A»·«L»\right)"),
    ], si={"modo": "general"}),
    Ley("calculadora_medis_amb_perdues_general", _PERD, [
        *_medio(), ("Un solo paso por el muro, sin contar los rebotes de dentro", "a", r"\frac{4·\sqrt{«N»^{2} + «K»^{2}}}{\left(1 + «N»\right)^{2} + «K»^{2}}"), ("", "F", r"«E»·«a»·\exp\left(-«A»·«d»\right)"),
        ("Potencia reflejada y transmitida", "X", _refleja()), ("", "Y", r"«a»^{2}·\exp\left(-2·«A»·«d»\right)"),
    ], si={"modo": "muro_estratificado_d"}),
    Ley("calculadora_medis_amb_perdues_general", _DB, [
        ("Lo que atenúa de más la lámina gruesa", "", r"\Delta L\;=\;\frac{20}{\ln 10}\,\frac{d_{2} - d_{1}}{\delta}"), ("", "d", r"\frac{20}{\ln\left(10\right)}·\frac{«b» - «a»}{«D»}"), ("Conductividad", "g", r"\frac{1}{\pi·«f»·«m»·«r»·«d»^{2}}"),
        ("Resistencia", "R", r"\frac{1}{«g»·«d»}"), ("", "Q", r"«R»·\frac{«L»}{«W»}"),
    ], si={"modo": "inversion_diferencia_db"}),
    Ley("multiples_reflexions_slab_dielectric", _ECOS, [
        ("Al entrar en la lámina", "r", r"\frac{«a» - «b»}{«a» + «b»}"), ("", "t", r"\frac{2·«a»}{«a» + «b»}"), ("Al salir", "s", r"\frac{«b» - «a»}{«a» + «b»}"), ("", "u", r"\frac{2·«b»}{«a» + «b»}"), ("Tiempo en cruzarla", "T", r"\frac{«b»·«d»}{«c»}"),
        ("Ecos que vuelven", "1", "«r»·«E»"), ("", "2", "«t»·«s»·«u»·«E»"), ("", "3", "«t»·«s»^{3}·«u»·«E»"), ("Ecos que la atraviesan", "4", "«t»·«u»·«E»"), ("", "5", "«t»·«s»^{2}·«u»·«E»"),
    ]),
    Ley("radar_pulsat_abast_atenuacio_i_ambiguitat", {}, (), segun=_radar),
]
