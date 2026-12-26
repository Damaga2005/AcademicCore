# SPDX-License-Identifier: MIT
"""Las calculadoras de «Alta frecuencia»: temas, ejemplos con los que se abren y cómo se llama cada dato.

Se lee como ``circuit_tool_analog``. En las unidades, «=» delante quiere decir «tal cual, sin pasarla a otra», y «∠»,
que el número complejo se escribe con módulo y fase."""

from __future__ import annotations

GROUPS = (
    ("Líneas de transmisión", ("rebotes", "pulso-linea", "linea-inversa", "microstrip", "microstrip-dispersion")),
    ("Adaptación", ("doble-stub", "multiseccion")),
    ("Amplificador, oscilador y receptor", ("amplificador-rf", "ruido-rf", "nolineal-rf", "oscilador-rf", "vco-lc")),
    ("Guías y ondas", ("guia-onda", "propagacion-medio", "onda-plana", "frontera-dielectrica", "frecuencia-profundidad", "plasma", "guia-dispersion")),
)

EXAMPLES: dict[str, dict[str, str]] = {
    "rebotes": dict(z0="50", rg="25", vg="2", t_ida="10 ns", carga="R", rl="100", n="6"),
    "pulso-linea": dict(tp="3 ns", er="2.25", z0="50", v1="2", v2="2.5", vg="4", t_ida_vuelta="20 ns", l="2"),
    "linea-inversa": dict(v0="1", vl="1.1", dphi="60", l="1.5", f="300 MHz", roe="2", fase_gamma="30", z0="50", vg="10"),
    "microstrip": dict(er="4.4", h="1.6 mm", z0="50", f="1 GHz", theta="90", tand="0.02"),
    "doble-stub": dict(zl="50+50j", z0="50", d="0.125", f="1 GHz"),
    "multiseccion": dict(z0="50", zl="200", gamma_m="0.05", tipo="binomial", n="3"),
    "amplificador-rf": dict(s11="0.6∠-60", s12="0.05∠26", s21="1.9∠81", s22="0.5∠-60", z0="50", f="4 GHz"),
    "ruido-rf": dict(etapas="0.5 : -0.5; 1.5 : 20; 8 : -7", b="1 MHz", snr_min="10", p1db="-20"),
    "nolineal-rf": dict(etapas="20 : 10; -7 : 15; 15 : 20", pin="-30", nf="3", b="1 MHz"),
    "oscilador-rf": dict(tabla="1 GHz : 1.2∠20; 1.05 GHz : 1.15∠2; 1.1 GHz : 1.1∠-20", gamma_l="0.95∠0", f0="1.05 GHz", q_l="20", ps="1 mW", fc="10 kHz", delta_f="1 kHz; 10 kHz; 100 kHz; 1 MHz"),
    "vco-lc": dict(f0="5 GHz", ruido_dbc="-110", offset="1 MHz", vs="0.5", ql="10", qc="40", a="2"),
    "guia-onda": dict(a="22.86 mm", b="10.16 mm", f="10 GHz", d="30 mm"),
    "propagacion-medio": dict(f="2.4 GHz", eps_r="4", factor_eps="1-0.02j"),
    "onda-plana": dict(kx="-3j", kz="-4j", campo="H", componentes="y"),
    "frontera-dielectrica": dict(eps1_r="2.25", eps2_r="1"),
    "frecuencia-profundidad": dict(sigma="5.8e7", delta="1 um"),
    "plasma": dict(ne="1e12", f="5 MHz"),
    "microstrip-dispersion": dict(z0_dc="50", eps_r="4.4", eps_eff0="3.33", h="1.6 mm", f="5G"),
    "guia-dispersion": dict(a="22.86 mm", b="10.16 mm", f="10G", sigma="5.8e7", eps_r="1"),
}

VARIANTS: dict[str, dict[str, dict[str, str]]] = {
    "rebotes": {"carga=C": dict(rl="", c="100 pF"), "carga=L": dict(rl="", l="300 nH")},
    "multiseccion": {"tipo=chebyshev": dict(n="", bw="0.8")},
}

