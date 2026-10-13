# Especificación de Diseño: Motor Avanzado de Matrices y Teoremas en $\mathbb{R}^n$

**Fecha:** 2026-10-13  
**Estado:** Propuesta de Diseño  
**Alcance:** Álgebra lineal exhaustiva, matrices rectangulares y cuadradas en dimensión arbitraria, teoremas clásicos y multivariables en $\mathbb{R}^n$, resolución con demostración paso a paso y 0 excepciones no controladas.

---

## 1. Visión y Objetivos

El objetivo de este módulo es dotar a MathLab de un motor unificado, pedagógico y analítico para:
1. **Operaciones Matriciales Completas en Dimensión Arbitraria ($m \times n$):** Aritmética exacta sobre $\mathbb{Q}$, parámetros simbólicos y cuerpos finitos, con potencias ($A^k$), cálculo de adjuntos, inversa por adjunta, ortogonalización de Gram-Schmidt y regla de Cramer.
2. **Teoremas Estructurales de Álgebra Lineal:**
   - Teorema de Rouché-Capelli (Rouché-Frobenius) con discusión exhaustiva de sistemas paramétricos.
   - Teorema de Cayley-Hamilton ($p(A) = 0$, potencias y cálculo de inversas).
   - Teorema de Diagonalización y Teorema Espectral (autovalores, autovectores, multiplicidades algebraicas y geométricas, matrices simétricas).
   - Teorema de Rango-Nulidad (Sylvester: $\text{rg}(A) + \dim(\ker A) = n$).
   - Teorema de Gershgorin (círculos y cotas de autovalores).
3. **Teoremas Fundamentales de Cálculo en $n$ Variables:**
   - Teorema de Schwarz / Clairaut (simetría de derivadas cruzadas y del Hessiano en $\mathbb{R}^n$).
   - Teorema de la Función Implícita (TFI) en $\mathbb{R}^n$ y para sistemas vectoriales.
   - Teorema de la Función Inversa en $\mathbb{R}^n$.
   - Teorema del Valor Medio en $\mathbb{R}^n$ y Teorema de Cauchy (valor medio generalizado).
   - Teorema de Weierstrass en conjuntos compactos.
   - Teoremas del Cálculo Vectorial Integral (Green, Stokes, Gauss / Divergencia).
4. **Robustez Absoluta (0 excepciones no controladas):** Validación previa de dimensiones, hipótesis verificadas paso a paso con veredicto booleano, mensajes de error semánticos (`BAD_INPUT`, `DIMENSION_MISMATCH`, `SINGULAR_MATRIX`), y doble vía de verificación (sello de contrato §5.3).

---

## 2. Arquitectura de Módulos

```
src/academic_core/domain/engineering/mathlab/
├── matrices_avanzadas.py       # Operaciones matriciales analíticas y paso a paso
├── teoremas_lineales.py         # Rouché-Capelli, Cayley-Hamilton, Diagonalización, Gram-Schmidt
├── teoremas_calculo.py          # Schwarz, TFI, Inversa, Cauchy, Weierstrass, TVM en ℝⁿ
├── calculators.py               # Integración con operaciones "lineal", "matriz", "teorema"
└── ...
```

---

## 3. Especificación Detallada de Componentes

### 3.1 `matrices_avanzadas.py`

#### Modelos de Datos:
```python
@dataclass(frozen=True)
class PasoMatricial:
    titulo: str
    antes: str = ""
    despues: str = ""
    justificacion: str = ""
    regla: str = ""

@dataclass(frozen=True)
class ResultadoMatricial:
    operacion: str
    resultado: object
    pasos: tuple[PasoMatricial, ...]
    dimensiones: tuple[int, int]
```

#### Funciones Principales:
- `multiplicar_matrices(A, B, paso_a_paso=True) -> ResultadoMatricial`:
  Valida $A$ ($m \times k$) y $B$ ($k \times n$). Muestra el producto escalar fila por columna para cada entrada $C_{ij} = \sum_{r=1}^k A_{ir} B_{rj}$.
- `potencia_matriz(A, k, paso_a_paso=True) -> ResultadoMatricial`:
  - Para $k = 0$: $I_n$.
  - Para $k > 0$: exponenciación binaria paso a paso o fórmula espectral $P D^k P^{-1}$ si es diagonalizable.
  - Para $k < 0$: comprobación de $\det(A) \neq 0$ e inversión previa.
- `transpuesta(A)` y `traza(A)`:
  Cálculo directo con justificación de propiedades.
- `matriz_adjunta(A, paso_a_paso=True) -> ResultadoMatricial`:
  Calcula para cada elemento $(i, j)$ el menor complementario $M_{ij}$, el cofactor $C_{ij} = (-1)^{i+j} \det(M_{ij})$ y forma $\text{Adj}(A) = C^T$.
- `inversa_por_adjunta(A, paso_a_paso=True) -> ResultadoMatricial`:
  1. $\det(A)$: si es 0, certifica no invertible.
  2. $\text{Adj}(A)$ con todos sus cofactores.
  3. $A^{-1} = \frac{1}{\det(A)} \text{Adj}(A)$.
  4. Verificación $A \cdot A^{-1} = I_n$.
