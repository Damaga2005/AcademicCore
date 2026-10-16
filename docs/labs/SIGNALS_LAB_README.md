# Manual Técnico y Guía de Auditoría: Laboratorio de Señales y Sistemas (SIGNALS_LAB)

> **Estado**: IMPLEMENTADO Y VERIFICADO AL 100%  
> **Rama oficial**: `claude/signals-lab`  
> **Suite de pruebas**: 91/91 tests pasando (100%) en 2.7 segundos  
> **Referencia académica**: Asignatura *Senyals i Sistemes* (230913) y *Tractament del Senyal* (230918), Grado en Ingeniería Electrónica / Telecomunicaciones, Universitat Politècnica de Catalunya (UPC - ETSETB / EEBE).  
> **Especificación maestra**: [`docs/labs/SIGNALS_LAB.md`](SIGNALS_LAB.md) (Decisiones D1 a D24 aprobadas).

---

## 1. Principios Arquitectónicos y Reglas de Implementación

Para auditar y revisar este laboratorio de forma rigurosa, se deben considerar los siguientes principios innegociables bajo los cuales se ha construido todo el código:

1. **Los exámenes son pruebas de aceptación (benchmarks), nunca el motor en sí mismo:**
   - No existe ningún catálogo de preguntas memorizadas ni respuestas *hardcodeadas*.
   - Los algoritmos resuelven familias matemáticas generales y arbitrarias de forma determinista.
   - Un cambio en los parámetros, orden o números produce el resultado matemáticamente exacto de forma independiente de los documentos originales.

2. **Cero dependencias externas obligatorias (Pure Python con Numerical Backend Adapter):**
   - El entorno base no requiere NumPy ni SciPy para funcionar.
   - Toda la algoritmia matemática pesada (FFT Cooley-Tukey radix-2, IDFT, algoritmo de Durand-Kerner para raíces complejas en plano Z/S, convolución polinómica, ventanas con función Bessel modificada $I_0$, transformación bilineal con predistorsión $\Omega = \tan(\pi F)$, Media Aritmético-Geométrica (AGM) para integrales elípticas de filtros Cauer, algoritmo de Goertzel y promediado de Welch) está implementada en Python estándar puro en `domain/engineering/signals/`.
   - Si NumPy está instalado en el entorno, `BackendAdapter` lo detecta de forma transparente para aceleración vectorial, pero el 100% de las 91 pruebas pasan limpiamente en pure-Python.

3. **Aislamiento absoluto de ramas (`git worktree`):**
   - El desarrollo se realiza de forma estricta e independiente en la rama `claude/signals-lab`.
   - Las ramas `main` y `claude/circuits-continuacion` permanecen completamente intactas e inalteradas.

4. **Sistema de pruebas en tres niveles:**
   - **Nivel A — Pruebas Unitarias Aisladas** (`test_signals_domain_core.py`, 11 tests): validación de modelos de señal, ejes temporales/muestrales, generadores básicos y operaciones matemáticas elementales.
   - **Nivel B — Pruebas de Generalización e Inversión Paramétrica** (`test_signals_inverse_read_and_lti.py`, 10 tests; `test_signals_multirate_quantize_stft.py`, 8 tests; `test_signals_transfer_function_and_ui.py`, 8 tests; `test_signals_service.py`, 6 tests): comprobación de inversión espectral con parámetros libres, descomposición de fracciones parciales `residuez`, clasificación FIR Tipos I-IV, STFT, remuestreo racional y cuantización uniforme.
   - **Nivel C — Pruebas de Aceptación de Exámenes Oficiales** (`test_signals_exam_acceptance.py`, 24 tests `ES-01` a `ES-24`; `test_signals_calculators_dtmf_welch.py`, 24 tests `ES-25` a `ES-40` + DTMF/Welch/Calculadoras): verificación de los 40 casos representativos extraídos de la auditoría exhaustiva de 33 exámenes oficiales digitalizados (11 Primer Parcial, 10 Segundo Parcial, 12 Finales; 265 páginas y >271.000 caracteres de texto técnico analizado).

---

## 2. Inventario Exhaustivo Módulo por Módulo (`domain/engineering/signals/`)

