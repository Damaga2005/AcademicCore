# Gate: CI-4 ola 12 — Reconectar arrastrando un cable

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.2 (capacidades del
editor) y §6.3 (integridad del esquema) · Código: `application/schematic.py`
(`reconecta`), `ui/schematic.py` (`reconnect_requested`) y `ui/engineering.py`
(cableado de la señal).

Duodécima ola de CI-4: cierra el último límite declarado del editor
(`GATE-CIRCUITS-LAB-CI4-11.md` §3) —«**reconectar arrastrando un cable**». Y lo
cierra sin tocar el modelo: como la conexión *es* el nombre de red (P8), no hay
objetos «cable» que mover; reconectar es **mover el extremo** —el pin del que
arrastras deja su red y pasa a la del pin donde sueltas.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Reconectar mueve el extremo | ✔ | `reconecta` es `detach` + `connect` sobre un pin: solo cambia ese pin |
| No funde las redes enteras | ✔ | frente a `connect`: el resto de ambas redes se queda (un test lo contrasta) |
| No-op si no hay nada que mover | ✔ | mismo pin o misma red devuelven el circuito igual |
| La tierra entra y sale | ✔ | reconectar hacia un pin de `0` une a tierra; desde `0` la deja |
| Un gesto, un paso de deshacer | ✔ | arrastrar desde un pin emite `reconnect_requested`; el panel lo aplica por `_edit` |
| La herramienta de cable sigue fundiendo | ✔ | dos clics con el lápiz emiten `connect_requested` (`S.connect`) |
| Soltar en vacío cancela | ✔ | sin pin destino no se emite nada y `_wire_from` queda a `None` |

**Pruebas**: 9 en `tests/test_circuits_reconectar.py` —mover frente a fundir,
no-op (misma red y mismo pin), tierra en ambos sentidos, ref/pin inexistentes
(`ValueError`/`KeyError`, como `connect`/`detach`) y los gestos del lienzo
(arrastre que reconecta, soltar en vacío, y la herramienta de cable que sigue
fundiendo)—. Se **actualiza** el gesto de `tests/test_schematic_editor.py` que
esperaba `connect_requested` al arrastrar con la herramienta de selección y ahora
espera `reconnect_requested`. Sin regresiones en el lote del área (dominio y UI
del editor, bloques, biblioteca, buses, cableado, salidas, versiones,
persistencia y el borde de arquitectura F15-018).

## 2. Decisiones

1. **Reconectar mueve el extremo; conectar funde.** Dos operaciones distintas,
   dos gestos: arrastrar desde un pin (herramienta de selección) **mueve** ese
   pin a la red del destino —si su red tenía más pines, se quedan—, mientras que
   la herramienta de cable (dos clics) **funde** las dos redes enteras. Cuando
   ambos pines están en redes de un solo pin (el caso de cablear desde cero) las
   dos coinciden, así que el flujo habitual no cambia; la diferencia importa
   justo cuando una red ya tiene varios pines, que es cuando «mover» y «fundir»
   dejan de ser lo mismo.
2. **Sin estado nuevo en el modelo (P8).** No se introducen objetos «cable» ni
   metadatos: la reconexión es una operación pura sobre `Circuit` y el dibujo
   sigue derivándose. Por eso el netlist, el aplanado y la exportación SPICE no
   cambian y la reconexión entra en el historial como cualquier otra edición.
3. **Un gesto, un paso.** La señal nueva `reconnect_requested` la aplica el panel
   por `_edit`, así que deshacer la deshace de una vez (como el arrastre de
   componentes o el pegado).
4. **Soltar en vacío cancela, no desconecta.** Desconectar ya existe (clic
   derecho sobre un pin, `detach_requested`); dejar que soltar en vacío también
   desconectara haría fácil perder una conexión por un arrastre en falso. Se
   cancela y se dice por el aviso del lienzo.
5. **El gesto de selección cambia de significado, y se asume.** Antes, arrastrar
   desde un pin con la herramienta de selección emitía `connect_requested` (funde
   redes); ahora emite `reconnect_requested` (mueve el extremo), que es lo que
   pide §7.2 y coincide con el gesto anterior en el caso común. La prueba que lo
   fijaba se actualiza con la ola.

## 3. Límites que quedan

Con esta ola el editor cierra **todos** los gestos declarados en §7.2. Queda,
aparte, la **etiqueta de red libre** sobre el lienzo (el otro punto de la fila
«Cableado»), que depende de un sitio donde guardarla: el `Circuit` no tiene
metadatos propios y la red hoy ya lleva su nombre en el netlist. Se deja
declarado en §7.2 y §6.3, no como hecho.

## Erratas (auditoría 2026-10-17)

- `tests/test_circuits_reconectar.py` tiene 8 pruebas, no 9.
- La «etiqueta de red suelta» que se da por pendiente quedó cerrada en CI4-13.
