# AerospaceLab — matriz integral de trazabilidad

> **Estado del documento:** primera matriz integral construida desde la especificación vigente de `AEROSPACE_LAB.md` (Parte 9, §§9.30–9.36), la reconciliación de los 35 requisitos maestros y el catálogo de cobertura. Es una matriz de auditoría viva; **no es una certificación** ni cambia el estado de ningún requisito.
>
> **Corte de referencia:** rama `main` consultada para esta matriz. La matriz registra el estado documental conocido en el corte, no presupone que una ruta o prueba siga intacta tras cambios posteriores. Revalidar SHA y ejecutar las pruebas antes de promover estados.
>
> **Propósito:** cerrar la brecha entre el inventario maestro de 35 requisitos (§9.30) y la especificación ampliada (§§9.32–9.35). La matriz automática `AEROSPACE_SPEC_MATRIX.json` continúa siendo la salida generada de los 35 requisitos de reconciliación; este documento no la sustituye.

## 1. Convenciones de trazabilidad

### 1.1 Estados usados en esta matriz

| Estado | Significado |
|---|---|
| **IMPLEMENTADO — alcance acotado** | Existe motor identificable y la reconciliación declara su alcance y límites. No implica producto completo ni certificación. |
| **PARCIAL** | Hay una parte funcional, pero falta al menos una capacidad exigida por la fila. |
| **ORÁCULO / evidencia independiente** | Existe comparación independiente o referencia, pero no equivale a caso oficial ni a certificación. |
| **NO EVIDENCIADO** | La especificación lo exige, pero la evidencia revisada no demuestra todavía la capacidad completa. No se afirma que no exista código. |
| **NO IMPLEMENTADO / hueco declarado** | La reconciliación o el spec declara expresamente que falta. |
| **POR AUDITAR** | La capacidad necesita inspección directa de código, UI y tests para decidir su estado. |
| **NA / condicionado** | Solo aplica cuando el escenario o cuerpo dispone de los datos/fenómenos requeridos; la condición debe quedar registrada. |

### 1.2 Ejes que no deben mezclarse

Cada requisito se evalúa por separado en seis dimensiones:

1. **Spec:** cobertura literal del requisito y sus subapartados.
2. **Motor:** módulo/función que calcula la magnitud o ejecuta el modelo.
3. **UI:** flujo de usuario realmente conectado al motor; un widget aislado no basta.
4. **Visualización:** representación correcta de los datos, con unidades, marco, escala y metadatos.
5. **Verificación:** pruebas unitarias, límites, regresión, oráculo independiente y/o caso oficial, identificados por separado.
6. **Evidencia:** fuente, datos, versión, commit/SHA, resultado de prueba y limitaciones.

Una celda **NO EVIDENCIADO** es una deuda de auditoría/evidencia, no una afirmación automática de ausencia de implementación. Una celda **IMPLEMENTADO** tampoco acredita la calidad profesional del modelo.

### 1.3 Reglas de promoción

- No promover a IMPLEMENTADO sin símbolo/ruta de código y test reproducible.
- No promover a ORÁCULO sin referencia independiente, datos de comparación, tolerancia y resultado.
- No promover a OFICIAL sin fuente primaria y caso completo (enunciado, datos, solución/clave, alcance y tolerancia).
- No promover a VALIDADO/F4 sin comparación independiente y tolerancias explícitas; F5 requiere revisión técnica específica.
- Una captura, mockup, gráfica o escena 3D no demuestra por sí sola el cálculo que representa.
- Una prueba de un componente no certifica el requisito agregado ni sus combinaciones.
- Registrar explícitamente el cuerpo, marco, época, constantes, unidades, integrador, tolerancias, procedencia e incertidumbre aplicables.

## 2. Índice de cobertura

| Bloque del spec | Alcance | Resultado de esta matriz |
|---|---|---|
| §9.30 | 35 requisitos maestros AE-* | Referenciados en §3; la fuente normativa de estado sigue siendo la reconciliación. |
| §9.32 | Cobertura planetaria, multi-cuerpo y exploración | Descompuesto en requisitos verificables TR-PLN-* en §4. |
| §9.33 | Visualización científica obligatoria | Descompuesto en requisitos verificables TR-VIS-* en §5. |
| §9.34 | 19 IDs nuevos AE-* | Trazados uno a uno en §6. |
| §9.35 | Aceptación transversal espacial y visual | Convertido en puertas de aceptación TR-ACC-* en §7. |
| §9.36 | Coherencia documental | Puertas de sincronización TR-DOC-* en §8. |

**Lectura del estado global:** los 35 requisitos maestros no representan toda la Parte 9. La cobertura de §9.32–9.35 debe medirse por separado; no se puede heredar el estado de AE-ORB-002, AE-UI-001 o AE-SIM-001 a requisitos planetarios o visuales que no estén demostrados individualmente.

## 3. Trazabilidad de los 35 requisitos maestros (§9.30)

La columna de estado/evidencia remite deliberadamente a la fuente canónica para evitar duplicar y desincronizar sus descripciones extensas. La tabla añade el dominio y el control adicional que debe verificarse en esta matriz integral.

| ID | Dominio | Estado en reconciliación | Evidencia/código canónico | Control adicional de esta matriz |
|---|---|---|---|---|
| AE-SYS-001 | Modelo de misión | IMPLEMENTADO (básico) | `src/academic_core/domain/circuits/orbital/system_model.py`, `mission.py` | Comprobar que los contratos de sistema se propagan a UI, exportación y modelos multi-cuerpo. |
| AE-SYS-002 | Matriz/spec | IMPLEMENTADO | `tools/aero_spec_matrix.py`, `docs/labs/AEROSPACE_SPEC_MATRIX.json`, `tests/test_aero_system_model.py` | El generador acredita la matriz de requisitos; la gestión completa de requisitos, relaciones, cambios y aceptación sigue necesitando comprobarse como flujo de producto. §9.34 ya se genera como bloque adicional separado y está enlazado desde el catálogo; la gestión completa de requisitos y sus flujos de aceptación de producto siguen por auditar. |
| AE-SYS-003 | Presupuestos y flota | IMPLEMENTADO (básico) | `system_model.py`: `mission_rollup`, `mission_fleet_rollup`, `mission_fleet_rollup_from_dicts`; solver `mission_fleet_ui` | Verificar intercambio real de resultados entre todos los subsistemas y estados de flota en Workbench. |
| AE-SYS-004 | Procedencia | IMPLEMENTADO (básico) | `ProvenanceEntry`, `tools/aero_provenance_registry.py`, `AEROSPACE_PROVENANCE_REGISTRY.json` | Exigir procedencia por dataset/cuerpo/kernel, época, licencia y checksum. |
| AE-ORB-001 | Marcos, tiempo y astrometría | IMPLEMENTADO | `earth_attitude.py`, `calendar_dates.py`; IAU 1980 | El contrato exige transformaciones completas y rigurosas: IAU 2000A/2006, escalas de tiempo y transformaciones generales/planetarias no quedan cubiertas por el estado terrestre actual. |
| AE-ORB-002 | Propagación orbital | IMPLEMENTADO (ORÁCULO) | Pila de fuerzas/RK4, SGP4, optimizador bielíptico, porkchop Lambert | Añadir evidencia específica de N-body planetario, SPICE y escenarios multi-cuerpo; no heredar el oráculo terrestre. |
| AE-ORB-003 | CR3BP | IMPLEMENTADO (ORÁCULO) | `cr3bp_collinear_points`, `cr3bp_propagate`, invariante de Jacobi | Trazar ER3BP, órbitas halo/Lissajous/manifolds y transferencias multi-cuerpo por separado. |
| AE-ORB-004 | Determinación orbital | IMPLEMENTADO (ORÁCULO) | EKF secuencial escalar de rangos y OD batch | El filtro secuencial multimedida sigue declarado ausente; ampliar a observables radiométricos/ópticos cuando proceda. |
| AE-ORB-005 | Evitación de colisión | IMPLEMENTADO (básico) | Pc 2D, STM y `collision_avoidance_maneuver` | Verificar el alcance fuera de encuentros terrestres y las hipótesis de covarianza. |
| AE-LCH-001 | Lanzamiento y eventos | IMPLEMENTADO (básico) | `rocket.py`, `multistage_ascent`, `ascent_event_sequence` | No implica modelos de entrada/descenso en otros cuerpos. |
| AE-LCH-002 | Ascenso y atmósfera | IMPLEMENTADO (básico) | `launch_ascent_maxq`, Monte Carlo, US76, perfil de viento tabular | US76 es terrestre; no extrapolar a Marte/Venus/Titán sin modelo y datos específicos. |
| AE-PRO-001 | Propulsión/química | IMPLEMENTADO (básico) | NASA-7/GRI-Mech embebido, equilibrio y toberas | Añadir validación por motor/ciclo/propelente y casos oficiales faltantes. |
| AE-PRO-002 | Propulsión eléctrica y bajo empuje | IMPLEMENTADO (básico) | Edelbaum, espiral RK4, optimizador de transferencias y corrección de quemado finito | Esto acredita métodos de transferencia/bajo empuje en alcance acotado, no una biblioteca completa de propulsores eléctricos, modelos de empuje/potencia/Isp variables ni integración EPS-propulsión. El empuje continuo general sigue acotado. |
| AE-GNC-001 | Dinámica de actitud | IMPLEMENTADO (básico) | `spacecraft_systems.py`, propagación y lazo Decimal, sizing de rueda | Falta caso oficial ADCS localizado; verificar acoplamiento con navegación planetaria. |
| AE-GNC-002 | Control y estimación ADCS | IMPLEMENTADO (básico) | PD saturado, gyro con sesgo/ruido y MEKF | Añadir pruebas de sensores/actuadores y escenarios de misión completos. |
| AE-STR-001 | Estructuras/FEM | IMPLEMENTADO (básico) | `fem_beam_modal_frequencies`, pandeo y cargas FEM | No implica FEM general profesional ni cobertura completa de compuestos/anisótropos. |
| AE-STR-002 | Materiales y mecanismos | IMPLEMENTADO (básico) | `MaterialSpec`, `embedded_materials`, bisagra/latch; 28 materiales MIT consistentes | Datos MIT de ambiente; faltan propiedades dependientes de temperatura y materiales excluidos. |
| AE-EPS-001 | Potencia | IMPLEMENTADO (básico) | `eps_orbit_power_profile`, `eps_distribution_network` | Añadir degradación, perfiles reales y generación para destinos/entornos distintos. |
| AE-THM-001 | Térmica | IMPLEMENTADO (básico) | Redes nodales, FEM 1D/2D y BC tabulares dependientes de T | Validación experimental/acoplada pendiente; no extrapolar propiedades sin fuente. |
| AE-ENV-001 | Radiación, plasma, charging, UV y AO | IMPLEMENTADO (básico) | `radiation_dose_gy`, `solar_wind_pressure_pa`, AP8/AE8 embebidos | El estado básico no demuestra toda la especificación: plasma/ionosfera, charging, UV, oxígeno atómico (AO), GCR/SEP, polvo y micrometeoritos requieren modelos/datos y validación específicos. |
| AE-TEL-001 | Presupuesto de enlace | IMPLEMENTADO (básico) | `forward_budget`, ACM, FSOC y `regenerative_transponder_budget` | Extender a geometría interplanetaria, tiempo de luz y enlaces relay. |
| AE-TEL-002 | RF, antenas y ruido | IMPLEMENTADO | Patrones/ganancias, TWTA Saleh y Friis en cascada | Verificar patrones completos, polarización y casos de espacio profundo. |
| AE-TEL-003 | ACM/estándares | IMPLEMENTADO (básico) | DVB-S2X y DVB-S2 con tablas ETSI versionadas | DVB-RCS2/CCSDS no están cubiertos por tablas oficiales embebidas según reconciliación. |
| AE-TEL-004 | Interferencia/coexistencia | PARCIAL | `carrier_interference_budget`, C/I y C/(N+I) | Falta caso oficial compuesto y cobertura integral de escenarios. |
| AE-OPT-001 | Enlace óptico/PAT | IMPLEMENTADO (básico) | Presupuesto FSOC, PAT, tracking y fading Rytov | Régimen fuerte y ajuste/validación adicional pendientes. |
| AE-GNSS-001 | GNSS/INS/PNT | IMPLEMENTADO (básico) | Pseudodistancias, DOP, strapdown y EKF 9D/15D, observabilidad | GNSS terrestre no demuestra navegación óptica, landmarks o PNT planetario. |
| AE-NET-001 | Redes multi-órbita, ISL, routing, DTN y QoS | IMPLEMENTADO (básico) | `dtn_route_bundles`, QoS, scheduling y factibilidad por ventana | La evidencia citada no demuestra aún una red multi-órbita/ISL completa, handover, diversidad geográfica ni resiliencia extremo a extremo. El planificador y garantías tienen límites de escala/capacidad declarados. |
| AE-GND-001 | Segmento terreno/contactos | IMPLEMENTADO (básico) | `ground.py`, contactos y scheduling exacto acotado | No demuestra horizonte con relieve/DEM ni red interplanetaria completa. |
| AE-OPS-001 | Operaciones | IMPLEMENTADO (básico) | `mission_operations_simulation` | Verificar secuencias coordinadas orbitador/lander/rover/relay. |
| AE-REL-001 | FMEA/FMECA, FTA, disponibilidad y fault injection | IMPLEMENTADO (básico) | `mission_reliability`, FTA y `fmea_table` | FMEA tabular y FTA no demuestran por sí solos FMECA, disponibilidad completa ni integración de fault injection en todas las arquitecturas. Se requieren datos de tasa/fuente y revisión de dominio. |
| AE-SIM-001 | Simulación/co-simulación | IMPLEMENTADO (básico) | `coupled_cosimulation`, presets EPS-térmico y ops-actitud-enlace | Los presets no equivalen a acoplamiento físico completo de cada especialidad. |
| AE-SIM-002 | Monte Carlo/replay | IMPLEMENTADO | Monte Carlo orbital determinista y replay E0 | Extender incertidumbre multi-cuerpo, atmósfera, sensores y visualización percentil. |
| AE-VV-001 | Verificación/validación | IMPLEMENTADO | Puertas A-01…A-07, oráculos y benchmarks | CI no disponible en el corte; las puertas A-01…A-07 siguen NO CERTIFICADO. |
| AE-UI-001 | Interfaz/Workbench | IMPLEMENTADO (básico) | Paneles por familia, Workbench, globo/visor WebGL `globe3d_demo.html` | No prueba el sistema visual completo de §9.33 ni todas las escenas y exports. |
| AE-REP-001 | Informes | IMPLEMENTADO (básico) | `mission_report_markdown`, `mission_full_report_markdown` | Verificar figuras reproducibles, formatos exportados y metadatos de todos los dominios. |

