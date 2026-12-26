# Laboratorio Aeroespacial y de Telecomunicación Espacial — Especificación de diseño

> **En la app nueva (QML, rama `ui/qml-base`, 2026-12-26), punto UI-13:** órbitas, maniobras, cobertura y balance de enlace. Lo que hace cada una y sus límites, en [`PENDIENTES_MOTOR_REDISENO_UI.md`](../roadmap/PENDIENTES_MOTOR_REDISENO_UI.md); lo hecho, a medias y pendiente, en [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md), § 5. Que haya pantalla no certifica nada de este laboratorio.

Documento de **especificación**: no describe código escrito, describe lo que se va a construir y en qué orden. Se redacta **solo con lectura** del repositorio `C:\Users\dmart\Documents\AcademicCore`, de `guias_upc\` y de los documentos hermanos de `C:\Users\dmart\Downloads\labs\`. No se ha tocado el repositorio, ni OneDrive, ni `guias_upc\`.

Fecha de la inspección de código y guías de origen: **2026-10-01** (histórica; no equivale a verificación del estado actual). Esta ficha sigue siendo una **especificación de diseño**, no una certificación global de AerospaceLab. Cualquier módulo o demostración aeroespacial individual que exista debe documentarse y validarse por separado, sin inferir de ello que todo el laboratorio está implementado. Revisión documental: 2026-10-18 (histórica). Sincronización de estado: 2026-12-16 (solo documentación; sin cambios de motor).

## Estado actual — página única consolidada (2026-12-11, capa 71)

> Una sola tabla para saber qué está implementado, qué está parcial y qué quedó fuera sin fuente, sin abrir el código. Fuente de cada fila: `AEROSPACE_SPEC_RECONCILIACION.md` (si esta página discrepara de ella, manda la reconciliación). Ojo con los dos ejes: este estado es el del requisito del *spec maestro* (¿existe el motor y con qué límites?); la certificación por ítem (OFICIAL/PUBLICADA/ORÁCULO/PARCIAL/HUECO/NA) vive en los inventarios y sigue en **NO CERTIFICADO (A-04…A-07: 14/64; A-01…A-03: 51/151)**. «IMPLEMENTADO (básico)» = motor integrado con los límites escritos en su fila; «ORÁCULO» = validado con un oráculo independiente, sin caso oficial.
> Oleadas: 0 cerrada; 1–3 integradas; 4 parcial (optimizadores sí; halo L1 con ORÁCULO desde las capas 266–276, abajo; la mención «halo retirado» era anterior); 5 parcial (`AE-SIM-001` pasó a IMPLEMENTADO (básico) en la capa 282); 6 parcial (sin datos experimentales reales, abajo).
>
> **Nota 2026-12-16 (sincronización documental; sin cambios de motor):** estado vigente contrastado con `AEROSPACE_SPEC_RECONCILIACION.md` y las puertas: **NO CERTIFICADO** en ambas (A-01…A-03: 51 pendientes de 151, 87 OFICIAL; A-04…A-07: 14 de 64, 44 OFICIAL). La matriz sigue en 35 requisitos (26 básico, 5 implementado, 3 oráculo, 1 parcial). Sin CI remota (billing). Esta nota no certifica nada.

**Requisitos del spec maestro (35): Implementado y cubierto: 31; Implementado y cubierto (oráculo, sin caso oficial): 3; Parcial con hueco concreto: 1.** Detalle y evidencia completos por fila en la reconciliación.

| Requisito AE | Grupo | Estado literal | Evidencia / hueco concreto |
|---|---|---|---|
| AE-SYS-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `src/academic_core/domain/circuits/orbital/system_model.py` (`MissionModel` versionado, capa 41) y `mission.py`; el Workbench de UI es AE-UI-001 |
| AE-SYS-002 | Implementado y cubierto | IMPLEMENTADO | `docs/labs/AEROSPACE_SPEC_MATRIX.json` generada por `tools/aero_spec_matrix.py` desde este anexo, con test de reproducibilidad en `tests/test_aero_system_model.py` (capa 41) |
| AE-SYS-003 | Implementado y cubierto | IMPLEMENTADO (básico) | `mission_rollup` en `system_model.py` (masa/potencia/datos/térmico/Δv integrados y margen de enlace como dato; capa 41); presupuestos finos integrados (capa 85); flota multi-misión y adaptador de actitud (capas 283/286) |
| AE-SYS-004 | Implementado y cubierto | IMPLEMENTADO (básico) | `ProvenanceEntry` en `system_model.py` y registro SHA256 de artefactos en `docs/labs/AEROSPACE_SPEC_MATRIX.json` (capa 41); registro unificado de procedencia (capa 86); las fuentes externas (GATE 2026 x4, MIT props, ETSI TR 102 376-1, TU Delft AE1102 x3) no se archivan en el repo: quedan como hash + tamaño + URL en validación (PDF retirados el 2026-12-21) |
| AE-ORB-001 | Implementado y cubierto | IMPLEMENTADO | `earth_attitude` (IAU 1980), `calendar_dates`, astrometría A-02; IAU 2000A/2006 ausentes (sin coeficientes en el entorno) |
| AE-ORB-002 | Implementado y cubierto (oráculo, sin caso oficial) | IMPLEMENTADO (ORACULO) | Pila de fuerzas + RK4 general y SGP4 completo validados contra referencia y optimizador bielíptico `bielliptic_optimize_apogee` (capa 61) y porkchop lambertiano `lambert_porkchop_search` (capa 62) (fu… |
| AE-ORB-003 | Implementado y cubierto (oráculo, sin caso oficial) | IMPLEMENTADO (ORACULO) | `cr3bp_collinear_points`/`cr3bp_propagate` (capa 39) con invariante de Jacobi |
| AE-ORB-004 | Implementado y cubierto (oráculo, sin caso oficial) | IMPLEMENTADO (ORACULO) | EKF secuencial escalar de rangos (capa 40) + OD batch por rangos/multimedida (capas 2–3); filtro secuencial multimedida: no |
| AE-ORB-005 | Implementado y cubierto | IMPLEMENTADO (básico) | Pc 2D + encuentro con STM (capa 2); `collision_avoidance_maneuver` desplazamiento B-plane + Δv norma mínima con verificación no lineal (capa 59) |
| AE-LCH-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Etapas Tsiolkovsky secuenciales (`rocket.py`); eventos staging/guiado (capa 78) integrados en enunciados (capa 282) |
| AE-LCH-002 | Implementado y cubierto | IMPLEMENTADO (básico) | Pérdidas gravitatorias y ascenso vertical (`problems.ascent`/`ascenso_giro_gravitatorio`)Max-Q/Mach/cargas con atmósfera exponencial como datos `launch_ascent_maxq` (capa 60); dispersión Monte Carlo (capa 74); atmósfera US76 y perfil de viento tabular (capas 283/286) |
| AE-PRO-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Equilibrio con coeficientes NASA-7 como dato, toberas, inyectores y etapas (capas 1–42); biblioteca NASA-7 embebida GRI-Mech (capa 283); AS-14b/AS-15 funcionales, certificación pendiente de par oficial |
| AE-PRO-002 | Implementado y cubierto | IMPLEMENTADO (básico) | Edelbaum + espiral RK4 tangencial (capa 2); optimización de estrategia (capa 77); ToF por candidato, cota y Δv corregido de quemado finito (capas 284/286) |
| AE-GNC-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Dinámica de cuerpo rígido con momentos principales y cinemática de cuaternión en `src/academic_core/domain/circuits/orbital/` (módulos por tema; `spacecraft_systems.py` como fachada) (float; Decimal capa 90/91/92) + sizing de rueda (capa 3) |
| AE-GNC-002 | Implementado y cubierto | IMPLEMENTADO (básico) | `attitude_closed_loop_simulation`: PD con par/momento de rueda saturados y gyro con sesgo/ruido (capa 42) y MEKF de actitud+sesgo `attitude_ekf_closed_loop_simulation` (capa 43) |
| AE-STR-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `fem_beam_modal_frequencies` (modos propios FEM de viga, capa 42; <0,03 % vs analítico en tests), pandeo FEM por autovalores (capa 26) y cargas FEM |
| AE-STR-002 | Implementado y cubierto | IMPLEMENTADO (básico) | Uniones (capas 12/15/18/23/36), materiales con procedencia (capa 93) y biblioteca MIT embebida de 28 materiales (capas 284/285) y bisagra de despliegue con latch `hinge_deployment_simulation` (capa 42) |
| AE-EPS-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Perfil de SOC por órbita `eps_orbit_power_profile` (capa 42) sobre el dimensionado de panel/batería (capa 3); red de distribución `eps_distribution_network` con arnés I²R (capa 45) |
| AE-THM-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Red térmica nodal transitoria/estacionaria `thermal_node_network_*` (capa 42) + FEM 1D y placa 2D Q4 (capa 84) y transitorio+BC conv/rad+laterales (capas 88/89/106/107/108/109) y coeficientes tabulares con extrapolación (capas 284/285) |
| AE-ENV-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `radiation_dose_gy` desde espectro y factores dados + `solar_wind_pressure_pa` (capa 42) e interfaz `trapped_dose_from_spectrum_table` para tablas AP8/AE8 suministradas (capa 48; coeficientes AP8/AE8 embebidos con procedencia radbelt BSD-3 (capa 263); antes externos… |
| AE-TEL-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `forward_budget` + ACM + FSOC; cadena fuente→red y cadena regenerativa end-to-end `regenerative_transponder_budget` con ACM en ambos enlaces y cuello declarado (capa 57) |
| AE-TEL-002 | Implementado y cubierto | IMPLEMENTADO | Antenas (ganancia/patrones S.465 del inventario), TWTA Saleh con memoria, ruido Friis en cascada |
| AE-TEL-003 | Implementado y cubierto | IMPLEMENTADO (básico) | ACM DVB-S2X con tabla ETSI TR 102 376-2 embebida (capa 3); perfil versionado `acm_select_with_profile` con histéresis/margen (capa 58); DVB-S2 añadido como perfil (capa 285); resto (RCS2/CCSDS): no |
| AE-TEL-004 | Parcial con hueco concreto | PARCIAL | C/I agregado (capa 79) + lluvia UIT (ORACULO); oficial compuesto: no |
| AE-OPT-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Presupuesto FSOC (capa 3); `optical_pat_budget` pérdida + adquisición por barrido (capa 58); lazo fino RSS (capa 75) y dinámica temporal (capa 95); fading modelado (capa 96); contrastado con campaña de campo MDPI 2026 (capas 285/286) |
| AE-GNSS-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Solver de pseudodistancias y DOP (satcom); `gnss_ins_fusion` Kalman 1D [pos,vel,sesgo] vs INS-only (capa 58); INS 3D traslacional (capa 76); strapdown (capa 102); fusión EKF (capa 103); actitud+observabilidad EKF (capas 104/105) y rango formal (capa 285) |
| AE-NET-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `dtn_route_bundles` store-and-forward con TTL y serialización por contacto (capa 57) y `dtn_route_bundles_prioritized` con prioridad estática offline (desempate por plazo, capa 73); QoS dinámico preemptivo (capa 97); garantía GPS (capa 98); simultánea: factibilidad verificable por ventana (capa 286) |
| AE-GND-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Visibilidad/huella/contactos geométricos (`ground.py`); greedy (capa 57) y óptimo ≤8 (capa 82) y B&B deadlines ≤1240 (capa 258) |
| AE-OPS-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `mission_operations_simulation` timeline con telemetría, telecomandos, fallos inyectados y safe-mode (capa 63, básico) |
| AE-REL-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `mission_reliability` serie/paralelo y árbol de fallos con cortes mínimos y probabilidad exacta (capa 42) y FMEA tabular RPN `fmea_table` (capa 45) |
| AE-SIM-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Acoplamientos puntuales (quemado acoplado, OD batch) y simulación de operaciones integrada con telemetría/fallos (capas 57–63); Monte Carlo de misión sobre la ops-sim y expediente replayable con digest (capa 64); co-simulación general (capa 80); presets ops/EPS/térmica (capa 257) y ops+actitud+enlace (capa 282) |
| AE-SIM-002 | Implementado y cubierto | IMPLEMENTADO | Monte Carlo orbital determinista (capa 39) + replay de trazas E0 existente |
| AE-VV-001 | Implementado y cubierto | IMPLEMENTADO | Puertas A-01…A-07 (NO CERTIFICADO: 14+51) + reclasificación formal de pendientes en `docs/labs/AEROSPACE_PENDIENTES_RECLASIFICACION.md` (capa 43); benchmark de fidelidad Kepler vs RK4-fuerzas con orác… |
| AE-UI-001 | Implementado y cubierto | IMPLEMENTADO (básico) | Panel por familias (capas 30–38) + pestaña «Misión y sistemas» con Workbench inicial operable (capa 42) e historial persistente JSONL (capa 43) + globo wireframe ortográfico giratorio interactivo con arrastre y trayectoria del resultado (capa 48) con huella de cobertura y terminador solar (capa 49) con sombreado día/noche por muestreo y flecha solar (capa 52); cobertura sobre la trayectoria y GS con LOS y ventanas de visibilidad (capas 81/94); texturas/3D completo en web verificado por píxeles (capa 281) (sombra+resumen+plano/subsolar+intervalos capas 100/101/110/111/114/117/118/119/120/121/122/123/124/125/126/127/129/131/132/133/135/137/139/141/143/145/147/149/151/153/155/157/159/161/163/165/167/169/171/173/175/177/179/181/183/185/187/189/191/193/195/197/199/201/203/205/207/209/211/213/215/217/219/221/225/227/228/230/231/232/233/234/235/237/238/239/241/243/247/249/251/253/255/256/257/259/261/262/263/264/265/266/270/276/277/278/279/281/282/245/115) |
| AE-REP-001 | Implementado y cubierto | IMPLEMENTADO (básico) | `mission_report_markdown`/`mission_report_from_budgets` en `system_model.py` (informe completo con anexos (capa 87), capa 42) + docs con SHA256 de la capa 41; telemetría ops-sim en el informe (capa 286) |

### Qué falta para que un «básico» sea completo/profesional (capa 72)

«Básico» no es un sello que se quite documentando: significa *motor integrado con el alcance declarado en su fila*. Cada fila de abajo nombra el hueco concreto que separa ese básico de completo, tal como está escrito en `AEROSPACE_SPEC_RECONCILIACION.md` (cláusulas «…: no» o alcance acotado de la evidencia); donde la fila no nombra hueco, se dice así y el salto pendiente es de evidencia, no de función.

| Requisito (básico) | Falta para completo/profesional | Base en la reconciliación |
|---|---|---|
| AE-SYS-001 | Workbench de UI completo e integrado (AE-UI-001: IMPLEMENTADO (básico) desde la capa 281) | «el Workbench de UI es AE-UI-001» |
| AE-SYS-003 | Flota multi-misión cableada en el Workbench (`mission_fleet_ui` desde dicts, capa 286) y adaptador de actitud (283) | filas AE-SYS-003 (capas 85/283/286) |
| AE-SYS-004 | Las fuentes externas (GATE 2026 x4, MIT props, ETSI TR 102 376-1, TU Delft AE1102 x3) no se archivan en el repo: quedan como hash + tamaño + URL en validación (PDF retirados el 2026-12-21) | filas AE-SYS-004 (capas 86/283/286) |
| AE-ORB-005 | Sin hueco «: no» nombrado; alcance actual: desplazamiento B-plane de un encuentro, Δv de norma mínima con verificación no lineal | fila AE-ORB-005 (capa 59) |
| AE-LCH-002 | Atmósfera US76 embebida como opción en Max-Q/MC (capa 283) y viento/guiado básico en AE-LCH-001; perfil de viento tabular por altitud implementado (capa 286) | filas AE-LCH-001/AE-LCH-002 (capas 74/283/286) |
| AE-PRO-001 | Biblioteca NASA-7 embebida de especies núcleo (GRI-Mech 3.0, capa 283) y cámara adiabática desde enunciado; AS-14b/AS-15 funcionales, certificación pendiente de par oficial | filas AE-PRO-001 (capa 283) |
| AE-PRO-002 | ToF por candidato con selección por cota y pérdidas de quemado finito informadas con empuje (modelo sinc declarado, capa 284); quemado finito integrado vía Δv corregido (capa 286); queda propagación con empuje continuo salvo Edelbaum | filas AE-PRO-002 (capas 77/284/286) |
| AE-GNC-001 | Caso oficial ADCS (hoy PD+MEKF Decimal verificados contra la vía float, capa 92); ronda 40 sin fuente oficial accesible | filas AE-GNC-001 (capas 92/284) |
| AE-GNC-002 | Sin hueco «: no» nombrado (PD saturado + MEKF con sesgo/ruido ya están); salto pendiente: evidencia oficial | fila AE-GNC-002 |
| AE-STR-001 | Sin hueco «: no» nombrado; alcance FEM de viga (modos propios, pandeo por autovalores, cargas) | fila AE-STR-001 |
| AE-STR-002 | Biblioteca MIT 3.11 completa filtrada (28 materiales consistentes, capa 285) con PDF archivado; sin propiedades fuera de ambiente en la fuente | filas AE-STR-002 (capas 93/284/285) |
| AE-EPS-001 | Sin hueco «: no» nombrado; perfil SOC por órbita + red de distribución con arnés I²R según fila | fila AE-EPS-001 |
| AE-THM-001 | Coeficientes tabulares con extrapolación clamp/linear/error a elegir (capa 285); dependencia funcional ya general vía tablas | filas AE-THM-001 (capas 109/284/285) |
| AE-ENV-001 | Coeficientes AP8/AE8 embebidos con procedencia (radbelt BSD-3, capa 263; nodo exacto verificado); queda la validación formal como física oficial | filas AE-ENV-001 (capas 48/263) |
| AE-TEL-001 | Sin hueco funcional «: no» nombrado (incluye cadena regenerativa E2E); falta evidencia oficial E2E (EN-05 sigue pendiente) | fila AE-TEL-001 |
| AE-TEL-003 | DVB-S2 (TR 102 376-1) incorporado como perfil ACM con tabla propia (capa 285); otros estándares sin tabla numérica oficial extraíble (DVB-RCS2/CCSDS, capa 286) | filas AE-TEL-003 (capas 3/285/286) |
| AE-OPT-001 | Fading contrastado en régimen con campaña de campo MDPI 2026 (capa 285); ancla baja punto a punto en la misma campaña (sigmaR2=0,015 vs SI mín 0,02, capa 286); queda ajuste en régimen fuerte | filas AE-OPT-001 (capas 96/285/286) |
| AE-GNSS-001 | Rango formal de observabilidad con núcleo explícito sin excitación (capa 285); `observable` solo con rango pleno | filas AE-GNSS-001 (capas 105/285) |
| AE-NET-001 | Factibilidad de garantía simultánea verificable por ventana (capa 286); si Σg>capacidad ninguna disciplina puede garantizar todo (déficit cuantificado) | filas AE-NET-001 (capas 98/286) |
| AE-GND-001 | Óptimo exacto para >1240 tareas (hoy B&B ≤1240 con memoización y presupuesto de nodos, capa 258) | «óptimo acotado: ≤1240» |
| AE-OPS-001 | Sin hueco «: no» nombrado; AE-SIM-001 ya es IMPLEMENTADO (básico) desde la capa 282 | filas AE-OPS-001/AE-SIM-001 |
| AE-REL-001 | Sin hueco «: no» nombrado; alcance: serie/paralelo, árbol de fallos con cortes mínimos y FMEA tabular RPN | fila AE-REL-001 |
| AE-REP-001 | Informe alimentado con la telemetría de la ops-sim del motor (capa 286); datos reales de vuelo: no (externos, no inventados) | filas AE-REP-001 (capas 87/286) |

Requisitos transversales para hablar de «completo/profesional» en cualquier fila: **(1) evidencia oficial** — un caso de regla 11 por ítem (los 65 pendientes siguen sin par enunciado+clave de alcance exacto; ORÁCULO no es oficial); **(2) precisión** — camino `Decimal` donde hoy hay float declarado (ESTADO §5, «Precisión»); **(3) datos con procedencia embebida** — tablas, coeficientes y mapas versionados en el repo en vez de datos del llamante o caché local (mapas UIT, ESTADO §5); **(4) verificación continua** — CI verde (hoy los jobs no arrancan por billing de la cuenta; la verificación es local dirigida). Ningún básico cambia de estado por esta página: cambia cerrando su hueco, con tests, y regenerando reconciliación y matriz.
### Excluido o sin fuente (no «implementado»: falta la pieza o la fuente, y se dice cuál)

| Pieza | Situación | Qué falta exactamente |
|---|---|---|
| Halo CR3BP en L1 (Oleada 4) | Implementado (ORÁCULO) | Resuelto por continuación con Az fija (capa 266, residuos ~1e-11) + guesses lineal (268), pitchfork (270) y Richardson biomodo contrastado contra la continuación (276, rondas 32-37) |
| Coeficientes AP8/AE8 (AE-ENV-001) | Embebidos con procedencia (capa 263) | Tablas oficiales AP8/AE8 (NASA GSFC/ModelWeb NSSDC PT-11B vía radbelt BSD-3-Clause) en orbital/data/aep8/ con TRARA1/TRARA2 transliterados; nodo exacto 10^(5907/1024) verificado |
| Datos experimentales/observacionales reales (Oleada 6) | Sin fuente incorporada | La calibración de la capa 67 es sintética (crimen inverso parcial declarado); falta un conjunto de datos de vuelo/observación real con el que comparar |
| PH-15 (certificación A-06) | Excluido motivado | Único HUECO del inventario A-04…A-07: conjunto exclusivamente de preguntas NPTEL, sin par oficial (ver `AEROSPACE_PENDIENTES_RECLASIFICACION.md`) |
| Pares oficiales para los 65 pendientes de certificación | Sin fuente de alcance exacto | Ningún par enunciado+clave oficial cubre hoy un pendiente entero (36 SIN_CASO_OFICIAL, 13 solo PUBLICADA, 9 alcance parcial, 4 errata/modelo, 2 datos ausentes, 1 excluido); siguiente fuente fechada: GATE 2027 (feb-2027) o una aportada |
| Workbench 3D con texturas (AE-UI-001) | Implementado (básico) (ya en la tabla superior) | Globo 2D y esfera 3D Qt texturizada + visor WebGL (`globe3d_demo.html`) verificado por píxeles en Chromium (capa 281); render Qt offscreen sin verificar por píxeles (declarado) |

Para el detalle por capa (qué se construyó, con qué oráculo o caso y qué límites quedaron), ver §10 de `AEROSPACE_ESTADO_Y_LIMITACIONES.md` y el CHANGELOG; para los ítems de certificación uno a uno, los inventarios enlazados desde `AEROSPACE_CERTIFICACION_A01_A03.md` y `_A04_A07.md`.
> **Actualización documental 2026-12-11 — sincronización con el estado capa 69 (PR #95).** Este fichero sigue siendo la especificación de diseño; el estado vigente ya no se lee de los bloques de diciembre siguientes sino de `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 y de `AEROSPACE_SPEC_RECONCILIACION.md`. Resumen verificado en la capa 69: Oleada 0 cerrada (matriz `AEROSPACE_SPEC_MATRIX.json`: 35 requisitos — IMPLEMENTADO (básico) 23, IMPLEMENTADO 5, ORÁCULO 3, PARCIAL 4); Oleadas 1–2 integradas en la UI por familias; Oleada 3 integrada; Oleada 4 parcial (halo CR3BP retirado: bifurcación planar localizada en Ax≈0,0133 pero el tiro cae a la rama trivial, ronda 30 de BÚSQUEDA); Oleada 5 parcial (AE-SIM-001 PARCIAL: falta co-simulación general con solvers sectoriales externos); Oleada 6 parcial (fidelidad, sensibilidad Monte Carlo, calibración balística sintética, benchmarks de rendimiento y comparación SGP4-vs-numérico construidos; datos experimentales reales, pendientes). Puertas: **NO CERTIFICADO** en ambas (A-01…A-03: 51 pendientes de 151; A-04…A-07: 14 de 64), sin promociones en las rondas 17–30; la CI de GitHub no arranca jobs por billing de la cuenta. La capa 70 (esta sincronización) no cambia motor, inventarios ni conteos.
>> **Actualización 2026-12-06 — primer corte de motor: «AE transfers».** Transferencia de Hohmann
> alrededor de un cuerpo, Hohmann interplanetaria con cónicas acopladas, periodo sinódico, épocas de salida
> y llegada, misión de ida y vuelta y asistencia gravitatoria, en `domain/circuits/orbital/`
> (`statement.py`, `transfers.py`, `interplanetary.py`, `problems.py`). Matriz:
> [`AEROSPACE_AE_TRANSFERS_MATRIX.md`](AEROSPACE_AE_TRANSFERS_MATRIX.md). Primera validación oficial
> del laboratorio (regla 11), con TU Delft OCW AE2104: **60 de 60 apartados en alcance coinciden**, 12 no
> soportados (no numéricos), 8 cifras parciales (4 coinciden y 4 discrepan como `xfail` estricto) y
> 2 ejemplos excluidos ([`AEROSPACE_VALIDACION_OFICIAL.md`](AEROSPACE_VALIDACION_OFICIAL.md)). Cierra L3
> **solo en parte** (falta la bielíptica, el cambio de plano y el Δv combinado); L1, L2 y L4–L30 siguen
> abiertas. Sin traza E0, interfaz ni ejercicios para este contenido. Probado en local; **la CI de GitHub
> no se ha ejecutado**. No es una fase cerrada.
>
> **Actualización 2026-12-06 — segundo corte: «AE maniobras».** Cambio de plano, maniobra combinada,
> ángulo entre planos, Hohmann con cambio de plano, un impulso tangente, bielíptica, escape, esfera de
> influencia y propulsión de primer orden (empuje, Isp, Tsiolkovsky, cohete por etapas), en
> `orbital/maneuvers.py` y `orbital/rocket.py`. Matriz: [`AEROSPACE_AE_MANIOBRAS_MATRIX.md`](AEROSPACE_AE_MANIOBRAS_MATRIX.md).
> Validado con los problemas resueltos publicados de Braeunig: **44 de 50 cifras en alcance coinciden** y
> 6 discrepan como `xfail` estricto, diagnosticadas como redondeos de la fuente; 32 problemas no
> soportados ([`AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`](AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md)).
> L3 queda cubierta en su enumeración, aunque la bielíptica no tiene caso publicado. L10 queda en parte:
> falta el balance de lanzamiento con pérdidas. Sin traza E0, interfaz ni ejercicios. **CI de GitHub no
> ejecutada.**
>
> **Actualización 2026-12-06 — tercer corte: «huecos» (estado orbital, Lambert, propulsión, E0, UI,
> ejercicios).** Matriz nueva:
> [`AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md`](AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md);
> la de maniobras se actualiza. Motor: `orbital/orbit_state.py` (elipses por ápsides, perigeo o elementos;
> órbita desde el apagado; fecha juliana y GMST; orientación i, ω, Ω del lanzamiento; Kepler en el tiempo;
> estado en una anomalía; hipérbola y tiempo hiperbólico; nodos de intersección; tasas J2 y lunisolares;
> arrastre por vuelta), `orbital/lambert.py` (elementos desde (r, v), Lambert por iteración en p, salida
> hiperbólica, aproximación con distancia de paso, sobrevuelo plano) y, en `orbital/rocket.py`, tobera
> isentrópica, cámara, combustión de sólido, densidad de mezcla, atmósfera estándar 1976 (0–86 km) y
> Barrowman. Maniobras nuevas: impulso tangente hacia dentro, reparto óptimo del cambio de plano y
> presupuesto de lanzamiento. Traza E0 (`domain/execution/maneuvers.py`, 14 tipos), sección
> «Transferencia» en `OrbitPanel` y 9 ejercicios originales (`application/aero_exercises.py`).
> **Braeunig: los 189 apartados con cifra impresa están ya en el test**: 150 coinciden, 22 discrepan
> (`xfail` estricto, redondeos encadenados de la fuente salvo 4.12-Ω y 4.16-ΩSun, de modelo), 17 parciales
> que no cuentan (15 coinciden, 2 discrepan), 0 no soportados
> ([`AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`](AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md)). Bielíptica:
> ejemplo publicado de Wikipedia (no oficial, μ no impreso): 15/15 cifras, **parcial**. Lagunas: L3
> cubierta; L1 en parte (ν(t) y |r|, |v|, φ en una anomalía; no el vector (r, v) en el tiempo); L2 en parte
> (estado → elementos; no elementos → estado); L4 en parte (J2, lunisolares y arrastre con ρ y H dados; no
> diseño sol-síncrono ni Molniya); L10 en parte (pérdidas como datos); L12 en parte (hipérbolas en
> `orbit_state`, no en `ClassicalElements`); L28 en parte (las transferencias van por entradas de enunciado,
> la órbita circular sigue en la UI); L30 en parte (banco en un servicio, no en Knowledge ni en
> `ExerciseService`). Defectos del motor hallados y corregidos con regresión: R* de la atmósfera 1976,
> estado circular en el apagado y Lambert en el plano de referencia. **CI de GitHub no ejecutada; suite
> completa no ejecutada.**
>
> **Actualización 2026-12-07 — cuarto corte: «lo no demostrado».** elementos → vector de estado (`state_vector.py`, con casos circular y ecuatorial) y propagación de (r, v) con variables universales; inclinación sol-síncrona, inclinación crítica y diseño Molniya (`orbit_design.py`); pérdidas de gravedad y arrastre **calculadas** por un giro gravitatorio 2D con la atmósfera 1976 (`ascent.py`, modelo sin rotación ni guiado); E0 de esos cinco motores; vista gráfica `TransferView`; los ejercicios se exponen como `AcademicApp.aero_exercises` y emiten evidencia F9 para la maestría. Evidencia: RK4 (casos fijos y 25 órbitas aleatorias), ida y vuelta con `elements_from_state`, scipy DOP853 con una atmósfera reescrita, fórmulas float; mutación 21/22 (el no detectado era equivalente y se eliminó). **Ninguno de los motores nuevos tiene caso oficial con solución impresa (regla 11)**: no se encontró fuente accesible con el enunciado completo (Vallado ej. 2-6 sin datos de entrada confirmados; bielíptica de spacerl.com caída). Diagnósticos de Braeunig: 9 demostrados (redondeos de la fuente), 5.5, 4.12, 4.27, 5.3, 5.4, 5.7 y 5.8 sin demostrar. Mutante del GMST: equivalente en la práctica. Lagunas: L1 y L2 cubiertas (sin caso oficial); L4 en parte (sin densidad > 86 km); L10 en parte (pérdidas calculadas en un modelo plano de una etapa); L30 en parte (sin pantalla ni banco persistente). Tests relacionados: `993 passed, 3 skipped, 28 xfailed` (24 ficheros aero, F16, satcom, arquitectura, producto, UX, E0 y E01–E04, docs contra motor y `ci_r_sin_referencias`; código de salida 0). **CI de GitHub no ejecutada; suite completa no ejecutada.**
>
> **Actualización 2026-12-07 — séptimo corte: «lo que queda».** Motor nuevo `orbital/astrometry.py` (`ae-astrometry/1`): nutación IAU 1980 de 63 términos, oblicuidad media IAU 1976, precesión rigurosa IAU 1976 y refracción (Bennett, Sæmundsson, factor P/T). Entradas `nutacion`, `precesion`, `refraccion` y tipos E0 `nutation`, `precession`, `refraction` (28 tipos). **Caso publicado**: Meeus 22.a por fuente secundaria (`nutate.pro`, IDL Astronomy Library): Δψ y Δε coinciden. Precesión y refracción sin caso oficial (oráculos: p_A de Lieske y la refracción media clásica). Ascenso `ae-ascent/3` con densidad de `us76_upper` entre 86 y 1000 km; migración del banco renombrada a 036; formulario «Ejercicio propio» en la interfaz. Además:
- ángulos aparentes en `look_angles` y ventanas (precesión, nutación, GAST, refracción);
- J2 secular con semieje medio (posición a < 25 km del J2 numérico en 1 día);
- guiado de tangente lineal y guiado con objetivo de órbita por disparo;
- vista de la huella;
- caso de curso VT AOE 4134 de ángulos de observación (coincide).

