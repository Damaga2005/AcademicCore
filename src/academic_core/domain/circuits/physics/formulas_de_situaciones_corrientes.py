# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``, con la misma escritura: situaciones corrientes que juntan dos o tres fórmulas de otros temas.

Lo que gasta un aparato, un tren en un túnel, una pelota que bota, subir por una rampa, frenar por el rozamiento, cruzar un río,
varios aparatos iguales en serie o en paralelo, el prisma en desviación mínima, una curva sin derrapar, el hielo que acaba en vapor,
varios altavoces a la vez, dos cargas iguales, las vueltas en un día, el flujo por una espira y los electrones que pasan por un cable.
"""

SITUACIONES = """
# consumo | Lo que gasta un aparato eléctrico
P:potencia_W:+:Potencia:W ; t:tiempo_s:+:Tiempo encendido, en total:s ; td:tiempo_cada_dia_s:+:Tiempo encendido cada día:s:t_{día} ; D:duracion_s:+:Durante cuántos días:s:D ; E:energia_J:+:Energía:J ; K:energia_kWh:+:Energía:kWh:E_{kWh} ; p:precio_por_kWh:+:Precio de cada kWh, en euros::p ; C:coste_euros:+:Lo que cuesta, en euros::C
E = P*t ; t = td*D/86400 ; K = E/3600000 ; C = K*p
> P=2000 t=10800 p=0.15 | gasta siempre lo mismo mientras está encendido
# pasar_por_un_tunel | Tren que pasa entero por un túnel o un puente
v:velocidad_m_s:+:Velocidad:m/s ; l:longitud_del_tren_m:+:Longitud del tren:m:L_{tren} ; L:longitud_del_tunel_m:+:Longitud del túnel o del puente:m:L ; d:distancia_m:+:Distancia que recorre:m ; t:tiempo_s:+:Tiempo hasta que sale entero:s
d = L + l ; d = v*t
> v=20 l=200 L=800 | desde que entra la máquina hasta que sale el último vagón, sin cambiar de velocidad
# rebote | Pelota que bota
h1:altura_antes_m:+:Altura desde la que cae:m:h_1 ; h2:altura_despues_m:+:Altura a la que sube al botar:m:h_2 ; v1:velocidad_al_llegar_m_s:+:Velocidad al llegar al suelo:m/s:v_1 ; v2:velocidad_al_salir_m_s:+:Velocidad al salir del suelo:m/s:v_2 ; x:fraccion_que_conserva:1:Fracción de la energía que conserva::x ; y:fraccion_que_pierde:1:Fracción de la energía que pierde::y ; m:masa_kg:+:Masa:kg ; Q:energia_perdida_J:0:Energía que pierde en el bote:J:\\Delta E ; {g}
v1**2 = 2*g*h1 ; v2**2 = 2*g*h2 ; x = h2/h1 ; y = 1 - x ; Q = m*g*(h1 - h2)
> h1=2 h2=1.5 m=0.4 g=9.8 | se suelta parada y el aire no frena
# subir_por_un_plano | Empujar un cuerpo cuesta arriba
F:fuerza_N:+:Fuerza paralela al plano:N ; m:masa_kg:+:Masa:kg ; al:angulo_deg:<:Inclinación del plano:°:\\alpha ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento::\\mu ; a:aceleracion_m_s2:0:Aceleración, plano arriba:m/s² ; N:fuerza_normal_N:+:Fuerza normal:N ; Fr:fuerza_rozamiento_N:0:Fuerza de rozamiento:N:F_r ; L:longitud_m:+:Longitud del plano:m ; h:altura_m:+:Altura que sube:m ; W:trabajo_J:+:Trabajo de esa fuerza:J ; {g}
N = m*g*cos(al) ; Fr = mu*N ; F = m*g*sin(al) + Fr + m*a ; h = L*sin(al) ; W = F*L
> m=10 al=30 mu=0.2 a=0 L=4 g=9.8 | la fuerza empuja a lo largo del plano
# lanzado_plano_arriba | Lanzar un cuerpo cuesta arriba
v0:velocidad_inicial_m_s:+:Velocidad con la que sale:m/s:v_0 ; al:angulo_deg:<:Inclinación del plano:°:\\alpha ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento::\\mu ; a:frenado_m_s2:+:Lo que frena al subir:m/s² ; L:longitud_m:+:Distancia que sube por el plano:m ; h:altura_m:+:Altura a la que llega:m ; t:tiempo_s:+:Tiempo que tarda en pararse:s ; m:masa_kg:+:Masa:kg ; W:energia_perdida_por_rozamiento_J:0:Energía que se lleva el rozamiento al subir:J:Q ; {g}
a = g*(sin(al) + mu*cos(al)) ; v0**2 = 2*a*L ; h = L*sin(al) ; v0 = a*t ; W = mu*m*g*cos(al)*L
> v0=10 al=30 mu=0.2 m=2 g=9.8 | nada lo empuja mientras sube
# parar_por_rozamiento | Frenar solo por el rozamiento
v0:velocidad_inicial_m_s:+:Velocidad al empezar a frenar:m/s:v_0 ; mu:coeficiente_rozamiento:+:Coeficiente de rozamiento::\\mu ; a:frenado_m_s2:+:Lo que frena:m/s² ; d:distancia_m:+:Distancia hasta pararse:m ; t:tiempo_s:+:Tiempo hasta pararse:s ; m:masa_kg:+:Masa:kg ; Fr:fuerza_rozamiento_N:+:Fuerza de rozamiento:N:F_r ; W:energia_J:+:Energía que se lleva el rozamiento:J:Q ; {g}
a = mu*g ; v0**2 = 2*a*d ; v0 = a*t ; Fr = mu*m*g ; W = m*v0**2/2
> v0=20 mu=0.5 m=900 g=9.8 | el suelo es horizontal y no actúa ninguna otra fuerza
# motor_que_sube | Motor con rendimiento que sube un peso
P:potencia_W:+:Potencia que gasta el motor:W ; eta:rendimiento:1:Rendimiento::\\eta ; Pu:potencia_util_W:+:Potencia útil:W:P_u ; m:masa_kg:+:Masa:kg ; h:altura_m:+:Altura:m ; t:tiempo_s:+:Tiempo:s ; W:trabajo_J:+:Trabajo para subirlo:J ; E:energia_J:+:Energía que gasta el motor:J ; {g}
Pu = P*eta ; W = m*g*h ; Pu = W/t ; E = P*t
> P=5000 eta=0.8 m=1000 h=10 g=9.8 | sube a velocidad constante
# cruzar_un_rio | Barca que cruza un río
vb:velocidad_barca_m_s:+:Velocidad de la barca respecto al agua:m/s:v_b ; vr:velocidad_rio_m_s:+:Velocidad de la corriente:m/s:v_r ; v:velocidad_m_s:+:Velocidad vista desde la orilla:m/s ; A:anchura_m:+:Anchura del río:m:A ; t:tiempo_s:+:Tiempo en cruzar:s ; d:deriva_m:+:Lo que la arrastra la corriente:m:d ; D:distancia_m:+:Distancia que recorre:m:D
v**2 = vb**2 + vr**2 ; A = vb*t ; d = vr*t ; D = v*t
> vb=4 vr=3 A=100 | la barca apunta todo el rato a la otra orilla, perpendicular a la corriente
# resistencias_iguales_serie | Varias resistencias iguales en serie
n:cuantas:>:Cuántas son::n ; R1:resistencia_1_Ohm:+:Resistencia de cada una:Ω:R_1 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente:A ; V1:tension_1_V:+:Tensión en cada una:V:V_1
R = n*R1 ; V = I*R ; V = n*V1
> n=3 R1=6 V=12 | la misma corriente pasa por todas
# resistencias_iguales_paralelo | Varias resistencias iguales en paralelo
n:cuantas:>:Cuántas son::n ; R1:resistencia_1_Ohm:+:Resistencia de cada una:Ω:R_1 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente total:A ; I1:corriente_1_A:+:Corriente por cada una:A:I_1
R = R1/n ; V = I*R ; I = n*I1
> n=3 R1=6 V=12 | la misma tensión en todas
# condensadores_iguales_serie | Varios condensadores iguales en serie
n:cuantas:>:Cuántos son::n ; C1:capacidad_1_F:+:Capacidad de cada uno:F:C_1 ; C:capacidad_total_F:+:Capacidad equivalente:F:C_{eq} ; V:tension_V:+:Tensión de la pila:V ; Q:carga_C:+:Carga de cada uno:C ; V1:tension_1_V:+:Tensión en cada uno:V:V_1 ; U:energia_J:+:Energía guardada entre todos:J
C = C1/n ; Q = C*V ; V = n*V1 ; U = C*V**2/2
> n=3 C1=6e-6 V=12 | todos se cargan con la misma carga
# condensadores_iguales_paralelo | Varios condensadores iguales en paralelo
n:cuantas:>:Cuántos son::n ; C1:capacidad_1_F:+:Capacidad de cada uno:F:C_1 ; C:capacidad_total_F:+:Capacidad equivalente:F:C_{eq} ; V:tension_V:+:Tensión de la pila:V ; Q:carga_C:+:Carga entre todos:C ; Q1:carga_1_C:+:Carga de cada uno:C:Q_1 ; U:energia_J:+:Energía guardada entre todos:J
C = n*C1 ; Q = C*V ; Q = n*Q1 ; U = C*V**2/2
> n=3 C1=6e-6 V=12 | la misma tensión en todos
# dos_condensadores_serie | Dos condensadores en serie
C1:capacidad_1_F:+:Primera capacidad:F:C_1 ; C2:capacidad_2_F:+:Segunda capacidad:F:C_2 ; C:capacidad_total_F:+:Capacidad equivalente:F:C_{eq} ; V:tension_V:+:Tensión de la pila:V ; Q:carga_C:+:Carga de cada uno:C ; V1:tension_1_V:+:Tensión en el primero:V:V_1 ; V2:tension_2_V:+:Tensión en el segundo:V:V_2 ; U:energia_J:+:Energía guardada entre los dos:J
1/C = 1/C1 + 1/C2 ; Q = C*V ; Q = C1*V1 ; Q = C2*V2 ; U = C*V**2/2
> C1=4e-6 C2=6e-6 V=10 | los dos se cargan con la misma carga
# dos_condensadores_paralelo | Dos condensadores en paralelo
C1:capacidad_1_F:+:Primera capacidad:F:C_1 ; C2:capacidad_2_F:+:Segunda capacidad:F:C_2 ; C:capacidad_total_F:+:Capacidad equivalente:F:C_{eq} ; V:tension_V:+:Tensión de la pila:V ; Q:carga_C:+:Carga entre los dos:C ; Q1:carga_1_C:+:Carga del primero:C:Q_1 ; Q2:carga_2_C:+:Carga del segundo:C:Q_2 ; U:energia_J:+:Energía guardada entre los dos:J
C = C1 + C2 ; Q = C*V ; Q1 = C1*V ; Q2 = C2*V ; U = C*V**2/2
> C1=4e-6 C2=6e-6 V=10 | la misma tensión en los dos
# tres_resistencias_serie | Tres resistencias en serie
R1:resistencia_1_Ohm:+:Primera resistencia:Ω:R_1 ; R2:resistencia_2_Ohm:+:Segunda resistencia:Ω:R_2 ; R3:resistencia_3_Ohm:+:Tercera resistencia:Ω:R_3 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente:A ; P:potencia_W:+:Potencia total:W
R = R1 + R2 + R3 ; V = I*R ; P = V*I
> R1=10 R2=20 R3=30 V=12 | la misma corriente pasa por las tres
# tres_resistencias_paralelo | Tres resistencias en paralelo
R1:resistencia_1_Ohm:+:Primera resistencia:Ω:R_1 ; R2:resistencia_2_Ohm:+:Segunda resistencia:Ω:R_2 ; R3:resistencia_3_Ohm:+:Tercera resistencia:Ω:R_3 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente total:A ; P:potencia_W:+:Potencia total:W
1/R = 1/R1 + 1/R2 + 1/R3 ; V = I*R ; P = V*I
> R1=10 R2=20 R3=30 V=12 | la misma tensión en las tres
# prisma_desviacion_minima | Prisma con la desviación mínima
n:indice_prisma:>:Índice del prisma::n ; A:angulo_prisma_deg:<:Ángulo del prisma:°:A ; D:desviacion_minima_deg:<:Desviación mínima:°:\\delta ; i:angulo_deg:<:Ángulo con el que entra y con el que sale:°:i ; r:angulo_dentro_deg:<:Ángulo dentro:°:r
A = 2*r ; D = 2*i - A ; sin(i) = n*sin(r)
> n=1.5 A=60 | fuera hay aire, y el rayo cruza el prisma en paralelo a la base
# prensa_y_peso | Prensa hidráulica que levanta un peso
F1:fuerza_1_N:+:Fuerza en el émbolo pequeño:N:F_1 ; S1:superficie_1_m2:+:Superficie del pequeño:m²:S_1 ; m:masa_kg:+:Masa que levanta el grande:kg ; F2:fuerza_2_N:+:Fuerza en el émbolo grande:N:F_2 ; S2:superficie_2_m2:+:Superficie del grande:m²:S_2 ; D1:diametro_1_m:+:Diámetro del pequeño:m:D_1 ; D2:diametro_2_m:+:Diámetro del grande:m:D_2 ; R1:radio_1_m:+:Radio del pequeño:m:R_1 ; R2:radio_2_m:+:Radio del grande:m:R_2 ; {g}
F2 = m*g ; F1/S1 = F2/S2 ; S1 = pi*D1**2/4 ; S2 = pi*D2**2/4 ; D1 = 2*R1 ; D2 = 2*R2
> S1=0.001 S2=0.02 m=1000 g=9.8 | los dos émbolos están a la misma altura
# curva_sin_derrapar | Coche en una curva llana
v:velocidad_maxima_m_s:+:Velocidad máxima sin derrapar:m/s:v_{max} ; mu:coeficiente_rozamiento:+:Coeficiente de rozamiento::\\mu ; R:radio_m:+:Radio de la curva:m:R ; m:masa_kg:+:Masa:kg ; Fr:fuerza_rozamiento_N:+:Rozamiento que hace falta a esa velocidad:N:F_r ; {g}
v**2 = mu*g*R ; Fr = m*v**2/R
> mu=0.6 R=50 m=1000 g=9.8 | la curva no tiene peralte: solo el rozamiento lleva el coche hacia dentro
# hielo_a_vapor | Hielo que acaba en vapor
m:masa_kg:+:Masa:kg ; T1:temperatura_del_hielo_C:-:Temperatura del hielo:°C:T_1 ; ch:calor_especifico_hielo_J_kgK:+:Calor específico del hielo:J/(kg·K):c_h ; Lf:calor_de_fusion_J_kg:+:Calor latente de fusión:J/kg:L_f ; ca:calor_especifico_agua_J_kgK:+:Calor específico del agua:J/(kg·K):c_a ; Lv:calor_de_vaporizacion_J_kg:+:Calor latente de vaporización:J/kg:L_v ; Q1:calor_calentar_hielo_J:0:Calentar el hielo hasta 0 °C:J:Q_1 ; Q2:calor_fundir_J:+:Fundirlo:J:Q_2 ; Q3:calor_calentar_agua_J:+:Calentar el agua de 0 a 100 °C:J:Q_3 ; Q4:calor_evaporar_J:+:Evaporarla:J:Q_4 ; Q:calor_total_J:+:Calor en total:J
Q1 = -m*ch*T1 ; Q2 = m*Lf ; Q3 = 100*m*ca ; Q4 = m*Lv ; Q = Q1 + Q2 + Q3 + Q4
> m=0.2 T1=-10 ch=2090 Lf=334000 ca=4180 Lv=2257000 | a 1 atm: funde a 0 °C y hierve a 100 °C
# altavoces_a_la_vez | Varias fuentes iguales a la vez
n:cuantas:>:Cuántas son::n ; b1:nivel_de_una_dB:-:Nivel de una sola:dB:\\beta_1 ; b:nivel_de_todas_dB:-:Nivel de todas a la vez:dB:\\beta ; I1:intensidad_de_una_W_m2:+:Intensidad de una sola:W/m²:I_1 ; I:intensidad_de_todas_W_m2:+:Intensidad de todas:W/m²
b1 = 10*log(I1/I0, 10) ; I = n*I1 ; b = 10*log(I/I0, 10)
> n=10 b1=80 | todas a la misma distancia; se suman las intensidades, no los decibelios
# cargas_iguales | Dos cargas iguales
F:fuerza_N:+:Fuerza con que se repelen:N ; q:carga_de_cada_una_C:+:Carga de cada una, sin signo:C ; d:distancia_m:+:Distancia:m
F = K*q**2/d**2
> F=0.1 d=0.3 | cargas puntuales en el vacío; pueden ser las dos positivas o las dos negativas
# vueltas | Cuántas vueltas en un tiempo
n:numero_de_vueltas:+:Número de vueltas::n ; T:periodo_s:+:Lo que tarda en una vuelta:s ; t:tiempo_s:+:Tiempo en total:s ; f:frecuencia_Hz:+:Frecuencia:Hz
t = n*T ; f = 1/T
> T=5400 t=86400 | siempre al mismo ritmo
# flujo_magnetico | Flujo a través de una espira
F:flujo_Wb:0:Flujo:Wb:\\Phi ; N:espiras:+:Número de espiras: ; B:campo_T:+:Campo magnético:T ; S:area_m2:+:Área:m² ; l:lado_m:+:Lado, si es cuadrada:m:l ; r:radio_m:+:Radio, si es circular:m ; th:angulo_deg:<:Ángulo entre el campo y la normal:°:\\theta
F = N*B*S*cos(th) ; S = l**2 ; S = pi*r**2
> N=1 B=0.5 l=0.1 th=60 | el campo es el mismo en toda la espira
# carga_que_pasa | Carga y electrones que pasan por un cable
I:corriente_A:+:Corriente:A ; t:tiempo_s:+:Tiempo:s ; Q:carga_C:+:Carga que pasa:C ; N:electrones:+:Número de electrones:
Q = I*t ; Q = N*qe
> I=2 t=10 | la corriente no cambia
# gravedad_con_la_altura | Cuánto baja la gravedad al subir
h:altura_m:0:Altura sobre la superficie:m ; R:radio_del_planeta_m:+:Radio del planeta:m:R ; r:distancia_al_centro_m:+:Distancia al centro:m ; x:fraccion_de_la_gravedad:1:Fracción de la gravedad del suelo::x ; g0:gravedad_en_el_suelo_m_s2:+:Gravedad en el suelo:m/s²:g_0 ; gh:gravedad_a_esa_altura_m_s2:+:Gravedad a esa altura:m/s²:g_h ; m:masa_kg:+:Masa:kg ; P:peso_a_esa_altura_N:+:Peso a esa altura:N
r = R + h ; x = R**2/r**2 ; gh = g0*x ; P = m*gh
> x=0.5 R=6371000 g0=9.8 | por encima de la superficie
# densidad_por_el_empuje | Densidad de un cuerpo pesándolo dentro y fuera de un líquido
P:peso_N:+:Peso en el aire:N ; Pa:peso_en_el_liquido_N:0:Peso dentro del líquido:N:P_a ; E:empuje_N:+:Empuje:N ; V:volumen_m3:+:Volumen del cuerpo:m³ ; rl:densidad_liquido_kg_m3:+:Densidad del líquido:kg/m³:\\rho_l ; rho:densidad_kg_m3:+:Densidad del cuerpo:kg/m³:\\rho ; m:masa_kg:+:Masa:kg ; {g}
E = P - Pa ; E = rl*g*V ; P = m*g ; rho = m/V
> P=50 Pa=30 rl=1000 g=9.8 | el cuerpo está entero dentro del líquido
# pilas_en_serie | Pilas iguales en serie
n:cuantas:>:Cuántas pilas::n ; e1:fem_de_cada_una_V:+:Tensión de cada una:V:\\varepsilon_1 ; e:fem_total_V:+:Tensión de todas:V:\\varepsilon ; r1:resistencia_interna_de_cada_una_Ohm:0:Resistencia interna de cada una:Ω:r_1 ; R:resistencia_Ohm:+:Resistencia exterior:Ω ; I:corriente_A:+:Corriente:A ; V:tension_en_la_resistencia_V:+:Tensión en la resistencia:V ; P:potencia_W:+:Potencia en la resistencia:W
e = n*e1 ; e = I*(R + n*r1) ; V = I*R ; P = V*I
> n=3 e1=1.5 r1=0 R=9 | todas puestas en el mismo sentido
# polea_con_mesa | Un cuerpo que cuelga tira de otro que está en una mesa
m1:masa_que_cuelga_kg:+:Masa del que cuelga:kg:m_1 ; m2:masa_en_la_mesa_kg:+:Masa del que está en la mesa:kg:m_2 ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento con la mesa::\\mu ; a:aceleracion_m_s2:0:Aceleración:m/s² ; F:tension_N:+:Tensión de la cuerda:N:F_T ; {g}
m1*g - mu*m2*g = (m1 + m2)*a ; F = m1*g - m1*a
> m1=3 m2=2 mu=0 g=9.8 | cuerda y polea sin masa
# dos_pesos_en_una_polea | Dos pesos colgados de una polea
m1:masa_mayor_kg:+:Masa del más pesado:kg:m_1 ; m2:masa_menor_kg:+:Masa del más ligero:kg:m_2 ; a:aceleracion_m_s2:0:Aceleración:m/s² ; F:tension_N:+:Tensión de la cuerda:N:F_T ; h:lo_que_baja_m:+:Lo que baja el más pesado:m ; t:tiempo_s:+:Tiempo desde que se sueltan:s ; v:velocidad_m_s:+:Velocidad entonces:m/s ; {g}
m1*g - m2*g = (m1 + m2)*a ; F = m2*(g + a) ; h = a*t**2/2 ; v = a*t
> m1=3 m2=2 t=1 g=9.8 | cuerda y polea sin masa y sin rozamiento, y se sueltan parados
# carga_en_un_campo | Fuerza de un campo eléctrico sobre una carga
q:carga_C:-:Carga:C ; E:campo_N_C:+:Campo eléctrico:N/C ; F:fuerza_N:-:Fuerza (negativa si va en contra del campo):N ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:-:Aceleración:m/s²
F = q*E ; a = F/m
> q=2e-6 E=500 | el campo es el mismo en todo el sitio
# hielo_en_agua | Hielo a 0 °C que se echa en agua
mh:masa_de_hielo_kg:+:Masa de hielo:kg:m_h ; ma:masa_de_agua_kg:+:Masa de agua:kg:m_a ; Ta:temperatura_del_agua_C:+:Temperatura del agua:°C:T_a ; Lf:calor_de_fusion_J_kg:+:Calor latente de fusión:J/kg:L_f ; ca:calor_especifico_agua_J_kgK:+:Calor específico del agua:J/(kg·K):c_a ; Qf:calor_para_fundir_J:+:Calor para fundir el hielo:J:Q_f ; Tf:temperatura_final_C:0:Temperatura final:°C:T_f ; Va:volumen_de_agua_m3:+:Volumen de agua:m³:V_a ; rho:densidad_del_agua_kg_m3:+:Densidad del agua:kg/m³:\\rho
ma = rho*Va ; Qf = mh*Lf ; ma*ca*(Ta - Tf) = mh*Lf + mh*ca*Tf
> mh=0.02 ma=0.2 Ta=25 Lf=334000 ca=4180 | el hielo se funde entero y no se pierde calor (si no llega para fundirlo, se queda todo a 0 °C)
# fuerza_del_agua | Fuerza del agua sobre una ventana o una escotilla
h:profundidad_m:+:Profundidad:m ; rho:densidad_kg_m3:+:Densidad del líquido:kg/m³:\\rho ; p:presion_Pa:+:Presión del líquido:Pa ; S:superficie_m2:+:Superficie:m²:S ; F:fuerza_N:+:Fuerza del líquido:N ; {g}
p = rho*g*h ; F = p*S
> h=150 rho=1025 S=0.5 g=9.8 | la ventana es pequeña comparada con la profundidad; no se cuenta la presión del aire
# espejo_esferico | Espejo cóncavo o convexo
R:radio_m:-:Radio, positivo si es cóncavo y negativo si es convexo:m:R ; f:distancia_focal_m:-:Distancia focal, con el mismo signo que el radio:m ; s:distancia_objeto_m:+:Distancia del objeto al espejo:m:d_o ; si:distancia_imagen_m:-:Distancia de la imagen, positiva delante del espejo y negativa detrás:m:d_i ; M:aumento:-:Aumento, negativo si está invertida: ; y:tamano_objeto_m:+:Tamaño del objeto:m:y ; yi:tamano_imagen_m:-:Tamaño de la imagen, negativo si está invertida:m:y'
f = R/2 ; 1/f = 1/s + 1/si ; M = -si/s ; yi = M*y
> R=0.4 s=0.3 y=0.02 | rayos cerca del eje; aquí las distancias delante del espejo son positivas (con las normas DIN serían negativas)
# lanzado_desde_una_altura | Lanzado hacia arriba desde una altura
h0:altura_inicial_m:0:Altura desde la que se lanza:m:h_0 ; v0:velocidad_inicial_m_s:0:Velocidad con que se lanza hacia arriba:m/s:v_0 ; H:altura_maxima_m:+:Altura máxima sobre el suelo:m ; ts:tiempo_en_subir_s:0:Tiempo en llegar arriba:s:t_s ; tc:tiempo_en_llegar_al_suelo_s:+:Tiempo en llegar al suelo:s:t ; v:velocidad_al_llegar_m_s:+:Velocidad al llegar al suelo:m/s ; {g}
ts = v0/g ; H = h0 + v0**2/(2*g) ; v**2 = v0**2 + 2*g*h0 ; tc = (v0 + v)/g
> h0=10 v0=15 g=9.8 | sin rozamiento con el aire
# peso_en_otro_sitio | El mismo cuerpo, en la Tierra y en otro sitio
P1:peso_en_la_tierra_N:+:Peso en la Tierra:N:P_1 ; g1:gravedad_en_la_tierra_m_s2:+:Gravedad en la Tierra:m/s²:g_1 ; m:masa_kg:+:Masa:kg ; P2:peso_en_el_otro_sitio_N:+:Peso en el otro sitio:N:P_2 ; g2:gravedad_en_el_otro_sitio_m_s2:+:Gravedad en el otro sitio:m/s²:g_2
P1 = m*g1 ; P2 = m*g2
> P1=700 g1=9.8 g2=3.71 | la masa es la misma en los dos sitios
# agua_que_desplaza | Lo que se hunde un barco
m:masa_kg:+:Masa del barco y su carga:kg ; rho:densidad_del_agua_kg_m3:+:Densidad del agua:kg/m³:\\rho ; Vs:volumen_de_agua_que_desplaza_m3:+:Volumen de agua que desplaza:m³:V_s ; E:empuje_N:+:Empuje:N ; {g}
m = rho*Vs ; E = m*g
> m=5000000 rho=1025 g=9.8 | flota en reposo
# pozo_que_se_oye | Piedra que cae a un pozo y se oye el golpe
h:profundidad_m:+:Profundidad del pozo:m ; t1:tiempo_cayendo_s:+:Tiempo que cae la piedra:s:t_1 ; t2:tiempo_del_sonido_s:+:Tiempo que tarda el sonido en subir:s:t_2 ; t:tiempo_total_s:+:Tiempo hasta que se oye:s ; c:velocidad_del_sonido_m_s:+:Velocidad del sonido:m/s:v_s ; {g}
t1 = (sqrt(c**2 + 2*g*c*t) - c)/g ; h = g*t1**2/2 ; h = c*t2 ; t = t1 + t2
> t=3 c=340 g=9.8 | se deja caer, y sin rozamiento con el aire
# cuerda_sujeta | Cuerda sujeta por los dos extremos
L:longitud_m:+:Longitud de la cuerda:m:L ; v:velocidad_onda_m_s:+:Velocidad de la onda:m/s ; F:tension_N:+:Tensión:N:F_T ; mu:masa_por_metro_kg_m:+:Masa por metro:kg/m:\\mu ; m:masa_kg:+:Masa de la cuerda:kg ; lam:longitud_de_onda_fundamental_m:+:Longitud de onda de la fundamental:m:\\lambda_1 ; f1:frecuencia_fundamental_Hz:+:Frecuencia fundamental:Hz:f_1 ; n:armonico:>:Armónico::n ; fn:frecuencia_del_armonico_Hz:+:Frecuencia de ese armónico:Hz:f_n
lam = 2*L ; v = lam*f1 ; mu = m/L ; v = sqrt(F/mu) ; fn = n*f1
> L=2 v=100 | en los dos extremos la cuerda no se mueve
# eco | Un eco: el sonido va y vuelve
d:distancia_m:+:Distancia hasta donde rebota:m:d ; v:velocidad_del_sonido_m_s:+:Velocidad del sonido:m/s ; t:tiempo_en_volver_s:+:Tiempo en ir y volver:s
2*d = v*t
> d=170 v=340 | quien lo emite y quien lo oye están en el mismo sitio, quietos
# bateria | Batería o pila: lo que guarda y lo que dura
q:capacidad_mAh:+:Capacidad:mAh:Q ; V:tension_V:+:Tensión:V ; E:energia_Wh:+:Energía que guarda:Wh ; I:corriente_mA:+:Corriente, al cargar o al gastar:mA ; t:tiempo_h:+:Tiempo en cargarse o en gastarse:h ; P:potencia_mW:+:Potencia:mW
q = I*t ; E = q*V/1000 ; P = V*I
> q=5000 V=3.7 I=1000 | la corriente no cambia y no se pierde energía
# velocidad_limite | Caer a velocidad constante
m:masa_kg:+:Masa:kg ; F:fuerza_del_aire_N:+:Fuerza del aire:N:F_a ; v:velocidad_limite_m_s:+:Velocidad:m/s ; b:rozamiento_por_velocidad_kg_s:+:Coeficiente, si la fuerza va con la velocidad:kg/s:b ; Pa:potencia_que_se_disipa_W:+:Potencia que se disipa:W:P_d ; {g}
F = m*g ; F = b*v ; Pa = F*v
> m=80 v=5 g=9.8 | a velocidad constante la fuerza total es cero: el aire empuja lo mismo que pesa
# dioptrias | Potencia de una lente
f:distancia_focal_m:-:Distancia focal, positiva si es convergente:m ; P:potencia_en_dioptrias:-:Potencia, en dioptrías:1/m
P = 1/f
> f=0.25 | lente delgada en el aire
# lupa | Mirar con una lupa
f:distancia_focal_m:+:Distancia focal:m ; x:distancia_del_objeto_m:+:Distancia del objeto a la lupa:m:x ; A:aumento_de_la_imagen:-:Aumento de la imagen, positivo si se ve derecha::A ; M:aumento_con_el_ojo_relajado:+:Aumento con el ojo relajado::M ; pp:punto_proximo_m:+:Lo más cerca que el ojo enfoca:m:d_0 ; P:potencia_en_dioptrias:+:Potencia, en dioptrías:1/m
A = f/(f - x) ; M = pp/f ; P = 1/f
> f=0.05 x=0.03 pp=0.25 | lente delgada; con el ojo relajado, el objeto está justo en el foco
# gafas_de_miope | Gafas para ver de lejos
x:hasta_donde_ve_m:+:Hasta dónde ve bien sin gafas:m:x ; f:distancia_focal_m:-:Distancia focal, positiva si es convergente:m ; P:potencia_en_dioptrias:-:Potencia, en dioptrías:1/m
f = -x ; P = 1/f
> x=0.5 | la lente lleva lo que está muy lejos hasta donde el ojo ve; no se cuenta la distancia de la lente al ojo
# moleculas_de_una_masa | Moléculas que hay en una masa
m:masa_g:+:Masa:g ; Mm:masa_molar_g_mol:+:Masa molar:g/mol:M ; n:moles:+:Cantidad de sustancia:mol ; N:moleculas:+:Moléculas::N
m = n*Mm ; N = n*6.02214076e23
> m=18 Mm=18.015 | sustancia pura
"""

__all__ = ["SITUACIONES"]
