# Catálogo maestro de cobertura de Laboratorios

> Las pantallas QML de la rama `ui/qml-base` ([`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md)) no cambian ningún estado de este catálogo: tener pantalla no es cobertura.

Fecha de revisión documental: 2026-12-16 (base histórica: 2026-10-01); familias de Circuitos reconciliadas parcialmente el 2026-12-11 (§4); familias de Digital Design Lab reconciliadas el 2026-12-16 (§6); familias de AerospaceLab sincronizadas el 2026-12-16 (§7); PhysicsLab incorporado en §11

Este documento establece el nivel de exhaustividad obligatorio para los seis laboratorios de AcademicCore (MathLab, CircuitsLab, SignalsLab, Digital Design Lab, AerospaceLab y PhysicsLab). Su objetivo es evitar el patrón detectado en trigonometría: un documento puede declarar un área amplia sin haber descompuesto todas sus familias, casos límite, verificaciones y criterios de completitud.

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
**Estado global: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): 133 muestras canónicas de `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): T-01 a T-24 implementadas, `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
en `tests/test_mathlab_auditoria.py`, que pasó de 326 a 485 en aquella revisión (hoy define 526, `pytest --collect-only`, 2026-12-07).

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
  faltara el motor, es que **existe** (`mathlab/crecimiento_asintotas.py`) y lleva el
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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; siguen vigentes los límites teóricos declarados en `MATHLAB-HUECOS-TEORICOS.md` y no implica CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (auditoría de 2026-10-14): muestras canónicas y 101+39 pruebas (`teoremas_calculo` define 39, no 41: recuento del 2026-12-07); no implica corrección para toda entrada ni CI ejecutado.**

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

Pruebas de la suite: `tests/test_mathlab_m06_vectorial.py` (101 tests) y `tests/test_mathlab_teoremas_calculo.py` (39 tests; antes ponía 41).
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

**Estado global del bloque M-06:** CERTIFICADO EN ALCANCE ACOTADO (el mismo estado de la cabecera; antes esta línea decía «CERTIFICADO AL 100%», que contradecía la cabecera y no tiene evidencia de toda entrada). La auditoría del 2026-12-07 encontró que el volumen del elipsoide con a, b, c simbólicos no estaba soportado por `multiple` y que la integral 2023-P2 en cartesianas solo salía numérica con una estimación de error ≈ 500× optimista; en la segunda pasada del mismo día se corrigieron (parámetros positivos declarados con `parametros`; paso automático a polares; error declarado ya no optimista en 3 integrandos contrastados con SciPy, sin ser una cota demostrada) y se añadieron regiones de revolución por desigualdades, `angulo_curvas` y `curvas_nivel` (`MATHLAB-HUECOS-TEORICOS.md` §8). Ninguna fila de esta tabla se ha recertificado con el criterio 10 de valor.

## M-07 Ecuaciones diferenciales y transformadas
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; siguen vigentes los límites teóricos declarados en `MATHLAB-HUECOS-TEORICOS.md` y no implica CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-28): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py` + 25 reglas formales en `pruebas_verifica.py` (`tests/test_math_pruebas_reglas_generales_ext.py`: 30/30); no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO / frontera con SIGNALS_LAB (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; siguen vigentes los límites declarados (trenes infinitos y soporte no compacto fallan cerrado) y no implica CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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
**Estado: CERTIFICADO EN ALCANCE ACOTADO (verificación local 2026-12-27): `pulido.certifica()` + validación Regla 11 en `tests/test_mathlab_families_cert.py`; no implica corrección para toda entrada ni CI remota ejecutada.**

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

> Registro de pendientes y auditoría de trazabilidad (2026-12-16): [CIRCUITS_PENDING_GAPS.md](CIRCUITS_PENDING_GAPS.md) · [CIRCUITS_TRACEABILITY_AUDIT.md](CIRCUITS_TRACEABILITY_AUDIT.md). Documentos de auditoría; no certifican cobertura.

> **Reconciliación del 2026-12-08.** Hasta esta fecha las familias C-01 a C-13 seguían como ESPECIFICADO/PARCIAL/PENDIENTE de la versión base (2026-10-01), aunque `CIRCUITS_LAB.md` §21.2.2 registra fases cerradas desde entonces. Este bloque solo traslada aquí lo que ya consta en §21.2.2 y en los gates; **no se ha ejecutado ninguna suite nueva para esta reconciliación**. Inventario ítem a ítem (2026-12-08): `CIRCUITS_INVENTARIO_FAMILIAS.md`, generado y con puerta (`tests/test_circuits_inventario_familias.py`): de las 128 viñetas, 68 `ENLAZADO`, 49 `ENLAZADO_CON_LIMITE`, 9 `PARCIAL`, 0 `SIN_PRUEBA` y 2 `SIN_ENLACE` (C-09 «límites» y C-13 «trazabilidad metrológica»). Enlazar no es demostrar que el ítem esté completo ni que sus pruebas pasen: el inventario no ejecuta ninguna. Puntos 4 a 24 del contrato del §2: pasada automática por indicios sintácticos en `CIRCUITS_INVENTARIO_CONTRATO.md` (puntos 11-14, 16 y 19-24, con puerta `tests/test_circuits_inventario_contrato.py`); los puntos 4-10, 15, 17 y 18 (casos normales y límite, dominio, hipótesis, métodos, selección, transformaciones, gráfica, tipos de ejercicio y errores típicos) siguen **NO_REVISADO** en todas las viñetas.
>
> Reglas aplicadas (histórico, reconciliación del 2026-12-08; véase la actualización del 2026-12-16 más abajo):
> - **IMPLEMENTADO_SIN_CERTIFICAR**: la familia cae sobre fases cerradas (CI-1, CI-2, CI-3, CI-5; CI-4 y CI-7 con desviaciones) con código y pruebas locales. No es CERTIFICADO: ninguna fase tiene la CI de GitHub ejecutada y falta el inventario ítem a ítem.
> - **PARCIAL**: la familia depende sobre todo de fases no cerradas (CI-6, CI-8, CI-9 sin cierre formal, CI-10 y CI-11 sin gate propio, CI-12 parcial).
> - Ninguna familia de Circuitos está CERTIFICADA.
> - Validación con soluciones oficiales (regla 11): `CIRCUITS_VALIDACION_OFICIAL.md` (UPC: 51 coinciden, 30 discrepan, 20 parciales; MIT/TU Delft: 92 coinciden, 168 parciales, 11 discrepan, 102 no soportados, recuento del 2026-11-29) y `ci9_ejercicios_reales/INFORME_CONSOLIDADO.md` (CI-9: 1.ª tanda del 2026-12-07, 12 de 44 coinciden; 2.ª tanda del 2026-12-08, 11 coinciden más 1 revisión de 67 ejecuciones, de las que 11 son revisiones de la 1.ª, y 1 discrepa; el informe no da un total de casos únicos; esos casos están en catálogos markdown, **no** en pruebas de pytest reejecutables).
> - Suite completa de Circuitos: la última ejecución completa se detuvo al 37 % el 2026-12-07 (`_cierre_2026-12-07/README.md`); no hay recuento completo vigente.

> **Actualización del 2026-12-16.** Revisión documental (no se ejecutó suite ni CI): los estados de familia se actualizan con los gates y `CIRCUITS_LAB.md` §21.2.2 sin reescribir veredictos históricos. Fases cerradas: CI-0, CI-1, CI-2, CI-3, CI-5, **CI-4, CI-6 y CI-7 cerradas con desviaciones** (CI-4 y CI-7 el 2026-12-07; CI-6 el 2026-12-14, sin CI de GitHub y con adendas del 14–15 de diciembre). Sin cierre: CI-8 (en curso), CI-9 (sub-olas hechas, sin cierre formal), CI-10 y CI-11 (sin gate propio), CI-12 (parcial), CI-13/CI-14/CI-15 (no cerradas) y CI-16 (no certificada; 60 de 62 filas hechas, faltan A16 y G3). **Ninguna familia ni fase está certificada**: la CI de GitHub sigue sin ejecutarse.
>
> El inventario de 128 viñetas sigue siendo la base cuantitativa (`CIRCUITS_INVENTARIO_FAMILIAS.md`): 68 `ENLAZADO`, 49 `ENLAZADO_CON_LIMITE`, 9 `PARCIAL`, 0 `SIN_PRUEBA`, 2 `SIN_ENLACE` (C-09 «límites» y C-13 «trazabilidad metrológica»); enlazar no es certificar ni demuestra corrección. Última verificación registrada de la suite de Circuitos: alcance CI-6 del 2026-12-14 (1126 passed + 2 skipped, Windows, Python 3.12.10, worktree limpio); no hay recuento completo vigente. La cifra de 1637 pruebas del 2026-10-23 está desactualizada.

### Informe de huecos por familia (2026-12-16)

Estados en el vocabulario pedido: `implementado y verificado` significa verificado en el alcance de los gates citados (evidencia local registrada, no certificación ni CI de GitHub); `implementado sin verificar` = hay código y pruebas locales pero no hay gate propio, cierre formal ni validación regla 11 de la familia; `parcial con límite` = hay implementación con huecos o límites declarados. Esta revisión documental no reejecutó ninguna suite.

| Familia | Estado | Huecos / límites | Evidencia |
|---|---|---|---|
| **C-01** Fundamentos | parcial con límite | Reciprocidad solo como propiedad de un dos puertas (sin teorema con pasos); límites en mallas/fuentes/transformación; CI de GitHub no ejecutada. | CI-0/CI-1 cerradas; 8 ENLAZADO, 4 con límite, 1 PARCIAL. |
| **C-02** Equivalentes | implementado y verificado | Verificado en el alcance de CI-1/CI-2 (gates locales), no certificado; CI de GitHub no ejecutada. | 7/7 ENLAZADO; CI-1/CI-2 cerradas. |
| **C-03** DC y potencia | parcial con límite | Tolerancias dependen de CI-12.3/CI-12 (sin cierre de fase); nota de inventario en «energía» (`energia_almacenada` existe pero ninguna prueba lo nombra); CI de GitHub no ejecutada. | CI-1/CI-2 cerradas; 6 ENLAZADO, 1 con límite. |
| **C-04** AC y fasores | parcial con límite | Convención RMS/pico sin conversión propia (solo calculadoras con convención declarada); límite de factor de potencia (senoidal, armónicos dados); CI de GitHub no ejecutada. | CI-2/CI-7 cerradas (CI-7 con desviaciones); 6 ENLAZADO, 1 con límite, 1 PARCIAL. |
| **C-05** Transitorios | implementado y verificado | En el alcance de CI-2/CI-6; CI-6 cerrada con desviaciones (CI de GitHub no ejecutada, TRAN no lineal fuera de 2 s, sin garantía de tiempo en no lineales grandes); límites de primer/segundo orden y condiciones iniciales; nota en «energía». | CI-2 cerrada y CI-6 cerrada con desviaciones (`GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`); 8 ENLAZADO, 2 con límite. |
| **C-06** Laplace y transferencia | implementado y verificado | En el alcance de CI-2; límites declarados (MNA simbólico sin tope de incógnitas, fracciones parciales y condiciones iniciales con trozos numéricos); CI de GitHub no ejecutada. | CI-2 cerrada; 9/9 ENLAZADO (3 con límite). |
| **C-07** Dos puertos | implementado y verificado | En el alcance de CI-2/CI-7; límites en terminación (híbrido-π sin r_o ni capacidades) y reciprocidad/simetría (N ≤ 8); CI de GitHub no ejecutada. | CI-2/CI-7 cerradas (CI-7 con desviaciones); 5 ENLAZADO, 2 con límite. |
| **C-08** Bode, filtros y resonancia | parcial con límite | Filtros activos dependen de CI-9 (sin cierre formal); el bloque de filtros sigue parcial (ruido numérico, SC sin resistencia de interruptor/kT/C/slew/ruido, guardas de 4096 puntos en el OTA, etc.); CI de GitHub no ejecutada. | CI-2 cerrada + olas CI-9 (gates CI9-13…31); 7 ENLAZADO, 2 con límite. |
| **C-09** Semiconductores | parcial con límite | 3 viñetas PARCIAL (MOSFET, JFET, modelos) y 1 SIN_ENLACE («límites» de operación); Early y activa inversa sin `beta_r` no están en el BJT a tramos; MOS sin característica por tramos; CI-6 cerrada con desviaciones, CI-8/CI-9 no cerradas; brechas medidas con ejercicios reales; CI de GitHub no ejecutada. Avances 14–15 dic (cargas GP/diodo, MOS2 IS/JS/NFS/Meyer, CJSW, XTF, PTF, Meyer nivel 1) validados contra ngspice 47, sin ejercicio oficial. | 4 con límite, 3 PARCIAL, 1 SIN_ENLACE; CI-6, CHANGELOG 14–15 dic, gate CI9-58. |
| **C-10** Analógico | parcial con límite | PLL y ADC/DAC PARCIAL (síntesis, ruido y diseño inverso no soportados); otros ítems con límites; CI-8 en curso (sin gate posterior a CI8-4 ni recuento actualizado) y CI-9 sin cierre formal; CI de GitHub no ejecutada. | 8 con límite, 2 PARCIAL; gates CI8-1…4 y CI9. |
| **C-11** RF | implementado sin verificar | 24 ítems CI-RF enlazados (16 con límite) y 8 viñetas con límite; sin gate propio ni cierre formal (CI-10), sin validación regla 11 de RF; Touchstone está en Circuitos desde CI-15; CI de GitHub no ejecutada. | Matriz CI-10/CIRCUITS_MATRIX; ausencia de `GATE-CIRCUITS-LAB-CI10*`. |
| **C-12** Energía y tecnología | parcial con límite | `cables` PARCIAL (Tabla 1 de la ITC-BT-19 e ITC-BT-06 fuera); 9 viñetas con límite (convertidores ideales, sin ESR, etc.); CI-11 sin gate propio ni cierre; CI de GitHub no ejecutada. | 9 con límite, 1 PARCIAL; ausencia de `GATE-CIRCUITS-LAB-CI11*`. |
| **C-13** Control y medida | parcial con límite | Calibración PARCIAL (sin procedimiento con patrón); trazabilidad metrológica SIN_ENLACE; 5 viñetas con límite; CI-12 parcial (12.4 sin gate propio, sin cierre de fase); CI de GitHub no ejecutada. | 5 con límite, 1 PARCIAL, 1 SIN_ENLACE; gates CI12-1/2/2B/3. |

Ninguna familia queda `pendiente`, `bloqueado` ni `fuera de alcance` a nivel de familia: los bloqueos y pendientes son de ítems o fases concretas (p. ej. fase CI-13, conjunto dorado de exámenes reales en PDF fuera del repositorio; CI-14, LLM real sin probar en el entorno; CI-16, A16 y G3 solo puede hacerlos el usuario; CI-10/CI-11 sin gate propio).


## C-01 Fundamentos y análisis sistemático
**Estado (2026-12-16): parcial con límite** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). CI-1 hecha (2026-10-14): `resolver_dc` con serie/paralelo, Millman, nodal con supernudo, mallas, MNA, superposición y Thévenin/Norton, selector por coste con justificación y segundo camino NODAL↔MNA; CI-0 (contrato, invariantes, banco canónico) completa. Sin comprobar ítem a ítem: supermallas, reciprocidad, Tellegen y transformación de fuentes como operaciones con pasos.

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
**Estado (2026-12-16): implementado y verificado** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO). Thévenin/Norton en CI-1; equivalente simbólico serie/paralelo y MNA simbólico con dependientes en CI-2 (olas 8–15, cerrada 2026-10-20). Sin inventario ítem a ítem.

