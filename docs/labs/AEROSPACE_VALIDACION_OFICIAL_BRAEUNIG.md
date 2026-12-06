# AerospaceLab — validación con los problemas resueltos de Braeunig (regla 11)

> **Estado 2026-12-06.** Segundo catálogo de validación del laboratorio aeroespacial. Cubre el corte
> «AE maniobras» (`domain/circuits/orbital/{maneuvers,rocket}.py` y las entradas nuevas de
> `problems.py`; matriz en [`AEROSPACE_AE_MANIOBRAS_MATRIX.md`](AEROSPACE_AE_MANIOBRAS_MATRIX.md)) y la
> Hohmann alrededor de la Tierra del corte anterior. Ejecutado en local (Linux, Python 3.13); **la CI de
> GitHub no se ha ejecutado**. Una coincidencia valida solo el apartado nombrado, no la corrección
> general del motor (reglas 1-2).

## Fuente

Robert A. Braeunig, *Rocket & Space Technology*, «Example Problems»:
<http://www.braeunig.us/space/problem.htm>. Constantes: «Basic Constants»,
<http://www.braeunig.us/space/constant.htm>. Ambas descargadas el 2026-12-06 por HTTP (el HTTPS del sitio
presenta un certificado de otro dominio). Las páginas **no** se guardan en el repositorio: el test
transcribe enunciado y cifra impresa y cita el número de problema.

**Qué tipo de fuente es.** Una colección de problemas con solución desarrollada que publica su autor en
su web; **no** es un examen universitario ni un libro revisado por pares. Se usa porque trae enunciados
legibles y soluciones numéricas impresas para el contenido de este corte (cambio de plano, maniobra
combinada, un impulso tangente, escape, esfera de influencia, ecuación del cohete), que el mazo de
TU Delft del corte anterior no cubre. Una cifra de esta fuente es una referencia publicada, no una
verdad garantizada: por eso las discrepancias se diagnostican y no se dan por buenas ni por malas sin más.

**Constantes.** Los enunciados no dan μ ni el radio de la Tierra; las soluciones los toman de la página
«Basic Constants» y los imprimen: radio de la Tierra **6 378,14 km** y GM de la Tierra
**3,986005×10¹⁴ m³/s²**. El test usa los valores **que imprime la solución**. La página de constantes
actual da 6 378,137 km para el radio ecuatorial (la diferencia mueve los radios 3 m y no cambia ninguna
cifra en alcance a la precisión impresa). En 5.1 la solución usa GM del Sol = 1,327124×10²⁰ m³/s² y
1 AU = 149,597870×10⁹ m, que es lo que se transcribe (la página de constantes da 1,32712438×10²⁰).

**Enunciados encadenados.** Varios enunciados remiten a otro («the satellite in problem 4.1», «the
spacecraft in problem 1.1», «the transfer orbit in problem 5.1»): se transcriben los datos de ese otro
enunciado. La órbita geosíncrona de 4.19, 4.20 y 4.22 se da con el periodo del enunciado 4.3
(86 164,1 s), que es el que cita la solución («From problem 4.3»); el motor calcula el radio.

## Método

- Test: `tests/test_aero_validacion_oficial_braeunig.py`.
- Cada caso **solo transcribe** el enunciado como texto «valor unidad» (`"200 km"`, `"86164.1 s"`,
  `"28 deg"`, `"30 kg/s"`, `"5 kPa"`) y la cifra impresa. El motor hace todas las cuentas: radios desde
  altitud o periodo, conversiones, Δv desde velocidades inicial y final (1.4), masa de cada etapa (1.12),
  presión ambiente nula «in a vacuum» (`vacuum=True`, 1.1).
- **Tolerancia**: una unidad del último dígito impreso. **Los ceros finales de un entero cuentan como
  significativos** (lectura estricta): la fuente no dice cuántas cifras quiso dar y no se adivina a
  posteriori. Esta regla produce discrepancias que una lectura por cifras significativas no daría (4.3,
  4.30, 5.1-TOF_s); se dejan como discrepancias con su diagnóstico.
- Cada problema se resuelve además por segundo camino dentro del motor (`verified`), y
  `test_every_problem_verified_by_second_path` lo exige.

## Recuento

