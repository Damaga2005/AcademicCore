# CI-12.3: matriz trazable — GUM con pasos y Monte Carlo

Alcance: el spec §13.4.1 (GUM: modelo, tipo A y B, combinación, grados
efectivos, balance, verificación) y §13.7 (peor caso, RSS, Monte Carlo,
rendimiento), es decir los ítems **CI-ME-01 a 03** que el spec §21.2.2 reserva
para `CI-12.3`.

## 1. Cómo leer la matriz

Cada fila dice: qué exige el spec → dónde está implementado → con qué
supuestos → qué prueba lo comprueba → **qué oráculo independiente** lo
contrasta → qué resultado dio → qué hueco queda.

## 2. Inventario por ítem del spec

| Ítem del spec | Implementación | Supuestos | Prueba | Oráculo independiente | Resultado | Hueco |
|---|---|---|---|---|---|---|
| Modelo de medida `Y = f(X₁…X_N)` | `gum.MeasurementModel` (F7-B7) | ecuación cerrada o evaluador | `test_f7b7_gum.py` | `TestEjemplosDelSpec` | exacto | — |
| Tipo A: `u_A = s/√n`, `ν = n−1` | `gum.type_a_from_observations` | `s` con `n−1` | `test_f7b7_gum.py` | `TestTipoA` | exacto | — |
| Tipo B uniforme `a/√3` | `gum.type_b_rectangular` | — | `test_f7b7_gum.py` | `TestTiposB` | exacto | — |
| Tipo B triangular `a/√6` | `gum.type_b_triangular` | — | `test_f7b7_gum.py` | `TestTiposB` | exacto | — |
| **Tipo B en U `a/√2`** | **`gum.type_b_ushape` (nuevo)** | la U es la inversa de la uniforme | `TestTiposB::test_en_u` | a mano: `0,05/√2` | `0,035355339…` | — |
| Tipo B normal `U/k` (k=2) | `gum.type_b_normal` | — | `test_f7b7_gum.py` | `TestTiposB` | exacto | — |
| **Tipo B por resolución `a = res/2`** | **`gum.type_b_resolution` (nuevo)** | el redondeo del instrumento es uniforme | `TestTiposB::test_la_resolucion` | a mano: `(res/2)/√3` | exacto | — |
| **Tipo B por exactitud «% lectura + % fondo»** | **`gum.type_b_accuracy` (nuevo)** | la exactitud es rectangular | `TestTiposB::test_la_exactitud` | a mano | exacto | — |
| Combinación `u_c² = Σc_i²u_i² + 2Σc_ic_j u_ij` | `gum.evaluate_gum` | linealización de 1.er orden | `test_f7b7_gum.py` | `TestEjemplosDelSpec` (con r=1) | exacto | — |
| `c_i = ∂f/∂x_i` analítica y numérica | `gum.MeasurementModel.get_sensitivity` | `h = max(|x|·1e-6, 1e-9)`, bilateral | `test_f7b7_gum.py` | `TestEjemplosDelSpec` | coincide | — |
| Grados efectivos (Welch–Satterthwaite) | `gum.evaluate_gum` | — | `test_f7b7_gum.py` | — | `ν_eff` | — |
| `k = t_p(ν_eff)`, `U = k·u_c` | `gum.calculate_coverage_factor` | — | `test_f7b7_gum.py` | — | correcto | — |
| Redondeo de `U` a 1–2 cifras y del valor al mismo decimal | `metrology.o4_significant` | — | `test_f8o_metrology.py` | — | correcto | — |
| Balance con `x_i, u_i, distribución, ν_i, c_i, |c_i·u_i|, %` y dominancia | `gum.UncertaintyBudget` + la vista | `test_circuits_ci12_3_metrologia_ui.py` | — | completo | — |
| **Monte Carlo sembrado (GUM-S1) para `u_c` y el 95 %** | **`metrology.o7_montecarlo.simular_gum` (nuevo)** | entradas gaussianas → cópula; si no, independiente | `TestMonteCarloDelGUM` | la `u_c` analítica (camino distinto) | `0,1–0,2 %` de diferencia | ≤ 10 000 muestras |
| **Peor caso `Σ|c_i|Δ_i`** | **`metrology.o6_tolerances` (nuevo)** | las tolerancias son independientes | `TestCalculadoraDeTolerancias` | a mano: `0,6` | exacto | — |
| **RSS `√Σ(c_iΔ_i)²`** | **`metrology.o6_tolerances` (nuevo)** | — | `TestCalculadoraDeTolerancias` | a mano: `√0,26` | exacto | — |
| **Rendimiento `P(especificación)`** con la normal y por simulación | **`metrology.o6_tolerances` (nuevo)** | la salida es normal (si no, se avisa) | `TestCalculadoraDeTolerancias` | normal frente a simulación | coinciden al 2 % | — |
| **Convención «1 % ≙ 3σ» declarada** | **`metrology.o6_tolerances` (nuevo)** | en la normal, la tolerancia es ±3σ | `TestCalculadoraDeTolerancias` | a mano: `Δ/3` | declarada | — |
| **Aviso si la salida no es normal** | **`metrology.o6_tolerances._avisos_normalidad` (nuevo)** | asimetría ≤ 0,5 y curtosis en [2, 4] | `TestCalculadoraDeTolerancias::test_la_salida_no_normal_se_avisa` | la suma de uniformes tiene curtosis 1,8 | avisa | — |
| El flujo demostrable en la UI | `ui/metrology.py` (5 pasos) | la vista llama al dominio | `test_circuits_ci12_3_metrologia_ui.py` | — | completo | — |

