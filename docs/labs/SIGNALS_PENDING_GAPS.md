# Registro consolidado de pendientes — SignalsLab

**Corte documental:** 2026-12-16.  
**Base de auditoría:** `main` en `fec4f921821d69689ed9a13e2e6f5e0c64f2279b`; seguimiento de auditoría/renderers en `audit/signals-traceability`.  
**Fuentes:** [SIGNALS_LAB.md](SIGNALS_LAB.md) §§34–41, [SIGNALS_COVERAGE_MATRIX.md](SIGNALS_COVERAGE_MATRIX.md), [SIGNALS_TRACEABILITY_AUDIT.md](SIGNALS_TRACEABILITY_AUDIT.md), [SIGNALS_LAB_README.md](SIGNALS_LAB_README.md), [SIGNALS_LAB_AUDIT_2026-12-11.md](SIGNALS_LAB_AUDIT_2026-12-11.md).

> El núcleo SST/TRS y sus familias avanzadas están documentados como implementados en la rama `signals/lab-complete`. Eso no significa que la evidencia visual, la integración en la línea canónica y la certificación de cada renderer estén cerradas.

## 1. Estado implementado que se conserva

El inventario documenta biblioteca de señales, LTI, convolución, Z/S, Fourier/FFT, espectro, muestreo/reconstrucción, cuantización, STFT/Welch, FIR/IIR, Parks–McClellan, multirrate/polifase, procesos estocásticos, detección, estimación, Wiener, LMS/RLS, comunicaciones digitales, sincronización, FEC, OFDM, MIMO, audio/voz, compresión multimedia, sensores y DSP de punto fijo.

Las fases SG-18…SG-25 aparecen como implementadas en el alcance declarado en `SIGNALS_LAB.md`. El estado de la rama `signals/lab-complete` y su integración con `main` debe seguir expresándose con precisión; no asumir que una referencia documental equivale a merge.

## 2. Pendientes funcionales y de integración

### SIG-GAP-01 — Auditoría de fidelidad visual por requisito

La matriz de familias enlaza módulos, servicios, pestañas y pruebas, pero la auditoría por renderer sigue marcada **POR AUDITAR** para varias familias.

Pendiente:
- Verificar cada tipo de gráfica del catálogo §19: señales reales/complejas I/Q, espectros lineales/dB, fase y retardo de grupo, PSD, espectrogramas calibrados, correlación, ROC, curvas de error, LMS/RLS, filtros, polos/ceros, ojo, constelaciones y cadenas de transmisión.
- Validar ejes, unidades, normalización, ventana, frecuencia de muestreo, semilla, parámetros y límites del modelo.
- Comprobar clipping, leyendas, escalas, ticks, legibilidad, precisión numérica, tema claro/oscuro y accesibilidad.
- Contrastar cada renderer con los datos estructurados que recibe; no basta con que el SVG sea XML válido.
- Verificar exportación vectorial y comparación sincronizada con datos reproducibles.

### SIG-GAP-02 — Certificación visual SVG/renderer

La PR #323 corrige el sufijo numérico sobrante en 17 renderers y entidades XML no válidas en dos de ellos. Los tests añadidos parsean XML, comprueban raíz SVG, viewBox, dimensiones y atributos numéricos/points finitos.

Sigue pendiente:
- Validación visual real (capturas/inspección) de todos los renderers, tamaños y temas.
- Verificación de geometría, escalas, etiquetas, clipping, superposición y legibilidad; el parseo XML no certifica estos aspectos.
- Pruebas de exportación SVG y su representación en los consumidores soportados.
- Cobertura de todos los renderers, no solo los 18 documentos actualmente generados en los tests de auditoría.

### SIG-GAP-03 — UI, pestañas y documentación contradictoria

Los documentos históricos contienen recuentos incompatibles de pestañas (10, 12 y referencias posteriores a 17) y expectativas antiguas de pruebas UI. Pendiente:
- Inspeccionar la UI real de la rama canónica y fijar un único catálogo de pestañas con nombres, rutas y responsabilidades.
- Reconciliar `test_signals_trs.py`, pruebas específicas de pestañas posteriores, `SIGNALS_LAB_README.md`, `SIGNALS_LAB.md` y `SIGNALS_COVERAGE_MATRIX.md`.
- Auditar estilos locales, colores de error y fondos de gráficas en tema oscuro/claro (hallazgos de 2026-11-20).
- Confirmar que todas las pestañas delegan en servicios y que la UI no contiene lógica de solver.

