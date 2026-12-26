# SPDX-License-Identifier: MIT
"""Cuatro exámenes oficiales de acceso a la universidad de Madrid, del enunciado a la respuesta, por la lectura de enunciados de Física.

Fuente: Universidades Públicas de la Comunidad de Madrid, prueba de acceso, materia Física, con sus «SOLUCIONES» publicadas por la UCM
(consultados el 2026-12-25; en los PDF se pierden los exponentes al copiar, aquí van como exponentes):

- curso 2019-20: https://www.ucm.es/file/fisica-2
- curso 2020-21: https://www.ucm.es/file/fisica-5
- curso 2022-23: https://www.ucm.es/file/fisica-12
- curso 2024-25: https://www.ucm.es/file/fisica-18

La prueba solo copia el enunciado común y el apartado, y compara con la solución publicada. Tolerancia del 1 %: las soluciones redondean a
tres cifras y usan constantes redondeadas (G = 6,67·10⁻¹¹, h = 6,63·10⁻³⁴, c = 3·10⁸). Donde la solución redondea antes de acabar se dice la
tolerancia de ese dato y por qué. Los apartados con figura cuyos datos no están en el texto se copian sin añadir nada: cuentan como no
soportados. La excepción es 2022-23 B4: del dibujo se ha escrito, y se dice, el ángulo del prisma (60º), que es lo que la solución usa.

Las reglas de lectura se han ampliado mirando estos cuatro exámenes: que coincidan no dice cuántos enunciados nuevos se leerían. La cuenta
de la primera pasada, antes de ampliarlas, está en ``docs/labs/PHYSICS_EXAMS_EVAU_MADRID.md``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.physics_phrases import by_topic
from academic_core.domain.circuits.physics.formulas_por_tema import temas
from academic_core.domain.circuits.physics.unidades import convertir
from academic_core.errors import ValidationError

_G = "Dato: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²."
CURSO_2019_20 = {
    "A1": ("Calisto (el tercer satélite con mayor masa del sistema solar), que posee una densidad de 1,83 g cm⁻³ y un radio de 2410 km, da una revolución alrededor del planeta Júpiter cada 16,89 días. {} Datos: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa de Júpiter, M_Jup = 1,90·10²⁷ kg.",
           "Calcule la masa del satélite y la aceleración de la gravedad en su superficie.",
           "Obtenga la energía cinética y la energía mecánica de Calisto en su órbita circular alrededor del planeta."),
    "A2": ("Un violín emite ondas sonoras con una potencia de 5·10⁻³ W cuando se toca la nota Fa de 698 Hz. {} Datos: Intensidad umbral de audición, I₀ = 10⁻¹² W m⁻²; Velocidad del sonido en el aire, v_s = 340 m s⁻¹.",
           "Indique razonadamente si la onda es longitudinal o transversal y obtenga su longitud de onda.",
           "Calcule el nivel de intensidad sonora que percibe un oyente situado a 20 m generado por 15 violines de una orquesta tocando al unísono."),
    "A3": ("Dos cargas eléctricas puntuales A y B de valores q_A = +5 nC y q_B = -5 nC, están situadas en el plano xy en las posiciones (-4, 0) cm y (4, 0) cm, respectivamente. Determine el potencial eléctrico y el campo eléctrico creado por esta distribución de cargas en: {} Dato: Constante de la ley de Coulomb, K = 9·10⁹ N m² C⁻².",
           "El origen de coordenadas.", "El punto del plano (0, 3) cm."),
    "A4": ("Sobre la cara A de un prisma de material transparente incide perpendicularmente desde el aire un rayo de luz a una distancia de 5 cm desde el vértice superior, cuyo ángulo es de 30º (ver figura). {} Datos: Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹; Índice de refracción del aire, n_aire = 1.",
           "Calcule el tiempo que tarda el rayo en alcanzar la cara B, y el ángulo de emergencia al aire a través de dicha cara, si el material es un vidrio con un índice de refracción de 1,5.",
           "¿Emergerá el rayo por la cara B si el prisma es de diamante, cuyo índice de refracción es de 2,5? Razone la respuesta."),
    "A5": ("Para obtener imágenes del corazón se utiliza el isótopo ²⁰¹Tl del talio, que emite rayos gamma tras su desintegración, con un período de semidesintegración de 3,04 días. Para una correcta visualización de los tejidos cardíacos se recomienda inyectar una dosis de 0,9 MBq kg⁻¹. {} Datos: Número de Avogadro, N_A = 6,02·10²³ mol⁻¹; Masa atómica del ²⁰¹Tl, M_A = 201 u.",
           "Obtenga la constante de desintegración radiactiva del isótopo. Determine la cantidad de ²⁰¹Tl, expresada en gramos, recomendada para diagnosticar a un paciente de 75 kg.",
           "Calcule el tiempo necesario para que el nivel de actividad se reduzca a un 1% respecto a la actividad inicial."),
    "B1": ("La sonda espacial Mars Reconnaissance Orbiter consiguió en septiembre de 2006 situarse en una órbita circular en torno al planeta Marte a 290 km de altura sobre la superficie para realizar un mapeo de su superficie. Tras utilizar combustible en la maniobra de aproximación, la sonda actualmente tiene una masa de 1031 kg. {} Datos: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa de Marte, M_Marte = 6,42·10²³ kg; Radio de Marte, R_Marte = 3,39·10⁶ m.",
           "Halle el periodo de revolución de la sonda espacial y su velocidad orbital alrededor de Marte.",
           "Obtenga la energía mínima necesaria que habría que suministrar al satélite para que escape del campo gravitatorio marciano."),
    "B2": ("Un oscilador armónico de frecuencia 1000 Hz genera en una cuerda una onda transversal que se propaga en el sentido positivo del eje x, con una longitud de onda de 1,5 m. La velocidad máxima de oscilación de un punto de la cuerda es de 100 m s⁻¹. Además, para un punto de la cuerda situado en x = 0 m y en el instante t = 600 µs, la elongación de la onda es de 1 cm y su velocidad de oscilación es positiva. {}",
           "Determine la velocidad de propagación y la amplitud de la onda.",
           "Halle la fase inicial y escriba la expresión matemática que representa dicha onda."),
    "B3": ("Una espira circular de radio 6 cm, inicialmente situada en el plano xy, está inmersa en el seno de un campo magnético homogéneo dirigido hacia el sentido positivo del eje z. Calcule, para el instante t = 7 ms, el flujo del campo magnético en la espira y la fuerza electromotriz inducida en los siguientes casos: {}",
           "El módulo del campo magnético varía de la forma B = 3t² (B expresado en teslas y t en segundos).",
           "El módulo del campo magnético es constante e igual a B = 8 mT, y la espira gira con una velocidad angular de 60 rad s⁻¹, alrededor del eje y."),
    "B4": ("Determine las posiciones donde debe colocarse un objeto real situado a la izquierda de una lente convergente de potencia 2,5 dioptrías para que el tamaño de la imagen formada por la lente sea: {} Indique, en cada caso, la naturaleza de la imagen y realice el trazado de rayos correspondiente.",
           "Derecha y el doble que el tamaño del objeto.", "Invertida y la mitad del tamaño del objeto."),
    "B5": ("Un sistema atómico que consta de tres niveles energéticos se utiliza para obtener radiación láser. Con respecto al primer nivel (nivel fundamental), el segundo y el tercer nivel se sitúan a 2,07 eV y 2,76 eV, respectivamente. La absorción se produce desde el primer nivel al tercero, mientras que la emisión láser se produce por la transición entre el segundo nivel y el fundamental. {} Datos: Constante de Planck, h = 6,63·10⁻³⁴ J s; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C.",
           "Halle la longitud de onda y la frecuencia del fotón necesario para que se produzca la absorción (transición 1 → 3).",
           "Calcule la longitud de onda de la radiación emitida (transición 2 → 1) y la potencia del láser si se emiten 2·10¹⁶ fotones/s."),
}

CURSO_2020_21 = {
    "A1": ("Consideremos un sistema completamente aislado formado por una bola de 6 kg de masa y un perdigón de 0,35 g. Si dicho perdigón describe una trayectoria circular de radio 2,5 m en torno a la bola y únicamente se considera la interacción gravitatoria entre ambas partículas, calcule: {} " + _G,
           "El periodo de revolución del perdigón alrededor de la bola.",
           "La energía extra mínima que habría que suministrar al perdigón para que escape del campo gravitatorio de la bola."),
    "A2": ("Una onda transversal se propaga en el sentido positivo del eje x con una velocidad de 2 m s⁻¹. La onda tiene una amplitud de 2 cm y una frecuencia angular de π/2 rad s⁻¹. Si en el instante t = 0 s el punto situado en el origen de coordenadas tiene una aceleración máxima y positiva, calcule: {}",
           "La expresión matemática de la onda.", "La velocidad de oscilación de un punto situado en x = 3 m en el instante t = 10 s."),
    "A3": ("En los vértices de un cuadrado de lado 2 m y centrado en el origen de coordenadas se sitúan cuatro cargas eléctricas, tal y como se muestra en la figura. {} Datos: Constante de la ley de Coulomb, K = 9·10⁹ N m² C⁻²; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C; Masa del electrón, m_e = 9,1·10⁻³¹ kg.",
           "Obtenga el campo eléctrico creado por las cargas en el centro del cuadrado.",
           "Si desde el centro del cuadrado se lanza un electrón con una velocidad v = 3·10⁴ j m s⁻¹, calcule el módulo de la velocidad que llevará el electrón en el instante en el que salga del cuadrado por el punto medio del lado superior."),
    "A4": ("Un sistema óptico está formado por dos lentes convergentes A y B de distancias focales 4 cm y 7 cm respectivamente. La lente B está situada 25 cm a la derecha de A. Situamos un objeto de tamaño 2 mm a una distancia de 5 cm a la izquierda de la lente A. {}",
           "Calcule el tamaño y la posición de la imagen final.", "Realice el correspondiente trazado de rayos de la formación de la imagen."),
    "A5": ("Se ilumina un material con luz visible de longitud de onda 500 nm. Sabiendo que el trabajo de extracción para el efecto fotoeléctrico de dicho material es 1,8 eV, determine: {} Datos: Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C; Masa del electrón, m_e = 9,1·10⁻³¹ kg; Constante de Planck, h = 6,63·10⁻³⁴ J s; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹.",
           "La energía cinética máxima de los electrones y la longitud de onda de corte para el efecto fotoeléctrico de este material.",
           "La longitud de onda de de Broglie de los electrones emitidos con la máxima energía cinética."),
    "B1": ("Michael Mayor y Didier Queloz son dos planetólogos suizos, que en 2019 recibieron el premio Nobel de Física por descubrir el primer exoplaneta que orbitaba en torno a una estrella similar al Sol. Este exoplaneta, 51 Pegasus b, tiene una masa 51 veces mayor que Júpiter, y describe una órbita de radio 100 veces menor que la de Júpiter. Sabiendo que el periodo de revolución de Júpiter es de 12 años, mientras que el de 51 Pegasus b, es de 4 días y considerando ambas órbitas como circulares, calcule: {} Datos: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa del Sol, M_S = 1,99·10³⁰ kg; Masa de Júpiter, M_J = 1,90·10²⁷ kg.",
           "La masa de la estrella en torno a la que orbita el exoplaneta 51 Pegasus b.", "La energía mecánica de 51 Pegasus b."),
    "B2": ("Una fuente sonora tiene una potencia de 8 µW. Si nos situamos en un punto P, a una cierta distancia de dicha fuente, detectamos un nivel de intensidad sonora de 20 dB. Calcule: {} Dato: Valor umbral de la intensidad acústica, I₀ = 10⁻¹² W m⁻².",
           "El número mínimo de fuentes similares a la original que necesitaríamos situar en el mismo punto que la primera fuente, para que sin movernos detectásemos un nivel de intensidad sonora doble al anterior.",
           "La distancia que debemos alejarnos del punto P si queremos dejar de oír las fuentes."),
    "B3": ("Un solenoide de longitud 50 cm está formado por 1000 espiras de radio 5 cm. El flujo magnético a través de dicho solenoide es 50·10⁻³ Wb. {} Dato: Permeabilidad magnética del vacío, µ₀ = 4π·10⁻⁷ T m A⁻¹.",
           "Calcule la intensidad de corriente que circula por el solenoide.",
           "A continuación, se sitúa en su interior una espira de radio 2 cm de modo que su vector superficie es paralelo al eje longitudinal del solenoide. Determine la fuerza electromotriz inducida en la espira interior, si la corriente que circula por el solenoide se reduce de forma lineal hasta anularse en 5 milisegundos."),
    "B4": ("En el fondo de una piscina de profundidad 3 metros se encuentra un foco que emite luz en todas las direcciones con una longitud de onda de 680 nm en el agua. El haz de luz tiene una longitud de onda de 904,4 nm en el exterior. {} Datos: Índice de refracción del aire, n_aire = 1; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹.",
           "Calcule el índice de refracción del agua de la piscina.",
           "Ahora se sitúa en la superficie del agua, sobre la vertical del foco, un objeto circular opaco. Determine el valor del radio del objeto para que un observador externo no vea la luz."),
    "B5": ("El isótopo radiactivo ²²⁶Ra emite una partícula α en cada proceso de desintegración. El periodo de semidesintegración de este isótopo del radio es de 1590 años. {} Datos: Número de Avogadro, N_A = 6,02·10²³ mol⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C; Masa atómica del ²²⁶Ra, M_Ra = 226 u.",
           "Calcule su vida media y en qué porcentaje se reducirá la actividad de una cierta masa en este periodo de tiempo.",
           "Si cada partícula α emitida tiene una energía de 3 MeV, calcule la energía que recibirá una persona por situarse al lado de una muestra radiactiva de ²²⁶Ra de 1 mg durante diez años. Suponga que todas las partículas emitidas inciden sobre la persona por estar situada excesivamente cerca de la muestra."),
}

CURSO_2022_23 = {
    "A1": ("Un satélite de la constelación OneWeb, de 150 kg de masa, se encuentra en una órbita circular alrededor de la Tierra a una altura de 1200 km sobre el nivel del mar. Determine: {} Datos: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa de la Tierra, M_T = 5,97·10²⁴ kg; Radio de la Tierra, R_T = 6,37·10⁶ m.",
           "Las energías potencial gravitatoria y cinética que tiene el satélite en su órbita.",
           "La energía que fue necesario comunicar al satélite para ponerlo en órbita desde la superficie de la Tierra."),
    "A2": ("A lo largo de una cuerda se propaga en el sentido +x una onda transversal. El periodo de oscilación y la elongación máxima de un punto cualquiera de la cuerda son, respectivamente, 4·10⁻³ s y 3 mm. La distancia mínima entre dos puntos cualesquiera de la cuerda que oscilan en fase es de 0,25 metros. En el instante 2·10⁻³ s la elongación de un punto situado a + 0,5 m del origen de coordenadas es de -1,5 mm y su velocidad de oscilación en ese instante es positiva. {}",
           "Halle la frecuencia angular y la velocidad de propagación de la onda.", "Obtenga la expresión matemática que describe a la onda."),
    "A3": ("Tres cargas -q, -q y +2q se encuentran situadas en los puntos del plano (-a, a), (a, a) y (0, 0), respectivamente, tal y como se describe en la figura. Determine, en función de la constante de Coulomb, K, el valor de la carga, q, y la distancia, a: {} Dato: Permitividad eléctrica del vacío; ε₀ = 1/4πK.",
           "La expresión de la fuerza electrostática que se ejerce sobre la carga situada en la posición (a, a) y la expresión del trabajo que habrá realizado esa fuerza electrostática para traer la carga -q desde el infinito a la posición (a, a).",
           "El flujo del campo eléctrico a través de las superficies cerradas S1 y S2."),
    "A4": ("Un objeto de 2 cm de altura se sitúa a 18 cm a la izquierda de una pantalla. Entre la pantalla y el objeto, a 14,2 cm de este, se sitúa una lente convergente. {}",
           "Determine la distancia focal que debe tener la lente para que se enfoque la imagen del objeto sobre la pantalla y el tamaño de la imagen.",
           "A continuación, se retira la pantalla y se sitúa a 5 cm a la derecha de la primera lente otra lente convergente de distancia focal 1,2 cm. ¿Dónde se formará la nueva imagen? Realice el correspondiente trazado de rayos."),
    "A5": ("Se sospecha que un acuífero recibe aportes intermitentes de radón (²²²Rn). Para comprobarlo, se toman semanalmente medidas de la actividad radiactiva de muestras de agua. Una de esas medidas arroja un valor de 14 Bq para una muestra de un litro. Determine el valor de la medida de la siguiente semana, para otra muestra de un litro, en cada una de las siguientes condiciones: {} Datos: Período de semidesintegración del ²²²Rn, T₁/₂ = 3,8 días; Masa atómica del ²²²Rn, M_Rn = 222 u; Número de Avogadro, N_A = 6,02·10²³ mol⁻¹.",
           "Si no hubiese ningún aporte de ²²²Rn en el transcurso de esa semana.",
           "Si el cuarto día de esa semana la concentración de ²²²Rn en el acuífero experimentase un aumento súbito de 2·10⁻¹⁶ g por cada litro de agua."),
    "B1": ("En la película Space Cowboys un amenazador satélite militar orbita alrededor de la Tierra a una altura de 1600 km sobre la superficie terrestre. {} Datos: Constante de Gravitación Universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa de la Tierra, M_T = 5,97·10²⁴ kg; Radio de la Tierra; R_T = 6,37·10³ km; Masa de la Luna, M_L = 7,35·10²² kg; Distancia de la Tierra a la Luna, d = 3,84·10⁵ km.",
           "Calcule la velocidad orbital del satélite y el tiempo que tarda en dar una vuelta completa alrededor de la Tierra. Desprecie en este apartado la interacción gravitatoria de la Luna.",
           "Para evitar que el satélite caiga a la Tierra se decide impulsarlo hacia la Luna. Determine la distancia x al centro de la Tierra, tal y como se muestra en la figura, a la que tendrá que llegar el satélite, para que el efecto del campo gravitatorio lunar sea superior al del campo gravitatorio terrestre."),
    "B2": ("Un observador que se encuentra a 3 m de una fuente puntual sonora que emite en todas direcciones mide un nivel de intensidad sonora de 53 dB. Halle: {} Dato: Intensidad umbral, I₀ = 10⁻¹² W m⁻².",
           "La intensidad sonora recibida por el observador y la potencia con la que emite la fuente puntual.",
           "La distancia a la que debe situarse el observador para que el nivel de intensidad sonora percibido se reduzca a una cuarta parte."),
    "B3": ("Un ion de He⁺ se sitúa inicialmente en reposo dentro de una región del espacio donde existe un campo eléctrico homogéneo de 10³ V m⁻¹ que está dirigido a lo largo del eje +x. {} Datos: Masa atómica del ion de He⁺, M_He = 4 u; Número de Avogadro, N_A = 6,02·10²³ mol⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C.",
           "Calcule la aceleración que experimenta el ion en el instante inicial.",
           "Determine la fuerza total sobre el ion si a los 20 µs de ser depositado se aplica un campo magnético homogéneo de 0,6 T a lo largo del eje +y."),
    "B4": ("Un rayo de luz incide sobre la cara izquierda del prisma de la figura, el cual está construido con un material cuyo índice de refracción vale 1,66 (en la figura, el ángulo superior del prisma es de 60º). {} Dato: Índice de refracción del aire, n = 1.",
           "Determine los ángulos α y β de la trayectoria que sigue el rayo de luz que entra en el prisma desde el aire con un ángulo de incidencia de 50º.",
           "Calcule el ángulo límite con el que deberá incidir desde el aire el rayo de luz para que este no emerja del prisma."),
    "B5": ("Para estudiar el efecto fotoeléctrico se registra la intensidad de corriente entre un cierto metal emisor de fotoelectrones y una placa en función del potencial eléctrico aplicado entre ambos, mientras se ilumina el metal fotoemisor con un cierto haz de luz. La gráfica adjunta muestra los datos para luz de 379 nm y 544 nm, donde se observan potenciales de frenado de 2,5 V y de 1,5 V, respectivamente. {} Datos: Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹; Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C.",
           "A partir de los potenciales de frenado, obtenga el valor de la constante de Planck.",
           "Indique cuáles serían los valores del potencial de frenado y de la intensidad de corriente máxima para el haz de luz de 379 nm si se disminuyese a la mitad la intensidad del haz."),
}

CURSO_2024_25 = {
    "1": ("Eris es un planeta enano del sistema solar descubierto en enero de 2005 por un equipo del observatorio del Monte Palomar dirigido por Michael E. Brown. Es el objeto transneptuniano más masivo, el segundo más grande después de Plutón, y el cuerpo más grande del sistema solar que no ha sido visitado por una sonda espacial. Tiene un diámetro de 2330 km, ligeramente inferior al de Plutón, y su densidad es de 2,5 g cm⁻³. La órbita de Eris es muy excéntrica; actualmente el planeta se encuentra a su máxima distancia del Sol (afelio), a 1,45·10¹³ m, llegando a situarse a 5,24·10¹² m del Sol durante su perihelio. {} Datos: Constante de gravitación universal, G = 6,67·10⁻¹¹ N m² kg⁻²; Masa del Sol, M_Sol = 1,99·10³⁰ kg.",
          "Calcule la masa del planeta y el valor de la aceleración de la gravedad en su superficie.",
          "Sabiendo que la energía mecánica de un objeto de masa m₁ que orbita alrededor de un objeto de masa m₂ con una órbita elíptica de semieje mayor a es E_mec = −G m₁ m₂/(2a), donde G es la constante de la gravitación universal, halle la energía mecánica de Eris y calcule la velocidad orbital que tendrá en el perihelio."),
    "2A": ("Un electrón de carga −e y un positrón de carga +e se encuentran inicialmente fijos en el plano xy en las posiciones (0, 6) nm y (0, -6) nm, respectivamente. {} Datos: Constante de la ley de Coulomb, K = 9·10⁹ N m² C⁻²; Valor absoluto de la carga del electrón y del positrón, e = 1,6·10⁻¹⁹ C; Masa del electrón y del positrón, m_e = 9,1·10⁻³¹ kg.",
           "Obtenga el campo eléctrico en el punto (8, 0) nm debido a ambas partículas.",
           "Si al positrón se le imprime una velocidad de −1,5·10⁵ j m s⁻¹, permaneciendo fijo el electrón, determine la máxima distancia de alejamiento entre ambas partículas."),
    "2B": ("Una espira conductora circular de radio 20 cm se encuentra en el seno de un campo magnético homogéneo perpendicular al plano de la espira (ver figura). Si la espira tiene una resistencia de 40 Ω, calcule la máxima intensidad de corriente que circulará por la espira en los siguientes casos: {}",
           "El módulo del campo magnético es constante de valor B = 150 mT, y la espira gira en torno a uno de sus diámetros con una velocidad angular de 50 rad s⁻¹.",
           "La espira se encuentra fija, y el módulo del campo magnético varía con el tiempo conforme a B = B₀ sen(ωt), con B₀ = 200 mT y ω = 75 rad s⁻¹."),
    "3A": ("Una ballena sumergida en el mar a una cierta profundidad emite un potente sonido grave de 60 Hz y 25 m de longitud de onda. Un barco A, situado sobre su vertical, detecta dicho sonido con su sónar 80 ms después de ser emitido, y poco tiempo después es detectado por otro barco B situado a 300 m del barco A. {} Dato: Intensidad umbral, I₀ = 1·10⁻¹² W m⁻².",
           "Halle la profundidad a la que se encuentra la ballena.",
           "Si el barco A recibe el sonido con una intensidad de 3 µW m⁻², calcule la potencia del sonido emitido por la ballena y el nivel de intensidad sonora que detectará el barco B."),
    "3B": ("Considere la imagen formada por una lente delgada de distancia focal f′ de un objeto situado a una distancia s a la izquierda de la lente. {}",
           "Demuestre que el aumento lateral M tiene la siguiente expresión en función de la distancia focal f′ y la posición del objeto s: M = f′/(f′ + s).",
           "Considerando la expresión obtenida en el apartado anterior, razone si una lente divergente puede formar una imagen invertida.",
           "Dibuje el trazado de rayos a través del sistema óptico de la imagen formada por una lente divergente si el objeto se sitúa a una distancia dos veces su distancia focal."),
    "4A": ("Las moléculas de ozono absorben luz ultravioleta (UV) de alta energía, lo que evita que llegue a la superficie de la Tierra demasiada radiación dañina para los seres vivos. {} Datos: Valor absoluto de la carga del electrón, e = 1,6·10⁻¹⁹ C; Constante de Planck, h = 6,63·10⁻³⁴ J s; Velocidad de la luz en el vacío, c = 3·10⁸ m s⁻¹.",
           "Halle la diferencia de energía, expresada en electrón-voltios, entre los niveles electrónicos de la molécula de ozono que inducen la absorción de radiación de 260 nm.",
           "Si el flujo de fotones de 260 nm que le llega a una persona con su cuerpo expuesto al sol es de 2,6·10¹⁴ fotones s⁻¹, calcule la potencia que le incide debida a esos fotones UV y la energía recibida en 30 minutos."),
    "4B": ("El mineral de cuarzo (SiO₂) sobre la superficie de la Tierra contiene impurezas de aluminio, con una cantidad de 0,1 % de átomos de ²⁶Al en relación a los átomos de silicio. Cuando el mineral se entierra debido a diversos procesos geológicos (sedimentación, glaciares, etc.) los átomos de ²⁶Al se desintegran con un tiempo de semidesintegración de 0,72 millones de años. {}",
           "Calcule la actividad de una muestra de mineral de cuarzo, debida a la presencia de isótopos de ²⁶Al, situada en superficie si contiene 8,3·10²² átomos de silicio.",
           "Se recoge una muestra de cuarzo de unos sedimentos, obteniéndose una relación de 0,08 % de átomos de ²⁶Al respecto a los átomos de silicio. Obtenga la edad correspondiente a la formación de dichos sedimentos."),
}

EXAMENES = {"2019-20": CURSO_2019_20, "2020-21": CURSO_2020_21, "2022-23": CURSO_2022_23, "2024-25": CURSO_2024_25}

#: (curso, apartado) → {letra del tema: (respuesta oficial, su unidad[, tolerancia relativa])}
RESUELTOS = {
    ("2019-20", "A1a"): {"M": (1.07e23, "kg"), "g": (1.23, "m/s²")},
    ("2019-20", "A1b"): {"Ec": (3.58e30, "J"), "Em": (-3.58e30, "J")},
    ("2019-20", "A2b"): {"b": (71.74, "dB")},
    ("2019-20", "A5a"): {"k": (2.64e-6, "1/s"), "m": (8.54e-12, "kg")},
    ("2019-20", "A5b"): {"t": (1.74e6, "s")},
    ("2019-20", "B1a"): {"T": (6.78e3, "s"), "v": (3.41e3, "m/s")},
    ("2019-20", "B1b"): {"Ee": (6.00e9, "J")},
    ("2019-20", "B2a"): {"v": (1500.0, "m/s"), "A": (1.59e-2, "m")},
    ("2019-20", "B3b"): {"F": (8.26e-5, "Wb"), "e": (2.21e-3, "V")},
    ("2019-20", "B4a"): {"s": (0.20, "m"), "si": (-0.40, "m")},
    ("2019-20", "B4b"): {"s": (1.20, "m"), "si": (0.60, "m")},
    ("2020-21", "A1a"): {"T": (1.24e6, "s")},
    ("2020-21", "A1b"): {"Ee": (2.8e-14, "J")},
    ("2020-21", "A4a"): {"i2": (-0.175, "m"), "y2": (-0.028, "m")},
    # la solución resta 2,49 − 1,8 ya redondeados: 0,69 eV, cuando con sus constantes sale 0,686
    ("2020-21", "A5a"): {"Ec": (0.69, "eV", 0.02), "lam0": (6.91e-7, "m")},
    ("2020-21", "A5b"): {"lb": (1.48e-9, "m")},
    ("2020-21", "B2a"): {"N": (100.0, ""), "cuantas_como_minimo": (100, "")},
    ("2020-21", "B3a"): {"I": (2.53, "A")},
    ("2020-21", "B4a"): {"n": (1.33, "")},
    ("2022-23", "A1a"): {"Ep": (-7.89e9, "J"), "Ec": (3.95e9, "J")},
    ("2022-23", "A1b"): {"Eo": (5.44e9, "J")},
    ("2022-23", "A2a"): {"w": (1570.8, "rad/s"), "v": (62.5, "m/s")},
    # la solución usa un aumento ya redondeado (−0,27)
    ("2022-23", "A4a"): {"f": (0.03, "m"), "yi": (-0.0054, "m")},
    ("2022-23", "A5a"): {"N": (3.90, "")},
    ("2022-23", "B1a"): {"v": (7070.0, "m/s"), "T": (7083.0, "s")},
    ("2022-23", "B2a"): {"I": (1.99e-7, "W/m²"), "P": (2.25e-5, "W")},
    ("2022-23", "B2b"): {"r": (291.3, "m")},
    ("2022-23", "B3a"): {"a": (2.41e10, "m/s²")},
    ("2022-23", "B5a"): {"h": (6.66e-34, "J·s")},
    ("2024-25", "1a"): {"M": (1.66e22, "kg"), "g": (0.82, "m/s²")},
    ("2024-25", "2Ba"): {"Im": (0.0236, "A")},
    ("2024-25", "2Bb"): {"Im": (0.0471, "A")},
    ("2024-25", "3Aa"): {"h": (120.0, "m")},
    ("2024-25", "4Aa"): {"E": (4.78, "eV")},
    ("2024-25", "4Ab"): {"P": (1.99e-4, "W"), "Et": (0.358, "J")},
}
#: las que no van por las fórmulas de un tema: aquí el dato se busca por su clave; un vector, por sus componentes
RESUELTOS |= {
    ("2019-20", "A3a"): {"potencial_V": (0.0, "V"), "campo_electrico_vector_N_C": ((5.62e4, 0.0, 0.0), "N/C")},
    ("2019-20", "A3b"): {"potencial_V": (0.0, "V"), "campo_electrico_vector_N_C": ((2.88e4, 0.0, 0.0), "N/C")},
    ("2019-20", "A4a"): {"e": (48.6, "°"), "t": (1.44e-10, "s")},
    ("2019-20", "B2b"): {"fase_inicial_rad": (-3.09, "rad"), "amplitud_m": (0.0159, "m"), "frecuencia_angular_omega_rad_s": (6283.0, "rad/s"), "numero_onda_k_rad_m": (4.19, "rad/m")},
    ("2020-21", "A2a"): {"fase_inicial_rad": (-math.pi / 2, "rad"), "amplitud_m": (0.02, "m"), "frecuencia_angular_omega_rad_s": (math.pi / 2, "rad/s"), "numero_onda_k_rad_m": (math.pi / 4, "rad/m")},
    ("2020-21", "A2b"): {"velocidad_transversal_m_s": (0.022, "m/s")},
    ("2022-23", "A2b"): {"fase_inicial_rad": (5 * math.pi / 6, "rad"), "amplitud_m": (3e-3, "m"), "frecuencia_angular_omega_rad_s": (500 * math.pi, "rad/s"), "numero_onda_k_rad_m": (8 * math.pi, "rad/m")},
    ("2022-23", "B4a"): {"r1": (27.48, "°"), "e": (math.degrees(math.asin(0.892)), "°")},       # α, y β = arcsen 0,892
    ("2022-23", "B4b"): {"im": (40.39, "°")},
    ("2022-23", "B1b"): {"distancia_al_primero_m": (3.46e8, "m")},
    ("2024-25", "2Aa"): {"campo_electrico_vector_N_C": ((0.0, 1.73e7, 0.0), "N/C")},
}
#: las que juntan fórmulas de varios bloques (``formulas_de_problemas_de_examen``)
RESUELTOS |= {
    ("2019-20", "B3a"): {"F": (1.66e-6, "Wb"), "e": (-4.75e-4, "V")},
    ("2019-20", "B5a"): {"f": (6.66e14, "Hz"), "lam": (4.50e-7, "m")},
    ("2019-20", "B5b"): {"lam": (6.00e-7, "m"), "P": (6.62e-3, "W")},
    ("2020-21", "B1a"): {"M2": (2.39e30, "kg")},
    ("2020-21", "B1b"): {"E2": (-9.85e38, "J")},
    ("2020-21", "B3b"): {"e": (1.59e-3, "V")},
    ("2020-21", "B4b"): {"R": (3.42, "m")},
    # la solución resta 2,66·10¹⁸ − 2,648·10¹⁸ ya redondeados y se queda con 1,2·10¹⁶ desintegraciones: sin redondear son 1,16·10¹⁶
    ("2020-21", "B5b"): {"E": (5760.0, "J", 0.04)},
    ("2024-25", "1b"): {"Em": (-1.11e29, "J"), "vp": (6.1e3, "m/s")},
    ("2024-25", "3Ab"): {"P": (0.543, "W"), "b2": (56.17, "dB")},
    ("2024-25", "4Ba"): {"A": (2.53e6, "Bq")},
    ("2024-25", "4Bb"): {"t": (7.31e12, "s")},
}
#: se pregunta si el rayo sale, y la respuesta es que no
NO_SALE = [("2019-20", "A4b")]
#: da la longitud de onda, pero no dice si la onda es longitudinal o transversal, que también se pregunta
PARCIALES = {("2019-20", "A2a"): {"lam": (0.487, "m")}}


def _enunciados() -> dict[tuple[str, str], str]:
    return {(curso, p + letra): comun.format(a) for curso, examen in EXAMENES.items() for p, (comun, *apartados) in examen.items() for letra, a in zip("abc", apartados)}


ENUNCIADOS = _enunciados()
NO_SOPORTADOS = [k for k in ENUNCIADOS if k not in RESUELTOS and k not in PARCIALES and k not in NO_SALE]


def _potencia(x: str) -> float:
    """«1,72796·10⁷» como número."""
    base, exp = x.split("·10")
    return float(base.replace("−", "-").replace(",", ".")) * 10.0 ** int(exp.translate(str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")))


@pytest.mark.parametrize("cual", [*RESUELTOS, *PARCIALES], ids=" ".join)
def test_la_respuesta_oficial(cual):
    r = by_topic(ENUNCIADOS[cual])
    assert r is not None
    filas = {f.key: f for f in P.solve(r.op, r.entry, r.case).rows}
    for letra, (valor, unidad, *otra) in (RESUELTOS | PARCIALES)[cual].items():
        f = filas[letra if letra in filas else next(v.clave for v in temas()[r.case].letras if v.letra == letra)]
        if isinstance(valor, tuple):
            componentes = [float(x.replace("−", "-").replace(",", ".")) if "·" not in x else _potencia(x) for x in f.text.strip("()").split("; ")]
            assert componentes == pytest.approx(list(valor), rel=0.01, abs=1e-6 * max(valor)), (cual, letra)
            assert f.unit == unidad
            continue
        sale = f.value if f.unit == unidad else convertir(f.value, f.unit, unidad)
        assert sale == pytest.approx(valor, rel=otra[0] if otra else 0.01), (cual, letra)


@pytest.mark.parametrize("cual", NO_SALE, ids=" ".join)
def test_la_respuesta_oficial_es_que_el_rayo_no_sale(cual):
    r = by_topic(ENUNCIADOS[cual])
    assert r is not None
    with pytest.raises(ValidationError, match="el rayo no sale por la segunda cara, se refleja entero hacia dentro"):
        P.solve(r.op, r.entry, r.case)


@pytest.mark.parametrize("cual", NO_SOPORTADOS, ids=" ".join)
def test_lo_que_no_se_sabe_hacer_no_se_contesta(cual):
    """Cuentan como no resueltos: lo que se comprueba es que no sale una respuesta falsa por este camino."""
    assert by_topic(ENUNCIADOS[cual]) is None


def test_la_cuenta():
    assert len(NO_SALE) == 1
    assert (len(ENUNCIADOS), len(RESUELTOS), len(PARCIALES), len(NO_SOPORTADOS)) == (75, 58, 1, 15)
