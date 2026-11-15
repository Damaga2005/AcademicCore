# Circuitos: verificación contra los PDF oficiales (registro por PDF)

Fecha: 2026-11-15. **Alcance: este registro NO afirma que los 82 PDF estén examinados apartado a apartado.** Dice, PDF por PDF, qué se hizo realmente.

## Qué se ejecutó

* `python tools/verify_ocw_manifest.py <dir>`: descarga de los 6 zips de MIT OCW y los 6 PDF de TU Delft y comparación de huellas: **82/82 OK** (2026-11-15).
* Lectura del texto (`pdftotext`) o de las imágenes (`pdftoppm`) de los PDF indicados abajo, comparando con las cifras de los tests.
* Comprobación mecánica de presencia: las cifras de las líneas «impreso/oficial» de los tests de 6.013, 6.101, 6.622 y 6.003 que ya usan el motor aparecen en el texto de las soluciones del curso (presencia, no contexto): 0 ausentes salvo redondeos o cifras derivadas del propio test.

## Hallazgos de esta lectura (ya aplicados a los tests)

1. **6.622 PS5.1**: el PDF imprime R_jC = 1,2, R_CS = 0,2, R_SA = 1,2 °C/W y Tj ≤ 150 °C (TA no impresa). Con ellos 36,67 W y 50 W no son compatibles con una misma TA (TA = 10,7 °C con el primero → 53,6 W con el segundo). La versión anterior «deducía» R_SA = 0,8 y R_jC+R_CS = 1,4 para que cuadraran: **era un dato inventado**; ahora el apartado de 1 dispositivo es una DISCREPANCIA (`xfail` estricto) y el de 2 es «no soportado» (TA no impresa).
2. **6.622 PS5.3**: R_SA = 5,84 (impreso) vs 5,64 y I_pk = 14,89 vs 14,91: errores aritméticos del PDF (comprobado con sus propios datos).
3. **6.012 S08 e1 P3a** estaba marcado «no soportado» sin leer el enunciado (da N_D1 = 1e20, N_A3 = 1e17): ahora se mide, DISCREPANCIA (oficial 0,55 + 0,42 = 0,97 V con φ_n+ fijo; el motor 1,02 V). Igual causa en **Q1 fall05 P2b** (VFB −0,15 vs −0,173).
4. **6.012 S08 e1 P1b**: el enunciado da φ_m = 0,3 V y φ_p = −0,36 V: el dato no era «deducido a ciegas».
5. **Q1 fall05 P1**: el enunciado no da el perfil Na(x); el del test es ilustrativo (solo cualitativo).
6. **ET4252 Q2(a)**: la topología del puente (deducida de las ecuaciones) coincide con la figura de los 4 PDF.
7. **Tests nuevos** por esta lectura: `6012_pdf_motor` (5 OK, 1 DISC, 12 no soportado), `6622_evaluaciones_motor` (A10 y A5), `tudelft_et4252_motor` (Q2a ×4), `6013_6622_motor2`.

## Recuento de los 82 PDF (estado real)

| Estado | PDF |
|---|---|
| LEÍDO (texto o imagen) y comparado con tests | 25 |
| LEÍDO PARCIAL (solo algunos apartados/páginas) | 16 |
| NO RELEÍDO en esta sesión | 0 |
| COMPROBACIÓN MECÁNICA (presencia de cifras en el texto) | 7 |
| CLASIFICADO por términos o encabezados, sin leer entero | 34 |
| NO LEÍDO | 0 |

Ninguna cifra de esta tabla prueba corrección general del motor.

## Estado por PDF (82)

