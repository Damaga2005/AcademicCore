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
`EV.discusion_parametro`; `rango_parametrico` fallaba cerrado en raíces
irracionales/complejas y desde el 2026-12-07 también los resuelve (se cuentan en la §5); el de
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
- **Actualización del 2026-12-07:** `sup_inf`, `grandes_numeros`, `grupos`, autovectores irracionales, SVD y convolución de densidades tienen ya ejercicios oficiales (MIT, Dartmouth) en la §5. `sustitucion_euler` solo tiene el caso a = 1; el general, con a simbólico, no está soportado. Las tres viñetas siguientes se conservan como registro histórico: lo que sigue abierto está en la lista de la §5.
- **Operaciones nuevas sin ejercicio oficial (2026-11-19):** `cotas` y `sup_inf` (ML-24) no tienen problemas con solución oficial trazable en el repositorio. Se registran como **gap de regla 11 declarado**, no como evidencia: sus 16 tests propios validan lemmas y casos nombrados contra oráculos locales, no contra fuentes oficiales.
- **Operación `geometria` sin ejercicio oficial (2026-12-24):** rectas, planos y cónicas, y con ella `transformar` a fracciones simples o completando el cuadrado, `inversa` como fórmula, `algebra` autovectores y `modular` cambio de base, no tienen todavía un problema con solución oficial trazable. Es un **gap de la regla 11**. Lo que hay son casos al azar comprobados con cuentas aparte (`tests/test_mathlab_geometria_analitica.py`, `tests/test_mathlab_otras_formas.py`).
- **Operaciones nuevas sin ejercicio oficial (ML-25, 2026-11-19):** `sustitucion_euler` y `grandes_numeros` tampoco tienen problemas con solución oficial trazable. Se registran como **gap de regla 11 declarado**: los 19 tests propios validan casos nombrados contra oráculos locales (derivación de la primitiva, enumeración binomial independiente y cota de Chebyshev), no contra fuentes oficiales. `grandes_numeros` usa la simulación solo como tercer camino, con semilla y potencia estadística declaradas; no prueba la ley fuerte. Las ampliaciones ML-26/ML-27 añaden las tres formas de Euler sobre torres y cinco leyes iid con cinco cotas; los 57 tests propios siguen siendo evidencia local con oráculos propios, no solución oficial. Poisson se entrega con sello `solo_numerico` y aviso explícito. ML-28/29 añaden los tests de grupos finitos (21) y del verificador de certificados (22), con oráculos propios (fuerza bruta, `pow`, verificación interna); sigue sin haber soluciones oficiales trazables. Las demostraciones citadas no se cuentan como verificadas: el camino heredado `teorema`+`demostracion` se degradó a `solo_numerico`, igual que `verifica_demostracion`. ML-30 añade los oráculos de los tres rechazos corregidos (√2/4 oficial, ida y vuelta de coordenadas, identidad `ln(exp(g))=g`); no hay soluciones oficiales para las reglas nuevas del verificador.
- **Resto de capacidades nuevas (ML-31…ML-35): sin ejercicio oficial trazable.** Autovectores irracionales, rango paramétrico, guía evanescente, resultado de escape, Puiseux en puntos finitos, convolución de distribuciones, colas exponenciales y las 15 reglas del verificador usaban oráculos locales (actualización en la §5: rango paramétrico, colas exponenciales y `induccion_suma` ya tienen ejercicio oficial) (identidades exactas, fuerzas brutas, valores a mano). Se registran como **gap de regla 11 declarado**, no como evidencia. Dos hallazgos concretos de la búsqueda: (a) los dos ejercicios oficiales de rango paramétrico (`a²−2 → ±√2` y `a²+1 → ±j` en `tests/test_mathlab_algebra_certificacion_upc.py`) eran **no soportados** por `rango_parametrico`; desde el 2026-12-07 los resuelve y cuentan en la §5 (en la §2 cuentan por la operación distinta `EV.discusion_parametro`); (b) los únicos ejercicios oficiales de guía de ondas viven en PhysicsLab (`tests/test_physics_examenes_finales_eafo.py`) y usan otro motor y otro tipo de respuesta, así que se **excluyen con motivo**, no se presentan como evidencia de MathLab. Los U/V de la SVD tampoco tienen respuesta oficial impresa: solo σ y rango entraron en la §2.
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

## 5. Fuentes universitarias externas para ML-24…37 (2026-12-07)

Búsqueda pedida el 2026-12-07: ejercicios con solución oficial de universidades de primer
nivel para las capacidades ML-24…37, que hasta entonces solo tenían oráculos locales. Los
PDF se descargaron para leer el enunciado y la respuesta y **no** se guardan en el
repositorio. Cada caso lo ejecuta `tests/test_mathlab_validacion_oficial_internacional.py`
por `C.calcular`; el test transcribe los datos del enunciado y la respuesta oficial y no hace
ninguna parte de la solución. Lo que necesitó el motor se añadió al motor:

- `sup_inf` admite la imagen `{f(x) : x ∈ I}` de una función racional con |·| sobre un
  intervalo abierto, cerrado o no acotado. Los candidatos son f' = 0, los puntos angulosos,
  los extremos y los límites laterales. Si hay un polo dentro, una raíz irracional o una
  función no racional, la operación falla cerrada. Una malla de 4000 puntos contrasta el
  resultado.
- `grandes_numeros` devuelve `cota_inferior_dentro` = máx(0, 1 − cota de Chebyshev) y
  `probabilidad_dentro` = 1 − cola exacta, para que P(.2 < A₁₀₀ < .4) salga del motor y no
  de una resta en el test.

Tolerancias declaradas:
- σ y λ irracionales: valor de las dos formas a 1e-12 absoluto (misma cantidad con distinta
  sintaxis, p. ej. `5*sqrt(5)` y √125).
