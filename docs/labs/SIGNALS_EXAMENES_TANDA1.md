# SIGNALS_LAB — Validación oficial regla 11: primera tanda de exámenes (SS-17)

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Registro histórico de la tanda. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4294 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Fecha de proceso: 2026-12-14. Fuente: 12 PDF aportados por el usuario («primera tanda»).
`2024.pdf` y `2025.pdf` son el **mismo examen** (final 9-ene-2025), con y sin enunciado:
quedan **11 exámenes únicos**. Tests nuevos: `tests/test_signals_exam_tanda1.py`
(casos **ES-41..ES-62**, 22 tests). No se renumera ES-01..ES-40.

Regla aplicada (AGENTS.md §11): el test transcribe enunciado y respuesta oficial; resuelve
el motor por entradas públicas. Donde el motor y la solución oficial discrepan, el test
aserta el valor del motor y el catálogo registra la discrepancia (errata), no al revés.

Inventario por PDF (E = enunciado presente, S = solución oficial presente en el PDF):

| PDF | Examen | Tipo | Veredicto global |
|---|---|---|---|
| `2025.pdf` + `2024.pdf` (duplicado) | Final 9-ene-2025 | E+S (11 págs. solución + 3 enunciado) | ES-41, ES-42, ES-43 nuevos; Ej1.1-6/8-10 y Ej2.1/4-9 ya cubiertos en esencia por ES-07/ES-12 previos |
| `2023 Q2.pdf` | Final 31-05-2023 | E+S interleaved | ES-44, ES-45, ES-46 nuevos |
| `2024 Q1.pdf` | Final 16-01-2024 (cabecera interna: Dept. TSC 16/01/2023, notas 23/01/2024) | E+S (Ej1: solo 1 pág. manuscrita al final) | ES-47, ES-48, ES-49 nuevos; Ej1 parcial (figura no legible en texto) |
| `2022.pdf` | Final 7-ene-2022 | E+S (16 págs.) | ES-53, ES-54 nuevos; Ej1.1b/2b ya en ES-13 previo (aceptación) / calculadora; Ej2 cubierto por ES-15 previo; Ej1.5 parcial |
| `2021 otro.pdf` | Final 16-06-2021 | E+S interleaved | ES-50, ES-51, ES-52 nuevos |
| `2020-2.pdf` | Final 10-01-2020 | S con enunciado embebido | ES-55, ES-56 nuevos; Ej2.2 continuo parcial (errata ES-35) |
| `2020.pdf` | Final 13-01-2020 | S (10 págs., sin hojas de enunciado) | ES-57 nuevo; Ej1/Ej2a-b/Ej3 simbólicos: parcial |
| `2021.pdf` | Solución examen 12-01-2021 | S fragmento (solo Ej1 banco de filtros) | Sin test: no hay entrada de motor para ese banco; valores catalogados |
| `2021-2.pdf` | Fragmento Ej2 (sistemas 1-5) | E+S fragmento | ES-61 nuevo (apartado a); resto parcial |
| `2021-3.pdf` | Fragmento Problema 3 (música) | S fragmento (1 pág.) | ES-60 nuevo (apartado g); a-f parciales (falta el enunciado original) |
| `2023 Q1.pdf` | Final 19-01-2023 T22 | E + S de Ej2 tecleada; S de Ej1/Ej3 manuscrita (ilegible en capa de texto) | ES-58, ES-59, ES-62 nuevos; Ej1c/Ej3e-g parciales |

## Detalle por ejercicio (respuestas oficiales clave y estado)

### Final 9-ene-2025 (`2025.pdf`/`2024.pdf`)
- Ej1 reverberador `y=x+0.8y[n-50]`: H(z), 50 polos |p|=0.9955, h[n]=Σ0.8^kδ[n-50k],
  Σ|h|=5, cancelador B=-0.8/n0=50 → ya en `test_es07` previo. **ES-41** (Ej1.7):
  oficial `15+1.667cos(2πn/4)`; correcto `15+(2/1.8)cos` → **errata oficial** (usa 3/1.8).
- Ej2 rectificador (x=8cos(2π·5kHz·t)): Px=32, Py=16, Ty=200µs, puerta a0=1/2,
  ak≠0 solo impar → potencia previa en `test_es12` previo (con f0=50 Hz escalada);
  **ES-42** lo ata al enunciado real (5 kHz) y aserta los coeficientes de la puerta.
