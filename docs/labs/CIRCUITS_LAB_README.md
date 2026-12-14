# Manual Técnico y Guía de Auditoría: Laboratorio de Circuitos Electrónicos (CIRCUITS_LAB)

> **Estado**: EN IMPLEMENTACIÓN ACTIVA — CI-0 completa (6/6), CI-1 hecha (motor DC),
> CI-2 **cerrada** (olas 1–16 + cierre formal, `GATE-CIRCUITS-LAB-CI2-CIERRE.md`),
> CI-8 en curso (olas 1–4), CI-4 olas 1–13 + huecos de §7 cubiertos el 2026-11-03 (sin cierre formal; `GATE-CIRCUITS-LAB-CI4-14.md` y `GATE-CIRCUITS-LAB-CI4-15.md`: `.param` en modelos, `params:` al importar, `.lib` de fabricante, asistente con banco, contraste con LTspice y LibreOffice reales; `GATE-CIRCUITS-LAB-CI4-16.md`: Word 16, PSpice 16.6, `TRADUCCION` fila a fila, parte dinámica en el AC, §7.12 en pantalla real **no cumple**), CI-3 cerrada (olas 1–9) + TR-S-2 hecho (vista de bloques, olas 1–5),
> CI-12.1 olas 1–4 + Nichols, error por perturbación y puente circuito->control (motor `control/`),
> CI-12.2 olas 1–20 (compensadores; PID con curva de reacción, oscilación sostenida, filtro derivativo, anti-windup y back-cálculo;
> Ackermann/observador/Lyapunov (con fix de la cascada de `place_poles`); clasificación del origen, matrices 𝒞/𝒪 y plano de fases;
> exponencial de matriz, ZOH y Tustin; errores y escalón discretos; emparejamiento polo-cero con polos/ceros complejos;
> identificación por escalón y regresión ARX;
> pestañas de compensación/estado/discretización/PID/identificación con Bode del compensador, plano z, escalón discreto y error en régimen permanente en la vista Control),
> CI-12.2 (segunda tanda, olas 21–38: linealización por jacobianos con no linealidades racionales exactas, descomposición de Kalman y acción integral por estado aumentado, formas canónicas (controlable/observable/modal), modos ocultos con detectabilidad y series de Taylor para las trascendentales, todo en la vista Control),
> CI-5 (SPICE import/export y contraste opcional con ngspice),
> CI-7 reabierta el 2026-10-31 (14 olas: gráficas e instrumentos sobre `ui/plot.py`; la ola 14, el
> trazador de curvas del §8.10 y los parámetros S; espectro y Nyquist corregidos en la
> auditoría del 2026-10-23, `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`; los detalles de
> §8.9.1/§8.10 que la reabrieron, hechos el 2026-11-12 en la ola 15, `GATE-CIRCUITS-LAB-CI7-15.md`;
> olas 16–28 el 2026-11-13: tabla virtual, sondas que cargan, medidas reales en CSV,
> ancho de banda de osciloscopio y generador, Nichols con rejilla M/N, histograma y
> dispersión de Monte Carlo y diagrama fasorial,
> sin cierre formal: CI de GitHub no ejecutada; olas 29–35 el 2026-11-13: primer inventario completo de §8.9.1/§8.9.3/§8.10
> en `CIRCUITS_CI7_MATRIX.md` (tras la ola 43: 51 hechas, 1 parcial, 1 hueco, 3 fuera, 1 no verificable), cursores A/B, exportación desde la interfaz,
> espectro dB/lineal/V/√Hz con THD, zoom vertical y por rectángulo, generador completo, prefijos SI y rótulos,
> multímetro sin alimentar y adquisición del osciloscopio; 60 fps en régimen medidos sin pantalla),
> CI-9 olas 1–36 hechas, con las once sub-olas (hipótesis, punto Q y pequeña señal, diodo y JFET, etapas y frecuencia,
> control de carga del diodo y del BJT, heterounión/LED/fotodetectores/célula solar/láser,
> realimentación negativa, estabilidad del lazo, diseño de la compensación, filtros activos
> con cinco aproximaciones (Butterworth, Chebyshev I y II, elíptico, Bessel) y cinco
> respuestas, biquad de estado, series E, sensibilidades, GBW finita y comprobación por
> MNA, OTA/gm-C, GIC, condensadores conmutados, escalera LC, op-amp real, Sturm, Monte
> Carlo, polarización del FDNR, OTA no ideal, CMRR/ro/in, excursión y slew exactos en la
> salida de etapa, serie E global, inyección de carga y GBW por fase en condensadores
> conmutados, límites de excursión y slew del OTA, excursión y slew exactos sobre el
> netlist real del OTA (función de red del MNA y derivada logarítmica por etapas),
> camino exacto del netlist real del op-amp (macromodelo `gbw`/`ro`/`cmrr`, con la
> cascada cargada por `ro` leída del netlist completo, ola 31), osciladores con su
> verificación temporal y los de RF y cristal por polos y transitorio (ola 32),
> semiconductores y unión PN (CI-9.1, ola 33), op-amp ideal y real (CI-9.6, ola 34),
> ruido de circuito, conversores A/D y LDO (CI-9.10, ola 35) y catálogo CI-AN, rangos
> del generador y flujo en la UI (CI-9.11, ola 36); el criterio §21.3 (b) —ejercicios
> reales de DE y CA— queda sin verificar por falta de material en el repositorio).
> **Rama oficial**: `claude/circuits-continuacion`  
> **Suite de pruebas** (recogidas en local el 2026-10-23, Linux, tras la ola 20 de
> CI-9): 1637 pruebas de los 95 ficheros `tests/test_circuits*.py` (1632 en la suite
> normal y 5 `external` contra ngspice real), 1782 con `pytest tests/ -k circuits`
> y 483 del motor de control (`tests/test_f8p1*.py`). La suite completa pasa sin fallos con Python 3.13 (12 985)
> y con Python 3.12; las 5 `external` de circuitos coinciden con ngspice 42 y 47.
> CI no se ha ejecutado (`GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`).  
> **Referencia académica**: Grado en Ingeniería Electrónica de Telecomunicación (UPC):
> CCE (Componentes y Circuitos Electrónicos), AC (Análisis de Circuitos), DE (Dispositivos
> Electrónicos), PSPICE (Simulación y Análisis mediante PSPICE), CA (Circuitos Analógicos),
> ICAF/CAF (Alta Frecuencia), SC (Sistemas de Control), SM (Sistemas de Medida),
> PEE (Procesado de la Energía Eléctrica), TE (Tecnología Electrónica) y EI (Electrónica Inteligente).  
> **Especificación maestra**: [`docs/labs/CIRCUITS_LAB.md`](CIRCUITS_LAB.md) (decisiones D1–D47 aprobadas).

---

## 1. Principios Arquitectónicos y Reglas de Implementación

Para auditar y revisar este laboratorio de forma rigurosa, se deben considerar los siguientes
principios innegociables bajo los cuales se ha construido todo el código (heredados de
`CIRCUITS_LAB.md` §1.3 y verificables en el propio código):

1. **Exactitud y determinismo (P1).**
   - Todo resultado es función pura de la entrada: mismo circuito + misma configuración ⇒ mismo
     resultado y mismo *digest*.
   - Aritmética **exacta racional** (`fractions.Fraction`) para circuitos lineales y `Decimal` con
     contexto explícito (`make_context`, 50 dígitos) para lo no lineal y transitorio.
   - **`float` prohibido** en cálculo de física; `contrato.exacto` rechaza los `float` con
     `EntradaInvalida`. Sin reloj de pared ni aleatoriedad no sembrada (el Monte Carlo lleva
     semilla: `MCConfig`).

2. **Nada se inventa en la interfaz (P2).**
   - `ui/` dibuja y ordena; los solvers y las reglas de transformación del dibujo viven en
     `domain/` y `application/` («zero solver code»: `ui/virtual_lab.py`).
   - Los widgets **nunca ven objetos de dominio**: el servicio entrega *cadenas planas*
     (`OnePortView`, `SimbolicoView`, `BarridoView`, `LaplaceView`). La UI **no recalcula** nada.

3. **Todo resultado es explicable (P3).**
   - Cada solver emite una **traza de pasos** (ley, antes, después y **por qué**); sin al menos un
     paso con motivo no hay cálculo (`contrato.Traza`). El tutor de `dibujo.py` llega a plantear
     *preguntas* de predicción antes de revelar cada sustitución.

4. **Dos caminos, un veredicto (P4).**
   - Todo resultado se comprueba por un método **independiente** antes de darse por «verificado»
     (`verificacion.py`, `pasos.Sello`). ngspice es un **oráculo opcional** (`application/oracle.py`),
     nunca la fuente de la verdad; el motor nunca se ajusta al oráculo, solo se comparan.

5. **Convención declarada (P5).**
   - Pico/eficaz, `e^{+jωt}` vs `e^{−jωt}`, `j` vs `i`, dB de amplitud vs potencia, signo de fuentes:
     cada ejercicio **declara** su convención (`contrato.declara`, `ConvencionNoDeclarada`).

6. **Validez del modelo explícita (P6).**
   - Cada modelo (diodo por tramos, Ebers-Moll, MOSFET nivel 1, JFET, op-amp ideal/real) lleva sus
     **hipótesis** y su rango de validez, y el motor **las comprueba tras resolver** (`pasos.Hipotesis`,
     `invariantes.regiones`).

7. **Honestidad de los límites (P7).**
   - Lo que el motor no soporta se declara `UNSUPPORTED` con el motivo, y lo que excede un tope, se
     declara `LIMIT_EXCEEDED`; una entrada mal formada es `INVALID_INPUT`. **Nunca se aproxima en
     silencio** ni se devuelve un cero falso.

8. **Un modelo, varias vistas (P8).**
   - El `Circuit` canónico (`domain/circuits/circuit.py`, versión `engcircuit/6.0`) es la única
     representación: esquema, netlist SPICE, tabla de componentes, matriz MNA y dibujo transformado
     son **vistas** del mismo objeto.

9. **Sin dependencias pesadas (P9).**
   - El cálculo es **biblioteca estándar** (`Fraction`, `Decimal`); no se introduce NumPy/SciPy ni
     matplotlib. La interfaz usa solo `PySide6` (única dependencia del proyecto).

10. **Seguridad (P10).**
    - Sin `eval`, sin acceso dinámico a atributos, sin red ni sistema de ficheros en `domain/`,
      verificado con tests AST (`tests/test_architecture.py`).

11. **Aislamiento de ramas (`git worktree`).**
    - El desarrollo se hace de forma estricta en la rama `claude/circuits-continuacion`; `main` y las
      demás ramas quedan intactas.

12. **Sistema de pruebas en niveles.**
    - **Nivel A — dominio**: solvers y modelos aislados (`test_circuits_ci1.py`, `test_circuits_ci2_*`,
      `test_circuits_simbolico.py`, `test_circuits_mna_*`…).
    - **Nivel B — aplicación/servicio**: la fachada entrega cadenas planas (`test_circuits_*_ui.py`).
    - **Nivel C — UI**: el panel y los diálogos muestran lo que el servicio da, sin recalcular
      (`test_ux_engineering.py`).

---

## 2. Inventario Exhaustivo Módulo por Módulo (`domain/circuits/circuits/`)

A continuación se detallan los módulos de dominio del paquete propio del laboratorio,
`src/academic_core/domain/circuits/circuits/` (210 ficheros `.py` a 2026-12-07), sin omitir ninguna función ni clase pública de los módulos documentados. Los
motores compartidos que el laboratorio **reutiliza** (`mna/`, `ac/`, `thevenin/`, `rf/`, `control/`)
se resumen en §3.

### 2.1 `contrato.py` — El contrato común de toda calculadora del laboratorio (§14.1)

- **`EntradaInvalida`**: petición mala: se dice por qué, no se revienta por dentro.
- **`ConvencionNoDeclarada`**: se pidió una magnitud ambigua sin declarar su convención (§14.1.2).
- `declara(...)`: declara las convenciones de un cálculo, o falla diciendo el motivo.
- `exacto(...)`: convierte a número exacto y **rechaza** los `float`.
- `decimal(...)`: como `exacto`, pero devuelve siempre `Decimal`.
- `con_precision(prec)`: el contexto de `prec` dígitos, de verdad aplicado mientras se usa.
- `magnitud(...)`: construye una `Quantity` validando **antes** de que exista.
- `ejemplo_de(...)`: la unidad que se oyó de verdad para un nombre parecido.
- **`Paso`**: un paso de la traza: qué se hizo, antes, después y **por qué**.
- **`Traza`**: los pasos del cálculo; sin al menos un paso con motivo no hay cálculo.
- **`Sello`**: qué se comprobó y cómo (§14.1.5).
- **`Resultado`**: lo que devuelve una calculadora: valor, pasos, sello y validez.
- **`Validez`**: declara la condición de una fórmula aproximada y **la comprueba**.

### 2.2 `calculadoras.py` — Catálogo de calculadoras (ficha B.4, §14.2)

- **`Calculadora`**: ficha B.4 de una calculadora.
- `registra(...)`: registra una ficha en el catálogo.
- `busca(...)`: buscador §14.4 por id, magnitud, asignatura o palabra del título.

### 2.3 `canonicos.py` — El banco de circuitos canónicos con solución conocida (§20.4)

- `gauss(...)`: eliminación de Gauss con pivoteo parcial sobre `Fraction`.
- **`Canonico`**: un circuito con su solución conocida y el por qué de esa solución.
- `registra(...)`: registra un canónico.
- `nombres()`: los nombres del banco.
- `busca(...)`: recupera un canónico por nombre.

### 2.4 `ecuaciones.py` — Catálogo de ecuaciones con unidades y validez (Anexo A)

- **`PuntoPrueba`**: un caso numérico: entradas como las escribe un estudiante y lo esperado.
- **`EcuacionCatalogo`**: una ley o relación del Anexo A, como dato validable.
- `registra(...)`: registra una ecuación.
- `todas()`: el catálogo completo.
- `nombres()`: los nombres del catálogo.
- `evaluables()`: las ecuaciones evaluables por el motor.
- `busca(...)`: buscador del catálogo.
- `valida(...)`: comprueba una entrada y devuelve sus fallos (vacío = válida).
- `valida_todo()`: valida el catálogo entero; vacío = el catálogo arranca.

### 2.5 `invariantes.py` — Las nueve invariantes físicas, ejecutables (§20.2)

- **`InvarianteRota`**: una solución que no cumple una ley de la física: no se muestra.
- **`VeredictoInvariante`**: el resultado de una comprobación (si se cumple y, si no, por qué).
- **`Informe`**: todas las comprobaciones de una solución, juntas.
- `kcl(...)`: en cada nodo, lo que entra es lo que sale.
- `kvl(...)`: en cada malla, la suma de tensiones es cero.
- `balance_potencias(...)`: lo que se consume es lo que se entrega (convención pasiva, §14.2.1).
- **`Region`**: el estado que un dispositivo dice tener y por qué.
- `regiones(...)`: comprueba que la región que dice cada dispositivo es coherente.
- `pasiva(...)`: una red sin fuentes no genera energía: ninguna potencia puede ser < 0.
- `estable(...)`: el transitorio no se va sin que se haya declarado realimentación.
- `dimensiones(...)`: cada magnitud tiene que medir lo que dice medir.
- `reciproca(...)`: en una red pasiva, `z₁₂ = z₂₁` (y `S₁₂ = S₂₁`).
- `comprueba(...)`: ejecuta todo lo que se le dé y devuelve el informe.
- **`SumaExacta`**: acumulador exacto de sumas de productos agrupado por denominador.
- `producto(...)`: numerador y denominador del producto exacto, sin reducir.
- `suma_exacta(...)`: suma exacta (o de valores absolutos) agrupando por denominador.

### 2.6 `metodo_comun.py` — Base común de los métodos DC (§4)

- `halla_ref(...)`: la red de referencia (`0` o `GND`, insensible a mayúsculas).
- `a_fraccion(...)`: `Quantity` a `Fraction` exacta (`Fraction(Decimal)` no pierde nada).
- `ramas(...)`: `(componente, red_a, red_b)` por cada rama de dos pines, en pin-orden.
- **`SolucionDC`**: tensiones de nudo y corrientes de rama exactas (unidades base).
- `resuelve_sistema(...)`: Gauss propio de CI-0; el pivote nulo es sistema singular.
- `fmt_frac(...)`: como lo escribiría un alumno: entero o fracción, con unidad.

### 2.7 `metodo_mallas.py` — Corrientes de malla sobre ciclos fundamentales (M-MESH)

- `aplicable(...)`: ¿puede este método resolver el circuito?
- `coste(...)`: coste estimado para la elección de método.
- `ejecuta(...)`: corre el método y devuelve su `SolucionDC` con pasos.

### 2.8 `metodo_millman.py` — Millman entre dos nudos (M-MIL)

- **`_Rama`**: una rama del cálculo de Millman.
- `aplicable(...)`, `coste(...)`, `ejecuta(...)`: interfaz común del método.

### 2.9 `metodo_mna.py` — El MNA certificado con pasos de formulación (M-MNA)

- `aplicable(...)`, `coste(...)`, `ejecuta(...)`: el método por excelencia; envuelve el motor MNA
  exacto y lo presenta con los pasos de formulación.

### 2.10 `metodo_nodal.py` — Tensiones de nudo con KCL explícita y supernudos (M-NODAL)

- `aplicable(...)`, `coste(...)`, `ejecuta(...)`: análisis nodal con KCL explícita y supernudos.

### 2.11 `metodo_reduccion.py` — Reducción serie/paralelo con vuelta atrás (M-SP / M-DIV)

- **`_Fusion`**: una fusión registrada (para deshacerla y repartir la solución).
- `aplicable(...)`, `coste(...)`, `ejecuta(...)`: reduce a una rama y reparte la solución hacia atrás.

### 2.12 `metodo_superposicion.py` — Superposición por linealidad (M-SUP)

- `aplicable(...)`, `coste(...)`, `ejecuta(...)`: cada aporte visible por separado.

### 2.13 `metodo_thevenin.py` — Thévenin y Norton envolviendo el análisis certificado (M-TH / M-NO)

- `aplicable(...)`: ¿procede un equivalente en el puerto dado?
- `coste_thevenin(...)`: coste del cálculo.
- `ejecuta_thevenin(...)`: devuelve `(SolucionDC, equivalente)` de Thévenin.
- `ejecuta_norton(...)`: devuelve `(SolucionDC, equivalente)` de Norton.

### 2.14 `selector.py` — El selector de método, determinista y explicable (§4.5)

- **`Eleccion`**: la elección de método y su justificación.
- `elige(...)`: aplica las reglas §4.5 en orden; **nunca adivina en silencio**.

### 2.15 `perfil.py` — Clasificar el circuito antes de resolverlo (§4.2, fase CLASSIFY)

- **`Perfil`**: fotografía del problema (fase `CLASSIFY`).
- `clasifica(...)`: mira el circuito y devuelve su perfil, sin resolver nada.

### 2.16 `solver.py` — La tubería completa clasificar→verificar en DC (§4.2)

- **`InformeDC`**: todo lo que deja una resolución DC: solución, traza y sello.
- `resolver_dc(...)`: resuelve el circuito en DC por la tubería §4.2.

### 2.17 `verificacion.py` — Verificación por segundo camino independiente (§4.12, fila DC)

- `verifica(...)`: contrasta una solución contra un método o ley independiente.

### 2.18 `pasos.py` — Los pasos del motor de circuitos (§4.3)

- **`Hipotesis`**: un supuesto con su estado: lo que se asume **se comprueba**.
- **`Paso`**: un paso de la traza: qué se hizo y por qué.
- **`Sello`**: el veredicto del segundo camino (§4.12).
- **`Traza`**: los pasos de una resolución, en orden.

### 2.19 `simbolico.py` — Cálculo simbólico de circuitos: impedancias en `s` y `H(s)` (§4.11/§4.12)

- **`Valor`**: un valor: un símbolo (`R1`, `s`) o un número (`2 kΩ`).
- **`Serie`**: suma de expresiones.
- **`Paralelo`**: paralelo de expresiones (formato UPC `//`).
- **`Producto`**: producto de expresiones.
- **`Cociente`**: cociente de expresiones.
- **`Neg`**: el opuesto de una expresión (para las sumas con signo del MNA simbólico).
- `texto(...)`: escribe la expresión en formato UPC: `R1//R2+R3`, `s*L1`, `1/(s*C1)`.
- `texto_de(...)`: texto de una expresión dada.
- `evalua(...)`: sustituye los símbolos de `valores` (o el número propio) y calcula. La coacción del
  valor de cada símbolo es parámetro (`convierte=Fraction` por defecto), así el mismo árbol sirve
  para el camino real y para los fasores.
- `simbolos_de(...)`: los símbolos que aparecen en la expresión.
- **`Paso`**: un paso de la reducción simbólica.
- **`InformeSimbolico`**: lo que deja una reducción simbólica (§4.11/§4.12): estado, texto, pasos,
  contraste y valor numérico cuando no hay símbolos.
- **`PuntoBarrido`**: un punto del barrido de `H(jω)`: la frecuencia, `|H|∠φ` y si coincidió.
- **`InformeBarrido`**: el barrido de `|H(jω)|∠φ` de `H(s)` (ola 15, reutiliza el contraste a `jω`).
- `equivalente_simbolico(...)`: impedancia equivalente entre dos nodos (R, L, C), en `s`, formato UPC.
- `funcion_transferencia(...)`: `H(s) = V_salida/V_entrada` para un **divisor** (Z1 serie, Z2 a común).
- `contraste_frecuencia(...)`: contrasta `H(s)` en `s = jω` con el motor de CA (§4.12, tercer camino).
- `barrido_frecuencia(...)`: barre `|H(jω)|∠φ` de `H(s)` sobre una lista de frecuencias (ola 15, §4.12).

### 2.20 `mna_simbolico.py` — El MNA simbólico, o el puente (y el amplificador) dejan de declararse (§4.11/§4.12)

- **`_Fuera`**: un caso que este módulo no cubre: se declara, no se aproxima.
- `equivalente_mna(...)`: `Z(s)` entre dos nudos por MNA simbólico; `None` si está fuera de alcance.
- `transferencia_mna(...)`: `H(s) = V_salida/V_entrada` por MNA simbólico; `None` si está fuera de alcance.

Admite **fuentes dependientes** E (VCVS), G (VCCS), H (CCVS), F (CCCS) y el op-amp ideal `O`, con la
ganancia como **símbolo** o número; reutiliza `VOLTAGE_BRANCH_TYPES` de `mna/dependent.py` para no
divergir del motor numérico. Un control **circular** se detecta y se declara (`_Fuera`); sin tope fijo de
incógnitas ni de símbolos desde el 2026-11-08 (`TOPE_DP = 12` decide DP vs Bareiss), sin
`LIMIT_EXCEEDED` por tamaño.

### 2.21 `laplace.py` — Tabla de Laplace, fracciones parciales y vuelta (§4.8)

- `factoriza(...)`: lineales (con multiplicidad) + como mucho una cuadrática irreducible.
- **`Termino`**: un sumando de la antitransformada, evaluable en `Decimal`.
- `fracciones_parciales(...)`: descompone `N/D` en términos + resto polinómico.
- `valor_inicial(...)`: `f(0⁺) = lim s→∞ s·F(s)` (cociente de líderes si los grados coinciden).
- `valor_final(...)`: `f(∞) = lim s→0 s·F(s)`; exige polos estables (Routh certificado).
- `mcd(...)`: máximo común divisor **mónico** de dos polinomios (Euclides exacto).
- El álgebra de polinomios es pública: `suma`, `multiplica`, `divide`, `evalua`, `deriva`, `grado`,
  `limpia`, `mcd`.

### 2.22 `laplace_circuito.py` — El circuito transformado, resuelto: de `V(s)` a `x(t)` (§4.8)

- **`Racional`**: una función racional exacta en `s`, en forma canónica (`Racional.de`).
- `tension_en_s(...)`: `V_nodo(s)` del circuito transformado, exacto (§4.8 pasos 1-2).
- **`InformeLaplace`**: lo que deja resolver el circuito transformado (§4.8).
- `circuito_en_s(...)`: el transformado en un `s` **real**: resistencias, y las c.i. en fuentes.
  Tiene un parámetro opcional `emitir` que avisa tras sustituir cada elemento.
- `resolver_laplace(...)`: resuelve el circuito transformado y vuelve al tiempo (§4.8).
- `condiciones_previas(...)`: `v_C(0⁻)` e `i_L(0⁻)` del régimen permanente **previo** (§4.8 paso 2).

### 2.23 `bode.py` — Asíntotas y curva real de Bode con errores explícitos (§5)

