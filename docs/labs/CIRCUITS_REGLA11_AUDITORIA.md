# Circuitos: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/auditoria_regla11.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano.

| Fichero | Revisado a mano (2026-11-29) | Pruebas con señales | Señales |
|---|---|---|---|
| `test_circuits_ac2_upc_garcia.py` | sí | 0 | 0 |
| `test_circuits_ci2_examenes.py` | no | 0 | 0 |
| `test_circuits_ejercicios_cce_resueltos.py` | sí | 0 | 0 |
| `test_circuits_ejercicios_cce_transitorios.py` | sí | 0 | 0 |
| `test_circuits_examen_cce_20240112.py` | no | 4 | 11 |
| `test_circuits_examenes_tc_resueltos.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6003.py` | no | 4 | 16 |
| `test_circuits_mit_ocw_6003_6101_formulas_motor.py` | no | 7 | 10 |
| `test_circuits_mit_ocw_6003_ampliacion.py` | no | 4 | 13 |
| `test_circuits_mit_ocw_6003_examenes.py` | no | 3 | 7 |
| `test_circuits_mit_ocw_6003_mathlab2_motor.py` | no | 5 | 10 |
| `test_circuits_mit_ocw_6003_mathlab_motor.py` | no | 1 | 1 |
| `test_circuits_mit_ocw_6003_motor.py` | no | 2 | 3 |
| `test_circuits_mit_ocw_6003_pdf2_motor.py` | no | 14 | 28 |
| `test_circuits_mit_ocw_6003_pdf_motor.py` | no | 3 | 6 |
| `test_circuits_mit_ocw_6012.py` | no | 4 | 11 |
| `test_circuits_mit_ocw_6012_examenes.py` | no | 4 | 14 |
| `test_circuits_mit_ocw_6012_examenes_motor.py` | no | 5 | 6 |
| `test_circuits_mit_ocw_6012_final_fall05_motor2.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6012_final_spr01_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6012_formulas_motor.py` | no | 4 | 5 |
| `test_circuits_mit_ocw_6012_mathlab_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6012_pdf2_motor.py` | no | 3 | 7 |
| `test_circuits_mit_ocw_6012_pdf_motor.py` | no | 2 | 2 |
| `test_circuits_mit_ocw_6012_q1_fall05_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6012_q1_spr01_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6012_q2_fall05_motor2.py` | no | 2 | 8 |
| `test_circuits_mit_ocw_6012_q2_finales_motor.py` | no | 3 | 13 |
| `test_circuits_mit_ocw_6012_q2_spr01_motor.py` | no | 1 | 1 |
| `test_circuits_mit_ocw_6013.py` | no | 9 | 54 |
| `test_circuits_mit_ocw_6013_6622_motor2.py` | no | 3 | 3 |
| `test_circuits_mit_ocw_6013_ampliacion.py` | no | 7 | 15 |
| `test_circuits_mit_ocw_6013_examen_motor.py` | no | 2 | 5 |
| `test_circuits_mit_ocw_6013_mathlab2_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6013_mathlab_motor.py` | no | 2 | 4 |
| `test_circuits_mit_ocw_6013_ondas_pdf_motor.py` | no | 2 | 3 |
| `test_circuits_mit_ocw_6013_pset03_motor.py` | no | 1 | 1 |
| `test_circuits_mit_ocw_6013_quizzes_motor.py` | no | 1 | 1 |
| `test_circuits_mit_ocw_601sc_motor.py` | sí | 0 | 0 |
| `test_circuits_mit_ocw_6101.py` | no | 11 | 36 |
| `test_circuits_mit_ocw_6101_ps5.py` | no | 2 | 4 |
| `test_circuits_mit_ocw_6622.py` | no | 11 | 55 |
| `test_circuits_mit_ocw_6622_6013_motor.py` | no | 2 | 3 |
| `test_circuits_mit_ocw_6622_ampliacion.py` | no | 8 | 23 |
| `test_circuits_mit_ocw_6622_assess02_zeta_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6622_assess04_inductor_toma_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6622_evaluaciones.py` | no | 1 | 6 |
| `test_circuits_mit_ocw_6622_evaluaciones_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6622_formulas_motor.py` | no | 1 | 9 |
| `test_circuits_mit_ocw_6622_mathlab2_motor.py` | no | 6 | 13 |
| `test_circuits_mit_ocw_6622_mathlab_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6622_pdf_motor.py` | no | 1 | 2 |
| `test_circuits_mit_ocw_6622_ps02_motor.py` | no | 0 | 0 |
| `test_circuits_mit_ocw_6622_ps03_ps07_motor.py` | no | 1 | 1 |
| `test_circuits_mit_ocw_6622_ps04_motor.py` | no | 0 | 0 |
| `test_circuits_motor_vs_ocw_6012.py` | no | 11 | 36 |
| `test_circuits_ocw_manifiesto.py` | no | 1 | 1 |
| `test_circuits_parciales_ac_resueltos.py` | sí | 0 | 0 |
| `test_circuits_tudelft_et4119.py` | no | 2 | 8 |
| `test_circuits_tudelft_et4252.py` | no | 3 | 7 |
| `test_circuits_tudelft_et4252_motor.py` | no | 0 | 0 |
| `test_circuits_tudelft_formulas_motor.py` | no | 5 | 8 |
| `test_circuits_upc_discrepancias_oficial_ac2.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_cce_resueltos.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_cce_transitorios.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_parciales.py` | sí | 0 | 0 |
| `test_circuits_upc_discrepancias_oficial_tc.py` | sí | 0 | 0 |

Ficheros: 67; con señales: 42; señales: 470; revisados a mano: 12.