- `regla_cramer(A, b, paso_a_paso=True) -> ResultadoMatricial`:
  Calcula $\det(A)$, sustituye el vector $b$ en la columna $i$ para obtener $A_i$, calcula $\det(A_i)$ y deduce $x_i = \det(A_i)/\det(A)$.
- `gram_schmidt(vectores, normalizar=True) -> ResultadoMatricial`:
  Para $v_1, \dots, v_k \in \mathbb{R}^n$:
  $u_1 = v_1$, $u_i = v_i - \sum_{j=1}^{i-1} \frac{\langle v_i, u_j \rangle}{\|u_j\|^2} u_j$.
  Normaliza $e_i = u_i / \|u_i\|$.
  Comprueba ortogonalidad mutua $\langle e_i, e_j \rangle = 0$ ($i \neq j$).
- `descomposicion_qr(A) -> tuple[ResultadoMatricial, object, object]`:
  Calcula $Q$ ortogonal y $R$ triangular superior mediante Gram-Schmidt sobre las columnas de $A$.

---

### 3.2 `teoremas_lineales.py`

#### Modelos de Datos:
```python
@dataclass(frozen=True)
class HipotesisTeorema:
    enunciado: str
    cumplida: bool
    detalle: str

@dataclass(frozen=True)
class ResultadoTeorema:
    teorema: str
    hipotesis: tuple[HipotesisTeorema, ...]
    tesis: str
    pasos: tuple[PasoMatricial, ...]
    datos: dict[str, object]
    sello: str = "verificado"
```

#### Teoremas Implementados:

1. **Teorema de Rouché-Capelli (Rouché-Frobenius):**
   - Entrada: Matriz $A$ ($m \times n$), vector $b$ ($m \times 1$), lista de parámetros opcionales.
   - Sin parámetros:
     - Escalona $A$ y $(A|b)$ por Gauss-Jordan.
     - $r = \text{rg}(A)$, $r_a = \text{rg}(A|b)$.
     - Veredicto:
       - $r < r_a \implies$ Sistema Incompatible (SI).
       - $r = r_a = n \implies$ Sistema Compatible Determinado (SCD), solución única.
       - $r = r_a < n \implies$ Sistema Compatible Indeterminado (SCI), $n - r$ grados de libertad, genera la solución general paramétrica.
   - Con parámetros (ej. $k$ o $\lambda$):
     - Halla los valores críticos que anulan el determinante principal o menores de orden máximo.
     - Discute sistemáticamente cada caso:
       - Caso general: $k \neq k_1, \dots, k_p \implies$ clasificación.
       - Casos particulares: sustituye cada $k_i$ y clasifica.

2. **Teorema de Cayley-Hamilton:**
   - Entrada: Matriz cuadrada $A$ ($n \times n$).
   - Polinomio característico $p(\lambda) = \det(A - \lambda I) = \lambda^n + c_{n-1}\lambda^{n-1} + \dots + c_0$.
   - Evaluación matricial: $p(A) = A^n + c_{n-1} A^{n-1} + \dots + c_0 I_n$.
   - Demuestra $p(A) = \mathbf{0}_{n \times n}$.
   - Aplicación a la inversa: $A^{-1} = -\frac{1}{c_0} (A^{n-1} + c_{n-1} A^{n-2} + \dots + c_1 I)$.
   - Aplicación a potencias: $A^k = q(A) p(A) + r(A) = r(A)$ con $\deg(r) < n$.

3. **Teorema de Diagonalización y Teorema Espectral:**
   - Entrada: Matriz cuadrada $A$ ($n \times n$).
   - Autovalores $\lambda_i$, multiplicidad algebraica $m_a(\lambda_i)$.
   - Subespacios propios $E_{\lambda_i} = \ker(A - \lambda_i I)$, autovectores y multiplicidad geométrica $m_g(\lambda_i) = n - \text{rg}(A - \lambda_i I)$.
   - Condición de diagonalizabilidad: $\sum m_a(\lambda_i) = n$ y $m_g(\lambda_i) = m_a(\lambda_i)$ para todo $i$.
   - Si es diagonalizable: Matriz de paso $P = [v_1 | \dots | v_n]$ y matriz diagonal $D$. Comprueba $P D P^{-1} = A$.
   - Teorema Espectral: si $A = A^T$, demuestra que todos los autovalores son reales y construye la base ortonormal de autovectores ($P^{-1} = P^T$).
   - Si no es diagonalizable: identifica el defecto geométrico y calcula el polinomio mínimo $m(\lambda)$.

4. **Teorema del Rango-Nulidad (Sylvester):**
   - Entrada: Matriz $A$ ($m \times n$).
   - Espacio de partida $V = \mathbb{R}^n$, $\dim(V) = n$.
   - $\text{rg}(A) = \dim(\text{Col}(A))$ y $\text{nulidad}(A) = \dim(\ker(A))$.
   - Comprueba formalmente: $\text{rg}(A) + \text{nulidad}(A) = n$.