Matriz: TV-12–TV-18 en [`AEROSPACE_AE_TIERRA_VISIBILIDAD_MATRIX.md`](AEROSPACE_AE_TIERRA_VISIBILIDAD_MATRIX.md); AS-25b/c en la de estado.

Batería amplia (23 ficheros): `829 passed, 1 skipped, 33 xfailed`. Suite completa y CI de GitHub: no ejecutadas.
>
> **Actualización 2026-12-07 — quinto corte: «tierra–satélite» y ascenso completo.** Motor nuevo `orbital/ground.py` (`ae-ground/1`): posición del Sol (Meeus cap. 25), estación en el elipsoide e inversa geodésica, huella (subpunto por GMST), elevación, acimut, alcance y ρ̇, Doppler de primer orden, ventanas de visibilidad (barrido y bisección con `propagate_state`), cobertura y eclipse cilíndrico. Matriz: [`AEROSPACE_AE_TIERRA_VISIBILIDAD_MATRIX.md`](AEROSPACE_AE_TIERRA_VISIBILIDAD_MATRIX.md). `ascent.py` pasa a `ae-ascent/2`: cartesianas inerciales, rotación terrestre (velocidad relativa al aire, ω·cos φ), varias etapas en serie y pérdida de guiado calculada. E0 con 24 tipos y panel «Ejercicios» en la página aeroespacial. **Caso publicado**: Meeus 25.a (cifras tomadas de una fuente secundaria, la documentación del paquete R `oce`; libro no consultado): δ coincide; α discrepa en 1,5E-5° (`xfail` estricto, diagnóstico sin demostrar). Lagunas: L5–L8 implementadas con oráculos float/numéricos, solo 1 cifra oficial coincide; L10 en parte (modelo plano, sin guiado activo ni caso oficial); L4 sigue sin densidad > 86 km (la norma de 1976 por encima de 86 km exige integrar la difusión de especies; no hecho); L30 en parte (panel sí; banco persistente no). Tests relacionados: `1039 passed, 3 skipped, 29 xfailed`, 0 fallos (27 ficheros: todos los `test_aero_*`, arquitectura, `ci_r_sin_referencias`, E01–E04, traza E0, F16, satcom, docs contra motor, una página por ruta, producto aeroespacial y UX; código de salida 0). **CI de GitHub no ejecutada; suite completa no ejecutada.**
>
> **Actualización 2026-12-07 — sexto corte: «huecos» (atmósfera superior, penumbra, banco persistente).**
> - **Atmósfera 1976 entre 86 y 1000 km**: nuevo `orbital/us76_upper.py` (`ae-us76-upper/1`), que resuelve las ecuaciones de difusión de la norma (N₂, O, O₂, Ar, He, H).
>   - **Validación oficial** (regla 11) con las tablas I y VIII de la norma (NASA NTRS 19770009539): 84/88 cifras coinciden; 4 presiones impresas con 5 cifras discrepan entre 1,3E-5 y 5,1E-5 (`xfail` estricto, diagnóstico no demostrado). Catálogo: [`AEROSPACE_VALIDACION_OFICIAL_US76.md`](AEROSPACE_VALIDACION_OFICIAL_US76.md).
>   - El oráculo independiente (scipy) encontró un defecto del motor en el salto de M en 100 km, corregido con regresión.
> - **Sombra cónica** (`conical_shadow`: sol, penumbra, umbra y anular).
> - **Banco persistente** de ejercicios propios e intentos (migración 036). Formulario de alta y borrado en la interfaz (séptimo corte).
> - **Lagunas**:
>   - L4 en parte: densidad > 86 km hecha, pero el ascenso sigue con vacío por encima de 86 km;
>   - L8: penumbra hecha;
>   - L30: banco persistente en el servicio.
> - Tests relacionados: `868 passed, 1 skipped, 33 xfailed`, 0 fallos (27 ficheros: todos los `test_aero_*`, migraciones y persistencia, `ci15_migracion_backup`, `ci15_persistencia`, `ci6_enlaces_bd`, arquitectura, traza E0, F16, una página por ruta, producto aeroespacial, UX, docs contra motor y `ci_r_sin_referencias`; código de salida 0). **CI de GitHub no ejecutada; suite completa no ejecutada.**
>
> **Aviso sobre este documento.** El índice remite a §3–§24 (fases AE-R y AE-0…AE-9, decisiones
> D1–D18), pero el fichero solo contiene §0–§2 y el bloque transversal desde que se añadió al repositorio
> (433 líneas en toda su historia). Las secciones que faltan no están en el repositorio; el corte descrito arriba
> no usa numeración de fase para no inventarla.

Fuentes: guía docente `guias_upc\cuatrimestre_7\telecomunicacion-espacial.pdf` (230257 TELESP, 6 ECTS, optativa); `guias_upc\cuatrimestre_5\sistemas-de-control.pdf`, `guias_upc\cuatrimestre_5\sistemas-de-medida.pdf` y `guias_upc\cuatrimestre_7\sensores-actuadores-y-microcontroladores-en-robots-moviles.pdf` solo por lo espacial o de navegación; informe `math_catalog\extra_electromagnetismo.md` (sección 6, Telecomunicación espacial); `MATH_LAB.md` (bloques 18 y 19, decisión D12); `CIRCUITS_LAB.md` (§3.3.1, §3.7, §3.8, §11, fase CI-R); `SIGNALS_LAB.md` (§3.1, D8); y el código real de `domain\circuits\{orbital,satcom,structural,comms,rf}`, `ui\aerospace.py`, `ui\routes.py`, `ui\engineering.py`, `ui\main_window.py`, `ui\modules.py`, `ui\dashboard.py`, `application\engineering.py`, `application\explain_service.py`, `domain\execution\orbital.py` y los tests relacionados.

---

## Índice general

| Parte | Secciones | Contenido |
|---|---|---|
| 1 | §0–§2 | Cómo leer, objetivo y requisitos, punto de partida real (inventario honesto, lagunas y deuda) |
| 2 | §3–§5 | Arquitectura, ubicación en la navegación, mapa guía→bloques, convenciones declaradas |
| 3 | §6 | Mecánica orbital: Kepler, elementos, Hohmann, perturbaciones, huella en tierra, visibilidad |
| 4 | §7–§9 | Enlace y balance, antenas y propagación, modulación y codificación a nivel de enlace |
| 5 | §10–§12 | Calculadoras, gráficas, diagramas de bloques de enlace |
| 6 | §13–§16 | Ejercicios, generador, corrección y trazas, verificación por segundo camino, datos |
| 7 | §17–§19 | Interfaz detallada, accesibilidad, pruebas |
| 8 | §20–§24 | Migración de UI y paquete (fase AE-R), fases, riesgos, decisiones D1..D18, aceptación |
| Anexos | A–D | Valores de referencia verificados, fórmulas, glosario, trazabilidad |
| 9 | §9.1–§9.36 | Especificación maestra ampliada: misión, exploración de todo el sistema solar, cuerpos menores, espacio profundo, subsistemas, telecomunicación, visualización científica integral, dibujo técnico, simulación y V&V |

Atajos: bloques `BL-AE-*` en §4.2 · tipos de ejercicio `AE-*` en §13 · migración `AE-R` en §20 · fases `AE-0`…`AE-9` en §21 · **decisiones D1..D18 con recomendación en §23** · frontera con otros laboratorios en §3.3.

---

# PARTE 1 — Cómo leer, objetivo y punto de partida

## 0. Cómo leer este documento

### 0.1 Marcas de estado

Se usan las mismas marcas que `CIRCUITS_LAB.md` §0.2, para que los tres documentos se puedan cruzar:

| Marca | Significado |
|---|---|
| **[EXISTE]** | Ya está en el repositorio, con tests; el spec lo reutiliza sin reescribir |
| **[PARCIAL]** | Existe una parte; el spec dice cuál y qué falta |
| **[NUEVO]** | No existe; se construye en este laboratorio |
| **[MUEVE]** | Existe y cambia de sitio (paquete, ruta o pestaña) sin cambiar de comportamiento |
| **[FRONTERA]** | Pertenece a otro laboratorio (`MATH_LAB`, `CIRCUITS_LAB`, `SIGNALS_LAB`); aquí solo se consume o se enlaza |

### 0.2 Respaldo por examen

**Esta asignatura no tiene ningún examen ni apunte en el repositorio ni en OneDrive.** El informe `extra_electromagnetismo.md` (cabecera, fila de Telecomunicación Espacial) lo dice expresamente: «No hay ningún material en OneDrive» y «Todo lo de esta asignatura es **deducido del temario, no de exámenes**; la frecuencia indicada es peso en horas del temario, no frecuencia de examen».

Consecuencia directa y honesta para este documento:

- **Ningún bloque, tipo de ejercicio ni calculadora de este laboratorio está respaldado por examen.** La marca **`[SOLO GUÍA]`** significa «deducido del temario de la guía docente (peso en horas) y de la bibliografía declarada (Maral y Bousquet, Gordon y Morgan, Ha)».
- La prioridad de todo el laboratorio es por eso **baja** frente a Circuitos, Señales o Matemáticas, que sí tienen exámenes. La prioridad **relativa dentro** del laboratorio se reparte por el **peso en horas** de la guía (§4.1), que es el único dato objetivo.
- Donde una fórmula o un valor numérico proviene de **tablas externas** (coeficientes de lluvia de la UIT-R, atenuación por gases, temperaturas de ruido de cielo) el laboratorio **no inventa datos**: se piden al usuario como entrada, con una tabla opcional marcada «orientativa, no normativa» (§8.4).
- Un tipo de ejercicio cuyo enunciado exacto no se puede comprobar contra ningún examen se marca **`[ESTILO DEDUCIDO]`**: sigue el estilo de los problemas de balance de enlace de la bibliografía, no un enunciado real del curso. El corrector no puede asumir un formato de respuesta único (por eso acepta equivalencias de unidades, §15.3).
- Los **valores de aula** (3 grados de elevación mínima, 0,6 de eficiencia, 290 K de referencia) se tratan como **convenciones declaradas** que el estudiante puede cambiar (§5), no como verdades.

### 0.3 Identificadores estables

Tres niveles que no se mezclan, en paralelo con `CIRCUITS_LAB.md` §0.3 y `SIGNALS_LAB.md`:

- **`BL-AE-<n>`**: bloque temático del índice maestro (§4.2).
- **`AE-<área>-<nn>`**: tipo de ejercicio del catálogo (§13), con dos cifras. Las áreas son `OR` (órbitas), `GT` (huella y visibilidad), `EN` (enlace y balance), `AN` (antenas y propagación), `RU` (ruido), `PH` (capa física y acceso). Un identificador **nunca se reutiliza ni se renumera**; un tipo retirado queda marcado `retirado`.
- **`AE-R`, `AE-0`…`AE-9`** (sin área, solo cifra o letra): **fases** de construcción (§20, §21).
- **`D1`…`D18`**: decisiones (§23).
- **`L1`…**: lagunas verificadas (§2.8). **`H1`…**: hallazgos de deuda (§2.9). **`R-…`**: riesgos (§22).

### 0.4 Convenciones de este texto

