# SPDX-License-Identifier: MIT
"""Las calculadoras de «Medida e incertidumbre»: temas, ejemplos con los que se abren y cómo se llama cada dato.

Se lee como ``circuit_tool_analog``."""

from __future__ import annotations

GROUPS = (
    ("Incertidumbre y estadística", ("tolerancias", "cifras", "veracidad", "aberrantes", "ajuste-lineal", "ajuste-linealizado", "calibracion-patron", "trazabilidad-metrologica")),
    ("Sensores", ("rtd", "ntc", "termopar-ucf", "sensor-retardo", "lazo-4-20")),
    ("Instrumentos y señales", ("intrusismo", "senal-osciloscopio", "sonda")),
    ("Ruido e interferencias", ("ruido", "interferencia")),
    ("Unidades y componentes", ("colores", "serie-e", "db", "neper", "prefijos", "dimensional")),
)

EXAMPLES: dict[str, dict[str, str]] = {
    "tolerancias": dict(modo="serie", r1="1k", t1="5", r2="2k", t2="1"),
    "cifras": dict(valor="12.345", unidad="V", cifras="4"),
    "veracidad": dict(datos="5.02; 5.05; 4.99; 5.03; 5.04", x_ref="5"),
    "aberrantes": dict(datos="10.1; 10.2; 9.9; 10.0; 10.1; 12.9; 10.0; 9.8"),
    "ajuste-lineal": dict(x="0; 1; 2; 3; 4; 5", y="0.1; 1.9; 4.2; 5.8; 8.1; 9.9", espec="0.1"),
    "ajuste-linealizado": dict(modelo="potencia", x="1; 2; 3; 4; 5", y="1.1; 3.9; 9.2; 15.8; 25.3"),
    "rtd": dict(t="85", hilos="2", rcable="0.5"),
    "ntc": dict(r0="10k", beta="3950", t="323.15"),
    "termopar-ucf": dict(a="40e-6", b="3e-8", t1="0", t2="200", s_deseada="10e-3"),
    "sensor-retardo": dict(ti="20", tf="80", tau="5 s", td="2 s", t_medido="17 s"),
    "lazo-4-20": dict(i="12 mA", p_min="0", p_max="30", n_bits="12"),
    "intrusismo": dict(instrumento="voltimetro", vth="5", rth="20k", valor="1 Mohm"),
    "senal-osciloscopio": dict(forma="seno", vp="2", f="1 kHz", offset="1", nivel_trigger="1.5"),
    "sonda": dict(rp="9 Mohm", cp="5 pF", f3db="100 MHz", tr_lista="3.5 ns; 2 ns"),
    "ruido": dict(ew="10", e1f="50", f2="1 kHz", r="10k", i="1 mA", fc="1 kHz", orden="2"),
    "interferencia": dict(cmrr_db="90", psrr_db="80", vcm="5", dvs="0.1", g="100"),
    "colores": dict(bandas="amarillo, violeta, rojo, oro"),
    "serie-e": dict(valor="4.32k", serie="E24"),
    "db": dict(modo="amplitud", valor="10"),
    "neper": dict(valor="1"),
    "prefijos": dict(valor="0.0000047", unidad="F"),
    "dimensional": dict(ecuacion="V = I*R", valores="V=12 V; I=3 A; R=4 ohm"),
    "calibracion-patron": dict(lecturas="10.012; 10.015; 10.011; 10.014; 10.013", valor_patron="10", u_expandida_patron="0.004", k_patron="2", resolucion="0.001", deriva="0.001", emp="0.03"),
    "trazabilidad-metrologica": dict(instrumento="Multímetro", cadena="Patrón nacional : A1 : 0.0001; Laboratorio : B2 : 0.001 : : 2027-06-30; Instrumento : C3 : 0.002 : 50 : 2026-12-31", lecturas="10.012; 10.015; 10.011", unidad="V", correccion_cal="-0.01", resolucion="0.001", tolerancia="0.03", fecha_medida="2026-12-01"),
}

VARIANTS: dict[str, dict[str, dict[str, str]]] = {
    "ajuste-linealizado": {"modelo=inversa": dict(y="5.1; 2.4; 1.7; 1.25; 0.99"), "modelo=exponencial": dict(y="2.7; 1.9; 1.25; 0.9; 0.6")},
    "intrusismo": {"instrumento=amperimetro": dict(rth="1k", valor="10"), "instrumento=osciloscopio": dict(frecuencia="10 kHz", cin="20 pF")},
    "db": {"modo=suma": dict(valor="10 mW + 5 mW"), "modo=dbm": dict(valor="100 mW"), "modo=dbw": dict(valor="20 W"), "modo=dbv": dict(valor="2 V"), "modo=dbu": dict(valor="1.55 V"), "modo=dbuv": dict(valor="1 mV")},
    "colores": {"cifras=5": dict(bandas="marrón, negro, negro, rojo, marrón")},
}

