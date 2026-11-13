# Gate: CI-7 ola 36 — disparo del osciloscopio normal / auto / single (§8.10)

Fecha: 2026-11-13 · Rama `claude/dreamy-newton-b26anx` · Spec §8.10 («Osciloscopio: … disparo por flanco y
nivel, **auto/single**») · Matriz `CIRCUITS_CI7_MATRIX.md`, §3 (fila «disparo auto/single»).

## 1. Veredicto

**Hecho con un límite declarado. CI-7 sigue sin declararse cerrada** (ver la matriz, §5).

- `lab/model.py`: `TriggerSpec.mode` (`"normal"` por defecto, `"auto"`, `"single"`; otro valor es
  `LabConfigError`). `ScopeData.free_run` (por defecto `False`).
- `lab/instruments.py::evaluate_scope`:
  - **normal**: como antes (sin cruce → `NO_TRIGGER`).
  - **auto**: sin cruce, **captura libre** desde el inicio de la corrida (`free_run=True`,
    `trigger_time=None`); con anchura `pre + post = 0` usa todo el tramo simulado. Con cruce, es idéntico a normal.
  - **single**: el primer cruce armado; sin cruce, `NO_TRIGGER` con el motivo «single: armed, no trigger event».
- `lab/serialize.py`: `mode` y `free_run` se leen con su valor por defecto, así que los documentos anteriores
  siguen valiendo (aditivo).
- `ui/scope.py` + `ui/simulation.py`: selector de modo (ventana fija, normal, auto, single), nivel y flanco;
  se aplica al volver a simular. Si el disparo no captura, el osciloscopio **sigue a la vista** con el estado en
  texto (antes la lectura sin datos lo ocultaba y el usuario no podía cambiar el modo).
- **Límite declarado**: sobre una corrida **ya terminada**, `single` y `normal` capturan lo mismo (el primer
  cruce); lo único que los distingue hoy es el mensaje cuando no hay cruce. No hay un disparo *armado en directo*
  que espere a un evento futuro, porque el laboratorio simula antes de mostrar.

## 2. Evidencia

`tests/test_circuits_ci7_ola36_disparo.py`: **24** pruebas.

| Qué | Oráculo (no es el código probado) |
|---|---|
| instante del disparo, 3 modos × 3 niveles | forma cerrada del escalón RC: `t = 1 ms + RC·ln(1/(1−L))`, a ±20 µs |
| auto sin cruce | la traza es la del circuito en `[0, 2 ms]`: 0 V antes del escalón (1 ms) y `1 − e⁻¹` al final (±2 mV) |
| auto con cruce = normal | misma ventana, mismo instante, mismas muestras |
| normal y single sin cruce | `NO_TRIGGER`, sin datos; `single` lo dice en el motivo |
| flanco descendente en un escalón que solo sube | `NO_TRIGGER` / captura libre |
| ida y vuelta | `ScopeData.free_run` y `TriggerSpec.mode` se serializan; sin el campo, valen `False` / `"normal"` |
| página | disparo normal sobre la senoide del generador: el cruce encierra el nivel pedido entre dos muestras; sin cruce el osciloscopio queda visible con `NO_TRIGGER`; por defecto, ventana fija como antes |

**Mutaciones a mano: 8** sobre `instruments.py`, `serialize.py` y `simulation.py`; **7 detectadas**. La
superviviente (`window=None if disparo else …` → `window=…`) es **equivalente**: el dominio da prioridad al
disparo cuando se pasan ventana y disparo a la vez.

## 3. Lo que no se ha demostrado

- Nada de esto se ha visto en una pantalla real.
- No hay disparo en directo (límite de arriba).
- El flanco `either` se comprueba en el dominio previo (`test_f8n_lab_measure`), no en la vista.

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola36_disparo.py -q -p no:cacheprovider
```
Resultado observado: 24 pasan.
