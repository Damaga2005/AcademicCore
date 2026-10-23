# Gate: CI-9 ola 15 — verificación temporal, FFT y Monte Carlo (10.10)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.9
«filtros activos y osciladores», olas 13-15) y §10.10 (osciladores y
generadores) · Código:
`src/academic_core/domain/engineering/circuits/osciladores_verificacion.py`
(nuevo), `src/academic_core/domain/engineering/circuits/osciladores.py`,
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/osciladores.py`,
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_osciladores_verificacion.py` (14).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Wien**: frecuencia por cruces y FFT | ✔ | `R=10 kΩ`, `C=16 nF`; lazo cerrado escalado a `Av_min=3`; `step_response` + derivada numérica; `f_cruces = 994,718368284024… Hz` frente a `994,718394324345… Hz` (error relativo `−2,62e-8`); FFT de un periodo con THD `0,00373 %` ✔ |
| **Cuadratura**: frecuencia por cruces y FFT | ✔ | `R=10 kΩ`, `C=10 nF`; `f_cruces = 1 591,549392459… Hz` frente a `1 591,549430918… Hz` (error `−2,42e-8`); THD `0,00374 %` ✔ |
| **Desfase RC**: frecuencia por cruces y FFT | ✔ | `R=10 kΩ`, `C=10 nF`; `f_cruces = 649,747353057… Hz` frente a `649,747334361… Hz` (error `2,88e-8`); THD `0,00374 %` ✔ |
| **Schmitt**: tramos exactos, cruces y THD | ✔ | Tres periodos con `T=138,62943611198906 µs`; `f_cruces = 7 213,475204444817 Hz` exacto; FFT `47,3482 %` frente a serie `48,3426 %` ✔ |
| **Triangular-cuadrada**: tramos exactos y THD | ✔ | `T=200 µs`, `f_cruces = 5 kHz`; FFT `12,1244 %` frente a serie `12,1153 %` ✔ |
| **555 astable**: tramos exactos y THD con duty | ✔ | `RA=4,7 kΩ`, `RB=10 kΩ`, `C=10 nF`; `f_cruces = 5 840,870610886… Hz`; FFT `54,3374 %` frente a serie `54,0996 %`; duty `59,51417004048583 %` ✔ |
| **555 monoestable**: anchura del pulso | ✔ | `R=10 kΩ`, `C=10 µF`; `T = 0,11 s`; no se calcula FFT de una oscilación que no existe ✔ |
| **Monte Carlo sembrado al 5 %** | ✔ | R, C y L uniformes; semilla obligatoria; media, desviación, mínimo, máximo, histograma y fracción dentro del 5 %; cubre los diez tipos ✔ |
| **RF y cristal** | ⏸ | **No verificados por un segundo camino** (auditoría 2026-10-23): no hay función de lazo ni transitorio, y el Monte Carlo evalúa la misma fórmula de `f0` que el diseño, así que no es una comprobación independiente |
| **Servicio y UI** | ✔ | `EngineeringService.verifica_oscilador` reutiliza el diseño; `OsciladorPanel` tiene pestañas «Verificación», «Chequeos» y «Monte Carlo» ✔ |

La ola **no cierra CI-9.9**: añade la verificación que la ola 14 dejó
pendiente para §10.10, pero siguen fuera Chebyshev II/elíptico, paso
alto/banda/rechazo/todo, biquad de estado, OTA/GIC/SC, series E,
sensibilidad y el MNA de los osciladores de RF. Esos puntos quedan para las
olas siguientes y se declaran en la sección 3.

## 2. Los oráculos y el segundo camino

### 2.1 Sinusoidales: `T/(1−T)` y `control.response`

Para un lazo de realimentación positiva, la función de lazo cerrado es

`H_cl(s) = T(s)/(1−T(s))`.

El dominio construye `H_cl` restando el numerador al denominador del lazo
`T` y evalúa su **respuesta al escalón** con el motor certificado
`control.response.step_response`. La respuesta incluye un término de
continua; se deriva numéricamente en los puntos medios de la malla para
quedarse con la componente oscilante, se detectan los **cruces ascendentes**
por interpolación lineal y se mide el periodo en la ventana final (los
primeros cruces pueden estar corridos por el modo real del lazo).

