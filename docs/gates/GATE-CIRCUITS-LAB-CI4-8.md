# Gate: CI-4 A4 ola 8 — El cable explícito (cables, uniones y conectividad)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §3.8.1 (el documento
geométrico lleva «cables y uniones explícitas»), §6.3 (reglas de integridad
a–c) y §7.2 (cableado) · Código: `domain/engineering/circuits/cableado.py`,
`domain/engineering/circuits/schematic.py` (`junctions`),
`application/schematic.py` (anclajes, enrutado, comprobación) y
`ui/schematic.py` (resaltado de toda la red).

Octava ola de CI-4: cierra el **límite 1** de `GATE-CIRCUITS-LAB-CI4-7.md`
(«el cable explícito (A4) sigue aparcado»). Hasta ahora el nudo *era* la
conexión y dos pines estaban unidos **si compartían red**; ahora el documento
geométrico lleva los **tramos** y las **uniones** explícitos, la conectividad
se **deduce de la geometría** y se comprueba que coincide con el netlist
(regla c, `SCHEMATIC_NET_MISMATCH`).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Cables explícitos (§3.8.1) | ✔ | `cables_de_redes`: tramos ortogonales por red, codo entero y determinista |
| Uniones explícitas (§6.3b) | ✔ | los puntos interiores de una cadena son uniones (`[[x, y], …]`); el documento las serializa solo cuando existen |
| El cruce sin punto no conecta (§6.3b) | ✔ | `grupos_de` une solo extremos y uniones; dos tramos que se cruzan sin unión quedan en grupos distintos |
| Conectividad deducida de la geometría (§6.3c) | ✔ | `comprueba_conectividad`: misma red no unida o redes distintas unidas → `SCHEMATIC_NET_MISMATCH` con las dos redes |
| El esquema `circuits/1` lleva el cableado | ✔ | `esquema_con_cables`: `from_circuit` más cables y uniones; ida y vuelta por JSON |
| El digest de dibujo distingue el cableado | ✔ | `digest_dibujo` incluye cables/uniones solo cuando existen (un esquema plano no cambia) |
| Forma validada | ✔ | `SchematicDoc.valida()` rechaza cables/uniones mal formados |
| Resaltado de toda la red (§7.2) | ✔ | al pasar el ratón por un pin se encienden todos los pines y el tramo de su red (`_net_hover`) |

**Pruebas**: 14 nuevas en `tests/test_circuits_cableado.py` (enrutado alineado,
en ele y con uniones; red de un solo pin; cruce sin/con unión; pines de la misma
red sin cable; grupos; serialización de uniones; forma; digests; cableado del
circuito real; ida y vuelta; el netlist cuadra) y 2 de UI en
`tests/test_circuits_ci4_ui.py` (`_net_hover` y el pintado del resaltado). Sin
regresiones en el lote del lienzo, el editor, los bloques, CI-4 (dominio y UI),
SPICE, arquitectura, persistencia, migración y diálogos.

## 2. Decisiones

1. **El circuito sigue siendo canónico (P8); el cable es su dibujo explícito.**
   No se introduce un modelo de hilos paralelo al `Circuit`: la red sigue siendo
   la verdad, y los cables/uniones se **derivan** de ella. Así la comprobación de
   §6.3c tiene sentido —compara lo derivado con lo declarado— y el netlist, el
   solver y la persistencia no cambian.
2. **Un cruce sin punto no conecta.** La conectividad se deduce de la geometría
   uniendo solo **extremos** de tramo y **uniones** explícitas. Dos cables que se
   cruzan en medio de un tramo no se tocan; una unión en el cruce sí los une (y
   entonces, si van a redes distintas, la comprobación lo denuncia). Es la regla
   §6.3b hecha código, no un detalle de dibujo.
3. **El codo es entero y determinista.** El enrutado ortogonal de §7.2 usa el
   codo `(bx, ay)` (horizontal primero) en vez del punto medio flotante del
   lienzo, para que el documento solo contenga enteros de rejilla y sea estable
   byte a byte. El lienzo conserva su enrutado para el trazo en vivo.
4. **Nada cambia donde no hay cableado.** `junctions` solo aparece en el JSON y
   en el digest de dibujo cuando existe; un esquema plano se serializa y se
   digiere **igual que antes** de A4. La tierra no dibuja cables (se dibuja con
   símbolos), así que queda fuera del cableado y de la comprobación.
5. **El resaltado de la red es una lectura, no un cambio.** Pasar el ratón por
   un pin enciende todos los pines y el tramo de su red; no toca el circuito ni
   el documento. Es la parte de §7.2 que faltaba y se prueba sobre `_net_hover`.

## 3. Límites que quedan (para las olas siguientes)

1. **La biblioteca no se comparte entre circuitos del mismo proyecto**: cada
   circuito tiene su propia copia de las hojas que usa, y sus versiones.
2. **Las versiones no se comparan entre sí** (solo una versión con la actual):
   `compara_circuitos` lo permitiría, pero la IU ofrece de momento el caso que
   pide §7.12 («¿qué he cambiado desde esta foto?»).
3. **Del cableado de §7.2 faltan buses (`A[3:0]`) y reconectar arrastrando un
   cable**; los cables y las uniones ya son datos y se comprueban.