- Probabilidades impresas «a seis decimales»: ±5e-7. Las impresas con dos o tres cifras
  («about .92», «better than .99»): media unidad de la última cifra, y en los «better than»
  además la cota del motor debe superar la cifra impresa.
- Autovectores: salvo escala.
- Pares (uᵢ, vᵢ) de la SVD: salvo un signo simultáneo, que la propia solución de 18.06SC
  declara arbitrario. Con σ = 0 (columnas u₂, v₂ de la SVD completa) los signos son
  independientes y se comparan uno a uno.
- Primitivas: diferencia constante en 5 puntos a 1e-12; con el parámetro a de 18.01SC, para
  a ∈ {0.5, 1, 3.2}.
- Densidades y convoluciones a trozos: las dos formas evaluadas en 3-5 puntos por tramo a 1e-12
  (con λ simbólico, para λ ∈ {0.5, 1, 2.3}).
- Supremos, ínfimos, cotas, tamaños de muestra y rangos: texto, entero o `Fraction` exactos.

Ampliaciones del motor de esta segunda pasada (2026-12-07), cada una con sus tests propios:
- `sustitucion_euler` admite **un parámetro de escala** (∫dx/√(a²+x²)): comprueba que
  p·f(p·u) no depende de p, integra con p = 1, deshace el cambio x = a·u, verifica la
  derivada para tres valores de a y declara la hipótesis `a > 0`. Otras formas con
  parámetro (√(a²−x²), √(a+x²), x/√(a²+x²)) fallan cerradas.
- `variable_aleatoria` / `convolucion` acepta `parametros` (λ > 0) y comprueba la
  convolución para λ ∈ {1/2, 1, 7/3}. Corrige además un fallo de verificación: si el valor
  exacto no se podía evaluar, se tomaba como 0 y la comprobación era vacía; ahora es
  `DISCREPANT`. Las densidades con soporte en toda la recta se convolucionan con una
  **integral gaussiana exacta** (producto de exponenciales con exponente cuadrático en x,
  coeficiente cuadrático racional negativo). Normal + uniforme (erf) sigue fallando cerrada.
- `grandes_numeros` añade la ley **uniforme continua** (cola exacta por Irwin–Hall hasta
  n = 300; por encima, `solo_numerico` con aviso) y tres cálculos **sin ley**:
  `chebyshev_intervalo`, `tamano_desviacion` y `tamano_chebyshev`, con unidades
  (m, cm, mm, km) y comprobación de que el n devuelto es el mínimo.
- `algebra/svd` con `completa: True` completa U y V con bases de N(Aᵀ) y N(A) y comprueba
  UᵀU = I, VᵀV = I y UΣVᵀ = A.
- `senales/convolucion` admite texto (`exp(-t)*u(t)`) y señales causales **no integrables**
  (u∗u = t): devuelve y(t) y declara `∫y diverge` en vez de fallar.
- `espacios/rango_parametrico` calcula el rango en **raíces irracionales o complejas** del lugar
  excepcional (factor de grado 2 o 3 sin raíz racional) con Gauss exacto en ℚ[x]/(h),
  contrastado con los menores módulo h; `cuerpo: "C"` cuenta las raíces no reales. Grado ≥ 4
  falla cerrado.
- `verifica_demostracion` gana la regla 16, `induccion_suma`: Σ_{k=base}^{n} t(k) = F(n) con
  base y paso F(n+1) = F(n) + t(n+1) re-derivados como identidad polinómica exacta.
- `cotas`, sin `orden` explícito, afina las cotas (órdenes 6, 10, 14, 18) hasta decidir.

Tercera pasada (2026-12-07): los 4 no soportados pasan a resolverse en el motor, y se añaden
8 casos oficiales. Cada ampliación tiene tests propios con oráculo independiente en
`tests/test_mathlab_ampliaciones_ml24_37.py`.
- `grandes_numeros/extremos_intervalo`: ínfimo y supremo de P(X ∈ I) dados E[X] y var(X),
  con I = (a, b) o [a, b] (`cerrado`), simétrico o no, y μ dentro o fuera de I (ampliado en la
  cuarta pasada; antes solo intervalo abierto simétrico con μ dentro).
  - Cada extremo tiene dos pruebas exactas: una ley testigo de dos o tres puntos comprobada
    en `Fraction` (suma 1, media, varianza) y un certificado dual, una cuadrática g ≥ 0 con
    g ≥ 1 en el conjunto y E[g] igual al valor. Si coinciden, el valor es el óptimo.
  - μ dentro de I y σ² < (μ − a)(b − μ): la masa máxima fuera es σ²/(σ² + d²) por un lado
    (Cantelli) o (4σ² + (d₂ − d₁)²)/(d₁ + d₂)² por los dos (Selberg). Si σ² ≥ (μ − a)(b − μ),
    el ínfimo es 0 y el supremo 1 (Bhatia–Davis).
  - μ fuera de I: ínfimo 0 alcanzado y supremo σ²/(σ² + d²) (Cantelli, d = distancia al borde).
  - Si un extremo no se alcanza (por ser I abierto o cerrado), se da una familia de leyes que
    se acerca a él.
  - σ² = 0 o a ≥ b: fallo cerrado.
