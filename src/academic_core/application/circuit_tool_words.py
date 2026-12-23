# SPDX-License-Identifier: MIT
"""Cómo se llama en la pantalla cada dato y cada resultado de las calculadoras: símbolo, unidad y qué es.

El motor identifica las magnitudes con claves (``rho_ohm_cm``) y las devuelve en SI sin decir la unidad. Aquí está la
unidad de cada una; donde el mismo nombre es otra cosa en otra calculadora se escribe ``calculadora.nombre``.

En los datos, la unidad es la que se añade al escribir solo el número. Una unidad con ``=`` delante no se añade: el
motor solo lee el número. Las opciones van como ``valor:texto`` y las formas ``list``, ``pairs`` e ``int`` dicen cómo se
lee el texto."""

from __future__ import annotations

FIELDS: dict[str, tuple[str, ...]] = {
    # tensión, corriente, tiempo
    "vcc": ("V_CC", "V", "alimentación"), "vdd": ("V_DD", "V", "alimentación"), "vs": ("V_S", "V", "fuente"), "vi": ("V_I", "V", "entrada"),
    "vrms": ("V_rms", "V", "valor eficaz del secundario"), "vz": ("V_Z", "V", "tensión zéner"), "vf": ("V_F", "V", "caída en directa"),
    "vbe": ("V_BE", "V", "tensión base-emisor"), "vbc": ("V_BC", "V", "tensión base-colector"), "vce": ("V_CE", "V", "tensión colector-emisor"),
    "vceq": ("V_CEQ", "V", "tensión de reposo"), "vcesat": ("V_CE,sat", "V", "saturación"), "ve": ("V_E", "V", "tensión de emisor"), "va": ("V_A", "V", "tensión de Early"),
    "vds": ("V_DS", "V", "tensión drenador-fuente"), "vdsq": ("V_DSQ", "V", "tensión de reposo"), "vgs": ("V_GS", "V", "tensión puerta-fuente"),
    "vgsq": ("V_GSQ", "V", "tensión de reposo"), "vds_sat": ("V_DS,sat", "V", "en lugar de V_GS"), "vsb": ("V_SB", "V", "fuente-sustrato"),
    "vbs": ("V_BS", "V", "sustrato-fuente"), "vt": ("V_T", "V", "tensión térmica kT/q"), "vth": ("V_TH", "V", "umbral"), "vt0": ("V_T0", "V", "umbral sin efecto cuerpo"),
    "vtn": ("V_Tn", "V", "umbral del nMOS"), "vtp": ("V_Tp", "V", "umbral del pMOS (negativo)"), "vtl": ("V_TL", "V", "umbral de la carga"), "vm": ("V_M", "V", "conmutación deseada"),
    "vov": ("V_OV", "V", "sobretensión, solo MOS"), "vg": ("V_G", "V", "tensión de puerta"), "vd": ("V_D", "V", "tensión del diodo"), "vfb": ("V_FB", "V", "banda plana"),
    "vp": ("V_P", "V", "tensión de estrangulamiento"), "vr": ("V_R", "V", "tensión inversa"), "vref": ("V_ref", "V", "referencia"), "vref_neg": ("V_ref−", "V", "referencia del lado negativo"),
    "vgamma": ("V_γ", "V", "umbral del diodo"), "vin_min": ("V_I,mín", "V", "entrada más baja"), "vin_max": ("V_I,máx", "V", "entrada más alta"),
    "vds_max": ("V_DS,máx", "V", "límite del JFET"), "v_inv": ("V_R", "V", "tensión inversa"), "v_eb": ("V_EB", "V", "para las densidades de corriente"), "vh": ("V_H", "V", "tensión Hall"),
    "v": ("V", "V", "tensión aplicada"), "v1": ("V_1", "V", "primer punto"), "v2": ("V_2", "V", "segundo punto"), "vt_termica": ("kT/q", "V", "tensión térmica"),
    "tensiones": ("V", "V", "tensiones inversas donde se quiere M", "list"), "vin": ("v_I", "V", "entradas para la tabla", "list"),
    "i": ("I", "A", "corriente"), "i1": ("I_1", "A", "primer punto"), "i2": ("I_2", "A", "segundo punto"), "ic": ("I_C", "A", "corriente de colector"), "ib": ("I_B", "A", "corriente de base"),
    "icq": ("I_CQ", "A", "corriente de reposo"), "id_": ("I_D", "A", "corriente de drenador"), "idq": ("I_DQ", "A", "corriente de reposo"), "idss": ("I_DSS", "A", "corriente con V_GS = 0"),
    "is_": ("I_S", "A", "corriente de saturación"), "i_s": ("I_S", "A", "corriente de saturación"), "is_ref": ("I_S(T₁)", "A", "corriente de saturación a T₁"), "i_f": ("I_F", "A", "corriente en directa"),
    "iq": ("I_Q", "A", "corriente de reposo, diodo o BJT"), "i0": ("I_0", "A", "corriente en el umbral"), "icbo1": ("I_CBO", "A", "fuga a T₁"), "il": ("I_L", "A", "corriente de carga"),
    "izmin": ("I_Z,mín", "A", "para seguir en ruptura"), "izmax": ("I_Z,máx", "A", "límite del zéner"), "iz_min": ("I_Z,mín", "A", "para seguir en ruptura"), "iz_max": ("I_Z,máx", "A", "límite del zéner"),
    "f": ("f", "Hz", "frecuencia"), "tau": ("τ", "s", "vida media"), "tau0": ("τ_0", "s", "vida media SRH"), "tau_f": ("τ_F", "s", "tiempo de tránsito"), "tau_n": ("τ_n", "s", "vida de los electrones"),
    "tau_p": ("τ_p", "s", "vida de los huecos"), "tau_min": ("τ_mín", "s", "vida mínima en la base"), "tp": ("t_p", "s", "duración del pulso"), "periodo": ("T", "s", "periodo de los pulsos"),
    "t_sobre_tau": ("t/τ", "", "tiempo tras apagar, en vidas medias"),
    # pasivos y pequeña señal
    "r": ("R", "Ω", "resistencia"), "r1": ("R_1", "Ω", "divisor, a la alimentación"), "r2": ("R_2", "Ω", "divisor, a masa"), "rb": ("R_B", "Ω", "resistencia de base"), "rc": ("R_C", "Ω", "resistencia de colector"),
    "re": ("R_E", "Ω", "resistencia de emisor"), "rd": ("R_D", "Ω", "resistencia de drenador"), "rs": ("R_S", "Ω", "resistencia de la fuente de señal"), "rl": ("R_L", "Ω", "carga"), "ra": ("R_A", "Ω", "divisor, a la alimentación"),
    "re1": ("R_E1", "Ω", "parte sin desacoplar"), "re_ac": ("R_E,ac", "Ω", "parte sin desacoplar"), "re_total": ("R_E", "Ω", "potenciómetro completo"), "rs1": ("R_S1", "Ω", "parte sin desacoplar"), "rs2": ("R_S2", "Ω", "parte desacoplable"),
    "rg": ("R_G", "Ω", "resistencia de puerta"), "rg1": ("R_G1", "Ω", "divisor, a la alimentación"), "rg2": ("R_G2", "Ω", "divisor, a masa"), "rg_total": ("R_G1 + R_G2", "Ω", "suma del divisor"),
    "rf": ("R_f", "Ω", "resistencia del diodo"), "rz": ("r_z", "Ω", "resistencia dinámica del zéner"), "rl_min": ("R_L,mín", "Ω", "carga más pesada"), "rl_max": ("R_L,máx", "Ω", "carga más ligera"), "rpi": ("r_π", "Ω", "entrada del transistor"),
    "c": ("C", "F", "condensador de filtro"), "c1": ("C_1", "F", "acoplo de entrada"), "c2": ("C_2", "F", "acoplo de salida"), "ce": ("C_E", "F", "desacoplo de emisor"), "cpi": ("C_π", "F", "base-emisor"),
    "cmu": ("C_μ", "F", "base-colector"), "cl": ("C_L", "F", "capacidad de carga"), "cd": ("C_d", "F", "capacidad de difusión"),
    "gm": ("g_m", "S", "transconductancia"), "beta": ("β", "", "ganancia de corriente"), "beta_ic": ("β(I_C)", "", "tabla I_C: β, en vez de β fija"), "beta_objetivo": ("β deseada", "", "para despejar un dopado"),
    "av": ("|A_v|", "", "ganancia de tensión"), "gv_objetivo": ("G_v", "", "ganancia deseada (negativa)"), "k": ("K", "=A/V²", "I_D = K·(V_GS − V_TH)²"), "kp": ("K_P", "=A/V²", "I_D = ½K_P·(V_GS − V_T)²"),
    "kn": ("K_n", "=A/V²", "I_D = K_n·(V_GS − V_Tn)²"), "kl": ("K_L", "=A/V²", "transistor de carga"), "mu_cox": ("μC_ox", "=A/V²", "con W/L, en vez de K"), "w_l": ("W/L", "", "relación de aspecto"),
    "wp_wn": ("W_p/W_n", "", "relación de anchos"), "lam": ("λ", "=1/V", "modulación del canal"), "lam_n": ("λ_n", "=1/V", "modulación del canal"), "lam_p": ("λ_p", "=1/V", "modulación del canal"), "lam_l": ("λ_L", "=1/V", "de la carga"),
    "gamma": ("γ", "=√V", "coeficiente de efecto cuerpo"), "phi": ("2φ_F", "V", "potencial de superficie"), "phi2": ("2φ_F", "V", "potencial de superficie"),
    # potencia y temperatura
    "p": ("P", "W", "potencia disipada"), "pzmax": ("P_Z,máx", "W", "potencia del zéner"), "p_max": ("P_J,máx", "W", "potencia del JFET"), "p_r_max": ("P_R,máx", "W", "potencia de R"), "p_d_max": ("P_D,máx", "W", "potencia del diodo"),
    "ta": ("T_a", "°C", "ambiente"), "tjmax": ("T_j,máx", "°C", "límite de la unión"), "rth": ("R_θ", "K/W", "unión-ambiente"), "t": ("T", "K", "temperatura"), "t1": ("T_1", "K", "temperatura"), "t2": ("T_2", "K", "temperatura"),
    "temperatura": ("T", "K", "temperatura"), "dt": ("ΔT", "=K", "calentamiento"), "dvbe_dt": ("dV_BE/dT", "=V/K", "deriva de V_BE"), "t_dup": ("ΔT_2×", "=K", "calentamiento que duplica la fuga"),
    "etapas": ("Etapas", "K/W", "nombre : R_θ, de la unión al ambiente", "pairs"), "foster": ("Foster", "", "R_i en K/W : τ_i en s", "pairs"), "cauer": ("Cauer", "", "R_θi en K/W : C_θi en J/K", "pairs"),
    # semiconductores
    "na": ("N_A", "cm⁻³", "aceptores"), "nd": ("N_D", "cm⁻³", "donadores"), "ni": ("n_i", "cm⁻³", "concentración intrínseca"), "ni2": ("n_i²", "cm-6", "en vez de n_i"), "nde": ("N_DE", "cm⁻³", "dopado del emisor"),
    "nab": ("N_AB", "cm⁻³", "dopado de la base"), "ndc": ("N_DC", "cm⁻³", "dopado del colector"), "ne": ("N_E", "cm⁻³", "dopado del emisor"), "nb": ("N_B", "cm⁻³", "dopado de la base"), "nc": ("N_C", "cm⁻³", "dopado del colector"),
    "ng": ("N_G", "cm⁻³", "dopado de la puerta"), "dopaje": ("N", "cm⁻³", "dopado"), "n": ("n", "", "factor de idealidad"), "delta0": ("Δn(0)", "cm⁻³", "exceso en el borde"), "g": ("G", "cm⁻³s⁻¹", "generación por luz"),
    "ionizacion": ("Ionización", "", "impurezas ionizadas"), "ionizacion_a": ("Ionización de N_A", "", "si es distinta"), "mu": ("μ", "cm²/V·s", "movilidad"), "mu_n": ("μ_n", "cm²/V·s", "movilidad de los electrones"),
    "mu_p": ("μ_p", "cm²/V·s", "movilidad de los huecos"), "d": ("D", "cm²/s", "coeficiente de difusión"), "dn": ("D_n", "cm²/s", "difusión de electrones"), "dp": ("D_p", "cm²/s", "difusión de huecos"),
    "de": ("D_E", "cm²/s", "difusión en el emisor"), "dh": ("D_h", "cm²/s", "huecos en el emisor"), "db": ("D_B", "cm²/s", "difusión en la base"), "dc": ("D_C", "cm²/s", "difusión en el colector"),
    "dn_dx": ("dn/dx", "cm⁻⁴", "gradiente de electrones"), "dp_dx": ("dp/dx", "cm⁻⁴", "gradiente de huecos"), "dpdx": ("dp/dx", "=m⁻⁴", "gradiente de huecos"), "e": ("E", "V/cm", "campo eléctrico"), "b": ("B", "T", "inducción magnética"),
    "rho": ("ρ", "Ω·cm", "resistividad"), "sigma": ("σ", "S/cm", "conductividad, en vez de ρ"), "eg": ("E_g", "=eV", "banda prohibida"), "xti": ("X_TI", "", "exponente de temperatura de I_S"), "eps_r": ("ε_r", "", "permitividad relativa"),
    "eps_s": ("ε_s", "F/cm", "permitividad del semiconductor"), "eps_ox": ("ε_ox", "F/cm", "permitividad del óxido"), "q": ("q", "=C", "carga elemental"), "s": ("S", "cm/s", "recombinación en los contactos"),
    "s_izq": ("S izquierda", "cm/s", "si es distinta"), "s_der": ("S derecha", "cm/s", "si es distinta"), "phi_decada": ("60 mV", "V", "salto por década, en vez de kT/q"), "phi_g": ("φ_G", "V", "potencial de la puerta"),
    "phi_p": ("φ_p", "V", "potencial del sustrato"), "phi_s": ("φ_s", "V", "potencial de superficie"), "qs": ("|Q_s|", "C/cm²", "carga, en vez de φ_s"), "qn": ("|Q_n|", "C/cm²", "carga de inversión deseada"), "qox": ("Q_ox", "C/cm²", "carga en el óxido"),
    "cox": ("C_ox", "F/cm²", "capacidad del óxido"), "fc": ("FC", "", "coeficiente de SPICE"), "m": ("m", "", "exponente de la unión"), "n_miller": ("n", "", "exponente de Miller"),
    "fraccion_idss": ("I_D/I_DSS", "", "en vez de I_D"), "tol": ("Error", "", "admitido: 0.05 es un 5 %"), "factor": ("Factor", "", "por cuánto se multiplica"),
    # geometría
    "w": ("W", "µm", "ancho"), "l": ("L", "µm", "longitud"), "we": ("W_E", "µm", "anchura del emisor"), "wb": ("W_B", "µm", "anchura de la base"), "wc": ("W_C", "µm", "anchura del colector"), "wn": ("W_n", "µm", "ancho del nMOS"),
    "wp": ("W_p", "µm", "ancho del pMOS"), "ln": ("L_n", "µm", "longitud del nMOS"), "lp": ("L_p", "µm", "longitud del pMOS"), "le": ("L_E", "µm", "difusión en el emisor"), "lb": ("L_B", "µm", "difusión en la base"),
    "lc": ("L_C", "µm", "difusión en el colector"), "largo": ("L", "µm", "largo"), "ancho": ("W", "µm", "ancho"), "espesor": ("t", "µm", "espesor"), "tox": ("t_ox", "nm", "espesor del óxido"), "xp": ("x_p", "µm", "borde en el lado p"),
    "xn": ("x_n", "µm", "borde en el lado n"), "x": ("x", "µm", "posiciones de la tabla", "list"), "a": ("a", "Å", "parámetro de red"), "area": ("A", "cm²", "área"), "ae": ("A_E", "cm²", "área del emisor"), "seccion": ("A", "cm²", "sección"),
    "ancho_neutro": ("W", "µm", "zona neutra, para calcular τ_F"), "l_difusion": ("L", "µm", "longitud de difusión"), "h": ("h", "", "índice de Miller", "int"),
    # tablas y elecciones
    "tabla": ("Medidas", "", "tensión inversa : capacidad", "pairs"), "dopado": ("Dopado", "", "x en m : N en m⁻³, negativo en el lado p"), "puntos": ("Puntos", "", "de la curva", "int"), "ventana": ("Ventana", "", "puntos de cada ajuste", "int"),
    "tipo": ("Tipo", "", "", "n:n", "p:p"), "material": ("Material", "", "", "Si:Silicio", "Ge:Germanio", "GaAs:GaAs"), "polaridad": ("Transistor", "", "", "NPN:NPN", "PNP:PNP"), "varshni": ("E_g(T)", "", "Varshni", "bool"),
    "ionizada": ("Movilidad", "", "con impurezas ionizadas", "bool"), "regla_60mv": ("Regla", "", "60 mV por década", "bool"), "despreciar_uno": ("Aproximar", "", "despreciar el −1", "bool"),
    "modo": ("Región", "", "", "largo:Larga", "corto:Corta"), "perfil": ("Perfil", "", "", "abrupta:Abrupta", "gradual:Gradual lineal"), "red": ("Red", "", "", "sc:Cúbica simple", "bcc:Centrada (bcc)", "fcc:Caras centradas (fcc)", "diamante:Diamante"),
    "cambio": ("Cambia", "", "", "area:El área", "dopado:El dopado", "espesor:El espesor"), "a_igual": ("A igual", "", "", "tension:Tensión", "corriente:Corriente"),
    "topologia": ("Polarización", "", "", "base_fija:Base fija", "realimentacion:Realimentación de colector", "divisor:Divisor"), "config": ("Etapa", "", "", "ec:Emisor común", "cc:Colector común", "bc:Base común"),
    "entrada": ("Entrada", "", "", "puerta:Puerta", "fuente:Fuente"), "salida": ("Salida", "", "", "drenador:Drenador", "fuente:Fuente"), "carga": ("Carga", "", "", "resistiva:Resistiva", "saturada:nMOS saturado", "cmos:CMOS"),
    "tipo_g": ("Puerta", "", "", "n:n⁺", "p:p⁺"), "tipo_b": ("Sustrato", "", "", "p:p", "n:n"), "anchuras": ("Anchuras", "", "", "efectivas:Efectivas", "metalurgicas:Metalúrgicas"), "serie": ("Serie", "", "", "E12:E12", "E24:E24"),
    "modelo": ("Modelo", "", "", "diodo:Diodo", "bjt:BJT", "mos:MOSFET"), "portador": ("Portador", "", "", "p:Huecos", "n:Electrones"),
    # el mismo nombre en otra calculadora
    "portadores.modelo": ("n_i(T)", "", "", "practica:Valor de tabla", "nc_nv:N_c y N_v"), "cristal.k": ("k", "", "índice de Miller", "int"), "cristal.l": ("l", "", "índice de Miller", "int"),
    "exceso-portadores.t": ("t", "s", "tiempo tras apagar"), "fotorresistencia.t": ("t", "s", "tiempo tras apagar"), "barra.t": ("t", "µm", "espesor"), "hall.t": ("t", "mm", "espesor"), "hall.w": ("w", "mm", "anchura, para comprobar"),
    "barra.n": ("N", "cm⁻³", "portadores, para μ"), "arrastre-difusion.n": ("n", "cm⁻³", "electrones"), "arrastre-difusion.p": ("p", "cm⁻³", "huecos"), "transporte.p": ("p", "cm⁻³", "huecos"), "transporte.v": ("v", "cm/s", "velocidad"),
    "barra-iluminada-contactos.a": ("a", "µm", "la barra mide 2a"), "pn.a": ("A", "cm²", "área"), "union-perfil.a": ("a", "cm⁻⁴", "gradiente, si es gradual"), "campo-lineal.puntos": ("E(x)", "", "x en m : E en V/m"),
    "poisson-tramos.puntos": ("x", "=m", "posiciones de la tabla", "list"), "is-diodo.ln": ("L_n", "µm", "difusión de electrones"), "is-diodo.lp": ("L_p", "µm", "difusión de huecos"), "is-diodo.wn": ("W_n", "µm", "zona n, si es corta"),
    "is-diodo.wp": ("W_p", "µm", "zona p, si es corta"), "bjt-base-corta.de": ("D_e", "cm²/s", "electrones en la base"), "bjt-gummel.de": ("D_e", "cm²/s", "electrones en la base"), "diodo-temperatura.i": ("I", "A", "constante"),
    "rectificador.i": ("I_L", "A", "corriente de carga"), "rectificador.tipo": ("Tipo", "", "", "media:Media onda", "completa:Toma media", "puente:Puente"), "recortador.tipo": ("Recorta", "", "", "positivo:Por arriba", "negativo:Por abajo", "doble:Los dos lados"),
    "sujetador.tipo": ("Lleva", "", "", "negativo:El mínimo a la referencia", "positivo:El máximo a la referencia"), "bjt-componentes.tipo": ("Transistor", "", "", "npn:NPN", "pnp:PNP"), "recortador.vp": ("V_p", "V", "pico de la entrada"),
    "sujetador.vp": ("V_p", "V", "pico de la entrada"), "recortador.rd": ("r_d", "Ω", "resistencia del diodo"), "escalado-diodo.rd": ("r_d", "Ω", "resistencia dinámica"), "zener.rs": ("R_S", "Ω", "resistencia serie"),
    "zener-peor-caso.rs": ("R_S", "Ω", "si ya está elegida"), "zener-diseno.v": ("V_I", "V", "alimentación"), "jfet.rs": ("R_S", "Ω", "resistencia de fuente"), "jfet-fuente-corriente.rs": ("R_S", "Ω", "resistencia de fuente"),
    "mos-q-rs.rs": ("R_S", "Ω", "resistencia de fuente"), "mos-diseno.rs": ("R_S", "Ω", "resistencia de fuente"), "etapa-mos.rs": ("R_S", "Ω", "resistencia de fuente"), "jfet-diseno.vd": ("V_D", "V", "tensión de drenador deseada"),
    "bjt-polarizacion.rb": ("R_B", "Ω", "R_B, R_F o R_1, según la polarización"), "bjt-polarizacion.r2": ("R_2", "Ω", "solo con divisor"), "bjt-diseno.k": ("I_2/I_B", "", "criterio del divisor"), "bjt-configuraciones.re": ("R_E", "Ω", "parte sin desacoplar"),
    "estabilidad-termica.vth": ("V_th", "V", "Thévenin de la base"), "mos-q-rs.vt": ("V_T", "V", "umbral"), "mos-diseno.vt": ("V_T", "V", "umbral"), "mos-ron.vt": ("V_T", "V", "umbral"), "mos-subumbral.vt": ("V_T", "V", "umbral"),
    "mos-lineal.vt": ("V_T", "V", "umbral"), "mos-canal.vt": ("V_T", "V", "umbral"), "margen-mos.vt": ("V_T", "V", "umbral"), "mos-subumbral.n": ("n", "", "factor de pendiente"), "mos-punto.c": ("C", "F/cm²", "capacidad, en vez de φ_s"),
    "mos-vaciamiento.v": ("V_GB", "V", "puerta-sustrato"), "mos-vaciamiento.eps_s": ("ε_r", "", "permitividad relativa"), "inversor-mos.kp": ("K_p", "=A/V²", "I_D = K_p·(V_SG − |V_Tp|)²"), "inversor-cmos-tp.tp": ("t_p", "s", "retardo medio deseado"),
    "bjt-gummel.wb": ("W_B", "µm", "anchura de la base"), "difusion-minoritarios.ancho": ("W", "µm", "anchura, si es corta"), "parasitas.cpi": ("C_π", "F", "o C_gs"), "parasitas.cmu": ("C_μ", "F", "o C_gd"), "is-diodo.v": ("V", "V", "para I y r_d"),
}

