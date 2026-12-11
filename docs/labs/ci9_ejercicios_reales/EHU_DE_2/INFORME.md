# Informe EHU_DE_2 · segunda pasada de ejercicios reales UPV/EHU (DE) contra el motor

Fecha: 2026-12-08. Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.
Primera pasada: `EHU_DE/CATALOGO.md` (2026-12-07, 14 casos). Esta pasada:
revisión de 10 casos (`REVISION.md`) + 5 nuevos (`CATALOGO.md`), 15 casos.

## Recuento de esta pasada (15 casos)

| Estado | Casos | Ids |
|---|---|---|
| coincide | 1 | EHU-DIO-02b |
| parcial | 6 | EHU-SEM-02, EHU-SEM-06, EHU-DIO-05, EHU-FET-05, EHU-SEM-13, EHU-BJT-12 |
| no soportado | 8 | EHU-SEM-03, EHU-SEM-04, EHU-DIO-13, EHU-BJT-06, EHU-FET-01, EHU-SEM-09, EHU-DIO-10, EHU-DIO-16 |
| discrepa | 0 | — |
| excluido | 0 | — |
| **Total** | **15** | 10 revisados + 5 nuevos |

## Cambios de estado en la revisión (1 de 10)

- **EHU-DIO-02b**: no soportado → **coincide** (antes `DivisionByZero` al calcular
  `rd`; ahora I = −9,872616·10⁻¹¹ A frente a la oficial −9,86·10⁻¹¹ A, +0,128 %).
  La corrección de `rd = V_T/(I_S·e^{V/V_T})`
  en `dispositivos_ext.calc_is_diodo` elimina el `DivisionByZero` en inversa.
- Los otros 9 conservan estado y motivo (ver `REVISION.md`): la corrección del
  sellado del OP con potencia nula no afecta a ninguno de los 10 (ninguno pasa
  por un OP de potencia nula).

## Acumulado de la colección EHU (19 casos únicos)

| Estado | Casos | Ids |
|---|---|---|
| coincide | 5 | EHU-SEM-01, EHU-DIO-01, EHU-DIO-02, EHU-DIO-12, EHU-DIO-02b |
| parcial | 6 | EHU-SEM-02, EHU-SEM-06, EHU-DIO-05, EHU-FET-05, EHU-SEM-13, EHU-BJT-12 |
| no soportado | 8 | EHU-SEM-03, EHU-SEM-04, EHU-DIO-13, EHU-BJT-06, EHU-FET-01, EHU-SEM-09, EHU-DIO-10, EHU-DIO-16 |
| **Total** | **19** | |

Un conjunto que coincide valida solo esos ejercicios, no el motor en general.

### Acumulado tras la revisión del 2026-12-10 (19 casos únicos)

| Estado | Casos | Ids |
|---|---|---|
| coincide | 10 | EHU-SEM-01, EHU-SEM-03, EHU-SEM-06, EHU-SEM-09, EHU-DIO-01, EHU-DIO-02, EHU-DIO-02b, EHU-DIO-05, EHU-DIO-10, EHU-DIO-12 |
| discrepa | 4 | EHU-SEM-02, EHU-DIO-13, EHU-FET-01, EHU-BJT-06 (una cifra cada uno) |
| parcial | 4 | EHU-SEM-04, EHU-FET-05, EHU-SEM-13, EHU-BJT-12 |
| no soportado | 1 | EHU-DIO-16 |

Pruebas: `tests/test_circuits_ehu_de_oficial.py`, `tests/test_circuits_dispositivos_inversos_oficial.py` y `tests/test_circuits_dopado_inverso_oficial.py`. Detalle de los 14 primeros en `EHU_DE/CATALOGO.md`. Las carencias 1 y 3-6 de la lista siguiente están cubiertas desde el 2026-12-10 (la 2 solo en parte: `ρ → N` sí; `µp` de gráficas, no).

## Carencias que dejan casos sin resolver (documentadas, no implementadas aquí)

1. **Generación-recombinación en volumen y en superficie**: no hay calculadora del
   régimen estacionario con `G` uniforme, del transitorio del exceso ni de la
   recombinación superficial en los contactos (EHU-SEM-03, SEM-09; también
   SEM-01 b/c, SEM-07, SEM-12 y partes de SEM-06).
2. **Inversa de la resistividad/movilidad** (`ρ → N` y `µp` desde `ρp`): deja
   sin resolver EHU-SEM-04 y bloquea EHU-DIO-16.
3. **Extracción de parámetros del diodo** desde puntos I-V (solo hay ajuste
   exponencial con ≥3 puntos, no `I_0[e^{V/(mV_T)}−1]`, ni el modelo lineal
   `V_γ`/`R_f`): EHU-DIO-13.
4. **Parámetros internos del BJT**: `γ`, `α_T`, `α`, `I_C0` no son salidas de
   `calc_bjt_base_corta` (EHU-BJT-06).
5. **Diseño inverso del JFET**: `calc_jfet` solo resuelve el punto Q con `RD`/`RS`
   dados (EHU-FET-01).
6. **Diseño inverso del regulador zéner** y sus cotas de entrada: EHU-DIO-10.
7. **Política de diseño del BJT**: `calc_bjt_diseno` existe, pero con `V_E = V_CC/10`
   e `I_2 = 10·I_B`; la solución oficial de EHU-BJT-12 usa otros criterios que no
   están en el enunciado.

## Pendiente

- Ejercicios de la colección con circuito solo en figura raster (no transcribibles):
  EHU-SEM-05, SEM-08, SEM-10, SEM-11; EHU-DIO-03, 04, 06, 07, 08, 09, 11, 14, 15,
  17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31; EHU-BJT del 1 al 5 y del
  7 al 14 (solo el 6 es de datos completos); EHU-FET del 1 al 4 y del 6 al 11
  (el 5 es de datos completos y el 8 exige una figura). Se catalogan el día que se
  pueda leer la figura o que el enunciado dé el circuito.
- EHU-DIO-30: respuesta oficial transcribible (φT = 0,8 V; ND = 9,8·10¹⁵;
  NA = 9,8·10¹⁷; leq = 0,324 µm; εmax = 4,94 V/µm) pero la tabla (V, C) está solo
  en la figura: no transcribible, no intentado.
- Netlists: ninguno de los 5 casos nuevos es un circuito (todos son cálculos de
  dispositivo), así que esta pasada no añade ficheros a `redes/`.
