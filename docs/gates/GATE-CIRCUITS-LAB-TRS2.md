# Gate: TR-S-2 — Vista de bloques / grafo de flujo de señal (§6.6.5, §13.5)

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.6.5 (**TR-S-2**: vista de
bloques / diagrama de bloques / grafo de flujo de señal), §13.5 (dibujo dinámico
del bloque de control y medida), §4.12 (Laplace) · Código:
`src/academic_core/domain/engineering/circuits/diagrama_bloques.py` (nuevo),
`src/academic_core/domain/engineering/circuits/simbolico.py` (`Suma`),
`src/academic_core/ui/bloques.py` (nuevo) y `src/academic_core/ui/schematic.py`
(`TransformPage`).

`TR-S-2` era lo único que quedaba **fuera** al cerrar CI-3. Esta fase lo cierra en
cinco olas:

- **Ola 1**: estructura de datos + derivación del grafo de flujo de señal.
- **Ola 2**: la función de transferencia (`funcion_transferencia`) y el álgebra
  simbólica (`Suma`).
- **Ola 3**: reducción del diagrama paso a paso (serie/paralelo/realimentación/
  auto-lazo).
- **Ola 4**: la regla de Mason **literal** (caminos, lazos, no tocantes) + bloques
  clásicos (sumador/toma).
- **Ola 5**: render en el lienzo (pestaña «Vista de bloques» del transformado).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El grafo de flujo de señal se deriva del transformado simbólico y se serializa | ✅ | `test_el_diagrama_se_deriva_y_se_serializa`, `test_los_nodos_son_las_redes_del_circuito` |
| Lo no soportado (fuera de R/L/C/V/I) se declara | ✅ | `test_un_circuito_no_soportado_se_declara` |
| La TF por Cramer coincide con el transformado numérico en `s` real | ✅ | `test_trs2_ola2.py` |
| La regla de Mason **literal** reproduce la TF de Cramer | ✅ | `test_...` (Mason==Cramer en RC/RL/escalera, `verifica_mason`) |
| Los topes de caminos/lazos se declaran (`LIMIT_EXCEEDED`), sin truncar | ✅ | `test_trs2_ola4.py` (`LIMIT_EXCEEDED` con tope forzado) |
| La reducción paso a paso (serie/paralelo/realim./auto-lazo) da la ganancia correcta | ✅ | `test_trs2_ola3.py` (6) |
| Cada reducción **conserva** la transferencia (o se descarta) | ✅ | `test_trs2_ola3.py`, `_preserva_transferencia` |
| El grafo se reescribe con bloques clásicos (sumador/toma/fuente) | ✅ | `test_trs2_ola4.py` (`bloques_clasicos`) |
| La disposición por niveles cubre todos los nudos y separa entrada/salida | ✅ | `test_trs2_ola5_ui.py` (`dispone_nodos`) |
| El grafo se pinta (nudos + ramas con su ganancia) sin Qt roto | ✅ | `test_trs2_ola5_ui.py` (`pinta_diagrama_bloques`, `BloquesView`) |
| `TransformPage` ofrece «Vista de bloques» y se deshabilita si no hay derivación | ✅ | `test_trs2_ola5_ui.py` (conmutador; transformada no soportada) |

**44 pruebas nuevas** en `tests/test_circuits_trs2_ola{1,2,3,4,5_ui}.py`
(4 + 5 + 6 + 15 + 14). Sin regresiones: **988/988** en la batería de circuitos
(`tests/test_circuits*.py`), 0 fallos, 0 errores, 0 skips, frente a 944/944 del
árbol previo.

## 2. Qué construye (y qué no)

1. **Derivación (ola 1).** `construye_bloques(circuito, …, entrada, salida)`
   construye el grafo simbólico (TR-S-1/`grafo_simbolico`) y lo reescribe como
   **grafo de flujo de señal** (Coates): nudos = tensiones de nodo, ramas =
   admitancias con su ganancia simbólica. `DiagramaBloques` (versión
   `block-view/1`) es inmutable, determinista y serializable (`to_dict`/`from_dict`).
2. **Función de transferencia (ola 2).** `funcion_transferencia` arma la matriz
   nodal de admitancias (las ramas de ganancia negativa son las admitancias),
   elimina el nodo de referencia y resuelve por **Cramer** —equivalente a Mason—
   devolviendo un `simbolico.Expr`. Se añade `Suma` al álgebra simbólica.
3. **Reducción (ola 3).** `simplifica_bloques` reduce el diagrama **paso a paso**
   (serie = producto, paralelo = suma, realimentación = `G/(1−G·H)`, auto-lazo =
   `1/(1−L)`) y devuelve `PasoSimplificacion` con antes/después, refs fusionadas,
   ganancia equivalente y resaltados. Cada reducción se acepta **solo si conserva**
   la transferencia (se muestrea); las que no, se descartan.
4. **Mason literal (ola 4).** `mason_terminos` enumera **caminos directos**,
   **lazos** y productos de **lazos que no se tocan** y arma `delta`/`numerador`;
   `funcion_transferencia_mason` y `verifica_mason` lo contrastan con Cramer por
   evaluación exacta en puntos reales de `s`. `bloques_clasicos` reescribe el grafo
   con `BloqueGanancia`/`Sumador`/`Toma`/`Fuente` (`DiagramaClasico`).
5. **Render (ola 5).** `ui/bloques.py` (`niveles_de`, `dispone_nodos`,
   `pinta_diagrama_bloques`, `BloquesView`) pinta el grafo; `TransformPage` lo
   ofrece con el conmutador **«Vista de bloques»** en un `QStackedWidget` y lo
   habilita solo cuando la derivación es posible.

## 3. Qué **no** entra (y así se declara)

- **Elementos fuera de R/L/C/V/I**: fuentes dependientes, op-amp, transformador,
  diodos, transistores → **UNSUPPORTED** (igual que TR-S-1).
- **Grafo sin nodo de referencia** (`0`/`GND`): la transferencia se declara (0) y
  la UI deshabilita la vista; no se inventa.
- **Topes de caminos/lazos**: al exceder `LIMITE_CAMINOS`/`LIMITE_LAZOS` se
  declara `LIMIT_EXCEEDED` (y `funcion_transferencia_mason` falla); nunca se
  trunca en silencio.
- **Lo interactivo de §13**: arrastrar `K`/polos, lugar de raíces, Nyquist y la
  sincronización del esquema con el lazo de control completo quedan para la fase
  de control.
- La simplificación opera sobre el **grafo de flujo de señal** (Coates), no sobre
  un diagrama de bloques clásico; lo que no se reduzca a un único bloque se deja
  sin reducir (no se aproxima). Aritmética exacta con `Fraction`, sin `float`.

## 4. Pruebas

`tests/test_circuits_trs2_ola1.py` (4), `…_ola2.py` (5), `…_ola3.py` (6),
`…_ola4.py` (15) y `…_ola5_ui.py` (14): derivación/serialización, TF por Cramer y
por Mason contrastadas, topes declarados, reducción paso a paso y render/conmutador
en offscreen.

Verde: **988/988** en `tests/test_circuits*.py` (0 fallos, 0 errores, 0 skips),
944 de base + 44 de TR-S-2.
