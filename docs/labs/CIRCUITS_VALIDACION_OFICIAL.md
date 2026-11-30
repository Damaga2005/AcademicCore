# Circuits Lab: validación del motor contra soluciones oficiales (AGENTS.md, regla 11)

Catálogo vivo. Cada fila: el **motor** resuelve el ejercicio y se compara con la cifra impresa en la solución oficial. Solo cuenta lo que ejecuta el motor; los tests con oráculos propios (p. ej. `test_circuits_mit_ocw_6012_q1_*.py` sin sufijo `_motor`) NO cuentan aquí.

Reproducir: `PYTHONPATH=src python -m pytest tests/test_circuits_mit_ocw_6012_q1_spr01_motor.py tests/test_circuits_mit_ocw_6012_q1_fall05_motor.py tests/test_circuits_calc_dispositivos_fisica.py -q -p no:cacheprovider`

| Examen (solución oficial) | Apartados | Motor resuelve y coincide | Discrepancia | No soportado |
|---|---|---|---|---|
| MIT 6.012 Quiz 1, primavera 2001 (`q1_spr01_soln.pdf`) | 9 (P1(a)-(c), P1(d), P2-P6) | 9 | 0 | 0 |
| MIT 6.012 Quiz 1, otoño 2005 (`q1_soln.pdf`) | 9 grupos | 4 (P1a, P1b, P3(a)-(c), P4(a)-(d)) | 1 (P2b: oficial −0,15 V, motor −0,173 V; `xfail` estricto) | 4 (P1(c)-(h), P1(i)-(k), P2(a), P3(d)(e): sin gradientes de barra, croquis, cualitativos) |

Fichero de motor para Quiz 2 y finales: `tests/test_circuits_mit_ocw_6012_q2_finales_motor.py` (catálogo por apartado dentro del test; se cuenta con `test_catalogo_cuenta_honestamente`).

| Examen (solución oficial) | Apartados catalogados | Motor resuelve y coincide | Discrepancia (`xfail` estricto) | No soportado |
|---|---|---|---|---|
| MIT 6.012 Quiz 2 primavera 2001 | 9 | 3 (P1a, P4, P5 τ/Qp/Cdif) | 1 (P1c |Av|: oficial 11,7, motor 14,6) | 5 |
| MIT 6.012 Quiz 2 otoño 2005 | 6 | 2 (P1 lineal, P1 saturación) | 1 (P1 VT: figura 0,11 V, motor ≈0,075 V) | 3 |
| MIT 6.012 Final primavera 2001 | 9 | 1 (P5a) | 2 (P5b Av: −1,2 vs −1,82; P5c fH: 4,4 vs 4,77 GHz) | 6 |
| MIT 6.012 Final otoño 2005 | 10 | 5 (P1 Av/Rin, P1 fH, P2c, P2e, P3 gm6) | 0 | 5 |
| **Total (4 exámenes)** | **34** | **11** | **4** | **19** |

Las discrepancias de Av y fH del Final primavera 2001 y de |Av| del Quiz 2 vienen de que la solución oficial omite el factor (1+λ·VDS); los tests antiguos ya lo documentaban. No se ha cambiado el motor para que coincida.

Ficheros de motor para el resto de MIT 6.012 y para MIT 6.003 (catálogo por apartado dentro de cada test, contado por `test_catalogo_cuenta_honestamente`):

| Fichero | Apartados catalogados | Motor resuelve y coincide | Discrepancia | No soportado |
|---|---|---|---|---|
| `test_circuits_mit_ocw_6012_examenes_motor.py` (diagnóstico F09, examen 1 S06, exámenes 1/2 S08, 1/2 F09, examen 2 S06 P3a) | 24 | 14 | 0 | 10 (diag P3, diseño del diodo de base corta, ley de la unión, Poisson con ρ(x), linealización libre, v. de saturación, etc.) |
| `test_circuits_mit_ocw_6003_motor.py` (HW7 P3, HW4 P6; HW9 P5, HW4 P4 y el resto, señales abstractas) | 7 | 4 | 0 | 3 |

Límites de estos dos ficheros: (1) las cifras oficiales de los PDF de 6.012 otoño 2009 y de q1 fall05 / q1 spr01 se **recontrastaron el 15-11-2026** (ver `CIRCUITS_VERIFICACION_PDF.md`); las de q2 y finales de otoño 2005 no se releyeron; (2) en el examen 1 S08 P1(b) el enunciado da φ_m = 0,3 V y φ_p = −0,36 V (los dopados que se pasan al motor los reproducen); en el examen 2 S06 P3(a) VFB = −(0,54 + 0,3) coincide con la solución; (3) el motor usa q = 1,602e-19 C y las soluciones 1,6e-19 C: las corrientes de difusión se comparan con tolerancia relativa 2e-3 (0,14 % de esa diferencia); (4) en examen 2 S08 P2 la longitud L del canal no la fija el enunciado (los resultados no dependen de L); (5) K y dopados «que salen del examen» se buscan con el motor por bisección (`_bisect`), no se copian de la solución.

Calculadoras ampliadas en esta entrega: `calc_vfb` (`phi_decada`, `qox`/`tox`), `calc_transporte` (`portador="n"`), `calc_mos_canal` (salida `vL`).

## Inventario estático del resto (herramienta `tools/audit_motor_en_tests.py`)

Qué mide: cuántas pruebas de cada fichero llaman, directa o por una función auxiliar, a un nombre importado de `academic_core`. **No** comprueba que el esperado sea la cifra oficial ni que el resultado coincida. Resultado del 15-11-2026 sobre 30 ficheros de MIT y UPC (405 pruebas): 253 con motor, 152 sin motor (parte de ellas son los propios ficheros `_motor` nuevos y los ficheros de oráculo propio ya sustituidos).

| Bloque | Con motor / pruebas | Estado frente a la regla 11 |
|---|---|---|
| MIT 6.012 Q1/Q2/Final (6 exámenes), `examenes_motor`, 6.003 `_motor` | ver catálogos arriba | **Validado por el motor** con cuenta (OK / discrepancia / no soportado). Los ficheros antiguos sin sufijo `_motor` (6012, 6012_examenes, 6012_q1/q2/final, 6003, 6003_ampliacion, 6003_examenes) siguen en el repo como historial y **no cuentan** |
| `test_circuits_motor_vs_ocw_6012.py` | 21/21 | El motor resuelve circuitos MOS/CMOS de 6.012; **no auditado** que cada esperado sea la cifra oficial |
| MIT 6.101 (`6101`, `6101_ps5`) | 14/17 | PS1-PS4 comparan el motor con la cifra impresa; PS5 P2-P4 son aritmética/álgebra impresa sin figura (**sin motor**). Sin catálogo con cuentas |
| MIT 6.013 (`6013`, `_ampliacion`) | 15/30 | Líneas/Smith/MNA sí con motor; electromecánica, ondas y óptica (14 pruebas) **fuera del alcance del motor**. Sin catálogo con cuentas |
| MIT 6.003 (`6003`, `_ampliacion`, `_examenes`) | 11/37 | Solo los problemas con circuito/lazo van por motor (ver `6003_motor`); el resto es señales abstractas, **no soportado** |
| MIT 6.622 (`6622`, `_ampliacion`, `_evaluaciones`) | 16/45 | Convertidores/fasores con motor; térmica, magnéticos, armónicos y PWM con NumPy/SymPy (**sin motor**). Sin catálogo con cuentas |
| UPC/ETSETB/CCE (`ac2_upc_garcia`, `parciales_ac_resueltos`, `examenes_tc_resueltos`, `ejercicios_cce_resueltos`, `ejercicios_cce_transitorios`, `examen_cce_20240112`) | 124/141 | La mayoría ya resuelve con el motor (directo o por `tests/_cce_red.py`) y compara con la cifra oficial redondeada. Pruebas sin motor (17): ngspice externo (saltadas aquí: ngspice no instalado), SymPy puro y comprobaciones de inventario |

Discrepancias de UPC/ETSETB/CCE frente a la cifra oficial (regla 11): 40 de las 46 declaradas (`DISCREPANCIAS` de cada fichero) se miden como `xfail` estricto (motor frente a la cifra IMPRESA; si el motor pasara a coincidir, la prueba falla). 6 no son medibles y constan con su motivo.

| Fichero de discrepancias | Declaradas | Medibles → `xfail` estricto (pruebas) | No medibles |
|---|---|---|---|
| `test_circuits_upc_discrepancias_oficial_cce_transitorios.py` | 9 | 9 (13 cifras) | 0 |
| `test_circuits_upc_discrepancias_oficial_cce_resueltos.py` | 10 | 9 (17 pruebas) | 1 (02/03 P: «ninguna fuera de redondeo») |
| `test_circuits_upc_discrepancias_oficial_tc.py` | 16 | 13 (17 cifras) | 3 (F1819-P4 y F1920-P4: forma general que incluye el caso sin ceros; R20-P5: transcripción ambigua) |
| `test_circuits_upc_discrepancias_oficial_parciales.py` | 8 | 7 (10 cifras) | 1 (P2223-P2a: dentro de la última cifra impresa) |
| `test_circuits_upc_discrepancias_oficial_ac2.py` | 3 | 2 (A-fase, A-200) | 1 (C-i2: corchete cortado en el escaneo) |
| **Total** | **46** | **40** | **6** |

Los tests originales de esos cinco ficheros siguen en el repo (acotan la diferencia o reproducen la aproximación de la solución); ya no son la única referencia de las discrepancias. Aún **no existe un catálogo único** (en alcance / coincide / discrepa / no soportado) por examen para UPC; las cifras que sí coinciden están dentro de los tests originales sin recuento por apartado. **Actualización 2026-11-28:** `docs/labs/CIRCUITS_UPC_CATALOGO.md`, generado por `python tools/catalogo_upc.py --write` desde el resultado real de pytest: 99 grupos (examen o parte de examen; no apartado) de los cinco ficheros con solución, **59 coinciden, 40 con discrepancia declarada, 0 fallos**; el examen CCE 12-01-2024 se lista aparte (sin solución oficial). La asociación de discrepancias por nombre es aproximada y lo que no casa se lista, no se oculta.

Otras desviaciones abiertas:
* `ac2_upc_garcia`: la autoría de la solución manuscrita no está comprobada (ver su docstring). `examen_cce_20240112`: **no tiene solución oficial** (los esperados son una resolución a mano propia): **no cuenta** como validación contra solución oficial.
* Resueltos o no, ningún bloque de esta tabla prueba corrección general del motor.