**Fuente normativa del estado y evidencia detallada:** [AEROSPACE_SPEC_RECONCILIACION.md](AEROSPACE_SPEC_RECONCILIACION.md).  
**Inventario de certificación:** [AEROSPACE_CERTIFICACION_A01_A03.md](AEROSPACE_CERTIFICACION_A01_A03.md), [AEROSPACE_CERTIFICACION_A04_A07.md](AEROSPACE_CERTIFICACION_A04_A07.md). Las puertas de certificación siguen NO CERTIFICADO según el corte auditado.


## 3.1. Trazabilidad de seis dimensiones para los 54 requisitos AE-*

Esta tabla hace explícitas las seis dimensiones exigidas por §9.31. **POR AUDITAR** no significa que la capacidad no exista: significa que esta revisión no ha podido enlazar evidencia concreta de esa dimensión. Las referencias a TR-* indican cobertura normativa/visual esperada, no prueba de implementación.

| ID | Especificación | Motor / contrato | UI / flujo | Visualización | Verificación | Evidencia y estado / brecha |
|---|---|---|---|---|---|
| AE-SYS-001 | AEROSPACE_LAB.md §9.30 | `src/academic_core/domain/circuits/orbital/system_model.py`, `mission.py` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-064, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Comprobar que los contratos de sistema se propagan a UI, exportación y modelos multi-cuerpo. |
| AE-SYS-002 | AEROSPACE_LAB.md §9.30 | `tools/aero_spec_matrix.py`, `docs/labs/AEROSPACE_SPEC_MATRIX.json`, `tests/test_aero_system_model.py` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-064, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO; El generador acredita la matriz de requisitos; la gestión completa de requisitos, relaciones, cambios y aceptación sigue necesitando comprobarse como flujo de producto. §9.31 y los 19 IDs de §9.34 aún no están incorporados al generador/catálogo maestro. |
| AE-SYS-003 | AEROSPACE_LAB.md §9.30 | `system_model.py`: `mission_rollup`, `mission_fleet_rollup`, `mission_fleet_rollup_from_dicts`; solver `mission_fleet_ui` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-064, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Verificar intercambio real de resultados entre todos los subsistemas y estados de flota en Workbench. |
| AE-SYS-004 | AEROSPACE_LAB.md §9.30 | `ProvenanceEntry`, `tools/aero_provenance_registry.py`, `AEROSPACE_PROVENANCE_REGISTRY.json` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-064, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Exigir procedencia por dataset/cuerpo/kernel, época, licencia y checksum. |
| AE-ORB-001 | AEROSPACE_LAB.md §9.30 | `earth_attitude.py`, `calendar_dates.py`; IAU 1980 | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-009…016, 039…041, 069; TR-VIS-012…013, 029…030 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO; El contrato exige transformaciones completas y rigurosas: IAU 2000A/2006, escalas de tiempo y transformaciones generales/planetarias no quedan cubiertas por el estado terrestre actual. |
| AE-ORB-002 | AEROSPACE_LAB.md §9.30 | Pila de fuerzas/RK4, SGP4, optimizador bielíptico, porkchop Lambert | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-009…016, 039…041, 069; TR-VIS-012…013, 029…030 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (ORÁCULO); Añadir evidencia específica de N-body planetario, SPICE y escenarios multi-cuerpo; no heredar el oráculo terrestre. |
| AE-ORB-003 | AEROSPACE_LAB.md §9.30 | `cr3bp_collinear_points`, `cr3bp_propagate`, invariante de Jacobi | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-009…016, 039…041, 069; TR-VIS-012…013, 029…030 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (ORÁCULO); Trazar ER3BP, órbitas halo/Lissajous/manifolds y transferencias multi-cuerpo por separado. |
| AE-ORB-004 | AEROSPACE_LAB.md §9.30 | EKF secuencial escalar de rangos y OD batch | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-009…016, 039…041, 069; TR-VIS-012…013, 029…030 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (ORÁCULO); El filtro secuencial multimedida sigue declarado ausente; ampliar a observables radiométricos/ópticos cuando proceda. |
| AE-ORB-005 | AEROSPACE_LAB.md §9.30 | Pc 2D, STM y `collision_avoidance_maneuver` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-009…016, 039…041, 069; TR-VIS-012…013, 029…030 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Verificar el alcance fuera de encuentros terrestres y las hipótesis de covarianza. |
| AE-LCH-001 | AEROSPACE_LAB.md §9.30 | `rocket.py`, `multistage_ascent`, `ascent_event_sequence` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-014, 033; TR-PLN-018…021, 049…052 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); No implica modelos de entrada/descenso en otros cuerpos. |
| AE-LCH-002 | AEROSPACE_LAB.md §9.30 | `launch_ascent_maxq`, Monte Carlo, US76, perfil de viento tabular | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-014, 033; TR-PLN-018…021, 049…052 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); US76 es terrestre; no extrapolar a Marte/Venus/Titán sin modelo y datos específicos. |
| AE-PRO-001 | AEROSPACE_LAB.md §9.30 | NASA-7/GRI-Mech embebido, equilibrio y toberas | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Añadir validación por motor/ciclo/propelente y casos oficiales faltantes. |
| AE-PRO-002 | AEROSPACE_LAB.md §9.30 | Edelbaum, espiral RK4, optimizador de transferencias y corrección de quemado finito | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Esto acredita métodos de transferencia/bajo empuje en alcance acotado, no una biblioteca completa de propulsores eléctricos, modelos de empuje/potencia/Isp variables ni integración EPS-propulsión. El empuje continuo general sigue acotado. |
| AE-GNC-001 | AEROSPACE_LAB.md §9.30 | `spacecraft_systems.py`, propagación y lazo Decimal, sizing de rueda | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-016, 023, 028; TR-PLN-035, 061, 074 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Falta caso oficial ADCS localizado; verificar acoplamiento con navegación planetaria. |
| AE-GNC-002 | AEROSPACE_LAB.md §9.30 | PD saturado, gyro con sesgo/ruido y MEKF | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-016, 023, 028; TR-PLN-035, 061, 074 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Añadir pruebas de sensores/actuadores y escenarios de misión completos. |
| AE-STR-001 | AEROSPACE_LAB.md §9.30 | `fem_beam_modal_frequencies`, pandeo y cargas FEM | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-017, 030, 032, 065…066 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); No implica FEM general profesional ni cobertura completa de compuestos/anisótropos. |
| AE-STR-002 | AEROSPACE_LAB.md §9.30 | `MaterialSpec`, `embedded_materials`, bisagra/latch; 28 materiales MIT consistentes | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-017, 030, 032, 065…066 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Datos MIT de ambiente; faltan propiedades dependientes de temperatura y materiales excluidos. |
| AE-EPS-001 | AEROSPACE_LAB.md §9.30 | `eps_orbit_power_profile`, `eps_distribution_network` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-018, 032, 067; TR-PLN-024, 070 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Añadir degradación, perfiles reales y generación para destinos/entornos distintos. |
| AE-THM-001 | AEROSPACE_LAB.md §9.30 | Redes nodales, FEM 1D/2D y BC tabulares dependientes de T | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-019, 032, 067; TR-PLN-020, 050, 070 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Validación experimental/acoplada pendiente; no extrapolar propiedades sin fuente. |
| AE-ENV-001 | AEROSPACE_LAB.md §9.30 | `radiation_dose_gy`, `solar_wind_pressure_pa`, AP8/AE8 embebidos | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-029, 055, 070…071; TR-VIS-020 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); El estado básico no demuestra toda la especificación: plasma/ionosfera, charging, UV, oxígeno atómico (AO), GCR/SEP, polvo y micrometeoritos requieren modelos/datos y validación específicos. |
| AE-TEL-001 | AEROSPACE_LAB.md §9.30 | `forward_budget`, ACM, FSOC y `regenerative_transponder_budget` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Extender a geometría interplanetaria, tiempo de luz y enlaces relay. |
| AE-TEL-002 | AEROSPACE_LAB.md §9.30 | Patrones/ganancias, TWTA Saleh y Friis en cascada | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO; Verificar patrones completos, polarización y casos de espacio profundo. |
| AE-TEL-003 | AEROSPACE_LAB.md §9.30 | DVB-S2X y DVB-S2 con tablas ETSI versionadas | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); DVB-RCS2/CCSDS no están cubiertos por tablas oficiales embebidas según reconciliación. |
| AE-TEL-004 | AEROSPACE_LAB.md §9.30 | `carrier_interference_budget`, C/I y C/(N+I) | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; PARCIAL; Falta caso oficial compuesto y cobertura integral de escenarios. |
| AE-OPT-001 | AEROSPACE_LAB.md §9.30 | Presupuesto FSOC, PAT, tracking y fading Rytov | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Régimen fuerte y ajuste/validación adicional pendientes. |
| AE-GNSS-001 | AEROSPACE_LAB.md §9.30 | Pseudodistancias, DOP, strapdown y EKF 9D/15D, observabilidad | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-016, 023, 028; TR-PLN-035, 061, 074 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); GNSS terrestre no demuestra navegación óptica, landmarks o PNT planetario. |
| AE-NET-001 | AEROSPACE_LAB.md §9.30 | `dtn_route_bundles`, QoS, scheduling y factibilidad por ventana | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-PLN-030…034, 056…060, 071…073; TR-VIS-021…024, 031…032 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); La evidencia citada no demuestra aún una red multi-órbita/ISL completa, handover, diversidad geográfica ni resiliencia extremo a extremo. El planificador y garantías tienen límites de escala/capacidad declarados. |
| AE-GND-001 | AEROSPACE_LAB.md §9.30 | `ground.py`, contactos y scheduling exacto acotado | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); No demuestra horizonte con relieve/DEM ni red interplanetaria completa. |
| AE-OPS-001 | AEROSPACE_LAB.md §9.30 | `mission_operations_simulation` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Verificar secuencias coordinadas orbitador/lander/rover/relay. |
| AE-REL-001 | AEROSPACE_LAB.md §9.30 | `mission_reliability`, FTA y `fmea_table` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-027, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); FMEA tabular y FTA no demuestran por sí solos FMECA, disponibilidad completa ni integración de fault injection en todas las arquitecturas. Se requieren datos de tasa/fuente y revisión de dominio. |
| AE-SIM-001 | AEROSPACE_LAB.md §9.30 | `coupled_cosimulation`, presets EPS-térmico y ops-actitud-enlace | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-028, 033, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Los presets no equivalen a acoplamiento físico completo de cada especialidad. |
| AE-SIM-002 | AEROSPACE_LAB.md §9.30 | Monte Carlo orbital determinista y replay E0 | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-028, 033, 069 | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO; Extender incertidumbre multi-cuerpo, atmósfera, sensores y visualización percentil. |
| AE-VV-001 | AEROSPACE_LAB.md §9.30 | Puertas A-01…A-07, oráculos y benchmarks | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO; CI no disponible en el corte; las puertas A-01…A-07 siguen NO CERTIFICADO. |
| AE-UI-001 | AEROSPACE_LAB.md §9.30 | Paneles por familia, Workbench, globo/visor WebGL `globe3d_demo.html` | Workbench/paneles citados en reconciliación; verificar rutas, acciones, estados y alcance real. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); No prueba el sistema visual completo de §9.33 ni todas las escenas y exports. |
| AE-REP-001 | AEROSPACE_LAB.md §9.30 | `mission_report_markdown`, `mission_full_report_markdown` | POR AUDITAR: pantalla, panel, flujo de entrada/salida y control UI consumidor. | TR-VIS-001…079 (aplicabilidad por concretar) | POR AUDITAR: enlazar pruebas nominales, límites, entradas inválidas y resultado reproducible específicos del requisito. | AEROSPACE_SPEC_RECONCILIACION.md; IMPLEMENTADO (básico); Verificar figuras reproducibles, formatos exportados y metadatos de todos los dominios. |
| AE-ENV-002 | AEROSPACE_LAB.md §9.34 | Procedencia genérica en `system_model.py`; no se identifica catálogo planetario integral | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Catálogo extensible de cuerpos planetarios, lunas y menores con procedencia; relación TR-PLN-001…008 |
| AE-ORB-006 | AEROSPACE_LAB.md §9.34 | Marcos orbitales/terrestres parciales; no catálogo de marcos planetarios completo | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Selección de cuerpo central, sistema barycéntrico y marcos body-fixed; relación TR-PLN-009 |
| AE-ORB-007 | AEROSPACE_LAB.md §9.34 | Pila de fuerzas/RK4, SGP4 y efeméride solar NOAA DSD; SPICE/N-body planetario general no demostrados | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Efemérides multi-cuerpo y propagación N-body con fidelidad declarada; relación TR-PLN-010, 011, 013 |
| AE-ORB-008 | AEROSPACE_LAB.md §9.34 | `cr3bp_collinear_points`, `cr3bp_propagate`; historial de desarrollo halo requiere verificación de estado actual | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL/ORÁCULO; CR3BP/ER3BP, Lagrange, órbitas y transferencias multi-cuerpo; relación TR-PLN-012, 015 |
| AE-PLN-001 | AEROSPACE_LAB.md §9.34 | US76/ascenso terrestre no cubren EDL planetario | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Atmósfera, entrada, descenso, aerocaptura y aterrizaje por cuerpo; relación TR-PLN-017…021 |
| AE-PLN-002 | AEROSPACE_LAB.md §9.34 | Globo terrestre, sombra/terminador; no DEM/rover/terreno planetario demostrado | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Terreno, superficie, movilidad, iluminación y rover/lander; relación TR-PLN-022…026 |
| AE-PLN-003 | AEROSPACE_LAB.md §9.34 | Modelo de misión, flota y co-simulación; no catálogo de escenarios de exploración | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Arquitecturas flyby, orbiter, lander, rover, relay y sample return; relación TR-PLN-027, 028, 036, 038 |
| AE-DSC-001 | AEROSPACE_LAB.md §9.34 | Presupuestos RF/ópticos y geometría terrestre; light-time iterativo no evidenciado | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | No aplica visualización directa demostrada; comprobar si procede. | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Enlaces interplanetarios con light-time, Doppler, ocultación y geometría variable; relación TR-PLN-030…033 |
| AE-DSC-002 | AEROSPACE_LAB.md §9.34 | DTN/QoS/scheduling existentes con límites | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-PLN-034, TR-VIS-024 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Redes de espacio profundo, relay, contactos discontinuos y DTN; relación TR-PLN-034, TR-VIS-024 |
| AE-VIS-001 | AEROSPACE_LAB.md §9.34 | UI y visor WebGL terrestre; sincronización transversal no demostrada | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-001…008, 029, 034, 038 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Motor visual científico 2D/3D sincronizado y desacoplado del cálculo; relación TR-VIS-001…008, 029, 034, 038 |
| AE-VIS-002 | AEROSPACE_LAB.md §9.34 | Evidencia distribuida en paneles; inventario completo y exportación científica no demostrados | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-001…011 | POR AUDITAR: asociar tests y oráculos independientes concretos. | POR AUDITAR; Gráficas 2D interactivas con unidades, ejes, cursores y exportación; relación TR-VIS-001…011 |
| AE-VIS-003 | AEROSPACE_LAB.md §9.34 | Globo texturizado Tierra + WebGL verificado por píxeles | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-029…031 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Globo/escena 3D con cuerpos, órbitas, marcos, capas, escalas y geometría; relación TR-VIS-029…031 |
| AE-VIS-004 | AEROSPACE_LAB.md §9.34 | `satcom/link_diagram.py` y SVG de enlace; editor general no evidenciado | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-032 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Dibujos técnicos y diagramas editables multi-dominio; relación TR-VIS-032 |
| AE-VIS-005 | AEROSPACE_LAB.md §9.34 | Globo giratorio/actualización de trayectoria no demuestra controles temporales completos | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-033 | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Animación temporal reproducible; relación TR-VIS-033 |
| AE-VIS-006 | AEROSPACE_LAB.md §9.34 | Workbench e historial persistente; selección cruzada/layout guardable no evidenciados | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-034 | POR AUDITAR: asociar tests y oráculos independientes concretos. | NO EVIDENCIADO; Paneles coordinados y layouts guardables; relación TR-VIS-034 |
| AE-VIS-007 | AEROSPACE_LAB.md §9.34 | Informes Markdown y SVG de diagramas; PDF/PNG/CSV con metadatos de figura por auditar | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-007, 035, 040 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Exportación vectorial/raster con metadatos y trazabilidad; relación TR-VIS-007, 035, 040 |
| AE-VIS-008 | AEROSPACE_LAB.md §9.34 | Test pixel-wise WebGL y tests de motor; suite visual transversal no evidenciada | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-036…039 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Pruebas científicas, visuales, accesibilidad y rendimiento; relación TR-VIS-036…039 |
| AE-VIS-009 | AEROSPACE_LAB.md §9.34 | Monte Carlo orbital/lanzamiento y benchmarks de sensibilidad; vistas por todos los dominios no demostradas | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-005, 011, 028 | POR AUDITAR: asociar tests y oráculos independientes concretos. | PARCIAL; Vistas de incertidumbre, dispersión y sensibilidad; relación TR-VIS-005, 011, 028 |
| AE-VIS-010 | AEROSPACE_LAB.md §9.34 | Convenciones parciales; auditoría transversal pendiente | POR AUDITAR: identificar panel/flujo UI; no inferirlo por el motor vecino. | TR-VIS-001, 002, 029, 036, 037 | POR AUDITAR: asociar tests y oráculos independientes concretos. | POR AUDITAR; Símbolos, escalas, proyecciones y paletas consistentes/no engañosas; relación TR-VIS-001, 002, 029, 036, 037 |

