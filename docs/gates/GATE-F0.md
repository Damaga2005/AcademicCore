# GATE-F0 — Auditoría posterior de la fase de cimientos

> **Fase:** F0 — Auditoría y Arquitectura.
> **Fecha:** 2026-11-19.
> **Estado:** F0 sigue `[CERTIFICADO]` en `docs/roadmap/ROADMAP.md` §5.2.
> Este documento **no abre una nueva certificación**: es una auditoría documental
> y de inventario posterior al cambio aprobado de esta fecha. Las cifras aquí
> son ejecuciones locales observadas, no CI.

## 1. Motivo

No existía `GATE-F0.md`: la fase aparece como certificada en el roadmap y sus
regresiones se conservan dentro de `GATE-F1.md:8-16` (14 tests Fase 0), con la
arquitectura descrita en `docs/architecture/OVERVIEW.md` y `MODULES.md`. El
usuario aprobó explícitamente el 2026-11-19 la retirada de los dos adaptadores
F0 superecedidos. Esta auditoría deja constancia de ese cambio y de su
evidencia, sin reescribir el veredicto histórico.

## 2. Alcance inspeccionado

| Ítem | Fuente | Resultado |
|---|---|---|
| Regresiones Fase 0 conservadas | `GATE-F1.md:8-16` | 14/14 verdes en la ejecución allí registrada; no se reejecutan aquí |
| Contratos de arquitectura | `tests/test_architecture.py:25-35,38-50,53-85,88-108,111-135` | Dominio puro, app/infra/engines/documents/pdf/resources sin Qt, AST solo stdlib, engines sin ciclos; verificado en las ejecuciones de §4 |
| Inventario de módulos | `docs/architecture/MODULES.md` | Sin filas para `engines/resource` ni `engines/pdf`; nota de retirada añadida |
| Decisiones ADR | `ADR-0005`, `ADR-0006` | Decisiones aceptadas conservadas; notas de supresión/retirada añadidas |
| Superficie de `engines` | `src/academic_core/engines/__init__.py` | Solo se conservan los exports vivos; `AIRouter` sigue presente |
| Cambio aprobado | `CHANGELOG.md` (entrada 2026-11-19, punto 1) | Retirada de `engines/resource.py` y `engines/pdf.py` con decisión documentada, no silenciosa |

`pdf.py` no tenía una declaración previa de «superecedido»: el cambio declara
que `PDFEngine`/`StirlingPDFBackend` (F3) lo sustituyen, y lo registra en las
notas de `ADR-0006` y de los reportes F2/F3/F5. `resource.py` ya estaba
declarado superecedido por el camino de puertos de F2.

## 3. Cambio exacto

- Eliminados `src/academic_core/engines/resource.py` (47 líneas) y
  `engines/pdf.py` (58 líneas). No tenían consumidores en `src` ni en tests.
- `engines/__init__.py`: retirados los dos imports y sus entradas en `__all__`.
- `tests/test_architecture.py`: la aserción pasa a exigir solo `AIRouter`;
  `PDFService` desaparece deliberadamente del contrato.
- Documentación: `MODULES.md`, ADR-0005/0006, reportes F2/F3/F5 y notas
  aditivas en `GATE-D1-DESIGN.md`, `GATE-D2-DESIGN.md`, `GATE-F4-DESIGN.md` y
  `GATE-UX-2026-CERTIFICATION.md`. Los textos históricos se conservan.

## 4. Evidencia ejecutada (local, sin CI)

1. `$env:PYTHONPATH='src'; $env:QT_QPA_PLATFORM='offscreen'; python -m pytest tests/test_architecture.py tests/test_pdf.py tests/test_stirling.py tests/test_resource_security.py tests/test_resource_identity.py -q -p no:cacheprovider -o addopts=''`
   → **34 passed, 2 skipped** (los 2 skips son `reportlab` ausente, ya
   documentado en el gate de UX).
2. `python -c "import academic_core.engines as e; print([n for n in ('AIRouter','PDFService','ResourceEngine') if hasattr(e,n)])"`
   → `['AIRouter']`.
3. `git grep -n -E "engines\.pdf|engines\.resource|PDFService|StirlingAdapter|ResourceEngine" -- src tests`
   → **cero coincidencias** (exit 1).
4. Regresión conjunta de 28 ficheros tocados por el lote F0–F9 (incluye los
   anteriores, más F9, netlist, D5 y F8): **799 passed, 2 skipped,
   2 deseleccionados** (`-m 'not perf'`); ver `docs/testing/TEST-SUITE.md`.

La regla 11 no aplica a este cambio: se retiran interfaces sin motor de cálculo.
No se ejecutó la suite completa ni la CI remota.

## 5. Veredicto

**Auditoría conforme para el cambio aprobado.** El inventario actual no
presenta los dos stubs como existentes, la superficie viva de `engines` queda
intacta salvo por los símbolos retirados, y las regresiones dirigidas están en
verde. No se declara nueva certificación de F0 ni corrección general: los
resultados cubren únicamente los comandos y ficheros nominales de §4.
