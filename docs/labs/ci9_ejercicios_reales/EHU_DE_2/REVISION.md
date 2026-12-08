# Revisión de la primera pasada EHU_DE con el motor actual

Fecha: 2026-12-08 (revisión pedida el 2026-12-07).
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.
Primera pasada: `docs/labs/ci9_ejercicios_reales/EHU_DE/CATALOGO.md` (no editada).
Motor: `src/academic_core/domain/circuits/` de este worktree, con los dos
defectos corregidos el 2026-12-07: `rd` del diodo en inversa (`DivisionByZero`)
y sellado del punto de trabajo no lineal con potencia nula.

## Método

Cada caso se ha vuelto a ejecutar con la misma llamada transcrita en la primera
pasada (mismos datos del enunciado, misma convención de la solución oficial).
La ejecución se hace con `PYTHONPATH=src` y un script temporal fuera del
repositorio; aquí se reproduce el import y la llamada exactos de cada caso.

## Resumen

| Caso | Estado 1.ª pasada | Estado actual | ¿Cambia? |
|---|---|---|---|
| EHU-SEM-02 | parcial | parcial | no |
| EHU-SEM-06 | parcial | parcial | no |
| EHU-DIO-05 | parcial | parcial | no |
| EHU-FET-05 | parcial | parcial | no |
| EHU-SEM-03 | no soportado | no soportado | no |
| EHU-SEM-04 | no soportado | no soportado | no |
| EHU-DIO-02b | no soportado | **coincide** | **sí** |
| EHU-DIO-13 | no soportado | no soportado | no |
| EHU-BJT-06 | no soportado | no soportado | no |
| EHU-FET-01 | no soportado | no soportado | no |

**Cambio: 1 de 10** (EHU-DIO-02b, por la corrección de `rd` en inversa).
Las otras nueve conservan estado y motivo: el motor no ha cambiado en lo que
les faltaba (generación-recombinación, inversa de la resistividad, extracción
de parámetros, parámetros del BJT, diseño inverso del JFET).

---

## EHU-SEM-02 (parcial → parcial)

- **Llamada**: `fs.calc_portadores("Si", "300 K", "1e17 cm-3", "1e18 cm-3", ni="1.5e10 cm-3")`
  (`fisica_semiconductores`).
- **Motor**: `p = 9.00000000000000111·10¹⁷ cm⁻³`, `n = 111.1111111111110974 cm⁻³`,
  tipo P, aviso «E_F a menos de 3kT de una banda: degenerado, Boltzmann no vale».
- **Oficial (fila 300 K)**: `p = 9·10¹⁷ cm⁻³`, `n = 111 cm⁻³`.
- **Estado**: **parcial** (sin cambio). Solo es verificable la fila de 300 K;
  el motor no acepta el porcentaje de ionización ni `ni(T)` de la tabla a
  `T ≠ 300 K`, y la fila `>500 K` no es numérica.

## EHU-SEM-06 (parcial → parcial)

- **Llamada**: `cd.calc_semiconductor(t="300 K", nd="0", na="0", ni="1.5e16", mu_n="0.135", mu_p="0.048")`
  (`calc_dispositivos`).
- **Motor**: `ρ = 2273.773797617764 Ω·m`; `R = ρL/A = 2273.773797617764·0,01/5·10⁻⁷ = 45,475 MΩ`.
- **Oficial**: `R_oscuridad = 45,5 MΩ`.
- **Estado**: **parcial** (sin cambio; −0,054 %). El motor solo produce `ρ`;
  el paso a `R` lo hace el test, y `τ` a alta inyección, el exceso, `R`
  iluminada y el transitorio no tienen calculadora.

## EHU-DIO-05 (parcial → parcial)

- **Llamada**: `ln = lp = sc.calc_difusion_minoritarios("50 cm2/s", "2 us", "0 cm-3", ["0 m"]).valor["L"]`;
  `dx.calc_is_diodo("50 cm2/s", "50 cm2/s", f"{ln} m", f"{lp} m", "6.25e16 cm-3", "6.25e15 cm-3", "1e-2 cm2", ni="2.5e13 cm-3", v="0.6 V", vt="25 mV")`.
- **Motor**: `L = 1·10⁻⁴ m` (100 µm), `I_S = 8.811971487·10⁻⁷ A = 0,8812 µA`.
- **Oficial**: b) `I_SAT = 0,88 µA`.
- **Estado**: **parcial** (sin cambio; +0,14 %). (b) coincide; (a), la fracción
  electrónica `1/11`, no es una salida del motor.

## EHU-FET-05 (parcial → parcial)

- **Llamada**: `cd.calc_jfet(idss="3 mA", vp="2.4 V", rs="470 ohm", rd="12 kohm", vcc="30 V")`.
- **Motor**: `I_D = 1.4980149348·10⁻³ A`, `V_GS = −0.7040670 V`, `V_DS = 11.3197538 V`,
  `g_m = 1.7665969·10⁻³ S`, región saturación.
