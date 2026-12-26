# Manual Técnico y Guía de Auditoría: Laboratorio de Señales y Sistemas (SIGNALS_LAB)

> **En la app nueva (QML, rama `ui/qml-base`, 2026-12-26), punto UI-10:** nueve pantallas. Lo que hace cada una y sus límites, en [`PENDIENTES_MOTOR_REDISENO_UI.md`](../roadmap/PENDIENTES_MOTOR_REDISENO_UI.md); lo hecho, a medias y pendiente, en [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md), § 5. Que haya pantalla no certifica nada de este laboratorio.
>
> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Los recuentos de pruebas citados abajo son históricos. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

> Ver matriz de cobertura: [`SIGNALS_COVERAGE_MATRIX.md`](SIGNALS_COVERAGE_MATRIX.md).
> **Estado**: núcleo SST y bloque TRS 230918 implementados y verificados (rama vigente `claude/modest-heisenberg-2ash32`; matriz trazable en `SIGNALS_COVERAGE_MATRIX.md`, gate global en CI).
> **Rama oficial**: `main` (el desarrollo histórico ocurrió en `claude/signals-lab`; `docs/testing/CI.md` fija `main` como única línea canónica).  
> **Suite de pruebas** (2026-12-23, local, sin CI): 4294 tests de `tests/test_signals*.py` y `test_architecture.py`, 0 fallos, 9 omitidos o con fallo esperado; las cifras 520, 186 (2026-10-23) y 127 (2026-10-16) citadas más abajo son snapshots históricos fechados.
> **Renderers (2026-12-19)**: auditoría por renderer, consumidores SVG (Qt, Chromium, Cairo) y límites en [`SIGNALS_RENDERER_AUDIT.md`](SIGNALS_RENDERER_AUDIT.md). SIG-GAP-01 y SIG-GAP-02 están verificados en los casos nombrados, con residuales explícitos: la CI está bloqueada por facturación, solo se ha probado Orca (texto, sin audio) y faltan casos oficiales de la regla 11 para varias gráficas. Cada gráfica tiene en su menú contextual, también accesible por teclado, «Exportar SVG…», «Exportar PNG…», «Exportar CSV…» y «Tabla de valores…». El menú también se abre con Shift+F10. Las curvas XY admiten zoom y desplazamiento en x y en y (teclado y rueda) y cursores A/B; el espectrograma, zoom en f. Las demás gráficas tienen lupa (+/−/0, flechas) y cursores de datos A/B. Todos los controles alcanzables con Tab tienen nombre accesible. La PSD y el espectrograma de la pestaña 5 comparten el eje de frecuencia. La pestaña 3 incluye la convolución animada; la 1, el barrido de f_m; la 2, F sobre el círculo unidad; y la 13, las regiones P_FA/P_D. Los SVG se han probado en Qt, Chromium, Cairo, Inkscape, librsvg, Firefox, WebKit, PDF, pdfLaTeX y en la ruta de impresión CUPS con impresora virtual. Cada gráfica §19 nueva tiene al menos un caso oficial de la regla 11 resuelto por el motor (ES-143a, ES-172..178). El 2026-12-19 la suite local daba 1897 tests (cifra histórica).
> **Referencia académica**: Asignaturas *Senyals i Sistemes* (230913), *Tractament del Senyal* (230918), Grado en Ingeniería Electrónica / Telecomunicaciones, Universitat Politècnica de Catalunya (UPC - ETSETB / EEBE).  
> **Especificación maestra**: [`docs/labs/SIGNALS_LAB.md`](SIGNALS_LAB.md) (Decisiones D1 a D24 aprobadas).
> **Auditoría técnica completa**: [`docs/labs/SIGNALS_LAB_AUDIT_2026-12-11.md`](SIGNALS_LAB_AUDIT_2026-12-11.md).

---

## Auditoría documental 2026-12-11

La especificación maestra §§34–41 reconcilia código, continuaciones UPC y fronteras entre Señales, TRS 230918, Comunicaciones, Circuitos y Aerospace. Las cifras de pruebas anteriores a esta rama (186 en 2026-10-23, 127 en 2026-10-16) son snapshots históricos fechados; el cierre de aquella rama ejecutó 373 (hoy, 4294). La UI actual tiene 17 pestañas (catálogo canónico: `SIGNALS_UI_TABS.md`); los nombres internos de transmisión no deben confundirse con la asignatura oficial TRS (Tractament del Senyal).

## 1. Principios Arquitectónicos y Reglas de Implementación

Para auditar y revisar este laboratorio de forma rigurosa, se deben considerar los siguientes principios innegociables bajo los cuales se ha construido todo el código:

1. **Los exámenes son pruebas de aceptación (benchmarks), nunca el motor en sí mismo:**
   - No existe ningún catálogo de preguntas memorizadas ni respuestas *hardcodeadas*.
   - Los algoritmos resuelven familias matemáticas generales y arbitrarias de forma determinista.
   - Un cambio en los parámetros, orden o números produce el resultado matemáticamente exacto de forma independiente de los documentos originales.

2. **Núcleo numérico en Python puro (Numerical Backend Adapter):**
   - El entorno base no requiere NumPy ni SciPy (la única dependencia obligatoria del paquete es PySide6). Los módulos simbólicos y de extremos de DTFT usan además SymPy.
   - Toda la algoritmia matemática pesada (FFT Cooley-Tukey radix-2, IDFT, algoritmo de Durand-Kerner para raíces complejas en plano Z/S, convolución polinómica, ventanas con función Bessel modificada $I_0$, transformación bilineal con predistorsión $\Omega = \tan(\pi F)$, Media Aritmético-Geométrica (AGM) para integrales elípticas de filtros Cauer, algoritmo de Goertzel y promediado de Welch) está implementada en Python estándar puro en `domain/signals/`.
   - Si NumPy está instalado en el entorno, `BackendAdapter` lo detecta de forma transparente para aceleración vectorial, pero las pruebas registradas en `SIGNALS_LAB.md` pasan en pure-Python en la medición local de 2026-10-23 (186 pruebas; el "100% de 91" es un snapshot de 2026-10-16, no un recuento vigente).

3. **Ramas de trabajo:**
   - El desarrollo se realiza en una rama aparte de `main` (hoy `claude/modest-heisenberg-2ash32`; antes `signals/lab-complete` y `claude/signals-lab`).

4. **Sistema de pruebas en tres niveles:**
   - **Nivel A — Pruebas Unitarias Aisladas** (`test_signals_domain_core.py`, 11 tests): validación de modelos de señal, ejes temporales/muestrales, generadores básicos y operaciones matemáticas elementales.
   - **Nivel B — Pruebas de Generalización e Inversión Paramétrica** (`test_signals_inverse_read_and_lti.py`, 10 tests; `test_signals_multirate_quantize_stft.py`, 8 tests; `test_signals_transfer_function_and_ui.py`, 8 tests; `test_signals_service.py`, 6 tests): comprobación de inversión espectral con parámetros libres, descomposición de fracciones parciales `residuez`, clasificación FIR Tipos I-IV, STFT, remuestreo racional y cuantización uniforme.
   - **Nivel C — Casos representativos de exámenes oficiales** (`test_signals_exam_acceptance.py`, 24 casos `ES-01` a `ES-24`; `test_signals_exam_practice_cases.py`, casos `ES-25` a `ES-40` reescritos con la regla 11 el 2026-12-20 —antes en `test_signals_calculators_dtmf_welch.py`, que conserva las 8 pruebas auxiliares DTMF/Welch/calculadoras—; estado por caso en `SIGNALS_ES_CASE_CATALOGUE.md`): mezcla llamadas al motor con comprobaciones analíticas directas. No todos los casos son end-to-end del motor; la auditoría `SIGNALS_TRACEABILITY_AUDIT.md` identifica esa distinción. Los 40 casos proceden de 33 exámenes oficiales digitalizados (11 Primer Parcial, 10 Segundo Parcial, 12 Finales; 265 páginas y >271.000 caracteres de texto técnico analizado).

---

## 2. Inventario Exhaustivo Módulo por Módulo (`domain/signals/`)

A continuación se describen 25 de los 97 módulos de `src/academic_core/domain/signals/` (el núcleo inicial). No es un inventario completo: el catálogo de todas las funciones públicas, generado desde el código, está en [`SIGNALS_FUNCTION_INVENTORY.md`](SIGNALS_FUNCTION_INVENTORY.md). Las firmas listan los nombres de los parámetros, sin valores por defecto.

### 2.1 `model.py` — Estructuras Fundamentales de Señal y Eje
- **`SignalKind(str, Enum)`**: Tipos canónicos de señal:
  - `ANALOG_MODEL`: Señal analógica continua modelada mediante muestreo ultra-denso.
  - `DIGITAL`: Señal discreta muestreada en instantes discretos de tiempo o enteros $n$.
