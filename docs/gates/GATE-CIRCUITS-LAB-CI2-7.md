# Gate: CI-2 ola 7 — Casos dorados de exámenes reales

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §5/§15 (semilla del dorado de CI-13) · Código: `src/academic_core/domain/engineering/circuits/examenes.py`

Séptima ola de CI-2: 22 apartados de examen ejecutables, cada uno con fuente citada, corriendo por su motor con tolerancia y dimensión declaradas. Lo que pide topología sin transcribir o modelos de CI-9 no entra (lista `AUSENTES`, no promesa).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| 22 casos corren y cuadran | ✔ | `comprueba` por caso; fallo con id |
| Todas las áreas | ✔ | CCE, AC, RF, PEE, CT, ME, CA |
| Ids únicos con fuente | ✔ | todos citan examen o sección |
| Ausentes listados | ✔ | 6 clases pendientes nombradas |

**4 pruebas** en `tests/test_circuits_ci2_examenes.py` (22 casos dentro).

## 2. Límites honestos

1. **Transcripción del spec, no de PDFs.** Los valores salen de ejemplos ya transcritos en el spec (§9.8, §11.13, Anexos); los escaneos de OneDrive esperan la pasada humana D32.
2. **Sin barridos vo(vi) ni MOS**: CI-13 y CI-9 respectivamente.