- Thévenin;
- Norton;
- fuente de prueba;
- máxima transferencia;
- equivalentes con dependientes;
- reducción;
- verificación independiente.

## C-03 DC y potencia
**Estado (2026-12-16): parcial con límite** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). Resistivo, divisores, potencia y superposición en CI-1/CI-2 (cerradas); tolerancias (peor caso, RSS, Monte Carlo) en CI-12.3, fase no cerrada.

- resistivo;
- divisores;
- potencia;
- energía;
- conservación;
- superposición;
- tolerancias.

## C-04 AC y fasores
**Estado (2026-12-16): parcial con límite** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). RPS con pasos (`fasores.py`) en CI-2, cerrada; diagrama fasorial y corrección del factor de potencia en CI-7 (cerrada con desviaciones el 2026-12-07).

- impedancias;
- admitancias;
- fasores;
- potencia activa/reactiva/aparente;
- factor de potencia;
- resonancia;
- frecuencia;
- convenciones RMS/pico.

## C-05 Transitorios
**Estado (2026-12-16): implementado y verificado** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). `transitorio.py` y diodos a tramos en CI-2, cerrada; transitorio por trozos de la simulación en CI-6, cerrada con desviaciones el 2026-12-14 (`GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`), con CI de GitHub no ejecutada, TRAN no lineal fuera de 2 s y sin garantía de tiempo en circuitos no lineales grandes; adendas del 14–15 de diciembre (cargas GP y de diodo, MOS2, CJSW, XTF, PTF, Meyer).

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
**Estado (2026-12-16): implementado y verificado** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). `laplace.py` y `laplace_circuito.py` (circuito transformado con condiciones iniciales, fracciones parciales, teoremas de valor inicial/final) en CI-2, cerrada. La etiqueta PENDIENTE anterior estaba desfasada.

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
**Estado (2026-12-16): implementado y verificado** (histórico: IMPLEMENTADO_SIN_CERTIFICAR, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). Dos puertos reutilizados en CI-2 (162 pruebas reutilizadas de dos puertos y potencia según su cierre); parámetros S en CI-7. Sin inventario ítem a ítem de conversiones y terminaciones.

- z/y/h/g/ABCD;
- conversiones;
- cascada;
- terminación;
- ganancia;
- impedancias de entrada/salida;
- reciprocidad/simetría.

