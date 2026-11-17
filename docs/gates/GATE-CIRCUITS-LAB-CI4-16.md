# GATE-CIRCUITS-LAB-CI4-16 — Word, PSpice, `TRADUCCION` fila a fila, parte dinámica importada y pantalla real

> **HISTÓRICO:** `GATE-CIRCUITS-LAB-CI4-17.md:16` reclasifica este gate como histórico y sustituye su veredicto «falta §21.3(b)» por «n/a». No usar como estado vigente de CI-4.
>
> Fecha: 2026-11-03. Sigue a `GATE-CIRCUITS-LAB-CI4-15.md` §6. Máquina del usuario: Windows 11 Pro
(10.0.26300), AMD Ryzen 5 2600, NVIDIA GeForce RTX 2060 (controlador 610.88), pantalla
2560×1440 a 300 Hz; Python 3.14.6, PySide6 6.11.1. Programas: Microsoft Word 16 (Microsoft
365), PSpice 16.6 Lite (Cadence SPB 16.6, `psp_cmd.exe`), LTspice 26.0.2, ngspice 47
(`ngspice_con.exe`).

**CI-4 sigue sin cerrarse formalmente**: falta §21.3 (b) y CI de GitHub (no consultada). Lo que
sí queda cerrado, y con qué alcance, está en §1.

## 1. Matriz: ítem → implementación → pruebas → evidencia → resultado → hueco

| Ítem pendiente de CI4-15 §6 | Implementación | Pruebas | Evidencia independiente | Resultado | Lo que sigue sin probar |
|---|---|---|---|---|---|
| El DOCX abre en Word | `documents/render_docx.py` sin cambios | `test_circuits_ci4_informe_word.py` (2, externas) | **Word 16** por COM: `Documents.Open` sin reparar y con alertas apagadas (un `.docx` ilegible lanza error), párrafos, nivel de título, tabla de materiales con su cabecera; `SaveAs2` a PDF A4 leído por pypdf | pasan | aspecto tipográfico; Word para Mac y versiones < 16 |
| PSpice lee igual los netlists | ayudante `tests/circuits_pspice.py` (`ACORE_PSPICE` = `psp_cmd.exe`); exportador `pspice` corregido (§2) | `test_circuits_ci5_traduccion_real.py` (externas) | **PSpice 16.6 Lite**: `.OP` de los netlists exportados frente al motor exacto (diodo, BJT, JFET, NMOS con W/L, AREA posicional y por `{expr}`, `.subckt`, jerarquía, `Circuito 2` de la práctica) | pasan | análisis distintos de `.OP` salvo el `.ac` de §1 fila 4; PSpice completo (no Lite) |
| `TRADUCCION` correcta fila a fila | `spice.TRADUCCION` reescrita con lo **medido**; filas nuevas (AREA, línea larga); `NO_LEE`, `CATALOGO` | ídem, una o más pruebas por fila, y la fila de `.MODEL` **nombre a nombre** (los 145 nombres de `spice_modelos` × LTspice y PSpice = 290 casos) | **LTspice 26.0.2**, **PSpice 16.6 Lite** y **ngspice 47** reales | ver §3 | solo `.OP`; nombres fuera de `spice_modelos` (lo que no conoce el laboratorio ya se avisa como desconocido) |
| Parte dinámica de las tarjetas importadas | `circuits/spice_modelos.dinamica` (escalado por AREA y W/L, alias de ngspice, rechazo con motivo), `metadata["dinamica"]`, `ac/capacidades.py` (unión con tramo FC, difusión TT·gd, TF·gF, TR·gR, solapes, sustrato), `ac/small_signal.py` (sella jωC y suma a las corrientes de terminal y al KCL) | `test_circuits_ci4_dinamica.py` (21) y `test_circuits_ci4_dinamica_real.py` (externas) | forma cerrada en `float` escrita en la prueba; `.ac` de **ngspice 47, LTspice 26.0.2 y PSpice 16.6** con 8 circuitos (D directa/inversa con RS/tramo FC, BJT NPN con RB/RC/RE y CJS, PNP, NMOS y PMOS con solapes y uniones de sustrato, JFET) a 1 MHz y 100 MHz | ver §4 | **transitorio** con cargas no lineales (no hecho); dinámica de piezas del editor y de `.lib` importada (`LibItem` no la guarda); SUBS distinto del defecto, XTF, PTF, TOX (Meyer), XCJC < 1 con RB y CJ/CJSW con AD/AS se rechazan |
| Rendimiento con GPU real | `test_circuits_ci4_rendimiento.py::test_pintado_en_pantalla_real` (perf + external) | ídem | ventana visible en la pantalla real (`QT_QPA_PLATFORM=windows`), `repaint()` síncrono con panorámica entre cuadros | **no cumple** el presupuesto (§5) | ninguna optimización hecha; otras GPU/pantallas |

