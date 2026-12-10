# CI-9 · Validación de ejercicios reales de DE y CA contra el motor

Fecha: 2026-12-07 · Protocolo: `PROTOCOLO.md` · Detalle por colección en `<COLECCION>/CATALOGO.md` e `INFORME.md`.

Primera pasada en paralelo, cuatro subagentes, uno por colección, con un máximo de 15 casos cada uno. **No es la colección completa**: es una muestra acotada para medir el terreno.

## Recuento global

| Colección | Intentados | Coinciden | Parciales | No soportados | Excluidos | Discrepan |
|---|---:|---:|---:|---:|---:|---:|
| EHU_DE (UPV/EHU) | 14 | 4 | 4 | 6 | 0 | 0 |
| UMA_DE (Universidad de Málaga) | 10 | 3 | 3 | 4 | 0 | 0 |
| UVIGO_DE (Universidade de Vigo) | 5 | 3 | 0 | 1 | 1 | 0 |
| CA_UNR (CA: UNR, EHU, UVigo, UCA) | 15 | 2 | 0 | 2 | 11 | 0 |
| **Total** | **44** | **12** | **7** | **13** | **12** | **0** |

Solo los 12 casos «coincide» cuentan como resueltos por el motor; los parciales no. Un conjunto que coincide valida esos ejercicios, no el motor en general.

## Defectos reales del motor (reproducidos por los subagentes)

1. **`calc_is_diodo` lanza `DivisionByZero`** al calcular `rd` en polarización inversa grande (EHU).
2. **Sellado del OP con corriente y potencia nulas**: aborta con `InvarianteRota` porque el balance relativo no tolera potencia bruta cero (UMA-05, `VI = 0 V`).

Los casos están en los catálogos; no se ha tocado código (`git status`: ninguna modificación en `src/`).

## Carencias del motor (consolidadas, sin implementar)

Cada una tiene su evidencia en el `INFORME.md` de la colección. Las dos únicas que eran **defectos** (rd del diodo en inversa y sellado del OP con potencia nula) están corregidas y con test de regresión desde el 2026-12-07.

### Diodo y modelos a tramos
- Diodo con modelo de tensión umbral (`Vγ`, `Rd`) no representable en el solver no lineal, que exige `Is`, `n`, `Vt`; tampoco LED con `Vγ`.
- `tramos` no admite mezclar diodos `Vγ` con MOS o BJT, ni devuelve potencias.
- No hay extracción de parámetros del diodo (`m`, `I0`, `Vγ`, `Rf`) desde puntos I-V. (2026-12-10: `calc_diodo_ajuste`; EHU-DIO-13 discrepa solo en `I0`.)
- (2026-12-10) EHU_DE: los casos coincidentes ya tienen prueba de regla 11; EHU-DIO-02b y EHU-DIO-05 coinciden (`calc_is_diodo` con `tau_n`/`tau_p` y `fraccion_electrones`).

### BJT
- BJT a tramos en circuito (`VBEon`, `β`, `VCEsat`): el solver exige Ebers-Moll con `Is`.
- Cadena γ, αT, α, IC0 incompleta (solo βF, y difiere 5,9× de la solución oficial). (2026-12-10: `calc_bjt_componentes` con anchuras finitas; en EHU-BJT-06 coinciden `γ`, `αT`, `α`, `I_C0`, y `β` discrepa: 179,75 frente a 180,94.)
- (2026-12-10) Inversión del Gummel a dopados: `calc_bjt_gummel`; MIT-612-07 coincide.
- Política de diseño rígida (`V_E = V_CC/10`, `I_2 = 10·I_B`) frente a otros criterios de diseño.
- Sin efecto Early en la corriente: `calc_espejo` usa `VA` solo para `Rout` y Ebers-Moll no tiene `VA`. (2026-12-10: `calc_espejo(…, vbe=)` lo aplica a la corriente; el BJT a tramos sigue sin `VA`. Desde la misma fecha el BJT del solver no lineal admite Gummel-Poon de continua (`Vaf`, `Var`, `Ikf`, `Ikr`, fugas), contrastado con ngspice en ocho circuitos; ningún ejercicio oficial lo valida todavía.)

### MOS
- MOS de vaciamiento (`Vto < 0`): lo rechazan el modelo nivel 1 y `calc_inversor_mos`.
- ~~`calc_mos_canal` exige μ y `calc_mos_estructura` no acepta carga de óxido junto a φm~~ (2026-12-10: `mu=None`; `phi_p` y `qox`).
- El inversor CMOS del motor ata ambas puertas.
- `gm` incluye `(1+λVDS)` frente a la convención del curso (documentado; no es un error de cálculo).

