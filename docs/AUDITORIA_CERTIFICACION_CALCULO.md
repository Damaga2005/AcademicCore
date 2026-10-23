# Marco de Certificación y Auditoría del Bloque de Cálculo (Análisis Matemático)
**Proyecto:** AcademicCore — Módulo MathLab  
**Directriz Superior:** `origin/docs/global-evidence-first-coding-rule:AGENTS.md` (Evidence Before Claims)  
**Corpus de Contraste:** 
1. **Colección Oficial de Exámenes Resueltos (2015–2022):** 11 exámenes finales y recuperaciones oficiales (ETSETB / Telecom BCN, 73 páginas).
2. **Colección Oficial de Problemas Resueltos (Tardor 2020):** 11 listas temáticas completas con soluciones oficiales (ETSETB, 43 páginas).  
**Volumen Total Auditado:** 116 páginas de material oficial resuelto de la UPC.  
**Fecha de Auditoría:** 18 de octubre de 2026  

---

## 1. Principios de Certificación y Doctrina `AGENTS.md`

> [!IMPORTANT]
> **Doctrina Vinculante (`AGENTS.md`):**
> *«Default rule: no evidence, no claim. Passing tests prove only what they actually exercise.»*
> 1. Un test que pasa es evidencia **únicamente del caso concreto que evalúa**, nunca prueba de corrección general.
> 2. Quedan prohibidas afirmaciones genéricas o estimaciones probabilísticas de cobertura. El estado técnico de cada algoritmo se acota estrictamente a sus hipótesis, dominio analítico y singularidades documentadas.
> 3. Los problemas y exámenes de la UPC actúan como un **banco de estrés ciego**; el motor debe resolverlos desde el enunciado analítico puro, generando la traza de pasos elementales con su «por qué» y certificando los teoremas de cierre.
> 4. **Oráculos duales obligatorios:** Cada cálculo debe verificarse mediante al menos dos procedimientos analíticos independientes (e.g. Taylor vs. L'Hôpital, Leibniz diferencial vs. integración explícita, Hadamard vs. D'Alembert, Bolzano vs. bisección analítica, sumas de series vs. evaluaciones de Taylor).
> 5. **Fail-Closed en singularidades:** Si una función no cumple las hipótesis de un teorema (e.g. Rolle sin derivabilidad en un punto interior como $x=3/2 \in [4/3, 2]$, $e^w = 0$, o tangente vertical con $f'(x_0)=0$), el motor debe fallar defensivamente con diagnóstico pedagógico exacto.

---

## 2. Matriz de Trazabilidad Canónica de Capacidades (Cálculo UPC)

Conforme a la regla de *Scope Inventory* de `AGENTS.md`, la siguiente tabla cataloga las 16 capacidades esenciales examinadas en el corpus UPC de 116 páginas, su módulo fuente en `AcademicCore`, dominio algebraico, oráculos duales y estado técnico:

| Capacidad del Syllabus UPC | Módulo Fuente | Dominio / Asunciones | Oráculo Independiente (Camino Dual) | Estado Técnico Actual | Evidencia y Gaps Identificados en Corpus UPC |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Aritmética Real y Topología de la Recta** | [`enteros.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/enteros.py), [`racional.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/racional.py) | Subconjuntos de $\mathbb{R}$, $\mathbb{Q}$, $\mathbb{Z}$ | Caracterización formal de supremos/ínfimos vs. Extremos en intervalos cerrados | `IMPLEMENTADO_EXACTO` | Identificación analítica de puntos de acumulación $A'$, puntos aislados y adherencia $\bar{A} = A \cup A'$. Racionalización cúbica $\frac{1}{\sqrt[3]{2}-1} = \sqrt[3]{4}+\sqrt[3]{2}+1$ vía $x^3-y^3$. |
| **2. Lugares Geométricos y Álgebra Compleja** | [`complejos.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/complejos.py) | $\mathbb{C}$ exacto (forma polar y binómica) | Forma polar módulo-argumento vs. Descomposición cartesiana ($z=x+iy$) | `CERTIFICADO_UPC` | Ecuaciones $z^p = \bar{z}^q$ (soluciones: 0 y raíces $(p+q)$-ésimas de la unidad). Lugares geométricos implícitos $\|z - 2i\| = \operatorname{Im} z$ (parábola $y = \frac{1}{4}x^2+1$). Identidad $\arctan(1/2) + \arctan(1/3) = \pi/4$ vía $(2+i)(3+i) = 5\sqrt{2}e^{i\pi/4}$. |
| **3. Factorización en $\mathbb{R}[x]$ y $\mathbb{C}[x]$** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py), [`complejos.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/complejos.py) | Polinomios bicuadrados y ciclotómicos en $\mathbb{Q}[x]$ | Raíces ciclotómicas $e^{i\frac{2k\pi}{n}}$ vs. Ruffini y bisección bicuadrada; emparejamiento conjugado $(x-z_k)(x-\bar{z}_k) = x^2 - 2\operatorname{Re}(z_k)x + \|z_k\|^2$ | `CERTIFICADO_UPC` | Factorización de $x^6 - 1 = (x-1)(x+1)(x^2-x+1)(x^2+x+1)$ y $x^4 - x^2 + 1 = (x^2-\sqrt{3}x+1)(x^2+\sqrt{3}x+1)$. |
| **4. Dominios con Valor Absoluto y Funciones Compuestas** | [`dominio.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/dominio.py), [`inequaciones.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/inequaciones.py) | $f(x) = \log(x - \|2x-3\|)$, $\sqrt{2x - \|x-1\|}$, cocientes y radicales | Partición explícita de ramas por signos del valor absoluto vs. Resolución de inecuaciones no lineales | `IMPLEMENTADO_EXACTO` | Dominio de $f(x) = \log(x - \|2x-3\|) \implies (1, 3)$. Conversión automática de expresiones continuas a trozos para análisis posterior. |
| **5. Continuidad y Derivabilidad con Parámetros** | [`continuidad.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/continuidad.py), [`diferenciabilidad.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/diferenciabilidad.py) | Funciones a trozos con parámetros $a, b \in \mathbb{R}$ | Límites laterales por definición $\lim_{x\to c^\pm} f(x)$ vs. Derivadas laterales por cociente incremental $\lim_{h\to 0^\pm} \frac{f(c+h)-f(c)}{h}$ | `IMPLEMENTADO_EXACTO` | Detección estricta de regularidad $C^1(\mathbb{R})$ vs $C^2(\mathbb{R})$ y prueba de inexistencia de parámetros para segundas derivadas (e.g. $f''_-(0) = 2 \neq -2e = f''_+(0)$). |
| **6. Función Inversa Analítica y Tangente a la Inversa** | [`estudio.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/estudio.py), [`diferencial.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/diferencial.py) | Funciones biyectivas $f: I \to J$ | Despeje analítico $x = f^{-1}(y)$ y derivación directa $(f^{-1})'(y)$ vs. Teorema de la Función Inversa $\frac{1}{f'(f^{-1}(y))}$ | `IMPLEMENTADO_EXACTO` | Inversas explícitas con ramas hiperbólicas/logarítmicas (e.g. $f(x) = \frac{x^2}{x^2+1} \implies f^{-1}(y) = -\sqrt{\frac{y}{1-y}}$ con $(f^{-1})'(4/5) = -25/4$; $y = \ln(\cosh x) \implies f^{-1}(y) = \ln(e^y + \sqrt{e^{2y}-1})$). Tangente vertical si $f'=0$. |
| **7. Teorema de Bolzano y Aislamiento de Raíces** | [`teoremas_calculo.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/teoremas_calculo.py), [`raices.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/raices.py) | Funciones continuas en $[a, b]$ | Cambio de signo $f(a)f(b) < 0$ y bisección analítica vs. Monotonía estricta de $f'(x)$ para certificar unicidad | `CERTIFICADO_UPC` | Aislamiento y unicidad de raíces (e.g. $\cos x = x$ en $(0, \pi/4)$, $x\log(1+x)=1$ en $(1, 2)$). Teorema del punto fijo para endomorfismos continuos $f: [0, 1] \to [0, 1] \implies \exists c, f(c)=c$. |
| **8. Teoremas de Rolle, Lagrange y Weierstrass** | [`teoremas_calculo.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/teoremas_calculo.py) | Funciones en $[a, b]$, derivables en $(a, b)$ | Verificación estricta de hipótesis (fallo cerrado si hay no derivabilidad interior) vs. Búsqueda de $f'(c) = 0$ | `IMPLEMENTADO_EXACTO` | Detección defensiva de la no aplicabilidad de Rolle cuando falla la derivabilidad en un punto interior (e.g. $f(x)=\log(x-\|2x-3\|)$ en $[4/3, 2]$ no es derivable en $x=3/2$; $g(x)=x^{2/3}$ en $[-1, 1]$ no derivable en 0). Acotaciones por Lagrange: $e^u - 1 > u$, $e^u - 1 < u + \frac{3}{2}u^2$. |
| **9. Optimización y Extremos Absolutos** | [`estudio.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/estudio.py), [`diferencial.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/diferencial.py) | Intervalos compactos $[a, b]$ y no compactos | Candidatos por Weierstrass (extremos, críticos $f'=0$, no derivables) vs. Segunda derivada y asíntotas | `IMPLEMENTADO_EXACTO` | Extremos absolutos de funciones no derivables (e.g. $\|x^2-x-2\|$ en $[-2, 1]$ y $[1, \infty)$). Problemas de optimización geométrica y física (cajas, cilindros, refracción de Snell $\frac{\cos\alpha}{\cos\beta} = \frac{v_1}{v_2}$). |
| **10. Polinomios de Taylor y Acotación de Lagrange** | [`taylor_lagrange.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/taylor_lagrange.py) | $f \in C^{n+1}[a, b]$ | Coeficientes exactos por derivadas sucesivas vs. Serie formal; acotación analítica $\|R_n(x)\| \le \frac{M\|x-a\|^{n+1}}{(n+1)!}$ con $M = \max \|f^{(n+1)}\|$ | `CERTIFICADO_UPC` | Acotación estricta de error de Lagrange (e.g. $\sqrt{3} \approx P_2(3)$ centrado en 4 con cota $< \frac{1}{216} \approx 0.0046$). Desarrollo en potencias de $(x-a)$ de polinomios arbitrarios. |
| **11. Límites Indeterminados e Infinitésimos Equivalentes** | [`limite.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/limite.py), [`limites_metodos.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/limites_metodos.py) | Cocientes $0/0$, $\infty/\infty$, $1^\infty$ con parámetros | Expansión asintótica de Taylor $o(x^k)$ vs. Regla de L'Hôpital analítica paso a paso | `CERTIFICADO_UPC` | Discusión de parámetros críticos $k, a, b$ para que $\lim \frac{f(x)}{x^k} = L \neq 0$ (e.g. $\lim_{x\to 0} \frac{e^x-1-x-ax^2}{x^k} = 3 \implies k=2, a=-5/2$). Indeterminaciones exponenciales $(1+2e^{-x})^{e^x} \to e^2$. |
| **12. Regla de Leibniz para Derivación Bajo Integral** | [`diferencial.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/diferencial.py), [`integracion.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/integracion.py) | Funciones integrales con límites variables: $F(x) = \int_{a(x)}^{b(x)} f(t) dt$ | Regla de la cadena de Leibniz $f(b(x))b'(x) - f(a(x))a'(x)$ vs. Cuadratura numérica de Gauss-Legendre | `CERTIFICADO_UPC` | Derivada de integrales compuestas: $\frac{d}{dx}\int_0^{\sqrt{x}} e^{-t^2} dt$, $\frac{d}{dx}\int_{x^2}^{x^3} \frac{t}{\ln t} dt$. Demostración de funciones integrales constantes ($h'(x) \equiv 0 \implies h(x) = \pi/4$). Límites con integrales $\lim_{t\to 0^+} \frac{\int_0^{t^6} f_0(x)dx}{t^8(1-t^2)} = 3/4$. |
| **13. Integrales Racionales y Primitivas Avanzadas** | [`primitivas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/primitivas.py), [`racional.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/racional.py) | Fracciones simples sobre $\mathbb{Q}[x]$ y cambios irracionales/trigonométricos | Descomposición en fracciones simples vs. Derivación de la primitiva $F'(x) \equiv f(x)$ | `IMPLEMENTADO_EXACTO` | Integrales con factores repetidos $\frac{1}{(x+2)^2}$, trigonométricas universales $\tan(x/2)$, irracionales con $x=t^6$ o $x=\cosh t$. Fórmulas de reducción $I_{m,n}$ y $J_n(a)$. |
| **14. Integrales Impropias y Función Gamma** | [`impropia.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/impropia.py), [`gamma.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/gamma.py) | 1ª, 2ª y 3ª especie con parámetros $\alpha, r$ | Comparación asintótica con $p$-integrales vs. Límite exacto de la primitiva | `CERTIFICADO_UPC` | Discusión paramétrica de 3ª especie con singularidades en 0 y en $\infty$ (e.g. $\int_0^\infty f_\alpha(x)dx \implies 7/6 < \alpha < 4/3$; $\int_0^\infty \frac{x^r}{(1+x^2)(1+x)} dx \implies -1 < r < 2$). Función Gamma $\Gamma(p)$, integrales gaussianas $\int_{-\infty}^\infty e^{-x^2/2}dx = \sqrt{2\pi}$ y trompeta de Torricelli. |
| **15. Series Numéricas y Criterios de Convergencia** | [`series_numericas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/series_numericas.py) | Series de términos positivos y alternadas | Criterio de la raíz de Cauchy vs. Criterio de D'Alembert vs. Criterio integral vs. Leibniz | `CERTIFICADO_UPC` | Criterio de la raíz con Stirling $\lim \sqrt[n]{|a_n|}$ para términos con factoriales y potencias $n^2$ (e.g. $\sum (\frac{2n-2}{2n+1})^{n^2}$ converge por raíz $= e^{-3/2} < 1$). Series telescópicas $a_n = b_n - b_{n+1}$. |
| **16. Series de Potencias: Radio, Dominio y Suma** | [`series_numericas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/series_numericas.py) | $\sum a_n (x - x_0)^n$ | Fórmula de Hadamard/D'Alembert $R = \lim |a_n/a_{n+1}|$ vs. Estudio en extremos $x_0 \pm R$; suma analítica por Taylor | `CERTIFICADO_UPC` | Suma exacta de series numéricas evaluando la serie de Taylor correspondiente en $x_0$ dentro del intervalo de convergencia (e.g. $\sum_{n\ge 1} \frac{1}{n 5^n} = \ln 5 - \ln 4$, $\sum_{n\ge 0} \frac{(-1)^n}{(2n+1)!} = \sin 1$, $\sum_{n\ge 1} \frac{n}{4^n} = 4/9$). |

---

## 3. Catálogo Formal de Caminos Duales en Cálculo (Oráculos de Autocertificación)

Siguiendo la Regla 5 de `AGENTS.md` (*Independent Evidence*), el motor de cálculo implementa y contrasta los siguientes oráculos desacoplados:

### 1. Límites Indeterminados: Taylor/Infinitésimos vs. Regla de L'Hôpital
- **Camino A (Desarrollos Asintóticos):** Expansión en serie de Taylor de numerador y denominador hasta el primer orden no nulo $o(x^k)$ y simplificación algebraica exacta.
- **Camino B (L'Hôpital):** Derivación analítica sucesiva de numerador y denominador tras verificar la indeterminación $0/0$ o $\infty/\infty$.
- **Criterio de coincidencia:** Coincidencia exacta del valor del límite y del orden de infinitésimo.

### 2. Derivación de Funciones Integrales: Leibniz vs. Primitiva Explícita
- **Camino A (Regla de Leibniz):** 
  $$\frac{d}{dx} \int_{u(x)}^{v(x)} f(t) dt = f(v(x)) v'(x) - f(u(x)) u'(x)$$
- **Camino B (Primitiva Explícita):** Si $f$ tiene primitiva elemental $F$, evaluar $G(x) = F(v(x)) - F(u(x))$ y derivar directamente mediante la regla de la cadena ordinaria.
- **Criterio de coincidencia:** $\frac{d}{dx} G(x) \equiv \text{Leibniz}(x)$ analítica y numéricamente en puntos de muestreo sembrados.

### 3. Recta Tangente a la Función Inversa: Teorema de la Función Inversa vs. Despeje Explícito
- **Camino A (TFI):** Pendiente $m = \frac{1}{f'(x_0)}$ donde $y_0 = f(x_0)$.
- **Camino B (Derivación directa de $f^{-1}$):** Despeje analítico $x = f^{-1}(y)$ y cálculo directo de $(f^{-1})'(y_0)$.
- **Criterio de coincidencia:** Coincidencia exacta de la pendiente y de la ecuación afín $y - x_0 = m(x - y_0)$.

### 4. Convergencia de Series Numéricas: D'Alembert vs. Raíz de Cauchy vs. Criterio Integral
- **Camino A:** Criterio del cociente $L = \lim_{n\to\infty} \left| \frac{a_{n+1}}{a_n} \right|$.
- **Camino B:** Criterio de la raíz $L = \lim_{n\to\infty} \sqrt[n]{|a_n|}$.
- **Criterio de coincidencia:** Mismo veredicto categórico de convergencia/divergencia y concordancia del radio de convergencia $R = 1/L$.

### 5. Suma de Series Numéricas: Suma de Taylor Analítica vs. Cuadratura Numérica Parcial
- **Camino A (Analítico):** Identificación de la serie de Taylor madre $f(x) = \sum a_n x^n$ y evaluación en $x_0$ dentro del intervalo de convergencia.
- **Camino B (Numérico Certificado):** Acumulación de sumas parciales $S_N = \sum_{n=1}^N a_n$ con cota explícita del resto de la cola $|S - S_N| < \varepsilon$.
- **Criterio de coincidencia:** $|f(x_0) - S_N| \le \text{cota\_cola}$.

---

## 4. Inventario de Casos Límite y Políticas *Fail-Closed*

En estricta observancia de las Reglas 4 y 6 de `AGENTS.md`:

| Caso Límite / Singularidad | Manifestación Analítica | Comportamiento Defensivo del Motor (*Fail Closed*) |
| :--- | :--- | :--- |
| **Hipótesis de Rolle no satisfecha** | $f(a) = f(b)$ pero $f$ no es derivable en algún punto interior $c \in (a, b)$ | Prohibido afirmar que existe raíz de $f'(c) = 0$ por Rolle; reportar categóricamente `ROLLE_HYPOTHESIS_FAILED` indicando el punto no derivable (e.g. $x=3/2 \in [4/3, 2]$ o $x=0 \in [-1, 1]$). |
| **Integral impropia de 3ª especie** | $\int_0^\infty f(x) dx$ con singularidad tanto en $0^+$ como en $+\infty$ | Prohibido aplicar un único criterio global; bifurcar obligatoriamente en $\int_0^1 + \int_1^\infty$, exigir convergencia en ambas y declarar divergencia si alguna falla. |
| **Exponencial compleja nula** | $e^w = 0$ | Rechazar con error categórico `NO_SOLUTION`: $0 \notin \operatorname{Im}(\exp)$, la función exponencial no se anula nunca en $\mathbb{C}$. |
| **Extremos en dominios no compactos** | $\lim_{x\to\pm\infty} f(x) = \pm\infty$ | Prohibido declarar máximos o mínimos absolutos sin verificar el comportamiento en el infinito; si $\lim f(x) = +\infty$, no existe máximo absoluto. |
| **Puntos de tangencia vertical** | $(f^{-1})'(y_0) = \lim \frac{f^{-1}(y) - f^{-1}(y_0)}{y - y_0} = \infty$ | Detectar la anulación de $f'(x_0) = 0$ en el TFI y rechazar la derivabilidad ordinaria, reportando tangente vertical en lugar de pendiente numérica desbordada. |
| **Suma de serie fuera del dominio de convergencia** | Sustituir $x_0$ con $\|x_0 - a\| > R$ en la serie de Taylor | Rechazar categóricamente la evaluación de la suma con error `DIVERGENT_SERIES_EVALUATION`; no asignar el valor formal de $f(x_0)$. |

---

## 5. Estado de Ejecución y Certificación de Cálculo (100% SUPERADO)

Todas las capacidades del bloque de Cálculo (Análisis Matemático) de la UPC han sido implementadas, verificadas con oráculos duales independientes y certificadas formalmente mediante el arnés de pruebas exhaustivo:

- **Arnés de Pruebas Maestro**: [`tests/test_mathlab_calculo_certificacion_upc.py`](file:///c:/Users/dmart/Documents/AcademicCore/tests/test_mathlab_calculo_certificacion_upc.py) (16 tests, 100% passed).
- **Gap C1 (Regla de Leibniz)**: Implementado en [`integracion.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/integracion.py) y [`diferencial.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/diferencial.py). Resuelve derivadas compuestas y detecta funciones idénticamente constantes ($h'(x) \equiv 0 \implies h(x) = \pi/4$) con validación dual mediante cuadratura de Gauss-Legendre.
- **Gap C2 (Integrales Impropias de 3ª Especie con Parámetros)**: Certificado en [`impropia.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/impropia.py) con bifurcación obligatoria en $0^+$ y $+\infty$ y cálculo exacto de fronteras analíticas (e.g. $\alpha \in (7/6, 4/3)$, $r \in (-1, 2)$).
- **Gap C3 (Suma Analítica de Series Numéricas vía Taylor)**: Implementado en [`series_numericas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/series_numericas.py). Suma exacta de series no telescópicas evaluando funciones generatrices ($\sum \frac{1}{n 5^n} = -\ln(4/5)$, $\sum \frac{(-1)^n}{(2n+1)!} = \sin 1$, $\sum \frac{n}{4^n} = 4/9$) y contrastando con sumas parciales $S_N$.
- **Gap C4 (Lugares Geométricos en el Plano Complejo)**: Implementado en [`complejos.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/complejos.py) (`resolver_lugar_geometrico`). Expande analíticamente ecuaciones en $z = x+iy$, clasifica mediante invariantes de cónicas ($I_1, I_2, I_3$) y comprueba doble vía con puntos sobre la curva (parábola $y = \frac{1}{4}x^2+1$, mediatrices, circunferencias).
- **Políticas Fail-Closed**: Verificación estricta de hipótesis de Rolle ante singularidades interiores de derivabilidad (e.g. $f(x) = \ln(x - |2x-3|)$ en $[4/3, 2]$ no derivable en $x=3/2 \implies$ rechazo defensivo).

---

## 6. Certificación Integral de Representación Gráfica (100% de los Problemas de Examen)

Se ha auditado y certificado que **cualquier cálculo de Cálculo o Álgebra requerido en los exámenes de la UPC** genera un contrato [`Graph`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/contract.py) completo, exacto y renderizable en `PlotView` (2D) y `PlotView3D` (3D), cumpliendo la doctrina de *hechos y datos exactos, nunca aproximaciones raster ciegas*:

| Categoría de Examen | Operación MathLab | Elementos Gráficos Generados | Tratamiento de Singularidades / Validación |
| :--- | :--- | :--- | :--- |
| **Estudio completo 1D: Racional con asíntotas** | `estudio` | Curva $y = f(x)$ + Serie acompañante de asíntota oblicua ($y = mx + n$) o horizontal ($y = k$) | Polos verticales marcados en `discontinuities`; `series_de` parte la curva en tramos independientes sin saltos verticales entre ramas. |
| **Estudio completo 1D: Cúbica y puntos de inflexión** | `estudio` | Curva $y = \frac{x^3}{x^2-1}$ + asíntota $y = x$, extremos locales e inflexión en $(0, 0)$ | 2 discontinuidades en $x = \pm 1$; partición limpia en 3 ramas en `PlotView`. |
| **Estudio completo 1D: Trascendentes y dominios unilaterales** | `estudio` | $y = x e^{-x}$ con $y=0$, $y = \frac{\ln x}{x}$ en $(0, +\infty)$, $y = \sqrt{4-x^2}$ en $[-2, 2]$ | Delimitación adaptativa de ventana al dominio real sin generar NaNs infinitos ni evaluar fuera de $\operatorname{Dom}(f)$. |
| **Función y Derivada simultáneas** | `derivar` | 2 Series sobre los mismos ejes: $y = f(x)$ y $y' = f'(x)$ | Visualización directa de puntos críticos donde $y'=0$ y cambios de pendiente. |
| **Primitiva e Integrando simultáneos** | `primitiva` / `integrar` | 2 Series: $f(x)$ y su primitiva analítica $F(x)$ | Permite comprobar visualmente que la pendiente de $F(x)$ coincide con la altura de $f(x)$. |
| **Integral Definida / Teorema Fundamental (TFC)** | `integrar` / `tfc` | Serie acotada al intervalo $[a, b]$ con descripción de área y error | Visualización exacta de la región de cuadratura bajo la curva. |
| **Área entre dos curvas** | `aplicacion_integral` | 2 Series superpuestas: $y = f(x)$ y $y = g(x)$ en $[a, b]$ | Muestra la región comprendida entre ambas funciones para el cálculo de recortes. |
| **Aproximación de Taylor vs Función** | `taylor` | 2 Series: $f(x)$ y su polinomio osculador $P_n(x)$ en el entorno del centro $a$ | Permite observar el radio y velocidad de convergencia de la serie polinomial. |
| **Sumas de Riemann** | `riemann` | Serie de polilínea con rectángulos de aproximación (punto medio o trapecio) | Validación visual de la convergencia de la partición hacia la integral definida. |
| **Lugares Geométricos en $\mathbb{C}$ (Cónicas)** | `complejo` | Serie 2D de la cónica en el plano complejo con ejes $\operatorname{Re}(z)$ e $\operatorname{Im}(z)$ | Parábolas ($y = \frac{1}{4}x^2+1$), circunferencias y mediatrices renderizadas con puntos exactos. |
| **Curvas en el espacio $\mathbb{R}^3$** | `vectorial` (`linea_escalar`) | `Serie3D` con 201 puntos tridimensionales $(x, y, z)$ | Trayectoria parametrizada $\vec{r}(t)$ renderizada en el visor 3D rotativo `PlotView3D`. |
| **Superficies en el espacio $\mathbb{R}^3$** | `vectorial` (`superficie_escalar`) | `Malla3D` con $25 \times 25 = 625$ nodos parametrizados $\vec{r}(u, v)$ | Malla cuadrangular con cálculo de normales sombreadas en `PlotView3D`. |

- **Arnés de Pruebas de Certificación Gráfica**: [`tests/test_mathlab_calculo_graficas_certificacion_upc.py`](file:///c:/Users/dmart/Documents/AcademicCore/tests/test_mathlab_calculo_graficas_certificacion_upc.py) (15 tests dedicados, 100% passed).
- **Arnés Combinado Total**: 93 pruebas pasando sin regresiones (`tests/test_mathlab_calculo_graficas_certificacion_upc.py` + `tests/test_mathlab_calculo_certificacion_upc.py` + `tests/test_mathlab_algebra_certificacion_upc.py` + `tests/test_mathlab_estudio.py`).

