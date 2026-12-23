# Gate: CI-12.4 — Medida: sensores, ajuste, ruido e interferencias (2026-12-15)

Fecha: 2026-12-15 · Spec: `docs/labs/CIRCUITS_LAB.md` §13.4.2–§13.4.5, §21.2.2 ·
Código: `src/academic_core/domain/circuits/circuits/medida.py` (12 calculadoras registradas),
`circuits/sim_medidas.py` (medidas de forma de onda, familia `.meas` de CI-6, contenido afín),
`ui/medidas_import.py` (importación CSV en vistas, CI-7 ola 20).
Origen: ola CI-37; sin gate propio hasta hoy (verificado: no existía ningún
`GATE-CIRCUITS-LAB-CI12-4*`). Este gate audita ese contenido ya presente y ejercitado.

## 1. Veredicto

| Pieza (spec) | Estado | Cómo se comprueba |
|---|---|---|
| §13.4.2 Valores aberrantes (Grubbs, z, Chauvenet, IQR) | ✅ | `calc_aberrantes`; erfc por serie independiente + bisección de Chauvenet |
| §13.4.2 Veracidad/fidelidad (sesgo, σ, MAE, RMSE) | ✅ | `calc_veracidad_fidelidad`; RMSE directo y por identidad sesgo²+σ² |
| §13.4.3 Ajuste lineal y linealidad | ✅ | `calc_ajuste_lineal`; ecuaciones normales exactas (`Fraction`) + ortogonalidad de residuos |
| §13.4.3 Ajuste no lineal por transformación | ✅ | `calc_ajuste_linealizado`; Gauss–Newton sobre el modelo original |
| §13.4.4 RTD Callendar–Van Dusen (2/3/4 hilos) | ✅ | `calc_rtd`; ida y vuelta R→T→R + derivada numérica |
| §13.4.4 NTC (β, Steinhart–Hart, linealización) | ✅ | `calc_ntc`; R_lin anula d²V/dT²; SH reproduce los 3 puntos |
| §13.4.4 Termopar con unión fría (AD590) | ✅ | `calc_termopar_ucf`; V_o independiente de T_a al variar T_a |
| §13.4.4 Sonda compensada (BW, t_r) | ✅ | `calc_sonda`; RK4 del escalón + medida 10–90 % interpolada |
| §13.4.5 Ruido (densidad→rms, térmico, shot, ENBW) | ✅ | `calc_ruido`; integración Gauss–Legendre de e_n²(f) y \|H(f)\|² |
| §13.4.5 Interferencias (CMRR, PSRR, acoplamiento) | ✅ | `calc_interferencia`; acoplamiento resuelto con el MNA de CA de producción |
| Lazo 4–20 mA y escalas | ✅ | `calc_lazo_4_20`; recta por dos puntos en `Fraction` |
| Sensor de primer orden con retardo | ✅ | `calc_sensor_retardo`; respuesta en t_p y τ recuperada de t_p |
| Medidas de forma de onda (`.meas`) | ✅ (CI-6 §8.5/§8.9.4) | `sim_medidas.py`: niveles, flancos, periódicas, SR, energía/potencia por trapecio |
| Importar medidas reales (CSV) en vistas | ✅ (CI-7 ola 20) | `ui/medidas_import.py` sobre el dominio `medidas_reales`; conversión de unidades por base declarada |

## 2. Evidencia ejecutada (2026-12-15, local, sin CI de GitHub)

- `tests/test_circuits_ci37_medida.py` + `test_circuits_ci12_3_metrologia.py` +
  `test_circuits_ci6_medidas.py` → **67 passed** (auditoría CI-12, gate de evidencia §12).
- `tests/test_circuits_ci7_ola18_medidas.py` → **43 passed**.
- Vistas de medidas (`test_circuits_ci7_ola20_medidas_vistas.py`) dentro de la batería UI de
  CI-12 → incluidos en los **108 passed** de aquella pasada.
- Cada una de las 12 fichas declara su `metodo_alt` ejecutado (columna de la tabla §1);
  las 12 están llamadas en los tests anteriores.

## 3. Límites y alcance (declarado, no oculto)

- **Actualización 2026-12-17**: añadidos en `trazabilidad_metrologica.py` el procedimiento
  de calibración con patrón certificado e incertidumbre propia (`calc_calibracion_patron`)
  y la cadena de trazabilidad metrológica completa (`calc_trazabilidad_metrologica`), más
  el diseño inverso de conversión A/D–D/A y reloj SAR en `convertidores_datos.py`
  (`calc_diseno_adc_dac`). Los 3 huecos puntuales de UI de CI-12.1 (Jury, `error_constants`
  y Carta de Nichols) quedan cerrados en `ui/control.py`.
- §13.4.6 (conversión A/D–D/A y adquisición) vive en `sistemas_an.py`, `calc_analogico.py`
  y `convertidores_datos.py` (auditado por ficha en el gate de evidencia §11 y §28).
- §13.4.1 (GUM) es CI-12.3 con su propio gate; aquí solo se cruza en la propagación de ajustes.
- Sin CI de GitHub (instrucción expresa registrada en el gate de cierre de CI-6); la evidencia
  de arriba es local y de esta fecha.

## 4. Veredicto

**CI-12.4 cerrada en el alcance de `medida.py`** (sensores, ajuste, ruido e interferencias,
lazo 4–20 mA y retardo), con las medidas de forma de onda y la importación CSV como contenido
afín ya ejercitado. Quedan fuera, declarados: §13.4.6 (otros módulos) y la CI de GitHub.
