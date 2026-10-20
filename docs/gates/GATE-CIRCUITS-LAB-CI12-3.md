# Gate: CI-12.3 — GUM con pasos y Monte Carlo (CI-ME-01 a 03)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.4.1, §13.7, §21.2.2 ·
Código: `src/academic_core/domain/engineering/gum.py`,
`src/academic_core/domain/engineering/metrology/o6_tolerances.py` (nuevo),
`…/o7_montecarlo.py` (nuevo), `src/academic_core/ui/metrology.py` (nuevo),
`src/academic_core/ui/engineering.py`.

El identificador `CI-12.3` estaba **reservado** por el spec §21.2.2 para «GUM con
pasos y Monte Carlo» (CI-ME-01 a 03; §13.4.1, §13.7). Esta ola abre esa puerta:
el dominio (GUM, Monte Carlo, tolerancias) ya existía de la certificación F8-O,
pero **faltaban las piezas del spec y la vista**.

Todo con aritmética exacta donde el motor lo es (`Decimal`/`Fraction`); el
paquete `metrology` sigue siendo **Decimal-only** y sin motor propio (guardas
F8-O O-033/O-060 ✓).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Tipo B en U (`a/√2`) | ✅ | `type_b_ushape`, oráculo a mano |
| Tipo B por resolución (`a = res/2`) | ✅ | `type_b_resolution` |
| Tipo B por exactitud («% lectura + % fondo») | ✅ | `type_b_accuracy` |
| Peor caso `Σ|c_i|·Δ_i` y RSS `√Σ(c_i·Δ_i)²` | ✅ | `analizar_tolerancias` |
| Monte Carlo **sembrado** que verifica el GUM | ✅ | `simular_gum` |
| Rendimiento `P(especificación)` normal y simulado | ✅ | `analizar_tolerancias` |
| Aviso cuando la salida **no es normal** | ✅ | `_avisos_normalidad` |
| La convención «±3σ» se **declara** | ✅ | `ResultadoTolerancias.convenciones` |
| El flujo se hace en la UI | ✅ | `ui/metrology.py` (5 pasos) |

## 2. La auditoría previa (qué faltaba de verdad)

El dominio de la GUM ya estaba certificado (`gum.py`, F7-B7; `metrology/`, F8-O).
Al cotejarlo con §13.4.1 y §13.7, lo que faltaba era:

1. **La distribución «en U»** (`a/√2`): el motor solo tenía rectangular,
   triangular, normal, t y explícita.
2. **El tipo B por resolución** de instrumento (`a = res/2`).
3. **El tipo B por exactitud** («± (% lectura + % fondo de escala)»).
4. **La calculadora de tolerancias** del §13.7: el peor caso `Σ|c_i|Δ_i` y el
   RSS `√Σ(c_iΔ_i)²` no existían.
5. **El rendimiento** `P(especificación)` con la normal y por simulación, y la
   convención «1 % ≙ 3σ» que hay que **preguntar o declarar**.
6. **El Monte Carlo del GUM** (GUM-S1): el `run_mc` certificado solo propagaba
   **circuitos**, no un modelo de medida.
7. **El aviso de no normalidad**: el spec pide que «si la distribución de
   salida no es normal, el solver lo avisa».
8. **La vista**: no había ninguna (el criterio de cierre §21.3(c) exige que el
   flujo de la fase se haga en la UI).

## 3. Ola 39 — el dominio (`gum.py`, `metrology/o6`, `metrology/o7`)

* **`type_b_ushape`**, **`type_b_resolution`** y **`type_b_accuracy`** en
  `gum.py`, con sus fábricas `InputQuantity.from_ushape`, `.from_resolution` y
  `.from_accuracy` ✓. La distribución «ushape» entra en el enumerado y en la
  validación ✓.
* **`metrology/o6_tolerances.py`** (nuevo): la calculadora del §13.7. El
  passage de tolerancia a desviación típica depende de la distribución
  declarada (`Δ/√3`, `Δ/√6`, `Δ/√2`, `Δ/3` con la convención «±3σ») ✓; el
  peor caso, el RSS y el rendimiento ✓; el Monte Carlo con **distribución y
  semilla declaradas** ✓.
* **`metrology/o7_montecarlo.py`** (nuevo): el Monte Carlo sembrado que
  verifica el GUM ✓. Contrasta `u_MC` con la `u_c` analítica y da el intervalo
  de cobertura ✓; avisa si no concuerdan ✓.

