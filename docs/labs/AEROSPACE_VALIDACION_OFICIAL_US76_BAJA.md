# AerospaceLab — validación oficial: Atmósfera Estándar de EE. UU. 1976 entre 0 y 86 km (tabla I)

**Fuente.** *U.S. Standard Atmosphere, 1976*, NOAA-S/T 76-1562 / NASA-TM-X-74335 (NASA NTRS 19770009539), el mismo
escaneo usado para AS-17b. Tabla I, «Geometric Altitude, Metric Units»: páginas impresas 53-67 (pares del PDF, 68-82).
La tabla 8 (M/M0, pág. 9) se consultó para interpretar la banda de 80-86 km. Los números se leyeron en las imágenes de
las páginas, porque la capa de texto del escaneo es ilegible. Solo se tomaron filas cuyo exponente se ve en la cabecera
de su grupo.

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_us76_baja.py`.
- Tests de dominio previos: `test_standard_atmosphere_*` en `tests/test_aero_estado_lambert_propulsion.py`.

**Entrada.** El test solo da la altitud geométrica. El motor (`atmosfera_estandar`) convierte a geopotencial e integra
las siete capas. La vista nueva `pressure_mb` evita que el test convierta unidades.

**Tolerancia.** Una unidad del último dígito impreso.

| Bloque | Altitudes | Cantidades | Coinciden |
|---|---:|---:|---:|
| 0-60.5 km (troposfera a mesosfera baja) | 14 | 42 | 42 |
| 73-85.5 km | 16 | 48 | 46 |
| **Total** | **30** | **90** | **88** |

**Discrepancias** (xfail estricto, cota 1.6 unidades): ρ a 84 km (9.6940E-6 frente a 9.69387E-6) y a 85.5 km
(7.5641E-6 frente a 7.56398E-6). Entre 80 y 86 km la diferencia relativa entre la tabla y ρ = P·M0/(R*·TM) oscila con
los dos signos (de −2.3E-5 a +3.3E-5), mientras T y P coinciden. Se atribuye, sin confirmarlo, a cómo trató el programa
de la norma la interpolación de M/M0 en esa banda. No se ensancha la tolerancia.

**Temperatura entre 80 y 86 km.** La tabla I imprime T = TM. La norma (págs. 9-10) dice que el usuario debe multiplicar
por M/M0 (tabla 8). El motor devuelve esa misma columna. La temperatura cinética corregida no se calcula: es un hueco
declarado, no un resultado.

**Ítems.** AS-17 pasa a OFICIAL.

**Qué no prueba:**
- Solo estas 30 filas.
- No hay corrección M/M0 de T, número de partículas ni camino libre medio en 80-86 km.
- No hay propiedades derivadas (velocidad del sonido, viscosidad).