## 2. Defectos hallados con los programas reales (todos con prueba de regresión)

1. **PSpice rechaza líneas de más de 132 caracteres** («ERROR(ORPSIM-16366): Line too long»): un
   `.MODEL` con sus capacidades lo pasa. La variante `pspice` corta con continuación `+` fuera de `{…}`
   (`spice._parte_lineas`, `ANCHO_PSPICE`); el laboratorio lo vuelve a leer igual.
2. **PSpice no lee `AREA=`** («ERROR(ORPSIM-16147): Invalid parameter»): la variante `pspice` escribe
   el área posicional tras el modelo, también con llaves (`{ar}`).
3. **PSpice rechaza 28 pares tipo–nombre de `.MODEL`** que el exportador copiaba tal cual (alias de ngspice como
   `CJ0`, `MJ`, `PB` del diodo; datos de catálogo de LTspice como `MFG`, `TYPE`, `VPK`, `IAVE`,
   `VCEO`, `ICRATING`; `B` del JFET; `SUBS` del BJT; coeficientes de temperatura `TT1`, `TM1`…): error fatal. Ahora los
   de catálogo se quitan (no son eléctricos) y el resto se avisa con su nombre. LTspice ignora 11 con
   aviso; también se avisa.
4. **El aviso de «una sola conexión» contaba los pines de piezas que salen como comentario** (op-amp
   ideal, transformador ideal): sin el op-amp, su salida quedaba con una conexión y PSpice fallaba sin
   aviso previo.
5. **Filas de la tabla que eran falsas**: LTspice no da «matriz singular» con un nudo sin camino DC
   (avisa «Node … is floating» y simula, con una tensión que no sale del circuito); `IC=` en C y L **sí**
   fija el `.OP` en LTspice y PSpice (ngspice lo ignora sin UIC), y ahora se avisa como `.OP`
   distinto; W = L = 100 µm y LAMBDA = GAMMA = 0 por defecto **son** iguales en los tres (antes,
   «depende del programa»).
6. **Las pruebas con PSpice no pueden ir en paralelo**: con `pytest -n 4` PSpice Lite no dejó `.out` una
   vez, y el ayudante lo tomaba por «sin errores» (aceptado sin ejecutar). Ahora falla cerrado.
7. En esta máquina `ngspice.exe` es la versión con ventana y no escribe en la consola: las pruebas que
   llaman a `ngspice` necesitan `ngspice_con.exe` con ese nombre en el PATH (copia con `lib` y `share`
   al lado). Probable causa de los «assert None» de la suite del 2026-11-02 (no reejecutada aquí).
8. Parte dinámica: **ngspice 47 ignora `M` del JFET** (usa 0,5; LTspice y PSpice lo usan) y pone `CJS`
   del **PNP en la base** (lateral, `SUBS` por defecto). El motor sigue a LTspice/PSpice en lo primero
   y a ngspice en lo segundo, y los dos casos se avisan al importar; hay una prueba por cada
   desacuerdo que comprueba con quién coincide y con quién no.

## 3. `TRADUCCION` fila a fila (resultado)

| Fila | ngspice 47 | LTspice 26.0.2 | PSpice 16.6 Lite | Prueba |
|---|---|---|---|---|
| W y L por defecto | 100 µm | 100 µm (medido con LD) | 100 µm (medido con LD) | `test_fila_wl_*` |
| LAMBDA, GAMMA por defecto | 0 | 0 | 0 | `test_fila_lambda_gamma_*` |
| Nombres de `.MODEL` | todos | ignora 11 pares (`NO_LEE['ltspice']`) | rechaza 28 pares tipo–nombre (`NO_LEE['pspice']`) | `test_fila_model_*` (290 + 4) |
| AREA | `area=` o posicional | ídem | solo posicional | `test_exportado_*` (`*_area_*`) |
| TC= / IC= | TC= nada a 27 °C; IC= fuera del `.OP` | TC= igual; IC= en el `.OP` | ídem LTspice | `test_fila_extras_*` |
| Línea larga | sin límite | sin límite | 132 caracteres | `test_pspice_model_largo_*` |
| Una conexión | resuelve | resuelve | «Less than 2 connections at node» | `test_fila_una_conexion_*` |
| Sin camino DC | «singular matrix» | «Node … is floating», simula | «Node … is floating», error | `test_fila_flotante_*` |
| O, T ideales | comentario | comentario | comentario (y su nudo, una conexión) | `test_fila_ideales_*` |
| GND | 0 | 0 | 0 | `test_fila_gnd_*` |
| Sufijos M/MEG/F | mili/mega/femto | ídem | ídem | `test_fila_sufijos_*` |