### JFET
- JFET + diodo por tramos; fuente de corriente JFET con rango de cumplimiento y límites de potencia. (2026-12-10: `calc_jfet_fuente_corriente`, la serie R + diodo (Vγ, Rf) + JFET autopolarizado con el rango de U_E por saturación, V_DS,max y potencias; UVIGO-DE-02 coincide. Sigue sin haber un solver general que combine JFET y diodo por tramos. UVIGO-DE-01, 03 y 04 tienen ya prueba de regla 11: `tests/test_circuits_uvigo_de_oficial.py`.)
- Diseño inverso de JFET y ganancia de pequeña señal JFET como salida. (2026-12-10: diseño de la autopolarización, `calc_jfet_diseno`; EHU-FET-01 discrepa solo en `RS`, 312 frente a 320 Ω.)

### Semiconductores
- Generación-recombinación en volumen y superficie; transitorio de exceso. (2026-12-10: en volumen con G y τ uniformes, `calc_exceso_portadores`; EHU-SEM-03 coincide. Con contactos óhmicos, S = ∞, `calc_barra_iluminada_contactos`; EHU-SEM-09 coincide. Con S finita en cada contacto, también desde el 2026-12-10, pero sin ejercicio oficial que lo valide.)
- (2026-12-10) Diseño inverso del regulador zéner: `calc_zener_diseno`; EHU-DIO-10 coincide.
- ~~Inversa resistividad → dopaje~~ (2026-12-10, `calc_dopado_desde_resistividad`: MIT-612-04 coincide, EHU-SEM-04 parcial). Sigue sin soporte la movilidad leída de gráficas.
- ~~`calc_portadores`: `ni(T)` directa y fracciones de ionización parcial~~ (2026-12-10: `calc_portadores_ionizacion`; EHU-SEM-02 discrepa en una celda de 20).
- ~~`calc_resistencia_barra`: fotorresistencia intrínseca (dopaje 0 y movilidades del enunciado)~~ (2026-12-10: `calc_fotorresistencia`; EHU-SEM-06 coincide).

### Lógica y análisis
- Familias lógicas (niveles, márgenes, fan-out, consumo), incluida RTL.
- Resolución inversa desde medidas.
- Análisis simbólico por regiones (`vo(vi)` e intervalos de validez).

### CA
- PLL: síntesis con divisores/mezcladores, filtro polo-cero (PI), tiempo de captura y error de fase.
- Convertidores: diseño inverso (bits↔resolución, `Vref`, reloj del SAR).
- Estabilidad: síntesis de la red de compensación `β(s)`.
- Osciladores: criterio de Barkhausen automático (cruces de fase).
- Tabla de AO contrastados sin el LF155; falta un montaje de AO ideal genérico para el Sallen-Key.

### Diseño inverso general
- `calc_rc_tau`/`calc_filtro_rc` no despejan `R`; no hay `gm → IC` ni `gm`/`fB → W`/`ID` del MOS.
## Qué queda pendiente

- **UMA**: índice de los 15 exámenes con ejercicios sin intentar en `UMA_DE/INFORME.md`.
- **EHU**: muchos ejercicios esconden el circuito en figuras rasterizadas; quedan listados sin transcribir.
- **Colecciones no intentadas todavía**: MIT 6.012, Berkeley EE 105 y los materiales de CA de PLL/convertidores/ruido (no descargados en esta sesión).

## Material

`docs/labs/ci9_ejercicios_reales/` contiene el protocolo y una carpeta por colección con catálogo, informe y netlists. Los PDF de las fuentes están en `C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf` y el catálogo de enlaces en `docs/labs/_cierre_2026-12-07/EJERCICIOS_DE_CA.md`.

## Segunda tanda (2026-12-08)

Cinco subagentes más. **67 ejecuciones**, de las cuales **11 son revisiones** de casos de la primera tanda (10 de EHU y UMA-05a), así que no son casos únicos.

| Colección | Casos | Coinciden | Discrepan | Parciales | No soportados | Excluidos |
|---|---:|---:|---:|---:|---:|---:|
| EHU_DE_2 (10 revisiones + 5 nuevos) | 15 | 1 | 0 | 6 | 8 | 0 |
| UMA_DE_2 (exámenes 7-11, 1 revisión) | 11 | 1 (+1 rev.) | 0 | 0 | 9 | 0 |
| UMA_DE_3 (exámenes 12-16) | 12 | 0 | 0 | 2 | 9 | 1 |
| MIT_612 (6 exámenes con solución) | 15 | 8 | 1 | 3 | 3 | 0 |
| CA_EXTRA (PLL, convertidores, ruido, estabilidad) | 14 | 1 | 0 | 2 | 8 | 3 |
| **Total** | **67** | **11 (+1 rev.)** | **1** | **13** | **37** | **4** |