- Las rutas usan el árbol **actual**: `domain\circuits\…`. Tras la fase `CI-R` de `CIRCUITS_LAB.md` §3.7.3 ese árbol se llama `domain\circuits\…`; el nuevo paquete de este laboratorio, `domain\aerospace\`, **no depende del nombre** de su vecino (§3.2, D3). Cuando importa, se escribe `<núcleo>` para «`domain\circuits` antes de CI-R, `domain\circuits` después».
- Las fórmulas van en texto plano con `·` y `^`; `√`, `π`, `μ`, `Ω`, `ω`, `ν` se escriben como símbolos. Ángulos en radianes salvo que se diga «grados».
- Unidades SI en el motor; unidades de uso común (km, GHz, dBW, grados) solo en la **capa de presentación** (§5.1).
- «Esencial» = sin ello el laboratorio no cumple su objetivo. «Deseable» = mejora la utilidad. «Opcional» = solo si sobra tiempo, y siempre marcado `[SOLO GUÍA]`.

### 0.5 Qué NO es este documento

- No es un tratado de ingeniería aeroespacial: la asignatura es **Telecomunicación Espacial** (comunicaciones por satélite), no dinámica de vuelo, estructuras aeroespaciales ni propulsión. Esas disciplinas **no están en ninguna guía** del grado y quedan fuera (§1.4).
- No es el spec del motor matemático: Kepler como ecuación trascendente genérica, trigonometría esférica pura y Bessel como biblioteca son de `MATH_LAB` (§3.3).
- No es el spec de circuitos RF: adaptación, líneas, parámetros S, figura de ruido y cascada de Friis **de circuito** son de `CIRCUITS_LAB` §11 (`BL-RF-12`). Aquí se **consume** `friis_temperature` por su interfaz.
- No es el spec de procesado de señal: modulaciones y espectros como señal son de `SIGNALS_LAB`; aquí solo su **consecuencia en el enlace** (§9).
- No incluye código; los ejemplos de fórmula son los contratos que el código debe cumplir.

---

## 1. Objetivo y requisitos

### 1.1 Objetivo

Construir, dentro de AcademicCore, un **laboratorio aeroespacial** propio —con su área en la navegación, su paquete de dominio y su catálogo de ejercicios— que permita a un estudiante de Telecomunicación Espacial:

1. **Calcular y entender una órbita**: elementos clásicos, ecuación de Kepler, posición y velocidad en cualquier instante, transferencias de Hohmann, periodo, energía, perturbaciones básicas (achatamiento J2, arrastre en LEO como aviso), tipos de órbita útiles (LEO, MEO, GEO, HEO tipo Molniya, sol-síncrona).
2. **Relacionar la órbita con una estación**: huella en tierra, ángulo de elevación y acimut, distancia oblicua, ventanas de visibilidad, duración de un paso, Doppler.
3. **Construir y verificar un balance de enlace**: PIRE, pérdidas en espacio libre, ganancia de antena, temperatura de ruido de sistema, G/T, C/N₀, E_b/N₀, margen, atenuación por lluvia y gases, enlace ascendente, descendente y transpondedor transparente («bent pipe»), espacio profundo.
4. **Conectar el enlace con la capa física**: tasa máxima alcanzable, BER teórica, Shannon, eficiencia espectral, ganancia de codificación, bajo las mismas convenciones que el resto de la app.
5. **Dibujar el sistema**: diagramas de bloques de la cadena de enlace (transmisor, antena, canal, antena, LNA, receptor) y de la carga útil (transpondedor), generados desde el mismo modelo que calcula (§12).
6. **Practicar con corrección explicada**: ejercicios paramétricos, generador con semilla, corrección paso a paso con la traza E0 y verificación por **segundo camino independiente** (§15).

El laboratorio no sustituye al libro ni a las tablas de la UIT: **hace visibles y comprobables** los cálculos.

### 1.2 Requisitos explícitos del usuario (trazabilidad)

| Id | Requisito (del encargo) | Dónde se cumple |
|---|---|---|
| U1 | Spec en español, **solo especificación**; no tocar repo, OneDrive ni `guias_upc` (lectura) | Cabecera; todo el documento |
| U2 | Contexto: `engineering` ya se llama visiblemente «Circuitos electrónicos»; `orbital/`, `satcom/` y `structural-aero` salen; `structural` de circuitos **se queda** (reconocimiento de topologías) | §3.1, §3.3, H4 |
| U3 | Decidir y detallar la **nueva ubicación en la navegación**: área propia «Aeroespacial», **sin renombrar ids de ruta existentes salvo con alias** | §3.5, §17.1, §20.3, D1, D2 |
| U4 | **Fase de migración de UI y paquete**: `domain\circuits\orbital|satcom` → paquete propio, **tests en verde antes y después, como CI-R** | §20 (fase AE-R), D3, D4 |
| U5 | Inventario honesto del código real: qué existe y qué falta | §2 |
| U6 | Mapa guía→bloques, y qué es respaldado por examen (solo guía: baja prioridad) | §0.2, §4 |
| U7 | Contenido: mecánica orbital, enlace y balance, antenas/propagación, modulación/codificación a nivel de enlace (frontera con `SIGNALS_LAB`), calculadoras, gráficas, diagramas de bloques, ejercicios/generador/corrección con trazas y verificación por segundo camino, convenciones declaradas, accesibilidad, pruebas, fases, riesgos | §6–§19, §21, §22 |
| U8 | Frontera: lo puramente matemático en `MATH_LAB`; balances circuitales y RF en `CIRCUITS_LAB` §11 | §3.3 |
| U9 | Decisiones D1..Dn **todas con recomendación**, aprobables en bloque | §23 |
| U10 | Objetivo de longitud (1000+ líneas) y respuesta final de 10 líneas | Este fichero; mensaje final |

### 1.3 Principios de diseño

Heredados del repositorio (los verifican tests existentes) y de los otros laboratorios:

1. **Un solo motor, muchas vistas.** Un `LinkLeg`, una `ClassicalElements`: la calculadora, el diagrama, la gráfica y el corrector leen el **mismo objeto**; nada se recalcula en la interfaz (patrón ya verificado: `test_product_aerospace.py`, «every number from the F16 domain engine»).
2. **Exactitud primero.** Todo en `Decimal` con el contexto único `make_context()` (50 dígitos); `float` solo para **pintar** (coordenadas de píxel). Es la regla ya cumplida por `orbital` y `satcom`.
3. **Determinismo.** Misma entrada, misma salida y mismo *digest* (`test_determinism_same_digest`); la simulación Monte Carlo usa semilla explícita.
4. **Dominio puro.** Sin Qt, sin SQLite, sin red, sin ficheros, impuesto por `tests\test_architecture.py` (`test_satcom_layer_direction` y el escáner de llamadas peligrosas de `test_f16_orbital.py`).
5. **Convención declarada, nunca implícita.** Cada resultado dice en qué convenciones se calculó (§5): radio terrestre, día sidéreo o solar, dBi o dBd, T₀ = 290 K, sentido del margen.
6. **Verificación por segundo camino** como parte del resultado, no como extra (§15.5).
7. **Honestidad del alcance.** Lo que viene de tablas se pide como dato; lo que se desconoce se marca (§0.2). El laboratorio **nunca** presenta como medida lo que es un modelo ideal de dos cuerpos.
8. **Errores en castellano**, con el estado del motor conservado (`ControlStatus`), sin trazas de Python hacia el usuario.
9. **Sin renombrar ids persistentes.** Etiquetas de esquema (`f8p5-satcom/1`, `f16-orbital/1`), operación `physics.orbital` y claves de Knowledge **no cambian** (§20.2).
10. **Ligero y pocas dependencias.** Nada de librerías astrodinámicas externas (poliastro, SGP4) en el camino exacto; solo como **comprobador opcional** de pruebas (§19.6).

### 1.4 Alcance: qué entra y qué no

**Entra** (todo `[SOLO GUÍA]`, §0.2):

| Tema (guía) | Entra como |
|---|---|
| 2. Entorno espacial: principios orbitales, tipos de órbitas, órbitas útiles, lanzamiento y puesta en órbita | Bloques `BL-AE-1` a `BL-AE-6` |
| 3. Carga útil: transpondedor, amplificador no lineal, subsistema de antenas | `BL-AE-12`, `BL-AE-13` (modelo básico: back-off, intermodulación, ganancia de apertura) |
| 4. Canal satélite: espacio libre, efectos atmosféricos, interferencias, multicamino (canal LMSC), ruido | `BL-AE-8`, `BL-AE-9`, `BL-AE-10` |
| 5. Cálculo del enlace: pérdidas, ruido, G/T, balance, espacio profundo | `BL-AE-7` a `BL-AE-11` |
| 6. Capa física: modulaciones y codificación de canal vistas desde el satélite | `BL-AE-14` (frontera con SIGNALS_LAB) |
| 7. Acceso múltiple: FDMA/TDMA/CDMA, acceso aleatorio | `BL-AE-15` (cálculo, no simulación de red) |
| 8. Redes y servicios (DVB-S2, VSAT, Inmarsat, IP por satélite) | **Tabla de referencia** de parámetros típicos (§9.6); sin motor |

**No entra** (decisión explícita, para que nadie lo busque):

- **Dinámica de vuelo, actitud, estabilidad, control de actitud** (rueda de reacción, momentos): no hay guía que lo pida. El control de la app (`control/`) es de circuitos y de la asignatura Sistemas de Control (§4.3), no de aeronáutica.
- **Estructuras aeroespaciales** (cargas de lanzamiento, vibraciones, pandeo): «structural-aero» no existe en el código ni en ninguna guía (H4); el nombre del encargo se refería a `structural\` de circuitos, que **se queda**.
- **Propulsión más allá de la ecuación del cohete** de Tsiolkovsky y el balance de Δv de maniobras; sin motores, empuje, especie de propelente.
- **Propagación numérica de alta fidelidad** (SGP4/TLE, perturbaciones de Sol y Luna, presión de radiación, mapa de gravedad): se ofrece un modelo **educativo** (J2 secular, arrastre exponencial como aviso, §6.8) y se documenta su límite; SGP4 queda como opcional marcado y no entra en el camino exacto.
- **Mecánica de tres cuerpos** (puntos de Lagrange, CR3BP): ni la guía ni `extra_electromagnetismo.md` lo piden; se menciona como futuro en §22 (R-ALC).
- **Planificación de misiones interplanetarias** (conjunta de cónicas parcheadas, asistencias gravitatorias): solo el enlace de **espacio profundo** (§7.8) y distancia Tierra-Marte como dato; la trayectoria no.
- **Navegación por satélite (GNSS)**: el guion de la guía de robots móviles menciona sensores, no GPS; solo se enlaza `BL-AE-16` (opcional) con **pseudodistancias** como aplicación de la geometría de visibilidad, sin receptor ni efemérides (§4.3).
- **Redes y protocolos** (IP por satélite, TCP sobre GEO): solo la **latencia de propagación** como cálculo (§7.9).
- **Teoría de códigos avanzada** (Viterbi, LDPC, BCH): el informe la declara fuera de alcance; solo ganancia de codificación como número de tabla.

> **Nota 2026-12-10:** fuera del alcance de esta especificación se construyeron extensiones sin certificar (ORACULO): SGP4 completo, MoC de tobera, equilibrio químico, FEM/estructuras y FSOC. No forman parte del inventario de la asignatura ni cambian su alcance; se documentan en `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10.

### 1.5 Definición de «completo»

El laboratorio está **completo** cuando, para cada bloque `BL-AE-n` esencial de §4.2:

1. existe su cálculo exacto en el dominio con pruebas;
2. existe su traza paso a paso (E0) con **verificación por segundo camino** (§15.5);
3. existe al menos una calculadora (§10) y una gráfica o diagrama (§11–§12) donde la figura aporta;
4. existe al menos un tipo de ejercicio con generador y corrector (§13–§15);
5. aparece en la interfaz bajo «Aeroespacial» con teclado y lector de pantalla (§17–§18);
6. ninguna prueba de la suite existente cambia de resultado (§19, §20).

La cobertura es **del temario de la guía**, no de exámenes (no los hay): el criterio es «cada subapartado numerado 2.x, 4.x, 5.x, 6.x, 7.x de la guía tiene bloque», no «cada tipo de examen tiene ejercicio».

### 1.6 Perfiles de usuario y flujos principales

| Perfil | Quiere | Flujo |
|---|---|---|
| Estudiante que prepara un problema largo de balance de enlace (el más probable del examen, §0.2) | Hacer el balance con sus datos y ver dónde falla el margen | «Enlace» → plantilla de enlace GEO o LEO → editar PIRE/G/T/pérdidas → ver el balance en cascada y el margen → «Explicar» |
| Estudiante que revisa órbitas | Ver una órbita, su periodo, la huella y los pasos sobre su ciudad | «Órbitas» → elementos (o altitud/apogeo) → 2D/3D, huella → «Visibilidad» sobre una estación |
| Estudiante en autoevaluación | Practicar tipos con enunciados nuevos y que lo corrijan | «Ejercicios» → tipo `AE-EN-03` → semilla → respuesta → corrección con traza |
| Docente/curador del banco | Fijar convenciones del curso y ejemplos reutilizables | Ajustes del laboratorio → «Convenciones» (§5) → guardar plantilla |
| Alumno de otra asignatura (Circuitos, Señales) | Reutilizar una parte, p. ej. ruido de cascada o BER | Desde el enlace a `friis_temperature` y `ber_*` (sin duplicar; §3.3) |

---

## 2. Punto de partida real

Inventario **honesto** (cuenta de líneas y de funciones comprobada el 2026-10-01 con `wc`/`grep`; aquí «existe» significa «tiene código y pruebas», no «está en pantalla»).

### 2.1 Panorama general

- El repositorio tiene **cambios sin confirmar en 109 ficheros** de la rama `main` (`git status --short`, 2026-10-01). Los paquetes `orbital` y `satcom` **no figuran** entre los modificados (lo inventariado de ellos es el estado confirmado); de los tests aeroespaciales solo `tests\test_f8p5_satcom.py` aparece modificado (a comprobar en AE-R.0: probable cambio mecánico). `ui\aerospace.py`, `ui\routes.py`, `ui\modules.py`, `ui\dashboard.py` y `ui\main_window.py` **sí** tienen cambios locales sin confirmar (la fase de UX 2026): el inventario de UI es del árbol de trabajo, no de `HEAD`. La fase `AE-R.0` debe partir de un commit limpio (§20).
- Último trabajo en `HEAD`: rediseño UX 2026 (`3cf2f8f docs: README, CHANGELOG, DESIGN and TEST-SUITE for the UX 2026 redesign`). El área «Circuitos electrónicos» (`engineering`) ya está renombrada visiblemente.
- **Lo aeroespacial vive hoy en tres sitios distintos y sin servicio de aplicación**: el dominio (`domain\circuits\orbital` y `satcom`), la traza de explicación (`domain\execution\orbital.py`, `application\explain_service.py`) y **una sola página de interfaz** (`ui\aerospace.py`, 379 líneas, solo órbita circular o elíptica de la Tierra). **`satcom` no tiene ningún consumidor fuera de sus tests** (verificado: `grep satcom src --include=*.py` solo da `explain_*`, `rf\__init__.py` y `units.py` como menciones, ninguna es una importación funcional de la UI).

### 2.2 `domain\circuits\orbital` (648 líneas, 16 tests) **[PARCIAL]**

| Módulo | Líneas | Qué contiene |
|---|---|---|
| `bodies.py` | 59 | `CentralBody` (dataclass inmutable con nombre, masa, radio, μ, procedencia) y `make_body`; preset `EARTH` |
| `constants.py` | 50 | `G_NEWTON = 6,67430E-11` (CODATA 2018), `EARTH_MASS_KG = 5,97237E24`, `EARTH_RADIUS_M = 6371000` (**radio medio IUGG**), `EARTH_MU_M3_S2 = 398600,4418 km³/s²` (IERS), `gravitational_parameter`, con procedencia en texto |
| `elements.py` | 87 | `ClassicalElements` (a, e, i, Ω, ω, ν o M, marco, esquema `ELEMENTS_SCHEMA`) validada y con *digest* |
| `kepler.py` | 116 | `mean_from_eccentric_rad`, `eccentric_from_mean_rad` (Newton con tope de iteraciones y error `ControlError` en no convergencia), `true_from_eccentric_rad`, `eccentric_from_true_rad` |
| `orbits.py` | 261 | radio↔altitud, `circular_velocity_m_s`, `circular_period_s`, `period_from_radius_s`, `radius_from_period_m`, `vis_viva_velocity_m_s`, `vis_viva_semimajor_m`, energías cinética, potencial, total y específica, `escape_velocity_m_s`, `periapsis_m`, `apoapsis_m`, `ellipse_from_apsides_m`, conversiones km, día, hora, minuto, grado |
| `__init__.py` | 75 | superficie pública y `ENGINE_VERSION = "f16-orbital/1"` |

Tests: `tests\test_f16_orbital.py` (244 líneas, **16** `def test_`): preset de la Tierra con procedencia, validación del cuerpo, ISS (velocidad y periodo conocidos), altitud GEO a partir del día sidéreo, ida y vuelta radio/altitud, inversa periodo/radio, vis-viva frente al caso circular y elíptico, coherencia de energías y escape, apsides y dominio de `e`, ida y vuelta de Kepler y no convergencia, elementos clásicos con *digest*, unidades extendidas (masa, fuerza, ángulo), determinismo, traza de ejecución con *replay*, **escáner de llamadas e importaciones peligrosas**.

**Qué falta en orbital (verificado, ver L1..L12):** no hay propagación en el tiempo (posición y velocidad en función de `t` desde el periapsis), no hay conversión elementos→vector de estado (r, v) ni su inversa, no hay Hohmann ni cambio de plano, no hay J2, no hay huella en tierra, no hay visibilidad, no hay otros cuerpos aparte de la Tierra (solo `make_body` genérico), no hay duración de eclipse ni sol-síncrona.

### 2.3 `domain\circuits\satcom` (1 572 líneas, 44 tests) **[EXISTE, mucho más completo que la UI]**

| Módulo | Líneas | Qué contiene |
|---|---|---|
| `constants.py` | 60 | `SPEED_OF_LIGHT_M_S` (exacta), `BOLTZMANN_J_K` (exacta SI 2019), `wavelength_m`, `check_magnitude` con `MAX_MAGNITUDE` |
| `metrics.py` | 195 | `DbValue` (valor + etiqueta absoluta dBW/dBm/dBi/dBHz/dB/K…), `db_add`/`db_sub` con **comprobación de etiquetas** (no se suma dBW con dBW), `to_dbw`, `to_dbm`, `from_dbw`, `from_dbm`, `dbm_to_dbw`, `dbw_to_dbm`, `k_dbw_per_k_hz` (−228,6), `required_cn_db` (Shannon), `dbd_label_to_dbi` |
| `antennas.py` | 161 | `Antenna` (ganancia dBi o diámetro y eficiencia), `circular_area_m2`, `gain_linear_from_aperture`, `aperture_from_gain_linear`, `beamwidth_approx_deg`, `dbd_to_dbi` (+2,15 dB), `dbi_to_dbd`, `gain_kind_result` |
| `losses.py` | 84 | `LossEntry` con tipos permitidos (`ALLOWED_LOSS_KINDS`), tope `MAX_LOSSES = 16`, `total_loss_db` |
| `noise.py` | 111 | `noise_psd_w_hz`, `noise_power_w`, `friis_temperature` (tope `MAX_FRIIS_STAGES`), `g_over_t_dbk` |
| `link.py` | 274 | `LinkLeg` (enlace dirigido ascendente o descendente: P_tx, antenas, pérdidas, frecuencia, distancia, T_sys **o** etapas de Friis, ancho de banda, tasa, esquema), `eirp_dbw`, `fspl_db`, `fspl_linear`, `misc_losses_db`, `receive_gain_dbi`, `received_power_dbw`, `cn0_dbhz`, `cn_db`, `ebno_db`, `g_over_t_dbk`, `system_temperature_k`, `feed_mismatch_loss_db` (desde Γ) |
| `synthesis.py` | 320 | `forward_budget` → `BudgetResult`, `link_margin_db`, `bent_pipe_cn0_dbhz` (transpondedor transparente: suma de inversas), `required_eirp_dbw`, `max_rb_bps`, `max_rb_shannon_bps`, `required_ebno_from_ber` (bisección con tope `MAX_BISECT_ITER`), `min_ptx_w`, `ber_kind_for_scheme`; `Transponder`, `EXACT_BER_SCHEMES` |
| `report.py` | 191 | `SatcomDocument` (esquema `SCHEMA`), `dumps`, `loads` (rechazan lo malformado), `compare`, `replay` (reproducción exacta) |
| `__init__.py` | 176 | superficie pública y `ENGINE_VERSION = "f8p5-satcom/1"` |

Tests: `tests\test_f8p5_satcom.py` (652 líneas, **44** tests) + el test de capas `test_satcom_layer_direction` en `tests\test_architecture.py` (líneas 322 en adelante).

**Dependencias reales de `satcom` hacia el resto del árbol de ingeniería** (contadas con `grep` sobre las importaciones; es el dato que decide la migración, §3.2 y §20.4):

| Destino | Usos | Lo que se importa |
|---|---|---|
| `engineering.math` | 7 + 1 (`math.logarithm`) | `make_context`, `decimal_pi`, `decimal_sqrt`, `decimal_atan2`, más las quince de la familia 6.1 (`decimal_sec`, `decimal_csc`, `decimal_cot`, `decimal_atan`, `decimal_asin`, `decimal_acos`, `decimal_sinh`, `decimal_cosh`, `decimal_tanh`, `decimal_coth`, `decimal_sech`, `decimal_csch`, `decimal_asinh`, `decimal_acosh`, `decimal_atanh`), y en `math.logarithm` `decimal_ln10` y `decimal_log10` |
| `engineering.control.errors` | 8 | `ControlError`, `ControlStatus` (**tipo de error compartido**: el motor aeroespacial no tiene error propio) |
| `engineering.comms.metrics` | 5 | `to_db10`, `to_db20`, `from_db10`, `q_function`/BER/Shannon (`MetricResult`) |
| `engineering.rf.margins` | 1 | `mismatch_loss_db` |
| `engineering.metrology.o5` | 1 | (propagación de incertidumbre, opcional) |
| `engineering.control.response` | 1 | (resultado tipado) |

`orbital` importa solo `math` (9 usos) y `control.errors` (5): **su desacoplamiento es trivial**; `satcom` además cuelga de `comms.metrics` y `rf.margins`.

**Qué falta en satcom (verificado, ver L13..L26):** no hay lluvia (UIT-R P.838/P.618) ni gases (P.676), no hay ruido de cielo, no hay `T_A` por antena, no hay Doppler, no hay multicamino (Rice/Rayleigh/Loo), no hay intermodulación ni *back-off* de un TWTA, no hay acceso múltiple (ALOHA, TDMA, CDMA), no hay *roll-off* ni ancho de banda de símbolo, no hay ganancia de codificación, no hay interferencias (C/I), no hay plantillas guardadas, y **no hay ninguna interfaz**.

### 2.4 Traza de explicación E0 **[EXISTE, solo para órbitas]**

- `domain\execution\orbital.py` (operación `physics.orbital`): `explain_orbital(kind, *args)` registra entradas, normalización, pasos con fórmula y sustitución, resultado y **CHECK independiente** (p. ej. `v²·r = μ` para la circular). Tiene `replay_orbital`.
- `application\explain_service.py`: `orbital_trace(kind, *args)` y `explain_orbital(...)` devuelven `ExplanationView`; el *replay* se resuelve por la operación (`orbital_trace.OPERATIONS`). Está en el servicio **transversal** de explicación, no en un servicio aeroespacial.
- **No existe traza E0 para `satcom`**: hay `report.replay` (reproduce un documento) pero ninguna `explain_satcom`. Es una laguna importante: el balance de enlace es el contenido de mayor peso y no se explica paso a paso hoy (L13).

### 2.5 Interfaz actual **[PARCIAL]**

