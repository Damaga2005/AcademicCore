# AerospaceLab — certificación de A-01, A-02 y A-03 (inventario canónico)

> **Estado 2026-12-08, actualizado 2026-12-10: NO CERTIFICADO.** La puerta `python tools/aero_cert_gate.py` sale con 1 mientras haya
> ítems que no sean OFICIAL o NA. El inventario está en `tools/aero_cert_inventario.py`. Solo cuenta como OFICIAL un
> examen, libro, clave de respuestas o norma con solución impresa, resuelto por el motor y coincidente.
> Lo publicado no oficial (Braeunig, apuntes web, fuentes secundarias) **no certifica**.
>
> Además de la puerta, certificar exige que pasen la suite local y la CI de GitHub. Esta última no se ha ejecutado.

> Resumen de estado, lo que falta y las limitaciones: `AEROSPACE_ESTADO_Y_LIMITACIONES.md`.

## Salida actual de la puerta

```
familia    OFICIAL  PUBLICADA    ORACULO    PARCIAL      HUECO         NA
A-01            65         10          8          4          0         10
A-02            10          2         10          2          0          3
A-03            12          0         14          1          0          0

NO CERTIFICADO: 51 ├¡tems pendientes
  - AT-10e [A-01] ORACULO: Transferencia tangente en el perihelio con elipse dada por a (llegada no tangente) ÔÇö tests de dominio (Simpson y vectores en float); sin caso oficial
  - AM-12b [A-01] PUBLICADA: Entradas directas empuje / impulso_especifico con ß╣ü, Ve, pe y Ae dados ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AM-16 [A-01] ORACULO: Reparto ├│ptimo del cambio de plano ÔÇö tests de dominio
  - AM-17 [A-01] ORACULO: Presupuesto de ╬öv de lanzamiento ÔÇö tests de dominio
  - AS-01b [A-01] PUBLICADA: Elipse desde (a, e) ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-33h [A-01] ORACULO: Paso por un radio dado en la hip├®rbola (desde a o VÔê×): ╬¢, H, M y tiempo dentro de r ÔÇö tests de dominio (Newton en float); el caso ASU L5 tiene una errata (f = 64.8┬░) y no coincide en tiempos
  - AS-04 [A-01] PUBLICADA: Orientaci├│n del lanzamiento (i, ¤ë, ╬®) ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-06 [A-01] PUBLICADA: Estado en una anomal├¡a ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-07 [A-01] PUBLICADA: Hip├®rbola desde (r, v, ¤å), tiempo hiperb├│lico ÔÇö tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-08 [A-01] PUBLICADA: Nodos de intersecci├│n ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-09 [A-01] PUBLICADA: Tasas J2 seculares y lunisolares ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-10 [A-01] PARCIAL: Arrastre por vuelta y vida desde el enunciado (atm├│sfera 1976 del motor y ├írea desde dimensiones; con la ¤ü/H de la tabla de Braeunig coincide, con US76-1976 difiere por modelo) ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-11c [A-01] ORACULO: Elementos desde (r, v), circular (u, l) ÔÇö tests de dominio
  - AS-13 [A-01] PUBLICADA: Salida/aproximaci├│n hiperb├│lica, sobrevuelo ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-14b [A-01] PARCIAL: Garganta desde el caudal (Pt, Tt, At) y tobera adaptada a una altitud ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-15 [A-01] PARCIAL: C├ímara de combusti├│n ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-16b [A-01] PARCIAL: Ley de Saint-Robert r = a┬ÀPc^n (canal cil├¡ndrico, con Pc dada y acoplada grano-tobera) y densidad ideal de mezcla ÔÇö tests/test_aero_validacion_oficial_braeunig.py
  - AS-23 [A-01] ORACULO: Dise├▒o Molniya (a, e, ├ípsides desde T y perigeo) ÔÇö tests de dominio; la fuente VT cap. 14 da e, i, T sin soluci├│n; ASU L13 (Tundra) tiene una errata no reproducible (e = 0.7459 frente a 0.9095)
  - AS-25 [A-01] ORACULO: P├®rdidas de lanzamiento calculadas (giro gravitatorio) ÔÇö tests de dominio
  - AS-25g [A-01] ORACULO: Guiado de tangente lineal y re-guiado (25b-25f) ÔÇö tests de dominio
  - AS-27 [A-01] PUBLICADA: C├│nica desde (r, v, ╬¢) y ¤ç ÔÇö tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - AS-28 [A-01] PUBLICADA: Sombra con la l├¡nea de ├ípsides al Sol ÔÇö tests/test_aero_validacion_publicada_orbital_mechanics_space.py
  - TV-01 [A-02] PARCIAL: Posici├│n aparente del Sol ÔÇö Meeus 25.a por fuente secundaria; ╬▒ xfail
  - TV-03 [A-02] ORACULO: Huella (subpunto) ÔÇö tests de dominio
  - TV-04 [A-02] ORACULO: ├üngulos de observaci├│n y ¤ü╠ç (├│rbita general) ÔÇö tests de dominio
  - TV-05 [A-02] ORACULO: Doppler (├│rbita general) ÔÇö tests de dominio
  - TV-06 [A-02] ORACULO: Ventanas de visibilidad ÔÇö tests de dominio
  - TV-11 [A-02] ORACULO: Sombra c├│nica ÔÇö tests de dominio
  - TV-12 [A-02] PUBLICADA: Nutaci├│n IAU 1980 y oblicuidad ÔÇö Meeus 22.a por fuente secundaria
  - TV-13 [A-02] ORACULO: Precesi├│n IAU 1976 ÔÇö tests de dominio
  - TV-14 [A-02] ORACULO: Refracci├│n atmosf├®rica ÔÇö tests de dominio
  - TV-15 [A-02] ORACULO: Ventanas con J2 secular ÔÇö tests de dominio
  - TV-17 [A-02] ORACULO: ├üngulos aparentes (J2000 ÔåÆ fecha, GAST) ÔÇö tests de dominio
  - TV-20 [A-02] ORACULO: Propagaci├│n num├®rica J2 y ventanas ÔÇö tests de dominio
  - TV-21 [A-02] PUBLICADA: Lugar aparente de una estrella ÔÇö Meeus por fuente secundaria
  - TV-22 [A-02] PARCIAL: Cobertura frente a ejemplo publicado ÔÇö patente US 10,951,305
  - UP-11 [A-03] ORACULO: Envolvente S.580 ÔÇö texto contrastado, sin caso num├®rico
  - UP-12 [A-03] ORACULO: P.2145: 8 meses sin caso en la hoja ÔÇö comprobaciones internas
  - UP-13 [A-03] ORACULO: Diversidad de trayecto entre sat├®lites no GSO ÔÇö identidades
  - UP-14 [A-03] ORACULO: P.1511 ecs. (3)-(4) elipsoide Ôåö geoide ÔÇö ida y vuelta
  - UP-15 [A-03] ORACULO: Gases: ├íngulo negativo ┬º2.2.2 y reciprocidad ┬º2.2.3 ÔÇö Snell, integral
  - UP-16 [A-03] ORACULO: Atm├│sferas estacionales P.835 ÔÇö itur 0.4.0, float
  - UP-17 [A-03] ORACULO: Exceso de camino (ec. 23) ÔÇö sin caso
  - UP-18 [A-03] ORACULO: Vapor m├®todo 2 (V medido) ÔÇö sin caso propio
  - UP-19 [A-03] ORACULO: XPD escalado ┬º4.3 ÔÇö sin caso
  - UP-20 [A-03] ORACULO: XPD estad├¡stica conjunta ┬º4.2 ÔÇö NormalDist, Monte Carlo; sin caso oficial
  - UP-21 [A-03] ORACULO: Nwet desde t y H (P.453) ÔÇö Buck 1981 e identidades; sin caso oficial
  - UP-23 [A-03] ORACULO: Lluvia ┬º2.2.1.3.2 (ecs. 24-26) ÔÇö identidades y l├¡mites
  - UP-24 [A-03] ORACULO: Diagrama de referencia S.465-6 (¤å ÔëÑ ¤åmin, Notas 4-5) ÔÇö tests/test_aero_antena_s465.py; sin caso oficial
  - UP-27 [A-03] ORACULO: L├│bulo principal (RR Ap. 8) ÔÇö tests/test_aero_antena_ap8.py; f├│rmulas ITU APL APERR_001V01, sin caso oficial
  - UP-25 [A-03] PARCIAL: P.1511 ┬º3 ├íngulos de visi├│n ÔÇö radio GSO adoptado tras ajustar
```
