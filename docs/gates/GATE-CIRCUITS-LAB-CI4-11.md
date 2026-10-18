# Gate: CI-4 ola 11 — Los buses (`A[3:0]`)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.2 (capacidades del
editor) y §6.3 (integridad del esquema) · Código:
`domain/engineering/circuits/buses.py`, `domain/engineering/circuits/editor.py`,
`application/schematic.py` y `ui/schematic.py`.

Undécima ola de CI-4: cierra el primero de los dos límites declarados en
`GATE-CIRCUITS-LAB-CI4-10.md` §3 —«los **buses** (`A[3:0]`) para mixto
analógico-digital». El bus deja de ser algo que habría que declarar y guardar
aparte: se **deduce** de los nombres de red, se **comprueba** (un hueco se
denuncia) y se **pinta** (línea más gruesa, etiqueta y resaltado del grupo).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Reconoce las líneas de un bus | ✔ | `es_nombre_de_bus` / `descompone` aceptan `A[3]`, rechazan `A`, `A[3:0]`, `A[x]`, `A[03]` |
| Deduce el bus de las redes | ✔ | `buses_de` agrupa por base y fija el rango por los índices presentes (`A[3:0]`) |
| Da la etiqueta y los huecos | ✔ | `Bus.etiqueta` (`A[3:0]`), `Bus.faltan` (`(2, 1)`), `Bus.completa` |
| El hueco se denuncia | ✔ | `revisa_buses`/`comprueba_buses`; el DRC añade `SCHEMATIC_BUS_GAP` como **aviso** |
| El bus no cambia el netlist | ✔ | las líneas siguen siendo redes; el aplanado y el SPICE no se tocan (nada que aplanar) |
| La aplicación lo ve sin estado nuevo | ✔ | `buses_de(circuito)`, `base_de_bus(red)` |
| El lienzo lo enseña | ✔ | línea más gruesa + etiqueta `A[3:0]` + resaltado del bus entero al pasar el ratón (§7.2) |

**Pruebas**: 15 en `tests/test_circuits_buses.py` —reconocimiento de nombres
buenos y malos, agrupación y rango, `completa`/`faltan`, contención, hallazgos
(`revisa_buses`/`comprueba_buses`), DRC del editor limpio y con hueco, deducción
desde la aplicación y el pintado con resaltado del bus en la UI (grab de la
vista)—. Sin regresiones en el lote del área (dominio y UI del editor, bloques,
biblioteca, cableado, salidas, versiones, persistencia, migraciones y el borde
de arquitectura F15-018).

## 2. Decisiones

1. **El bus no es un objeto: es un grupo de redes (P8).** En este laboratorio la
   conexión *es* el nombre de red, así que declarar y guardar un `Bus` aparte
   duplicaría el dato y podría contradecir al netlist. Se **deduce** de los
   nombres (`A[3]`, `A[2]`, …): el rango lo fijan los índices presentes y todo
   —etiqueta, ancho, huecos— sale de ahí. Resultado: el formato `circuits/1`, el
   solver, la persistencia y la exportación SPICE **no cambian**; no hay nada
   que aplanar porque no hay una capa que aplanar.
2. **Un hueco es un aviso, no un error.** Un bus que anuncia `A[3:0]` y conecta
   solo `A[3]`, `A[0]` es legal (el circuito resuelve igual) pero casi siempre es
   un despiste; por eso `SCHEMATIC_BUS_GAP` es **aviso** y dice qué líneas
   faltan, sin impedir resolver.
3. **El reconocimiento es estricto con la forma del nombre.** El índice es un
   entero sin signo **sin ceros a la izquierda** (`A[03]` no es un miembro, para
   que el nombre sea canónico) y la base un identificador (`A`, `bus_lento`).
   `A[3:0]` (la forma de *rango*) **no** es un miembro: es la etiqueta del grupo.
4. **El dominio no sabe de Qt ni de la UI.** `buses.py` son funciones puras; el
   editor (`editor.py`) las usa para el DRC y la aplicación (`buses_de`,
   `base_de_bus`) las expone; el lienzo solo pregunta por la base de una red para
   resaltar el grupo. Ningún módulo nuevo rompe el borde UI↔dominio (F15-018).
5. **La etiqueta de red libre queda declarada como pendiente.** El otro punto de
   la misma fila de §7.2 —una etiqueta de red suelta sobre el lienzo— esperaría
   un hueco donde guardarse; el `Circuit` no tiene metadatos propios, así que hoy
   la red ya lleva su nombre en el netlist. Los buses **no** necesitan ese hueco:
   su etiqueta se deriva. Se deja escrito en §7.2 y §6.3 para no venderlo como
   hecho.

## 3. Límites que quedan

De §7.2/§7.7 queda por cerrar **reconectar arrastrando un cable** (y, como se
dijo arriba, una etiqueta de red suelta editable en el lienzo, que depende de un
sitio donde guardarla). Los buses quedan cerrados con esta ola.

## Erratas (auditoría 2026-10-17)

- La «etiqueta de red suelta» que se da por pendiente quedó cerrada en CI4-13.
