# Informe · CA_UNR · Ejercicios reales de CA contra el motor

Fecha: 2026-12-07 · Colección: Circuitos Analógicos (CA), materiales de la UNR-FCEIA (26, 27), EHU (24), UVigo (29) y UCA (30).

## Recuento

Casos intentados: **15** (el máximo pedido).

| Estado | Nº | Casos |
|---|---:|---|
| coincide | **2** | CA-UNR-09, CA-UNR-10 |
| discrepa | 0 | — |
| parcial | 0 | — |
| no soportado | 2 | CA-UNR-07, CA-UNR-08 |
| excluido | 11 | CA-UNR-01..06, 11..15 |

En alcance (enunciado y respuesta oficial transcribibles, netlist construible): **2**; de ellos, resueltos y coincidentes: **2**.
Solo «coincide» cuenta como resuelto: un conjunto que coincide valida solo esos ejercicios, no al motor en general.

## Qué se hizo

- Se leyeron los siete PDF asignados. Solo **26_CA_fceia_realim.pdf** y **27_CA_fceia_oscil.pdf** contienen soluciones oficiales; 24, 25, 28 y 30 son propuestas o prácticas de laboratorio sin resultados y 29 es material de teoría.
- Se catalogaron uno por uno 15 ejercicios repartidos entre los temas (AO, filtros, realimentación, osciladores, respuesta en frecuencia).
- En los dos casos en alcance se transcribió el netlist al formato SPICE del dominio (`[engcircuit/8.0]`, guardado en `redes/`), se resolvió con la API pública `ac.solve_ac` y se comparó con la respuesta oficial.
- No se editó código del motor ni nada fuera de esta carpeta. No se ejecutó la suite completa de tests; solo comandos dirigidos (lectura de PDF y ejecución del motor).

## Casos resueltos

- **CA-UNR-09** (Sallen-Key + integrador, 27 Problema 1): oficial f0 = 1/(2π√(R1C1R6C2)) = 11,067 kHz; el motor da fase del lazo = 8,24E−05° a la f0 exacta de la fórmula (11 067,38 Hz), condición de oscilación cumplida. No se comprobó |T| = 1: el divisor de ganancia del Sallen-Key no está completo en el documento.
- **CA-UNR-10** (oscilador LC con amplificador, 27 Problema 2): oficial ω0 = 1/√(L·C2) y A = C2/C1; con L = 11,5 mH, C2 = 22 nF, C1 = 2,2 nF el motor da T = 1 (|T| = 1 y fase 0) en f0 = 10 005,99 Hz; con A = 9,9 da 0,99 y con A = 10,1 da 1,01. Coinciden frecuencia y condición de ganancia.

## Casos no soportados

- **CA-UNR-07** (26 Problema 1, amplificador realimentado con BJT): la solución oficial usa hie = 2 kΩ, hre y hoe despreciados y una verificación SPICE con el modelo del 2N4124 que no está en el documento; hfe no aparece en el enunciado. El motor no puede producir Av, Zi y Zo a partir del enunciado.
- **CA-UNR-08** (26 Problema 2, amplificador de transductor piezoeléctrico): la topología está solo en figura y el Zimin oficial depende de un ao elegido (5,5E11 Ω frente a 1,823E12 Ω de la simulación); el LF155 no está en la tabla de AO contrastados del dominio.

## Qué queda pendiente

- Conseguir versiones resueltas (con clave de respuestas) de **24_CA_ehu_ampop.pdf**, **28_CA_fceia_AO.pdf** y **30_CA_uca_AO.pdf**: sus 7 casos catalogados quedaron excluidos por no tener solución oficial.
- Para **25_CA_fceia_filtros.pdf** (filtros activos) y **29_CA_uvigo_Tema6.pdf** (respuesta en frecuencia) no hay ejercicios resueltos: falta material con respuestas oficiales de esos temas.
- Para **26_CA_fceia_realim.pdf**: haría falta que el enunciado diera los parámetros del transistor (o el modelo SPICE) para poder transcribir el netlist sin aportar datos de la solución.
- Las figuras de 24, 25, 26, 28 y 30 son imágenes rasterizadas dentro del PDF: no se pudo leer la topología dibujada, solo los rótulos que aparecen en el texto.

## Carencias del motor anotadas (no se implementan aquí)

- No hay un solver de osciladores genérico por netlist con criterio de Barkhausen: la comprobación se hizo a mano con `solve_ac` a una frecuencia dada. Sería útil una función que localice los cruces de fase del lazo y certifique la condición de amplitud.
- La tabla de AO contrastados no incluye el LF155.
- El análisis de alterna resuelve fuentes controladas `E`, pero no hay un montaje de AO ideal genérico que fije la red de ganancia del Sallen-Key a partir de valores de la práctica.

## Límites de lo demostrado

Los dos casos coincidentes validan solo esos dos ejercicios. No demuestran que el motor resuelva bien los amplificadores realimentados con transistor ni los filtros de las prácticas sin resolver. Los casos excluidos no son evidencia ni a favor ni en contra del motor.
