# AerospaceLab — validación oficial de enlace, ruido y acceso múltiple (NPTEL)

Regla 11 de `AGENTS.md`. Motor: `src/academic_core/domain/circuits/satcom/link_problems.py`
(`ae-link-problems/1`), sobre las primitivas de `satcom` (λ = c/f, k exacta, G = 4πA/λ², Friis).
Test: `tests/test_aero_enlace_nptel.py`.

## Fuente

NPTEL, curso «Satellite Communication», ejecución noc17-ec14 (código de curso 117105131), tareas
semanales de 2017. Cada PDF es la página de la tarea con la «Accepted Answer» oficial.

| Fichero | URL | SHA-256 |
|---|---|---|
| Semana 3 | `archive.nptel.ac.in/content/storage2/courses/downloads_new/117105131/noc17-ec14_Week_03_Assignment_01.pdf` | `d6551851d328b415b3304f4a50a50437bc1cb0db101a416dc3dc428a71649ddb` |
| Semana 4 | `.../noc17-ec14_Week_04_Assignment_01.pdf` | `4ad22a64a2f620c0bd3ec11274b3c3053aa1b17c2e1bea250ca0fc3ae58ed9cb` |
| Semana 6 | `.../noc17-ec14_Week_06_Assignment_01.pdf` | `4c5575a1b5a53bbd84a3ce2c6d1e20c502244da180d55c481702eb8870b7e26a` |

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
| S6-P2 | ganancia de procesado CDMA requerida | 26 dB | 26 | 0,00 % | coincide |
| S6-P3 | ganancia de procesado DS-CDMA | 30 dB | 30 | 0,00 % | coincide |
| S6-P4 | portadoras por transpondedor | 316 | 316 | 0 | coincide |
| S6-P5 | eficiencia de trama TDMA | 95 % | 95,38 % | 0,40 % | coincide |

Recuento: 23 en alcance (preguntas numéricas de las semanas 3, 4 y 6) · 19 resueltas y coincidentes ·
0 discrepantes · 0 no soportadas · 4 excluidas.

Excluidas:
- S4-P8 (control de potencia por lluvia, FMT): en la extracción solo se leen dos opciones y no se
  distingue la aceptada.
- S6-P1 (portadoras FDMA con 40 % de actividad vocal): la aceptada (320 = 36 MHz/45 kHz × 0,4) no
  responde a un modelo físico que el motor pueda justificar; no se codifica una regla para un ejercicio.
- S6-P7 (portadoras FDMA con BPSK, roll-off y guarda): opciones incompletas en la extracción.
- S6-P8 (transpondedor compartido equilibrado): enunciado cortado en la extracción.

Las preguntas conceptuales (sin número) y las semanas 1-2, 5, 7 y 8 no se han revisado para esta
validación.

## Supuestos e interpretaciones del motor

- S3-P4: «noise power density of the receiver» = k·Te con Te = T0(F − 1).
- S3-P6: el «área de apertura» se toma como apertura efectiva (η = 1); no se da eficiencia.
- S4-P6: de 10 satélites visibles, la señal es uno y los otros 9 son interferencia.
- S4-P3: lluvia uniforme hasta la altura de lluvia, sin el factor de reducción de P.618.

## Mutaciones

6/6 detectadas (pérdida de alimentador, n − 1 interferentes, OBO = IBO, Te del factor Y, redondeo de
portadoras, eficiencia en el diámetro). La del factor Y sobrevivía a los casos oficiales (respuesta
−60/−100 dBm demasiado gruesa) y la mata la identidad salida(T1) − salida(T2) = N1 − N2.

## Diagramas (A-07)

S3-P1 y S3-P6 se montan también como diagramas de bloques (`satcom/link_diagram.py`) y dan la opción
aceptada; el SVG lleva una caja por bloque con su id y nivel (`tests/test_aero_diagrama_enlace.py`). No
cuentan como casos nuevos: son los mismos ejercicios por otro camino.

## Lo que no prueba

19 ejercicios de opción múltiple validan esas 19 combinaciones de datos a la resolución de las
opciones; no prueban la corrección general del balance de enlace ni de la capa física.
