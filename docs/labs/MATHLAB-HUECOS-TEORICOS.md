# MathLab: inventario de operaciones, teorías y teoremas ausentes

Catálogo vivo, creado el 2026-11-19. Inventaria **funcionalidad que el propio repositorio
declara como no implementada**, no huecos de cobertura de tests (esos están en
`MATHLAB_VALIDACION_OFICIAL.md`) ni pasos sin LaTeX (en `PASOS-LATEX-COBERTURA.md`).

Regla de lectura (AGENTS.md, 1-2, 8): un ítem aparece aquí solo si hay una afirmación
documental o un mensaje de rechazo del motor que lo respalde. «No aparece con ese nombre»
es evidencia, no prueba de inexistencia: puede existir con otro nombre (p. ej. el teorema
del valor intermedio está implementado como `bolzano`).

## 1. Método y alcance

- Fuentes documentales: `docs/labs/MATH_LAB.md`, `docs/labs/COVERAGE_CATALOG.md`
  (familias M-00…M-19), `docs/roadmap/ROADMAP.md`, `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`,
  `README.md` y el spec de LaTeX.
- Fuente de código: ~130 módulos de `src/academic_core/domain/circuits/mathlab/` y los
  tests `tests/test_mathlab_*.py`. Búsqueda de `UnsupportedError`, `_no(...)`, `NO_RULE`,
  `NotImplementedError`, `TODO/FIXME` y de los nombres de teorema del syllabus.
- No se ejecutó la suite completa; sí se comprobaron las coincidencias de texto y se
  ejecutaron los casos señalados cuando era necesario.

## 2. Lo que sí hay (contexto para no sobreclamar)

131 operaciones registradas (`pulido.certifica()`, medido localmente el 2026-11-19;
125 antes de ML-24, 127 tras ML-24, 129 tras ML-25/26/27 y 131 desde ML-28/29).
Entre los teoremas/métodos implementados y con evidencia:
Rolle, Bolzano y valor medio (`calculo_extra.py`); función implícita e inversa, Weierstrass,
Schwarz/Clairaut (`teoremas_calculo.py`); Cayley-Hamilton, rango-nulidad, Gershgorin y
teorema espectral (`teoremas_lineales.py`); Green, Stokes, Gauss, Fubini y Leibniz; teorema
central del límite; KKT y Markowitz; Galois con certificado de Dedekind; Parseval y Bessel
en espacios de Hilbert; Cramér-Rao, Neyman-Pearson y ROC; teorema maestro, Liu-Layland, RTA,
Bellman, Kraft y Huffman; Euler-Cauchy, Clairaut, Picard, Wronskian, splines, QR y Jordan.

## 3. Huecos con nombre en el syllabus y sin implementación verificada

