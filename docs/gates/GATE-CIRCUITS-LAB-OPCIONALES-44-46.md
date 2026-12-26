# Gate: olas 44–46 — cuatro «opcionales» del spec de circuits

Fecha: 2026-11-14 · Rama `claude/elegant-lamport-s5i0jd`.

El spec (`CIRCUITS_LAB.md`) llama «opcional» a estos cuatro puntos. Ninguna matriz los inventariaba como hueco. Tras
la ola 43, un sondeo por grep no encontraba rastro de ellos en `src`:

| Spec | Qué pide | Ola |
|---|---|---|
| §7.4, MOSFET | «EKV simplificado (opc.)» | 44 |
| §9.5.2, corte | «inversión débil exponencial opcional: subumbral `I_D = I0·e^{(V_GS−V_t)/(nV_T)}`» | 44 |
| §17.7, tiempo | «el modo examen tiene cronómetro opcional y ampliable» | 45 |
| §18.2 / D12 | «KiCad `.kicad_sch` — importar (opcional, después)» | 46 |

## 1. Veredicto

**Los cuatro quedan hechos con los límites de §1.5.** No se ha visto nada en pantalla real y la CI de GitHub no corre.
El spec tiene más «opcionales» que no se han inventariado (§3).

### 1.1 EKV en el motor (ola 44, `mna/mosfet.py`)

El MOSFET admite un segundo modelo con el parámetro de texto `Model = "EKV"`. Su juego de parámetros es exactamente
`{polarity, Model, Kp, Vto, N, Ut}`, con `N ≥ 1` (factor de pendiente) y `U_T > 0` (tensión térmica). Con las tensiones
referidas al sustrato:

```
V_P = (V_GB − V_to)/N
I_F = ln²(1 + e^{(V_P − V_SB)/2U_T}),   I_R = ln²(1 + e^{(V_P − V_DB)/2U_T})
I_D = I_S·(I_F − I_R),                  I_S = 2·N·K_p·U_T²
```

- Es una sola expresión para inversión débil, moderada y fuerte. g_m, g_ds y g_mb son analíticas.
- `ln(1 + e^x)` se calcula sin cancelación: `x + ln(1 + e^{−x})` si x > 0, y la serie si `e^x < 10⁻⁴`. En inversión
  débil profunda `1 + e^x` se redondearía a 1, y una V_GS enorme desbordaría `e^x`.
- **Regiones**:
  - `weak_inversion` si V_GS ≤ V_th = V_to + (N−1)·V_SB;
  - `saturation` si V_DS ≥ V_ov/N;
  - `triode` en otro caso.
- Lo usan sin más cambios el Newton de DC, la pequeña señal (las conductancias salen de la misma función), el OP por
  dispositivo y la hipótesis de región de `sim_op`, que comprueba las desigualdades del EKV y no las del nivel 1.
- La procedencia lo dice (`model: EKV-simplified`, y `N` y `Ut` por dispositivo).
- **Falla cerrado**:
  - (desde 2026-12-26 ya se calcula, ver `tests/test_circuits_ci7_ola44_ekv.py`; lo que sigue es de su fecha) la sensibilidad respecto a un parámetro del MOSFET EKV da `UNSUPPORTED`, porque las derivadas de
    `sensitivity.py` son del nivel 1; la de otros parámetros sí se calcula;
  - la exportación SPICE no escribe una tarjeta `LEVEL=1` falsa: avisa de que no hay equivalente. El EKV de ngspice
    es otro modelo, con otros parámetros.
- **El nivel 1 no cambia**: el mismo código, los mismos seis parámetros y la misma procedencia (lo comprueba una
  prueba).
- **Editor**: el MOSFET tiene un campo «Modelo» (L1/EKV). El servicio deja solo los parámetros del modelo elegido.

**Defecto previo encontrado y corregido.** Al editar una pieza, los desplegables (polaridad, modelo) empezaban siempre
por la primera opción. Guardar un PMOS o un PNP sin tocar el desplegable lo convertía en NMOS o NPN. Ahora el
desplegable empieza por el valor actual (`ui/circuits.py::_sch_edit`).

### 1.2 Subumbral (ola 44, `dispositivos_ext.calc_mos_subumbral`)

Calculadora `CI-CALC-mos-subumbral`, en el laboratorio CI-9 como «MOS en inversión débil»:

- resultados: `I_D = I0·e^{(V_GS−V_t)/(n·V_T)}`, la pendiente `S = n·V_T·ln 10` por década, `g_m = I_D/(n·V_T)`,
  `g_m/I_D` y las décadas por debajo del umbral;
- dominio: exige V_GS < V_t y avisa de la inversión moderada si V_GS está a menos de 4·n·V_T del umbral;
- **segundo camino**: el EKV del motor, otro código, en inversión débil profunda con N = n y U_T = V_T, que debe dar
  la misma S y `g_m/I_D·n·V_T = 1` a 10⁻⁷. Si no cuadran, el sello es DIFIERE.

### 1.3 Cronómetro del modo examen (ola 45)

El modo examen que existe en circuits es el modo de reproducción «Examen» de la página Transformar (§6.10). El
modo examen de ejercicios con corrección (§10.24) es de CI-13, sin empezar. El cronómetro se pone en el que existe y
su reloj vive en el dominio (`circuits/cronometro.py`, sin Qt y con el reloj inyectado), para poder reutilizarlo:

- **opcional**: una casilla, apagada por defecto; solo se ve en el modo examen;
- **ampliable**: +5 min o +25 % del tiempo inicial, las veces que haga falta, también después de agotarse;
- **pausa**: el tiempo en pausa no cuenta, y salir del modo examen lo pausa;
- **nunca bloquea**: al agotarse dice «tiempo agotado hace m:ss · puedes seguir; amplía si lo necesitas» y no
  desactiva nada (§17.7: «ninguna operación depende del tiempo de reacción»). Cada control tiene nombre accesible.

**Defecto encontrado y corregido durante la ola.** `formatea` redondeaba hacia abajo lo que quedaba (0,2 s salía
«0:00» antes de agotarse), porque `//` de `Decimal` trunca hacia cero. Ahora redondea hacia arriba (`ROUND_CEILING`).

### 1.4 Importar KiCad (ola 46, `circuits/importa_kicad.py`)

- **Qué lee**: un `.kicad_sch` de KiCad 6/7 de **una hoja** se convierte en un `Circuit`. Lee el texto y no ejecuta
  nada (§19).
- **Piezas**: R, C, L, D (también LED), BJT, MOSFET y fuentes V/I. Los pines de R, C, L y las fuentes se emparejan por
  número; los de D (`A`/`K`), BJT (`B`/`C`/`E`) y MOSFET (`G`/`D`/`S` y `B` si lo hay) por el **nombre** del pin.
- **Valores**: «10k», «4k7», «1R5», «2M2», «100n», «2.2uF», «dc 5».
- **Posiciones**: las de la biblioteca embebida en el fichero.
  - La convención de giro y espejo se **fijó con KiCad**: Y invertida, giro antihorario y luego espejo. Se probaron
    cuatro candidatas en las 12 orientaciones con un pin asimétrico, y solo una cuadró en todas.
- **Conexiones**: las reglas también se fijaron con `kicad-cli` 7.0.11, que no es lo que uno supondría:
  - se unen los puntos que coinciden;
  - una **etiqueta** se une al cable sobre el que esté, en cualquier punto;
  - un pin o un extremo de cable en el interior de otro cable **no** se unen;
  - una `junction` sobre dos cables sin partir **no** los une.
- **Nombres de red**: GND y similares pasan a `0`; luego van la alimentación, la etiqueta global y la local; si no, `N1…`.
- **Referencias**: un MOSFET «Q1» pasa a «M1», porque el motor pide la letra del tipo; se dice, y la referencia de KiCad
  queda en los metadatos.
- **Modelos**: D, BJT y MOSFET reciben los parámetros por defecto del editor, porque KiCad no trae modelo; se dice.
- **Falla cerrado**: con un símbolo desconocido, una hoja jerárquica, un símbolo de varias unidades o un valor que no
  se entiende, no se importa nada, salvo con `parcial=True`, que avisa de lo que deja fuera.
- **Editor**: botón «Importar KiCad…» que crea un circuito nuevo sin pisar uno existente.

### 1.5 Límites declarados

