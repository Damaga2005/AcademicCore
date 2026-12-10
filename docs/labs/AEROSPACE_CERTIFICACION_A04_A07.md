# AerospaceLab — certificación de A-04, A-05, A-06 y A-07 (inventario canónico)

> **Estado 2026-12-10: NO CERTIFICADO.** La puerta `python tools/aero_cert_gate_a04_a07.py` sale con 1
> mientras haya ítems que no sean OFICIAL o NA. El inventario está en
> `tools/aero_cert_inventario_a04_a07.py`. Solo cuenta como OFICIAL un examen, libro, clave de
> respuestas o norma con solución impresa, resuelto por el motor y coincidente (regla 11).
> Lo publicado no oficial (PH-03) no certifica.
>
> Además de la puerta, certificar exige que pasen la suite local y la CI de GitHub. Esta última no
> se ha ejecutado para este inventario.
>
> Resumen de estado, lo que falta y las limitaciones: `AEROSPACE_ESTADO_Y_LIMITACIONES.md`.
> La puerta de A-01/A-02/A-03 (`AEROSPACE_CERTIFICACION_A01_A03.md`) es independiente: este
> inventario no la sustituye ni comparte ids con ella.

## Salida actual de la puerta

```
familia    OFICIAL  PUBLICADA    ORACULO    PARCIAL      HUECO         NA
A-04            14          0          5          4          0          3
A-05             8          0          0          1          0          0
A-06            10          1          3          2          1          0
A-07             3          0          0          0          0          3

NO CERTIFICADO: 23 ítems pendientes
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
| Cadena genérica e inversas sin caso oficial directo | EN-03b, EN-05, EN-10, EN-19 (retardo d/c), EN-18b (margen en espacio profundo) | ORACULO |
| BER/Shannon de frontera SIGNALS sin ejercicio oficial de satélite | PH-01, PH-02b | ORACULO |
| Saleh AM/AM-AM/PM con coeficientes como datos, sin caso oficial | PH-14 | ORACULO |
| Ganancia de codificación solo con tutorial publicado | PH-03 | PUBLICADA |
| El test aporta un dato derivado o el alcance está a medias | EN-13 (diversidad como dato), EN-15 (pointing/polarización/Rayleigh/BER Rice con modelo; Loo no), EN-17 (posición GPS: sesgo oficial con posición dada; solver sin caso oficial), EN-20 (C/I adyacente compuesto, sin caso oficial), PH-13 (roll-off y eficiencia espectral con entrada, sin caso oficial), PH-12b (ALOHA: intentos/retardo con back-off fijo sí; política real no), RU-07 (componentes sí, incl. Sol atenuado por patrón; modelo de flujo solar no) | PARCIAL |
| No implementado | EN-23 (E0/interfaz de enlace), PH-15 (preguntas NPTEL excluidas S6-P1/S6-P8/S7-P8/S7-P10) | HUECO |

## Cómo reproducir

```bash
py -3 tools/aero_cert_gate_a04_a07.py
py -3 -m pytest -q -p no:cacheprovider tests/test_aero_cert_inventario_a04_a07.py tests/test_aero_aloha.py tests/test_aero_retardo_propagacion.py tests/test_aero_temperatura_cielo.py tests/test_aero_saleh.py tests/test_aero_perdidas_apunt_polariz.py tests/test_aero_ancho_ocupado.py tests/test_aero_gnss_posicion.py tests/test_aero_validacion_oficial_york_aloha.py tests/test_aero_validacion_oficial_unitn_friis.py tests/test_aero_validacion_oficial_toronto_linkbudget.py tests/test_aero_validacion_oficial_upm_cubesat.py tests/test_aero_validacion_oficial_york_shannon.py tests/test_aero_enlace_nptel.py tests/test_aero_diagrama_enlace.py tests/test_aero_ganancia_codificacion.py tests/test_f8p5_satcom.py
```