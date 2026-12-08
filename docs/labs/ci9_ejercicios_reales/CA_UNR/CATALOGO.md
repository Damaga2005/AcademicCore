# Catálogo · Circuitos Analógicos (CA) · UNR-FCEIA y prácticas afines

Fecha: 2026-12-07 · Colección: CA_UNR · Subagente del proyecto AcademicCore (Circuits).

Fuentes, todas en C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf:

| Id | Documento | Contenido |
|---|---|---|
| 24 | 24_CA_ehu_ampop.pdf | Problemas de AO con resolución tipo test (EHU) |
| 25 | 25_CA_fceia_filtros.pdf | Práctica propuesta de filtros activos (UNR-FCEIA) |
| 26 | 26_CA_fceia_realim.pdf | Problemas resueltos de amplificadores realimentados (UNR-FCEIA) |
| 27 | 27_CA_fceia_oscil.pdf | Práctica resuelta de osciladores senoidales (UNR-FCEIA) |
| 28 | 28_CA_fceia_AO.pdf | Práctica propuesta de aplicación de AO (UNR-FCEIA) |
| 29 | 29_CA_uvigo_Tema6.pdf | Transparencias de teoría de respuesta en frecuencia (UVigo) |
| 30 | 30_CA_uca_AO.pdf | Práctica de laboratorio de AO (UCA) |

## Cómo se invoca el motor

Las dos únicas llamadas al motor de esta colección usan solo la API pública:

```python
from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.ac import solve_ac

circuito = Circuit.from_netlist(open("redes/<id>.net", encoding="utf-8").read())
sol = solve_ac(circuito, "<f> Hz")
V = {nv.node: nv.phasor for nv in sol.node_voltages}
T = V[<salida>] / V[<entrada>]
```

Los netlists se guardan en formato SPICE propio del dominio (`[engcircuit/8.0]`) en `redes/`.
Para el lazo abierto de un oscilador se excita la entrada del amplificador con `V1` y se mide
la salida de la red de realimentación: `T(jω) = V(salida)/V(entrada)`.

## Casos

### CA-UNR-01
- Fuente: 24_CA_ehu_ampop.pdf, pág. 1-2, ejercicio D.1 (cuestiones 1-15)
- Enunciado: Astable con dos AO ideales (alimentados a ±16 V) y un interruptor que se abre en t=0; Vi es una cuadrada de ±4 V a 50 Hz. Se pregunta la forma y los valores de vA, vB y vO en distintos instantes del primer periodo.
- Datos: AO ideales; ±16 V; Vi cuadrada ±4 V, 50 Hz; t=0 con Vi=+4 V.
- Se pide: forma de onda y valores de vA, vB, vO (15 cuestiones de opción múltiple).
- Respuesta oficial: no consta en el documento (es un test sin clave de respuestas).
- Netlist (transcrito): no aplica (circuito solo en figura y sin solución oficial).
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: no hay respuesta oficial que contrastar; además el circuito está solo en una figura rasterizada.

### CA-UNR-02
- Fuente: 24_CA_ehu_ampop.pdf, pág. 2-3, ejercicio D.2 (cuestiones 1-15)
- Enunciado: Circuito con varios AO ideales (±10 V), condensadores descargados en t=0 y Vinput cuadrada de ±1 V, periodo 2 ms, que en t=0 pasa de −1 V a +1 V. Se pregunta por Va, Vb y Voutput.
- Datos: AO ideales; ±10 V; Vinput ±1 V cuadrada, T=2 ms.
- Se pide: forma y valores de Va, Vb, Voutput (15 cuestiones).
- Respuesta oficial: no consta (test sin clave).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin clave de respuestas; circuito solo en figura.

### CA-UNR-03
- Fuente: 24_CA_ehu_ampop.pdf, pág. 5, ejercicio D.4 (cuestiones 1-5)
- Enunciado: AO alimentado a ±10 V con diodo ideal en la realimentación (rectificador de precisión con AO). Calcular vo para vi = −1,25 V, −3,75 V y 10 V, y las curvas de transferencia con el diodo conduciendo y sin conducir.
- Datos: AO ideal ±10 V; diodo ideal; vi = −1,25 V / −3,75 V / 10 V.
- Se pide: vo y las dos curvas de transferencia.
- Respuesta oficial: no consta (opciones múltiples sin marcar).
- Netlist (transcrito): no aplica (topología solo en figura).
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin respuesta oficial; el circuito no se puede transcribir de la figura.

