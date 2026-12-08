# AerospaceLab — validación oficial: geográficas ↔ geocéntricas y topocéntricas (EPSG/OGP Nota Guía 7-2)

**Fuente.** OGP Surveying and Positioning Guidance Note number 7, part 2, *Coordinate Conversions and Transformations
including Formulas*, noviembre de 2009 (rev. 40), §2.2.1-§2.2.3, págs. 79-84. Es la documentación oficial de fórmulas
del conjunto de parámetros geodésicos EPSG. Copia descargada el 2026-12-08 del espejo de distribución de pkgsrc
(`epsg-docs-200911/G7-2.pdf`), porque epsg.org solo ofrece la versión vigente. El texto se extrajo con `pdftotext`.

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_epsg_gn7_2.py`.
- Dominio: `tests/test_aero_topocentricas.py`. Comprueba U, V, W contra una base local construida en float con gradientes
  numéricos de la posición sobre el elipsoide; también la ida y vuelta, «1 m hacia arriba = W» y los rechazos.

**Motor nuevo:**
- `geocentricas` y `geodesicas`: aceptan 1/f; la directa comprueba la ida y vuelta (`Site` gana `checks`/`verified`).
- `topocentricas(origin=…, point=…)` y `desde_topocentricas`, sobre `ground.topocentric` y `ground.from_topocentric`.
  El origen y el punto se dan por x, y, z o por latitude, longitude, height.
- Segundos caminos: la rotación conserva la norma, Rᵀ·UVW devuelve el vector diferencia, e ida y vuelta.

**Tolerancia.** Una unidad del último dígito impreso. Los ángulos en grados, minutos y segundos pasan por el analizador
del motor con tolerancia de 0.001″.

| Ejemplo | Cantidades | Coinciden |
|---|---:|---:|
| §2.2.1 (9602) X, Y, Z → φ (rad y DMS), λ (DMS), h | 4 | 4 |
| §2.2.2 (9836) origen por X, Y, Z → φO, λO; U, V, W | 5 | 4 |
| §2.2.3 (9837) directa: XO, YO, ZO; U, V, W desde geográficas | 6 | 6 |
| §2.2.3 (9837) inversa: X, Y, Z; φ, λ (rad y DMS); h | 8 | 7 |
| **Total** | **23** | **21** |

**Discrepancias** (xfail estricto, acotadas):
- 9836, λO = 0.0872664625 rad. La nota parece truncar: 5° E exactos son 0.08726646259971… rad, que se redondea a
  …626. El motor da 0.08726646260198 desde los XO, YO, ZO impresos a 0.1 mm.
- 9837, λ de la inversa = 0.03716765908 rad. Son once decimales con U, V, W impresos al mm (1 mm ≈ 1.6E-10 rad). El
  motor, con los datos impresos, da 0.037167659126; los DMS de esa misma inversa sí coinciden.

**Ítems:**
- TV-02 pasa a OFICIAL.
- TV-26 (nuevo, OFICIAL): topocéntricas.

**Qué no prueba:**
- Solo estos tres ejemplos, todos en WGS 84 y en el hemisferio norte.
- La base local float cubre otros cuadrantes, el polo y el antimeridiano, pero es un oráculo, no un caso oficial.
