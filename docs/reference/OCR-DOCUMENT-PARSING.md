# Referencia: modelos OCR / parseo de documentos largos

> **Estado:** catálogo de referencia, creado el 2026-11-19. **No integrado, no
> ejecutado, no certificado.** Sirve para no redescubrir estas opciones si en
> algún momento se decide abrir el hueco `OCR` que F3 declara como
> `UNSUPPORTED` (`GATE-F3-CERTIFICATION.md:48,153`).
>
> Las cifras son **afirmaciones de sus autores o de los leaderboards que ellos
> citan**, medidas en sus propios benchmarks. No son comparables entre sí
> (OmniDocBench v1.5, v1.6, olmOCR-Bench, ParseBench-2 miden cosas distintas)
> y no han sido reproducidas aquí.

## 1. Por qué se guarda esta referencia

`pyproject.toml:18-20` declara una única dependencia de runtime (`PySide6`), el
proceso de ingestión es determinista y usa CAS con SHA-256, y F3 está cerrada
con OCR y tablas/imágenes avanzadas de PDF explícitamente fuera de alcance.
Ninguno de estos modelos encaja hoy sin una fase de cambio aprobada: exigen
frameworks de ML, GPUs, pesos grandes y, en algunos casos, ejecución de código
remoto al cargar el modelo.

| Modelo | Licencia | Tamaño | Métrica declarada | Stack declarado | Veredicto para AcademicCore |
|---|---|---:|---|---|---|
| Unlimited OCR 2 (Baidu) | MIT (código y pesos) | 3B, BF16 | SOTA en MPDocBench y MarathonDocBench; SR-SWA con atención casi constante por página | `torch==2.13.0`, `transformers==4.52.1`, `trust_remote_code=True`, PyMuPDF; SGLang personalizado; probado en A800-80GB | Referencia para documentos muy largos; **no integrable tal cual** |
| PaddleOCR-VL-1.6 | Apache 2.0 | ~1B | **96.33 %** en OmniDocBench v1.6; récord también en v1.5 y Real5-OmniDocBench; textos, fórmulas y tablas | PaddlePaddle 3.2.1 + `paddleocr[doc-parser]>=3.6.0`, vLLM opcional; la tarjeta HF marca `custom_code` | El más compacto de los tres y el mejor en parseo estructurado declarado; candidato eventual si se quiere OCR local |
| olmOCR 2 (Ai2) | Apache 2.0 | 7B, BF16 y FP8 | **82.4** en olmOCR-Bench; 82.3 en escaneos matemáticos antiguos, 84.9 en tablas, 83.7 en multicolumna | Basado en Qwen2.5-VL-7B; pipeline propio con Markdown/HTML/LaTeX; FP8 alcanza 3400 tok/s en una H100 | El más afín al contenido académico (fórmulas, tablas, tesis); coste y huella mayores |

## 2. Unlimited OCR 2 — Baidu

