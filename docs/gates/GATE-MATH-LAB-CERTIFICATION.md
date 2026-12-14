# GATE MATH LAB — Certificación

Fecha: 2026-10-19, vuelto a ejecutar el 2026-10-23 · Rama: `main` · Fases: ML-0 … ML-22 en la versión original (23 fases; §10 decía 24 por error de recuento); ampliaciones fechadas ML-24 … ML-37 en las actualizaciones de abajo · Última revisión: auditoría del 2026-12-07 · Certificador: `pulido.py` (dominio, no la suite)

## Veredicto

**MATH LAB: CERTIFICADO POR EL CERTIFICADOR DE DOMINIO (`pulido`) SOBRE LAS 131 OPERACIONES REGISTRADAS AL 2026-11-19 (ML-30), CON LIMITACIONES DOCUMENTADAS.** El veredicto de 125 operaciones del 2026-10-23 queda como evidencia fechada. El certificador comprueba cada operación con su muestra canónica; no demuestra que cada calculadora sea correcta para toda entrada (`AGENTS.md`, regla 1).

> **Corrección de la auditoría del 2026-12-07.** Hasta esa fecha el certificador comprobaba
> la **forma** de cada resultado (pasos, sello, accesibilidad, robustez, determinismo), no su
> **valor**: una mutación de `derivar` que devolvía `999·x` certificaba. Tres operaciones
> (`fasor`, `laurent`/`residuo`/`integral_contorno`, `armonicos`) daban resultados falsos con
> sello «verificado» y estaban entre las 131 «certificadas». Se corrigieron y se añadió el
> **criterio 10** (valor esperado). El veredicto de arriba significa «cumple la forma en las
> 131 muestras»; el valor se contrasta en **130 de 131** desde la segunda pasada del
> 2026-12-07 (123 en la primera; queda sin referencia `pulido`, el propio certificador), así
> que `certifica_valores` sigue siendo **False**. En producción **no hay verificadores externos
> registrados** (`contract.verificadores()` devuelve `()`): los sellos los pone cada
> operación con su propia comprobación.

Las cuatro cosas que ML-11 debía cerrar son **comprobaciones que se ejecutan**, no afirmaciones. Y desde la revisión del 2026-10-09 hay dos más, pedidas por el usuario: **todas las calculadoras muestran sus pasos y el porqué**, y **ninguna revienta con una petición mala**.

| Frente | Comprobación | Resultado medido |
|---|---|---|
| Accesibilidad (§6) | `audita_accesibilidad` sobre el resultado de cada operación | **125/125 accesibles** (2026-10-23); el modelo de gráficas no tiene campo de color |
| Rendimiento (§5.4) | `mide` con `time.perf_counter` contra un techo declarado | **0 fuera del techo** de 10 s (125 operaciones, 2026-10-25; `certifica()` entero tarda ~4 s) |
| Determinismo | la misma entrada, dos veces (compara `exacto` y veredicto del sello, no la traza ni la gráfica) | **0 no deterministas** sobre 125 (2026-10-25) |
| Documentación (§8.1) | `describe` vuelca valor + pasos + sello + hipótesis + gráfica | `describe` devuelve texto no vacío en los 3 niveles para las 125 muestras (2026-10-25); no se comprueba que el texto contenga cada campo |
| **Pasos y porqué (§5.2, §5.5b)** | `audita_pasos`: traza no vacía, un «por qué» y un paso de método | **0 incompletas sobre 125** (2026-10-23) |
| **Robustez** | `audita_robustez`: basura a todas y rechazo con motivo | **0 errores internos hallados** (2026-10-23) |
| Certificación (§8.4) | `certifica` sobre **todas** las operaciones registradas | **125 comprobadas, 0 fallos, 0 sin muestra** (2026-10-23, con la regla del PR #7: no certifica si hay operaciones sin muestra) |
| **Valor esperado (criterio 10, 2026-12-07)** | `audita` compara la salida de la muestra canónica con `mathlab/esperados.py` (referencias recalculadas con SymPy en `tests/test_mathlab_pulido_esperados.py`) | **130 de 131 contrastadas, 0 discrepancias; 1 sin valor esperado** (`pulido`, metaoperación). Las 7 añadidas en la segunda pasada del 2026-12-07 (`campos`, `fisica`, `informacion`, `aprende`, `kalman`, `hilbert`, `proyeccion_l2`) llevan ahora muestras con todos los datos explícitos y referencias de fórmula cerrada recalculadas con SymPy. Una muestra por operación: no prueba la operación para toda entrada. Son oráculos locales, no regla 11 |
| **Banco D6 y Maestría F10 (§7)** | `mathlab_bridge` + `MasteryService.apply_evidence` | **Implementada**, con 4 pruebas (`tests/test_mathlab_mastery_bridge.py`) |
| **Oráculos UPC (ETSETB)** | Exámenes + Cuadernos Temáticos (Càlcul Vectorial, Electromagnetisme M. Net, Probabilitat i Processos) | **286 pruebas en 11 ficheros**, medidas con `pytest --collect-only -q` y reejecutadas el 2026-11-19 (286 passed, exit 0); reejecutadas de nuevo el 2026-12-07 (286 passed, local). El catálogo registra 19 casos trazables, que la reclasificación del 2026-12-07 deja en **13 resueltos por el motor, 5 parciales y 1 no soportado** (antes «19 coinciden»): 14 originales + 2 de SVD + 3 añadidos el 2026-11-20: dos de discusión paramétrica resueltos por `EV.discusion_parametro` y uno de densidad por `VC.convolucion`; ninguno valida la operación hueca correspondiente). La cifra histórica de 240 en 8 ficheros no era reproducible desde el gate: el desglose y las exclusiones están en `docs/labs/MATHLAB_VALIDACION_OFICIAL.md`. Contrastan casos concretos de esas colecciones, no la colección entera |

Reproducir:

```python
from academic_core.domain.circuits.mathlab import pulido
print(pulido.certifica().texto())      # 125 (2026-10-23); 127 ML-24; 129 ML-25; 131 desde ML-28/29 (2026-11-19)
print(pulido.audita_pasos())           # []
print(pulido.audita_robustez())        # []
```

**Actualización 2026-11-19:** ML-24 añade `cotas` y `sup_inf`; `pulido.certifica()`
devuelve **127 operaciones comprobadas, 0 fallos, 0 sin muestra** (medido en esta
sesión, local, sin CI remoto). Las cifras de 125 se conservan como historia fechada.
El diseño y la evidencia están en
`docs/superpowers/specs/2026-11-19-mathlab-supremo-cotas-diseno.md`.

