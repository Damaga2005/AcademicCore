# CI-7 — Matriz de inventario (gráficas e instrumentos)

Fecha: 2026-11-15 (actualizada tras la ola 43; el recuento vigente está en este documento, no en copias antiguas de este encabezado) · Spec `CIRCUITS_LAB.md` §8.9.1, §8.9.3, §8.10, §8.15, §8.16 (T8-8, T8-9, T8-11) y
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
| Formas de onda | varios carriles analógico **y digital**, apilado/superpuesto | **hecho** (olas 37 y 41) | ola 37: carriles apilados o superpuestos y un carril digital **derivado** de un canal (Schmitt, `circuits/carriles.py::digitaliza`). Ola 41: **entradas lógicas independientes** (`circuits/entradas_logicas.py`, `ui/scope.py`, `ui/simulation.py`): sondas `D0=red, D1=red…` propias que no ocupan canales analógicos, leídas con los `V_IL`/`V_IH` de una familia lógica (TTL, CMOS 5 V, LVCMOS 3,3/2,5/1,8 V o personalizada) con estado **X** en la banda indefinida; bus decodificado en hex/dec/bin (D0 = bit 0; X si algún bit lo es); vectores importados de CSV (0/1/X/Z, retención de orden cero); carril propio con el tiempo enlazado. `test_circuits_ci7_ola41_*.py`. **Límites**: los flancos de las sondas lógicas son los de la rejilla de presentación del osciloscopio (interpolación lineal entre sus muestras), no los del paso del motor; las sondas lógicas son ideales (no cargan); no hay analizador lógico con disparo por patrón ni protocolos (I²C, SPI…) |
| Formas de onda | lineal/log | **hecho** (ola 37) | conmutadores de eje de tiempo y vertical en el osciloscopio; en escala log no se pintan los puntos ≤ 0 y se dice cuántos (la tabla de datos y los cursores los conservan) |
| Formas de onda | marcadores de evento | **hecho** (ola 37) | `circuits/carriles.py::eventos`: cruces del nivel (↑/↓), máximo y mínimo del canal de los cursores; se marcan los primeros 200 y se dice cuántos hay. Son eventos **calculados**: el usuario no los coloca |
| Bode | asintótico + real, esquinas, −3 dB, MF/MG, GBW, ref. −20 dB/déc, fase desenvuelta | hecho | olas 2, 12, 15 (`bode_marcas.py`, `asintotas.py`, `unwrapped_rad`; API: `MarcasBode`, `marcas_bode`, `texto_marcas`, `Asintota`, `ResultadoAsintotas`, `forma_bode_de_circuito`, `asintotas_de_circuito`) |
| Nyquist | punto −1, espejo ω < 0 | hecho | ola 7 + auditoría 2026-10-23 |
| Nyquist | N rodeos con criterio y polos del lazo abierto en SPD | hecho en la página de control | `control/margins.py::nyquist` (n, p, z); la vista del laboratorio dice que no cuenta rodeos (sin los tramos ω→0, ∞) |
| Nyquist | sentido de ω | **hecho** (ola 39) | `circuits/flechas.py` reparte 4 flechas por rama a distancias iguales de longitud de arco; la flecha lleva la dirección de la cuerda entre muestras (≤ 1,3° de la tangente en la prueba con H = 1/(1+jω)) |
| Nyquist | círculos M (opcional) | **hecho** (ola 43) | `circuits/circulos_m.py`, `ui/nyquist.py` (casilla «Círculos M»): lugares `|L/(1+L)| = M` (centro `−M²/(M²−1)`, radio `M/|M²−1|`; 0 dB es la recta `Re = −1/2`), recortados a la caja de la trayectoria y −1, con M_r sobre las muestras. `test_circuits_ci7_ola43_circulos_m.py` (cortes con el eje real y `|T| = M` con `mpmath` a 10⁻⁴⁰; M_r contra `1/(2ζ√(1−ζ²))`). **Límites**: el arco recortado acaba en la última muestra dentro de la caja; M_r es cota inferior (muestras); solo vale si la curva es `L(jω)` |
| Smith | R/X y G/B, VSWR, Γ = 0, desplazamiento por línea, Z/Y | hecho | olas 5, 8, 13 |
| Smith | adaptación gráfica (stub, λ/4), Touchstone | **fuera de CI-7** | el spec la asigna a CI-10.1 («Smith y adaptación»); Touchstone a CI-15 |
| Lugar de raíces | ramas, asíntotas, ruptura, cruce jω (Routh), K de un punto, ζ/ωn | hecho en la página de control | `control/locus.py::locus_steps` |
| Polo-cero | región de estabilidad | hecho | página de control |
| Polo-cero | **arrastrar polos** (Bode y respuesta reaccionan) | **hecho** (ola 39) | pestaña «Polos y ceros (arrastrar)» de la página de control (`ui/polo_cero.py`, `circuits/polo_cero.py`; API de dominio: `SistemaPC`, `RespuestaFrecuencia`): polos y ceros reales o en pares conjugados, arrastre con ratón y teclado (Alt + flechas), Bode y escalón recalculados con el dominio de control (`ZPK`, fracciones parciales). **Límites**: H(0) = 1 fijo; sin añadir/quitar elementos con el ratón (se hace en el texto); sin plano z |
| Nichols | rejilla M/N | hecho (fuera de la fila) | ola 21 |
| Histograma/dispersión | normal ajustada, percentiles, límites, yield | hecho (fuera de la fila) | olas 22, 24, 26 |
| Diagrama fasorial | fasores, suma vectorial, triángulo, enlazado al esquema | parcial (fuera de la fila) | olas 23, 25, 27, 28; el enlace está en la vista del fasorial, **no** en el editor del proyecto |
| Espectro | dB/lin, V/√Hz, armónicos, THD | **hecho** (ola 31) | `espectro_escalas.py` (`unidad_de`, `amplitud_desde_db`, `en_escala`, `puntos_en_escala`, `marcas_armonicos`), `ui/spectrum.py`; oráculos: tono en bin exacto, ruido blanco σ²/(fs/2), THD cerrado |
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
| Cursores: pendiente en dB/déc | **hecho** (ola 38) | en el Bode (cursores A/B; `circuits/cursores_log.py`: interpolación lineal en log f, dB/déc y dB/oct); no en el espectro ni en otras vistas |
| Anotaciones fc, GBW | hecho (Bode) | ola 15 |
| Anotaciones Mp, Q, picos; líneas de especificación | **hecho** (olas 38 y 40) | ola 38: pico de resonancia con Mp y Q en el Bode, sobreimpulso Mp % en el osciloscopio, línea de especificación con veredicto en el Bode, el osciloscopio y el histograma (`circuits/anotaciones.py`, `ui/especificacion.py`). Ola 40 (`circuits/anotaciones_vistas.py`): espectro (pico dominante sin la continua y máscara en dB, lineal o /√Hz), barrido (máximo, mínimo y línea), I-V (línea sobre la característica), trazador (una línea para toda la familia: CUMPLE / NO CUMPLE / **SIN VERIFICAR** si el tramo no corta alguna curva), Nyquist (margen de módulo `d` a −1 con `Ms = 1/d` y la especificación `d ≥ d_min` como círculo) y Smith (ROE máxima de la carga y su trayectoria, `ROE ≤ S` como círculo `|Γ| = (S−1)/(S+1)`). **Límites**: el margen es el de la poligonal dibujada (la curva real entre muestras puede pasar más cerca de −1) y solo vale si la curva es la ganancia de lazo; el pico del espectro es el bin más alto (resolución Δf) y su marcador es opcional; Nichols, ojo, dispersión, parámetros S y fasorial no tienen línea de especificación (el §8.9.3 no nombra vistas: se cuentan las de la fila) |
| Zoom por rectángulo y por eje, pan, reset | **hecho** (ola 31) | `zoom_para` contra `rango_visible`; Mayús+arrastre, Ctrl+rueda, ↑/↓ |
| Zooms sincronizados Bode módulo+fase | hecho por construcción | módulo y fase en el mismo `PlotWidget` (eje derecho) |
| Zooms sincronizados v(t)+espectro | **hecho** (ola 38) | el espectro se recalcula sobre el tramo de tiempo visible en v(t) (`circuits/ventana_tiempo.py`, casilla «seguir el zoom»); los carriles apilados comparten zoom y desplazamiento |
| Enlace con el esquema (clic en traza resalta el nodo **y viceversa**) | **hecho en la página de simulación** (olas 39 y 41) | traza → red (ola 39: osciloscopio, Bode, Nyquist, Nichols, espectro; ola 41: también barrido, histograma, dispersión, ojo y las entradas lógicas, incluidos sus tramos X); **red → trazas** (ola 41): un clic en un pin o cable del esquema de la corrida (`SchematicView.elige_red`, `red_elegida`, `red_en`) marca la red y resalta en cada gráfica la curva de cada sonda que la mide (`circuits/enlace_esquema.py`). Fasorial: ola 28. **Límites**: se resalta una curva por gráfica; una sonda diferencial cuenta por su nodo +. Lo que queda fuera va en la fila siguiente |
| Enlace con el **editor de esquemas del proyecto** y con los diálogos I-V, Smith y trazador | **hecho** (ola 42) para el editor y la I-V; **no aplica** a Smith y trazador | `ui/enlace_proyecto.py` une la página de simulación con el editor del proyecto («Circuitos electrónicos») en los dos sentidos: la red marcada en la simulación (desde una traza o su esquema) se marca en el editor, y un clic en un pin o cable del editor resalta las trazas de las sondas de esa red. **Falla cerrado** (`circuits/enlace_esquema.py::motivo_sin_enlace`): solo si la última corrida es de ese proyecto y circuito, el editor está en la hoja de arriba y la **netlist** simulada es la que muestra el editor; si no (demostración, otro circuito, circuito editado, subhoja) no se marca nada y el editor dice por qué; una edición quita la marca vieja (`SchematicView.set_circuit`). I-V: un clic en la característica o la recta de carga marca en el editor la red del puerto (nodo +), con la misma regla. `test_circuits_ci7_ola42_enlace_proyecto.py`. **Límites**: el diálogo I-V es modal, así que el sentido editor → curva I-V no existe; el clic del editor solo se anuncia con la herramienta de selección y sin modificadores; Smith (una carga escrita a mano) y trazador (un dispositivo suelto) no tienen circuito simulado detrás: ahí el enlace no aplica |
| Exportación PNG/SVG/**PDF**/CSV/**pgfplots**/**portapapeles** | **hecho** (ola 30) | antes no había forma de exportar desde la interfaz; ahora menú contextual. pgfplots no compilado con LaTeX (no hay en el contenedor) |
| MAT (opcional) | **hecho** (ola 43) | `circuits/mat5.py` (MAT nivel 5 sin dependencias) y «Exportar MAT (MATLAB/Octave)…» del menú de cada gráfica: una matriz `N × 2` por curva con su nombre y su eje, y los rótulos de los ejes. `test_circuits_ci7_ola43_mat.py`: leído con `scipy.io.loadmat` y con **GNU Octave 8.4**. **Límites**: doble precisión IEEE (no los `Decimal` exactos: eso es CSV/pgfplots); textos en unidades UTF-16; no probado en MATLAB |
| Diezmado min-max hasta 10⁶ puntos | hecho | ola 15 |
| 60 fps / < 50 ms por fotograma (§8.15) | **hecho sin pantalla** (ola 31) | mediana ≈ 7 ms, p90 ≈ 9–11 ms, máximo en régimen ≈ 12–14 ms; primer fotograma tras `fijar` ≈ 40 ms. **No verificable aquí** en pantalla real Medida del 2026-12-07 (test `perf` de 10⁶ puntos con zoom): p90 17,6 ms y 32,2 ms en dos ejecuciones, por encima de 16,7 ms; peor fotograma < 50 ms; desviación aceptada por el usuario |
| Lo que queda fuera de la vista no se pinta aplastado contra el borde | **hecho** (ola 31; defecto previo) | recorte Liang–Barsky; antes `a_pix` acotaba y dibujaba una traza falsa en el marco |

