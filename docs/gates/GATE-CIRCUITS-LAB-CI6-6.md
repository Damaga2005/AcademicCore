# Gate: CI-6 — línea ideal, régimen permanente, reanudación de AC/WORST/PARAM y §8.11 guardado

Fecha: 2026-11-12 · Rama `claude/busy-dirac-obs1hy` · Spec `docs/labs/CIRCUITS_LAB.md` §8.1, §8.2,
§8.11, §8.13 · Gate previo `GATE-CIRCUITS-LAB-CI6-5.md` (su §5 es la lista de partida).

> **Nota posterior (2026-11-12):** el tipo de la línea se renombró de `U` a **`Z`**, que es la letra que pide la especificación. Un circuito que la usa se escribe ahora como `engcircuit/7.0`. Este gate se deja con `U`, como estaba en su fecha. El cambio y sus pruebas están en `CHANGELOG.md` (entrada «Alineación con la especificación»).

## 1. Veredicto

**CI-6 sigue sin cerrarse formalmente**: la **CI de GitHub no se ha ejecutado** (corre en push
o PR a `main`; no se ha abierto PR) y los objetivos de §8.15 **no se han medido en otra
máquina**. De las cuatro filas implementables que dejó abiertas el gate anterior, las cuatro
tienen ahora implementación y pruebas, con los límites de §3 y §5. Algunas quedan parciales:

- la reanudación no llega a todos los análisis;
- el régimen permanente no cubre la conducción discontinua;
- la UI lista los enlaces de §8.11, pero no los crea.

Local (no CI): suite completa sin `slow`/`perf`/`external` **18 611 pasan**, 148 saltadas, 1 xfail, **0 fallos** (§4).

## 2. Qué se hizo

| § | Ítem | Hecho | Dónde | Pruebas |
|---|---|---|---|---|
| 8.1/8.2 | reanudación de otros análisis | `sim_control.recorre`: bucle de elementos **independientes** con punto de control, estado `EstadoLista` con huella y reanudación. Lo usan el **AC exacto** (bloques de `BLOQUE_AC` = 8 frecuencias; cada frecuencia es un análisis independiente de `frequency_response`, así que por bloques da lo mismo), el **peor caso** por esquinas y el **paramétrico por familias** (cada combinación es una corrida de `corre`; un TRAN dentro se reanuda también) | `sim_control`, `simulacion._ac`, `simulacion._worst`, `sim_parametrico.familia` | `test_circuits_ci6_reanudar_otros.py` |
| 8.13 | línea de transmisión **distribuida** ideal | tipo `U` (pines 1–2 puerto 1, 3–4 puerto 2; `Z0`, `TD` en parámetros; el elemento T de SPICE, porque aquí la T es el transformador). Solo el **motor rápido**: en continua, el transformador n = 1 (`mna.problem`, opción `allow_lines`); en AC, la ABCD exacta en sus dos filas; en transitorio, Branin (método de las características) con historia interpolada. Los quiebros de las fuentes desplazados por las sumas de los TD también cortan el transitorio, así que la historia tiene un punto en cada quiebro. Paso > TD se rehúsa. El AC rápido con líneas se contrasta con el **equivalente en π a una frecuencia por el motor de CA exacto**, porque `ac.problem` no tiene la línea. SPICE: exporta `TU1 … Z0= TD=` e importa la T con `Z0`/`TD`; rehúsa `F=`/`NL=`. Símbolo, paleta y ficha del editor. OP, DC, MC, WORST, PARAM, el motor exacto y BDF2/adaptativo la **rehúsan** | `circuit.py`, `mna/problem.py`, `mna/rapido.py`, `sim_transitorio`, `simulacion`, `spice.py`, `editor.py`, `application/schematic.py`, `ui/schematic.py` | `test_circuits_ci6_linea_ideal.py` |
| 8.13 | convertidor con diodo en **régimen permanente** | `sim_transitorio.estacionario`: régimen permanente periódico por **disparo**, con Newton sobre Φ(x) − x. El jacobiano sale por diferencias. La semilla son 3 periodos desde reposo. Si Φ falla o el residuo no baja, el paso se parte por la mitad. Se exige periodicidad a 10⁻⁹. Por `corre`: `TRAN {"estacionario": T}`; el periodo sellado (TR contra TR/2) tiene que volver a su estado (10⁻⁸). Solo admite excitaciones periódicas con ese periodo: continua, `pulse` y `sine` sin retardo, e interruptores | `sim_transitorio` | `test_circuits_ci6_estacionario.py` |
| 8.11 | guardar el informe enlazado y enseñarlo | migración **026** `simulation_links`, con clave = huella del enlace (guardar dos veces no duplica). `simulacion_maestria.guarda`/`enlaces`: al leer se **recalcula** la huella y una fila que no casa se rehúsa. `ui/simulacion_cola.PanelEnlaces` (solo lectura) en el panel de simulación, filtrado por el circuito elegido | `infrastructure/migrations/026_simulation_links.sql`, `infrastructure/circuits.py`, `application/simulacion_maestria.py`, `ui/simulacion_cola.py`, `ui/simulation.py` | `test_circuits_ci6_enlaces_bd.py` |

