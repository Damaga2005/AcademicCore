# AerospaceLab — validación oficial de enlace, ruido y acceso múltiple (NPTEL)

Regla 11 de `AGENTS.md`. Motor: `src/academic_core/domain/circuits/satcom/link_problems.py`
(`ae-link-problems/1`), sobre las primitivas de `satcom` (λ = c/f, k exacta, G = 4πA/λ², Friis).
Test: `tests/test_aero_enlace_nptel.py`; semana 1 (geometría orbital) en `tests/test_aero_geometria_nptel.py`,
motor `orbital/satcom_geometry.py` (`ae-satcom-geometry/2`); (S5-P1, diversidad de emplazamiento P.618 §2.2.4.2, en
`tests/test_aero_propagacion_diversidad.py`, motor `satcom/propagation.py`).

## Fuente

NPTEL, curso «Satellite Communication», ejecución noc17-ec14 (código de curso 117105131), tareas
semanales de 2017. Cada PDF es la página de la tarea con la «Accepted Answer» oficial.

| Fichero | URL | SHA-256 |
|---|---|---|
| Semana 1 | `.../noc17-ec14_Week_01_Assignment_01.pdf` | `182e80ded2e1772e30a47569a3a09ccaef812604289c4e84df3aa03a38107ba1` |
| Semana 2 | `.../noc17-ec14_Week_02_Assignment_01.pdf` | `4a4fd9cd3a1ca9a576a84f14d6dbc0ee9772a4ea791a6701604984ed17d3cb73` |
| Semana 3 | `archive.nptel.ac.in/content/storage2/courses/downloads_new/117105131/noc17-ec14_Week_03_Assignment_01.pdf` | `d6551851d328b415b3304f4a50a50437bc1cb0db101a416dc3dc428a71649ddb` |
| Semana 4 | `.../noc17-ec14_Week_04_Assignment_01.pdf` | `4ad22a64a2f620c0bd3ec11274b3c3053aa1b17c2e1bea250ca0fc3ae58ed9cb` |
| Semana 5 | `.../noc17-ec14_Week_05_Assignment_01.pdf` | `4b272bcc50ba44e6ba03a5fbba651884429390228193d201f5f91b600410ae6b` |
| Semana 6 | `.../noc17-ec14_Week_06_Assignment_01.pdf` | `4c5575a1b5a53bbd84a3ce2c6d1e20c502244da180d55c481702eb8870b7e26a` |
| Semana 7 | `.../noc17-ec14_Week_07_Assignment_01.pdf` | `cb1540fa21d94686de75876757dfd1e270e8a84ff40cc756634288c41a4b8ae0` |
| Semana 8 | `.../noc17-ec14_Week_08_Assignment_01.pdf` | `89950a3bc762fca1bd375614674ed7c38827c9c255ae1f05603613eefd616c6f` |

Los enunciados, opciones y respuestas están como imágenes dentro del PDF: se extrajeron con
`pdfimages` y se transcribieron leyéndolas. Riesgo declarado: error de lectura humana; algunas
opciones no se pudieron leer (se indica en el test). «Pk» = orden de la pregunta en el PDF.

## Criterio

Respuestas de opción múltiple, redondeadas. Aprobado si, entre las opciones legibles, la más cercana
al valor del motor es la aceptada y la desviación relativa respecto a ella es ≤ 5 % (enteros:
igualdad). Este criterio es más débil que una tolerancia numérica fina: valida la opción, no los
decimales.

## Casos

