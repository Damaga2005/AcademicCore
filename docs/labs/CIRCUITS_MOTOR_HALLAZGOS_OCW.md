# Circuitos: qué se sabe del motor tras contrastarlo con problemas de MIT 6.012 (2026-11-15)

Evidencia: `tests/test_circuits_motor_vs_ocw_6012.py` (28 pruebas pasan, 5 `xfail(strict=True)` que recogen el comportamiento correcto esperado). Comando:
`python -m pytest tests/test_circuits_motor_vs_ocw_6012.py -p no:cacheprovider`. Oráculos: implementaciones propias del modelo Level 1 (corte, triodo y
saturación con λ), nodal exacto con NumPy, fórmulas cerradas; no ngspice (no disponible aquí).

## Qué coincide con el oráculo independiente

| Elemento del motor | Datos | Resultado |
|---|---|---|
| `solve_nonlinear_dc`, curva de transferencia de un inversor CMOS (Quiz 2 de 2001, P1) | 10 de 11 tensiones de entrada, de 0,6 a 4,9 V | Vout coincide a 5·10⁻⁵ V (corte, triodo y saturación) |
| `solve_small_signal_ac`, ganancia del inversor en VM | λ = 0,1 | 14,6, igual que la derivada numérica del oráculo (el examen imprime 11,7) |
| `solve_small_signal_ac`, amplificador CMOS complementario (Final de 2001, P5) | RS = RL = 1 kΩ | −1,818 = oráculo del modelo completo; el examen imprime −1,2 |
| `solve_small_signal_ac`, amplificador bipolar de 50 Ω (Final de otoño 2005, P1) | I1 = 0,5 mA, I2 = 1 mA, βF = 200 | 24,9 (nodal exacto 24,9; impreso 25); Rin 50 Ω; f(−3 dB) 79,2 MHz (impreso 79) |
| `calc_pn` | Na = 1e17, Nd = 1e16 cm⁻³, V = 0, −1, −5 V | coincide a 1e-9 con Poisson en vaciamiento con sus constantes; Q(−5 V) = −1,3·10⁻⁷ C/cm² como el impreso |
| `calc_inversor_mos` (CMOS, λ = 0) | kp/kn = 16/9 | VM = 2,5 V exacto; VIL, VIH, NML, NMH a 2·10⁻⁴ V de una búsqueda independiente |

Las dos diferencias frente al examen (ganancia 14,6 frente a 11,7 y −1,82 frente a −1,2) no son errores del motor: las soluciones impresas omiten el
factor (1 + λVds) en gm y en la corriente. El motor implementa el modelo completo.

## Defectos y límites del motor encontrados

| # | Hallazgo | Tipo | Prueba |
|---|---|---|---|
| 1 | Inversor CMOS con λ = 0,1 y Vin ≤ 0,45 V: devuelve `CONVERGED` con **Vout = 15 V = VDD + 1/λ** (VDD = 5 V) y `conservation_checks.passed = True`. Causa probable: en conducción inversa del PMOS, 1 + λVDS se anula en VDS = −1/λ y la corriente es 0 (raíz espuria). Lo correcto es 5 V. | **Defecto** (resultado no físico certificado como correcto) | `test_e1_defecto_del_motor_solucion_no_fisica_con_entrada_baja` y su `xfail` |
| 2 | Mismo inversor con λ = 0: el DC por defecto `DIVERGED` a Vin = 0,3 V | Límite | `test_e1_lambda_cero_...` (`xfail`) |
| 3 | Inversor sin carga ni ancla: `SINGULAR_JACOBIAN` en la iteración 0 (arranque nulo, salida flotante, ambos al corte). Falla cerrado; se evita con un ancla de 1e12 Ω | Límite | `test_e1_limite_del_motor_inversor_sin_ancla_falla_cerrado` |
| 4 | BJT con fuente de corriente ideal en el emisor (la polarización típica de los textos): el DC por defecto `DIVERGED`; con `limit_junctions=True` converge al punto correcto | Límite | `test_e6_defecto_...` y su `xfail` |
| 5 | El solver DC no admite condensadores (`UNSUPPORTED`): hay que quitarlos para el punto de trabajo; `solve_small_signal_ac` solo admite un `dc_result` con los mismos nudos | Límite documentado | `test_e6_*` |
| 6 | Convenio de la fuente `I`: la corriente sale por el pin «+» (al revés que SPICE). Una fuente mal orientada solo se nota en el resultado | Convención | `_ci` en el test |
| 7 | `calc_semiconductor` y `calc_pn` fijan ni (1,5e10 cm⁻³ salvo que se indique), εs = 11,7 ε0 y kT/q a 300 K: sus cifras difieren de los exámenes (ni = 1e10, εs = 1,05e-12, 0,025 V) en 1-80 % según la magnitud | Constantes fijas | `test_e4_*` |

## Lo que NO se ha comprobado

- Transitorio de MOS y capacidades de unión sin tarjeta `.MODEL` (el motor lo declara no hecho); las capacidades se pusieron como condensadores.
- BJT con tensión de Early (el motor no modela VA): los ejercicios con VA no se contrastaron.
- Ningún contraste con ngspice (no instalado en este entorno).
- El defecto 1 no se ha localizado en el código; la causa es una hipótesis razonada a partir de la fórmula documentada del modelo.