**Regla de cierre:** una fila AE-* no se cierra por tener un símbolo de motor. Debe enlazar la ruta y símbolo exactos, el flujo UI, la vista/dataset cuando aplique, tests de dominio y límites, oráculo o fuente oficial, tolerancias y evidencia versionada. Las dimensiones no aplicables deben marcarse NA con justificación.

## 4. Trazabilidad de exploración planetaria y multi-cuerpo (§9.32)

Las filas TR-PLN-* descomponen las obligaciones normativas de §9.32. Los estados de esta sección son conservadores: se asignan por evidencia disponible en los documentos canónicos revisados. **POR AUDITAR** significa que hay que buscar implementación específica antes de cerrar la fila.

| ID trazabilidad | Spec / capacidad exigida | Motor o datos que deben trazarse | UI / visualización exigida | Verificación y evidencia mínima | Estado al corte / brecha |
|---|---|---|---|---|---|
| TR-PLN-001 | Catálogo del Sol y entorno heliocéntrico | Catálogo de cuerpo, GM/masa/radio, rotación, efemérides y fuente | Selección de Sol y escena heliocéntrica | Dataset versionado, checksum, época y comparación con efemérides | NO EVIDENCIADO como catálogo integral; existe efeméride solar NOAA DSD en el historial, no demuestra catálogo/heliosfera completo. |
| TR-PLN-002 | Planetas terrestres: Mercurio, Venus, Tierra y Marte | Fichas por cuerpo, gravedad, forma, rotación, atmósfera y topografía | Globe/escena seleccionable por cuerpo | Casos por cuerpo y verificación de constantes/datasets | NO EVIDENCIADO; Tierra tiene modelos orbitales/visualización, no catálogo planetario equivalente. |
| TR-PLN-003 | Gigantes gaseosos/helados y sistemas de anillos | Datos de Júpiter, Saturno, Urano, Neptuno, magnetosferas y anillos | Escenas planeta-lunas-anillos con escala declarada | Efemérides, geometría, unidades y fuente | NO EVIDENCIADO. |
| TR-PLN-004 | Planetas enanos y TNO | Catálogo Plutón, Ceres, Eris, Haumea, Makemake y otros | Selección y trazas heliocéntricas | Dataset con procedencia y cobertura temporal | NO EVIDENCIADO. |
| TR-PLN-005 | Lunas y sistemas naturales | Catálogo Luna, Fobos/Deimos, lunas jovianas/saturnianas, Tritón, etc. | Escena de sistema natural y referencias locales | Casos de órbita/rotación/GM por cuerpo | NO EVIDENCIADO. |
| TR-PLN-006 | Asteroides, NEO, troyanos, cometas, KBO e interestelares | Importación de elementos/efemérides y clasificación de objetos | Trayectorias/encuentros y selección de objetos | Validación contra fuente astronómica versionada | NO EVIDENCIADO como capacidad general. |
| TR-PLN-007 | Sistemas binarios, cuerpos irregulares y rotación no principal | Modelo binario, poliédrico/armónico, actitud/rotación | Geometría irregular y campo gravitatorio | Casos analíticos y comparación con soluciones publicadas | NO EVIDENCIADO. |
| TR-PLN-008 | Catálogo extensible y cuerpos personalizados/ficticios | CRUD/versionado de cuerpo; esquema de datos medidos, estimados, derivados y supuestos | Editor de ficha, validación y selector | Test de importación/exportación, checksum, migración y round-trip | NO EVIDENCIADO. |
| TR-PLN-009 | Marcos heliocéntricos, planetocéntricos, selenocéntricos, barycéntricos, topocéntricos, body-fixed e inerciales | Transformaciones, origen, orientación, época, escalas de tiempo y constantes | Mostrar ejes, marco y época en todas las vistas | Puntos de referencia conocidos y transformaciones ida/vuelta | PARCIAL: hay marcos/astrometría y Tierra; cobertura universal y body-fixed planetaria no demostrada. |
| TR-PLN-010 | Dos cuerpos, cónicas parcheadas, N-body y modelos multi-cuerpo | Integradores, fuerzas, masas, condiciones iniciales, paso/tolerancias | Comparación de propagadores y trayectorias | Casos de conservación, convergencia y comparación independiente | PARCIAL: dos cuerpos/RK4 y CR3BP existen; N-body general y cónicas parcheadas completas no demostrados. |
| TR-PLN-011 | Efemérides planetarias/lunares y kernels SPICE | Cargador SPICE, kernels, metadatos, marcos, cobertura temporal | Selector de kernel y época; inspección de procedencia | Tests de cobertura, checksum y comparación con SPICE Toolkit | NO EVIDENCIADO; no inferir SPICE por existir efemérides o SGP4. |
| TR-PLN-012 | Puntos Lagrange, halo, Lissajous, Lyapunov, manifolds, ER3BP y transferencias de baja energía | Solvers de órbitas periódicas, continuación, monodromía y variedades | Marcos rotatorios, manifolds y superficies de velocidad cero | Residuo de periodicidad, Jacobi, estabilidad y oráculo independiente | PARCIAL/ORÁCULO: CR3BP colineal y propagación existen; el historial registra desarrollo de halo, pero verificar estado vigente, ramas y alcance antes de cerrar Lissajous/manifolds. |
| TR-PLN-013 | Perturbaciones: armónicos, terceros cuerpos, SRP, arrastre, mareas y fuerzas no gravitatorias | Modelos de fuerza configurables y procedencia de coeficientes | Desglose de aceleraciones/energía y comparación de modelos | Tests por fuerza, convergencia y benchmark independiente | PARCIAL: pila de fuerzas y J2/otros alcances orbitales; cobertura general de todos los términos no demostrada. |
| TR-PLN-014 | Binarios/irregulares con modelos poliédricos o armónicos | Solver de gravedad irregular, malla/armónicos y rotación | Campo, equipotenciales y trayectorias próximas | Comparación con solución de referencia | NO EVIDENCIADO. |
| TR-PLN-015 | Flybys, asistencias, resonancias, capturas, escapes e inserciones | Diseño de trayectoria y eventos con geometría multi-cuerpo | Diagrama de encuentro, B-plane, energía y Δv | Casos por tipo de maniobra y verificación independiente | PARCIAL: Lambert, B-plane y CR3BP existentes; catálogo de maniobras planetarias completas no demostrado. |
| TR-PLN-016 | Covarianza, incertidumbre de efemérides y dispersión | Propagación de covarianza y Monte Carlo multi-cuerpo | Nubes, bandas, elipses y percentiles | Semillas reproducibles, cobertura estadística y oráculo | PARCIAL: Monte Carlo orbital/covarianza existen; efemérides multi-cuerpo y sensibilidad planetaria no evidenciadas. |
| TR-PLN-017 | Atmósferas específicas por cuerpo | Perfiles de presión, densidad, temperatura, composición, viento e incertidumbre | Perfiles verticales y mapas/escenas por cuerpo | Comparación con fuentes atmosféricas oficiales por planeta | NO EVIDENCIADO; US76 terrestre no satisface esta fila. |
| TR-PLN-018 | Entrada, aerocaptura, aerofrenado y calentamiento | Dinámica 6DOF/3DOF, aerodinámica, aero-termal y cargas | Trayectoria, Mach, q, g, flujo/calor y envolvente | Casos de referencia por cuerpo y sensibilidad | NO EVIDENCIADO como capacidad planetaria; el ascenso terrestre no equivale a EDL. |
| TR-PLN-019 | Paracaídas, descenso propulsado y guiado terminal | Despliegue, modelos de paracaídas, propulsión y guiado | Secuencia de descenso y estado del vehículo | Casos de aterrizaje de referencia con tolerancias | NO EVIDENCIADO. |
| TR-PLN-020 | Escudos térmicos, aeroshell y geometría de vehículo | Geometría, materiales, cargas térmicas y aerodinámicas | Secciones/forma y mapa de flujo/calor | Validación con caso publicado/experimental | NO EVIDENCIADO; materiales y FEM existentes no implican modelo aero-térmico de escudo. |
| TR-PLN-021 | Dispersión de navegación, atmósfera, masa y aerodinámica en EDL | Monte Carlo acoplado con variables correlacionadas | Nubes de trayectorias, CDF y probabilidad de aterrizaje | Semillas, sensibilidad y métricas de éxito | NO EVIDENCIADO para EDL planetario. |
| TR-PLN-022 | Lander, rover, saltador y plataforma fija | Modelos de vehículo, movilidad, potencia, térmica y operaciones | Modelo de superficie, ruta y estado del vehículo | Casos de movilidad y operación por entorno | NO EVIDENCIADO. |
| TR-PLN-023 | Terreno, regolito, pendiente, obstáculos y tracción | DEM/mallas, modelo de contacto y movilidad con fidelidad declarada | Mapa de riesgo, pendientes, obstáculos y ruta | Pruebas geométricas y datos topográficos con resolución declarada | NO EVIDENCIADO. |
| TR-PLN-024 | Iluminación, sombras, día/noche, eclipses, temperatura de superficie y ventanas de energía | Modelo solar local, orientación, sombra, balance térmico y perfil EPS | Mapas de iluminación/temperatura, evolución temporal y ventanas de generación/consumo | Oráculo geométrico, balance térmico y energético por cuerpo | PARCIAL: sombra/terminador en escena terrestre; no demuestra temperatura, terreno ni ventanas energéticas de cualquier cuerpo. |
| TR-PLN-025 | Comunicaciones desde superficie con relieve y horizonte local | LOS sobre DEM, ocultación por horizonte/topografía y ventanas de contacto | Mapa de horizonte, ventanas y enlaces | Casos topográficos y validación de línea de vista | NO EVIDENCIADO; LOS geométrico terrestre no cubre relieve ni ocultación topográfica. |
| TR-PLN-026 | Selección de lugar y zonas seguras | Restricciones de pendiente, riesgo, iluminación y accesibilidad | Mapa de idoneidad con capas | Dataset trazable, reglas explícitas y casos de referencia | NO EVIDENCIADO. |
| TR-PLN-027 | Muestreo, almacenamiento, transferencia y retorno de muestras | Estados/masa, contenedores, etapas y secuencias de misión | Diagrama de flujo de muestras y timeline | Conservación de masa y pruebas de secuencia | NO EVIDENCIADO. |
| TR-PLN-028 | Operaciones coordinadas orbitador-lander-rover-relay | Modelo de misión multi-vehículo y recursos compartidos | Timeline coordinado y topología de enlaces | Replay determinista y casos end-to-end | PARCIAL: flota y co-simulación de algunos sectores existen; escenario de exploración completo no evidenciado. |
| TR-PLN-029 | Entorno espacial/heliogeofísica: GCR, SEP, plasma, magnetosferas, polvo, UV, charging y erosión | Modelos por cuerpo y trayectoria, datasets y dosimetría | Mapas de flujo/dosis/campo y exposición acumulada | Fuentes científicas versionadas y comparación por régimen | PARCIAL: AP8/AE8, dosis y viento solar en alcance acotado; resto no demostrado. |
| TR-PLN-030 | Telecom interplanetaria con tiempo de luz iterativo | Geometría variable, tiempo de emisión/recepción, solución iterativa | Timeline de ida/vuelta y geometría del enlace | Casos analíticos y comparación con efemérides | NO EVIDENCIADO; presupuestos de enlace existentes no demuestran light-time iterativo. |
| TR-PLN-031 | Doppler, range, range-rate y radiometría una/dos vías | Observable radiométrico y modelo de reloj/retardo | Series Doppler/range y residuos | Comparación con casos de navegación radiométrica | NO EVIDENCIADO como cadena completa. |
| TR-PLN-032 | Ocultación solar/planetaria/lunar, por relieve y conjunción | Geometría de ocultación con radios, DEM/relieve, cuerpos y época | Mapas de visibilidad, contactos y ventanas de ocultación | Casos geométricos conocidos por cuerpo y perfil topográfico | PARCIAL: sombra/eclipses y LOS terrestre; ocultación interplanetaria y por relieve no demostradas de forma general. |
| TR-PLN-033 | Enlaces RF/ópticos y PAT entre nave, Tierra, superficie, terminales terrestres y relay | Presupuestos por tramo: geometría, pérdidas de espacio libre/atmósfera, polarización, turbulencia óptica en terminales terrestres, antenas, ruido, potencia, codificación, tasa y disponibilidad | Diagrama E2E y escena con haces/nodos | Casos por topología y régimen atmosférico; oráculo de presupuesto y disponibilidad | PARCIAL: RF/FSOC y cadena regenerativa existen; turbulencia terminal, polarización y cadena interplanetaria completa no demostradas. |
| TR-PLN-034 | Redes de espacio profundo, scheduling, handover, diversidad y DTN | Contactos discontinuos, capacidad, colas, QoS y resiliencia | Topología por época, timeline, latencia y colas | Casos de ventanas, conflictos y garantías | PARCIAL: DTN/QoS/scheduling implementados con límites; red interplanetaria y handover integral por auditar. |
| TR-PLN-035 | Navegación radiométrica, óptica, landmarks, imágenes, terreno, posición en superficie y fusión de sensores | Filtros, sensores, mapas, landmarks y estimación de pose/posición con fusión multimodal | Residuos, trayectoria, mapa, pose/posición superficial y covarianza | Dataset de imagen/landmark/superficie y benchmark independiente por modalidad | PARCIAL: GNSS/INS y OD por rangos; navegación óptica/terreno y posición superficial fusionada no evidenciadas. |
| TR-PLN-036 | Arquitecturas flyby, orbiter, lander, rover, impactador, relay, observatorio, formación, constelación, sample return e ISM | Plantillas/contratos de arquitectura y modelos por vehículo | Árbol de misión y diagrama de contexto | Escenario de referencia reproducible por arquitectura | PARCIAL: modelo de misión/flota existe; catálogo completo de arquitecturas no demostrado. |
| TR-PLN-037 | Protección planetaria, contaminación directa/inversa, disposición final y residuos | Registro de requisitos, restricciones y evidencias; no certificador automático | Checklist de misión, trazabilidad y expediente | Revisión documental y fuente normativa vigente | NO EVIDENCIADO. |
| TR-PLN-038 | Misiones de referencia: Mercurio, Venus, Marte, Júpiter, Saturno, Urano/Neptuno, Plutón/TNO, NEO, cometa, Luna, luna helada, sample return, Sol e ISM | Escenarios con geometría, datos, modelos, requisitos y métricas | Vistas general/detalle/cuantitativa por misión | Caso de aceptación y nivel de fidelidad por escenario | NO EVIDENCIADO como suite de escenarios. |
| TR-PLN-039 | F0 conceptual y F1 analítico | Metadatos de fidelidad por cálculo | Badge/etiqueta de nivel y explicación de hipótesis | Tests de propagación del nivel en resultados e informes | POR AUDITAR: el spec define niveles; verificar implementación end-to-end. |
| TR-PLN-040 | F2 numérico y F3 efemérides/datos | Datos versionados, integradores y kernels/datasets | Mostrar fuente, versión, época y cobertura | Reproducibilidad y verificación de datos | PARCIAL: existen modelos numéricos y procedencia; SPICE/datasets planetarios no evidenciados. |
| TR-PLN-041 | F4 validado y F5 alta fidelidad específica | Benchmark independiente, incertidumbre y revisión técnica | Presentación del régimen y límites | Tolerancias, informe de revisión y evidencia reproducible | NO EVIDENCIADO como sistema general de clasificación; no inferir por una visualización. |

