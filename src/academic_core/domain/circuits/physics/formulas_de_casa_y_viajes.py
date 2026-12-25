# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``: viajes de ida y vuelta, gasolina, el aire de una habitación, calorías, centrales y cosas que cuelgan."""

CASA_Y_VIAJES = """
# ir_y_volver | Ir a una velocidad y volver a otra
d:distancia_m:+:Distancia de ida:m:d ; v1:velocidad_de_ida_m_s:+:Velocidad a la ida:m/s:v_1 ; v2:velocidad_de_vuelta_m_s:+:Velocidad a la vuelta:m/s:v_2 ; t1:tiempo_de_ida_s:+:Tiempo de ida:s:t_1 ; t2:tiempo_de_vuelta_s:+:Tiempo de vuelta:s:t_2 ; t:tiempo_total_s:+:Tiempo total:s ; vm:velocidad_media_m_s:+:Velocidad media, contando el camino:m/s:v_m
t1 = d/v1 ; t2 = d/v2 ; t = t1 + t2 ; vm = 2*v1*v2/(v1 + v2) ; vm = 2*d/t
> d=30000 v1=5 v2=7.5 | se vuelve por el mismo camino y sin parar; no es la media de las dos velocidades
# gasolina | Lo que gasta un coche
c:consumo_l_100km:+:Litros cada 100 km:l:c ; d:distancia_km:+:Distancia:km:d ; V:litros:+:Combustible que gasta:l:V ; p:precio_por_litro:+:Precio del litro, en euros::p ; C:coste:+:Lo que cuesta, en euros::C
V = c*d/100 ; C = V*p
> c=6 d=350 p=1.5 | el consumo medio no cambia
# aire_de_una_habitacion | El aire de una habitación
a:largo_m:+:Largo:m:a ; b:ancho_m:+:Ancho:m:b ; h:alto_m:+:Alto:m ; V:volumen_m3:+:Volumen:m³ ; rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho ; m:masa_kg:+:Masa:kg ; P:peso_N:+:Peso:N ; {g}
V = a*b*h ; m = rho*V ; P = m*g
> a=5 b=4 h=3 rho=1.2 g=9.8 | habitación con forma de caja
# calorias | Calorías y julios
K:energia_kcal:+:Energía en kilocalorías:kcal:Q ; E:energia_J:+:Energía en julios:J:E ; W:energia_kWh:+:Energía en kilovatios hora:kWh:W
E = 4184*K ; W = E/3600000
> K=250 | 1 kcal son 4184 J; las «calorías» de los alimentos son kilocalorías
# central_hidroelectrica | Agua que cae y mueve una turbina
q:caudal_m3_s:+:Caudal:m³/s ; h:altura_m:+:Altura que baja:m ; rho:densidad_kg_m3:+:Densidad del agua:kg/m³:\\rho ; Pa:potencia_del_agua_W:+:Potencia que pierde el agua:W:P_a ; eta:rendimiento:1:Rendimiento::\\\\eta ; P:potencia_electrica_W:+:Potencia eléctrica:W:P ; {g}
Pa = rho*q*g*h ; P = eta*Pa
> q=50 h=100 rho=1000 eta=0.9 g=9.8 | el agua sale casi parada
# dos_cuerdas | Algo que cuelga de dos cuerdas iguales
m:masa_kg:+:Masa:kg ; P:peso_N:+:Peso:N ; al:angulo_con_el_techo_grados:<:Ángulo de cada cuerda con el techo:°:\\alpha ; be:angulo_con_la_vertical_grados:<:Ángulo de cada cuerda con la vertical:°:\\beta ; T:tension_N:+:Tensión de cada cuerda:N:T ; {g}
P = m*g ; al + be = pi/2 ; 2*T*sin(al) = P
> m=3 al=45 g=9.8 | las dos cuerdas tienen la misma inclinación y no pesan
# atravesar_y_frenar | Algo que atraviesa y se frena
m:masa_kg:+:Masa:kg ; v0:velocidad_inicial_m_s:+:Velocidad al entrar:m/s:v_0 ; v:velocidad_final_m_s:0:Velocidad al salir:m/s ; d:grosor_m:+:Lo que recorre dentro:m:d ; W:energia_que_pierde_J:+:Energía que pierde:J:W ; F:fuerza_N:+:Fuerza media que lo frena:N ; a:deceleracion_m_s2:+:Deceleración:m/s²:a ; t:tiempo_s:+:Tiempo dentro:s
W = m*(v0**2 - v**2)/2 ; W = F*d ; F = m*a ; d = (v0 + v)*t/2
> m=0.01 v0=400 v=200 d=0.05 | la fuerza no cambia mientras está dentro
# iman_de_corriente | Energía de una bobina
L:autoinduccion_H:+:Autoinducción:H:L ; I:corriente_A:+:Corriente:A ; E:energia_J:+:Energía que guarda:J:E ; F:flujo_total_Wb:+:Flujo total:Wb:\\Phi
E = L*I**2/2 ; F = L*I
> L=0.2 I=3 | la bobina no tiene resistencia
# resistencia_que_calienta | Resistencia que calienta algo
U:tension_V:+:Tensión:V ; I:corriente_A:+:Corriente:A ; R:resistencia_ohm:+:Resistencia:Ω ; P:potencia_W:+:Potencia:W ; m:masa_kg:+:Masa:kg ; V:volumen_m3:+:Volumen:m³:V_o ; rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho ; ce:calor_especifico:+:Calor específico:J/(kg·K):c_e ; T1:temperatura_1_C:-:Temperatura al principio:°C:T_1 ; T2:temperatura_2_C:-:Temperatura al final:°C:T_2 ; Q:calor_J:+:Calor que hace falta:J ; t:tiempo_s:+:Tiempo:s
P = U*I ; P = U**2/R ; P = I**2*R ; m = rho*V ; Q = m*ce*(T2 - T1) ; Q = P*t
> R=20 U=220 V=0.001 rho=1000 ce=4180 T1=20 T2=100 | todo el calor va a lo que se calienta
# flota_o_se_hunde | ¿Flota o se hunde?
m:masa_kg:+:Masa:kg ; a:lado_m:+:Lado, si es un cubo:m:a ; V:volumen_m3:+:Volumen:m³ ; rho:densidad_kg_m3:+:Densidad del cuerpo:kg/m³:\\rho ; rl:densidad_liquido_kg_m3:+:Densidad del líquido:kg/m³:\\rho_l ; d:cociente:+:Densidad del cuerpo entre la del líquido (flota si es menor que 1)::d
V = a**3 ; rho = m/V ; d = rho/rl
> m=0.8 V=0.001 rl=1000 | cuerpo macizo, sin aire dentro; si flota, ese número es la parte que queda bajo el agua
# fuente_que_emite | Lo que llega de algo que emite por igual en todas direcciones
P:potencia_W:+:Potencia que emite:W ; r:distancia_m:+:Distancia:m ; I:intensidad_W_m2:+:Intensidad que llega:W/m²
I = P/(4*pi*r**2)
> P=60 r=5 | nada absorbe ni refleja por el camino
# globo_que_levanta | Globo que flota en el aire
V:volumen_m3:+:Volumen del globo:m³ ; rho:densidad_aire_kg_m3:+:Densidad del aire de fuera:kg/m³:\\rho ; rg:densidad_gas_kg_m3:+:Densidad de lo que lleva dentro:kg/m³:\\rho_g ; mg:masa_gas_kg:+:Masa de lo que lleva dentro:kg:m_g ; me:masa_de_aire_que_aparta_kg:+:Masa de aire que aparta:kg:m_e ; m:masa_que_levanta_kg:+:Lo que puede levantar, con la tela y la cesta:kg ; F:fuerza_N:+:Fuerza hacia arriba que le sobra:N ; {g}
me = rho*V ; mg = rg*V ; m = me - mg ; F = m*g
> V=500 rho=1.2 rg=0.9 g=9.8 | el aire de alrededor tiene la misma densidad en todo el globo
# manguera | Lo que sale por un tubo
D:diametro_m:+:Diámetro:m ; S:seccion_m2:+:Sección:m² ; v:velocidad_m_s:+:Velocidad del agua:m/s ; Q:caudal_m3_s:+:Caudal:m³/s ; q:litros_por_minuto:+:Litros por minuto::q
S = pi*D**2/4 ; Q = S*v ; q = 60000*Q
> D=0.02 v=3 | el agua llena el tubo y va igual de deprisa en toda la sección
# gravedad_comparada | Gravedad de un planeta comparado con la Tierra
a:masa_en_tierras:+:Su masa entre la de la Tierra::a ; b:radio_en_tierras:+:Su radio entre el de la Tierra::b ; gT:gravedad_tierra_m_s2:+:Gravedad en la Tierra:m/s²:g_T ; gp:gravedad_planeta_m_s2:+:Gravedad en el planeta:m/s²:g_p ; n:cuantas_veces:+:Cuántas veces la de la Tierra::n
n = a/b**2 ; gp = n*gT
> a=2 b=1 gT=9.8 | planetas redondos: g = G·M/R²
# globo_con_cesta | Globo con tela y cesta
V:volumen_m3:+:Volumen del globo:m³ ; rho:densidad_aire_kg_m3:+:Densidad del aire de fuera:kg/m³:\\rho ; rg:densidad_gas_kg_m3:+:Densidad de lo que lleva dentro:kg/m³:\\rho_g ; mt:masa_del_globo_kg:+:Masa del globo vacío, con lo que lleva colgado:kg:m_t ; m:masa_que_levanta_kg:-:Lo que puede levantar además:kg ; F:fuerza_N:-:Fuerza hacia arriba que le sobra:N ; a:aceleracion_m_s2:-:Aceleración con la que sale:m/s² ; {g}
m = (rho - rg)*V - mt ; F = m*g ; a = F/(mt + rg*V)
> V=500 rho=1.2 rg=0.9 mt=100 g=9.8 | el aire de alrededor tiene la misma densidad en todo el globo
# presion_absoluta_liquido | Presión total dentro de un líquido
pt:presion_absoluta_Pa:+:Presión total:Pa:p_t ; p0:presion_del_aire_Pa:+:Presión del aire en la superficie:Pa:p_0 ; p:presion_liquido_Pa:+:Presión debida al líquido:Pa ; rho:densidad_kg_m3:+:Densidad del líquido:kg/m³:\\rho ; h:profundidad_m:+:Profundidad:m ; {g}
p = rho*g*h ; pt = p0 + p
> p0=101325 rho=1000 h=10 g=9.8 | el líquido no se comprime
"""

__all__ = ["CASA_Y_VIAJES"]
