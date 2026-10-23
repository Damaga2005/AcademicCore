# Gate: CI-2 ola 11 — La vista en `s` en la UI: `V(s)`/`x(t)` y `H(s)`

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.8 (Laplace paso a paso),
§4.11 (cálculo simbólico y formato de expresiones) y §4.12 (segundo camino
independiente) · Código: `ui/engineering.py` (los dos botones y la vista),
`ui/dialogs.py` (el copy de los formularios) y `application/engineering.py`
(`LaplaceView` lleva ya la traza en `pasos`) · Pruebas:
`tests/test_ux_engineering.py` (5 nuevas) y `tests/test_circuits_simbolico.py`
(1 nueva).

Las olas 9 y 10 dejaron el dominio y el servicio hechos, y **los dos pendientes
apuntados en sus gates**: «la vista de `H(s)` en la UI» y «la vista de
`V(s)`/`x(t)` en la UI». Esta ola los cierra: los dos resultados salen del
servicio y llegan a «Resultados» sin que la UI recalcule un solo número.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Botón «Laplace…» para `V(s)`/`x(t)` | ✔ | pide el nudo y las condiciones iniciales; llama a `respuesta_laplace` |
| Botón «H(s)…» para la función de transferencia | ✔ | pide entrada, salida y común; llama a `funcion_transferencia` |
| La vista enseña `V(s)`, polos, `x(t)` y los teoremas | ✔ | las filas son las cadenas del servicio (`vs_texto`, `polos`, `xt_texto`, `inicial`, `final`), comparadas en el test |
| La vista enseña **los pasos** (§4.8) y el **sello** | ✔ | `LaplaceView.pasos` trae la traza; se muestra la fila «Pasos» y el «Sello» del segundo camino |
| Las condiciones iniciales se eligen o se escriben | ✔ | «reposo», «del régimen permanente anterior» o a mano (`C1=5; L1=3`), en `Fraction` exacta |
| Lo no cubierto se muestra, no un cero falso | ✔ | si el servicio declara, se ven el estado (`UNSUPPORTED`…) y el motivo; `H(s)` igual |
| La vista no recalcula nada | ✔ | el test compara fila a fila con `core.engineering.respuesta_laplace` / `funcion_transferencia` |
| Se limpia al cambiar de circuito | ✔ | `_refresh_detail` esconde la vista en s (no queda el resultado viejo) |
| El formulario tiene su copy (título, contexto, acción) | ✔ | `FORM_COPY` gana «Laplace» y «H(s)»; el test de copy del `prompt_form` pasa |
| Sin Qt en el dominio; la UI solo habla con el servicio | ✔ | no se importa nada del dominio en los manejadores nuevos; solo `self.eng.*` |
| Un hecho, un paso (arreglo) | ✔ | la excitación no se repite en la reducción de `H(s)` (`_junta`) |

**Pruebas**: 5 en `tests/test_ux_engineering.py` (la vista de Laplace contra el
servicio, las condiciones del formulario como fracciones, la vista de `H(s)`, la
limpieza al cambiar de circuito y el error por el conversor único) y 1 en
`tests/test_circuits_simbolico.py` (el paso de la excitación sale una vez). Sin
regresiones en el lote del área (circuitos, dominio simbólico, UI del editor,
diálogos y aplicación verdes).

## 2. Decisiones

1. **El sitio es «Resultados», como el equivalente de la ola 9.** El panel ya
   tiene un `KeyValueList` (`self.equiv`) donde cae el Thévenin/Norton; la vista
   en `s` es un segundo `KeyValueList` que se **reemplaza** en cada análisis. Un
   resultado va donde están los demás resultados: nada de diálogos modales para
   enseñar, ni de pestaña nueva.
2. **Las condiciones iniciales, en tres modos.** «Reposo» (todo a cero),
   «del régimen permanente anterior» (lo **mide** el servicio con un solo
   almacenador; la UI no adivina) y «a mano» (`C1=5; L1=3`). El valor se lee como
   `Fraction` exacta (`0,5` y `1/2` entran); lo que no sea número se declara por
   el conversor de errores, no se aproxima.
3. **Los pasos viajan al servicio, no se rehacen.** §4.8 pide el desarrollo
   (transformar, resolver, descomponer, antitransformar, teoremas). El dominio ya
   lo dejaba en su `traza`; se **expone** en `LaplaceView.pasos` para que la UI lo
   muestre. La alternativa —reconstruir el texto en la UI— sería un segundo motor
   de mentira.
4. **La UI es un espejo: los números son del servicio.** `_filas_laplace` y
   `_filas_hs` solo colocan cadenas y etiquetas; el test lo fija comparando las
   filas con la llamada directa al servicio. Si el servicio cambia de texto, la
   UI cambia con él; no hay copia que se quede atrás.
5. **Un hecho, un paso.** `funcion_transferencia` reduce dos veces (`Z1` y `Z2`)
   y la fuente que excita el divisor se aparta en las dos, así que el paso
   salía duplicado. Se une con `_junta` (mismo `regla`+`detalle`, una vez) —
   commit aparte `fix(circuits)` — porque el defecto era del dominio, no de la
   vista, y merecía su propio test.

## 3. Límites que quedan

- **El dibujo del circuito transformado.** §4.8 pide *dibujar* el circuito en
  `s` (modo `s` de `dibujo.py`, §6); aquí se ven los **números**, no el dibujo.
  Es su propia ola.
- **El contraste a `s = jω`.** El segundo camino de esta ola y de las 9-10 va en
  `s` **real**; el cotejo con `ac.frequency_response` (magnitud y fase) sigue
  pendiente.
- **El MNA simbólico completo** (`Av0`): esta familia resuelve con valores
  numéricos y `s` simbólica.
- **La vista no edita.** Es de solo lectura: no hay tabla de términos
  individuales ni «arrastrar» un residuo; se muestran la suma y la traza.
