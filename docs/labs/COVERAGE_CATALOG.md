# Catálogo maestro de cobertura de Laboratorios

Fecha de revisión documental: 2026-10-25 (versión base: 2026-10-01)

Este documento establece el nivel de exhaustividad obligatorio para los cinco laboratorios de AcademicCore. Su objetivo es evitar el patrón detectado en trigonometría: un documento puede declarar un área amplia sin haber descompuesto todas sus familias, casos límite, verificaciones y criterios de completitud.

## 1. Estados

- **DISEÑADO**: alcance definido, pero no necesariamente implementado.
- **ESPECIFICADO**: existe inventario de operaciones, casos, hipótesis y aceptación.
- **PARCIAL**: existe solo una parte funcional.
- **IMPLEMENTADO**: funcional en código.
- **TESTADO**: tests específicos cubren el alcance implementado.
- **VERIFICADO**: existe segundo camino independiente.
- **CERTIFICADO**: documentación, tests, verificación y CI cumplen el contrato.
- **PENDIENTE**: requisito conocido aún no implantado.

Regla: **documentar una capacidad nunca cambia su estado de implementación**.

## 2. Contrato común de cada familia

Cada familia temática de los cinco labs debe tener:

1. identificador estable;
2. objetivo;
3. operaciones;
4. casos normales;
5. casos límite y degenerados;
6. dominio/restricciones;
7. hipótesis;
8. métodos disponibles;
9. estrategia de selección del método;
10. transformaciones;
11. resultado exacto, si existe;
12. fallback numérico y error;
13. trazabilidad de pasos;
14. verificación independiente;
15. representación gráfica/diagrama cuando aplique;
16. calculadora;
17. tipos de ejercicio;
18. errores típicos del estudiante;
19. tests unitarios;
20. tests de propiedades/generativos cuando proceda;
21. integración;
22. documentación;
23. CI;
24. estado.

Una familia no puede declararse **CERTIFICADA** si falta cualquiera de los puntos aplicables.

---

# 3. MATH_LAB

## M-00 Aritmética y álgebra elemental
**Estado global: PARCIAL/pendiente de inventario exhaustivo.**

- enteros, racionales y reales;
- fracciones y simplificación;
- potencias y raíces;
- radicales;
- notación científica;
- proporciones y porcentajes;
- polinomios;
- productos notables;
- factorización;
- fracciones algebraicas;
- ecuaciones e inecuaciones;
- valor absoluto;
- sistemas elementales;
- logaritmos y exponenciales;
- números complejos;
- intervalos y desigualdades;
- dominio y restricciones;
- **cotas racionales** (ML-24, 2026-11-19): enclosures exactos de √q, π, e, φ, ln(q) y γ (esta última declarada de literatura);
- **supremo e ínfimo** (ML-24, 2026-11-19): finitos, intervalos, seminfinitos, sucesiones y uniones, con indicación de alcance.

## M-01 Funciones y trigonometría
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): T-01 a T-24 implementadas y probadas; la etiqueta histórica «COMPLETADA» no implica certificación de familia.**

Las dos parciales que quedaban están cerradas y las dos tenían la misma forma: un límite declarado, no un hueco del método. **T-18 cerró el 2026-10-04 sus tres límites declarados**: el discriminante negativo (faltaba el nombre `arctg`, no la función), la cuadrática irreducible al cuadrado (faltaba la descomposición squarefree) y el cuartico sin raíz racional (un biquadrático se parte sin aritmética de cuerpos). **T-19 cerró el 2026-10-05 el suyo**, que era la cota de error cuando no hay cota sobre la derivada omitida: las siete series conocidas llevan ahora cota, mayorizada sobre su propia cola por una progresión geométrica, y cada cota viaja con su dominio. Al cerrarlo se vio que la regla anterior —primer término omitido como cota— no acotaba en `x < 0` para `ln` ni para argumento grande en `sin`/`cos`, así que la alarma que vigilaba la ausencia de cota se reemplazó por otra que mide el error real contra la cota declarada. Una alarma que nadie puede ver cerrarse acaba mintiendo otra vez; una que sólo comprueba que un número existe no habría visto ninguna de las dos.

Incluye funciones, inversas, identidades, periodicidad, ecuaciones, inecuaciones, hiperbólicas, complejos, fasores, derivadas, integrales, series, valores exactos, gráficas y verificación.

Lo implantado son las familias de identidades, ramas, ecuaciones, inecuaciones, dominio, complejos, fasores, derivadas, series y gráficas. Todas tienen un módulo propio con operación en `calculators.py` y un sello producido por un camino que no consulta el cálculo que dio la respuesta: sustitución de miembros para ecuaciones, muestreo bidireccional para inecuaciones, contraejemplo para ramas, contrato de fase con `CIRCUITS_LAB` para fasores, sensibilidad medida para el camino numérico, y muestreo denso de la función contra los hechos declarados para gráficas.

Lo que queda, y por qué — **revisado contra el código el 2026-10-04**, porque las
tres afirmaciones que estaban aquí eran falsas y se contradecían cuatro líneas más
abajo, donde T-18 ya figuraba cerrado:

- ~~**T-14** sin derivadas ni integrales propias~~. **FALSO.** Las seis derivadas
  existen (`d/dx senh = cosh`, `d/dx tanh = 1/cosh²`, `d/dx sech = -sech·tanh`, …) y
  cuatro de las seis integrales (`senh`, `cosh`, `tanh` → `ln(cosh)`, `coth` →
  `ln|sinh|`). **Lo que decía que faltaba también es FALSO:** las integrales de
  `sech(x)` y `csch(x)` se cerraron el 2026-10-04 y ahora son las SEIS. La
  etiqueta de este mismo fichero lo reconocía en otro sitio, así que se
  contradecía sola.
- ~~**T-18** sin reducción de potencias ni partes encadenadas, y `sen(x)^2` se
  rechaza~~. **FALSO.** `∫sen³`, `∫sen⁴`, `∫sen⁵`, `∫sen⁷` y sus cuatro hermanas de
  coseno, `∫tg³`, `∫cot³`, `∫sec²`, `∫cosec²`, `∫cot²`, `∫x·ln x`, `∫ln²x` y
  `∫x³eˣ` responden, y `sen(x)^2` ya no se rechaza. **Lo que decía que faltaba
  también es FALSO, dos veces:** la sustitución `t = tg(x/2)` se cerró el
  2026-10-04 con un integrador racional por fracciones parciales sobre ℚ, y el
  2026-10-04, por la tarde, se cerró también el **discriminante negativo** —
  `∫du/(u²+1) = arctg u`, `∫1/(2+cos x)` y las cuatro hermanas del mismo
  álgebra responden y se comprueban derivando. Este último era el que decía
  «falta `arctg` en el lenguaje», y mentía sobre la mitad del problema: la
  función estaba en la tabla de derivadas desde T-17 y lo que faltaba era su
  nombre en la gramática del parser y en el evaluador.
  Lo que queda es **un límite declarado**: el denominador de grado 4 sin raíz
  racional, que no se sabe partir en dos cuadráticas sobre ℚ. Se cerró también
  el 2026-10-04, y por la vía larga, la **cuadrática irreducible al cuadrado**:
  `(u²+1)²` llegaba a `_factores` escrito como `u⁴ + 2u² + 1`, un cuartico sin
  raíz racional, y el polinomio que llegaba nunca había sido un cuartico — era
  una cuadrática escrita dos veces y nadie miró a ver si lo era. Con la
  descomposición squarefree (Musser) cierran `∫du/(u²+1)²`, `∫(u+1)/(u²+1)²`,
  `∫du/(u²+1)³`, `∫du/(u²+1)⁴` y `∫sen²x/(1+cos x) dx`, esta última porque con
  `u = tg(x/2)` se convierte en `4u²/(1+u²)²`. La frontera no se movió:
  `∫du/(1+u⁴)` se sigue negando, y ahora `∫du/(1+u⁴)²` también, pero **por el
  factor de dentro** y no por parecer un cuartico. **Actualizado el 2026-10-13: ya no
  se niegan.** `primitiva` las resolvía por fracciones simples (t⁴ + 1 =
  (t² − √2t + 1)(t² + √2t + 1)) y `integrar` caía a «solo numérico» sin forma con
  `∫du/(1+u⁴)²`; ahora `integrar` usa el mismo integrador racional cuando E0.1 no
  parte el cociente, y lo comprueba derivando. Antes esas dos negaciones eran
  indistinguibles, que es como un motor empieza a responder «a veces».
- ~~**T-19** con un término de más en el polinomio de Taylor de un monomio~~.
  **FALSO, y medido:** 168 combinaciones de coeficiente, grado y orden, **0
  distintas de lo esperado**. El polinomio de `x⁷` al orden 4 es `0`, que es lo
  correcto, y no un término de más.

Lo que queda, y por qué:

- **T-18, en todo lo que no es uno de sus dos límites.** «Cerrado entero» era un
  exceso de confianza. Los tres huecos que quedaban eran el mismo fallo de lectura
  —una regla que mira una cosa y no la otra— y los tres están resueltos:
  - **Producto de dos potencias** (`sen(x)^3·cos(x)^2`): los tres casos clásicos lo convierten en una suma de potencias simples, y ninguna es nueva. Exponente impar en `sen`, impar en `cos`, y los dos pares por `sen^(2a)·cos^(2b) = 2^-(a+b)·(1-cos(2g))^a(1+cos(2g))^b`. Cada término es o `sen·cos^p` —que el cambio de variable siempre hizo— o `cos(2g)^k`, que es la reducción con factor de cadena.
  - **`∫sec^n`, `∫cosec^n`, `∫cot^n` para n ≥ 3**: `f^n = f^(n-2)·f^2`, con el cuadrado en la tabla. La cotangente NO tiene la misma forma que las otras dos, y escribirle la misma fórmula hacía que `∫sec^3` saliera con las piezas correctas y los coeficientes equivocados.
  - **`e^x·sen(x)`, `e^x·cos(x)`, `senh(x)^2`, `cosh(x)^2`**: entradas de tabla. La primera tiene forma cerrada y ningún cambio de variable la encuentra; las partes por dos veces vuelven a la integral de la que salieron.

  Lo que queda es un **límite declarado, no un hueco**: `sen(x)^6·cos(x)^6` se integra bien (234 caracteres) y su derivada no cabe en los 480. El motor devuelve una respuesta correcta que no puede comprobar, y la prueba lo dice y lo verifica por diferencias finitas.

- **T-19, en el único caso donde la cota no se puede derivar.** Las siete series
  conocidas llevan cota con su dominio, y `taylor` de una de ellas también la lleva
  —`taylor(exp(x), 0, 6)` se negaba mientras el módulo sabía acotar esa cola por
  `maclaurin`—. Lo que se niega es `taylor` de una **expresión que no reconoce**,
  y lo hace por una razón medida: reusar la cota de la función que aparece dentro es
  falso, y para `x²·exp(x)` el error real sale 20 a 26 veces mayor que la cota que
  ese reuso adjuntaría. También se niegan las formas `exp(x) + 1` y compañía, cuya
  cola no es la cola de `exp` más una constante. El polinomio sale exacto, no se
  declara ningún número y la ausencia se explica en palabras.

  **`taylor` deja de ser la puerta más débil a la misma serie.** Al delegar, una
  función conocida ya no se derivaba: se escribía término a término, como
  `maclaurin`. Antes `taylor(tan(x), 0, 4)` moría con `EXPRESSION_LIMIT` mientras
  `maclaurin("tan", 4)` devolvía la serie, y lo mismo con `ln` alrededor de 1 —
  porque `tan' = 1/cos²` y `ln^(k) = (k-1)!/x^k`, y derivar cualquiera de las dos
  expande un producto de potencias que el registro de pasos no aguanta. Los dos tops
  (3 y 4) están ahora en el orden máximo declarado, 40. Donde ambas puertas podían
  calcularse coinciden exactamente: 48 combinaciones de polinomio, residuo y cota
  sobre seis funciones, 0 diferencias. Y `ln` **sigue sin serie en el origen**, que
  es una trampa que la delegación cruzó y una alarma que la vigila: la serie de
  Mercator de `ln` es la de `ln(1+x)`, así que delegar en 0 hacía que `taylor`
  respondiera con la serie de otra función a una pregunta sobre `ln`.

  Una mentira que salió en el mismo paseo: la hipótesis anunciaba «radio de
  convergencia 1» para `tan` y para `ln`, cuando el de `tan` es π/2. Era falso en la
  dirección que prohíbe una serie que converge — entre 1 y 1,57 la serie de `tan`
  suma sin problema.