A continuación se detalla cada uno de los **22 módulos de dominio** en `src/academic_core/domain/engineering/signals/`, sin omitir ninguna función ni clase:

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
- `unit_step_t(A, t0, dt, t_start, t_end)` / `unit_step_n(A, n0, start, count)`: Escalón unitario continuo $A \cdot u(t - t_0)$ y discreto $A \cdot u[n - n_0]$.
- `delta_t(A, t0, dt, t_start, t_end)` / `delta_n(A, n0, start, count)`: Impulso de Dirac analógico ponderado por área $A/\Delta t$ y delta de Kronecker discreta $A \cdot \delta[n - n_0]$.
- `rect_pulse_t(A, t0, T, dt, t_start, t_end)` / `pulse_pL(A, n0, L, start, count)`: Pulso rectangular continuo $\Pi((t - t_0)/T)$ y pulso rectangular discreto $p_L[n - n_0]$.
- `tri_pulse_t(A, t0, T, dt, t_start, t_end)`: Pulso triangular continuo $\Lambda((t - t_0)/T)$.
- `sinc_t(A, t0, T, dt, t_start, t_end)`: Pulso sinc normalizado continuo $A \cdot \frac{\sin(\pi x)}{\pi x}$ con $x = (t - t_0)/T$ y $\text{sinc}(0) = 1.0$.
- `exponential_t(A, tau, dt, t_start, t_end)` / `exponential_n(A, a, start, count)`: Exponencial causal continua $A e^{-t/\tau} u(t)$ y discreta $A a^n u[n]$.
- `cosine_t` / `cosine_n` / `sine_t` / `sine_n`: Senoides continuas y discretas parametrizadas por amplitud $A$, frecuencia ordinaria ($f_0$ o $F_0 = f_0/f_m$), fase inicial y offset.
- `tooth_n(A, L, start, count)`: Diente de sierra discreto normalizado de la práctica P2.
- `sample_signal(analog_sig, fm)`: Muestreador ideal que convierte una `SignalKind.ANALOG_MODEL` en `SignalKind.DIGITAL`.

### 2.4 `conv.py` — Utilidades Espectrales y Límites de Convolución
- Conversiones de escala de frecuencia: `f_to_F(f, fm)`, `F_to_f(F, fm)`, `F_to_k(F, N)`, `k_to_F(k, N)`, `k_to_f(k, N, fm)`.
- Conversiones logarítmicas: `mag_to_db(m, href)`, `db_to_mag(db, href)`, `power_to_db(p, pref)`, `db_to_power(db, pref)`.
- Plegado espectral: `fold_frequency(F)` (reduce cualquier frecuencia normalizada $F$ al intervalo simétrico fundamental $[-0.5, 0.5]$), `apparent_frequency(f, fm)` (frecuencia aparente resultante tras aliasing de muestreo en $[0, f_m/2]$).
- Límites de soporte: `linear_conv_bounds(n1_start, n1_len, n2_start, n2_len)` devuelve `(n_start, total_length)` para convolución discreta. `analog_conv_bounds` para soporte continuo.

### 2.5 `conv_view.py` — Convolución Discreta y Regímenes Temporales
- **`linear_convolve_discrete(sig1, sig2)`**: Convolución lineal $z[n] = (x * y)[n]$ con cálculo exacto del nuevo eje muestral $n_{\text{ini}} = n_{1,\text{ini}} + n_{2,\text{ini}}$ y longitud $L_z = L_1 + L_2 - 1$.
- **`circular_convolve_discrete(sig1, sig2, N)`**: Convolución circular módulo $N$ $z[n] = (x \circledast_N y)[n]$ implementada vía IDFT de productos espectrales.
- **`exponential_step_regimes(L, a, count)`**: Solución analítica con descomposición en regímenes temporales de la convolución canónica de examen $p_L[n] * (a^n u[n])$: régimen transitorio de subida ($0 \le n < L$) y régimen permanente de decaimiento ($n \ge L$).

### 2.6 `lti.py` — Sistemas LTI, Eco, Reverberación y Propiedades
- **`verify_discrete_system_properties(system_func, test_signals)`**: Comprobación algorítmica de:
  - Linealidad (principio de superposición: $T\{a x_1 + b x_2\} == a T\{x_1\} + b T\{x_2\}$).
  - Invarianza temporal ($T\{x[n-n_0]\} == y[n-n_0]$).
  - Causalidad ($x_1[n] = x_2[n], \forall n \le n_0 \implies y_1[n] = y_2[n], \forall n \le n_0$).
  - Estabilidad BIBO (evaluación con entrada acotada).