## 3. §8.10 — instrumentos de la fila de CI-7

| Instrumento | Detalle | Estado | Evidencia / lo que falta |
|---|---|---|---|
| Generador | senoidal, cuadrada, pulso | hecho | ola 13 |
| Generador | triangular, diente de sierra, ruido, arbitraria, chirp, AM/FM | **hecho** (ola 32) | `lab/generador_ondas.py` (`amplitud_pico`, `onda_generador`, `fase_chirp`, `con_onda`); chirp aproximado por PWL (cota 1,2·10⁻³·A); diente de sierra con retorno T/1000 |
| Generador | Rout = 50 Ω, BW opcional | hecho | olas 15, 19 |
| Generador | offset, duty, amplitud en Vpp o Vrms declarada | **hecho** (ola 32) | antes el offset era siempre 0 y la amplitud no declaraba convención |
| Multímetro | V DC/AC, I; resistencia interna que carga; C de entrada | hecho | olas 6, 15, 17 |
| Multímetro | R, continuidad, diodo, capacidad | **hecho** (ola 34) | `lab/multimetro_pasivo.py` (`LecturaPasiva`, `apaga_fuentes`, `mide_resistencia`, `mide_continuidad`, `mide_diodo`, `mide_capacidad`), sin alimentar; capacidad serie equivalente a 1 kHz; probador de diodo de 3,3 V/2,7 kΩ |
| Multímetro | precisión ±(% lectura + dígitos) | **hecho** (ola 34) | columna «Precisión», modelo declarado ±(0,5 % + 2 dígitos) |
| Osciloscopio | 2 canales, base de tiempos, disparo por flanco y nivel, acoplo DC/AC/GND, sonda ×1/×10, BW, X-Y, medidas, FFT | hecho | olas 1, 15, 17, 19 |
| Osciloscopio | cursores | **hecho** (ola 29) | — |
| Osciloscopio | 4 canales; promedio; resolución vertical; ruido | **hecho** (ola 35) | `circuits/adquisicion.py`; la página de ejemplo usa 2 canales |
| Osciloscopio | disparo auto/single | **hecho** (ola 36) | `TriggerSpec.mode` (`normal`, `auto`, `single`) en `lab/instruments.py`; auto sin cruce da captura libre desde el inicio (`ScopeData.free_run`). **Límite declarado**: sobre una corrida ya terminada, `single` y `normal` capturan lo mismo (el primer cruce); la diferencia es el mensaje cuando no hay cruce |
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

