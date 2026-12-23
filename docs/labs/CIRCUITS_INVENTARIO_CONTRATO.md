# Contrato del §2 sobre las viñetas de Circuitos (pasada automática)

> **Generado** por `tests/circuits_inventario_contrato_logica.py --write` a partir de `CIRCUITS_INVENTARIO_FAMILIAS.md` (sus símbolos y pruebas). No se edita a mano: la puerta `tests/test_circuits_inventario_contrato.py` falla si no coincide.

## Qué es y qué no es

* Responde por **indicios sintácticos** los puntos del contrato común de `COVERAGE_CATALOG.md` §2 que se pueden medir mirando el código y las pruebas. Los demás quedan **NO_REVISADO**.
* «sí» = el patrón aparece en la función; «módulo» = solo en su módulo; «tubería» = método de CI-1 (`metodo_*`, `selector`) que verifica y rechaza la tubería `solver.resolver_dc` que lo llama; «no» = no se ha encontrado (puede existir con otro nombre o en quien llama a la función); «—» = la viñeta no tiene símbolos (`SIN_ENLACE`).
* Un «sí» **no** dice que el punto se cumpla bien: que una función nombre un sello no prueba que su segundo camino sea independiente, ni que una prueba con semilla sea una prueba de propiedades.
* No ejecuta ninguna prueba. Ninguna viñeta queda CERTIFICADA.

## Criterios

| Punto §2 | Título | Cómo se mide |
|---|---|---|
| 4 | casos normales | NO_REVISADO: exige leer las pruebas de cada operación |
| 5 | casos límite y degenerados | NO_REVISADO: exige leer las pruebas de cada operación |
| 6 | dominio/restricciones | NO_REVISADO: exige leer cada operación |
| 7 | hipótesis | NO_REVISADO: exige leer cada operación |
| 8 | métodos disponibles | NO_REVISADO |
| 9 | selección del método | NO_REVISADO |
| 10 | transformaciones | NO_REVISADO |
| 11 | resultado exacto | aritmética del código: `Fraction` (exacta) o `Decimal`, en la función o en su módulo |
| 12 | fallback y error | la función contiene `raise` o un patrón de rechazo (`Error(`, `UNSUPPORTED`, «rechaz», «no soportad»); si solo aparece en el módulo, «módulo» |
| 13 | trazabilidad de pasos | la función nombra `traza`/`Traza`/`StepLog`/`Trace`/`pasos`/`anade`/`steps`/`explain`; si solo el módulo, «módulo» |
| 14 | verificación independiente | la función nombra un sello, un segundo camino, `_por_mna`, `verifica`, contraste u oráculo; si solo el módulo, «módulo». No evalúa si el segundo camino es de verdad independiente |
| 15 | representación gráfica | NO_REVISADO |
| 16 | calculadora | algún símbolo es una calculadora `calc_*` |
| 17 | tipos de ejercicio | NO_REVISADO |
| 18 | errores típicos del estudiante | NO_REVISADO |
| 19 | tests unitarios | al menos un fichero de prueba nombra el símbolo (del inventario) |
| 20 | tests de propiedades/generativos | alguna de esas pruebas usa `random`, semilla, `itertools.product` o `hypothesis` |
| 21 | integración | el nombre del símbolo (o de su módulo, para `metodo_*`) aparece en `ui/` o `application/` |
| 22 | documentación | el nombre aparece en algún `docs/labs/CIRCUITS_*.md` (sin contar los inventarios ni la matriz) |
| 23 | CI | no: la CI de GitHub no se ha ejecutado para ninguna fase de Circuitos |
| 24 | estado | el del inventario de familias |

## Recuento (viñetas con símbolos: 128 de 128)

| Punto §2 | sí | módulo / tubería | no |
|---|---|---|---|
| 12 fallback y error | 121 | 6 / 1 | 0 |
| 13 trazabilidad de pasos | 100 | 9 / 0 | 19 |
| 14 verificación independiente | 78 | 17 / 6 | 27 |
| 11 resultado exacto | Fraction 98 · Decimal 27 | — | 3 |
| 16 calculadora | 63 | — | 65 |
| 19 tests unitarios | 128 | — | 0 |
| 20 tests de propiedades/generativos | 90 | — | 38 |
| 21 integración | 68 | — | 60 |
| 22 documentación | 124 | — | 4 |
| 23 CI | 0 | — | 128 |