Tolerancias: 1e-5 relativa con LTspice; 4e-5 con PSpice, porque PSpice usa k y q anteriores al SI
2019 y su Vt a 27 °C es un 2,86e-5 relativo menor (calculado: 1,3806226e-23/1,6021918e-19 frente a
las del SI). Las diferencias medidas en uniones fueron 2,8–3,0e-5, la de esa razón.

## 4. Parte dinámica: resultado

* **Forma cerrada** (`test_circuits_ci4_dinamica.py`, 21 pruebas, sin programas): diodo en directa,
  inversa y por encima de FC·VJ (continuidad en FC·VJ), con y sin TT; Y de la base del BJT =
  jacobiano + jω(Cbe + Cbc) y KCL del propio transistor; CJS; solapes del MOS escalados por W y por
  L − 2·LD; JFET; alias de ngspice; rechazos con motivo (XTF, PTF, TOX, XCJC < 1 con RB, CJ/CJSW con
  AD/AS, VJ ≤ 0, C < 0, FC ≥ 1); la parte dinámica sobrevive a guardar y abrir el circuito; sin parte
  dinámica la procedencia y el resultado no cambian (huellas anteriores intactas).
* **Programas reales** (`test_circuits_ci4_dinamica_real.py`): 9 circuitos × {1 MHz, 100 MHz} ×
  {ngspice, LTspice, PSpice} = 54, más el testigo (sin capacidades el resultado se aleja > 10 %) y los
  dos desacuerdos de §2.8, por programa. Tolerancia 2e-4 relativa en el fasor. Con PSpice se fija
  `TNOM = TEMP = 27,00858 °C`, la temperatura a la que su kT/q es el del SI: sin eso el BJT difiere
  ~7e-4 (la Ic es exponencial en Vbe/Vt); no hay escalado por temperatura porque TNOM = TEMP.
  El caso `diodo_por_defecto` (solo CJO y TT) existe porque la mutación del M por defecto
  sobrevivía a los demás.

## 5. Pantalla real (§7.12)

`test_pintado_en_pantalla_real` (`QT_QPA_PLATFORM=windows`, ventana visible en la pantalla de
2560×1440 a 300 Hz, `repaint()` síncrono, 30 cuadros con panorámica de ±3 px, CPU en reposo):

| Piezas | Mediana en pantalla | Mediana fuera de pantalla (`grab()`, misma máquina) | Presupuesto | Resultado |
|---|---|---|---|---|
| 2000 | 37,5 ms | 38,2 ms | 16,7 ms (60 Hz) | **no cumple** |
| 5000 | 42,5 ms | 43,1 ms | 33,3 ms (30 Hz) | **no cumple** |

La GPU no interviene en el dibujo: el lienzo pinta con `QPainter` en modo *raster* (CPU) y la GPU solo
compone la ventana; por eso en pantalla y fuera de ella sale lo mismo. El perfil da ~25 ms de Python
por cuadro dentro de `paintEvent`. **No se ha optimizado** y no se han relajado los umbrales: §7.12
sigue sin cumplirse en esta máquina. Las dos pruebas `perf` (`test_pintado_en_pantalla_real` y la
offscreen `test_pintado_completo_dentro_de_presupuesto`, mismos umbrales) **fallan aquí**; la
offscreen pasaba en la máquina de `GATE-CIRCUITS-LAB-CI4-14.md` (11,5–17,5 ms). Los umbrales no se
han tocado.

## 6. Mutaciones (a mano: aplicar, ejecutar, restaurar)

Un guion aplica cada mutación al fuente, ejecuta las pruebas, restaura el fichero byte a byte y
comprueba al final que los fuentes coinciden con la copia previa (coinciden).

* **Parte dinámica** (18: exponente y tramo FC de la unión, TT·gd, TF·gF↔gR, Cbc mal colocada, CGB al
  pin equivocado, signo de CJS, `vgs`↔`vgd` en el JFET, AREA sin escalar CJO, CGBO por W, PNP vertical,
  M por defecto, alias `CJ0`, rechazo de XTF, sellado jωC quitado, signo del sustrato lateral, polaridad
  del MOS, signo de la corriente capacitiva en el pin b): primera tanda **2 vivas** (M por defecto del
  diodo; signo de la corriente en el pin b). Se añadieron el caso real `diodo_por_defecto` y la KCL del
  transistor en `test_bjt_cbe_cbc_y_sustrato_contra_forma_cerrada`; segunda tanda: **0 vivas de 18**.