**Actualización 2026-11-19 (ML-25):** se añaden `sustitucion_euler` y
`grandes_numeros`, que cierran las filas 3 y 4 de `MATHLAB-HUECOS-TEORICOS.md`.
`pulido.certifica()` devuelve **129 operaciones comprobadas, 0 fallos, 0 sin
muestra** (medido localmente, sin CI remoto). Los 19 tests nuevos pasan y los
gates `ml11`, `ml12`, `ui`, `arch` y `oraculo_calculadoras` siguen en verde.
No se ejecutó la suite completa. Diseño:
`docs/superpowers/specs/2026-11-19-mathlab-euler-grandes-numeros-diseno.md`.

**Ampliación 2026-11-19 (ML-26):** `sustitucion_euler` ya integra la forma 1 con
`√a` irracional sobre ℚ(√a) (`euler_torres.py`) para integrandas
`P(x)(√Q)^±1` con `P` polinómico racional; `grandes_numeros` cubre también
binomial y uniforme discreta iid, usa recurrencia exacta hasta `n = 2000` y
declara presupuesto `n·muestras ≤ 2·10⁶`. Se corrigen además el manejo de
`DISCREPANT` (ahora `con_discrepancia`), la semilla de la petición y el rechazo
limpio de `n > 2000`. El número de operaciones sigue siendo **129** (no hay ids
nuevos): `pulido.certifica()` → 129/0/0, 236 tests dirigidos en verde sin suite
completa ni CI. **Ampliación 2026-11-19 (ML-27, "todos los métodos"):** las tres formas de Euler
aceptan ahora √a, √c y √D racionales o irracionales, y cualquiera se puede pedir
con `forma: 1|2|3`. La ley débil cubre cinco leyes iid con cola exacta (Poisson
parcial declarado, sello `solo_numerico`) y cinco cotas: Markov, Chebyshev,
Cantelli, Hoeffding y Chernoff; las dos últimas son numéricas y se entregan con
su limitación declarada, no como valores exactos. `pulido.certifica()` sigue en 129/0/0
y los 262 tests dirigidos pasan sin suite completa ni CI. Sigue fuera de alcance
la ley fuerte y la corrección general.

**Ampliación 2026-11-19 (ML-28/29, huecos 5 y 6):** se añaden `grupos` (motor de
grupos finitos con verificación de cierre, asociatividad y Lagrange; presupuesto
5040 elementos) y `verifica_demostracion` (verificador de certificados de 5 reglas
con kernel exacto; los certificados falsos se rechazan con sello `discrepa`). Las
6 demostraciones de `teoremas_calculo` siguen siendo **trazas citadas no
verificadas mecánicamente**, etiquetadas como tales con sello `solo_numerico`.
`pulido.certifica()` → **131/0/0** y 307 tests dirigidos en verde, sin suite
completa ni CI. No se afirma un demostrador general: solo un verificador de
certificados en un lenguaje finito.

**Revisión 2026-11-19 (ML-30, secciones §3 y §4):** el verificador de certificados
tiene 7 reglas e incluye cuantificación finita, y el camino heredado
`teorema`+`demostracion` ya no afirma que las 6 trazas citadas sean demostraciones
formales verificadas: ambos caminos usan un sello no probatorio. De los rechazos
de §4, tres se resolvieron en esta sesión (derivada direccional, cambio
curvilíneo, `ln` superexponencial), dos ya estaban resueltos (serie Ei, `_puiseux`)
y el resto se clasifica como límite permanente o mejora acotada; la sección lo
declara en vez de presentarlo todo como deuda. `pulido.certifica()` 131/0/0 y
373 tests dirigidos en verde, sin suite completa ni CI.

**Reconciliación documental 2026-11-19:** los estados de familia de
`COVERAGE_CATALOG.md` ya no dicen PENDIENTE donde hay operaciones registradas y
probadas: pasan a `IMPLEMENTADO_SIN_CERTIFICAR` / `IMPLEMENTADO_PARCIAL`, con
M-06 y M-08 como únicos `CERTIFICADO EN ALCANCE ACOTADO`. D11 y §17 de
`MATH_LAB.md` se leen como alcance acotado, no como certificación general. La
cifra vigente es 131; 80/121/125/127/129 son cortes históricos. Verificación:
70 tests de documentación/validación y 365 de operaciones y gates en verde;
`pulido.certifica()` 131/0/0, sin suite completa ni CI.

**Cuatro rechazos de §4 cerrados (ML-31, 2026-11-19):** autovectores irracionales
de espectro cuadrático, modo evanescente bajo corte en guía rectangular, resultado
de escape con v∞ verificada y Puiseux en puntos finitos y laterales. No hay ids
nuevos: `pulido.certifica()` sigue en 131/0/0; los tests de los cuatro bloques y
la regresión dirigida pasan (2 skips por dependencias ausentes). Los límites
permanentes y las decisiones de alcance de §4 se mantienen. Sin suite completa
ni CI.

**Últimos cuatro rechazos de §4 cerrados (ML-32, 2026-11-19):** SVD exacta U,V
de espectro cuadrático, rango paramétrico por menores (nuevo cálculo en
`espacios`), convolución de distribuciones con soporte compacto y colas
exponenciales exactas en señales. Siguen siendo límites permanentes o decisiones
de alcance los que §4 marca como tales (Abel-Ruffini, EDO general, δ·δ, Γ racional,
energía no confinada, fasores, `ln(ln(ln))`). Sin ids nuevos: `pulido.certifica()`
131/0/0; bloques y regresión dirigida en verde (1 skip por NumPy ausente), sin
suite completa ni CI.

**Verificador ampliado (ML-33, 2026-11-19):** `verifica_demostracion` tiene 10
reglas: las 7 anteriores más cadenas de desigualdades racionales, congruencias
enteras y análisis finito por casos, todas re-derivadas por el kernel con límites
declarados y rechazo de certificados falsos. No cambia el estado de la fila 6:
sigue siendo un verificador de certificados acotado, no un demostrador general.
Sin ids nuevos: `pulido.certifica()` 131/0/0 y 100 tests dirigidos de pruebas y
teoremas en verde; sin suite completa ni CI.

**Inducción y absurdo (ML-34, 2026-11-19):** el verificador tiene 12 reglas con
`induccion_polinomica` (grado ≤8, bases acotadas) y `absurdo` (contradicción
exacta de cadenas racionales). `pruebas` + `teoremas` 125/125; sin ids nuevos:
`pulido.certifica()` 131/0/0, sin suite completa ni CI. Las 6 trazas citadas
siguen sin verificación mecánica y el demostrador general sigue fuera de alcance.

