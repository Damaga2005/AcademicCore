# Lucide (iconos vendidos offline)

- Versión: **1.69.0**, del paquete npm `lucide-static` (https://registry.npmjs.org/lucide-static/-/lucide-static-1.69.0.tgz).
- Integridad del tarball comprobada el 2026-11-20 contra el registro npm:
  `sha512-n51UItv/qDzvu/UQixn0eSkp3hXppIJg0sRvtltb+rEO0XH2tyqFmtLsaUWu3SiAD0/7NHj/LH0eJlJJL5F4Ew==`
- Licencia: ISC (`LICENSE`, copia literal del paquete).
- Copiado: solo los 32 SVG de la tabla de §5 del spec visual-shell, sin cambios, desde `icons/`.
- `SHA256SUMS`: sumas de los ficheros copiados; `tests/test_icons_present.py` las comprueba.
- Pintado: `ui/icons.py` (`make_icon`) cambia `currentColor` por el token y el grosor a 1,5 px del tamaño final.
