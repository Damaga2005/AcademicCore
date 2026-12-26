# SPDX-License-Identifier: MIT
"""Las fórmulas de cada tema, para despejar en ellas lo que falte: ver ``despeje_de_formulas``.

Cada tema es un grupo de fórmulas que comparten letras. Una letra lleva su dato («clave»), qué signo admite, cómo se llama y en qué
unidad se da; en las fórmulas todo va en unidades del Sistema Internacional y los ángulos en radianes.

Signos: «+» mayor que cero, «0» cero o más, «-» cualquiera, «1» entre cero y uno, «<» ángulo entre 0 y 90°.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache

from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.formulas_de_problemas_de_examen import EXAMEN
from academic_core.domain.circuits.physics.formulas_de_energia import ENERGIA
from academic_core.domain.circuits.physics.formulas_de_giro_y_equilibrio import GIRO_Y_EQUILIBRIO
from academic_core.domain.circuits.physics.formulas_de_calor_luz_y_tirones import CALOR_LUZ_Y_TIRONES
from academic_core.domain.circuits.physics.formulas_de_casa_y_viajes import CASA_Y_VIAJES
from academic_core.domain.circuits.physics.formulas_de_persecuciones_y_empujes import PERSECUCIONES_Y_EMPUJES
from academic_core.domain.circuits.physics.formulas_de_situaciones_corrientes import SITUACIONES
from academic_core.domain.circuits.physics.unidades import partir_clave

_EV, _C = _cte("e"), _cte("c")
#: constantes que aparecen en las fórmulas con su letra: valor, cómo se escribe y qué es
CONSTANTES: dict[str, tuple[float, str, str]] = {
    "G": (_cte("G"), "G", "G = 6,674·10⁻¹¹ N·m²/kg²"), "K": (1 / (4 * math.pi * _cte("eps0")), "K", "K = 8,988·10⁹ N·m²/C²"), "c": (_C, "c", "c = 2,998·10⁸ m/s"),
    "hp": (_cte("h"), "h", "h = 6,626·10⁻³⁴ J·s"), "qe": (_EV, "e", "e = 1,602·10⁻¹⁹ C"), "NA": (_cte("N_A"), "N_A", "N_A = 6,022·10²³ mol⁻¹"), "Rg": (_cte("R"), "R", "R = 8,314 J/(mol·K)"),
    "mu0": (_cte("mu0"), r"\mu_0", "μ₀ = 4π·10⁻⁷ T·m/A"), "eps0": (_cte("eps0"), r"\varepsilon_0", "ε₀ = 8,854·10⁻¹² F/m"), "I0": (1e-12, "I_0", "I₀ = 10⁻¹² W/m²"), "me": (_cte("m_e"), "m_e", "mₑ = 9,109·10⁻³¹ kg"),
}
#: unidad en que se da una letra → cuánto vale en la de las fórmulas
ESCALA = {"°": math.pi / 180, "eV": _EV, "nm": 1e-9}

#: un tiempo largo se dice también así: (a partir de cuántos segundos, cola de la clave, unidad, segundos que tiene)
TIEMPOS = ((31557600.0, "anos", "años", 31557600.0), (172800.0, "dias", "días", 86400.0), (3600.0, "h", "h", 3600.0))


@dataclass(frozen=True)
class Letra:
    letra: str
    clave: str
    signo: str
    nombre: str
    unidad: str
    latex: str


@dataclass(frozen=True)
class Tema:
    ident: str
    titulo: str
    letras: tuple[Letra, ...]
    formulas: tuple[str, ...]
    ejemplo: dict[str, float]
    supone: str = ""


_G = "g:gravedad_m_s2:+:Gravedad:m/s²"
_LISTA = """
# mru | Velocidad constante
v:velocidad_m_s:-:Velocidad:m/s ; d:distancia_m:-:Distancia recorrida:m ; t:tiempo_s:+:Tiempo:s
d = v*t
> v=25 t=12 | la velocidad no cambia
# mrua | Aceleración constante: velocidad, espacio y tiempo
v0:velocidad_inicial_m_s:-:Velocidad inicial:m/s ; v:velocidad_final_m_s:-:Velocidad final:m/s ; a:aceleracion_m_s2:-:Aceleración:m/s² ; t:tiempo_s:+:Tiempo:s ; s:espacio_m:-:Espacio recorrido:m
v = v0 + a*t ; s = v0*t + a*t**2/2 ; v**2 = v0**2 + 2*a*s ; s = (v0 + v)*t/2 ; s = v*t - a*t**2/2
> v0=25 v=0 a=-5 | la aceleración no cambia
# caida | Caída vertical, contando hacia abajo
v0:velocidad_inicial_m_s:0:Velocidad inicial, hacia abajo:m/s ; v:velocidad_final_m_s:0:Velocidad final:m/s ; h:altura_m:+:Altura que cae:m ; t:tiempo_s:+:Tiempo:s ; {g}
v = v0 + g*t ; h = v0*t + g*t**2/2 ; v**2 = v0**2 + 2*g*h ; h = (v0 + v)*t/2 ; h = v*t - g*t**2/2
> v0=0 h=80 g=9.8 | sin rozamiento del aire
# subida | Lanzamiento hacia arriba: hasta dónde y cuánto tarda
v0:velocidad_inicial_m_s:+:Velocidad con que se lanza:m/s ; H:altura_maxima_m:+:Altura que sube:m ; ts:tiempo_subida_s:+:Tiempo en subir:s:t_s ; tv:tiempo_vuelo_s:+:Tiempo en volver al punto de partida:s:t_v ; {g}
v0 = g*ts ; H = v0**2/(2*g) ; tv = 2*ts
> v0=20 g=9.8 | sin rozamiento del aire y volviendo a la altura de salida
# parabolico | Tiro parabólico que cae a la misma altura
v0:velocidad_inicial_m_s:+:Velocidad de lanzamiento:m/s ; al:angulo_deg:<:Ángulo de lanzamiento:°:\\alpha ; R:alcance_m:+:Alcance:m ; H:altura_maxima_m:+:Altura máxima:m ; tv:tiempo_vuelo_s:+:Tiempo de vuelo:s:t_v ; {g}
R = v0**2*sin(2*al)/g ; H = v0**2*sin(al)**2/(2*g) ; tv = 2*v0*sin(al)/g ; H = g*tv**2/8 ; R = v0*cos(al)*tv ; tan(al) = 4*H/R
> v0=20 al=30 g=9.8 | sin rozamiento del aire; sale y cae a la misma altura
# horizontal | Lanzamiento horizontal desde una altura
v0:velocidad_lanzamiento_m_s:0:Velocidad de lanzamiento, horizontal:m/s:v_0 ; h:altura_m:+:Altura desde la que se lanza:m ; t:tiempo_s:+:Tiempo hasta el suelo:s ; d:alcance_m:0:Distancia horizontal que recorre:m ; vy:velocidad_vertical_final_m_s:+:Velocidad vertical al llegar:m/s:v_y ; v:velocidad_final_m_s:+:Velocidad al llegar:m/s ; al:angulo_deg:<:Ángulo de caída, bajo la horizontal:°:\\alpha ; {g}
h = g*t**2/2 ; d = v0*t ; vy = g*t ; v = sqrt(v0**2 + vy**2) ; sin(al) = vy/v
> v0=10 h=20 g=9.8 | sin rozamiento con el aire
# encuentro | Dos que van uno hacia el otro
v1:velocidad_1_m_s:0:Velocidad del primero:m/s:v_1 ; v2:velocidad_2_m_s:0:Velocidad del segundo, en sentido contrario:m/s:v_2 ; d:distancia_m:+:Distancia que los separa al salir:m ; t:tiempo_s:+:Tiempo hasta que se encuentran:s ; x:recorrido_1_m:0:Lo que recorre el primero:m:x_1
d = (v1 + v2)*t ; x = v1*t
> v1=20 v2=30 d=1000 | salen a la vez y ninguno cambia de velocidad
# reaccion_y_frenada | Reaccionar y frenar
v0:velocidad_inicial_m_s:+:Velocidad al ver el obstáculo:m/s:v_0 ; tr:tiempo_reaccion_s:0:Tiempo de reacción:s:t_r ; a:deceleracion_m_s2:+:Frenada, sin signo:m/s² ; dr:distancia_reaccion_m:0:Lo que recorre antes de frenar:m:d_r ; df:distancia_frenada_m:+:Lo que recorre frenando:m:d_f ; d:distancia_total_m:+:Distancia hasta parar:m
dr = v0*tr ; v0**2 = 2*a*df ; d = dr + df
> v0=25 tr=0.8 a=6 | antes de frenar va a la misma velocidad; frena hasta parar
# circular | Movimiento circular uniforme
r:radio_m:+:Radio:m ; w:velocidad_angular_rad_s:+:Velocidad angular:rad/s:\\omega ; v:velocidad_m_s:+:Velocidad:m/s ; T:periodo_s:+:Periodo:s ; f:frecuencia_Hz:+:Frecuencia:Hz ; ac:aceleracion_normal_m_s2:+:Aceleración normal:m/s²:a_n ; m:masa_kg:+:Masa:kg ; F:fuerza_centripeta_N:+:Fuerza centrípeta:N
w = 2*pi*f ; T = 1/f ; w = 2*pi/T ; v = w*r ; ac = v**2/r ; ac = w**2*r ; F = m*ac
> r=0.5 f=2 m=0.2 | la velocidad angular no cambia
# segunda_ley | Segunda ley de Newton y peso
F:fuerza_N:-:Fuerza total:N ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:-:Aceleración:m/s²
F = m*a
> m=5 a=2 | la masa no cambia
# peso | Peso y masa
P:peso_N:+:Peso:N ; m:masa_kg:+:Masa:kg ; {g}
P = m*g
> m=70 g=9.8 |
# rozamiento | Arrastrar un cuerpo por un suelo horizontal
F:fuerza_N:0:Fuerza con que se tira:N ; m:masa_kg:+:Masa:kg ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento::\\mu ; Fr:fuerza_rozamiento_N:0:Fuerza de rozamiento:N:F_r ; a:aceleracion_m_s2:-:Aceleración:m/s² ; {g}
Fr = mu*m*g ; F - Fr = m*a
> F=50 m=10 mu=0.2 g=9.8 | la fuerza es horizontal y el cuerpo se mueve
# plano_inclinado | Bajar por un plano inclinado
al:angulo_deg:<:Inclinación del plano:°:\\alpha ; mu:coeficiente_rozamiento:0:Coeficiente de rozamiento::\\mu ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:0:Aceleración, plano abajo:m/s² ; N:fuerza_normal_N:+:Fuerza normal:N ; Fr:fuerza_rozamiento_N:0:Fuerza de rozamiento:N:F_r ; L:longitud_m:+:Distancia que baja, desde el reposo:m ; t:tiempo_s:+:Tiempo:s ; v:velocidad_final_m_s:0:Velocidad al final:m/s ; {g}
a = g*sin(al) - mu*g*cos(al) ; N = m*g*cos(al) ; Fr = mu*N ; L = a*t**2/2 ; v**2 = 2*a*L
> al=30 mu=0.2 m=5 g=9.8 L=2 | el cuerpo baja deslizando y parte del reposo
# ascensor | Ascensor: el cable o la báscula
T:tension_N:0:Tensión del cable, o lo que marca la báscula:N ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:-:Aceleración, positiva hacia arriba:m/s² ; {g}
T = m*(g + a)
> m=800 a=1 g=9.8 | la misma fórmula da la fuerza del suelo sobre quien va dentro
# impulso | Impulso y cantidad de movimiento
F:fuerza_N:-:Fuerza media:N ; t:tiempo_s:+:Tiempo que actúa:s ; m:masa_kg:+:Masa:kg ; v0:velocidad_inicial_m_s:-:Velocidad inicial:m/s ; v:velocidad_final_m_s:-:Velocidad final:m/s ; J:impulso_N_s:-:Impulso:N·s
J = F*t ; J = m*(v - v0)
> m=0.4 v0=0 v=25 t=0.01 | la fuerza es la media durante el golpe
# choque_pegados | Dos cuerpos que chocan y quedan unidos
m1:masa_1_kg:+:Masa del primero:kg:m_1 ; v1:velocidad_1_m_s:-:Velocidad del primero:m/s:v_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; v2:velocidad_2_m_s:-:Velocidad del segundo:m/s:v_2 ; v:velocidad_final_m_s:-:Velocidad final:m/s ; dE:energia_perdida_J:0:Energía cinética perdida:J:\\Delta E
m1*v1 + m2*v2 = (m1 + m2)*v ; dE = m1*v1**2/2 + m2*v2**2/2 - (m1 + m2)*v**2/2
> m1=2 v1=3 m2=4 v2=0 | no actúan fuerzas de fuera durante el choque
# choque_elastico | Choque elástico en línea recta
m1:masa_1_kg:+:Masa del primero:kg:m_1 ; v1:velocidad_1_m_s:-:Velocidad del primero:m/s:v_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; v2:velocidad_2_m_s:-:Velocidad del segundo:m/s:v_2 ; w1:velocidad_1_despues_m_s:-:Velocidad del primero después:m/s:v_1' ; w2:velocidad_2_despues_m_s:-:Velocidad del segundo después:m/s:v_2'
w1 = ((m1 - m2)*v1 + 2*m2*v2)/(m1 + m2) ; w2 = ((m2 - m1)*v2 + 2*m1*v1)/(m1 + m2)
> m1=2 v1=5 m2=3 v2=0 | no se pierde energía cinética; positivo es el sentido del primero
# trabajo | Trabajo y potencia
W:trabajo_J:-:Trabajo:J ; F:fuerza_N:+:Fuerza:N ; d:desplazamiento_m:+:Desplazamiento:m ; al:angulo_deg:o:Ángulo entre la fuerza y el desplazamiento:°:\\alpha ; P:potencia_W:-:Potencia:W ; t:tiempo_s:+:Tiempo:s
W = F*d*cos(al) ; P = W/t
> F=50 d=10 al=60 t=5 | la fuerza no cambia
# energia | Energía cinética y potencial
m:masa_kg:+:Masa:kg ; v:velocidad_m_s:0:Velocidad:m/s ; h:altura_m:-:Altura:m ; Ec:energia_cinetica_J:0:Energía cinética:J:E_c ; Ep:energia_potencial_J:-:Energía potencial:J:E_p ; Em:energia_mecanica_J:-:Energía mecánica:J:E_m ; {g}
Ec = m*v**2/2 ; Ep = m*g*h ; Em = Ec + Ep
> m=2 v=10 h=5 g=9.8 | la altura se cuenta desde el suelo
# energia_al_caer | Energía que se conserva al bajar
v0:velocidad_inicial_m_s:0:Velocidad arriba:m/s:v_0 ; h:desnivel_m:+:Lo que baja en vertical:m ; v:velocidad_final_m_s:0:Velocidad abajo:m/s ; m:masa_kg:+:Masa:kg ; Ec:energia_cinetica_J:0:Energía cinética abajo:J:E_c ; Ep:energia_perdida_J:+:Energía potencial que pierde:J:\\Delta E_p ; h1:altura_inicial_m:-:Altura al principio:m:h_1 ; h2:altura_final_m:-:Altura al final:m:h_2 ; {g}
h = h1 - h2 ; v**2 = v0**2 + 2*g*h ; Ec = m*v**2/2 ; Ep = m*g*h
> v0=0 h=10 m=3 g=9.8 | sin rozamiento; no importa el camino
# elevar | Potencia para subir un peso
P:potencia_W:+:Potencia:W ; m:masa_kg:+:Masa:kg ; h:altura_m:+:Altura:m ; t:tiempo_s:+:Tiempo:s ; W:trabajo_J:+:Trabajo:J ; v:velocidad_m_s:+:Velocidad de subida:m/s ; {g}
W = m*g*h ; P = W/t ; h = v*t ; P = m*g*v
> m=100 h=20 t=10 g=9.8 | sube a velocidad constante y sin pérdidas
# potencia_velocidad | Potencia, fuerza y velocidad
P:potencia_W:+:Potencia:W ; F:fuerza_N:+:Fuerza:N ; v:velocidad_m_s:+:Velocidad:m/s
P = F*v
> F=800 v=25 | la fuerza va en la dirección del movimiento
# rendimiento | Rendimiento
eta:rendimiento:1:Rendimiento::\\eta ; Eu:energia_util_J:+:Energía útil:J:E_u ; Et:energia_total_J:+:Energía total:J:E_t
eta = Eu/Et
> Eu=300 Et=1000 |
# muelle | Muelle: fuerza, energía y oscilación
k:constante_N_m:+:Constante del muelle:N/m ; x:alargamiento_m:+:Alargamiento:m ; F:fuerza_N:+:Fuerza:N ; Ep:energia_elastica_J:+:Energía elástica:J:E_p ; m:masa_kg:+:Masa:kg ; T:periodo_s:+:Periodo:s ; f:frecuencia_Hz:+:Frecuencia:Hz ; w:pulsacion_rad_s:+:Pulsación:rad/s:\\omega
F = k*x ; Ep = k*x**2/2 ; w = sqrt(k/m) ; w = 2*pi*f ; T = 1/f ; w = 2*pi/T
> k=200 m=0.5 x=0.1 | el muelle sigue la ley de Hooke y no hay rozamiento
# muelle_colgado | Peso colgado de un muelle
k:constante_N_m:+:Constante del muelle:N/m ; m:masa_kg:+:Masa colgada:kg ; x:alargamiento_m:+:Alargamiento:m ; F:fuerza_N:+:Fuerza que hace el muelle:N ; {g}
F = k*x ; F = m*g
> k=100 m=0.2 g=9.8 | en reposo, colgado
# mas | Movimiento armónico simple
A:amplitud_m:+:Amplitud:m ; w:pulsacion_rad_s:+:Pulsación:rad/s:\\omega ; T:periodo_s:+:Periodo:s ; f:frecuencia_Hz:+:Frecuencia:Hz ; vm:velocidad_maxima_m_s:+:Velocidad máxima:m/s:v_{max} ; am:aceleracion_maxima_m_s2:+:Aceleración máxima:m/s²:a_{max} ; x:posicion_m:-:Posición:m ; v:rapidez_m_s:0:Rapidez en esa posición:m/s
w = 2*pi*f ; T = 1/f ; w = 2*pi/T ; vm = A*w ; am = A*w**2 ; am = vm*w ; v**2 = w**2*(A**2 - x**2)
> A=0.05 f=2 | sin rozamiento
# pendulo | Péndulo simple
L:longitud_m:+:Longitud:m ; T:periodo_s:+:Periodo:s ; f:frecuencia_Hz:+:Frecuencia:Hz ; {g}
T = 2*pi*sqrt(L/g) ; T = 1/f
> L=1 g=9.8 | oscila con ángulos pequeños
# atraccion | Atracción entre dos masas
F:fuerza_N:+:Fuerza:N ; m1:masa_1_kg:+:Masa del primero:kg:m_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; d:distancia_m:+:Distancia:m
F = G*m1*m2/d**2
> m1=1000 m2=1000 d=2 | la distancia se mide entre los centros
# planeta | Gravedad en la superficie de un planeta
g:gravedad_m_s2:+:Gravedad en la superficie:m/s² ; M:masa_planeta_kg:+:Masa del planeta:kg ; R:radio_planeta_m:+:Radio del planeta:m ; ve:velocidad_escape_m_s:+:Velocidad de escape:m/s:v_e ; rho:densidad_media_kg_m3:+:Densidad media:kg/m³:\\rho ; m:masa_kg:+:Masa del cuerpo:kg ; P:peso_N:+:Peso del cuerpo:N
g = G*M/R**2 ; ve = sqrt(2*G*M/R) ; M = rho*4*pi*R**3/3 ; g = 4*pi*G*rho*R/3 ; ve = sqrt(2*g*R) ; P = m*g
> M=6.42e23 R=3.39e6 | planeta esférico y sin girar
# orbita | Órbita circular
M:masa_central_kg:+:Masa del cuerpo central:kg ; r:radio_orbita_m:+:Radio de la órbita:m ; v:velocidad_orbital_m_s:+:Velocidad orbital:m/s ; T:periodo_s:+:Periodo:s ; R:radio_planeta_m:+:Radio del cuerpo central:m ; h:altura_m:+:Altura sobre la superficie:m ; m:masa_satelite_kg:+:Masa del satélite:kg ; Em:energia_mecanica_J:-:Energía mecánica:J:E_m ; Ec:energia_cinetica_J:+:Energía cinética:J:E_c ; Ep:energia_potencial_J:-:Energía potencial:J:E_p ; Eo:energia_para_poner_en_orbita_J:+:Energía para ponerlo en órbita desde la superficie, sin contar el giro del planeta:J:E_{lanz} ; Ee:energia_para_escapar_J:+:Energía que falta para escapar:J:E_{esc} ; rs:radio_satelite_m:+:Radio del satélite:m:R_s ; rhos:densidad_satelite_kg_m3:+:Densidad del satélite:kg/m³:\\rho_s ; g:gravedad_superficie_m_s2:+:Gravedad en la superficie:m/s² ; P:peso_satelite_N:+:Peso del satélite en la superficie:N ; ac:aceleracion_orbita_m_s2:+:Aceleración en la órbita:m/s²:a_c
v = sqrt(G*M/r) ; r = R + h ; T = 2*pi*r/v ; T**2 = 4*pi**2*r**3/(G*M) ; Em = -G*M*m/(2*r) ; Ec = m*v**2/2 ; Ee = G*M*m/(2*r) ; Ep = -G*M*m/r ; ac = v**2/r ; Eo = G*M*m/R - G*M*m/(2*r) ; m = 4*pi*rhos*rs**3/3 ; g = G*M/R**2 ; P = m*g
> M=5.972e24 R=6.371e6 h=4e5 | órbita circular alrededor de un cuerpo mucho más pesado
# orbita_eliptica | Órbita elíptica: el punto más cercano y el más lejano
M:masa_central_kg:+:Masa del cuerpo central:kg ; R:radio_planeta_m:+:Radio del cuerpo central:m ; m:masa_satelite_kg:+:Masa del satélite:kg ; hp:altura_mas_cerca_m:+:Altura en el punto más cercano:m:h_p ; rp:distancia_mas_cerca_m:+:Distancia al centro en el punto más cercano:m:r_p ; vp:velocidad_mas_cerca_m_s:+:Velocidad en el punto más cercano:m/s:v_p ; ha:altura_mas_lejos_m:+:Altura en el punto más lejano:m:h_a ; ra:distancia_mas_lejos_m:+:Distancia al centro en el punto más lejano:m:r_a ; va:velocidad_mas_lejos_m_s:+:Velocidad en el punto más lejano:m/s:v_a ; a:semieje_mayor_m:+:Semieje mayor:m:a ; T:periodo_s:+:Periodo:s ; L:momento_angular_kg_m2_s:+:Momento angular:kg·m²/s ; Em:energia_mecanica_J:-:Energía mecánica:J:E_m ; W:trabajo_del_mas_lejano_al_mas_cercano_J:+:Trabajo de la gravedad del punto más lejano al más cercano:J:W ; rhos:densidad_del_que_gira_kg_m3:+:Densidad del que gira:kg/m³:\rho_s ; rs:radio_del_que_gira_m:+:Radio del que gira:m:r_s
rp = R + hp ; ra = R + ha ; 2*a = rp + ra ; vp**2 = G*M*(2/rp - 1/a) ; va**2 = G*M*(2/ra - 1/a) ; T**2 = 4*pi**2*a**3/(G*M) ; va*ra = vp*rp ; Em = -G*M*m/(2*a) ; L = m*rp*vp ; W = m*(vp**2 - va**2)/2 ; m = rhos*4*pi*rs**3/3
> M=5.972e24 R=6.371e6 m=500 hp=5e5 vp=9000 | solo actúa la gravedad de un cuerpo central mucho más pesado
# coulomb | Fuerza entre dos cargas
F:fuerza_N:-:Fuerza (positiva si se repelen):N ; q1:carga_1_C:-:Primera carga:C:q_1 ; q2:carga_2_C:-:Segunda carga:C:q_2 ; d:distancia_m:+:Distancia:m
F = K*q1*q2/d**2
> q1=2e-6 q2=-3e-6 d=0.1 | cargas puntuales en el vacío
# campo_carga | Campo y potencial de una carga
q:carga_C:-:Carga:C ; r:distancia_m:+:Distancia:m ; E:campo_V_m:-:Campo eléctrico (positivo hacia fuera):V/m ; V:potencial_V:-:Potencial:V
E = K*q/r**2 ; V = K*q/r ; V = E*r
> q=2e-9 r=0.3 | carga puntual en el vacío y potencial cero en el infinito
# campo_uniforme | Carga en un campo eléctrico uniforme
E:campo_V_m:+:Campo eléctrico:V/m ; U:tension_V:+:Diferencia de potencial:V:\\Delta V ; d:distancia_m:+:Distancia:m ; q:carga_C:+:Carga, sin signo:C ; F:fuerza_N:+:Fuerza:N ; W:trabajo_J:+:Trabajo del campo:J ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:+:Aceleración:m/s² ; v:velocidad_final_m_s:+:Velocidad final, partiendo del reposo:m/s
U = E*d ; F = q*E ; W = q*U ; F = m*a ; W = m*v**2/2
> U=100 d=0.02 q=1.602176634e-19 m=9.1093837e-31 | campo uniforme y sin gravedad
# condensador | Condensador: carga, tensión y energía
C:capacidad_F:+:Capacidad:F ; Q:carga_C:+:Carga:C ; V:tension_V:+:Tensión:V ; U:energia_J:+:Energía:J ; S:area_placas_m2:+:Área de las placas:m² ; d:separacion_m:+:Separación:m ; er:permitividad_relativa:+:Permitividad relativa::\\varepsilon_r
Q = C*V ; U = C*V**2/2 ; U = Q**2/(2*C) ; U = Q*V/2 ; C = er*eps0*S/d
> C=1e-4 V=12 |
# carga_rc | Condensador que se carga por una resistencia
R:resistencia_Ohm:+:Resistencia:Ω ; C:capacidad_F:+:Capacidad:F ; tau:constante_tiempo_s:+:Constante de tiempo:s:\\tau ; V:tension_V:+:Tensión de la pila:V ; Q:carga_final_C:+:Carga al final:C:Q ; I:corriente_inicial_A:+:Corriente al empezar:A:I_0 ; t:tiempo_s:+:Tiempo desde que se conecta:s ; u:tension_en_ese_tiempo_V:0:Tensión del condensador en ese tiempo:V:v
tau = R*C ; Q = C*V ; I = V/R ; u = V*(1 - exp(-t/tau))
> R=10000 C=1e-4 V=12 t=1 | el condensador empieza descargado
# ohm | Ley de Ohm, potencia y energía eléctrica
V:tension_V:+:Tensión:V ; I:corriente_A:+:Corriente:A ; R:resistencia_Ohm:+:Resistencia:Ω ; P:potencia_W:+:Potencia:W ; t:tiempo_s:+:Tiempo:s ; E:energia_J:+:Energía:J ; Q:carga_C:+:Carga que pasa:C
V = I*R ; P = V*I ; P = I**2*R ; P = V**2/R ; E = P*t ; Q = I*t
> V=230 P=60 | la resistencia no cambia
# dos_resistencias_serie | Dos resistencias en serie
R1:resistencia_1_Ohm:+:Primera resistencia:Ω:R_1 ; R2:resistencia_2_Ohm:+:Segunda resistencia:Ω:R_2 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente:A ; V1:tension_1_V:+:Tensión en la primera:V:V_1 ; V2:tension_2_V:+:Tensión en la segunda:V:V_2 ; P:potencia_W:+:Potencia total:W
R = R1 + R2 ; V = I*R ; V1 = I*R1 ; V2 = I*R2 ; P = V*I
> R1=3 R2=6 V=12 | la misma corriente pasa por las dos
# dos_resistencias_paralelo | Dos resistencias en paralelo
R1:resistencia_1_Ohm:+:Primera resistencia:Ω:R_1 ; R2:resistencia_2_Ohm:+:Segunda resistencia:Ω:R_2 ; R:resistencia_total_Ohm:+:Resistencia equivalente:Ω:R_{eq} ; V:tension_V:+:Tensión de la pila:V ; I:corriente_A:+:Corriente total:A ; I1:corriente_1_A:+:Corriente por la primera:A:I_1 ; I2:corriente_2_A:+:Corriente por la segunda:A:I_2 ; P:potencia_W:+:Potencia total:W
1/R = 1/R1 + 1/R2 ; V = I*R ; V = I1*R1 ; V = I2*R2 ; P = V*I
> R1=3 R2=6 V=12 | la misma tensión en las dos
# hilo_resistivo | Resistencia de un hilo
R:resistencia_Ohm:+:Resistencia:Ω ; rho:resistividad_Ohm_m:+:Resistividad:Ω·m:\\rho ; L:longitud_m:+:Longitud:m ; S:seccion_m2:+:Sección:m² ; D:diametro_m:+:Diámetro:m
R = rho*L/S ; S = pi*D**2/4
> rho=1.7e-8 L=100 S=1.5e-6 | hilo de sección constante
# pila | Pila con resistencia interna
eps:fem_V:+:Fuerza electromotriz:V:\\varepsilon ; ri:resistencia_interna_Ohm:0:Resistencia interna:Ω:r ; R:resistencia_Ohm:+:Resistencia exterior:Ω ; I:corriente_A:+:Corriente:A ; V:tension_V:+:Tensión entre los bornes:V
eps = I*(R + ri) ; V = eps - I*ri ; V = I*R
> eps=12 ri=0.5 R=5.5 |
# hilo_campo | Campo magnético de un hilo recto
B:campo_T:+:Campo magnético:T ; I:corriente_A:+:Corriente:A ; d:distancia_m:+:Distancia al hilo:m
B = mu0*I/(2*pi*d)
> I=10 d=0.05 | hilo recto muy largo, en el vacío
# hilos_paralelos | Fuerza entre dos hilos paralelos
f:fuerza_por_metro_N_m:+:Fuerza por metro:N/m ; I1:corriente_1_A:+:Primera corriente:A:I_1 ; I2:corriente_2_A:+:Segunda corriente:A:I_2 ; d:distancia_m:+:Distancia:m
f = mu0*I1*I2/(2*pi*d)
> I1=5 I2=8 d=0.1 | hilos rectos y largos; se atraen si las corrientes van en el mismo sentido
# solenoide | Campo dentro de una bobina
B:campo_T:+:Campo magnético:T ; N:espiras:+:Número de espiras: ; I:corriente_A:+:Corriente:A ; L:longitud_m:+:Longitud:m ; r:radio_m:+:Radio de las espiras:m ; S:area_m2:+:Área de cada espira:m² ; F:flujo_total_Wb:+:Flujo a través de todas las espiras:Wb:\\Phi
B = mu0*N*I/L ; S = pi*r**2 ; F = N*B*S
> N=500 I=2 L=0.25 | bobina larga, sin núcleo
# espira | Campo en el centro de una espira circular
B:campo_T:+:Campo magnético:T ; N:espiras:+:Número de espiras: ; I:corriente_A:+:Corriente:A ; r:radio_m:+:Radio:m
B = mu0*N*I/(2*r)
> N=1 I=5 r=0.1 | en el vacío
# lorentz | Carga que se mueve en un campo magnético
q:carga_C:+:Carga, sin signo:C ; v:velocidad_m_s:+:Velocidad:m/s ; B:campo_T:+:Campo magnético:T ; al:angulo_deg:o:Ángulo entre la velocidad y el campo:°:\\alpha ; F:fuerza_N:0:Fuerza:N ; m:masa_kg:+:Masa:kg ; a:aceleracion_m_s2:0:Aceleración:m/s²
F = q*v*B*sin(al) ; F = m*a
> q=1.602176634e-19 v=1e6 B=0.2 al=90 | velocidad mucho menor que la de la luz
# giro_magnetico | Carga que gira en un campo magnético
q:carga_C:+:Carga, sin signo:C ; m:masa_kg:+:Masa:kg ; v:velocidad_m_s:+:Velocidad:m/s ; B:campo_T:+:Campo magnético:T ; r:radio_m:+:Radio:m ; T:periodo_s:+:Periodo:s ; f:frecuencia_Hz:+:Frecuencia:Hz ; F:fuerza_N:+:Fuerza:N ; U:tension_V:+:Tensión que la acelera:V:\\Delta V ; Ec:energia_cinetica_J:+:Energía cinética:J:E_c
r = m*v/(q*B) ; T = 2*pi*m/(q*B) ; T = 1/f ; F = q*v*B ; Ec = m*v**2/2 ; Ec = q*U
> q=1.602176634e-19 m=1.67262192e-27 v=1e6 B=0.2 | la velocidad es perpendicular al campo y mucho menor que la de la luz
# fuerza_hilo | Fuerza sobre un hilo en un campo magnético
F:fuerza_N:0:Fuerza:N ; B:campo_T:+:Campo magnético:T ; I:corriente_A:+:Corriente:A ; L:longitud_m:+:Longitud:m ; al:angulo_deg:o:Ángulo entre el hilo y el campo:°:\\alpha
F = B*I*L*sin(al)
> B=0.5 I=4 L=0.3 al=90 | campo uniforme
# induccion | Fuerza electromotriz inducida
E:fem_V:+:Fuerza electromotriz, sin signo:V:|\\varepsilon| ; N:espiras:+:Número de espiras: ; dF:variacion_flujo_Wb:+:Variación del flujo:Wb:\\Delta\\Phi ; t:tiempo_s:+:Tiempo:s ; B:variacion_campo_T:+:Variación del campo:T:\\Delta B ; S:area_m2:+:Área de cada espira:m² ; R:resistencia_Ohm:+:Resistencia:Ω ; I:corriente_A:+:Corriente inducida:A
E = N*dF/t ; dF = B*S ; I = E/R
> N=100 B=0.4 S=0.01 t=0.1 | el campo es perpendicular a las espiras y cambia a ritmo constante
# induccion_de_a | Flujo que cambia de un valor a otro
N:espiras:+:Número de espiras: ; F1:flujo_inicial_Wb:-:Flujo al principio, por espira:Wb:\\Phi_1 ; F2:flujo_final_Wb:-:Flujo al final, por espira:Wb:\\Phi_2 ; B1:campo_inicial_T:-:Campo al principio:T:B_1 ; B2:campo_final_T:-:Campo al final:T:B_2 ; S:area_m2:+:Área de cada espira:m² ; t:tiempo_s:+:Tiempo que tarda:s ; E:fem_media_V:-:Fuerza electromotriz media:V:\\varepsilon ; R:resistencia_Ohm:+:Resistencia:Ω ; I:corriente_A:-:Corriente inducida:A
F1 = B1*S ; F2 = B2*S ; E = -N*(F2 - F1)/t ; I = E/R
> N=1 B1=0.1 B2=0.5 S=0.02 t=0.2 | campo perpendicular a las espiras; el signo menos dice que se opone al cambio
# alternador | Bobina que gira en un campo magnético
E:fem_maxima_V:+:Fuerza electromotriz máxima:V:\\varepsilon_{max} ; N:espiras:+:Número de espiras: ; B:campo_T:+:Campo magnético:T ; S:area_m2:+:Área:m² ; w:velocidad_angular_rad_s:+:Velocidad angular:rad/s:\\omega ; f:frecuencia_Hz:+:Frecuencia:Hz ; r:radio_si_es_circular_m:+:Radio, si la espira es circular:m ; l:lado_si_es_cuadrada_m:+:Lado, si la espira es cuadrada:m:l ; T:periodo_s:+:Periodo:s ; Fm:flujo_maximo_Wb:+:Flujo máximo por espira:Wb:\\Phi_{max} ; Ef:fem_eficaz_V:+:Fuerza electromotriz eficaz:V:\\varepsilon_{ef} ; t:tiempo_s:0:Tiempo desde que el campo atraviesa la bobina de frente:s ; F:flujo_en_ese_tiempo_Wb:-:Flujo por espira en ese tiempo:Wb:\\Phi ; e:fem_en_ese_tiempo_V:-:Fuerza electromotriz en ese tiempo:V:\\varepsilon ; R:resistencia_ohm:+:Resistencia de la bobina:Ω ; Im:corriente_maxima_A:+:Corriente máxima:A:I_{max}
Fm = B*S ; F = B*S*cos(w*t) ; e = N*B*S*w*sin(w*t) ; E = N*B*S*w ; w = 2*pi*f ; T = 1/f ; S = pi*r**2 ; S = l**2 ; Ef = E/sqrt(2) ; Im = E/R
> N=1 B=0.5 r=0.1 f=50 | gira a velocidad constante alrededor de un eje perpendicular al campo
# campo_alterno | Campo que oscila a través de una bobina quieta
B:campo_maximo_T:+:Campo magnético máximo:T:B_0 ; N:espiras:+:Número de espiras: ; S:area_m2:+:Área:m² ; r:radio_si_es_circular_m:+:Radio, si la espira es circular:m ; l:lado_si_es_cuadrada_m:+:Lado, si la espira es cuadrada:m:l ; w:pulsacion_rad_s:+:Pulsación:rad/s:\\omega ; f:frecuencia_Hz:+:Frecuencia:Hz ; E:fem_maxima_V:+:Fuerza electromotriz máxima:V:\\varepsilon_{max} ; R:resistencia_ohm:+:Resistencia de la bobina:Ω ; Im:corriente_maxima_A:+:Corriente máxima:A:I_{max}
E = N*B*S*w ; w = 2*pi*f ; S = pi*r**2 ; S = l**2 ; Im = E/R
> N=1 B=0.2 r=0.1 w=100 R=10 | el campo es perpendicular a la bobina y vale B₀·sen(ωt)
# campo_que_se_apaga | Campo que se apaga a través de una bobina
B0:campo_al_empezar_T:+:Campo al empezar:T:B_0 ; tau:constante_de_tiempo_s:+:Tiempo en que el campo baja a 1/e:s:\\tau ; t:tiempo_s:0:Tiempo desde que empieza:s ; B:campo_en_ese_tiempo_T:+:Campo en ese tiempo:T ; N:espiras:+:Número de espiras: ; S:area_m2:+:Área:m² ; F:flujo_total_Wb:+:Flujo a través de toda la bobina:Wb:\\Phi ; e:fem_en_ese_tiempo_V:+:Fuerza electromotriz en ese tiempo:V:\\varepsilon ; R:resistencia_ohm:+:Resistencia de la bobina:Ω ; I:corriente_en_ese_tiempo_A:+:Corriente en ese tiempo:A ; w:velocidad_angular_si_gira_rad_s:+:Velocidad angular, si se pone a girar con el campo que queda:rad/s:\\omega ; E:fem_maxima_al_girar_V:+:Fuerza electromotriz máxima al girar:V:\\varepsilon_{max} ; Im:corriente_maxima_al_girar_A:+:Corriente máxima al girar:A:I_{max}
B = B0*exp(-t/tau) ; F = N*B*S ; e = F/tau ; I = e/R ; E = N*B*S*w ; Im = E/R
> N=20 B0=0.4 tau=0.01 t=0.005 S=0.02 R=5 | el campo es perpendicular a la bobina y baja como B₀·e^(−t/τ)
# transformador | Transformador ideal
V1:tension_1_V:+:Tensión del primario:V:V_1 ; V2:tension_2_V:+:Tensión del secundario:V:V_2 ; N1:espiras_1:+:Espiras del primario::N_1 ; N2:espiras_2:+:Espiras del secundario::N_2 ; I1:corriente_1_A:+:Corriente del primario:A:I_1 ; I2:corriente_2_A:+:Corriente del secundario:A:I_2
V1/V2 = N1/N2 ; V1*I1 = V2*I2 ; N1*I1 = N2*I2
> V1=230 V2=12 N1=1000 I2=2 | sin pérdidas
# onda | Velocidad, longitud de onda y frecuencia
v:velocidad_onda_m_s:+:Velocidad de la onda:m/s ; lam:longitud_onda_m:+:Longitud de onda:m:\\lambda ; f:frecuencia_Hz:+:Frecuencia:Hz ; T:periodo_s:+:Periodo:s ; k:numero_onda_rad_m:+:Número de onda:rad/m ; w:pulsacion_rad_s:+:Pulsación:rad/s:\\omega ; A:amplitud_m:+:Amplitud:m ; vm:velocidad_maxima_punto_m_s:+:Velocidad máxima de un punto:m/s:v_{max} ; am:aceleracion_maxima_punto_m_s2:+:Aceleración máxima de un punto:m/s²:a_{max} ; d:distancia_que_recorre_m:+:Distancia que recorre la onda:m ; dt:tiempo_en_llegar_s:+:Tiempo que tarda en recorrerla:s:\\Delta t
v = lam*f ; T = 1/f ; k = 2*pi/lam ; w = 2*pi*f ; v = w/k ; vm = w*A ; am = w**2*A ; d = v*dt
> v=340 f=440 | medio homogéneo
# refraccion | Refracción de la luz
n1:indice_1:>:Índice del primer medio::n_1 ; i:angulo_incidencia_deg:<:Ángulo de incidencia:°:i ; n2:indice_2:>:Índice del segundo medio::n_2 ; r:angulo_refraccion_deg:<:Ángulo de refracción:°:r
n1*sin(i) = n2*sin(r)
> n1=1 i=45 n2=1.33 | ángulos medidos desde la normal
# angulo_limite | Ángulo límite y reflexión total
n1:indice_1:>:Índice del medio de donde viene la luz::n_1 ; n2:indice_2:>:Índice del otro medio::n_2 ; L:angulo_limite_deg:<:Ángulo límite:° ; h:profundidad_foco_m:+:Profundidad del foco de luz:m ; R:radio_circulo_m:+:Radio del círculo por donde sale la luz:m
sin(L) = n2/n1 ; R = h*tan(L)
> n1=1.5 n2=1 | la luz va hacia un medio de menor índice
# prisma | Rayo que cruza un prisma
n:indice_prisma:>:Índice del prisma: ; n0:indice_exterior:>:Índice de lo que hay fuera::n_0 ; A:angulo_prisma_deg:<:Ángulo del vértice del prisma:° ; i:angulo_entrada_deg:n:Ángulo con que entra:° ; r1:angulo_refraccion_1_deg:n:Ángulo dentro, tras la primera cara:°:r_1 ; r2:angulo_incidencia_2_deg:n:Ángulo con que llega a la segunda cara:°:r_2 ; e:angulo_salida_deg:n:Ángulo con que sale:° ; de:desviacion_deg:-:Lo que se desvía en total:°:\\delta ; x:distancia_al_vertice_m:+:Distancia del vértice al punto de entrada:m ; s:recorrido_dentro_m:+:Recorrido dentro del prisma:m ; t:tiempo_dentro_s:+:Tiempo que tarda en cruzarlo:s
n0*sin(i) = n*sin(r1) ; A = r1 + r2 ; n*sin(r2) = n0*sin(e) ; de = i + e - A ; s = x*sin(A)/cos(r2) ; t = n*s/c
> n=1.5 n0=1 A=60 i=50 | ángulos medidos desde la normal de cada cara; el rayo va en el plano perpendicular a la arista
# prisma_limite | Con qué ángulo entrar en un prisma para que la luz no salga
n:indice_prisma:>:Índice del prisma: ; n0:indice_exterior:>:Índice de lo que hay fuera::n_0 ; A:angulo_prisma_deg:<:Ángulo del vértice del prisma:° ; L:angulo_limite_deg:<:Ángulo límite en la segunda cara:° ; r1:angulo_refraccion_1_deg:n:Ángulo dentro, tras la primera cara:°:r_1 ; im:angulo_incidencia_minimo_deg:n:Ángulo de entrada a partir del cual sale:°:i_{min}
sin(L) = n0/n ; A = r1 + L ; n0*sin(im) = n*sin(r1)
> n=1.66 n0=1 A=60 | con un ángulo de entrada menor, la luz se refleja entera en la segunda cara
# lente | Lente delgada
D:distancia_objeto_pantalla_m:-:Distancia del objeto a la imagen o a la pantalla:m ; f:distancia_focal_m:-:Distancia focal, positiva si es convergente:m:f' ; s:distancia_objeto_m:+:Distancia del objeto a la lente:m:d_o ; si:distancia_imagen_m:-:Distancia de la imagen, positiva al otro lado:m:d_i ; M:aumento:-:Aumento, negativo si está invertida: ; y:tamano_objeto_m:+:Tamaño del objeto:m:y ; yi:tamano_imagen_m:-:Tamaño de la imagen, negativo si está invertida:m:y' ; P:potencia_dioptrias:-:Potencia de la lente:1/m
1/f = 1/s + 1/si ; M = -si/s ; yi = M*y ; P = 1/f ; s = f*(1 - 1/M) ; si = f*(1 - M) ; D = s + si ; D = s*(1 - M) ; D*f = s*(D - s)
> f=0.1 s=0.3 y=0.02 | lente delgada en aire; aquí las distancias al objeto y a la imagen real son positivas
# lente_dos_posiciones | La misma lente con el objeto en dos sitios
f:distancia_focal_m:-:Distancia focal, positiva si es convergente:m:f' ; P:potencia_dioptrias:-:Potencia de la lente:1/m ; y:tamano_objeto_m:+:Tamaño del objeto:m:y ; s1:distancia_objeto_antes_m:+:Distancia del objeto a la lente, primer sitio:m:d_{o1} ; i1:distancia_imagen_antes_m:-:Distancia de la imagen, primer sitio:m:d_{i1} ; M1:aumento_antes:-:Aumento en el primer sitio::M_1 ; y1:tamano_imagen_antes_m:-:Tamaño de la imagen, primer sitio:m:y'_1 ; s2:distancia_objeto_despues_m:+:Distancia del objeto a la lente, segundo sitio:m:d_{o2} ; i2:distancia_imagen_despues_m:-:Distancia de la imagen, segundo sitio:m:d_{i2} ; M2:aumento_despues:-:Aumento en el segundo sitio::M_2 ; y2:tamano_imagen_despues_m:-:Tamaño de la imagen, segundo sitio:m:y'_2
y1 = M1*y ; M1 = -i1/s1 ; 1/f = 1/s1 + 1/i1 ; P = 1/f ; 1/f = 1/s2 + 1/i2 ; M2 = -i2/s2 ; y2 = M2*y
> s1=0.05 y=0.02 y1=0.04 s2=0.3 | lente delgada en aire; las distancias al objeto y a la imagen real son positivas, y una imagen invertida tiene aumento negativo
# dos_lentes | Dos lentes seguidas
f1:focal_1_m:-:Distancia focal de la primera, positiva si es convergente:m:f_1 ; f2:focal_2_m:-:Distancia focal de la segunda:m:f_2 ; L:separacion_m:+:Separación entre las lentes:m ; s1:distancia_objeto_m:+:Distancia del objeto a la primera:m:d_{o1} ; i1:distancia_imagen_1_m:-:Distancia de la primera imagen a la primera lente:m:d_{i1} ; s2:distancia_objeto_2_m:-:Distancia de esa imagen a la segunda lente:m:d_{o2} ; i2:distancia_imagen_final_m:-:Distancia de la imagen final a la segunda lente, positiva al otro lado:m:d_{i2} ; y:tamano_objeto_m:+:Tamaño del objeto:m:y ; y1:tamano_imagen_1_m:-:Tamaño de la primera imagen:m:y_1 ; y2:tamano_imagen_final_m:-:Tamaño de la imagen final, negativo si está invertida:m:y_2 ; M:aumento_total:-:Aumento total:
1/f1 = 1/s1 + 1/i1 ; s2 = L - i1 ; 1/f2 = 1/s2 + 1/i2 ; y1 = -y*i1/s1 ; y2 = -y1*i2/s2 ; M = i1*i2/(s1*s2)
> f1=0.1 f2=0.05 L=0.3 s1=0.2 y=0.01 | lentes delgadas en aire con el mismo eje; la imagen de la primera es el objeto de la segunda
# doppler | Efecto Doppler del sonido
f:frecuencia_emitida_Hz:+:Frecuencia que se emite:Hz ; fo:frecuencia_oida_Hz:+:Frecuencia que se oye:Hz:f_o ; vs:velocidad_foco_m_s:-:Velocidad del que emite, positiva si se acerca:m/s:v_s ; vo:velocidad_observador_m_s:-:Velocidad del que oye, positiva si se acerca:m/s:v_o ; v:velocidad_sonido_m_s:+:Velocidad del sonido:m/s
fo = f*(v + vo)/(v - vs)
> f=700 vs=30 vo=0 v=340 | los dos se mueven en la línea que los une, más despacio que el sonido
# luz_en_un_medio | Luz que entra en un medio transparente
n:indice_refraccion:>:Índice de refracción: ; v:velocidad_m_s:+:Velocidad en el medio:m/s ; x:fraccion_de_c:1:Velocidad en el medio, en partes de c: ; lam0:longitud_onda_vacio_nm:+:Longitud de onda en el vacío:nm:\\lambda_0 ; lam:longitud_onda_medio_nm:+:Longitud de onda en el medio:nm:\\lambda ; f:frecuencia_Hz:+:Frecuencia:Hz
v = c/n ; v = x*c ; lam = lam0/n ; f = c/lam0
> n=1.33 lam0=600 | la frecuencia no cambia al pasar de un medio a otro
# lamina | Luz que pasa de un medio a una lámina y de ella a otro medio
n1:indice_primer_medio:>:Índice del medio del que viene::n_1 ; n2:indice_lamina:>:Índice de la lámina::n_2 ; n3:indice_ultimo_medio:>:Índice del medio al que sale::n_3 ; f:frecuencia_Hz:+:Frecuencia:Hz ; lam0:longitud_onda_vacio_nm:+:Longitud de onda en el vacío:nm:\\lambda_0 ; lam1:longitud_onda_primer_medio_nm:+:Longitud de onda en el medio del que viene:nm:\\lambda_1 ; lam2:longitud_onda_lamina_nm:+:Longitud de onda en la lámina:nm:\\lambda_2 ; i:angulo_incidencia_deg:n:Ángulo de incidencia:°:\\theta_1 ; r:angulo_en_la_lamina_deg:n:Ángulo dentro de la lámina:°:\\theta_2 ; x:desplazamiento_m:0:Distancia a lo largo de la cara entre la entrada y la salida:m:x ; d:espesor_m:+:Espesor de la lámina:m:d ; v2:velocidad_en_la_lamina_m_s:+:Velocidad en la lámina:m/s:v_2 ; t:tiempo_en_cruzar_s:+:Tiempo que tarda en cruzarla:s ; iL:angulo_para_no_salir_deg:<:Ángulo de incidencia desde el que ya no sale:°:\\theta_L
f = c/lam0 ; lam1 = lam0/n1 ; lam2 = lam0/n2 ; n1*sin(i) = n2*sin(r) ; x = d*tan(r) ; v2 = c/n2 ; t = d/(v2*cos(r)) ; n1*sin(iL) = n3
> n1=1 n2=1.5 i=30 d=0.02 | las dos caras son paralelas
# sonido | Intensidad y nivel del sonido
I:intensidad_W_m2:+:Intensidad:W/m² ; b:nivel_dB:-:Nivel de intensidad:dB:\\beta ; P:potencia_W:+:Potencia de la fuente:W ; r:distancia_m:+:Distancia a la fuente:m ; N:fuentes_iguales:+:Número de fuentes iguales: ; P1:potencia_de_cada_una_W:+:Potencia de cada una:W:P_1 ; S:superficie_que_recibe_m2:+:Superficie que recibe el sonido:m² ; Pr:potencia_recibida_W:+:Potencia que llega a esa superficie:W:P_r
b = 10*log(I/I0, 10) ; I = P/(4*pi*r**2) ; P = N*P1 ; Pr = I*S
> P=0.5 r=15 | la fuente emite igual en todas las direcciones y nada se absorbe
# sonidos_iguales | Una fuente medida de cerca y varias iguales oídas en otro sitio
b1:nivel_de_una_dB:-:Nivel de una sola, donde se mide:dB:\\beta_1 ; r1:distancia_de_la_medida_m:+:Distancia a la que se mide:m:r_1 ; I1:intensidad_de_una_W_m2:+:Intensidad de una sola, donde se mide:W/m²:I_1 ; P1:potencia_de_cada_una_W:+:Potencia de cada una:W:P_1 ; N:fuentes_iguales:+:Número de fuentes iguales: ; r:distancia_del_oyente_m:+:Distancia de todas al otro sitio:m ; I:intensidad_en_el_otro_sitio_W_m2:+:Intensidad de todas en el otro sitio:W/m² ; b:nivel_en_el_otro_sitio_dB:-:Nivel de todas en el otro sitio:dB:\\beta ; q:cuantas_veces_mas_lejos:+:Cuántas veces más lejos está el otro sitio::r/r_1 ; x:cuantas_veces_el_nivel:0:Cuántas veces el nivel de una sola::\\beta/\\beta_1
b1 = 10*log(I1/I0, 10) ; I1 = P1/(4*pi*r1**2) ; I = N*P1/(4*pi*r**2) ; b = 10*log(I/I0, 10) ; b = x*b1 ; r = q*r1 ; b = b1 + 10*log(N, 10) - 20*log(q, 10)
> b1=80 r1=2 N=4 r=10 | cada fuente emite igual en todas las direcciones, nada se absorbe y las intensidades se suman
# foton | Fotón: energía, frecuencia y longitud de onda
E:energia_foton_eV:+:Energía del fotón:eV ; f:frecuencia_Hz:+:Frecuencia:Hz ; lam:longitud_onda_nm:+:Longitud de onda:nm:\\lambda ; p:momento_kg_m_s:+:Cantidad de movimiento:kg·m/s
E = hp*f ; c = lam*f ; E = hp*c/lam ; p = hp/lam
> lam=500 | en el vacío
# haz_de_fotones | Fotones que emite una fuente de luz
P:potencia_W:+:Potencia de la fuente:W ; lam:longitud_onda_nm:+:Longitud de onda:nm:\\lambda ; f:frecuencia_Hz:+:Frecuencia:Hz ; E:energia_foton_J:+:Energía de un fotón:J ; n:fotones_por_segundo_1_s:+:Fotones por segundo:1/s ; t:tiempo_s:+:Tiempo:s ; Et:energia_en_ese_tiempo_J:+:Energía en ese tiempo:J:E_t
c = lam*f ; E = hp*f ; P = n*E ; Et = P*t
> P=5e-3 lam=633 | luz de un solo color
# fotoelectrico | Efecto fotoeléctrico
lam:longitud_onda_nm:+:Longitud de onda de la luz:nm:\\lambda ; f:frecuencia_Hz:+:Frecuencia de la luz:Hz ; E:energia_foton_eV:+:Energía del fotón:eV ; W:trabajo_extraccion_eV:+:Trabajo de extracción:eV ; f0:frecuencia_umbral_Hz:+:Frecuencia umbral:Hz:f_0 ; lam0:longitud_onda_umbral_nm:+:Longitud de onda umbral:nm:\\lambda_0 ; Ec:energia_cinetica_eV:0:Energía cinética máxima:eV:E_c ; V0:potencial_frenado_V:0:Potencial de frenado:V:V_0 ; v:velocidad_electron_m_s:0:Velocidad máxima de los electrones:m/s ; lb:longitud_onda_de_broglie_nm:+:Longitud de onda de De Broglie de esos electrones:nm:\\lambda_e
c = lam*f ; E = hp*f ; E = W + Ec ; W = hp*f0 ; c = lam0*f0 ; Ec = qe*V0 ; Ec = me*v**2/2 ; lb = hp/(me*v)
> lam=400 W=2.28 | cada fotón arranca un solo electrón
# dos_luces | Efecto fotoeléctrico con dos luces: la constante de Planck
l1:longitud_onda_1_nm:+:Longitud de onda de la primera luz:nm:\\lambda_1 ; l2:longitud_onda_2_nm:+:Longitud de onda de la segunda luz:nm:\\lambda_2 ; f1:frecuencia_1_Hz:+:Frecuencia de la primera luz:Hz ; f2:frecuencia_2_Hz:+:Frecuencia de la segunda luz:Hz ; V1:potencial_frenado_1_V:0:Potencial de frenado con la primera:V ; V2:potencial_frenado_2_V:0:Potencial de frenado con la segunda:V ; h:constante_de_planck_J_s:+:Constante de Planck que sale de esas medidas:J·s ; W:trabajo_extraccion_eV:+:Trabajo de extracción:eV
c = l1*f1 ; c = l2*f2 ; h = qe*(V1 - V2)/(f1 - f2) ; W = h*f1 - qe*V1 ; W = h*f2 - qe*V2
> l1=400 V1=1.1 l2=500 V2=0.48 | el mismo metal con las dos luces; h se deduce de las medidas, no se da por sabida
# broglie | Longitud de onda de De Broglie
lam:longitud_onda_m:+:Longitud de onda:m:\\lambda ; m:masa_kg:+:Masa:kg ; v:velocidad_m_s:+:Velocidad:m/s ; p:momento_kg_m_s:+:Cantidad de movimiento:kg·m/s ; Ec:energia_cinetica_eV:+:Energía cinética:eV:E_c
lam = hp/p ; p = m*v ; Ec = p**2/(2*m)
> m=9.1093837e-31 v=1e6 | velocidad mucho menor que la de la luz
# relatividad | Relatividad: longitud, tiempo y energía
b:beta:1:Velocidad, en partes de c::\\beta ; v:velocidad_m_s:+:Velocidad:m/s ; ga:gamma:>:Factor de Lorentz::\\gamma ; L0:longitud_propia_m:+:Longitud en reposo:m:L_0 ; L:longitud_m:+:Longitud que se mide en movimiento:m ; t0:tiempo_propio_s:+:Tiempo en el reloj que viaja:s:t_0 ; t:tiempo_s:+:Tiempo en el reloj que se queda:s ; m:masa_kg:+:Masa en reposo:kg ; E0:energia_reposo_J:+:Energía en reposo:J:E_0 ; E:energia_total_J:+:Energía total:J ; Ec:energia_cinetica_J:+:Energía cinética:J:E_c
v = b*c ; ga = 1/sqrt(1 - b**2) ; L = L0/ga ; t = ga*t0 ; E0 = m*c**2 ; E = ga*E0 ; Ec = E - E0
> b=0.8 L0=100 | movimiento a velocidad constante
# masa_energia | Masa y energía
E:energia_J:+:Energía:J ; m:masa_kg:+:Masa:kg
E = m*c**2
> m=0.001 |
# radiactividad | Desintegración radiactiva
N0:nucleos_iniciales:+:Cantidad al principio (núcleos, masa o actividad)::N_0 ; N:nucleos:+:Cantidad que queda: ; x:fraccion_que_queda:1:Fracción que queda: ; xd:fraccion_perdida:1:Fracción que ya se ha desintegrado::x_d ; t:tiempo_s:+:Tiempo:s ; T:semivida_s:+:Periodo de semidesintegración:s:T_{1/2} ; k:constante_radiactiva_1_s:+:Constante radiactiva:1/s:\\lambda ; tau:vida_media_s:+:Vida media:s:\\tau ; n:semividas_que_pasan:+:Semividas que han pasado::n
x = exp(-k*t) ; N = N0*x ; xd = 1 - x ; k = log(2)/T ; tau = 1/k ; x = 2**(-n) ; t = n*T
> x=0.25 T=1.808e11 |
# actividad | Actividad de una muestra radiactiva
A:actividad_Bq:+:Actividad:Bq ; N:nucleos:+:Número de núcleos: ; m:masa_kg:+:Masa del isótopo:kg ; Mm:masa_molar_g_mol:+:Masa molar:g/mol:M ; T:semivida_s:+:Periodo de semidesintegración:s:T_{1/2} ; k:constante_radiactiva_1_s:+:Constante radiactiva:1/s:\\lambda ; tau:vida_media_s:+:Vida media:s:\\tau ; V:volumen_m3:+:Volumen en el que está repartida:m³ ; a:actividad_por_volumen_Bq_m3:+:Actividad por metro cúbico:Bq/m³:a ; mp:masa_del_paciente_kg:+:Masa del cuerpo que la recibe:kg:m_p ; D:actividad_por_kilo_Bq_kg:+:Actividad por kilo de ese cuerpo:Bq/kg:a_p
A = k*N ; N = m*1000*NA/Mm ; k = log(2)/T ; tau = 1/k ; A = a*V ; A = D*mp
> m=1e-6 Mm=226 T=5.05e10 | todos los núcleos de la muestra son del mismo isótopo
# actividad_dos_medidas | Actividad medida en dos momentos
A1:actividad_primera_Bq:+:Actividad en la primera medida:Bq:A_1 ; t1:tiempo_primera_s:0:Tiempo desde el principio hasta la primera medida:s:t_1 ; A2:actividad_segunda_Bq:+:Actividad en la segunda medida:Bq:A_2 ; t2:tiempo_segunda_s:0:Tiempo desde el principio hasta la segunda medida:s:t_2 ; k:constante_radiactiva_1_s:+:Constante radiactiva:1/s:\\lambda ; T:semivida_s:+:Periodo de semidesintegración:s:T_{1/2} ; A0:actividad_al_principio_Bq:+:Actividad al principio:Bq:A_0 ; N0:nucleos_al_principio:+:Núcleos al principio::N_0 ; m0:masa_al_principio_kg:+:Masa del isótopo al principio:kg:m_0 ; Mm:masa_molar_g_mol:+:Masa molar:g/mol:M
k = log(A1/A2)/(t2 - t1) ; k = log(2)/T ; A1 = A0*exp(-k*t1) ; A2 = A0*exp(-k*t2) ; A0 = k*N0 ; N0 = m0*1000*NA/Mm
> A1=8000 t1=3600 A2=2000 t2=10800 Mm=99 | todos los núcleos que se desintegran son del mismo isótopo
# densidad | Densidad
rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho ; m:masa_kg:+:Masa:kg ; V:volumen_m3:+:Volumen:m³
rho = m/V
> m=2.7 V=0.001 |
# presion | Presión de una fuerza sobre una superficie
p:presion_Pa:+:Presión:Pa ; F:fuerza_N:+:Fuerza:N ; S:superficie_m2:+:Superficie:m²
p = F/S
> F=700 S=0.04 | la fuerza se reparte por igual
# presion_liquido | Presión dentro de un líquido
p:presion_liquido_Pa:+:Presión debida al líquido:Pa ; rho:densidad_kg_m3:+:Densidad del líquido:kg/m³:\\rho ; h:profundidad_m:+:Profundidad:m ; {g}
p = rho*g*h
> rho=1000 h=10 g=9.8 | sin contar la presión del aire
# prensa | Prensa hidráulica
F1:fuerza_1_N:+:Fuerza en el émbolo pequeño:N:F_1 ; S1:superficie_1_m2:+:Superficie del pequeño:m²:S_1 ; F2:fuerza_2_N:+:Fuerza en el émbolo grande:N:F_2 ; S2:superficie_2_m2:+:Superficie del grande:m²:S_2
F1/S1 = F2/S2
> F1=100 S1=0.001 S2=0.05 | los dos émbolos están a la misma altura
# empuje | Empuje de Arquímedes
E:empuje_N:+:Empuje:N ; rho:densidad_liquido_kg_m3:+:Densidad del líquido:kg/m³:\\rho ; V:volumen_sumergido_m3:+:Volumen sumergido:m³ ; P:peso_N:+:Peso en el aire:N ; Pa:peso_aparente_N:-:Peso dentro del líquido:N:P_a ; {g}
E = rho*g*V ; Pa = P - E
> rho=1000 V=0.002 P=50 g=9.8 |
# flotacion | Cuerpo que flota
rho:densidad_cuerpo_kg_m3:+:Densidad del cuerpo:kg/m³:\\rho_c ; rl:densidad_liquido_kg_m3:+:Densidad del líquido:kg/m³:\\rho_l ; x:fraccion_sumergida:1:Parte que queda sumergida: ; y:fraccion_fuera:1:Parte que asoma: ; V:volumen_m3:+:Volumen del cuerpo:m³ ; Vs:volumen_sumergido_m3:+:Volumen sumergido:m³:V_s
x = rho/rl ; y = 1 - x ; Vs = x*V
> rho=600 rl=1000 | cuerpo macizo y en reposo
# salida_agua | Agua que sale por un agujero (Torricelli)
v:velocidad_m_s:+:Velocidad de salida:m/s ; h:profundidad_m:+:Profundidad del agujero:m ; {g}
v = sqrt(2*g*h)
> h=5 g=9.8 | depósito ancho, agujero pequeño y sin rozamiento
# caudal | Caudal en una tubería
Q:caudal_m3_s:+:Caudal:m³/s ; S1:seccion_1_m2:+:Primera sección:m²:S_1 ; v1:velocidad_1_m_s:+:Velocidad en la primera:m/s:v_1 ; S2:seccion_2_m2:+:Segunda sección:m²:S_2 ; v2:velocidad_2_m_s:+:Velocidad en la segunda:m/s:v_2 ; D1:diametro_1_m:+:Primer diámetro:m:D_1 ; D2:diametro_2_m:+:Segundo diámetro:m:D_2 ; V:volumen_m3:+:Volumen que pasa:m³ ; t:tiempo_s:+:Tiempo:s
Q = S1*v1 ; Q = S2*v2 ; S1 = pi*D1**2/4 ; S2 = pi*D2**2/4 ; V = Q*t
> D1=0.04 v1=2 D2=0.02 | líquido que no se comprime y tubería llena
# calor | Calor para cambiar la temperatura
Q:calor_J:-:Calor:J ; m:masa_kg:+:Masa:kg ; ce:calor_especifico_J_kgK:+:Calor específico:J/(kg·K):c_e ; dT:delta_T:-:Aumento de temperatura:K:\\Delta T ; T1:temperatura_inicial_C:-:Temperatura inicial:°C:T_1 ; T2:temperatura_final_C:-:Temperatura final:°C:T_2 ; P:potencia_W:+:Potencia:W ; t:tiempo_s:+:Tiempo:s ; V:volumen_m3:+:Volumen:m³ ; rho:densidad_kg_m3:+:Densidad:kg/m³:\\rho
Q = m*ce*dT ; dT = T2 - T1 ; Q = P*t ; m = rho*V
> m=2 ce=4180 T1=20 T2=80 | sin cambio de estado y sin pérdidas
# mezcla | Mezcla de dos cuerpos a distinta temperatura
m1:masa_1_kg:+:Masa del primero:kg:m_1 ; c1:calor_especifico_1_J_kgK:+:Calor específico del primero:J/(kg·K):c_1 ; T1:temperatura_1_C:-:Temperatura del primero:°C:T_1 ; m2:masa_2_kg:+:Masa del segundo:kg:m_2 ; c2:calor_especifico_2_J_kgK:+:Calor específico del segundo:J/(kg·K):c_2 ; T2:temperatura_2_C:-:Temperatura del segundo:°C:T_2 ; Tf:temperatura_equilibrio_C:-:Temperatura de equilibrio:°C:T_f ; V1:volumen_1_m3:+:Volumen del primero:m³:V_1 ; rho1:densidad_1_kg_m3:+:Densidad del primero:kg/m³:\\rho_1 ; V2:volumen_2_m3:+:Volumen del segundo:m³:V_2 ; rho2:densidad_2_kg_m3:+:Densidad del segundo:kg/m³:\\rho_2
m1*c1*(Tf - T1) = m2*c2*(T2 - Tf) ; m1 = rho1*V1 ; m2 = rho2*V2
> m1=2 c1=4180 T1=80 m2=3 c2=4180 T2=20 | no se pierde calor y ninguno cambia de estado
# cambio_estado | Calor para fundir o evaporar
Q:calor_J:+:Calor:J ; m:masa_kg:+:Masa:kg ; L:calor_latente_J_kg:+:Calor latente:J/kg
Q = m*L
> m=0.5 L=334000 | la temperatura no cambia mientras dura el cambio de estado
# dilatacion | Dilatación de una barra
L0:longitud_inicial_m:+:Longitud inicial:m:L_0 ; dL:alargamiento_m:-:Alargamiento:m:\\Delta L ; L:longitud_final_m:+:Longitud final:m ; al:coeficiente_dilatacion_1_K:+:Coeficiente de dilatación:1/K:\\alpha ; dT:delta_T:-:Aumento de temperatura:K:\\Delta T ; T1:temperatura_inicial_C:-:Temperatura inicial:°C:T_1 ; T2:temperatura_final_C:-:Temperatura final:°C:T_2
dL = al*L0*dT ; L = L0 + dL ; dT = T2 - T1
> L0=10 al=1.2e-5 dT=40 |
# gas | Gas ideal
p:presion_Pa:+:Presión:Pa ; V:volumen_m3:+:Volumen:m³ ; n:moles_mol:+:Cantidad de gas:mol ; T:temperatura_K:+:Temperatura:K ; m:masa_kg:+:Masa:kg ; M:masa_molar_kg_mol:+:Masa molar:kg/mol ; N:moleculas:+:Número de moléculas:
p*V = n*Rg*T ; m = n*M ; N = n*NA
> p=202650 V=0.01 T=300 | gas ideal
# gas_dos_estados | Gas que cambia de estado sin perder masa
p1:presion_1_Pa:+:Presión inicial:Pa:p_1 ; V1:volumen_1_m3:+:Volumen inicial:m³:V_1 ; T1:temperatura_1_K:+:Temperatura inicial:K:T_1 ; p2:presion_2_Pa:+:Presión final:Pa:p_2 ; V2:volumen_2_m3:+:Volumen final:m³:V_2 ; T2:temperatura_2_K:+:Temperatura final:K:T_2
p1*V1/T1 = p2*V2/T2
> p1=101325 V1=0.002 T1=300 p2=202650 T2=400 | gas ideal y la misma cantidad de gas
# gas_misma_temperatura | Gas que cambia a la misma temperatura
p1:presion_1_Pa:+:Presión inicial:Pa:p_1 ; V1:volumen_1_m3:+:Volumen inicial:m³:V_1 ; p2:presion_2_Pa:+:Presión final:Pa:p_2 ; V2:volumen_2_m3:+:Volumen final:m³:V_2
p1*V1 = p2*V2
> p1=101325 V1=0.005 V2=0.002 | gas ideal, la misma cantidad de gas y la misma temperatura (ley de Boyle)
# gas_misma_presion | Gas que cambia a la misma presión
V1:volumen_1_m3:+:Volumen inicial:m³:V_1 ; T1:temperatura_1_K:+:Temperatura inicial:K:T_1 ; V2:volumen_2_m3:+:Volumen final:m³:V_2 ; T2:temperatura_2_K:+:Temperatura final:K:T_2
V1/T1 = V2/T2
> V1=0.002 T1=300 T2=450 | gas ideal, la misma cantidad de gas y la misma presión (ley de Charles)
# gas_mismo_volumen | Gas que cambia en el mismo volumen
p1:presion_1_Pa:+:Presión inicial:Pa:p_1 ; T1:temperatura_1_K:+:Temperatura inicial:K:T_1 ; p2:presion_2_Pa:+:Presión final:Pa:p_2 ; T2:temperatura_2_K:+:Temperatura final:K:T_2
p1/T1 = p2/T2
> p1=200000 T1=293.15 T2=323.15 | gas ideal, la misma cantidad de gas y el mismo volumen (ley de Gay-Lussac)
# carnot | Máquina térmica de Carnot
Tc:temperatura_caliente_K:+:Temperatura del foco caliente:K:T_c ; Tf:temperatura_fria_K:+:Temperatura del foco frío:K:T_f ; eta:rendimiento:1:Rendimiento máximo::\\eta ; Qc:calor_absorbido_J:+:Calor que toma:J:Q_c ; W:trabajo_J:+:Trabajo que da:J ; Qf:calor_cedido_J:+:Calor que cede:J:Q_f
eta = 1 - Tf/Tc ; W = eta*Qc ; Qf = Qc - W
> Tc=500 Tf=300 | máquina reversible
"""


def _letra(texto: str) -> Letra:
    letra, clave, signo, nombre, unidad, *latex = (x.strip() for x in texto.split(":"))
    base = latex[0] if latex else letra if len(letra) == 1 else f"{letra[0]}_{{{letra[1:]}}}"
    return Letra(letra, clave, signo, nombre, unidad, base)


@lru_cache(maxsize=1)
def temas() -> dict[str, Tema]:
    out = {}
    for trozo in (_LISTA.strip() + "\n" + SITUACIONES.strip() + "\n" + EXAMEN.strip() + "\n" + ENERGIA.strip() + "\n" + GIRO_Y_EQUILIBRIO.strip() + "\n" + PERSECUCIONES_Y_EMPUJES.strip() + "\n" + CASA_Y_VIAJES.strip() + "\n" + CALOR_LUZ_Y_TIRONES.strip()).replace("{g}", _G).strip().split("\n# "):
        cabeza, letras, formulas, ejemplo = trozo.removeprefix("# ").strip().split("\n")
        ident, titulo = (x.strip() for x in cabeza.split("|"))
        datos, _, supone = ejemplo.removeprefix(">").partition("|")
        valores = {k: float(v) for k, v in (par.split("=") for par in datos.split())}
        lista = tuple(_letra(x) for x in letras.split(" ; "))
        por_letra = {v.letra: v.clave for v in lista}
        out[ident] = Tema(ident, titulo, lista, tuple(f.strip() for f in formulas.split(" ; ")), {por_letra[k]: v for k, v in valores.items()}, supone.strip())
    return _sin_repetir(out)


def _sin_repetir(todos: dict[str, Tema]) -> dict[str, Tema]:
    """Una clave tiene un solo nombre: si dos temas la usan para cosas distintas, la menos corriente lleva el tema en la clave."""
    usos = Counter((v.clave, v.nombre, v.latex) for t in todos.values() for v in t.letras)
    gana: dict[str, tuple[str, str]] = {}
    for (clave, nombre, latex), _n in usos.most_common():
        gana.setdefault(clave, (nombre, latex))

    def propia(ident: str, v: Letra) -> Letra:
        if gana[v.clave] == (v.nombre, v.latex):
            return v
        base = "_".join(partir_clave(v.clave)[0])
        return replace(v, clave=f"{base}_en_{ident}{v.clave.removeprefix(base)}")
    out = {}
    for ident, t in todos.items():
        letras = tuple(propia(ident, v) for v in t.letras)
        nueva = {a.clave: b.clave for a, b in zip(t.letras, letras)}
        out[ident] = replace(t, letras=letras, ejemplo={nueva[k]: x for k, x in t.ejemplo.items()})
    return out


_LATIN = {"\\delta": "δ", "\\alpha": "α", "\\beta": "β", "\\gamma": "γ", "\\eta": "η", "\\lambda": "λ", "\\mu": "μ", "\\omega": "ω", "\\rho": "ρ", "\\tau": "τ", "\\varepsilon": "ε", "\\Delta": "Δ", "\\Phi": "Φ"}


def signo(v: Letra) -> str:
    """La letra para leer: «v_0» es «v₀», «\\Delta T» es «ΔT»."""
    t = v.latex
    for a, b in _LATIN.items():
        t = t.replace(a + " ", b).replace(a, b)
    t = t.replace("{", "").replace("}", "").replace("_1/2", "½")
    base, _, sub = t.partition("_")
    abajo = dict(zip("0123456789aenprstvm", "₀₁₂₃₄₅₆₇₈₉ₐₑₙₚᵣₛₜᵥₘ"))
    return base + ((abajo[sub] if sub in abajo else sub) if len(sub) < 2 else f" {sub}")


__all__ = ["CONSTANTES", "ESCALA", "TIEMPOS", "Letra", "Tema", "signo", "temas"]
