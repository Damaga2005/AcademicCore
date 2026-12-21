# Auditoría integral de trazabilidad — Digital Design Lab

Registro consolidado de pendientes: [DIGITAL_DESIGN_PENDING_GAPS.md](DIGITAL_DESIGN_PENDING_GAPS.md).  
**Base auditada:** rama `diseno-digital` (2026-12-17).  
**Autoridad:** [DIGITAL_DESIGN_LAB.md](DIGITAL_DESIGN_LAB.md) §§1–23, matrices `DIGITAL_DL0_MATRIX.md`…`DIGITAL_DL14_MATRIX.md`, [DIGITAL_DL14_DL23_MATRIX.md](DIGITAL_DL14_DL23_MATRIX.md) y `GATE-F8Q-DIGITAL-ENGINE.md`.

## 1. Separación de productos

1. **Motor F8-Q + analizador lógico** (`domain/circuits/digital/`): permanece intacto y certificado para su alcance histórico Q7.
2. **Digital Design Lab ampliado (DL-0…DL-23)** (`domain/digital/`, `application/digital*`, `ui/digital*`): implementado de forma separada sin degradar F8-Q, verificado con `test_paquete_digital_puro_y_sin_float` (cero `float` en dominio) y `test_architecture.py`.

## 2. Estado real por fases DL-0…DL-23

| Fase | Entregable | Evidencia en `diseno-digital` | Estado |
|---|---|---|---|
| **DL-0** | BoolExpr, parser, tabla, canónicas, DRC | `domain/digital/boolean/`, `drc.py`, `test_dl0_*` | **Implementada y verificada** |
| **DL-1** | Álgebra paso a paso y leyes | `boolean/laws.py`, `rewrite.py`, `simplify.py`, `test_dl1_*` | **Implementada y verificada** |
| **DL-2** | Karnaugh, QM/Petrick, Espresso, síntesis | `boolean/kmap.py`, `qm.py`, `espresso.py`, `synth.py`, `test_dl2_*` | **Implementada y verificada** |
| **DL-3** | Editor visual avanzado | `ui/digital_editor.py`, `esquema.py`, `test_dl3_*` | **Implementada y verificada** |
| **DL-4** | Equivalencia, BDD/SAT, contraejemplos, testbench | `boolean/equiv.py`, `bdd.py`, `sat.py`, `testbench.py`, `test_dl4_*` | **Implementada y verificada** |
| **DL-5** | Motor 5 valores (X/Z/U), retardos, carreras, VCD | `domain/digital/digital2/`, `test_dl5_*` | **Implementada y verificada** |
| **DL-6** | Calculadoras digitales (bases, C2, IEEE 754, códigos) | `domain/digital/calc/`, `ui/digital_calc_view.py`, `test_dl6_*` | **Implementada y verificada** |
| **DL-7** | Explicación y retroceso paso a paso | `digital2/pasos.py`, `ui/digital_step_view.py`, `test_dl7_*` | **Implementada y verificada** |
| **DL-8** | Latches, flip-flops, FSM, STA, metaestabilidad | `domain/digital/seq/`, `ui/digital_seq_view.py`, `test_dl8*` | **Implementada y verificada** |
| **DL-9** | Biblioteca MSI y bloques aritméticos | `msi.py`, `msi_retardos.py`, `test_dl9_*` | **Implementada y verificada** |
| **DL-10** | BLIF, PLA, CSV, VCD, informes | `domain/digital/formatos/`, `digital_intercambio.py`, `test_dl10_*` | **Implementada y verificada** |
| **DL-11** | Imagen → circuito / tabla / K-map / expresión | `lectura.py`, `lectura_esquema.py`, `vision*.py`, `test_dl11_*` (5/5 tipos ≥ 80 %) | **Implementada y verificada (aceptado ≥ 80 %)** |
| **DL-12** | Persistencia, proyectos, ejercicios y adaptativo | `ejercicios.py`, `adaptativo.py`, `digital_proyectos.py`, `test_dl12_*` | **Implementada y verificada** |
| **DL-13** | Pulido, accesibilidad, idioma, rendimiento | `mensajes.py`, `test_dl13_*` | **Implementada y verificada** |
| **DL-14** | Secuencial avanzado (A asíncronos, B análisis, C MSI, D contadores) | `seq/fundamental.py`, `seq/contadores.py`, `seq/analisis_circuito.py`, `msi_diseno.py`, `ui/digital_avanzado_view.py`, `test_dl14_*` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-15** | CMOS y temporización avanzada | `cmos.py`, `temporizacion_avanzada.py`, `ui/digital_avanzado_view.py`, `test_dl15_cmos_temporizacion.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-16** | ASM, camino de datos, microprogramación, FSM concurrentes | `seq/asm.py`, `ui/digital_avanzado_view.py`, `test_dl16_asm.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-17** | Memorias, decodificación, PLA y LUT | `memorias_pld.py`, `ui/digital_avanzado_view.py`, `test_dl17_memorias_pld.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-18** | Plantilla de ejercicios con gráfica y corrector por eventos | `ejercicios_grafica.py`, `ui/digital_avanzado_view.py`, `test_dl18_ejercicios_grafica.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-19** | Scan, BIST, clock gating, pipelining, CDC | `test_consumo_pipe.py`, `ui/digital_avanzado_view.py`, `test_dl19_test_consumo_pipe.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-20** | Procesado digital hardware (Qm.n, FIR, CORDIC, SAR, UART/SPI/I2C, LMS) | `dsp_hw.py`, `ui/digital_avanzado_view.py`, `test_dl20_dsp_hw.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-21** | CPU educativa, caché, memoria virtual e interrupciones | `cpu_educativa.py`, `jerarquia_memoria.py`, `ui/digital_avanzado_view.py`, `test_dl21_arquitectura.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-22** | Códigos como hardware (Hamming/SECDED, CRC LFSR vs GF(2)) | `codigos_hw.py`, `ui/digital_avanzado_view.py`, `test_dl22_codigos_hw.py` | **Implementada y verificada (dominio + UI Qt)** |
| **DL-23** | Placa DE2 virtual y Prácticas 0–3 (`Nucli_P1`, `calc`, `jocDE2`) | `placa_de2.py`, `ui/digital_de2_view.py`, `test_dl23_placa_de2.py`, `test_dl14_dl23_ui.py` | **Implementada y verificada (dominio + UI Qt)** |

## 3. Límites de esta auditoría

- Todas las pruebas de `DL-14..DL-23` (dominio + Qt offscreen + ES/EN) se ejecutaron localmente (`pytest` en Windows/Python 3.14), junto con `test_paquete_digital_puro_y_sin_float`, `test_dl11_umbral_aceptacion.py` y `test_architecture.py`.
- No se ha ejecutado CI en GitHub.
- Ningún módulo implementado genera ni valida VHDL/Verilog (decisión D11).
