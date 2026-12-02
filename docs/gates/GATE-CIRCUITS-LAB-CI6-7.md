# Gate: CI-6 — cierre de los huecos de la simulación (§8.1, §8.2, §8.4, §8.11, §8.13, §19 E6)

Fecha: 2026-12-02 · Rama `claude/determined-darwin-bv9lj6` · Spec `docs/labs/CIRCUITS_LAB.md` §8 ·
Gate previo `GATE-CIRCUITS-LAB-CI6-6.md` (su §5 es la lista de partida).

## 1. Veredicto

Las filas implementables que dejaba abiertas `GATE-CIRCUITS-LAB-CI6-6.md` §5 tienen ahora
implementación y pruebas con oráculos independientes (§2 y §3). Al hacerlas aparecieron **cinco
defectos** que no estaban en la lista y se corrigieron (§4).

**CI-6 no se declara cerrada formalmente**:

- la **CI de GitHub** no se ha ejecutado (la cuenta no tiene facturación); en su lugar se ha pasado
  `tools/ci_local.sh` en este contenedor (§5);
- los objetivos de §8.15 no se han medido en el **equipo de referencia** (un portátil medio); solo en
  este contenedor;
- queda el límite de §6.1, que necesita una decisión.

## 2. Qué se hizo

| § | Hueco de partida (CI6-6 §5) | Hecho | Dónde | Pruebas |
|---|---|---|---|---|
| 8.1/8.2 | reanudación del OP, del barrido DC, del paramétrico de rejilla, del AC rápido, del MC nativo y de TF/LAZO/SENS/OBJETIVO/OPTIM | `sim_control.memoria`/`memo`: memoria de evaluaciones para los bucles **secuenciales** deterministas (Newton y rescates del OP, arranque en caliente del barrido, búsqueda, optimizador, refinados del Bode). Al reanudar se repite el algoritmo y cada evaluación ya hecha (misma clave de entradas) sale de la memoria. El AC rápido y el lazo van por bloques independientes (`recorre`). `mna.analysis` tiene un enganche `solve=` opcional (None: el motor de siempre) | `sim_control`, `simulacion`, `sim_op`, `sim_ac`, `sim_parametrico`, `mna/analysis.py` | `test_circuits_ci6_reanudar_todo.py` (33) |
| 8.13 | régimen permanente en conducción discontinua | el disparo ya convergía; el TR **oscila** al cortarse el diodo. Ahora se diagnostica (el mismo trozo con BE sí converge) como **AC-SIM-006** con arreglos, y con Gear se contrasta | `sim_transitorio._diagnostica_trapecio` | `test_circuits_ci6_estacionario.py` |
| 8.13 | régimen permanente con líneas | el estado del disparo incluye la historia de cada línea en una rejilla de paso h que cubre el último TD | `sim_transitorio._plantillas_lineas`, `_vector` | `test_circuits_ci6_estacionario_lineas.py` (5) |
| 8.13 | línea con pérdidas; la línea en el motor exacto y en OP/DC/MC | `mna/linea.py` (Z0; TD **o NL/F**; R y G totales; ABCD en ω y en s). **CA exacta**: sello nativo en `ac.problem`. **Continua**: equivalente exacto en ω = 0 (`circuits/lineas.en_continua`). **Transitorio exacto**: Branin con fuentes PWL de la historia (`_Branin`), con cualquier método y cargas no lineales. Sin distorsión (R/L = G/C), Branin atenuado exacto en los dos motores; con distorsión, tramos sin pérdidas con pérdidas concentradas, comprobados con el doble de tramos. **TF** con líneas: valores exactos en continua, y se dice que H(s) es trascendente. **Ruido**: la línea en el MNA en s y su ruido térmico por Twiss | `mna/linea.py`, `ac/problem.py`, `ac/solution.py`, `mna/problem.py`, `mna/rapido.py`, `circuits/lineas.py`, `sim_transitorio.py`, `filtros_mna_s.py`, `ruido_circuito.py`, `sim_ac.tf_continua` | `test_circuits_ci6_linea_exacta.py` (48), `test_circuits_ci6_linea_ideal.py` (actualizada) |
| 8.13 | exportación de la línea contrastada con ngspice | SPICE de ida y vuelta: T con TD o con F/NL, y O con `.MODEL LTRA` para la línea con pérdidas. El oráculo `application/oracle.py` exporta la línea, y el transitorio de contraste limita el paso máximo de ngspice al del motor | `circuits/spice.py`, `application/oracle.py`, `application/simulacion_contraste.py` | `test_circuits_ci6_linea_spice.py` (14, 5 `external`) |
| 8.11 | crear el enlace desde la UI | `PanelEnlaces`: formulario (trabajo terminado de la cola, ejercicio, tema, conceptos, medida y predicción) → guarda el enlace con su huella y aplica la evidencia F9 a la maestría (idempotente) | `ui/simulacion_cola.py`, `ui/simulation.py` | `test_circuits_ci6_ui_enlazar.py` (8) |

Además (huecos que no estaban en la lista de partida):

