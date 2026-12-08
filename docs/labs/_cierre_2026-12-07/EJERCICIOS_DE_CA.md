# Ejercicios reales de DE y CA por tema

Fecha: 2026-12-07 · Materia de referencia: Dispositivos Electrónicos (DE) y Circuitos Analógicos (CA).

Catálogo de fuentes **abiertas** de ejercicios (PDF u HTML accesibles sin cuenta), mapeadas al temario de tus apuntes de DE y a los bloques de CA. No incluye portales que exigen registro o pago (Scribd, Studocu, Wuolah), aunque aparecieran en las búsquedas.

## Cómo se ha verificado

- Cada enlace se ha comprobado el 2026-12-07: los no marcados, con una petición HTTP real (200 y PDF/HTML); los marcados ⚠️, abriéndolos en el navegador.
- Los PDF descargados se han abierto y resumido: páginas, texto extraíble y presencia de soluciones.
- **No he resuelto los ejercicios**: este documento garantiza que las fuentes existen y qué ofrecen, no su corrección.
- Marcados con ⚠️: el servidor presenta una cadena TLS incompleta; el enlace abre en el navegador, pero puede fallar en clientes estrictos.

## Resumen

| Bloque | Fuentes abiertas | Punto de partida recomendado |
|---|---|---|
| DE · semiconductores | 4 | OCW UPV/EHU (ejercicios + soluciones) |
| DE · unión PN y diodo | 2 | OCW UPV/EHU + guía de la UVigo |
| DE · condensador MOS | 3 | TU Graz (con solución) y nanoHUB |
| DE · MOSFET/FET | 5 | OCW UPV/EHU + guía de la UNICAN |
| DE · BJT | 3 | OCW UPV/EHU (con soluciones) |
| DE · exámenes | 3 | UMA: exámenes resueltos 2002-2009 |
| CA · op-amp | 3 | OCW UPV/EHU + práctica de la UNR |
| CA · respuesta en frecuencia | 1 | UVigo, Tema 6 |
| CA · realimentación y estabilidad | 2 | UNR (dos colecciones resueltas) |
| CA · osciladores | 2 | UNR (práctica resuelta) |
| CA · filtros activos | 1 | UNR |
| CA · PLL | 2 | UC3M (problemas + soluciones) |
| CA · ADC/DAC | 2 | UNR (resueltos) + UC3M |
| CA · ruido | 2 | UVa + UNR |
| DE/CA · fuentes en inglés | 3 cursos | MIT 6.012 + Berkeley EE 105 |

---

# Fuentes en inglés de universidades de primer nivel

Tres cursos completos, abiertos y verificados, que cubren el mismo temario que tus apuntes de DE y el núcleo de CA.

## MIT · 6.012 Microelectronic Devices and Circuits (OCW)
- Curso: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/
- **10 hojas de problemas**: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/pages/assignments/
- **Exámenes de varios años con soluciones** (parcial 1 y 2 de otoño 2009, 2008 y 2006): https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/pages/exams/
- Ejemplo directo, soluciones del parcial 1: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2009/12df3e5dc374f56d353f8d4f1f121b8d_MIT6_012F09_exam1_sol.pdf
- Temario: semiconductores, unión PN, condensador MOS, MOSFET, BJT, circuitos analógicos digitales básicos.

## MIT · 6.002 Circuits and Electronics (OCW)
- Curso: https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/
- **11 hojas de problemas** (hw1-hw11): https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/pages/assignments/
- **9 exámenes** de varios años (sin soluciones publicadas): https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/pages/exams/
- Ejemplos directos: hoja 1 https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/ab181ec7aec9431046763e8dd8f55286_hw1.pdf · quiz 1 https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/88927b3163eee7d5f232367a897a081d_quiz1_s07.pdf
- Temario: op-amp, respuesta en frecuencia, realimentación, filtros, osciladores, CA.

