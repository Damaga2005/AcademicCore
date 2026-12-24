# Biblioteca, lector, exportadores y conversión (F2/F3): hecho y pendiente

Estado a 2026-12-23. Resume el trabajo del PR #339 y el PR que le sigue. El
detalle por tandas está en `gates/GATE-F3-CERTIFICATION.md` (addenda). Nada de
esto está recertificado: las medidas valen para lo que se probó.

## Hecho

### Importar e indexar
- ZIP (ningún ZIP válido se podía importar), **ZIP anidados acotados hasta profundidad 2** (`MAX_ZIP_DEPTH = 2`, con `safe_open_zip` y topes acumulados de ficheros y caracteres), carpetas y varios archivos a la vez.
- DOCX, PPTX, ODT/ODP/ODS, XLSX, CSV/TSV, IPYNB, RTF y texto cp1252/UTF-16.
- PDF: texto con PDFium (opcional), fuentes Symbol y MT Extra, tildes de TeX,
  **recuperación de signos en ranuras de control TeX sin tabla Unicode (`CMSY`/`CMMI`/`CMR`, p. ej. signo menos y griegas) también en lectura e indexado FTS5**,
  tablas, imágenes, cabeceras repetidas, títulos y listas; OCR local.
- Importación, reindexado y OCR más rápidos.

### Buscar y leer
- Orden por relevancia, prefijo, frase entre comillas y coincidencia parcial.
- Carpeta y fragmento en cada resultado, lo buscado resaltado, «Ver página» y
  abrir una copia del original.

### Exportar y convertir
- Word con ecuaciones reales e imágenes; HTML en un archivo con MathML; **LaTeX
  autónomo (`tex`/`latex`) con preámbulo completo (`article`, `amsmath`,
  `amssymb`, `graphicx`, `hyperref`, escape de caracteres especiales y fórmulas
  preservadas)**; PDF sin conexión. Lectura de ecuaciones de Word, Markdown y MathML.
- PDF a Word «editable» o «copia fiel»; **PDF a HTML editable con reconstrucción
  de ecuaciones TeX a MathML, lectura en orden de páginas limpias a dos columnas
  vía `zones()` y OCR por líneas en escaneados (con recorte de página completa
  como respaldo)**; desde un PDF, a PDF sale el original.

### PDF a Word editable
- Tamaño de página, márgenes, familia de letra, color, sangrías, justificado,
  tabuladores, líneas y títulos navegables.
- Ecuaciones reconstruidas desde fuentes TeX, con matrices, determinantes,
  sistemas por casos, gorros y vectores.
- Columnas en celdas; páginas con fondos como dibujo con la prosa encima;
  rótulos de diagramas editables.
- Escaneados: se reescriben las líneas impresas leídas con seguridad.
- Signos que se perdían en PDF TeX sin tabla Unicode (menos, griegas), solo en
  esta conversión.

### Fuera de F2/F3
- La lectura de PDF y el OCR de enunciados de Circuits salen del dominio a
  `infrastructure/circuits_enunciado_archivos.py`.
- La prueba del selector de Digital incluye las pestañas «Avanzado» y «Placa DE2».

## Medido
- 312 PDF privados (3.566 páginas): 0 errores, 0 caracteres con tinta perdidos,
  XML válido; unas 1.660 ecuaciones; unos 530 s.
- 40 de esos PDF abiertos con LibreOffice conservan el número de páginas.
- Fórmulas compuestas con KaTeX y releídas (50): 26 iguales, 1 distinta (número
  combinatorio como columna), 23 rechazadas.
- La apariencia y las ecuaciones reales solo se han mirado por muestreo.

## Falta

### Errores conocidos
- ~~El texto de la biblioteca (lectura y búsqueda) pierde el signo menos en PDF TeX sin tabla Unicode~~: corregido en `pdfium._read()` mediante `_recover_tex_controls()` (verificado con prueba unitaria sintética; pendiente de re-medir sobre el corpus privado de 312 PDF).
- Las ecuaciones convertidas pueden tener errores sin detectar; hay que
  revisarlas. Cada muestra comparada a ojo destapó alguno.
- En páginas superpuestas puede quedar algún solape o desajuste.
- El OCR puede leer mal una palabra con confianza alta; no está medido.

### No cubierto
- Fórmulas que el PDF dibuja con trazos, o con fuentes que no son de TeX: imagen.
- Vectores, subíndices y gorros en líneas con símbolos de páginas superpuestas.
- Manuscrito y texto sobre fondos no lisos: imagen.
- En PDF a HTML editable, los rótulos flotantes sobre figuras/fondos no lisos
  siguen saliendo como recorte (a diferencia de Word editable con cajas de texto).
- DOC/PPT/XLS antiguos, 7z, rar, ZIP anidados de profundidad > 2 o de más de
  1000 archivos acumulados; ecuaciones de PowerPoint y ODF; dibujos y gráficos
  de Office.
- La exportación LaTeX autónoma (`standalone_latex`) está verificada
  estructuralmente con pruebas unitarias, pero no compilada contra `pdflatex`/`xelatex`
  en entorno local ni CI.