| Categoría | Apartados |
|---|---|
| En alcance (cifras de enunciados soportados) | **50** |
| Resueltos por el motor y coinciden | **44** |
| Discrepan (`xfail` estricto, diagnóstico abajo) | **6** |
| No soportados (problemas con cifra impresa fuera de este motor) | **32 problemas** |
| Excluidos | 0 |

`test_catalogue_counts` fija 44 / 6 / 32.

## Tabla de casos

Valores del motor redondeados a 8 cifras para la tabla; el test compara con 50 dígitos.

| Id | Oficial | Motor | Unidad | Tolerancia | Resultado |
|---|---|---|---|---|---|
| 1.1-F | 96500 | 96500 | N | 1 | coincide |
| 1.2-dv | 192 | 191.81375 | m/s | 1 | coincide |
| 1.3-M0 | 94000 | 93999.98 | kg | 1 | coincide |
| 1.3-Mp | 19000 | 18999.98 | kg | 1 | coincide |
| 1.4-t | 377 | 377.11183 | s | 1 | coincide |
| 1.6-Isp | 255 | 254.92905 | s | 1 | coincide |
| 1.12-C1 | 2550 | 2549.729 | m/s | 1 | coincide |
| 1.12-C2 | 3138 | 3138.128 | m/s | 1 | coincide |
| 1.12-dv1 | 3313 | 3312.8195 | m/s | 1 | coincide |
| 1.12-dv2 | 5623 | 5622.7706 | m/s | 1 | coincide |
| 1.12-dvT | 8936 | 8935.5901 | m/s | 1 | coincide |
| 4.1-v | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.2-P | 5310 | 5309.6466 | s | 1 | coincide |
| 4.19-ViA | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.19-VfB | 3075 | 3074.6601 | m/s | 1 | coincide |
| 4.19-VtxA | 10239 | 10238.848 | m/s | 1 | coincide |
| 4.19-VtxB | 1597 | 1597.3887 | m/s | 1 | coincide |
| 4.19-dvA | 2455 | 2454.5873 | m/s | 1 | coincide |
| 4.19-dvB | 1478 | 1477.2715 | m/s | 1 | coincide |
| 4.20-e | 0.780729 | 0.78072867 | — | 0.000001 | coincide |
| 4.20-nu | 157.670 | 157.67028 | ° | 0.001 | coincide |
| 4.20-phi | 46.876 | 46.875557 | ° | 0.001 | coincide |
| 4.20-ViA | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.20-VfB | 3075 | 3074.6601 | m/s | 1 | coincide |
| 4.20-VtxA | 10388 | 10387.624 | m/s | 1 | coincide |
| 4.20-VtxB | 2371 | 2370.7354 | m/s | 1 | coincide |
| 4.20-dvA | 2604 | 2603.3639 | m/s | 1 | coincide |
| 4.20-dvB | 2260 | 2260.1626 | m/s | 1 | coincide |
| 4.20-dvT | 4864 | 4863.5265 | m/s | 1 | coincide |
| 4.20-E | 2.11688 | 2.1168881 | rad | 0.00001 | coincide |
| 4.20-TOF_s | 11931 | 11931.457 | s | 1 | coincide |
| 4.20-TOF_h | 3.314 | 3.3142936 | h | 0.001 | coincide |
| 4.21-Vi | 7558 | 7557.8641 | m/s | 1 | coincide |
| 4.21-dv | 1054 | 1054.4199 | m/s | 1 | coincide |
| 4.22-dvA | 2455 | 2454.5873 | m/s | 1 | coincide |
| 4.22-dvB | 1826 | 1825.4095 | m/s | 1 | coincide |
| 4.23-theta | 3.259 | 3.2591787 | ° | 0.001 | coincide |
| 4.25-vesc | 11009 | 11008.607 | m/s | 1 | coincide |
| 4.29-vinf | 3325 | 3325.7444 | m/s | 1 | coincide |
| 5.1-e | 0.230769 | 0.23076923 | — | 0.000001 | coincide |
| 5.1-nu | 146.488 | 146.48806 | ° | 0.001 | coincide |
| 5.1-E | 2.41383 | 2.4138332 | rad | 0.00001 | coincide |
| 5.1-TOF_d | 194.77 | 194.76221 | días | 0.01 | coincide |
| 5.2-gamma | 44.43 | 44.432659 | ° | 0.01 | coincide |
| 4.3-r | 42164170 | 42164175 | m | 1 | discrepa (xfail estricto) |
| 4.19-atx | 24371155 | 24371157 | m | 1 | discrepa (xfail estricto) |
| 4.19-dvT | 3933 | 3931.8588 | m/s | 1 | discrepa (xfail estricto) |
| 4.22-dvT | 4281 | 4279.9968 | m/s | 1 | discrepa (xfail estricto) |
| 4.30-R | 925000 | 924613.28 | km | 1 | discrepa (xfail estricto) |
| 5.1-TOF_s | 16827800 | 16827455 | s | 1 | discrepa (xfail estricto) |

