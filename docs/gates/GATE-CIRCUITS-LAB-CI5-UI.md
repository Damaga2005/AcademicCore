# Gate: CI-5 UI — SPICE en el editor (importar y exportar)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.9 (salida e informes),
§7.2 (fila «Salida») y Anexo B.6 (subconjunto SPICE) · Código:
`application/engineering.py` (`spice_netlist`, `importar_spice`),
`ui/outputs.py` (cuarta vista), `ui/spice.py` (nuevo) y `ui/engineering.py`
(el botón y su pegamento).

El **núcleo de dominio** de CI-5 ya estaba hecho desde CI-0 (leer y escribir
SPICE de subconjunto, `.include` siempre rechazado, verificado contra el
`.out` real de CCE; ver `GATE-CIRCUITS-LAB-CI0-CI5.md`). Faltaba la
**interfaz**: aquí se lleva al editor en las dos direcciones.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El circuito sale como netlist SPICE | ✔ | «Salidas…» muestra el 4.º panel con `spice.genera_spice` (`spice_netlist`) |
| Se puede exportar a `.cir` | ✔ | «Exportar…» de esa vista, con su filtro `SPICE (*.cir *.sp)` |
| Un netlist pegado entra como circuito nuevo | ✔ | `importar_spice` → `parse_spice` y `save_circuit`; el circuito aparece en el proyecto |
| El título (o el nombre pedido) manda | ✔ | el `Circuit` toma la primera línea del netlist; si no hay, el nombre del cuadro |
| Dos importaciones no se pisan | ✔ | el segundo «divisor» entra como «divisor (2)» |
| Lo que no se trae se explica | ✔ | el informe cuenta líneas ignoradas / modelos / análisis; `.INCLUDE` sale con motivo |
| Ida y vuelta por el servicio | ✔ | exportar → importar el exportado → mismas piezas |
| No se rompe el editor | ✔ | sin px de regresión en el lote del área; un circuito vacío exporta cabecera y `.end` |

**Pruebas**: 11 en `tests/test_circuits_spice_ui.py` (exportar, circuito vacío,
importar creando circuito, desambiguación, `.include` anotado, ida y vuelta,
el diálogo —`datos()` y pegar—, el panel que importa y deja elegido el circuito,
el botón que pide proyecto, y el SPICE que llega a Salidas) más
`test_circuit_outputs_ui.py` actualizado a las cuatro vistas y
`tests/test_circuits_spice.py` (11) intacto. Sin regresiones en el lote del
área (dominio y UI del editor, bloques, biblioteca, buses, etiquetas,
versiones, persistencia, migraciones y el borde de arquitectura F15-018).

## 2. Decisiones

1. **Exportar es una vista de Salidas, no un botón aparte.** §7.9 ya enumera el
   netlist SPICE entre las salidas del editor (§7.2, fila «Salida»), así que la
   cuarta pestaña del diálogo «Salidas…» es su sitio natural y reutiliza
   «Copiar»/«Exportar…» sin código nuevo. La BOM, el netlist con jerarquía y el
   informe no cambian.
2. **Importar pega, no abre fichero.** El cuadro (`SpiceImportDialog`) recibe
   el texto pegado y un nombre; el **servicio** lo trae. Nada de `QFileDialog`
   (los diálogos de fichero cuelgan las pruebas fuera de pantalla y ya hay un
   «Pegar del portapapeles» para no teclear). El diálogo es solo una vista: no
   habla con el servicio ni con el dominio y se prueba solo.
3. **El importado es un circuito nuevo, con nombre desambiguado.** Traer un
   netlist no puede pisar trabajo hecho: si el nombre ya existe se numera
   (`(2)`, `(3)`…). El nombre sale del **título** del netlist (primera línea no
   comentario) o, si no lo hay, del cuadro.
4. **El informe viaja.** La importación devuelve el `InformeSpice` y el panel
   dice en una línea cuántas líneas ignoradas, modelos y análisis hubo; así el
   alumno ve lo que no se pudo traer en vez de creer que entró todo.
5. **Sin tocar el dominio ni el formato.** `parse_spice`/`genera_spice` ya
   estaban probados contra el oráculo real; esta ola solo los expone. Un
   circuito con bloques sigue exportando la línea-comentario honesta
   (`* X1 (X) sin SPICE nativo`): no se inventa un `.subckt` que no se ha hecho.

## 3. Límites que quedan

- **Contraste en vivo con ngspice**: el backend existe (`infrastructure/ngspice.py`
  y el veredicto independiente que ya muestra el área de resultados), pero
  lanzarlo **desde el netlist importado** en el editor no está en esta ola.
- **Ejecutar análisis**: importar deja el circuito en el editor; simularlo es
  CI-6 (OP/DC/AC/transitorio ya hay núcleo de dominio, sin UI aquí).
- **Subcircuitos propios en el `.cir`**: los `.SUBCKT` de un netlist de fuera se
  **expanden** al importar; reexportar no rehace el `.subckt` (el subconjunto
  declarado de B.6 lo dice).

## Erratas (auditoría 2026-10-17)

- El contraste con ngspice («Punto de trabajo», gate CI5-NGSPICE) funciona con cualquier circuito del proyecto, también con los importados: el límite §3 (a) quedó superado.