Puntos NO_REVISADO en todas las viñetas: 4, 5, 6, 7, 8, 9, 10, 15, 17, 18 (10 de 21; 1280 casillas).


## C-01 Fundamentos y análisis sistemático

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| clasificación del circuito | Decimal | sí | sí | sí | no | sí | no | no | sí | no | ENLAZADO |
| KCL/KVL | Fraction | sí | módulo | módulo | no | sí | sí | sí | sí | no | ENLAZADO |
| nodos | Fraction | sí | sí | tubería | no | sí | sí | no | sí | no | ENLAZADO |
| supernodos | Fraction | sí | sí | tubería | no | sí | sí | no | sí | no | ENLAZADO |
| mallas | Fraction | módulo | sí | tubería | no | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| supermallas | Fraction | módulo | sí | tubería | no | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| MNA | Fraction | sí | sí | sí | no | sí | no | no | sí | no | ENLAZADO |
| fuentes dependientes | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| transformación de fuentes | Fraction | sí | sí | módulo | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| Millman | Fraction | sí | sí | sí | sí | sí | sí | no | sí | no | ENLAZADO |
| reciprocidad | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO |
| Tellegen | Decimal | módulo | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO |
| selección y justificación de método | no | sí | sí | tubería | no | sí | no | sí | sí | no | ENLAZADO |

## C-02 Equivalentes

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Thévenin | no | sí | sí | módulo | no | sí | no | no | sí | no | ENLAZADO |
| Norton | no | sí | sí | módulo | no | sí | no | no | sí | no | ENLAZADO |
| fuente de prueba | Fraction | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| máxima transferencia | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO |
| equivalentes con dependientes | Fraction | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| reducción | Fraction | sí | sí | sí | sí | sí | sí | no | sí | no | ENLAZADO |
| verificación independiente | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO |

## C-03 DC y potencia

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| resistivo | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| divisores | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO |
| potencia | Fraction | sí | módulo | módulo | no | sí | sí | sí | sí | no | ENLAZADO |
| energía | Fraction | sí | sí | no | no | sí | no | no | no | no | ENLAZADO |
| conservación | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO |
| superposición | Fraction | tubería | sí | tubería | no | sí | no | no | sí | no | ENLAZADO |
| tolerancias | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-04 AC y fasores

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| impedancias | Decimal | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| admitancias | Decimal | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| fasores | Decimal | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| potencia activa/reactiva/aparente | Fraction | sí | no | no | no | sí | no | no | sí | no | ENLAZADO |
| factor de potencia | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| resonancia | Fraction | sí | no | no | no | sí | no | no | sí | no | ENLAZADO |
| frecuencia | Fraction | sí | módulo | no | no | sí | sí | no | sí | no | ENLAZADO |
| convenciones RMS/pico | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |

## C-05 Transitorios

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| RC | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| RL | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| RLC | Fraction | sí | sí | módulo | sí | sí | sí | no | sí | no | ENLAZADO |
| primer/segundo orden | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| condiciones iniciales | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| conmutación | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO |
| eventos | Fraction | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| continuidad | Fraction | sí | sí | sí | no | sí | sí | no | sí | no | ENLAZADO |
| estabilidad | Fraction | sí | módulo | no | no | sí | no | no | sí | no | ENLAZADO |
| energía | Fraction | sí | sí | no | no | sí | no | no | no | no | ENLAZADO |