## 5. Trazabilidad del sistema visual científico (§9.33)

| ID trazabilidad | Spec / capacidad visual | Datos y componente que deben conectarse | Pruebas requeridas | Estado al corte / brecha |
|---|---|---|---|---|
| TR-VIS-001 | Títulos, magnitudes, unidades, ejes, marco, época, escala y leyenda en cada vista | Metadatos del resultado y componente gráfico | Tests de metadatos obligatorios y unidades | POR AUDITAR en todas las familias. |
| TR-VIS-002 | Diferenciar medido, calculado, referencia, aproximación e incertidumbre | Tipos de serie/capa y procedencia | Test de estilos/leyenda y no confusión de categorías | NO EVIDENCIADO como convención transversal. |
| TR-VIS-003 | Zoom, pan, autoscale, selección de rango y cursores | Motor de gráficas 2D | Pruebas de interacción y límites | POR AUDITAR; la existencia de gráficas no acredita todos los controles. |
| TR-VIS-004 | Inspección de coordenadas, puntos, anotaciones y eventos | Modelo de datos y selección | Pruebas de valores exactos y eventos | POR AUDITAR. |
| TR-VIS-005 | Comparación de ejecuciones, referencias y tolerancias | API de comparación de resultados | Casos de referencia, bandas y tolerancias | PARCIAL: benchmarks existen; UI comparativa común no evidenciada. |
| TR-VIS-006 | Cambio de escala/unidad y activar series | Estado de presentación desacoplado de los datos | Test de conversión sin mutar el resultado | POR AUDITAR. |
| TR-VIS-007 | Exportación de datos y figuras con metadatos | Exportadores CSV/SVG/PDF/PNG | Round-trip y metadatos | PARCIAL: informes Markdown existen; exportación científica completa no demostrada. |
| TR-VIS-008 | Subplots sincronizados y cursores temporales | Bus de selección temporal compartido | Test de sincronización entre paneles | NO EVIDENCIADO. |
| TR-VIS-009 | Curvas XY, series temporales, multi-eje justificado, subplots, histogramas, densidad, scatter, heatmap y contornos | Componentes 2D conectados a datos | Fixtures por tipo y validación de ejes/unidades | POR AUDITAR inventario completo. |
| TR-VIS-010 | Perfiles, espectros, polares, Smith, waterfall, Sankey y presupuestos | Componentes especializados por dominio | Datos de referencia y pruebas de dominio | PARCIAL: SVG de diagramas de enlace existe; catálogo completo de gráficas no evidenciado. |
| TR-VIS-011 | Boxplots, CDF/PDF, bandas de confianza y sensibilidad | Resultados estadísticos/Monte Carlo | Semillas fijas, cobertura y percentiles | PARCIAL: Monte Carlo existe; representación y exportación completa por auditar. |
| TR-VIS-012 | Astrodinámica 2D/3D, ground track, trazas, elementos, energía, momento, Δv y encuentros | Datos orbitales del motor | Comparar posiciones, marcos y unidades con oráculo | PARCIAL: visor/globo y trazas terrestres existen; vistas multi-cuerpo completas no demostradas. |
| TR-VIS-013 | Multi-cuerpo: marcos rotatorios, Lagrange, Hill, zero-velocity, manifolds y estabilidad | CR3BP/ER3BP y solvers multi-cuerpo | Oráculos geométricos, Jacobi y periodicidad | PARCIAL: CR3BP base; todas las vistas requeridas no evidenciadas. |
| TR-VIS-014 | Lanzador: altitud, velocidad, Mach, Max-Q, aceleración, cargas, etapas y dispersión | Solvers de ascenso/Monte Carlo | Consistencia con estados del motor | PARCIAL; verificar que cada curva está conectada a la salida correcta. |
| TR-VIS-015 | Propulsión: empuje, Isp, flujo, presión, temperatura, potencia, consumo y esquema | Motores químicos/eléctricos y etapas | Balance de masa/energía y ejes | POR AUDITAR. |
| TR-VIS-016 | GNC/ADCS: actitud, error, rates, torques, estados, covarianzas, residuos y sensores | Simulación/control/MEKF | Reproducción de señales y covarianza | PARCIAL: motores existen; panel visual completo no demostrado. |
| TR-VIS-017 | Estructuras: geometría, malla, BC, cargas, deformada, tensiones, modos y frecuencia | FEM y resultados nodales | Oráculo de malla, escala de deformada y tensiones | POR AUDITAR visualización FEM integral. |
| TR-VIS-018 | EPS: unifilar, generación/consumo, SOC, tensión, corriente y potencia | Modelo EPS | Balance por bus y conservación | POR AUDITAR. |
| TR-VIS-019 | Térmica: red nodal, conductancias, temperaturas, flujos y mapas | Red térmica/FEM | Balance energético y comparación nodal | PARCIAL: modelos térmicos existen; visualizaciones requeridas no demostradas. |
| TR-VIS-020 | Entorno: mapas de radiación, partículas, plasma, campo y dosis | Modelos/datasets ambientales | Comparación de escalas y procedencia | NO EVIDENCIADO para mapa ambiental completo. |
| TR-VIS-021 | RF: cadena E2E, patrón 2D/3D, cobertura, link budget, Eb/N0, BER/FER y espectro | Satcom, antenas, diagramas | Coherencia diagrama↔modelo y valores | PARCIAL: diagramas SVG de enlace existen; resto por auditar. |
| TR-VIS-022 | Óptica: cono/FOV, apuntamiento, adquisición, tracking, spot y ventanas | FSOC/PAT | Error angular y geometría contrastados | PARCIAL: PAT/FSOC; escena integrada no evidenciada. |
| TR-VIS-023 | GNSS/PNT: sky plot, geometría, DOP, pseudodistancias, residuos y convergencia | GNSS/INS/EKF | Comparar geometría y solución numérica | POR AUDITAR. |
| TR-VIS-024 | Redes/DTN: topología temporal, contactos, rutas, capacidad, latencia y colas | Scheduler/DTN | Replay y conservación de paquetes/capacidad | PARCIAL: motor DTN existe; topología animada no demostrada. |
| TR-VIS-025 | Segmento terreno: mapa, footprints, ventanas, timeline y conflictos | Ground/contact scheduler | LOS y conflictos por estación/satélite | PARCIAL: footprints/LOS básicos; mapas y paneles coordinados por auditar. |
| TR-VIS-026 | Operaciones: timeline, telemetría, estados, alarmas, modos y replay | Ops simulation | Replay determinista y sincronización temporal | PARCIAL: simulación/timeline existe; vista coordinada no demostrada. |
| TR-VIS-027 | Fiabilidad: FTA, bloques, FMEA/FMECA, Pareto, disponibilidad y supervivencia | Reliability/FMEA | Probabilidades y jerarquía verificadas | POR AUDITAR. |
| TR-VIS-028 | Monte Carlo: nubes, histogramas, CDF, percentiles, correlaciones y sensibilidad | Resultados Monte Carlo | Semillas, estadística y exportación | PARCIAL: cálculo existe; conjunto visual completo no evidenciado. |
| TR-VIS-029 | Globo/escena 3D con cuerpos, órbitas, marcos, capas, cámara y escalas | `globe3d_demo.html`, esfera texturizada y trayectoria SGP4 | Tests pixel/geométricos; escala real/comprimida/esquemática | PARCIAL: globo terrestre texturizado y visor WebGL verificado; catálogo planetario y escalas multimodo no demostrados. |
| TR-VIS-030 | Terreno/DEM, mallas, aterrizajes, waypoints, obstáculos y rover | Datos topográficos y escena de superficie | Resolución, coordenadas y validación de malla | NO EVIDENCIADO. |
| TR-VIS-031 | Antenas, haces, conos, enlaces, estaciones, relays y nodos en 3D | Modelo de enlace y geometría de misión | Correspondencia entre nodos y link budget | NO EVIDENCIADO como escena integrada. |
| TR-VIS-032 | Diagramas editables de arquitectura, vehículo, EPS, térmico, control, RF, redes y secuencias | Modelo de diagrama estructurado/vectorial | Round-trip editable, conectores anclados y referencias cruzadas | PARCIAL: diagramas SVG de enlace existen; editor general multi-dominio no demostrado. |
| TR-VIS-033 | Animación temporal de órbitas, staging, actitud, descenso, contactos y operaciones | Estados calculados y timeline | Pausa/scrub/step y no interpolación engañosa | NO EVIDENCIADO como sistema general. |
| TR-VIS-034 | Paneles coordinados, selección cruzada y layouts guardables | Estado de selección compartido y persistencia | Test de selección entre 3D, plot, tabla y timeline | NO EVIDENCIADO. |
| TR-VIS-035 | Exportación SVG/PDF/PNG/CSV con metadatos y proyecto editable | Exportadores y modelo de figura | Reapertura, round-trip y checksum | PARCIAL: informes Markdown/diagramas SVG; formatos y metadatos completos por auditar. |
| TR-VIS-036 | Accesibilidad, paletas, teclado, contraste y alternativa tabular | Componentes UI y diseño semántico | Auditoría automatizada/manual por vista | NO EVIDENCIADO. |
| TR-VIS-037 | NaN/Inf, datos ausentes, cifras significativas y notación | Capa de presentación | Casos límite y formatos | POR AUDITAR transversalmente. |
| TR-VIS-038 | Renderizado desacoplado del cálculo numérico | Contrato de datos inmutable | Test de que render no muta resultados | POR AUDITAR. |
| TR-VIS-039 | Regresión visual, rendimiento y escala de escena | Harness visual y fixtures | Tolerancias, tamaños de escena y benchmark | PARCIAL: test pixel-wise del visor WebGL existe; batería visual completa no evidenciada. |
| TR-VIS-040 | Figuras de publicación reproducibles | Pipeline de figura e informe | Reproducir figura desde proyecto y validar pie/metadatos | NO EVIDENCIADO como pipeline completo. |

