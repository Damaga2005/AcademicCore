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
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -q -p no:cacheprovider -rx` | 167 passed, 1 xfailed (W17-P10-C) (cierre) |
| `PYTHONPATH=src python -m pytest tests/test_dl6_ieee754.py -q -p no:cacheprovider` (cierre) | 18 passed |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl6_ui_calculadoras.py -q -p no:cacheprovider` (cierre) | 5 passed |
| `ruff check` sobre los ficheros nuevos | sin hallazgos (quedan 5 avisos antiguos de `logic_analyzer.py`) |
| Mutaciones manuales | 17 de 18 detectadas; la restante es equivalente (§3) |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl6_ieee754.py tests/test_dl6_ui_calculadoras.py -rA -p no:cacheprovider` (segunda vuelta, 2026-11-29) | 25 passed (20 + 5) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` (segunda vuelta) | 190 passed, 1 xfailed (W17-P10-C) |
| Todo el laboratorio digital, `tests/test_dl*.py` (20 ficheros, `-n 4`, offscreen; segunda vuelta) | antes del arreglo: en 4 de 11 ejecuciones **un trabajador de xdist abortaba** en `test_dl3_ui_editor.py::test_burbuja_solo_en_las_puertas_negadas`. Causa: las 5 pruebas de símbolos por píxeles (`_tinta`) crean un widget sin pedir `qapp`; si xdist las manda a un trabajador sin `QApplication`, Qt aborta (se reproduce siempre ejecutando la prueba sola). Arreglo: `usefixtures("qapp")`. Después: las 235 pruebas de interfaz del laboratorio, **cada una en su propio proceso**, pasan; y la suite completa del laboratorio pasa en **5 de 5** ejecuciones seguidas: 771 passed, 1 xfailed (W17-P10-C) |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl6_tercera.py -rA -p no:cacheprovider` (tercera vuelta) | 15 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` (tercera vuelta) | 226 passed, 2 xfailed (W17-P10-C, OAK5736-HW1-P5-S6) |
| Todo el laboratorio digital, `tests/test_dl*.py` (21 ficheros, `-n 4`, offscreen; tercera vuelta) | 822 passed, 2 xfailed, en 2 de 2 ejecuciones |
| `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_dl6_tercera.py -rA -p no:cacheprovider` (cuarta vuelta) | 24 passed |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py -p no:cacheprovider` (cuarta vuelta) | 271 passed, 2 xfailed |
| Todo el laboratorio digital, `tests/test_dl*.py` (21 ficheros, `-n 4`, offscreen; cuarta vuelta) | 876 passed, 2 xfailed, en 2 de 2 ejecuciones |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl6_tercera.py -p no:cacheprovider` (quinta vuelta) | 299 passed, 2 xfailed (274 + 25) |
| Todo el laboratorio digital, `tests/test_dl*.py` (21 ficheros, `-n 4`, offscreen; quinta vuelta) | 880 passed, 2 xfailed |
| Workflow `.github/workflows/digital.yml` (Ubuntu x86-64, Windows x86-64, macOS ARM64) | añadido en la segunda vuelta; resultado en §4 |
| Regresión dirigida, 64 ficheros (DL-0 a DL-6, F8-Q, E0, arquitectura, lienzo, tema, UX/UI; `-n 4`, offscreen) | **2380 passed, 1 xfailed, 0 failed** |

## 2. Matriz (una fila por calculadora de §10)

