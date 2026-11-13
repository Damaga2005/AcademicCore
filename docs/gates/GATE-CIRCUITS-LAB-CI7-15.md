# Gate: CI-7 ola 15 — lo que reabrió CI-7 (§8.9.1 y §8.10)

Fecha: 2026-11-12 · Rama `claude/modest-faraday-mpfdtw` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.9.1, §8.9.3, §8.10 · Gate previo `GATE-CIRCUITS-LAB-CI7-CIERRE.md` §5 (reverificación del
2026-10-31: su tabla es la lista de partida).

## 1. Veredicto

**CI-7 sigue sin cerrarse formalmente.** Los seis detalles que la reabrieron tienen
implementación, vista y pruebas con oráculo independiente, con los límites del §4. Quedan
abiertos:

- la **CI de GitHub**, que no se ha ejecutado (no se ha abierto PR);
- los **60 fps** del §8.9.3, que se cumplen en la **mediana** de los fotogramas medidos sin
  pantalla, pero **no** en el peor fotograma (§3);
- la pantalla real, donde no se ha medido nada.

Durante el trabajo apareció un **defecto previo**, ya corregido: el zoom y el pan de
`ui/plot.py`, que la ola 1 daba por hechos, **no estaban conectados**. `rueda()` y
`desplazar()` existían, pero ningún evento los llamaba, y `trazo()` no usaba el zoom: el
encuadre no cambiaba nunca.

Local (no CI): §5.

## 2. Qué se hizo

| Detalle (reverificación §5) | Hecho | Dónde |
|---|---|---|
| Bode: **MF/MG**, **GBW**, referencia **−20 dB/déc** | `marcas_bode` saca las marcas de la **traza** (`BodeData`), no del solver. Cada cruce se interpola linealmente en log₁₀ f entre dos muestras. **f₋₃dB** es el primer cruce de G0 − 3 dB, con G0 la primera muestra. **GBW** = 10^(G0/20)·f₋₃dB; si la curva sube por encima de G0 se avisa de que no es un polo dominante. La **referencia** es 20·log₁₀(GBW/f). **MF** = 180° + ∠T(f₀dB). **MG** = −\|T\|dB en el primer cruce de la fase desenvuelta por −180°. MF y MG solo se calculan con «es ganancia de lazo» marcado; si no, se dice. En la vista: la recta punteada, cursores −3 dB / 0 dB / −180° y el resumen en texto | `circuits/bode_marcas.py`, `ui/bode.py` |
| Osciloscopio: **modo X-Y** | `lissajous(ScopeData)` da los pares (X, Y) del **mismo instante**. Si los canales no comparten la rejilla se rehúsa; no se interpola un canal sobre otro. El desfase se lee de la elipse: \|φ\| = asin(y(x=0)/y_max), con y medida desde su centro. La casilla «modo X-Y» se habilita con dos canales. El transitorio de demostración de la página trae ahora la entrada como segundo canal | `circuits/simulacion.py`, `ui/scope.py`, `ui/simulation.py` |
| Generador: **Rout = 50 Ω** | `con_rout` copia el circuito y pone 50 Ω en serie con el `+` de la fuente V. La fuente conserva su referencia, así que los estímulos la siguen encontrando. La red que tocaba el `+` queda tras Rout: es el borne del generador. En la vista, la casilla «generador real» | `lab/realismo.py`, `ui/generador.py` |
| Multímetro: **carga el circuito** | `carga_instrumentos` copia el circuito y añade una resistencia por instrumento: 10 MΩ entre las puntas de cada voltímetro y 0,1 Ω en serie con la rama de cada amperímetro (solo bipolos). El motor de siempre resuelve la copia. Con «multímetro real» la página corre dos veces, ideal y cargada, y enseña lectura real, lectura ideal y desviación (`compara_lecturas`). Además: `error_carga_voltimetro` y `precision` (±(% lectura + dígitos)) | `lab/realismo.py`, `ui/meter.py`, `ui/simulation.py` |
| Analizador: **ventanas** y **RBW** | `espectro_de_onda(..., ventana=)` acepta rectangular, Hann y Blackman-Harris (las de `sim_fourier`). La amplitud se corrige por la ganancia coherente Σw. El resultado lleva Δf = fs/N, ENBW = N·Σw²/(Σw)² y RBW = ENBW·Δf. La rectangular da exactamente lo de antes. En la vista: selector de ventana y línea de RBW | `circuits/simulacion.py`, `ui/spectrum.py` |
| Gráficas: **diezmado min-max** hasta 10⁶ puntos | `PiramideMinMax` se construye una vez por curva y guarda, por bloques de 2ᵏ, el índice del mínimo y del máximo. Una consulta parte del nivel con como mucho una columna de muestras por bloque, y baja a los hijos si el bloque mide más de una columna en abscisas (paso irregular) o corta el borde. Se activa a partir de 4096 puntos con abscisas no decrecientes; Nyquist y X-Y no se diezman. Estas curvas se pintan a 1 px sin antialias | `ui/plot.py` |
| (defecto) zoom/pan | rueda, arrastre, doble clic, y teclado (+, −, flechas, 0). `rango_visible` hace el zoom alrededor del centro desplazado, en log₁₀ si el eje es logarítmico | `ui/plot.py` |

