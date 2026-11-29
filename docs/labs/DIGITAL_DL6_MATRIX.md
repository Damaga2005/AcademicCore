# Diseño Digital, fase DL-6 (calculadoras): matriz de trazabilidad

Fecha: 2026-11-29. Rama: `claude/determined-goldberg-40feca`.
Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Todas las de §10 con pasos y verificación
cruzada; pestaña e historial. Cubre R8». Requisitos de §10: entrada con validación estricta,
**pasos**, **exactitud** (enteros/`Fraction`, nunca `float` salvo IEEE 754 explícito),
copiar/exportar y **verificación por método alternativo**.

**Estado: DL-6 hecha en su alcance, no certificada (sin CI de GitHub).** Código en
`src/academic_core/domain/digital/calc/` (funciones puras, sin `float`: lo vigila
`test_paquete_digital_puro_y_sin_float`), fachada `application/digital_calc.py` y pestaña
«Calculadoras» (`ui/digital_calc_view.py`). Cada resultado lleva un sello: `✔ Verificado
(método)` si el segundo camino coincide, `✘ Discrepa` si no; ninguno se presenta como
verificado sin segundo camino.

## 1. Comprobaciones (local, Linux, Python 3.13, PySide6 offscreen; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl6_numeros.py tests/test_dl6_codigos.py tests/test_dl6_ieee754.py tests/test_dl6_varias.py -q -p no:cacheprovider` | 93 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl6_ui_calculadoras.py -q -p no:cacheprovider` | 4 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 149 passed, 1 xfailed (W17-P10-C) |
| `ruff check` sobre los ficheros nuevos | sin hallazgos (quedan 5 avisos antiguos de `logic_analyzer.py`) |
| Mutaciones manuales | 17 de 18 detectadas; la restante es equivalente (§3) |
| Regresión dirigida, 64 ficheros (DL-0 a DL-6, F8-Q, E0, arquitectura, lienzo, tema, UX/UI; `-n 4`, offscreen) | **2380 passed, 1 xfailed, 0 failed** |

## 2. Matriz (una fila por calculadora de §10)