| Id | Calculadora (§10) | Implementación | Segundo camino en el resultado | Pruebas (oráculo independiente) | Regla 11 | Estado |
|---|---|---|---|---|---|---|
| DL6-01 | Conversor de bases 2–36 con fracción, división y multiplicación sucesivas, agrupación 3/4 | `calc/bases.convertir`, `leer` | releer el resultado; parte entera por `mathlab.bases` | `Fraction`, `int(x, base)`; 400 conversiones aleatorias | T01-P4C-BIN | hecho; periodo exacto `0.0(0011)`; truncado con cota declarada |
| DL6-02 | Aritmética en cualquier base con acarreos | `bases.aritmetica` | aritmética entera | 600 × 4 operaciones aleatorias | — | hecho; división truncada hacia cero |
| DL6-03 | SM, C1, C2, exceso K; rango; ida y vuelta; extensión de signo | `calc/enteros` | decodificar el patrón; pesos posicionales | **todos los patrones** de 2 a 8 bits en las 5 representaciones | T01-P4B, P4C; W17 2A–C, H, J | hecho; avisa de −0 en SM y C1 |
| DL6-04 | Suma/resta en C2 bit a bit con C/V/N/Z y regla del desbordamiento | `enteros.suma_c2` | aritmética módulo 2^n y rango | **todas las parejas** de 2 a 6 bits, suma y resta | T01-P4D-1..6; W17 2E–G, I, K | hecho; convenio de C en la resta declarado (ARM/MIPS) |
| DL6-05 | Bits necesarios | `enteros.bits_necesarios` | `int.bit_length` | −300…300 | W17 2D | hecho |
| DL6-06 | Suma-desplazamiento; Booth radix-2 y radix-4 | `calc/multiplicacion` | producto entero | **todas las parejas** de 2 a 6 bits; recodificación radix-2 = multiplicador | CSUN222-BOOTH-3X7, -3XM7, W552-HW5-P1A/B, PITT0447-E2-Q2, -Q8 (registro a registro) | hecho. **Defecto encontrado por la propia autocomprobación**: Booth radix-2 con M = −2^(n−1) desbordaba el registro A de n bits (−M no cabe); A tiene ahora n + 1 bits |
| DL6-07 | División restauradora y no restauradora | `multiplicacion.division` | `divmod` | **todas las parejas** de 2 a 6 bits | W552-HW5-P2A/B, PITT0447-E2-Q4 | hecho (sin signo) |
| DL6-08 | Gray: binario↔Gray, lista reflejada | `calc/codigos` | g = b ⊕ (b >> 1); vecinas a distancia 1 | **todos los valores** hasta 10 bits | MTSU3080-Q8-1/2/3/7 | hecho |
| DL6-09 | BCD 8421, Aiken, exceso 3, 2-de-5; suma con +6 | `codigos.bcd`, `suma_bcd` | pesos de cada grupo; suma entera | 500 sumas; las 10 cifras en los 4 códigos; Aiken autocomplementario | T01-P5D (2-de-5) + BREMEN-CC1-31A/B (palabras y distancias del 2-de-5) + MTSU3080-Q8-7/8 (8421, exceso 3, 2421) + UTAH1250-PX3-3A (8421) | hecho; 2-de-5 con pesos 7-4-2-1-0 (la tabla de 6.004 es el mismo código leído al revés) |
| DL6-10 | Paridad par/impar y bidimensional | `codigos.paridad`, `paridad_2d` | `mathlab.codigos.paridad`; el bloque corregido cumple todo | **todo error simple** corregido y **todo doble** detectado con esquina (3 configuraciones × 40 bloques) | T01-P5A, P5B-1..4; W17 4H–K | hecho |
| DL6-11 | Hamming (n,k) general, (7,4) y SECDED; síndrome | `codigos.hamming_*`, `posicion_por_fallos` | síndrome H·r de `mathlab.codigos.sindrome` | **todo error simple** corregido (k = 1…16) y **todo doble** detectado en SECDED | T01-P6B, CSUN222-Q3-P1..P4 (12,8), MTSU3080-Q8-4/7 (7,4) | hecho |
| DL6-12 | Distancia de Hamming y capacidad de un código | `codigos.distancia`, `codigo` | unos de a ⊕ b | 300 pares aleatorios | W17 4A–G + BREMEN-CC1-31A/B (no linealidad, matriz de distancias) | hecho; lista las palabras con un error no corregibles; dice si el código es lineal (cerrado para ⊕) y da un par testigo si no lo es (300 subespacios generados + 300 conjuntos al azar) |
| DL6-13 | CRC: polinomio elegido, LFSR paso a paso, comprobación | `codigos.crc` (+ catálogo CRC-8, CRC-16/ARC, CRC-16/CCITT-FALSE, CRC-32) | división larga mod 2; `mathlab.codigos.crc` sin valor inicial | `binascii.crc32` y `crc_hqx` en 200 mensajes; valores «check» del catálogo; trama con resto 0 | — | hecho **Tercera vuelta**: `division_mod2` (división larga de polinomios mod 2, sin añadir ceros: la comprobación de una trama), contrastada con la aritmética entera en 600 casos y con el CRC del LFSR en 300; trama transmitida en `datos["trama"]`. Casos oficiales TUM-T5-1B..1G y KFUPM540-Q3-B/D: coinciden. |
| DL6-14 | Checksum | `codigos.checksum` | `mathlab.codigos.checksum16` | cabecera IPv4 de ejemplo (0xB861) | — | hecho (de Internet, 16 bits) |
| DL6-15 | Coma fija Qm.n, saturación/envoltura, redondeos, error de cuantización | `calc/varias.coma_fija` | decodificar y cota del error | **todos los múltiplos de 1/64** en [−5, 5], 4 redondeos × con/sin signo × 2 desbordamientos | — | hecho; m sin el signo (convenio TI) **Tercera vuelta**: `formato_minimo` (menos bits para un rango y una resolución) frente a la búsqueda exhaustiva en 400 casos, y el rango en `datos["rango"]`. Casos oficiales OAK5736-HW1-P3A..C y P4A: coinciden. La aritmética en coma fija (Oakland 1 y 2) queda fuera de §10. **Cuarta vuelta**: `fx_operacion` (suma, resta, producto y división en coma fija; convenio de anchura deducido de las soluciones de Oakland) contra `Fraction` en 2000 operaciones, y el rango dinámico en dB (`Decimal`, contra `math.log10`). Casos oficiales OAK5736-HW1-P1/P2/P4A-DB y OAK4710-MT-P1/P2: coinciden. |
| DL6-16 | IEEE 754 half/single/double/bfloat16 (y quad, y cualquier `eXmY`): descomposición, especiales, conversión exacta con `Fraction`, suma/producto con redondeo y error relativo; NaN con carga; pequeñez antes o después | `calc/ieee754` | propiedad del redondeo mirando los representables vecinos; volver a codificar (∞ y NaN: sin segundo camino, se dice) | **los 65 536 patrones** half y bfloat16 frente a `numpy`/`struct`; 3000 patrones single y double; 1500 decimales por formato frente a `struct`; 2500 × 4 operaciones double frente a Python y 2500 × 3 single frente a `numpy.float32`; los 5 modos. **Cierre**: propagación de NaN frente a la FPU x86 de esta máquina (12 000+ operaciones double con Python y 6000 single con `numpy`, NaN con carga silenciosos y señalizadores: coinciden todas); NaN por defecto «−» igual que x86; pequeñez **después** de redondear: coincide con la bandera de underflow de la FPU en los 300+ productos de la frontera (2^−126 − 2^−151, 2^−126), donde «antes» da la otra respuesta en todos; `e5m10` ≡ half, `e8m23` ≡ single. **Segunda vuelta**: `nan_prioridad` elige qué NaN se propaga — «primero» (x86 SSE), «senalizador» (AArch64 con FPCR.DN = 0) o «canonico» (sin carga: RISC-V, AArch64 con DN = 1); las pruebas contra la máquina usan el convenio declarado de su FPU (x86 o ARM) y comprueban además que el convenio **ajeno** discrepa (500 × 4 operaciones con NaN silencioso + señalizador) | 12 casos CSE 351 (UW351-S3-F*) | hecho. El motor no usa `float`; `struct`/`numpy` solo en las pruebas. Codificar half/single desde un decimal se compara con la máquina solo cuando el decimal es un double exacto (evitar el doble redondeo del oráculo); el resto, por la propiedad del redondeo **Tercera vuelta**: `minimo_normal` y `significando_max` del formato (frente a `numpy.finfo`); casos oficiales Oakland P4B (formatos E = 8, 10, 15) y P5 (6 single y 6 double, con **subnormales y NaN**): coinciden 11 de 12; **discrepa** P5-S6 por un error de la solución (el motor y `struct` coinciden entre sí). **Cuarta vuelta**: casos oficiales de **codificación de subnormales**, redondeo al par y **hacia arriba** en formatos pequeños (CMU 15-213 2005, 2010–2012) y operaciones single con truncado y con un **subnormal** (Oakland ECE-4710 P3): coinciden. **2026-12-04**: la entrada acepta reales en binario con el subíndice de los libros («−1101.1001₂» o «(2)»; un patrón 0x/0b con punto da error de validación, antes un `ValueError` crudo); contrastado con `Decimal` + `struct` en 3000 valores aleatorios; casos oficiales Harris & Harris 5.29 (a–c) y 5.35 (a–c, sumandos que desaparecen al alinear y cancelación): coinciden. |
| DL6-17 | Códigos de línea NRZ, NRZ-L, NRZ-I, RZ, Manchester, Manchester diferencial, AMI | `calc/lineas.codificar_linea`; dibujo `ui/digital_calc_view.FormaDeOnda` | decodificar los niveles | 50 secuencias × 7 códigos × 2 convenios; transición a mitad de bit; alternancia AMI; el dibujo: polilínea con una transición vertical a mitad de cada bit Manchester, 3 alturas en AMI y píxeles del trazo en la imagen | — | hecho; forma de onda **dibujada** bajo el resultado (y en texto en los pasos) **Tercera vuelta**: relleno de bits (`relleno=k`: un 1 tras k ceros), exhaustivo hasta 10 bits con k = 1..4. Casos oficiales UBC3525-Q2-2 (Manchester diferencial) y -3A/B (NRZI con relleno): coinciden. |
| DL6-18 | ASCII/Unicode ↔ binario/hex/decimal con bytes UTF-8 | `lineas.texto_a_bytes`, `bytes_a_texto` | códec UTF-8 de Python | 7 textos (1 a 4 bytes) y 7 secuencias mal formadas rechazadas | — | hecho **Cuarta vuelta**: `bytes_a_texto(..., "saltar")` descarta los bytes que no empiezan un carácter válido (contra `decode(errors="ignore")` en 2000 flujos). Casos oficiales UBC3525 (10, de 2014 a 2022: codificar, decodificar y validar): coinciden. |
| DL6-19 | Tamaños y rangos; memoria; dimensionado | `varias.tamanos`, `memoria`, `dimensionado` | 2^n valores; 2^(l−1) < palabras ≤ 2^l | 1…2000 palabras; 1…300 estados | T01-P4A | hecho; kB y KiB |
| DL6-20 | Lógica proposicional | `varias.logica` | tabla de `mathlab.discreta.tabla_verdad` (otro lector y otro evaluador) | 60 fórmulas aleatorias | — | hecho; si la fórmula usa XOR o la comilla, sin segundo camino (se dice) |
| DL6-21 | Costes y retardos | `varias.costes`, `retardo` (sobre el circuito del editor) | entradas = cables a puertas; camino crítico por búsqueda exhaustiva | sumador de 4 bits: 20 puertas, 168 transistores estimados, camino 9 (y 19 con retardos por tipo) | — | hecho; transistores = estimación de libro declarada **Tercera vuelta**: `retardo` da también t_cd (camino más rápido), el tiempo de subida de cada salida y el periodo mínimo de las entradas para salidas estables (t_pd − t_cd + t_estable), contrastados con la lista explícita de todos los caminos en 300 circuitos aleatorios. Casos oficiales T04-P1C, P4ABC, P4D-TPD, P6B y P6C: coinciden. |
| DL6-22 | Temporización de reloj y bus | `varias.reloj`, `frecuencia_maxima`, `ancho_de_banda` | f·T = 1 | casos con unidades y holgura de hold negativa | — | hecho; **sin caso oficial** |
| DL6-23 | Convertidor de expresión SOP↔POS, Σm↔ΠM, NAND/NOR | `varias.convertir_expresion` (DL-0/DL-2) | tabla de verdad del resultado | 6 destinos | (DL-0/DL-2) | hecho |
| DL6-24 | Pestaña común con historial, copiar y enviar al circuito o al álgebra | `application/digital_calc` (38 calculadoras declarativas), `ui/digital_calc_view` | — | `tests/test_dl6_ui_calculadoras.py` (todas con sus valores por defecto quedan verificadas; integración en Lógica digital) | — | hecho; enviar bits crea una entrada con ese patrón en el editor |
| DL6-25 | Regla 11 | calculadoras públicas | — | `test_dl6_calculadoras_frente_a_las_respuestas_oficiales` (166) | 20 del tutorial 1 de 2009 + 23 de la hoja L01 de 2017 + 18 de CSE 351 (UW) + 23 de CSUN COMP 222, UW-Madison 552, Pitt CS 0447 y MTSU CSCI 3080 + 37 de la tercera vuelta (TUM, KFUPM, Oakland, UBC, UCSD, CSUN, 6.004 2009 T04 y quiz 1) + 45 de la cuarta (Oakland ECE-5736 y ECE-4710, UBC 2014–2022, CMU 15-213): 165 coinciden, 1 **discrepa** (OAK5736-HW1-P5-S6, error de la solución) | catálogo: 242 en el alcance, 240 coinciden, 2 discrepan (W17-P10-C y OAK5736-HW1-P5-S6) |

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