- **`Esquina`**: un polo/cero: pulsación, orden y signo (+cero, −polo).
- **`FormaBode`**: `H(s)` factorizada estilo Bode.
- `magnitud_asintotica(...)`: suma de contribuciones en dB (amplitud, `20·log10`).
- `fase_asintotica(...)`: suma de fases en grados (`±90°` por polo/cero, repartidos en la transición).
- `magnitud_real(...)`: `(|H|` en dB, fase en grados) evaluando el complejo.
- `errores(...)`: error máximo asintótica vs real por esquina (simple ∓3 dB en la esquina, etc.).

### 2.24 `sintesis.py` — Del Bode asintótico a un `H(s)` compatible (§5, síntesis inversa)

- **`Lectura`**: un tramo plano del Bode de magnitud: `(w_ini, pendiente_dB_dec)`.
- **`HsCompatible`**: la `H(s)` compatible con la lectura.
- `sintesis_inversa(...)`: de `[(ω, Δpendiente)]` + un punto de lectura, a `H(s)`.
- `sketch_rc(...)`: etapas RC desacopladas por polo/cero real (hipótesis escrita).

### 2.25 `fasores.py` — Régimen sinusoidal permanente con pasos (§4.9)

- **`InformeFasorial`**: el resultado fasorial con su traza.
- `solve_fasorial(...)`: RPS a una frecuencia con pasos, convenio declarado y sello.

### 2.26 `transitorio.py` — Transitorios de primer orden con conmutación (§4.7)

- **`Tramo`**: un intervalo temporal con su topología.
- **`EstadoInicial`**: de dónde sale `x(t0⁺)`: valor dado o permanente previo.
- **`TramoResuelto`**: la solución de un tramo.
- **`SolucionTransitorio`**: la solución completa por tramos.
- `solve_transitorio(...)`: tres constantes por tramo, con continuidad y verificación numérica.
- `solve_con_diodos(...)`: transitorio con diodos a tramos (§4.7.7): estados por tramo.

### 2.27 `tramos.py` — Diodos a tramos con estados comprobados (§4.6)

- **`ModeloInconsistente`**: ningún estado a tramos es consistente (`INCONSISTENT_MODEL`, §4.13).
- **`ModeloDiodo`**: el modelo a tramos de un diodo.
- **`SolucionTramos`**: la solución del estado consistente.
- `solve_piecewise(...)`: enumera estados, comprueba cada uno y devuelve el consistente.

### 2.28 `dibujo.py` — El esquema se transforma según el modo (§6)

- **`Sustitucion`**: qué sustituye a qué y por qué (una fila de la leyenda animada).
- **`Transformacion`**: el circuito transformado con su explicación y sus datos.
- **`Paso`**: un fotograma: estado completo (reversible) y su explicación.
- **`Pregunta`**: pregunta de tutor para un paso: predecir la sustitución antes de verla.
- `pregunta(...)`: pregunta de tutor de un paso (`None` si no hay sustitución que predecir).
- **`_Colector`**: recoge el estado tras cada sustitución mientras el modo se aplica.
- Modos de transformación (uno por familia de análisis):
  - `a_continua(...)`: régimen permanente DC con la sustitución explicada.
  - `a_media_banda(...)`: media banda con cada sustitución registrada.
  - `a_transitorio(...)`: circuito del instante con C/L a fuentes (condición dada).
  - `a_conmutacion(...)`: circuito del tramo tras conmutar (misma física, otro instante).
  - `a_pequena_senal(...)`: punto Q → circuito incremental con la comprobación en AC (expone su
    punto Q en `datos["punto_q"]` para el contexto del grafo de §6.4).
  - `a_thevenin(...)`: toda la red lineal como su equivalente en el puerto dado.
  - `a_fasores(...)`: el esquema en régimen sinusoidal: topología intacta, convenio fijo.
  - `a_laplace(...)`: el circuito transformado en un `s` **real**, dibujado (M6, §6.6.5).
  - `a_laplace_simbolico(...)`: el transformado con etiquetas **simbólicas** (`s*L1`, `1/(s*C1)`,
    `V1/s`), sin `s` numérico (M6, §6.6.5 `TR-S-1`; ola 5).
  - `a_dos_puertos(...)`: puertos validados y matriz Z/Y/H/ABCD por el motor.
  - `a_diodo_tramos(...)`: cada diodo según su estado supuesto (hipótesis explícita).
- `transformacion(...)`: el resultado certificado de un modo (sin paso a paso).
- `pasos(...)`: la transformación como estados completos y reversibles.
- `familia(...)`: la familia §6.5/§6.6 del modo (`M2a`…), o `""` si no existe.
- `grafo(...)`: el **grafo transformado completo** de §6.4 del modo (delega en `grafo_transformado`,
  CI-3 ola 6).
- `ruido_de(...)`: normaliza la contribución de ruido por fuente (L10, §6.8.1) a `{ref: texto}`. El
  enganche de datos de la capa; hoy ningún modo la calcula (M11, CI-9).

### 2.29 `editor.py` — Dominio del editor: historial, selección y DRC (§7)

- **`Historial`**: pila de estados con límite; `aplica` guarda, deshacer/rehacer navegan.
- **`Seleccion`**: refs elegidas; vacía es válida (no hay nada que borrar).
- `suprime(...)`: el circuito sin las elegidas (las redes se recalculan solas).
- `mueve(...)`: desplaza las elegidas en rejilla (las demás, quietas).
- `copia(...)`: las elegidas a `circuits/1` en texto (viaja con `pos` y `rot`).
- `duplica(...)`: copiar y pegar la selección en un solo paso (refs y redes frescas).
- `pega(...)`: pega el texto del portapapeles con desplazamiento.
- `doc_componente_a(...)`: una entrada del esquema a `Component` con redes remapeadas.
- **`Hallazgo`**: un problema del DRC: código, severidad, dónde y por qué.
- `drc(...)`: pasa el DRC y devuelve los hallazgos (vacío = limpio).
- **`FichaTipo`**: un tipo colocable: nombre, pines, valor y parámetros por defecto.
- `estilo_valido(...)`: IEC 60617 por defecto (D5); ANSI/IEEE alternable.

### 2.30 `schematic.py` — Esquema `circuits/1` (Anexo B.1)

- **`EsquemaEntry`**: un componente del esquema (el `pos` puede ser `None`: auto-coloca CI-4).
- **`SchematicDoc`**: el documento de esquema. Lleva `anotaciones` (§6.3, L12: texto, flechas, regiones del
  usuario) como clave `annotations` del `circuits/1`, **solo dibujo** (no cambia lo que se simula).
- **`ANOTACION_KINDS`**: los tipos de anotación admitidos (`text`, `arrow`, `region`, `probe`, `note`).

### 2.31 `bloques.py` — Hojas y bloques: una hoja con interfaz de pines vista como símbolo (§7.7)

- **`SubSheet`**: una hoja reutilizable: su interfaz de pines y el circuito de dentro.
- `subckt_text(...)`: la hoja como `.subckt` (interfaz + cuerpo), sin el `.end` de arriba.
- `aplanar(...)`: circuito plano equivalente: cada bloque sustituido por su hoja.
- `biblioteca_a_json(...)` / `biblioteca_de_json(...)`: serialización de la biblioteca de hojas.
- `redes_frontera(...)`: redes que la selección comparte con el resto (los futuros pines).
- `agrupa(...)`: mete la selección en una hoja nueva y deja un bloque `X<n>` en su lugar.
- `desagrupa(...)`: saca el contenido de un bloque de vuelta al circuito de arriba (§7.7).
- `compara(...)` / `compara_circuitos(...)`: diferencias entre versiones, en lenguaje llano.
- `catalogo(...)`: las hojas de la biblioteca como filas de catálogo (nombre y nº de pines).
- `usan_hoja(...)`: quién usa la hoja `nombre`, como `(ámbito, ref)` ordenado.
- `renombra_hoja(...)` / `renombra_hoja_en_circuito(...)`: renombrado de hojas y sus usos.
- `borra_hoja(...)`: quita una hoja de la biblioteca; se niega si aún la usa alguien.

### 2.32 `buses.py` — Grupos de redes nombrados `A[3]`, `A[2]`, … (§7.2)

- `es_nombre_de_bus(...)`: ¿`texto` tiene forma de miembro de bus (`A[3]`)?
- `descompone(...)`: `A[3]` → `("A", 3)`; `None` si no es un miembro de bus.
- `miembro(...)`: el nombre canónico de la línea `indice` del bus `base` (`A[3]`).
- **`Bus`**: un grupo de redes `BASE[msb..lsb]` y los índices que existen de verdad.
- `buses_de(...)`: agrupa las redes con forma de miembro de bus: `{base: Bus}` ordenado.
- `revisa_buses(...)`: hallazgos de buses como `(código, ref, motivo)`.
- `comprueba_buses(...)`: los hallazgos de `revisa_buses` en texto plano.

### 2.33 `cableado.py` — Cables y uniones explícitos (§6.3 y §7.2)

- `cables_de_redes(...)`: tramos y uniones de cada red, a partir de los anclajes de sus pines.
- `grupos_de(...)`: raíz de cada punto: los pines con la misma raíz están unidos por cables.
- `comprueba_conectividad(...)`: errores de §6.3(c): la geometría y el netlist no dicen lo mismo.

### 2.34 `salidas.py` — BOM, netlist jerárquico e informe de práctica (§7.9)

- **`BomRow`**: una línea de la lista de materiales: un tipo con un valor, y sus refs.
- `bom(...)`: las piezas agrupadas por tipo, valor y unidad, con sus referencias.
- `bom_csv(...)`: la lista de materiales como CSV (cabecera fija, referencias con `;`).
- `netlist_jerarquico(...)`: el netlist de arriba más un `.subckt` por cada hoja que alcanza.
- `informe_practica(...)`: el informe de práctica como `Document` de `documents/`.
- `render_informe(...)`: renderiza el informe: `md` (por defecto), `html` o `latex`.

### 2.35 `spice.py` — SPICE de subconjunto declarado, en las dos direcciones (Anexo B.6)

- **`InformeSpice`**: lo que la importación no pudo traer, explicado.
- **`_Subckt`**: una definición `.subckt` resuelta por el parser.
- `parse_spice(...)`: SPICE → `(Circuit, informe)`. La primera línea es el título.
- `genera_spice(...)`: `Circuit` → SPICE canónico (determinista, ordenado por ref).

### 2.36 `simulacion.py` — Todos los análisis con pasos y segundo camino (§8)

- **`Analisis`**: qué correr, como dato (no como llamada).
- **`ResultadoSim`**: el resultado del análisis.
- `mide(...)`: medidas §8.9.4 sobre muestras (todo `Decimal`, sin reloj).
- `corre(...)`: despacha el análisis con pasos y verificación.
- `equivalente_pi(...)`: cada línea ideal `Z` cambiada por su π exacto a una frecuencia. Es el segundo camino del AC rápido con líneas: lo resuelve el motor de CA exacto.

Módulos de apoyo de la simulación (CI-6, `circuits/sim_*.py`):

- **`sim_control.py`**: `Control` (cancelar, plazo, progreso, parciales), `punto`, y reanudación con huella (`guarda`/`recupera`). Estados: `EstadoTran`, `EstadoMC`, `EstadoLista`. `recorre` es el bucle reanudable de elementos independientes (AC exacto por bloques, esquinas de WORST, familias de PARAM). También `SimulationReport`.
- **`sim_transitorio.py`**: `integra` por trozos (motor exacto o rápido) y `corre_tran` (TR contra TR/2). Además:
  - interruptor controlado por tiempo (una `R` con `interruptor`);
  - `quiebros`, con los retrasados por las líneas;
  - `estacionario`, el régimen permanente por disparo (`TRAN {"estacionario": T}`), y `comprueba_periodico`;
  - `elige_motor`.
- **`sim_op.py`**: OP no lineal con rescates (pnjlim, `.nodeset`, GMIN, fuentes) y `hipotesis_region`.
- **`sim_mc.py`**, **`sim_parametrico.py`** (familias, temperatura con `MODELO_T`/`_modelo_t`, objetivo, optimización), **`sim_ac.py`**, **`sim_ruido.py`**, **`sim_fourier.py`**, **`sim_medidas.py`**, **`sim_csv.py`**.
- **`sim_arreglos.py`**: arreglos que propone un error (`para_drc`, `describe`, `aplica`, `aplicables`); nunca se aplican solos.
- Aplicación: `application/simulacion_cola.py` (`ColaSimulacion`: encola, parcial, cancela, reanuda, arregla). `application/simulacion_maestria.py`:
  - `EnlaceEjercicio`, `enlaza`, `evidencia` y `aplica`, que lleva la evidencia a `MasteryService`;
  - `guarda` y `enlaces`, sobre la tabla `simulation_links`.

### 2.37 `examenes.py` — Casos dorados semilla (catálogo, canónicos y ejemplos del spec) (§5/§15)

- **`Caso`**: un apartado de examen ejecutable.
- `ejecuta(...)`: corre el caso por su motor y devuelve `(valor, unidad/dim)`.
- **`InvarianteRota_examen`**: un caso dorado sin sello: el examen no se da por bueno.
- `comprueba(...)`: ejecuta y compara con lo esperado (relativa `tol` + dimensión).

### 2.38 `calc_dc.py` — Calculadoras DC (§14.2.1 DC, CI-8 ola 1a)

- `calc_ohm_potencia(...)`: dadas 2 de `{V, I, R, P}`, las otras 2 (12 fórmulas).
- `calc_serie_e(...)`: valor normalizado más cercano (series admitidas: E12, E24) y error relativo.
- `calc_serie_paralelo(...)`: `Req` de N en serie o paralelo (R, C o L con su dual).
- `calc_divisor(...)`: `Vout` con carga opcional + error + `RL` mínima para error < 1 %.
- `calc_delta_y(...)`: Δ→Y (`Ra = Rb·Rc/Σ`) o Y→Δ, con vuelta como segundo camino.
- `calc_wheatstone(...)`: equilibrio + tensión de diagonal.
- `calc_thevenin_carga(...)`: `V/I/P` en la carga + `Pmax` por Norton y horquillado.
- `calc_millman(...)`: `Vm = Σ(Vk/Rk + Ik)/ΣGk`; rama `'V=12,R=4'`, `'I=0.5'` o `'R=10'`.
- `calc_divisor_diseno(...)`: dadas `Vin` y `Vout`, las 5 mejores parejas `(R1, R2)` de la serie.

### 2.39 `calc_tiempo.py` — Calculadoras de tiempo y dB (§14.2.1 tiempo + §14.2.2 dB, ola 1b)

- `calc_rc_tau(...)`: `τ`, subida 10–90 y establecimiento 1 %. El valor en `t` figura en la firma pero hoy no es operativo: el parámetro `t` se sombrea con la traza.
- `calc_rlc_2orden(...)`: tipo, `ζ`, `ω0`, `ωd`, `Mp`, `tp`, `ts` y `Q` (serie o paralelo).
- `calc_valor_eficaz(...)`: `Vrms`, medio rectificado, factor de forma y de cresta.
- `calc_db(...)`: razón↔dB (amplitud/potencia), refs `dBm/dBW/dBV/dBu/dBµV` y suma de niveles.

### 2.40 `calc_ac.py` — Calculadoras AC (§14.2.1 AC, ola 2a)

- `calc_impedancia(...)`: `Z` serie/paralelo a `f`, rectangular y polar, con admitancia.
- `calc_fasores(...)`: suma, resta, producto o cociente de dos fasores (fases en grados).
- `calc_potencia_ac(...)`: `P`, `Q`, `S`, `fp` (adelanto/retardo) y `C` para corregir el `fp`.
- `calc_resonancia(...)`: `f0`, `Q`, `BW`, `f1/f2` y sobretensión en L (serie) o corriente (paralelo).
- `calc_trifasica(...)`: tensiones/corrientes de fase y `P/Q/S` por las dos vías.
- `calc_transformador(...)`: `V2 = V1/n` y `Z` vista `= n²·RL`, con medida en el primario.
- `calc_colores(...)`: 4, 5 y 6 bandas ↔ valor con tolerancia y tempco.
- `calc_lc_geo(...)`: `C = εA/d`, `L = μN²A/ℓ`, `M = k√(L1·L2)`; áreas y distancias en SI.
- `calc_thevenin_norton(...)`: dada una forma, la otra (`In = Vth/Rth`); con `RL` se comparan en carga.

### 2.41 `calc_unidades.py` — Neper, prefijos, coherencia dimensional, cifras, tolerancias (ola 2b)

- `calc_neper(...)`: `Np`↔dB con la constante exacta `20·log10(e)`.
- `calc_prefijos(...)`: reescribe una magnitud con el prefijo de ingeniería que toca.
- `calc_dimensional(...)`: comprueba una fórmula con el motor (dimensión + dos puntos).
- `calc_cifras(...)`: redondea a N cifras significativas (`N ≥ 1`).
- `calc_tolerancias(...)`: serie/paralelo de 2 R con tolerancia %: peor caso + RSS.

### 2.42 `calc_dispositivos.py` — Calculadoras de dispositivos (§14.2.3, ola 3)

- `calc_semiconductor(...)`: `ni(T)`, `n/p` en equilibrio y resistividad del Si.
- `calc_pn(...)`: `Vbi`, anchura, campo máximo y capacidad de la unión.
- `calc_diodo(...)`: Shockley `I(Vd)`, `r_d` y punto Q con resistencia de carga.
- `calc_zener(...)`: `Rs`, `Iz`, `Pz` y regulaciones del regulador con zéner.
- `calc_rectificador(...)`: media onda / onda completa / puente con condensador.
- `calc_bjt_q(...)`: Q aproximado por divisor y región comprobada con Ebers-Moll.
- `calc_bjt_ps(...)`: `gm`, `rπ`, `ro`, `Av`, `Rin` y `Rout` del emisor común.
- `calc_mos_q(...)`: Q cuadrático del NMOS con divisor y región del nivel 1.
- `calc_mos_ps(...)`: `gm = 2·ID/Vov`, `ro = 1/(λ·ID)`, `Av` de la fuente común.
- `calc_jfet(...)`: Q cuadrático del JFET autopolarizado y su `gm`.
- `calc_parasitas(...)`: `fT = gm/(2π(Cπ+Cμ))` y capacidad Miller de entrada.
- `calc_termica(...)`: `Tj = Ta + P·Rth` y `Pmax = (Tjmax−Ta)/Rth` (grados como números).

### 2.43 `calc_analogico.py` — Calculadoras analógicas (§14.2.4, ola 4)

- `calc_opamp_real(...)`: ancho a ganancia dada, `fmax` por slew y error total de salida.
- `calc_realimentacion(...)`: `Af`, BW extendido, `Rin/Rout` y desensibilidad.
- `calc_filtro_rc(...)`: `fc = 1/(2πRC | L/R)` y respuesta en `f` (magnitud y fase).
- `calc_sallen_key(...)`: R para `fc` con C dada y K para la Q pedida (igual-R).
- `calc_orden_filtro(...)`: N mínimo que cumple `Ap` en `fp` y `As` en `fs` (Butterworth).
- `calc_oscilador(...)`: Wien (`f`, `K = 3`) o 555 astable (`f`, `D`) / monoestable (`t`).
- `calc_schmitt(...)`: umbrales `Vth/Vtl` e histéresis del Schmitt no inversor.
- `calc_espejo(...)`: `Iout`, error por base finita y `Rout` por Early.
- `calc_adc(...)`: LSB, `SQNR = 6.02N+1.76`, ENOB y `fs` mínima de Nyquist.
- `calc_ruido(...)`: tensión/corriente de ruido y figura de cascada (Friis).

### 2.44 `calc_opamp.py` — Op-amp ideal con MNA de segundo camino (§14.2.4 base)

- `calc_opamp(...)`: montajes con `Rs` en dict y `Vin/V1/V2` en dict de textos; el segundo camino
  es el MNA exacto.

### 2.45 `grafo_simbolico.py` — El grafo de valores simbólicos del transformado (§6.4/§6.6.5, CI-3 ola 5)

- **`ElementoSimbolico`**: `{ref, tipo, etiqueta, expr, pines, origen, regla}` — un elemento del
  transformado con su etiqueta (§4.11), su **procedencia** (`origen` = ref del esquema original) y su
  regla (`TR-S-1`).
- **`GrafoSimbolico`**: el grafo inmutable, determinista y **serializable** (`to_dict`,
  `circuit-symbolic/1`): `etiquetas()` y `por(ref)`.
- `construye_laplace(...)`: deriva el grafo del **mismo** transformado que el motor
  (`laplace_circuito.circuito_en_s`) y lo **certifica** con un segundo camino exacto (cada etiqueta,
  en varios `s` reales `PUNTOS_S`, da el valor exacto del elemento numérico); o `(None, motivo)` si no
  se cubre.
- `agrupa_por_origen(...)` y `circuito_de_dibujo(...)`: vierten el grafo al dibujo (misma topología +
  `parameters["simbolico"]`). Sin Qt.

### 2.46 `grafo_transformado.py` — El grafo transformado completo de §6.4 (CI-3 ola 6)

- **`Origen`**: la **procedencia** de un elemento (`source_refs`, `rule_id`, `step_id`, `reason_id`).
- **`NodoGrafo`**: un nudo del grafo final: `{id, net, merged_from, role}` (`role` ∈ `normal` /
  `ground_ac` / `virtual_ground` / `port+` / `port-`).
- **`ElementoGrafo`**: un elemento final con su `params` (valor `Quantity.format()` + parámetros), sus
  `pins` (a **ids de nodo**), su `origin` y su `style` (`unchanged`/`replaced`/`new`/`removed_ghost`/
  `shorted`/`opened`/`zeroed`).
- **`Fantasma`**: lo eliminado (`{source_ref, how, rule_id}`; `how` ∈ `open`/`short`/`zeroed`/`replaced`).
- **`Equivalencia`**: una regla aplicada (`{rule_id, before, after, formula_id, note}`).
- **`PasoGrafo`**: un paso de la animación §6.10 (`{id, index, title, rule_id, highlights, assumptions,
  duration_ms, easing}`), con `refs`.
- **`ContextoTransformado`**: `{familia, freq_band, omega, s, puerto, t_switch, punto_q, region_activa,
  hipotesis, convenios}`.
- **`GrafoTransformado`**: el grafo inmutable, determinista y **serializable** (`to_dict`,
  `circuit-transform/1`): `nodo(net)`, `elemento(ref)`, `por_estilo(estilo)`, `redes()`.
- `construye(circuito, modo, **kw)`: lo **deriva de la secuencia certificada** (`dibujo.pasos` /
  `transformacion`) para los **11 modos** —numera nodos, deduce las fusiones de cortocircuito
  (`_fusiones`, con un `funde` local), asigna la procedencia de cada elemento y traduce las `Sustitucion` a `Equivalencia`—
  **sin recalcular física**. Sin Qt.

### 2.47 `diagrama_bloques.py` — La vista de bloques / grafo de flujo de señal (TR-S-2, §6.6.5, olas 1–5)

- **`NodoSFG`**, **`RamaSFG`**, **`DiagramaBloques`**: el grafo de flujo de señal inmutable, determinista
  y **serializable** (`to_dict`/`from_dict`, versión `block-view/1`). Los nudos son las **tensiones de
  nodo**; las ramas son las **admitancias** entre ellos con su ganancia simbólica.
- `construye_bloques(circuito, …, entrada, salida)`: **deriva** el grafo del transformado simbólico
  (TR-S-1) de `grafo_simbolico`. Elementos fuera de R/L/C/V/I se **declaran**. Sin Qt.
- **`funcion_transferencia(diagrama, entrada, salida)`**: la función de transferencia por Cramer sobre la
  matriz nodal de admitancias (equivalente a la regla de Mason), como `simbolico.Expr`.
- **`mason_terminos`** (→ `TerminosMason`: `caminos`, `lazos`, `delta`, `numerador`),
  **`funcion_transferencia_mason`** y **`verifica_mason`**: la regla de Mason **literal** (caminos
  directos, lazos y productos de lazos que no se tocan) sobre el grafo nodal en forma normal `M = I − A`,
  contrastada con Cramer por evaluación exacta en puntos reales de `s` (sin `float`). El número de
  caminos/lazos está **acotado**; al excederse se declara `LIMIT_EXCEEDED`, nunca se trunca en silencio.
- **`simplifica_bloques`** (→ lista de `PasoSimplificacion`): reduce el diagrama paso a paso por serie
  (producto), paralelo (suma), realimentación (`G/(1−G·H)`) y auto-lazo (`1/(1−L)`), registrando
  antes/después, refs fusionadas, ganancia equivalente y resaltados. Cada reducción se acepta **solo si
  conserva** la transferencia; lo que no se reduce se deja sin reducir (no se aproxima).