### CA-UNR-04
- Fuente: 24_CA_ehu_ampop.pdf, pág. 8, ejercicio D.7 (cuestiones 1-4)
- Enunciado: Disparador de Schmitt con AO montado en el laboratorio; se muestra una pantalla de osciloscopio y se pregunta amplitud y frecuencia de la entrada y tensiones de conmutación superior e inferior.
- Datos: formas de onda de la pantalla (figura); AO ideal.
- Se pide: amplitud y frecuencia de entrada; umbrales de conmutación.
- Respuesta oficial: no consta (test sin clave).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin clave; los datos vienen de una captura de osciloscopio rasterizada.

### CA-UNR-05
- Fuente: 25_CA_fceia_filtros.pdf, pág. 2, Problema 2
- Enunciado: Filtro con AO (MFB) con R = 10 kΩ, C1 = 33 nF, C2 = 10 nF, K = 1. Se pide el tipo de filtro, la función transferencia normalizada, Q y ω0, y sintetizarlo con MF10 y AF100.
- Datos: R = 10 kΩ, C1 = 33 nF, C2 = 10 nF, K = 1.
- Se pide: tipo, H(s) normalizada, Q, ω0 y síntesis.
- Respuesta oficial: no consta en el documento (práctica propuesta, sin solución).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin respuesta oficial; el circuito está solo en figura.

### CA-UNR-06
- Fuente: 25_CA_fceia_filtros.pdf, pág. 4, Problema 7
- Enunciado: Sintetizar con AF100 un filtro de Chebyshev: Amáx = 0,5 dB, Amín = 30 dB, fp1 = 8612 Hz, fa1 = 6466 Hz, fp2 = 11612 Hz, fa2 = 15466 Hz.
- Datos: los de la plantilla.
- Se pide: diseño del filtro.
- Respuesta oficial: no consta (es una tarea de diseño sin resultado publicado).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: diseño abierto sin respuesta oficial que contrastar.

### CA-UNR-07
- Fuente: 26_CA_fceia_realim.pdf, pág. 3-8, Problema 1
- Enunciado: Calcular ganancia de tensión, resistencia de entrada y de salida del amplificador realimentado de la figura 1.1 (Q 2N4124, Vcc = +15 V, Rs = 10 kΩ, R = 39 kΩ de colector a base, Rc = 4,7 kΩ, RL = 10 kΩ, Co = 10 µF).
- Datos: Vcc = +15 V; Rs = 10 kΩ; R = 39 kΩ; Rc = 4,7 kΩ; RL = 10 kΩ; Co = 10 µF; Q = 2N4124.
- Se pide: Av = vo/vs, Zi, Zo.
- Respuesta oficial: método sistemático (hie = 2 kΩ a Ic ≈ 2 mA; hre y hoe despreciados): az = −283,9 kΩ, z1 = 1,6 kΩ, z2 = 2,96 kΩ, Av = −3,42, Z1 = 193,25 Ω, Z2 = 357,5 Ω, Zi = 197 Ω, Zo = 370,8 Ω. Simulación SPICE: V(VO)/V_Vs = −3,567; resistencia de entrada en V_Vs = 1,017E+04 Ω; en la base = 1,663E+02 Ω; resistencia de salida = 2,105E+02 Ω.
- Netlist (transcrito): no aplica; el enunciado no da los parámetros de pequeña señal del transistor (hfe no aparece) ni el modelo SPICE del 2N4124, y el circuito está solo en figura.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: no soportado
- Motivo/nota: el motor no puede producir la magnitud a partir del enunciado; además la propia solución mezcla un cálculo aproximado (hie supuesto, hre/hoe despreciados) con una verificación SPICE con un modelo que no está en el documento. Aportar hfe sería un caso parcial, no resuelto por el motor.