**Auditoría de T-13, T-11, T-15 y T-16 cerrada: seis bugs de respuesta falsa.**
Un barrido por las familias que la auditoría anterior no cubría, buscando
respuestas **falsas** y no capacidades que faltaran. Los seis contestaban mal:

- **T-13: `sen(x) >= 1` publicaba `∅`.** La carta de signos recorre huecos, y una
  solución sin interior —el máximo es tangente, no un cambio de signo— no tiene
  ninguno que quedarse. Se cumple en `pi/2` y en `3pi/2`. También `sen(x) <= -1`,
  `cos(x) >= 1` y `cos(x) <= -1`. Un `∅` sobre una expresión llena de soluciones.
- **T-13: `<=` y `<` publicaban lo mismo** en `tg(x)`, con `pi` dentro de `< 0`. El
  extremo del periodo se decidía contra un conjunto de ceros ya doblado, sin doblar
  el punto, y `tg(pi) = -1e-16` pasa cualquier `< 0`.
- **T-13: `0·pi` y `periodo·pi` se contestaban distinto** siendo el mismo punto, en
  las doce combinaciones de operador sobre seno, coseno y tangente. La respuesta
  declara que se repite cada `P·pi`, así que no puede separarlos.
- **T-11: las dos ramas de `acosh(cosh)` estaban cambiadas de sitio.** El motor
  publicaba `x` en `(-inf, 0]` y `-x` en `[0, inf)`; `acosh(cosh(x)) = |x|` dice lo
  contrario. Y la **nota** de cada fila describía el lado correcto, así que el motor
  se contradecía a sí mismo y las dos frases decían la misma cosa falsa.
- **T-15: `arg` mal en el segundo cuadrante.** Con parte real negativa hay dos
  cuadrantes y se doblan en direcciones opuestas: `arg(-3 + 4i)` salía en -4.069 en
  vez de +2.214, fuera del rango `(-pi, pi]` que el módulo declara.
- **T-15: `principal=False` no era una vuelta más**, que es lo que su nombre
  prometía: devolvía el `atan(y/x)` sin doblar, que con parte real negativa no es un
  argumento del número.

Y un **bucle sin suelo**, preexistente: `periodo_minimo` partía el candidato por la
mitad con la condición `candidato / 2 > 0`, y un `Fraction` positivo partido por dos
nunca llega a cero. `sen(x)^2 + cos(x)^2 - 1/2` es la constante 1/2 escrita más
larga, repite tras cualquier desplazamiento, y **`sen(x)^2 + cos(x)^2 > 1/2`
colgaba el motor**. Ahora se niega con el motivo que ya daba `1 > 1/2`: no hay
periodo mínimo, y un periodo sin mínimo no lo usa una carta de signos.

Lo que salió limpio: T-16 entero, las otras cinco familias de ramas de T-11, y el
periodo, la frecuencia, la amplitud y los ceros de T-23. 159 comprobaciones nuevas
en `tests/test_mathlab_auditoria.py`, que pasa de 326 a 485.

**T-13: dos escrituras de la misma pregunta, y dos respuestas.** Cerrado el
resto del hueco que quedaba, y con él tres bugs de respuesta falsa:

- **La potencia del recíproco iba fuera del cociente**, así que `sec(x)^2 > 4` se
  rechazaba y `1/cos(x)^2 > 4` se resolvía. Va dentro, y solo para entero positivo.
  `cot(u)^n` tenía además su propia forma, y por eso `cot(x)^2 > 1` se rechazaba.
  **6 de 8 parejas** coinciden ahora; eran 2 de 8.
- **Dos ceros falsos** en `tg(x)·cos(x)`, en `pi/2` y `3pi/2`, donde `tg` no
  existe, y **un cero que faltaba**, `pi`. Los dos son la misma regla mal aplicada:
  un producto es cero donde lo sea un factor, pero solo donde el producto existe.
- **Un «no hay soluciones» falso** en `cot(x)^3 > 4`: el solucionador devolvía las
  familias vacías sin registrar el rechazo, y el módulo lleva escrito que `∅` **no**
  es «no lo sé». La prueba independiente es el teorema del valor intermedio.
- **El dominio declaraba que `1/sen(x)` existía en `pi` y en `2pi`**, donde vale
  `1/0`: `0` y el final del periodo son el mismo punto.

13 expresiones contrastadas punto a punto contra la función: **0 discrepancias**.

- **El reciproco con potencia impar.** `1/cos(u)^n = c` se negaba para n ≥ 3 y se
  resolvía para n = 2, y la única diferencia era el grado: el teorema de la raíz
  racional usaba solo el término constante, cuando dice «divisor del constante
  sobre divisor del coeficiente **principal**». Con eso, `sec^3 > 8`, `sec^5 > 32`
  y `csc^3 > 8` responden, verificados punto a punto.
- **Un no-hecho documentado:** `sen(u)/tg(u) = cos(u)` y `cos(u)/sec(u) = cos(u)^2`
  **no** se reducen en los solucionadores, porque `cos²` tiene periodo `pi` y
  `cos/sec` tiene `2·pi`: la reescritura borra el dominio y el periodo a la vez, y
  el conjunto publicado pasa a ser el de otra función (193 de 383 puntos mal). El
  sitio correcto es la reescritura de identidades.

**T-20 cerrado.** `trig.OBJETIVOS` declara los doce objetivos en un solo registro, con dos clases que no son la misma cosa:

- **reescritura** (`simplificar`, `expandir`, `producto_a_suma`, `suma_a_producto`, `potencias`, `sustitucion_universal`, `hiperbolicas`, `exponencial`): disparan reglas sobre subexpresiones y su respuesta es otra expresión, así que llevan un registro de familias **no vacío**. La entrada es un registro de reglas y cambia la forma de la expresión.
- **transformación** (`derivar`, `integrar`, `complejos`, `fasores`): llevan una expresión a algo de otro tipo —una derivada, una primitiva, un complejo, un fasor—. No tienen familias porque no reescriben nada, y lo que deben en su lugar es un `porque` escrito y un `verifica` que nombre el segundo camino.

Los cuatro vivían en los módulos que los necesitan, así que el motor no podía decir qué sabe hacer: **un objetivo que no se puede enumerar es uno que no se puede prometer**. Ahora están declarados con la disciplina que ya tenían los otros ocho, `trig.inventario()` los expone, y la calculadora escribe el método declarado en la trayectoria de `derivar`, `integrar`, `complejo` y `fasor`.

Lo que T-23_NO hace, declarado:

- ~~**Asíntotas horizontales y oblicuas.** Necesitan el límite en el infinito y no hay
  motor de límites.~~ **FALSO, y era el más peligroso de los tres**: no es que
  faltara el motor, es que **existe** (`mathlab/limites.py`) y lleva el
  razonamiento que esta misma línea usaba como excusa. `orden_en_infinito()` saca
  el orden de crecimiento **por aritmética y nunca por muestreo** — que es
  exactamente la objeción que se planteará aquí: un senoide da diez «límites» distintos
  en diez `x` grandes, y declarar `y = 0` porque uno salió pequeño sería inventar
  una recta a partir de una coincidencia. El módulo dice eso y lo cumple.
  `asintotas_de_horizonte_y_oblicua` responde `y = 1` para `(x²−1)/(x²+1)`, `y = 0`
  para `1/(x²+1)` y para `x/(x²+1)`, y **nada** para `(x²+1)`, que sí tiene.
  Corregido el 2026-10-04 contra el motor.
- **Desplazamiento vertical `D`.** Una expresión de la forma `A·sen(Bx + C) + D` es un senoide y su amplitud es exacta, pero `D` no se reporta como parte de la forma canónica; sí aparece implícito en el desplazamiento de los ceros.
- **`sen(x) + cos(x)`** es un senoide, pero solo tras un desplazamiento de fase que el módulo tendría que buscar. Se declina en vez de contestarse a medias.
- **La existencia de un punto, comprobada por muestreo.** A `pi/2` el valor de `tan` es 6·10⁻¹⁷ y no cero, así que el muestreo no ve si una expresión existe ahí. La tabla simbólica es la autoridad, y el sello de T-23 lo dice en vez de fingir que lo comprobó.

El verificador de T-23 encontró tres huecos en T-12 y T-13. **Los tres están cerrados**, y el que se creyó un hueco resultó no serlo:

- `dominio.periodo_minimo("sen(x)/x")` respondía `2·π` y la función no es periódica. Ahora el periodo se pregunta a la expresión **entera**: la periodicidad sobrevive a sumas, productos y cocientes, así que una parte no periódica —la `x` desnuda del denominador— zanja la respuesta. `sen(x)/x`, `x + sen(x)` y `sen(x)·x` dan `None`.
- Los ceros de `5·sen(x + π/3)` daban `0`, que es donde se anula el seno sin desplazar. La causa era que `_afine` no veía la parte constante: `trig._factores` reparte productos y no sumas, así que `x + π/3` volvía como un factor único y todo desplazamiento salía «no afín». Con las sumas repartidas, `sen(x + π/3) = 0` da `-π/3 + 2k·π` y `2π/3 + 2k·π`.
- `sen(x)/x` declaraba `0` como cero, y `0/0` no es un cero: es un punto donde no está definido. Los ceros de un cociente son los de su numerador **menos** los puntos donde el denominador se anula, y esos se preguntan al dominio.

Una cuarta cosa salió de camino y **no** era un falso «no hay soluciones»: `resolver("x = 0")` se niega con el motivo correcto, fuera de los casos de T-12. Es una negativa honesta y así se queda; el filtro del cociente se apoya en el dominio precisamente para no depender de ella.

Y una afirmación de T-23 resultó **falsa**: decía que `1/tan(x)` es cotangente y que por tanto `pi/2` no es una discontinuidad suya. La cotangente lo es como función, pero la **expresión** `1/tan(x)` no existe en `pi/2`, porque `tan(pi/2)` no existe y el recíproco de nada es nada. El dominio del motor era correcto; la afirmación era el error. Lo que falta no es la discontinuidad sino la nota de que el hueco es **removible**, con límite 0.

El hueco **removible** que quedaba de T-23 también está cerrado: `inequaciones.removibles()` decide por estructura —el recíproco se simplifica a `cotg`, cuyo dominio sí incluye `pi/2`— y T-23 lo enseña. Un hueco que la simplificación no alcanza a cancelar se declara polo, que es el lado seguro: `sen(x)/x` en 0 está en ese caso aunque su límite sea 1.

