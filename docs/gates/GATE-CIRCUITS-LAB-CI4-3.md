# Gate: CI-4 §7.7 ola 3 — Crear un bloque desde la selección y salir

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §7.7 (jerarquía y
bloques) · Código: `src/academic_core/domain/engineering/circuits/bloques.py`
(`redes_frontera`, `agrupa`, `desagrupa`, `compara`).

La ola de edición de §7.7 empezó por lo que no decide nada (el símbolo fino,
ola 2 del gate `-CI4-2.md`) y deja ahora su **mitad de datos**: convertir una
selección en una hoja reutilizable (dejando un bloque en su sitio), volver a
bajarla al circuito de arriba y comparar dos versiones de una hoja. Es
**dominio puro**: sin Qt, sin persistencia, sin gestos — esos son la ola de UI
que sigue.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Crear bloque desde la selección | ✔ | `agrupa(circuito, refs, nombre)` mueve la selección a una `SubSheet` y deja un `X<n>` en su lugar |
| La interfaz son las redes de frontera | ✔ | `redes_frontera` = redes con al menos un pin dentro y otro fuera (lo que hay que sacar para no cortar el circuito) |
| Sin frontera, error explicado | ✔ | una selección aislada (o todo el circuito) no tendría pines: se denuncia en vez de crear un bloque inválido |
| Lados de los pines | ✔ | por geometría (de qué lado asoma cada red respecto al centro de la selección); sin posiciones, se parten por la mitad |
| Interfaz a mano | ✔ | `pines=[(red, lado), …]` debe cubrir exactamente la frontera; sobra o falta se rechaza |
| Salir (desagrupar) | ✔ | `desagrupa(circuito, ref, hoja)` funde los pines de la interfaz con la red del padre, prefija lo interno (`X1_n3`) y da refs frescas |
| Comparar versiones | ✔ | `compara(a, b)` lista altas/bajas/movimientos de pines y altas/bajas/cambios de componente, en orden estable |
| Ida y vuelta | ✔ | `aplanar(agrupa(...))` reconstruye el netlist de partida cuando no hay red interior; con interior, conserva la conectividad prefijada |
| Posición del bloque | ✔ | el `X<n>` se ancla en el centro de la selección; la hoja conserva las posiciones de sus piezas |
| Nada de UI ni de formato | ✔ | el módulo no importa Qt y `circuits/1` no cambia; `test_architecture` sigue verde |

**22 pruebas nuevas** en `tests/test_circuits_bloques_edicion.py`. Sin
regresiones: `test_circuits_bloques.py` (25), `test_circuits_ci4*.py`,
`test_canvas_contract.py`, `test_schematic_editor.py`,
`test_circuits_ci3*.py`, `test_ux_engineering.py`, `test_ui_engineering.py`,
`test_architecture.py` y `test_eng_security.py` verdes (297 en el lote).

## 2. Decisiones

1. **Frontera = lo que hay que sacar.** El criterio es exacto y mínimo: una
   red con pines dentro *y* fuera se corta si se deja dentro, así que se saca
   como pin; una red solo interior se queda; una solo exterior no se toca. Un
   bloque con cero pines es inválido (`SubSheet` lo exige), así que una
   selección sin frontera es un error de uso, no un caso a medio cubrir.
2. **El pin conserva el nombre de la red.** El pin de la instancia se llama
   como la red que lleva (`{n: n}`), así no hay renombrado y el aplanado
   vuelve a fundirlos sin sorpresas. La hoja interna conserva también esos
   nombres (son su interfaz).
3. **Los lados salen de dónde asoma la red, no de un capricho.** Se compara la
   posición media de los pines *de fuera* de cada red con el centro de la
   selección: si asoma por la izquierda, el pin va a la izquierda. Sin
   posiciones (esquema sin layout), se reparte por la mitad de forma
   determinista. Nunca es aleatorio.
4. **A mano cuando el criterio automático no basta.** `pines` permite fijar
   la interfaz, pero debe cubrir **toda** la frontera: ni se cuela un pin que
   no sea frontera ni se olvida uno. Un bloque incompleto no llega a nacer.
5. **Salir es la inversa exacta de crear.** `desagrupa` reusa las mismas
   convenciones que `aplanar` (fusión de pines, prefijo `X1_` de lo interno,
   refs frescas), aplicadas a **un solo** bloque; así el ida y vuelta
   agrupa→desagrupa devuelve el netlist de partida (mismo circuito cuando no
   hay red interior).
6. **`compara` no juzga.** Solo lista diferencias, en orden estable y en
   lenguaje llano; no decide cuál versión es mejor ni marca conflictos. Un
   renombrado de referencias aparece como altas y bajas, y se documenta como
   tal: es honesto sobre lo que el dominio puede saber.

## 3. Límites honestos

1. **Sin UI todavía.** No hay «Agrupar»/«Desagrupar» en la paleta ni entrar a
   editar la hoja; esta ola entrega las operaciones puras. La ola de UI y la
   persistencia de la biblioteca de hojas (§7.13) son el siguiente paso.
2. **Desagrupar no rehace la colocación del bloque.** Las piezas de la hoja
   entran desplazadas por el **anclaje** del bloque, pero no se les aplica la
   rotación ni el reflejo del bloque (no hay empaquetado automático ni
   recolocación fina); es un límite dicho, no un olvido.
3. **Comparar no casa linajes.** Compara por referencia: un renombrado de
   refs sale como altas y bajas, no como «el mismo componente movido».
   Detectar renombrados exigiría una identidad estable que el netlist no lleva.
4. **Sin versionado.** «Dos versiones» son dos `SubSheet` que el que llama
   tenga a mano (guardada vs. actual); el versionado ligero de esquemas
   (§7.12) es de otra ola.
5. **Un nivel.** `agrupa`/`desagrupa` mueven un nivel; la anidación a más
   profundidad la resuelve `aplanar` con su límite (§7.14), que ya estaba.

## Erratas (auditoría 2026-10-17)

- `tests/test_circuits_bloques.py` tiene hoy 26 pruebas (25 al cerrar esta ola).