| # | Hueco | Fuente (línea) | Evidencia de ausencia | Estado |
|:-:|---|---|---|---|
| 1 | **Supremo e ínfimo** (T1, números reales) | `MATH_LAB.md:130`, `:1204` | 0 coincidencias de `supremo`/`ínfimo`/`infimo` en `src/` y tests | **Cerrado** (2026-11-19): operación `sup_inf`, commit `d2bea069` |
| 2 | **Cotas racionales** (justificar `2√2 < π`, `e < 3` sin calculadora) | `MATH_LAB.md:1168` | 0 coincidencias de `cotas racionales` | **Cerrado** (2026-11-19): operación `cotas`, commit `04bb32e1` |
| 3 | **Sustituciones de Euler** (integrales irracionales) | `MATH_LAB.md:1196` (la fila de Euler está en `:1197`) | 0 coincidencias de `sustitución de Euler`; el integrador usa completar cuadrados y sustituciones trig/hiperbólicas | **Cerrado** (2026-11-19, ampliado ML-26/ML-27): operación `sustitucion_euler`; **las tres formas** de Euler con √a, √c o √D racional o irracional (torres sobre ℚ(√·) en `euler_torres.py`), cualquiera forceable con `forma: 1\|2\|3`. Alcance: `P(x)·(√Q)^±1` con `P` polinómico racional; siguen fuera otros radicales y `P` no polinómica |
| 4 | **Ley de los grandes números** | `MATH_LAB.md:271` | Solo aparece como justificación; 0 coincidencias en código; sin operación ni test | **Cerrado** (2026-11-19, ampliado ML-26/ML-27): operación `grandes_numeros`; ley débil iid para Bernoulli, binomial, uniforme discreta, geométrica y binomial negativa (colas exactas en `Fraction`, sin resto truncado) y Poisson parcial declarado; cotas de Markov, Chebyshev, Cantelli, Hoeffding y Chernoff; `n ≤ 2000`, presupuesto explícito y semilla de petición. La ley fuerte sigue fuera de alcance |
| 5 | **Teoría de grupos general** | `COVERAGE_CATALOG.md:525` («grupos/cuerpos cuando proceda») | Solo aritmética de cuerpos finitos y certificado de resolubilidad en `galois.py`; no hay motor de grupos | **Cerrado en alcance finito** (2026-11-19, ML-28): operación `grupos` con `grupos.py`: ℤₙ, ℤₙ*, Sₙ (n≤7), Dₙ, Aₙ, productos ciclicos; orden, inversos, potencias, subgenerado, generadores, ciclos/signo, clases laterales, normalidad y cociente, con verificación interna de cierre/asociatividad/Lagrange. Fuera: infinitos, presentaciones con relaciones, palabra e isomorfismo general |
| 6 | **Demostrador formal general** | `MATH_LAB.md:220`, `:1637` | Declarado ausente; `teoremas_calculo.py` tiene 6 trazas axiomáticas fijas y `demuestra.py` patrones concretos | **Parcial / limitación declarada** (2026-11-19, ML-29/30/33/34/36): operación `verifica_demostracion` con `pruebas.py`: verificador de **17 reglas** con kernel exacto que **rederiva** cada paso (la decimoséptima, del 2026-12-07, es `induccion_producto`: Π_{k=inicio}^{n} t(k) {=, ≤, ≥, <, >} F(n) con t racional en k y F(n) = R(n)·b^(αn+β)·Π(n + c)! (R racional, b > 0, α, β enteros), base exacta y paso por signo exacto de F(n)·t(n+1) − F(n+1) en todos los enteros n ≥ base; la decimosexta, también del 2026-12-07, es `induccion_suma`: Σ_{k=base}^{n} t(k) = F(n) con base y paso re-derivados, polinomios de grado ≤8; la decimoquinta, añadida el 2026-11-20, es `division_polinomica`: A ≡ B·Q + R con `grado(R) < grado(B)`, grados ≤8 y coeficientes racionales; no ejecuta el algoritmo de Euclides ni prueba unicidad). Algebraicas: identidad, sustitución, transitividad, hipótesis, teorema. Finitas: `pertenencia_finita` (≤64) y `cuantificador_finito` (≤500, sin anidamiento). Numéricas: `desigualdad_cadena` (2–16 racionales, monótona), `congruencia` (\|a\|,n ≤ 10¹²; decisión y transitividad), `por_casos` (≤64 valores, conclusiones ya verificadas). Nuevas: `induccion_polinomica` (grado ≤8, bases 1–4 en 0..8), `absurdo` (2–8 cadenas racionales), `recurrencia_lineal` (forma cerrada acotada `c·b^n·n^k`, sin unicidad) y `raiz_exacta` (R²=E con signo exactamente decidible; caso acotado `sqrt(S²)=|S|` por semántica declarada del nodo `abs`, no por cálculo de signo). Los certificados falsos o tautológicos se rechazan. El sello falso del camino heredado `teorema`+`demostracion` se degradó a `solo_numerico`: **ambos caminos** etiquetan las 6 trazas de manual como no verificadas. Fuera: cuantificadores infinitos, alternancia, lógica de predicados general, cadenas no monótonas, álgebra de cociente, exhaustividad sobre ℝ, inducción anidada, recurrencias de orden superior, raíces simbólicas anidadas, refutación simbólica general, prosa libre y demostrador general |