- `ui\aerospace.py` (379 líneas): `OrbitView` (pintor 2D `paintEvent` con perigeo y apogeo) y `OrbitPanel` (campos «Altitud» y «Apogeo» en km, preajustes, tarjetas de métricas `r`, `v`, `T`, `vesc`, histórico de ejecuciones con «replay», estado `EN ESPERA/ÉXITO/ERROR`). Solo la **Tierra**, solo **dos cuerpos** circular o elíptico por altitudes de perigeo y apogeo. Las cuentas están en `solve` y `solve_ellipse` (métodos estáticos, **dentro de la clase de UI**, aunque llaman a funciones certificadas: es la única lógica de aplicación que vive en la UI, H3).
- Navegación (`ui\routes.py`): la ruta `engineering/aerospace` («Aeroespacial») es **hermana de «Circuitos», «Análisis», «Laboratorio», «Lógica digital»** dentro del área `engineering` («Circuitos electrónicos»). La clave heredada `aerospace` resuelve a `engineering/aerospace`.
- ~~`ui\engineering.py` (`EngineeringPanel`): contiene un `QStackedWidget` con dos espacios, `circuits_workspace` y `orbit_panel`, y `set_workspace(name)`.~~ **Desde 2026-11-20** (spec visual-shell §8.0.1, fase 0): `OrbitPanel` es una página propia (`win.aerospace_panel`) y `EngineeringPanel` solo aloja circuitos (L27 resuelto).
- `ui\main_window.py`: el mapa de páginas asigna `"aerospace": self.aerospace_panel` y `_show_route` enfoca `aerospace_panel.altitude_km` al llegar.
- `ui\modules.py` (`module_index`): entrada «Aeroespacial» con `EARTH.name` como única entrada; importa `domain.circuits.orbital.bodies.EARTH`.
- `ui\dashboard.py`: tarjeta `("aerospace", "Aeroespacial", "Órbitas terrestres")`.
- **No hay** vista de enlace, huella, 3D, ni diagrama; **no hay** servicio de aplicación aeroespacial: `AcademicApp` (facade) no expone nada de orbital ni de satcom.

### 2.6 Tests que tocan lo aeroespacial (inventario para la migración)

| Fichero | Qué verifica | Dependencia que habrá que tocar en AE-R |
|---|---|---|
| `test_f16_orbital.py` (16) | Motor orbital | Importa `academic_core.domain.circuits.orbital…`; **y** lee rutas físicas (`pathlib`) en el escáner de llamadas peligrosas |
| `test_f8p5_satcom.py` (44) | Motor satcom | Importa `…engineering.satcom…`, además de `rf`, `comms`, `control` |
| `test_architecture.py` | Capas | `test_satcom_layer_direction` lee `domain\circuits\satcom` por ruta física; reglas sobre `rf.margins`, `ac`, `mna`, `dsp`, `lab` |
| `test_product_aerospace.py` (3) | `OrbitPanel` usa el motor | Importa `ui.aerospace.OrbitPanel` y `…engineering.orbital` |
| `test_labs_functional.py` | `OrbitPanel` (líneas 148–170) | Importa `ui.aerospace.OrbitPanel` |
| `test_ux_engineering.py` | Cuatro pruebas «aerospace_…» (líneas 47–101) y navegación (línea 225) | `OrbitPanel`; `navigate_to("engineering/aerospace")` |
| `test_ux_routes.py` | `resolve("aerospace")`, conjunto de objetivos (línea 20), `test_aerospace_is_its_own_route_not_simulation` | Cadenas de id de ruta |
| `test_ux_shell.py` | Módulo «aerospace» aterriza en la órbita; `win._route.id == "engineering/aerospace"` (línea 69); selección `("route", "engineering/aerospace")` (línea 161) | **Cadenas de id de ruta: único cambio intencional de tests** (§20.3) |
| `test_ux_certification.py` | `navigate_to("engineering/aerospace")` calcula una órbita real (línea 92) | Id de ruta |
| `test_product_dashboard.py` | Tarjetas incluyen `aerospace` (línea 175–186) | Clave de tarjeta (no cambia) |
| `test_product_labs.py` | Conjunto de ids de módulos `{"digital-logic","electronics","aerospace"}` (línea 23) | Id de módulo (no cambia) |
| `test_e04_explainable_engineering_deep.py` | Trazas profundas (incluye lo orbital) | Importaciones y operación `physics.orbital` |

Resultado: la fase AE-R **solo cambia cadenas** en cuatro ficheros de tests de UI (ids de ruta) y **importaciones** en seis ficheros de dominio, y lo hace **después** de haber hecho los tests agnósticos (AE-R.2), como en CI-R.2.

### 2.7 Qué cubre hoy cada tema de la guía (capacidad real antes de este spec)

| Tema de la guía (horas) | Hoy en el código | Estado |
|---|---|---|
| 1. Introducción (9 h 08 m) | — | Sin código; solo teoría (no necesita motor) |
| 2. Entorno espacial (41 h 25 m, **27 %**) | `orbital`: velocidad circular, periodo, vis-viva, energías, escape, apsides, Kepler E↔M↔ν. UI: circular y elíptica 2D | **[PARCIAL]**: falta propagar en el tiempo, Hohmann, J2, huella, visibilidad, tipos de órbita guiados, lanzamiento y puesta en órbita (cohete) |
| 3. Carga útil (18 h 16 m) | `satcom.synthesis.Transponder` (struct) y `bent_pipe_cn0_dbhz` | **[PARCIAL]**: sin AM/AM, AM/PM, *back-off*, intermodulación |
| 4. Canal satélite (16 h 08 m) | `fspl_db`, `misc_losses_db`, `noise_*` | **[PARCIAL]**: sin lluvia, gases, ionosfera, multicamino ni interferencias |
| 5. Cálculo del enlace (16 h 08 m) | `forward_budget`, `cn0`, `ebno`, `link_margin_db`, `required_eirp_dbw`, `min_ptx_w`, `max_rb_*` | **[EXISTE] en dominio; sin UI, sin traza E0, sin espacio profundo parametrizado** |
| 6. Capa física (10 h 46 m) | `comms.metrics` (BER, Q, Shannon) y `satcom.synthesis.required_ebno_from_ber` | **[EXISTE] en dominio** (frontera §9) |
| 7. Acceso múltiple (10 h 46 m) | — | **[NUEVO]** |
| 8. Redes y servicios (27 h 23 m) | — | Solo tabla de referencia (§9.6) |

### 2.8 Lagunas verificadas (L1..L30)

| Id | Laguna | Bloque que la cierra |
|---|---|---|
| L1 | No hay posición y velocidad en función del tiempo: no existe «propagar» (M₀ + n·Δt → E → ν → (r, v)) | `BL-AE-2` |
| L2 | No hay conversión elementos clásicos ↔ vector de estado (r, v) en el marco inercial | `BL-AE-2` |
| L3 | No hay transferencias: Hohmann, bielíptica, cambio de plano, Δv total | `BL-AE-4` |
| L4 | No hay perturbaciones: regresión nodal y precesión del perigeo por J2, sol-síncrona, Molniya (inclinación crítica), arrastre | `BL-AE-5` |
| L5 | No hay huella en tierra (latitud/longitud geodésica de la traza, rotación terrestre) | `BL-AE-6` |
| L6 | No hay elevación, acimut, distancia oblicua desde una estación ni ventanas de visibilidad | `BL-AE-6` |
| L7 | No hay Doppler orbital (velocidad radial de un paso) | `BL-AE-6` |
| L8 | No hay eclipses (sombra cilíndrica) ni fracción iluminada | `BL-AE-5` (opcional) |
| L9 | No hay tipos de órbita guiados con parámetros característicos (LEO, MEO, GEO, HEO, sol-síncrona, Molniya, tundra) | `BL-AE-3` |
| L10 | No hay ecuación del cohete ni balance de Δv de lanzamiento (tema 2.5 de la guía) | `BL-AE-4` |
| L11 | Solo existe la Tierra como preset (`make_body` genérico sin catálogo de Luna, Marte, Sol, Júpiter) | `BL-AE-1` |
| L12 | `ClassicalElements` no tiene la ley de Kepler del tiempo (`t_p`) ni la validación de tipo cónico (hiperbólica) | `BL-AE-2` |
| L13 | **No hay traza E0 de `satcom`** (el balance de enlace no se explica paso a paso) | §15.2 |
| L14 | Atenuación por lluvia (P.838, P.618): hecha, y en el balance de enlace desde el 2026-12-24 (`application/aero_propagation.py`) | `BL-AE-9` |
| L15 | Gases, nubes y centelleo: hechos, y en el balance de enlace desde el 2026-12-24 (`application/aero_maps.py`; nubes y centelleo, solo con los mapas de la UIT) | `BL-AE-9` |
| L16 | Ruido de cielo por lluvia: hecho el 2026-12-24 (`satcom/sky_noise.py`, P.618 § 3). No hay ruido del suelo/spillover, ni `T_A` de antena | `BL-AE-10` |
| L17 | Pérdidas para una disponibilidad dada (P.618) y ruido con lluvia: hechos el 2026-12-24. No busca la disponibilidad que da un margen | `BL-AE-9` (opcional) |
| L18 | No hay interferencias: C/I, C/(N+I), enlace descendente con interferencia de satélite adyacente | `BL-AE-11` |
| L19 | No hay pérdida de apuntamiento ni por polarización (PLF) en el balance (solo `LossEntry` genérica) | `BL-AE-8` |
| L20 | No hay canal con multicamino (Rayleigh, Rice, Loo/LMSC) ni margen de desvanecimiento | `BL-AE-10b` |
| L21 | No hay *back-off* de amplificador no lineal (IBO/OBO), AM/AM, AM/PM, intermodulación (2f₁−f₂), P₁dB, IIP₃ | `BL-AE-12` |
| L22 | No hay plan de frecuencias de transpondedor ni ancho de banda de canal con *roll-off* | `BL-AE-12` |
| L23 | No hay acceso múltiple: FDMA/TDMA/CDMA, eficiencia de trama, ALOHA puro y ranurado | `BL-AE-15` |
| L24 | No hay ganancia de codificación ni tasa de código en el balance (`E_b/N₀` requerido con código) | `BL-AE-14` |
| L25 | No hay presupuesto de espacio profundo parametrizado (distancias 10⁸–10¹⁰ km, ganancia de DSN) | `BL-AE-11` |
| L26 | No hay latencia de propagación ni retardo de ida y vuelta | `BL-AE-11` |
| L27 | ~~**La página aeroespacial cuelga de `EngineeringPanel`**~~ **Resuelto 2026-11-20**: página propia (`tests/test_one_page_per_route.py`) | §17.1, AE-R.5 |
| L28 | No hay servicio de aplicación aeroespacial: la lógica `solve`/`solve_ellipse` vive en la UI | §3.4 |
| L29 | No hay dibujo de diagramas de bloques de enlace ni de carga útil | §12 |
| L30 | No hay catálogo de ejercicios aeroespaciales en Knowledge ni en `ExerciseService` | §13, §16 |

### 2.9 Hallazgos de deuda y riesgos del código (H1..H10)

