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

> **Alcance exacto.** Son los ítems de nivel A (53) y B (52) del triaje regenerado que no se habían leído en §2 ni en §6 (A: 73 − 15 − 5; B: 70 − 15 − 3). La cifra «58 + 55 = 113» de §6.4 no descontaba los 8 ítems de §2 que son A o B. De cada ítem se leyeron **todas las funciones de prueba que citan por nombre alguno de sus símbolos enlazados** (873 funciones únicas, 8 808 líneas, 92 ficheros; 1 213 pares ítem-función). Una primera pasada con solo 1–2 funciones por ítem cambió de veredicto en **24 de 105** al leer el resto; esta tabla es la de la lectura completa.
>
> **Límites.** (1) Se leyó lo que **cita el símbolo**; las pruebas que ejercen el ítem por otra entrada (p. ej. `resolver_dc(metodo=…)`) solo se miraron donde se sospechó (`CI-CCE-05`). (2) Leer una prueba no es ejecutarla: no se corrió la suite en esta pasada. (3) Una sola lectura, sin segunda persona; el juicio entre `I`, `M` y `R` es mío. (4) Un `I` significa que **alguna** función contrasta **algo** del ítem con una vía independiente; no que cubra todo el título. (5) No cambia el estado de ningún ítem de `CIRCUITS_MATRIX.md`.

Claves: `I` oráculo independiente visto (herramienta externa, otro motor del repo, método distinto o fuerza bruta) · `M` valor o forma cerrada a mano, o ejemplo del spec · `R` reescribe la misma fórmula o es trivial · `P` parcial: oráculo real solo para una parte del título · `G` función genérica compartida · `N` sin oráculo ni valor contrastado.

### 7.1 Resultado

| Nivel del triaje | Ítems | `I` | `M` | `P` | `G` | `R` | `N` |
|---|---|---|---|---|---|---|---|
| A (señal fuerte) | 53 | 37 | 6 | 6 | 1 | 3 | 0 |
| B (solo señales débiles) | 52 | 10 | 31 | 3 | 0 | 6 | 2 |
| Total | 105 | 47 | 37 | 9 | 1 | 9 | 2 |

* **Nivel A:** 37 de 53 con oráculo independiente visto; sobreestimados (`R`): `CI-CCE-21`, `CI-DEV-12`, `CI-ME-07`.
* **Nivel B subestima:** 10 de 52 tienen un oráculo real que el triaje no vio.
* **Sin oráculo ni valor contrastado (`N`):** `CI-AC-37`, `CI-AC-38`.
* **Cambios respecto a la lectura de 1–2 funciones:** `CI-CCE-11`, `CI-CCE-16`, `CI-CCE-27`, `CI-AC-01`, `CI-AC-05`, `CI-AC-08`, `CI-AC-33`, `CI-AC-34`, `CI-DEV-02`, `CI-DEV-04`, `CI-DEV-19`, `CI-DEV-25`, `CI-AN-29`, `CI-AN-48`, `CI-RF-01`, `CI-RF-07`, `CI-PW-01`, `CI-PW-08`, `CI-PW-09`, `CI-ME-01`, `CI-ME-06`, `CI-CT-06`, `CI-CT-07`, `CI-CT-11`.
* **Huecos de alcance dentro de ítems con `I`/`M`:** `CI-RF-03` (bajas pérdidas, α_c y α_d no se ejercen), `CI-CT-06` (Bode asintótico no se ejerce), `CI-DEV-20` (r_d del diodo no se ejerce), `CI-CCE-11` (`transferencia_mna` solo contra el sello interno), `CI-RF-12` (no se comprueba que estén todas las soluciones).

### 7.2 Tabla por ítem