- **`bloques_clasicos`** (→ `DiagramaClasico` con `BloqueGanancia`, `Sumador`, `Toma`, `Fuente`):
  reescribe el grafo con los bloques clásicos de un diagrama de bloques.

### 2.48 `ui/bloques.py` — El render del grafo de flujo de señal (TR-S-2, ola 5)

- `niveles_de(diagrama, entrada)` y `dispone_nodos(diagrama, rect)`: disposición por **niveles** (pura y
  determinista; los nudos se colocan en columnas según su distancia a la entrada).
- `pinta_diagrama_bloques(painter, diagrama, rect, *, escala, resaltados, colores)`: pinta los nudos
  (círculos con su etiqueta) y las ramas (flechas con su ganancia), con resaltado opcional.
- `BloquesView(QWidget)`: panel que muestra un `DiagramaBloques`. `TransformPage` lo ofrece con el
  conmutador «Vista de bloques» (habilitado solo cuando la derivación es posible).

### 2.49 El motor de control con pasos (`control/stability.py`, `locus.py`, `margins.py` — CI-12.1, olas 1–3)

CI-12.1 amplía el motor SISO `control/` (F8-P1) —exacto, sin `float`— con lo que faltaba de §13.3:

- **`routh_gain_range(den, num)`** (→ `GainRangeResult`): Routh **paramétrico** en la ganancia `K` para el
  lazo `L = K·num/den`. Cada entrada de la tabla es una **función racional de `K`** con coeficientes
  `Fraction`; las condiciones de la primera columna se resuelven por raíces reales y signos en los
  intervalos. Devuelve el rango de estabilidad (`0 < K < 6`), `K_crit`, la primera columna, y el
  polinomio auxiliar `A(s)` con sus cruces `±jω`. **Nunca** da un rango adivinado.
- **`hurwitz_determinants(poly)`** (→ `HurwitzResult`): los determinantes Δ_k exactos (Gauss sobre
  `Fraction`); estable ⇔ coeficiente director > 0 y todos los Δ_k > 0.
- **`jury_of_poly(poly)`** (→ `JuryResult`): criterio de **Jury** para sistemas discretos (`|z| < 1`);
  por encima de un grado razonable se declara `UNSUPPORTED` en vez de adivinar.
- **`locus_steps(loop)`** (→ `LocusSteps`/`LocusStep`): el lugar de las raíces **regla a regla** (ramas,
  simetría, segmentos del eje real, asíntotas —solo si `n ≠ m`—, puntos de ruptura válidos y rechazados,
  ángulos de salida/llegada, cruce `jω` y `K` por condición de módulo), reutilizando las funciones ya
  existentes; la regla que no se puede calcular se declara.
- **`nyquist(loop)`** (→ `NyquistReport`): principio del argumento sobre el contorno de Nyquist (eje `jω`
  con **indentaciones** en los polos imaginarios, arco grande), índice de rotación alrededor de `−1`
  (convención `n` horario, `z = p + n`), y **contraste con Routh** del lazo cerrado; si disienten →
  `INCONSISTENT`.
- **`nichols(loop)`** (→ `NicholsReport`): carta de Nichols con círculos M/N y margenes, reutilizando
  `margins` (15 tests).

Caso dorado (§13.10.4): `s³ + 3s² + 2s + K` → `0 < K < 6`, `K_crit = 6`, `A(s) = 3s² + 6 → s = ±j√2`;
LGR `K/(s(s+1)(s+2))` → asíntotas 60°/180°/300°, centroide `−1`, ruptura `−0,4226` (`K = 0,385`), cruce
`ω = √2`, `K = 6`; Nyquist con `K = 1` → `P = 0`, `N = 0`, `Z = 0` (coincide con Routh).

### 2.50 Respuesta temporal, especificaciones y errores en régimen permanente (`response.py`, `steady_state.py` — CI-12.1, ola 4)

CI-12.1 ola 4 cierra CI-CT-01/02/03:

- **`first_order_metrics(k, tau)`** (→ `FirstOrderMetrics`): `t_r(10-90 %) = τ·ln 9`,
  `t_s(2 %) = τ·ln 50`, `t_95 = τ·ln 20` (con sus coeficientes 2,197/3,912/2,996).
- **`zeta_from_overshoot(M_p)`**: la **inversión** `ζ = −ln M_p/√(π² + ln² M_p)`.
- **`step_specifications(loop)`** (→ `StepSpecs`): muestrea el escalón del lazo cerrado y **mide** sobre la
  curva `M_p`, `t_p`, `t_r`, `t_s` y el valor final, contrastándolos con la referencia analítica
  (`second_order_metrics`); un lazo cerrado inestable o marginal se **declara**, no se mide.
- **`dominant_poles(loop)`** y **`pole_zero_cancellation(loop, tol)`**: polos dominantes y cancelaciones
  cero-polo declaradas. (`tf.cancellation_report` da además la política exacta por mcd.)
- **`system_type(loop)`**, **`error_constants(loop)`** (→ `ErrorConstants`: `Kp`, `Kv`, `Ka` por límites
  exactos) y **`steady_state_error(loop, input_kind)`** (→ `SteadyStateError`): `e_ss` según el tipo y la
  entrada, con la **hipótesis del valor final comprobada** contra Routh; si el lazo cerrado no es estable
  no se devuelve `e_ss` (`applicable = False`).
- **`disturbance_error(loop, kind)`** (→ `DisturbanceError`): error por perturbación en escalón
  (13 tests).

Caso verificado: `ω_n = 10`, `ζ = 0,5` → `M_p = 16,30 %`, `t_p = 0,363 s`, `t_s ≈ 0,8 s`;
`L = K/(s(s+1)(s+2))` (tipo 1) → `K_v = K/2`, rampa `e_ss = 2/K`.

### 2.51 Puente circuito -> H(s) (`circuits/control_bridge.py`)

- **`circuito_a_transferencia(circuito, entrada, salida, comun)`** (→ `ControlBridgeReport`): construye la
  `H(s)` exacta desde un circuito mediante el MNA simbólico, con validación de redes y declaración de
  los casos no soportados. Exacto, sin `float` (6 tests).
- **Vista `Control`** en `ui/circuits.py`: vista del panel (`btn_view_control` → `control`),
  con la `ControlPage` de §13.5 (3 tests).

### 2.52 Compensadores de avance y retardo (`control/compensators.py` — CI-12.2, ola 1)

- **`lead_compensator(phi_m_deg, omega_m=… | T=…)`** (→ `CompensatorDesign`): adelanto
  `(1 + sT)/(1 + sαT)` con `α = (1 − sin φ_m)/(1 + sin φ_m)`, `ω_m = 1/(T√α)` y `|C(jω_m)| = 1/√α`
  (ejemplo `φ_m = 45°` → `α = 0,1716`). Exacto, sin `float`.
- **`lag_compensator(beta, T)`** (→ `CompensatorDesign`): retardo `(1 + sT)/(1 + sβT)` con `β > 1`,
  ganancia unidad en continua y atenuación `1/β` en alta frecuencia. **Errata corregida** en
  §13.3.7: la forma escrita `(1 + sβT)/(1 + sT)` con `β > 1` adelanta fase y sube la ganancia
  (es la de avance); el retardo real es su recíproca.
- Un avance y un retardo se encadenan con `tf.series(lead.tf, lag.tf)`.
- Pruebas: `tests/test_f8p1_control_ci12_compensators.py` (22).

### 2.53 Realimentación de estado, observador y Lyapunov (`control/state_design.py` — CI-12.2, ola 2)

- **`place_poles(A, B, poles)`** y **`ackermann_gain(A, B, poles)`** (→ `K`, 1×n): colocación de
  polos por igualación de coeficientes (forma canónica controlable) y por la fórmula de Ackermann
  `K = e_n·𝒞⁻¹·φ_d(A)`; ambos coinciden. Ejemplo dorado `A=[[0,1],[0,0]]`, `B=[0;1]`, polos
  `−1,−2` → `K = [2 3]`. Exacto (`Fraction`), sin `float`.
- **`observer_gain(A, C, poles)`** (→ `L`, n×1): observador por dualidad sobre `(Aᵀ, Cᵀ)`, `L = Kᵀ`.
- **`lyapunov(A, Q)`** / **`lyapunov_stability(A)`** (→ `LyapunovResult`): resuelve `AᵀP + PA = −Q`
  como sistema lineal en las entradas de `P` (Kronecker) y decide `P > 0` por Sylvester
  (`A = [[0,1],[-2,-3]]`, `Q = I` → `P = [[5/4,1/4],[1/4,1/4]]`); caso singular declarado.
- Pruebas: `tests/test_f8p1_control_ci12_statedesign.py` (17).

### 2.54 Discretización: exponencial de matriz, ZOH y Tustin (`control/discrete.py` — CI-12.2, ola 3)

- **`matrix_exponential(A, t)`** (→ `e^{At}`): serie de Taylor con **escalado y cuadrado** (sin
  descomposición espectral), válida para cualquier `A` cuadrada (espectro real, repetido, complejo o
  defectuoso); cumple `e^{A·0} = I` y `det e^{At} = e^{tr(A) t}`. Solo se declara `UNSUPPORTED` si
  `‖A·t‖∞` supera el rango de la serie (`MAX_SQUARINGS = 4096`).
- **`zoh(A, B, T)`** (→ `ZohDiscretization`): `Φ = e^{AT}` y `Γ = (∫₀ᵀ e^{Aτ}dτ)·B`; dorado
  `1/(s+1)` → `Φ = e^{−T}`, `Γ = 1 − e^{−T}`.
- **`tustin(h, T, prewarp=…)`** (→ `TustinResult`): sustitución bilineal `s = c(z−1)/(z+1)`, con
  prewarping `c = ω_p/tan(ω_p T/2)` que reproduce `H(jω_p)` en la rejilla; dorado `1/(s+1)`, `T=1`
  → `(z+1)/(3z−1)`.
- **`is_discrete_stable(den)`**: `|z| < 1` por Jury. Incluye la **corrección del signo de Jury**
  para grado impar (`(−1)^n F(−1)`), que invertía el veredicto.
- Pruebas: `tests/test_f8p1_control_ci12_discrete.py` (19).

### 2.55 Errores en régimen permanente discretos (`control/discrete_analysis.py` — CI-12.2, ola 4)

- **`system_type(G)`** (reexportado como `discrete_system_type`): multiplicidad del polo en `z = 1`.
- **`error_constants(G, T)`** (→ `DiscreteErrorConstants`, reexportado como `discrete_error_constants`): `K_p = lim_{z→1} G(z)`,
  `K_v = lim_{z→1} (z−1)/T·G(z)`, `K_a = lim_{z→1} (z−1)²/T²·G(z)`, exactos (`Fraction`).
- **`steady_state_error(G, kind, T)`** (→ `DiscreteSteadyStateError`, reexportado como `discrete_steady_state_error`): `e_ss` por el
  teorema del valor final **discreto**, condicionado a que el bucle cerrado esté dentro del
  círculo unidad (Jury + Durand-Kerner). Bucle inestable → `applicable=False`, sin `e_ss`.
- **`step_response(G, n)`** (reexportado como `discrete_step_response`): respuesta al escalón exacta por la ecuación en diferencias.
- Pruebas: `tests/test_f8p1_control_ci12_discrete_analysis.py` (21).

### 2.56 Emparejamiento polo-cero (`control/discrete.py` — CI-12.2, ola 5)

- **`matched_pole_zero(H, T, match_at=…)`** (→ `MatchedPoleZeroResult`): mapea polos y ceros
  finitos por `z = e^{sT}`, añade `n − m` ceros en `z = −1` y fija la ganancia para reproducir
  `H(0)` en `z = 1` (o `|H(jω)|` en `z = e^{jωT}` si se da `match_at`, obligatorio cuando `H`
  tiene un polo en el origen). Polos/ceros **complejos soportados** (pares conjugados → factor
  cuadrático real); una raíz compleja sin pareja → `UNSUPPORTED`.
- Pruebas: `tests/test_f8p1_control_ci12_mpz.py` (13).

### 2.57 Identificación por escalón (`control/identification.py` — CI-12.2, ola 6)

- **`first_order_fit(t, T, A=1, t_s=0, T_f=None)`** (→ `FirstOrderFit`): mínimos cuadrados
  sobre `ln((T_f−T_i)/(T_f−T_k)) = (t−t_s−L)/τ`; devuelve `K = (T_f−T_i)/A`, `τ` y el retardo `L`.
- **`second_order_fit(t, T, A=1, t_s=0, T_f=None)`** (→ `SecondOrderFit`): `K` del valor final,
  `ζ` del sobrepaso del primer pico y `ω_n = π/(t_p√(1−ζ²))`. Respuesta monótona → `UNSUPPORTED`.
- Pruebas: `tests/test_f8p1_control_ci12_identification.py` (14).

### 2.58 PID: curva de reacción, filtro derivativo y anti-windup (`control/pid.py` — CI-12.2, ola 7)

- **`ziegler_nichols_reaction(K, τ, L, kind)`**: sintonía de **curva de reacción** (lazo abierto):
  `P: Kp = τ/(KL)`; `PI: Kp = 0.9τ/(KL), Ti = L/0.3`; `PID: Kp = 1.2τ/(KL), Ti = 2L, Td = 0.5L`.
- **`pid_with_derivative_filter(Kp, Ti, Td, N)`**: PID ideal con filtro derivativo real
  `Td s/(1 + (Td/N)s)` como TF propio exacto (polo en `−N/Td`, ganancia HF `→ Kp(1+N)`).
- **`simulate_pid(errors, Kp, Ki, Kd, dt, u_min, u_max, anti_windup, mode, tracking_time)`**
  (→ `PIDSimulation`): actualización PID exacta con saturación y **anti-windup** —`mode="conditional"`
  (congela el integrador) o `mode="backcalc"` (corrección `(dt/Tt)(u_sat − u_raw)` con `tracking_time`).
- Pruebas: `tests/test_f8p1_control_ci12_pid_reaction.py` (19).

### 2.59 Regresión ARX (`control/identification.py` — CI-12.2, ola 8)

- **`arx_fit(inputs, outputs, na=1, nb=1)`** (→ `ArxFit`): identificación exacta del modelo
  `y[k] = Σ aᵢ y[k−i] + Σ bⱼ u[k−j]` por **mínimos cuadrados** (ecuaciones normales resueltas
  con Gauss-Jordan sobre `Fraction`). Datos no excitantes (normales singulares) → `UNSUPPORTED`.
- **`ArxFit.discrete_tf()`**: `G(z) = B(z)/A(z)` con ``B(z) = b₁z^{n−1} + …`` (`n = max(na, nb)`,
  ceros líderes descartados; corregido en la ola 13); **`ArxFit.first_order_gain_tau(dt)`**: `(K, τ)`
  del 1.er orden discreto equivalente.
- Pruebas: `tests/test_f8p1_control_ci12_arx.py` (10).

### 2.60 Discretización y PID en la vista Control (`ui/control.py` — CI-12.2, olas 11–12)

- La página **`ControlPage`** tiene siete pestañas: «Lugar de las raíces» (la clásica),
  **«Compensación»** (§2.62), **«Estado»** (§2.63), **«Discretización»** (ZOH/Tustin/MPZ del lazo
  `L(s) = K·N(s)/D(s)`, con `T` y `ω` de MPZ, el veredicto de estabilidad `|z| < 1`, el **plano z** con el
  círculo unidad, el **escalón discreto** de lazo cerrado y el **error en régimen
  permanente** discreto con escalón/rampa/parábola), **«PID»** (curva de reacción Z-N o
  **oscilación sostenida** (`K_u`, `P_u`, con el botón «K_u del lazo» que pide el punto crítico al
  motor), filtro derivativo `N` y simulación del integrador con anti-windup condicional/back-cálculo/sin él) e
  **«Identificación»** (§2.61) y **«Polos y ceros (arrastrar)»** (CI-7 ola 39). La UI **no recalcula nada**: muestra el resultado y el
  `ControlStatus` del motor.
- Función pura nueva `pinta_plano_z` (círculo unidad en coordenadas de datos); el escalón
  discreto reutiliza `pinta_escalon`.
- Pruebas: `tests/test_circuits_ci12_disc_pid_ui.py` (39).

### 2.61 Identificación en la vista Control (`ui/control.py` — CI-12.2, ola 14)

- Pestaña **«Identificación»**: una tabla de dos columnas (`t y` para el escalón, `u y` para
  ARX; separador espacio o `;`, decimales con `.`) y el motor identifica el modelo —
  `first_order_fit`/`second_order_fit` (con `A`, `t_s` y `T_f` opcional) o `arx_fit` (con `na`, `nb`,
  `dt`). Muestra los parámetros, `G(z)` y el equivalente continuo de 1.er orden.
- Los campos se muestran/ocultan según el método y los datos inválidos se declaran con el número de
  línea (`_parse_pares`); la UI no recalcula.
- Pruebas: `tests/test_circuits_ci12_disc_pid_ui.py` (39).

### 2.62 Compensación en la vista Control (`ui/control.py` — CI-12.2, ola 15)

- Pestaña **«Compensación»**: el motor diseña el compensador de primer orden — **adelanto**
  (`lead_compensator(φ_m, ω_m|T)`), **atraso** (`lag_compensator(β, T)`) o **adelanto + atraso**
  (compuesto con `tf.series`). Muestra ceros, polos, `α`/`β`, `ω_m`, `|C(jω_m)|`, los pasos y el
  `C(s)` resultante, y dibuja el **Bode del compensador** (`plots.bode_sweep`).
- Los campos se muestran/ocultan según el método; la UI no recalcula.
- Pruebas: `tests/test_circuits_ci12_disc_pid_ui.py` (39).

### 2.63 Estado en la vista Control (`ui/control.py` — CI-12.2, olas 16, 18 y 19)

- Pestaña **«Estado»**: matrices `A` (n×n), `B` (n×1), `C` (1×n) y `Q` (n×n) más los polos
  deseados, y el motor resuelve **colocación de polos por coeficientes** (`place_poles`),
  **Ackermann** (`ackermann_gain`), **observador por dualidad** (`observer_gain`, `L = Kᵀ`),
  **Lyapunov** (`lyapunov`/`lyapunov_stability`, con `P`, menores principales y el veredicto de
  `P` definida positiva) o la **clasificación del origen** (`classify_eigenvalues`: nodo, silla,
  foco, centro, caso degenerado) con las matrices 𝒞 y 𝒪 y sus rangos
  (`controllability_matrix`/`observability_matrix`). El parser de matrices es `_parse_matriz`
  (filas por salto de línea o `;`).
- **Plano de fases**: el método «Clasificación y controlabilidad» pinta las trayectorias de
  `ẋ = A x` que integra el motor con RK4 exacto (`phase_portrait`), y con el campo opcional
  «K (opcional)» superpone la trayectoria del lazo cerrado `A − B·K` (`closed_loop_matrix`).
- **Corrección**: `place_poles` ignoraba la cascada de coeficientes de la base alcanzable, así que
  solo coincidía con Ackermann cuando `A` ya estaba en esa base; con `A = [[0,1],[−2,−3]]` y polos
  `−4, −5` devolvía `K = (36, 6)` en vez de `(18, 6)`. Ahora ambos métodos coinciden.
- Pruebas: `tests/test_circuits_ci12_disc_pid_ui.py` (45),
  `tests/test_f8p1_control_ci12_statedesign.py` (25) y
  `tests/test_f8p1_control_ci12_classification.py` (24).

**Matriz trazable de la fase**: `docs/labs/CIRCUITS_CI12_2_MATRIX.md` inventaría el alcance de
CI-12.2 (ítem del spec → implementación → supuestos → pruebas → **oráculo independiente** → resultado
→ huecos) y recoge las limitaciones medidas.

### 2.64 Linealización, Kalman y acción integral (`control/nonlinear.py`, `control/kalman.py`, `control/state_design.py` — CI-12.2, olas 21–24)
- **Linealización por jacobianos** (`control/nonlinear.py`): el motor es exacto, así que la no
  linealidad **se declara** con polinomios racionales `f(z) = N(z)/D(z)` (`z = (x…, u…)`) y el
  Jacobiano sale de la regla del cociente en el punto de operación. `linearize(equations, x0, u0)`
  → `Linearization` (A, B, `f(x0,u0)`, equilibrio) y `static_linearization(equation, u0)` →
  ganancia `df/du`. Las trascendentales (`sin`, `exp`) las cubre la serie de Taylor de §2.65.