| Caso | Tema | Oficial (aceptada) | Motor | Desviación | Resultado |
|---|---|---:|---:|---:|---|
| S1-P2 | v perigeo / v apogeo (400 / 20 000 km) | 3,89 | 3,8917 | 0,04 % | coincide |
| S1-P5 | altura con periodo de un día sidéreo | 35 786 km | 35 786,17 | 0,0005 % | coincide |
| S1-P6 | e y a desde h_a − h_p = 30 000 km, h_a + h_p = 50 000 km, R = 6400 km | 0,48 y 31 400 km | 0,47771 y 31 400 | 0,48 % y 0 | coincide |
| S1-P7 | deriva del punto subsatélite con T = 24 h | 0,98°/día al oeste | −0,98565 | 0,58 % | coincide |
| S1-P8 | arco de visibilidad desde 87° E (GEO) | 5,7° E – 168,3° E | 5,7003 – 168,2997 | ≤ 0,0003° | coincide |
| S1-P9 | apogeo y e desde a = 24 571 km y rp = 6978 km | 35 786 km, 0,72 | 35 786, 0,71601 | 0 / 0,55 % | coincide |
| S1-P10 | El, Az, distancia Kharagpur → INSAT 93° E | 63,34°, 164,33°, 36 367 km | 63,3445, 164,3274, 36 366,65 | ≤ 0,007 % | coincide |
| S1-P11 | Doppler al salir por el horizonte (1000 km, 2,65 GHz) | +55 a +60 kHz | +56,17 kHz | dentro del rango | coincide |
| S1-P12 | Δv de inyección en el apogeo de la GTO (13,7° N, Az 102°) | 1,63 km/s | 1,6299 | 0,007 % | coincide |
| S3-P1 | PIRE en contorno −3 dB | 40 dBW | 40 | 0,00 % | coincide |
| S3-P2 | cambio de ganancia DTH (−2 → −9 dB) | ×5 (aumentar) | 5,012 | 0,24 % | coincide |
| S3-P3 | PIRE desde apertura efectiva | 53,5 dBW | 53,50 | 0,01 % | coincide |
| S3-P4 | densidad de ruido del receptor (NF 4 dB) | −202,2 dBW/Hz | −202,2 | 0,01 % | coincide |
| S3-P5 | T con antena y alimentador | 185 K | 185,0 | 0,02 % | coincide |
| S3-P6 | margen de subida | 18,9 dB | 18,89 | 0,05 % | coincide |
| S3-P7 | figura de ruido LNB + receptor | 2,71 (lineal) | 2,708 | 0,08 % | coincide |
| S3-P8 | factor Y, ruido de salida | −60 dBm | −60,67 | 1,12 % | coincide (respuesta gruesa) |
| S3-P9 | diámetro de antena del satélite | 8,2 m | 8,207 | 0,09 % | coincide |
| S4-P2 | ganancia para saturar (SFD) | 50 dB | 50,04 | 0,09 % | coincide |
| S4-P3 | lluvia uniforme hasta 3 km | 7,3 dB | 7,322 | 0,31 % | coincide |
| S4-P4 | G/T por comparación de baliza | 10 dB/K | 10 | 0,00 % | coincide |
| S4-P5 | C/I total | 34 dB | 33,81 | 0,57 % | coincide |
| S4-P6 | SNR GPS con 9 interferentes | −19 dB | −19,47 | 2,45 % | coincide |
| S4-P7 | C/N0 total con IBO 12 dB | 92,5 dBHz | 92,45 | 0,05 % | coincide |
| S5-P1 | ganancia por diversidad (P.618 §2.2.4.2) | 5,84 dB | 5,805 | 0,60 % | coincide |
| S5-P4 | portadoras VSAT en transpondedor linealizado | 19 | 19 | 0 | coincide |
| S5-P7 | atenuación conjunta con diversidad | 4,47 dB | 4,47 | 0,00 % | coincide (resta trivial) |
| S5-P9 | potencia del amplificador vía acoplador de 20 dB | 20 dBW | 20 | 0,00 % | coincide |
| S6-P2 | ganancia de procesado CDMA requerida | 26 dB | 26 | 0,00 % | coincide |
| S6-P3 | ganancia de procesado DS-CDMA | 30 dB | 30 | 0,00 % | coincide |
| S6-P4 | portadoras por transpondedor | 316 | 316 | 0 | coincide |
| S6-P5 | eficiencia de trama TDMA | 95 % | 95,38 % | 0,40 % | coincide |
| S7-P2 | frecuencia libre de IMD hasta orden 5 (3718/3728 MHz) | 3728 MHz | única opción fuera de {3698, 3708, 3738, 3748} | — | coincide |
| S7-P3 | ancho de búsqueda (Doppler ± deriva de relojes, 30 días) | 1120 Hz | 1120,28 | 0,02 % | coincide |
| S7-P4 | IP3 de salida de LNA + mezclador (coherente / no coherente) | 6,4 / 6,9 dBm | 6,485 / 6,966 | 1,33 % / 0,96 % | coincide |
| S7-P5 | instante de transmisión de ráfaga TDMA | 3,5 ms | 3,5 | 0,00 % | coincide |
| S7-P9 | back-off de salida para operación libre de espurios | 22 dB | 21,97 | 0,15 % | coincide |
| S8-P1 | tiempo hasta 128 KB/s tras un RTO (TCP) | 35 s | 35 | 0,00 % | coincide |
| S8-P2 | duración del arranque lento | 3,5 s | 3,5 | 0,00 % | coincide |
| S8-P6 | caudal limitado por ventana de 64 KB (salto de 300 ms) | 0,8533 Mbps | 0,85333 | 0,004 % | coincide |
| S8-P8 | RTT de arranque lento hasta ssthresh | 8 | 8 | 0 | coincide |
| S8-P9 | sesgo de reloj GPS con posición conocida | 0,1 s | 0,1000001 | 0,0001 % | coincide |