- `verifica_demostracion`, regla 17 `induccion_producto`:
  Π_{k=inicio}^{n} t(k) {=, ≤, ≥, <, >} F(n), con t racional en k y
  F(n) = R(n)·b^(αn+β)·Π(n + cᵢ)! (R racional, b > 0 racional, α y β enteros, |cᵢ| ≤ 4,
  como factores de primer nivel; 2ⁿ, n!, (n+1)! y 2^(−n) admitidos desde la cuarta pasada).
  - Base: producto exacto.
  - Paso: signo exacto de F(n)·t(n+1) − F(n+1) para todo entero n ≥ base, por cota de
    Cauchy de las raíces. En las desigualdades se exige además t(n+1) > 0.
  - El factor común bⁿ·(n!)ᵐ > 0 se saca del paso y el signo se decide sobre la parte
    racional.
  - Si la base o el paso no cierran, o F sale de esa forma (2^(n/2), (−2)ⁿ, √n), sale
    `discrepa`. Un término t(k) con potencias de k en el exponente no se admite.
- `campos/corte`: ω_corte = nπc/a y f_corte = nc/(2a) con la anchura a simbólica o numérica
  (modo n). Un segundo camino comprueba numéricamente que β²(ω_c) = 0 con cambio de signo.
- `distribucion/convolucion` con una función abstracta f(t) o letras en los impulsos: criba
  simbólica de Σ g(t)·c·δ⁽ᵏ⁾(αt − β).
  - Admite k ≤ 3, α racional ≠ 0, β y c sin t, y g(t) suave.
  - Reglas: δ⁽ᵏ⁾(α(t − τ)) = δ⁽ᵏ⁾(t − τ)/(|α|αᵏ); g·δ⁽ᵏ⁾ se reduce por Leibniz;
    f ∗ δ⁽ᵐ⁾(t − τ) = f⁽ᵐ⁾(t − τ).
  - Hipótesis declaradas: f de clase Cᵐ y g de clase Cᵏ.
  - Contraste: instancias concretas por `leer` + `convolucion_con_impulsos`, que reduce la
    escala y Leibniz por su cuenta.
  - Fallo cerrado: δ(a·t) con a simbólico, δ(t² − a), productos de deltas y k ≥ 4.
- `cotas` acota `exp`, potencias x^y con base > 0 (como exp(y·ln x)) y literales decimales
  exactos.
  - Corrige un fallo previo de `sqrt_bounds`: con un radicando no entero (√(1/4)) daba un
    intervalo erróneo y «sqrt(1/4) > 1» salía demostrada.
  - Una forma no reconocida (sin(1)) pasa de `ValueError` crudo a `UNSUPPORTED`.
- `limite` sin lado avisa «límite lateral por la derecha/izquierda» cuando el dominio solo
  deja un lado (√x en 0).