## 4. Rechazos explícitos del motor (triaje 2026-11-19)

Cada fila partía de un mensaje real de `UnsupportedError` (o `NO_RULE`), no de una
inferencia. El triaje distingue cuatro clases, porque **no todo es trabajo pendiente**:
*imposible por matemáticas*, *resuelto ya* (inventario obsoleto), *decisión de alcance*
y *factible con trabajo*. Los rechazos son **fail-closed por diseño** (`mvexpr.py:1925`
exige motivo en español y prohíbe el fallback silencioso); no hay `xfail` que los oculte.

| Área | Evidencia | Clasificación | Estado real |
|---|---|---|---|
| Polinomios, Abel-Ruffini | `cubica.py:167`; `algebra_lineal.py:223` | **Imposible por matemáticas** para fórmula por radicales; el mensaje es correcto | La **computación exacta** ya existe y ahora también la usan los llamadores: `inversa_raices_reales` en Laplace y la base homogénea de EDO emiten `RealRoot` certificados para factores de grado ≥5, con verificación de Bézout/congruencia y acuerdo numérico. En Laplace, un factor de grado ≥5 con raíces complejas da la inversa por residuos numéricos **marcada como aproximada** (sello `solo_numerico`; decisión del usuario 2026-11-22, que revierte el fallo cerrado de 9c36c7d en ese caso); factores repetidos y resto no exacto siguen fallando cerrado |
| EDO no lineales | `edo.py:1314-1317` | **Imposible en general** (no existe algoritmo de solución cerrada; la resolubilidad es indecidible); el rechazo es la respuesta correcta | Se añadió una familia exacta más: Lagrange/d'Alembert acotada `y = (2/3)·t·y′ + (λ/6)·(y′)²`, con hipótesis comprobada por derivación y solución verificada por sustitución. `λ=0`, coeficientes irracionales y otras formas siguen rechazados; la lista nunca será "completa" |
| Integración, `integracion.py:323` | «sin primitiva de …» | **Imposible en general** en elementales (Liouville/Risch); factible por patrones | El caso Risch no elemental de `MATH_LAB.md:438` **ya está implementado** con la serie Ei (`integracion.py:1062-1128`, cableada en `:294-302`): el inventario estaba obsoleto |
| Límites, Puiseux | `limites_termino_principal.py:768` | **Resuelto** | `_puiseux` cubre 0, ±∞, puntos finitos y laterales; el guardo de `:768` ya delega en la sustitución `x = p ± sᵈ` y devuelve una `_Serie` de orden fraccionario. Oráculo `decimal` a 60 cifras. Falla cerrado con raíces pares, exponentes no racionales o puntos no exactos |
| Límites, `ln(ln(ln))` | `limites_termino_principal.py:1516` (`_no("ln(ln(ln)) no está implementado")`; línea medida el 2026-12-07) | **Decisión de alcance** | `ln(ln(x))` **sí funciona** y está testado; el inventario exageraba. Añadir una quinta escala `(ln ln ln)^t` tendría un radio de regresión alto en `_suma`, `_producto`, `_valor` y `_texto_termino`, con valor docente escaso |
| Límites, superexponencial | `limites_termino_principal.py:1369`, `:1321` | **Parcialmente resuelto** | `_por_logaritmo` cubre el fondo, el `ln` de términos `sup` y ahora `f` con signo cambiante cuando `|f|→0` de forma decidible (se sigue el signo por separado). `ln` de una suma finita se resuelve factorsando el término dominante y probando que el resto es despreciable por comparación exacta de escalas. Falla cerrado con dominantes comparables o de signo no fijo, o cuando el término principal cancela con otro término externo; la escala sigue siendo de 4 dimensiones |
| Γ exacta | `gamma.py:41` | **Imposible en el lenguaje actual** (ℚ + radicales + π + e + elementales) | Para `p/q`, `q≥3`, no hay forma cerrada conocida; Γ(1/3), Γ(1/4) se conjeturan trascendentes. Una constante simbólica Γ(p/q) con reflexión y multiplicación de Gauss sería un **cambio de lenguaje**, decisión de alcance, no una "forma cerrada" |
| Distribuciones, δ·δ | `distribuciones.py:493` | **Indefinido por matemáticas** | En la teoría de Schwartz solo se define distribución × función suave. Adoptar Colombeau sería otra teoría; se mantiene el rechazo |
| Distribuciones, convolución | `distribuciones.py:721` | **Resuelto para soporte compacto**, con límite permanente | `convolucion_distribuciones` aplica bilinealidad con δ⁽ⁿ⁾ e integración por tramos; verifica ∫(f∗g)=∫f·∫g, longitud de soporte y cuadratura. Trenes infinitos, `u∗u`, integrales divergentes o indecidibles y δ de orden > 4 siguen fallando cerrado |
| Álgebra lineal, autovectores irracionales | `algebra_lineal.py:350` | **Resuelto para espectro cuadrático** | `diagonalizar` calcula `ker(A−λI)` sobre ℚ(√d) con `algebraico.Elem`, convierte a `mx.Root` y verifica `A·P = P·D` exactamente; 2×2, 3×3 mixto, repetidos y simétricos. Falla cerrado con espectro cúbico/cuártico, complejo o radicales anidados; sin fallback numérico |
| Álgebra lineal, SVD exacta U,V | `algebra_lineal.py:995` (`_svd_cuadratica`, medida el 2026-12-07) | **Resuelto para espectro cuadrático** | `_svd_cuadratica` reutiliza las torres de `diagonalizar`: V por autoespacios, U = A·V·Σ⁻¹, Gram-Schmidt y normalización exactas. Verificado con `AᵀA·V = VΣ²`, `UᵀU=I`, `VᵀV=I` y `UΣVᵀ=A` (exacto más Decimal). Grado ≥3, complejo y raíces anidadas siguen fallando cerrado |
| `matrices_avanzadas.py:1201` | «descomposición espectral no disponible» | **No es un rechazo** | Es un invariante interno. El límite real es `:1348` (no diagonalizable sobre ℚ) y se reduce a la fila de autovectores |
| Rango paramétrico | `espacios.py:722-723` | **Resuelto** | `rango_parametrico` interpola menores k×k, toma el rango genérico y calcula el lugar excepcional por gcd; cableado como `espacios`/`calculo: "rango_parametrico"`. Oráculo: Gauss exacto en puntos muestreados. Desde el 2026-12-07, raíces irracionales o complejas de un factor de grado 2 o 3 se discuten en ℚ[x]/(h) (Gauss exacto contrastado con menores mod h; `cuerpo: "C"` para las no reales). Factores irracionales de grado ≥ 4 o más de un parámetro fallan cerrado |
| Operadores, cambio curvilíneo | `operadores.py:376-377` | **Resuelto en esta tanda** | Se compone por cartesianas con los mapas ya existentes; se conservan la invariancia de norma y `_comprueba_base`. Oráculo: ida y vuelta `a→de→a` e igualdad de norma |
| Fases no π/2 en fasores | `fasores.py:326-332` | **Decisión de alcance** | Es un contrato de interfaz entre laboratorios con tests que lo fijan; relajarlo cambiaría la semántica de CIRCUITS_LAB, no es un fallo |
| Guía en corte | `campos.py:447` | **Resuelto** | β = iα, campo ∝ e^{−αz}, H en cuadratura y ⟨Sz⟩ = 0. Verificación: dispersión β²+kc²=(ω/c)², residuo de Helmholtz y continuidad ω→ωc±. Rama propagante intacta; el caso exacto en corte usa una banda de tolerancia declarada |
| Energía no confinada | `fisica.py:303` (`_resultado_escape`, medida el 2026-12-07) | **Resuelto como resultado declarado** | Sin órbita cerrada no hay período: se devuelve `tipo="escape"`, `periodo=None` con motivo, U∞ verificado y v∞ = √(2(E−U∞)/m) comprobada por conservación de energía. Falla cerrado si U∞ no existe o no converge (coseno, potencial no acotado); la rama confinada no cambia |
| Colas exponenciales en señales | `senales.py:576` | **Resuelto cuando la cola es integrable decidiblemente** | Se corrigió `_producto_txt` (factor muerto `0·(...)`), se integra la cola hasta t y se calcula `lim_{t→∞}` con el motor; el sello sube a `verificado` cuando todas las piezas son exactas. La cola indecidible sigue `solo_numerico` con aviso; la no integrable se rechaza |
| Derivada direccional | `varias.py:506-536` | **Resuelto en esta tanda** | Se mantiene ∇f·û y, si falla, se usa la definición `(f(p+tû)−f(p))/t` con `C.calcular("limite")`. Caso oficial UPC √2/4 reproducible; el camino numérico sigue siendo solo verificación |

