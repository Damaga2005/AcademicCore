# Gate — Circuitos, CI-13 olas 5–8 (2026-11-14)

**Estado: partes hechas en su alcance (§1); CI-13 NO está cerrada (§5).** Local, Linux, Python 3.13, sin pantalla.
**No es CI**: la CI de GitHub no se ha ejecutado.

Petición: «Acaba del todo CI-13 y haz siguiente fase lo que puedas». No se puede declarar CI-13 completa: quedan
partes del spec sin hacer (§5). Esta entrega hace las olas siguientes.

## 1. Inventario

| Punto del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| `grafica-asintotica` (§15.4.4): pendientes (múltiplos de 20) y quiebros con 1/3 de década | `exercises/graficas.py`, tolerancia logarítmica exacta en `Fraction` | `test_circuits_ci13_ola5.py` | **hecho** |
| `grafica`: punto con zona de acierto (Bode; Smith/Nyquist circular) | ídem | ídem | **hecho** como lectura de un punto ya resuelto a texto; **sin lienzo ni clic** |
| `trazado`: puntos de control, valor inicial y final | poligonal del alumno interpolada en `Fraction` | ídem, RC con `math.exp` | **hecho**; no se contrasta con el motor |
| `etiquetado-de-esquema` | referencia señalada, modos `uno`/`todos` | ídem, 15 subconjuntos | **hecho** sin clic en el esquema |
| `numerico-multiple` | es un ejercicio con varios objetivos numéricos (crédito por objetivo); **no** hay entrada de vector en una sola respuesta | 1 prueba | **cubierto en parte** |
| `region-de-trabajo`: consistencia con el motor | `modelos`+`circuito` SPICE, solo diodos/Zener, clave contrastada y única | oráculo a mano de diodo en serie | **hecho para diodos**; BJT/MOS rehusados |
| Generador sembrado (§15.3) + 11 de las 16 plantillas (ola 8 añade `thevenin-n-nodos`, `opamp-ganancia`, `linea-zin`, `buck-ccm`, `gum-propagacion`) | `exercises/templates/`: `divisor-cargado`, `rc-conmutacion`, `rlc-segundo-orden`, `bode-sintesis`, `diodo-estados`, `routh-estabilidad`; 5 niveles, trampas (`unidad-mA`, `condensador-cargado`), segundo camino por plantilla | `test_circuits_ci13_ola6_generador.py` | **hecho** en esas 11; las otras 5 (`bjt-polarizacion`, `mos-polarizacion`, `ce-pequena-senal`, `filtro-sk`, `smith-adaptacion`), **no** |
| «Sin repetición» (§15.3.6) | migración 027, `CircuitExercisesRepository`, `siguiente` | `test_circuits_ci13_servicio.py` | **hecho** |
| Servicio y salida §15.4.5 como JSON | `application/circuits_exercises.py` | ídem | **hecho** |
| Evidencia hacia maestría F10 (§15.6) | `evidencia()`→`AttemptEvidence`; solo pasos decididos; conceptos los da quien llama | integración con `MasteryService` | **hecho**; no hay asociación automática ejercicio→concepto |
| Siguiente ejercicio según fallos (§15.3.5) | — | — | **no** |
| UI, apertura en el laboratorio (§15.5), importar (§15.7), exámenes reales (§15.8), banco de libro (§15.9) | — | — | **no** |

## 2. Evidencia

- **Ola 5**: 85 pruebas; mutaciones 34/34 (graficas.py) tras añadir 2 pruebas a las 2 vivas.
- **Ola 6**: 52 pruebas. Barrido finito de 5 niveles × 25 semillas × 6 plantillas: la clave se corrige con la nota
  máxima. Además, 500/500 ejercicios de diodos y 150–200/200 del resto se generaron sin fallar el segundo camino
  (barrido, no prueba para toda semilla). Segundos caminos independientes: MNA exacto, RK4 en `Decimal`, `cmath`,
  Durand-Kerner propio, motor de diodos. Cada uno detecta claves corrompidas (pruebas de mutación de la clave).
- **Mutaciones del generador**: 24; 20 detectadas. **Vivas (4)**: seed sin nivel/trampas en el hash (el digest
  igualmente difiere por el `id`; casi equivalente), la comprobación redundante de `Rp` (la cadena `Vo` ya la
  usa), `alternativas == 0` del motor de diodos (ya lo rehúsa `carga`) y la banda |ζ−1| > 3 % (sin prueba directa).
  No se han cerrado.
- **Ola 7**: 22 pruebas del servicio y la migración 027; `tests/test_migration.py` pasa a 27.
- Hallazgo: con dos diodos en serie y V < 2Vγ, el nudo central flota y el motor de diodos ve más de un estado; la
  plantilla solo genera el caso ON. En un circuito con un diodo cuyo ánodo solo se conecta a él, el motor da ON con
  corriente 0 aunque OFF también valga: **no corregido**, afecta a `region-de-trabajo` con redes degeneradas.

### Ola 8 (plantillas 7 a 11)

- Segundos caminos: MNA exacto (Thevenin con V en abierto y 1 A inyectada; A.O. con fuente controlada de 1e9),
  `cmath` por dos vías (línea), tramos de la corriente del inductor en `Fraction` (buck) y diferencias finitas
  (GUM). Barrido de 5 niveles × 25 semillas: la clave se corrige con nota máxima en las 11.
- **Defecto corregido** (hallado al generar): el esperado de `incertidumbre` se mostraba sin ceros finales
  («2 ± 0.06»), incumpliendo el Anexo C que el tipo exige; ahora conserva el texto del autor.
- Mutaciones sobre las 5 nuevas: 18; 7 detectadas en la primera pasada, 11 vivas. Con pruebas de corrupción de la
  clave se cubren 6 (Vth, ¿satura?, Vo, CCM, presentación Anexo C y los que ya caían). **Siguen vivas 5, declaradas**:
  tres comprobaciones de `linea-zin` (las dos vías de Z_in, Z_in real, ROE = cociente) y la de cierre del periodo de
  `buck-ccm`, que son identidades matemáticas de las constantes elegidas (no hay entrada corrupta que las falle:
  **evidencia débil**, así que en esas plantillas el segundo camino aporta menos de lo que parece), y la guarda de
  redondeo de orden en la presentación de `gum-propagacion` (el resultado es el mismo con y sin ella).

## 3. Comandos (local, no CI)

```text
PYTHONPATH=src pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci13_ola5.py \
  tests/test_circuits_ci13_ola6_generador.py tests/test_circuits_ci13_servicio.py tests/test_migration.py \
  tests/test_architecture.py -m "not slow and not perf and not external"
```
Resultado observado de las pruebas de olas 6–7, migración y arquitectura: 94 passed. Las de la ola 5: 90 passed
(corridas antes de añadir el servicio). No se ha repetido la batería completa de circuitos ni la suite del repositorio.

## 4. Lo que no se ha demostrado

- Que la dificultad de los niveles sea la real (no se ha validado con alumnos).
- Que las claves sean correctas para toda semilla: solo el barrido citado y el segundo camino de cada una.
- La CI de GitHub; la suite completa; ruff/mypy no ejecutados.

## 5. Huecos que impiden cerrar CI-13

5 plantillas del spec sin hacer (`bjt-polarizacion`, `mos-polarizacion`, `ce-pequena-senal`, `filtro-sk`,
`smith-adaptacion`); circuito con
transitorio/esquema/no lineales; pistas graduadas; adaptación a la maestría; UI y apertura en el laboratorio;
importación; exámenes reales como conjunto dorado. Siguiente fase (CI-14, explicación) **no empezada**.