## 3. Evidencia y sus límites

Pruebas nuevas: 92 en cuatro ficheros:

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci6_reanudar_otros.py` | 19 |
| `test_circuits_ci6_linea_ideal.py` | 50 |
| `test_circuits_ci6_estacionario.py` | 16 |
| `test_circuits_ci6_enlaces_bd.py` | 7 |

| Ítem | Oráculo (no es el propio código) | Límite |
|---|---|---|
| reanudar AC/WORST/PARAM | la corrida **entera** (puntos, medidas, huellas); la reanudada no repite elementos (cuenta de puntos de control); AC: por bloques = una sola llamada al motor con todas las frecuencias; un estado de otro circuito, otras frecuencias, otra salida, otros límites u otros valores no se usa | siguen sin reanudar el OP, el barrido DC y el paramétrico de rejilla (una llamada a `solve_*_sweep` con arranque en caliente; cortar cambiaría la semilla de Newton), el AC rápido, el MC nativo y TF/LAZO/SENS/OBJETIVO/OPTIM |
| línea, TRAN | **diagrama de rebotes** en forma cerrada para seis pares de terminaciones resistivas (adaptada, abierta, casi corto…) y una PWL: 10⁻¹², con TD múltiplo del paso o no (4,33 ns), con dos líneas en cascada (TD múltiplos o no del paso) y con un trozo más corto que el paso. Carga RC con fuente adaptada: exponencial cerrada, a 2·10⁻⁴ (trapecio en la C). Fuente senoidal con TD no múltiplo: error de interpolación de 2.º orden medido (razón 3,5–4,5 al partir el paso). Más trozos y cortar/reanudar no cambian nada | sin pérdidas ni dispersión; dos conductores; interpolación lineal (exacta solo si entre dos puntos la onda es afín) |
| línea, AC | `|H|` y fase contra la ABCD escrita en la prueba; `Zin` de la línea cargada; cascada = producto de ABCD; cuarto de onda adapta (`|V_L|` = 1 V). El equivalente en π, por el motor de CA exacto, contra la ABCD a 10⁻¹²; un motor rápido que se equivoca (Z0 51 Ω en el contraste) se detecta | el contraste en π pide los retornos 2 y 4 en la misma red y \|sen θ\| ≥ 0,05; si no, **falla cerrado** (se prueba) |
| régimen permanente | **fuerza bruta**: 150 periodos desde reposo dan el mismo estado a 10⁻⁶ (buck síncrono; buck con diodo en continua); 1500 con el rápido para el boost. **Fasores**: RC con seno (`V0 + A·|H|·sen(ωt + ∠H)`) a 2·10⁻⁵. La media exacta del buck síncrono en un solo periodo (2·10⁻⁴). Con el motor exacto un circuito lineal acaba en **una** iteración; un estado falso (×1,01) no se entrega (el periodo no cierra) | **conducción discontinua**: el Newton del transitorio exacto diverge al cortarse el diodo y el análisis falla cerrado (se prueba, no se arregla); con líneas no está hecho; con el rápido, hasta 2 iteraciones (jacobiano en coma flotante) |
| §8.11 guardado | el enlace leído es el que dio `enlaza` (campos y huella); una fila alterada por SQL directo (ejercicio, informe, conceptos, tema) se rehúsa al leer y la pantalla no la enseña; la base se crea con las 26 migraciones en orden | la UI **solo lista**; crear el enlace lo hace quien corre el ejercicio con `simulacion_maestria` |

**Mutaciones a mano** (restaurando cada vez desde una copia): 31.

- Reanudación (10): 9 detectadas. Sobrevivía «la clave del paramétrico sin los valores»; se le añadió prueba.
- Línea (16): 12 detectadas, 3 que sobrevivían con prueba añadida y 1 equivalente:
  - una poda de la historia demasiado agresiva, que solo se nota tras un trozo más corto que el paso;
  - un contraste en π que no compara;
  - solo el TD menor en los quiebros retrasados (se añadió la cascada con TD no múltiplos);
  - la «búsqueda corta en la historia» es **equivalente** mientras h ≤ TD, que ahora se exige.
- Disparo (5): 4 detectadas. La comprobación de cierre sobrevivía porque es redundante si el disparo es correcto; se probó forzando un estado falso.

**Cambios en pruebas existentes** (por qué):

- `test_circuits_ci4.py`: la biblioteca del editor pasa de 15 a 16 tipos (la línea `U`). La prueba se renombra a `test_biblioteca_trae_los_16_tipos`.
- `test_migration.py`: 26 migraciones (la 026).
- `test_circuits_ci6_reanudar_arreglar.py`: solo el docstring (qué reanuda cada fichero).

**Error de proceso durante el trabajo**: al deshacer una mutación con `git checkout` se
perdieron cambios aún sin commit de `sim_control.py` y `sim_parametrico.py`. Se rehicieron
desde lo escrito en la sesión, las 18 pruebas de ese momento volvieron a pasar y las
mutaciones se repitieron restaurando desde copia.

## 4. Comprobaciones ejecutadas

Local, Linux x86-64, Python 3.13. **No es CI.**

| Orden | Resultado |
|---|---|
| suite completa, `pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external" $(grupo)`, los 649 ficheros `tests/test_*.py` en 4 grupos en paralelo | 4498 + 4796 + 5360 + 3957 = **18 611 pasan**, 148 saltadas, 1 xfail, **0 fallos** (salida 0 en los cuatro) |
| los cuatro ficheros nuevos | 92 pasan |
| los 13 ficheros que leen `CHANGELOG`, `docs/gates`, `CIRCUITS_LAB.md` o la matriz | 862 pasan |
| SPICE, CI-3, CI-4, CI-5, CI-8, F7/F8, editor de esquemas, `test_circuits_ci6_rapido.py` tras dar de alta `U` | pasan (salvo la cuenta de la biblioteca, corregida arriba) |
| mutaciones a mano | §3 |