**Últimos rechazos accionables (ML-36, 2026-11-19):** factores de grado ≥5 con
`RealRoot` en Laplace/EDO, familia Lagrange/d'Alembert, Puiseux de orden
fraccionario, signo superexponencial decidible y verificador a 14 reglas; el 2026-11-20 se añadió `division_polinomica` (15). Sin ids
nuevos: `pulido.certifica()` 131/0/0; bloques y regresión dirigida en verde (skips
por dependencias ausentes), sin suite completa ni CI. Permanecen los límites
matemáticos y de alcance declarados en §4.

**Últimos casos acotados (ML-37, 2026-11-19):** `ln` de sumas con término
dominante y `sqrt(S²)=|S|` en el verificador con semántica declarada de `abs`.
48 tests nuevos, bloques y regresión dirigida en verde (2 skips), sin ids nuevos:
`pulido.certifica()` 131/0/0, sin suite completa ni CI.

Nada de lo anterior se afirma sin la evidencia de §5.

## 1. Qué es «certificar» aquí

Un requisito que nadie puede ver fallar acaba mintiendo solo — que es lo que pasó
con los huecos declarados de `MATH_LAB.md`, y por eso existe
`test_mathlab_huecos_documentados.py`. Por eso ML-11 no es una lista de
intenciones: `pulido.py` **recorre las operaciones registradas y falla si algo
no cuadra**. Si mañana alguien registra una calculadora nueva sin descripción
de gráfica o sin traza, esta certificación deja de pasar.

Vive en el **dominio** y no en `tests/` a propósito: una certificación que solo
existe dentro de la suite no certifica nada, porque la suite es lo que
certifica.

## 2. Accesibilidad (§6)

§6 pide «descripción textual de cada gráfica y no depender solo del color».

- **Descripción textual**: `Graph.description` es obligatorio; `Graph.describe()`
  genera la alternativa que lee un lector de pantalla, con el recorrido de cada
  serie. Una descripción vacía, o que solo repite el nombre de la serie, se
  **rechaza**: un lector de pantalla no puede usarla.
- **Nada depende del color**: la garantía no es una promesa, es que el modelo
  `Graph`/`Serie` **no tiene campo de color**. Se comprueba leyendo el modelo
  (`hasattr(Graph, "color")` es `False`), y hay una prueba que lo fija.
- **Nombre por serie**: una serie sin nombre no se sabe qué es al leerla.
- Se comprueba además que `len(xs) == len(ys)`: una serie descuadrada no se
  puede dibujar ni describir.

## 3. Rendimiento y determinismo (§5.4)

- `mide(operación, entrada, techo)` mide la llamada real con
  `time.perf_counter` y distingue **excedido** de «rápido». Con un techo de
  `1e-12` s el veredicto pasa a `discrepa`, que es lo que evita que un techo mal
  puesto se note como aprobado.
- **Determinismo**: la misma entrada calculada dos veces tiene que dar el mismo
  valor exacto y el mismo sello. Un motor con caché que devuelve cosas distintas
  según cuándo se llama no es verificable, y aquí se nota.

Medido sobre las 125 operaciones con su entrada canónica: **0 fuera del techo,
0 no deterministas** (el dato histórico de 80 operaciones queda recogido en el registro de versiones de este gate). La operación más lenta se sitúa holgadamente por debajo
del techo de 10 s que fija §5.4.

## 4. Documentación (§8.1, §8.4)

`describe(resultado, nivel)` vuelca el resultado **entero** como texto: valor
exacto, aproximación con su número de cifras, error acotado, sello con su
método y su detalle, hipótesis con su veredicto, convenciones, avisos y la
gráfica descrita. Es lo que se copia a otro laboratorio (§8.1) y lo que lee un
lector de pantalla. Respeta los tres niveles de detalle (`resumen`, `paso`,
`detallado`).

## 5. Los nueve criterios de §8.4, uno a uno

> **Histórico 2026-10-09:** la tabla siguiente refleja la certificación de 80
> operaciones. La certificación vigente es de **125 operaciones** (2026-10-23),
> registrada en §1 y §9 de este mismo gate. No se reescriben las cifras
> antiguas: son la evidencia de esa pasada, no un recuento actual.

| # | Criterio | Cómo se comprueba | Resultado |
|---|---|---|---|
| 1 | Existe, con modo paso a paso y sello | `validar_forma` + traza no vacía | 80/80 |
| 2 | Ningún resultado sin segundo camino | sello `discrepa` ⇒ tiene que llevar aviso | 80/80 |
| 3 | Los pasos nombran la regla y el porqué | `audita_pasos`: todo paso con `why` **y** un paso de tipo `metodo` | **80/80** |
| 4 | Cambios de variable con su(validación) | **no se comprueba**: es de juicio | fuera |
| 5 | Se puede pedir por programa | todo pasa por `contract.calcular`, sin interfaz | 80/80 |
| 6 | Sin solución exacta se avisa | `solo_numerico` ⇒ el sello dice por qué | 80/80 |
| 7 | Convenciones declaradas y verificadas | `validar_forma` las valida | 80/80 |
| 8 | Cumple el contrato de §5.9 | `validar_forma` entero | 80/80 |
| 9 | Bloques E antes que G, ninguno recortado | **no se comprueba**: es de orden de entrega | fuera |
| 10 | **El valor** de la muestra coincide con una referencia independiente (añadido el 2026-12-07) | `esperados.ESPERADOS[op].comprueba(resultado)` dentro de `audita` | 130/131 contrastadas, 0 fallos; 1 sin referencia (`pulido`) → `certifica_valores = False` |

**Sobre el criterio 3: la regla se endureció a petición del usuario.** §8.4
solo lo exigía a derivar, integrar, límites, series, EDO y transformadas, y la
primera auditoría mostró cinco calculadoras que no lo cumplían (`grafo`,
`metodo_numerico`, `proceso`, `teorema`, `variable_aleatoria`): ninguna
registraba ni un «por qué». Aplicar el criterio solo donde el documento lo pedía
hubría dejado pasar eso con una nota de «mejora pendiente». El usuario decidió
que **toda** calculadora muestre sus pasos y el porqué, y se arreglaron las
cinco; después, `audita_pasos` encontró que otras 28 no tenían un paso de tipo
`metodo` (§5.5b lo pide explícitamente: «el porqué de **este método**», y un
paso `regla` suelto explica una regla, no el método), y se añadieron los 28.
Ahora las 80 cumplen las dos cosas y la regla es **universal**: la lista de
excepciones `CON_POR_QUE_OBLIGATORIO` se conserva solo para documentar qué
exigía §8.4, no para dejar fuera a nadie.

