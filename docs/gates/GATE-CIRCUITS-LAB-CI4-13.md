# Gate: CI-4 ola 13 — Las etiquetas de red

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.2 (capacidades del
editor) y §6.3 (integridad del esquema, regla (d)) · Código:
`application/schematic.py` (`rename_net`), `ui/schematic.py` (`_net_at`, pintado
de nombres y doble clic sobre un cable) y `ui/engineering.py` (el aviso).

Decimotercera ola de CI-4: cierra el último punto declarado de la fila
«Cableado» de §7.2 —las **etiquetas de red**— y, de paso, un hueco que dejó la
ola 11: si la etiqueta *es* el nombre de la red (P8), `rename_net` tenía que
admitir la sintaxis de bus, que no admitía.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| La etiqueta es el nombre (sin estado nuevo) | ✔ | poner una etiqueta es `rename_net`; el nombre ya vive en el netlist |
| El mismo nombre une las redes (§6.3d) | ✔ | `rename_net` a un nombre existente funde las dos redes (ya lo hacía) |
| Nombrar admite líneas de bus | ✔ | `rename_net` acepta `A[3]`; nombrar `D[1]` y `D[0]` crea el bus `D[1:0]` |
| Sigue rechazando lo que no vale | ✔ | `A[3:0]`, `A[03]`, `A[]`, `a b`, `a-b`, vacío → `ValueError` |
| El lienzo pinta las redes con nombre | ✔ | dibuja el nombre sobre el cable; las automáticas (`n1`…) no |
| El doble clic sobre un cable pide la etiqueta | ✔ | `_net_at` encuentra la red bajo el cursor y `rename_net_requested` la emite |
| No se rompen los gestos de doble clic previos | ✔ | pin → nombra su red; cuerpo → edita el componente; cable → nombra la red |

**Pruebas**: 15 en `tests/test_circuits_etiquetas.py` —nombrar normal y línea de
bus, crear un bus nombrando (y el DRC sin hueco), nombres rechazados, `_net_at`
sobre el cable y lejos de él, doble clic sobre el cable que etiqueta, sobre el
pin que sigue etiquetando y sobre el cuerpo que sigue editando, y el pintado de
las redes con nombre frente a las automáticas (misma geometría)—. Sin
regresiones en el lote del área (dominio y UI del editor, bloques, biblioteca,
buses, reconectar, cableado, versiones, persistencia, migraciones y el borde de
arquitectura F15-018).

## 2. Decisiones

1. **La etiqueta es el nombre de la red (P8).** En este modelo la conexión *es*
   el nombre, así que una etiqueta de red no necesita objeto, posición ni tabla
   propia: **nombrar** la red es poner la etiqueta y el nombre ya se persiste en
   el netlist. Dos etiquetas con el mismo nombre **unen** las redes, que es
   literalmente §6.3(d). Esto evita inventar un hueco de almacenamiento (el
   `Circuit` no tiene metadatos propios) y mantiene la coherencia con las olas
   11 y 12.
2. **Se dibuja el nombre, no todos los nombres.** Solo las redes **con nombre**
   (ni las automáticas `n1`, `n2`…, cuyo nombre no aporta, ni las líneas de bus,
   que ya llevan la etiqueta de grupo de la ola 11 con su resaltado). Va en la
   capa «redes».
3. **Nombrar desde el cable reusa el gesto del pin.** El doble clic sobre un pin
   ya nombraba su red; se añade el doble clic sobre un **cable** (`_net_at`
   resuelve la red bajo el cursor con la misma geometría que se pinta). Reusa
   `rename_net_requested` y el mismo paso de deshacer del panel; sin señales ni
   diálogos nuevos.
4. **`rename_net` admite la sintaxis de bus.** Es la pieza que faltaba para que
   un bus (ola 11) se pueda **crear desde la UI**: hasta ahora los nombres con
   corchetes se rechazaban, así que solo entraban importados. Se valida con
   `es_nombre_de_bus` y se sigue rechazando el resto.
5. **Sin tocar el formato ni el solver.** Etiquetas y buses siguen siendo
   nombres de red: `circuits/1`, el netlist, el aplanado y el SPICE no cambian.

## 3. Límites que quedan

Con las olas 11-13 el editor cierra **toda** la fila «Cableado» de §7.2 (buses,
etiquetas de red, resaltado de la red, reconectar arrastrando). No queda ningún
punto declarado del editor por cerrar; lo siguiente en el orden de §21.2 es la
continuación de CI-3 (L10 ruido, L12 anotaciones) o de CI-5 (import/export SPICE
formal), según se priorice.