- Fuentes: [GitHub](https://github.com/baidu/Unlimited-OCR),
  [modelo en Hugging Face](https://huggingface.co/baidu/Unlimited-OCR-2),
  [anuncio en X](https://x.com/baidu_inc/status/2114910381311512987).
- Mecánica: Sparse Reference Sliding Window Attention (SR-SWA) comprime las
  interacciones texto-visión en un conjunto fijo de referencias (p. ej. 512
  tokens), de modo que el coste por página deja de crecer con la longitud.
- Licencia MIT tanto en código como en pesos; 3B parámetros, BF16; hay 17
  cuantizaciones publicadas (no verificadas aquí).
- Requisitos según el README: Python 3.10, `torch==2.13.0`,
  `transformers==4.52.1`, `trust_remote_code=True`, PyMuPDF; para producción,
  servidor SGLang con una rueda personalizada y una A800-80GB.
- Utilidad potencial: el único de los tres pensado explícitamente para
  documentos de cientos de páginas en una sola pasada.
- Bloqueo: `trust_remote_code=True` ejecuta código del modelo al cargarlo,
  incompatible con la postura de seguridad actual del repo; además exige GPU
  y dependencias que no están en `pyproject.toml`.

## 3. PaddleOCR-VL-1.6 — PaddlePaddle

- Fuentes: [modelo en Hugging Face](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6),
  [repositorio PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR).
- Modelo compacto (~1B) con codificador visual de resolución dinámica estilo
  NaViT y ERNIE-4.5-0.3B. La tarjeta oficial declara 96.33 % en OmniDocBench
  v1.6, con liderazgo en texto, fórmulas y tablas, y récord en
  Real5-OmniDocBench (escaneo, deformación, foto de pantalla, iluminación e
  inclinación).
- Licencia Apache 2.0; arquitectura compatible con 1.5 (migración sin coste);
  la tarjeta HF marca `custom_code` y publica 27 cuantizaciones.
- Stack declarado: `paddlepaddle-gpu==3.2.1` (CUDA 12.6) y
  `paddleocr[doc-parser]>=3.6.0`, con servidor vLLM opcional; también hay ruta
  `transformers>=5.0.0` solo para reconocimiento a nivel de elemento.
- Utilidad potencial: tamaño pequeño, salida JSON/Markdown y buen manejo de
  tablas/fórmulas; plausible como backend local si algún día se acepta una
  dependencia pesada.
- Bloqueo: requiere PaddlePaddle y GPU; el pipeline oficial no es deterministic
  bit a bit entre hardware, y el formato de salida tendría que mapearse al AST
  de F3 con validación propia.

## 4. olmOCR 2 — Allen Institute for AI

- Fuentes: [blog Ai2](https://allenai.org/blog/olmocr-2),
  [repositorio](https://github.com/allenai/olmocr),
  [modelo BF16](https://huggingface.co/allenai/olmOCR-2-7B-1025).
- 7B basado en Qwen2.5-VL-7B, entrenado con 270 000 páginas y recompensas
  verificables mediante "unit tests" de OCR (estructura de tabla, fidelidad
  matemática, orden de lectura).
- Salida estructurada directa: Markdown para estructura, HTML para tablas y
  LaTeX para fórmulas. Declara 82.4 en olmOCR-Bench, por encima de Marker
  (76.1) y MinerU (75.8) en ese benchmark; 82.3 en escaneos matemáticos
  antiguos, 84.9 en tablas y 83.7 en multicolumna.
- Licencia Apache 2.0; pesos BF16 y FP8; el FP8 declara 3400 tokens/s en una
  H100. Incluye pipeline de inferencia, herramientas de lotes y scripts de
  fine-tuning.
- Utilidad potencial: es el que mejor encaja con el dominio del proyecto
  (fórmulas LaTeX, tablas y documentos académicos), y su marco de evaluación
  por pruebas verificables es conceptualmente afín a la regla 11.
- Bloqueo: 7B y el rendimiento citado exigen GPU de servidor; más huella de
  instalación que los dos anteriores.

## 5. Qué NO implica este catálogo

- No se ha descargado ningún modelo, ejecutado inferencia ni medido VRAM,
  latencia o precisión en este repositorio.
- No se afirma que uno sea "el mejor" en el dominio de AcademicCore: solo se
  recogen sus propias cifras en benchmarks diferentes.
- No cambia el estado de F3: OCR sigue siendo `UNSUPPORTED` y no hay backend
  nuevo. Abrirlo exigiría fase de cambio aprobada, gate específico, reglas de
  salida al AST/CAS y validación con ejercicios oficiales escaneados.
- Si se llega a evaluar, el protocolo mínimo sería: revisión de pesos fijada,
  cuantización declarada, hardware y VRAM medidos, muestras académicas con
  respuesta oficial, comparación de texto/LaTeX contra fuente, y veredicto
  explícito de si merece una fase. Nada de eso está hecho aquí.
