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
* **Sin leer** tras esta pasada: 58 ítems de nivel A y 55 de nivel B (los de la muestra se leyeron a medias: una función por ítem). **Superado por §7** (leídos después; allí se corrige también la cuenta, que son 53 y 52).

## 7. Lectura de los 105 ítems restantes de los niveles A y B (2026-11-02)

> **Alcance exacto.** Son los ítems de nivel A (53) y B (52) del triaje regenerado que no se habían leído en §2 ni en §6 (A: 73 − 15 de §6 − 5 de §2 = 53; B: 70 − 15 de §6 − 3 de §2 = 52). La cifra «58 + 55 = 113» de §6.4 no descontaba los 8 ítems de §2 que son de nivel A o B. De cada ítem se leyó **la función de prueba que cita el símbolo con más palabras de señal** y, si la primera tenía menos de 400 caracteres, también la siguiente (hasta 20 líneas útiles cada una). **No se leyeron todas las funciones que citan cada símbolo** (hay ítems con entre 1 y 66). El juicio es de una sola lectura y no está contrastado por una segunda persona.
>
> **Sesgo conocido.** Se mostró primero la función con más palabras de señal (`ngspice`, `scipy`, `oráculo`…). Eso tiende a **favorecer** al ítem (se ve su mejor prueba) y, cuando varios ítems comparten símbolo, se vuelve a ver **la misma función**; en ese caso el veredicto es `G`. Puede haber otras funciones que sí ejerzan lo que el título dice. Este recuento **no** cambia el estado de ningún ítem en `CIRCUITS_MATRIX.md` ni prueba que el resultado de ninguno sea correcto.

Claves: `I` oráculo independiente real visto en la función leída · `M` valor o forma cerrada a mano, o ejemplo numérico del spec (verificación real, pero sin segunda implementación) · `R` reescribe la misma fórmula del código o es trivial · `P` parcial (oráculo real solo para una parte del ítem) · `G` la función vista es genérica y compartida, no ejerce lo que dice el título · `N` sin oráculo ni valor contrastado en lo leído.

### 7.1 Resultado

| Nivel del triaje | Ítems | `I` | `M` | `P` | `G` | `R` | `N` |
|---|---|---|---|---|---|---|---|
| A (señal fuerte) | 53 | 33 | 4 | 5 | 8 | 3 | 0 |
| B (solo señales débiles) | 52 | 5 | 31 | 3 | 0 | 6 | 7 |
| Total | 105 | 38 | 35 | 8 | 8 | 9 | 7 |

* **Nivel A**: 33 de 53 (62 %) con oráculo independiente visto; 8 más son `G` (el oráculo es real pero de otra cosa); solo 3 son `R` (`CI-CCE-21`, `CI-DEV-12`, `CI-ME-07`: «oráculo» en el nombre y fórmula reescrita). Por el sesgo de selección de arriba, el 62 % es una **cota optimista**, no una estimación.
* **Nivel B subestima**: 5 de 52 (10 %) tenían oráculo real que el triaje no vio (`CI-CCE-24`, `CI-AN-51`, `CI-RF-14`, `CI-RF-23`, `CI-ME-14`); 31 tienen valor a mano o del spec; 13 son `R` o `N`.
* **Los 7 `N`** son los más débiles: `CI-CCE-16`, `CI-AC-33`, `CI-AC-34`, `CI-AC-37`, `CI-AC-38`, `CI-AN-29`, `CI-CT-06`. En lo leído solo hay excepciones, cadenas de texto o consistencia de la traza con el propio motor. Eso no prueba que no exista otra función mejor.
* **Funciones compartidas** (la misma prueba sostiene varios ítems sin ejercer sus títulos): `test_treball_1` (`CI-AC-14/16/17`), `test_j9_shockley_diode_small_signal` (`CI-CCE-27`, `CI-AC-02`), `test_semiconductor_de_ci8_contra_mpmath` (`CI-DEV-01/02/04`), `test_ccm_contra_expm_de_scipy` (`CI-PW-05/07/08/09`), `test_realimentacion_colector_oraculo_implicito` (`CI-DEV-24/25`), `test_rin_contra_el_motor` (`CI-CCE-23`, `CI-AN-04`), `test_e01_c01_bisection_steps_and_checks` (`CI-AN-29`, `CI-CT-06`), `test_cd_identidades` (`CI-DEV-12/20`).

### 7.2 Tabla por ítem

