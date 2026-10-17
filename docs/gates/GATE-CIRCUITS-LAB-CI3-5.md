# Gate: CI-3 ola 5 — La vista simbólica del transformado (M6, §6.6.5 `TR-S-1`, §6.4)

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.4 (grafo de valores
simbólicos) y §6.6.5 (regla `TR-S-1` del dominio s), con §4.11/§4.12 (el motor
simbólico) · Código: `src/academic_core/domain/engineering/circuits/grafo_simbolico.py`
(nuevo) y `src/academic_core/domain/engineering/circuits/dibujo.py` (modo
`laplace_simbolico`) · UI: `src/academic_core/ui/schematic.py` (`etiqueta_valor`)
y `src/academic_core/ui/engineering.py` (`_ask_transform_params`).

La ola 4 dibujaba el transformado en un `s` **real** con sus valores numéricos y
**declaraba** la vista **simbólica** (la etiqueta del **símbolo**) porque pedía
el grafo de valores simbólicos de §6.4 (`GElement`), que no existía. Esta ola lo
construye y dibuja la etiqueta —sin inventar nunca un número—, certificada por
un segundo camino exacto.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Modo `laplace_simbolico` en `MODOS` + `LEYENDAS` + `_REGLA` (M6) | ✅ | `test_el_modo_esta_en_la_tabla_con_leyenda_y_familia_m6`; `test_leyenda_de_todos_los_modos` (CI-3 ola 1) recorre los 11 |
| La etiqueta es el **símbolo**, no un número | ✅ | `test_la_resistencia_se_dibuja_con_su_simbolo` (`R1`, `value is None`), `test_la_bobina_es_s_por_l` (`s*L1`), `test_el_condensador_es_uno_entre_s_por_c` (`1/(s*C1)`) |
| La DC como escalón simbólico (`V1/s`) | ✅ | `test_la_fuente_dc_es_un_escalon` (`V1/s`; con `escalon=False`, `V1`) |
| Las c.i. como fuentes **simbólicas** | ✅ | `test_la_condicion_inicial_del_condensador_es_una_fuente_simbolica` (`C1*v_C1(0⁻)`), `..._de_la_bobina...` (`-i_L1(0⁻)/s`) |
| **Es** el mismo transformado (topología y refs) que el numérico | ✅ | `test_el_grafo_es_la_misma_topologia_que_el_transformado_numerico` (refs/tipos/pines = `circuito_en_s`) |
| **Segundo camino exacto**: la etiqueta da el valor en un `s` real | ✅ | `test_cada_etiqueta_da_el_valor_exacto_en_un_s_real` (los cuatro `PUNTOS_S`), `test_la_comprobacion_se_declara_en_los_datos` |
| Grafo inmutable, determinista y serializable | ✅ | `test_el_grafo_es_determinista_y_serializable` (`to_dict` igual), `test_el_grafo_agrupa_por_origen` |
| Paso a paso con la regla fina `TR-S-1` y `destinos` | ✅ | `test_los_pasos_terminan_en_el_certificado`, `test_la_sustitucion_lleva_la_regla_fina_de_la_tabla` |
| No pide un `s` numérico (la vista es simbólica) | ✅ | `test_la_vista_simbolica_no_pide_un_s_numerico` |
| Tipos fuera de R/L/C/V/I se declaran | ✅ | `test_declara_los_tipos_que_no_cubre` (el diodo: «fuera: D») |
| Una fuente sin valor se declara (no se aproxima) | ✅ | `test_declara_una_fuente_sin_valor_en_vez_de_aproximar` |
| La etiqueta sobrevive al almacén | ✅ | `test_el_dibujo_simbolico_va_y_vuelve_por_el_almacen` |
| La UI pinta la etiqueta y no recalcula | ✅ | `test_la_etiqueta_del_lienzo_prefiere_lo_simbolico` (`etiqueta_valor`), `test_el_panel_calcula_los_pasos_del_modo_simbolico` |

**28 pruebas nuevas** en `tests/test_circuits_ci3_ola5.py` (dominio) y **3 + 1
caso** en `tests/test_circuits_ci3_ui.py`. Sin regresiones: `test_circuits_ci3.py`
(26), `test_circuits_ci3_ola4.py` (22), `test_circuits_ci3_ui.py` (32),
`test_circuits_ci3_ui_ola3.py` (20), `test_circuits_simbolico.py`,
`test_circuits_mna_simbolico.py`, `test_circuits_ci2_laplace_circuito.py` y el
resto de la suite de circuitos (810/810 en el árbol previo, 0 fallos).

