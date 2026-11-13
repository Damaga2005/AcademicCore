# CI-7 — Matriz de inventario (gráficas e instrumentos)

Fecha: 2026-11-13 · Spec `CIRCUITS_LAB.md` §8.9.1, §8.9.3, §8.10, §8.15, §8.16 (T8-8, T8-9, T8-11) y
la fila de CI-7 de §21.2 · Gates `GATE-CIRCUITS-LAB-CI7-*.md`.

## Por qué existe esta matriz

El cierre del 2026-10-20 cotejó la **lista** del §17.5 y la reverificación del 2026-10-31, seis
detalles del §8.9.1 y el §8.10. Nadie había cotejado **todos** los «detalles obligatorios» del §8.9.1
ni las reglas del §8.9.3 contra el código. Esta matriz los enumera uno a uno y declara su estado.
Un ítem sin evidencia queda como hueco, aunque la gráfica «exista».

Estados: **hecho** (código + prueba con oráculo independiente) · **parcial** (algo hecho, con lo que
falta dicho) · **hueco** (no está) · **fuera** (excluido, con el motivo) · **no verificable aquí**
(necesita algo que este contenedor no tiene).

Alcance de la fila de CI-7 (§21.2): «Bode, Nyquist, Smith, lugar de raíces, formas de onda con cursores;
osciloscopio, generador, multímetro, analizador de espectro, trazador (§8, §17.5)». Las demás filas del
§8.9.1 se listan también, marcadas «fuera de la fila», porque olas anteriores ya incorporaron tres
(Nichols, histograma y fasorial).

## 1. §8.9.1 — detalles obligatorios por gráfica

| Gráfica | Detalle | Estado | Evidencia / lo que falta |
|---|---|---|---|
| Formas de onda | cursores A/B (Δt, ΔV, pendiente, 1/Δt) | **hecho** (ola 29) | `circuits/cursores.py`, `ui/scope.py`; `test_circuits_ci7_ola29_cursores.py` (Fraction, evaluación densa) |
| Formas de onda | zoom/pan, medidas | hecho | olas 1, 15, 31 |
| Formas de onda | varios carriles analógico **y digital**, apilado/superpuesto | **hueco** | el osciloscopio superpone canales analógicos; ni carriles apilados ni digitales |
| Formas de onda | lineal/log | parcial | el núcleo admite log (`Ejes`); el osciloscopio no ofrece el conmutador |
| Formas de onda | marcadores de evento | **hueco** | solo el cursor de disparo |
| Bode | asintótico + real, esquinas, −3 dB, MF/MG, GBW, ref. −20 dB/déc, fase desenvuelta | hecho | olas 2, 12, 15 (`bode_marcas.py`, `asintotas.py`, `unwrapped_rad`) |
| Nyquist | punto −1, espejo ω < 0 | hecho | ola 7 + auditoría 2026-10-23 |
| Nyquist | N rodeos con criterio y polos del lazo abierto en SPD | hecho en la página de control | `control/margins.py::nyquist` (n, p, z); la vista del laboratorio dice que no cuenta rodeos (sin los tramos ω→0, ∞) |
| Nyquist | sentido de ω | parcial | ω > 0 continua y ω < 0 discontinua; sin flechas |
| Nyquist | círculos M (opcional) | hueco (opcional) | — |
| Smith | R/X y G/B, VSWR, Γ = 0, desplazamiento por línea, Z/Y | hecho | olas 5, 8, 13 |
| Smith | adaptación gráfica (stub, λ/4), Touchstone | **fuera de CI-7** | el spec la asigna a CI-10.1 («Smith y adaptación»); Touchstone a CI-15 |
| Lugar de raíces | ramas, asíntotas, ruptura, cruce jω (Routh), K de un punto, ζ/ωn | hecho en la página de control | `control/locus.py::locus_steps` |
| Polo-cero | región de estabilidad | hecho | página de control |
| Polo-cero | **arrastrar polos** (Bode y respuesta reaccionan) | **hueco** | no se pueden arrastrar |
| Nichols | rejilla M/N | hecho (fuera de la fila) | ola 21 |
| Histograma/dispersión | normal ajustada, percentiles, límites, yield | hecho (fuera de la fila) | olas 22, 24, 26 |
| Diagrama fasorial | fasores, suma vectorial, triángulo, enlazado al esquema | parcial (fuera de la fila) | olas 23, 25, 27, 28; el enlace está en la vista del fasorial, **no** en el editor del proyecto |
| Espectro | dB/lin, V/√Hz, armónicos, THD | **hecho** (ola 31) | `espectro_escalas.py`, `ui/spectrum.py`; oráculos: tono en bin exacto, ruido blanco σ²/(fs/2), THD cerrado |
| Diagrama de ojo (opc.) | — | hecho | ola 11 |
| Curvas de dispositivo | `Id-Vds`, `Ic-Vce` | hecho | ola 14 (trazador) |
| Curvas de dispositivo | `Id-Vgs`, `Ic-Vbe` (log), `gm/Id`, recta de carga | hueco (fuera de la fila: el §8.10 pide al trazador solo `Id-Vds`, `Ic-Vce`, I-V) | — |
| Característica de transferencia, familias | — | fuera de la fila | barrido DC existente; sin «envolvente» de familias |

