# Plan de Implementación Integral de MathLab

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar y certificar todas las capacidades pendientes de MathLab, incluyendo la certificación completa de Cálculo Vectorial (M-06) con la fuente de Pau Martín (2022), el cierre de fronteras del motor simbólico/algorítmico, la incorporación de todos los temas excluidos de la v2 (Decisión D11 / §17) y la integración con la plataforma académica y UX, excluyendo las fronteras que son competencia exclusiva de SIGNALS_LAB y CIRCUITS_LAB (§16).

**Architecture:** El motor se estructura en capas de dominio puras (`domain/engineering/mathlab/`), completamente desacopladas de la interfaz de usuario (PySide6/Qt), respetando el contrato de la función `calcular()`, el registro central en `calculators.py`, el principio de verificación por segundo camino independiente con sellos honestos (`verificado`, `solo_numerico`, `discrepa`), trazabilidad didáctica con reglas y porqués, y determinismo estricto sin dependencias dinámicas como `eval` o `exec`.

**Tech Stack:** Python 3.12+, `fractions.Fraction`, `decimal.Decimal`, `math`, biblioteca simbólica interna (`mvexpr`), NumPy/SciPy/SymPy/mpmath (exclusivamente como oráculos de verificación independientes en pruebas o segundo camino no vinculante), PySide6 (solo en capa UI).

**Spec:** `docs/labs/MATH_LAB.md`, `docs/labs/COVERAGE_CATALOG.md`, `docs/gates/GATE-MATH-LAB-CERTIFICATION.md` y notas de curso *Càlcul Vectorial* (Pau Martín, ETSETB, 2022).

## Global Constraints

- **Determinismo estricto**: La misma entrada con la misma configuración debe producir siempre la misma respuesta exacta, traza y sello.
- **Sin cajas negras**: Cada paso debe detallar la regla aplicada, la subexpresión involucrada y la justificación pedagógica («por qué este método»).
- **Doble camino obligatorio**: Todo cálculo debe ser validado por un segundo método independiente (evaluación numérica, derivación de primitiva, sustitución en ecuación, teorema dual, etc.).
- **Desacoplamiento UI**: Ningún módulo de cálculo en `domain/` puede importar Qt o PySide6.
- **Preservación de regresiones**: Las 88 calculadoras registradas y los tests existentes no pueden modificar sus resultados ni romper CI.
- **Exclusión declarada**: Quedan fuera las capacidades de sistemas y circuitos asignadas formalmente a `SIGNALS_LAB` (clasificación LTI exhaustiva, filtros FIR/IIR interactivos, STFT/Welch) y a `CIRCUITS_LAB` (conmutación analógica con múltiples interruptores, MNA no lineal con semiconductores).

---

## Estructura de Ficheros Afectados

### Modificados
- `src/academic_core/domain/engineering/mathlab/calculators.py`: Registro de nuevas operaciones y despacho en el contrato §5.9.
- `src/academic_core/domain/engineering/mathlab/rn.py`: Topología y álgebra de conjuntos no lineales (M-06.00b).
- `src/academic_core/domain/engineering/mathlab/diferencial.py`: Diferenciabilidad analítica en $\mathbb{R}^n$ ($n > 2$) y tangentes.
- `src/academic_core/domain/engineering/mathlab/varias.py`: Rango de matriz jacobiana con múltiples ligaduras en Lagrange.
- `src/academic_core/domain/engineering/mathlab/vectorial.py`: Teorema de Green con fronteras compuestas y agujeros.
- `src/academic_core/domain/engineering/mathlab/teoremas_calculo.py`: Trazas pedagógicas de las demostraciones del Cap. 9 (M-06.24).
- `src/academic_core/domain/engineering/mathlab/racional.py` y `algebraico.py`: Extensiones cuadráticas múltiples y cuárticos fuera de clase.
- `src/academic_core/domain/engineering/mathlab/taylor_lagrange.py`: Acotación analítica en composiciones de Taylor.
- `src/academic_core/domain/engineering/mathlab/aprende.py`: Grafos de computación y capas de Deep Learning matemático.
- `src/academic_core/domain/engineering/mathlab/ejercicios.py`: Conexión de respuestas evaluadas con el modelo de maestría.
- `docs/labs/COVERAGE_CATALOG.md`: Actualización del estado de M-06 de PARCIAL a CERTIFICADO y documentación de nuevos módulos.
- `tests/test_mathlab_m06_vectorial.py`: Incorporación de referencias de página exacta del texto de Pau Martín y nuevos tests.