Recuento: 52 en alcance (preguntas numéricas de las semanas 1 y 3 a 8) · 42 resueltas y coincidentes ·
0 discrepantes · 0 no soportadas · 10 excluidas. Fuera de alcance: las 10 preguntas numéricas de
la semana 2 (subsistemas: paneles solares, fiabilidad, telemetría, baterías), que no están en el catálogo
A-01…A-07.

S1-P6 era «no soportada» (el motor no admitía los ápsides por suma y diferencia de alturas y el test habría
tenido que resolver el sistema). Desde `ae-satcom-geometry/2` lo resuelve
`ellipse_from_apsis_altitude_sum_and_difference`; el test solo transcribe 30 000, 50 000 y 6400. La suma
(50 000 km) se lee en la imagen completa del enunciado (en la página impresa queda cortada). Mutaciones 6/6;
tres (alturas de los ápsides y la comprobación Δ ≤ S) no las ve el caso oficial, que solo pregunta e y a, y
las matan las propiedades (S, Δ recuperados; contraste con `ellipse_from_semimajor_and_perigee` y con
`apsis_velocity_ratio`) y el dominio.

Excluidas:
- S1-P1 (subida de la temperatura de antena en conjunción solar, 3 GHz, η = 60 %, haz de 4°, aceptada
  227,4 K): no se reconstruye el modelo de temperatura de brillo del Sol que da esa cifra; no se codifica.
- S1-P3 («cuántas veces al día pasa por encima», 1000 km): ⌊86 400/T⌋ = 13 y la tasa relativa a la
  rotación terrestre (12,7 → 13) dan ambas 13; el enunciado no fija el modelo y no se codifica una regla.
- S4-P8 (control de potencia por lluvia, FMT): en la extracción solo se leen dos opciones y no se
  distingue la aceptada.
- S6-P1 (portadoras FDMA con 40 % de actividad vocal): la aceptada (320 = 36 MHz/45 kHz × 0,4) no
  responde a un modelo físico que el motor pueda justificar; no se codifica una regla para un ejercicio.
- S6-P7 (portadoras FDMA con BPSK, roll-off y guarda): opciones incompletas en la extracción.
- S6-P8 (transpondedor compartido equilibrado): enunciado cortado en la extracción.
- S5-P3 (máscara UIT de estación terrena, D/λ = 75, aceptada 32 dB): el enunciado no da el ángulo θ.
  Además, la aceptada (32) no casa con la envolvente 29 − 25·log θ que la propia tarea acepta en S5-P10
  para θ = 1°: no se puede decidir sin θ.
- S5-P10 (envolvente de lóbulos laterales, D/λ ≥ 50, 1°–20°): la respuesta es la fórmula misma
  (29 − 25·log θ); comparar el motor con ella sería circular. `earth_station_sidelobe_envelope_dbi` queda
  **sin caso oficial** (solo dominio y propiedades). Su texto se contrastó después con S.580-6: el límite inferior
  es max(1°, 100λ/D) (corregido; ver `AEROSPACE_VALIDACION_OFICIAL_ITU.md`).
- S7-P8 (dos tonos con relación de amplitud 2:1, relación entre los dos productos de IMD3, aceptada
  18 dB): con la serie de Taylor los productos van como A1²A2 y A1A2², cuya relación es 2 (6 dB). No se
  encuentra un modelo justificable que dé 18 dB: no se codifica una regla para el ejercicio.