## 5. Recuento (2026-11-14, tras la ola 43)

> **Ola 43** (`GATE-CIRCUITS-LAB-CI7-43.md`): los dos huecos **opcionales** (círculos M del Nyquist y exportación MAT)
> pasan a **hechos**. Recuento tras la ola 43: **51 hechas, 1 parcial, 1 hueco, 3 fuera, 1 no verificable** (57
> filas). El parcial es el fasorial enlazado y el hueco las curvas de dispositivo `Id-Vgs`, `Ic-Vbe`, `gm/Id`; los
> dos están fuera de la fila. No queda ningún hueco opcional. **CI-7 sigue en cierre parcial**: nada se ha visto en
> pantalla real y la CI de GitHub no corre.

### Texto tras la ola 42

> **Ola 42** (`GATE-CIRCUITS-LAB-CI7-42.md`): el hueco «enlace con el editor de esquemas del proyecto y con los
> diálogos I-V, Smith y trazador» pasa a **hecho** para el editor (los dos sentidos) y la I-V (traza → red); para Smith
> y trazador no aplica (no hay circuito simulado detrás). Recuento tras la ola 42: **49 hechas, 1 parcial, 3 huecos,
> 3 fuera, 1 no verificable** (57 filas). El parcial sigue siendo el fasorial enlazado (fuera de la fila: su enlace
> elige ramas en su propia vista, no en el editor del proyecto). Los 3 huecos son los 2 opcionales (círculos M, MAT)
> y las curvas de dispositivo fuera de la fila. **CI-7 sigue en cierre parcial**: nada se ha visto en pantalla real
> y la CI de GitHub no corre.