### Nuevos
- `src/academic_core/domain/engineering/mathlab/compleja.py`: Variable compleja general (Laurent, residuos, integrales de contorno).
- `src/academic_core/domain/engineering/mathlab/edp.py`: EDPs en 2D/3D (Laplace, Poisson, calor 2D, ondas 2D).
- `src/academic_core/domain/engineering/mathlab/especiales.py`: Funciones de Bessel, polinomios de Legendre y armónicos esféricos.
- `src/academic_core/domain/engineering/mathlab/redes_gestion.py`: Algoritmos CPM, PERT, holguras y EVM.
- `src/academic_core/domain/engineering/mathlab/ieee754.py`: Simulador a nivel de bits de punto flotante IEEE 754 y redondeos.
- `src/academic_core/domain/engineering/mathlab/matlab_compat.py`: Lexer, parser y transpilador de sintaxis básica de MATLAB/Octave.
- `src/academic_core/domain/engineering/mathlab/robotica_control.py`: Cinemática de robot diferencial, PID discreto y Kalman 1D.
- `src/academic_core/domain/engineering/mathlab/cristalografia_fiabilidad.py`: Índices de Miller, Bragg y fiabilidad serie-paralelo.
- Tests correspondientes en `tests/test_mathlab_*.py`.

---

## Fase 1: Certificación Completa de M-06 (Càlcul Vectorial)

### Task 1.1: Indexación y Batería de Tests Dorados con Referencia de Página
**Files:**
- Modify: `tests/test_mathlab_m06_vectorial.py`
- Reference: Notas de Pau Martín (2022) pp. 22–101

**Interfaces:**
- Consumes: Módulos `rn`, `diferencial`, `varias`, `multiple`, `vectorial`.
- Produces: Batería completa de regresión con decoradores docstring citando página y ejemplo exacto de la ETSETB.

- [ ] **Step 1: Escribir tests para límites y continuidades canónicas de las notas**
  - Exemple Prop 2.5 (p. 22): $\lim_{(x,y)\to(0,0)} \frac{x^2 y}{x^2+y^2} = 0$.
  - Exercici 2.1 (p. 23): $\lim_{(x,y)\to(0,0)} \frac{x^3+3xy^2}{x^2+y^2} = 0$.
  - Exemple 2.2 (p. 24): $f(x,y) = \frac{xy}{x^2+y^2}$, direccionals $1/2$ y $-1/2 \implies \nexists$.
  - Exercici 2.2 (p. 24): $f(x,y) = \frac{x^2 y}{x^4+y^2}$, direccionals 0 pero sobre $y=t^2$ da $1/2 \implies \nexists$.
- [ ] **Step 2: Escribir tests para aplicaciones geométricas y curvas de nivel**
  - Exemple 3.7 (pp. 40–42): $x^2+xy+y^2=1$, tangentes verticales en $(\pm 2/\sqrt{3}, \mp 1/\sqrt{3})$.
  - Exemple 4.3 (pp. 45–46): Curva en esfera $\gamma(t) = (\cos^2 t, \sin t\cos t, \sin t)$, vector tangente $(0,1,1)$ en $(1,0,0)$.
  - Exemple 4.5 (p. 51): Tangente a $x^4+y^4-xy=0$ en $(\sqrt{2}/2, \sqrt{2}/2)$ es $x+y-\sqrt{2}=0$.
  - Exemple 4.7 (pp. 56–57): Intersección esfera $x^2+y^2+z^2=1$ y plano $x+y+z=0$, plano normal pasando por el origen.
- [ ] **Step 3: Escribir tests para optimización con Weierstrass en semicírculo**
  - Exemples 5.3 & 5.4 (pp. 67–68): Extremos de $f(x,y)=xy$ en $K = \{x^2+y^2 \le 1, y \ge 0\}$. Máx absoluto $1/2$ en $(\sqrt{2}/2, \sqrt{2}/2)$, mín absoluto $-1/2$ en $(-\sqrt{2}/2, \sqrt{2}/2)$, borde $y=0$ con valor $0$.
- [ ] **Step 4: Ejecutar tests y comprobar que pasan contra el motor actual**
  - `pytest tests/test_mathlab_m06_vectorial.py`