| Ítem | Nivel | Veredicto | Qué se vio |
|---|---|---|---|
| `CI-CCE-02` | B | `M` | Fraction a mano (suma, suma de inversos); Δ–Y no visto |
| `CI-CCE-05` | B | `M` | valor fijo -135/100 de una cadena de fuentes; supernodos/dependientes no vistos |
| `CI-CCE-10` | B | `M` | forma cerrada a mano (Pmax, η=1/2) solo con carga adaptada |
| `CI-CCE-11` | A | `I` | ngspice real como oráculo de measure_port/Q (transferencia_mna no vista) |
| `CI-CCE-13` | B | `M` | ganancias -10 y 11 a mano |
| `CI-CCE-16` | B | `N` | solo se vio rechazo de fuente inexistente y un "4.3" en un texto; sin oráculo visto |
| `CI-CCE-17` | B | `M` | fórmulas de Kirchhoff a mano con approx |
| `CI-CCE-20` | B | `M` | valores del spec (1,324 mA, -112,7) |
| `CI-CCE-21` | A | `R` | "oráculo" solo en el nombre; reescribe las ecuaciones de diseño (sobreestimado) |
| `CI-CCE-22` | A | `I` | ngspice real (J10 npn EC), 1 kHz, tolerancia 1e-4 |
| `CI-CCE-23` | A | `I` | Rin del EC comparado con el MNA de pequeña señal (1e-24); el "oráculo" es el motor MNA frente a fórmula en Decimal |
| `CI-CCE-24` | B | `I` | ida y vuelta contra el motor MNA: el x devuelto se mete en el circuito y se mide la ganancia (subestimado por el triaje) |
| `CI-CCE-27` | A | `G` | ngspice real (J9), pero la función es genérica: diodo a 1 kHz, no los condensadores de acoplo del título |
| `CI-CCE-35` | A | `I` | barrido numérico independiente (_barrido) de media, Vrms y Vpp |
| `CI-AC-01` | A | `G` | la función vista es de resonancia con ngspice; no ejerce la linealización del título |
| `CI-AC-02` | A | `I` | ngspice real (J9) para el diodo en pequeña señal |
| `CI-AC-04` | A | `I` | raíz por brentq de scipy frente a la solución cuadrática |
| `CI-AC-05` | B | `M` | valores a mano (VGSQ=1+√0,5; serie E 47/33) |
| `CI-AC-06` | B | `M` | gm y ro a mano con tolerancia 1e-3 |
| `CI-AC-07` | A | `I` | ngspice real para measure_port (Rin/Rout no vistos) |
| `CI-AC-08` | B | `P` | frontera de región contra mos_region del propio motor (módulo distinto, mismo autor del modelo) |
| `CI-AC-13` | B | `M` | frontera V_DS=V_GS−V_T comprobada a ±1e-6 con mos_region |
| `CI-AC-14` | A | `I` | RK4 y resolver_dc como segundo camino, un solo tramo (test_treball_1, compartida con AC-15/16/18) |
| `CI-AC-16` | A | `I` | misma función test_treball_1: real, pero no ejerce "estructura mixta" más allá de ese caso |
| `CI-AC-17` | A | `I` | test_treball_1 compartida (RK4 + resolver_dc); trata un caso con bobina y el título es "estructuras con bobina" |
| `CI-AC-29` | B | `M` | ida y vuelta TF→SS→TF con coeficientes exactos; sin oráculo externo; autovalores=polos no visto |
| `CI-AC-31` | A | `I` | scipy.signal.lsim con 160001 puntos, tolerancia 2e-4 |
| `CI-AC-33` | B | `N` | solo se vio rechazo de resultados no resueltos; sin contraste de potencias |
| `CI-AC-34` | B | `N` | solo se vieron dos errores de uso (excepciones); sin valor contrastado en lo leído |
| `CI-AC-35` | A | `I` | scipy.signal.freqs frente a H(nw0), 1e-9 |
| `CI-AC-37` | B | `N` | solo comprueba k=100 y una nota de texto; la forma de H(s) no se contrasta en lo leído |
| `CI-AC-38` | B | `N` | solo busca cadenas de texto en la salida (propuesta cualitativa) |
| `CI-AC-41` | A | `I` | scipy.freqs y MNA complejo del motor frente a la H(s), 1e-12/1e-6 |
| `CI-AC-44` | B | `M` | parámetros z de una red R exactos con Fraction hechos a mano; y, h, g, ABCD no vistos |
| `CI-AC-46` | B | `M` | nota calculada a mano (119/20); reglas de la guía; oráculo = aritmética del enunciado |
| `CI-DEV-01` | A | `I` | mpmath.findroot de la ecuación de neutralidad, 1e-25 |
| `CI-DEV-02` | A | `G` | misma función que DEV-01: no ejerce ni(T) ni la temperatura de intrínseco |
| `CI-DEV-03` | B | `R` | reescribe las mismas fórmulas en float (K_B·T/q, Einstein); sin fuente independiente de datos |
| `CI-DEV-04` | A | `G` | misma función mpmath de portadores que DEV-01/02; no ejerce resistividad ni resistencia de barra |
| `CI-DEV-12` | A | `R` | mpmath solo hace la aritmética de la misma fórmula (τ=W²/2D, Cd=τI/Vt); el oráculo no es independiente (sobreestimado) |
| `CI-DEV-14` | B | `M` | valores de libro (5e-3) y fórmula de Sze reimplementada en la prueba |
| `CI-DEV-17` | B | `M` | Vp=12√2 y rizado calculados a mano |
| `CI-DEV-18` | A | `I` | barrido numpy de 400001 puntos para la fracción recortada |
| `CI-DEV-19` | B | `P` | propiedades y un caso límite autoconsistente (Iz=5 mA en Rs_max); sin valor externo |
| `CI-DEV-20` | A | `G` | función de Cd; no ejerce los parámetros de pequeña señal del diodo (rd) |
| `CI-DEV-21` | B | `M` | R=300 Ω y 333,3 Ω a mano |
| `CI-DEV-22` | B | `M` | tabla de regiones y frontera V_BE=Vγ definidas a mano |
| `CI-DEV-23` | B | `M` | ejemplo numérico del spec (1,324 mA; 7,755 V) |
| `CI-DEV-24` | A | `I` | raíz de la ecuación de lazo con brentq (scipy), independiente de la fórmula de diseño |
| `CI-DEV-25` | A | `G` | misma función que DEV-24; no ejerce recta de carga ni saturación |
| `CI-DEV-26` | B | `M` | gm y rπ a mano (1e-3) |
| `CI-DEV-29` | A | `I` | numpy.linalg.solve del sistema de polarización a dos temperaturas, 1e-9 |
| `CI-DEV-32` | A | `I` | brentq (scipy) sobre la ecuación de autopolarización, descarta raíz espuria |
| `CI-DEV-34` | A | `I` | brentq frente a VOL y VM del inversor MOS |
| `CI-DEV-35` | B | `R` | gm y gmb reescritos en math con la misma fórmula del efecto sustrato |
| `CI-DEV-36` | B | `M` | ID≈2,147 mA a mano (1e-3) |
| `CI-DEV-38` | B | `M` | responsividad fijada como constante numérica; sin fuente externa |
| `CI-DEV-40` | B | `M` | modo de cavidad por aritmética sencilla; solve_laser (umbral) no visto |
| `CI-DEV-41` | B | `P` | verifica_banco contrasta las 180 variantes con el motor del repo (otro camino, no oráculo externo) |
| `CI-AN-01` | A | `P` | mpmath real, pero solo para calc_db; efecto de carga y divisor no vistos |
| `CI-AN-04` | A | `I` | misma prueba que CCE-23: Rin contra el MNA y fórmula en Decimal |
| `CI-AN-17` | A | `I` | mpmath.odefun de la ecuación diferencial con deriva, 1e-10 |
| `CI-AN-18` | A | `I` | sympy.limit (A→∞) y sustitución en la nodal simbólica, 1e-25 |
| `CI-AN-29` | B | `N` | compara la traza de bisección con margins() del propio motor; sin referencia externa |
| `CI-AN-33` | B | `M` | Vth=1,1818… (13·10/110) a mano |
| `CI-AN-42` | B | `M` | N=4 y As(N−1)<20 por cálculo manual |
| `CI-AN-43` | B | `M` | R=1/(2πfC) y K=1,5858 a mano |
| `CI-AN-48` | B | `M` | ejemplo numérico del spec (K≈23,2) más fórmula reescrita con math |
| `CI-AN-50` | A | `I` | scipy.integrate.solve_ivp del lazo de fase, 1e-5 |
| `CI-AN-51` | B | `I` | FFT de numpy para el SNR (subestimado por el triaje) |
| `CI-RF-01` | A | `P` | mpmath real solo para calc_db; neper y suma de potencias no vistos |
| `CI-RF-03` | A | `P` | la función vista es una propiedad de pasividad; las aproximaciones α_c/α_d de bajas pérdidas no se vieron |
| `CI-RF-04` | A | `I` | oráculo mpmath independiente de ondas, potencias y balance, 1e-22 |
| `CI-RF-07` | A | `P` | la prueba solo mira el sello y un rechazo; el FDTD está dentro del segundo camino del motor, no en la prueba |
| `CI-RF-09` | B | `M` | propiedades geométricas conocidas (|Γ| constante, giro 2βl) |
| `CI-RF-12` | A | `I` | re-evaluación independiente con numpy de la condición de adaptación para cada solución |
| `CI-RF-14` | B | `I` | Γ de la cascada reevaluado en banda con función propia (subestimado) |
| `CI-RF-22` | B | `R` | fórmula de Friis reescrita en la prueba |
| `CI-RF-23` | B | `I` | composición de polinomios con numpy (subestimado) |
| `CI-PW-01` | A | `M` | V/√2 y cuadrada=pico; la señal fuerte está en otra función |
| `CI-PW-02` | B | `M` | misma prueba que DEV-17: Vp=12√2 a mano; conducción y corriente de pico no vistas |
| `CI-PW-05` | A | `I` | expm de scipy (CCM, buck/boost/buckboost) frente a la media y el rizado |
| `CI-PW-07` | A | `P` | el oráculo scipy cubre buckboost; Ćuk y SEPIC solo tienen relaciones a mano (test_buckboost_cuk_sepic_relaciones, no leída entera) |
| `CI-PW-08` | A | `G` | misma función scipy CCM; la frontera CCM/DCM y el DCM no se ejercen ahí |
| `CI-PW-09` | A | `G` | misma función scipy CCM; pérdidas y rendimiento no se ejercen ahí |
| `CI-PW-12` | A | `M` | Vo, Vds y Vo(DCM) calculados a mano; Vo_sim a 1 % es la simulación interna del motor |
| `CI-PW-14` | A | `I` | scipy.signal.ss2tf para ganancia, w0, Q y cero RHP, 1e-9 |
| `CI-PW-23` | B | `R` | fórmulas reescritas con math/numpy (ωCRV, ωM·I) y valores del spec |
| `CI-PW-24` | A | `I` | barrido denso con numpy del |Z| paralelo para hallar la antirresonancia (2 %) |
| `CI-PW-25` | A | `M` | R y MTBF por fórmulas a mano (inclusión-exclusión); el nombre dice "enumeración", no hay enumeración en lo leído |
| `CI-PW-26` | A | `I` | ngspice real por esquina del peor caso (1e-6); calc_tolerancias no visto |
| `CI-ME-01` | A | `M` | combinación de incertidumbres de un cociente por forma cerrada a mano |
| `CI-ME-04` | A | `I` | numpy.polyfit exhaustivo sobre todos los tramos contiguos |
| `CI-ME-06` | A | `I` | NTC: valores del spec más segunda derivada de V(T) por diferencias finitas; RTD no visto |
| `CI-ME-07` | A | `R` | "oráculo" solo en el nombre; G, R2/R1, Rc reescritos a mano con la misma fórmula (sobreestimado) |
| `CI-ME-09` | A | `I` | scipy.integrate.quad del ENBW de Butterworth, 1e-8 |
| `CI-ME-10` | B | `R` | fórmulas del spec reescritas (ωCRV, CMRR, PSRR) |
| `CI-ME-11` | A | `I` | scipy.signal.step de la cascada de dos polos para el tiempo de subida |
| `CI-ME-12` | B | `M` | LSB=5/1024 y SQNR=6,02N+1,76 a mano |
| `CI-ME-14` | B | `I` | numpy.percentile y scipy.stats.norm frente a Chauvenet, IQR y r1 (subestimado) |
| `CI-ME-15` | B | `R` | definiciones triviales (sesgo, RMSE, MAE) recalculadas con numpy |
| `CI-CT-03` | B | `M` | Kv=K/2 por definición del tipo de sistema |
| `CI-CT-06` | B | `N` | misma prueba que AN-29: traza de bisección frente a margins() del propio motor |
| `CI-CT-07` | B | `M` | puntos de Nyquist calculados a mano, 1e-12 |
| `CI-CT-11` | B | `M` | K=(18,6) por colocación de polos calculado a mano (s²+9s+20); la prueba también compara con place_poles |

### 7.3 Qué cambia respecto a §6.4 y qué sigue sin saberse

* Tras esta pasada se ha leído, al menos en una función, **cada uno de los 175 ítems** del triaje (A 73, B 70, C 26, D 6). Son una o dos funciones por ítem, no todas las que lo citan.
* Las cifras de §6.4 («58 de A y 55 de B sin leer») quedan **superadas por esta sección**; no se reescribieron.
* **No se ha comprobado**: que las pruebas pasen (esta pasada no ejecutó la suite), la completitud de ningún conjunto de soluciones, la cobertura de dominio (singularidades, estabilidad numérica), ni que un `I` cubra el ítem entero (un oráculo real puede cubrir una sola configuración).
* `CI-DEV-41` (`verifica_banco`) contrasta con el motor del propio repo, no con una fuente externa: es un segundo camino, no un oráculo independiente.
* El nombre `test_*_oraculo_*` y la palabra «oráculo» en comentarios **no** bastan como señal: sobreestimaron `CI-CCE-21`, `CI-DEV-12` y `CI-ME-07`.
