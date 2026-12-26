# SPDX-License-Identifier: MIT
"""Las calculadoras de «Calculadoras» que no están en otra pantalla: continua, alterna, transitorios y señales.

Se lee como ``circuit_tool_power``: temas, ejemplo con el que se abre cada una y cómo se llama cada dato."""

from __future__ import annotations

GROUPS = (
    ("Resistencias y divisores", ("ohm-potencia", "serie-paralelo", "delta-y", "divisor", "divisor-diseno", "wheatstone", "puente-galgas")),
    ("Equivalentes", ("th-norton", "fuente-equivalente", "thevenin-carga", "millman", "elemento-superfluo")),
    ("Teoremas", ("teoremas", "reciprocidad")),
    ("Bobinas y condensadores", ("lc-geo",)),
    ("Corriente alterna", ("impedancia", "fasores", "potencia-ac", "resonancia", "valor-eficaz", "convencion-rms-pico")),
    ("Transitorios", ("rc-tau", "rlc", "rlc-2", "zir-zsr")),
    ("Respuesta a una señal", ("excitacion-general", "fourier-filtro")),
)

EXAMPLES: dict[str, dict[str, str]] = {
    "ohm-potencia": dict(v="12", r="4.7k"),
    "serie-paralelo": dict(elemento="R", conexion="paralelo", valores="10k; 22k; 47k"),
    "delta-y": dict(sentido="delta", r1="30", r2="60", r3="90"),
    "divisor": dict(vin="12", r1="10k", r2="4.7k", rl="100k"),
    "divisor-diseno": dict(vin="12", vout="3.3", serie="E24", r_total="50k"),
    "wheatstone": dict(r1="1k", r2="1k", r3="1k", r4="1.02k", vs="5"),
    "puente-galgas": dict(vs="10", r="120", gf="2.1", deformacion="0.001", configuracion="1/4", hilos="3", r_hilo="0.5"),
    "th-norton": dict(vth="12", rth="1.5k", rl="4.7k"),
    "fuente-equivalente": dict(tipo="V", valor="10", r="2k"),
    "thevenin-carga": dict(vth="12", rth="600", rl="1k"),
    "millman": dict(ramas="12 V : 4; 6 V : 6; 0.5 A; 10 ohm"),
    "elemento-superfluo": dict(caso="paralelo_V", fuente="10", r="1k", rl="3k", rs="500"),
    "lc-geo": dict(tipo="placas", A="4 cm2", d="0.2 mm", er="4.4"),
    "impedancia": dict(elementos="R=100; L=10m; C=1u", conexion="serie", f="1k"),
    "fasores": dict(op="suma", a_mag="10", a_fase="0", b_mag="5", b_fase="90"),
    "potencia-ac": dict(vrms="230", irms="10", phi="40", f="50", fp_obj="0.95"),
    "resonancia": dict(topo="serie", r="10", l="1m", c="100n"),
    "valor-eficaz": dict(forma="seno", vp="325"),
    "rc-tau": dict(r="10k", c="100n", objetivo="5", hasta="2.5", t="1 ms"),
    "rlc": dict(conexion="serie", r="10", l="1m", c="1u"),
    "rlc-2": dict(serie="True", r="10", l="1m", c="1u"),
    "zir-zsr": dict(r="20", l="10m", c="10u", v0="10", vc0="3", il0="50m", t="6 ms"),
    "excitacion-general": dict(num="1", den="0.001; 1", excitacion="escalon : 5 : 0; escalon : -5 : 0.003", tiempos="0.008"),
    "fourier-filtro": dict(forma="cuadrada", amplitud="5", periodo="1 ms", num="1", den="0.0001; 1"),
    "convencion-rms-pico": dict(valor="230", origen="rms", destino="pico", forma="senoidal", unidad="V", r_ref="50", fase_deg="30", referencia_origen="cos", referencia_destino="sin", tiempo_origen="e+jwt", tiempo_destino="e+jwt"),
    "teoremas": dict(circuito="V1 in 0 12\nR1 in a 1k\nR2 a 0 2k\nR3 a b 1k\nR4 b 0 3k\nI1 0 b 2m", regimen="dc", pide_potencia="False", periodica="False"),
    "reciprocidad": dict(circuito="R1 a c 1k\nR2 c 0 2k\nR3 c b 3k\nR4 b 0 4k", puerto_a="a 0", puerto_b="b 0", modo="corriente_tension", excitacion="0.001"),
}