### Task 1.2: M-06.00b — Álgebra y Topología de Preimágenes no lineales en $\mathbb{R}^n$
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/rn.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_m06_vectorial.py`
- Reference: Notas pp. 26–27 (Proposicions 2.15 i 2.16)

**Interfaces:**
- Produces: `RN.clasifica_preimagen(expr_texto: str, intervalo: str, variables: list[str]) -> ClasificacionTopologica`

- [ ] **Step 1: Escribir test fallando para preimágenes de funciones continuas**
  - Exemple 2.3 (p. 26): $A = \{(x,y) \in \mathbb{R}^2 \mid x e^y - y e^x > 1\} = f^{-1}((1, \infty)) \implies$ abierto.
  - Exercici 2.3 (p. 26): $B = \{x\cos(y+z)>2, xyz<0\}$ abierto en $\mathbb{R}^3$.
  - Exemple 2.4 (p. 27): $\tilde{A} = \{x e^y - y e^x \ge 1\} = f^{-1}([1, \infty)) \implies$ cerrado.
- [ ] **Step 2: Implementar análisis de preimagen en `rn.py`**
  - Detectar si la función es continua en su dominio (composición/suma/producto de elementales continuas).
  - Evaluar la topología del intervalo objetivo $I \subset \mathbb{R}$ (abierto, cerrado, acotado).
  - Aplicar Proposición 2.15 ($f$ continua en abierto $U \implies f^{-1}(V)$ abierto) o 2.16 ($f$ continua en cerrado $U \implies f^{-1}(V)$ cerrado).
- [ ] **Step 3: Registrar cálculo en `calculators.py` bajo operación `rn`**
  - `calc("rn", {"calculo": "preimagen", "expr": "x*exp(y)-y*exp(x)", "condicion": "> 1"})`
- [ ] **Step 4: Verificar ejecución de tests**
  - `pytest tests/test_mathlab_m06_vectorial.py -k preimagen`

### Task 1.3: Regularidad de Rango con Múltiples Ligaduras en Lagrange
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/varias.py`
- Test: `tests/test_mathlab_m06_vectorial.py`
- Reference: Notas p. 65 (Teorema 5.17) y pp. 113–114 (Lema 9.3)

**Interfaces:**
- Consumes: `MV.lagrange(f, ligaduras, vars, trace)`
- Produces: Comprobación estricta de que $\text{rang}(Dg(x_0)) = m$. Si el rango cae, el punto se etiqueta como «candidato singular de la ligadura».

- [ ] **Step 1: Escribir test fallando con dos ligaduras donde la jacobiana pierde rango**
  - Ligaduras: $g_1 = x^2+y^2+z^2-1 = 0$, $g_2 = x^2+y^2-z = 0$. Comprobar que en puntos tangentes $\nabla g_1 \wedge \nabla g_2 = 0$ se emite aviso de no regularidad.
- [ ] **Step 2: Implementar chequeo de rango matricial en `varias.py:lagrange`**
  - Calcular matriz jacobiana $J_{m \times n}$ con las filas $\nabla g_i$.
  - En cada punto crítico candidato, evaluar numéricamente y simbólicamente los menores de orden $m$.
  - Si todos los menores de orden $m$ se anulan, marcar el punto en la lista `puntos_no_regulares` con el mensaje explícito: `«rg(Dg) < m: ligadura no regular, hipótesis de Lagrange no aplicable»`.
- [ ] **Step 3: Comprobar que no rompe los tests existentes de Lagrange**
  - `pytest tests/test_mathlab_m06_vectorial.py -k lagrange`

### Task 1.4: Diferenciabilidad por Definición en $\mathbb{R}^n$ ($n > 2$)
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/diferencial.py`
- Test: `tests/test_mathlab_m06_vectorial.py`
- Reference: Notas pp. 29–32 (Definició 3.2, Proposició 3.9)

**Interfaces:**
- Produces: `DF.diferenciable(expr, vars, punto, valor) -> ResultadoDiferenciabilidad` para cualquier $n \ge 2$.

- [ ] **Step 1: Escribir test fallando para $\mathbb{R}^3$ con función diferenciable y no diferenciable**
  - Diferenciable: $f(x,y,z) = x^2+y^2+z^2$ en $(0,0,0)$ y $f(x,y,z) = (x^2+y^2+z^2) \sin(1/\sqrt{x^2+y^2+z^2})$ extendida con $0$.
  - No diferenciable: $f(x,y,z) = \frac{xyz}{x^2+y^2+z^2}$ extendida con $0$.
- [ ] **Step 2: Implementar en `diferencial.py` la cota del residuo en esféricas / hiper-esféricas**
  - Si $f$ es $C^1$ en entorno del punto $\implies$ retorna `diferenciable=True` (Corol·lari 3.16, p. 35).
  - En singularidades de derivadas: sustitución $x = p + r \cdot u$ con $\|u\|=1$. Analizar el cociente $\frac{f(p+ru) - f(p) - Df(p)\cdot (ru)}{r}$.
  - Si el cociente depende de $u$ en $r \to 0^+ \implies$ `diferenciable=False`.
  - Si se acota uniformemente por $M r^\alpha$ ($\alpha > 0$) $\implies$ `diferenciable=True`.
- [ ] **Step 3: Verificar con la suite de pruebas**
  - `pytest tests/test_mathlab_m06_vectorial.py -k diferenciable`

### Task 1.5: Teorema de Green con Fronteras Compuestas / Agujeros
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/vectorial.py`
- Test: `tests/test_mathlab_m06_vectorial.py`
- Reference: Notas pp. 94–96 (Teorema 8.7, Exemple 8.1)