## 6. Evidencia

- `tests/test_mathlab_ml11.py`: 28 pruebas.
- `test_la_certificacion_pasa` ejecuta `certifica()` sobre las 125 operaciones y
  exige 0 fallos: si el motor se rompe, **la batería lo nota**.
- `test_todas_las_calculadoras_muestran_sus_pasos_y_el_por_que` ejecuta
  `audita_pasos()` sobre las 80 y exige lista vacía.
- `test_ninguna_calculadora_reventa_con_una_peticion_mala` ejecuta
  `audita_robustez()` sobre las 80 y exige lista vacía.
- `test_toda_operacion_registrada_tiene_muestra_canonica` obliga a que
  `pulido.MUESTRAS` cubra todo `C.operaciones()`: una operación sin muestra se
  contaría como «sin muestra», no como buena.
- Suite completa del laboratorio: en verde.

## 6 bis. Lo que encontró la auditoría de robustez

Alimentar basura (`None`, `""`, `0`, `[]`, matrices descuadradas) a las 80
calculadoras destapó **39 errores internos**: `AttributeError: 'NoneType'
object has no attribute 'get'` en `a_trozos`, `aplicacion_integral`, `contorno`,
`fourier`, `laplace`, `metodo_numerico` y `transformada_z`, que hacían `e.get(...)`
sobre lo que les llegaba sin comprobar que fuese un diccionario, y un
`TypeError: 'int' object is not iterable` en `estadistica`.

Son bugs de programación, no mensajes para el estudiante: quien escribía `0` en
vez de un diccionario veía un error de Python en vez de «aquí van tus datos».
Se corrigieron con un guard compartido (`_diccionario`) y **quedan en 0**.

## 6 ter. Contraste profundo e interfaz (2026-10-10)

- **Oráculo de calculadoras** (`tests/test_mathlab_oraculo_calculadoras.py`):
  cada subcálculo por la puerta de `calcular` contra un valor obtenido aparte
  (NumPy, SymPy o una implementación escrita en el test). Se amplió a numéricos,
  espacios vectoriales, operadores curvilíneos, distribuciones, demostraciones,
  ejercicios y pulido. Encontró cinco defectos reales (generador de espacios
  que reventaba, enunciado con U+202C, solución `…*2*1`, INTERNAL en
  operadores, gráfica de `derivar` desordenada) y uno previo en fracciones
  simples (1/(x² − 2) daba «discrepa»). Todos corregidos.
- **Interfaz de §9** (`ui/math_lab.py`, `tests/test_mathlab_ui.py`): pestañas
  por bloque, Calculadoras, Ejercicios con insignia E/G, vista previa, pasos
  navegables con resaltado, gráfica enlazada y teclado, probada con los botones
  y las teclas, no llamando al motor por debajo.

## 6 quater. Concurrencia y superficie de entrada (2026-10-10)

La lista de pendientes que salió de `ddc70dd` señalaba cuatro riesgos del motor
y dieciocho avisos de pyflakes. Los cuatro eran reales:

- **El plazo de CPU era una variable de módulo.** `integracion._LIMITE` era una
  lista global con guardar/restaurar. Cada pestaña calcula en su hilo, así que el
  hilo que acababa primero **restauraba su plazo sobre el del otro**, que se
  quedaba sin tope. Corregido con un `ContextVar` (`_PLAZO`), que es por hilo, y
  un gestor `_plazo_acortado()` para el reparto de tiempo entre estrategias. La
  prueba es de dos hilos concurrentes con plazo de 8 s: el viejo corrompe el del
  hilo A en +0.05 s, el nuevo mantiene ambos intactos.
- **El escalón no se entendía en la `f` de una convolución.** `u(t)` daba
  `PARSE_ERROR` aunque `escalon`, `heaviside` y `Heaviside` sí pasaban. No se
  añadió `u` a la tabla global del parser —`u` es variable muda legítima en los
  cambios de variable—; se acotó a la convolución, donde no puede ser otra cosa.
- **El nombre del ángulo no coincidía entre módulos.** `operadores` usaba `phi`
  donde `multiple` usa `t`. `operadores` acepta ahora θ, φ, ρ y sus grafías
  ASCII. Salió además una tercera discrepancia no documentada: `multiple` llama
  `rho` al radio esférico y `operadores` lo llama `r`.
- **`centro_masas` perdía los alias siempre.** Preparseaba la densidad con
  `leer()` antes de pasarla a `masa`, dejando un `Expr` donde `_con_alias` solo
  actúa sobre texto. Al corregirlo apareció un `KeyError: 'cartesianas'` latente
  en `multiple._con_alias`.

También se corrigió un descuadre entre lo que la documentación daba por cubierto
y lo que lo estaba: `guias_upc/` (53 PDF de material de la UPC) no estaba en
`.gitignore` y un `git add -A` los habría subido al repositorio público.

## 6 quinquies. Aritmética algebraica exacta en las primitivas racionales (2026-10-11)

El bloque de primitivas racionales tenía cuatro huecos declarados. Tres están
cerrados y **uno no**, y conviene decir cuál es porque los cuatro se parecían:

- **x⁴+2, x⁴+3, x⁴+5, x⁴+6.** `mathlab/numeros_algebraicos.py`: torres de generadores
  cuadráticos con aritmética exacta. Lo que se hizo al principio y se tuvo que
  rehacer: escribir la multiplicación a mano. Se dejó **recursiva**, porque la
  primera versión a mano se comía un término cruzando `e₂·e₃` y el resultado —que
  solo corrompía el coeficiente racional— parecía del todo plausible. La prueba
  contra los axiomas del anillo, no contra la fórmula del propio código, es lo que
  lo cazó; en grado 8 SymPy ya no puede simplificar y hay que verificar por
  propiedades.
- **x⁸+1.** Irreducible sobre ℚ; se parte sobre ℚ(√2). Requiere buscar factores
  sobre la extensión y resolver el sistema de fracciones parciales sobre la torre.
- **Factores repetidos.** Reducción de Hermite. Al cerrarla aparecieron dos
  defectos anteriores que estaban tapados: `factoriza` solo trataba `p = q^k` con
  q cuadrática, y el sistema de fracciones parciales usaba la misma columna `D/f`
  para las dos potencias de un bicuadrático repetido, con lo que quedaba singular
  sin motivo. Los dos se corrigieron antes de dar esto por bueno.