## 3. Evidencia y sus límites

Pruebas nuevas: `tests/test_circuits_ci7_reapertura.py`, **67** (66 de la suite normal y 1 `perf`).

| Ítem | Oráculo (no es el código probado) | Límite |
|---|---|---|
| voltímetro real | divisor 2 MΩ/2 MΩ, 5 V, con R_th = 1 MΩ: lectura 2,5·10/11 y desviación **−1/11 exacta** (el ejemplo del §8.10), a 10⁻³⁰ con `Fraction`; puntas flotantes (n1–n2) igual; página: divisor 1 kΩ/1 kΩ, desviación −500/(500+10⁷) | solo resistencia: ni capacidad de entrada ni ancho de banda; en AC el voltímetro real son 10 MΩ puros |
| amperímetro real | 5/(4 MΩ + 0,1 Ω) | en serie con el primer pin; transistores y demás multipolos se rehúsan |
| generador real | carga de 50 Ω → mitad exacta; 1 kΩ/1 kΩ → 5·1000/2050 | solo fuentes V (en serie con una I ideal no cambia nada); ni BW ni límite de corriente |
| copia, no edición | `to_storage()` del original idéntico antes y después; referencias y redes nuevas no chocan con R9 ni con `v1_gen` ya existentes | — |
| MF/MG | lazo K = 1000 con polos en 10 Hz, 10 kHz y 100 kHz: f₀dB, MF, f₋₁₈₀ y MG contra `mpmath.findroot` sobre la función analítica. Con 200 muestras/déc: 10⁻⁵ relativo en frecuencias y 10⁻⁴ ° / 10⁻⁴ dB en márgenes. Con 10/déc el error es mayor pero < 0,5° | la exactitud depende de la rejilla (interpolación entre muestras). Con H(jω) evaluable, `sim_ac.metricas` refina por bisección, pero la vista del laboratorio solo tiene la traza |
| GBW y referencia | polo único K = 100: f₋₃dB = fc·√(10^0,3 − 1) en forma cerrada, GBW = K·f₋₃dB, f₀dB = fc·√(K² − 1), pendiente −20 dB/déc exacta | con f₋₃dB a −3 dB (no −3,0103) la referencia queda 0,021 dB por debajo de la asíntota del polo: es la definición declarada |
| sin cruces / traza mala | sin caída de 3 dB, sin 0 dB ni −180°, sin fase, menos de dos muestras, frecuencias no crecientes: marcas `None` y aviso, nunca un número inventado | — |
| ventanas y RBW | ENBW en **forma cerrada** de cada ventana coseno, (a0² + Σaₖ²/2)/a0²: 1; 1,5; ≈ 2,004. Un tono centrado sale con su amplitud (2 → +6,02 dB, 10⁻⁹) con las tres ventanas. A medio bin, Blackman-Harris fuga > 40 dB menos que la rectangular lejos del pico. Al diezmar, Δf usa la fs efectiva | ventanas periódicas (las de `sim_fourier`); el RBW es el de la DFT, no el de un analizador de barrido |
| X-Y | dos senoides con desfase conocido (0°, 30°, 45°, 60°, 90°, −60°, 120°) y amplitudes distintas: sen(\|φ\| leído) contra \|sen φ\| a 10⁻³; con continua superpuesta da lo mismo; los pares son los del mismo instante | solo senoides de la misma frecuencia; da el **valor absoluto** (la elipse no dice el signo); asin está mal condicionado cerca de 90° (≈ 2° de error allí con 2001 muestras), por eso se compara el seno |
| diezmado | 6 recorridos aleatorios sembrados (20 000 muestras, abscisas repetidas e irregulares, picos aislados) × 8 consultas, contra **fuerza bruta**: los extremos del tramo visible se conservan exactos, cada muestra queda acotada por elegidos de su columna o de las contiguas, y hay una vecina a cada lado. Coste: ≤ 4·columnas + 8 puntos con 200 000 muestras | no es exacto a nivel de subpíxel (columna contigua); una curva que no es monótona en x no se diezma |
| zoom/pan | el tramo visible pasa de [0, 100] a un ancho 100/1,2 con el mismo centro tras «+»; el arrastre lo desplaza sin cambiar el ancho; «0» vuelve al encuadre; un `QWheelEvent` hace zoom; una curva pequeña da la misma geometría que `layout_plot` | el zoom es solo horizontal |
| 10⁶ puntos | `perf` (este contenedor, sin pantalla, 800×400, 40 fotogramas de zoom): **mediana < 1/60 s**. Medidas sueltas con el script de §5: mediana 13,0–14,4 ms, p90 30–31 ms, máximo ≈ 60 ms (60 fotogramas); `fijar` tarda 0,7–0,9 s (construir la pirámide) | el peor fotograma **no** cumple 60 fps: con la vista completa de una senoide densa Qt pinta tramos verticales largos. Sin medir en pantalla real ni en otra máquina |