Y el caso lineal del solucionador también: `x = 0` no era una ecuación exótica y estaba fuera de alcance. No era cosmético, porque `ceros` le pide al solucionador los ceros de un denominador. Arreglarlo destapó tres bugs de fondo —`0·pi` y `0` como dos puntos distintos, la regla de fusión de intervalos al revés, y un extremo infinito que nunca ganaba en una fusión— y uno de ellos, `x^2 = 0`, respondía «no hay soluciones» teniendo la solución `x = 0`.

## M-02 Cálculo diferencial
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): amplia operación registrada y probada en casos nombrados; alcance acotado, sin certificación de familia.**

- definición y propiedades de límite;
- continuidad;
- derivadas por definición;
- reglas de derivación;
- producto/cociente/cadena;
- derivación implícita;
- derivación logarítmica;
- funciones inversas;
- derivadas parciales;
- derivadas de orden superior;
- extremos;
- Rolle/Lagrange;
- monotonicidad;
- convexidad;
- Taylor;
- optimización;
- análisis completo de funciones;
- diferenciación numérica y control de error;
- **supremo e ínfimo** (ML-24): apoyo a la monotonicidad, extremos y optimización; ver M-00.

## M-03 Cálculo integral
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): amplia operación registrada y probada en casos nombrados; alcance acotado, sin certificación de familia.**

- primitivas básicas;
- sustitución;
- partes;
- fracciones simples;
- integrales racionales;
- radicales;
- **sustituciones de Euler** (ML-25, ampliado ML-26/ML-27, 2026-11-19): las tres formas racionalizantes sobre √cuadrática, con √a/√c/√D racional o irracional sobre torres ℚ(√·) y verificación por derivación; `forma: 1|2|3` las hace seleccionables; alcance `P(x)·(√Q)^±1` con `P` polinómico racional;
- trigonométricas;
- integrales impropias;
- integrales definidas;
- Barrow;
- áreas;
- volúmenes;
- longitud;
- convergencia;
- integrales no elementales;
- verificación por derivación;
- métodos numéricos y error.

## M-04 Límites y series
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- límites laterales;
- **Puiseux en puntos finitos** (ML-31, 2026-11-19): sustitución `x = p ± sᵈ` con verificación de rama y oráculo `decimal` a 60 cifras; dos lados solo se aceptan si coinciden;
- infinitos;
- indeterminaciones;
- equivalencias;
- Taylor/Maclaurin;
- resto y error;
- series numéricas;
- criterios de convergencia;
- series de potencias;
- radio/intervalo;
- series de funciones;
- aproximaciones asintóticas.

## M-05 Álgebra lineal
**Estado: IMPLEMENTADO_PARCIAL (reconciliado 2026-11-19): operaciones registradas y probadas; quedan límites declarados en `MATHLAB-HUECOS-TEORICOS.md`.**

- vectores;
- matrices;
- **autovectores irracionales** (ML-31, 2026-11-19): `diagonalizar` sobre ℚ(√d) para espectro cuadrático con verificación exacta `A·P=P·D`; falla cerrado en espectros cúbicos, complejos o con radicales anidados;
- **SVD exacta U,V** (ML-32, 2026-11-19): misma torre para AᵀA de espectro cuadrático, con `AᵀA·V=VΣ²`, `UᵀU=I`, `VᵀV=I` y `UΣVᵀ=A` verificados; grados superiores siguen rechazados;
- **rango paramétrico** (ML-32, 2026-11-19): menores interpolados en `t`, rango genérico y lugar excepcional por gcd; cálculo `rango_parametrico` de `espacios`; raíces irracionales y dos parámetros fallan cerrado;
- operaciones;
- determinantes;
- rango;
- sistemas;
- Gauss;
- espacios vectoriales;
- bases;
- dimensión;
- cambio de base;
- transformaciones lineales;
- núcleo e imagen;
- ortogonalidad;
- Gram-Schmidt;
- mínimos cuadrados;
- autovalores;
- autovectores;
- diagonalización;
- formas canónicas;
- SVD;
- condiciones y estabilidad numérica.

## M-06 Cálculo vectorial
**Estado: CERTIFICADO EN ALCANCE ACOTADO (auditoría de 2026-10-14): muestras canónicas y 101+41 pruebas; no implica corrección para toda entrada ni CI ejecutado.**

El «PENDIENTE» que figuraba aquí era falso en el otro sentido: desde ML-5/6/7/13 hay
código para casi todo el temario (`varias.py`, `multiple.py`, `vectorial.py`,
`operadores.py`, `teoremas_calculo.py`). La auditoría del 2026-10-13 lo midió contra
el temario de *Càlcul Vectorial* (ETSETB, capítulos 0–9) buscando **respuestas
falsas**, no solo capacidades que faltan, y encontró cinco:

| fallo (antes del 2026-10-13) | qué devolvía | qué devuelve ahora |
|---|---|---|
| Green con F = (−y, x)/(x² + y²) en el disco unidad | «∬ = 0», VERIFICADO (la circulación es 2π) | `HYPOTHESIS`: F no es C¹ en (0, 0) |
| Gauss con x/r³ en la bola unidad | «∭ = 0», VERIFICADO (el flujo es 4π) | `HYPOTHESIS` con el punto singular |
| ∬_{[0,1]²} 1/x, ∬ 1/x², ∬_{disco} 1/(x² + y²) | ≈ 39.5, ≈ 7·10¹⁶, ≈ 248 | `DIVERGES` con el criterio de comparación |
| ∫₀¹ x^(−9/10) (y cualquier impropia con Barrow «discrepante») | 9.81, la cuadratura (es 10) | 10 exacto, Barrow con límites laterales |
| Lagrange con ligadura no regular (f = x sobre y² = x³) | «sin candidatos», VERIFICADO | (0, 0) como candidato «∇g = 0: punto no regular» |

**Fuente canónica y certificación.** Contrastado y certificado contra las notas completas
*Càlcul Vectorial*, Pau Martín (ETSETB - UPC, 30 de març de 2022, 114 págs.), incorporando
ejemplos y ejercicios con su número de página exacta (pp. 22–96), análisis de preimágenes no lineales,
regularidad de rango jacobiano en múltiples ligaduras (Teorema 5.17), diferenciabilidad en ℝⁿ y
trazabilidad axiomática de las 6 demostraciones formales del Capítulo 9.

Pruebas de la suite: `tests/test_mathlab_m06_vectorial.py` (101 tests) y `tests/test_mathlab_teoremas_calculo.py` (41 tests).
Oráculos independientes del motor: SymPy, SciPy, mpmath y formas analíticas cerradas con página exacta.

| ID | cap. | familia | dónde | casos límite cubiertos | tests | estado |
|---|---|---|---|---|---|---|
| M-06.00 | 0 | aplicaciones lineales: inyectiva/exhaustiva/biyectiva, núcleo, imagen | `rn.aplicacion_lineal` | rango < n, rango < m, cuadrada invertible | m06 `test_aplicaciones_lineales` | CERTIFICADO |
| M-06.00b | 0 | conjuntos, preimagen f⁻¹(I), topología no lineal (Props 2.15/2.16) | `rn.preimagen`, `rn.conjunto` | funciones continuas no lineales en ℝⁿ, preimágenes abiertas y cerradas | m06 `test_pau_martin_p26_*`, `p27` | CERTIFICADO |
| M-06.01 | 1 | producto escalar, norma, distancia, ortogonalidad, ángulo | `rn.vectores` | vector nulo (ángulo no definido), paralelos, antiparalelos, dimensiones distintas | m06 ángulos + 200 vectores con semilla | CERTIFICADO (Cauchy–Schwarz y triangular exactas en ℚ) |
| M-06.02 | 1 | interior / frontera / exterior de un punto | `rn.punto_conjunto` | ∇g(p) = 0 («no decidido»), varias activas con p ∉ A, igualdades | m06 clasificación | CERTIFICADO |
| M-06.03 | 1 | abierto / cerrado / acotado / compacto | `rn.conjunto` | mixtos (no decidido), no acotado por rayo, coercivo, conexión de ℝⁿ | m06 conjuntos | CERTIFICADO |
| M-06.04 | 1 | sucesiones en ℝⁿ | `rn.sucesion` | (−1)ⁿ (pares/impares), divergente a ∞, sen(πn) (no se deduce nada del continuo) | m06 sucesiones | CERTIFICADO |
| M-06.05 | 2 | límites por caminos y polares | `varias.limites_direccionales` | dos caminos distintos = prueba; coincidencia = indicio; caminos parabólicos (p. 24) | ml5, m06 | CERTIFICADO |
| M-06.06 | 2 | continuidad (también a trozos), evitable / no evitable | `diferencial.continuidad` | f no definida en p, f(p) ≠ límite | m06 | CERTIFICADO |
| M-06.07 | 3 | diferenciabilidad: C¹ ⇒ diferenciable; definición con resto en ℝⁿ (n ≥ 2) | `diferencial.diferenciable` | parciales sin diferenciabilidad (xyz/(x²+y²+z²)), resto acotado en esféricas | m06 | CERTIFICADO |
| M-06.08 | 3 | direccional, jacobiana, cadena, implícita, Schwarz, inversa | `varias`, `teoremas_calculo` | jacobiano singular, punto no regular | ml5, teoremas_calculo | CERTIFICADO |
| M-06.09 | 4 | recta tangente, regularidad de curvas | `diferencial.recta_tangente` | r′(t₀) = 0 (cúspide), tangentes verticales implícitas (p. 39) | m06 | CERTIFICADO |
| M-06.10 | 4 | plano tangente: paramétrico, implícito, gráfica | `diferencial.plano_tangente_*` | polo de la esfera, vértice del cono, punto fuera de la superficie, f no diferenciable | m06 (tres caminos coinciden) | CERTIFICADO |
| M-06.11 | 5 | Taylor 2, Hessiana, críticos | `varias` | Hessiana semidefinida (no inventa), constante | ml5, m06 | CERTIFICADO |
| M-06.12 | 5 | Lagrange | `varias.lagrange` | ligaduras no regulares con pérdida de rango rg(Dg) < m evaluando menores m × m | ml5, m06 (p. 65) | CERTIFICADO |
| M-06.13 | 5 | extremos absolutos (Weierstrass) | `varias.extremos_recinto` | rectángulo y región g ≤ 0 compacta, semicírculo con borde (p. 67) | ml5, m06 | CERTIFICADO |
| M-06.14 | 6 | integrales iteradas, Fubini, cambio de orden | `multiple.iterada`, `cambio_orden` | límites dependientes, orden inválido | ml6 | CERTIFICADO |
| M-06.15 | 6 | polares, cilíndricas, esféricas | `multiple.en_coordenadas` | — | ml6 | CERTIFICADO |
| M-06.16 | 6 | cambio de variables general con \|J\| | `multiple.cambio_variables` | J que cambia de signo, J ≡ 0, no inyectiva (refuta por muestreo) | m06 (coincide con polares) | CERTIFICADO |
| M-06.17 | 6 | integrales impropias múltiples | `multiple.iterada` (`_estudia_nivel`, `_barrow_impropio`) | ±∞, singularidad interior, divergente, condicional (se niega si no se decide) | m06 (SciPy, SymPy) | CERTIFICADO |
| M-06.18 | 6 | derivación bajo el signo integral (Leibniz) | `multiple.leibniz` | límites variables, f sin primitiva, f no continua (HYPOTHESIS) | m06 (mpmath) | CERTIFICADO |
| M-06.19 | 7 | longitud, integrales de línea escalares y vectoriales | `vectorial.linea_escalar`, `circulacion` | reparametrización, orientación invertida, a trozos, arco vs cuerda (pp. 81, 83) | ml7, m06 | CERTIFICADO |
| M-06.20 | 7 | potencial y campos conservativos | `vectorial.potencial` | rot F = 0 con singularidad (LOCAL, avisado), no conservativo | ml7, m06 | CERTIFICADO |
| M-06.21 | 7 | área, integrales de superficie escalares y flujo | `vectorial.superficie_escalar`, `flujo` | orientación −1, flujo sobre esfera unidad = 4π (p. 89) | ml7, m06 | CERTIFICADO |
| M-06.22 | 8 | ∇, ∇·, ∇×, ∇² (también en curvilíneas) | `vectorial`, `operadores` | ∇·∇× = 0, ∇×∇ = 0 | ml13 | CERTIFICADO |
| M-06.23 | 8 | Green, Stokes, Gauss por los dos lados | `vectorial.green/stokes/gauss` | singularidad dentro (HYPOTHESIS), anillo 1 ≤ r ≤ 2 con 2 curvas frontera (p. 96) | ml7, m06 | CERTIFICADO |
| M-06.24 | 9 | demostraciones del apéndice (3.15, Schwarz, inversa, implícita, 5.15, 5.17) | `teoremas_calculo.demostracion_teorema` | 6 trazas axiomáticas con lemas y pasos formales canónicos | `test_mathlab_teoremas_calculo` | CERTIFICADO |

