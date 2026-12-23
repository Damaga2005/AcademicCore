# Gate — Circuitos, CI-15 «Persistencia e informes» (2026-11-15)

**Estado: CI-15 hecha en su alcance, con los huecos de las dos primeras versiones de este gate cerrados salvo lo que no se puede probar aquí (§5); no se declara «completa» ni «certificada»: falta la CI de GitHub, Windows y macOS, OneDrive y ficheros reales de otras marcas. **Cierre con desviaciones (2026-12-15): cerrada en su alcance con esas desviaciones (verificación solo local; CI de GitHub no ejecutada por instrucción expresa)**, y ninguna fila «parcial» desde el 2026-11-27 (la 2.10, LTspice/KiCad/Falstad, pasó a «hecho», §9, con dos pasadas más que corrigen cinco defectos, §10 y §11; la 2.2, SPICE, y la 2.7, exportación «por paso», el 2026-11-23, §6 y §7).**
Local, Linux, Python 3.13.18, Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`, PySide6 6.12.0), ngspice 42 y scikit-rf 2.2.0 instalados
solo para las pruebas. **No es CI**: la CI de GitHub no se ha ejecutado. Spec: `CIRCUITS_LAB.md` §18 y §19.1 (lo que toca a ficheros).
Inventario trazable con el estado de cada punto: `docs/labs/CIRCUITS_CI15_MATRIX.md` (64 filas: hecho 63, parcial 0, no hecho 0, previo 0, n/a 1; actualizado el 2026-11-27: la 5.5 se reauditó, no se guardaba nada y se implementó (migración 032); la 2.10 pasó a «hecho», §9).

Esta versión del gate recoge **tres pasadas**: la primera (commit `7fa0316`) dejó abiertos la sincronización de proyectos, la etiqueta de laboratorio, los adjuntos del proyecto, la
verificación al abrir, «Método» en la interfaz, `engcalc/6.0` y la auditoría de los importadores previos; la segunda (commit `cd36237`) los cierra en el alcance que dice cada fila;
la tercera (esta) cierra lo que la segunda dejó declarado como hueco: propagación de borrados, concurrencia entre procesos, conversión Y/Z/H/G de Touchstone, pasos y resultados del informe
y su imagen en Markdown/LaTeX, es_ES, la migración con copia previa y la **reauditoría de las nueve filas «previo»**.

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
| **3.ª pasada.** **Borrados de proyectos que se propagan** (tombstone, «editar gana a borrar», base con identidad de versión), papelera recuperable y su menú | `domain/sync.py`, `application/sync.py`, `infrastructure/circuits.py` (`delete_project_cascade`), `infrastructure/sync_store.py`, `ui/circuits_archivos.py` |
| Lectura **coherente** al exportar un proyecto (una transacción de lectura) y `save_version` atómico (concurrencia entre procesos) | `infrastructure/circuits.py`, `application/circuits_archivos.py` |
| Touchstone: `a_parametros_s` (Y/Z de N puertas, H/G de 2 → S con `R` por puerta) y `cambia_normalizacion` (v1.x normalizado, v2 real); `RedTouchstone.normalizada` | `domain/circuits/circuits/touchstone.py` |
| Informe: **pasos** y **resultados** de la resolución DC real, esquema en **Markdown** (`data:`) y **LaTeX** (`\includegraphics` + PNG junto al `.tex`), símbolos Unicode declarados para `pdflatex` | `application/circuits.py`, `domain/circuits/circuits/salidas.py`, `ui/circuits.py` |
| CSV: campos con `\r` entrecomillados y protección contra fórmulas de hoja de cálculo (`celda_segura`, reversible) | `domain/circuits/circuits/sim_csv.py`, `salidas.py`, `ui/plot.py` |
| Exportar el esquema a SVG/PNG en memoria y escritura atómica | `ui/schematic.py` |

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

**Defectos hallados en la 3.ª pasada** (cada uno con regresión; los de «previo» son del código anterior a esta fase):

14. Touchstone: un Z/Y/H/G de una **v2** (valores reales) se reescribía como **v1** (que los lee normalizados por `R`) sin convertir: el significado cambiaba por un factor `R`, igual que la `Rn` del ruido. Ahora `RedTouchstone.normalizada` y conversión al escribir; la huella no depende de la versión de origen.
15. **Previo — CSV de la lista de materiales**: un `\r` suelto no se entrecomillaba (partía la fila para cualquier lector RFC 4180) y los campos que empiezan por `= @ + -` se evaluarían como fórmula en una hoja de cálculo.
    Lo mismo en el CSV de la traza y en el de las gráficas (nombres de nudo y de curva libres).
16. **Previo — LaTeX**: un informe con «✔» (el sello del segundo camino), «Ω», «≈» o letras griegas **no compilaba** con `pdflatex` (comprobado con TeX Live). Se declaran 28 símbolos en el preámbulo.
17. **Previo — exportar el esquema a SVG** a una carpeta inexistente «salía bien» sin crear nada y la interfaz decía «Guardado en…». Ahora se genera en memoria y se escribe atómico (sin enlaces simbólicos, sin pisar a medias).
18. **Previo — versionado**: `snapshot_circuit` leía las notas del modelo (siempre vacías): **restaurar una versión borraba las notas actuales**, y comparar versiones no veía las notas. Las versiones **ya guardadas** tienen las notas vacías y no se pueden reconstruir:
    para ellas la comparación no avisa de cambios de notas y restaurarlas **conserva** las notas actuales (así lo exige la prueba previa `test_versiones_y_calculos_previos`, que encontró la suite completa).
19. **Previo — concurrencia entre procesos**: `exportar_proyecto` hacía varias consultas sueltas y veía una **mezcla** (hasta un proyecto sin circuitos) si otro proceso reemplazaba el proyecto entre medias, y la sincronización lo habría publicado; `save_version` leía `MAX+1` y escribía sin bloqueo (dos procesos calculaban el mismo número y uno fallaba).
    Cada uno se reproduce con procesos reales (`spawn`) y falla sin el arreglo (3 de 3 ejecuciones el de la lectura; 1 de 1 el de las versiones).
20. Sincronización, al fuzzear los borrados: (a) el hash del contenido no distingue «sin cambios» de «borrado y recuperado idéntico»: los dos equipos se daban la razón en bucle y no convergían → la base común guarda **digest + versión** (`identidad`);
    (b) elegir «quedarme con lo mío» en un conflicto no se publicaba como cambio y el otro equipo volvía a imponer lo suyo → versión nueva; (c) una edición que se impone a un borrado remoto → versión nueva; (d) resolver «remoto» con el proyecto local ya borrado fallaba.
    Se descartó fijar la base al subir (evitaría falsos conflictos, pero un equipo adoptaría en silencio la versión del otro y perdería la suya).

La 1.ª pasada de la suite completa dio además **3 fallos que eran consecuencia directa de este cambio** (ver §6) y están corregidos: una anotación de tipo que
el módulo no veía (`test_architecture`), el contador de migraciones (29 → 30) y el documento generado `CIRCUITS_MATRIX.md` (regenerado: solo cambian los enlaces a pruebas).

## 2. Evidencia

- **1 331 pruebas nuevas en la fase** (1 329 en 17 ficheros `tests/test_circuits_ci15_*.py` + 2 en `test_circuits_ci13_importa.py`; 601 en las dos primeras pasadas y 730 en la tercera): Touchstone 248 + Y/Z/H/G 349 (27 saltadas por diseño) + ejemplos de la especificación 93 (9 saltadas),
  sincronización 82 + borrados 63, importadores previos 27, reauditorías de «previo» 157 + 52, archivos 62, informe/UI 55, adjuntos 48, persistencia 34, `.raw` 28 (1 `external`), robustez 14, migración y copia de seguridad 12, concurrencia entre procesos 3, cierre brusco 2.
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
- **3.ª pasada, oráculos nuevos**: Touchstone Y/Z/H/G contra `skrf.network.z2s/y2s/h2s/g2s` (error ≤ 3.5e-16 con hasta 5 puertas y `R` distinta por puerta), los ejemplos 5–14, 17 y 18 de la **especificación Touchstone 2.0**
  (el 17 es el 19 con la línea que le falta; el 9 y el 10 son la misma red normalizada y real) y los 19 ficheros medidos pasados a Z/Y/H/G por `skrf` y vueltos a S; importador SPICE contra **ngspice 42** con el texto original;
  `.out` de ngspice (AC contra `1/(1+jωRC)`, barrido DC contra el divisor); Pillow y `xml.etree` para PNG/SVG; `pypdf`; `pdflatex` (TeX Live) para el LaTeX; el módulo `csv` de la biblioteca estándar;
  un modelo en Python puro del versionado con tope; un diff de firmas de pieza para la comparación; procesos reales (`multiprocessing`, `spawn`) para la concurrencia; un subproceso con `LC_ALL=es_ES.UTF-8` contra `C.UTF-8`
  (15 salidas idénticas; la prueba **falla** si se cambia el formateador de Touchstone por uno sensible a la configuración regional); y para los borrados una tabla de verdad enumerada y 90 semillas × 40 pasos de dos equipos.
- **3.ª pasada, mutación**: **11 de la protección del CSV (11 matadas**: disparadores, `+`/`-` y números, inversa, `\\r`, `celda_segura` en la lista de materiales y en las gráficas; de la primera tanda dos no eran válidas —una daba error de sintaxis y otra no casaba— y se rehicieron) y **19 de la conversión Touchstone (19 matadas)**: factores de cada parámetro, signo de `H→Z`, orden de `G`, `√(Z0i·Z0j)`, versión al escribir, bandera al leer, umbral de singularidad…
  La lectura coherente: quitando la transacción de lectura la prueba de procesos falla 3 de 3 veces; sin `BEGIN IMMEDIATE` la de versiones falla. Los guiones están en el scratchpad (no versionados).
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
- `ruff --select F` limpio en los ficheros nuevos y tocados (el repositorio no tiene configuración de ruff ni mypy).

## 3. Contenido de §18 contra el spec (resumen; el detalle está en la matriz)

Hecho y probado: `circuits/1` (exportar/importar con jerarquía de bloques, posiciones y notas), proyecto completo como fichero con huella (con adjuntos), etiqueta de laboratorio,
Touchstone (incluidos ficheros medidos reales), `.raw`, ejercicios B.2 en los dos sentidos, duplicar/renombrar/mover/borrar recuperable, instantáneas automáticas, resultados con digest
y verificación **al abrir el proyecto**, informe con convenciones/método/sellos/esquema, migraciones 030 y 031 aditivas, copia de seguridad y restauración con resultados reproducibles,
**sincronización de proyectos con conflicto explícito**, su resolución a mano, **la propagación de los borrados con papelera** y la lectura coherente entre procesos; Touchstone Y/Z/H/G con normalización
por versión y conversión a S; informe con pasos y resultados reales y el esquema también en Markdown y LaTeX (compilado con `pdflatex`).

## 4. Lo que no se ha probado y los límites de lo probado

- **Touchstone**: ficheros de instrumento reales solo los **19 de scikit-rf** (no de otras marcas; con ruido solo los 2 ejemplos de la especificación); Y/Z/H/G se leen, se convierten a S (`a_parametros_s`) y se reescriben
  en las dos versiones, pero **solo contra `skrf`, los ejemplos de la especificación y datos generados**, no contra ficheros Y/Z/H/G de un instrumento; H y G solo de 2 puertas; `R` real por puerta (no complejas);
  v2 solo «Full/Lower/Upper» y **sin** `[Mixed-Mode Order]` (se rehúsa); los ejemplos 19 y 20 de la propia especificación (v2, 2 puertas, sin `[Two-Port Data Order]`) se rehúsan **a propósito**.
  7 de los 19 ficheros medidos no se pueden expresar en Y/Z/H/G (referencias ideales: matrices singulares) y se saltan.
- **`.raw`**: solo ngspice 42 y un RC (OP, AC, TRAN); no hay ruido, DC sweep ni ngspice 47; LTspice se **rechaza** (UTF-16, `float32`).
- **Migración de formato**: solo existe el `schema` 1 de cada formato; el camino «menor → migrar» se prueba con un **`schema` 2 sintético** y comprueba que el fichero de origen queda igual (bytes y fecha). La aplicación
  no guarda ficheros `circuits/1` en el sitio, así que no hay copia que hacer; si algún día lo hace, hará falta.
- **Configuración regional**: se prueba `es_ES.UTF-8` (instalada con `locale-gen` para las pruebas; la prueba se **salta** si no existe) y Qt con `QLocale("es_ES")`; no otras (`de_DE`, `fr_FR`, `ar`…).
- **Base real**: la «base real previa» es el volcado del código antiguo con datos de prueba, no la base de una persona; no se ha probado una base con datos de
  la versión 029 de otro equipo.
- **Interfaz**: Qt sin pantalla (no se ve el aspecto ni el foco); los diálogos de archivo se prueban con la ruta ya elegida; la accesibilidad del menú se limita
  a nombres accesibles.
- **Autoguardado y cierre inesperado**: cada edición ya se escribía en la base al momento; lo nuevo es el historial automático. Se probó la muerte del **proceso**
  (`os._exit` a mitad de transacción y SIGKILL en pleno bucle de escritura), no un corte de energía ni un fallo del disco.
- **Rendimiento**: no se ha medido nada de esta fase (exportar/importar proyectos grandes, `.raw` de millones de puntos): solo hay topes que rechazan lo enorme.
- **Concurrencia entre procesos**: SQLite en un **disco local** con procesos reales (4×25 escrituras, 4×25 versiones, 2 escritores y 2 lectores sobre un proyecto); no un sistema de ficheros en red ni OneDrive, ni más de 4 procesos, ni la caída de un proceso a mitad
  (cada escritura es una transacción; la muerte del proceso se probó aparte).
- **Sincronización**: dos equipos simulados en un mismo proceso con `MemoryCloudTransport` y tiempos inyectados; **no** se ha probado el transporte de OneDrive ni relojes reales. **Los borrados sí se propagan, con condiciones**: solo si el equipo que borra
  ya había sincronizado el proyecto (si no, el proyecto resucita: falla cerrado) y, al aplicarlos, el contenido va a una **papelera** de una versión por proyecto (si no se puede guardar, no se borra); si los dos cambiaron y uno borró, **gana la edición**. El motor F13
  limita cada recurso a 256 KiB: el proyecto va comprimido (zlib+base64) y uno que aun así no cabe se **omite con motivo y estado `error`**, no en silencio. Sin base común conocida un conflicto puede ser **falso** (decisión de diseño: nunca pierde una versión; ver §1, defecto 20).
  Un equipo con la versión anterior del programa rechaza todo el snapshot por «tipo de recurso desconocido» (falla cerrado). Las copias de conflicto no viajan y no se borran solas. No hay una pantalla general de sincronización en la
  aplicación: solo los menús «Conflictos de sincronización…» y «Recuperar proyecto borrado por la sincronización…» del laboratorio. La simulación sembrada (90 + 12 semillas) no es una prueba de que no exista ninguna secuencia que no converja.
- **Abrir verifica**: reejecuta de forma síncrona cada resultado guardado al **cambiar** de proyecto; el tiempo con muchos resultados no se ha medido.
- **Adjuntos**: son **copias** (editar el original no actualiza la copia); el sha prueba que no han cambiado, no que sean los originales; la interfaz los adjunta desde fichero (los de la base, por la API).
- **Informe**: «pasos» y «resultados» salen de la resolución DC exacta del circuito (lineal, sin reactivos), no del análisis que el usuario tenga abierto; en LaTeX el PNG del esquema es un **fichero aparte** junto al `.tex`
  (la compilación se comprobó con `pdflatex` de TeX Live instalado para la prueba; la prueba se salta si no existe); no se ha abierto el DOCX en Word.
- **Importadores previos**: SPICE: **robustez** (400 variantes sembradas y borrado sistemático) y **corrección** en 4 netlists lineales en DC contra ngspice 42 (semiconductores, `.subckt`, `.param` y `.model` no se contrastaron aquí);
  `.lib`, KiCad, LTspice y Falstad: **solo robustez** (la corrección de lo importado es la de sus olas). La exportación «por paso» de esquemas (SVG/PDF/GIF/MP4) **no** se ha reauditado.
- **CSV**: la protección contra fórmulas sigue la regla de OWASP (el primer carácter); no se ha abierto en Excel ni en LibreOffice.
- La CI de GitHub; Windows y macOS: el fin de línea se prueba con una **simulación** de la traducción de Windows (`os.linesep` + `_pyio`; 11 ficheros sin `\r`, y falla si se quita el `newline`), no ejecutando en Windows; rutas con letra de unidad, permisos y bloqueos de fichero de Windows no se han probado.

## 5. Lo que sigue abierto (CI-15 **no** se declara cerrada)

### 5.1 Cerrado en las pasadas 2.ª y 3.ª

| Hueco | Estado ahora |
|---|---|
| Sincronización de proyectos (§18.5) | **hecho** (matriz 5.2, 5.3, 5.6–5.10): recurso `circuit_project`, conflicto explícito, base común con identidad de versión, copia de conflicto, resolución, **borrados y papelera**, concurrencia entre procesos; con los límites de §4 |
| Etiqueta de laboratorio `circuits`; adjuntos; verificación al abrir; `engcalc/6.0` | **hecho** (matriz 1.2, 1.6–1.10, 1.18, 1.19, 3.4) |
| «Método», **pasos** y **resultados** del informe; esquema en Markdown y LaTeX | **hecho** (matriz 2.13, 2.14) |
| Touchstone Y/Z/H/G sin convertir ni normalizar | **hecho** (matriz 2.5), contra `skrf` y la especificación |
| Configuración regional `es_ES` sin probar | **hecho** (matriz 3.6), solo `es_ES` |
| Migración con copia previa | **hecho en su sentido** (matriz 3.3): el origen no se toca; sin `schema` 2 real |
| Nueve filas «previo» sin reauditar | **reauditadas ocho** (matriz 1.1, 1.11, 1.15, 2.3, 2.6, 2.8, 4.1, 4.3) con cuatro defectos previos hallados y corregidos (14–19 de §1); la novena, **2.7 (PNG/SVG de esquemas), queda «parcial»**: el esquema entero sí, la exportación «por paso» no |
| Importadores previos: corrección | **SPICE** contra ngspice (4 netlists; el 2026-11-23, prueba diferencial con 24 netlists generados en DC y AC, §6); `.lib` en robustez; KiCad/LTspice/Falstad contra las herramientas reales y forma cerrada aleatoria el 2026-11-27 (matriz 2.10 «hecho», §9) |

### 5.2 Sigue abierto

1. **La CI de GitHub no se ha ejecutado**; Windows y macOS sin probar.
2. **Sincronización**: OneDrive y relojes reales sin probar; los falsos conflictos sin base común siguen siendo posibles (diseño); el borrado solo se propaga si el equipo que borra ya había sincronizado el proyecto.
3. **Touchstone**: desde el 2026-11-28 (§15) contrastado con 13 ficheros reales de otras marcas (Johanson, medidas de un VNA HP 8720C, HFSS/Ansys) contra scikit-rf; siguen **sin** ficheros reales en Y/Z/H/G y sin modo mixto. **`.raw`**: ngspice 42 y, desde el 2026-11-28, **LTspice** binario (contrastado con 9 ficheros reales, §15); el ASCII de LTspice sin fichero real.
4. **Filas «parcial»**: ninguna desde el 2026-11-27 (la 2.10, §9; la de SPICE y la de la exportación «por paso», el 2026-11-23, §6 y §7). Lo que la 2.10 deja sin probar está en §9.
5. **Nombres de tabla del spec**: `circuit_version`/`circuit_result`/`exercise_attempt_circuit` son en el código `circuit_versions`/`circuit_results`/`circuit_exercise_attempts`; se documenta y se prueba la estructura, no se renombra.

## 6. Comandos y resultados (local, no CI)

```text
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```

Historial de pasadas de la suite completa (las tres primeras, de las pasadas 1.ª y 2.ª del trabajo; luego la 3.ª):

- Pasadas 1.ª–4.ª (código de las dos primeras entregas, commits `7fa0316` y `cd36237`): 3 fallos propios corregidos → 0 fallos → 1 fallo de arquitectura (`test_n110_dependency_direction`, `proyecto_items.py` importaba el laboratorio virtual; corregido por inversión de dependencia) →
  **0 fallos, 21 864 pasan, 83 saltadas, 1 xfail** (1 h 14 min).
- **3.ª entrega, 1.ª pasada** (código casi final): **3 fallos, 22 547 pasan, 117 saltadas, 1 xfail** (1 h 06 min). Dos eran pruebas **previas** `test_circuits_ci4_cierre_ui::test_el_latex_compila[iec|ansi]` que antes **se saltaban** (no había `pdflatex`) y ahora, con `pdflatex`
  instalado pero sin `circuitikz`, fallaban: no era un defecto del código; instalado `texlive-pictures`/`texlive-latex-extra` **pasan** (2 passed). El tercero, `test_circuits_ci_r_proyecto_previo::test_versiones_y_calculos_previos`, **sí** era consecuencia de la corrección del versionado
  (las versiones antiguas tienen las notas vacías: ver §1, defecto 18) y se resolvió con la regla para versiones sin notas guardadas.
- **3.ª entrega, 2.ª pasada = estado final de código, pruebas y documentación**: **0 fallos, 22 553 pasan, 117 saltadas, 1 xfail**, en 1 h 07 min 35 s. Las 117 saltadas son dependencias o plataforma; no se ha comprobado una a una cuáles son de Circuitos, salvo las de esta fase (abajo).
  Después de esa pasada solo se anotó este resultado en el gate (texto).
- **Fase** (`tests/test_circuits_ci15_*.py` + `test_circuits_ci13_importa.py`): 1 343 recogidas (1 331 nuevas): **1 307 pasan y 36 se saltan** por diseño (las 27 de Touchstone Y/Z/H/G y las 9 de los ejemplos de la especificación que no son representables o no tienen sentido en ese
  formato; ver los `skip` de cada una), 8 de ellas `external` (ngspice 42 y `.raw`): ejecutadas **aparte y pasan** (`-m external`: 8 passed).
- **Excluidas del comando**: `slow`, `perf` y `external`. No se ejecutaron `slow`, `perf` ni el resto de `external` (LibreOffice, Word, ngspice de otras fases).
- **Entorno de esta pasada** (instalado solo para las pruebas): scikit-rf 2.2.0, Pillow 12, ngspice 42, TeX Live 2023 (`texlive-latex-base/recommended/extra/pictures`, `fonts-recommended`), configuración regional `es_ES.UTF-8`. Sin alguno, las pruebas que lo usan **se saltan** (no fallan) y la evidencia correspondiente no existe.
- `ruff check --select F` sobre los ficheros nuevos y los tocados de Circuitos: «All checks passed!»; los cinco avisos previos de `spice.py` y `plot.py` están corregidos (imports y variables sin usar, comprobado que nada los reexporta). El repositorio tiene otros 240 avisos de `ruff` de otros módulos que no se han tocado.

## 7. Cómo reproducirlo

```text
pip install -r requirements-dev.txt scikit-rf          # scikit-rf solo para las pruebas de Touchstone (sin él se saltan; el gate las cuenta)
apt-get install ngspice                                 # prueba `external` de los `.raw` y las de `.out`/SPICE contra ngspice
apt-get install texlive-latex-base texlive-latex-recommended texlive-fonts-recommended   # compilar el informe LaTeX (sin él, 2 pruebas se saltan)
sed -i 's/^# es_ES.UTF-8 UTF-8/es_ES.UTF-8 UTF-8/' /etc/locale.gen && locale-gen es_ES.UTF-8   # prueba de configuración regional (sin ella se salta)
pip install pillow                                       # decodificar el PNG del esquema (opcional: sin él esa prueba se salta)
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci15_*.py tests/test_circuits_ci13_importa.py -q -n 4
```

Sin `scikit-rf` (medido simulando que `skrf` no se puede importar) las 248 pruebas de Touchstone se reparten así: 109 pasan, 67 se **saltan** y las 72 de los ficheros reales **ni se recogen** (la lista de
ficheros sale del paquete): sin ese oráculo la evidencia de Touchstone es la de ida y vuelta, el lector de Señales y la cascada ABCD.

## 6. Actualización del 2026-11-23: fila 2.2 (SPICE) de «parcial» a «hecho»

Local, Linux, Python 3.13, ngspice 42 en el PATH. **No es CI.**

- Nuevo `tests/test_circuits_ci15_spice_diferencial.py`, una prueba diferencial. Genera 24 netlists lineales con semilla fija: árbol de resistencias, R, C, L, I, E, G, F y H, `.param` global y `.subckt` con `params:`. ngspice lee el texto original. El laboratorio lo importa con `parse_spice` y lo resuelve con `resolver_dc` (DC) o `solve_ac` (AC a 100 Hz y 12 kHz).
  - Se comparan todas las tensiones de nudo del nivel superior: 72 comparaciones.
  - El peor error es 4,8e-13 relativo al mayor nudo; la tolerancia es 1e-10.
  - Cuatro mutaciones del texto resuelto por el motor se detectan: polaridad de E, ganancia de F, `.param` global y `params:` de la instancia.
  - Al escribirla aparecieron dos defectos **de la prueba**, no del motor:
    - En el `.ac` de ngspice, una fuente sin `AC` vale 0, y el AC del motor toma la amplitud del valor DC. Ahora `I1` lleva los dos.
    - Una transconductancia de 1 mS con una resistencia de 1 kΩ hacía singular un nudo. ngspice lo rechazó con razón. Ahora los valores no se cancelan.
- Reejecutadas las pruebas previas contra ngspice que la matriz no citaba, en estos ficheros: `test_circuits_ci5_cierre_ngspice.py`, `test_circuits_ci4_param_modelo_ngspice.py`, `test_circuits_ci4_dinamica_real.py` y `test_circuits_ci15_previos2.py`.
  - Cubren `.param` con `.subckt` anidados, `K` en AC, `.MODEL` de D/Q/M/J en el OP no lineal y el AC de pequeña señal con capacidades.
  - Resultado: 241 recogidas, 198 pasan, 0 fallos y 43 saltadas. Las saltadas son 21 sin LTspice, 21 sin PSpice y 1 porque no está instalada la configuración `es_ES`.
- Comandos:
  - `python -m pytest -p no:cacheprovider -q tests/test_circuits_ci15_spice_diferencial.py tests/test_circuits_ci15_previos2.py -n 4`: 234 recogidas, 233 pasan, 1 saltada (`es_ES`).
  - La suite previa: `python -m pytest -p no:cacheprovider -q tests/test_circuits_ci5_cierre_ngspice.py tests/test_circuits_ci4_param_modelo_ngspice.py tests/test_circuits_ci4_dinamica_real.py tests/test_circuits_ci15_previos2.py -n 4`.
- **Sigue sin contrastar**:
  - el transitorio de lo importado;
  - `.include`/`.lib` por fichero;
  - fuentes `B`;
  - modelos fuera de B.6;
  - SPICE en general;
  - LTspice y PSpice, que no hay en este contenedor.

  Quedaban dos filas «parcial», 2.7 y 2.10; la 2.7 se cerró después (§7).

## 7. Actualización del 2026-11-23: fila 2.7 (exportación «por paso») de «parcial» a «hecho»

Local, Linux, Python 3.13, Qt sin pantalla, ffmpeg en el PATH. **No es CI.**

Se reauditó `ui/exporta_pasos.py` (SVG por paso, PDF, GIF y MP4) con una sonda contra destinos problemáticos. Aparecieron **tres defectos previos**:

1. SVG, PDF y GIF escribían **a través de un enlace simbólico** y pisaban el fichero al que apuntaba. El MP4 sustituía el enlace.
2. La serie `x_00.svg`, `x_01.svg`… **se pisaba sin confirmar**. El diálogo del sistema confirma `x.svg`, que nunca se escribe.
3. Un fallo a mitad del dibujo, sembrado en el último paso, dejaba un **PDF a medias** en lugar del anterior y una **serie SVG mezclada**, con dos pasos nuevos y uno viejo. El GIF ya quedaba intacto.

El arreglo:
- SVG, PDF y GIF se generan en memoria (`QBuffer`) y se escriben con `escribe_fichero`, que es atómico, no sigue enlaces y no pisa sin `sobrescribir=True`.
- Antes de dibujar, `comprueba_destinos` rehúsa:
  - una carpeta que no existe;
  - un enlace simbólico;
  - un destino que es una carpeta;
  - un fichero existente sin confirmación. Esto vale también para el MP4.
- La página pregunta (`confirma_sobrescribir`) cuando ya existe alguno de la serie. El fichero único que confirma el diálogo del sistema no se vuelve a preguntar.
- Si falla el `replace` final del MP4, ya no queda el temporal.

Pruebas:
- Nuevas en `tests/test_circuits_ci15_exporta_pasos_escritura.py`: 19, que pasan.
  - Con el código anterior fallan 17. Parte de esos fallos se deben solo al parámetro nuevo `sobrescribir`; los defectos en sí los mostró la sonda, sin ese parámetro.
  - Las 2 que pasan con el código anterior son las de lectores ajenos y «no pregunta sin motivo».
- `test_circuits_ci7_ola53_exporta_mp4.py::test_si_ya_habia_un_mp4_un_fallo_no_lo_rompe` pasa ahora `sobrescribir=True`. Así sigue probando el fallo de ffmpeg y no la comprobación de destino.
- Comando: `python -m pytest -p no:cacheprovider -q tests/test_circuits_ci15_exporta_pasos_escritura.py tests/test_circuits_ci7_ola51_exporta_pasos.py tests/test_circuits_ci7_ola53_exporta_mp4.py -n 4`: 76 pasan, 0 fallos.

**Límites que quedan:**
- Un fallo de **escritura** (disco lleno) a mitad de la serie SVG deja los ficheros ya escritos; cada uno está entero.
- Los `x_NN.svg` sobrantes de una exportación anterior más larga no se borran.
- Como root, los ficheros de solo lectura no se pueden probar aquí.
- No se ha probado en Windows.

## 8. Actualización del 2026-11-23: fila 2.10 (LTspice, KiCad y Falstad), sigue «parcial»

- **Nuevo** `tests/test_circuits_ci15_kicad_nodal.py`: 32 pruebas, que pasan.
  - Genera 30 esquemas KiCad con semilla, con el generador de la ola 46, que no comparte código con el importador. Llevan piezas en los cuatro giros y con espejo x/y, valores en notación de KiCad, redes por `label` y `global_label` y tierra por `power:GND`.
  - Cada esquema se importa, se resuelve con `solve_nonlinear_dc` y se compara con un análisis nodal **exacto** (`Fraction`) de la red que el generador quiso dibujar, a 1e-25 relativo.
  - Cubre conectividad, valores y resolución de principio a fin. La ola 46 solo compara la partición en redes.
  - Una mutación de etiqueta se detecta en 15 de 20 casos. Las 5 restantes son equivalentes: la rama no llevaba corriente.
- **Por qué no pasa a «hecho»:** en este contenedor se saltan las pruebas contra las herramientas reales.
  - 43 de KiCad, porque no hay `kicad-cli`. Instalar KiCad 7 con apt no se permitió en la sesión.
  - 11 de LTspice y 2 de Falstad, porque no hay corpus: están en repositorios fuera del alcance de la sesión.
  - Resultado de `python -m pytest -p no:cacheprovider -q tests/test_circuits_ci7_ola46_kicad.py tests/test_circuits_ci7_ola48_ltspice.py tests/test_circuits_ci7_ola49_falstad.py tests/test_circuits_ci15_previos.py -n 4`: 199 recogidas, 143 pasan, 0 fallos, 56 saltadas.
- Para reejecutarlas hace falta:
  - `kicad-cli` en el PATH;
  - `ACORE_LTSPICE_CORPUS`, con una copia local de spicelib y PyLTSpice, en los commits que cita la ola 48;
  - `ACORE_CIRCUITJS_CORPUS`, con una copia de `pfalstad/circuitjs1`.

## 9. Actualización del 2026-11-27: fila 2.10 (LTspice, KiCad y Falstad) de «parcial» a «hecho»

Local, **Windows 11, Python 3.12**, `kicad-cli` 7.0.11 (winget), corpus spicelib `d8f8ecce`, PyLTSpice `d187f88a` y circuitjs1 `8ac55f22`
(`ACORE_LTSPICE_CORPUS`, `ACORE_CIRCUITJS_CORPUS`). No es CI.

- **Lo que §8 no pudo ejecutar, ejecutado**: `py -3.12 -m pytest tests/test_circuits_ci7_ola46_kicad.py tests/test_circuits_ci7_ola48_ltspice.py
  tests/test_circuits_ci7_ola49_falstad.py tests/test_circuits_ci15_kicad_nodal.py` → **207 pasan, 0 saltadas, 0 fallos**.
- **KiCad jerárquico implementado** (`importa_kicad(texto, hojas=…)`): pin de hoja ↔ etiqueta jerárquica de la misma instancia, etiquetas
  locales por instancia, globales y alimentación en todo el esquema, referencia por la ruta de la instancia; recursión y profundidad > 8
  fallan cerrado. Sin `hojas=` se comporta como antes (falla cerrado con hojas). Las 83 pruebas de KiCad anteriores pasan sin cambios.
  `tests/test_circuits_ci15_kicad_jerarquico.py` (45):
  - 20 proyectos con semilla (raíz + dos ficheros de subhoja, uno en dos hojas) contra **`kicad-cli`**: particiones iguales;
  - los mismos, contra un **nodal exacto** con `Fraction` de la red aplanada a mano: a 1e-25;
  - las demos **`flat_hierarchy`** y **`complex_hierarchy`** de KiCad 7.0.11 contra `kicad-cli`, con `parcial=True`: 41 y 46 piezas, particiones iguales;
  - mutación del ámbito del pin de hoja (global en vez de por instancia): 40 de 43 fallan.
  - Hallado al generar: con pin `passive` (como escribe el generador de la ola 46), `kicad-cli` no hace red global un símbolo `(power)`; con
    `power_in` (el de las bibliotecas de KiCad) sí. El importador lo trata como red global en los dos casos: **diferencia declarada**, no corregida.
- **LTspice `.asc` y Falstad con forma cerrada aleatoria**: `tests/test_circuits_ci15_asc_falstad_nodal.py` (61): 30 `.asc` (las 6
  orientaciones admitidas) y 30 textos de Falstad (fuentes V e I, cuatro direcciones) contra MNA exacto a 1e-25. Mutaciones: un giro R90
  cambiado, 23 de 30 fallan; la fuente de Falstad al revés, 30 de 30.
- **CircuitJS ejecutado** por primera vez: los 30 circuitos de Falstad en `https://www.falstad.com/circuit/circuitjs.html` (bundle
  `circuitjs117/circuitjs-Be1vqlxU.js`, Last-Modified 22 Nov 2026) con `CircuitJS1.importCircuit` y `getNodeVoltage`; lo leído, con el
  SHA-256 de cada texto, en `tests/fixtures/circuitjs_ejecutado_2026-11-27.json`. `tests/test_circuits_ci15_circuitjs_ejecutado.py` (62):
  motor = CircuitJS y CircuitJS = MNA exacto, a 1e-9 relativo (CircuitJS en `double`; peor diferencia vista, ~1e-12).

