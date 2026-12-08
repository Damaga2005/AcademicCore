# Catálogo · Circuitos Analógicos (CA) · CA_EXTRA

Fecha: 2026-12-07 · Colección: CA_EXTRA (PLL, convertidores, ruido y estabilidad) · Subagente del proyecto AcademicCore (Circuits).

Fuentes, todas en `C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf\CA_EXTRA`:

| Documento | Contenido | Solución oficial |
|---|---|---|
| `pll_problemas_uc3m.pdf` | 4 problemas de PLL/sintetizadores (UC3M) | Sí, en `pll_solucion_uc3m.pdf` |
| `pll_solucion_uc3m.pdf` | Solución de los 4 problemas anteriores (H. Molina-Bulla, 2004) | — |
| `pll_unr.pdf` | Teoría de PLL con ejemplos resueltos (UNR, Miyara, 2005) | Ejemplos 1-4 intercalados |
| `convertidores_unr.pdf` | 3 problemas resueltos de conversión D/A y A/D (UNR, Salcedo Brull, 2006) | Sí, en el texto |
| `ruido_uva.pdf` | Cuestiones de ruido e interferencias con AO (UVa) | No |
| `ruido_unr.pdf` | 20 problemas de ruido (UNR, Miyara, 2000) | No |
| `estabilidad_unr.pdf` | Un problema resuelto de estabilidad realimentada (UNR, Miyara, 2009) | Sí, en el texto |

## Cómo se invoca el motor

Solo se usan calculadoras públicas del dominio:

```python
from academic_core.domain.circuits.circuits.sistemas_an import calc_pll
from academic_core.domain.circuits.circuits.calc_analogico import calc_adc
```

Convenciones declaradas de esta colección:

- `calc_pll(kd, ko, tau, n, theta_max, simula, detector)` toma `Kd` en V/rad y `Ko` en rad/s/V (`Kv = Kd·Ko`, en 1/s) y `tau = RC` en s (filtro de retardo `F = 1/(1+sτ)`). Cuando la fuente da **solo el producto** `KD·KOSC·A` se pasa `kd="1"` y `ko=<producto>`: cualquier reparto da el mismo `Kv` y solo se comparan magnitudes que dependen del producto.
- `calc_pll` devuelve `wn` y `hold` en rad/s y `fn` y `hold_Hz` en Hz.
- `calc_adc(n, vfs, sinad, fin)` toma `Vfs` en V (fondo de escala de la señal) y `fin` en Hz.
- Ningún caso de esta colección es una topología de circuito que se resuelva por MNA: son lazos PLL, especificaciones de convertidores y un diseño de compensación. Por eso `redes/` no contiene netlists (ver `redes/LEEME.md`).

## Casos

### CA-EXTRA-01
- Fuente: `pll_problemas_uc3m.pdf`, pág. 1-3, Ejercicio 1
- Enunciado: Diseño de un sintetizador de 198 a 200 MHz en pasos de 10 Hz, comparando tres esquemas (lazo simple, lazo híbrido y síntesis indirecta con contador programable). Se pide la frecuencia de salida en función de los parámetros, valores de M, N y fL y el tiempo de transición.
- Datos: rango 198-200 MHz; paso 10 Hz. Esquema b: fr = 10^4 Hz, P = 1000, Q = 2. Esquema c: fr = 10^6 Hz, P = 189, Q = 27, M constante, contador programable de 1.9 a 2.0 MHz en pasos de 10 Hz.
- Se pide: 1) expresión de fo; 2) valores de M, N y fL; 3) tiempo de respuesta de cada esquema.
- Respuesta oficial (solución UC3M): a) fv = N·fr con N ∈ [198·10^5, 200·10^5]; b) f0 = (M + N/P)·fr + (1/(P·Q) + 1)·fL con M ∈ [1, 201], N ∈ [1, 1000], fL = 197 891 044,478 Hz; c) f0 = (N/M + P − P/Q)·fr − fd con M = 10, N ∈ [150, 169]; 3) Tsetup = 25/fr: a) 2,5 s, b) 2,5 ms, c) 25 µs.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: `calc_pll` modela un lazo de segundo orden con filtro RC; no modela divisores, mezcladores, contadores programables ni el tiempo de transición de un sintetizador.

