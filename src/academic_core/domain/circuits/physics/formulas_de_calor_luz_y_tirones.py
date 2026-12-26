# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``, con la misma escritura.

Tirar de algo con la cuerda inclinada, el primer principio, el hielo que acaba en agua, las franjas de dos rendijas, los tubos que suenan,
mover una carga entre dos puntos, los átomos que hay en un trozo de un elemento, lo que pesa un volumen y la presión que hace un peso.
"""

CALOR_LUZ_Y_TIRONES = """
# tirar_en_angulo | Tirar de algo con la cuerda inclinada
F:fuerza_N:+:Fuerza con que se tira:N ; al:angulo_deg:<:Ángulo de la cuerda con el suelo:°:\\alpha ; m:masa_kg:+:Masa:kg ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento::\\mu ; N:normal_N:+:Fuerza normal:N:N ; Fr:fuerza_rozamiento_N:0:Fuerza de rozamiento:N:F_r ; a:aceleracion_m_s2:-:Aceleración:m/s² ; {g}
N = m*g - F*sin(al) ; Fr = mu*N ; F*cos(al) - Fr = m*a
> F=100 al=30 m=30 mu=0 g=9.8 | se tira hacia arriba y hacia delante, el suelo es llano y el cuerpo ya se desliza
# primer_principio | Primer principio de la termodinámica
Q:calor_J:-:Calor que recibe:J ; W:trabajo_J:-:Trabajo que hace el gas:J ; dU:energia_interna_J:-:Lo que cambia su energía interna:J:\\Delta U
dU = Q - W
> Q=500 W=200 | el calor que entra es positivo, y el trabajo que hace el gas hacia fuera también
# hielo_a_agua | Hielo que acaba en agua
m:masa_kg:+:Masa:kg ; T1:temperatura_del_hielo_C:-:Temperatura del hielo:°C:T_1 ; T2:temperatura_final_C:0:Temperatura final del agua:°C:T_2 ; ch:calor_especifico_hielo_J_kgK:+:Calor específico del hielo:J/(kg·K):c_h ; Lf:calor_de_fusion_J_kg:+:Calor latente de fusión:J/kg:L_f ; ca:calor_especifico_agua_J_kgK:+:Calor específico del agua:J/(kg·K):c_a ; Q1:calor_calentar_hielo_J:0:Calentar el hielo hasta 0 °C:J:Q_1 ; Q2:calor_fundir_J:+:Fundirlo:J:Q_2 ; Q3:calor_calentar_agua_J:0:Calentar el agua:J:Q_3 ; Q:calor_total_J:+:Calor total:J
Q1 = -m*ch*T1 ; Q2 = m*Lf ; Q3 = m*ca*T2 ; Q = Q1 + Q2 + Q3
> m=1 T1=-10 T2=20 ch=2090 Lf=334000 ca=4180 | todo el calor va al hielo
# franjas_de_dos_rendijas | Franjas de dos rendijas
lam:longitud_onda_nm:+:Longitud de onda:nm:\\lambda ; d:separacion_de_las_rendijas_m:+:Separación de las rendijas:m:d ; L:distancia_a_la_pantalla_m:+:Distancia a la pantalla:m:L ; dy:separacion_entre_franjas_m:+:Separación entre franjas:m:\\Delta y
dy = lam*L/d
> lam=600 d=0.0002 L=1 | la pantalla está mucho más lejos que la separación de las rendijas
# tubo_abierto | Tubo sonoro abierto por los dos lados
L:longitud_m:+:Longitud del tubo:m:L ; v:velocidad_del_sonido_m_s:+:Velocidad del sonido:m/s ; f1:frecuencia_fundamental_Hz:+:Frecuencia fundamental:Hz:f_1 ; f2:frecuencia_segundo_Hz:+:Frecuencia del segundo armónico:Hz:f_2 ; f3:frecuencia_tercero_Hz:+:Frecuencia del tercer armónico:Hz:f_3
v = 2*L*f1 ; f2 = 2*f1 ; f3 = 3*f1
> L=1 v=340 | sin contar que el aire vibra un poco más allá de los extremos
# tubo_cerrado | Tubo sonoro cerrado por un lado
L:longitud_m:+:Longitud del tubo:m:L ; v:velocidad_del_sonido_m_s:+:Velocidad del sonido:m/s ; f1:frecuencia_fundamental_Hz:+:Frecuencia fundamental:Hz:f_1 ; f3:frecuencia_tercero_Hz:+:Frecuencia del tercer armónico, el siguiente que suena:Hz:f_3
v = 4*L*f1 ; f3 = 3*f1
> L=1 v=340 | solo suenan los armónicos impares; sin contar que el aire vibra un poco más allá del extremo
# mover_una_carga | Mover una carga entre dos puntos
W:trabajo_J:-:Trabajo:J ; q:carga_C:-:Carga:C ; V:diferencia_de_potencial_V:-:Diferencia de potencial:V
W = q*V
> q=3e-6 V=100 | se lleva despacio, del potencial más bajo al más alto
# atomos_de_un_elemento | Átomos que hay en un trozo de un elemento
m:masa_g:+:Masa:g ; Mm:masa_molar_g_mol:+:Masa molar:g/mol:M ; n:moles:+:Cantidad de sustancia:mol ; N:atomos:+:Átomos::N
m = n*Mm ; N = n*6.02214076e23
> m=10 Mm=12 | un elemento puro
# peso_de_un_volumen | Lo que pesa un volumen
V:volumen_m3:+:Volumen:m³ ; rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho ; m:masa_kg:+:Masa:kg ; P:peso_N:+:Peso:N ; {g}
m = rho*V ; P = m*g
> V=0.001 rho=1000 g=9.8 | la densidad es la misma en todo él
# presion_de_un_peso | La presión que hace un peso al apoyarse
m:masa_kg:+:Masa:kg ; n:apoyos:+:Cuántos apoyos::n ; S1:superficie_de_un_apoyo_m2:+:Superficie de cada apoyo:m²:S_1 ; P:peso_N:+:Peso:N ; p:presion_Pa:+:Presión:Pa ; {g}
P = m*g ; p*n*S1 = P
> m=70 n=2 S1=0.02 g=9.8 | el suelo es llano y el peso se reparte por igual entre los apoyos
"""

__all__ = ["CALOR_LUZ_Y_TIRONES"]