TITLES = {
    "tolerancias": "Tolerancias: peor caso y RSS", "aberrantes": "Valores aberrantes y autocorrelación", "ajuste-lineal": "Ajuste lineal y error de linealidad", "ajuste-linealizado": "Ajuste inverso, exponencial o potencial",
    "veracidad": "Veracidad y fidelidad: sesgo, σ, RMSE", "ntc": "NTC: β, Steinhart–Hart y linealización", "termopar-ucf": "Termopar con compensación de unión fría", "intrusismo": "Error por conectar el instrumento",
    "sonda": "Sonda, ancho de banda y tiempo de subida", "ruido": "Ruido térmico, de disparo y 1/f", "interferencia": "Interferencias: CMRR, PSRR y acoplamiento", "serie-e": "Valor normalizado de una serie E",
    "db": "Decibelios, dBm, dBV… y suma de niveles", "prefijos": "Notación de ingeniería", "senal-osciloscopio": "Señal periódica en el osciloscopio",
    "calibracion-patron": "Calibrar con un patrón",
    "trazabilidad-metrologica": "Trazabilidad: del patrón al resultado",
}

FIELDS: dict[str, tuple[str, ...]] = {
    "tolerancias.modo": ("Montaje", "", "", "serie:Serie", "paralelo:Paralelo"), "r1": ("R_1", "Ω", ""), "r2": ("R_2", "Ω", "vacía: solo R_1"), "t1": ("Tol. de R_1", "=%", ""), "t2": ("Tol. de R_2", "=%", ""),
    "cifras.valor": ("Valor", "", ""), "unidad": ("Unidad", "", "V, A, ohm, F…"), "cifras.cifras": ("Cifras", "", "significativas"),
    "datos": ("Medidas", "", "separadas por punto y coma", "list"), "x_ref": ("Valor de referencia", "", "el convencionalmente verdadero"), "dmax": ("D_máx", "", "criterio de la desviación: veces s"),
    "x": ("x", "", "separadas por punto y coma", "list"), "y": ("y", "", "una por cada x", "list"), "espec": ("Error admitido", "", "en x: busca el mayor tramo que cumple"), "minimo_puntos": ("Puntos mínimos", "", "del tramo"),
    "modelo": ("Modelo", "", "", "potencia:p·x^q", "exponencial:p·e^(q·x)", "inversa:1/(p + q·x)"),
    "rtd.r0": ("R_0", "Ω", "a 0 °C"), "rtd.t": ("T", "=°C", "o la resistencia medida"), "rtd.r": ("R", "Ω", "medida, o la temperatura"), "hilos": ("Hilos", "", "", "2:2", "3:3", "4:4"), "rcable": ("R_cable", "Ω", "de cada hilo"),
    "ntc.r0": ("R_0", "Ω", "a T_0"), "t0": ("T_0", "=K", ""), "ntc.beta": ("β", "=K", "o tres puntos"), "ntc.t": ("T", "=K", "donde se mira"), "puntos": ("Tres puntos T : R", "Ω", "273.15 : 32.65k; … en kelvin", "pairs"),
    "termopar-ucf.a": ("a", "=V/°C", "E = a·T + b·T²"), "termopar-ucf.b": ("b", "=V/°C²", ""), "termopar-ucf.t1": ("T_1", "=°C", "desde"), "termopar-ucf.t2": ("T_2", "=°C", "hasta"), "s_deseada": ("S", "=V/°C", "sensibilidad de la salida"),
    "ti": ("T_i", "", "valor inicial"), "tf": ("T_f", "", "valor final"), "tau": ("τ", "s", "constante de tiempo"), "td": ("t_d", "s", "retardo"), "sensor-retardo.p": ("p", "", "fracción que se espera"), "t_medido": ("t medido", "s", "para sacar τ"),
    "lazo-4-20.i": ("I", "A", "o el valor del proceso"), "lazo-4-20.p": ("P", "", "valor del proceso, o la corriente"), "p_min": ("P a 4 mA", "", ""), "p_max": ("P a 20 mA", "", ""), "rshunt": ("R_shunt", "Ω", ""), "n_bits": ("N", "", "bits del convertidor"),
    "instrumento": ("Instrumento", "", "", "voltimetro:Voltímetro", "amperimetro:Amperímetro", "osciloscopio:Osciloscopio"), "vth": ("V_TH", "V", "del circuito, sin instrumento"), "rth": ("R_TH", "Ω", "del circuito"), "intrusismo.valor": ("R del instrumento", "Ω", ""),
    "frecuencia": ("f", "Hz", ""), "cin": ("C_in", "F", "del osciloscopio"), "sonda": ("Sonda", "", "solo osciloscopio", "x1:×1", "x10:×10"), "tolerancia": ("Error admitido", "", "0.01 es un 1 %"),
    "forma": ("Forma", "", "", "seno:Seno", "cuadrada:Cuadrada", "triangular:Triangular"), "vp": ("V_p", "V", "pico, sin la continua"), "f": ("f", "Hz", ""), "offset": ("Continua", "V", ""), "acoplamiento": ("Acoplamiento", "", "", "DC:DC", "AC:AC"), "nivel_trigger": ("Disparo", "V", "nivel"),
    "rp": ("R_p", "Ω", "de la sonda"), "rosc": ("R_osc", "Ω", "entrada del osciloscopio"), "cosc": ("C_osc", "F", ""), "ccable": ("C_cable", "F", ""), "cp": ("C_p", "F", "ajustado en la sonda"), "f3db": ("f_3dB", "Hz", "del osciloscopio"), "tr_lista": ("Tiempos de subida", "s", "de cada etapa", "list"),
    "ew": ("e_w", "nV/√Hz", "ruido blanco"), "e1f": ("e_1f", "nV/√Hz", "1/f, a 1 Hz"), "f1": ("f_1", "Hz", "desde"), "f2": ("f_2", "Hz", "hasta"), "ruido.r": ("R", "Ω", "ruido térmico"), "ruido.t": ("T", "=K", ""), "ruido.i": ("I", "A", "ruido de disparo"),
    "fc": ("f_c", "Hz", "del filtro"), "orden": ("Orden", "", "Butterworth"),
    "cmrr_db": ("CMRR", "=dB", ""), "psrr_db": ("PSRR", "=dB", ""), "vcm": ("V_cm", "V", "modo común"), "dvs": ("ΔV_S", "V", "rizado de la alimentación"), "g": ("G", "", "ganancia"), "rdes": ("R desequilibrio", "Ω", ""),
    "vred": ("V_red", "V", "eficaz, la que se acopla"), "interferencia.f": ("f", "Hz", "de la interferencia"), "interferencia.c": ("C", "F", "parásito"), "interferencia.r": ("R", "Ω", "de entrada"),
    "bandas": ("Colores", "", "en orden, o el valor"), "colores.valor": ("Valor", "Ω", "o los colores"), "colores.cifras": ("Bandas", "", "sin la de temperatura", "4:4", "5:5"),
    "serie-e.valor": ("Valor", "", "el calculado"), "serie": ("Serie", "", "", "E6:E6", "E12:E12", "E24:E24", "E48:E48", "E96:E96", "E192:E192"), "serie-e.unidad": ("Unidad", "", "ohm, F, H"),
    "db.modo": ("Qué", "", "", "amplitud:Razón de tensiones", "potencia:Razón de potencias", "dbm:dBm (1 mW)", "dbw:dBW (1 W)", "dbv:dBV (1 V)", "dbu:dBu (0,775 V)", "dbuv:dBµV (1 µV)", "suma:Sumar potencias"),
    "db.valor": ("Valor", "", "al sumar: 10 mW + 5 mW"), "db.direccion": ("Sentido", "", "", "a_db:A dB", "de_db:Desde dB"), "neper.valor": ("Valor", "", ""), "neper.direccion": ("Sentido", "", "", "a_db:Np → dB", "a_np:dB → Np"),
    "prefijos.valor": ("Valor", "", ""), "ecuacion": ("Fórmula", "", "V = I*R"), "valores": ("Valores", "", "uno por letra, con su unidad"),
    "calibracion-patron.lecturas": ("Lecturas", "", "del instrumento, separadas por punto y coma", "list"), "calibracion-patron.valor_patron": ("Valor del patrón", "", "de su certificado"),
    "calibracion-patron.u_expandida_patron": ("U del patrón", "", "expandida"), "calibracion-patron.k_patron": ("k del patrón", "", "de su certificado"),
    "calibracion-patron.nu_patron": ("ν del patrón", "", "grados de libertad"), "calibracion-patron.resolucion": ("Resolución", "", "del instrumento"),
    "calibracion-patron.deriva": ("Deriva", "", "± del patrón desde su certificado"), "calibracion-patron.emp": ("Error admitido", "", "máximo, para decir si cumple"),
    "trazabilidad-metrologica.instrumento": ("Instrumento", "", ""),
    "trazabilidad-metrologica.cadena": ("Cadena", "", "«nivel : certificado : u», y si acaso «: ν : válido hasta», separados por punto y coma", "rows"),
    "trazabilidad-metrologica.lecturas": ("Lecturas", "", "separadas por punto y coma", "list"), "trazabilidad-metrologica.unidad": ("Unidad", "", "V, °C, mm…"),
    "trazabilidad-metrologica.correccion_cal": ("Corrección", "", "del certificado del instrumento"), "trazabilidad-metrologica.resolucion": ("Resolución", "", ""),
    "trazabilidad-metrologica.tolerancia": ("Tolerancia", "", "de lo que se mide"), "trazabilidad-metrologica.fecha_medida": ("Fecha", "", "AAAA-MM-DD, para ver si los certificados valen"),
}

