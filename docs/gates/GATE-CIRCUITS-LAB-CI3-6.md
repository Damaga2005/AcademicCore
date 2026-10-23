# Gate: CI-3 ola 6 — El grafo transformado completo (§6.4), para todos los modos

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.4 (`TransformedGraph`),
§6.10 (`TransformStep`) y §6.8.1 (capas/estilos) · Código:
`src/academic_core/domain/engineering/circuits/grafo_transformado.py` (nuevo),
`src/academic_core/domain/engineering/circuits/dibujo.py` (`familia`, `grafo` y el
punto Q en `a_pequena_senal`) y `src/academic_core/domain/engineering/circuits/__init__.py`.

La ola 5 implementó **solo el subconjunto** del `TransformedGraph` que la vista
simbólica del modo M6 pedía —el grafo de **valores simbólicos**
(`grafo_simbolico.py`, `circuit-symbolic/1`)— y **declaró** pendiente el grafo
**completo** (`nodes`/`merged_from`, `removed`, `equivalences`, `steps`, contexto
con punto Q) de los demás modos. Esta ola lo cierra: un grafo **uniforme** para
los **11 modos**, **derivado de la secuencia certificada** (no recalcula física).

`TR-S-2` (§13, la variable simbólica **compleja**) sigue fuera.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Formato `circuit-transform/1`, serializable y determinista | ✅ | `test_la_version_del_formato_es_la_de_la_spec`, `test_es_serializable_a_json`, `test_es_determinista` |
| Los **11 modos** producen un grafo | ✅ | `test_los_once_modos_producen_un_grafo` (parametrizado sobre los 11) |
| **T6-10**: todo elemento tiene `origin` con su(s) ref(s) y su regla | ✅ | `test_t6_10_todo_elemento_tiene_origen` (parametrizado sobre los 11) |
| `nodos` = los del estado final; ids estables y sin repetición | ✅ | `test_los_nudos_son_los_del_estado_final`, `test_los_ids_de_nodo_son_estables_y_sin_repeticion` |
| Un `cortocircuito` **funde** los dos nudos (`merged_from`) | ✅ | `test_un_cortocircuito_funde_los_dos_nudos`, `test_la_fusion_es_transitiva_a_traves_de_los_pasos` |
| La tierra que absorbe un nudo es `ground_ac`; el puerto de Thévenin `port±` | ✅ | `test_la_tierra_que_absorbe_un_nudo_es_ground_ac`, `test_el_thevenin_marca_sus_dos_puertos` |
| La **procedencia** de cada elemento (nuevo / cambiado / intacto) | ✅ | `test_el_elemento_intacto_conserva_su_ref_y_su_paso_cero`, `test_el_elemento_nuevo_apunta_a_lo_que_sustituye`, `test_el_elemento_que_cambia_se_marca_y_lleva_su_regla` |
| `eliminados` (fantasmas) con su `how` y su `TR-xx` | ✅ | `test_el_condensador_abierto_es_un_fantasma_open`, `test_el_cortocircuito_es_un_fantasma_short`, `test_el_thevenin_absorbe_toda_la_red`, `test_el_bjt_se_sustituye_por_su_modelo_incremental` |
| `equivalencias` = las sustituciones, **sin duplicar** | ✅ | `test_las_equivalencias_son_las_sustituciones`, `test_no_hay_equivalencias_duplicadas`, `test_una_equivalencia_lleva_su_antes_y_su_despues` |
| `pasos` reproducen la secuencia certificada y encadenan estados | ✅ | `test_los_pasos_reproducen_la_secuencia_certificada`, `test_el_paso_lleva_su_resaltado_y_su_duracion` |
| Un modo **sin pasos intermedios** cuelga su sustitución del resultado | ✅ | `test_un_modo_sin_pasos_intermedios_cuelga_su_sustitucion` (Thévenin) |
| **Contexto** con punto Q, `s`, `ω`, puerto, `t_switch`, convenios y regiones | ✅ | `test_laplace_lleva_su_s_real`, `test_laplace_simbolico_declara_la_s_variable`, `test_fasores_lleva_su_convenio_de_fasor`, `test_thevenin_lleva_su_puerto`, `test_dos_puertos_lleva_sus_cuatro_nudos`, `test_conmutacion_lleva_su_tramo`, `test_pequena_senal_lleva_el_punto_q`, `test_diodo_tramos_lleva_la_region_de_cada_diodo` |
| El punto Q **no se inventa** cuando el modo no lo calcula | ✅ | `test_continua_no_tiene_punto_q_ni_se_lo_inventa` |
| El dominio del dibujo **delega** en el módulo | ✅ | `test_dibujo_grafo_delega_en_el_modulo`, `test_la_familia_viene_del_modo` |
| Un modo desconocido se rechaza | ✅ | `test_un_modo_desconocido_se_rechaza` |