## 3. Lo que los oráculos cubren y lo que NO

Los oráculos de `test_circuits_ci12_3_metrologia.py` son **cálculos
distintos** de los del motor: los tipos B a mano, los dos ejemplos
verificados del spec, el peor caso y el RSS a mano, el Monte Carlo contra
la propagación analítica (que es un camino distinto) y el rendimiento normal
contra el simulado.

**No** cubren: la exactitud de la **cola** del intervalo con muchas muestras
(≤ 10 000), la correlación con entradas no gaussianas, la **trazabilidad**
de la calibración (la de F8-O) y el **informe** de la capa `metrology`
(también de F8-O).

## 4. Limitaciones medidas (supuestos que hay que conocer)

### 4.1 El paquete `metrology` es Decimal-only y sin motor propio

Las guardas de certificación F8-O (O-033, O-060, O-064) prohíben importar
`math`, convertir a `float` y reimplementar estadística dentro del paquete.
Los módulos nuevos de esta ola lo cumplen: la raíz cuadrada viene de
`math.trig.decimal_sqrt`, el muestreo de `mathlab` y la
estadística descriptiva de `mathlab.estadistica`.

### 4.2 El correlacionado solo cubre el caso gaussiano

`correlated_normal_samples` es una **cópula gaussiana**. Si alguna entrada
es no gaussiana, el muestreo es independiente y la correlación se **declara no
aplicada** (con aviso en el resultado). Una cópula gaussiana no puede
representar una suma de uniformes correlacionadas.

### 4.3 El percentil tipo 7 está reimplementado (y declarado)

`mathlab.estadistica` tiene el cuantil tipo 7, pero es **privado**; el
intervalo de cobertura del Monte Carlo lo reimplementa con la misma definición
(R-7) y lo declara.

### 4.4 El muestreo independiente llega a 10^6; el correlacionado, a 10 000

**Desde el 2026-12-23 el correlacionado admite también 10^6** y las demás entradas
pueden no ser gaussianas; lo que sigue es como estaba.

GUM-S1 propone 10^6. El muestreo independiente de `simular_gum` acepta hasta
`MAX_MUESTRAS_GUM = 1 000 000` muestras (por defecto 10 000); el límite de
10 000 se mantiene solo para el muestreo correlacionado (cópula gaussiana).
Con 10 000 muestras el intervalo de cobertura se estabiliza al ~1 %, pero la
cola de un millón no está cubierta por las pruebas.

### 4.5 La no normalidad se **detecta**, no se corrige

El motor avisa (asimetría o curtosis fuera de rango) pero **no** cambia la
propagación analítica: el GUM sigue siendo la linealización de primer orden
, y quien necesite la cola exacta debe mirar la simulación.