| Id | Calculadora (§10) | Implementación | Segundo camino en el resultado | Pruebas (oráculo independiente) | Regla 11 | Estado |
|---|---|---|---|---|---|---|
| DL6-01 | Conversor de bases 2–36 con fracción, división y multiplicación sucesivas, agrupación 3/4 | `calc/bases.convertir`, `leer` | releer el resultado; parte entera por `mathlab.bases` | `Fraction`, `int(x, base)`; 400 conversiones aleatorias | T01-P4C-BIN | hecho; periodo exacto `0.0(0011)`; truncado con cota declarada |
| DL6-02 | Aritmética en cualquier base con acarreos | `bases.aritmetica` | aritmética entera | 600 × 4 operaciones aleatorias | — | hecho; división truncada hacia cero |
| DL6-03 | SM, C1, C2, exceso K; rango; ida y vuelta; extensión de signo | `calc/enteros` | decodificar el patrón; pesos posicionales | **todos los patrones** de 2 a 8 bits en las 5 representaciones | T01-P4B, P4C; W17 2A–C, H, J | hecho; avisa de −0 en SM y C1 |
| DL6-04 | Suma/resta en C2 bit a bit con C/V/N/Z y regla del desbordamiento | `enteros.suma_c2` | aritmética módulo 2^n y rango | **todas las parejas** de 2 a 6 bits, suma y resta | T01-P4D-1..6; W17 2E–G, I, K | hecho; convenio de C en la resta declarado (ARM/MIPS) |
| DL6-05 | Bits necesarios | `enteros.bits_necesarios` | `int.bit_length` | −300…300 | W17 2D | hecho |
| DL6-06 | Suma-desplazamiento; Booth radix-2 y radix-4 | `calc/multiplicacion` | producto entero | **todas las parejas** de 2 a 6 bits | — | hecho. **Defecto encontrado por la propia autocomprobación**: Booth radix-2 con M = −2^(n−1) desbordaba el registro A de n bits (−M no cabe); A tiene ahora n + 1 bits |
| DL6-07 | División restauradora y no restauradora | `multiplicacion.division` | `divmod` | **todas las parejas** de 2 a 6 bits | — | hecho (sin signo) |
| DL6-08 | Gray: binario↔Gray, lista reflejada | `calc/codigos` | g = b ⊕ (b >> 1); vecinas a distancia 1 | **todos los valores** hasta 10 bits | — | hecho |
| DL6-09 | BCD 8421, Aiken, exceso 3, 2-de-5; suma con +6 | `codigos.bcd`, `suma_bcd` | pesos de cada grupo; suma entera | 500 sumas; las 10 cifras en los 4 códigos; Aiken autocomplementario | T01-P5D (2-de-5) | hecho; 2-de-5 con pesos 7-4-2-1-0 (la tabla de 6.004 es el mismo código leído al revés) |
| DL6-10 | Paridad par/impar y bidimensional | `codigos.paridad`, `paridad_2d` | `mathlab.codigos.paridad`; el bloque corregido cumple todo | **todo error simple** corregido y **todo doble** detectado con esquina (3 configuraciones × 40 bloques) | T01-P5A, P5B-1..4; W17 4H–K | hecho |
| DL6-11 | Hamming (n,k) general, (7,4) y SECDED; síndrome | `codigos.hamming_*`, `posicion_por_fallos` | síndrome H·r de `mathlab.codigos.sindrome` | **todo error simple** corregido (k = 1…16) y **todo doble** detectado en SECDED | T01-P6B | hecho |
| DL6-12 | Distancia de Hamming y capacidad de un código | `codigos.distancia`, `codigo` | unos de a ⊕ b | 300 pares aleatorios | W17 4A–G | hecho; lista las palabras con un error no corregibles |
| DL6-13 | CRC: polinomio elegido, LFSR paso a paso, comprobación | `codigos.crc` (+ catálogo CRC-8, CRC-16/ARC, CRC-16/CCITT-FALSE, CRC-32) | división larga mod 2; `mathlab.codigos.crc` sin valor inicial | `binascii.crc32` y `crc_hqx` en 200 mensajes; valores «check» del catálogo; trama con resto 0 | — | hecho |
| DL6-14 | Checksum | `codigos.checksum` | `mathlab.codigos.checksum16` | cabecera IPv4 de ejemplo (0xB861) | — | hecho (de Internet, 16 bits) |
| DL6-15 | Coma fija Qm.n, saturación/envoltura, redondeos, error de cuantización | `calc/varias.coma_fija` | decodificar y cota del error | **todos los múltiplos de 1/64** en [−5, 5], 4 redondeos × con/sin signo × 2 desbordamientos | — | hecho; m sin el signo (convenio TI) |
| DL6-16 | IEEE 754 half/single/double/bfloat16 (y quad): descomposición, especiales, conversión exacta con `Fraction`, suma/producto con redondeo y error relativo | `calc/ieee754` | propiedad del redondeo mirando los representables vecinos; volver a codificar | **los 65 536 patrones** half y bfloat16 frente a `numpy`/`struct`; 3000 patrones single y double; 1500 decimales por formato frente a `struct`; 2500 × 4 operaciones double frente a Python y 2500 × 3 single frente a `numpy.float32`; los 5 modos | — | hecho. El motor no usa `float`; `struct`/`numpy` solo en las pruebas. Codificar half/single desde un decimal se compara con la máquina solo cuando el decimal es un double exacto (evitar el doble redondeo del oráculo); el resto, por la propiedad del redondeo |
| DL6-17 | Códigos de línea NRZ, NRZ-L, NRZ-I, RZ, Manchester, Manchester diferencial, AMI | `calc/lineas.codificar_linea` | decodificar los niveles | 50 secuencias × 7 códigos × 2 convenios; transición a mitad de bit; alternancia AMI | — | hecho; la forma de onda se da como niveles por medio bit (la vista la muestra como texto, no dibujada) |
| DL6-18 | ASCII/Unicode ↔ binario/hex/decimal con bytes UTF-8 | `lineas.texto_a_bytes`, `bytes_a_texto` | códec UTF-8 de Python | 7 textos (1 a 4 bytes) y 7 secuencias mal formadas rechazadas | — | hecho |
| DL6-19 | Tamaños y rangos; memoria; dimensionado | `varias.tamanos`, `memoria`, `dimensionado` | 2^n valores; 2^(l−1) < palabras ≤ 2^l | 1…2000 palabras; 1…300 estados | T01-P4A | hecho; kB y KiB |
| DL6-20 | Lógica proposicional | `varias.logica` | tabla de `mathlab.discreta.tabla_verdad` (otro lector y otro evaluador) | 60 fórmulas aleatorias | — | hecho; si la fórmula usa XOR o la comilla, sin segundo camino (se dice) |
| DL6-21 | Costes y retardos | `varias.costes`, `retardo` (sobre el circuito del editor) | entradas = cables a puertas; camino crítico por búsqueda exhaustiva | sumador de 4 bits: 20 puertas, 168 transistores estimados, camino 9 (y 19 con retardos por tipo) | — | hecho; transistores = estimación de libro declarada |
| DL6-22 | Temporización de reloj y bus | `varias.reloj`, `frecuencia_maxima`, `ancho_de_banda` | f·T = 1 | casos con unidades y holgura de hold negativa | — | hecho; **sin caso oficial** |
| DL6-23 | Convertidor de expresión SOP↔POS, Σm↔ΠM, NAND/NOR | `varias.convertir_expresion` (DL-0/DL-2) | tabla de verdad del resultado | 6 destinos | (DL-0/DL-2) | hecho |
| DL6-24 | Pestaña común con historial, copiar y enviar al circuito o al álgebra | `application/digital_calc` (34 calculadoras declarativas), `ui/digital_calc_view` | — | `tests/test_dl6_ui_calculadoras.py` (todas con sus valores por defecto quedan verificadas; integración en Lógica digital) | — | hecho; enviar bits crea una entrada con ese patrón en el editor |
| DL6-25 | Regla 11 | calculadoras públicas | — | `test_dl6_calculadoras_frente_a_las_respuestas_oficiales` (43) | 20 del tutorial 1 de 2009 + 23 de la hoja L01 de 2017: **coinciden todos** | catálogo: 119 en el alcance, 118 coinciden, 1 discrepa (W17-P10-C, sin cambios) |