## Diagnóstico de las 6 discrepancias (no demostrado)

Ninguna se ha corregido en el motor ni en la tolerancia. Diagnóstico probable, con la cuenta que lo apoya:

- **4.3-r** (42 164 170 frente a 42 164 174,8 m): la cifra impresa parece redondeada a 7 cifras
  significativas; con la lectura estricta (el cero final cuenta) difiere 4,8 m.
- **4.19-atx** (24 371 155 frente a 24 371 157,4 m): la solución suma el radio geosíncrono **ya
  redondeado** de 4.3 (42 164 170): (6 578 140 + 42 164 170)/2 = 24 371 155 exactos. El motor usa el radio
  sin redondear.
- **4.19-dvT** (3 933 frente a 3 931,86 m/s) y **4.22-dvT** (4 281 frente a 4 280,00 m/s): la solución
  suma Δv **ya redondeados** (2 455 + 1 478 = 3 933; 2 455 + 1 826 = 4 281). Cada sumando coincide dentro
  de la tolerancia; la suma de los redondeos se sale de una unidad.
- **4.30-R** (925 000 frente a 924 613 km): la cifra impresa parece redondeada a 3 cifras
  significativas; con la lectura estricta difiere 387 km.
- **5.1-TOF_s** (16 827 800 frente a 16 827 455 s): la solución usa a = 194,48×10⁹ m, el semieje
  **redondeado** (1,300 AU = 194,4772×10⁹ m). Con el semieje redondeado, T ∝ a^(3/2) aumenta en un factor
  ≈ 1 + 2,2×10⁻⁵, unos 360 s, lo que da ≈ 16 827 820 s. La cifra en días (194,77) sí coincide.

## No soportados (32 problemas, con cifra impresa)

Fuera del motor de este corte. Se listan para no dar la fuente por cubierta:

- **Propulsión y cohetes**: 1.5 (velocidad de salida con datos de gráficas), 1.7 (área de garganta),
  1.8 (área de salida y relación de áreas), 1.9 (cámara de combustión), 1.10 (combustión de sólido),
  1.11 (densidad de propulsante), 3.1 (centro de presiones de Barrowman).
- **Órbitas** (falta entrada de enunciado o el motor): 4.4–4.11 (elipse desde perigeo/apogeo,
  apagado con ángulo cenital), 4.12 (elementos con tiempo sidéreo), 4.13–4.15 (Kepler y posición en
  la órbita), 4.16–4.18 (perturbaciones lunisolares, J2, arrastre), 4.24 (nodos de intersección),
  4.26–4.28 (hipérbola de sobrevuelo y tiempo hiperbólico).
- **Interplanetario**: 5.3–5.5 (Lambert y elementos desde r, v), 5.6–5.7 (V∞ vectoriales y
  aproximación con distancia de paso), 5.8 (asistencia gravitatoria no simétrica).

Varios (4.4–4.15) los resuelve en parte el paquete `orbital` existente (F16) con funciones en SI, pero
sin entrada de enunciado: no cuentan como validados.

## Qué no demuestra este catálogo

- No demuestra corrección general: valida solo los 44 apartados que coinciden.
- No contrasta el modelo (dos cuerpos, impulsivo, coplanario salvo en el cambio de plano) con vuelos
  reales.
- No sustituye a una fuente universitaria: es una colección publicada por su autor.
- La bielíptica no tiene caso en esta fuente: su única evidencia son las pruebas de dominio (reducción a
  Hohmann con rb = r2 y umbrales de la literatura lejos de la frontera).
- CI de GitHub sin ejecutar.

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_braeunig.py -rxX
```

Resultado observado: `46 passed, 6 xfailed` (44 casos, la comprobación de segundo camino y el recuento; 6
discrepancias como `xfail` estricto).