Para medir `f0` sin el desplazamiento que produce el exceso de ganancia, el
lazo se escala a `Av_min`:

`T_min = T · (Av_min/Av)`.

Así Wien con `Av=3,1` se verifica a `Av=3`, que es la condición de
Barkhausen; el diseño real conserva `Av=3,1` para el arranque. La frecuencia
medida no se usa para corregir la fórmula: se compara con ella.

La FFT se hace sobre **un periodo medido**, remuestreado a `2^n` puntos y
centrado (se resta la media), con `dsp.dft.fft`. La frecuencia de la FFT es
la del periodo medido; su papel es comprobar que la fundamental existe y
medir el contenido armónico. En los tres lazos lineales el THD de la FFT es
del orden de `10^-5` (residuo numérico), no un THD físico: la amplitud no
está estabilizada por una no linealidad.

### 2.2 Relajación: tramos exactos y `dsp.fft`

Las formas de relajación se generan durante **tres periodos** con las
ecuaciones exactas de cada tramo:

- Schmitt: `v_C(t)` exponencial entre `−βVsat` y `+βVsat`, salida cuadrada
  `±Vsat`; `T=2RC·ln[(1+β)/(1−β)]`.
- Triangular-cuadrada: rampa `−A → +A → −A` con `A=Vsat·R1/R2` y
  `T=4RC·R1/R2`; la salida cuadrada conmuta en los extremos.
- 555 astable: carga `Vcc/3 → 2Vcc/3` por `RA+RB` y descarga
  `2Vcc/3 → Vcc/3` por `RB`; `tH=ln2·(RA+RB)C`, `tL=ln2·RB·C`.

Se detectan los cruces ascendentes de la salida y se toma un periodo para la
FFT. El THD se compara con la serie de Fourier: para la cuadrada de duty
`D`, la fundamental es `(2/π)·sin(πD)` y los armónicos
`(2/(nπ))·sin(nπD)`; para la triangular, los impares caen como `1/n²`.
La comparación es una **prueba**, no una copia del número: el valor de la
FFT sale de la onda muestreada.

### 2.3 Monte Carlo

`monte_carlo` perturba cada componente con unidad `ohm`, `F` o `H`:

`x_i = x·(1 + u_i·tol)`, con `u_i` uniforme en `[−1,1]` y `tol=0,05` por
defecto. La semilla es **obligatoria** (entero `>= 0`); se usa
`random.Random(seed)` y se convierte cada sorteo entero a `Decimal`, sin
introducir `float` en el dominio. Para cada muestra se recalcula `f0` con la
fórmula del tipo:

| Tipo | `f0` del Monte Carlo |
|---|---|
| Wien, cuadratura | `1/(2πR1C1)` |
| Desfase RC | `1/(2πR1C1√6)` |
| Colpitts | `1/[2π√(L·C1C2/(C1+C2))]` |
| Hartley | `1/[2π√((L1+L2+2M)C)]` |
| Cristal | `1/(2π√(LsCs))` |
| Schmitt | `1/{2RC·ln[(1+β)/(1−β)]}` |
| Triangular | `1/(4RC·R1/R2)` |
| 555 astable | `1/[ln2·(RA+2RB)C]` |
| 555 monoestable | `1/(1,1RC)` |

El resultado lleva media, desviación típica, mínimo, máximo, histograma de
12 bins y la fracción de muestras con `|f/f0−1| <= 5 %`. La media puede
estar ligeramente por encima de la nominal porque `1/(RC)` es convexa; se
declara y no se corrige. El Monte Carlo **no** simula el transitorio de cada
muestra ni introduce correlaciones entre componentes.

## 3. Qué se declara (hipótesis y límites)

- **Amplitud no estabilizada.** Wien, cuadratura y desfase RC son lineales:
  la verificación mide `f0` en la condición de Barkhausen, pero no modela la
  lámpara, los diodos, el JFET ni el limitador que fija la amplitud. El THD
  de la FFT en esos tres casos es residuo numérico, no distorsión física.
