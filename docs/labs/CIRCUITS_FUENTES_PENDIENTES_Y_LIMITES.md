# Circuitos: fuentes de oráculos pendientes y límites del motor

Fecha: 2026-11-01 · Gate: `docs/gates/GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md` §3.

Este documento sirve para retomar el trabajo más adelante. Dice de dónde
descargar las dos obras que el usuario aceptó como prueba para el criterio (b)
y que no se han incorporado. También reúne los límites del motor que
aparecieron al contrastarlo con problemas resueltos. Los PDF no se suben al
repositorio: se citan por su SHA-256.

## 1. Altet y Boix-Rull: de dónde sacarlos

Todas las URL son de UPCommons (repositorio abierto de la UPC). Se
descargaron sin usuario el 2026-11-01. El cliente HTTP debe seguir
redirecciones (`curl -sSL`). En la misma búsqueda, los exámenes con solución
de UPCommons y Aprèn devolvieron HTTP 401 (piden usuario UPC).

### 1.1 Altet, *Exercicis d'anàlisi de circuits* (ETSETB, 2011)

- Autor: Josep Altet Sanahujes. Ficha: `https://upcommons.upc.edu/entities/publication/b6e286d7-9949-46b6-8fe2-484fe5f54501`
- Metadatos y lista de ficheros por la API:
  `https://upcommons.upc.edu/server/api/core/items/b6e286d7-9949-46b6-8fe2-484fe5f54501?embed=bundles/bitstreams`.
  El paquete `ORIGINAL` es el que contiene los ficheros.
- **Enunciados** (PDF de 4 páginas, solo enunciados):
  `https://upcommons.upc.edu/server/api/core/bitstreams/0fe2aa66-0be6-4485-adde-ca2fdf83ab86/content`.
  - Nombre: `treballs_estudiants_fonaments_electronica-4316.pdf`.
  - SHA-256: `94d5bfadb439abc822a8a6c11f6f69d9517c430056d8db893971c69ba46b4813`.
- **Soluciones**: cuatro RAR con los trabajos resueltos.

  | fichero | bytes | URL |
  |---|---|---|
  | `treball_1-4293.rar` | 10 074 016 | `https://upcommons.upc.edu/server/api/core/bitstreams/55c09c3a-3509-45e7-9cf4-fc45cf8d1b97/content` |
  | `treball_estudiants_2-4293.rar` | 10 558 116 | `https://upcommons.upc.edu/server/api/core/bitstreams/05b4f6bd-b736-4c9c-8d97-70a016dc465a/content` |
  | `treball_estudiants_3-4293.rar` | 15 052 056 | `https://upcommons.upc.edu/server/api/core/bitstreams/4c734e0b-94c0-4543-813c-fed91b7d6eb7/content` |
  | `treball_estudiants_4-4293.rar` | 12 770 513 | `https://upcommons.upc.edu/server/api/core/bitstreams/31a9c5d6-dabc-42a9-9d56-1ca0285f10a2/content` |

  - Los RAR no tienen hash registrado: no se descargaron enteros.
  - Hay una ficha hermana, «Exercicis d'anàlisi de circuits, concebuts per a
    ser emprats en l'assignatura de Fonaments» (2011-12), con el id
    `d13bfcbc-f09f-4681-9e45-09fcdb7cff01`.
- **Por qué no se incorporó:** el contenedor no tenía `unrar`, `unar`, `7z` ni
  `bsdtar`, así que las soluciones no se pudieron leer.
- **Qué falta para incorporarlo:**
  1. Instalar un extractor de RAR, por ejemplo `unar` o `7z` con soporte
     RAR.
  2. Descargar los cuatro RAR en un directorio vacío y propio. Son datos no
     fiables: no ejecutar nada de su interior.
  3. Registrar el SHA-256 de cada fichero.
  4. Comprobar que las soluciones son las de los ejercicios del PDF de
     enunciados.
  5. Transcribir siguiendo el mismo patrón que
     `tests/test_circuits_mujal_marin_c{c,a}.py`: inventario fijado por
     prueba, `FUERA` con motivo, `DISCREPANCIAS` con el valor exacto.
- **Advertencia:** son *trabajos de estudiantes*, como dice el propio nombre
  del fichero. El usuario los aceptó como prueba, pero su autoría y revisión
  no constan. Hay que declararlo en el gate cuando se incorporen.

### 1.2 Boix y Rull, *Circuits elèctrics* (ETSEIB / ETSECCPB)

- Autores: Oriol Boix Aragonès y Joan Rull Duran. Es un texto de teoría en
  catalán, con ejemplos resueltos.
- Ficha en UPCommons: `https://upcommons.upc.edu/handle/2117/171707`.
- PDF (159 páginas; el título interno es «CIRCUITS ELÉCTRICS.pdf»):
  `https://upcommons.upc.edu/server/api/core/bitstreams/20373a26-c1fd-4343-87ef-7b3517c3a2e7/content`.
- SHA-256: `488322d2f71e89046db72d3a9690bc6159c2bddfda073016df4d457078428786`.
- **Por qué no se incorporó:** no es un libro de problemas. Los ejemplos
  están dentro del texto teórico, y el resultado a veces sale en forma
  literal, no numérica. Hay que hacer inventario de los ejemplos con
  resultado numérico antes de estimar el trabajo.
  - `pdftotext -layout` encuentra la palabra «exemple» solo 5 veces, pero el
    recuento no es fiable: la portada tiene el texto superpuesto.