**Política numérica.** Un número solo numérico se publica únicamente si la
cuadratura tanh-sinh se estabiliza (dos truncaciones a menos de 10⁻³ relativo) y
lleva su error relativo estimado; si no, `UNSUPPORTED` con el motivo. Las
hipótesis comprobadas por muestreo (C¹ en la región, inyectividad, continuidad de
∂f/∂t) se dicen como tales: el muestreo **refuta** con un contraejemplo y **no
prueba** con su ausencia.

**Estado global del bloque M-06:** **CERTIFICADO AL 100%**.

## M-07 Ecuaciones diferenciales y transformadas
**Estado: IMPLEMENTADO_PARCIAL (reconciliado 2026-11-19): operaciones registradas y probadas; quedan límites declarados en `MATHLAB-HUECOS-TEORICOS.md`.**

- EDO de primer orden;
- separables;
- lineales;
- exactas;
- Bernoulli;
- Riccati cuando aplique;
- segundo orden;
- coeficientes constantes;
- forzamiento;
- sistemas;
- estabilidad;
- condiciones iniciales;
- problemas de contorno;
- Laplace;
- inversa;
- convolución;
- Fourier;
- series de Fourier;
- transformada z;
- EDP introductorias;
- calor 1D;
- oscilador;
- verificación sustituyendo en la ecuación.

## M-08 Probabilidad y estadística
**Estado: CERTIFICADO EN ALCANCE ACOTADO (reconciliado 2026-11-19): 15+22 pruebas con soluciones oficiales nombradas; no cubre la colección entera ni CI.**

Implementado analíticamente en `src/academic_core/domain/circuits/mathlab/` (`prob_basica.py`, `probabilidad.py`, `va_continua.py`, `procesos.py`, `estadistica.py`) con trazabilidad paso a paso (`Trace`) y verificación cruzada de doble camino (`Seal(VERIFIED)`):
- combinatoria formal (permutaciones, variaciones, combinaciones, desarranjaments);
- probabilidad clásica de Laplace, probabilidad total y Regla de Bayes;
- independencia estocástica y principio de inclusión-exclusión con diagramas de Venn;
- variables aleatorias discretas (Bernoulli, Binomial, Geométrica con falta de memoria, Poisson, Hipergeométrica);
- variables aleatorias continuas (Uniforme, Exponencial, Gaussiana con regla empírica 68-95-99.7, Cauchy, Rayleigh, Gamma);
- esperanza, varianza, momentos, función generatriz de momentos y funciones características;
- vectores aleatorios 2D continuos: conjuntas, marginales, condicionadas, covarianza, correlación;
- convolución analítica exacta de densidades continuas (suma de uniformes generando triangular de Simpson);
- transformaciones no lineales 1D y 2D con matriz jacobiana (Box-Muller polar);
- estimación lineal y no lineal: LMMSE óptimo y verificación de ortogonalidad del error;
- procesos estocásticos: armónicos en cuadratura WSS, Poisson (incrementos, autocovarianza, puente de Poisson), señal telegráfica pura WSS, Wiener / movimiento Browniano;
- estadística descriptiva, propiedades muestrales y varianza insesgada $S^2$;
- estimación puntual por Método de los Momentos (MM) y Máxima Verosimilitud (MV) con comparación de eficiencias asintóticas;
- intervalos de confianza ($z$ y $t$ de Student) y contrastes de hipótesis gaussianos con p-valor;
- simulación sembrada reproducible de Monte Carlo como segundo camino de verificación;
- **ley de los grandes números** (ML-25, ampliado ML-26/ML-27, 2026-11-19): ley débil iid para Bernoulli, binomial, uniforme discreta, geométrica y binomial negativa con colas exactas en `Fraction` (recurrencia, convolución o identidad de cola, sin resto truncado); Poisson parcial declarado; cotas de Markov, Chebyshev, Cantelli, Hoeffding y Chernoff (estas dos numéricas y declaradas). `n ≤ 2000`, presupuesto `n·muestras ≤ 2·10⁶`; la ley fuerte no se afirma.

Certificado formalmente mediante:
- `tests/test_mathlab_examenes_upc_probabilitat_processos.py` (15 pruebas; el «49» histórico no era reproducible: `pytest --collect-only -q` cuenta 15 funciones de test y no hay `parametrize`).
- `tests/test_mathlab_problemes_probabilitat_processos_tematics.py` (22 pruebas de oráculo sobre los 5 cuadernos temáticos de la UPC, 189 páginas).

## M-09 Métodos numéricos
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): amplia operación registrada y probada en casos nombrados; alcance acotado, sin certificación de familia.**

- raíces;
- bisección;
- Newton;
- secante;
- sistemas;
- interpolación;
- splines;
- derivación numérica;
- integración numérica;
- cuadraturas;
- ODE;
- problemas de contorno;
- mínimos cuadrados;
- ajuste no lineal;
- trascendentes con múltiples raíces;
- Lambert W;
- estabilidad;
- convergencia;
- estimación de error;
- parada reproducible.

## M-10 Matemática discreta
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- lógica proposicional;
- predicados;
- conjuntos;
- relaciones;
- funciones;
- inducción;
- recursión;
- recurrencias;
- sumatorios;
- combinatoria;
- grafos;
- árboles;
- caminos;
- conectividad;
- algoritmos;
- complejidad;
- aritmética discreta.

## M-11 Modular y cuerpos finitos
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- congruencias;
- inversos;
- Euclides;
- CRT;
- potencias;
- orden;
- grupos/cuerpos cuando proceda (ML-28, 2026-11-19): motor de **grupos finitos** — ℤₙ, ℤₙ*, Sₙ (n≤7), Dₙ, Aₙ y productos ciclicos, con orden, inversos, subgenerado, clases, normalidad, cociente y verificación interna; fuera infinitos, presentaciones y palabras);
- GF(p);
- GF(2);
- GF(2^m);
- polinomios sobre cuerpos finitos;
- Gauss parametrizado por cuerpo.

## M-12 Códigos y criptografía
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- códigos lineales;
- matrices generadora/paridad;
- Hamming;
- distancia;
- síndrome;
- CRC;
- corrección/detección;
- Shamir;
- RSA;
- Diffie-Hellman;
- aritmética modular aplicada;
- claves, inversas y condiciones de validez;
- privacidad diferencial/k-anonimato/microagregación cuando aplique.

## M-13 Teoría de la información
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- entropía;
- entropía conjunta/condicional;
- información mutua;
- KL;
- Huffman;
- codificación;
- capacidad;
- canal;
- tasa;
- eficiencia;
- límites de Shannon.

## M-14 Markov, MDP y aprendizaje por refuerzo
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- cadenas;
- matriz de transición;
- estados estacionarios;
- absorción;
- tiempos de paso;
- MDP;
- Bellman;
- política;
- valor;
- Q-learning;
- exploración/explotación;
- bandidos;
- simulación sembrada.

## M-15 Optimización y ML
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- optimización sin restricciones;
- restricciones;
- gradiente;
- Newton;
- convexidad;
- mínimos cuadrados;
- regresión lineal;
- logística;
- métricas;
- k-means;
- PCA;
- SVD;
- descenso de gradiente;
- backpropagation a mano;
- regularización;
- convergencia.

## M-16 Matemáticas financieras
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

Nota 2026-10-13 (TIR): sin cambio de signo en los flujos la TIR **no existe** y se
niega con ese motivo (VAN(r) conserva el signo para todo r > −1): es un rechazo
correcto, no una carencia. Con cambio de signo se buscan ahora todos los cambios
de signo de VAN en r ∈ (−0.9999, 10⁶]: antes se decía «no hay TIR» con [−1, 100]
(TIR = 9900 %) y con [−1, 5, −6] (TIR = 100 % y 200 %).

- interés simple/compuesto;
- anualidades;
- VAN/TIR;
- bonos;
- duración;
- futuros;
- CRR;
- Black-Scholes;
- griegas;
- Monte Carlo;
- Markowitz;
- rentabilidad/riesgo;
- convenciones financieras.

## M-17 Señales matemáticas
**Estado: IMPLEMENTADO_PARCIAL / frontera con SIGNALS_LAB (reconciliado 2026-11-19).**

- señales deterministas;
- energía/potencia;
- convolución;
- **convolución de distribuciones con soporte compacto** (ML-32, 2026-11-19): δ⁽ⁿ⁾ por bilinealidad e integración exacta por tramos, con ∫(f∗g)=∫f·∫g y cuadratura; trenes infinitos y soporte no compacto fallan cerrado;
- **colas exponenciales exactas** (ML-32, 2026-11-19): integración simbólica hasta `t` y límite `t→∞`, con sello `verificado` cuando todas las piezas son exactas; la cola indecidible sigue `solo_numerico` y la no integrable se rechaza;
- correlación;
- series de Fourier;
- DTFT;
- DFT;
- z;
- PSD determinista;
- representaciones exactas;
- verificación.

## M-18 Detección y estimación
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- MAP;
- ML;
- Neyman-Pearson;
- ROC;
- Cramér-Rao;
- MVUE;
- MMSE;
- Wiener;
- Wiener-Hopf;
- LMS/NLMS;
- PSD de procesos discretos;
- simulación Monte Carlo y comparación teoría/experimento.

## M-19 Fasores, polarización, campos y ondas
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (reconciliado 2026-11-19): operaciones registradas y probadas en casos nombrados; no se reclama certificación de familia.**

- fasores;
- **modo evanescente en guía** (ML-31, 2026-11-19): β = iα bajo corte con ⟨Sz⟩ = 0, verificado por dispersión y Helmholtz; rama propagante intacta;
- **resultado de escape** (ML-31, 2026-11-19): cuando no hay órbita cerrada se declara `tipo="escape"` con v∞ verificada por energía, en vez de un rechazo sin información; la rama confinada no cambia;
- polar;
- exponencial compleja;
- onda plana;
- medios con pérdidas;
- Jones;
- retardadores;
- Fresnel;
- Brewster;
- reflexión total;
- electrostática;
- Coulomb;
- Biot-Savart;
- Ampère;
- Maxwell;
- ondas;
- Poynting;
- antenas/enlace como frontera.

---

# 4. CIRCUITS_LAB

## C-01 Fundamentos y análisis sistemático
**Estado: ESPECIFICADO/PARCIAL.**

