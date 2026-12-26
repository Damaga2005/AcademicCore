# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``: la energía que pasa de una forma a otra.

Máquinas que cogen calor y lo ceden, bombas de agua, lo que baja sin rozamiento, un muelle que lanza, un péndulo que se suelta y un gas que
se expande a temperatura constante.
"""

ENERGIA = """
# maquina_termica | Máquina térmica: lo que absorbe y lo que cede
Qc:calor_absorbido_J:+:Calor que absorbe:J:Q_c ; Qf:calor_cedido_J:+:Calor que cede, sin signo:J:Q_f ; W:trabajo_J:+:Trabajo que da:J ; eta:rendimiento:1:Rendimiento::\\eta ; Tc:temperatura_caliente_K:+:Temperatura del foco caliente:K:T_c ; Tf:temperatura_fria_K:+:Temperatura del foco frío:K:T_f ; em:rendimiento_maximo:1:Rendimiento máximo entre esos focos::\\eta_{m}
Qc = W + Qf ; W = eta*Qc ; Qf = (1 - eta)*Qc ; em = 1 - Tf/Tc
> Qc=1000 Qf=600 | en cada ciclo la máquina vuelve al mismo estado
# bomba_de_agua | Bomba que sube agua
Vol:volumen_m3:+:Volumen de agua:m³:V ; t:tiempo_s:+:Tiempo:s ; q:caudal_m3_s:+:Caudal:m³/s ; h:altura_m:+:Altura:m ; rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho ; m:masa_kg:+:Masa de agua:kg ; W:trabajo_J:+:Trabajo:J ; P:potencia_W:+:Potencia útil:W ; eta:rendimiento:1:Rendimiento::\\eta ; Pc:potencia_consumida_W:+:Potencia que consume:W:P_c ; {g}
m = rho*Vol ; Vol = q*t ; W = m*g*h ; P = W/t ; P = rho*q*g*h ; P = eta*Pc
> Vol=0.5 t=60 h=12 rho=1000 g=9.8 | el agua llega arriba casi parada
# bajar_sin_rozamiento | Bajar por una pendiente o un tobogán sin rozamiento
h:altura_m:+:Altura que baja:m ; al:inclinacion_deg:<:Inclinación:°:\\alpha ; l:lo_que_recorre_m:+:Lo que recorre por la pendiente:m:l ; m:masa_kg:+:Masa:kg ; v0:velocidad_inicial_m_s:0:Velocidad arriba:m/s:v_0 ; v:velocidad_final_m_s:+:Velocidad abajo:m/s ; Ep:energia_potencial_J:+:Energía potencial que pierde:J:E_p ; Ec:energia_cinetica_J:+:Energía cinética abajo:J:E_c ; {g}
h = l*sin(al) ; v**2 = v0**2 + 2*g*h ; Ep = m*g*h ; Ec = m*v**2/2
> h=5 v0=0 g=9.8 | sin rozamiento da igual la forma de la pendiente: solo cuenta la altura
# muelle_que_lanza | Muelle que lanza un cuerpo
k:constante_N_m:+:Constante del muelle:N/m ; x:compresion_m:+:Lo que se comprime:m ; E:energia_elastica_J:+:Energía del muelle:J:E ; m:masa_kg:+:Masa del cuerpo:kg ; v:velocidad_m_s:+:Velocidad al salir:m/s ; h:altura_m:+:Altura a la que sube:m ; {g}
E = k*x**2/2 ; E = m*v**2/2 ; E = m*g*h
> k=200 x=0.1 m=0.05 g=9.8 | muelle sin masa y sin rozamiento; toda la energía del muelle pasa al cuerpo
# pendulo_que_se_suelta | Péndulo que se suelta desde un ángulo
L:longitud_m:+:Longitud:m:L ; al:angulo_deg:o:Ángulo desde el que se suelta:°:\\alpha ; h:altura_m:+:Altura que baja:m ; v:velocidad_abajo_m_s:+:Velocidad en el punto más bajo:m/s ; m:masa_kg:+:Masa:kg ; F:tension_N:+:Tensión de la cuerda abajo:N:F_T ; Ec:energia_cinetica_J:+:Energía cinética abajo:J:E_c ; {g}
h = L*(1 - cos(al)) ; v**2 = 2*g*h ; F = m*g + m*v**2/L ; Ec = m*g*h ; F = m*g*(3 - 2*cos(al))
> L=1 al=30 g=9.8 | se suelta parado, la cuerda no pesa y no hay rozamiento
# gas_que_se_expande | Gas que se expande sin cambiar de temperatura
n:moles:+:Cantidad de gas:mol ; Te:temperatura_K:+:Temperatura:K:T ; V1:volumen_1_m3:+:Volumen inicial:m³:V_1 ; V2:volumen_2_m3:+:Volumen final:m³:V_2 ; p1:presion_1_Pa:+:Presión inicial:Pa:p_1 ; p2:presion_2_Pa:+:Presión final:Pa:p_2 ; W:trabajo_J:-:Trabajo que hace el gas:J ; Q:calor_J:-:Calor que absorbe:J
p1*V1 = n*Rg*Te ; p2*V2 = p1*V1 ; W = n*Rg*Te*log(V2/V1) ; Q = W
> n=2 Te=300 V1=0.01 V2=0.02 | gas ideal, y tan despacio que siempre está en equilibrio
# frigorifico | Frigorífico o bomba de calor
Qf:calor_que_saca_J:+:Calor que saca del lado frío:J:Q_f ; W:trabajo_J:+:Trabajo que gasta:J ; Qc:calor_que_echa_J:+:Calor que echa en el lado caliente:J:Q_c ; ef:eficiencia_como_frigorifico:+:Eficiencia como frigorífico::\\varepsilon_f ; ec:eficiencia_como_bomba_de_calor:>:Eficiencia como bomba de calor::\\varepsilon_c ; P:potencia_W:+:Potencia que gasta:W ; t:tiempo_s:+:Tiempo:s
W = P*t ; Qc = Qf + W ; ef = Qf/W ; ec = Qc/W
> Qf=300 W=100 | en cada ciclo la máquina vuelve al mismo estado
# enfriar_y_congelar | Agua que se enfría y se congela
m:masa_kg:+:Masa:kg ; T1:temperatura_del_agua_C:0:Temperatura del agua:°C:T_1 ; ca:calor_especifico_agua_J_kgK:+:Calor específico del agua:J/(kg·K):c_a ; Lf:calor_de_fusion_J_kg:+:Calor latente de fusión:J/kg:L_f ; Q1:calor_al_enfriar_J:0:Calor que suelta al enfriarse hasta 0 °C:J:Q_1 ; Q2:calor_al_congelarse_J:+:Calor que suelta al congelarse:J:Q_2 ; Q:calor_total_J:+:Calor que hay que quitarle:J:Q ; V:volumen_m3:+:Volumen de agua:m³:V ; rho:densidad_kg_m3:+:Densidad del agua:kg/m³:\\rho
m = rho*V ; Q1 = m*ca*T1 ; Q2 = m*Lf ; Q = Q1 + Q2
> m=2 T1=20 ca=4180 Lf=334000 | acaba en hielo a 0 °C
"""

__all__ = ["ENERGIA"]
