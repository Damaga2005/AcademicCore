# SIGNALS_LAB — Validación oficial regla 11: segunda tanda de exámenes/controles (SS-17)

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Registro histórico de la tanda. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Fecha de proceso: 2026-12-14. Fuente: 11 PDF de controles/parciales aportados por el usuario
(2018–2025). Tests nuevos: `tests/test_signals_exam_tanda2.py` (casos **ES-63..ES-86**,
24 tests). No se renumera ES-01..ES-62.

| PDF (según contenido) | Examen | Tipo | Tests nuevos |
|---|---|---|---|
| 2on control 23-05-2018 | Parcial 2018 | E+S | ES-63 (Ej1e), ES-64 (Ej2c/d), ES-86 (Ej1c/f) |
| 2on control 29-05-2019 | Parcial 2019 | Solo S (Ej1 sin enunciado; Ej2 E+S) | ES-65 (Ej1d-f), ES-66 (Ej2b/c/e) |
| Control 2 22-12-2020 | Parcial 2020 (parametrizado por Eid) | E+S | ES-67 (Q1-Q5, instancia), ES-68 (Q6-Q10) |
| 2on control grup 40 25-05-2021 | Parcial 2021 | E+S | ES-69 (Ej2); Ej1 = gemelo con fm=500 Hz de ES-68 |
| Segon control 21-12-2021 | Parcial 2021 | E+S | ES-70 (Ej1), ES-73 (Ej2) |
| Examen Parcial 20-12-2021 | Parcial 2021 | E+S | ES-71 (Ej1), ES-72 (Ej2) |
| 2on control G10 23-05-2023 | Parcial 2023 | E+S | ES-74 (Ej1 continuo), ES-75 (Ej2) |
| Examen Parcial 20-12-2022 | Parcial 2022 | E+S | ES-76 (Ej1), ES-77 (Ej2) |
| Examen Parcial 20-12-2023 | Parcial 2023 | E + S Ej1/Ej3; S manuscrita Ej2 | ES-78 (Ej1), ES-79 (Ej3), ES-80 (Ej2) |
| Segon Parcial 18-12-2024 | Parcial 2024 | E+S | ES-81 (Ej3), ES-82 (Ej1), ES-83 (Ej2) |
| Segon Parcial 23-12-2025 | Parcial 2025 | E+S | ES-84 (Ej3), ES-85 (Ej1/Ej2) |

## Discrepancias y notas por examen

- **2018-05-23**: Ej1a-d (P(f)=D·sinc(Df), Tm≤1/(2B), D≤1/(2BN)) y apartado f
  (fm=N/Tm) registrados; ES-86 aserta las condiciones de Nyquist del motor en el
  límite. Ej2a/b (relaciones X(F)↔Xa(f)) sin test (transformadas en deltas).
- **2019-05-29**: Ej1a-c (p(t)/q(t), T≤1/(4Bx)) **sin enunciado en el PDF** (empieza
  en la solución) → parcial registrado. Ej2a/d (método DFT de correlación) cualitativo,
  registrado. La estimación de retardo en sí ya estaba en `test_es02` previo.
- **2020-12-22**: examen parametrizado por la energía del DNI (Eid). ES-67 usa una
  instancia (Lx=7) del enunciado paramétrico; las fórmulas oficiales (Lx=4Eid,
  b=1/3, t0=Lx/1000) se cumplen para toda instancia. Q7-Q10: Fp=1/10, fp=10·Eid,
  Tp=1/(10·Eid), L=99, a2=5, a3=3, Px=17 (con fm=100·Eid). ES-68 (gemelo 2021 con
  fm=500 Hz) aserta las frecuencias; **las amplitudes oficiales (5, 3) y L=99 no las
  reproduce la lectura inversa del motor con ventana triangular (devuelve 10, 6 y
  L=51)**: discrepancia del motor registrada, no de la oficial.
  *(Hoy, 2026-12-23: no era el motor. k=680 es el 2.º cero, como en ES-03; con esa
  transcripción el motor da 5, 3, L=99 y Px=17, y ES-68 lo comprueba.)*
- **2021-05-25**: Ej1.6 oficial escribe `5cos(2π200t)` tachado a mano y corregido a
  150t, y «Ao=0» por a1=0 (fundamental nulo): erratas de la propia solución registradas.
  Ej2.5-6 (cancelador) cubierto por ES-69 vía ReverberatorIIR(−1/2, 20).
- **2021-12-21**: Ej1.2 (T≥19 µs) y Ej1.3 (X(f) analógica del 5-2: máx 3·10⁻⁴ en
  ±500 kHz) registrados; sin asertar en test (transformada en deltas). Ej1.6:
  amplitud oficial Ac=20 con el convenio de Nyquist |X|=A·L (doble banda lateral
  solapada); el motor devuelve 40 (A=2|X|/L) → **discrepancia del motor** registrada;
  ES-70 solo aserta la frecuencia 500 kHz.
  *(Hoy, 2026-12-23: defecto corregido en el motor; da 20 y ES-70 lo comprueba.)*
- **2021-12-20**: Ej2.4-6 (Xm(f), T≤12,5 µs, filtro ideal Π(f/(2Bx))) registrados;
  ES-72 aserta DSF, Pp y la condición de no solape en el límite.