Cierre (2026-11-29), sobre `ieee754.py`, con `test_dl6_ieee754`, `test_dl6_ui_calculadoras` y
la validación oficial: **7 de 7 detectadas** — con dos NaN gana b; el NaN señalizador no se
silencia; «después» calculado como «antes»; se ignora el signo del NaN por defecto; sesgo + 1;
un NaN silencioso levanta «inválida»; un patrón NaN dado se altera.

Segunda vuelta (2026-11-29), con la validación oficial: **4 de 4 detectadas** — Booth con
desplazamiento lógico en vez de aritmético (PITT0447-E2-Q2 y otros); Booth radix-4 con la
terna 011 → +1 (W552-HW5-P1B); división no restauradora sin corrección final (W552-HW5-P2B);
Hamming con paridad impar (CSUN y MTSU). Antes de esta vuelta, las tres primeras solo las
detectaban los oráculos internos.

Tercera vuelta (2026-11-29), con `test_dl6_tercera` y la validación oficial: **6 de 6
detectadas** — la división mod 2 con un paso menos; el relleno sin reiniciar la cuenta de
ceros; la resolución del formato mínimo con «≥» en vez de «>»; t_cd con la salida más lenta;
t_cd con la entrada más lenta; el periodo de entradas con + t_cd.

Cuarta vuelta (2026-11-29): **5 de 5 detectadas** — la división en coma fija redondea en vez
de truncar; el producto con menos bits fraccionarios; la lectura sin complemento a 2; UTF-8
salta dos bytes en vez de uno; el rango dinámico con el máximo en vez de |mínimo|.