## 6. Requisitos nuevos de §9.34: trazabilidad ID por ID

Estos 19 IDs normativos están enlazados desde el catálogo y se incluyen en el bloque `additional_requirements` del JSON generado. Su estado aquí se refiere a la evidencia específica de cada ID, no al estado de un motor vecino.

| ID spec | Requisito literal resumido | Relación con trazabilidad | Evidencia que existe / referencia | Estado al corte |
|---|---|---|---|---|
| AE-ENV-002 | Catálogo extensible de cuerpos planetarios, lunas y menores con procedencia | TR-PLN-001…008 | Procedencia genérica en `system_model.py`; no se identifica catálogo planetario integral | NO EVIDENCIADO |
| AE-ORB-006 | Selección de cuerpo central, sistema barycéntrico y marcos body-fixed | TR-PLN-009 | Marcos orbitales/terrestres parciales; no catálogo de marcos planetarios completo | PARCIAL |
| AE-ORB-007 | Efemérides multi-cuerpo y propagación N-body con fidelidad declarada | TR-PLN-010, 011, 013 | Pila de fuerzas/RK4, SGP4 y efeméride solar NOAA DSD; SPICE/N-body planetario general no demostrados | PARCIAL |
| AE-ORB-008 | CR3BP/ER3BP, Lagrange, órbitas y transferencias multi-cuerpo | TR-PLN-012, 015 | `cr3bp_collinear_points`, `cr3bp_propagate`; historial de desarrollo halo requiere verificación de estado actual | PARCIAL/ORÁCULO |
| AE-PLN-001 | Atmósfera, entrada, descenso, aerocaptura y aterrizaje por cuerpo | TR-PLN-017…021 | US76/ascenso terrestre no cubren EDL planetario | NO EVIDENCIADO |
| AE-PLN-002 | Terreno, superficie, movilidad, iluminación y rover/lander | TR-PLN-022…026 | Globo terrestre, sombra/terminador; no DEM/rover/terreno planetario demostrado | NO EVIDENCIADO |
| AE-PLN-003 | Arquitecturas flyby, orbiter, lander, rover, relay y sample return | TR-PLN-027, 028, 036, 038 | Modelo de misión, flota y co-simulación; no catálogo de escenarios de exploración | PARCIAL |
| AE-DSC-001 | Enlaces interplanetarios con light-time, Doppler, ocultación y geometría variable | TR-PLN-030…033 | Presupuestos RF/ópticos y geometría terrestre; light-time iterativo no evidenciado | NO EVIDENCIADO |
| AE-DSC-002 | Redes de espacio profundo, relay, contactos discontinuos y DTN | TR-PLN-034, TR-VIS-024 | DTN/QoS/scheduling existentes con límites | PARCIAL |
| AE-VIS-001 | Motor visual científico 2D/3D sincronizado y desacoplado del cálculo | TR-VIS-001…008, 029, 034, 038 | UI y visor WebGL terrestre; sincronización transversal no demostrada | PARCIAL |
| AE-VIS-002 | Gráficas 2D interactivas con unidades, ejes, cursores y exportación | TR-VIS-001…011 | Evidencia distribuida en paneles; inventario completo y exportación científica no demostrados | POR AUDITAR |
| AE-VIS-003 | Globo/escena 3D con cuerpos, órbitas, marcos, capas, escalas y geometría | TR-VIS-029…031 | Globo texturizado Tierra + WebGL verificado por píxeles | PARCIAL |
| AE-VIS-004 | Dibujos técnicos y diagramas editables multi-dominio | TR-VIS-032 | `satcom/link_diagram.py` y SVG de enlace; editor general no evidenciado | PARCIAL |
| AE-VIS-005 | Animación temporal reproducible | TR-VIS-033 | Globo giratorio/actualización de trayectoria no demuestra controles temporales completos | NO EVIDENCIADO |
| AE-VIS-006 | Paneles coordinados y layouts guardables | TR-VIS-034 | Workbench e historial persistente; selección cruzada/layout guardable no evidenciados | NO EVIDENCIADO |
| AE-VIS-007 | Exportación vectorial/raster con metadatos y trazabilidad | TR-VIS-007, 035, 040 | Informes Markdown y SVG de diagramas; PDF/PNG/CSV con metadatos de figura por auditar | PARCIAL |
| AE-VIS-008 | Pruebas científicas, visuales, accesibilidad y rendimiento | TR-VIS-036…039 | Test pixel-wise WebGL y tests de motor; suite visual transversal no evidenciada | PARCIAL |
| AE-VIS-009 | Vistas de incertidumbre, dispersión y sensibilidad | TR-VIS-005, 011, 028 | Monte Carlo orbital/lanzamiento y benchmarks de sensibilidad; vistas por todos los dominios no demostradas | PARCIAL |
| AE-VIS-010 | Símbolos, escalas, proyecciones y paletas consistentes/no engañosas | TR-VIS-001, 002, 029, 036, 037 | Convenciones parciales; auditoría transversal pendiente | POR AUDITAR |