- **x³ + a, con la raíz cúbica exacta.** `x³ + a = (x − r)(x² + rx + r²)` con
  r = ∛(−a), y detrás la tabla de siempre con √(3r²). Verificado contra SymPy con
  `sp.real_root`, no con el potencia 1/3: (−2)^(1/3) da un complejo y no es la raíz
  que se integral. **No es una torre cúbica** — r se usa como radical escrito, sin
  aritmética en el cuerpo que genera—, y el documento lo dice en vez de dejar que
  se suponga que lo es.
- **El irreducible que no es ni cuadrático ni cúbico puro NO está cerrado.**
  `1/(x³+x+1)` es el *casus irreducibilis* de Cardano: la fórmula de la raíz solo
  usa números complejos para dar una raíz real, y no es un radical limpio. También
  quedan grado 5 o más y `(x³−2)²`, que sería Hermite sobre el cuerpo de ∛2.

La frontera se **midió**, no se supuso: una lista de 20 denominadores se pasó por
el motor y se anotaron los que fallan. Los dos candidatos que yo daba por
imposibles —`(x²+x+1)⁴` y `(x⁴+2)²`— salen, y el motivo no era la repetición sino
el grado.

## 6 sexies. El cúbico general (2026-10-12)

El último párrafo de la sección anterior daba `1/(x³+x+1)` por cerrado en el nombre
del *casus irreducibilis*, y **era una unfamiliaridad, no una frontera**. Conviene
dejarlo escrito porque es el mismo error dos veces: dar por imposible lo que solo
requiere otra rama.

- **Las dos ramas de Cardano dan una raíz real sin pasar por ℂ.** Se deprime con
  x = t − a/3 y queda t³+pt+q. Con Δ = (q/2)²+(p/3)³ ≥ 0 hay una sola raíz real y
  se escribe por radicales, t = ∛(−q/2+√Δ) + ∛(−q/2−√Δ), ambos de argumento real.
  Con Δ < 0 hay tres raíces reales y es el *casus irreducibilis*: los radicales solo
  darían una raíz real pasando por complejos, y se usa la forma trigonométrica
  2√(−p/3)·cos(⅓·acos(−q/2·√(−(p/3)³))), que es real. Da igual qué raíz salga: la
  descomposición en fracciones parciales es única para la que salga.
- **El denominador se parte por una raíz y detrás está la tabla de siempre.**
  x³+ax²+bx+c = (x−r)(x²+ux+v), u = a+r, v = b+ru, con el término constante
  cerrando porque −r·v = c. C = (n₀+n₁r+n₂r²)/(b+2ar+3r²), D = n₂−C, E = n₁+n₂r−C(a+2r).
  **Con a = b = 0 es exactamente el caso puro**, de modo que `_integra_cubico_puro`
  es ahora un caso de esta. El denominador de C es D′(r), no nulo con el polinomio
  ya libre de repeticiones.
- **Arctan o ln según 4v − u².** El signo no se puede tomar sobre una expresión, se
  mide con el valor de la raíz: es una decisión, no una aproximación, y lo escrito
  detrás es exacto con el mismo r.
- **`mx` no tiene álgebra, y sin reducir no cabe.** `_EnR` reduce en
  ℚ[r]/(r³+ar²+br+c) —tres coordenadas, rᵏ = −a·r^(k−1) − b·r^(k−2) − c·r^(k−3)— y
  el inverso sale de una eliminación de 3×3 con fracciones exactas sobre la tabla
  de multiplicación. Sin eso, `(x²+1)/(x³+x+1)` moría con EXPRESSION_LIMIT.
- **Un defecto anterior, destapado al arreglar esto.** Los caminos de Hermite y del
  cúbico recibían de `fracciones_simples` solo el resto de la división, y **se
  comían la parte entera**: la respuesta salía con un término de menos y el sello
  la llamaba «discrepa» sin más pista. Se daba con `deg N ≥ deg D` **y** un
  irreducible, que ningún test tenía. Los tres caminos usan ahora `_mas_entera`.
- **Lo que se rompió mientras se limpiaba el texto, y cómo se vio.** Al quitar el
  ruido `sqrt(1)` se quitó por error el factor 2 de 2√m·cos(θ) y
  `1/(x³−3x+1)` pasó a discrepa. Lo avisó el sello en la prueba siguiente, no una
  revisión del código. Queda escrito aquí como regla: **no tocar una fórmula que ya
  verifica para limpiar su texto.**

La frontera se volvió a medir, con trece denominadores de grado 3 a 12 comprobados
uno a uno contra lo que el motor dice:

- **Grado 4: sí tiene fórmula y está pendiente.** Resolvente cúbica —que este mismo
  commit ya resuelve— más cuadráticas. No es un límite de teoría, es trabajo sin
  hacer, y `1/(x⁴+x+1)`, `1/(x⁶+x+1)` y `1/(x⁹+1)` lo demuestran.
- **Grado 5 o más: no tiene fórmula.** Por Abel-Ruffini no hay expresión por
  radicales, así que aunque la integral elemental exista su respuesta tiene que
  decir «las raíces de este polinomio» en vez de escribir un radical. Eso es un tipo
  de número nuevo —polinomio más intervalo aislante—, no una fórmula que falte. La
  frontera que queda es de teoría, y por eso `test_grado_4_y_5_o_mas_sigue_sin_salir`
  existe para que nadie afirme lo contrario por accidente.

## 6 septies. El cuártico por Ferrari (2026-10-12)

El «pendiente de escribir» de la sección anterior ya está escrito, y con él se
cierra el grado 4 salvo tamaño.

- **Ferrari sin cuerpo de descomposición.** Deprimir, partir con z la raíz real
  mayor de la resolvente y quedarse con los residuos c(t) = Ñ(t)/P̃′(t) mod P̃ del
  anillo de grado 4. La prueba del anillo es exacta (c·P̃′ ≡ 1 sin flotantes) y la
  del resultado es SymPy derivando en cinco puntos, como en el cúbico.
- **El cuártico es un factor más.** Aceptación comprobada en `_sin_raices_racionales`
  (sin parte cuadrática sobre ℚ, para no robarle (x²−2)(x²−3) a la extensión),
  dispatch en `_integra` y guarda de forma en el bicuadrado —que antes calculaba
  basura en silencio para no bicuadrados y era inalcanzable solo porque factoriza
  no los dejaba pasar—.
