# Cierre de Circuits · 2026-12-07

Registro de la sesión de cierre, para retomarla más tarde.

## Qué hay aquí

- `suite_circuits_2026-12-07.log`: salida de la suite de Circuits
  (`python -m pytest tests/test_circuits*.py --durations=100`, sin filtro de
  marcadores). **Detenida a petición del usuario el 2026-12-07 a las 22:59 al
  37 %** (estimación lineal: ~4 h restantes). El log conserva lo ejecutado;
  no hay informe de `--durations` ni recuento final porque la ejecución no
  terminó, y `-q` no anota nombres de tests. Para reanudar, relanzar la misma
  orden completa.
- `EJERCICIOS_DE_CA.md`: catálogo de ejercicios reales de DE y CA (46+ enlaces
  abiertos verificados, más los cursos en inglés de MIT y Berkeley).

## Ejercicios: dónde recuperarlos

- Catálogo: `EJERCICIOS_DE_CA.md` (en esta carpeta).
- PDF descargados de esas fuentes: `C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf`
  (32 ficheros; no se copian al repositorio).

## CI-7

Cerrada con desviaciones el 2026-12-07: `GATE-CIRCUITS-LAB-CI7-CIERRE.md` §8.
La suite de CI-7 pasa salvo el p90 del §8.15 (17,6 ms y 32,2 ms frente a
16,7 ms; el peor fotograma < 50 ms), aceptado por el usuario. El umbral del
test no se ha tocado. Sin CI de GitHub ni pruebas `external`.