**Consecuencia para el inventario:** las filas "resueltas" dejan de contarse como trabajo
pendiente; las "imposibles" e "indefinidas" son **límites permanentes declarados**, no deuda;
y las "factibles" son mejoras acotadas con oráculo nombrado. Ninguna de ellas se afirma
comprobada en toda su clase: solo se ejecutaron los casos nombrados y los gates dirigidos.

## 5. Familias del catálogo — reconciliación 2026-11-19

Las etiquetas antiguas (17 de 20 PENDIENTE/PARCIAL) eran **deuda de sincronización**,
no código ausente: las 20 familias tienen operaciones registradas y probadas en casos
nombrados. Se han reconciliado en `COVERAGE_CATALOG.md` con estados que no confunden
registro con certificación:

| Estado | Familias | Evidencia y límite |
|---|---|---|
| CERTIFICADO **en alcance acotado** | M-06, M-08 | M-06: tabla por id, 101+41 pruebas y auditoría de apuntes; M-08: 15+22 pruebas con soluciones oficiales nombradas. Ninguno cubre toda entrada ni la colección completa; CI no ejecutado |
| IMPLEMENTADO_SIN_CERTIFICAR | M-00, M-01, M-02, M-03, M-04, M-09, M-10…M-16, M-18, M-19 | Operaciones registradas (`C.registrar`) y ejercitadas por sus ficheros de test; la certificación de familia exigiría gate propio y validación oficial, que no existe |
| IMPLEMENTADO_PARCIAL | M-05, M-07, M-17 | Amplio registro y pruebas, con límites declarados (SVD/rango paramétrico, EDO no lineales, frontera SIGNALS_LAB) |

