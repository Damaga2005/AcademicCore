# Gate: CI-4 ola 1 — Dominio del editor

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §7 (dominio; sin UI)
· Código: `src/academic_core/domain/engineering/circuits/editor.py`
más fidelidad de layout en `schematic.py`

Primera ola de CI-4: lo que el editor necesita y no dibuja (dibuja la
ola 2 sobre `ui/schematic.py`). Todo puro: opera sobre `Circuit` nuevos
y nunca muta, así que deshacer es volver al estado anterior.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Historial deshacer/rehacer | ✔ | aplica→deshace→rehace idéntico (`to_storage`); extremos falsos; límite |
| Selección múltiple | ✔ | valida existencias; suprime/mueve solo elegidas |
| Portapapeles | ✔ | copia→pega con refs frescas; auto frescas, nombradas fusionadas; pos+rot viajan |
| DRC eléctrico | ✔ | 4 errores + 4 avisos, cada uno en bueno y en malo |
| Biblioteca 15 tipos | ✔ | coincide con `COMPONENT_SPECS` en pines y defectos |
| Layout en `circuits/1` | ✔ | `to_circuit(con_layout)` + `from_circuit` con pos/rot (por defecto intacto) |
| Estilos IEC/ANSI | ✔ | `estilo_valido` (D5: IEC por defecto) |

**29 pruebas** en `tests/test_circuits_ci4.py`.

## 2. Decisiones

1. **El historial guarda Circuits, no difs.** Cada operación pura
   devuelve uno nuevo; deshacer es puntero atrás. Simple y exacto.
2. **Pegar fusiona nombradas y refresca autos.** Dos pegados del mismo
   bloque cablean igual (nombradas) sin colgarse de autos ajenas.
   Documentado en la función.
3. **Sin posición se parte de (0, 0).** Declarado, no inventado.
4. **Lienzo vacío válido.** El DRC de nada es limpio; el aviso de
   vacío lo pone la UI, no el dominio.
5. **V/E cortocircuitadas o en paralelo = error; I/F/H = aviso.** Lo
   primero no resuelve; lo segundo circula sin hacer nada.
6. **`from_circuit` lee `metadata` si no hay mapa.** El circuito ya
   sabe dónde está cada cosa; el esquema lo respeta (antes se perdía
   hasta el rot).

## 3. Límites honestos

1. **Sin UI.** Lienzo, goma, zoom, IEC dibujado: ola 2 sobre el
   `SchematicView` existente (que ya emite las señales).
2. **Sin subcircuitos ni cables explícitos.** El nudo sigue siendo la
   conexión (L10–L12 siguen abiertas).
3. **Sin ERC de CI (pines de modelo).** El DRC es eléctrico de red;
   reglas por modelo, en CI-9.
4. **Biblioteca sin símbolos.** Posiciones de pines para dibujar
   (`PIN_OFFSETS`) siguen en aplicación; el núcleo de lienzo común
   con DL-3 espera a la ola 2.
