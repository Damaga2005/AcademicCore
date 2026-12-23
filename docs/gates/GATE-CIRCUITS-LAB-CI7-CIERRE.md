# Gate: CI-7 — CIERRE (gráficas e instrumentos)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (gráficas), §17.7
(accesibilidad), §8 (los análisis que se ven) · Código: `src/academic_core/ui/`
(`plot.py`, `scope.py`, `bode.py`, `sweep.py`, `iv.py`, `smith.py`, `nyquist.py`,
`meter.py`, `generador.py`, `spectrum.py`, `eye.py`, `mason.py`),
`src/academic_core/domain/circuits/circuits/` (`asintotas.py`, `smith.py`,
`nyquist.py`, `simulacion.py`) · Pruebas: 13 ficheros nuevos de CI-7.

CI-7 («Gráficas e instrumentos») estaba **pendiente** y es la fase que más
engañaba: el panel parecía completo y **no había ni una gráfica del
laboratorio**. Esta puerta lleva **13 olas** y la cierra con el §17.5 revisado
punto por punto.

## 1. Veredicto: el §17.5, ítem por ítem

| Ítem del §17.5 | Estado | Dónde |
|---|---|---|
| Forma de onda con **cursores** y **medidas** | ✅ | `ui/scope.py` (ola 1) |
| **Bode** (magnitud y fase, con **asíntotas superpuestas**) | ✅ | `ui/bode.py` (ola 2) + `circuits/asintotas.py` (ola 12) |
| **Nyquist** | ✅ | `ui/nyquist.py` (ola 7) |
| **Lugar de raíces** (con selección de K) | ✅ | la página de control (plano s y el cursor de K) |
| **Diagrama polo-cero** | ✅ | la página de control (plano z) |
| **Smith** (Z **y** Y, con círculos de VSWR y **trayectorias**) | ✅ | `ui/smith.py` (olas 5, 8 y 13) |
| **Curvas I-V** y **rectas de carga** | ✅ | `ui/iv.py` (ola 4) |
| **Diagrama de ojo** | ✅ | `ui/eye.py` (ola 11) |
| **Espectro** | ✅ | `ui/spectrum.py` (ola 10) |
| **Diagrama de bloques** | ✅ | la página de control + `ui/mason.py` (ola 9, con la fórmula de Mason) |
| **Parámetros S** (rectangular y polar) | ✅ | `circuits/parametros_s.py` + `ui/sparams.py` (2026-10-23, `GATE-CIRCUITS-LAB-CI7-14.md`): módulo, fase y polar, con segundo camino por Z o Y. Esta puerta lo dejaba para CI-10.2 por falta de motor, pero la conversión ya existía (`rf/sparams.abcd_to_s`) |

Y «para todas»: **zoom/pan**, **escala lineal/log**, **marcadores nombrados**,
**exportar a PNG/SVG/CSV** y **tabla de datos** equivalente — todo en el
núcleo compartido (`ui/plot.py`), que es lo que pedía el §17.5.

## 2. Los instrumentos del §17.5

| Instrumento | Estado | Dónde |
|---|---|---|
| **Osciloscopio** | ✅ | `ui/scope.py` (ola 1) |
| **Generador** de señales | ✅ | `ui/generador.py` (ola 13) |
| **Multímetro** | ✅ | `ui/meter.py` (ola 6) |
| **Analizador de espectro** | ✅ | `ui/spectrum.py` (ola 10) |
| **Trazador** de curvas (§8.10: `Id-Vds`, `Ic-Vce`, I-V con rango y límite de potencia) | ✅ | `circuits/trazador.py` + `ui/trazador.py` (2026-10-23, `GATE-CIRCUITS-LAB-CI7-14.md`). Hasta entonces no existía: lo que la ola 13 llamó «trazador» era la lectura bajo el cursor (`valor_en`) |

## 3. El núcleo compartido

`ui/plot.py`: el modelo, la geometría **pura** (comprobable exactamente),
el widget con zoom/pan, escala log, dos ejes verticales, marcadores
nombrados, la **tabla de datos** y la exportación a **CSV/PNG/SVG**.

Es lo que el §17.5 pedía literalmente («un único núcleo de gráficas
compartido»).

## 4. Lo que queda (y por qué)

Nada del §17.5 ni de los instrumentos del §8.10 que esta fase cubre. Los dos
ítems que quedaban (el trazador de curvas y los parámetros S) se hicieron el
2026-10-23 (`GATE-CIRCUITS-LAB-CI7-14.md`). Los demás instrumentos del §8.10
(fuente DC con límite, SMU, vatímetro, puente LCR, analizador de red con
calibración…) **no** forman parte de este cierre y siguen sin hacer.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_*.py` (13 ficheros nuevos, a 2026-10-20) | 118 |
| `tests/ -k circuits` | 1406 |

## 6. Auditoría 2026-10-23

- **Espectro** (ola 10): diezmaba sin filtro antialiasing y daba picos falsos
  (3 kHz a `fs = 8 kHz` salía en 200 Hz), y sus dB dependían del número de
  muestras. Corregido; ver el §6 de `GATE-CIRCUITS-LAB-CI7-10.md`.
- **Nyquist** (ola 7): solo ω > 0, «ω → 0» que era la frecuencia mínima del
  barrido y un −1 sin decir que solo vale para la ganancia de lazo. Corregido;
  ver el §5 de `GATE-CIRCUITS-LAB-CI7-7.md`.
- **Colores**: `ui/plot.py` y `ui/smith.py` pintaban con colores fijos y fondo
  oscuro también en modo claro, y la prueba de tokens del tema
  (`test_ux_shell.py`) fallaba. Ahora leen `theme.live`.
- **Trazador**: ver la tabla del §2.
- **Conteo actual**: `tests/test_circuits_ci7_*.py` son 13 ficheros con 119
  pruebas. Los recuentos del §5 son los del 2026-10-20 y no se midieron con
  la suite completa.

Detalle y comandos en `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.