**Mutaciones a mano** (restaurando desde copia; script en el scratchpad de la sesión, no en el repositorio): 23.

- 19 detectadas en la primera pasada.
- 3 sobrevivían y tienen ahora prueba:
  - el voltímetro siempre a tierra (se añadió el de puntas flotantes);
  - X-Y sin centrar y (se añadió el caso con continua);
  - sin las vecinas de borde (se endureció la aserción).
- 1 sobrevive: el nivel de partida de la pirámide cuatro veces más grueso. **No es equivalente** en los puntos elegidos (difieren en 85 de 150 consultas), pero cumple la misma garantía declarada, porque la comprobación de ancho en x baja igual. Es un ajuste de coste, no un defecto que las pruebas deban cazar.

**Defectos encontrados durante el trabajo:**

- zoom/pan sin conectar (previo; §1);
- `desviacion` dividía con 28 cifras (el contexto por defecto); ahora con 50, como el laboratorio. La prueba del −1/11 lo cazó.
- la primera pirámide tomaba el nivel por muestras, y con abscisas irregulares un bloque podía ocupar varias columnas. La prueba contra fuerza bruta lo cazó (3 de 6 semillas) y ahora se baja de nivel según el ancho en x.

**Cambios en lo existente**:

- `espectro_de_onda` tiene un parámetro `ventana` (por defecto, rectangular, con el mismo resultado de antes; hay prueba) y campos nuevos en `Espectro`.
- `ui/simulation.py`: el transitorio de demostración tiene dos canales; `_execute` acepta el realismo y devuelve `(resultado, comparación)` cuando corre el multímetro real; `_on_result` acepta las dos formas; el espectro se pide con `SpectrumPlot.fijar_onda`.
- `test_circuits_ci7_bode.py` y `test_circuits_ci7_asintotas.py`: contaban 2/3 curvas, 2 o 0 cursores y 6 filas; ahora la referencia de −20 dB/déc es una curva más (dos puntos: es una recta en log f, así que la tabla de datos gana 2 filas, no 64) y los cursores −3 dB/0 dB se suman a los de la banda. Las pruebas comprueban ahora los cursores «paso» por etiqueta.
- `lab/realismo.py` sin `getattr` (N-091 lo prohíbe en el laboratorio).
- `layout_plot` acepta `rapidas` (curvas diezmadas en float); sin ese argumento la geometría es la misma de antes.

