# Gate — Circuitos, CI-13: lo que quedaba abierto (2026-11-15)

**Estado: de los seis puntos que `GATE-CIRCUITS-LAB-CI13-9-12.md` §5 dejaba abiertos, cuatro quedan hechos, uno en parte y uno bloqueado.
CI-13 NO se declara cerrada** (el bloqueado es el «conjunto dorado de exámenes reales», que el spec exige para cerrar).
Local, Linux, Python 3.13, Qt sin pantalla. **No es CI.** Continúa `GATE-CIRCUITS-LAB-CI13-9-12.md`.

## 1. Inventario (los 6 puntos abiertos → implementación → pruebas → estado)

| # | Punto abierto | Implementación | Pruebas | Estado |
|---|---|---|---|---|
| 1 | Exámenes reales como conjunto dorado (§15.8) | — | semilla previa de 23 casos (`examenes.py`) | **bloqueado**: son PDF del usuario en OneDrive; no están en el repositorio y no se transcriben sin ellos |
| 2 | Asistente de enunciado en texto (§15.7) | `exercises/enunciado.py` (`analiza`, `construye`) + `CircuitExercisesService.analiza_enunciado/desde_enunciado` | `test_circuits_ci13_cierre_enunciado.py` (15) | **hecho en su alcance** (datos con nombre y valor, qué se pide, conflictos, avisos; **nunca** pone la clave: cada objetivo trae su fórmula o su resultado). **No** usa el pipeline `bank_ingest`/`ingest` (es para bancos de preguntas, no encaja), no lee tablas ni imágenes (D14) ni datos dados en prosa («el doble de R1») |
| 3a | Herramientas restringidas (§15.5) | `exercises/restricciones.py` + campo `restricciones` en B.2 (validado en `carga`, entra en el digest); `ui/circuits.py` bloquea botones por acción y pone el lienzo en solo lectura | `test_circuits_ci13_cierre_restricciones.py` (31) + 4 de `test_circuits_ci13_ui.py` | **hecho** para los botones del laboratorio y el lienzo; en examen se bloquea siempre lo que daría la solución |
| 3b | Bloquear «resolver» hasta entregar | ídem: `Sesion.permite`, desbloqueo al entregar solo en estudio | ídem | **hecho** |
| 3c | Cronómetro opcional | `Cronometro` con reloj inyectable, etiqueta en la barra de estado, entrega `fuera_de_tiempo` | ídem | **hecho**; **no impide** entregar tras el límite: solo lo marca (no hay política de nota) |
| 3d | Destacar el nudo en el lienzo (§15.4.3.4) | `restricciones.destacar` (validado contra los nudos del esquema) + `resalta_red` al abrir | ídem | **hecho** para el nudo del ejercicio; **no** carga el contraejemplo del corrector en el lienzo |
| 4 | Ejercicios → conceptos de maestría automáticos (§15.6) | `exercises/conceptos.py` (17 bloques → `concept:circuits:c:NNNNN`/`topic:circuits:tNN`), `evidencia()` los usa si no se pasan, `registra_conceptos` los da de alta sin pisar el estado | `test_circuits_ci13_cierre_conceptos.py` (6), con `MasteryService` real | **hecho**; el mapeo es **un concepto por bloque**: no distingue conceptos finos dentro de un bloque |
| 5 | «≥ 3 ejemplos de libro por bloque» (§15.9) | `exercises/libro.py`: 21 ejemplos, 3 en cada uno de 7 bloques | `test_circuits_ci13_libro.py` (44) con un oráculo `math` independiente de las 21 cifras | **hecho en los 7 bloques que el spec nombra**; **no** en todos los bloques `CI-*` (los otros 10 bloques con plantilla no tienen ejemplos de libro) |
| 6 | `circuito` no lineal en alterna / pequeña señal | `circuito._ss` (campo `pequena_senal {vin, frecuencias|banda}`) con el linealizador `ac.small_signal`; además `_dc_nl` ahora usa el equivalente en continua (C = abierto, L = corto) | `test_circuits_ci13_cierre_pequena_senal.py` (32) con Shockley por bisección + `rd = Vt/Id` y `cmath` (5 tensiones × 3 resistencias + condensador) | **hecho** para D/Q/M/J con R, L, C y una fuente; no se comprueban ganancias de etapas BJT/MOS con realimentación ni más de una fuente |

## 2. Evidencia

- **84 pruebas nuevas** de cierre (conceptos 6, enunciado 15, pequeña señal 32, restricciones 31), 4 nuevas de UI y la prueba de libro ampliada
  a 44 casos (21 ejemplos); la suite existente de CI-13 (libro, UI, circuito, nolineal, transitorio) se ejecutó tras los cambios sin fallos (ver §6 para la suite completa).
- **Oráculos independientes**: `math` para las 21 cifras de libro (sin pasar por `formula` ni `carga`); Shockley por bisección y la impedancia
  paralela con `cmath` para la pequeña señal (la referencia del motor coincide con el oráculo a 1e-6 relativo en 15 casos y en 3 frecuencias con C);
  ida y vuelta con 400 datos escritos de 5 maneras en el asistente de enunciado.
