# Gate — Circuitos, CI-13 olas 9–12 (2026-11-14)

**Estado: CI-13 hecha en su alcance salvo lo listado en §5, que sigue sin hacer o bloqueado. No se declara «completa».**
Local, Linux, Python 3.13, Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`, PySide6 6.11.1). **No es CI**: la CI de GitHub no
se ha ejecutado. Continúa `GATE-CIRCUITS-LAB-CI13-5-7.md` (que cubre las olas 5–8).

Petición: «acábalo, nada de hacer 5 y a medias». Se hace lo que se puede probar aquí; lo que depende de ficheros del
usuario o de otros sistemas se declara bloqueado, no se simula.

## 1. Inventario (spec §15 → implementación → pruebas → estado)

| Punto del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| §15.3 las **16** plantillas (ola 9 añade `bjt-polarizacion`, `mos-polarizacion`, `ce-pequena-senal`, `filtro-sk`, `smith-adaptacion`) | `exercises/templates/` | `test_circuits_ci13_ola6_generador.py` | **hecho** (16/16); segundo camino por plantilla; **todas las trampas** barridas |
| §15.3.5 siguiente según fallos | `adaptativo.py` + `corrige_entregado`/`siguiente_adaptado` + migración 028 | `test_circuits_ci13_adaptativo.py` | **hecho como heurística determinista** (no validada con alumnos; el modelo F10/F11 es aparte) |
| §15.4.3.5 pistas graduadas (método / valor / solución) | `exercises/pistas.py` | `test_circuits_ci13_pistas.py` | **hecho**; ninguna en examen; sin penalización (decisión de quien llama) |
| §15.7 importar B.2 (JSON) | `exercises/importa.py` | `test_circuits_ci13_importa.py` | **hecho** (todo o nada, ≤ 200, 2 MB). **No**: asistente de enunciado en texto (necesita el pipeline de ingesta) ni imagen→esquema (D14) |
| §15.9 ejemplos de libro | `exercises/libro.py` (7, con dos caminos cada uno) | `test_circuits_ci13_libro.py` | **en parte**: 7 ejemplos en 7 bloques; **no** «≥ 3 por bloque» |
| §15.4.3.3 `circuito` por **transitorio** (10 instantes) | `circuito._tran` (TR de paso fijo, ic = 0, mismo integrador en alumno y referencia) | `test_circuits_ci13_transitorio.py` | **hecho**, comparación numérica en N instantes (no demostración) |
| `circuito` por **esquema `circuits/1`** como entrega y referencia | `lee_red` | `test_circuits_ci13_nolineal_esquema.py` | **hecho** |
| `circuito` con **no lineales** (D, Q, M, J) | `_dc_nl` (Newton del laboratorio) con `entradas` en continua | ídem, oráculo de Shockley | **hecho en continua**; sin alterna ni pequeña señal alrededor del punto Q |
| §15.5 abrir en el laboratorio; §15.4.3.4 cargar el circuito del alumno | campo `esquema`; `abre_en_laboratorio`, `abre_respuesta` | `test_circuits_ci13_servicio.py`, `_ui.py` | **hecho** (circuito nuevo en el proyecto). **No**: destacar el nudo en el lienzo, herramientas restringidas ni bloquear «resolver», cronómetro |
| §15.5 UI | `ui/circuits_ejercicios.py` + botón «Ejercicios…» | `test_circuits_ci13_ui.py` (12, Qt sin pantalla) | **hecho**; no se ha visto con pantalla real ni con capturas |
| §15.6 maestría | `evidencia()`; conceptos los pone quien llama | integración con `MasteryService` | **en parte**: la UI no alimenta F10 (no hay ejercicio→concepto automático) |
| §15.8 exámenes reales como conjunto dorado | — | semilla previa de 23 casos (`examenes.py`) | **bloqueado**: son PDF del usuario en OneDrive; no están en el repositorio y no se transcriben sin ellos |

## 2. Evidencia

- Pruebas nuevas de estas olas: ola 9 (16 plantillas): ~85 casos nuevos en el fichero del generador; ola 10: 26 pistas, 15 adaptativo,
  12 importar, 15 libro; ola 11: 18 transitorio + 25 no lineal/esquema; ola 12: 12 UI + 12 servicio.
- **Oráculos independientes**: Shockley por bisección (diodo); `math.exp` (RC, RL) y fórmula cerrada (RLC subamortiguado) para el
  transitorio; Newton de Ebers-Moll y de MOS de producción y bisección propia para los puntos Q; MNA exacto con fuente
  controlada para Av/Rin/Rout y el A.O.; `cmath` para filtros y red L; Durand-Kerner propio para Routh.
- **Mutaciones**: `circuito.py` ola 11: 21 aplicadas, 19 detectadas; **2 vivas**, ambas guardas inalcanzables con entradas
  válidas (la referencia con no lineales sin declarar la rehúsa antes el lector; el `valida()` de esquemas tras el rechazo de
  ids duplicados de `from_json`). Plantillas de la ola 9: ver §4.
- **Defectos hallados y corregidos al hacerlo**: `muestra` de dB y grados escribía «3.01 1 dB» (símbolo de la unidad «1»);
  el esperado de `incertidumbre` perdía los ceros finales (ola 8); un test de migraciones fijaba la última migración en 026.

## 3. Comandos (local, no CI)

```text
PYTHONPATH=src python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```
Resultado: ver §6.

## 4. Lo que no se ha demostrado

- Las plantillas de la ola 9 no tienen una pasada de mutaciones propia (sí pruebas de clave corrompida por plantilla); sus segundos
  caminos que son identidades matemáticas (línea, buck) aportan evidencia débil, ya declarado.
- Que la dificultad de los niveles sea real, ni que la heurística adaptativa mejore el aprendizaje.
- La UI solo se ha ejercitado sin pantalla; no se ha revisado el aspecto.
- La CI de GitHub; ruff/mypy más allá de `ruff --select F` en los ficheros nuevos (el repositorio no tiene configuración de ruff).

## 5. Lo que sigue sin hacer o bloqueado (CI-13 **no** se cierra)

1. Exámenes reales (§15.8): **bloqueado** por los PDF del usuario.
2. Asistente de enunciado en texto y esquemas de imagen/PDF (§15.7): no hecho.
3. Herramientas restringidas, bloqueo de «resolver», cronómetro y destacado de nudo en el lienzo (§15.5, §15.4.3.4): no hecho.
4. Ejercicios → conceptos de maestría automáticos; la maestría solo se alimenta con `evidencia()` y conceptos explícitos.
5. «≥ 3 ejemplos de libro por bloque» (§15.9): 7 en 7 bloques.
6. `circuito` no lineal en alterna/pequeña señal.

CI-14 (explicación) y siguientes: **no empezadas**.

## 6. Resultado de la suite completa (observado, local, `-n 4`)

| Pasada | Resultado |
|---|---|
| 1.ª (antes de corregir) | 10 fallos, 20801 pasan, 192 saltadas |
| 2.ª (tras corregir) | **1 fallo**, 20810 pasan, 192 saltadas, 1 xfail (45 min) |

- 8 de los 10 fallos de la 1.ª pasada eran **míos**: la plantilla `gum-propagacion` cambiaba la precisión global de `Decimal`
  (`getcontext().prec = 40`) y rompía pruebas posteriores del mismo proceso (Thevenin, MNA, fuentes dependientes, bipuertos). Reproducido
  en un solo proceso y corregido con `localcontext()`. Las pruebas de UI dejaban `ACORE_DATA_DIR` puesto; ahora usan `monkeypatch`.
  La matriz `CIRCUITS_MATRIX.md` se regeneró (`tests/circuits_matriz_logica.py --write`).
- **Sin resolver**: `tests/test_circuits_ci12_ui_render.py::test_un_lienzo_sin_datos_no_dibuja_nada` falló en las **dos** pasadas
  (15 colores distintos en un lienzo que debería tener ≤ 2). Pasa **aislada**, tras mis pruebas de UI y tras las de CI-9, y pasó en
  una copia del commit anterior a este trabajo **ejecutada solo con ese grupo de ficheros**; no se ha repetido la suite completa
  sobre el commit anterior, así que **no está establecido** si ese fallo es previo (dependencia de orden/estilo Qt entre pruebas) o
  lo provoca algo de estas olas. Queda abierto.
- Entorno: se instalaron `PySide6 6.11.1`, `pytest-qt`, `pytest-xdist`, `ruff` y `requirements-test-oracles.txt`, y las librerías de
  sistema `libegl1`, `libgl1`, etc.; no son cambios del repositorio.