### CA-EXTRA-02
- Fuente: `pll_problemas_uc3m.pdf`, pág. 3-4, Ejercicio 2
- Enunciado: Sintetizador para las bandas 887,5-912,5 MHz y 1787,4-1812,4 MHz con 125 canales por banda (el enunciado imprime «200 MHz» de separación; la solución usa 200 kHz: errata). Se pide la expresión de Laplace θo,1(s), demostrar fo,1 = N1·f1 + N2·f2, proponer N1, N2, f1, f2 y valores de los filtros.
- Datos: esquema de dos PLL con mezclador y filtro paso bajo ideal (figura 1); filtros de lazo de tipo 2, orden 2, F_i(s) = (1 + s·τ2,i)/(s·τ1,i); ζ = 0,7; margen de pull-out Δf = 1,8·(1+ξ)·fn.
- Se pide: a) θo,1(s) = f(θ1, θ2, N1, N2, s); b) fo,1 en régimen; c) N1, N2, f1, f2; d) τ1, τ2 de los filtros.
- Respuesta oficial: a) θo,1 = HPLL1(s)·θ1 + HPLL1(s)·HPLL2(s)·θ2; b) fo,1 = N1·f1 + N2·f2; c) f2 = 200 kHz, N1 ∈ [1, 2], f1 = 887,3 MHz, N2 ∈ [1, 189]; d) fn2 = 65,3594 kHz, ωn2 = 410,6657 krad/s, τ2,2 = 3,409099·10⁻⁶ s, τ1,2 = 788,4991·10⁻⁹ s (con K2 = 25,13274·10⁶ supuesto).
- Netlist (transcrito): no aplica (esquema de bloques).
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: PLL doble con mezcladores y filtros polo-cero; `calc_pll` es un lazo único de segundo orden con filtro RC y no calcula la síntesis de filtros.

### CA-EXTRA-03
- Fuente: `pll_problemas_uc3m.pdf`, pág. 4, Ejercicio 3
- Enunciado: PLL sintetizador con detector Kd [V/rad], filtro F(s), VCO de constante Kv [Hz/V] y divisor N. Se pide deducir H_PLL(s) = φv(s)/φr(s), componer el divisor para generar 30-40 MHz en pasos de 500 kHz con fr = 100 kHz y divisores programables hasta 10 MHz, y repetir con pasos de 100 kHz con un único divisor.
- Datos: fr = 100 kHz; divisores programables ≤ 10 MHz; salida 30-40 MHz.
- Se pide: H_PLL(s), composición del divisor y viabilidad de 100 kHz.
- Respuesta oficial: H_PLL(s) = K·F(s)/(s + K/(N·M)·F(s)), K = 2π·Kd·Kv; b) N = 5, M ∈ [60, 80]; c) no es posible: para pasos de 100 kHz haría falta N = 1 y el divisor programable recibiría 30 MHz, por encima de sus 10 MHz.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: `calc_pll` no modela la cadena de división (doble divisor N·M) ni el límite de frecuencia de entrada del contador.

