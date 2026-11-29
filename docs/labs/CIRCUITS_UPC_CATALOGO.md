# Circuitos: catálogo por examen de la UPC (regla 11)

Generado por `python tools/catalogo_upc.py --write` a partir del resultado **real** de pytest (no se escribe a mano). Ver el docstring de la herramienta para qué significa cada estado y sus límites.

## Teoría de Circuitos (finales F y reevaluaciones R)

`tests/test_circuits_examenes_tc_resueltos.py` (**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `f1213_p1` | 1 | discrepa (declarada) | F1213-P1 |
| `f1213_p2` | 1 | coincide (sin revisar) | — |
| `f1213_p3` | 1 | coincide (sin revisar) | — |
| `f1213_p4` | 1 | coincide (sin revisar) | — |
| `f1213_p5_y_f1819_p6` | 2 | coincide (sin revisar) | — |
| `f1314_p1` | 1 | coincide (sin revisar) | — |
| `f1314_p2` | 1 | discrepa (declarada) | F1314-P2 |
| `f1314_p3` | 8 | discrepa (declarada) | F1314-P3 |
| `f1314_p4` | 1 | coincide (sin revisar) | — |
| `f1314_p5` | 1 | coincide (sin revisar) | — |
| `f1415_p3` | 1 | coincide (sin revisar) | — |
| `f1415_p4` | 1 | coincide (sin revisar) | — |
| `f1415_p5_f1617_p4_r18_p4` | 1 | discrepa (declarada) | F1617-P5 |
| `f1617_p3` | 1 | discrepa (declarada) | F1617-P3 |
| `f1617_p5` | 1 | discrepa (declarada) | F1617-P5 |
| `f1718_p5` | 1 | discrepa (declarada) | F1718-P5 |
| `f1819_p4` | 1 | discrepa (declarada) | F1819-P4 |
| `f1819_p5_y_r19_p6` | 1 | coincide (sin revisar) | — |
| `f1920_p4` | 1 | discrepa (declarada) | F1920-P4 |
| `f1920_p5` | 1 | coincide (sin revisar) | — |
| `f1920_p6` | 1 | coincide (sin revisar) | — |
| `r13_p1` | 1 | discrepa (declarada) | R13-P1 |
| `r13_p2` | 1 | discrepa (declarada) | R13-P2 |
| `r13_p3` | 1 | coincide (sin revisar) | — |
| `r13_p4` | 1 | coincide (sin revisar) | — |
| `r13_p5` | 1 | coincide (sin revisar) | — |
| `r17_p3_y_r19_p5` | 1 | coincide (sin revisar) | — |
| `r17_p4` | 1 | discrepa (declarada) | R17-P4 |
| `r18_p3` | 2 | discrepa (declarada) | R18-P3 |
| `r18_p5` | 1 | coincide (sin revisar) | — |
| `r19_p5` | 1 | coincide (sin revisar) | — |
| `r19_p7` | 1 | discrepa (declarada) | R19-P7 |
| `r20_p5` | 1 | discrepa (declarada) | R20-P5 |
| `r20_p6` | 1 | discrepa (declarada) | R20-P6 |
| `r24_p1` | 1 | discrepa (declarada) | R24-P1 |
| `r24_p2` | 1 | coincide (sin revisar) | — |
| `r24_p3` | 1 | coincide (sin revisar) | — |
| `r24_p4` | 1 | coincide (sin revisar) | — |
| `r24_p5` | 1 | coincide (sin revisar) | — |

Fuera (sin prueba, con su motivo en el fichero): `F1415-P1/P2`; `F1617-P1/P2`; `F1718-P6`; `F1819-P4b, F1920-P4b, R20-P4b`; `F1819-EXTRA`; `F1920-P3`; `R20-P4a`; `R24-P2c/d`

## Análisis de Circuitos (parciales P y final F2324v)

`tests/test_circuits_parciales_ac_resueltos.py` (revisado con la regla 11 del 2026-11-29)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `f2324v_p1` | 1 | parcial; discrepa | F2324v-P1; PARCIAL F2324v-P1 |
| `f2324v_p2` | 1 | discrepa (declarada) | F2324v-P2 |
| `f2324v_p3` | 1 | parcial | PARCIAL F2324v-P3 |
| `f2324v_p4` | 1 | coincide | — |
| `f2324v_p5` | 1 | coincide | — |
| `f2324v_p6` | 3 | coincide | — |
| `p1819_p1` | 1 | parcial | PARCIAL P1819-P1 (fuente común) |
| `p1819_p2` | 1 | parcial | PARCIAL P1819-P2 (drenador común) |
| `p1819_p3` | 1 | coincide | — |
| `p2021_p1` | 2 | parcial | PARCIAL P2021-P1 (ganancias) |
| `p2021_p1i` | 1 | coincide | — |
| `p2021_p2` | 2 | coincide | — |
| `p2021_p3` | 2 | discrepa (declarada) | P2021-P3 |
| `p2122_p1` | 1 | coincide | — |
| `p2122_p1ij` | 1 | discrepa (declarada) | P2122-P1i |
| `p2122_p2` | 1 | coincide | — |
| `p2223_p1` | 1 | coincide | — |
| `p2223_y_p2324_p2` | 3 | parcial | PARCIAL P2223-P2 (R_out) |
| `p2324_p1` | 2 | discrepa (declarada) | P2324-P1 |
| `p2324_p2e` | 1 | discrepa (declarada) | P2324-P2e |

Fuera (sin prueba, con su motivo en el fichero): `P1819-P1a/P2a, P2122-P1e (texto)`; `P1819-P3c, P2021-P2b, P2223-P1d, P2324-P1d, F2324v-P1 (gráfica)`; `P2122-P1b (valores)`; `F2324v-P3`; `F2324v-P4c, F2324v-P5b`; `F2324-págs. 1–11`

Discrepancias declaradas que no casan por nombre con ningún grupo: `P2223-P2a`; `P2223-P2f`

## CCE, transistores y diodos resueltos

`tests/test_circuits_ejercicios_cce_resueltos.py` (**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `0203` | 3 | discrepa (declarada) | 02/03 P |
| `0405` | 4 | discrepa (declarada) | 04/05 P |
| `0809p` | 1 | discrepa (declarada) | 08/09 P |
| `0809t` | 1 | discrepa (declarada) | 08/09 T |
| `0910` | 1 | coincide (sin revisar) | — |
| `1011p` | 1 | coincide (sin revisar) | — |
| `1011t` | 1 | discrepa (declarada) | 10/11 T |
| `1112t` | 1 | coincide (sin revisar) | — |
| `1213p` | 1 | coincide (sin revisar) | — |
| `1415t` | 1 | coincide (sin revisar) | — |
| `base` | 2 | coincide (sin revisar) | — |
| `diodos` | 15 | coincide (sin revisar) | — |
| `emisor` | 1 | coincide (sin revisar) | — |
| `mos_1112p` | 1 | discrepa (declarada) | 11/12 P (MOS) |
| `mos_p1` | 1 | discrepa (declarada) | MOS P1 |
| `mos_p2_1314t` | 1 | discrepa (declarada) | 13/14 T (MOS P2) |
| `mos_p3_1213t` | 1 | discrepa (declarada) | 12/13 T (MOS P3) |
| `mos_p4` | 1 | coincide (sin revisar) | — |

Discrepancias declaradas que no casan por nombre con ningún grupo: `Diodos P2 (v2)`

## CCE, transitorios resueltos

`tests/test_circuits_ejercicios_cce_transitorios.py` (**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `0203` | 1 | coincide (sin revisar) | — |
| `0405` | 1 | coincide (sin revisar) | — |
| `0809` | 1 | coincide (sin revisar) | — |
| `0809t` | 1 | coincide (sin revisar) | — |
| `1011p` | 2 | coincide (sin revisar) | — |
| `1112p` | 1 | discrepa (declarada) | 11/12 P |
| `1112t` | 1 | coincide (sin revisar) | — |
| `1213p` | 1 | discrepa (declarada) | 12/13 P |
| `1213t` | 1 | coincide (sin revisar) | — |
| `1314t` | 1 | discrepa (declarada) | 13/14 T |
| `1415t` | 1 | coincide (sin revisar) | — |
| `cil_p7` | 1 | discrepa (declarada) | C i L P7 |
| `condensadores` | 2 | discrepa (declarada) | D+C P4 |
| `dc_p1` | 1 | coincide (sin revisar) | — |
| `dc_p2` | 2 | discrepa (declarada) | D+C P2 |
| `dc_p3` | 1 | coincide (sin revisar) | — |
| `dc_p4` | 1 | discrepa (declarada) | D+C P4 |

Discrepancias declaradas que no casan por nombre con ningún grupo: `02/03 P`; `C i L P2 (= 04/05 P)`; `14-15 T (C i L P3)`

## AC2 (García), resolución manuscrita de autoría no comprobada

`tests/test_circuits_ac2_upc_garcia.py` (**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `a1` | 23 | coincide (sin revisar) | — |
| `a2` | 5 | discrepa (declarada) | A-fase; A-200 |
| `b` | 22 | coincide (sin revisar) | — |
| `c` | 3 | coincide (sin revisar) | — |
| `c1` | 6 | coincide (sin revisar) | — |
| `c2` | 21 | discrepa (declarada) | C-i2 |

## CCE 12-01-2024 (SIN solución oficial: no cuenta)

`tests/test_circuits_examen_cce_20240112.py` (**sin revisar** con la regla 11 del 2026-11-29: «coincide» no significa «resuelto por el motor»)

| Examen (grupo) | Pruebas | Estado | Discrepancias y parciales que casan |
|---|---|---|---|
| `p1a` | 5 | coincide (sin revisar) | — |
| `p1b` | 1 | coincide (sin revisar) | — |
| `p2` | 13 | coincide (sin revisar) | — |
| `p3a` | 1 | coincide (sin revisar) | — |
| `p3b` | 2 | coincide (sin revisar) | — |

## Total (sin el examen sin solución oficial)

| Estado | Grupos |
|---|---|
| coincide | 9 |
| coincide (sin revisar) | 45 |
| discrepa (declarada) | 40 |
| parcial | 5 |
| parcial; discrepa | 1 |