## 7. Puertas de aceptación transversal (§9.35)

| ID | Criterio obligatorio | Evidencia de cierre | Estado al corte |
|---|---|---|---|
| TR-ACC-001 | Cada capacidad espacial declara escenario, cuerpo/sistema, marco y época | Ficha de caso y contrato de entradas/salidas | NO EVIDENCIADO como regla automática transversal. |
| TR-ACC-002 | Cada capacidad declara datos, fuentes, modelo físico, unidades, límites e incertidumbre | Metadatos estructurados y procedencia reproducible | PARCIAL: procedencia general existe; cobertura por cuerpo/modelo no demostrada. |
| TR-ACC-003 | Cada capacidad tiene pruebas independientes y criterios de aceptación | Test, oráculo/caso oficial, tolerancia y resultado | PARCIAL: abundante evidencia por módulos; cobertura ampliada no certificada. |
| TR-ACC-004 | Cada familia de misión dispone de vista general, detalle y cuantitativa apropiada | Tres vistas conectadas al mismo escenario | NO EVIDENCIADO para familias de exploración. |
| TR-ACC-005 | Cada visualización explica unidades, marco, escala y época | Metadatos visibles y accesibles | POR AUDITAR. |
| TR-ACC-006 | Se pueden inspeccionar valores y comparar resultados | Cursor/tabla/compare con precisión preservada | POR AUDITAR. |
| TR-ACC-007 | Hipótesis, aproximaciones, datos y resultados se distinguen | Etiquetas y leyendas semánticas | NO EVIDENCIADO como norma común. |
| TR-ACC-008 | Exportación reproducible y pruebas específicas por figura | Archivo, metadatos, configuración y test round-trip | PARCIAL: informe/diagramas existen; pipeline completo no demostrado. |
| TR-ACC-009 | No se presenta fidelidad superior a la del modelo | Nivel F0–F5, incertidumbre y limitaciones visibles | POR AUDITAR end-to-end. |

## 8. Coherencia documental y mantenimiento (§9.36)

| ID | Artefacto | Regla | Acción necesaria |
|---|---|---|---|
| TR-DOC-001 | `AEROSPACE_LAB.md` | Sigue siendo especificación normativa; no debe alojar estados contradictorios con la reconciliación. | Enlace a esta matriz añadido bajo §9.36 en esta rama; conservarlo y mantener sincronizadas referencias/resúmenes. |
| TR-DOC-002 | `AEROSPACE_SPEC_RECONCILIACION.md` | Fuente canónica de estado de los 35 requisitos maestros de §9.30. | Mantener esos 35 estados aquí; los 19 IDs de §9.34 se mantienen en un bloque adicional separado, sin heredar estados ni alterar la reconciliación. |
| TR-DOC-003 | `AEROSPACE_SPEC_MATRIX.json` | Salida generada por `tools/aero_spec_matrix.py`; incluye 35 requisitos reconciliados y 19 requisitos adicionales de §9.34. | No editar manualmente; regenerar y comprobar reproducibilidad/procedencia tras cada cambio del spec o la matriz. |
| TR-DOC-004 | `COVERAGE_CATALOG.md` | Catálogo navegable de cobertura y relaciones entre requisitos/matrices. | Añadir esta matriz y los IDs AE-ENV-002…AE-VIS-010. |
| TR-DOC-005 | Matrices por dominio `AEROSPACE_AE_*_MATRIX.md` | La cobertura por motor debe enlazar a la trazabilidad global. | Añadir columna de IDs TR-PLN/TR-VIS/TR-ACC y evitar que el estado de motor implique cobertura visual. |
| TR-DOC-006 | `AEROSPACE_ESTADO_Y_LIMITACIONES.md` | Registro de cambios/capas y limitaciones. | Registrar esta matriz como artefacto documental, con fecha, SHA y alcance. |
| TR-DOC-007 | Inventarios A-01…A-07 y validaciones oficiales | Certificación independiente de implementación. | Mantener estados OFICIAL/PUBLICADA/ORÁCULO/PARCIAL/HUECO/NA sin promoción automática. |
| TR-DOC-008 | Tests y CI | Evidencia reproducible por commit. | Ejecutar tests relevantes y suite completa; registrar bloqueo de CI por billing si persiste. |

## 9. Brechas prioritarias derivadas de la matriz

Prioridad orientada por dependencias y valor científico, no por atractivo visual.

| Prioridad | Trabajo | IDs afectados | Criterio de salida |
|---|---|---|---|
| P0 | Completar la trazabilidad técnica de UI, visualización y pruebas para los 54 IDs AE-* | Los 35 maestros y 19 adicionales; TR-DOC-010, TR-VIS-001…079, TR-ACC-003 | Asociar cada fila a pantallas/acciones, vistas/datasets, pruebas nominales/límite, oráculos, tolerancias y evidencia versionada; no cerrar POR AUDITAR sin inspección. |
| P0 | Contrato común de cuerpo, sistema, marco, época, escalas de tiempo y procedencia | AE-ENV-002, AE-ORB-006/007; TR-PLN-008/009/011 | Cuerpos versionados, transformación entre marcos y datos con fuente/checksum. |
| P0 | Clasificación visible de fidelidad F0–F5 | TR-PLN-039…041, TR-ACC-009 | Cada resultado e informe declara nivel, hipótesis, fuente y límites; sin elevar nivel automáticamente. |
| P0 | Contrato del sistema visual y metadatos obligatorios | AE-VIS-001/002/008/010; TR-VIS-001/002/038 | Vistas 2D/3D reciben datos tipados, unidades, marco, época, procedencia e incertidumbre; render no muta cálculo. |
| P1 | N-body, SPICE y efemérides multi-cuerpo | AE-ORB-007; TR-PLN-010/011/013 | Casos de referencia, cobertura temporal, comparación y tolerancias. |
| P1 | EDL y modelos atmosféricos por cuerpo | AE-PLN-001; TR-PLN-017…021 | Un caso de referencia completo por cuerpo priorizado, sensibilidad y fidelidad declarada. |
| P1 | Escena 3D multi-cuerpo y superficie/DEM | AE-VIS-003, AE-PLN-002; TR-VIS-029/030 | Selección de cuerpos, marcos, escalas, terreno y datos trazables; no solo texturas. |
| P1 | Enlace espacio profundo con light-time iterativo y observables radiométricos | AE-DSC-001; TR-PLN-030…033 | Caso end-to-end con geometría variable, Doppler, retardo y ocultación. |
| P1 | Red de relay y operaciones de exploración | AE-DSC-002, AE-PLN-003; TR-PLN-027/028/034/036 | Escenario multi-vehículo reproducible con scheduling, DTN y replay. |
| P1 | Diagramas editables, animación y paneles coordinados | AE-VIS-004/005/006; TR-VIS-032…034 | Modelo editable, timeline físico, selección cruzada y layouts persistentes. |
| P1 | Exportación y pruebas visuales completas | AE-VIS-007/008/009; TR-VIS-035…040 | Exportación vector/raster/datos, metadatos, round-trip, accesibilidad y rendimiento. |
| P2 | Catálogo de misiones de referencia y protección planetaria | AE-PLN-003; TR-PLN-037/038 | Escenarios con datos/fuentes, requisitos, métricas, nivel de fidelidad y expediente de protección. |

## 10. Cómo cerrar una fila

Cada cierre debe aportar, en el mismo cambio:

- [ ] ID estable del spec y sub-ID TR correspondiente.
- [ ] Ruta de código y símbolo exacto (o motivo explícito de no aplicabilidad).
- [ ] Contrato de entradas/salidas, unidades, marcos, época y límites.
- [ ] Pantalla/panel/flujo UI que llama al motor, si aplica.
- [ ] Vista asociada y captura/fixture cuando el requisito sea visual.
- [ ] Test nominal, límites, entradas inválidas y regresión.
- [ ] Oráculo independiente o caso oficial, etiquetado correctamente.
- [ ] Datos/fuente/licencia/versión/SHA y cobertura temporal/espacial.
- [ ] Resultado medido, tolerancia y cualquier xfail diagnosticado.
- [ ] Nivel F0–F5 y limitaciones visibles.
- [ ] Actualización de reconciliación, JSON generado, catálogo y changelog cuando corresponda.

## 11. Referencias canónicas

