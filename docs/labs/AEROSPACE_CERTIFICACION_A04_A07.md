# AerospaceLab — certificación de A-04, A-05, A-06 y A-07 (inventario canónico)

> **Estado 2026-12-10, sincronizado el 2026-12-11 (capa 70, solo documental): NO CERTIFICADO.** La puerta `python tools/aero_cert_gate_a04_a07.py` sale con 1
> mientras haya ítems que no sean OFICIAL o NA. El inventario está en
> `tools/aero_cert_inventario_a04_a07.py`. Solo cuenta como OFICIAL un examen, libro, clave de
> respuestas o norma con solución impresa, resuelto por el motor y coincidente (regla 11).
> Lo publicado no oficial (PH-03) no certifica.
>
> Además de la puerta, certificar exige que pasen la suite local y la CI de GitHub. Esta última no
> arranca jobs por billing de la cuenta de GitHub para este inventario (verificado en los runs de merge).
>
> Resumen de estado, lo que falta y las limitaciones: `AEROSPACE_ESTADO_Y_LIMITACIONES.md`.
> La puerta de A-01/A-02/A-03 (`AEROSPACE_CERTIFICACION_A01_A03.md`) es independiente: este
> inventario no la sustituye ni comparte ids con ella.

## Salida actual de la puerta

```
familia    OFICIAL  PUBLICADA    ORACULO    PARCIAL      HUECO         NA
A-04            18          0          3          3          0          3
A-05             8          0          0          1          0          0
A-06            15          1          3          2          1          0
A-07             3          0          0          0          0          3

NO CERTIFICADO: 14 ítems pendientes
  - EN-05 [A-04] ORACULO: Cadena genérica LinkLeg/forward_budget y presupuesto completo de enunciado (statement_link_budget): C/N0, C/N, Eb/N0, requerida por BER y margen — tests de dominio F8-P5 y tests/test_aero_enlace_extendido.py (oráculo float con inversión BER por erfc); sin caso oficial directo
  - EN-10 [A-04] ORACULO: Inversas cerradas: EIRP requerida (cadena y para C/N0 desde distancia/frecuencia), Ptx mínima, Rb máxima de módem y de Shannon — tests de dominio F8-P5 y tests/test_aero_enlace_extendido.py (inversa de PIRE con oráculo float); sin caso oficial de satélite
  - EN-13 [A-04] PARCIAL: Atenuación conjunta con diversidad (la ganancia de diversidad entra como dato; el cálculo desde lat/lon es A-03 UP-07) — tests/test_aero_enlace_nptel.py (S5-P7: resta trivial con el dato oficial de S5-P1)
  - EN-15 [A-04] PARCIAL: Pérdidas misceláneas tipadas sumadas (LossEntry) y modelos de apuntamiento (parabólica 12·(θ/θ_3dB)²), de polarización lineal ideal (cos²φ), de multicamino Rayleigh (margen/outage), BER media Rice (Craig+MGF) y BER media Loo (modelo declarado, shadowing lognormal) — tests/test_f8p5_satcom.py (suma y límites) y tests/test_aero_perdidas_apunt_polariz.py (puntos de definición 3/12 dB, oráculo float, cruzadas UNSUPPORTED); sin caso oficial
  - EN-18b [A-04] ORACULO: Margen C/N0 de espacio profundo (G/T, pérdidas y requerida como datos; sin preset de misión ni de red DSN) — tests/test_aero_enlace_extendido.py (oráculo float a 1 UA); sin caso oficial
  - EN-20 [A-04] PARCIAL: Presupuesto C/I con interferencia de satélite adyacente usando el patrón de antena S.465-6 (patrones ya inventariados en A-03) — tests/test_aero_enlace_extendido.py (compuesto con oráculo float S.465); sin caso oficial compuesto
  - RU-07 [A-05] PARCIAL: Temperatura de antena por componentes: cielo por absorción, spillover (fracción x T_suelo), cósmica y Sol (S·Ae/(2k) con el flujo como dato, atenuado por el patrón según la separación angular antena-Sol), sumadas; flujo RJ de disco con Tb como dato y sin efeméride de flujo — tests/test_aero_temperatura_cielo.py, tests/test_aero_componentes_ruido.py y tests/test_aero_temperatura_sol.py (oráculos float); sin caso oficial (NPTEL S1-P1 sigue excluida)
  - PH-01 [A-06] ORACULO: Curvas BER exactas (BPSK/QPSK/BFSK/OOK), Eb/N0 requerida por inversión y entrada/salida en dB de ambas — tests de dominio F8-P5, oráculo erfinv de QPSK en test_aero_ganancia_codificacion.py y erfc en tests/test_aero_capa_fisica_extendida.py; sin ejercicio oficial de capa física de satélite (COVERAGE_CATALOG A-06)
  - PH-02c [A-06] ORACULO: C/N requerida por eficiencia espectral para eta finita (inversa de Shannon en dB) — tests de dominio (eta=1 -> 0 dB en tests/test_aero_capa_fisica_extendida.py); sin caso oficial
  - PH-03 [A-06] PUBLICADA: Ganancia de codificación con la curva del código como dato — tests/test_aero_ganancia_codificacion.py (tutorial Langton «Link Budgets», no examen ni norma)
  - PH-12b [A-06] PARCIAL: Intentos esperados sin límite y retardo ALOHA con back-off fijo declarado como dato — tests/test_aero_aloha.py y tests/test_aero_capa_fisica_extendida.py (oráculos float); sin caso oficial
  - PH-13 [A-06] PARCIAL: Ancho ocupado de enlace (1+α)·Rs y eficiencia espectral Rb/B con entrada satcom (directo: la guarda F8-P5 no permite importar comms/pulse) — tests/test_aero_ancho_ocupado.py y tests/test_aero_capa_fisica_extendida.py (puntos de definición y dominio); la pregunta NPTEL S6-P7 está excluida por opciones incompletas
  - PH-14b [A-06] ORACULO: Saleh en coeficientes AM/AM-AM/PM del amplificador (TWTA) y amplitud de entrada de compresión de 1 dB — tests/test_aero_saleh.py (oráculo float, máximo AM/AM y saturación de fase, punto de 1 dB); sin caso oficial
  - PH-15 [A-06] HUECO: Preguntas NPTEL excluidas sin modelo justificable: S6-P1 (FDMA con actividad vocal), S6-P8 (enunciado cortado), S7-P8 (relación IMD3 2:1), S7-P10 (desfase de reloj 45 días) — docs/labs/AEROSPACE_VALIDACION_OFICIAL_NPTEL.md (excluidas con motivo); no se codifica una regla para el ejercicio
```