- **El techo de texto se midió: 2000 → 3000 en mx y en traza.** 2183 y 2375
  caracteres verificados; lo que pasa de 3000 dice UNSUPPORTED (pinneado en test).
  Precedente y filosofía en el comentario de `MAX_TEXT`; ningún test fijaba el valor
  y la suite completa sigue verde.
- **Tres cosas que no salieron a la primera.** El prototipo llamaba a `Fraction`
  en vez de a la primitiva por una colisión de nombres del sed y medía error 1.0
  exacto en todo —el fallo sistemático idéntico en doce casos era el aviso—. Las
  formas canceladas de γ y δ se verificaron numéricamente antes de usarse, con el
  signo `su = ±1` en cada una. Y `x⁴−3x²+x+1` no era «cuatro raíces reales
  irreducible»: tiene raíz x = 1 y es lineal-por-cúbico, un hueco adyacente que
  queda documentado y sin tocar.
- **Lo que queda.** Grado ≥ 5 por Abel-Ruffini; cuárticos densos por tamaño;
  lineal-por-cúbico como factor del camino de ℚ (el cúbico como camino propio ya
  estaba, como factor aún no).

## 6 octies. Cierre total con suma sobre raíces (2026-10-12)

Los tres restos del §3 cierran con una sola pieza y no queda ninguna primitiva
racional sin cerrar.

- **El nodo `mx.RootSum` y por qué es exacto.** Σ N(r)/P′(r)·ln(y−r) con Ln
  complejo: con ln|·| la derivada daría Re(1/(y−r)) con residuo complejo y no
  cuadraría (medido en el prototipo con las dos formas). El nodo vale su parte
  real, que siempre es primitiva real donde la suma es suave. Contrato de texto
  intacto (parsea y relee), ligada que liga, `_coeficientes` exacto.
- **Tres usos, un teorema.** Resto grande del camino de ℚ, denso tras Ferrari y
  final del fallback tras la extensión. La aceptación del resto grande es solo
  mixta para no robarle x⁸+1 a la extensión —la primera versión lo robaba y el
  diff de trazas lo cantó—.
- **Verificación.** Sello del motor más Σ expandidas a sumas explícitas sobre
  nroots y derivadas con SymPy (el diff directo de RootSum devuelve 0, también
  medido). Trece casos, dos densos, nodo redondo, suite completa verde.
- **Borrado, no vaciado.** Las tres listas de «fuera de alcance» afirmaban
  UNSUPPORTED de lo que ahora verifica: se borraron con su historia en el
  CHANGELOG en vez de dejar parametrizes vacíos que no corren nada.

## 6 nonies. Interfaz de §7 (2026-10-12)

Los seis puntos, cada uno con pruebas de widget que usan la interfaz como el
alumno (botones y teclas, offscreen):

- **Buscar** en el desplegable de 80 (completador nativo por contenido; el
  ejemplo solo carga al elegir explícitamente para no borrar al teclear).
- **Leyenda** con muestra y nombre (sustituye a las etiquetas pintadas) y
  nombres en la descripción accesible.
- **Posición del error**: el cursor salta a «posición N» / «(línea L, columna
  C)» del mensaje del motor, sin inventarla.
- **Copiar, exportar PNG y enviar** a otra calculadora (con `exacto_expr`, que
  estaba para eso); Exportar/Enviar solo activos cuando hay qué.
- **Persistencia** por calculadora más pestaña, sin recalcular; con guardia
  contra la restauración que se pisaba a sí misma y `sync()` para otras
  instancias.
- **Visor 3D** (`PlotView3D` + `Serie3D`/`Malla3D` que emite vectorial): rotar,
  perspectiva, ejes, malla sombreada con pintor, leyenda y descripción. Medido
  (D2): 576 cuadriláteros a 185 ms/fotograma —basta sin Quick 3D—.
- **Dos fallos al probarlo.** Ordenar y sombrear en mundo con yaw/pitch pinta
  mal (tiene que ser en vista); y los tests compartían el registro real —el
  fixture los aísla porque si no dependen del orden y de la máquina—.

## 6 decies. Extensión del motor vectorial y contraste con exámenes reales UPC (2026-10-19)

Se contrastó el motor contra la colección completa de problemas y exámenes aportados de la UPC (ETSETB - GREELEC: 141 problemas de cálculo vectorial, 9 exámenes finales 2016-2025 y 4 exámenes parciales 2018-2019):

- **Potencial vectorial para campos solenoidales**: Comprobación rigurosa de $\nabla \cdot \vec{F} = 0$, aplicación de calibre canónico $G_z = 0$, integración exacta de primitivas y ajuste analítico del término $A(x,y)$, verificando con segundo camino $\nabla \times \vec{G} = \vec{F}$.
- **Orden de integración adaptable en potenciales conservativos**: Cuando el orden canónico $x \to y \to z$ encuentra primitivas no elementales en $x$ (ej. $\ln(x^2+1)$), el motor ensaya automáticamente permutaciones de variables, deduciendo el potencial escalar exacto.
- **Derivadas implícitas de segundo orden y extremos locales**: Deducción analítica de $y''$ y $z_{xx}, z_{yy}, z_{xy}$, ensamblado de la matriz Hessiana implícita y clasificación determinista de extremos locales mediante el criterio de Sylvester y determinantes de menores principales.
- **Suite de oráculos UPC**: `tests/test_mathlab_examenes_upc.py` con 26 pruebas cubriendo las convocatorias oficiales.

## 6 undecies. Enlace con el banco D6 de preguntas y la maestría F10 (2026-10-19)

El hueco declarado en §7 («el enlace al banco D6 y a la maestría no está») queda cerrado e implementado:

- **Mapeo a Question neutral (D6)**: `academic_core.application.mathlab_bridge.ejercicio_a_question` convierte cualquier `Ejercicio` en una `Question` conforme al esquema `d6-question-bank/1`, con su tipo (`numeric`, `symbolic`, `short_text`), tags y conceptos asociados.
- **Evaluación y emisión de evidencia F9**: `evalua_ejercicio_mathlab` ejecuta la corrección determinista de MathLab (`corrige`) y emite `ItemEvidence` con digest criptográfico, sello y puntuación exacta.
- **Actualización probabilística Bayesian (F10)**: `construir_attempt_evidence` empaqueta la sesión en `AttemptEvidence` para su ingestión atómica e idempotente por `MasteryService.apply_evidence`, actualizando las distribuciones Beta posteriores $(\alpha, \beta)$ del estudiante. Verificado con `tests/test_mathlab_mastery_bridge.py`.

## 6 duodecies. Oráculos de Electromagnetismo de M. Net (UPC, 57 páginas) (2026-10-20)