## UC Berkeley · EE 105 Microelectronic Devices and Circuits (Prof. Boser)
- Curso: https://people.eecs.berkeley.edu/~boser/courses/105/
- **14 hojas de problemas**, dos parciales y final (los 19 PDF verificados): https://people.eecs.berkeley.edu/~boser/courses/105/assignments/
- Solución publicada: el final y una pregunta de la hoja 4. Ejemplo: https://people.eecs.berkeley.edu/~boser/courses/105/assignments/FINAL_solution.pdf
- Temario: semiconductores, diodos, BJT, MOS, polarización, pequeña señal, espejos de corriente, etapas.

## Purdue · ECE 606 (nanoHUB)
- Ya citado en el bloque del condensador MOS: homework 2 + soluciones del week 12.
  https://nanohub.org/resources/40053/download/Homework_2_-_MOS_Capacitors.pdf
  https://nanohub.org/groups/ece606lundstrom/File:Week12HW%20Solutions.pdf

---

# Dispositivos Electrónicos (DE)

## 1. Fundamentos de semiconductores
*(nivel de Fermi, portadores, dopaje, transporte, generación-recombinación)*

- **OCW UPV/EHU · Ejercicios relativos al semiconductor + Soluciones** (12 + 10 págs, español, con soluciones)
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/ejercicios-01-semiconductor.pdf
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/sol-ejercicios-01-semiconductor.pdf
- **UBA · Semiconductores: comentarios y ejercicios resueltos** (7 págs, español, con soluciones)
  https://materias.df.uba.ar/e2a2018c2/files/2018/11/Notas-Guia-8-Semiconductores.pdf
- **FCEIA UNR · Física de los dispositivos electrónicos: guía de portadores** (6 págs, español)
  https://www.fceia.unr.edu.ar/fisica4/guia-portadores.pdf
- **Matemáticas y Poesía · Física de semiconductores, ejercicios resueltos** (HTML, español, varios problemas enlazados)
  https://www.matematicasypoesia.com.es/Prob-Electronica/Electronica-I-fisica-01.htm

## 2. Unión PN y diodo
*(Vbi, zona de carga espacial, campo máximo, polarización, capacidades de unión y difusión, ruptura)*

- **OCW UPV/EHU · Ejercicios relativos al diodo + Soluciones** (18 + 12 págs, español, con soluciones)
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/ejercicios-02-diodo.pdf
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/sol-ejercicios-02-diodo.pdf
- **UVigo · Tema 4: Diodos y aplicaciones (guía de clases)** (33 págs, español)
  https://mdgomez.webs.uvigo.es/DEI/Guias/tema4.pdf

## 3. Condensador MOS
*(bandas, acumulación/vaciamiento/inversión, VFB, VT, capacidad C-V, cargas de óxido)*

- **TU Graz · Problem: MOS capacitor y Problem 2 (con solución)** (5 + 2 págs, inglés, con soluciones)
  https://lampx.tugraz.at/~hadley/psd/problems/moscap/s.pdf
  https://lampx.tugraz.at/~hadley/psd/problems/moscap2/s.pdf
- **nanoHUB (Purdue ECE-606) · Homework 2: MOS Capacitor Modeling + Soluciones** (6 + 16 págs, inglés, con soluciones)
  https://nanohub.org/resources/40053/download/Homework_2_-_MOS_Capacitors.pdf
  https://nanohub.org/groups/ece606lundstrom/File:Week12HW%20Solutions.pdf
- **ULPGC · Capítulo 1: El transistor MOS** (107 págs, español; teoría completa con ejemplos y problemas)
  https://www2.ulpgc.es/hege/almacen/download/23/23308/mosfet.pdf

> Es el bloque con menos fuentes abiertas en español: tus propias *Cuestiones y problemas sobre condensador MOS* cubren el hueco; las fuentes de internet están en inglés.

## 4. MOSFET / FET
*(característica I-V, saturación, tensión umbral, polarización, gm, subumbral)*