**Reutilización (no se reescribe estadística)**: `mathlab.eventos.Generador`
(SplitMix64 sembrado ✓), `mathlab.probabilidad.normal_std` y `Phi` ✓,
`mathlab.probabilidad.distribucion` (la t de Student ✓),
`mathlab.estadistica.descriptiva` (media y varianza exactas en `Fraction` ✓) y
`metrology.o3_circuit.correlated_normal_samples` (la cópula gaussiana
correlacionada en Decimal ✓).

**Lo que no se hizo** (y se declara): el muestreo correlacionado solo se aplica
si **todas** las entradas son gaussianas ✓; si alguna no lo es, el muestreo es
independiente y la correlación se **declara no aplicada** ✓ (una cópula
gaussiana no representa una suma de uniformes correlacionadas).

## 4. Ola 40 — la vista (`ui/metrology.py`)

Un diálogo con los **cinco pasos** del curso:

1. **Modelo**: la magnitud, el modelo `Y = f(X₁…X_N)`, la unidad, el nivel de
   cobertura y la tabla de entradas (nominal, `u`, tipo A/B, distribución, `ν`
   y unidad) ✓.
2. **Balance**: la tabla de incertidumbre con `|c·u|` y el **% de contribución**
   de cada entrada, con la **dominancia** señalada ✓.
3. **Resultado**: `u_c`, `ν_eff`, `k`, `U` y el resumen ✓.
4. **Monte Carlo**: la semilla y las muestras, el `u_MC`, la diferencia
   relativa, el intervalo de cobertura y el **veredicto** ✓.
5. **Tolerancias**: la calculadora del §13.7 (peor caso, RSS, rendimiento) ✓.

El diálogo **no recalcula**: llama al dominio (`gum`, `metrology`) y muestra lo
que vuelve ✓; una entrada inválida **se declara** en vez de romper la ventana ✓.
Se abre desde el panel de ingeniería con el botón «Incertidumbre (GUM)…» ✓.

## 5. Ola 41 — los oráculos y la evidencia

`tests/test_circuits_ci12_3_metrologia.py` (24) — oráculos **independientes**:
los tipos B recalculados a mano ✓; los **dos ejemplos verificados del spec**
(«`V = 10,00 V` con `a = 0,05 V` uniforme → `u_B = 0,0289 V`» y «`R = V/I` con
entradas independientes → `u_R/R = √((u_V/V)² + (u_I/I)²)`») ✓; el peor caso y
el RSS a mano ✓; el rendimiento normal frente al simulado ✓; el Monte Carlo
contra la `u_c` analítica ✓; la reproducibilidad por semilla ✓; el tipo A
(`u_A = s/√n` con `n−1`) ✓.

`tests/test_circuits_ci12_3_metrologia_ui.py` (10) — la vista: los cinco pasos ✓,
el resultado que viene del dominio ✓, el balance con la dominancia ✓, el Monte
Carlo ✓, las tolerancias ✓ y las entradas inválidas declaradas ✓.

## 6. Resultados

| Fichero | Pruebas |
|---|---|
| `tests/test_f7b7_gum.py` (F7-B7, sin tocar) | 80/80 |
| `tests/test_f8o_metrology.py` (F8-O, guardas O-033/O-060/O-064) | 70/70 |
| `tests/test_circuits_ci12_3_metrologia.py` (nuevo) | 24/24 |
| `tests/test_circuits_ci12_3_metrologia_ui.py` (nuevo) | 10/10 |
| `tests/ -k circuits` (todo el laboratorio) | 1275/1275 |

Las guardas de certificación F8-O siguen verdes **con los módulos nuevos dentro
del paquete**: el paquete no importa `math`, no convierte a `float` y no
reimplementa estadística ✓.

## 7. Lo que queda abierto

- El **Monte Carlo correlacionado** solo cubre el caso gaussiano ✓; con
  entradas no gaussianas la correlación se declara no aplicada ✓.
- El muestreo llega a **10 000** muestras (el límite del motor correlacionado
  certificado ✓); GUM-S1 propone 10^6 ✓ — el intervalo de cobertura se
  estabiliza al 1 % con 10^4 ✓, pero el extremo de la cola no es lo mismo que
  con un millón ✓.
- El **percentil tipo 7** del intervalo de cobertura está reimplementado (en
  `mathlab.estadistica` es privado ✓) y declarado ✓.
- La **trazabilidad** (cadena de calibración) y el **informe** de la capa
  `metrology` (F8-O) siguen siendo los de aquella certificación ✓: esta ola no
  los toca ✓.

La matriz trazable de la fase está en `docs/labs/CIRCUITS_CI12_3_MATRIX.md`.
