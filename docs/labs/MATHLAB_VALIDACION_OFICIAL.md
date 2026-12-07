# MathLab: validación del motor contra soluciones oficiales (AGENTS.md, regla 11)

Catálogo vivo, creado el 2026-11-19 a raíz de la auditoría de MathLab. Cada fila de la §2
significa: **el motor resuelve el ejercicio** por una entrada pública y su salida se compara
con la cifra o clasificación impresa en la solución oficial. Solo cuenta lo que ejecuta el
motor; los tests que comprueban álgebra escrita en el propio test se registran como
exclusiones (§3), no como evidencia de la regla 11.

 Referencia de diseño: `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`,
 `docs/labs/COVERAGE_CATALOG.md` y `docs/specs/PASOS-LATEX-COBERTURA.md`.

## 1. Fuentes y recuento (medido el 2026-11-19; reejecutado el 2026-12-07)

Comando: `PYTHONPATH=src python -m pytest <los 11 ficheros de abajo> -q -p no:cacheprovider`
→ **286 passed, 0 failed, exit 0** (2026-12-07, local; CI no ejecutado). Recuento por
`pytest --collect-only -q`.

| Fuente oficial citada | Fichero | Tests | Entrada al motor |
|---|---|---:|---|
| Exámenes UPC Càlcul Vectorial 2016-2025 (9 convocatorias + parciales) | `tests/test_mathlab_examenes_upc.py` | 26 | `C.calcular` en los casos de la §2; el resto, funciones de dominio |
| Exámenes UPC EDT (guías de J. Jiménez Urroz) | `tests/test_mathlab_examenes_upc_edt.py` | 15 | funciones de dominio |
| Exámenes UPC Probabilitat i Processos 2022-2026 (13 convocatorias) | `tests/test_mathlab_examenes_upc_probabilitat_processos.py` | 15 | `C.calcular` + funciones de dominio |
| Cuaderno oficial Càlcul Vectorial (ETSETB-UPC, 29 p., 121 problemas) | `tests/test_mathlab_problemes_calcul_vectorial.py` | 26 | `C.calcular` en tres casos; el resto, dominio |
| Cuadernos Temáticos Probabilitat i Processos (189 p.) | `tests/test_mathlab_problemes_probabilitat_processos_tematics.py` | 22 | `C.calcular` en Tema 4 P3; el resto, dominio |
| Auditoría de estrés P i P (3 documentos UPC) | `tests/test_mathlab_probabilitat_processos_stress_audit.py` | 16 | `C.calcular` + dominio |
| Batería Cálculo UPC 2015-2022 | `tests/test_mathlab_calculo_certificacion_upc.py` | 16 | funciones de dominio |
| Exámenes Álgebra UPC 2002-2024 | `tests/test_mathlab_algebra_certificacion_upc.py` | 33 | funciones de dominio |
| Certificación gráfica UPC | `tests/test_mathlab_calculo_graficas_certificacion_upc.py` | 15 | `C.calcular` |
| Libro oficial *Problemes d'Electromagnetisme* (M. Net, UPC, 57 p.) | `tests/test_physics_problemes_electromagnetisme_net.py` | 36 | funciones de dominio |
| Auditoría de estrés Electromagnetismo UPC | `tests/test_physics_electromagnetisme_stress_audit.py` | 66 | funciones de dominio |
| **Total** | **11 ficheros** | **286** | |

Estos 286 tests pasan, pero **no son todos evidencia de la regla 11**: la tabla inventaría las
fuentes; la §2 inventaría los casos con comparación trazable y la §3 los excluidos.

## 2. Casos con respuesta oficial trazable

Tolerancia declarada: comparación exacta del texto cuando el motor da forma exacta;
`1e-9` en integrales numéricas; `1e-12` en Stokes, el ángulo, la inversa y el flujo. (Hasta
la segunda pasada del 2026-12-07, 2023-P2 se aceptaba a `1e-5` relativa porque el motor solo
llegaba por cuadratura; ahora da la forma exacta y se compara el texto.)
Las cifras del motor se obtuvieron ejecutando las entradas publicadas aquí, no copiando la
respuesta. Los siete casos marcados **(reparado)** eran tautologías hasta el 2026-11-19.