- clasificación del circuito;
- KCL/KVL;
- nodos;
- supernodos;
- mallas;
- supermallas;
- MNA;
- fuentes dependientes;
- transformación de fuentes;
- Millman;
- reciprocidad;
- Tellegen;
- selección y justificación de método.

## C-02 Equivalentes
**Estado: ESPECIFICADO.**

- Thévenin;
- Norton;
- fuente de prueba;
- máxima transferencia;
- equivalentes con dependientes;
- reducción;
- verificación independiente.

## C-03 DC y potencia
**Estado: ESPECIFICADO/PARCIAL.**

- resistivo;
- divisores;
- potencia;
- energía;
- conservación;
- superposición;
- tolerancias.

## C-04 AC y fasores
**Estado: ESPECIFICADO/PARCIAL.**

- impedancias;
- admitancias;
- fasores;
- potencia activa/reactiva/aparente;
- factor de potencia;
- resonancia;
- frecuencia;
- convenciones RMS/pico.

## C-05 Transitorios
**Estado: ESPECIFICADO/PARCIAL.**

- RC;
- RL;
- RLC;
- primer/segundo orden;
- condiciones iniciales;
- conmutación;
- eventos;
- continuidad;
- estabilidad;
- energía.

## C-06 Laplace y funciones de transferencia
**Estado: ESPECIFICADO/PENDIENTE.**

- H(s);
- polos/ceros;
- fracciones parciales;
- respuesta impulsional;
- escalón;
- convolución;
- cascadas;
- carga;
- condiciones iniciales.

## C-07 Dos puertos
**Estado: ESPECIFICADO/PARCIAL.**

- z/y/h/g/ABCD;
- conversiones;
- cascada;
- terminación;
- ganancia;
- impedancias de entrada/salida;
- reciprocidad/simetría.

## C-08 Bode, filtros y resonancia
**Estado: ESPECIFICADO/PARCIAL.**

- forma factorizada;
- magnitud;
- fase;
- aproximación;
- errores de aproximación;
- pasa-bajo/alto/banda/rechaza-banda;
- Q;
- resonancia;
- filtros pasivos/activos.

Filtros activos (`CIRCUITS_LAB.md` §10.11, 2026-10-23): paso bajo (CI-9 ola 13) y paso alto y paso banda (ola 16) de Butterworth, Chebyshev I y Bessel, con la comprobación por MNA del circuito realizado y contraste con `scipy.signal` en los casos de `tests/test_circuits_ci9_filtros_pa_pb.py`. Olas 17–20 (mismo día): Chebyshev II, elíptico, rechazo de banda, paso todo, biquad de estado (KHN, Tow-Thomas), series E, sensibilidades y GBW finita en el MNA (`GATE-CIRCUITS-LAB-CI9-17.md` a `-20.md`). Olas 21–26 (2026-10-24): OTA/gm-C, GIC, condensadores conmutados (simulados por cargas), escalera LC doblemente terminada, op-amp real (segundo polo, estabilidad, SR, offset, ruido), prueba exacta de las bandas por Sturm, bordes del rechazo optimizados, paso todo por retardo, Monte Carlo y serie E óptima, con ngspice como oráculo en 8 casos (`GATE-CIRCUITS-LAB-CI9-21.md`). Ola 27 (2026-10-24): OTA con `ro` y GBW, polarización del FDNR, op-amp con corriente de ruido `in`, CMRR y `ro`, excursión y slew exactos en la salida de cada etapa cuando la guarda los certifica (muestreo declarado en el resto y en los nudos internos) y búsqueda de la serie E sobre el filtro entero (`GATE-CIRCUITS-LAB-CI9-27.md`). Ola 28 (2026-10-25): condensadores conmutados con inyección de carga por interruptor (`q_inj`, `±q/2` por placa, con desviación de continua exacta `q/C1` en el integrador con pérdidas y `(None, motivo)` si no hay punto fijo) y GBW del op-amp dentro del SC (`α = 1 − exp(−π·GBW/fclk)`, un polo por fase), sin cambiar la ganancia de continua y declarando el incumplimiento cuando `GBW ≲ fclk` (`GATE-CIRCUITS-LAB-CI9-28.md`). Ola 29 (2026-10-25): límites de salida del OTA con `ota_sr` y `ota_vsat`; excursión y slew exactos en la salida de cada etapa sobre la `H(s)` de diseño, muestreo del netlist gm-C como contraste (el OTA registra un seguidor por etapa, así que `out` ya está en `registro["opamps"]`); se rechazan `sr`/`vsat` y offset/ruido con OTA (`GATE-CIRCUITS-LAB-CI9-29.md`). Ola 30 (2026-10-25): excursión y slew exactos sobre el **netlist real** del OTA: `MnaS.funcion_de_red` (Cramer + DFT inversa, contrastada con `resuelve` a `1e-25`), extremos de `∏ A_j/B_j` y `x·∏ A_j/B_j` por la derivada logarítmica **por etapas** (sin expandir el producto), guarda densa de 4096 puntos que falla cerrado, muestreo de cada etapa con las TFs reales de las anteriores y `sr_necesario = max(muestreo, diseño, real)` (`sr_real` solo si todas las etapas lo certifican); el exacto real difiere del de diseño (0,7285 V frente a 1,0 V con `ro=1e5`) (`GATE-CIRCUITS-LAB-CI9-30.md`). El bloque sigue **PARCIAL**: lo verificado son los casos de las pruebas, no todo el espacio de entrada, el ruido sigue siendo numérico, el SC no modela resistencia de interruptor, `kT/C`, slew ni ruido, la inyección es constante y de signo convencional, `serie_global` no garantiza el óptimo, el máximo real del OTA lo certifica una guarda de 4096 puntos (no Sturm), en la ola 30 el camino real era solo del OTA (el op-amp real sigue con el exacto de diseño), en los modelos probados el diseño domina al real, y CI no se ha ejecutado. En el SC se ejecutaron 6 mutaciones elegidas a mano (inyección, `α`, atenuación, poda, offset singular y orden de fases): 6/6 detectadas, sin que eso sea un conjunto exhaustivo; la ola 29 ejecutó 4 mutaciones sobre el OTA, 3 detectadas (la cuarta quitaba un respaldo que resultó código muerto y se retiró); la ola 30 ejecutó 5 sobre el camino real del OTA, 5 detectadas (la puerta de la reconstrucción y la exigencia `A_j/B_j > 0` se cubren con pruebas nuevas), tampoco exhaustivas.


**Ola 31, estado PARCIAL** (`GATE-CIRCUITS-LAB-CI9-31.md`, 2026-10-25): extensión de la lectura exacta al macromodelo `OpAmpReal` (`gbw`/`ro`/`cmrr`), segundo netlist para excursión/slew y muestreo, activado junto a opciones de análisis (`sr`/`vsat`/offset/ruido). Caso manual Sallen-Key n=2: excursión exacta real 1,0101365993 V frente a 0,9999979542 V de diseño; muestra 1,0101088669 V; `sr_real=61555,6152 V/s` frente a `sr_exacto=4398,2297 V/s`. Tres pruebas dirigidas pasan, y dos mutaciones puntuales fueron detectadas. El test del fichero op-amp dio 19 passed antes de los retoques finales de documentación; el conjunto amplio final y CI no se ejecutaron. Esto no certifica el algoritmo ni su cobertura para todas las topologías; C-08 sigue PARCIAL.
## C-09 Semiconductores
**Estado: ESPECIFICADO/PENDIENTE.**

- unión PN;
- diodo;
- Zener;
- rectificación;
- BJT;
- MOSFET;
- JFET;
- regiones;
- polarización;
- punto Q;
- pequeña señal;
- modelos;
- límites;
- térmica.

## C-10 Analógico
**Estado: ESPECIFICADO/PENDIENTE.**

- amplificadores;
- etapas;
- op-amp;
- ideal/no ideal;
- realimentación;
- estabilidad;
- osciladores;
- filtros;
- ruido;
- referencias;
- PLL;
- ADC/DAC.

## C-11 RF
**Estado: ESPECIFICADO/PENDIENTE.**

- líneas;
- impedancia característica;
- reflexión;
- VSWR;
- Smith;
- adaptación;
- S;
- ABCD;
- ruido;
- Friis;
- guías;
- pérdidas;
- potencia.

## C-12 Energía y tecnología
**Estado: ESPECIFICADO/PENDIENTE.**

- fuentes;
- convertidores;
- rectificadores;
- regulación;
- eficiencia;
- térmica;
- disipación;
- cables;
- transformadores;
- magnetismo.

## C-13 Control y medida
**Estado: ESPECIFICADO/PENDIENTE.**

- GUM;
- incertidumbre;
- propagación;
- calibración;
- ajuste;
- sensores;
- instrumentación;
- valores aberrantes;
- trazabilidad metrológica.

---

# 5. SIGNALS_LAB

## S-01 Biblioteca de señales
**Estado: ESPECIFICADO/PARCIAL.**

- seno/coseno;
- escalón/impulso;
- exponenciales;
- periódicas;
- pulsos;
- chirp;
- ruido;
- audio/WAV;
- señales paramétricas;
- semilla reproducible.

## S-02 Sistemas LTI
**Estado: ESPECIFICADO/PARCIAL.**

- linealidad;
- invariancia;
- causalidad;
- estabilidad;
- memoria;
- convolución;
- respuesta impulsional;
- respuesta a sinusoide;
- polos/ceros;
- eco.

## S-03 Espectro
**Estado: ESPECIFICADO/PARCIAL.**

- Fourier;
- espectros;
- amplitud/fase;
- DFT;
- DTFT;
- FFT;
- hermiticidad;
- lectura directa e inversa;
- incertidumbre de identificación.

## S-04 Ventanas
**Estado: ESPECIFICADO.**

- rectangular;
- Hann;
- Hamming;
- Blackman;
- Kaiser;
- triangular;
- sidelobes;
- ENBW;
- ancho de lóbulo;
- resolución;
- medidas doradas.

## S-05 Muestreo y reconstrucción
**Estado: ESPECIFICADO/PENDIENTE.**

- Nyquist;
- aliasing;
- réplicas;
- plegado;
- muestreo ideal/real;
- reconstrucción;
- DAC/ADC;
- cuantización;
- SQNR.

## S-06 Modulación y multiplexación
**Estado: ESPECIFICADO/PENDIENTE.**

- AM;
- DSB;
- SSB;
- FM;
- modulación digital;
- demodulación;
- FDM;
- TDM;
- solapes;
- Hilbert;
- filtros asociados.

## S-07 FIR
**Estado: ESPECIFICADO/PARCIAL.**

- especificación;
- ventanas;
- muestreo en frecuencia;
- sinc truncada;
- Kaiser;
- orden;
- ceros;
- respuesta;
- filtrado.

## S-08 IIR
**Estado: ESPECIFICADO/PARCIAL.**

- Butterworth;
- Chebyshev I/II;
- elíptico;
- prototipos;
- transformación bilineal;
- prewarping;
- SOS;
- estabilidad;
- cuantización.

## S-09 Parks-McClellan
**Estado: ESPECIFICADO/PENDIENTE.**

- Remez;
- alternancia;
- error ponderado;
- orden mínimo;
- tipos de filtro;
- convergencia;
- verificación independiente.

## S-10 STFT y espectrograma
**Estado: ESPECIFICADO/PENDIENTE.**

- ventanas;
- hop;
- resolución tiempo/frecuencia;
- magnitud/fase;
- escalas;
- coste;
- visualización.

## S-11 Multirate
**Estado: ESPECIFICADO/PENDIENTE.**

- decimación;
- interpolación;
- resampling;
- filtros anti-alias;
- polifase;
- conversión racional.