## C-08 Bode, filtros y resonancia
**Estado (2026-12-16): parcial con límite** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PARCIAL). Bode y síntesis (`bode.py`) en CI-2, cerrada; filtros activos en CI-9 (olas 13–31), sin cierre formal de fase. Se mantiene PARCIAL por lo que declara el texto de abajo.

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
**Estado (2026-12-16): parcial con límite** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). Diodos a tramos en CI-2; dispositivos, regiones y punto Q en CI-6/CI-8/CI-9, no cerradas. Carencias medidas con ejercicios reales en `ci9_ejercicios_reales/INFORME_CONSOLIDADO.md` (diodo con Vγ, BJT a tramos, MOS de vaciamiento, JFET, generación-recombinación, entre otras). La etiqueta PENDIENTE anterior estaba desfasada. Desde 2026-12-08 el BJT a tramos con diodos Vγ tiene motor (`tramos_bjt`) y pasan a coincidir con la solución oficial UMA-01, 04, 15, 17 y 20 (UMA-11 parcial); en el BJT a tramos siguen abiertos el efecto Early y, sin `beta_r`, la activa inversa; la activa inversa a tramos se modela desde 2026-12-10 si se da `beta_r` (sin ejercicio oficial que la valide), y en el OP no lineal el Gummel-Poon estático admite `Vaf`/`Var` (Early), `Ikf`/`Ikr`, `Ise`/`Ne`, `Isc`/`Nc` e `IRB`/`RBM` (validado contra ngspice, sin ejercicio oficial). El mismo día el nivel 1 admite MOS de vaciamiento (Vto ≤ 0) y `tramos_bjt` resuelve MOS junto a diodos y BJT a tramos por el OP no lineal (no exacto): coinciden UMA-02, 08, 14, 19, DE3-04 y DE3-12; UMA-16, 18 y DE3-06 quedan parciales y DE3-10 discrepa en dos cifras. Con MOS no hay característica por tramos, salvo (desde 2026-12-09) cuando los MOS se pueden apartar sin cambiar el resto (puerta sin corriente): así DE3-06 (b) pasa a coincidir. `tabla_verdad` nombra la función lógica de una puerta: UMA-16 y 18 (NOR) pasan a coincidir. `intervalos_regiones` da intervalos de regiones de MOS por muestreo y bisección (numérico, no exhaustivo): UMA-03 y UMA-05, que no tenían prueba de regla 11, la tienen y coinciden. Desde 2026-12-09 hay problemas inversos (`inverso_tramos`): `despeja_fuentes` (exacto) e `identifica_parametros` (Newton, sin prueba de unicidad). UMA-DE3-01, 05, 07, 08 y 09, UMA-09, 11 y 12 coinciden (`despeja` también despeja R) (con `balance_potencias`, `consumo_estatico` y `fan_out`; este último enumera las cargas en el mismo estado); UMA-DE3-02 y 11 discrepan en una cifra impresa cada uno. Desde 2026-12-10 un lazo de fuentes compatible (p. ej. dos BJT saturados en paralelo) se resuelve con el reparto de corriente como intervalo exacto (hasta 4 lazos, por Fourier–Motzkin); con más, el estado queda sin resolver. El mismo día: `calc_exceso_portadores` (EHU-SEM-03 coincide), `calc_diodo_ajuste` y `calc_jfet_diseno` (EHU-DIO-13 y EHU-FET-01 discrepan en una cifra cada uno) y `calc_mos_canal` sin μ (MIT-612-14 coincide). Desde 2026-12-10 hay calculadora inversa resistividad → dopado (`calc_dopado_desde_resistividad`): MIT-612-04 coincide y EHU-SEM-04 pasa a parcial (μp de gráficas sin soporte). También desde 2026-12-10 `calc_bjt_componentes` da la cadena γ, α_T, α, β, I_C0 con anchuras finitas: EHU-BJT-06 pasa a discrepar solo en β. Los casos EHU_DE dados por coincidentes ya tienen prueba de regla 11 (`tests/test_circuits_ehu_de_oficial.py`); EHU-DIO-02b y EHU-DIO-05 pasan a coincidir. `calc_bjt_gummel` invierte el diagrama de Gummel a dopados: MIT-612-07 coincide. `calc_fotorresistencia`: EHU-SEM-06 coincide. `calc_portadores_ionizacion` (ionización parcial y `ni` dadas): EHU-SEM-02 discrepa en una celda de 20. `calc_zener_diseno` y `calc_barra_iluminada_contactos`: EHU-DIO-10 y EHU-SEM-09 coinciden. `calc_bjt_gummel` admite anchuras metalúrgicas (resta el vaciamiento por punto fijo; unicidad no demostrada) y `calc_barra_iluminada_contactos` admite S finita en cada contacto; ningún ejercicio oficial valida todavía esos dos modos. El sello de `calc_pn_potenciales` con inversa estaba mal (salía «difiere» con valores correctos) y se ha corregido. También: `calc_mos_estructura` con φp dado y `Q_ox` (MIT-612-05 ii coincide), `calc_potencial_equilibrio` con dopado neto (MIT-612-01 vi coincide), `calc_bjt_desde_gm` (BERKELEY-105-09 coincide) y Early en la corriente de `calc_espejo` (sin ejercicio oficial que lo valide). El BJT del OP no lineal admite la parte de continua de Gummel-Poon (`Vaf`, `Var`, `Ikf`, `Ikr`, `Ise`/`Ne`, `Isc`/`Nc`, traducidos de las tarjetas `.MODEL`; `IRB`/`RBM` desde 2026-12-11, ver abajo): coincide con ngspice en 8 circuitos (`tests/test_circuits_mna_bjt_early.py`), sin ejercicio oficial que lo valide; las sensibilidades con esos parámetros se rechazan. La importación SPICE aplica `.temp` a D, Q y MOS de nivel 1 con el escalado de ngspice (Vt, Is con EG/XTI, β con XTB, fugas; KP, PHI y VTO con Eg(T)): coincide con ngspice en 8 circuitos a 3-4 temperaturas (`tests/test_circuits_spice_temperatura.py`; en el MOS, sin la fuga de las uniones de sustrato, que el motor no modela); con JFET con coeficientes térmicos falla cerrado. `calc_jfet_fuente_corriente` da el rango de U_E de una carga de corriente con JFET (saturación, V_DS,max, potencias): UVIGO-DE-02 pasa de no soportado a coincide, y UVIGO-DE-01, 03 y 04 tienen ya prueba de regla 11 (`tests/test_circuits_uvigo_de_oficial.py`). El JFET admite el modelo de Sydney (`B`, `Pb`, de ngspice) y el modo inverso intercambia drenador y fuente; antes la ley cuadrática con VDS < 0 no coincidía con ngspice con λ ≠ 0 ni en saturación inversa. Coincide con ngspice en 17 circuitos (`tests/test_circuits_spice_jfet_sydney.py`), sin ejercicio oficial que lo valide. Desde el mismo día el JFET tiene uniones de puerta (`Is`, `N`, `Vt`; en la importación, IS de ngspice con su Vt medido y su escalado con `.temp`), que coinciden con ngspice en 18 circuitos (`tests/test_circuits_spice_jfet_puerta.py`). El diodo admite `Ikf` (rodilla de alta inyección; IKF/IK de ngspice): coincide con ngspice en 8 circuitos (`tests/test_circuits_spice_diodo_ikf.py`), y `Isr`/`Nr`/`Vj`/`M` (recombinación de ngspice, fórmula identificada en sus barridos): coincide en 8 circuitos y 5 barridos I(V) (`tests/test_circuits_spice_diodo_isr.py`), también con `.temp` (12 casos). Desde 2026-12-11, el canal del JFET con VTOTC/TCV/BETATCE/BEX a otra temperatura (reglas medidas en ngspice; 33 circuitos, `tests/test_circuits_spice_jfet_temperatura.py`) y la región inversa de ngspice en los diodos importados (`RevTail`; `tests/test_circuits_spice_diodo_cola_inversa.py`). También desde 2026-12-11, la resistencia de base modulada del BJT (`Rbm`, `Irb`; RBM/IRB de ngspice) en el punto de trabajo de continua: coincide con ngspice en 11 circuitos (`tests/test_circuits_spice_bjt_rbb.py`), sin ejercicio oficial; el resto de análisis la rechaza (fallo cerrado). Con `.temp`, los coeficientes térmicos de las resistencias en serie (TRS del diodo; TRB, TRC, TRE y TRM del BJT) se aplican desde 2026-12-11 y coinciden con ngspice en 21 casos (`tests/test_circuits_spice_resistencias_temperatura.py`). Las discrepancias con soluciones oficiales tienen auditoría independiente (`tests/test_circuits_discrepancias_oficiales_auditoria.py`): seis cifras oficiales se reproducen con un desliz concreto y EHU-DIO-13 sigue sin explicación. La importación SPICE usa desde 2026-12-10 las constantes de ngspice (CODATA 2014, medidas), que explican el residuo de ~3e-7 V antes atribuido a GMIN. Desde 2026-12-11 la sensibilidad de continua acepta diodos con `Ikf`, `Isr`/`Nr`/`Vj`/`M` y puntos en la cola inversa (`RevTail`), con derivadas analíticas. Coincide con diferencias finitas del motor (8 circuitos, 1e-6 relativa) y de ngspice (6 circuitos, 2e-4 relativa) (`tests/test_circuits_sensibilidad_diodo_ngspice.py`); `RevTail` en sí no tiene derivada (modo) y se rechaza. RD/RS del MOS de nivel 1 y del JFET no tienen coeficientes térmicos en ngspice 42 (medido: «unrecognized parameter… ignored»), así que no hay nada que aplicar. **Actualización 2026-12-16:** se añadieron y validaron contra ngspice 47 las cargas GP y de diodo en transitorio y AC (`CJE/CJC/TF/TR`, `TT/CJO`), MOS2 DC con `IS/JS` (diodos de sustrato) y subumbral con `NFS`, Meyer del MOS de nivel 1 y de MOS2, capacidad lateral del diodo `CJSW×PJ`, `XTF/VTF/ITF` del GP en transitorio y AC con XTF declarada no soportada en AC, y `PTF` en AC y transitorio (Weil) (ver `CHANGELOG.md` del 2026-12-14 y 15 y adendas de `GATE-CIRCUITS-LAB-CI6-CIERRE-2.md`); el MOS de nivel 2 y los diodos de sustrato quedan en el puerto DC/AC declarado, y estos avances no tienen ejercicio oficial que los valide. C-09 sigue **parcial con límite**.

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
**Estado (2026-12-16): parcial con límite** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). Calculadoras analógicas en CI-8 (en curso) y op-amp real, realimentación, osciladores y ruido en CI-9 (sin cierre formal). PLL y diseño inverso de convertidores constan como no soportados en el informe de CI-9.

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
**Estado (2026-12-16): implementado sin verificar** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). Motor `domain/circuits/rf/` (líneas, Smith, adaptación) bajo CI-10, sin gate propio ni cierre (24 ítems `CI-RF-n` en `CIRCUITS_MATRIX.md`, 16 con límite declarado).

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
**Estado (2026-12-16): parcial con límite** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). `convertidores.py`, `magneticos.py`, `tecnologia.py` bajo CI-11, sin gate propio ni cierre (26 ítems `CI-PW-n`, 25 con límite declarado).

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
**Estado (2026-12-16): parcial con límite** (histórico: PARCIAL, reconciliado el 2026-12-08, antes ESPECIFICADO/PENDIENTE). GUM con pasos, tipos B, tolerancias y Monte Carlo GUM-S1 en CI-12.3; control en CI-12.1/12.2. CI-12 parcial, sin cierre de fase. Calibración, valores aberrantes y trazabilidad metrológica sin comprobar ítem a ítem.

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

> Registro de pendientes y auditoría de trazabilidad (2026-12-16): [SIGNALS_PENDING_GAPS.md](SIGNALS_PENDING_GAPS.md) · [SIGNALS_TRACEABILITY_AUDIT.md](SIGNALS_TRACEABILITY_AUDIT.md). Documentos de auditoría; no certifican cobertura.

> **Reconciliación documental (rama signals/lab-complete).** Estados verificados con la suite ejecutable de señales sobre esta rama y la matriz trazable `SIGNALS_COVERAGE_MATRIX.md` (módulo → servicio → UI → tests → oráculo). IMPLEMENTADO significa: motor público, servicio tipado, UI cuando aplica, tests nombrados y oráculo independiente en verde en la ejecución citada en la matriz.

## S-01 Biblioteca de señales
**Estado: IMPLEMENTADO (sin certificación de familia).**
- seno/coseno, escalón/impulso y exponenciales;
- pulsos, periódicas, chirp y señales multitone;
- ruido blanco/rosa y señales sembradas;
- WAV, generación y reproducción de audio;
- señales paramétricas y orígenes arbitrarios.
Evidencia: model.py, library.py, audio_lab.py, fourier_synth.py.

## S-02 Sistemas LTI
**Estado: IMPLEMENTADO (sin certificación de familia).**
- propiedades de sistemas, causalidad y estabilidad;
- respuesta impulsional, convolución y regímenes;
- funciones de transferencia Z/S, polos, ceros y respuesta;
- eco, reverberación, cascadas y biquads SOS.
Evidencia: lti.py, conv_view.py, transfer_function.py, biquad_sos.py.

## S-03 Espectro
**Estado: IMPLEMENTADO (sin certificación de familia).**
- DFT/FFT, DTFT y espectro de magnitud/fase;
- lectura directa e inversa, detección de picos;
- relleno de ceros, hermiticidad y fuga espectral;
- espectro de ventanas y modelo de Dirichlet.
Evidencia: spectrum.py, spectral_read.py, spectral_model.py.

## S-04 Ventanas
**Estado: IMPLEMENTADO (sin certificación de familia).**
- rectangular, triangular, Hann, Hamming, Blackman y Kaiser;
- ganancia coherente, lóbulos, resolución y ENBW;
- ventanas simétricas/periódicas según contrato.
Evidencia: windows.py, calculators.py, spectrum.py.

## S-05 Muestreo y reconstrucción
**Estado: IMPLEMENTADO.**
- Nyquist, aliasing, plegado y reconstrucción;
- ZOH/triangular y compensación de apertura (calculators.py);
- cuantización uniforme, SQNR/ENOB, dither y clipping;
- cadena ADC/DAC no ideal en punto fijo: formatos Q, modos de redondeo/overflow, FIR/biquad enteros, presupuesto de error y coste (fixed_point_dsp.py).
Evidencia: sampling.py, quantize.py, audio_lab.py, fixed_point_dsp.py; tests test_signals_fixed_point_dsp.py.

## S-06 Modulación y multiplexación
**Estado: IMPLEMENTADO.**
- AM/DSB/SSB/VSB, FM/PM con demodulación FM por frecuencia instantánea;
- modulación digital, constelaciones, AWGN y BER analítica separada de Monte Carlo;
- FDM, TDM round-robin con informe de tasas, códigos de línea validados y pulsos Nyquist;
- sincronización (Kay/PLL/Gardner) y FEC completo (convolucional/Viterbi, Hamming, LDPC, polar, turbo): ver S-12 y la matriz.
Evidencia: modulation.py, trs_analog.py, trs_digital.py, carrier_symbol_synchronization.py, channel_coding.py.

## S-07 FIR
**Estado: IMPLEMENTADO.**
- diseño por ventanas y muestreo en frecuencia;
- clasificación estructural de fase lineal;
- Parks-McClellan/Remez minimax real con alternancia, error ponderado, convergencia verificada y búsqueda de longitud mínima que cumple la plantilla (fir_parks_mcclellan.py; contraste con scipy.signal.remez en tests).
Evidencia: fir_design.py, fir_parks_mcclellan.py.

## S-08 IIR
**Estado: IMPLEMENTADO.**
- catálogo completo Butterworth, Chebyshev I, Chebyshev II y elíptico (prototipos analógicos, orden mínimo, transformaciones LP/HP/BP/BS y bilineal con prewarping);
- prototipo elíptico con funciones elípticas de Jacobi propias;
- estabilidad, SOS y biquads; respuesta contrastada con SciPy a 1e-6 en tests.
Evidencia: iir_design.py, iir_prototypes.py, biquad_sos.py.