### Validación de las dos correcciones del motor

- **`calc_is_diodo` en inversa**: `EHU-DIO-02b` pasa de no soportado a **coincide** (−9,872616·10⁻¹¹ A frente a −9,86·10⁻¹¹ A oficiales).
- **Sellado del OP con potencia nula**: `UMA-05a` (antes parcial) ahora **coincide**: `vo = 5 V`, `P = 0`.

### Discrepancia diagnosticada

`MIT-612-15` (ganancia de un inversor CMOS): el motor da Av = −8,33 y la solución oficial −6,6. No es un error de cálculo: el motor usa `gm = 2·ID·(1+λVDS)/(VGS−VT)`, coherente con Shichman-Hodges, y la solución oficial desprecia el factor `(1+λVDS)`. La terminación de 1 GΩ del netlist es una ayuda numérica declarada (< 0,01 % de efecto), no un elemento del enunciado.

### Lectura

- La mejor cosecha es la de **MIT 6.012** (8 de 15): son problemas de circuito y el motor está fuerte ahí.
- Las colecciones con más peso de física del dispositivo o de modelos a tramos (UMA, PLL, MOS de vaciamiento) siguen dando mayoría de «no soportado».
- Los «parciales» no cuentan como resueltos; los «excluidos» son por falta de respuesta oficial.

## Revisión 2026-12-08: BJT a tramos (`tramos_bjt`)

Nuevo módulo `academic_core.domain.circuits.circuits.tramos_bjt`: BJT con el modelo a tramos de los
enunciados (`VBEon`, `β`, `VCEsat`; sin `Is`), en el mismo circuito que diodos `Vγ`, con
enumeración exhaustiva de estados, característica de transferencia exacta por tramos,
lecturas de corrientes y potencias, y `niveles_logicos` (criterio de rupturas). Las tablas de
arriba son históricas y no se reescriben; esta revisión cambia:

| Caso | Antes | Ahora |
|---|---|---|
| UMA-01 | no soportado | **coincide** (15 magnitudes + estados) |
| UMA-04 | no soportado | **coincide** (niveles, NM, punto en 1.5 V, valor lógico) |
| UMA-11 | no soportado | **parcial** (9 magnitudes; `PCC` no soportado) |
| UMA-15 | no soportado | **coincide** |
| UMA-17 | no soportado | **coincide** |
| UMA-20 | no soportado | **coincide** |

Prueba: `tests/test_circuits_tramos_bjt_oficial.py` (45 magnitudes contra la cifra impresa, a
media unidad de su última cifra). Siguen sin soporte en UMA los casos con MOS de
empobrecimiento (`Vto < 0`), MOS junto a diodos a tramos y los problemas inversos.

## Revisión 2026-12-08 (2): MOS de vaciamiento y MOS con diodos/BJT a tramos

- El nivel 1 admite umbral con signo (`Vto ≤ 0`: MOS de vaciamiento). El importador SPICE lleva
  `Vto = VTO` (NMOS) o `−VTO` (PMOS), que en los de acumulación es `|VTO|` como antes. El EKV
  sigue exigiendo `Vto > 0`.
- `tramos_bjt.solve_piecewise_bjt` acepta MOS de nivel 1 en el circuito: enumera diodos y BJT
  y resuelve cada estado con el OP no lineal de CI-6 (Newton con rescates; no exacto, holguras
  con tolerancia 1e-15). El verificador del OP admite ahora la fuente controlada F.
- Contraste independiente: ngspice 42 en 4 circuitos con MOS de vaciamiento (≤ 1e-5 V), y a
  mano UMA-02, 08 y 14 (mismos `vo` e `i(VDD)`).

| Caso | Antes | Ahora |
|---|---|---|
| UMA-02 | no soportado | **coincide** |
| UMA-08 | no soportado | **coincide** |
| UMA-14 | no soportado | **coincide** (`3 − √7` a 1e-20; `PDD = 500 µW`) |
| UMA-16 | no soportado | **parcial** (tabla de `vo`; «función NOR» no) |
| UMA-18 | no soportado | **parcial** (ídem) |
| UMA-19 | no soportado | **coincide** |
| UMA-DE3-04 | no soportado | **coincide** |
| UMA-DE3-06 | no soportado | **parcial** (apartado a; el rango del LED necesita la característica) |
| UMA-DE3-10 | no soportado | **discrepa** (4 coinciden; `IDD` y `P(MN)` de (a) no casan con lo impreso) |
| UMA-DE3-12 | no soportado | **coincide** |