## 2. §8.9.3 — reglas de visualización (todas las gráficas)

| Regla | Estado | Evidencia / lo que falta |
|---|---|---|
| Prefijos automáticos (mV, µA, kHz) en los ejes | **hecho** (ola 33) | `prefijos_si.py`; osciloscopio e I-V declaran unidad; las demás vistas, sin unidad declarada |
| Eje rotulado `magnitud (unidad)`, dB declarados | **hecho** (ola 33; defecto previo) | los rótulos no se pintaban nunca; ahora sí. El espectro declara «dB re 1 V» (ola 31) |
| Cursores: valor exacto, pico/cruce, delta | hecho en el osciloscopio (ola 29) | en las demás vistas, solo la lectura del trazador |
| Cursores: pendiente en dB/déc | hueco | — |
| Anotaciones fc, GBW | hecho (Bode) | ola 15 |
| Anotaciones Mp, Q, picos; líneas de especificación | parcial | límites de especificación en el histograma; no en las demás |
| Zoom por rectángulo y por eje, pan, reset | **hecho** (ola 31) | `zoom_para` contra `rango_visible`; Mayús+arrastre, Ctrl+rueda, ↑/↓ |
| Zooms sincronizados Bode módulo+fase | hecho por construcción | módulo y fase en el mismo `PlotWidget` (eje derecho) |
| Zooms sincronizados v(t)+espectro | hueco | dominios distintos; sin enlace |
| Enlace con el esquema (clic en traza resalta el nodo) | **hueco** | solo el fasorial (ola 28) |
| Exportación PNG/SVG/**PDF**/CSV/**pgfplots**/**portapapeles** | **hecho** (ola 30) | antes no había forma de exportar desde la interfaz; ahora menú contextual. pgfplots no compilado con LaTeX (no hay en el contenedor) |
| MAT (opcional) | hueco (opcional) | — |
| Diezmado min-max hasta 10⁶ puntos | hecho | ola 15 |
| 60 fps / < 50 ms por fotograma (§8.15) | **hecho sin pantalla** (ola 31) | mediana ≈ 7 ms, p90 ≈ 9–11 ms, máximo en régimen ≈ 12–14 ms; primer fotograma tras `fijar` ≈ 40 ms. **No verificable aquí** en pantalla real |
| Lo que queda fuera de la vista no se pinta aplastado contra el borde | **hecho** (ola 31; defecto previo) | recorte Liang–Barsky; antes `a_pix` acotaba y dibujaba una traza falsa en el marco |

## 3. §8.10 — instrumentos de la fila de CI-7

