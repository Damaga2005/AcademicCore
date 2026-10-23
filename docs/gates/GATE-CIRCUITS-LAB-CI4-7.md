# Gate: CI-4 §7.9 ola 7 — Salidas: BOM, netlist con jerarquía e informe

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.9 (salidas) y §6.12
(pasos de transformación) · Código: `domain/engineering/circuits/salidas.py`,
`application/engineering.py` (pasos) y `ui/outputs.py` (diálogo) + `ui/engineering.py`
(botón «Salidas…»).

Séptima ola de CI-4: cierra el **límite 1** de `GATE-CIRCUITS-LAB-CI4-6.md`
(«salidas §7.9 pendientes»). El circuito ya se dibujaba y se versionaba; ahora
se puede **sacar de la aplicación**: la lista de materiales, el netlist con
jerarquía y el informe de práctica, listos para copiar o exportar.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Lista de materiales (BOM) | ✔ | `bom`: agrupa por tipo, valor y unidad, con referencias ordenadas y cuenta |
| BOM aplanada | ✔ | `bom(..., aplanar_jerarquia=True)`: las piezas de dentro de los bloques en lugar del bloque (necesita la biblioteca) |
| BOM como CSV | ✔ | `bom_csv`: cabecera fija, referencias separadas por `;`, comas y comillas escapadas |
| Netlist con jerarquía | ✔ | `netlist_jerarquico`: el de arriba más un `.subckt` por hoja alcanzable, cerrando con `.end` |
| Netlist de hojas dentro de hojas | ✔ | el recorrido baja en profundidad: aparece el `.subckt` de cada hoja alcanzable |
| Hoja desconocida o ciclo | ✔ | se denuncian con `EntradaInvalida` (reutiliza la validación de `aplanar`/`bloques`) |
| Informe de práctica | ✔ | `informe_practica` compone un `Document` de `documents/` (enunciado, componentes, netlist, hipótesis, pasos, resultados, comparación y notas) |
| Informe en Markdown/HTML/LaTeX | ✔ | `render_informe`; HTML y LaTeX salen como documentos completos (el LaTeX compila a PDF con `pdflatex`) |
| IU: ver, copiar y exportar | ✔ | botón «Salidas…»; `OutputsDialog` con tres pestañas, «Copiar» y «Exportar…» (filtro por pestaña) |

**Pruebas**: 13 de dominio en `tests/test_circuits_salidas.py` (agrupado de la
BOM, bloque como `X` vs. aplanado, BOM sin biblioteca, CSV con escapes, netlist
jerárquico con `.end` único, hojas anidadas, hoja desconocida, secciones del
informe, secciones omitidas, notas del circuito, HTML/LaTeX completos y formato
desconocido), 2 de aplicación en `tests/test_eng_persist.py` (BOM/netlist/informe
por el servicio y las salidas de un circuito con bloque) y 5 de UI en
`tests/test_circuit_outputs_ui.py` (las tres pestañas, copiar, exportar con
clave y texto, el panel reúne las salidas, el botón pide circuito). Sin
regresiones en el lote de circuitos (dominio y UI) y el de persistencia,
diálogos, arquitectura y migración.

## 2. Decisiones

1. **Tres vistas del mismo `Circuit`, no tres modelos.** La BOM, el netlist y el
   informe se **derivan** del circuito canónico (P8) y de su biblioteca de hojas;
   no hay datos de salida que mantener sincronizados. Si el circuito cambia, las
   salidas cambian: no pueden quedar desfasadas.
2. **La BOM agrupa por tipo, valor y unidad.** Dos resistencias de `1 kΩ` son una
   línea con `cantidad=2` y sus referencias ordenadas; una de `2 kΩ` es otra
   línea. Un bloque aparece como una línea `X` con el nombre de su hoja; **aplanar**
   la BOM exige la biblioteca y sustituye cada bloque por sus piezas reales.
3. **El netlist jerárquico conserva la jerarquía.** En lugar de aplanar, escribe
   el circuito de arriba (que instancia los bloques por nombre) **más** un
   `.subckt … .ends` por cada hoja alcanzable, incluidas las hojas de las hojas.
   Así el texto se lee entero sin abrir la biblioteca y sigue siendo un netlist
   válido. Una hoja desconocida se denuncia en vez de emitir un netlist parcial.
4. **El informe reutiliza `documents/`.** `informe_practica` devuelve un
   `Document` del AST de `documents/` y `render_informe` lo pasa a Markdown,
   HTML o LaTeX. Las secciones sin datos (hipótesis, resultados, medidas, pasos)
   **no aparecen**; el enunciado y las notas caen a «…» para que el documento
   nunca salga vacío. El LaTeX se envuelve en un preámbulo mínimo para que
   compile a PDF tal cual.
5. **El diálogo es una vista.** `OutputsDialog` recibe los **textos ya hechos**
   por el panel —el único que habla con el servicio— y, si este le inyecta
   `exportar`, guarda el que esté a la vista. No tiene lógica de dominio ni de
   E/S: se prueba sola y no puede dejar a medias una operación del servicio.

## 3. Límites que quedan (para las olas siguientes)

1. **El cable explícito (A4)** sigue aparcado: el nudo es la conexión y dos pines
   están unidos si comparten red; `SchematicDoc.cables` existe pero viaja vacío.
2. **La biblioteca no se comparte entre circuitos del mismo proyecto**: cada
   circuito tiene su propia copia de las hojas que usa, y sus versiones.
3. **Las versiones no se comparan entre sí** (solo una versión con la actual):
   `compara_circuitos` lo permitiría, pero la IU ofrece de momento el caso que
   pide §7.12 («¿qué he cambiado desde esta foto?»).