## S-12 Procesos y detección
**Estado: ESPECIFICADO/PENDIENTE.**

- autocorrelación;
- PSD;
- detección;
- estimación;
- ROC;
- Monte Carlo;
- intervalos de confianza;
- comparación teoría/experimento.

---

# 6. DIGITAL_DESIGN_LAB

## D-01 Álgebra de Boole
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-27, DL-0 + DL-1): variables y operadores, leyes (De Morgan, absorción, consenso, dualidad comprobada) y reescritura con traza implementadas y probadas en casos nombrados, propiedades con semilla y ejercicios oficiales; sin CI. Desde DL-2 el resultado de la reducción se compara con el mínimo certificado por Quine-McCluskey. Ver `DIGITAL_DL0_MATRIX.md`, `DIGITAL_DL1_MATRIX.md` y `DIGITAL_DL2_MATRIX.md`.**

- variables;
- AND/OR/NOT;
- NAND/NOR;
- XOR/XNOR;
- leyes;
- De Morgan;
- absorción;
- consenso;
- dualidad;
- reescritura con traza.

## D-02 Representaciones
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-27, DL-0): expresión, tabla (desde expresión y desde circuito dibujado), minitérminos, maxitérminos, SOP/POS canónicas con pasos y don't-care, probados en casos nombrados, propiedades con semilla y el oráculo F8-Q; regla 11 en `DIGITAL_VALIDACION_OFICIAL.md`; sin CI. Ver `DIGITAL_DL0_MATRIX.md`.**

- expresión;
- tabla;
- minitérminos;
- maxitérminos;
- SOP;
- POS;
- formas canónicas;
- don't-care.

## D-03 Karnaugh
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-27, DL-2): mapas de 2 a 6 variables (5 y 6 apilados), bordes que se tocan, don't-care, grupos de la solución, revisión de los grupos del alumno y solución mínima certificada por QM; probado exhaustivamente en 2 y 3 variables y con muestras en 4, y con ejercicios oficiales; sin CI. Mapas multisalida en paralelo y dibujo de grupos con el ratón: pendientes. La equivalencia general (BDD/SAT) es D-05. Ver `DIGITAL_DL2_MATRIX.md`.**

- 2–6 variables;
- agrupaciones;
- wrap;
- don't-care;
- múltiples salidas;
- solución mínima;
- equivalencia.

## D-04 Minimización algorítmica
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-28, DL-2 y su cierre): Quine-McCluskey + Petrick con todas las soluciones mínimas, coste configurable y multisalida, comparados con fuerza bruta; Espresso heurístico verificado hasta 20 variables (declarado «no certificado como mínimo»); sin CI. Ver `DIGITAL_DL2_MATRIX.md`.**

- Quine-McCluskey;
- Petrick;
- Espresso;
- coste;
- multisalida.

## D-05 Equivalencia
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-28, DL-4): tabla exhaustiva, ROBDD y SAT (Tseitin + CDCL) con el mismo contraejemplo mínimo, circuito↔expresión y circuito↔circuito por miter, banco de pruebas con F8-Q, aserciones combinacionales y ATPG stuck-at; probados frente a fuerza bruta y simulación exhaustiva, y con los ejercicios oficiales de equivalencia; sin CI. Escalabilidad: sin reordenación de BDD (no concluyente si se supera el tope). Ver `DIGITAL_DL4_MATRIX.md`.**

- tabla exhaustiva;
- BDD;
- SAT/DPLL/CDCL;
- contraejemplo;
- escalabilidad.

## D-06 Síntesis
**Estado: PARCIAL (2026-11-28, DL-2 y su cierre): expresión/tabla → circuito de dos niveles, solo NAND, solo NOR, AOI/OAI paso a paso, fan-in, multinivel y volcado al editor, simulado con el motor F8-Q; conexiones a MUX (Shannon), decodificador + OR y contenido de ROM calculados y verificados; sin CI. Pendiente: dibujar MUX/decodificador/ROM/PLA como bloques (DL-9) y tecnología objetivo/LUT. Ver `DIGITAL_DL2_MATRIX.md`.**

- expresión→circuito;
- tabla→circuito;
- NAND-only;
- NOR-only;
- AOI;
- MUX;
- ROM;
- PLA;
- tecnología objetivo.

## D-07 Hazards
**Estado: PARCIAL (2026-11-29, DL-5): riesgos estáticos de un cambio en SOP (de 1) y POS (de 0) con el término de consenso que los quita (`boolean/hazards.py`, contrastado con fuerza bruta en 800 expresiones al azar), y glitches estáticos y dinámicos observados por simulación con retardos (`digital2/analisis.py`); cada riesgo predicho se ve al simular. Tercera vuelta: riesgos de una transición de uno o varios cambios en cualquier circuito multinivel **para cualquier retardo** (`digital2/carreras.py`: modelo de carreras binario con retardos inerciales, con o sin retardo en los cables; estáticos, dinámicos, de función o lógicos, carreras y oscilaciones; simulación ternaria de Eichelberger), máximo exacto respecto al modelo y nunca superado por la simulación con retardos al azar. Casos oficiales: 6.004 hoja de 2017 P3 (SOP laxa = sin riesgos) y Purdue ECE 270 (2019): quizzes PQ6/LQ6 4–5, exámenes de práctica A 5 y B 4/15/16 (B 16: **dos entradas cambiando a la vez**) y tres cronogramas con puertas de 10 ns. La mitigación automática solo existe para SOP/POS (consenso); ningún caso oficial tiene por respuesta un riesgo dinámico (la afirmación de Maine de que en dos niveles no los hay se comprueba en un alcance finito); con retardos de transporte hay una cota de cambios, no un máximo exacto; sin CI. Ver `DIGITAL_DL5_MATRIX.md`.**

- estáticos;
- dinámicos;
- glitches;
- detección;
- mitigación.

## D-08 Lógica secuencial
**Estado: ESPECIFICADO/PENDIENTE.**

- latch;
- flip-flop;
- registros;
- shift;
- contadores;
- divisores;
- temporización.

## D-09 FSM
**Estado: ESPECIFICADO/PENDIENTE.**

- Moore;
- Mealy;
- transición;
- estados ilegales;
- alcanzabilidad;
- minimización;
- recuperación.

## D-10 Timing
**Estado: ESPECIFICADO/PENDIENTE.**

- setup;
- hold;
- retardos;
- frecuencia máxima;
- metastabilidad;
- sincronización.

## D-11 Calculadoras digitales
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-29, DL-6): las calculadoras de `DIGITAL_DESIGN_LAB.md` §10 en `domain/digital/calc` (exactas, sin `float`), cada una con pasos y verificación por un segundo camino, en la pestaña «Calculadoras» con historial; probadas exhaustivamente en anchuras pequeñas y frente a `struct`, `numpy`, `binascii` y el códec UTF-8; 169 casos oficiales (6.004 2009 T01, T04 y quiz 1, 2017 L01, CSE 351 de la U. de Washington, CSUN COMP 222, UW-Madison 552, Pitt CS 0447, MTSU CSCI 3080, TUM, KFUPM, Oakland ECE-5736 y ECE-4710, UBC ELEX 3525, UCSD CSE 123 y CMU 15-213: Hamming, Gray, BCD, Booth registro a registro, división, CRC, coma fija y su aritmética, códigos de línea, UTF-8, temporización e IEEE 754 con subnormales, double, NaN, truncado y redondeo hacia arriba); coinciden 168 y 1 discrepa por un error de la solución (OAK5736-HW1-P5-S6); IEEE 754 con NaN con carga (prioridad x86, AArch64 o canónica) y pequeñez antes/después comparado con la FPU x86 de esta máquina; forma de onda de los códigos de línea dibujada; workflow del laboratorio digital en Linux, Windows y macOS ARM64 añadido, pero sus trabajos no llegaron a ejecutarse (sin runner asignado; ver `DIGITAL_DL6_MATRIX.md` §4): sin CI efectivo. Sin caso oficial: suma BCD, los pesos del 2-de-5 (sus palabras y distancias sí, de Bremen), división IEEE correctamente redondeada, redondeo hacia −∞ y con empates lejos del cero, y propagación de la carga de un NaN. Ver `DIGITAL_DL6_MATRIX.md`.**

- bases;
- complemento a 2;
- Gray;
- BCD;
- IEEE-754;
- fixed-point;
- paridad;
- Hamming;
- CRC;
- aritmética;
- Booth.

## D-13 Editor de esquemas
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-28, DL-3): editor sobre el núcleo de lienzo compartido (D19) con deshacer/rehacer, zoom, minimapa, selección múltiple, portapapeles, alinear/distribuir, giros, buses con separador y unión, etiquetas de red, salidas y constantes, símbolos IEC/ANSI, DRC en vivo con arreglos que conservan la función, árbol y búsqueda, uso con teclado, modo en vivo 0/1 y galería de 9 circuitos verificada con F8-Q frente a oráculos aritméticos; 5 000 elementos (edición ≈ 80 ms medida en este contenedor con `tools/dl3_mide_editor.py`); enrutado que esquiva cajas y no solapa redes (hasta 250 cables); interfaz probada offscreen y en Xvfb, símbolos comprobados por píxeles (sin imagen de la norma), aplanado frente a un oráculo independiente y enumerado entero en un alcance finito; sin CI. Pendiente: subcircuitos y biblioteca de bloques (DL-9), exportar imagen (DL-10), Windows/macOS. `X/Z` en vivo y el buffer de tres estados llegan con DL-5 (cuarta vuelta, `DIGITAL_DL5_MATRIX.md` DL5-20/21). Ver `DIGITAL_DL3_MATRIX.md`.**

- elementos (entradas, salidas, constantes, notas);
- buses y etiquetas de red;
- edición (deshacer, selección, portapapeles, alinear);
- vista (zoom, minimapa, encajar);
- símbolos IEC/ANSI;
- DRC en vivo;
- teclado;
- galería;
- escala.