### CA-EXTRA-04
- Fuente: `pll_problemas_uc3m.pdf`, pág. 5, Ejercicio 4 (apartados 4-6 del PDF)
- Enunciado: VCO de 400 a 440 MHz con 0-5 V, detector Kd = 500 mV/rad, filtro PI activo F(s) = (1 + s·τ2)/(s·τ1) y divisor de doble módulo ÷40/41 hasta 600 MHz. Se pide dibujar el sintetizador de doble módulo, asignar referencia y divisores para canales de 25 kHz y determinar τ1 y τ2 para 420 MHz con ωn = 800 rad/s y ζ = 1.
- Datos: VCO 400-440 MHz, 0-5 V; Kd = 0,5 V/rad; ÷40/41; ωn = 800 rad/s; ζ = 1.
- Se pide: esquema, fr y divisores, τ1 y τ2.
- Respuesta oficial: fr = 25 kHz, A ∈ [1, 10], N0 ∈ [1598, 1759]; K = 25,13274·10⁶ 1/s, NT = 16800, τ1 = 233,7495·10⁻³ s, τ2 = 250·10⁻³ s.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: diseño inverso (τ a partir de ωn y ζ) con filtro PI; `calc_pll` solo hace el análisis directo con filtro RC. Observación sobre la fuente: al sustituir los valores oficiales en las propias fórmulas del documento (ωn = √(K/(NT·τ1))) se obtienen 80 rad/s, no 800 (τ1 = 2,3375 ms y τ2 = 2,5 ms); parece una errata de factor 100 de la solución impresa. No se usa para comparar con el motor.

### CA-EXTRA-05
- Fuente: `pll_unr.pdf`, §3.2 (ejemplo de diseño del filtro), pág. 8-9
- Enunciado: Para una señal de 10 kHz modulada entre 9 y 11 kHz a 100 Hz se elige fn = 500 Hz y fRC = 250 Hz, de donde KOSC·KD·A = 2π×1000 Hz. Determinar el amortiguamiento resultante.
- Datos: fn = 500 Hz; fRC = 250 Hz; KOSC·KD·A = 2π·1000 1/s.
- Se pide: ζ (y fn) del lazo.
- Respuesta oficial: ξ = 0,25.
- Netlist (transcrito): no aplica.
- Llamada al motor: `calc_pll(kd="1", ko="6283.185307179586", tau="0.0006366197723675814", n="1", simula=True, detector="triangular")`
- Respuesta del motor: fn = 499,9999999999999587 Hz; ζ = 0,2499999999999999983 (sello «verificado»: RK4 del lazo y rampa de frecuencia).
- Tolerancia: 1e-9 relativo (fórmula cerrada; ambas entradas son el mismo cociente ωn = √(K/τ), ζ = ½√(1/(Kτ))).
- Estado: **coincide**
- Motivo/nota: la convención Kd = 1 V/rad solo reparte el producto dado; fn y ζ dependen solo de K = Kd·Ko y de τ.

### CA-EXTRA-06
- Fuente: `pll_unr.pdf`, EJEMPLO 1, pág. 13-14
- Enunciado: PLL integrado LM565 (±6 V) a 10 kHz con KOSC·KD·A = 28200 1/s. Seleccionar los componentes del filtro para ωPLL = 500 1/s con respuesta máximamente plana.
- Datos: K = 28200 1/s; ωPLL = 500 1/s; filtro con un polo y un cero.
- Se pide: R1, R2 y C.
- Respuesta oficial: R2·C = 2,79 ms; R1·C = 110 ms; con C = 1 µF, R1 = 110 kΩ y R2 = 2,80 kΩ.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: `calc_pll` solo acepta el filtro RC de retardo F = 1/(1+sτ); el ejemplo usa el filtro polo-cero F = (1+sτ2)/(sτ1) y pide sintetizar sus componentes.