Fichero adicional MIT 6.622 térmico / 6.013 PS4.3(a): `test_circuits_mit_ocw_6622_6013_motor.py` — 6 apartados (corregido tras leer el PDF): 1 coincide (6.013 PS4.3a), 3 discrepancias `xfail` estrictas (6.622 PS5.1 con 1 dispositivo: los datos impresos 1,2/0,2/1,2 no son compatibles con 36,67 W y 50 W a la vez; PS5.3 I_pk 14,89 frente a 14,91 A y R_SA 5,84 frente a 5,64 K/W: errores aritméticos del propio PDF), 2 no soportados (PS5.1 con 2 dispositivos por TA no impresa; PS5.2 conducción de vías).

**MIT 6.101 PS5 P2–P4:** siguen sin motor y se clasifican como **no soportado**: el zip de OCW solo trae la solución, sin figura, y la topología no se puede reconstruir sin ambigüedad.

Reproducir el inventario: `python tools/audit_motor_en_tests.py tests/test_circuits_mit_ocw_*.py tests/test_circuits_ac2_upc_garcia.py ...`.

> **Verificación contra los PDF (2026-11-15):** ver `docs/labs/CIRCUITS_VERIFICACION_PDF.md` (82 huellas OK; estado real por PDF, hallazgos y lo que NO se examinó). Corrige: 6.622 PS5.1 (el «dato deducido» era inventado), 6.012 S08 e1 P3a (no era «no soportado») y otros.

## Entrega 15-11-2026 (2): 6.013 PS4.3, 6.622 PS0.1/A10, TU Delft ET4252 Q2(a), libros

Ficheros nuevos (todos `PYTHONPATH=src:. python -m pytest <fichero>`; resultados en la sección «Comprobado» del informe de la sesión):

| Fichero | Apartados | Coincide con el motor | Discrepa | No soportado |
|---|---|---|---|---|
| `test_circuits_mit_ocw_6013_6622_motor2.py` | 10 (6.013 PS4.3 b/c/d, 6.622 PS0.1) | 8: 6.013 (b) Vm = 909 V (`solve_linear_dc`), (c) ρ_fm = 818,2 ε/d y (d) Vm0 = 409,1 V / Vp = 285,1 V (`solve_linear_dc` + `solve_transient`); 6.622 PS0.1 t1 = 69,9 µs, I_max 3640 / 1820 A (`solve_transient` L‖C) y polos −8954/−56406 (`resolver_laplace`) | 0 | 2 (Q = 0,34; E = 72,9 J: sin calculadora) |
| `test_circuits_tudelft_et4252_motor.py` | 7 | 4: puente de diodos de Q2(a) de los 4 exámenes (`solve_nonlinear_dc`, tolerancia 1 %) | 0 | 3 (Q1 VCO ×4, Q2(b) ×4, Q3 ×4: sin calculadora o sin figura) |
| `test_circuits_mit_ocw_6622_evaluaciones_motor.py` | 7 | 2: A10 |Hi(jw0)| y umbral Q0 < 0,92 (`solve_ac`) | 0 | 5 (A10b, A2 zeta, A4 toma, A3 3 devanados, A1/A5–A8) |

Límites: (1) 6.013 (c): el motor da Vm y la densidad de carga se obtiene con la relación de Gauss de una línea (post-proceso en el test, no un módulo del motor); (2) 6.622 PS0.1 y A10: la topología se deduce de lo impreso; (3) ET4252 Q2(a): la topología del puente **coincide con la figura impresa** (verificado en los 4 PDF) y el Newton del motor necesita 1 GΩ nodo→masa (como el GMIN de SPICE) y `limit_junctions=True` porque parte de 0 V con el Jacobiano singular; (4) los PDF de 6.013 PS4, 6.622 PS0/PS5/A10 y ET4252 (Q2a) se contrastaron el 15-11-2026; la topología del puente de ET4252 coincide con la figura de los 4 PDF.

**Herramienta de auditoría mejorada** (`tools/audit_motor_en_tests.py`): ahora sigue (a) ayudas importadas de otros `tests/test_*.py`, (b) `from tests import modulo as T` y (c) alias de módulo (`B = T.B`). Antes contaba como «sin motor» pruebas que sí lo usaban a través de esas ayudas. Resultado sobre `tests/test_circuits_*.py` (15-11-2026): 5644 pruebas, 5362 con motor, 282 sin motor (medida **sintáctica**; no dice que el esperado sea oficial). Cifras por fichero relevantes: Boix–Rull 31/38, Mujal–Marín CA 63/69, CC 7/8, Altet 6/7 y Altet ngspice 3/7, TU Delft ET4119 2/4, ET4252 3/17, ficheros de discrepancias UPC 59/64 (la prueba restante de cada uno es el recuento del catálogo). Los totales de «405 pruebas: 253/152» de más arriba están **desfasados** respecto a esta herramienta.

Libros (Boix–Rull, Mujal–Marín, Altet): ya llaman al motor para la mayoría de sus problemas y comparan con la solución impresa del libro (Boix–Rull tiene `CASOS`/`ARITM`/`FUERA`/`DISCREPANCIAS`). **No** se ha rehecho aquí su catálogo con cuentas (en alcance / coincide / discrepa / no soportado) ni se ha comprobado apartado a apartado que cada esperado sea la cifra impresa.

**Pendiente (MIT/UPC):** resto de 6.013 (electromecánica/ondas/óptica: fuera del motor), de 6.622 (magnéticos PS3, armónicos/PWM PS6–PS7, convertidor zeta y con toma, 3 devanados: sin calculadora) y de 6.101/6.003 señales; sin catálogo con cuentas por apartado para 6.101 y el resto de 6.013/6.622. **Pendiente (otros):** TU Delft ET4252 Q1/Q2(b)/Q3 y ET4119 (aritmética sin calculadora), catálogo por apartado de los libros y de UPC, y otros ficheros fuera de MIT/UPC.

## Entrega 16-11-2026: lectura de los 27 PDF «clasificados» y pase por el motor

Detalle por PDF en `CIRCUITS_VERIFICACION_PDF.md` (32 leídos, 50 parciales; ninguno clasificado solo por palabras clave). Ficheros nuevos (`PYTHONPATH=src:. python -m pytest <fichero>`):

| Fichero | Apartados | Coincide | Discrepa | No soportado |
|---|---|---|---|---|
| `test_circuits_mit_ocw_6003_pdf2_motor.py` | 51 (21 PDF 6.003) | 32 (`TransferFunctionZ`, `control.tf`, `arx_fit`, `dsp.dft`, `FourierSeriesAnalyzer`) | 0 | 19 (EDO con condiciones iniciales, series, Laplace/Z directas simbólicas, ROC, figuras) |
| `test_circuits_mit_ocw_6013_ondas_pdf_motor.py` | 11 | 5 (física: onda plana 1D, reflexión normal, Brewster, guía rectangular ×2) | 0 | 6 |
| `test_circuits_mit_ocw_6013_pset03_motor.py` | 7 | 3 (condensador, fem de movimiento de Io, alcance con μ0H) | 1 (PS3.3 con B = 1e-5 T literal: 674 m frente a 5,38e8 m) | 3 |
| `test_circuits_mit_ocw_6013_quizzes_motor.py` | 5 | 2 | 0 | 3 |
| `test_circuits_mit_ocw_6013_examen_motor.py` | 5 | 3 (P4: F = 1/5; Dmin y D/Cm hallados barriendo la línea) | 0 | 2 |
| `test_circuits_mit_ocw_6622_ps02_motor.py` | 3 | 2 (cuk: |Vo/Vg|; solo módulo) | 0 | 1 |
| `test_circuits_mit_ocw_6622_ps03_ps07_motor.py` | 5 | 1 (boost: D, ΔiL, IL, iL,max) | 0 | 4 |
| `test_circuits_mit_ocw_6622_ps04_motor.py` | 5 | 2 (SEPIC: D = 5/6 y estrés 7,2 P) | 0 | 3 |
| `test_circuits_mit_ocw_6012_final_spr01_motor.py` | 4 | 1 (Rin1 = 25 Ω, `solve_ac`) | 1 (Ai = 100 impreso; motor 93,3) | 2 |
| `test_circuits_mit_ocw_6012_q2_spr01_motor.py` | 4 | 2 (P1(a): VM = 2,505 V; P4: VOUT = 1,1 V; `solve_nonlinear_dc`) | 1 (P1(c): |Av| = 14,60 frente a 11,7 impreso) | 1 |

Resultado de los 23 ficheros `*_motor` de MIT/TU Delft (incluye los de entregas anteriores): `167 passed, 13 xfailed` (los xfail son DISCREPANCIAS estrictas y NO SOPORTADO marcados, no pruebas saltadas).

**Hallazgo de integridad.** Los tests antiguos de 6.013 PS3, Quiz1 P4, Quiz2 P2/P3, 6.012 final_spr01 y q2_spr01 y 6.101 ps5 P2–P4 **no usaban el motor** (sympy/numpy/aritmética propia). La auditoría estática del conjunto `tests/test_circuits_*.py` da ahora **5734 pruebas, 5437 con motor, 297 sin motor**. Los 297 siguen sin estar validados contra el motor (no se han convertido todos).

**Suite de Circuits** (443 ficheros `tests/test_circuits_*.py`, uno a uno, `timeout 600`, `-x`, sin `pytest-qt`/PySide6 en el contenedor): ver «Resultado de la suite de Circuits» más abajo.

### Resultado de la suite de Circuits (2026-11-16, local, sin CI remoto)

Se ejecutó **fichero a fichero** (`PYTHONPATH=src:. python -m pytest tests/<fichero>.py -q -p no:cacheprovider -x`, `timeout 600`; 4 ficheros lentos se relanzaron con `timeout 2400`). Contenedor sin `pytest-qt` ni PySide6. Recuento de **443 ficheros** `tests/test_circuits_*.py`:

| Resultado | Ficheros |
|---|---|
| Pasan (exit 0) | 321 (317 a la primera; 3 lentos pasan con más tiempo: `ci9_53_gp` 727 s, `acoplos_corriente_estado` 903 s, `ci9_54_gp_shooting` 1198 s; `matriz_trazable` tras regenerar `CIRCUITS_MATRIX.md`) |
| NO ejecutables aquí (necesitan `qtbot`/`qapp`/PySide6) | 116: **no verificados**, ni a favor ni en contra |
| Sin pruebas recogidas (exit 5: todo `importorskip`) | 4 (`ci13_ui`, `ci14_ui`, `ci15_touchstone_spec`, `ci15_touchstone_yzhg`) |
| Fallan | 1: `ci9_ola37_osciladores_reales::test_pierce_crece_a_la_tasa_del_polo` (tasa medida 2948,3 s⁻¹ frente a 2927,1 s⁻¹ trapezoidal, 0,7 %); **falla igual en el merge-base con `main`** (`af40367`), no la causa esta rama |
| Incompleto | 1: `ci2_diodos_sin_limites` no terminó en 2400 s (el 86 % de sus pruebas había pasado sin fallo; no se sabe el resultado del resto) |

`test_el_documento_generado_esta_al_dia` (`matriz_trazable`) fallaba también en `main`; se regeneró el documento (`tests/circuits_matriz_logica.py --write`).
**No se ha ejecutado el CI remoto** y no se afirma que la suite completa esté en verde: hay 116 ficheros sin ejecutar, 1 fallo preexistente y 1 fichero sin terminar.

Notas y límites:
* Tolerancias = precisión con que la solución imprime cada cifra (1 %–5 %; ver cada test). Las constantes de material del enunciado (ni, ε, kT/q) se pasan al motor; P4 de spr01 usa la regla de 60 mV/década para φ y kT/q = 0,025 V para n(0), como la solución.
* Las lecturas de las soluciones son de escaneos manuscritos a baja resolución; no se han recontrastado cifra a cifra con el PDF (no versionado).
* Este catálogo cubre 2 exámenes. NO valida el resto de Circuits Lab ni la corrección general de las calculadoras nuevas.

Calculadoras añadidas (`domain/circuits/circuits/calc_dispositivos_fisica.py`): `calc_pn_potenciales`, `calc_mos_estructura`, `calc_mos_punto`, `calc_vfb`, `calc_campo_lineal`, `calc_mos_lineal`, `calc_barra`, `calc_transporte`. Alcance: Si no degenerado, vaciamiento total, sustrato p para el MOS, sin cargas en el óxido. Segundo camino de cada una: ver su docstring (verifica consistencia interna; no es un oráculo externo).

## Migración de pruebas sin motor (2026-11-16)

Orden del usuario: que todas las pruebas de ejercicios pasen por el motor. Alcance real de esta entrega (comandos: `python tools/audit_motor_en_tests.py tests/test_circuits_*.py`, y `pytest -o addopts="" -q` sobre los ficheros tocados):

- **Qué se hizo.** (1) Se retiraron las pruebas heredadas sin motor cuyo apartado ya tenía gemelo `*_motor` que lo resuelve con el motor y lo compara con el esperado oficial (6.012 q1/q2/final de otoño 2005 y primavera 2001; 6.003 HW6 Q2, HW7 P3(b), S10q1 Q2, q3 Q1; TU Delft ET4252 Q2(a)); antes se portó lo que el gemelo no tenía (6.012 q1_spr01 P5(a) con kT/q = 0,025 V como DISCREPANCIA estricta; 6.012 final_spr01 P3 con Rs = 25 Ω; 6.003 F09 final P1(a)). (2) 6.622 PS5.1 y PS5.2(a) pasan por `resolver_dc` mediante la analogía termoeléctrica (1 A = 1 W, 1 V = 1 K). (3) La auditoría ya reconoce `importlib.import_module` con prefijo `academic_core` (había 23 falsos «sin motor» en `ci9_11_catalogo`).
- **Qué NO se hizo.** Las pruebas restantes sin motor se clasifican abajo; las de ejercicios (132) **no se han migrado**: el motor no tiene calculadora o entrada para ese apartado, y reescribirlas con aritmética pasada por una calculadora genérica sería el atajo que la regla 11 prohíbe. Quedan declaradas NO SOPORTADO en el catálogo de su fichero `_motor` y hacen falta calculadoras nuevas para migrarlas.
- **Recuento (auditoría estática, no mide corrección):** 5706 pruebas | 5466 con motor | 240 sin motor = 132 ejercicios oficiales sin calculadora + 58 meta (inventario/documento/higiene) + 35 oráculos independientes (ngspice/scipy/propio: regla 5) + 15 UI/IO/rendimiento. Antes: 5734 | 5437 | 297.
- **Ejercicios sin motor por fichero (`test_circuits_…`):** mit_ocw_6012_examenes 16; mit_ocw_6003_ampliacion 16; mit_ocw_6013_ampliacion 14; tudelft_et4252 11; mit_ocw_6622_evaluaciones 11; mit_ocw_6622 8; mit_ocw_6622_ampliacion 7; mit_ocw_6012_final_fall05 7; ac2_upc_garcia 7; boix_rull 6; mujal_marin_ca 5; mit_ocw_6101_ps5 3; mit_ocw_6012_q2_fall05 3; mit_ocw_6012_final_spr01 3; mit_ocw_6003_examenes 3; tudelft_et4119 2; mit_ocw_6012_q2_spr01 2; mit_ocw_6012 2; mit_ocw_6003 2; mit_ocw_6013 1; mit_ocw_6012_q1_fall05 1; examenes_tc_resueltos 1; matriz_trazable 1 (clasificada por error como ejercicio).
- **Verificado:** los ficheros tocados pasan en local (6.012 q1/q2/final, 6.003 ×5, 6.622 ampliación, TU Delft ET4252 y su `_motor`). No se re-ejecutó toda la suite tras estos cambios ni el CI remoto.

**Corrección (2026-11-16):** el Math Lab (`mathlab`: `laplace`, `transformada_z`, `fourier`, `edo`, …) sí tiene transformadas directas e inversas. El recuento «NO SOPORTADO» de varios ficheros `_motor` de 6.003 se escribió sin mirarlo y es **demasiado pesimista**. Primer uso: `tests/test_circuits_mit_ocw_6003_mathlab_motor.py` (HW1 P1 EDO con c.i., HW3 P3(a)(b) Z, q3 P1 Laplace: 4 apartados OK, HW1 P2 queda NO SOPORTADO porque `diferencias` es de estado nulo). Falta revisar con el Math Lab el resto de NO SOPORTADO de 6.003 y de otros cursos.

### Segunda tanda de migración (2026-11-16, tras la corrección del Math Lab)

Orden del usuario: «migrarlos, que pasen por el motor». Ficheros nuevos, todos pasan en local (`python -m pytest -o addopts="" -q tests/<fichero>`; ejecutar desde la raíz del repositorio):
- `test_circuits_mit_ocw_6003_mathlab_motor.py` y `..._mathlab2_motor.py`: 6.003 HW1 P1/P2, HW3 P1/P3, HW5 P1/P2, HW6 P4/P5, HW8 P1, q2 P1, q3 P1 por `mathlab` (`edo`, `transformada_z` con condiciones iniciales y su inversa, `laplace`, `fourier`, `complejo`) y `control.tf`.
- `test_circuits_mit_ocw_6013_mathlab_motor.py`: 6.013 PS3.1(a)(b) y PS3.4 por `derivar`. **Hallazgo del motor:** `derivar` de `Q^2*d/(2*E*b*L)` respecto de `b` devuelve la derivada correcta pero su autoverificación la sella «discrepa» (2,4e-5); queda como `xfail` estricto. Además, los nombres de variable de varias letras (`eps`, `mu`, `tau`) se leen como productos: se usan letras sueltas.
- `test_circuits_mit_ocw_6622_mathlab_motor.py`: 6.622 A1 (`integrar`), A2 y A4 (`resolver`), A5 (`resolver_dc`), A6 (`fourier` serie), A10(b) (`derivar`).
- `test_circuits_mit_ocw_6012_mathlab_motor.py`: 6.012 F09 examen 1 P2(b)(c)(d) (`integrar`).
- Editadas en su sitio: 6.013 PS4.3(a)(c)(d) (`solve_ac` y `solve_linear_dc`), 6.622 PS0.1 (raíces con `resolver`; t1, Q y energías siguen siendo aritmética de datos: migración parcial).
- Retiradas las pruebas heredadas equivalentes (sympy/numpy/aritmética propia) y las duplicadas con un gemelo `_motor` ya OK (6.012 exámenes S06/S08/F09).

Recuento de la auditoría estática tras esta tanda: ver el comando al principio de la sección. **Sigue sin motor**: A3/A7/A8/A10 de 6.622; PWM/armónicos y magnéticos de 6.622 PS3/PS6/PS7/PS9/PS10; 6.013 PS3.1(c), PS3.2, PS3.3, PS3.4(c), Quiz1/2; 6.003 HW1 P3/P4(c), HW3 P2, HW12 P2, q1 P1, F09q3 P1, HW9 P5; 6.012 final fall05 y q2 (varios), 6.101 PS5, TU Delft ET4252/ET4119, UPC (boix_rull, mujal_marin, ac2). Que el Math Lab **no tenga** entrada para alguno de ellos no está comprobado: solo se probaron las operaciones citadas.

### Tercera tanda (2026-11-16): 6.622 PS3/PS5/PS6/PS7/PS9/PS10, 6.012 final y quiz 2 de otoño 2005

Ficheros nuevos (pasan en local desde la raíz: `python -m pytest -o addopts="" -q tests/<fichero>`): `test_circuits_mit_ocw_6622_mathlab2_motor.py` (PS3.2(b) con `magneticos.calc_inductor`; PS5.3, PS6.2/6.3/6.4, PS7.1/7.4, PS9.1, PS10.1/10.3(c) con Math Lab `integrar`, `resolver`, `fourier`, `extremos_absolutos`, `igualdad`), `test_circuits_mit_ocw_6012_final_fall05_motor2.py` (P2(d) con `calc_is_diodo`, P3 con `calc_mos_ps`, P4 con `edo`/`resolver`) y `test_circuits_mit_ocw_6012_q2_fall05_motor2.py` (P3 con `calc_is_diodo` + `calc_capacidad_difusion`, P4 con `integrar`). Retiradas las pruebas heredadas equivalentes; `test_circuits_mit_ocw_6012_q2_fall05.py` queda eliminado (sus pruebas pasaron al motor).

