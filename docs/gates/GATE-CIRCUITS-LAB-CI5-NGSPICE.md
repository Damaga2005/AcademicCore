# Gate: CI-5 — Contraste con ngspice («Punto de trabajo»)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §21 (CI-5: «contraste con
ngspice») y Anexo B.6 · Código: `application/oracle.py` (`nodos_de_solucion`),
`application/engineering.py` (`contraste_ngspice`), `ui/oracle.py` (nuevo) y
`ui/engineering.py` (el botón y su pegamento).

Cierra el último punto declarado de CI-5: el **contraste con ngspice** desde el
editor. El motor exacto (MNA con `Fraction`) manda; ngspice es una
implementación independiente que se pone al lado y **nunca** ajusta el
resultado.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El motor nuevo resuelve el punto de trabajo | ✔ | `resolver_dc` → `InformeDC` (tensiones, corrientes, método, sello, digest) |
| Se contrasta con ngspice sin ajustar el resultado | ✔ | `compare_op` sobre las tensiones del motor; divisor 12 V → V(out)=8 V |
| Verdaderos veredictos, no `bool` | ✔ | `match` (con Δ máx.), `differs` (con los nodos), `unavailable`, `unsupported`, `error` |
| Degrada sin ngspice | ✔ | sin binario, `available=False` ⇒ `OracleView("unavailable")`, sin excepción |
| No se aproxima lo que no tiene SPICE fiel | ✔ | un op-amp ideal ⇒ `unsupported` con el motivo (`O`) |
| La vista no habla con el servicio | ✔ | `OracleDialog` recibe informe y veredicto ya hechos; se prueba solo |
| El error del motor no revienta el panel | ✔ | si `contraste_ngspice` lanza, el panel lo muestra con `show_ui_error` |

**Pruebas**: 12 en `tests/test_circuits_ngspice_ui.py` —el adaptador de tensiones
(`Fraction` → `Decimal` con unidad), `unsupported` sin equivalente fiel, el punto
de trabajo con el veredicto por el servicio (con `match` donde hay ngspice y
`unavailable` donde no), el veredicto en una línea para los cuatro estados, el
diálogo con su sello en verde y en rojo, y el panel (abre el diálogo, o muestra
el error si el motor falla, y el botón pide circuito)—. Verificado con **ngspice
real** en la máquina de desarrollo; en CI, sin binario, la misma prueba pasa por
la rama `unavailable`. Sin regresiones en el lote del área.

## 2. Decisiones

1. **El oráculo se compara, no se copia.** `compare_op` no toca el resultado del
   motor: devuelve `match`/`differs`/`unavailable`/`unsupported`/`error` con la
   mayor diferencia y los nodos en conflicto. La lección de CI-0 (un banco que
   calcula lo esperado con el mismo código no comprueba nada) vale igual aquí:
   ngspice es código de otro, no el nuestro.
2. **El adaptador vive en `application`, no en `domain`.** `nodos_de_solucion`
   traduce `SolucionDC` (nudos en `Fraction`) a `NodoVoltaje` (con su `Quantity`
   en voltios) para que `compare_op` lo lea. El dominio no debe conocer ngspice;
   la frontera es la aplicación (`application/oracle.py` ya lo era).
3. **Degradar es un veredicto, no un fallo.** Sin ngspice instalado,
   `contraste_ngspice` devuelve `unavailable` y el diálogo lo dice en gris; no
   se levanta una excepción por no tener una herramienta **opcional**. Esto
   mantiene la suite verde en cualquier máquina y en CI.
4. **`unsupported` antes de mirar el binario.** Si el circuito tiene piezas sin
   equivalente SPICE fiel (op-amp, línea, transformador…), `to_spice` lo dice y
   `compare_op` sale con `unsupported` **sin** ejecutar ngspice: un `match`
   siempre significa comparación de igual a igual.
5. **Vista aparte, no una pestaña de Salidas.** «Punto de trabajo» resuelve y
   contrasta (más caro: solver + proceso externo), así que no se cuelga de
   «Salidas…» (que son textos puros ya hechos). Vive en `ui/oracle.py` y el
   panel lo abre con el informe ya calculado.

## 3. Límites que quedan

- **Solo DC (OP)**: el contraste es sobre el punto de trabajo. Barridos, AC,
  transitorio y ruido son CI-6/CI-7.
- **Piezas sin SPICE fiel**: op-amp ideal, línea, transformador salen
  `unsupported` (declarado en `SUPPORTED`); no se aproximan.
- **Ejecutar lo importado**: sigue en CI-6 (el netlist importado entra al
  editor; resolverlo es el punto de trabajo, y analizarlo con gráficas es CI-7).