TITLES = {
    "rebotes": "Rebotes de un escalón en la línea", "pulso-linea": "Pulsos y reflectometría", "linea-inversa": "Línea y carga a partir de medidas", "microstrip": "Microstrip: ancho, λ_g y pérdidas",
    "doble-stub": "Doble stub", "multiseccion": "Varias secciones de λ/4", "amplificador-rf": "Amplificador: estabilidad y G_máx", "ruido-rf": "Ruido de un receptor", "nolineal-rf": "IIP₃, P1dB y SFDR de una cadena",
    "oscilador-rf": "Oscilador: arranque y ruido de fase", "vco-lc": "VCO LC de par cruzado", "guia-onda": "Guía rectangular y cavidad", "propagacion-medio": "Onda en un medio con pérdidas", "onda-plana": "Onda plana desde su exponente",
    "frontera-dielectrica": "Entre dos dieléctricos: reflexión y Brewster", "frecuencia-profundidad": "Frecuencia para una profundidad de penetración", "plasma": "Plasma: frecuencia y penetración",
    "microstrip-dispersion": "Microstrip a frecuencias altas",
    "guia-dispersion": "Guía rectangular: velocidades y pérdidas",
}

FIELDS: dict[str, tuple[str, ...]] = {
    "z0": ("Z_0", "Ω", "de la línea"), "amplificador-rf.z0": ("Z_0", "Ω", "de los parámetros S"), "oscilador-rf.z0": ("Z_0", "Ω", ""), "microstrip.z0": ("Z_0", "Ω", "buscada, o el ancho"),
    "f": ("f", "Hz", ""), "er": ("ε_r", "", ""), "l": ("ℓ", "m", "longitud"), "vg": ("V_g", "V", "del generador"), "nf": ("NF", "=dB", "factor de ruido"), "b": ("B", "Hz", "ancho de banda"),
    "rg": ("R_g", "Ω", "del generador"), "carga": ("Carga", "", "", "R:Resistencia", "C:Condensador", "L:Bobina"), "rl": ("R_L", "Ω", "o abierto"), "rebotes.c": ("C", "F", ""), "rebotes.l": ("L", "H", ""), "t_ida": ("T", "s", "lo que tarda en llegar"), "rebotes.n": ("Rebotes", "", ""),
    "tp": ("T_p", "s", "ancho del pulso"), "v1": ("V_1", "V", "primer escalón, en el generador"), "v2": ("V_2", "V", "tras volver la onda"), "t_ida_vuelta": ("t ida y vuelta", "s", "entre escalones"),
    "v0": ("|V⁺(0)|", "V", "onda directa en la carga"), "vl": ("|V⁺(ℓ)|", "V", "onda directa a ℓ de la carga"), "dphi": ("Δφ", "=°", "entre las dos"), "roe": ("ROE", "", "en la carga"), "fase_gamma": ("Fase de Γ_L", "=°", ""), "fase_vg": ("Fase de V_g", "=°", ""), "fase_v0": ("Fase de V⁺(0)", "=°", ""), "linea-inversa.k": ("k", "", "vueltas enteras; vacío: la mínima"), "ramas": ("Ramas", "", "que se prueban"),
    "h": ("h", "m", "grosor del sustrato"), "w": ("W", "m", "ancho de pista"), "theta": ("θ", "=°", "longitud eléctrica"), "tand": ("tan δ", "", "del sustrato"), "sigma": ("σ", "=S/m", "del metal"),
    "doble-stub.zl": ("Z_L", "", "en Ω: 50+50j"), "doble-stub.f": ("f", "Hz", "para dar metros"), "doble-stub.er": ("ε_r efectiva", "", ""), "doble-stub.d": ("d", "=λ", "entre los stubs"),
    "multiseccion.zl": ("Z_L", "Ω", "real"), "gamma_m": ("Γ_m", "", "|Γ| admitido"), "tipo": ("Respuesta", "", "", "binomial:Binomial (plana)", "chebyshev:Chebyshev (con rizado)"), "bw": ("Δf/f_0", "", "o el número de secciones"), "multiseccion.n": ("N", "", "secciones"),
    "s11": ("S_11", "", "0.6∠-60 o 0.3-0.52j"), "s12": ("S_12", "", ""), "s21": ("S_21", "", ""), "s22": ("S_22", "", ""),
    "ruido-rf.etapas": ("NF : G de cada etapa", "", "en dB, desde la antena", "pairs"), "snr_min": ("SNR mínima", "=dB", "a la salida"), "p1db": ("P1dB", "=dBm", "a la entrada; para el margen dinámico"), "ruido-rf.t0": ("T_0", "=K", "de referencia"), "t_amb": ("T_amb", "=K", "si no es T_0"),
    "nolineal-rf.etapas": ("G : IIP₃ de cada etapa", "", "en dB y dBm, desde la antena", "pairs"), "pin": ("P_in", "=dBm", "de cada tono"),
    "tabla": ("f : Γ_in", "", "del activo, a varias frecuencias", "pairs"), "gamma_l": ("Γ_L", "", "del resonador"), "oscilador-rf.f0": ("f_0", "Hz", "para el ruido de fase"), "q_l": ("Q_L", "", "con carga"), "ps": ("P_s", "W", "en el resonador"), "fc": ("f_c", "Hz", "esquina 1/f"), "oscilador-rf.t": ("T", "=K", ""), "delta_f": ("Δf", "Hz", "separaciones de la portadora", "list"),
    "vco-lc.f0": ("f_0", "Hz", ""), "ruido_dbc": ("Ruido de fase", "=dBc/Hz", "admitido"), "vco-lc.offset": ("Δf", "Hz", "a esa separación"), "vs": ("v_s", "V", "pico, en el tanque"), "ql": ("Q_L", "", "de la bobina"), "qc": ("Q_C", "", "del condensador o varactor"), "vco-lc.a": ("A", "", "ruido del par / del tanque"), "vco-lc.k": ("k", "=J/K", ""), "vco-lc.t": ("T", "K", ""), "vt": ("V_T", "V", ""), "q_fijo": ("Q del C fijo", "", "en serie con el varactor"), "c_fijo_sobre_cv": ("C fijo / C_V", "", "los dos, o ninguno"),
    "guia-onda.a": ("a", "m", "lado ancho"), "guia-onda.b": ("b", "m", "vacío: a/2"), "guia-onda.m": ("m", "", "del modo"), "guia-onda.n": ("n", "", "del modo"), "guia-onda.d": ("d", "m", "largo de la cavidad"), "guia-onda.p": ("p", "", "medias ondas a lo largo"), "modos_max": ("Modos", "", "que se listan"),
    "eps_r": ("ε_r", "", ""), "mu_r": ("μ_r", "", ""), "factor_eps": ("ε/(ε_0·ε_r)", "", "1−j·tan δ: 1-0.02j"),
    "kx": ("Coef. de x", "=1/m", "e^(…·x): -3j o -0.6"), "ky": ("Coef. de y", "=1/m", ""), "kz": ("Coef. de z", "=1/m", ""), "campo": ("Campo", "", "del que se sabe algo", "E:E", "H:H"), "componentes": ("Componentes", "", "las que tiene: y, xz…"),
    "eps1_r": ("ε_r1", "", "de donde viene"), "eps2_r": ("ε_r2", "", "a donde pasa"), "mu1_r": ("μ_r1", "", ""), "mu2_r": ("μ_r2", "", ""),
    "frecuencia-profundidad.sigma": ("σ", "=S/m", ""), "delta": ("δ", "m", "profundidad de penetración"), "eps0": ("ε_0", "=F/m", "si el curso usa otra"), "mu0": ("μ_0", "=H/m", "si el curso usa otra"),
    "ne": ("n_e", "=1/m³", "electrones"), "me": ("m_e", "=kg", "si el curso usa otra"), "plasma.q": ("q", "=C", "si el curso usa otra"),
    "microstrip-dispersion.z0_dc": ("Z_0", "Ω", "a baja frecuencia"), "microstrip-dispersion.eps_r": ("ε_r", "", "del sustrato"), "microstrip-dispersion.eps_eff0": ("ε_ef", "", "a baja frecuencia"),
    "microstrip-dispersion.h": ("h", "m", "grosor del sustrato"), "microstrip-dispersion.f": ("f", "Hz", ""),
    "guia-dispersion.a": ("a", "m", "lado ancho"), "guia-dispersion.b": ("b", "m", "lado estrecho"), "guia-dispersion.f": ("f", "Hz", ""),
    "guia-dispersion.sigma": ("σ", "=S/m", "de las paredes; cobre: 5.8e7"), "guia-dispersion.eps_r": ("ε_r", "", "del relleno"),
}