**Conflicto documental parcialmente resuelto:** `MATH_LAB.md:64` y `:1971-2015` afirmaban
que esas familias estaban «completamente implementadas, certificadas y verificadas».
Se ha corregido la afirmación a «implementado en alcance acotado, muestras canónicas
comprobadas, sin corrección general». Las operaciones (`discreta`, `codigos`,
`informacion`, `refuerzo`, `aprende`, `finanzas`, `deteccion`, `campos`, `hilbert`…) están
registradas y probadas; lo que no existe es su certificación como familia.

## 6. Fuera de alcance decidido

MATLAB (ejecución real; hay un transpilador sintáctico en alcance acotado); propiedades de
sistemas y respuesta en frecuencia (SIGNALS_LAB); cuantización SQNR salvo la calculadora;
lectura de figuras del enunciado (sin OCR); criterios 4 y 9 del gate (juicio y orden de
entrega). La decisión de frontera es `MATH_LAB.md:1655` (D6: qué va a otros laboratorios),
pero la decisión global de alcance es `MATH_LAB.md:1660` (D11); el inventario citaba antes
la línea equivocada. La contradicción con §17 se ha reconciliado en ese apartado: D11 se
mantiene como decisión histórica y §17 se lee como implementación en alcance acotado,
no como certificación general. Sigue fuera: variable compleja general (solo analítica),
Laplace 3D, GCN, juegos de tablero y ejecución de MATLAB.

## 8. Defectos de valor hallados en la auditoría del 2026-12-07

