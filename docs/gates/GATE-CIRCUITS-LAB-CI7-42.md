# Gate: CI-7 ola 42 — enlace de las trazas con el editor de esquemas del proyecto (§8.9.3)

Fecha: 2026-11-14 · Rama `claude/elegant-lamport-s5i0jd` · Spec §8.9.3 («enlace con esquema: clic en traza resalta
el nodo y viceversa») · Matriz `CIRCUITS_CI7_MATRIX.md`, §2 (fila nueva de la ola 41) y §5.

## 1. Veredicto

**El hueco «enlace con el editor de esquemas del proyecto y con los diálogos I-V, Smith y trazador» pasa a hecho
para el editor (los dos sentidos) y para la I-V (traza → red), con los límites de abajo. Para Smith y trazador no
aplica.** CI-7 sigue en cierre parcial: nada se ha visto en pantalla real y la CI de GitHub no corre.

### 1.1 Simulación ↔ editor del proyecto

La página de simulación y el editor de «Circuitos electrónicos» son páginas distintas. `ui/enlace_proyecto.py`
(`EnlaceProyecto`, creado en `AcademicMainWindow`) las une sin que se conozcan:

- **simulación → editor**: la red que marca la simulación (desde una traza, o desde su propio esquema) llega por la
  señal nueva `SimulationPanel.red_marcada` y se marca en el editor (`SchematicView.resalta_red`). Una corrida nueva
  quita la marca.
- **editor → simulación**: con la herramienta de selección y sin modificadores, un clic en un pin o un cable del
  editor anuncia su red (`red_elegida`, ahora también en modo edición). Un clic en el vacío anuncia `None` y quita la
  marca, y un clic en el cuerpo de una pieza no anuncia nada. El clic no edita: la netlist guardada no cambia, y la
  prueba lo comprueba. La simulación resalta las trazas de las sondas de esa red, con la función de la ola 41.

### 1.2 Falla cerrado

`circuits/enlace_esquema.py::motivo_sin_enlace` decide si se enlazan. Si no, no marca nada y el editor dice por qué.
Las condiciones, en este orden:

1. la última corrida es de un circuito del proyecto (no de demostración);
2. el editor tiene un circuito abierto;
3. son el mismo proyecto y el mismo circuito;
4. el editor está en la hoja de arriba: las redes de una subhoja no son las de la corrida;
5. la **netlist** que se simuló es, texto a texto, la que muestra el editor. Después de una edición la corrida queda
   vieja y hay que volver a simular.

Además, `SchematicView.set_circuit` quita la red marcada si la netlist cambia. Antes, la marca habría quedado sobre un
circuito distinto.

### 1.3 Curva I-V

`IvDialog(red=…, marca_red=…)`: un clic en la característica o en la recta de carga marca en el editor la red del
puerto (`salida`; el otro borne es tierra). La regla es la de §1.2, con la I-V como «corrida». Las demás curvas, como
la línea de especificación, dicen que no son del puerto.

### 1.4 Límites declarados

- El diálogo I-V es modal: mientras está abierto no se puede pulsar el editor, así que no hay sentido editor → curva
  I-V.
- Smith (una carga escrita a mano) y trazador (un dispositivo suelto) no tienen circuito simulado detrás: no hay red
  que enlazar (**no aplica**).
- El fasorial sigue parcial, fuera de la fila: su enlace elige ramas en su propia vista, no en el editor del
  proyecto.
- Siguen los límites de la ola 41: una curva resaltada por gráfica, y una sonda diferencial cuenta por su nodo +.
- La comparación de netlists es de texto. Un cambio que no altere la netlist (p. ej. mover una pieza) no rompe el
  enlace, y no debe hacerlo: las redes no cambian.

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola42_enlace_proyecto.py` | **9** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| editor → trazas | RC del proyecto simulado con el nodo `out`. El pin se busca aquí por referencia (`R1.2` está en `out`) y se pulsa con un clic **real** (QTest). Resultado: se resalta la curva `vout` del osciloscopio y la red en el esquema de la simulación. `R1.1` (`in`) no la mide ninguna sonda. El clic no cambia la netlist guardada ni el número de piezas |
| trazas → editor | el clic en `vout` marca `out` en el editor. El esquema de la simulación manda `in` y luego `None` |
| clics que no deben anunciar | cuerpo de `C1` (comprobado: pieza sin pin) → nada; un punto vacío buscado en una rejilla → `None`, y quita la marca |
| fallar cerrado | circuito editado (R1 = 2 kΩ guardado y releído) → marca vieja quitada, sin enlace en ningún sentido, «ha cambiado»; al volver a simular se enlaza otra vez. Una corrida de demostración (antes y después de una del proyecto) → sin enlace. Otro circuito del mismo proyecto con la misma topología → sin enlace. Una subhoja → sin enlace |
| ventana principal | `AcademicMainWindow` crea el enlace entre sus dos páginas y activa `elige_red` en el editor |
| `motivo_sin_enlace` | cada rama por separado |
| I-V | diodo del proyecto (`prompt_form` y `exec` sustituidos). La recta de carga marca `a` en el editor; «especificación» no marca nada; con una subhoja o con el circuito del editor cambiado (R2 = 2 kΩ), tampoco. Un diálogo sin esquema lo dice |

**Mutaciones a mano: 21 diseñadas, 21 ejecutadas, 21 detectadas**:

- 4 en `motivo_sin_enlace`;
- 5 en la página de simulación: el origen, las dos emisiones de `red_marcada`, la limpieza en la corrida nueva y el
  reinicio del origen;
- 3 en `SchematicView`: la emisión en edición, el filtro del cuerpo y la limpieza en `set_circuit`;
- 4 en el mediador: las dos reglas, la subhoja y `elige_red`;
- 1 en la ventana principal;
- 4 en la I-V.

En la primera pasada **sobrevivieron 3** y otra no se pudo aplicar porque su texto aparecía dos veces:

- sobrevivieron la limpieza en la corrida nueva, el reinicio del origen en una corrida de demostración y la subhoja
  en el mediador. Se añadió la prueba `test_nueva_corrida_subhoja_y_demo_tras_el_proyecto` y ahora se detectan;
- la mutación duplicada se reescribió con un texto único.

El script está en el bloc de notas de la sesión y no se versiona.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real: la marca en el editor ni el texto del enlace.
- No se ha probado con circuitos jerárquicos reales. La regla de la subhoja se prueba fijando la ruta del editor.
- La CI de GitHub no se ejecutó.

## 4. Comandos

```
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola42_enlace_proyecto.py -q -o addopts="" -p no:cacheprovider
```
Resultado observado: 9 pasan.

Batería amplia (local, no CI): todos los `tests/test_circuits_ci7_*.py` más todos los ficheros que importan el
esquema, la página de simulación, el editor (`ui.circuits`), la I-V o la ventana principal, o `enlace_esquema`
(118 ficheros con `test_circuits_matriz_trazable.py`), con `-m "not slow and not perf and not external"`: **2094
pasan, 0 fallos**, 2 saltadas, 7 deseleccionadas (2659 s). Tras editar los documentos se repitieron la matriz
trazable y las pruebas de las olas 41–42: 39 pasan. **No** se ejecutó la suite completa, ni `slow`/`perf`/`external`,
ni la CI de GitHub.