### CA-EXTRA-07
- Fuente: `pll_unr.pdf`, EJEMPLO 2, pág. 15-16
- Enunciado: Para el PLL del ejemplo anterior, determinar el rango de seguimiento y el rango de captura.
- Datos: K = 28200 1/s; detector OR-exclusivo (θmax = π/2); F(jω) con mínimo R2/(R1+R2) = 0,0248.
- Se pide: rango de enganche (seguimiento) y rango de captura.
- Respuesta oficial: seguimiento |ωi − 2π·10 kHz| ≤ π/2·28200 = 44296 1/s, es decir 7050 Hz; captura ≥ 174,8 Hz (aproximada) o 183 Hz (numérica exacta).
- Netlist (transcrito): no aplica.
- Llamada al motor: `calc_pll(kd="1", ko="28200", tau="1e-3", n="1", theta_max="1.5707963267948966", simula=True, detector="triangular")`
- Respuesta del motor: hold = 44296,4564156160841200 rad/s; hold_Hz = 7049,9999999999999137 Hz (sello «verificado»). No se obtiene el rango de captura.
- Tolerancia: 1e-9 relativo para hold (fórmula cerrada hold = Kv·θmax; τ no interviene y se pasa 1 ms declarado).
- Estado: **parcial**
- Motivo/nota: el rango de seguimiento coincide; el rango de captura (más restrictivo, con |F(jω)|) no lo produce el motor.

### CA-EXTRA-08
- Fuente: `convertidores_unr.pdf`, Problema 1, pág. 3-5
- Enunciado: Diseñar un conversor D/A de 0 a 5 V con resolución de 10 mV y exactitud de 0,5 %.
- Datos: salida 0-5 V; resolución 10 mV; exactitud 0,5 %.
- Se pide: número de bits, referencia y circuito.
- Respuesta oficial: 9 bits (resolución 0,195 %); Vref = 5/(1 − 2⁻⁹) = 5,00978 V; corrección de escala y offset con ajustes.
- Netlist (transcrito): no aplica (diseño de circuito D/A completo).
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: `calc_dac`/`calc_adc` parten de N y Vref dados; no hay calculadora de diseño inverso (N a partir de resolución y exactitud, Vref a partir del fondo de escala).

### CA-EXTRA-09
- Fuente: `convertidores_unr.pdf`, Problema 2, pág. 7-8
- Enunciado: Diseñar un amplificador de ganancia controlada digitalmente entre 0 y 10, con resolución de 0,5 % y error de linealidad menor que 0,25 %, usando un DAC multiplicativo.
- Datos: ganancia 0-10; resolución 0,5 %; linealidad < 0,25 %.
- Se pide: número de bits y esquema.
- Respuesta oficial: n ≥ 8 (resolución 0,39 %); Av = 10·D/2ⁿ; DAC0830 y corrección del error de fondo de escala.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: no hay calculadora de resolución-ganancia; `calc_dac` calcula la salida del DAC para N y código dados, no el diseño del atenuador amplificado.

### CA-EXTRA-10
- Fuente: `convertidores_unr.pdf`, Problema 3, pág. 9-10
- Enunciado: Diseñar un conversor A/D para una señal de 0 a 10 V, ancho de banda 1 kHz y resolución de 12 bits, con ruido fuera de banda de 1 mV; elegir arquitectura, referencia, muestreo y reloj.
- Datos: entrada 0-10 V; AB = 1 kHz; 12 bits; ruido fuera de banda 1 mV.
- Se pide: Vref, LSB, fs y fclock para un SAR.
- Respuesta oficial: Vref = 10/(1 − 2⁻¹²) = 10,002442 V; LSB = 10 V/(2¹² − 1) = 2,442 mV; fs ≥ 2 kHz (se adopta 2,205 kHz, sin filtro anti-alias porque el ruido < ½ LSB); fclock > 12·fs = 26,46 kHz.
- Netlist (transcrito): no aplica.
- Llamada al motor: `calc_adc(n="12", vfs="10 V", fin="1 kHz")`
- Respuesta del motor: LSB = 0,00244140625 V; SQNR = 74,00 dB; fs_min = 2000 Hz (sello «verificado»).
- Tolerancia: 1 % porque la fuente redondea el LSB a 2,442 mV y usa FSR = 2ᴺ − 1 mientras el motor usa Vfs/2ᴺ (diferencia esperada 0,024 %).
- Estado: **parcial**
- Motivo/nota: LSB (2,4414 mV ≈ 2,442 mV) y fs mínima (2 kHz) coinciden; Vref = 10,002442 V y fclock > 26,46 kHz no los produce el motor.

