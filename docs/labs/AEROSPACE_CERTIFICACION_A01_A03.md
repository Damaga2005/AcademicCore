# AerospaceLab — certificación de A-01, A-02 y A-03 (inventario canónico)

> **Estado 2026-12-08: NO CERTIFICADO.** La puerta `python tools/aero_cert_gate.py` sale con 1 mientras haya
> ítems que no sean OFICIAL o NA. El inventario está en `tools/aero_cert_inventario.py`. Solo cuenta como OFICIAL un
> examen, libro, clave de respuestas o norma con solución impresa, resuelto por el motor y coincidente.
> Lo publicado no oficial (Braeunig, apuntes web, fuentes secundarias) **no certifica**.
>
> Además de la puerta, certificar exige que pasen la suite local y la CI de GitHub. Esta última no se ha ejecutado.

## Salida actual de la puerta

```
familia    OFICIAL  PUBLICADA    ORACULO    PARCIAL      HUECO         NA
A-01            20         26          7          5          0         10
A-02             4          2         13          3          0          3
A-03            12          0         13          1          1          0

NO CERTIFICADO: 72 ítems pendientes
  - AM-04 [A-01] PUBLICADA: Cambio de plano simple — tests/test_aero_validacion_oficial_braeunig.py
  - AM-05 [A-01] PUBLICADA: Maniobra combinada (cosenos) — tests/test_aero_validacion_oficial_braeunig.py
  - AM-06 [A-01] PUBLICADA: Ángulo entre planos desde (i, Ω) — tests/test_aero_validacion_oficial_braeunig.py
  - AM-07 [A-01] PUBLICADA: Hohmann con cambio de plano combinado — tests/test_aero_validacion_oficial_braeunig.py
  - AM-08 [A-01] PUBLICADA: Un impulso tangente — tests/test_aero_validacion_oficial_braeunig.py
  - AM-09 [A-01] PARCIAL: Bielíptica — tests/test_aero_validacion_bieliptica_publicada.py
  - AM-10 [A-01] PUBLICADA: Exceso hiperbólico desde el apagado — tests/test_aero_validacion_oficial_braeunig.py
  - AM-12 [A-01] PUBLICADA: Empuje e impulso específico — tests/test_aero_validacion_oficial_braeunig.py
  - AM-13 [A-01] PUBLICADA: Ecuación del cohete — tests/test_aero_validacion_oficial_braeunig.py
  - AM-14 [A-01] PUBLICADA: Cohete por etapas (distintas) — tests/test_aero_validacion_oficial_braeunig.py
  - AM-16 [A-01] ORACULO: Reparto óptimo del cambio de plano — tests de dominio
  - AM-17 [A-01] ORACULO: Presupuesto de Δv de lanzamiento — tests de dominio
  - AS-01 [A-01] PUBLICADA: Elipse por ápsides, perigeo o (a, e) — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-02 [A-01] PUBLICADA: Órbita desde el apagado — tests/test_aero_validacion_oficial_braeunig.py
  - AS-03: OFICIAL sin fichero de validación existente (tests/test_aero_validacion_oficial_vt_sidereo.py (5 xfail por defectos de la fuente))
  - AS-04 [A-01] PUBLICADA: Orientación del lanzamiento (i, ω, Ω) — tests/test_aero_validacion_oficial_braeunig.py
  - AS-05 [A-01] PUBLICADA: Kepler en el tiempo (elipse) — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-06 [A-01] PUBLICADA: Estado en una anomalía — tests/test_aero_validacion_oficial_braeunig.py
  - AS-07 [A-01] PUBLICADA: Hipérbola desde (r, v, φ), tiempo hiperbólico — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-08 [A-01] PUBLICADA: Nodos de intersección — tests/test_aero_validacion_oficial_braeunig.py
  - AS-09 [A-01] PUBLICADA: Tasas J2 seculares y lunisolares — tests/test_aero_validacion_oficial_braeunig.py
  - AS-10 [A-01] PARCIAL: Arrastre por vuelta y vida — tests/test_aero_validacion_oficial_braeunig.py
  - AS-11 [A-01] PUBLICADA: Elementos desde (r, v) — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-12 [A-01] PUBLICADA: Lambert — tests/test_aero_validacion_oficial_braeunig.py
  - AS-13 [A-01] PUBLICADA: Salida/aproximación hiperbólica, sobrevuelo — tests/test_aero_validacion_oficial_braeunig.py
  - AS-14 [A-01] PARCIAL: Tobera — tests/test_aero_validacion_oficial_braeunig.py
  - AS-15 [A-01] PARCIAL: Cámara de combustión — tests/test_aero_validacion_oficial_braeunig.py
  - AS-16 [A-01] PARCIAL: Sólidos y densidad de mezcla — tests/test_aero_validacion_oficial_braeunig.py
  - AS-17 [A-01] ORACULO: Atmósfera 1976 hasta 86 km — tests de dominio
  - AS-18 [A-01] PUBLICADA: Barrowman — tests/test_aero_validacion_oficial_braeunig.py
  - AS-20 [A-01] PUBLICADA: Elementos → (r, v) — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-21 [A-01] PUBLICADA: Propagación de (r, v) — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-22 [A-01] ORACULO: Inclinación sol-síncrona — tests de dominio
  - AS-23 [A-01] ORACULO: Inclinación crítica y Molniya — tests de dominio
  - AS-25 [A-01] ORACULO: Pérdidas de lanzamiento calculadas (giro gravitatorio) — tests de dominio
  - AS-25g [A-01] ORACULO: Guiado de tangente lineal y re-guiado (25b-25f) — tests de dominio
  - AS-26 [A-01] PUBLICADA: Kepler hiperbólico en el tiempo — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-27 [A-01] PUBLICADA: Cónica desde (r, v, ν) y χ — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-28 [A-01] PUBLICADA: Sombra con la línea de ápsides al Sol — tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - TV-01 [A-02] PARCIAL: Posición aparente del Sol — Meeus 25.a por fuente secundaria; α xfail
  - TV-02 [A-02] ORACULO: Estación en el elipsoide e inversa — tests de dominio
  - TV-03 [A-02] ORACULO: Huella (subpunto) — tests de dominio
  - TV-04 [A-02] ORACULO: Ángulos de observación y ρ̇ (órbita general) — tests de dominio
  - TV-05 [A-02] ORACULO: Doppler (órbita general) — tests de dominio
  - TV-06 [A-02] ORACULO: Ventanas de visibilidad — tests de dominio
  - TV-07 [A-02] ORACULO: Cobertura — tests de dominio
  - TV-11 [A-02] ORACULO: Sombra cónica — tests de dominio
  - TV-12 [A-02] PUBLICADA: Nutación IAU 1980 y oblicuidad — Meeus 22.a por fuente secundaria
  - TV-13 [A-02] ORACULO: Precesión IAU 1976 — tests de dominio
  - TV-14 [A-02] ORACULO: Refracción atmosférica — tests de dominio
  - TV-15 [A-02] ORACULO: Ventanas con J2 secular — tests de dominio
  - TV-16 [A-02] ORACULO: Ángulos desde el sidéreo local — tests de dominio
  - TV-17 [A-02] ORACULO: Ángulos aparentes (J2000 → fecha, GAST) — tests de dominio
  - TV-19 [A-02] PARCIAL: Eclipse máximo con datos de enunciado — tests/test_aero_validacion_oficial_tudelft_examenes.py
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
  - UP-27 [A-03] HUECO: Lóbulo principal (RR Ap. 8) — no implementado
  - UP-25 [A-03] PARCIAL: P.1511 §3 ángulos de visión — radio GSO adoptado tras ajustar
```
