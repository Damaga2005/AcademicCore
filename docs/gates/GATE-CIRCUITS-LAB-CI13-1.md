# Gate — Circuitos, CI-13 ola 1: corrector numérico (2026-11-14)

**Estado: hecha en su alcance (§1), CI-13 sigue abierta (§6).** Local, Linux, Python 3.13, sin pantalla. **No es CI**:
la CI de GitHub no se ha ejecutado.

Petición: «Sigue implementando el lab de circuits». La ola 53 dejó como siguiente fase del orden recomendado (§21.2)
CI-13, sin empezar en lo esencial, y bloqueados por ella dos opcionales (signo de la ganancia y cifras al corregir,
líneas 3666 y 4699 del spec). Esta ola hace el primer trozo coherente de CI-13: **el corrector numérico** de §15.4.1 con
la salida de §15.4.5, el subconjunto `numerico` de B.2 y el catálogo de errores típicos.

## 1. Inventario del alcance de esta ola

| Ítem del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| §15.4.1.1 parseo: prefijos, unidades, `×10^n`, `E`, notación de ingeniería, coma decimal | `exercises/respuesta.py::lee` (también `·10^(−3)`, `10⁻³`, RKM `4k7`/`4R7`, prefijo sin unidad `2k`) | 17 formas + 4 prefijo solo + 21 rechazos + 500 casos metamórficos de prefijo + 300 de coma/punto | **hecho** |
| §15.4.1.2 coherencia de unidad (mA por A se acepta y anota; otra dimensión, «has dado una tensión; se pedía una corriente») | `corrector._valor_del_alumno` | 6 pruebas + 100 casos metamórficos V/mV | **hecho** |
| §15.4.1.3 tolerancia por tipo de magnitud (tabla del spec), configurable | `exercises/tolerancias.py` | defectos, bordes exactos, 300 casos sembrados, fase módulo 360°, 10 rechazos | **hecho salvo** «por celda de rejilla» (gráficas) y «k correcto» (incertidumbre) |
| §15.4.1.4 crédito parcial por pasos | `corrector.corrige` (puntos por objetivo) | FE-CCE-2 30/40/30 | **hecho** |
| §15.4.1.5 arrastre de errores (on/off por pregunta) | reevaluación de la `formula` del paso con los valores del alumno | 9 pruebas (200 casos sembrados contra `Fraction`) | **hecho** |
| §5.6.1 datos de respaldo del enunciado | `respaldo` por objetivo | 1 | **hecho** |
| §15.4.1.6 equivalencias de forma (`1/(1+sRC)` = `ω_c/(s+ω_c)`) | — | — | **no hecho** (tipo `expresion`) |
| §15.4.5 salida: veredicto, puntos, por paso, errores típicos, pistas, arrastre, digest | `Correccion.a_dict` | 3 | **hecho** |
| §15.4.5 errores típicos por patrón, catálogo con la causa en `mistakes.py` | `exercises/mistakes.py` (13 genéricos) + `errores_tipicos` del ejercicio | uno por cada genérico de `dc`, dB, fase, indistinguible, ambiguo | **hecho** |
| §10.24 signo de la ganancia opcional | `signo_libre` | 2 | **hecho** (bloqueado desde la ola 53) |
| §15.2 «cifras significativas opcionales» | `cifras` por objetivo | 1 (3 respuestas) | **hecho** (bloqueado desde la ola 53) |
| §10.24 modo examen sin pistas / modo estudio | `modo` | 1 | **hecho** en la corrección; sin UI |
| §15.8.2 erratum de la solución oficial | `erratum` por objetivo | 2 | **hecho** |
| §10.24 dB frente a razón, ω frente a f «con conversión marcada» | — | — | **no hecho**: se detectan como error típico (`factor-2pi`), no se convierten |
| B.2 `circuits-exercise/1` | `exercises/ejercicio.py::carga`, solo objetivos `numerico` | 29 rechazos al cargar | **en parte** |

## 2. Diseño

- **Referencia por dos caminos**: cada objetivo da `formula` (lenguaje cerrado de `equations`, sin `eval`), `esperado`
  o las dos; con las dos, si no coinciden dentro de la tolerancia, el ejercicio **se rehúsa al cargar** (salvo
  `erratum`). Una tolerancia relativa con referencia nula también se rehúsa: obligaría a la igualdad exacta sin decirlo.
