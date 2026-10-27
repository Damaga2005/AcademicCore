# Gate: CI-9.10 (ola 35) — ruido, referencias, PLL y conversión A/D-D/A

Fecha: 2026-10-26 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.12–§10.15, CI-AN-46 a 56 ·
Rama: `claude/ci9-cierre-subolas`.

**Estado: hecha en su alcance.**

## 1. Matriz

| Ítem | Implementación | Segundo camino del dominio | Oráculo de las pruebas | Estado |
|---|---|---|---|---|
| Ruido de un **circuito completo** con tabla de contribuciones (la «laguna L9» de la matriz) | `ruido_circuito.analiza_ruido` (**nuevo**), en la UI («Ruido del circuito…») | cuadratura con la mitad de paneles (falla cerrado si difiere > 1e-6) | cerradas de libro: R sola (1,29 µV del spec), `√(kT/C)` en un RC, cada fuente del no inversor; **ngspice `.noise`** (3 circuitos, 1e-3) | hecho |
| Esquina 1/f, Rs óptima, ruido total de entrada y su paso a la salida | `ruido_entrada_opamp` (**nuevo**) | integral numérica frente a cerrada; mínimo de F en Rs_opt | cerrada a 1e-12 | hecho |
| Ruido de cuantización y SNR de sistema | `snr_sistema` (**nuevo**) | suma de SNR parciales en dB | fórmula a 1e-12 | hecho |
| Figura de ruido y Friis (CI-AN-47), bandgap (48), reguladores (49), PLL (50), LSB/SQNR/ENOB (51), DAC (52), INL/DNL (54), anti-alias (55), S&H (56) | existentes | los suyos | ejemplos del spec en `test_circuits_ci9_11_catalogo.py`; PLL contra **scipy `solve_ivp`** | existente |
| Compensación del LDO con Cout y ESR | `ldo.compensacion_ldo` (**nuevo**) | cruce por bisección de \\|T\\| = 1 y fase por arcotangentes frente a `control.margins` | **scipy `brentq`** (5 ESR, 1e-6°) y bordes de la ventana de ESR | hecho |
| ADC SAR, flash, pipeline | `conversion_ad` (**nuevo**) | SAR ↔ flash ↔ pipeline ↔ ⌊Vin·2^N/Vref⌋ | conteo entero (N = 1, 3, 8, 12; 200 entradas); ejemplo del spec 163 = 10100011₂ | hecho |
| Doble rampa (T2 = T1·Vin/Vref, sin RC) | `adc_doble_rampa` | otro RC | — | hecho |
| Σ-Δ de primer orden | `sigma_delta` | amplitud en banda y media nula | **numpy** (misma simulación en coma flotante, 1e-6 dB) | hecho; **la fórmula del SQNR es aproximada** (ver §2) |
| DAC∘ADC ≤ LSB/2 y SNR por FFT ≈ 6,02N + 1,76 | `reconstruccion` | FFT certificada | **numpy** FFT (1e-6 dB) | hecho |

## 2. Hallazgo: la fórmula del SQNR del Σ-Δ no es un criterio

La primera versión exigía «SQNR medido a menos de 3 dB del teórico». Un
barrido con numpy (A de 0,1 a 0,7, OSR de 8 a 64) da diferencias de **−2 a
+6,3 dB**: la fórmula es la del modelo lineal (ruido de cuantización blanco),
que con un cuantizador de 1 bit de primer orden no vale (ruido tonal). La
verificación pasa a ser de la simulación (la componente en banda reproduce la
amplitud al 1 %; la salida no tiene continua) y la diferencia se informa.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_10_sistemas.py -q` | **29 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_10_ngspice.py -q` (ngspice 42) | **3 passed** |

## 4. Lo que no está probado

Ruido de transistores (shot/flicker de BJT y MOS dentro del circuito); ruido
correlacionado; Σ-Δ de orden superior y multibit; pipeline de 1,5 bits con
corrección digital; jitter y metaestabilidad; PSRR del LDO en frecuencia y su
transitorio de carga; el lado digital de los ADC (es de `DIGITAL_DESIGN_LAB`).

## 5. Cierre (ola 40, 2026-10-27)

Ver `GATE-CIRCUITS-LAB-CI9-40.md`. Hallazgo: los valores por defecto de
`compensacion_ldo` dan MF ≈ −3° (inestable); ahora el PSRR lo marca y el
transitorio se niega.
