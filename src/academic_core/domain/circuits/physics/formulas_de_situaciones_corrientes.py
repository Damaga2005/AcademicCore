# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``, con la misma escritura: situaciones corrientes que juntan dos o tres fórmulas de otros temas.

Lo que gasta un aparato, un tren en un túnel, una pelota que bota, subir por una rampa, frenar por el rozamiento, cruzar un río,
varios aparatos iguales en serie o en paralelo, el prisma en desviación mínima y la masa que falta en un núcleo.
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
F1:fuerza_1_N:+:Fuerza en el émbolo pequeño:N:F_1 ; S1:superficie_1_m2:+:Superficie del pequeño:m²:S_1 ; m:masa_kg:+:Masa que levanta el grande:kg ; F2:fuerza_2_N:+:Fuerza en el émbolo grande:N:F_2 ; S2:superficie_2_m2:+:Superficie del grande:m²:S_2 ; {g}
F2 = m*g ; F1/S1 = F2/S2
> S1=0.001 S2=0.02 m=1000 g=9.8 | los dos émbolos están a la misma altura
"""

__all__ = ["SITUACIONES"]