- **`Axis(dataclass)`**: Eje de coordenadas uniforme definido por `origin` (origen flotante), `step` (paso $\Delta t$ o $1.0$), `count` (número total de muestras) y `unit` (`"s"` o `"samples"`). Métodos: `points()` (generador de coordenadas), `start`, `end`, `index_of(coord)`.
- **`Signal(dataclass)`**: Modelo inmutable de señal. Campos: `kind`, `axis`, `values` (tupla inmutable de amplitudes), `fm` (frecuencia de muestreo en Hz opcional), `unit` (unidad física, ej. `"V"`), `name` (identificador simbólico). Métodos: `duration`, `value_at(coord)`, `at_index(idx)`.

### 2.2 `backend.py` — Adaptador Numérico Desacoplado
- **`BackendAdapter`**: Clase adaptadora unificada. Métodos:
  - `as_array(data, dtype)`: Convierte secuencia a array nativo o lista.
  - `zeros(count, dtype)`: Asigna buffer de ceros.
  - `ones(count, dtype)`: Asigna buffer de unos.
  - `arange(start, stop, step)`: Rango flotante determinista.
  - `convolve_poly(a, b)`: Convolución directa de polinomios o secuencias finitas.
  - `fft(x, n)`: Transformada Rápida de Fourier. Utiliza Cooley-Tukey Radix-2 si $n$ es potencia de dos; DFT directa en caso contrario (o `numpy.fft.fft` si NumPy está presente).
  - `ifft(X, n)`: Transformada Rápida Inversa de Fourier con escalado $1/N$.
  - `angle(z_seq)`: Fase de secuencia compleja $\arg(z) \in (-\pi, \pi]$.
  - `unwrap(phases, discont)`: Desenvolvimiento continuo de fase eliminando saltos de $2\pi$.
- **`backend`**: Instancia singleton global del adaptador numérico.

### 2.3 `library.py` — Biblioteca Canónica de Formas de Onda
Generadores analíticos parametrizados:
- `unit_step_t(t0, dt, t_start, t_end)` / `unit_step_n(n0, start, count)`: Escalón unitario continuo $A \cdot u(t - t_0)$ y discreto $A \cdot u[n - n_0]$.
- `delta_t(t0, dt, t_start, t_end)` / `delta_n(n0, start, count)`: Impulso de Dirac analógico ponderado por área $A/\Delta t$ y delta de Kronecker discreta $A \cdot \delta[n - n_0]$.
- `rect_pulse_t(A, t0, T, dt, t_start, t_end)` / `pulse_pL(L, n0, padding_left, padding_right)`: Pulso rectangular continuo $\Pi((t - t_0)/T)$ y pulso rectangular discreto $p_L[n - n_0]$.
- `tri_pulse_t(A, t0, T, dt, t_start, t_end)`: Pulso triangular continuo $\Lambda((t - t_0)/T)$.
- `sinc_t(A, t0, T, dt, t_start, t_end)`: Pulso sinc normalizado continuo $A \cdot \frac{\sin(\pi x)}{\pi x}$ con $x = (t - t_0)/T$ y $\text{sinc}(0) = 1.0$.
- `exponential_t(A, tau, dt, t_start, t_end)` / `exponential_n(a, n0, start, count, bilateral)`: Exponencial causal continua $A e^{-t/\tau} u(t)$ y discreta $A a^n u[n]$.
- `cosine_t` / `cosine_n` / `sine_t` / `sine_n`: Senoides continuas y discretas parametrizadas por amplitud $A$, frecuencia ordinaria ($f_0$ o $F_0 = f_0/f_m$), fase inicial y offset.
- `tooth_n(L, n0, padding_left, padding_right)`: Pulso en diente descendente $1 - (n-n_0)/L$ sobre $L$ muestras (práctica P2).
- `sample_signal(signal, fm, t_start, t_end)`: Muestreador ideal que convierte una `SignalKind.ANALOG_MODEL` en `SignalKind.DIGITAL`.

### 2.4 `conv.py` — Utilidades Espectrales y Límites de Convolución
- Conversiones de escala de frecuencia: `f_to_F(f_hz, fm_hz)`, `F_to_f(F, fm_hz)`, `F_to_k(F, N)`, `k_to_F(k, N)`, `k_to_f(k, N, fm_hz)`.
- Conversiones logarítmicas: `mag_to_db(mag, href)`, `db_to_mag(db, href)`, `power_to_db(power, pref)`, `db_to_power(db, pref)`.
- Plegado espectral: `fold_frequency(F)` (reduce cualquier frecuencia normalizada $F$ al intervalo simétrico fundamental $[-0.5, 0.5]$), `apparent_frequency(f_hz, fm_hz)` (frecuencia aparente resultante tras aliasing de muestreo en $[0, f_m/2]$).
- Límites de soporte: `linear_conv_bounds(n_x_ini, L_x, n_h_ini, L_h)` devuelve `(n_ini, n_fin, longitud)` para convolución discreta. `analog_conv_bounds` para soporte continuo.

### 2.5 `conv_view.py` — Convolución Discreta y Regímenes Temporales
- **`linear_convolve_discrete(x, h)`**: Convolución lineal $z[n] = (x * y)[n]$ con cálculo exacto del nuevo eje muestral $n_{\text{ini}} = n_{1,\text{ini}} + n_{2,\text{ini}}$ y longitud $L_z = L_1 + L_2 - 1$.
- **`circular_convolve_discrete(x_vals, h_vals, N)`**: Convolución circular módulo $N$ $z[n] = (x \circledast_N y)[n]$ calculada por la suma directa módulo $N$; devuelve también la convolución lineal y las muestras solapadas.
- **`exponential_step_regimes(L, a, count)`**: Solución analítica con descomposición en regímenes temporales de la convolución canónica de examen $p_L[n] * (a^n u[n])$: régimen transitorio de subida ($0 \le n < L$) y régimen permanente de decaimiento ($n \ge L$).

### 2.6 `lti.py` — Sistemas LTI, Eco, Reverberación y Propiedades
- **`verify_discrete_system_properties(system_fn, test_len, seed)`**: Comprobación algorítmica de:
  - Linealidad (principio de superposición: $T\{a x_1 + b x_2\} == a T\{x_1\} + b T\{x_2\}$).
  - Invarianza temporal ($T\{x[n-n_0]\} == y[n-n_0]$).
  - Causalidad ($x_1[n] = x_2[n], \forall n \le n_0 \implies y_1[n] = y_2[n], \forall n \le n_0$).
  - Estabilidad BIBO (evaluación con entrada acotada).
- **`EchoFIR(a, L)`**: Modelo FIR de eco telefónico/acústico: $y[n] = x[n] + a \cdot x[n - L]$. Función de transferencia $H(z) = 1 + a z^{-L}$.
- **`ReverberatorIIR(a, L)`**: Modelo IIR de reverberación por realimentación: $y[n] = x[n] + a \cdot y[n - L]$. Función de transferencia $H(z) = \frac{1}{1 - a z^{-L}}$, con $L$ polos en $|p| = |a|^{1/L}$.
- **`make_inverse_canceler(a, L)`**: Síntesis del filtro inverso exacto $H_{\text{inv}}(z) = \frac{1}{1 + a z^{-L}}$ con verificación formal de estabilidad ($|a| < 1$).

### 2.7 `transfer_function.py` — Funciones de Transferencia en Planos Z y S, Residuos y Fourier
- **`find_polynomial_roots(coeffs)`**: Solucionador de raíces polinómicas complejas mediante el algoritmo determinista de Durand-Kerner (sin requerir NumPy/SciPy).
- **`TransferFunctionZ(b, a)`**: Función de transferencia discreta $H(z) = \frac{\sum b_k z^{-k}}{\sum a_k z^{-k}}$.
  - Polos y ceros calculados con precisión flotante.
  - Radio de convergencia ($\text{ROC}$) y veredicto formal de estabilidad ($|p_k| < 1, \forall k$).
  - Recursión exacta de la ecuación en diferencias: $y[n] = \frac{1}{a_0} \left( \sum b_k x[n-k] - \sum_{k \ge 1} a_k y[n-k] \right)$.
  - Respuestas impulsional $h[n]$ y al escalón $s[n]$.
  - Respuesta en frecuencia continua y diagrama de Bode (módulo lineal, módulo en dB y fase desenrollada).
  - `residues()`: Expansión en fracciones simples.
- **`residuez(b, a) -> ResidueZResult`**: Descomposición en fracciones simples para polos reales y pares complejos conjugados:
  $$H(z) = \sum_k \frac{r_k}{1 - p_k z^{-1}} + \sum_j d_j z^{-j}$$
  Genera la fórmula cerrada en texto matemático de $h[n]$ con escalones $u[n]$, osciladores amortiguados $2|r| |p|^n \cos(\theta n + \phi) u[n]$ y deltas de Dirac retardadas $\delta[n-j]$.
- **`TransferFunctionS(num, den)`**: Función de transferencia analógica continua $H(s) = \frac{N(s)}{D(s)}$.
  - Polos y ceros en el plano s.
  - Criterio de estabilidad de Hurwitz ($\text{Re}(p_k) < 0$).
  - Diagrama de Bode analógico evaluado en el eje imaginario $s = j\omega$.
