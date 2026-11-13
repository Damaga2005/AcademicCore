# Gate: CI-7 ola 39 — polo-cero arrastrable, flechas de ω en Nyquist y enlace traza → esquema (§8.9.1, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/dreamy-newton-b26anx` · Spec §8.9.1 («Polo-cero: región de estabilidad,
arrastrar polos; Nyquist: sentido de ω») y §8.9.3 («enlace con el esquema: clic en traza resalta el nodo») ·
Matriz `CIRCUITS_CI7_MATRIX.md`, §1 y §2.

## 1. Veredicto

**Polo-cero y flechas: hechos. Enlace traza → esquema: parcial. CI-7 queda en cierre parcial (ver la matriz, §5).**

- **Polo-cero arrastrable** (`circuits/polo_cero.py`, `ui/polo_cero.py`, pestaña «Polos y ceros (arrastrar)» de
  la página de control):
  - `SistemaPC`: polos y ceros reales o en **pares conjugados** (se valida). `H(0) = 1` se mantiene (la ganancia se
    normaliza; con un polo o cero en el origen, `K = 1`). `estado()` = estable / marginal / inestable.
  - `mover`: un elemento real sigue real (solo cambia `re`); mover un elemento de un par complejo mueve su
    conjugado a la imagen especular; un par no se vuelve real arrastrando a `im = 0`.
  - `bode` y `escalon` **no son algoritmos nuevos**: usan `control.tf.ZPK.evaluate` y
    `control.response.step_response` (fracciones parciales analíticas con `Decimal`). La fase se desenvuelve.
  - `parsea`: lee `-10 -3+4j …`; cada complejo añade su conjugado; coma decimal; lo que no se entiende es
    `EntradaInvalida` (también los exponentes fuera del rango de `Decimal`).
  - Vista: plano s con la frontera de estabilidad (eje jω), polos × y ceros ○ que se arrastran con el ratón
    (radio de agarre de 14 px) o con el teclado (`[` y `]` eligen, Alt + flechas mueven); el Bode y el escalón se
    recalculan mientras se arrastra con menos puntos (31 y 100) y con todos (81 y 240) al soltar. El estado y los
    valores de polos y ceros salen también en texto.
- **Flechas de sentido de ω en el Nyquist** (`circuits/flechas.py`, `PlotWidget.flechas`, `ui/nyquist.py`): 4 por
  rama (ω > 0 y el espejo ω < 0, que ya viene en el orden de recorrido) a distancias iguales de longitud de arco
  en el plano normalizado; la flecha lleva la dirección de la cuerda entre muestras.
- **Enlace traza → esquema** (`PlotWidget.curva_elegida`, `curva_en`, `resalta_curva`,
  `SchematicView.resalta_red`, `ui/simulation.py`): un **clic** (sin arrastrar, sin Mayús, botón izquierdo) a menos de
  8 px de una curva la elige, la pinta más gruesa y marca en el esquema de la corrida la **red** de su sonda
  (cables y pines de toda la red). Vale para el osciloscopio (cada traza por su clave de sonda) y, con la única
  sonda de la corrida, para el Bode, el Nyquist, el Nichols y el espectro. Una curva que no es de una sonda
  (digital, especificación…) no cambia la red y lo dice. Simular de nuevo limpia la marca.
- **Corregido durante la ola**: `PlotWidget.desplazar` no repintaba (el arrastre solo se veía al siguiente
  evento). Y un defecto propio, cazado por la prueba: las flechas del Nyquist normalizaban la dirección con el
  rango de las dos curvas y el dominio con el de cada una, y salían torcidas.
- **Límites declarados**: el enlace es solo traza → red (no esquema → traza) y solo en las gráficas de la página
  de simulación que cuelgan de una sonda; el polo-cero no tiene plano z, no añade ni quita elementos con el ratón
  y fija `H(0) = 1`; las flechas son triángulos de 12 px sin comprobar en pantalla real.

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola39_polo_cero.py` | **38** |
| `test_circuits_ci7_ola39_polo_cero_vista.py` | **9** |
| `test_circuits_ci7_ola39_flechas.py` | **11** |
| `test_circuits_ci7_ola39_enlace.py` | **12** |
| **Total** | **70** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| Bode de 2.º orden | módulo y fase de `ωn²/(s²+2ζωn s+ωn²)` con `math` (ζ de 0,1 a 0,95), a 10⁻⁶; la fase es monótona y no pasa de −π |
| escalón de 2.º orden | `1 − e^(−ζωn t)(cos ωd t + ζ/√(1−ζ²) sin ωd t)` a 10⁻⁹ |
| 1.er orden y cero real | `1/√(1+(ωτ)²)`, `1 − e^(−t/τ)`; `(1+s/a)/(1+s/p)` con `complex` de Python |
| `H(0) = 1` | 15 sistemas aleatorios (semilla): `\|H(j·2π·10⁻⁹)\| ≈ 1` y el escalón acaba en 1 (a 10⁻⁵) |
| mover | el original no cambia; el conjugado es el espejo; el real sigue real; un par no se vuelve real; alejar el polo del eje baja el pico del escalón y cruzar al semiplano derecho lo hace inestable |
| arrastre real | eventos de ratón (`QTest`): el polo queda donde se soltó (±1 px) y el Bode del sistema nuevo coincide con la forma cerrada con ζ y ωn nuevos; el pico del escalón es `1 + e^(−πζ/√(1−ζ²))` (±0,02) |
| flechas | circunferencia antihoraria: tangente `(−sin θ, cos θ)` y equiespaciadas en ángulo (2·10⁻³); recta: posiciones `(k+½)/n` exactas; la dirección en datos es paralela a la cuerda aunque los ejes difieran 1000× (10⁻⁹); Nyquist de 1/(1+jω): las 8 flechas están sobre la circunferencia `(x−½)²+y²=¼`, paralelas a su tangente horaria (< 0,05 de seno, medido ≤ 1,3°) |
| `curva_en` | 400 píxeles aleatorios: la curva elegida es la de menor distancia punto-segmento calculada **aquí** sobre las polilíneas de píxel (≤ 8 px) |
| clic y arrastre | un clic emite; un arrastre de 40 px, el botón derecho y Mayús + clic no emiten; la curva resaltada cambia la imagen del widget y se quita |
| enlace | la sonda `vout` mide la red `out` del RC de la página y `vin` la red `in`; un clic real en la traza de `vin` marca una de las dos redes y resalta la curva; la imagen del esquema cambia al marcar y vuelve al quitar |

**Mutaciones a mano:** **22 diseñadas, 21 ejecutadas** (una, la guarda de conjugados duplicados de `parsea`, no se ejecutó porque su patrón no coincidía y **no** se reintentó); **20 detectadas** y **1 equivalente**. En la primera pasada sobrevivieron 4; se añadieron pruebas y 3 pasaron a detectarse (desenvolver la fase por debajo de −π con un sistema de 3.er orden, línea vertical en las flechas, arrastre de 80 px sobre una curva horizontal que no es clic). La equivalente es el signo de `im` al arrastrar un par: se toma el valor absoluto.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real: el arrastre se prueba con eventos de ratón sintéticos y la geometría pura, no con la sensación de fluidez.
- Tiempo del arrastre: Bode ≈ 70 ms y escalón ≈ 180 ms por recálculo completo en este contenedor; durante el
  arrastre se usan menos puntos y se agrupan eventos (30 ms), pero **no se midió** la latencia con la interfaz abierta.
- Los límites del enlace (arriba) y del polo-cero (sin plano z).

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola39_*.py -q -p no:cacheprovider
```
Resultado observado: 70 pasan.