No son huecos de syllabus sino **resultados falsos o sobreafirmados** de operaciones que sí
existen. Se registran aquí para que no se pierdan (AGENTS.md, regla 8).

**Corregidos (con regresión en `tests/test_mathlab_regresion_auditoria_2026_12.py`):**

| Operación | Defecto | Corrección |
|---|---|---|
| `fasor` | ignoraba `expr` (3·cos(2t+π/4) → `1·cos(0)`), truncaba la amplitud con `int()` y tomaba un texto como fase | lee la senoide A·cos/sin(ωt+φ), rechaza claves desconocidas, argumentos no lineales y amplitudes no exactas |
| `laurent`, `residuo`, `integral_contorno` | polo reconocido por la forma o por el **texto** del denominador: ∮1/(z−2) en \|z\|=3 daba 0, `laurent` dividía entre 0; sello «verificado» fijo | serie exacta en ℚ(i) para racionales, serie general truncada si no; orden del polo calculado; coeficientes contrastados por fórmula de Cauchy (trapecio, 256 puntos); contorno contrastado por cuadratura (2048 puntos); `discrepa` si no coincide |
| `armonicos` | normalización redondeada a 4 decimales; fase de Condon-Shortley aplicada dos veces | normalización exacta √((2l+1)(l−\|m\|)!/(4π(l+\|m\|)!)); signo una vez; comprobación de la EDO de Legendre en 5 puntos y de la norma por Simpson |
| `multivar` `direccional` | rechazaba direcciones con componentes irracionales (1/√2, 1/√2) | reduce direcciones proporcionales a un vector racional |
| certificador `pulido` | no comparaba valores (una derivada falsa certificaba) | criterio 10 con `esperados.py` (123/131; 130/131 tras la segunda pasada, ver abajo) |

**Corregidos en la segunda pasada del 2026-12-07 (antes «abiertos»; regresiones en el mismo
fichero, contra SymPy, mpmath o SciPy):**