| § | Hueco | Hecho | Pruebas |
|---|---|---|---|
| 8.13 | el régimen permanente solo admitía continua, `pulse`, `sine` sin retardo e interruptores | `regimen_periodico`: seno con retardo, AM y SFFM periódicos desde 0; pulso, PWL (con o sin repetición), escalón e interruptores desde el final del último pulso que «falta» antes de t = 0; exponencial y seno amortiguado por su límite. El ruido se rehúsa porque no tiene régimen | `test_circuits_ci6_estacionario_ondas.py` (16) |
| 19 E6 | la Monte Carlo ampliada no tenía tope; la de transitorio (tope del spec: 1 000) se creía inexistente | topes de 100 000 y de 1 000 si cada muestra es un transitorio (`MAX_MC_TRANSITORIO`) | `test_circuits_ci6_reanudar_todo.py::test_monte_carlo_de_transitorio_con_tope_de_mil` |

## 3. Evidencia y sus límites

| Ítem | Oráculo (no es el propio código) | Resultado | Límite |
|---|---|---|---|
| reanudar | la corrida **entera** sin control: puntos, medidas, huella y huella del informe iguales, cortando en 1, la mitad y total − 1 puntos; la reanudada hace exactamente total − corte evaluaciones | 13 análisis | circuitos concretos; el OP lineal es una resolución sin puntos intermedios (no guarda estado) |
| DC y paramétrico no lineales | W de Lambert (mpmath, 40 cifras) **en cada punto**; MOSFET por la ley cuadrática | < 10⁻⁹ V | sigue una rama por arranque en caliente; si el OP en frío cae en otra solución, falla cerrado |
| cortes de control | la misma integración con `checkpoints=1`: **igualdad de Decimal** con paso fijo (BE, TR, BDF2; lineal y buck con diodo) | idéntico | con paso adaptativo un corte obliga a acabar un paso: solo cercanía |
| discontinua | fuerza bruta (60 periodos, mismo método y paso) a 10⁻⁶; balance de carga del condensador; firma de discontinua (i_L ≈ 0 en > 10 % del periodo); el arreglo propuesto funciona | pasa | con TR no hay régimen (AC-SIM-006) |
| línea en CA exacta | ABCD en forma cerrada (cmath), también en θ = π y 2π | < 10⁻¹² | — |
| línea en continua | ABCD real en ω = 0; retornos común y flotante | < 10⁻¹² | — |
| línea en transitorio exacto | diagrama de rebotes (3 terminaciones × 3 métodos); carga de diodo contra Lambert | 10⁻¹²; 10⁻³⁰ | paso ≤ TD (si no, se rehúsa con el arreglo) |
| sin distorsión | rebotes atenuados en forma cerrada; régimen senoidal contra la ABCD distribuida | < 10⁻¹² | — |
| con distorsión | régimen senoidal contra la ABCD **distribuida** exacta; 5 contra 10 tramos | 2·10⁻⁴ V | aproximación comprobada, no exacta: un escalón con la escalera LC de antes fallaba (Gibbs); con tramos sin pérdidas pasa |
| ruido de la línea | **teorema de Nyquist**: 4kT·Re(Z) de toda la red vista desde un nodo | < 10⁻¹² relativo | — |
| régimen con líneas | fasores ABCD (seno, carga RC); fuerza bruta (pulso); exacto contra rápido; carga no lineal contra fuerza bruta | 5·10⁻⁶ V; 10⁻⁹ | — |
| ondas periódicas | fasores (seno con retardo, tres tonos de la AM); fuerza bruta (pulso, PWL que se repite, SFFM); el valor límite exacto (PWL, escalón, exponencial, seno amortiguado) | pasa | ruido: sin régimen |
| ngspice 42 | transitorio sin pérdidas, transitorio con distorsión (LTRA), CA sin y con pérdidas | 5·10⁻⁸ V; 1,8·10⁻⁴ V; 19/19 frecuencias | ngspice no implementa el LTRA con G > 0: «unsupported» con el motivo |
| enlace desde la UI | `enlaza` sobre el mismo resultado (misma huella); el divisor a mano (5 V); la maestría sube α con un acierto y β con un fallo, y no suma dos veces | pasa | Qt sin pantalla |

**Mutaciones a mano** (restaurando cada vez desde copia), todas detectadas:

- la clave de la memoria ignorada;
- la repetición del MC con la memoria de la primera pasada;
- la comprobación del DC no lineal quitada;
- las evaluaciones no guardadas en la memoria;
- la historia de la línea acortada en el disparo;
- un motor rápido con Z0 errónea en el contraste de CA.

## 4. Defectos hallados y corregidos

