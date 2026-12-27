# SPDX-License-Identifier: MIT
"""Más temas para ``formulas_por_tema``: situaciones que en los exámenes juntan fórmulas de varios bloques.

Un campo que crece con el tiempo, el fotón de un salto entre niveles, la luz que no llega a salir del agua, la energía que deja una muestra
radiactiva, las impurezas que sirven para fechar, un sonido oído en vertical y en oblicuo y una espira dentro de un solenoide.
"""

EXAMEN = """
# campo_que_crece | Campo que cambia como una potencia del tiempo
k:coeficiente:+:Número que multiplica a tⁿ, en teslas y segundos::k ; n:exponente:>:Exponente de t::n ; t:tiempo_s:+:Instante:s ; B:campo_T:+:Campo en ese instante:T ; N:espiras:+:Número de espiras: ; r:radio_m:+:Radio, si la espira es circular:m ; l:lado_m:+:Lado, si es cuadrada:m:l ; S:area_m2:+:Área:m² ; F:flujo_Wb:+:Flujo a través de todas las espiras:Wb:\\Phi ; e:fem_V:-:Fuerza electromotriz:V:\\varepsilon ; R:resistencia_Ohm:+:Resistencia:Ω ; I:corriente_A:+:Corriente inducida:A
B = k*t**n ; S = pi*r**2 ; S = l**2 ; F = N*B*S ; e = -n*F/t ; I = n*F/(t*R)
> k=3 n=2 t=0.007 N=1 r=0.06 | el campo es perpendicular a la espira; al derivar tⁿ sale n·tⁿ⁻¹, que es n·tⁿ/t; la fuerza electromotriz sale negativa porque se opone a que el flujo crezca
# salto_entre_niveles | Fotón de un salto entre dos niveles
Ea:energia_nivel_bajo_eV:-:Energía del nivel de abajo:eV:E_i ; Eb:energia_nivel_alto_eV:-:Energía del nivel de arriba:eV:E_j ; E:energia_foton_eV:+:Energía del fotón:eV ; f:frecuencia_Hz:+:Frecuencia:Hz ; lam:longitud_onda_m:+:Longitud de onda:m:\\lambda ; n:fotones_por_segundo:+:Fotones por segundo: ; P:potencia_W:+:Potencia:W
E = Eb - Ea ; E = hp*f ; c = lam*f ; P = n*E
> Ea=0 Eb=2.76 n=2e16 | el fotón se lleva o trae justo la diferencia entre los dos niveles
# luz_que_no_sale | Luz que no sale del agua: el círculo de la superficie
n1:indice_1:>:Índice del líquido::n_1 ; n2:indice_2:>:Índice de fuera::n_2 ; lam1:longitud_onda_dentro_nm:+:Longitud de onda dentro del líquido:nm:\\lambda_1 ; lam2:longitud_onda_fuera_nm:+:Longitud de onda fuera:nm:\\lambda_2 ; L:angulo_limite_deg:<:Ángulo límite:°:L ; h:profundidad_m:+:Profundidad del foco:m ; R:radio_del_circulo_m:+:Radio del círculo por el que sale la luz:m:R
n1*lam1 = n2*lam2 ; n1*sin(L) = n2 ; R = h*tan(L)
> n1=1.33 n2=1 h=3 | el foco es un punto y la superficie está quieta; fuera de ese círculo la luz se refleja entera
# energia_de_una_muestra | Energía que suelta una muestra radiactiva en un tiempo
m:masa_kg:+:Masa del isótopo:kg ; Mm:masa_molar_g_mol:+:Masa molar:g/mol:M ; N0:nucleos_iniciales:+:Núcleos al principio::N_0 ; T:semivida_s:+:Periodo de semidesintegración:s:T_{1/2} ; k:constante_radiactiva_1_s:+:Constante radiactiva:1/s:\\lambda ; t:tiempo_s:+:Tiempo:s ; Nd:desintegraciones:+:Desintegraciones en ese tiempo::N_d ; E1:energia_de_cada_una_J:+:Energía de cada desintegración:J:E_1 ; E:energia_J:+:Energía en total:J
N0 = m*1000*NA/Mm ; k = log(2)/T ; Nd = N0*(1 - exp(-k*t)) ; E = Nd*E1
> m=1e-6 Mm=226 T=5.02e10 t=3.156e8 E1=4.8e-13 | solo se cuenta la energía que se dice de cada desintegración
# impurezas_radiactivas | Átomos radiactivos mezclados con otros
Ns:atomos_del_otro:+:Átomos del otro elemento::N_s ; x0:fraccion_al_principio:1:Radiactivos por cada átomo del otro, al principio::x_0 ; x:fraccion_ahora:1:Radiactivos por cada átomo del otro, ahora: ; N:nucleos_radiactivos:+:Núcleos radiactivos al principio: ; T:semivida_s:+:Periodo de semidesintegración:s:T_{1/2} ; k:constante_radiactiva_1_s:+:Constante radiactiva:1/s:\\lambda ; A:actividad_Bq:+:Actividad al principio:Bq ; t:edad_s:+:Tiempo desde el principio:s
N = x0*Ns ; k = log(2)/T ; A = k*N ; x = x0*exp(-k*t)
> Ns=8.3e22 x0=0.001 x=0.0008 T=2.27e13 | los átomos del otro elemento no cambian y no entran radiactivos nuevos
# sonido_en_vertical_y_oblicuo | Un sonido oído en la vertical y en otro sitio
f:frecuencia_Hz:+:Frecuencia:Hz ; lam:longitud_onda_m:+:Longitud de onda:m:\\lambda ; v:velocidad_m_s:+:Velocidad del sonido:m/s ; t:tiempo_s:+:Tiempo que tarda en llegar al primero:s ; h:distancia_al_primero_m:+:Distancia del foco al primero, en vertical:m ; D:separacion_m:+:Separación entre los dos sitios:m:D ; d:distancia_al_segundo_m:+:Distancia del foco al segundo:m ; I1:intensidad_en_el_primero_W_m2:+:Intensidad en el primero:W/m²:I_1 ; b1:nivel_en_el_primero_dB:-:Nivel en el primero:dB:\\beta_1 ; P:potencia_W:+:Potencia de la fuente:W ; I2:intensidad_en_el_segundo_W_m2:+:Intensidad en el segundo:W/m²:I_2 ; b2:nivel_en_el_segundo_dB:-:Nivel en el segundo:dB:\\beta_2
v = lam*f ; h = v*t ; d**2 = h**2 + D**2 ; I1 = P/(4*pi*h**2) ; I2 = P/(4*pi*d**2) ; b1 = 10*log(I1/I0, 10) ; b2 = 10*log(I2/I0, 10)
> v=1500 t=0.08 D=300 I1=3e-6 | la fuente emite igual en todas las direcciones y nada se absorbe
# espira_dentro_de_solenoide | Espira dentro de un solenoide que se apaga
N:espiras:+:Espiras del solenoide: ; L:longitud_m:+:Longitud del solenoide:m:L ; R:radio_del_solenoide_m:+:Radio del solenoide:m:R ; I:corriente_A:+:Corriente en el solenoide:A ; B:campo_T:+:Campo dentro:T ; F:flujo_total_Wb:+:Flujo a través de todas las espiras del solenoide:Wb:\\Phi ; r:radio_de_la_espira_m:+:Radio de la espira de dentro:m ; f:flujo_en_la_espira_Wb:+:Flujo a través de la espira de dentro:Wb:\\phi ; t:tiempo_s:+:Tiempo en que se anula la corriente:s ; e:fem_V:+:Fuerza electromotriz en la espira de dentro:V:|\\varepsilon|
B = mu0*N*I/L ; F = N*B*pi*R**2 ; f = B*pi*r**2 ; e = f/t
> N=1000 L=0.5 R=0.05 I=2.5 r=0.02 t=0.005 | solenoide largo, con la espira en el mismo eje; la corriente baja a ritmo constante hasta cero
# alejarse_del_sonido | Alejarse de un sonido: de un nivel a otro
P:potencia_W:+:Potencia de la fuente:W ; b1:nivel_antes_dB:-:Nivel donde se está al principio:dB:\\beta_1 ; I1:intensidad_antes_W_m2:+:Intensidad al principio:W/m²:I_1 ; r1:distancia_antes_m:+:Distancia a la fuente al principio:m:r_1 ; b2:nivel_despues_dB:-:Nivel en el sitio nuevo:dB:\\beta_2 ; I2:intensidad_despues_W_m2:+:Intensidad en el sitio nuevo:W/m²:I_2 ; r2:distancia_despues_m:+:Distancia a la fuente en el sitio nuevo:m:r_2 ; D:lo_que_hay_que_alejarse_m:-:Cuánto hay que alejarse:m:D
b1 = 10*log(I1/I0, 10) ; b2 = 10*log(I2/I0, 10) ; I1 = P/(4*pi*r1**2) ; I2 = P/(4*pi*r2**2) ; D = r2 - r1 ; r2 = r1*sqrt(I1/I2)
> P=8e-6 b1=20 b2=0 | la fuente emite igual en todas las direcciones y nada se absorbe; se deja de oír a 0 dB
# planetas_de_dos_estrellas | Dos planetas, cada uno alrededor de su estrella
M1:masa_estrella_1_kg:+:Masa de la primera estrella:kg:M_1 ; T1:periodo_1_s:+:Periodo del primer planeta:s:T_1 ; r1:radio_orbita_1_m:+:Radio de la primera órbita:m:r_1 ; m1:masa_planeta_1_kg:+:Masa del primer planeta:kg:m_1 ; q:veces_menor_la_orbita:+:Cuántas veces menor es la segunda órbita::q ; p:veces_mayor_la_masa:+:Cuántas veces mayor es la masa del segundo planeta::p ; T2:periodo_2_s:+:Periodo del segundo planeta:s:T_2 ; r2:radio_orbita_2_m:+:Radio de la segunda órbita:m:r_2 ; M2:masa_estrella_2_kg:+:Masa de la segunda estrella:kg:M_2 ; m2:masa_planeta_2_kg:+:Masa del segundo planeta:kg:m_2 ; v2:velocidad_2_m_s:+:Velocidad del segundo planeta:m/s:v_2 ; E2:energia_mecanica_2_J:-:Energía mecánica del segundo planeta:J:E_2
r1**3 = G*M1*T1**2/(4*pi**2) ; r1 = q*r2 ; m2 = p*m1 ; r2**3 = G*M2*T2**2/(4*pi**2) ; v2 = 2*pi*r2/T2 ; E2 = -G*M2*m2/(2*r2)
> M1=1.99e30 T1=3.784e8 q=100 T2=345600 m1=1.9e27 p=51 | órbitas circulares y planetas mucho más ligeros que sus estrellas
# dos_lentes_iguales | Dos lentes iguales seguidas
f:focal_m:-:Distancia focal de cada lente, positiva si es convergente:m:f' ; L:separacion_m:+:Separación entre las lentes:m ; s1:distancia_objeto_m:+:Distancia del objeto a la primera lente:m:d_{o1} ; i1:distancia_imagen_1_m:-:Distancia de la primera imagen a la primera lente:m:d_{i1} ; s2:distancia_objeto_2_m:-:Distancia de esa imagen a la segunda lente:m:d_{o2} ; i2:distancia_imagen_final_m:-:Distancia de la imagen final a la segunda lente:m:d_{i2} ; y:tamano_objeto_m:+:Tamaño del objeto:m:y ; y1:tamano_imagen_1_m:-:Tamaño de la primera imagen:m:y_1 ; y2:tamano_imagen_final_m:-:Tamaño de la imagen final, negativo si está invertida:m:y_2 ; M:aumento_total:-:Aumento total:
1/f = 1/s1 + 1/i1 ; s2 = L - i1 ; 1/f = 1/s2 + 1/i2 ; y1 = -y*i1/s1 ; y2 = -y1*i2/s2 ; M = i1*i2/(s1*s2)
> f=0.15 L=0.6 s1=0.3 y=0.1 | dos lentes delgadas idénticas en aire con el mismo eje
# dos_masas_gravitacion | Dos masas puntuales: energía potencial, trabajo y punto de equilibrio
m1:masa_1_kg:+:Primera masa:kg:m_1 ; m2:masa_2_kg:+:Segunda masa:kg:m_2 ; r1:distancia_inicial_m:+:Separación inicial:m:r_1 ; r2:distancia_final_m:+:Separación final:m:r_2 ; U1:energia_potencial_inicial_J:-:Energía potencial inicial:J:U_1 ; U2:energia_potencial_final_J:-:Energía potencial final:J:U_2 ; W:trabajo_fuerza_gravitatoria_J:-:Trabajo de la fuerza gravitatoria:J:W_g ; x1:distancia_equilibrio_m1_m:+:Distancia desde la primera masa donde se anula la fuerza:m:x_1 ; x2:distancia_equilibrio_m2_m:+:Distancia desde la segunda masa donde se anula la fuerza:m:x_2
U1 = -G*m1*m2/r1 ; U2 = -G*m1*m2/r2 ; W = U1 - U2 ; x1 = r2*sqrt(m1)/(sqrt(m1) + sqrt(m2)) ; x2 = r2 - x1
> m1=8 m2=1 r1=0.4 r2=0.8 | masas puntuales en el vacío; el punto de equilibrio se calcula para la separación final
# pendulo_electrostatico | Dos esferas cargadas suspendidas por hilos
D:diametro_esfera_m:0:Diámetro de cada esfera:m:D ; L:longitud_hilo_m:+:Longitud de cada hilo:m:L ; m:masa_esfera_kg:+:Masa de cada esfera:kg:m ; th:angulo_vertical_deg:<:Ángulo de cada hilo con la vertical:°:\\theta ; r:distancia_centro_m:+:Distancia del punto de suspensión al centro:m:r ; d:separacion_centros_m:+:Separación entre centros:m:d ; Fe:fuerza_electrica_N:+:Fuerza eléctrica de repulsión:N:F_e ; q:carga_esfera_C:+:Carga de cada esfera, en valor absoluto:C:q ; g:gravedad_m_s2:+:Gravedad:m/s²
r = L + D/2 ; d = 2*r*sin(th) ; Fe = m*g*tan(th) ; Fe = K*q**2/d**2
> D=0.02 L=0.29 m=5e-5 th=5 g=9.8 | dos esferas idénticas con la misma carga en equilibrio electrostático
"""

__all__ = ["EXAMEN"]
