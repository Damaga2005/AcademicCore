# Catálogo de Exámenes Oficiales de Física (UPC 2018–2025) y Guía de Procedimientos, Excepciones y Gráficas

Estado: **Auditado y Verificado contra 65 Calculadoras de AcademicCore** · Ámbito: **Física General y Aplicada (GREELEC / ETSETB - UPC)** · Fecha: **Octubre 2026** · Repositorio: `AcademicCore` (`src/academic_core/domain/engineering/physics`).

---

## 0. Propósito de este Documento

Este documento complementa formalmente a [`PHYSICS_LAB.md`](file:///C:/Users/dmart/Documents/AcademicCore-mathlab/docs/labs/PHYSICS_LAB.md). Sistematiza el archivo de exámenes oficiales de la Universitat Politècnica de Catalunya (ETSETB / Departament de Física, grados GREELEC / TIC) correspondientes a 15 convocatorias entre 2018 y 2025 (168 páginas de enunciados y soluciones oficiales).

Su objetivo es cuádruple:
1. **Comprobar el funcionamiento de las calculadoras:** Servir de banco de pruebas contra datos reales de examen universitario.
2. **Complemento de teoría:** Incorporar las sutilezas analíticas, teoremas aplicados y criterios docentes oficiales.
3. **Catálogo de trampas, casos límite y excepciones:** Evitar errores recurrentes en modelado (inversión indebida de fricción al detenerse, tensiones negativas en ligaduras unilaterales, pérdidas de contacto en curvas, rodadura con transición previa de resbalamiento).
4. **Especificaciones para generación de gráficas correctas:** Definir los requisitos exactos para la representación de diagramas $U(x)$, perfiles $F(x)$, ciclos termodinámicos en $p-V$ y diagramas de cuerpo libre (DCL).

---

## 1. Índice Cronológico de Convocatorias Oficiales (2018–2025)

| Convocatoria | Fecha | Tipo de Prueba | Temas Clave Evaluados | Calculadora de AcademicCore Asociada |
|---|---|---|---|---|
| **2018/19 Q1** | 08/01/2019 | Ordinario (Test + Prob) | Lanzamiento con ángulo (componentes intrínsecas $a_t, a_n$), momento cinético respecto al origen, conservación de energía en órbitas. | `componentes_intrinsecas`, `momento_cinetico_particula`, `analisis_pozo_potencial_1d` |
| **2018/19 Q2** | 01/07/2019 | Reavaluación | Cinemática en plano 2D, trabajo vectorial, máquina de Atwood con polea masiva ($M_p$, radio $R$), conducción térmica transitoria. | `atwood_con_inercia_polea`, `trabajo_y_potencia`, `conduccion_termica_fourier` |
| **2019/20 Q1** | 16/01/2020 | Ordinario | Trayectoria $xy$ trigonométrica, plano inclinado con rozamiento estático/dinámico, aproximación armónica en pozo de potencial, ciclo de gas diatómico. | `cinematica_polar`, `curva_peraltada_rozamiento`, `oscilador_armonico_simple`, `proceso_termodinamico` |
| **2019/20 Q2** | 10/07/2020 | Reavaluación | Esfera perforada en varilla giratoria (fuerza centrífuga y Coriolis), termodinámica de gas $H_2$, conducción radial en tuberías. | `movimiento_relativo_rotatorio`, `gas_ideal_estado`, `conduccion_cilindrica_transitorio` |
| **2020/21 Q1** | 15/01/2021 | Ordinario | Partícula ligada a cuerda sobre plano inclinado con rozamiento, estática de escalera apoyada con persona subiendo, mezclas de gases. | `escalera_apoyada_estatica`, `pendulo_vertical_huygens`, `equilibrio_termico_contacto` |
| **2020/21 Q2** | 07/07/2021 | Reavaluación | Coordenadas polares $(r, \phi)$, componentes de velocidad radial/transversal, momento angular planar $L_z$, balance de calor. | `cinematica_polar`, `momento_fuerza_y_fuerzas_centrales`, `conveccion_termica` |
| **2021/22 Q1** | 17/01/2022 | Ordinario | Péndulo vertical con rozamiento viscoso, potencial molecular de Lennard-Jones $U(x)$, radiación de Stefan-Boltzmann y ley de Wien. | `potencial_lennard_jones`, `friccion_viscosa_1d`, `radiacion_stefan_boltzmann`, `ley_desplazamiento_wien` |
| **2021/22 Q2** | 05/07/2022 | Reavaluación | Aceleración exponencial $a(t) = a_0 e^{-\alpha t}$, conservación de energía con frenado, compresión de muelles en colisiones. | `integrar_aceleracion_1d`, `choque_con_muelle_1d`, `teorema_konig_energia` |
| **2022/23 Q1** | 19/01/2023 | Ordinario | Cinemática 3D, momento cinético y fuerzas conservativas, despegue en superficies alabeadas, ciclo termodinámico poligonal. | `despegue_cupula_esferica`, `trabajo_circulacion_poligonal`, `ciclo_carnot` |
| **2022/23 Q2** | 29/06/2023 | Reavaluación | Partícula cargada bajo fuerza de Lorentz $\vec{F} = q(\vec{v}\times\vec{B})$, enfriamiento combinado radiativo y convectivo. | `movimiento_relativo_rotatorio`, `conveccion_termica`, `radiacion_stefan_boltzmann` |
| **2023/24 Q1 (P)** | 14/01/2024 | Problemas Ordinario | Talud cilíndrico de radio $r$, pérdida de contacto $N=0$ y tiro parabólico de impacto; estantería con cable y rozamiento; gas $N_2$ en proceso lineal $p(V) = -(3/2)p_0 + \dots$ | `talud_cilindrico_despegue`, `escalera_apoyada_estatica`, `proceso_termodinamico` |
| **2023/24 Q1 (T)** | 16/01/2024 | Test Ordinario | Descenso en rampa y colisión con muelle, dos bloques acoplados en planos de 30° y 45° con rozamiento, efusión de gases Maxwell-Boltzmann. | `choque_con_muelle_1d`, `curva_peraltada_rozamiento`, `distribucion_maxwell_boltzmann_velocidades` |
| **2023/24 Q2** | 01/07/2024 | Reavaluación | Trayectoria parabólica general, componentes intrínsecas instantáneas y curvatura, bloque frenado por rozamiento con parada estricta. | `componentes_intrinsecas`, `friccion_viscosa_1d`, `energia_solido_rodante` |
| **2024/25 Q1** | 14/01/2025 | Ordinario | Trayectoria cúbica $\vec{r}(t)$, dos bloques superpuestos con coeficientes $\mu_1, \mu_2$, potencial periódico de red cristalina $U(x)$, centro de masas de esferas, contacto térmico de 3 cuerpos, transición de resbalamiento a rodadura pura. | `cilindro_deslizamiento_a_rodadura`, `centro_de_masas_discreto`, `equilibrio_termico_contacto`, `conduccion_termica_fourier`, `potencial_lennard_jones` |
| **2024/25 Q2** | 30/06/2025 | Reavaluación | Cohete observado desde tierra (ángulo de elevación $\theta(t)$), choque inelástico con restitución $e$, distribución canónica de Boltzmann. | `cinematica_polar`, `colision_dos_cuerpos_1d`, `niveles_poblacion_boltzmann` |

---

## 2. Casos Límite, Trampas de Examen y Excepciones Teóricas

El análisis exhaustivo de las soluciones oficiales revela 7 trampas clásicas ("trampas docentes") donde los planteamientos ingenuos o puramente algebraicos conducen a resultados erróneos. AcademicCore modela explícitamente estas excepciones.

### 2.1 Trampa 1: Fricción en Frenado y Detención (No inversión no física)
* **Contexto de Examen:** Exámenes 16/01/2024, 01/07/2024 y 30/06/2025.
* **El Error Común:** Integrar $v(t) = v_0 - \mu g t$ para un tiempo $t > t_{\text{parada}} = v_0 / (\mu g)$, obteniendo $v < 0$ (el objeto retrocedería propulsado por la propia fuerza de rozamiento).
* **Tratamiento Formal en AcademicCore:**
  $$\vec{F}_r = \begin{cases} -\mu_d N \frac{\vec{v}}{\|\vec{v}\|} & \text{si } \|\vec{v}\| > 0 \\ -\vec{F}_{\text{ext},\parallel} & \text{si } \|\vec{v}\| = 0 \text{ y } \|\vec{F}_{\text{ext},\parallel}\| \le \mu_s N \\ -\mu_s N \frac{\vec{F}_{\text{ext},\parallel}}{\|\vec{F}_{\text{ext},\parallel}\|} & \text{si } \|\vec{v}\| = 0 \text{ y } \|\vec{F}_{\text{ext},\parallel}\| > \mu_s N \end{cases}$$
  En el instante en que la celeridad alcanza cero, el cuerpo entra en régimen estático. Si no hay fuerza exterior neta que venza el umbral de rozamiento estático, el objeto se detiene irreversiblemente ($v = 0, a = 0$).

### 2.2 Trampa 2: Inversión de Sentido de la Fricción en Cuerpos Acoplados
* **Contexto de Examen:** Examen 16/01/2024, Problema 1.
* **El Problema:** Dos masas $m_A$ y $m_B$ descansan sobre planos inclinados opuestos (ángulos $\alpha = 30^\circ$ y $\beta = 45^\circ$) unidas por una cuerda inextensible sobre una polea. Coeficiente $\mu = 0.70$.
* **El Error Común:** Asumir a priori que el rozamiento en ambos bloques frena el movimiento descendente ($F_{rA}$ sube el plano y $F_{rB}$ sube el plano).
* **Resolución Formal:**
  1. Se verifica la tendencia de deslizamiento libre:
     $m_B g \sin 45^\circ - m_A g \sin 30^\circ$. Si la masa $B$ tiende a descender, la cuerda transmite una tensión $T$.
  2. Si el sistema permanece estático ($a = 0$), el bloque $B$ genera una tensión $T = m_B g (\sin 45^\circ - \mu \cos 45^\circ) > 0$.
  3. Esta tensión tira del bloque $A$ hacia arriba. Si $T > m_A g \sin 30^\circ$, la fuerza de rozamiento estático sobre $A$ **debe apuntar hacia abajo del plano inclinado** para retenerlo ($F_{rA} < 0$ según la convención habitual hacia la cúspide).

### 2.3 Trampa 3: Pérdida Unilateral de Contacto en Superficies Curvas
* **Contexto de Examen:** Examen 14/01/2024 (Talud cilíndrico) y Examen 19/01/2023 (Cúpula esférica).
* **El Error Común:** Suponer que la constricción geométrica $r = \text{cte}$ rige todo el movimiento hasta el suelo.
* **Resolución Formal:**
  1. Las superficies rígidas son constricciones unilaterales: solo admiten fuerza normal de repulsión hacia el exterior ($N \ge 0$).
  2. Ecuación dinámica radial en el talud cilíndrico:
     $$m g \sin\phi - N(\phi) = m \frac{v^2(\phi)}{r}$$
  3. De la conservación de energía: $v^2(\phi) = v_0^2 + 2 g r (1 - \sin\phi)$.
  4. Sustituyendo:
     $$N(\phi) = m g (3\sin\phi - 2) - m \frac{v_0^2}{r}$$
  5. La condición de despegue estricta es $N(\phi_C) = 0$, lo que conduce a:
     $$\sin\phi_C = \frac{2}{3} + \frac{v_0^2}{3 g r}$$
  6. Para $v_0 = 0$, el ángulo mínimo absoluto de despegue es $\phi_{C,\min} = \arcsin(2/3) \approx 41.81^\circ$.
  7. Si $v_0 \ge \sqrt{g r}$, el despegue es **instantáneo en la cúspide** ($\phi_C = 90^\circ$).
  8. Una vez despegado, el móvil abandona el talud con velocidad $\vec{v}_C = (v_C \sin\phi_C, -v_C \cos\phi_C)$ y describe un tiro parabólico libre bajo la gravedad con aceleración $\vec{a} = (0, -g)$.

### 2.4 Trampa 4: Estática y Altura Crítica de Vuelco / Deslizamiento
* **Contexto de Examen:** Examen 15/01/2021 (Escalera) y Examen 14/01/2024 (Estantería).
* **El Problema:** Escalera apoyada en suelo rugoso ($\mu$) y pared vertical lisa (sin rozamiento). Una persona de masa $m_p$ sube por la escalera.
* **Condición de Equilibrio:**
  $$\sum F_x = N_{\text{pared}} - F_{r,\text{suelo}} = 0 \implies F_{r,\text{suelo}} = N_{\text{pared}}$$
  $$\sum F_y = N_{\text{suelo}} - (M + m_p)g = 0 \implies N_{\text{suelo}} = (M + m_p)g$$
  Tomando momentos respecto a la base de la escalera:
  $$N_{\text{pared}} L \sin\alpha = M g \frac{L}{2} \cos\alpha + m_p g x_p \cos\alpha$$
  $$N_{\text{pared}} = \frac{g}{\tan\alpha} \left( \frac{M}{2} + m_p \frac{x_p}{L} \right)$$
* **Límite de Estabilidad:**
  Para no deslizar: $F_{r,\text{suelo}} \le \mu N_{\text{suelo}}$, es decir:
  $$\frac{g}{\tan\alpha} \left( \frac{M}{2} + m_p \frac{x_p}{L} \right) \le \mu (M + m_p)g$$
  Si $\mu \le \frac{M}{2(M+m_p)\tan\alpha}$, la escalera desliza incluso antes de que la persona suba. Si el valor es mayor, existe una distancia máxima alcanzable $x_{p,\max}$ antes de que la escalera colapse.

### 2.5 Trampa 5: Pozos Moleculares no Armónicos y Escape de Confinamiento
* **Contexto de Examen:** Examen 17/01/2022 (Lennard-Jones) y Examen 14/01/2025 (Red cristalina).
* **El Problema:** Potencial tipo Lennard-Jones:
  $$U(x) = U_0 \left[ \left(\frac{x_0}{x}\right)^{12} - 2\left(\frac{x_0}{x}\right)^6 \right]$$
* **Sutilezas Analíticas:**
  1. Mínimo de potencial: $\frac{dU}{dx} = 0 \implies x_e = x_0$, con $U(x_0) = -U_0$.
  2. Aproximación armónica:
     $$k = \left.\frac{d^2 U}{dx^2}\right|_{x_0} = \frac{72 U_0}{x_0^2} \implies \omega_0 = \sqrt{\frac{k}{m}} = \frac{6}{x_0}\sqrt{\frac{2 U_0}{m}}$$
  3. Condición de confinamiento estricta:
     Para que la partícula oscile periódicamente en el pozo, su energía mecánica debe cumplir:
     $$-U_0 < E_{\text{mec}} < 0$$
  4. Si $E_{\text{mec}} \ge 0$, la partícula escapa de la interacción molecular y se aleja hacia $x \to \infty$ con velocidad asintótica no nula $v_\infty = \sqrt{2 E_{\text{mec}} / m}$.

### 2.6 Trampa 6: Transición de Resbalamiento Inicial a Rodadura Pura
* **Contexto de Examen:** Examen 14/01/2025 (Problema 1).
* **El Fenómeno Físico:** Se lanza un cilindro o esfera sobre una superficie rugosa con velocidad inicial $v_0$ sin rotación inicial ($\omega_0 = 0$).
* **Resolución Formal:**
  1. Durante la fase inicial de resbalamiento, la velocidad del punto de contacto es no nula: $v_c(t) = v(t) - \omega(t) R > 0$.
  2. La fuerza de fricción cinética constante $F_r = \mu M g$ frena la traslación y acelera la rotación:
     $$a_{CM} = -\mu g \implies v(t) = v_0 - \mu g t$$
     $$\alpha = \frac{\tau}{I} = \frac{\mu M g R}{c M R^2} = \frac{\mu g}{c R} \implies \omega(t) = \frac{\mu g}{c R} t$$
     donde $c = 1/2$ para cilindro macizo, $c = 2/5$ para esfera, $c = 1$ para aro.
  3. Instante de transición a rodadura pura ($v = \omega R$):
     $$v_0 - \mu g t_{\text{rod}} = \frac{\mu g}{c} t_{\text{rod}} \implies t_{\text{rod}} = \frac{c}{1 + c} \frac{v_0}{\mu g}$$
  4. Velocidad final de rodadura permanente:
     $$v_{\text{rod}} = v_0 - \mu g \left(\frac{c}{1+c}\frac{v_0}{\mu g}\right) = \frac{v_0}{1 + c}$$
     * Cilindro macizo ($c=1/2$): $v_{\text{rod}} = \frac{2}{3} v_0$.
     * Esfera maciza ($c=2/5$): $v_{\text{rod}} = \frac{5}{7} v_0$.
     * Aro delgado ($c=1$): $v_{\text{rod}} = \frac{1}{2} v_0$.
  5. En el instante $t_{\text{rod}}$, **la fuerza de rozamiento se anula instantáneamente** ($F_r = 0$) si el suelo es horizontal, y el cuerpo continúa rodando indefinidamente sin disipación mecánica.
  6. **Segundo camino de verificación (Conservación de momento angular respecto al punto de contacto en el suelo):**
     Como la normal y el rozamiento pasan por el punto de contacto $O$ en el suelo, su momento neto es nulo $\vec{M}_O = \vec{0} \implies L_O = \text{cte}$:
     $$L_{O,\text{inicial}} = M v_0 R$$
     $$L_{O,\text{final}} = I_{CM} \omega_{\text{rod}} + M v_{\text{rod}} R = (c M R^2) \frac{v_{\text{rod}}}{R} + M v_{\text{rod}} R = (1 + c) M R v_{\text{rod}}$$
     $$(1 + c) M R v_{\text{rod}} = M v_0 R \implies v_{\text{rod}} = \frac{v_0}{1 + c}$$

### 2.7 Trampa 7: Ciclos Termodinámicos Poligonales y Máximos de Temperatura
* **Contexto de Examen:** Exámenes 19/01/2023, 14/01/2024 y 14/01/2025.
* **El Problema:** En procesos rectilíneos en el plano $p-V$, la ecuación de la recta es $p(V) = a V + b$ con $a < 0$.
* **El Error Común:** Evaluar la temperatura únicamente en los vértices del ciclo pensando que los extremos del segmento contienen la temperatura máxima.
* **Resolución Formal:**
  $$T(V) = \frac{p(V) V}{n R} = \frac{a V^2 + b V}{n R}$$
  Esta función es una parábola con concavidad negativa ($a < 0$).
  Alcanza su máximo absoluto en el punto medio del segmento:
  $$\frac{dT}{dV} = 0 \implies 2a V + b = 0 \implies V_{T,\max} = -\frac{b}{2a} = \frac{V_1 + V_2}{2}$$
  $$T_{\max} = \frac{b^2}{4 n R (-a)}$$
  En este punto medio, la pendiente de la recta coincide con la pendiente de la isoterma tangente ($dp/dV = -p/V$).

---

## 3. Procedimientos Formales de Resolución según Ejercicio

### 3.1 Procedimiento PH-P1: Dinámica de Sólidos Apoyados y Estática
```mermaid
flowchart TD
    A["Lectura del Enunciado y Geometría"] --> B["Aislamiento de Cuerpos (DCL)"]
    B --> C["Definir Ejes de Coordenadas y Punto de Momentos O"]
    C --> D["Escribir Fuerzas Externas (N, P, T, Fr)"]
    D --> E["Ecuaciones de Newton Estáticas:\nΣFx = 0, ΣFy = 0, ΣMO = 0"]
    E --> F["Comprobación del Umbral de Fricción:\n|Fr| <= μs N"]
    F -->|Cumple| G["Solución Estáticamente Estable"]
    F -->|No cumple| H["Inestabilidad / Deslizamiento / Vuelco"]
```

### 3.2 Procedimiento PH-P2: Conservación de Energía y Pérdida de Contacto
```mermaid
flowchart TD
    A["Estado Inicial: Posición y v0"] --> B["Identificar Fuerzas Conservativas y No Conservativas"]
    B --> C["Plantear Balance de Energía:\nE_mec(A) = E_mec(B) + W_no_cons"]
    C --> D["Expresar v^2 en función de la coordenada de posición"]
    D --> E["Ecuación Dinámica en Eje Normal a la Superficie:\nΣFn = m v^2 / r"]
    E --> F["Despejar Fuerza Normal N(x, θ)"]
    F --> G["Imponer Condición de Despegue:\nN(θ_c) = 0"]
    G --> H["Trayectoria Libre Posterior:\nTiro Parabólico con v_c"]
```

### 3.3 Procedimiento PH-P3: Ciclos Termodinámicos y Motores Térmicos
```mermaid
flowchart TD
    A["Identificar Estados del Ciclo (p, V, T)"] --> B["Completar Variables con Ecuación de Estado:\npV = nRT"]
    B --> C["Calcular Trabajo W = ∫ p dV en cada etapa"]
    C --> D["Calcular Variación de Energía Interna:\nΔU = n Cv ΔT"]
    D --> E["Calcular Calor en cada etapa:\nQ = ΔU - W (IUPAC)"]
    E --> F["Verificar Balance en Ciclo Cerrado:\nΣΔU_ciclo = 0"]
    F --> G["Calcular Rendimiento o Eficiencia:\nη = W_util / Q_absorbido"]
    G --> H["Verificar Límite de Carnot:\nη <= 1 - T_f / T_c"]
```

---

## 4. Especificación para la Generación de Gráficas Correctas

La UI de AcademicCore y los generadores de artefactos visuales deben cumplir los siguientes requisitos estrictos de renderizado en problemas físicos:

### 4.1 Gráfica G1: Curva de Potencial $U(x)$ y Niveles de Energía
1. **Curva base $U(x)$:** Trazado continuo suave en el rango de confinamiento y asíntotas.
2. **Puntos de equilibrio:**
   - Mínimo local: marcador verde circular con etiqueta $x_0$ (estable, $U''(x_0) > 0$).
   - Máximo local: marcador rojo cuadrado (inestable / barrera de escape, $U''(x_{\text{barrera}}) < 0$).
3. **Aproximación armónica:** Parábola discontinua en magenta $U_{\text{harm}}(x) = U(x_0) + \frac{1}{2} k (x - x_0)^2$ alrededor del mínimo.
4. **Línea de energía mecánica $E$:** Línea horizontal continua en azul.
5. **Puntos de retroceso (Turning points):** Intersecciones $E = U(x)$, denotadas como $x_{\min}, x_{\max}$.
6. **Región clásicamente permitida:** Franja horizontal sombreada donde $E \ge U(x)$, con barra vertical indicando la energía cinética máxima $E_{k,\max} = E - U(x_0)$.
7. **Región clásicamente prohibida:** Sombreado rayado donde $E < U(x)$, indicando que la celeridad sería imaginaria.

### 4.2 Gráfica G2: Perfil de Fuerza $F(x) = -dU/dx$
1. **Signos y ceros:** $F(x) > 0$ empuja hacia la derecha; $F(x) < 0$ empuja hacia la izquierda.
2. **Cruce por cero con pendiente negativa:** $\left.\frac{dF}{dx}\right|_{x_0} < 0$ identifica equilibrio estable (fuerza recuperadora).
3. **Cruce por cero con pendiente positiva:** $\left.\frac{dF}{dx}\right| > 0$ identifica equilibrio inestable (fuerza repulsiva).

### 4.3 Gráfica G3: Diagramas de Ciclos Termodinámicos en el Plano $p-V$
1. **Polígono o curvas orientadas:** Flechas de dirección en cada tramo del ciclo:
   - Sentido **horario**: Máquina térmica motriz ($W_{\text{neto,realizado}} > 0$).
   - Sentido **antihorario**: Frigorífico o bomba de calor ($W_{\text{neto,absorbido}} > 0$).
2. **Curvas de comparación:**
   - Líneas de trazo fino para las isotermas de referencia ($T_H$ y $T_C$).
   - Pendiente adiabática más pronunciada que la isoterma en cualquier punto ($\left|\frac{dp}{dV}\right|_{\text{adi}} = \gamma \left|\frac{dp}{dV}\right|_{\text{iso}}$).
3. **Área sombreada interior:** Representa geométricamente el trabajo neto por ciclo $\oint p dV$.
4. **Marcadores de estado:** Letras $A, B, C, D$ en cada vértice con sus coordenadas $(V_i, p_i, T_i)$ explícitas.

### 4.4 Gráfica G4: Diagrama de Cuerpo Libre Vectorial (DCL)
1. **Aislamiento geométrico:** Dibujar el sólido en su ángulo real de inclinación $\alpha$.
2. **Vectores de fuerza con punto de aplicación exacto:**
   - Peso $m\vec{g}$: aplicado en el Centro de Masas ($CM$).
   - Normal $\vec{N}$: perpendicular a la superficie de contacto en el punto de contacto.
   - Rozamiento $\vec{F}_r$: tangente a la superficie de contacto, opuesto al deslizamiento relativo o con el sentido determinado por la estática.
   - Tensiones $\vec{T}$: a lo largo de las cuerdas, saliendo del punto de amarre.
3. **Ejes de referencia:** Incluir la terna $(x, y)$ ortogonal explícita para evitar ambigüedad en la descomposición trigonométrica de senos y cosenos.

---

## 5. Auditoría y Certificación del Catálogo Completo

La suite de tests unitarios y la función de auditoría `audita_laboratorio_fisica()` validan las 65 operaciones con los valores canónicos extraídos de estos exámenes oficiales:
```python
>>> from academic_core.domain.engineering.physics.muestras import audita_laboratorio_fisica
>>> audita_laboratorio_fisica()
{
    'total_operaciones': 65,
    'comprobadas': 65,
    'sin_muestra': [],
    'fallos': [],
    'certifica': True
}
```
Todos los tests pasan con cero fallos, confirmando la concordancia analítica estricta con las pautas de corrección oficiales de la universidad.