RESULTS: dict[str, tuple[str, str, str]] = {
    "V1": ("V_1", "V", "la onda que sale"), "Gamma_g": ("Γ_g", "", "en el generador"), "Gamma_L": ("Γ_L", "", "en la carga"), "VL_inf": ("V_L(∞)", "V", "cuando se calma"), "tau_carga": ("τ", "s", "de la carga con Z_0"), "escalones": ("Escalones", "", "cada valor dura hasta el siguiente del mismo extremo"), "VL_multi_rebote": ("V en la carga, con todos los rebotes", "", "desde que sale el escalón"), "onda": ("V en la carga", "", "de T a 3T, antes de que vuelva el rebote del generador"),
    "vp": ("v_p", "=m/s", "velocidad"), "l_min": ("ℓ mínima", "m", "para que el eco no pise el pulso"), "RL": ("R_L", "Ω", ""), "Rg": ("R_g", "Ω", ""), "er": ("ε_r", "", ""), "pulso-linea.er": ("ε_r medida", "", ""),
    "alpha": ("α", "Np/m", ""), "alpha_dB_m": ("α", "dB/m", ""), "ramas": ("Vueltas posibles", "", "la fase se mide sin saber cuántas vueltas enteras lleva"), "linea-inversa.k": ("k", "", "elegida"), "k_minima": ("k mínima", "", "con ε_r ≥ 1"), "beta": ("β", "rad/m", ""), "lambda_g": ("λ_g", "m", "en la línea"), "admisible": ("¿ε_r ≥ 1?", "", ""),
    "GammaL": ("Γ_L", "∠", ""), "ZL": ("Z_L", "Ω", ""), "Zin": ("Z_in", "Ω", "a la entrada"), "Gin": ("Γ_in", "∠", "a la entrada"), "Vin": ("V_in", "∠V", ""), "Zg": ("Z_g", "Ω", "del generador"), "Vp0": ("V⁺(0)", "∠V", ""),
    "W_h": ("W/h", "", "por la fórmula"), "W_h_exacta": ("W/h exacto", "", "da justo la Z_0 pedida"), "eeff": ("ε_ef", "", ""), "Z0": ("Z_0", "Ω", "de ese ancho"), "W": ("W", "m", ""), "W_exacta": ("W exacto", "m", ""), "rama": ("Fórmula usada", "", ""), "longitud": ("Longitud", "m", "de θ grados"), "alpha_c": ("Pérdidas del metal", "Np/m", ""), "alpha_d": ("Pérdidas del sustrato", "Np/m", ""),
    "zona_prohibida": ("¿Zona prohibida?", "", "esa separación no sirve"), "g_max": ("g máxima", "", "que admite la separación"), "soluciones": ("Soluciones", "", "stub 1 en la carga; longitudes en λ"), "yL": ("y_L", "", "normalizada"), "doble-stub.t": ("tan βd", "", ""), "propuesta": ("Propuesta", "", ""),
    "doble-stub.rama": ("Opción", "", ""), "doble-stub.tipo": ("Stubs", "", ""), "bs1": ("b_1", "", ""), "bs2": ("b_2", "", ""), "l1": ("ℓ_1", "λ", ""), "l2": ("ℓ_2", "λ", ""), "l1_m": ("ℓ_1", "m", ""), "l2_m": ("ℓ_2", "m", ""),
    "N": ("N", "", "secciones"), "impedancias": ("Impedancias", "", "desde Z_0 hasta la carga"), "BW": ("Δf/f_0", "", "ancho de banda"), "theta_m_grados": ("θ_m", "°", "borde de la banda"), "multiseccion.tipo": ("Respuesta", "", ""), "G0": ("|Γ| sin adaptar", "", ""), "salto_final": ("Salto por sección", "", "Z_(n+1)/Z_n en el extremo"), "borde_exacto": ("Borde exacto", "rad", "con el cálculo sin aproximar"),
    "escala_logaritmos": ("Escala de los saltos", "", ""), "Gm_diseno": ("Γ_m de diseño", "", "para no pasar del pedido"), "iteraciones_refinado": ("Iteraciones", "", ""), "ripple_exacto": ("Rizado exacto", "", "|Γ| en la banda"), "crestas_en_banda": ("Crestas de más", "", "en la banda"),
    "Delta": ("Δ", "∠", ""), "K": ("K", "", "de Rollett"), "mu": ("μ", "", "estable si > 1"), "mu_prima": ("μ′", "", ""), "incondicionalmente_estable": ("¿Siempre estable?", "", "con cualquier carga pasiva"), "circulo_carga": ("Círculo de la carga", "", "en el plano Γ_L"), "circulo_fuente": ("Círculo de la fuente", "", "en el plano Γ_S"),
    "MSG": ("MSG", "", "|S_21/S_12|"), "Gamma_Ms": ("Γ_Ms", "∠", "que debe ver la entrada"), "Gamma_ML": ("Γ_ML", "∠", "que debe ver la salida"), "Gmax": ("G_máx", "", ""), "Gmax_dB": ("G_máx", "dB", ""), "Z_fuente": ("Z de fuente", "Ω", "que debe ver la entrada"), "Z_carga": ("Z de carga", "Ω", "que debe ver la salida"), "redes": ("Redes de adaptación", "", "la primera pieza toca al transistor; la segunda, a Z_0"),
    "F": ("F", "", ""), "NF": ("NF", "dB", "del conjunto"), "Te": ("T_e", "K", ""), "G_total": ("G", "", ""), "G_total_dB": ("G", "dB", ""), "MDS": ("Sensibilidad", "dBm", "con la SNR mínima"), "suma_ingenua_dB": ("Suma de los NF", "dB", "el error típico: no es el NF"), "DR": ("Margen dinámico", "dB", "de la sensibilidad a P1dB"),
    "IIP3_mW": ("IIP₃", "mW", ""), "IIP3_dBm": ("IIP₃", "dBm", ""), "OIP3_dBm": ("OIP₃", "dBm", ""), "P1dB_entrada_dBm": ("P1dB de entrada", "dBm", "IIP₃ − 9,6 dB"), "P1dB_salida_dBm": ("P1dB de salida", "dBm", ""), "IM3_dBc": ("IM₃", "dBc", "bajo cada tono"), "IM3_dBm_salida": ("IM₃ a la salida", "dBm", ""), "piso_ruido_dBm": ("Piso de ruido", "dBm", "a la entrada"), "SFDR": ("SFDR", "dB", ""),
    "filas": ("Frecuencia a frecuencia", "", ""), "oscilador-rf.f": ("f", "Hz", ""), "mod": ("|Γ_in·Γ_L|", "", ""), "fase_grados": ("Fase", "°", ""), "arranca_mod": ("¿Módulo > 1?", "", ""), "cruces_de_fase": ("Cruces de fase cero", "", ""), "f_osc": ("f de oscilación", "Hz", "donde la fase cruza cero"), "modulo": ("|Γ_in·Γ_L|", "", ""), "arranca": ("¿Arranca?", "", ""), "Leeson": ("Ruido de fase", "", "modelo de Leeson"),
    "Q": ("Q del tanque", "", ""), "Q_cap": ("Q capacitiva", "", ""), "GTK_min": ("G_TK mínima", "S", "pérdidas del tanque"), "L_max": ("L máxima", "H", "por rama"), "C_min": ("C mínima", "F", ""), "C_serie": ("C en serie", "F", "con el varactor"), "Itail": ("I_cola", "A", ""), "ganancia_lazo": ("Ganancia de lazo", "", "arranca si > 1"),
    "fc": ("f_c", "Hz", "de corte, del modo"), "fc10": ("f_c del TE10", "Hz", ""), "kc": ("k_c", "rad/m", ""), "guia-onda.k": ("k", "rad/m", "sin paredes"), "eta": ("η", "Ω", "del medio"), "modo": ("Modo", "", ""), "modos": ("Modos", "", "por orden de corte"), "banda_monomodo": ("Banda de un solo modo", "", ""), "alpha_ev": ("α", "Np/m", "bajo el corte"),
    "vg": ("v_g", "=m/s", "de grupo"), "Z_TE": ("Z_TE", "Ω", ""), "Z_TM": ("Z_TM", "Ω", ""), "propaga": ("¿Se propaga?", "", ""), "f_cavidad": ("f de la cavidad", "Hz", ""),
    "alfa": ("α", "Np/m", ""), "lambda": ("λ", "m", ""), "activo": ("¿Medio activo?", "", "da ganancia"),
    "kx": ("k_x", "rad/m", ""), "ky": ("k_y", "rad/m", ""), "kz": ("k_z", "rad/m", ""), "k0": ("k", "rad/m", "módulo"), "omega": ("ω", "rad/s", ""), "onda-plana.tipo": ("Tipo", "", "respecto de z"),
    "n1": ("n_1", "", "índice"), "n2": ("n_2", "", "índice"), "r": ("r", "", "de campo, incidencia normal"), "frontera-dielectrica.R": ("R", "%", "potencia reflejada"), "frontera-dielectrica.T": ("T", "%", "potencia que pasa"), "brewster_grados": ("Ángulo de Brewster", "°", "desde el medio 1"),
    "w": ("ω", "rad/s", ""), "frecuencia-profundidad.f": ("f", "Hz", ""), "w_buen_conductor": ("ω, buen conductor", "rad/s", "la fórmula corta"), "f_buen_conductor": ("f, buen conductor", "Hz", "δ = √(2/ωμσ)"), "delta_min": ("δ mínima", "m", "que admite el medio"),
    "wp": ("ω_p", "rad/s", ""), "fp": ("f_p", "Hz", "de plasma"), "plasma.delta": ("δ", "m", "por debajo de f_p no se propaga"), "plasma.k": ("k", "rad/m", "por encima de f_p"),
    "microstrip-dispersion.f_p": ("f_p", "Hz", "Z_0/(2μ_0·h)"), "microstrip-dispersion.G": ("G", "", "0,6 + 0,009·Z_0"), "microstrip-dispersion.eps_eff_f": ("ε_ef a esa f", "", ""),
    "microstrip-dispersion.z0_f": ("Z_0 a esa f", "Ω", "estimada"), "microstrip-dispersion.v_p": ("Velocidad de fase", "=m/s", ""), "microstrip-dispersion.lambda_g": ("λ en la línea", "m", ""),
    "guia-dispersion.f_c": ("f_c", "Hz", "del TE10"), "guia-dispersion.v_p": ("Velocidad de fase", "=m/s", ""), "guia-dispersion.v_g": ("Velocidad de grupo", "=m/s", "la de la energía"),
    "guia-dispersion.beta": ("β", "rad/m", ""), "guia-dispersion.lambda_g": ("λ_g", "m", ""), "guia-dispersion.rs": ("R_s", "Ω", "de las paredes"),
    "guia-dispersion.alpha_c_np_m": ("α", "Np/m", "por las paredes"), "guia-dispersion.alpha_c_db_m": ("α", "dB/m", "por las paredes"),
}

TABLES: dict[str, tuple[tuple[str, str], ...]] = {
    "rebotes.escalones": (("Desde", "s"), ("Extremo", ""), ("Tensión", "V")), "rebotes.onda": (("t", "s"), ("V", "V")), "rebotes.VL_multi_rebote": (("t", "s"), ("V", "V")), "multiseccion.impedancias": (("Sección", ""), ("Z", "Ω")),
    "guia-onda.modos": (("f_c", "Hz"), ("Modo", ""), ("A esta f", "")), "amplificador-rf.redes": (("Puerto", ""), ("Primero", ""), ("Después", "")), "oscilador-rf.Leeson": (("Δf", "Hz"), ("Ruido", "dBc/Hz")),
}

REPEATED = {"rebotes.VL_inf_serie", "multiseccion.theta_m"}

__all__ = ["EXAMPLES", "FIELDS", "GROUPS", "REPEATED", "RESULTS", "TABLES", "TITLES", "VARIANTS"]