- **`FourierSeriesAnalyzer(T0)`**: Análisis de series complejas de Fourier para señales periódicas:
  - Coeficientes armónicos complejos $c_k = \frac{1}{T_0} \int_{T_0} x(t) e^{-j k \omega_0 t} dt$ por integración de Simpson.
  - Potencia total por teorema de Parseval: $P = \sum |c_k|^2$.
  - Síntesis y reconstrucción truncada a $K$ armónicos.

### 2.8 `fir_design.py` — Diseño y Clasificación Estructural de Filtros FIR
- **`FIRLinearPhaseType(str, Enum)`**: Clasificación canónica:
  - `TYPE_I`: Simétrico, longitud $L$ impar (orden $M$ par). Apto para paso bajo, alto, banda y banda eliminada.
  - `TYPE_II`: Simétrico, longitud $L$ par (orden $M$ impar). Cero obligatorio en $\omega = \pi$ ($z = -1$). Nunca puede ser paso alto ni banda eliminada.
  - `TYPE_III`: Antisimétrico, longitud $L$ impar. Ceros obligatorios en $\omega = 0$ ($z = 1$) y $\omega = \pi$ ($z = -1$). Apto para diferenciadores y transformadores de Hilbert.
  - `TYPE_IV`: Antisimétrico, longitud $L$ par. Cero obligatorio en $\omega = 0$ ($z = 1$). Apto para paso alto y diferenciadores.
- **`classify_fir_linear_phase(h) -> FIRLinearPhaseReport`**: Detección automática de simetría (par/impar), retardo de grupo exacto $\tau = M/2$, ceros obligatorios y restricciones de diseño de filtrado.
- **`estimate_firpm_order(template)`**: Estimación analítica del orden mínimo de Parks-McClellan mediante la fórmula de Bellanger / Herrmann-Rabiner-Chan:
  $$M \approx \frac{-10 \log_{10}(\delta_p \delta_a) - 13}{14.6 \cdot \Delta F} - 1$$
- **`design_fir_window(cutoff_F, L, window_kind, filter_type, beta)`**: Síntesis FIR mediante truncamiento de respuesta ideal sinc enventanada con fase lineal causal.
- **`design_fir_frequency_sampling(cutoff_F, N, filter_type)`**: Síntesis FIR mediante muestreo en frecuencia IDFT con fase lineal simétrica.

### 2.9 `iir_design.py` — Diseño IIR, Prototipos y Ecuación del Grado Elíptica
- **`IIRFamily(str, Enum)`**: Familias `BUTTERWORTH`, `CHEBYSHEV_I`, `CHEBYSHEV_II`, `CAUER_ELLIPTIC`.
- **`estimate_butterworth_order(template)`**: Orden analítico:
  $$M = \left\lceil \frac{\log_{10}\left( \frac{10^{\alpha_a/10} - 1}{10^{\alpha_p/10} - 1} \right)}{2 \log_{10}(\Omega_a / \Omega_p)} \right\rceil$$
- **`estimate_chebyshev1_order(template)`**: Orden analítico basado en $\text{arccosh}$.
- **`_elliptic_k(k)`**: Cálculo determinista de la integral elíptica completa de primera especie $K(k)$ mediante Media Aritmético-Geométrica (AGM), con convergencia cuadrática en $< 10$ iteraciones.
- **`estimate_cauer_order(template)`**: Orden mínimo exacto de filtros Cauer / Elípticos mediante la ecuación del grado completa:
  $$M = \left\lceil \frac{K(k) \cdot K(k_1')}{K(k') \cdot K(k_1)} \right\rceil$$
- **`design_butterworth_iir(template)`**: Síntesis analítica completa en el plano s, mapeo bilineal $z = \frac{1 + s}{1 - s}$ con predistorsión $\Omega = \tan(\pi F)$ y descomposición en cascada de Secciones de Segundo Orden (`SOSSection`).
- **`sv_iir_d2(x, b, a)`**: Algoritmo canónico en Forma Directa II de Sisco Vallverdú con registros de estado compartidos.

### 2.10 `windows.py` — Catálogo de Ventanas Temporales
- **`WindowKind(str, Enum)`**: `RECTANGULAR`, `TRIANGULAR` (Bartlett), `HANN`, `HAMMING`, `BLACKMAN`, `KAISER`.
- **`bessel_i0(x)`**: Evaluación analítica de la función de Bessel modificada de primera especie y orden cero $I_0(x)$ para la ventana Kaiser.
- **`get_window_samples(kind, L, symmetric, beta)`**: Generación de coeficientes temporales normalizados centrados o causales.
- **`analyze_window(kind, L, symmetric, beta) -> WindowSpec`**: Cálculo de parámetros analíticos de la ventana: atenuación del primer lóbulo secundario en dB, factor de ancho de lóbulo principal, ganancia coherente $\frac{1}{L} \sum w_n$ y ancho de banda equivalente de ruido ($\text{ENBW} = L \frac{\sum w^2}{(\sum w)^2}$).

### 2.11 `sampling.py` — Muestreo, Aliasing y Reconstrucción
- **`ReconstructorKind(str, Enum)`**: `IDEAL_SINC` (reconstructor de Whittaker-Shannon), `ZERO_ORDER_HOLD` (retenedor de orden cero $\text{ZOH}$), `LINEAR_TRIANGULAR` (interpolador lineal triangular).
- **`evaluate_sampling_nyquist(signal_frequencies, fm_hz) -> SamplingVerdict`**: Evaluación del criterio de Nyquist ($f_m > 2 f_{\max}$), detección de aliasing y cálculo de las frecuencias aparentes plegadas en $[0, f_m/2]$.
- **`reconstruct_continuous(discrete_signal, reconstructor, dt_fine, t_start, t_end)`**: Reconstrucción analítica continua en cualquier cuadrícula temporal $t$.

### 2.12 `spectrum.py` — Análisis Espectral Directo
- **`sv_trf(x, F_grid, n_indices)`**: Evaluación vectorial exacta de la Transformada de Fourier de Tiempo Discreto (DTFT) en una malla arbitraria de frecuencias $F$:
  $$X(F) = \sum_{m=1}^{L_x} x[m] e^{-j 2\pi n[m] F}$$
- **`dft_matrix(N)`**: Generación de la matriz ortogonal de Fourier de $N \times N$.
- **`compute_spectrum(signal, N, shift_zero_to_center) -> SpectrumResult`**: Espectro DFT/FFT con cálculo simultáneo de frecuencias normalizadas $F \in [0, 1)$, frecuencias ordinarias $f$ en Hz, magnitudes lineales, magnitudes en dB respecto al máximo y fases desenrolladas. Método `find_peaks` para detección de armónicos.

### 2.13 `spectral_read.py` — Inferencia Inversa de Espectros de Examen (P1/P2/Final)
- **`solve_inverse_spectrum(N, peaks, nulls, sidelobes, fm, window_hint, L_hint, null_order, triangular_length_offset) -> InverseReadingResult`**:
  - Resuelve el problema inverso clásico de examen: a partir de las lecturas visuales de picos $|X[k_p]|$ y posición del primer cero $\Delta k_{\text{null}}$, deduce:
    1. Familia de la ventana utilizada (Rectangular si lóbulo $\approx -13\text{ dB}$, Triangular si $\approx -26.5\text{ dB}$, Hann si $\approx -31.5\text{ dB}$, Hamming si $\approx -43\text{ dB}$, Blackman si $\approx -58\text{ dB}$).
    2. Longitud temporal de la ventana $L \approx \frac{\text{factor} \cdot N}{\Delta k_{\text{null}}}$.
    3. Frecuencias exactas en Hz de cada tono puro componente $f_i = k_i \frac{f_m}{N}$.
    4. Amplitudes reales de los tonos $A_i = \frac{2 |X[k_i]|}{\sum w_n}$.

### 2.14 `spectral_model.py` — Núcleo de Dirichlet y Fuga Espectral
- **`dirichlet_kernel(F, L)`**: Núcleo periódico exacto de Dirichlet:
  $$D_L(F) = \frac{\sin(\pi L F)}{\sin(\pi F)}$$
- **`evaluate_windowed_sinusoids_dtft`** / **`evaluate_windowed_sinusoids_dft`**: Evaluación continua y discreta exacta de tonos sinusoides enventanados modelando fuga espectral (*spectral leakage*) y escalonamiento espectral (*scalloping loss*).

### 2.15 `matched.py` — Filtro Adaptado, Correlación y Telemetría Radar
- **`auto_correlation(x)`** / **`cross_correlation(x, y)`**: Correlación discreta $x * y^*(-n)$ calculada como convolución con la señal reflejada y conjugada. El valor central de la autocorrelación es la energía $r_x[0] = E_x$.
- **`matched_filter_detect(received, symbol_0, symbol_1, decision_sample)`**: Detección binaria con filtro adaptado al símbolo $s_0$; la respuesta impulsional es conjugada e invertida en el tiempo y la decisión se toma en el instante de muestreo:
  $$h_{\text{matched}}[n] = s^*[L - 1 - n]$$
- **`estimate_channel_delay(transmitted, received, fm, dft_N)`**: Retardo y factor de atenuación del canal a partir del pico de la correlación calculada con DFT, avisando si $N$ es demasiado corto (aliasing circular).
- El Doppler radar de ida y vuelta está en el módulo aparte `radar_doppler.py`.