- [Especificación completa](AEROSPACE_LAB.md)
- [Reconciliación de requisitos maestros](AEROSPACE_SPEC_RECONCILIACION.md)
- [Matriz automática de 35 requisitos](AEROSPACE_SPEC_MATRIX.json)
- [Catálogo de cobertura](COVERAGE_CATALOG.md)
- [Estado y limitaciones por capa](AEROSPACE_ESTADO_Y_LIMITACIONES.md)
- [Certificación A-01…A-03](AEROSPACE_CERTIFICACION_A01_A03.md)
- [Certificación A-04…A-07](AEROSPACE_CERTIFICACION_A04_A07.md)
- [Registro de procedencia](AEROSPACE_PROVENANCE_REGISTRY.json)

---

**Nota de integridad:** esta matriz no ejecuta código, no modifica estados de certificación y no afirma que las capacidades NO EVIDENCIADAS no existan. Es el mapa de trabajo para la siguiente auditoría técnica. Los estados se deben promover únicamente después de verificar implementación, UI, pruebas y evidencia en el commit correspondiente.


## 12. Segunda pasada de exhaustividad contra el texto literal

Esta sección corrige un límite importante de la primera versión: las 41 filas TR-PLN y 40 filas TR-VIS eran una descomposición temática, pero algunas agrupaban varias obligaciones normativas. Las filas siguientes hacen explícitos los puntos que no deben darse por cubiertos por una fila genérica.

### 12.1 §9.31 — reglas obligatorias de actualización documental

| ID | Regla del spec | Evidencia/acción exigida | Estado al corte |
|---|---|---|---|
| TR-DOC-009 | Todo requisito nuevo se registra en el registro ampliado de §9.30 y catálogo maestro | Verificar presencia del ID en §9.34, catálogo, generador y JSON reproducible | CUMPLIDO DOCUMENTALMENTE en esta rama: 19 IDs en §9.34, catálogo, matriz y `additional_requirements`; test de regeneración añadido, aún sin ejecutar. |
| TR-DOC-010 | Cada requisito se vincula a bloques, modelos, rutas UI, tests y evidencias | Relaciones navegables requisito→código→UI→visualización→test→evidencia | PARCIAL: esta matriz añade relaciones y brechas; faltan inspecciones de código/UI/test para las filas POR AUDITAR. |
| TR-DOC-011 | Al implementar, actualizar estado, limitaciones, matriz, arquitectura y changelog | Cambio atómico o checklist de sincronización verificable | NO EVIDENCIADO como automatismo/proceso obligatorio. |
| TR-DOC-012 | La función homónima no basta para IMPLEMENTADO | Criterios de aceptación del contrato completo | Regla documentada; comprobar su aplicación en revisiones futuras. |
| TR-DOC-013 | Tests internos no bastan para VALIDADO | Oráculo independiente o datos observacionales con tolerancia | Regla documentada; gates A-01…A-07 aún NO CERTIFICADOS en el corte. |
| TR-DOC-014 | Comparación parcial/fuente secundaria no basta para CERTIFICADO | Fuente primaria/caso completo y puerta de certificación | Regla documentada; no cambiar el estado de inventarios por esta matriz. |
| TR-DOC-015 | Reutilizar capacidades existentes, integrarlas y validarlas sin reescribirlas | Evidencia de integración real, no solo módulo aislado | POR AUDITAR por familia. |
| TR-DOC-016 | Funciones de alto riesgo/alta fidelidad requieren revisión técnica específica | Revisión firmada, alcance, supuestos, riesgos y resultado | NO EVIDENCIADO como expediente transversal. |
| TR-DOC-017 | Cambios en modelo físico, constantes, datasets o convenciones versionan modelo y generan regresión | Versionado de modelo/dataset, checksum y pruebas de regresión | PARCIAL: hay procedencia/versionado en algunos flujos; falta demostrarlo para todos los dominios. |

### 12.2 §9.32 — obligaciones explícitas que requieren trazabilidad individual

| ID | Obligación literal que no debe quedar escondida en una fila genérica | Relación | Evidencia mínima y estado |
|---|---|---|---|
| TR-PLN-042 | Entorno heliocéntrico/interplanetario: heliosfera, escape y precursor interestelar; declarar dónde dejan de valer aproximaciones solares | TR-PLN-001, 006, 029, 038 | Modelo/dataset, límites espaciales y temporales y caso de trayectoria; NO EVIDENCIADO como conjunto. |
| TR-PLN-043 | Catálogo de ficha: GM, masa, radio, forma, armónicos, orientación/rotación, efemérides, atmósfera, campo magnético, topografía, incertidumbre, fuente, época y calidad | TR-PLN-008 | Esquema tipado con campos opcionales, procedencia y validación; NO EVIDENCIADO como catálogo integrado. |
| TR-PLN-044 | Importar, crear y versionar cuerpos/sistemas personalizados, incluidos ficticios | TR-PLN-008 | CRUD, versionado, import/export y tests round-trip; NO EVIDENCIADO. |
| TR-PLN-045 | Cada cálculo declara fuerzas, integrador, tolerancias, paso, condiciones iniciales, época, marcos, constantes y procedencia | TR-PLN-009, 010, 013, 039–041 | Metadatos de ejecución completos y visibles en resultado/informe; POR AUDITAR end-to-end. |
| TR-PLN-046 | Comparar dos modelos sobre el mismo escenario | TR-PLN-010, TR-VIS-005 | Ejecución pareada, diferencias, tolerancias y visualización comparativa; NO EVIDENCIADO como flujo general. |
| TR-PLN-047 | Cuerpos binarios/dobles, rotación no principal y sistemas con varios satélites | TR-PLN-007, 014 | Modelo dinámico/gravitatorio y casos de referencia; NO EVIDENCIADO. |
| TR-PLN-048 | Atmósfera por cuerpo: composición, densidad, presión, temperatura, viento e incertidumbre | TR-PLN-017 | Dataset/modelo validado por cuerpo y perfil vertical; NO EVIDENCIADO. |
| TR-PLN-049 | Entrada, aerocaptura y aerofrenado | TR-PLN-018 | Caso EDL/aerocaptura por cuerpo; NO EVIDENCIADO. |
| TR-PLN-050 | Calentamiento y cargas aerodinámicas con hipótesis/límites | TR-PLN-018, 020 | Modelo aero-térmico, validación y régimen; NO EVIDENCIADO. |
| TR-PLN-051 | Paracaídas, descenso propulsado, guiado terminal y selección del lugar | TR-PLN-019, 026 | Modelo por cuerpo y escenario reproducible; NO EVIDENCIADO. |
| TR-PLN-052 | Aterrizaje, estabilización y despliegue | TR-PLN-022 | Secuencia de eventos y caso de referencia; NO EVIDENCIADO. |
| TR-PLN-053 | Regolito, gravedad local, tracción y movilidad de lander/rover/saltador/plataforma fija | TR-PLN-022, 023 | Modelo de contacto/movilidad y datos de terreno; NO EVIDENCIADO. |
| TR-PLN-054 | Ascenso desde superficie y retorno a órbita/Tierra | TR-PLN-027 | Presupuesto de masa/Δv y secuencia de misión; NO EVIDENCIADO. |
| TR-PLN-055 | Entorno: partículas energéticas, GCR, SEP, viento solar, plasma, magnetosferas, ionosferas, polvo, micrometeoritos, UV, charging y AO | TR-PLN-029 | Matriz fenómeno→modelo→dataset→cuerpo→régimen; PARCIAL: cinturones/dosis/viento solar existen, el resto no está demostrado como cobertura completa. |
| TR-PLN-056 | Enlaces nave-Tierra, nave-orbitador, superficie-relay, nave-nave e ISL | TR-PLN-033, 034 | Casos end-to-end por topología; PARCIAL: RF/óptica/DTN existen, topologías interplanetarias completas no evidenciadas. |
| TR-PLN-057 | Light-time iterativo ida/vuelta dependiente de geometría/época | TR-PLN-030 | Solución iterativa de emisión/recepción con caso de referencia; NO EVIDENCIADO. |
| TR-PLN-058 | Observables radiométricos Doppler, range y range-rate de una y dos vías | TR-PLN-031 | Modelo de observable, reloj/retardo y residuos frente a referencia; NO EVIDENCIADO. |
| TR-PLN-059 | Ocultación solar, planetaria, lunar y por relieve; conjunción solar | TR-PLN-032 | Geometría y ventanas por cuerpo; PARCIAL: eclipse/LOS terrestre no acredita el conjunto. |
| TR-PLN-060 | Redes: handover, diversidad geográfica, relay orbital, contactos discontinuos, colas, prioridad, QoS y resiliencia | TR-PLN-034 | Simulación de red con replay y garantías; PARCIAL por límites del motor actual. |
| TR-PLN-061 | Navegación radiométrica, óptica, landmarks, imágenes, relativa y relativa al terreno; posición en superficie y fusión | TR-PLN-035 | Casos/datasets de navegación por modalidad; PARCIAL: GNSS/INS y OD por rangos no acreditan navegación óptica/terreno. |
| TR-PLN-062 | Protección: contaminación directa/inversa, disposición final, órbita cementerio, impacto controlado, pasivación y residuos | TR-PLN-037 | Registro de restricciones y expediente de evidencia por misión; NO EVIDENCIADO. |

### 12.3 §9.32.9 — escenarios de misión que deben tener expediente propio

No basta con una única fila que mencione todos los destinos. Cada escenario debe declarar geometría, datos, modelos, requisitos, métricas, visualizaciones y límites de fidelidad.

| ID | Escenario exigido | Estado de expediente |
|---|---|---|
| TR-MIS-001 | Mercurio | NO EVIDENCIADO |
| TR-MIS-002 | Venus | NO EVIDENCIADO |
| TR-MIS-003 | Marte | NO EVIDENCIADO |
| TR-MIS-004 | Sistema joviano | NO EVIDENCIADO |
| TR-MIS-005 | Sistema saturniano | NO EVIDENCIADO |
| TR-MIS-006 | Urano y Neptuno | NO EVIDENCIADO |
| TR-MIS-007 | Plutón y TNO | NO EVIDENCIADO |
| TR-MIS-008 | Asteroide cercano a la Tierra | NO EVIDENCIADO |
| TR-MIS-009 | Rendezvous con cometa | NO EVIDENCIADO |
| TR-MIS-010 | Aterrizaje lunar | NO EVIDENCIADO como expediente integral |
| TR-MIS-011 | Exploración de luna helada | NO EVIDENCIADO |
| TR-MIS-012 | Retorno de muestras | NO EVIDENCIADO |
| TR-MIS-013 | Observación solar | NO EVIDENCIADO como expediente integral |
| TR-MIS-014 | Precursor interestelar | NO EVIDENCIADO |

### 12.4 §9.33 — controles visuales y de publicación que deben probarse individualmente