## S-09 Parks-McClellan
**Estado: IMPLEMENTADO.**
- intercambio de Remez real (tipos I y II, bandas arbitrarias con pesos, equioscilación verificada y bandera de convergencia honesta);
- estimación de Herrmann para cota inicial y búsqueda de longitud mínima que cumple la plantilla;
- validación de bandas, cero forzado Tipo II en pi y contraste con scipy.signal.remez.

## S-10 STFT y espectrograma
**Estado: IMPLEMENTADO.**
- STFT, espectrograma y Welch;
- reconstrucción ISTFT por suma ponderada (WOLA) con informe COLA/NOLA y roundtrip exacto verificado;
- servicio tipado (stft_roundtrip).
Evidencia: stft.py, welch.py, signals_plots.py.

## S-11 Multirate
**Estado: IMPLEMENTADO.**
- decimación, interpolación y remuestreo racional directos y polifásicos (ramas nobles) con equivalencia verificada a 1e-12;
- caracterización medida de aliasing/imágenes y retardo de grupo.
Evidencia: multirate.py, polyphase_multirate.py.

## S-12 Procesos y detección (TRS 230918)
**Estado: IMPLEMENTADO.**
- TRS-1 procesos, TRS-2 detección, TRS-3 estimación, TRS-4 Wiener y TRS-5 adaptativo implementados en SignalsLab (escenas sembradas contrastadas con teoría);
- transformadas DCT/KLT/wavelets, bancos QMF, compresión imagen/vídeo/audio y arrays de sensores en SignalsLab;
- servicio tipado completo y pestañas UI 13-17 (ver matriz SIGNALS_COVERAGE_MATRIX.md);
- no confundir este bloque con las pestañas de comunicaciones llamadas históricamente TRS (cabeceras corregidas).

Actualización 2026-12-22: estado, evidencia por función y pendientes en [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md) (sin CI).

## Reconciliación transversal de SignalsLab

1. Los módulos trs_analog.py, trs_digital.py, trs_advanced.py y trs_noise_link.py describen comunicaciones y transmisión; no representan el temario de TRS 230918.
2. rf_lines.py delega las conversiones S/ABCD/Z/Y, la cascada y Touchstone en los motores canónicos Decimal de Circuits (rf.sparams, rf.networks, circuits.touchstone) — cerrado SG-23, evidencia en test_signals_sg23_delegation.py.
3. trs_noise_link.py (Friis casa con t0, enlace con assumptions explicitas) sigue siendo el calculador flotante de SignalsLab; la cascada/ruido canonica Decimal de Circuits (rf_sistemas.calc_ruido_rf) es la referencia de CircuitsLab. La unificacion de presupuestos completos entre laboratorios sigue la frontera FR-RF de la matriz, sin duplicar el algebra S/Touchstone ya delegada.
4. Motor unico de comunicaciones cerrado (SG-23): comms (Decimal) es canonico para Q, pulsos, BER exacta y geometrias de constelacion; trs_digital.py es adaptador flotante con etiquetas Gray historicas y la composicion exacta de SER QAM sobre la Q canonica.
5. La evidencia ejecutable vigente (suite de señales en verde sobre esta rama, oáculos independientes por familia y casos ES de regla 11) se detalla en `SIGNALS_COVERAGE_MATRIX.md`; los puntos 2-4 siguientes son fronteras entre laboratorios documentadas en la matriz, no huecos del alcance SignalsLab.

# 6. DIGITAL_DESIGN_LAB

> Registro de pendientes y auditoría de trazabilidad (2026-12-16): [DIGITAL_DESIGN_PENDING_GAPS.md](DIGITAL_DESIGN_PENDING_GAPS.md) · [DIGITAL_DESIGN_TRACEABILITY_AUDIT.md](DIGITAL_DESIGN_TRACEABILITY_AUDIT.md). Documentos de auditoría; no certifican cobertura.

> **Actualización 2026-12-16 (revisión documental; no se ejecutó la suite completa ni CI de GitHub en esta revisión).**
>
> **Vocabulario de estado de esta sección.** `implementado y verificado`: existe código y pruebas locales citadas, verificadas dentro del alcance indicado (no es certificación ni implica CI de GitHub). `implementado sin verificar`: existe código sin evidencia de prueba local citada en esta revisión. `parcial con límite`: existe una parte funcional acotada con límites explícitos. `pendiente`: requisito conocido no implantado. `bloqueado`: depende de un factor externo no disponible. `fuera de alcance`: excluido por decisión del spec. Ninguna familia D-01…D-12 se marca `bloqueado` ni `fuera de alcance`.
>
> **Alcance y evidencia.** El motor digital F8-Q (`domain/circuits/digital/`, lógica combinacional de dos estados LOW/HIGH, eventos con tiempo Decimal, retardo cero, 7 puertas, estímulos, trazas, replay y analizador lógico) tiene certificación histórica en su alcance según `docs/gates/GATE-F8Q-FINAL.md` (Q7: 3011 passed / 134 skipped / 0 failed en su línea base) y sus gates Q1–Q6; esa certificación no cubre el Digital Design Lab completo ni las familias D-02…D-11, y no debe leerse como certificación vigente de toda la suite. `domain/circuits/digital_circuit.py` implementa `digital-circuit/1` (histórico en `GATE-E0.1-FINAL.md`). El editor combinacional básico (`application/digital_design.py`, `ui/digital_editor.py`, JSON local `digital-design/1`, commit `1a079c09` del 2026-10-01) es posterior al gate F8-Q y queda fuera de esa certificación; tiene `tests/test_digital_editor.py` (6 pruebas). El catálogo no declara certificación de familias ni de CI de GitHub: la CI de GitHub no se ejecutó.
>
> **Informe breve de huecos por familia (2026-12-16).**
>
> | Familia | Estado | Evidencia existente | Huecos / límites principales |
> |---|---|---|---|
> | D-01 Álgebra de Boole | parcial con límite | Tablas de verdad `TRUTH_TABLES` y evaluación de 7 puertas en `domain/circuits/digital/components.py` (F8-Q, pruebas `test_f8q2*` / `test_f8q2r*`) | Solo semántica de verdad de las 7 puertas; sin variables simbólicas, expresiones, leyes, De Morgan, absorción, consenso, dualidad ni reescritura con traza |
> | D-02 Representaciones | pendiente | — | Sin expresión, tabla de verdad, minitérminos, maxitérminos, SOP, POS, formas canónicas ni don't-care |
> | D-03 Karnaugh | pendiente | — | Sin mapa de 2–6 variables, agrupaciones, wrap, don't-care, múltiples salidas ni solución mínima |
> | D-04 Minimización algorítmica | pendiente | — | Sin Quine-McCluskey, Petrick, Espresso ni coste/multisalida |
> | D-05 Equivalencia | pendiente | — (`verify_capture`/`verify_replay` en `analyzer.py`/`replay.py` solo comprueban reproducibilidad de traza/digest) | Sin tabla exhaustiva simbólica, BDD, SAT/DPLL/CDCL ni contraejemplo |
> | D-06 Síntesis | pendiente | — (el editor combinacional básico permite dibujar a mano; no sintetiza desde expresión o tabla) | Sin expresión/tabla→circuito, NAND-only, NOR-only, AOI, MUX, ROM, PLA ni tecnología objetivo |
> | D-07 Hazards | pendiente | — (la demo `xor3_glitch` es orden de eventos con retardo cero, no análisis de hazards) | Sin hazards estáticos/dinámicos, detección ni mitigación con retardos |
> | D-08 Lógica secuencial | pendiente | — | Sin latch, flip-flop, registros, shift, contadores, divisores ni temporización; el motor F8-Q es combinacional |
> | D-09 FSM | pendiente | — | Sin Moore/Mealy, transiciones, estados ilegales, alcanzabilidad, minimización ni recuperación |
> | D-10 Timing | pendiente | — | Sin setup, hold, retardos, frecuencia máxima, metastabilidad ni sincronización; el simulador es de retardo cero |
> | D-11 Calculadoras digitales | pendiente | — | Sin paquete `domain/circuits/digital/calc/` ni calculadoras digitales de bases, complemento a 2, Gray, BCD, IEEE-754, fixed-point, paridad, Hamming, CRC, aritmética o Booth en este laboratorio |
> | D-12 Simulación ampliada | parcial con límite | F8-Q: simulación por eventos 2 estados (LOW/HIGH), 7 puertas N-arias, estímulos const/toggle/pulse/pattern, traza `digital-trace/1`, replay/digest, serialización y analizador lógico de un canal con disparo por flanco; certificación histórica en `GATE-F8Q-FINAL.md`; editor combinacional básico con `digital-design/1` (pruebas de 6 casos en `tests/test_digital_editor.py`) | Sin estados X/Z/U ni 4 estados, sin retardos físicos, sin VCD, sin lógica secuencial ni timing; la certificación F8-Q es histórica y no cubre el editor añadido después; validación de JSON/estímulos del editor es básica (sin persistencia de proyectos) |
>
> La matriz de fases DL-0…DL-23 y los límites de cada módulo están en `docs/labs/DIGITAL_DESIGN_LAB.md` (§2, §19, §22.10 y §23).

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
**Estado: pendiente** (ver informe de §6).

- latch;
- flip-flop;
- registros;
- shift;
- contadores;
- divisores;
- temporización.

## D-09 FSM
**Estado: pendiente** (ver informe de §6).

- Moore;
- Mealy;
- transición;
- estados ilegales;
- alcanzabilidad;
- minimización;
- recuperación.

## D-10 Timing
**Estado: pendiente** (ver informe de §6).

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

> **Actualización 2026-12-16 (sincronización documental; sin cambios de motor).** Familias A-01…A-07 revisadas contra las puertas de certificación ejecutadas el 2026-12-16: `python tools/aero_cert_gate.py` → **NO CERTIFICADO**, 51 pendientes de 151 ítems (A-01 22, A-02 14, A-03 15; 87 OFICIAL), código de salida 1; `python tools/aero_cert_gate_a04_a07.py` → **NO CERTIFICADO**, 14 pendientes de 64 (A-04 6, A-05 1, A-06 7, A-07 0; 44 OFICIAL), código de salida 1. Vocabulario de esta revisión: `implementado y verificado`, `implementado sin verificar`, `parcial con límite`, `pendiente`, `bloqueado`, `fuera de alcance`. Ninguna familia se marca `bloqueado` ni `fuera de alcance`, y ninguna se declara certificada: la evidencia oficial cubre solo los ítems OFICIAL nombrados en los inventarios. Los bloques fechados anteriores se conservan como históricos.
>
> | Familia | Estado 2026-12-16 | Puerta: OFICIAL / pendientes / NA | Límite principal |
> |---|---|---|---|
> | A-01 Mecánica orbital | `parcial con límite` | 65 / 22 / 10 (97 ítems) | 10 PUBLICADA, 8 ORÁCULO y 4 PARCIAL sin par oficial; 0 HUECO. |
> | A-02 Ground track y geometría | `parcial con límite` | 10 / 14 / 3 (27) | 2 PUBLICADA, 10 ORÁCULO, 2 PARCIAL; los 3 NA son E0, vista de huella y fallo cerrado/arquitectura. |
> | A-03 Antenas y propagación | `parcial con límite` | 12 / 15 / 0 (27) | 14 ORÁCULO y 1 PARCIAL (P.1511 §3, radio GSO adoptado tras ajustar); 0 HUECO. |
> | A-04 Balance de enlace | `parcial con límite` | 18 / 6 / 3 (27) | 3 ORÁCULO, 3 PARCIAL; los 3 NA son DbValue, SatcomDocument y E0/interfaz del balance. |
> | A-05 Ruido | `parcial con límite` | 8 / 1 / 0 (9) | 1 PARCIAL: resto de temperatura de antena (componente de cielo por absorción con oráculo). |
> | A-06 Capa física | `parcial con límite` | 15 / 7 / 0 (22) | 3 ORÁCULO, 1 PUBLICADA, 2 PARCIAL y 1 HUECO (PH-15, excluido motivado). |
> | A-07 Diagramas de enlace | `parcial con límite` | 3 / 0 / 3 (6) | 0 pendientes; los 3 OFICIAL son los mismos ejercicios NPTEL montados como diagrama (no casos nuevos); 3 NA de interfaz/panel. |
>
> Totales de puerta: **131 OFICIAL de 215 ítems** (87 + 44), **65 pendientes** (51 + 14) y **19 NA** (13 + 6); el único HUECO (PH-15, A-06) está excluido con motivo pero la puerta lo cuenta como pendiente. Los tests focalizados de inventario, matriz y procedencia se ejecutaron en esta revisión (ver `CHANGELOG.md`); la suite completa y la CI de GitHub no se ejecutaron.