**Interfaces:**
- Consumes: `VE.green(campo, region, sistema, curvas_frontera)`
- Produces: `ResultadoGreen` con suma orientada $\int_{\partial U} = \sum_{j=1}^k \int_{\gamma_j} f\cdot dl$ verificando coincidencia con $\iint_U (\frac{\partial Q}{\partial x} - \frac{\partial P}{\partial y})\,dx\,dy$.

- [ ] **Step 1: Escribir test fallando para dominio anular con dos curvas**
  - Dominio $1 \le r \le 2$ con $\gamma_{\text{ext}} = (2\cos t, 2\sin t)$ antihorario y $\gamma_{\text{int}} = (\cos t, -\sin t)$ horario.
  - Campo no singular: $P = -y^3, Q = x^3$.
  - Campo vórtice: $P = -y/(x^2+y^2), Q = x/(x^2+y^2)$, donde $\iint_U 0 = 0$ y $\int_{\gamma_{\text{ext}}} 2\pi - \int_{\gamma_{\text{int}}} 2\pi = 0$.
- [ ] **Step 2: Permitir lista de curvas en `vectorial.py:green`**
  - Si `curvas` es una lista de diccionarios de curva: evaluar la circulación de cada una respetando su signo/orientación.
  - Sumar los aportes de frontera y comparar con la integral doble sobre el recinto perforado.
- [ ] **Step 3: Ejecutar pruebas y confirmar resolución**
  - `pytest tests/test_mathlab_m06_vectorial.py -k green`

### Task 1.6: M-06.24 — Trazabilidad de Demostraciones del Cap. 9
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/teoremas_calculo.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Modify: `docs/labs/COVERAGE_CATALOG.md`
- Test: `tests/test_mathlab_teoremas_calculo.py`
- Reference: Notas pp. 103–114 (Capítol 9)

**Interfaces:**
- Produces: `calc("teorema", {"calculo": "demostracion", "teorema": "..."})` devolviendo la traza axiomática estructurada con cada lema intermedio.

- [ ] **Step 1: Escribir test para las 6 demostraciones del apéndice**
  - `prop_3_15` (C1 a diferenciable), `schwarz`, `funcion_inversa`, `funcion_implicita`, `prop_5_15_hessiana`, `lagrange_teorema_5_17`.
- [ ] **Step 2: Implementar generador de pasos formales en `teoremas_calculo.py`**
  - Registrar los pasos canónicos de Pau Martín (descomposición en segmentos con Barrow, función auxiliar $g(h)$ de Schwarz, Lema del punto fijo de Banach en $B_r(0)$, menor no nulo de $Dg(x_0)$).
- [ ] **Step 3: Actualizar `COVERAGE_CATALOG.md` cambiando M-06 a CERTIFICADO**
- [ ] **Step 4: Ejecutar suite de teoremas y certificar**
  - `pytest tests/test_mathlab_teoremas_calculo.py`

---

## Fase 2: Fronteras Simbólicas y de Precisión del Motor Central

### Task 2.1: Primitivas Cuárticas con $\sqrt{c}$ Irracional y Denominadores No Mónicos
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/racional.py`
- Modify: `src/academic_core/domain/engineering/mathlab/algebraico.py`
- Modify: `tests/test_mathlab_huecos_documentados.py`

**Interfaces:**
- Consumes: Denominadores de tipo $u^4 + a u^2 + c$ con $c > 0$, $a < 2\sqrt{c}$, $\sqrt{c} \notin \mathbb{Q}$ y coeficientes líderes $A u^4 + B$.
- Produces: Factorización exacta en $\mathbb{Q}(\sqrt{c}, \sqrt{2\sqrt{c}-a})$ y descomposición en fracciones simples sin fallar.

- [ ] **Step 1: Escribir tests para cuárticos actualmente en `CUARTICO_FUERA_DE_CLASE`**
  - $\int \frac{1}{u^4+2}\,du$ ($c=2, \sqrt{2}$ irracional).
  - $\int \frac{1}{3u^4+2}\,du$ (no mónico).
- [ ] **Step 2: Extender `racional.py` para normalizar mónico y absorber factores escalares**
  - Dividir numerador y denominador por el coeficiente principal $A$.
- [ ] **Step 3: Integrar torre cuadrática recursiva de `algebraico.py` en la partición biquadrática**
  - Representar $q = \sqrt{c}$ como elemento algebraico exacto de segundo grado y $p = \sqrt{2q-a}$.
  - Resolver el sistema lineal de coeficientes en la extensión de Galois correspondiente.
- [ ] **Step 4: Mover casos resueltos de `CUARTICO_FUERA_DE_CLASE` a `CUARTICO_BIQUADRATICO_CERRADAS` en el test**
  - `pytest tests/test_mathlab_huecos_documentados.py`

### Task 2.2: Potencias de Bicuadráticos y Denominadores Cuárticos Densos
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/racional.py`
- Modify: `src/academic_core/domain/engineering/mathlab/integracion.py`
- Test: `tests/test_mathlab_huecos_documentados.py`