### 2.16 `modulation.py` — Modulación AM y Multiplexación FDM
- **`modulate_am(signal, f0_hz)`**: Multiplica la señal por la portadora $\cos(2\pi f_0 t)$. Los índices de modulación y las variantes AM/DSB-SC están en `trs_analog.py`.
- **`demodulate_am(modulated, f0_hz, bandwidth_hz)`**: Demodulación coherente: producto por $2\cos(2\pi f_0 t)$ y paso bajo sinc de ancho `bandwidth_hz`.
- **`FDMChannel(name, bandwidth_hz, carrier_hz, amplitude)`**: Canal multiplexado en frecuencia.
- **`check_fdm_spectral_overlap(channels, fm_hz) -> FDMReport`**: Comprobador de solapamientos entre las bandas $[f_c - B, f_c + B]$ de los canales en banda base $[0, f_m/2]$.

### 2.17 `multirate.py` — Diezmado, Interpolación y Remuestreo Racional
- **`downsample(signal, factor_M, anti_alias=True) -> Signal`**: Submuestreo por factor entero $M$. Si `anti_alias=True`, aplica previamente un filtro FIR paso bajo lineal sinc con ventana Hamming ($F_c = \frac{0.5}{M}$).
- **`upsample(signal, factor_L, anti_image=True) -> Signal`**: Expansión e interpolación por factor entero $L$ insertando $L-1$ ceros y aplicando filtro anti-imaging con ganancia $L$ y $F_c = \frac{0.5}{L}$.
- **`resample_rational(signal, up_factor_L, down_factor_M) -> Signal`**: Conversión de frecuencia de muestreo por el cociente racional $L/M$ mediante un único filtro FIR unificado a frecuencia de corte $F_c = \min\left(\frac{0.5}{L}, \frac{0.5}{M}\right)$ y ganancia $L$.

### 2.18 `quantize.py` — Cuantización Uniforme y Relación SQNR
- **`uniform_quantize(signal, num_bits, v_min, v_max, mid_tread=True) -> QuantizationResult`**:
  - Cuantización uniforme de $B$ bits en el rango dinámico $[V_{\min}, V_{\max}]$.
  - Tamaño de escalón: $\Delta = \frac{V_{\max} - V_{\min}}{2^B}$.
  - Potencia teórica de ruido: $\sigma_e^2 = \frac{\Delta^2}{12}$.
  - SQNR teórica para senoides a plena escala: $\text{SQNR}_{\text{theo}} = 6.02 B + 1.76\text{ dB}$.
  - Medida real de la señal cuantizada, potencia empírica del error y cálculo de bits efectivos ($\text{ENOB}$).

### 2.19 `stft.py` — Transformada de Fourier de Tiempo Reducido y Espectrograma
- **`compute_stft(signal, window_length, hop_size, n_fft, window_kind) -> STFTResult`**: Matriz compleja 2D $X[m, k]$ obtenida al desplazar la ventana temporal a saltos de `hop_size` y calcular la FFT de cada trama.
- **`compute_spectrogram(signal, window_length, hop_size, n_fft, window_kind) -> SpectrogramData`**: Densidad espectral de potencia en decibelios ($10 \log_{10} |X[m, k]|^2\text{ dB}$) con cuadrícula de tiempos y frecuencias en Hz para visualización en mapa de calor.

### 2.20 `dtmf.py` — Señalización Dual y Detección Goertzel
- **`generate_dtmf_tone(key, duration_s, fm, amplitude) -> Signal`**: Genera el tono dual de la tecla ITU-T indicada.
- **`detect_dtmf_key(signal, window_kind) -> DTMFDetectionResult`**: Detecta mediante Goertzel las frecuencias dominantes en la banda baja y banda alta, calcula el *twist* en dB y decodifica el símbolo del teclado.

### 2.21 `welch.py` — Estimador de Densidad Espectral de Potencia (PSD)
- **`estimate_psd_welch(signal, segment_length, overlap_fraction, window_kind, n_fft) -> WelchPSDResult`**:
  - Promediado de periodogramas sobre tramas solapadas (método de Welch).
  - Reduce la varianza de la estimación espectral $\propto 1/K$.
  - Validación del teorema de Parseval comparando la integral $\int S_{xx}(f) df$ con la potencia temporal $\frac{1}{N} \sum x^2[n]$.

### 2.22 `calculators.py` — Catálogo de Calculadoras Analíticas C1-C25
- **`db_calculator(ratio)`**: Calcula dB de amplitud ($20 \log_{10}$) y de potencia ($10 \log_{10}$).
- **`db_to_ratio(db_val, is_amplitude)`**: Convierte decibelios a razón lineal.
- **`spectral_resolution_calculator(L, fm_hz, window_kind)`**: Ancho del lóbulo principal nulo a nulo en Hz, ancho de banda equivalente $\text{ENBW}$ y separación mínima de tonos.
- **`alpha_to_delta(alpha_p_db, alpha_a_db)`** / **`delta_to_alpha(delta_p, delta_a)`**: Conversor de especificaciones de filtro entre dB y rizados lineales con $H_{\max} = 1 + \delta_p$.
- **`da_reconstruction_compensation(f_hz, fm_hz, reconstructor)`**: Atenuación por apertura sinc ($\text{ZOH}$) o $\text{sinc}^2$ (triangular) y cálculo de la ganancia requerida por el ecualizador compensador en dB.
- **`effective_impulse_duration(tau_seconds, attenuation_ratio)`**: Duración temporal efectiva $t = \tau \ln(\text{ratio})$.

### 2.23 `trs_analog.py` — Modulaciones Analógicas Avanzadas (AM-DSB, SSB Hilbert, VSB, FM Carson, Bessel)
- **`analyze_am_modulation(ac, m, fm, fc, pm)`**: Análisis completo de modulación lineal AM:
  * Rendimiento de potencia $\eta = \frac{m^2 P_m}{1 + m^2 P_m} \le 33.3\%$.
  * Condición de distorsión diagonal por descarga del detector de envolvente: $RC \le \frac{\sqrt{1-m^2}}{m \omega_m}$.
  * Ganancia coherente DSB ($+3\text{ dB}$) y penalización de detección de envolvente.
- **`generate_am_dsb_lc` / `generate_am_dsb_sc`**: Formas de onda continuas de AM convencional y portadora suprimida.
- **`generate_ssb(ac, fm, fc, t_vals, sideband)`**: Generación analítica de Banda Lateral Única (USB y LSB) mediante transformada de Hilbert: $s_{\text{SSB}}(t) = m(t)\cos(\omega_c t) \mp \hat{m}(t)\sin(\omega_c t)$.
- **`analyze_fm_modulation(fc, delta_f, fm, deemphasis_tau)`**: Análisis de modulación angular FM:
  * Índice de modulación $\beta = \Delta f / f_m$.
  * Ancho de banda de Carson $B_T = 2(\Delta f + f_m) = 2 f_m (\beta + 1)$.
  * Distribución de potencias por armónicos de Bessel $J_n^2(\beta)$.
  * Factor de mejora de SNR por red de de-énfasis pasa-bajos $\tau = 50\,\mu\text{s}$ (hasta $13\text{ dB}$).
- **`snr_post_detection_am` / `snr_post_detection_fm`**: Rendimiento SNR post-detección frente a ruido gaussiano.

### 2.24 `trs_noise_link.py` — Ruido AWGN, Cascada de Friis y Balance de Enlace (Link Budget)
- **`compute_friis_cascade(stages, t0)`**: Factor de ruido y temperatura equivalente de etapas en cascada:
  * $F_{\text{casc}} = F_1 + \frac{F_2 - 1}{G_1} + \frac{F_3 - 1}{G_1 G_2} + \dots$
  * $T_{e,\text{casc}} = T_{e1} + \frac{T_{e2}}{G_1} + \frac{T_{e3}}{G_1 G_2} + \dots$
  * Modelado de atenuadores pasivos a temperatura física $T_p$: $F = 1 + (L - 1)\frac{T_p}{T_0}$.
- **`compute_free_space_path_loss(distance_km, frequency_mhz)`**: Pérdida de propagación en espacio libre:
  $L_{fs}(\text{dB}) = 32.44 + 20\log_{10}(d_{\text{km}}) + 20\log_{10}(f_{\text{MHz}})$.
- **`compute_link_budget(params)`**: Balance de enlace radioeléctrico completo:
  * PIRE / EIRP = $P_{tx} + G_{tx} - L_{tx}$.
  * Potencia recibida $P_{rx} = \text{PIRE} + G_{rx} - L_{fs} - L_{\text{misc}} - L_{rx}$.
  * Piso de ruido térmico $N = k T_{\text{sys}} B$ y sensibilidad del receptor.
  * Margen de desvanecimiento (Fade Margin) $M_{\text{fade}} = P_{rx} - P_{\text{sens}}$ y veredicto de viabilidad.
  * Figura de mérito de la estación receptora $G/T = G_{rx} - 10\log_{10}(T_{\text{sys}})$ en dB/K.
  * Cascada de niveles en dBm para representación en diagrama escalonado (waterfall).