Quinta vuelta (2026-11-29): **4 de 4 detectadas** — `codigo` dice siempre «lineal»; el
testigo solo mira pares distintos (olvida a ⊕ a = 0); la condición del testigo invertida; una
palabra del 2-de-5 cambiada (BREMEN-CC1-31A).

## 4. Lo que no está demostrado

Cerrado el 2026-11-29 (antes figuraba aquí):
- **Fallo encontrado y corregido**: codificar un patrón NaN señalizador (`0x7F800001`)
  lanzaba `KeyError` en vez de un resultado; un patrón dado ahora se guarda tal cual. Y
  `decodificar` ponía «✔ Verificado (clasificación por campos)» a ∞ y NaN sin segundo camino
  real: ahora dice «sin verificación independiente».
- Propagación de la carga del NaN y pequeñez del underflow: modeladas y elegibles (ver DL6-16),
  comparadas con la FPU de esta máquina.
- Forma de onda de los códigos de línea: dibujada.
- Casos oficiales de IEEE 754: 12 (CSE 351), más 6 de complemento a 2.

Cerrado en la segunda vuelta (2026-11-29):
- Casos oficiales de Gray, BCD (8421, exceso 3, 2421), Hamming (12,8) y (7,4), Booth
  (radix-2 registro a registro, radix-4 y recodificación) y división entera: 23 casos de cuatro
  cursos (CSUN, UW-Madison, Pitt, MTSU), todos coinciden (DL6-25).