### SIG-GAP-04 — Corpus académico y oráculos

La regla 11 reconcilia ES-01…ES-171 con fuentes UPC y corpus global, pero no todas las familias tienen fuentes oficiales abiertas ni todos los oráculos cubren el espacio de parámetros.

Pendiente:
- Mantener un estado individual por caso: coincide, discrepa, parcial, no soportado o fuente inaccesible.
- Ampliar fuentes oficiales de Tratamiento del Senyal cuando estén disponibles; documentar el bloqueo de P3/P8 y cualquier material no accesible sin afirmar que se ha revisado.
- Añadir casos de borde y propiedades por familia (señales cortas, frecuencia de Nyquist, aliasing, ventanas degeneradas, polos en frontera, cuantización extrema, canales mal condicionados, baja BER y semillas).
- Asegurar que simulaciones Monte Carlo comparan teoría e intervalos de confianza y que el oráculo no reutiliza la misma implementación.
- Distinguir discrepancias de la fuente académica de defectos del motor.

### SIG-GAP-05 — Contratos de datos experimentales y reproducibilidad

El contrato académico transversal exige conservar adquisición y procedencia. Pendiente de verificar homogéneamente en todos los flujos:
- frecuencia de muestreo, duración, número de muestras y cuantización;
- configuración del instrumento/adquisición y calibración cuando proceda;
- semilla, versión del motor, parámetros, datos crudos y procesados;
- incertidumbre/ruido separados de la discrepancia del modelo;
- reproducción exacta de ejecuciones y exportación de datos/gráficas.

### SIG-GAP-06 — Multimedia y estándares

El pipeline DCT/DPCM/LPC está implementado en el alcance descrito, pero no equivale a compatibilidad completa con estándares de producción.

Pendiente/limitación:
- Compensación de movimiento y estándares de vídeo avanzados permanecen fuera del núcleo documentado.
- Delimitar con claridad los formatos, perfiles, tasas, calidad y métricas admitidos para audio, imagen y vídeo.
- Añadir corpus externo de conformidad, pruebas de round-trip y métricas objetivas por perfil.

### SIG-GAP-07 — Fronteras con otros Labs

La arquitectura documenta ownership compartido y varias convergencias ya realizadas; queda verificar que no reaparezcan duplicidades:
- RF, líneas, Smith, parámetros S y Touchstone pertenecen a CircuitsLab; Signals debe consumir la API canónica, no mantener otro solver RF paralelo.
- Q, pulsos, BER y geometrías de constelación usan el motor común de comunicaciones; `trs_digital.py` debe mantenerse como adaptador donde corresponda.
- Friis/ruido/presupuesto de enlace debe tener contrato canónico y ownership resuelto con Circuits/Aerospace.
- Punto fijo y cuantización deben compartir convenciones con Digital Design para coeficientes y hardware, sin duplicar el motor.
- Mantener la separación entre TRS 230918 (procesos, detección, estimación, Wiener y adaptativo) y módulos de comunicaciones históricamente llamados TRS.

## 3. Correcciones de esta rama que no deben volver a figurar como pendientes

- Reparación de 17 renderers SVG que emitían una `f` sobrante en atributos numéricos.
- Sustitución de entidades XML nombradas inválidas por referencias numéricas.
- Ampliación del test de auditoría a XML completo, raíz, viewBox, dimensiones, atributos numéricos y coordenadas finitas.
- Auditoría de 22 familias y reconciliación ES-01…ES-171 en la documentación.

PR #323. No se han ejecutado tests ni CI en esta rama; las correcciones requieren validación visual posterior.

## 4. Orden recomendado

1. SIG-GAP-01/02: verificación visual y certificación de renderers.
2. SIG-GAP-03: fijar pestañas y reconciliar la documentación/UI.
3. SIG-GAP-04/05: completar oráculos, corpus y reproducibilidad.
4. SIG-GAP-06: límites de conformidad multimedia.
5. SIG-GAP-07: contratos canónicos entre Labs.

## 5. Regla de estado

Separar **implementado y verificado**, **implementado sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueado por fuente/datos** y **fuera de alcance**. XML válido no significa gráfica científicamente correcta.