### Texto tras la ola 41

> **Ola 41** (`GATE-CIRCUITS-LAB-CI7-41.md`): «varios carriles analógico y digital» y «enlace con el esquema» pasan de
> parcial a **hechos** (entradas lógicas independientes con bus y CSV; enlace en las demás gráficas de la página de
> simulación y en el sentido esquema → traza). Se separa en una fila nueva, como **hueco**, el enlace con el editor
> de esquemas del proyecto y con los diálogos I-V, Smith y trazador. Recuento tras la ola 41: **48 hechas, 1
> parcial, 4 huecos, 3 fuera, 1 no verificable** (57 filas). El único parcial es el fasorial enlazado (fuera de la
> fila). **Ya no queda ningún parcial dentro de la fila de CI-7**; queda el hueco nuevo, que es del editor del
> proyecto.

### Texto tras la ola 40

> **Ola 40** (`GATE-CIRCUITS-LAB-CI7-40.md`): la fila «Anotaciones Mp, Q, picos; líneas de especificación» pasa de
> parcial a **hecha** (espectro, barrido, I-V, trazador, Nyquist y Smith). Recuento tras la ola 40: **46 hechas, 3
> parciales, 3 huecos, 3 fuera, 1 no verificable** (56 filas). Lo que sigue de esta sección es el texto de la ola 39;
> de sus parciales, el n.º 3 queda resuelto.