## D-12 Simulación ampliada
**Estado: IMPLEMENTADO_SIN_CERTIFICAR (2026-11-29, DL-5): motor al lado del certificado con valores U/X/0/1/Z (tablas comparadas con el cuerpo oficial de IEEE `std_logic_1164`), varios conductores con resolución, buffers de tres estados (convenio propio para habilitación desconocida), retardos inercial, de transporte y ventana tcd/tpd de 6.004 (laxa y no laxa), traza `digital-trace/2` con digest; MUX2; con retardo 0 coincide con F8-Q exhaustivamente en los circuitos de 1–2 puertas sobre 2 entradas y en 120 aleatorios mayores; forma de onda de cinco valores y retardos por puerta en la pestaña «Temporización»; 35 casos oficiales coinciden: 12 de 6.004 (T04 P5, T06 P4 latch con MUX laxo, T11 A tres estados, hoja 2017 P3), 18 de Purdue ECE 270 (riesgos, AND cableado con drenador abierto y tres cronogramas con puertas de 10 ns, red a red) y 5 de Maine ECE 275; buffer de tres estados, drenador abierto y pull-up en el editor con redes compartidas por etiquetas y `X/Z` en vivo en el lienzo; exportación VCD (IEEE 1364, validada con un lector de la prueba, no con un visor de terceros); retardos guardados en el diseño; sin CI. Paso a paso con causas, retroceso, reproducción animada, modo estudio, PDF y trazas E0 (simulación, tabla, canónicas, Karnaugh, Quine-McCluskey, calculadoras, simplificación algebraica, equivalencia, banco de pruebas, aserciones y ATPG) con «Muéstrame por qué», contraejemplo en el esquema y pulsador del modo en vivo: DL-7 (2026-11-30, `DIGITAL_DL7_MATRIX.md`). Lógica secuencial (biestables, FSM, minimización, síntesis, análisis, contadores, LFSR, temporización síncrona), con 43 casos oficiales: DL-8 primer corte (2026-12-02, `DIGITAL_DL8_MATRIX.md`). DL-8b (2026-12-02, sin CI): preset/clear, maestro-esclavo D, registros universales, contadores asíncronos por eventos, ROM/RAM/FIFO, MTBF y cruces de dominio, plantillas, traza E0 `digital.fsm-synthesis`, biestables en el motor de cinco valores y en el lienzo, pestaña «Secuencial» con editor de diagramas; Segunda vuelta (2026-12-03): JK maestro-esclavo de puertas, avisos de rizado y de pulsos estrechos, inicial X, pruebas de ratón del editor; 61 casos oficiales de DL-8 coinciden (10 de Kuphaldt). Tercera vuelta: memorias (dimensionado, ampliación, multiplexado), latch SR con habilitación, lectura conservadora de pulsos estrechos, maestro-esclavo con retardos, diálogos reales; 72 casos oficiales de DL-8 coinciden (21 de Kuphaldt, archivados); MTBF y RAM/FIFO ciclo a ciclo solo con oráculos internos. Cuarta vuelta: organización cuadrada de DRAM y bloque de memorias en la pestaña, salidas posibles de un sincronizador (con supuesto de resolución), condición C del maestro-esclavo con retardos en una rejilla exhaustiva; 101 casos oficiales de DL-8 coinciden (29 de Georgia Tech); MTBF, frecuencia máxima de rizado y RAM/FIFO ciclo a ciclo siguen sin caso oficial. Quinta vuelta: sincronizador en la pestaña y D maestro-esclavo con retardos (rejilla exhaustiva, cotas suficientes de setup/hold). Sexta vuelta: MTBF numérico y desfase de reloj tolerable validados con 13 soluciones oficiales de Harris & Harris (12 coinciden, 1 discrepa por un desliz de la solución); 114 casos oficiales de DL-8. Séptima vuelta: lectura enumerada de los pulsos estrechos (con el supuesto de actuar del todo o no actuar), comprobada contra un enumerador por subconjuntos y contra la conservadora. Octava vuelta: temporización síncrona (periodo mínimo, setup/hold, desfase tolerable) en la pestaña con una red escrita en texto; márgenes medidos de las cotas del D maestro-esclavo. Novena vuelta: fases de reloj de un mismo periodo, biestables de bajada y latches con préstamo de tiempo (`seq/sta.py`), red leída del lienzo (comprobada contra el motor de eventos), tcd mínimo en la pestaña y ventana exacta del D maestro-esclavo en el modelo de eventos; casos oficiales de latches siguen fuera. Décima vuelta: relojes de periodos distintos (hiperperiodo, como mucho 64 ventanas por reloj; comprobado contra un recorrido desenrollado y contra el motor de eventos con relojes T y 2T) y latch D por nivel (`DLATCH`) en el lienzo, en el motor ampliado y en la temporización del lienzo (comprobado contra un latch ideal y contra el motor). Undécima vuelta (2026-12-04): `distinguir` contra particiones y enumeración completa hasta |a| + |b| − 1; entradas/salidas externas con restricción y holgura por ventana en `seq/sta.py` (contra `temporizacion` y contra el desenrollado); el pipeline de GitHub sigue sin arrancar (facturación). Después: periodo mínimo exacto con fases (`periodo_exacto`; la viabilidad es un intervalo, no siempre monótona), E/S externas también en el lienzo (contrastadas con el motor de eventos) y certificado de `distinguir` comprobado en tiempo de ejecución. Tercera tanda: 8 casos oficiales de WUSTL CSE 260M (7 coinciden, 1 discrepa), incertidumbre de reloj en `sta` y variación de retardos (motor de eventos con retardos y relojes desplazados: una muestra; el argumento está escrito en `seq/sta.py`), y comprobador de `distinguir` con demostración escrita y verificación exhaustiva en 1–2 estados, 0–1 bits de entrada (y, desde el 2026-12-04, demostración mecanizada en Coq de búsqueda, comprobador y especificación —igualada a la definición de libro— ; el código que se ejecuta es la extracción de esas definiciones, con el traductor contrastado contra la extracción a OCaml); metaestabilidad fuera del análisis por definición (desde la séptima tanda, modelo propio del tiempo de resolución en tiempo continuo, sin caso oficial, coherente con la ley exponencial y el MTBF; con ruido opcional, en el informe del análisis con fases y en la pestaña; MTBF con casos oficiales de medidas reales, TI SDYA006: 4 coinciden, 1 discrepa; t_res(Δ) y ruido contrastados con un latch CMOS de nivel 1 simulado en ngspice y con seis latches e instancias PVT con modelos SKY130, ruido blanco, coloreado y 1/f; ningún biestable real medido frente a Δ); sin caso oficial de latches. Quinta tanda: retardo por suceso en el motor de eventos (opcional) contrastado con el análisis, puntos de metaestabilidad (dónde no hay garantía) y tres ejercicios oficiales de biestables también por `sta`. Ver `DIGITAL_DL5_MATRIX.md`.**

- 2/4 estados;
- X/Z;
- retardos;
- eventos;
- estímulos;
- trazas;
- replay;
- serialización;
- VCD.

---

# 7. AEROSPACE_LAB

## A-01 Mecánica orbital
**Estado: ESPECIFICADO/PARCIAL.**

- Kepler;
- elementos orbitales;
- anomalías;
- posición/velocidad;
- periodo;
- energía;
- tipos de órbita;
- Hohmann;
- J2;
- propagación;
- visibilidad.

## A-02 Ground track y geometría
**Estado: ESPECIFICADO/PARCIAL.**

- latitud/longitud;
- huella;
- elevación;
- acimut;
- distancia;
- ventana de visibilidad;
- duración;
- Doppler.

## A-03 Antenas y propagación
**Estado: ESPECIFICADO/PENDIENTE.**

- ganancia;
- apertura;
- patrón;
- polarización;
- pérdidas;
- espacio libre;
- gases;
- lluvia;
- atmósfera;
- enlaces.

## A-04 Balance de enlace
**Estado: ESPECIFICADO/PARCIAL.**

- potencia;
- EIRP/PIRE;
- FSPL;
- G/T;
- temperatura;
- C/N0;
- Eb/N0;
- BER;
- margen;
- uplink/downlink;
- transpondedor.

## A-05 Ruido
**Estado: ESPECIFICADO/PARCIAL.**

- temperatura de ruido;
- figura de ruido;
- Friis;
- cascadas;
- ruido de antena;
- contribuciones del receptor.

## A-06 Capa física
**Estado: ESPECIFICADO/PENDIENTE.**

- modulación;
- codificación;
- eficiencia espectral;
- Shannon;
- BER;
- ganancia de codificación;
- límites de enlace.

## A-07 Diagramas de enlace
**Estado: ESPECIFICADO/PENDIENTE.**

- transmisor;
- antena;
- canal;
- receptor;
- LNA;
- transpondedor;
- cadena de cálculo;
- correspondencia diagrama↔modelo.

---

# 8. Auditoría transversal

Además del contenido técnico, los cinco labs deben compartir el mismo catálogo de capacidades académicas:

| Capacidad | MATH | CIRCUITS | SIGNALS | DIGITAL | AERO |
|---|---|---|---|---|---|
| Enunciado estructurado | ✓ | ✓ | ✓ | ✓ | ✓ |
| Datos tipados | ✓ | ✓ | ✓ | ✓ | ✓ |
| Hipótesis | ✓ | ✓ | ✓ | ✓ | ✓ |
| Selección de método | ✓ | ✓ | ✓ | ✓ | ✓ |
| Pasos explicados | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verificación independiente | ✓ | ✓ | ✓ | ✓ | ✓ |
| Incertidumbre/error | ✓ | ✓ | ✓ | ✓ | ✓ |
| Gráfica/diagrama | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ejercicio paramétrico | ✓ | ✓ | ✓ | ✓ | ✓ |
| Semilla reproducible | ✓ | ✓ | ✓ | ✓ | ✓ |
| Corrección de errores | ✓ | ✓ | ✓ | ✓ | ✓ |
| Historial de intentos | ✓ | ✓ | ✓ | ✓ | ✓ |
| Exportación de informe | ✓ | ✓ | ✓ | ✓ | ✓ |
| Accesibilidad | ✓ | ✓ | ✓ | ✓ | ✓ |

## 9. Regla de auditoría

A partir de este documento, una frase como:

> “MathLab tiene trigonometría”

ya no se considera evidencia suficiente.

Debe poder responderse:

> ¿Qué funciones? ¿Qué identidades? ¿Qué dominios? ¿Qué transformaciones? ¿Qué casos límite? ¿Qué método de resolución? ¿Qué verificación? ¿Qué tests? ¿Qué CI? ¿Qué estado?

La misma regla se aplica a circuitos, señales, digital y aeroespacial.

## 10. Próxima clasificación

Los documentos individuales conservan el detalle propio de cada laboratorio. Este catálogo es el índice de control. Cuando una familia se amplíe, debe actualizarse su entrada y su documento de laboratorio, manteniendo el mismo ID y sin convertir documentación en falsa evidencia de implementación.


## Auditoría de la trigonometría

Un barrido del motor entero buscando **respuestas falsas**, no capacidades
faltantes. Vive en `tests/test_mathlab_auditoria.py` (326 comprobaciones) y
comprueba cada cosa por un camino que no consulta el cálculo que la produjo:

| familia | segundo camino |
|---|---|
| identidades | `numeric_agreement` con puntos sembrados, más control negativo |
| derivadas | las dos tablas de derivadas, en los dos árboles de expresiones |
| integrales | derivar la primitiva y compararla con el integrando |
| ecuaciones | sustituir cada miembro en la ecuación **original** |
| ceros, dominio, periodo | conjunto exacto y las banderas abierto/cerrado |
| series | el error tiene que **bajar** al subir el orden |
| gráficas | el sello del módulo, que muestrea la función |
| conversión entre árboles | ida y vuelta numérica |

Encontró dos bugs reales que ninguna otra prueba veía:

- **`x^(3/2)` volvía del otro árbol como `√x`.** El numerador del exponente se
  perdía en la conversión, y la primitiva de `√x` —que es `x^(3/2)·2/3`— salía
  `2·√x/3`, cuya derivada es `1/(3√x)`. El primer arreglo puso el numerador
  encima de la raíz y dio `x^3·√x`, que es `x^(7/2)` y sale 35 veces demasiado
  grande. Las dos versiones **se imprimen como una potencia fraccionaria** y sólo
  derivar lo delata: la parte entera va DEBAJO de la raíz.
- **El bucle de Taylor leía el término de orden k con la derivada de orden k+1**
  mientras el coeficiente salía como recíproco. Dos fallos que se cancelaban, que
  es la razón por la que todo valor intermedio parecía plausible.


## 6. Revisión documental del 2026-10-18