- [ ] **Step 1: Escribir test para $\int \frac{1}{(u^4+1)^2}\,du$ y $\int \frac{u^2}{(u^4+1)^2}\,du$**
- [ ] **Step 2: Implementar reducción de Hermite-Ostrogradski para bicuadráticos repetidos**
  - $\int \frac{P(u)}{Q(u)^2}\,du = \frac{A(u)}{Q(u)} + \int \frac{B(u)}{Q(u)}\,du$.
  - Calcular $A(u)$ y $B(u)$ por coeficientes indeterminados resolviendo el sistema sobre $\mathbb{Q}$.
- [ ] **Step 3: Verificar que el resultado de texto no exceda `MAX_TEXT`**
- [ ] **Step 4: Comprobar con pytest**
  - `pytest tests/test_mathlab_huecos_documentados.py -k potencia`

### Task 2.3: Descomposición de Polinomios de Grado $\ge 5$ y Aislamiento de Raíces
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/galois.py`
- Modify: `src/academic_core/domain/engineering/mathlab/quintica.py`
- Modify: `src/academic_core/domain/engineering/mathlab/mvexpr.py`
- Test: `tests/test_mathlab_tres_fronteras.py`

- [ ] **Step 1: Escribir test para quínticas y séxticas irreducibles**
  - Contrastar cuándo el motor emite la solución exacta por radicales (si el grupo de Galois es resoluble, ej. cíclico $C_5$, diedral $D_5$ o Frobenius $F_{20}$) vs. cuándo recurre a `RootSum` o intervalos aislantes de Sturm.
- [ ] **Step 2: Generalizar `galois.py` para análisis de resolventes séxticas de Cayley**
- [ ] **Step 3: Incorporar en `mvexpr.RootSum` el soporte para polinomios de grado arbitrario**
  - Evaluación numérica de alta precisión mediante discos de Gershgorin y refinamiento de Durand-Kerner / Aberth-Ehrlich.
- [ ] **Step 4: Verificar suite de álgebra y quínticas**
  - `pytest tests/test_mathlab_quintica_stirling_tir.py`

### Task 2.4: Acotación Analítica de Error en Series de Taylor Compuestas
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/taylor_lagrange.py`
- Modify: `src/academic_core/domain/engineering/mathlab/series.py`
- Test: `tests/test_mathlab_auditoria_2026_10_12.py`

- [ ] **Step 1: Escribir test para cotas en productos y composiciones**
  - $f(x) = x^2 e^x$, $g(x) = e^x + 1$, $h(x) = \sin(x^2)$.
- [ ] **Step 2: Implementar álgebra de cotas de Lagrange**
  - En lugar de ignorar la cota, aplicar la regla de Leibniz para la derivada $n$-ésima de un producto: $\max |(uv)^{(n)}| \le \sum \binom{n}{k} M_u^{(k)} M_v^{(n-k)}$.
  - Para composición $f(g(x))$, usar la fórmula de Faà di Bruno acotando sobre el rango de $g$ en el intervalo de interés.
- [ ] **Step 3: Ejecutar pruebas de Taylor**
  - `pytest tests/test_mathlab_auditoria_2026_10_12.py -k taylor`

---

## Fase 3: Temas Excluidos en v2 (Decisión D11 / §17) — Nuevos Módulos

