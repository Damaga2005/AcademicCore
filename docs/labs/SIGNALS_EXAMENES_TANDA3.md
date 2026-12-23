# SIGNALS_LAB — Validación oficial regla 11: tercera tanda de controles/parciales (SS-17)

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Registro histórico de la tanda. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Fecha de proceso: 2026-12-14. Fuente: 10 PDF de controles/parciales aportados por el usuario
(2014–2025) = **8 exámenes únicos** (el parcial 30-10-2024 viene partido en tres PDF).
Tests nuevos: `tests/test_signals_exam_tanda3.py` (casos **ES-87..ES-109**, 23 tests).
No se renumera ES-01..ES-86. Los PDF no se commitean; el repo guarda transcripciones y tests.

| PDF (según contenido) | Examen | Tipo | Tests nuevos |
|---|---|---|---|
| 2022 10 SSIS Parcial 1 SOLUCION EJE1 | 1er parcial 28-10-2022, **solo Ejercicio 1** | E+S (Ej1) | ES-87 (Ej1e/f) |
| 2022_23 Q2 P23_Primer parcial | 1er control 24-03-2023 | E+S | ES-88 (Ej1), ES-89/ES-90 (Ej2), ES-91 (Ej3) |
| 230088 C1 G10 sol | 1er control G10 28-10-2021 | E+S | ES-92 (Ej1.1/2/4), ES-93 (Ej1.3), ES-94 (Ej1.6/7), ES-95 (Ej2) |
| 230088 C1 G20 sol | 1er control G20 2-11-2021 | E+S | ES-96 (Ej1.1/2/4), ES-97 (Ej1.3), ES-98 (Ej1.6/7), ES-99 (Ej2) |
| control 1 22-23 Q1 G10 v2 | 1er control G10 26-10-2022 (230913) | **Solo E** (sin solución) | ES-100 (Ej1), ES-101 (Ej2) — derivados, no oficiales |
| Control 1 24-25 Q1 EE | Parcial 30-10-2024 (230913) | Solo E | (Ej1/Ej2/Ej3 vía las dos soluciones siguientes) |
| Solucions P3 SST | Parcial 30-10-2024, Problema 3 (DTMF) | S | ES-104 (Ej3.1/3.2a-b), ES-105 (Ej3.2c) |
| SST_2024_10_30 solució 1_2_1 | Parcial 30-10-2024, Ej1 y Ej2 | S | ES-102 (Ej1), ES-103 (Ej2) |
| control_1_14-15 Q1 G30 sol | 1er control G30 22-10-2014 | E+S | ES-106 (Ej3/4), ES-107 (Ej6/8/9) |
| Parcial 1 QT_25 | Examen Parcial QT 3-11-2025 | E+S | ES-108 (Ej1), ES-109 (Ej2) |

## Discrepancias, erratas y notas por examen

- **2022-10-28 (solo Ej1 en el PDF)**: ES-87 usa α=0.5 como instancia del α simbólico
  oficial. Apartados a–d (causalidad/estabilidad cualitativas) registrados; el onset
  2n₀+5 y la estabilidad por suma de módulos quedan contrastados numéricamente.
- **2023-03-24**: Ej2.5 (p.7 de la solución) escribe la recurrencia sin modulador como
  `y[n]=x[n]+b·x[n−1]`; con la h₁[n]=Σ(1/2)ᵏδ[n−k] de la propia solución la forma
  correcta es `y[n]=x[n]+b·y[n−1]` — **errata oficial**, se aserta la correcta (ES-90).
  Ej1.5 muestreado con dt=10⁻⁴ (error ≤0,01, tolerancia 0,02 asertada).
- **G10 2021-10-28**: **errata oficial en f3dB**: imprime 0,796 Hz; su fórmula 1/(4π)
  da 0,0796 Hz y el motor confirma |H(1/(4π))|²=2 (mitad del máximo 4). Se aserta el
  correcto (ES-92). Ej1.6/7: la solución aproxima y(t)=6 despreciando tonos <1/1000;
  ES-94 aserta los |H| oficiales exactos y el término dominante.
- **G20 2021-11-02**: misma estructura con parámetros distintos (sin erratas
  aritméticas detectadas). ES-98 aserta los tres |H| oficiales (32k/34k/66k Hz).
  G10 y G20 difieren en el signo del ecualizador de dos bandas (ES-95 vs ES-99).