La lista ítem a ítem, con su evidencia, es la salida completa de la puerta (se regenera con
`py -3 tools/aero_cert_gate_a04_a07.py`).

## Criterio y límites de la evidencia

- La fuente oficial de A-04…A-07 es NPTEL noc17-ec14 (semanas 3 a 8), con respuesta de opción
  múltiple aceptada: coincidente si la opción más cercana al valor del motor es la aceptada y la
  desviación es ≤ 5 % (enteros: igualdad). Es el mismo criterio ya aplicado en A-02 (TV-04b,
  TV-23). Valida la opción, no los decimales. Detalle y supuestos en
  `AEROSPACE_VALIDACION_OFICIAL_NPTEL.md`.
- Los ítems DG-01, DG-03 y DG-04 montan **los mismos ejercicios** NPTEL (S3-P1, S3-P6, S3-P5,
  S3-P7, S4-P7) a través de `satcom/link_diagram.py`: validan el camino del diagrama, no son
  casos nuevos.
- Los patrones de antena S.580/S.465/Apéndice 8 y la propagación UIT están inventariados en
  A-03; aquí no se duplican (solo EN-20 cita el presupuesto compuesto que falta).
- OFICIAL aquí no prueba corrección general: cada coincidencia valida solo ese ejercicio con
  esos datos (reglas 1-2 de `AGENTS.md`).

## Lo que falta, en grupo

| Grupo | Ítems | Estado |
|---|---|---|
| Cadena genérica e inversas sin caso oficial directo | EN-05, EN-10, EN-18b (margen en espacio profundo) | ORACULO |
| BER/Shannon de frontera SIGNALS sin ejercicio oficial de satélite | PH-01, PH-02c | ORACULO |
| Saleh AM/AM-AM/PM con coeficientes como datos, sin caso oficial | PH-14b | ORACULO |
| Ganancia de codificación solo con tutorial publicado | PH-03 | PUBLICADA |
| El test aporta un dato derivado o el alcance está a medias | EN-13 (diversidad como dato), EN-15 (pointing/polarización/Rayleigh/Rice/Loo declarado con modelo; sin caso oficial), EN-20 (C/I adyacente compuesto, sin caso oficial), PH-13 (roll-off y eficiencia espectral con entrada, sin caso oficial), PH-12b (ALOHA: intentos/retardo con back-off fijo sí; política real no), RU-07 (componentes sí, incl. flujo RJ solar y Sol atenuado por patrón; efeméride no) | PARCIAL |
| No implementado | EN-23 (E0/interfaz de enlace), PH-15 (preguntas NPTEL excluidas S6-P1/S6-P8/S7-P8/S7-P10) | HUECO |

## Cómo reproducir

```bash
py -3 tools/aero_cert_gate_a04_a07.py
py -3 -m pytest -q -p no:cacheprovider tests/test_aero_cert_inventario_a04_a07.py tests/test_aero_aloha.py tests/test_aero_retardo_propagacion.py tests/test_aero_temperatura_cielo.py tests/test_aero_saleh.py tests/test_aero_perdidas_apunt_polariz.py tests/test_aero_ancho_ocupado.py tests/test_aero_gnss_posicion.py tests/test_aero_validacion_oficial_york_aloha.py tests/test_aero_validacion_oficial_unitn_friis.py tests/test_aero_validacion_oficial_toronto_linkbudget.py tests/test_aero_validacion_oficial_upm_cubesat.py tests/test_aero_validacion_oficial_york_shannon.py tests/test_aero_enlace_nptel.py tests/test_aero_diagrama_enlace.py tests/test_aero_ganancia_codificacion.py tests/test_f8p5_satcom.py
```

---

## Nota de estado posterior (2026-12-16)

Sin reescribir el veredicto histórico: la puerta se re-ejecutó el 2026-12-16 con `python tools/aero_cert_gate_a04_a07.py` (código de salida 1) y sigue en **NO CERTIFICADO**: 14 pendientes de 64 ítems (A-04 6, A-05 1, A-06 7, A-07 0), 44 OFICIAL y 6 NA. Por familia: A-04 18 OFICIAL / 0 PUBLICADA / 3 ORÁCULO / 3 PARCIAL / 0 HUECO / 3 NA; A-05 8 / 0 / 0 / 1 / 0 / 0; A-06 15 / 1 / 3 / 2 / 1 / 0; A-07 3 / 0 / 0 / 0 / 0 / 3. PH-15 sigue siendo el único HUECO, excluido motivado pero contado por la puerta. No hubo promociones. Sin CI de GitHub (billing).

