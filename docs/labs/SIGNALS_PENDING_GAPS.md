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

**Estado (2026-12-18): PARCIAL.** Detalle y evidencia en [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md).

Hecho, con evidencia:
- Inventario: las 17 pestañas usan 22 widgets, y hay 17 exportadores SVG.
- Los 22 widgets se pintan en los casos normal, vacío y no finito, en claro y oscuro y en las 8 variantes de contraste y visión, con el fondo comprobado contra los tokens.
- Galería PNG inspeccionada a mano.
- Defectos de fidelidad corregidos, con test de regresión cuando hay oráculo:
  - Gibbs: límite relativo al salto, ejes, título solapado.
  - Smith: NaN tratado como cortocircuito, r<0 recortado, ROE 99,9.
  - Parámetros S: BW «0 Hz» inventado, S21 recortado.
  - Stem: etiquetas redondeadas; series sin leyenda y del mismo color.
  - Cuantizador: reimplementado con niveles de sobrecarga erróneos.
  - Balance de enlace: fallo con NaN.
  - Muestreo: réplicas fijas y sin recorte.
  - Armónicos y DTMF: etiquetas invisibles y redondeadas.
  - Radar: umbral fuera del eje y pico inventado.

Sigue pendiente:
- Renderers para los tipos §19 que no existen: ROC, PSD de Welch, curvas LMS/RLS, retardo de grupo, I/Q complejo y curvas de error. Las pestañas 13–17 solo usan `StemPlotWidget`.
- Tests de inversión de etiquetas en los widgets. Hoy solo los tienen los exportadores; en los widgets hay regresiones puntuales e inspección visual.
- Medición de contraste por etiqueta, lectores de pantalla, barrido de tamaños y DPI.
- Exportación vectorial desde la UI: ninguna pestaña llama a `export_*_svg`.

### SIG-GAP-02 — Certificación visual SVG/renderer

**Estado (2026-12-18): VERIFICADO para los 17 exportadores en los casos y consumidores nombrados; no es una certificación universal.** Ver [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md) §§3–5.

Hecho, con evidencia:
- Contrato de documento: XML, viewBox, atributos finitos, nada fuera del lienzo, referencias resueltas, escape de texto y 44 entradas degeneradas.
- Fidelidad de datos: las marcas se invierten a través de las etiquetas de los ejes y se comparan con oráculos independientes (forma cerrada o motor).
- Consumidor Qt `QSvgRenderer` y consumidor Chromium, este con comprobación del recorte.
- 25 mutantes: 24 muertos y 1 equivalente.
- Defecto de portabilidad corregido: `rgba()` se pintaba negro en Qt en 7 exportadores.

Sigue pendiente:
- Otros consumidores: Firefox, Inkscape, PDF/LaTeX.
- Tamaños distintos del de por defecto.
- Qt ignora `clipPath` (SVG Tiny 1.2), así que en Qt la geometría recortada desborda el marco. Es una limitación del consumidor documentada, no corregida en los documentos.
- Ejecución en CI.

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

Rama `claude/modest-heisenberg-2ash32` (2026-12-18), con ejecución local y sin CI:
- Contrato y fidelidad de los 17 exportadores SVG.
- Portabilidad `rgba()` → `#rrggbb` + opacidad.
- Auditoría de los 22 widgets y de las 8 variantes de tema.
- Consumidor Chromium.
- Galería `tools/signals_render_gallery.py`.
- Correcciones de fidelidad listadas en SIG-GAP-01.

Comandos y recuentos en [SIGNALS_RENDERER_AUDIT.md](SIGNALS_RENDERER_AUDIT.md) §5.

## 4. Orden recomendado

1. SIG-GAP-01/02: renderers §19 que faltan (ROC, PSD, LMS/RLS, retardo de grupo), exportación SVG desde la UI e inversión de etiquetas en los widgets (los 17 exportadores ya están verificados; ver SIGNALS_RENDERER_AUDIT.md).
2. SIG-GAP-03: fijar pestañas y reconciliar la documentación/UI.
3. SIG-GAP-04/05: completar oráculos, corpus y reproducibilidad.
4. SIG-GAP-06: límites de conformidad multimedia.
5. SIG-GAP-07: contratos canónicos entre Labs.

## 5. Regla de estado

Separar **implementado y verificado**, **implementado sin verificar**, **parcial con límite**, **pendiente de implementación**, **bloqueado por fuente/datos** y **fuera de alcance**. XML válido no significa gráfica científicamente correcta.
