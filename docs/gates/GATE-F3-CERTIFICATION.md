# GATE-F3-CERTIFICATION — F3-ext Implementación (F3.1)

> Autoridad de diseño: `docs/gates/GATE-F3-DESIGN.md` (F3.0, aprobado).
> Baselines: AcademicCore `3642ca5`, Conversor-HTML-A-MD `bad31042`.

## 1. Baseline inicial

- `main` limpio en `3642ca53deb0a04335d6766d90aecd34637abd75`
  (`cert: certify E0.4 explainable engineering deep observability`).
- Sin reset ni force-push. 6 commits de implementación + este gate.

## 2. Commits

```text
66f578c feat(f3): add canonical document digest
475f735 feat(f3): harden office/xml import boundaries and adapt OMML extraction
c866db2 feat(f3): unify formula normalization and add problem extraction
8ec0163 feat(f3): add document format adapters
1dbabb3 feat(f3): deepen HTML importer and add latex renderer
82c07c8 test(f3): add golden corpus
<este>  test(f3): certify f3-ext
```

## 3. Archivos

Nuevos (16): `documents/{limits,latex_norm,omml,office_security,formulas,
problems,terms,render_latex,toc,links,batch,docx_adapter,ipynb_adapter,
tabular_adapter,trace}.py`, `tests/{test_f3_ext,test_f3_golden}.py`.
Modificados (4): `documents/{ast,html_parser,__init__}.py`,
`tests/test_architecture.py` (allowlist stdlib `hashlib/json`),
`docs/migration/CONVERSOR-REUSE-MAP.md` (§F3.1). Ningún otro módulo tocado.

## 4–8. Clasificación final

- MIGRATED: OMML→LaTeX (+cases/borderBox), IPYNB adapter, tablas
  rowspan/colspan como spans estructurales, shielding math 9 fuentes,
  footnotes `[^n]`, mermaid/plantuml, metadata+encoding robusto.
- ADAPTED: `clean_latex_formula` canónica única (variante UC, flags
  `decimal_comma`/`frac_aggressive`, idempotente), fórmula/problema/
  término/Q→A extractors con provenance, DOCX (off-by-one corregido),
  CSV/XLSX, callouts normalizados (NOTE/TIP/WARNING/CAUTION/IMPORTANT/
  EXAMPLE/QUESTION), links exactos `.html→.md#anchor`, TOC/slugs NFKD.
- REIMPLEMENTED: batch (sorted/errores/caché/cancel), MD→HTML
  imprimible (no copiado: XSS/CDN sin SRI rechazados), XLSX sin pandas.
- REJECTED: fuzzy FS resolver, `extract_figs_from_scripts` (exige JS del
  curso), `problem_generator`, 37 solvers, UPCEngine, guías UPC, GUI Tk,
  lab HTML, `generate_q*`, SPICE/VHDL/C como artefactos F3.
- DEFERRED (a fecha del gate; ver addendum al final): OCR (UNSUPPORTED honesto), PDF tablas/imágenes avanzadas. Catálogo de referencia de modelos candidatos (no integrados ni evaluados aquí): `docs/reference/OCR-DOCUMENT-PARSING.md`
  (sin gap probado vs pypdf nativo), Anki pleno (solo exporter futuro).

## 9. Nuevos hallazgos (F3.1, ninguno oculto)

- `a` a nivel de bloque perdía el enlace (descenso genérico): rama
  explícita con `_inline_node` (`html_parser.py:255`).
- `SOLUTION_SPLIT` consumía la línea (`Solución: \boxed{2}` → solución
  vacía): captura el resto de línea como solución.
- Catalán `Solució` (sin `n`) no casaba: alternativa añadida.
- XLSX: ruta `xl/worksheets/` perdida al resolver rels: corregida.
- `put` devuelve hex (`cas:` lo antepone `extract_images`): contrato fijado.
- `TraceEvent RESULT` exige `result`: `record_import` siempre emite uno.
- Shorthand `4k7`: raw preservado, nunca float espurio.
- Ninguna capacidad Conversor adicional fuera de la matriz F3.0.

## 10. APIs

```text
Document.digest() -> str  (canonical_json + sha256, sin timestamps/history)
parse_docx/parse_ipynb/parse_csv/parse_xlsx/parse_tabular(data, ...) -> (Document, warnings)
extract_from_markdown / extract_from_document / deduplicate / formula_sheet
extract_problems_from_text / extract_problems_from_document
extract_terms / extract_qa
render_latex.render(doc) -> str
toc.slugify/toc_entries/render_toc · links.rewrite_target/rewrite_soup_links
batch.convert_batch(files, convert, progress/cancel/cache) -> BatchResult
trace.record_import(...) -> ExecutionTrace  (document.import)
omml.omml_to_latex / parse_omml_fragment · latex_norm.clean_latex_formula
```