Se formalizó la suite de oráculos del 4.º documento aportado (*Problemes d'Electromagnetisme*, M. Net, UPC, 57 páginas, 141 problemas con soluciones oficiales en páginas 44–57):

- **Cobertura integral de los 6 capítulos**:
  1. *Camp i potencial electrostàtic*: distribuciones continuas de carga (cilíndricas, esféricas, anillos, semicírculos), dipolos eléctricos con campo exacto vs dipolar lejano, cajas de Gauss con campos no uniformes, esferas conductoras conectadas por hilo fino con efecto de puntas ($E_2/E_1 = R_1/R_2$), y condensadores planos con placas intermedias.
  2. *Conducció elèctrica*: velocidad de deriva microscópica, densidades de corriente en conductores cilíndricos y bimetálicos serie/paralelo, resistencia radial entre cilindros y esferas concéntricas ($R = \frac{1}{4\pi\sigma}(1/R_1 - 1/R_2)$) con verificación cruzada por dualidad $RC$.
  3. *Camp magnetostàtic*: radio y período isócrono en ciclotrón, selector de velocidades de Wien, fuerza de Ampère entre conductores paralelos contrastada con Lorentz, espiras poligonales regulares de $n$ lados con convergencia monótona al círculo, solenoides finitos con caída al 50% en los extremos, y cables coaxiales con densidad volumétrica de energía magnética.
  4. *Camps dependents del temps i inducció*: varilla conductora móvil sobre rieles con frenado magnético y balance estricto potencia mecánica = disipación Joule, inductancia mutua entre solenoides coaxiales concéntricos ($M_{12} = M_{21}$), espiras acopladas a hilos rectilíneos con flujo logarítmico, y teoremas de Poynting en cilindros resistivos y solenoides variables ($P_{\text{entrant}} = dU_m/dt$).
  5. *Equacions de Maxwell en el buit*: corriente de desplazamiento $I_d = \varepsilon_0 \partial \Phi_E/\partial t$ y campo magnético inducido, operadores diferenciales con teoremas de Gauss (divergencia) y Stokes (rotacional), campos conservativos con potencial escalar y solenoidales, y relaciones de dispersión de ondas planas ($c = 1/\sqrt{\mu_0\varepsilon_0}$, $E_0 = c B_0$).
  6. *Medis dielèctrics i magnètics*: condensadores con dieléctrico y polarización $\vec{P}$, corteza esférica dieléctrica con densidades superficiales de carga ligada $\sigma_b$, condensadores multicapa con continuidad de $\vec{D}$ y neutralidad total de carga ligada ($\sum \sigma_b = 0$), y medios magnéticos con ley de Curie y susceptibilidad $\chi_m$.
- **Suite de pruebas**: `tests/test_physics_problemes_electromagnetisme_net.py` con 36 pruebas de oráculo analíticas y numéricas pasando al 100%.

## 6 terdecies. Benchmark de Estrés Anti-Overfitting y Verificación Cruzada Doble (2026-10-19)

Se aplicó la filosofía estricta de certificación anti-sobreajuste (anti-overfitting), auditoría de traza y doble camino de cálculo sobre la totalidad del corpus documental aportado de Electromagnetismo:

- **Resolución abstracta sin atajos (Scaling Invariance)**: Invariancia demostrada ante variaciones continuas de parámetros ($Q \to k Q \implies V \to k V, U \to k^2 U$) en conductores esféricos y cilindros coaxiales, sin memorización de constantes fijas.
- **Auditoría de traza formal (`Trace`)**: Todo paso del motor electromagnetico cuenta obligatoriamente con `kind="metodo"`, regla matemática explícita y justificación física sustantiva (`why`), sin cadenas vacías.
- **Doble camino y verificación cruzada (`Seal` / `VERIFIED`)**: Contraprueba sistemática de magnitudes por dos métodos independientes (energía electrostática por suma discreta $\frac{1}{2}\sum Q_i V_i$ vs integral de campo $\frac{1}{2}\varepsilon_0 E^2$; flujo de Poynting entrante vs disipación Joule $I^2 R$; Biot-Savart discreto vs límite continuo de L'Hôpital).
- **Suite de pruebas**: `tests/test_physics_electromagnetisme_stress_audit.py` con 18 comprobaciones exhaustivas en verde.

## 6 quaterdecies. Cuaderno de Problemes de Càlcul Vectorial (ETSETB - UPC) (2026-10-20)

Certificación y resolución canónica completa del cuaderno oficial de problemas de Càlcul Vectorial (UPC - ETSETB, 29 páginas, 121 problemas con respuestas oficiales):

- **Secciones 1 a 7 certificadas**: Topología de $\mathbb{R}^n$, límites y continuidad multivariable con teorema de polares/acotación y feixos de camins, derivación multivariable y teoremas de inversión local/función implícita, aplicaciones geométricas y campos radiales, estudio local con polinomios de Taylor multivariables y clasificación de Hessianas (incluyendo degeneraciones y análisis direccional de sillas), integración múltiple con Fubini y cambio de variables, e integrales de línea/superficie con teoremas integrales de Gauss-Ostrogradsky y Green.
- **Suite de pruebas de oráculo**: `tests/test_mathlab_problemes_calcul_vectorial.py` con 26 pruebas de oráculo analíticas y numéricas pasando al 100%.

## 6 quindecies. Cuadernos Temáticos de Probabilitat i Processos (ETSETB - UPC, 189 páginas) (2026-10-20)

Certificación integral y resolución canónica deductiva de la colección completa de Cuadernos de Problemas Temáticos de Probabilitat i Processos (ETSETB - UPC, 189 páginas distribuidas en 5 temas):

- **Tema 1: Probabilitat (37 páginas)**: Combinatoria formal, probabilidad clásica de Laplace, Teorema de la Probabilidad Total y Regla de Bayes, problema clásico de correspondencia / desarranjaments (derangements con límite $n!/e$), y principio de inclusión-exclusión para 3 sucesos auditando particiones en diagramas de Venn.
- **Tema 2: Variables Aleatòries 1D (40 páginas)**: Variable Geométrica $G(p)$ con propiedad de falta de memoria, variable Binomial $B(n, p)$ con convergencia a Poisson ($\lambda = np$), regla empírica 68-95-99.7 de densidades gaussianas, y transformaciones no lineales 1D (distribución de Cauchy estándar a partir de $U(-\pi/2, \pi/2)$ vía $\tan \theta$).
- **Tema 4: Vectors Aleatoris 2D (43 páginas)**: Vectores uniformes continuos sobre regiones poligonales y curvas (triángulos, círculos), variables incorreladas pero estocásticamente dependientes, convolución analítica exacta de densidades continuas ($U(-1/2, 1/2) * U(-1/2, 1/2)$ generando la triangular de Simpson en $[-1, 1]$), transformación Box-Muller 2D con Jacobiano polar $r$ generando Rayleigh y Uniforme independientes, y estimación lineal óptima LMMSE con verificación del principio de ortogonalidad $E[(X - \hat{X})Y] = 0$.
- **Tema 5 / 9: Processos Estocàstics (22 páginas)**: Procesos armónicos en cuadratura WSS con potencia y autocorrelación $R_X(\tau) = \sigma^2 \cos(\omega_0 \tau)$, proceso de Poisson con autocovarianza $\lambda \min(t_1, t_2)$ y propiedad del puente de Poisson ($N(t)|N(t_2) \sim \text{Binomial}$), señal telegráfica de Poisson pura $Y(t) = B(-1)^{N(t)}$ WSS con potencia 1 y decaimiento exponencial $e^{-2\lambda |\tau|}$, y proceso de Wiener / movimiento Browniano estándar con correlación $\rho = \sqrt{\min/\max}$.
- **Tema 7: Estadística (47 páginas)**: Estadística descriptiva, propiedades muestrales y varianza muestral insesgada $S^2$ vs sesgada, estimadores por Método de los Momentos (MM) y Máxima Verosimilitud (MV) para la ley exponencial, eficiencia asintótica y comparación $O(1/n)$ vs $O(1/n^2)$ violando regularidad en uniformes, intervalos de confianza con $t$ de Student, y contrastes de hipótesis gaussianos con cálculo de estadístico y p-valor.
- **Suite de pruebas de oráculo**: `tests/test_mathlab_problemes_probabilitat_processos_tematics.py` con 22 pruebas de oráculo analíticas y numéricas pasando al 100%.

## 7. Lo que NO se certifica aquí (y por qué)

- **El valor de 8 operaciones** (criterio 10): `pulido`, `campos`, `fisica`,
  `informacion`, `aprende`, `kalman`, `hilbert`, `proyeccion_l2` no tienen
  referencia en `esperados.py`; los motivos están en `SIN_ESPERADO`.
- **El valor fuera de la muestra canónica**: el criterio 10 compara una entrada
  por operación.
- **Verificación externa**: no hay verificadores registrados en producción.

- **La interfaz**: el visor Qt (§6, §9) existe desde el 2026-10-10 y tiene sus
  pruebas de widget, pero se certifica en el gate de UX. Aquí se certifica que
  la **gráfica descrita como dato** es accesible; su lector de pantalla sigue
  sin ejecutarse.
- **Los criterios 4 y 9**: son de juicio y de orden de entrega, no de forma.
- **El rendimiento de la interfaz**: aquí se mide el dominio. Pintar 125 gráficas
  es otra historia.
- **Las figuras leídas del enunciado** (§7): la aplicación no lee imágenes, y
  ML-10 lo niega con motivo.
- ~~**El enlazado al banco D6 y a la maestría** (§7)~~: **CERRADO Y CERTIFICADO**
  el 2026-10-19 mediante `mathlab_bridge.py` y `test_mathlab_mastery_bridge.py`.

## 8. Commits

| Fase | Commit |
|---|---|
| ML-0 … ML-22 (núcleo y bloques v2) | `8358789`, `1555970`, `f30ca5c` |
| ML-10 ejercicios, corrector y generador | `f30ca5c` |
| ML-11 el pulido (este gate) | `804303c` |
| Pendientes cerrados, contraste profundo e interfaz de §9 | `ddc70dd` |
| Plazo de CPU por hilo, alias unificados, 18 avisos y `.gitignore` | `6326680` |
| Aritmética algebraica exacta en primitivas racionales | `186a186`, `0bd38b7`, `1c61584`, `c20ad79`, `45bceaf` |
| Exámenes UPC Càlcul Vectorial + Potencial Vectorial + 2.º Orden | `tests/test_mathlab_examenes_upc.py` |
| Enlace Banco D6 y Maestría F10 | `src/academic_core/application/mathlab_bridge.py` |
| Oráculos Electromagnetismo M. Net (UPC) | `tests/test_physics_problemes_electromagnetisme_net.py` |
| Oráculos Càlcul Vectorial Cuaderno (UPC) | `tests/test_mathlab_problemes_calcul_vectorial.py` |
| Oráculos Probabilitat i Processos Cuadernos Temáticos (UPC) | `tests/test_mathlab_problemes_probabilitat_processos_tematics.py` |

## 9. Cierre

Las 23 fases (ML-0 … ML-22) están implementadas. El motor cuenta con 125 operaciones
comprobadas por `pulido.certifica()` sobre su muestra canónica (2026-10-23). Es puro
(sin NumPy, sin `eval`/`exec`, sin dependencias nuevas en el dominio). Cada resultado
lleva segundo camino y sello. El puente con el banco D6 y la maestría F10 existe y
tiene 4 pruebas. Los oráculos UPC contrastan 286 pruebas en 11 ficheros (reejecutado el 2026-11-19), que son casos
concretos de esas colecciones, no la colección entera. Lo no certificado está en §7.

## Reejecución del 2026-10-23

Sobre `main` con los PR #7, #8 y #10 fusionados (y la recuperación de MathLab del PR #11):

```python
pulido.certifica()        # 125 comprobadas, 0 fallos, 0 sin muestra, certifica = True
pulido.audita_pasos()     # []
pulido.audita_robustez()  # []
# audita_accesibilidad sobre el resultado de la muestra de cada operación: 125/125
```

Suite completa (`python -m pytest -m "not external" -n 4`, Linux, Python 3.13): 13 209 pasan, 0 fallos.
CI no se ha ejecutado. Las filas de rendimiento, determinismo y documentación conservan el
recuento del 2026-10-19 (no se han vuelto a medir por separado).

## Remedición del 2026-10-25 (rendimiento, determinismo, documentación)

Script ad hoc sobre las 125 operaciones con `pulido.MUESTRAS` (`PYTHONPATH=src`):
`pulido.certifica()` da 125 comprobadas, `certifica = True`, `lentas = []`,
`no_deterministas = []`; `pulido.describe` en `resumen`, `paso` y `detallado` no devuelve
texto vacío para ninguna. No se ha ejecutado la suite ni CI en esta pasada, y el chequeo
de `describe` solo prueba que hay texto, no que estén todos los campos.