No ejecutados: las `slow`; las `external` (ngspice no está instalado aquí, así que la
exportación `TU1 … Z0= TD=` **no** se ha simulado en ngspice); la CI de GitHub; la aplicación
real con pantalla.

## 5. Lo que queda abierto

| § | Ítem | Estado |
|---|---|---|
| — | CI de GitHub | **no ejecutada** |
| 8.15 | objetivos medidos en otra máquina; redibujo y gráfica de 10⁶ puntos (CI-4/CI-7) | sin medir aquí |
| 8.1/8.2 | reanudación del OP, del barrido DC, del paramétrico de rejilla, del AC rápido, del MC nativo y de TF/LAZO/SENS/OBJETIVO/OPTIM | se repiten enteros |
| 8.13 | régimen permanente en conducción discontinua (falla cerrado) y con líneas (rehusado) | no hecho |
| 8.13 | línea con pérdidas, con dispersión o multiconductor; la línea en el motor exacto y en OP/DC/MC | no hecho (rehusado) |
| 8.13 | exportación de la línea contrastada con ngspice | no ejecutada (sin ngspice) |
| 8.11 | crear el enlace desde la UI | no hecho (la UI lista) |

## 6. Lo que este gate no prueba

- Que la línea sea correcta con cargas no lineales: solo hay oráculos con terminaciones
  resistivas y una RC; el motor rápido rehúsa los no lineales, así que la combinación no
  existe aún.
- Que el disparo converja en general: converge en los casos probados, que son lineales y un
  buck con diodo en continua. En discontinua falla cerrado; no hay garantía de convergencia
  de Newton.
- Que la fuerza bruta sea un oráculo exacto: le queda el transitorio sin extinguir (≈ e⁻¹⁵),
  por eso la tolerancia es 10⁻⁶.
- La UI se prueba sin pantalla (Qt `offscreen`).
