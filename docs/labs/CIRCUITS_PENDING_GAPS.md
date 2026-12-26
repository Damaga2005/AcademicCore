# Registro consolidado de pendientes — CircuitsLab

**Corte documental:** 2026-12-16.  
**Base auditada:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b`; seguimiento en `audit/circuits-traceability`.  
**Fuentes de autoridad:** [CIRCUITS_LAB.md](CIRCUITS_LAB.md) §§4–22, [COVERAGE_CATALOG.md](COVERAGE_CATALOG.md) §4, [CIRCUITS_INVENTARIO_FAMILIAS.md](CIRCUITS_INVENTARIO_FAMILIAS.md), [CIRCUITS_ORACULOS_TRIAJE.md](CIRCUITS_ORACULOS_TRIAJE.md), matrices y gates CI.

> Este registro no confunde enlaces a símbolos/tests con cobertura demostrada. Los estados de fase y cifras se conservan con sus fechas; no se afirma que las suites históricas sigan pasando en el árbol actual.

## 1. Estado acreditado y límites

- Inventario de 128 viñetas: 68 **ENLAZADO**, 49 **ENLAZADO_CON_LIMITE**, 9 **PARCIAL**, 0 **SIN_PRUEBA** y 2 **SIN_ENLACE** (C-09 «límites» y C-13 «trazabilidad metrológica»), según reconciliación documental de 2026-12-08.
- Los puntos 4–10, 15, 17 y 18 del contrato común siguen **NO_REVISADO** en todas las viñetas: casos normales/límite, dominio, hipótesis, métodos, selección, transformaciones, gráficas, tipos de ejercicio y errores típicos.
- Ninguna familia está CERTIFICADA. No hay CI de GitHub ejecutada para las fases citadas.
- La última suite completa documentada se detuvo al 37 % el 2026-12-07; no existe recuento completo vigente.
- Regla 11: el corpus oficial tiene coincidencias, discrepancias y parciales; los ejercicios reales de CI-9 están en catálogos Markdown y no constituyen todavía una batería pytest reproducible.

## 2. Pendientes por familia

### CIR-GAP-01 — C-01 Fundamentos y análisis sistemático
La implementación principal existe, pero falta demostrar ítem a ítem como operaciones con pasos:
- Supermallas.
- Reciprocidad.
- Tellegen.
- Transformación de fuentes.
- Selección/justificación del método en topologías límite y degeneradas.
- Oráculo independiente por cada teorema y no solo comparación entre dos solvers que compartan supuestos.

### CIR-GAP-02 — C-02 Equivalentes y C-07 dos puertos
- Completar inventario ítem a ítem de fuente de prueba, máxima transferencia, equivalentes con fuentes dependientes y verificación independiente.
- Cerrar conversiones z/y/h/g/ABCD/S, terminaciones, cascadas, impedancias y condiciones de reciprocidad/simetría por topología.
- Añadir pruebas de singularidad, puertos abiertos/cortocircuitados, redes activas y parámetros no convertibles.

### CIR-GAP-03 — C-03 DC/potencia y C-04 AC/fasores
- Cerrar tolerancias de componentes, peor caso, RSS y Monte Carlo (CI-12.3 no está cerrada).
- Inventariar por ejercicio convenciones RMS/pico, potencia compleja, conservación y signos.
- Acreditar el diagrama fasorial y corrección del factor de potencia en el espacio de entradas, no solo en ejemplos.
- Verificar conservación de potencia y energía con cargas, fuentes dependientes y modelos no lineales.

### CIR-GAP-04 — C-05 transitorios y C-06 Laplace
- Cerrar CI-6: simulación transitoria por trozos, conmutación/eventos, continuidad, condiciones iniciales, estabilidad y energía.
- Verificar eventos simultáneos, cambios de topología, rigidez, discontinuidades, pasos adaptativos y fallos de convergencia.
- C-06 tiene motor en CI-2, pero falta inventario completo de modalidades/casos límite y trazabilidad por tipo de ejercicio.

### CIR-GAP-05 — C-08 filtros, Bode y resonancia (PARCIAL)
Quedan límites documentados:
- Cobertura de topologías y espacio de entrada no exhaustiva; CI-9 no tiene cierre formal.
- Ruido y algunos máximos/condiciones reales siguen siendo numéricos o dependen de guardas/muestreo.
- El modelo de condensadores conmutados no incluye resistencia de interruptor, ruido kT/C, slew ni ruido completo; la inyección de carga usa una convención constante.
- `serie_global` no garantiza el óptimo global.
- El máximo real del OTA usa una guarda de 4096 puntos, no un certificado algebraico general.
- En la ola 30 el camino exacto del netlist real se extendió al OTA; el op-amp real no tiene la misma garantía exacta para todos los casos.
- Ampliar topologías, esquinas, sensibilidad, tolerancias, Monte Carlo y oráculos externos; cerrar CI-9 formalmente.

### CIR-GAP-06 — C-09 semiconductores (PARCIAL)
- Cerrar las discrepancias oficiales que siguen abiertas (incluida EHU-DIO-13) y documentar las discrepancias atribuibles a erratas de las fuentes.
- Añadir corpus oficial para los modos avanzados que hoy solo se contrastan con ngspice: Gummel-Poon ampliado, JFET inverso/puerta, parámetros térmicos y resistencias moduladas.
- Resolver/explicitar límites de Early, activa inversa, MOS de vaciamiento, JFET, regiones, recombinación/generación y modelos térmicos; no confundir un modelo SPICE compatible en un subconjunto con un modelo semiconductor universal.
- Las anchuras metalúrgicas de Gummel y contactos con S finita carecen de validación oficial; la unicidad del inverso por Newton no está demostrada.
- El cálculo de intervalos de regiones MOS por muestreo/bisección no es exhaustivo; el reparto de corriente exacto está limitado a cuatro lazos.
- Las sensibilidades de continua de lo que no tiene derivada escrita (Gummel-Poon, EKV, nivel 2, puertas de JFET) salen de la propia ley del dispositivo (2026-12-26, `tests/test_circuits_sensibilidad_transistores.py`); se rechazan las resistencias serie como parámetro del transistor y la de base modulada (`RBM`, `IRB`).
- Completar los dos ítems sin enlace y la dimensión «límites» del inventario.

### CIR-GAP-07 — C-10 analógico (PARCIAL)
- Cerrar formalmente CI-8/CI-9 y el catálogo de calculadoras.
- PLL y diseño inverso de convertidores aparecen como no soportados en el informe de CI-9.
- Completar y validar modelos de realimentación, estabilidad, osciladores, ruido, referencias, ADC/DAC y no idealidades con casos oficiales y simulador independiente.
- Diferenciar qué funciones son analíticas, muestreadas, aproximadas o rechazadas.

### CIR-GAP-08 — C-11 RF (PARCIAL)
- CI-10 no tiene gate propio ni cierre formal.
- Los 24 ítems CI-RF tienen límites declarados en 16; convertir cada límite en criterio de aceptación y pruebas de borde.
- Cerrar líneas con pérdidas/transitorios, Smith, adaptación, redes multi-puerto, parámetros S, amplificadores RF, ruido/no linealidad, guías y cavidades con segundo camino independiente.
- Resolver la propiedad canónica de Friis/ruido/presupuesto de enlace frente a SignalsLab y AerospaceLab; eliminar implementaciones duplicadas o convertirlas en adaptadores.

### CIR-GAP-09 — C-12 energía y tecnología (PARCIAL)
- CI-11 carece de gate propio y cierre formal.
- De 26 ítems CI-PW, 25 tienen límites declarados: convertirlos en contratos y pruebas explícitas.
- Completar y verificar convertidores DC-DC/aislados, inversores, magnéticos, térmica, fotovoltaica/baterías, cables, transformadores, PCB, EMC y fiabilidad.
- Límites concretos documentados: DCM solo en ciertas topologías; modelos ideales/simplificados en Ćuk/SEPIC, push-pull/puentes y magnéticos; balance de flujo declarado pero no simulado; modelos térmicos y parásitos parciales.
- Verificar diseño inverso, optimización, tolerancias y eficiencia frente a simuladores/oráculos independientes.

### CIR-GAP-10 — C-13 control y medida (PARCIAL)
- CI-12 no está cerrada formalmente.
- Trazabilidad metrológica es uno de los dos ítems SIN_ENLACE.
- Completar calibración, ajuste, valores aberrantes, independencia, sensores/acondicionamiento, ruido, adquisición y conversión ADC/DAC.
- Verificar GUM tipo A/B, propagación, correlaciones, incertidumbre combinada, sensibilidad, peor caso, RSS y Monte Carlo con fuentes y datos reales.
- Añadir trazabilidad instrumento → calibración → dato → incertidumbre → resultado/informe.

## 3. Pendientes transversales de fase, ejercicios y certificación

1. **CI-6:** cierre del transitorio por trozos y eventos.
2. **CI-8:** cierre del bloque de calculadoras y flujos asociados.
3. **CI-9:** cierre formal de dispositivos y analógico; integrar ejercicios reales como pruebas reproducibles. El conjunto dorado de exámenes reales está bloqueado por disponibilidad/permiso.
4. **CI-10 y CI-11:** crear y ejecutar gates propios para RF y energía/tecnología.
5. **CI-12:** cerrar control, medida, tolerancias y GUM.
6. **CI-13:** desbloquear el corpus dorado de exámenes reales o documentar cada fuente no disponible.
7. **CI-14 y CI-15:** están implementadas en su alcance declarado, pero falta cierre formal/documental y verificación actual.
8. **CI-16:** 60 de 62 filas hechas; las 2 restantes requieren intervención/material del usuario. Mantenerlas bloqueadas, no simular su cumplimiento.
9. Reconciliar `CIRCUITS_VALIDACION_OFICIAL.md`, `ci9_ejercicios_reales/`, las matrices y la guía de usuario con el estado real de cada caso.

## 4. Correcciones de esta rama que no deben volver a figurar como pendientes

- Evidencia AST suplementaria por símbolo/módulo, con reconocimiento de imports, alias, despacho CI-1 y aserciones dentro de funciones test.
- Refuerzo del despacho CI-1 para exigir imports coherentes del solver.
- Caché del análisis AST para evitar parseos repetidos.
- Nuevos campos de evidencia y aclaración de que una aserción en la función no prueba que valide la invocación concreta ni que el oráculo sea independiente.

La matriz mantiene los estados existentes: 260/260 significa referencia/enlace, no ejecución ni certificación. PR #321. No se han ejecutado tests ni CI en esta rama.

## 5. Orden recomendado

1. Resolver contratos comunes NO_REVISADO y dos ítems SIN_ENLACE.
2. Cerrar CI-6, CI-8 y CI-9; convertir los ejercicios reales en corpus automatizado.
3. Crear gates de CI-10/11/12 y cerrar C-09/C-10/C-11/C-12/C-13 con límites explícitos.
4. Cerrar trazabilidad por ítem: requisito → solver → UI → visualización → test → oráculo.
5. Cerrar CI-13/14/15/16 según bloqueos reales y emitir estado de certificación sin inflar cifras.

## 6. Regla de estado

Usar **implementado y verificado**, **implementado sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueado por fuente/permiso/material** o **fuera de alcance**. «ENLAZADO» no es un veredicto de completitud.