| PDF | Tipo | Estado de verificación | Detalle |
|---|---|---|---|
| `6-003-fall-2011/…d808779fba9b5c47_MIT6_003F11_S10q1_sol.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…ade605a10b342993_MIT6_003F11_F09q3_sol.pdf` | texto, 11 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…bac95a72abf391d5b30f_MIT6_003F11_sol03.pdf` | texto, 18 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…377f5a1891316cf3bf70_MIT6_003F11_sol08.pdf` | texto, 13 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…15a45901428fc_MIT6_003F11_S10final_sol.pdf` | texto, 13 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…9de799d7fbac39bbed4e_MIT6_003F11_sol14.pdf` | texto, 17 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…9c837714818f9ac0_MIT6_003F11_F09q2_sol.pdf` | texto, 14 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…fbb3b616fb2d8_MIT6_003F11_F09final_sol.pdf` | texto, 16 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…62284323410e91c7c1e8_MIT6_003F11_sol09.pdf` | texto, 11 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…81d543e48a085fcf8e7b_MIT6_003F11_sol06.pdf` | texto, 12 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…d61a4b3747e58ad16112_MIT6_003F11_sol01.pdf` | texto, 19 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…a0741f23c79f39da6d1f_MIT6_003F11_sol04.pdf` | texto, 15 p. | LEÍDO (texto) + MOTOR | HW4 P6: vo = vi/2 y H(s) = 1/(1+sL/R+s²LC) coinciden; `resolver_dc`, `resolver_laplace` (6003_motor) |
| `6-003-fall-2011/…32166b9686e89c4d411_MIT6_003F11_q1_sol.pdf` | texto, 7 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…ba7c87ca09fa1ceeaaff_MIT6_003F11_sol02.pdf` | texto, 17 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…145397fa2bf6bffe5223_MIT6_003F11_sol07.pdf` | texto, 9 p. | LEÍDO (texto) + MOTOR | HW7 P3: K = 8, T = 3,63/36,3 ms, ω = √3/RC coinciden; `ultimate_gain_routh`, `feedback`+`tf_to_zpk` (6003_motor) |
| `6-003-fall-2011/…3e7228a86d351bf3ab63_MIT6_003F11_sol05.pdf` | texto, 16 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…69946cf9213f033ee954_MIT6_003F11_sol12.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…0903019cfa97875c20b7_MIT6_003F11_sol13.pdf` | texto, 10 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…6f8a0844def67650_MIT6_003F11_F09q1_sol.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…1f50b5a5357e02c8_MIT6_003F11_S10q2_sol.pdf` | texto, 10 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…8b2710944a926f5a_MIT6_003F11_final_sol.pdf` | texto, 12 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…54f4fceef3ac20ceeec_MIT6_003F11_q2_sol.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…2c72f14657fc47acd2e5_MIT6_003F11_sol10.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…c4fcea7a0273b8028966_MIT6_003F11_sol11.pdf` | texto, 4 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-003-fall-2011/…d60cb332a73b1667461_MIT6_003F11_q3_sol.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de resistor/capacitor/inductor/op-amp/circuit (los «Ω» del texto son frecuencia DT): señales y sistemas abstractos, fuera del motor de circuitos |
| `6-012-fall-2005/…031c17ab2e600c3d4f2fe0291d8_final_soln.pdf` | ESCANEADO, 25 p. | LEÍDO PARCIAL (imagen) + MOTOR | P1 (50 Ω, R/200 = 25, 79 MHz), P2 (VFB −0,95, Ic 0,14 µA, 5,6 ps; VT' 0,25 con VBS directa: el motor la rechaza), P3 (gm 707 µS, VBIAS 1,22 V; Av 2,7e4 con gm8 = 40 µS impreso mal: DISCREPANCIA) leídos; P4 DRAM solo ojeado |
| `6-012-fall-2005/…5172cb3b011a7e6266b42648_q2_spr01_soln.pdf` | ESCANEADO, 14 p. | LEÍDO PARCIAL (imagen) + MOTOR | solo P1(a) Wp/Wn = 3,6 y P1(c) |Av| = 11,7 (fórmula sin 1+λVDS → DISCREPANCIA con el motor 14,6): resto NO releído |
| `6-012-fall-2005/…6dc39ca1d9f3f58465fb0_final_spr01_soln.pdf` | ESCANEADO, 19 p. | LEÍDO PARCIAL (imagen) + MOTOR | P1(b) (VT ≈ 0,7 V, µnCox ≈ 90 µA/V² de la figura), P2 (60 mW, RD < 6 kΩ, VO2 2,0–3 V, 1 V), P5(c)(d) leídos; resto no |
| `6-012-fall-2005/…3ff839b716cd93bdc228dec7_q1_spr01_soln.pdf` | ESCANEADO, 13 p. | LEÍDO (imagen) + MOTOR | P2, P3, P4, P5(d,e), P6(a): cifras coinciden; P1 y resto de P6 no releídos uno a uno |
| `6-012-fall-2005/…b55de8e341858c94bf4c1250c5c26a_q2_soln.pdf` | ESCANEADO, 21 p. | LEÍDO PARCIAL (imagen) + MOTOR | P1 (6,2e-7, 1e6, 0,27 V, 7,5e-7, 5,3e6 coinciden con q2_finales_motor; VT 0,11 de la figura C-V = DISCREPANCIA), P3 a–f por el motor (`pdf2_motor`), P4(a) 1,25e-12 J sin motor; P2 gráficas |
| `6-012-fall-2005/…03021e7630d3ec1402b78a6d55f072_q1_soln.pdf` | ESCANEADO, 13 p. | LEÍDO (imagen) + MOTOR | P1a-c, P2b (VFB −0,15: DISCREPANCIA con el motor −0,173), P3a-e, P4a-d: cifras coinciden; el perfil Na(x) de P1 es ilustrativo (el enunciado no lo da) |
| `6-012-fall-2009/…83a4329cecd4_MIT6_012F09_exam1_s06_sol.pdf` | texto, 4 p. | LEÍDO (texto) + MOTOR / no soportado | P1 a/b por el motor (0,96 S/cm, 1e4, −0,36 V, 1,04e6 Ω, 19,2 A/cm²); P2/P3 no soportado (aritmética sin enunciado transcrito) |
| `6-012-fall-2009/…353f8d4f1f121b8d_MIT6_012F09_exam1_sol.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR / no soportado | P1a/b, P2a por el motor; P1c/d/γ, P2b-g, P3 no soportado |
| `6-012-fall-2009/…e18c9257289f_MIT6_012F09_exam2_s06_sol.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR / no soportado | P3a (VFB −0,84) por el motor; P1, P2, P3b-d no soportado |
| `6-012-fall-2009/…a46f6fad856f_MIT6_012F09_exam1_s08_sol.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR / no soportado | P1a/b/c, P2a por el motor; P3a: DISCREPANCIA (0,97 oficial vs 1,02 del motor, φ_n+ = 0,55 fijo); P1c-diseño, P2c, P3b-f no soportado |
| `6-012-fall-2009/…fc457baf435c9bf7_MIT6_012F09_exam2_sol.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR / no soportado | P1a, P3a/b por el motor; P1c, P2, P3c-e no soportado |
| `6-012-fall-2009/…bfe3c693b4_MIT6_012F09_diagnostic_soln.pdf` | texto, 3 p. | LEÍDO (texto) + MOTOR / no soportado | P1 −10 vIN/22 y P2 por el motor; P3 R = 40 Ω impreso vs 20,4 del enunciado (no soportado: linealización libre); P4 no |
| `6-012-fall-2009/…7dbcc723b90a_MIT6_012F09_exam2_s08_sol.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR / no soportado | P2 a-d, P3 d/e por el motor; P1, P2e/f, P3 a-c/f no soportado |
| `6-013-spring-2009/…MIT6_013S09_sol_exam.pdf` | texto, 7 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P4 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-013-spring-2009/…MIT6_013S09_sol_pset02.pdf` | texto, 12 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de circuito (ondas, polarización, óptica, antenas, láser): fuera del motor |
| `6-013-spring-2009/…MIT6_013S09_sol_pset03.pdf` | texto, 7 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P3.1, P3.2, P3.3, P3.4 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-013-spring-2009/…MIT6_013S09_sol_pset04.pdf` | texto, 25 p. | LEÍDO (texto) + MOTOR | P3 b/c/d: 909 V, 818,2, 409,1 V, 285,1 V coinciden (`solve_linear_dc`, `solve_transient`); resto del PS4 no examinado |
| `6-013-spring-2009/…MIT6_013S09_sol_pset05.pdf` | texto, 8 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de circuito (ondas, polarización, óptica, antenas, láser): fuera del motor |
| `6-013-spring-2009/…MIT6_013S09_sol_pset06.pdf` | texto, 20 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P6 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-013-spring-2009/…MIT6_013S09_sol_pset07.pdf` | texto, 13 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P1(b)(c), P2(a) aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-013-spring-2009/…MIT6_013S09_sol_pset09.pdf` | texto, 7 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de circuito (ondas, polarización, óptica, antenas, láser): fuera del motor |
| `6-013-spring-2009/…MIT6_013S09_sol_pset11.pdf` | texto, 9 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de circuito (ondas, polarización, óptica, antenas, láser): fuera del motor |
| `6-013-spring-2009/…MIT6_013S09_sol_pset12.pdf` | texto, 2 p. | CLASIFICADO por búsqueda de términos (no leído entero) | 0 coincidencias de circuito (ondas, polarización, óptica, antenas, láser): fuera del motor |
| `6-013-spring-2009/…MIT6_013S09_sol_quiz01.pdf` | texto, 2 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P4 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-013-spring-2009/…MIT6_013S09_sol_quiz02.pdf` | texto, 2 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P2, P3, P4 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-101-spring-2007/…161b791a5a83bff1f2940_st07_ps1solution.pdf` | texto, 2 p. | LEÍDO (texto) | P1/P2 (0,430, 0,549 V, 59,9 y 119,7 mV), P3, P4 (50,5 Ω, 480/456 mW) coinciden con los tests con motor; P5 no releído |
| `6-101-spring-2007/…789f2445c34ab16c1626f_st07_ps5solution.pdf` | texto, 3 p. | COMPROBACIÓN MECÁNICA (no leído apartado a apartado) | las cifras impresas que usan los tests de P1 aparecen en el texto del PDF (presencia, no contexto); los tests de 6.013 usan el motor MNA/líneas en 9 de 10 pruebas (auditoría estática) |
| `6-101-spring-2007/…dbf102e7112e8d4cd9c73_st07_ps2solution.pdf` | texto, 3 p. | LEÍDO PARCIAL (texto) | P1 (BJT 6,0/3,0/1,5 V), P2 (3,9 sin(100t) mV), P3a leídos; contraste con tests mecánico, sin comprobar apartado a apartado |
| `6-101-spring-2007/…c2ef8d981d4644e3d261a_st07_ps2solutio1.pdf` | texto, 3 p. | LEÍDO PARCIAL (texto) | copia de ps2 (mismo contenido que st07_ps2solution) |
| `6-101-spring-2007/…6e94fc67f7885b36dcd52_st07_ps3solution.pdf` | texto, 3 p. | LEÍDO (texto) + MOTOR (test existente) | P1 (IBQ 15,5 µA, ICQ 2,8 mA, VCEQ 1,92 V; `calc_bjt_q`) y P4 JFET (VGS −1,30, ID 3,65 mA; `calc_jfet`) coinciden; P2/P3 dependen de la figura (no incluida): sin motor |
| `6-101-spring-2007/…f379809d99a3795d65b41_st07_ps4solution.pdf` | texto, 3 p. | LEÍDO (texto) + MOTOR (test existente) | P1 (VO = −12 V, Thevenin + op-amp ideal) coincide; P2/P3 son funciones de transferencia simbólicas sin cifras: sin motor |
| `6-622-spring-2023/…mit6_622_s23_assess01_sol.pdf` | ESCANEADO, 6 p. | LEÍDO (imagen), sin motor | A1: Pav = GVs²(π−2β+sin2β)/2π, kp = kd = √((π−2β+sin2β)/π), kθ = 1: fórmulas simbólicas sin cifra; el test histórico las comprueba con NumPy; sin calculadora de armónicos/factor de potencia en el motor |
| `6-622-spring-2023/…mit6_622_s23_assess02_sol.pdf` | ESCANEADO, 4 p. | LEÍDO (imagen), sin motor | A2: VC1 = −V2, V2/V1 = D/(1−D), V1 > 0: coincide con el test histórico (SymPy); `calc_dcdc` no incluye el convertidor zeta |
| `6-622-spring-2023/…mit6_622_s23_assess03_sol.pdf` | ESCANEADO, 4 p. | LEÍDO (imagen), sin motor | A3: I3 = (N3/R)(V1/N1+V2/N2) coincide con el test histórico; sin modelo de núcleo magnético en el motor |
| `6-622-spring-2023/…mit6_622_s23_assess04_sol.pdf` | ESCANEADO, 5 p. | LEÍDO (imagen), sin motor | A4: V2/V1 = D/((1+N1/N2)D−N1/N2), D < 0,5 con N1 = N2: coincide con el test histórico; sin convertidor con inductor con toma en el motor |
| `6-622-spring-2023/…mit6_622_s23_assess05_sol.pdf` | ESCANEADO, 6 p. | LEÍDO (imagen) + MOTOR | A5: Tj = 141,22 °C por `calc_red_termica` |
| `6-622-spring-2023/…mit6_622_s23_assess06_sol.pdf` | ESCANEADO, 4 p. | LEÍDO PARCIAL (imagen) | A6(b): implementación de interruptores (cualitativo): sin motor |
| `6-622-spring-2023/…mit6_622_s23_assess07_sol.pdf` | ESCANEADO, 4 p. | LEÍDO PARCIAL (imagen) | A7: 300 V, 212 V, ~1,31 A en casilla; enunciado no leído: sin motor |
| `6-622-spring-2023/…mit6_622_s23_assess08_sol.pdf` | ESCANEADO, 4 p. | LEÍDO PARCIAL (imagen) | A8: ecuaciones promediadas simbólicas: sin motor |
| `6-622-spring-2023/…mit6_622_s23_assess10_sol.pdf` | ESCANEADO, 6 p. | LEÍDO (imagen) + MOTOR | A10: R=1, L=63,7 µH, C=15,91 µF, Q0=1/2, Q0<0,92, rE=−40, R‖rE=1,02: coinciden (`solve_ac`); rE y R‖rE no soportado |
| `6-622-spring-2023/…mit6_622_s23_ps00_sol.pdf` | texto, 4 p. | LEÍDO (texto) + MOTOR | PS0.1: t1 69,9 µs, 3640,68/1820 A, −8954/−56406, Q 0,34, 72,9 J coinciden; Q y E no soportado |
| `6-622-spring-2023/…mit6_622_s23_ps01_sol.pdf` | texto, 6 p. | LEÍDO PARCIAL (texto) | PS1.2 (5,72+j12,82, 14,04∠65,96°, 12,11 A, 0,407, 172 µF) coincide con el test con motor; PS1.1/1.3/1.4 refieren a KPVS (no incluido) |
| `6-622-spring-2023/…mit6_622_s23_ps02_sol.pdf` | texto, 6 p. | LEÍDO PARCIAL (texto) | PS2.1 (D = 0,733/0,85) coincide con el test con motor; PS2.4 sin datos impresos; PS2.3/2.5 mecánico |
| `6-622-spring-2023/…mit6_622_s23_ps03_sol.pdf` | texto, 7 p. | CLASIFICADO por encabezados (no leído entero) | encabezados: problemas KPVS (enunciado no incluido en OCW), magnéticos, armónicos/PWM, filtros EMI: sin calculadora o sin datos impresos |
| `6-622-spring-2023/…mit6_622_s23_ps04_sol.pdf` | texto, 6 p. | LEÍDO PARCIAL (texto) | PS4.1 (Vc ≥ 12,5 V; 11,1 V) y PS4.2 (D = 5/6, tensión 7,2 P frente a 4 P) leídos: sin calculadora de forward/SEPIC aislado con razón de espiras en el motor |
| `6-622-spring-2023/…mit6_622_s23_ps05_sol.pdf` | texto, 4 p. | LEÍDO (texto) + MOTOR / DISCREPANCIAS | PS5.3 R_SA 5,84 vs 5,64 y I_pk 14,89 vs 14,91 son errores aritméticos del PDF (comprobado); PS5.1: datos impresos 1,2/0,2/1,2 contradicen los 36,67/50 W (CORREGIDO el dato «deducido» antiguo); PS5.2 no soportado |
| `6-622-spring-2023/…mit6_622_s23_ps06_sol.pdf` | texto, 4 p. | CLASIFICADO por encabezados (no leído entero) | encabezados: problemas KPVS (enunciado no incluido en OCW), magnéticos, armónicos/PWM, filtros EMI: sin calculadora o sin datos impresos |
| `6-622-spring-2023/…mit6_622_s23_ps07_sol.pdf` | texto, 7 p. | CLASIFICADO por encabezados (no leído entero) | encabezados: problemas KPVS (enunciado no incluido en OCW), magnéticos, armónicos/PWM, filtros EMI: sin calculadora o sin datos impresos |
| `6-622-spring-2023/…mit6_622_s23_ps08_sol.pdf` | texto, 4 p. | LEÍDO PARCIAL (texto) | PS8.1 modelo promediado simbólico: sin motor |
| `6-622-spring-2023/…mit6_622_s23_ps09_sol.pdf` | texto, 3 p. | CLASIFICADO por encabezados (no leído entero) | encabezados: problemas KPVS (enunciado no incluido en OCW), magnéticos, armónicos/PWM, filtros EMI: sin calculadora o sin datos impresos |
| `6-622-spring-2023/…mit6_622_s23_ps10_sol.pdf` | texto, 3 p. | LEÍDO PARCIAL (texto) | PS10.1: D ∈ [0,4; 0,5] e IL ∈ [5; 10] A coinciden con `calc_dcdc` (`6622_pdf_motor`); PS10.2/10.3 leídos (asíntotas, sin valores): sin motor |
| `tudelft/…ingle_phase_rectifier__with_solutions_.pdf` | texto, 4 p. | LEÍDO (texto) | HW1: Vd = 1,35·VLL − 3ωLsId/π y THD = 0,311 (aritmética en el test, coincide); sin calculadora del motor para rectificadores |
| `tudelft/…2._DC-DC_converters__with_solutions_.pdf` | texto, 5 p. | LEÍDO (texto) + MOTOR (test existente) | HW2 P1.1 (78,75/156,25 µH) y P1.2 (D 0,443/0,224) coinciden y se contrastan con `calc_dcdc` (DCM/CCM); P1.3 (16,111 µF, t1 15,37 µs, t2 24,567 µs) y P2 (D = 0,7) sin motor (aritmética) |
| `tudelft/…Answers_Exam_ET4252_20070830.pdf` | texto, 14 p. | LEÍDO PARCIAL (texto+figura) + MOTOR | Q2(a): figura y corrientes coinciden (`solve_nonlinear_dc`); Q1 VCO/Q2(b)/Q3 sin calculadora |
| `tudelft/…Answers_Exam_ET4252_20080123.pdf` | texto, 14 p. | LEÍDO PARCIAL (texto+figura) + MOTOR | Q2(a): figura y corrientes coinciden (`solve_nonlinear_dc`); Q1 VCO/Q2(b)/Q3 sin calculadora |
| `tudelft/…Answers_Exam_ET4252_20080828.pdf` | texto, 14 p. | LEÍDO PARCIAL (texto+figura) + MOTOR | Q2(a): figura y corrientes coinciden (`solve_nonlinear_dc`); Q1 VCO/Q2(b)/Q3 sin calculadora |
| `tudelft/…Answers_Exam_ET4252_20090121.pdf` | texto, 14 p. | LEÍDO PARCIAL (texto+figura) + MOTOR | Q2(a): figura y corrientes coinciden (`solve_nonlinear_dc`); Q1 VCO/Q2(b)/Q3 sin calculadora |

## Qué NO está hecho

* Los PDF marcados «CLASIFICADO» (34) se clasificaron por búsqueda de términos o por encabezados, **no se leyeron enteros**: 6.003 y 6.013 sin circuito (señales, ondas, óptica), y 6.622 ps03/04/06/07/09/10, cuyos problemas remiten a KPVS (enunciado no incluido en OCW). «COMPROBACIÓN MECÁNICA» (7): solo presencia de cifras en el texto.
* Los exámenes escaneados de 6.012 (otoño 2005) q2, final y final_spr01/q2_spr01 se han contrastado solo en las páginas citadas arriba (parciales).
* Los PDF de UPC/CCE/TC/AC2, los libros y el resto de fuentes **no están en el manifiesto de 82 PDF** y no se han descargado ni recontrastado.
* Sigue sin existir calculadora para: ley de la unión, Poisson con ρ(x) arbitraria, armónicos/PWM, magnéticos, VCO LC, translineales, vías térmicas.
