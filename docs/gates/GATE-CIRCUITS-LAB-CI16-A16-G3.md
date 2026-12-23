# GATE-CIRCUITS-LAB-CI16-A16-G3 — Lector de pantalla (A16) y certificación final (G3, §20.3)

Fecha: 2026-12-17
Rama: `circuits/evidencia-ausente`
Estado global: **NO CERTIFICADA** (A16 y el criterio 11 de accesibilidad quedan **retirados por decisión del usuario el 2026-12-17**; quedan abiertos el criterio 6 en los exámenes sin PDF oficial en el equipo y el criterio 15: ejecución de la **CI de GitHub**).

---

## 1. Fila A16 — Retirada por decisión del usuario (2026-12-17)

Por decisión explícita del usuario (2026-12-17), los requisitos de accesibilidad (A1–A16, §17.7, §20.3.11) quedan **retirados del alcance de Circuitos electrónicos** (`n/a`) y se sustituyen por el paso a paso rico en **LaTeX / KaTeX** (`latex_pasos.py` y `ui/latex_view.py`).

**Veredicto A16:** **`n/a` (retirado por decisión del usuario, 2026-12-17)**.

---

## 2. Fila G3 — Certificación final (§20.3, los 15 criterios globales)

| # | Criterio de §20.3 | Evidencia local verificada | Estado | Bloqueo / límite restante |
|---|---|---|---|---|
| 1 | Circuito resistivo lineal con fuentes dep./indep., pasos completos ≤ 8 nodos y resumen ≤ 30 nodos, KCL/KVL/potencias y 2.º camino | `tests/test_circuits_ci2_*`, `test_circuits_reciprocidad_y_convenciones.py`, `test_circuits_inventario_familias.py` | cumplido (local) | Verificación en CI de GitHub pendiente |
| 2 | Ningún resultado sin sello §20.2 (o `⚠ no verificado` + causa) | Contrato `Resultado.sello` en `calculadoras.py` y todos los módulos nuevos (limites, trazabilidad, reciprocidad, convenciones, PLL, ADC/DAC, SC, RF, potencia, filtros) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 3 | Hasta 5 000 elementos en editor, 2 000 en MNA (OP/AC/transitorio) | `CIRCUITS_CI16_MATRIX.md` filas E1–E4 (`test_circuits_ci16_limites.py`) | cumplido (local) | Tiempo real de esquema de 5 000 elementos no medido en pantalla real |
| 4 | Dibujo transformado (§6) correcto, conserva topología y leyenda | CI-3 / TR-S-2 cerrada (`CIRCUITS_LAB.md` §21.2) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 5 | Flujo enunciado → esquema → análisis → pasos → verificación → explicación → similar sin salir de la página | CI-13 + CI-14 (`test_circuits_ci13_asistente_ui.py`, `test_circuits_ci13_ocr_real.py` con Tesseract 5.4.0 real, `test_circuits_ci14_ampliaciones.py`) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 6 | Exámenes reales (§15.8) reproducidos con tolerancia y erratas Anexo E detectadas | `tests/fixtures/circuits_exams/` (UPC SM Final 2023-24 P1a-e, SM Final 2024-25 E4, DE Entrega 1 P1/P3/P4, CCE 02/03 P y 04/05 P + las 5 erratas del Anexo E E-01..E-05) en `tests/test_circuits_ci13_dorado_examenes.py` (13/13) + 65+ ficheros `test_circuits_*upc*/*examen*` | **parcial** | Faltan por transcribir a JSON asignaturas sin PDF oficial en el equipo (RF/Potencia/Control) y soluciones manuscritas |
| 7 | Calculadoras exactas/cifras significativas con método alterno | 0 `SIN_ENLACE` y solo 1 `PARCIAL` (REBT imagen BOE) en `CIRCUITS_INVENTARIO_FAMILIAS.md`, todas registradas en `CALC` y buscables vía `calculadoras.busca` | cumplido (local) | REBT ITC-BT-19 Tabla 1 / ITC-BT-06 fuera por política de procedencia BOE |
| 8 | Ninguna prueba F8 cambia de resultado | Batería F8 verificada en cierre CI-0..CI-16 | cumplido (local) | Reejecución completa en CI de GitHub pendiente |
| 9 | Contraste con ngspice dentro de tolerancias §20.1 | Verificado con ngspice 47 el 2026-11-27 (`CIRCUITS_CI16_MATRIX.md` líneas 154–163) | cumplido (local) | Requiere ngspice 47 en el entorno de ejecución |
| 10 | Resultados deterministas con digest reproducible | CI-15 + CI-16 B3 (`es_ES` vs `C.UTF-8` bit a bit) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 11 | Accesibilidad (§17.7, §20.3.11) | Retirada por decisión del usuario (2026-12-17); sustituida por paso a paso editorial en LaTeX/KaTeX + hoja de estudio de examen (`latex_pasos.py`, `mathlab/trace.py`, `ui/latex_view.py`, `GATE-CIRCUITS-LAB-EVIDENCIA-AUSENTE.md` §32–§39) | **n/a (decisión)** | Fuera de alcance por decisión del usuario |
| 12 | Interfaz en español, glosario consistente, sin «ingeniería» residual | B1–B4, C1–C2 (`test_circuits_ci16_glosario.py` 19/19, `test_circuits_ci16_literales.py`) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 13 | Seguridad: entradas hostiles rechazadas, sin `eval`, límites activos | D1–D11 (`test_circuits_ci16_dependencias.py` 6/6, `test_circuits_ci16_distribucion.py` 9/9, `test_circuits_ci16_hostiles.py`, `test_circuits_ci16_sin_eval.py`) | cumplido (local) | Verificación en CI de GitHub pendiente |
| 14 | Rendimiento §19.3 en equipo de referencia con tolerancias declaradas | Medido en equipo de referencia (i5-12500H, Win11) el 2026-12-02 con excepciones F1, F2, F4, F13 aprobadas por decisión del usuario (`CIRCUITS_CI16_MATRIX.md`) | cumplido (decisión) | Pintado en pantalla real (sin `offscreen`) no medido |
| 15 | Suite completa pasa (incluyendo E0 y CI) | Suites dirigidas de esta rama en verde; **CI de GitHub no ejecutada** | **pendiente** | Requiere ejecución de la suite completa en CI de GitHub |

### Resumen de conteo G3 (§20.3)
- **Total criterios:** 15
- **Cumplidos (local / decisión):** 12 (criterios 1, 2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14)
- **n/a (retirado por decisión del usuario):** 1 (criterio 11: accesibilidad)
- **Parciales:** 1 (criterio 6: faltan exámenes manuscritos/otras asignaturas en JSON)
- **Pendientes:** 1 (criterio 15: suite completa en CI de GitHub)