### CA-UNR-08
- Fuente: 26_CA_fceia_realim.pdf, pág. 9-14, Problema 2
- Enunciado: Calcular la ganancia de tensión y la impedancia de entrada del amplificador para transductor piezoeléctrico (AO LF155; R1 = 11 MΩ, R2 = 11 MΩ, R3 = 22 MΩ, C1 = 10 µF, C2 = 0,01 µF; rd = 1E12 Ω, ao = 50k a 200k).
- Datos: los anteriores.
- Se pide: Av y Zi.
- Respuesta oficial: Av ≈ 1 y Zimin = 5,5E11 Ω (el texto usa un valor de ao dentro del rango; la simulación SPICE da V(VO)/V_vi = 1,000E+00, Rin = 1,823E+12 Ω y Rout = 2,396E−04 Ω).
- Netlist (transcrito): no aplica; la topología está solo en figura y el valor numérico oficial depende de un ao elegido que el enunciado no fija.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: no soportado
- Motivo/nota: falta la topología transcribible y el ao concreto; el LF155 no está en la tabla de AO contrastados del dominio. Habría que aportar datos de la solución para intentarlo (parcial).

### CA-UNR-09
- Fuente: 27_CA_fceia_oscil.pdf, pág. 6-8, Problema 1, apartado b (oscilador seno-coseno)
- Enunciado: Oscilador formado por un integrador (R3, C3, AO2) y un pasabajos Sallen-Key de 2.º orden (C1, R1, C2, R6, AO1), tomado del manual de AO de National. Se analiza la condición de oscilación y la frecuencia.
- Datos: C1 = 47 pF; C2 = 200 pF; C3 = 100 pF; R1 = 100 kΩ; R3 = 100 kΩ; R5 = 2 kΩ; R6 = 220 kΩ; VZ1 = VZ2 = 8,2 V; VCC = 12 V.
- Se pide: frecuencia de oscilación f0 (y condición de ganancia).
- Respuesta oficial: f0 = 1/(2π·√(R1·C1·R6·C2)) = 11,067 kHz (la simulación ICAPS da ≈ 11 kHz).
- Netlist (transcrito): redes/CA-UNR-09_sallen_key_oscilador.net
- Llamada al motor:
  `from academic_core.domain.circuits.ac import solve_ac`; `solve_ac(Circuit.from_netlist(texto), "11067.38108734039827655218812 Hz")`; `T = V(o2)/V(in)` (lazo abierto: se excita la entrada del Sallen-Key y se mide la salida del integrador).
- Respuesta del motor: |T| = 0,3231243, fase(T) = 8,24E−05 ° ≈ 0 (a 11 067 Hz: 9,7E−04 °).
- Tolerancia: la comprobación es en el valor oficial de f0; se admite 0,01° de fase (el residuo es el redondeo de 11,067 kHz: el valor exacto de la fórmula es 11 067,38 Hz). No se comprueba |T| = 1 porque la red de ganancia del Sallen-Key no está transcrita en el documento (solo se lista R5 = 2 kΩ) y R3 es precisamente el ajuste de ganancia que la solución deja abierto; la fase cero no depende de esa ganancia.
- Estado: coincide
- Motivo/nota: el motor resuelve el lazo completo con AO ideales (seguidor en AO1 e integrador en AO2) y a la f0 oficial la fase del lazo es cero, que es la condición de oscilación. Es una comprobación puntual en la f0 oficial, no una búsqueda independiente de la f0.

### CA-UNR-10
- Fuente: 27_CA_fceia_oscil.pdf, pág. 10-13, Problema 2
- Enunciado: Estudiar si el circuito de la figura 12 (amplificador de ganancia A, R, L, C1 y C2) oscila y hallar f0 y la ganancia A del amplificador.
- Datos: topología de las figuras 12-14; ejemplo numérico del documento: C2 = 22 nF, C1 = 2,2 nF, L = 11,5 mH, R = 10 kΩ.
- Se pide: si oscila; f0 y A.
- Respuesta oficial: oscila; ω0 = 1/√(L·C2) y la condición de ganancia es A > C2/C1 (el límite es A = C2/C1). En el ejemplo numérico: f0 ≈ 10 kHz y, con C1 = 2,2 nF, A > 10.
- Netlist (transcrito): redes/CA-UNR-10_oscilador_lc.net
- Llamada al motor:
  `from academic_core.domain.circuits.ac import solve_ac`; `solve_ac(Circuit.from_netlist(texto), "10005.98554277148394017134694 Hz")`; `T = V(n3)/V(in)` (lazo abierto: se excita la entrada del amplificador y se mide la tensión en C2).
