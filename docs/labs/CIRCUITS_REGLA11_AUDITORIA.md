# Circuitos: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/auditoria_regla11.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano.

| Fichero | Revisado a mano (2026-11-29) | Pruebas con señales | Señales |
|---|---|---|---|
| `test_circuits_ac2_upc_garcia.py` | sí | 0 | 0 |
| `test_circuits_berkeley_105_oficial.py` | no | 0 | 0 |
| `test_circuits_ci10_examen_ucsb_ece218a_2014.py` | no | 5 | 13 |
| `test_circuits_ci11_examen_mit622_2023.py` | no | 2 | 4 |
| `test_circuits_ci12_examen_psu_ece317.py` | no | 1 | 2 |
| `test_circuits_ci12_examen_sevilla_gum.py` | no | 1 | 2 |
| `test_circuits_ci13_dorado_examenes.py` | no | 3 | 6 |
| `test_circuits_dispositivos_inversos_oficial.py` | no | 0 | 0 |
| `test_circuits_dopado_inverso_oficial.py` | no | 0 | 0 |
| `test_circuits_ehu_de_oficial.py` | no | 0 | 0 |
| `test_circuits_ejercicios_cce_resueltos.py` | sí | 0 | 0 |
| `test_circuits_ejercicios_cce_transitorios.py` | sí | 0 | 0 |
| `test_circuits_examen_cce_20240112.py` | sí | 0 | 0 |
| `test_circuits_examenes_tc_resueltos.py` | sí | 0 | 0 |
| `test_circuits_inverso_oficial.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6003_6101_formulas_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_ampliacion.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_examenes.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_mathlab2_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_mathlab_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_pdf2_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003_pdf_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_examenes_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_final_fall05_motor2.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_final_spr01_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_formulas_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_mathlab_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_pdf_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_q1_fall05_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_q1_spr01_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_q2_fall05_motor2.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_q2_finales_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_q2_spr01_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_6622_motor2.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_ampliacion.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_examen_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_mathlab2_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_mathlab_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_ondas_pdf_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_pset03_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6013_quizzes_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_601sc_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6101.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6101_ps5.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_6013_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_ampliacion.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_assess02_zeta_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_evaluaciones.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_evaluaciones_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_formulas_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_mathlab2_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_mathlab_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_pdf_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_ps02_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_ps03_ps07_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6622_ps04_motor.py` | sí | 0 | 0 |
| `test_circuits_mos_tramos_oficial.py` | no | 0 | 0 |
| `test_circuits_motor_vs_ocw_6012.py` | sí | 0 | 0 |
| `test_circuits_parciales_ac_resueltos.py` | sí | 0 | 0 |
| `test_circuits_tramos_bjt_oficial.py` | no | 0 | 0 |
| `test_circuits_tramos_potencias_oficial.py` | no | 0 | 0 |
| `test_circuits_tudelft_et4119.py` | sí | 0 | 0 |
| `test_circuits_tudelft_et4252_motor.py` | sí | 0 | 0 |
| `test_circuits_tudelft_formulas_motor.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_ac2.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_cce_resueltos.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_cce_transitorios.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_parciales.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_tc.py` | sí | 0 | 0 |
| `test_circuits_uvigo_de_oficial.py` | no | 0 | 0 |

Ficheros: 74; con señales: 5; señales: 27; revisados a mano: 60.