### Trazabilidad normativa integral (§9.30–§9.36)

- [Matriz integral de trazabilidad AerospaceLab](AEROSPACE_TRACEABILITY_MATRIX.md): 35 requisitos maestros §9.30 y 19 requisitos adicionales §9.34, cada uno con las dimensiones de especificación, motor, UI, visualización, verificación y evidencia; controles separados TR-PLN, TR-MIS, TR-VIS, TR-DOC y TR-ACC.
- [Matriz machine-readable](AEROSPACE_SPEC_MATRIX.json): 35 requisitos de reconciliación §9.30 más un bloque independiente de 19 requisitos §9.34 generado desde el spec y enriquecido con sus relaciones/estado documental. Los estados de certificación A-01…A-07 no se alteran por esta ampliación.
- Los estados de las 35 filas maestras siguen siendo los de [AEROSPACE_SPEC_RECONCILIACION.md](AEROSPACE_SPEC_RECONCILIACION.md). Los 19 IDs adicionales no heredan automáticamente dichos estados.

## A-01 Mecánica orbital
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL).**

> 2026-12-06: Hohmann (alrededor de un cuerpo e interplanetaria con cónicas acopladas), periodo sinódico,
> épocas de salida/llegada, ida y vuelta y asistencia gravitatoria implementados y validados con TU Delft
> AE2104 (60/60 apartados en alcance; `AEROSPACE_VALIDACION_OFICIAL.md`). El estado de la familia **no
> cambia**: siguen sin implementar los elementos ↔ vector de estado, la propagación en el tiempo, J2, la
> bielíptica, el cambio de plano, la ecuación del cohete y la visibilidad. Sin traza E0, interfaz ni
> ejercicios; sin CI de GitHub. Matriz: `AEROSPACE_AE_TRANSFERS_MATRIX.md`.
>
> 2026-12-06 (segundo corte): cambio de plano, maniobra combinada, un impulso tangente, bielíptica,
> escape, esfera de influencia y ecuación del cohete implementados. Validación con Braeunig: 44/50 cifras
> coinciden y 6 discrepan como `xfail` estricto (`AEROSPACE_VALIDACION_OFICIAL_BRAEUNIG.md`). La
> bielíptica no tiene caso publicado. El estado de la familia **no cambia**: siguen sin implementar los
> elementos ↔ vector de estado, la propagación, J2 y la visibilidad. Matriz:
> `AEROSPACE_AE_MANIOBRAS_MATRIX.md`.
>
> 2026-12-06 (tercer corte, «huecos»): elementos desde el vector de estado (no la inversa), Kepler en el
> tiempo (ν(t); no el vector (r, v) en el tiempo), hipérbolas, órbita desde el apagado, nodos, tasas J2,
> lunisolares y arrastre (ρ y H como datos), Lambert, salida/aproximación hiperbólicas y sobrevuelo plano;
> además tobera, cámara, sólidos, atmósfera 1976 y Barrowman. Braeunig: 150 coinciden, 22 discrepan
> (`xfail` estricto), 17 parciales que no cuentan, 0 no soportados. Bielíptica: ejemplo publicado no
> oficial (parcial). Traza E0 de 14 tipos, sección de interfaz y 9 ejercicios originales. El estado de la
> familia **no cambia**: faltan elementos → estado, propagación vectorial, sol-síncrona/Molniya y
> visibilidad. Sin CI de GitHub. Matrices: `AEROSPACE_AE_MANIOBRAS_MATRIX.md`,
> `AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md`.
>
> 2026-12-07 (cuarto corte, «lo no demostrado»): elementos → estado, propagación de (r, v), sol-síncrona, inclinación crítica, Molniya y pérdidas de lanzamiento calculadas (giro gravitatorio 2D), con oráculos independientes (RK4, scipy, float) y **sin caso oficial**. Por eso el estado de la familia pasa a «implementado con evidencia independiente, sin validación oficial» para L1/L2, no a validado. Falta la visibilidad. Sin CI de GitHub.
>
> 2026-12-07 (quinto corte, «tierra–satélite»): huella, elevación/acimut/alcance, ρ̇ y Doppler, ventanas de visibilidad, cobertura, eclipse cilíndrico y posición del Sol (`AEROSPACE_AE_TIERRA_VISIBILIDAD_MATRIX.md`); ascenso con rotación terrestre y varias etapas. Evidencia: oráculos float, barrido numérico, diferencias finitas, scipy; caso publicado Meeus 25.a por fuente secundaria: 1 de 2 cifras coincide (α `xfail` estricto). Estado de L5–L8: «implementado con evidencia independiente», no validado. Sin densidad > 86 km ni banco persistente de ejercicios. Sin CI de GitHub.
>
> 2026-12-07 (sexto corte): atmósfera 1976 entre 86 y 1000 km validada con las tablas I y VIII de la norma (84/88 coinciden, 4 presiones `xfail` estricto; `AEROSPACE_VALIDACION_OFICIAL_US76.md`); sombra cónica; banco persistente de ejercicios (migración 036). Sin CI de GitHub.
>
> 2026-12-07 (séptimo corte): astrometría (`astrometry.py`): nutación IAU 1980, precesión IAU 1976, refracción. Caso publicado Meeus 22.a (fuente secundaria): 2 de 2 cifras coinciden. Precesión y refracción solo con oráculos independientes (p_A de Lieske, refracción media clásica), sin caso oficial. Ascenso con densidad > 86 km (`ae-ascent/3`); formulario de ejercicios propios en la interfaz. No integradas aún en ECI → ECEF ni en `look_angles`. Sin CI de GitHub.
>
> 2026-12-07 (octavo corte, exámenes AE2104 2010-2012): primer caso **oficial** para órbitas terrestres. Coinciden 51 apartados: Hohmann LEO, cambio de plano y sus secuencias, radio GEO, coeficientes de J2 norte-sur y J2,2 este-oeste con sus equilibrios, repetición sol-síncrona (T, a, i), tercer cuerpo, eclipse cilíndrico β = 0, fase coorbital, fechas Tierra → Neptuno y salida tangente con V∞. 6 discrepan (`xfail` estricto con diagnóstico; una es un error aritmético de la solución impresa) y 26 son no soportados no numéricos. Motor nuevo: `perturbations.py`, `mission.py`, `orbit_design.repeat_sun_synchronous`. Mutaciones 21/21. El estado de la familia **no cambia**: siguen sin caso oficial la propagación, elementos ↔ estado, tasas J2 seculares y visibilidad. Sin CI de GitHub.
>
> 2026-12-08 (noveno corte, calendario): `orbital/calendar_dates.py` (`ae-calendar/1`) da la fecha de calendario de t0 + Δt (gregoriano proléptico, UT, 1583-9999; segundo camino por la fecha juliana de Meeus). `fechas_hohmann` acepta la fecha de t0 del enunciado. TU Delft P4c/P4d-fecha pasan de no soportados a coincidentes (2 fechas, tolerancia un día); las 2 fechas del ejemplo 40 (parcial) discrepan como `xfail` estricto por la misma causa ya catalogada (1,52 AU). Mutaciones 13/13. Sin husos ni segundos intercalares. Sin CI de GitHub.
>
> 2026-12-08 (décimo corte, AE2104 nov. 2011, feb. 2012 y ene. 2013): 70 cifras y 1 texto coinciden; 7 discrepan (`xfail` estricto; 6 por una sola cifra de t_stay no reproducida y 1 porque la solución usó otro μ, comprobado). Motor nuevo: armónico radial Jn,m con sus ceros (`ae-perturbations/2`), perturbación en el borde de la SoI, etapas idénticas y repetición de traza con J2 (inclinación para un a dado). Oráculos: scipy `lpmv`, numpy `legroots`, resultados conocidos. Mutaciones 18/18. Sigue sin caso oficial la propagación de (r, v) y los elementos → estado. Sin CI de GitHub.
>
> 2026-12-08 (undécimo corte, ejemplos publicados de *Orbital Mechanics Notes*, UConn, CC-BY-4.0): primer caso **publicado** (no oficial) para elementos ↔ estado, propagación de (r, v) con variables universales, Kepler hiperbólico en el tiempo, cónica desde (r, v, ν) y sombra con la línea de ápsides al Sol. 58 cifras coinciden, 8 discrepan (`xfail` estricto: 7 por usar la página elementos sin redondear en la vuelta a (r, v), 1 por la 16.ª cifra de un float64), 0 no soportadas, 1 excluida (`AEROSPACE_VALIDACION_OFICIAL_ORBITAL_MECHANICS_SPACE.md`). Motor nuevo: `propagate_hyperbolic_anomaly`, `propagate_from_radius_speed_anomaly`, `apse_line_shadow` (`ae-orbit-state/2`); v_r, v_⊥, r_p en elementos (`ae-lambert/2`); entrada por h y perifocal (`ae-state-vector/2`). Mutaciones 16/17 (1 equivalente argumentado, no demostrado para la hipérbola). Sigue **sin examen oficial** para esos temas. Sin CI de GitHub.
>
> 2026-12-08 (inventario de certificación A-01/A-02/A-03): `tools/aero_cert_inventario.py` + puerta `tools/aero_cert_gate.py` (sale con 1 mientras queden ítems no OFICIAL/NA; `AEROSPACE_CERTIFICACION_A01_A03.md`). **No certificado.** Primer caso oficial IAU (SOFA *Tools for Earth Attitude* §5.2): cadena GCRS → ITRS IAU 1976/1980/1982/1994 con motor nuevo `earth_attitude.py` (nutación de 106 términos), 33/33 cifras (`AEROSPACE_VALIDACION_OFICIAL_SOFA.md`); mutaciones 12/12. Sin CI de GitHub. Parábola (Barker, AS-29): de HUECO a OFICIAL con los apuntes Virginia Tech AOE 4134, 6/6 cifras y 5 no soportados (`AEROSPACE_VALIDACION_OFICIAL_VT_PARABOLA.md`). Centelleo poco profundo §2.4.3 (UP-22): de PARCIAL a OFICIAL. A2 y θ2 los calcula ahora el motor: P.834 §4 nuevo, h de P.1511 y Nwet de P.453. Las 54 filas de cada hoja coinciden; el test es local, con mapas. Tiempo sidéreo local (AS-03): de ORACULO a OFICIAL con el cap. 13 de Virginia Tech AOE 4134. 5 valores coinciden y hay 5 `xfail` estrictos por defectos demostrados de la fuente (`AEROSPACE_VALIDACION_OFICIAL_VT_SIDEREO.md`). Impulso tangencial (AM-08b, nuevo): OFICIAL, con 17 valores que coinciden y 5 `xfail` por la fuente. Ecuación del cohete (AM-13): OFICIAL, 3 de 3 (cap. 6 de VT, `AEROSPACE_VALIDACION_OFICIAL_VT_CAMBIOS_ORBITA.md`). Elementos desde (r, v) en elipse ecuatorial (AS-11b, nuevo): OFICIAL. El ejemplo retrógrado del cap. 9 de VT da 12 valores que coinciden y 1 `xfail` por redondeo de la fuente (`AEROSPACE_VALIDACION_OFICIAL_VT_ELEMENTOS.md`). Los casos circulares (AS-11c) quedan en ORACULO. Estado tras Δν con f y g (AS-21b, nuevo): OFICIAL con el cap. 10 de VT, hipérbola. Coinciden 24 valores y hay 2 `xfail` por la fuente (`AEROSPACE_VALIDACION_OFICIAL_VT_KEPLER.md`). Ángulos desde el sidéreo local (TV-16): de ORACULO a OFICIAL con el cap. 12 de VT. Coinciden 5 valores y hay 1 `xfail` por errata (`AEROSPACE_VALIDACION_OFICIAL_VT_ANGULOS.md`). Misión por cónicas empalmadas (AS-13b, nuevo): OFICIAL con el cap. 7 de VT. Coinciden 25 valores y hay 8 `xfail` diagnosticados (`AEROSPACE_VALIDACION_OFICIAL_VT_MISION.md`). Órbita sol-síncrona (AS-22): de ORACULO a OFICIAL. Inclinación crítica (AS-23c, nuevo): OFICIAL. Coinciden 6 de 6 con el cap. 14 de VT (`AEROSPACE_VALIDACION_OFICIAL_VT_J2.md`). Órbita desde el apagado (AS-02): de PUBLICADA a OFICIAL con el cap. 5 de VT. Coinciden 9 valores y hay 5 `xfail` por redondeo (`AEROSPACE_VALIDACION_OFICIAL_VT_APAGADO.md`). Ecuación de la energía (AS-32, nuevo) y exceso hiperbólico (AM-10, de PUBLICADA a OFICIAL) con el cap. 3 de VT: coinciden 14 valores, hay 4 `xfail` y 1 no soportado (`AEROSPACE_VALIDACION_OFICIAL_VT_ENERGIA.md`). Transferencias heliocéntricas canónicas (VT cap. 6, docs/labs/AEROSPACE_VALIDACION_OFICIAL_VT_TRANSFERENCIAS.md): AT-10 y AT-11 OFICIAL (86 coinciden, 9 xfail); AT-10e ORACULO. Maniobras UCSD Physics 141 (docs/labs/AEROSPACE_VALIDACION_OFICIAL_UCSD_MANIOBRAS.md): AM-04 OFICIAL (22 coinciden, 2 xfail). Cambio combinado de i y Ω, ASU MAE 462 (docs/labs/AEROSPACE_VALIDACION_OFICIAL_ASU_PLANO.md): AM-06 OFICIAL; AM-04b y AS-08b nuevos OFICIAL (7 de 7). Kepler en el tiempo, ASU MAE 462 L4-L5 (docs/labs/AEROSPACE_VALIDACION_OFICIAL_ASU_KEPLER.md): AS-05 OFICIAL, AS-33 nuevo OFICIAL, AS-33h ORACULO (errata de la fuente). Elementos → (r, v), ASU MAE 462 L7 (docs/labs/AEROSPACE_VALIDACION_OFICIAL_ASU_ELEMENTOS.md): AS-20 OFICIAL (10 coinciden, 9 xfail, 3 no soportados). Lambert (AS-12) e intercepción a tiempo fijo (AS-12b, motor nuevo `intercept.py`): de PUBLICADA a OFICIAL con ASU MAE 462, lección 10, 25/30 cifras, 5 `xfail` por un A redondeado en la fuente (`AEROSPACE_VALIDACION_OFICIAL_ASU_INTERCEPCION.md`). Bielíptica (AM-09): de PARCIAL a OFICIAL con ASU MAE 462, lección 9, 19/19 cifras en canónicas (`AEROSPACE_VALIDACION_OFICIAL_ASU_BIELIPTICA.md`). Maniobra combinada (AM-05), maniobra en ápside común (AM-05b, entrada nueva) y un impulso tangente (AM-08): a OFICIAL con TU Delft OCW AE1102 diap. 7-8, 37/43 cifras, 6 `xfail` (`AEROSPACE_VALIDACION_OFICIAL_TUDELFT_AE1102.md`). AE2104 diap. 10 (maniobras): AM-14c OFICIAL; 24/32 coinciden, 8 `xfail`, 3 no soportados (`AEROSPACE_VALIDACION_OFICIAL_TUDELFT_AE2104_S10.md`). AE1102 diap. 5-6 y 9-10: AS-01 y AS-26 OFICIAL, AS-01b PUBLICADA; AM-02b, AM-13c, AM-13d y AS-34 nuevos OFICIAL; 72/76 coinciden, 4 `xfail` (`AEROSPACE_VALIDACION_OFICIAL_TUDELFT_AE1102_ORBITAS_COHETES.md`). ASU L6: AS-11 OFICIAL, 25/25 (`AEROSPACE_VALIDACION_OFICIAL_ASU_ELEMENTOS_DESDE_ESTADO.md`). AS-21 OFICIAL con un valor (|r(t2)| de ASU L10). MIT 16.50 HWK 3(a): AS-14 (tobera fija por garganta) OFICIAL con 7/10 y 3 `xfail`; AS-14b (garganta desde caudal, salida adaptada) sigue PARCIAL. MIT Unified P6: AM-12 (empuje e Isp de tobera dada) y AM-13e (cohete sonda vertical) OFICIAL, 10/12 y 2 `xfail`; AM-12b (entradas directas) sigue PUBLICADA. Apuntes TU Delft AE2203: AS-16 (grano con regresión dada) OFICIAL 2/2; tobera 12/15 con 3 `xfail` (errata del ej. 2); AS-16b (Saint-Robert, mezcla) sigue PARCIAL. UMD ENAE 483: AM-14 (etapas distintas) OFICIAL 13/13 y AM-14d (dimensionado y reparto óptimo) OFICIAL 18/18. Exámenes TU Delft AE1102 ene-2011/ene-2012: 29/33 coinciden (4 xfail, 1 no soportado); AM-07 y TV-07 pasan a OFICIAL; AM-13f y TV-25 nuevos OFICIAL. US76 tabla I (0-86 km): 88/90; AS-17 pasa a OFICIAL. EPSG GN 7-2: 21/23; TV-02 pasa a OFICIAL y TV-26 nuevo OFICIAL. UMN AEM 1905 (hoja resuelta de Barrowman): 8/8; AS-18 pasa a OFICIAL (`AEROSPACE_VALIDACION_OFICIAL_UMN_BARROWMAN.md`). TU Delft AE2104 diap. 10 Q1/Q4: 9/9 con la Q4d calculada por el motor (`comparar_eclipse`); TV-19 pasa de PARCIAL a OFICIAL (`AEROSPACE_VALIDACION_OFICIAL_TUDELFT_AE2104_ECLIPSE.md`). ASU MAE 462 L9 diap. 19 (lanzamiento a la eclíptica): AS-04b nuevo, OFICIAL, 3/4 y 1 xfail (`AEROSPACE_VALIDACION_OFICIAL_ASU_LANZAMIENTO.md`); AS-04 sigue PUBLICADA. RR Ap. 8 (diagrama completo de estación terrena, ITU APL APERR_001V01): UP-27 pasa de HUECO a ORACULO, sin ejemplo oficial (`tests/test_aero_antena_ap8.py`); A-03 queda sin HUECO.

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
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL).** 2026-12-07: `orbital/satcom_geometry.py` (`ae-satcom-geometry/2`) resuelve 9 ejercicios oficiales NPTEL de la semana 1 (relación de velocidades, altura GEO, e y a desde suma y diferencia de alturas (S1-P6, antes no soportado), deriva de la traza, arco de visibilidad, apogeo desde a y rp, El/Az/distancia a un GEO, Doppler en el horizonte, Δv de inyección GTO); 0 no soportados y 2 excluidos (`AEROSPACE_VALIDACION_OFICIAL_NPTEL.md`). Ángulos GEO contrastados con `orbital.ground.look_angles`.