| Caso (fuente / ejercicio) | Oficial | Motor | Estado |
|---|---|---|:---:|
| MIT 18.100B Analysis I, Fall 2010, PS2 P3(a) — {\|x\|/(1+\|x\|) : x∈ℝ} | sup 1, inf 0 | `sup = 1 (no se alcanza); inf = 0 (se alcanza)` | **resuelto, coincide** |
| MIT 18.100B, PS2 P3(b) — {x/(1+x) : x > −1} | sup 1, inf −∞ | `sup = 1; inf = -oo` | **resuelto, coincide** |
| MIT 18.100B, PS2 P3(c) — {x + 1/x : 1/2 < x < 2} | inf 2, sup 5/2 | `sup = 5/2; inf = 2` | **resuelto, coincide** |
| Grinstead & Snell (Dartmouth), *Introduction to Probability*, Ej. 8.3, n = 100 | Chebyshev ≤ .21; P(.2<A<.4) ≥ .79; real ≈ .962549 | `21/100`; `79/100`; 0.9625486… (exacto) | **resuelto, coincide** |
| Grinstead & Snell, Ej. 8.3, n = 1000 | ≤ .021; ≥ .979; real ≈ 1 | `21/1000`; `979/1000`; 1 − 1.2e-10 | **resuelto, coincide** |
| Grinstead & Snell, Ej. 8.5 (§8.1), n = 100 uniformes en [0,1], ε = .1 | «about .92» | `cota_inferior_dentro = 11/12` | **resuelto, coincide** |
| Grinstead & Snell, Ej. 8.5, n = 1000 | «better than .99» | `119/120` | **resuelto, coincide** |
| Grinstead & Snell, Ej. 8.5, n = 10 000 | «better than .999» | `1199/1200` | **resuelto, coincide** |
| Grinstead & Snell, Ej. 7.3 — suma de dos U[0,1] | f_Z = z en [0,1], 2 − z en (1,2] | `z en [0, 1]; -z + 2 en [1, 2]` | **resuelto, coincide** |
| Grinstead & Snell, Ej. 7.4 — suma de dos Exp(λ), λ simbólico | λ² z e^(−λz) | `exp(-l*z)*l^2*z en [0, +∞]` | **resuelto, coincide** |
| Grinstead & Snell, Ej. 7.5 — suma de dos N(0,1) | e^(−z²/4)/√(4π) | `exp(-1/4*z^2)*sqrt(pi)/(2*pi) en [−∞, +∞]` | **resuelto, coincide** |
| MIT 18.06SC Linear Algebra, Fall 2011, sesión Fibonacci (Ses. 2.9) — A = [[1,1],[1,0]] | λ = (1±√5)/2, x = (λ, 1) | `1/2 ± 1/2·√5`; P = [(λ, 1) \| (λ, 1)] | **resuelto, coincide** |
| MIT 18.06SC, Lecture 29 summary (Ses. 3.5) — A = [[4,4],[−3,3]] | Σ = diag(4√2, 3√2); U = [[1,0],[0,−1]]; V = (1/√2)[[1,1],[1,−1]] | `diag(4*sqrt(2), 3*sqrt(2))`; (u₂, v₂) con el signo opuesto | **resuelto, coincide** (convenio de signo) |
| MIT 18.06SC, Lecture 29 summary — A = [[4,3],[8,6]], σ₁, u₁, v₁ | σ₁ = √125; u₁ = (1,2)/√5; v₁ = (.8,.6) | `diag(5*sqrt(5))`; mismos u₁, v₁; rango 1 | **resuelto, coincide** |
| MIT 18.06SC, Lecture 29 summary — [[4,3],[8,6]], u₂, v₂ de la SVD completa | u₂ = (2,−1)/√5, v₂ = (.6,−.8) | `(-2/5*sqrt(5), 1/5*sqrt(5))`, `(-3/5, 4/5)` | **resuelto, coincide** (signos libres con σ = 0) |
| MIT 18.703 Modern Algebra, Spring 2013 (J. McKernan), Lecture 4, Ex. 4.18 | \|U₅₀₀₀\| = 2000 | 2000 | **resuelto, coincide** |
| MIT 18.703, Lecture 4 — U₆ | {1, 5}, cíclico de orden 2 | `[1, 5]`, cíclico, orden 2 | **resuelto, coincide** |
| MIT 18.703, Lecture 4 — U₈ | 3, 5, 7 de orden 2; no cíclico | órdenes 2, 2, 2; `es_ciclico: False` | **resuelto, coincide** |
| MIT 18.01SC Single Variable Calculus, Fall 2010, «Hyperbolic Sine», solución de d) — ∫dx/√(1+x²) | sinh⁻¹x + c | ln\|√(1+x²) + x\| (diferencia constante con asinh) | **resuelto, coincide** |
| MIT 18.01SC, «Hyperbolic Sine» d) — ∫dx/√(a²+x²) con a simbólico | sinh⁻¹(x/a) + c | `ln\|x/a + √((x/a)² + 1)\|`, hipótesis `a > 0` | **resuelto, coincide** |
| MIT 6.041 Spring 2006, PS8 3(a) — E[X] = 7, var 9, cota de P(4 ≤ X ≤ 10) | P(\|X−7\| ≥ 3) ≤ 1 ⇒ cota 0, no informativa | `cota_cola 1`, `cota_inferior 0`, `informativa False` | **resuelto, coincide** |
| MIT 6.041, PS8 5(b) — σ ≤ 1.5 m, σ_H < 0.01 m | n > 22500 | `umbral 22500`, `n_minimo 22501` | **resuelto, coincide** |
| MIT 6.041, PS8 5(c) — 99 % a menos de 5 cm (Chebyshev) | n ≥ 90000 | `n_minimo 90000` | **resuelto, coincide** |
| MIT 6.003 Signals and Systems, Fall 2011, HW5 P2 — u ∗ u | t·u(t) | `[0, ∞): t; ∫y diverge` | **resuelto, coincide** |
| MIT 6.003, HW5 P2 — u ∗ e^(−t)u | (1 − e^(−t))u(t) | `[0, ∞): 1 - exp(-t)` | **resuelto, coincide** |
| MIT 6.003, HW5 P2 — e^(−t)u ∗ e^(−2t)u | (e^(−t) − e^(−2t))u(t) | `[0, ∞): -exp(-2·t) + exp(-t); ∫y = 1/2` | **resuelto, coincide** |
| MIT 6.003, HW5 P2 — e^(−t)u ∗ e^(−t)u | t·e^(−t)u(t) | `[0, ∞): exp(-t)·t; ∫y = 1` | **resuelto, coincide** |
| UPC Álgebra, examen oficial (`test_mathlab_algebra_certificacion_upc.py:373-387`) — [[a,1],[2,a]] por `rango_parametrico` | rango 1 si a = ±√2, 2 en el resto | `rango genérico 2; a = ±√2: rango 1` | **resuelto, coincide** |
| UPC Álgebra (`:390-406`) — [[a,1],[−1,a]] sobre ℝ | rango 2 para todo a ∈ ℝ | `a = ±j no reales: rango 2 en todo ℝ` | **resuelto, coincide** |
| UPC Álgebra (`:390-406`) — [[a,1],[−1,a]] sobre ℂ | rango 1 en a = ±j, 2 en el resto | `a = ±j: rango 1` | **resuelto, coincide** |
| MIT 6.042J Fall 2005, In-class problems week 3 (sol.) — 1³ + … + n³ = (n(n+1)/2)², n ≥ 1 | cierto para todo n ≥ 1 | `induccion_suma`: `probada` | **resuelto, coincide** |
| MIT 6.042J Fall 2010, Recitation 2 (sol.) — Σ k(k+1) = n(n+1)(n+2)/3, n ≥ 1 | cierto para todo n ≥ 1 | `induccion_suma`: `probada` | **resuelto, coincide** |
| Putnam 1968 A1 (MAA) — 22/7 − π = ∫₀¹ x⁴(1−x)⁴/(1+x²) dx | 22/7 − π (> 0, luego π < 22/7) | `cotas`: `pi < 22/7: demostrada` (orden 10); `integrar`: `-π + 22/7` | **resuelto, coincide** |
| MIT 6.041, PS8 3(b) — mínimo y máximo de P(4 < X < 10) con media 7 y varianza 9 | 0 (se alcanza) y arbitrariamente cerca de 1 (no se alcanza) | `extremos_intervalo`: ínfimo 0 alcanzado (½ en 4, ½ en 10); supremo 1 no alcanzado, familia 3/4, 99/100, 9999/10000 | **resuelto, coincide** |
| MIT 6.042J Fall 2005, PS2 P1 — 1·3·5⋯(2n+1)/(2·4·6⋯(2n+2)) ≥ 1/(2n+2) | cierto para n ≥ 1 | `induccion_producto` (Π_{k=0}^{n} (2k+1)/(2k+2), base 1): `probada` | **resuelto, coincide** |
| MIT 8.03SC Vibrations and Waves, Fall 2016, Practice Final 1 (sol.), P1(c) — guía de anchura a | ω_corte = πc/a, f = c/(2a) | `campos/corte`: `pi*c/a`, `c/(2*a)`, hipótesis a > 0 | **resuelto, coincide** |
| MIT 18.03SC Fall 2011, Practice Problems 26 (sol.), 3(b) — f(t) ∗ δ(t − a), f y a genéricos | f(t − a) en t > 0 | `f(t - a)`, hipótesis f continua en t − a | **resuelto, coincide** |
| MIT 18.01SC Fall 2010, «Limits and Discontinuity» (ex05sol), 1 — lím_{x→0} √x | lateral por la derecha: 0 | `0` + aviso «límite lateral por la derecha» | **resuelto, coincide** |
| 18.01SC ex05sol, 2 — lím_{x→−1} 1/(x+1) | −∞ por la izquierda, ∞ por la derecha | `no existe: por la derecha +∞, por la izquierda −∞` | **resuelto, coincide** |
| 18.01SC ex05sol, 3 — lím_{x→1} 1/(x−1)⁴ | ∞ | `+∞` | **resuelto, coincide** |
| 18.01SC ex05sol, 4 — lím_{x→0} \|sin x\| | 0 (bilateral) | `0`, sin aviso de lado | **resuelto, coincide** |
| 18.01SC ex05sol, 5 — lím_{x→0} \|x\|/x | 1 por la derecha, −1 por la izquierda | `no existe: por la derecha 1, por la izquierda -1` | **resuelto, coincide** |
| MIT 18.01SC Fall 2010, «Limits at Infinity of eˣ/x and x/eˣ» (ex88sol), a) | ∞ | `+∞` | **resuelto, coincide** |
| 18.01SC ex88sol, b) — lím x/eˣ | 0 | `0` | **resuelto, coincide** |
| Notre Dame Math 10860 (Spring 2020), Homework 5 sol., ej. 4 — ¿e^π o π^e? | e^π > π^e | `cotas`: `e^pi > pi^e: demostrada`; `pi^e > e^pi: falsa` | **resuelto, coincide** |
| MIT 6.042 Spring 2002, Solutions to In-Class Problems 11, P11(b) — media 200, σ = 7, fracción con ≥ 235 créditos | cota «tight» 1/26 (Chebyshev unilateral) | `extremos_intervalo` en [235, ∞): supremo 1/26, alcanzado | **resuelto, coincide** |
| MIT 6.042 Spring 2005, PS2 Solutions, P1 — (1 − 1/2)(1 − 1/3)⋯(1 − 1/n) = 1/n, n ≥ 2 | cierto | `induccion_producto` (inicio 2, base 2): `probada` | **resuelto, coincide** |
| University of Queensland, MATH1061 workbook, sol. 4.3 P2 — n! > 2ⁿ para n ≥ 4 | cierto | `induccion_producto` (Π_{k=1}^{n} k, base 4, cota 2ⁿ): `probada` | **resuelto, coincide** |
| Stanford EE102 (S. Boyd), Homework 2-4 Solutions, P7(a) — entrada u = δ | y = h | `h(t)` | **resuelto, coincide** |
| Stanford EE102, P7(b) — h = δ | y = u (no hace nada) | `x(t)` (entrada renombrada) | **resuelto, coincide** |
| Stanford EE102, P7(d) — h = δ′ | y = u′ (derivador) | `x'(t)` | **resuelto, coincide** |
| Stanford EE102, P7(e) — h = δ(t − 1) | y = u(t − 1) (retardo) | `x(t - 1)` | **resuelto, coincide** |
| Stanford EE102, P7(c) — h = escalón | y = ∫_{−∞}^{t} u (integrador) | `∫_{-∞}^{t} x(s) ds` | **resuelto, coincide** |
| Stanford EE102, P7(f) — h = pulso en [0, 1] | y = ∫_{t−1}^{t} u | `∫_{t - 1}^{t} x(s) ds` | **resuelto, coincide** |
| Ulaby & Yagle, *Signals and Systems: Theory and Applications*, sol. Exercise 1-7 — derivada de x(t) = 2u(t − 3) − 2u(t − 4) (figura) | 2δ(t − 3) − 2δ(t − 4) | `2·δ(t − 3) + -2·δ(t − 4)` | **resuelto, coincide** |
| Ulaby & Yagle, sol. Exercise 2-7 — u(t) ∗ δ(t − 3) − u(t − 4) ∗ δ(t + 1) | 0 | `convolucion` con la expresión transcrita con «∗»: `0` | **resuelto, coincide** |
| MIT 6.003, HW5 P3 — qué par de a, b, c da cada convolución dibujada | elección gráfica | — | **excluido**: respuesta de identificación sobre figuras, no un valor calculable |
| MIT 6.003 Spring 2010, Quiz 2 P1 — dibujar x₁ ∗ x₂ | gráfica | — | **excluido**: la respuesta oficial es una gráfica sin valores impresos |

