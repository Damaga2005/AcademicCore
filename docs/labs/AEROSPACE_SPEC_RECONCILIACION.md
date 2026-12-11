# Reconciliación del spec maestro expandido (Oleada 0, §9.28) con el estado real

> Mapa verificable requisito→estado→evidencia a 2026-12-11, tras el merge de
> la PR #78 (`spec/aerospace-complete-mission-and-spacecom`). El snapshot de
> partida del spec (§2.2–2.7) quedó obsoleto en cuanto se escribió: las capas
> 1–38 ya habían cerrado la mayoría de lagunas L1–L30. Este anexo es la
> reconciliación (Oleada 0) sin reescribir el texto del spec.

## Requisitos §9.30

| ID | Estado | Evidencia |
|---|---|---|
| AE-SYS-001 | IMPLEMENTADO (básico) | `src/academic_core/domain/circuits/orbital/system_model.py` (`MissionModel` versionado, capa 41) y `mission.py`; el Workbench de UI es AE-UI-001 |
| AE-SYS-002 | IMPLEMENTADO | `docs/labs/AEROSPACE_SPEC_MATRIX.json` generada por `tools/aero_spec_matrix.py` desde este anexo, con test de reproducibilidad en `tests/test_aero_system_model.py` (capa 41) |
| AE-SYS-003 | IMPLEMENTADO (básico) | `mission_rollup` en `system_model.py` (masa/potencia/datos/térmico/Δv integrados y margen de enlace como dato; capa 41); presupuestos finos por subsistema en sus módulos |
| AE-SYS-004 | IMPLEMENTADO (básico) | `ProvenanceEntry` en `system_model.py` y registro SHA256 de artefactos en `docs/labs/AEROSPACE_SPEC_MATRIX.json` (capa 41); SHA de papers GATE en sus docs de validación |
| AE-ORB-001 | IMPLEMENTADO | `earth_attitude` (IAU 1980), `calendar_dates`, astrometría A-02; IAU 2000A/2006 ausentes (sin coeficientes en el entorno) |
| AE-ORB-002 | IMPLEMENTADO (ORACULO) | Pila de fuerzas + RK4 general y SGP4 completo validados contra referencia (fuera de inventario certificado) |
| AE-ORB-003 | IMPLEMENTADO (ORACULO) | `cr3bp_collinear_points`/`cr3bp_propagate` (capa 39) con invariante de Jacobi |
| AE-ORB-004 | IMPLEMENTADO (ORACULO) | EKF secuencial escalar de rangos (capa 40) + OD batch por rangos/multimedida (capas 2–3); filtro secuencial multimedida: no |
| AE-ORB-005 | PARCIAL | Pc 2D + encuentro con STM (capa 2); optimización de evitación: no |
| AE-LCH-001 | PARCIAL | Etapas Tsiolkovsky secuenciales (`rocket.py`); eventos de staging/guiado: no |
| AE-LCH-002 | PARCIAL | Pérdidas gravitatorias y ascenso vertical (`problems.ascent`/`ascenso_giro_gravitatorio`); Max-Q y cargas: no |
| AE-PRO-001 | PARCIAL | Equilibrio con NASA-7 como dato, toberas, inyectores; tablas oficiales embebidas: no (AS-14b/AS-15) |
| AE-PRO-002 | IMPLEMENTADO (básico) | Edelbaum + espiral RK4 tangencial (capa 2); optimización de trayectorias: no |
| AE-GNC-001 | PARCIAL | Cuaterniones/atitud básica y sizing de rueda (capa 3); dinámica completa: no |
| AE-GNC-002 | AUSENTE | Sin subsistema de sensores/actuadores/estimación en bucle cerrado |
| AE-STR-001 | PARCIAL | Frecuencia de voladizo, pandeo FEM por autovalores (capa 26), cargas FEM; modos propios FEM: no |
| AE-STR-002 | PARCIAL | Uniones (capas 12/15/18/23/36) y materiales como datos E/ν; mecanismos: no |
| AE-EPS-001 | PARCIAL | Dimensionado básico de panel/batería (capa 3); red de distribución/perfiles: no |
| AE-THM-001 | PARCIAL | FEM térmica 1D estacionaria/transitoria (capa 8); red térmica orbital: no |
| AE-ENV-001 | AUSENTE | Sin entorno de radiación/plasma/charging (los mapas UIT de A-03 son propagación RF, no entorno de partículas) |
| AE-TEL-001 | PARCIAL | `forward_budget` + ACM + FSOC; cadena fuente→red y regenerativo: no |
| AE-TEL-002 | IMPLEMENTADO | Antenas (ganancia/patrones S.465 del inventario), TWTA Saleh con memoria, ruido Friis en cascada |
| AE-TEL-003 | PARCIAL | ACM DVB-S2X con tabla ETSI TR 102 376-2 embebida (capa 3); perfiles versionados completos: no |
| AE-TEL-004 | PARCIAL | C/I adyacente (EN-20), disponibilidad por lluvia UIT (A-03, ORACULO) |
| AE-OPT-001 | PARCIAL | Presupuesto FSOC (capa 3); PAT/apuntado fino: no |
| AE-GNSS-001 | PARCIAL | Solver de pseudodistancias y DOP (satcom); fusión GNSS/INS: no |
| AE-NET-001 | AUSENTE | Sin routing/DTN/QoS (solo latencias y acceso múltiple de capa física) |
| AE-GND-001 | PARCIAL | Visibilidad/huella/contactos geométricos (`ground.py`); scheduling: no |
| AE-OPS-001 | AUSENTE | Sin timeline de operaciones ni telemetría/telecomando simulado |
| AE-REL-001 | AUSENTE | Sin FMEA/FTA (solo margen de seguridad puntual) |
| AE-SIM-001 | PARCIAL | Acoplamientos puntuales (quemado acoplado, OD batch); co-simulación general: no |
| AE-SIM-002 | IMPLEMENTADO | Monte Carlo orbital determinista (capa 39) + replay de trazas E0 existente |
| AE-VV-001 | IMPLEMENTADO | Puertas A-01…A-07 conNow counts honestos + validación por capas; CI tras merges sin CI: no verificada |
| AE-UI-001 | PARCIAL | Panel Aeroespacial por familias con plots (capas 30–38); workbench 3D/globo: no |
| AE-REP-001 | PARCIAL | Docs de validación con SHA256 y ESTADO/CHANGELOG; informe exportable único de misión: no |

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
- **Deuda de CI — bloqueada fuera del repo:** en `main` (`09c30a48`), el run
  48876883247 terminó en `failure` con los jobs sin arrancar (2–4 s):
  «The job was not started because recent account payments have failed or
  your spending limit needs to be increased» (billing/spending limit de la
  cuenta de GitHub). No es un fallo de código: ningún job llegó a ejecutar.
  Queda como acción manual del titular (regularizar billing); la verificación
  local equivalente es la del ESTADO de cada capa.
- **Estado por commit:** `09c30a48` (base `origin/main` tras PR #78/#79/#80/#81)
  → `ae2b53ce` (capa 39) → `95f9d248` (capa 40) → capa 41 (este cierre).
  La rama `aero/cert-a04-a07` no se pushea sin autorización expresa.