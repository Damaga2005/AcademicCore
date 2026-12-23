# Motor de Dominio: Señales y Sistemas (`academic_core.domain.signals`)

> **Referencia completa y detallada**: Consulte la documentación maestra en [`docs/labs/SIGNALS_LAB_README.md`](../../../../docs/labs/SIGNALS_LAB_README.md) y la especificación de diseño en [`docs/labs/SIGNALS_LAB.md`](../../../../docs/labs/SIGNALS_LAB.md).

Este paquete implementa el motor matemático puro de Señales y Sistemas para AcademicCore, cumpliendo con la especificación de la asignatura *Senyals i Sistemes* (230913) y *Tractament del Senyal* (230918) de la Universitat Politècnica de Catalunya (UPC - ETSETB / EEBE).

---

## 1. Principios de Diseño
- **Matemáticas puras y deterministas**: Algoritmos numéricos y simbólicos generales con núcleo en Python puro (`BackendAdapter` desacoplado de NumPy); los módulos simbólicos y de extremos de DTFT usan SymPy.
- **Cero memorización**: Los exámenes oficiales constituyen un banco de pruebas de aceptación (casos `ES-01` a `ES-40`), nunca soluciones *hardcodeadas*.
- **Recuentos históricos, no certificación vigente**: 91 pruebas en el snapshot 2026-10-16; 186 pruebas en 14 ficheros ejecutadas localmente el 2026-10-23; 4294 (con arquitectura) el 2026-12-23. Estado vigente: [`SIGNALS_ESTADO.md`](../../../../docs/labs/SIGNALS_ESTADO.md). Repetir la suite sobre el commit que se quiera certificar. Auditoría: [`SIGNALS_LAB_AUDIT_2026-12-11.md`](../../../../docs/labs/SIGNALS_LAB_AUDIT_2026-12-11.md).

---

## 2. Mapa de Módulos del Dominio

Selección de módulos; el paquete tiene 97. El catálogo generado de funciones está en [`SIGNALS_FUNCTION_INVENTORY.md`](../../../../docs/labs/SIGNALS_FUNCTION_INVENTORY.md). Las entradas no válidas de las funciones públicas fallan con `SignalsError`.

