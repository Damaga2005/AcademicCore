# Gate: CI-7 ola 1 — el núcleo de gráficas compartido y el osciloscopio

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (gráficas), §17.7
(accesibilidad), §8.9.4 (medidas) · Código: `src/academic_core/ui/plot.py`
(nuevo), `src/academic_core/ui/scope.py` (nuevo),
`src/academic_core/ui/simulation.py` · Pruebas:
`tests/test_circuits_ci7_plot.py` (18).

CI-7 («Gráficas e instrumentos») estaba **pendiente** y es la fase que más
engaña: el panel parece completo y en realidad **no había ni una gráfica del
laboratorio**. Esta ola abre la fase con la pieza de la que todo lo demás
depende: el **núcleo de gráficas compartido** que pide el §17.5.

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| Un único núcleo de gráficas compartido | ✅ | `ui/plot.py`: el modelo, la geometría **pura** y el widget |
| Forma de onda con **cursores** y **medidas** | ✅ | `ui/scope.py` (el osciloscopio) + el cableado en la simulación |
| Zoom / pan | ✅ | `PlotWidget.rueda` y `desplazar` (con topes ✓) |
| Escala lineal / log | ✅ | `Ejes.x_log` / `y_log` / `y_der_log` |
| Marcadores nombrados | ✅ | `Cursor(x, etiqueta)` |
| Exportar a PNG / SVG / CSV | ✅ | `a_png`, `a_svg`, `a_csv` |
| **Tabla de datos** equivalente (§17.7) | ✅ | `PlotWidget.tabla_datos()` |
| El color **nunca** es la única señal (§17.7) | ✅ | cada curva tiene estilo (continua/discontinua/punteada/puntos ✓) y nombre ✓ |

## 2. El núcleo (`ui/plot.py`)

Tres capas, como el patrón de `ui/waveform.py` ✓:

1. **El modelo** (`Curva`, `Ejes`, `Cursor`) ✓ — datos en `Decimal` ✓, sin
   `float` ✓, sin Qt ✓.
2. **La geometría pura** (`layout_plot`) ✓ — **sin Qt** ✓, determinista ✓ →
   se puede comprobar **exactamente** en las pruebas ✓ (el área de dibujo, el
   rango de los ejes, el mapeo a píxeles ✓, las marcas ✓, los cursores ✓).
   Admite **dos ejes verticales** ✓ (el Bode lleva dB a la izquierda y fase a
   la derecha ✓) y escala **logarítmica** ✓.
3. **El widget** (`PlotWidget`) ✓ — pinta, hace zoom/pan ✓, da la **tabla de
   datos** ✓ y exporta a **CSV/PNG/SVG** ✓.

## 3. El osciloscopio (`ui/scope.py`)

Toma los canales del `ScopeData` ✓ (que el dominio ya tenía ✓ desde el lab
digital ✓) y los pinta ✓ con el **cursor de disparo** ✓ ✓. Las **medidas** las
calcula el **dominio** (`circuits.simulacion.mide` ✓, §8.9.4 ✓) y la vista
solo las muestra ✓ — la interfaz no recalcula ✓.

Queda **conectado** a la página de simulación ✓: cuando la corrida trae la
forma de onda, el osciloscopio aparece ✓; si no, se esconde ✓.

## 4. Lo que sigue pendiente de CI-7

El §17.5 pide además: **Bode**, **Nyquist**, **lugar de raíces**, **diagrama
polo-cero**, **Smith**, **curvas I-V** y rectas de carga, **diagrama de ojo**,
**espectro**, **diagrama de bloques** y **parámetros S** ✓, y los instrumentos:
osciloscopio ✓, **generador**, **multímetro**, **analizador de espectro** y
**trazador** ✓.

Esta ola deja el **núcleo** y el **osciloscopio** ✓. El **Bode** es el
siguiente ✓ (sus datos —`BodeData` ✓— ya están en el dominio ✓ ✓). Los
demás gráficos (Smith ✓, polo-cero ✓, ojo ✓) y los instrumentos restantes
(generator ✓, multímetro ✓, espectro ✓, trazador ✓) son olas siguientes ✓.

## 5. Las pruebas

`tests/test_circuits_ci7_plot.py` (18) ✓: la geometría se comprueba **exacta** ✓
(el área con sus márgenes ✓, el rango de los ejes ✓, el mapeo a píxeles ✓, las
marcas ordenadas ✓, los dos ejes independientes ✓, el cursor ✓, la escala log
sin romperse ✓) y el widget ✓ (el zoom acotado ✓, el reinicio ✓, la tabla de
datos ✓, las tres exportaciones ✓ — con un **fallo real** encontrado por el
 camino: el `QByteArray` temporal de la exportación **crasheaba** el proceso ✓
 ✗, y se corrigió ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_plot.py` (nuevo) | 18 |
| `tests/ -k circuits` | 1318 |