En 6.041 PS8 se leen el enunciado (PS8) y la solución (PS8 sol.). La respuesta del Putnam
1968 A1 está en el propio enunciado («Prove that … = 22/7 − π»); no hay solución oficial
publicada por la MAA en abierto y se cita el enunciado tal como lo recoge el archivo Kalva. El
caso de la UPC ya contaba en la §2 por `EV.discusion_parametro`; aquí cuenta por
`rango_parametrico`, que es otra operación. Los 7 límites de 18.01SC (ex05, ex88) son de
`limite` (ML-2), no de ML-24…37; se añadieron aquí porque ejercen el aviso de lado nuevo y no
se suman al recuento de la §1. En 6.042J PS2 P1 el test escribe el cociente del enunciado con
la notación de producto Π (transcripción de la misma expresión, no un paso de la
demostración); en UQ 4.3 P2, n! se escribe Π_{k=1}^{n} k, que es su definición. En Stanford
EE102 la entrada se llama u en la fuente y x en el test, porque en el motor u(t) es el
escalón (cambio de nombre de una variable muda). Los casos de Stanford y Ulaby son de ML-32
(distribuciones).

Cuarta pasada (2026-12-07), búsqueda de fuentes para los casos ampliados:
- `extremos_intervalo` acepta semirrectas (`a: "-oo"` o `b: "oo"`), con Cantelli como óptimo
  (testigo de dos puntos y certificado dual exactos).
