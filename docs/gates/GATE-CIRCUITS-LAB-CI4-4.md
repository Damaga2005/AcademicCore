# Gate: CI-4 §7.7 ola 4 — El marco de la hoja y los renombrados

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.7 (jerarquía y
bloques) · Código: `src/academic_core/domain/engineering/circuits/bloques.py`
(marco de la hoja y transformación en `desagrupa`; renombrados en `compara`).

Cuarta ola de §7.7: cierra dos de los límites que dejó escritos la ola 3
(`GATE-CIRCUITS-LAB-CI4-3.md` §3). Sigue siendo **dominio puro**: sin Qt, sin
persistencia.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| La hoja guarda su propio marco | ✔ | `agrupa` pone el anclaje (centro de la selección) como origen: las posiciones de la hoja son relativas a él |
| Ida y vuelta **posicional** exacta | ✔ | `desagrupa(agrupa(...))` devuelve cada pieza justo a su sitio (antes solo coincidía sin posiciones) |
| `desagrupa` rehace la **rotación** del bloque | ✔ | un bloque girado un cuarto coloca sus piezas giradas en torno al anclaje |
| `desagrupa` rehace el **reflejo** del bloque | ✔ | un bloque reflejado «h» intercambia las piezas de lado |
| Giro y espejo de la pieza se **componen** | ✔ | `_compone`: sin reflejo en el bloque los giros suman; con reflejo, dos espejos iguales se cancelan y «h» con «v» es media vuelta |
| `compara` reconoce **renombrados** inequívocos | ✔ | una baja y un alta con la misma firma (tipo, valor, pines, parámetros), únicas de su firma, se dicen «renombrado» |
| Renombrado ambiguo honesto | ✔ | si hay más de una pieza con la misma firma, se cuenta como baja y alta, no se adivina |

**7 pruebas nuevas** en `tests/test_circuits_bloques_edicion.py` (29 en total).
Sin regresiones: `test_circuits_bloques.py` (25), `test_circuits_ci4*.py`,
`test_canvas_contract.py`, `test_schematic_editor.py`, `test_circuits_ci3*.py`,
`test_ux_engineering.py`, `test_ui_engineering.py`, `test_architecture.py` y
`test_eng_security.py` verdes (304 en el lote).

## 2. Decisiones

1. **El anclaje es el origen de la hoja.** Antes la hoja copiaba las
   coordenadas absolutas de la selección y el bloque se anclaba en el centro;
   así el ida y vuelta no era posicional (salía desplazado por el centro). La
   hoja pasa a guardar sus piezas **en su marco** (coordenadas relativas al
   anclaje), que es lo natural para algo que se dibuja por su cuenta al
   entrar a editarlo. Consecuencia directa: `agrupa` → `desagrupa` es exacto
   también en posiciones.
2. **La transformación del bloque es `R(rot)∘M(mir)`.** Los puntos de la hoja
   se llevan al padre con esa misma transformación que usa el dibujo de los
   pines (`pin_positions`), así que la geometría expandida y los pines del
   bloque son coherentes. Al expandir, el giro del hijo **suma** el del bloque
   y su espejo se compone: sin reflejo en el bloque los giros suman; con
   reflejo, `M·R = R⁻¹·M` invierte el giro de la pieza y los espejos se
   combinan (iguales se cancelan, «h» con «v» es media vuelta).
3. **Renombrar es una inferencia, y solo se hace si no hay duda.** Casamos una
   baja con un alta cuando tienen la misma firma y son la única de su firma en
   cada lado; si hay ambigüedad, se dice baja y alta. `compara` no juzga ni
   exige identidad estable: sigue siendo un listado honesto de diferencias.

## 3. Límites que quedan (para las olas siguientes)

1. **Sin UI todavía** (era el límite 1 de `-CI4-3.md`): no hay
   «Agrupar»/«Desagrupar» en la paleta ni persistencia de la biblioteca de
   hojas. Es la ola de UI.
2. **Sin versionado** (límite 4 de `-CI4-3.md`): «dos versiones» siguen siendo
   dos `SubSheet` que el que llama tenga a mano; el versionado ligero de
   §7.12 es de otra ola.
3. **Un nivel por operación** (límite 5 de `-CI4-3.md`): `agrupa`/`desagrupa`
   mueven un nivel y la anidación a más profundidad la resuelve `aplanar` con
   su límite (§7.14). Es intencional; entrar a editar hojas anidadas es de la
   ola de UI.
4. **`compara` no mira la colocación**: compara interfaz y netlist (lo
   funcional), no posiciones ni estilo. Las posiciones son de la vista.