## 2. Qué se dibuja y por qué es **honesto**

La etiqueta del símbolo es del **mismo** motor simbólico que ya calcula §4.11.
El modo no reimplementa la transformación: **deriva el grafo del mismo**
transformado numérico que resuelve el segundo camino de §4.8/§4.12.

1. `grafo_simbolico.construye_laplace(circuito, iniciales, escalon)` corre
   `laplace_circuito.circuito_en_s` **una vez** (a un `s` de referencia) para
   fijar **topología y refs**, y lee de las sustituciones emitidas la
   **procedencia** de cada ref nueva (`origen`).
2. Cada elemento del transformado recibe su **etiqueta** con el formato del
   §4.11 (`simbolico.texto` sobre `_impedancia`/`_impedancia` de la c.i.):
   `R1`, `s*L1`, `1/(s*C1)`, `V1/s`, `C1*v_C1(0⁻)`, `-i_L1(0⁻)/s`.
3. La etiqueta viaja en `Component.parameters["simbolico"]` y el elemento va
   **sin** `value`: es un **texto**, no un `Quantity` fingido.
4. **Segundo camino** (la invariante de §6.4): para cada `s = σ` real de
   `PUNTOS_S`, se evalúa cada etiqueta (`simbolico.evalua`) con los valores de
   sus símbolos y se exige el **valor exacto** del elemento del transformado
   numérico en ese `σ` (tolerancia `1e-12`). Si no cuadra —o el tipo no
   entra—, el grafo no se construye y el modo **se declara**.

El dibujante (`circuito_de_dibujo`) produce un `Circuit` con la **misma**
topología (refs/tipos/pines = `circuito_en_s`) y las etiquetas; la UI pinta el
símbolo y, debajo, `etiqueta_valor` → `parameters["simbolico"]`.

## 3. Qué es del grafo y qué no (§6.4)

El §6.4 describe un `TransformedGraph` **completo** (`nodes` con `merged_from`,
`removed`/fantasmas, `equivalences`, `steps`, contexto con punto Q). Lo que esta
ola implementa es su **subconjunto para el modo M6**: el **grafo de valores
simbólicos** (`circuit-symbolic/1`) —elementos con su etiqueta, procedencia y
regla—, que es lo que la vista simbólica pide. El grafo transformado **entero**
de los demás modos sigue pendiente y así se declara en `CIRCUITS_LAB.md` §6.4.

## 4. La UI

`etiqueta_valor(comp)` decide el texto bajo el símbolo —la etiqueta simbólica si
la hay, si no el valor, si no la polaridad—; el lienzo la usa dentro de
`paintEvent` y no recalcula nada. `_ask_transform_params("laplace_simbolico")`
pide **solo** las condiciones iniciales (ni un `s`). El modo aparece en el
selector al recorrer `D.MODOS` y `D.pasos(circuito, "laplace_simbolico", …)` es
la fuente de la secuencia.

## 5. Pruebas

`tests/test_circuits_ci3_ola5.py` (28): etiquetas de R/L/C/V (y `escalon`), las
c.i. como fuentes simbólicas, la **misma topología** que el trasformado
numérico, el **segundo camino** en los cuatro `s`, la serialización determinista
y el agrupado por origen, el paso a paso con su regla, la ausencia de `s`, las
declaraciones (tipo fuera, fuente sin valor, `float`) y el round-trip por el
almacén. En `tests/test_circuits_ci3_ui.py`: el caso `laplace_simbolico` en la
secuencia verificada, el formulario (solo c.i.), el panel que dibuja los pasos
simbólicos y `etiqueta_valor` (símbolo > valor > polaridad).

Verde: `test_circuits_ci3.py` (26), `test_circuits_ci3_ola4.py` (22),
`test_circuits_ci3_ui.py` (32), `test_circuits_ci3_ui_ola3.py` (20),
`test_circuits_simbolico.py`, `test_circuits_mna_simbolico.py`,
`test_circuits_mna_dependientes.py`, `test_circuits_mna_transformador.py`,
`test_circuits_ci2_laplace.py`, `test_circuits_ci2_laplace_circuito.py`,
`test_circuits_ci2_jw.py`, `test_circuits_barrido_jw.py`,
`test_circuits_etiquetas.py` y la suite de circuitos.