## 7. Conteo al 2026-10-23

`tests/test_circuits_ci7_*.py`: 15 ficheros, 162 pruebas recogidas (con los
dos nuevos: `test_circuits_ci7_trazador.py`, 25, y `test_circuits_ci7_sparams.py`, 18).

## 5. Reverificación del 2026-10-31: **reabierta**

Este cierre comprobó la **lista** de §17.5. La fila de CI-7 en §21.2 remite
también a §8, y §8.9.1/§8.10 dan **detalles obligatorios** de esas mismas
piezas que no se comprobaron. Contrastados ahora con el código:

| Pieza | Detalle obligatorio (§8.9.1 / §8.10) | Estado |
|---|---|---|
| Bode | `-3 dB` y banda de paso; asintótico + real | hecho |
| Bode | **MF/MG**, **GBW**, referencia −20 dB/déc en la vista del laboratorio | **no hecho** (los márgenes existen en la página de control y en el diseño de compensación, no en `ui/bode.py`) |
| Osciloscopio | disparo, acoplo AC/DC/GND, sonda ×1/×10 | hecho en `lab/instruments.py` |
| Osciloscopio | **modo X-Y (Lissajous)** | **no hecho** |
| Generador | **Rout = 50 Ω** | **no hecho** (no se modela) |
| Multímetro | **carga el circuito** (R interna, «¡se simula!») | **no hecho en el instrumento**; existe como calculadora (`calc_intrusismo`, CI-8). T8-8 se prueba ahí |
| Analizador de espectro | ventanas; **RBW** `Δf = fs/N` | solo ventana rectangular (declarada en `CONVENCION_ESPECTRO`); RBW no se muestra |
| Gráficas (todas) | **diezmado min-max** hasta 10⁶ puntos y 60 fps | **no hecho / no medido** |
| Gráficas (todas) | exportar CSV sin pérdidas | **defecto corregido**: `a_csv` no entrecomillaba y una coma en el nombre de la curva partía la fila; ahora con el módulo `csv` (T8-9) |

Pruebas nuevas: `tests/test_circuits_ci7_reverificacion.py` (7: T8-8 con la
fórmula cerrada, T8-9 releyendo el CSV con comas, comillas y tabuladores; el
caso de la coma falla sin el arreglo). Las 179 pruebas de CI-7 y el barrido
`jω` pasan (`python -m pytest -q -o addopts="" tests/test_circuits_ci7_*.py
tests/test_circuits_barrido_jw.py`). Local; CI no ejecutado.

**Veredicto:** cerrada respecto a la lista de §17.5; **reabierta** por los
detalles de la tabla de arriba. Nichols, histograma de Monte Carlo y diagrama
fasorial están en el catálogo de §8.9.1 pero no en la fila de CI-7; no se
cuentan aquí.

> **Nota posterior (2026-11-12):** los seis detalles de la tabla del §5 de la
> reverificación se hicieron en `GATE-CIRCUITS-LAB-CI7-15.md`, que además
> encontró y corrigió que el zoom/pan de `ui/plot.py` no estaba conectado. CI-7
> sigue sin cierre formal; los motivos están en ese gate.

## 8. Cierre formal del 2026-12-07 (con desviaciones)

Suite de CI-7 ejecutada hoy (`python -m pytest tests/test_circuits_ci7*.py -m "not external"`,
68 ficheros): **un solo fallo**, el objetivo de rendimiento del §8.15
(`test_un_millon_de_puntos_peor_fotograma_y_p90`): el peor de 60 fotogramas
cumple < 50 ms, pero el p90 no baja de 1/60 s (17,6 ms en una ejecución y
32,2 ms en otra; el umbral es 16,7 ms). **El usuario dio por válida esa
desviación el 2026-12-07**; el umbral del test no se ha tocado.

Dos fallos reales de la misma suite, corregidos hoy:

- `test_pdf_una_pagina_por_paso_con_la_lista_de_datos`: el PDF salía sin texto
  extraíble (solo trazados, sin fuentes ni `Tj`).
- `test_los_colores_del_gif_son_los_de_la_pantalla`: el mismo lienzo pintaba
  distinto en ARGB32 y RGB32 (261 píxeles muestreados).

Causa raíz común: el backend Qt `offscreen` arranca sin fuentes. Arreglo:
`tests/conftest.py` apunta `QT_QPA_FONTDIR` a las fuentes del sistema si no
está fijado. Con fuentes, ambos tests pasan.

Lo que este cierre **no** tiene: CI de GitHub ejecutada, pruebas `external`
(ngspice/LTspice/LibreOffice/Word) ni medida en pantalla real.

## Nota de estado posterior (2026-12-16)

Los gates CI7-16 a CI7-26 y las notas de fases previas dicen «CI-7 sigue sin cierre formal»; describen el estado anterior a este cierre del 2026-12-07 y se conservan como históricos. El estado vigente es CI-7 cerrada con desviaciones, con CI de GitHub no ejecutada y el p90 de rendimiento aceptado por el usuario (`CIRCUITS_LAB.md` §21.2.2 y `COVERAGE_CATALOG.md` §4).