- latitud/longitud;
- huella;
- elevación;
- acimut;
- distancia;
- ventana de visibilidad;
- duración;
- Doppler.

## A-03 Antenas y propagación
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL, 2026-12-07).** Lluvia (P.838-3 y P.618-14 §2.2.1.1) y atenuación específica por gases (P.676-13 Anexo 1 §1) centelleo (P.618-14 §2.4.1, θ ≥ 5°), nubes (P.840-9 §2-3) la combinación de la atenuación total (P.618-14 §2.5, componentes dados) la XPD por lluvia (§4.1) y la atenuación instantánea por gases en trayecto oblicuo (P.676-13 Anexo 2 §1.1/§2.1) el estadístico (§1.2/§2.3), el Weibull (§2.4) y el método por capas con refracción (Anexo 1 §2.2.1, P.835-6 media anual) implementados y validados contra el libro oficial de la UIT (`AEROSPACE_VALIDACION_OFICIAL_ITU.md`; 64 + 16 + 350 + 48 + 32 + 68 + 56 + 10 + 15 + 77 + 3 casos, más el escalado en frecuencia de §2.2.1.3.1 (19 + 400 + 400 valores); 8 filas de XPD fuera de dominio, Tabla 5 de P.838). Ganancia, apertura y espacio libre existen en `satcom` (F8-P5). Gases con ángulo aparente negativo (§2.2.2) y reciprocidad (§2.2.3) y las cinco atmósferas estacionales de P.835-6 implementados sin caso oficial (solo oráculos). Escalado de XPD (§4.3) implementado sin caso oficial. Centelleo a θ < 5°: profundo (§2.4.2) validado 54/54; poco profundo (§2.4.3) parcial (A2 y θ2 como datos; falta P.834). Diversidad de emplazamiento (§2.2.4.2, ganancia) validada 21/21 con la hoja «SD-Gain» y NPTEL S5-P1; probabilidad conjunta (§2.2.4.1) validada 12/12 con «SD-JP» (P0, d y CDF de cada emplazamiento como datos). Probabilidad de atenuación por lluvia no nula en trayecto oblicuo (§2.2.1.2) validada 8/8 con «PofA» (θ, P0 y L_S como datos). Altura de lluvia P.839-4 con el mapa digital de la UIT dentro del motor, validada 8/8 con «Rain_Height» (solo lat/lon como datos). Intensidad de lluvia P.837-7 Anexo 1 (pasos 4-8) validada con «Rp» (40 casos; MT_ii y T_ii como datos, sin mapas de P.837/P.1510). Mapas grandes de la UIT por descarga verificada a una caché local (no en el repositorio): P.1510-1 validada 15/15 con «Surf_temp» (evidencia local). P.837-7 desde lat/lon (MT_ii de sus mapas y T_ii de P.1510) validada con «Rp» 40/40; mapa R0,01 solo contra la cota de su Nota 1. P.1511-3 (altura del terreno y geoide EGM2008, bicúbica) validada 30/30 con «P.1511 TOPO» (evidencia local; bicúbica contrastada con P.1144-13 §2). «A_Rain» desde lat/lon (h_s, h_R y R0,01 por el motor; θ dato) validada 64/64 (R0,01 y A_p a 2E-5 por la bisección de la hoja). P.840-9 L(p) desde mapas: anual 32/32 a 1E-12; mensual 128 valores a 1E-7, no a 1E-12 (discrepancia documentada). P.453-14 N_wet anual desde mapas 8/8 a 1E-12. P.836-6 ρ y V (anual y mensual) desde mapas 320/320 a 1E-12. P.2145-0 (mapas climáticos de P, T, ρ, V y Weibull de V) desde mapas: caso 1 376/376, caso 2 94/94, caso 3 (4 meses) 1504/1504 a 1E-12 (evidencia local; los 8 meses restantes registrados y solo con comprobaciones internas). «Att_Tot» desde lat/lon (AG con P.2145 + P.676 Anexo 2 §2.2, AC con P.840, AR con la cadena de lluvia, AS con P.453; θ dato): 68 de 68 filas validadas (hs, AG, AS a 1E-12 en el bloque 1; AC, AR, AT a 1E-7 tras medir ≤ 3,3E-8; Ginebra AG/AS a 1E-9 por un θ redondeado en la hoja); las 4 con p < 0,01 % usan la ec. (48) por debajo de 0,01 %, como pide §2.5 (fuera de §2.5 sigue fallando cerrado). Envolvente de lóbulos laterales de estación terrena (S.580, solo D/λ ≥ 50 y 1°–20°) implementada **sin caso oficial** (texto de S.580 no contrastado). Ángulos de visión de P.1511-3 §3: las cadenas «A_Rain»/«Att_Tot» calculan θ desde la longitud del satélite con un GSO a 42 164,2 km (valor publicado, radio de Kepler redondeado; adoptado después de ajustarlo, así que no es prueba independiente de §3) y cuadran a 1E-12° en 64 + 68 filas. P.618-14 §8 (trayectos no GSO, un satélite) desde lat/lon: hoja «A_Rain (non-GSO)» 85 intervalos + totales; alcance y margen a 1E-12, P(A > margen) y total a 2E-4 (la Q de la hoja deja un residuo de 7,2E-4 dB en su propia condición; la del motor, 2E-48 dB); supuestos de §8 declarados (punto medio, Tierra esférica, margen por espacio libre). Diversidad de trayecto entre satélites no GSO (§8, satélite de mayor elevación) implementada **sin caso oficial**. P.1511-3 ecs. (3)-(4) **sin caso oficial** (ninguno publicado). Pendiente: patrón completo. Sin CI.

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
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL, 2026-12-07).** `satcom/link_problems.py` resuelve 32 ejercicios oficiales de NPTEL (noc17-ec14, semanas 3 a 8) de PIRE, G/T, C/N, margen, SFD, back-off, C/N0 total, reparto de potencia VSAT, acoplador, atenuación con diversidad, IMD, IP3 en cascada, SFDR, sincronización TDMA, búsqueda Doppler, TCP sobre satélite (arranque lento, RTO, caudal por ventana) y sesgo de reloj GPS (más S5-P1 en propagación: 33 en total); 8 excluidos con motivo (`AEROSPACE_VALIDACION_OFICIAL_NPTEL.md`). Criterio de opción múltiple (≤ 5 %), no tolerancia fina. Sin CI. Inventario de certificación propio desde 2026-12-10 (`AEROSPACE_CERTIFICACION_A04_A07.md`): 18 OFICIAL de 27 ítems A-04; puerta en NO CERTIFICADO.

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
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL, 2026-12-07).** Densidad de ruido, T con antena y alimentador, Friis de dos etapas y factor Y validados en ejercicios oficiales NPTEL (S3-P4, P5, P7, P8). Inventario propio (`AEROSPACE_CERTIFICACION_A04_A07.md`): 8 OFICIAL de 9 ítems A-05; puerta en NO CERTIFICADO (componente de cielo por absorción implementada con oráculo en 2026-12-10; resto de Ta pendiente: PARCIAL).

