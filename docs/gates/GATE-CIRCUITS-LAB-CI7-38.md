# Gate: CI-7 ola 38 — zoom sincronizado v(t)+espectro, cursores en dB/década, Mp, Q y líneas de especificación (§8.9.1, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/dreamy-newton-b26anx` · Spec §8.9.3 («cursores: pendiente en dB/déc»,
«anotaciones: Mp, Q, picos; líneas de especificación», «zooms sincronizados») · Matriz `CIRCUITS_CI7_MATRIX.md`, §2.

## 1. Veredicto

**Hecho en el Bode, el osciloscopio y el espectro; las anotaciones quedan «parciales» (faltan vistas).
CI-7 queda en cierre parcial (ver la matriz, §5).**

- **Zoom sincronizado v(t) + espectro** (`circuits/ventana_tiempo.py`, `ui/spectrum.py`, `ui/simulation.py`). Los
  dominios son distintos (tiempo/frecuencia), así que el vínculo es «el espectro es el del tramo de tiempo que se
  ve»: el zoom o el desplazamiento de v(t) recalcula el espectro sobre las muestras de ese tramo (como la FFT de
  un osciloscopio). Casilla «seguir el zoom»; el THD usa el mismo tramo y exige, como siempre, un número entero de
  ciclos de f0. Con menos de 8 muestras visibles no hay espectro y se dice.
- **Cursores con pendiente en dB/década** (`circuits/cursores_log.py`, `ui/bode.py`): `ΔdB`, décadas, octavas,
  dB/déc y dB/oct entre dos cursores A/B del Bode. Entre muestras, recta en `(log₁₀ f, dB)` (la que se dibuja).
- **Anotaciones** (`circuits/anotaciones.py`):
  - `pico_resonancia`: máximo de la curva en dB, `Mp` sobre la primera muestra y `Q = f_pico/Δf` con los puntos de
    −3 dB **respecto al pico**; solo hay resonancia si el máximo no está en un extremo y `Mp > 0`; sin los dos
    cruces, el pico se da sin `Q`.
  - `sobreimpulso`: `Mp % = (máx − y_final)/|y_final − y_inicial|·100`, con `y_final` la **última** muestra (se
    avisa si la traza aún se mueve en su último 5 %).
  - `comprueba`: ¿cumple la traza `y ≥ nivel` o `y ≤ nivel` en un tramo? Devuelve el peor punto, el margen y las
    muestras que incumplen; **falla cerrado** si el tramo no corta la traza.
- `ui/especificacion.py`: panel de línea de especificación (tipo, nivel, tramo) reutilizado por el Bode (dB,
  eje log) y el osciloscopio (V, s).
- **Límites declarados**: el `Q` de la traza es una **estimación** (exacta solo para `Q ≫ 1`) y la frecuencia del
  pico es la de una muestra (la rejilla limita la resolución); `Mp %` supone régimen alcanzado; las líneas de
  especificación **no están** en Nyquist, espectro, Smith, I-V, barrido ni trazador (la histograma ya las tenía);
  los cursores en dB/déc solo están en el Bode.

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola38_zoom_espectro.py` | **19** |
| `test_circuits_ci7_ola38_cursores_log.py` | **9** |
| `test_circuits_ci7_ola38_anotaciones.py` | **77** |
| `test_circuits_ci7_ola38_bode_vista.py` | **7** |
| `test_circuits_ci7_ola38_scope_vista.py` | **6** |
| **Total** | **118** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| `recorta` | selección por fuerza bruta con `Fraction` (9 tramos, incluidos extremos, un solo punto y vacío) |
| espectro del tramo | señal de dos mitades (200 Hz y 600 Hz, 256 muestras): el pico del tramo visible está en la frecuencia de ese tramo (±2Δf) y la otra frecuencia queda ≥ 40 dB por debajo; reiniciar la vista recupera las dos; Δf del tramo = fs/N con el N del tramo |
| cursores en dB/déc | traza **exactamente** lineal en log f: la pendiente es la misma para cualquier par (10⁻²⁰); polo simple: −20 dB/déc a 0,01 dB lejos de la esquina; contra la fórmula directa con `math.log10` |
| `pico_resonancia` | 2.º orden: `f = fn√(1−2ζ²)` (a la rejilla, 0,6 %), `Mp = 20 log₁₀(1/(2ζ√(1−ζ²)))` (a 0,02 dB y nunca por encima), `Q ≈ 1/(2ζ)` a 2 % para ζ ≤ 0,1; sin pico para ζ = 0,9; sin `Q` cuando `Mp < 3 dB` |
| `sobreimpulso` | escalón de 2.º orden: `Mp = 100·e^(−πζ/√(1−ζ²))` (a 0,01 %) y `tp = π/ωd`; hacia abajo y con *offset* |
| `comprueba` | fuerza bruta sobre una rejilla de 20 000 puntos de la recta a trozos (lineal y log, 60 trazas con semilla): el margen del dominio nunca es más optimista, el veredicto coincide con el signo del margen, y el peor punto es una muestra o un extremo del tramo |
| vistas | Bode de 2.º orden con ζ = 0,1: pico 14,1 dB a ≈ 990 Hz, Q ≈ 5, pendiente −40 dB/déc entre 10 y 100 kHz (a 0,15); página: tres pasos de zoom dejan en el espectro «N de 256 muestras» con N igual al recuento de las muestras visibles |

**Mutaciones a mano:** **26**; **25 detectadas** y **1 equivalente**. En la primera pasada sobrevivieron 5; se añadieron pruebas y 4 pasaron a detectarse (justo el mínimo de muestras, desmarcar «seguir el zoom» tras un zoom, tramo fuera de la traza por menos de una unidad, valor numérico de Mp en el texto). La equivalente es `mp <= 0` → `mp < 0` en `pico_resonancia`: con el máximo en el interior `Mp` es siempre positivo.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real.
- No hay pruebas con medidas de laboratorio para `Q` ni `Mp` (solo sistemas con forma cerrada).
- `Q` para picos anchos (`Q` bajo) no es exacto; el aviso lo dice, no lo corrige.
- El sincronizado v(t)+espectro recalcula la DFT en el hilo de la interfaz: con trazas largas el zoom podría
  notarse; no se midió.

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola38_*.py -q -p no:cacheprovider
```
Resultado observado: 118 pasan.