- Ej3 FDM (Bxi=20kHz, f1≥B, f2≥3B): Ej3.4 oficial fm≥120 kHz por condición de
  portadora 3B/fm≤1/2. **Corregido el 2026-12-23**: el motor coincide, porque f2 cae en fm/2 y
  sus dos copias son la misma. **ES-43** daba 120 kHz por no válido y apuntaba el criterio
  oficial como incompleto: el error era nuestro. Ej3.9: L=55 oficial; motor: intervalo [55,57] ∋ 55.
  Ej3.8 (F1=1/6) y Ej3.10 (A1≈4, A2≈2 desde el pico 54 de la figura 3.3):
  **parcial** — el motor lee tonos en 0.104/0.230/0.771/0.896; F1 exige el offset
  1/16 de la estructura de modulación (paso de solución, no se aserta).

### Final 31-05-2023 (`2023 Q2.pdf`)
- Ej1 h(t)=2Π((t−T/2)/T), T=25 ms: H(f)=2T·sinc(Tf)e^{−jπfT}, |H(0)|=0.05, ceros k·40 Hz;
  salida a 5+4cos(2π·80t) = 0.25. **ES-45** (DTFT muestreado + convolución exacta SS-10;
  Ey=1/24≈0.0417 asertado sobre rejilla fina).
- Ej2 eco a=1/2, L=10: **ES-44** completo (|H|², salida −3+3cos, compensador, cascada).
  Ceros: oficial 0.9339; exacto 0.93303 (redondeo oficial incorrecto, registrado).
- Ej3 tren Π((t−4kT)/6T): Tx=4T, Sxx con (9/4)sinc²(3k/2)δ(f−kfx). Ej3.3: fx=49.95 Hz
  **ES-46**; Lx=444 (de |X[0]|=666=1.5·444) y Tw: la oficial da 0.436 s pero
  444/1100=0.404 s → **discrepancia registrada**, Tw no asertado. Ej3.4 (y=(2/3π)cos150t)
  y Ej3.5: parciales (sin entrada de motor para ese filtrado/correlación continua).

### Final 16-01-2024 (`2024 Q1.pdf`)
- Ej1 inversor de banda: figura de X(f) no legible en la capa de texto y solución
  manuscrita de 1 página → **no soportado en esta tanda** (pendiente de lectura de imagen).
- Ej2 Parte I: **ES-47** (c0,c1,c2,d0,d1,d2). Parte II: **ES-48** (zb triangular, G[0]=5).
- Ej3 h[n]=0.1^n u[n]: **ES-49** completo; erratas de texto oficial («Fmin=0», «H(Fmin)=0»)
  registradas (sus valores 1/2 y 1/1.1 son los asertados).

### Final 7-ene-2022 (`2022.pdf`)
- Ej1 canal e^{−t/10}u(t) retardado: duración efectiva 46 s y ganancias ya cubiertas
  por tests previos (`test_es13` de aceptación + calculadora); **ES-54** añade
  H(0.2)=0.7933∠−1.4914 del PDF. Ej1.5 (pulso Π((t−25)/100), τ=200): salida por tramos
  oficial registrada (y=10(1−e^{−(t−175)/10}) en [175,275], etc.); verificación por
  convolución muestreada = **parcial** (sesgo de regla del rectángulo ~5% con dt=1 s).
  Ej1.6: y2=2+1.5865·cos(2π0.2t−1.4914) (τ=200 es múltiplo entero del periodo: fase 0).
  Ej1.7: τ=250 s, t3=400 s — lectura de figura, parcial.
- Ej2 D/A con Λ: T1≤0.03125 ms, paso ≤4 kHz, atenuada ≥6 kHz, compensación 1/sinc²:
  cubierto en esencia por el caso previo tipo ES-15 (2022 Ej2); sin test nuevo.
- Ej3 usuarios: **ES-53** (picos DFT 40/20 en k=10,20,60,70; umbrales oficiales 20 y 10).

### Final 16-06-2021 (`2021 otro.pdf`)
- Ej1 e^{−t/10ms}u(t): **ES-50** (−40 dB a 0 Hz; −60 dB a 15.9 kHz oficial redondeado,
  −59.99 dB exacto a 15900 Hz; α muestreado 0.9980 a fs=50 kHz).
- Ej2 tren alternado: **ES-51** (ak exactos; bk correctos = ½·sinc²(k/4): la lista
  impresa oficial vale la mitad → **errata por factor 2** registrada).
- Ej3 identificación: **ES-52** (A=3/f=1.5 kHz, B=5/f=2.5 kHz desde la figura DFT).

### Final 10-01-2020 (`2020-2.pdf`) y 13-01-2020 (`2020.pdf`)
- Trémolo (Ej1): **ES-55** (apartados 9-10). Resto de apartados: registrados
  (z(t)=0.0203cos(2π·10t), bandas 390/400/410 Hz, Ty=0.1 s, fx≤3990 Hz a fs=8 kHz).
