# AerospaceLab — certificación de A-01, A-02 y A-03 (inventario canónico)

> **Estado 2026-12-08, actualizado 2026-12-10 y sincronizado el 2026-12-11 (capa 70, solo documental): NO CERTIFICADO.** La puerta `python tools/aero_cert_gate.py` sale con 1 mientras haya
> ítems que no sean OFICIAL o NA. El inventario está en `tools/aero_cert_inventario.py`. Solo cuenta como OFICIAL un
> examen, libro, clave de respuestas o norma con solución impresa, resuelto por el motor y coincidente.
> Lo publicado no oficial (Braeunig, apuntes web, fuentes secundarias) **no certifica**.
>
> Además de la puerta, certificar exige que pasen la suite local y la CI de GitHub. Esta última no arranca jobs por billing de la cuenta de GitHub (verificado en los runs de merge de las capas 82–95; ningún job llegó a ejecutar).

> Resumen de estado, lo que falta y las limitaciones: `AEROSPACE_ESTADO_Y_LIMITACIONES.md`.

## Salida actual de la puerta

```
familia    OFICIAL  PUBLICADA    ORACULO    PARCIAL      HUECO         NA
A-01            65         10          8          4          0         10
A-02            10          2         10          2          0          3
A-03            12          0         14          1          0          0

NO CERTIFICADO: 51 ítems pendientes
  - AT-10e [A-01] ORACULO: Transferencia tangente en el perihelio con elipse dada por a (llegada no tangente) — tests de dominio (Simpson y vectores en float); sin caso oficial
  - AM-12b [A-01] PUBLICADA: Entradas directas empuje / impulso_especifico con ṁ, Ve, pe y Ae dados — tests/test_aero_validacion_oficial_braeunig.py
  - AM-16 [A-01] ORACULO: Reparto óptimo del cambio de plano — tests de dominio
  - AM-17 [A-01] ORACULO: Presupuesto de Δv de lanzamiento — tests de dominio
  - AS-01b [A-01] PUBLICADA: Elipse desde (a, e) — tests/test_aero_validacion_oficial_braeunig.py
  - AS-33h [A-01] ORACULO: Paso por un radio dado en la hipérbola (desde a o V∞): ν, H, M y tiempo dentro de r — tests de dominio (Newton en float); el caso ASU L5 tiene una errata (f = 64.8°) y no coincide en tiempos
  - AS-04 [A-01] PUBLICADA: Orientación del lanzamiento (i, ω, Ω) — tests/test_aero_validacion_oficial_braeunig.py
  - AS-06 [A-01] PUBLICADA: Estado en una anomalía — tests/test_aero_validacion_oficial_braeunig.py
  - AS-07 [A-01] PUBLICADA: Hipérbola desde (r, v, φ), tiempo hiperbólico — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-08 [A-01] PUBLICADA: Nodos de intersección — tests/test_aero_validacion_oficial_braeunig.py
  - AS-09 [A-01] PUBLICADA: Tasas J2 seculares y lunisolares — tests/test_aero_validacion_oficial_braeunig.py
  - AS-10 [A-01] PARCIAL: Arrastre por vuelta y vida desde el enunciado (atmósfera 1976 del motor y área desde dimensiones; con la ρ/H de la tabla de Braeunig coincide, con US76-1976 difiere por modelo) — tests/test_aero_validacion_oficial_braeunig.py
  - AS-11c [A-01] ORACULO: Elementos desde (r, v), circular (u, l) — tests de dominio
  - AS-13 [A-01] PUBLICADA: Salida/aproximación hiperbólica, sobrevuelo — tests/test_aero_validacion_oficial_braeunig.py
  - AS-14b [A-01] PARCIAL: Garganta desde el caudal (Pt, Tt, At) y tobera adaptada a una altitud — tests/test_aero_validacion_oficial_braeunig.py
  - AS-15 [A-01] PARCIAL: Cámara de combustión — tests/test_aero_validacion_oficial_braeunig.py
  - AS-16b [A-01] PARCIAL: Ley de Saint-Robert r = a·Pc^n (canal cilíndrico, con Pc dada y acoplada grano-tobera) y densidad ideal de mezcla — tests/test_aero_validacion_oficial_braeunig.py
  - AS-23 [A-01] ORACULO: Diseño Molniya (a, e, ápsides desde T y perigeo) — tests de dominio; la fuente VT cap. 14 da e, i, T sin solución; ASU L13 (Tundra) tiene una errata no reproducible (e = 0.7459 frente a 0.9095)
  - AS-25 [A-01] ORACULO: Pérdidas de lanzamiento calculadas (giro gravitatorio) — tests de dominio
  - AS-25g [A-01] ORACULO: Guiado de tangente lineal y re-guiado (25b-25f) — tests de dominio
  - AS-27 [A-01] PUBLICADA: Cónica desde (r, v, ν) y χ — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-28 [A-01] PUBLICADA: Sombra con la línea de ápsides al Sol — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - TV-01 [A-02] PARCIAL: Posición aparente del Sol — Meeus 25.a por fuente secundaria; α xfail
  - TV-03 [A-02] ORACULO: Huella (subpunto) — tests de dominio
  - TV-04 [A-02] ORACULO: Ángulos de observación y ρ̇ (órbita general) — tests de dominio
  - TV-05 [A-02] ORACULO: Doppler (órbita general) — tests de dominio
  - TV-06 [A-02] ORACULO: Ventanas de visibilidad — tests de dominio
  - TV-11 [A-02] ORACULO: Sombra cónica — tests de dominio
  - TV-12 [A-02] PUBLICADA: Nutación IAU 1980 y oblicuidad — Meeus 22.a por fuente secundaria
  - TV-13 [A-02] ORACULO: Precesión IAU 1976 — tests de dominio
  - TV-14 [A-02] ORACULO: Refracción atmosférica — tests de dominio
  - TV-15 [A-02] ORACULO: Ventanas con J2 secular — tests de dominio
  - TV-17 [A-02] ORACULO: Ángulos aparentes (J2000 → fecha, GAST) — tests de dominio
  - TV-20 [A-02] ORACULO: Propagación numérica J2 y ventanas — tests de dominio
  - TV-21 [A-02] PUBLICADA: Lugar aparente de una estrella — Meeus por fuente secundaria
  - TV-22 [A-02] PARCIAL: Cobertura frente a ejemplo publicado — patente US 10,951,305
  - UP-11 [A-03] ORACULO: Envolvente S.580 — texto contrastado, sin caso numérico
  - UP-12 [A-03] ORACULO: P.2145: 8 meses sin caso en la hoja — comprobaciones internas
  - UP-13 [A-03] ORACULO: Diversidad de trayecto entre satélites no GSO — identidades
  - UP-14 [A-03] ORACULO: P.1511 ecs. (3)-(4) elipsoide ↔ geoide — ida y vuelta
  - UP-15 [A-03] ORACULO: Gases: ángulo negativo §2.2.2 y reciprocidad §2.2.3 — Snell, integral
  - UP-16 [A-03] ORACULO: Atmósferas estacionales P.835 — itur 0.4.0, float
  - UP-17 [A-03] ORACULO: Exceso de camino (ec. 23) — sin caso
  - UP-18 [A-03] ORACULO: Vapor método 2 (V medido) — sin caso propio
  - UP-19 [A-03] ORACULO: XPD escalado §4.3 — sin caso
  - UP-20 [A-03] ORACULO: XPD estadística conjunta §4.2 — NormalDist, Monte Carlo; sin caso oficial
  - UP-21 [A-03] ORACULO: Nwet desde t y H (P.453) — Buck 1981 e identidades; sin caso oficial
  - UP-23 [A-03] ORACULO: Lluvia §2.2.1.3.2 (ecs. 24-26) — identidades y límites
  - UP-24 [A-03] ORACULO: Diagrama de referencia S.465-6 (φ ≥ φmin, Notas 4-5) — tests/test_aero_antena_s465.py; sin caso oficial
  - UP-27 [A-03] ORACULO: Lóbulo principal (RR Ap. 8) — tests/test_aero_antena_ap8.py; fórmulas ITU APL APERR_001V01, sin caso oficial
  - UP-25 [A-03] PARCIAL: P.1511 §3 ángulos de visión — radio GSO adoptado tras ajustar
```

---

## Nota de estado posterior (2026-12-16)

Sin reescribir el veredicto histórico: la puerta se re-ejecutó el 2026-12-16 con `python tools/aero_cert_gate.py` (código de salida 1) y sigue en **NO CERTIFICADO**: 51 pendientes de 151 ítems (A-01 22, A-02 14, A-03 15), 87 OFICIAL y 13 NA. Por familia: A-01 65 OFICIAL / 10 PUBLICADA / 8 ORÁCULO / 4 PARCIAL / 0 HUECO / 10 NA; A-02 10 / 2 / 10 / 2 / 0 / 3; A-03 12 / 0 / 14 / 1 / 0 / 0. No hubo promociones. La revisión documental del 2026-12-16 solo sincronizó estado y trazabilidad; no cambió motor ni inventarios. Sin CI de GitHub (billing).
