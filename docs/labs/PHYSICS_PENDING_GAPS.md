# Registro consolidado de pendientes — PhysicsLab

**Corte documental:** 2026-12-16.  
**Base auditada:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b`; seguimiento de correcciones en `audit/physics-traceability`.  
**Fuentes:** [PHYSICS_LAB.md](PHYSICS_LAB.md), [PHYSICS_GAP_MATRIX.md](PHYSICS_GAP_MATRIX.md), [PHYSICS_INVENTARIO_PHY.md](PHYSICS_INVENTARIO_PHY.md), [PHYSICS_TRACEABILITY_AUDIT.md](PHYSICS_TRACEABILITY_AUDIT.md), `physics/inventario.py`.

> Este documento separa funcionalidades realmente pendientes de evidencia que todavía no se ha auditado. No convierte una fila enlazada, una operación registrada o un test existente en cobertura universal.

## Actualización 2026-12-22 (§9.409–§9.433 de PHYSICS_LAB.md)

| Punto | Estado hoy |
|---|---|
| PHY-GAP-01 datos espectroscópicos | **Bloqueado por fuente/datos**: sin cambios; no se han añadido coeficientes |
| PHY-GAP-02 trazabilidad UI/visualización | **Parcial**: recorrido automático de las 332 por el panel, con sus exportaciones abiertas una a una y matriz por las 36 áreas (`PHYSICS_TRAZABILIDAD_UI.md`, §9.437); sin revisión visual humana, y la matriz no dice que cada área esté completa |
| PHY-GAP-03 diagramas | **Parcial**: 332 de 332 con dibujo sobre su ejemplo, 332 con mapa del cálculo (§9.427) y 307 con «Cómo varía» (§9.428); revisados en imagen y con comprobaciones automáticas de física para una parte (§9.436); sin revisión de una persona ni comprobación de cada modo de cada operación |
| PHY-GAP-04 corrector de procedimientos | **Parcial**: corrige sobre el texto del alumno (§9.420) y, desde §9.437, saca igualdades de frases sencillas, comprueba pasos de otro método y juzga una lista cerrada de hipótesis; no entiende razonamientos ni juzga si un paso propio es el que toca |
| PHY-GAP-05 validación externa | **Parcial**: 76 comprobaciones independientes nuevas; 249 casos (112 de OpenStax, §9.434); 230 operaciones sin ninguno; los 3 ejemplos antes sin soporte ya resueltos |
| Sustituciones intermedias en el paso a paso | **Cubierto en los 332 ejemplos** con sustituciones tomadas del cálculo; de los bucles, las tres primeras vueltas (§9.437) |
| Presentación del paso a paso y LaTeX (§9.412–§9.417) | **Parcial**: sin probar en Windows ni con pantalla real; con paso a paso, mediana 0,90 ms (`PHYSICS_TIEMPOS.md`) |
| Rendimiento (§9.432) | Cálculo por debajo de 1 ms en 327 de 332; siguen por encima los operadores de Maxwell (álgebra simbólica de MathLab), Navier-Stokes, las dos simulaciones de calor y el periodo por cuadratura |
| Pruebas (§9.437) | 3.911 tests de física en verde en local; sin CI ni Windows |
| Entradas no físicas (negativas) | **Parcial**: clasificadas clave por clave las de los 332 ejemplos (§9.437); no se comprueban los datos que no salen en los ejemplos ni límites distintos del signo |

## 1. Estado que sí está acreditado

*Las secciones que siguen son la foto del 2026-12-16; donde difieran de la actualización de arriba, vale la de arriba.*

- Registro de **332 operaciones**, reconciliadas con `MAPA_PHY`.
- Matriz de 36 áreas: **35 Cubierto y 1 Parcial-Cubierto** (9.12.2, átomos/moléculas).
- Validación externa (2026-12-22): **249 casos** coincidentes (83 UPC/EAFO, 5 de MIT, 27 de Saskatchewan, 1 de la LMU, 2 de la NTNU, 13 de Dispositivos Electrónicos UPC y 112 de OpenStax oficiales, 2 analíticos, 4 experimentales); 99 de 332 operaciones tienen caso oficial. El 2026-12-16 eran 46.
- Suite de física: 91 ficheros / 3.116 tests en verde en local el 2026-12-22 (el 2026-12-16 eran 76 / 1.332). No equivale a CI remota ni a certificación de cada modalidad.
- La rama de seguimiento añade correcciones al corrector de unidades/tolerancias y sus pruebas de regresión; esta actualización no ejecuta tests ni CI.

## 2. Pendientes funcionales explícitos

### PHY-GAP-01 — Datos espectroscópicos y modelos moleculares (prioridad alta, parcial justificado)

La única familia que permanece Parcial-Cubierto es 9.12.2. El motor Dunham alcanza órdenes altos para las especies con datos integrados, pero no se deben extrapolar coeficientes sin fuente.

Pendiente:
- Conseguir e integrar datos espectroscópicos primarios adicionales para especies/isotopólogos que siguen fuera de CCCBDB, ExoMol y los conjuntos ya integrados.
- Mantener identificadas las especies sin tabla utilizable: entre otras, las familias adicionales de CO/CS/SiS/SiO/PN, fluoruros y cloruros alcalinos, óxidos metálicos, hidruros y especies isotópicas enumeradas en `PHYSICS_GAP_MATRIX.md` §9.12.2.
- Para N2-X, la cobertura TRINITY está declarada provisional; falta una fuente/validación espectroscópica independiente de mayor autoridad.
- Para coeficientes Dunham de orden total ≥7, integrar solo cuando exista una tabla publicada y transcrita de forma verificable. La búsqueda documental realizada no encontró datos adicionales integrables para la mayoría de especies consultadas; no inventar coeficientes ni convertir búsquedas fallidas en tareas de implementación.
- Conservar los dominios declarados de cada especie (rangos v/J) y ampliar únicamente cuando las fuentes permitan validar la extrapolación.

**Criterio de cierre:** fuente primaria identificada, procedencia/versionado de datos, dominio de validez, comparación contra niveles/líneas publicados y pruebas de regresión por especie/isotopólogo.

### PHY-GAP-02 — Trazabilidad de UI y visualización por requisito

La matriz temática acredita operaciones, pero en la auditoría por área siguen apareciendo como **POR AUDITAR** la ruta UI concreta y la visualización específica de cada requisito.

Pendiente:
- Reconciliar cada una de las 36 áreas con operación → servicio → panel/flujo UI → visualización → test → oráculo.
- Verificar que la UI expone parámetros, unidades, hipótesis, dominio de validez y advertencias del modelo; no basta con que exista `PhysicsLabPanel` o `VisorTrazaFisica`.
- Auditar visualmente los diagramas y gráficas por familia: escalas, unidades, leyendas, rangos, clipping, legibilidad y tema claro/oscuro.
- Comprobar la exportación y reproducibilidad de cada representación con los datos que la originaron.

**Criterio de cierre:** matriz por requisito con rutas y pruebas reales, y evidencia visual verificable por tipo de representación. No inferir cobertura de una gráfica desde la presencia de un renderer genérico.

### PHY-GAP-03 — Diagramas científicos aún no cubiertos por el catálogo

El primer corte de visualización ya existe (DCL editable, campo 3D, animación temporal, niveles de energía, red cristalina y rayos ópticos; exportaciones SVG/PDF/PNG/CSV). Siguen fuera o incompletos:
- Esquemas de experimentos e instrumentos con detalle suficiente (conexiones, escalas, incertidumbre, calibración y lectura).
- Diagramas de circuitos con enlace real al modelo/circuito de CircuitsLab; el circuito sencillo editable de §9.81 no tiene acoplamiento de código con CircuitsLab.
- Redes extendidas más allá del límite documentado de superceldas 4×4×4.
- Revisión de la corrección física de los dibujos por una persona distinta de quien los generó, comprobaciones automáticas para las operaciones que no las tienen y revisión de los modos distintos del ejemplo (§9.436).
- Reconciliar los tipos de diagrama restantes de §9.15.3 y declarar por separado los que no pertenecen al alcance de PhysicsLab.

### PHY-GAP-04 — Corrector académico: límites de interpretación

El corrector actualizado clasifica resultados numéricos, unidades, dimensiones, tolerancias y referencias inválidas. No debe presentarse como corrector integral de razonamiento.

Pendiente:
- Entender prosa, hipótesis físicas y métodos alternativos: las igualdades escritas ya se corrigen (§9.420–§9.423).
- Detectar errores algebraicos intermedios, hipótesis físicas incorrectas y errores conceptuales cuando la respuesta contiene desarrollo.
- Explicar propagación causal del primer error a los pasos posteriores, conservando el grado de certeza.
- Separar errores de planteamiento, modelo, método numérico, unidades, redondeo e incertidumbre.
- Definir un contrato estructurado de entrada para soluciones desarrolladas; no depender de heurísticas opacas.

### PHY-GAP-05 — Validación externa y límites de certificación

Los 249 casos oficiales/analíticos/experimentales son una muestra finita. No cubren automáticamente las 332 operaciones, todas las unidades, modalidades, dominios y condiciones límite.

Pendiente:
- Ampliar el corpus oficial por familia y registrar explícitamente casos no disponibles o no soportados.
- Asegurar un segundo camino independiente por operación crítica, evitando que el test repita la misma fórmula/implementación.
- Añadir propiedades físicas y análisis dimensional como invariantes transversales.
- Para modelos numéricos (integración, PDE, cuadratura, optimización), validar convergencia, estabilidad, error de discretización, sensibilidad al paso/malla y condiciones de contorno.
- Distinguir resultados exactos, aproximados, simulados, interpolados y alimentados por datos.

## 3. Correcciones de esta rama que no deben volver a figurar como pendientes

- Reutilización del motor común de unidades en el corrector, incluidas conversiones afines de temperatura.
- Escala de tolerancia relativa basada en la referencia real, sin escala SI absoluta implícita de 1.
- Clasificación de unidad ausente/desconocida/incompatible, referencias inválidas y valores no representables.
- Manejo seguro de respuestas que no sean Mapping y errores de conversión.
- Pruebas de regresión añadidas para magnitudes pequeñas, unidades y temperaturas.

Estas correcciones están documentadas en `PHYSICS_TRACEABILITY_AUDIT.md` y en la PR #320; no se han ejecutado tests/CI en esta rama.

### Estado a 2026-12-22 (PHY-GAP-04 y PHY-GAP-05)

Parcial con límite (`PHYSICS_LAB.md` §9.438). PHY-GAP-04: hay corrección paso a paso sobre el desarrollo del motor; no sigue métodos con otro orden de pasos. PHY-GAP-05 (actualizado 2026-12-23, §9.440): 330 operaciones con segundo camino escrito por el mismo autor que el motor (no es un oráculo externo); 2 ejemplos en «solo numérico»; 224 de 332 operaciones sin caso oficial (las 36 áreas tienen al menos uno). Pendiente revisar con fuente las convenciones listadas en §9.439 (la de H_e y superiores, resuelta en §9.440).

## 4. Orden recomendado de cierre documental

1. PHY-GAP-01: fijar definitivamente el límite de datos espectroscópicos y el inventario de especies.
2. PHY-GAP-02: completar la trazabilidad UI/visualización de las 36 áreas.
3. PHY-GAP-03: cerrar el catálogo de diagramas y sus integraciones.
4. PHY-GAP-04: especificar el corrector de procedimientos e hipótesis.
5. PHY-GAP-05: ampliar la validación externa y los oráculos independientes.

## 5. Regla de estado

Cada punto debe marcarse como **implementado y verificado**, **implementado sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueado por fuente/datos** o **fuera de alcance**. No usar «Cubierto» como sinónimo de validación universal.
