# CI-9 · UMA DE (3) · Informe de la pasada: exámenes 12-16

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)** (UMA, R. Navas-González),
`31_DE_uma_examenes.pdf`, 128 páginas. Rango: **exámenes 12 a 16** (págs. 99-128).
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`. Catálogo detallado: `CATALOGO.md`.
Fecha: 2026-12-07.

## Recuento

| Concepto | Nº |
|---|---|
| Casos intentados en esta pasada (máx. 15) | **12** |
| En alcance (enunciado, datos y respuesta oficial transcritos) | 11 |
| **coincide** | **8** (UMA-DE3-04, 12 desde el 2026-12-08; UMA-DE3-01, 05, 06, 07, 08, 09 desde el 2026-12-09) |
| **discrepa** | **3** (UMA-DE3-10: 4 coinciden, 2 no; UMA-DE3-02: 6 coinciden (fan-out incluido), `VBEon` no; UMA-DE3-11: 4 coinciden, `P(vi)` no) |
| **parcial** | **0** (UMA-DE3-06 lo fue del 2026-12-08 al 2026-12-09) |
| **no soportado** | **0** |
| **excluido** | **1** (UMA-DE3-03: sin solución oficial en el examen y duplicado de UMA-03) |

Los problemas de teoría (tipos de diodos, corriente en semiconductores, inversor CMOS
explicado, memorias RAM/ROM, estructura del BJT/MOS, unión PN, movilidad, Schottky, PMOS...) no
son magnitudes calculables y no se cuentan como casos. Un conjunto que coincide valida solo
esos ejercicios, no el motor en general: aquí ni siquiera hay uno que coincida del todo.

**Revisión 2026-12-08:** con el MOS de vaciamiento admitido y los MOS de nivel 1 resueltos junto
a diodos y BJT a tramos (`tramos_bjt`), UMA-DE3-04 y 12 pasan a **coincide**, UMA-DE3-06 a
**parcial** (el rango de `Vi` del LED necesita la característica, que con MOS no se calcula) y
UMA-DE3-10 a **discrepa**: `IDD` y `P(MN)` del apartado (a) no casan con la cifra impresa (ver
el catálogo). Prueba en `tests/test_circuits_mos_tramos_oficial.py`. UMA-DE3-02 y 09 (familias
RTL con BJT a tramos) no se han vuelto a intentar con `tramos_bjt` en esta revisión.

**Revisión 2026-12-09:** el usuario aportó el PDF y se transcribieron las figuras de UMA-DE3-01, 02,
08, 09 y 11 (`redes/`). Con `inverso_tramos` (`despeja_fuentes` e `identifica_parametros`) y
`balance_potencias`:

- **coincide**: UMA-DE3-01, 08 y 09;
- **discrepa**: UMA-DE3-02 y 11, cada uno en una cifra impresa que no cuadra con la propia
  solución. En DE3-02, `VBEon = 0.662` frente a `VIL = 0.622`. En DE3-11, la solución resta
  0.041 − 0.029 mA y escribe 0.011 mA en vez de 0.012, así que da `P(vi)` = 9.9 µW en lugar de
  10.8 µW;
- **no soportado**: el fan-out de DE3-02 (resuelto más tarde el mismo día con `fan_out`: `n = 36`).

Después, también el 2026-12-09: UMA-DE3-05 pasa a **coincide** con `solve_piecewise_bjt` (corrientes de
rama y potencias), y el fan-out de DE3-02 coincide con `fan_out`. UMA-DE3-07 pasa a **coincide**:
`despeja` obtiene `Rx` sustituyendo la R por una fuente de corriente incógnita, y Thévenin/Norton
se calculan sobre esa `Rx`.

Por último, UMA-DE3-06 pasa a **coincide**: `caracteristica_bjt` aparta los MOS cuando no pueden
cambiar el resto del circuito (puerta sin corriente; D/S/B en nodos propios o fijados por una
fuente a masa) y da el intervalo exacto con el LED en ON, `Vi ∈ [0, 0.8]`. Cada tramo se
contrasta además con el circuito completo; uno queda sin contrastar porque el OP no lineal no lo
resuelve, y así se declara.

Con el PDF también se revisó la discrepancia de DE3-10: la solución imprime
`0.88 V × 0.491 mA = 3.44 mW`, y ese producto da 0.432 mW. Prueba en
`tests/test_circuits_inverso_oficial.py`.

## Lo que el motor resolvió

- **UMA-DE3-07** (Examen 14, P2b): red lineal con puerto `A(+)=0`, `B(-)`.
  `resolver_dc(c, "THEVENIN", ("0","B"))` da `Vth = 4.5 V` y `Rth = 15/14 kΩ`;
  `resolver_dc(c, "NORTON", ("0","B"))` da `In = 4.2 mA` y `Rn = 15/14 kΩ`. Los tres
  valores coinciden con la solución oficial. Es **parcial** porque el apartado (a)
  (`Rx = 1 kΩ` para `I = 1 mA`) es un diseño inverso que el motor no resuelve y `Rx` se
  toma de la respuesta oficial para montar la red de (b).

Y parcialmente:

- **UMA-DE3-05** (Examen 13, P6): la calculadora `CI-CALC-bjt-q` (`calc_bjt_q`), con los
  datos del enunciado y `VBE = 0.63 V`, da `VE = 0.57 V`, `IE = 0.57 mA`, `IC = 0.47 mA`,
  `VCE = 0.2 V` y región **saturación**: coincide con `VO = 0.57 V`, `IE`, `IC` y la prueba
  de saturación. No da `IB`, `IB1`, `IB2`, `ICC`, `P(VCC)` ni `P(RE)`.

## Carencias del motor encontradas (se anotan, no se implementan aquí)

1. **Resolución inversa**: determinar el valor de una fuente (o de `vi`) a partir de
   tensiones/corrientes medidas no tiene entrada en el motor
   (UMA-DE3-01, UMA-DE3-08, UMA-DE3-11; es la carencia 6 del informe UMA_DE).
2. **Familias lógicas RTL**: no hay calculadora de niveles lógicos, márgenes de ruido,
   fan-out ni extracción de `VBEon`/`VCEsat`/`β` desde la curva de transferencia
   (UMA-DE3-02, UMA-DE3-09).
3. **MOS de vaciamiento** (`Vto < 0`): el modelo nivel 1 del motor exige `Vto > 0`
   (UMA-DE3-04).
4. **BJT a tramos** (`VBEon`, `β`, `VCEsat`) en circuito: el solver no lineal exige
   Ebers-Moll con `Is`, `Bf`, ... y el enunciado no los da
   (UMA-DE3-05, UMA-DE3-06, UMA-DE3-11).
5. **Modelos mixtos**: no se pueden combinar MOS y diodos de tensión umbral en el mismo
   análisis (UMA-DE3-04, UMA-DE3-10, UMA-DE3-12).
6. **LED con modelo tensión umbral**: el diodo del motor exige Shockley (`Is`, `n`, `Vt`);
   el enunciado solo da `Vγ` y no se inventan parámetros (UMA-DE3-10, UMA-DE3-12).

## Qué no está probado

- (Desfasado el 2026-12-09: ya coinciden 8 casos, ver el recuento.) Cada caso que coincide
  valida solo ese circuito con esos valores, no el motor en general.
- Las redes de los casos no soportados se transcribieron de la Figura y de las ecuaciones de
  nudos/mallas de la solución oficial (la figura del PDF es dibujo vectorial); no se ha
  comprobado visualmente el dibujo, así que la transcripción es la mejor lectura de los
  datos y ecuaciones, no una prueba de que la topología sea exacta en todos sus detalles.
- En UMA-DE3-02 la solución oficial imprime `VBEon = 0.662 V`, incoherente con la tabla
  (`VIL = 0.622 V`), que es el valor con el que salen `n = 36` y `β = 50`. Se transcribe
  la errata, no se corrige.
- No se ha ejecutado la suite completa de tests ni CI: solo comandos dirigidos sobre los
  casos de esta carpeta.

## Pendiente

Lo pendiente es del motor, no de esta carpeta: la resolución inversa de fuentes, la
calculadora de familias lógicas (RTL), el MOS de vaciamiento, el BJT a tramos y la
combinación MOS + diodo de tensión umbral. Con ellas se podrían reabrir UMA-DE3-01,
02, 04, 05, 06, 08, 09, 10, 11 y 12.
