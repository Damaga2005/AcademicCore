# Gate: CI-8 ola 1 — Calculadoras base con segundo camino

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §14.2.1 (DC/tiempo),
§14.2.2 (dB) y §14.2.4 (op-amp ideal) · Código:
`src/academic_core/domain/engineering/circuits/{calculadoras,calc_dc,calc_tiempo,calc_opamp}.py`

Primera ola de CI-8: 13 calculadoras que cumplen el contrato CI-0 de
verdad (entrada estricta, convención declarada donde toca, traza con
motivo, `float` prohibido, segundo camino EJECUTADO con sello, validez y
digest) más el registro `CALC` con buscador por magnitud/asignatura
(§14.4). Lo que pide modelos de CI-9 (op-amp real, rails) o series E
completas (E48+) no entra y se dice en cada ficha.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| 13 calculadoras con ficha B.4 | ✔ | `CALC` con id, área, título, entradas, validez, método alt y asignatura |
| Valores exactos | ✔ | Ohm (12 fórmulas), Δ↔Y (Kennelly ordenado), Millman N ramas, Thevenin+Pmax, tau, RLC, eficaz, dB, op-amp ×5 |
| Segundo camino ejecutado | ✔ | MNA sellado (serie/paralelo, divisor, puente, Millman, op-amp), ida y vuelta (Δ↔Y, dB), exhaustivo (series E), transitorio numérico (tau, RLC), muestreo Decimal (eficaz) |
| Traza con motivo | ✔ | todo resultado lleva ≥1 paso con motivo; `explica_el_metodo` |
| Determinismo | ✔ | mismo digest en dos corridas, probado |
| Buscador §14.4 | ✔ | por id, título, asignatura y área |
| Mensajes en castellano | ✔ | cada rechazo dice el motivo y la forma buena |

**47 pruebas** en `tests/test_circuits_ci8.py`.

## 2. Bugs cazados por la propia red (9 + 1 upstream)

Nueve estaban en código nuevo de la ola; seis habrían dado sellos
`difiere` o excepciones en el camino que se presenta como garantía:

| # | Bug | Dónde |
|---|---|---|
| 1 | `Fraction` a `Quantity` en el MNA del divisor y del puente: el segundo camino reventaba siempre | `calc_dc.py` |
| 2 | `elemento.upper()[0]` contra claves minúsculas: R/C/L se rechazaban siempre | `calc_dc.py` |
| 3 | Δ→Y con orden permutado (devolvía Rc, Ra, Rb): la vuelta no cuadraba | `calc_dc.py` |
| 4 | Vuelta Y→Δ→Y con índices rotados: tampoco cuadraba | `calc_dc.py` |
| 5 | Sumador/restador con refs `SV1`/`QV1`/`RF` (letra no coincide con tipo): el MNA no resolvía | `calc_opamp.py` |
| 6 | Tres llamadas a `_res` en `calc_db` con `convenciones` desplazada (string donde va tupla): `ValueError` al sellar dBm/dBV/suma | `calc_tiempo.py` |
| 7 | Adimensional imposible de escribir («20» con unidad «1» no se entendía): dB de razón y ciclo PWM sin entrada | `contrato.py` |
| 8 | `magnitud(12.0)` aceptaba el `float` (P1 agujereado: `str()` antes de la puerta) | `contrato.py` |
| 9 | Gemelo RLC con paso ciego y carrera larga: caía en la banda del bug upstream | `calc_tiempo.py` |

## 3. Hallazgo upstream para F8-L (no se toca aquí)

El TR de producción (`mna/transient.py`) **explota en una banda de `h`**
en la respuesta al escalón del RLC serie (R=10, L=10 mH, C=100 µF,
fuente 1 V): el LTE canta E=1e8 desde el paso 1 y Newton falla hacia el
paso 160, con valores de millones en un circuito de 1 V.

| h | h·ω₀ | Estado | Pico |
|---|---|---|---|
| T/6.3 (1 ms) | 1.0 | completa | 1.206 (grueso pero acotado) |
| T/31 (200 µs) | 0.2 | completa | 1.1649 |
| T/50 (125.6 µs) | 0.126 | **diverge** | E=1e8 desde el paso 1 |
| T/126 (50 µs) | 0.05 | **diverge** | — |
| T/500 (12.6 µs) | 0.0126 | **diverge** (entre 10 y 20 ms) | — |
| T/628 (10 µs) | 0.01 | completa | **1.16303 = teoría** |
| T/5000 (1.26 µs) | 0.00126 | **diverge** | — |

No es el paso final residual (tstop=4000·h exacto también diverge) ni el
paso 1 (carreras de 20 pasos completan con todo h). Las que completan
dan la teoría al milímetro, así que el motor es exacto donde converge y
ciego donde no. Se deja como tarea F8-L con esta tabla como repro; la
calculadora lo rodea por diseño (§4), no lo esconde.

## 4. Decisiones tomadas al hacerlo

1. **Gemelo RLC de pico corto + final analítico.** El permanente de un
   escalón con IC nulas ES la fuente (exacto, sin simular); solo el pico
   necesita el numérico, en 2 periodos. Menos pasos, menos banda.
2. **Divisores no redondos (64/256/1024).** Sin teoría que los avale:
   escalera determinista con lo observado; el `detalle` del sello dice
   qué peldaño sirvió.
3. **Millman de una rama: valor exacto, sello honesto.** Con una sola
   rama el MNA de verificación queda flotante y lo dice (`difiere` con
   motivo); no se finge un segundo camino.
4. **Adimensional por `decimal()`.** La misma puerta que todo lo demás:
   rechaza `float`, acepta texto/int/Fraction/Decimal.
5. **E12/E24 en la ola 1** (las de CCE); E48+ con su norma cuando el
   catálogo de diseño las pida (§14.3).

## 5. Límites honestos

1. **Op-amp ideal sin límites.** Sin rails, sin saturación, sin GBW:
   todo lo real es CI-9 y la ficha lo dice.
2. **Sin inversas de diseño (§14.3).** «Dame fc, calcula R y C con serie
   E» es la ola 2.
3. **Sin UI.** Dominio puro; la pestaña con buscador e historial sale
   con CI-8 completo/CI-14.
4. **Tau/RLC de primer orden verificados contra transitorio propio;**
   si el upstream F8-L cambia el TR, el gemelo lo nota antes que nadie.
