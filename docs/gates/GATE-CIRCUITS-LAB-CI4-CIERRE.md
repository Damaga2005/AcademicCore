# Gate: CI-4 — CIERRE (editor de esquemas, biblioteca y salidas)

Fecha: 2026-12-07 · Spec: `docs/labs/CIRCUITS_LAB.md` §7, §21.2.2 y §21.3.

CI-4 llevaba las olas 1–17 más las auditorías de §7. Este gate **formaliza su
cierre con desviaciones declaradas**: no oculta nada de lo que queda sin
verificar.

## 1. Veredicto

| Criterio de cierre (§21.3) | Estado | Evidencia |
|---|---|---|
| (a) pruebas unitarias y de propiedades | ✅ local | 22 ficheros propios de CI-4, `exit 0` (2026-12-07, `python -m pytest tests/test_circuits_ci4*.py -m "not external"`). Incluye los 2 tests `perf` del lienzo. |
| (b) ejercicios reales reproducidos | n/a | Fase de editor: mismo criterio que CI-3. Decisión del usuario, 2026-11-05 (`GATE-CIRCUITS-LAB-CI4-17.md`). |
| (c) el flujo de la fase se hace en la UI | ✅ | `test_circuits_ci4_ui.py`, `test_circuits_ci4_cierre_ui.py`, `test_circuits_ci4_parametros_ui.py`, `test_circuits_ci4_informe_docx_pdf.py` en la misma ejecución local. |
| (d) ninguna prueba F8 cambió | parcial | Ningún fichero `tests/test_f8*` está modificado en el árbol (`git status`). El histórico de cambios por ola NO se ha reauditado en este cierre. |
| (e) documentación actualizada | ✅ | `CIRCUITS_LAB.md` §7.12 y §21.2.2, `CIRCUITS_LAB_README.md`, matrices de fase y este gate (2026-12-07). |
| (f) decisiones abiertas cerradas | ✅ | D1–D47 decididas (§22.3); para CI-4 constan (b) n/a y la exclusión de piezas comerciales con nombre (§7.3) en la fila CI-4 de §21.2.2. |

## 2. Medidas ejecutadas el 2026-12-07

### 2.1 Suite de CI-4
- `tests/test_circuits_ci4*.py` (22 ficheros, sin `external`): **todos pasan**.
- Con `external` incluidos y sin pantalla, solo se saltan los que necesitan
  ngspice, LTspice, LibreOffice o Word (no instalados en esta máquina).

### 2.2 §7.12 en pantalla real
Backend Qt `windows`, pantalla 2560×1440 @ 300 Hz, escala 1. Medianas de
cinco ejecuciones seguidas:

| Piezas | Tope | Medianas | Veredicto |
|---|---|---|---|
| 2 000 | 16,7 ms (60 fps) | 14,0 / 13,5 / 17,7 / 16,1 / 13,4 ms | **4 de 5**; no cumple el criterio estricto de cinco seguidas |
| 5 000 | 33,3 ms (30 fps) | 17,2 / 22,0 / 16,7 / 17,9 / 15,7 ms | 5 de 5 ✅ |

La prueba de pantalla real (mediana de una ejecución) pasa; el margen con
2 000 piezas es estrecho y varía con la carga de la máquina.

### 2.3 Criterio sin pantalla
La prueba de la vista general por rasterizado software usa el mismo tope de
30 fps que el caso de 5 000 piezas (decisión registrada en §7.12, 2026-12-07);
los 60 fps siguen siendo el objetivo de interacción a escala de trabajo y en
pantalla real. Motivo: el propio spec ya recogía la aceptación de la desviación
(2026-11-06) y las medidas oscilan entre 12,5 y 20,5 ms según la carga.

## 3. Desviaciones aceptadas

1. **CI de GitHub no ejecutada.** El repo no tiene una ejecución de CI
   registrada; los recuentos de pruebas de los documentos son de ejecuciones
   locales. Esto afecta a (a) y (d) en el sentido estricto de §21.3.
2. **§7.12 con 2 000 piezas no certificado en cinco ejecuciones seguidas**
   (4 de 5 bajo 16,7 ms). Aceptado por el usuario el 2026-11-06 y reconfirmado
   el 2026-12-07.
3. **Pruebas `external` no ejecutadas** por falta de ngspice, LTspice,
   LibreOffice y Word en esta máquina (la de pantalla real sí se ejecutó).
4. **(d) histórico no reauditado**: solo se comprueba el árbol actual.

## 4. Lo que este gate NO demuestra

- Que la CI de GitHub pase.
- Que §7.12 se cumpla de forma estable en cualquier máquina.
- Que las pruebas F8 no cambiaran en el pasado.
