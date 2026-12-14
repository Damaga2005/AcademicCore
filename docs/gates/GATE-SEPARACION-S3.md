# GATE-SEPARACION-S3 — signals + dsp fuera de domain/circuits

Fecha: 2026-12-14. Paso S-3 del plan `docs/migration/PLAN-SEPARACION-PAQUETES.md`,
con visto bueno explícito del usuario (2026-12-14).

## Qué se hizo

1. `git mv` (commit separado, sin cambios de contenido): 77 renames puros
   (69 ficheros de `signals/` + 8 de `dsp/`).
2. Codemod mecánico de imports/rutas (520 reemplazos en 139 ficheros de
   src/tests/tools/docs; excluidos gates históricos, CHANGELOG y el propio
   plan). Sin alias de paquete (regla D2).
3. `tests/test_architecture.py` adaptado sin relajar reglas: `dsp` se lee
   desde `domain/signals/dsp`; los chequeos de segmento usan `signals.dsp`.

## Decisión D-S3 aplicada: opción A explícita

Permanece un ciclo de paquete (no de módulo): `domain(signals)` consume
`domain(circuits).{control,math,metrology,units}` hacia abajo, y Circuitos
(`circuits/conversion_ad{,_ext}.py`, `osciladores_verificacion.py`) consume
`domain.signals.dsp.dft.fft`. Se acepta explícitamente en este paso; la
opción B (FFT a `math_core`) queda para S-5, como recomienda el plan (C+B a
la larga). Ningún import `control -> dsp` nuevo: el chequeo reforzado de
`test_dsp_layer_direction` (segmentos signals+dsp en control) pasa en verde.

## Verificación

- No-referencias: `circuits.signals` / `circuits.signals` / `circuits.dsp` /
  `circuits/dsp` en src/tests/tools/docs = solo los históricos excluidos
  (`docs/gates/GATE-F8P2.md`, el propio plan).
- Manifiesto de hashes: 76 ficheros .py movidos; tras revertir el codemod,
  41 hashes idénticos byte a byte y 35 difieren solo por fin de línea
  CRLF↔LF del árbol de trabajo (git normaliza a LF; el diff commiteado
  muestra solo líneas de import: 533 inserciones/528 borrados en 141 ficheros).
- Arquitectura: `tests/test_architecture.py` en verde (14 tests).
- Suite de señales: ver el conteo registrado en el commit de codemod
  (misma batería que antes del movimiento).
- Humo: `SignalsService` y `domain.signals.dsp.dft.fft` importan y ejecutan.

## Alcance

Solo rutas: sin cambios de comportamiento ni de estado de otros laboratorios.
`engineering.*` (etiquetas de traza) intactas.