## 11. AST

Canónico, `schema_version=1` sin bump, sin kinds nuevos (callouts=
`quote+[!TYPE]`, footnotes=`link(#fn)+quote`, task=`[x]` textual).
`test_architecture.py::test_ast_is_stdlib_only` verde (stdlib+hashlib/json).

## 12. Provenance

Toda extracción (`ExtractedFormula/Problem/Term/QA`) exige
`source+locator` (DOM path, `ast/i/j`, celda, `md:n`, página). Tests:
cada ítem extraído porta fuente válida.

## 13. Digest

`sort_keys/separators(, :)/ensure_ascii/allow_nan=False`; excluye
`created_at/modified_at/history`. Tests: estabilidad, cambio timestamp
→ mismo digest, diferencia semántica → distinto, orden attrs invariante.
Multiseed `0/11/random` verde. 10 digests dorados pineados.

## 14. Assets/F2

Data-URI→`put_bytes` (MIME real, caps), `word/media`, png IPYNB igual
vía; remotas `remote-not-fetched` (título fallback, sin fetch). Sin CAS
paralelo. Dedup por hash de contenido.

## 15. Security

Límites `documents/limits.py` (HTML 10MiB, tablas 10k celdas, B64 5MiB,
ZIP 1000 miembros/50MiB, XML depth 64/200k nodos, asset 20MiB).
ENTITY/DOCTYPE rechazados, traversal/symlink/bombas pineados,
`javascript:/data:/vbscript:` nunca reescritos y neutralizados en 3
capas, `eval/exec/compile/pickle/subprocess/network` ausentes
(auditoría grep: solo `re.compile` + `urllib.parse`). Sin macros,
sin ejecución de notebooks/JS.

## 16–18. D1/D2/D3

- D1: adapters tras la capa documents; `ast.py` stdlib-only; bs4/lxml/
  ET-zip solo en adapters; sin Qt/Tk/Flask/FS/red en dominio.
- D2: `AC-ADP-21x/22x/23x/24x/25x`, `AC-VAL-22x/23x/24x/25x`,
  `AC-UNS-250`; `UNSUPPORTED`/warning explícito, nunca `except:pass`
  silencioso; `to_ui_error` único intacto.
- D3: cero dependencias nuevas (stdlib + bs4/lxml/pypdf existentes;
  sin fitz/AGPL, sin pandas, sin genanki). MIT intacto.

## 19. E0.4

`documents/trace.py` usa el `TraceRecorder` certificado
(`document.import`): solo hechos reales, contenido acotado (conteos),
`TRACE_TRUNCATED` explícito por budget, un RESULT con resultado.
Sin infraestructura paralela.

## 20–21. Tests + golden corpus

- F3 relevante: **95 passed, 2 skipped** (reportlab ausente, path
  honesto) en 12.04 s: `test_f3_ext` (40), `test_f3_golden` (4),
  ast/documents/html/markdown/equiv/compat/pdf/architecture/
  provenance/reproducibility.
- `test_f3_ext.py`: matriz §48 completa (AST, HTML, math, problemas
  ES/CA/EN, PDF, DOCX, IPYNB, XLSX/CSV, assets, seguridad, batch,
  trace, renderers, TOC).
- `test_f3_golden.py`: 8 HTML + 2 DOCX con digest+bloques pineados,
  neutralización maliciosa, colisiones slug (`tema,tema-1,cafe`).

## 22. Performance (snapshot, sin regresión exigible pre/post)

```text
html_small 1.9 ms · html_large_200sec 203.6 ms · mathml_50eq 25.1 ms
formula_extract 2.8 ms · problem_extract_20 0.5 ms · docx_200para 4.2 ms
render_markdown 2.6 ms · render_latex 4.9 ms
```

## 23. Limitations (honestas)

PDF=tablas/imágenes/OCR UNSUPPORTED; XLSX lector mínimo (sin estilos/
fusión avanzada); fuzzy links OFF; `extract_figs_from_scripts`
UNSUPPORTED; heurísticas problema/término marcadas `heuristic=True`
(falsos positivos posibles); `==mark==` no-GFM.

## 24. Reproducibility

Suite completa en este entorno: 11 failed preexistentes CRLF
(`test_e0_execution_trace`, `test_f8q4`, `test_f8q5`), conjunto
byte-idéntico en worktree baseline `3642ca5` sin cambios F3.1
(verificado 2026-09-23) → **cero regresiones F3.1**. Resto del suite
passed. F3/GATE-F3.md no degradado (95 passed arriba).

