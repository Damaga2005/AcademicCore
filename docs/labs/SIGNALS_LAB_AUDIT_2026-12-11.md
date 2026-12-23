# Auditoría de SignalsLab, TRS y continuidad académica UPC

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Foto del 2026-12-11; no se reescribe. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4217 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

**Fecha:** 2026-12-11  
**Repositorio y base auditada:** `Damaga2005/AcademicCore`, `main`, commit `3fc68345f0886379088760f8a6c73a8c4fb2931b`  
**Tipo de revisión:** auditoría estática dirigida de especificación, catálogo de cobertura, manual técnico, paquete de dominio, fachada de aplicación, UI y suites de pruebas. No se ejecutó código ni pytest en esta revisión.  
**Alcance de producto:** teoría, modelos, cálculos, simulaciones, análisis y visualización científica. No se exige realizar prácticas físicas ni disponer de instrumental real.

---

## Qué ha cambiado desde esta foto (revisado el 2026-12-23)

El texto de abajo describe `main` el 2026-12-11. Hoy, en la rama `claude/modest-heisenberg-2ash32`:

- **§2.2–§2.3:** el paquete tiene 97 módulos; la UI tiene 17 pestañas, 23 tipos de widget y 18 exportadores SVG. El manual se ha actualizado y el catálogo de funciones se genera desde el código.
- **§2.4:** la última batería local dio 4217 tests, 0 fallos, 9 omitidos o con fallo esperado. CI sin ejecutar.
- **§3.3:** las pestañas calculan solo a través de `SignalsService`.
- **§4:** los seis hallazgos están cerrados (ver «Hallazgos de auditoria cerrados» en `SIGNALS_COVERAGE_MATRIX.md`).
- **§5:** los bloques que se listan como ausentes (procesos, detección, estimación, Wiener, adaptativo, transformadas, compresión, OFDM, punto fijo, sensores) tienen módulos, servicio y pruebas; sus límites están en `SIGNALS_ESTADO.md` y `SIGNALS_PENDING_GAPS.md`. Los criterios de §7 no se han certificado uno a uno.
- **Sigue igual:** algunas pestañas y un fichero de test aún llaman «TRS» (Transmissió de Senyals) a bloques de comunicaciones.

---

## 1. Corrección académica esencial: qué significa TRS en la UPC

En el itinerario de Ingeniería Electrónica de Telecomunicación de la UPC / ETSETB:

- **Senyals i Sistemes (SST)**: asignatura 230913.
- **Tractament del Senyal (TRS)**: asignatura **230918**.
- **230914 no es TRS**: corresponde a **Probabilitat i Processos Estocàstics**.

Por tanto, las referencias del repositorio a **«Transmissió de Senyals (TRS)»** y a **«TRS (230914)»** son incorrectas y deben corregirse. La denominación canónica en este proyecto debe ser **TRS — Tractament del Senyal (UPC 230918)**. «Transmisión de señales» puede describir una materia técnica, pero no es el nombre de esta asignatura.

La página de asignaturas de GREELEC describe SST como análisis de señales analógicas y discretas en tiempo y frecuencia, sistemas LTI, convolución, filtrado, modulación, multiplexación, periodicidad, muestreo, aliasing, cuantización, reconstrucción y DFT. Para TRS describe implementación física del procesado, FPGA/DSP/ASIC, filtros digitales, ruido y estabilidad numérica, bancos de filtros, DFT/DCT/KL/STFA/wavelets, compresión de audio/vídeo, OFDM y filtrado Wiener en sensores.

Los apuntes de TRS disponibles en UPCommons organizan además el temario en cinco bloques explícitos: **procesos discretos, detección, estimación, Wiener y filtrado adaptativo**. Es una referencia especialmente útil para completar el temario más allá de los módulos actuales de modulación.