5. **Teorema de Gershgorin:**
   - Círculos de Gershgorin $D_i(A_{ii}, R_i)$ con $R_i = \sum_{j \neq i} |A_{ij}|$.
   - Delimita regiones en el plano complejo donde residen los autovalores.

---

### 3.3 `teoremas_calculo.py`

#### Teoremas Implementados en $\mathbb{R}^n$ y $\mathbb{R}$:

1. **Teorema de Schwarz / Clairaut (Derivadas Parciales Cruzadas en $\mathbb{R}^n$):**
   - Entrada: Función $f(x_1, \dots, x_n)$, variables $x_i, x_j$.
   - Calcula $\frac{\partial f}{\partial x_i}$, $\frac{\partial f}{\partial x_j}$.
   - Calcula las derivadas segundas cruzadas $\frac{\partial^2 f}{\partial x_j \partial x_i}$ y $\frac{\partial^2 f}{\partial x_i \partial x_j}$.
   - Comprueba la continuidad en el dominio y verifica la igualdad de derivadas cruzadas, demostrando la simetría del Hessiano $H(f)$.

2. **Teorema de la Función Implícita (TFI) en $\mathbb{R}^n$:**
   - Entrada: Ecuación $F(x_1, \dots, x_n, y) = 0$ y punto $P_0 = (a_1, \dots, a_n, b)$.
   - Hipótesis:
     1. $F(P_0) = 0$.
     2. $F$ diferenciable ($C^1$) en un entorno de $P_0$.
     3. $\frac{\partial F}{\partial y}(P_0) \neq 0$.
   - Tesis: Existe función $y = \phi(x_1, \dots, x_n)$ en un entorno.
   - Deducción analítica del gradiente implícito:
     $\frac{\partial y}{\partial x_i} = -\frac{\frac{\partial F}{\partial x_i}(P_0)}{\frac{\partial F}{\partial y}(P_0)}$.

3. **Teorema de la Función Inversa en $\mathbb{R}^n$:**
   - Entrada: Campo vectorial $F: \mathbb{R}^n \to \mathbb{R}^n$, punto $P_0$.
   - Hipótesis: $F$ es $C^1$ y la matriz jacobiana $J_F(P_0)$ es invertible ($\det(J_F(P_0)) \neq 0$).
   - Tesis: $F$ es un difeomorfismo local, con $J_{F^{-1}}(F(P_0)) = (J_F(P_0))^{-1}$.

4. **Teorema del Valor Medio de Cauchy (Lagrange Generalizado):**
   - Entrada: $f(x)$, $g(x)$ en $[a, b]$.
   - Hipótesis: $f, g$ continuas en $[a, b]$, derivables en $(a, b)$, $g'(x) \neq 0$.
   - Tesis: Halla $c \in (a, b)$ tal que $\frac{f'(c)}{g'(c)} = \frac{f(b) - f(a)}{g(b) - g(a)}$.

5. **Teorema de Weierstrass en $\mathbb{R}^n$:**
   - Entrada: Función continua $f: K \to \mathbb{R}$ en conjunto compacto $K \subset \mathbb{R}^n$.
   - Hipótesis: Continuidad de $f$ y compacidad de $K$ (cerrado y acotado).
   - Tesis: Existencia demostrada de máximo y mínimo absolutos, calculando los puntos críticos y valores extremos en frontera e interior.

6. **Teorema del Valor Medio en $\mathbb{R}^n$:**
   - Entrada: Campo escalar diferenciable $f: \mathbb{R}^n \to \mathbb{R}$ y puntos $\vec{a}, \vec{b}$.
   - Tesis: Halla $\vec{c}$ en el segmento entre $\vec{a}$ y $\vec{b}$ tal que $f(\vec{b}) - f(\vec{a}) = \nabla f(\vec{c}) \cdot (\vec{b} - \vec{a})$.

---

## 4. Estrategia de Verificación y Tolerancia a Errores

1. **0 Excepciones No Controladas:**
   - Todas las funciones validan exhaustivamente sus entradas antes de operar.
   - En caso de matriz singular o no diagonalizable, no se genera un crash de Python; se emite un objeto `ResultadoTeorema` o `ResultadoMatricial` con la certificación formal correspondiente (ej. "La matriz no es diagonalizable porque la multiplicidad geométrica de $\lambda = 2$ es $1 < 2$").
2. **Doble Vía de Verificación (Sello §5.3):**
   - Inversa: comprobada con $A \cdot A^{-1} = I_n$.
   - Diagonalización: comprobada con $P D P^{-1} = A$.
   - Cayley-Hamilton: comprobada por evaluación matricial directa de $p(A) = \mathbf{0}$.
   - Rouché-Capelli: comprobada por sustitución de la solución paramétrica en el sistema original $A x = b$.
   - Schwarz: comprobada evaluando ambas ramas de derivación parcial independientemente.
3. **Compatibilidad con `Trace` de MathLab:**
   - Todos los pasos (`PasoMatricial`) se serializan fielmente a la traza de MathLab (`trace.regla`, `trace.metodo`, `trace.hipotesis`).
