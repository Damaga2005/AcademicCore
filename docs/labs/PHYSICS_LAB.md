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

## 6. Fases de Entrega Propuestas

| Fase | Ámbito temático | Entregables clave |
|---|---|---|
| **PH-0** | Fundaciones y Constantes | Módulo de constantes CODATA, infraestructura de contrato y enlace con `units.py`. |
| **PH-1** | Mecánica y Dinámica | Cinemática vectorial, leyes de Newton, curvas de potencial 1D $U(x)$, osciladores armónicos y amortiguados. |
| **PH-2** | Termodinámica | Gases ideales y de Van der Waals, procesos termodinámicos, cálculo de $\Delta U, \Delta H, \Delta S$ y ciclos térmicos (Carnot, Otto, Diesel, Rankine). |
| **PH-3** | Electromagnetismo | Ley de Gauss electrostática, Biot-Savart, Ampère, Faraday-Lenz y ondas electromagnéticas con vector de Poynting. |
| **PH-4** | Ondas y Óptica | Ondas en cuerdas y acústica, matrices paraxiales ABCD, interferencia de Young, difracción y ley de Malus. |
| **PH-5** | Cuántica y Estado Sólido | Radiación de cuerpo negro (Planck), efecto fotoeléctrico, Schrödinger 1D (pozo y efecto túnel) y bandas/Fermi en semiconductores. |