La revisión detectó documentación de estado que debe reconciliarse con la evidencia ejecutable: MathLab enumera 121 calculadoras, mientras el gate fechado el 2026-10-09 certifica 80 operaciones registradas en aquella ejecución; SignalsLab conserva un recuento de 91 tests fechado el 2026-10-16 pese a los cambios/integración registrados el 2026-10-17. Estos números son históricos, no resultados de CI actuales. Antes de elevar un bloque a **CERTIFICADO**, repetir las suites y gates sobre el commit que se pretende certificar y actualizar aquí el recuento, fecha y alcance exactos. Esta revisión no modifica el estado de Circuitos. **Actualización 2026-10-23**: el gate se ha vuelto a ejecutar sobre `main` (con los PR #7, #8 y #10): `pulido.certifica()` da 125 operaciones comprobadas, 0 fallos y 0 sin muestra; pasos y robustez sin fallos; accesibilidad 125/125 (`docs/gates/GATE-MATH-LAB-CERTIFICATION.md`). Es la certificación del certificador de dominio con sus muestras canónicas, no una prueba de corrección para toda entrada; CI no ha corrido. **Estado vigente 2026-11-19**: 131 operaciones registradas y comprobadas (`pulido.certifica()` 131/0/0); los estados de familia de este catálogo se reconciliaron en la misma fecha como `IMPLEMENTADO_SIN_CERTIFICAR` / `IMPLEMENTADO_PARCIAL`, salvo M-06 y M-08, certificados en alcance acotado.

## Auditoría de Electromagnetismo y Sistemas Físicos (Anti-Overfitting y Segundo Camino)

Un barrido riguroso anti-sobreajuste (anti-overfitting) y de doble camino independiente sobre los problemas y exámenes oficiales de Electromagnetismo (UPC - ETSETB / GREELEC). Vive en `tests/test_physics_electromagnetisme_stress_audit.py` (18 comprobaciones) y contrasta analíticamente cada deducción sin fijar constantes ni forzar asserts ad-hoc:

| Operación / Fenómeno | Primer camino (Deducción canónica) | Segundo camino (Contraprueba independiente) | Tolerancia / Criterio |
|---|---|---|---|
| Energía electrostática en esferas conductoras | Sumatorio de potenciales y cargas $U = \frac{1}{2}\sum Q_i V_i$ | Integral volumétrica de densidad de energía $\int \frac{1}{2}\varepsilon_0 E^2 dV$ | Discrepancia $< 10^{-12}\text{ J}$ |
| Teorema de Poynting en conductor óhmico | Flujo entrante por superficie lateral $\oint \vec{S}\cdot d\vec{A}$ | Pérdidas Joule por disipación interna $I^2 R = I^2 \frac{L}{\sigma \pi (b^2-a^2)}$ | Discrepancia $< 10^{-12}\text{ W}$ |
| Fuerza en espira rectangular coplanar | Integración directa de fuerza de Lorentz $d\vec{F} = I d\vec{L}\times\vec{B}$ | Derivada espacial del flujo magnético $F = I_2 \frac{\partial \Phi}{\partial a} = I_1 I_2 \frac{\partial M}{\partial a}$ | Discrepancia $< 10^{-12}\text{ N}$ |
| Espira poligonal regular (Biot-Savart) | Suma finita de segmentos $B_n = \frac{\mu_0 I}{2\pi R} n \tan(\frac{\pi}{n})$ | Límite continuo de L'Hôpital para $n \to \infty$: $B_\infty = \frac{\mu_0 I}{2R}$ | Convergencia monótona y ratio exacto |
| Cilindro con corriente azimutal variable | Flujo entrante de Poynting $\vec{S} = \frac{1}{\mu_0}(\vec{E}\times\vec{B})$ | Tasa de incremento temporal de energía magnética $\frac{dU_m}{dt}$ | Identidad analítica estricta |
| Invariancia de escala (Anti-overfitting) | Factor de escala continuo $k \in [0.1, 10.0]$ sobre cargas $Q \to k Q$ | Respuesta analítica del motor comprobando $V \to k V$ y $U \to k^2 U$ | Rel. tol $< 10^{-10}$ |

## Oráculos de Problemas Canónicos de Càlcul Vectorial (UPC - ETSETB)

Resolución canónica sin memorización sobre el cuaderno oficial de 121 problemas de Càlcul Vectorial (ETSETB - UPC). Vive en `tests/test_mathlab_problemes_calcul_vectorial.py` (26 pruebas):

| Tema / Problema | Procedimiento Analítico (Trace) | Segundo Camino / Oráculo (Seal) | Resultado |
|---|---|---|---|
| Dominis i Topologia d' $\mathbb{R}^n$ | Preimágenes por funciones continuas e interiores | Clasificación analítica de conjuntos abiertos/cerrados | Exacto |
| Superfícies de nivell i quàdriques | Invariantes de signatura de matrices 3×3 cuadráticas | Centro y forma reducida canónica | Clasificación estricta |
| Límits multivariables | Coordenadas polares con cota superior $r^k$ independiente de $\theta$ | Comprobación de no dependencia angular | Límit $0$ probado |
| No existència de límit | Haces de curvas paramétricas (rectas $y=mx$, parábolas $y=\lambda x^2$) | Diferentes valores de límite según el parámetro | No existencia demostrada |
| Teorema de la funció inversa | Matriu Jacobiana $J_g$ en $\mathbb{R}^3$ y determinante | Cálculo de la inversa $J^{-1}$ y comprobación $J \cdot J^{-1} = I$ | Verificado |
| Teorema de la funció implícita | Gradientes de ligadura $\nabla F$ y cálculo de derivadas parciales | Derivadas segundas y plano tangente implícito | Verificado |
| Polinomis de Taylor de grau 2 | Expansión multivariable exacta $f(a) + \nabla f \cdot h + \frac{1}{2}h^T H h$ | Evaluación numérica en entorno infinitesimal | Rel. err $< 10^{-4}$ |
| Extrems locals i matriu Hessiana | Búsqueda analítica de raíces $\nabla f = 0$ con Gröbner | Criterio de menores principales de Sylvester y análisis direccional | Clasificación exhaustiva |
| Integració múltiple | Integrales iteradas con teorema de Fubini | Inversión del orden de integración y cambio de variable | Discrepancia $< 10^{-6}$ |
| Teoremes integrals de la divergència | Integral de flujo de superficie cerrada $\iint \vec{F}\cdot d\vec{S}$ | Teorema de Gauss-Ostrogradsky $\iiint \nabla \cdot \vec{F} dV$ | Identidad demostrada |

## Oráculos del Libro Completo de Problemes d'Electromagnetisme (M. Net, UPC, 57 páginas)

Resolución canónica sin atajos sobre el libro oficial de 141 problemas de Electromagnetisme (M. Net, UPC). Vive en `tests/test_physics_problemes_electromagnetisme_net.py` (36 pruebas de oráculo analíticas y numéricas, 100% pasando):

| Capítol / Tema | Fenómeno Físico / Problema | Procedimiento Analítico (Trace) | Verificación Doble / Independiente (Seal) |
|---|---|---|---|
| Cap. 1: Electrostàtica | Anell i semicercle carregat en eix | Integración de elementos infinitesimales $dq = \lambda dl$ | Máximo analítico en $x = R/\sqrt{2}$ y aproximación cercana |
| Cap. 1: Electrostàtica | Dipol elèctric sobre eixos | Superposición Coulombiana exacta de par $(+Q, -Q)$ | Límite dipolar lejano $E \sim p / (4\pi\varepsilon_0 r^3)$ |
| Cap. 1: Electrostàtica | Cajas de Gauss y flux en cub | Densidad de carga variable $\nabla \cdot \vec{E} = 2cx$ | Teorema de Gauss $\oint \vec{E}\cdot d\vec{A} = \iiint \nabla \cdot \vec{E} dV$ |
| Cap. 1: Electrostàtica | Conductores esféricos conectados | Condición de equipotencialidad $V_1 = V_2$ | Efecto de puntas $E_2 / E_1 = R_1 / R_2$ (`VERIFIED`) |
| Cap. 2: Conducció | Densidad y velocidad de deriva | $J = I/A = n q v_d$ en cobre | Comprobación dimensional y microscópica |
| Cap. 2: Conducció | Conducción radial cilíndrica y esférica | Integración de capas coaxiales/esféricas en serie $dR$ | Dualidad $RC$: $R \cdot C = \varepsilon / \sigma$ (`VERIFIED`) |
| Cap. 3: Magnetostàtica | Ciclotrón y helicoidal | Fuerza de Lorentz $\vec{F} = q(\vec{v}\times\vec{B})$ | Isocronismo del período $T = 2\pi m / (qB)$ independiente de $v$ |
| Cap. 3: Magnetostàtica | Fuerza entre conductores paralelos | Ley de Ampère $B = \mu_0 I_1 / (2\pi d)$ | Fuerza de Lorentz sobre segundo conductor $F = I_2 L B_1$ (`VERIFIED`) |
| Cap. 3: Magnetostàtica | Espira poligonal regular (Biot-Savart) | Suma de lados finitos $B_n = \frac{\mu_0 I}{2\pi R} n \tan(\pi/n)$ | Límite continuo de L'Hôpital para $n \to \infty$: $B_\infty = \frac{\mu_0 I}{2R}$ (`VERIFIED`) |
| Cap. 3: Magnetostàtica | Solenoide finito y extremos | Ley de Biot-Savart integrada en cilindro | Caída simétrica al 50% en los extremos $B_{\text{ext}} = \frac{1}{2} B_{\text{centro}}$ |
| Cap. 4: Camps variables | Varilla móvil sobre rieles (Faraday) | FEM de movimiento $\mathcal{E} = B L v$ y corriente inducida | Potencia mecánica $F v$ == Disipación Joule $I^2 R$ (`VERIFIED`) |
| Cap. 4: Camps variables | Inductancia mutua de solenoides | Flujo magnético encadenado $\Phi_{12} = \mu_0 n_1 n_2 \pi R_1^2 L I_2$ | Simetría de acoplamiento $M_{12} = M_{21}$ (`VERIFIED`) |
| Cap. 4: Camps variables | Teorema de Poynting en conductor óhmico | Flujo entrante por superficie lateral $\oint \vec{S}\cdot d\vec{A}$ | Pérdidas Joule volumétricas $\int \vec{J}\cdot\vec{E} dV = I^2 R$ (`VERIFIED`) |
| Cap. 5: Maxwell buit | Corriente de desplazamiento en condensador | Tasa temporal de campo eléctrico $I_d = \varepsilon_0 A \partial E / \partial t$ | Ley de Ampère-Maxwell $\oint \vec{B}\cdot d\vec{l} = \mu_0 I_d$ (`VERIFIED`) |
| Cap. 5: Maxwell buit | Operadores rotacional y divergencia | Campos vectoriales arbitrarios en $\mathbb{R}^3$ | Teoremas de Stokes y Gauss verificados simbólica y numéricamente |
| Cap. 5: Maxwell buit | Ondas planas electromagnéticas | Ecuación de onda de d'Alembert $\nabla^2 \vec{E} = \mu_0\varepsilon_0 \partial^2\vec{E}/\partial t^2$ | Relaciones de dispersión $c = 1/\sqrt{\mu_0\varepsilon_0}$ e impedancia $E_0 = c B_0$ |
| Cap. 6: Medis materials | Condensador plano con dieléctricos múltiples | Continuidad de desplazamiento $D = \sigma_f$ en interfases | Neutralidad de carga ligada $\sum \sigma_b = 0$ y energía dual (`VERIFIED`) |
| Cap. 6: Medis materials | Corteza dieléctrica esférica | Cargas de polarización $\sigma_b = \vec{P}\cdot\hat{n}$ | Salto de potencial $\Delta V$ a través de la corteza dieléctrica |
| Cap. 6: Medis materials | Medios magnéticos y ley de Curie | Magnetización $\vec{M}$ y alineamiento térmico | Relación constitutiva $\vec{B} = \mu_0 (\vec{H} + \vec{M})$ y $K_m = 1 + \chi_m$ (`VERIFIED`) |