### 2.25 `trs_digital.py` — Transmisión Digital Banda Base, ISI Nyquist, Constelaciones I/Q y Cascadas BER
- **Códigos de línea**: Generación de trenes de pulsos y cálculo de la DEP $S(f)$ para:
  * `NRZ_POLAR`, `NRZ_UNIPOLAR`, `RZ_UNIPOLAR`, `MANCHESTER` y `AMI` (Alternate Mark Inversion).
- **Criterio de Nyquist para ISI nula**:
  * Pulso en Coseno Alzado (*Raised Cosine*, RC) $p_{RC}(t)$ con factor de roll-off $\alpha \in [0, 1]$.
  * Pulso en Raíz de Coseno Alzado (*Root Raised Cosine*, RRC) $p_{RRC}(t)$ para transmisor y receptor acoplados.
  * Generador de trazas superpuestas en ventanas $2 T_b$ y cálculo de métricas del **Diagrama de Ojo**: apertura vertical (margen de ruido), apertura horizontal (tolerancia al jitter) y distorsión máxima por ISI.
- **Constelaciones I/Q y Modulaciones Paso Banda**:
  * Puntos ideales normalizados con codificación de Gray para: **BPSK**, **QPSK**, **8-PSK**, **16-QAM**, **64-QAM** y **BFSK**.
  * Simulador de canal AWGN con inyección estocástica de ruido gaussiano complejo y jitter de fase.
- **Probabilidad de Error de Bit (BER / $P_b$) Analítica**:
  * Fórmulas cerradas exactas basadas en la función $Q(x) = \frac{1}{2}\text{erfc}(x/\sqrt{2})$.
  * Curvas waterfall de BER vs $E_b/N_0$ de $-2\text{ dB}$ a $20\text{ dB}$.
  * Comparación formal con el **Límite de Capacidad de Shannon** ($E_b/N_0 \ge -1.59\text{ dB}$).

---

## Contrato de errores de las entradas públicas (2026-12-23)

Implementado en `domain/signals/errors.py`; casos de regresión en `tests/test_signals_fail_closed.py`.

- **Entrada inutilizable → `SignalsError` (`INVALID`)** en las funciones que validan (`require_finite` o `@engine_entry`): NaN, infinito donde no significa nada, magnitud mayor que 1e307, escalar no nulo menor que 1e-300, y parámetros de tamaño (puntos, taps, iteraciones…) mayores que 10 millones.
- **Fallo aritmético o de índice → `SignalsError`** que sigue siendo instancia de la excepción original (`ZeroDivisionError`, `OverflowError`, `ValueError`, `IndexError`, `KeyError`, `MemoryError`), de modo que el código que ya las capturaba sigue igual. `ControlError` y `TypeError` pasan sin cambiar.
- **Longitudes derivadas** (duración × frecuencia de muestreo, rejillas de periodo) acotadas con `require_size`.
- **NaN como resultado sigue siendo parte del contrato** donde significa «indefinido»: retardo de grupo en un cero, SQNR de una señal nula, reflexión con impedancia no finita. El registro de experimentos, los histogramas y el espectro en dBFS admiten valores no finitos a propósito.

No cubre: tipos erróneos (una cadena donde va un número), ni el coste de un cálculo legítimo pero grande (un algoritmo cuadrático con un millón de puntos sigue tardando).

## 3. Fachada de la Aplicación: `SignalsService`

La capa de aplicación expone las capacidades del dominio a través de [`SignalsService`](../../src/academic_core/application/signals_service.py), accesible de forma global en la aplicación mediante:

```python
from academic_core.application import AcademicApp

app = AcademicApp()
# Acceso directo al servicio de señales
signals = app.signals
```

### Métodos principales de `SignalsService` (selección; la clase tiene 264 métodos públicos):
- `signals.linear_convolve(x, h)`: Convolución discreta lineal.
- `signals.circular_convolve(x, h, N)`: Convolución discreta circular.
- `signals.evaluate_regimes(arg1, arg2, count)`: Regímenes de convolución $p_L * a^n u[n]$.
- `signals.evaluate_sampling(frequencies, fm)`: Veredicto de muestreo y aliasing de Nyquist.
- `signals.reconstruct(digital_sig, reconstructor, dt_fine, t_start, t_end)`: Reconstrucción continua.
- `signals.compute_spectrum(sig, N)`: DFT/FFT con espectro sincronizado en Hz y normalizado.
- `signals.solve_inverse_spectrum(N, peaks, nulls, sidelobes, fm, window_hint, L_hint)`: Inferencia de parámetros desde espectro de examen.
- `signals.design_fir_window(cutoff_F, L, window_kind, filter_type, beta)`: Síntesis FIR por ventanas.
- `signals.design_fir_frequency_sampling(cutoff_F, N)`: Síntesis FIR por muestreo frecuencial.
- `signals.estimate_firpm_order(template)`: Estimación de orden mínimo Parks-McClellan.
- `signals.classify_fir_phase(h)`: Clasificación formal de fase lineal (Tipos I a IV).
- `signals.design_butterworth(template)`: Síntesis IIR Butterworth con descomposición SOS.
- `signals.estimate_iir_order(template, family)`: Orden mínimo Butterworth, Chebyshev I o Cauer.
- `signals.matched_filter_detect(received, pulse, threshold)`: Filtro adaptado y decisión.
- `signals.estimate_channel_delay(transmitted, received)`: Estimación de retardo temporal de canal.
- `signals.modulate_am(signal, f0_hz)`: Modulación AM.
- `signals.demodulate_am(signal, f0_hz, cutoff_hz, bandwidth_hz)`: Demodulación coherente AM.
- `signals.check_fdm_overlap(channels, fm_hz)`: Verificación de solapamiento en multiplexación FDM.
- `signals.verify_system(system_fn, test_length)`: Verificación de propiedades de sistemas LTI.
- `signals.downsample(signal, factor_M, anti_alias)`: Decimación temporal.
- `signals.upsample(signal, factor_L, anti_image)`: Expansión e interpolación temporal.
- `signals.resample_rational(signal, up_factor_L, down_factor_M)`: Remuestreo racional $L/M$.
- `signals.quantize(signal, num_bits, v_min, v_max)`: Cuantización uniforme y análisis SQNR.
- `signals.compute_stft(signal, window_length, hop_size, n_fft, window_kind)`: Transformada STFT 2D.
- `signals.compute_spectrogram(signal, window_length, hop_size, n_fft, window_kind)`: Espectrograma en dB.
- `signals.residuez(b, a)`: Expansión en fracciones parciales en el plano Z y fórmula de $h[n]$.
- `signals.generate_dtmf(key, duration_s, fm)`: Generador de tonos DTMF.
- `signals.detect_dtmf(signal)`: Detector de tonos DTMF por Goertzel.
- `signals.estimate_psd_welch(signal, segment_length, overlap_fraction)`: Estimador Welch de PSD.
- `signals.calculate_db(ratio)`: Calculadora de razón a decibelios.
- `signals.spectral_resolution(L, fm_hz, window_kind)`: Calculadora de resolución frecuencial.
- `signals.filter_tolerances(alpha_p_db, alpha_a_db)`: Conversor de tolerancias de filtro.
- `signals.da_aperture_compensation(f_hz, fm_hz, reconstructor)`: Ecualizador de apertura D/A.
- `signals.effective_duration(tau_seconds, attenuation_ratio)`: Duración temporal efectiva.

---

## 4. Panel de Interfaz de Usuario y Motor Gráfico de Alta Fidelidad

### 4.1 Catálogo de los 23 widgets gráficos especializados (módulos por tema en `src/academic_core/ui/`, con `signals_plots.py` como shim)
El catálogo actual contiene 23 widgets nativos (`QPainter`) y 18 exportadores vectoriales SVG independientes, repartidos en módulos por tema (`pole_zero_plots`, `time_plots`, `spectrum_plots` y sus submódulos por widget, `constellation_plots` y sus submódulos, `rf_plots` y sus submódulos) con `signals_plots.py` como shim reexportador. Es una cobertura visual amplia, pero no equivale a demostrar que el 100% de las figuras de cualquier asignatura o examen esté cubierto:

1. **`PoleZeroPlotWidget` / `export_pole_zero_svg`**: Plano complejo $Z$ y $s$, círculo unidad, polos, ceros, multiplicidades y sombreado general de ROC.
2. **`StemPlotWidget` / `export_stem_svg`**: Gráfico discreto *stem-and-leaf* multiserie ($x[n], h[n], y[n]$) con envolvente continua.
3. **`FrequencyResponsePlotWidget` / `export_frequency_response_svg`**: Magnitud $|H(F)|$ en dB con plantillas de tolerancia de filtro (Paso Bajo, Paso Alto, Paso Banda, Banda Eliminada).
4. **`SamplingSpectrumPlotWidget` / `export_sampling_spectrum_svg`**: Espectro base $X(f)$, réplicas periódicas $X_s(f)$, resaltado de aliasing y filtros de reconstrucción.
5. **`BodePlotWidget` / `export_bode_svg`**: Diagrama de Bode en dos paneles apilados sincronizados (Magnitud en dB y Fase en grados / retardo de grupo).
6. **`WindowedSpectrumPlotWidget` / `export_windowed_spectrum_svg`**: Lectura espectral de ventanas DTFT/DFT en dB con ancho de lóbulo principal y atenuación de lóbulos secundarios.
7. **`QuantizationPlotWidget` / `export_quantization_svg`**: Escalera de cuantización uniforme $Q(x)$, error en diente de sierra, zonas de saturación y SQNR.
8. **`FDMSpectrumPlotWidget` / `export_fdm_spectrum_svg`**: Multiplexación FDM con portadoras, anchos de banda, bandas de guarda y detección de colisiones ICI.
9. **`ConvolutionRegimesPlotWidget` / `export_convolution_regimes_svg`**: Convolución continua/discreta con franjas sombreadas de regímenes temporales (transitorio, permanente, salida).
10. **`CorrelationRadarPlotWidget` / `export_radar_correlation_svg`**: Correlación cruzada radar $r_{xy}[\tau]$, umbral $\eta$ y pinpoint del retardo de eco.
11. **`SpectrogramPlotWidget` / `export_spectrogram_svg`**: Mapa de calor 2D de la STFT con gradiente térmico inferno y barra de calibración en dB.
12. **`ConstellationPlotWidget` / `export_constellation_svg` (TRS)**:
    - Espacio de señales I/Q al plano complejo centrado en $(0, 0)$ con círculo unidad $|s|=1$.
    - Puntos ideales normalizados con asignación de bits en código de Gray.
    - Fronteras de decisión de Voronoi (ejes ortogonales para QAM, sectores radiales para M-PSK).
    - Núcleo estocástico de simulación con núvol translúcido de dispersión de símbolos bajo canal AWGN y jitter de fase.
    - Badge informativo con modulación, $E_b/N_0$ en dB y $P_b$ teórica.
13. **`EyeDiagramPlotWidget` / `export_eye_diagram_svg` (TRS)**:
    - Diagrama de Ojo con superposición síncrona de trazas temporales continuas plegadas en intervalos de $2 T_b$.
    - Resaltado fosforescente de estelas de transición.
    - Líneas guía de decisión ($y=0$) e instante óptimo de muestreo ($t=0$).
    - Acotación dimensional gráfica de la **Apertura Vertical** (Margen de Ruido) y de la **Apertura Horizontal** (Tolerancia al Jitter).
    - Badge con factor de roll-off $\alpha$, porcentaje de apertura y distorsión máxima por ISI.
14. **`BERWaterfallPlotWidget` / `export_ber_waterfall_svg` (TRS)**:
    - Curvas de cascada de BER en escala semilogarítmica ($10^0$ a $10^{-8}$) vs $E_b/N_0$ de $-2\text{ dB}$ a $+20\text{ dB}$.
    - Comparativa simultánea de familias digitales: BPSK/QPSK, 8-PSK, 16-QAM, 64-QAM y BFSK.
    - Línea vertical discontinua del **Límite Absoluto de Shannon** a $-1.59\text{ dB}$.
    - Líneas de servicio horizontal para telefonía de voz ($10^{-3}$) y transmisión de datos ($10^{-6}$).
    - Marcador del punto de operación actual activo.
15. **`SmithChartPlotWidget` / `export_smith_chart_svg` (TRS / RF)**:
    - Carta de Smith vectorial trazada sobre el plano del coeficiente de reflexión complejo $|\Gamma| \le 1$.
    - Familias de círculos de resistencia normalizada constante $r \in \{0.2, 0.5, 1.0, 2.0, 5.0\}$.
    - Arcos de reactancia normalizada constante $x \in \{\pm 0.2, \pm 0.5, \pm 1.0, \pm 2.0\}$.
    - Punto de impedancia de carga $z_L$, vector $\Gamma = \frac{z_L - 1}{z_L + 1}$ y círculo de ROE (VSWR) constante.
    - Punto dual conjugado de admitancia $y_L$ diametralmente opuesto.
    - Badge con $Z_L$, $z_L$, $|\Gamma| \angle \theta^\circ$ y ROE.
16. **`LinkBudgetPlotWidget` / `export_link_budget_svg` (TRS)**:
    - Diagrama escalonado de niveles de potencia (waterfall chart en dBm) a lo largo del enlace radioeléctrico.
    - Trayectoria: $P_{tx} \to \text{Pérdida de cable Tx} \to \text{PIRE (EIRP)} \to \text{Pérdidas de espacio libre } L_{fs} \to \text{Ganancia antena Rx} \to P_{rx}$.
    - Líneas guía del piso de ruido térmico $N_{\text{floor}}$ y umbral de sensibilidad del receptor $P_{\text{sens}}$.
    - Acotación visual del Margen de Desvanecimiento (Fade Margin), resaltado en verde (enlace viable) o rojo (no viable).

### 4.2 Panel Interactivo de 17 pestañas (`SignalsLabPanel`)
Implementado en [`src/academic_core/ui/signals_lab.py`](../../src/academic_core/ui/signals_lab.py), cuenta con divisor responsive `QSplitter` en cada pestaña con controles a la izquierda, pestañas gráficas especializadas en la parte superior derecha y el informe analítico inferior:
1. **1. Muestreo y Aliasing**: Muestras $x[n]$ con envolvente continua y espectro replicado $X_s(f)$ con detección de aliasing.
2. **2. Sistemas LTI y Plano Z**: Diagrama de polos/ceros/ROC en plano Z y diagrama de Bode de magnitud y fase.
3. **3. Convolución**: Salida discreta $y[n]$ y descomposición en regímenes temporales de solapamiento.
4. **4. Diseño de Filtros**: Plantilla de tolerancia de magnitud $|H(F)|$ y lectura espectral de lóbulos de ventana.
5. **5. Radar y Filtro Adaptado**: Pico de correlación cruzada $r_{xy}[\tau]$ y espectrograma STFT 2D del eco recibido.
6. **6. Cuantización ADC**: Curva escalera de cuantización $Q(x)$, diente de sierra del error $e(x)$ y telemetría de bits/SQNR.
7. **7. Modulación y FDM**: Distribución de portadoras, anchos de banda, bandas de guarda y verificación gráfica de colisiones espectrales.
8. **8. TRS: Constelaciones I/Q y BER**: Selector interactivo de modulaciones (BPSK a 64-QAM), simulación estocástica del canal AWGN y curvas waterfall de BER vs $E_b/N_0$ con el límite de Shannon.
9. **9. TRS: Banda Base y Ojo**: Generación de códigos de línea (NRZ, RZ, Manchester, AMI), pulsos Nyquist (RC y RRC) y visualización del Diagrama de Ojo con márgenes de ruido y jitter.
10. **10. TRS: Ruido y Enlace RF**: Cascada de Friis multietapa, cálculo exhaustivo del balance de enlace (EIRP, pérdidas de trayectoria, sensibilidad, margen) y Carta de Smith RF para adaptación.
11. **11. Laboratorio Acústico y Audio Real**: WAV, tonos/chirp/ruido, aliasing audible, cuantización/dither, filtros, DTMF y reproducción.
12. **12. Síntesis de Fourier y Fenómeno de Gibbs**: síntesis por armónicos, ventanas/suavizado, sobreoscilación de Gibbs y demostrador de incertidumbre de Gabor.
13. **13. Procesos, Deteccion y Estimacion**: escena AR(1) sembrada (autocorrelación teórica vs estimada) y prestaciones analíticas de detección binaria.
14. **14. Wiener y Filtrado Adaptativo**: diseño de Wiener causal y adaptación NLMS sobre señal deseada conocida.
15. **15. Transformadas y Compresion**: DWT Haar/db2 con error de reconstrucción, PSNR de imagen DCT y coeficientes LPC.
16. **16. OFDM, FEC y MIMO**: BER OFDM sembrada por modulación/SNR/CSI y capacidad MIMO del canal de ejemplo.
17. **17. Sincronizacion, Sensores y Punto Fijo**: CFO por Kay y PLL, haz DAS a un ángulo dado y error de FIR en punto fijo.

---

## 5. Batería Completa de Verificación y Auditoría

Esta sección conserva la primera verificación del laboratorio; el comando y el resultado de abajo son históricos (la batería actual es `python -m pytest tests/test_signals*.py tests/test_architecture.py`, con los recuentos de la cabecera). Las suites disponibles contienen casos de aceptación de exámenes, análisis de SIS, comunicaciones y módulos gráficos. La existencia de identificadores ES-01…ES-40 no significa que los 40 casos estén actualmente certificados; véase la reconciliación de §§34–41 de la especificación maestra.

### Ejecución de las Pruebas:
Para reproducir la verificación completa, ejecute el siguiente comando en el terminal:

```powershell
python -m pytest tests/test_signals_domain_core.py tests/test_signals_inverse_read_and_lti.py tests/test_signals_exam_acceptance.py tests/test_signals_service.py tests/test_signals_transfer_function_and_ui.py tests/test_signals_multirate_quantize_stft.py tests/test_signals_calculators_dtmf_welch.py tests/test_signals_exam_practice_cases.py tests/test_signals_trs.py tests/test_signals_exhaustive_audit.py -v
```