RESULTS: dict[str, tuple[str, str, str]] = {
    # punto de trabajo
    "VB": ("V_B", "V", "base"), "VE": ("V_E", "V", "emisor"), "VC": ("V_C", "V", "colector"), "VCE": ("V_CE", "V", "colector-emisor"), "IC": ("I_C", "A", "colector"), "IE": ("I_E", "A", "emisor"), "IB": ("I_B", "A", "base"),
    "Ie": ("I_E", "A", "emisor"), "I2": ("I_2", "A", "por el divisor"), "recta_VCE0": ("Corte de la recta", "V", "V_CE con I_C = 0"), "recta_IC0": ("Corte de la recta", "A", "I_C con V_CE = 0"),
    "estabilidad_beta": ("(ΔI_C/I_C)/(Δβ/β)", "", "1: I_C sigue a β; 0: no depende de β"), "region": ("Región", "", ""), "estado": ("Estado", "", ""), "topologia": ("Polarización", "", ""),
    "VG": ("V_G", "V", "puerta"), "VGS": ("V_GS", "V", "puerta-fuente"), "Vgs": ("V_GS", "V", "puerta-fuente"), "VDS": ("V_DS", "V", "drenador-fuente"), "ID": ("I_D", "A", "drenador"), "VGSQ": ("V_GSQ", "V", "reposo"),
    "VDSQ": ("V_DSQ", "V", "reposo"), "Vov": ("V_OV", "V", "V_GS − V_TH"), "I_fuente": ("I_DD", "A", "la que da la fuente"), "raices": ("Las dos raíces", "", ""), "descartada": ("Raíz descartada", "", ""), "saturacion": ("En saturación", "", ""),
    "Q_Vd": ("V_D", "V", "punto Q del diodo"), "Q_Id": ("I_D", "A", "punto Q del diodo"), "Id": ("I_D", "A", "corriente del diodo"), "limita": ("Limita", "", "lo que recorta antes"), "puntos": ("Recta de carga en alterna", "", "V y A"),
    "RE": ("R_E", "Ω", ""), "RC": ("R_C", "Ω", ""), "R1": ("R_1", "Ω", "a la alimentación"), "R2": ("R_2", "Ω", "a masa"), "RG1": ("R_G1", "Ω", "a la alimentación"), "RG2": ("R_G2", "Ω", "a masa"), "RB_RA": ("R_G2/R_G1", "", ""),
    "RS": ("R_S", "Ω", ""), "RD": ("R_D", "Ω", ""), "analisis": ("Comprobado con el divisor real", "", "V y A"), "K": ("K", "A/V²", ""), "Kn": ("K_n", "A/V²", ""), "Kp": ("K_p", "A/V²", ""),
    # pequeña señal
    "gm": ("g_m", "S", "transconductancia"), "gmb": ("g_mb", "S", "por el sustrato"), "gds": ("g_ds", "S", "conductancia del canal"), "rpi": ("r_π", "Ω", "entrada del transistor"), "r_pi": ("r_π", "Ω", "entrada del transistor"),
    "re": ("r_e", "Ω", "modelo T"), "ro": ("r_o", "Ω", "salida del transistor"), "rd": ("r_d", "Ω", "resistencia dinámica"), "g": ("g", "S", "pendiente en Q"), "alfa": ("α", "", "I_C/I_E"), "beta": ("β", "", "I_C/I_B"), "eta": ("g_mb/g_m", "", ""),
    "Av": ("A_v", "V/V", "salida entre entrada"), "Avo": ("A_vo", "V/V", "sin carga"), "Avs": ("A_vs", "V/V", "desde la fuente de señal"), "Av0": ("A_v0", "V/V", "sin carga"), "Gv": ("G_v", "V/V", "salida entre base"), "Gvs": ("G_vs", "V/V", "desde la fuente de señal"),
    "Gv_RE1_cero": ("G_v con R_E1 = 0", "V/V", "todo desacoplado"), "Gv_RE1_infinito": ("G_v con R_E1 grande", "V/V", "−R_C∥R_L/R_E1"), "Gv_x": ("G_v conseguida", "V/V", ""), "Gv_min": ("G_v menor", "V/V", "nada desacoplado"),
    "Gv_max": ("G_v mayor", "V/V", "todo desacoplado"), "alcanzable": ("Se puede conseguir", "", ""), "Av0_A": ("A_v en A", "V/V", "desacopla solo R_S2"), "Av0_B": ("A_v en B", "V/V", "desacopla toda R_S"), "A0": ("A_0", "V/V", "frecuencias medias"),
    "Rin": ("R_in", "Ω", "entrada"), "Rin_base": ("R_in", "Ω", "por la base"), "Rout": ("R_out", "Ω", "salida"), "Rout_seguidor": ("R_out", "Ω", "como seguidor, 1/g_m"), "Ron": ("R_on", "Ω", "canal en tríodo"), "Ron_motor": ("R_on simulada", "Ω", "con el transistor completo"),
    "gm_motor": ("g_m simulada", "S", ""), "gmb_motor": ("g_mb simulada", "S", ""), "equivalencias": ("Equivalencias del modelo", "", ""), "tipo": ("Tipo", "", ""), "inversion_de_fase": ("Invierte la fase", "", ""), "terminal_comun": ("Terminal común", "", ""),
    "gm_cambia": ("Cambia g_m", "", ""), "Q_cambia": ("Cambia el punto Q", "", ""), "explicacion": ("Por qué", "", ""), "config": ("Etapa", "", ""), "curva": ("Curva", "", ""), "modelo": ("Modelo", "", ""),
    "R_ac": ("R_ac", "Ω", "la que ve la señal"), "dic_corte": ("Δi_C hasta el corte", "A", ""), "dic_sat": ("Δi_C hasta la saturación", "A", ""), "V_corte": ("V_CE en el corte", "V", ""), "I_sat": ("I_C en la saturación", "A", ""),
    "dID_corte": ("Δi_D hasta el corte", "A", ""), "dID_triodo_exacto": ("Δi_D hasta el tríodo", "A", "exacto"), "dID_triodo_aprox": ("Δi_D hasta el tríodo", "A", "aproximado"), "Vo_pico": ("Salida máxima", "V", "pico, sin recortar"), "Vo_pp": ("Salida máxima", "V", "pico a pico"),
    "margen_pos": ("Margen por arriba", "V", ""), "margen_neg": ("Margen por abajo", "V", ""), "tol": ("Error admitido", "", ""), "simetrico": ("Margen simétrico", "", ""),
    # frecuencia
    "fL": ("f_L", "Hz", "constantes de tiempo"), "fH": ("f_H", "Hz", ""), "fL_exacta": ("f_L exacta", "Hz", "circuito completo"), "fH_exacta": ("f_H exacta", "Hz", "circuito completo"), "fH_miller": ("f_H por Miller", "Hz", ""), "fH_ctc": ("f_H por constantes de tiempo", "Hz", ""),
    "fT": ("f_T", "Hz", "ganancia de corriente 1"), "GBW": ("GBW", "Hz", "ganancia por ancho de banda"), "ancho_banda": ("Ancho de banda", "Hz", ""), "tau_C1": ("τ de C_1", "s", ""), "tau_C2": ("τ de C_2", "s", ""), "tau_CE": ("τ de C_E", "s", ""),
    "miller": ("Factor de Miller", "", "1 + g_m·R'_L"), "Cin": ("C_in", "F", "con efecto Miller"), "C_miller": ("C de Miller", "F", "C_μ vista en la entrada"), "error_fL": ("Error de f_L", "%", "frente a la exacta"), "error_fH": ("Error de f_H", "%", "frente a la exacta"),
    "error_miller": ("Error de Miller", "%", "frente a la exacta"), "error_ctc": ("Error de las constantes de tiempo", "%", "frente a la exacta"),
    # portadores y transporte
    "ni": ("n_i", "m⁻³", "intrínseca"), "n": ("n", "m⁻³", "electrones"), "p": ("p", "m⁻³", "huecos"), "n0": ("n_0", "m⁻³", "electrones en equilibrio"), "p0": ("p_0", "m⁻³", "huecos en equilibrio"), "N": ("N", "m⁻³", "dopado"), "Nd_ion": ("N_D⁺", "m⁻³", "donadores ionizados"),
    "Na_ion": ("N_A⁻", "m⁻³", "aceptores ionizados"), "ni1": ("n_i(T₁)", "m⁻³", ""), "ni2": ("n_i(T₂)", "m⁻³", ""), "razon": ("Razón", "", ""), "T_intrinseco": ("T intrínseca", "K", "n_i alcanza al dopado"), "dobla_cada": ("n_i se duplica cada", "K", "cerca de T₁"), "varshni": ("Con Varshni", "", ""),
    "exceso": ("Δn", "m⁻³", "exceso en régimen"), "exceso_t": ("Δn(t)", "m⁻³", "exceso tras apagar"), "n_t": ("n(t)", "m⁻³", "electrones tras apagar"), "p_t": ("p(t)", "m⁻³", "huecos tras apagar"), "baja_inyeccion": ("Baja inyección", "", ""),
    "n_boltzmann": ("n con Boltzmann", "m⁻³", ""), "p_boltzmann": ("p con Boltzmann", "m⁻³", ""), "EF_Ei": ("E_F − E_i", "eV", ""), "EC_EF": ("E_C − E_F", "eV", ""), "EF_EV": ("E_F − E_V", "eV", ""), "EC_EF_boltzmann": ("E_C − E_F con Boltzmann", "eV", ""),
    "error_boltzmann_eV": ("Error de Boltzmann", "eV", ""), "kT": ("kT", "eV", ""), "degenerado": ("Degenerado", "", ""), "aproximacion_valida": ("Vale n ≈ N", "", ""), "error_aproximacion": ("Error de n ≈ N", "%", ""), "cota_minoritarios": ("Peso de los minoritarios", "", "en la conductividad"),
    "avisos": ("Avisos", "", ""), "material": ("Material", "", ""), "modelo_ni": ("Modelo de n_i", "", ""), "modelo_movilidad": ("Modelo de movilidad", "", ""), "rho": ("ρ", "Ω·m", "resistividad"), "sigma": ("σ", "S/m", "conductividad"), "phi": ("φ", "V", "respecto al nivel intrínseco"),
    "mu": ("μ", "m²/V·s", "movilidad"), "mu_n": ("μ_n", "m²/V·s", "electrones"), "mu_p": ("μ_p", "m²/V·s", "huecos"), "mu_H": ("μ_H", "m²/V·s", "movilidad Hall"), "R": ("R", "Ω", ""), "R_cuadrado": ("R por cuadrado", "Ω", ""), "cuadrados": ("Cuadrados", "", "largo entre ancho"),
    "d_hkl": ("d_hkl", "m", "entre planos"), "densidad_superficial": ("Densidad del plano", "m⁻²", "átomos"), "densidad_volumen": ("Densidad", "m⁻³", "átomos"), "atomos_celda": ("Átomos por celda", "", ""), "contado": ("Densidad contada", "m⁻²", "átomos contados uno a uno"),
    "V_T": ("kT/q", "V", ""), "VT": ("kT/q", "V", ""), "D": ("D", "m²/s", "Einstein"), "Dn": ("D_n", "m²/s", "Einstein"), "Dp": ("D_p", "m²/s", "Einstein"), "Jn": ("J_n", "A/m²", "electrones"), "Jp": ("J_p", "A/m²", "huecos"), "J": ("J", "A/m²", "total"), "J_dif": ("J de difusión", "A/m²", ""),
    "E_equilibrio_n": ("E de equilibrio", "V/m", "anula J_n"), "E_eq": ("E de equilibrio", "V/m", "anula la corriente"), "E_v": ("E", "V/m", "para esa velocidad"), "R_H": ("R_H", "m³/C", "coeficiente Hall"), "concentracion": ("Portadores", "m⁻³", ""),
    "polaridad": ("Transistor", "", ""), "VH_reconstruida": ("V_H recalculada", "V", "comprobación"), "L": ("L", "m", "longitud de difusión"), "perfil": ("Perfil", "", ""), "carga_exceso": ("Exceso por área", "m⁻²", "portadores"), "modo": ("Región", "", ""),
    "exceso_centro": ("Δn en el centro", "m⁻³", ""), "exceso_izq": ("Δn a la izquierda", "m⁻³", ""), "exceso_der": ("Δn a la derecha", "m⁻³", ""), "exceso_x": ("Δn en las posiciones pedidas", "m⁻³", ""), "R_vol_area": ("Recombina en volumen", "m⁻²s⁻¹", "por área"),
    "R_sup_area": ("Recombina en los contactos", "m⁻²s⁻¹", "por área"), "R_sup_izq_area": ("En el izquierdo", "m⁻²s⁻¹", "por área"), "R_sup_der_area": ("En el derecho", "m⁻²s⁻¹", "por área"), "R_vol": ("Recombina en volumen", "s⁻¹", ""), "R_sup": ("Recombina en los contactos", "s⁻¹", ""),
    "R_sup_izq": ("En el izquierdo", "s⁻¹", ""), "R_sup_der": ("En el derecho", "s⁻¹", ""), "G_total": ("Generación total", "s⁻¹", ""), "tau": ("τ", "s", "vida media"), "R_oscuridad": ("R a oscuras", "Ω", ""), "R_iluminada": ("R iluminada", "Ω", ""), "cociente": ("Cociente", "", ""),
    "R_t": ("R tras apagar", "Ω", ""),
    # unión PN y diodos
    "Vbi": ("V_bi", "V", "potencial de contacto"), "W": ("W", "m", "zona de carga"), "W0": ("W sin polarizar", "m", ""), "W_unilateral": ("W unilateral", "m", "aproximación"), "error_unilateral": ("Error unilateral", "%", ""), "xn": ("x_n", "m", "lado n"), "xp": ("x_p", "m", "lado p"),
    "Emax": ("E_máx", "V/m", "en la unión"), "E_max": ("E_máx", "V/m", "al romper"), "Cj": ("C_j", "F", "capacidad de la unión"), "Cj0": ("C_j0", "F", "sin polarizar"), "m": ("m", "", "exponente de la unión"),
    "extrapolado": ("Extrapolada", "", "por encima de FC·V_bi"), "caida_poisson": ("Caída por Poisson", "V", "comprobación"), "unilateral": ("Unilateral", "", ""), "razon_dopajes": ("Razón de dopados", "", ""), "N_invertido": ("N desde C_j", "m⁻³", "dopado reducido"),
    "phi_n": ("φ_n", "V", "zona n"), "phi_p": ("φ_p", "V", "zona p"), "phi_B": ("φ_B", "V", "potencial de contacto"), "x_no": ("x_no", "m", "lado n"), "x_po": ("x_po", "m", "lado p"), "phi_0": ("φ(0)", "V", "en la unión"), "n_0": ("n(0)", "m⁻³", "en la unión"), "p_0": ("p(0)", "m⁻³", ""),
    "x_i": ("x_i", "m", "donde n = p"), "Q_p": ("Q del lado p", "C/m²", ""), "xd": ("x_d", "m", "vaciamiento"), "dopado_tramos": ("Dopado por tramos", "m⁻³", ""), "E": ("E en las posiciones pedidas", "V/m", ""), "E_extremo": ("E extremo", "V/m", ""), "x_extremo": ("Posición del extremo", "m", ""),
    "delta_phi": ("Δφ", "V", "en el vaciamiento"), "E_borde_n": ("E en el borde n", "V/m", "0 si es neutra"), "phi_b": ("φ_B", "V", "potencial de contacto"), "dphi_qn_p": ("Δφ zona p", "V", "casi neutra"), "dphi_qn_n": ("Δφ zona n", "V", "casi neutra"),
    "dphi_vaciamiento": ("Δφ vaciamiento", "V", ""), "VAB": ("V_AB", "V", "tensión aplicada"), "VBR": ("V_BR", "V", "ruptura"), "VBR_300K": ("V_BR a 300 K", "V", ""), "N_efectivo": ("N", "m⁻³", "del lado menos dopado"), "W_br": ("W al romper", "m", ""), "TC": ("dV_BR/V_BR", "1/K", "coeficiente de temperatura"),
    "M": ("Multiplicación M(V)", "", ""), "I_difusion": ("I de difusión", "A", ""), "I_generacion": ("I de generación", "A", ""), "I_R": ("I_R", "A", "total"), "domina": ("Domina", "", ""), "aviso": ("Aviso", "", ""), "Q": ("Q", "C", "carga almacenada"), "Cd": ("C_d", "F", "difusión"),
    "tauF": ("τ_F", "s", "tránsito"), "regimen": ("Región", "", ""), "IS": ("I_S", "A", "saturación"), "regimen_p": ("Lado p", "", ""), "regimen_n": ("Lado n", "", ""), "I": ("I", "A", ""), "fraccion_electrones": ("Parte de los electrones", "%", "de I_S"), "Ln": ("L_n", "m", "electrones"), "Lp": ("L_p", "m", "huecos"),
    "pendiente": ("Pendiente de 1/C²", "F⁻²/V", ""), "corte": ("1/C² en V = 0", "F⁻²", ""), "r2": ("r²", "", "bondad del ajuste"), "residuos": ("Residuos", "F⁻²", ""), "residuo_relativo_max": ("Residuo mayor", "%", ""), "uniforme": ("Dopado uniforme", "", ""),
    "sigma_N": ("σ de N", "m⁻³", ""), "ventana": ("Puntos por ajuste", "", ""), "I_relativa": ("I nueva/I anterior", "", ""), "tau_relativa": ("τ nueva/τ anterior", "", ""), "I0": ("I_0", "A", ""), "Vgamma": ("V_γ", "V", "modelo lineal"), "Rf": ("R_f", "Ω", "modelo lineal"),
    "Iz": ("I_Z", "A", "zéner"), "Pz": ("P_Z", "W", "zéner"), "reg_linea": ("ΔV_O/ΔV_I", "V/V", "regulación de línea"), "reg_carga": ("ΔV_O/ΔI_L", "Ω", "regulación de carga"), "en_rango": ("Regula", "", "I_Z dentro de sus límites"), "IL_max": ("I_L máxima", "A", "sin dejar de regular"),
    "V_min": ("V_I mínima", "V", "para regular"), "V_max": ("V_I máxima", "V", "sin pasar I_Z,máx"), "Vo": ("V_O", "V", "salida"), "umbral_ruptura": ("V_S para romper", "V", ""), "umbral_directa": ("V_S para conducir en directa", "V", ""), "Rs_max": ("R_S máxima", "Ω", "para seguir en ruptura"),
    "Rs_min": ("R_S mínima", "Ω", "por potencia"), "Rs": ("R_S", "Ω", "elegida"), "viable": ("Hay R_S válida", "", ""), "esquinas": ("Las cuatro esquinas", "", ""), "rizado": ("Rizado", "V", "pico a pico"), "IZmax": ("I_Z,máx", "A", "P_Z,máx/V_Z"), "Vp": ("V_p", "V", "pico"),
    "Vdc": ("V_DC", "V", "media"), "Id_pico": ("I_D de pico", "A", "por diodo"), "umbral_pos": ("Recorta por encima de", "V", ""), "umbral_neg": ("Recorta por debajo de", "V", ""), "tramos": ("Tramos de la transferencia", "V", ""), "valores": ("Entrada y salida", "V", ""), "Vo_max": ("V_O máxima", "V", ""),
    "Vo_min": ("V_O mínima", "V", ""), "fraccion_recortada": ("Tiempo recortado", "%", "del periodo"), "Vc": ("V_C", "V", "condensador"), "nivel": ("Nivel fijado", "V", ""), "desplazamiento": ("Desplazamiento", "V", ""), "media": ("Media", "V", "de la salida"),
    "R_normalizada": ("R comercial", "Ω", "la de encima"), "R_inferior": ("R comercial", "Ω", "la de debajo"), "IF_real": ("I_F simulada", "A", "con la comercial"), "IF_lineal": ("I_F", "A", "con la comercial, V_F fija"), "P_R": ("P en R", "W", ""), "P_LED": ("P en el LED", "W", ""),
    "potencia_resistencia_comercial": ("Potencia comercial", "", "de R"), "VD1": ("V_D(T₁)", "V", ""), "VD2": ("V_D(T₂)", "V", ""), "dV_dT": ("ΔV_D/ΔT", "V/K", "entre T₁ y T₂"), "dV_dT_T1": ("dV_D/dT", "V/K", "en T₁"), "Is2": ("I_S(T₂)", "A", ""), "regla_2mV": ("Cumple −2 mV/K", "", "aproximadamente"),
    "mV_por_K": ("ΔV_D/ΔT", "mV/K", ""), "T_duplica_IS": ("I_S se duplica cada", "K", ""), "regla_5K": ("Cumple «5 °C»", "", "aproximadamente"), "aviso_regla": ("Sobre la regla", "", ""), "r": ("r", "Ω", "resistencia en Q"),
    # física del BJT y del MOS
    "S": ("S", "", "ΔI_C/ΔI_CBO"), "SV": ("S_V", "S", "ΔI_C/ΔV_BE"), "dICBO": ("ΔI_CBO", "A", ""), "ICBO2": ("I_CBO(T₂)", "A", ""), "dVBE": ("ΔV_BE", "V", ""), "dIC": ("ΔI_C", "A", ""), "IC1": ("I_C antes", "A", ""), "IC2": ("I_C después", "A", ""),
    "p_oE": ("p_o del emisor", "m⁻³", "huecos en equilibrio"), "n_oB": ("n_o de la base", "m⁻³", "electrones en equilibrio"), "p_oC": ("p_o del colector", "m⁻³", "huecos en equilibrio"), "p_E": ("p′ en el emisor", "m⁻³", "exceso en el borde"), "n_B0": ("n′ en la base", "m⁻³", "borde del emisor"),
    "n_BW": ("n′ en la base", "m⁻³", "borde del colector"), "p_C": ("p′ en el colector", "m⁻³", "exceso en el borde"), "delta_E": ("δ_E", "", "defecto del emisor"), "delta_B": ("δ_B", "", "defecto de la base"), "beta_F": ("β_F", "", ""), "NDE_para_beta": ("N_DE para esa β", "m⁻³", ""),
    "NAB_para_beta": ("N_AB para esa β", "m⁻³", ""), "gamma": ("γ", "√V", "efecto cuerpo"), "alfa_T": ("α_T", "", "transporte en la base"), "I_C0": ("I_C0", "A/m²", "emisor abierto, unión inversa"),     "I_CBO_EM": ("I_CBO", "A/m²", "Ebers-Moll"), "J_iny_B": ("J inyectada en la base", "A/m²", ""), "J_iny_E": ("J inyectada en el emisor", "A/m²", ""), "J_col_B": ("J recogida", "A/m²", ""), "J_E": ("J_E", "A/m²", ""), "J_B": ("J_B", "A/m²", ""),
    "J_C": ("J_C", "A/m²", ""), "NAB": ("N_AB", "m⁻³", "base"), "NDE": ("N_DE", "m⁻³", "emisor"), "wB_eff": ("w_B", "m", "base efectiva"), "wE_eff": ("w_E", "m", "emisor efectivo"), "xpB_BE": ("x_p en la base", "m", "unión de emisor"), "xnE_BE": ("x_n en el emisor", "m", ""),
    "xpB_BC": ("x_p en la base", "m", "unión de colector"), "iteraciones": ("Iteraciones", "", ""), "x": ("x", "", "parte de R_E sin desacoplar"),
    "Vt": ("V_T", "V", "umbral"), "Vt0": ("V_T0", "V", "umbral con V_SB = 0"), "dVt": ("ΔV_T", "V", "por el sustrato"), "phiF": ("φ_F", "V", ""), "phi_F": ("φ_F", "V", ""), "Cox": ("C_ox", "F/m²", "óxido"), "VFB": ("V_FB", "V", "banda plana"), "xd_max": ("x_d máximo", "m", "en el umbral"),
    "Qd_max": ("|Q_d| máxima", "C/m²", "en el umbral"), "Cmin": ("C mínima", "F/m²", ""), "Es_umbral": ("E en el silicio", "V/m", "en el umbral"), "Vgb": ("V_GB", "V", "para esa carga de inversión"), "phi_s": ("φ_s", "V", "superficie"), "phis": ("φ_s", "V", "superficie"), "C": ("C", "F/m²", "total"),
    "Eox": ("E en el óxido", "V/m", ""), "Es": ("E en el silicio", "V/m", "superficie"), "Q_max": ("|Q_d| máxima", "C/m²", ""), "phi_g": ("φ_G", "V", "puerta"), "dVFB_Qox": ("ΔV_FB", "V", "por la carga del óxido"), "Qn0": ("|Q_n(0)|", "C/m²", "en la fuente"), "QnL": ("|Q_n(L)|", "C/m²", "en el drenador"),
    "v0": ("v(0)", "m/s", "en la fuente"), "vL": ("v(L)", "m/s", "en el drenador"), "v_media": ("v media", "m/s", ""), "qN0": ("Q_n(0)", "C/m²", "con su signo"), "qNL": ("Q_n(L)", "C/m²", "con su signo"),     "gm_ID": ("g_m/I_D", "1/V", "eficiencia"), "decadas_bajo_Vt": ("Décadas bajo el umbral", "", ""), "P": ("P", "W", ""), "VDS_sat": ("V_DS mínima", "V", "para saturar"), "VDS_lim": ("V_DS máxima", "V", ""), "UE_min": ("Entrada mínima", "V", ""), "UE_max": ("Entrada máxima", "V", ""),
    "P_D": ("P en el diodo", "W", ""), "P_RS": ("P en R_S", "W", ""), "P_J_max": ("P en el JFET", "W", "en el límite"),
    # inversores y térmica
    "carga": ("Carga", "", ""), "VOH": ("V_OH", "V", ""), "VOL": ("V_OL", "V", ""), "VM": ("V_M", "V", "conmutación"), "VIL": ("V_IL", "V", "pendiente −1"), "VIH": ("V_IH", "V", "pendiente −1"), "NML": ("NM_L", "V", "margen bajo"), "NMH": ("NM_H", "V", "margen alto"),
    "VIL_lineal": ("V_IL lineal", "V", "tangente en V_M"), "VIH_lineal": ("V_IH lineal", "V", "tangente en V_M"), "NML_lineal": ("NM_L lineal", "V", ""), "NMH_lineal": ("NM_H lineal", "V", ""), "ganancia_max": ("Ganancia máxima", "V/V", "en módulo"), "ganancia_vm": ("Ganancia en V_M", "V/V", "en módulo"),
    "v_ganancia_max": ("Entrada de ganancia máxima", "V", ""), "regenera": ("Regenera", "", "la ganancia pasa de 1"), "ganancia_infinita": ("Ganancia infinita", "", "λ = 0"), "vo_indeterminada_en_vm": ("Salida indeterminada en V_M", "", "λ = 0"), "regiones": ("Regiones de los transistores", "", ""),
    "Wp_Wn": ("W_p/W_n", "", ""), "Wn": ("W_n", "m", ""), "Wp": ("W_p", "m", ""), "tPHL": ("t_PHL", "s", "bajada"), "tPLH": ("t_PLH", "s", "subida"), "E_almacenada": ("Energía en C_L", "J", ""), "E_ciclo": ("Energía por ciclo", "J", "de la fuente"),
    "Tj": ("T_j", "°C", "unión"), "Pmax": ("P máxima", "W", "sin pasar T_j,máx"), "Rth_total": ("R_θ total", "K/W", ""), "temperaturas": ("Temperaturas", "°C", ""), "margen": ("Margen", "K", "hasta T_j,máx"), "foster_equivalente": ("Foster equivalente", "", "R_i en K/W y τ_i en s"),
    "Rth_total_cauer": ("R_θ total", "K/W", "Cauer"), "Tj_regimen": ("T_j en régimen", "°C", ""), "Zth_tp": ("Z_θ(t_p)", "K/W", "pulso único"), "Tj_pulso": ("T_j al acabar el pulso", "°C", ""), "Zth_periodica": ("Z_θ periódica", "K/W", ""), "Tj_pico": ("T_j de pico", "°C", "pulsos repetidos"),
    "ciclo": ("Ciclo de trabajo", "%", ""), "margen_pulso": ("Margen con pulsos", "K", ""),
    # columnas de las tablas
    "V_R": ("V_R", "V", ""), "s_b": ("Error de la pendiente", "F⁻²/V", ""), "esquina": ("Esquina", "", ""), "Vin": ("V_I", "V", ""), "RL": ("R_L", "Ω", ""), "regula": ("Regula", "", ""),
    "potencia_ok": ("Potencia admisible", "", ""), "valida": ("Vale", "", ""), "vin": ("v_I", "V", ""), "vo": ("v_O", "V", ""), "excitador": ("Excitador", "", ""),
    # el mismo nombre en otra calculadora
    "campo-lineal.Cj": ("C_j", "F/m²", "por área"), "mos-punto.Cj": ("C_d", "F/m²", "vaciamiento"), "mos-punto.p_0": ("p(0)", "m⁻³", "en la superficie"), "mos-punto.region": ("Estado", "", ""), "zener-peor-caso.rizado": ("ΔV_O/ΔV_I", "V/V", "rechazo del rizado"),
    "mos-subumbral.S": ("S", "V/década", "pendiente subumbral"), "diodo-ajuste.m": ("n", "", "factor de idealidad"), "bjt-gummel.r": ("N_DE/N_AB", "", ""), "vfb.phi_b": ("φ_B", "V", "sustrato"), "bjt-componentes.gamma": ("γ", "", "eficiencia del emisor"),
    "portadores.razon": ("Mayoritarios/n_i", "", ""), "ni-temperatura.razon": ("n_i(T₂)/n_i(T₁)", "", ""), "inversor-energia.P": ("P dinámica", "W", ""), "fotorresistencia.cociente": ("R a oscuras/iluminada", "", ""), "desacoplo-mos.cociente": ("A_v en A/A_v en B", "", ""),
    "is-diodo.I": ("I", "A", "a esa tensión"), "is-diodo.rd": ("r_d", "Ω", "a esa tensión"), "jfet-fuente-corriente.P_R": ("P en R", "W", ""), "difusion-minoritarios.perfil": ("Perfil del exceso", "", ""), "cv-dopaje.perfil": ("Perfil de dopado", "", ""),
    "cv-perfil.perfil": ("Perfil de dopado", "", ""), "cv-perfil.N": ("N", "m⁻³", ""), "union-perfil.perfil": ("Perfil", "", ""), "potenciometro-emisor.curva": ("G_v según x", "", ""), "inversor-mos.curva": ("Transferencia", "V", "entrada y salida"),
}

