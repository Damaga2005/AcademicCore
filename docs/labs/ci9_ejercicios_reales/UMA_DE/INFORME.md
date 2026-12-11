# CI-9 · UMA DE · Informe de la pasada

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)** (UMA, R. Navas-González),
`31_DE_uma_examenes.pdf`, 128 páginas, 16 exámenes completos con solución.
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`. Catálogo detallado: `CATALOGO.md`.
Fecha: 2026-12-07.

## Recuento

| Concepto | Nº |
|---|---|
| Casos intentados en esta pasada (máx. 15) | **10** |
| En alcance (con enunciado, datos y respuesta oficial transcritos) | 10 |
| **coincide** | **10** (UMA-06, UMA-07, UMA-10; UMA-01, UMA-04, UMA-02 y UMA-08 desde el 2026-12-08; UMA-09, UMA-03 y UMA-05 desde el 2026-12-09) |
| **discrepa** | **0** |
| **parcial** | **0** (UMA-03 y UMA-05 lo fueron hasta el 2026-12-09) |
| **no soportado** | **0** |
| **excluido** | 0 |

Los problemas de teoría (bandas de energía, unión PN cualitativa, familias lógicas, memorias RAM,
estructura MOS, etc.) no son magnitudes calculables y no se cuentan como casos: se citan en el
índice. Un conjunto que coincide valida solo esos ejercicios, con los modelos transcritos: no
prueba la corrección general del motor.

**Revisión 2026-12-08:** UMA-01 y UMA-04 pasan de «no soportado» a **coincide** con el nuevo
`tramos_bjt` (BJT a tramos con `VBEon`, `β`, `VCEsat`, junto con diodos `Vγ`); prueba en
`tests/test_circuits_tramos_bjt_oficial.py`. UMA-02 y UMA-08 (carga NMOS de vaciamiento) pasan a
**coincide** el mismo día al admitir el nivel 1 `Vto ≤ 0`; prueba en
`tests/test_circuits_mos_tramos_oficial.py`. La revisión de UMA-05 a «coincide» está en
`../UMA_DE_2/CATALOGO.md` (UMA-21) y no se reflejaba en esta tabla.

**Revisión 2026-12-09 (UMA-03 y UMA-05):** ninguno de los dos tenía prueba de regla 11; sus
estados se apoyaban en ejecuciones anotadas. Ahora están en `tests/test_circuits_mos_tramos_oficial.py`:

- UMA-05 coincide en los dos puntos del enunciado (`solve_piecewise_bjt`).
- UMA-03 (a), el intervalo `2.5 V ≤ Vi ≤ 4 V`, lo da `tramos_bjt.intervalos_regiones`: muestreo
  y bisección de cada frontera, no exacto. La frontera superior se afina a 1e-9. La inferior es
  el punto de pendiente infinita del CMOS simétrico con λ = 0: justo por debajo el OP no
  converge, y su corchete se queda en ~5e-8, declarado, con 2.5 dentro.
- UMA-03 (b) se resuelve en los puntos interiores que da el propio motor, no en las cifras
  oficiales de (a).

Los dos pasan a **coincide**.

## Lo que el motor resolvió

- **UMA-06** (Examen 4, P1a): diodo a tramos `Vγ = 0.7 V, RD = 50 Ω`, solución exacta:
  D en corte, `Vo = 8 V`, `Io = 0`.
- **UMA-07** (Examen 4, P1b): dos diodos a tramos: DB conduce, DA en corte,
  `Vo = 1.165 V`, `IDB = 9.3 mA`, `Io = -9.3 mA`.
- **UMA-10** (Examen 10, P1): red lineal con ICC: `vo = 1 V`, `P(ICC) = -20 µW`.

Y parcialmente (estado de la pasada del 2026-12-07; ver la revisión del 2026-12-09, en la que
los dos pasan a coincidir):

- **UMA-03** (Examen 2, P5b): `Vi = 2.5 V → vo = 1.5 V, P = 140.625 µW`;
  `Vi = 4 V → vo = 0 V, P = 0`. El intervalo del apartado (a) no lo producía el motor.
- **UMA-05** (Examen 3, P2): `VI = 5 V → vo = 0.5 V, P = 600 µW` coincide;
  `VI = 0 V` (esperado 5 V, 0 W) no se sellaba por un defecto del balance de potencias,
  corregido el mismo 2026-12-07 (UMA-21).
- **UMA-09** (Examen 8, P2): `vo = 3 V` y estados de los diodos coinciden; la potencia
  (7.5 mW) no la devuelve la API de tramos y el test la compone de V e I.

## Carencias del motor encontradas (se anotan, no se implementan aquí)

1. **BJT a tramos en circuito** (`VBEon`, `VCEsat`, `β`): `tramos.solve_piecewise` solo admite
   diodos y el solver no lineal exige Ebers-Moll con `Is` (UMA-01, UMA-04).
2. **MOS de vaciamiento** (`Vto < 0`): el modelo nivel 1 exige `Vto > 0` (UMA-02, UMA-08;
   afecta también a los exámenes con carga de empobrecimiento).
3. **Modelos mixtos a tramos**: no se pueden combinar diodos `Vγ` con MOS o BJT en el mismo
   solver (muchos ejercicios de puertas NMOS/CMOS con LED).
4. **`tramos` no devuelve potencias** (UMA-09).
5. **Familias lógicas**: no hay calculadora de niveles lógicos, márgenes de ruido, fan-out ni
   consumo estático de DTL/RTL/NMOS/CMOS como las que piden los exámenes.
6. **Resolución inversa**: los problemas de laboratorio que dan medidas de nudos y piden las
   fuentes (Exámenes 12 y 15) no tienen entrada en el motor.
7. **Defecto de sellado**: el OP de corriente nula (UMA-05, `VI = 0 V`) aborta con
   `InvarianteRota` porque el balance relativo `abs(bal) > 1e-9 * bruto` falla con `bruto = 0`
   aunque `bal = 5.3e-67 W`.

## Índice de lo pendiente

Numeración de exámenes según el índice del PDF (pág. 9). Las páginas son del PDF.

| Examen | Curso/convocatoria | Págs. | Hecho | Pendiente |
|---|---|---|---|---|
| 1 | ITIG 02/03 ordinario (13-6-2003) | 11-18 | P1, P2 | P3-P5 (teoría) |
| 2 | ITIG 02/03 extraordinario (3-9-2003) | 19-26 | P5 | P4 (BJT+diodo+I1,I2), P6 (puertas DTL/RTL) |
| 3 | II 03/04 ordinario (25-6-2004) | 27-36 | P1, P2 | P3-P5 (teoría) |
| 4 | II 03/04 extraordinario (25-9-2004) | 37-44 | P1a, P1b | P2a, P2b (puertas RTL y NMOS) |
| 5 | ITIG 03/04 ordinario (25-6-2004) | 45-52 | duplicado del 3 | mismos problemas que el examen 3 |
| 6 | ITIG 03/04 extraordinario (25-9-2004) | 53-60 | duplicado del 4 | mismos problemas que el examen 4 |
| 7 | ITIG 04/05 ordinario (17-6-2005) | 61-70 | P2 | P1 (NOR con diodos+BJT), P3 (puertas NMOS/CMOS), P4-P5 (mixtos) |
| 8 | ITIG 04/05 extraordinario (21-9-2005) | 71-78 | P2 | P1 (RTL con RL), P3 (puertas); P4-P5 teoría |
| 9 | ITIG 05/06 ordinario (23-6-2006) | 79-86 | — | P1 (RTL con RL), P2 (NMOS+diode); P3-P5 teoría |
| 10 | ITIG 05/06 extraordinario (6-9-2006) | 87-92 | P1 | P2 (RTL con RL, repite 8-P1), P3 (NMOS+PMOS+diodos) |
| 11 | ITIS 06/07 junio (13-6-2007) | 93-98 | — | P5 (inversor MOS+LED), P6 (BJT+Ds); P1-P4 teoría |
| 12 | ITIS 06/07 septiembre (5-9-2007) | 99-104 | — | P1 (red con medidas), P2 (RTL+LED), P3 (CMOS, repite 2-P5) |
| 13 | ITIS 07/08 junio (11-6-2008) | 105-110 | — | P5 (NMOS+2 LED), P6 (BJT en saturación, medido) |
| 14 | ITIS 07/08 septiembre (3-9-2008) | 111-116 | — | P1 (BJT+MOS+LED), P2 (red con Rx) |
| 15 | ITIS 08/09 junio (10-6-2009) | 117-122 | — | P1 (red con medidas), P2 (RTL+LED), P3 (NMOS+LED) |
| 16 | ITIS 08/09 septiembre (2-9-2009) | 123-128 | — | P1 (BJT+diodo), P2 (CMOS+LED) |

## Qué no está probado

- Los 3 casos que coinciden solo validan esos ejercicios con las redes y modelos transcritos.
- En UMA-09 la potencia no la calcula el motor (la compone el test): no cuenta como resuelta.
- En UMA-03 el intervalo del apartado (a) es de la solución oficial, no del motor.
- Las redes de los casos a tramos se transcribieron de la Figura y de las ecuaciones de nudos y
  mallas de la solución (la figura del PDF es dibujo vectorial): la coincidencia numérica con la
  respuesta oficial respalda la transcripción, pero no es una prueba de que el dibujo se haya
  interpretado bien en todos sus detalles.
- No se ha ejecutado la suite completa de tests ni CI: solo comandos dirigidos.