## 4. Lo que queda abierto

| § | Ítem | Estado |
|---|---|---|
| — | CI de GitHub | **no ejecutada** |
| 8.9.3 | 60 fps en el peor fotograma; medida en pantalla real | no cumple / sin medir |
| 8.10 | capacidad de entrada del multímetro, sonda ×1 de ≈ 100 pF, BW del generador y del osciloscopio | C y sonda en la ola 17 (`-17.md`); BW en la ola 19 (`-19.md`) |
| 8.10 | importar medidas reales (CSV) con diagnóstico guiado | hecho en el Bode en la ola 18 (`-18.md`) |
| 8.9.1 | Nichols, histograma de MC y diagrama fasorial en la fila de CI-7 | Nichols en la ola 21 (`-21.md`), histograma en la 22 (`-22.md`) y fasorial en la 23 (`-23.md`); dispersión de MC en la 24 (`-24.md`); enlace fasorial–esquema en la 28 (`-28.md`), dentro de la vista del fasorial |
| 17.7 | tabla de datos de una curva de 10⁶ puntos (una fila por punto) | hecho en la ola 16 (`-16.md`): tabla virtual |

## 5. Comprobaciones ejecutadas

Local, Linux x86-64, Python 3.13, Qt `offscreen`. **No es CI.**

| Orden | Resultado |
|---|---|
| `python -m pytest -q -o addopts="" tests/test_circuits_ci7_reapertura.py` | 67 pasan (con la `perf`) |
| `python -m pytest -q -o addopts="" tests/test_circuits_ci7_*.py tests/test_circuits_barrido_jw.py` (antes de las pruebas nuevas) | 179 pasan |
| `tests/test_circuits_matriz_trazable.py` | 10 pasan (la matriz no cambia) |
| suite completa, `pytest -o addopts="" -q -p no:cacheprovider -m "not slow and not perf and not external"`, los 650 ficheros `tests/test_*.py` en 4 grupos en paralelo | 4337 + 4690 + 5370 + 4275 = **18 672 pasan**, 148 saltadas, 1 xfail, **6 fallos** míos: 5 pruebas antiguas del Bode que contaban curvas/cursores/filas exactos (`test_circuits_ci7_bode.py` ×4, `test_circuits_ci7_asintotas.py` ×1) y `test_f8n_lab_serde.py::TestSecurity::test_n091_forbidden_calls` (`getattr` en `lab/realismo.py`, prohibido en el paquete del laboratorio) |
| tras corregirlos: `tests/test_circuits_ci7_*.py`, `tests/test_f8n_lab_serde.py`, `tests/test_circuits_barrido_jw.py` | 276 pasan |
| los 14 ficheros que leen `CHANGELOG`, `docs/gates`, `CIRCUITS_LAB*`, la matriz, `TEST-SUITE` o `README` | 885 pasan |
| suite completa **después** de la corrección | no repetida |
| mutaciones a mano | §3 |

No ejecutados: las `slow`, las `external`, la CI de GitHub y la aplicación con pantalla real.