- **Qué falta:**
  1. Hacer un inventario página a página, por ejemplo renderizando a 150–200
     ppp con `pdftoppm`.
  2. Clasificar cada ejemplo como numérico, literal o cualitativo.
  3. Transcribir solo los que tengan resultado contrastable, con el mismo
     patrón de pruebas.

### 1.3 La obra ya incorporada, como referencia

- Mujal y Marín, *Teoría de circuitos. Problemas* (UPC, 2016).
  - PDF: `https://upcommons.upc.edu/server/api/core/bitstreams/32d85aa0-c7b2-4d50-b716-85e7be5aba9c/content`.
  - SHA-256: `3bf82bb9cc823467944c6ffdc99344e342c766eef12202de18a990c79ffccf7a`.
  - Pruebas: `tests/test_circuits_mujal_marin_cc.py` (cap. 1–6) y
    `tests/test_circuits_mujal_marin_ca.py` (cap. 7–15).

## 2. Límites del motor hallados con los oráculos

Son **límites, no defectos**: el motor rehúsa en voz alta o la entrada queda
fuera de su dominio declarado. Ninguno da un resultado falso en silencio, al
menos según lo que ejercitan las pruebas citadas. Los defectos que sí se
hallaron están corregidos y tienen regresión; se listan en el gate, §3.1 y
§3.2.

| # | Límite | Dónde está declarado o rehusado | Evidencia | Qué dejó fuera |
|---|---|---|---|---|
| 1 | Los transitorios por tramos son **de orden 1**: un solo almacenador tras la reducción. Con dos almacenadores no reducibles a uno, se rehúsa | `transitorio.py`, docstring del módulo y error «almacenadores es orden 2» | `FUERA_MOTOR` en `test_circuits_mujal_marin_ca.py` | Mujal 12.40 (orden 3) y 12.45 (orden 2) |
| 2 | Los transitorios por tramos **solo admiten fuentes de continua**: no hay transitorio con fuente sinusoidal | `transitorio.py` (x(∞) sale del DC de CI-1) | `FUERA_MOTOR` | Mujal 12.33, 12.35–12.39 y 12.41–12.44 (10 problemas) |
| 3 | El **Laplace exacto** trabaja con coeficientes `Fraction`. Rehúsa lo que no sale exacto, como grado alto sin raíces racionales. Una ω irracional (100π) no es representable, así que tampoco cubre los casos del límite 2 | `laplace.py`, docstring | `FUERA_MOTOR` | los mismos 10 problemas |
| 4 | El parser SPICE **rechaza una bobina que aparece en dos K** (acoplos múltiples). Queda en el informe de líneas ignoradas | `spice.py` («acoplos múltiples fuera del alcance») | `test_acoplos_multiples_se_rechazan_en_voz_alta` | Mujal 10.2, 10.5, 10.17, 10.19 y 10.20: se prueban con un MNA complejo propio del test (`_mna_mutuas`), no con el motor |
| 5 | El **MNA simbólico** tiene un tope de 8 incógnitas (`TOPE_MNA`). Con 10 incógnitas, medido, tarda 14 s | `mna_simbolico.py` | `GATE-CIRCUITS-LAB-CI2-LIMITES.md` | exámenes TC/AC por encima del tope: se resuelven con `MnaS` en `s` real a 50 cifras |
| 6 | **Convenio F/G:** el parser guarda negada la ganancia de F y G (paso al convenio canónico, y lo avisa). Un símbolo puesto sobre esa F en `transferencia_mna` vale −β, y el segundo camino «coincide» porque usa el mismo valor guardado | `spice.py` | gate §3.1 (exámenes TC/AC) | nada; es una trampa para quien escribe pruebas |
| 7 | **No hay modelo de línea de distribución** (γ, sección, momentos eléctricos) ni tablas reglamentarias (ITC-BT-06/07/19, catálogos) | no existe en el motor | `TABLAS_ITC` en `test_circuits_mujal_marin_ca.py` (un registro por problema) | en el cap. 15, todo lo que depende de tablas. La parte eléctrica se prueba modelando la línea como red resistiva con `solve_fasorial` |

Notas:

- Los límites 1–3 juntos son la razón de que la alterna de CI-2 cumpla (b)
  solo «dentro de este alcance»: no cubre transitorios de orden > 1 ni con
  fuente sinusoidal.
- El límite 4 obliga a usar un oráculo propio. Ese oráculo es independiente
  del motor, pero **no** ejercita el motor: esos 5 problemas cuentan entre los
  30 «sin motor» del inventario.
- Las tolerancias relajadas de 2·10⁻⁴ a 5·10⁻⁴ (15.5, 15.12, 15.16, 15.20)
  se deben al redondeo del libro, no a una imprecisión del motor.

## 3. Lo que este documento no prueba

- Que las URL sigan vivas: se comprobaron el 2026-11-01.
- Que los RAR de Altet contengan soluciones correctas o completas: no se han
  abierto.
- Que la lista de límites sea exhaustiva. Solo recoge lo que apareció al
  contrastar los problemas citados. Otros límites del motor están en los
  gates de cada fase, por ejemplo `GATE-CIRCUITS-LAB-CI2-LIMITES.md`.
