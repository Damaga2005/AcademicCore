# SPDX-License-Identifier: MIT
"""Los nombres que ``physics_terms`` arma con las piezas de un identificador, dichos bien.

«aceleracion_modulo» da «Aceleración módulo»; aquí es «Módulo de la aceleración». Primero manda la lista de nombres enteros y, si no
está, las reglas: concordancia, «módulo», «porcentaje» y los sitios («en el centro»).
"""

from __future__ import annotations

import re

#: «lo que sale | cómo se dice».
_WHOLE = """
Variación de tiempo|Diferencia de tiempos
Altura canal|Altura del canal
Altura descenso|Altura que baja
Ancho electrodos|Anchura de los electrodos
Longitud electrodos|Separación entre los electrodos
Tensión pico|Tensión de pico
Campo eléctrico pk|Campo eléctrico de pico
Corriente solenoide|Corriente del solenoide
Densidad líneas|Líneas por milímetro
Número líneas iluminadas|Número de líneas iluminadas
Número densidad|Partículas por metro cúbico
Energía barrera|Altura de la barrera
Energía del proyectil total|Energía total del proyectil
Entropía formación|Entropía de formación
Focal objetivo|Focal del objetivo
Focal ocular|Focal del ocular
Frecuencia excitación|Frecuencia de excitación
Grosor fino|Grosor de la lámina fina
Grosor grueso|Grosor de la lámina gruesa
Grosor muro|Grosor del muro
Historia de campo|Campo aplicado, paso a paso
Pesos histerones|Peso de cada histerón
Longitud pendulo|Longitud del péndulo
Masa fuente|Masa que atrae
Masa padre|Masa de la partícula que se desintegra
Momento padre|Momento de la partícula que se desintegra
Masa partícula|Masa de la partícula
Masa productos|Masa del producto
Masas productos|Masas de los productos
Masa total productos|Masa total de los productos
Media separación|Mitad de la separación
Muestras potencial|Puntos (x, U)
Muestra potencial|Punto (x, U)
Paso constante cónica|Paso de la constante cónica
Paso descentrado|Paso del descentrado
Posición de Fermi desde banda|Nivel de Fermi, desde la banda
Posición x sección|Posición x de la sección
Posición y objeto|Posición y del objeto
Posición z interfaz|Posición z de la interfaz
Posición z sensor|Posición z del sensor
Posiciones sensores|Posiciones de los sensores
Potencia sobre|Potencia de la onda entre η
Profundidad centroide|Profundidad del centro de la figura
Resistencia generador|Resistencia del generador
Sección rama|Sección de la rama
Semi ancho|Mitad de la anchura
Sigmas constante cónica|Incertidumbre de cada constante cónica
Sigmas de radio|Incertidumbre de cada radio
Sigmas descentrado|Incertidumbre de cada descentrado
Sistema al origen|Coordenadas de partida
Sistema destino|Coordenadas a las que se pasa
Tan|Tangente de pérdidas
Temperatura borde abajo|Temperatura del borde de abajo
Temperatura borde arriba|Temperatura del borde de arriba
Temperatura borde derecha|Temperatura del borde derecho
Temperatura borde izquierda|Temperatura del borde izquierdo
Temperatura derecha|Temperatura en el extremo derecho
Temperatura izquierda|Temperatura en el extremo izquierdo
Temperatura caliente entrante|Temperatura a la que entra el caliente
Temperatura frío entrante|Temperatura a la que entra el frío
Temperatura fluido|Temperatura del fluido
Tiempo rep|Tiempo entre pulsos
Umbral resist|Dosis umbral de la resina
Variación de tensión acelerador|Tensión del acelerador
Velocidad angular spin|Velocidad angular de giro propio
Volumen total denso|Volumen del líquido denso
Volumen total ligero|Volumen del líquido ligero
Índice azul|Índice para el azul
Índice rojo|Índice para el rojo
Ángulo 1 CM|Ángulo 1 desde el centro de masas
Ángulo 2 CM|Ángulo 2 desde el centro de masas
Ángulo vertice prisma|Ángulo del vértice del prisma
Ángulos polarizadores|Ángulo de cada polarizador
Distancia CM|Distancia al centro de masas
Distancia antenas|Distancia entre las antenas
Distancia tubo|Longitud del tubo
Fuente se acerca|¿La fuente se acerca?
Observador se acerca|¿El observador se acerca?
Cilindro vertical|¿El cilindro está vertical?
Aphi|A en φ
As|A en s
Momentos CM|Momentos desde el centro de masas
Aceleración máxima absoluto|Aceleración máxima, en valor absoluto
Fuerza máxima absoluto|Fuerza máxima, en valor absoluto
Aceleración arrastre|Aceleración de arrastre
Velocidad arrastre|Velocidad de arrastre
Aceleración marea axial|Aceleración de marea, a lo largo del eje
Aceleración marea transversal|Aceleración de marea, de través
Potencial marea|Potencial de marea
Aceleración instantáneas|Aceleración instantánea
Velocidad instantáneas|Velocidad instantánea
Altura columna ligera|Altura de la columna ligera
Altura marginal primera de superficie|Altura marginal en la primera superficie
Altura radial marginal primera de superficie|Altura radial marginal en la primera superficie
Altura marginal final|Altura marginal al final
Altura punto dulce sin fricción|Altura del punto dulce, sin fricción
Amplitud fasor|Amplitud del fasor
Fasor imag|Parte imaginaria del fasor
Fasor real|Parte real del fasor
Amplitud pequeñas oscilaciones|Amplitud de las pequeñas oscilaciones
Frecuencia angular pequeñas oscilaciones|Frecuencia angular de las pequeñas oscilaciones
Ancho angular central|Anchura angular del máximo central
Ancho de banda monomodo|Ancho de banda con un solo modo
Margen monomodo|Margen con un solo modo
Aproximado de onda plana válida|¿Vale la aproximación de onda plana?
Aumento de la imagen en infinito|Aumento con la imagen en el infinito
Aumento objetivo|Aumento del objetivo
Aumento ocular|Aumento del ocular
Autoinducción per|Autoinducción por metro
Banda dominante|Nivel de la banda dominante
Bc combustion de Q|Combustión (b→c): calor
Bc combustion de W|Combustión (b→c): trabajo
Bc combustion: ΔU|Combustión (b→c): ΔU
Ab compresión de Q|Compresión (a→b): calor
Ab compresión de W|Compresión (a→b): trabajo
Ab compresión: ΔU|Compresión (a→b): ΔU
Cd expansión de Q|Expansión (c→d): calor
Cd expansión de W|Expansión (c→d): trabajo
Cd expansión: ΔU|Expansión (c→d): ΔU
Da escape de Q|Escape (d→a): calor
Da escape de W|Escape (d→a): trabajo
Da escape: ΔU|Escape (d→a): ΔU
B Gauss|Campo magnético en gauss
CD mínima|Anchura mínima que se puede imprimir
COP bomba de calor|Rendimiento (COP) como bomba de calor
COP refrigerador|Rendimiento (COP) como refrigerador
Biot|Número de Biot
Fourier|Número de Fourier
Grashof|Número de Grashof
Nusselt|Número de Nusselt
Peclet|Número de Péclet
Prandtl|Número de Prandtl
Reynolds|Número de Reynolds
Número Abbe|Número de Abbe
Caigudes de tensión|Caídas de tensión
Campo B centro|Campo B en el centro
Campo B eje|Campo B en el eje
Campo B hilo|Campo B del hilo
Campo B superficie|Campo B en la superficie
Campo B límite circular|Campo B de un círculo (límite)
Campo círculo límite|Campo de un círculo (límite)
Campo magnético límite círculo|Campo magnético de un círculo (límite)
Campo magnético poligon|Campo magnético del polígono
Campo magnético per de lado|Campo magnético de cada lado
Campo Coulomb exacto|Campo exacto, por la ley de Coulomb
Campo E interior medio|Campo E medio en el interior
Campo E selector de velocidades|Campo E del selector de velocidades
Campo E vector|Vector campo E
Campo H pared horizontal longitudinal|Campo H en la pared horizontal, a lo largo
Campo H pared vertical|Campo H en la pared vertical
Campo a radio menos 1 decada|Campo a una distancia diez veces menor
Campo a radio menos 2 decadas|Campo a una distancia cien veces menor
Potencial a radio menos 1 decada|Potencial a una distancia diez veces menor
Factor de escala de campo decada|Lo que crece el campo al acercarse diez veces
Factor de escala potencial decada|Lo que crece el potencial al acercarse diez veces
Campo eléctrico aproximado lejano|Campo eléctrico aproximado, de lejos
Potencial aproximado lejano|Potencial aproximado, de lejos
Campo eléctrico componente|Componente del campo eléctrico
Campo eléctrico inducido|Campo eléctrico inducido a esa distancia
Campo eléctrico máxima de la amplitud|Amplitud máxima del campo eléctrico
Campo eléctrico referencia pico|Campo eléctrico de pico de referencia
Campo eléctrico traslación pico|Campo eléctrico de pico por traslación
Campo eléctrico superficie|Campo eléctrico en la superficie
Campo exterior límite|Campo justo fuera de la superficie
Campo superficial|Campo en la superficie
Campo una vareta mediatriu|Campo de una varilla en su mediatriz
Campo instantánea|Campo en ese instante
Norma instantánea|Módulo del campo en ese instante
Campos|Campo eléctrico de cada capa
Capacidad mitad|Capacidad con el depósito a medias
Capacidad penetración|Capacidad con el dieléctrico a medio meter
Capacidad vacío|Capacidad en el vacío
Carga encerrada caja|Carga encerrada en la caja
Carga nuevo de la tierra|Carga tras cambiar la toma de tierra
Energía nuevo de la tierra|Energía tras cambiar la toma de tierra
Cargas individuales|Carga de cada condensador
Tensiones individuales|Tensión de cada condensador
Potencias|Potencia de cada resistencia
Polarizaciones|Polarización de cada capa
Resistencias de capas|Resistencia de cada capa
Corrientes ramas|Corriente de cada rama
Caudal masico|Caudal en masa
Caída potencial|Caída de potencial
Centro de presión desde superficie|Centro de presión, desde la superficie
Circulación Stokes cuadrado|Circulación por el cuadrado (Stokes)
Flujo rotacional cuadrado|Flujo del rotacional por el cuadrado
Flujo rotacional Stokes|Flujo del rotacional (Stokes)
Clasificación medio|Qué tipo de medio es
Tipo geometría|Geometría
Tipo de interacción de atracción|¿Se atraen?
Tipo reacción|Tipo de reacción
Tipo recubrimiento|Tipo de recubrimiento
Tipo alineamiento|Tipo de alineamiento
Tipo armónicos|Armónicos que suenan
Tipo de la órbita|Tipo de órbita
Tipo de la interfaz|Qué hay al otro lado
Tipo del sistema|Tipo de sistema
Cociente con circular|Cociente con la espira circular
Coeficiente 2M sobre 3L|Coeficiente 2M/(3L)
Coeficiente Lmas|Coeficiente del operador L₊
Coeficiente Lmenos|Coeficiente del operador L₋
Coeficiente bajar|Coeficiente al bajar
Coeficiente subir|Coeficiente al subir
m tras bajar|m después de bajar
m tras subir|m después de subir
Coeficiente de amortiguamiento crítico bcrit|Amortiguamiento crítico
Conmutador a ada|Conmutador [a, a†]
Conserva momento angular|¿Se conserva el momento angular?
Constant Von Klitzing convencional|Constante de Von Klitzing (valor convencional)
Constante de tiempo frenado|Constante de tiempo del frenado
Convergencia monotona al círculo|¿Se acerca siempre al círculo?
Convergencia porcentaje|Respecto al campo del círculo
Corriente a P máxima|Corriente de máxima potencia
Tensión de carga a P máxima|Tensión en la carga con la máxima potencia
Rendimiento a P máxima porcentaje|Rendimiento con la máxima potencia
Corriente cerrado|Corriente encerrada
Trabajo cerrado total|Trabajo en el camino cerrado
Corriente instantanea|Corriente en ese instante
Corriente vaina|Corriente de la vaina
Corriente valle|Corriente de valle
Coseno ángulo de despegue|Coseno del ángulo de despegue
Seno ángulo de despegue|Seno del ángulo de despegue
Criterio Tresca|Tensión de Tresca
Tensión von Mises|Tensión de Von Mises
Cruce enfrente: tiempo|Cruzar justo enfrente: tiempo
Cruce enfrente: velocidad avance|Cruzar justo enfrente: velocidad de avance
Cruce enfrente: ángulo aguas arriba|Cruzar justo enfrente: ángulo aguas arriba
Menor tiempo: desviación aguas abajo|Cruzar en el menor tiempo: lo que arrastra el río
Menor tiempo: tiempo|Cruzar en el menor tiempo: tiempo
Menor tiempo: velocidad de la tierra|Cruzar en el menor tiempo: velocidad respecto a tierra
Cumple condiciones|¿Cumple las condiciones?
Cumple tolerancia|¿Está dentro de la tolerancia?
Código del vidrio|Código del vidrio
D|Coeficiente de difusión
DOF total|Profundidad de foco total
DPhi dt|Lo que cambia el flujo por segundo
Defecto de masa reacción|Defecto de masa de la reacción
Degeneración enumerada|Degeneración, contando los estados
Degeneración total enumerada|Degeneración total, contando los estados
Degeneración l fijo enumerada|Degeneración con l fijo, contando los estados
Degeneración j máximo|Degeneración con el j máximo
Densidad altura|Densidad a esa altura
Densidad nivel mar|Densidad al nivel del mar
Densidad de energía u em|Densidad de energía del campo
Densidad de potencia semiespacio|Potencia por m² hacia cada lado
Densidad de potencia total|Potencia por m² en total
Densidad eléctrica|Densidad de energía eléctrica
Densidad magnética|Densidad de energía magnética
Densidad superficial|Densidad superficial de carga
Densidad superficial máxima|Densidad superficial de carga máxima
Destrucción exergía|Exergía destruida
Destrucción por balance|Exergía destruida, por balance
Diferencia caminos|Diferencia entre los dos caminos
Diferencia potencial|Diferencia de potencial
Diferencia por nucleón|Diferencia por nucleón
Diferencia de tensión|Diferencia entre las tensiones de abajo y de arriba
Dimensión suma comprobada|Dimensión de la suma, comprobada
Distancia apoapsis|Distancia en el punto más lejano
Distancia periapsis|Distancia en el punto más cercano
Velocidad apoapsis|Velocidad en el punto más lejano
Velocidad periapsis|Velocidad en el punto más cercano
Distancia ejes|Distancia entre los ejes
Distancia medio|Distancia media
Distancia parada total|Distancia total hasta parar
Distancia primer máximo|Distancia al primer máximo
Distancia del centro de masas a centro|Distancia del centro de masas al primer centro
Distorsión cortante|Deformación de corte
Distorsión máxima|Deformación de corte máxima
Divergencia E extremo|Divergencia de E en el extremo
Divergencia E origen|Divergencia de E en el origen
Divergencia descripción|Divergencia
Rotacional descripción|Rotacional
Rotacional z descripción|Componente z del rotacional
Potencial escalar descripción|Potencial escalar
Descripción acotado|Resultado con su incertidumbre
Valor acotado media|Media con su incertidumbre
Valor acotado de dispersión|Dispersión con su incertidumbre
Dt|Paso de tiempo
E máxima|Campo eléctrico máximo
E₀ mV|Amplitud del campo eléctrico
Empuje Arquímedes|Empuje de Arquímedes
Energía CM producto|Energía del producto desde el centro de masas
Fracción de energía CM producto|Parte de la energía que se lleva el producto
Energía cinética del centro de masas orbital|Energía cinética orbital del centro de masas
Momento cinético del centro de masas orbital|Momento cinético orbital del centro de masas
Momento cinético ′ respecto al centro de masas|Momento cinético propio, respecto al centro de masas
Energía del producto 1 CM|Energía del producto 1 desde el centro de masas
Energía del producto 2 CM|Energía del producto 2 desde el centro de masas
Energía disponible CM|Energía disponible desde el centro de masas
Energía cinética CM|Energía cinética desde el centro de masas
Energía deformación|Energía de deformación
Energía desde fondo|Energía desde el fondo del pozo
Energía disipada final resistencia|Energía que disipa al final la resistencia
Energía eficaz respecto ei|Nivel de Fermi respecto al intrínseco
Energía em incidente|Energía de la onda incidente
Energía esperada de tiempo|Energía media en ese instante
Energía formación|Energía de formación
Energía magnética gap per|Energía magnética por metro, en el hueco
Energía magnética interna per|Energía magnética por metro, dentro del conductor
Energía magnética total per|Energía magnética por metro, total
Energía mitad de la amplitud|Energía cinética a media amplitud
Energía potencial mitad de la amplitud|Energía potencial a media amplitud
Energía punto cero|Energía de punto cero
Energía reposo|Energía en reposo
Energía restant|Energía que queda
Energía retroceso del electrón|Energía de retroceso del electrón
Energía umbral cinética|Energía cinética umbral
Energía umbral total|Energía total umbral
Energía nivel|Energía del nivel
Enlace por nucleón archivo|Energía de enlace por nucleón del catálogo
Entropía stirling|Entropía por la fórmula de Stirling
Error con doble de resolución|Error con el doble de resolución
Error estándar intercepto|Error estándar de la ordenada en el origen
Error estándar media|Error estándar de la media
Error estándar pendiente|Error estándar de la pendiente
Intercepto|Ordenada en el origen
Error perfil estacionario|Error del perfil estacionario
Error relativo aproximado|Error relativo de la aproximación
Error relativo fórmula clásica|Error relativo de la fórmula clásica
Es conservativa|¿Es conservativa?
Es conservativo|¿Es conservativo?
Es fuerza central|¿Es una fuerza central?
Es nulo|¿Es nulo?
Es par|¿Es par?
Es punto de equilibrio|¿Es un punto de equilibrio?
Es punto dulce|¿Es el punto dulce?
Es reflexión total|¿Hay reflexión total?
Es solenoidal|¿Es solenoidal?
En movimiento|¿Se mueve?
Espaciado al anterior|Separación con el nivel anterior
Espaciado d hkl|Distancia entre los planos (hkl)
Estimado|Valor estimado
Etapa (1)|Etapa 1
Etapa (2)|Etapa 2
Ex sobre Ka R|Cociente Ex/(k·a/R)
Ey sobre Ka R|Cociente Ey/(k·a/R)
Factor E₀ vs|Cociente E₀/B₀
Factor Fr sobre|Cociente rozamiento/fuerza
Fracción de rozamiento Fr sobre|Cociente rozamiento/fuerza
Factor extremos vs centro|Cociente campo en los extremos/en el centro
Factor increment|Factor en que crece la capacidad
Factor orientación|Factor de orientación
Factor área|Factor del área
Factor área mantener|Factor del área para mantener la energía
Fase phix|Fase en x
Fase phiy|Fase en y
Fase phiz|Fase en z
Fc modo analizado|Frecuencia de corte del modo
Flecha extremo|Flecha en el extremo
Fluencia tx|Fluencia transmitida
Flujo de superficie cubo|Flujo por la superficie del cubo
Flujo total cubo|Flujo total por el cubo
Flujo teorema Gauss verificado|¿Cuadra con el teorema de Gauss?
Stokes verificado|¿Cuadra con el teorema de Stokes?
Flujo total Gauss|Flujo total, por Gauss
Flujo por unidad área|Flujo por metro cuadrado
Flujo por volumen de Poisson|Flujo por el volumen (Poisson)
Fluxo elemental|Cuanto de flujo
n quants|Número de cuantos
Focal azul|Focal para el azul
Focal roja|Focal para el rojo
Foco paraxial desde vertice|Foco paraxial, desde el vértice
Fracción alineats porcentaje|Momentos alineados
Fracción de combustible|Parte llena del depósito
Fracción de máximo|Parte del máximo
Fracción densidad|Cociente de densidades
Fracción varianza dominante|Parte de la varianza que pone la dominante
Fracción de la velocidad remanente|Parte de la velocidad que le queda
Frecuencia batido|Frecuencia del batido
Periodo batido|Periodo del batido
Frecuencia ciclotron|Frecuencia de ciclotrón
Periodo ciclotron|Periodo de ciclotrón
Velocidad angular ciclotron|Velocidad angular de ciclotrón
Frecuencia en λ máxima|Frecuencia en el λ del máximo
Frecuencia foton|Frecuencia del fotón
Frecuencia precesión|Frecuencia de precesión
Frecuencia precesión del cuerpo|Frecuencia de precesión en el cuerpo
Periodo precesión|Periodo de precesión
Periodo oscilaciones|Periodo de las oscilaciones
Periodo orbital mínima|Periodo orbital mínimo
Frecuencia rep|Frecuencia de repetición
Frecuencia rep máxima|Frecuencia de repetición máxima
f rep máxima|Frecuencia de repetición máxima
Frecuencia transición|Frecuencia de la transición
Longitud de onda transición|Longitud de onda de la transición
Longitud de onda fotón transición|Longitud de onda del fotón de la transición
Frontera fraunhofer|Distancia a la que empieza el campo lejano
Fuerza de lado lejana|Fuerza en el lado lejano
Fuerza de lado proper|Fuerza en el lado cercano
Fuerza numérica Simpson|Fuerza integrada por Simpson
Fuerza repulsio|Fuerza de repulsión
Fuerza vector|Vector fuerza
Fuerza por longitud|Fuerza por metro
dF dl|Fuerza por metro
dI dt|Lo que cambia la corriente por segundo
dE dt V|Lo que cambia el campo por segundo
Ganancia celeridad|Velocidad que gana
Hay de emisión|¿Se emiten electrones?
Imagen derecha|¿La imagen sale derecha?
Imagen real|¿La imagen es real?
Impedancia vacío η₀|Impedancia del vacío η₀
Incertidumbre momento|Incertidumbre del momento
Producto incertidumbre|Producto de las incertidumbres
Inductancia mutua orientada|Inductancia mutua con ese giro
Integral Clausius|Integral de Clausius
Interpolado|¿Está interpolado?
Ixx|Momento de inercia Ixx
Iyy|Momento de inercia Iyy
Izz|Momento de inercia Izz
K f amplitud x|Corriente superficial en x (amplitud)
K f amplitud y|Corriente superficial en y (amplitud)
Km permeabilidad relativa|Permeabilidad relativa
L per metro|Autoinducción por metro
L per metro uH|Autoinducción por metro
L|Autoinducción
M|Inductancia mutua
Logaritmo razón microestados|Logaritmo del cociente de microestados
Longitud de onda corte|Longitud de onda de corte
Longitud de onda medio|Longitud de onda en el medio
Número de onda medio|Número de onda en el medio
Longitud hodógrafa|Longitud de la hodógrafa
Longitud oscilador|Longitud del oscilador
Longitud distancia horizontal|Distancia horizontal
Lz valor propio|Valor propio de Lz
L₂ valor propio|Valor propio de L²
Límite búsqueda degeneración|Hasta dónde se han contado estados
Magnetización relativa M sobre|Magnetización respecto a la de saturación
Magnetización saturacio|Magnetización de saturación
Margen dosis|Margen de dosis
Masa dos|Masa del segundo cuerpo
Masa dos relativa me|Masa del segundo, en masas del electrón
Masa satélite|Masa del satélite
Modos aproximado|Número aproximado de modos
Modos aproximado total|Número aproximado de modos en total
Modos enteros máxima|Número entero de modos
Momento CM magnitud|Momento lineal desde el centro de masas
Momento CM producto|Momento lineal del producto desde el centro de masas
Momento de inercia CM|Momento de inercia en el centro de masas
Momento de inercia al origen|Momento de inercia respecto al origen
Momento de inercia anillo|Momento de inercia del anillo
Momento de inercia radios total|Momento de inercia de todos los radios
Momento en umbral|Momento lineal en el umbral
Momento x total en el laboratorio|Momento lineal total en x, en el laboratorio
Módulo E total|Módulo del campo total
Módulo F total|Módulo de la fuerza total
Módulo L kg|Módulo del momento cinético
Módulo tangente postfluencia|Módulo tangente tras la fluencia
N neutrones|Número de neutrones
Z protones|Número de protones
NTU|Número de unidades de transferencia (NTU)
Nc|Densidad efectiva de estados de conducción
Nc reconstruido|Densidad efectiva de estados de conducción, recalculada
Nv|Densidad efectiva de estados de valencia
Ni|Concentración intrínseca
Ni práctica|Concentración intrínseca que se usa en clase
Xn|Zona vacía en el lado n
Xp|Zona vacía en el lado p
V de la unión|Tensión de la unión
Tensión incorporada V de la unión|Barrera de la unión
Nd calculado|Índice nd calculado
Nd fuente|Índice nd del catálogo
Diferencia nd|Diferencia entre los dos nd
Vd calculado|Número de Abbe calculado
Vd fuente|Número de Abbe del catálogo
Vd|Velocidad de deriva
Velocidad de deriva vd|Velocidad de deriva
Velocidad de despegue vc|Velocidad al despegar
Velocidad orbital v orbital|Velocidad orbital
Nivel coherente cota|Nivel si fueran coherentes (tope)
Norma|Módulo
Norma vector|Módulo del vector
Nucleos desintegrados|Núcleos desintegrados
Nucleos iniciales|Núcleos iniciales
Nucleos remanentes|Núcleos que quedan
Nucleos restantes|Núcleos que quedan
Número comparaciones|Número de comparaciones
Número conmutaciones|Número de conmutaciones
Número datos|Número de datos
Número de la superficies|Número de superficies
Número finales|Partículas al final
Número iniciales|Partículas al principio
Número histerones|Número de histerones
Número interacciones pares|Número de parejas que interaccionan
Número parámetros|Número de parámetros
Número productos|Número de productos
Número valores|Número de valores
Número vueltas|Número de vueltas
Número de onda interior|Número de onda dentro del pozo
κ exterior 1|Decaimiento fuera del pozo
Orden difracción visible|Orden de difracción que se ve
P del centro de masas|Momento lineal del centro de masas
P saliente (1)|Potencia que sale por el eje 1
P saliente (2)|Potencia que sale por el eje 2
p inicial|Momento lineal inicial
p final|Momento lineal final
p total|Momento lineal total
Partícula confinada|¿Está atrapada?
Pas helix|Paso de la hélice
Pelicular profundidad|Profundidad pelicular
Profundidad aproximado conductor|Profundidad si fuera buen conductor
Periodo semidesintegracion T half|Periodo de semidesintegración
Población superior entera|Átomos en el nivel de arriba
Población total|Población total
Porcentaje superar de la barrera|Probabilidad de pasar la barrera
Probabilidad superar de la barrera|Probabilidad de pasar la barrera
Posición CM|Posición del centro de masas
Posición destino|Posición en las otras coordenadas
Posición x equilibrio|Posición x de equilibrio
Posición x máxima de campo|Posición x donde el campo es máximo
Posición x retorno derecho|Punto de retorno de la derecha
Posición x retorno izquierdo|Punto de retorno de la izquierda
Potencia absorbida distancia|Potencia por m² absorbida hasta ahí
Potencia aleta|Potencia de la aleta
Potencia coeficiente indep|Potencia: término constante
Potencia coeficiente lineal|Potencia: lo que crece por segundo
Potencia densidad del sensor|Potencia por m² en el sensor
Potencia promedio del sensor|Potencia media en el sensor
Potencia total fuentes|Potencia total de las fuentes
Energía del pulso del sensor|Energía del pulso en el sensor
Poynting de superficie|Vector de Poynting en la superficie
Poynting pico|Vector de Poynting de pico
Presión manométrica al fondo|Presión manométrica en el fondo
Presión manométrica del plano de la interfaz|Presión manométrica en la interfaz
Probabilidad 1 tiempo|Probabilidad del estado 1 en ese instante
Probabilidad 2 tiempo|Probabilidad del estado 2 en ese instante
Probabilidad 3 tiempo|Probabilidad del estado 3 en ese instante
Probabilidad 4 tiempo|Probabilidad del estado 4 en ese instante
Amplitud 1 imaginaria de tiempo|Amplitud del estado 1, parte imaginaria
Amplitud 1 real de tiempo|Amplitud del estado 1, parte real
Amplitud 2 imaginaria de tiempo|Amplitud del estado 2, parte imaginaria
Amplitud 2 real de tiempo|Amplitud del estado 2, parte real
Amplitud 3 imaginaria de tiempo|Amplitud del estado 3, parte imaginaria
Amplitud 3 real de tiempo|Amplitud del estado 3, parte real
Amplitud 4 imaginaria de tiempo|Amplitud del estado 4, parte imaginaria
Amplitud 4 real de tiempo|Amplitud del estado 4, parte real
Probabilidad reacción|Probabilidad de que reaccione
Producto escalar pq|Producto escalar p·q
p paralelo|Parte de p a lo largo de q
p paralelo lelo|Parte de p a lo largo de q
q ortogonal|Parte de q perpendicular a p
Propaga del modo|¿Se propaga el modo?
Proposición Huygens cumplida|¿Se cumple el teorema de Huygens?
Punto cartesiano de x|Punto: x
Punto cartesiano de y|Punto: y
Punto cartesiano de z|Punto: z
Punto cilíndrico de s|Punto en cilíndricas: distancia al eje
Punto cilíndrico de z|Punto en cilíndricas: z
Punto cilíndrico: φ|Punto en cilíndricas: φ
Punto esférico de r|Punto en esféricas: distancia al origen
Punto esférico: ángulo|Punto en esféricas: ángulo θ
Punto esférico: φ|Punto en esféricas: φ
Vector cartesiano|Vector en cartesianas
Vector destino|Vector en las otras coordenadas
Q|Energía de la reacción
R equivalente|Resistencia equivalente
ROE ROE|ROE
Raonament aureo|¿Son iguales R₁ y R₂?
Radio cargas máxima|Distancia a la carga más lejana
Radio cuerpo|Radio del cuerpo
Radio esfera|Radio de la esfera
Rapidez módulo|Rapidez
Ratio correlacionado independiente|Cociente entre contar o no la correlación
Ratio de convergencia|Cociente de convergencia
Ratio de potencia absorbida|Parte de la potencia que se absorbe
Ratio de potencia reflejada|Parte de la potencia que se refleja
Ratio de potencia transmitida|Parte de la potencia que pasa
Ratio frecuencias|Cociente de frecuencias
Relación frecuencias|Cociente de frecuencias
Relación capacidades|Cociente de capacidades caloríficas
Razón adiabática sobre isoterma|Cociente adiabática/isoterma
Razón eficaz sobre probable|Cociente eficaz/más probable
Razón media sobre probable|Cociente media/más probable
Razón de campos E₂ sobre|Cociente de campos E₂/E₁
Razón de carga final inicial|Cociente carga final/inicial
Razón de energía final inicial|Cociente energía final/inicial
Razón poblaciones|Cociente de poblaciones
Región clásicamente permitida|¿Cabe ahí por la mecánica clásica?
Residuo B normal|Lo que falla el B normal
Residuo D normal|Lo que falla el D normal
Residuo E tangencial|Lo que falla el E tangencial
Residuo H tangencial|Lo que falla el H tangencial
Resistencia amperímetro total|Resistencia total del amperímetro
Resistencia voltimetre total|Resistencia total del voltímetro
Sensibilitat Ohm per|Sensibilidad
Resistencia conductor|Resistencia del conductor
Resistencia electrodos|Resistencia entre los electrodos
Resistencia per metro|Resistencia por metro
Resistencia tubo|Resistencia del tubo
Resistividad Ω|Resistividad
Retardo (2)|Retardo del elemento 2
Eje rápido (2)|Eje rápido del elemento 2
Retardo eco|Retardo del eco
Retardos sensors|Retardo en cada sensor
Sensor z 0: 50m|Retardo en el sensor de z = 0,5 m
Sensor z -0: 50m|Retardo en el sensor de z = −0,5 m
Ritmo de energía magnética dUm dt|Potencia que guarda el campo magnético
S I esférica|S₁, aberración esférica
S II coma|S₂, coma
S III astigmatismo|S₃, astigmatismo
S IV Petzval 1|S₄, suma de Petzval
S IV curvatura|S₄, curvatura de campo
S V distorsión|S₅, distorsión
Separación radios|Separación entre los radios
Superficie afectada|Superficie que se mueve
Superficie dominante|Superficie que más pesa
Suma A conservada|¿Se conserva el número másico?
Suma Z conservada|¿Se conserva la carga?
Suma balance potencias|Suma de los tres cocientes
Suma energías en el laboratorio|Suma de energías en el laboratorio
T vol máxima|Tiempo de vuelo máximo
Tiempo vol máxima|Tiempo de vuelo máximo
T₀|Anchura del pulso T₀
Tasa reacción por partícula|Reacciones por segundo y partícula
Temperatura caliente saliente|Temperatura a la que sale el caliente
Temperatura frío saliente|Temperatura a la que sale el frío
Temperatura centro|Temperatura en el centro
Temperatura centro doble de resolución|Temperatura en el centro, con el doble de puntos
Temperatura centro perfil lineal estacionario|Temperatura en el centro, ya estable
Temperatura extremo|Temperatura en el extremo
Tensión al fondo|Tensión en el fondo
Tensión en punto|Tensión en el punto
Tensión extremo dret|Tensión en el extremo derecho
Tensión extremo esquerre|Tensión en el extremo izquierdo
Tensión inductor|Tensión de la bobina
Tensión nodo superior|Tensión en el nodo de arriba
Tensión resistencia|Tensión de la resistencia
Tensión superficie|Tensión en la superficie
Tensión xprima yprima|Tensión cortante girada
Tensión ′|Tensión normal girada
Tiempo tránsito|Tiempo de tránsito
Tiempo tránsito de la muestra|Tiempo de tránsito por la muestra
t tránsito de la muestra|Tiempo de tránsito por la muestra
Tiempo tránsito ida|Tiempo de ida
Tiempo tránsito ida vuelta|Tiempo de ida y vuelta
Torque gravitatorio|Momento de la gravedad
Trabajo bomba|Trabajo de la bomba
Trabajo ensamblaje|Trabajo para juntar las cargas
Trabajo neto historia|Trabajo por m³ en todo el recorrido
Trabajo realizado por tensión|Trabajo de la tensión
Trazado intensidades etapas|Intensidad tras cada etapa
Término numerador|Término del numerador
Término h e vib|Término hₑ de la vibración
U efectivo en r|Potencial efectivo en r
Ubicación interior|¿Está dentro de la región?
Uno sobre r medio|Media de 1/r
Uno sobre r₂ medio|Media de 1/r²
r₂ medio|Media de r²
r cuadrado|r²
x₂ esperado|Media de x²
p₂ esperado kg₂ m₂ s₂|Media de p²
Variación de entropía universo|Variación de entropía del universo
Variación de posición x desplazamiento|Desplazamiento en x
Variación de posición y total|Desplazamiento total en y
Variación de tensión dieléctrico|Variación de tensión al poner el dieléctrico
Variación de velocidad fuerza externa|Lo que cambia la velocidad la fuerza externa
Variación de velocidad gas|Lo que cambia la velocidad el gas
Variación entalpía específica|Variación de entalpía específica
Vector de Poynting media|Vector de Poynting medio
Velocidad angular mínima|Velocidad angular mínima
Velocidad al fondo|Velocidad en el fondo
Velocidad mínima al fondo|Velocidad mínima en el fondo
Velocidad mínima cima|Velocidad mínima en la cima
Velocidad mínima intermedio|Velocidad mínima a media altura
Velocidad escape en el punto|Velocidad de escape en el punto
Velocidad fracción|Cociente v/c
Velocidad prop|Velocidad de propagación
Velocidad selector|Velocidad que deja pasar el selector
Velocidad xf|Velocidad final en x
Velocidad yf|Velocidad final en y
Velocidad CM|Velocidad del centro de masas
W borde θ₀|Aberración en el borde
Xi|Parámetro ξ
c val|Constante c
h saliente|Entalpía a la salida
k B T|Energía térmica kT
n espiras per metro|Espiras por metro
n pelicula óptimo|Índice ideal de la película
r final|Radio final
r inicial|Radio inicial
u Planck j|Densidad de energía de Planck
u E|Dirección de E
u H|Dirección de H
uₕ|Dirección de H
uₖ|Dirección de propagación
eᵣ|Vector unitario radial
eᵩ|Vector unitario angular
eₙ|Vector unitario normal
eₜ|Vector unitario tangente
n|Electrones por m³
p|Huecos por m³
x final exacto|Valor final exacto
x final numérico|Valor final calculado
Ángulo CM|Ángulo desde el centro de masas
Ángulo aceptación|Ángulo de aceptación
Ángulo divergencia|Ángulo de divergencia
Ángulo lanzamiento|Ángulo de lanzamiento
Ángulo mezcla|Ángulo de mezcla
Ángulo peralte|Ángulo de peralte
Ángulo primer mínimo|Ángulo del primer mínimo
Ángulo de la aceleración vector|Ángulo del vector aceleración
Índice efectivo|Índice efectivo
Índice estado|Número del estado
Δp Venturi|Diferencia de presión del Venturi
Δ V total|Diferencia de potencial total
Δ Φ|Variación del flujo
ΔS camino Tp|ΔS por el camino T-p
ΔS camino pV|ΔS por el camino p-V
ΔS macro|ΔS macroscópica
Δu ratio|Cociente de energías internas
Δy₁|Desviación entre las placas
Δy₂|Desviación hasta la pantalla
Δy total|Desviación total
α atenuación|Constante de atenuación α
α₂ evanescente|Atenuación de la onda evanescente
αᵣ polarización reflejada|Ángulo de la polarización reflejada
β fase|Constante de fase β
β CM x|β del centro de masas en x
β CM y|β del centro de masas en y
β CM z|β del centro de masas en z
β centro de masas|β del centro de masas
δ energía|Variación de energía
δ energía cinética|Variación de energía cinética
δ energía específica j|Variación de energía específica
δ focal|Diferencia entre las focales
ε diafragma|Diafragma relativo
ε diafragma exacto|Diafragma relativo exacto
ε diafragma paraxial|Diafragma relativo paraxial
κ atenuación|Decaimiento κ dentro de la barrera
λ dispersada pm|Longitud de onda dispersada
λ g|Longitud de onda en la guía
λ máxima|Longitud de onda del máximo
λ₀|Densidad lineal λ₀
ρ 01|Reflexión ρ₀₁
ρ 10|Reflexión ρ₁₀
τ 01|Transmisión τ₀₁
τ 10|Transmisión τ₁₀
ρ implicada|Densidad de carga que implica
ρ reflexión|Coeficiente de reflexión ρ
τ transmisión|Coeficiente de transmisión τ
ρ₀|Densidad de carga ρ₀
σ b entre fases|Carga ligada por m² entre las capas
σ b interfases|Carga ligada por m² en cada unión de capas
σ b final|Carga ligada por m² al final
σ b inicial|Carga ligada por m² al principio
σ b total|Carga ligada por m² total
σ f amplitud|Carga por m² en el conductor (amplitud)
τ|Constante de tiempo τ
τ retardo del sensor 2|Retardo en el sensor 2
τ retardo del sensor 3|Retardo en el sensor 3
ω₂ rpm|Velocidad de giro final
"""
WHOLE: dict[str, str] = dict(line.split("|", 1) for line in _WHOLE.strip().splitlines())
_SAID = frozenset(WHOLE.values())
_FEMALE = re.compile(r"(?:[^ ]*(?:ción|sión|dad|cia|ía|ura|eza|cie|cidad)|fuerza|masa|fem|onda|rapidez|carga|distancia|corriente|energía|raíz|razón|elongación|focal|potencia|presión|aceleración|velocidad|amplitud|dimensión)$", re.IGNORECASE)
_MALE = re.compile(r"(?:ángulo|campo|momento|trabajo|tiempo|periodo|radio|vector|flujo|potencial|coeficiente|número|error|índice|peso|calor|volumen|impulso|desplazamiento|caudal|grosor|retardo|factor)$", re.IGNORECASE)
_PAIRS = ("máxim", "mínim", "medi", "exact", "aproximad", "absolut", "net", "inducid", "nuev")
_COMPOSED = r"(?:de|del|en|al|sin|por|con|entre|desde|a|respecto)"
_PLACES = {"centro": "en el centro", "extremo": "en el extremo", "borde": "en el borde", "cima": "en la cima"}