Hallazgos del motor (xfail estricto, con su prueba):
- 6.012 final otoño 2005 P3: la solución imprime gm8 = 40 µS; `calc_mos_ps` da 400 µS (= √(2·8·100µ·100µ)): DISCREPANCIA con el impreso, a favor del motor.
- `integrar(x/10^13, 0..5)` devuelve 2,5e-12 con sello «verificado»; el correcto es 1,25e-12 (con 10^12 y 10^14 sale bien). La «cuadratura independiente» del sello no lo detecta.
- La notación científica `1e-13` se lee como `e·(…)` (constante de Euler) y `integrar` devuelve un número sin sentido sellado «verificado» (no tiene prueba propia todavía).
- `calc_is_diodo` fija kT/q según la temperatura (25,85 mV a 300 K); la solución usa 25 mV: para reproducir el 1,4e-7 A impreso se pasó T = 290,1 K (deducida de ese dato). Con 300 K el motor da ≈6,4e-8 A.

Sin motor tras esta tanda (visto a ojo, no exhaustivo): 6.012 final otoño 2005 P2(f)(g) (`calc_umbral_mos` rechaza VSB < 0) y circuito CMOS de P3; 6.012 final primavera 2001 P1(b), P2, P5(d); quiz 2 primavera 2001 P1(b), P5 (p(xn), flujo); quiz 1 otoño 2005 P1(c)-(h); 6.622 PS3.1(e), PS3.2(c), PS6.4 mínima, A3/A7/A8/A10; y 6.013, 6.101, TU Delft y UPC como antes.

### Estado final de la migración a motor (2026-11-16, cuarta tanda; sustituye a las listas «sin motor» de las tandas anteriores)

Orden: «prohibido acabar hasta que acabes todo». Se corrigieron dos fallos del motor y se migraron todos los apartados de ejercicios con solución oficial que seguían sin motor.

**Arreglos del motor (con prueba de regresión `tests/test_mathlab_escala_pequena.py` y pasada completa de `tests/test_mathlab*.py`, 110 ficheros OK; 2 ficheros no recogibles por falta de PySide6):**
1. `integrar(x/10^13, 0..5)` daba 2,5e-12 (el doble) con sello «verificado». Causa raíz: los verificadores numéricos (`verify.numeric_agreement`/`_close`, `integracion.comprueba`, `multiple._deriva_bien`/`_deriva_bien_numerica`) comparaban con un suelo ABSOLUTO (`max(1.0, |b|)`), así que cualquier resultado de una función de orden < 1e-9 pasaba por correcto, y el simplificador presentaba `x²/10^13` en lugar de `x²/(2·10^13)`. Ahora la tolerancia es relativa a la escala de la función en la muestra; para constantes se añade un ruido de cancelación relativo al mayor subresultado (p. ej. `(1−j√3)^12`).
2. La notación científica `1e-13` se leía como `e·(…)`: el tokenizador acepta ahora `1e-13`, `2.5E6`, `3e2` (y sigue leyendo `2e`, `2e^x` y `e^2` como la constante de Euler).
3. `derivar` sellaba «discrepa» una derivada correcta (`d/db` de `Q²d/(2EbL)`): la diferencia finita usaba paso fijo; ahora el paso es proporcional a |x| cuando |x| < 1.
Quedan por revisar los otros ~200 usos del patrón `max(1.0, abs(…))` del Math Lab (203 apariciones contadas con grep; solo se tocaron los de la ruta de integración/verificación citada). No se afirma que el resto esté libre del mismo defecto.

**Ficheros nuevos de esta tanda** (todos pasan en local): `test_circuits_mit_ocw_6012_formulas_motor.py`, `..._6003_6101_formulas_motor.py`, `..._6013_mathlab2_motor.py`, `..._6622_formulas_motor.py`, `..._6622_mathlab2_motor.py`, `test_circuits_tudelft_formulas_motor.py`, y las ayudas `tests/_ml_eval.py`. Editados en su sitio para llamar al motor: UPC AC2 García (`resolver_laplace_acoplado`, `control.tf`, Math Lab), Boix-Rull (`evq`, `derivar`, `integrar`, `complejo`), Mujal-Marín CA (los fasores `P(m, a)` los evalúa el Math Lab) y TC R18-P3.

**Qué significa «con motor» aquí (leer antes de citar el recuento).** Tres niveles, de más a menos fuerte: (a) calculadora de dominio del motor (`calc_*`, `solve_*`, `resolver_*`, `rf.lines`, `control.tf`, …); (b) resolutor/derivador/integrador/transformadas del Math Lab que **resuelve** el problema (`resolver`, `lineal`, `edo`, `derivar`, `integrar`, `taylor`, `fourier`, `transformada_z`, …); (c) **evaluador de fórmulas impresas** del Math Lab (`complejo`, vía `tests/_ml_eval.py`): el motor hace la aritmética de la fórmula del solucionario con los datos del enunciado, pero no hay calculadora de dominio detrás. Los apartados de nivel (c) prueban que la cifra impresa sale de la fórmula impresa, no que el motor sepa resolver ese tipo de ejercicio. Están marcados así en el CATALOGO/docstring de su fichero (6.012 `formulas`, 6.013 `mathlab2`, 6.622 `formulas`, TU Delft `formulas`, 6.003/6.101 `formulas`, UPC Boix-Rull/Mujal-Marín).

**Recuento de la auditoría estática** (`python tools/audit_motor_en_tests.py tests/test_circuits_*.py`, que solo mira si el test llama al motor, no si acierta): 5703 pruebas | 5581 con motor | 122 sin motor. Las 122 son: 72 meta (inventario, catálogo, higiene del repositorio, matriz trazable), 15 de UI/IO/rendimiento y 35 oráculos independientes (ngspice, shooting, scipy, soluciones cerradas propias) que **por diseño** comparan una herramienta independiente con valores medidos del motor o de ngspice (regla 5, no regla 11); ninguna es ya un ejercicio oficial sin motor.

**Siguen siendo gaps declarados** (no se afirman resueltos): el nivel (c) de arriba; 6.012 final primavera 2001 P1(b)/P2/P5(d) y quiz 2 primavera 2001 P5 migrados solo como nivel (c); el final de otoño 2005 P2(f)(g) sigue sin calculadora de dominio (`calc_umbral_mos` rechaza VSB < 0). Las lecturas parciales de PDF (50 de 82, figuras no interpretadas) y los PDF UPC/CCE/TC/AC2 fuera del manifiesto **no** se han tocado en esta tanda.

### Resultado de la suite de Circuits tras la migración (2026-11-16, local, sin CI remoto)

Comando: cada `tests/test_circuits_*.py` por separado (`PYTHONPATH=src:. python -m pytest -o addopts="" tests/<f>.py -q -p no:cacheprovider`, `timeout 1500`, 3 en paralelo). 460 ficheros:

| Resultado | Ficheros |
|---|---|
| Pasan | 336 (incluye `matriz_trazable` tras regenerar `CIRCUITS_MATRIX.md` con `tests/circuits_matriz_logica.py --write`: los recuentos de enlaces cambiaron al retirar/migrar pruebas) |
| No ejecutables aquí (falta `pytest-qt`/PySide6; fallan al recoger o en el fixture `qtbot`/`qapp`) | 116: sin verificar a favor ni en contra |
| Sin pruebas recogidas (`importorskip`) | 4 |
| Fallan | 1: `ci9_ola37_osciladores_reales::test_pierce_crece_a_la_tasa_del_polo` (preexistente: falla igual en el merge-base `af40367`) |
| No terminan en 1500 s | 1: `ci2_diodos_sin_limites` (con 2400 s llegó al 86 % sin fallos; no se sabe el resultado del resto) |

Además: `tests/test_mathlab*.py` fichero a fichero tras los arreglos del Math Lab: todos pasan salvo 2 que no se recogen por falta de PySide6 (`test_mathlab_ui`, `test_mathlab_calculo_graficas_certificacion_upc`).

**Diagnóstico parcial del fallo preexistente** (no arreglado): `crecimiento_pierce` mide la tasa de crecimiento de la envolvente en un transitorio trapezoidal y la compara con el polo discreto: el sesgo es 0,72 % a 100 puntos/ciclo y 0,36 % a 200 (proporcional a h, es decir, de primer orden, cuando la trapezoidal es de segundo), y no cambia con las tolerancias de Newton (1e-6 → 1e-12) ni con la ventana de descarte (20 → 100 ciclos). La verificación interna del propio motor (`1e-3`) ya lo marca como fallo; el test exige además 1e-5. Descartado además: los pasos de la trapezoidal son uniformes y sin arranque BE (`be_startup_steps = 0`, 6000 pasos aceptados, 0 rechazados); y elegir `h` con exactamente `por_ciclo` muestras por ciclo de la frecuencia discreta (para que la fase de muestreo no derive y la interpolación parabólica de los picos no sesgue la pendiente) no cambia el resultado. El sesgo baja muy despacio al descartar más ciclos (0,72 % con 20, 0,705 % con 60, 0,686 % con 100), compatible con un segundo modo de decaimiento lento cercano en frecuencia (la separación serie/paralelo del cristal es ≈ Cs/(2·C0)), pero **no está demostrado** y sigue sin explicar que dependa de `h`. Queda abierto.

**No se ha ejecutado el CI remoto.**

**Actualización (misma fecha): los 116 ficheros de GUI sí se han podido ejecutar.** Se instalaron `PySide6-Essentials` y `pytest-qt` (pip) y las bibliotecas del sistema `libegl1`, `libgl1`, `libxkbcommon0`, `libfontconfig1`, `libdbus-1-3` (apt) y se lanzó cada fichero con `QT_QPA_PLATFORM=offscreen` (`timeout 900`): **118 ficheros** (los 116 más `test_mathlab_ui` y `test_mathlab_calculo_graficas_certificacion_upc`) → **todos pasan, 2556 pruebas pasadas y 72 omitidas** (las omitidas son de ngspice/herramientas o ficheros de medida ausentes). Además `ci13_ui` (16) y `ci14_ui` (11) ya recogen pruebas y pasan; `ci15_touchstone_spec` y `ci15_touchstone_yzhg` siguen omitidas (faltan los ficheros reales). Es una ejecución offscreen: no prueba el aspecto en pantalla real. El entorno pip/apt es del contenedor, no del repositorio.

Resumen del estado de la suite local de Circuits tras todo lo anterior: 336 ficheros pasan sin GUI + 118 con GUI offscreen; 2 sin pruebas recogidas (touchstone, fichero de medida ausente); 1 falla preexistente (`ci9_ola37`); 1 sin terminar en 1500 s (`ci2_diodos_sin_limites`, ver abajo si se completó). No se ha ejecutado el CI remoto.

