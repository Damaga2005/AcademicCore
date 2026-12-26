# SPDX-License-Identifier: MIT
"""Las calculadoras de «Energía y tecnología»: temas, ejemplos con los que se abren y cómo se llama cada dato.

Se lee como ``circuit_tool_analog``. En las unidades, «=» delante quiere decir «tal cual, sin pasarla a otra»."""

from __future__ import annotations

GROUPS = (
    ("Convertidores DC-DC", ("dcdc", "gvd", "estres-indirecto", "aislado", "forward-reset", "buck-entrada-armonico", "carga-potencia-constante")),
    ("Rectificadores e inversores", ("rectificador-linea", "rectificador-3f", "spwm", "armonico-pulsos", "potencia-armonicos")),
    ("Red, transformador y regulador", ("trifasica", "trafo", "trafo-nucleo", "regulador-lineal")),
    ("Magnéticos", ("inductor", "nucleo", "perdidas-magneticos")),
    ("Pérdidas, calor y fiabilidad", ("perdidas-semiconductor", "vias-termicas", "fiabilidad")),
    ("Interferencias (EMC)", ("emc-db", "filtro-emi", "filtro-modo-comun", "acoplamiento")),
    ("Baterías y pilas", ("bateria", "bateria-thevenin", "nernst", "pila-concentracion")),
)

EXAMPLES: dict[str, dict[str, str]] = {
    "dcdc": dict(topologia="buck", vg="12", f="100 kHz", l="47 uH", c="100 uF", r="6", d="0.5"),
    "gvd": dict(topologia="boost", vg="12", d="0.5", l="47 uH", c="100 uF", r="24"),
    "estres-indirecto": dict(v1="12", v2="60"),
    "aislado": dict(topologia="flyback", vg="24", n1="2", n2="1", d="0.4", f="100 kHz", c="100 uF", r="10", lm="100 uH"),
    "forward-reset": dict(v1_min="50", v1_max="100", v2="5", n="2"),
    "buck-entrada-armonico": dict(v1_min="25", v1_max="50", v2="10", po_min="10", po_max="20", n="1"),
    "carga-potencia-constante": dict(p="50", v="12", r="10"),
    "rectificador-linea": dict(fases="1", id_="10", alfa="0", v="230"),
    "rectificador-3f": dict(vll="400", alfa="30", idc="50", lc="1 mH", f="50 Hz"),
    "spwm": dict(topologia="puente_unipolar", vdc="400", ma="0.8", mf="21", f1="50 Hz", l="2 mH", c="20 uF", r="20"),
    "armonico-pulsos": dict(a="12", d="0.25", n="1"),
    "potencia-armonicos": dict(v1="230", armonicos="1 : 10 : 30; 3 : 4 : 0; 5 : 2 : 0", f="50 Hz", fp_objetivo="0.95"),
    "trifasica": dict(conexion="estrella", vlinea="400", ilinea="10", fp="0.9"),
    "trafo": dict(n="10", v1="230", rl="8"),
    "trafo-nucleo": dict(f="50 kHz", ae="1.25e-4", bm="0.1", n="18", forma="seno", al="2000 nH", loc="2 mH", lsc="20 uH"),
    "regulador-lineal": dict(vin="12", vo="5", io="0.5", iq="5 mA", vdo="2", theta_ja="25"),
    "inductor": dict(l="47 uH", ipk="3", ae="52 mm2", bsat="0.3", le="44 mm", mur="2000", irms="2.2"),
    "nucleo": dict(le="44 mm", ae="52 mm2", mur="2000", bsat="0.3", n="20", lg="0.5 mm"),
    "perdidas-magneticos": dict(f="100 kHz", k="3.2", alfa="1.46", beta="2.75", b="0.1", vol="2.3e-6", idc="2", rdc="20 mohm", capas="3", diametro="0.5 mm", porosidad="0.8"),
    "perdidas-semiconductor": dict(id_="10", vds="48", f="100 kHz", d="0.4", di="2", rds25="10 mohm", tj="100", tr_="20 ns", tf="30 ns", qg="30 nC", vgs="10", coss="200 pF", vf="0.5", rd="10 mohm"),
    "vias-termicas": dict(espesor="1.6 mm", area="1 cm2", rho_placa="435 °C·cm/W", d_via="0.3 mm", chapado="35 um", rho_cobre="0.25 °C·cm/W", r_objetivo="25"),
    "fiabilidad": dict(estructura="fuente, (disco1 | disco2)", lambdas="fuente : 100; disco1 : 500; disco2 : 500", t="10000", ea="0.7", tu="328", ts="398"),
    "emc-db": dict(niveles="40; 43; 38", limite="47", f="1 MHz", t="35 um"),
    "filtro-emi": dict(l="10 uH", c="1 uF", f="1 MHz", condensadores="10 uF : 5 mohm : 2 nH; 100 nF : 20 mohm : 1 nH"),
    "filtro-modo-comun": dict(l="1 mH", k="0.99", cy="2.2 nF", cx="100 nF", f="150 kHz", rw="0.05"),
    "acoplamiento": dict(v="5", f="1 MHz", cm="10 pF", cg="50 pF", r="1 kohm", m="100 nH", i="0.1", areas="1; 0.9; 1; 1"),
    "bateria": dict(k="1.2", c_h="100", h="20", i="10", q="100", perfil="10 : 2; 5 : 4", rint="20 mohm", voc_lleno="12.7", voc_vacio="11.8"),
    "bateria-thevenin": dict(q="2.5", r0="30 mohm", r1="20 mohm", c1="1000", perfil="2.5 : 600; 0 : 300; 5 : 60", soc0="1", voc_lleno="4.1", voc_vacio="3.3"),
    "nernst": dict(e0_catodo="0.337", e0_anodo="-0.763", n="2", productos="0.1 : 1", reactivos="1 : 1"),
    "pila-concentracion": dict(c_anodo="0.1", c_catodo="0.5", n="2"),
}