Fuentes oficiales:
- [GREELEC / ETSETB — Pla d'estudis, assignatures](https://greelec.etsetb.upc.edu/ca/pla-destudis/assignatures)
- [UPCommons — Apunts de Tractament del senyal (230918)](https://upcommons.upc.edu/entities/publication/6cab326d-fd69-4bc9-b24d-953717f748c0)
- [ETSETB — Especialidad de Sistemes de Telecomunicació del GRETST](https://telecos.upc.edu/ca/estudis/graus/grau-en-enginyeria-de-tecnologies-i-serveis-de-telecomunicacio/grau-en-enginyeria-de-tecnologies-i-serveis-de-telecomunicacio-sistemes-de-telecomunicacio)
- [ETSETB — Plan de estudios y prerrequisitos](https://telecos.upc.edu/es/shared/estudis/taula_pre_cor_assignatures_grests_basic.pdf)

## 2. Qué existe ya en AcademicCore

La auditoría confirma una base considerable; no procede empezar el laboratorio desde cero ni duplicar MathLab.

### 2.1 Núcleo de Señales y Sistemas

En `src/academic_core/domain/signals/` existen, entre otros:

- Modelo de señal y ejes con origen arbitrario; biblioteca de señales.
- Convolución lineal/circular, correlación, propiedades LTI, ecos y funciones de transferencia en planos (z) y (s).
- Series de Fourier, DFT/FFT, DTFT, lectura inversa de espectros, fuga espectral y ventanas.
- Muestreo, aliasing, reconstrucción, cuantización, STFT/espectrogramas, Welch y remuestreo multirrate.
- Diseño FIR por ventanas y muestreo en frecuencia; estimación de órdenes FIR equirrizados e IIR; Butterworth y SOS.
- Filtro adaptado, estimación de retardo, DTMF/Goertzel, FDM y calculadoras de resolución/dB.
- Síntesis de Fourier, Gibbs, incertidumbre tiempo-frecuencia, audio, dither y cadenas biquad.

La fachada `SignalsService` expone una parte importante de estos motores. No obstante, la presencia de un módulo no demuestra que todos sus modos, parámetros, límites, pasos y salidas estén integrados o certificados.

### 2.2 Bloques añadidos para TRS

Se localizaron estos módulos:

| Módulo | Capacidades visibles en el código | Estado de auditoría |
|---|---|---|
| `trs_analog.py` | AM DSB-LC/DSB-SC, SSB, FM, Carson, coeficientes de Bessel, pre/de-énfasis y SNR post-detección | Implementación presente; requiere endurecimiento y validación física |
| `trs_digital.py` | Códigos de línea, DEP, pulsos RC/RRC, diagrama de ojo, constelaciones y BER/SER analítica | Implementación presente; cobertura incompleta respecto a la cadena TRS completa |
| `trs_advanced.py` | QAM/PSK/APSK, AWGN, CFO, desequilibrio I/Q, ruido de fase, offset DC, compresión Rapp, EVM/MER, persistencia de ojo y Monte Carlo | Implementación presente; no equivale a certificación de todos los modelos |
| `trs_noise_link.py` | Ruido térmico, cascada de Friis, temperatura equivalente, EIRP, pérdida de espacio libre, sensibilidad y balance de enlace | Implementación presente; revisar hipótesis y parámetros |
| `rf_lines.py` | Líneas de transmisión, adaptación simple/doble stub, parámetros S, conversiones de matrices, barridos y Touchstone | Implementación presente; delimitar ownership con CircuitsLab y comunicaciones RF |

**Importante sobre el nombre de los módulos:** los prefijos internos `trs_*` no demuestran que el contenido pertenezca a la asignatura UPC 230918. Los módulos de AM/FM, códigos de línea, constelaciones, BER, Friis y balance de enlace son principalmente modelos de modulación/transmisión y radio; deben mapearse por contenido a *Introducció a les Comunicacions*, *Comunicacions Digitals Avançades* o RF cuando corresponda. No deben contabilizarse como cobertura de TRS 230918 solo por el nombre del archivo. En particular, `trs_noise_link.py` y `rf_lines.py` son bloques de comunicaciones/RF adyacentes, no el núcleo de procesos, estimación y filtrado de TRS. En la misma línea, los docstrings de `trs_analog.py`, `trs_digital.py`, `trs_noise_link.py` y algunos tests siguen expandiendo TRS como «Transmissió de Senyals»: queda pendiente corregir esa nomenclatura y reasignar esos módulos por contenido en una fase de código, no solo en documentación.

El inventario del manual técnico se queda corto: documenta 22 módulos, pero el paquete actual contiene ampliaciones adicionales (audio, síntesis de Fourier/Gibbs, biquad, líneas RF/Touchstone y módulos TRS). Hay que regenerar el inventario desde el árbol real, no mantener una lista histórica a mano.

### 2.3 UI y visualización

`SignalsLabPanel` crea **12 pestañas**, no 10:

1. Muestreo y aliasing.
2. Sistemas LTI y plano Z.
3. Convolución.
4. Diseño de filtros.
5. Radar y filtro adaptado.
6. Cuantización ADC.
7. Modulación y FDM.
8. TRS: constelaciones I/Q y BER.
9. TRS: banda base y diagrama de ojo.
10. TRS: ruido y enlace RF.
11. Laboratorio acústico y audio real.
12. Síntesis de Fourier y Gibbs.

La UI importa 22 widgets gráficos especializados en el código inspeccionado. El manual declara 10 pestañas y 16 motores gráficos: ambas cifras están desactualizadas. La actualización debe distinguir entre pestañas funcionales, widgets reutilizables y exportadores SVG realmente existentes; no convertir el número de imports en una afirmación de cobertura.

### 2.4 Pruebas existentes y estado de certificación

Se localizaron suites específicas de TRS, TRS avanzado, RF/Touchstone, audio, síntesis de Fourier y biquad, además de las suites base de señales. El manual conserva snapshots históricos de 127 y 186 pruebas, y menciona 186 pruebas ejecutadas localmente el 2026-10-23.

**No se ha ejecutado pytest en esta auditoría.** Por tanto:
- 127/127 y 186 pruebas son datos históricos, no resultados del commit auditado.
- No se declara CI actual ni certificación de familia.
- Los nombres de tests, la cantidad de pruebas y los módulos existentes no sustituyen una matriz de cobertura con oráculos independientes.

## 3. Discrepancias documentales y de integración

### 3.1 Catálogo de cobertura obsoleto

`COVERAGE_CATALOG.md` S-01…S-12 mantiene estados de 2026-10-25 que declaran pendientes familias para las que ya existen módulos de dominio, entre ellas muestreo, modulación, diseño de filtros, STFT y multirrate. El propio `PENDIENTES_MOTOR_REDISENO_UI.md` reconoce esta contradicción.

Esto no autoriza a marcar automáticamente esas familias como completas. La reconciliación correcta debe separar:
1. motor implementado;
2. servicio público conectado;
3. interfaz/visualización conectada;
4. pruebas específicas;
5. contraste independiente;
6. validación con ejercicios o fuentes UPC;
7. CI y certificación.

### 3.2 Especificación y manual no sincronizados

- `SIGNALS_LAB.md` contiene lagunas históricas que deben contrastarse con el código actual.
- La tabla de fases SG-0…SG-17 no presenta un estado verificable por fase.
- El manual enumera 10 pestañas/16 motores gráficos, pero el panel crea 12 pestañas e importa 22 widgets.
- Hay nomenclatura incorrecta de TRS y un código de asignatura incorrecto.
- `src/academic_core/domain/signals/README.md` conserva también cifras históricas de pruebas.

### 3.3 Fachada de aplicación incompleta para el bloque TRS

La UI importa y usa directamente varias funciones de dominio avanzadas. La fachada `SignalsService` sí ofrece métodos TRS para AM/FM, Friis, balance de enlace, códigos de línea, diagrama de ojo y otros cálculos, pero la exposición pública no cubre de forma uniforme todo lo que consume la UI: constelaciones avanzadas, impairment chain, EVM/MER, persistencia/máscaras de ojo, Monte Carlo y operaciones RF/Touchstone deben revisarse una por una.

Objetivo: la UI no debería ser la API de facto del dominio. Cada operación que deba ser reutilizable desde Learn, Practice, evaluadores o integraciones debe tener un contrato tipado en el servicio, sin duplicar lógica.

## 4. Hallazgos técnicos que requieren corrección o pruebas dirigidas

Estos son hallazgos de lectura estática; no se han ejecutado para confirmar su impacto en runtime.

1. **Parámetro `t0` de Friis aparentemente ignorado.** `compute_friis_cascade(stages, t0)` recibe `t0`, pero el cálculo de `StageNoise.noise_factor` y `equivalent_temp_k` usa `T0_STANDARD`. Añadir tests con temperaturas de referencia distintas de 290 K y definir un único contrato para ruido y temperatura equivalente.
2. **Línea espectral DC aproximada como un pico de ancho finito.** `compute_line_code_psd` añade un valor arbitrario cerca de (f=0) para representar la delta de Dirac de códigos unipolares. Una línea espectral debe representarse separadamente (peso de delta + PSD continua), no como una banda rectangular dependiente de la malla de frecuencias.
3. **Validación de banda lateral.** `generate_ssb` trata cualquier cadena distinta de `usb` como LSB. Debe aceptar solo USB/LSB y rechazar valores desconocidos.
4. **Validación de bits y resolución temporal.** `generate_line_code_waveform` convierte cualquier valor truthy en bit 1 y corrige silenciosamente `samples_per_bit < 2`. Conviene validar explícitamente bits binarios y parámetros, para evitar que entradas inválidas produzcan una forma de onda aparentemente correcta.
5. **Hipótesis del enlace RF.** `compute_link_budget` utiliza un modelo simplificado de temperatura de sistema y pérdidas. Debe declarar explícitamente qué incluye y qué omite (temperatura de antena, pérdidas previas al LNA, feeder, polarización, lluvia, gases, clutter, fading, disponibilidad, etc.) y no presentarse como un presupuesto completo de enlace en cualquier entorno.
6. **Modelos de constelación y BER.** Separar BER analítica exacta de aproximaciones, mapeo, normalización (E_s/E_b), codificación, sincronización y simulación Monte Carlo. Las comparaciones deben usar el mismo canal, semilla y definición de energía.

## 5. Qué falta para cubrir TRS de forma completa

La brecha principal ya no es añadir otra calculadora de modulación: es cerrar el recorrido desde el proceso estocástico y la estimación hasta la implementación de DSP en hardware.

### 5.1 Procesos discretos y espectro aleatorio
- Procesos WSS, estacionariedad estricta frente a amplia, ergodicidad temporal/de conjunto.
- Autocorrelación y correlación cruzada estimadas; estimadores sesgados/no sesgados y sus intervalos.
- Matrices de covarianza Toeplitz/Hermíticas, semidefinición positiva, autovalores y condicionamiento.
- Procesos AR, MA y ARMA; generación reproducible y análisis de procesos filtrados.
- PSD teórica y estimada, periodograma, Welch, fuga/varianza, resolución y consistencia.
- Relación entrada-salida (S_y(f)=|H(f)|^2S_x(f)) con contraste de potencia temporal y frecuencial.

### 5.2 Detección
- Detectores binarios y M-arios, hipótesis (H_0/H_1), MAP/ML/MAP bayesiano y razón de verosimilitudes.
- Umbral óptimo dependiente de probabilidades a priori y costes; ROC, (P_D), (P_{FA}), (P_M).
- Detección en AWGN y ruido coloreado, filtros adaptados, detección de señales conocidas y desconocidas.
- Detección no coherente/coherente, envolvente, energía, secuencias y señales con incertidumbre de fase.
- Validación Monte Carlo con intervalos de confianza y oráculos analíticos.

### 5.3 Estimación
- Estimadores ML, MAP, mínimos cuadrados, momentos y estimadores lineales.
- Sesgo, varianza, consistencia, eficiencia, MSE y cota de Cramér–Rao.
- Estimación de amplitud, fase, frecuencia, retardo, Doppler, parámetros AR/MA y canal.
- Identificabilidad, observabilidad estadística, incertidumbre y sensibilidad a modelo incorrecto.
- Yule–Walker, Burg y covarianza para modelos AR; comparar métodos y declarar dominios.

### 5.4 Wiener y filtrado óptimo
- Wiener-Hopf, solución FIR/Wiener, filtro causal y no causal.
- Filtrado, predicción y suavizado; error cuadrático medio mínimo.
- Espectros cruzados y autocorrelación; ruido blanco y coloreado.
- Cancelación de ruido/adaptación de referencia y análisis de convergencia.
- Comparación entre filtro ideal, Wiener y métodos adaptativos.

### 5.5 Filtrado adaptativo
- LMS, NLMS, variantes robustas y RLS.
- Convergencia media y media-cuadrática, estabilidad, paso (mu), longitud y condicionamiento.
- Curvas de aprendizaje, misadjustment, exceso de MSE y seguimiento de procesos no estacionarios.
- Cancelación de eco/ruido, identificación de sistemas, predicción y beamforming básico.
- Reproducibilidad por semilla y comparación con solución Wiener óptima.

### 5.6 Transformadas, bancos y compresión
- DCT, KLT/PCA y transformadas wavelet (familias, escalas, reconstrucción y energía).
- Bancos de filtros de análisis/síntesis, reconstrucción perfecta, alias cancellation y polyphase.
- STFT: normalización, COLA/NOLA, ISTFT y reconstrucción; no solo renderizar espectrogramas.
- Compresión de audio e imagen/vídeo: cuantización, asignación de bits, tasa-distorsión, PSNR/SNR y artefactos.
- OFDM: subportadoras ortogonales, IFFT/FFT, prefijo cíclico, PAPR, pilotos, estimación/ecualización de canal, CFO y BER.
- Codificación de canal e interleaving como dependencia de la cadena de comunicaciones, sin confundirlo con la codificación de línea.

### 5.7 Implementación física del DSP
- Aritmética de punto fijo: Q formats, redondeo, truncamiento, saturación/wrap, crecimiento de palabra y escalado.
- Cuantización de coeficientes y estados, ruido de cuantización, ciclos límite y estabilidad numérica.
- Arquitecturas directas, transpuestas, SOS, lattice y polyphase; coste de memoria, multiplicadores y operaciones.
- Latencia, throughput, consumo estimado y restricciones de tiempo real.
- Mapeo conceptual a CPU/DSP/FPGA/ASIC, pipeline, paralelismo, recursos y precisión.
- Comparación float vs fixed-point y error acumulado a lo largo de la cadena.

### 5.8 Sensores y señales multidimensionales
- Procesamiento de señales de sensores, señales multicanal y matrices.
- Filtrado/estimación de profundidad y sensores tipo ToF/Kinect, con modelos de ruido y geometría.
- Calibración, sincronización, fusión y propagación de incertidumbre cuando el problema sea de procesado.
- Frontera con PhysicsLab para el modelo físico del sensor y con CircuitsLab para el front-end electrónico.

## 6. Continuaciones académicas UPC: qué debe venir después de TRS

No se debe convertir SignalsLab en un contenedor de todas las telecomunicaciones. Debe ser el núcleo DSP al que se conectan los laboratorios especializados.

### 6.1 Continuación de procesado de señal en GREELEC
La guía de GREELEC sitúa después de SST/TRS y en asignaturas relacionadas:
- **Introducció als Circuits d'Alta Freqüència**: líneas de transmisión, parámetros distribuidos, adaptación, microstrip, guías, fibra y antenas. Ownership principal: CircuitsLab / PhysicsLab; SignalsLab aporta señales y espectros de entrada/salida.
- **Tractament del Senyal (TRS)**: implementación DSP, filtros, ruido/estabilidad numérica, bancos de filtros, DCT/KL/STFA/wavelets, compresión, OFDM y Wiener. Ownership principal: SignalsLab.
- **Sistemes Digitals Configurables**: sincronización, síntesis, DDS, datapaths, comunicaciones on/off-chip, I²C/CAN/LVDS. Ownership principal: DigitalDesignLab; SignalsLab aporta algoritmos DSP y vectores de verificación.
- **High-Performance Digital Systems**: implementación física de algoritmos de señal y subsistemas de comunicaciones. Ownership compartido SignalsLab + DigitalDesignLab.
- **Disseny de Sistemes de DSP en Temps Real amb FPGAs** (optativa): arquitectura y ejecución temporal del DSP. Ownership compartido SignalsLab + DigitalDesignLab.
- **Sistemes de Mesura**: sensores, adquisición, submuestreo, ADC, interferencias y ruido. Ownership compartido SignalsLab + CircuitsLab/PhysicsLab.
- **Circuits d'Alta Freqüència**: parámetros S, diseño RF y medida. Ownership principal CircuitsLab.
- **Ciència i Enginyeria de Materials** y **Disseny Microelectrònic** son continuaciones de materiales/fabricación/electrónica, no nuevas ramas del motor DSP.

### 6.2 Continuación de la mención GRETST de Sistemes de Telecomunicació
La página de ETSETB enumera como asignaturas obligatorias de la especialidad:
- Comunicacions Digitals Avançades.
- Microones.
- Antenes.
- Radiocomunicacions.
- Comunicacions Òptiques.

Y como optativas o líneas de especialización:
- Disseny de Radioreceptors.
- Laboratori de Comunicacions Mòbils.
- Processament Digital del Senyal en Temps Real.
- Radar.
- Sistemes d'Observació de la Terra i Teledetecció.
- Sistemes de Telecomunicació de Fibra-Òptica per a Internet (IP sobre WDM).
- Sistemes i Dispositius Radio.
- Telecomunicació Espacial.
- Ràdio Cognitiva.

Mapa de ownership recomendado:
- **SignalsLab:** señal, DSP, procesos, detección/estimación, filtros, codificación de línea, modulaciones como modelo de señal, OFDM como capa base de forma de onda, métricas BER/EVM y procesamiento audiovisual.
- **Communications / futuro CommunicationsLab:** cadena de comunicación extremo a extremo, codificación de canal, sincronización, ecualización, acceso múltiple, protocolos de enlace y estándares.
- **CircuitsLab:** RF front-end, amplificadores, mezcladores, PLL, filtros físicos, líneas, parámetros S, adaptación, antenas y microondas.
- **PhysicsLab:** propagación electromagnética, materiales, fotónica, fibra como medio físico y sensores.
- **AerospaceLab:** canal satelital/espacial, presupuesto de enlace espacial, Doppler orbital, latencia, DTN y telecomunicación interplanetaria.
- **DigitalDesignLab:** implementación RTL/FPGA/ASIC, aritmética fija, pipeline, recursos, temporización y verificación hardware.

### 6.3 Orden de implantación propuesto

1. Reconciliar inventario y catálogo S-01…S-12 contra módulos, servicios, UI y tests.
2. Corregir errores y validaciones identificadas en §4; añadir tests de regresión.
3. Completar TRS-1: procesos discretos y PSD; TRS-2: detección; TRS-3: estimación.
4. Completar TRS-4: Wiener; TRS-5: LMS/NLMS/RLS y análisis de convergencia.
5. Completar DCT/KLT/wavelets, bancos de filtros y reconstrucción STFT/ISTFT.
6. Completar OFDM y cadena de comunicaciones con codificación, sincronización y ecualización, coordinado con el futuro bloque de comunicaciones.
7. Completar fixed-point y análisis de implementación DSP en FPGA/DSP/ASIC, coordinado con DigitalDesignLab.
8. Añadir procesamiento audiovisual y de sensores con modelos de datos reproducibles.
9. Cerrar servicio público, Learn/Practice, trazabilidad, oráculos independientes y visualización de cada bloque.
10. Ejecutar suites y gates en el commit final; actualizar estados y cifras con evidencia.

## 7. Criterios de aceptación para declarar TRS completo

- Cada tema oficial de 230918 tiene una fila de cobertura, operación pública, casos normales/límite, hipótesis y estado.
- Los cinco bloques de apuntes UPC (procesos, detección, estimación, Wiener y adaptativo) están cubiertos de forma demostrable.
- DCT, KL/KLT, STFA/STFT, wavelets, bancos de filtros, compresión y OFDM no se consideran cubiertos solo por tener FFT o un diagrama de espectro.
- La implementación fija tiene modelos de error, saturación, estabilidad, latencia y coste.
- Cada operación de la UI está expuesta mediante un servicio tipado cuando deba reutilizarse fuera de la pantalla.
- Las curvas BER, PSD, EVM, ROC, MSE y convergencia se contrastan con soluciones analíticas u oráculos independientes.
- Las simulaciones son reproducibles y declaran semilla, unidades, normalización y modelo de ruido.
- Toda gráfica importante tiene ejes, unidades, leyenda, escala y exportación accesible; las visualizaciones no sustituyen la comprobación numérica.
- No se exige instrumental físico ni prácticas presenciales.
- La certificación se realiza sobre el commit concreto con tests, gates y CI; los recuentos históricos no cuentan como certificación actual.

## 8. Conclusión

AcademicCore ya tiene una base notable de SST y parte de TRS. La deuda real se concentra en la cadena de procesos/detección/estimación/Wiener/adaptativo, transformadas y bancos avanzados, compresión, OFDM y DSP de punto fijo/implementación. Además, hay que corregir la identidad de TRS, reconciliar la cobertura y completar la fachada de aplicación. Las continuaciones de comunicaciones, RF, antenas, óptica, radar y satcom deben conectarse por contratos compartidos, no duplicarse dentro de SignalsLab.