| Módulo | Descripción y Capacidades Clave |
| :--- | :--- |
| [`model.py`](model.py) | Modelos inmutables de `Signal`, `Axis` y tipos `SignalKind.ANALOG_MODEL` y `SignalKind.DIGITAL`. |
| [`backend.py`](backend.py) | Adaptador numérico transparente (`BackendAdapter`, `backend`) con Cooley-Tukey FFT, IDFT, convolución polinómica y fase continua. |
| [`library.py`](library.py) | Biblioteca de señales analógicas y discretas: delta, escalón, pulsos rectangulares, triangulares, sinc normalizada, exponenciales, senos, cosenos y dientes de sierra. |
| [`conv.py`](conv.py) | Conversiones de frecuencia ($f \leftrightarrow F \leftrightarrow k$), decibelios, frecuencias aparentes por aliasing y soporte de convolución. |
| [`conv_view.py`](conv_view.py) | Convolución lineal y circular discreta, regímenes temporales transitorio y permanente. |
| [`lti.py`](lti.py) | Comprobador de linealidad, invarianza temporal, causalidad y estabilidad BIBO; modelo de eco FIR, cancelador inverso IIR y reverberadores. |
| [`transfer_function.py`](transfer_function.py) | `TransferFunctionZ` y `TransferFunctionS`, raíces complejas de Durand-Kerner, estabilidad, Bode, expansión en fracciones `residuez` y series de Fourier. |
| [`rational_z.py`](rational_z.py) | Polinomios en $z^{-1}$ con fracciones exactas: producto, división, factor común y factores repetidos. |
| [`system_text.py`](system_text.py) | Lee un sistema escrito (ecuación en diferencias, $h[n]$ o $H(z)$) y su entrada; rechaza los no lineales o variantes diciendo por qué. |
| [`system_analysis.py`](system_analysis.py) | Polos y ceros con multiplicidad, $h[n]$ en forma cerrada, $\sum|h[n]|$, extremos de $|H(F)|$, retardo de grupo, fase lineal e inverso. |
| [`continuous_text.py`](continuous_text.py) | Lee $x(t)$ escrita como en clase (Π, Λ, u, δ, sinc, cos, exp, $|t|$, potencias) y la pasa a trozos exactos. |
| [`piecewise_exponential.py`](piecewise_exponential.py) | Señales a trozos $\sum c\,t^m e^{st}$: producto, desplazamiento, repetición periódica e integrales en forma cerrada. |
| [`exact_fourier.py`](exact_fourier.py) | Transformada, coeficientes $a_k$, energía, potencia y autocorrelación sin muestrear, y por la tabla. |
| [`piecewise_sequence.py`](piecewise_sequence.py) | Señales discretas a trozos $\sum c\,n^m a^n$, con listas, $p_L$, $u[-n]$ y $a^{|n|}$; exactas si los números son racionales. |
| [`closed_convolution.py`](closed_convolution.py) | Convolución y correlación en forma cerrada por tramos, en $n$ y en $t$. |
| [`band_plan.py`](band_plan.py) | Reparto de bandas en FDM con racionales: $f_m$ mínima, solapes, márgenes de las portadoras y recuperación. |
| [`dft_model.py`](dft_model.py) | Leer una DFT: $L$ por los ceros con su intervalo, y portadora, tono y amplitudes con un multiplexor delante. |
| [`filter_spec.py`](filter_spec.py) | De una plantilla al filtro FIR o IIR más pequeño que la cumple, medido, en secciones y con los coeficientes redondeados. |
| [`gray_ber.py`](gray_ber.py) | BER exacta de M-PSK y M-QAM con etiquetas Gray, y los símbolos con su etiqueta. |
| [`eye_pattern.py`](eye_pattern.py) | Diagrama de ojo de una PAM con coseno alzado, medido sobre las trazas. |
| [`line_codes.py`](line_codes.py) | Diez códigos de línea: niveles, espectro con bits al azar y rachas sin cambios. |
| [`pcm.py`](pcm.py) | Cuantificar con escalón uniforme o con las leyes µ y A, con el ruido previsto. |
| [`rate_change.py`](rate_change.py) | Cambiar fm por L/M: filtro de Kaiser con la atenuación pedida y cuentas en polifase. |
| [`window_measure.py`](window_measure.py) | Ocho ventanas medidas (lóbulos, ruido, pérdida entre bins) y si separan dos tonos. |
| [`pulse_compression.py`](pulse_compression.py) | Pulsos codificados, filtro adaptado y probabilidad de acertar el eco. |
| [`sound_map.py`](sound_map.py) | Espectrograma de un sonido, cambio de $f_m$ con filtro ideal y teclas DTMF dentro de una grabación. |
| [`sampling_rules.py`](sampling_rules.py) | Plegado de frecuencias, $f_m$ válidas para una banda (también paso banda) y caída del convertidor D/A. |
| [`fir_design.py`](fir_design.py) | Síntesis FIR por ventanas y muestreo en frecuencia, estimador Bellanger/Herrmann, clasificador de fase lineal (Tipos I a IV). |
| [`iir_design.py`](iir_design.py) | Síntesis IIR por bilineal con prewarping, órdenes de Butterworth, Chebyshev I y Cauer/Elíptico (con integrales AGM exactas), secciones SOS y `sv_iir_d2`. |
| [`windows.py`](windows.py) | Ventanas (Rectangular, Triangular, Hann, Hamming, Blackman, Kaiser con $I_0$ de Bessel), medidas analíticas y ganancia coherente. |
| [`sampling.py`](sampling.py) | Muestreo ideal, evaluación del teorema de Nyquist, frecuencias aparentes y reconstructor continuo (sinc, ZOH, triangular). |
| [`spectrum.py`](spectrum.py) | Espectro DFT/FFT calibrado con frecuencias ordinarias y normalizadas, detector de picos armónicos y función canónica `sv_trf`. |
| [`spectral_read.py`](spectral_read.py) | Inferencia inversa de problemas de examen: determinación de familia de ventana, longitud $L$, amplitudes y frecuencias a partir de lecturas de picos y ceros. |
| [`spectral_model.py`](spectral_model.py) | Núcleo continuo de Dirichlet $D_L(F)$ y evaluación de fugas espectrales (*spectral leakage*). |
| [`matched.py`](matched.py) | Filtro adaptado óptimo $h[n] = s^*[L-1-n]$, correlación cruzada y detección de retardo de canal (el Doppler radar está en `radar_doppler.py`). |
| [`modulation.py`](modulation.py) | Modulación por portadora coseno y demodulación coherente (las variantes AM están en `trs_analog.py`), multiplexación FDM y comprobador de solape modular. |
| [`multirate.py`](multirate.py) | Diezmado ($M$) con filtro anti-aliasing sinc-Hamming, interpolación ($L$) con filtro anti-imaging y remuestreo racional ($L/M$). |
| [`quantize.py`](quantize.py) | Cuantizador uniforme de $B$ bits (mid-tread/mid-rise), paso $\Delta$, potencia teórica $\Delta^2/12$, SQNR real vs teórica ($6.02 B + 1.76\text{ dB}$) y ENOB. |
| [`fir_parks_mcclellan.py`](fir_parks_mcclellan.py) | Diseno FIR Parks-McClellan (Remez minimax, tipos I/II, busqueda de longitud minima). |
| [`iir_prototypes.py`](iir_prototypes.py) | Prototipos analogicos completos (Butterworth, Chebyshev I/II, eliptico con funciones elipticas propias) y diseno digital LP/HP/BP/BS a SOS. |
| [`polyphase_multirate.py`](polyphase_multirate.py) | Multirrate polifasico (ramas nobles) y caracterizacion de aliasing/imagenes. |
| [`stochastic_processes.py`](stochastic_processes.py) | Procesos discretos TRS-1: AR/MA/ARMA sembrados, autocorrelacion, Toeplitz, PSD teorica, ergodicidad. |
| [`signal_detection.py`](signal_detection.py) | Deteccion TRS-2: binaria/M-aria MAP/ML, ROC, coloreado por blanqueo, energia no coherente, Monte Carlo. |
| [`parameter_estimation.py`](parameter_estimation.py) | Estimacion TRS-3: amplitud/fase/frecuencia/retardo ML-MAP-LS, CRB, AR Yule-Walker/Burg/covarianza, canal LS/MMSE. |
| [`wiener_filtering.py`](wiener_filtering.py) | Filtrado de Wiener TRS-4: Hopf causal/no causal, prediccion, cancelacion y espectral. |
| [`adaptive_filtering.py`](adaptive_filtering.py) | Filtrado adaptativo TRS-5: LMS/NLMS/RLS, misadjustment, identificacion y cancelacion. |
| [`discrete_transforms.py`](discrete_transforms.py) | DCT-II ortonormal, KLT/PCA, wavelets Haar/db2 y banco QMF con reconstruccion perfecta. |
| [`media_compression.py`](media_compression.py) | Compresion de imagen DCT (JPEG), video DCT/DPCM, audio DCT y LPC de voz. |
| [`fixed_point_dsp.py`](fixed_point_dsp.py) | Punto fijo DSP: formatos Q, redondeo/overflow, FIR/biquad enteros, ciclos limite y coste. |
| [`channel_coding.py`](channel_coding.py) | FEC: convolucional+Viterbi, Hamming, LDPC (PEG+BP), polar SC y turbo BCJR. |
| [`carrier_symbol_synchronization.py`](carrier_symbol_synchronization.py) | Sincronizacion: Kay CFO, PLL, Gardner y busqueda ML de timing. |
| [`ofdm_modulation.py`](ofdm_modulation.py) | OFDM: IFFT/CP, multipath, pilotos LS/MMSE, CFO por CP, PAPR/clipping y BER. |
| [`mimo_communications.py`](mimo_communications.py) | MIMO: capacidad/waterfilling, precodificacion MRT/ZF/MMSE, Alamouti y diversidad MRC. |
| [`sensor_array_processing.py`](sensor_array_processing.py) | Arrays: DAS/MVDR, DoA, TDOA y Kalman de fusion. |
| [`stft.py`](stft.py) | Transformada de Fourier de Tiempo Reducido (STFT) 2D y espectrograma de potencia en decibelios. |
| [`dtmf.py`](dtmf.py) | Señalización dual ITU-T Q.23 (16 teclas) y detector de tonos por algoritmo de Goertzel con validación de *twist*. |
| [`welch.py`](welch.py) | Estimador de densidad espectral de potencia (PSD) promediando periodogramas sobre tramas solapadas con verificación de Parseval. |
| [`calculators.py`](calculators.py) | Calculadoras rápidas C4 a C23: decibelios amplitud/potencia, resolución espectral, tolerancias $\alpha \leftrightarrow \delta$, compensador D/A y duración efectiva. |
| [`errors.py`](errors.py) | Códigos de error y excepciones tipadas `SignalsError` con `SignalsStatus`. |
| [`__init__.py`](__init__.py) | Exportador centralizado de la API pública del dominio. |