| Instrumento | Detalle | Estado | Evidencia / lo que falta |
|---|---|---|---|
| Generador | senoidal, cuadrada, pulso | hecho | ola 13 |
| Generador | triangular, diente de sierra, ruido, arbitraria, chirp, AM/FM | **hecho** (ola 32) | `lab/generador_ondas.py`; chirp aproximado por PWL (cota 1,2·10⁻³·A); diente de sierra con retorno T/1000 |
| Generador | Rout = 50 Ω, BW opcional | hecho | olas 15, 19 |
| Generador | offset, duty, amplitud en Vpp o Vrms declarada | **hecho** (ola 32) | antes el offset era siempre 0 y la amplitud no declaraba convención |
| Multímetro | V DC/AC, I; resistencia interna que carga; C de entrada | hecho | olas 6, 15, 17 |
| Multímetro | R, continuidad, diodo, capacidad | **hecho** (ola 34) | `lab/multimetro_pasivo.py`, sin alimentar; capacidad serie equivalente a 1 kHz; probador de diodo de 3,3 V/2,7 kΩ |
| Multímetro | precisión ±(% lectura + dígitos) | **hecho** (ola 34) | columna «Precisión», modelo declarado ±(0,5 % + 2 dígitos) |
| Osciloscopio | 2 canales, base de tiempos, disparo por flanco y nivel, acoplo DC/AC/GND, sonda ×1/×10, BW, X-Y, medidas, FFT | hecho | olas 1, 15, 17, 19 |
| Osciloscopio | cursores | **hecho** (ola 29) | — |
| Osciloscopio | 4 canales; promedio; resolución vertical; ruido | **hecho** (ola 35) | `circuits/adquisicion.py`; la página de ejemplo usa 2 canales |
| Osciloscopio | disparo auto/single | **hueco** | solo normal (toca `lab/instruments.py`) |
| Analizador de espectro | ventanas, RBW, Δf = fs/N, fuga | hecho | olas 10, 15 |
| Trazador | `Id-Vds`, `Ic-Vce`, I-V, rango y límite de potencia | hecho | ola 14 |
| Fuente DC, SMU, analizador de red, vatímetro, LCR, termómetro, analizador lógico | — | **fuera** | no están en la fila de CI-7 (cierre del 2026-10-20 §4); siguen sin hacer |
| Medidas reales (CSV) con desviación y diagnóstico | hecho en Bode, osciloscopio y barrido | olas 18–20; umbrales sin validar con medidas de laboratorio (**no verificable aquí**) |

## 4. Pruebas de aceptación del §8.16 que tocan a CI-7

| Id | Estado |
|---|---|
| T8-8 multímetro con carga (−9,1 %) | hecho (reverificación 2026-10-31, ola 15) |
| T8-9 CSV ida y vuelta | hecho (reverificación) y CSV exportado desde el menú releído (ola 30) |
| T8-11 tabla equivalente y descripción textual | tabla hecha (ola 16); sin prueba con lector de pantalla real (**no verificable aquí**) |

## 5. Recuento (2026-11-13, tras la ola 35)

Recuento automático de las filas de las tablas §1–§4 por la primera palabra de estado que aparece en
sus columnas 2–3 (incluye las filas marcadas «fuera de la fila», que cuentan por su estado): **38
hechas, 4 parciales, 10 huecos, 3 fuera, 1 no verificable** (56 filas). Es un recuento de filas, no
de requisitos ponderados: una fila puede agrupar varios detalles del spec.

**Huecos que impiden cerrar CI-7** (dentro de la fila y de las reglas del §8.9.3):

1. Formas de onda: carriles apilados y digitales; marcadores de evento; conmutador lin/log en el osciloscopio.
2. Polo-cero: arrastrar polos.
3. Cursores con pendiente en dB/déc; anotaciones Mp/Q y líneas de especificación fuera del histograma.
4. Zoom sincronizado v(t) + espectro.
5. Enlace traza ↔ esquema (clic en traza resalta el nodo) en todas las gráficas; el fasorial en el editor del proyecto.
6. Osciloscopio: disparo auto/single.
7. Nyquist: flechas de sentido de ω (parcial); círculos M y MAT (opcionales).

**No verificable aquí**: pantalla real (60 fps), lector de pantalla, umbrales del diagnóstico con
medidas reales, CI de GitHub (los trabajos no llegan a tener runner: `runner_id 0`, sin pasos).

**CI-7 no se puede cerrar** con estos huecos.