**Reclasificación del 2026-12-07** (AGENTS.md, regla 11, cláusula «el motor resuelve el
examen; el test solo comprueba»): una fila solo cuenta como **resuelta** si el test transcribe
el enunciado tal cual y el motor produce la cifra pedida. Si el test hace parte de la solución
(reduce la integral, deduce un parámetro, parametriza la superficie, escribe la forma canónica)
la fila es **parcial**; si el motor no puede, **no soportado**. Tras la revisión, tres casos
que antes eran parciales pasan a resueltos porque el test ahora transcribe el enunciado
(2017-P4 y 2016-P4 en cartesianas; 2023-P1 con `direccional`) y se corrigió el motor donde
hacía falta (`direccional` con dirección irracional).

**Segunda pasada del 2026-12-07** (corrección de los defectos abiertos): el motor pasa a
resolver los cinco casos que quedaban parciales o no soportados salvo 2018-P3. Lo que se
añadió al motor, no al test: deducir t₀ de un punto y el ángulo entre dos curvas
(`vectorial`, `angulo_curvas`; 2016-P2); regiones de revolución dadas por sus desigualdades,
con límites cilíndricos, piezas de frontera y normal exterior puestos por el motor (2025-P3);
curvas de nivel de un polinomio de grado 2 con completación de cuadrados (`vectorial`,
`curvas_nivel`; secció 1 P2); integración con parámetros positivos declarados (secció 6 P12);
E[Z] y Var(Z) en la convolución (Tema 4 P3); y paso automático a polares en discos
cartesianos (2023-P2 exacto).