VARIANTS: dict[str, dict[str, dict[str, str]]] = {
    "serie-paralelo": {"elemento=C": dict(valores="100n; 220n"), "elemento=L": dict(valores="10u; 22u")},
    "delta-y": {"sentido=y": dict(r1="10", r2="15", r3="30")},
    "puente-galgas": {"configuracion=1/2": dict(hilos="0", r_hilo=""), "configuracion=completo": dict(hilos="0", r_hilo="")},
    "fuente-equivalente": {"tipo=I": dict(valor="5m")},
    "elemento-superfluo": {"caso=serie_I": dict(fuente="2m")},
    "lc-geo": {"tipo=solenoide": dict(A="1 cm2", d="", er="", N="200", l="5 cm"), "tipo=mutua": dict(A="", d="", er="", k="0.95", L1="10m", L2="40m")},
    "resonancia": {"topo=paralelo": dict(r="1k")},
    "rlc": {"conexion=paralelo": dict(r="100")},
    "rlc-2": {"serie=False": dict(r="100")},
    "valor-eficaz": {"forma=pwm": dict(vp="12", duty="0.25"), "forma=cuadrada": dict(vp="5"), "forma=triangular": dict(vp="5")},
    "convencion-rms-pico": {"origen=dbv": dict(valor="10"), "origen=dbu": dict(valor="10"), "origen=dbm": dict(valor="10"), "forma=pulsos": dict(duty="0.25")},
}

TITLES = {
    "ohm-potencia": "Ley de Ohm y potencia", "serie-paralelo": "Serie y paralelo de R, L o C", "delta-y": "Triángulo ↔ estrella", "divisor": "Divisor de tensión con carga", "divisor-diseno": "Elegir un divisor de tensión",
    "wheatstone": "Puente de Wheatstone", "puente-galgas": "Puente de galgas", "th-norton": "Thévenin ↔ Norton, con carga", "fuente-equivalente": "Fuente real: de tensión ↔ de corriente", "thevenin-carga": "Carga y máxima potencia", "millman": "Millman",
    "elemento-superfluo": "Resistencia que no cambia la carga", "lc-geo": "C, L y M por su geometría", "impedancia": "Impedancia a una frecuencia", "fasores": "Operar con fasores", "potencia-ac": "Potencia y corrección del factor", "resonancia": "Resonancia: Q y ancho de banda",
    "valor-eficaz": "Valor eficaz de una onda", "rc-tau": "RC y RL: τ y tiempos", "rlc": "RLC: amortiguamiento y raíces", "rlc-2": "RLC: respuesta al escalón", "zir-zsr": "RLC con estado inicial", "excitacion-general": "Respuesta a escalones, rampas y pulsos",
    "fourier-filtro": "Onda periódica por un filtro",
    "convencion-rms-pico": "Eficaz, pico, pico a pico y dB",
    "teoremas": "Qué teoremas valen en un circuito",
    "reciprocidad": "Reciprocidad entre dos puertos",
}