- **2023-05-23 (G10)**: Ej1 es el mismo ejercicio de pulsos que 2020-01-10 Ej2 de la
  primera tanda, ahora **con las figuras de p1/p2 legibles**: ES-74 cierra la correlación
  continua (la opción 1 de enero era la correcta: −Λ(τ−2)+Λ(τ+2)). Ej2.4-5:
  y(t)=2a2·cos(2π·2fx·t) con a2=0,0570 y r_yx=|a2|²cos(2π·2fx·t) registrados a partir
  de los coeficientes asertados en ES-75. Ej2.6b: Lx=201 desde |X[0]|=268,65 y a0=4/3;
  Tw=166,7 ms y T=5,5 ms son conversiones de definición (sin test propio).
- **2022-12-20**: Ej1.5: el motor **rechaza** DFT con N<L sin truncar en silencio
  (por diseño); ES-76 pasa la secuencia DFT₁₀ (primeras 10 muestras, definición)
  y aserta picos 20 en k=2,8 frente a 40 de X(k/100): la conclusión oficial
  (X₁₀[k]≠X(k/10)) queda contrastada numéricamente. Ej2.3-6 (filtro adaptado con
  α, td simbólicos): parcial registrado.
- **2023-12-20**: Ej2b (X(f) en deltas) y Ej3e (Y(f)=Sx1x2(f)=−jAB(T²/2)sinc²(fT/2)·sin(πfT))
  registrados; ES-79 aserta rp, rx1x2 y la ortogonalidad. Ej2: fuente manuscrita; ES-80
  aserta con la colocación del pulso base de la figura (C1=2/π real, d1=0,9003j).
- **2024-12-18**: Ej1.2 fm≥120 kHz (condiciones 4(Bx1+Bx2)≤fm y 2(Bx2+Bx3)≤fm) y Ej1.7
  (recuperación de x2: demodulación F2=1/4, Fp=0,1, Fa=0,15, factor 2/B=1/2) registrados.
  ES-82: el motor lee A=6 correctamente pero B=2 (oficial B=4 vía factor 1/4 de la
  modulación cos): parcial por estructura de modulación no conocida por el lector.
  Ej1.5 L=100 se aserta por el mismo método de nulos en ES-85 (2025: L=250 por figura).
- **2025-12-23**: Ej1.3 fm≥80 kHz registrada. ES-85: el tercer pico (k=1120) el motor
  lo pliega a 22 kHz (imagen de 28 kHz=F2·fm+3 kHz sobre Nyquist); la lectura oficial
  (F1=0,25, A=2, B=4, C=3) queda registrada con esa salvedad.
  *(Hoy: ES-85 consta como parcial: L=250 entra como dato y A, B y C no se comprueban.)*
  *(También parciales: ES-70, ES-71 y ES-77; ver el catálogo.)* Ej2.4-5 (Sp, rx) registrados
  desde los coeficientes asertados.

## Conteo honesto de la tanda

- 11 controles/parciales, ~24 ejercicios inventariados.
- Resuelto por el motor y coincidente: ES-63..ES-86 (24 tests).
- Ya cubierto antes: estimación de retardo 2019 (test_es02 previo); DFT seno
  enventanada como familia (ES-64/ES-76 son instancias nuevas con los datos de
  estos controles, no duplican ES-06/ES-09 previos).
- *(Hoy: la de la ventana triangular era de transcripción y la del bin de Nyquist está corregida.)*
- Discrepancias registradas (motor vs oficial): ventana triangular (2021 Ej1),
  bin de Nyquist (2021-12-21 Ej1.6), factor de modulación B (2024/2025 Ej1),
  plegado imagen >Nyquist (2025 Ej1). Erratas oficiales: tachadura 200→150 Hz y
  «Ao=0» (2021-05-25 Ej1).
- Parciales/no soportados: Ej1a-c de 2019 (sin enunciado), X(f) en deltas de
  2018 Ej2a/b y 2021-12-21 Ej1.3, recuperaciones FDM cualitativas (2024 Ej1.7,
  2025 Ej1.7 en parte), símbolos α/td (2022 Ej2.3-6), Sp(f)/rx(f) dibujados.
- SS-17 seguía **en curso** en esa fecha (cerrado el 2026-12-14 por decisión del usuario; ver nota de cierre en `SIGNALS_EXAMENES_GLOBAL.md`): pendiente lo que aporten siguientes tandas y los
  parciales anteriores de la primera tanda.

## Auditoría estricta de la regla 11 (2026-12-19)

Revisión a mano, prueba a prueba, de si el motor resuelve el ejercicio y la prueba solo
transcribe enunciado y respuesta oficial (detalle y criterios en
[`SIGNALS_REGLA11_AUDITORIA.md`](SIGNALS_REGLA11_AUDITORIA.md), generado por
`python tools/signals_regla11_audit.py --write`). **Esta auditoría corrige a la baja los
recuentos de «resuelto por el motor» de las secciones anteriores**: solo «cumple» cuenta
como resuelto por el motor; «parcial» (la prueba hace parte de la solución: entradas
deducidas, cuentas sobre la salida, barridos de un parámetro, fórmulas del valor pedido),
«derivado» (la entrada es la respuesta oficial o una instancia elegida por la prueba),
«sin motor» y «discrepancia» (la prueba aserta el valor del motor y no el oficial) no cuentan. Todas las pruebas de examen tienen veredicto a mano.

- `test_signals_exam_tanda2.py` (24 pruebas): **cumple** 23 (ES-63, ES-64, ES-65, ES-66, ES-67, ES-68, ES-69, ES-70, ES-71, ES-72, ES-73, ES-74, ES-75, ES-76, ES-77, ES-78, ES-79, ES-81, ES-82, ES-83, ES-84, ES-85, ES-86); **excluido** 1 (ES-80).