VARIANTS: dict[str, dict[str, dict[str, str]]] = {
    "dcdc": {"topologia=cuk": dict(l2="47 uH", c1="10 uF"), "topologia=sepic": dict(l2="47 uH", c1="10 uF")},
    "aislado": {"topologia=forward": dict(lm="", l="47 uH", n3="2"), **{f"topologia={x}": dict(lm="", l="47 uH") for x in ("pushpull", "medio_puente", "puente")}},
    "rectificador-linea": {"fases=3": dict(v="400")},
    "fiabilidad": {"unidad=1/h": dict(lambdas="fuente : 1e-7; disco1 : 5e-7; disco2 : 5e-7")},
}

TITLES = {
    "dcdc": "Convertidor DC-DC: rizados y modo", "gvd": "Pequeña señal: G_vd(s)", "estres-indirecto": "Esfuerzo del interruptor", "aislado": "Flyback, forward, push-pull y puentes", "forward-reset": "Forward: desmagnetizar el núcleo",
    "buck-entrada-armonico": "Buck: armónicos de la entrada", "carga-potencia-constante": "Carga de potencia constante", "rectificador-linea": "Rectificador: factor de potencia", "rectificador-3f": "Puente trifásico de tiristores", "spwm": "Inversor SPWM",
    "armonico-pulsos": "Armónicos de un tren de pulsos", "potencia-armonicos": "Potencia con armónicos", "trifasica": "Trifásica", "trafo": "Transformador ideal", "trafo-nucleo": "Transformador: espiras y ensayos", "regulador-lineal": "Regulador lineal",
    "inductor": "Diseñar una bobina", "nucleo": "Analizar un núcleo", "perdidas-magneticos": "Pérdidas de núcleo y cobre", "perdidas-semiconductor": "Pérdidas de MOSFET y diodo", "vias-termicas": "Vías térmicas", "fiabilidad": "Fiabilidad y MTBF",
    "emc-db": "Decibelios y blindaje", "filtro-emi": "Filtro LC y condensadores reales", "filtro-modo-comun": "Choque de modo común", "acoplamiento": "Acoplo entre cables", "bateria": "Autonomía y Peukert", "bateria-thevenin": "Batería con R_0 y R_1‖C_1", "nernst": "Ecuación de Nernst",
    "pila-concentracion": "Pila de concentración",
}

