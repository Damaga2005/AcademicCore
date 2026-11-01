# Boix y Rull, *Circuits elèctrics*: inventario y estado por problema

> **Estado (2026-11-01): 92 problemas identificados, 91 con prueba ejecutada en local y 1 fuera con motivo.** Prueba: `tests/test_circuits_boix_rull.py` (112 pruebas). CI de GitHub no ejecutado.

## Fuente

- Oriol Boix Aragonès y Joan Rull Duran, *Circuits elèctrics* (ETSEIB / ETSECCPB, UPC). PDF de 159 páginas, UPCommons `https://upcommons.upc.edu/handle/2117/171707`.
- SHA-256 del fichero descargado el 2026-11-01: `488322d2f71e89046db72d3a9690bc6159c2bddfda073016df4d457078428786`.
- Es un escaneado con OCR irregular. **Todas las figuras y soluciones se han leído de las imágenes de las páginas** (`pdftoppm`, 90–220 ppp), no del texto OCR. Hay una colección de problemas con solución desarrollada desde la p. 72 del PDF (la numeración impresa va una página por debajo).

## Recuento

| Clase | Problemas | Qué significa |
|---|---|---|
| MOTOR | 71 | motor (circuito transcrito y resuelto, o transitorio/fasorial) |
| ARITM | 12 | aritmética exacta sin circuito (no ejercita el motor) |
| NUM | 8 | oráculo numérico propio, sin motor |
| FUERA | 1 | no probado, con motivo |
| **Total** | **92** | CC1–35, BC1–5, CF1–3, CA1–28, TR1–21 (`test_inventario` lo fija) |

- **Con comprobación independiente del libro:** los 71 de clase MOTOR se resuelven con el motor y se comparan con la solución impresa; los de DC se comprueban además con cada método aplicable y con Tellegen. Ningún valor del libro se usa para construir el circuito salvo en los problemas **inversos** (CC23, CA6, CC25 b, CC27 b y CC31 c), que se verifican hacia delante: con los valores que imprime el libro deben salir los datos del enunciado.
- **ARITM y NUM no ejercitan el motor.** Comprueban que la solución impresa es aritméticamente correcta con un cálculo propio; no prueban nada del motor.
- **Discrepancias del libro con el valor exacto:** 10 problemas (tabla abajo). La prueba exige que el valor impreso *no* coincida; no se silencian.
- Polaridades y topologías dudosas están en `LECTURAS` del fichero de pruebas. En CC13, CA10 y CC28 se ha ampliado la figura; en CA10 se probaron las 4 combinaciones de polaridad y solo una reproduce las corrientes impresas.

## Tabla por problema

