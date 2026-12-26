# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``: el momento de una fuerza, el balancín, la energía de lo que gira lo que dura una batería y subir una cuesta."""

GIRO_Y_EQUILIBRIO = """
# momento_de_una_fuerza | Momento de una fuerza respecto de un eje
F:fuerza_N:+:Fuerza:N ; d:distancia_al_eje_m:+:Distancia del eje al punto donde se aplica:m ; al:angulo_fuerza_brazo_deg:o:Ángulo entre la fuerza y el brazo:°:\\alpha ; b:brazo_m:+:Brazo, en perpendicular a la fuerza:m:b ; M:momento_N_m:+:Momento de la fuerza:N·m
b = d*sin(al) ; M = F*b
> F=20 d=0.5 al=90 | el momento se da sin signo
# balancin | Balancín o palanca en equilibrio
m1:masa_1_kg:+:Masa de un lado:kg:m_1 ; d1:distancia_1_m:+:Distancia al eje de ese lado:m:d_1 ; m2:masa_2_kg:+:Masa del otro lado:kg:m_2 ; d2:distancia_2_m:+:Distancia al eje del otro lado:m:d_2 ; F1:fuerza_1_N:+:Peso o fuerza de un lado:N:F_1 ; F2:fuerza_2_N:+:Peso o fuerza del otro lado:N:F_2 ; {g}
F1 = m1*g ; F2 = m2*g ; F1*d1 = F2*d2
> m1=30 d1=2 m2=40 g=9.8 | la tabla no pesa o se apoya en su centro, y las fuerzas van en perpendicular a ella
# energia_de_giro | Energía de un cuerpo que gira alrededor de su eje
m:masa_kg:+:Masa:kg ; r:radio_m:+:Radio:m ; k:factor_de_forma:1:Factor de la forma, I/(m·r²)::k ; I:momento_de_inercia_kg_m2:+:Momento de inercia:kg·m²:I ; w:velocidad_angular_rad_s:+:Velocidad angular:rad/s:\\omega ; f:frecuencia_Hz:+:Frecuencia:Hz ; T:periodo_s:+:Periodo:s ; E:energia_de_rotacion_J:+:Energía de rotación:J:E_r ; Lz:momento_angular:+:Momento angular:kg·m²/s:L
I = k*m*r**2 ; E = I*w**2/2 ; Lz = I*w ; w = 2*pi*f ; f = 1/T
> m=2 r=0.3 k=0.5 w=10 | gira alrededor de su eje, que está quieto
# autonomia | Lo que se recorre con una batería o un depósito de energía
E:energia_de_la_bateria_J:+:Energía de la batería:J:E ; Ec:energia_que_gasta_J:+:Energía que gasta:J:E_c ; dc:distancia_con_ese_gasto_km:+:En qué distancia la gasta:km:d_c ; d:autonomia_km:+:Distancia que recorre:km:d
d*Ec = E*dc
> E=216000000 Ec=54000000 dc=100 | gasta siempre lo mismo por kilómetro y se usa toda la energía
# subir_una_cuesta | Subir una cuesta a velocidad constante
m:masa_kg:+:Masa:kg ; p:pendiente:1:Pendiente, lo que sube entre lo que avanza en horizontal::p ; al:inclinacion_de_la_cuesta_deg:<:Inclinación de la cuesta:°:\\alpha ; v:velocidad_m_s:+:Velocidad:m/s ; F:fuerza_motor_N:+:Fuerza que hace falta:N ; P:potencia_W:+:Potencia:W ; {g}
p = tan(al) ; F = m*g*sin(al) ; P = F*v
> m=1000 p=0.1 v=20 g=9.8 | sin rozamiento ni aire: solo se cuenta el peso, así que un motor de verdad necesita más
# curva_con_peralte | Curva con peralte, sin rozamiento
R:radio_m:+:Radio de la curva:m ; v:velocidad_m_s:+:Velocidad:m/s ; al:angulo_de_peralte_deg:<:Ángulo del peralte:°:\\alpha ; {g}
tan(al) = v**2/(R*g)
> R=100 v=20 g=9.8 | sin rozamiento: solo la inclinación del suelo lleva el coche hacia dentro
# giro_que_se_cierra | Lo que gira y se encoge o se estira
I1:momento_de_inercia_1:+:Momento de inercia al principio:kg·m²:I_1 ; w1:velocidad_angular_1_rad_s:+:Velocidad angular al principio:rad/s:\\omega_1 ; I2:momento_de_inercia_2:+:Momento de inercia al final:kg·m²:I_2 ; w2:velocidad_angular_2_rad_s:+:Velocidad angular al final:rad/s:\\omega_2 ; Lz:momento_angular:+:Momento angular:kg·m²/s:L ; E1:energia_1_J:+:Energía de rotación al principio:J:E_1 ; E2:energia_2_J:+:Energía de rotación al final:J:E_2
Lz = I1*w1 ; Lz = I2*w2 ; E1 = I1*w1**2/2 ; E2 = I2*w2**2/2
> I1=4 w1=2 I2=1.6 | nada de fuera lo hace girar ni lo frena: el momento angular se conserva
# pendulo_conico | Péndulo que gira en horizontal
L:longitud_m:+:Longitud del hilo:m:L ; al:angulo_grados:<:Ángulo con la vertical:°:\\alpha ; r:radio_m:+:Radio de la vuelta:m ; v:velocidad_m_s:+:Velocidad:m/s ; w:velocidad_angular_rad_s:+:Velocidad angular:rad/s:\\omega ; T:periodo_s:+:Tiempo de una vuelta:s ; m:masa_kg:+:Masa:kg ; Fc:tension_N:+:Tensión del hilo:N:F_t ; {g}
r = L*sin(al) ; T = 2*pi*sqrt(L*cos(al)/g) ; w = 2*pi/T ; v = w*r ; Fc = m*g/cos(al)
> L=1 al=30 g=9.8 | el hilo no pesa y no hay rozamiento: gira siempre a la misma altura
# rueda_que_acelera | Algo que gira cada vez más deprisa, o más despacio
w0:velocidad_angular_inicial_rad_s:0:Velocidad angular al principio:rad/s:\\omega_0 ; w:velocidad_angular_final_rad_s:0:Velocidad angular al final:rad/s:\\omega ; t:tiempo_s:+:Tiempo:s ; a:aceleracion_angular_rad_s2:-:Aceleración angular, negativa si frena:rad/s²:\\alpha ; n:vueltas:+:Vueltas que da::n
w = w0 + a*t ; 2*pi*n = (w0 + w)*t/2
> w0=0 w=31.4 t=5 | la aceleración angular no cambia
"""

__all__ = ["GIRO_Y_EQUILIBRIO"]