def _of(name: str) -> str:
    """«Velocidad del impacto» → «de la velocidad del impacto»."""
    head = name.split()[0]
    low = name[:1].lower() + name[1:]
    return f"de la {low}" if _FEMALE.match(head) else f"del {low}"


def well_said(name: str, rules: bool = True) -> str:
    """El nombre tal como lo diría una persona; el que ya está bien, igual. ``rules=False``: solo la lista (el nombre no se ha armado con piezas)."""
    if name in WHOLE:
        return WHOLE[name]
    if name in _SAID:                                       # ya está dicho: repetirlo no lo cambia
        return name
    if m := re.match(r"(Ρ|Τ|Coeficiente (?:reflexión|transmisión)) (?=.*: )", name):       # «Ρ» y «Τ» son ρ y τ puestas en mayúscula
        return {"Ρ": "Reflexión ρ", "Τ": "Transmisión τ", "Coeficiente reflexión": "Coeficiente de reflexión", "Coeficiente transmisión": "Coeficiente de transmisión"}[m[1]] + name[m.end(1):]
    if m := re.fullmatch(r"(.+?)( \(\d+\))", name):
        return well_said(m[1], rules) + m[2]
    if not rules:
        return name
    if name.endswith(" porcentaje"):
        name = name.removesuffix(" porcentaje")
    if ": " not in name and (m := re.fullmatch(r"([^ ]{4,}.*?) módulo", name)):
        return f"Módulo {_of(well_said(m[1]))}"
    words = name.split()
    if len(words) > 1:
        head = words[0]
        ends = ("o", "a") if _FEMALE.fullmatch(head) else ("a", "o") if _MALE.fullmatch(head) else None
        for i, w in enumerate(words[1:], 1):
            if re.fullmatch(_COMPOSED, w):
                break                                       # lo que sigue habla ya de otra cosa
            if ends and w[:-1] in _PAIRS and w.endswith(ends[0]):
                words[i] = w[:-1] + ends[1]
        if words[-1] in _PLACES and not re.fullmatch(_COMPOSED + "|el|la|los|las", words[-2]):
            words[-1] = _PLACES[words[-1]]
        name = " ".join(words)
    return name