**Actualización final (misma fecha): `ci2_diodos_sin_limites` termina y pasa.** Con `timeout 7000`: **83 pruebas pasadas en 6820 s (1 h 54 min)**; las lentas son pruebas contra RK4 propio marcadas `perf` (2754 s, 1752 s, 1227 s, 617 s, 181 s). Por tanto el fichero ya no está «sin terminar»: solo exige más de 1500 s.

**Estado final de la suite local de Circuits (2026-11-16, sin CI remoto):** de 460 ficheros, 336 pasan sin GUI, 118 con GUI offscreen (2556 pruebas), 1 pasa con 7000 s (`ci2_diodos_sin_limites`), 2 se omiten por faltar ficheros de medida (`ci15_touchstone_*`) y **1 falla, preexistente y sin arreglar** (`ci9_ola37_osciladores_reales::test_pierce_crece_a_la_tasa_del_polo`, diagnóstico arriba). Además `tests/test_mathlab*.py` completo (incl. `test_mathlab_ui` y `..._upc`) pasa. El CI remoto no se ha ejecutado.

## Lectura de PDF: 6.622 Assessment #2 y #4 (2026-11-16, quinta tanda)

Releídos como imagen (soluciones manuscritas escaneadas, sin capa de texto) `mit6_622_s23_assess02_sol.pdf` y `mit6_622_s23_assess04_sol.pdf`; el manifiesto los pasa de «parcial» a «leido completo» (cada uno tiene un único problema). Los dos eran «NO SOPORTADO» porque `calc_dcdc` no tiene esas topologías; ahora se resuelven por el disparo periódico (`sim_transitorio.estacionario`) sobre un netlist, con el transformador ideal `T` del motor en el A4.

| Fichero | Apartado | Oficial | Motor | Resultado |
|---|---|---|---|---|
| `test_circuits_mit_ocw_6622_assess02_zeta_motor.py` | A2 P1(a) | VC1 = −V2 | VC1/V2 = −1 (≤ 1 %, D = 0,3/0,5/0,6) | coincide |
| idem | A2 P1(b) | V2/V1 = D/(1−D) | igual dentro del 1 % | coincide |
| idem | A2 P1(c) | solo V1 > 0 | con V1 < 0 y diodo parásito el disparo falla cerrado (`InvarianteRota`) | sin confirmar (xfail estricto) |
| `test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py` | A4 P1(b) | V2/V1 = D/((1+N1/N2)D − N1/N2) | coincide en 4 casos (3 %) | coincide |
| idem | A4 P1(c) V1 > 0, V2 < 0 | permitidas | V2 < 0 con V1 = 100 V, D = 0,3, diodo real | coincide (caso admisible) |
| idem | A4 P1(d) | 0 < D < 0,5 para N1 = N2 | D = 0,3 y 0,4 funcionan; D = 0,6 falla cerrado | mitad inferior coincide; D > 0,5 sin confirmar (xfail estricto) |
| idem | A4 P1(a) | dibujo | — | NO SOPORTADO (no hay nada que comparar) |

Qué NO prueba: que V1 < 0 (A2, A4) o D > 0,5 (A4) sean inadmisibles; el motor solo dice que no converge, y eso no es la respuesta oficial. Los valores L, C, R, f y V1 los elegí yo (los enunciados no los dan); las tolerancias (1 % y 3 %) cubren Ron/caída del diodo, rizado y paso del trapecio, y están declaradas en cada fichero. La topología del A2 se reconstruyó de la figura (diodo con ánodo en Y: se comprobó ampliando) y la del A4 también; si la lectura de la figura fuese errónea, el acuerdo con la fórmula oficial sería casual (poco probable con 7 casos, pero no demostrado).

Comandos y resultado local: `PYTHONPATH=src:. python -m pytest -o addopts="" tests/test_circuits_mit_ocw_6622_evaluaciones_motor.py tests/test_circuits_mit_ocw_6622_assess02_zeta_motor.py tests/test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py` → 21 passed, 3 xfailed; `tests/test_circuits_ocw_manifiesto.py` y `tests/test_circuits_matriz_trazable.py` → 15 passed. Auditoría estática: 5714 pruebas, 5590 con motor, 124 sin motor (las 2 nuevas son los tests de catálogo).

## CI-PW-21: ecuación de Nernst contra OpenStax Chemistry 2e §17.4 (2026-11-16)

Fichero: `tests/test_circuits_ci_pw21_nernst_openstax_motor.py` (catálogo por cifra dentro del test, contado por `test_catalogo_cuenta_honestamente`). Fuente: OpenStax, *Chemistry 2e*, §17.4, Ejemplos 17.6–17.8 y sus «Check Your Learning» (copia de LibreTexts 17.05) y el Apéndice L del mismo libro para los potenciales estándar; leídos en HTML el 16-11-2026. El motor (`calc_nernst`) recibe los potenciales del apéndice o del enunciado, `n` y las concentraciones del enunciado, **no** E°celda ni Q de la solución. Tolerancia fijada antes de comparar: el resultado del motor redondeado (ROUND_HALF_UP) a las cifras impresas debe ser igual a la cifra impresa.

Reproducir: `PYTHONPATH=src python -m pytest -p no:pytest-qt tests/test_circuits_ci_pw21_nernst_openstax_motor.py -q`

| Cifras en alcance | Motor resuelve y coincide | Discrepancia (`xfail` estricto) | No soportado |
|---|---|---|---|
| 13 | 6 (Ej. 17.6 ΔG°; CYL 17.6 E°; Ej. 17.7 Q; CYL 17.7 Q y E; Ej. 17.8 E) | 5 | 2 (CYL 17.8: equilibrio de la pila de concentración, que necesita un balance de materia) |

Las cinco discrepancias vienen del libro, no del motor, y el motor **no** se ha tocado para que coincidan: (1) Ej. 17.6 imprime E°celda = 1,2247 V, pero sus datos dan 0,7996 − (−0,447) = 1,2466 V, y sus propios ΔG° y K usan 1,247 V. Por eso ΔG° coincide y K no: 1,4e42 frente a 1,3e42, porque el libro usa 0,0592 V. (2) CYL 17.6: el libro redondea E° = 0,2905 a 0,291 antes de calcular ΔG° (−56,1 frente a −56,2) y K (6,6e9 frente a 6,8e9). (3) Ej. 17.7: redondea E° = −0,167 a −0,17, lo que da −0,13 frente a −0,14.

**Sin caso oficial**: el modelo de Thévenin R0 + R1‖C1 (`calc_bateria_thevenin`). En esta entrega no se encontró un problema resuelto publicado. Está contrastado solo con oráculos independientes (cerrada en mpmath, `solve_ivp` y el motor transitorio MNA), lo que no satisface la regla 11.

## CI-AN-45: notch Fliege contra TI SLYT235 (2026-11-16)

Fichero: `tests/test_circuits_ci_an45_fliege_slyt235_motor.py`. Fuente: B. Carter, «High-speed notch filters», *Analog Applications Journal* 1T 2006 (TI SLYT235): tabla 1 y los dos cálculos de f₀ del texto. Las ecuaciones de diseño están en TI SLOA096 §5.1, y el esquema se leyó de la figura 21 de SLOA096 en imagen. Coincide con la H(s) deducida aparte en sympy. El motor recibe la frecuencia objetivo, Q y el C₀ de la tabla (`calc_diseno_fliege`, serie E96), o R₀ y C₀ (`calc_fliege`). Tolerancia: igualdad exacta de los valores E96, y f₀ redondeada a las cifras impresas.

Reproducir: `PYTHONPATH=src python -m pytest -p no:pytest-qt tests/test_circuits_ci_an45_fliege_slyt235_motor.py -q`

| Cifras en alcance | Motor resuelve y coincide | Discrepancia | No soportado | Excluido |
|---|---|---|---|---|
| 20 (9 × R₀ y R_Q de la tabla 1, 2 × f₀ del texto) | 20 | 0 | 0 | 1 (el R_Q de 3 MΩ del laboratorio, que es un cambio de laboratorio y no un valor de diseño; las curvas medidas dependen del THS4032 real) |

Límite: es una sola fuente y un ejemplo de diseño sencillo (dos fórmulas cerradas). La coincidencia valida estas cifras, no el comportamiento del Fliege con op-amps reales.

## CI-AN-36/37: amplitud de osciladores (diodos, saturación, op-amp real, cuadratura) — sin caso oficial (2026-11-16)

Búsqueda (web, 2026-11-16) de problemas resueltos con solución oficial para la **amplitud** de
osciladores de Wien, desfase RC y cuadratura, con diodos, saturación, GBW o slew rate. Ninguno
se puede pasar por el motor; se cuentan aparte y **no** se reformulan para que pasen:

| Candidato | Lo que publica | Clasificación | Motivo |
|---|---|---|---|
| Roberge, *Operational Amplifiers: Theory and Practice*, §12.1, Fig. 12.3 (MIT OCW RES.6-010; LibreTexts) | Wien con limitador, Δ = 0,01, ω = 10⁴ rad/s, «approximately 20 V peak-to-peak» | no soportado | los valores del limitador solo están en la figura y la cifra es aproximada, sin cálculo; el limitador es de diodos con red resistiva (modelo lineal a tramos), que el motor no modela |
| Georgia Tech ECE 4435 (Leach), Design Project I «A Wien-Bridge Oscillator» | estimación «≈ 1.4 V peak» con umbral de diodo 0,5 V | excluido | es un enunciado de diseño con una estimación de umbral, no una solución resuelta; el servidor devolvió 503 al consultarlo |
| Junior Lab «Wien Bridge Oscillator» (epic.aps.org) | PDF | excluido | el texto no se pudo extraer (flujo comprimido); no se ha leído, así que no se cuenta como caso |
| Hilos de foros (electro-tech-online, physicsforums) sobre GBW/slew en el desfase RC | estimaciones y medidas | excluido | no son soluciones oficiales |

Cuenta: **en alcance 0 · coinciden 0 · discrepan 0 · no soportados 1 · excluidos 3.** La validación
de estas funciones descansa en oráculos independientes (mpmath, Bessel, DF clásica de la
saturación, simulación scipy con otras variables de estado), no en la regla 11, que sigue
**pendiente** para estas magnitudes.

## Verificador F9 opt-in: MIT 6.003 HW4 P6(a)(b) contra solución oficial (2026-11-19)

Aditivo: se valida el **verificador exacto de DC lineal** de F9
(`domain/circuit_verification.py`, `verify_circuit_answer`), no el motor de
corrección general. Es una sola cifra impresa; no se afirma corrección general.