### Task 3.1: Variable Compleja Analítica (Residuos, Laurent e Integrales de Contorno)
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/compleja.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_compleja.py`

**Interfaces:**
- Produces:
  - `residuo(expr, var, polo, orden) -> Resultado`
  - `serie_laurent(expr, var, centro, orden_neg, orden_pos) -> Resultado`
  - `integral_contorno(expr, var, curva_cerrada) -> Resultado` (aplica Teorema de los Residuos $2\pi i \sum \text{Res}$).

- [ ] **Step 1: Escribir tests de residuos y contornos clásicos**
  - Residuo en polos simples: $f(z) = \frac{1}{z^2+1}$ en $z = i \implies -i/2$.
  - Polo múltiple: $f(z) = \frac{e^z}{(z-1)^3}$ en $z=1 \implies e/2$.
  - Integral de contorno sobre círculo $|z|=2$ de $\frac{1}{z^2+1} \implies 0$ (dos polos interiores con suma de residuos 0) y $\frac{e^z}{z-1} \implies 2\pi i e$.
- [ ] **Step 2: Implementar cálculo de orden de polo y residuo en `compleja.py`**
  - Polos simples: $\lim_{z \to z_0} (z-z_0) f(z)$ o $P(z_0)/Q'(z_0)$.
  - Polos múltiples: $\frac{1}{(m-1)!} \lim_{z \to z_0} \frac{d^{m-1}}{dz^{m-1}} [(z-z_0)^m f(z)]$.
- [ ] **Step 3: Implementar cálculo de series de Laurent por sustitución de Taylor**
- [ ] **Step 4: Implementar `integral_contorno` evaluando qué polos caen dentro de la curva cerrada**
  - Usar algoritmo del número de bobinado (*winding number*) para curvas poligonales o círculos.
- [ ] **Step 5: Registrar operaciones `residuo`, `laurent`, `integral_contorno` en `calculators.py`**
- [ ] **Step 6: Ejecutar suite de variable compleja**
  - `pytest tests/test_mathlab_compleja.py`

### Task 3.2: Ecuaciones en Derivadas Parciales (EDP) en 2D y 3D
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/edp.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_edp.py`

**Interfaces:**
- Produces:
  - `laplace_2d(dominio, condiciones_frontera) -> Resultado` (rectángulo $[0, a] \times [0, b]$ y disco $r \le R$).
  - `poisson_2d(f_fuente, dominio, condiciones_frontera) -> Resultado`.
  - `calor_2d(u0, difusividad, dominio, condiciones_frontera) -> Resultado`.
  - `ondas_2d(u0, v0, c, dominio, condiciones_frontera) -> Resultado`.

- [ ] **Step 1: Escribir tests con soluciones exactas por series de Fourier dobles**
  - Laplace en rectángulo con $u(x, b) = f(x)$ y bordes restantes a 0: $u(x,y) = \sum A_n \sin(\frac{n\pi x}{a}) \sinh(\frac{n\pi y}{a})$.
  - Membrana rectangular vibrante: $u_{tt} = c^2 (u_{xx} + u_{yy})$.
- [ ] **Step 2: Implementar el método de separación de variables en `edp.py`**
  - Identificar valores propios y funciones propias del operador Laplaciano espacial en la geometría rectangular y circular.
  - Calcular los coeficientes de Fourier mediante integrales definidas analíticas usando `multiple.py`.
- [ ] **Step 3: Implementar verificación sustituyendo la serie truncada en la EDP original**
- [ ] **Step 4: Registrar operación `edp` en `calculators.py`**
- [ ] **Step 5: Verificar con pytest**
  - `pytest tests/test_mathlab_edp.py`

### Task 3.3: Separación de Variables en Curvilíneas y Funciones Especiales Analíticas
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/especiales.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_especiales.py`

**Interfaces:**
- Produces:
  - `bessel_j(n, x)`, `bessel_y(n, x)` con relaciones de recurrencia exactas y ceros conocidos.
  - `legendre_p(n, x)`, `legendre_asociado(n, m, x)` mediante fórmula de Rodrigues.
  - `armonico_esferico(l, m, theta, phi) -> Expr`.

- [ ] **Step 1: Escribir tests para polinomios de Legendre y armónicos esféricos**
  - $P_0(x)=1$, $P_1(x)=x$, $P_2(x)=\frac{1}{2}(3x^2-1)$.
  - Ortogonalidad $\int_{-1}^1 P_n(x) P_m(x)\,dx = \frac{2}{2n+1} \delta_{nm}$.
  - Armónicos esféricos $Y_0^0$, $Y_1^0$, $Y_1^{\pm 1}$ y comprobación de $\nabla^2 Y_l^m = -l(l+1) Y_l^m$.
- [ ] **Step 2: Implementar en `especiales.py` el generador simbólico**
  - Usar la fórmula de Rodrigues: $P_n(x) = \frac{1}{2^n n!} \frac{d^n}{dx^n} (x^2-1)^n$.
  - Armónicos esféricos normalizados con factores de fase de Condon-Shortley.
- [ ] **Step 3: Registrar en `calculators.py` bajo operaciones `especiales` y `armonicos`**
- [ ] **Step 4: Ejecutar tests**
  - `pytest tests/test_mathlab_especiales.py`

### Task 3.4: Optimización de Redes y Gestión de Proyectos (CPM, PERT y EVM)
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/redes_gestion.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_redes_gestion.py`

**Interfaces:**
- Produces:
  - `cpm(grafo_actividades) -> ResultadoCPM` (tiempos tempranos ES/EF, tardíos LS/LF, holguras total/libre, caminos críticos).
  - `pert(actividades_pert) -> ResultadoPERT` (duración esperada $t_e = \frac{a+4m+b}{6}$, varianza $\sigma^2 = (\frac{b-a}{6})^2$, probabilidad de cumplir plazo por TCL).
  - `evm(metricas_coste) -> ResultadoEVM` (CV, SV, CPI, SPI, EAC, ETC).

