# Gate: CI-7 ola 31 — espectro dB/lineal/densidad con THD, zoom vertical y por rectángulo, recorte y rendimiento

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.9.1 («Espectro: dB/lin, V/√Hz,
armónicos, THD»), §8.9.3 («zoom por rectángulo y por eje»; «60 fps») y §8.15 («gráfica con 10⁶ puntos
< 50 ms por frame»).

## 1. Qué se hizo

**Espectro** (`circuits/espectro_escalas.py`, `ui/spectrum.py`)
- Escala dB / lineal (pico) / densidad `A_rms/√RBW` (V/√Hz), con eje log en las dos últimas.
- Campo f0: THD con `simulacion.thd` (ya existía en el dominio, CI-6; la vista no lo enseñaba) y los
  armónicos `k·f0` marcados en la escala elegida. En densidad se avisa de que la altura de un tono
  depende del RBW.

**Zoom** (`ui/plot.py`)
- Vertical: Ctrl+rueda, Ctrl+«+»/«−», ↑/↓. Por rectángulo: Mayús+arrastre. Los dos ejes verticales se
  encuadran cada uno en su rango (`Ejes.y_der_min/y_der_max`, nuevos; sin ellos, el derecho usa
  `y_min/y_max` como antes).
- `zoom_para`: la inversa de `rango_visible`.

**Defecto previo corregido: lo que queda fuera de la vista se pintaba aplastado contra el borde.**
`_Escala.a_pix` acota el píxel al marco; con zoom, un tramo fuera de la vista se dibujaba como una línea
pegada al borde, que parece una saturación. Ya pasaba con el zoom horizontal en el borde izquierdo.
Ahora cada polilínea se recorta exactamente al área (Liang–Barsky, `recorta_polilinea`) y se pintan
los trozos (`Trazo.tramos`); `Trazo.trazos` sigue igual por compatibilidad.

**Rendimiento.** Una curva diezmada continua se pinta como **envolvente por columnas** (un rectángulo
de 1 px por columna, `columnas_de_polilinea`, en una sola llamada `drawRects` y sin antialias) en lugar
de una polilínea de miles de tramos verticales largos. Qt tardaba ≈ 21 ms en rasterizar la polilínea y
tarda ≈ 2 ms con los rectángulos (1,3 % de píxeles distintos, redondeo de los extremos). Las curvas
discontinuas y punteadas siguen como polilínea: el estilo es la señal no cromática de §17.7.

## 2. Medidas (este contenedor, sin pantalla, 800×400, senoide de 10⁶ puntos, 60 fotogramas de zoom)

| | antes (main) | después |
|---|---|---|
| mediana | 9,5–24 ms según la ronda | 6,7–8,3 ms |
| p90 | 28–30 ms | 8,2–11,5 ms |
| máximo en régimen | 31–35 ms (55–58 ms con una recolección de basura) | 9–14 ms |
| primer fotograma tras `fijar` | — | ≈ 37–42 ms |

El pico de ≈ 55 ms de antes era el recolector de basura de Python recorriendo los ~3·10⁶ objetos de la
curva (con `gc.disable()` desaparecía). Ahora queda por debajo de los 50 ms del §8.15 en todos los
fotogramas medidos, y por debajo de 1/60 s en régimen. **Sin medir en pantalla real ni en otra
máquina.**

## 3. Evidencia

`tests/test_circuits_ci7_ola31_espectro_zoom.py`: **35** pruebas (34 normales + 1 `perf`).

| Qué | Oráculo |
|---|---|
| lineal y densidad | tono de amplitud A en bin exacto: A y `A/√2/√(ENBW·Δf)` con el ENBW en forma cerrada (1; 1,5), < 10⁻⁹ |
| densidad del ruido | ruido blanco sembrado: media de densidad² → σ²/(fs/2), ±10 % con ~2 000 bins |
| THD y armónicos | `√(0,1² + 0,05²)` en forma cerrada; alturas 1, 0,1 y 0,05 |
| zoom | `zoom_para` ∘ `rango_visible` = identidad (lineal y log, 200 casos); rectángulo en píxeles → los valores que encuadra |
| recorte | triángulo cortado: salidas en x = 25 y 75 (analíticas); propiedad contra muestreo denso en 6 polilíneas aleatorias |
| envolvente | contra muestreo denso de cada segmento; píxeles contra la polilínea de Qt (< 3 %) |
| rendimiento | `perf`: máximo < 50 ms y p90 < 1/60 s tras el primer fotograma |

Mutaciones a mano: **31** en cuatro tandas; se añadieron pruebas para 6 supervivientes. Quedan 4
**equivalentes**: `setClipRect` (la geometría ya llega recortada), la guarda de 4 px antes de recortar
el rectángulo (la repite la de después) y, por separado, las ramas `entra` y `sale` del recorte (cada
una cubre a la otra).

## 4. Límites

- Densidad espectral: correcta para ruido; para un tono depende del RBW (se dice en la vista).
- El zoom vertical comparte factor en los dos ejes (cada uno en su rango).
- Rendimiento medido sin pantalla.