RESULTS: dict[str, tuple[str, str, str]] = {
    "aberrantes.nota": ("Ojo", "", ""),
    "tolerancias.nominal": ("Nominal", "Ω", ""), "min": ("Mínimo", "Ω", "peor caso"), "max": ("Máximo", "Ω", "peor caso"), "u_std": ("u", "Ω", "RSS, reparto rectangular"), "u_rel": ("u relativa", "%", ""),
    "redondeo": ("Redondeado", "", ""),
    "sesgo": ("Sesgo", "", "media − referencia"), "s": ("s", "", "desviación de la muestra"), "sigma_poblacional": ("σ", "", "de la población"), "MAE": ("MAE", "", "error absoluto medio"), "RMSE": ("RMSE", "", "exactitud"), "RMSE_corregido": ("RMSE sin sesgo", "", "si se corrige"), "media": ("Media", "", ""),
    "curso": ("Por D_máx·s", "", ""), "z": ("Por |z| > 3", "", ""), "chauvenet": ("Por Chauvenet", "", ""), "iqr": ("Por cuartiles", "", ""), "z_chauvenet": ("z de Chauvenet", "", "límite para este n"), "iqr_min": ("Límite inferior", "", "cuartiles"), "iqr_max": ("Límite superior", "", "cuartiles"),
    "r1": ("r_1", "", "autocorrelación"), "limite_r1": ("Límite de r_1", "", ""), "dependiente": ("¿Medidas dependientes?", "", ""), "r1_original": ("r_1 con todo", "", ""), "r1_eliminando": ("r_1 quitándolos", "", ""), "r1_sustituyendo": ("r_1 sustituyéndolos", "", ""),
    "ajuste-lineal.a": ("Pendiente a", "", ""), "ajuste-lineal.b": ("Ordenada b", "", ""), "R2": ("R²", "", ""), "ua": ("u(a)", "", ""), "ub": ("u(b)", "", ""), "residuos": ("Residuos", "", "y − (a·x + b)"), "linealidad_max": ("Error de linealidad", "", "máximo, en x"), "linealidad_fs_pct": ("Linealidad", "% del fondo", ""),
    "intervalo": ("Tramo que cumple", "", ""), "minimax": ("Recta de error mínimo", "", ""), "x_min": ("desde x", "", ""), "x_max": ("hasta x", "", ""), "ajuste-lineal.puntos": ("puntos", "", ""), "ajuste-lineal.error": ("error, en x", "", ""), "error_y": ("error en y", "", ""), "error_x": ("error en x", "", ""),
    "modelo": ("Modelo", "", ""), "p": ("p", "", "por la recta"), "q": ("q", "", "por la recta"), "p_gn": ("p afinado", "", "mínimos cuadrados de verdad"), "q_gn": ("q afinado", "", "mínimos cuadrados de verdad"), "SSR_linealizado": ("Σ residuos²", "", "por la recta"), "SSR_gn": ("Σ residuos² afinado", "", ""), "iteraciones": ("Iteraciones", "", "Gauss–Newton"),
    "R": ("R", "Ω", ""), "rtd.T": ("T", "°C", ""), "rtd.sensibilidad": ("Sensibilidad", "Ω/°C", ""), "R_medida": ("R medida", "Ω", "con los cables"), "error_T": ("Error por los cables", "°C", ""),
    "beta": ("β", "K", ""), "SH_A": ("A", "", "Steinhart–Hart"), "SH_B": ("B", "", "Steinhart–Hart"), "SH_C": ("C", "", "Steinhart–Hart"), "Rlin": ("R para linealizar", "Ω", "en el divisor, alrededor de T"), "ntc.sensibilidad": ("dR/dT", "Ω/K", ""),
    "sT": ("S del termopar", "V/K", "media del tramo"), "G": ("G", "", "ganancia"), "R2_R1": ("R_2/R_1", "", ""), "termopar-ucf.R2": ("R_2", "Ω", ""), "Rc": ("R_c", "Ω", "con el AD590"), "Vo_a_80C": ("V_o a 80 °C", "V", ""), "independencia_Ta": ("Cambio con la unión fría", "V", "de 15 a 35 °C"),
    "t_p": ("t hasta p", "s", ""), "t95": ("t_95", "s", ""), "sensor-retardo.fc": ("f_c", "Hz", ""), "tau_estimada": ("τ medida", "s", ""), "sensor-retardo.k": ("ln(1/(1 − p))", "", "constantes de tiempo hasta p"),
    "P": ("P", "", "valor del proceso"), "I": ("I", "A", ""), "Vshunt": ("V en R_shunt", "V", ""), "estado": ("Estado", "", ""), "LSB_proceso": ("Resolución", "", "del proceso, un escalón"),
    "medida": ("Se mide", "V", ""), "verdadero": ("Sin instrumento", "V", ""), "medida_A": ("Se mide", "A", ""), "verdadero_A": ("Sin instrumento", "A", ""), "error_absoluto_A": ("Diferencia", "A", ""), "error_relativo": ("Error", "%", ""), "error_absoluto": ("Diferencia", "V", ""), "consejo": ("Para cumplir", "", ""), "resistencia_minima": ("R mínima", "Ω", "del instrumento"), "resistencia_maxima": ("R máxima", "Ω", "del instrumento"),
    "Vpp": ("V_pp", "V", ""), "T": ("Periodo", "s", ""), "f": ("f", "Hz", ""), "senal-osciloscopio.media": ("Media", "V", ""), "Vrms": ("V_rms", "V", "con la continua"), "Vrms_ac": ("V_rms AC", "V", "sin la continua"), "Vmax": ("V_máx", "V", ""), "Vmin": ("V_mín", "V", ""), "offset": ("Continua", "V", ""), "t_disparo": ("Instante de disparo", "s", ""), "dispara": ("¿Dispara?", "", ""),
    "Cp_compensacion": ("C_p que compensa", "F", ""), "atenuacion": ("Atenuación en continua", "", ""), "atenuacion_alta": ("Atenuación en alta", "", "con ese C_p"), "tr": ("t_r", "s", "del osciloscopio"), "tr_aprox_035": ("0,35/f_3dB", "s", "la regla"), "tr_cascada": ("t_r en cascada", "s", "raíz de la suma de cuadrados"), "f_min_10pct": ("f_3dB para errar < 10 %", "Hz", ""), "tr_simulado": ("t_r simulado", "s", "polos en cascada"), "error_regla": ("Error de la regla", "%", ""),
    "sigma_blanco": ("Blanco", "V", "eficaz, de f_1 a f_2"), "sigma_1f": ("1/f", "V", "eficaz"), "sigma_total": ("Total", "V", "blanco y 1/f"), "e_termico": ("e térmico", "V/√Hz", "de R"), "sigma_termico": ("Térmico", "V", "eficaz"), "i_shot": ("i de disparo", "A/√Hz", ""), "sigma_shot": ("Disparo", "A", "eficaz"), "ENBW": ("Ancho de banda de ruido", "Hz", ""), "ENBW_sobre_fc": ("ENBW/f_c", "", ""),
    "cmrr_lineal": ("CMRR", "", "como razón"), "error_cm_entrada": ("Error por modo común", "V", "a la entrada"), "error_cm_salida": ("Error por modo común", "V", "a la salida"), "error_ps": ("Error por la alimentación", "V", "a la salida"), "Z_aislamiento": ("Z de aislamiento", "Ω", ""), "Vpico": ("V acoplada", "V", "pico, aproximada"), "Vpico_exacta": ("V acoplada exacta", "V", "pico"), "wRC": ("ωRC", "", "aproximación buena si ≪ 1"),
    "valor_ohm": ("Valor", "Ω", ""), "colores.tolerancia": ("Tolerancia", "", ""), "tempco": ("Temperatura", "", ""), "bandas": ("Bandas", "", "valor y multiplicador"), "valor_bandas_ohm": ("Lo que marcan", "Ω", ""), "error_rel": ("Error", "%", ""), "serie-e.nominal": ("Normalizado", "", "el más cercano"), "por_defecto": ("Por debajo", "", ""), "por_exceso": ("Por encima", "", ""),
    "nivel": ("Nivel", "dB", ""), "nivel_dbm": ("Nivel", "=dBm", "sobre 1 mW"), "nivel_dbw": ("Nivel", "=dBW", "sobre 1 W"), "nivel_dbv": ("Nivel", "=dBV", "sobre 1 V"), "nivel_dbu": ("Nivel", "=dBu", "sobre 0,775 V"), "nivel_dbuv": ("Nivel", "=dBµV", "sobre 1 µV"), "razon": ("Razón", "", ""), "potencia": ("Potencia", "W", ""), "tension": ("Tensión", "V", ""), "dBm": ("Suma", "dBm", ""), "en_db": ("Resultado", "dB", ""), "en_np": ("Resultado", "Np", ""),
    "texto": ("Se escribe", "", ""), "dimension": ("Magnitud", "", ""), "dimensional.valor": ("La fórmula da", "", ""), "coincide": ("¿Coincide con el dado?", "", ""),
    "calibracion-patron.media": ("Media", "", ""), "calibracion-patron.s": ("s", "", "desviación de las lecturas"), "calibracion-patron.error_sistematico": ("Error", "", "media − patrón"),
    "calibracion-patron.correccion": ("Corrección", "", "la que hay que sumar"), "calibracion-patron.u_a": ("u por repetir", "", "s/√n"), "calibracion-patron.u_patron": ("u del patrón", "", ""),
    "calibracion-patron.u_resolucion": ("u de resolución", "", ""), "calibracion-patron.u_deriva": ("u de la deriva", "", ""), "calibracion-patron.u_c": ("u combinada", "", ""),
    "calibracion-patron.nu_eff": ("ν efectivos", "", ""), "calibracion-patron.k": ("k", "", "al 95 %"), "calibracion-patron.u_expandida": ("U", "", "k·u"),
    "calibracion-patron.e_n": ("E_n", "", "|error| / √(U² + U_pat²)"), "calibracion-patron.conforme": ("¿Cumple?", "", "|error| + U ≤ el admitido"),
    "calibracion-patron.presupuesto": ("De dónde sale la incertidumbre", "", ""),
    "trazabilidad-metrologica.y": ("Resultado", "", "corregido, con U al 95 %"), "trazabilidad-metrologica.media_bruta": ("Media", "", "sin corregir"),
    "trazabilidad-metrologica.u_cadena": ("u de la cadena", "", ""), "trazabilidad-metrologica.u_dato": ("u de la medida", "", ""), "trazabilidad-metrologica.u_a": ("u por repetir", "", "s/√n"),
    "trazabilidad-metrologica.u_resolucion": ("u de resolución", "", ""), "trazabilidad-metrologica.u_c": ("u combinada", "", ""), "trazabilidad-metrologica.nu_eff": ("ν efectivos", "", ""),
    "trazabilidad-metrologica.k": ("k", "", "al 95 %"), "trazabilidad-metrologica.u_expandida": ("U", "", "k·u"), "trazabilidad-metrologica.tur": ("Tolerancia / U", "", "cuanto mayor, mejor"),
    "trazabilidad-metrologica.vigente": ("¿Certificados en vigor?", "", ""), "trazabilidad-metrologica.alertas": ("Caducados", "", ""),
    "trazabilidad-metrologica.presupuesto": ("De dónde sale la incertidumbre", "", ""),
}

TABLES: dict[str, tuple[tuple[str, str], ...]] = {
    "ajuste-lineal.residuos": (("@x", ""), ("Residuo", "")), "colores.bandas": (("Banda", ""), ("Color", "")),
    "calibracion-patron.presupuesto": (("Parte", ""), ("De u_c²", "=%")),
    "trazabilidad-metrologica.presupuesto": (("Parte", ""), ("De u_c²", "=%")),
}

REPEATED = {"ajuste-linealizado.modelo", "ntc.R0", "ntc.T0"}

__all__ = ["EXAMPLES", "FIELDS", "GROUPS", "REPEATED", "RESULTS", "TABLES", "TITLES", "VARIANTS"]