- **Sin transitorio de RF ni del cristal.** Colpitts, Hartley y cristal no
  tienen `T(s)` en esta ola; se verifica su `f0` por Monte Carlo y se declara
  que no hay simulación temporal. La condición `gmR` sigue siendo una
  aproximación de pequeña señal, sin polarización ni MNA del transistor.
- **Monte Carlo de fórmula, no de circuito.** No se resuelve el circuito
  completo en cada muestra, no se incluyen tolerancias de ganancia, Vcc,
  Vsat, gm ni correlaciones; el histograma es una estimación sembrada, no
  una garantía de rendimiento.
- **Modelos ideales.** Op-amp, comparador y 555 ideales; sin retardo,
  slew-rate (salvo la comprobación declarada de la ola 14), fugas,
  parásitos, saturación asimétrica, CMRR ni impedancia de salida.
- **Formas de relajación ideales.** La cuadrada conmuta instantáneamente y
  la triangular es perfectamente lineal; no se incluyen tiempos de subida,
  retardo del comparador ni límites de slew-rate en la onda generada.
- **555 monoestable.** Se comprueba la anchura `1,1RC`; no se calcula FFT ni
  se presenta como oscilador.
- **La UI no recalcula.** Muestra las filas, chequeos, histograma y
  convención que devuelve el dominio.

## 4. Guardas

- `muestras` de la FFT tiene que ser `2^n` y `>= 16`; otra cosa es
  `EntradaInvalida`.
- La semilla del Monte Carlo tiene que ser un entero `>= 0`; `bool`, negativos,
  `float` y cadenas se rechazan.
- La tolerancia tiene que quedar en `(0,1)`; `0`, `1` y valores fuera se
  rechazan.
- El Monte Carlo exige al menos dos muestras y una fórmula conocida para el
  tipo; si no, `EntradaInvalida`.
- `verifica_oscilador` solo acepta un `Oscilador` del dominio; un tipo
  desconocido se declara `INVALID_INPUT` en el servicio, con el motivo.
- Si el transitorio no está disponible, no se inventa: se deja `f_cruces`
  nulo y se explica en `motivo`; el Monte Carlo puede seguir siendo válido.

## 5. Pruebas

`tests/test_circuits_ci9_osciladores_verificacion.py`: **14/14** ✔ —
sinusoidales (3) ✔, relajación y 555 (4) ✔, RF/cristal (1) ✔, Monte Carlo y
guardas (4) ✔, servicio/panel (2) ✔.

Con la ola 14: **37/37** ✔ (`tests/test_circuits_ci9_osciladores*.py`).

Circuitos: **1463/1463** ✔ (`tests/test_circuits*.py`, medido). Control:
**483/483** ✔ (`tests/test_f8p1*.py`, medido).

Los 14 tests incluyen: Wien, cuadratura y desfase RC con cruces y FFT;
Schmitt, triangular y 555 astable con THD frente a la serie; 555 monoestable
por pulso; RF/cristal sin transitorio; reproducibilidad del Monte Carlo y
suma del histograma; semilla/tolerancia inválidas; FFT que no es `2^n`;
servicio y panel; tipo desconocido.

## 6. Corrección (auditoría 2026-10-23)

- El conteo del §5 era cierto para lo que midió (`tests/test_circuits*.py` y
  `tests/test_f8p1*.py`), pero **no** para la suite completa: este commit
  dejó `osciladores_verificacion.py` con un BOM (U+FEFF) al principio y seis
  pruebas de arquitectura que analizan el código con `ast`
  (`test_architecture.py` ×2, `test_e0_execution_trace.py`,
  `test_f8q6_f15_logic_analyzer.py`, `test_f8q7_certification.py` ×2)
  fallaban. El BOM se ha quitado y vuelven a pasar.
- La fila «RF y cristal» decía ✔ sin haber verificación independiente; pasa a
  ⏸ (ver la tabla del §1).
- Las tolerancias de la THD de las formas de relajación en las pruebas son
  absolutas: `0,03` (Schmitt, 555) y `0,01` (triangular). La diferencia de
  ≈ 1 punto entre FFT y serie del Schmitt cabe en ellas; no es una
  coincidencia exacta.

Detalle en `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.