| Operación | Defecto | Corrección | Evidencia |
|---|---|---|---|
| `multiple` `iterada` en cartesianas con raíces en los límites | sin forma exacta (64π/5 solo numérico); estimación de error ≈ 500× optimista | paso automático a polares cuando dos niveles consecutivos describen un disco, semidisco o cuadrante (exacto y contrastado con la cuadratura cartesiana); sin forma exacta, el error declarado es 10 × la mayor diferencia entre truncaciones y una cuadratura partida | `test_upc_2023_06_12_problema_2_integral_cono_cilindro` (64π/5 exacto), `test_polares_automaticas_en_disco_cartesiano`, `test_error_estimado_no_es_optimista` (3 integrandos vs SciPy; no es una cota demostrada) |
| `multiple` con parámetros simbólicos | `variables sin integrar` | `parametros: [...]` declara constantes **positivas** (hipótesis en la traza); el motor reescala, separa K(parámetros)·base, integra y contrasta con la cuadratura de la región original para dos juegos de valores. Sin declarar, sigue rechazándose | `test_seccio6_problema12_volum_elipsoide` ((4/3)πabc), `test_integral_con_parametros_positivos` |
| `limite._laurent` | el último coeficiente podía salir con relleno | `_s_compone` trunca a la precisión absoluta conocida; se reintenta hasta tener n coeficientes exactos; en Puiseux se devuelven solo los conocidos | `test_serie_del_limite_no_rellena_el_ultimo_coeficiente` (vs `sp.series`) |
| `integral_contorno` | polos irracionales o de factores de grado ≥3 → `UnsupportedError` | residuos en ℚ[x]/(s) (`polos_algebraicos.py`); suma exacta por traza si los polos interiores forman un factor racional, por expresiones exactas por raíz si las hay, y si no `solo_numerico` con error estimado | `test_contorno_en_polos_algebraicos` (contornos vs mpmath), `test_residuo_en_polo_algebraico_coincide_con_sympy` (residuos en i√2, √2, (−1+i√3)/2, 2^(1/3) vs SymPy; sigue fallando cerrado con denominador no polinómico (1/sin z) |
| `probabilidad` (Bayes) | «P(B \| B)» | la evidencia toma el primer nombre libre (B, E, D, S, O, Ev) o el que se pase; si coincide con una hipótesis, `BAD_INPUT` | `test_bayes_no_confunde_evidencia_con_hipotesis` |
| `integrar` divergente | `exacto = None` y paso de Fubini falso | «diverge (…)» con sello `verificado` (comparación en el límite, exacta); el intento general va en una traza aparte y no deja pasos falsos | `test_integral_divergente_da_el_veredicto_y_no_justifica_con_continuidad` |
| `bessel` | serie truncada presentada como igualdad | «J_n(x) ≈ …» con la cota del resto y su dominio; contraste con la representación integral en 4 puntos | `test_bessel_es_aproximacion_con_cota_comprobada` (cota vs mpmath) |
| `prob_basica.decision_bayes_umbral` | modelo continuo desconocido → `NameError` (`_no` sin definir) | `UnsupportedError` | `test_decision_bayes_modelo_desconocido_falla_cerrado` |

**Capacidades añadidas en la misma pasada (para cerrar casos parciales de la regla 11):**
`vectorial` `angulo_curvas` (con `DF.parametro_en_punto`), regiones de revolución por
desigualdades (`vectorial.region_revolucion`, en `multiple` con `region` y en `flujo`/`gauss`
con `frontera_de`), `vectorial` `curvas_nivel` (`algebra.curvas_nivel`, solo con centro:
I₂ ≠ 0) y `E[Z]`/`Var(Z)` en `variable_aleatoria` `convolucion`. Límites declarados:
regiones de revolución solo alrededor del eje z con a ≤ z ≤ b constantes y como mucho una
cota inferior y otra superior de x² + y²; curvas de nivel parabólicas (I₂ = 0) no soportadas.

**Siguen abiertos:**

| Hueco | Estado |
|---|---|
| Verificadores externos (`C.registrar_verificador`) | ningún laboratorio registra uno en producción: DigitalLab no expone hoy un motor de tablas de verdad o CRC reutilizable, y conectarlo es trabajo de otro laboratorio (fuera de alcance, AGENTS.md). Solo los tests registran verificadores de prueba |
| `esperados.py` | `pulido` sin referencia (es el propio certificador): `certifica_valores` sigue siendo `False` y se dice |
| UPC 15-01-2018 P3 | parcial: el enunciado no está en el repositorio |
| ML-24…ML-37 | parcialmente cubierto (2026-12-07, quinta pasada): `MATHLAB_VALIDACION_OFICIAL.md` §5 tiene 56 casos en alcance (MIT, Dartmouth, Notre Dame, Stanford, Queensland, Michigan/Ulaby, UPC, Putnam), los 56 resueltos por el motor y coincidentes (quinta pasada: entrada abstracta ∗ núcleo a trozos y sumas de convoluciones con «∗»), 0 parciales, 0 no soportados y 2 excluidos (respuestas gráficas de 6.003). 7 casos son de ML-2 (límites de 18.01SC). Siguen sin ejercicio oficial 15 de las 17 reglas del verificador, ML-30, la guía evanescente, el resultado de escape, Puiseux, la criba con escala o factor g(t), los extremos en intervalos acotados no simétricos, la convolución de x genérica con núcleo no constante, con letras o con posiciones solo numéricas (sexta pasada: implementadas y contrastadas con oráculos propios, sin ejercicio oficial), ML-36 y ML-37 |

## 7. Límites

- No se afirma que no exista una implementación equivalente con otro nombre.
- No se inventaron teorías ausentes que el syllabus no menciona (Banach, martingalas,
  programación lineal y teoría de categorías no aparecen en el syllabus de MathLab).
- No se ejecutó la suite completa ni CI. Los estados de §3-§6 son inventario, no certificación.
- La reconciliación del §5 es documental: registrar y probar una operación en casos nombrados no la certifica como familia; los dos únicos `CERTIFICADO` siguen limitados a sus muestras y pruebas nombradas.