- temperatura de ruido;
- figura de ruido;
- Friis;
- cascadas;
- ruido de antena;
- contribuciones del receptor.

## A-06 Capa física
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL, 2026-12-07).** Ganancia de procesado CDMA y eficiencia de trama TDMA validadas en ejercicios NPTEL (S6-P2, P3, P5). No linealidad validada en NPTEL S7-P2 (productos de IMD), P4 (IP3 en cascada coherente/no coherente) y P9 (SFDR y back-off). BER, Shannon y Eb/N0 requerida existen en `comms`/`satcom` (F8-P4/P5) pero sin ejercicio oficial de capa física para satélite; ganancia de codificación implementada (`synthesis.coding_gain_db`) y validada solo con el tutorial de Langton «Link Budgets» (3/3 a 0,05 dB; no es examen ni norma); la curva BER del código entra como dato. Inventario propio (`AEROSPACE_CERTIFICACION_A04_A07.md`): 13 OFICIAL, 1 PUBLICADA de 20 ítems A-06; puerta en NO CERTIFICADO (Saleh AM/AM-AM/PM implementado con oráculo; ALOHA implementado como throughput con oráculo, retardo pendiente: PARCIAL).

- modulación;
- codificación;
- eficiencia espectral;
- Shannon;
- BER;
- ganancia de codificación;
- límites de enlace.

## A-07 Diagramas de enlace
**Estado: parcial con límite (2026-12-16; histórico: ESPECIFICADO/PARCIAL, 2026-12-07).** `satcom/link_diagram.py` (`ae-link-diagram/1`): cadena tipada de bloques (fuente/PIRE, alimentador, antena Tx, contorno, espacio libre, medio, antena Rx por ganancia o apertura, receptor) con orden validado (fallo cerrado), niveles bloque a bloque, C, N, C/N, C/N0, margen y SVG con `data-block-id` = id del modelo. Validado montando como diagrama dos ejercicios oficiales NPTEL (S3-P1 y S3-P6) y comprobando la correspondencia SVG↔modelo; mutaciones 5/5. `ae-link-diagram/2`: cadena receptora con alimentador ruidoso, LNA/LNB y receptor (Friis), y diagramas solo de ruido; S3-P5 y S3-P7 reproducidos como diagrama, mutaciones 6/6. `ae-link-diagram/3`: transpondedor transparente (subida → `transponder` → bajada): IBO = SFD − Φ (o IBO dado), OBO = relación·IBO, PIRE de bajada = PIRE_sat − OBO, C/N0 total por suma de inversos; receptor por G/T; `evaluate_bent_pipe` y `bent_pipe_svg`. NPTEL S4-P7 como diagrama da la opción aceptada (92,5 dBHz) y coincide con `link_problems.transponder_total_cn0_dbhz`; mutaciones 6/6 (λ²/4π solo por la segunda transcripción). Panel de diagrama construido como widget (sin integrar en navegación). Sin CI. Inventario propio (`AEROSPACE_CERTIFICACION_A04_A07.md`): 3 OFICIAL de 6 ítems A-07 (los mismos ejercicios NPTEL por el camino del diagrama, no casos nuevos); puerta en NO CERTIFICADO.

- transmisor;
- antena;
- canal;
- receptor;
- LNA;
- transpondedor;
- cadena de cálculo;
- correspondencia diagrama↔modelo.

**Síntesis (A-01…A-07), actualizada a la capa 288 (corrección 2026-12-16: decía 287; la auditoría documental de la capa 288 no cambió los conteos):** puertas en NO CERTIFICADO — A-01/A-02/A-03: 51 pendientes de 151 ítems (87 OFICIAL); A-04…A-07: 14 pendientes de 64 (44 OFICIAL). Sobre el inventario se construyeron 288 capas de motor y documentación **sin certificar (ORACULO)**, fuera de los ítems de las puertas: enlace avanzado (Marcum-Q/outage Rice, DOP GNSS, ACM DVB-S2X y DVB-S2 con tablas ETSI embebidas (capas 3/285), TWTA con memoria, FSOC, OFDM), órbita avanzada (fuerzas+RK4, Edelbaum/espiral, Clohessy-Wiltshire, Pc con STM, OD por rangos y multimedida, Walker, LVDT, actitud, EPS/térmica), SGP4 near-Earth y deep-space validados contra la implementación de referencia python-sgp4, equilibrio químico tipo CEA con biblioteca NASA-7 embebida (capa 283), estructuras y FEM (barra, viga, CST, Q4, hexaedros, Mindlin, térmica estacionaria y transitoria), fatiga espectral (rainflow/Miner), contorno bell y MoC planar+axisimétrico con diagnóstico de masa por streamlines (fuentes: tesis UPC de MoC y datos NOAA SWPC), y efeméride solar desde el producto diario oficial DSD de NOAA. Detalle y límites: `AEROSPACE_ESTADO_Y_LIMITACIONES.md` §10 (ampliaciones por capa, 1–288).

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
| Verificación independiente | ◐¹ | ✓ | ✓ | ✓ | ✓ |
| Incertidumbre/error | ✓ | ✓ | ✓ | ✓ | ✓ |
| Gráfica/diagrama | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ejercicio paramétrico | ✓ | ✓ | ✓ | ✓ | ✓ |
| Semilla reproducible | ✓ | ✓ | ✓ | ✓ | ✓ |
| Corrección de errores | ✓ | ✓ | ✓ | ✓ | ✓ |
| Historial de intentos | ◐² | ✓ | ✓ | ✓ | ✓ |
| Exportación de informe | ◐² | ✓ | ✓ | ✓ | ✓ |
| Accesibilidad | ✓ | ✓ | ✓ | ✓ | ✓ |

Notas de la columna MATH (auditoría del 2026-12-07; las demás columnas no se han revisado
aquí): ¹ cada operación sella con su propio segundo camino, pero en producción **no hay
verificadores externos registrados** (`contract.verificadores()` devuelve `()`) y hasta esa
fecha el certificador no comparaba valores. ² `mathlab_bridge` (banco D6 / maestría) existe y
tiene 4 pruebas, pero la interfaz de MathLab no lo usa; la única exportación de la interfaz es
la gráfica en PNG; no hay historial de intentos ni informe exportable en MathLab.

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
faltantes. Vive en `tests/test_mathlab_auditoria.py` (326 comprobaciones en su origen; 526 al 2026-12-07) y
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


---

# 11. PHYSICS_LAB — cobertura específica (incorporado 2026-12-11)

> **Actualización 2026-12-22** (`PHYSICS_LAB.md` §9.409–§9.418): 332 operaciones; validación externa de 249 casos coincidentes (§9.434), con 233 operaciones sin caso oficial (230 sin ningún caso externo); paso a paso y LaTeX revisados en su presentación. El estado global sigue **PARCIAL** y no hay certificación.