- Pulsos p1/p2 (Ej2): **ES-56** discreto (A=0, B=16, H2[k]=2j·sin(πk/4)).
  Correlación continua Ej2.2: las tres opciones de la solución oficial no coinciden
  (errata ya catalogada como ES-35 en SIGNALS_LAB §4.5) → **parcial**, manda la
  correlación numérica del motor sobre los pulsos de la figura.
- 13-01-2020 Ej2c: **ES-57** (k1=7, k2=17 con L=66). Ej1 (escalado x(at), h=e^{−α|t|})
  y Ej2a/b (a±1,±3,±5=1/6, Tp=2To) y Ej3 (banda 4800-6400 Hz, B=1600 Hz): simbólicos o
  solo en la solución → parciales registrados, sin test (inventar valores numéricos
  violaría la regla 11).

### Fragmentos 2021
- `2021.pdf` (Ej1, banco H0/H1/H2): casos α: (1,2,3)→Pint=α²/8+β²/18, Ea=14f0/3;
  (1,1,1)→α²/2+β²/2. Sin entrada pública de motor para el banco completo → **no soportado**
  (no se aserta; el ES-20 previo de aceptación es otro Problema 3 DTMF, no este).
- `2021-2.pdf` (sistemas 1-5): **ES-61** (apartado a completo vía verify_system).
  Apartado c (Λ(t+1/2), z=2Λ·cos, f0=10 Hz) y d (y4[n]=p5[n+2] periodizada de periodo 8)
  y e (y5[n]=(1/2)^n u[n]+u[−n−1] con α=1/2): registrados como parciales — el motor
  puede expresarlos (parser SS-1, convolución continua), pero transcribirlos a test
  exigiría meter pasos de solución (sustituciones/cascadas) en el test.
- `2021-3.pdf` (música, fs=1000): **ES-60** (apartado g: pliegues 0.48/0.34/0.22,
  picos k=983/696/451). Apartados a-f (493.883<fc<500; F=0.26/0.33/0.39; N=2048 de
  k=675; L=256; D=384≈0.38 s) registrados: sin el enunciado original no se asertan.

### Final 19-01-2023 (`2023 Q1.pdf`)
- Ej1 (semáforo, matched filter): **ES-58** con la salvedad de fuente allí escrita.
  Ej1c (DSF de pv(·), Sp(f), Rp(τ)): parcial (solución manuscrita).
- Ej2 (multiplexación B=1 kHz): **ES-62** (Bz=5 kHz, Zm periodo 10 kHz). Recuperación
  (H=2Tm·Π(f/4B) para y(t); H=Tm·Π(f/2B) con fc=0 para x(t)): registrada, parcial.
- Ej3 (DFT de p5[n]+δ[n−2]): **ES-59** (a,…,e). Apartados e-g (desplazamientos DFT,
  N mínimo para lineal=circular): parciales (manuscrito ilegible).

## Conteo honesto de la tanda

- En este alcance: 11 exámenes únicos (12 PDF), ~30 ejercicios inventariados arriba.
- Resuelto por el motor y coincidente con la oficial: ES-41..ES-62 (22 tests), con
  3 discrepancias oficiales asertadas como errata/criterio incompleto
  (2025 Ej1.7, 2021-06 Ej2 lista bk, 2023-05-31 Ej3.3c Tw). Eran 4: la de 2025 Ej3.4 era
  un fallo del motor, corregido el 2026-12-23.
- Ya cubierto antes de la tanda: reverberador/cancelador 2025, potencia del
  rectificador 2025, duración efectiva/ganancias 2022 Ej1, D/A 2022 Ej2 (tipo ES-15).
- Parcial o no soportado (registrado, no contado como resuelto): Ej1 de 2024 (figura),
  Ej3.8/3.10 de 2025, Ej1.5/Ej1.7/Ej3.4-5 de 2022, correlación continua 2020-2 Ej2.2
  (errata ES-35), Ej1/Ej2a-b/Ej3 simbólicos de 2020-01-13, banco de filtros 2021,
  apartados c-e de 2021-2, apartados a-f de 2021-3, Ej1c/Ej2c-e/Ej3e-g de 2023 Q1.
- SS-17 **no se cierra** con esta tanda: quedan los exámenes de siguientes tandas y
  los parciales de arriba pendientes de lectura de figuras/manuscritos.
  *(Hoy: SS-17 se cerró el 2026-12-14; ver `SIGNALS_EXAMENES_GLOBAL.md`.)*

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

- `test_signals_exam_tanda1.py` (22 pruebas): **cumple** 21 (ES-41, ES-42, ES-43, ES-44, ES-45, ES-46, ES-47, ES-48, ES-49, ES-50, ES-51, ES-52, ES-53, ES-54, ES-55, ES-56, ES-57, ES-59, ES-60, ES-61, ES-62); **excluido** 1 (ES-58).
