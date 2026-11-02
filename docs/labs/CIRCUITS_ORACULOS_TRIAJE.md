# Circuitos: triaje por contenido de los ítems «no evaluado» de la matriz

> Cribado **automático** de los 182 ítems de `CIRCUITS_MATRIX.md` sin indicio de oráculo por nombre de fichero. **No es una evaluación ítem por ítem ni cambia el estado de ninguno.** Su fiabilidad se midió a mano en una muestra pequeña (§2) y es mala en ambos sentidos: sobreestima y subestima. Úsese para decidir qué leer primero, no para afirmar que un ítem tiene o no oráculo independiente.

Reproducir: `PYTHONPATH=src python tests/circuits_matriz_triaje.py salida.json` (script `tests/circuits_matriz_triaje.py`; no lo importa ninguna prueba).

## 1. Qué hace y qué significan los niveles

Para cada ítem sin indicio por nombre, mira las **funciones de prueba que citan el símbolo** enlazado y busca en ellas:

* señales fuertes: `ngspice`, `mpmath`, `scipy` (y alias `integrate`/`optimize`/`linalg`/`quad`/`solve_ivp`…), `sympy`, `numpy.linalg`, palabras «oráculo/independiente/segundo camino»;
* señales débiles: `Fraction`/`Decimal`, «forma cerrada/a mano/fórmula», reimplementación en `math`/`np`.

| Nivel | Significado | Ítems |
|---|---|---|
| A | alguna función que cita el símbolo tiene una señal fuerte | 71 |
| B | solo señales débiles | 77 |
| C | funciones que citan el símbolo, sin ninguna señal | 28 |
| D | ninguna función de prueba cita el símbolo por nombre (la prueba lo ejerce de otro modo, p. ej. por `resolver_dc(metodo=…)`) | 6 |
| Total | | 182 |

## 2. Fiabilidad medida (13 ítems leídos a mano, de 182)

Leí la función de prueba que cita el símbolo y juzgué si contrasta con un camino **independiente** del código bajo prueba. Una señal fuerte en *otra* función del mismo fichero cuenta como fallo del triaje.

| Ítem | Nivel del triaje | Lo que hay realmente | Acierto |
|---|---|---|---|
| CI-PW-03 | A | integral con `scipy.integrate.quad` | sí |
| CI-PW-17 | A | ajuste con `np.linalg.lstsq` | sí |
| CI-ME-05 | A | `scipy.optimize.curve_fit` | sí |
| CI-DEV-11 | A | `mpmath` estaba en **otra** función; esta compara con una reimplementación en `float` de la misma fórmula | **no** (sobreestima) |
| CI-PW-22 | A | solo fórmulas `log10` recalculadas; la palabra «oráculo» venía de otro sitio | **no** (sobreestima) |
| CI-AC-23 | B | compara con el banco canónico exacto (otro solucionador) | **no** (subestima) |
| CI-CT-08 | B | compara la UI con la función del dominio: consistencia, no oráculo | sí |
| CI-AC-24 | B | la función citada es una prueba negativa (`UNSUPPORTED`) | no concluyente |
| CI-PW-04 | A (tras afinar la regla) | integral `quad` real. La 1.ª versión lo marcó C por no detectar el alias de scipy; es el ítem que motivó la mejora, así que su acierto actual no cuenta como validación independiente | sí (con esa salvedad) |
| CI-RF-10 | C | ida y vuelta por un modelo de línea de transmisión: camino independiente que el triaje no ve | **no** (subestima) |
| CI-DEV-06 | A (tras afinar la regla) | la señal `scipy` viene de otra función; la que leí recalcula la solución cerrada con `math` (fórmula, no oráculo) | **no** (sobreestima) |
| CI-ME-13 | C | valor del spec y ida y vuelta | sí |
| CI-RF-08 | C | ejemplo numérico del spec | sí |

Resultado con la regla vigente: **7 de 13 aciertos, 5 fallos y 1 no concluyente**; los 5 fallos son 3 sobreestimaciones (DEV-11, PW-22, DEV-06) y 2 subestimaciones (AC-23, RF-10). La muestra es pequeña, la primera mitad se eligió al azar con una semilla y la segunda también, pero PW-04 y DEV-06 se usaron para afinar la regla, así que **no** permite estimar un porcentaje fiable sobre los 182.

## 3. Lo que no se sabe

* Cuántos de los 182 tienen de verdad un oráculo independiente: **no establecido**.
* Los niveles no distinguen un oráculo que contrasta el resultado de uno que solo lo usa.
* Un ítem puede tener varias pruebas; el triaje las mezcla y basta una señal en una función.
* Los 78 ítems con indicio por nombre de fichero tampoco están evaluados ítem por ítem.