## 25. Verdict

```text
F3.1 COMPLETE / CERTIFIED
```

## Addendum 2026-12-23 (posterior al gate, no recertificado)

- ZIP (F2): se ingiere. Se indexan los nombres y el texto de Markdown, texto,
  HTML y PDF; se lee en memoria con límites (rutas, enlaces, nº y tamaño de
  miembros). Un ZIP hostil o roto no se persiste. Los ZIP anidados no se abren.
  7z, rar y ejecutables siguen rechazados. `resources/zip_adapter.py`.
- PDF (F3): tablas detectadas por alineación de columnas (heurística: 3+ filas,
  mismas columnas, con números; sin celdas combinadas ni tablas partidas entre
  páginas), imágenes guardadas en el CAS (requiere Pillow) y OCR con Tesseract
  local de las páginas sin texto que traen imágenes (máx. 200 páginas). Las
  páginas dibujadas solo con vectores no se leen. El OCR es síncrono.
  `pdf/tables.py`, `infrastructure/pdf_ocr.py`.
- Evidencia: `tests/test_f2_zip_f3_pdf.py`, con PDF sintéticos. No se ha medido
  la calidad con documentos reales.
- El análisis de guías docentes sigue leyendo el PDF como texto corrido
  (sin tablas, imágenes ni OCR), para no partir filas.

### Segunda tanda (2026-12-23, no recertificada)

- Formatos indexados y convertibles a documento: DOCX, PPTX (diapositivas en
  orden, con notas), ODT/ODP/ODS, XLSX, CSV/TSV, IPYNB. También se indexan
  dentro de un ZIP. No se leen DOC/PPT/XLS antiguos ni dibujos o gráficos.
- Texto que no es UTF-8 (Windows-1252, UTF-16): se indexa.
- Búsqueda: los aciertos en el título van primero, las palabras de 4+ letras
  casan por prefijo y lo escrito entre comillas es una frase exacta.
- PDF: se quitan cabeceras, pies y números de página repetidos, y se reconstruyen
  párrafos, títulos y listas. Son heurísticas sobre el texto: pueden confundir
  un título con una línea o una lista, y no resuelven páginas a dos columnas.
- El documento generado (OCR incluido) se indexa y sobrevive a «Reindexar».
- Interfaz: importar varios archivos o una carpeta, y convertir en segundo plano.
- Los recursos ya importados en estos formatos se vuelven buscables al pulsar
  «Reindexar».
- Evidencia: `tests/test_f2_f3_formats.py`, con archivos sintéticos mínimos, no
  generados por Office ni LibreOffice.

### Tercera tanda (2026-12-23, probada con un corpus real, no recertificada)

Corpus privado de apuntes de un curso (no está en el repositorio): 312 PDF,
11 DOCX, 4 RTF, ZIP, código. Resultados de esa ejecución, sin valor general:

- 312/312 PDF se convierten a documento sin error. «Sin error» no significa
  que la maquetación sea fiel; títulos y tablas se revisaron solo por muestreo.
- Corregido: ningún ZIP válido se podía importar (faltaba el tipo de recurso).
- Tildes de PDF hechos con TeX recompuestas (`documents/pdf_text.py`).
- RTF: se lee el texto, no las imágenes.
- OCR: se descartan las líneas de baja confianza; 26 de 34 PDF escaneados
  quedan buscables. La calidad en manuscrito es mala y no está medida.
- Límite: las fórmulas y los símbolos de fuentes matemáticas salen mal
  (p. ej. `/H11005`). Un ZIP con más de 1000 archivos se rechaza.

### Cuarta tanda (2026-12-23, mismo corpus privado, no recertificada)

- Texto de PDF con PDFium (`pypdfium2`, BSD/Apache, opcional; sin él se usa
  pypdf). En el corpus: caracteres basura de 146.081 (pypdf) a 0 tras el
  filtrado, y unas 10 veces más rápido que pypdf. Los glifos sin equivalente
  Unicode se **eliminan**: «0 basura» no significa texto completo.
- Fuente Symbol traducida; MT Extra (flechas y circunflejos) reconocida por
  nombre o por proporción de glifos, para no leerlas como letras griegas.
  Las flechas sueltas se pierden.
- Las fórmulas salen linealizadas: se pueden buscar sus símbolos, no leerlas
  como ecuaciones.
- OCR sobre la página dibujada (también tinta vectorial). Manuscrito: mala
  calidad; 32 de 34 escaneados dan algún texto, no necesariamente útil.