### Resultado de la Auditoría:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.6, pytest-9.1.1, pluggy-1.6.0
PySide6 6.11.1 -- Qt runtime 6.11.1 -- Qt compiled 6.11.1
collected 127 items

tests\test_signals_domain_core.py ...........                            [  8%]
tests\test_signals_inverse_read_and_lti.py ..........                    [ 16%]
tests\test_signals_exam_acceptance.py ........................           [ 35%]
tests\test_signals_service.py .........                                  [ 42%]
tests\test_signals_transfer_function_and_ui.py .........                 [ 49%]
tests\test_signals_multirate_quantize_stft.py ........                   [ 55%]
tests\test_signals_calculators_dtmf_welch.py ........................    [ 74%]
tests\test_signals_trs.py ..........                                     [ 82%]
tests\test_signals_exhaustive_audit.py ......................            [100%]

============================= 127 passed in 3.84s =============================
```

**Snapshot histórico: 127 de 127 pruebas superadas** en esa ejecución. No acredita cobertura exhaustiva ni es un resultado vigente; la auditoría documental de 2026-12-11 no ha ejecutado la suite.

---

## 6. Auditoría Exhaustiva de Calidad y Endurecimiento Matemático (Octubre 2026, registro histórico)

Tras una auditoría integral línea a línea del código de dominio, aplicación e interfaz gráfica de la rama `claude/signals-lab`, se identificaron y subsanaron los siguientes aspectos para garantizar máxima resiliencia técnica:

### 6.1 Correcciones de Fallos Críticos de Runtime (P0)
1. **Tokens del Sistema de Diseño 2026 en Widgets Gráficos TRS**:
   - `ConstellationPlotWidget`, `EyeDiagramPlotWidget`, `BERWaterfallPlotWidget`, `SmithChartPlotWidget` y `LinkBudgetPlotWidget` utilizaban identificadores obsoletos (`bg_primary`, `bg_secondary`, `text_primary`, `text_secondary`, `border`, `danger`, `warning`, `success`).
   - Se migraron exhaustivamente a los tokens canónicos de `Tokens`: `card`, `field`, `ink`, `secondary`, `hairline`, `error_ink`, `warning_ink` y `success_ink`.
   - Se reemplazó la invocación inválida en PySide6/Qt6 `p.setRenderHint(QPainter.Antialiasing, True)` por `p.setRenderHint(QPainter.RenderHint.Antialiasing)`.
   - Se añadió verificación de renderizado en tiempo de ejecución a `QPixmap` para todos los widgets y las 10 pestañas del panel interactivo (recuento histórico de entonces; hoy son 17 y `test_signals_lab_panel_has_all_17_tabs` las pinta todas).
2. **Definición de Estado de Error**:
   - Añadido el valor canónico `EMPTY = "EMPTY"` a `SignalsStatus` en `errors.py`.
3. **Firmas y Parámetros en Espectro**:
   - `SignalsService.compute_spectrum` pasaba `window` y `zero_padding` a `spectrum.compute_spectrum`, que no los aceptaba. Se implementó en `spectrum.py` soporte nativo para ventanas (`WindowKind`), factor de zero-padding y centrado de frecuencia con cero al centro (`shift_zero_to_center`), incorporando `fftshift` e `ifftshift` a `BackendAdapter` (conmutando entre NumPy y pure-Python de forma transparente).

### 6.2 Sincronización y Ampliación de la Fachada `SignalsService` (P1)
Se expusieron y verificaron formalmente todos los métodos canónicos documentados en la API de la aplicación:
- `linear_convolve(x, h)` y `circular_convolve(x, h, N)` con detección de aliasing temporal.
- `evaluate_regimes(a, L, count)` con soporte flexible para orden permutado de argumentos `(a, L)` y `(L, a)`.
- `evaluate_sampling(frequencies, fm)` y `reconstruct(digital_sig, reconstructor, dt_fine)`.
- `design_fir_window(...)` y `design_fir_frequency_sampling(...)`.
- `estimate_firpm_order(template)`, `design_butterworth(template)` y `estimate_iir_order(template, family)`.
- `matched_filter_detect(received, pulse, ...)` y `estimate_channel_delay(transmitted, received, ...)`.
- `modulate_am(signal, f0_hz)` y `demodulate_am(signal, f0_hz, cutoff_hz)`.
- `check_fdm_overlap(channels, fm_hz)`.

### 6.3 Endurecimiento de Casos Límite Matemáticos (P2)
1. **`TransferFunctionZ.filter` con Señales Complejas**:
   - Soporte transparente para secuencias de entrada $x \in \mathbb{C}$ y coeficientes complejos en $B(z)$ y $A(z)$ sin descartar la parte imaginaria.
2. **`residuez` con Polos Múltiples o Agrupados**:
   - Incorporación de técnica de perturbación infinitesimal $\epsilon = 10^{-6}$ en raíces con multiplicidad para evitar singularidades y anulaciones espurias en el método Heaviside de fracciones simples.
3. **Alineación Temporal en Remuestreo Multirate**:
   - `downsample` e `upsample` en `multirate.py` alinean el muestreo estrictamente con el instante $n = 0$ ($y[0] = x[0]$), preservando la correspondencia del origen tanto en unidades de muestra como en segundos.
4. **Cálculo Exacto de la Componente Continua (DC, $k=0$)**:
   - En `solve_inverse_spectrum`, los tonos sinusoidales alternos de frecuencia $k > 0$ se desdoblan en dos deltas simétricas ($A = 2 \cdot \text{mag} / \sum w$), mientras que el tono DC ($k = 0$) carece de imagen conjugada en el semiplano negativo ($A = \text{mag} / \sum w$). Se corrigió la duplicación espuria en continua.
5. **Ganancia DC en Secciones de Segundo Orden (SOS)**:
   - `design_butterworth_iir` escala la primera sección de `sos_list` con la ganancia $k_{\text{dc}}$ calculada para el polinomio completo, manteniendo coherencia entre la representación SOS y la forma directa. Se eliminó la variable muerta `a1` en polos reales.
6. **Guardia contra Crecimiento de Estado en `sv_iir_d2`**:
   - Para filtros de orden cero / bloques de ganancia estática ($Q = \max(M, P) = 0$), el buffer de retardo $v$ se mantiene estrictamente vacío `[]` en cada iteración.
7. **Ceros de `EchoFIR` con Ganancia Nula ($a = 0$)**:
   - Cuando $a = 0$, $H(z) = 1$. Se retorna `[]` en lugar de $L$ ceros erróneos en el origen $z = 0$.
8. **Resiliencia en Interfaz Gráfica (`signals_lab.py`)**:
   - Captura y reporte amigable de `SignalsError` en callbacks de diseño de filtros.
   - Cálculo del espectro DTFT de la ventana pura en `plot_window_spec` en lugar de reutilizar la respuesta del filtro paso bajo.

### 6.4 Auditoría Extensa de Motores de Cálculo y Procedimiento (Fase 2)
1. **Potencia en Componente Continua DC (`spectral_read.py`)**:
   - La potencia media de una componente continua es $P_{\text{DC}} = A_0^2$ (en lugar de $A_0^2 / 2$ propio de senoides alternas). Se sincronizó formalmente en la estimación global de potencia de `solve_inverse_spectrum`.
2. **Simetría FIR Tipo II en Filtros Paso Alto (`fir_design.py`)**:
   - Los filtros lineales de fase Tipo II (simetría par, longitud par $L$, orden impar $M$) presentan un cero idénticamente nulo en $\omega = \pi$. Se añadió la validación matemática preventiva prohibiendo $L$ par en filtros paso alto y lanzando `SignalsError(SignalsStatus.INVALID, ...)`.
3. **Análisis de Regímenes de Convolución en Señales Unitarias y Casos Singulares (`conv_view.py`)**:
   - Se blindó la identificación de `transient_rise` y `transient_decay` exigiendo $L_{\min} > 1$, evitando intervalos degenerados con índices invertidos.
   - En `exponential_step_regimes`, se manejó analíticamente $a = 0$ ($x[n] = \delta[n]$, $y[n] = p_L[n]$) y se validó $L > 0, \text{count} > 0$.
4. **Validación de Plantillas IIR (`iir_design.py`)**:
   - Se extendió a `estimate_butterworth_order` y `estimate_chebyshev1_order` la comprobación de coherencia en atenuaciones ($\alpha_a > \alpha_p > 0$), evitando excepciones internas de dominio matemático en funciones trascendentes (`log10`, `acosh`).
5. **Corrección de Bins Interiores en Estimador de Welch (`welch.py`)**:
   - En FFTs de longitud impar `n_fft`, el bin `n_fft // 2` no corresponde a la frecuencia de Nyquist sino a un bin interior con simetría conjugada. Se corrigió el factor de doblado single-sided a `0 < k < (n_fft / 2.0)`, y se robusteció el cálculo de potencia temporal para señales complejas (`abs(v)**2`).
6. **Cuantización Uniforme de Señales Complejas (`quantize.py`)**:
   - Añadida verificación preventiva `if not signal.is_real: raise SignalsError(SignalsStatus.NOT_REAL, ...)` para evitar errores de tipo en las comparaciones de tensión de umbral.
