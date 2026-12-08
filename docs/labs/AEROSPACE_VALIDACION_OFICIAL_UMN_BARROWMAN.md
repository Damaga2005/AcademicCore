# AerospaceLab — validación oficial: centro de presiones de Barrowman (Univ. de Minnesota, AEM 1905)

> **Estado 2026-12-08.** AS-18 (Barrowman) pasa de PUBLICADA (Braeunig) a **OFICIAL**: **8/8 cifras coinciden**,
> 0 discrepan, 0 no soportadas; 3 grupos excluidos. Ejecutado en local; **sin CI de GitHub**. Valida solo este
> cohete; no prueba la corrección general (reglas 1-2).

## Fuente

- **Documento:** University of Minnesota, Aerospace Engineering and Mechanics, AEM 1905 «High-Power Rocketry».
- **Hoja:** *Homework — Fall 2016*, «Center of Gravity and Center of Pressure Calculation Spreadsheet», hoja «SAMPLE», 1 página.
- **Descarga:** el 2026-12-08, desde <https://dept.aem.umn.edu/~./faculty/flaten/AEM1905RocketrySampleDocuments/CG_and_CP_spreadsheet_sample_calc.pdf>.
- **Método:** las diapositivas del curso (`CG_and_CP_Slides.pdf`) lo citan: J. Barrowman, *Technical Information Report 33*, Centuri Engineering Company, 1966.
- **Tipo de fuente:** solución de ejemplo de un curso universitario, publicada por el departamento. No se ha localizado el TIR-33 original con su ejemplo.

## Enunciado transcrito (pulgadas)

- **Ojiva:** cónica, de 4.00 in, con diámetro 2.00 in.
- **Cuerpo:** sin transición.
- **Aletas:** 4.
  - Cuerdas: a = 3.00 in, b = 2.00 in.
  - Flecha: m = 1.00 in.
  - Semienvergadura: s = 2.00 in.
  - Cuerda media: l = 2.06 in, tal como la da la hoja (con √(s² + (m + (b−a)/2)²) saldría 2.0616).
  - r = 1.00 in.
  - Borde de ataque a 11.00 in de la punta.

**Test:** `tests/test_aero_validacion_oficial_umn_barrowman.py`.
- Llama a `problems.centro_de_presiones` sin los datos de transición.
- **Tolerancia:** una unidad del último dígito impreso (2 decimales).

## Casos

| Magnitud | Oficial | Motor | Resultado |
|---|---:|---:|---|
| Coeficiente del conjunto de aletas | 6.97 | 6.9694 | coincide |
| Factor de interferencia | 1.33 | 1.3333 | coincide |
| C_N ojiva | 2.00 | 2 | coincide |
| X ojiva (in) | 2.66 | 2.664 | coincide |
| C_N aletas | 9.29 | 9.2925 | coincide |
| X aletas (in) | 12.10 | 12.1000 | coincide |
| C_N total | 11.29 | 11.2925 | coincide |
| **CP (in)** | **10.43** | 10.4288 | coincide |

## Excluido

| Elemento | Motivo |
|---|---|
| Productos «CP station × normal coeff» (5.33, 112.42) y su suma 117.75 | Pasos intermedios |
| CG 7.83 in y margen estático 1.30 calibres | El CG suma los pesos de las piezas; queda fuera de AS-18 |
| Rótulo «Ogive nose cone» de la segunda tabla | Contradice la primera tabla («Conical»). La estación 2.66 = 0,666·4.00 es la cónica, así que se transcribe «cónica» |

## Cambios en el motor

- **Unidades:** `statement` admite longitudes en `in` (0,0254 m) y `ft` (0,3048 m), ambas exactas por definición.
- **Transición:** `rocket.barrowman` usa 1/(1+q) en lugar de (1−q)/(1−q²).
  - Es la misma fórmula, pero ya no divide por cero cuando q = 1 (sin transición).
  - Se ha contrastado con la forma impresa en float para q ≠ 1.
- **Vistas nuevas:** `fin_interference`, `cn_fins_isolated` y `x_*_in`.
- **Sin transición:** `centro_de_presiones` acepta omitir los cuatro datos de transición. O se dan los cuatro o ninguno.

## Evidencia independiente y mutaciones

`tests/test_aero_estado_lambert_propulsion.py` comprueba:
- la forma original de X_T y C_N,T en float;
- que el CP no depende de X_P cuando no hay transición;
- que las conversiones de pulgadas y pies son exactas;
- que C_N,F = interferencia × coeficiente aislado.

Mutaciones:
- **Mueren 3 de 4:** 1/(1+q) → 1/(2+q), factor de pulgadas y orden de los campos.
- **Equivalente para el CP:** `l_transition` = 1 m con d_F = d_R. Con C_N,T = 0, la longitud no influye.

## Qué no prueba

- Ojivas ojival y parabólica.
- Transiciones (cono o falda).
- 3 y 6 aletas.
- Régimen fuera del subsónico con ángulo de ataque pequeño.