#: Columnas de las tablas cuyas filas no llevan nombres. Una columna ``@dato`` se rellena con ese dato de entrada.
TABLES: dict[str, tuple[tuple[str, str], ...]] = {
    "barra-iluminada-contactos.exceso_x": (("@x", "m"), ("Δn", "m⁻³")), "difusion-minoritarios.perfil": (("x", "m"), ("Δn", "m⁻³")), "campo-lineal.dopado_tramos": (("Tramo", ""), ("N", "m⁻³")),
    "poisson-tramos.E": (("@puntos", "m"), ("E", "V/m")), "ruptura.M": (("V", "V"), ("M", "")), "cv-dopaje.residuos": (("Medida", ""), ("Residuo", "F⁻²")),
    "recortador.tramos": (("Tramo", ""), ("desde", "V"), ("hasta", "V")), "recortador.valores": (("v_I", "V"), ("v_O", "V")), "potenciometro-emisor.curva": (("x", ""), ("G_v", "V/V")),
    "margen-bjt.puntos": (("Punto", ""), ("V_CE", "V"), ("I_C", "A")), "margen-mos.puntos": (("Punto", ""), ("V_DS", "V"), ("I_D", "A")), "inversor-mos.curva": (("v_I", "V"), ("v_O", "V")),
    "red-termica.temperaturas": (("Etapa", ""), ("T", "°C")), "red-termica.foster_equivalente": (("R_i", "K/W"), ("τ_i", "s")),
    "desacoplo-mos.explicacion": (("Magnitud", ""), ("Qué pasa", "")),
}

#: Resultados que repiten, en columnas sueltas, lo que ya está en una tabla de la misma calculadora.
REPEATED = {"resistencia-barra.R_intervalo", "diodo-temperatura.mV_por_K", "bjt-modelos.equivalencias", "cv-perfil.N", "cv-perfil.sigma_N", "cv-perfil.W", "mos-q-rs.descartada"}

__all__ = ["FIELDS", "REPEATED", "RESULTS", "TABLES"]