### Texto tras la ola 39

Recuento automático de las filas de las tablas §1–§4 por la primera palabra de estado que aparece en
sus columnas 2–3 (incluye las filas marcadas «fuera de la fila», que cuentan por su estado; la fila
«Medidas reales» cuenta como hecha y T8-11 como no verificable): **45 hechas, 4 parciales, 3
huecos, 3 fuera, 1 no verificable** (56 filas). Antes de las olas 36–39: 38 / 4 / 10 / 3 / 1. Es un
recuento de filas, no de requisitos ponderados: una fila puede agrupar varios detalles del spec, y
«hecha» quiere decir «código + pruebas con oráculo independiente **dentro del alcance que dice su
columna de evidencia**», no «sin límites».

**Parciales que quedan dentro de la fila y de las reglas del §8.9.3:**

1. Formas de onda: el carril digital se **deriva** de un canal analógico; no hay entradas digitales
   independientes en el osciloscopio.
2. Enlace traza ↔ esquema: solo en el sentido traza → red y solo en las gráficas de la página de
   simulación que cuelgan de una sonda (osciloscopio, Bode, Nyquist, Nichols, espectro); faltan las demás
   gráficas, el sentido esquema → traza y el editor de esquemas del proyecto (el fasorial enlazado, de
   la ola 28, sigue en su pestaña).
3. ~~Anotaciones Mp/Q y líneas de especificación: en el Bode, el osciloscopio y el histograma; faltan las
   demás vistas.~~ Hecho en la ola 40 (con los límites de su fila).
4. Diagrama fasorial enlazado: en su vista, no en el editor del proyecto (fuera de la fila).

**Huecos que quedan**: círculos M del Nyquist y exportación MAT (los dos **opcionales** en el spec);
curvas de dispositivo `Id-Vgs`, `Ic-Vbe`, `gm/Id` y recta de carga (**fuera de la fila**: el §8.10 pide al
trazador solo `Id-Vds`, `Ic-Vce` e I-V).

**No verificable aquí**: pantalla real (60 fps y el aspecto de lo pintado: flechas, carriles, el resaltado
de la red), lector de pantalla, umbrales del diagnóstico con medidas reales, CI de GitHub (los trabajos no
llegan a tener runner: `runner_id 0`, sin pasos).

**Estado: CI-7 queda en CIERRE PARCIAL (decisión del responsable, 2026-11-13).** Ya no queda ningún hueco
*total* dentro de la fila (los 7 de la tabla anterior tienen código y pruebas, con los límites de arriba).
Se acepta el cierre con los huecos **documentados** en esta sección: los 3 parciales dentro de la fila, los 3
huecos (2 opcionales, 1 fuera de la fila) y lo «no verificable aquí». **No es un cierre completo**: no hay CI
de GitHub y nada se ha visto en pantalla real; los parciales siguen abiertos y se reabren si el spec los exige.
