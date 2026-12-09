# CI-9 · UMA DE · Informe de la pasada 2 (exámenes 7 a 11)

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)** (UMA, R. Navas-González),
`31_DE_uma_examenes.pdf`, 128 páginas, 16 exámenes completos con solución.
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`. Catálogo detallado: `CATALOGO.md`.
Rango de esta pasada: exámenes 7 a 11 (págs. 61-98). Fecha: 2026-12-07, reejecución 2026-12-08.

## Recuento

| Concepto | Nº |
|---|---|
| Casos intentados en esta pasada (máx. 15) | **11** (10 ejercicios del rango + 1 revisión) |
| En alcance (con enunciado, datos y respuesta oficial transcritos) | 10 |
| **coincide** | **10** en alcance (UMA-13; UMA-14, 15, 17, 19, 20 desde el 2026-12-08; UMA-11, 12, 16 y 18 desde el 2026-12-09) + **1** revisión (UMA-21) |
| **discrepa** | **0** |
| **parcial** | **0** (UMA-16 y 18 lo fueron hasta el 2026-12-09: faltaba la función lógica) |
| **no soportado** | **0** |
| **excluido** | 0 |

Los problemas de teoría (semiconductor intrínseco/extrínseco, familias lógicas, MOS de
puerta flotante, RAM, memorias, curvas del BJT, bandas de energía...) no son magnitudes
calculables y no se cuentan como casos: se citan en el índice. Un conjunto que coincide
valida solo esos ejercicios, con los modelos transcritos: no prueba la corrección general
del motor.

**Revisión 2026-12-08:** con `tramos_bjt` (BJT a tramos + diodos `Vγ`, característica de
transferencia exacta y `niveles_logicos`), UMA-15, UMA-17 y UMA-20 pasan a **coincide** y
UMA-11 a **parcial** (`PCC = 12 mW` sigue sin soporte). Prueba en
`tests/test_circuits_tramos_bjt_oficial.py`. El mismo día, con MOS de nivel 1 resueltos junto a
diodos `Vγ`, UMA-14 (carga de vaciamiento) y UMA-19 pasan a **coincide** y UMA-16 y 18 a **parcial**; prueba en
`tests/test_circuits_mos_tramos_oficial.py`.

**Revisión 2026-12-09:** con `inverso_tramos.identifica_parametros` (Newton sobre la
característica exacta, con búsqueda de la fracción que anula los residuos), UMA-12 pasa a
**parcial**: `VBEon`, `VCEsat`, `β`, los niveles y `NM` coinciden exactos; `RC` para
`PCC = 3 mW` sigue sin soporte. Prueba en `tests/test_circuits_inverso_oficial.py`. El mismo día,
con la definición de consumo estático de la solución (potencia de `VCC` con la salida a 0 lógico) en
`consumo_estatico`, UMA-11 (`PCC = 12 mW`) y UMA-12 (c) (`RC = 2.9 kΩ`) pasan a **coincide**.
Después, con `tramos_bjt.tabla_verdad` (resuelve cada combinación de entradas y nombra la función
si es una de las estándar; lógica positiva con los dos niveles de salida, el criterio de la
solución), UMA-16 y 18 (función **NOR**) pasan a **coincide**.

## Lo que el motor resolvió

- **UMA-13** (Examen 8, P3(a)): NOR NMOS con carga de enriquecimiento, `Va = Vb = 0 V`,
  `VDD = 10 V`, `VT = 2 V`, `β = 0.05 mA/V²`. El OP da `Vo = 7.999999991 V` (oficial 8 V) y
  `P(VDD) = 0 W` (oficial 0). Único caso del rango resuelto entero.
- **UMA-21** (revisión de UMA-05a, Examen 3 P2 con `VI = 0 V`): tras el arreglo del sellado
  del OP con potencia nula, el motor da `vo = 5 V` y `P = 0 W`, que coincide con la solución
  oficial. Antes abortaba con `InvarianteRota`; revisa el estado «parcial» de UMA-05.

El otro arreglo del 2026-12-07 (rd del diodo en inversa) no afecta a ningún caso de este
rango: ninguno usa el diodo en inversa con resistencia serie (eso era UMA-06/07, de la pasada
anterior).

## Carencias del motor encontradas (se anotan, no se implementan aquí)

1. **Diodos con modelo tensión umbral (`Vγ`) en el solver no lineal:** `corre` exige
   `Is`, `n` y `Vt`; los enunciados de DE dan `Vγ` (y a veces `Rd`) y no `Is`. Declarar un
   `Is` de defecto sería inventar el modelo (UMA-11, 16, 18, 19, 20).
2. **BJT a tramos en circuito** (`VBEon`, `β`, `VCEsat`): el solver no lineal exige
   Ebers-Moll con `Is`, y el solucionador a tramos solo admite diodos (UMA-11, 12, 15, 17, 20).
3. **Mezcla de dispositivos en `tramos`:** no se pueden combinar diodos `Vγ` con MOS o BJT
   en el mismo circuito (UMA-11, 16, 18, 19, 20).
4. **MOS de vaciamiento (`Vto < 0`):** el modelo nivel 1 lo rechaza y la calculadora
   `calc_inversor_mos` también exige `Vtl > 0` (UMA-14).
5. **Análisis simbólico por regiones:** no hay API que devuelva la expresión `vo(vi)` ni el
   intervalo de validez por regiones (UMA-15, 17, 20a).
6. **Resolución inversa:** no hay API que, dados niveles lógicos, márgenes, `TW` y `LS`,
   deduzca `VBEon`, `VCEsat`, `β` o `RC` (UMA-12). **Resuelto en parte el 2026-12-09**
   (`identifica_parametros`: `VBEon`, `VCEsat` y `β`; `RC` por `PCC` no).
7. **Familias lógicas:** no hay calculadora de niveles lógicos, márgenes de ruido, ancho de
   transición, excursión ni consumo estático (UMA-11, 12).

## Índice de lo pendiente

Numeración de exámenes según el índice del PDF (pág. 9). Páginas del PDF.

| Examen | Curso/convocatoria | Págs. | Hecho | Pendiente |
|---|---|---|---|---|
| 7 | ITIG 04/05 ordinario (17-6-2005) | 61-70 | P1 (UMA-11), P2 (UMA-08, pasada 1) | P3-P5 (teoría) |
| 8 | ITIG 04/05 septiembre (21-9-2005) | 71-78 | P1 (UMA-12), P2 (UMA-09, pasada 1), P3 (UMA-13/14) | P4-P5 (teoría) |
| 9 | ITIG 05/06 ordinario (23-6-2006) | 79-86 | P1 (UMA-15), P2 (UMA-16) | P3-P5 (teoría) |
| 10 | ITIG 05/06 extraordinario (6-9-2006) | 87-92 | P1 (UMA-10, pasada 1), P2 (UMA-17), P3 (UMA-18) | P4-P5 (teoría) |
| 11 | ITIS 06/07 junio (13-6-2007) | 93-98 | P5 (UMA-19), P6 (UMA-20) | P1-P4 (teoría) |

No quedan apartados calculables sin intentar en el rango: los que faltan son cuestiones de
teoría que el protocolo no cuenta como casos. Las repeticiones entre exámenes (9/10) se han
catalogado por separado cuando el enunciado pedía algo distinto (UMA-17 añade el tramo activo).

## Qué no está probado

- Los 2 casos que coinciden (UMA-13 y la revisión UMA-21) solo validan esos ejercicios con
  las redes y modelos transcritos: no demuestran nada sobre los demás.
- Las redes de los casos a tramos se transcribieron del enunciado y de las ecuaciones de la
  solución (las figuras del PDF son dibujo vectorial): la falta de valor del motor no
  depende de la transcripción, pero esta no se ha contrastado con una imagen de la figura.
- No se ha ejecutado la suite completa de tests ni CI: solo comandos dirigidos.