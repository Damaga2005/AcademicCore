# Reconciliación del spec maestro expandido (Oleada 0, §9.28) con el estado real

> Mapa verificable requisito→estado→evidencia a 2026-12-11, tras el merge de
> la PR #78 (`spec/aerospace-complete-mission-and-spacecom`). El snapshot de
> partida del spec (§2.2–2.7) quedó obsoleto en cuanto se escribió: las capas
> 1–38 ya habían cerrado la mayoría de lagunas L1–L30. Este anexo es la
> reconciliación (Oleada 0) sin reescribir el texto del spec.

> Sincronización documental 2026-12-11 (capa 70): sin cambios de estado por requisito (conteos vigentes: básico 23, implementado 5, ORÁCULO 3, PARCIAL 4, ausente 0); la matriz se regenera tras este anexo.

> **Página única de estado:** la tabla consolidada «implementado y cubierto / parcial con hueco concreto / excluido sin fuente» está al principio de `AEROSPACE_LAB.md` (§ «Estado actual», capa 71); se genera desde esta reconciliación y no cambia ningún estado.

## Requisitos §9.30

| ID | Estado | Evidencia |
|---|---|---|
| AE-SYS-001 | IMPLEMENTADO (básico) | `src/academic_core/domain/circuits/orbital/system_model.py` (`MissionModel` versionado, capa 41) y `mission.py`; el Workbench de UI es AE-UI-001 |
| AE-SYS-002 | IMPLEMENTADO | `docs/labs/AEROSPACE_SPEC_MATRIX.json` generada por `tools/aero_spec_matrix.py` desde este anexo, con test de reproducibilidad en `tests/test_aero_system_model.py` (capa 41) |
| AE-SYS-003 | IMPLEMENTADO (básico) | `mission_rollup` en `system_model.py` (masa/potencia/datos/térmico/Δv integrados y margen de enlace como dato; capa 41); presupuestos finos integrados desde sectores `mission_rollup_from_fine_budgets` (EPS/térmica/propulsión/enlace calculados; capa 85) + adaptador de actitud (potencia de rueda como dato, dimensionado validado con `reaction_wheel_sizing`) y rollup de flota multi-misión `mission_fleet_rollup` (totales, márgenes mínimos, ready conjunto; capa 283) |
| AE-SYS-004 | IMPLEMENTADO (básico) | `ProvenanceEntry` en `system_model.py` y registro SHA256 de artefactos en `docs/labs/AEROSPACE_SPEC_MATRIX.json` (capa 41), unificados con los SHA citados en validación/búsqueda en `tools/aero_provenance_registry.py` → `AEROSPACE_PROVENANCE_REGISTRY.json` (capa 86); artefactos oficiales GATE 2026 archivados en `docs/labs/sources/gate-2026/` (QP+AK de EC y AE con sha256 citados en validación) y marcados `in_repo`/`archived` por el propio registro (capa 283); el resto de fuentes externas sigue como hash + cita |
| AE-ORB-001 | IMPLEMENTADO | `earth_attitude` (IAU 1980), `calendar_dates`, astrometría A-02; IAU 2000A/2006 ausentes (sin coeficientes en el entorno) |
| AE-ORB-002 | IMPLEMENTADO (ORACULO) | Pila de fuerzas + RK4 general y SGP4 completo validados contra referencia y optimizador bielíptico `bielliptic_optimize_apogee` (capa 61) y porkchop lambertiano `lambert_porkchop_search` (capa 62) (fuera de inventario certificado) |
| AE-ORB-003 | IMPLEMENTADO (ORACULO) | `cr3bp_collinear_points`/`cr3bp_propagate` (capa 39) con invariante de Jacobi |
| AE-ORB-004 | IMPLEMENTADO (ORACULO) | EKF secuencial escalar de rangos (capa 40) + OD batch por rangos/multimedida (capas 2–3); filtro secuencial multimedida: no |
| AE-ORB-005 | IMPLEMENTADO (básico) | Pc 2D + encuentro con STM (capa 2); `collision_avoidance_maneuver` desplazamiento B-plane + Δv norma mínima con verificación no lineal (capa 59) |
| AE-LCH-001 | IMPLEMENTADO (básico) | Etapas Tsiolkovsky secuenciales (`rocket.py`), ascenso multietapa con pérdidas (`multistage_ascent`) y eventos de staging/guiado `ascent_event_sequence` (capa 78) y eventos integrados en problemas de enunciado (`ascenso_varias_etapas_con_eventos` en `problems.py` + solver de panel `ascent_event_sequence` ya existente, capa 282: el mismo enunciado que `ascenso_varias_etapas` devuelve el resultado del integrador y la secuencia de eventos, con cruce fail-closed del Δv ideal total rel 1e-9; test `tests/test_aero_ascenso_giro.py::test_statement_multistage_with_events`) |
| AE-LCH-002 | IMPLEMENTADO (básico) | Pérdidas gravitatorias y ascenso vertical (`problems.ascent`/`ascenso_giro_gravitatorio`)Max-Q/Mach/cargas con atmósfera exponencial como datos `launch_ascent_maxq` (capa 60) y dispersión Monte Carlo `launch_ascent_monte_carlo` (factores gauss sobre empuje/ρ0/Cd·A, semilla fija; capa 74); viento/guiado integrados en AE-LCH-001 (IMPLEMENTADO básico desde la capa 282); atmósfera US76 embebida como opción `atmosphere_model="us76"` en Max-Q/MC además de la exponencial como datos (capa 283; el multietapa ya era US76) |
| AE-PRO-001 | IMPLEMENTADO (básico) | Equilibrio con coeficientes NASA-7 como dato, toberas, inyectores y etapas (capas 1–42); tablas oficiales embebidas: biblioteca NASA-7 de especies núcleo GRI-Mech 3.0 (`thermo_species.py`, capa 283; verificada contra Cp/R y ΔHf a 298 K y continuidad a 1000 K) y entrada de cámara adiabática `camara_equilibrio_adiabatica`; AS-14b/AS-15 siguen PARCIAL en el inventario A-01 por falta de par oficial (funcionalmente cubiertos: garganta desde el caudal y cámara) |
| AE-PRO-002 | IMPLEMENTADO (básico) | Edelbaum + espiral RK4 tangencial (capa 2) y `trajectory_transfer_optimize` (Hohmann con split óptimo de plano vs bielíptica con plano en apoapsis optimizado vs Edelbaum; propelente a igual Isp; capa 77); pérdidas de quemado finito informadas con `thrust_n` (modelo sinc declarado en dirección fija, masa secuencial; Edelbaum 0 por continuo dirigido) y ToF por candidato con selección por cota `max_tof_s` (UNSUPPORTED si ninguno cumple), capa 284 |
| AE-GNC-001 | IMPLEMENTADO (básico) | Dinámica de cuerpo rígido con momentos principales y cinemática de cuaternión en `src/academic_core/domain/circuits/orbital/spacecraft_systems.py` (float declarado, capa 42; propagación Decimal `attitude_propagate_decimal` (capa 90) y lazo PD+MEKF Decimal `attitude_closed_loop_decimal`/`attitude_ekf_decimal` (capas 91/92) + sizing de rueda (capa 3); caso oficial ADCS: no localizado en fuente oficial accesible (ronda 40) |
| AE-GNC-002 | IMPLEMENTADO (básico) | `attitude_closed_loop_simulation`: PD con par/momento de rueda saturados y gyro con sesgo/ruido (capa 42) y MEKF de actitud+sesgo `attitude_ekf_closed_loop_simulation` (capa 43; PD+MEKF Decimal capas 91/92) |
| AE-STR-001 | IMPLEMENTADO (básico) | `fem_beam_modal_frequencies` (modos propios FEM de viga, capa 42; <0,03 % vs analítico en tests), pandeo FEM por autovalores (capa 26) y cargas FEM |
| AE-STR-002 | IMPLEMENTADO (básico) | Uniones (capas 12/15/18/23/36), biblioteca de materiales con procedencia `MaterialSpec`/`validate_material`/`material_derived_properties` (valores del llamante con fuente citada; capa 93; biblioteca embebida MIT 3.11 `embedded_material`/`embedded_materials` con PDF archivado, capa 284; biblioteca completa de la misma tabla: 28 materiales consistentes tras filtro G≈E/2(1+ν) y ν<0,5 (excluidos CFRP/elastómeros/anisótropos inconsistentes, capa 285) y bisagra de despliegue con latch `hinge_deployment_simulation` (capa 42) |
| AE-EPS-001 | IMPLEMENTADO (básico) | Perfil de SOC por órbita `eps_orbit_power_profile` (capa 42) sobre el dimensionado de panel/batería (capa 3); red de distribución `eps_distribution_network` con arnés I²R (capa 45) |
| AE-THM-001 | IMPLEMENTADO (básico) | Red térmica nodal transitoria/estacionaria `thermal_node_network_*` (capa 42) + FEM térmica 1D (capa 8) y placa 2D Q4 estacionaria `fem_thermal_plate_2d` (capa 84), transitorio `fem_thermal_plate_2d_transient` (Euler implícito, masa concentrada; capa 88) y BC nodales (capa 89) + laterales continuas por arista estacionarias+transitorias (capas 106/107) y coeficientes variables por segmento y dependientes de T por ley de potencias (capas 108/109) y coeficientes tabulares h(T)/ε(T) por interpolación lineal normalizada en T_ref con saturación en los extremos, en estacionario y transitorio (capa 284), con modos de extrapolación fuera de la tabla clamp (saturación)/linear/error a elegir por BC (capa 285) |
| AE-ENV-001 | IMPLEMENTADO (básico) | `radiation_dose_gy` desde espectro y factores dados + `solar_wind_pressure_pa` (capa 42) e interfaz `trapped_dose_from_spectrum_table` para tablas AP8/AE8 suministradas (capa 48; coeficientes externos, descarga oficial intentada sin fichero enlazado, capa 49) |
| AE-TEL-001 | IMPLEMENTADO (básico) | `forward_budget` + ACM + FSOC; cadena fuente→red y cadena regenerativa end-to-end `regenerative_transponder_budget` con ACM en ambos enlaces y cuello declarado (capa 57) |
| AE-TEL-002 | IMPLEMENTADO | Antenas (ganancia/patrones S.465 del inventario), TWTA Saleh con memoria, ruido Friis en cascada |
| AE-TEL-003 | IMPLEMENTADO (básico) | ACM DVB-S2X con tabla ETSI TR 102 376-2 embebida (capa 3); perfil versionado `acm_select_with_profile` con histéresis/margen (capa 58); resto de estándares: DVB-S2 incorporado como perfil versionado `dvb-s2-tr102376-1-v1.2.1` con tabla propia de 16 MODCOD (TR 102 376-1 Table D.2, short FECFRAME con predistorsion y margen de implementación: eficiencia con overhead incluido, declarado) y PDF ETSI archivado (capa 285); otros estándares (DVB-RCS2/CCSDS): no |
| AE-TEL-004 | PARCIAL | `carrier_interference_budget` C/I agregado multiinterferente S.465 con C/(N+I) y lluvia como dato (capa 79) + disponibilidad por lluvia UIT (A-03, ORACULO); caso oficial compuesto: no |
| AE-OPT-001 | IMPLEMENTADO (básico) | Presupuesto FSOC (capa 3); `optical_pat_budget` pérdida + adquisición por barrido (capa 58) y `optical_pat_fine_tracking` lazo fino RSS estático con ganancia y suelo de sensor como datos (capa 75); `optical_pat_tracking_dynamics` dinámica temporal de primer orden (capa 95) y `optical_atmospheric_fading` (Rytov declarado; capa 96); fading contrastado con datos de campaña: consistencia de régimen con la campaña de campo MDPI 2026 (lambda 1550 nm, L=865 m, C_n^2 medido 2,021e-14 a 1,138e-13 -> sigmaR2 del motor 0,31 a 1,74, débil a moderado como en la campaña; sin ajuste punto a punto del SI, declarado; capa 285) |
| AE-GNSS-001 | IMPLEMENTADO (básico) | Solver de pseudodistancias y DOP (satcom); `gnss_ins_fusion` Kalman 1D [pos,vel,sesgo] vs INS-only (capa 58) y `gnss_ins_fusion_3d` traslacional por ejes con streams separados (capa 76); `strapdown_ins_propagate` mecanización strapdown de tasas constantes (capa 102); `strapdown_gnss_ekf` fusión error-state 9D sobre la mecanización (capa 103); `strapdown_gnss_ekf_attitude` EKF 15D con corrección de actitud δθ (capa 104) y diagnóstico de observabilidad por covarianza `strapdown_observability` (capa 105) y rango formal `strapdown_observability_rank` (matriz apilada H·Phi(t_k,0) con columnas normalizadas: sin excitación rango 11/15 con la guiñada en el núcleo exacto, rotando 12/15; observable solo si rango pleno, capa 285) |
| AE-NET-001 | IMPLEMENTADO (básico) | `dtn_route_bundles` store-and-forward con TTL y serialización por contacto (capa 57) y `dtn_route_bundles_prioritized` con prioridad estática offline (desempate por plazo, capa 73); QoS dinámico preemptivo `dtn_preemptive_schedule` por eventos (capa 97); `dtn_guaranteed_rate_schedule` GPS fluido con tasas garantizadas como pesos (capa 98); garantía simultánea si Σ>capacidad: no |
| AE-GND-001 | IMPLEMENTADO (básico) | Visibilidad/huella/contactos geométricos (`ground.py`); planificador greedy `contact_schedule` sin solapes de estación/satélite (capa 57) y `contact_schedule_optimal` exacto por permutaciones ≤8 tareas (capa 82); `contact_schedule_deadlines_optimal` B&B con deadlines, cotas de capacidad y memoización por dominancia ≤1240 tareas (capas 83/99/112); >1240 tareas: no |
| AE-OPS-001 | IMPLEMENTADO (básico) | `mission_operations_simulation` timeline con telemetría, telecomandos, fallos inyectados y safe-mode (capa 63, básico) |
| AE-REL-001 | IMPLEMENTADO (básico) | `mission_reliability` serie/paralelo y árbol de fallos con cortes mínimos y probabilidad exacta (capa 42) y FMEA tabular RPN `fmea_table` (capa 45) |
| AE-SIM-001 | IMPLEMENTADO (básico) | Acoplamientos puntuales (quemado acoplado, OD batch) y simulación de operaciones integrada con telemetría/fallos (capas 57–63); Monte Carlo de misión sobre la ops-sim y expediente replayable con digest (capa 64) y co-simulación general `coupled_cosimulation` + preset EPS-térmico `ops_power_thermal_cosimulation` (capa 80) y preset ops+actitud+enlace `ops_attitude_link_cosimulation` (capa 282: sectores reales ops, actitud con `pointing_loss_db` satcom, enlace con penalización por potencia de carga respecto de la nominal y derate, sobre `coupled_cosimulation`; las relaciones de derate son datos declarados del preset, no constantes del motor) cableado en el panel (`cosim_ops_att_link`); acoplamiento multi-dominio: sí vía presets declarados sobre el framework general; sin caso oficial (fuera de los inventarios certificados) |
| AE-SIM-002 | IMPLEMENTADO | Monte Carlo orbital determinista (capa 39) + replay de trazas E0 existente |
| AE-VV-001 | IMPLEMENTADO | Puertas A-01…A-07 (NO CERTIFICADO: 14+51) + reclasificación formal de pendientes en `docs/labs/AEROSPACE_PENDIENTES_RECLASIFICACION.md` (capa 43); benchmark de fidelidad Kepler vs RK4-fuerzas con oráculo scipy (capa 65) y sensibilidad Monte Carlo (capa 66) y calibración balística por mínimos cuadrados (capa 67) y benchmarks de rendimiento/escalabilidad (capa 68) y comparación SGP4-vs-numérico (capa 69); sin CI disponible en la cuenta |
| AE-UI-001 | IMPLEMENTADO (básico) | Panel por familias (capas 30–38) + pestaña «Misión y sistemas» con Workbench inicial operable (capa 42) e historial persistente JSONL (capa 43) + globo wireframe ortográfico giratorio interactivo con arrastre y trayectoria del resultado (capa 48) con huella de cobertura y terminador solar (capa 49) con sombreado día/noche por muestreo y flecha solar (capa 52), huellas de cobertura sobre la trayectoria y estación terrena con LOS visible (capa 81); ventanas de visibilidad con bordes refinados por slerp dibujadas sobre la trayectoria (capa 94); sombra de eclipse dibujada (capa 100) y resumen en pantalla pases/sombra (capa 101); plano orbital y punto subsolar dibujados con declinación en el resumen (capa 110); intervalos de eclipse marcados y resumidos en pantalla (capa 111); resumen con próximo pase GS y subpunto en pantalla (capa 114); banda crepuscular a −6° y flecha de rumbo en cabeza (capa 115); nodo ascendente marcado y lectura altitud/velocidad de cabeza (capa 117); nodo descendente, vértice y periodo estimado en el resumen (capa 118); círculo de cobertura de la estación y argumento de latitud de la cabeza (capa 119); inclinación y extremos de altitud con marcadores perigeo/apogeo (capa 120); beta orbital, AR del nodo ascendente y alcance inclinado a la estación (capa 121); argumento del perigeo y anomalía verdadera por muestras (guarda e≥0,01) (capa 122); acimut GS y margen de sombra de la cabeza (capa 123); longitud de trayectoria y semieje aproximado por muestras (capa 124); tiempo estimado al nodo ascendente y momento angular de la cabeza (capa 125); anomalía media por muestras (guarda e≥0,01) (capa 126); rev/día y tiempo estimado desde el perigeo (guarda e≥0,01) (capa 127); tiempos estimados al nodo descendente y al próximo perigeo (guarda e≥0,01) (capa 129); tiempos estimados al apogeo y desde el apogeo (guarda e≥0,01) (capa 131); ángulo de vuelo por cuerda y punto subsolar (capa 132); velocidades radial/transversal por cuerda de la cabeza (capa 133); elevación y velocidad radial GS de la cabeza (capa 135); radio angular terrestre y elevación solar de la cabeza (capa 137); tasas de latitud/longitud del subpunto (lon con wrap) (capa 139); periodo kepleriano desde el semieje por muestras (capa 141); velocidad vis-viva y energía orbital específica (capa 143); semilato recto estimado por momentos angulares de cuerda (capa 145); velocidades circular y de escape en la cabeza (capa 147); semieje menor y desplazamiento focal por muestras (capa 149); tasa de anomalía verdadera por muestras (guarda e≥0,01) (capa 151); tasa de anomalía media por muestras (guarda e≥0,01) (capa 153); anomalía excéntrica por muestras (guarda e≥0,01) (capa 155); tasa de anomalía excéntrica por muestras (guarda e≥0,01) (capa 157); tasa del argumento de latitud por muestras (capa 159); tasa de acimut GS por muestras (capa 161); tasa de elevación GS por muestras (capa 163); ángulo central GS y margen al horizonte de la cabeza (capa 165); tasas de ángulo central y margen al horizonte GS (capa 167); distancia horizontal y ángulo cenital GS de la cabeza (capa 169); altura vertical GS de la cabeza (capa 171); componentes norte/este del alcance GS (capa 173); tasas norte/este del alcance GS (capa 175); tasa vertical del alcance GS (capa 177); velocidad superficial del subpunto por cuerda esférica (capa 179); velocidad angular y arco del subpunto (capa 181); arco total y recorrido angular del subpunto (capa 183); dirección del momento angular (RA/Dec) del plano orbital (capa 185); fracción orbital cubierta y span temporal de las muestras (capa 187); vector momento angular por componentes (capa 189); vector velocidad por componentes (capa 191); energías cinética y potencial específicas de la cabeza (capa 193); energía específica total por cuerda/potencial (capa 195); tasa de margen de eclipse y tiempo estimado de entrada en sombra (capa 197); tiempo estimado de salida de sombra (capa 199); movimiento medio kepleriano por semieje (capa 201); razón periodo Kepler/muestras (capa 203); movimiento medio por muestras y cenit solar de la cabeza (capa 205); vectores posición y alcance de la cabeza (capa 207); dirección a la estación desde la cabeza (capa 209); tasa de la dirección a la estación (capa 211); tasa del vector alcance GS (capa 213); ángulos Sol-estación y Sol-dirección a estación (capa 215); acimut y elevación de la estación desde la cabeza (capa 217); ángulos normal/plano-Sol (capa 219); tasas de acimut y elevación de la estación desde la cabeza (capa 221); anomalía verdadera desde la excéntrica (capa 225); anomalía verdadera desde la media (Newton) y conversiones M↔E (capas 227/228) y movimiento medio en rad/s (capa 230) y duración en sombra (capas 231/232) y tiempo entre anomalías medias (capa 233) y tasa de anomalía verdadera kepleriana (capa 234) y tasa de E kepleriana (capa 235) y velocidad radial kepleriana (capa 237) y velocidad transversa kepleriana (capa 238) y velocidad kepleriana (capa 239) y ángulo de vuelo kepleriano (capa 241) y radio kepleriano (capa 243) y duración total de pases (capa 245) y altitud kepleriana (capa 247) y momento angular kepleriano (capa 249) y radio desde la verdadera (capa 251) y altitud desde la verdadera (capa 253) y velocidades desde la verdadera (capa 262) y esfera 3D texturizada con landmask Natural Earth (capa 264) y traza orbital sobre la esfera (capa 265) y conversiones desde la media (capa 278) y tasas keplerianas de M/u (capa 279) y visor WebGL (`src/academic_core/ui/globe3d_demo.html`, capa 281) con la misma landmask real Natural Earth, traza SGP4 suavizada Catmull-Rom (181 muestras sobre los 19 puntos del motor del widget, sin alterar los datos), distancia responsive `fitDist` y calibración por píxeles en Chromium del harness: error total 79 (suma RGB) sobre 8 puntos lon/lat frente a la PNG (flipY=true, rotY=0; tierra exacta [255,255,255]), con test `tests/test_aero_globe3d_web.py`; límites declarados: three.js 0.160.0 desde CDN (requiere red) y render Qt offscreen sin verificar por píxeles en esta máquina |
| AE-REP-001 | IMPLEMENTADO (básico) | `mission_report_markdown`/`mission_report_from_budgets` en `system_model.py` (capa 42) e informe completo `mission_full_report_markdown` con márgenes, detalle por subsistema y anexos de sectores (capa 87); datos de telemetría real: no |

## Lagunas L1–L30 del spec (snapshot §2.8)

Cerradas por capas 1–38 salvo: **L11** (catálogo de cuerpos: cerrado en la
capa 33), **L22** (plan de frecuencias de transpondedor: existe ancho ocupado
PH-13 pero no plan completo), **L27** (resuelto ya en el propio spec),
**L28** (servicio de aplicación: existe en `problems`/`aero_exercises`; la UI
aún concentra algo de lógica de presentación), **L29** (diagramas de bloques:
`LinkDiagramPanel` + plots de la capa 38), **L30** (catálogo de ejercicios:
`aero_exercises`, banco E0). Resto de L1–L26: cerradas en el motor (varias
como ORACULO fuera de inventario, p. ej. SGP4 y perturbaciones completas).
## Cierre de la Oleada 0 (2026-12-11, capa 41)

Salida exigida por §9.28: mapa verificable de requisitos y capacidades, sin
declarar funcionalidades completas por documentación. Estado por pieza:

- **Spec consolidada como fuente maestra:** `docs/labs/AEROSPACE_LAB.md`
  (PR #78, merge `19f886b4`, en `origin/main` `09c30a48`).
- **Reconciliación:** este anexo + catálogo de cobertura, ESTADO y matrices
  A-01…A-07 alineados en las capas 39–41; recuentos verificados por las
  puertas (64 ítems A-04…A-07 con 14 pendientes; 151 ítems A-01…A-03 con 51).
- **Arquitectura/modelo/contratos:** `orbital/system_model.py` —
  `MissionModel` versionado (schema `ae-system-model/1`), cuerpo central del
  registro canónico `bodies.ALL_BODIES`, marco del conjunto cerrado
  `elements.FRAMES` (ECI/ORBITAL), epoch en fecha juliana gregoriana
  (JD >= 2299160.5, dominio de `calendar_dates`), unidades SI en Decimal,
  `Requirement` fail-closed (§9.31) y `ProvenanceEntry` con SHA256 hex.
- **Presupuestos integrados:** `mission_rollup` suma masa, potencia, datos,
  térmico y Δv por subsistema; el margen de enlace entra como dato del
  presupuesto de enlace; `ready` es falso si hay exceso o requisito sin
  implementar.
- **Trazabilidad machine-readable:** `tools/aero_spec_matrix.py` genera
  `docs/labs/AEROSPACE_SPEC_MATRIX.json` (35 requisitos AE-* con estado
  normalizado, evidencia y rutas) más registro de procedencia con SHA256 de
  los artefactos listados; el test regenera la matriz y rehashea los ficheros.
- **Validación y gates por dominio:** comandos exactos en el ESTADO
  (pytest dirigido de la capa + `tools/aero_cert_gate.py` y
  `tools/aero_cert_gate_a04_a07.py` con `PYTHONPATH=src`); resultado honesto:
  NO CERTIFICADO en ambas (14 y 51 pendientes), sin cambios por esta capa.
- **CI remota: no hay CI disponible en esta cuenta:** en `main` (`09c30a48`), el run
  48876883247 terminó en `failure` con los jobs sin arrancar (2–4 s):
  «The job was not started because recent account payments have failed or
  your spending limit needs to be increased» (billing/spending limit de la
  cuenta de GitHub). No hay CI que ejecutar ni deuda de código: ningún job
  llegó a ejecutar. La verificación de la oleada es local (pytest dirigido +
  gates), como en cada capa del ESTADO.
- **Estado por commit:** `09c30a48` (base `origin/main` tras PR #78/#79/#80/#81)
  → `ae2b53ce` (capa 39) → `95f9d248` (capa 40) → capa 41 (este cierre).
  La rama `aero/cert-a04-a07` no se pushea sin autorización expresa.
## Cierre de las Oleadas 1 y 2 (2026-12-11, capa 42)

**Oleada 1 — motores existentes convertidos en producto.** Integrados en la UI
por familias (panel avanzado, capas 30–42) orbital/SGP4/transferencias/
Tierra-visibility/satcom/diagramas/estructuras/FEM/MoC/propulsión; los motores
sin UI quedaron expuestos al añadir la pestaña «Misión y sistemas» (13 solvers).
E0 y ejercicios: traza E0 + banco de ejercicios (`aero_exercises`) + historial
de ejecuciones de sesión en OrbitPanel (Runs); visualización: plots de la
capa 38. Workbench inicial: rollup operable por filas de presupuesto
(`mission_rollup_from_budgets`) sobre el modelo común de la capa 41; el
workbench 3D/globo (AE-UI-001) sigue PARCIAL y es trabajo posterior.
Puertas por dominio: mecanismo completo (inventarios A-01…A-07 + gates +
matriz), certificación NO (14 + 51 pendientes por fuentes oficiales, ver §9.29.14).

**Oleada 2 — diseño preliminar integrado.** Arquitectura/requisitos/
presupuestos: `MissionModel` + rollup capas 41–42. GNC/ADCS: dinámica de
cuerpo rígido y bucle PD con ruedas/gyro en `spacecraft_systems.py` (float;
conocimiento de actitud ideal declarado, sin estimación Kalman de actitud
todavía). EPS/térmico integrados: perfil de SOC por órbita y red nodal
(transitoria y estacionaria) sobre los dimensionados de la capa 3.
Propulsión: química con coeficientes como dato + eléctrica básica + maniobras
existentes. Estructuras: modos propios FEM de viga, pandeo y uniones de capas
previas, más bisagra de despliegue con latch. Entorno y fiabilidad: dosis
desde espectro dado, viento solar, RBD serie/paralelo y árbol de fallos con
probabilidad exacta (sin AP8/AE8 ni FMEA tabular: modelos como datos).
Salida cumplida a nivel de diseño preliminar con escenarios (rollup/informe) y
márgenes; las oleadas 3 (telecom profesional), 4 (lanzamiento/exploración),
5 (co-simulación/operaciones) y 6 (fidelidad experimental) siguen abiertas.