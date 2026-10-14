# Laboratorio de Física para la Ingeniería — Especificación de diseño (PHYSICS_LAB)

Estado: **Aprobada la arquitectura y principios de diseño (Decisiones D1 a D10)** · Fecha: **2026-10-14** · Ámbito: **Mecánica Clásica, Termodinámica, Electromagnetismo, Ondas, Óptica y Física Cuántica / Estado Sólido** · Dependencia: `physics -> mathlab` (sin dependencias inversas).

---

## 0. Cómo leer este documento

Este documento es una **especificación formal de diseño e ingeniería**, alineada con el estándar de `MATH_LAB.md`, `CIRCUITS_LAB.md` y `SIGNALS_LAB.md`. Define qué problemas físicos resuelve el laboratorio, cómo se formulan matemáticamente, qué pasos de derivación y razonamiento físico se muestran al estudiante, y cómo se verifica cada resultado mediante dos caminos independientes.

### Marcas de estado
| Marca | Significado |
|---|---|
| **[BASE]** | Capacidades auxiliares que ya existen en el repositorio (p. ej. `mathlab/fisica.py` o `units.py`) |
| **[NUEVO]** | Motores físicos y calculadoras creados específicamente para este laboratorio |
| **[FRONTERA]** | Modelos compartidos o delegados (el cálculo matemático puro a `MATH_LAB`, circuitos a `CIRCUITS_LAB`) |

---

## 1. Objetivo y Principios de Diseño

### 1.1 Objetivo pedagógico y profesional
Permitir que un estudiante o ingeniero resuelva de extremo a extremo cualquier problema de física general y aplicada de la carrera (Física I, Física II, Fundamentos Físicos de la Ingeniería):
1. **Modelización formal:** Declaración explícita de hipótesis físicas (p. ej. "sin rozamiento", "gas ideal", "régimen cuasiestático", "aproximación paraxial", "potencial conservativo").
2. **Análisis Dimensional y Unidades SI:** Control riguroso mediante el subsistema de dimensiones físicas de `units.py`. Todo valor lleva sus unidades explícitas y se rechazan mezclas incompatibles.
3. **Derivación analítica y paso a paso:** Se muestra la ley física fundamental (Newton, Lagrange, 1.ᵉʳ Principio, Maxwell, Schrödinger), las sustituciones y el despeje algebraico.
4. **Verificación independiente obligatoria (Doble camino):** Ningún resultado se entrega sin contrastarlo con un segundo camino formal (leyes de conservación, integración numérica RK4/Verlet, balance de energía/entropía, o relaciones de simetría).
5. **Sellos honestos de certificación:**
   - `VERIFIED`: Coincidencia analítica o numérica dentro de tolerancia estricta ($\le 10^{-6}$).
   - `NUMERIC_ONLY`: Si el modelo físico no admite solución elemental cerrada y se resuelve por integración numérica.
   - `DISCREPANT`: Si dos principios físicos de partida se contradicen en los datos dados por el usuario.
   - `UNSUPPORTED`: Si el problema viola las hipótesis del régimen físico modelado.

---

## 2. Arquitectura y Reparto por Capas

La arquitectura respeta estrictamente la regla de dependencia unilateral de AcademicCore:
```
┌────────────────────────────────────────────────────────┐
│                      UI / FRONTEND                     │
│               src/academic_core/ui/physics.py          │
│               Ruta: engineering/physics                │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                  APLICACIÓN & CONTRATO                 │
│         academic_core.domain.engineering.physics       │
│         Contrato unificado Peticion -> Resultado       │
└──────────────┬──────────────────────────┬──────────────┘
               │                          │
┌──────────────▼───────────┐  ┌───────────▼──────────────┐
│     DOMINIO FÍSICO       │  │  METROLOGÍA & UNIDADES   │
│ • mecanica.py            │  │ • units.py (SI coherente)│
│ • termodinamica.py       │  │ • gum.py (incertidumbres)│
│ • electromagnetismo.py   │  └──────────────────────────┘
│ • ondas_optica.py        │
│ • cuantica_solido.py     │
└──────────────┬───────────┘
               │
┌──────────────▼─────────────────────────────────────────┐
│                 MOTOR MATEMÁTICO BASE                  │
│       src/academic_core/domain/engineering/mathlab     │
│   (Derivación, Primitivas, EDOs, Álgebra, Cuadratura)  │
└────────────────────────────────────────────────────────┘
```

> [!IMPORTANT]
> **Aislamiento de Módulos:** El paquete `physics` puede invocar el motor de `mathlab` (EDOs, cálculo simbólico, integración numérica, matrices), pero `mathlab` jamás importa `physics`.

---

## 3. Bloques Temáticos del Laboratorio

### Bloque PH-1: Cinemática y Dinámica Clásica (Mecánica)
* **Cinemática en 1D, 2D y 3D:**
  * Movimiento con aceleración dependiente del tiempo $a(t)$, de la velocidad $a(v)$ o de la posición $a(x)$.
  * Cinemática vectorial en coordenadas cartesianas, polares y componentes intrínsecas (tangencial $a_t = \dot{v}$ y normal $a_n = v^2/\rho$).
* **Dinámica de la partícula y leyes de Newton:**
  * Fuerzas de rozamiento estático y dinámico, fuerzas elásticas (Hooke), y fuerzas viscosas proporcionales a $v$ o $v^2$ (velocidad límite $v_L$).