| Id | Página PDF | Clase | Comprobaciones en el fichero | Discrepancia del libro |
|---|---|---|---|---|
| `CC1` | 72 | ARITM | prueba específica | — |
| `CC2` | 72 | MOTOR | `CC2` | — |
| `CC3` | 73 | MOTOR | `CC3` | — |
| `CC4` | 73 | MOTOR | `CC4` | — |
| `CC5` | 73 | MOTOR | `CC5` | — |
| `CC6` | 74 | ARITM | prueba específica | — |
| `CC7` | 74 | ARITM | prueba específica | — |
| `CC8` | 75 | ARITM | prueba específica | R60 = 93,67 mΩ no sale de su R20 = 82 mΩ (da 94,14): sale de 81,6 mΩ (93,677) |
| `CC9` | 75 | ARITM | prueba específica | — |
| `CC10` | 76 | MOTOR | `CC10` | — |
| `CC11` | 76 | MOTOR | `CC11` | — |
| `CC12` | 77 | MOTOR | `CC12` | — |
| `CC13` | 78 | MOTOR | `CC13` | — |
| `CC14` | 78 | MOTOR | `CC14` | — |
| `CC15` | 79 | MOTOR | `CC15a`, `CC15b` | — |
| `CC16` | 80 | ARITM | prueba específica | — |
| `CC17` | 80 | ARITM | prueba específica | P = 943,4 W y luego usa 943,8 W para I; I = 4,29 A y R = 51,3 Ω salen de ahí (con 943,4: 4,288 A y 51,30 Ω) |
| `CC18` | 81 | MOTOR | `CC18` | — |
| `CC19` | 82 | MOTOR | `CC19a`, `CC19b` | — |
| `CC20` | 83 | MOTOR | `CC20` | — |
| `CC21` | 85 | MOTOR | `CC21` | — |
| `CC22` | 88 | MOTOR | `CC22` | — |
| `CC23` | 89 | MOTOR | `CC23` | — |
| `CC24` | 89 | MOTOR | `CC24a`, `CC24b`, `CC24c`, `CC24d` | — |
| `CC25` | 91 | MOTOR | `CC25a`, `CC25b` | — |
| `CC26` | 92 | MOTOR | prueba específica | — |
| `CC27` | 93 | MOTOR | `CC27a`, `CC27c` | — |
| `CC28` | 95 | MOTOR | `CC28` | — |
| `CC29` | 97 | MOTOR | `CC29` | — |
| `CC30` | 98 | ARITM | prueba específica | — |
| `CC31` | 98 | MOTOR | `CC31`, `CC31c`, `CC31d` | — |
| `CC32` | 100 | MOTOR | `CC32` | — |
| `CC33` | 101 | ARITM | prueba específica | — |
| `CC34` | 102 | MOTOR | `CC34` | — |
| `CC35` | 102 | MOTOR | `CC35` | — |
| `BC1` | 104 | NUM | prueba específica | — |
| `BC2` | 105 | NUM | prueba específica | — |
| `BC3` | 105 | MOTOR | prueba específica | i_c(100 ms) = 0,09 A es i_c(10 ms) = 0,0905 A; a 100 ms es 0,0368 A |
| `BC4` | 106 | MOTOR | prueba específica | — |
| `BC5` | 107 | ARITM | prueba específica | — |
| `CF1` | 108 | NUM | prueba específica | — |
| `CF2` | 108 | NUM | prueba específica | — |
| `CF3` | 109 | NUM | prueba específica | — |
| `CA1` | 110 | MOTOR | prueba específica | — |
| `CA2` | 111 | MOTOR | prueba específica | — |
| `CA3` | 112 | MOTOR | prueba específica | Z = 4,19 + j0,55 Ω e I₄ = −0,55 + j4,19 A: la cifra exacta es 0,5448 (0,54); doble redondeo |
| `CA4` | 113 | MOTOR | prueba específica | — |
| `CA5` | 113 | MOTOR | prueba específica | — |
| `CA6` | 114 | MOTOR | prueba específica | — |
| `CA7` | 115 | MOTOR | prueba específica | I = 0,9 + j1,85 A: la parte imaginaria exacta es 1,8448 (1,84); U_R = 96,48 V (exacto 96,475) |
| `CA8` | 116 | MOTOR | prueba específica | — |
| `CA9` | 117 | MOTOR | prueba específica | — |
| `CA10` | 118 | MOTOR | prueba específica | — |
| `CA11` | 119 | NUM | prueba específica | — |
| `CA12` | 119 | MOTOR | prueba específica | — |
| `CA13` | 121 | MOTOR | prueba específica | — |
| `CA14` | 122 | MOTOR | prueba específica | — |
| `CA15` | 123 | MOTOR | prueba específica | — |
| `CA16` | 124 | MOTOR | prueba específica | a) S = 167,2 − j99 (194,3 VA) usa I redondeada; exacto 166,4 − j98,85 (193,5 VA) |
| `CA17` | 125 | MOTOR | prueba específica | — |
| `CA18` | 126 | MOTOR | prueba específica | — |
| `CA19` | 127 | MOTOR | prueba específica | — |
| `CA20` | 128 | NUM | prueba específica | — |
| `CA21` | 128 | MOTOR | prueba específica | — |
| `CA22` | 129 | MOTOR | prueba específica | — |
| `CA23` | 129 | MOTOR | prueba específica | — |
| `CA24` | 130 | NUM | prueba específica | — |
| `CA25` | 130 | MOTOR | prueba específica | — |
| `CA26` | 131 | MOTOR | prueba específica | — |
| `CA27` | 131 | MOTOR | prueba específica | — |
| `CA28` | 132 | MOTOR | prueba específica | C = 15,92 µF usa Z = 200 Ω; con Z = 220 Ω es 14,47 µF |
| `TR1` | 134 | MOTOR | prueba específica | — |
| `TR2` | 135 | MOTOR | prueba específica | — |
| `TR3` | 136 | MOTOR | prueba específica | I₂ = «4,68 V» (unidad errónea); |I_B| = 7,413 A exacto frente a 7,409 impreso |
| `TR4` | 136 | MOTOR | prueba específica | — |
| `TR5` | 137 | MOTOR | prueba específica | — |
| `TR6` | 138 | MOTOR | prueba específica | — |
| `TR7` | 140 | MOTOR | prueba específica | — |
| `TR8` | 141 | MOTOR | prueba específica | S = 848,77 + j188,78 VA; con las corrientes exactas es 849,01 + j189 VA |
| `TR9` | 142 | MOTOR | prueba específica | numeradores impresos 25000 y 15000 (×10) frente a los datos 2500 W y 1500 VAr; los resultados sí corresponden a los datos |
| `TR10` | 143 | MOTOR | prueba específica | — |
| `TR11` | 145 | ARITM | prueba específica | — |
| `TR12` | 146 | MOTOR | prueba específica | — |
| `TR13` | 148 | MOTOR | prueba específica | — |
| `TR14` | 149 | MOTOR | prueba específica | — |
| `TR15` | 151 | MOTOR | prueba específica | — |
| `TR16` | 151 | MOTOR | prueba específica | — |
| `TR17` | 152 | MOTOR | prueba específica | — |
| `TR18` | 152 | ARITM | prueba específica | — |
| `TR19` | 153 | MOTOR | prueba específica | — |
| `TR20` | 155 | MOTOR | prueba específica | — |
| `TR21` | 156 | FUERA | prueba específica | — |

## Lo que este inventario no establece

1. Que el motor resuelva *cualquier* problema de este tipo: se prueban estos 71 circuitos.
2. Que la transcripción de cada figura sea correcta: es manual. Donde la figura era ambigua se ha ampliado, y donde dos lecturas daban el mismo resultado se dice en `LECTURAS`.
3. Que las soluciones impresas que coinciden con el motor sean correctas por otra vía: coinciden con el motor, y el motor comparte parser y solver DC con el resto de las pruebas.
4. **TR21**: el enunciado no da los datos (solo símbolos en la figura); no se prueba.
5. Que CI pase. No se ha ejecutado.

## Cómo reproducir

`python -m pytest tests/test_circuits_boix_rull.py -q` (el PDF no está en el repositorio: se transcribió a las tablas del fichero; la fuente se cita por su SHA-256).
