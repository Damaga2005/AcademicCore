# SPDX-License-Identifier: MIT
"""Los enunciados de los ejercicios de Física. Aquí no hay soluciones ni cuentas: cada enunciado dice qué operación del
motor lo resuelve, qué datos lleva y qué resultado se pide.

``data``: nombre en el texto → «dónde va|unidad en que se da|valores posibles». Un «-» delante de «dónde va» cambia el
signo (las distancias a la izquierda de una lente). ``fixed``: lo que el enunciado da por dicho sin número («parte del
reposo» es ``v0=0``)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Form:
    op: str
    case: str
    text: str
    data: dict[str, str]
    asked: str                                              # el resultado del motor que se pide
    hints: tuple[str, ...]
    fixed: str = ""                                         # «x0=0 v0=0»


TOPICS = (("cinematica", "Cinemática"), ("dinamica", "Dinámica"), ("energia", "Trabajo y energía"), ("choques", "Choques y sistemas"), ("rotacion", "Rotación"), ("ondas", "Oscilaciones y ondas"),
          ("calor", "Calor y termodinámica"), ("gravitacion", "Gravitación y fluidos"), ("electrostatica", "Electrostática"), ("condensadores", "Condensadores"), ("corriente", "Corriente continua"),
          ("magnetismo", "Magnetismo"), ("induccion", "Inducción"), ("ondas_em", "Ondas electromagnéticas"), ("optica", "Óptica geométrica"), ("optica_ondulatoria", "Óptica ondulatoria"), ("moderna", "Física moderna"))

_MRU, _GIRO, _COLISION = "calculadora_cinematica_mru_mrua_parabolico", "calculadora_moviment_circular_mcu_mcua", "colision_dos_cuerpos_1d"
_PLANO, _OSC, _TUBOS = "calculadora_dinamica_newton_general", "calculadora_vibracions_ones_harmonica_optica", "calculadora_ones_estacionaries_tubs"
_GRAV, _AGUA, _DISTR = "calculadora_camp_gravitatori_newtonia", "calculadora_hidrostatica_arquimedes", "potencial_distribucions_continues_canoniques"
_CAP, _DIEL, _FUERZA = "capacitat_geometries_fonamentals", "condensador_amb_dielectric_polaritzacio", "energia_densitat_i_forca_condensador"
_RED, _RC, _HILO, _MASA = "associacio_resistencies_xarxes", "transitori_circuit_rc_carrega_descarrega", "camp_fil_rectilini_i_espira_poligonal", "moviment_carrega_camp_magnetic"
_LENTE, _SNELL, _LUPA = "calculadora_lents_primes_i_dioptres", "calculadora_snell_reflexio_total", "instrumentos_opticos_aumentos"
_YOUNG, _DIFR, _POLAR = "calculadora_interferencia_young_films", "calculadora_difraccio_fraunhofer_i_xarxes", "calculadora_polaritzacio_malus_brewster"
_FOTO, _NUCLEO, _RELAT = "calculadora_efecte_fotoelectric_compton", "calculadora_fisica_nuclear_i_particules", "calculadora_fisica_relativista_especial"
_G = {"g": "g|m/s²|9.81"}
_E, _MP, _ME = "1.602176634e-19", "1.67262192e-27", "9.1093837e-31"

FORMS: dict[tuple[str, str], tuple[Form, ...]] = {
    # -- Cinemática
    ("cinematica", "facil"): (
        Form(_MRU, "mru", "Un tren circula a {v} constantes. ¿Qué distancia recorre en {t}?", {"v": "v|km/h|90 108 144 180", "t": "t|min|5 8 12 20"}, "distancia_recorrida_m", ("La velocidad no cambia.", "d = v·t, con la velocidad en m/s y el tiempo en segundos.")),
        Form(_MRU, "mrua", "Un coche que va a {v0} acelera a {a} durante {t}. ¿Qué velocidad alcanza?", {"v0": "v0|m/s|5 8 10 12", "a": "a|m/s²|1.5 2 2.5", "t": "t|s|4 5 6 8"}, "v_final_m_s", ("La velocidad crece lo mismo cada segundo.", "v = v₀ + a·t")),
        Form(_GIRO, "mcu", "Un disco de {R} de radio gira a {w}. ¿Qué velocidad lleva un punto del borde?", {"R": "radio_m|cm|12 15 20 30", "w": "omega_rad_s|rad/s|4 6 10 15"}, "v_lineal_m_s", ("La velocidad lineal es proporcional al radio.", "v = ω·R")),
    ),
    ("cinematica", "media"): (
        Form(_MRU, "caida_libre", "Se deja caer una piedra desde {h} de altura. ¿Cuánto tarda en llegar al suelo? Toma g = {g}.", {"h": "y0|m|20 45 60 80", **_G}, "tiempo_impacto_suelo_s", ("Parte del reposo y cae con aceleración g.", "h = ½·g·t²: despeja t."), "v0=0"),
        Form(_MRU, "mrua", "Un coche que va a {v0} frena a {a} hasta pararse. ¿Qué distancia recorre mientras frena?", {"v0": "v0|km/h|54 72 90 108", "a": "-a|m/s²|4 5 6"}, "distancia_frenado_m", ("La velocidad final es cero.", "v² = v₀² − 2·a·d")),
        Form(_GIRO, "mcua", "Un volante gira a {w0} y acelera a {al} durante {t}. ¿Qué ángulo gira en ese tiempo, en radianes?", {"w0": "omega0_rad_s|rad/s|2 3 5", "al": "alpha_rad_s2|rad/s²|0.5 1.5 2", "t": "t|s|3 4 6"}, "theta_final_rad", ("Es como un movimiento acelerado en línea recta, con ángulos.", "θ = ω₀·t + ½·α·t²"), "theta0_deg=0"),
        Form(_MRU, "tiro_vertical", "Se lanza una pelota hacia arriba a {v0} desde una altura de {y0}. ¿Hasta qué altura sobre el suelo llega? Toma g = {g}.", {"v0": "v0|m/s|12 15 18 20", "y0": "y0|m|1.5 2 10"} | _G, "altura_maxima_y_max_m", ("Arriba del todo la velocidad es cero.", "h = y₀ + v₀²/(2·g)")),
    ),
    ("cinematica", "dificil"): (
        Form(_MRU, "tiro_parabolico", "Se lanza un proyectil a {v0} con un ángulo de {th} desde lo alto de un acantilado de {y0}. ¿A qué distancia horizontal cae? Toma g = {g}.", {"v0": "v0|m/s|20 25 30", "th": "angulo_deg|°|25 35 40 50", "y0": "y0|m|20 35 50"} | _G, "alcance_maximo_x_max_m", ("Halla primero cuánto tiempo está en el aire, con el movimiento vertical.", "0 = y₀ + v₀·sen θ·t − ½·g·t²; después x = v₀·cos θ·t"), "x0=0"),
        Form("cruce_rio_relativo", "", "Una barca que navega a {vb} respecto al agua cruza un río de {d} de ancho con una corriente de {vr}. Quiere llegar justo enfrente. ¿Cuánto tarda en cruzar?", {"vb": "v_barca|m/s|4 5 6", "d": "ancho|m|120 200 300", "vr": "v_rio|m/s|1.5 2 3"}, "cruce_enfrente.tiempo_segundos", ("Tiene que apuntar aguas arriba para compensar la corriente.", "La velocidad con que avanza hacia la otra orilla es √(v_barca² − v_río²)."), "en_kmh=0"),
        Form(_GIRO, "mcua", "Una rueda de {R} de radio parte del reposo con aceleración angular de {al}. ¿Qué aceleración total tiene un punto del borde a los {t}?", {"R": "radio_m|cm|20 30 40", "al": "alpha_rad_s2|rad/s²|1.5 2 2.5", "t": "t|s|1.5 2 3"}, "aceleracion_total_m_s2", ("Hay aceleración tangencial y aceleración normal, y son perpendiculares.", "a_t = α·R, a_n = ω²·R y a = √(a_t² + a_n²)"), "omega0_rad_s=0"),
    ),
    # -- Dinámica
    ("dinamica", "facil"): (
        Form("impulso_y_momento_lineal", "", "Una pelota de {m} pasa del reposo a {v} en {t}. ¿Qué fuerza media ha recibido?", {"m": "m|g|150 200 420", "v": "v_final.0|m/s|15 20 25", "t": "delta_t|ms|10 20 50"}, "fuerza_media_modulo", ("El impulso es el cambio de la cantidad de movimiento.", "F·Δt = m·Δv"), "v_inicial.0=0 v_inicial.1=0 v_inicial.2=0 v_final.1=0 v_final.2=0"),
        Form(_PLANO, "", "Un bloque de {m} está sobre un plano inclinado {th}. ¿Cuánto vale la fuerza normal? Toma g = {g}.", {"m": "masa_kg|kg|2 5 8 12", "th": "angulo_plano_deg|°|15 20 35 40", "g": "gravedad_m_s2|m/s²|9.81"}, "fuerza_normal_N", ("Descompón el peso en paralelo y perpendicular al plano.", "N = m·g·cos θ"), "fuerza_externa_paralela_N=0"),
    ),
    ("dinamica", "media"): (
        Form(_PLANO, "", "Un bloque de {m} baja por un plano inclinado {th} con un rozamiento cinético de coeficiente {mu}. ¿Con qué aceleración baja? Toma g = {g}.", {"m": "masa_kg|kg|2 5 8", "th": "angulo_plano_deg|°|30 35 40 50", "mu": "coeficiente_rozamiento_cinetico||0.1 0.15 0.2 0.25", "g": "gravedad_m_s2|m/s²|9.81"}, "aceleracion_m_s2", ("Hacia abajo tira una parte del peso y hacia arriba frena el rozamiento.", "a = g·(sen θ − μ·cos θ)"), "fuerza_externa_paralela_N=0 coeficiente_rozamiento_estatico=0.3"),
        Form("curva_peraltada_rozamiento", "", "Una curva de {R} de radio tiene un peralte de {th}. ¿A qué velocidad se puede tomar sin necesitar rozamiento? Toma g = {g}.", {"R": "R|m|60 80 120 200", "th": "theta_grados|°|10 15 20 25"} | _G, "velocidad_optima_m_s", ("La componente horizontal de la normal es la fuerza centrípeta.", "tan θ = v²/(g·R)"), "cilindro_vertical=0"),
        Form("friccion_viscosa_1d", "", "Un cuerpo de {m} se mueve a {v0} en un fluido que lo frena con una fuerza b·v, con b = {b}. ¿Qué velocidad lleva a los {t}?", {"m": "m|kg|0.5 1 2", "v0": "v0|m/s|8 10 12", "b": "b|kg/s|0.1 0.2 0.4", "t": "t|s|2 4 5"}, "velocidad_t", ("La velocidad cae de forma exponencial.", "v = v₀·e^(−b·t/m)")),
    ),
    ("dinamica", "dificil"): (
        Form("curva_peraltada_rozamiento", "", "Una curva de {R} de radio con peralte de {th} tiene un coeficiente de rozamiento de {mu}. ¿Cuál es la velocidad máxima sin derrapar? Toma g = {g}.", {"R": "R|m|60 80 120", "th": "theta_grados|°|8 10 15", "mu": "mu_e||0.3 0.4 0.5"} | _G, "velocidad_maxima_m_s", ("A la velocidad máxima el rozamiento apunta hacia dentro de la curva y vale μ·N.", "v² = g·R·(sen θ + μ·cos θ)/(cos θ − μ·sen θ)"), "cilindro_vertical=0"),
        Form("atwood_con_inercia_polea", "", "De una polea con forma de disco de {M} cuelgan {m1} por un lado y {m2} por el otro. La cuerda no desliza. ¿Con qué aceleración se mueven? Toma g = {g}.", {"M": "M_polea|kg|1 2 4", "m1": "m1|kg|1 1.5 2", "m2": "m2|kg|3 4 5"} | _G, "aceleracion_a_m_s2", ("Las tensiones de los dos lados son distintas: su diferencia hace girar la polea.", "a = (m₂ − m₁)·g/(m₁ + m₂ + M/2)")),
    ),
    # -- Trabajo y energía
    ("energia", "facil"): (
        Form("pendulo_vertical_huygens", "suelta_con_angulo", "Un péndulo de {R} de largo se suelta con la cuerda horizontal. ¿Qué velocidad lleva abajo del todo? Toma g = {g}.", {"R": "R|m|0.5 0.8 1.2 1.5"} | _G, "velocidad_fondo_m_s", ("La energía potencial se convierte en cinética.", "m·g·L = ½·m·v²"), "theta0_grados=90"),
        Form("trabajo_y_potencia", "fuerza_constante", "Una fuerza de {Fx} en horizontal y {Fy} en vertical arrastra una caja {d} por un suelo horizontal. ¿Qué trabajo hace?", {"Fx": "F.0|N|10 25 40", "Fy": "F.1|N|5 8 15", "d": "r_final.0|m|3 4 6"}, "trabajo", ("Solo trabaja la parte de la fuerza que va en la dirección del movimiento.", "W = Fₓ·d"), "F.2=0 r_inicial.0=0 r_inicial.1=0 r_inicial.2=0 r_final.1=0 r_final.2=0"),
    ),
    ("energia", "media"): (
        Form("pendulo_vertical_huygens", "suelta_con_angulo", "Una bola de {m} cuelga de una cuerda de {R} y se suelta a {th} de la vertical. ¿Qué tensión hay en la cuerda al pasar por el punto más bajo? Toma g = {g}.", {"m": "m|g|200 500 800", "R": "R|m|0.8 1 1.5", "th": "theta0_grados|°|30 40 60"} | _G, "tension_fondo_N", ("Halla primero la velocidad abajo con la energía.", "T − m·g = m·v²/L, con v² = 2·g·L·(1 − cos θ)")),
        Form("pendulo_vertical_huygens", "vuelta_completa", "Una bola atada a una cuerda de {R} da vueltas en un plano vertical. ¿Qué velocidad mínima necesita abajo para completar la vuelta? Toma g = {g}.", {"R": "R|m|0.4 0.6 0.9 1.2"} | _G, "velocidad_minima_fondo_vB", ("Arriba, en el caso justo, la tensión es cero.", "v_arriba² = g·L, y después conserva la energía entre arriba y abajo.")),
    ),
    ("energia", "dificil"): (
        Form("despegue_cupula_esferica", "", "Un objeto parte casi del reposo desde lo alto de una cúpula esférica lisa de {R} de radio. ¿Qué velocidad lleva cuando pierde el contacto? Toma g = {g}.", {"R": "R|m|2 5 8 12"} | _G, "velocidad_despegue_m_s", ("Se despega cuando la normal se hace cero.", "cos θ = 2/3 y v² = g·R·cos θ")),
        Form("choque_con_muelle_1d", "", "Un carrito de {m1} a {v1} alcanza a otro de {m2} que va a {v2} en el mismo sentido y lleva delante un muelle de {k}. ¿Cuánto se comprime el muelle como máximo?", {"m1": "m1|kg|2 3 4", "v1": "v1i|m/s|6 8 10", "m2": "m2|kg|5 6 8", "v2": "v2i|m/s|1 2 3", "k": "k|N/m|800 1200 2000"}, "compresion_maxima_muelle_m", ("En la compresión máxima los dos carritos van a la misma velocidad: la del centro de masas.", "½·μ·(v₁ − v₂)² = ½·k·x², con μ = m₁·m₂/(m₁ + m₂)")),
    ),
    # -- Choques y sistemas
    ("choques", "facil"): (
        Form(_COLISION, "", "Un vagón de {m1} a {v1} choca con otro de {m2} parado y quedan enganchados. ¿A qué velocidad salen?", {"m1": "m1|t|10 15 20", "v1": "v1i|m/s|2 3 5", "m2": "m2|t|12 25 30"}, "v1f", ("Se conserva la cantidad de movimiento.", "m₁·v₁ = (m₁ + m₂)·v"), "e=0 v2i=0"),
        Form(_COLISION, "", "Un cuerpo de {m1} va a {v1} hacia otro de {m2} que está parado. ¿A qué velocidad se mueve el centro de masas de los dos?", {"m1": "m1|kg|1 2 3", "v1": "v1i|m/s|4 6 9", "m2": "m2|kg|4 5 7"}, "V_CM", ("El centro de masas se mueve como si toda la masa estuviera en él.", "V = (m₁·v₁ + m₂·v₂)/(m₁ + m₂)"), "v2i=0"),
    ),
    ("choques", "media"): (
        Form(_COLISION, "", "Una bola de {m1} a {v1} choca de frente y de forma elástica con otra de {m2} parada. ¿Qué velocidad lleva la primera después? Da el signo: positivo si sigue hacia delante.", {"m1": "m1|g|200 300 500", "v1": "v1i|m/s|2 3 4", "m2": "m2|g|400 600 900"}, "v1f", ("Se conservan la cantidad de movimiento y la energía.", "v₁' = v₁·(m₁ − m₂)/(m₁ + m₂)"), "e=1 v2i=0"),
        Form("masa_reducida_y_dos_cuerpos", "resorte_acoplado", "Dos carritos de {m1} y {m2} están unidos por un muelle de {k} en un carril sin rozamiento. ¿Con qué periodo oscilan?", {"m1": "m1|kg|1 1.5 2", "m2": "m2|kg|2.5 3 4", "k": "k|N/m|200 300 500"}, "periodo_T", ("Se mueven los dos: usa la masa reducida.", "T = 2π·√(μ/k), con μ = m₁·m₂/(m₁ + m₂)")),
    ),
    ("choques", "dificil"): (
        Form(_COLISION, "", "Un coche de {m1} a {v1} choca por detrás con otro de {m2} que va a {v2} en el mismo sentido. El coeficiente de restitución es {e}. ¿Qué velocidad lleva el segundo después del choque?", {"m1": "m1|kg|1200 1500 1800", "v1": "v1i|km/h|72 90 108", "m2": "m2|kg|900 1000 1100", "v2": "v2i|km/h|36 45 54", "e": "e||0.2 0.3 0.4"}, "v2f", ("Una ecuación es la cantidad de movimiento y la otra la velocidad con que se separan.", "v₂' − v₁' = e·(v₁ − v₂)")),
        Form(_COLISION, "", "Una bala de {m1} a {v1} se incrusta en un bloque de {m2} parado. ¿Cuánta energía cinética se pierde? Da la variación con su signo.", {"m1": "m1|g|8 10 15", "v1": "v1i|m/s|250 300 400", "m2": "m2|kg|1 2 3"}, "variacion_energia_cinetica", ("En un choque así se conserva la cantidad de movimiento, pero no la energía.", "ΔE = −½·μ·v₁², con μ = m₁·m₂/(m₁ + m₂)"), "e=0 v2i=0"),
    ),
    # -- Rotación
    ("rotacion", "facil"): (
        Form("momento_inercia_geometrias", "cilindro_macizo_eje", "¿Cuál es el momento de inercia de un cilindro macizo de {M} y {R} de radio respecto a su eje?", {"M": "M|kg|2 5 8", "R": "R|cm|10 15 25"}, "momento_inercia_I", ("En un cilindro macizo la masa está repartida por todo el radio.", "I = ½·M·R²")),
        Form("teorema_steiner", "", "Un cuerpo de {M} tiene un momento de inercia de {I} respecto a su centro de masas. ¿Cuánto vale respecto a un eje paralelo a {d}?", {"M": "M|kg|2 3 5", "I": "I_CM|kg·m²|0.4 1 1.5", "d": "d|cm|20 40 50"}, "I_O", ("Al alejar el eje del centro de masas el momento de inercia crece.", "I = I_CM + M·d²")),
    ),
    ("rotacion", "media"): (
        Form("energia_solido_rodante", "esfera_maciza", "Una bola maciza rueda sin deslizar desde una altura de {h}, partiendo del reposo. ¿Con qué velocidad llega abajo? Toma g = {g}.", {"h": "h|m|0.5 0.8 1.2 2"} | _G, "v_CM", ("La energía potencial se reparte entre trasladarse y girar.", "m·g·h = ½·m·v² + ½·I·ω², con I = (2/5)·m·R² y ω = v/R")),
        Form("rotacion_radio_variable", "", "Una bola atada a una cuerda gira a {w} en un círculo de {R1}. Se tira de la cuerda hasta que el radio es de {R2}. ¿A qué velocidad angular gira ahora?", {"w": "omega1|rad/s|2 3 5", "R1": "R1|m|0.8 1 1.2", "R2": "R2|m|0.3 0.4 0.5"}, "omega2_rad_s", ("La cuerda no hace momento respecto al centro: se conserva el momento cinético.", "ω₁·R₁² = ω₂·R₂²")),
    ),
    ("rotacion", "dificil"): (
        Form("rodadura_plano_inclinado", "cilindro_macizo", "Un cilindro macizo de {M} rueda sin deslizar por un plano inclinado {th}. ¿Cuánto vale la fuerza de rozamiento? Toma g = {g}.", {"M": "M|kg|2 3 6", "th": "theta_grados|°|15 20 25"} | _G, "fuerza_rozamiento_Fr", ("El rozamiento es el que hace girar el cilindro; no vale μ·N.", "a = (2/3)·g·sen θ, y F·R = I·a/R"), "mu=0.4"),
        Form("cilindro_deslizamiento_a_rodadura", "esfera_maciza", "Se lanza una bola de bolos a {v0} sin girar. El rozamiento con la pista es de {mu}. ¿Cuánto tarda en rodar sin deslizar? Toma g = {g}.", {"v0": "v0|m/s|5 7 8", "mu": "mu||0.1 0.15 0.2"} | _G, "tiempo_hasta_rodadura_s", ("El rozamiento frena la bola y a la vez la hace girar.", "Rueda cuando v = ω·R: v₀ − μ·g·t = (5/2)·μ·g·t")),
        Form("frenado_zapata_cilindro", "", "Un volante cilíndrico de {M} y {R} de radio gira a {n}. Se le aprieta una zapata con {F}, con un rozamiento de {mu}. ¿Cuánto tarda en pararse?", {"M": "M|kg|80 120 200", "R": "R|cm|40 50 80", "n": "rpm|rpm|300 600 900", "F": "F|N|400 500 800", "mu": "mu||0.2 0.3 0.4"}, "tiempo_frenado_segundos", ("El rozamiento hace un par que frena el volante.", "μ·F·R = ½·M·R²·α, y después t = ω/α")),
    ),
    # -- Oscilaciones y ondas
    ("ondas", "facil"): (
        Form(_OSC, "pendulo", "¿Qué periodo tiene un péndulo de {L} de largo en oscilaciones pequeñas? Toma g = {g}.", {"L": "longitud_pendulo_L_m|cm|40 60 90 150", "g": "g_m_s2|m/s²|9.81"}, "periodo_s", ("No depende de la masa ni, si es pequeña, de la amplitud.", "T = 2π·√(L/g)")),
        Form("oscilador_armonico_simple", "muelle", "Una masa de {m} cuelga de un muelle de {k}. ¿Con qué periodo oscila?", {"m": "m|g|200 250 500", "k": "k|N/m|40 80 200"}, "periodo_T0", ("Cuanto más rígido es el muelle, más rápido oscila.", "T = 2π·√(m/k)")),
        Form(_OSC, "onda_f", "Una onda sonora de {f} tiene una longitud de onda de {l}. ¿A qué velocidad se propaga?", {"f": "frecuencia_hz|Hz|250 500 800", "l": "longitud_onda_m|m|0.68 1.5 2.4"}, "velocidad_propagacion_m_s", ("En un periodo avanza una longitud de onda.", "v = λ·f")),
    ),
    ("ondas", "media"): (
        Form("calculadora_ona_mecanica_corda", "", "Una cuerda de densidad lineal {mu} está tensada con {T}. ¿Qué longitud de onda tiene una onda de {f} en ella?", {"mu": "densidad_lineal_mu_kg_m|g/m|2 5 8", "T": "tension_T_N|N|60 90 150", "f": "frecuencia_hz|Hz|60 80 120"}, "longitud_onda_m", ("Halla primero la velocidad de la onda en la cuerda.", "v = √(T/μ) y λ = v/f")),
        Form("oscilador_armonico_simple", "muelle", "Una masa de {m} unida a un muelle de {k} oscila con {A} de amplitud. ¿Cuál es su velocidad máxima?", {"m": "m|g|200 500 800", "k": "k|N/m|50 120 200", "A": "A|cm|4 6 10"}, "velocidad_maxima_v0", ("Al pasar por el centro toda la energía es cinética.", "½·k·A² = ½·m·v²")),
        Form("calculadora_doppler_acustic", "", "Una ambulancia con una sirena de {f} se acerca a {vs} a una persona parada. ¿Qué frecuencia oye? El sonido va a {v}.", {"f": "frecuencia_fuente_hz|Hz|700 900 1200", "vs": "velocidad_fuente_m_s|km/h|72 90 108", "v": "velocidad_sonido_m_s|m/s|340"}, "frecuencia_percibida_hz", ("Al acercarse, las ondas llegan más juntas y se oye más agudo.", "f' = f·v/(v − v_fuente)"), "velocidad_observador_m_s=0 fuente_se_acerca=1"),
        Form(_TUBOS, "tub_obert_tancat", "Un tubo de {L} está abierto por un extremo y cerrado por el otro. ¿Cuál es su frecuencia fundamental? El sonido va a {v}.", {"L": "longitud_L_m|cm|25 40 85", "v": "velocidad_propagacion_m_s|m/s|340"}, "frecuencia_fundamental_hz", ("En el extremo cerrado hay un nodo y en el abierto un vientre.", "λ = 4·L y f = v/λ")),
    ),
    ("ondas", "dificil"): (
        Form("oscilador_amortiguado", "", "Una masa de {m} con un muelle de {k} se mueve con un rozamiento viscoso de coeficiente {b}. ¿Cuál es el periodo de las oscilaciones amortiguadas?", {"m": "m|kg|0.2 0.5 1", "k": "k|N/m|20 45 80", "b": "b|kg/s|1 1.5 2"}, "pseudoperiodo_T_prime", ("El rozamiento alarga un poco el periodo.", "ω' = √(k/m − (b/(2m))²) y T = 2π/ω'")),
        Form("oscilador_forzado_estacionario", "", "Una masa de {m} con un muelle de {k} y un rozamiento viscoso de coeficiente {b} se empuja con una fuerza de amplitud {F} a {w}. ¿Qué amplitud tiene la oscilación cuando se estabiliza?", {"m": "m|kg|1 2", "k": "k|N/m|100 150 200", "b": "b|kg/s|1 2 3", "F": "F0|N|2 5 8", "w": "omega|rad/s|6 9 15"}, "amplitud_posicion_A", ("Responde a la frecuencia de la fuerza, no a la suya.", "A = F₀/√((k − m·ω²)² + (b·ω)²)")),
        Form("calculadora_acustica_i_decibels", "", "Un altavoz emite {P} de sonido por igual en todas las direcciones. ¿Qué nivel de intensidad, en dB, hay a {r}?", {"P": "potencia_acustica_W|W|0.1 0.5 2", "r": "distancia_m|m|5 12 20"}, "nivel_intensidad_dB", ("La potencia se reparte en una esfera de radio r.", "I = P/(4π·r²) y L = 10·log(I/10⁻¹² W/m²)")),
    ),
    # -- Calor y termodinámica
    ("calor", "facil"): (
        Form("conduccion_termica_fourier", "", "Una pared de {S} y {e} de grosor, con una conductividad de {k}, separa dos ambientes con {dT} de diferencia. ¿Qué potencia térmica la atraviesa?", {"S": "S|m²|10 12 18", "e": "espesor|cm|15 20 30", "k": "conductividad|W/(m·K)|0.13 0.4 0.8", "dT": "delta_T|K|12 18 23"}, "corriente_termica_I_W", ("Cuanto más gruesa la pared, menos calor pasa.", "P = k·S·ΔT/e")),
        Form("gas_ideal_estado", "moles", "¿Cuántos moles de gas ideal hay en {V} a {p} y {T}?", {"V": "V|L|5 12 24", "p": "p|kPa|100 150 250", "T": "T|°C|20 27 50"}, "moles_n", ("La temperatura va en kelvin.", "n = p·V/(R·T)")),
    ),
    ("calor", "media"): (
        Form("equilibrio_termico_contacto", "masas", "Se mezclan {mA} de agua a {TA} con {mB} de agua a {TB}. El calor específico es {c}. ¿Cuál es la temperatura final, en °C?", {"mA": "masa_A_kg|g|150 200 300", "TA": "T_A|°C|70 80 90", "mB": "masa_B_kg|g|250 400 500", "TB": "T_B|°C|15 20 25", "c": "calor_especifico_A_J_kgK,calor_especifico_B_J_kgK|J/(kg·K)|4186"}, "temperatura_equilibrio_C", ("El calor que cede el agua caliente lo gana la fría.", "m_A·(T_A − T) = m_B·(T − T_B)"), "en_kelvin=0"),
        Form("ciclo_carnot", "", "Una máquina de Carnot trabaja entre {TH} y {TC}. ¿Cuál es su rendimiento, en %?", {"TH": "T_H|K|450 600 800", "TC": "T_C|K|290 300 350"}, "rendimiento_porcentaje", ("Solo depende de las dos temperaturas, en kelvin.", "η = 1 − T_C/T_H"), "en_kelvin=1"),
        Form("proceso_termodinamico", "isobaro", "Un gas ideal se expande a presión constante de {p}, de {V1} a {V2}. ¿Qué trabajo hace el gas?", {"p": "p1|kPa|100 150 200", "V1": "V1|L|10 15 20", "V2": "V2|L|30 40 50"}, "trabajo_realizado_por_gas_J", ("Es el área bajo la recta en el diagrama p-V.", "W = p·(V₂ − V₁)")),
    ),
    ("calor", "dificil"): (
        Form("proceso_termodinamico", "adiabatico", "{n} de un gas ideal diatómico a {p} se expande sin intercambiar calor de {V1} a {V2}. ¿Cuál es la temperatura final, en K?", {"n": "n|mol|1 2", "p": "p1|kPa|200 300 400", "V1": "V1|L|10 12 15", "V2": "V2|L|20 25 30"}, "T2_K", ("Halla primero la temperatura inicial con la ley de los gases.", "T·V^(γ−1) es constante, con γ = 7/5"), "grados_libertad=5"),
        Form("proceso_termodinamico", "isotermo", "{n} de gas ideal a {p} se expande a temperatura constante de {V1} a {V2}. ¿Qué trabajo hace el gas?", {"n": "n|mol|1 2 3", "p": "p1|kPa|150 200 300", "V1": "V1|L|10 12 20", "V2": "V2|L|30 36 50"}, "trabajo_realizado_por_gas_J", ("La presión baja mientras se expande: hay que integrar.", "W = p₁·V₁·ln(V₂/V₁)")),
        Form("cambio_fase_energia", "", "¿Cuánto calor hace falta para pasar {m} de agua a {T1} a vapor a {T2}? Usa {cl} para el agua, {L} de calor de vaporización a 100 °C y {cv} para el vapor.", {"m": "m_kg|g|200 500 800", "T1": "T_inicial_K|°C|15 20 25", "T2": "T_final_K|°C|110 120 150", "cl": "cp_liquido_J_kgK|J/(kg·K)|4186", "L": "calor_latente_J_kg|kJ/kg|2257", "cv": "cp_vapor_J_kgK|J/(kg·K)|1996"}, "Q_total_J", ("Son tres pasos: calentar el agua, vaporizarla y calentar el vapor.", "Q = m·(c_agua·ΔT₁ + L + c_vapor·ΔT₂)"), "T_fusion_K=373.15"),
    ),
    # -- Gravitación y fluidos
    ("gravitacion", "facil"): (
        Form(_AGUA, "", "¿Qué sobrepresión, en kPa, hay a {h} de profundidad en un líquido de {rho}? Toma g = {g}.", {"h": "profundidad_h_m|m|5 12 30", "rho": "densidad_fluido_kg_m3|kg/m³|850 1000 1025", "g": "gravedad_g_m_s2|m/s²|9.81"}, "presion_manometrica_kpa", ("La sobrepresión es el peso del líquido que hay encima.", "p = ρ·g·h")),
        Form("tension_superficial_presion", "gota", "¿Cuánto mayor es la presión dentro de una gota de {r} de radio? La tensión superficial es de {ga}.", {"r": "radio_m|mm|0.5 1 2", "ga": "gamma_N_m|mN/m|45 72"}, "presion_interior_exceso_Pa", ("Una gota tiene una sola superficie.", "Δp = 2·γ/r")),
    ),
    ("gravitacion", "media"): (
        Form(_GRAV, "satelite_orbita", "Un satélite gira alrededor de la Tierra a {h} de altura. ¿A qué velocidad va? Toma G = {G}, M = {M} y R = {R}.", {"h": "altura_km|km|400 600 1200", "G": "G|N·m²/kg²|6.6743e-11", "M": "M_central_kg|kg|5.972e24", "R": "R_cuerpo_m|km|6371"}, "velocidad_orbital_m_s", ("La gravedad es la fuerza centrípeta, y la distancia se cuenta desde el centro de la Tierra.", "v = √(G·M/(R + h))")),
        Form("calculadora_hidrodinamica_bernoulli_poiseuille", "", "Por una tubería horizontal de {d1} de diámetro pasa agua a {v}. La tubería se estrecha a {d2}. ¿A qué velocidad va el agua en la parte estrecha?", {"d1": "diametro_1_m|cm|6 8 10", "v": "velocidad_1_m_s|m/s|1 1.5 2", "d2": "diametro_2_m|cm|3 4 5"}, "velocidad_2_m_s", ("El caudal es el mismo en las dos partes.", "v₁·d₁² = v₂·d₂²")),
        Form("elasticidad_deformacion", "traccion", "Una barra de {L} y {A} de sección se estira con {F}. Su módulo de Young es {E}. ¿Cuánto se alarga?", {"L": "L_m|m|1.5 2 3", "A": "area_m2|cm²|2 5 10", "F": "N|N|8000 10000 25000", "E": "E_Pa|GPa|70 120 200"}, "alargamiento_m", ("La tensión es proporcional a la deformación.", "ΔL = F·L/(E·A)")),
    ),
    ("gravitacion", "dificil"): (
        Form(_GRAV, "geoestacionario", "¿A qué altura sobre la superficie, en km, orbita un satélite geoestacionario? Toma G = {G}, M = {M}, R = {R} y un periodo de {T}.", {"G": "G|N·m²/kg²|6.6743e-11", "M": "M_central_kg|kg|5.972e24", "R": "R_cuerpo_m|km|6371", "T": "periodo_sideral_s|h|23.934"}, "altura_h_km", ("Usa la tercera ley de Kepler y resta el radio de la Tierra.", "r³ = G·M·T²/(4π²)")),
        Form("calculadora_hidrodinamica_bernoulli_poiseuille", "", "Por una tubería horizontal de {d1} de diámetro pasa agua ({rho}) a {v} y {p}. La tubería se estrecha a {d2}. ¿Qué presión hay en la parte estrecha, en kPa?", {"d1": "diametro_1_m|cm|8 10", "rho": "densidad_fluido_kg_m3|kg/m³|1000", "v": "velocidad_1_m_s|m/s|1 1.5 2", "p": "presion_1_pa|kPa|150 200 250", "d2": "diametro_2_m|cm|4 5"}, "presion_2_kpa", ("Halla primero la velocidad en la parte estrecha.", "p₁ + ½·ρ·v₁² = p₂ + ½·ρ·v₂²"), "altura_1_m=0 altura_2_m=0"),
        Form("fuerza_hidrostatica_plana", "", "Una compuerta vertical de {b} de ancho y {L} de alto tiene su centro a {h} de profundidad en agua ({rho}). ¿A qué profundidad actúa la fuerza del agua? Toma g = {g}.", {"b": "ancho_m|m|2 3", "L": "longitud_m|m|2 3 4", "h": "profundidad_centroide_m|m|3 4 6", "rho": "densidad_kg_m3|kg/m³|1000", "g": "g_m_s2|m/s²|9.81"}, "profundidad_centro_presion_m", ("El centro de presiones está más hondo que el centro de la compuerta.", "y = h + L²/(12·h)"), "angulo_inclinacion_grados=90"),
    ),
    # -- Electrostática
    ("electrostatica", "facil"): (
        Form("singularidades_campos_electrostaticos", "punto", "¿Qué campo eléctrico crea una carga puntual de {q} a {r}?", {"q": "carga_C|nC|2 5 20", "r": "radio_m|cm|5 10 30"}, "campo_electrico_V_m", ("Cae con el cuadrado de la distancia.", "E = k·q/r², con k = 8,99·10⁹ N·m²/C²")),
        Form(_DISTR, "pla_infinit", "¿Qué campo eléctrico crea un plano muy grande con una densidad de carga de {s}?", {"s": "sigma|nC/m²|10 25 80"}, "campo_electrico_modulo_N_C", ("El campo de un plano infinito no depende de la distancia.", "E = σ/(2·ε₀)")),
    ),
    ("electrostatica", "media"): (
        Form(_DISTR, "anell", "Un anillo de {R} de radio tiene una carga de {Q}. ¿Qué campo crea en su eje, a {z} del centro?", {"R": "radio|cm|4 6 10", "Q": "Q|nC|8 12 20", "z": "distancia|cm|3 5 8"}, "campo_electrico_modulo_N_C", ("Por simetría solo queda la componente a lo largo del eje.", "E = k·Q·z/(z² + R²)^(3/2)")),
        Form("ruptura_dielectrica_van_der_graaff", "", "La cúpula de un generador de Van de Graaff tiene {R} de radio. El aire aguanta {E}. ¿Qué carga máxima puede tener?", {"R": "R|cm|15 20 30", "E": "E_max|MV/m|3"}, "carga_maxima_C", ("El campo es máximo en la superficie.", "Q = E·R²/k")),
        Form(_DISTR, "linia_infinita", "Un hilo muy largo tiene {l} de carga por unidad de longitud. ¿Qué campo hay a {r}?", {"l": "lambda|nC/m|1 5 20", "r": "distancia|cm|3 8 15"}, "campo_electrico_modulo_N_C", ("Aplica la ley de Gauss con un cilindro.", "E = λ/(2π·ε₀·r)")),
    ),
    ("electrostatica", "dificil"): (
        Form(_DISTR, "esfera_uniforme", "Una esfera de {R} de radio tiene {Q} repartidos por igual en todo su volumen. ¿Qué campo hay dentro, a {r} del centro?", {"R": "radio|cm|8 10 12", "Q": "Q|nC|5 8 15", "r": "distancia|cm|3 5 7"}, "campo_electrico_modulo_N_C", ("Solo cuenta la carga que queda por dentro de ese punto.", "E = k·Q·r/R³")),
        Form("equilibri_conductors_esferics_connectats", "", "Dos esferas conductoras de {R1} y {R2} de radio, muy separadas, se unen con un hilo. En total tienen {Q}. ¿Qué carga queda en la pequeña?", {"R1": "R1|cm|6 9 12", "R2": "R2|cm|2 3 4", "Q": "Q_total|nC|60 80 100"}, "carga_esfera_2_C", ("Unidas por un hilo, quedan al mismo potencial.", "Q₁/R₁ = Q₂/R₂")),
        Form(_DISTR, "disc", "Un disco de {R} de radio tiene {Q} repartidos por igual. ¿Qué campo crea en su eje, a {z} del centro?", {"R": "radio|cm|4 6 10", "Q": "Q|nC|8 12 20", "z": "distancia|cm|3 5 8"}, "campo_electrico_modulo_N_C", ("Suma los anillos que forman el disco.", "E = (σ/(2·ε₀))·(1 − z/√(z² + R²)), con σ = Q/(π·R²)")),
    ),
    # -- Condensadores
    ("condensadores", "facil"): (
        Form(_CAP, "plaques_paraleles", "¿Qué capacidad tiene un condensador plano de {A} con las placas separadas {d}?", {"A": "area|cm²|50 100 200", "d": "d|mm|0.5 1 2"}, "capacidad_F", ("Más área y menos separación dan más capacidad.", "C = ε₀·A/d")),
        Form("associacio_condensadors_circuits", "serie", "Dos condensadores de {C1} y {C2} están en serie. ¿Qué capacidad tienen juntos, en µF?", {"C1": "capacidades_uF.0|µF|3 6 10", "C2": "capacidades_uF.1|µF|12 15 20"}, "capacidad_equivalente_uF", ("En serie, la capacidad es menor que la de cualquiera de los dos.", "1/C = 1/C₁ + 1/C₂")),
    ),
    ("condensadores", "media"): (
        Form(_DIEL, "bateria_desconnectada", "Un condensador de {C} se carga a {V} y se desconecta de la pila. Después se mete un dieléctrico de constante {k}. ¿Qué tensión queda?", {"C": "C0_pF|pF|50 88.5 120", "V": "V0|V|12 24 50", "k": "kappa||2 3.5 5"}, "voltaje_final_V", ("Sin pila, la carga no cambia.", "Q = C₀·V₀ = κ·C₀·V")),
        Form("associacio_condensadors_circuits", "serie", "Dos condensadores de {C1} y {C2} en serie se conectan a {V}. ¿Qué energía guardan entre los dos, en µJ?", {"C1": "capacidades_uF.0|µF|3 6 10", "C2": "capacidades_uF.1|µF|12 15 20", "V": "V_total|V|9 12 24"}, "energia_total_uJ", ("Cambia los dos por uno equivalente.", "U = ½·C·V²")),
        Form(_CAP, "cilindric", "Un cable coaxial de {L} tiene un conductor interior de {a} de radio y uno exterior de {b}, con vacío entre los dos. ¿Qué capacidad tiene?", {"L": "L|m|1 2 5", "a": "R1|mm|0.5 1 1.5", "b": "R2|mm|3 4 6"}, "capacidad_F", ("Halla el campo con Gauss e intégralo entre los radios.", "C = 2π·ε₀·L/ln(b/a)")),
    ),
    ("condensadores", "dificil"): (
        Form(_FUERZA, "desconnectat", "Un condensador plano de {A} con las placas a {d0} se carga a {V} y se desconecta. ¿Qué trabajo hay que hacer para separarlas hasta {d1}? Dalo en nJ.", {"A": "area|cm²|100 196 400", "d0": "d0|mm|1 2", "V": "v0|V|12 50 100", "d1": "d_final|mm|3 4 5"}, "trabajo_mecanico_separacion_nJ", ("La carga no cambia, pero la capacidad sí.", "W = Q²/(2·C₁) − Q²/(2·C₀)")),
        Form("reconnexio_condensadors_dissipacio", "", "Un condensador de {C1} con {Q1} se une en paralelo, positivo con positivo, a otro de {C2} con {Q2}. ¿Cuánta energía se pierde, en µJ?", {"C1": "C1_uF|µF|4 6 8", "Q1": "Q1_uC|µC|60 90 120", "C2": "C2_uF|µF|10 12 20", "Q2": "Q2_uC|µC|20 30 40"}, "energia_disipada_uJ", ("La carga total se conserva y al final las tensiones son iguales.", "V = (Q₁ + Q₂)/(C₁ + C₂): compara la energía antes y después."), "polaridad_invertida=0"),
        Form("condensador_multicapa_dielectrics", "", "Entre las placas de un condensador de {A} hay dos capas: una de {d1} con εᵣ = {e1} y otra de {d2} con εᵣ = {e2}. ¿Qué capacidad tiene?", {"A": "A|cm²|80 100 150", "d1": "d1|mm|0.5 1", "e1": "eps_r1||2 3", "d2": "d2|mm|1.5 2", "e2": "eps_r2||5 6 8"}, "capacitat_F", ("Es como dos condensadores en serie.", "C = ε₀·A/(d₁/ε₁ + d₂/ε₂)")),
    ),
    # -- Corriente continua
    ("corriente", "facil"): (
        Form(_RED, "divisor_tensio", "Dos resistencias en serie, de {R1} y {R2}, están conectadas a {V}. ¿Qué tensión hay en la segunda?", {"R1": "R1|kΩ|1 2.2 4.7", "R2": "R2|kΩ|1.5 3.3 10", "V": "Vin|V|5 9 12"}, "Vout_V", ("La tensión se reparte en proporción a las resistencias.", "V₂ = V·R₂/(R₁ + R₂)")),
        Form(_RED, "paral_lel", "¿Qué resistencia equivale a {R1} y {R2} en paralelo?", {"R1": "resistencies.0|Ω|4 10 22", "R2": "resistencies.1|Ω|6 15 33"}, "Req_Ohm", ("En paralelo sale menos que la menor de las dos.", "1/R = 1/R₁ + 1/R₂")),
    ),
    ("corriente", "media"): (
        Form("balanc_potencia_fem_bateria", "", "Una pila de {E} con {r} de resistencia interna alimenta una resistencia de {R}. ¿Qué tensión hay en los bornes de la pila?", {"E": "fem|V|6 9 12", "r": "r_int|Ω|0.5 1 1.5", "R": "R_carrega|Ω|5 8 11"}, "voltatge_borns_V", ("Parte de la fem se pierde dentro de la pila.", "V = E − I·r, con I = E/(R + r)")),
        Form("resistencia_geometria_temperatura", "fil_longitudinal", "Un hilo de {L} y {A} de sección tiene una resistividad de {rho} a {T0} y un coeficiente de temperatura de {al}. ¿Qué resistencia tiene a {T}?", {"L": "L|m|2 10 25", "A": "area|mm²|0.5 1 2.5", "rho": "rho0|Ω·m|1.7e-8 2.8e-8", "T0": "T0|°C|20", "al": "alpha|K⁻¹|0.0039", "T": "T|°C|50 60 80"}, "resistencia_Ohm", ("Corrige primero la resistividad por la temperatura.", "R = ρ₀·(1 + α·ΔT)·L/A")),
        Form(_RC, "descarrega", "Un condensador de {C} cargado a {V} se descarga por una resistencia de {R}. ¿Qué tensión tiene a los {t}?", {"C": "C|µF|1 2.2 4.7", "V": "V0|V|5 9 12", "R": "R|kΩ|1 2.2 3.3", "t": "t|ms|2 3 4"}, "V_C_V", ("Se descarga de forma exponencial.", "V = V₀·e^(−t/(R·C))")),
    ),
    ("corriente", "dificil"): (
        Form(_RC, "carrega", "Una fuente de {E} carga un condensador de {C}, vacío al principio, a través de {R}. ¿Qué corriente pasa a los {t}?", {"E": "fem|V|5 9 12", "C": "C|µF|1 2.2 4.7", "R": "R|kΩ|1 2.2 4.7", "t": "t|ms|0.5 2 3"}, "I_t_A", ("Al principio el condensador se comporta como un cable y al final como un corte.", "I = (E/R)·e^(−t/(R·C))")),
        Form("adaptacio_galvanometre_amperimetre_voltimetre", "voltimetre", "Un galvanómetro de {Rg} marca el fondo de escala con {I}. ¿Qué resistencia hay que ponerle en serie para medir hasta {V}?", {"Rg": "Rg|Ω|50 100 200", "I": "Ifs|µA|50 100 200", "V": "escala_max|V|5 10 30"}, "R_serie_Ohm", ("A fondo de escala, la tensión se reparte entre el galvanómetro y la resistencia.", "R = V/I − R_g")),
        Form("maxima_transferencia_potencia", "", "Una fuente tiene una fem de {E} y {r} de resistencia interna. ¿Cuál es la potencia máxima que puede dar a una carga?", {"E": "fem|V|6 9 12 24", "r": "r_int|Ω|0.5 2 4"}, "potencia_maxima_W", ("La potencia es máxima cuando la carga es igual a la resistencia interna.", "P = E²/(4·r)")),
    ),
    # -- Magnetismo
    ("magnetismo", "facil"): (
        Form(_HILO, "fil_infinit", "¿Qué campo magnético crea un hilo largo con {I} a {r}?", {"I": "I|A|1.5 5 20", "r": "R|cm|2 5 10"}, "B_T", ("El campo rodea el hilo y cae con la distancia.", "B = μ₀·I/(2π·r)")),
        Form("forca_lorentz_particula_i_fil", "fil", "Un hilo de {L} con {I} está en un campo de {B}, formando un ángulo de {th} con él. ¿Qué fuerza recibe?", {"L": "L|cm|10 20 40", "I": "I|A|3 5 8", "B": "B|T|0.2 0.5 1.2", "th": "theta_deg|°|30 60 70"}, "F_modul_N", ("La fuerza es máxima cuando el hilo es perpendicular al campo.", "F = I·L·B·sen θ")),
    ),
    ("magnetismo", "media"): (
        Form(_MASA, "", "Un protón ({m}, {q}) entra a {v} en perpendicular a un campo de {B}. ¿Qué radio tiene su trayectoria?", {"m": f"m|kg|{_MP}", "q": f"q|C|{_E}", "v": "v|km/s|1000 2000 5000", "B": "B|mT|150 400 800"}, "radi_orbita_m", ("La fuerza magnética es la centrípeta.", "r = m·v/(q·B)"), "theta_deg=90"),
        Form("solenoide_camp_interior_i_extrems", "", "Un solenoide de {L} de largo, {R} de radio y {N} vueltas lleva {I}. ¿Qué campo hay en su centro si se considera muy largo?", {"L": "L|cm|20 30 50", "R": "R|cm|1 1.5", "N": "N||400 600 1000", "I": "I|A|0.5 2 4"}, "B_ideal_infinit_T", ("Dentro el campo es uniforme y no depende del radio.", "B = μ₀·N·I/L")),
        Form("forca_entre_fils_paral_lels_i_balanca_corrent", "dos_fils", "Dos hilos paralelos de {L}, separados {d}, llevan {I1} y {I2}. ¿Con qué fuerza se atraen o se repelen?", {"L": "L|m|0.5 1 2", "d": "distancia|mm|2 5 10", "I1": "I1|A|10 15 20", "I2": "I2|A|5 8 12"}, "F_total_N", ("Cada hilo está en el campo del otro.", "F = μ₀·I₁·I₂·L/(2π·d)")),
    ),
    ("magnetismo", "dificil"): (
        Form("espectrometre_masses_separacio_isotops", "", "Dos iones con carga {q} y masas {m1} y {m2} se aceleran con {V} y entran en un campo de {B}. ¿Qué separación hay entre los puntos donde llegan al detector, después de media vuelta? Dala en mm.", {"q": f"q|C|{_E}", "m1": "m1|kg|9.62e-26", "m2": "m2|kg|9.95e-26 1.028e-25", "V": "Delta_V|kV|2 3 5", "B": "B|mT|100 120 200"}, "separacio_impacte_detector_mm", ("Halla el radio de cada uno; la separación es la diferencia de los diámetros.", "r = √(2·m·V/q)/B")),
        Form("llei_ampere_geometries_simetriques", "fil_cilindric", "Un conductor cilíndrico de {R} de radio lleva {I} repartidos por igual. ¿Qué campo magnético hay dentro, a {r} del eje?", {"R": "R|mm|8 10 20", "I": "I|A|10 25 50", "r": "r|mm|2 4 6"}, "B_T", ("Solo cuenta la corriente que pasa por dentro de ese radio.", "B = μ₀·I·r/(2π·R²)")),
        Form("ciclotro_energia_i_frequencia", "", "Un ciclotrón de {R} de radio con un campo de {B} acelera protones ({m}, {q}). ¿Qué energía máxima alcanzan, en MeV?", {"R": "R|cm|40 50 80", "B": "B|T|0.3 0.5 1.2", "m": f"m|kg|{_MP}", "q": f"q|C|{_E}"}, "K_max_MeV", ("La velocidad máxima es la del radio más grande.", "K = (q·B·R)²/(2·m)")),
    ),
    # -- Inducción
    ("induccion", "facil"): (
        Form("fem_moviment_vareta_rails_frenat", "", "Una varilla de {l} se mueve a {v} en perpendicular a un campo de {B}. ¿Qué fem se induce entre sus extremos?", {"l": "l|cm|15 25 40", "v": "v|m/s|3 8 12", "B": "B|T|0.2 0.6 1.1"}, "fem_V", ("El flujo cambia porque la varilla barre área.", "E = B·l·v")),
        Form("energia_densitat_magnetica_inductor", "", "¿Qué energía guarda una bobina de {L} por la que pasan {I}?", {"L": "L|mH|10 50 200", "I": "I|A|0.5 2 4"}, "energia_magnetica_J", ("La energía crece con el cuadrado de la corriente.", "U = ½·L·I²")),
    ),
    ("induccion", "media"): (
        Form("generador_corrent_altern_i_bobina_giratoria", "generador_ca", "Una bobina de {N} vueltas y {A} gira a {f} en un campo de {B}. ¿Cuál es la fem máxima?", {"N": "N||100 250 400", "A": "area|cm²|3 10 25", "f": "frequencia_Hz|Hz|50 60", "B": "B|T|0.1 0.4 0.8"}, "fem_max_V", ("La fem es la derivada del flujo, que cambia como un coseno.", "E = N·B·A·ω, con ω = 2π·f")),
        Form("autoinduccio_geometries_canoniques", "solenoide", "¿Qué autoinducción tiene un solenoide de {N} vueltas, {l} de largo y {A} de sección, sin núcleo?", {"N": "N||100 300 500", "l": "l|cm|10 20 30", "A": "area|cm²|2 5 8"}, "L_H", ("Halla el flujo que atraviesa todas las vueltas.", "L = μ₀·N²·A/l"), "Km=1"),
        Form("llei_faraday_camp_induit_no_conservatiu", "", "En una zona circular de {R} de radio, el campo magnético crece a {dB}. ¿Qué campo eléctrico se induce a {r} del centro?", {"R": "R_regio|cm|8 10 12", "dB": "dB_dt|T/s|20 50 85", "r": "r|cm|2 3 5"}, "E_nc_V_m", ("Aplica Faraday a un círculo de radio r que está dentro de la zona.", "E·2π·r = π·r²·dB/dt")),
    ),
    ("induccion", "dificil"): (
        Form("transitori_circuit_rl_i_superconductivitat", "transitori_rl", "Una fuente de {E} se conecta a una bobina de {L} en serie con {R}. ¿Qué corriente pasa a los {t}?", {"E": "fem|V|6 12 24", "L": "L|mH|5 10 20", "R": "R|Ω|10 15 20", "t": "t|ms|0.2 0.5 0.8"}, "I_t_A", ("La bobina se opone al cambio: la corriente crece poco a poco.", "I = (E/R)·(1 − e^(−R·t/L))"), "tipus=establiment"),
        Form("fem_moviment_vareta_rails_frenat", "", "Una varilla de {l} se desliza a {v} sobre dos raíles unidos por {R}, en un campo de {B}. ¿Qué fuerza la frena?", {"l": "l|cm|20 30 50", "v": "v|m/s|4 6 10", "R": "R|Ω|0.5 2 5", "B": "B|T|0.4 0.8 1.2"}, "forca_frenat_N", ("La corriente inducida hace que el campo frene la varilla.", "F = B²·l²·v/R")),
        Form("generador_corrent_altern_i_bobina_giratoria", "bobina_giratoria", "Una bobina de {N} vueltas, {A} y {R} de resistencia está perpendicular a un campo de {B}. Se le da media vuelta. ¿Qué carga pasa por ella, en µC?", {"N": "N||100 250 500", "A": "area|cm²|3 8 12", "R": "R_circuit|Ω|40 100 150", "B": "B|mT|50 200 400"}, "Q_total_uC", ("La carga depende de cuánto cambia el flujo, no de lo deprisa que se gira.", "Q = 2·N·B·A/R"), "angle_deg=180"),
    ),
    # -- Ondas electromagnéticas
    ("ondas_em", "facil"): (
        Form("ona_electromagnetica_plana_relacions", "", "Una onda plana en el vacío tiene un campo eléctrico de {E} de amplitud. ¿Qué amplitud tiene el campo magnético?", {"E": "E0|V/m|18 50 300"}, "B0_T", ("En el vacío los dos campos son proporcionales.", "B = E/c")),
        Form("ona_electromagnetica_plana_relacions", "", "¿Qué longitud de onda tiene en el vacío una onda de radio de {f}?", {"f": "frequencia_Hz|MHz|98 433 868"}, "longitud_ona_m", ("Viaja a la velocidad de la luz.", "λ = c/f")),
    ),
    ("ondas_em", "media"): (
        Form("vector_poynting_i_intensitat", "", "La intensidad media de una onda electromagnética en el vacío es de {I}. ¿Qué amplitud tiene su campo eléctrico?", {"I": "I|W/m²|10 100 1000"}, "E0_V_m", ("La intensidad crece con el cuadrado del campo.", "I = ½·c·ε₀·E²")),
        Form("incidencia_normal_dielectric_reflexio_transmissio", "", "La luz pasa en perpendicular de un medio con índice {n1} a otro con índice {n2}. ¿Qué fracción de la potencia se refleja?", {"n1": "n1||1 1.33", "n2": "n2||1.5 1.7 2.4"}, "reflectancia_R", ("Halla primero el coeficiente de reflexión del campo.", "R = ((n₁ − n₂)/(n₁ + n₂))²")),
        Form("pressio_radiacio_i_propulsio_fotonica", "reflectant", "Un láser de {P} da de lleno en un espejo perfecto. ¿Qué fuerza hace la luz sobre el espejo?", {"P": "potencia_W|W|5 100 1000"}, "forca_fotonica_N", ("La luz rebota: cambia su cantidad de movimiento dos veces.", "F = 2·P/c")),
    ),
    ("ondas_em", "dificil"): (
        Form("profundidad_penetracion_em", "", "¿Hasta qué profundidad penetra una onda de {f} en un metal con una conductividad de {s}? No es magnético.", {"f": "frecuencia_Hz|MHz|1 10 100", "s": "conductividad_S_m|MS/m|38 59.6"}, "profundidad_penetracion_m", ("Es la distancia a la que el campo cae a 1/e.", "δ = 1/√(π·f·μ₀·σ)"), "permeabilidad_relativa=1 permitividad_relativa=1"),
        Form("corrent_desplacament_camp_induit_condensador", "", "Un condensador de placas circulares de {R} de radio se carga con {I}. ¿Qué campo magnético hay entre las placas, a {r} del eje?", {"R": "R_placa|cm|5 6 8", "I": "I|A|1 2.5 5", "r": "r|cm|2 3 4"}, "B_T", ("Entre las placas no hay corriente, pero cambia el campo eléctrico.", "B = μ₀·I·r/(2π·R²)")),
        Form("antena_dipol_radiacio_i_espectre", "deteccio_espira", "Una espira de {a} de radio recibe de la forma más favorable una onda de {f} con un campo eficaz de {E}. ¿Qué fem eficaz se induce en ella?", {"a": "radi_espira_m|cm|5 10 20", "f": "frequencia_Hz|MHz|0.6 1 5", "E": "E_rms|mV/m|50 150 300"}, "fem_rms_V", ("La fem sale del flujo magnético, y B = E/c.", "fem = 2π·f·(E/c)·π·a²")),
    ),
    # -- Óptica geométrica
    ("optica", "facil"): (
        Form(_SNELL, "superficie", "Un rayo pasa del aire a un vidrio de índice {n} con un ángulo de incidencia de {i}. ¿Con qué ángulo se refracta?", {"n": "n2||1.5 1.6 1.33", "i": "angulo_incidencia_deg|°|25 40 60"}, "angulo_refraccion_deg", ("Al entrar en un medio más denso se acerca a la normal.", "n₁·sen i = n₂·sen r"), "n1=1"),
        Form(_LUPA, "telescopio", "Un telescopio tiene un objetivo de {F} de focal y un ocular de {f}. ¿Qué aumento da? Pon el signo: negativo si la imagen sale invertida.", {"F": "focal_objetivo_m|cm|60 90 120", "f": "focal_ocular_m|mm|10 20 25"}, "aumento", ("Cuanto más larga la focal del objetivo, más aumento.", "M = −F/f")),
    ),
    ("optica", "media"): (
        Form(_LENTE, "lente_delgada", "Un objeto está a {s}, delante de una lente convergente de {f} de focal. ¿A qué distancia de la lente se forma la imagen? Positiva si queda al otro lado.", {"s": "-posicion_objeto_s_m|cm|30 45 60", "f": "distancia_focal_f_m|cm|10 20 25"}, "posicion_imagen_s_prima_m", ("El objeto está a la izquierda: su posición es negativa.", "1/s' − 1/s = 1/f'")),
        Form(_SNELL, "superficie", "¿Cuál es el ángulo límite para la luz que pasa de un medio de índice {n} al aire?", {"n": "n1||1.33 1.5 1.62 2.42"}, "angulo_critico_deg", ("En el ángulo límite, el rayo refractado sale rozando la superficie.", "sen θ = n₂/n₁"), "n2=1"),
        Form(_OSC, "espejo", "Un objeto está a {s}, delante de un espejo cóncavo de {R} de radio. ¿Qué aumento tiene la imagen? Pon el signo: negativo si sale invertida.", {"s": "-s_objeto_m|cm|50 60 90", "R": "-radio_curvatura_R_m|cm|30 40"}, "aumento_lateral_m", ("La focal es la mitad del radio. Halla primero la posición de la imagen.", "1/s' + 1/s = 2/R y m = −s'/s")),
    ),
    ("optica", "dificil"): (
        Form(_SNELL, "prisma", "Un prisma de {A} está hecho de un vidrio de índice {n} y está en el aire. ¿Cuál es la desviación mínima?", {"A": "angulo_vertice_prisma_deg|°|40 50 60", "n": "n2||1.5 1.55 1.62"}, "desviacion_minima_prisma_deg", ("Con la desviación mínima, el rayo cruza el prisma de forma simétrica.", "n = sen((A + δ)/2)/sen(A/2)"), "n1=1"),
        Form(_LUPA, "microscopio", "Un microscopio tiene un objetivo de {fo} de focal, un ocular de {fe} y un tubo de {L}. La imagen se ve a {d}. ¿Qué aumento da? Pon el signo: negativo si sale invertida.", {"fo": "focal_objetivo_m|mm|4 8 10", "fe": "focal_ocular_m|mm|20 25", "L": "distancia_tubo_m|cm|16 18", "d": "distancia_observacion_m|cm|25"}, "aumento", ("Es el aumento del objetivo por el del ocular, que hace de lupa.", "M = −(L/f_ob)·(1 + d/f_oc)")),
        Form(_LENTE, "dioptrio_esferico", "Una superficie esférica convexa de {R} de radio separa el aire de un vidrio de índice {n}. Un objeto está a {s} en el aire. ¿Dónde se forma la imagen? Positiva si queda dentro del vidrio.", {"R": "radio_curvatura_R_m|cm|5 8 10", "n": "n2||1.5 1.6", "s": "-posicion_objeto_s_m|cm|50 60 80"}, "posicion_imagen_s_prima_m", ("La distancia del objeto es negativa.", "n₂/s' − n₁/s = (n₂ − n₁)/R"), "n1=1"),
    ),
    # -- Óptica ondulatoria
    ("optica_ondulatoria", "facil"): (
        Form(_YOUNG, "doble_rendija", "Se ilumina una doble rendija con luz de {l}. Las rendijas están separadas {d} y la pantalla está a {D}. ¿Qué distancia hay entre dos franjas brillantes seguidas?", {"l": "longitud_onda_m|nm|532 589 633", "d": "separacion_rendijas_d_m|mm|0.1 0.25 0.5", "D": "distancia_pantalla_m|m|1.2 2 3"}, "interfranja_Delta_y_m", ("Cuanto más juntas las rendijas, más separadas las franjas.", "Δy = λ·D/d")),
        Form(_POLAR, "brewster", "¿Con qué ángulo tiene que llegar la luz del aire a un vidrio de índice {n} para que la reflejada salga totalmente polarizada?", {"n": "n2||1.33 1.5 1.62"}, "angulo_brewster_deg", ("Es el ángulo de Brewster.", "tan θ = n₂/n₁"), "n1=1"),
    ),
    ("optica_ondulatoria", "media"): (
        Form(_DIFR, "red_difraccion", "Una red de {N} recibe luz de {l} en perpendicular. ¿A qué ángulo sale el máximo de orden {m}?", {"N": "densidad_lineas_por_mm|líneas/mm|300 400 500", "l": "longitud_onda_m|nm|532 589 633", "m": "orden_m||1 2"}, "angulo_orden_m_deg", ("La separación entre rendijas es el inverso de las líneas por milímetro.", "d·sen θ = m·λ")),
        Form(_DIFR, "rendija_simple", "Una rendija de {a} de ancho recibe luz de {l}. La pantalla está a {D}. ¿Qué ancho tiene la franja central?", {"a": "ancho_rendija_a_m|mm|0.1 0.2 0.3", "l": "longitud_onda_m|nm|532 589 633", "D": "distancia_pantalla_D_m|m|1.5 2 3"}, "ancho_lineal_central_m", ("Va de un primer mínimo al otro.", "a·sen θ = λ, y el ancho es 2·D·tan θ")),
        Form(_POLAR, "ley_malus", "Luz sin polarizar de {I} atraviesa dos polarizadores que forman {th}. ¿Qué intensidad sale?", {"I": "intensidad_incidente_W_m2|W/m²|50 100 200", "th": "angulos_polarizadores_deg.1|°|30 40 60"}, "intensidad_transmitida_final_W_m2", ("El primer polarizador deja pasar la mitad.", "I = (I₀/2)·cos² θ"), "angulos_polarizadores_deg.0=0 angulos_polarizadores_deg.2=* haz_inicial_no_polarizado=1"),
    ),
    ("optica_ondulatoria", "dificil"): (
        Form(_DIFR, "abertura_circular", "Un telescopio tiene {D} de diámetro. ¿Cuál es el ángulo más pequeño que distingue con luz de {l}, en segundos de arco?", {"D": "diametro_apertura_D_m|cm|10 20 80", "l": "longitud_onda_m|nm|500 550 600"}, "angulo_resolucion_rayleigh_arcsec", ("Lo limita la difracción en la abertura (criterio de Rayleigh).", "θ = 1,22·λ/D en radianes; 1 rad = 206265″")),
        Form(_YOUNG, "pelicula_delgada", "Se quiere cubrir un vidrio de índice {ns} con una capa de índice {n} para que no refleje la luz de {l}. ¿Qué grosor mínimo tiene que tener?", {"ns": "n_substrato||1.52 1.6", "n": "n_pelicula||1.3 1.38", "l": "longitud_onda_m|nm|500 550 600"}, "grosor_minimo_m", ("Los dos rayos reflejados tienen que salir en oposición. En las dos caras la luz pasa a un índice mayor.", "t = λ/(4·n)"), "n_medio_exterior=1"),
        Form(_DIFR, "red_difraccion", "Se iluminan {N} de una red de {G}. ¿Qué diferencia mínima de longitud de onda distingue cerca de {l} en el orden {m}?", {"N": "numero_lineas_iluminadas|líneas|5000 10000 20000", "G": "densidad_lineas_por_mm|líneas/mm|300 400", "l": "longitud_onda_m|nm|532 589", "m": "orden_m||1 2"}, "resolucion_longitud_onda_minima_m", ("El poder de resolución crece con el orden y con las líneas iluminadas.", "R = m·N y Δλ = λ/R")),
    ),
    # -- Física moderna
    ("moderna", "facil"): (
        Form("ley_desplazamiento_wien", "temperatura", "¿En qué longitud de onda emite más un cuerpo negro a {T}?", {"T": "T|K|310 3000 5800"}, "lambda_max_metros", ("Cuanto más caliente, más corta.", "λ·T = 2,898·10⁻³ m·K")),
        Form(_FOTO, "", "¿Qué energía tiene, en eV, un fotón de {l}?", {"l": "lambda_incidente_m|nm|250 400 633"}, "e_fot_ev", ("Más energía cuanto más corta la longitud de onda.", "E = h·c/λ ≈ 1240 eV·nm/λ")),
        Form(_RELAT, "", "Una nave viaja a {b} veces la velocidad de la luz. En la nave pasan {t}. ¿Cuánto pasa en la Tierra, en segundos?", {"b": "beta||0.6 0.8 0.95", "t": "tiempo_propio_s|h|2 3 5"}, "tiempo_dilatado_s", ("El tiempo propio es el más corto.", "t = γ·t₀, con γ = 1/√(1 − β²)")),
    ),
    ("moderna", "media"): (
        Form(_FOTO, "", "Se ilumina un metal con un trabajo de extracción de {W} con luz de {l}. ¿Qué energía cinética máxima, en eV, tienen los electrones que salen?", {"W": "trabajo_extraccion_ev|eV|2.1 2.3 2.75", "l": "lambda_incidente_m|nm|250 300 400"}, "k_max_ev", ("Parte de la energía del fotón se gasta en arrancar el electrón.", "K = h·c/λ − W")),
        Form(_NUCLEO, "bohr", "Un electrón de un átomo de hidrógeno cae del nivel {n2} al {n1}. ¿Qué longitud de onda tiene el fotón, en nm?", {"n2": "n2||4 5 6", "n1": "n1||1 2"}, "longitud_onda_foton_nm", ("La energía del fotón es la diferencia entre los dos niveles.", "E = 13,6 eV·(1/n₁² − 1/n₂²) y λ = h·c/E")),
        Form(_NUCLEO, "radiactividad", "Una muestra radiactiva tiene un periodo de semidesintegración de {T}. ¿Qué porcentaje queda a los {t}?", {"T": "periodo_semidesintegracion_s|h|6 13 60", "t": "t_tiempo_s|h|10 20 48"}, "porcentaje_restante_pct", ("En cada periodo se va la mitad de lo que queda.", "N/N₀ = 2^(−t/T)")),
    ),
    ("moderna", "dificil"): (
        Form(_NUCLEO, "defecto_masa", "El núcleo de helio-4 tiene {Z} protones, {A} nucleones y una masa de {m}. ¿Cuál es su energía de enlace por nucleón, en MeV?", {"Z": "Z_protones||2", "A": "A_nucleones||4", "m": "masa_nucleo_u|u|4.001506"}, "energia_enlace_por_nucleon_MeV", ("Compara la masa del núcleo con la de sus protones y neutrones sueltos.", "E = Δm·931,5 MeV/u, y divide entre A")),
        Form(_FOTO, "", "Un fotón de rayos X se dispersa {th} al chocar con un electrón en reposo. ¿Cuánto cambia su longitud de onda, en pm?", {"th": "angulo_compton_deg|°|45 60 90 120"}, "delta_lambda_compton_pm", ("Es el efecto Compton: el cambio no depende de la longitud de onda inicial.", "Δλ = (h/(m·c))·(1 − cos θ), con h/(m·c) = 2,426 pm")),
        Form(_RELAT, "", "Un electrón ({m}) se mueve a {b} veces la velocidad de la luz. ¿Qué energía cinética tiene, en MeV?", {"m": f"masa_en_reposo_kg|kg|{_ME}", "b": "beta||0.5 0.8 0.9"}, "energia_cinetica_relativista_MeV", ("A esa velocidad ½·m·v² ya no vale.", "K = (γ − 1)·m·c²")),
        Form("calculadora_schrodinger_pou_i_tunel", "", "Un electrón ({m}) está en un pozo infinito de {a} de ancho. ¿Qué energía tiene, en eV, en el nivel {n}?", {"m": f"masa_particula_kg|kg|{_ME}", "a": "ancho_pozo_nm|nm|0.5 1 2", "n": "nivel_n||1 2 3"}, "energia_nivel_ev", ("En el pozo caben un número entero de medias ondas.", "E = n²·h²/(8·m·a²)")),
    ),
}

LEVELS = (("facil", "Fácil"), ("media", "Media"), ("dificil", "Difícil"))

__all__ = ["FORMS", "Form", "LEVELS", "TOPICS"]