- S7-P10 (desfase máximo de llegada tras 45 días, aceptada 0,10648 s): la integración de la deriva
  (½·10⁻⁹·t²) más la incertidumbre de velocidad da ≈ 87,5 ms; no se reconstruye el modelo de la
  aceptada. El enunciado trae además una errata (deriva del receptor «±10¹⁰»).

Las preguntas conceptuales (sin número: S1-P4, S5-P2, P5, P6, P8, entre otras) no entran para esta
validación.

## Ganancia de codificación (A-06), fuente fuera de NPTEL

NPTEL noc17-ec14 no trae ejercicios de ganancia de codificación. El único caso con respuesta publicada que se encontró es
el tutorial de Charan Langton «Link Budgets» (complextoreal.com, © 1998 y 2002, apartado «Coding gain»,
figura 10 y tabla siguiente). Es un tutorial, **no** un examen ni una norma. Enunciado: BER 1E-5, QPSK sin codificar;
los códigos 1 y 2 necesitan 4,4 y 3,4 dB (leídos de sus curvas BER: dato).
`synthesis.coding_gain_db` calcula la Eb/N0 sin codificar invirtiendo la BER exacta de QPSK y resta.

| Caso | Oficial | Motor | Tolerancia | Resultado |
|---|---:|---:|---:|---|
| Eb/N0 sin codificar (QPSK, BER 1E-5) | 9,6 dB | 9,5879 dB | 0,05 dB | coincide |
| Ganancia código 1 | 5,2 dB | 5,1879 dB | 0,05 dB | coincide |
| Ganancia código 2 | 6,2 dB | 6,1879 dB | 0,05 dB | coincide |

En alcance 3, coinciden 3, discrepan 0, no soportados 0. La tolerancia es la mitad de la última cifra publicada.
Hay además un oráculo independiente: inversión en forma cerrada con `erfinv` de mpmath para cuatro BER (≤ 1E-9 dB),
y mutaciones 3/3. Limitación: la curva del código no se calcula (no hay forma cerrada general), así que una
ganancia de codificación de un código concreto sigue dependiendo de esa curva como dato.
`tests/test_aero_ganancia_codificacion.py`.

## Supuestos e interpretaciones del motor

- S3-P4: «noise power density of the receiver» = k·Te con Te = T0(F − 1).
- S3-P6: el «área de apertura» se toma como apertura efectiva (η = 1); no se da eficiencia.
- S4-P6: de 10 satélites visibles, la señal es uno y los otros 9 son interferencia.
- S4-P3: lluvia uniforme hasta la altura de lluvia, sin el factor de reducción de P.618.
- S5-P4: potencias de portadora sumadas linealmente en W, sin back-off ni intermodulación (transpondedor
  «linealizado» según el enunciado).
- S5-P9: acoplador direccional ideal (sin pérdida de inserción).
- S7-P2: solo productos de orden impar dentro de la banda (|m| − |n| = ±1); un tono no se cuenta como
  producto de sí mismo.
- S7-P3: la velocidad nominal (15 km/s) no entra; su Doppler se supone precompensado y solo cuenta la
  incertidumbre (±3 m/s). Derivas de reloj acumuladas linealmente (Hz/Hz/día × días).
- S7-P4: coherente = suma de inversos de los IP3 lineales; no coherente = suma de sus cuadrados.
- S7-P5: el «retardo de un salto» se aplica dos veces (referencia recibida con τ y ráfaga propia con τ).
- S7-P9: SFDR = ⅔(OIP3 − N_out) − SNR con N_out = k(Ta + T0(F − 1))·B·G; back-off desde P1dB.
- Semana 8: 1 KB = 1000 bytes (con 1024, S8-P8 daría 9 RTT y no 8). TCP Reno/Tahoe idealizado: tras un RTO,
  ssthresh = cwnd/2 y cwnd = 1 segmento; arranque lento duplicando por RTT y evitación de congestión
  +1 segmento por RTT; sin pérdidas ni retardo de transmisión. S8-P6: RTT = 2 × salto de 300 ms.