- **Descomposición de Kalman** (`control/kalman.py`): `kalman_decomposition(ss)` →
  `KalmanDecomposition` con los subespacios **co**/**cu**/**uo**/**uu**, la transformación `T` y el
  modelo transformado (`T⁻¹AT`, `T⁻¹B`, `CT`); `Fraction` por dentro, `Decimal` fuera.
- **Acción integral** (`control/state_design.py`): `integral_action(a, b, c, poles)` →
  `IntegralAction` con el estado aumentado `[x; ξ]` (`ξ̇ = r − Cx`) y la ganancia `Kx`, `Ki`.
- En la vista Control: los métodos «Integral (estado aumentado)», «Kalman (subespacios)» y
  «Linealización» de la pestaña **«Estado»** (§2.63). La UI no recalcula.
- Pruebas: `tests/test_f8p1_control_ci12_nonlinear.py` (21),
  `tests/test_f8p1_control_ci12_kalman.py` (12),
  `tests/test_f8p1_control_ci12_statedesign.py` (25) y
  `tests/test_circuits_ci12_disc_pid_ui.py` (45).

### 2.65 Formas canónicas, modos ocultos y series de Taylor (`control/canonical.py`, `control/symbolic.py` — CI-12.2, olas 25–27)

- **Formas canónicas** (`control/canonical.py`): `controllable_canonical_form` (alcanzable,
  `B_c = e_1`), `observable_canonical_form` (`C_o = e_1^T`) y `modal_canonical_form` (bloques
  reales de 1×1 y 2×2), con la transformación que las produce. La forma modal **reutiliza el motor
  de números algebraicos de `mathlab`** (`mathlab/algebra_lineal.py`): el espectro es exacto (racionales,
  cuadráticas en `Q(√r)`, cúbicas por Cardano y cuarticas por Ferrari) y la forma modal o de
  Jordan sale exacta sobre `Q(α)`; si no se puede escribir, se declara.
- **Modos ocultos y detectabilidad** (`control/kalman.py`): `hidden_modes(ss)` → `HiddenModes` con
  los modos ocultos (subespacios «cu» + «uu»), su polinomio característico exacto, el veredicto de
  Routh y si el sistema es detectable (si la autocancelación es inofensiva).
- **Linealización trascendental** (`control/symbolic.py`): el motor simbólico de `mathlab`
  (`mvexpr` con su parser y sus trascendentales **exactas**, `derive_mv` con las derivadas y
  `serie_formal` con las series) linealiza `ẋ = f(x, u)` en **cualquier** punto: `A = ∂f/∂x` y
  `B = ∂f/∂u` salen como expresiones exactas (`cos(1)`, `sen(1)`) o como número racional cuando lo
  hay. `linearize_expresion` y `linearize_taylor` → `SymbolicLinearization`.
- En la vista Control: los métodos «Formas canónicas» y «Modos ocultos» y el tipo
  «Trascendental» de la linealización, en la pestaña **«Estado»**.
- Pruebas: `tests/test_f8p1_control_ci12_canonical.py` (25) y
  `tests/test_circuits_ci12_disc_pid_ui.py` (45).

### 2.66 La Z-N hasta orden 20 (rápida) y el renderizado de la UI comprobado (CI-12.2, ola 38)

- **El camino exacto de la `K_u`, rehecho** (`control/pid.py`): ya no reconstruye la tabla de Routh
  simbólica sobre `Q` (que costaba **266 s en orden 20** ✗) sino que usa la **eliminación de ω** sobre
  la condición de margen `den(j·w) + K·num(j·w) = 0`: sale un polinomio racional `q(x)` en `x = ω²`
  cuyas raíces **racionales** dan la `K_u` exacta (y, si no hay ninguna, la `K_u` algebraica se
 nombra como raíz). Coste nuevo: **1,53 s en orden 20** (175× más rápido), 0,51 s en orden 15,
  0,11 s en orden 12.
- **Verificado hasta orden 20**: los dos caminos (exacto y bisección numérica) coinciden a ~`1e-12`
 relativo.
- **El renderizado de la UI, comprobable** (`tests/test_circuits_ci12_ui_render.py`, 6): los lienzos
  **dibujan de verdad** (no son planos), el dibujo es **determinista** (la misma imagen dos veces) y
  los controles **no se solapan**. Es la evidencia que el dominio no puede dar: un `pinta_*` que se
  ejecutara sin pintar pasaría las pruebas de dominio ✗. Hallazgo menor: el **primer render de un
  widget recién mostrado sale incompleto** (17 colores frente a 110) porque el layout aún no está
 asentado → hace falta un render de calentamiento.
- Pruebas: `tests/test_f8p1_control_ci12_oraculos.py` (40) y
  `tests/test_circuits_ci12_ui_render.py` (6).

### 2.67 La GUM con pasos y el Monte Carlo que la verifica (CI-12.3)

- **Los tipos B que faltaban** (`gum.py`): `type_b_ushape` (la «en U»: `a/√2`),
  `type_b_resolution` (el instrumento redondea: `a = res/2`) y `type_b_accuracy` («± (% lectura +
  % fondo de escala)»), con sus fábricas `InputQuantity.from_ushape`, `.from_resolution` y
  `.from_accuracy`.
- **La calculadora de tolerancias** (`metrology/o6_tolerances.py`): peor caso
  `Σ|c_i|·Δ_i`, RSS `√Σ(c_i·Δ_i)²`, el paso de tolerancia a desviación típica según la
  distribución declarada y el rendimiento `P(especificación)` con la normal y por simulación. La
  convención «±3σ» de la normal se **declara**, no se supone.
- **El Monte Carlo sembrado que verifica el GUM** (`metrology/o7_montecarlo.py`):
  `u_MC` contra la `u_c` analítica, el intervalo de cobertura y el veredicto; avisa si hay
  **entradas no gaussianas** (la salida simulada puede no ser normal). La comprobación por
  asimetría/curtosis de la salida la hace la calculadora de tolerancias
  (`o6_tolerances._avisos_normalidad`).
- **En la vista**: `ui/metrology.py`, un diálogo con los cinco pasos (modelo, balance, resultado,
  Monte Carlo y tolerancias), que se abre desde el panel de ingeniería con «Incertidumbre (GUM)…».
- Reutilización: `mathlab.eventos.Generador`, `mathlab.probabilidad`, `mathlab.estadistica` y el
  muestreo correlacionado certificado de F8-O (aquí no se reescribe estadística).
- Pruebas: `tests/test_circuits_ci12_3_metrologia.py` (24) y
  `tests/test_circuits_ci12_3_metrologia_ui.py` (10).

### 2.68 La característica vo(vi) con rupturas y el caso de la red-L (CI-2)

- **El barrido con rupturas** (`circuits/tramos.py`): para cada valor de la fuente
 resuelve el **estado a tramos** (el motor que ya había), lee la salida y detecta los **puntos
 de ruptura** —donde cambia el estado de un diodo—, localizándolos por **bisección**. Devuelve
 la tabla `intervalo de vi → estado → vo(vi)` que pide el spec (§4.6, punto 7). Verificado: con un
 diodo de `Vγ = 0,7 V` en paralelo con `1 kΩ`, a 2 mA sale `vo = 0,7 V` y la corriente del diodo
 `1,3 mA`; la ruptura cae en `vi = 0,7 mA` (donde su corriente cruza cero). El punto de
 ruptura se localiza **numéricamente** (el spec lo pide simbólico ✗) y se declara.
- **La adaptación con red-L, como caso de examen** (`E-RF-04`): el motor `rf/matching.lc_match` ya
 existía; el caso usa el ejemplo verificado del spec (§11.6d).
- Pruebas: `tests/test_circuits_ci2_barrido.py` (7) y `tests/test_circuits_ci2_examenes.py` (4).

### 2.69 El núcleo de gráficas y el osciloscopio (CI-7, ola 1)

- **El núcleo de gráficas compartido** (`ui/plot.py`): el modelo (`Curva`, `Ejes`, `Cursor`, en `Decimal`), la **geometría pura** (`layout_plot`, sin Qt → comprobable exactamente) y el widget (pinta, **zoom/pan**, escala **lineal/log**, **dos ejes verticales** para el Bode, **tabla de datos** y exportación a **CSV/PNG/SVG**).
- **El osciloscopio** (`ui/scope.py`): la forma de onda con el **cursor de disparo** y las **medidas** — que calcula el dominio (`circuits.simulacion.mide`) y la vista solo muestra. Conectado a la página de simulación.
- **Accesibilidad** (§17.7): el color nunca es la única señal (estilo y nombre por curva).
- Pruebas: `tests/test_circuits_ci7_plot.py` (18).

### 2.70 El diagrama de Bode (CI-7, ola 2)

- **Magnitud y fase con dos ejes** (`ui/bode.py`): la dB a la izquierda y la fase a la derecha, el eje de frecuencia **logarítmico** y la **banda de paso** marcada con cursores y su resumen en texto. Los datos (`BodeData`) los da el dominio certificado — la vista no calcula.
- **Conectado** a la página de simulación: el análisis en alterna ya pedía el instrumento de respuesta en frecuencia; ahora sus datos se ven.
- Pendiente: las **asíntotas superpuestas** del §17.5 ✗ (las tiene que dar el servicio).
- Pruebas: `tests/test_circuits_ci7_bode.py` (6).

### 2.71 La curva de un barrido (CI-7, ola 3)

- **La curva del barrido se ve** (ui/sweep.py): el parámetro barrido contra el observable, con las etiquetas de los ejes y las unidades. Los puntos **fallidos** (None) no se dibujan — un fallo no es un cero.
- **Cableado completo**: la página de simulación pide el instrumento sweep_viewer (con su sonda) y pinta la curva; los datos los da el dominio sin recalcular.
- **Prueba de integración**: la corrida real (servicio) trae la curva y es la del divisor.
- Pruebas: `tests/test_circuits_ci7_sweep.py` (6).

### 2.72 La curva I-V con la recta de carga (CI-7, ola 4)

- **La característica del diodo con la red que lo rodea** (`circuits/tramos.py::caracteristica_i_v`): el barrido sale del motor a tramos (el de CI-2), la **recta de carga** del equivalente de Thévenin de la red exterior y el **punto de operación** de donde se cortan. Verificado a mano: con `V2 = 5 V` + `R2 = 1 kΩ` y un diodo de `Vγ = 0,7 V` sale `(4,3 mA, 0,7 V)` — que es `(5 − 0,7)/1k`.
- **La vista** (`ui/iv.py`): la curva y la recta con estilos distintos (el color nunca es la única señal) y el punto de operación marcado.
- **Los marcadores nombrados** del núcleo (`ui/plot.py`), que el §17.5 pedía.
- **Conectado**: botón «Curva I-V…» en el panel de ingeniería y el método del servicio.
- Pruebas: `tests/test_circuits_ci7_iv.py` (10).

### 2.73 La carta de Smith (CI-7, ola 5)

- **La carta de Smith** (`ui/smith.py`): la rejilla de circunferencias de resistencia constante y arcos de reactancia constante, el punto de carga y el círculo de ROE. La geometría la da el motor de RF (`rf.smith`); la geometría **pura** (`layout_smith`) permite comprobarla exactamente.
- **Conectado**: botón «Carta de Smith…» en el panel de ingeniería.
- Pruebas: `tests/test_circuits_ci7_smith.py` (10).

### 2.74 El multímetro (CI-7, ola 6)

- **Las lecturas de la corrida en tabla** (`ui/meter.py`): magnitud, valor, unidad y estado. La página de simulación ya pedía el voltímetro y la corrida ya traía las medidas — pero se enseñaban como texto suelto.
- **Una lectura fallida se dice fallida**: «—» con su estado y su motivo, nunca un 0.
- Pruebas: `tests/test_circuits_ci7_multimetro.py` (5).

### 2.75 La curva de Nyquist (CI-7, ola 7)

- **La trayectoria de `H(jω)`** (`circuits/nyquist.py` + `ui/nyquist.py`): sale del `BodeData` que la corrida ya traía — **sin motor nuevo** — con el **punto crítico (−1)** y el **punto de arranque (ω → 0)** como marcadores nombrados.
- Conectado a la página de simulación.
- Pruebas: `tests/test_circuits_ci7_nyquist.py` (8).

### 2.76 La trayectoria en la carta de Smith (CI-7, ola 8)

- **La carga moviéndose por una línea sin pérdidas** (`circuits/smith.py`): su `Γ` **rota** sobre el círculo de ROE (el de VSWR). El giro lo hace el motor de RF; el dominio solo da la longitud eléctrica.
- **Verificado**: `|Γ|` no cambia y el ángulo cambia `−2·βl`.
- Conectado al botón de la carta.
- Pruebas: `tests/test_circuits_ci7_trayectoria.py` (8).

### 2.77 La regla de Mason en la vista (CI-7, ola 9)

- **La regla de Mason, enseñada** (`ui/mason.py`): los caminos directos con su ganancia y su cofactor, los lazos y `T = Σ P_k·Δ_k / Δ`. El dominio ya enumeraba los términos (`circuits/diagrama_bloques.mason_terminos`); lo que faltaba era la vista.
- **Con segundo camino**: `verifica_mason` contrasta Mason con Cramer en varios `s` reales (exacto).
- Conectado: botón «Regla de Mason…» en el panel de ingeniería.
- Pruebas: `tests/test_circuits_ci7_mason.py` (6).

### 2.78 El espectro (CI-7, ola 10)

- **El espectro de una onda** (`circuits/simulacion.py::espectro_de_onda` + `ui/spectrum.py`): la magnitud en dB contra la frecuencia, con el eje logarítmico. Reutiliza la **DFT del mathlab** (`mathlab.senales.dft`) en vez de escribir un motor nuevo.
- **Verificado**: el pico de una senoide cae en su frecuencia.
- **Declarado**: las magnitudes son numéricas (el espectro es inherentemente numérico); las frecuencias son exactas. Con muchas muestras se deciman y se dice.
- Conectado a la página de simulación.
- Pruebas: `tests/test_circuits_ci7_espectro.py` (7).

### 2.79 El diagrama de ojo (CI-7, ola 11)

- **El ojo superpuesto** (`circuits/simulacion.py::diagrama_ojo` + `ui/eye.py`): los tramos de un periodo de la señal, todos desde el origen. El periodo del símbolo lo elige el usuario y recalcula al cambiarlo.
- Conectado a la página de simulación.
- Pruebas: `tests/test_circuits_ci7_ojo.py` (7).

### 2.80 Las asíntotas del Bode (CI-7, ola 12)

- **Las asíntotas superpuestas** del Bode (`circuits/asintotas.py` + `ui/bode.py`), encadenando motores que ya existían: el puente circuito → H(s), el zpk, la `FormaBode` y la magnitud asintótica.
- **Verificado**: el filtro RC tiene su esquina en `1/(RC)` y su asintota pasa de 0 a −20 dB/dec.
- Conectado a la página de simulación.
- Pruebas: `tests/test_circuits_ci7_asintotas.py` (5).

### 2.81 Los tres instrumentos que faltaban y el cierre de CI-7 (CI-7, ola 13)

- **El trazador** de curvas: la lectura bajo el cursor, en el núcleo (`PlotWidget.valor_en`), con interpolación lineal.
- **La carta de Smith en Y**, además de la de Z, con el criterio certificado de `rf.smith.y_to_gamma`.
- **El generador de señales**, sobre el generador ya certificado (`lab.stimulus.function_generator`): senoide, pulso, cuadrada y continua.
- **CI-7 queda cerrada**: el §17.5 revisado ítem por ítem en `GATE-CIRCUITS-LAB-CI7-CIERRE.md`. Solo queda fuera los **parámetros S** (motor de CI-10.2).
  *(Nota del 2026-11-13: ese cierre solo cotejó la lista del §17.5. CI-7 se reabrió el 2026-10-31 y sigue abierta; ver §2.81k y `CIRCUITS_CI7_MATRIX.md`.)*
- Pruebas: `tests/test_circuits_ci7_instrumentos.py` (10).

### 2.81b Lo que reabrió CI-7 (CI-7, ola 15, 2026-11-12)

- **Bode**: MF/MG (solo si se marca «es ganancia de lazo»), GBW y la referencia de −20 dB/déc (`20·log10(GBW/f)`), sacados de la traza por `circuits/bode_marcas.py` (interpolación en log f entre muestras).
- **Osciloscopio X-Y** (Lissajous) con dos canales y el desfase `|φ| = asin(y(x=0)/y_max)` (`simulacion.lissajous`); el transitorio de la página trae ahora la entrada como segundo canal.
- **Generador real** con `Rout = 50 Ω` y **multímetro real** (10 MΩ / 0,1 Ω) que **carga** el circuito: `lab/realismo.py` añade la resistencia a una copia y el motor de siempre la resuelve; la página enseña la lectura real, la ideal y la desviación.
- **Analizador de espectro** con ventanas (rectangular, Hann, Blackman-Harris) y `RBW = ENBW·Δf`.
- **Gráficas**: zoom/pan conectados de verdad (rueda, arrastre, teclado; antes `rueda`/`desplazar` no tenían eventos y el encuadre no cambiaba) y diezmado **min-max** (`ui.plot.PiramideMinMax`) a partir de 4096 puntos.
- Pruebas: `tests/test_circuits_ci7_reapertura.py` (67, una `perf`).

### 2.81c Tabla virtual, sondas que cargan y medidas reales (CI-7, olas 16–18, 2026-11-13)

- **Tabla de datos virtual** (`ui.plot.TablaDatos`): una fila por punto, formateada al pedirla; 10⁶ filas en 9 ms. Defecto previo corregido: la lectura del trazador ya no se pinta encima de la gráfica.
- **Sonda del osciloscopio** ×1/×10 que carga con `R ∥ C` (`realismo.con_sonda`, combo «Sonda» en el osciloscopio) y C de entrada opcional del voltímetro.
- **Medidas reales** (`circuits/medidas_reales.py`): importar CSV, desviación por punto y diagnóstico guiado por reglas declaradas. Botón «Importar medidas (CSV)…» en el Bode.
- Pruebas: `tests/test_circuits_ci7_ola16_tabla.py` (13, una `perf`), `..._ola17_sonda.py` (26) y `..._ola18_medidas.py` (43).

### 2.81d Ancho de banda, medidas en todas las vistas y Nichols (CI-7, olas 19–21, 2026-11-13)

- **Ancho de banda** del osciloscopio (`circuits/ancho_banda.filtra_canal`: un polo aplicado a la traza) y del generador (`realismo.con_ancho_banda`: RC + búfer E). Combos en las dos vistas.
- **Medidas reales** también en el osciloscopio y en el barrido (`ui/medidas_import.ImportadorMedidas`). La conversión de unidades es exacta.
- **Nichols** del laboratorio (`circuits/nichols_traza.py`, `ui/nichols.py`) con rejilla M/N y M_r, a partir de la traza del barrido AC.
- Pruebas: `tests/test_circuits_ci7_ola19_ancho_banda.py` (22), `..._ola20_medidas_vistas.py` (12) y `..._ola21_nichols.py` (17).

### 2.81e Histograma de Monte Carlo y diagrama fasorial (CI-7, olas 22–23, 2026-11-13)

- **Histograma** del Monte Carlo (`circuits/histograma_mc.py`, `ui/histograma.py`): clases de Sturges, normal ajustada, P5/P50/P95, LIE/LSE y rendimiento con intervalo de Wilson. El análisis `MONTE_CARLO` está en la página (divisor con R ±5 %, 200 iteraciones, semilla fija).
- **Diagrama fasorial** (`circuits/fasorial.py`, `ui/fasorial.py`) desde el motor AC: fasores V/I por rama, triángulo de potencias, Tellegen y, si hay un solo lazo, la suma de caídas punta con cola. Sin enlazar con el esquema.
- Pruebas: `tests/test_circuits_ci7_ola22_histograma.py` (29) y `..._ola23_fasorial.py` (13).

### 2.81f Dispersión de Monte Carlo (CI-7, ola 24, 2026-11-13)

- **Dispersión** (`circuits/dispersion_mc.py`, `ui/dispersion.py`): un parámetro muestreado (R1 o R2) frente a V(n2) en la misma corrida, con Pearson r e intervalo de Fisher, recta de mínimos cuadrados y R². La pendiente es empírica, no la sensibilidad parcial.
- Pruebas: `tests/test_circuits_ci7_ola24_dispersion.py` (23).

### 2.81g Suma vectorial en cualquier lazo (CI-7, ola 25, 2026-11-13)

- **Lazos fundamentales** en el diagrama fasorial (`fasorial.lazos_fundamentales`): con cualquier topología, cada lazo da sus caídas punta con cola, su cierre y el residuo de KVL. Los transformadores entran por devanados. Selector de lazo en `ui/fasorial.py`.
- Pruebas: `tests/test_circuits_ci7_ola25_lazos.py` (27).

### 2.81h Monte Carlo configurable (CI-7, ola 26, 2026-11-13)

- **Panel de Monte Carlo** (`ui/mc_config.py`, `circuits/mc_config.py`): iteraciones, tolerancia, distribución (uniforme, o normal con t = 3σ) y semilla. Con una configuración no válida la página no corre.
- Pruebas: `tests/test_circuits_ci7_ola26_mc_config.py` (26).

### 2.81i Corrección del factor de potencia (CI-7, ola 27, 2026-11-13)

- **Batería de condensadores** (`fasorial.correccion_fp`, pestaña «Potencias» de `ui/fasorial.py`): la C en paralelo con la fuente que lleva el cos φ al objetivo, comprobada con el motor sobre una copia. Las cargas capacitivas se dicen, no se corrigen.
- Pruebas: `tests/test_circuits_ci7_ola27_correccion_fp.py` (27).

### 2.81j Fasorial enlazado al esquema (CI-7, ola 28, 2026-11-13)

- **Pestaña «Esquema»** del fasorial (`ui/fasorial.py`): elegir una rama en el esquema resalta sus fasores, y viceversa con «Rama». La batería de la corrección se ve como nueva. `SchematicView.seleccionable` deja elegir sin editar.
- Pruebas: `tests/test_circuits_ci7_ola28_esquema_enlazado.py` (6).

### 2.81k Inventario de CI-7 y sus huecos más visibles (CI-7, olas 29–35, 2026-11-13)

- **Inventario** `docs/labs/CIRCUITS_CI7_MATRIX.md`: cada detalle del §8.9.1, cada regla del §8.9.3 y cada instrumento del §8.10 de la fila, contra el código. Tras la ola 35: 38 filas hechas, 4 parciales, 10 huecos, 3 fuera.
- **Defectos previos encontrados y corregidos**: no había forma de exportar desde la interfaz; los rótulos de los ejes no se pintaban; con zoom, lo que salía de la vista se pintaba aplastado contra el borde; la cuadrada fallaba con un ciclo de trabajo distinto de 0,5.
- **Hecho**: cursores A/B con pico y cruce (29); menú de exportación con PDF, pgfplots y portapapeles (30); espectro dB/lineal/V/√Hz con THD, zoom vertical y por rectángulo, recorte exacto y envolvente por columnas (31); generador con triangular, diente de sierra, ruido, AM, FM, CSV y chirp, offset y convención de amplitud (32); prefijos SI (33); multímetro con R, continuidad, diodo y capacidad sin alimentar, y precisión (34); osciloscopio con resolución vertical, ruido y promedio, y 4 canales (35).
- **No hecho**: disparo auto/single; carriles apilados y marcadores de evento; arrastrar polos; enlace traza↔esquema en todas las gráficas (y el fasorial en el editor del proyecto); pendiente en dB/déc; zoom sincronizado v(t)+espectro; flechas de ω en Nyquist. **No verificable aquí**: pantalla real, lector de pantalla, umbrales con medidas reales, CI de GitHub (sin runner).
- **Límites declarados**: pgfplots sin compilar con LaTeX; chirp aproximado por PWL (≤ 1,2·10⁻³·A); el transitorio del laboratorio no fuerza paso en los vértices de una PWL (error en el vértice ≈ 2·10⁻³ V en la triangular de la prueba); capacidad = serie equivalente a 1 kHz.
- Pruebas: `tests/test_circuits_ci7_ola{29..35}_*.py`; gates `GATE-CIRCUITS-LAB-CI7-29.md` a `-35.md`.

### 2.81l Disparo, carriles, anotaciones, polo-cero y enlace con el esquema (CI-7, olas 36–39, 2026-11-13)

- **Ola 36**: disparo `normal` / `auto` / `single` en el osciloscopio. Auto sin cruce captura libre desde el inicio. En una corrida terminada, `single` y `normal` capturan lo mismo (límite declarado).
- **Ola 37**: carriles apilados (tiempo enlazado), carril digital derivado de un canal con histéresis, marcadores de evento y lin/log.
- **Ola 38**: el espectro sigue al zoom de v(t); cursores del Bode con dB/déc y dB/oct; pico de resonancia (Mp, Q), sobreimpulso Mp % y línea de especificación con veredicto (Bode y osciloscopio).
- **Ola 39**: pestaña «Polos y ceros (arrastrar)» en la página de control; flechas de ω en el Nyquist; un clic en una traza marca su red en el esquema de la página de simulación.
- **Inventario** tras la ola 39: 45 hechas, 4 parciales, 3 huecos, 3 fuera, 1 no verificable. **CI-7 queda en cierre parcial** (aceptado con los huecos documentados; no es un cierre completo): parciales en el carril digital independiente, el enlace en el resto de gráficas (y esquema → traza) y las anotaciones en el resto de vistas; sin CI de GitHub; nada visto en pantalla real.
- Pruebas: `tests/test_circuits_ci7_ola3{6..9}_*.py` (315); gates `GATE-CIRCUITS-LAB-CI7-36.md` a `-39.md`.

### 2.81m Anotaciones y líneas de especificación en las demás vistas (CI-7, ola 40, 2026-11-13)

- **Dominio** `circuits/anotaciones_vistas.py`: `pico_dominante` (bin más alto con f > 0), `extremos`, `comprueba_familia` (CUMPLE / NO CUMPLE / SIN VERIFICAR), `margen_modulo` (distancia mínima de −1 a la poligonal, `Ms = 1/d`) y `comprueba_roe` (`|Γ|` máximo, ROE, `ROE ≤ S` ⇔ `|Γ| ≤ (S−1)/(S+1)`).
- **Vistas**: espectro (pico y máscara), barrido (máx/mín y línea), I-V (línea), trazador (línea para la familia), Nyquist (margen de módulo y círculo de `d_min`), Smith (ROE máxima y su círculo).
- **Corregido**: el aviso de especificación no válida del Nyquist y el Smith se sobrescribía.
- **Inventario** tras la ola 40: 46 hechas, 3 parciales, 3 huecos, 3 fuera, 1 no verificable. CI-7 sigue en cierre parcial.
- Pruebas: `tests/test_circuits_ci7_ola40_*.py` (23); gate `GATE-CIRCUITS-LAB-CI7-40.md`.

### 2.81n Entradas lógicas independientes y enlace traza ↔ esquema (CI-7, ola 41, 2026-11-13)

- **Dominio** `circuits/entradas_logicas.py`: `FAMILIAS`, `umbrales`, `nivel_logico` (0/1/X con cruces exactos de `V_IL` y `V_IH`), `bus` y `formatea` (hex/dec/bin, D0 = bit 0), `importa_logico_csv`, `parsea_asignaciones`. `circuits/enlace_esquema.py`: `sondas_de_red`, `indice_de_curva`.
- **Osciloscopio**: campo «Lógicas» (`D0=in, D1=out`), familia, bus e importación CSV; carril propio con el tiempo enlazado. La página crea un segundo osciloscopio `logic` con la ventana y el disparo del analógico.
- **Enlace**: traza → red en todas las gráficas de la página que cuelgan de una sonda; red → trazas con un clic en el esquema de la corrida.
- **Hueco**: el editor de esquemas del proyecto y los diálogos I-V, Smith y trazador no se enlazan.
- Pruebas: `tests/test_circuits_ci7_ola41_*.py` (20); gate `GATE-CIRCUITS-LAB-CI7-41.md`.

### 2.81o Enlace de las trazas con el editor de esquemas del proyecto (CI-7, ola 42, 2026-11-14)

- **Mediador** `ui/enlace_proyecto.py::EnlaceProyecto`: une la página de simulación (`SimulationPanel.red_marcada`) con el editor del proyecto (`SchematicView.elige_red`/`red_elegida` también en modo edición, con la herramienta de selección). Lo crea `AcademicMainWindow`.
- **Regla** `circuits/enlace_esquema.py::motivo_sin_enlace`: mismo proyecto y circuito, hoja de arriba y misma netlist; si no, el editor dice por qué y no marca nada.
- **I-V**: `IvDialog(red=…, marca_red=…)`: la característica y la recta de carga marcan la red del puerto en el editor.
- **No aplica**: Smith y trazador (sin circuito simulado detrás).
- Pruebas: `tests/test_circuits_ci7_ola42_enlace_proyecto.py` (9); gate `GATE-CIRCUITS-LAB-CI7-42.md`.

### 2.81p Círculos M del Nyquist y exportación MAT (CI-7, ola 43, 2026-11-14)

- **Dominio** `circuits/circulos_m.py`: `circulo_m`, `trazos_m` (recortados a `caja`), `m_r`, `parsea_m`. **Vista**: casilla «Círculos M» y valores en dB en `ui/nyquist.py`.
- **MAT** `circuits/mat5.py` (nivel 5, sin compresión, sin dependencias) y `PlotWidget.a_mat` / «Exportar MAT…».
- Pruebas: `tests/test_circuits_ci7_ola43_*.py` (15; la de Octave se salta si no está instalado); gate `GATE-CIRCUITS-LAB-CI7-43.md`.

### 2.81q EKV, subumbral, cronómetro del modo examen e importación de KiCad (olas 44–46, 2026-11-14)

- **EKV** en `mna/mosfet.py` (`Model = EKV`, `_ekv_operating_point`); `sim_op`, `nonlinear` (procedencia), `sensitivity` (falla cerrado) y `spice` (sin tarjeta falsa) lo conocen. Campo «Modelo» en `application/circuits.py::COMPONENT_SPECS` y `make_parameters`.
- **Subumbral**: `dispositivos_ext.calc_mos_subumbral`, clave `mos_subumbral` de `application/ci9_lab.py`.
- **Cronómetro**: `circuits/cronometro.py` y `TransformPage._construye_cronometro` (`ui/schematic.py`).
- **KiCad**: `circuits/importa_kicad.py`, `CircuitsService.importar_kicad`, botón «Importar KiCad…» (`ui/circuits.py`).
- Pruebas: `tests/test_circuits_ci7_ola4{4,5,6}_*.py` (75); gate `GATE-CIRCUITS-LAB-OPCIONALES-44-46.md`.

### 2.81r Acoplo térmico e importación de LTspice (olas 47–48, 2026-11-14)

- **Acoplo térmico**: `circuits/acoplo_termico.py` (`resuelve`, `FugaTermica` = `AC-SIM-007`), llamado desde `simulacion._op` con el parámetro `acoplo_termico`.
- **LTspice**: `circuits/importa_ltspice.py` (`importa_ltspice`, `redes_ltspice`), `CircuitsService.importar_ltspice`, botón «Importar LTspice…» (`ui/circuits.py`).
- Pruebas: `tests/test_circuits_ci7_ola4{7,8}_*.py` (118; 11 `external` con el corpus de LTspice); gate `GATE-CIRCUITS-LAB-OPCIONALES-47-49.md`.

### 2.81s Importación de Falstad/CircuitJS y orden de los pines (ola 49, 2026-11-14)

- **Falstad**: `circuits/importa_falstad.py` (`importa_falstad`), `CircuitsService.importar_falstad`, botón «Importar Falstad…» (`ui/circuits.py`).
- **Orden de los pines**: `Component.__post_init__` (`domain/circuits/circuit.py`) guarda el orden de `COMPONENT_PINS`.
- Pruebas: `tests/test_circuits_ci7_ola49_falstad.py` (43; 2 `external` con el corpus de CircuitJS) y `tests/test_circuits_orden_pines.py` (5); gate `GATE-CIRCUITS-LAB-OPCIONALES-47-49.md`.

### 2.81t Comparación lado a lado, flecha de correspondencia, serie de pasos y GIF (olas 50–51, 2026-11-14)

- **Lado a lado**: `ComparacionLado` y `LienzoSincronizado` en `ui/schematic.py` (botón «M0 | Mx» y casilla «Flechas» de la página Transformar); la correspondencia, en `circuits/correspondencia.py`.
- **Exportar pasos**: `ui/exporta_pasos.py` (SVG por paso, PDF, GIF) y `ui/gif_anim.py` (codificador GIF89a); botón «Exportar pasos…».
- **Corregido**: pasos intermedios completos en `laplace` (`laplace_circuito.circuito_en_s`) y `laplace_simbolico` (`dibujo.a_laplace_simbolico`).
- Pruebas: `tests/test_circuits_ci7_ola50_lado_a_lado.py` (101) y `tests/test_circuits_ci7_ola51_exporta_pasos.py` (37); gate `GATE-CIRCUITS-LAB-OPCIONALES-50-51.md`.

### 2.81u Valores del esquema en notación de ingeniería (ola 52, 2026-11-14)

- `prefijos_si.valor_ingenieria` (dominio) y `etiqueta_valor` (`ui/schematic.py`). Pruebas: `tests/test_circuits_etiqueta_ingenieria.py` (27); gate `GATE-CIRCUITS-LAB-ETIQUETAS-52.md`.

### 2.81v Los huecos que quedaban (ola 53, 2026-11-14)

- **MP4**: `ui/exporta_pasos.py` (`.mp4`, necesita `ffmpeg`). **Etiquetas sin solapar**: `ui/canvas/etiquetas.py` y `SchematicView._pinta_etiquetas`. **Saltos en cruces**: `ui/canvas/cruces.py`, casilla «Saltos en cruces».
- **Portapapeles al salir**: `ui/plot.py` (`_al_salir_portapapeles`). **Cifras y forma exacta**: `application/ci9_lab.presenta` y `ui/ci9_lab.py`.
- **BJT en pequeña señal** (T, `ro`, `rbb′`) y **TR-SS-7** serie/paralelo: `circuits/dibujo.a_pequena_senal`. **β(IC)**: `circuits/calc_dispositivos.calc_bjt_q(beta_ic=…)`. `Quantity.format(figures)`: `domain/circuits/units.py`.
- Pruebas: 12 ficheros `tests/test_circuits_*ola53*.py` y `tests/test_circuits_quantity_format_cifras.py` (167); gate `GATE-CIRCUITS-LAB-HUECOS-53.md`.

### 2.81w Corrector numérico de ejercicios (CI-13, ola 1, 2026-11-14)

- `domain/circuits/exercises/`: `respuesta.lee` (lector de la respuesta), `tolerancias` (§15.4.1.3), `mistakes` (errores típicos), `ejercicio.carga` (B.2, objetivos `numerico` y los doce tipos de `tipos.TIPOS`) y `corrector.corrige` (pasos, arrastre, respaldo, salida §15.4.5). Dominio en `exercises/`; servicio en `application/exercise_service.py` y UI en `ui/circuits.py` («Ejercicios…»), con pruebas propias de servicio y UI.
- Pruebas: `tests/test_circuits_ci13_corrector.py` (159); gate `GATE-CIRCUITS-LAB-CI13-1.md`.

### 2.81x Cuatro tipos de pregunta más (CI-13, ola 2, 2026-11-14)

- `domain/circuits/exercises/tipos.py`: `expresion`, `incertidumbre`, `valores-normalizados` (§15.10) y `region-de-trabajo`. Pruebas: `tests/test_circuits_ci13_tipos.py` (106); gate `GATE-CIRCUITS-LAB-CI13-2.md`.
- El conjunto completo de tipos cerrados es `tipos.TIPOS` (doce además del numérico); las olas siguientes de CI-13 documentan el resto.

### 2.81y Pregunta «circuito» por comportamiento (CI-13, ola 3, 2026-11-14)

- `domain/circuits/exercises/circuito.py` (§15.4.3). Pruebas: `tests/test_circuits_ci13_circuito.py` (47); gate `GATE-CIRCUITS-LAB-CI13-3.md`.

### 2.82 El panel de hipótesis (CI-9, ola 1)

- **El panel de hipótesis** (`ui/hipotesis.py` + `circuits/tramos.py`): el estado supuesto de cada diodo, el veredicto, el **contraejemplo numérico** y el botón «probar el otro estado». Lo que pedía el §4.6 y que no existía.
- Conectado: botón «Hipótesis…» del panel de ingeniería.
- Pruebas: `tests/test_circuits_ci9_hipotesis.py` (8).

### 2.83 El punto de trabajo y la pequeña señal (CI-9, ola 2)

- **El punto Q** (`ui/punto_q.py`): la zona de cada transistor, sus parámetros incrementales (`gm`, `r_pi`) y las tensiones de continua de cada nudo. Conectado: botón «Punto Q…».
- **Verificado contra la electrónica**: `V_BE = 0,7976 V`, `I_C = 2,47 mA`, `g_m ≈ I_C/V_T`.
- Pruebas: `tests/test_circuits_ci9_punto_q.py` (5).

### 2.84 El diodo en circuito (CI-9, ola 3)

- **La curva I-V con su recta de carga y el punto de operación**, y el **punto de trabajo del diodo** (V, I, `g_d`, `r_d`) en el panel del punto Q — más el **JFET**.
- **Verificado contra la mano**: 4,3 mA con 0,7 V, y `r_d = n·V_T/I_D`.
- Pruebas: `tests/test_circuits_ci9_diodo_circuito.py` (4).

### 2.85 La etapa con transistor y su respuesta en frecuencia (CI-9, ola 4)

- **La etapa responde en alterna** (`CircuitsService.etapa`): la ganancia `V_salida / V_entrada` con su **módulo en dB** y su **fase**, y los **parámetros incrementales** de cada dispositivo (`r_pi`, `gm`, `r_o = 1/g_F` del BJT; `gm`, `r_o = 1/g_ds` del MOSFET). En una **tercera tabla** del panel del punto Q (`ui/punto_q.py`), con el botón «**Etapa…**» del panel de ingeniería.
- **Sin motor nuevo**: el motor certificado `ac.small_signal.solve_small_signal_ac` resuelve la etapa alrededor del punto de trabajo (el MNA de alterna con el modelo incremental de cada dispositivo); lo que faltaba era leer su respuesta.
- **Verificado contra la electrónica**: `I_C = 0,664 mA` → `gm = 25,7 mS` (≈ `I_C/V_T`) y `r_pi = 7791 Ω`; la ganancia desde la base sale **27,4 dB** frente al oráculo `gm·R_C` (**28,2 dB**), y la fase de **−165°** delata la **inversión**.
- **Límites declarados**: el §10.2 pide también `Ri`, `Ro` y `Ai` **por dos caminos** y el §10.3 el corte inferior y superior (**Miller**, `f_T`, Bode de la etapa) → quedan para las olas siguientes de CI-9.7.
- Pruebas: `tests/test_circuits_ci9_etapa.py` (7).

### 2.86 La conmutación por control de carga (CI-9, ola 5)

- **El diodo se apaga por control de carga** (`circuits/control_carga.py`): la ecuación `dQ/dt = −Q/τ_F − I_R` con su solución exacta, el **tiempo de almacenamiento** `t_s = τ_F·ln(1 + I_F/I_R)`, el **tiempo de caída** `t_f = ln(2)·R·C_j` (convención del 50 %, declarada) y la **solución paso a paso** (§9.2.2). En el panel `ui/conmutacion.py`, con el botón «Conmutación…».
- **El segundo camino es el motor de transitorios certificado** (`mna/transient.py`): la ecuación de control de carga *es* la de un condensador con una fuente de corriente → el motor la resuelve sin saber nada de diodos. El `t_s` del motor difiere del exacto en **3,1e-15 s** y la desviación máxima de la carga es **2,5e-7**.
- **Verificado contra el libro**: 13,86 ns de almacenamiento y 346,6 ps de caída con `I_F = I_R = 1 mA`, `τ_F = 20 ns`, `R = 50 Ω` y `C_j = 10 pF`.
- Pruebas: `tests/test_circuits_ci9_conmutacion.py` (13).

### 2.87 Los tiempos de conmutación del BJT (CI-9, ola 6)

- **Los cuatro tiempos del §9.4.1** (`circuits/control_carga.py`, ampliado): el **retardo** `t_d = R_B·C_be·ln[V_I/(V_I − V_BE(on))]`, la **subida** `t_r`, el **almacenamiento** `t_s` y la **caída** `t_f` — todos de la **misma** ecuación de carga de base: `dQ_B/dt = i_B − Q_B/τ_B` con `i_C = Q_B/τ_F` y `τ_B = β·τ_F`.
- **Verificado contra el libro**: 15,08 ns, 0,843 ns, 5,978 ns y 0,854 ns con `V_I = 5 V`, `V_BE(on) = 0,7 V`, `R_B = 1 kΩ`, `C_be = 100 pF`, `I_B1 = I_B2 = 1 mA`, `I_CS = 10 mA`, `β = 100` y `τ_F = 100 ps`. La carga sobrante (`Q_x = 9 pC`) es la que hace que el **almacenamiento** domine.
- **El segundo camino es el motor de transitorios**, en **tres corridas continuas** (una por fase). Desviación máxima de los cuatro tiempos: **8,0e-6**. Un escalón a mitad de corrida dejaba `t_s` un 1,2 % corto ✗ y alinearlo en la rejilla lo empeoraba (2,5 % ✗, el motor lo aplica en el paso anterior ✗) → tres corridas continuas.
- **Convenciones declaradas** (las del libro): subida del **10 % al 90 %** y caída del **90 % al 10 %** de la corriente de colector; la subida se cuenta desde el corte y el almacenamiento y la caída desde el apagado (cada fase con su propio instante).
- En el panel `ui/conmutacion_bjt.py` (nuevo), con el botón «**Conmutación BJT…**»: los cuatro tiempos, las constantes de la carga y la carga de base **paso a paso** (14 puntos).
- Pruebas: `tests/test_circuits_ci9_conmutacion_bjt.py` (12).

### 2.88 Materiales optoelectrónicos y LED (CI-9, ola 7)

- **La heterounión** (§9.7) en `circuits/optoelectronica.py` (nuevo): los **saltos de banda** por la **regla de Anderson** — `ΔEc = |χ1 − χ2|` y `ΔEv = |(χ1+Eg1) − (χ2+Eg2)|` — y el **potencial interno** `q·Vbi = Eg1 − (χ1−χ2) − δ1 − δ2`, que en la **homounión** se reduce a la fórmula clásica `Eg − δ1 − δ2` (la prueba lo fija: 0,72 V).
- **La comprobación de rango del spec es una puerta**: `ΔEc + ΔEv = ΔEg` se exige con residuo **exactamente 0**, y el par de materiales que **no reparte el gap** entre las dos bandas se **declara** (`EntradaInvalida`) en vez de devolver un número sin sentido. Los saltos van en **magnitud** porque el signo de Anderson depende del orden de los materiales (la primera versión daba `ΔEv = 0,704` ✗ y lo cazó el humo).
- **El LED**: `λ[µm] = 1,24/Eg[eV]` (Si 1,107 µm, GaAs 0,871 µm, GaN 0,459 µm), las **eficiencias cuánticas** interna (`τ_nr/(τ_r+τ_nr)` = 0,9091) y externa (0,2273), la **potencia óptica** `P = η_ext·(I_F/q)·Eg` (**6,47 mW** con 20 mA) y la **resistencia limitadora** `R = (Vs−V_F)/I_F` (150 Ω).
- **Las constantes son las exactas** (CODATA 2018: `h`, `c` y `q`, las tres exactas por definición del SI) y `hc/q = 1,239841984…` se **deriva**: el `1,24` del libro se comprueba como su forma redondeada (1,3e-4 de desviación, declarada), no se escribe a mano.
- **Sin motor nuevo para el diodo**: la I-V del LED la resuelve el motor certificado del diodo (CI-9 ola 3) con la `R` limitadora que sale de esta cuenta. **Hueco declarado**: el laboratorio no tenía optoelectrónica ni constantes físicas en el dominio (se buscó antes de escribir).
- En dos paneles nuevos (`ui/optoelectronica.py`) con los botones «**Heterounión…**» y «**LED…**» del panel de ingeniería; el servicio aplana las dos vistas (`heterounion` / `led`) y la UI no recalcula.
- Pruebas: `tests/test_circuits_ci9_optoelectronica.py` (17).
- Quedan de §9.7: los **fotodetectores** y la **célula solar**, y los **láseres**.

### 2.89 Fotodetectores y célula solar (CI-9, ola 8)

- **El fotodetector** (§9.7): la **responsividad** `R = η·λ[µm]/1,24 A/W` (0,5485 A/W para el Si a 850 nm) con la **ganancia del APD** (`M = 100` → 54,85 A/W), la corriente de **cortocircuito** `ISC = R·P` (0,548 mA con 1 mW) y la de **abierto** `VOC = VT·ln(1 + IL/IS)` (0,3416 V).
- **El ruido con las constantes exactas**: *shot* `raiz(2·q·I·B)` = **5,66e-10 A** (1 µA, 1 MHz) y **térmico** `raiz(4·k·T·B/R)` = **4,07e-9 A** (1 kΩ, 300 K) — los oráculos del libro —, y el **NEP** `i_n/R` = 1,03e-12 W/√Hz (ruido referido a 1 Hz).
- **La célula solar**: la I-V del diodo, el **MPP** por **bisección exacta** de `dP/dV = 0` (trascendente ✗ → numérico declarado, 200 iteraciones, tolerancia 1e-30, **sin `float`** ✗), el **factor de forma** (0,7866) y el **rendimiento** (13,65 % con 1 cm² y 100 mW/cm²).
- **Dos caminos para el FF** (§4.12): el MPP por bisección y la fórmula de **Green** `(v_oc − ln(v_oc+0,72))/(v_oc+1)` coinciden al **9,5e-5**; además la prueba comprueba que `P(V_mpp)` **supera a sus dos vecinos**.
- **Lo declarado**: la **corriente de oscuridad** es la `IS` que entra (dato del fabricante); la **superficie** y la **irradiancia** van como números (cm², mW/cm²) porque el registro de unidades no tiene esas dimensiones ✗ y no se le añaden ✗; sin `Rs`/`Rsh` ✗ y con `VT` de 300 K.
- En dos paneles nuevos (`ui/optoelectronica.py`) con los botones «**Fotodetector…**» y «**Célula solar…**» del panel de ingeniería.
- Pruebas: `tests/test_circuits_ci9_fotodetectores.py` (13).
- Queda de §9.7: los **láseres**.

### 2.90 Los láseres de semiconductor (CI-9, ola 9)

- **La cavidad de Fabry-Pérot**: los modos `λ[µm] = 2·n·L/m` (1,000 µm) y la **separación modal** `Δλ = λ²/(2·n·L)` (0,476 nm).
- **La condición de umbral** (ganancia = pérdidas): `Γ·g_th = α_i + α_m` con `α_m = ln(1/(R1·R2))/(2L)` → `g_th = 159,94 cm⁻¹` y `N_th = 1,64e18 cm⁻³`.
- **El balance de portadores** da `i_th = q·V·N_th/τ` = **15,76 mA**; el **balance de fotones** da la **eficiencia diferencial** (0,6333) y la **pendiente** `dP/dI = η_d·(hc/λ)/q` (0,785 W/A), con la **L-I** (**66,1 mW** con 100 mA y **cero** bajo el umbral).
- **Declarado**: la solución **transitoria** de los balances ✗ (oscilaciones de relajación) no se integra ✗ — el §9.7 pide el umbral, `i_th`, la eficiencia y la cavidad, que salen del régimen estacionario. Las unidades de `α_i` (cm⁻¹), `a` (cm²) y `N_tr` (cm⁻³) van como números con la unidad en la etiqueta (el registro del núcleo no las tiene ✗).
- En el panel `LaserPanel` con el botón «**Láser…**» del panel de ingeniería.
- **§9.7 queda cerrado**: heterouniones y LED (ola 7), fotodetectores y célula solar (ola 8), láseres (esta ola).
- Pruebas: `tests/test_circuits_ci9_laser.py` (14).

### 2.91 La realimentación negativa (CI-9, ola 10)

- **Las cuatro topologías** (§10.7) se **clasifican** por lo que se muestrea en la salida (tensión / corriente) y lo que se resta en la entrada (serie / paralelo): serie-paralelo, paralelo-paralelo, serie-serie y paralelo-serie, con la justificación del recorrido del lazo (la tensión se toma **en paralelo** con la carga y la corriente **en serie** con ella — de ahí el nombre).
- **Las ecuaciones, exactas**: `T = Aβ`, `Af = A/(1+T)`, la ideal `1/β` y el **error**. El ejemplo del temario (`A = 10⁵`, `β = 0,01`) da `T = 1000`, `Af = 99,9001` (ideal 100) y **0,0999 %** de error (el spec dice 0,1 %).
- **Desensibilización** `1/(1+T)` = 9,990e-4, el mismo factor que reduce la **distorsión** y el **ruido interno**; **impedancias** `×(1+T)` / `÷(1+T)` por topología (las cuatro parejas del oráculo) y **ancho de banda** `BW·(1+T)` (10 kHz → 10,01 MHz, con `A` de un polo, declarado).
- **Guardas**: `Aβ > 0` → `EntradaInvalida` si no; `A = 0`, `β = 0`, topología desconocida e impedancias ≤ 0 también; lo opcional que no se da queda a `None`.
- **Declarado de §10.7** ✗: el amplificador básico `A′` **con la carga de β** contrastado contra el **MNA completo**, el **flujograma de Mason** y la **fórmula de Blackman** (necesitan la red resuelta). **§10.8** se conecta al motor `control/` certificado (Routh, LGR, márgenes) en la ola siguiente.
- En el panel `RealimentacionPanel` (`ui/realimentacion.py`) con el botón «**Realimentación…**» del panel de ingeniería.
- Pruebas: `tests/test_circuits_ci9_realimentacion.py` (15).

### 2.92 Filtros activos paso alto y paso banda (CI-9, ola 16)

- **Transformaciones** (§10.11) sobre el prototipo paso bajo de Butterworth, Chebyshev I y Bessel normalizado a `Ωp = 1`: paso alto `s → ωp/s` (cada polo `p` pasa a `ωp/p`, `n` ceros en el origen) y paso banda `s → (s² + ω0²)/(B·s)` con `ω0 = √(ωp1·ωp2)` y `B = ωp2 − ωp1` (un biquad por polo real del prototipo, dos por par conjugado). El orden mínimo usa la selectividad del prototipo: `fp/fs` en paso alto y el menor de `|f² − f0²|/(B·f)` en los dos bordes de rechazo en paso banda.
- **Topologías**: Sallen-Key paso alto con C iguales (`Q ≤ 10`), MFB paso alto con C iguales (`10 < Q ≤ 50`), CR con seguidor para el polo real y MFB paso banda (Delyiannis-Friend) con C iguales y ganancia `−min(1, Q²)` en su centro; lo que las etapas no dan en el centro lo pone una **ganancia de ajuste** declarada.
- **Comprobación por MNA del circuito realizado**: `circuito_etapa`/`circuito_filtro` escriben el netlist (R, C y op-amp ideal `O`) y `contrasta_mna` lo resuelve con `ac.response.frequency_response`, etapa a etapa y en cascada, comparando el número complejo con la `H(s)` de diseño. Vale también para las topologías de paso bajo de la ola 13; el RC del orden impar lleva ahora un **seguidor** declarado (sin él, la etapa siguiente lo carga y la cascada deja de ser el producto, y el MNA lo detecta).
- **Oráculo externo en las pruebas**: `scipy.signal` (`buttord`, `cheb1ord`, `lp2hp_zpk`, `lp2bp_zpk`, `freqs_zpk`) para el orden, los polos y `|H(jω)|` en los casos parametrizados.
- **Declarado**: rechazo de banda, paso todo, Chebyshev II, elíptico, biquad de estado, OTA/GIC/SC, series E, sensibilidad y GBW dentro del circuito ✗. En paso alto y paso banda el escalón no se mide (sus métricas son de paso bajo).
- En el mismo panel `FiltroPanel` con el botón «**Filtros…**», que ahora pregunta la respuesta.
- Pruebas: `tests/test_circuits_ci9_filtros_pa_pb.py` (34); gate `GATE-CIRCUITS-LAB-CI9-16.md`.

### 2.93 Los límites de los filtros, resueltos (CI-9, olas 17–20)

- **Módulos**: `filtros_aprox.py` (prototipos normalizados a `Ωp = 1` como ceros, polos y ganancia; funciones elípticas de Jacobi por Landen descendente, en Decimal), `filtros_topologias.py` (diseño, `H(s)` desde los componentes y netlist de cada topología) y `filtros.py` (transformaciones, secciones, comprobaciones y valores reales).
- **Aproximaciones**: Butterworth, Chebyshev I, **Chebyshev II** (As exacto en fs) y **elíptico** (Orfanidis: Ap exacto en fp, As exacto en un Ωs efectivo ≤ el pedido), además de Bessel.
- **Respuestas**: paso bajo, paso alto, paso banda, **rechazo de banda** (`s → B·s/(s² + ω0²)`) y **paso todo** (`D(−s)/D(s)`, `n` obligatorio).
- **Topologías nuevas**: **KHN** con sumador (cualquier numerador de grado ≤ 2 con signos compatibles: notch, paso todo, y las secciones de `Q` alto), **Tow-Thomas** (paso bajo y banda) y paso todo de primer orden. `alta_q` elige la topología para `10 < Q ≤ 50`; por encima de 50, biquad de estado; tope `Q ≤ 500`.
- **Comprobaciones**: fase y retardo **analíticos** (contrastados con la derivada numérica), **muestreo** de las bandas (40 puntos por banda; evidencia en los puntos), raíces de numerador y denominador, MNA de cada etapa y de la cascada.
- **Valores reales**: **series E** (E6, E12, E24 de la tabla; E48 y E96 por fórmula) con la especificación recomprobada también por MNA; **sensibilidades** `S^ω0` y `S^Q` por diferencia central y homogeneidad comprobada; peor caso lineal con `tol_r`/`tol_c`; **GBW finita** con un macromodelo de un polo en el netlist.
- **Fuera**: OTA/gm-C, GIC, condensadores conmutados y LC en escalera.
- La UI pide la aproximación, la respuesta, `alta_q`, las series y las tolerancias, y enseña una pestaña «Sensibilidad».
- Pruebas: `tests/test_circuits_ci9_filtros_ceros.py` (57) y `tests/test_circuits_ci9_filtros_reales.py` (20); gates `GATE-CIRCUITS-LAB-CI9-17.md` a `-20.md`.

---

### 2.94 Los límites restantes de los filtros (CI-9, olas 21–26)

- **Tecnologías** (`tecnologia`): `rc` (por defecto), `ota` (gm-C con fuentes `G` ideales y un seguidor), `gic` (GIC de Antoniou como bobina a tierra o FDNR de Bruton; el notch con `ωz ≠ ω0` y el paso todo van por KHN y se dice) y `sc` (condensadores conmutados, con `fclk`).
- **MNA en s** (`filtros_mna_s.py`): `det(G + sC)` da las frecuencias naturales de cada etapa; con op-amp ideal son los polos de diseño y con el macromodelo (A0, GBW y un segundo polo `f2` opcional) deciden la **estabilidad**.
- **Condensadores conmutados** (`filtros_sc.py`): la red con interruptores se resuelve por conservación de la carga en φ1 y φ2; `sc_modo="bilineal"` (por defecto) diseña cada sección exactamente en `z` sobre los bordes predistorsionados; `sc_modo="equivalente"` usa `R = 1/(fclk·C)` y deja ver el error del reloj. Filas de aliasing en `fclk − fs`. Ola 28: `q_inj` añade la inyección de carga por interruptor (`±q/2` por placa) y `gbw` limita el asentamiento de cada fase (`α = 1 − exp(−π·GBW/fclk)`), sin cambiar la ganancia de continua.
- **Escalera LC** (`lc=True`, `r0`): síntesis de Darlington doblemente terminada, con tanques para los ceros finitos (orden impar); el orden par con ceros y el paso todo no se ofrecen.
- **Op-amp real** (`sr`, `vsat`, `vin_pico`, `vos`, `ib`, `en`, `in_noise`, `cmrr`, `ro`, `temperatura`): excursión de cada salida de op-amp y slew rate necesario (exactos en la salida de cada etapa cuando la guarda los certifica; muestreados en el resto y en los nudos internos), offset en continua y ruido (`en`, `in` y `4kTR`).
- **Bandas demostradas** por Sturm (`filtros_prueba.py`) en todo el intervalo, con 1e-20 dB de margen; **bordes del rechazo optimizados** (`optimiza_bordes`); **paso todo por retardo** (`retardo`); **Monte Carlo** (`monte_carlo`, `semilla`, `distribucion`) y **serie E** (`serie_optima` por sección, `serie_global` sobre el filtro entero).
- El diálogo «Filtros…» pregunta la tecnología y los campos nuevos; el servicio los acepta con unidades (`0.5 V/us`, `10 nV/√Hz`).
- Pruebas: `test_circuits_ci9_filtros_ota_gic.py`, `_sc.py`, `_lc.py`, `_opamp.py`, `_prueba_mc.py` y `_ngspice.py` (`external`); gates `GATE-CIRCUITS-LAB-CI9-21.md`, `GATE-CIRCUITS-LAB-CI9-27.md` y `GATE-CIRCUITS-LAB-CI9-28.md`.

### 2.95 La ola 27: OTA no ideal, FDNR polarizado, op-amp con CMRR/ro/in y extremos exactos

- **OTA no ideal** (`ota_ro`, `ota_gbw`): `ro` añade `1/ro` en el nudo de salida y `gbw` una capacidad `Cp = gm/(2π·GBW)` en ese mismo nudo. Juntos dan ganancia en continua `gm·ro` y un polo dominante; no se modela un polo parásito separado ni el slew del OTA. La fila «con OTA no ideal (ro, GBW) se sigue cumpliendo la especificación» se evalúa y se declara.
- **FDNR con polarización** (`bias=True` solo en el netlist real): `Rg = 1000/(2π·f0·C)` en paralelo con `Ca`. Da camino de continua al nudo que antes quedaba flotante, define el offset del FDNR y quita el polo en el origen que hacía fallar la estabilidad. No entra en la `H(s)` ideal de diseño; se declara como corrección.
- **Op-amp**: `in_noise` (A/√Hz) añade dos fuentes de corriente independientes en `+` y `−`; `cmrr` (cociente o texto `dB`, convertido con `10^(dB/20)`) suma `Acm(V+ + V−)/2` con `Acm = A0/CMRR`; `ro` es una resistencia en serie con la salida interna y la realimentación se toma después de ella. Sin PSRR.
- **Excursión y slew exactos**: para la salida de cada etapa se escribe `|H(jω)|² = A(ω²)/B(ω²)` y se buscan los extremos de `A/B` (excursión) y `ω²·A/B` (slew) en las raíces reales de la derivada. La derivada se calcula en `y = x/x_ref`, se recorta cada coeficiente con una cota de cancelación local (`100·ε·Σ|términos|`) y cada raíz se contrasta con la derivada original. La aritmética sube a `prec + 32` dígitos. Una guarda densa de 2048 puntos rechaza el resultado si encuentra un máximo mayor: entonces se conserva el muestreo y la fila lo dice (falla cerrado). Los nudos internos siguen muestreados.
- **Serie E global** (`serie_global`): descenso coordenado sobre la cascada completa, desde el redondeo más próximo y desde el óptimo por sección; solo acepta mejoras lexicográficas del coste (violación de Ap/As en los bordes). No es exhaustivo ni promete el óptimo global; la fila de verificación lo acota al caso calculado.
- **Ruido**: sigue siendo integración por trapecios en una rejilla logarítmica; añadir `in` no cambia el método. **SC** no se tocó en esta ola.
- Pruebas nuevas: `test_offset_definido_en_el_fdnr_con_polarizacion`, `test_polarizacion_del_fdnr_quita_el_polo_en_el_origen`, `test_cmrr_finito_desvia_la_ganancia`, `test_ro_de_salida_desvia_la_ganancia`, `test_corriente_de_ruido_anade_ruido`, `test_ota_no_ideal_cambia_la_respuesta_y_es_estable`, `test_excursion_exacta_en_la_salida_de_la_etapa` y `test_serie_global_no_empeora_el_coste_del_filtro_entero`; gate `GATE-CIRCUITS-LAB-CI9-27.md`.

### 2.96 La ola 28: inyección de carga y GBW en condensadores conmutados

- **Inyección de carga** (`q_inj`, culombios por interruptor): cada interruptor **abierto** en la fase deja `+q/2` en la placa `a` y `−q/2` en la `b`, y ese par entra en la columna afín de la conservación de carga del grupo que lo recibe. Tierra, entrada y salida de op-amp (nudos impuestos) lo absorben. El signo es una convención declarada: todos los interruptores inyectan con la misma polaridad. No depende de tensiones, reloj ni proceso, y no hay reparto por impedancia ni cancelación con interruptores complementarios.
- **Consecuencia exacta**: la inyección no toca `H(z)` ni los polos (es afín); solo desplaza la continua. `offset_sc` resuelve `(I − A)·v = d` y devuelve `(valor, motivo)`; si `I − A` es singular (integrador puro, polo en `z = 1`) devuelve `(None, motivo)` en vez de un número. En el integrador con pérdidas el punto fijo es `q/C1`, independiente de `Csd`, `Cs1`, `fclk` y `GBW`.
- **GBW finita en SC** (`gbw`): un polo por fase, `α = 1 − exp(−π·GBW/fclk)` con `τ = 1/(2π·GBW)` y fase de `T/2`. Sobre el mapa del periodo ya reducido: `A ← (1−α)I + αA`, `B ← αB`, `O ← αO`, y la fila de salida se recalcula del mapa atenuado. `α` es el mismo en φ1 y φ2, `β = 1` y no hay slew ni límite de corriente. Con `GBW ≫ fclk` sale `α = 1` y el modelo es el ideal; con `GBW ≲ fclk` el polo pasa a `1 − α·Csd/(C1+Csd)`, el asentamiento incumple Ap/As y la bilineal, y el programa lo declara. La ganancia de continua no cambia en los casos probados (integrador y 6 diseños de paso bajo); se comprueba por filtro con una fila de verificación, no es un teorema general.
- **Estado mínimo**: `_reducido` elimina los nudos que cada fase fuerza (columna nula, o fila nula sin entrada) antes de aplicar el retardo. Es exacto con aritmética exacta y evita que el retardo invente memoria en nudos a tierra; no se probó su robustez frente a columnas «casi cero».
- **Servicio y diálogo**: `q_inj` se acepta con unidad (`1 pC` → `1e-12`) solo en `tecnologia="sc"`; en SC `gbw` ya no se anula y se pasa como `gbw_sc`, con la fila «GBW» = «asentamiento por fase». Filas nuevas: inyección por interruptor, desviación de continua por inyección, GBW del op-amp y asentamiento por fase, más dos verificaciones (la inyección no cambia `H(z)`; la GBW no cambia la ganancia de continua).
- **Lo que no demuestra**: no hay resistencia de interruptor, capacidad parásita, solapamiento, ruido `kT/C` ni ruido del op-amp dentro del SC; la GBW no es una transitoria completa ni un `pz` del lazo. Se ejecutaron 6 mutaciones sobre `filtros_sc.py` (inyección, `α`, atenuación, poda, offset singular y orden de fases): **6/6 detectadas**; no es un conjunto exhaustivo.
- Pruebas nuevas: `test_inyeccion_de_carga_desplaza_la_continua_en_q_entre_c1`, `test_inyeccion_de_carga_no_cambia_h_ni_los_polos`, `test_inyeccion_nula_es_el_modelo_ideal`, `test_inyeccion_en_un_integrador_puro_no_tiene_punto_fijo`, `test_gbw_finita_mueve_el_polo_a_uno_menos_alfa_por_la_perdida` (×3), `test_gbw_infinita_reproduce_el_modelo_ideal`, `test_gbw_finita_no_cambia_la_ganancia_de_continua`, `test_gbw_finita_separa_la_respuesta_del_ideal`, `test_gbw_sin_fclk_se_rechaza`, `test_sc_aplica_la_gbw_y_la_inyeccion_en_el_servicio`, `test_sc_con_gbw_baja_lo_dice_con_la_especificacion`, `test_sc_inyeccion_solo_en_condensadores_conmutados` y `test_el_servicio_acepta_q_inj_con_unidad_y_gbw_en_sc`; gate `GATE-CIRCUITS-LAB-CI9-28.md`.

### 2.97 La ola 29: excursión y slew del OTA

- **Límites de salida del OTA** (`ota_sr`, `ota_vsat`): la excursión y el slew de la salida de cada etapa se calculan con la maquinaria exacta de la ola 27 (`_extremo_etapa`, raíces reales de la derivada de `A(ω²)/B(ω²)` y de `ω²·A/B`, aritmética a `prec + 32` y guarda densa de 2048 puntos). La verificación compara con `max(muestreo del netlist gm-C, exacto de diseño)` y las filas se etiquetan «OTA · …».
- **Seguidor del OTA**: el netlist gm-C registra un seguidor por etapa (`_ota_1`/`_ota_biquad`), así que `registro["opamps"]` contiene el nudo `out` y el muestreo de excursión/slew usa esa salida. Con `ota_ro`/`ota_gbw` se conservan **las dos** lecturas: la exacta de la `H(s)` de diseño y la muestreada del netlist real en 60 puntos logarítmicos.
- **Validación**: `ota_sr`/`ota_vsat` solo se admiten con `tecnologia="ota"`; con OTA se rechazan `sr`/`vsat` (ambigüedad op-amp/OTA) y `vos`/`ib`/`en`/`in_noise` (el modelo gm-C no los incluye; antes podían devolver un cero no modelado). El servicio acepta `ota_sr` con `V/us` y `ota_vsat` con `V`; el diálogo los expone en la sección OTA.
- **Lo que no demuestra**: el exacto es de la `H(s)` de diseño, no del netlist con `ota_ro`/`ota_gbw`; el muestreo real no certifica entre puntos. El slew es una cota de régimen senoidal (`máx 2πf·|Vout|`), no una transitoria ni distorsión por slew; `Vsat` es simétrica y constante; hay un solo valor para todos los OTAs. Sin offset, ruido, CMRR ni PSRR del OTA: offset y ruido se rechazan; `cmrr`/`ro` no se usan en gm-C (para la salida está `ota_ro`). Se ejecutaron 4 mutaciones sobre el código nuevo: 3 detectadas; la cuarta quitaba un respaldo `or ["out"]` que resultó código muerto (el OTA ya registra un seguidor) y se retiró. No es un conjunto exhaustivo.
- Pruebas nuevas: `test_ota_slew_rate_insuficiente_y_suficiente_se_declara`, `test_ota_vsat_insuficiente_y_suficiente_se_declara`, `test_ota_muestrea_la_salida_y_el_slew_no_es_cero`, `test_ota_sr_vsat_y_offset_solo_se_admiten_donde_se_modelan` y `test_el_servicio_lleva_slew_y_vsat_del_ota`; gate `GATE-CIRCUITS-LAB-CI9-29.md`.

### 2.98 La ola 30: excursión y slew exactos sobre el netlist real del OTA

- **Función de red del MNA** (`MnaS.funcion_de_red`): el determinante de `G + s·C` y el numerador de Cramer se evalúan en `reactivos + 1` puntos de una circunferencia y sus coeficientes salen de la DFT inversa; se normaliza por el mayor coeficiente del denominador y se lanza `SistemaSingular` si el determinante se anula en algún punto. Coincide con `MnaS.resuelve` con error relativo ~`1e-49` en 10–1000 Hz y `4,6e-44` en 40 kHz (n=2, `ro=1e5`, `gbw=1e7`); no es exactitud simbólica ni un oráculo físico: son dos algoritmos sobre la misma matriz.
- **Puerta de la reconstrucción** (`_tf_coincide_con_mna`): la función se contrasta con el MNA directo en los 60 puntos de la rejilla **y en sus puntos medios**, con tolerancia `1e-25`. Si no coincide, se prueba otro radio y, si ninguno sirve, se declara y se muestrea. La puerta se prueba directamente (acepta la buena y rechaza una con el numerador duplicado) y también en su punto de llamada: duplicando el numerador en los cinco radios que prueba `_tf_real_de_mna`, la etapa se declara sin función de red.
- **Extremos exactos de la cascada real** (`_extremos_cascada_real`): para la salida de cada etapa se maximiza `∏ A_j/B_j` (excursión) y `x·∏ A_j/B_j` (slew) con `x = ω²`. La derivada logarítmica se evalúa **por etapas** (no se expande el producto: con `gbw` el grado sube y los coeficientes expandidos se cancelan), las raíces se aíslan por cambio de signo en una rejilla logarítmica de 2048 puntos y bisección, y una guarda densa de 4096 puntos anula el resultado si ve un máximo mayor (falla cerrado). Un cero o un polo de una etapa dentro de la banda lanzan `EntradaInvalida` y el análisis real se declara sin certificar; la rama se ejerce con una `H(s)` sintética cuyo cero cae en un punto de la rejilla, no con un filtro físico.
- **Muestreo corregido**: el producto `delante` del muestreo usa las TFs **reales** de las etapas anteriores. Antes usaba las de diseño y la muestra de la etapa 2 de un Butterworth de orden 4 daba 0,9791417146 V (el producto de diseño) frente a 0,9321636993 V de su exacto real; ahora coincide con el real (≤ `1e-20` relativo). Es la regresión de un defecto encontrado al añadir el camino real.
- **Composición**: `sr_necesario = max(muestreo, exacto de diseño, exacto real)`; `sr_real` solo se acepta si **todas** las etapas certifican su slew (si una no, `sr_real = None` y `real_motivo` lo dice). En los modelos probados (`ro` de `1e3` a `1e6`, `gbw` de `1e6` a `1e7`) el exacto real es **menor** que el de diseño, así que el máximo lo fija el diseño; la regla de composición se prueba inyectando valores en `_extremos_cascada_real`, no con un OTA físico que pegue más que el diseño.
- **Filas y verificación**: «(out, exacta real)» junto a «(out, exacta)» y a la muestreada; el detalle del slew lleva `diseño = …` y `real = …`; el máximo de Vsat incluye `excursion_real`. El camino real solo se activa con `ota_model` (es decir, con `ota_ro` u `ota_gbw`), y el análisis de salida se sigue pidiendo con `ota_sr`/`ota_vsat`; sin modelo no cambia nada.
- **Lo que la ola 30 no demuestra**: la guarda de 4096 puntos no es una demostración por Sturm del máximo real (a diferencia de las bandas de la ola 25); la función de red depende del redondeo de 50 cifras y su contraste es muestral (60 puntos y sus medios); la rama de cero/polo en banda se ejerce con una `H(s)` sintética, no con un filtro físico; en esta ola el camino real cubría solo el OTA. La ola 31 extiende el código a `OpAmpReal`, pero su gate sigue **PARCIAL** (ver §2.99). El slew sigue siendo una cota de régimen senoidal y `Vsat` simétrica y constante. Se ejecutaron 5 mutaciones sobre el código nuevo y las 5 se detectan (quitar `sr_real` del máximo, usar el diseño en `delante`, romper la guarda, `if True:` en la puerta y quitar la exigencia `A_j/B_j > 0`).
- Pruebas nuevas (9, `_reales.py` pasa de 26 a 35): `test_funcion_de_red_coincide_con_el_mna_directo`, `test_el_netlist_real_da_excursion_y_slew_distintos_del_diseno`, `test_el_muestreo_de_la_segunda_etapa_usa_las_tfs_reales`, `test_la_guarda_densa_rechaza_un_maximo_que_la_derivada_no_vio`, `test_la_puerta_rechaza_una_reconstruccion_que_no_es_la_del_mna`, `test_un_cero_del_netlist_real_en_la_banda_no_se_certifica`, `test_sin_ota_ro_ni_gbw_no_se_activa_el_netlist_real`, `test_sr_real_solo_se_acepta_si_todas_las_etapas_lo_certifican` y `test_el_servicio_lleva_ro_y_gbw_del_ota`; gate `GATE-CIRCUITS-LAB-CI9-30.md`.

### 2.99 La ola 31: extensión parcial al macromodelo del op-amp real

- `analiza_opamps(..., opamp=...)` crea un segundo juego de netlists con el `OpAmpReal` (`gbw`/`ro`/`cmrr`) para reconstruir la TF, calcular excursión/slew exactos y muestrear las salidas. Offset y ruido siguen usando el netlist con op-amps ideales; este reparto no demuestra que el error de mezclarlos sea despreciable para todo caso.
- El servicio pasa el macromodelo y conserva la muestra de `out` como contraste junto a la lectura exacta real y la de diseño. Para activar este análisis se necesitan `gbw`/`ro`/`cmrr` y al menos una opción de análisis (`sr`, `vsat`, `vos`, `ib`, `en` o `in_noise`); sin macromodelo no se activa la lectura exacta real.
- **Caso manual** (Sallen-Key, orden 2, `A0=1e5`, `GBW=100 kHz`, `ro=10 kΩ`, `CMRR=100`): excursión de diseño 0,9999979542 V; excursión real exacta 1,0101365993 V a 117,4455 Hz; máximo de la muestra 1,0101088669 V a 80 Hz. `sr_exacto=4398,2297 V/s`, `sr_real=61555,6152 V/s` y el necesario adopta el mayor. Son cifras de este caso, no una afirmación sobre todas las topologías.
- Pruebas nuevas en `test_circuits_ci9_filtros_opamp.py` (3): el exacto se separa del diseño y concuerda con la muestra dentro de la resolución de rejilla; sin modelo no se activa; el servicio pasa los tres parámetros y publica ambas filas. Las 3 dirigidas pasan; el fichero completo dio 19 passed antes de los retoques finales de documentación.
- **Mutaciones observadas**: eliminar el macromodelo del netlist real y omitir la fila muestreada de `out` hicieron fallar sus pruebas correspondientes (2/2 en esos puntos; no conjunto exhaustivo).
- **Estado de la ola 31 el 2026-10-25: PARCIAL** (cerrada el 2026-10-26, §2.100). Faltaba ejecutar el conjunto amplio de filtros sobre el árbol final, CI y una verificación independiente del método. Se heredan los límites de la ola 30: la función racional procede del mismo MNA; el contraste y la guarda son muestrales, no una prueba simbólica universal del máximo. El gate de ola 31 no certifica otras topologías/macromodelos ni CI-9.9; C-08 sigue **PARCIAL**. Véase `GATE-CIRCUITS-LAB-CI9-31.md`.

### 2.100 Cierre de la ola 31: la cascada con `ro` se lee del netlist completo

- **Defecto**: con `ro` finita la etapa siguiente carga a la anterior y el producto de etapas aisladas no es la cascada. En un Butterworth n = 4 (A0 = 1e5, GBW = 100 kHz, `ro` = 10 kΩ, CMRR = 100) el pico de la etapa 2 salía 1,04747 V frente a 1,05683 V del netlist completo (ngspice); el contraste de la especificación con op-amp real salía falso (7,5 %) y la especificación, verdadera con datos del producto.
- **Arreglo**: `circuito_cascada`, `MnaS.funciones_de_red` (todas las salidas de una eliminación por punto), lectura exacta y muestreo sobre la cascada cuando hay carga; la especificación y la estabilidad también. Sin el netlist de cascada, falla cerrado.
- **Oráculos**: sympy (nodales escritas a mano, Cramer exacto, 37 casos: 7 topologías × 4 macromodelos y cascadas cargadas) y ngspice (KHN, Tow-Thomas, cascadas largas). Gate `GATE-CIRCUITS-LAB-CI9-31.md` §5.

### 2.101 La ola 32: osciladores de RF y cristal

- `osciladores_rf.verifica_rf`: frecuencias naturales del modelo de pequeña señal (par sobre jω en la condición crítica, `Im p = ω0` a 1e-20), sentido del arranque por el signo de `Re p` y transitorio F8-L; cristal BVD con `fs`, `fp`, `fL` y `Q` por polos; Pierce con su `gm` crítica. Convención fijada: C2 (o L2) en la base.
- Oráculos: sympy (polinomio característico), ngspice (pequeña señal, Hartley con `K`, BJT real) y mutaciones. Sin transitorio del dominio con M ≠ 0 (F8-L no tiene acoplamiento: se declara). Gate `-32`.

### 2.102 La ola 33: CI-9.1, semiconductores y unión PN

- `fisica_semiconductores`: portadores y nivel de Fermi (Si, Ge, GaAs; práctica o √(NcNv); Varshni; degeneración), cristal (Miller, densidades), unión abrupta/gradual/unilateral con la recta de SPICE en FC·Vbi, corriente inversa con generación SRH y diagrama de bandas con SVG.
- Defectos corregidos: movilidad de minoritarios en `calc_resistencia_barra` y segundo camino tautológico de `calc_semiconductor`. Oráculos: ejemplos del spec, mpmath, conteo por disco y ngspice (`D` con CJO/VJ/M/FC). Gate `-33`.

### 2.103 La ola 34: CI-9.6, op-amp ideal y real

- `opamp_lab.resuelve_opamp` (CI-AN-OA, nueve montajes, realimentación negativa comprobada por polos, saturación) y `analiza_opamp_real` (CI-AN-OPREAL: tabla de op-amps típicos, balance de errores, fH, SR, fFP, Ri(f), Ro(f)). Oráculos: sympy con A simbólica y ngspice. Gate `-34`.

### 2.104 La ola 35: CI-9.10, ruido y conversión

- `ruido_circuito.analiza_ruido` (tabla de contribuciones, la laguna L9), `ruido_entrada_opamp`, `snr_sistema`, `conversion_ad` (SAR, flash, pipeline, doble rampa, Σ-Δ, reconstrucción) y `ldo.compensacion_ldo` (ventana de ESR). Oráculos: cerradas, ngspice `.noise`, numpy y scipy. La fórmula del SQNR del Σ-Δ es aproximada (−2 a +6,3 dB): se informa, no se exige. Gate `-35`.

### 2.105 La ola 36: CI-9.11, catálogo, generador y UI

- 23 ejemplos del spec reproducidos con el solver de cada ficha; tres defectos hallados así (`calc_orden_filtro`, `calc_sallen_key` con R4 = 0, `calc_schmitt`). `amplificacion` (CI-AN-01/02), `rangos_generador` (nueve familias, muestreo sembrado, rechazo por el solver) y la UI (`application/ci9_lab.py`, `ui/ci9_lab.py`, botones «Dispositivos y analógico…» y «Ruido del circuito…»). Gate `-36`.

### 2.106 Las olas 37–41: lo que las olas 31–36 dejaban sin probar

- **Ola 37** (`osciladores_rf_real`): condición de arranque con el híbrido-π, punto Q, amplitud por función descriptiva (con su validez comprobada), Hartley acoplado en transitorio y crecimiento del Pierce. `GATE-CIRCUITS-LAB-CI9-37.md`.
- **Ola 38**: movilidad de Ge/GaAs con fuente, Fermi-Dirac, diamante de cualquier familia y C-V con ruido. `GATE-CIRCUITS-LAB-CI9-38.md`.
- **Ola 39** (`opamp_real_ext`): tabla de op-amps contrastada, deriva térmica, CMRR/PSRR(f), dos polos y carga capacitiva. `GATE-CIRCUITS-LAB-CI9-39.md`.
- **Ola 40**: ruido de transistores y correlado, Σ-Δ de orden 2 y multibit, pipeline de 1,5 bits, jitter, metaestabilidad, PSRR(f) y transitorio de carga del LDO. `GATE-CIRCUITS-LAB-CI9-40.md`.
- **Ola 41**: offset y ruido de los filtros con el op-amp real, guarda de la reconstrucción de cascadas medida en todo el alcance y un oráculo independiente por cada ficha CI-AN sin ejemplo. `GATE-CIRCUITS-LAB-CI9-41.md`.
- **F8-L 1.2**: el residuo de redondeo antes de `tstop` se absorbe (antes la ejecución entera salía DIVERGED). `GATE-F8L.md`, adenda (2).

### 2.107 Módulos de apoyo del paquete `circuits/` sin sección propia

Existen y se usan, pero no tienen ficha propia; lo que sigue es lo que dice su docstring.

- `asistente_componente.py` — asistente de nuevo componente (datos → `LibItem` validada → banco) (§7.3).
- `banco_caracterizacion.py` — banco de caracterización de una pieza nueva con el solver no lineal (§7.3, §8.10).
- `dc_completo.py` — capa DC completa: sin rechazos salvo lo que no tiene solución (L1).
- `derivador_hibrido.py`, `integrador_hibrido.py` — derivador e integrador con op-amp real por tramos: un polo, slew-rate y carril (CI-AN-17).
- `drc_electrico.py` — reglas eléctricas del DRC que faltaban en el editor (§7.8).
- `fasores_gran_senal.py` — gran señal en régimen permanente: media, eficaz y armónicos (L2).
- `filtros_lc.py`, `filtros_opamp.py` — contraste de filtros LC en escalera y op-amp real en los filtros (§10.11; CI-9 olas 23–31).
- `proyecto_bundle.py` — el proyecto de Circuitos como un fichero `circuits-project/1` (§18.1/§18.2).
- `rebt_datos.py` — datos del REBT extraídos del texto consolidado del BOE.
- `sintesis_tolerancias.py` — sensibilidad de `H(jω)` a las tolerancias de R, C y L, exacta (L14).
- `spice_modelos.py` — de una tarjeta `.MODEL` a los parámetros del motor (§7.4, §7.6.4).
- `transitorio_numerico.py` — transitorio por tramos con transistores Q, M y J, numérico (L5).
- `_complejos.py`, `_mnaut.py` — apoyo interno: complejo mínimo en `Decimal`; construcción de circuitos y medida con el MNA de producción.

## 3. Los Motores Compartidos del Dominio (`mna/`, `ac/`, `thevenin/`, `rf/`, `control/`)

El paquete `circuits/` no reimplementa la física: **reutiliza** los motores exactos ya certificados
por las fases F8. Esta sección los resume; el detalle por función vive en cada gate F8-*.

### 3.1 Núcleo: `circuit.py` y `units.py`

- **`circuit.py`** (≈534 líneas): `Component` (frozen: `ref`, `type`, `value: Quantity`, `pins`,
  `parameters`, `metadata`), `Circuit` (`add`, `validate`, `to_netlist`, `to_storage`/`from_storage`,
  `from_netlist`), `COMPONENT_PINS` (`R C L V I D Q M J E G H F O T Z X`; `Z` es la línea ideal de CI-6 y `X` el bloque),
  `CIRCUIT_VERSION = "engcircuit/6.0"` y `version_de` (`engcircuit/7.0` si el circuito usa un tipo de `TIPOS_7`, hoy la `Z`), `EngineeringProject`.
- **`units.py`** (≈334 líneas): `Unit`, `Quantity` (`Decimal` + dimensión SI con exponentes enteros),
  `parse_unit`, `parse_quantity`; constantes `VOLTAGE`, `CURRENT`, `RESISTANCE`, `CAPACITANCE`,
  `INDUCTANCE`, `FREQUENCY`, `TIME`, `POWER`, `ADMITTANCE`, `DIMENSIONLESS`…

### 3.2 `mna/` — MNA exacto (F8-B … F8-M)

- **`problem.py`**: `MNAProblem`, `unknown_labels`, `build_mna_problem` (validación + ensamblado `A x = z`). La opción `allow_lines` admite la línea ideal `Z` (en continua, el transformador n = 1); `validate_line`.
- **`rapido.py`** (CI-6 §8.15): motor en coma flotante con LU dispersa propia para OP, AC y transitorio BE/TR de paso fijo de circuitos lineales. Es el único que simula la línea `Z`: ABCD en AC, Branin en transitorio.
- **`pnjlim.py`** (CI-6 §8.3): la limitación de SPICE en uniones pn como factor común del paso de Newton (`solve_nonlinear_dc(..., limit_junctions=True)`).
- **`linear.py`**: `solve_exact` (eliminación gaussiana dispersa sobre `Fraction`), `solve_exact_denso` (Gauss-Jordan denso de referencia), `LinearSolveStatus`, `LinearSolveOutcome`.
- **`solver.py`**: `solve_linear_dc` y `fundamental_cycle_chords` (grafo puro, testable aparte).
- **`result.py`**: `SolveStatus`, `NodeVoltage`, `BranchCurrent`, `ElementPower`,
  `ConservationChecks`, `AnalysisResult`.
- **`dependent.py`**: semántica de control de las fuentes dependientes F8-E: `validate_dependent_structure`,
  `control_graph`, `check_control_cycles`, `resolution_order`, `gain_fraction`, `DependentEntry`,
  `DependentGraph`, `describe_dependents`, y los tipos `VOLTAGE_BRANCH_TYPES` que comparten DC y AC.
- **`diode.py` / `bjt.py` / `mosfet.py` / `jfet.py`**: modelos no lineales (Shockley, Ebers-Moll,
  Level 1 / Shichman-Hodges, ley cuadrática) con `extract_*_params`, corrientes, conductancias,
  jacobiano analítico y modelo de compañero linealizado.
- **`nonlinear.py`**: `solve_nonlinear_dc`, `solve_nonlinear_dc_state` (Newton amortiguado alrededor
  del MNA lineal), `NonlinearStatus`, `NonlinearResult`, `NewtonState`.
- **`analysis.py`** (F8-M): `solve_dc_sweep`, `solve_param_sweep`, `solve_worst_case`,
  `build_mc_plan`, `run_monte_carlo_native`, `native_statistics`; grids `GridSpec` (`linear`/`log`/list),
  `SweepConfig`, `WorstCaseConfig`, `MCConfig`, `UniformDist`, `NormalDist`.
- **`sensitivity.py`** (F8-M): `solve_dc_sensitivity`, `solve_ac_sensitivity` (derivadas implícitas).
- **`transient.py`** (F8-L): `solve_transient` (EDAE implícita en `Decimal`), `TransientConfig`, `TransientResult`.
- **`errors.py`**: `InvalidCircuitError`, `UnsupportedElementError`, `MissingReferenceError`,
  `FloatingCircuitError`, `SingularSystemError`, `InconsistentSystemError`, `DimensionalityError`,
  `CircularControlError`, `NumericalSolveError`.

### 3.3 `ac/` — Régimen sinusoidal permanente, Bode, potencia y dos puertos (F8-D3 … F8-D8)

- **`solver.py`**: `solve_ac`, `solve_ac_problem` (Circuit + frecuencia → solución fasorial).
- **`problem.py`**: `ACBranch`, `ACMNAProblem`, `build_ac_problem`.
- **`solution.py`**: `ACStatus`, `NodePhasor`, `BranchCurrent`, `BranchVoltage`, `ACSolution`,
  `reconstruct`, `kcl_residual`, `kvl_residual`.
- **`operating_point.py`**: `ACOperatingPoint` (autoridad de un solo punto; `TIME_CONVENTION` y
  `AMPLITUDE_CONVENTION`: `e^{+jωt}` y amplitud pico).
- **`phasors.py`**: `magnitude`, `phase`, `to_polar`, `rms_from_peak`, `fmt_cartesian`.
- **`power.py`** (F8-D4): `compute_element_power`, `verify_conservation` (Tellegen), `analyze_power`.
- **`impedance.py`** (F8-D5): `branch_impedance`, `branch_admittance`, `operating_impedance`,
  `operating_admittance`, `deactivate_sources`, `measure_port`.
- **`response.py`** (F8-D5): `Endpoint`, `voltage_between`, `current_through`, `TransferFunction`,
  `analyze_transfer`, `network_transfer`, `ResponseDefinition`, `linear_frequencies`, `frequency_response`.
- **`bode.py`** (F8-D6): `log_frequencies`, `magnitude_db`, `unwrap_phases`, `crossing_brackets`,
  `threshold_bands`, `observed_extrema`, `reactance_zero_brackets`, `analyze_bode` (`BodePoint`, `BodeResult`).
- **`thevenin.py`** (F8-D7): `analyze_ac_thevenin`, `analyze_ac_thevenin_problem`, `verify_with_load`.
- **`resonance.py`** (F8-D8): `scan_resonance`, `scan_port_equivalents`, `quality_from_bandwidth`.
- **`twoport.py`** (F8-G): `z_parameters`, `y_parameters`, `h_parameters`, `g_parameters`,
  `abcd_parameters` (`TwoPortEntry`, `TwoPortParameters`, `TwoPortCategory`).
- **`small_signal.py`** (F8-J): `solve_small_signal_ac` (linealización en el punto Q).
- **`topology.py`**: `reference_net`, `check_connected`, `cycle_basis`.

### 3.4 `thevenin/` — Thévenin y Norton exactos en DC (F8-C)

- **`port.py`**: `TheveninPort` (interfaz de dos terminales por dos redes distintas).
- **`analysis.py`**: `analyze_thevenin`, `analyze_norton`, `analyze_one_port`.
- **`verification.py`**: `verify_equivalent_with_loads` (verificación multi-carga del equivalente).
- **`result.py`**: `EquivalentStatus`, `ResistanceKind`, `LoadVerificationResult`, `TheveninResult`,
  `NortonResult`, `OnePortEquivalent`.
- **`errors.py`**: `InvalidPortError`, `UnsupportedCircuitError`.

### 3.5 `rf/` — Alta frecuencia circuital (F8-P3)

- **`primitives.py`**: `frequency`, `angular_frequency`, `period`, `wavelength`, `phase_constant`,
  `Phasor`, `ImmittanceValue`, `complex_power`.
- **`lines.py`**: `LineRLGC`, `LineZGamma`, `input_impedance`, `reflection_coefficient`,
  `load_from_reflection` (`PropagationConstant`, `Load`).
- **`smith.py`**: `z_to_gamma`, `gamma_to_z`, `resistance_circle`, `reactance_circle`,
  `rotate_along_line` (matemática de la carta, sin gráficos).
- **`matching.py`**: `conjugate_match`, `quarter_wave_match`, `lc_match`, `single_stub_shunt_match`,
  `single_stub_series_match`.
- **`networks.py`**: `make_z`, `make_y`, `make_abcd`, `z_to_y`, `y_to_z`, `z_to_abcd`, `abcd_to_z`,
  `y_to_abcd`, `abcd_to_y`, `reciprocal`, `symmetric`, `line_abcd`, `cascade_abcd`.
- **`sparams.py`**: `power_waves`, `SParameters`, `s_to_abcd`, `abcd_to_s`, `TMatrix`, `s_to_t`, `t_to_s`.
- **`margins.py`**: `vswr`, `return_loss_db`, `insertion_loss_db`, `mismatch_loss_db`,
  `input_reflection_loaded`, `transducer_gain`, `rollett_stability`.
- **`report.py`**: `RfDocument`, `dumps`, `loads`, `compare`, `replay`.

### 3.6 `control/` — SISO LTI (F8-P1)

- **`tf.py`**: `TransferFunctionTF`, `make_tf`, `series`, `parallel`, `feedback`, `feedback_positive`,
  `sensitivity`, `complementary`, `ZPK`, `tf_to_zpk`, `zpk_to_tf`, `cancellation_report`.
- **`polinomios_multivariables.py`**: `Polynomial`, `make_polynomial`, `durand_kerner_roots`, `validate_roots`.
- **`stability.py`**: `routh_of_poly`, `routh_of_tf`, `pole_inventory`, `routh_gain_range`
  (Routh paramétrico en `K`), `hurwitz_determinants`, `jury_of_poly`.
- **`locus.py`**: `asymptote_report`, `angle_condition`, `magnitude_gain`, `locus_point`, `locus`,
  `breakaway_points`, `jw_crossings`, `locus_steps` (las reglas del LGR una a una).
- **`margins.py`**: `gain_crossovers`, `phase_crossovers`, `phase_crossover_bisection`, `margins`,
  `nyquist` (principio del argumento, contrastado con Routh), `nichols` (carta de Nichols).
- **`pid.py`**: `PIDController`, `pid_parallel`, `pid_ideal`, `pid_series`, `ziegler_nichols`,
  `ultimate_gain`, `closed_loop`.
- **`compensators.py`**: `CompensatorDesign`, `lead_compensator`, `lag_compensator`
  (diseño de avance/retardo de §13.3.7).
- **`response.py`**: `step_response`, `impulse_response`, `first_order_step`, `first_order_impulse`,
  `second_order_metrics`, `decimal_exp`, `decimal_ln`, `first_order_metrics`, `zeta_from_overshoot`,
  `step_specifications`, `dominant_poles`, `pole_zero_cancellation`.
- **`steady_state.py`**: `system_type`, `error_constants` (`Kp`/`Kv`/`Ka`), `steady_state_error`
  (valor final con la hipótesis comprobada), `disturbance_error`.
- **`plots.py`**: `sample_locus`, `step_curve`, `bode_sweep`, `nyquist_curve` (datos de trazado
  exactos para las vistas coordinadas del §13.5).
- **`statespace.py`**: `StateSpace`, `make_statespace`, `tf_to_ss`, `ss_to_tf`, `ctrb_rank`,
  `obsv_rank`, `ss_eigenvalues`, `controllability_matrix`, `observability_matrix`,
  `classify_eigenvalues` (`EigenClassification`: nodo, silla, foco, centro o caso degenerado),
  `phase_portrait` (`PhasePortrait`: RK4 exacto del plano de fases) y `closed_loop_matrix` (`A − B·K`).
- **`state_design.py`**: `place_poles`, `ackermann_gain`, `observer_gain`, `lyapunov`,
  `lyapunov_stability` (`LyapunovResult`), `integral_action` (`IntegralAction`: estado
  aumentado y ganancia de la acción integral) — realimentación de estado, observador y Lyapunov.
- **`discrete.py`**: `matrix_exponential`, `zoh` (`ZohDiscretization`), `tustin` (`TustinResult`),
  `is_discrete_stable`, `matched_pole_zero` (`MatchedPoleZeroResult`) — exponencial de matriz,
  ZOH, bilineal, Jury y emparejamiento polo-cero (polos/ceros complejos incluidos).
- **`discrete_analysis.py`**: `system_type`, `error_constants`, `steady_state_error`, `step_response`
  (`DiscreteErrorConstants`, `DiscreteSteadyStateError`) — errores discretos; se reexportan como
  `discrete_*` en `control/__init__.py`.
- **`identification.py`**: `first_order_fit`, `second_order_fit`, `arx_fit` (`FirstOrderFit`,
  `SecondOrderFit`, `ArxFit`) — identificación de `K`, `τ`, retardo, `ζ`, `ω_n` (escalón) y
  regresión ARX del modelo discreto.
- **`pid.py`**: `ziegler_nichols_reaction`, `pid_with_derivative_filter`, `simulate_pid`
  (`PIDSimulation`) — curva de reacción, filtro derivativo y anti-windup.
- **`nonlinear.py`**: `linearize` (`Linearization`), `static_linearization`, `rational`,
  `poly_from_dict`, `poly_from_coeffs`, `poly_from_matrix` — linealización exacta por
  jacobianos de no linealidades racionales.
- **`kalman.py`**: `kalman_decomposition` (`KalmanDecomposition`) — subespacios co/cu/uo/uu y
  modelo en forma de Kalman; `hidden_modes` (`HiddenModes`) — modos ocultos y detectabilidad.
- **`canonical.py`**: `controllable_canonical_form`, `observable_canonical_form`,
  `modal_canonical_form` (`CanonicalForm`) — formas canónicas de estado.
- **`jet.py`**: (retirado; lo sustituye el motor simbólico de `mathlab`).
- **`symbolic.py`**: `linearize_expresion`, `linearize_taylor` (`SymbolicLinearization`) — linealización
  con el motor simbólico exacto de `mathlab`.
- **`report.py`**: `ControlDocument`, `dumps`, `loads`, `compare`, `replay`.

### 3.7 Explicabilidad: `domain/execution/`

- Trazas E0 (`ExecutionTrace`, `TraceRecorder`) de cada solver, con *replay*; el tutor y la
  explicación al estudiante salen de aquí (`application/explain_service.py`), nunca de un LLM.

---

### 3.8 Módulos de los motores compartidos sin ficha propia

- `math/linsolve/exact.py`, `high_precision.py`, `scaling.py` — solución exacta, alta precisión y equilibrado del solver lineal complejo (F8-D2).
- `metrology/o3_circuit.py`, `o5_traceability.py` — anclaje de circuitos y cadena de trazabilidad de la GUM (F8-O).
- `mna/claves_fuente.py` — claves admitidas en `parameters` de fuentes V/I, con rechazo y sugerencia de la parecida.
- `pasos_comunes.py` (raíz del dominio) — convierte los modelos de paso (`symbolic`, circuitos, tutor, locus, texto) al `Step` común.
- `structural/analyzer.py`, `planning.py` — punto de entrada del análisis estructural y clasificación/planificación de la ejecución (F7-B8).
- `tutor/demostraciones.py`, `faq.py` — deducciones del nivel «Demostración» y preguntas frecuentes sobre una traza (CI-14).
- `exercises/templates/` (16 plantillas: `bjt_polarizacion`, `bode_sintesis`, `buck_ccm`, `ce_pequena_senal`, `diodo_estados`, `divisor_cargado`, `filtro_sk`, `gum_propagacion`, `linea_zin`, `mos_polarizacion`, `opamp_ganancia`, `rc_conmutacion`, `rlc_segundo_orden`, `routh_estabilidad`, `smith_adaptacion`, `thevenin_n_nodos`) — una por familia de ejercicio de §15.3.

## 4. Fachada de la Aplicación: `EngineeringService`

La capa de aplicación expone todas las capacidades del dominio a través de
`EngineeringService` (en `application/engineering.py`), accesible de forma global en la aplicación:

```python
from academic_core.application import AcademicApp

app = AcademicApp()
# Acceso directo al servicio de circuitos
eng = app.engineering
```

El servicio entrega **cadenas planas** (`OnePortView`, `SimbolicoView`, `BarridoView`, `LaplaceView`):
los widgets nunca ven objetos de dominio.

### Catálogo de Métodos de `EngineeringService`

**Proyecto y componentes**

- `new_circuit(name)`: `Circuit` vacío.
- `create_project(name, subject_id="")`: crea un proyecto.
- `component_pins(ctype)` / `component_types()` / `component_spec(ctype)`: la biblioteca de tipos.
- `next_ref(circuit, ctype)`: primera referencia libre del tipo (`R1`, `R2`, …).
- `make_parameters(ctype, raw)`: el texto del alumno → los parámetros tipados que exige el motor.
- `build_component(...)` / `add_component(...)`: construyen y añaden componentes.
- `circuit_warnings(circuit)`: avisos del DRC como texto.

**Análisis (con segundo camino)**

- `one_port(circuit, positive, negative)`: Thévenin/Norton del puerto → `OnePortView`.
- `equivalente_simbolico(project, circuito, +, −, símbolos)`: `Z(s)` en formato UPC → `SimbolicoView`.
- `funcion_transferencia(project, circuito, entrada, salida, común)`: `H(s)` del divisor.
- `contraste_frecuencia(project, circuito, entrada, salida, común, frecuencia)`: `H(jω)` contra el MNA complejo.
- `barrido_frecuencia(project, circuito, entrada, salida, común, desde, ppd, décadas)`: barrido de `|H(jω)|∠φ`.
- `respuesta_laplace(project, circuito, nudo, condiciones=None, previo=False)`: `V(s)`, polos, `x(t)`, teoremas y sello.
- `backend_status_lines()`: estado de los motores.

**Netlist, SPICE y versiones**

- `netlist(project, circuito)` / `spice_netlist(project, circuito)`: netlist propio y SPICE canónico.
- `importar_spice(project, texto, nombre="")`: SPICE → `(Circuit, informe)`.
- `contraste_ngspice(project, circuito)`: punto de trabajo + veredicto del oráculo opcional.
- `snapshot_circuit(...)`, `list_versions(...)`, `restore_version(...)`, `compare_version(...)`,
  `compare_versions(...)`: versiones (guardar, listar, restaurar, comparar).

**Bloques, biblioteca y salidas**

- `load_bloques(...)`, `load_biblioteca(...)`, `save_biblioteca(...)`, `compartir_bloques(...)`,
  `usar_bloques(...)`, `catalogo_bloques(...)`, `renombrar_hoja(...)`, `borrar_hoja(...)`.
- `bom(...)`, `bom_csv(...)`, `netlist_jerarquico(...)`, `informe_practica(...)`.

**Simulación, calculadoras y conocimiento**

- `simulate_circuit(project, circuito, ...)`: lanza un análisis de §8.
- `calculate(inputs, source, ...)`, `library()`, `calculate_library(key, inputs, ...)`: calculadoras.
- `evaluate_measurement_uncertainty(...)`: incertidumbre de medida (GUM).
- `analyze_circuit_structure(...)`, `analyze_circuit(...)`, `recognize_electronics_concepts(...)`:
  conocimiento (`domain/electronics`) y reconocimiento de topologías.
- `link_to_document(resource_id, kind, ref)`: enlaza un recurso con un documento.

---

## 5. Panel de Interfaz de Usuario y Motores Gráficos

### 5.1 Panel interactivo `EngineeringPanel` (§17)

Implementado en `src/academic_core/ui/circuits.py` (`EngineeringPanel`), con un `QStackedWidget` (proyectos · circuitos)
y, dentro de cada circuito, el editor con vistas conmutables (**Esquema**, **Componentes**, **Netlist**,
**Transformar**) y una lista de **Resultados** (`KeyValueList`). La UI **no recalcula** nada: cada
botón pide los datos, llama al servicio y enseña las cadenas que este devuelve.

**Barra de proyecto/circuito**

- `btn_new_proj` «Nuevo proyecto», `btn_new_ckt` «Nuevo circuito», `btn_add_comp` «Añadir componente».
- `btn_equiv` «Thévenin/Norton…» → `_equivalent` (incluye el **equivalente simbólico** `Z(s)`).
- `btn_laplace` «Laplace…» → `_laplace` (`V(s)`, polos, `x(t)`, teoremas, pasos y sello).
- `btn_hs` «H(s)…» → `_transferencia` (la fórmula del divisor, su reducción y el contraste).
- `btn_jw` «H(jω)…» → `_contraste_frecuencia` (el contraste a `s = jω`, ola 12).
- `btn_barrido` «Barrido…» → `_barrido_frecuencia` (el barrido `|H(jω)|∠φ`, ola 15).
- `btn_outputs` «Salidas…» → `_outputs` (BOM, CSV, netlist jerárquico, informe).
- `btn_import_spice` «Importar SPICE…» → `_importar_spice`.
- `btn_oracle` «Punto de trabajo…» → `_contrastar_ngspice` (ngspice como oráculo opcional).
- `btn_calc` «Calcular…» → `_calculate` (calculadoras de §14).
- `btn_sim` «Estado de los motores» → `_backend_status`.
- `status`, `pill` («EN ESPERA»), `backend_label` («Motores: sin comprobar»).

**Edición (CI-4)**

- `btn_undo` «Deshacer», `btn_redo` «Rehacer», `btn_copy` «Copiar», `btn_cut` «Cortar»,
  `btn_paste` «Pegar», `btn_paste_in` «Pegar en sitio», `btn_dup` «Duplicar».
- `btn_group` «Agrupar», `btn_ungroup` «Desagrupar», `btn_enter` «Entrar», `btn_exit` «Salir» (`crumb`).
- `btn_share` «Compartir», `btn_pull` «Traer», `btn_library` «Biblioteca…».
- `btn_snapshot` «Guardar versión», `btn_versions` «Versiones…», `btn_del_proj` «Eliminar».

**Vistas y control de transformación**

- `view_group` con `btn_view_schematic` «Esquema», `btn_view_components` «Componentes»,
  `btn_view_netlist` «Netlist», `btn_view_transform` «Transformar»; `view_stack`, `detail` (`QTextEdit`).
- `_transform_modo` / `_transform_pasos` / `_refresh_transform` / `_ask_transform_params`: el selector
  de modo (`dibujo.MODOS`) y sus parámetros; el panel dibuja los pasos del modo como cualquier otro.
- `_filas_simbolicas`, `_filas_laplace`, `_filas_hs`, `_filas_jw`, `_filas_barrido`: formatean cada
  informe del servicio en filas para «Resultados» (sin recalcular).
- `_refresh_detail`, `_fill_drc`, `_fill_components`, `_fill_calculations`: rellenan el detalle.

### 5.2 Motores gráficos y widgets del laboratorio

A diferencia del laboratorio de señales (con `signals_plots.py` y 16 exportadores SVG), el
laboratorio de circuitos dibuja con widgets nativos `QPainter` y, sobre todo, **con el esquema**; los
gráficos de análisis viven en:

1. **`ui/schematic.py`** — `SchematicView` (el editor de esquema con rejilla, pines y anclajes),
   `SchematicPage`, `TransformPage` (dibujo dinámico del circuito transformado). Es el motor gráfico
   central: el circuito **se transforma** según el modo (`dibujo.py`).
2. **`ui/lab_view.py`** — `PlotView` (gráfica 2D genérica), `PlotView3D` (gráfica 3D),
   `BodePlotView` (diagrama de Bode en dos paneles sincronizados de magnitud y fase).
3. **`ui/waveform.py`** — `WaveformWidget` (formas de onda del transitorio y de la simulación).
4. **`ui/simulation.py`** — `SimulationPanel` (controles de análisis de §8). Incluye dos paneles de `ui/simulacion_cola.py`:
   - `PanelCola`: encolar, parcial, cancelar, reanudar, arreglar;
   - `PanelEnlaces`: los informes enlazados con ejercicios, de solo lectura.
5. **`ui/virtual_lab.py`** — `VirtualLabPanel` (instrumentos virtuales; «zero solver code»).
6. **`ui/workspace.py`** — `Panel`, `KeyValueList` (listas clave/valor de «Resultados»), `HintList`.

Cuadros de diálogo del laboratorio (`ui/dialogs.py` define `DialogFrame`/`MessageDialog` y el dict
`FORM_COPY` con el texto de ayuda de cada formulario):

- `ui/oracle.py` · `OracleDialog` (punto de trabajo + veredicto de ngspice),
- `ui/spice.py` · `SpiceImportDialog`, `ui/biblioteca.py` · `BibliotecaDialog`,
- `ui/versions.py` · `VersionsDialog`, `ui/outputs.py` · `OutputsDialog`.

---

## 6. Batería Completa de Verificación y Auditoría

La lógica del laboratorio se audita automáticamente con pytest, en tres niveles (dominio, aplicación y
UI). La batería de circuitos vive en **561 ficheros** `tests/test_circuits*.py` (contados el 2026-12-07):

| Nivel / fase | Ficheros de prueba |
|---|---|
| **CI-0 / CI-1** (contrato, canónicos, ecuaciones, motor DC) | `test_circuits_ecuaciones_ci0.py`, `test_circuits_ci1.py` |
| **CI-2** (fasores, transitorios, tramos, Laplace, Bode, exámenes) | `test_circuits_ci2_fasores.py`, `test_circuits_ci2_transitorio.py`, `test_circuits_ci2_tramos.py`, `test_circuits_ci2_diodo_t.py`, `test_circuits_ci2_laplace.py`, `test_circuits_ci2_laplace_circuito.py`, `test_circuits_ci2_bode.py`, `test_circuits_ci2_examenes.py`, `test_circuits_ci2_jw.py` |
| **CI-2 simbólico** (§4.11/§4.12) | `test_circuits_simbolico.py`, `test_circuits_mna_simbolico.py`, `test_circuits_mna_dependientes.py`, `test_circuits_mna_transformador.py`, `test_circuits_barrido_jw.py` |
| **CI-3** (dibujo dinámico, dominio y UI) | `test_circuits_ci3.py`, `test_circuits_ci3_ola4.py`, `test_circuits_ci3_ola5.py`, `test_circuits_ci3_ola6.py`, `test_circuits_ci3_ola7.py`, `test_circuits_ci3_ola8.py`, `test_circuits_ci3_ola9.py`, `test_circuits_ci3_ui.py`, `test_circuits_ci3_ui_ola3.py` |
| **TR-S-2** (vista de bloques / grafo de flujo de señal) | `test_circuits_trs2_ola1.py`, `test_circuits_trs2_ola2.py`, `test_circuits_trs2_ola3.py`, `test_circuits_trs2_ola4.py`, `test_circuits_trs2_ola5_ui.py` |
| **CI-4** (editor, bloques, buses, cableado, salidas) | `test_circuits_bloques.py`, `test_circuits_bloques_edicion.py`, `test_circuits_bloques_ui.py`, `test_circuits_ci4.py`, `test_circuits_ci4_ui.py`, `test_circuits_biblioteca.py`, `test_circuits_biblioteca_ui.py`, `test_circuits_buses.py`, `test_circuits_cableado.py`, `test_circuits_etiquetas.py`, `test_circuits_reconectar.py`, `test_circuits_salidas.py`, `test_circuits_ci4_parametros*.py`, `test_circuits_ci4_bloques_serie*.py`, `test_circuits_ci4_biblioteca_componentes.py`, `test_circuits_ci4_informe_docx_pdf.py`, `test_circuits_ci4_rendimiento.py`, `test_circuits_ci4_param_modelo*.py`, `test_circuits_ci4_lib_asistente.py`; externas con programas reales: `test_circuits_ci4_ltspice.py`, `test_circuits_ci4_lib_ltspice.py` (LTspice, `ACORE_LTSPICE`/`ACORE_LTSPICE_LIB`), `test_circuits_ci4_informe_libreoffice.py` (LibreOffice) |
| **CI-5** (SPICE y contraste ngspice) | `test_circuits_spice.py`, `test_circuits_spice_ui.py`, `test_circuits_ngspice_ui.py` |
| **CI-6** (simulación) | `test_circuits_ci6_sim.py`, `test_circuits_ci6_*.py` (op, tran, ac, mc, parametrico, medidas, ruido_fourier, control, t8, corpus, corpus_conmutados, cierre, rapido, rendimiento_algebra, rendimiento_op, resto, cola, ui_cola, reanudar_arreglar, reanudar_otros, maestria, enlaces_bd, pnjlim, region, temperatura, linea_ideal, estacionario; `perf`: `test_circuits_ci6_perf.py`; `external`: `test_circuits_ci6_ngspice.py`) |
| **CI-8** (calculadoras DC/AC/tiempo/dispositivos/analógico) | `test_circuits_ci8.py`, `test_circuits_ci8_ola2.py`, `test_circuits_ci8_ola3.py`, `test_circuits_ci8_ola4.py` |
| **UI del panel** (§5) | `test_ux_engineering.py` |

### Ejecución de las Pruebas

Para reproducir la verificación completa de circuitos, ejecute:

```powershell
$env:PYTHONPATH="src"; $env:PYTHONIOENCODING="utf-8"
python -m pytest (Get-ChildItem tests/test_circuits*.py).FullName -q
```

### Resultado de la Auditoría

```text
$ python -m pytest (Get-ChildItem tests/test_circuits*.py).FullName -q........................................................................
[  7%]........................................................................
[ 15%]........................................................................
[ 23%]........................................................................
[ 31%]........................................................................
[ 39%]........................................................................
[ 47%]........................................................................
[ 55%]........................................................................
[ 63%]........................................................................
[ 71%]........................................................................
[ 79%]........................................................................
[ 87%]........................................................................
[ 95%]......................................
[100%]
902 passed in 120.12s
```

La misma corrida, registrada con `--junitxml`, dio `tests=902`, `failures=0`, `errors=0`,
`skipped=0` en 120,12 s, cubriendo dominio, aplicación y UI (la UI, con el backend
«offscreen» de Qt). Es la salida de una **instantánea anterior** (los 50 ficheros de entonces);
el resultado actual con los 561 ficheros es **NO VERIFICADO** aquí.

---

## 7. Auditoría Exhaustiva de Calidad y Endurecimiento (fases CI-2, CI-3 y CI-5)

A lo largo de las olas de CI-2 (simbólico y Laplace), CI-3 (dibujo dinámico) y CI-5 (SPICE/ngspice) se
identificaron y subsanaron los siguientes puntos para garantizar exactitud, honestidad y determinismo.
Cada uno está cerrado con su gate en `docs/gates/`.

### 7.1 El segundo camino no puede mentir (CI-2)

1. **Fuentes dependientes en el transformado numérico (`_resistivo`).**
   El contraste de Thévenin/`resolver_dc`/CA **descartaba** las fuentes dependientes al preparar el
   circuito numérico, con lo que habría desmentido a un MNA simbólico correcto. Ahora las conserva con
   su ganancia sembrada en la unidad base (`1`/`S`/`ohm`), de modo que los tres caminos comprueban
   **de verdad** (ola 14).
2. **Cociente con denominador constante (`_ast_ratio`).**
   Una red toda numérica daba `Cociente(num, Valor("1/2000"))`, que se lee `(1/1)/2000` —falso—. Ahora
   se divide exacto (`1 kΩ // (−1/gm)` → `2000`), sin cambiar ninguna razón simbólica (ola 14).
3. **Control circular.** El MNA simbólico detecta un control que se muerde la cola durante la
   recursión y lo **declara** (`_Fuera`), en vez de colgarse (ola 14).
4. **`ω` es irracional: el camino se declara.** `s = jω` no cabe en `Fraction`; la evaluación usa el
   **mismo** `DecimalComplex` y **el mismo π** que el motor (la única diferencia posible es la del
   camino, nunca la de π). No se finge exactitud (ola 12).
5. **`evalua` con coacción por parámetro.** El mismo árbol de expresión sirve para el camino real
   (`Fraction`) y para los fasores (`DecimalComplex`) sin cambiar el comportamiento real, con regresión
   que lo fija (ola 12).
6. **Textos de Laplace corregidos.** La fórmula del par exponencial escribía `e^(−r·t)` con el polo en
   `s = r` (debía ser `e^(r·t)`) y la cuadrática con `ω² = 3/4` se leía «√3/4» (ahora `√(3/4)`) (ola 10).

### 7.2 Barrido de frecuencia (CI-2, ola 15)

7. **Una sola llamada al motor.** El barrido **no** reconstruye el sistema MNA por frecuencia: llama a
   `ac.frequency_response` con **toda** la lista. El trozo común (`_a_hz`, `_evaluar_jw`) lo comparten
   el contraste de un punto y el barrido para que **no puedan divergir**.
8. **El dominio no inventa puntos.** Recibe la lista de frecuencias; el grid logarítmico lo arma el
   servicio con `ac.bode.log_frequencies`. La etiqueta de cada fila se acorta a **6 cifras solo para
   leer**; el cálculo usa la frecuencia exacta.
9. **`SOLVED` solo si todos coinciden.** Un solo punto que no cuadre degrada el barrido, con el motivo.

### 7.3 Dibujo del circuito transformado (CI-3, ola 4)

10. **Se dibuja sin inventar.** En un `s` **real** toda impedancia es una resistencia y cada condición
    inicial es una fuente, así que el transformado se vuelve **resistivo** y se dibuja con sus valores
    exactos. El dibujo es el **transformado certificado** de §4.12 (`to_storage` idéntico, fijado por
    test) y lo re-resuelve el motor exacto.
11. **Igualdad certificada.** `test_laplace_es_el_transformado_certificado_de_ci2` fija que el dibujo y
    el transformado de CI-2 son el mismo objeto sobre RC con/sin c.i., RL y divisor.
12. **Límite honesto declarado.** La **vista simbólica** (`s·L` como etiqueta, con `s` variable) **no
    cabe** en `Component.value` (un número) y pide el grafo de valores simbólicos de §6.4, que existe
    desde CI-3 ola 5 como `ElementoSimbolico`/`GrafoSimbolico` (no `GElement`); la etiqueta se guarda en
    `parameters["simbolico"]` (ver §2.45 y §7.6). Lo que no se dibuja queda **declarado** en la leyenda,
    la docstring y el gate, en vez de dibujar algo que no es.

### 7.4 Honestidad de límites y determinismo

13. **Topes declarados.** Sin tope fijo de incógnitas ni de símbolos desde el 2026-11-08: `TOPE_DP = 12`
    decide DP vs Bareiss (el coste crece con el tamaño, pero no se devuelve `LIMIT_EXCEEDED`). Nada se aproxima en silencio.
14. **ngspice, oráculo opcional.** El contraste descubre ngspice la primera vez y **degrada a
    `unavailable` sin fallar** si no está; el motor **nunca se ajusta** al oráculo, solo se comparan
    (`match` con la mayor diferencia, `DIFIERE` con los nodos, `unsupported` si hay piezas sin fiel
    equivalente). Se comprobó con **ngspice real** en esta máquina (divisor 12 V → V(out) = 8 V, Δ máx. 0 V).
15. **Determinismo y seguridad.** Mismo circuito + misma configuración ⇒ mismo *digest* (`circuit_digest`),
    sin semillas no declaradas ni reloj de pared; `domain/` sin `eval`, sin red y sin sistema de
    ficheros, verificado con tests AST (`tests/test_architecture.py`).

### 7.5 Transformador ideal `T` en el simbólico (CI-2, ola 16)

16. **Dos devanados, dos incógnitas; el estampado se copia.** `T` es la única pieza con **dos**
    incógnitas de rama (una por devanado), y su estampado se **copia** del motor numérico
    (`mna/problem.py` §F8-G) —`V(3)-V(4) = n·(V(1)-V(2))` e `i1 + n·i2 = 0`— para que el simbólico y
    el numérico no puedan divergir. La razón de espiras es un **símbolo** o un número, como una
    resistencia.
17. **El segundo camino se extiende, no se salta.** `_resistivo` **descartaba** el transformador en el
    transformado numérico (habría desmentido a un MNA correcto); ahora lo conserva con su razón, así
    que Thévenin (`Z`) y `resolver_dc` (`H`) certifican la ley de reflexión (`R/n²` visto del
    secundario, `n²·R` del primario) en varios `s` reales.
18. **Un devanado no es una rama de control.** Usar `T` como `control_ref` de una fuente dependiente
    se **declara** (`_Fuera` → `UNSUPPORTED`), igual que en el motor numérico (`dependent.py`); no se
    estampa algo falso para «cubrirlo».

### 7.6 Vista simbólica del transformado (CI-3, ola 5)

19. **La etiqueta es del motor, no un texto a mano.** `s*L1`, `1/(s*C1)` y `R1` salen de
    `simbolico.texto` sobre `_impedancia` (el mismo árbol del §4.11); no se compone una cadena a mano
    que podría divergir del cálculo.
20. **El grafo se deriva del transformado numérico y se certifica.** `grafo_simbolico.construye_laplace`
    corre `laplace_circuito.circuito_en_s` **una vez** para fijar topología y refs, y exige que cada
    etiqueta, evaluada en los `s` **reales** de `PUNTOS_S`, dé el valor **exacto** del elemento
    numérico (tolerancia `1e-12`); si no cuadra, el grafo se **declara** y no se dibuja.
21. **Ni un número fingido.** Los elementos del dibujo van **sin** `value`; la etiqueta viaja en
    `parameters["simbolico"]` y `etiqueta_valor` la prefiere sobre el valor y la polaridad. Una fuente
    sin valor se **declara** (el motor la rechaza); no se aproxima.
22. **El grafo completo de §6.4 queda declarado.** Se implementa el **subconjunto** que la vista M6
    pide —el grafo de **valores** simbólicos (`circuit-symbolic/1`)—, no el `TransformedGraph` entero
    (`nodes`/`removed`/`equivalences`/`steps`/contexto), que la ola 5 declara pendiente y **cierra la
    ola 6** (§7.7).

### 7.7 Grafo transformado completo (CI-3, ola 6)

23. **El grafo se deriva, no se recalcula.** `grafo_transformado.construye` pide la secuencia
    certificada (`dibujo.pasos`) y el resultado (`dibujo.transformacion`) y sólo le da forma de grafo:
    numera nodos, deduce las fusiones y asigna procedencias. La física sigue siendo la del modo, ya
    verificada por su propio segundo camino; el grafo no abre un camino paralelo que pudiera divergir.
24. **Las fusiones sólo salen de un cortocircuito.** Un «cortocircuito» funde dos nudos (`_fusiones`, con un `funde` local); el
    grafo se queda con el nudo que **desaparece** y lo cuelga del que queda, resolviendo la cadena
    transitiva. No cuenta un simple **recableado** (Thévenin, puertos), así que `merged_from` no se
    infla con nudos que sólo se re-cablearon.
25. **Un ref que reaparece creado por otra cosa es un fantasma.** Thévenin renombra su `V1`/`R1`; como
    la procedencia de esos elementos apunta a `red` (la sustitución colectiva) y no a `V1`/`R1`, los
    originales **sí** quedan como fantasmas —no se dan por vivos por coincidir la ref—. Un modo sin
    pasos intermedios cuelga su única sustitución del paso de resultado, deduplicando **por contenido**
    (no por identidad: `pasos` y `transformacion` corren el modo por separado).
26. **El punto Q se expone, no se inventa.** Sólo la pequeña señal calcula punto Q; `a_pequena_senal`
    lo publica en `datos["punto_q"]` y el contexto lo toma. Donde el modo no lo calcula, el contexto va
    **vacío**. Y lo que no entra —`virtual_ground`, puertos de dos puertos y `equations` por paso— se
    **declara**, no se rellena; el solver propio del grafo (**T6-2**) está implementado en
    `grafo_solver.resuelve_dc` (MNA denso exacto, independiente del `Circuit`).

### 7.8 Capas que faltaban (CI-3, ola 7)

27. **L10 es una capa sin solver.** El ruido es hoy especificación y parser de ngspice (CI-9); no existe
    el modo M11 que lo resuelva. La capa se implementa igual (checkbox «L10 Ruido», OFF por defecto) y
    su enganche de datos —`dibujo.ruido_de` y `capas["ruido"]` en el paso de resultado, vacío por
    defecto—, de modo que cuando llegue M11 solo tenga que llenar el mapa. Ningún modo lo emite hoy y
    así se comprueba.
28. **L12 son anotaciones del documento, no del cálculo.** `SchematicDoc.anotaciones` (clave
    `annotations` del `circuits/1`) guarda texto, flechas y regiones del usuario; son **dibujo**: no
    cambian lo que se simula, así que no entran en el digest funcional (solo en el de dibujo). El lienzo
    las dibuja por defecto (ON) y el usuario las crea/edita como datos del esquema.

### 7.9 La vista de bloques / grafo de flujo de señal (TR-S-2, olas 1–5)

29. **El grafo de Coates en crudo no es un grafo de Mason bien planteado.** Sus ramas de ganancia
    positiva son vestigiales; solo las de ganancia negativa llevan las admitancias de los elementos. Por
    eso `mason_terminos` **no** corre Mason sobre la lista de aristas cruda, sino sobre el grafo nodal en
    forma normal `M = I − A` (nodo de entrada eliminado → fuente). La transferencia de Mason se contrasta
    con la de Cramer (`verifica_mason`) por evaluación exacta en puntos reales de `s`.
30. **La simplificación no corrompe el diagrama.** Cada reducción (serie/paralelo/realimentación/
    auto-lazo) se acepta **solo si conserva** la función de transferencia (se muestrea); las que no la
    conservan se descartan, y lo que no se reduce a un único bloque se deja **sin reducir**. Nada se
    aproxima.
31. **Los topes se declaran.** El número de caminos/lazos está **acotado**; al excederse se devuelve
    `LIMIT_EXCEEDED` y `funcion_transferencia_mason` **falla** —no trunca en silencio—.
32. **Lo no cubierto se declara.** Fuera de R/L/C/V/I y los grafos sin nodo de referencia se declaran; la
    UI deshabilita «Vista de bloques» cuando la derivación no es posible.

### 7.10 El control con pasos (CI-12.1, olas 1–3)

33. **El rango de `K` no se adivina.** `routh_gain_range` construye la tabla **simbólica** en `K` y resuelve
    las desigualdades de la primera columna por raíces y signos por intervalos; si no puede acotar, lo
    declara. La estabilidad se decide con la primera columna **completa**, no con una muestra.
34. **Tres caminos que deben coincidir.** `K_crit` de Routh, el cruce `jω` del lugar de las raíces y el
    margen de ganancia `1/|L(jω_pc)|` dan lo mismo (§13.10.4): `K_crit = 6 = K(cruce jω) = 1/GM`. Nyquist
    cierra el triángulo contra Routh del lazo cerrado (`z = p + n`); la discrepancia se marca
    `INCONSISTENT`.
35. **Jury, sin trampas.** El criterio discreto se construye con la tabla de Jury; fuera del grado
    soportado se declara `UNSUPPORTED` en vez de asumir estabilidad.
36. **Las especificaciones se miden, no se afirman.** `step_specifications` mide `M_p`, `t_p`, `t_r`, `t_s`
    y el valor final **sobre la curva** del escalón y los contrasta con la referencia analítica; un lazo
    cerrado inestable o marginal no se mide, se declara.
37. **El error en régimen permanente exige la hipótesis.** `steady_state_error` comprueba el teorema del
    valor final (lazo cerrado estable) contra Routh antes de devolver `e_ss`; si la hipótesis no se cumple,
    devuelve `applicable = False` en vez de un número sin sentido.

---

## 8. Especificación Maestra y Documentos de Gate

- **Especificación maestra**: [`docs/labs/CIRCUITS_LAB.md`](CIRCUITS_LAB.md) — Partes 1–6, decisiones
  D1–D47, fases CI-0 … CI-16 (§21.2) y matriz de cobertura (Anexo D).
- **Gates de las olas** (en `docs/gates/`): `GATE-CIRCUITS-LAB-CI2-8.md` … `GATE-CIRCUITS-LAB-CI2-16.md`
  (simbólico, Laplace, `H(jω)`, barrido y transformador `T`), `GATE-CIRCUITS-LAB-CI3-4.md` (modo `s`),
  `GATE-CIRCUITS-LAB-CI3-5.md` (vista simbólica), `GATE-CIRCUITS-LAB-CI3-6.md` (grafo transformado
  completo), `GATE-CIRCUITS-LAB-CI3-7.md` (capas L10/L12), `GATE-CIRCUITS-LAB-TRS2.md` (vista de bloques,
  olas 1–5), `GATE-CIRCUITS-LAB-CI12-1.md` (control con pasos: Routh paramétrico, LGR, Nyquist, respuesta
  temporal/especificaciones y errores en régimen permanente),
  `GATE-CIRCUITS-LAB-CI5-NGSPICE.md` (contraste con
  ngspice) y los gates de fase `GATE-F8A.md` … `GATE-F8Q-FINAL.md` de los motores reutilizados.
- **Registro de cambios**: [`CHANGELOG.md`](../../CHANGELOG.md) — cada ola con su alcance, estados
  honestos y recuento de pruebas.