| Fuente (solución oficial) | Ejercicio | Respuesta oficial impresa | Respuesta del verificador | Resultado |
|---|---|---|---|---|
| MIT OCW 6.003 *Signals and Systems*, otoño 2011, HW4 P6(a)(b), solución `sol04.pdf` (transcrita en `tests/test_circuits_mit_ocw_6003_motor.py`, CATALOGO `HW4 P6(a)(b)`; cotejada con el texto impreso el 15-11-2026) | Divisor resistivo: `V1 a 0 = 10 V`, `R1 a o = 4 Ω`, `R2 o 0 = 12 Ω`, `R3 o 0 = 6 Ω` | `vo = vi·R2·R3/(R1·R2 + R1·R3 + R2·R3)` y, para esos valores, `vo = vi/2 = 5 V` | `V(o) = 5` (Fraction exacta `5/1`); `SimulationOutcome(verdict="match", expected=(("vout","V(o)","5","5",True),))`; en corrección, `is_correct=True`, razón `simulation_match`, motor `f9-correct-sim/1` | **coincide** |

- **Cómo se alimentó al verificador (por sus entry points públicos):** netlist
  `V1 a 0 DC 10\nR1 a o 4\nR2 o 0 12\nR3 o 0 6\n.end\n`, extensión
  `{"v":1,"analysis":"dc_op","map":"vout=V(o)"}` (`map` plano:
  `name=label`, pares separados por `|`), respuesta
  `{"vout":{"value":"5","unit":"V"}}`, `unit_of=parse_unit`. El esperado `5 V`
  viene del enunciado/solución impresa; **no** se obtiene del motor ni se copia
  en el verificador.
- **Oráculo independiente (cálculo a mano, no el solver):** `R2‖R3 = 72/18 = 4 Ω`;
  `vo = 10·4/(4+4) = 5 V`. Coincide con el impreso y con el verificador.
- **Tolerancia:** igualdad exacta de `Fraction`, sin tolerencia (el impreso `5 V`
  es exacto para estos valores enteros; no hay redondeo que declarar).
- **Trazabilidad:** `tests/test_f9_circuit_simulation.py::
  test_official_mit_6_003_hw4_p6_divider_through_verifier`. Reproducir:
  `PYTHONPATH=src python -m pytest tests/test_f9_circuit_simulation.py -q -p no:cacheprovider -o addopts=''`.
- **Cuenta:** en alcance 1 · coincide 1 · discrepa 0 · no soportado 0 · excluido 0.
- **Límites:** un único ejercicio de nodo DC con cifra impresa; cubre solo el
  dominio DC lineal plano R/V/I del verificador. No valida AC, transitorio,
  no lineales, fuentes dependientes, jerarquía ni corrección general; la traza
  no se persiste en esta entrega. Otros apartados de 6.003/Anexo B.6 ya
  catalogados arriba siguen con su estado previo (no se han recontado aquí).

## MIT 6.012 final de otoño de 2005, P2(f)(g) (2026-11-28)

Antes NO SOPORTADO («`calc_umbral_mos` rechaza VSB < 0»). La solución (`final_soln.pdf`, OCW, escaneada) se leyó en imagen el 2026-11-28; usa
datos distintos de los del enunciado del zip (C_ox = 2,3e-7 F/cm², γ = 0,79 V^½, V_T0 = 0,6 V, 2φ_p = 0,8 V), y V_FB = −0,95 V es su respuesta
de 2(c), que se arrastra como dato. Calculadoras nuevas del motor: `calc_mos_vaciamiento` (x_d bajo la puerta a partir de C_ox, γ y V_GB − V_FB)
y `calc_vt_cuerpo` (V_T con efecto cuerpo para cualquier signo de V_BS); `calc_umbral_mos` admite V_SB < 0 mientras 2φ_F + V_SB > 0.

| Apartado | Oficial | Motor | Resultado |
|---|---|---|---|
| P2(f) x_d | 0,037 µm | 0,0367 µm (`calc_mos_vaciamiento`, V_GB y V_FB como datos: resta el motor) | coincide (2 %) |
| P2(f) A_E = W(x_j − x_d) | 2,1e-8 cm² | 2,13e-8 cm² | **PARCIAL** (2026-11-29): la cuenta W(x_j − x_d) la hace la prueba |
| P2(f) I_C | 0,13 µA | 0,12 µA (`calc_is_diodo` con A_E de 2f) | **PARCIAL** (su A_E lo calcula la prueba) y **DISCREPANCIA** (`xfail` estricto): la solución escala por 2,1e-8/2,3e-8, pero su A_E(2d) es 2,5e-8 |
| P2(g) V_GS máx. | 0,25 V | 0,247 V (`calc_vt_cuerpo`, datos impresos) | coincide (±5 mV) |

Con la física (`calc_umbral_mos`, N_A = 1e17, t_ox = 15 nm, V_FB = −0,95 V) P2(g) da 0,266 V: 2φ_F físico es 0,833 V y la solución lo redondea a
0,8 V. Queda documentado en la prueba, no se ajusta el motor. Ficheros: `test_circuits_mit_ocw_6012_final_fall05_motor2.py` (catálogo
2026-11-29, tras aplicar la regla «el motor resuelve, la prueba comprueba»: **5 motor, 4 PARCIAL, 2 DISCREPANCIA, 1 NO SOPORTADO**, de 12;
antes 7 OK, 2 DISCREPANCIA, 1 NO SOPORTADO, con cuentas hechas en la prueba) y `test_circuits_mit_ocw_6012_q2_finales_motor.py` (34 apartados: 12 OK, 5 DISCREPANCIA, 17 NO SOPORTADO). El catálogo
de este último sigue marcando P2(d) como NO SOPORTADO aunque `_motor2.py` lo resuelve: los dos catálogos se cuentan por fichero y no se han unificado.
Pruebas propias de las calculadoras: `test_circuits_ci34_mos_cuerpo_vaciamiento.py` (22; oráculo en coma flotante y coherencia entre calculadoras).

**Revisión 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba», AGENTS.md regla 11).** El fichero hacía cuentas
fuera del motor; se corrigió así:

| Apartado | Antes (lo hacía la prueba) | Ahora | Estado |
|---|---|---|---|
| P2(d) I_C | T = 290,1 K deducida de kT/q = 25 mV; A_E = x_j·W multiplicada a mano | `calc_is_diodo(..., "0.25 um * 10 um", vt="25 mV")`: kT/q es dato, el motor multiplica las cotas | motor |
| P3 V_SG6, g_m6 | K = ½·μCox·W/L y V_SG = V_ov + \|V_T\| a mano | `calc_mos_ps(..., None, mu_cox=, w_l=)` da K, `Vgs` y `gm` | motor |
| P3 V_BIAS | V_DD − V_SG6 | igual (el circuito del espejo no está transcrito) | **PARCIAL** |
| P3 g_m8 | K a mano | `mu_cox`/`w_l` | DISCREPANCIA (sin cambio) |
| P3(f) R_out | 1/g_m a mano | `Rout_seguidor` del motor | motor |
| P4 escritura | la prueba planteaba la EDO y su constante | igual: falta transcribir el circuito (V_DD, V_T) para simularlo | **PARCIAL** |
| P4 lectura | la prueba escribía `x·(50+500) = 50·2,3` y aceptaba \|0,209 − 0,22\| < 0,015 | el transitorio del motor resuelve el reparto de carga (C_s = 50 fF a 2,3 V con C_B = 500 fF): 0,209 V; a 2 cifras la impresa (0,22 V) difiere un 5 % | **DISCREPANCIA** (`xfail` estricto) |
| P2(f) x_d | V_GB − V_FB = 0,35 V a mano | `vfb=` y el motor resta | motor |

Huella del PDF leído (OCW, 2026-11-28): `final_soln.pdf` `9736d273b86bcc4e2f35d0f57bc1f8bc5fa0a1fcd1e65b0690e62659d03f5140`.

## MIT OCW 6.01SC, apartados de circuitos (2026-11-28)

Curso nuevo en el catálogo: *Introduction to EECS I* (primavera 2011), soluciones oficiales con texto. Se leyeron el texto y las figuras
(a 70 ppp); la topología de cada circuito se transcribe de la figura y se contrasta con las ecuaciones de nudo que escribe la propia
solución. Fichero: `tests/test_circuits_mit_ocw_601sc_motor.py`. Tolerancia: igualdad exacta de `Fraction` (las cifras impresas son
exactas), también en las fronteras del rango sin saturar desde el 2026-11-29 (antes 1e-4 V, por la bisección con A0 = 1e6 de la prueba).

| PDF (sha256) | Apartados | Coincide | Discrepa | No soportado | Excluido |
|---|---|---|---|---|---|
| `mit6_01scs11_mid02_f10_sol.pdf` («Spring 10», `0e8c1874…76e5f`) | 6 | 5 (1a, 1b, 2a, 2b, 7 Thévenin y Norton) | 0 | 0 | 1 (3a: diseño con respuesta no única) |
| `mit6_01scs11_final_f10_sol.pdf` (`643adfa6…a01e6`) | 6 | 6 (dos escaleras; V−, V+, Vo y rango del op-amp con rieles 0–10 V) | 0 | 0 | 0 |
| `mit6_01scs11_final_s10_sol.pdf` (`cf954755…1414f`) | 4 | 4 (cuatro Thévenin, uno con seguidor) | 0 | 0 | 0 |
| `mit6_01scs11_final_f09_sol.pdf` (`131c9adb…aa87e7`) | 2 | 2 (fuentes con seguidores de Dana y de Flann) | 0 | 0 | 0 |
| `mit6_01scs11_final_s11_sol.pdf` (`a19f63fe…8969b`) | 1 | 1 (3V1 + 4V2 = 26 a partir de los coeficientes del motor) | 0 | 0 | 0 |
| **Total** | **19** | **18** | **0** | **0** | **1** |

**Revisión 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»).** Los recuentos de arriba se mantienen, pero cinco
apartados **no** los resolvía el motor solo; se amplió el motor y se reescribieron:

| Apartado | Antes (lo hacía la prueba) | Ahora (lo hace el motor) |
|---|---|---|
| mid2 2a, 2b (V_o/V_i) | fijaba V_i = 1 V y leía V_o | `mna_simbolico.transferencia_mna` da H = V_o/V_i |
| mid2 7 (V_T, R_T, I_N, R_N literales) | sustituía V_x = 4 V y R_x = 4 Ω | `mna_simbolico.equivalente_literal` con V_x y R_x simbólicos (R1 = 2·R_x) |
| final F10, escaleras (2R, 5R/3) | R = 1 Ω | `equivalente_mna` con todas las R = R simbólica |
| final F10, V−, V+, V_o en función de V_i | cuatro valores de V_i | `mna_simbolico.solucion_mna` con V_i simbólica (fuentes activas, nuevo) |
| final F10, rango sin saturar | bisección escrita en la prueba | `sintesis_opamp.rango_lineal` (nuevo): MNA simbólico lineal en la fuente y comprobación con `dc_con_limites` dentro y justo fuera de cada extremo; exacto: −5 V < V_i < 0 |
| final S11 (3V1 + 4V2 = 26) | deducía la recta por linealidad con dos resoluciones | `solucion_mna` + `mna_simbolico.relacion_lineal` (nuevo) da los coeficientes enteros |

La respuesta literal impresa se compara **evaluando** la del motor y la impresa (transcrita como función) en tres juegos de valores exactos.
Pruebas propias de lo nuevo: `tests/test_circuits_mna_simbolico_fuentes.py` (oráculo: `resolver_dc` en otros puntos y circuitos de libro).

Defecto del motor hallado: `sintesis_opamp.dc_con_limites` exigía Vsat− < 0 < Vsat+ y no admitía un op-amp de alimentación única
(rieles en 0 y 10 V). Ahora basta Vsat− < Vsat+; la prueba de entradas inválidas se actualizó y se añadieron 5 casos de alimentación
única contra la mano (`test_circuits_opamp_limites.py`).

No se usaron (no son de circuitos o no tienen cifra): los parciales 1 de 6.01SC (programación), el resto de problemas de los finales
(máquinas de estado, probabilidad, control), las preguntas de «sí/no» de los op-amps de F09 B y S11 (potenciómetros, expresiones
simbólicas en α). Tampoco **6.002** (OCW primavera 2007, nueve exámenes) ni **6.200** (circuits.mit.edu, 14 exámenes de 2024–2026):
se descargaron y se comprobó que **no traen solución**; sin solución oficial no cuentan para la regla 11.

**Conjunto dorado de §15.8 (CI-13)**: sigue **bloqueado**. Son los exámenes del usuario en OneDrive; el 2026-11-28 no había ningún
ordenador del usuario conectado a la sesión (`list_computer_folders` vacío). Los exámenes públicos de arriba **no** lo sustituyen.

## Cierre del fallo «preexistente» `ci9_ola37::test_pierce_crece_a_la_tasa_del_polo` (2026-11-28)

Las secciones del 16-11 lo dan como «1 falla, preexistente y sin arreglar». **Ya pasa**, y se ha localizado el arreglo con una
bisección de dos puntos: con el código de `35d3db8^` **falla** y con `35d3db8` (2026-11-22, «arranque de la trapezoidal coherente con
KCL/KVL cuando un C sin IC cierra un lazo capacitivo (D12 bis)») **pasa** (worktrees de los dos commits, misma prueba, Python 3.13).
El Pierce tiene ese lazo (C1–C0–C2, con C0 sin IC): el arranque incoherente de la trapezoidal dejaba una componente de modo
z = −1 de amplitud constante que sesgaba la pendiente del logaritmo de los picos (de primer orden en h y menguante al descartar más
ciclos, como se midió). Con el código actual, error relativo −2,05e-6 frente al 1e-5 exigido; la componente alterna residual mide
≈ 7e-8 V sobre 5,6e-4 V de señal.

## Regla «el motor resuelve el examen, la prueba solo comprueba»: estado de la auditoría (2026-11-29)

Regla escrita en AGENTS.md (regla 11). **Revisados a mano y corregidos** (12 ficheros): 6.01SC, 6.012 final 2005 (`_motor2`) y los
**diez de la UPC**: `test_circuits_parciales_ac_resueltos.py`, `test_circuits_examenes_tc_resueltos.py`,
`test_circuits_ejercicios_cce_resueltos.py`, `test_circuits_ejercicios_cce_transitorios.py`, `test_circuits_ac2_upc_garcia.py` y los cinco
`test_circuits_upc_discrepancias_oficial_*.py`. Catálogo UPC por examen tras la revisión (`CIRCUITS_UPC_CATALOGO.md`, desde pytest): **51**
grupos resueltos por el motor y coincidentes, **30** con discrepancia declarada, **20** PARCIALES (9 solo parciales y 11 parciales con
discrepancia). Antes de la revisión: 59 «coincide» y 40 «discrepa» sin distinguir lo que hacía la prueba.

Lo que el motor hace ahora y antes hacía la prueba: el circuito de pequeña señal (`pequena_senal_literal`), los modelos de la
asignatura de CCE (`bjt_asignatura`, antes `tests/_cce_red.py`), R_in/R_out/ganancias/márgenes, las ecuaciones de estado
(`ecuaciones_estado`), la forma de Bode desde las raíces del enunciado (`bode.forma_de_raices`, también pares de segundo orden),
i_C/v_L, la amplitud y las tensiones de nodo de un tramo de transitorio (`SolucionTransitorio.dual`, `amplitud`, `sonda`/`tension`,
también con diodos), el régimen previo con varios almacenadores (`permanente_de_todos`, `solucion_permanente`), la corriente de la fuente
del punto Q del MOS y los cortes de la recta ac.

PARCIALES (la prueba aún hace parte del trabajo; no cuentan como resueltos): circuitos que la prueba heredada transcribió **ya
reducidos** (pequeña señal, un Thévenin de la resolución) porque los enunciados originales no están en el repositorio; diseños que
despeja la prueba (R_S, R_S1, R_G2, K de F16-17); lecturas de Bode y fórmulas sobre la expresión oficial (R17-P3, R18-P3); la analogía
masa–muelle (R19-P7, R20-P6); potencias, energías y combinaciones de salidas (F14-15 P5, R17-P4 R_eq, CCE 02/03 P v_o, 11/12 P E_C); el
problema 1 del examen C de AC2 (solo sympy: no hay circuito).

Defecto hallado al revisar: dos `xfail` estrictos de `test_circuits_upc_discrepancias_oficial_parciales.py` «pasaban» porque llamaban a
una función que se había retirado (`AttributeError`). Todos los `xfail` de discrepancias exigen ahora `raises=AssertionError`, y un
barrido con `--runxfail` de todos los ficheros de exámenes no encontró otro error escondido (los tres `InvarianteRota` que aparecen están
declarados como tales). Otro: `test_circuits_ejercicios_cce_transitorios.py` no llevaba la marca local-only (D17) ni entraba en la
auditoría: la regla de nombres de CI-16 buscaba «cce_20»; ahora «_cce_».

**MIT y TU Delft, revisados a mano el 2026-11-29 (segunda tanda)** — todos los ficheros de exámenes de 6.003, 6.012, 6.013, 6.101, 6.622
y TU Delft (y 6.01SC). Recuento por apartado catalogado (cada apartado en un solo fichero; los que se repetían se retiraron o constan como
«EN OTRO FICHERO»):

| Estado | Apartados |
|---|---|
| Resuelto por el motor y coincide | **92** (6.01SC 18; 6.012 39; 6.003 22; 6.101 5; 6.013 1; 6.622 3; TU Delft 4) |
| PARCIAL (la prueba aún hace parte; no cuenta) | **168**, más 4 PARCIAL y además con discrepancia |
| DISCREPANCIA declarada (`xfail` estricto con `raises=AssertionError`) | **11** |
| NO SOPORTADO | **102** |
| Excluido con motivo | 1 (6.01SC) |

Cómo leerlo: el número de «motor» bajó mucho frente a los recuentos anteriores de esta página porque antes contaba como «motor» cualquier
prueba que llamara al motor aunque la prueba escribiera la fórmula impresa (ficheros `*_formulas_motor`, `*_mathlab*_motor`), eligiera
valores en lugar de una respuesta simbólica, buscara por bisección o barrido, calculara sobre las salidas o diera al motor la respuesta
para comprobarla. Esos son ahora PARCIALES. Por curso: 6.013 y 6.622 quedan casi enteros en PARCIAL (problemas de campos y de electrónica
de potencia con respuesta simbólica o fórmula impresa); 6.012 es donde más resuelve el motor.

Lo que el motor hace ahora y antes hacía la prueba (2026-11-29): inversor MOS con λ y datos de proceso (`calc_inversor_mos`),
Wp/Wn para una V_M (`calc_inversor_cmos_vm`), anchos para un retardo (`calc_inversor_cmos_tp`), energía y potencia de conmutación
(`calc_inversor_energia`), escalado de r_d y C_d (`calc_escalado_diodo`), Poisson con dopado lineal a tramos (`calc_poisson_tramos`),
perfil de base corta y kT/q del enunciado (`calc_capacidad_difusion`), MOSFET desde μC_ox y W/L (`mos_componente`), la entrada de
continua que da una salida (`barrido_dc.entrada_para_salida`), frecuencia de −3 dB e impedancia de entrada en pequeña señal
(`respuesta_frecuencia`), pequeña señal desde la polarización (`parametros_de_polarizacion`), H(s) de un circuito para `control`
(`mna_simbolico.transferencia_tf`), corriente de salida del op-amp en `solucion_mna`, `calc_mos_punto` en banda plana y umbral,
`calc_mos_canal`/`calc_mos_lineal` con C_ox de t_ox, `calc_semiconductor` con varias impurezas y σ, `calc_dcdc` con P_o, rizado relativo
y rampa de compensación.

**Defecto del motor hallado al revisar (arreglado):** el MOSFET de nivel 1 de producción no intercambiaba drenador y fuente con
V_DS < 0. Con λ > 0 la corriente se anulaba en V_DS = −1/λ (raíz espuria: un inversor CMOS daba 15 V a la salida con VDD = 5 V,
con el certificado de conservación en verde), y con V_GD > V_T > V_GS lo daba en corte. Ahora se evalúa intercambiado, como SPICE
(`tests/test_circuits_mos_simetria.py`; la prueba antigua que fijaba el síntoma en `test_circuits_motor_vs_ocw_6012.py` pasó a regresión).
Efecto colateral: `test_circuits_transitorio_transistores.py` daba por cortado un NMOS que en realidad conduce al revés; corregido.

**Discrepancias nuevas al usar los datos literales del enunciado:** 6.012 quiz 1 de 2001 P4, P5(a)(d) y P6 (el enunciado da
kT/q = 0,025 V y la solución usa la regla de 60 mV/década); 6.012 final de 2001 P5(b) con el circuito completo (−1,82 frente a −1,2; con
el modelo Gmo/Rout que da el enunciado coincide).

