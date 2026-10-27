# Gate: CI-9 ola 40 — ruido de transistores y correlado, Σ-Δ, pipeline de 1,5 bits, jitter, metaestabilidad y LDO

Fecha: 2026-10-27 · Spec: §10.12–§10.15 · Rama: `claude/ci9-cierre-subolas`.
Cierra el §4 del gate CI9-35.

**Estado: hecha en su alcance**, salvo lo declarado en §3.

## 1. Matriz

| Ítem | Implementación | Segundo camino | Oráculo de las pruebas | Resultado |
|---|---|---|---|---|
| Ruido de BJT (granalla IC/IB, flicker) | `analiza_ruido(transistores=…)` | cuadratura con la mitad de paneles | fórmulas cerradas; **ngspice `.noise`** con BJT Gummel-Poon real | 1e-12; ngspice 1e-5 |
| Ruido de MOS (canal, flicker) | idem; formas `cox_l2` (SPICE2) y `wl_cox2` (MOS1 de ngspice) | idem | fórmulas; **ngspice** MOS nivel 1 | 1e-12; 1e-5 |
| Ruido correlado en–in | `opamps={…, "rho": ρ}` | término cruzado 2ρ·Re(T·T*) | fórmula (5 ρ); **ngspice** con una resistencia de ruido repartida por H y F | 1e-12; 1e-4 |
| Σ-Δ orden 1/2, multibit | `conversion_ad_ext.sigma_delta_general` | identidad exacta `Y = z⁻¹U + (1−z⁻¹)^L·E` (Fraction) | **numpy** (misma simulación en coma flotante, 0,5 dB); pendiente con la OSR (> 6 y > 12 dB/oct); mejora por bit (3–9 dB); inestabilidad declarada | ver pruebas |
| Pipeline 1,5 b con corrección digital | `adc_pipeline_15` | residuos en rango y cota de error | álgebra exacta del residuo; 400 entradas con offsets aleatorios < Vref/4; mutación con 0,35 V | exacto |
| Jitter | `snr_jitter` | exacta `−10·log(2(1−e^{−s²/2}))` y Monte Carlo en Decimal | **numpy** 10⁶ muestras | 0,02 dB |
| Metaestabilidad | `metaestabilidad` | Monte Carlo del tiempo de regeneración | **numpy** 10⁷ | 5σ |
| PSRR del LDO en f | `ldo.psrr_ldo` | MNA de alterna; estabilidad por polos | **sympy** nodales; **ngspice** | 1e-25; 1e-6 dB |
| Transitorio de carga del LDO | `ldo.transitorio_carga_ldo` | F8-L (h y h/2, orden 2 medido, Richardson) frente a **Talbot** (inversa de Laplace); valor final | **ngspice** `.tran` | pico a 1e-4 (ngspice); Talbot ↔ ngspice 1e-6 |

## 2. Hallazgos

1. Los valores por defecto del LDO de la ola 35 (ESR = 0,1 Ω) dan un lazo
   **inestable** (MF ≈ −3°): ahora el PSRR lo marca y el transitorio se
   niega (falla cerrado).
2. El pico de la caída se da por la inversa exacta (Talbot), no por la
   muestra de F8-L, que lleva ~1 % de error trapezoidal con esos pasos.
3. ngspice MOS1 usa `KF·ID^AF/(f·W·L·Cox²)`, no la forma de SPICE2.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola40_sistemas.py -q -n 4` | **29 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola40_ngspice.py -q -n 4` (ngspice 42) | **6 passed** |
| regresión `ci9_10_sistemas`, `ci9_10_ngspice` | **32 passed** |

## 4. Lo que no está probado / fuera de alcance

- Σ-Δ de orden > 2; el SQNR del modelo lineal sigue siendo informativo.
- El ruido del LDO; el PSRR del amplificador de error.
- **Fuera de alcance**: el lado digital de los ADC (FSM del SAR,
  codificadores, decimador) es de `DIGITAL_DESIGN_LAB` §22.6 (AGENTS.md: no
  se modifica otro Lab sin alcance explícito).