| Caso (fuente / ejercicio) | Oficial | Motor | Estado | Entrada al motor (y lo que hace el test) |
|---|---:|---:|:---:|---|
| UPC, final 01-06-2017, P4 | 25π/6 = 13.0899693900 | `25/6*pi` (exacto) | **resuelto, coincide** | `C.calcular("multiple", iterada)` sobre la región en cartesianas transcrita (antes: integral ya reducida por el test) |
| UPC, final 20-06-2016, P4 | 8/3 = 2.6666666667 | 2.6666666667 | **resuelto, coincide** | `C.calcular("multiple", iterada)` sobre la región transcrita (antes: ∫r³(4−r²)/2 dr escrita a mano) |
| UPC, final 15-01-2018, P2 | silla (0,0); mínimos (1,1), (1,-1) | mismo texto | **resuelto, coincide** | `C.calcular("multivar", criticos)` |
| UPC, final 15-01-2018, P3 | 9π/64 = 0.4417864669 | 0.4417864669 | **parcial** | el enunciado no está transcrito en el repositorio; el test pasa una integral de una variable ya reducida |
| UPC, final 01-06-2021, P2 | silla (0,0); mínimos (1,1), (-3,3) | mismo texto | **resuelto, coincide** | `C.calcular("multivar", criticos)` |
| UPC, final 12-06-2023, P2 | 64π/5 = 40.2123859659 | `64/5*pi` (exacto, `verificado`) | **resuelto, coincide** | `C.calcular("multiple", iterada)` en cartesianas transcritas; el motor detecta el disco y pasa a polares (`multiple.polares_automatico`), contrastado con la cuadratura cartesiana |
| UPC, final 14-06-2024, P1 | sillas (0,0), (-3,-3) | mismo texto, exactamente 2 críticos | **resuelto, coincide** | `C.calcular("multivar", criticos)` (antes solo se buscaba «punto de silla» en el texto) |
| UPC, final 20-06-2016, P2 **(reparado)** | π/2 | `θ = 1/2*pi` | **resuelto, coincide** | `C.calcular("vectorial", angulo_curvas)` con las dos curvas tal cual (paramétrica e implícita) y el punto P; t₀ lo deduce el motor (`DF.parametro_en_punto`) |
| UPC, final 28-05-2025, P1 **(reparado)** | −π = −3.1415926536 | −3.1415926536 (exacto `-pi`) | **resuelto, coincide** | `C.calcular("vectorial", stokes)` sobre la gráfica z = x²−y² del enunciado |
| Cuaderno Càlcul Vectorial, secció 6 P12 **(reparado)** | (4/3)πabc | `4/3*pi*a*b*c` | **resuelto, coincide** | `C.calcular("multiple", iterada)` con `parametros: ["a","b","c"]` (positivos, hipótesis declarada); el motor reescala, integra y contrasta numéricamente con dos juegos de parámetros |
| UPC, final 01-06-2021, P1 **(reparado)** | det J = −2; J⁻¹ = [[−1/2,0],[0,1]] | −2.0; [[−0.5,0],[0,1]] (±1e-16) | **resuelto, coincide** | `TC.teorema_funcion_inversa` |
| UPC, final 12-06-2023, P1 **(reparado)** | √2/4 = 0.3535533906 | `sqrt(2)/4` (exacto) | **resuelto, coincide** | `C.calcular("multivar", direccional)` con û = (1/√2, 1/√2) (antes: cociente de diferencias escrito por el test) |
| UPC, final 28-05-2025, P3 **(reparado)** | ∭f = 3π/10; flujo cono = −π/10 | `3/10*pi`; `-1/10*pi` | **resuelto, coincide** | `C.calcular("multiple", iterada)` con `region: {"desigualdades": ["x^2+y^2 < z^2", "0 < z < 1"]}` y `vectorial` `flujo` con `superficie: {"frontera_de": …, "pieza": "lateral exterior"}`; límites, parametrización y normal exterior los pone el motor |
| Cuaderno Càlcul Vectorial, secció 1 P2 **(reparado)** | centro (−1,2), círculos radio √(k+5); elipses | `(x + 1)^2 + (y - 2)^2 - 5`; centro (−1, 2); `radio = sqrt(k + 5)`; `k > 0: elipses` | **resuelto, coincide** | `C.calcular("vectorial", curvas_nivel)` con f tal cual; la forma canónica la produce el motor y la comprueba como identidad de polinomios |
| UPC Álgebra, examen 12-01-2021 P4c | σ = (2, 2, 1), rango 3 | `Σ = diag(2, 2, 1); rango 3` | **resuelto, coincide** | `C.calcular("algebra", {"calculo":"svd","matriz":[[1,1,-1],[1,1,1],[-1,1,1],[0,0,0]]})` |
| UPC Álgebra, examen 09-01-2023 P4c | σ = (√5, 2), rango 2 | `Σ = diag(sqrt(5), 2); rango 2` | **resuelto, coincide** | `C.calcular("algebra", {"calculo":"svd","matriz":[[2,0],[0,2],[1,0]]})` |
| UPC Álgebra, examen oficial, discusión paramétrica real (`test_mathlab_algebra_certificacion_upc.py:373-387`) | `M=[[a,1],[2,a]]`, det `a²−2`; rango 2 salvo `a=±√2`, donde 1 | `[('a ≠ ±√2', 2), ('a = ±√2', 1)]` | **resuelto, coincide** | `EV.discusion_parametro(M, "a", cuerpo="R")` |
| UPC Álgebra, examen oficial, discusión paramétrica ℝ/ℂ (`:390-406`) | `M=[[a,1],[-1,a]]`: ℝ rango 2 siempre; ℂ rango 1 en `±j`, 2 en el resto | `ℝ [('para todo a ∈ ℝ', 2)]`; `ℂ [('a ≠ ±j', 2), ('a = ±j', 1)]` | **resuelto, coincide** | `EV.discusion_parametro(M, "a", cuerpo="R"/"C")` |
| Cuadernos Temáticos UPC, Tema 4 P3 (`test_mathlab_problemes_probabilitat_processos_tematics.py:206-217`) | `f_Z(z)=1+z` en `[-1,0]`, `1−z` en `[0,1]`; `E[Z]=0`, `Var(Z)=1/6` | dos tramos: `[-1,0] → z+1`; `[0,1] → 1−z` | **resuelto, coincide** (`E[Z] = 0`, `Var(Z) = 1/6`) | `VC.convolucion(…)` para los tramos y `C.calcular("variable_aleatoria", convolucion)`, que da también `E[Z]` y `Var(Z)` integrando la densidad resultante |

Los dos casos de SVD validan los **valores singulares y el rango**. No hay respuesta oficial
impresa para las matrices U,V: su exactitud se comprueba solo con identidades internas
(`AᵀA·V=VΣ²`, `UᵀU=I`, `VᵀV=I`, `UΣVᵀ=A`), que son oráculos locales, no evidencia de regla 11.