- [ ] **Step 1: Escribir tests para un grafo estándar de actividades con dependencias**
  - Red con 6 actividades, detectar camino crítico único y duración total del proyecto.
  - PERT: cálculo de varianza del camino crítico y $Z = \frac{T_d - T_e}{\sigma}$.
- [ ] **Step 2: Implementar el ordenamiento topológico y pase hacia adelante/atrás en `redes_gestion.py`**
- [ ] **Step 3: Implementar cálculo de métricas EVM y diagnósticos de desviación**
- [ ] **Step 4: Registrar operación `gestion_proyectos` en `calculators.py`**
- [ ] **Step 5: Ejecutar suite de gestión de redes**
  - `pytest tests/test_mathlab_redes_gestion.py`

### Task 3.5: Deep Learning Matemático Avanzado (Grafos, VAE, GAN y Multi-Head Attention)
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/aprende.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_ml_avanzado.py`

**Interfaces:**
- Produces:
  - `grafo_computacion(expresion) -> GrafoDAG` con pase hacia adelante y hacia atrás analítico (diferenciación automática en modo reverso).
  - `vae_perdida(mu, logvar, x, x_recuperado) -> PerdidaVAE` (desglose exacto $\text{KL} = -\frac{1}{2}\sum (1 + \log\sigma^2 - \mu^2 - \sigma^2)$ + error cuadrático o BCE).
  - `multi_head_attention(Q, K, V, mascara) -> MatrizAtencion` paso a paso con escalado $\sqrt{d_k}$ y softmax analítico.

- [ ] **Step 1: Escribir tests para diferenciación automática y atención multi-cabeza**
  - Comprobar que los gradientes del grafo de computación coinciden con diferencias finitas centrales.
  - Probar propiedad de invariancia y sumas de filas unitarias en la matriz de atención de Transformer.
- [ ] **Step 2: Implementar el motor de grafo DAG en `aprende.py`**
- [ ] **Step 3: Implementar funciones de pérdida para VAE y GAN**
- [ ] **Step 4: Registrar operaciones en `calculators.py`**
- [ ] **Step 5: Ejecutar tests**
  - `pytest tests/test_mathlab_ml_avanzado.py`

### Task 3.6: Emulador de Aritmética IEEE 754 de Bajo Nivel
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/ieee754.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_ieee754.py`

**Interfaces:**
- Produces:
  - `a_ieee754(numero, precision="single") -> BitsIEEE754` (signo, exponente binario, mantisa normalizada/subnormal, hex).
  - `desde_ieee754(cadena_bits, precision="single") -> float` con identificación de $+\infty, -\infty$, `qNaN`, `sNaN`, cero positivo/negativo.
  - `operacion_ieee754(a, b, op, modo_redondeo) -> ResultadoIEEE754` (con flags de overflow, underflow, inexact, división por cero).

- [ ] **Step 1: Escribir tests exhaustivos de números especiales y transiciones**
  - Cero con signo (+0.0 vs -0.0).
  - Números subnormales (menor positivo denormalizado).
  - Redondeos: hacia el par más cercano vs truncamiento hacia cero.
- [ ] **Step 2: Implementar codificación, decodificación y emulación aritmética en `ieee754.py`**
- [ ] **Step 3: Registrar operación `ieee754` en `calculators.py`**
- [ ] **Step 4: Ejecutar tests**
  - `pytest tests/test_mathlab_ieee754.py`

### Task 3.7: Lexer, Parser y Transpilador de Sintaxis MATLAB/Octave
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/matlab_compat.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_matlab.py`

**Interfaces:**
- Produces: `transpilar_matlab(script_o_expresion: str) -> CodigoAcademicCore` y evaluación por el motor `mvexpr`.

- [ ] **Step 1: Escribir tests para sintaxis idiomática de MATLAB**
  - Creación de matrices: `[1, 2, 3; 4, 5, 6]`.
  - Operadores element-wise: `A .* B`, `x .^ 2`, `A ./ B`.
  - Funciones nativas: `eig(A)`, `det(A)`, `inv(A)`, `diff(f, x)`, `int(f, x, a, b)`.
- [ ] **Step 2: Implementar lexer y parser básico en `matlab_compat.py`**
  - Traducir a árbol de sintaxis de MathLab (`mvexpr`).
- [ ] **Step 3: Registrar operación `matlab` en `calculators.py`**
- [ ] **Step 4: Ejecutar tests**
  - `pytest tests/test_mathlab_matlab.py`

### Task 3.8: Cinemática de Robots Móviles, Control PID Discreto y Filtro de Kalman 1D
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/robotica_control.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_robotica_control.py`