- Biblioteca: carpeta y fragmento en cada resultado, coincidencia parcial si
  ninguna contiene todas las palabras, doble clic abre una copia del original
  (nunca programas ni scripts).

### Quinta tanda (2026-12-23, rendimiento; mismo corpus privado, no recertificada)

Cambios: el índice de búsqueda no borra antes de insertar un recurso nuevo y se
reconstruye en una transacción; una conexión abierta durante la importación por
carpeta; el PDF se abre una sola vez; las páginas escaneadas se leen con OCR en
paralelo (4 núcleos en esta máquina). Las filas sueltas de paréntesis altos
(`\x0c`) se filtran. `pypdfium2` y `pillow` pasan a `requirements.txt` y al lock.

Una medida por configuración salvo donde hay rango; contenedor Linux, 786 recursos.

| Medida | Antes, con PDFium | Ahora, con PDFium | Ahora, sin PDFium |
|---|---|---|---|
| Importar la carpeta | 26–31 s | 20–25 s | 119 s |
| Reindexar | 17 s | 13 s | 108 s |
| OCR de 34 escaneados | 284 s | 177–199 s | 177 s |
| Escaneados con algún texto | 32 | 32 | 26 |
| 60 búsquedas | 1,7–2,3 s | 1,7–2,2 s | 1,6 s |

Sin PDFium quedan menos tildes sueltas en el índice (15 frente a 78). Las
cifras de «basura 0» de tandas anteriores se medían sobre la exportación
MD/HTML de los PDF, no sobre el índice.

No verificado: el ejecutable de Windows con PDFium (`academicore.spec`).

### Sexta tanda (2026-12-23, fórmulas en exportadores y conversores; no recertificada)

Banco de 50 fórmulas (`tests/data/formulas.tex`, `tests/test_math_fidelity.py`),
con `pandoc` como oráculo independiente. La comparación mira los símbolos en
orden y el número de fracciones, raíces y filas; no compara la disposición.

- Exportar Word: ecuaciones nativas (OMML) e imágenes incrustadas.
- Exportar HTML: un solo archivo, MathML sin JavaScript, imágenes incrustadas.
  La calidad depende de que el equipo tenga una fuente matemática.
- Exportar PDF (nuevo): Chromium con el KaTeX incluido, sin conexión.
- Leer Word: ecuaciones en su sitio y sin duplicar, también en tablas.
- Leer Markdown (`$`, `$$`, `\[ \]`, `\( \)`) y HTML con MathML.

Una fórmula que el intérprete no entiende se muestra como código fuente.

No cubierto: fórmulas dentro de PDF (salen linealizadas, no se reconstruyen);
ecuaciones de PowerPoint y ODF; exportación LaTeX sin preámbulo ni compilación
probada; el resultado en Microsoft Word real (solo LibreOffice y `pandoc`);
PDF y HTML en Windows.

### Séptima tanda (2026-12-23, fidelidad de PDF; no recertificada)

Las fórmulas de un PDF no se pueden reconstruir desde su texto; en su lugar:

- Biblioteca, «Ver página»: la página tal como está, con las coincidencias de la
  búsqueda resaltadas, abriendo en la página que reúne más palabras buscadas.
- Exportar un PDF: a PDF sale el archivo original; a Word o HTML se ofrece una
  «copia fiel» (cada página como imagen a 150 ppp, texto no editable).
- Word con potencias como `10⁻¹²` escritas en superíndice: vuelven a ser texto
  (antes aparecían como ecuaciones sueltas `^{-}`, `^{12}`).

Límites: necesita pypdfium2; copia fiel hasta 300 páginas; en un escaneado no hay
texto que resaltar.

### Octava tanda (2026-12-23, PDF a Word/HTML editable; no recertificada)

`documents/pdf_hybrid.py`: la prosa sale como texto editable (acentos de LaTeX
recompuestos, exponentes y subíndices) y las fórmulas, figuras y tablas como
recortes de la página. Las páginas a dos columnas y las que no tienen texto
salen enteras como imagen.

Medido sobre un corpus privado de 312 PDF (3.566 páginas): 0 errores; todos los
caracteres con tinta acaban en el texto o dentro de un recorte. Eso no mide que
el texto extraído sea correcto ni que cada recorte esté bien cortado: la
apariencia se revisó a ojo en pocas páginas.

Límites: la clasificación texto/fórmula es heurística (una fórmula corta en
línea puede quedar como texto linealizado); el texto de una imagen o de un
recorte no se puede editar.