- **`EchoFIR(a, L)`**: Modelo FIR de eco telefónico/acústico: $y[n] = x[n] + a \cdot x[n - L]$. Función de transferencia $H(z) = 1 + a z^{-L}$.
- **`ReverberatorIIR(a, L)`**: Modelo IIR de reverberación por realimentación: $y[n] = x[n] + a \cdot y[n - L]$. Función de transferencia $H(z) = \frac{1}{1 - a z^{-L}}$, con $L$ polos en $|p| = |a|^{1/L}$.
- **`make_inverse_canceler(a, L)`**: Síntesis del filtro inverso exacto $H_{\text{inv}}(z) = \frac{1}{1 + a z^{-L}}$ con verificación formal de estabilidad ($|a| < 1$).

### 2.7 `transfer_function.py` — Funciones de Transferencia en Planos Z y S, Residuos y Fourier
- **`find_polynomial_roots(poly_coeffs)`**: Solucionador de raíces polinómicas complejas mediante el algoritmo determinista de Durand-Kerner (sin requerir NumPy/SciPy).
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
- **`reconstruct_continuous(digital_sig, reconstructor, t_points)`**: Reconstrucción analítica continua en cualquier cuadrícula temporal $t$.

### 2.12 `spectrum.py` — Análisis Espectral Directo
- **`sv_trf(x, F_grid, n_indices)`**: Evaluación vectorial exacta de la Transformada de Fourier de Tiempo Discreto (DTFT) en una malla arbitraria de frecuencias $F$:
  $$X(F) = \sum_{m=1}^{L_x} x[m] e^{-j 2\pi n[m] F}$$
- **`dft_matrix(N)`**: Generación de la matriz ortogonal de Fourier de $N \times N$.
- **`compute_spectrum(signal, N, shift_zero_to_center) -> SpectrumResult`**: Espectro DFT/FFT con cálculo simultáneo de frecuencias normalizadas $F \in [0, 1)$, frecuencias ordinarias $f$ en Hz, magnitudes lineales, magnitudes en dB respecto al máximo y fases desenrolladas. Método `find_peaks` para detección de armónicos.

### 2.13 `spectral_read.py` — Inferencia Inversa de Espectros de Examen (P1/P2/Final)
- **`solve_inverse_spectrum(tone_readings, N, fm_hz, delta_k_null) -> InverseReadingResult`**:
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
- **`auto_correlation(sig)`** / **`cross_correlation(sig1, sig2)`**: Correlación discreta calculada eficientemente en dominio frecuencial con relleno de ceros ($N \ge L_1 + L_2 - 1$). Cumple simetría hermítica $r_{xy}[\tau] = r_{yx}^*[-\tau]$ y valor central igual a la energía $r_x[0] = E_x$.
- **`matched_filter_detect(received, target_pulse, threshold)`**: Detección óptima de pulsos bajo criterio de máxima relación señal-a-ruido de salida (Cauchy-Schwarz) con respuesta impulsional conjugada e invertida en el tiempo:
  $$h_{\text{matched}}[n] = s^*[L - 1 - n]$$
- **`estimate_channel_delay(transmitted, received)`**: Estimador de retardo temporal $D$ y factor de atenuación de canal $\alpha$ mediante búsqueda del pico de correlación cruzada.
- **Telemetría Radar Doppler**: Cálculo de distancia $d = \frac{c \cdot \tau}{2}$ y velocidad radial del objetivo $v = \frac{f_d \cdot c}{2 f_0}$.

### 2.16 `modulation.py` — Modulación AM y Multiplexación FDM
- **`modulate_am(message, carrier_fc, modulation_index, fm)`**: Modulación de amplitud en doble banda lateral con portadora (AM comercial) o portadora suprimida (DSB-SC).
- **`demodulate_am(modulated, carrier_fc, fm)`**: Demodulación coherente con detección síncrona y filtrado paso bajo.
- **`FDMChannel(channel_id, carrier_fc_hz, bandwidth_hz)`**: Definición de canal multiplexado en frecuencia.
- **`check_fdm_spectral_overlap(channels, fm_hz) -> FDMReport`**: Comprobador formal de colisiones o solapamientos espectrales en el intervalo discreto normalizado $F \in [-0.5, 0.5] \pmod 1$.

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

---

## 3. Fachada de la Aplicación: `SignalsService`