Los tres casos añadidos el 2026-11-20 validan otras operaciones, **no** los huecos
que motivaron su búsqueda: los dos de rango paramétrico los resuelve
`EV.discusion_parametro`, mientras que `rango_parametrico` sigue fallando cerrado
en raíces irracionales/complejas y se cuenta como **no soportado** (§3); el de
convolución valida la densidad de una suma de variables (`VC.convolucion`), no
`D.convolucion_distribuciones`. Desde la segunda pasada del 2026-12-07, en Tema 4 P3 el
motor da también `E[Z]` y `Var(Z)` y se comparan con la solución oficial.

**Recuento de la §2 (2026-12-07, segunda pasada):** 19 casos en alcance: 18 resueltos por el motor y coinciden, 1 parcial, 0 no soportados, 0 discrepancias; 0 excluidos *de esta tabla*. El parcial (2018-P3) coincide en la cifra que llega al motor, pero **no cuenta como
resuelto** (regla 11): el enunciado no está en el repositorio y no se puede transcribir. Primera
pasada del mismo día: 13 resueltos, 5 parciales, 1 no soportado. El recuento anterior («19 coinciden») contaba como resueltos casos en
los que el test hacía parte de la solución. No se afirma que sean todos los casos oficiales
del repositorio.

## 3. Exclusiones y huecos declarados

- **Las 7 tautologías detectadas el 2026-11-19 ya no escriben la respuesta a mano.** Tras la
  segunda pasada del 2026-12-07 las siete son resoluciones del motor a partir del enunciado
  transcrito (inversa local, Stokes, direccional, 2016-P2, 2025-P3, secció 1 P2 y el volumen
  del elipsoide con parámetros declarados). `tests/test_mathlab_validacion_oficial.py` impide por AST que vuelvan a
  escribir la respuesta a mano. No se afirma que no queden otras en los 286 tests.
- **Hueco de motor cerrado el 2026-12-07:** `multivar` con `calculo="direccional"` rechazaba
  la dirección (1/√2, 1/√2) por tener componentes irracionales. Ahora reduce una dirección
  proporcional a un vector racional (`varias._direccion_racional`) y aplica la definición por
  límite cuando f no es diferenciable; 2023-P1 se resuelve por la operación pública. Una
  dirección no proporcional a un vector racional sigue sin soporte.
- **Defecto corregido (2023-P2, segunda pasada del 2026-12-07):** el motor da 64π/5 exacto
  (paso automático a polares en discos cartesianos, contrastado con la cuadratura). Cuando no
  hay forma exacta, la estimación de error ya no es optimista: se toma 10 × la mayor diferencia
  entre truncaciones y una cuadratura partida; se comprueba contra SciPy en 3 integrandos
  nombrados (`test_error_estimado_no_es_optimista`), lo que no la convierte en una cota
  demostrada.
- **Sin trazabilidad de documento.** Ningún test de MathLab registra PDF, SHA ni página; como
  mucho, convocatoria + número de problema en la docstring. Circuitos sí lo hace en
  `CIRCUITS_VERIFICACION_PDF.md`. La procedencia de las cifras de la §2 es la que declara cada
  docstring de test, no una lectura programática del PDF.
- **Cobertura parcial de las colecciones.** El gate afirma «casos concretos… no la colección
  entera» (`GATE-MATH-LAB-CERTIFICATION.md:21`). Los 121 problemas del cuaderno y los 13
  exámenes no están recorridos exercise-by-exercise en esta tabla.
- **Filosofía documental.** `MATH_LAB.md:1613` dice «ninguna solución oficial es oráculo» y
  `:1810` prefiere la verificación por segundo camino. Es un diseño defendible, pero no
  sustituye a la comparación exigida por la regla 11; este catálogo es el primer intento de
  hacerla explícita para MathLab.
- **Cifras históricas no reproducibles desde el documento.** El gate dice «240 pruebas en 8
  ficheros»; el recuento actual es 286 en 11 (§1). `COVERAGE_CATALOG.md:468` dice «49 pruebas»
  para `test_mathlab_examenes_upc_probabilitat_processos.py`, que define 15 y no tiene
  `parametrize`. Ambas cifras se corrigen en esta revisión.