- **Oficial**: `V_GS = −0,71 V`, `V_DS = 11,3 V`, `I_D = 1,5 mA`, `A_v = −21,13`.
- **Estado**: **parcial** (sin cambio). El punto Q coincide (`I_D` −0,13 %,
  `V_GS` −0,84 %, `V_DS` +0,18 %); `A_v` no la devuelve `calc_jfet` (solo `gm`)
  y la figura no permite saber si `RS` está desacoplado.

## EHU-SEM-03 (no soportado → no soportado)

- **Llamada**: ninguna.
- **Estado**: **no soportado** (sin cambio). No hay calculadora de régimen
  estacionario con generación óptica (`G·τ`) ni de decaimiento del exceso de
  portadores; el motor calcula equilibrio, difusión de minoritarios y
  conmutación por control de carga.

## EHU-SEM-04 (no soportado → no soportado)

- **Llamada**: ninguna.
- **Estado**: **no soportado** (sin cambio). Sigue faltando la calculadora
  inversa `ρ → N`: `movilidad` y `calc_resistencia_barra` van de dopaje a
  movilidad/resistividad, no al revés. `µp` sale de gráficas del texto.

## EHU-DIO-02b (no soportado → **coincide**)

- **Llamada**: la de EHU-DIO-02 con `v="-10 V"`:
  `dx.calc_is_diodo("6 cm2/s", "15 cm2/s", f"{ln} m", f"{lp} m", "1e18 cm-3", "1e14 cm-3", "0.5 cm2", ni="1.5e10 cm-3", v="-10 V", vt="25 mV")`,
  con `ln`, `lp` de `sc.calc_difusion_minoritarios` (`6 cm2/s`/`0.5 ms` y `15 cm2/s`/`50 us`).
- **Motor**: `I_S = 9.872615638·10⁻¹¹ A`, `I = −9.872615638·10⁻¹¹ A`,
  `r_d = 1.322210314·10¹⁸² Ω` (sin excepción).
- **Oficial**: `I(−10 V) = −9,86·10⁻¹¹ A`.
- **Tolerancia**: 2 %, la misma de EHU-DIO-02 (la solución oficial da 2-3 cifras
  y usa `V_T = 25 mV`); desviación +0,128 %.
- **Estado**: **coincide**. La corrección de `rd` en inversa elimina el
  `DivisionByZero` y el motor devuelve ya la corriente pedida (−`I_S`).

## EHU-DIO-13 (no soportado → no soportado)

- **Llamada intentada**: `md.calc_ajuste_linealizado("exponencial", x, y)` con los dos puntos del enunciado.
- **Motor**: excepción `EntradaInvalida`: «x: se necesitan al menos 3 valores».
- **Estado**: **no soportado** (sin cambio). La calculadora de ajuste
  exponencial existe pero exige ≥3 puntos y ajusta `y = p·e^{q·x}`, no
  `I = I_0[e^{V/(mV_T)} − 1]`; con solo 2 puntos no puede extraer `m` e `I_0`,
  y el modelo lineal (`V_γ`, `R_f`) del apartado b no tiene calculadora.

## EHU-BJT-06 (no soportado → no soportado)

- **Llamada**: `cf.calc_bjt_base_corta("1e18 cm-3", "1e15 cm-3", "1e16 cm-3", "3 um", "2 um", "5 cm2/s", "7 cm2/s", ni="1.5e10 cm-3", vt="25 mV")`.
- **Motor**: solo `β_F = 1071.4285714` (y concentraciones de equilibrio).
- **Oficial**: `γ = 0,9953`, `α_T = 0,9992`, `α = 0,9945`, `β = 180,94`, `I_C0 = −1,08·10⁻¹¹ A/cm²`.
- **Estado**: **no soportado** (sin cambio). El modelo no produce `γ`, `α_T`,
  `α` ni `I_C0`, y su `β_F` difiere unas 5,9 veces del `β` oficial.

## EHU-FET-01 (no soportado → no soportado)

- **Llamada**: ninguna.
- **Estado**: **no soportado** (sin cambio). `calc_jfet` resuelve el punto Q con
  `RD`/`RS` dados; no hay diseño inverso para JFET (sí `calc_mos_diseno` para MOS).
  Verificar los valores oficiales metiéndolos al motor sería usar la respuesta
  como entrada.

---

## Sin cambio de estado: por qué

Los dos defectos corregidos afectan a `r_d` del diodo en inversa y al sello del
punto de trabajo no lineal con potencia nula. De los diez casos revisados, solo
EHU-DIO-02b pasaba por `r_d` en inversa fuerte; ninguno pasa por un punto de
trabajo de potencia nula (el caso FET-05 resuelve un OP con potencia no nula).