* **Trabajo, Energía y Potenciales 1D:**
  * Curvas de energía potencial $U(x)$: determinación analítica de equilibrios ($U'(x) = 0$), clasificación de estabilidad ($U''(x) \gtrless 0$), barreras de potencial, puntos de retroceso ($E = U(x)$) y velocidad máxima.
  * Periodo exacto de oscilación para potenciales no armónicos mediante cuadratura: $T = \sqrt{2m} \int_{x_1}^{x_2} \frac{dx}{\sqrt{E - U(x)}}$.
  * *Segundo camino:* Simulación temporal numérica de la trayectoria por integración de Verlet o RK4.
* **Osciladores:**
  * Movimiento armónico simple (MAS), oscilador amortiguado (subamortiguado, crítico, sobreamortiguado) y oscilador forzado en régimen permanente (resonancia y factor de calidad $Q$).
* **Dinámica de Rotación y Sólido Rígido:**
  * Teorema de Steiner (ejes paralelos), tensor y momentos de inercia de cuerpos estándar, rodadura sin deslizamiento y conservación del momento angular $\vec{L}$.
* **Fuerzas centrales y gravitación:**
  * Potencial gravitatorio, velocidades de escape, órbitas de Kepler y leyes de conservación de energía y momento angular.

---

### Bloque PH-2: Termodinámica y Teoría Cinética
* **Ecuaciones de estado:**
  * Gas ideal ($PV = nRT$) y gas real de Van der Waals $\left(P + \frac{a n^2}{V^2}\right)(V - nb) = nRT$.
  * Coeficientes termomecánicos: dilatación isóbara $\alpha$, compresibilidad isoterma $\kappa_T$ y coeficiente piezocúbico $\beta$.
* **Procesos termodinámicos cuasiestáticos:**
  * Procesos isotermos, isóbaros, isócoros, adiabáticos ($\gamma = C_p/C_v$) y politrópicos generales ($P V^n = \text{cte}$).
  * Cálculo paso a paso de calor $Q$, trabajo $W = \int P dV$, variación de energía interna $\Delta U = n C_v \Delta T$ y variación de entalpía $\Delta H = n C_p \Delta T$.
* **Segundo Principio y Entropía:**
  * Variación de entropía $\Delta S$ en sistemas y focos térmicos; verificación del principio de incremento de entropía del universo ($\Delta S_{\text{univ}} \ge 0$).
* **Ciclos térmicos y de refrigeración:**
  * Análisis completo de ciclos: Carnot, Otto, Diesel, Brayton, Rankine y Stirling.
  * Cálculo de trabajo neto, calor absorbido, rendimiento térmico $\eta = W_{\text{neto}} / Q_{\text{in}}$ o coeficiente de operación $\text{COP}$.
  * *Segundo camino:* Coherencia de balance cerrado ($\oint dU = 0 \implies W_{\text{neto}} = Q_{\text{neto}}$) e inecuación de Clausius $\oint \frac{\delta Q}{T} \le 0$.
* **Teoría cinética:**
  * Distribución de Maxwell-Boltzmann de rapideces moleculares (velocidad media, más probable y cuadrática media $v_{\text{rms}} = \sqrt{3RT/M}$).

---

### Bloque PH-3: Electromagnetismo
* **Electrostática en el vacío y medios dieléctricos:**
  * Campo $\vec{E}$ y potencial $V$ para distribuciones continuas (línea de carga, anillo, disco, plano infinito, cilindro y esfera) usando ley de Coulomb y ley de Gauss.
  * Energía electrostática del sistema y densidad de energía $u_e = \frac{1}{2} \varepsilon_0 E^2$.
  * Capacidad de condensadores (planos, esféricos, cilíndricos) con dieléctricos múltiples en serie/paralelo.
* **Corriente continua y conducción:**
  * Densidad de corriente $\vec{J} = \sigma \vec{E}$, resistencia de conductores de sección variable y ley de Joule.
* **Magnetostática en el vacío:**
  * Campo magnético $\vec{B}$ mediante ley de Biot-Savart y ley de Ampère para corrientes filiformes, espiras, solenoides y toroides.
  * Fuerza de Lorentz $\vec{F} = q(\vec{E} + \vec{v} \times \vec{B})$ y fuerza magnética entre conductores paralelos.
* **Inducción Electromagnética:**
  * Ley de Faraday-Lenz: fuerza electromotriz $\mathcal{E} = -\frac{d\Phi_B}{dt}$ por variación de campo o movimiento de espiras en el tiempo.
  * Coeficientes de autoinducción $L$ e inductancia mutua $M$; densidad de energía magnética $u_m = \frac{B^2}{2\mu_0}$.
* **Ecuaciones de Maxwell y Ondas Electromagnéticas:**
  * Forma integral y diferencial de las cuatro ecuaciones de Maxwell con corriente de desplazamiento de Maxwell.
  * Ecuación de onda electromagnética en medios dieléctricos y conductores, impedancia intrínseca $\eta = \sqrt{\mu/\varepsilon}$ y vector de Poynting $\vec{S} = \vec{E} \times \vec{H}$ (potencia y radiación).

---

### Bloque PH-4: Ondas y Óptica
* **Ondas mecánicas en medios continuos:**
  * Ecuación de ondas unidimensional: soluciones progresivas $y(x, t) = f(x \pm vt)$ y armónicas $y(x, t) = A \cos(kx \mp \omega t + \phi)$.
  * Densidad de energía y potencia transmitida en cuerdas y fluidos (ondas sonoras, decibelios de intensidad sonora $\text{dB}$).
  * Ondas estacionarias en cuerdas y tubos sonoros (abiertos/cerrados) con frecuencias de resonancia.
  * Efecto Doppler acústico con emisor y receptor en movimiento.
* **Óptica geométrica y matricial:**
  * Leyes de Snell de reflexión y refracción, ángulo límite de reflexión total interna.
  * Sistemas ópticos paraxiales y matrices de transferencia de rayos ABCD (propagación en medio homogéneo, refracción en dioptrio esférico, lente delgada).
* **Interferencia y Difracción de la luz:**
  * Interferencia de dos fuentes coherentes (experimento de Young) y películas delgadas con desfase por reflexión.
  * Difracción de Fraunhofer por rendija simple (patrón $\text{sinc}^2$) y red de difracción (máximos principales $d \sin\theta = m\lambda$).
* **Polarización de la luz:**
  * Ley de Malus ($I = I_0 \cos^2\theta$), ángulo de Brewster para polarización total por reflexión y polarización por birrefringencia (láminas de retardo $\lambda/4$ y $\lambda/2$).

---

### Bloque PH-5: Física Cuántica y Dispositivos de Estado Sólido
* **Origen de la física cuántica:**
  * Radiación de cuerpo negro (ley de Planck, deducción analítica de Rayleigh-Jeans y Wien, ley de Stefan-Boltzmann $\sigma T^4$).
  * Efecto fotoeléctrico ($E_k = h\nu - \Phi$) y dispersión Compton ($\Delta\lambda = \frac{h}{m_e c}(1 - \cos\theta)$).
  * Longitud de onda de De Broglie de partículas materiales $\lambda = h/p$.
* **Mecánica cuántica ondulatoria 1D:**
  * Ecuación de Schrödinger independiente del tiempo: $-\frac{\hbar^2}{2m} \frac{d^2\psi}{dx^2} + U(x)\psi(x) = E\psi(x)$.
  * Pozo de potencial infinito (autoestados ortonormales $\psi_n(x)$ y energías cuantizadas $E_n = \frac{n^2\pi^2\hbar^2}{2mL^2}$).
  * Efecto túnel a través de barreras de potencial rectangulares (coeficiente de transmisión $T$).
* **Fundamentos de estado sólido para electrónica:**
  * Modelo de bandas de energía (banda de valencia, banda de conducción y energía de gap $E_g$).
  * Densidad de estados $g(E)$ y función de distribución de Fermi-Dirac $f(E) = \frac{1}{1 + e^{(E - E_F)/k_B T}}$.
  * Concentración de portadores en semiconductores intrínsecos ($n_i = \sqrt{N_c N_v} e^{-E_g/2k_B T}$) y dopados (tipo n y tipo p), nivel de Fermi intrínseco y extrínseco.

---

## 4. Contrato de la API y Formato de Salida

Las calculadoras de física responderán bajo el estándar unificado de AcademicCore:
```python
peticion = Peticion(
    operacion="pozo_potencial",
    entrada={
        "m": "m_electron",     # masa constante física reconocida
        "L": "1e-9",            # longitud del pozo en metros
        "E": 2.5,               # energía incidente en eV
        "V0": 5.0,              # altura de la barrera en eV
        "calculo": "tunel"      # cálculo específico
    }
)
resultado = calcular(peticion)
```

El objeto devuelto (`Resultado`) contiene:
* `operacion`: identificador único de la calculadora.
* `exacto`: expresión simbólica analítica simplificada con unidades físicas.
* `aproximado`: valor numérico en el SI o unidades de aula (eV, Å, cal, km/h, etc.).
* `sello`: veredicto de validación cruzada (`VERIFIED`, `NUMERIC_ONLY`, `DISCREPANT`).
* `hipotesis`: lista de tuplas con las condiciones físicas evaluadas (`("regimen_no_relativista", "aplica")`).
* `convenciones`: sistema de unidades, constantes declaradas y sentidos de referencia.
* `traza`: desglose paso a paso indicando la ley física y la justificación.

---

## 5. Decisiones de Diseño Formales (Aprobadas)

* **D1 (Dependencias):** El laboratorio de física reside en `src/academic_core/domain/engineering/physics/` y consume el motor de `mathlab` para cálculo numérico y simbólico. MathLab nunca importa física.
* **D2 (Constantes físicas normalizadas):** Se utiliza un catálogo centralizado de constantes físicas CODATA 2022 ($c$, $\hbar$, $e$, $m_e$, $m_p$, $k_B$, $\varepsilon_0$, $\mu_0$, $G$, $N_A$, $R$) con precisión arbitraria / Fraction donde sea exacto por definición en el SI.
* **D3 (Doble camino de verificación):** Toda operación física implementa un segundo camino obligatorio:
  * Leyes de conservación de magnitudes conjugadas ($E, \vec{p}, \vec{L}$).
  * Relaciones de reciprocidad y teoremas de simetría.
  * Integración numérica independiente frente a soluciones cerradas.
* **D4 (Acceso por interfaz y consola):** El laboratorio expondrá su catálogo en la UI en la ruta `engineering/physics` y todas sus operaciones se registrarán en el despachador de contratos central para invocación por programa o tests.
* **D5 (Extensibilidad por material del usuario):** La arquitectura queda preparada para incorporar los apuntes, exámenes y guías docentes específicos que proporcione el usuario, garantizando trazabilidad y tests dorados página a página.

---

| Fase | Ámbito temático | Entregables clave |
|---|---|---|
| **PH-0** | Fundaciones y Constantes | Módulo de constantes CODATA, infraestructura de contrato y enlace con `units.py`. (**Completada**) |
| **PH-1.A** | Física de una partícula (UPC Tema A) | 21 calculadoras operativas: cinemática 1D/2D/3D, componentes intrínsecas, sistemas no inerciales, leyes de Newton, momento cinético y fuerzas centrales, trabajo, potencia y potencial, oscilador simple, amortiguado y forzado con impedancia mecánica, y metrología experimental. (**Implementada y Certificada al 100%**) |
| **PH-1.B** | Sistemas de partículas y sólido rígido (UPC Tema B) | 14 calculadoras operativas: centro de masas discreto y continuo, teorema de König (L y Ek), masa reducida, momentos de inercia canónicos, teorema de Steiner, ruedas compuestas, rodadura sin deslizar (rueda traccionada, billar, rampa) y colisiones 1D/slingshot. (**Implementada y Certificada al 100%**) |
| **PH-2** | Termodinámica y Mecánica Estadística (UPC Tema C) | 14 calculadoras operativas: equilibrio térmico y principio cero, conducción de Fourier (paredes y transitorio cilíndrico), radiación de Stefan-Boltzmann, ley de Wien, convección de Newton, gases ideales (Clapeyron vs Boltzmann), equipartición y calores específicos, procesos cuasiestáticos IUPAC, ciclo de Carnot y Clausius, entropía analítica, entropía de Boltzmann ($S = k_B \ln\Omega$), y distribuciones de Maxwell-Boltzmann de velocidades y energías con barrera de potencial. (**Implementada y Certificada al 100%**) |
| **PH-3** | Electromagnetismo: Electrostática y Capacidad | 13 calculadoras operativas: cambio de base ortonormal cilíndricas/esféricas con matrices $T$, dipolo eléctrico en ejes cartesianos y campo lejano, superposición de potencial de cargas discretas con gradiente numérico, energía de ensamblado, potencial de distribuciones continuas canónicas (anillo, disco, plano, corteza, esfera, línea), equilibrio de esferas conductoras conectadas y efecto puntas, ruptura dieléctrica de Van der Graaff, geometrías canónicas de capacidad, energía/densidad/fuerza entre placas, asociaciones serie/paralelo, reconexión de condensadores con disipación Joule, condensador con dieléctrico y cargas ligadas $\sigma_b$, e indicador capacitivo de combustible en aeronáutica. (**Implementada y Certificada al 100%**) |
| **PH-4** | Ondas y Óptica | Ondas en cuerdas y acústica, matrices paraxiales ABCD, interferencia de Young, difracción y ley de Malus. |
| **PH-5** | Cuántica y Estado Sólido | Radiación de cuerpo negro (Planck), efecto fotoeléctrico, Schrödinger 1D (pozo y efecto túnel) y bandas/Fermi en semiconductores. |

---

## 7. Estado de Implementación — Física General y Aplicada (Fases PH-1.A, PH-1.B, PH-2 y PH-3)

Auditado mediante `academic_core.domain.engineering.physics.audita_laboratorio_fisica()`: **78 operaciones comprobadas, 0 fallos, certificación 100%**.

### 7.1 Catálogo de Operaciones — Parte 1: A. Física de una Partícula (21 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Apuntes UPC |
|---|---|---|---|---|
| `analisis_datos_discretos_1d` | `cinematica.py` | Velocidad media, aceleración y análisis de tablas $x(t)$ | Reconstrucción del desplazamiento por integración trapezoidal | Ejemplo 1.e1 |
| `integrar_aceleracion_1d` | `cinematica.py` | Integración analítica de $a(t)$ ($a_0, \alpha t$) a $v(t)$ y $x(t)$ | Diferenciación numérica centrada de alta precisión | Ejemplo 1.e2 |
| `componentes_intrinsecas` | `cinematica.py` | Base intrínseca ($\vec{e}_t, \vec{e}_n$), $a_t = \dot{v}$, $a_n = v^2/\rho$, radio de curvatura $\rho$ | Producto vectorial $|\vec{v}\times\vec{a}|/v$ e identidad de Pitágoras $a = \sqrt{a_t^2 + a_n^2}$ | Ejemplo 1.e4 |
| `movimiento_relativo_rotatorio` | `cinematica.py` | Aceleración de Coriolis $\vec{a}_{cor}$, centrífuga inercial $\vec{a}_{cen}$ y arrastre | Inversión algebraica del marco de referencia móvil | Ejemplo 1.e5 |
| `cinematica_polar` | `cinematica.py` | Base polar $\vec{e}_r, \vec{e}_\phi$, velocidad radial/transversal, $a_r, a_\phi$, $\omega = \dot{\phi}$ | Proyección cartesiana cruzada y normas | Ejemplo 2.e1 |
| `leyes_newton` | `dinamica.py` | $\sum\vec{F} = m\vec{a}$, principio de superposición | Principio de d'Alembert de equilibrio dinámico | Ecs. 1.40, 1.44 |
| `gravedad_efectiva` | `dinamica.py` | Variación de $g(h) = G M_T / (R_T + h)^2$ con la altura | Aproximación de Taylor de 1.ᵉʳ orden $g_0(1 - 2h/R_T)$ | Ec. 1.47 |
| `cuna_sin_rozamiento` | `dinamica.py` | Cuña acelerada horizontalmente: $a = g\tan\alpha, N = mg/\cos\alpha$ | Equilibrio estático en marco no inercial con fuerza ficticia | Ejemplo 1.e6 |
| `friccion_viscosa_1d` | `dinamica.py` | Frenado viscoso $F_b = -bv$, $\tau = m/b$, $v(t) = v_0 e^{-t/\tau}$, $x_{\max} = v_0\tau$ | Teorema del trabajo y la energía cinética $\int P_b dt == \Delta E_k$ | Ecs. 1.50 - 1.54 |
| `impulso_y_momento_lineal` | `dinamica.py` | Impulso $\vec{I} = \int \vec{F} dt = \Delta\vec{p} = m(\vec{v}_f - \vec{v}_i)$ | Consistencia temporal $\vec{F}_{\text{med}}\Delta t == m\Delta\vec{v}$ | Ec. 1.39 |
| `momento_cinetico_particula` | `momento_cinetico.py` | $\vec{L} = \vec{r}\times\vec{p}$, momento de inercia puntual $I = mr^2$ | Relación planar $L_z = I \omega_z$ | Ejemplo 2.e2 |
| `momento_fuerza_y_fuerzas_centrales` | `momento_cinetico.py` | Momento de una fuerza $\vec{M} = \vec{r}\times\vec{F}$, test de fuerza central ($M=0 \implies L=\text{cte}$) y velocidad areolar $v_A$ | Área barrida infinitesimal $0.5 \|\vec{r}\times\vec{v}\|$ (Kepler II) | Ecs. 2.24 - 2.29 |
| `rotacion_radio_variable` | `momento_cinetico.py` | Masa en mesa con orificio: $L=\text{cte} \implies \omega_2 = \omega_1(R_1/R_2)^2$, variación $E_k$ | Integración analítica del trabajo de la tensión $W_T = \int (-T) dr$ | Ejemplos 2.e5, 2.e6 |
| `trabajo_y_potencia` | `energia.py` | Trabajo $W = \vec{F}\cdot\Delta\vec{r}$, potencia $P = \vec{F}\cdot\vec{v}$ y $W = \int P dt$ | Teorema de las fuerzas vivas $\Delta E_k = 0.5 m (v_f^2 - v_i^2)$ | Ejemplos 3.e2, 3.e4, 3.e5 |
| `trabajo_circulacion_poligonal` | `energia.py` | Circulación cerrada $\oint \vec{F}\cdot d\vec{r}$ en circuito poligonal $ABCDA$ | Teorema de Green / Stokes $\iint (\vec{\nabla}\times\vec{F})\cdot d\vec{S}$ | Ejemplo 3.e3 |
| `analisis_pozo_potencial_1d` | `energia.py` | Curva $U(x)$: equilibrios $U'=0$, estabilidad $U''>0$, puntos retorno $E=U$, $v_{\max}$ | Aproximación armónica de Taylor en el mínimo local | Ejemplo 3.e6 |
| `oscilador_armonico_simple` | `oscilaciones.py` | MAS: $\omega_0, T_0, f_0$, $E = 0.5 k A^2$, equipartición $\langle E_k \rangle = \langle U \rangle = E/2$ | Coherencia energética por velocidad máxima $0.5 m v_0^2$ | Ejemplo 3.e7 |
| `oscilador_amortiguado` | `oscilaciones.py` | Regímenes sobreamortiguado, crítico e infra-amortiguado ($Q = \omega_0\tau$, $\omega', T', \delta$) | Consistencia del decaimiento logarítmico $\delta = T'/(2\tau)$ | Ejemplos 3.e8, 3.e9, 3.e10 |
| `oscilador_forzado_estacionario` | `oscilaciones.py` | Impedancia mecánica compleja $Z(\omega)$, amplitudes $v_0, A$, resonancia de velocidad/posición, potencia $\langle P \rangle$, ancho de banda y cortes | Coherencia en frecuencias de corte ($\langle P \rangle = 0.5 P_{\max}$) y $Q = \omega_0 / \Delta\omega$ | Ejemplos 3.e11, 3.e12 |
| `propagacion_errores` | `errores.py` | Propagación analítica de incertidumbres en suma, resta, producto, cociente y potencia | Doble camino: cota lineal más desfavorable vs cuadratura gaussiana | Apéndice 6.2 |
| `estadistica_experimental` | `errores.py` | Media muestral, desviación estándar experimental $s$, error de la media $s_m$ | Fórmula computacional de suma de cuadrados $\sum x^2 - N\bar{x}^2$ | Apéndice 6.3 |

### 7.2 Catálogo de Operaciones — Parte 2: B. Sistemas de Partículas y Sólido Rígido (14 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Apuntes UPC |
|---|---|---|---|---|
| `centro_de_masas_discreto` | `sistema_particulas.py` | Posición $\vec{r}_{CM}$ y velocidad $\vec{V}_{CM}$ de $N$ partículas | Verificación en SCM de $\sum m_i \vec{r}'_i = \vec{0}$ y $\sum m_i \vec{u}_i = \vec{0}$ | Ecs. B.1.1 - B.1.3, Ejemplo 1.e1 |
| `centro_de_masas_continuo` | `sistema_particulas.py` | CM continuo de alambre semicircular ($y_{CM} = 2R/\pi$), láminas, conos | Integración numérica trapezoidal independiente | Ec. B.1.21, Ejemplo 1.e2 |
| `momento_cinetico_sistema` | `sistema_particulas.py` | Teorema de König: $\vec{L} = \vec{L}_{CM} + \vec{L}'$ e invariancia cuando $\vec{V}_{CM}=\vec{0}$ | Suma vectorial directa de partículas en SLAB | Ecs. B.2.8, B.2.9, Ejemplo 2.e1 |
| `masa_reducida_y_dos_cuerpos` | `sistema_particulas.py` | $\mu = m_1 m_2 / (m_1+m_2)$, oscilador libre acoplado ($\omega = \sqrt{k/\mu}$) y órbitas | Conservación de energía mecánica y equilibrio centrípeto | Ecs. B.4.10, Ejemplos 4.e1, 4.e2 |
| `momento_inercia_geometrias` | `solido_rigido.py` | Momentos canónicos de 12 geometrías (barras, cilindros, discos, esferas, láminas) | Fórmulas cerradas simétricas exactas | Tabla B.2.4.4, Ejemplos 2.e2 - 2.e4 |
| `teorema_steiner` | `solido_rigido.py` | Teorema de ejes paralelos: $I_O = I_{CM} + M d^2$ | Inversión baricéntrica y descomposición $I_O - Md^2 \equiv I_{CM}$ | Ec. B.2.45 |
| `momento_inercia_compuesto` | `solido_rigido.py` | Rueda con anillo de masa $M_a$ y $N$ radios $M_R$: $I = (M_a + \frac{N}{3}M_R)R^2$ | Propiedad aditiva de la integral por partes en eje común | Ec. B.2.51, Ejemplo 2.e5 |
| `rodadura_rueda` | `solido_rigido.py` | Tracción horizontal en CM de rueda: $F_r = (I_{CM}/I_O)F$, $F_{\max} = \mu M g (I_O/I_{CM})$ | Equilibrio de momentos respecto al CM y EIR | Ecs. B.2.58 - B.2.64 |
| `rodadura_billar` | `solido_rigido.py` | Bola de billar a altura $h$: $F_r = \frac{5h-2R}{7R}F$, punto dulce $h=0.4R \implies F_r=0$ | Equilibrio respecto al CM de la bola y al suelo | Ejemplo 2.e6 |
| `rodadura_plano_inclinado` | `solido_rigido.py` | Esfera en rampa $\theta$: $a_{CM} = \frac{5}{7}g\sin\theta$, $F_r = \frac{2}{7}mg\sin\theta$, $\tan\theta_{\max} = 3.5\mu$ | Segunda ley de Newton por componentes cartesianas | Ejemplo 2.e7 |
| `teorema_konig_energia` | `colisiones.py` | Teorema de König: $E_{k,S} = \frac{1}{2}M_{CM}V_{CM}^2 + \sum \frac{1}{2}m_i u_i^2$ | Suma directa de energías cinéticas de partículas en SLAB | Ecs. B.3.4, B.3.11 |
| `energia_solido_rodante` | `colisiones.py` | Descenso por rampa $h$: $v_{CM} = \sqrt{\frac{10}{7}gh}$, $E_{kT} = \frac{5}{7}mgh, E_{kR} = \frac{2}{7}mgh$ | Balance integral de conservación $E_{kT} + E_{kR} \equiv mgh$ | Ecs. B.3.14, Ejemplo 3.e1 |
| `colision_dos_cuerpos_1d` | `colisiones.py` | Choque 1D con restitución $e$: conservación $P_{CM}$, $u_{f} = -e u_i$, $\Delta E_k$ | Conservación del momento lineal global y masa reducida | Ecs. B.3.15 - B.3.21, Ejemplo 3.e2 |
| `colision_masa_pesada` | `colisiones.py` | Partícula $m$ contra $M \gg m$ móvil a $V_0$: $v_{xf} = -e v_{xi} + (1+e)V_0$ (slingshot) | Transformada galileana al marco en reposo de $M$ | Ecs. B.3.28 - B.3.30 |

### 7.3 Catálogo de Operaciones — Parte 3: C. Termodinámica y Mecánica Estadística (14 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Apuntes UPC |
|---|---|---|---|---|
| `equilibrio_termico_contacto` | `transferencia_calor.py` | Principio Cero: mezcla y contacto térmico $\sum C_i(T_{eq}-T_i) = 0$, $\Delta S_U \ge 0$ | Balance estricto de conservación de calor $\sum Q_i \equiv 0$ | Ecs. C.2.6 - C.2.12, Ejemplo 2.e1 |
| `conduccion_termica_fourier` | `transferencia_calor.py` | Conducción 1D estacionaria, resistencia térmica serie $R_i = e_i/(\kappa_i S)$, $I = \Delta T / R_{tot}$ | Suma de caídas térmicas capa a capa $\sum I R_i \equiv \Delta T$ | Ecs. C.2.23, C.2.24, Ejemplo 2.e2 |
| `conduccion_cilindrica_transitorio` | `transferencia_calor.py` | Conducción radial cilíndrica $R_{term} = \frac{\ln(R_2/R_1)}{2\pi\kappa L}$ y transitorio de enfriamiento $\tau$ | Fórmula analítica simplificada de los apuntes $\tau = \frac{\ln(R_2/R_1)}{2\kappa}\rho c_e R_1^2$ | Ejemplo 2.e3 |
| `radiacion_stefan_boltzmann` | `transferencia_calor.py` | Ley de Stefan-Boltzmann: $\dot{Q}_{neto} = A \alpha \sigma (T_H^4 - T_C^4)$ | Cálculo factorizado término a término de emisión y absorción | Ecs. C.2.33 - C.2.35, Ejemplo 2.e4 |
| `ley_desplazamiento_wien` | `transferencia_calor.py` | Radiación del cuerpo negro: $\lambda_{\max} T = b_{Wien} \approx 2.898\times 10^{-3}\text{ m K}$ | Comprobación cruzada del producto universal $\lambda_{\max} \cdot T \equiv b_{Wien}$ | Ec. C.2.37 |
| `conveccion_termica` | `transferencia_calor.py` | Ley de enfriamiento de Newton: $\dot{Q} = h S (T_H - T_0)$ | Resistencia electrotérmica convectiva $R_{conv} = 1/(hS)$ | Ec. C.2.28 |
| `gas_ideal_estado` | `termodinamica.py` | Ecuación de Clapeyron: $p V = n R T$ para despeje de cualquier variable | Consistencia microscópica de Boltzmann $p V \equiv N k_B T$ | Ecs. C.1.18, C.1.19 |
| `equiparticion_energia_gas` | `termodinamica.py` | Grados de libertad $f$, $c_v = \frac{f}{2}R, c_p = \frac{f+2}{2}R, \gamma = c_p/c_v, U = \frac{f}{2}nRT$ | Relación universal de Mayer $c_p - c_v \equiv R$ | Ecs. C.1.29, C.4.8 |
| `proceso_termodinamico` | `termodinamica.py` | Procesos cuasiestáticos bajo convenio IUPAC: isócoro, isóbaro, isotermo, adiabático, politrópico | Balance del Primer Principio $(Q + W) - \Delta U \equiv 0$ | Ecs. C.3.11, C.4.4, C.4.11, C.4.24, C.4.31 |
| `ciclo_carnot` | `termodinamica.py` | Rendimiento máximo $\eta_C = 1 - T_C/T_H$, calores $Q_H, Q_C$, trabajo útil y COPs | Igualdad de Clausius para ciclo reversible $\frac{Q_H}{T_H} + \frac{Q_C}{T_C} \equiv 0$ | Ecs. C.5.14, C.5.18, Ejemplo 5.e1 |
| `variacion_entropia_gas_ideal` | `estadistica_termica.py` | $\Delta S$ en procesos reversibles y expansión libre adiabática irreversible de Joule | Dual path: formulación $(T, V)$ vs formulación $(T, p)$ | Ecs. C.5.20 - C.5.23 |
| `entropia_boltzmann` | `estadistica_termica.py` | Relación fundamental $S = k_B \ln\Omega$, expansión molecular y multiplicidad binomial | Equivalencia microscópica $N k_B \ln(V_2/V_1) \equiv n R \ln(V_2/V_1)$ | Ecs. C.5.26, C.5.30 |
| `distribucion_maxwell_boltzmann_velocidades` | `estadistica_termica.py` | Rapideces características: $v_p = \sqrt{2RT/M}, \langle v \rangle = \sqrt{8RT/\pi M}, v_{RMS} = \sqrt{3RT/M}$ | Teorema de equipartición cinética traslacional $\frac{1}{2}M v_{RMS}^2 \equiv \frac{3}{2}RT$ | Ecs. C.1.24 - C.1.27, C.6.14, Ejemplo 1.e1 |
| `distribucion_maxwell_boltzmann_energias` | `estadistica_termica.py` | Distribución de energías moleculares y paso sobre barrera $U_0$: $P(\epsilon > U_0)$ | Solución analítica $\text{erfc}(\sqrt{x}) + \frac{2}{\sqrt{\pi}}\sqrt{x}e^{-x}$ vs cuadratura de Simpson | Ecs. C.6.22 - C.6.27, Ejemplo 6.e1 |

### 7.4 Resolutores de Problemas de Colección y Exámenes Oficiales UPC (16 calculadoras)
Consulte el catálogo formal detallado de convocatorias, teoremas de examen y especificación de gráficas en [`PHYSICS_EXAMS_UPC.md`](file:///C:/Users/dmart/Documents/AcademicCore-mathlab/docs/labs/PHYSICS_EXAMS_UPC.md).

| Operación | Módulo | Problema resuelto y modelo físico | Segundo camino de verificación | Ref. Colección / Examen UPC |
|---|---|---|---|---|
| `cruce_rio_relativo` | `cinematica.py` | Cruce de río Ebro con corriente: menor tiempo ($t_1=3.2\text{ min}$) y cruce perpendicular enfrente ($\phi=0.52\text{ rad}, t_2=3.7\text{ min}$) | Teorema de Pitágoras vs proyección trigonométrica $v\cos\phi \equiv \sqrt{v^2 - u^2}$ | Problema A.1.19 |
| `curva_peraltada_rozamiento` | `dinamica.py` | Curva peraltada con fricción $\omega_0, \omega_{\max}, \omega_{\min}$ y muro de la muerte vertical $v_{\min} = \sqrt{g R / \mu_e} = 7.0\text{ m/s}$ | Equilibrio centrípeto newtoniano vs equilibrio d'Alembert centrífugo | Problemas A.1.24, A.1.27, P-1.2 |
| `pendulo_vertical_huygens` | `energia.py` | Péndulo vertical con tensión: proposición de Huygens $T(0)=3mg$ si $\theta_0=90^\circ$, $T=1.27mg$ a $30^\circ$, y vuelta completa $T_B - T_A = 6mg$ | Conservación de energía mecánica acoplada a fuerza normal centrípeta | Problemas A.3.29, P.3, P.4 |
| `despegue_cupula_esferica` | `energia.py` | Deslizamiento sobre cúpula esférica (James Bond): despegue a $\theta_0 = \arccos(2/3) \approx 48^\circ$ y trabajo de retención $W_r = -mgR$ | Anulación estricta de la fuerza normal $N(\theta_0) = mg(3\cos\theta_0 - 2) \equiv 0$ | Problema A.P.17 |
| `centro_masas_barra_no_uniforme` | `sistema_particulas.py` | Barra no uniforme con densidad $\lambda(x) = \lambda_0(1 + x/L) \implies \lambda_0 = 2M/(3L), x_{CM} = \frac{5}{9}L \approx 0.56 L$ | Integración analítica exacta vs cuadratura numérica de Simpson | Problema B.1.3 |
| `frenado_zapata_cilindro` | `solido_rigido.py` | Frenado de cilindro rotatorio por zapata con fricción $\mu$: $\alpha = 2\mu F / (MR)$, tiempo de parada $t = \frac{\omega_0 M R}{2\mu F} \approx 16\text{ s}$ | Cinemática rotacional $t = \omega_0 / \alpha$ vs balance de energía $\tau \Delta\theta \equiv \Delta E_k$ | Problema B.2.5 |
| `choque_con_muelle_1d` | `colisiones.py` | Choque elástico 1D con muelle intermedio entre dos bloques: $E, E_{KCM}, E'$, compresión máxima $\delta_{\max} = 0.25\text{ m}$ y velocidades | Teorema de König $E \equiv E_{KCM} + E'$ y conservación del momento lineal global | Problema B.3.8 |
| `ciclo_otto` | `termodinamica.py` | Ciclo de Otto de 4 tiempos para motor de explosión con $r=8$: presiones, temperaturas, calores, $W_{\text{util}} = 84\text{ J}$ y rendimiento $\eta = 1 - r^{1-\gamma}$ | Balance de primer principio en ciclo cerrado $\Delta U_{\text{ciclo}} \equiv 0$ vs fórmula canónica | Problema C4&C5.4.11 |
| `oscilaciones_piston_gas` | `termodinamica.py` | Frecuencias de oscilación de pistón sobre gas: isoterma $\omega = \sqrt{g/h} = 1.81\text{ rad/s}$ vs adiabática $\omega = \sqrt{\gamma g/h} = 2.14\text{ rad/s}$ | Linearización termodinámica de $dP/dy$ vs rigidez elástica equivalente del gas | Problema C.P-3.4 |
| `atmosfera_barometrica_distribucion` | `estadistica_termica.py` | Atmósfera barométrica isoterma: densidad $\rho(z) = \rho_0 e^{-z/H}$, a $z = 10\text{ km} \implies \rho = 0.43\text{ kg/m}^3$ | Altura de escala macroscópica $R T / (M g)$ vs microscópica $k_B T / (m g)$ | Problema C7.3.2 |
| `niveles_poblacion_boltzmann` | `estadistica_termica.py` | Razón de ocupación en niveles discretos según Boltzmann: láser ($N_2 \approx 641$) y semiconductor ($N_2 \approx 3.7\times 10^8$) | Consistencia dimensional de unidades entre escala electronvoltio y Joules SI | Problemas C7.7.1, C7.3.3 |
| `escalera_apoyada_estatica` | `dinamica.py` | Escalera en pared lisa y suelo con fricción $\mu$: distribución de normales, límite de deslizamiento y posición máxima $L_{p,\max}$ | Equilibrio de momentos baricéntrico vs momentos en base $O$ | Examen 15/01/2021 |
| `potencial_lennard_jones` | `energia.py` | Potencial molecular $U(x) = U_0 [(x_0/x)^{12} - 2(x_0/x)^6]$: fuerza $F(x)$, pozo $U_{\min}$, oscilador armónico local $\omega_0 = \frac{6}{x_0}\sqrt{2U_0/m}$ y escape | Derivada analítica vs diferencias finitas de segundo orden | Examen 17/01/2022 |
| `talud_cilindrico_despegue` | `energia.py` | Talud cilíndrico de radio $r$: condición de despegue $N=0 \implies \sin\phi_C = 2/3 + v_0^2/(3gr)$, velocidad e impacto parabólico en el suelo $\vec{v}_D$ | Conservación de energía mecánica $E_{m,C} + W_g \equiv E_{m,D}$ | Examen 14/01/2024 |
| `atwood_con_inercia_polea` | `dinamica.py` | Máquina de Atwood con polea masiva $M_p$ y radio $R$: $a = \frac{m_2 - m_1}{m_1 + m_2 + M_p/2}g$, tensiones asimétricas $T_1 \ne T_2$ y $\omega(h)$ | Método newtoniano acoplado $\tau = I\alpha$ vs balance de energía $\Delta E_k = W_{\text{peso}}$ | Examen 01/07/2019 |
| `cilindro_deslizamiento_a_rodadura` | `solido_rigido.py` | Transición de resbalamiento inicial a rodadura pura por fricción: $t_{\text{rod}} = \frac{c}{1+c}\frac{v_0}{\mu g}$, $v_{\text{rod}} = \frac{v_0}{1+c}$, anulación de $F_r$ | Cinemática lineal/angular acoplada vs conservación de $L$ respecto al suelo | Examen 14/01/2025 |

### 7.5 Catálogo de Operaciones — Parte 4: D. Electrostática y Capacidad (Fase PH-3, 13 calculadoras)

Basado en los materiales docentes de la UPC (Oriol Batiste *Electromagnetisme*, Apuntes *Coordenades Cilíndriques i Esfèriques*, Arantxa Alonso *Dipolo*, y Tipler & Mosca *Capítols 23 i 24*):

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Material / Apuntes |
|---|---|---|---|---|
| `canvi_base_cilindriques_esferiques` | `electrostatica.py` | Matrices de cambio ortonormal $T$ ($T^{-1} = T^T$) entre cartesianas, cilíndricas ($\vec{u}_\rho, \vec{u}_\phi, \vec{u}_z$) y esféricas ($\vec{u}_r, \vec{u}_\theta, \vec{u}_\phi$) | Conservación estricta de la norma euclídea $\|v\|_{\text{cart}} \equiv \|v\|_{\text{curv}}$ e inversión ortogonal $T^T T = I$ | Apuntes UPC Coordenades |
| `dipol_electric_eixos` | `electrostatica.py` | Momento dipolar $\vec{p} = q\vec{d}$. Campo $\vec{E}$ y potencial $V$ exactos en eje $Z$ ($|z|>a$ y $|z|<a$), eje $X$ (anulación de $V$) y aproximación lejana en esféricas ($E_r, E_\theta$) | Gradiente espacial analítico $\vec{E} = -\vec{\nabla}V$ y límite asintótico dipolar $1/r^3$ | Arantxa Alonso Dipolo, Tipler §23.1 |
| `potencial_sistema_carregues_puntuals` | `electrostatica.py` | Principio de superposición lineal $V(\vec{r}) = \sum \frac{k q_i}{r_i}$ para $N$ cargas discretas en el espacio 3D | Campo eléctrico por gradiente numérico centrado $\vec{E} \approx -\vec{\nabla}V$ vs suma vectorial de Coulomb $\sum \frac{k q_i}{r_i^2}\hat{r}_i$ | Tipler §23.1, Batiste |
| `energia_electrostica_sistema_puntual` | `electrostatica.py` | Energía potencial de ensamblado $U = \sum_{i<j} \frac{k q_i q_j}{r_{ij}}$ | Suma secuencial de trabajos externos $W_{\text{ext}} = \sum_{i=1}^N q_i V_{<i}(\vec{r}_i)$ al traer cargas desde el infinito | Tipler §23.2, Batiste |
| `potencial_distribucions_continues_canoniques` | `electrostatica.py` | Distribuciones canónicas: anillo cargado, disco uniforme, plano infinito ($\sigma$), corteza esférica, esfera sólida uniforme ($\rho$) y línea infinita ($\lambda$) | Obtención del campo eléctrico $E(r) = -dV/dr$ y comprobación contra la Ley de Gauss | Tipler §23.3, Batiste |
| `equilibri_conductors_esferics_connectats` | `electrostatica.py` | Esferas conductoras conectadas por hilo fino: igualación de potenciales $V_1 = V_2$, reparto $Q_1/Q_2 = R_1/R_2$, efecto de puntas $\sigma_1/\sigma_2 = R_2/R_1$ y disipación $\Delta U$ | Conservación estricta de carga total $Q_1 + Q_2 \equiv Q_{\text{tot}}$ y balance de energía | Tipler §23.4, Batiste |
| `ruptura_dielectrica_van_der_graaff` | `electrostatica.py` | Ruptura dieléctrica en aire seco ($E_{\max} \approx 3\text{ MV/m}$), potencial máximo $V_{\max} = R E_{\max}$ y carga límite en generador Van der Graaff | Consistencia de capacidad de esfera aislada $C = 4\pi\varepsilon_0 R \implies Q_{\max} = C V_{\max}$ | Tipler §23.5 |
| `capacitat_geometries_fonamentals` | `capacitat.py` | Capacidad $C = Q/\Delta V$ para 4 geometrías: placas plano-paralelas ($C = \varepsilon_0 A/d$), cilíndrico coaxial ($C = \frac{2\pi\varepsilon_0 L}{\ln(R_2/R_1)}$), esférico concéntrico ($C = \frac{4\pi\varepsilon_0 R_1 R_2}{R_2 - R_1}$) y esfera aislada | Consistencia con densidad de energía integrada $\int \frac{1}{2}\varepsilon_0 E^2 dV \equiv \frac{1}{2} C V^2$ | Tipler §24.1 |
| `energia_densitat_i_forca_condensador` | `capacitat.py` | Energía $U = \frac{1}{2}CV^2$, densidad $u_e = \frac{1}{2}\varepsilon_0 E^2$, fuerza atractiva entre placas $F = \frac{1}{2}QE = \frac{Q^2}{2\varepsilon_0 A}$ y trabajo mecánico | Teorema del trabajo virtual a carga constante $F = -(\partial U / \partial x)_Q$ | Tipler §24.2, Batiste |
| `associacio_condensadors_circuits` | `capacitat.py` | Red de condensadores en paralelo ($C_{eq} = \sum C_i$) y serie ($1/C_{eq} = \sum 1/C_i$), reparto de cargas y caídas de tensión | Conservación integral de energía electrostática $\sum U_i \equiv \frac{1}{2}C_{eq}V^2$ | Tipler §24.1 |
| `reconnexio_condensadors_dissipacio` | `capacitat.py` | Reconexión en paralelo con misma polaridad o polaridad invertida tras desconectar de fuente: voltaje final $V_f$, redistribución de carga y energía disipada $\Delta U_{\text{dis}}$ | Conservación estricta de carga neta $Q_f \equiv Q_1 \pm Q_2$ y disipación irreductible $\Delta U = \frac{C_1 C_2}{2(C_1+C_2)}(V_1 \mp V_2)^2$ | Tipler Exemple 24.8 |
| `condensador_amb_dielectric_polaritzacio` | `capacitat.py` | Inserción de dieléctrico $\kappa$: regímenes con batería conectada ($V=\text{cte}$) vs desconectada ($Q=\text{cte}$), carga ligada de polarización $\sigma_b = (1 - 1/\kappa)\sigma_f$ y campo neto | Consistencia del campo efectivo $E = (\sigma_f - \sigma_b)/\varepsilon_0 \equiv E_0/\kappa$ | Tipler §24.3, Batiste |
| `indicador_capacitiu_combustible` | `capacitat.py` | Sensor capacitivo cilíndrico de nivel de queroseno en aviación: $C(h) = C_0 + \frac{2\pi\varepsilon_0 (\kappa-1)}{\ln(r_2/r_1)} h$, calibración y sensibilidad lineal | Descomposición en condensadores en paralelo (gas + líquido) $C(h) \equiv C_{\text{aire}}(L-h) + C_{\text{diel}}(h)$ | Tipler Exemple 24.13 |