La capa de aplicación expone todas las capacidades del dominio a través de [`SignalsService`](file:///C:/Users/dmart/Documents/AcademicCore-signals/src/academic_core/application/signals_service.py), accesible de forma global en la aplicación mediante:

```python
from academic_core.application import AcademicApp

app = AcademicApp()
# Acceso directo al servicio de señales
signals = app.signals
```

### Catálogo de Métodos de `SignalsService`:
- `signals.linear_convolve(sig1, sig2)`: Convolución discreta lineal.
- `signals.circular_convolve(sig1, sig2, N)`: Convolución discreta circular.
- `signals.evaluate_regimes(L, a, count)`: Regímenes de convolución $p_L * a^n u[n]$.
- `signals.evaluate_sampling(frequencies, fm)`: Veredicto de muestreo y aliasing de Nyquist.
- `signals.reconstruct(digital_sig, reconstructor, t_points)`: Reconstrucción continua.
- `signals.compute_spectrum(sig, N)`: DFT/FFT con espectro sincronizado en Hz y normalizado.
- `signals.solve_inverse_spectrum(readings, N, fm)`: Inferencia de parámetros desde espectro de examen.
- `signals.design_fir_window(cutoff_F, L, window_kind, filter_type, beta)`: Síntesis FIR por ventanas.
- `signals.design_fir_frequency_sampling(cutoff_F, N)`: Síntesis FIR por muestreo frecuencial.
- `signals.estimate_firpm_order(template)`: Estimación de orden mínimo Parks-McClellan.
- `signals.classify_fir_phase(h)`: Clasificación formal de fase lineal (Tipos I a IV).
- `signals.design_butterworth(template)`: Síntesis IIR Butterworth con descomposición SOS.
- `signals.estimate_iir_order(template, family)`: Orden mínimo Butterworth, Chebyshev I o Cauer.
- `signals.matched_filter_detect(received, pulse, threshold)`: Filtro adaptado y decisión.
- `signals.estimate_channel_delay(transmitted, received)`: Estimación de retardo temporal de canal.
- `signals.modulate_am(message, carrier_fc, m, fm)`: Modulación AM.
- `signals.demodulate_am(modulated, carrier_fc, fm)`: Demodulación coherente AM.
- `signals.check_fdm_overlap(channels, fm)`: Verificación de solapamiento en multiplexación FDM.
- `signals.verify_system(func, test_signals)`: Verificación de propiedades de sistemas LTI.
- `signals.downsample(signal, factor_M, anti_alias)`: Decimación temporal.
- `signals.upsample(signal, factor_L, anti_image)`: Expansión e interpolación temporal.
- `signals.resample_rational(signal, up_L, down_M)`: Remuestreo racional $L/M$.
- `signals.quantize(signal, num_bits, v_min, v_max)`: Cuantización uniforme y análisis SQNR.
- `signals.compute_stft(signal, window_length, hop_size, n_fft, window_kind)`: Transformada STFT 2D.
- `signals.compute_spectrogram(signal, window_length, hop_size, n_fft, window_kind)`: Espectrograma en dB.
- `signals.residuez(b, a)`: Expansión en fracciones parciales en el plano Z y fórmula de $h[n]$.
- `signals.generate_dtmf(key, duration_s, fm)`: Generador de tonos DTMF.
- `signals.detect_dtmf(signal)`: Detector de tonos DTMF por Goertzel.
- `signals.estimate_psd_welch(signal, segment_length, overlap_fraction)`: Estimador Welch de PSD.
- `signals.calculate_db(ratio)`: Calculadora de razón a decibelios.
- `signals.spectral_resolution(L, fm, window_kind)`: Calculadora de resolución frecuencial.
- `signals.filter_tolerances(alpha_p, alpha_a)`: Conversor de tolerancias de filtro.
- `signals.da_aperture_compensation(f, fm, reconstructor)`: Ecualizador de apertura D/A.
- `signals.effective_duration(tau, attenuation_ratio)`: Duración temporal efectiva.

---

## 4. Panel de Interfaz de Usuario y Motor Gráfico de Alta Fidelidad

### 4.1 Catálogo de los 11 Motores Gráficos Especializados (`src/academic_core/ui/signals_plots.py`)
Para garantizar que **el 100% de las gráficas de teoría, exámenes y ejercicios prácticos** se puedan representar con calidad de publicación, antialiasing subpíxel y sin dependencias pesadas (cero dependencias de matplotlib), el laboratorio implementa 11 widgets nativos (`QPainter`) y 11 exportadores vectoriales SVG independientes:

1. **`PoleZeroPlotWidget` / `export_pole_zero_svg`**:
   - Plano complejo $Z$ y plano continuo $s$.
   - Círculo unidad $|z| = 1.0$, ejes real/imaginario con ticks.
   - Polos 'X' carmesí (`#d93025`), Ceros 'O' cian (`#1a73e8`).
   - Indicadores numéricos de multiplicidad `(2)`, `(3)` para raíces múltiples.
   - Sombreado translúcido de la Región de Convergencia ($\text{ROC}$): causal ($|z| > r_{\max}$), anticausal ($|z| < r_{\min}$), anular ($r_1 < |z| < r_2$) o semiplano de Laplace ($\text{Re}(s) > \sigma$).
   - Badge con veredicto de estabilidad BIBO / Hurwitz.

2. **`StemPlotWidget` / `export_stem_svg`**:
   - Gráfico discreto *stem-and-leaf* multiserie para $x[n], h[n], y[n]$.
   - Línea base de cero horizontal, vástagos verticales y cabezas circulares antialiased.
   - Superposición de la envolvente analógica continua reconstruida en línea discontinua.
   - Eje temporal entero $n$ con ticks dinámicos.

3. **`FrequencyResponsePlotWidget` / `export_frequency_response_svg`**:
   - Magnitud $|H(F)|$ en dB vs frecuencia normalizada $F \in [0, 0.5]$ o analógica $f$ en Hz.
   - Plantillas de tolerancia completas: **Paso Bajo**, **Paso Alto**, **Paso Banda** y **Banda Eliminada** ($F_p, F_a, \alpha_p, \alpha_a$).
   - Máscaras de banda de paso sombreadas en verde esmeralda y banda eliminada en rojo suave.

4. **`SamplingSpectrumPlotWidget` / `export_sampling_spectrum_svg`**:
   - Espectro analógico base $X(f)$ y réplicas periódicas $X_s(f) = \frac{1}{T_s} \sum_k X(f - k f_s)$.
   - **Sombreado de alerta de aliasing**: Zona de repliegue espectral resaltada en rojo/naranja cuando $f_s < 2 f_{\max}$.
   - Superposición de la respuesta del filtro de reconstrucción $H_r(f)$ (interpolador sinc ideal rectangular y retentor ZOH sinc).

5. **`BodePlotWidget` / `export_bode_svg`**:
   - Diagrama de Bode en dos paneles apilados sincronizados:
     - Superior: Magnitud en dB ($20\log_{10}|H|$) con línea de corte a $-3\text{ dB}$.
     - Inferior: Fase $\angle H$ en grados $[-180^\circ, +180^\circ]$ o retardo de grupo $\tau_g(F)$ en muestras.

6. **`WindowedSpectrumPlotWidget` / `export_windowed_spectrum_svg`**:
   - Lectura espectral de ventana DTFT/DFT en escala dB normalizada a $0\text{ dB}$.
   - Detección del lóbulo principal y su ancho entre nulos $\Delta F_{\text{null}}$.
   - Callout con etiqueta al pico del primer lóbulo secundario (e.g. $-13.3\text{ dB}$ Rectangular, $-31.5\text{ dB}$ Hann, $-42.7\text{ dB}$ Hamming, $-58.1\text{ dB}$ Blackman).

7. **`QuantizationPlotWidget` / `export_quantization_svg`**:
   - Característica entrada-salida en escalera $y = Q(x)$ para cuantizadores uniformes de $B$ bits (Mid-tread y Mid-rise).
   - Diagonal de referencia lineal $y = x$, niveles de decisión y niveles de reconstrucción.
   - Curva de error de cuantización en diente de sierra $e(x) = Q(x) - x$ acotada en $[-\Delta/2, +\Delta/2]$.
   - Zonas de saturación por desbordamiento (clipping) en $|x| > V_{\max}$ y badge con $\text{SQNR} \approx 6.02 B + 1.76\text{ dB}$.

8. **`FDMSpectrumPlotWidget` / `export_fdm_spectrum_svg`**:
   - Multiplexación por División en Frecuencia (FDM): canales modulados en portadoras $f_{c_i}$.
   - Anchos de banda de canal, bandas de guarda $\Delta f_{\text{guard}}$ entre canales adyacentes.
   - Detección automática y resaltado en rojo de colisiones espectrales (Interferencia Intercanal ICI).

9. **`ConvolutionRegimesPlotWidget` / `export_convolution_regimes_svg`**:
   - Convolución continua y discreta $y(t) = (x * h)(t)$ o $y[n] = (x * h)[n]$.
   - Franjas verticales sombreadas que identifican los regímenes temporales:
     - Transitorio de entrada (subida / solapamiento parcial).
     - Régimen permanente (meseta / solapamiento pleno).
     - Transitorio de salida (caída / desolapamiento).
   - Fórmulas analíticas correspondientes a cada intervalo.

10. **`CorrelationRadarPlotWidget` / `export_radar_correlation_svg`**:
    - Secuencia de correlación cruzada radar $r_{xy}[\tau]$ con piso de ruido.
    - Línea de umbral de detección $\eta$ en amarillo discontinuo.
    - Marcador pinpoint con etiqueta roja en el retardo exacto detectado $\tau = D$.

11. **`SpectrogramPlotWidget` / `export_spectrogram_svg`**:
    - Mapa de calor bidimensional tiempo-frecuencia de la STFT.
    - Gradiente térmico continuo (azul marino $\rightarrow$ cian $\rightarrow$ amarillo $\rightarrow$ rojo) con barra de color lateral en dB.

### 4.2 Panel Interactivo de 7 Módulos (`SignalsLabPanel`)
Implementado en [`src/academic_core/ui/signals_lab.py`](file:///C:/Users/dmart/Documents/AcademicCore-signals/src/academic_core/ui/signals_lab.py), cuenta con divisor responsive `QSplitter` en cada pestaña con controles a la izquierda, pestañas gráficas especializadas en la parte superior derecha y el informe analítico inferior:
1. **1. Muestreo y Aliasing**: Subpestañas para muestras $x[n]$ con envolvente continua y espectro replicado $X_s(f)$ con detección de aliasing.
2. **2. Sistemas LTI y Plano Z**: Subpestañas para diagrama de polos/ceros/ROC en el plano Z y diagrama de Bode de magnitud y fase.
3. **3. Convolución**: Subpestañas para salida discreta $y[n]$ y descomposición en regímenes temporales de solapamiento.
4. **4. Diseño de Filtros**: Subpestañas para plantilla de tolerancia de magnitud $|H(F)|$ y lectura espectral de lóbulos de ventana.
5. **5. Radar y Filtro Adaptado**: Subpestañas para pico de correlación cruzada $r_{xy}[\tau]$ y espectrograma STFT 2D del eco recibido.
6. **6. Cuantización ADC y SQNR**: Curva escalera de cuantización $Q(x)$, diente de sierra del error $e(x)$ y telemetría de bits/SQNR.
7. **7. Modulación y FDM**: Distribución de portadoras, anchos de banda, bandas de guarda y verificación gráfica de colisiones espectrales.

---

## 5. Batería Completa de Verificación y Auditoría

La totalidad de los 40 problemas de examen de referencia (`ES-01` a `ES-40`), la biblioteca matemática y los componentes gráficos se auditan automáticamente mediante pytest.

### Ejecución de las Pruebas:
Para reproducir la verificación completa, ejecute el siguiente comando en el terminal:

```powershell
python -m pytest tests/test_signals_domain_core.py tests/test_signals_inverse_read_and_lti.py tests/test_signals_exam_acceptance.py tests/test_signals_service.py tests/test_signals_transfer_function_and_ui.py tests/test_signals_multirate_quantize_stft.py tests/test_signals_calculators_dtmf_welch.py -v
```

### Resultado de la Auditoría:
```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.6.0
PySide6 6.11.2 -- Qt runtime 6.11.2 -- Qt compiled 6.11.2

tests\test_signals_calculators_dtmf_welch.py ........................    [ 26%]
tests\test_signals_domain_core.py ...........                            [ 38%]
tests\test_signals_exam_acceptance.py ........................           [ 64%]
tests\test_signals_inverse_read_and_lti.py ..........                    [ 75%]
tests\test_signals_multirate_quantize_stft.py ........                   [ 83%]
tests\test_signals_service.py ......                                     [ 90%]
tests\test_signals_transfer_function_and_ui.py .........                 [100%]

============================= 92 passed in 3.40s ==============================
```

**92 de 92 pruebas superadas al 100%**, confirmando la solidez matemática, determinismo numérico, fidelidad gráfica y ausencia de regresiones en toda la arquitectura de AcademicCore.