- Semana 1: dos cuerpos, Tierra esférica de 6378 km (instrucción ii de la tarea), μ = 398 600,4418 km³/s²,
  día sidéreo 86 164,0905 s. S1-P8: GEO con el radio del motor (42 164,17 km), elevación mínima 0°. S1-P11:
  sin rotación terrestre, estación en el plano orbital. S1-P12: lanzamiento directo, cos i = cos φ·sin Az y un
  solo impulso combinado en el apogeo; la longitud del enunciado no interviene.
- S8-P9: con la posición del receptor dada, el sesgo es la media de τ − distancia/c (no se resuelve la
  posición: los cuatro satélites son coplanares y el enunciado la da).

## Mutaciones

6/6 detectadas (pérdida de alimentador, n − 1 interferentes, OBO = IBO, Te del factor Y, redondeo de
portadoras, eficiencia en el diámetro). Semana 5: 4/4 más (redondeo de portadoras VSAT, signo del
acoplador, signo de la atenuación conjunta, constante 29 → 32 de la envolvente; esta última solo la detecta
el test de propiedades, no un caso oficial). Semana 7: 7/7 (signo de la IMD, G₁ en la cascada, raíz
del caso no coherente, 2τ → τ, factor 2 del ancho de búsqueda, ⅔ → ½ del SFDR y Te = T0·F). La última
sobrevivía al caso oficial (22 dB al 5 % no distingue 21,4 de 22,0) y la mata una segunda transcripción
en float de N_out y del SFDR. Semana 8: 6/6 (ssthresh sin dividir entre 2, pendiente lineal, condición
de parada del arranque lento, RTT = un salto, KB = 1024 y sesgo sin restar la distancia). La de KB = 1024
sobrevivía a S8-P6 (2,4 % dentro del 5 %) y la mata un test que fija la convención. Semana 1: 10/10
(radios frente a altitudes, día sidéreo = 86 400 s, signo de la deriva, arco, 2a − rp, R/r en la
elevación, signo del coseno del acimut, componente radial del Doppler, sin acimut en la inclinación y sin
cos i en Δv). La de la inclinación sobrevivía a S1-P12 (4,9 %) y la mata una segunda transcripción en float.
Los ángulos GEO se comparan además con el motor vectorial `orbital.ground.look_angles` (5 estaciones,
≤ 1E-20°). La del factor Y sobrevivía a los casos oficiales (respuesta
−60/−100 dBm demasiado gruesa) y la mata la identidad salida(T1) − salida(T2) = N1 − N2.

## Diagramas (A-07)

S3-P1 y S3-P6 se montan también como diagramas de bloques (`satcom/link_diagram.py`) y dan la opción
aceptada; el SVG lleva una caja por bloque con su id y nivel (`tests/test_aero_diagrama_enlace.py`). No
cuentan como casos nuevos: son los mismos ejercicios por otro camino.

`ae-link-diagram/2` añade la cadena receptora (alimentador con ruido (L − 1)·T_f, amplificador LNA/LNB,
receptor por T o NF) con T_sys por Friis, y diagramas solo de ruido. S3-P5 (T_sys = 185 K) y S3-P7
(F = 2,71) montados como diagrama dan la opción aceptada; mismos ejercicios, no casos nuevos. Mutaciones
6/6: dos (división por la ganancia previa y F con T_a incluida) no las ven los casos oficiales (en ambos la
primera etapa tiene g = 1 y en S3-P7 T_a = 0) y las mata una segunda transcripción en float de una cadena
de tres etapas.

`ae-link-diagram/3` añade el transpondedor transparente: un diagrama de subida que acaba en `transponder` (SFD, relación OBO/IBO, PIRE de saturación) y otro de bajada; IBO = SFD − Φ o dado, C/N0 total por suma de inversos. S4-P7 montado así da la opción aceptada (92,5 dBHz) y coincide con `link_problems.transponder_total_cn0_dbhz` a 1E-30; mismo ejercicio, no caso nuevo. Mutaciones 6/6: la del área efectiva isótropa λ²/4π no la ve S4-P7 (su subida usa IBO dado) y la mata una segunda transcripción con el IBO calculado desde el flujo.

## Lo que no prueba

41 ejercicios de opción múltiple validan esas 41 combinaciones de datos a la resolución de las
opciones; no prueban la corrección general del balance de enlace ni de la capa física.