## 4. Lista (182 ítems; orden del spec)

| Ítem | Título | Nivel | Funciones que citan el símbolo | Señales |
|---|---|---|---|---|
| `CI-CCE-02` | Resistencia equivalente, serie/paralelo, Δ–Y | B | 7 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-03` | Divisor de tensión y de corriente; efecto de carga | B | 4 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-04` | Fuentes equivalentes, elementos superfluos | C | 2 | — |
| `CI-CCE-05` | Tensiones de nodo (con supernodos y dependientes) | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-06` | Corrientes de malla (supermallas) | D | 0 | — |
| `CI-CCE-07` | Comparar métodos (nodal vs malla vs superposición) | C | 1 | — |
| `CI-CCE-08` | Superposición | D | 0 | — |
| `CI-CCE-09` | Thevenin y Norton | D | 0 | — |
| `CI-CCE-10` | Máxima transferencia de potencia | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-11` | Transferencia de señal: ganancias, Rin, Rout, efectos de carga | A | 39 | ngspice |
| `CI-CCE-12` | Linealidad y sensibilidad básica | C | 18 | — |
| `CI-CCE-13` | Op-amp ideal en zona lineal: configuraciones básicas | B | 8 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-14` | Op-amp con saturación y comparadores; Schmitt; característica de trans | A | 5 | oraculo-declarado |
| `CI-CCE-15` | Diodo ideal y tabla de estados | B | 20 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-16` | Diodo `V_γ` (`+R_s`): característica de transferencia `V_o(V_i)` y señ | B | 5 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-17` | Zener (reguladores) y diodo con tres estados | B | 5 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-18` | Diodo exponencial: punto de trabajo (Shockley) | A | 132 | ngspice |
| `CI-CCE-19` | Recortadores, rectificación elemental y limitadores | B | 18 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-20` | BJT: punto de trabajo en DC (zonas) | B | 20 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-CCE-21` | BJT: diseño del punto de trabajo (elegir R) | A | 5 | oraculo-declarado |
| `CI-CCE-22` | BJT emisor común: pequeña señal, ganancia, `Rin`, `Rout` | A | 37 | ngspice |
| `CI-CCE-23` | EC con `R_E` parcialmente desacoplada | A | 11 | oraculo-declarado |
| `CI-CCE-24` | Potenciómetro en el emisor: hallar el parámetro `x` | C | 5 | — |
| `CI-CCE-27` | Condensadores de acoplo/desacoplo y fuentes DC en pequeña señal | A | 40 | ngspice |
| `CI-CCE-28` | BJT en conmutación (saturación como interruptor) | D | 0 | — |
| `CI-CCE-29` | Característica V-I de bipolos y recta de carga | A | 6 | mpmath |
| `CI-CCE-30` | Errores de intrusismo de instrumentos (multímetro, osciloscopio) | A | 19 | mpmath, oraculo-declarado |
| `CI-CCE-32` | Linealidad y clasificación de teoremas aplicables | C | 23 | — |
| `CI-CCE-33` | Circuitos con varias no linealidades combinadas | A | 118 | ngspice |
| `CI-CCE-34` | Códigos de colores, series E, tolerancias, potencia nominal | B | 11 | (débiles) exacto-Fraction/Decimal |
| `CI-CCE-35` | Práctica con osciloscopio y generador | A | 8 | oraculo-declarado |
| `CI-AC-01` | Linealización: del característico al modelo, punto de trabajo y valide | A | 24 | ngspice |
| `CI-AC-02` | Diodo en pequeña señal (`r_d`) con condensadores de acoplo | A | 36 | ngspice |
| `CI-AC-03` | BJT: modelo de pequeña señal (híbrido-π y T), parámetros | C | 5 | — |
| `CI-AC-04` | MOSFET: punto de trabajo en DC (resolución cuadrática) | A | 7 | oraculo-declarado, scipy-alias |
| `CI-AC-05` | MOS: diseño del divisor de polarización (`R_B/R_A` para `V_GSQ`) | B | 6 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-AC-06` | Etapa fuente común con degeneración: `g_m`, circuito de pequeña señal  | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-07` | `R_in`, `R_out` y ganancia con carga y fuente (modelo de amplificador) | A | 41 | ngspice, oraculo-declarado |
| `CI-AC-08` | Recta de carga en pequeña señal y margen dinámico (MOS) | C | 7 | — |
| `CI-AC-09` | Efecto del punto de conexión del condensador de desacoplo (A↔B) | C | 3 | — |
| `CI-AC-11` | Comprobación de diseño del acoplamiento (`R_g` vs `R_in`, `R_L` vs `R_ | C | 8 | — |
| `CI-AC-13` | Verificación de zona del transistor tras el cálculo (saturación, tríod | B | 11 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-14` | Carga/descarga RC y RL con una conmutación | B | 16 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-15` | Conmutaciones múltiples (t0, t1, retorno) y constantes distintas por t | B | 13 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-16` | Con fuentes de corriente y condensador en estructura mixta (Thevenin d | B | 13 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-17` | RL y estructuras con bobina (corriente continua) | B | 13 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-18` | Dos interruptores con C y L simultáneos (circuitos desacoplados) | B | 13 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-19` | Condensador con diodo: estado antes, justo después, expresión y instan | B | 6 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-20` | Diodos y zener con condensador, dos diodos | B | 6 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-21` | Rectificador con filtro capacitivo: conducción y rizado | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-22` | Instante de cruce: V_C(t*) = umbral | B | 6 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-23` | Circuito transformado de Laplace con condiciones iniciales | B | 18 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-24` | Función de transferencia `H(s)` de un circuito (pasivo, op-amp ideal,  | B | 20 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano |
| `CI-AC-26` | Respuesta libre/forzada, ZIR/ZSR y clasificación según polos | C | 6 | — |
| `CI-AC-29` | Variables de estado: ecuaciones de estado, forma canónica y autovalore | B | 13 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-31` | Respuesta a excitaciones generales (rampa, exponencial, pulsos) y conv | A | 13 | scipy-alias |
| `CI-AC-33` | Potencia compleja, activa y reactiva; potencia entregada por una fuent | B | 9 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-34` | Resonancia serie y paralelo, factor de calidad, sintonizable | B | 9 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-35` | Series de Fourier y señales periódicas a través de filtros | A | 12 | scipy, scipy-alias |
| `CI-AC-37` | Bode inverso: de un diagrama a `H(s)` y diagrama polos-ceros | B | 4 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-38` | Síntesis: proponer un circuito que implemente `H(s)` (sin valores) | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-41` | Tipo de respuesta según relaciones de componentes (efecto de `R_4/R_3` | A | 13 | scipy-alias |
| `CI-AC-43` | Respuesta en frecuencia de la etapa amplificadora con condensadores re | A | 104 | ngspice |
| `CI-AC-44` | Dos puertos y modelo de amplificador (parámetros z, y, h, g, ABCD) | B | 25 | (débiles) exacto-Fraction/Decimal |
| `CI-AC-46` | Cálculo de nota (CCE y AC) | B | 20 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano, reimplementacion-math/np |
| `CI-DEV-01` | Concentración de portadores | A | 11 | mpmath, oraculo-declarado |
| `CI-DEV-02` | ni(T) y temperatura de intrínseco | A | 6 | mpmath, oraculo-declarado, scipy-alias |
| `CI-DEV-03` | Arrastre/difusión y Einstein | B | 7 | (débiles) reimplementacion-math/np |
| `CI-DEV-04` | Resistividad y resistencia de barra | A | 30 | mpmath, oraculo-declarado |
| `CI-DEV-05` | Efecto Hall | C | 8 | — |
| `CI-DEV-06` | Continuidad, longitud de difusión | A | 6 | scipy-alias |
| `CI-DEV-09` | Perfil C-V y extracción de dopaje | B | 11 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-10` | IS y corriente directa | B | 19 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-DEV-11` | Dependencia con T | A | 8 | mpmath |
| `CI-DEV-12` | Control de carga y capacidad de difusión | A | 3 | mpmath |
| `CI-DEV-13` | Conmutación del diodo | D | 0 | — |
| `CI-DEV-14` | Ruptura | B | 11 | (débiles) forma-cerrada/a-mano, reimplementacion-math/np |
| `CI-DEV-15` | Punto de trabajo del diodo (varios modelos) | B | 24 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-16` | Varios diodos (ON/OFF) | B | 16 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-17` | Rectificadores y filtro con condensador | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-18` | Recortadores y sujetadores | A | 15 | oraculo-declarado |
| `CI-DEV-19` | Zener: regulación | B | 4 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-20` | Pequeña señal del diodo | A | 2 | mpmath |
| `CI-DEV-21` | LED/fotodiodo en circuito | B | 6 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-22` | Región de funcionamiento del BJT | B | 6 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-23` | Polarización por divisor (punto Q) | B | 4 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-24` | Corriente de base fija / realimentación colector | A | 8 | oraculo-declarado, scipy-alias |
| `CI-DEV-25` | Saturación y recta de carga | A | 7 | mpmath, oraculo-declarado, scipy-alias |
| `CI-DEV-26` | Pequeña señal y ganancias | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-28` | Conmutación del BJT | D | 0 | — |
| `CI-DEV-29` | Estabilidad térmica y factor S | A | 9 | numpy.linalg, scipy-alias |
| `CI-DEV-30` | Umbral Vt y efecto cuerpo | A | 4 | oraculo-declarado |
| `CI-DEV-31` | Característica ID(VDS, VGS) | C | 3 | — |
| `CI-DEV-32` | Polarización con autopolarización/divisor | A | 6 | oraculo-declarado, scipy-alias |
| `CI-DEV-33` | MOS como interruptor/resistencia (triodo) | B | 5 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-DEV-34` | Inversor y carga activa (MOS) | A | 23 | scipy-alias |
| `CI-DEV-35` | Pequeña señal MOS con gmb | B | 2 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-DEV-36` | Autopolarización JFET | B | 2 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-37` | LED: color y eficiencia | B | 7 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-38` | Fotodetector | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-40` | Láser: umbral y modos | B | 1 | (débiles) exacto-Fraction/Decimal |
| `CI-DEV-41` | Cuestiones cortas (ver §15) | B | 11 | (débiles) exacto-Fraction/Decimal |
| `CI-AN-01` | Ganancias y efecto de carga | A | 20 | mpmath |
| `CI-AN-02` | Cascada de etapas | C | 5 | — |
| `CI-AN-04` | EC con y sin RE | A | 14 | oraculo-declarado |
| `CI-AN-16` | Configuraciones básicas ideales | A | 15 | sympy |
| `CI-AN-17` | Integrador y derivador | A | 57 | mpmath, oraculo-declarado |
| `CI-AN-18` | Instrumentación | A | 9 | sympy |
| `CI-AN-29` | Márgenes de fase y ganancia | B | 14 | (débiles) reimplementacion-math/np |
| `CI-AN-33` | Comparador con histéresis | B | 2 | (débiles) exacto-Fraction/Decimal |
| `CI-AN-42` | Orden de filtro por especificaciones | B | 3 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-AN-43` | Sallen-Key paso bajo | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-AN-48` | Referencia bandgap | B | 4 | (débiles) reimplementacion-math/np |
| `CI-AN-50` | PLL de segundo orden | A | 5 | scipy-alias |
| `CI-AN-51` | Resolución, SNR y ENOB | B | 6 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-AN-52` | DAC R-2R / ponderado | C | 4 | — |
| `CI-AN-53` | ADC SAR/flash/doble rampa | B | 18 | (débiles) exacto-Fraction/Decimal, forma-cerrada/a-mano, reimplementacion-math/np |
| `CI-RF-01` | Conversión dB/dBm/Np y suma de potencias | A | 22 | mpmath |
| `CI-RF-02` | Potencia disponible del generador y adaptación conjugada | C | 1 | — |
| `CI-RF-03` | Parámetros de la línea, bajas pérdidas, `α_c` y `α_d` | A | 21 | oraculo-declarado |
| `CI-RF-04` | Línea con pérdidas: `Z_in`, ondas, tabla de potencias, balance | A | 19 | mpmath, oraculo-declarado |
| `CI-RF-05` | Problema inverso de línea (rama mínima) | B | 2 | (débiles) reimplementacion-math/np |
| `CI-RF-06` | ROE, `\ | C | 8 | — |
| `CI-RF-07` | Transitorio en línea, diagrama de rebotes | A | 4 | oraculo-declarado |
| `CI-RF-08` | Longitud mínima por no solapamiento y lectura de osciloscopio | C | 2 | — |
| `CI-RF-09` | Movimientos en la carta de Smith | B | 7 | (débiles) exacto-Fraction/Decimal |
| `CI-RF-10` | Adaptación con inversor λ/4 | C | 1 | — |
| `CI-RF-11` | Adaptación con stub paralelo/serie, todas las soluciones | C | 2 | — |
| `CI-RF-12` | Adaptación con doble stub y zona prohibida | A | 2 | oraculo-declarado |
| `CI-RF-13` | Red en L con L y C, dos topologías | C | 1 | — |
| `CI-RF-14` | Transformador multisección y ancho de banda | B | 3 | (débiles) reimplementacion-math/np |
| `CI-RF-15` | Cascada ABCD y conversión a S | C | 4 | — |
| `CI-RF-17` | Microstrip: `ε_eff`, `Z₀`, síntesis `W/h`, `λ_g`, longitud física | B | 3 | (débiles) reimplementacion-math/np |
| `CI-RF-20` | Diseño de amplificador (`G_max`, redes de adaptación) | C | 5 | — |
| `CI-RF-21` | Oscilador: condición y arranque | A | 4 | oraculo-declarado |
| `CI-RF-22` | Friis, `T_e`, NF, MDS | B | 5 | (débiles) reimplementacion-math/np |
| `CI-RF-23` | P1dB, IIP₃, SFDR en cascada | B | 5 | (débiles) forma-cerrada/a-mano, reimplementacion-math/np |
| `CI-RF-24` | Guía rectangular: `f_c`, `λ_g`, `Z_TE`, modos | C | 3 | — |
| `CI-PW-01` | Valor medio y eficaz de onda periódica a trozos; FF y CF | A | 11 | mpmath |
| `CI-PW-02` | Rectificador monofásico con filtro C: rizado, conducción, corriente de | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-PW-03` | Rectificador trifásico controlado y solape | A | 3 | oraculo-declarado, scipy-alias |
| `CI-PW-04` | Potencia con armónicos, THD, PF, corrección | A | 2 | scipy-alias |
| `CI-PW-05` | Buck CCM: `V_o`, rizados, `L` y `C` mínimos | A | 8 | oraculo-declarado, scipy-alias |
| `CI-PW-06` | Boost CCM: `D`, corrientes, `ΔV_C` | A | 8 | oraculo-declarado, scipy-alias |
| `CI-PW-07` | Buck-boost, Ćuk, SEPIC | A | 8 | oraculo-declarado, scipy-alias |
| `CI-PW-08` | Frontera CCM/DCM y DCM | A | 8 | oraculo-declarado, scipy-alias |
| `CI-PW-09` | Convertidor con pérdidas y rendimiento | A | 8 | oraculo-declarado, scipy-alias |
| `CI-PW-11` | Flyback, forward | A | 3 | oraculo-declarado, scipy |
| `CI-PW-12` | Push-pull y puentes: balance de flujo | A | 3 | oraculo-declarado, scipy |
| `CI-PW-13` | Inversor SPWM: `m_a`, armónicos, THD, filtro LC | A | 3 | scipy-alias |
| `CI-PW-14` | Promediado y pequeña señal `G_vd(s)` | A | 2 | scipy, scipy-alias |
| `CI-PW-15` | Diseño de inductor con núcleo y entrehierro | C | 2 | — |
| `CI-PW-17` | Pérdidas de núcleo (Steinmetz) y cobre (pelicular) | A | 4 | numpy.linalg, scipy-alias |
| `CI-PW-18` | Pérdidas del MOSFET y diodo | A | 2 | oraculo-declarado, scipy, scipy-alias |
| `CI-PW-21` | Baterías: Peukert, SOC, autonomía | B | 2 | (débiles) reimplementacion-math/np |
| `CI-PW-22` | dB en EMC y blindaje | A | 3 | oraculo-declarado |
| `CI-PW-23` | Acoplamiento capacitivo/inductivo, par trenzado | B | 2 | (débiles) reimplementacion-math/np |
| `CI-PW-24` | Filtros EMI y desacoplo con condensadores reales | A | 2 | oraculo-declarado |
| `CI-PW-25` | Fiabilidad serie/paralelo y Arrhenius | A | 2 | scipy |
| `CI-PW-26` | Tolerancias, series E, peor caso y Monte Carlo | A | 23 | ngspice |
| `CI-ME-01` | Incertidumbre tipo A/B y combinación | A | 66 | oraculo-declarado |
| `CI-ME-02` | Grados efectivos, `k`, `U`, redondeo y balance | C | 1 | — |
| `CI-ME-03` | Monte Carlo de la incertidumbre (GUM-S1) | B | 5 | (débiles) forma-cerrada/a-mano |
| `CI-ME-04` | Ajuste lineal, error de linealidad, intervalo de trabajo | A | 4 | oraculo-declarado, scipy |
| `CI-ME-05` | Ajuste no lineal y linealización | A | 2 | scipy-alias |
| `CI-ME-06` | RTD y NTC: modelos, inversión, linealización | A | 3 | oraculo-declarado, scipy |
| `CI-ME-07` | Termopar con compensación de unión fría y AD590 | A | 1 | oraculo-declarado |
| `CI-ME-09` | Ruido: densidad espectral a valor eficaz y ENBW | A | 3 | scipy-alias |
| `CI-ME-10` | Interferencias, CMRR, PSRR, acoplamiento | B | 2 | (débiles) reimplementacion-math/np |
| `CI-ME-11` | Sondas compensadas, coaxial y tiempo de subida | A | 3 | oraculo-declarado, scipy, scipy-alias |
| `CI-ME-12` | Cuantización, ENOB, SNR | B | 3 | (débiles) exacto-Fraction/Decimal |
| `CI-ME-13` | Lazo 4-20 mA y conversión de escalas | C | 2 | — |
| `CI-ME-14` | Aberrantes (curso y Chauvenet), autocorrelación | B | 3 | (débiles) reimplementacion-math/np |
| `CI-ME-15` | Veracidad, fidelidad, RMSE y corrección de sesgo | B | 1 | (débiles) reimplementacion-math/np |
| `CI-ME-16` | Respuesta temporal del sensor con retardo | A | 1 | oraculo-declarado, scipy, scipy-alias |
| `CI-CT-02` | Polos dominantes, cero adicional, cancelación, retardo | C | 8 | — |
| `CI-CT-03` | Errores en régimen permanente y tipo | B | 20 | (débiles) exacto-Fraction/Decimal |
| `CI-CT-06` | Bode asintótico y real de `L` | B | 17 | (débiles) exacto-Fraction/Decimal, reimplementacion-math/np |
| `CI-CT-07` | Nyquist: `N = Z − P`, márgenes | B | 21 | (débiles) exacto-Fraction/Decimal |
| `CI-CT-08` | Compensador de avance y retardo | B | 19 | (débiles) exacto-Fraction/Decimal |
| `CI-CT-09` | PID y Ziegler-Nichols | C | 4 | — |
| `CI-CT-11` | Realimentación de estado, Ackermann, observador | B | 15 | (débiles) exacto-Fraction/Decimal |

## 5. Lectura manual de los ítems de nivel C y D (2026-11-02)

> Lectura **humana-asistida y parcial**: de cada ítem se leyó **la primera o las dos primeras funciones de prueba que citan el símbolo** (en `D`, las pruebas que lo ejercen por otro camino). Varios ítems tienen muchas más (p. ej. `CI-CCE-12`: 18; `CI-CCE-32`: 23). «Sin oráculo visto» significa **no visto en lo leído**, no «no existe». El juicio es de quien lo leyó y no está contrastado por una segunda persona. No cambia el estado de ningún ítem en `CIRCUITS_MATRIX.md`.

El triaje regenerado hoy (`PYTHONPATH=src python tests/circuits_matriz_triaje.py`) da **175** ítems sin indicio por nombre (A 73, B 70, C 26, D 6), no los 182 / 28 / 6 de §1: se añadieron pruebas desde que se escribió. Las tablas de §1 y §4 **no se han regenerado** y conservan las cifras antiguas.

### 5.1 Nivel D (6 ítems; la prueba ejerce el símbolo por otro camino)

| Ítem | Qué hay | Juicio |
|---|---|---|
| `CI-CCE-06` | `resolver_dc(metodo="MALLAS")` sobre la doble malla, valores a mano (16/3 V, 5/3 A) | forma cerrada a mano, **un solo circuito**. `metodo_mallas` **rechaza fuentes de corriente**: las supermallas del título no están (límite declarado en la matriz el 2026-11-02) |
| `CI-CCE-08` | `resolver_dc(metodo="SUPERPOSICION")`, mismo circuito | igual: un caso a mano; el sello cruza NODAL↔MNA |
| `CI-CCE-09` | Thevenin/Norton del divisor (8 V, 4/3 kΩ; 6 V, 1 kΩ) | forma cerrada a mano, dos circuitos |
| `CI-CCE-28`, `CI-DEV-28` | `solve_conmutacion_bjt`: tiempos del libro y segundo camino por el motor de transitorios | segundo camino **interno** (otro solucionador del repo); la fórmula esperada reescribe la ecuación. Sin ngspice |
| `CI-DEV-13` | `solve_conmutacion` (diodo): `t_s = τ_F·ln(1+I_F/I_R)`, `t_f = ln2·R·C` | igual que el anterior |

### 5.2 Nivel C (26 ítems)

**Segunda vía independiente observada (8)**

| Ítem | Contra qué se contrasta |
|---|---|
| `CI-AC-26` | ZIR/ZSR en los cuatro regímenes contra `scipy` (`_scipy_vc`, rel 1e-8). El triaje no lo vio: el alias no coincide con sus patrones |
| `CI-AN-52` | DAC R-2R con tolerancias contra una escalera en `numpy` (pesos, INL, DNL; rel 1e-8…1e-10) |
| `CI-RF-20` | ejemplo del spec (Δ=0,1; K=3; Gmax=6,86) y adaptación conjugada contra `numpy` |
| `CI-AC-03` | `gm`, `rπ` contra `solve_small_signal_ac` (MNA), rel 1e-6; `re = VT/IE` a mano |
| `CI-AC-09` | `Av0` de A y B contra el motor completo, rel 2e-3 |
| `CI-RF-10` | `λ/4` verificado por ida y vuelta en el modelo de línea de transmisión |
| `CI-RF-11` | cada solución de stub devuelta se comprueba por el modelo de línea. **No se comprueba que estén todas** |
| `CI-RF-13` | cada solución L-C se comprueba por la cascada ABCD directa. **No se comprueba que estén las dos topologías**, solo que haya soluciones |

**Forma cerrada o valor de referencia a mano (10)**: `CI-CCE-04` (`I·(R∥RL)`, `5·3/4`; un caso por configuración), `CI-AC-11` (rel 1e-24; solo vistos 2 de 8), `CI-AN-02` (cascada con carga; `_cerca` sí contiene el `assert`), `CI-DEV-05` (Hall, `R_H = V_H·t/(I·B)`), `CI-DEV-31` (ley cuadrática con λ en 2 puntos), `CI-RF-06` (Γ recalculada a mano; lo comparado es la cadena de la explicación con `vswr`), `CI-RF-08` (valor del spec, 0,2998 m), `CI-RF-24` (WR90, `fc = 6,557 GHz`, `vp·vg = c²`), `CI-ME-13` (`P = (I−4)/16·Pmax` e ida y vuelta), `CI-CT-02` (polos −1 y −10, módulo 5; rel 1e-9).

**Sin oráculo independiente visto en lo leído (8)**

| Ítem | Qué se vio |
|---|---|
| `CI-CCE-07` | comprueba que el selector devuelve `MILLMAN`, coste 1 y un motivo; no que la elección sea la correcta |
| `CI-CCE-12` | la prueba declara comparar «con el resultado del propio motor, no una segunda vía»; otra es de rendimiento |
| `CI-CCE-32` | clasificación por homogeneidad sobre los modelos del propio repo (conductual), sin referencia externa |
| `CI-RF-02` | `conjugate_match` es la identidad `Zs → Zs*`; no se vio nada de la potencia disponible del título |
| `CI-RF-15` | la función leída comprueba determinismo y asociatividad de `cascade_abcd`; no se vio la conversión a S |
| `CI-PW-15` | las esperadas reescriben la misma fórmula del spec (`N = L·Ipk/(Bmax·Ae)`) |
| `CI-ME-02` | el motor se compara con una segunda entrada al **mismo** motor («one engine, no second GUM») |
| `CI-CT-09` | UI contra la función de dominio (consistencia) |

### 5.3 Qué cambia respecto a §2 y qué sigue sin saberse

* El triaje **subestimó** en `CI-AC-26`, `CI-AN-52` y `CI-RF-20` (oráculo `scipy`/`numpy` real que no detectó) y en `CI-RF-10` (ya anotado). No encontré una **sobreestimación** nueva en estos 32 ítems, pero esos ítems por definición no tenían señal fuerte: la sobreestimación (§2) afecta a A y B, que no se han leído aquí.
* Siguen sin leerse en esta pasada los 70 ítems de nivel B y los 73 de nivel A.
* No se ha comprobado la **completitud** de ningún conjunto de soluciones («todas las soluciones», «dos topologías») ni la **cobertura de dominio** (singularidades, estabilidad numérica).

## 6. Muestra sembrada de los niveles A y B (2026-11-02)

> **Es una muestra, no una revisión de los 143 ítems.** 15 ítems de nivel A y 15 de nivel B elegidos con `random.Random(20261102)` sobre el triaje regenerado (A 73, B 70). De cada uno se leyó **la primera función de prueba que cita el símbolo y contiene la señal que decide el nivel** (hasta 14 líneas; en un caso, el resto de la función). Con 15 ítems por nivel, los porcentajes son indicativos y **no** admiten intervalos de confianza útiles. El juicio es de quien lo leyó y no está contrastado por una segunda persona. No cambia el estado de ningún ítem.

Muestra A: `CI-RF-21`, `CI-AC-18`, `CI-ME-16`, `CI-CCE-14`, `CI-AN-16`, `CI-PW-06`, `CI-AC-15`, `CI-CCE-29`, `CI-PW-04`, `CI-PW-13`, `CI-PW-18`, `CI-AC-43`, `CI-PW-03`, `CI-PW-11`, `CI-DEV-30`.
Muestra B: `CI-AN-53`, `CI-DEV-37`, `CI-ME-03`, `CI-DEV-10`, `CI-CCE-03`, `CI-RF-05`, `CI-AC-22`, `CI-DEV-09`, `CI-AC-20`, `CI-AC-21`, `CI-RF-17`, `CI-PW-21`, `CI-AC-19`, `CI-CCE-34`, `CI-DEV-33`.

### 6.1 Nivel A (señal fuerte): 11 de 15 con oráculo independiente real

| Veredicto | Ítems | Detalle |
|---|---|---|
| Oráculo independiente real | `CI-RF-21` (identidad `Γ ↔ Z` recalculada aparte), `CI-AC-18`, `CI-AC-15` (x(∞) y Rth por DC y Thévenin), `CI-ME-16` (`brentq` de scipy), `CI-CCE-14` (barrido numpy con memoria), `CI-AN-16` (`sympy.limit`), `CI-PW-06` (`expm` de scipy), `CI-CCE-29` (Shockley en mpmath), `CI-PW-04` y `CI-PW-03` (`integrate.quad`), `CI-PW-13` (funciones de Bessel de scipy) | 11 |
| Parcial | `CI-PW-18` (cierres a mano del spec y un `quad` para la conducción), `CI-PW-11` (cierres a mano y un balance de energía), `CI-AC-43` (ngspice real, ver §6.3) | 3 |
| **No independiente (sobreestimado)** | `CI-DEV-30`: recalcula con constantes la misma fórmula de `Vt` y `γ`; «oráculo» está en el nombre de la prueba | 1 |

### 6.2 Nivel B (solo señales débiles): 2 de 15 tenían un oráculo real

| Veredicto | Ítems |
|---|---|
| Oráculo independiente real que el triaje no vio (subestimado) | `CI-ME-03` (Monte Carlo sembrado contra el GUM analítico, 1 %), `CI-DEV-09` (`np.polyfit`) |
| Valor o forma cerrada a mano / referencia | `CI-AN-53`, `CI-DEV-37`, `CI-DEV-10`, `CI-CCE-03`, `CI-AC-21`, `CI-DEV-33`, `CI-AC-22`, `CI-AC-20`, `CI-AC-19` |
| Reimplementa la misma fórmula o es trivial | `CI-RF-05`, `CI-RF-17` (Hammerstad), `CI-PW-21` (Peukert), `CI-CCE-34` (serie E: solo `4k7 → 4700`) |

### 6.3 Hallazgos que no son de nivel

1. **Una misma función de prueba sostiene varios ítems.** `test_clamp_parte_en_t_estrella_y_clava` es la que decide `CI-AC-19`, `-20` y `-22`; `test_treball_1` (un solo tramo) decide `CI-AC-15` y `CI-AC-18`. El oráculo es real, pero esa función **no ejerce lo que dicen los títulos**: «conmutaciones múltiples», «dos interruptores», «zener, dos diodos». Es una cobertura de ítem inferida por nombre de símbolo, no por alcance. Qué otras funciones los cubren no se comprobó.
2. **Contraste con ngspice que pasa en silencio.** `tests/test_f8j_small_signal_ac.py` (5 apariciones de `if ng_exe:`; el ítem `CI-AC-43` lo cita) ejecuta el contraste solo si encuentra ngspice y, si no, la prueba **pasa sin contrastar nada**. Es el patrón que `AGENTS.md` pide evitar (un verificador no debe convertir «no pude comprobar» en éxito). Además usa **un diodo a 1 kHz**, no la «respuesta en frecuencia de la etapa» del título. Es una prueba F8: **no se ha modificado** (§21.3 d). El patrón no se repite en otros ficheros: 97 usan `skip` explícito.
3. **Rutas locales de Windows** (`C:\Users\dmart\…`) como primera candidata de ngspice en ese mismo fichero. Inocuo en Linux, pero acopla la prueba a una máquina.

### 6.4 Fiabilidad del triaje, ahora con 43 ítems leídos (13 de §2 + estas 30)

* Nivel A: en esta muestra, 11 de 15 con oráculo real, 3 parciales, 1 sobreestimado. Sumado a §2 (DEV-11, PW-22 y DEV-06 sobreestimados), el nivel A **sobreestima en una fracción no despreciable**; con estas muestras no se puede acotar cuánto.
* Nivel B: 2 de 15 tenían un oráculo real (más AC-23 de §2): el nivel B **subestima en una minoría**.
* **Sin leer** tras esta pasada: 58 ítems de nivel A y 55 de nivel B (los de la muestra se leyeron a medias: una función por ítem).