### Novena tanda (2026-12-23, diseño del Word sacado de un PDF; no recertificada)

`documents/pdf_docx.py`: una sección de Word por página, con su tamaño y
márgenes; familia tipográfica equivalente, cuerpo, negrita, cursiva, color,
superíndices, sangrías, centrado, justificado, tabuladores, líneas divisorias y
títulos navegables; fórmulas y figuras como recortes a su tamaño. Recupera
acentos sueltos de TeX (también en mayúsculas), ℝ, 𝒞 y las flechas largas. Si
una página no cabe se comprimen espacios y después recortes.

Medido: 312 PDF (3.566 páginas) sin errores, XML válido y sin caracteres con
tinta perdidos; 533 s → 381 s. Muestra de 40 PDF de hasta 30 páginas abierta con
LibreOffice: 39 conservan el número de páginas (una se pasa en 1).

No medido: Microsoft Word y Windows (las fuentes reales difieren de las de este
contenedor); parecido visual más allá de unas pocas páginas revisadas a ojo.

### Décima tanda (2026-12-23, PDF a Word: ecuaciones, columnas y rótulos; no recertificada)

- `documents/pdf_math.py`: reconstruye como ecuación de Word las fórmulas de
  fuentes TeX formadas por filas, fracciones, raíces, índices y operadores
  grandes. Con cualquier símbolo, trazo o línea sin explicar, se deja la imagen.
- Columnas sin adornos: dos celdas sin bordes con texto editable. Páginas con
  fondos o recuadros: la página dibujada sin la prosa, y cada línea de prosa
  como cuadro de texto en su sitio (lo matemático queda en el fondo).
- Diagramas: igual, el dibujo sin rótulos y los rótulos editables encima.

Medido sobre 312 PDF (3.566 páginas): 0 errores, 0 caracteres perdidos; 1.247
ecuaciones, ~48.000 cuadros de texto, 57 tablas de columnas. Con KaTeX como
composición independiente del banco de 50: 20 iguales, 0 distintas, 30
rechazadas. Las 40 muestras de la novena tanda conservan ahora todas el número
de páginas. **KaTeX no reproduce las fuentes TeX originales**: la primera versión
pasaba esa prueba y sin embargo leía mal ∑, ∫, primas y barras en PDF reales.
Tras corregirlo, una muestra aleatoria de 24 ecuaciones comparada a ojo dio 23
correctas y 1 dudosa. Una muestra así no descarta una tasa de error de varios
puntos: hay que revisar las ecuaciones antes de fiarse de ellas.

No cubierto: matrices, sistemas, acentos (vector, sombrero); texto dentro de
imágenes rasterizadas; líneas con símbolos en páginas superpuestas; Microsoft
Word y Windows.

### Undécima tanda (2026-12-23, matrices, sistemas, acentos, líneas con símbolos, escaneados; no recertificada)

- `pdf_math`: matrices y determinantes (delimitadores TeX unidos pieza a
  pieza), sistemas por casos, gorro, vector, barra, tilde y punto.
- `pdfium`: PDF TeX sin tabla Unicode. Los símbolos que el lector tiraba (entre
  ellos el signo menos: 893 en las primeras 40 páginas de cada PDF) se leen por
  su posición en la fuente. **La novena y décima tandas tenían ese defecto: hubo
  ecuaciones con el signo menos perdido.** El texto de la biblioteca (lectura y
  búsqueda) usa otra ruta y en ellos sigue saliendo mal: no corregido.
- Líneas con símbolos en páginas superpuestas: la prosa se reescribe por tramos;
  vectores, subíndices y gorros quedan dibujados.
- Escaneados: con Tesseract, solo las líneas impresas cuyas palabras tienen
  confianza de 92 o más se borran y se reescriben con su color. El manuscrito y
  lo dudoso quedan como imagen. Una palabra mal leída con confianza alta se
  colaría: no medido.

Medido: 312 PDF, 0 errores, 0 caracteres perdidos (antes de la corrección del
guion, que no cambia el número de glifos); unas 1.660 ecuaciones (antes 1.247).
KaTeX sobre 50: 26 iguales, 1 distinta (número combinatorio leído como columna,
de aspecto igual), 23 rechazadas. Muestras de 24 ecuaciones comparadas a ojo
destaparon el signo menos, la barra fina y el punto final; no descartan otros.

No cubierto: matrices o barras que el PDF dibuja con trazos en lugar de fuentes;
texto dentro de fotos sobre fondo no liso; Microsoft Word y Windows.

Estado conjunto (hecho y pendiente): `docs/F2_F3_BIBLIOTECA_Y_CONVERSION.md`.