- **Operaciones nuevas sin ejercicio oficial (2026-11-19):** `cotas` y `sup_inf` (ML-24) no tienen problemas con solución oficial trazable en el repositorio. Se registran como **gap de regla 11 declarado**, no como evidencia: sus 16 tests propios validan lemmas y casos nombrados contra oráculos locales, no contra fuentes oficiales.
- **Operaciones nuevas sin ejercicio oficial (ML-25, 2026-11-19):** `sustitucion_euler` y `grandes_numeros` tampoco tienen problemas con solución oficial trazable. Se registran como **gap de regla 11 declarado**: los 19 tests propios validan casos nombrados contra oráculos locales (derivación de la primitiva, enumeración binomial independiente y cota de Chebyshev), no contra fuentes oficiales. `grandes_numeros` usa la simulación solo como tercer camino, con semilla y potencia estadística declaradas; no prueba la ley fuerte. Las ampliaciones ML-26/ML-27 añaden las tres formas de Euler sobre torres y cinco leyes iid con cinco cotas; los 57 tests propios siguen siendo evidencia local con oráculos propios, no solución oficial. Poisson se entrega con sello `solo_numerico` y aviso explícito. ML-28/29 añaden los tests de grupos finitos (21) y del verificador de certificados (22), con oráculos propios (fuerza bruta, `pow`, verificación interna); sigue sin haber soluciones oficiales trazables. Las demostraciones citadas no se cuentan como verificadas: el camino heredado `teorema`+`demostracion` se degradó a `solo_numerico`, igual que `verifica_demostracion`. ML-30 añade los oráculos de los tres rechazos corregidos (√2/4 oficial, ida y vuelta de coordenadas, identidad `ln(exp(g))=g`); no hay soluciones oficiales para las reglas nuevas del verificador.
- **Resto de capacidades nuevas (ML-31…ML-35): sin ejercicio oficial trazable.** Autovectores irracionales, rango paramétrico, guía evanescente, resultado de escape, Puiseux en puntos finitos, convolución de distribuciones, colas exponenciales y las 15 reglas del verificador usan oráculos locales (identidades exactas, fuerzas brutas, valores a mano). Se registran como **gap de regla 11 declarado**, no como evidencia. Dos hallazgos concretos de la búsqueda: (a) los dos ejercicios oficiales de rango paramétrico (`a²−2 → ±√2` y `a²+1 → ±j` en `tests/test_mathlab_algebra_certificacion_upc.py`) son **no soportados** por `rango_parametrico`, que falla cerrado en raíces irracionales/complejas — se cuentan como hueco, no se omiten, aunque desde el 2026-11-20 figuran en la §2 como casos resueltos por la operación distinta `EV.discusion_parametro`; (b) los únicos ejercicios oficiales de guía de ondas viven en PhysicsLab (`tests/test_physics_examenes_finales_eafo.py`) y usan otro motor y otro tipo de respuesta, así que se **excluyen con motivo**, no se presentan como evidencia de MathLab. Los U/V de la SVD tampoco tienen respuesta oficial impresa: solo σ y rango entraron en la §2.
- **CI remoto no ejecutado** para esta revisión; la ejecución de 286 tests es local.
- **Criterio 10 del certificador (2026-12-07).** `pulido.certifica()` comprobaba solo la forma
  de la salida; ahora compara además el valor de la muestra canónica de 123 de las 131
  operaciones con una referencia escrita en `mathlab/esperados.py` (8 sin referencia, con
  motivo). Segunda pasada: 130 de 131 con referencia; queda `pulido` (el propio certificador). Esas referencias son oráculos locales recalculados con SymPy, **no** soluciones
  oficiales: no cuentan para la regla 11.

## 4. Lo que NO prueba

Que los solvers sean correctos para toda entrada; que las 286 pruebas cubran todos los
problemas de las fuentes citadas; que el renderizador KaTeX funcione en pantalla real o en el
`.exe`; que la suite completa o el CI pasen. Los 18 casos resueltos de la §2 validan **solo
esos 18 casos**; el parcial valida solo la parte que hace el motor (AGENTS.md, reglas 1-2 y
11). Las capacidades nuevas (regiones de revolución, curvas de nivel, parámetros) se validan
en esos casos y en las regresiones nombradas contra SymPy/SciPy, no para toda región o
polinomio.