- **Arrastre**: solo si alguna magnitud que usa la fórmula del paso la dio el alumno **fuera** de tolerancia (si estaba
  bien, el paso se corrige contra la referencia: si no, las tolerancias se sumarían). El valor arrastrado se acepta con
  la tolerancia del paso y da `credito_arrastre` (1 por defecto) de los puntos. Arrastre apagado por defecto: el spec lo
  quiere declarado por pregunta.
- **Errores típicos**: explican, no dan puntos. Uno cuyo valor cae dentro de la tolerancia del correcto no se informa
  (no se distingue). Si coinciden varios, se dice que no se sabe cuál.
- **Sin unidad**: se supone la pedida y se anota; `2k` sin unidad es 2000 en la unidad base. Escribir `2` en un objetivo
  en W pensando en mW lo detecta `unidad-mil`.
- **Veredicto por puntos**: `correcto` = todos, `incorrecto` = ninguno.
- **Digest**: SHA-256 del ejercicio canónico, las respuestas, el modo y las versiones del corrector y del catálogo.

## 3. Evidencia

- **Oráculos**: los valores esperados de las pruebas se calculan con `Fraction` en la propia prueba, no con el evaluador
  de `equations` que usa el corrector. Casos generados con semilla fija (1301–1305). Es evidencia sobre esos casos.
- **Defecto propio cazado al probarlo**: `4k7` sin unidad en un objetivo en kΩ se multiplicaba dos veces por el prefijo
  (4,7 MΩ); y `2k` no se leía. Prueba `test_prefijo_sin_unidad_no_se_multiplica_dos_veces`.
- **Mutaciones** (copia aparte del árbol, 26): primera pasada 19/26. De las 7 vivas, 2 eran código redundante (se
  quitó: el vaciado de pistas en modo examen y el veredicto por estados, que pasó a ser por puntos) y 5 eran huecos de
  las pruebas (arrastre con lo anterior dentro de tolerancia, error indistinguible, dos cifras, dimensión sin esperado,
  mensaje de la coma ambigua); con las pruebas nuevas, **26/26**.

## 4. Comandos (local, no CI)

```text
pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci13_corrector.py \
  tests/test_architecture.py tests/test_eng_security.py tests/test_mathlab_arch.py \
  tests/test_circuits_ci2_examenes.py tests/test_f9_correction.py \
  -m "not slow and not perf and not external"
# 217 passed (159 nuevas)
ruff check --select BLE,B,E9,F src/academic_core/domain/circuits/exercises tests/test_circuits_ci13_corrector.py
# All checks passed
```

No se ha cambiado ningún módulo existente (solo el paquete nuevo `domain/circuits/exercises/`), así que la batería de
regresión de los ~430 ficheros de circuitos **no se ha repetido**.

## 5. Lo que no se ha demostrado

- La CI de GitHub; la suite completa.
- Que el lector entienda toda forma que escribe un alumno: lo que no reconoce lo rehúsa (`ilegible`, sin puntos), no lo
  adivina. `1 000` (separador de miles) y `MA` por `mA` no se aceptan como el alumno querría.
- Que el catálogo genérico cubra los errores reales de los exámenes: está hecho de los del spec (§15.4.5, §10.24), no
  extraído de los exámenes corregidos.
- Ningún examen real se ha transcrito a B.2 en esta ola: el ejemplo de las pruebas es el FE-CCE-2 del spec.

## 6. Huecos de CI-13 que quedan (nombrados)

- Tipos de pregunta distintos de `numerico` (§15.1): `expresion` (equivalencia simbólica y en 7 puntos),
  `funcion-transferencia`, `circuito` (§15.4.3, por comportamiento), `region-de-trabajo`, `grafica`,
  `grafica-asintotica` (§15.4.4), `valores-normalizados`, `incertidumbre` (con k), y el resto.
- Generador sembrado hacia atrás, plantillas y niveles de dificultad (§15.3), con sus trampas didácticas (línea 4830).
- Validación de especificación para diseños con varias soluciones (§15.10).
- Apertura en el laboratorio, modo examen en la UI (§15.5), maestría (§15.6), importación (§15.7).
- Transcripción de los exámenes reales a `tests/fixtures/circuits_exams/` (§15.8); requiere D32 (revisión humana).
- Servicio de aplicación y UI del corrector: hoy solo existe el dominio.
