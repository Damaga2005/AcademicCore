# KaTeX (vendido offline)

- Versión: **0.16.11**, del paquete npm `katex` (https://registry.npmjs.org/katex/-/katex-0.16.11.tgz).
- Integridad del tarball comprobada el 2026-11-18 contra el registro npm:
  `sha512-RQrI8rlHY92OLf3rho/Ts8i/XvjgguEjOkO1BEXcU3N8BqPpSzBNwV/G0Ukr+P/l3ivvJUE/Fa/CwbS6HesGNQ==`
- Licencia: MIT (`LICENSE`, copia literal del paquete).
- Copiado: `dist/katex.min.js`, `dist/katex.min.css` y solo las fuentes `.woff2` de `dist/fonts/`.
  El CSS también nombra `.woff` y `.ttf`; Chromium (QWebEngine) usa `.woff2`, así que los demás formatos
  no se incluyen. Si algún día falta un glifo, revisar esto primero.
- `SHA256SUMS`: sumas de los ficheros copiados; `tests/test_latex_view.py` las comprueba.
- Sin CDN ni red: `ui/latex_view.py` carga estos ficheros desde disco.
