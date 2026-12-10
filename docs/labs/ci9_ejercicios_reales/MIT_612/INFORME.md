# Informe · MIT_612 · MIT 6.012

Fecha: 2026-12-08 · Colección: MIT_612 · 15 casos intentados (máximo permitido).

## Recuento

| Estado | Nº | Casos |
|---|---|---|
| En alcance (intentados) | 15 | MIT-612-01 … MIT-612-15 |
| Coincide | 11 | 01, 02, 03, 04, 05, 07, 08, 09, 10, 11, 14 |
| Discrepa | 1 | 15 |
| Parcial | 3 | 06, 12, 13 |
| No soportado | 0 | — |
| Excluido | 0 | — |

Revisión del 2026-12-10: MIT-612-04 (`calc_dopado_desde_resistividad`) y MIT-612-14 (`calc_mos_canal` sin µ) pasan de no soportado a coincide. Más tarde, MIT-612-07 (`calc_bjt_gummel`) también.

Solo los 11 «coincide» cuentan como resueltos por el motor. Este conjunto valida únicamente
esos ejercicios, no el motor en general.

## Fuentes usadas

Se trabajaron los seis exámenes con solución oficial de la carpeta: examen 1 y 2 de F09,
S06 y S08. Los exámenes finales no se intentaron porque no hay solución oficial de ellos
en la carpeta (solo enunciados y hojas de fórmulas); si se hubieran catalogado serían
«excluido» por ese motivo.

## Qué queda pendiente

- **Finales** (`MIT6_012F09_final*.pdf`): sin solución oficial en la carpeta; no trabajados.
- **Apartados no cubiertos dentro de exámenes usados** (no suman al recuento):
  - ~~S06 e1 P1a-vi (φp = −0,36 V)~~: coincide desde el 2026-12-10 (`calc_potencial_equilibrio`, dopado neto).
  - ~~S08 e1 P1b-ii (VFB con Qox = −0,83 V)~~: coincide desde el 2026-12-10 (`calc_mos_estructura` con `phi_p` y `qox`).
  - S08 e1 P2a-iii (I₃ = 0,93 mA): la suma de corrientes y el área los hace el test.
  - S08 e2 P2a/b/d/e/f: invertir la curva ID-VDS para K y VGS, y las velocidades con μ que
    el enunciado no da.
  - F09 e2 P3e/f: tamaños de compuerta y potencia estática (la corriente subumbral que
    calcula el motor, 74,7 pA, no es la que da el enunciado, 15 nA).
  - F09 e2 P1c-iii Av ≈ −0,7: sin modelo de FET de grafeno.
  - F09 e2 P1a, P2 y las partes cualitativas de todos los exámenes: sin calculadora numérica.

## Carencias del motor detectadas (no se implementan aquí)

1. ~~No hay calculadora inversa de resistividad/conductividad a dopado~~: resuelto el 2026-12-10
   con `calc_dopado_desde_resistividad`; MIT-612-04 coincide.
2. ~~No hay inversión de datos de Gummel (iC, iB a vBE) a dopados del BJT~~: resuelto el
   2026-12-10 con `calc_bjt_gummel` (con δB); MIT-612-07 coincide.
3. ~~`calc_mos_canal` exige µ~~ (resuelto el 2026-12-10) aunque qN* no depende de µ; el enunciado de MIT-612-14 no da µ
   → MIT-612-14 no soportado.
4. ~~`calc_mos_estructura` no acepta carga fija~~ (resuelto el 2026-12-10) en el óxido junto con φm (solo `calc_vfb`, con
   dopado de puerta) → apartado ii de MIT-612-05.
5. ~~`calc_pn_potenciales` usa la concentración bruta~~ (resuelto el 2026-12-10 con `calc_potencial_equilibrio`, que usa el dopado neto) del lado p (2×10¹⁶) en vez del dopado neto
   (10¹⁶) para φ_p en una región compensada → apartado vi de MIT-612-01.
6. La calculadora de inversor CMOS ata las dos puertas a la entrada; no modela el inversor
   con puerta p fija en VGG del examen S08 e2 P3. Además el punto de trabajo de una salida
   CMOS sin carga tiene Jacobiano singular (hizo falta la terminación de 1 GΩ).
7. La derivada de gm del motor incluye (1+λVDS), mientras que las soluciones del curso usan
   gm = 2ID/(VGS−VT); de ahí la discrepancia −8,33 frente a −6,6 en MIT-612-15.

## Comprobaciones ejecutadas

Llamadas sueltas a las calculadoras públicas (`calc_semiconductor`, `calc_pn_potenciales`,
`calc_diodo_tramos_polarizado`, `calc_mos_estructura`, `calc_transporte`, `calc_mos_canal`,
`calc_inversor_cmos_vm`, `calc_mos_ps`, `calc_ohm_potencia`) y simulación AC de la red
`redes/MIT-612-15.net` con `parse_spice` + `solve_small_signal_ac`. No se ejecutó la suite
completa de tests. No se editó código del motor ni ficheros fuera de esta carpeta.