Prueba: `tests/test_circuits_mos_tramos_oficial.py` (40 magnitudes coinciden; 2 discrepancias
como `xfail` estricto; 3 no soportadas; 1 excluida con motivo).


## Revisión 2026-12-09: problemas inversos (`inverso_tramos`)

Nuevo módulo `academic_core.domain.circuits.circuits.inverso_tramos`, con dos entradas:

- **`despeja_fuentes`**: valores de fuentes V o I desconocidas a partir de medidas (tensiones
  entre nodos, corrientes de R, fuentes y diodos), con diodos y BJT a tramos.
  - Es exacto. Se enumeran los estados; en cada uno las medidas son afines en las incógnitas, y
    el sistema se resuelve con eliminación gaussiana en `Fraction`.
  - Los estados en que las medidas no fijan las incógnitas se declaran indeterminados, no se
    elige una solución.
  - El circuito con las fuentes despejadas se resuelve de nuevo desde cero, como segundo camino.
  - Pruebas con fórmulas cerradas y diferenciales, en `tests/test_circuits_inverso_tramos.py`.
  - Validación oficial: UMA-DE3-01, 08 y 11, con las figuras transcritas el mismo día del PDF que
    aportó el usuario (ver la tabla).
- **`identifica_parametros`**: parámetros del modelo a tramos (`β`, `VBEon`, `VCEsat`…), o el
  valor de una R o fuente, a partir de especificaciones lógicas (`VOH … LS` y relaciones como
  `NMH = 4·NML`).
  - Usa Newton sobre la característica exacta y busca la fracción sencilla que anula
    exactamente los residuos. Si no la encuentra, da el residuo, que debe ser ≤ 1e-9.
  - Devuelve una solución; **no prueba que sea la única**.

| Caso | Antes | Ahora |
|---|---|---|
| UMA-12 | no soportado | **coincide** (9 magnitudes exactas: niveles, `NM`, `VBEon`, `VCEsat`, `β` y `RC` por el consumo estático) |
| UMA-11 | parcial | **coincide** (`PCC = 12 mW` con `consumo_estatico`) |
| UMA-09 | parcial | **coincide** (potencias con `balance_potencias`) |
| UMA-DE3-05 | parcial | **coincide** (corrientes de rama y potencias con `solve_piecewise_bjt`) |
| UMA-DE3-07 | parcial | **coincide** (`Rx` con `despeja`, la R sustituida por una fuente de corriente incógnita; Thévenin/Norton sobre esa `Rx`) |
| UMA-DE3-01 | no soportado | **coincide** (fuentes despejadas, corrientes y balance de potencias) |
| UMA-DE3-08 | no soportado | **coincide** (ídem, con el diodo en corte) |
| UMA-DE3-09 | no soportado | **coincide** (modelo identificado de los niveles medidos; cadena RTL con LED) |
| UMA-DE3-02 | no soportado | **discrepa** (6 coinciden, fan-out `n = 36` incluido; `VBEon` impreso 0.662 frente a `VIL` = 0.622) |
| UMA-DE3-11 | no soportado | **discrepa** (4 coinciden; `P(vi)` impreso 9.9 µW por una resta mal hecha en la solución; motor 10.8 µW) |
| UMA-DE3-06 | parcial | **coincide** ((b) `Vi < 0.8 V` con `caracteristica_bjt`, que ahora aparta los MOS que no cambian el resto) |
| UMA-16 | parcial | **coincide** (función **NOR** con `tabla_verdad`) |
| UMA-03 | parcial (sin prueba) | **coincide** (intervalo de regiones con `intervalos_regiones`, numérico; (b) en los puntos del motor) |
| UMA-05 | parcial (sin prueba) | **coincide** (los dos puntos; ya se había revisado como UMA-21 pero no tenía prueba) |
| UMA-18 | parcial | **coincide** (ídem) |

Además, en `tramos_bjt`:

- `SolucionTramosBJT.balance_potencias()`: la potencia consumida y la aportada, y qué elementos
  aportan;
- `consumo_estatico`: la potencia de la alimentación con la entrada a `VOL` y a `VOH`. Es la
  definición de las soluciones de la UMA (págs. 64 y 74): la potencia de `VCC` con la salida a 0
  lógico;
- `fan_out`: el máximo número de puertas idénticas en la salida, con las copias enumeradas en el
  mismo estado (límite declarado);