- Corregido un defecto introducido en la propia ampliación de la criba: con `f: "u(t)"`, el
  escalón se tomaba por función abstracta y la criba fallaba al derivarlo (`NO_RULE`). Ahora
  se normaliza `u` antes de decidir el camino, y se deriva solo hasta el orden necesario.
- No se halló solución oficial para δ(αt − β) con α ≠ ±1, g(t)·δ ni intervalos acotados no
  simétricos: siguen validados solo por tests propios.

Quinta pasada (2026-12-07), para el parcial y los no soportados de la cuarta:
- `distribucion/convolucion` con una entrada abstracta x(t) y un núcleo concreto con tramos
  (`DS.convolucion_abstracta`).
  - Cada tramo (a, b) de h da ∫_{t−b}^{t−a} h(t − s)·x(s) ds, o c·∫ x(s) ds si h es
    constante en el tramo. Cada impulso c·δ⁽ᵏ⁾(t − p) da c·x⁽ᵏ⁾(t − p).
  - Hipótesis declarada: x localmente integrable y las integrales convergen.
  - Contraste: con x gaussianas de prueba, la integral en λ coincide con el resultado en s
    (Simpson; tolerancia 1e-6).
  - Solo se usa cuando la criba simbólica (núcleos con solo deltas) no se aplica.
- `distribucion/convolucion` sin `f` acepta una suma de convoluciones escrita con «∗» (liga
  más que + y −), p. ej. `u(t) ∗ delta(t-3) - u(t-4) ∗ delta(t+1)`
  (`DS.convolucion_combinada`).
  - Cada producto se calcula con `convolucion_distribuciones` y la suma con `_normalizar`.
  - Contraste: la suma, evaluada en puntos a ambos lados de cada corte, coincide con la
    suma de los términos.
  - Un término sin «∗» o un producto sin soporte compacto falla cerrado.
- Sexta pasada (2026-12-07, «límites que quedan»):
  - `leer` desarrolla un factor que multiplica a una suma entre paréntesis con u o δ
    (`3*(u(t-1)-u(t-2))`, `t*(u(t)-u(t-2))`, anidado y producto de dos sumas) antes de
    cortar en términos (`DS._expandir`). Contraste en los tests: la expresión sin desarrollar
    evaluada en Python fuera de los saltos.
  - `convolucion_abstracta` admite letras en el núcleo (`u(t-a)-u(t-b)`, `k*exp(-a*t)*u(t)`,
    `A*(u(t+T/2)-u(t-T/2))`, `c*delta(t-a)`; `DS._conv_abstracta_letras`), término a término:
    G(t)u(t − τ) → ∫_{−∞}^{t−τ} G(t − s)x(s) ds, G(t)u(τ − t) → ∫_{t−τ}^{∞}, dos términos ±G
    del mismo sentido se juntan en una integral orientada (vale sea cual sea el orden de las
    letras), c·δ⁽ᵏ⁾(t − τ) → c·x⁽ᵏ⁾(t − τ). Segundo camino: letras → racionales en 4 órdenes,
    núcleo concreto por `leer` y ∫ h(λ)x(t − λ) dλ por Simpson. Falla cerrado con dos escalones
    en un término, argumento no lineal con letras o coeficiente de t no racional.
  - Posiciones conocidas solo numéricamente (raíces sin forma cerrada, p. ej. `u(t^3+t-1)`):
    límites y áreas con 12 cifras, sello `solo_numerico` y aviso; antes fallaba.
  - No es una prueba general: los contrastes son puntos y valores de las letras concretos.

**Recuento de la §5 (2026-12-07, quinta pasada):** 56 casos en alcance: 56 resueltos por el motor y coinciden, 0 discrepancias, 0 parciales, 0 no soportados; 2 excluidos (con motivo en la tabla).

Comando: `PYTHONPATH=src python -m pytest tests/test_mathlab_validacion_oficial_internacional.py -q -p no:cacheprovider`
→ **56 passed** (36 funciones, algunas parametrizadas; local, 2026-12-07; CI no ejecutado). Los
2 excluidos no tienen test. En Stanford P7 (c), (f) la variable muda de integración es s en el
motor y τ en la fuente; se compara el texto.

