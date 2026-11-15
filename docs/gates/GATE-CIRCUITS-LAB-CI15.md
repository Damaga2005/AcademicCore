# Gate — Circuitos, CI-15 «Persistencia e informes» (2026-11-15)

**Estado: CI-15 hecha en su alcance, con los huecos de la primera versión de este gate cerrados (§5.1); no se declara «completa» ni «certificada»: falta la CI de GitHub, hay cinco filas «parcial» y nueve «previo» sin reauditar (ver §5 y la matriz).**
Local, Linux, Python 3.13.18, Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`, PySide6 6.12.0), ngspice 42 y scikit-rf 2.2.0 instalados
solo para las pruebas. **No es CI**: la CI de GitHub no se ha ejecutado. Spec: `CIRCUITS_LAB.md` §18 y §19.1 (lo que toca a ficheros).
Inventario trazable con el estado de cada punto: `docs/labs/CIRCUITS_CI15_MATRIX.md` (61 filas: hecho 45, parcial 5, no hecho 0, previo 9, n/a 2).

Esta versión del gate recoge **dos pasadas**: la primera (commit `7fa0316`) dejó abiertos la sincronización de proyectos, la etiqueta de laboratorio, los adjuntos del proyecto, la
verificación al abrir, «Método» en la interfaz, `engcalc/6.0` y la auditoría de los importadores previos; la segunda (esta) los cierra en el alcance que dice cada fila.

## 1. Qué había y qué se ha hecho

Antes (revisado al empezar): versionado y comparación de versiones, informe `md`/`html`/`latex`/DOCX/PDF, BOM y formas de onda en CSV,
importadores SPICE/KiCad/LTspice/Falstad, biblioteca de componentes y de bloques por proyecto, `circuits/1` como formato de dominio
(`SchematicDoc`, sin ruta de usuario para guardarlo o abrirlo) y copia de seguridad SQLite del repositorio. **No había**: Touchstone, `.raw`,
guardar/abrir `circuits/1` ni proyectos como fichero, duplicar/renombrar/mover, recuperación de borrados, resultados con digest y su
verificación, ni informe con convenciones, método, sellos o esquema.

Hecho en esta fase (ficheros nuevos salvo indicación):

| Pieza | Dónde |
|---|---|
| Touchstone `.s1p/.s2p/.sNp` (v1.x y subconjunto de v2.0), `Decimal` exacto, RI exacto, MA/DB a 20 cifras | `domain/circuits/circuits/touchstone.py` |
| `.raw` de ngspice, ASCII y binario, real y complejo, varios gráficos | `domain/circuits/circuits/importa_raw.py` |
| Reglas comunes de fichero: JSON canónico y digest, límites, versionado de formato (`migra`), nombres de fichero seguros | `domain/circuits/circuits/formato.py` |
| Proyecto como fichero `circuits-project/1` con huella, validación previa y límites | `domain/circuits/circuits/proyecto_bundle.py` |
| Exportar ejercicios B.2 (la otra mitad de `importa_json`) | `domain/circuits/exercises/exporta.py` |
| Duplicar, renombrar y mover circuitos y proyectos; autoguardado como instantánea; borrado recuperable; resultados con digest y su verificación | `application/circuits_persistence.py`, migración `030_circuit_results.sql`, `infrastructure/circuits.py` |
| `circuits/1` y proyecto: exportar/importar; Touchstone de un circuito y vista de uno importado; `.raw`; escritura atómica sin pisar | `application/circuits_archivos.py` |
| Menú «Archivo» (14 acciones), reloj de autoguardado (60 s), informe con convenciones/sellos/esquema, nombres de fichero sugeridos saneados | `ui/circuits_archivos.py`, `ui/circuits.py` |
| Informe de práctica: secciones Método, Convenciones y Sellos; esquema como imagen (HTML, PDF y DOCX) | `domain/circuits/circuits/salidas.py`, `application/circuits.py` |
| **2.ª pasada.** Sincronización de proyectos con **conflicto explícito**: tipo de recurso `circuit_project`, `sync_projects` (dominio puro), base común por recurso, copia de conflicto, resolución a mano | `domain/sync.py`, `application/sync.py`, `application/cloud_sync.py`, `application/circuits_archivos.py` |
| Etiqueta de laboratorio `circuits` en el proyecto y **adjuntos** (cuadernos, ejercicios resueltos, informes, bancos de medida) que viajan en `circuits-project/1` (migración 031) | `infrastructure/migrations/031_circuit_project_lab.sql`, `domain/circuits/circuits/proyecto_items.py`, `proyecto_bundle.py` |
| **Abrir un proyecto verifica** sus huellas (resultados reejecutados y adjuntos) y lo muestra; «Método» del informe tomado de la traza real; menú: adjuntar, adjuntos, conflictos | `application/circuits_persistence.py`, `application/circuits.py`, `ui/circuits.py`, `ui/circuits_archivos.py` |
| Auditoría de los importadores previos (SPICE, `.lib`, KiCad, LTspice, Falstad), tope de tamaño antes de leer y fin de línea en las exportaciones previas | `application/circuits_archivos.py` (`lee_fichero_acotado`), `ui/*` |

**Defectos previos corregidos al probar** (los cinco con prueba de regresión):

1. `SchematicDoc.from_json` lanzaba `KeyError`/`TypeError` sueltos ante un fichero con campos que faltan o de otro tipo (un `circuits/1`
   hostil rompía el importador con una excepción no controlada); ahora `EntradaInvalida` con mensaje seguro.
2. **Escribir el informe pisaba sin preguntar** cuando la extensión se completaba tras el diálogo (`informe` + filtro «*.html» →
   `informe.html` ya existente): el diálogo había confirmado otro nombre.
3. El informe **no incluía las notas del circuito** (están en la fila, no en el modelo): la sección «Notas» salía siempre vacía desde el servicio.
4. Las salidas de texto se escribían con `write_text` sin `newline`, que en Windows traduce `\n` a `\r\n` (§18.3 pide `\n`); corregido con `newline="\n"` (no verificado en Windows: aquí solo hay Linux).
5. Los diálogos «Exportar esquema…» y «Exportar salida» sugerían el nombre del circuito **tal cual** (`a/b`, `con`, `t:u*v`…); ahora pasan por `nombre_fichero_seguro`.

**Defecto propio hallado por la mutación sembrada y por la suite completa** (`test_circuits_ci15_robustez.py`): un exponente de 17 cifras en un par `MA` desbordaba
`Decimal` dentro de la trigonometría (`decimal.Overflow` sin controlar). Ahora toda cifra de Touchstone/`.raw` con más de 400 de exponente se rechaza.
**Defectos previos hallados en la 2.ª pasada** (todos con regresión; los cinco primeros de la 1.ª pasada están arriba):

6. `Decimal.normalize()` redondeaba a 28 cifras en la salida Touchstone RI: un valor con más cifras (el que sale de leer un fichero `MA`) no se escribía exacto. Hallado al contrastar los **19 ficheros medidos** de scikit-rf.
7. SPICE: `Q1 c b e` y `M1 d g s s` (sin nombre de modelo) lanzaban `IndexError` dentro de `_semi`; ahora entran con el aviso «sin modelo».
8. KiCad: un símbolo sin `(at …)` o con formas sin hijos lanzaba `TypeError` en `_xy`/`_hijos`; ahora `EntradaInvalida`.
9. **Cinco importadores de la interfaz leían el fichero entero sin tope** (`.lib`, KiCad, LTspice, Falstad, ejercicios B.2): ahora `lee_fichero_acotado` (tope antes de leer; el mensaje no lleva la ruta).
10. Fin de línea: las gráficas en texto (`.csv/.tex/.mat`), el cuaderno del tutor y la sesión `f8n-lab/1` se escribían sin `newline="\n"` (en Windows saldrían con `\r\n`; no se ha probado en Windows, solo que la llamada fija `newline`).
11. La **matriz de la 1.ª pasada decía «PDF de gráficas: no hecho»** y existe (`PlotWidget.a_pdf`, con prueba de la ola 30): era un error de inventario mío, corregido.
12. **La 3.ª pasada de la suite completa (con el código de la 2.ª pasada) dio 1 fallo propio**: `test_f8n_lab_valid::test_n110_dependency_direction` (regla «ningún motor importa `lab`»): `proyecto_items.py` importaba el cargador `f8n-lab/1`
    del laboratorio virtual. Corregido por **inversión de dependencia**: el lector del banco de medida lo inyecta la aplicación (`VALIDADORES_ADJUNTOS`) y **sin él el dominio rehúsa un banco** (falla cerrado; prueba y 4 mutaciones matadas).
13. Mientras se probaba la sincronización: tras un conflicto de proyectos, el estado de **todos** los recursos pasaba a «conflict» (comportamiento previo del módulo de nube); ahora, si los únicos conflictos son de proyectos, solo se marca el del proyecto.

La 1.ª pasada de la suite completa dio además **3 fallos que eran consecuencia directa de este cambio** (ver §6) y están corregidos: una anotación de tipo que
el módulo no veía (`test_architecture`), el contador de migraciones (29 → 30) y el documento generado `CIRCUITS_MATRIX.md` (regenerado: solo cambian los enlaces a pruebas).

## 2. Evidencia

- **601 pruebas nuevas** (599 en 11 ficheros `tests/test_circuits_ci15_*.py` + 2 en `test_circuits_ci13_importa.py`): Touchstone 248, sincronización 82, archivos 62,
  adjuntos 48, informe/UI 42, persistencia 34, `.raw` 28 (1 `external`), importadores previos 27, robustez 14, migración y copia de seguridad 12, cierre brusco 2.
- **Oráculos independientes**
  - Touchstone: **scikit-rf 2.2.0** lee lo que escribo (1–5 puertas × RI/MA/DB × Hz/MHz/GHz) y yo leo lo que escribe scikit-rf; el lector de
    `.s2p` de Señales (otro código) coincide; los S de un circuito pi RC coinciden con la cascada ABCD escrita en NumPy; ida y vuelta RI exacta.
  - `.raw`: los ficheros de `tests/fixtures/ci15_raw/` **los escribió ngspice 42** (`gen.cir` los regenera; una prueba `external` lo repite y
    compara); los valores del RC se comparan con `1/(1+jωRC)` y `1 − e^{−t/RC}`; ASCII y binario del mismo análisis coinciden.
  - Proyecto/migración: base **real previa** (`fixtures/ci_r_previo`, volcado de la base que escribió el código antiguo) abierta con el código
    actual: cada fila previa igual por SQL directo; bases cortadas en las migraciones 10, 22, 23, 26 y 29; copia de seguridad leída con otra
    conexión; ida y vuelta de un proyecto entre **dos bases distintas** reproduce los mismos bytes; `verifica_resultado` compara el digest con el de una
    ejecución hecha fuera del servicio.
  - **Touchstone con ficheros reales**: los **19 ficheros medidos** que trae scikit-rf (VNA, mwavepy, guías de onda WR, 1 a 3 puertas) se leen igual con mi lector y con `skrf.Network`
    (frecuencias, S y z0) y hacen ida y vuelta por mi escritor en RI (exacta), MA y DB (0 no tiene dB: se rehúsa).
  - **Sincronización**: la tabla de verdad del resolutor se **enumera entera** (3 digests locales × 3 remotos × 4 bases: 36 casos) contra una tabla escrita aparte; dos bases reales
    con `exportar_proyecto` comparado byte a byte; una **simulación sembrada** (5 semillas × 60 pasos de editar y sincronizar en orden aleatorio) comparada con un **modelo independiente**
    que trabaja con el valor de R2 leído por SQL (no con digests) y comprueba que una sincronización solo deja de tener una versión si era la base; por la nube en memoria
    (`CloudSyncService` + `MemoryCloudTransport`) con estado por recurso.
- **Contraejemplos**: 400 mutaciones sembradas por importador (circuits/1, proyecto, Touchstone v1/v2 de 1–3 puertas, cinco `.raw`) donde
  solo se aceptan `EntradaInvalida`/`ValueError`; cada carácter alterado de un proyecto se detecta por la huella; ficheros firmados pero
  incoherentes (21 casos); límites (tamaño, cantidad, profundidad, exponentes, nombres); escritura que falla a mitad (original intacto, sin temporales);
  enlaces simbólicos; sobrescritura negada; importar no ejecuta ni toca el disco (cadenas `__import__`, `.include`, `.control`).
- **Mutación manual, 2.ª pasada** (guion en `scratchpad/mut2.py`, no versionado): **63 mutaciones** de una línea (más 4 de la inyección del lector, abajo) sobre `domain/sync.py`, `application/sync.py`, `cloud_sync.py`, `circuits_archivos.py`,
  `circuits_persistence.py`, `circuits.py` (servicio e infraestructura), `proyecto_items.py`, `proyecto_bundle.py`, la migración 031 y la interfaz. 1.ª pasada: **49 matadas y 14 vivas**; las 14 vivas
  señalaron pruebas que faltaban (base que no avanza tras `remote-wins`, elección desconocida al resolver, reemplazo que no borra versiones, reemplazo de un proyecto inexistente, nombre del recurso
  que no casa, base64 no canónico, claves de más, remoto rechazado guardado como estado, proyecto no exportable omitido en silencio, copia de conflicto repetida, «Método» sin su motivo ni su sello);
  con las pruebas añadidas las 14 se **matan**; las 4 de la inyección del lector del banco de medida (§1, defecto 12) también: **67 en total, todas matadas**. Además, 9 mutaciones del tope de tamaño (8 matadas, **1 viva equivalente**: quitar la comprobación con `stat` no cambia nada observable
  porque la lectura acotada ya rehúsa lo grande), 4 de los arreglos de importadores previos (4 matadas) y 3 de `newline` (3 matadas). Una de las mutaciones del tope (la de `.lib`) se «mató» por **tiempo
  agotado** (abría un diálogo modal), no por una aserción.
- **Mutación manual** de código nuevo (1.ª pasada) (cambios de una línea y repetición de las pruebas de la fase; guion en `scratchpad/mut.py`, no versionado): **104 mutaciones**
  definidas sobre `touchstone`, `importa_raw`, `formato`, `proyecto_bundle`, `circuits_persistence`, `circuits_archivos` (servicio y UI), `infrastructure/circuits`, `salidas`,
  `application/circuits`, `ui/circuits`, `exporta` y `schematic`. 1.ª pasada: 86 matadas, 17 vivas, 1 no aplicable (el texto del mutante no casaba; repetido a mano:
  **matada**). Tras añadir pruebas, 16 de las 17 vivas **matadas** (varias vivas lo eran porque sus pruebas no estaban en el conjunto lanzado) y **1 viva equivalente**: la
  guarda «el proyecto ya existe» de `importar_proyecto` está duplicada por la del repositorio (mismo mensaje y mismo efecto; quitar una sola no cambia lo observable).
  Total: 103 matadas, 1 viva equivalente. Las mutaciones no cubren la interfaz más allá de las 6 de `ui/`.
- `ruff --select F` limpio en los ficheros nuevos (el repositorio no tiene configuración de ruff ni mypy).

## 3. Contenido de §18 contra el spec (resumen; el detalle está en la matriz)

Hecho y probado: `circuits/1` (exportar/importar con jerarquía de bloques, posiciones y notas), proyecto completo como fichero con huella (con adjuntos), etiqueta de laboratorio,
Touchstone (incluidos ficheros medidos reales), `.raw`, ejercicios B.2 en los dos sentidos, duplicar/renombrar/mover/borrar recuperable, instantáneas automáticas, resultados con digest
y verificación **al abrir el proyecto**, informe con convenciones/método/sellos/esquema, migraciones 030 y 031 aditivas, copia de seguridad y restauración con resultados reproducibles,
**sincronización de proyectos con conflicto explícito** y su resolución a mano.

## 4. Lo que no se ha probado y los límites de lo probado

- **Touchstone**: ficheros de instrumento reales solo los **19 de scikit-rf** (no de otras marcas ni con datos de ruido); `Y/Z/H/G` se conservan **sin convertir ni
  normalizar** (la convención de v1.0 y v1.1 no se ha contrastado); datos de ruido sin interpretar; referencias complejas no existen; v2 solo
  «Full/Lower/Upper» y sin `[Mixed-Mode Order]`.
- **`.raw`**: solo ngspice 42 y un RC (OP, AC, TRAN); no hay ruido, DC sweep ni ngspice 47; LTspice se **rechaza** (UTF-16, `float32`).
- **Migración de formato**: solo existe el `schema` 1 de cada formato; el camino «menor → migrar con copia previa» está probado con **registros sintéticos**,
  no con un fichero antiguo real, y la interfaz no guarda esa copia previa.
- **Configuración regional**: el entorno solo tiene `C`/`C.utf8`; se comprueba que no sale coma decimal, no que bajo `es_ES` salga igual.
- **Base real**: la «base real previa» es el volcado del código antiguo con datos de prueba, no la base de una persona; no se ha probado una base con datos de
  la versión 029 de otro equipo.
- **Interfaz**: Qt sin pantalla (no se ve el aspecto ni el foco); los diálogos de archivo se prueban con la ruta ya elegida; la accesibilidad del menú se limita
  a nombres accesibles.
- **Autoguardado y cierre inesperado**: cada edición ya se escribía en la base al momento; lo nuevo es el historial automático. Se probó la muerte del **proceso**
  (`os._exit` a mitad de transacción y SIGKILL en pleno bucle de escritura), no un corte de energía ni un fallo del disco.
- **Rendimiento**: no se ha medido nada de esta fase (exportar/importar proyectos grandes, `.raw` de millones de puntos): solo hay topes que rechazan lo enorme.
- **Sincronización**: dos equipos simulados en un mismo proceso con `MemoryCloudTransport` y tiempos inyectados; **no** se ha probado el transporte de OneDrive, la concurrencia entre procesos ni relojes
  reales. Los **borrados no se propagan** (sin tumbas: un borrado local nunca borra el proyecto del otro equipo). El motor F13 limita cada recurso a 256 KiB: el proyecto va comprimido (zlib+base64) y uno
  que aun así no cabe se **omite con motivo y estado `error`**, no en silencio. Sin base común conocida un conflicto puede ser **falso** (conservador: nunca pierde una versión). Un equipo con la versión
  anterior del programa rechaza todo el snapshot por «tipo de recurso desconocido» (falla cerrado). Las copias de conflicto no viajan y no se borran solas. No hay una pantalla general de sincronización en la
  aplicación: solo el menú «Conflictos de sincronización…» del laboratorio.
- **Abrir verifica**: reejecuta de forma síncrona cada resultado guardado al **cambiar** de proyecto; el tiempo con muchos resultados no se ha medido.
- **Adjuntos**: son **copias** (editar el original no actualiza la copia); el sha prueba que no han cambiado, no que sean los originales; la interfaz los adjunta desde fichero (los de la base, por la API).
- **Importadores previos**: de SPICE, `.lib`, KiCad, LTspice y Falstad se ha auditado la **robustez** ante ficheros dañados (400 variantes sembradas y borrado sistemático), no la corrección de lo importado
  (la de cada importador es la de sus olas). SPICE `.out`, CSV, versionado y comparación, nombres de tabla: **previo, no reauditado**.
- La CI de GitHub; Windows y macOS.

## 5. Lo que sigue abierto (CI-15 **no** se declara cerrada)

### 5.1 Cerrado en la 2.ª pasada (era el §5 de la primera versión)

| Hueco de la 1.ª versión | Estado ahora |
|---|---|
| Sincronización de proyectos (§18.5) | **hecho en su alcance** (matriz 5.2, 5.3, 5.6, 5.7): recurso `circuit_project`, conflicto explícito, base común, copia de conflicto, resolución; con los límites de §4 |
| Etiqueta de laboratorio `circuits` | **hecho** (matriz 1.2; migración 031) |
| Cuadernos, ejercicios, informes y bancos de medida dentro del proyecto | **hecho como adjuntos** (matriz 1.6, 1.7, 1.9, 1.10, 1.19): copias validadas e íntegras que viajan en el proyecto |
| Verificación automática al abrir | **hecho** (matriz 1.18) |
| `engcalc/6.0` | **hecho en su sentido real** (matriz 3.4): es la etiqueta de motor de cada cálculo (hoy `engcalc/6.2`), se lee y viaja intacta; no había ningún fichero con ese nombre |
| «Método» en el informe de la interfaz | **hecho** (matriz 2.14, parcial: pasos y resultados siguen sin rellenarse) |
| Importadores previos sin auditar | **auditada su robustez**; corregidos 3 defectos y el tope de tamaño (matriz 2.2, 2.10, 6.1) |

### 5.2 Sigue abierto

1. **La CI de GitHub no se ha ejecutado**; Windows y macOS sin probar; configuración regional `es_ES` sin probar (solo hay `C`).
2. **Migración de formato con copia previa** (matriz 3.3): solo existe el `schema` 1; el camino «menor → migrar» está probado con registros sintéticos. Como importar **no modifica** el fichero de origen, el original
   hace de copia; no se ha probado con un fichero antiguo real porque no existe.
3. **Informe** (matriz 2.13, 2.14): el esquema como imagen no va en Markdown ni en LaTeX (allí va la netlist); la interfaz no rellena «pasos» ni «resultados».
4. **Previo, no reauditado** (9 filas): SPICE `.out`, CSV, versionado ligero y comparación, PNG/SVG de esquemas (incluida la exportación «por paso») y de gráficas (incluido el PDF), nombres de tabla distintos de los del spec.
5. **Sincronización**: borrados sin propagar; OneDrive y concurrencia entre procesos sin probar; falsos conflictos posibles sin base común (ver §4).
6. **Touchstone**: sin ficheros de otras marcas ni de ruido; Y/Z/H/G sin convertir. **`.raw`**: solo ngspice 42.
7. **Nombres de tabla del spec**: `circuit_version`/`circuit_result`/`exercise_attempt_circuit` son en el código `circuit_versions`/`circuit_results`/`circuit_exercise_attempts`; se documenta, no se renombra.

## 6. Comandos y resultados (local, no CI)

```text
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```

- **1.ª pasada** (con el código de la fase, antes de corregir lo que rompió): **3 fallos**, 21 610 pasan, 83 saltadas, 1 xfail (59 min 42 s). Los tres eran consecuencia directa de esta fase y están corregidos:
  `test_architecture::test_toda_anotacion_nombra_algo_que_el_modulo_ve` (una anotación `"T.RedTouchstone"` que el módulo no veía), `test_migration::test_real_migration_files_split_cleanly`
  (esperaba 29 migraciones) y `test_circuits_matriz_trazable::test_el_documento_generado_esta_al_dia` (`CIRCUITS_MATRIX.md` regenerado con `tests/circuits_matriz_logica.py --write`: solo cambian enlaces a pruebas).
- **2.ª pasada de la 1.ª versión del gate** (commit `7fa0316`): 0 fallos, 21 620 pasan, 83 saltadas, 1 xfail (1 h 01 min).
- **3.ª pasada** (código de la 2.ª pasada de trabajo, antes de corregir el fallo de arquitectura): **1 fallo**, 21 862 pasan, 83 saltadas, 1 xfail (1 h 15 min): `test_f8n_lab_valid::test_n110_dependency_direction`, causado por
  `proyecto_items.py` importando el cargador del laboratorio virtual; corregido por inversión de dependencia (ver §1, defecto 12).
- **4.ª pasada (estado final de código, pruebas y documentación)**: **0 fallos, 21 864 pasan, 83 saltadas, 1 xfail** (1 h 14 min 41 s). Las 83 saltadas son las de siempre (dependencias o plataforma; no se ha comprobado una a una cuáles son de Circuitos).
  Después de esa pasada solo se anotó este resultado en el gate (texto).
- **Excluidas del comando**: `slow`, `perf` y `external`. La única prueba `external` de esta fase (`test_los_ficheros_guardados_son_los_que_escribe_ngspice_hoy`, regenera los `.raw` con ngspice 42 y los compara) se ejecutó **aparte y pasó** (1 passed, de nuevo tras la 4.ª pasada). No se ejecutaron
  `slow`, `perf` ni el resto de `external` (LibreOffice, Word, ngspice de otras fases).
- **Fase**: `tests/test_circuits_ci15_*.py` + `test_circuits_ci13_importa.py`: **601 pruebas nuevas** (600 en el comando + 1 `external`); ejecutadas aparte tras la 4.ª pasada: 612 pasan (incluyen las 12 previas de `test_circuits_ci13_importa.py`).
- `ruff check --select F` sobre los ficheros nuevos y sus pruebas: «All checks passed!» (en los ficheros previos tocados quedan 5 avisos que **ya estaban**: imports sin usar en `spice.py` y variables sin usar en `plot.py`; no se han tocado).

## 7. Cómo reproducirlo

```text
pip install -r requirements-dev.txt scikit-rf          # scikit-rf solo para las pruebas de Touchstone (sin él se saltan; el gate las cuenta)
apt-get install ngspice                                 # solo para la prueba `external` de los `.raw`
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci15_*.py tests/test_circuits_ci13_importa.py -q -n 4
```

Sin `scikit-rf` (medido simulando que `skrf` no se puede importar) las 248 pruebas de Touchstone se reparten así: 109 pasan, 67 se **saltan** y las 72 de los ficheros reales **ni se recogen** (la lista de
ficheros sale del paquete): sin ese oráculo la evidencia de Touchstone es la de ida y vuelta, el lector de Señales y la cascada ABCD.