- **EKV**:
  - modelo de canal largo, sin modulación de canal (λ), saturación de velocidad, degradación de movilidad ni cargas
    ni capacidades;
  - el efecto cuerpo es solo el de `N`, constante;
  - no hay sensibilidad respecto a sus parámetros, no tiene tarjeta SPICE y el trazador de curvas no lo ofrece;
  - no se ha contrastado con un EKV de referencia externo; los oráculos son la fórmula con `mpmath`, el nivel 1 y la
    pendiente de libro.
- **Subumbral**: `I0` es un dato y no se ajusta a la rama cuadrática; se supone V_DS ≫ V_T.
- **Cronómetro**: solo está en el modo examen de la página Transformar; no hay modo examen de ejercicios (CI-13).
- **KiCad**:
  - sin hojas jerárquicas, buses, símbolos de varias unidades (amplificadores operacionales), zéner, puentes ni
    modelos SPICE de los campos `Sim.*`;
  - la posición en el lienzo es aproximada (mm/2,54);
  - las reglas de conexión son las de `kicad-cli` 7.0.11 al leer el fichero; no se ha probado con otras versiones ni
    con ficheros guardados por el editor de KiCad. Todos los ficheros los escribió la prueba.

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola44_ekv.py` | **17** |
| `test_circuits_ci7_ola44_subumbral.py` | **5** |
| `test_circuits_ci7_ola45_cronometro.py` | **5** |
| `test_circuits_ci7_ola46_kicad.py` | **48** (40 son esquemas aleatorios contra KiCad) |
| **Total** | **75** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| EKV, corriente y derivadas | La fórmula escrita en la prueba con `mpmath` a 60 cifras: 150 polarizaciones aleatorias, I_D a 10⁻⁴⁰ y g_m, g_ds, g_mb con `mpmath.diff` a 10⁻³⁰. Inversión débil profunda (I_D < 10⁻²⁰) con error relativo de 10⁻⁴⁰ |
| EKV frente al nivel 1 | Con N = 1 en inversión fuerte, la misma región y una diferencia por debajo de la cota de la cola `e^{−x}`. g_m a 10⁻⁹ |
| Pendiente subumbral | S = N·U_T·ln 10 con la corrección de orden e^x acotada, y el factor 1 − e^{−V_DS/U_T} |
| Simetría | cambiar D y S cambia el signo; el PMOS es el espejo; la jacobiana suma 0 por filas |
| Newton | KCL en el punto de trabajo con la corriente de `mpmath` (10⁻³⁵) |
| Regiones | Hipótesis de región en cuatro puntos. Uno está entre V_ov/N y V_ov: saturación en el EKV, triodo en el nivel 1 |
| Pequeña señal | g_m de la pequeña señal igual a la derivada de `mpmath` |
| Subumbral | 60 casos aleatorios contra `mpmath` (I_D 10⁻⁴⁰, g_m 10⁻³⁵, S exacta entre dos puntos). Valores de libro: 59,5 y 89,3 mV/déc. El sello cae a DIFIERE si se estropea el EKV del motor |
| Cronómetro | Reloj falso movido a mano: pausas, ampliaciones antes y después de agotarse, exceso, «arrancar dos veces no reinicia» y el redondeo hacia arriba. En la página: visible solo en examen, apagado por defecto, nada bloqueado al agotarse, la pausa al salir del modo y los nombres accesibles |
| KiCad | **`kicad-cli` 7.0.11** sobre los mismos ficheros: la partición de los pines en redes coincide y los nombres de red también (`GND` → `0`, `/x` → `x`). Casos: divisor a mano (que además se resuelve: V(out) = 5·4,7/14,7 exacto), transistores y diodos en 8 orientaciones con etiquetas globales y locales, cables en T, cruces y alimentación, y **40 esquemas aleatorios** con giros, espejos, cables en L (pasan sobre pines) y etiquetas repetidas. Cada pin propio es el pin de KiCad con ese nombre. Falla cerrado en 9 entradas malas. Del editor al proyecto, de extremo a extremo |

**Mutaciones a mano: 52 diseñadas, 52 ejecutadas, 52 detectadas**:

- 26 en el EKV, el subumbral y el editor;
- 10 en el cronómetro;
- 16 en el importador.

En la primera pasada **sobrevivieron 8** y una no se pudo aplicar (su texto tenía otra sangría):

- **la serie de `ln(1+u)`**: faltaba una prueba de precisión relativa en inversión débil profunda;
- **la rama `x > 0`**: faltaba una V_GS enorme;
- **la sensibilidad**: la prueba miraba nombres de estado que no existen;
- **el borde V_ov/N**: faltaba el caso entre los dos bordes;
- **«arrancar dos veces»** y **el exceso negativo**: faltaban esos casos;
- **la polaridad del MOSFET importado** y **el orden de los pines del BJT**: la comparación con KiCad era por número
  de pin, no por nombre.

Se añadieron esas pruebas y ahora se detectan todas. El script está en el bloc de notas de la sesión y no se versiona.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real: el campo «Modelo», el cronómetro ni el botón de KiCad.
- El EKV no se ha contrastado con otro simulador.
- La importación de KiCad no se ha probado con esquemas reales guardados por el editor de KiCad, solo con ficheros
  escritos por la prueba y leídos por `kicad-cli`. KiCad (`kicad-cli`) se instaló en el contenedor solo para las
  pruebas; sin él, las que lo usan se saltan.
- El spec tiene más «opcionales» sin inventariar. Entre otros: fuente `NOISE`, correlación de tolerancias, acoplo
  térmico, optimizador, Varshni, Caughey-Thomas, β(I_C), r_bb′, LTspice `.asc` y Falstad, la flecha de correspondencia
  y los fantasmas. Algunos tienen código, según el grep, pero nadie ha comprobado que cumplan el spec.
- La CI de GitHub no se ejecutó.

## 4. Comandos

```
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola44_*.py tests/test_circuits_ci7_ola45_*.py tests/test_circuits_ci7_ola46_*.py -q -o addopts="" -p no:cacheprovider
```
Resultado observado: 75 pasan, con `kicad-cli` 7.0.11 instalado.

Batería amplia (local, no CI). Se tomaron todos los `tests/test_circuits_ci7_*.py` y los ficheros que tocan el MOSFET,
el motor no lineal, `sim_op`, SPICE, la sensibilidad, la pequeña señal, el editor, la página Transformar, CI-9, las
calculadoras de dispositivos y la ventana principal: 281 ficheros, con `-m "not slow and not perf and not external"`.

- **Primer intento**, en un solo proceso: se cayó al 60 % por un **fallo de segmentación de Qt**. Un hilo trabajador
  del laboratorio virtual (`ServiceWorker`) estaba recogiendo basura durante
  `test_e03_explainable_engineering.py::test_e03_g02_…`; la pila no pasa por nada de estas olas.
- **Se repitió en 8 trozos**, cada uno en un proceso: **7474 pasan, 2 fallan**, 119 saltadas y 684 deseleccionadas. El
  trozo 3 acabó con todas sus pruebas en verde, pero el proceso salió con el código 139 (fallo de segmentación al
  cerrar, sin traza de Python). El trozo 8 se paró por el límite de tiempo y se repitió entero: 1908 pasan.
- **Los dos fallos**:
  - `test_f15_018_architecture_edges`: la interfaz no puede importar `infrastructure`, y el escritor MAT de la ola 43
    estaba en `infrastructure/mat5.py`. Es un **defecto de la ola 43**: su batería no incluía esa prueba. Se movió a
    `domain/circuits/circuits/mat5.py`, porque es puro (solo construye bytes).
  - `test_el_documento_generado_esta_al_dia`: había que regenerar `CIRCUITS_MATRIX.md`
    (`python tests/circuits_matriz_logica.py --write`).
  - Tras corregirlos, esas dos pruebas más las de MAT y exportación dan 34 pasan.
- **Antes de los trozos**, una pasada por 23 ficheros sospechosos encontró dos fallos más, también corregidos:
  - `test_f8m_analysis::test_m045_security_ast_scan`: el escaneo de seguridad prohíbe `getattr` en `mna/`, y la
    sensibilidad lo usaba; ahora es `p.model == "EKV"`;
  - la prueba de inversión débil profunda: otras pruebas de la misma sesión cambian `mpmath.mp.dps` global, y el
    oráculo bajaba de precisión. Ahora la precisión se fija por prueba (`mpmath.workdps(60)`), también en los
    ficheros de la ola 43.

**No** se ejecutó la suite completa, ni `slow`/`perf`/`external`, ni la CI de GitHub. No se ha investigado el fallo de
segmentación de Qt: aparece en pruebas de otras partes, pero no se ha demostrado que exista también sin estos cambios.