FIELDS: dict[str, tuple[str, ...]] = {
    "v": ("V", "V", ""), "i": ("I", "A", ""), "p": ("P", "W", ""), "ohm-potencia.r": ("R", "Ω", ""),
    "elemento": ("Son", "", "", "R:Resistencias", "L:Bobinas", "C:Condensadores"), "conexion": ("Conexión", "", "", "serie:En serie", "paralelo:En paralelo"), "valores": ("Valores", "", "en Ω, H o F, separados por ;", "list"),
    "sentido": ("De", "", "", "delta:Triángulo a estrella", "y:Estrella a triángulo"), "delta-y.r1": ("R_ab o R_a", "Ω", ""), "delta-y.r2": ("R_bc o R_b", "Ω", ""), "delta-y.r3": ("R_ca o R_c", "Ω", ""),
    "vin": ("V_in", "V", ""), "r1": ("R_1", "Ω", "arriba"), "r2": ("R_2", "Ω", "abajo"), "divisor.rl": ("R_L", "Ω", "en paralelo con R_2"), "vout": ("V_out", "V", ""), "serie": ("Serie", "", "", "E6:E6", "E12:E12", "E24:E24", "E48:E48", "E96:E96", "E192:E192"), "r_total": ("R_1 + R_2", "Ω", "aproximada"),
    "wheatstone.r1": ("R_1", "Ω", "arriba, rama B"), "wheatstone.r2": ("R_2", "Ω", "abajo, rama B"), "r3": ("R_3", "Ω", "arriba, rama C"), "r4": ("R_4", "Ω", "abajo, rama C"), "vs": ("V_s", "V", "del puente"),
    "puente-galgas.r": ("R", "Ω", "de la galga"), "gf": ("GF", "", "factor de galga"), "deformacion": ("ε", "", "0.001 son 1000 µε"), "configuracion": ("Puente", "", "", "1/4:Una galga", "1/2:Dos, ±ε", "completo:Cuatro"), "hilos": ("Hilos", "", "hasta la galga: 0, 2 o 3", "int"), "r_hilo": ("R de cada hilo", "Ω", ""),
    "vth": ("V_th", "V", ""), "rth": ("R_th", "Ω", ""), "in_": ("I_N", "A", "en lugar de V_th"), "rn": ("R_N", "Ω", "en lugar de R_th"), "rl": ("R_L", "Ω", "la carga"),
    "tipo": ("Tengo", "", "", "V:Fuente de tensión", "I:Fuente de corriente"), "valor": ("Valor", "", "en V o en A"), "r": ("R", "Ω", ""),
    "ramas": ("Ramas", "", "V : R, o solo «0.5 A», o solo «10 ohm»"),
    "caso": ("La que sobra", "", "", "paralelo_V:En paralelo con la fuente de V", "serie_I:En serie con la fuente de I"), "fuente": ("Fuente", "", "en V o en A"), "elemento-superfluo.r": ("R", "Ω", "la otra: en serie con V o en paralelo con I"), "rs": ("La que sobra", "Ω", ""),
    "lc-geo.tipo": ("Es", "", "", "placas:Condensador de placas", "solenoide:Solenoide", "mutua:Bobinas acopladas"), "A": ("A", "=m²", "o «4 cm2»"), "d": ("d", "=m", "entre placas, o «0.1 mm»"), "N": ("N", "", "vueltas"), "lc-geo.l": ("ℓ", "=m", "del solenoide, o «5 cm»"), "lc-geo.k": ("k", "", "acoplo, de 0 a 1"),
    "L1": ("L_1", "H", ""), "L2": ("L_2", "H", ""), "er": ("ε_r", "", "del dieléctrico"), "ur": ("μ_r", "", "del núcleo"),
    "elementos": ("Elementos", "", "R=…; L=…; C=…"), "f": ("f", "Hz", ""),
    "op": ("Operación", "", "", "suma:A + B", "resta:A − B", "producto:A · B", "cociente:A / B"), "a_mag": ("|A|", "", ""), "a_fase": ("Fase de A", "=°", ""), "b_mag": ("|B|", "", ""), "b_fase": ("Fase de B", "=°", ""),
    "vrms": ("V", "V", "eficaz"), "irms": ("I", "A", "eficaz"), "phi": ("φ", "=°", "lo que V adelanta a I"), "potencia-ac.f": ("f", "Hz", "para corregir"), "fp_obj": ("fp buscado", "", "para hallar C"), "potencia-ac.p": ("P", "W", "activa; o la corriente"), "potencia-ac.fp": ("fp", "", "en retardo; o el ángulo"),
    "topo": ("Circuito", "", "", "serie:En serie", "paralelo:En paralelo"), "l": ("L", "H", ""), "c": ("C", "F", ""),
    "forma": ("Forma", "", "", "seno:Senoide", "cuadrada:Cuadrada ±", "triangular:Triangular", "pwm:Pulsos de 0 a V_p"), "vp": ("V_p", "V", "de pico"), "duty": ("D", "", "ciclo de trabajo, para los pulsos"),
    "rc-tau.r": ("R", "Ω", ""), "rc-tau.c": ("C", "F", ""), "rc-tau.l": ("L", "H", "en lugar de C"), "rc-tau.t": ("t", "s", "para saber cuánto vale"), "objetivo": ("Valor final", "", "V en C, o A en L"), "inicial": ("Valor inicial", "", "vacío: 0"), "hasta": ("Llegar a", "", "para saber cuándo"),
    "rlc-2.serie": ("Circuito", "", "", "True:En serie: sale v_C", "False:En paralelo: sale i_L"),
    "zir-zsr.r": ("R", "Ω", ""), "v0": ("V_0", "V", "escalón en t = 0"), "vc0": ("v_C(0)", "V", ""), "il0": ("i_L(0)", "A", ""), "t": ("t", "s", ""),
    "num": ("Numerador", "", "de H(s), de mayor a menor grado", "list"), "den": ("Denominador", "", "de H(s): «0.001; 1» es 0,001·s + 1", "list"),
    "excitacion": ("Entrada", "", "suma de «escalon : A : t0», «rampa : m : t0», «exp : A : a : t0» y «pulso : A : t0 : t1»", "rows"), "tiempos": ("t", "=s", "uno solo: la curva hasta ahí", "list"),
    "fourier-filtro.forma": ("Forma", "", "", "cuadrada:Cuadrada ±A", "triangular:Triangular de 0 a A"), "amplitud": ("A", "V", ""), "periodo": ("T", "s", "periodo"), "potencia_min": ("Potencia", "", "que se quiere recoger, de 0 a 1"), "max_armonicos": ("Hasta el armónico", "", "", "int"),
    "convencion-rms-pico.valor": ("Valor", "", ""),
    "convencion-rms-pico.origen": ("Es", "", "", "rms:Eficaz", "pico:De pico", "pico_a_pico:Pico a pico", "medio_rectificado:Media rectificada", "dbv:dBV", "dbu:dBu", "dbm:dBm"),
    "convencion-rms-pico.destino": ("Lo quiero en", "", "", "rms:Eficaz", "pico:De pico", "pico_a_pico:Pico a pico", "medio_rectificado:Media rectificada", "dbv:dBV", "dbu:dBu", "dbm:dBm"),
    "convencion-rms-pico.forma": ("Forma", "", "", "senoidal:Senoide", "cuadrada:Cuadrada ±", "triangular:Triangular", "pulsos:Pulsos de 0 a V_p"),
    "convencion-rms-pico.unidad": ("Unidad", "", "", "V:V", "A:A"), "convencion-rms-pico.duty": ("D", "", "ciclo de trabajo, para los pulsos"),
    "convencion-rms-pico.r_ref": ("R", "=Ω", "para los dBm"), "convencion-rms-pico.fase_deg": ("Fase", "=°", ""),
    "convencion-rms-pico.referencia_origen": ("Respecto al", "", "", "cos:Coseno", "sin:Seno"), "convencion-rms-pico.referencia_destino": ("La quiero respecto al", "", "", "cos:Coseno", "sin:Seno"),
    "convencion-rms-pico.tiempo_origen": ("Fasores con", "", "", "e+jwt:e^(jωt)", "e-jwt:e^(−jωt)"), "convencion-rms-pico.tiempo_destino": ("Y los quiero con", "", "", "e+jwt:e^(jωt)", "e-jwt:e^(−jωt)"),
    "teoremas.circuito": ("Circuito", "", "una pieza por línea", "netlist"), "teoremas.regimen": ("Régimen", "", "", "dc:Continua", "transitorio:Transitorio", "sinusoidal:Senoidal"),
    "teoremas.pide_potencia": ("Se pide una potencia", "", "", "bool"), "teoremas.periodica": ("La entrada es periódica", "", "", "bool"),
    "reciprocidad.circuito": ("Circuito", "", "una pieza por línea", "netlist"), "reciprocidad.puerto_a": ("Puerto A", "", "sus dos nodos: «a 0»"),
    "reciprocidad.puerto_b": ("Puerto B", "", "sus dos nodos"), "reciprocidad.modo": ("Se aplica", "", "", "corriente_tension:Corriente, y se mide V", "tension_corriente:Tensión, y se mide I"),
    "reciprocidad.excitacion": ("Valor", "", "en A o en V"),
}