- **Mutaciones** (aplicación manual y repetición de las pruebas del módulo): `restricciones.py` 15/15; `enunciado.py` 14 aplicadas, 13 detectadas
  (1 mutante mal formado no se aplicó) y **1 equivalente sin matar** (la normalización de `μ`, que `parse_quantity` ya hace); `circuito.py` (parte nueva)
  10/10 tras añadir pruebas de las ramas de error del linealizador (con el motor sustituido: no hay entrada real que las alcance, declarado);
  `conceptos.py` 4/4 (1 tras pruebas de los números exactos).
- **Defectos hallados y corregidos al probar**: el diodo/BJT con C o L daba «no verificado» en continua (faltaba el equivalente en continua);
  una prueba mía de «solo con no lineales» pasaba por la razón equivocada (`entradas: None` saltaba antes); la suite de ola 12 fijaba la firma de `abre_dialogo`.
- **El fallo sin atribuir de `test_circuits_ci12_ui_render`** (CI-13-9-12 §6): **atribuido y corregido**, ver §6.

## 3. Lo que no se ha demostrado

- El asistente de enunciado es **heurístico**: lee lo que sigue patrones («R1 = 4,7 kΩ», «R1 de 4,7 kΩ», «V_s vale 12 V») y **avisa** de lo que no lee; no se ha medido con
  enunciados reales de examen (están en los PDF bloqueados). Un enunciado que dé los datos en una tabla o en prosa no se entiende.
- Las restricciones controlan **el laboratorio**, no el sistema: un alumno puede usar otro programa. Y el cronómetro no cierra la entrega.
- En el lienzo, «solo lectura» cubre lo que `read_only` ya cubría (ratón, teclado de edición); no se ha recorrido cada atajo de teclado.
- La UI solo se ha ejercitado sin pantalla.
- La CI de GitHub.

## 4. Lo que sigue sin hacer (CI-13 sigue abierta)

1. Exámenes reales (§15.8): **bloqueado** por los PDF del usuario.
2. «≥ 3 ejemplos de libro» para los 10 bloques con plantilla que no tienen (hay 3 por bloque solo en 7).
3. Asistente: tablas, imágenes/PDF y enunciados en prosa; integración con `bank_ingest`.
4. Cargar el contraejemplo del corrector en el lienzo (§15.4.3.4).
5. Conceptos de maestría más finos que «uno por bloque».

## 5. Comandos

```text
PYTHONPATH=src python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```

## 6. Resultado de la suite completa (observado, local, `-n 4`)

| Pasada | Resultado |
|---|---|
| 1.ª (con CI-14 y el cierre de CI-13, antes de corregir) | **7 fallos**, 21 148 pasan, 192 saltadas, 1 xfail (45 min) |
| 2.ª (estado final, tras corregir) | **0 fallos, 21 155 pasan, 192 saltadas, 1 xfail** (45 min 47 s) |

- Los **6 fallos de la 1.ª pasada que eran míos** (arquitectura: `domain/circuits/tutor` importaba `application` y `domain.execution`; y `test_migration` fijaba 28 migraciones): corregidos (ver `GATE-CIRCUITS-LAB-CI14.md` §2).
- El **7.º** era `test_circuits_ci12_ui_render.py::test_un_lienzo_sin_datos_no_dibuja_nada`, el «sin atribuir» de `GATE-CIRCUITS-LAB-CI13-9-12.md` §6. **Atribuido**:
  - **No lo causaba este trabajo**: reproducido en una copia limpia del commit anterior (`git worktree` de `HEAD`, 27 ficheros de UI de circuitos + el de render: 1 fallo, 449 pasan).
  - **Causa**: `_render` creaba `QPixmap(ancho, alto)`, que **no se inicializa**; un widget oculto que no pinta todo el rectángulo deja memoria sin escribir, y el test contaba el contenido
    del montón (de 15 a 600 colores según el historial de la ejecución). Pasaba solo porque el proceso nuevo da páginas a cero. Un volcado en el proceso fallido mostró 414, 356 y 618 colores en tres renders
    seguidos de un lienzo **sin pintor**.
  - **Delta debugging** sobre los 27 ficheros: el mínimo que lo provoca son `test_circuits_ci12_disc_pid_ui.py` + `test_circuits_ci12_ola5_ui.py` (cada uno solo no).
  - **Corrección**: `pixmap.fill(QColor("white"))` en `_render` (cambio de test, no de comportamiento; la aserción «≤ 2 colores» sigue igual y ahora mide el lienzo, no el montón). Con la corrección el par mínimo pasa (72) y la suite completa también.
  - **No probado**: que ningún otro test de la suite use `QPixmap(w, h)` sin inicializar (no se ha buscado).
- Entorno (no son cambios del repositorio): `PySide6 6.12.0`, `pytest-qt`, `pytest-xdist`, `ruff`, `requirements-test-oracles.txt` y las librerías de sistema `libegl1`, `libgl1`, `libxkbcommon0`, `libfontconfig1`, `libdbus-1-3`, `libglib2.0-0`. No se ejecutaron las pruebas `external`, `slow` ni `perf`
  (las excluye el comando), ni ngspice/LibreOffice/Word.