- **OCW UPV/EHU · Ejercicios relativos al FET + Soluciones** (8 + 4 págs, español, con soluciones)
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/ejercicios-04-fet.pdf
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/sol-ejercicios-04-fet.pdf
- **UNICAN · Electrónica Básica, Bloque B Tema II: El transistor MOS** (41 págs, español)
  https://grupos.unican.es/dyvci/ruizrg/EcaBasicaGrado/Teoria/Tema_B.II.pdf
- **Guía 03 · MOSFET en DC** (19 págs, español, resuelta paso a paso)
  https://fernansaurio.github.io/electronica1-parcial1/00_Guias_de_Estudio/03_Guia_MOSFET.pdf
- **UGR · Ejercicios de componentes electrónicos** (17 págs, español, sin soluciones)
  https://www.ugr.es/~tejada/Componentes/ftp/problemas.pdf
- **UVigo · Exámenes resueltos de Dispositivos Electrónicos I** (2 págs cada uno, español, con solución)
  Diciembre 2000, ej. 51: https://mdgomez.webs.uvigo.es/DEI/Problemas_res/D00-5.pdf
  Diciembre 2000, ej. 41: https://mdgomez.webs.uvigo.es/DEI/Problemas_res/D00-4.pdf
  Septiembre 2006, ej. 41: https://mdgomez.webs.uvigo.es/DEI/Problemas_res/S06-4.pdf
  Junio 2000, ej. 41: https://mdgomez.webs.uvigo.es/DEI/Problemas_res/J00-4.pdf

## 5. BJT
*(corrientes, ganancia beta, eficiencia de emisor, factor de transporte, polarización, pequeña señal, fT)*

- **OCW UPV/EHU · Ejercicios relativos al transistor bipolar + Soluciones** (18 + 6 págs, español, con soluciones)
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/ejercicios-03-bjt.pdf
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/ensenanzas-tecnicas/electronica-de-dispositivos/sol-ejercicios-03-bjt.pdf
- **Hugo Choque · Clase práctica resuelta: polarización del BJT** (15 págs, español, con soluciones)
  http://hugochoque.com/wp-content/uploads/2016/09/problemas-resueltos-transistores-bjt.pdf
- **UC3M · Sesión 14: Circuitos con transistores BJT, ejercicios** (español)
  ⚠️ https://ocw.uc3m.es/pluginfile.php/1497/mod_page/content/22/OCW-CCE_S14_Ejercicios_circuitos_con_transistores_bipolares.pdf

## 6. Exámenes y colecciones de DE

- **UMA · Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)** (128 págs, 15 MB, español, exámenes completos con solución)
  https://riuma.uma.es/bitstreams/02b4d4e5-1256-40a1-a896-d868489d9d46/download
  Ficha: https://riuma.uma.es/entities/publication/e26a4a1f-a873-43f9-b846-d6b1ef9b4556
- **OCW UPV/EHU · 10 tests de autoevaluación** (portal con todos los ejercicios y tests del curso)
  https://ocw.ehu.eus/pluginfile.php/40199/mod_resource/content/1/electro_dis/practicas-y-ejercicios/index.html
- **UVigo · Exámenes resueltos** (ver bloque MOSFET; hay más ejercicios en el mismo directorio)