| ID | Obligación visual concreta | Relación | Criterio de aceptación |
|---|---|---|---|
| TR-VIS-041 | Cada vista declara condiciones del escenario, procedencia y configuración reproducible | TR-VIS-001, 002 | Metadatos visibles/exportados y reconstrucción de la vista desde proyecto/configuración guardada; test por tipo de vista. |
| TR-VIS-042 | Distinguir medición, cálculo, referencia, aproximación e incertidumbre | TR-VIS-002 | No depender solo del color; leyenda y semántica accesibles. |
| TR-VIS-043 | Evitar interpolación/suavizado que oculte discontinuidades, eventos o inestabilidades | TR-VIS-003, 037 | Test con discontinuidades y eventos; interpolación identificada. |
| TR-VIS-044 | Inspeccionar valores exactos y copiar sin pérdida de precisión | TR-VIS-004, 006 | Comparación exacta con dato fuente, no solo píxeles. |
| TR-VIS-045 | Activar/desactivar series, cambiar escala lineal/log y unidades de presentación | TR-VIS-003, 006 | Interacción comprobada y datos de cálculo inmutables. |
| TR-VIS-046 | Subplots y cursores temporales sincronizados | TR-VIS-008, 034 | Selección de t en una vista sincroniza las relacionadas. |
| TR-VIS-047 | Figuras de publicación: tipografía, fórmulas, unidades, leyendas, resolución, pies y referencias | TR-VIS-040 | Reproducción desde proyecto y revisión de legibilidad. |
| TR-VIS-048 | Modos de escena: escala real, comprimida y esquemática, con modo activo explícito | TR-VIS-029 | Test de escala/etiqueta; nunca confundir distancia comprimida con real. |
| TR-VIS-049 | Cámara orbital, seguimiento, vistas ortogonales, desde vehículo y desde superficie | TR-VIS-029, 030 | Pruebas de cámara y sistema de coordenadas. |
| TR-VIS-050 | Capas, filtros, transparencia, clipping y exageración vertical declarada | TR-VIS-029, 030 | Estado reproducible y leyenda de transformaciones visuales. |
| TR-VIS-051 | Geometría de antenas/haces/conos, estaciones, relays y nodos en la escena | TR-VIS-031 | Correspondencia geométrica con el presupuesto de enlace. |
| TR-VIS-052 | Diagramas editables con conectores anclados, agrupación, alineación y símbolos | TR-VIS-032 | Round-trip editable; no rasterización cuando se requiera edición. |
| TR-VIS-053 | Animación: play/pause, step adelante/atrás, salto, velocidad, scrubber, época y loop | TR-VIS-033 | Estados temporales inspeccionables y reproducibles. |
| TR-VIS-054 | Animación derivada de estados calculados; interpolación visual identificada | TR-VIS-033, 038 | Test que separa estado físico de interpolación de render. |
| TR-VIS-055 | Paneles muestran estados vacíos, errores de datos y limitaciones; sin controles inertes | TR-VIS-034 | Tests de estados vacíos/error y acciones de cada control. |
| TR-VIS-056 | Exportar SVG/PDF/PNG/CSV con metadatos y precisión/unidades | TR-VIS-035 | Exportar y reabrir; verificar valores, metadatos y checksum. |
| TR-VIS-057 | Geometrías/escenas exportables en formatos interoperables documentados | TR-VIS-035 | Round-trip en formato declarado por módulo. |
| TR-VIS-058 | Figuras de informes incluyen número, título, pie, fuente, parámetros, versión y época | TR-VIS-040 | Validación de metadatos obligatorios y reproducción. |
| TR-VIS-059 | Paletas aptas para daltonismo y redundancia con símbolos/trazos/etiquetas | TR-VIS-036 | Auditoría visual/accesibilidad por vista. |
| TR-VIS-060 | Teclado, contraste, tipografía, alternativa tabular/textual y adaptación a resolución | TR-VIS-036 | Auditoría automatizada y manual. |
| TR-VIS-061 | Gestión de NaN/Inf, datos ausentes, fuera de rango y cifras significativas | TR-VIS-037 | Fixtures de valores extremos y formato. |
| TR-VIS-062 | Vistas ligeras y alta calidad sin alterar resultados numéricos | TR-VIS-038, 039 | Mismo resultado para distintos modos de render; benchmark por escala. |
| TR-VIS-063 | Verificación de proyecciones, sincronización, exportación, regresión visual y rendimiento | TR-VIS-039 | Batería de pruebas reproducible; no solo una prueba pixel-wise. |

### 12.5 Control de coherencia de los recuentos

Los recuentos anunciados en la PR describen la primera descomposición: 41 filas TR-PLN, 40 TR-VIS, 19 IDs nuevos, 9 TR-ACC y 8 TR-DOC. Con esta segunda pasada se añaden 21 filas TR-PLN (042–062), 14 expedientes de misión, 23 filas TR-VIS (041–063) y 9 reglas TR-DOC (009–017). No se deben seguir citando los recuentos iniciales como si fueran el total de la matriz ampliada.

**Alcance de esta revisión:** se ha contrastado la estructura y los requisitos literales de §§9.30–9.36. La asignación de módulos/estados sigue siendo una primera auditoría documental y no una inspección exhaustiva de cada implementación, pantalla y test. Las filas POR AUDITAR/NO EVIDENCIADO requieren verificación técnica antes de afirmar completitud.


### 12.6 §9.32.10 — niveles de fidelidad F0–F5 por separado

| ID | Nivel | Criterio de aceptación |
|---|---|---|
| TR-PLN-063 | F0 — conceptual | Geometría esquemática/datos hipotéticos etiquetados; resultado marcado como orden de magnitud. |
| TR-PLN-064 | F1 — analítico | Modelo cerrado/aproximación identificada, hipótesis y dominio de validez visibles. |
| TR-PLN-065 | F2 — numérico | Integrador, tolerancias, paso, condiciones iniciales, sensibilidad y datos versionados registrados. |
| TR-PLN-066 | F3 — efemérides/datos | Kernel/dataset externo con versión, cobertura, marco, época y checksum trazables. |
| TR-PLN-067 | F4 — validado | Comparación independiente contra referencia/observación, tolerancias y residuos documentados. |
| TR-PLN-068 | F5 — alta fidelidad específica | Modelo especializado, incertidumbre cuantificada y revisión técnica del dominio registrada. |

La interfaz debe mostrar el nivel alcanzado por cada resultado, no solo el nivel máximo que soporte el módulo.

### 12.7 §9.33.3–9.33.5 — visualización de arquitectura y diagramas por clase

| ID | Obligación | Criterio de aceptación |
|---|---|---|
| TR-VIS-064 | Árbol de misión, diagrama de contexto, arquitectura funcional, trade-space, matrices de decisión y timeline | Cada vista se genera desde entidades/requisitos/alternativas del proyecto y mantiene enlaces a los objetos fuente. |
| TR-VIS-065 | Diagramas de vehículo, etapas, separación, despliegues y mecanismos | Elementos editables con parámetros, relaciones y referencias al modelo de vehículo; no una imagen decorativa. |
| TR-VIS-066 | Vistas ortogonales, cortes, secciones, cotas y anotaciones geométricas | Solo se presentan cuando hay geometría suficiente; unidad, escala y origen identificados. |
| TR-VIS-067 | Diagramas EPS, térmico, datos, control, propulsión y sensores/actuadores | Nodos y conexiones corresponden a componentes y flujos reales del modelo; validación de conectividad. |
| TR-VIS-068 | Diagramas RF de Tx/Rx, transpondedor, antenas y cadena de señal | Parámetros de bloque conectados al modelo RF; niveles/potencias coherentes con el cálculo. |
| TR-VIS-069 | Diagramas de red/ISL, secuencia, estados/modos, co-simulación, FTA/FMEA | Conectores, eventos, dependencias y referencias cruzadas verificables; formato editable. |

### 12.8 §9.33.10 — batería visual desglosada por tipo de prueba

| ID | Tipo de prueba exigida | Evidencia mínima |
|---|---|---|
| TR-VIS-070 | Transformaciones de coordenadas y proyecciones | Puntos de referencia conocidos, errores angulares/espaciales y tolerancias. |
| TR-VIS-071 | Unidades, escalas, ejes, leyendas, etiquetas y rangos | Fixtures con unidades compatibles/incompatibles, rangos extremos y etiquetas esperadas. |
| TR-VIS-072 | Sincronización temporal y selección cruzada | Pruebas de selección de instante/objeto entre escena, gráficas, tabla y timeline. |
| TR-VIS-073 | Inmutabilidad de datos frente al renderizado | Comparación de hashes/valores antes y después de renderizar en varios modos. |
| TR-VIS-074 | Geometría orbital/espacial: órbitas, vectores, orientación, sombras, terminador y footprints | Oráculos geométricos con marcos y épocas conocidos. |
| TR-VIS-075 | Exportación y reapertura de SVG/PDF/PNG/CSV con metadatos | Round-trip, precisión, unidades, metadatos y checksum. |
| TR-VIS-076 | Regresión visual determinista con tolerancias | Fixtures versionados, tolerancia documentada y diagnóstico de cambios legítimos. |
| TR-VIS-077 | Rendimiento en escenas de distinta escala y número de objetos | Presupuestos de tiempo/memoria y umbrales reproducibles. |
| TR-VIS-078 | Accesibilidad y presentación de incertidumbre | Auditoría por teclado/contraste/paleta y pruebas de bandas/leyendas. |
| TR-VIS-079 | Identificación de escalas esquemáticas/comprimidas | Test que impide mostrar distancias comprimidas como escala física real. |


### 12.9 Recuento final tras el desglose

La matriz contiene ahora 74 controles TR-PLN, 14 expedientes TR-MIS independientes, 79 controles TR-VIS, 17 reglas TR-DOC, 9 puertas TR-ACC, 35 requisitos maestros de §9.30 y 19 requisitos adicionales de §9.34 (54 IDs AE-* en total). Estos son identificadores de trazabilidad de la matriz, no nuevos IDs normativos del spec salvo los 19 AE-*.


### 12.10 Controles adicionales para cerrar trazabilidad específica de §9.32

Estos controles separan obligaciones que estaban mencionadas en el texto, pero no tenían una fila inequívoca. No afirman que el motor carezca de ellas: fijan evidencia necesaria para demostrar cada capacidad.

| ID | Obligación que se desglosa | Motor / datos | UI / visualización | Verificación | Estado / brecha |
|---|---|---|---|---|---|
| TR-PLN-069 | ER3BP, transferencias de baja energía y comparación de modelos multi-cuerpo | Solvers ER3BP, familias de órbitas, manifold/continuación y diseño de transferencia con hipótesis declaradas | Marcos rotatorios, geometría de encuentro, superficies de velocidad cero y trayectorias comparadas | Casos publicados/analíticos, residuos de periodicidad, Jacobi, convergencia y benchmark independiente | POR AUDITAR: CR3BP base no acredita por sí solo ER3BP ni transferencias de baja energía. |
| TR-PLN-070 | Temperatura superficial y ventanas de energía por iluminación local | Balance térmico superficial, propiedades del terreno, actitud y perfil EPS | Mapas/series de temperatura, generación, consumo, eclipses y ventanas operativas | Casos de referencia por cuerpo, balance energético y sensibilidad | NO EVIDENCIADO como cadena integrada por cuerpo. |
| TR-PLN-071 | Enlace óptico con turbulencia atmosférica en terminal terrestre | Modelo de turbulencia/atenuación/centelleo, apertura, PAT y condiciones meteorológicas | Perfil atmosférico, disponibilidad y margen óptico por terminal/época | Comparación con campaña o referencia independiente; régimen y límites declarados | PARCIAL: Rytov/fading existe; integración terminal y validación operacional no demostradas. |
| TR-PLN-072 | Polarización, pérdidas de espacio libre, tasa y disponibilidad en enlaces interplanetarios | Presupuesto RF/óptico con pérdidas, polarización, codificación, tasa y disponibilidad dependiente de geometría/época | Diagrama E2E y series de margen, tasa y disponibilidad | Casos por topología, balance de potencia y comparación independiente | PARCIAL: bloques de presupuesto existen; cadena interplanetaria completa no demostrada. |
| TR-PLN-073 | Ocultación de enlaces por relieve/topografía | Intersección LOS con DEM/malla, horizonte local y geometría de terminales | Máscara de visibilidad, horizonte y ventanas de contacto | Casos topográficos con solución geométrica de referencia | NO EVIDENCIADO como capacidad planetaria integrada. |
| TR-PLN-074 | Posicionamiento en superficie y fusión de sensores para navegación planetaria | Fusión de radiometría, óptica, landmarks, IMU, mapas/terreno y observables disponibles | Trayectoria/pose superficial, residuos, covarianza y calidad de solución | Dataset de referencia por modalidad, observabilidad, sensibilidad y benchmark independiente | NO EVIDENCIADO como cadena de navegación superficial multimodal. |