### CA-EXTRA-11
- Fuente: `ruido_uva.pdf`, pág. 1, Problema 1
- Enunciado: Amplificador inversor (R1 = 1 kΩ, R2 = 10 kΩ, C2 = 10 pF) que amplifica un sensor Vs. Comparar la tensión rms de ruido térmico de R1 y R2 en los casos (a) AO ideal y (b) AO real (A0 = 10⁵, polo dominante fo = 10 Hz), dar la expresión genérica y sustituir al final. T = 25 °C, NEB = 1,57·fo, kB = 1,38·10⁻²³ J/K.
- Datos: R1, R2, C2, T, A0, fo.
- Se pide: expresión y valor rms de ruido.
- Respuesta oficial: no consta en el documento (cuestionario sin solución).
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **excluido**
- Motivo/nota: sin respuesta oficial que contrastar.

### CA-EXTRA-12
- Fuente: `ruido_unr.pdf`, Problema 1, pág. 2
- Enunciado: Medición del ruido en² de un FET con dos filtros pasabanda de corte abrupto: [100 Hz, 1 kHz] → Vno = 61 µV; [100 Hz, 10 kHz] → Vno = 163,5 µV. Bosquejar en² indicando valores característicos.
- Datos: los dos pares (banda, Vno).
- Se pide: gráfica de en².
- Respuesta oficial: no consta (práctica de problemas sin solución).
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **excluido**
- Motivo/nota: sin respuesta oficial; además la gráfica es una salida visual.

### CA-EXTRA-13
- Fuente: `ruido_unr.pdf`, Problema 6, pág. 3
- Enunciado: Un amplificador tiene factor de ruido F = 5. Calcular (S/N) a la salida si la fuente tiene temperatura de ruido 325 K y su impedancia es el doble de aquella para la que se especificó F ((S/N)i = 40 dB, la desadaptación no altera las polarizaciones).
- Datos: F = 5; Ts = 325 K; Rs = 2·Rs,0; (S/N)i = 40 dB.
- Se pide: (S/N)o.
- Respuesta oficial: no consta.
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **excluido**
- Motivo/nota: sin respuesta oficial.

### CA-EXTRA-14
- Fuente: `estabilidad_unr.pdf`, pág. 3-6
- Enunciado: Amplificador con 3 polos en 1, 2 y 10 MHz y ganancia ajustable de 0 a 1000 con potenciómetro. Se desea realimentarlo para ganancia en continua de 20 y polos con igual parte real, estando los polos complejos a 45° del semieje real negativo. Se pide el diseño de la red de realimentación β(s) = β0(1 + T·s).
- Datos: polos 2π·1, 2π·2 y 2π·10 Mrad/s; ganancia 0-1000; ζ equivalente de los polos objetivo = 1/√2.
- Se pide: β0, T, a0 y componentes de la red.
- Respuesta oficial: a0 = 162,3655; β0 = 0,0438; T = 0,9417 µs; R2 = 22,81 Ω; C2 = 4,13 nF; r = 4,33·2π·10⁶ rad/s (polos −r y −r(1 ± j)).
- Netlist (transcrito): no aplica.
- Llamada al motor: ninguna.
- Respuesta del motor: no se ejecuta.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: `solve_estabilidad` analiza en sentido directo una T(s) dada (Routh, márgenes, LGR, escalón), pero el ejercicio es de síntesis: ubicar polos diseñando β(s), y eso no está en el motor. Además los valores oficiales impresos están redondeados e internamente inconsistentes (T = 0,9417 µs frente a R2·C2 = 94 ns), así que una comprobación directa de polos con ellos no sería una comparación fiable (se falla cerrado y no se ejecuta).