- Plataformas que no propagan cargas: modeladas (`nan_prioridad="canonico"`), igual que la
  regla de AArch64 («senalizador»).
- Pipeline `.github/workflows/digital.yml` con Linux, Windows y macOS ARM64: ver abajo.
- **Defecto de las pruebas de DL-3 encontrado y corregido**: 5 pruebas de símbolos creaban un
  widget sin `QApplication` y abortaban según el reparto de xdist (ver §1).

Cerrado en la tercera vuelta (2026-11-29):
- Casos oficiales de coma fija (formato mínimo, patrones, rango y resolución), CRC (cálculo,
  trama, comprobación de la trama recibida, error no detectable), códigos de línea
  (Manchester diferencial, NRZI con relleno), temporización (t_pd, t_cd, subida, periodo de
  entradas) e IEEE 754 en **double**, con **subnormales** y **NaN** (decodificación): 37
  casos, 36 coinciden; OAK5736-HW1-P5-S6 discrepa por un error de la propia solución.
- Para poder plantearlos, el motor gana `division_mod2`, el relleno de bits, `formato_minimo`,
  t_cd/subida/periodo en `retardo` y `minimo_normal`/`significando_max` en los formatos IEEE
  (cada uno con su oráculo independiente en `test_dl6_tercera.py`).