| Id | Hallazgo | Consecuencia |
|---|---|---|
| H1 | **Radio terrestre ambiguo**: `EARTH_RADIUS_M = 6371000` (medio IUGG) pero la altitud GEO clásica (35 786 km) usa el radio **ecuatorial** 6378,137 km. Con el radio medio, `a_GEO − R` da **35 793 km** | La convención debe ser **declarada y seleccionable** (§5, C1); un test GEO no puede esperar 35 786 con el preset actual |
| H2 | **Día sidéreo frente a solar**: la GEO exige el sidéreo (86 164,0905 s); con el solar (86 400 s) sale 42 241 km. El motor no distingue, cada llamada recibe `period_s` | Convención C2 declarada; constante nombrada en el paquete |
| H3 | **Lógica de cálculo dentro de la UI**: `OrbitPanel.solve` y `solve_ellipse` | Pasan a un servicio de aplicación (§3.4); la UI solo pinta |
| H4 | **«structural-aero» no existe**. El brief lo agrupa con orbital y satcom, pero `domain\circuits\structural` (6 ficheros, 1 988 líneas) es el reconocimiento de topologías de **circuitos** y lo consumen `domain\electronics\recognition.py` y `applicability.py` | **Se queda en circuitos** (coincide con `CIRCUITS_LAB.md` H9 y D6); no se mueve nada de él |
| H5 | `satcom` depende de `control.errors.ControlError` como error de dominio **común** | Se reutiliza el tipo tal cual (alias en el paquete nuevo); no se crea un error paralelo (D5) |
| H6 | `satcom` depende de `comms.metrics` y `rf.margins` | Tras la migración el flujo es **aeroespacial → circuitos**, nunca al revés; regla de capas nueva (§3.2) |
| H7 | `test_satcom_layer_direction` y `test_f16_orbital` leen **rutas físicas** | Se parametrizan con un helper de rutas (paso AE-R.2) |
| H8 | `ModulesDialog` y `module_index` importan `…engineering.orbital.bodies` | Cambia la importación al nuevo paquete; el id `aerospace` no cambia |
| H9 | `ui\aerospace.py` es un **módulo**; se quiere un **paquete** `ui\aerospace\` con varias páginas | `from academic_core.ui.aerospace import OrbitPanel` **debe seguir funcionando** (reexportación, AE-R.5); los tests de UI importan esa ruta |
| H10 | Las reglas de dirección de capas están por **nombre de segmento** (`"engineering" in segs`) | El codemod de CI-R y el de AE-R **tocan el mismo fichero** `test_architecture.py`; orden y coordinación en §20.5 |

---

## Bloque transversal — experiencia académica completa

Todos los ejercicios y experimentos de este laboratorio deben poder recorrer el contrato común:

`Enunciado → Datos → Hipótesis → Modelo → Elección del método → Cálculo/Simulación → Verificación independiente → Resultado → Interpretación → Gráfica/Diagrama → Conclusión`

### Modo problema
- El estudiante puede introducir o recibir un enunciado, datos y condiciones.
- Las hipótesis y convenciones relevantes quedan visibles y forman parte del resultado.
- Cada paso significativo queda trazado y puede ser revisado.
- El resultado usa el contrato común `Resultado`, con exactitud/aproximación, error cuando proceda, trazabilidad, avisos y sello de verificación.
- Si no existe una segunda vía de comprobación suficiente, el sistema no presenta el resultado como plenamente verificado.

### Modo experimento
`Hipótesis → Configuración → Simulación/Cálculo → Medición → Resultado → Comparación → Error → Explicación`


Debe permitir comparar, cuando tenga sentido, teoría frente a cálculo numérico, simulación o medición, dejando explícita la causa de las discrepancias.

### Interoperabilidad
El laboratorio expone y consume resultados mediante contratos estables, sin importar directamente la UI de otros laboratorios:
- `MATH_LAB → todos`: álgebra, cálculo, unidades, métodos numéricos y verificación.
- `DIGITAL_DESIGN_LAB → CIRCUITS_LAB`: lógica digital y HDL.
- `CIRCUITS_LAB → SIGNALS_LAB`: circuitos como sistemas físicos.
- `SIGNALS_LAB → CIRCUITS_LAB / AEROSPACE_LAB`: señales, modulación, ruido y métricas.
- `SIGNALS_LAB → AEROSPACE_LAB`: capa física y comunicaciones.
- `AEROSPACE_LAB` integra los resultados anteriores para problemas de sistema.

La interfaz concreta de la futura **Labs App** queda fuera de este documento: aquí se define el comportamiento del laboratorio y sus contratos, no su diseño visual.



### Capacidad transversal — Corrector académico

El laboratorio debe integrarse con un **Corrector Académico común**. La corrección no se limita a comparar el resultado final: debe localizar, cuando sea posible, el **primer punto incorrecto** del procedimiento y clasificar el tipo de error.

Debe poder distinguir al menos:
- resultado correcto;
- unidad incorrecta;
- procedimiento incorrecto;
- error algebraico;
- error numérico;
- error de redondeo;
- error conceptual;
- hipótesis o convención incorrecta;
- dato mal interpretado;
- método inadecuado;
- paso omitido;
- signo incorrecto;
- incompatibilidad dimensional.

El corrector debe explicar la causa del error y su propagación hacia los pasos posteriores cuando pueda determinarla. Cada laboratorio aporta sus reglas de dominio, pero la clasificación, trazabilidad y contrato de corrección son comunes.


### Capacidades transversales adicionales — contrato académico

Todos los laboratorios deben integrarse con las siguientes capacidades comunes, sin duplicar su infraestructura por dominio:

#### Incertidumbre y error
- incertidumbre absoluta y relativa;
- propagación de incertidumbre a través de expresiones y cadenas de cálculo;
- separación entre error sistemático y aleatorio cuando proceda;
- sensibilidad respecto a parámetros;
- intervalos y tolerancias cuando sean aplicables;
- Monte Carlo reproducible cuando el problema lo requiera;
- comparación entre incertidumbre experimental, tolerancia y discrepancia teórica.

#### Validación de entradas
Antes de resolver, validar unidades, dimensiones, dominios matemáticos, rangos físicos, parámetros incompatibles, condiciones iniciales e hipótesis contradictorias. Los errores de entrada deben identificarse antes de presentar un resultado como válido.

#### Experimentos reproducibles y datos
Una práctica puede conservar configuración, versión del motor, parámetros, semilla aleatoria, datos de entrada, datos crudos, procesamiento, resultados, incertidumbre y conclusión. Debe ser posible reproducir una ejecución cuando el modelo lo permita.

#### Gráficas académicas
Las gráficas forman parte del resultado estructurado y conservan datos, ejes, unidades, escalas, procedencia y método de generación. El catálogo común debe permitir reutilizar representaciones entre laboratorios sin imponer una interfaz concreta.

#### Intentos, pistas y aprendizaje
Un ejercicio puede conservar múltiples intentos del estudiante. El sistema debe registrar el primer error detectado, correcciones y ayudas utilizadas. Las pistas pueden progresar desde una indicación conceptual hasta el siguiente paso y la solución completa, sin sustituir el razonamiento del estudiante.

#### Comparación de métodos
Cuando existan varios métodos válidos, el resultado puede comparar método analítico, simbólico, numérico, aproximado o simulado, mostrando diferencias, precisión, coste y condiciones de validez.

#### Instrumentación y medición
Los laboratorios que trabajen con medidas deben poder consumir una capa común de instrumentos virtuales y datos de medición. El instrumento, su configuración y la incertidumbre asociada forman parte de la procedencia del dato.

#### Informe reproducible
Una práctica completa debe poder transformarse posteriormente en un informe con enunciado, datos, hipótesis, procedimiento, cálculos, gráficas, mediciones, errores, incertidumbre, corrección y conclusión. La generación documental concreta queda fuera del diseño visual de este documento.


### Capacidades específicas adicionales — AerospaceLab

- Los modelos físicos deben declarar parámetros, unidades, marco de referencia, hipótesis y dominio de validez.
- La incertidumbre debe poder propagarse por órbita, geometría, enlace y métricas de comunicación cuando proceda.
- Las ejecuciones deben conservar época, cuerpo de referencia, modelo físico, parámetros, configuración y versión del motor para reproducibilidad.
- Las gráficas/diagramas deben conservar procedencia para órbitas, visibilidad, huellas, enlaces y balances.

## Catálogo maestro de cobertura

La cobertura de este laboratorio se audita también en `docs/labs/COVERAGE_CATALOG.md`. Ese catálogo fija el contrato común de familia temática, estados y criterio de completitud; documentar una capacidad no implica que esté implementada.

---

# PARTE 9 — Especificación maestra ampliada: laboratorio aeroespacial y de telecomunicaciones espaciales de extremo a extremo

> **Carácter normativo de esta parte.** Esta ampliación redefine el objetivo final del laboratorio. En caso de contradicción con las exclusiones históricas de §0.5 y §1.4, prevalece esta Parte 9: actitud, control, estructuras, propulsión, navegación, GNSS, redes, segmento terreno, diseño de misión y operaciones pasan a formar parte del alcance objetivo. Las secciones anteriores siguen siendo válidas como registro del diseño inicial y del estado de las capacidades en sus fechas respectivas; no deben interpretarse como límites del producto final.
>
> **Estado:** especificación objetivo, no declaración de implementación. Todo requisito nuevo nace como [NUEVO] salvo que exista evidencia actual y verificable de una implementación concreta. Las ampliaciones existentes descritas en el estado del laboratorio se reutilizan, pero conservan su estado real: OFICIAL, PUBLICADA, ORACULO, PARCIAL, HUECO, NA, implementado sin certificar o no integrado en UI. La documentación nunca eleva por sí sola el estado de una capacidad.

## 9.1 Visión y misión del laboratorio

AerospaceLab debe evolucionar desde un conjunto de calculadoras de órbita y enlace hacia un **entorno integrado de ingeniería, diseño, análisis, simulación, verificación y operación de sistemas aeroespaciales y de comunicaciones espaciales**.

El objetivo es cubrir, con profundidad configurable, el ciclo completo:

1. Definición de necesidades, objetivos científicos/operativos y requisitos de misión.
2. Estudio de viabilidad, arquitectura de misión y selección de órbita.
3. Diseño de lanzador, inserción orbital y arquitectura de propulsión.
4. Diseño del vehículo espacial, plataforma, carga útil y subsistemas.
5. Análisis orbital, navegación, determinación y control de actitud.
6. Diseño de enlaces, antenas, carga útil RF/óptica, espectro y segmento terreno.
7. Diseño de redes, protocolos, acceso múltiple, encaminamiento y servicios.
8. Análisis de potencia, térmico, estructuras, mecanismos, materiales y fiabilidad.
9. Simulación acoplada de la misión y análisis de escenarios nominales y de fallo.
10. Verificación, validación, incertidumbre, sensibilidad, tolerancias y márgenes.
11. Preparación de operaciones, planificación de contactos, telemetría, telecomando y seguimiento.
12. Análisis de resultados, generación de informes técnicos y expediente de evidencia reproducible.

La referencia de calidad es la forma de trabajar de organizaciones aeroespaciales de primer nivel —NASA, ESA, JAXA, CNSA, ISRO, agencias de defensa y empresas lanzadoras/operadoras como SpaceX—: requisitos trazables, modelos con dominio de validez explícito, interfaces controladas, análisis cuantitativo, verificación independiente, gestión de configuración, márgenes y evidencia reproducible. **No se afirma certificación, equivalencia, autorización ni cumplimiento automático de normas de dichas organizaciones.** El laboratorio será una plataforma académica y de ingeniería; cualquier uso de diseño real requerirá revisión profesional, datos autorizados y procesos externos de cualificación.

### 9.1.1 Principios no negociables

- **Sistema antes que calculadora:** los cálculos deben poder conectarse en un modelo de misión común.
- **Fidelidad explícita:** cada modelo declara hipótesis, ecuaciones, constantes, versión, rango válido, incertidumbre y limitaciones.
- **Escalabilidad de fidelidad:** modelo analítico rápido → modelo numérico → modelo de alta fidelidad → referencia externa o dato medido.
- **Unidades y dimensiones estrictas:** no se aceptan sumas incompatibles, conversiones implícitas ambiguas ni mezcla silenciosa de marcos temporales.
- **Trazabilidad extremo a extremo:** todo resultado debe poder rastrearse hasta requisitos, entradas, datasets, parámetros, versiones de modelo y método numérico.
- **Verificación independiente:** un segundo camino no puede limitarse a repetir la misma fórmula con distinta sintaxis.
- **Reproducibilidad:** semillas, versiones, configuración, tolerancias y datos deben permitir repetir exactamente un experimento.
- **Incertidumbre real:** no presentar precisión numérica como precisión física.
- **Fallos visibles:** convergencia, singularidad, extrapolación, datos ausentes y modelos fuera de dominio deben producir estados explícitos.
- **Separación entre evidencia y estado:** implementado, probado, validado, verificado, cualificado y certificado son estados distintos.
- **Interfaz científica:** cada resultado debe incluir magnitud, unidad, interpretación, método, hipótesis, límites y advertencias.
- **Interoperabilidad:** importar y exportar formatos científicos abiertos, con esquemas versionados.
- **Seguridad y uso responsable:** las funciones de simulación y telecomando serán de laboratorio/simulación; cualquier integración con hardware real tendrá controles, permisos, límites y confirmación humana.

## 9.2 Arquitectura funcional del laboratorio

El laboratorio se organizará como un sistema de dominios conectados, no como una pantalla monolítica. Cada área tendrá motor de dominio, servicios de aplicación, modelos de datos, interfaz, visualizaciones, ejercicios y gates de validación.

### 9.2.1 Dominios principales

| Dominio | Responsabilidad | Integraciones principales |
|---|---|---|
| Misión y requisitos | Objetivos, requisitos, restricciones, arquitectura y trades | Todos |
| Astrodinámica | Órbitas, propagación, perturbaciones, encuentros y transferencias | GNC, propulsión, comunicaciones |
| Lanzamiento y acceso al espacio | Vehículo lanzador, ascenso, separación e inserción | Propulsión, estructuras, órbita |
| Propulsión espacial | Propulsores, motores, propelentes, Δv y maniobras | Órbita, térmico, potencia, masa |
| GNC | Guiado, navegación, determinación y control | Órbita, ADCS, sensores, actuadores |
| ADCS | Actitud, sensores, actuadores, estabilidad y control | GNC, comunicaciones, potencia |
| Estructuras y mecanismos | Cargas, rigidez, vibración, despliegues y uniones | Lanzamiento, térmico, ADCS |
| Materiales y entorno | Materiales, radiación, vacío, degradación y vida | Estructuras, térmico, fiabilidad |
| EPS | Generación, almacenamiento, distribución y consumo eléctrico | Carga útil, ADCS, térmico |
| Térmico | Balance, conducción, radiación, convección y control térmico | EPS, estructuras, carga útil |
| Carga útil | Instrumentos científicos y telecomunicaciones | EPS, térmico, ADCS, datos |
| RF y antenas | Antenas, RF, propagación, interferencia y compatibilidad | Satcom, carga útil, segmento terreno |
| Telecom satélite | Enlaces, transpondedores, modems, codificación y disponibilidad | RF, redes, órbita |
| Comunicaciones ópticas | Enlaces láser/FSO, adquisición, apuntamiento y seguimiento | ADCS, óptica, redes |
| GNSS y PNT | Posicionamiento, navegación y tiempo | GNC, órbita, segmento terreno |
| Redes espaciales | Arquitectura, protocolos, encaminamiento, QoS y DTN | Telecom, segmento terreno |
| Segmento terreno | Estaciones, antenas, centros de control y redes | Telecom, operaciones |
| Operaciones | Contactos, telemetría, telecomando, planificación y anomalías | Todos |
| Fiabilidad y seguridad | FMEA/FMECA, FTA, disponibilidad, riesgos y protección | Todos |
| Simulación de sistemas | Integración temporal, co-simulación y escenarios | Todos |
| Verificación y validación | Pruebas, oráculos, incertidumbre y expediente de evidencia | Todos |

### 9.2.2 Modelo de sistema común

Debe existir un modelo de misión versionado con entidades tipadas y relaciones explícitas:

- Mission, MissionRequirement, MissionObjective, Constraint, TradeStudy.
- Spacecraft, LaunchVehicle, Stage, Payload, Bus, Subsystem, Component.
- CentralBody, ReferenceFrame, TimeScale, Orbit, Trajectory, Maneuver, GroundStation.
- PropulsionSystem, Thruster, Tank, Propellant, PowerSystem, Battery, SolarArray.
- ThermalNode, ThermalInterface, StructuralElement, Material, Mechanism.
- Antenna, RFChain, Transponder, Modem, Link, Channel, NetworkNode, GroundNetwork.
- Sensor, Actuator, AttitudeState, NavigationSolution, ControlLaw.
- Dataset, Ephemeris, WeatherData, SpectrumAllocation, GroundPass.
- SimulationScenario, Fault, Event, TelemetryPoint, Command, ContactPlan.
- RequirementVerification, TestCase, EvidenceRecord, ModelConfiguration, RunArtifact.

Cada entidad tendrá identificador estable, esquema versionado, unidades, procedencia, estado de madurez y relaciones. Los modelos no deben compartir datos mediante diccionarios sin tipado ni acoplarse directamente a widgets.

### 9.2.3 Integración y contratos

- Definir contratos de entrada/salida entre dominios y sus versiones.
- Usar un sistema de eventos de simulación con tiempo físico y orden determinista.
- Permitir ejecución por lotes, barridos paramétricos, Monte Carlo y escenarios temporales.
- Separar datos de configuración, datos de misión, datasets externos y resultados derivados.
- Añadir importadores/exportadores con validación de esquema y mensajes de error accionables.
- Evitar ciclos de dependencia entre dominios; las integraciones se hacen mediante contratos de aplicación o modelos compartidos mínimos.
- Registrar cada ejecución con configuración, semilla, commit/model version, datasets y digest de resultados.
- Permitir reemplazar un modelo por otro de mayor fidelidad sin cambiar los consumidores cuando el contrato físico sea compatible.

## 9.3 Ingeniería de misión y arquitectura de sistemas

### 9.3.1 Definición de misión

[NUEVO] Debe permitir especificar:

- Objetivo primario, objetivos secundarios, carga útil y productos de datos.
- Tipo de misión: observación terrestre, meteorología, ciencia planetaria, exploración, navegación, comunicaciones, retransmisión, demostración tecnológica, servicio en órbita o constelación.
- Destino, cuerpo central, órbita objetivo, vida útil, cobertura, revisita y disponibilidad.
- Requisitos de latencia, tasa de datos, volumen diario, continuidad y disponibilidad.
- Restricciones de masa, volumen, potencia, coste, calendario, lanzador y entorno.
- Restricciones regulatorias, espectrales, orbitales, de seguridad y mitigación de basura espacial.
- Fases de misión: lanzamiento, LEOP, commissioning, operaciones nominales, safe mode, mantenimiento, fin de vida y disposición.

Cada requisito tendrá ID, fuente, justificación, prioridad, unidad, umbral, método de verificación, responsable y enlaces a subsistemas. Debe soportar requisitos derivados y detección de contradicciones.

### 9.3.2 Estudios de arquitectura y trades

[NUEVO] Incluir comparadores cuantitativos de:

- Órbita, altitud, inclinación, excentricidad, plano, número de satélites y arquitectura de constelación.
- Satélite único frente a constelación, arquitectura distribuida y relés.
- Lanzador, rideshare, transferencia orbital y propulsión propia.
- RF frente a comunicaciones ópticas; bandas, polarización y redundancia.
- Arquitectura de antenas, transpondedores, procesamiento a bordo y regeneración.
- Arquitectura de potencia, batería, paneles, redundancia y modos de operación.
- Arquitectura térmica, materiales, radiadores, aislamiento y heaters.
- Segmento terreno propio, comercial, federado o distribuido.
- Coste de ciclo de vida, riesgo, complejidad, madurez tecnológica y margen.

Los trades deben presentar fronteras de Pareto, sensibilidad, incertidumbre, criterios ponderados configurables y justificación de pesos. No ocultar las alternativas descartadas.

### 9.3.3 Presupuesto de sistema

[NUEVO] Presupuestos integrados de masa, potencia, datos, memoria, procesamiento, térmico, enlace, combustible/propelente, Δv, coste y márgenes. Cada subsistema debe aportar consumos y reservas al presupuesto global. Debe haber control de masa seca/húmeda, masa de lanzamiento, crecimiento, incertidumbre y reserva de diseño.

## 9.4 Astrodinámica, entorno espacial y diseño orbital

La mecánica orbital existente se conserva y se amplía hasta cubrir el ciclo orbital de una misión, con varios cuerpos, marcos, escalas temporales y modelos de perturbación.

### 9.4.1 Marcos de referencia y tiempo

[NUEVO/AMPLIACIÓN] Catálogo formal y transformaciones de:

- Marcos inerciales y celestes: GCRF/ICRF, J2000, TEME y marcos de fecha.
- Marcos terrestres: ITRF y realizaciones compatibles; ECEF y topocéntrico local ENU/NED.
- Marcos orbitales: perifocal, LVLH/RTN/RSW, VNB y marcos de cuerpo.
- Marcos de instrumento, antena, carga útil y plataforma.
- UTC, TAI, TT, UT1, TDB y escalas necesarias para cada efeméride.
- Leap seconds, EOP, UT1-UTC, movimiento polar, precesión, nutación, aberración y tiempo de luz cuando proceda.
- Transformaciones de posición, velocidad y aceleración, incluyendo términos de rotación y derivadas.
- Conversión y propagación de covarianzas entre marcos.

No se permite mezclar TEME, GCRF, ITRF o J2000 sin transformación explícita y metadatos de época.

### 9.4.2 Modelos orbitales

[NUEVO/AMPLIACIÓN] Catálogo de modelos seleccionables por fidelidad:

1. Dos cuerpos y soluciones analíticas.
2. J2 secular y perturbación J2 completa.
3. Armónicos gravitatorios de grado y orden configurables.
4. Tercer cuerpo Sol/Luna y cuerpos planetarios.
5. Mareas terrestres y variaciones del campo gravitatorio cuando haya datos.
6. Arrastre atmosférico con densidad dependiente de posición, tiempo y actividad solar/geomagnética.
7. SRP con sombra cilíndrica y cónica, coeficientes de reflexión y área/masa.
8. Efectos relativistas cuando sean relevantes.
9. Propagación numérica adaptativa con control de error y eventos.
10. SGP4/SDP4 para TLE/OMM, con marco TEME y limitaciones claramente declaradas.
11. Efemérides planetarias de precisión mediante SPICE u otra fuente oficial, con kernel, versión y cobertura temporal.
12. Dinámica de tres cuerpos restringido (CR3BP), puntos de Lagrange, variedades invariantes y órbitas halo/Lissajous.
13. Dinámica de múltiples cuerpos, cónicas parcheadas y propagación de alta fidelidad.
14. Dinámica relativa de formación, rendezvous, proximidad y vuelo en formación.

Cada modelo debe exponer fuerzas activadas, constantes, fuente, tolerancias, integrador, paso, error estimado, conservación de invariantes y dominio de validez.

### 9.4.3 Diseño y análisis de órbitas

[NUEVO/AMPLIACIÓN] Herramientas para:

- LEO, VLEO, MEO, GEO, GSO, HEO, Molniya, Tundra, heliosíncrona, polar, ecuatorial y órbitas congeladas.
- Órbitas de transferencia, aparcamiento, escape, captura y órbitas de halo/Lissajous.
- Diseño de cobertura, revisita, tiempo de acceso, geometría de iluminación y eclipses.
- Órbitas de observación, barrido, repetición de traza y sincronía con estaciones.
- Diseño de constelaciones Walker y arquitecturas personalizadas; cobertura global, latitudinal y regional.
- Diseño de órbitas para navegación, telecomunicación, observación y relés.
- Análisis de estabilidad orbital, vida útil, decaimiento y mantenimiento.
- Diseño de órbita de cementerio y disposición al final de vida.

### 9.4.4 Maniobras, transferencia y navegación interplanetaria

[NUEVO/AMPLIACIÓN] Hohmann, bielíptica, cambio de plano, maniobras combinadas, impulsos tangenciales/radiales, rendezvous, phasing, reboost, station-keeping, escape, captura, asistencias gravitatorias, Lambert multi-revolución, optimización de fechas de salida y llegada, ventanas de lanzamiento, patched conics, porkchop plots, Δv total, tiempo de vuelo y márgenes.

Para misiones lunares y planetarias: transferencias Tierra-Luna, captura, inserción orbital, asistencia lunar, transferencias interplanetarias, aerocaptura/aerofrenado como modelos configurables, navegación óptica y navegación radiométrica. Los resultados deben distinguir solución aproximada, solución refinada y trayectoria validada.

### 9.4.5 Colisiones y sostenibilidad orbital

[NUEVO] Catálogo de objetos, conjunciones, distancia de máxima aproximación, Pc, covarianza relativa, screening, maniobra de evitación, consumo de Δv, impacto en misión y seguimiento de fragmentación. Debe incluir límites de validez de hipótesis gaussianas, linealización, distribución de errores y método de Pc. Añadir análisis de cumplimiento de criterios de mitigación y disposición, sin afirmar cumplimiento legal automático.

## 9.5 Lanzadores, ascenso y acceso al espacio

La capa actual de cohete, atmósfera estándar, Barrowman y pérdidas de lanzamiento será la base, no el límite.

### 9.5.1 Vehículo lanzador

[NUEVO] Modelado de etapas, motores, tanques, propelentes, estructura, carenado, adaptadores, aviónica, separación y cargas útiles múltiples. Presupuestos de masa, empuje, Isp, relación de masas, T/W, pérdidas, gravedad, arrastre, steering, rotación terrestre y rendimiento de inserción.

### 9.5.2 Aerodinámica y cargas de ascenso

[NUEVO/AMPLIACIÓN] Atmósfera dependiente de altitud, temperatura, presión, densidad, viento y condiciones; coeficientes aerodinámicos configurables; Mach, Reynolds, presión dinámica q, Max-Q, ángulo de ataque, cargas laterales, estabilidad estática, buffet, calefacción aerodinámica y cargas transitorias.

### 9.5.3 Guiado y trayectoria de lanzamiento

[NUEVO] Pitch program, gravity turn, guiado explícito e implícito, seguimiento de trayectoria, restricciones de carga, optimización de corte de motor, staging, inserción orbital y dispersión. Debe permitir comparar trayectoria nominal con dispersión Monte Carlo y fallos de motor o navegación.

### 9.5.4 Separación y despliegue

[NUEVO] Eventos de separación, velocidades relativas, rotación, dispersión, colisiones entre etapas/cargas, despliegue de paneles y antenas, dinámica de mecanismos y verificación de estados seguros.

### 9.5.5 Validación

Los modelos de lanzador deben diferenciar claramente cálculo de primer orden, análisis preliminar y análisis de cargas cualificado. No se deben generar recomendaciones operativas para un vehículo real sin validación externa.

## 9.6 Propulsión espacial

### 9.6.1 Propulsión química

[NUEVO/AMPLIACIÓN] Motores sólidos, líquidos y monopropelentes; ciclo de alimentación, presión de cámara, caudal, empuje, Isp, eficiencia, mezcla, propiedades termodinámicas, equilibrio químico, combustión, garganta, expansión, tobera, separación de flujo, erosión y transitorios. Incluir balances de masa y energía, arranque/parada y límites de operación.

### 9.6.2 Propulsión eléctrica

[NUEVO] Hall, ion, gridded ion, electrospray y conceptos eléctricos compatibles con el alcance del laboratorio. Modelos de empuje, Isp, potencia, eficiencia, caudal, vida, erosión, limitaciones de alimentación y consumo de propelente.

### 9.6.3 Propulsión avanzada

[NUEVO, prioridad posterior] Vela solar, propulsión térmica nuclear como modelo académico, propulsión nuclear eléctrica y conceptos avanzados; todos con etiquetas de madurez y supuestos. No convertir modelos conceptuales en diseños certificados.

### 9.6.4 Dimensionamiento y optimización

[NUEVO] Tsiolkovsky, presupuestos de Δv, masa de propelente, tanques, pressurización, ciclos, empuje continuo/bajo empuje, espirales, optimización de trayectorias y comparación de arquitecturas.

## 9.7 GNC, navegación, determinación y ADCS

### 9.7.1 Determinación orbital

[NUEVO/AMPLIACIÓN] Determinación desde rangos, ángulos, Doppler, GNSS, radiometría, navegación óptica y medidas combinadas. Métodos batch, mínimos cuadrados ponderados, filtros secuenciales, EKF/UKF, filtros de partículas cuando proceda, observabilidad, residuales, outliers y estimación de covarianza.

### 9.7.2 Navegación

[NUEVO] Soluciones de navegación a bordo y en tierra, fusión de sensores, IMU, star tracker, sun sensor, magnetómetro, GNSS, altímetro y cámaras. Errores de sesgo, deriva, ruido, alineación, sincronización y calibración.

### 9.7.3 Actitud

[NUEVO/AMPLIACIÓN] Representaciones Euler, DCM, cuaterniones y vectores; cinemática y dinámica rígida; ecuaciones de Euler; perturbaciones, torques externos y acoplamiento con órbita. Evitar singularidades y documentar convenciones de cuaterniones.

### 9.7.4 Sensores y actuadores

[NUEVO] Star trackers, sensores solares, magnetómetros, giróscopos, IMU, GNSS, ruedas de reacción, magnetopares, propulsores, CMG y mecanismos. Modelos de ruido, saturación, cuantización, latencia, límites, fallo y redundancia.

### 9.7.5 Control

[NUEVO] Control de detumbling, adquisición, apuntamiento, seguimiento, slew, desaturación, safe mode y control de formación. PID, LQR, control robusto y métodos avanzados con análisis de estabilidad, saturación, anti-windup, sensibilidad y márgenes. Debe incluir simulación de perturbaciones y fallos.

### 9.7.6 GNC integrado

[NUEVO] Integrar estimador, controlador, actuadores y dinámica en bucle cerrado; escenarios Monte Carlo, dispersión inicial, incertidumbre sensorial, fallos y análisis de cumplimiento de pointing, estabilidad y tiempo de adquisición.

## 9.8 Estructuras, materiales, mecanismos y dinámica

Las funciones estructurales/FEM ya incorporadas se reutilizan, pero se debe ampliar su cobertura y demostrar sus límites.

### 9.8.1 Estructuras

[NUEVO/AMPLIACIÓN] Barras, vigas, placas, shells, sólidos 2D/3D, uniones, tornillos, contactos, compuestos, paneles sándwich, estructuras desplegables y soportes de instrumentos. Análisis estático lineal/no lineal, pandeo, grandes desplazamientos, precarga, fatiga, fractura y tolerancias.

### 9.8.2 Dinámica estructural

[NUEVO] Modos propios, frecuencias naturales, formas modales, amortiguamiento, respuesta armónica, transitoria, aleatoria, shock, vibración sinusoidal, espectros PSD y análisis modal acoplado. Exportación de cargas y respuesta en interfaces.

### 9.8.3 Cargas ambientales

[NUEVO] Cargas de lanzamiento, acústica, vibración, choque, aceleración, presión, gradientes térmicos, vacío, micrometeoritos y residuos orbitales. Los espectros y perfiles de cualificación se tratarán como datos controlados con fuente y versión.

### 9.8.4 Materiales

[NUEVO] Propiedades dependientes de temperatura, anisotropía, conductividad, expansión, densidad, resistencia, fatiga, creep, radiación, degradación UV y compatibilidad con vacío. Catálogo con fuente y rango de validez.

### 9.8.5 Mecanismos

[NUEVO] Bisagras, actuadores, mecanismos de despliegue, retención/liberación, ruedas, engranajes, lubricación, holguras, vida de ciclos, atascos, tolerancias y análisis de fiabilidad.

## 9.9 Potencia eléctrica (EPS)

[NUEVO] Diseñar y simular el sistema eléctrico de extremo a extremo:

- Paneles solares: geometría, orientación, irradiancia, temperatura, degradación, eclipses, sombras, eficiencia y punto de máxima potencia.
- Baterías: química/modelo equivalente, capacidad, SOC/SOH, DoD, carga/descarga, tasa C, temperatura, envejecimiento y límites.
- Distribución: buses, reguladores, convertidores, cableado, pérdidas, protección, fusibles, interruptores y redundancia.
- Presupuesto de potencia por modo operativo y perfil temporal.
- Cargas críticas/no críticas, picos, duty cycle, shedding y recuperación.
- Balance de energía por órbita y misión, autonomía en eclipse y margen de fin de vida.
- Fallos de panel, batería, convertidor y distribución; degradación y escenarios de contingencia.
- Interfaz con carga útil, ADCS, térmico, telecom y operaciones.

Los resultados deben distinguir potencia generada, disponible, consumida, almacenada y margen, tanto instantáneo como acumulado por órbita.

## 9.10 Ingeniería térmica

[NUEVO/AMPLIACIÓN] Red térmica nodal y modelos de mayor fidelidad:

- Conducción 1D/2D/3D y contactos térmicos.
- Radiación entre superficies, factores de vista y entorno radiativo.
- Convección donde exista atmósfera; vacío como caso separado.
- Sol, albedo, infrarrojo terrestre, eclipse y variación orbital.
- Mantas MLI, coatings, radiadores, heat pipes, straps, heaters y aislamiento.
- Transitorios, ciclos térmicos, arranque y apagado.
- Acoplamiento termo-estructural y termo-eléctrico.
- Sensibilidad a propiedades y degradación.
- Control térmico pasivo/activo, límites de instrumentos, baterías y electrónica.

Debe poder comprobar conservación de energía, estabilidad temporal, independencia de malla/paso y comparación con soluciones analíticas.

## 9.11 Entorno espacial, radiación y supervivencia

[NUEVO] Modelar entorno y efectos sobre el vehículo:

- Cinturones de radiación, protones/electrones, eventos solares y rayos cósmicos.
- Dosis ionizante total, daño por desplazamiento y SEE como análisis de ingeniería.
- Blindaje y transporte simplificado de radiación con datos trazables.
- Carga electrostática, plasma, charging diferencial y descarga.
- Oxígeno atómico en LEO, UV, vacío, contaminación y outgassing.
- Micrometeoritos y debris: impacto, riesgo, blindaje y pérdida de función.
- Torques ambientales: gradiente gravitatorio, magnético, presión solar y aerodinámico.
- Efectos sobre sensores, paneles, óptica, antenas, baterías y electrónica.

Los modelos empíricos deben declarar época solar, órbita, actividad, espectro, incertidumbre y fuente del dataset.

## 9.12 Telecomunicaciones espaciales: cadena completa

Esta es un área central del laboratorio. No basta con calcular EIRP, FSPL y C/N0: el objetivo es diseñar y evaluar una arquitectura de comunicaciones completa desde la fuente de datos a bordo hasta el usuario final.

### 9.12.1 Arquitectura del sistema

[NUEVO/AMPLIACIÓN] Modelar:

- Fuente de información, sensores, compresión y almacenamiento.
- Procesamiento a bordo, encaminamiento y gestión de colas.
- Codificación de fuente y canal.
- Framing, sincronización, scrambling, interleaving y multiplexación.
- Modem, conversión IF/RF, osciladores y sintetizadores.
- Amplificadores, filtros, duplexores, diplexores, switches y guías.
- Antenas Tx/Rx, alimentadores, polarización, pointing y tracking.
- Canal espacial, atmosférico, ionosférico y terrestre.
- Receptor, LNA/LNB, downconverter, ADC y demodulador.
- Decodificación, corrección de errores, reensamblado y entrega a red.
- Segmento terreno, gateway, centro de operaciones y red de usuario.

Cada bloque debe tener parámetros, puertos, unidades, restricciones, pérdidas, ruido, no linealidad, latencia, potencia y temperatura. Los diagramas y resultados numéricos deben derivarse del mismo grafo de sistema.

### 9.12.2 Bandas y propagación RF

[NUEVO/AMPLIACIÓN] Catálogo configurable de bandas y frecuencias desde VHF/UHF hasta L, S, C, X, Ku, K, Ka, Q/V y bandas superiores según disponibilidad de modelos y regulación. Incluir:

- Longitud de onda, ancho de banda, polarización y asignación de canal.
- Pérdida en espacio libre, gases, lluvia, nubes, centelleo, ionosfera y scintillation.
- Retardo de grupo, dispersión, Faraday rotation y absorción.
- Pérdidas por radomo, radome wetting, alimentadores, conectores, guías y filtros.
- Desvanecimiento, shadowing, scintillation y modelos estadísticos.
- Disponibilidad anual, peor mes, margen de lluvia y diversidad.
- Propagación entre satélites, enlaces intersatélite y enlaces tierra-espacio.
- Sensibilidad a elevación, latitud, clima, altitud y polarización.

Los modelos UIT-R deben llevar recomendación, versión, método, tablas/datasets, unidades, interpolación y fecha. No incrustar datos normativos sin procedencia ni permitir extrapolación silenciosa fuera de tablas.

### 9.12.3 Antenas y sistemas de antena

[NUEVO/AMPLIACIÓN] Diseñar y analizar:

- Parabólicas, horn, arrays, phased arrays, reflectarrays, helicoidales, patch y antenas desplegables.
- Ganancia, directividad, eficiencia, apertura, beamwidth, sidelobes y cross-polarization.
- Patrones 2D/3D, lóbulos, nulls, taper y scan loss.
- Polarización lineal/circular, axial ratio, XPD y desalineación.
- Apuntamiento, jitter, error de actitud, deformación térmica y tolerancias.
- Array factor, steering, beamforming, grating lobes y calibración.
- Antenas multibanda y coexistencia.
- Antenas de estación terrestre y cobertura.

Visualizar patrón polar, mapa esférico, cortes E/H, cobertura, footprints y efecto de error de pointing.

### 9.12.4 RF front-end y electrónica de microondas

[NUEVO, coordinado con CIRCUITS_LAB] Consumir y ampliar contratos del laboratorio de circuitos sin duplicar motores:

- LNA, HPA, TWTA, SSPA, mezcladores, osciladores, PLL, filtros y convertidores.
- Ganancia, figura de ruido, IP2/IP3, P1dB, AM/AM, AM/PM, estabilidad y linealidad.
- Cascadas, Friis, intermodulación, spurious, phase noise y EVM.
- Pérdidas de inserción, adaptación, VSWR, return loss y parámetros S.
- Eficiencia de potencia, back-off, consumo, disipación y temperatura.
- Presupuesto de frecuencia y plan de conversión.
- EMC/EMI, aislamiento Tx/Rx y desensibilización.

### 9.12.5 Balance de enlace profesional

[NUEVO/AMPLIACIÓN] El link budget debe ser una cadena completa y bidireccional, con:

- Uplink, downlink, crosslink, feeder link y service link.
- PIRE/EIRP, G/T, FSPL, pérdidas atmosféricas, pointing, polarización y feeder.
- Temperatura de antena, sistema y receptor; cascadas de ruido.
- C/N, C/N0, Eb/N0, Es/N0, BER, FER, PER, throughput y margen.
- Interferencias co-canal, adyacentes, intermodulación y agregación de portadoras.
- Transpondedor transparente y regenerativo; onboard processing.
- HPA back-off, saturación, IMUX/OMUX, OBO, IBO y distorsión.
- Margen por degradación, envejecimiento, tolerancias, disponibilidad y fin de vida.
- Inversas de diseño: potencia, diámetro, tasa, ancho de banda, disponibilidad y codificación requeridos.
- Sensibilidad a frecuencia, elevación, lluvia, temperatura, pointing y distancia.
- Comparación con casos de referencia y cierre de presupuesto por bloques.

Debe existir presupuesto nominal, worst-case, best-case, end-of-life y probabilístico. La herramienta debe mostrar qué hipótesis domina el margen.

### 9.12.6 Modulación, codificación y waveform

[NUEVO/AMPLIACIÓN] Soportar mediante contratos de SIGNALS_LAB:

- BPSK, QPSK, OQPSK, 8PSK, 16/32APSK, QAM, FSK y variantes relevantes.
- Pulse shaping, roll-off, ancho ocupado, espectro, sincronización y portadora.
- BER/SER/FER, EVM, sensibilidad a fase/frecuencia, CFO y errores de reloj.
- FEC: convolucional, Reed-Solomon, BCH, LDPC, Turbo y códigos concatenados según alcance.
- Interleaving, puncturing, code rate, framing y sincronización.
- Modcod adaptativo ACM/VCM, umbrales, hysteresis y disponibilidad.
- Análisis de throughput útil frente a overhead, retransmisiones y pérdidas.
- Curvas BER/FER con oráculo y datos de referencia.

La codificación avanzada se implementará en colaboración con SignalsLab y no mediante duplicación de algoritmos.

### 9.12.7 Estándares y perfiles de sistema

[NUEVO] Perfiles configurables, versionados y no ambiguos para DVB-S2/S2X, DVB-RCS2, CCSDS, ECSS, enlaces de espacio profundo y otros sistemas pertinentes. El perfil debe declarar qué partes del estándar implementa, qué tablas utiliza y qué queda fuera. No etiquetar como «compatible» un sistema que solo reproduce un subconjunto.

### 9.12.8 Interferencia, coexistencia y espectro

[NUEVO] C/I, C/(N+I), interferencia de satélite adyacente, coordinación de frecuencias, PFD, EPFD, densidad espectral, emisiones fuera de banda, máscaras, polarización, intermodulación y compatibilidad entre sistemas. Incluir análisis de espectro compartido y restricciones regulatorias como datos trazables, no como asesoramiento legal.

### 9.12.9 Disponibilidad y resiliencia del enlace

[NUEVO] Disponibilidad por lluvia, fallo de estación, degradación de equipo, handover, diversidad de sitio, diversidad de frecuencia, redundancia de gateway, ACM, buffering y rutas alternativas. Calcular SLA teórico con distribución declarada y distinguir disponibilidad de enlace, servicio y red.

## 9.13 Comunicaciones ópticas y láser espacial

[NUEVO] Módulo de comunicaciones ópticas independiente pero integrado con telecom:

- Enlaces láser espacio-espacio, espacio-tierra y deep-space optical.
- Longitud de onda, potencia óptica, eficiencia, divergencia, apertura y pérdidas.
- Difracción, turbulencia atmosférica, scintillation, absorción, nubes y seeing.
- Sensibilidad del detector, APD/PIN, ruido shot/thermal y responsividad.
- Modulación OOK, PPM y formatos pertinentes; BER y tasa útil.
- Adquisición, apuntamiento y seguimiento (PAT), jitter y error angular.
- Beacon, adquisición inicial, tracking y handover.
- Presupuesto óptico, margen, probabilidad de outage y disponibilidad por clima.
- Comparación RF/óptico para tasa, potencia, masa, disponibilidad, coste y complejidad.

La herramienta debe visualizar el cono de divergencia, footprint del haz, error de apuntamiento y sensibilidad al entorno.

## 9.14 GNSS, PNT y navegación por satélite

[NUEVO] Módulo completo de sistemas globales de navegación:

- Constelaciones GPS, Galileo, GLONASS, BeiDou y sistemas regionales, con versiones de señales y datos.
- Efemérides, almanaques, relojes, tiempo de sistema, correcciones y procedencia.
- Pseudodistancia, fase portadora, Doppler, observables y modelos de medida.
- Geometría satélite-receptor, DOP, visibilidad, máscara de elevación y multipath.
- Errores ionosféricos, troposféricos, reloj, órbita, relatividad, antena y hardware.
- Solución SPP, DGNSS, RTK, PPP y variantes según disponibilidad de datos.
- Integración GNSS/INS y filtros de navegación.
- Integridad, RAIM, detección de fallos y límites de disponibilidad.
- Spoofing/jamming como análisis de resiliencia y detección, sin herramientas de interferencia ofensiva.
- Simulación de escenarios y generación de datos sintéticos etiquetados.

Debe distinguirse un receptor didáctico, un procesador de datos reales y un sistema de navegación cualificado.

## 9.15 Redes espaciales y servicios

[NUEVO] Pasar de la tabla de referencia actual a un entorno de arquitectura y simulación de redes:

- Topologías GEO, MEO, LEO, HEO, híbridas, multi-órbita y redes intersatelitales.
- Enlaces ISL ópticos y RF; conectividad variable y grafos temporales.
- Gateways, estaciones, terminales, nodos, usuarios y centros de datos.
- Routing, handover, movilidad, selección de gateway y balanceo de carga.
- IP, IPv6, TCP, UDP, QUIC y protocolos relevantes en redes con alto RTT.
- Delay/Disruption Tolerant Networking (DTN), Bundle Protocol y store-and-forward.
- QoS, prioridad, colas, shaping, scheduling, congestión y fairness.
- Throughput, goodput, latencia, jitter, pérdida, disponibilidad y resiliencia.
- Contact Graph Routing y planificación basada en ventanas de contacto.
- Capacidad de constelación, agregación de tráfico y dimensionamiento de gateways.
- Simulación de fallos, particiones de red, congestión y recuperación.

La simulación debe poder operar sobre un grafo de conectividad dependiente del tiempo, derivado de órbitas, antenas, visibilidad y capacidad de enlace.

## 9.16 Segmento terreno y estaciones

[NUEVO] El segmento terreno debe ser un dominio de primer nivel:

- Catálogo de estaciones con ubicación geodésica, altura, horizonte, máscara, antena y equipamiento.
- Antenas azimut/elevación, límites de slew, velocidad, aceleración y zonas prohibidas.
- Ventanas de contacto, visibilidad, elevación mínima, clima y disponibilidad.
- Presupuestos de enlace por estación, banda, polarización y configuración.
- Handover entre estaciones, diversidad geográfica y selección de gateway.
- Scheduling de contactos, conflictos de antena, prioridades y ventanas de mantenimiento.
- Capacidad de recepción, almacenamiento, transferencia y distribución de datos.
- Latencia end-to-end, retraso de propagación y tiempos de adquisición.
- Simulación de estaciones caídas, degradación meteorológica y enlaces alternativos.
- Vista geográfica de estaciones, satélites, footprints, rutas y contactos.

## 9.17 Operaciones de misión y segmento de vuelo

[NUEVO] Simulador operacional que conecte el modelo de misión con una línea temporal:

- Fases LEOP, commissioning, nominal, contingencia, safe mode y fin de vida.
- Planificador de actividades y restricciones de recursos.
- Planificación de contactos y sesiones de comunicación.
- Telemetría sintética y reproducción de secuencias.
- Telecomandos simulados con validación de esquema, límites, permisos y confirmación.
- Estados de subsistemas y modos de operación.
- Gestión de eventos, alarmas, anomalías y procedimientos.
- Reglas de seguridad, interlocks y acciones prohibidas.
- Registro temporal de operaciones y auditoría.
- Reproducción determinista de una misión o incidente.

**Límite de seguridad:** el modo normal será simulación y replay. Una futura conexión con hardware real debe ser un módulo separado, desactivado por defecto, con autorización explícita, control de acceso, validación de comandos, límites seguros, registro y confirmación humana. Ningún cálculo académico debe enviar telecomandos reales.

## 9.18 Fiabilidad, seguridad, riesgos y calidad de diseño

[NUEVO] Incluir herramientas de ingeniería de fiabilidad:

- FMEA/FMECA por componente y subsistema.
- Fault Tree Analysis y árboles de eventos.
- Modos de fallo, causas, efectos locales y sistémicos.
- Severidad, probabilidad, detectabilidad y criticidad.
- Redundancia fría/caliente, tolerancia a fallos y single points of failure.
- Disponibilidad, MTBF, MTTR, vida útil y degradación.
- Análisis de sensibilidad y presupuestos de riesgo.
- Fault injection en simulación: sensor bloqueado, actuador saturado, pérdida de estación, fallo de batería, pérdida de enlace, reset y datos corruptos.
- Safe mode, recuperación y degradación controlada.
- Ciberseguridad de sistemas espaciales: amenazas, superficie de ataque, autenticación, integridad, segmentación, gestión de claves como concepto, resiliencia y análisis defensivo.

No se debe afirmar que un análisis FMEA sustituye una revisión de seguridad ni que una métrica de riesgo garantiza ausencia de fallo.

## 9.19 Simulación integrada y gemelo digital

[NUEVO] El laboratorio debe poder ejecutar una misión integrada donde los subsistemas evolucionan en un mismo tiempo de simulación:

- Propagación orbital y entorno.
- Actitud, sensores, actuadores y control.
- Generación/consumo de potencia y estado de batería.
- Balance térmico.
- Estado de propulsión y consumo de propelente.
- Estructura y mecanismos cuando corresponda.
- Carga útil, generación y almacenamiento de datos.
- Antenas, pointing, enlaces RF/ópticos y disponibilidad.
- Segmento terreno, contactos y redes.
- Operaciones, eventos, anomalías y telemetría.

Requisitos del simulador:

1. Tiempo de simulación explícito, monotónico y con escalas declaradas.
2. Integradores y pasos configurables por subsistema.
3. Gestión de eventos y discontinuidades (separación, eclipse, encendido, contacto, fallo).
4. Co-simulación con sincronización y contratos de intercambio.
5. Control de estabilidad numérica y detección de divergencias.
6. Escenarios reproducibles, semillas, snapshots y replay.
7. Barridos, Monte Carlo, sensibilidad y análisis de incertidumbre.
8. Ejecución rápida por lotes y modo interactivo visual.
9. Resultados parciales guardados y recuperación tras interrupción.
10. Comparación de modelo nominal, modelo degradado y datos de referencia/medidos.

El término «gemelo digital» se reservará para un modelo vinculado a datos reales de un activo concreto y con actualización, sincronización y validación demostrables. Una simulación autónoma será un modelo digital o simulador, no un gemelo digital por marketing.

## 9.20 Datos, efemérides y procedencia

[NUEVO/AMPLIACIÓN] Crear una capa de datos científicos:

- Catálogos de cuerpos y constantes físicas.
- EOP, leap seconds, efemérides y kernels.
- TLE/OMM, catálogos orbitales y datos de conjunción.
- Modelos atmosféricos, ionosféricos, meteorológicos y solares.
- Mapas UIT-R y datasets de propagación.
- Propiedades de materiales y componentes.
- Curvas de antena, amplificadores, baterías y sensores.
- Datos GNSS y observables.
- Espectros, asignaciones y perfiles de estándares.
- Datos de estaciones y condiciones meteorológicas.

Cada dataset debe guardar autor/fuente, URL o identificador, versión, fecha de descarga, fecha de validez, licencia, checksum, unidades, sistema de referencia, resolución, interpolación, cobertura y limitaciones. Debe existir modo offline con paquetes de datos versionados y modo sin dataset que falle de forma explícita. No descargar ni actualizar datos de forma silenciosa durante una simulación reproducible.

## 9.21 Métodos numéricos, incertidumbre y análisis estadístico

[NUEVO/AMPLIACIÓN] Requisitos transversales:

- Integradores explícitos e implícitos, adaptativos y adecuados a sistemas rígidos cuando corresponda.
- Solvers de raíces, optimización, mínimos cuadrados y problemas restringidos.
- Control de error absoluto/relativo, tolerancias y condición numérica.
- Sensibilidad local/global, derivadas, Jacobianos y propagación de covarianza.
- Monte Carlo, Latin Hypercube y métodos de muestreo documentados.
- Análisis probabilístico de margen, disponibilidad, colisión y fiabilidad.
- Correlaciones y distribuciones no gaussianas cuando el modelo lo exija.
- Estimación de incertidumbre de parámetros, medidas y modelos.
- Comparación de paso temporal/malla y convergencia.
- Conservación de masa, energía, momento y otros invariantes pertinentes.
- Análisis de residuales, sesgo, dispersión y detección de outliers.

Toda salida debe distinguir: precisión aritmética, error numérico estimado, incertidumbre de entrada, incertidumbre de modelo y error de validación.

## 9.22 Verificación, validación y cualificación

La estrategia de pruebas será escalonada y con evidencia independiente.

### 9.22.1 Niveles

- **V0 — contrato:** tipos, unidades, dominios, errores y estados.
- **V1 — unitario:** casos analíticos y límites matemáticos.
- **V2 — propiedades:** invariantes físicos, simetrías, conservación y escalado.
- **V3 — oráculo independiente:** implementación o método de referencia distinto.
- **V4 — fuente publicada:** problema resuelto, norma o dataset con respuesta reproducible.
- **V5 — validación experimental:** comparación con medidas de laboratorio o datos observacionales.
- **V6 — integración:** subsistemas conectados, interfaces y casos end-to-end.
- **V7 — robustez:** Monte Carlo, tolerancias, fallos, límites y estrés.
- **V8 — rendimiento:** tiempo, memoria, escalabilidad y determinismo.
- **V9 — cualificación externa:** solo cuando exista proceso formal, autoridad y evidencia adecuados; nunca se presume.

### 9.22.2 Reglas

- No usar la misma implementación como motor y oráculo.
- No certificar una familia por tener muchos tests de un solo caso.
- No ocultar discrepancias mediante tolerancias amplias o xfail sin diagnóstico.
- Los datos de referencia deben tener fuente, versión, unidades y precisión.
- Las pruebas deben cubrir regímenes físicos, no solo valores típicos.
- Incluir casos degenerados, fronteras, discontinuidades y entradas mal condicionadas.
- Los gates deben indicar exactamente qué alcance cubren y qué no.
- CI debe ejecutarse en plataformas y versiones soportadas; los skips deben justificarse.
- Los resultados de CI se asocian al commit exacto.
- Los informes deben distinguir pruebas ejecutadas localmente, CI, oráculos y validación experimental.

### 9.22.3 Matriz mínima de cobertura por modelo

Cada modelo debe disponer de: caso nominal, mínimo, máximo, frontera de régimen, entrada inválida, singularidad, convergencia, sensibilidad, propiedad/invariante, segundo camino, caso publicado cuando exista y test de integración. Si un caso publicado no existe, la carencia se registra; no se inventa una fuente.

## 9.23 Experiencia de usuario y visualización científica

[NUEVO/AMPLIACIÓN] La UI debe hacer visible el sistema, no limitarse a formularios.

### 9.23.1 Espacios de trabajo

- Mission Workbench: misión, requisitos, arquitectura y trades.
- Orbit & Trajectory: órbitas, trayectorias, maniobras y constelaciones.
- Launch & Propulsion: lanzador, ascenso, motores y Δv.
- Spacecraft Designer: bus, subsistemas, masa y presupuesto.
- GNC/ADCS: actitud, navegación, sensores, actuadores y control.
- Structures & Thermal: FEM, cargas, modos y mapas térmicos.
- EPS: potencia, energía, paneles y baterías.
- RF & Antenna Studio: cadenas RF, patrones y presupuesto.
- Space Link Designer: uplink/downlink, transpondedor, modcod y disponibilidad.
- Optical Communications: enlace láser, PAT y presupuesto óptico.
- GNSS/PNT: constelación, observables y solución.
- Network & Ground Segment: topología, estaciones, contactos y tráfico.
- Mission Operations: timeline, telemetría, eventos y fallos.
- Simulation Lab: escenarios, ejecución, gráficas, comparación y replay.
- Verification Center: requisitos, tests, oráculos, evidencia y gates.

### 9.23.2 Visualizaciones requeridas

- Globo 3D con Tierra, Luna, planetas, estaciones, órbitas y constelaciones.
- Trayectorias 3D con marcos y épocas seleccionables.
- Ground tracks, cobertura, revisita, eclipses y ventanas de contacto.
- Porkchop plots, Δv maps, sensibilidad y fronteras de Pareto.
- Diagramas de fuerzas, actitud, dinámica y control.
- CAD conceptual de vehículo y despliegues; no sustituye CAD/CAE profesional.
- FEM: malla, deformación, tensiones, modos y convergencia.
- Mapas térmicos, nodos y evolución temporal.
- Presupuestos de masa, potencia y Δv.
- Diagramas RF end-to-end, espectros, patrones, constelaciones y waterfall.
- Mapas de cobertura RF/óptica y zonas de disponibilidad.
- Topología de red y grafo temporal de contactos.
- Timeline de operaciones, eventos y telemetría.
- Comparador de escenarios y diferencias entre modelos.

Cada gráfica debe tener ejes, unidades, leyenda, escala, fuente de datos y exportación. La visualización nunca será el origen de la verdad numérica: renderiza el modelo y los resultados del dominio.

### 9.23.3 Interacción y productividad

- Plantillas de misión y configuraciones reutilizables.
- Guardado de escenarios, duplicación y comparación.
- Historial persistente de ejecuciones, no solo memoria de sesión.
- Undo/redo donde la edición sea destructiva.
- Parámetros agrupados, búsqueda, presets y validación inmediata.
- Vistas sincronizadas y selección de objetos.
- Panel de hipótesis, alertas, trazabilidad y procedencia.
- Exportación de informes y paquetes reproducibles.
- Accesibilidad completa, teclado, lector de pantalla y escalado.
- Rendimiento para datasets grandes y simulaciones largas.
- Diseño visual coherente con la maqueta y arquitectura de producto de AcademicCore; la maqueta no debe limitar el alcance científico.

## 9.24 Laboratorio académico, ejercicios e informes

[NUEVO/AMPLIACIÓN] Cada dominio debe ofrecer cuatro modos:

1. **Aprender:** explicación física, ecuaciones, unidades, hipótesis y ejemplos.
2. **Resolver:** enunciado, datos, método, desarrollo y corrección paso a paso.
3. **Diseñar:** requisitos, restricciones, iteración, trade-offs y márgenes.
4. **Experimentar:** configuración, simulación, medición, incertidumbre, comparación y conclusión.

El corrector debe distinguir error conceptual, hipótesis inválida, modelo inadecuado, unidad incorrecta, procedimiento incorrecto, error algebraico, error numérico, redondeo, interpretación incorrecta y conclusión no sustentada.

Los informes deben poder generar:

- Resumen ejecutivo y objetivo.
- Requisitos y criterios de aceptación.
- Configuración de misión y modelo.
- Hipótesis, convenciones, datos y procedencia.
- Ecuaciones y métodos usados.
- Resultados con unidades, márgenes e incertidumbre.
- Gráficas y diagramas.
- Verificación independiente y discrepancias.
- Limitaciones, riesgos y conclusiones.
- Versiones de software, datasets, semillas y digest reproducible.
- Matriz requisito → método de verificación → evidencia.

Formatos objetivo: PDF, HTML, Markdown, CSV, JSON y formatos científicos interoperables cuando proceda.

## 9.25 Interoperabilidad y formatos

[NUEVO] Importación/exportación con validación y mapeo explícito de:

- CCSDS OEM, OPM, OMM, TDM y formatos de navegación compatibles.
- TLE y formatos orbitales soportados, indicando el modelo de propagación asociado.
- SPICE kernels y efemérides externas con control de versión.
- CSV/JSON con esquema y unidades.
- HDF5/NetCDF para datasets científicos cuando aporte valor.
- FITS para datos astronómicos cuando corresponda.
- STEP/mesh y formatos de intercambio estructural mediante adaptadores, no como motor CAD propio.
- S-parameters y touchstone mediante integración con RF/Circuits.
- IQ samples, espectros y trazas de señal mediante SignalsLab.
- Telemetría y logs con timestamp, unidad, calidad y procedencia.

No aceptar un fichero solo porque se pueda parsear: validar marco, época, unidad, integridad y semántica.

## 9.26 Requisitos no funcionales y calidad de producto

[NUEVO] El laboratorio debe cumplir:

- Arquitectura modular con dependencias dirigidas y contratos versionados.
- Motores de dominio independientes de Qt, UI, almacenamiento y red.
- Determinismo donde sea físicamente posible; nondeterminismo explícito donde no lo sea.
- Persistencia transaccional, migraciones y recuperación de escenarios.
- Gestión de memoria y ejecución cancelable para simulaciones largas.
- Ejecución en segundo plano con progreso, cancelación y checkpoints.
- Diagnóstico de convergencia y errores accionable.
- Logging estructurado, observabilidad y trazas de ejecución.
- Seguridad de importación de datos y archivos; no ejecutar contenido importado.
- Instalación y actualización controladas, sin descargas ocultas.
- Compatibilidad Windows como objetivo principal y portabilidad donde sea viable.
- Pruebas de rendimiento y escalabilidad con datasets representativos.
- Documentación sincronizada con contratos, código y gates.
- Versionado semántico de motores y esquemas; migraciones explícitas.
- Ninguna dependencia de servicios de IA de pago, claves API o red para el cálculo científico central. La IA, si se incorpora, será opcional, no autoritativa y nunca reemplazará los motores deterministas.

## 9.27 Fronteras con otros laboratorios de AcademicCore

- **MathLab:** álgebra, cálculo, métodos numéricos generales, optimización, estadística y unidades. AerospaceLab consume contratos; no duplica el motor matemático.
- **CircuitsLab:** circuitos RF, electrónica analógica/digital, adaptación, redes, filtros, amplificadores y componentes. AerospaceLab integra sus modelos mediante contratos.
- **SignalsLab:** formas de onda, modulación, espectros, filtros, codificación y procesamiento de señal. AerospaceLab consume sus motores para la capa física y telecom.
- **DigitalLab:** lógica, FPGA, HDL y diseño digital. AerospaceLab puede modelar aviónica y procesamiento digital a nivel de sistema, pero no duplicar el flujo de diseño digital.
- **AerospaceLab:** integra los subsistemas físicos y de misión, conserva modelos propios cuando sean específicos del dominio y coordina las interfaces de los demás laboratorios.

Toda frontera debe especificar propietario del motor, esquema de datos, unidades, errores, tests de contrato y dirección de dependencia.

## 9.28 Priorización de construcción

La amplitud final no significa implementar todo a la vez. Se establecen oleadas que evitan seguir añadiendo solvers aislados sin integración.

### Oleada 0 — Reconciliación y cimientos

- Consolidar esta especificación como fuente maestra.
- Reconciliar catálogo de cobertura, estado/limitaciones, matrices A-01…A-07, F16, código y UI.
- Corregir recuentos, docstrings obsoletos y estados contradictorios.
- Definir arquitectura de misión, modelo de sistema, marcos/tiempo, unidades, procedencia y contratos.
- Definir estrategia de validación y gates por dominio.
- Cerrar deuda de CI y documentar el estado exacto por commit.

**Salida:** mapa verificable de requisitos y capacidades; ninguna funcionalidad nueva se declara completa por documentación.

### Oleada 1 — Convertir los motores existentes en producto

- Integrar orbital, SGP4, transferencias, Tierra/visibilidad, satcom, diagramas, estructuras, FEM, MoC, propulsión y solvers avanzados.
- Exponer los motores existentes que aún no tienen UI.
- Completar E0, ejercicios, historial persistente, informes y visualización.
- Completar gates y validación de A-01…A-07.
- Crear Mission Workbench inicial y modelo común de misión.

**Salida:** capacidades actuales accesibles, trazables y con límites honestos.

### Oleada 2 — Diseño integrado de satélite y misión

- Arquitectura de misión, requisitos, trades y presupuestos.
- GNC/ADCS y determinación orbital.
- EPS y térmico integrados.
- Propulsión química/eléctrica y maniobras.
- Estructuras dinámicas, materiales y mecanismos.
- Modelos de entorno espacial y fiabilidad.

**Salida:** diseño preliminar coherente de una nave y sus subsistemas, con escenarios y márgenes.

### Oleada 3 — Telecomunicaciones espaciales profesionales

- Cadena RF end-to-end y transpondedor regenerativo.
- Antenas avanzadas, interferencia, espectro y disponibilidad.
- Modcod, FEC y perfiles de estándares con alcance documentado.
- Segmento terreno, estaciones, contactos y planificación.
- Redes LEO/MEO/GEO, ISL, DTN y QoS.
- Comunicaciones ópticas y PAT.
- GNSS/PNT y navegación integrada.

**Salida:** diseño y simulación de servicio de telecomunicación completo, no solo presupuesto de enlace.

### Oleada 4 — Lanzamiento, exploración y dinámica avanzada

- Lanzadores y ascenso de mayor fidelidad.
- CR3BP, Lagrange, órbitas halo y misiones lunares.
- Transferencias interplanetarias, optimización y navegación.
- Propulsión eléctrica y trayectorias de bajo empuje.
- Conjunciones, evitación y fin de vida.

**Salida:** análisis de misión desde lanzamiento hasta destino y disposición.

### Oleada 5 — Simulación integrada y operaciones

- Co-simulación de todos los subsistemas.
- Operaciones, telemetría, telecomando simulado y anomalías.
- Monte Carlo de misión y análisis de disponibilidad.
- Fault injection y recuperación.
- Replay y expediente de evidencia.

**Salida:** misión virtual completa reproducible.

### Oleada 6 — Fidelidad avanzada y validación experimental

- Modelos de alta fidelidad donde aporten valor.
- Datos observacionales y de laboratorio.
- Comparación con herramientas y fuentes independientes.
- Calibración, incertidumbre y validación experimental.
- Benchmarks de rendimiento y escalabilidad.

**Salida:** capacidades científicas validadas dentro de un alcance explícito y defendible.

## 9.29 Criterios de aceptación global

AerospaceLab no se considerará completo por tener una cantidad determinada de módulos, solvers o tests. Se considerará completo por demostrar trazabilidad y cobertura de requisitos.

La aceptación global exige:

1. Cada requisito de esta especificación tiene ID estable, prioridad, estado, responsable lógico y evidencia.
2. Cada dominio tiene motor, contratos, servicios, UI, visualizaciones, ejercicios y documentación cuando aplique.
3. Cada motor declara hipótesis, ecuaciones, unidades, marco, época, rango válido, datos y limitaciones.
4. Cada modelo crítico dispone de validación independiente adecuada a su riesgo.
5. Los sistemas integrados conservan coherencia dimensional, temporal, energética y de masa.
6. Los resultados son reproducibles y exportables.
7. Los escenarios nominales, degradados y de fallo están cubiertos.
8. Los presupuestos de masa, potencia, térmico, Δv, datos y enlace se conectan entre sí.
9. El sistema puede recorrer una misión representativa de extremo a extremo.
10. La interfaz permite comprender y revisar el cálculo sin consultar internamente el código.
11. Los gates se ejecutan en CI sobre el commit que se declara validado.
12. Las limitaciones y capacidades no verificadas permanecen visibles.
13. La documentación, inventario, UI y código no se contradicen.
14. No se declara certificación externa sin un proceso formal y evidencia de una autoridad competente.

### 9.29.1 Misiones de referencia obligatorias

Se crearán escenarios de referencia que ejerciten el sistema completo, no solo funciones aisladas:

- **M-01 — CubeSat LEO de observación:** lanzamiento, inserción, órbita, ADCS, EPS, térmico, carga útil, downlink RF, estación y planificación de contactos.
- **M-02 — Satélite GEO de telecomunicaciones:** órbita GEO, bus, paneles, batería, control de actitud, antenas, transpondedor, uplink/downlink, interferencia, disponibilidad, gateway y tráfico.
- **M-03 — Constelación LEO de banda ancha:** diseño Walker, cobertura, ISL, handover, routing, gateway, capacidad, latencia, disponibilidad y congestión.
- **M-04 — Misión lunar:** lanzamiento, transferencia, navegación, correcciones, captura/inserción, comunicaciones de espacio profundo y planificación de contactos.
- **M-05 — Sonda interplanetaria:** ventanas, Lambert, asistencias, propulsión, navegación, enlace deep-space, térmico y energía.
- **M-06 — Enlace óptico intersatelital:** geometría, pointing, PAT, presupuesto óptico, turbulencia si aplica, adquisición y disponibilidad.
- **M-07 — Análisis de conjunción:** propagación, covarianzas, Pc, maniobra de evitación, coste de Δv y evaluación posterior.
- **M-08 — Fallo de subsistema:** pérdida de sensor/actuador, degradación de potencia o pérdida de enlace, detección, safe mode, recuperación y replay.

Cada misión tendrá requisitos, configuración, resultados esperados, datasets, tolerancias, tests, visualizaciones y un informe reproducible.

## 9.30 Registro inicial de requisitos de ampliación

Los siguientes identificadores son nuevos y deben mantenerse estables. Son requisitos de especificación, no funcionalidades implementadas.

| ID | Requisito | Prioridad |
|---|---|---|
| AE-SYS-001 | Modelo común de misión, entidades, relaciones y esquemas versionados | P0 |
| AE-SYS-002 | Gestión de requisitos y trazabilidad requisito-evidencia | P0 |
| AE-SYS-003 | Presupuestos integrados de masa, potencia, datos, térmico, Δv y enlace | P0 |
| AE-SYS-004 | Procedencia y versionado de datasets, modelos y ejecuciones | P0 |
| AE-ORB-001 | Marcos y escalas temporales rigurosos con transformaciones completas | P0 |
| AE-ORB-002 | Propagación multi-fuerza y efemérides configurables | P1 |
| AE-ORB-003 | CR3BP, Lagrange y dinámica de múltiples cuerpos | P2 |
| AE-ORB-004 | Determinación orbital multimodal y filtros secuenciales | P1 |
| AE-ORB-005 | Conjunciones, Pc y evitación de colisiones | P1 |
| AE-LCH-001 | Modelo de lanzador multietapa y staging | P1 |
| AE-LCH-002 | Ascenso, aerodinámica, Max-Q, cargas y dispersión | P1 |
| AE-PRO-001 | Propulsión química completa y balances de motor | P1 |
| AE-PRO-002 | Propulsión eléctrica y bajo empuje | P2 |
| AE-GNC-001 | Dinámica de actitud y marcos de cuerpo | P1 |
| AE-GNC-002 | Sensores, actuadores, estimación y control en bucle cerrado | P1 |
| AE-STR-001 | Dinámica estructural, modos, vibración y cargas | P1 |
| AE-STR-002 | Materiales, mecanismos, uniones y despliegues | P2 |
| AE-EPS-001 | EPS integrado con paneles, baterías, distribución y perfiles | P1 |
| AE-THM-001 | Red térmica orbital y control térmico | P1 |
| AE-ENV-001 | Radiación, plasma, charging, UV, AO y entorno | P2 |
| AE-TEL-001 | Cadena de telecom end-to-end desde fuente a red | P0 |
| AE-TEL-002 | RF front-end, antenas, patrones y no linealidades | P1 |
| AE-TEL-003 | Modulación, FEC, modcod y perfiles normativos versionados | P1 |
| AE-TEL-004 | Interferencia, espectro, disponibilidad y resiliencia | P1 |
| AE-OPT-001 | Comunicaciones ópticas y PAT | P2 |
| AE-GNSS-001 | Procesamiento GNSS/PNT y fusión GNSS/INS | P2 |
| AE-NET-001 | Redes multi-órbita, ISL, routing, DTN y QoS | P1 |
| AE-GND-001 | Segmento terreno, estaciones, contactos y scheduling | P1 |
| AE-OPS-001 | Timeline, telemetría, telecomando simulado y anomalías | P1 |
| AE-REL-001 | FMEA/FMECA, FTA, disponibilidad y fault injection | P1 |
| AE-SIM-001 | Co-simulación determinista de subsistemas | P1 |
| AE-SIM-002 | Monte Carlo, sensibilidad, incertidumbre y replay | P1 |
| AE-VV-001 | Gates por dominio, oráculos independientes y validación experimental | P0 |
| AE-UI-001 | Workbench de misión y visualización 3D integrada | P1 |
| AE-REP-001 | Informes técnicos reproducibles con matriz de evidencia | P1 |

Prioridades: P0 = cimientos sin los que no puede afirmarse integración; P1 = núcleo del laboratorio profesional; P2 = capacidades avanzadas que dependen de datos, modelos o infraestructura adicional.

## 9.31 Regla de actualización documental

A partir de esta ampliación:

- Todo requisito nuevo se registra en §9.30 y en el catálogo maestro de cobertura.
- Cada requisito se vincula a uno o varios bloques, modelos, rutas UI, tests y evidencias.
- Cuando se implemente, se actualizarán simultáneamente estado, limitaciones, matriz de cobertura, documentación de arquitectura y changelog.
- Un requisito no pasa a IMPLEMENTADO por existir una función homónima: debe cumplir el contrato completo y sus criterios de aceptación.
- Un requisito no pasa a VALIDADO por tener tests internos únicamente.
- Un requisito no pasa a CERTIFICADO por una comparación parcial o por una fuente secundaria.
- Las capacidades existentes no se reescriben si ya cumplen el contrato; se integran, exponen y validan.
- Las funciones de alto riesgo o alta fidelidad tendrán revisión técnica específica.
- Los cambios de modelo físico, constantes, datasets o convenciones incrementan la versión de modelo y generan evidencia de regresión.

**Resultado esperado:** AerospaceLab será un laboratorio integrado para aprender, diseñar, analizar y simular misiones aeroespaciales y sistemas de telecomunicación espacial de principio a fin. La ambición es amplia; la credibilidad se obtendrá requisito a requisito, con modelos explícitos, verificación independiente, datos trazables y límites declarados.


## 9.32 Cobertura planetaria, multi-cuerpo y exploración del espacio

Esta sección convierte la cobertura «más allá de la órbita terrestre» en un requisito explícito. **La Tierra no será el cuerpo central obligatorio ni el sistema de referencia predeterminado del laboratorio.** El usuario podrá definir el cuerpo central, el sistema de cuerpos, el origen, el marco, la época, las escalas de tiempo y el modelo gravitatorio de cada escenario.

### 9.32.1 Catálogo de destinos y sistemas

El catálogo de cuerpos debe ser extensible y distinguir datos medidos, estimados, derivados y supuestos. Como mínimo debe contemplar:

- **Sol y entorno heliocéntrico:** órbitas heliocéntricas, dinámica solar, viento solar, radiación, heliosfera y misiones de observación solar.
- **Planetas terrestres:** Mercurio, Venus, Tierra y Marte; sus lunas cuando proceda, atmósferas, superficies, campos gravitatorios y entornos locales.
- **Gigantes gaseosos y helados:** Júpiter, Saturno, Urano y Neptuno; sistemas de anillos, magnetosferas y lunas.
- **Planetas enanos y objetos transneptunianos:** Plutón, Ceres, Eris, Haumea, Makemake y otros objetos catalogados; órbitas heliocéntricas y encuentros.
- **Lunas y sistemas naturales:** Luna, Fobos, Deimos, Ío, Europa, Ganímedes, Calisto, Titán, Encélado, Tritón y cualquier otro cuerpo con datos disponibles.
- **Cuerpos menores:** asteroides, objetos cercanos a la Tierra, troyanos, cometas, objetos del cinturón de Kuiper y objetos interestelares.
- **Sistemas complejos:** cuerpos binarios, dobles, irregulares, cuerpos con rotación no principal y sistemas con varios satélites.
- **Entorno interplanetario e interestelar:** trayectorias heliocéntricas de escape, precursores interestelares y navegación fuera de la heliosfera. Los modelos deberán declarar dónde termina la validez de las aproximaciones del sistema solar.

El catálogo no se limitará a una lista cerrada de nombres: permitirá importar, crear y versionar cuerpos y sistemas personalizados, incluidos cuerpos ficticios para ejercicios. Cada ficha incluirá, según disponibilidad, GM, masa, radio, forma, armónicos gravitatorios, orientación y rotación, efemérides, atmósfera, campo magnético, topografía, incertidumbre, fuente, época de validez y calidad del dato.

### 9.32.2 Dinámica y marcos de referencia

Se especifican capacidades para:

- Marcos heliocéntricos, planetocéntricos, selenocéntricos, barycéntricos, topocéntricos, body-fixed e inerciales; transformaciones declaradas y trazables.
- Propagación de dos cuerpos, cónicas parcheadas, N-body, problema restringido de tres cuerpos (CR3BP), formulaciones elípticas cuando proceda y modelos multi-cuerpo de mayor fidelidad.
- Efemérides planetarias y lunares, kernels SPICE y sus metadatos; selección explícita de kernel, cobertura temporal, marco y versión.
- Puntos de Lagrange, órbitas halo, Lissajous y Lyapunov, variedades invariantes, transferencias de baja energía y diseño de trayectorias multi-cuerpo.
- Perturbaciones por armónicos, terceros cuerpos, presión de radiación solar, arrastre atmosférico, mareas cuando el modelo lo permita y fuerzas no gravitatorias.
- Sistemas binarios y cuerpos irregulares, con modelos gravitatorios poliédricos o armónicos adecuados a la disponibilidad de datos.
- Encuentros, flybys, asistencias gravitatorias, resonancias, capturas, escapes, inserciones, cambios de plano y transferencias entre regiones del sistema solar.
- Propagación de covarianzas, incertidumbre de efemérides y dispersión de trayectorias; no se presentará una trayectoria nominal como predicción exacta.

Cada cálculo declarará el modelo de fuerzas, integrador, tolerancias, paso, condiciones iniciales, época, marcos, constantes y procedencia de datos. Se permitirá comparar dos modelos sobre el mismo escenario.

### 9.32.3 Atmósferas, entrada, descenso y aterrizaje

Para los cuerpos que dispongan de datos adecuados, se especificarán modelos de atmósfera y perfiles verticales, composición, densidad, presión, temperatura, viento e incertidumbre. Se cubrirán:

- Entrada atmosférica, aerocaptura y aerofrenado.
- Calentamiento y cargas aerodinámicas mediante modelos con hipótesis y límites visibles.
- Despliegue y dinámica de paracaídas cuando aplique.
- Descenso propulsado, guiado terminal y selección de lugar de aterrizaje.
- Escudos térmicos, aeroshell y geometría de vehículo a nivel de modelo de ingeniería.
- Sensibilidad a dispersión de navegación, atmósfera, masa, aerodinámica y condiciones iniciales.

No se extrapolarán modelos terrestres a otros planetas sin justificación. Cuando no exista un modelo validado para un cuerpo, el resultado se marcará como estimación, modelo de baja fidelidad o no soportado.

### 9.32.4 Superficie, movilidad y retorno de muestras

Se incluirá el ciclo de misión de superficie:

- Descenso, aterrizaje, estabilización y despliegue.
- Operación de landers, rovers, plataformas fijas, saltadores y vehículos de movilidad.
- Terreno, pendientes, obstáculos, regolito, gravedad local, tracción y movilidad con fidelidad proporcional a los datos.
- Iluminación, sombras, ciclos día/noche, eclipses, temperatura y ventanas de energía.
- Comunicaciones desde superficie, horizonte local, ocultaciones, relieves y ventanas de contacto.
- Selección de lugares, zonas seguras, restricciones de pendiente y mapas de riesgo.
- Muestreo, almacenamiento, transferencia de muestras, ascenso desde superficie y retorno a órbita o a la Tierra.
- Operaciones coordinadas entre orbitador, lander, rover y satélite relay.

Los mapas de terreno y las mallas tendrán resolución y sistema de coordenadas declarados. La visualización no debe ocultar incertidumbre ni convertir un DEM de baja resolución en una falsa representación de precisión.

### 9.32.5 Entorno espacial y heliogeofísica

El laboratorio cubrirá, según disponibilidad de modelos y datos, radiación solar y cósmica, cinturones de radiación, partículas energéticas, viento solar, plasma, magnetosferas, ionosferas, polvo interplanetario, micrometeoritos, radiación UV, charging y erosión por oxígeno atómico. Se permitirá estudiar el entorno local de cada cuerpo y la evolución a lo largo de una trayectoria.

### 9.32.6 Telecomunicaciones interplanetarias y espacio profundo

Los enlaces no estarán limitados a satélite-Tierra. Se modelarán enlaces entre nave y Tierra, nave y orbitador, superficie y relay, nave y nave, ISL y redes distribuidas:

- Retardo de propagación y tiempo de luz de ida y vuelta dependiente de la geometría y la época.
- Doppler, range, range-rate y observables radiométricos de una o dos vías.
- Ocultación por el Sol, planetas, lunas y relieve; conjunción solar y ventanas de visibilidad.
- Pérdidas de espacio libre, apuntamiento, patrón de antena, polarización, ruido, potencia, codificación, tasa y disponibilidad.
- Enlaces RF y ópticos, adquisición y seguimiento, PAT, turbulencia atmosférica en terminales terrestres ópticos y restricciones de apuntamiento.
- Redes de estaciones, scheduling, handover, diversidad geográfica, relay orbital y store-and-forward.
- Contactos discontinuos, interrupciones, DTN, latencia extrema, colas, prioridad, QoS y resiliencia.

Los diagramas de enlace mostrarán explícitamente cada tramo, nodo, relay, sentido, frecuencia, potencia, tasa y presupuesto. El cálculo de retardo no podrá usar una distancia instantánea como si fuese constante durante todo el intercambio cuando el modelo seleccionado requiera tiempo de luz iterativo.

### 9.32.7 Navegación autónoma y arquitecturas de misión

Se incluirán navegación radiométrica, óptica, por landmarks, navegación relativa, navegación basada en imágenes, navegación relativa al terreno, estimación de posición en superficie y fusión de sensores. Las arquitecturas de referencia incluirán flyby, orbitador, lander, rover, impactador, relay, observatorio, formación, constelación, sample return y precursor interestelar.

### 9.32.8 Protección planetaria y ciclo de vida

La ingeniería de misión registrará requisitos y restricciones de protección planetaria, contaminación directa e inversa, disposición final, órbitas cementerio, impacto controlado cuando corresponda, pasivación y gestión de residuos. El laboratorio ayudará a documentar cumplimiento y evidencias; no emitirá una certificación normativa automática.

### 9.32.9 Misiones de referencia adicionales

Se añaden escenarios de validación y aprendizaje para: Mercurio, Venus, Marte, sistema joviano, sistema saturniano, Urano y Neptuno, Plutón y TNO, asteroide cercano, rendezvous con cometa, aterrizaje lunar, exploración de luna helada, retorno de muestras, observación solar y precursor interestelar. Cada misión tendrá geometría, datos, modelos, requisitos, métricas, visualizaciones y límites de fidelidad propios.

### 9.32.10 Niveles de fidelidad y honestidad científica

No se exige que todos los cuerpos tengan el mismo detalle desde la primera versión. Se definen niveles:

- **F0 — conceptual:** geometría esquemática, datos hipotéticos y cálculos de orden de magnitud.
- **F1 — analítico:** modelos cerrados y aproximaciones documentadas.
- **F2 — numérico:** integración numérica, datos de entrada versionados y análisis de sensibilidad.
- **F3 — efemérides/datos:** modelos conectados a efemérides, kernels, topografía o datasets externos trazables.
- **F4 — validado:** comparación independiente contra referencias, soluciones publicadas o datos observacionales con tolerancias.
- **F5 — alta fidelidad específica:** modelos especializados, incertidumbre cuantificada y revisión técnica del dominio.

La interfaz mostrará el nivel alcanzado por cada resultado. Nunca se inferirá F4/F5 por el mero hecho de disponer de una gráfica 3D atractiva.

## 9.33 Sistema visual y de visualización científica obligatorio

**La visualización es una capacidad central de AerospaceLab y un requisito funcional de cada área**, no una capa decorativa que se pueda posponer indefinidamente. El laboratorio debe permitir comprender la geometría, evolución temporal, distribución espacial, comportamiento físico, incertidumbre y relación entre subsistemas sin obligar al usuario a interpretar estructuras de datos internas.

### 9.33.1 Principios visuales generales

- Toda magnitud relevante tendrá una representación adecuada: curva temporal, mapa, diagrama, vector, sección, superficie, animación o tabla, según el fenómeno.
- Cada visualización indicará título, magnitud, unidades, ejes, marco de referencia, época, escala, leyenda, condiciones del escenario y procedencia de datos cuando aplique.
- Los gráficos distinguirán datos medidos, resultados calculados, referencias, aproximaciones y bandas de incertidumbre.
- No se usarán escalas, proyecciones, interpolaciones ni colores que induzcan a conclusiones incorrectas. Las escalas logarítmicas y normalizaciones se indicarán de forma explícita.
- El usuario podrá inspeccionar valores exactos, coordenadas y metadatos; la gráfica nunca será la única forma de acceder a un resultado numérico.
- Se mantendrá consistencia entre unidades, colores semánticos, símbolos, nombres de ejes y convenciones de cada dominio.
- Las vistas 2D y 3D compartirán el mismo estado de simulación y configuración. Seleccionar un objeto en una vista resaltará su correspondencia en las demás.
- Toda vista será reproducible a partir de la configuración y datos guardados; no dependerá de un estado visual efímero.
- Se ofrecerán vistas ligeras para equipos modestos y modos de alta calidad cuando el hardware lo permita. El renderizado no alterará el resultado numérico.
- Las figuras de informes tendrán calidad de publicación: tipografía legible, fórmulas, unidades, leyendas, resolución, pies y referencias.

### 9.33.2 Gráficas científicas 2D

El sistema debe ofrecer, como mínimo, curvas XY, series temporales, múltiples ejes cuando estén justificados, subplots sincronizados, histogramas, densidades, diagramas de dispersión, mapas de calor, contornos, perfiles, espectros, diagramas polares, diagramas de Smith cuando procedan por integración con RF, waterfall, Sankey, barras de presupuesto, cajas y bigotes, CDF/PDF, bandas de confianza y gráficos de sensibilidad.

Funciones de interacción:

- Zoom, pan, autoscale, selección de rango y cursores.
- Lectura de coordenadas, inspección de puntos, anotaciones y marcadores de eventos.
- Comparación de ejecuciones, referencias, límites y tolerancias.
- Activar/desactivar series, cambiar escala lineal/logarítmica y elegir unidades de presentación.
- Exportar datos subyacentes y figura con metadatos; copiar valores sin pérdida de precisión.
- Sincronizar cursores temporales entre gráficas relacionadas.

No se dibujará una curva suavizada si ello oculta discontinuidades, eventos o inestabilidades. La interpolación se identificará como tal.

### 9.33.3 Gráficas por disciplina

| Área | Visualizaciones exigidas |
|---|---|
| Misión y arquitectura | Árbol de misión, diagrama de contexto, arquitectura funcional, trade-space, matrices de decisión y cronograma/timeline |
| Astrodinámica | Órbitas 2D/3D, ground track, trazas heliocéntricas y planetocéntricas, elementos orbitales vs. tiempo, energía, momento angular, Δv, perturbaciones, ventanas y geometría de encuentro |
| Multi-cuerpo | Marcos rotatorios e inerciales, puntos Lagrange, regiones de Hill, superficies de velocidad cero, variedades/manifolds cuando se calculen, trayectorias de transferencia y mapas de estabilidad |
| Lanzador y ascenso | Perfil altitud-tiempo, velocidad, Mach, presión dinámica/Max-Q, aceleración, cargas, pérdidas, masa y empuje por etapa, trayectoria sobre mapa y dispersión Monte Carlo |
| Propulsión | Empuje, Isp, flujo másico, presión, temperatura, eficiencia, potencia, consumo, Δv y masa a lo largo del tiempo; esquemas del ciclo y de etapas |
| GNC/ADCS | Actitud 3D, cuaterniones/ángulos, error de apuntamiento, rates, torques, estados estimados, covarianzas, residuos, innovación, señales de sensores/actuadores y respuesta del controlador |
| Estructuras | Dibujos de geometría, mallas, condiciones de contorno, cargas, deformada amplificada con escala declarada, tensiones, deformaciones, modos propios y respuesta en frecuencia |
| EPS | Diagrama unifilar, generación/consumo, SOC, tensión, corriente, potencia por bus, eclipses y presupuesto temporal |
| Térmico | Modelo nodal, red de conductancias, temperaturas por nodo, flujos, mapa térmico, ciclos orbitales y márgenes |
| Entorno espacial | Mapas de radiación, dosis, flujo de partículas, plasma, campo magnético, densidad y exposición acumulada a lo largo de la trayectoria |
| Telecom RF | Diagrama de cadena extremo a extremo, patrón 2D/3D de antena, cobertura, huella, geometría, link budget desglosado, Eb/N0, C/N, BER/FER, espectro, constelaciones y disponibilidad |
| Telecom óptica | Cono/campo de visión, geometría de apuntamiento, error angular, adquisición, tracking, presupuesto óptico, divergencia, spot y ventanas |
| GNSS/PNT | Sky plot, geometría de satélites, DOP, pseudodistancias, residuos, posición/velocidad/error, convergencia y disponibilidad |
| Redes y DTN | Topología por instante, contactos, rutas, capacidad, latencia, colas, pérdidas, throughput y evolución de la conectividad |
| Segmento terreno | Mapa de estaciones, footprints, ventanas, timeline de contactos, conflictos de antena y carga de estación |
| Operaciones | Timeline de eventos, telemetría, estados, alarmas, modos, comandos simulados, secuencias y replay |
| Fiabilidad | Árboles FTA, bloques de fiabilidad, FMEA/FMECA, Pareto de fallos, disponibilidad y curvas de supervivencia |
| Monte Carlo | Nubes de trayectorias, histogramas, CDF, bandas percentiles, correlaciones y sensibilidad |

### 9.33.4 Globo, mapas y escenas 3D

Se requiere una escena 3D científica interactiva con:

- Tierra, Luna, Sol, planetas, lunas y cuerpos menores según el escenario; selección del cuerpo central y de los objetos visibles.
- Órbitas, trayectorias, vectores de estado, ejes, planos orbitales, nodos, periapsis/apoapsis, puntos de encuentro y regiones de interés.
- Marcos inerciales y body-fixed, rejillas de latitud/longitud, ecuador, meridiano de referencia, polos y orientación del cuerpo.
- Ground tracks, footprints, cobertura, visibilidad, eclipses, terminador día/noche, sombras y zonas de iluminación.
- Terreno, DEM, mallas, relieve, puntos de aterrizaje, waypoints, obstáculos y rutas de rover cuando existan datos.
- Antenas, haces, conos de apuntamiento, enlaces RF/ópticos, estaciones, satélites relay, nodos y líneas de comunicación.
- Vehículos y subsistemas representados con modelos esquemáticos claramente diferenciados de geometría CAD o modelos físicos reales.
- Capas activables, filtros por objeto, etiquetas, leyendas, transparencias, clipping y control de exageración vertical.
- Cámara orbital, seguimiento de objeto, vistas ortogonales, vista desde vehículo y vista desde superficie.
- Escalas y distancias legibles; posibilidad de no respetar escala visual para cuerpos pequeños, con aviso explícito.

Las dimensiones aparentes de planetas, órbitas y distancias suelen abarcar órdenes de magnitud incompatibles en una misma escena. La aplicación ofrecerá modos de escala real, escala comprimida y vista esquemática, identificando siempre el modo activo. No se representará una distancia comprimida como si fuese geométricamente real.

### 9.33.5 Dibujos técnicos, esquemas y diagramas

El laboratorio debe generar y permitir editar/inspeccionar dibujos técnicos vectoriales y diagramas, no limitarse a gráficas:

- Diagramas de arquitectura de misión, contexto, bloques funcionales y conexiones.
- Esquemas de vehículo, configuración de etapas, separación, despliegues y mecanismos.
- Vistas ortogonales, cortes, secciones, cotas y anotaciones de geometría cuando exista modelo geométrico.
- Diagramas de subsistemas: EPS, distribución eléctrica, térmico, datos, control, propulsión y sensores/actuadores.
- Esquemas RF de transmisor, receptor, transpondedor, antenas, amplificadores, filtros, mezcladores y cadena de recepción/transmisión.
- Diagramas de enlace con sentido de transmisión, frecuencias, ganancias, pérdidas, ruido, tasas y márgenes.
- Diagramas de red, topología, ISL, estaciones, relays y rutas DTN.
- Diagramas de secuencia, estados, modos operativos, timeline y flujos de eventos.
- Esquemas de FMEA/FTA, árboles de fallos y bloques de fiabilidad.
- Diagramas de co-simulación, intercambio de señales, dependencias y sincronización temporal.

Los diagramas tendrán conectores anclados, distribución legible, agrupación, alineación, leyenda, símbolos normalizados cuando se adopten, referencias cruzadas y exportación vectorial. Los esquemas no se generarán como imágenes rasterizadas si el usuario necesita editar nodos, conexiones o parámetros.

### 9.33.6 Animación y evolución temporal

Se incluirán animaciones científicas para fenómenos en los que la dimensión temporal sea esencial:

- Órbitas, transferencias, flybys, inserciones, eclipses y encuentros.
- Ascenso, staging, separación, despliegue, rendezvous y docking simulado.
- Actitud, maniobras, apuntamiento, estabilización y seguimiento.
- Descenso, aterrizaje, movilidad en superficie y retorno de muestras.
- Ventanas de comunicación, handovers, ocultaciones y evolución de redes.
- Telemetría, modos, eventos, fallos inyectados y recuperación.

Controles mínimos: play/pause, paso adelante/atrás, salto temporal, velocidad, scrubber, selección de época y repetición. La animación debe derivarse de los estados calculados, conservar el tiempo físico y permitir detenerse para inspeccionar valores. No se interpolarán estados de forma que parezcan resultados calculados si son solo interpolación visual.

### 9.33.7 Paneles coordinados y exploración

Un escenario podrá abrir varias vistas sincronizadas: escena 3D, gráficas temporales, tabla de resultados, diagrama de sistema y timeline. La selección de un vehículo, nodo, evento o instante se propagará entre paneles. El usuario podrá guardar layouts, pestañas, cámaras, capas y configuraciones de visualización por proyecto.

Cada panel mostrará estados vacíos, errores de datos y limitaciones de forma explicativa. No se dejarán áreas vacías, objetos invisibles o controles sin acción como sustituto de funcionalidades pendientes.

### 9.33.8 Figuras, informes y exportación

Toda visualización relevante podrá exportarse en formatos adecuados:

- Vectorial: SVG y PDF cuando la figura lo permita.
- Raster: PNG con resolución configurable para informes y presentaciones.
- Datos: CSV y formatos científicos aplicables, preservando unidades, nombres, precisión y metadatos.
- Escenas y geometrías: formatos interoperables definidos por el módulo y documentados.
- Diagramas: formato editable del proyecto y exportación vectorial.

Las figuras insertadas en informes incluirán numeración, título, pie, unidades, fuente, parámetros del escenario, versión del motor y fecha/época de cálculo. Los informes permitirán reproducir la figura desde el proyecto. Se evitarán capturas de pantalla como único mecanismo de exportación científica.

### 9.33.9 Accesibilidad y calidad visual

- Paletas aptas para daltonismo y redundancia visual mediante símbolos, trazos y etiquetas, no solo color.
- Contraste, tipografía, tamaños y leyendas legibles; navegación por teclado donde proceda.
- Alternativa tabular o textual para información esencial de gráficas y diagramas.
- Gestión correcta de valores NaN, infinitos, fuera de rango y datos ausentes.
- Unidades y cifras significativas coherentes; notación científica configurable.
- Diseño adaptable a distintas resoluciones sin ocultar información crítica.
- Separación visual clara entre dato real, simulación, predicción, hipótesis e ilustración.

### 9.33.10 Verificación de visualizaciones

Las visualizaciones también se prueban. La batería incluirá:

1. Pruebas de transformación de coordenadas y proyección con puntos de referencia conocidos.
2. Pruebas de unidades, escalas, ejes, leyendas, etiquetas y rangos.
3. Pruebas de sincronización temporal entre vistas y de selección cruzada.
4. Pruebas de que el renderizador no modifica datos ni estados de simulación.
5. Pruebas de geometría: órbitas, vectores, orientación, sombras, terminador y footprints contra oráculos.
6. Pruebas de exportación y reapertura de SVG/PDF/PNG/CSV con metadatos.
7. Pruebas de regresión visual con tolerancias y fixtures deterministas, evitando depender solo de comparación pixel a pixel.
8. Pruebas de rendimiento con escenarios de distinta escala y número de objetos.
9. Pruebas de accesibilidad y de presentación de incertidumbre.
10. Pruebas de que las escenas esquemáticas y las escalas comprimidas están identificadas como tales.

La existencia de un widget 3D o de una gráfica no satisface por sí sola el requisito: debe representar el dato correcto, con marco, unidades, escala, leyenda y trazabilidad.

## 9.34 Requisitos iniciales de exploración y visualización

Se amplía el registro de §9.30 con los siguientes IDs estables:

| ID | Requisito | Prioridad |
|---|---|---|
| AE-ENV-002 | Catálogo extensible de cuerpos planetarios, lunas y cuerpos menores con procedencia | P0 |
| AE-ORB-006 | Selección de cuerpo central, sistema barycéntrico y marcos body-fixed | P0 |
| AE-ORB-007 | Efemérides multi-cuerpo y propagación N-body con fidelidad declarada | P1 |
| AE-ORB-008 | CR3BP/ER3BP, puntos Lagrange, órbitas y transferencias multi-cuerpo | P1 |
| AE-PLN-001 | Modelos de atmósfera, entrada, descenso, aerocaptura y aterrizaje por cuerpo | P1 |
| AE-PLN-002 | Terreno, superficie, movilidad, iluminación y operaciones de rover/lander | P1 |
| AE-PLN-003 | Arquitecturas flyby, orbitador, lander, rover, relay y retorno de muestras | P1 |
| AE-DSC-001 | Enlaces interplanetarios con tiempo de luz, Doppler, ocultación y geometría variable | P0 |
| AE-DSC-002 | Redes de espacio profundo, relay, contactos discontinuos y DTN | P1 |
| AE-VIS-001 | Motor visual científico 2D/3D sincronizado y desacoplado del cálculo numérico | P0 |
| AE-VIS-002 | Gráficas científicas interactivas con unidades, ejes, cursores y exportación de datos | P0 |
| AE-VIS-003 | Globo/escena 3D con cuerpos, órbitas, marcos, capas, escalas y geometría | P1 |
| AE-VIS-004 | Dibujos técnicos y diagramas editables de arquitectura, subsistemas y enlaces | P1 |
| AE-VIS-005 | Animación temporal reproducible de trayectorias, eventos y operaciones | P1 |
| AE-VIS-006 | Paneles coordinados, layouts guardables y selección cruzada | P1 |
| AE-VIS-007 | Exportación vectorial y raster con metadatos y trazabilidad | P1 |
| AE-VIS-008 | Pruebas científicas, visuales, de accesibilidad y rendimiento | P0 |
| AE-VIS-009 | Vistas de incertidumbre, dispersión y sensibilidad en todos los dominios aplicables | P1 |
| AE-VIS-010 | Símbolos, escalas, proyecciones y paletas consistentes y no engañosas | P0 |

Estos requisitos se incorporarán al catálogo maestro y a las matrices por dominio. P0/P1 indica prioridad de especificación, no estado de implementación.

## 9.35 Criterios de aceptación transversal para cobertura espacial y visual

Una capacidad espacial se considerará especificada de forma suficiente solo si define: escenario, cuerpo/sistema, marco y época, datos y fuentes, modelo físico, entradas y salidas, unidades, límites, incertidumbre, pruebas independientes, visualización, exportación y criterios de aceptación.

Una capacidad visual se considerará completa solo si:
- Está conectada a datos reales del motor o a un dataset claramente identificado.
- Explica qué se representa, en qué unidades, marco, escala y época.
- Permite inspeccionar valores y comparar resultados.
- Distingue hipótesis, aproximaciones, datos y resultados.
- Tiene exportación reproducible y pruebas específicas.
- No oculta limitaciones ni crea una impresión de fidelidad superior a la del modelo.

Para cada familia de misión habrá al menos una vista general, una vista de detalle y una representación cuantitativa apropiada. La selección concreta dependerá del fenómeno; no se impondrá una gráfica irrelevante por cumplir una cuota.

## 9.36 Regla de coherencia del índice y matrices

La Parte 9 se mantiene como especificación normativa. Al incorporar estos requisitos:

- Actualizar el índice, el catálogo maestro, las matrices por área y la trazabilidad requisito→modelo→UI→visualización→test→evidencia.
- Mantener separados los estados de especificación, implementación, validación y certificación.
- No declarar cobertura de «todo el espacio» por incluir nombres de planetas en un selector: cada destino debe indicar modelos, datos, límites y nivel de fidelidad realmente disponible.
- No declarar una visualización implementada por disponer de una captura, mockup o componente sin datos conectados.
- Las visualizaciones serán entregables de ingeniería versionados y verificables, igual que los motores numéricos.
- Las nuevas capacidades se priorizarán por dependencias y valor científico, no por el atractivo de una demostración visual.

**Resultado esperado ampliado:** AerospaceLab debe poder describir, diseñar, analizar, simular, visualizar y documentar misiones desde la órbita terrestre hasta cualquier región del sistema solar y trayectorias precursoras interestelares, con comunicaciones espaciales de extremo a extremo. Sus gráficas, mapas, escenas 3D, animaciones, esquemas y dibujos técnicos formarán parte del producto científico y académico, y estarán sujetos al mismo rigor, trazabilidad y verificación que los cálculos.

**Matriz operativa de trazabilidad:** [AEROSPACE_TRACEABILITY_MATRIX.md](AEROSPACE_TRACEABILITY_MATRIX.md) desglosa §§9.30–9.36 y mantiene separadas la especificación, la implementación, la interfaz, la visualización, la verificación y la evidencia. La matriz complementa esta especificación; no sustituye sus requisitos ni modifica los estados de certificación.