* **Traducción** (8: corte de líneas desactivado, corte dentro de `{…}`, catálogo sin quitar, AREA sin
  pasar a posicional, cuenta de conexiones con las piezas comentadas, `TYPE` fuera de `NO_LEE`, aviso
  de nudo flotante de LTspice, IC= en L): la primera tanda dio 7 vivas **por un fallo del guion** (el
  filtro `-k "not pspice"` dejaba fuera las pruebas de `test_circuits_ci5_variantes.py` con «pspice» en
  el nombre); corregido, **2 vivas**: el corte dentro de `{…}` (nueva prueba
  `test_pspice_no_corta_dentro_de_llaves`, ya la mata) y `TYPE` fuera de `NO_LEE` del BJT, que no cambia
  el netlist (`TYPE` es de catálogo y se quita igual) pero sí la tabla: la mata la prueba nombre a nombre
  con **PSpice real** (`[Q-TYPE-pspice]`). Resultado: 0 vivas de 8.

## 7. Comandos y resultados (locales; CI no consultada)

Entorno: `ACORE_LTSPICE=…\ADI\LTspice\LTspice.exe`, `ACORE_PSPICE=C:\Cadence\SPB_16.6\tools\pspice\psp_cmd.exe`,
`ngspice_con.exe` copiado como `ngspice.exe` al frente del PATH (§2.7). Siempre con `-p no:faulthandler`
(Word por COM lanza un 0x800706be ya manejado).

| Comando | Resultado |
|---|---|
| `pytest -n 0 tests/test_circuits_ci5_traduccion_real.py tests/test_circuits_ci4_informe_word.py` | 359 pasan, exit 0 (antes de añadir `SUBS`) |
| `pytest -n 0 tests/test_circuits_ci5_traduccion_real.py -k SUBS` (tras añadir `SUBS` a `NO_LEE['pspice']`) | 2 pasan (antes: `[Q-SUBS-pspice]` fallaba con «'SUBS' is not a model parameter name») |
| `pytest -n 0 -rA tests/test_circuits_ci4_dinamica.py tests/test_circuits_ci4_dinamica_real.py` | 84 pasan (21 con PSpice), 0 saltadas, exit 0 |
| `pytest tests/test_circuits_ci5_variantes.py` | pasa, exit 0 |
| `python mutar.py din` / `python mutar.py trad` (guion fuera del repositorio) | 0/18 y 0/8 vivas (ver §6) |
| `pytest -n 0 tests/test_circuits_ci5_traduccion_real.py -k Q-TYPE-pspice` con la mutación de `TYPE` | falla (la detecta) |
| `pytest -n 0 tests/test_circuits_ci4_rendimiento.py -m perf` con `QT_QPA_PLATFORM=windows` | las 2 de pantalla real **fallan** (37,5 y 42,5 ms) |
| `python tests/circuits_matriz_logica.py --write` | escribe `CIRCUITS_MATRIX.md` (8 filas cambian) |
| `pytest -q -n 4 tests -k "circuit or spice or small_signal or ac_ or schematic or canvas" -m "not external and not perf"` | **incompleta**: primera vez cortada al 54 % (exit 4, sin resumen); segunda, una prueba se quedó colgada al 94 % más de 23 min y se paró a mano. Hasta ahí: **2 fallos y 2 errores sin identificar** (`-q` no los nombra); el resto, puntos. `test_circuits_matriz_trazable.py` va en esta tanda: **sin resultado**. |

**El usuario pidió fusionar a `main` sin CI.** La batería amplia no está verde: hay 2 fallos y 2 errores
sin identificar, sin saber si son anteriores a este cambio.

## 8. Lo que no se ha probado o no se ha hecho

* **Transitorio** con las cargas no lineales de la tarjeta: no hecho; la parte dinámica solo entra
  en el AC de pequeña señal (se avisa al importar).
* Parte dinámica de piezas del **editor** y de lo que se importa de una **`.lib`** (`LibItem` no la
  guarda); un `.param` cambiado **después** de importar no vuelve a evaluar la parte dinámica.
* `SUBS` distinto del de por defecto, XTF/PTF, capacidades de Meyer (TOX), XCJC < 1 con RB y CJ/CJSW
  con AD/AS/PD/PS: se **rechazan** con motivo, no se calculan.
* En los programas reales solo `.OP` y `.ac` a dos frecuencias; ni `.tran`, ni `.dc`, ni `.noise`.
* PSpice completo (no Lite), Word distinto de 16 en Windows, otras GPU y pantallas.
* §7.12: el presupuesto de pintado **no se cumple** (§5) y no hay optimización.
* Las mutaciones son a mano y en número finito (§6): una mutación detectada prueba que esa prueba la
  ve, no que no haya otros defectos.
* **CI de GitHub no consultada**; todo lo de este documento es local en la máquina del usuario.
* CI-4 no se cierra formalmente: falta §21.3 (b).