Fuentes:
[18.100B PS2 sol.](https://ocw.mit.edu/courses/18-100b-analysis-i-fall-2010/ebad7d7b82ee61ea72fbab92a3e5937f_MIT18_100BF10_pset2sol.pdf) ·
[Grinstead & Snell, versión 4-7-2006](https://math.dartmouth.edu/~m20s16/prob.pdf) ·
[18.06SC Ses. 2.9](https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/d05795355f5cbe35356a4a1b39658336_MIT18_06SCF11_Ses2.9sum.pdf) ·
[18.06SC Ses. 3.5 (SVD)](https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/d273f75ee2552a5c3c35ccab37e5edce_MIT18_06SCF11_Ses3.5sum.pdf) ·
[18.703 Lecture 4](https://ocw.mit.edu/courses/18-703-modern-algebra-spring-2013/50c134275caf32dbf4430ab097185157_MIT18_703S13_pra_l_4.pdf) ·
[18.01SC ex101sol](https://ocw.mit.edu/courses/18-01sc-single-variable-calculus-fall-2010/f5a44e75403692c5cfbf7882a79d77d3_MIT18_01SCF10_ex101sol.pdf) ·
[6.041 PS8](https://ocw.mit.edu/courses/6-041-probabilistic-systems-analysis-and-applied-probability-spring-2006/0000675e0fb1f022b0d3771e5488ebd2_ps08.pdf) ·
[6.041 PS8 sol.](https://ocw.mit.edu/courses/6-041-probabilistic-systems-analysis-and-applied-probability-spring-2006/87f0733dfcbd36cd72bb074b7506a85c_ps08_sol.pdf) ·
[6.003 HW5](https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/d8643589e135c5852360a69a3c0932df_MIT6_003F11_hw05.pdf) ·
[6.003 HW5 sol.](https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/7a9202a622ab3e7228a86d351bf3ab63_MIT6_003F11_sol05.pdf) ·
[6.003 S10 Quiz 2 sol.](https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/9c2f69fc6b30958c1f50b5a5357e02c8_MIT6_003F11_S10q2_sol.pdf) ·
[6.042J F05 cp3w sol.](https://ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-fall-2005/2809a6ba2f57debbea3eea1e14a0b09b_cp3wsol.pdf) ·
[6.042J F05 PS2 sol.](https://ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-fall-2005/8bea23439d60f510ef449d9bfa3b8340_ps2sol.pdf) ·
[6.042J F10 Rec. 2 sol.](https://ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-fall-2010/d428ae6b0f85ba4c6520e0830e5f3964_MIT6_042JF10_rec02_sol.pdf) ·
[18.03SC Practice Problems 26 sol.](https://ocw.mit.edu/courses/18-03sc-differential-equations-fall-2011/99ff928b98e46f6cd996cedaf7f3e7a1_MIT18_03SCF11_rec_17s26_sol.pdf) ·
[8.03SC F16 Practice Final 1 sol.](https://ocw.mit.edu/courses/8-03sc-physics-iii-vibrations-and-waves-fall-2016/1af043879ea3b10e385332f8cfc1f500_MIT8_03SCF16_PracticeFinalExam1_Solutions.pdf) ·
[Putnam 1968 (archivo Kalva)](https://prase.cz/kalva/putnam/psoln/psol681.html) ·
[18.01SC ex05sol](https://ocw.mit.edu/courses/18-01sc-single-variable-calculus-fall-2010/5014374a5054c09b52041b1fe02774ba_MIT18_01SCF10_ex05sol.pdf) ·
[18.01SC ex88sol](https://ocw.mit.edu/courses/18-01sc-single-variable-calculus-fall-2010/30e0d666646354593044bb9e2349bd02_MIT18_01SCF10_ex88sol.pdf) ·
[Notre Dame Math 10860 HW5 sol.](https://www3.nd.edu/~dgalvin1/10860/10860_S20/10860-homework5_sols.pdf) ·
[6.042 S02 In-Class Problems 11 sol.](https://courses.csail.mit.edu/6.042/past-devel/archive/spring02/handouts/miscellaneous/week12/problems-sol.pdf) ·
[6.042 S05 PS2 sol.](https://courses.csail.mit.edu/6.042/past-devel/archive/spring05/psets/pset2.pdf) ·
[UQ MATH1061 sol. 4.3 P2](https://courses.smp.uq.edu.au/MATH1061Ips/wkbooksols/chap4/S4_3_2solution.htm) ·
[Stanford EE102 HW 2-4 sol.](https://web.stanford.edu/class/ee102k/hw234sol.pdf) ·
[Ulaby & Yagle, soluciones de ejercicios](https://ss2.eecs.umich.edu/pdf/ulaby_exercise_solutions.php).

**Sigue sin ejercicio oficial (gap de regla 11 declarado):**
- `verifica_demostracion`: 2 de sus 17 reglas tienen ahora ejercicio oficial
  (`induccion_suma`, dos casos; `induccion_producto`, tres, uno con 2ⁿ); las otras 15 no. Las soluciones de 18.100B PS1 y PS2 P2 son
  demostraciones en prosa; pasarlas a certificado sería trabajo del test, y no se ha hecho.
- `cotas`: π < 22/7 y e^π > π^e. Las cotas de γ (literatura declarada) y las comparaciones con
  funciones que `cotas` no acota (trigonométricas) no tienen ejercicio.
- Las correcciones de ML-30.
- Guía evanescente y resultado de escape (ML-31). La guía oficial hallada (8.03) solo pide el
  corte; 8.01 F16 PS8 (escape) es un enunciado sin solución publicada. Puiseux en puntos
  finitos sin ejercicio.
- `D.convolucion_distribuciones` con datos concretos: Ulaby 2-7 resuelto (suma de
  convoluciones con «∗»); 6.003 sigue excluido (gráfico). La convolución de una entrada
  abstracta con un núcleo no constante por tramos (p. ej. e^(−t)u(t)) sigue sin ejercicio
  oficial en la dirección h → y: la búsqueda del 2026-12-07 (6.003 F11 HW5, Stanford EE102,
  Ulaby, búsquedas web) solo encontró entradas concretas o el problema inverso (dada la
  relación integral, hallar h), que no es la operación del motor. Tampoco hay ejercicio
  oficial para núcleos con letras ni para posiciones solo numéricas.
- Criba simbólica: δ(αt − β) con |α| ≠ 1, g(t)·δ y δ″/δ‴ sin ejercicio oficial; δ y δ′ sí
  (Stanford EE102). `extremos_intervalo` en intervalos acotados no simétricos o cerrados, sin
  ejercicio; semirrecta (Cantelli) sí (6.042 S02).
- RealRoot de grado ≥ 5, Lagrange/d'Alembert y Puiseux fraccionario (ML-36).
- `ln` de sumas dominantes y `sqrt(S²)` (ML-37).
- Valores exactos de raíces y ángulos, soluciones complejas, derivada de orden n, independencia y base
  ortonormal (2026-12-24): sin ejercicio oficial; solo pruebas propias y al azar.
- Autovectores complejos, integral en un triángulo y suma de dados (2026-12-24): igual.
- Funciones a trozos, propiedades de matrices, `Aⁿ`, Cholesky, QR y espectral con raíces, racionalizar,
  segundo grado con una letra, dos sucesos, divisores y primos (2026-12-24): igual.
- Progresiones, término general, recurrencias, ecuaciones con enteros, curvatura, centro de una placa, recorrido
  y singularidades esenciales (2026-12-24): igual.
- Exponencial, normas y condición de una matriz, decimales en fracción, ecuaciones en un intervalo, media con pesos y
  parábola por foco y directriz (2026-12-24): igual.
- Función que cumple unas condiciones, límite que tiene que valer algo, puntos con una pendiente, f a partir de f′, urnas,
  dados y cartas, leyes contadas con palabras y rectas y planos pedidos por condiciones, problemas de máximos y mínimos,
  recuentos y ecuaciones contadas (2026-12-25): igual.

**Lo que no prueba:** que `sup_inf`, `grandes_numeros`, `grupos`, `diagonalizar`, `svd`,
`convolucion`, `sustitucion_euler`, `senales`, `rango_parametrico`, `verifica_demostracion`
`cotas`, `campos/corte`, `distribucion` o `limite` sean correctas en general. Los 56 casos
resueltos validan solo esos 56 ejercicios (AGENTS.md,
reglas 1-2 y 11).

## 6. PAU de Matemáticas II, universidades públicas de Madrid, curso 2025-2026 (2026-12-25)

Tres exámenes modelo, cada uno con el documento «MATEMÁTICAS II–SOLUCIONES (Documento de trabajo orientativo)» en el mismo PDF. Los
PDF se leyeron para copiar enunciado y respuesta y **no** se guardan en el repositorio. Los pasa
`tests/test_mathlab_validacion_oficial_pau_madrid.py` por «Detectar» y la calculadora, que es lo que usa la pantalla.

41 apartados en alcance: 25 resueltos por el motor y coinciden, 11 parciales, 5 no resueltos, 0 discrepancias.

| Examen | Apartados | Resueltos | Parciales | No resueltos |
|---|---:|---:|---:|---:|
| UAH, modelo orientativo PAU 2026 | 15 | 10 | 2 | 3 |
| UAM, matematicas-ii-rep1 | 12 | 6 | 5 | 1 |
| UCM, matemáticas-ii-25 | 14 | 9 | 4 | 1 |

Fuentes:
- UAH: <https://precomunicacion.uah.es/export/sites/uah/es/admision-y-ayudas/.galleries/Coordinacion-EvAU/Modelo-PAU-Matematicas-II-2026.pdf>
- UAM: <https://www.uam.es/uam/media/doc/1607052241528/matematicas-ii-rep1.pdf>
- UCM: <https://www.ucm.es/file/matemÁticas-ii-25>

Un parcial compara la cifra oficial, pero la prueba ha hecho algún paso, y por eso no cuenta como resuelto. Lo que falta en cada uno:

- UAH 1b1 (no resuelto): la recta del plano de vuelo que va al punto más cercano a C: pide encadenar una proyección y una recta.
- UAH 1b2 (no resuelto): el ángulo con un punto que hay que construir antes, a mitad de la distancia.
- UAH 3b (parcial): p sale de restar a 1 el apartado a), y el 60 % de 100 bolsas lo cuenta la prueba.
- UAH 5.1a (parcial): que las hipótesis de Bolzano piden continuidad lo pone la prueba, y falta mirar el signo en los extremos.
- UAH 5.1b (no resuelto): demostrar que la raíz es única en una función a trozos.
- UAM 1a (parcial): el 15 % y el 25 % de los que llegan tarde los resta la prueba.
- UAM 1b (parcial): el 15 % y el 95 % de puntuales los resta la prueba.
- UAM 2 (parcial): plantear qué se integra y qué se hace máximo lo pone la prueba; el área roja, 37/16, es una resta que no se hace.
- UAM 4.1b (no resuelto): construir una tercera recta que forme un triángulo rectángulo con las otras dos.
- UAM 4.2a (parcial): que el lado del cubo es esa distancia lo pone la prueba, y falta el volumen, 8/27.
- UAM 4.2b (parcial): que otro vértice es la proyección lo pone la prueba.
- UCM 1 (parcial): las ecuaciones las escribe la prueba a partir del problema con palabras.
- UCM 3b1 (parcial): que la distancia entre las dos paralelas es la de C a s lo pone la prueba.
- UCM 4.2a (parcial): «a lo sumo uno lo hace mal» lo pasa la prueba a «al menos nueve lo hacen bien».
- UCM 4.2b (parcial): que más de 180 es no llegar al 10 % de errores lo cuenta la prueba.
- UCM 5.1b (no resuelto): justificar que hay una tangente paralela para cualquier b.

En la 4.1 de la UCM el PDF escribe el suceso contrario con una raya encima, que se pierde al copiar el texto; se comprobó mirando la
página. Tolerancias: texto exacto si la respuesta lo es; media unidad de la última cifra impresa si es decimal; en la 4.2 b) de la UCM,
1e-4, porque el propio documento da por buenas 0,0019 y 0,002.

No se pudieron obtener el modelo de la UPM ni otros dos de la UAM (la descarga falló), y los de Salamanca de 2024 y 2025 traen
criterios de corrección, no soluciones. Esto valida esos 25 apartados, no la asignatura entera.