**60 pruebas nuevas** en `tests/test_circuits_ci3_ola6.py` (dominio). Sin
regresiones: **902/902** en la batería de circuitos (0 fallos, 0 errores,
0 skips), frente a 842/842 del árbol previo.

## 2. Qué construye (y qué no)

El grafo **no** recalcula la física: se **deriva de la secuencia certificada**
(`dibujo.pasos`), la misma que el motor ya resuelve y verifica (`pasos` denuncia
si el recorrido no termina en el resultado certificado).

1. Se pide `pasos(circuito, modo, …)` (la secuencia) y `transformacion(…)` (las
   `Sustitucion`, su `datos` y su `aplicable`). El estado final es
   `pasos[-1].circuito`.
2. **Nodos**: cada nudo del estado final con id determinista (la tierra primero),
   su `merged_from` y su `role`. Las **fusiones** se detectan comparando los
   pines de cada elemento entre estados consecutivos **en los pasos que declaran
   un «cortocircuito»** (los únicos que funden nudos, `_funde`): el nudo que
   desaparece es el que se fue al que queda, y la fusión se resuelve transitiva.
   Así no se confunde con un simple **recableado** (Thévenin, puertos).
3. **Elementos**: cada componente final con `kind`, `params` (`value.format()` +
   parámetros), sus `pins` (a ids de nodo), su `style` y su **`origin`**
   (`source_refs`, `rule_id`, `step_id`, `reason_id`): *nuevo* si lo creó una
   `destino` de sustitución; *cambiado* si sobrevive con su ref pero la
   sustitución lo tocó; *intacto* si viene del original.
4. **Eliminados** (fantasmas): los refs del original que **no sobreviven como
   ellos mismos**. Un elemento sobrevive si el grafo final tiene un elemento con
   su ref cuya procedencia apunta a ese mismo ref; si el ref reaparece creado por
   otra cosa (Thévenin renombra su `V1`/`R1`), el original es fantasma. Cuando el
   modo tiene una única sustitución «colectiva» (`red` → Vth+Rth), el fantasma
   hereda su `TR-xx`.
5. **Equivalencias**: cada `Sustitucion` → `{rule_id, before=[ref], after=[destinos],
   note}`. **Pasos**: cada `Paso` → `TransformStep` (§6.10) con sus `highlights`,
   `assumptions` (L7) y duración. Un modo sin pasos intermedios (Thévenin, dos
   puertos) cuelga su única sustitución del paso de resultado y **deduplica por
   contenido** (no por identidad: `pasos` y `transformacion` corren el modo por
   separado).
6. **Contexto**: familia, banda, `s`, `ω`, puerto, `t_switch`, **punto Q**,
   regiones activas, hipótesis y convenios del modo.

## 3. El punto Q

El punto Q sólo lo calcula la pequeña señal. `a_pequena_senal` ya resuelve el
punto (`solve_small_signal_ac`) y ahora lo **expone** en `datos["punto_q"]`
(`_punto_q`: por dispositivo, `bjt`/`diodo`/`mosfet`/`jfet` con sus tensiones,
corrientes y parámetros `gm`/`rpi`/`rd`), de donde el contexto lo toma. Donde el
modo no calcula punto Q (p. ej. `continua`, DC lineal), el contexto va **vacío**:
no se inventa.

## 4. Qué **no** entra (y así se declara)

- El `role` `virtual_ground` y los puertos `port±` de **dos puertos** (el enum de
  §6.4 no distingue dos puertos; se declaran «normal» y sólo Thévenin marca
  `port±`).
- Las `equations` por paso (las fórmulas LaTeX que justifican un paso): el
  catálogo de la tutoría (§16) no existe todavía; van **vacías**, no rellenas.
- El **solver independiente** del grafo (T6-2, «MNA del `TransformedGraph`»): el
  grafo se **deriva** del transformado ya certificado por cada modo, que es su
  propio segundo camino; el solver propio del grafo es trabajo futuro.
- `TR-S-2` (§13) sigue fuera.

## 5. Pruebas

`tests/test_circuits_ci3_ola6.py` (60): formato/determinismo, los 11 modos y la
T6-10 parametrizados, nodos y fusiones (incluida la transitiva y `ground_ac`),
puertos de Thévenin, procedencia (intacto/nuevo/cambiado), fantasmas (abierto,
corto, Thévenin, BJT), equivalencias (sin duplicar), pasos (encadenado, resaltado,
Thévenin sin pasos intermedios), contexto por modo (punto Q, `s`, convenios,
puerto, `tramo`, regiones) y el no inventar punto Q.

Verde: **902/902** en `tests/test_circuits*.py` (0 fallos, 0 errores, 0 skips),
842 de base + 60 nuevas.