RESULTS: dict[str, tuple[str, str, str]] = {
    "V": ("V", "V", ""), "I": ("I", "A", ""), "R": ("R", "Ω", ""), "P": ("P", "W", ""), "Req": ("Equivalente", "Ω", ""), "Leq": ("Equivalente", "H", ""), "Ceq": ("Equivalente", "F", ""),
    "Rab": ("R_ab", "Ω", ""), "Rbc": ("R_bc", "Ω", ""), "Rca": ("R_ca", "Ω", ""), "Ra": ("R_a", "Ω", "del centro al nodo a"), "Rb": ("R_b", "Ω", ""), "Rc": ("R_c", "Ω", ""),
    "Vout": ("V_out", "V", ""), "error": ("Baja por la carga", "%", ""), "RL_min_1": ("R_L para bajar un 1 %", "Ω", "99 veces R_1 ‖ R_2"), "candidatos": ("Parejas", "", "la más cercana, primero"), "R1": ("R_1", "Ω", ""), "R2": ("R_2", "Ω", ""), "error_rel": ("Error", "%", ""),
    "equilibrio": ("¿Equilibrado?", "", "R_1·R_4 = R_2·R_3"), "R4_equilibrio": ("R_4 de equilibrio", "Ω", "R_2·R_3/R_1"), "potencia-ac.I": ("I", "A", "eficaz"), "Vdiag": ("V_B − V_C", "V", "entre los puntos medios"),
    "Vo": ("V_o", "V", ""), "Vo_lineal": ("V_o, aproximada", "V", "proporcional a ε"), "no_linealidad": ("No linealidad", "%", ""), "sensibilidad": ("dV_o/dε", "V", "por unidad de ε"), "Vo_sin_deformacion": ("V_o con ε = 0", "V", "por los hilos"), "deformacion_aparente": ("ε aparente", "", "lo que parecen los hilos"),
    "Vth": ("V_th", "V", ""), "Rth": ("R_th", "Ω", ""), "In": ("I_N", "A", ""), "Rn": ("R_N", "Ω", ""), "th-norton.V": ("V en R_L", "V", ""), "th-norton.I": ("I en R_L", "A", ""),
    "thevenin-carga.V": ("V en la carga", "V", ""), "thevenin-carga.I": ("I en la carga", "A", ""), "thevenin-carga.P": ("P en la carga", "W", ""), "Pmax": ("P máxima", "W", "con R_L = R_th"), "rendimiento": ("Rendimiento", "%", "P en la carga / P total"), "Vm": ("V_m", "V", "del nodo común"),
    "V_carga": ("V en la carga", "V", ""), "V_carga_sin": ("Sin ella", "V", ""), "superfluo": ("¿Sobra?", "", "para la carga"), "potencia_fuente": ("P de la fuente", "W", ""), "potencia_fuente_sin": ("P sin ella", "W", "esta sí cambia"),
    "C": ("C", "F", ""), "L": ("L", "H", ""), "M": ("M", "H", ""),
    "Z": ("Z", "Ω", ""), "Z_mod": ("|Z|", "Ω", ""), "Z_fase_deg": ("Fase de Z", "°", "V respecto a I"), "Y_mod": ("|Y|", "S", ""), "mag": ("Módulo", "", ""), "fase_deg": ("Fase", "°", ""), "rect": ("Binómica", "", ""),
    "potencia-ac.P": ("P", "W", "activa"), "Q": ("Q", "", ""), "potencia-ac.Q": ("Q", "=var", "reactiva"), "S": ("S", "=VA", "aparente"), "fp": ("Factor de potencia", "", ""), "potencia-ac.C": ("C", "F", "en paralelo, para el fp buscado"),
    "f0": ("f_0", "Hz", ""), "BW": ("Ancho de banda", "Hz", "f_2 − f_1"), "f1": ("f_1", "Hz", "−3 dB"), "f2": ("f_2", "Hz", "−3 dB"), "sobretension": ("Sobretensión", "", "V en L o C entre la de la fuente; en paralelo, corrientes"),
    "Vrms": ("V eficaz", "V", ""), "Vmed": ("V media", "V", "rectificada"), "Ff": ("Factor de forma", "", "eficaz / media"), "Fc": ("Factor de cresta", "", "pico / eficaz"),
    "tau": ("τ", "s", ""), "tr_10_90": ("Subida, 10–90 %", "s", "2,2·τ"), "ts_1": ("Hasta el 1 %", "s", "4,6·τ"), "valor_t": ("Valor en t", "V", ""), "corriente_t": ("Valor en t", "A", ""), "t_hasta": ("Llega en", "s", ""),
    "w0": ("ω_0", "rad/s", ""), "alfa": ("α", "=1/s", ""), "zeta": ("ζ", "", ""), "regimen": ("Régimen", "", ""), "raices": ("Raíces", "", "en 1/s"), "tipo": ("Régimen", "", ""), "wd": ("ω_d", "rad/s", "la de la oscilación"), "Mp": ("Sobrepico", "%", ""), "tp": ("Tiempo de pico", "s", ""), "ts_2": ("Hasta el 2 %", "s", "4/(ζ·ω_0)"),
    "ZIR": ("Entrada nula", "V", "lo que hace el estado inicial"), "ZSR": ("Estado nulo", "V", "lo que hace el escalón"), "total": ("v_C(t)", "V", "la suma"), "amortiguamiento": ("Régimen", "", ""), "curva": ("v_C(t)", "", ""),
    "y": ("y(t)", "", ""), "estable": ("¿Estable?", "", ""), "K": ("Armónico necesario", "", "hasta él se recoge esa potencia"), "potencia_total": ("Potencia media", "=V²", "V eficaz al cuadrado"), "dc_in": ("Media a la entrada", "V", ""), "dc_out": ("Media a la salida", "V", ""), "fourier-filtro.w0": ("ω_0", "rad/s", ""),
    "armonicos": ("Armónicos", "", "los primeros"), "muestras": ("Un periodo", "", ""),
    "convencion-rms-pico.convertido": ("Resultado", "", ""), "convencion-rms-pico.rms": ("Eficaz", "", ""), "convencion-rms-pico.pico": ("De pico", "", ""),
    "convencion-rms-pico.pico_a_pico": ("Pico a pico", "", ""), "convencion-rms-pico.medio_rectificado": ("Media rectificada", "", ""),
    "convencion-rms-pico.factor_cresta": ("Factor de cresta", "", "pico / eficaz"), "convencion-rms-pico.factor_forma": ("Factor de forma", "", "eficaz / media"),
    "convencion-rms-pico.fase_destino_deg": ("Fase convertida", "°", ""),
    "teoremas.lineal": ("¿Es lineal?", "", ""), "teoremas.fuentes": ("Fuentes independientes", "", ""), "teoremas.dependientes": ("Fuentes dependientes", "", ""),
    "teoremas.reactivos": ("Bobinas y condensadores", "", ""), "teoremas.no_lineales": ("No lineales", "", ""), "teoremas.teoremas": ("Teoremas y métodos", "", ""),
    "reciprocidad.reciproca": ("¿Es recíproca?", "", ""), "reciprocidad.Z21": ("Z_21", "Ω", "V en B entre I en A"), "reciprocidad.Z12": ("Z_12", "Ω", "V en A entre I en B"),
    "reciprocidad.Y21": ("Y_21", "S", "I en B entre V en A"), "reciprocidad.Y12": ("Y_12", "S", "I en A entre V en B"), "reciprocidad.V_b": ("V en B", "V", "al excitar A"),
    "reciprocidad.V_a": ("V en A", "V", "al excitar B"), "reciprocidad.I_b": ("I en B", "A", "al excitar A"), "reciprocidad.I_a": ("I en A", "A", "al excitar B"),
    "reciprocidad.tiene_dependientes": ("¿Hay fuentes dependientes?", "", ""),
}

TABLES: dict[str, tuple[tuple[str, str], ...]] = {
    "zir-zsr.curva": (("t", "s"), ("v_C", "V")), "excitacion-general.y": (("t", "s"), ("y", "")),
    "fourier-filtro.armonicos": (("n", ""), ("f", "Hz"), ("Entrada", "V"), ("|H|", ""), ("∠H", "°"), ("Salida", "V"), ("Potencia recogida", "%")), "fourier-filtro.muestras": (("t", "s"), ("Entrada", "V"), ("Salida", "V")),
    "teoremas.teoremas": (("Método", ""), ("¿Vale?", ""), ("Por qué", ""), ("No vale si", "")),
}

REPEATED: set[str] = set()

__all__ = ["EXAMPLES", "FIELDS", "GROUPS", "REPEATED", "RESULTS", "TABLES", "TITLES", "VARIANTS"]