**Interfaces:**
- Produces:
  - `cinematica_diferencial(v, omega, dt, pose_actual) -> NuevaPose` (modelo de triciclo/diferencial en $SE(2)$).
  - `pid_discreto(error_historial, Kp, Ki, Kd, Ts, metodo="tustin") -> AccionControl`.
  - `kalman_1d(medidas, modelo_f, modelo_h, Q, R, x0, P0) -> EstimacionKalman`.

- [ ] **Step 1: Escribir tests de trayectorias cinemáticas y convergencia de Kalman**
  - Robot diferencial en línea recta ($\omega = 0$) y en arco circular constante.
  - Filtro de Kalman con ruido gaussiano reduciendo la varianza $P_k$ hacia el valor estacionario de Riccati.
- [ ] **Step 2: Implementar los algoritmos matemáticos en `robotica_control.py`**
- [ ] **Step 3: Registrar operaciones en `calculators.py`**
- [ ] **Step 4: Ejecutar tests**
  - `pytest tests/test_mathlab_robotica_control.py`

### Task 3.9: Cristalografía e Ingeniería de Fiabilidad
**Files:**
- Create: `src/academic_core/domain/engineering/mathlab/cristalografia_fiabilidad.py`
- Modify: `src/academic_core/domain/engineering/mathlab/calculators.py`
- Test: `tests/test_mathlab_fiabilidad.py`

**Interfaces:**
- Produces:
  - `bragg(longitud_onda, h, k, l, constante_red, red="cubica") -> AnguloDifraccion`.
  - `fiabilidad_sistema(topologia, lambdas_o_Rs, tiempo) -> FiabilidadTotal` (serie $R = \prod R_i$, paralelo $R = 1 - \prod (1-R_i)$, $k$-de-$n$).

- [ ] **Step 1: Escribir tests para planos cristalinos $(100), (110), (111)$ y redes de fiabilidad mixtas**
- [ ] **Step 2: Implementar fórmulas de espaciado interplanar y ecuaciones de fiabilidad analíticas**
- [ ] **Step 3: Registrar operaciones en `calculators.py`**
- [ ] **Step 4: Ejecutar tests**
  - `pytest tests/test_mathlab_fiabilidad.py`

---

## Fase 4: Plataforma, Integración Académica y UX

### Task 4.1: Acoplamiento del Corrector con el Motor de Maestría Global
**Files:**
- Modify: `src/academic_core/domain/engineering/mathlab/ejercicios.py`
- Test: `tests/test_mathlab_ml10.py`

- [ ] **Step 1: Escribir test que verifique la emisión de eventos de competencia académica al corregir un ejercicio**
- [ ] **Step 2: Conectar la estructura `ResultadoCorreccion` de MathLab con la rúbrica determinista de maestría**
- [ ] **Step 3: Ejecutar pruebas**
  - `pytest tests/test_mathlab_ml10.py`

### Task 4.2: Asistente Estructurado de Entrada de Figuras/Gráficos
**Files:**
- Modify: `src/academic_core/ui/math_lab.py`
- Test: `tests/test_mathlab_ui.py`

- [ ] **Step 1: Añadir componente dialog para construir datos tabulares de figuras (tramos, muestras discretas, polos/ceros)**
- [ ] **Step 2: Conectar con la vista previa gráfica de `PlotView`**
- [ ] **Step 3: Ejecutar suite de UI**
  - `pytest tests/test_mathlab_ui.py`

### Task 4.3: Certificación de Accesibilidad de la GUI en Runtime del SO
**Files:**
- Modify: `src/academic_core/ui/math_lab.py`
- Modify: `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`
- Test: `tests/test_mathlab_ui.py`

- [ ] **Step 1: Auditar que todos los widgets de resultados, fórmulas y pasos asignen `accessibleName` y `accessibleDescription` con el texto emitido por `Graph.describe()`**
- [ ] **Step 2: Ejecutar test automatizado de inspección de árbol accesible de Qt**
  - `pytest tests/test_mathlab_ui.py -k accesible`

---

## Plan de Verificación y Cierre

1. **Suite Completa de MathLab**:
   ```powershell
   pytest tests/test_mathlab_*.py -v
   ```
2. **Auditoría Universal de Pasos y Robustez**:
   ```python
   from academic_core.domain.engineering.mathlab import pulido
   assert pulido.audita_pasos() == []
   assert pulido.audita_robustez() == []
   print(pulido.certifica().texto())
   ```
3. **Actualización de Documentos Normativos**:
   - Pasar M-06 en `docs/labs/COVERAGE_CATALOG.md` a estado **CERTIFICADO**.
   - Registrar las nuevas calculadoras en `docs/labs/MATH_LAB.md`.
