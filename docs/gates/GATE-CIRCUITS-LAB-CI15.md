# Gate — Circuitos, CI-15 «Persistencia e informes» (2026-11-15)

**Estado: CI-15 hecha en su alcance salvo lo listado en §5; no se declara «completa» ni «certificada».**
Local, Linux, Python 3.13.18, Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`, PySide6 6.12.0), ngspice 42 y scikit-rf 2.2.0 instalados
solo para las pruebas. **No es CI**: la CI de GitHub no se ha ejecutado. Spec: `CIRCUITS_LAB.md` §18 y §19.1 (lo que toca a ficheros).
Inventario trazable con el estado de cada punto: `docs/labs/CIRCUITS_CI15_MATRIX.md`.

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
La 1.ª pasada de la suite completa dio además **3 fallos que eran consecuencia directa de este cambio** (ver §6) y están corregidos: una anotación de tipo que
el módulo no veía (`test_architecture`), el contador de migraciones (29 → 30) y el documento generado `CIRCUITS_MATRIX.md` (regenerado: solo cambian los enlaces a pruebas).

## 2. Evidencia

- **357 pruebas nuevas** (355 en 8 ficheros `tests/test_circuits_ci15_*.py` + 2 en `test_circuits_ci13_importa.py`): Touchstone 170, archivos 62,
  persistencia 34, informe/UI 33, `.raw` 28 (1 `external`), robustez 14, migración y copia de seguridad 12, cierre brusco 2.
- **Oráculos independientes**
  - Touchstone: **scikit-rf 2.2.0** lee lo que escribo (1–5 puertas × RI/MA/DB × Hz/MHz/GHz) y yo leo lo que escribe scikit-rf; el lector de
    `.s2p` de Señales (otro código) coincide; los S de un circuito pi RC coinciden con la cascada ABCD escrita en NumPy; ida y vuelta RI exacta.
  - `.raw`: los ficheros de `tests/fixtures/ci15_raw/` **los escribió ngspice 42** (`gen.cir` los regenera; una prueba `external` lo repite y
    compara); los valores del RC se comparan con `1/(1+jωRC)` y `1 − e^{−t/RC}`; ASCII y binario del mismo análisis coinciden.
  - Proyecto/migración: base **real previa** (`fixtures/ci_r_previo`, volcado de la base que escribió el código antiguo) abierta con el código
    actual: cada fila previa igual por SQL directo; bases cortadas en las migraciones 10, 22, 23, 26 y 29; copia de seguridad leída con otra
    conexión; ida y vuelta de un proyecto entre **dos bases distintas** reproduce los mismos bytes; `verifica_resultado` compara el digest con el de una
    ejecución hecha fuera del servicio.
- **Contraejemplos**: 400 mutaciones sembradas por importador (circuits/1, proyecto, Touchstone v1/v2 de 1–3 puertas, cinco `.raw`) donde
  solo se aceptan `EntradaInvalida`/`ValueError`; cada carácter alterado de un proyecto se detecta por la huella; ficheros firmados pero
  incoherentes (21 casos); límites (tamaño, cantidad, profundidad, exponentes, nombres); escritura que falla a mitad (original intacto, sin temporales);
  enlaces simbólicos; sobrescritura negada; importar no ejecuta ni toca el disco (cadenas `__import__`, `.include`, `.control`).
- **Mutación manual** de código nuevo (cambios de una línea y repetición de las pruebas de la fase; guion en `scratchpad/mut.py`, no versionado): **104 mutaciones**
  definidas sobre `touchstone`, `importa_raw`, `formato`, `proyecto_bundle`, `circuits_persistence`, `circuits_archivos` (servicio y UI), `infrastructure/circuits`, `salidas`,
  `application/circuits`, `ui/circuits`, `exporta` y `schematic`. 1.ª pasada: 86 matadas, 17 vivas, 1 no aplicable (el texto del mutante no casaba; repetido a mano:
  **matada**). Tras añadir pruebas, 16 de las 17 vivas **matadas** (varias vivas lo eran porque sus pruebas no estaban en el conjunto lanzado) y **1 viva equivalente**: la
  guarda «el proyecto ya existe» de `importar_proyecto` está duplicada por la del repositorio (mismo mensaje y mismo efecto; quitar una sola no cambia lo observable).
  Total: 103 matadas, 1 viva equivalente. Las mutaciones no cubren la interfaz más allá de las 6 de `ui/`.
- `ruff --select F` limpio en los ficheros nuevos (el repositorio no tiene configuración de ruff ni mypy).

## 3. Contenido de §18 contra el spec (resumen; el detalle está en la matriz)

Hecho y probado: `circuits/1` (exportar/importar con jerarquía de bloques, posiciones y notas), proyecto completo como fichero con huella,
Touchstone, `.raw`, ejercicios B.2 en los dos sentidos, duplicar/renombrar/mover/borrar recuperable, instantáneas automáticas, resultados con digest
y verificación, informe con convenciones/sellos/esquema, migración 030 aditiva, copia de seguridad y restauración con resultados reproducibles.

## 4. Lo que no se ha probado y los límites de lo probado

- **Touchstone**: sin ficheros de instrumento reales (solo los que escribe scikit-rf y los míos); `Y/Z/H/G` se conservan **sin convertir ni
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
- La CI de GitHub; Windows y macOS.

## 5. Lo que sigue sin hacer (CI-15 **no** se cierra)

1. **Sincronización de proyectos (§18.5)**: **no implementada**. El motor de sincronización (`application/sync.py`, F13) solo conoce preferencias, búsquedas
   guardadas y notas, y resuelve por «gana el último»; el spec pide «nunca sobrescribe silenciosamente» (conflicto por digest y marca de versión), lo que exige
   un tipo de recurso y una política de conflicto nuevos en un módulo ajeno a este laboratorio. Hace falta una decisión; no se ha tocado F13.
2. **Etiqueta de laboratorio `circuits`** en el proyecto (§18.1): los proyectos de ingeniería no tienen columna de laboratorio; no se ha añadido.
3. **Cuadernos, ejercicios resueltos, informes guardados y bancos de medida dentro del proyecto** (§18.1): los cuadernos y los intentos son **por alumno** (migraciones
   028/029) y el banco de medida es del laboratorio virtual (`f8n-lab/1`); no viajan en `circuits-project/1`. Los informes se generan al pedirlos, no se guardan.
4. **«Abrir un proyecto verifica el digest»** (§18.1): hay una acción explícita («Verificar resultados guardados…») y el sello del informe reejecuta; **no** se verifica
   automáticamente al abrir el proyecto, y solo se guardan los puntos (CSV) y el digest, no la traza completa.
5. **Etiquetas antiguas** `engcalc/6.0` y `f8n-lab/1` (§18.3): no se ha encontrado ningún lector/escritor de `engcalc/6.0` y `f8n-lab/1` es el formato del laboratorio virtual; solo `engcircuit/6.0`
   está contrastada (es la etiqueta vigente).
6. **El informe de la interfaz no rellena «Método»** ni los resultados, pasos y comparación: la interfaz no tiene dónde escribirlos; el servicio sí los admite.
   El esquema como imagen no va en Markdown ni en LaTeX (allí va la netlist).
7. **Exportar el esquema «por paso»** y las gráficas a PDF (§18.2): lo existente (PNG/SVG del lienzo, PNG/SVG/CSV de las gráficas) no se ha reauditado aquí.
8. **CSV**, SPICE `.cir`, `.out`, LTspice, KiCad y Falstad: existían y **no se han reauditado** en esta fase (solo se comprueba que importar no ejecuta nada).
9. **Nombres de tabla del spec**: `circuit_version`/`circuit_result`/`exercise_attempt_circuit` son en el código `circuit_versions`/`circuit_results`/`circuit_exercise_attempts`
   (plural y sin el sufijo); se documenta, no se renombra.

## 6. Comandos y resultados (local, no CI)

```text
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```

- **1.ª pasada** (con el código de la fase, antes de corregir lo que rompió): **3 fallos**, 21 610 pasan, 83 saltadas, 1 xfail (59 min 42 s). Los tres eran consecuencia directa de esta fase y están corregidos:
  `test_architecture::test_toda_anotacion_nombra_algo_que_el_modulo_ve` (una anotación `"T.RedTouchstone"` que el módulo no veía), `test_migration::test_real_migration_files_split_cleanly`
  (esperaba 29 migraciones) y `test_circuits_matriz_trazable::test_el_documento_generado_esta_al_dia` (`CIRCUITS_MATRIX.md` regenerado con `tests/circuits_matriz_logica.py --write`: solo cambian enlaces a pruebas).
- **2.ª pasada** (estado final de código, pruebas y documentación; el último cambio posterior fue de texto del gate): **0 fallos, 21 620 pasan, 83 saltadas, 1 xfail** (1 h 01 min 29 s). Las 83 saltadas son las de siempre (dependencias
  o plataforma); no se ha comprobado una a una cuáles son de Circuitos.
- **Excluidas del comando**: `slow`, `perf` y `external`. La única prueba `external` de esta fase (`test_los_ficheros_guardados_son_los_que_escribe_ngspice_hoy`, regenera los `.raw` con ngspice 42 y los compara) se ejecutó **aparte y pasó** (1 passed). No se ejecutaron
  `slow`, `perf` ni el resto de `external` (LibreOffice, Word, ngspice de otras fases).
- **Fase**: `tests/test_circuits_ci15_*.py` + `test_circuits_ci13_importa.py`: **357 pruebas** (356 en el comando + 1 `external`).
- `ruff check --select F` sobre los ficheros nuevos y sus pruebas: «All checks passed!».

## 7. Cómo reproducirlo

```text
pip install -r requirements-dev.txt scikit-rf          # scikit-rf solo para las pruebas de Touchstone (sin él se saltan; el gate las cuenta)
apt-get install ngspice                                 # solo para la prueba `external` de los `.raw`
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci15_*.py tests/test_circuits_ci13_importa.py -q -n 4
```

Sin `scikit-rf` se **saltan** las pruebas de oráculo de Touchstone (hoy son 62 de las 170, medido simulando que `skrf` no se puede importar: 108 pasan y 62 se saltan): el resto sigue pasando, pero sin ese oráculo la evidencia de Touchstone es la de ida y vuelta,
el lector de Señales y la cascada ABCD.