- Respuesta del motor: T = 1,0000000000000000000000000000494 − j3,57E−29; |T| = 1 y fase = −2,05E−27 °. Con el amplificador A = 9,9: |T| = 0,99; con A = 10,1: |T| = 1,01. A 9 kHz la fase es 0,863° y a 11 kHz −0,803° (f0 es el cruce por cero).
- Tolerancia: exacta (Decimal): 1E−20 en módulo y en fase.
- Estado: coincide
- Motivo/nota: el motor reproduce a la vez la frecuencia oficial ω0 = 1/√(L·C2) (fase cero) y la condición de ganancia A = C2/C1 = 10 (|T| = 1). El netlist se transcribió de las figuras 13-14 y de las ecuaciones del texto (R en paralelo con L-C2 serie, C1 entre salida del amplificador y R, realimentación desde C2).

### CA-UNR-11
- Fuente: 28_CA_fceia_AO.pdf, pág. 2, ejercicio Id-1
- Enunciado: Encontrar Vo en función de las entradas para cinco circuitos lineales básicos con AO ideal (a-e) e indicar el nombre de cada uno.
- Datos: AO ideal; circuitos en figura.
- Se pide: expresión de Vo e identificación del montaje.
- Respuesta oficial: no consta (práctica propuesta).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin respuesta oficial; circuitos solo en figura.

### CA-UNR-12
- Fuente: 28_CA_fceia_AO.pdf, pág. 5, ejercicio Id-8
- Enunciado: Calcular la tensión en todos los nudos del circuito para a) Vi = 5 V y b) Vi = −7 V.
- Datos: Vi = 5 V y Vi = −7 V; AO ideal.
- Se pide: tensiones nodales.
- Respuesta oficial: no consta (práctica propuesta).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: sin respuesta oficial; circuito solo en figura.

### CA-UNR-13
- Fuente: 29_CA_uvigo_Tema6.pdf, pág. 1-36
- Enunciado: Transparencias de teoría «Respuesta en frecuencia de amplificadores»: modelos en π del BJT y del MOSFET, diagramas de Bode, Miller y análisis de la ganancia de corriente del emisor común.
- Datos: no aplica.
- Se pide: no hay ejercicios.
- Respuesta oficial: no aplica.
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: material de teoría; no contiene ejercicios con respuesta oficial.

### CA-UNR-14
- Fuente: 30_CA_uca_AO.pdf, pág. 5, apartado 2 (amplificador inversor)
- Enunciado: Práctica de laboratorio: montar el inversor con el 741 y completar la tabla Vs para Ve = 0,2 a 1,0 V con R2 = 1k2, 2k2, 3k3 y 10k. Se pide «Resuelva» la relación Vs/Ve antes del montaje.
- Datos: AO 741; R1, R2 de la colección; Ve de 0,2 a 1,0 V.
- Se pide: expresión Vs = f(Ve) y tabla de medidas.
- Respuesta oficial: no consta (la hoja de evaluación está en blanco).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: práctica de laboratorio sin solución oficial publicada.

### CA-UNR-15
- Fuente: 30_CA_uca_AO.pdf, pág. 7, apartado 4 (sumador inversor)
- Enunciado: Práctica de laboratorio: montar un sumador inversor con dos entradas Ve1 y Ve2 y completar la tabla; se pide simplificar Vs(Ve1, Ve2) para R1 = R2 = R3.
- Datos: R1 = R2 = R3; Ve1 = 5 V fijo; Ve2 de 0 a 5 V.
- Se pide: expresión de Vs y tabla de medidas.
- Respuesta oficial: no consta (hoja de respuestas en blanco).
- Netlist (transcrito): no aplica.
- Llamada al motor: no se llama.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: excluido
- Motivo/nota: práctica de laboratorio sin solución oficial publicada.