## C-06 Laplace y funciones de transferencia

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H(s) | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| polos/ceros | Fraction | sí | sí | módulo | no | sí | sí | no | sí | no | ENLAZADO |
| fracciones parciales | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| respuesta impulsional | Fraction | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| escalón | Fraction | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| convolución | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO |
| cascadas | Fraction | sí | módulo | módulo | no | sí | sí | sí | sí | no | ENLAZADO |
| carga | Fraction | sí | sí | módulo | no | sí | sí | no | sí | no | ENLAZADO |
| condiciones iniciales | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-07 Dos puertos

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| z/y/h/g/ABCD | Decimal | módulo | no | no | no | sí | no | no | sí | no | ENLAZADO |
| conversiones | Decimal | módulo | no | no | no | sí | no | no | sí | no | ENLAZADO |
| cascada | Decimal | sí | no | no | no | sí | sí | no | sí | no | ENLAZADO |
| terminación | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| ganancia | Decimal | sí | sí | módulo | no | sí | sí | sí | sí | no | ENLAZADO |
| impedancias de entrada/salida | Decimal | sí | sí | módulo | no | sí | sí | sí | sí | no | ENLAZADO |
| reciprocidad/simetría | Decimal | sí | no | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-08 Bode, filtros y resonancia

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| forma factorizada | Fraction | sí | módulo | no | no | sí | sí | no | sí | no | ENLAZADO |
| magnitud | Fraction | sí | módulo | no | no | sí | sí | no | sí | no | ENLAZADO |
| fase | Fraction | sí | módulo | no | no | sí | sí | no | sí | no | ENLAZADO |
| aproximación | Fraction | sí | módulo | no | no | sí | sí | no | sí | no | ENLAZADO |
| errores de aproximación | Fraction | módulo | sí | no | no | sí | sí | sí | sí | no | ENLAZADO |
| pasa-bajo/alto/banda/rechaza-banda | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| Q | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| resonancia | Fraction | sí | no | no | no | sí | no | no | sí | no | ENLAZADO |
| filtros pasivos/activos | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-09 Semiconductores

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| unión PN | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |
| diodo | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| Zener | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| rectificación | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| BJT | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| MOSFET | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| JFET | Fraction | sí | sí | sí | sí | sí | sí | no | sí | no | ENLAZADO |
| regiones | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| polarización | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| punto Q | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO |
| pequeña señal | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| modelos | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| límites | Fraction | sí | sí | módulo | sí | sí | no | no | no | no | ENLAZADO |
| térmica | Fraction | sí | sí | sí | sí | sí | sí | no | sí | no | ENLAZADO |

## C-10 Analógico

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| amplificadores | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| etapas | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| op-amp | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| ideal/no ideal | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| realimentación | Decimal | sí | sí | no | no | sí | sí | sí | sí | no | ENLAZADO |
| estabilidad | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO |
| osciladores | Fraction | sí | sí | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| filtros | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| ruido | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| referencias | Decimal | sí | sí | sí | sí | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| PLL | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| ADC/DAC | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-11 RF

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| líneas | Decimal | sí | sí | módulo | sí | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| impedancia característica | Decimal | sí | no | no | no | sí | sí | no | sí | no | ENLAZADO |
| reflexión | Decimal | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| VSWR | Decimal | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| Smith | Decimal | sí | sí | no | no | sí | sí | sí | sí | no | ENLAZADO |
| adaptación | Decimal | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| S | Decimal | sí | no | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| ABCD | Decimal | sí | no | no | no | sí | sí | no | sí | no | ENLAZADO |
| ruido | Decimal | sí | sí | módulo | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| Friis | Decimal | sí | sí | módulo | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| guías | Decimal | sí | sí | módulo | sí | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| pérdidas | Decimal | sí | no | no | no | sí | sí | no | sí | no | ENLAZADO_CON_LIMITE |
| potencia | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |

## C-12 Energía y tecnología

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fuentes | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| convertidores | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |
| rectificadores | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| regulación | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| eficiencia | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |
| térmica | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| disipación | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| cables | Fraction | sí | no | no | no | sí | no | no | sí | no | PARCIAL |
| transformadores | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |
| magnetismo | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |

## C-13 Control y medida

| Viñeta | 11 | 12 | 13 | 14 | 16 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| GUM | Decimal | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| incertidumbre | Fraction | sí | no | sí | no | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| propagación | Decimal | sí | no | no | no | sí | sí | sí | sí | no | ENLAZADO |
| calibración | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| ajuste | Fraction | sí | sí | sí | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| sensores | Fraction | sí | sí | sí | sí | sí | no | sí | sí | no | ENLAZADO_CON_LIMITE |
| instrumentación | Fraction | sí | sí | sí | sí | sí | sí | sí | sí | no | ENLAZADO_CON_LIMITE |
| valores aberrantes | Fraction | sí | sí | módulo | sí | sí | no | no | sí | no | ENLAZADO_CON_LIMITE |
| trazabilidad metrológica | Fraction | sí | sí | sí | sí | sí | no | no | no | no | ENLAZADO |

## Lo que esta pasada no establece

* Los puntos 4–10, 15, 17 y 18 de ninguna viñeta: exigen leer cada operación.
* Que un «sí» sea correcto: son coincidencias de patrón, no revisiones.
* Que las pruebas pasen: no se ejecuta ninguna.