**Reparto con `MATH_LAB`.** Se reutilizan sin duplicar `mathlab.bases` (parte entera),
`mathlab.codigos` (paridad, síndrome, CRC, checksum) y `mathlab.discreta` (lógica), como
segundo camino. **Solape declarado**: `MATH_LAB` ya tiene `mathlab/ieee754.py` (con `float` y
`struct`); §10 asigna IEEE 754 a este laboratorio y pide exactitud con `Fraction`, así que aquí
hay una implementación propia y exacta. No se ha tocado la de `MATH_LAB` (otro laboratorio);
unificar ambas queda como decisión pendiente.

## 3. Mutaciones

Script temporal no versionado; cada mutación se aplica, se ejecutan las cinco pruebas de DL-6
y se restaura.

| Mutación | Detectada |
|---|---|
| Bases: el periodo empieza una cifra tarde | sí |
| Bases: el acarreo no pasa a la columna siguiente | sí |
| C2: sin sumar 1 al complementar | sí |
| C2: V = acarreo de salida | sí |
| Booth: el par 01 resta en vez de sumar | sí |
| División no restauradora sin corrección final | sí |
| Gray → binario con el bit de Gray anterior | sí |
| BCD: corrige solo por encima de 10 | sí |
| Paridad 2D: ignora la paridad impar | sí |
| Hamming: la paridad cubre también su propia posición | **no: equivalente** (al calcular pᵢ su posición aún vale 0) |
| CRC: la realimentación ignora el bit de entrada | sí |
| IEEE 754: empates al impar | sí |
| IEEE 754: subnormales sin exponente fijo | sí |
| Coma fija: «truncar» redondea | sí |
| Manchester IEEE al revés | sí |
| UTF-8: plantilla de 3 bytes mal desplazada | sí |
| Memoria: una línea de más en potencias de 2 | sí |
| Camino crítico: el más rápido | sí |

## 4. Lo que no está demostrado

- Casos oficiales de IEEE 754, coma fija, BCD, Gray, CRC, Booth, división, códigos de línea y
  temporización: **no hay** en las fuentes usadas; esas calculadoras se validan solo con
  oráculos internos (`struct`, `numpy`, `binascii`, códec UTF-8, aritmética entera).
- IEEE 754: no se modela la propagación de la carga de un NaN de entrada (el resultado es el
  NaN canónico); la «pequeñez» del underflow se detecta antes de redondear (convenio elegido).
- Los códigos de línea se muestran como niveles en texto, no dibujados como forma de onda.
- La pestaña solo se ha probado offscreen; los diálogos no aplican (no hay).
- Sin CI ni suite completa.
