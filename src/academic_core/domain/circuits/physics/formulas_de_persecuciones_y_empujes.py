# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``: alcanzar al que va delante, dos partes que se separan, un cohete y el trabajo que cambia la velocidad."""

PERSECUCIONES_Y_EMPUJES = """
# alcanzar | Alcanzar al que va delante
v1:velocidad_del_que_persigue_m_s:+:Velocidad del que va detrás:m/s:v_1 ; v2:velocidad_del_de_delante_m_s:0:Velocidad del que va delante:m/s:v_2 ; d:ventaja_m:+:Ventaja del que va delante:m:d ; vr:velocidad_a_la_que_se_acercan_m_s:+:Lo deprisa que se acercan:m/s:v_r ; t:tiempo_s:+:Tiempo en alcanzarlo:s ; x1:recorre_el_de_detras_m:+:Lo que recorre el de detrás:m:x_1 ; x2:recorre_el_de_delante_m:0:Lo que recorre el de delante:m:x_2
vr = v1 - v2 ; d = vr*t ; x1 = v1*t ; x2 = v2*t
> v1=30 v2=20 d=500 | los dos van a velocidad constante y en el mismo sentido
# separarse | Un cuerpo que se parte en dos
Mt:masa_total_kg:+:Masa de los dos juntos:kg:M ; v0:velocidad_juntos_m_s:-:Velocidad cuando iban juntos:m/s:v_0 ; m1:masa_1_kg:+:Masa de la primera parte:kg:m_1 ; v1:velocidad_1_m_s:-:Velocidad de la primera parte:m/s:v_1 ; m2:masa_2_kg:+:Masa de la segunda parte:kg:m_2 ; v2:velocidad_2_m_s:-:Velocidad de la segunda parte:m/s:v_2 ; dE:energia_que_aparece_J:+:Energía cinética que aparece:J:\\Delta E
Mt = m1 + m2 ; Mt*v0 = m1*v1 + m2*v2 ; dE = m1*v1**2/2 + m2*v2**2/2 - Mt*v0**2/2
> m1=400 m2=600 v0=0 v1=30 | no empuja nada de fuera; una velocidad negativa va hacia el otro lado
# cohete | Empuje de un cohete
q:gases_por_segundo_kg_s:+:Gases que expulsa cada segundo:kg/s ; vg:velocidad_de_los_gases_m_s:+:Velocidad de los gases respecto al cohete:m/s:v_g ; F:empuje_N:+:Empuje:N ; m:masa_kg:+:Masa del cohete:kg ; a:aceleracion_m_s2:-:Aceleración si sube en vertical:m/s² ; {g}
F = q*vg ; F - m*g = m*a
> q=100 vg=3000 m=20000 g=9.8 | la presión de los gases al salir es la de fuera
# trabajo_que_cambia_la_velocidad | Trabajo para cambiar la velocidad
m:masa_kg:+:Masa:kg ; v0:velocidad_inicial_m_s:0:Velocidad inicial:m/s:v_0 ; v:velocidad_final_m_s:0:Velocidad final:m/s ; E0:energia_inicial_J:0:Energía cinética al principio:J:E_0 ; E1:energia_final_J:0:Energía cinética al final:J:E_1 ; W:trabajo_total_J:-:Trabajo de todas las fuerzas:J:W ; t:tiempo_s:+:Tiempo:s ; P:potencia_media_W:-:Potencia media:W
E0 = m*v0**2/2 ; E1 = m*v**2/2 ; W = E1 - E0 ; P = W/t
> m=800 v0=10 v=20 t=5 | en horizontal y sin contar rozamientos
# apoyado | Algo apoyado en el suelo o en una mesa
m:masa_kg:+:Masa:kg ; P:peso_N:+:Peso:N ; N:normal_N:+:Fuerza normal:N ; S:superficie_m2:+:Superficie de apoyo:m²:S ; p:presion_Pa:+:Presión que hace:Pa ; {g}
P = m*g ; N = P ; p = N/S
> m=70 S=0.03 g=9.8 | en horizontal, quieto y sin que nadie más empuje
# fuerzas_en_angulo_recto | Dos fuerzas perpendiculares
F1:fuerza_1_N:+:Primera fuerza:N:F_1 ; F2:fuerza_2_N:+:Segunda fuerza:N:F_2 ; R:resultante_N:+:Fuerza resultante:N:R ; al:angulo_con_la_primera_grados:<:Ángulo con la primera fuerza:°:\\alpha ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:+:Aceleración:m/s²
R = sqrt(F1**2 + F2**2) ; tan(al) = F2/F1 ; R = m*a
> F1=3 F2=4 m=2 | solo actúan esas dos fuerzas
# arco_y_flecha | Arco que lanza una flecha
F:fuerza_maxima_N:+:Fuerza con el arco tensado:N ; x:lo_que_se_tensa_m:+:Lo que se tensa la cuerda:m ; k:constante_N_m:+:Constante, como si fuera un muelle:N/m ; E:energia_J:+:Energía que guarda:J:E ; m:masa_kg:+:Masa de la flecha:kg ; v:velocidad_m_s:+:Velocidad con que sale:m/s
F = k*x ; E = k*x**2/2 ; E = m*v**2/2
> F=200 x=0.6 m=0.05 | el arco se comporta como un muelle y toda la energía va a la flecha; uno de verdad da algo menos
# salto_del_hidrogeno | Luz de un salto en el hidrógeno
na:nivel_de_abajo:+:Nivel de abajo::n_1 ; nb:nivel_de_arriba:+:Nivel de arriba::n_2 ; E:energia_foton_eV:+:Energía del fotón:eV ; lam:longitud_onda_m:+:Longitud de onda:m:\\lambda ; f:frecuencia_Hz:+:Frecuencia:Hz
E = 2.1798723611e-18*(1/na**2 - 1/nb**2) ; E = 6.62607015e-34*f ; lam = c/f
> na=2 nb=3 | modelo de Bohr, con el núcleo quieto
# alcanzar_al_que_salio_antes | Alcanzar al que salió antes
v1:velocidad_del_primero_m_s:+:Velocidad del que salió antes:m/s:v_1 ; v2:velocidad_del_segundo_m_s:+:Velocidad del que sale después:m/s:v_2 ; t0:retraso_s:+:Lo que tarda en salir el segundo:s:t_0 ; d:ventaja_m:+:Ventaja que lleva el primero:m:d ; t2:tiempo_desde_que_sale_el_segundo_s:+:Tiempo en alcanzarlo, desde que sale el segundo:s:t_2 ; t1:tiempo_desde_que_sale_el_primero_s:+:Tiempo desde que salió el primero:s:t_1 ; x:distancia_al_punto_de_salida_m:+:A qué distancia de la salida lo alcanza:m:x
d = v1*t0 ; d = (v2 - v1)*t2 ; t1 = t2 + t0 ; x = v2*t2
> v1=10 v2=15 t0=5 | los dos salen del mismo sitio, en el mismo sentido y a velocidad constante
# empujarse | Dos que estaban quietos y se empujan
m1:masa_1_kg:+:Masa del primero:kg:m_1 ; v1:velocidad_1_m_s:+:Velocidad con que sale el primero:m/s:v_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; v2:velocidad_2_m_s:+:Velocidad con que sale el segundo, hacia el otro lado:m/s:v_2 ; E:energia_J:+:Energía que ganan entre los dos:J:E
m1*v1 = m2*v2 ; E = m1*v1**2/2 + m2*v2**2/2
> m1=60 m2=80 v2=1.5 | nada de fuera los empuja ni los frena: la cantidad de movimiento sigue siendo cero
# choque_de_iguales | Choque en línea recta de dos iguales, uno quieto
m:masa_kg:+:Masa de cada uno:kg ; v:velocidad_antes_m_s:+:Velocidad del que llega:m/s ; w1:velocidad_1_m_s:0:Velocidad del que llegó, después:m/s:v_1 ; w2:velocidad_2_m_s:+:Velocidad del que estaba quieto, después:m/s:v_2 ; Q:energia_perdida_J:0:Energía que se pierde:J:Q
v = w1 + w2 ; Q = m*(v**2 - w1**2 - w2**2)/2
> v=3 w1=1 m=0.2 | nada de fuera los frena durante el choque
# choque_en_recta | Choque en línea recta, sabiendo cómo sale uno
m1:masa_1_kg:+:Masa del primero:kg:m_1 ; v1:velocidad_1_m_s:-:Velocidad del primero:m/s:v_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; v2:velocidad_2_m_s:-:Velocidad del segundo:m/s:v_2 ; w1:velocidad_1_despues_m_s:-:Velocidad del primero, después:m/s:v_{1f} ; w2:velocidad_2_despues_m_s:-:Velocidad del segundo, después:m/s:v_{2f} ; Q:energia_perdida_J:-:Energía que se pierde:J:Q
m1*v1 + m2*v2 = m1*w1 + m2*w2 ; Q = m1*v1**2/2 + m2*v2**2/2 - m1*w1**2/2 - m2*w2**2/2
> m1=0.2 v1=3 m2=0.3 v2=0 w1=0 | nada de fuera los frena durante el choque
"""

__all__ = ["PERSECUCIONES_Y_EMPUJES"]