- `caracteristica_bjt` con MOS: los aparta cuando no pueden cambiar ninguna tensión del resto (su
  puerta no lleva corriente en DC, nivel 1; sus D/S/B solo tocan nodos propios o fijados por una
  fuente ideal a masa) y calcula la característica exacta sin ellos. Cada tramo se contrasta
  además con el circuito completo por el OP no lineal (tolerancia 1e-15); un tramo que el OP no
  resuelve queda declarado «sin contrastar» (`sin_contrastar_mos`), no contrastado. Si los MOS
  no se pueden apartar, se sigue rechazando;
- `tabla_verdad`: resuelve la puerta con cada combinación de entradas a nivel bajo o alto y
  nombra la función (BUFFER, NOT, AND, OR, NAND, NOR, XOR, XNOR). La salida se lee en lógica
  positiva con sus dos niveles (el criterio de las soluciones de la UMA) o con un umbral dado.
  Con un solo nivel o más de dos, o con una fila ambigua (otro estado consistente con otro
  bit), no nombra la función y da el motivo.

- `intervalos_regiones`: intervalos de la entrada con unas regiones de MOS (o estados de
  diodos y BJT). Muestrea, y biseca cada frontera hasta 1e-9. No es exacto ni exhaustivo: un
  intervalo más estrecho que el paso puede perderse. Un punto que el OP no resuelve no cuenta
  como sí ni como no, y el corchete queda declarado como ancho.

Hallazgo: UMA-03 y UMA-05 no tenían ninguna prueba de regla 11 en el repositorio; sus estados se
apoyaban en ejecuciones anotadas en el catálogo. Ahora la tienen.

Límite encontrado de paso (2026-12-09), tratado el 2026-12-10: dos BJT saturados con colector y
emisor en paralelo dejan dos fuentes `VCEsat` en paralelo; el MNA es singular y antes el estado se
descartaba (`ModeloInconsistente` en un NOR RTL de dos transistores con las dos entradas altas).
Ahora un lazo de fuentes **compatible** (KVL exacta) se resuelve: se quita la fuente que cierra el
lazo, las tensiones salen del resto (MNA exacto) y su corriente queda libre. Cada condición del
estado es afín en ella, así que el intervalo de repartos válidos es exacto
(`SolucionTramosBJT.reparto_indeterminado`, p. ej. `{"Q1.C": (mín, máx)}`). Esas corrientes no se
dan como número: `corriente()` y `potencia_absorbida()` lo rechazan. Un lazo con KVL contradictoria
se refuta. Desde el mismo 2026-12-10 se tratan hasta 4 lazos a la vez (varias corrientes libres):
el rango de cada corriente sale exacto por eliminación de Fourier–Motzkin. Con más lazos, o con
fuentes controladas en el lazo, el estado queda **sin resolver** (no refutado). Pruebas en
`tests/test_circuits_tramos_bjt.py`: dos y tres BJT con β que limita o no (fórmula cerrada), KVL
contradictoria, dos y tres diodos iguales, un diodo con una fuente del mismo valor, seis diodos
(por encima del tope). La eliminación se contrasta con `scipy.optimize.linprog` en 150 poliedros
aleatorios de 2 y 3 variables (tolerancia 1e-7), y una mutación de la eliminación hace fallar 11
pruebas.
Solo se ha probado en esos circuitos hechos a mano, con el resultado deducido a mano; no hay ningún
ejercicio oficial que lo use.

Activa inversa (2026-12-10): `ModeloBJTTramos(beta_r=…)` añade el estado `INVERSA`
(`V_BC = V_BC,on`, `I_C = −(β_R + 1)·I_B`) y extiende la saturación a la saturación inversa,
para que las regiones encajen sin huecos (un barrido de 81 puntos da siempre un solo estado).
Sin `beta_r` el motor sigue fallando cerrado. Ninguna colección transcrita tiene un ejercicio
oficial con activa inversa, así que solo está probada con circuitos y valores hechos a mano.

`identifica_parametros` admite además el objetivo de consumo y R proporcionales (`RBB/RC`
constante). Con el PDF se revisó DE3-10: `P(MN)` impreso es `0.88 V × 0.491 mA = 3.44 mW`,
y ese producto da 0.432 mW (error aritmético de la solución).

Prueba: `tests/test_circuits_inverso_oficial.py`. Defecto corregido de paso: `niveles_logicos`
dejaba escapar `StopIteration` si la transición no empezaba en `VOH` o no acababa en `VOL`.
Ahora lanza `EntradaInvalida`, con prueba de regresión.
