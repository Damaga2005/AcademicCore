# Gate: CI-7 ola 37 — osciloscopio: lin/log, carriles apilados, carril digital y marcadores de evento (§8.9.1, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/dreamy-newton-b26anx` · Spec §8.9.1 («Formas de onda: varios carriles
analógico y digital, apilado/superpuesto; lineal/log; marcadores de evento») · Matriz `CIRCUITS_CI7_MATRIX.md`, §1.

## 1. Veredicto

**Hecho, salvo el carril digital independiente (la fila queda «parcial»). CI-7 queda en cierre parcial (ver la matriz, §5).**

- `circuits/carriles.py` (dominio, sin Qt):
  - `digitaliza(puntos, alto, bajo)`: comparador de **dos umbrales** (disparador de Schmitt) sobre la traza. Sube
    al *alcanzar* `alto`, baja al *alcanzar* `bajo`; entre ambos mantiene el estado. Los flancos se interpolan
    sobre la recta que une las muestras (la que se dibuja) y la salida es una escalera exacta (dos puntos con la
    misma abscisa por flanco). Estado inicial: 1 si la primera muestra es `≥ alto`, 0 en otro caso.
  - `eventos(puntos, nivel)`: cruces del nivel (↑ y ↓), máximo y mínimo, ordenados por abscisa.
- `ui/scope.py`:
  - **Disposición**: «superpuestos» (como antes) o «apilados» (un carril por canal, y uno digital si se pide). Los
    carriles y la gráfica principal comparten zoom y desplazamiento del eje de tiempo
    (`PlotWidget.vista_cambiada` + `fijar_vista_x`). La gráfica principal sigue recibiendo todas las curvas
    (tabla de datos, exportación y cursores no cambian).
  - **Lin/log** independientes para el tiempo y el eje vertical. En log no se pintan los puntos `≤ 0` y la vista
    dice cuántos; la tabla de datos y los cursores conservan todos.
  - **Carril digital** del canal de los cursores, con umbral (por omisión, el punto medio entre mínimo y máximo) e
    histéresis; superpuesto va en el eje derecho fijo de −0,25 a 1,5.
  - **Marcadores de evento**: se marcan los primeros 200 y se dice cuántos hay.
- **Límites declarados**: el carril digital se **deriva** de un canal analógico; no hay entradas digitales
  independientes (el analizador lógico es otro instrumento y no se mezcla). Los eventos son calculados: el usuario
  no los coloca. Con ≥ 4 canales apilados el alto mínimo de cada carril es 120 px (sin comprobar en pantalla real).

## 2. Evidencia

`tests/test_circuits_ci7_ola37_carriles.py`: **88** pruebas (dominio). `tests/test_circuits_ci7_ola37_vista.py`: **15**
(vista). Total **103**.

| Qué | Oráculo (no es el código probado) |
|---|---|
| Schmitt contra **fuerza bruta** | simulación del comparador sobre la recta a trozos evaluada con `Fraction` en una rejilla de 1/2000; mismas transiciones y misma secuencia; el instante del dominio queda a menos de un paso de rejilla antes del de la fuerza bruta (40 trazas aleatorias con semilla) |
| invariantes | los flancos alternan; en cada flanco la curva vale **exactamente** el umbral (evaluada con `Fraction`, 10⁻³⁰); la escalera solo vale 0/1, con abscisas no decrecientes y los mismos extremos que la traza (40 trazas) |
| diferencial | sin histéresis, los flancos son los cruces de `cursores.cruces` (otra implementación de la ola 29), a 10⁻³⁰ |
| histéresis | un rebote de ±0,05 con banda de ±0,1: 4 flancos sin banda, 2 con banda, en `4 + 0,05/0,95` y `5 + 1,1/2` (Fraction) |
| bordes | igual al umbral cuenta como alto; salto en abscisa repetida; vacía y una sola muestra; `bajo > alto`, `float`, abscisas decrecientes y `NaN` rechazados |
| eventos de una senoide | `sin(2π·5·t)`: ↓ en `T/2 + kT` (a 10⁻⁶), ↑ en `kT`, máximo y mínimo en `T/4`, `3T/4` módulo `T` (a 2·10⁻⁴) |
| vista | senoide de 1 kHz de 1 V: flancos del carril digital en `k·0,5 ms` (a 20 µs); con umbral 0,5 V e histéresis 0,2 V, ↑ en `1/12 ms` y ↓ en `(π − asin 0,3)/(2π) ms`, a 2 µs; carriles = canales (+1 digital); zoom de un carril = zoom de los demás y de la principal |
| log | en `y` log, todo lo pintado es `> 0` y el rango no baja de 0; el modelo conserva los 801 puntos; en `t` log se omite `t = 0`; sin ningún positivo no se cae |

**Mutaciones a mano:** **14**, todas detectadas (carriles: estado inicial `≥`, `≥` de subida, `≤` de bajada, `b > a`, cierre de la escalera, orden de eventos; vista: marcadores solo en el carril del canal de los cursores, propagación del zoom, eje digital fijo, umbral automático, signo de la histéresis, tope de 200 eventos, filtro log, aviso de vista). Una (estado inicial con `≥`) **sobrevivió** a la primera tanda y se cerró con la prueba «igual al umbral cuenta como alto».

## 3. Lo que no se ha demostrado

- Nada de esto se ha visto en pantalla real: el aspecto del apilado, la altura de los carriles y los marcadores
  son geometría comprobada, no imagen revisada.
- Los carriles no se probaron con 10⁶ puntos: el presupuesto de 50 ms por fotograma de la ola 31 es de la gráfica
  única; el apilado pinta N gráficas.
- El digital independiente (bus) no existe.

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola37_carriles.py tests/test_circuits_ci7_ola37_vista.py -q -p no:cacheprovider
```
Resultado observado: 103 pasan.