- **G10 2022-10-26 (solo enunciado)**: ES-100/ES-101 **no son validación contra
  respuesta oficial** (el PDF no trae solución): son valores derivados de la
  definición por oráculo cerrado independiente y se contabilizan aparte.
  Lectura derivada de Ej2: inversión f→B−f con B=8 kHz se implementa modulando a
  f_M=B=8 kHz y paso-bajos con 6<B_h<10 kHz (natural B_h=B); la parte digital con
  fs=2B funciona por plegado de aliasing controlado, como aserta ES-101.
  El signo global depende del convenio de índice (MATLAB 1-based vs n∈ℤ); el
  enunciado sugiere (−1)ⁿ, que es el asertado.
- **Parcial 2024-10-30**: Ej1, **errata oficial**: el régimen permanente se imprime
  como 2,47·10³·(0,5)ⁿ; el valor correcto es 2047·(0,5)ⁿ (ES-102 aserta el correcto).
  Ej2.6 tiene ambigüedad en la propia solución (muestra dos variantes): con la
  cadena completa del enunciado (la entrada es la x del apartado 2 y el bloque
  intermedio es z=sign(x)) sale y=(4/π)·10⁻³cos(2π2000t); con entrada directa x al
  filtro, y=10⁻²cos(2π2000t). ES-103 aserta **ambas** y documenta la ambigüedad.
  Ej3 (DTMF): la parte analógica da yi=1/2 (Pyi=1/4), pero la definición digital
  del enunciado toma yi[n]=p_Ly[n] de altura 1 (sin el factor 1/2): ES-104 sigue
  la definición digital oficial y lo registra. Bh<707 Hz y las TF en deltas de
  Ej3.1a/c quedan registradas (sin asertar gráficamente).
- **G30 2014**: Ej10 pide código MATLAB (propio del enunciado, fuera del alcance
  regla 11): el motor equivalente queda cubierto por ES-107. Px=Py=0 es la
  definición de potencia de soporte finito (los tests asertan las energías).
- **QT 2025**: Ej1 es el mismo eco de 2014 con pulso rectangular y H(f) pedida;
  ES-108 usa el escalado F=f·To sobre EchoFIR (equivalencia por muestreo declarada).
  Ej2: el intervalo 50<B_h<150 Hz (Ej2.7) y la h(t)=2B_h·sinc(2B_h t) (Ej2.8) se
  registran; ES-109 aserta la tabla DSF, Px=4 y Py=2|C1|²=3,2423.

## Conteo honesto de la tanda

- 10 PDF = 8 exámenes únicos; ~24 ejercicios inventariados (uno solo presente: Ej1 de 2022).
- Resuelto por el motor y coincidente con la solución: ES-87..ES-99 y ES-102..ES-109 (21 tests).
- Derivados sin solución oficial en el PDF (no cuentan como regla 11): ES-100, ES-101.
- Erratas oficiales asertadas como tales (valor correcto del motor): f3dB G10-2021
  (0,0796 Hz), recurrencia Ej2.5 2023, coeficiente 2047 del parcial 2024.
- Ambigüedades registradas sin forzar: Ej2.6 de 2024 (dos variantes en la solución).
- Parciales/no asertados: dibujos H(f)/formas de onda, TF en deltas de DTMF,
  intervalo B_h de QT-2025 Ej2.7, código MATLAB de 2014 Ej10, α simbólico de 2022.
- SS-17 seguía **en curso** en esa fecha (cerrado el 2026-12-14 por decisión del usuario; ver nota de cierre en `SIGNALS_EXAMENES_GLOBAL.md`): pendiente lo que aporten siguientes tandas y los
  parciales inventariados en los catálogos de las tres tandas.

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

- `test_signals_exam_tanda3.py` (23 pruebas): **cumple** 21 (ES-87, ES-88, ES-89, ES-90, ES-91, ES-92, ES-93, ES-94, ES-95, ES-96, ES-97, ES-98, ES-99, ES-102, ES-103, ES-104, ES-105, ES-106, ES-107, ES-108, ES-109); **excluido** 2 (ES-100, ES-101).