_THREE = ("buck:Buck", "boost:Boost", "buckboost:Buck-boost")
FIELDS: dict[str, tuple[str, ...]] = {
    "dcdc.topologia": ("Topología", "", "", *_THREE, "cuk:Ćuk", "sepic:SEPIC"), "gvd.topologia": ("Topología", "", "", *_THREE), "vg": ("V_g", "V", "de entrada"), "f": ("f", "Hz", ""), "dcdc.f": ("f_s", "Hz", "de conmutación"), "aislado.f": ("f_s", "Hz", "de conmutación"),
    "l": ("L", "H", ""), "c": ("C", "F", ""), "r": ("R", "Ω", "la carga"), "d": ("D", "", "ciclo de trabajo"), "vo": ("V_o", "V", "en lugar de D"), "dcdc.rl": ("R_L", "Ω", "de la bobina"), "ron": ("R_on", "Ω", "del interruptor"), "vf": ("V_F", "V", "del diodo"),
    "l2": ("L_2", "H", "Ćuk y SEPIC"), "dcdc.c1": ("C_1", "F", "Ćuk y SEPIC"), "delta_il": ("ΔI_L", "A", "admitido, para hallar L"), "delta_vc": ("ΔV_C", "V", "admitido, para hallar C"), "dcdc.po": ("P_o", "W", "en lugar de R, con V_o"),
    "v1": ("V_1", "V", "de entrada"), "v2": ("V_2", "V", "de salida"), "estres-indirecto.n": ("n", "", "relación N_2/N_1"),
    "aislado.topologia": ("Topología", "", "", "flyback:Flyback", "forward:Forward", "pushpull:Push-pull", "medio_puente:Medio puente", "puente:Puente completo"), "n1": ("N_1", "", "espiras, o relación"), "n2": ("N_2", "", ""), "n3": ("N_3", "", "de desmagnetizar, en el forward"),
    "lm": ("L_m", "H", "magnetizante, en el flyback"), "aislado.l": ("L", "H", "de salida, en los demás"), "ae": ("A_e", "m²", "sección del núcleo"),
    "v1_min": ("V_1 mínima", "V", ""), "v1_max": ("V_1 máxima", "V", ""), "forward-reset.n": ("n", "", "relación N_1/N_2"), "po_min": ("P_o mínima", "W", ""), "po_max": ("P_o máxima", "W", ""), "buck-entrada-armonico.n": ("n", "", "armónico"),
    "p": ("P", "W", ""), "v": ("V", "V", ""), "carga-potencia-constante.r": ("R", "Ω", "en paralelo con ella"),
    "fases": ("Red", "", "", "1:Monofásica", "3:Trifásica"), "id_": ("I_d", "A", "continua, a la salida"), "alfa": ("α", "=°", "ángulo de disparo"), "rectificador-linea.v": ("V", "V", "eficaz; de línea en trifásica"),
    "vll": ("V_LL", "V", "eficaz, entre fases"), "idc": ("I_dc", "A", ""), "lc": ("L_c", "H", "de conmutación, por fase"), "rectificador-3f.f": ("f", "Hz", "de la red"),
    "spwm.topologia": ("Topología", "", "", "medio_puente:Medio puente", "puente_bipolar:Puente, bipolar", "puente_unipolar:Puente, unipolar"), "vdc": ("V_dc", "V", ""), "ma": ("m_a", "", "índice de amplitud, hasta 1"), "mf": ("m_f", "", "f portadora / f_1"), "f1": ("f_1", "Hz", "fundamental"),
    "spwm.l": ("L", "H", "del filtro"), "spwm.c": ("C", "F", "del filtro"), "m_max": ("Hasta m", "", "múltiplos de la portadora"),
    "a": ("A", "=A", "amplitud del pulso"), "n": ("n", "", ""), "armonico-pulsos.n": ("n", "", "armónico"),
    "potencia-armonicos.v1": ("V", "V", "eficaz, sin armónicos"), "armonicos": ("n : I : retraso", "", "orden, A eficaces y grados", "rows"), "fp_objetivo": ("fp buscado", "", "de desplazamiento"), "potencia-armonicos.f": ("f", "Hz", "de la red"),
    "conexion": ("Conexión", "", "", "estrella:Estrella", "triangulo:Triángulo"), "vlinea": ("V de línea", "V", "eficaz"), "ilinea": ("I de línea", "A", "eficaz"), "fp": ("fp", "", "cos φ"),
    "trafo.n": ("n", "", "N_1/N_2"), "trafo.v1": ("V_1", "V", "en el primario"), "trafo.rl": ("R_L", "Ω", "en el secundario"),
    "bm": ("B_m", "=T", "de pico"), "trafo-nucleo.ae": ("A_e", "=m²", "sección del núcleo"), "trafo-nucleo.n": ("N", "", "o la tensión"), "trafo-nucleo.v": ("V", "V", "eficaz, o las espiras"), "forma": ("Onda", "", "", "seno:Seno", "cuadrada:Cuadrada"), "al": ("A_L", "H", "por vuelta²"), "mur": ("μ_r", "", ""), "le": ("l_e", "m", "camino magnético"),
    "lg": ("l_g", "m", "entrehierro"), "loc": ("L en vacío", "H", "secundario abierto"), "lsc": ("L en corto", "H", "secundario en corto"),
    "vin": ("V_in", "V", ""), "regulador-lineal.vo": ("V_o", "V", ""), "io": ("I_o", "A", ""), "iq": ("I_q", "A", "de reposo"), "vdo": ("Dropout", "V", "caída mínima"), "theta_ja": ("θ_JA", "=K/W", ""), "ta": ("T_a", "=°C", "ambiente"), "tjmax": ("T_j máxima", "=°C", ""),
    "ipk": ("I de pico", "A", ""), "bsat": ("B_sat", "=T", ""), "margen": ("Margen", "", "parte de B_sat que se usa"), "irms": ("I eficaz", "A", "para el hilo"), "j": ("J", "=A/mm²", "densidad de corriente"), "ku": ("k_u", "", "ocupación de la ventana"),
    "nucleo.n": ("N", "", "espiras"), "amin": ("A mínima", "m²", "la que satura antes"), "ag": ("A_g", "m²", "del entrehierro"), "dg": ("d_g", "m", "o pierna redonda"),
    "datos": ("f : B : P_v", "", "medidas, para ajustar k, α y β", "rows"), "b": ("B", "=T", "de pico"), "vol": ("Volumen", "=m³", "del núcleo"), "perdidas-magneticos.a": ("a", "m", "radio de un hilo suelto"), "perdidas-magneticos.idc": ("I eficaz", "A", "a esa f"), "rdc": ("R_dc", "Ω", "del devanado"),
    "perdidas-magneticos.k": ("k", "", "de Steinmetz"), "perdidas-magneticos.alfa": ("α", "", "de Steinmetz"), "beta": ("β", "", "de Steinmetz"), "capas": ("Capas", "", "del devanado", "int"), "espesor": ("Espesor", "m", "de la lámina"), "diametro": ("Diámetro", "m", "del hilo"), "porosidad": ("η", "", "parte de la capa que es cobre"),
    "perdidas-semiconductor.id_": ("I_D", "A", "media, conduciendo"), "vds": ("V_DS", "V", "que corta"), "di": ("ΔI", "A", "rizado pico a pico"), "rds25": ("R_DS(on)", "Ω", "a 25 °C"), "tc": ("Coef. térmico", "=1/K", "de R_DS(on)"), "tj": ("T_j", "=°C", ""), "tr_": ("t_r", "s", "de subida"), "tf": ("t_f", "s", "de bajada"),
    "qg": ("Q_g", "C", "de puerta"), "vgs": ("V_GS", "V", "de excitación"), "coss": ("C_oss", "F", ""), "rd": ("R_D", "Ω", "del diodo"), "iavg_diodo": ("I media del diodo", "A", "vacío: la del ciclo"), "irms_diodo": ("I eficaz del diodo", "A", "vacío: la del ciclo"), "qrr": ("Q_rr", "C", "de recuperación"), "vr": ("V_R", "V", "inversa del diodo"),
    "vias-termicas.espesor": ("Grosor", "m", "de la placa"), "area": ("Área", "m²", "bajo el componente"), "rho_placa": ("ρ de la placa", "=°C·m/W", "térmica"), "d_via": ("Ø del taladro", "m", ""), "chapado": ("Chapado", "m", "grosor del cobre"), "rho_cobre": ("ρ del cobre", "=°C·m/W", "térmica"), "r_objetivo": ("R buscada", "=K/W", ""),
    "estructura": ("Sistema", "", "«,» en serie, «|» en paralelo"), "lambdas": ("Pieza : λ", "", "tasa de fallo", "map"), "fiabilidad.t": ("t", "=h", "de servicio"), "ea": ("E_a", "=eV", "de activación, para el ensayo"), "tu": ("T de uso", "=K", ""), "ts": ("T de ensayo", "=K", ""), "unidad": ("λ en", "", "", "FIT:FIT (fallos en 10⁹ h)", "1/h:Fallos por hora"),
    "niveles": ("Niveles", "=dBµV", "separados por ;", "list"), "fases": ("Red", "", "", "1:Monofásica", "3:Trifásica"), "emc-db.fases": ("Fases", "=°", "de cada uno, si son coherentes", "list"), "limite": ("Límite", "=dBµV", "de la norma"), "emc-db.f": ("f", "Hz", "para el blindaje"), "emc-db.t": ("Grosor", "m", "de la lámina"), "sigma": ("σ", "=S/m", ""),
    "rs": ("R_s", "Ω", "del generador"), "filtro-emi.rl": ("R_L", "Ω", "de la carga"), "condensadores": ("C : ESR : ESL", "", "condensadores en paralelo", "rows"), "f_barrido": ("f de la tabla", "Hz", "separadas por ;", "list"),
    "filtro-modo-comun.l": ("L", "H", "de cada devanado"), "filtro-modo-comun.k": ("k", "", "acoplo entre los dos"), "cy": ("C_Y", "F", "de cada línea a tierra"), "cx": ("C_X", "F", "entre líneas"), "rw": ("R_w", "Ω", "de cada devanado"), "filtro-modo-comun.rl": ("R_L", "Ω", "de la carga"),
    "acoplamiento.v": ("V", "V", "del que molesta"), "cm": ("C mutua", "F", "entre los dos"), "cg": ("C a masa", "F", "de la víctima"), "acoplamiento.r": ("R", "Ω", "de la víctima a masa"), "m": ("M", "H", "inductancia mutua"), "acoplamiento.i": ("I", "A", "del que molesta"), "areas": ("Áreas del trenzado", "", "relativas, vuelta a vuelta", "list"), "la": ("L_A", "H", "por área unidad"),
    "bateria.puntos": ("I : t", "", "dos ensayos, en A y h", "pairs"), "bateria.k": ("k", "", "de Peukert"), "c_h": ("C nominal", "=Ah", ""), "h": ("H", "=h", "a las que se da C"), "bateria.i": ("I", "A", "de descarga"), "bateria.perfil": ("I : horas", "", "tramos de descarga", "pairs"), "q": ("Q", "=Ah", "capacidad"),
    "soc0": ("SOC inicial", "", "de 0 a 1"), "dod": ("DoD", "", "parte que se aprovecha"), "rint": ("R interna", "Ω", ""), "voc_lleno": ("V_oc llena", "V", ""), "voc_vacio": ("V_oc vacía", "V", ""),
    "r0": ("R_0", "Ω", ""), "r1": ("R_1", "Ω", ""), "c1": ("C_1", "F", ""), "bateria-thevenin.perfil": ("I : segundos", "", "tramos", "pairs"), "e0": ("E°", "V", ""), "bateria-thevenin.e0": ("E°", "V", "para V_oc por Nernst"), "bateria-thevenin.n": ("n", "", "electrones"), "t": ("T", "=K", ""), "celdas": ("Celdas", "", "en serie"), "v_rc0": ("V_1 inicial", "V", ""),
    "nernst.n": ("n", "", "electrones"), "nernst.q": ("Q", "", "cociente de reacción, o las actividades"), "productos": ("Productos", "", "actividad : coeficiente", "pairs"), "reactivos": ("Reactivos", "", "actividad : coeficiente", "pairs"), "e0_catodo": ("E° del cátodo", "V", "de reducción"), "e0_anodo": ("E° del ánodo", "V", "de reducción"),
    "c_anodo": ("c del ánodo", "=mol/L", ""), "c_catodo": ("c del cátodo", "=mol/L", ""), "pila-concentracion.n": ("n", "", "electrones"), "v_anodo": ("Volumen del ánodo", "=L", "vacío: iguales, de 1 L"), "v_catodo": ("Volumen del cátodo", "=L", ""),
}