---

## 3. Ejemplo de Uso Rápido en Python

```python
from academic_core.domain.signals import (
    cosine_n,
    linear_convolve_discrete,
    TransferFunctionZ,
    solve_inverse_spectrum,
    WindowKind,
)

# 1. Convolución de dos señales discretas
x = cosine_n(A=1.0, F=0.1, count=20)
h = cosine_n(A=0.5, F=0.1, count=10)
conv_res = linear_convolve_discrete(x, h)
print(f"Longitud de salida: {conv_res.signal.axis.count}")  # 29 muestras

# 2. Análisis en el plano Z y descomposición en fracciones parciales
# H(z) = (1 - 0.2 z^-1) / (1 - 0.8 z^-1 + 0.15 z^-2)
tf_z = TransferFunctionZ(b=[1.0, -0.2], a=[1.0, -0.8, 0.15])
print(f"Polos en el plano Z: {tf_z.poles()}")  # 0.5 y 0.3
print(f"¿Es estable?: {tf_z.is_stable}")    # True (ambos dentro del círculo unidad)

res = tf_z.residues()
print(f"Fórmula cerrada: {res.formula_text}")  # h[n] = -0.5000 * (0.3000)^n * u[n] + 1.5000 * (0.5000)^n * u[n]

# 3. Inversión espectral de examen
inv = solve_inverse_spectrum(
    N=512,
    peaks=[(128, 20.0)],
    nulls=[144],
    fm=1000.0,
)
print(f"Ventana identificada: {inv.window_kind.value}, L estimado: {inv.L}")  # RECTANGULAR, 32
```

---

## 4. Ejecución de Pruebas

```powershell
python -m pytest tests/test_signals_*.py -v
```
Verifica la suite de señales vigente sobre este commit (ver `SIGNALS_COVERAGE_MATRIX.md` en docs/labs para la cifra ejecutada).