### No comprobado
- Microsoft Word, Windows y el ejecutable empaquetado con PDFium.
- La suite completa (unas 8 h) y la CI: los PR se fusionan sin ella.
- Recertificación de F3.

## Pruebas que fallan

Ejecutadas en la rama con estos cambios y en `main` sin el último: la misma
lista. Las causas no se han revisado una por una. Solo cubre los ficheros que se
ejecutaron.

Un fichero no llega a ejecutarse: `tests/test_circuits_boix_rull.py` (al
cargarlo: «el resultado no es racional»).

Fallan 40 pruebas:

- `tests/test_aero_estado_lambert_propulsion.py::test_orbital_modules_no_bare_abs_or_dangerous_imports`
- `tests/test_aero_maniobras.py::test_new_modules_no_dangerous_or_ui_imports`
- `tests/test_aero_precision_menos_unario.py::test_sin_menos_unario_sobre_ctx[orbital]`
- `tests/test_circuits_actions_reachable.py::test_every_control_tab_fits_at_1440`
- `tests/test_circuits_ci12_ui_robustez.py::test_las_pestanas_estan`
- `tests/test_circuits_ci13_ocr_real.py::test_ocr_real_con_tesseract_instalado`
- `tests/test_circuits_ci16_dependencias.py::test_simulaciones_de_fisica_sin_numpy_rehusan_en_vez_de_romper`
- `tests/test_circuits_ci16_dependencias.py::test_sin_dependencias_cientificas_se_importa_todo_src`
- `tests/test_circuits_ci16_rendimiento_motor.py::test_f2_cincuenta_transistores`
- `tests/test_circuits_ci4_biblioteca_componentes.py::test_regla_de_procedencia_y_forma[kw9-…]`
- `tests/test_circuits_ci6_perf.py::test_transitorio_10000_pasos_50_nodos_no_lineal`
- `tests/test_circuits_inventario_contrato.py::test_el_documento_esta_al_dia`
- `tests/test_circuits_inventario_familias.py::test_el_documento_esta_al_dia`
- `tests/test_circuits_matriz_trazable.py::test_el_documento_generado_esta_al_dia`
- `tests/test_circuits_mit_ocw_6003_mathlab2_motor.py::test_hw3_p1_numeros_complejos`
- `tests/test_circuits_mos_vaciamiento.py::test_ekv_sigue_exigiendo_vto_positivo`
- `tests/test_circuits_mosfet_nivel2.py::test_mos2_base_contra_ngspice`
- `tests/test_circuits_mosfet_nivel2.py::test_mos2_efecto_cuerpo_contra_ngspice`
- `tests/test_circuits_mosfet_nivel2.py::test_mos2_uexp_ucrit_contra_ngspice`
- `tests/test_circuits_mosfet_nivel2.py::test_mos2_vmax_contra_ngspice`
- `tests/test_circuits_resolutor_calculadoras.py::test_la_lista_fija_encuentra_lo_mismo_que_el_recorrido_del_paquete`
- `tests/test_circuits_sensibilidad_diodo_ngspice.py::test_coincide_con_diferencias_finitas_del_motor[cola_inversa_ikf_isr]`
- `tests/test_circuits_tudelft_formulas_motor.py::test_q1_q_total_de_la_tanque_y_tolerancias_parcial`
- `tests/test_d5_contracts.py::test_all_used_marks_are_registered`
- `tests/test_dl13_accesibilidad_idioma.py::test_las_doce_pestanas_estan_construidas`
- `tests/test_dl13_accesibilidad_idioma.py::test_ningun_texto_visible_en_ingles`
- `tests/test_dl13_accesibilidad_idioma.py::test_todo_control_de_la_pagina_digital_tiene_nombre_accesible`
- `tests/test_dl13_mensajes.py::test_inventario_amplio_de_textos_del_dominio`
- `tests/test_dl13_mensajes.py::test_inventario_de_textos_del_dominio`
- `tests/test_dl13_textos_regional.py::test_frases_fuera_del_catalogo_solo_bajan`
- `tests/test_dl13_textos_regional.py::test_la_pagina_entera_lee_el_catalogo`
- `tests/test_dl13_textos_regional.py::test_no_quedan_literales_de_texto_en_las_vistas`
- `tests/test_dl13_textos_regional.py::test_titulos_de_las_pestanas_del_catalogo`
- `tests/test_e01_explainable_expansion.py::test_e01_z04_layering`
- `tests/test_e0_execution_trace.py::test_e0_x01_no_dynamic_execution`
- `tests/test_f8d3_ac_mna.py::test_security_no_ngspice_in_core`
- `tests/test_f8q6_f15_logic_analyzer.py::test_q6_x01_ui_never_touches_the_digital_domain`
- `tests/test_f8q7_certification.py::test_q7_s03_dependency_direction`
- `tests/test_product_windows.py::test_go_menu_complete`
- `tests/test_theme_no_hex.py::test_no_literal_colours_outside_theme`

Además, `test_circuits_ci6_perf.py` mide tiempos y en carga puede fallar una u
otra de sus pruebas.