| Ítem | Nivel | Veredicto | Qué se vio |
|---|---|---|---|
| `CI-CCE-02` | B | `M` | 7/7 funciones: sumas y Δ–Y con Fraction a mano y rechazos; sin segunda implementación |
| `CI-CCE-05` | B | `M` | 1/1 función que cita `ejecuta` (valor fijo −135/100) más, en test_circuits_ci1.py, NODAL forzado por resolver_dc(metodo=…) coincidiendo con los otros cuatro métodos en la doble malla (16/3 V, 5/3 A) y MNA con VCVS; los supernodos no tienen prueba específica que yo haya encontrado |
| `CI-CCE-10` | B | `M` | 1/1 función: V, I, P, η con carga adaptada a mano; solo el caso R_L=R_th |
| `CI-CCE-11` | A | `P` | 39/39 funciones: measure_port con ngspice (derivado), Cramer a mano, Thévenin F8-C entre motores; `transferencia_mna` solo se comprueba contra el sello interno del motor, sin oráculo (Rout/ganancia simbólica sin contraste visto) |
| `CI-CCE-13` | B | `M` | 8/8: ganancias −10, 11, seguidor, sumador y restador a mano con Fraction; rechazos; nada de op-amp con saturación |
| `CI-CCE-16` | B | `M` | 6/6: barrido Zener contra función `clamp` escrita a mano en toda la malla y rupturas en [4,5] y [10,11]; punto de operación 0,7 V / 4,3 mA a mano; el resto son servicio y rechazos (corregido: el "N" de la primera lectura era por ver solo 2 funciones) |
| `CI-CCE-17` | B | `M` | 5/5: umbrales y corriente Zener por Kirchhoff a mano; calc_zener Iz≈0,0639 (1e-3); fronteras y rechazos |
| `CI-CCE-20` | B | `M` | 20/20: valores a mano de calc_bjt_q (IC 1,286 mA a 2 %), ejemplo del spec, y Ebers-Moll con signos/KCL por región; el jacobiano se contrasta con diferencias centrales (comprobación independiente solo de eso) |
| `CI-CCE-21` | A | `R` | 5/5: calc_bjt_diseno comprobado reescribiendo sus ecuaciones; la "ida y vuelta" del nombre no está en el cuerpo; el resto son pruebas de calc_bjt_q |
| `CI-CCE-22` | A | `I` | 37/37: ganancia de EC NPN, PNP, seguidor y diodo contra ngspice (1e-4, J9–J12, J17); pasivos J1–J8 con cierres a mano; F8-K/L/N/O solo comprueban estado, digest o delegación; Rin/Rout del EC no se contrastan en estas 37 (solo calc_bjt_ps con valores a mano) |
| `CI-CCE-23` | A | `I` | 11/11: ganancia contra el MNA de pequeña señal de producción (2e-3), Rin por fórmula cerrada en Decimal (1e-24), límites R_E→0 y R_E grande, carga abierta; el segundo camino es otro motor del repo, no una herramienta externa |
| `CI-CCE-24` | B | `I` | 6/6: la x devuelta se mete en el MNA de pequeña señal y se mide la ganancia (3e-3); extremos y curva monótona; valor del examen 2024-01-12 (x=0,12047) y x "a mano" a 1e-20 |
| `CI-CCE-27` | A | `I` | 40/40: ngspice real en circuitos con condensadores de acoplo y fuentes DC (J9–J12, J17, 1e-4); validación de dc_result (L-02); a_pequena_senal comprueba estructura y "AC coincide" con el motor; F8-K/N/O: estado y digest |
| `CI-CCE-35` | A | `I` | 8/8: barrido numérico independiente de media/Vrms/Vpp, búsqueda numérica del instante de disparo (400 000 puntos, 2e-9) y valores a mano |
| `CI-AC-01` | A | `M` | 24/24: a_pequena_senal se comprueba por estructura ("rd", híbrido-π, tierra AC) y contra el motor; calc_linealizacion con identidad expm1 y primer orden; el resto son pruebas genéricas de AC; sin oráculo externo de la linealización |
| `CI-AC-02` | A | `I` | 36/36: mismo conjunto que CCE-27: diodo contra ngspice (J9) y Zener en AC solo con g_d>0,001 (sin valor) |
| `CI-AC-04` | A | `I` | 12/12: brentq de scipy sobre K(VG−ID·RS−Vt)²=ID, Newton propio `_mos_newton` en los exámenes, valores oficiales con discrepancias documentadas, casos de región |
| `CI-AC-05` | B | `I` | 9/9: el diseño se verifica resolviendo el circuito resultante con un Newton propio (ID=1 mA, 1e-5) y con las cifras oficiales; divisor 12→5 a mano |
| `CI-AC-06` | B | `M` | 1/1: gm y ro a mano con tolerancia 1e-3; la ganancia Av solo se comprueba que es negativa |
| `CI-AC-07` | A | `I` | 41/41: puertos con ngspice (Zin derivado, 2 y 1 mA/ohm), Cramer 2x2 y 3x3 a mano, Thévenin F8-C frente a D5 (1e-24); `funcion_transferencia_incremental` solo contra el motor exacto interno (sello) y un transistor se declara UNSUPPORTED; Rout de amplificador con carga no contrastado fuera de estos casos resistivos |
| `CI-AC-08` | B | `M` | 11/11: frontera V_DS=V_GS−V_T comprobada contra mos_region a ±1e-6, relación exacta/aproximada 1/(1+1/(2·gm·Rac)) a 1e-6, y cuatro parciales oficiales con discrepancias documentadas; sin oráculo externo |
| `CI-AC-13` | B | `M` | 11/11: corte/saturación/tríodo con valores analíticos del JFET (4/9 y 5/9 de Id), desigualdades para las regiones del diodo y frontera del MOS; no hay contraste con ngspice de la zona |
| `CI-AC-14` | A | `I` | 34/34: RK4 por tramos (1e-9..1e-12), x(∞) por DC y Rth por Thévenin como segundo camino, 8 ejercicios con cifras oficiales y discrepancias; solo orden 1 |
| `CI-AC-16` | A | `I` | 31/31: mismo conjunto que AC-14, incluido el caso con fuentes de corriente (1314T, condensadores P5) ; verifica la estructura mixta de Thévenin del almacenador |
| `CI-AC-17` | A | `I` | 31/31: mismo conjunto; casos con bobina (0203, 0809T, CIL P7, p1819 P3); solo orden 1 y continua |
| `CI-AC-29` | B | `M` | 13/13: ida y vuelta TF→SS→TF con coeficientes exactos, identidad H=C(sI−A)^-1B+D por inversa 2x2 escrita a mano (1e-24), autovalores −1 y −2 a mano, polos −1 y −2 del puente circuito→TF; sin oráculo externo ni forma canónica verificada |
| `CI-AC-31` | A | `I` | 13/13: scipy.signal.lsim con 160001 puntos (2e-4), cierres a 1e-12 para escalón, pulso, rampa y exponencial, resonancia t·e^-t, inestable, más linealidad, invariancia temporal y causalidad (metamórficas) |
| `CI-AC-33` | B | `P` | 9/9: identidad S=Vrms·conj(Irms) recalculada por otra ruta (1e-38), conservación de potencia compleja con dependientes, op-amp y transformador (T exacto 0); sin valores de potencia a mano ni ngspice y sin potencia entregada por op-amp contrastada con un tercero |
| `CI-AC-34` | B | `M` | 9/9: BW=R/(2πL) y Q de energía en forma cerrada con intervalo; los demás son rechazos, inmutabilidad y digest; el contraste con ngspice del resonador serie está en otra función ya contada (CCE-11) |
| `CI-AC-35` | A | `I` | 14/14: coeficientes contra numpy.fft (1e-4), H contra scipy.freqs (1e-9), salida estacionaria contra scipy.lsim (5e-3), Parseval, K de potencia por la fórmula 8/π², exámenes F1617 y R18 con discrepancias documentadas |
| `CI-AC-37` | B | `N` | 4/4: solo k=100, notas de texto ("fase mínima", "no coincide") y rechazo de pendiente rara; la H(s) reconstruida no se contrasta con ningún valor |
| `CI-AC-38` | B | `N` | 1/1: busca cadenas "RC a masa" y "hipótesis"; no comprueba que el circuito propuesto realice H(s) |
| `CI-AC-41` | A | `I` | 13/13: H(s) del Sallen-Key contra scipy.freqs y contra el MNA complejo de producción (1e-6), polos contra np.roots, pico contra barrido numpy de 400001 puntos, frontera de estabilidad (R4/R3=2) por las raíces de np.roots; Q y tipo por relación; sin ngspice |
| `CI-AC-44` | B | `M` | 25/25: parámetros z, y, h, g y ABCD de redes R y de transformador ideal derivados a mano en los comentarios y comparados con Fraction exactos; identidades cruzadas entre conjuntos (Y=Z⁻¹, h, g desde Z), reciprocidad, cambio de puertos y escalado; sin ngspice ni oráculo externo |
| `CI-AC-46` | B | `M` | 20/20: notas calculadas a mano con Fraction, barrido propio de la nota mínima (1e-3), propiedades (monotonía, nunca baja de una candidata), reimplementación en float; las reglas vienen de la guía docente, no de un oráculo |
| `CI-DEV-01` | A | `I` | 11/11: mpmath.findroot de la neutralidad y niveles de Fermi (1e-25), Fermi-Dirac frente a mpmath (1e-20), ejemplo del spec (p=1e16, n=1e4), avisos de degeneración/congelación |
| `CI-DEV-02` | A | `M` | 6/6: razón n_i(T) reescrita con la misma ley (T^1,5·exp), T de intrínseco invertida con brentq (1e-4), y Varshni comprobado solo en sentido; más las pruebas de carga de DEV-01 |
| `CI-DEV-03` | B | `R` | 7/7: V_T, D_n y J reescritos en float con las mismas fórmulas (1e-12); Dn≈35 cm²/s como orden de magnitud; campo de equilibrio comprobado reinyectándolo en la misma función; trampa de unidades por equivalencia cm↔m; sin fuente independiente |
| `CI-DEV-04` | A | `M` | 30/30: movilidades (Caughey-Thomas, Philips/Bradley, Hilsum, Sotoodeh) transcritas en mpmath a 1e-40 y R=ρL/(Wt) reescrita (1e-15); la validación frente a datos externos es holgada (−30 %…+40 % frente a la figura de la tesis; +10,5 % frente a Prince 1953, exponente de Morin 1,66±0,03) y está declarada |
| `CI-DEV-12` | A | `R` | 3/3: Cd=τI/Vt y τ=W²/(2D) reescritas (mpmath solo da precisión); la conmutación da t_s=13,86 ns y t_f=346,6 ps con las mismas fórmulas; no hay contraste con una simulación |
| `CI-DEV-14` | B | `M` | 11/11: anclas de libro con 0,5 %, la fórmula de Sze reescrita (1e-9) y Poisson reescrita en float (1e-9); multiplicación de Miller por su fórmula; el signo de la deriva térmica |
| `CI-DEV-17` | B | `M` | 3/3: Vp=12√2, rizado y Vdc a mano; rectificador de media onda/puente; rechazos |
| `CI-DEV-18` | A | `I` | 15/15: barrido numpy de 400001 puntos (fracción recortada, doble), `_simula` independiente para el sujetador (1e-2), función de transferencia `_tf` a mano (1e-12) con Rd≠0 |
| `CI-DEV-19` | B | `M` | 4/4: Iz=0,0639 a mano; caso límite Iz=IZmin al Rs_max (autoconsistencia) y rechazo de inviable; sin segunda implementación del peor caso |
| `CI-DEV-20` | A | `G` | 2/2: solo capacidad de difusión (Cd, Q, τ_F); la resistencia dinámica r_d y la admitancia de pequeña señal del diodo no se ejercen en estas dos funciones |
| `CI-DEV-21` | B | `M` | 6/6: R=300 Ω y 333,3 Ω a mano; Isc=R·P y Voc=VT·ln(1+IL/IS)=0,3416 V; η_int=100/110, P=6,47 mW y R=150 Ω a mano; paneles de UI solo comprueban filas |
| `CI-DEV-22` | B | `M` | 6/6: tabla de regiones del BJT, frontera V_BE=Vγ y reflejo NPN/PNP; las otras cuatro son calc_bjt_q con valores a mano |
| `CI-DEV-23` | B | `M` | 4/4: ejemplo del spec (1,324 mA / 7,755 V) y calc_bjt_q a mano con tolerancia 2 % |
| `CI-DEV-24` | A | `I` | 10/10: brentq sobre la ecuación implícita de realimentación (1e-9), base fija y divisor por fórmula, y dos ejercicios oficiales contra un resolutor de BJT completo (`resuelve`, 1e-25) |
| `CI-DEV-25` | A | `I` | 9/9: familia Ic–Vce contra la formulación de transporte en mpmath (1e-9), espejo PNP, límite de potencia, saturación con VCE=0,2 V y corte; más las de DEV-24 |
| `CI-DEV-26` | B | `M` | 1/1: gm=I/Vt y rπ=β/gm a mano (1e-3); solo el signo de Av y de Rin |
| `CI-DEV-29` | A | `I` | 9/9: numpy.linalg.solve del sistema de polarización a dos temperaturas (1e-9) y S, SV a mano; límites S→1 y S→1+β, ICBO×2/10 K |
| `CI-DEV-32` | A | `I` | 11/11: mismas funciones que AC-04: brentq (1e-9), Newton propio `_mos_newton` y cifras oficiales, raíz espuria descartada, regiones corte/tríodo |
| `CI-DEV-34` | A | `I` | 23/23: VOL y VM contra brentq (1e-9), curva contra una referencia en float (1e-9) y contra el MNA no lineal de producción (5e-3), pendiente −1 en VIL/VIH medida numéricamente, formas cerradas de VOL/VIL/VIH y VM a mano, simetría CMOS |
| `CI-DEV-35` | B | `R` | 2/2: gm y gmb reescritas con math.sqrt (misma fórmula del efecto sustrato), Ron=250 Ω a mano; gm de calc_mos_ps a mano |
| `CI-DEV-36` | B | `M` | 2/2: ID≈2,147 mA a mano (1e-3) y VGS=−ID·RS; rechazo de Rs negativa |
| `CI-DEV-38` | B | `M` | 3/3: R=ηλ/1,24 (0,548 A/W) y M×R, Voc=VT·ln(1+IL/IS), Pmpp=13,65 mW de la célula solar como valores numéricos fijos; sin simulación ni fuente externa |
| `CI-DEV-40` | B | `M` | 1/1: λ=2nL/m (1,000 µm y 0,5 µm) por aritmética; la solución de umbral del láser (solve_laser) no la cita ninguna de estas pruebas |
| `CI-DEV-41` | B | `P` | 11/11: el banco se "verifica con el motor" (otro camino del repo), región Q01 contra la regla a mano, ganancia Q08 = −Rf/Rin; una prueba demuestra que la verificación puede fallar (monkeypatch); determinismo por semilla |
| `CI-AN-01` | A | `P` | 20/20: dB, dBm y suma de potencias contra mpmath (1e-25, oráculo real); divisor cargado con error 1/3 y RL_min 99·Rth a mano; efecto_carga Avs=72,727 del spec; los demás son trazas y digest |
| `CI-AN-04` | A | `I` | 14/14: mismas funciones que CCE-23 (Gv contra el MNA de producción, Rin cerrada en Decimal, límites) más el ejemplo del spec (−112,7 y −2,16) |
| `CI-AN-17` | A | `I` | 57/57: mpmath.odefun de la ecuación con deriva (1e-10), motor transitorio de producción (TR/BE) para integrador y derivador, macromodelos de op-amp montados en el motor (1e-5…1e-9), simulaciones de paso fijo con extrapolación de Richardson para slew/GBW/cambio de entrada (1e-4), y fórmulas de libro de segundo orden en mpmath (1e-30); el 'sin ruido' del modelo de op-amp real queda fuera |
| `CI-AN-18` | A | `I` | 9/9: sympy.limit(A→∞) y sustitución en la nodal simbólica (1e-25) para 9 montajes, CMRR exacto reescrito con numpy (1e-3), G=51 del spec, error de ganancia con A0 por la fórmula −100/200100; saturación y zona lineal |
| `CI-AN-29` | B | `I` | 14/14: re-resolución independiente de los cruces (`_indep_crossovers`, 1e-9), propiedades |L(jωgc)|=1 y L(jωpc) real negativa re-evaluadas, caso GM=6 en ω=√2 en forma cerrada, margen de retardo = PM/ωgc; el resto son observer/replay/digest/rendimiento |
| `CI-AN-33` | B | `M` | 2/2: Vth=13·10/110=1,1818 y 13·10/47 a mano; sin simulación del comparador |
| `CI-AN-42` | B | `M` | 3/3: N=4 y N=8 por cálculo manual; As(N−1) reescrita (1e-12); rechazo de fs<fp |
| `CI-AN-43` | B | `M` | 3/3: R=1/(2πfC), K=1,5858 y f0=1023 Hz, Q=0,707 a mano; rechazo de Q imposible |
| `CI-AN-48` | B | `I` | 4/4: dVBE/dT, K óptima, deriva nula en T0 y excursión en −40…125 °C contra diferencias finitas y barrido numpy de un modelo de Shockley reescrito en la prueba (1e-5…1e-9); más el ejemplo del spec (K≈23,2; 1,25 V) |
| `CI-AN-50` | A | `I` | 5/5: np.roots del polinomio τs²+s+Kv, scipy.signal.step y solve_ivp del lazo (1e-5), ejemplo del spec (ωn=3,545e5, ζ=0,705), sintetizador y detector senoidal |
| `CI-AN-51` | B | `I` | 6/6: SNR de la cuantización contra numpy.fft (1e-6, 8…12 bits), SNR del sistema y ruido q=V/(2^N√12) reescritos, LSB y SQNR=6,02N+1,76 a mano, entradas inválidas |
| `CI-RF-01` | A | `I` | 22/22: dB, dBm, Np y suma de potencias contra mpmath (1e-25), 10 mW+10 mW=13,01 dBm y 1,73 Np=15,03 dB del spec, dBm de 0 W rechazado; razón negativa y modos inválidos rechazados |
| `CI-RF-03` | A | `P` | 21/21: Zin directa frente a ABCD de dos puertos, λ/4 (Z0²/ZL) y λ/2 (Zin=ZL) en forma cerrada, cascada de segmentos igual a la línea entera (1e-38), RLGC sin pérdidas Z0=√(L/C) a mano, oráculo mpmath de ondas y potencias; la aproximación de bajas pérdidas, α_c y α_d no se ejercen en ninguna de las 21 |
| `CI-RF-04` | A | `I` | 19/19: oráculo mpmath independiente de V(0), I(0), V_in, potencias y balance (1e-22/1e-20) con varias líneas, cargas y generadores; ABCD de dos puertos, λ/4, λ/2; porcentaje reflejado 100·|Γ|² (1/9); abierto y corto no entregan potencia |
| `CI-RF-07` | A | `M` | 4/4: ejemplo del spec (V1=4/3, Γg=−1/3, VL∞=2) y divisor resistivo a mano; con carga capacitiva solo se mira `ok` y un rechazo "FUERA DE RANGO": el FDTD está dentro del sello del motor, no en la prueba |
| `CI-RF-09` | B | `M` | 7/7: |Γ| constante y giro −2βl comprobados con valores geométricos conocidos y el ángulo escrito a mano (1e-36); círculos de resistencia y reactancia; dos pruebas de UI solo cuentan puntos |
| `CI-RF-12` | A | `I` | 2/2: cada solución se reevalúa con numpy (trasladar la admitancia, Γ→y, e^(−2jβd)) y debe dar y=1 (1e-8); zona prohibida declarada con 0 soluciones; no se comprueba que estén todas las soluciones |
| `CI-RF-14` | B | `I` | 3/3: Γ de la cascada reevaluado con función propia en 401 puntos de la banda (≤ 1,02·Γm) y igual a Γm en el borde exacto binomial (1e-6); simetría binomial |
| `CI-RF-22` | B | `R` | 5/5: fórmula de Friis, NF, Te y MDS reescritas con math; atenuador F=pérdida=3 dB; el orden importa; rechazos |
| `CI-RF-23` | B | `I` | 5/5: composición de polinomios con numpy.polynomial para el IIP3 en cascada (1e-9), fórmula de cascada en mW, IM3 y SFDR a mano, P1dB=IIP3−9,6 dB |
| `CI-PW-01` | A | `I` | 11/11: media, eficaz, Ff y Fc contra cuadratura en mpmath de la forma de onda (1e-20) incluido PWM fuera de la malla; V/√2, 311 V→220 V, Ff=1,111; PWM no verificable falla cerrado |
| `CI-PW-02` | B | `M` | 3/3: Vp=12√2, rizado=1,0 V y Vdc a mano; conducción y corriente de pico del rectificador no se ejercen |
| `CI-PW-05` | A | `I` | 8/8: buck CCM contra expm de scipy y trayectoria muestreada (2e-4/2e-2), ejemplo del spec (Vo=6, ΔIL=0,638, K=1,567), L y C mínimas, DCM del buck contra solve_ivp (5e-3) |
| `CI-PW-07` | A | `P` | 8/8: buckboost contra expm de scipy y DCM por fórmula; Ćuk y SEPIC solo con relaciones de CCM a mano (M, IL2, VC1) sin oráculo externo |
| `CI-PW-08` | A | `P` | 8/8: frontera por Kcrit y DCM por fórmulas reescritas (1e-12), con M_sim del propio motor a 2 %; independiente solo el DCM del buck contra solve_ivp (5e-3); boost y buckboost en DCM sin contraste externo |
| `CI-PW-09` | A | `I` | 8/8: boost con pérdidas (RL, Ron, VF) contra scipy_ccm (3e-3) y rendimiento fórmula frente a simulación (3 %); solo esa topología |
| `CI-PW-12` | A | `M` | 3/3: Vo, Vds, Dmax del flyback/forward/push-pull/puentes a mano; balance de energía ½·Lm·Ipk²·f=Vo²/R; Vo_sim a 1 % es la simulación interna; desequilibrio de flujo solo booleano |
| `CI-PW-14` | A | `I` | 2/2: scipy.signal.ss2tf para ganancia DC, ω0, Q, cero RHP y Vo (1e-9) en buck, boost y buckboost; Q=R√(C/L) del spec |
| `CI-PW-23` | B | `R` | 2/2: Vn con numpy complejo reescrito (ωCmRV/(1+jωRC)), ωM·I y corte del spec; el residuo de par trenzado solo en sentido |
| `CI-PW-24` | A | `I` | 2/2: antirresonancia por fórmula y máximo de |Z| sobre rejilla numpy de 20001 puntos con ESR/ESL (2 %); IL del filtro LC reescrito en numpy complejo y pendiente 40 dB/dec |
| `CI-PW-25` | A | `M` | 2/2: R=ra(1−(1−rb)(1−rc)), MTBF por integración término a término, Arrhenius y redundancia Σ1/k a mano; no hay enumeración de estados pese al nombre |
| `CI-PW-26` | A | `I` | 23/23: ngspice por esquina del peor caso (1e-6; diodo 2e-3), peor caso y RSS a mano, Monte Carlo sembrado frente al rendimiento normal (0,5±0,02), series E y paralelo a mano (475–525 Ω); contra-ejemplo demostrado de que la esquina no es el óptimo global; presupuestos y rechazos |
| `CI-ME-01` | A | `I` | 66/66: casos GUM derivados a mano (suma, producto, divisor, correlación ±1, Welch–Satterthwaite 6,081 y 6,25) con tolerancias 1e-6…1e-12; Monte Carlo sembrado del GUM-S1 confirma u_c al 1 %; k de Student 2,365 (ν=7) y 2,78 (ν=4) como valores de tabla; cociente R=V/I con y sin correlación; resto: dimensiones, observer, digest, CAS (no prueban corrección) |
| `CI-ME-04` | A | `I` | 4/4: numpy.polyfit (a, b, R², linealidad, ua, ub a 1e-10…1e-12), programa lineal de Chebyshev con scipy.linprog para el minimax (1e-9) y fuerza bruta sobre todos los tramos contiguos para el intervalo de trabajo |
| `CI-ME-06` | A | `P` | 3/3: Pt100 (138,51 Ω del spec y fórmula CVD reescrita) e inversión; NTC: ejemplos del spec, d²V/dT² por diferencias finitas que se anula solo en R_lin, y β y Steinhart-Hart recuperados de puntos generados por el modelo (1e-9); RTD solo T≥0 °C |
| `CI-ME-07` | A | `R` | 1/1: G=ΔV/(sT·ΔT), R2/R1=G−1, Rc y sT=a+b(T1+T2) reescritos con la misma fórmula; rechazos; el AD590 no se cita |
| `CI-ME-09` | A | `I` | 3/3: ENBW de Butterworth contra scipy.integrate.quad (1e-8), ruido 1/f integrado con quad (1e-9), ruido térmico y shot por sus fórmulas; π/2·fc del spec |
| `CI-ME-10` | B | `R` | 2/2: CMRR, PSRR, Z de aislamiento, Vpico=V√2·ωCRV (spec) y la forma exacta reescritas; fuera de rango falla cerrado |
| `CI-ME-11` | A | `I` | 3/3: respuesta al escalón de dos polos con scipy.signal.step y t10–t90 por rejilla fina (1e-3), 0,35/f del spec (2e-3), sonda compensada Cp=C/9, estados sobre/sub compensada |
| `CI-ME-12` | B | `M` | 3/3: LSB=5/1024, SQNR=6,02N+1,76 (61,96), ENOB=10 y fs_min a mano; 12 bits/5 V del spec; rechazo de N=0 |
| `CI-ME-14` | B | `I` | 3/3: numpy y scipy.stats.norm.sf/isf contra Chauvenet (z=isf(0,25/N)), IQR por percentiles y autocorrelación r1; criterios que discrepan y curso iterativo |
| `CI-ME-15` | B | `R` | 1/1: sesgo, s, RMSE, MAE y RMSE²=sesgo²+σ² (spec) recalculados con numpy; son definiciones triviales |
| `CI-CT-03` | B | `M` | 20/20: Kp, Kv, Ka y e_ss (1/(1+Kp), 1/Kv, 1/Ka) a mano para tipos 0, 1 y 2; la estabilidad se contrasta con Routh de otro módulo (K≤3 estable, K≥6 inestable); ausencia de e_ss si el lazo es inestable |
| `CI-CT-06` | B | `P` | 17/17: márgenes: re-resolución independiente de los cruces (1e-9), |L(jωgc)|=1 y L(jωpc) real negativa, GM=6 a ω=√2; el dB se compara con log10 reescrito en Decimal (1e-40) y el barrido se mide monótono; el Bode asintótico (asíntotas) no se ejerce en ninguna de las 17 |
| `CI-CT-07` | B | `I` | 21/21: N=Z−P comparado con el número de polos en el semiplano derecho de Routh del lazo cerrado (otro algoritmo) en una batería de sistemas y en K=1, 5,5…10; polo en el origen con semicírculo de 180°; lazo cerrado marginal falla INCONSISTENT; puntos de Nyquist a mano |
| `CI-CT-11` | B | `I` | 15/15: K=(18,6), (2,3) y L=(7,12) a mano; Ackermann y colocación de polos coinciden entre sí y con el requisito; los autovalores del lazo cerrado se recalculan y deben ser los pedidos (propiedad definitoria); fuera de la base canónica; no controlable declarado |

### 7.3 Qué sigue sin saberse

* Las cifras de §6.4 quedan **superadas por esta sección**.
* No se ha comprobado que las pruebas pasen en esta pasada, ni la completitud de ningún conjunto de soluciones, ni la cobertura de dominio (singularidades, estabilidad numérica).
* El nombre `test_*_oraculo_*` y la palabra «oráculo» en comentarios **no** bastan como señal.
