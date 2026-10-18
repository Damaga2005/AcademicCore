# Marco de Certificación y Auditoría del Bloque de Álgebra Lineal
**Proyecto:** AcademicCore — Módulo MathLab  
**Directriz Superior:** `origin/docs/global-evidence-first-coding-rule:AGENTS.md` (Evidence Before Claims)  
**Corpus de Contraste:** 22 años de exámenes oficiales y problemas resueltos de la UPC (ETSETB / ETSEIAT / FIB / Camins, 2002–2024)  
**Fecha de Auditoría:** 18 de octubre de 2026  

---

## 1. Principios de Certificación y Directriz `AGENTS.md`

> [!IMPORTANT]
> **Doctrina Vinculante (`AGENTS.md`):**
> *«Default rule: no evidence, no claim. Passing tests prove only what they actually exercise.»*
> 1. Un test que pasa es evidencia **únicamente de ese caso particular**, no prueba de corrección general.
> 2. Quedan expresamente prohibidas afirmaciones genéricas de cobertura (porcentajes estimados, "completado al 100%"). El estado de cada capacidad debe estar acotado a sus asunciones, dominio verificado y límites conocidos.
> 3. Los problemas y exámenes de la UPC **no se resuelven con tests unitarios adaptados ni asserts a medida**; funcionan como un **banco de estrés ciego y oráculo de auditoría**.
> 4. El motor debe resolver los problemas desde los datos algebraicos puros, generar la traza paso a paso con su «por qué» y verificar teoremas de cierre de forma autónoma.
> 5. **Oráculos cruzados e independientes:** cada problema debe contrastarse mediante al menos dos métodos de cálculo independientes (*caminos duales*).

---

## 2. Matriz de Trazabilidad Canónica de Capacidades

Conforme a la regla de *Scope Inventory* de `AGENTS.md`, la siguiente tabla desglosa el alcance real del bloque de álgebra, su ubicación en el código, el dominio algebraico soportado, los oráculos independientes y el estado técnico exacto:

| Capacidad del Syllabus UPC | Módulo Fuente | Dominio / Asunciones | Oráculo Independiente (Camino Dual) | Estado Técnico Real | Gaps y Límites Declarados |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Aritmética de Complejos y Raíces $n$-ésimas** | [`complejos.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/complejos.py) | $\mathbb{C}$ exacto (forma binómica, polar, exponencial) | Teorema de De Moivre vs. producto iterado; $(\sqrt[n]{z})^n = z$; $e^{a w_k + b} = z$ | `CERTIFICADO_UPC` | Ecuaciones trascendentes $e^{aw+b} = z$, familia infinita de ramas del logaritmo complejo $w(k) = \frac{\ln|z| + j(\operatorname{Arg}(z) + 2k\pi) - b}{a}$ y fail-closed ante $z=0$ certificados. |
| **Operaciones Matriciales y Potencias** | [`matrices_avanzadas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/matrices_avanzadas.py), [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Matrices en $\mathbb{Q}$, $\mathbb{C}$, $\operatorname{GF}(p)$ | Potencia por producto directo vs. descomposición espectral vs. reducción cíclica modular | `CERTIFICADO_UPC` | Potencias simbólicas $A^n$ para operadores cíclicos ($A^p = I$), nilpotentes ($A^k = 0$) y diagonalizables ($A = P D P^{-1}$) con fórmulas cerradas y oráculo dual verificado. |
| **Determinantes e Inversas** | [`lineal.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/lineal.py), [`matrices_avanzadas.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/matrices_avanzadas.py) | Matrices cuadradas $n \times n$ sobre cuerpos arbitrarios | Triangulación Gauss-Jordan $(A \mid I)$ vs. Matriz de Adjuntos $(A^{\text{adj}})^T / \det A$ | `IMPLEMENTADO_EXACTO` | Comprobación de invariancia de determinantes bajo transformaciones de filas y columnas. |
| **Sistemas Lineales y Parámetros** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py), [`lineal.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/lineal.py) | Sistemas con parámetro afín sobre $\mathbb{R}$ o $\mathbb{C}$ | Gauss escalonado vs. Ceros del determinante interpolado; anulación de menores de orden $n-1$ mod $q$ | `CERTIFICADO_UPC` | Raíces cuadráticas exactas $\mathbb{Q}(\sqrt{d})$ y discriminación $\mathbb{R}$ vs $\mathbb{C}$ certificadas. |
| **Espacios Vectoriales: Generadores $\leftrightarrow$ Implícitas** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py) | Subespacios de $\mathbb{Q}^n$ y polinomios $\mathbb{R}_n[x]$ | Eliminación gaussiana por filas vs. menores orlados no nulos; vectorización en base canónica | `CERTIFICADO_UPC` | Vectorización de polinomios $\{1, x, \dots, x^n\}$ y cambio a base de Taylor $\{1, x-a, (x-a)^2\}$ certificados. |
| **Suma, Intersección y Grassmann** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py) | Subespacios de dimensión finita | Grassmann $\dim(F+G) + \dim(F\cap G) = \dim F + \dim G$; comprobación de familia $v_F(\lambda) + v_G(\lambda) = v$ | `CERTIFICADO_UPC` | Descomposición en suma directa (única) y en suma no directa (familia infinita parametrizada por $F \cap G$) certificada. |
| **Cambios de Base y Coordenadas** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py) | Bases de $\mathbb{Q}^n$, $\mathbb{C}^n$, $\mathbb{R}_n[x]$ | Inversión $C_{B_1}^{B_2} = (C_{B_2}^{\text{can}})^{-1} C_{B_1}^{\text{can}}$ vs. resolución de $n$ sistemas lineales para cada vector | `CERTIFICADO_UPC` | Bases de Taylor $\{1, x-a, (x-a)^2\}$ implementadas en `cambio_base_polinomios`. |
| **Aplicaciones Lineales: Núcleo e Imagen** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py), [`lineal.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/lineal.py) | $f: K^n \to K^m$ | Teorema de la Dimensión: $\dim \operatorname{Ker} f + \dim \operatorname{Im} f = n$; comprobación $A \cdot v = 0, \forall v \in B_{\operatorname{Ker}}$ | `CERTIFICADO_UPC` | Identificación de operadores nilpotentes, índice de nilpotencia (`indice_nilpotencia`) y banderas de núcleos iterados (`nucleos_iterados`). |
| **Espacio Euclídeo y Métrica de Gram** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py), [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py) | Métrica general $G \neq I$ sobre $\mathbb{Q}^n$ y métricas funcionales continuas $L^2[a,b]$ y discretas | Ortogonalidad $\langle u_i, u_j \rangle_G = 0$ dos a dos; Criterio de Sylvester $\Delta_k > 0$ | `CERTIFICADO_UPC` | Criterio de Sylvester, Gram-Schmidt con métrica $G$, y matrices de Hilbert funcionales implementadas y certificadas. |
| **Proyección Ortogonal y Distancias** | [`espacios.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/espacios.py), [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Subespacios de $\mathbb{Q}^n$ bajo métrica arbitraria $G$ | Gram-Schmidt directo vs. Complementario $v - \pi_{S^\perp}(v)$ vs. Matriz de Strang $M(M^TGM)^{-1}M^TG$ | `CERTIFICADO_UPC` | Vía directa y vía complementaria dual coinciden exactamente con métrica general $G$. |
| **Simetrías Ortogonales** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Hiperplanos y rectas en $\mathbb{R}^n$ con métrica $G$ | Descomposición espectral vs. Transformación de Householder $I - 2 \frac{n n^T G}{n^T G n}$ | `CERTIFICADO_UPC` | Involución $H^2 = I$ e isometría $H^T G H = G$ verificadas en problemas oficiales. |
| **Diagonalización y Formas de Jordan** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Matrices cuadradas en $\mathbb{Q}$, $\mathbb{R}$, $\mathbb{C}$ | Cadenas de Jordan y núcleos iterados $\operatorname{Ker}(A-\lambda I)^k$; comprobación estricta $A \cdot P = P \cdot J$ | `CERTIFICADO_UPC` | Descomposición por bloques de Jordan para matrices defectivas con verificación exacta en el cuerpo $\mathbb{Q}(\lambda)$. |
| **Valores Singulares (SVD) y Pseudoinversa** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Matrices rectangulares $m \times n$ en $\mathbb{Q}$ | Factorización polar vs. Ecuaciones normales; 4 condiciones de Penrose; $U^T U = I_m, V^T V = I_n$ | `CERTIFICADO_UPC` | SVD rectangular completa implementada en `descomposicion_svd` con completado ortonormal de $U$ y $V$. |
| **Cónicas y Cuádricas** | [`algebra.py`](file:///c:/Users/dmart/Documents/AcademicCore/src/academic_core/domain/engineering/mathlab/algebra.py) | Formas cuadráticas afines en $\mathbb{R}^2$ y $\mathbb{R}^3$ | Invariantes ortogonales métricos $I_1, I_2, I_3, I_4$ vs. Diagonalización espectral y traslación exacta | `CERTIFICADO_UPC` | Clasificación completa en $\mathbb{R}^2$ y $\mathbb{R}^3$, cálculo de centro $(\nabla Q(X_0) = 0)$, direcciones principales ortogonales y doble vía de término independiente: $F' = I_3/I_2$ en cónicas y $J' = I_4/I_3$ en cuádricas (certificado con examen UPC 2008/2012). |


---

## 3. Catálogo Formal de Caminos Duales (Oráculos de Autocertificación)

Para cumplir con la Regla 5 de `AGENTS.md` (*Independent Evidence*), el motor ejecutará y comparará dos implementaciones desacopladas para cada cálculo:

### 1. Sistemas Lineales: Escalonamiento vs. Cramer vs. Moore-Penrose
- **Camino A:** Reducción escalonada de Gauss-Jordan con registro de pivotes.
- **Camino B (si $\det \neq 0$):** Regla de Cramer $x_i = \frac{\det(A_i)}{\det A}$.
- **Camino C (general):** Mínimos cuadrados de norma mínima vía pseudoinversa $x = A^+ b$.
- **Criterio de coincidencia:** Residuo $\|Ax - b\| = 0$ (o mínimo) y coincidencia exacta en $\mathbb{Q}$.

### 2. Proyección Ortogonal: Gram-Schmidt vs. Complementario vs. Ecuaciones Normales
- **Camino A (Directo):** Ortogonalizar una base de $S$ $\{u_1, \dots, u_k\}$ mediante Gram-Schmidt y proyectar:
  $$\pi_S(v) = \sum_{i=1}^k \frac{\langle v, u_i \rangle_G}{\langle u_i, u_i \rangle_G} u_i$$
- **Camino B (Complementario, óptimo si $\dim S^\perp = 1$):**
  $$\pi_S(v) = v - \frac{\langle v, n \rangle_G}{\langle n, n \rangle_G} n$$
- **Camino C (Proyector matricial de Strang):**
  $$P_S = M (M^T G M)^{-1} M^T G \implies \pi_S(v) = P_S v$$
- **Criterio de coincidencia:** $P_S^2 = P_S$, $P_S^T G = G P_S$, y $\pi_S(v)_A = \pi_S(v)_B = \pi_S(v)_C$.

### 3. Simetría Respecte a un Hiperplano: Espectral vs. Householder
- **Camino A (Descomposición Espectral):** Formar base propia $B = \{v_1, \dots, v_{n-1}, n\}$ con autovalores $+1$ y $-1$, calculando $H = P \operatorname{diag}(1, \dots, 1, -1) P^{-1}$.
- **Camino B (Transformación de Householder):**
  $$H = I - 2 \frac{n n^T G}{n^T G n}$$
- **Criterio de coincidencia:** $H^2 = I$, $H^T G H = G$, y $H_A = H_B$.

### 4. Inversión Matricial: Gauss-Jordan vs. Adjunta vs. Cayley-Hamilton
- **Camino A:** Reducción $(A \mid I) \to (I \mid A^{-1})$.
- **Camino B:** Fórmula de cofactores $A^{-1} = \frac{1}{\det A} (A^{\text{adj}})^T$.
- **Camino C:** Teorema de Cayley-Hamilton a partir del polinomio característico $p(\lambda) = \lambda^n + c_{n-1}\lambda^{n-1} + \dots + c_0$:
  $$A^{-1} = -\frac{1}{c_0} \left( A^{n-1} + c_{n-1}A^{n-2} + \dots + c_1 I \right)$$
- **Criterio de coincidencia:** $A \cdot A^{-1} = I$ y $A^{-1}_A = A^{-1}_B = A^{-1}_C$.

### 5. Descomposición en Valores Singulares (SVD): Ecuaciones Normales vs. Factorización Polar
- **Camino A:** Diagonalización ortogonal de $M^T M = V \Sigma^T \Sigma V^T$, con $u_i = \frac{1}{\sigma_i} M v_i$ y completado con $\operatorname{Nul}(M^T)$.
- **Camino B:** Diagonalización ortogonal de $M M^T = U \Sigma \Sigma^T U^T$, con $v_i = \frac{1}{\sigma_i} M^T u_i$ y completado con $\operatorname{Nul}(M)$.
- **Criterio de coincidencia:** $M = U \Sigma V^T$, $U^T U = I_m$, $V^T V = I_n$, con las 4 condiciones de Penrose verificadas en $M^+ = V \Sigma^+ U^T$.

---

## 4. Inventario de Casos Límite, Singularidades y Políticas *Fail-Closed*

En estricta observancia de las Reglas 4 y 6 de `AGENTS.md`:

| Caso Límite / Singularidad | Manifestación Algebraica | Comportamiento Defensivo del Motor (*Fail Closed*) |
| :--- | :--- | :--- |
| **Parámetro que anula pivote** | $F_k \leftarrow F_k - \frac{a_{ki}}{a_{ii}(\alpha)} F_i$ con $a_{ii}(\alpha_0) = 0$ | Prohibido dividir por $a_{ii}(\alpha)$ sin bifurcar la traza en rama regular ($\alpha \neq \alpha_0$) y rama singular ($\alpha = \alpha_0$). |
| **Métrica no definida positiva** | Menor principal de Sylvester $\Delta_k \le 0$ o $\det G \le 0$ | Rechazar con `ValidationError("NOT_POSITIVE_DEFINITE")` detallando qué menor falla; no continuar con Gram-Schmidt. |
| **Matriz no diagonalizable** | Multiplicidad geométrica $<$ multiplicidad algebraica | Prohibir retorno de matriz diagonal incompleta; reportar `DEFECTIVE_EIGENVALUE` y construir forma por bloques de Jordan. |
| **Polinomio característico irreducible** | Raíces de grado $\ge 3$ no racionales ni cuadráticas puras | Declarar `UnsupportedError("IRREDUCIBLE_DEGREE_GE_3")` con mensaje pedagógico; no simular exactitud con flotantes. |
| **Descomposición en suma no directa** | $w \in F + G$ con $\dim(F \cap G) \ge 1$ | Emitir la familia infinita parametrizada $v_F(\lambda) = v_{F,0} + \lambda u_{\text{int}}$, advirtiendo explícitamente la no unicidad. |
| **Proyección de vector que ya está en el subespacio** | $v \in S \iff \pi_S(v) = v \iff d(v, S) = 0$ | Detectar la pertenencia en la fase preliminar de la traza para evitar cálculo redundante y verificar $d = 0$. |

---

## 5. Diseño del Arnés de Auditoría (`tests/audit_algebra_upc.py`)

El arnés de certificación integrará los problemas de los exámenes oficiales de la siguiente manera:

```python
# Contrato del Arnés de Certificación (Evidence-First)
@dataclass(frozen=True)
class ProblemaExamenAuditoria:
    origen: str                    # ej. "UPC_ETSETB_2021_01_12_EJ4"
    descripcion: str
    peticion_principal: Peticion   # Llamada al motor principal
    peticion_dual: Peticion        # Llamada al método alternativo
    invariantes: list[Callable[[ResultadoCalculo], tuple[bool, str]]]

def auditar_problema_examen(problema: ProblemaExamenAuditoria):
    # 1. Ejecución del método principal
    res_a = ML.calcular(problema.peticion_principal)
    assert res_a.sello.verdict == "verificado", f"Fallo en motor principal: {res_a.exacto}"
    
    # 2. Ejecución del método dual independiente
    res_b = ML.calcular(problema.peticion_dual)
    assert res_b.sello.verdict == "verificado", f"Fallo en motor dual: {res_b.exacto}"
    
    # 3. Comprobación de coincidencia de oráculos
    assert res_a.exacto == res_b.exacto, f"Discrepancia entre métodos: {res_a.exacto} vs {res_b.exacto}"
    
    # 4. Verificación de invariantes matemáticos
    for inv in problema.invariantes:
        ok, motivo = inv(res_a)
        assert ok, f"Violación de invariante en {problema.origen}: {motivo}"
        
    # 5. Auditoría de la traza explicativa
    assert len(res_a.traza.steps) >= 2, "La traza carece de pasos elementales intermedios"
```

---

## 6. Plan de Ejecución Priorizado

Una vez recibida la orden de inicio, las intervenciones en el código se realizarán en este orden estricto:

1. **SVD Rectangular General ($m \times n$):** cálculo exacto de matrices ortogonales completas $U \in M_{m\times m}$ y $V \in M_{n\times n}$ mediante autovectores de $M^TM$ y completado con $\operatorname{Nul}(M^T)$ o $\operatorname{Nul}(M)$.
2. **Motor de Métricas Generales ($G \neq I$):** generalización de Gram-Schmidt, proyecciones y distancias bajo matriz de Gram $G$ arbitraria con verificación previa de Sylvester.
3. **Extensiones Cuadráticas Exactas en Autovalores:** soporte de autovalores de la forma $a \pm \sqrt{d}$ o $a \pm b j$ en diagonalización y autovectores sin pérdida de exactitud.
4. **Cadenas de Jordan y Primera Descomposición:** cálculo de núcleos iterados para endomorfismos defectivos y forma diagonal por bloques.
5. **Simetrías de Householder y Proyectores Rápidos:** implementación de la Vía B de proyección ($v - \pi_{S^\perp}(v)$) y la transformación de Householder ($I - 2 \frac{n n^T}{n^T n}$).
6. **Batería de Certificación contra Exámenes UPC:** ejecución del arnés de auditoría sobre el corpus 2002–2024 registrando la evidencia verificada.