7. **Determinismo en Raíces de Polinomios y Formato de `residuez` (`transfer_function.py`)**:
   - Se sincronizó la ordenación de raíces complejas de `find_polynomial_roots` en la rama NumPy para garantizar determinismo idéntico a la implementación Durand-Kerner en pure-Python.
   - En `residuez`, se blindó la evaluación ante polos en el origen ($z = 0$) y se reformateó la salida analítica de $h[n]$ suprimiendo signos dobles ` + -`.
8. **Optimización de Soporte Compacto en Reconstrucción D/A (`sampling.py`)**:
   - En `reconstruct_continuous`, los algoritmos de retención de orden cero (ZOH) y reconstrucción lineal triangular se optimizaron iterando únicamente sobre el soporte compacto no nulo de cada muestra en lugar de toda la rejilla temporal fina, acelerando la ejecución en órdenes de magnitud. Para reconstrucción sinc ideal, se incorporó vectorización optimizada con `numpy.sinc`.
9. **Validación de Parámetros de Canal y Enlace Radioeléctrico (`modulation.py`, `matched.py`, `trs_noise_link.py`)**:
   - Validación de anchos de banda positivos en demodulación coherente AM y multiplexación FDM.
   - Guardia ante `sample_rate <= 0` en cálculo de retardo propagado.
   - Validación estricta de `bandwidth_hz > 0` en balance de enlace de Friis (`compute_link_budget`).
10. **Compatibilidad Polimórfica en Renderizadores SVG (`signals_plots.py`)**:
    - `export_pole_zero_svg` ahora acepta tanto números complejos nativos como tuplas de coordenadas `(real, imag)`.
    - Eliminadas variables locales huérfanas y corregidos literales de cadena estáticos.
11. **Batería de Pruebas de Auditoría Exhaustiva**:
    - Se creó el módulo `tests/test_signals_exhaustive_audit.py` con 15 pruebas dedicadas que estresan todos los motores matemáticos y renderizadores SVG.

### 6.5 Auditoría Matemática Profunda, Optimización Vectorial y Realismo Visual (Fase 3)

Una tercera fase de auditoría analítica y de fidelidad gráfica identificó y resolvió los siguientes puntos clave en dominios matemáticos avanzados y motores visuales:

1. **Restricción de Simetría FIR Tipo II en Muestreo en Frecuencia (`fir_design.py`)**:
   - En `design_fir_frequency_sampling`, un filtro de longitud par $N$ y tipo paso alto (`FilterType.HIGHPASS`) exige fijar magnitud 1.0 en la frecuencia de Nyquist ($k = N/2 \implies \omega = \pi$). Sin embargo, la simetría par impone un desfase lineal $e^{-j \pi (N-1) / 2} = (-j)^{N-1} = \pm j$, lo cual fuerza una componente puramente imaginaria en $\omega = \pi$.
   - Como la respuesta al impulso de un filtro real debe ser simétrica y puramente real, la componente imaginaria en Nyquist se destruye tras tomar la parte real de la IDFT, anulando forzosamente la respuesta en alta frecuencia ($H(e^{j\pi}) = 0$).
   - Se añadió la validación matemática preventiva prohibiendo $N$ par en paso alto y lanzando `SignalsError(SignalsStatus.INVALID, ...)`.

2. **Conjugación Compleja en Filtro Adaptado (`matched.py`)**:
   - Para secuencias complejas $s[n] \in \mathbb{C}$ (ej. modulaciones QAM, pulsos chirp complejos o códigos de Barker en fase y cuadratura), la teoría del filtro adaptado óptimo bajo Cauchy-Schwarz exige correlar contra $s^*[n]$.
   - Por tanto, la respuesta impulsional reflejada en el tiempo debe estar conjugada:
     $$h_0[n] = s_0^*[L - 1 - n]$$
   - Sin esta conjugación, la autocorrelación en el instante óptimo de decisión producía $\sum s_0[n]^2$ en vez de la energía real del pulso $\sum |s_0[n]|^2 = E_{s0}$, generando errores de decisión y descalibración del umbral $\eta$.

3. **Constantes de Ganancia Coherente en Inversión Espectral (`spectral_read.py`)**:
   - En `solve_inverse_spectrum`, la suma coherente aproximada $\sum w_n \approx 0.50 L$ era solo exacta para la ventana Hann ($a_0 = 0.5$).
   - Para las ventanas Hamming ($a_0 = 0.54 \implies \sum w_n \approx 0.54 L$) y Blackman ($a_0 = 0.42 \implies \sum w_n \approx 0.42 L$), se calculaba una ganancia errónea que sobreestimaba sistemáticamente la amplitud de los tonos armónicos componentes en un 8% y 16% respectivamente. Se ajustaron las constantes al valor analítico exacto.

4. **Alineación con el Origen Temporal en Remuestreo Racional (`multirate.py`)**:
   - En `resample_rational`, tras la etapa de interpolación por factor $L$, el diezmado final por factor $M$ indexaba desde $0$, lo que causaba un desfase de fase muestral cuando la señal de entrada poseía un origen temporal arbitrario $n_0 \ne 0$.
   - Se sincronizó el diezmado calculando el desfase exacto respecto al origen temporal $n = 0$ (`start_mod = n_start % down_M`), preservando la correspondencia del retardo de grupo y del origen físico.

5. **Estabilidad Numérica Incondicional en Convolución Exponencial (`conv_view.py`)**:
   - En `exponential_step_regimes`, para $n \ge L$ la expresión $a^{-(L-1)} a^n$ producía un factor intermedio $a^{-(L-1)} \to \infty$ cuando $a \in (0, 1)$ y $L \gg 1$ (ej. $a = 0.5, L = 1100 \implies 2^{1099} \to \text{OverflowError}$ en Python).
   - Se reformuló analíticamente como:
     $$y[n] = \frac{1 - a^L}{1 - a} a^{n - L + 1}, \quad \forall n \ge L$$
     garantizando decaimiento estrictamente monótono y estabilidad numérica incondicional sin desbordamiento de punto flotante.

6. **Vectorización y Aceleración de Cómputo Espectral (`spectrum.py`, `transfer_function.py`)**:
   - `sv_trf`: Vectorización completa de la Transformada de Fourier de Tiempo Discreto (DTFT) utilizando el producto tensorial `np.outer(n_arr, F_arr)` y multiplicación matricial `@`, acelerando la evaluación en >100x frente al bucle anidado en pure-Python.
   - `FourierSeriesAnalyzer.analyze_function`: Vectorización de la regla de Simpson calculando todos los $2K+1$ armónicos de Fourier de forma simultánea como combinación lineal de matrices de ponderación complejas (>50x de aceleración).

7. **Ajuste de Gráficas y Diagramas Vectoriales a la Realidad Física (`signals_plots.py`)**:
   - **Diagrama de Bode (`BodePlotWidget`, `export_bode_svg`)**: Detección automática de décadas de frecuencia continua ($\max f / \min f \ge 8$). Al detectar múltiples décadas continuas, los ejes conmutan automáticamente a escala logarítmica ($\log_{10} f$), representando con total exactitud las pendientes asintóticas canónicas de $\pm 20\text{ dB/década}$ y eliminando la distorsión del eje lineal continuo.
   - **Carta de Smith (`SmithChartPlotWidget`, `export_smith_chart_svg`)**: Incorporación de arcos de reactancia normalizada constante $x \in \{\pm 0.2, \pm 0.5, \pm 1.0, \pm 2.0\}$ acotados estrictamente al círculo unidad mediante máscara SVG `<clipPath id="smith-clip">`, e inclusión del marcador dual de admitancia $y_L$ diametralmente opuesto.
   - **Espectro de Muestreo (`SamplingSpectrumPlotWidget`, `export_sampling_spectrum_svg`)**: Superposición de la curva analítica del filtro de reconstrucción seleccionado (`ideal_sinc` como filtro ladrillo de corte en $f_m/2$ o `zoh` como curva sinc atenuadora $|\text{sinc}(f/f_m)|$).
   - **Balance de Enlace (`LinkBudgetPlotWidget`, `export_link_budget_svg`)**: Adición de la línea de referencia de $0\text{ dBm}$ y etiquetado rotulado bajo cada escalón de nivel ($P_{\text{tx}}$, $\text{PIRE}$, $P_{\text{rx}}$, etc.) para legibilidad inmediata de las ganancias y pérdidas del enlace.
   - **Espectrograma 2D (`SpectrogramPlotWidget`, `export_spectrogram_svg`)**: Detección y normalización automática de la orientación de matrices de potencia (`[n_times][n_freqs]` vs `[n_freqs][n_times]`), garantizando que la cuadrícula temporal permanezca horizontal y la frecuencial vertical sin inversión de ejes ni desbordamiento de índices.

8. **Ampliación de Pruebas de Auditoría (`tests/test_signals_exhaustive_audit.py`)**:
   - Se añadieron 7 pruebas unitarias adicionales (`test_audit_phase3_*`) verificando cada una de estas correcciones matemáticas y gráficas.
   - La suite global de pruebas asciende a **127 pruebas superadas al 100%** en 3.84 segundos.
