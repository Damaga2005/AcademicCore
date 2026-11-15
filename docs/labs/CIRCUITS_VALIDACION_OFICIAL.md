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

Estado de la conversión «oráculo propio → motor» en Circuits Lab: hecho en los 6 ficheros MIT 6.012 sin motor (Q1/Q2/Final × 2 ediciones; los ficheros antiguos siguen en el repo y NO cuentan como validación). **Pendiente, sin auditar apartado a apartado:** el resto de exámenes y problemas (MIT 6.003/6.013/6.101/6.622, `test_circuits_mit_ocw_6012_examenes.py`, TUDelft, UPC/ETSETB, CCE, TC, libros). Algunos importan el motor, pero no se ha comprobado si el esperado es la cifra oficial.

Notas y límites:
* Tolerancias = precisión con que la solución imprime cada cifra (1 %–5 %; ver cada test). Las constantes de material del enunciado (ni, ε, kT/q) se pasan al motor; P4 de spr01 usa la regla de 60 mV/década para φ y kT/q = 0,025 V para n(0), como la solución.
* Las lecturas de las soluciones son de escaneos manuscritos a baja resolución; no se han recontrastado cifra a cifra con el PDF (no versionado).
* Este catálogo cubre 2 exámenes. NO valida el resto de Circuits Lab ni la corrección general de las calculadoras nuevas.

Calculadoras añadidas (`domain/circuits/circuits/calc_dispositivos_fisica.py`): `calc_pn_potenciales`, `calc_mos_estructura`, `calc_mos_punto`, `calc_vfb`, `calc_campo_lineal`, `calc_mos_lineal`, `calc_barra`, `calc_transporte`. Alcance: Si no degenerado, vaciamiento total, sustrato p para el MOS, sin cargas en el óxido. Segundo camino de cada una: ver su docstring (verifica consistencia interna; no es un oráculo externo).