RESULTS: dict[str, tuple[str, str, str]] = {
    "D": ("D", "", "ciclo de trabajo"), "M": ("M", "", "V_o/V_g"), "Vo": ("V_o", "V", "en valor absoluto en los inversores"), "Io": ("I_o", "A", ""), "IL": ("⟨i_L⟩", "A", ""), "dIL": ("Δi_L", "A", "pico a pico"), "dVC": ("Δv_C", "V", "pico a pico"), "K": ("K", "", "2L/(R·T)"), "Kcrit": ("K límite", "", "por debajo, discontinua"),
    "modo": ("Conducción", "", "CCM continua, DCM discontinua"), "D2": ("D_2", "", "parte del ciclo en que baja i_L"), "M_sim": ("M, simulada", "", "régimen periódico exacto"), "dIL_sim": ("Δi_L, simulado", "A", ""), "dVC_sim": ("Δv_C, simulado", "V", ""), "eta_formula": ("η", "%", "por la fórmula"), "eta_sim": ("η, simulado", "%", ""),
    "rizado_rel": ("Δi_L/2⟨i_L⟩", "", "más de 1: discontinua"), "m1": ("m_1", "=A/s", "al subir i_L"), "m2": ("m_2", "=A/s", "al bajar"), "Mc_min": ("Rampa mínima", "=A/s", "control por pico; solo si D > 0,5"), "L_min": ("L mínima", "H", "para ese rizado"), "C_min": ("C mínimo", "F", "para ese rizado"),
    "IC_rms_triangular": ("I eficaz de C", "A", "salida"), "IL_max": ("i_L máxima", "A", ""), "IL_min": ("i_L mínima", "A", ""), "IL2": ("⟨i_L2⟩", "A", ""), "dIL2": ("Δi_L2", "A", ""), "dVC1": ("Δv_C1", "V", ""), "VC1": ("V_C1", "V", ""),
    "G": ("G_vd(s)", "", "de D a V_o, en V"), "gananciaDC": ("G_vd(0)", "V", ""), "w0": ("ω_0", "rad/s", ""), "Q": ("Q", "", ""), "cero_RHP": ("Cero del semiplano derecho", "rad/s", "retrasa la fase"),
    "Vq_pico_V1": ("V de pico / V_1", "", "del interruptor"), "Iq_pico_I1": ("I de pico / I_1", "", ""), "estres_P": ("V·I de pico / P", "", "esfuerzo: menos es mejor"),
    "Ipk": ("I de pico", "A", "en el primario"), "Vds_max": ("V_DS máxima", "V", "sin picos de dispersión"), "energia_ciclo": ("Energía por ciclo", "J", "½·L_m·I_pk²"), "Vo_sim": ("V_o, simulada", "V", ""), "Dmax": ("D máximo", "", "para desmagnetizar"), "Vo_formula": ("V_o, en continua", "V", "por la fórmula"), "buck_equivalente": ("M del buck equivalente", "", ""),
    "dB": ("ΔB", "T", "en el núcleo"),
    "D_max": ("D máximo", "", ""), "D_min": ("D mínimo", "", ""), "Vc_min_en_V1min": ("V_c con V_1 mínima", "V", ""), "Vc_min_en_V1max": ("V_c con V_1 máxima", "V", ""), "Vc_min": ("V_c necesaria", "V", "la mayor de las dos"),
    "D_peor": ("D en el peor caso", "", ""), "IL_peor": ("I_L en el peor caso", "A", ""), "Ix_n_peor": ("Armónico, peor caso", "A", "de pico"), "I": ("I", "A", ""), "rE": ("r_E", "Ω", "incremental: negativa"), "R_par_rE": ("R ‖ r_E", "Ω", "negativa: puede oscilar"),
    "I_rms": ("I eficaz", "A", "de la línea"), "I1_rms": ("I_1 eficaz", "A", "fundamental"), "I_rms_pu": ("I eficaz / I_d", "", ""), "I1_pu": ("I_1 / I_d", "", ""), "THD": ("THD", "%", ""), "DPF": ("fp de desplazamiento", "", "cos φ_1"), "PF": ("Factor de potencia", "", "P/S"), "P": ("P", "W", ""),
    "Vdc0": ("V_dc0", "V", "con α = 0"), "Vdc_sin_solape": ("V_dc sin solape", "V", ""), "Vdc": ("V_dc", "V", ""), "dV": ("Caída por L_c", "V", ""), "mu_grados": ("μ", "°", "ángulo de solape"), "rectificador-3f.modo": ("Trabaja como", "", ""), "factor": ("V_dc0/V_LL", "", ""),
    "Vo1": ("V_o1", "V", "fundamental, de pico"), "spwm.THD": ("THD", "%", "con los armónicos hasta ese m"), "THD_exacta": ("THD completa", "%", "con todos"), "THD_filtrada": ("THD tras el filtro", "%", ""), "fc": ("f_c", "Hz", "del filtro"), "Vrms_total": ("V eficaz", "V", "con armónicos"), "fundamental_filtrada": ("V_o1 tras el filtro", "V", "de pico"),
    "spwm.armonicos": ("Armónicos", "", "los mayores"), "media": ("Media", "A", ""), "amplitud_n": ("Armónico", "A", "de pico"), "rms_n": ("Armónico, eficaz", "A", ""),
    "Q1": ("Q_1", "=var", "de la fundamental"), "S": ("S", "=VA", "aparente"), "potencia-armonicos.D": ("Distorsión", "=VA", "√(S² − P² − Q_1²)"), "THD_I": ("THD de I", "%", ""), "Irms": ("I eficaz", "A", ""), "I1": ("I_1", "A", "eficaz"), "fase1_grados": ("φ_1", "°", "retraso"), "C": ("C", "F", "para el fp buscado"), "PF_corregido": ("Factor de potencia corregido", "", ""), "Irms_corregida": ("I eficaz corregida", "A", ""),
    "Vfase": ("V de fase", "V", ""), "Ifase": ("I de fase", "A", ""), "trifasica.Q": ("Q", "=var", ""), "V2": ("V_2", "V", ""), "Zvista": ("Z vista", "Ω", "desde el primario"),
    "k_forma": ("Factor de forma", "", "V = k·f·N·A_e·B_m"), "error_4_44": ("Error de usar 4,44", "%", ""), "Vrms": ("V eficaz", "V", "que admite"), "N": ("N", "", "espiras"), "N_exacto": ("N sin redondear", "", ""), "N_entero": ("N", "", "espiras"), "B_real": ("B con esas espiras", "T", ""), "Lm_nucleo": ("L_m por el núcleo", "H", "A_L·N²"), "k_acoplo": ("k", "", "acoplo"), "Lm": ("L_m por los ensayos", "H", "magnetizante"), "Llk": ("L_lk", "H", "de dispersión"),
    "Pd": ("P disipada", "W", ""), "Pin": ("P de entrada", "W", ""), "Po": ("P de salida", "W", ""), "eta": ("η", "%", ""), "eta_ideal": ("η sin I_q", "%", "V_o/V_in"), "Tj": ("T_j", "°C", ""), "Io_max_termica": ("I_o máxima", "A", "por temperatura"), "dropout_ok": ("¿Le queda margen?", "", "V_in − V_o ≥ dropout"),
    "inductor.N": ("N", "", "espiras"), "N_ideal": ("N mínimo", "", "para no saturar"), "Bmax_diseno": ("B de diseño", "T", ""), "B_con_N": ("B con ese N", "T", "a la I de pico"), "lg": ("l_g", "m", "entrehierro"), "lg_aprox": ("l_g sin contar el núcleo", "m", ""), "energia": ("Energía", "J", "½·L·I²"), "AL": ("A_L", "H", "por vuelta²"), "R_total": ("ℛ total", "=1/H", ""), "R_nucleo": ("ℛ del núcleo", "=1/H", ""),
    "R_gap": ("ℛ del entrehierro", "=1/H", ""), "fraccion_reluctancia_gap": ("Parte del entrehierro", "%", "de la reluctancia"), "WaAe_min": ("W_a·A_e mínimo", "=m⁴", "ventana por sección"),
    "AL_sin_gap": ("A_L sin entrehierro", "H", ""), "A_gap": ("A_g", "m²", "del entrehierro"), "L": ("L", "H", ""), "NI_max": ("N·I máxima", "=A·vuelta", "al saturar"), "I_sat": ("I_sat", "A", ""), "L_sin_gap": ("L sin entrehierro", "H", ""), "NI_max_sin_gap": ("N·I sin entrehierro", "=A·vuelta", ""), "I_sat_sin_gap": ("I_sat sin entrehierro", "A", ""), "energia_sin_gap": ("Energía sin entrehierro", "J", ""), "ganancia_energia": ("Energía, con / sin", "", "lo que gana el entrehierro"),
    "k": ("k", "", "de Steinmetz"), "alfa": ("α", "", ""), "beta": ("β", "", ""), "residuo_rms": ("Residuo", "", "del ajuste, en ln P_v"), "delta": ("δ", "m", "profundidad pelicular"), "Pv": ("P_v", "=W/m³", ""), "Pnucleo": ("P del núcleo", "W", ""), "FR": ("R_ac/R_dc", "", "hilo suelto"), "FR_asintotico": ("R_ac/R_dc, aprox.", "", "a/2δ + 1/4"), "Pcu": ("P del cobre", "W", "hilo suelto"), "Delta": ("Δ", "", "grosor en profundidades δ"),
    "FR_dowell": ("R_ac/R_dc", "", "Dowell"), "FR_dowell_pelicular": ("Parte pelicular", "", ""), "FR_dowell_proximidad": ("Parte de proximidad", "", "crece con las capas"), "Pcu_dowell": ("P del cobre", "W", "Dowell"),
    "Rds_Tj": ("R_DS(on) a T_j", "Ω", ""), "Irms_mos": ("I eficaz del MOSFET", "A", ""), "Pc": ("Conducción", "W", ""), "Psw": ("Conmutación", "W", "con la corriente de cada flanco"), "Psw_con_I_medio": ("Conmutación, con I media", "W", ""), "Psw_transiciones_simultaneas": ("Conmutación, V e I a la vez", "W", "cota baja: V·I·(t_r + t_f)·f/6"), "Pg": ("Puerta", "W", ""), "Poss": ("C_oss", "W", ""), "Pmos": ("MOSFET", "W", ""), "Pdiodo": ("Diodo", "W", ""),
    "Prr": ("Recuperación", "W", "del diodo"), "Ptot": ("Total", "W", ""),
    "R_placa": ("R de la placa", "K/W", "sin vías"), "R_via": ("R de una vía", "K/W", ""), "n_sin_placa_exacto": ("Vías, sin contar la placa", "", "sin redondear"), "n_sin_placa": ("Vías, sin contar la placa", "", ""), "n_con_placa_exacto": ("Vías, con la placa", "", "sin redondear"), "n_con_placa": ("Vías, con la placa", "", ""),
    "R": ("R(t)", "%", "probabilidad de seguir funcionando"), "MTBF": ("MTBF", "=h", ""), "lambda_equiv": ("λ del conjunto", "=1/h", ""), "AF": ("Aceleración", "", "horas de uso por hora de ensayo"),
    "suma_nocoherente": ("Suma", "dBµV", "sin relación de fase"), "suma_coherente": ("Suma coherente", "dBµV", "con esas fases"), "margen": ("Margen", "dB", "hasta el límite"), "dBuV_menos_dBm": ("dBµV − dBm", "dB", "en 50 Ω"), "A": ("A", "dB", "absorción"), "emc-db.R": ("R", "dB", "reflexión"), "B": ("B", "dB", "rebotes dentro"), "SE": ("SE", "dB", "A + R + B"), "SE_exacta": ("SE exacta", "dB", "por la transmisión de la lámina"),
    "pendiente_dB_dec": ("Pendiente", "dB/déc", ""), "IL": ("⟨i_L⟩", "A", ""), "filtro-emi.IL": ("Pérdida de inserción", "dB", "a esa f"), "filtro-emi.fc": ("f_c", "Hz", "1/(2π√LC)"), "f_autoresonancia": ("Autorresonancias", "", "cada condensador"), "f_antiresonancia": ("Antirresonancia", "Hz", "entre los dos la Z sube"), "Zpico": ("Z ahí", "Ω", ""), "Z_barrido": ("|Z| del conjunto", "", ""),
    "L_cm": ("L de modo común", "H", "L(1 + k)"), "L_dm": ("L diferencial", "H", "L(1 − k), por devanado"), "L_dm_total": ("L diferencial total", "H", ""), "L_dispersion": ("L de dispersión", "H", ""), "L_magnetizante": ("L magnetizante", "H", ""), "C_cm": ("C de modo común", "F", ""), "C_dm": ("C diferencial", "F", ""), "fc_cm": ("f_c de modo común", "Hz", ""), "fc_dm": ("f_c diferencial", "Hz", ""), "IL_cm": ("Pérdida, modo común", "dB", "a esa f"), "IL_dm": ("Pérdida, diferencial", "dB", "a esa f"),
    "Vn_cap": ("Ruido capacitivo", "V", ""), "fase_cap_grados": ("Fase", "°", "del ruido capacitivo"), "Vn_cap_baja_frecuencia": ("Capacitivo, fórmula corta", "V", "ω·R·C·V"), "corte_paso_alto_Hz": ("Frontera", "Hz", "por encima deja de crecer con f"), "Vn_ind": ("Ruido inductivo", "V", "ω·M·I"), "residuo_trenzado": ("Residuo del trenzado", "%", "de lo que habría sin trenzar"), "areas_netas": ("Área neta", "", ""), "M": ("M", "", "V_o/V_g"),
    "bateria.k": ("k", "", "de Peukert"), "Cp": ("C_p", "", "I^k·t"), "t": ("Hasta vaciarla", "=h", ""), "autonomia": ("Autonomía", "=h", "hasta la DoD"), "capacidad_efectiva_Ah": ("Capacidad a esa I", "=Ah", ""), "SOC_final": ("SOC final", "%", ""), "carga_extraida_Ah": ("Carga sacada", "=Ah", ""), "Vterminal": ("V en bornes", "V", "al final"),
    "V_RC_final": ("V_1 final", "V", "en R_1‖C_1"), "Vterminal_final": ("V final", "V", "en bornes"), "Vterminal_min": ("V mínima", "V", "en bornes"), "tau": ("τ", "s", "R_1·C_1"), "tramos": ("Tramos", "", ""), "dt": ("Dura", "s", ""), "SOC": ("SOC", "%", "al acabar"), "V_RC": ("V_1", "V", ""), "V_inicio": ("V al empezar", "V", ""), "V_fin": ("V al acabar", "V", ""),
    "E": ("E", "V", "de la celda"), "E0_celda": ("E° de la celda", "V", ""), "nernst.Q": ("Q", "", "cociente de reacción"), "RT_nF": ("RT/nF", "V", ""), "pendiente_decada": ("Por década de Q", "V", ""), "dG": ("ΔG", "=J/mol", ""), "dG0": ("ΔG°", "=J/mol", ""), "nernst.K": ("K", "", "de equilibrio"),
    "E_inicial": ("E inicial", "V", ""), "E_equilibrio": ("E final", "V", "en el equilibrio"), "c_equilibrio": ("c final", "=mol/L", "en las dos"), "avance_mol": ("Avance", "=mol", ""), "carga_C": ("Carga que da", "=C", ""),
}

TABLES: dict[str, tuple[tuple[str, str], ...]] = {
    "spwm.armonicos": (("n", ""), ("De pico", "V"), ("Respecto a V_o1", "%")), "filtro-emi.f_autoresonancia": (("Condensador", ""), ("f", "Hz")), "filtro-emi.Z_barrido": (("f", "Hz"), ("|Z|", "Ω")),
}

REPEATED = {"perdidas-magneticos.delta_um_a_1MHz", "perdidas-magneticos.capas", "emc-db.delta_um"}

__all__ = ["EXAMPLES", "FIELDS", "GROUPS", "REPEATED", "RESULTS", "TABLES", "TITLES", "VARIANTS"]