**Fuera de la regla 11 (con motivo):** `test_circuits_examen_cce_20240112.py` (el examen no trae solución: pruebas `*_oraculo`),
`test_circuits_ci2_examenes.py` (casos del spec, no exámenes oficiales: red de regresión) y `test_circuits_motor_vs_ocw_6012.py` (motor
frente a oráculos propios, pruebas `*_oraculo`).

Inventario de señales (heurística sintáctica, pista para la revisión a mano, no veredicto; no ve cuentas escondidas en funciones
auxiliares, que se revisaron a mano): `docs/labs/CIRCUITS_REGLA11_AUDITORIA.md` (`python tools/auditoria_regla11.py --write`): **0 señales
en 60 ficheros, los 60 revisados a mano** el 2026-11-29 (antes 470 en 42 de 67). `tests/test_tools_auditoria_regla11.py` exige que los
revisados sigan sin señales. Los recuentos «con motor» de las secciones anteriores de esta página son históricos y **no** significan
«resuelto por el motor».

## Capacidades añadidas al motor para los «no soportado» con cifra oficial (2026-11-30)

Objetivo: dar al motor lo que le faltaba para resolver apartados catalogados como NO SOPORTADO (o PARCIAL porque la prueba hacía
parte del trabajo) que tienen enunciado en texto y cifra oficial. Cada capacidad lleva un segundo camino independiente y pruebas de
dominio en `tests/test_circuits_capacidades_2026_11_30.py` (casos normales, fronteras, entradas inválidas, rechazos declarados;
oráculos numpy/scipy y formas cerradas).

| Capacidad nueva | Dónde | Segundo camino | Ejercicios oficiales que pasan a resolverse |
|---|---|---|---|
| Extremo global de x(t) y balance de energía de un transitorio (red sin fuentes; rehúsa si el último tramo no decae) | `transitorio_metricas.py` | energía de una red RLC con diodo contra ∫v²/R por scipy (prueba de dominio) | 6.622 PS0.1 Imax (900 y 450 V), E = 72,9 J, y t1 con `solve_con_diodos` sobre la figura |
| RLC serie/paralelo: ω₀, α, ζ, Q, régimen, raíces | `calc_potencia_conmutada.calc_rlc` | Q = ω₀/Δω por bisección de media potencia | 6.622 PS0.1 Q = 0,34 y polos −8954/−56406 |
| Corriente de línea de un puente con I_d constante (FP, THD, DPF) | `calc_rectificador_linea` | Gauss de la onda de línea | 6.622 PS7.1 (0,955 y 0,900) |
| Armónico n de un tren de pulsos; caso peor de la entrada de un buck | `calc_armonico_pulsos`, `calc_buck_entrada_armonico` | Fourier por Gauss; malla del rango | 6.622 PS10.1 Ix,1 = 6,36 A |
| Carga de potencia constante r_E = −V²/P | `calc_carga_potencia_constante` | derivada numérica | 6.622 A10(b) r_E = −40 Ω (R‖r_E: PARCIAL, R viene de (a)) |
| Núcleo de hoja con/sin entrehierro (A_L, L, NI máx, I_sat, energía) | `magneticos.calc_nucleo` | energía de campo por partes y L·I = N·Φ | 6.622 PS3.1(b)-(e) |
| Reset del forward; estrés de convertidores indirectos | `calc_forward_reset`, `calc_estres_indirecto` | flujo neto nulo; V·I de las ondas | 6.622 PS4.1 (12,5 y 11,1 V); PS4.2(c) D = 5/6 y 7,2 P (antes PARCIAL) |
| Constantes de tiempo en circuito abierto | `respuesta_frecuencia.constantes_tiempo_circuito_abierto` | R por 1 A y por 1 V | 6.012 final spr01 P5(c) τgs, τdb |
| Excursión de salida en gran señal hasta que un MOS sale de saturación | `barrido_dc.excursion_salida` | holgura V_DS − V_ov ≈ 0 en cada borde | 6.012 final spr01 P5(d): quién limita y simetría |
| Subumbral con W/L, μ, C*ox y potencia con V_DD | `dispositivos_ext.calc_mos_subumbral` | EKV del motor | 6.012 S08 e2 P3f (~1e-17 W) |
| BJT de regiones cortas: minoritarias en los bordes, δ_E, β_F, dopado para un β | `calc_dispositivos_fisica.calc_bjt_base_corta` | J_e/J_h de difusión | 6.012 F09 e1 P1(d)(i)-(iii) |
| Medio con ε complejo, también activo (α < 0); onda plana por su exponente (ω, TE/TM) | `rf_lineas.calc_propagacion_medio`, `calc_onda_plana` | fórmulas reales de α, β; k₀ por otro orden | 6.013 Quiz 2 P2(a)(b), P3 |
| Plasma (ω_p, δ), frecuencia para una δ en un conductor, frontera dieléctrica desde ε_r | `rf_lineas.calc_plasma`, `calc_frecuencia_profundidad`, `calc_frontera_dielectrica` | δ de ω → 0; Im k de ε − jσ/ω; R + T = 1 y r_TM(θ_B) = 0 | 6.013 pset05 5.2(a), 5.2(b) ω; 5.1(c)(d) (antes PARCIAL) |
| Ecuación diferencial entrada-salida del circuito (literal) | `mna_simbolico.ecuacion_diferencial_mna` | H reconstruida contra `transferencia_mna` | 6.003 HW4 P6(c) |
| Diagrama de bloques DT y rango de estabilidad en un parámetro (orden ≤ 2) | `sfg_discreto.py` | test de Jury del motor de control | 6.003 F11 final P2 (K > 4,5) |
| Ecuación en diferencias con condiciones iniciales (raíces racionales, segundo miembro constante) | `sfg_discreto.recurrencia_cerrada` | recurrencia iterada 30 pasos (exacto) | 6.003 HW1 P2 |
| Teoremas del valor inicial y final de una X(s) racional con retardos (aplicabilidad por Routh–Hurwitz exacto) | `laplace_valores.valores_inicial_final` | raíces numéricas (numpy) | 6.003 HW4 P4 (las 6 transformadas) |
| Despeje de un bloque desconocido de un lazo (H lineal-fraccional en él) | `sfg_discreto.despeja_bloque` | H recompuesta reproduce el dato en 3 puntos | 6.003 HW2 Q3 ((2+2R)/(3+2R)) |
| Régimen permanente promediado de un convertidor (balances de voltios-segundo y carga, literal en D) | `promediado_literal.regimen_promediado` | el estado hallado anula los balances en puntos racionales; el disparo periódico numérico queda como contraste | 6.622 A2 (zeta: V2/V1 = D/(1−D), VC1 = −V2) y A4(b)(d) (bobina con toma) |
| Granja de vías térmicas (R del sustrato, de un vía chapado, número de vías) | `calc_potencia_conmutada.calc_vias_termicas` | corona integrada por anillos | 6.622 PS5.2(a) (69,6; 134,83; 6 y 4 vías; el 3,43 impreso es DISCREPANCIA: vale 3,456) |
| Diseño de VCO LC de par cruzado (también con C fija en serie con el varactor) | `rf_sistemas.calc_vco_lc` | ruido de fase y f₀ del diseño | TU Delft ET4252 Q1(e) 2007-08-30, 2008-01-23, 2008-08-28 y el lazo de 2009-01-21 (el resto de 2009: DISCREPANCIA, la solución redondea Q_TK a 10) |
| Equilibrio de una pila de concentración | `tecnologia.calc_pila_concentracion` | bisección de Nernst sobre el avance | OpenStax CYL 17.8 (0,000 V y 0,30 M) |
| Circuito magnético literal: L = N²/Σℜ (límite μ → ∞), fuerza por coenergía magnética y eléctrica, V(t) con geometría variable; núcleo ideal de varias patas | `magnetico_literal.py` | derivada contra diferencias centradas y L contra la suma de reluctancias (pruebas de dominio) | 6.013 PS3.1(a)(b), PS3.4(a)(b)(c)(e); 6.622 A3 (I3 = (N3/R)(V1/N1 + V2/N2)) |
| Diodo de dopado a tramos polarizado: saltos en las zonas neutras, φ_b y V_AB | `calc_dispositivos_fisica.calc_diodo_tramos_polarizado` | integral de d ln|N| en la zona neutra | 6.012 F09 e1 P2(e)(g) (0,018 V; −12,54 V) |

**Discrepancias nuevas declaradas** (`xfail` estricto con `raises=AssertionError`), todas porque la solución aproxima o redondea
antes de seguir: 6.012 final spr01 P5(c) τgd y fH (Miller Rs·Cgd·(1+|Av|) frente a la R exacta del método; 4,16 frente a 4,4 GHz),
P5(d) excursión (linealizada 1,1 V frente a 1,29 V en gran señal); 6.013 pset05 5.2(b) f (8,99e14 con δ redondeado frente a 9,00e14);
ET4252 Q1(e) 2008-01-23 ganancia de lazo (6,0 con valores redondeados frente a 6,06).

**Siguen fuera, con motivo** (81 entradas del inventario de NO SOPORTADO al cierre del 2026-11-30, sacado de los `CATALOGO` de los ficheros de
exámenes): respuestas en figura, croquis o cualitativas; respuestas simbólicas que el motor aún no da en forma literal (6.013
5.1(a)(b), con raíces de ε); diseños con elecciones del autor (6.013 PS3.1(c)-(e), 6.622 PS3.2.B, PS4.2(c) 4 P); topologías que solo
están en una figura no transcrita (6.012 final 2005 P3); señales y sistemas abstractos de 6.003 que
corresponden al Math Lab (otro Lab: no se ha tocado); datos que el PDF no imprime (6.622 PS5.1 T_A, PS10.1 I_y,1, PS10.2/10.3).

Comprobaciones (locales, Linux, 2026-11-30): las pruebas de dominio nuevas (`tests/test_circuits_capacidades_2026_11_30.py`) y
cada fichero de exámenes tocado pasan; `python tools/auditoria_regla11.py`: 0 señales en 60 ficheros. La CI de GitHub no se ha
ejecutado. Lo que esto **no** prueba: la corrección general de cada calculadora fuera de los casos ejercitados (reglas 1 y 2 de AGENTS.md), ni que la
lista de capacidades que faltan sea exhaustiva (solo cubre lo que pedían los apartados catalogados).