Cerrado en la cuarta vuelta (2026-11-29):
- Aritmética en coma fija (`fx_operacion`) y rango dinámico en dB, que antes estaban fuera
  del alcance: 22 casos oficiales de Oakland, más el truncado y la saturación en [8 4].
- UTF-8 (10 casos de UBC: codificar, decodificar y validar flujos con bytes inválidos, con el
  modo `saltar` nuevo), codificación de subnormales y redondeo hacia arriba (CMU 15-213),
  operaciones single con truncado y con un subnormal (Oakland ECE-4710). 45 casos, todos
  coinciden.

Sigue sin demostrar:
- Casos oficiales de suma BCD, la asignación de pesos 7-4-2-1-0 del 2-de-5 (Bremen da
  las palabras y sus distancias, no qué cifra es cada una), división IEEE correctamente redondeada
  (la única división oficial encontrada usa un convenio que no es IEEE), los modos «hacia
  −∞» y «al más cercano con empates lejos del cero», y la propagación de la carga de un NaN
  en una operación: **no hay** en las fuentes encontradas. Una hoja de UW-Madison (HW5, 3)
  usa un formato de 12 bits que no es tipo IEEE: excluida con motivo.
- El convenio de anchura de `fx_operacion` se dedujo de las mismas soluciones con que se
  valida: para la anchura esos casos no son evidencia independiente (para el valor, sí).
- El convenio «canonico» (RISC-V) no se ha comparado con ninguna máquina. El de AArch64 solo
  se compara si el workflow corre en macOS ARM64 (ver el resultado del CI abajo).
- **CI sin ejecutar.** El workflow `digital.yml` se lanzó con el push de `b53b8313`
  (run 46282289559), pero sus tres trabajos terminaron en unos 3 s **sin runner asignado**
  (`runner_id` 0, ningún paso, sin registro: la descarga del log da 404): Ubuntu y Windows
  «failure», macOS «cancelled». El CI canónico (`ci.yml`) termina igual en `main` desde al
  menos el 2026-11-27 (runs 299–301). La causa no es visible desde la API (sin anotaciones);
  parece un bloqueo de la cuenta o de Actions, no de las pruebas, pero **no está
  comprobado**. Por tanto: sin evidencia en Windows ni en macOS, y el convenio de AArch64
  sigue **sin comparar con una máquina ARM**.

**2026-12-05 (desde DL-10): oráculo de NaN y compilador.** Al ejecutar el trabajo de Linux
de `digital.yml` en un contenedor Ubuntu 24.04 limpio (`tools/ci_local.py`), dos pruebas de
NaN de DL6-16 fallaron. La causa no está en el motor sino en el oráculo:
- el «hardware» es `x + y` de CPython;
- con dos NaN en `+` o `*`, el operando que queda primero en la FPU lo elige el compilador
  de CPython, y la build de Python 3.12 de Ubuntu lo invierte respecto de otras.

Ahora una sonda con dos NaN silenciosos fija ese orden (`_EN_ORDEN`) y la comparación se hace
en el orden real. La prioridad entre NaN señalizador y silencioso se sigue comprobando
exactamente. Que el convenio ajeno discrepe se exige donde el orden es el escrito (siempre en
`-` y `/`). Pasa con las dos builds: la de este entorno, con 3.13 en orden, y la de Ubuntu,
con 3.12 y `+` invertido.