Material local de tu curso (mismo temario, para emparejar): `C:\Users\dmart\Documents\Uni\gestion_academica\documentos\12_dispositivos_electronicos\teoria\` con las colecciones de fundamentos, unión PN, condensador MOS, MOSFET y BJT.

---

# Circuitos Analógicos (CA)

## 7. Amplificadores operacionales

- **OCW UPV/EHU · Problemas de amplificadores operacionales** (11 págs, español, resolución tipo test)
  https://ocw.ehu.eus/file.php/110/electro_gen/test-y-problemas/prob-ampop.pdf
- **FCEIA UNR · Práctica de amplificadores operacionales** (18 págs, español)
  https://www.fceia.unr.edu.ar/dce2/Files/Problemas/PracticaAO_DCE2.pdf
- **UCA · Circuitos con amplificadores operacionales** (15 págs, español)
  https://rodin.uca.es/bitstream/handle/10498/14761/practica%205%20ao%20prot.pdf?sequence=1

## 8. Respuesta en frecuencia de amplificadores

- **UVigo · Dispositivos Electrónicos II, Tema 6: Respuesta en frecuencia de amplificadores** (36 págs, español, con ejemplos)
  https://mdgomez.webs.uvigo.es/DEII/Tema6.pdf

## 9. Realimentación y estabilidad

- **FCEIA UNR · Problemas resueltos sobre amplificadores realimentados** (14 págs, español)
  https://www.fceia.unr.edu.ar/enica3/real-prb.pdf
- **FCEIA UNR · Estabilidad de amplificadores realimentados: problemas resueltos** (español)
  https://www.fceia.unr.edu.ar/enica3/es-p-res1.pdf

## 10. Osciladores

- **FCEIA UNR · Osciladores senoidales: práctica resuelta** (13 págs, español, con solución)
  https://www.fceia.unr.edu.ar/enica3/oscil-pr.pdf
- **UC3M · Electrónica de Comunicaciones, Tema 5: Osciladores (problemas)**
  ⚠️ https://tsc.uc3m.es/~hmolina/wp-content/uploads/problemas/ec/Problemas_Tema5.pdf

## 11. Filtros activos

- **FCEIA UNR · Práctica de filtros activos** (6 págs, español, sin soluciones)
  https://www.fceia.unr.edu.ar/enica3/filtros.pdf

## 12. PLL (lazos de fijación de fase)

- **UC3M · Problemas del Tema 6 (PLL)** (español)
  https://www.tsc.uc3m.es/~hmolina/wp-content/uploads/problemas/ec/Problemas_Tema6.pdf
  Soluciones: ⚠️ https://tsc.uc3m.es/~hmolina/wp-content/uploads/problemas/ec/Solucion_Problemas_Tema6.pdf
- **FCEIA UNR · PLL: lazos de fijación de fase** (español)
  https://www.fceia.unr.edu.ar/enica3/pll.pdf

## 13. Convertidores A/D y D/A

- **UC3M · OCW, Tema 4: Conversión AD/DA** (español)
  ⚠️ Evaluación y solución: https://ocw.uc3m.es/pluginfile.php/5361/mod_page/content/11/DSE_Tema_4_Evaluacion_Solucion.pdf
  ⚠️ Ejercicios y solución: https://ocw.uc3m.es/pluginfile.php/5360/mod_page/content/16/Tema_4_Ejercicios_Solucion.pdf
- **FCEIA UNR · Problemas resueltos sobre conversores D/A y A/D** (español)
  https://www.fceia.unr.edu.ar/enica3/conv-prb.pdf

## 14. Ruido

- **UVa · Ejercicios de ruido** (español)
  https://www.ele.uva.es/~lourdes/docencia/itl/ITL_Lourdes1011/Ejercicios_Ruido_.pdf
- **FCEIA UNR · Ruido: problemas** (español)
  https://www.fceia.unr.edu.ar/enica3/ruido-p.pdf

## 15. Referencias de tensión

- Sin colección abierta localizada en esta búsqueda (hueco declarado). Las referencias suelen aparecer dentro de los temas de op-amp y de fuentes de alimentación.

---

## Cobertura y huecos

- **DE**: los cinco bloques de tus apuntes tienen al menos una fuente abierta; el condensador MOS es el único sin ejercicios en español, y los exámenes resueltos de la UMA (128 págs) cubren la asignatura completa.
- **CA**: hay ejercicios de op-amp, frecuencia, realimentación, osciladores, filtros, PLL, convertidores y ruido; faltan referencias de tensión y una colección específica de etapas amplificadoras multietapa en abierto.
- Las colecciones de Scribd/Studocu/Wuolah que aparecen al buscar no se incluyen: exigen cuenta y no son enlaces estables.