#: Los valores que son palabras y el motor dice en catalán, en inglés o sin tilde.
VALUES = dict(p.split("|") for p in """
Batería desconnectada|Batería desconectada;Batería connectada|Batería conectada;Anell|Anillo;Disc|Disco;Escorca esférica|Corteza esférica;Pla infinito|Plano infinito;Linia infinita|Línea infinita
Plaques paraleles|Placas paralelas;Esfera aillada|Esfera aislada;paral-lel|En paralelo;Paral-lel|En paralelo;Serie|En serie;Bound|Ligada: no se escapa;Unbound|Abierta: se escapa;Politropico|Politrópico;Espejo concavo|Espejo cóncavo;Espejo convexo|Espejo convexo
Eliptica|Elíptica;Eliptica a derechas|Elíptica a derechas;Eliptica a izquierdas|Elíptica a izquierdas;Exoenergetica|Exoenergética: libera energía;Endoenergetica|Endoenergética: hay que darle energía;Fision|Fisión;Fcc|Cúbica centrada en las caras (FCC);Bcc|Cúbica centrada en el cuerpo (BCC);Sc|Cúbica simple
Hidrogenoide con espin|Hidrogenoide con espín;Oscilador 3d isótropo|Oscilador 3D isótropo;Caja 3d cubica|Caja cúbica 3D;Dieléctrico dieléctrico|De un dieléctrico a otro;Antirreflectante cuarto onda|Antirreflectante, de un cuarto de onda;Rk4|Runge-Kutta 4;Divergencia r menos 2|Crece como 1/r²;aislamiento (r > √(2))|Aísla (r > √2)
""".strip().replace("\n", ";").split(";"))
