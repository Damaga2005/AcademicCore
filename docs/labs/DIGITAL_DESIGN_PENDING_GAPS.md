# Registro consolidado de pendientes — Digital Design Lab

**Corte documental:** 2026-12-17.  
**Rama auditada:** `diseno-digital` (sobre F8-Q certificado intacto en `src/academic_core/domain/circuits/`).  
**Fuentes:** [DIGITAL_DESIGN_LAB.md](DIGITAL_DESIGN_LAB.md) §§1–23, [DIGITAL_DESIGN_TRACEABILITY_AUDIT.md](DIGITAL_DESIGN_TRACEABILITY_AUDIT.md), matrices [DIGITAL_DL0_MATRIX.md](DIGITAL_DL0_MATRIX.md)…[DIGITAL_DL14_MATRIX.md](DIGITAL_DL14_MATRIX.md) y [DIGITAL_DL14_DL23_MATRIX.md](DIGITAL_DL14_DL23_MATRIX.md).

> La certificación F8-Q sigue separada e intacta (`src/academic_core/domain/circuits/` no se modifica). Cada capacidad nueva mantiene su propia matriz de trazabilidad y límites declarados.

## 1. Estado consolidado por bloque (`DDL-GAP-01` … `DDL-GAP-09`)

| ID | Bloque curricular | Estado en `diseno-digital` (2026-12-17) | Evidencia y límites explícitos |
|---|---|---|---|
| **DDL-GAP-01** | Álgebra de Boole y representación (DL-0 / DL-1) | **Implementada y verificada** | `domain/digital/boolean/` (AST, parser, SOP/POS, leyes paso a paso, simplificación verificada); `DIGITAL_DL0_MATRIX.md`, `DIGITAL_DL1_MATRIX.md`. |
| **DDL-GAP-02** | Tablas de verdad, Karnaugh y minimización (DL-2) | **Implementada y verificada** | `boolean/truth.py`, `boolean/kmap.py`, `boolean/qm.py`, `boolean/espresso.py`, UI Karnaugh/tabla; `DIGITAL_DL2_MATRIX.md`. |
| **DDL-GAP-03** | Equivalencia, síntesis, hazards y DRC (DL-4) | **Implementada y verificada** | `boolean/equiv.py`, `boolean/bdd.py`, `boolean/sat.py`, `boolean/synth.py`, `boolean/hazards.py`, `drc.py`, UI comprobación; `DIGITAL_DL4_MATRIX.md`. |
| **DDL-GAP-04** | Simulación ampliada X/Z/U y temporización (DL-5) | **Implementada y verificada** | `domain/digital/digital2/` (5 valores, retardos inercial/transporte, carreras, riesgos, VCD), sin tocar F8-Q; `DIGITAL_DL5_MATRIX.md`. |
| **DDL-GAP-05** | Lógica secuencial, FSM, MSI y secuencial avanzado (DL-8 / DL-9 / DL-14) | **Implementada y verificada (dominio); UI parcial en DL-14 A/B/C** | `domain/digital/seq/` (biestables, FSM, STA, metaestabilidad, fundamental, contadores, división, rizado, registros, `analisis_circuito.py`), `msi.py`, `msi_diseno.py`; `DIGITAL_DL8_MATRIX.md`, `DIGITAL_DL9_MATRIX.md`, `DIGITAL_DL14_MATRIX.md`, `DIGITAL_DL14_DL23_MATRIX.md`. |
| **DDL-GAP-06** | Calculadoras y bloques aritméticos (DL-6) | **Implementada y verificada** | `domain/digital/calc/` (bases, C2, IEEE 754, códigos, multiplicación), `ui/digital_calc_view.py`; `DIGITAL_DL6_MATRIX.md`. |
| **DDL-GAP-07** | Formatos, imagen→circuito y persistencia/ejercicios (DL-10 / DL-11 / DL-12) | **Implementada y verificada** | BLIF/PLA/CSV/VCD (`formatos/`), proyectos/ejercicios/adaptativo (`ejercicios.py`, `digital_proyectos.py`), y **DL-11 aceptado (≥ 80 % en los 5 tipos oficiales: 87,9 % / 94,1 % / 85,2 % / 100,0 % / 81,0 %)** en `test_dl11_umbral_aceptacion.py`; `DIGITAL_DL10_MATRIX.md`, `DIGITAL_DL11_MATRIX.md`, `DIGITAL_DL12_MATRIX.md`. |
| **DDL-GAP-08** | Hardware avanzado, CMOS, ASM, memorias, test, DSP hardware, CPU educativa, códigos y placa DE2 virtual (DL-15 a DL-23) | **Implementada y verificada en dominio puro; UI dedicada pendiente** | `cmos.py`, `temporizacion_avanzada.py`, `seq/asm.py`, `memorias_pld.py`, `ejercicios_grafica.py`, `test_consumo_pipe.py`, `dsp_hw.py`, `cpu_educativa.py`, `jerarquia_memoria.py`, `codigos_hw.py`, `placa_de2.py` + `test_dl15..test_dl23`; ver `DIGITAL_DL14_DL23_MATRIX.md`. |
| **DDL-GAP-09** | Editor avanzado, paso a paso, accesibilidad y pulido (DL-3 / DL-7 / DL-13) | **Implementada y verificada** | `ui/digital_editor.py`, `ui/digital_step_view.py`, `ui/digital_desde_imagen_view.py`, `DIGITAL_DL3_MATRIX.md`, `DIGITAL_DL7_MATRIX.md`, `DIGITAL_DL13_MATRIX.md`. |

## 2. Huecos residuales explícitos (no ocultados)

1. **Vistas Qt dedicadas para DL-14 (partes A/B/C) y DL-15…DL-23**: la lógica de dominio y verificación independiente está cerrada y probada localmente, pero las pestañas interactivas en `src/academic_core/ui/` para esas fases avanzadas siguen pendientes.
2. **Validación en ciego y CI remoto**: los resultados de DL-14…DL-23 y DL-11 R19 se han ejecutado en local (Windows/Python 3.14); falta pasar el pipeline CI remoto cuando se decida subir/fusionar.
3. **Casos puntuales de OCR en PDFs ETSETB**: desmultiplexores 1:2 con relleno pastel amarillo (`DD_ExF_24ps` p. 5 Q2) y 2 mapas de Karnaugh con lazos granate muy pegados a cifras en `Libro Teoria.pdf`.

## 3. Regla de estado

Se conserva la taxonomía estricta (**implementada y verificada**, **parcial con límite**, **pendiente de implementación**, **bloqueada por datos/permiso**, **fuera de alcance**) y nunca se presenta F8-Q ni el dominio puro sin UI como equivalentes a una UI completa o a CI remoto ejecutado.