**Lo que no demuestra**: CircuitJS es la versión publicada ese día, no el commit del corpus, y solo DC resistivo; LTspice no se ha ejecutado
aquí (sus `.net` del corpus y la forma cerrada); jerarquías de KiCad 6 (`symbol_instances`), buses y pines de hoja en más de un nivel sin
probar; la diferencia del pin no `power_in`. La CI de GitHub de este cambio está pendiente (PR #63).

## 10. Segunda pasada del 2026-11-27: lo que §9 dejaba sin demostrar

Mismo entorno que §9, más **LTspice 26.1.1** (winget `AnalogDevices.LTspice`) y CircuitJS **compilado del corpus**
(`ts/`, `npm install` + `npm run build`, commit `8ac55f22`, servido en `127.0.0.1:8765`). No es CI.

| Lo que §9 no demostraba | Ahora | Prueba |
|---|---|---|
| Símbolo `(power)` con pin no `power_in` | **Regla medida** con `kicad-cli` en 24 combinaciones: red global solo con pin `power_in` y (`(power)` u oculto), **con el nombre del pin**. El importador unía en las 24 y usaba el valor: **corregido** (`_pines_globales`). El generador de la ola 46 escribía `passive` en GND: corregido a `power_in` (como las bibliotecas de KiCad); sus 155 pruebas de KiCad pasan | `…kicad_jerarquico.py`: 24 contra la regla escrita aparte + 24 contra `kicad-cli` |
| Jerarquías de KiCad 6 | 20 proyectos en formato 6 (`symbol_instances`, `Sheet name`/`Sheet file`) contra `kicad-cli` y nodal exacto | ídem, modos `kicad6` y `kicad6-anidada` |
| Pines de hoja en más de un nivel | 20 proyectos con `sub_c` dentro de `sub_b` (KiCad 7 y 6); 19 de 20 con un pin de `sub_c` que sube a la raíz | ídem, modos `*-anidada`; 213 pruebas en el fichero, todas pasan |
| Buses | **Defecto hallado y corregido**: `kicad-cli` une miembro a miembro un bus por pin de hoja; el importador no. Vector ascendente/descendente, grupo con y sin prefijo y miembro vector en grupo; bus en una hoja (solo une la etiqueta, como KiCad) | `…kicad_buses.py` (53): 24 contra miembros escritos a mano, 24 contra `kicad-cli`, 4 de una hoja |
| LTspice no ejecutado | **Ejecutado**: los 30 `.asc` de `genera_asc` (con `.op`) en `LTspice.exe -netlist` y `-b -ascii`; partición de su netlist = la del importador; tensiones del motor = LTspice a 1e-8 y LTspice = MNA exacto. Lo medido, en `fixtures/ltspice_ejecutado_2026-11-27.json`; con `ACORE_LTSPICE` se reejecuta | `…ltspice_ejecutado.py` (91, 30 `external`) |
| CircuitJS: versión publicada, solo resistivo | **Compilado del commit del corpus**: los 30 resistivos dan lo mismo que falstad.com; **30 con C y L** (τ = 0,1 ms por rama, leídos a t ≥ 5 ms) contra el motor a 1e-8 (peor, 3,4e-10). Hallado: con la trapezoidal de CircuitJS, una bobina en serie con una fuente de corriente sin amortiguar **no se asienta** (88 V de error en una semilla): se usa Euler hacia atrás (bandera 2) y se dice | `…circuitjs_ejecutado.py` (123); `fixtures/circuitjs_corpus_2026-11-27.json` |

Además, con LTspice instalado, las pruebas `external` de CI-4 contra LTspice (`test_circuits_ci4_ltspice.py`,
`test_circuits_ci4_lib_ltspice.py`) pasan en Windows nativo, **15 de 15**, tras quitar el prefijo `Z:` de wine
que la prueba de bibliotecas ponía también en Windows.

**Sigue sin demostrar**: alias de bus; más de dos niveles de hojas; un mismo fichero anidado en dos ramas;
diodos de CircuitJS (modelo distinto, declarado); el transitorio de CircuitJS (solo su final); LTspice con
`cap`/`ind`/`diode` ejecutados (solo contra los `.net` del corpus) y versiones distintas de 26.1.1. La CI de
GitHub de estos cambios, pendiente (PR #63).


## 11. Tercera pasada del 2026-11-27: lo que §10 dejaba sin demostrar

Mismo entorno que §10 (Windows, `kicad-cli` 7.0.11, LTspice 26.1.1, CircuitJS compilado del commit `8ac55f22`
del corpus). No es CI. Cada regla de la herramienta se **midió antes** de implementarla, y cada prueba nueva
tiene su mutación que falla.

| Lo que §10 no demostraba | Ahora | Prueba |
|---|---|---|
| Alias de bus | **Defecto corregido**: el importador no leía `bus_alias`, y `{I2C}` quedaba como el miembro literal «I2C». Medido con `kicad-cli`: en un grupo, un miembro que es alias se expande (`{I2C}`, `X{I2C}` → `X.SDA`, `{CLK BB}`, alias con vectores), definido en cualquier hoja. Un alias sin definir o con otras mayúsculas es literal, y el alias a secas no es bus. Implementado: las uniones de bus van al final, con los alias de todas las hojas | `…kicad_profundo.py`: 10 casos × 2 semillas contra la partición escrita a mano y contra `kicad-cli`; sin alias fallan 14 |
| Más de dos niveles; un fichero en dos ramas | De 3 a 5 niveles de hojas; el mismo fichero en 2 y 3 ramas, a la misma profundidad y a profundidades distintas. Comprobado: la etiqueta jerárquica sube, la local es propia de cada instancia, un bus `B[0..1]` baja por todos los niveles y hay una global en el fondo. Por encima de `MAX_PROFUNDIDAD`, falla cerrado | ídem: 6 configuraciones contra la partición derivada a mano y contra `kicad-cli`; con las locales globales fallan 6 |
| LTspice: `cap`/`ind`/`diode` ejecutados | **Ejecutados** (30 `.asc`: C en paralelo, L en serie con `Rser` sin poner/0/0,5/2m, diodos `D` en los dos sentidos). **Dos defectos corregidos**: (1) LTspice pone **1 mΩ** en serie a toda bobina sin `Rser`, y el importador la tomaba ideal e ignoraba `Rser`. Ahora entra como resistencia propia, con aviso. (2) El diodo `D` llevaba Vt = 25,85 mV; el de LTspice es Is = 1e-14, N = 1 a 27 °C con las constantes de **CODATA 1998** (k/q = 8,617342e-5, deducido de su `.raw`). Con las constantes del SI de 2019 quedaba 1e-6 relativo | `…ltspice_reactivo.py` (62; 30 `external` reejecutan LTspice): partición de su netlist y tensiones a 1e-8; con todas las L ideales fallan ≥ 5 casos |
| Diodos de CircuitJS | **Ahora se importa su modelo**: sin nombre (`fwdrop`, el de por defecto 0,805904783) y `default`, con Is de `fwdrop`, N = 2 y Vt = 0,025865 (`DiodeModel.ts`). Su `gmin` se compensa en la fuente de Norton y no cambia el punto de trabajo. Otros nombres (`1N4148`) siguen con aviso | `…circuitjs_transitorio.py`: 30 circuitos con 1–2 diodos (los tres modos) a t = 5 ms, a 1e-8 (peor, 1,9e-13); con el modelo de antes fallan ≥ 20 |
| Transitorio de CircuitJS (solo su final) | **Paso a paso**: 60 pasos de 5 µs desde reposo, BE. El motor, con su integrador (`sim_transitorio.integra`, BE, mismo h, motor exacto), da la misma recurrencia: a 1e-9, peor 5,1e-13 relativo. Hallado: con C en paralelo con una fuente (o L en serie con una de corriente) **desde reposo**, el motor falla cerrado («inconsistent initial conditions») y CircuitJS integra igual; el generador de esta prueba pone C en serie y L en paralelo para que el reposo sea coherente | ídem (30 + comprobación de que el transitorio no es trivial) |

`corre("TRAN")` no se usa en esa comparación: su segundo camino (BE contra BE/2) avisa con razón de que
h = τ/20 no da 1e-3. La prueba compara la recurrencia discreta, que es lo que integra CircuitJS.

**Sigue sin demostrar**:
- KiCad: más de 5 niveles por debajo de `MAX_PROFUNDIDAD` = 8, alias dentro de alias, y buses por etiquetas globales.
- LTspice: modelos de diodo con nombre (no vienen en el `.asc`), el transitorio de LTspice y versiones distintas de 26.1.1.
- CircuitJS: zéner/LED, diodos en transitorio, su trapezoidal y su paso adaptativo.
- La CI de GitHub: en el PR #63 (commit `d275c6a1`, ejecución 295) **no llegó a correr**. GitHub no arrancó el trabajo por la facturación de la cuenta («recent account payments have failed or your spending limit needs to be increased»), y los demás trabajos se cancelaron. Visto el 2026-11-27; no es un fallo de las pruebas.
- ngspice 47: el `.raw` cambia de cabecera y de penúltimo paso; `test_circuits_ci15_raw.py` ya lo admite, ver CHANGELOG.

## 12. Cuarta pasada del 2026-11-27: lo que §11 dejaba sin demostrar

Mismo entorno que §11. Cada regla se midió antes en la herramienta, y cada prueba nueva tiene una mutación
que falla.

| Lo que §11 no demostraba | Ahora | Prueba |
|---|---|---|
| KiCad: más de 5 niveles | 6, 7 y 8 niveles (8 = `MAX_PROFUNDIDAD`), con el mismo fichero en tres ramas, contra `kicad-cli`. Con 9 falla cerrado | `…kicad_profundo.py` |
| KiCad: alias dentro de alias | **Medido**: `kicad-cli` **no** lo expande, ni con llaves ni sin ellas; el importador tampoco | ídem, 2 casos × 2 semillas contra `kicad-cli` |
| KiCad: buses por etiquetas globales | **Defecto corregido**: una etiqueta global de bus presente en dos hojas une, miembro a miembro, sus redes locales; el importador no lo hacía. Con la global en una sola hoja no se une nada, y en eso ya coincidía | ídem, 12 casos contra lo esperado y contra `kicad-cli`; sin la unión fallan 5 |
| LTspice: transitorio | **Ejecutado** (`.tran … uic`, trapecio): 30 `.asc` con C en serie y L en paralelo (sin lazos de fuentes y bobinas, que LTspice rechaza), contra `integra` (TR, h = τ/1000). Peor error, 2,0e-6 (tolerancia 1e-5); con BE fallan 18. **Anomalía de LTspice registrada**: en un circuito degenerado (todo a 9 V), LTspice hunde el paso por debajo de 2e-12 s y escribe picos de 0,15 V. Esos puntos se excluyen (333 de 15 338) y una prueba comprueba que solo pasa en esa semilla | `…ltspice_transitorio.py` (63) |
| LTspice: diodos con nombre de modelo | **Ahora se importan** desde las directivas `.model` del `.asc` y desde `bibliotecas=` (p. ej. `standard.dio`), con el lector de CI-4. Se añaden `Rs` (resistencia en serie) y la Vt de LTspice. Con `BV`, `IKF`, `ISR`… se importa con aviso de aproximado. 30 `.model` aleatorios a 1e-8. Contra **todo** `standard.dio` (926 diodos): 78 sin marca, todos iguales a LTspice a 1e-8; ningún diodo sin marca difiere | `…ltspice_diodos.py` (34; 1 `external`) |
| CircuitJS: zéner y LED | **Ahora se importan** (`z`, `162`) con el modelo de `Diode.ts`: zéner → ZENER del motor (Iz = Is, Vz = `zoffset`, nz = 1), LED con `fwdrop` 2,1024259, y `default-zener`, `default-led` (con Rs en serie) y `spice-default`. 30 circuitos, a 1e-8 (peor, 3,3e-13) | `…circuitjs_zener_trap.py` |
| CircuitJS: trapezoidal | Hallado: CircuitJS arranca la historia del trapecio con i_C = 0, no con la de t = 0⁺, y su primer paso es un BE de h/2. Con el TR del motor desde reposo, el error es de hasta 2e-2 V y decae con τ. Reproduciendo ese arranque con `integra`, 60 pasos a 1e-9 (peor, 3,9e-12) | ídem (63 en el fichero) |

Además, ngspice 47 (CHANGELOG): cambia el ruido flicker del MOS1 (`NLEV`) y la cabecera del `.raw`; las dos
pruebas que lo veían quedan adaptadas, y las 44 `external` de ngspice pasan en serie.

**Lo que queda sin demostrar, y por qué no se puede aquí**:
- Otras versiones de LTspice: solo está instalada la 26.1.1.
- KiCad por encima de 8 niveles: el importador falla cerrado a propósito.
- Los modelos con nombre de CircuitJS que no trae de serie (`1N5711`…, con ruptura y Rs propias): se importan con aviso.
- Diodos y zéner en transitorio.
- La CI de GitHub: no corre por la facturación de la cuenta (§11).

## 13. Quinta pasada del 2026-11-27: modelos con nombre y diodos en transitorio de CircuitJS

| Lo que §12 no demostraba | Ahora | Prueba |
|---|---|---|
| Modelos con nombre de CircuitJS fuera de los de serie | El importador conoce **los 15** que CircuitJS trae de serie (`1N5711`, `1N4148`, `BAT85`, `1N4004`…, con Rs y ruptura), copiados del commit del corpus. También lee las líneas `34 nombre flags Is Rs N BV` con que un texto define los suyos; antes las rehusaba. Una `34` mal formada falla cerrado. 30 circuitos con 2–4 diodos, zéner o LED de esos modelos: a 1e-8 | `…circuitjs_modelos.py`; `…ola49_falstad.py::test_modelo_de_diodo_del_texto_34` |
| Diodos y zéner en transitorio | 30 transitorios (BE, 60 pasos) con diodos, zéner o LED, contra `integra` (BE, mismo h). Tolerancia: 2e-3, peor 7,8e-4. Se mide así porque CircuitJS para el Newton de cada diodo cuando cambia < 0,01 V (`Diode.doStep`), y eso deja ~1e-3 V por paso. Con el diodo del editor fallan ≥ 15. En continua, los mismos modelos coinciden a 1e-8 | ídem |

**Lo que no se puede demostrar en este entorno**, y lo que hace falta para hacerlo:
- **La CI de GitHub del PR #63:** no arranca por la facturación de la cuenta de GitHub. Hace falta que el titular la revise en *Settings → Billing & plans* y relance la ejecución.
- **Otras versiones de LTspice:** hecho después; ver §14.
- **Lo que el importador rehúsa a propósito:** más de 8 niveles de hojas de KiCad, otros elementos con modelo en CircuitJS (`32`, transistores) y el paso adaptativo. Falla cerrado, y así está documentado.

## 14. LTspice 24.1.10 (2026-11-27)

Instalada con winget (`AnalogDevices.LTspice` 24.1.10.4, MSI de `LTspice.analog.com` con el hash
verificado). Se instala aparte, en `C:\Program Files\ADI\LTspice`, y no toca la 26.1.1. Con
`ACORE_LTSPICE` apuntando a ella, las pruebas `external` de LTspice (las de CI-15 y CI-4) comparan con lo que
se guardó de la 26.1.1: **104 pasan y 2 fallan**.

- **`ltspice_reactivo[11]`:** las redes de dos diodos `D` (el modelo por defecto) dan 0,45899847 V en la
  24.1 y 0,45899852 V en la 26.1, 1,1e-7 relativo. El motor coincide con la 26.1 exactamente. El k/q que
  se deduce de la 24.1 es el del SI de 2019; el de la 26.1, el de CODATA 1998 (§11). LTspice cambió entre
  versiones las constantes del diodo por defecto. El importador sigue a la 26.1, la actual.
- **`ltspice_transitorio[4]`:** el circuito degenerado (todo a 9 V) en el que la 26.1 colapsa el paso (§12).
  La 24.1 no termina en 300 s.

Todo lo demás coincide con las dos versiones: particiones de las netlists, tensiones (sin diodos `D`),
transitorios, los 926 diodos de `standard.dio` (los 78 sin marca, a 1e-8) y las 15 pruebas de CI-4.


## 15. `.raw` de LTspice en el producto y Touchstone reales (2026-11-28)

Local, Linux, Python 3.13.18. **No es CI.**

**`.raw` de LTspice** (`importa_raw.lee_raw_ltspice`, detectado por la cabecera UTF-16; antes se rechazaba): binario `real`
(primera variable `float64`, las demás `float32`), `double` y `complex`; el signo del tiempo como marca de LTspice (valor absoluto);
`.step` separado en un gráfico por paso; ASCII leído como el de ngspice tras decodificar. La interfaz («Importar resultados de
ngspice o LTspice») dibuja todos los pasos y muestra los avisos.

- Evidencia independiente: 9 `.raw` binarios escritos por LTspice real (corpus de pruebas de spicelib, GPL-3.0: **no** se copian; la
  prueba `external` los descarga fijados por sha256 o los lee de `ACORE_LTSPICE_RAW_DIR`), contra la física (RC en transitorio a 1e-4;
  RC en AC a 1e-12 —medido 1e-16—; los dos RC con `.step`; proporcionalidad de una escalera resistiva con `.step`; tensión del diodo
  que baja con la temperatura) y contra las medidas `.meas` de un `.log` de LTspice de **otra** ejecución del mismo esquema (5e-3).
- Hallazgo en un fichero real: un barrido DC con `.step` declara 5 puntos y trae 6 registros, el último todo ceros, y al primer
  paso le falta su punto de 10 V. Se leen los 5 declarados, se avisa del registro de más y no se inventa el punto que falta.
- No probado: el ASCII de LTspice con un fichero real; `fastaccess` (se rehúsa); UTF-16 big-endian (se rehúsa). Se intentó usar
  el lector de spicelib como segundo oráculo: instalarlo quedó **bloqueado** por la política de permisos del entorno.

**Touchstone reales**: 9 ficheros de Johanson Technology (condensadores serie, condensadores medidos con un VNA HP 8720C en
*shunt-through* y bobinas; hasta 20 001 frecuencias y 3 MB) y 6 de HFSS 11/14/2018 y Ansys (corpus de scikit-rf). Contra
scikit-rf 2.2.0: mismas frecuencias y |ΔS| < 1e-12 en los 13 legibles (medido ≤ 6,5e-16); recíprocos y pasivos dentro del ruido de
medida (cotas fijadas tras ver los datos); a baja frecuencia el condensador bloquea y la bobina deja pasar.

- Hallazgo: HFSS guarda una impedancia de puerto **por frecuencia** en comentarios («Data is not renormalized») y scikit-rf la usa;
  el lector del laboratorio usa la R de la línea de opciones. Ahora **avisa** (antes lo callaba); no las lee.
- Dos ficheros con `R (50+50j)` (extensión de scikit-rf, fuera de la especificación) se rehúsan.
- Siguen sin ficheros reales en Y/Z/H/G y sin modo mixto.

**Regresión propia hallada al pasar las pruebas de CI-15**: el campo nuevo `diferencias` del cuaderno (CI-14) rompía la validación
del adjunto «cuaderno» del proyecto (4 fallos en `test_circuits_ci15_adjuntos.py`); ahora es opcional y se valida.

Comandos: `python -m pytest -o addopts="" -q tests/test_circuits_ci15_raw_ltspice.py` → 15 passed (con red);
`ACORE_TOUCHSTONE_DIR=… python -m pytest -o addopts="" -q tests/test_circuits_ci15_touchstone_reales.py` → 30 passed;
`python -m pytest -o addopts="" -q tests/test_circuits_ci15_*.py -m "not external"` → ver el informe de la sesión.


## Cierre con desviaciones (2026-12-15)

Se declara **CI-15 cerrada con desviaciones**: verificación solo local. Desviaciones
declaradas (las de §5, sin cambios): sin CI de GitHub (instrucción expresa), sin prueba
en Windows/macOS, OneDrive ni ficheros reales de otras marcas; la fila 5.4 (exámenes
reales como fixtures) sigue n/a bloqueada por el conjunto dorado de CI-13.
