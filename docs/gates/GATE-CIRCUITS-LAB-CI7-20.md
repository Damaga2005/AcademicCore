# Gate: CI-7 ola 20 — medidas reales también en el osciloscopio y el barrido (§8.10)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Gate previo `GATE-CIRCUITS-LAB-CI7-18.md` §3.

## 1. Veredicto

**Hecho, CI-7 sigue sin cierre formal.**

- `ui/medidas_import.ImportadorMedidas`: botón de importación y etiqueta de comparación
  reutilizables. Usa el dominio de la ola 18 (`circuits/medidas_reales`).
- **Osciloscopio**: `t[s], v[V]` o múltiplos (`ms`, `µs`, `mV`), que se convierten; si la base
  es distinta, se rehúsa. Se compara con el **canal 1 tal como se ve**, con su ancho de banda.
- **Barrido**: la unidad de y debe coincidir literalmente con la de la simulación o faltar. Si
  no coincide, la medida se pinta pero no se compara, y se dice.
- **Defecto encontrado y corregido**, también en el Bode de la ola 18: la conversión de unidad
  (`x·factor`) se hacía con las 28 cifras del contexto por defecto y redondeaba las medidas
  (~1e-29). Ahora es exacta.

## 2. Evidencia

`tests/test_circuits_ci7_ola20_medidas_vistas.py`: **12** pruebas.

| Qué | Oráculo |
|---|---|
| factores de unidad, bases ajenas y unidades desconocidas | valores exactos |
| ms/mV a s/V y +0,1 V de offset | regla «offset», media 1/10 exacta |
| la medida es el canal filtrado | desviación 0 exacta, regla «concuerda» |
| barrido con ×10/11 (con un punto fallido en medio) | regla «ganancia», −1/11 (1e-25) |
| rechazos, unidad distinta y medidas antes de simular | textos |
| conversión de 35 cifras (s y Bode) | literales exactos; fallan con 28 cifras |

Mutaciones a mano: **7**, de las que **6** se detectan. La que sobrevive (`unidad in ("",)` sin
la base) es equivalente: `parse_quantity("1 V")` da factor 1 en base V.

## 3. Lo que queda abierto

- Elegir con qué canal se compara (hoy, siempre el 1).
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, tras las olas 19–21; local, no CI)

**18 810 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf` ni `external`. Los 13
ficheros que leen la documentación, repetidos después de editarla: 875 pasan. Detalle en
`docs/testing/TEST-SUITE.md`.