| # | Defecto | Prueba de regresión |
|---|---|---|
| D1 | `corre("DC")` y el paramétrico de rejilla **rehusaban cualquier circuito no lineal**: el segundo camino comparaba los extremos con el OP sellado de CI-1, que solo admite lineales | `test_circuits_ci6_dc_no_lineal.py` |
| D2 | los cortes de punto de control **reiniciaban el integrador exacto** (BDF2 con un paso de BE): el resultado dependía de dónde caían, y el disparo y la fuerza bruta llegaban a estados distintos (1,5·10⁻⁴ en el buck en discontinua) | `test_circuits_ci6_continuacion.py` |
| D3 | el segundo camino del AC rápido con líneas (equivalente en π) **fallaba cerrado** con retornos distintos o con θ = kπ | `test_circuits_ci6_linea_ideal.py::test_ac_con_retornos_distintos_ya_se_contrasta` |
| D4 | el contraste de transitorio con ngspice dejaba a ngspice su paso por defecto: 4 mV de error suyo frente a los rebotes exactos | `test_circuits_ci6_linea_spice.py::test_contra_ngspice` |
| D5 | la Monte Carlo ampliada no tenía tope de muestras | `…_reanudar_todo.py::test_monte_carlo_de_transitorio_con_tope_de_mil` |

## 5. Comprobaciones ejecutadas

Local, Linux x86-64. **No es CI de GitHub.**

| Orden | Resultado |
|---|---|
| ficheros nuevos y los de CI-6 tocados | 138 pruebas nuevas; pasan |
| ficheros que importan los módulos cambiados (299 ficheros, `-m "not slow and not perf"`, con las `external` y ngspice 42) | 10 069 pasan, 1 falla: `test_n110_git_clean_certified`, que exige que `mna/` y `ac/` no tengan cambios sin confirmar (pasa tras el commit) |
| `tools/ci_local.sh gate 3.13 3.12` y `slow 3.13` sobre `80fb221` | **no terminó**: el proceso de la sesión se reinició cuando la tanda paralela de 3.13 iba por el 25 %, sin fallos hasta ahí. **No hay resultado de la suite completa** de este trabajo. Se fusiona en `main` sin CI por decisión del usuario (2026-12-02) |

## 6. Lo que queda abierto

| § | Ítem | Estado |
|---|---|---|
| — | CI de GitHub | **no ejecutada** (facturación) |
| 8.15 | objetivos en el equipo de referencia | sin medir fuera de este contenedor |
| 8.15 | circuitos **no lineales** grandes (50–100 nodos) | ver §6.1 |
| — | línea **multiconductor**, dispersión de líneas planares y R(f) por efecto pelicular | **fuera del alcance de CI-6**: el spec define la `Z` con Z0, retardo o longitud eléctrica y pérdidas (§5, tabla de tipos); la dispersión de microstrip es de RF (BL-RF-7, CI-10) |

### 6.0 Trabajo empezado y no terminado

| Ítem | Estado |
|---|---|
| **Gummel-Poon estático** en `mna/bjt.py` (VAF, VAR, IKF, IKR, ISE/NE, ISC/NC; jacobiano analítico; gm, rπ y ro del jacobiano en `sim_op` y `ac/small_signal`; sensibilidad por diferencias centrales en `mna/sensitivity`) | **Borrador sin aplicar ni probar**: `GATE-CIRCUITS-LAB-CI6-7-gummel-poon-borrador.patch` (se aplica con `git apply`). Falta contrastarlo con ngspice (Ic, Ib frente a VBE y VCE con cada parámetro), probar que sin los parámetros nuevos Ebers-Moll da resultados idénticos (motor certificado), mutaciones, y la tarjeta `.MODEL` de SPICE (importar/exportar VAF…) |
| Gummel-Poon **completo**: resistencias RB/RE/RC (con IRB/RBM) y cargas (CJE, CJC, TF, TR, XTF…) en el transitorio y en la pequeña señal | **no empezado**: el motor MNA no tiene capacidades del BJT (en transitorio es estático) |
| MOSFET **nivel 2** (y 3, según la tabla de modelos del spec) en el motor MNA | **no empezado** (hoy nivel 1 y EKV) |
| CI local completa del trabajo de CI-6 | no terminada (ver §5) |

### 6.1 Límite que pide una decisión

Los objetivos de §8.15 se cumplen con circuitos **lineales**: el OP de 100 nodos lo es por definición en
el spec, y AC, transitorio y Monte Carlo usan el motor rápido. Con dispositivos **no lineales**, a partir
de unos 50 nodos solo está el motor exacto (Decimal de 50 cifras), que es lento a ese tamaño. Para
hacerlo rápido haría falta un Newton en coma flotante con álgebra compilada: sin una dependencia como
numpy, que hoy no lo es en ejecución, Python puro no llega a 10 000 pasos en 2 s. La decisión es del
usuario: añadir esa dependencia, o declarar que el objetivo es para circuitos lineales.

## 7. Lo que este gate no prueba

- Que el disparo converja en general: converge en los casos probados (lineales, buck en continua y
  en discontinua con Gear, línea con diodo); Newton no tiene garantía.
- Que los tramos de la línea con distorsión sean exactos: son una aproximación comprobada contra el
  doble de tramos y contra la línea distribuida en régimen senoidal.
- La UI se prueba sin pantalla (Qt `offscreen`).