> Registro de pendientes y auditoría de trazabilidad (2026-12-16): [PHYSICS_PENDING_GAPS.md](PHYSICS_PENDING_GAPS.md) · [PHYSICS_TRACEABILITY_AUDIT.md](PHYSICS_TRACEABILITY_AUDIT.md). Documentos de auditoría; no certifican cobertura.

**Estado global: PARCIAL.** PhysicsLab tiene código de física general y electromagnetismo en `src/academic_core/domain/circuits/physics/`, UI en `src/academic_core/ui/physics_lab.py`, y una base importante de semiconductores/optoelectrónica dentro de CircuitsLab. La especificación normativa está en `PHYSICS_LAB.md`. Hasta esta incorporación, PhysicsLab no tenía sección propia en este catálogo maestro: eso era una laguna de gobierno de cobertura, no prueba de ausencia de código.

## 11.1 Inventario actual observado

| Familia | Evidencia en repositorio | Estado honesto |
|---|---|---|
| Mecánica clásica | Cinemática, dinámica, energía, sistemas de partículas, colisiones y sólido rígido | Base implementada; cobertura por subfamilia por reconciliar |
| Termodinámica y calor | Procesos, ciclos, entropía, conducción, convección y radiación | Base implementada; cobertura por régimen por reconciliar |
| Gravitación y fluidos | Órbitas, Hohmann, hidrostática y modelos Bernoulli/Poiseuille | Parcial |
| Electrostática y magnetismo | Coulomb, Gauss, conductores, dieléctricos, Biot-Savart, Ampère, Lorentz e inducción | Base amplia |
| Maxwell y ondas EM | Maxwell integral, corriente de desplazamiento, ondas CW/pulsadas, Poynting, incidencia, medios con pérdidas | Base amplia; no equivale a todos los problemas de propagación |
| Óptica | ABCD, Snell, interferencia, difracción, polarización | Base implementada; fotónica integrada pendiente |
| Física cuántica | Planck, fotoeléctrico/Compton, Schrödinger 1D y túnel | Parcial |
| Estado sólido/semiconductores | `fisica_semiconductores.py`, `semiconductores.py`, `dispositivos_ext.py`, `calc_dispositivos*.py` | Base importante, pero distribuida entre PhysicsLab y CircuitsLab |
| Optoelectrónica | `optoelectronica.py`: heterounión, LED, láser, PIN/APD, ruido, NEP, célula solar y FV | Motores y paneles existentes en Engineering/Circuits UI; integración con PhysicsLab pendiente |
| Ciencia general de materiales | No se identificó un catálogo completo de materiales/procesos/propiedades | Pendiente |
| Litografía y microfabricación | No se identificó motor de litografía, resist, OPC, overlay o secuencia FEOL/MOL/BEOL | Pendiente |
| Fibra y fotónica integrada | Guía tipo slab y bases de óptica/EM; no se identificó solver integral de fibra | Parcial / pendiente |
| Packaging avanzado | No se identificó un dominio completo de chiplets, 2.5D/3D, HBM, TSV e integración | Pendiente |


**Discrepancia de inventario UI/registro (revisión estática 2026-12-11):** `physics/calculadoras.py` contiene 198 entradas explícitas; `ui/physics_lab.py` enumera 53 nombres en 20 grupos; su docstring declara 189 operaciones «certificadas». No se deben tratar como métricas equivalentes. Falta reconciliar alias, rutas adicionales, tests y certificación requisito a requisito. La UI visible no enumera por sí sola el registro completo.

> **Actualización (rama `física`, 2026-12-11):** corregido — el docstring ya no dice «certificadas» (198 operaciones registradas), `BLOQUES_FISICA` es una partición exacta de las 198 operaciones en 21 grupos y la reconciliación automática registro↔UI quedó fijada por `test_bloques_fisica_cubren_exactamente_el_registro` en `tests/test_fisica_latex_visor.py`.

## 11.2 Reconciliación obligatoria con CircuitsLab C-09

La matriz `CIRCUITS_MATRIX.md` contiene CI-DEV-01 a CI-DEV-41 y el catálogo C-09 continúa en PARCIAL. Sus enlaces a símbolos y pruebas no significan que todas las familias tengan oráculo independiente evaluado. Se debe conservar la propiedad del código:
- PhysicsLab: física microscópica, materiales, bandas, transporte, procesos y fotónica física.
- CircuitsLab: modelos terminales, punto de operación, análisis de circuito, SPICE, pequeña señal y redes.
- Compartidos: parámetros de materiales, constantes y ecuaciones constitutivas; una única fuente de verdad.

F8-H/I/J/K certifican los alcances explícitos de sus gates. No certifican por herencia extensiones posteriores, modelos compactos no incluidos, toda la matriz CI-DEV ni todos los regímenes de temperatura/frecuencia.

## 11.3 Mapa de requisitos de PhysicsLab

| ID / familia | Qué debe cubrir | Estado inicial |
|---|---|---|
| PHY-MEC | Cinemática, estática, dinámica, energía, rotación, colisiones y gravitación | PARCIAL-CÓDIGO |
| PHY-EM | Electrostática, magnetismo, inducción, Maxwell, medios y ondas | PARCIAL-CÓDIGO |
| PHY-TER | Termodinámica, ciclos y transferencia de calor | PARCIAL-CÓDIGO |
| PHY-WAV | Oscilaciones, ondas mecánicas y acústica | PARCIAL-CÓDIGO |
| PHY-OPT | Óptica geométrica, ondulatoria, polarización y guías | PARCIAL-CÓDIGO |
| PHY-QNT | Cuántica, atómica, nuclear, partículas y relatividad | PARCIAL-CÓDIGO |
| PHY-MAT | Materiales, estructura, defectos, fases, propiedades y caracterización | PARCIAL-CÓDIGO / PENDIENTE por subfamilia |
| PHY-SEM | Bandas, Eg, portadores, transporte, heteroestructuras y no equilibrio | PARCIAL-CÓDIGO |
| PHY-DEV | Física de dispositivos semiconductores | PARCIAL-CÓDIGO; propiedad circuital en C-09 |
| PHY-FAB | Fabricación de obleas, litografía DUV/EUV, deposición, grabado, implantación y CMP | PENDIENTE |
| PHY-PHO | Fotónica, fibra, guías, moduladores y fotónica integrada | PARCIAL-CÓDIGO / PENDIENTE por subfamilia |
| PHY-PKG | Packaging 2.5D/3D, chiplets, HBM, TSV, RDL, hybrid bonding, SI/PI y térmica | PENDIENTE |
| PHY-MET | Metrología de proceso, CD/overlay, inspección, SPC y yield | PENDIENTE |
| PHY-VIS | Visualización científica ligada a resultados y parámetros | PARCIAL-CÓDIGO |
| PHY-INT | Navegación UI, materiales compartidos y contratos con otros laboratorios | PENDIENTE |

## 11.4 Reglas de certificación

- Una calculadora aislada no certifica una disciplina.
- El estado ENLAZADO de `CIRCUITS_MATRIX.md` no sustituye evaluación de oráculo, cobertura de casos límite ni revisión del régimen físico.
- Los gates F8-H/I/J/K conservan su alcance original; las extensiones posteriores requieren evidencias y gates propios.
- La presencia de un modelo en CircuitsLab no prueba que sea accesible desde PhysicsLab.
- La existencia de una visualización SVG no certifica una escena científica interactiva ni su validez física.
- No se exige práctica presencial, fabricación real, instrumentación ni sala limpia. Se exige teoría, cálculo, simulación y visualización reproducible.
- El catálogo de materiales debe tener procedencia, versión, composición, fase, temperatura, incertidumbre y dominio de validez.

## 11.5 Próximas acciones

1. Reconciliar cada operación de `physics/calculadoras.py` con un PHY-* y con su test/oráculo.
2. Enlazar CI-DEV-01..41 con PHY-SEM/PHY-DEV y conservar los límites de CircuitsLab.
3. Separar visualmente teoría física de análisis circuital sin duplicar motores.
4. Crear el catálogo compartido de materiales y parámetros.
5. Añadir cobertura teórica de ciencia de materiales, fabricación/litografía, fotónica integrada y packaging avanzado.
6. Añadir modelos teóricos y visualizaciones, con fidelidad y limitaciones declaradas.

---

# PHYSICS_LAB (2026-12-22)

Estado global: **TESTADO** en el alcance de sus ejemplos; **no CERTIFICADO** (falta CI de este cambio,
la mayoría de operaciones no tienen caso con solución oficial y cada comprobación cubre la magnitud
principal, no todas las salidas). Columnas: «ejemplo verificado» = el sello de la muestra canónica sale
«verificado»; «caso oficial» = operaciones del bloque con algún caso de `physics/validacion_externa.py`
(incluye oráculos analíticos y referencias experimentales, no solo exámenes).

| Bloque | Operaciones | Fórmulas | Ejemplo verificado | Ejemplo solo numérico | Con caso de validación |
|---|---|---|---|---|---|
| 01 · Cinemática 1D/3D y Relativa | 11 | 31 | 11 | 0 | 4 |
| 02 · Dinámica de Newton y Rozamiento | 14 | 30 | 14 | 0 | 2 |
| 03 · Trabajo, Energía y Conservación | 9 | 22 | 9 | 0 | 2 |
| 04 · Sistemas de Partículas y Colisiones | 11 | 21 | 11 | 0 | 1 |
| 05 · Rotación y Sólido Rígido | 16 | 34 | 16 | 0 | 1 |
| 06 · Oscilaciones y Ondas Mecánicas | 12 | 28 | 12 | 0 | 1 |
| 07 · Acústica y Efecto Doppler | 5 | 9 | 5 | 0 | 2 |
| 08 · Termodinámica y Transferencia de Calor | 31 | 73 | 31 | 0 | 6 |
| 09 · Gravitación, Órbitas y Mecánica de Fluidos | 18 | 42 | 17 | 1 | 3 |
| 10 · Electrostática y Potencial | 11 | 24 | 11 | 0 | 4 |
| 11 · Conductores, Capacidad y Dieléctricos | 12 | 30 | 12 | 0 | 3 |
| 12 · Corriente Continua y Conducción | 9 | 25 | 9 | 0 | 2 |
| 13 · Magnetostática y Fuentes de Campo | 16 | 33 | 16 | 0 | 2 |
| 14 · Inducción Electromagnética y Energía | 11 | 32 | 11 | 0 | 2 |
| 15 · Maxwell, Ondas EM y Fotónica | 36 | 91 | 36 | 0 | 6 |
| 16 · Óptica Geométrica y Matricial ABCD | 20 | 42 | 19 | 1 | 1 |
| 17 · Óptica Ondulatoria y Polarización | 5 | 14 | 5 | 0 | 3 |
| 18 · Física Cuántica y Semiconductores | 59 | 123 | 59 | 0 | 2 |
| 19 · Problemas Canónicos de Exámenes UPC | 7 | 18 | 7 | 0 | 0 |
| 20 · Incidencia, Contornos, Guías y Medios con Pérdidas | 12 | 30 | 12 | 0 | 3 |
| 21 · Metrología Experimental y Errores | 7 | 18 | 7 | 0 | 1 |
| **Total** | **332** | **770** | **330** | **2** | **51** |

Las fórmulas son texto de referencia escrito a partir del código: KaTeX las compila todas, pero no hay una
prueba automática que compare cada fórmula con lo que calcula el motor.
