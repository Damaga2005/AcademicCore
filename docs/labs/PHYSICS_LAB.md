# Laboratorio de Física para la Ingeniería — Especificación de diseño (PHYSICS_LAB)

Estado: **Aprobada la arquitectura y principios de diseño (Decisiones D1 a D5)** · Fecha: **2026-10-14** · Ámbito: **Mecánica Clásica, Termodinámica, Electromagnetismo, Ondas, Óptica y Física Cuántica / Estado Sólido** · Dependencia: `physics -> mathlab` (sin dependencias inversas).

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
│               src/academic_core/ui/physics_lab.py          │
│               Ruta: learn/physics                │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                  APLICACIÓN & CONTRATO                 │
│         academic_core.domain.circuits.physics       │
│         Contrato unificado PeticionFisica -> ResultadoFisica       │
└──────────────┬──────────────────────────┬──────────────┘
               │                          │
┌──────────────▼───────────┐  ┌───────────▼──────────────┐
│     DOMINIO FÍSICO       │  │  METROLOGÍA & UNIDADES   │
│ • cinematica.py / dinamica.py            │  │ • circuits/units.py (SI coherente)│
│ • termodinamica.py       │  │ • circuits/gum.py (incertidumbres)│
│ • electrostatica.py / camp_magnetic.py   │  └──────────────────────────┘
│ • vibracions_ones_optica.py / optica_ondulatoria.py        │
│ • cuantica_estat_solid.py     │
└──────────────┬───────────┘
               │
┌──────────────▼─────────────────────────────────────────┐
│                 MOTOR MATEMÁTICO BASE                  │
│       src/academic_core/domain/circuits/mathlab     │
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
peticion = PeticionFisica(
    operacion="calculadora_schrodinger_pou_i_tunel",
    entrada={  # muestra canónica de muestras.py
        "masa_particula_kg": 9.1093837015e-31,
        "ancho_pozo_nm": 1.0,
        "nivel_n": 2,
        "v0_barrera_ev": 4.0,
        "e_particula_ev": 1.5,
        "ancho_barrera_nm": 0.3,
    },
)
resultado = calcular(peticion)
```

El objeto devuelto (`ResultadoFisica`, en `contrato.py`) contiene:
* `operacion`: identificador único de la calculadora.
* `valores` y `unidades`: magnitudes calculadas y sus unidades, por clave.
* `sello`: veredicto de validación cruzada (`VERIFIED`, `NUMERIC_ONLY`, `DISCREPANT`).
* `hipotesis`: lista de tuplas con las condiciones físicas evaluadas (`("regimen_no_relativista", "aplica")`).
* `traza`: desglose paso a paso indicando la ley física y la justificación.
* `grafica`, `avisos` y `version`: gráfica asociada si la hay, avisos y versión del contrato (`CONTRACT_VERSION`).
La petición (`PeticionFisica`) admite además `convenciones` y `nivel_detalle`.

---

## 5. Decisiones de Diseño Formales (Aprobadas)

* **D1 (Dependencias):** El laboratorio de física reside en `src/academic_core/domain/circuits/physics/` y consume el motor de `mathlab` para cálculo numérico y simbólico. MathLab nunca importa física.
* **D2 (Constantes físicas normalizadas):** Se utiliza un catálogo centralizado de constantes físicas CODATA 2022 ($c$, $\hbar$, $e$, $m_e$, $m_p$, $k_B$, $\varepsilon_0$, $\mu_0$, $G$, $N_A$, $R$) con precisión arbitraria / Fraction donde sea exacto por definición en el SI.
* **D3 (Doble camino de verificación):** Toda operación física implementa un segundo camino obligatorio:
  * Leyes de conservación de magnitudes conjugadas ($E, \vec{p}, \vec{L}$).
  * Relaciones de reciprocidad y teoremas de simetría.
  * Integración numérica independiente frente a soluciones cerradas.
* **D4 (Acceso por interfaz y consola):** El laboratorio expondrá su catálogo en la UI en la ruta `learn/physics` (`Route("learn/physics", "learn", "Física", "physics")` en `ui/routes.py`) y todas sus operaciones se registrarán en el despachador de contratos central para invocación por programa o tests.
* **D5 (Extensibilidad por material del usuario):** La arquitectura queda preparada para incorporar los apuntes, exámenes y guías docentes específicos que proporcione el usuario, garantizando trazabilidad y tests dorados página a página.

---

| Fase | Ámbito temático | Entregables clave |
|---|---|---|
| **PH-0** | Fundaciones y Constantes | Módulo de constantes CODATA, infraestructura de contrato y enlace con `units.py`. (**Completada**) |
| **PH-1.A** | Física de una partícula (UPC Tema A) | 21 calculadoras operativas: cinemática 1D/2D/3D, componentes intrínsecas, sistemas no inerciales, leyes de Newton, momento cinético y fuerzas centrales, trabajo, potencia y potencial, oscilador simple, amortiguado y forzado con impedancia mecánica, y metrología experimental. (**Implementada y Certificada al 100%**) |
| **PH-1.B** | Sistemas de partículas y sólido rígido (UPC Tema B) | 14 calculadoras operativas: centro de masas discreto y continuo, teorema de König (L y Ek), masa reducida, momentos de inercia canónicos, teorema de Steiner, ruedas compuestas, rodadura sin deslizar (rueda traccionada, billar, rampa) y colisiones 1D/slingshot. (**Implementada y Certificada al 100%**) |
| **PH-2** | Termodinámica y Mecánica Estadística (UPC Tema C) | 14 calculadoras operativas: equilibrio térmico y principio cero, conducción de Fourier (paredes y transitorio cilíndrico), radiación de Stefan-Boltzmann, ley de Wien, convección de Newton, gases ideales (Clapeyron vs Boltzmann), equipartición y calores específicos, procesos cuasiestáticos IUPAC, ciclo de Carnot y Clausius, entropía analítica, entropía de Boltzmann ($S = k_B \ln\Omega$), y distribuciones de Maxwell-Boltzmann de velocidades y energías con barrera de potencial. (**Implementada y Certificada al 100%**) |
| **PH-3.A** | Electrostática y Capacidad (Tipler Cap. 23-24) | 13 calculadoras operativas: cambio de base ortonormal cilíndricas/esféricas con matrices $T$, dipolo eléctrico, superposición de potencial de cargas discretas con gradiente numérico, energía de ensamblado, potencial de distribuciones continuas canónicas, equilibrio de esferas conductoras, ruptura dieléctrica de Van der Graaff, geometrías canónicas de capacidad, energía/densidad/fuerza entre placas, asociaciones serie/paralelo, reconexión con disipación Joule, dieléctricos y cargas ligadas $\sigma_b$, e indicador capacitivo de combustible. (**Implementada y Certificada al 100%**) |
| **PH-3.B** | Corriente Continua y Circuitos (Tipler Cap. 25) | 8 calculadoras operativas: velocidad de deriva y densidad de corriente microscópica, resistencia geométrica y coeficiente térmico, balance de fem real y potencia de baterías con autonomía en Ah, máxima transferencia de potencia, redes serie/paralelo/divisor con carga/escala infinita, resolución multirrama por Kirchhoff (Millman/KCL/KVL con Tellegen), transitorio RC con teorema del 50%-50%, y adaptación de galvanómetros a amperímetro/voltímetro. (**Implementada y Certificada al 100%**) |
| **PH-3.C** | Campo Magnético y Fuerza de Lorentz (Tipler Cap. 26) | 7 calculadoras operativas: fuerza de Lorentz sobre partícula y conductor con ortogonalidad estricta $\vec{F}\cdot\vec{v}\equiv 0$, movimiento helicoidal y ciclotrón, selector de velocidades de Wien, experimento de Thomson de relación $q/m$ del electrón, espectrómetro de masas y separación de isótopos, acelerador ciclotrón (resonancia y $K_{\max}$), y momento dipolar magnético con efecto Hall y cuanto de Hall $R_{K-90}$. (**Implementada y Certificada al 100%**) |
| **PH-3.D** | Fuentes del Campo Magnético y Ley de Ampère (Tipler Cap. 27) | 7 calculadoras operativas: ley de Biot-Savart para cargas y elementos de corriente, espira circular en eje y bobina de Helmholtz ($d^2B/dz^2=0$), segmento finito, hilo infinito, espira cuadrada y polígono regular de $N$ lados, fuerza entre conductores paralelos y balanza de corriente, ley de Ampère en geometrías simétricas (cilindro interior/exterior, toroide, lámina), solenoide axial finito/infinito con factor 1/2 en extremos, y magnetismo en la materia (Curie y Meissner superconductor). (**Implementada y Certificada al 100%**) |
| **PH-3.E** | Inducción Magnética y Circuitos RL (Tipler Cap. 28) | 7 calculadoras operativas: ley de Faraday-Lenz y campo eléctrico inducido no conservativo, varilla móvil en raíles con frenado exponencial y disipación Joule $\frac{1}{2}mv_0^2$, alternador de espira giratoria e impulso de flujo $\Delta\Phi/R$, autoinducción canónica (solenoide, toroide rectangular, coaxial), inductancia mutua y acoplamiento $k=r_1/r_2$, densidad de energía electromagnética integrada, y transitorio RL con conservación disipativa $\frac{1}{2}LI_0^2$ y fluxón $\Phi_0 = h/(2e)$. (**Implementada y Certificada al 100%**) |
| **PH-3.F** | Ecuaciones de Maxwell y Ondas Electromagnéticas (Tipler Cap. 30) | 7 calculadoras operativas: corriente de desplazamiento de Maxwell e inducción $B(r)$ en condensador, sistema integral de las 4 ecuaciones y deducción de $c = 1/\sqrt{\mu_0\varepsilon_0}$, relaciones de onda plana EM ($E=cB$, dispersión y polarización), vector de Poynting con equipartición $u_e == u_m$, presión de radiación y propulsión fotónica/solar, y antena dipolar oscilante (patrón $\sin^2\theta/r^2$ y potencia de Larmor), y operadores diferenciales de Maxwell (divergencia, rotacional, clasificación solenoidal/conservativa y densidad asociada $\rho=\varepsilon_0\vec{\nabla}\cdot\vec{E}$). (**Implementada y Certificada al 100%**) |
| **PH-3.G** | Medis Dielèctrics i Magnètics en la Matèria (M. Net & Exàmens UPC) | 7 calculadoras operativas: condensador multicapa con $D=\sigma_f$ y $\sigma_b$, corteza dieléctrica esférica con carga puntual central y cargas de polarización, condensador con placa metálica intermedia $t=d/2$ (régimen $Q=\text{cte}$ vs $V=\text{cte}$ y fuerza de succión $F_x$), conductores bimetálicos en paralelo (coaxial Ni/Cu) y serie, cable coaxial con energía magnética interna/gap e inductancia, cable coaxial con vector de Poynting entrante radial balanceando Joule $I^2 R$, y cilindro con corriente azimutal variable $j_s(t)=at$ con Poynting entrante balanceando $dU_m/dt$. (**Implementada y Certificada al 100%**) |
| **PH-3.H** | Problemes Canònics d'Exàmens Oficials UPC (Parcials i Finals 2019–2025) | 8 calculadoras operativas: esferas conductoras concéntricas con puesta a tierra ($V_1=0 \implies Q_1'$) y energía disipada, densidades de volumen radiales no uniformes $\rho(r)=ar^n$ ($n=1,2$) con energía de formación $U$, densidades lineales no uniformes en arcos $\lambda=a\sin(\theta/2), a\sin(\theta/4)$ y varillas en U, potencial polinómico 3D con campo $\vec{E}$, laplaciano de Poisson y flujo de Gauss en cubo, hilo indefinido y espira rectangular coplanaria con fuerza e inductancia mutua, solenoide con espira interior acoplada fija o giratoria, espira poligonal regular de $n$ lados bajo Biot-Savart con límite circular de L'Hôpital $n\to\infty$, y onda electromagnética plana funcional arbitraria $f(\alpha x - \beta t)$ bajo Maxwell. (**Implementada y Certificada al 100%**) |
| **PH-3.I** | Electromagnetismo Aplicado, Régimen Pulsado y Fotónica (ETSETB - UPC) | 10 calculadoras operativas: transformación de campos en bases curvilíneas (CAR/CYL/SPH), descomposición ortogonal, parámetros de pulso y FWHM (Gauss, Sech, Sech^2) con potencias y fluencias, onda plana en dirección 3D arbitraria y retardos en matrices de sensores, lámina de corriente de Hertz y osciloscopio multicanal, incidencia normal en interfaz dieléctrica y coeficientes de Fresnel, múltiples reflexiones en slab dieléctrico (Fabry-Pérot pulsado), radar/sonar pulsado con atenuación y alcance no ambiguo, calentamiento térmico por pulso electromagnético, y triangulación geométrica de radar por rayo directo y reflejado en el suelo. (**Implementada y Certificada al 100%**) |
| **PH-3.J** | Análisis Espectral de Ondas Planas y Régimen Continuo CW (ETSETB - UPC) | 12 calculadoras operativas: transformaciones fasor <-> temporal y Poynting medio, longitud/número de onda en bandas espectrales y efecto dieléctrico, onda plana 1D armónica en aire/dieléctrico (P2.3, P2.4), onda plana 3D compleja con transversales $D=-j\sqrt{2}$ (P2.5), inversión paramétrica de $a, b, c$ y potencia $E_0=336.3\text{ mV/m}$ (P2.6), ondas en dieléctrico $n=2$ a 300/150 MHz (P2.7, P2.8), ajuste de potencia a impedancia intrínseca (P2.9), orientación por tríada ortogonal $\hat{k}=\hat{e}\times\hat{h}$ con $H_0=0.13\text{ A/m}$ (P2.10), flujo de potencia en aperturas finitas y extracción de campo $E_0=5\text{ V/m}$ (P2.11), reconstrucción geométrica bajo ligaduras de ángulo $\pi/3$ y polarización (P2.12), fijación de polarización compleja $A=j 2/\sqrt{3}$ por contorno temporal instantáneo (P2.13), y criterio de onda plana vs difracción de Huygens-Rayleigh (Sec. 2.3). (**Implementada y Certificada al 100%**) |
| **PH-4** | Ondas Mecánicas y Óptica | Ondas en cuerdas y acústica, matrices paraxiales ABCD, interferencia de Young, difracción y polarización. (**Implementada y auditada en §7**; véanse §7.18, §7.19, §7.20 y §7.29.) |
| **PH-5** | Cuántica y Estado Sólido | Radiación de cuerpo negro (Planck), efecto fotoeléctrico, Schrödinger 1D (pozo y efecto túnel) y bandas/Fermi en semiconductores. (**Implementada y auditada en §7**; véanse §7.21 y §7.30.) |

---

## 7. Estado de Implementación — Física General y Aplicada (fases PH-1 a PH-5 y motores generales de §7.15 a §7.30)

Auditado mediante `academic_core.domain.circuits.physics.audita_laboratorio_fisica()`: **198 operaciones comprobadas, 0 fallos (`certifica: True`)**, verificado el 2026-12-11 ejecutando la auditoría. Son las operaciones registradas en `OPERACIONES` contrastadas con su muestra canónica; no constituye una prueba de corrección general..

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
Consulte el catálogo formal detallado de convocatorias, teoremas de examen y especificación de gráficas en [`PHYSICS_EXAMS_UPC.md`](PHYSICS_EXAMS_UPC.md).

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
| `atwood_con_inercia_polea` | `solido_rigido.py` | Máquina de Atwood con polea masiva $M_p$ y radio $R$: $a = \frac{m_2 - m_1}{m_1 + m_2 + M_p/2}g$, tensiones asimétricas $T_1 \ne T_2$ y $\omega(h)$ | Método newtoniano acoplado $\tau = I\alpha$ vs balance de energía $\Delta E_k = W_{\text{peso}}$ | Examen 01/07/2019 |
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

### 7.6 Catálogo de Operaciones — Parte 5: Corrent Continu i Circuits (Tipler Cap. 25, 8 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Tipler Vol. 2 |
|---|---|---|---|---|
| `velocitat_deriva_densitat_corrent` | `corrent_continu.py` | Velocitat de deriva $v_d = I / (n q A)$, densitat superficial de corrent $J = n q v_d$ i temps de col·lisió de Drude | Balanç estricte de càrrega total transportada en el temps $Q = \int I dt \equiv n q A v_d t$ | Exemple 25.1 |
| `resistencia_geometria_temperatura` | `corrent_continu.py` | Llei de Pouillet $R = \rho L/A$, variació tèrmica lineal $\rho(T) = \rho_0 [1 + \alpha(T-T_0)]$, camp microscòpic $\vec{E} = \rho \vec{J}$ | Llei d'Ohm microscòpica $\vec{J} = \sigma \vec{E}$ vs macroscòpica $V = I R$ | Exemples 25.2, 25.3 |
| `balanc_potencia_fem_bateria` | `corrent_continu.py` | Bateria real amb fem $\mathcal{E}$ i resistència interna $r$: $I = \mathcal{E}/(R+r)$, tensió en borns $V_b = \mathcal{E} - Ir$, balanç $P_{\text{quim}} = P_{\text{ext}} + P_{\text{int}}$, autonomia en Ah | Coincidència de caiguda exterior $V_b \equiv I R$ i balanç estricte de potència | Exemples 25.4, 25.5 |
| `maxima_transferencia_potencia` | `corrent_continu.py` | Teorema d'adaptació d'impedàncies: potència màxima transferida a la càrrega quan $R = r$, $P_{\max} = \mathcal{E}^2 / (4r)$, rendiment del 50% | Condició d'òptim estacionari $dP/dR = \mathcal{E}^2(r-R)/(R+r)^3 \equiv 0$ | Exemple 25.7 |
| `associacio_resistencies_xarxes` | `corrent_continu.py` | Xarxes resistives: sèrie ($R_{eq} = \sum R_i$), paral·lel ($1/R_{eq} = \sum 1/R_i$), divisor de tensió amb efecte de càrrega $R_L$, i escala infinita auto-similar | Equivalent de Thévenin per a divisor amb càrrega vs equació de punt fix $R_{eq} = R_1 + \frac{R_2 R_{eq}}{R_2 + R_{eq}}$ | §25.4, Problema 88 |
| `lleis_kirchhoff_malles_nusos` | `corrent_continu.py` | Resolució de xarxes multirrama: Teorema de Millman per a nucs (KCL) i equacions de malles (KVL) | Balanç de conservació de potència de Tellegen $\sum \mathcal{E}_k I_k \equiv \sum I_k^2 R_k$ i tancament KVL | Exemple 25.16, Fig. 25.32 |
| `transitori_circuit_rc_carrega_descarrega` | `corrent_continu.py` | Càrrega $Q(t) = C\mathcal{E}(1-e^{-t/\tau})$ i descàrrega $Q(t) = Q_0 e^{-t/\tau}$ amb $\tau = RC$, corrent $I(t)$ i balanç energètic | Teorema de conservació del 50%-50% independent de $R$: $W_{\text{Joule}} = \frac{1}{2}C\mathcal{E}^2 \equiv U_C$ | Exemples 25.19, 25.20 |
| `adaptacio_galvanometre_amperimetre_voltimetre` | `corrent_continu.py` | Ampliació d'escala de galvanòmetre: amperímetre amb resistència shunt $R_p = \frac{I_{fs} R_g}{I_{\max} - I_{fs}}$, voltímetre amb sèrie $R_s = \frac{V_{\max}}{I_{fs}} - R_g$, sensibilitat en $\Omega/\text{V}$ | Divisió de corrent en paral·lel vs divisió de tensió en sèrie | Exemples 25.22, 25.23 |

### 7.7 Catálogo de Operaciones — Parte 6: Camp Magnètic i Força de Lorentz (Tipler Cap. 26, 7 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Tipler Vol. 2 |
|---|---|---|---|---|
| `forca_lorentz_particula_i_fil` | `camp_magnetic.py` | Força de Lorentz $\vec{F} = q(\vec{v}\times\vec{B})$ sobre càrrega mòbil i $\vec{F} = I(\vec{L}\times\vec{B})$ sobre segment conductor en 3D | Ortogonalitat estricta $\vec{F}\cdot\vec{v} \equiv 0$ (treball nul i energia cinètica constant) | Exemples 26.1, 26.2 |
| `moviment_carrega_camp_magnetic` | `camp_magnetic.py` | Trajectòria helicoïdal en camp magnètic uniforme: radi de ciclotró $r = \frac{m v_\perp}{q B}$, període $T = \frac{2\pi m}{q B}$, pas d'hèlix $p = v_\parallel T$ | Condició d'equilibri de força centrípeta newtoniana $m v_\perp^2 / r \equiv q v_\perp B$ | Exemples 26.3, 26.4 |
| `selector_velocitats_wien` | `camp_magnetic.py` | Camps creuats $\vec{E} \perp \vec{B}$: velocitat seleccionada $v = E/B$ per a trajectòria sense deflexió | Anul·lació vectorial estricta de la força neta $\vec{F}_e + \vec{F}_m = q(\vec{E} + \vec{v}\times\vec{B}) \equiv \vec{0}$ | Exemple 26.5 |
| `experiment_thomson_relacio_qm` | `camp_magnetic.py` | Experiment de J.J. Thomson per a mesura de $q/m$ de l'electró: deflexió transversal per camp $\vec{E}$ i compensació amb $\vec{B}$ | Cinemàtica combinada de deflexió parabòlica a plaques i deriva rectilínia a pantalla | Exemple 26.6 |
| `espectrometre_masses_separacio_isotops` | `camp_magnetic.py` | Espectròmetre de masses tipus Bainbridge: acceleració electrostàtica $\Delta V$, radi de trajectòria circular $r = \frac{1}{B}\sqrt{\frac{2m\Delta V}{q}}$, separació de traces $\Delta x = 2(r_2 - r_1)$ | Conservació d'energia electrostàtica $q\Delta V = \frac{1}{2}m v^2$ acoblada a la dinàmica de Lorentz | Exemple 26.7 |
| `ciclotro_energia_i_frequencia` | `camp_magnetic.py` | Accelerador ciclotró: freqüència de ressonància de ciclotró $f = \frac{q B}{2\pi m}$, energia cinètica màxima a radi d'extracció $R$: $K_{\max} = \frac{q^2 B^2 R^2}{2m}$, nombre d'espiren de pas | Equivalència de treball electrostàtic acumulat $K_{\max} = 2 N_{\text{voltes}} q \Delta V_{\text{gap}}$ | Exemple 26.8 |
| `moment_dipolar_magnetic_i_efecte_hall` | `camp_magnetic.py` | Parell sobre espira $\vec{\tau} = \vec{\mu}\times\vec{B}$ amb $\vec{\mu} = N I A \hat{n}$, energia potencial $U = -\vec{\mu}\cdot\vec{B}$, tensió de Hall $V_H = \frac{I B}{n q t}$ i quàntic de Hall de Von Klitzing $R_{K-90}$ | Treball mecànic de rotació del dipol $W = \int \tau d\theta \equiv -\Delta U$ i equilibri transversal de camp elèctric de Hall $E_H = v_d B$ | Exemples 26.9, 26.11 |

### 7.8 Catálogo de Operaciones — Parte 7: Fonts de Camp Magnètic i Llei d'Ampère (Tipler Cap. 27, 7 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Tipler Vol. 2 |
|---|---|---|---|---|
| `biot_savart_carrega_i_element_corrent` | `fonts_camp_magnetic.py` | Camp magnètic de càrrega puntual mòbil $\vec{B} = \frac{\mu_0}{4\pi}\frac{q\vec{v}\times\hat{r}}{r^2}$ i element de corrent filiforme $d\vec{B} = \frac{\mu_0}{4\pi}\frac{I d\vec{l}\times\hat{r}}{r^2}$ | Consistència de la llei de Biot-Savart amb el producte vectorial euclidià | Exemples 27.1, 27.2 |
| `espira_circular_i_bobina_helmholtz` | `fonts_camp_magnetic.py` | Camp sobre l'eix d'espira circular $B_z(z) = \frac{\mu_0 I R^2}{2(R^2+z^2)^{3/2}}$, límit dipolar llunyà $B_z \approx \frac{\mu_0 \mu}{2\pi z^3}$, configuració d'Helmholtz a separació $d=R$ amb camp uniforme $B = \left(\frac{4}{5}\right)^{3/2}\frac{\mu_0 N I}{R}$ | Comprovació de l'anul·lació de la segona derivada de camp axial a la bobina d'Helmholtz $\frac{d^2 B}{dz^2}\Big|_{z=R/2} \equiv 0$ | Exemples 27.3, 27.4 |
| `camp_fil_rectilini_i_espira_poligonal` | `fonts_camp_magnetic.py` | Segment de corrent finit $B = \frac{\mu_0 I}{4\pi R}(\sin\theta_2 - \sin\theta_1)$, fil infinit $B = \frac{\mu_0 I}{2\pi R}$, espira quadrada $B = \frac{2\sqrt{2}\mu_0 I}{\pi L}$, polígon regular de $N$ costats | Límit continu del polígon regular $N \to \infty \implies B_{\text{centre}} \to \frac{\mu_0 I}{2R_{\text{inscrit}}}$ | Exemple 27.5, Problema 65 |
| `forca_entre_fils_paral_lels_i_balanca_corrent` | `fonts_camp_magnetic.py` | Força per unitat de longitud $dF/dl = \frac{\mu_0 I_1 I_2}{2\pi d}$, definició històrica de l'Amper SI, balança de corrent en equilibri gravitatori $mg = \frac{\mu_0 I^2 L}{2\pi d}$ | Tercera llei de Newton de reciprocitat magnètica $\vec{F}_{1\to 2} \equiv -\vec{F}_{2\to 1}$ | Exemples 27.6, 27.7 |
| `llei_ampere_geometries_simetriques` | `fonts_camp_magnetic.py` | Llei d'Ampère $\oint \vec{B}\cdot d\vec{l} = \mu_0 I_{\text{enc}}$ per a cilindre conductor massís interior/exterior ($B_{int} \propto r, B_{ext} \propto 1/r$), toroide rectangular i làmina infinita de corrent | Continuïtat estricta del camp a la frontera $r = R$ i coincidència amb el Teorema de Stokes diferencial | Exemples 27.8, 27.9 |
| `solenoide_camp_interior_i_extrems` | `fonts_camp_magnetic.py` | Solenoide finit sobre l'eix per integració d'angles de visió $B_z = \frac{1}{2}\mu_0 n I (\cos\theta_1 - \cos\theta_2)$, solenoide infinit $B = \mu_0 n I$, camp als extrems $B = \frac{1}{2}\mu_0 n I$ | Demostració analítica del factor d'obertura angular als extrems $\theta_1 = 0, \theta_2 = \pi/2 \implies B_{\text{extrem}} = \frac{1}{2}B_{\text{centre}}$ | Exemple 27.10 |
| `magnetisme_materia_susceptibilitat_curie` | `fonts_camp_magnetic.py` | Vector magnetització $\vec{M}$, camp auxiliar $\vec{H}$, permeabilitat relativa $K_m = 1 + \chi_m$, llei de Curie $M = C B / T$ per a paramagnetisme, diamagnetisme superconductor de Meissner $\chi_m = -1$ | Relació d'estat macroscòpica $\vec{B} = \mu_0(\vec{H} + \vec{M}) \equiv \mu_0 K_m \vec{H}$ | Exemples 27.12, 27.13 |

### 7.9 Catálogo de Operaciones — Parte 8: Inducció Magnètica i Circuits RL (Tipler Cap. 28, 7 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Tipler Vol. 2 |
|---|---|---|---|---|
| `llei_faraday_camp_induit_no_conservatiu` | `induccio_magnetica.py` | Llei de Faraday-Lenz $\mathcal{E} = -d\Phi_m / dt$, camp elèctric no conservatiu induït en cilindre circular $E_{nc}(r) = \frac{r}{2}\frac{dB}{dt}$ (interior) i $E_{nc}(r) = \frac{R^2}{2r}\frac{dB}{dt}$ (exterior) | Circulació directa $\oint \vec{E}\cdot d\vec{l} \equiv \mathcal{E}_{\text{ind}}$ sobre contorns concèntrics | Exemples 28.1, 28.2 |
| `fem_moviment_vareta_rails_frenat` | `induccio_magnetica.py` | Barra mòbil en rails conductors: $\mathcal{E} = B l v$, corrent induït $I = B l v / R$, força magnètica de frenada $F_m = B^2 l^2 v / R$, desacceleració exponencial $v(t) = v_0 e^{-t/\tau}$ i distància total recorreguda $x_{\max} = \frac{m R v_0}{B^2 l^2}$ | Balanç complet de dissipació tèrmica de Joule $\int_0^\infty I^2 R dt \equiv \frac{1}{2}m v_0^2$ | Exemples 28.4, 28.5 |
| `generador_corrent_altern_i_bobina_giratoria` | `induccio_magnetica.py` | Alternador elemental amb bobina giratòria a $\omega$: $\Phi_m(t) = N B A \cos(\omega t)$, fem alternada $\mathcal{E}(t) = \mathcal{E}_{\max}\sin(\omega t)$ amb $\mathcal{E}_{\max} = N B A \omega$, integració de càrrega per impuls de flux $Q = \Delta\Phi_m / R$ | Equivalència de potència mecànica aplicada i potència elèctrica generada $P_{mec} = \tau \omega \equiv \mathcal{E} I$ | Exemples 28.6, 28.7 |
| `autoinduccio_geometries_canoniques` | `induccio_magnetica.py` | Coeficient d'autoinducció $L = N\Phi/I$ per a 3 geometries: solenoide llarg $L = \mu_0 n^2 A l$, toroide de secció rectangular $L = \frac{\mu_0 N^2 h}{2\pi}\ln(b/a)$, cable coaxial per unitat de longitud $L/l = \frac{\mu_0}{2\pi}\ln(b/a)$ | Densitat d'energia magnètica integrada $\int \frac{B^2}{2\mu_0} dV \equiv \frac{1}{2} L I^2$ | Exemples 28.8, 28.9 |
| `inductancia_mutua_solenoides` | `induccio_magnetica.py` | Inductància mútua de dos solenoides coaxials llargs $M = \mu_0 n_1 n_2 \pi r_1^2 l$ (on $r_1 < r_2$), coeficient d'acoblament magnètic $k = M/\sqrt{L_1 L_2} = r_1/r_2 \le 1$ | Teorema de reciprocitat de Neumann $M_{12} \equiv M_{21}$ | Exemple 28.10 |
| `energia_densitat_magnetica_inductor` | `induccio_magnetica.py` | Energia emmagatzemada en inductor $U_m = \frac{1}{2}L I^2$, densitat d'energia volumètrica $u_m = \frac{B^2}{2\mu_0}$, densitat electromagnètica combinada $u = \frac{1}{2}\varepsilon_0 E^2 + \frac{B^2}{2\mu_0}$ | Integració temporal de potència elèctrica aportada per la font $\int_0^I L i di \equiv \frac{1}{2}L I^2$ | Exemple 28.11 |
| `transitori_circuit_rl_i_superconductivitat` | `induccio_magnetica.py` | Transitori RL: establiment de corrent $I(t) = \frac{\mathcal{E}}{R}(1 - e^{-t/\tau})$, tall/descàrrega $I(t) = I_0 e^{-t/\tau}$ amb constant de temps $\tau = L/R$, dissipació Joule total, i quàntic de flux magnètic en superconductivitat (fluxó $\Phi_0 = h/(2e)$) | Dissipació integral a la resistència $\int_0^\infty I(t)^2 R dt \equiv \frac{1}{2} L I_0^2$ | Exemples 28.12, 28.14 |

### 7.10 Catálogo de Operaciones — Parte 9: Equacions de Maxwell i Ones Electromagnètiques (Tipler Cap. 30, 7 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Tipler Vol. 2 |
|---|---|---|---|---|
| `corrent_desplacament_camp_induit_condensador` | `maxwell_ones.py` | Hipòtesi de Maxwell del corrent de desplaçament $I_d = \varepsilon_0 \frac{d\Phi_e}{dt}$ en condensador circular en càrrega: identitat $I_d \equiv I_c$, camp magnètic induït entre plaques $B(r) = \frac{\mu_0 I r}{2\pi R^2}$ ($r \le R$) i $B(r) = \frac{\mu_0 I}{2\pi r}$ ($r \ge R$) | Llei d'Ampère-Maxwell generalitzada $\oint \vec{B}\cdot d\vec{l} = \mu_0(I + I_d)$ | Exemples 30.1, 30.2 |
| `equacions_maxwell_sistema_integral` | `maxwell_ones.py` | Les 4 equacions de Maxwell en forma integral (Gauss elèctric, Gauss magnètic, Faraday-Lenz, Ampère-Maxwell) i predicció de la velocitat de la llum $c = 1/\sqrt{\mu_0 \varepsilon_0}$ | Consistència dimensional i numèrica exacta de $c$ amb el valor CODATA del SI ($299\,792\,458\text{ m/s}$) | §30.1, Taula 30.1 |
| `ona_electromagnetica_plana_relacions` | `maxwell_ones.py` | Ona plana en buit o dielèctric: relació fonamental $E = c B$ ($E = v B$), relació de dispersió $\omega = v k$, longitud d'ona $\lambda = v / f$, índex de refracció $n = \sqrt{\kappa_e}$, estats de polarització (lineal, circular dreta/esquerra) | Coincidència de l'equació d'ona de d'Alembert $\frac{\partial^2 E}{\partial x^2} - \frac{1}{c^2}\frac{\partial^2 E}{\partial t^2} = 0$ | Exemples 30.3, 30.4 |
| `vector_poynting_i_intensitat` | `maxwell_ones.py` | Flux d'energia electromagnètica pel vector de Poynting $\vec{S} = \frac{1}{\mu_0}(\vec{E}\times\vec{B})$, intensitat mitjana $I = \langle S \rangle = \frac{E_{\max}^2}{2\mu_0 c} = u_{av} c$, densitat d'energia mitjana $u_{av}$ | Teorema d'equipartició energètica estricta de l'ona $u_e \equiv u_m = \frac{1}{2}\varepsilon_0 E_{\text{rms}}^2 = \frac{B_{\text{rms}}^2}{2\mu_0}$ | Exemples 30.5, 30.6 |
| `pressio_radiacio_i_propulsio_fotonica` | `maxwell_ones.py` | Pressió de radiació de Maxwell $P_r = \langle S \rangle / c$ (absorció completa) i $P_r = 2\langle S \rangle / c$ (reflexió perfecta), força sobre panell espacial $F = P_r A$, acceleració d'una vela solar fotònica | Teorema de conservació de l'impuls del fotó $p = E/c \implies \Delta p / \Delta t = F$ | Exemples 30.7, 30.8 |
| `antena_dipol_radiacio_i_espectre` | `maxwell_ones.py` | Radiació d'antena dipol oscil·lant: patró angular d'emissió $I(\theta, r) \propto \frac{\sin^2\theta}{r^2}$, potència total radiada de Larmor $P = \frac{\mu_0 p_0^2 \omega^4}{12\pi c}$, classificació de l'espectre electromagnètic, detecció per antena de quadre | Integració angular sobre l'esfera completa $\int_0^{2\pi}\int_0^\pi I(\theta) r^2 \sin\theta d\theta d\phi \equiv P_{\text{Larmor}}$ | Exemple 30.9, Problema 45 |
| `operadors_diferencials_maxwell` | `maxwell_ones.py` | Operadors diferencials de Maxwell sobre un camp vectorial $\vec{A}$: divergència $\vec{\nabla}\cdot\vec{A}$, rotacional $\vec{\nabla}\times\vec{A}$, classificació solenoidal ($\vec{\nabla}\cdot\vec{A}=0$) i conservativa ($\vec{\nabla}\times\vec{A}=\vec{0}$), densitat de càrrega associada $\rho=\varepsilon_0\vec{\nabla}\cdot\vec{E}$ i flux sobre un cub | Teorema de la divergència: $\iiint \vec{\nabla}\cdot\vec{A}\,dV = \oiint \vec{A}\cdot d\vec{S}$ | M. Net Cap. 5, P1, P3, P6 |

### 7.11 Catálogo de Operaciones — Parte 10: Medis Dielèctrics i Magnètics en la Matèria (M. Net & Exàmens UPC, 7 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Material / Exàmens UPC |
|---|---|---|---|---|
| `condensador_multicapa_dielectrics` | `medis_dielectrics_magnetics.py` | Condensador plano con dieléctricos múltiples adyacentes: desplazamiento uniforme $D = \sigma_f$, discontinuidad de campo $E_i = D/\varepsilon_i$, cargas ligadas $\sigma_b$ en bornes e interfaces, y perfil de potencial a trozos $V(x)$ | Capacidad equivalente en serie $1/C_{eq} = \sum d_i/(\varepsilon_{ri}\varepsilon_0 A)$ vs balance $Q = C_{eq} V$ | Final 2024 P2, M. Net Cap 6 P1-P3 |
| `escorca_dielectrica_carrega_puntual` | `medis_dielectrics_magnetics.py` | Corteza dieléctrica esférica ($\varepsilon_r$) con carga central puntual $Q$: vector desplazamiento $D(r)$, campo eléctrico $E(r)$, vector polarización $P(r)$, densidades superficiales de carga ligada $\sigma_b(R_1), \sigma_b(R_2)$, carga ligada total nula ($Q_{b,\text{tot}} \equiv 0$) y capacidad del sistema | Teorema de Gauss para $\vec{D}$ vs balance de carga de polarización neta en dieléctrico neutro | Final 2023 P6, Final 2021 P6, M. Net Cap 6 P4, P5 |
| `condensador_amb_placa_conductora_intermitja` | `medis_dielectrics_magnetics.py` | Condensador plano con placa metálica intermedia ($t = d/2$): régimen aislado ($Q = \text{cte}$) vs régimen conectado a batería ($V = \text{cte}$), capacidad $C(x)$ para inserción parcial a profundidad $x$ y fuerza atractiva de succión $F_x$ | Trabajo virtual a carga constante $F = -(\partial U/\partial x)_Q$ vs a potencial constante $F = +(\partial U/\partial x)_V$ | Parcial 2025 P3, Parcial 2024 P4, M. Net Cap 1 P48 |
| `conductor_bimetal_lic_coaxial_paral_lel` | `medis_dielectrics_magnetics.py` | Conductores bimetálicos (Ni/Cu) en paralelo (cilindros coaxiales) y en serie (secciones desiguales): campo tangencial idéntico $E = V/L$ en paralelo con densidades $j = \sigma E$, reparto de corriente, resistencia equivalente y perfil $V(x)$ | Resistencia equivalente $R_{eq} = (R_1 R_2)/(R_1 + R_2)$ vs integración de Joule $I^2 R_{eq} \equiv \int \sigma E^2 dV$ | Final 2022 P2, Parcial 2020 P4, M. Net Cap 2 P4, P5 |
| `cable_coaxial_energia_magnetica_densitat` | `medis_dielectrics_magnetics.py` | Cable coaxial con alma conductora sólida: perfiles $B(r)$, densidad de energía volumétrica $u_m(r)$, energía magnética interna en el núcleo $\frac{\mu_0 I^2}{16\pi}$, en el hueco dieléctrico $\frac{\mu_0 I^2}{4\pi}\ln(b/a)$ e inductancia por unidad de longitud | Integración espacial de $u_m(r)$ frente a $U_m = \frac{1}{2}L' I^2$ deducido del flujo magnético $\Phi / I$ | Final 2021 P3, Final 2022 P4, M. Net Cap 3 P21, P31 |
| `cable_coaxial_poynting_dissipacio` | `medis_dielectrics_magnetics.py` | Tubo conductor exterior de cable coaxial con retorno de corriente: campo eléctrico óhmico $E_z = I/(\sigma 2\pi a t)$, campo magnético superficial $B_\phi(a)$, vector de Poynting entrante radialmente $\vec{S} = -\frac{EB}{\mu_0}\hat{r}$ y balance de flujo | Coincidencia exacta del flujo de Poynting integrado en la superficie lateral con la disipación Joule $I^2 R$ | Final 2024 P3, M. Net Cap 4 P17 |
| `cilindre_corrent_azimutal_faraday_poynting` | `medis_dielectrics_magnetics.py` | Cilindro infinito con corriente superficial azimutal variable $j_s(t) = at$: campo axial interior $B(t) = \mu_0 at$, campo Faraday inducido $E_\phi(r) = -\frac{\mu_0 a r}{2}$, vector de Poynting radial entrante y ritmo de acumulación magnética | Flujo superficial de $\vec{S}$ verificado rigurosamente con la derivada temporal de la energía magnética $\frac{dU_m}{dt}$ | Final 2023 P3, M. Net Cap 4 P18 |

### 7.12 Catálogo de Operaciones — Parte 11: Problemes Canònics d'Exàmens Oficials UPC (8 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Convocatoria Oficial UPC |
|---|---|---|---|---|
| `esferes_conductores_closca_connexio_terra` | `examens_upc_electromagnetisme.py` | Sistema concéntrico de esfera interior y corteza esférica (radios $R_1, R_2, R_3$): potenciales $V_1, V_2, V_3$, energía electrostática inicial $U$, puesta a tierra de la esfera interior ($V_1=0 \implies Q_1' = -Q_2 / [R_3(1/R_3 + 1/R_1 - 1/R_2)]$) y balance de disipación Joule | Ley de Coulomb por superposición de potenciales concéntricos vs integración de campo $E(r)$ de Gauss | Parcial 2022 P5, Parcial 2024 P4, Parcial 2025 P4, Final 2021 P2, Final 2024 P1 |
| `densitat_volum_no_uniforme_esfera_cilindre` | `examens_upc_electromagnetisme.py` | Distribuciones radiales no uniformes $\rho(r) = ar^n$ ($n=1,2$) en esfera sólida o corteza esférica: carga encerrada $q(r) \propto r^{n+3}$, campo por Gauss $E(r) \propto r^{n+1}$, potencial $V(r)$ por integración radial y energía de formación $U$ | Teorema de Gauss integral vs balance de energía integrada $\int \frac{1}{2}\varepsilon_0 E^2 dV$ | Parcial 2019 P2, Parcial 2022a P2, Parcial 2024 P2, Final 2023 P1 |
| `distribucio_lineal_no_uniforme_arc_varetes` | `examens_upc_electromagnetisme.py` | Distribuciones lineales en arcos circulares con densidad no uniforme $\lambda(\theta) = a\sin(\theta/2)$ y $\lambda(\theta) = a\sin(\theta/4)$, ensamblaje de tres varillas finitas en configuración de 'U' (+Q, +Q, -Q) y semicírculo uniforme | Integración directa de Coulomb en componentes cartesianas vs relaciones de simetría y producto escalar | Parcial 2019 P1, Parcial 2022 P2, Parcial 2024 P1, Parcial 2025 P1, Final 2021 P1 |
| `potencial_polinomic_i_flux_cub` | `examens_upc_electromagnetisme.py` | Potencial electrostático polinómico 3D $V(x,y,z)$, campo $\vec{E} = -\vec{\nabla}V$, laplaciano $\nabla^2 V$, densidad de carga por Poisson $\rho = -\varepsilon_0 \nabla^2 V$ y flujo eléctrico a través de las caras de un cubo de lado $a$ | Teorema de la divergencia de Gauss $\iint \vec{E}\cdot d\vec{S} \equiv \iiint (\vec{\nabla}\cdot\vec{E}) dV = q_{\text{int}}/\varepsilon_0$ | Parcial 2022 P3, Parcial 2022a P3, Parcial 2024 P3, Parcial 2025 P2 |
| `fil_indefinit_espira_rectangular_forca_i_fem` | `examens_upc_electromagnetisme.py` | Hilo rectilíneo indefinido con corriente $I_1$ y espira rectangular coplanaria de lados $b \times c$: fuerza magnética neta $F = \frac{\mu_0 I_1 I_2 c b}{2\pi a(a+b)}$ (atractiva/repulsiva), coeficiente de inductancia mutua $M = \frac{\mu_0 c}{2\pi}\ln\left(\frac{a+b}{a}\right)$ y fem inducida | Tercera Ley de Newton de reciprocidad magnética vs teorema de Ampère y flujo de Biot-Savart | Final 2021 P5, Final 2023 P4 |
| `solenoide_amb_espira_giratoria_acoblament` | `examens_upc_electromagnetisme.py` | Solenoide largo con espira interior inclinada a ángulo $\alpha$ o girando a velocidad angular $\omega$: flujo magnético $\Phi_m(\alpha)$, inductancia mutua $M(\alpha) = \frac{\mu_0 N_1 N_2 A}{L}\cos\alpha$, fem alterna inducida y par resistente mecánico | Teorema de reciprocidad de Neumann $M_{12} \equiv M_{21}$ vs potencia eléctrica disipada $\mathcal{E} I \equiv \tau \omega$ | Final 2021 P4, Final 2022 P5, Final 2024 P4 |
| `espira_poligonal_regular_biot_savart` | `examens_upc_electromagnetisme.py` | Espira conductora con forma de polígono regular de $n$ lados inscrita en radio $R$: campo en el centro $B_n = \frac{\mu_0 I}{2\pi R} n\tan(\pi/n)$, caso canónico del hexágono regular $B_6 = \frac{\sqrt{3}\mu_0 I}{\pi R}$, y límite asintótico continuo de L'Hôpital $n\to\infty \implies \frac{\mu_0 I}{2R}$ | Ley de Biot-Savart tramo a tramo vs límite circular analítico por desarrollo en serie de Taylor | Final 2023 P2 |
| `ona_electromagnetica_propagacio_arbitraria` | `examens_upc_electromagnetisme.py` | Onda electromagnética plana con perfil funcional arbitrario $B_0 f(\alpha x - \beta t)\hat{z}$: relación de dispersión de Maxwell $\beta/\alpha = c = 1/\sqrt{\mu_0\varepsilon_0}$, campo eléctrico transversal $\vec{E}$, vector de Poynting instantáneo $\vec{S}$ y transporte de energía | Ecuación de onda diferencial de d'Alembert $\frac{\partial^2 B}{\partial x^2} - \frac{1}{c^2}\frac{\partial^2 B}{\partial t^2} \equiv 0$ | Final 2023 P5, Final 2024 P5 |

### 7.13 Catálogo de Operaciones — Parte 12: Electromagnetismo Aplicado, Régimen Pulsado y Fotónica (10 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Material ETSETB - UPC |
|---|---|---|---|---|
| `transformacio_camps_coordenades_curvilinies` | `ones_electromagnetiques_pulsades.py` | Transformación ortonormal de campos vectoriales entre coordenadas cartesianas, cilíndricas y esféricas en un punto 3D | Invariancia estricta de la norma euclídea $\|A\|_{\text{orig}} \equiv \|A\|_{\text{dest}}$ | Review of Coordinate Systems, Ejercicios 1, 2, 3 |
| `descomposicio_vectorial_i_projeccio` | `ones_electromagnetiques_pulsades.py` | Descomposición de un vector $\vec{v}$ en componente paralela $\vec{p}$ y componente ortogonal $\vec{q}$ respecto a un vector director $\vec{u}$ | Ortogonalidad estricta $\vec{p}\cdot\vec{q} \equiv 0$ y suma de reconstrucción $\vec{p} + \vec{q} \equiv \vec{v}$ | Review of Coordinate Systems, Ejercicios 4, 5 |
| `ona_pulsada_parametres_i_fwhm` | `ones_electromagnetiques_pulsades.py` | Pulsos electromagnéticos temporales (Gaussiano, Sech, Sech^2): conversión entre FWHM y $T_0$, potencia de pico, potencia media, energía $U_p$, fluencia y campos de pico $E_{pk}, H_{pk}$ | Integración analítica del perfil temporal vs balance $P_{av} \equiv U_p f_{rep}$ | Topic 1, Ejemplo 2, P1.1.6, P1.1.10 |
| `ona_plana_direccio_arbitraria_i_retards` | `ones_electromagnetiques_pulsades.py` | Onda plana en dirección 3D arbitraria $\hat{u}_p$, tríada ortonormal $\hat{u}_p = \hat{u}_e \times \hat{u}_h$, campos espacio-temporales y cálculo de retardos en matrices de sensores $T_{k1} = (\vec{r}_k - \vec{r}_1)\cdot\hat{u}_p / v$ | Verificación de ortonormalidad estricta de la tríada de vectores unitarios y transversalidad electromagnética | Topic 1, Ejemplo 3, P1.1.11 |
| `lamina_corrent_emissio_ones_hertz` | `ones_electromagnetiques_pulsades.py` | Emisión bilateral de ondas planas por lámina de corriente uniforme $\vec{K}_f(t)$ en $z=0$, campos radiados hacia $z>0$ y $z<0$, y señales temporales en osciloscopio multicanal con retardo $z/c$ | Condición de contorno de discontinuidad de Ampère $\hat{z}\times(\vec{H}^+ - \vec{H}^-) \equiv \vec{K}_f(t)$ | Topic 1, P1.1.1 (Hertz idealizado) |
| `incidencia_normal_dielectric_reflexio_transmissio` | `ones_electromagnetiques_pulsades.py` | Incidencia normal de pulso plano en frontera plana entre dos medios dieléctricos: coeficientes de reflexión $\rho$ y transmisión $\tau$ de Fresnel, reflectancia $R$, transmitancia $T$ y retardo de eco | Conservación estricta de potencia y energía $R + T \equiv 1$ | Topic 1, P1.1.8, P1.1.9 |
| `multiples_reflexions_slab_dielectric` | `ones_electromagnetiques_pulsades.py` | Múltiples reflexiones y transmisiones sucesivas de pulsos en una lámina dieléctrica de grosor $d$ e índice $n$ (trenes de ecos con retardo $2T_m = 2dn/c$) | Coherencia en coeficientes cruzados $\rho_{10} \equiv -\rho_{01}$ y $1 - \rho_{01}^2 \equiv \tau_{01}\tau_{10}$ | Topic 1, P1.1.7 (REAVA 2022) |
| `radar_pulsat_abast_atenuacio_i_ambiguitat` | `ones_electromagnetiques_pulsades.py` | Sistema de exploración radar/sonar pulsado con atenuación exponencial de Beer-Lambert $\alpha$ (Np/m): alcance máximo $L_{\max}$ condicionado por el umbral de energía $U_{\min}$ y frecuencia máxima no ambigua $f_{\max}$ | Recálculo de la energía residual tras el recorrido de ida y vuelta verificando $U_{rx}(L_{\max}) \equiv U_{\min}$ | Topic 1, P1.1.2 |
| `escalfament_termic_pols_electromagnetic` | `ones_electromagnetiques_pulsades.py` | Calentamiento de un volumen cilíndrico de líquido por absorción de energía de pulso electromagnético ($\Delta T = 1^\circ\text{C}$): balance calorimétrico $Q = m c_e \Delta T$ y amplitud de campo requerida | Integración temporal del flujo de Poynting frente a la energía térmica absorbida por calorimetría | Topic 1, Ejemplo 1, P1.1.4 |
| `triangulacio_radar_directe_i_reflexio_terra` | `ones_electromagnetiques_pulsades.py` | Triangulación y localización geométrica de aeronave $(H_A, L_A)$ a partir del retardo temporal $\Delta T$ entre el rayo directo y el rayo reflejado en el plano del suelo | Reconstrucción analítica de la diferencia de caminos $c \Delta T \equiv (L_{TS} + L_{SA}) - L_{TA}$ | Topic 1, P1.1.12 (Examen Final 2026) |

### 7.14 Catálogo de Operaciones — Parte 13: Análisis Espectral de Ondas Planas y Régimen Continuo CW (ETSETB - UPC, 12 calculadoras)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ref. Material ETSETB - UPC |
|---|---|---|---|---|
| `conversio_temporal_fasorial_i_poynting` | `ones_electromagnetiques_cw.py` | Transformación dual fasor $\leftrightarrow$ temporal bajo convenio $\cos\varphi = \text{Re}[e^{j\varphi}]$, $\sin\varphi = \text{Re}[-je^{j\varphi}]$, y vector de Poynting medio | Invariancia de la amplitud instantánea en origen $t=0, \vec{r}=\vec{0}$ vs suma fasorial compleja | Tema 2, P2.1 |
| `espectre_freq_i_propagacio_medi` | `ones_electromagnetiques_cw.py` | Propagación y dispersión en el vacío y medios dieléctricos a lo largo del espectro (LW, FM, UHF, SHF/microondas, luz visible) | Relación de dispersión cruzada $k_m = n k_0 \equiv \omega/v_{\text{fase}}$ | Tema 2, P2.2 |
| `ona_plana_1d_harmonico_medi` | `ones_electromagnetiques_cw.py` | Onda plana armónica 1D en aire o dieléctrico propagating en $\pm x, \pm y, \pm z$: tríada $\vec{E} = -\eta(\hat{k}\times\vec{H})$ y vector de Poynting | Balance de potencia $\frac{1}{2}\text{Re}[\vec{E}\times\vec{H}^*] \equiv \frac{1}{2}\eta H_0^2 \hat{k}$ | Tema 2, P2.3, P2.4 (Examen Nov 2020) |
| `ona_plana_3d_complexa_transversalitat` | `ones_electromagnetiques_cw.py` | Onda plana 3D con componentes complejas en dieléctrico $n$: deducción de $D$ por transversalidad $\vec{k}\cdot\vec{E} = 0$, fasor $\vec{H}$ y Poynting | Doble producto vectorial $\frac{1}{2}\text{Re}[\vec{E}\times\vec{H}^*] \equiv \frac{\|\vec{E}\|^2}{2\eta}\hat{k}$ | Tema 2, P2.5, P2.7, P2.8 |
| `inversio_parametres_ona_plana_i_potencia` | `ones_electromagnetiques_cw.py` | Inversión paramétrica de coeficientes reales $(a, b, c)$ de la envolvente y fase a partir de $\vec{k}\cdot\vec{E} = 0$, y amplitud $E_0$ por densidad de potencia | Desacoplamiento de partes real e imaginaria vs módulo del vector de Poynting promedio | Tema 2, P2.6 |
| `ona_plana_medi_permetivitat_i_potencia_ajustada` | `ones_electromagnetiques_cw.py` | Onda plana en dieléctrico $\varepsilon_r$ con densidad de potencia proporcional a la impedancia intrínseca $|\vec{\mathcal{P}}_m| = \eta/2$ | Despeje analítico $E_0 = \eta/2$ vs balance cuadrático de densidad de energía | Tema 2, P2.9 |
| `ona_plana_triada_ortogonal_camp_i_propagacio` | `ones_electromagnetiques_cw.py` | Reconstrucción de la dirección unitaria $\hat{u}_k = \hat{u}_E \times \hat{u}_H$ a partir de orientaciones fijas de $\vec{E}$ y $\vec{H}$ con verificación de $\vec{E}\cdot\vec{H}=0$ | Producto mixto ortonormal estricto y balance $E_0 = \eta_0 H_0$ | Tema 2, P2.10 |
| `flux_potencia_superficie_finita_apertura` | `ones_electromagnetiques_cw.py` | Integración del flujo de Poynting $\Phi = \iint \vec{\mathcal{P}}_m \cdot d\vec{A}$ sobre aperturas planas orientadas y extracción del campo $E_0$ | Proyección geométrica oblicua $(\hat{k}\cdot\hat{n}) A$ vs potencia electromagnética captada | Tema 2, P2.11 |
| `reconstruccio_ona_restriccions_geometriches` | `ones_electromagnetiques_cw.py` | Determinación de campos y vector $\vec{k}$ bajo ligaduras angulares (ángulo $\pi/3$ con eje $Y$) y polarizaciones nulas ($E_z=0, H_y=0$) | Anulación física de $k_z=0$ por desacoplamiento de Faraday en el plano $XY$ | Tema 2, P2.12 |
| `ona_plana_condicions_contorn_fase_i_polaritzacio` | `ones_electromagnetiques_cw.py` | Extracción del parámetro complejo de polarización $A$ a partir de la densidad de potencia y anulación instantánea $\vec{\mathcal{E}}(\vec{r}_0, t_0) = \vec{0}$ | Separación analítica de fase temporal $\omega t_0$ vs módulo de potencia $|A| = 2/\sqrt{3}$ | Tema 2, P2.13 |
| `difraccio_obertura_i_criteri_ona_plana` | `ones_electromagnetiques_cw.py` | Validez de la aproximación de onda plana frente a la difracción por apertura (criterio de Huygens-Rayleigh) | Contraste del criterio de onda plana frente a difracción de apertura | Tema 2, Sec. 2.3 |
### 7.15 Catálogo de Motores Universales — Parte 14: Ondas Electromagnéticas y Fotónica (7 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_ona_plana_general` | `ones_electromagnetiques_motor.py` | Onda plana armónica 3D en medio arbitrario, componentes complejas, transversales de Maxwell, polarización completa (Stokes), Poynting y flujo en aperturas | Doble vía analítica $\frac{1}{2}\text{Re}[\vec{E}\times\vec{H}^*] \equiv \frac{\|\vec{E}\|^2}{2\eta}\hat{u}_k$ y transversales $\vec{k}\cdot\vec{E}\equiv 0$ | Motor Universal 3D CW |
| `calculadora_polsos_electromagnetics` | `ones_electromagnetiques_motor.py` | Envolventes analíticas de pulsos (Gaussiana, Sech, Sech^2, Rectangular), FWHM a $T_0$, potencia pico/media, energía, fluencia, radar con atenuación y balances calorimétricos | Integral analítica de envolvente temporal vs balance de fluencia $F \equiv U_p / A$ | Metrología Temporal y Radar |
| `calculadora_polaritzacio_i_cascada_retardadors` | `ones_electromagnetiques_motor.py` | Estado de polarización general (elipse de polarización, parámetros de Stokes, polarización circular) y cascadas de polarizadores y retardadores ($\lambda/2$, $\lambda/4$) | Reconstrucción del estado a la salida de la cascada de Jones/Stokes frente a la entrada | Polarización y retardadores |
| `calculadora_medis_estratificats_slabs` | `ones_electromagnetiques_motor.py` | Incidencia normal en frontera y láminas dieléctricas estratificadas (slabs), coeficientes de Fresnel ($\rho, \tau$), ecos múltiples y tiempos de tránsito | Conservación estricta de energía $R + T \equiv 1$ e identidad de Stokes $1 - \rho_{01}^2 \equiv \tau_{01}\tau_{10}$ | Interfaces y Dieléctricos |
| `calculadora_emissio_superficial_corrent` | `ones_electromagnetiques_motor.py` | Radiación bilateral de ondas planas por lámina superficial de corriente $\vec{K}_f(t)$, condición de salto de Ampère y retardos en sondas espaciales | Balance de potencia radiada a ambos semiespacios $S_{\text{tot}} = 2 S^+ \equiv \frac{1}{2}\eta K_0^2$ | Radiación Hertziana |
| `calculadora_sensors_triangulacio_multicami` | `ones_electromagnetiques_motor.py` | Cinemática de frentes de onda en matrices de sensores espaciales y triangulación multicamino por principio de Fermat (camino directo + reflejado) | Reconstrucción geométrica por imágenes especulares y leyes de Fermat | TDoA y Fermat |
| `calculadora_camps_curvilinis_i_vectors` | `ones_electromagnetiques_motor.py` | Álgebra vectorial euclídea, transformaciones entre bases cartesianas, cilíndricas y esféricas, y descomposición ortogonal de Gram-Schmidt $\vec{v} = \vec{p} + \vec{q}$ | Invariancia de la norma euclídea $\|\vec{A}\|_{\text{orig}} \equiv \|\vec{A}\|_{\text{dest}}$ y ortogonalidad $\vec{p}\cdot\vec{q} \equiv 0$ | Geometría y Vectores |

### 7.16 Catálogo de Motores Universales — Parte 15: Electromagnetismo Básico e Intermedio (7 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_electrostatica_continua_simetries` | `electromagnetisme_motor.py` | Ley de Gauss para distribuciones esféricas, cilíndricas y planas con densidades radiales arbitrarias $\rho(r) = \rho_0 (r/R)^n$, campos $E(r)$, potencial $V(r)$ y energía | Integración de densidad $u_e = \frac{1}{2}\varepsilon_0 E^2$ vs trabajo electrostático total $U = \frac{1}{2}\int \rho V dV$ | Gauss y Potencial |
| `calculadora_distribucio_lineal_general` | `electromagnetisme_motor.py` | Distribuciones lineales 1D generales: arcos de circunferencia con $\lambda(\theta)=a\sin(\omega\theta+\phi_0)$ y conjuntos de varillas/segmentos en 2D/3D; campo $\vec{E}$ y potencial $V$, con $V(O)=kQ/R$ en el centro de curvatura | Cuadratura de Simpson (1000 pasos) de las integrales trigonométricas frente a las antiderivadas analíticas exactas | Arcos y varillas |
| `calculadora_potencial_camp_3d_poisson` | `electromagnetisme_motor.py` | Campos de potencial escalar 3D polinómicos $V(x,y,z)$, campo $\vec{E} = -\vec{\nabla}V$, laplaciano $\nabla^2 V$, densidad por Poisson $\rho = -\varepsilon_0 \nabla^2 V$ y flujo en prismas | Teorema de la divergencia de Gauss $\iint \vec{E}\cdot d\vec{S} \equiv \iiint (\vec{\nabla}\cdot\vec{E}) dV$ | Poisson y Divergencia |
| `calculadora_conductors_i_capacitat_general` | `electromagnetisme_motor.py` | Sistema multicapa de $N$ conductores esféricos/cilíndricos concéntricos con conexiones a tierra arbitrarias (interior, intermedia, exterior) y redistribución de cargas | Balance de energía por potenciales $U = \frac{1}{2}\sum Q_i V_i$ vs integral de campo de Gauss en cada estrato | Conductores y Tierra |
| `calculadora_magnetostatica_corrents_general` | `electromagnetisme_motor.py` | Ley de Biot-Savart para espiras poligonales regulares de $N$ lados (con paso al límite circular $N\to\infty$), acoplamiento hilo-espira rectangular y fuerzas de Lorentz | Biot-Savart segmento a segmento vs límite circular exacto de Taylor; fuerza por Lorentz vs derivada de flujo | Biot-Savart y Lorentz |
| `calculadora_induccio_i_acoblament_general` | `electromagnetisme_motor.py` | Ley de Faraday-Lenz generalizada: espiras giratorias en solenoides (fuerza electromotriz motriz y de transformador), par de frenado y transitorios RL | Equivalencia estricta entre potencia mecánica suministrada $P_{\text{mec}} = \tau \omega$ y disipación eléctrica Joule $i^2 R$ | Faraday y Transitorios |
| `calculadora_poynting_i_medis_general` | `electromagnetisme_motor.py` | Teorema de conservación de Poynting en conductores cilíndricos y coaxiales bimetálicos en paralelo (núcleo y vaina de distintas conductividades $\sigma_1, \sigma_2$) | Flujo de energía radial entrante por las paredes $\iint \vec{S}\cdot(-d\vec{A})$ coincide exactamente con el calor Joule $I^2 R$ | Teorema de Poynting |

### 7.17 Catálogo de Motores Universales — Parte 16: Mecánica Clásica y Termodinámica (6 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_cinematica_general_3d` | `clasica_motor.py` | Cinemática 1D/2D/3D con aceleraciones funcionales arbitrarias (MRUA, potencial $t^n$, armónica), tiro parabólico con gravedad y componentes intrínsecas | Diferenciación numérica finita centrada vs derivación analítica; identidad intrínseca $\|\vec{a}\|^2 \equiv a_t^2 + a_n^2$ | Cinemática 3D |
| `calculadora_dinamica_newton_general` | `clasica_motor.py` | Dinámica de Newton en planos inclinados con umbral estático de Coulomb $\mu_s N$, rozamiento cinético $\mu_k N$, masas conectadas y fuerzas externas | Criterio de estricto reposo $F_{\text{drive}} \le \mu_s N$ vs balance dinámico de aceleración $a = F_{\text{neta}} / m$ | Dinámica y Fricción |
| `calculadora_energia_pozo_potencial_general` | `clasica_motor.py` | Análisis de pozos de potencial arbitrarios $U(x)$, fuerza conservativa $F = -dU/dx$, puntos de equilibrio, estabilidad por $U''(x)$, oscilaciones armónicas y regiones permitidas | Conservación estricta de energía mecánica $E_k(x) + U(x) \equiv E$ en todos los puntos de la trayectoria | Pozos de Potencial |
| `calculadora_sistemes_particules_colisions_general` | `clasica_motor.py` | Cinemática y dinámica de $N$ partículas, centro de masas, colisiones 1D y 2D con coeficiente de restitución $e \in [0, 1]$ (elásticas, inelásticas y completamente plásticas) | Teorema de Koenig $E_k \equiv \frac{1}{2} M V_{cm}^2 + E_{k,\text{rel}}$ y conservación de momento lineal $\vec{P}_{\text{in}} \equiv \vec{P}_{\text{fin}}$ | Choques y Partículas |
| `calculadora_solido_rigido_rodadura_general` | `clasica_motor.py` | Rodadura de sólidos de revolución (cilindro, esfera sólida/hueca, aro con $I_{cm} = \beta M R^2$) en rampa inclinada, condición de rodadura pura sin deslizamiento y velocidades | Leyes dinámicas de Newton-Euler acopladas vs Teorema de Steiner sobre el Centro Instantáneo de Rotación (CIR) | Rodadura y Rotación |
| `calculadora_termodinamica_processos_cicles_general` | `clasica_motor.py` | Termodinámica de gases ideales y reales, procesos elementales (isócoro, isóbaro, isotermo, adiabático, politrópico) y ciclos cerrados (Carnot, Otto, etc.) con cálculo de rendimiento | Primer Principio estricto en ciclo cerrado $\oint dU = 0 \iff W_{\text{net}} \equiv Q_{\text{net}} = Q_{\text{in}} - Q_{\text{out}}$ | Termodinámica y Ciclos |

### 7.18 Catálogo de Motores Físicos — Parte 17: Ondas Mecánicas y Acústica (4 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_ona_mecanica_corda` | `acustica_ones.py` | Ecuación de ondas 1D en cuerdas elásticas tensas, velocidad de fase $v = \sqrt{T/\mu}$, potencia media $P_{\text{av}} = \frac{1}{2}\mu v \omega^2 A^2$ y densidad lineal de energía | Equivalencia de transporte de potencia $P_{\text{av}} = u_{\text{lineal}} \cdot v$ frente a formulación por impedancia mecánica | Ondas en Cuerdas |
| `calculadora_acustica_i_decibels` | `acustica_ones.py` | Propagación sonora adiabática de Laplace $v = \sqrt{\gamma R T / M}$, impedancia acústica $Z = \rho v$, presión acústica eficaz $p_{\text{rms}}$ y nivel sonoro en decibelios dB | Coherencia dimensional entre escala de intensidad $10\log_{10}(I/I_0)$ y escala de presión acústica $20\log_{10}(p_{\text{rms}}/p_0)$ | Acústica y Decibelios |
| `calculadora_ones_estacionaries_tubs` | `acustica_ones.py` | Modos propios y resonancias en cuerdas fijas y columnas de gas (tubos abiertos-abiertos y abiertos-cerrados), frecuencias armónicas $f_n$ y nodos | Relación fundamental $v = f_n \lambda_n$ en cada modo y cuantización de condiciones de contorno | Resonancia y Tubos |
| `calculadora_doppler_acustic` | `acustica_ones.py` | Efecto Doppler acústico en medio material para fuente y observador con velocidades relativas arbitrarias colineales | Reconstrucción por corrimiento de longitud de onda aparente en el medio $\lambda' = (v \pm v_s)/f_0$ frente a frecuencia percibida | Efecto Doppler |

### 7.19 Catálogo de Motores Físicos — Parte 18: Óptica Geométrica y Matricial ABCD (3 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_snell_reflexio_total` | `optica_geometrica_abcd.py` | Ley de Snell en interfaces dieléctricas planas, ángulo crítico $\theta_c$, reflexión total interna, reflectancia de Fresnel y desviación mínima en prismas | Conservación de energía en la frontera dieléctrica $R + T \equiv 1$ bajo condiciones de no absorción | Snell y Prismas |
| `calculadora_lents_primes_i_dioptres` | `optica_geometrica_abcd.py` | Refracción en dioptrios esféricos, fórmula del fabricante de lentes y ecuación de conjugación de Gauss $1/s' - 1/s = 1/f'$, aumento lateral y clasificación de imagen | Fórmula de conjugación newtoniana $(s + f')(s' - f') \equiv -f'^2$ con respecto a los planos focales | Lentes y Dioptrios |
| `calculadora_optica_matricial_abcd` | `optica_geometrica_abcd.py` | Trazado paraxial matricial $2\times 2$ para cascadas de lentes, espacios libres y espejos, planos focales y criterio de estabilidad de cavidades resonadoras periódicas | Teorema de Liouville óptico / unimodularidad estricta $\det M \equiv 1$ en cualquier cascada en el mismo índice de refracción | Óptica Matricial ABCD |

### 7.20 Catálogo de Motores Físicos — Parte 19: Óptica Ondulatoria, Interferencia y Difracción (3 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_interferencia_young_films` | `optica_ondulatoria.py` | Interferencia de Young de doble rendija (interfranja $\Delta y = \lambda D / d$, perfil de intensidad $I(y)$) e interferencia en láminas delgadas (recubrimiento antirreflectante $\lambda/4$) | Suma fasorial compleja directa de campos de Huygens $I = 2 I_0 (1 + \cos\Delta\phi) \equiv 4 I_0 \cos^2(\Delta\phi/2)$ | Interferencia y Films |
| `calculadora_difraccio_fraunhofer_i_xarxes` | `optica_ondulatoria.py` | Difracción de Fraunhofer por rendija simple ($\text{sinc}^2$), criterio de Rayleigh en aberturas circulares (disco de Airy) y redes de difracción ($d\sin\theta = m\lambda$, resolución $R = mN$) | Coherencia entre ancho angular del lóbulo central y límites asintóticos de mínimos de difracción | Difracción y Redes |
| `calculadora_polaritzacio_malus_brewster` | `optica_ondulatoria.py` | Ley de Malus para trenes de polarizadores lineales, transmitancia acumulada y ángulo de polarización total de Brewster $\tan\theta_B = n_2/n_1$ | Transversalidad de la onda reflejada y condición de ortogonalidad rayo reflejado - rayo transmitido $\theta_B + \theta_t = 90^\circ$ | Polarización y Malus |

### 7.21 Catálogo de Motores Físicos — Parte 20: Física Cuántica y Semiconductores (4 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_radiacio_cos_negre_planck` | `cuantica_estat_solid.py` | Radiación espectral de cuerpo negro según Planck $u(\lambda, T)$, ley de desplazamiento de Wien $\lambda_{\text{max}} T = b$ y ley de Stefan-Boltzmann $I = \varepsilon \sigma T^4$ | Deducción analítica de la constante de Stefan-Boltzmann $\sigma = \frac{2\pi^5 k_B^4}{15 c^2 h^3}$ a partir de las constantes fundamentales de Planck | Radiación de Planck |
| `calculadora_efecte_fotoelectric_compton` | `cuantica_estat_solid.py` | Efecto fotoeléctrico de Einstein ($K_{\text{max}} = h\nu - \Phi = e V_s$), longitud de onda de De Broglie $\lambda = h/p$ y dispersión Compton $\Delta\lambda = \lambda_C (1 - \cos\theta)$ | Balance relativista estricto de energía fotón-electrón $E_{\text{inc}} = \Phi + e V_s$ y conservación de cuadrimomento | Cuántica Corpuscular |
| `calculadora_schrodinger_pou_i_tunel` | `cuantica_estat_solid.py` | Ecuación de Schrödinger 1D independiente del tiempo: pozo infinito de potencial ($E_n = \frac{n^2 h^2}{8 m L^2}$, saltos radiativos) y efecto túnel a través de barrera rectangular finita | Solución analítica exacta con funciones hiperbólicas vs aproximación semiclásica WKB exponencial $T \approx e^{-2\kappa a}$ | Schrödinger y Túnel |
| `calculadora_semiconductors_fermi_i_dopatge` | `cuantica_estat_solid.py` | Estadística de Fermi-Dirac, concentración intrínseca $n_i(T)$, dopaje de donantes/aceptores (tipo n y p), desplazamiento del nivel de Fermi $\Delta E_F$ y conductividad eléctrica $\sigma$ | Ley de acción de masas termodinámica $n \cdot p \equiv n_i^2(T)$ en equilibrio térmico | Semiconductores |

### 7.22 Catálogo de Motores Físicos — Parte 21: Gravitación, Mecánica Orbital y Fluidos (4 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_gravitacio_kepler_orbites` | `gravitacio_i_fluids.py` | Gravitación newtoniana, leyes de Kepler (periodo $T$, semieje $a$, excentricidad $e$), ecuación vis-viva $v(r) = \sqrt{\mu(2/r - 1/a)}$ y velocidad de escape $v_{\text{esc}} = \sqrt{2\mu/r}$ | Conservación estricta de momento angular orbital específico en periapsis y apoapsis $r_p v_p \equiv r_a v_a$ | Mecánica Orbital |
| `calculadora_maniobres_hohmann` | `gravitacio_i_fluids.py` | Transferencia orbital coplanar de Hohmann entre dos órbitas circulares, cálculo de impulsos $\Delta v_1, \Delta v_2$, delta-v total y tiempo de vuelo | Coherencia entre balance de energía mecánica orbital $\Delta E = -\frac{\mu}{2r_2} - (-\frac{\mu}{2r_1})$ y suma de impulsos | Maniobras Hohmann |
| `calculadora_hidrostatica_arquimedes` | `gravitacio_i_fluids.py` | Presión hidrostática $p = p_0 + \rho g h$, principio de Pascal (prensa hidráulica $F_2 = F_1 A_2/A_1$) y principio de Arquímedes (empuje $E = \rho_f g V_{\text{sub}}$, peso aparente y flotación) | Coherencia entre peso aparente $W_{\text{real}} - E$ y condición exacta de equilibrio estático $E \equiv W_{\text{real}}$ | Hidrostática |
| `calculadora_hidrodinamica_bernoulli_poiseuille` | `gravitacio_i_fluids.py` | Conservación de masa (continuidad $A_1 v_1 = A_2 v_2$), ecuación de Bernoulli (tubo de Venturi, Torricelli), flujo viscoso laminar de Poiseuille ($\Delta p = \frac{8\eta L Q}{\pi R^4}$) y régimen de Reynolds | Coherencia entre caudal por sección de entrada y sección de salida $Q_1 \equiv Q_2$ e invariancia de carga energética | Hidrodinámica |
### 7.23 Catálogo de Motores Físicos — Parte 22: Incidencia Oblicua, Paredes Conductoras y Guías de Ondas (2 motores generales universales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_incidencia_oblicua_i_conductors` | `guies_dones_i_incidencia.py` | Incidencia normal y oblicua (dieléctricos y conductores ideales), leyes de Snell, coeficientes de Fresnel $\rho_\perp, \tau_\perp, \rho_\parallel, \tau_\parallel$, ángulo de Brewster $\theta_B$, reflexión total interna, ondas evanescentes ($\alpha_2$, profundidad de penetración, flujo neto $\langle S_{2z} \rangle = 0$), ondas estacionarias en pared conductora, planos nodales $L_z = \lambda_z/2$, VSWR y densidades superficiales de carga $\sigma_f$ y corriente $\vec{K}_f$ | Invarianza energética $R + T = 1$ en dieléctricos, coincidencia exacta de nodos nodales con condiciones de contorno de Dirichlet tangencial $E_t = 0$ y consistencia de flujo Poynting en modo inverso | Incidencia y Contornos |
| `calculadora_guia_ones_rectangular_i_slab` | `guies_dones_i_incidencia.py` | Guías de ondas metálicas rectangulares ($a \times b$): modos $\text{TE}_{mn}$ y $\text{TM}_{mn}$, frecuencias de corte $f_{c,mn}$, longitud de onda de guía $\lambda_g$, constante de fase $\beta$, impedancias de modo $Z_{\text{TE}}, Z_{\text{TM}}$, margen de régimen monomodo y optimización de ancho de banda ($b \le a/2$), potencia transmitida y corrientes/cargas en las 4 paredes. Guías dieléctricas planas (Slab): resonancia transversal 3 capas ($2k_{2x}d - \Phi_s - \Phi_c = 2m\pi$), búsqueda de índice efectivo $n_e$, constantes de decaimiento en cubierta y sustrato, salto de campo normal $D_x$ en TM y flujo de Poynting evanescente captado por detectores de apertura finita | Identificación dual de modos por longitudes de onda medidas $\lambda_gA, \lambda_gB$ vs espectro de corte transversal, y coherencia analítica de potencia de Poynting integrada en apertura vs perfil de campo | Guías Metálicas y Slabs |

### 7.24 Catálogo de Motores Físicos — Parte 23: Medios con Pérdidas, Conducción Óhmica y Dieléctricos con Disipación (1 motor general universal)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_medis_amb_perdues_general` | `medis_amb_perdues.py` | Propagación electromagnética en medios disipativos (Tema 5 UPC): permitividad compleja $\tilde{\varepsilon}_r = \varepsilon_{rr} - j(\varepsilon_{ri} + \frac{g}{\omega\varepsilon_0})$, tangente de pérdidas $\tan\delta$, clasificación (buen dieléctrico vs buen conductor), índice de refracción complejo $\tilde{n} = n_r - j n_i$, constante de atenuación $\alpha$ (Np/m y dB/m), constante de fase $\beta$, profundidad de penetración pelicular (skin depth) $\delta = 1/\sqrt{\pi f \mu g}$ y resistencia de lámina $R_s = 1/(g\delta)$, profundidad de penetración de campo $\delta_p = 1/\alpha$, impedancia compleja $\tilde{\eta}$, vector de Poynting temporal medio, interfaces y coeficientes de Fresnel complejos, onda estacionaria y ROE/VSWR con fase compleja $\phi_\rho$, transmisión en láminas de grosor $d$ con balance de potencias ($P_r + P_t + P_{\text{abs}} \approx P_i$), alcance de radar pulsado con atenuación bidireccional $e^{-4\alpha L_R}$ y tiempo de vuelo $T_f$, rescate e inversión en avalanchas por desfase nodal de deshielo, e inversión de conductividad por atenuación diferencial en dB entre probetas conductoras | Verificación cruzada entre balance de flujo de Poynting en la frontera vs disipación volumétrica de Joule $P_L = \frac{1}{2}g\|E\|^2$, y consistencia dual de atenuación pelicular frente a interferometría nodal estacionaria | Medios con Pérdidas |

### 7.25 Corpus Universitario Oficial: 7 Exámenes Finales y 7 Reevaluaciones (42 Problemas Resueltos)

El laboratorio incluye baterías exhaustivas de pruebas de integración directa donde cada uno de los **42 problemas oficiales** de los 14 exámenes (7 Finales y 7 Reevaluaciones) de Electromagnetismo Aplicado y Sistemas Fotónicos (EAFO, ETSETB-UPC) se resuelve directamente invocando los motores generales:
1. **7 Exámenes de Reevaluación (`tests/test_physics_examenes_reevaluaciones_eafo.py` - 21 problemas):**
   - *Reava 2 Junio 2020:* P1 (Brewster en $n=\sqrt{3}$, linealización reflejada en $\hat{y}$), P2 (Muro con pérdidas $\tilde{n}=3-j0.5$, $\alpha=10.47\text{ Np/m}$, sensibilidad sensor), P3 (Guía monomodo $2.4-3.7\text{ GHz}$, modos a varias frecuencias, $\lambda_g=30\text{ cm}$).
   - *Reava 8 Julio 2021:* P1 (Cascada de 3 retardadores ajustables a 6 GHz, linealización y circular RH), P2 (Guía dos modos $\text{TE}_{10}$ y $\text{TE}_{01}$ a 5.5 GHz con $\lambda_{gA}=6.5\text{ cm}$ y $\lambda_{gB}=13.1\text{ cm}$), P3 (Helicóptero Antártida en nieve y roca basal, onda estacionaria y pulsos radar).
   - *Reava 27 Junio 2022:* P1 (Banco de caracterización con pulsos $T_{\text{FWHM}}=70\text{ ps}$, $d=1.2\text{ cm}$ y continuo disipativo a 625 MHz), P2 (Onda 12 GHz oblicua en $n=\sqrt{3}$ a $\theta_i=60^\circ=\theta_B$), P3 (Guía $5\times 2\text{ cm}$ a 5 GHz, componentes de campo magnético y corrientes).
   - *Reava 30 Junio 2023:* P1 (Láser 680 nm con retardadores $\lambda/4$ y $\lambda/2$ y polarizador a $30^\circ$ y $60^\circ$), P2 (Guía a 5 GHz con $P_t=11\text{ mW}$, dimensiones y $E_0=144\text{ V/m}$), P3 (Submarino polar bajo iceberg en Brewster y lecho con pérdidas).
   - *Reava 28 Junio 2024:* P1 (Láser 680 nm incidente a $45^\circ$, inversión de $n=4.23$, retardador $\lambda/4$ y reflejada circular), P2 (Guía monomodo a 7.75 GHz, $f_c=6.7\text{ GHz}$, $Z_{\text{TE}}=749\ \Omega$), P3 (Fluido viscoso con pulsos sech y régimen continuo a 1.5 GHz con conductor pelicular).
   - *Reava Julio 2025:* P1 (Material disipativo en canales CH1/CH2, periodo 186.9 ps, $\tilde{n}=1.4-j0.8$, $\tan\delta=1.7$, balance de potencias), P2 (Guía modo $\text{TM}_{11}$ a 10 GHz, corte a 9.014 GHz, $\lambda_g=6.88\text{ cm}$), P3 (Prisma triangular a 2 GHz sin pérdidas en hipotenusa por Brewster interno).
   - *Reava Julio 2026 (Barco & Fauna):* P1 (Sonda biológica en 3 medios acuáticos y ROE estacionaria), P2 (Láser 620 nm con $\text{RA}=4$, retardador $\lambda/4$ de 155 nm y polarizador para metrología), P3 (Guía rectangular con campo longitudinal $H_z \implies \text{TE}_{10}$ a 10 GHz con $f_c=6\text{ GHz}$).
2. **7 Exámenes Finales (`tests/test_physics_examenes_finales_eafo.py` - 21 problemas):**
   - *Final 17 Enero 2020:* P1 (Incidencia oblicua en $n=\sqrt{2}$ a 1.5 GHz, lineal a $45^\circ$ y elíptica en Brewster), P2 (Guía a 15 GHz con 3 modos propagables y deducción de $a=2.5\text{ cm}, b=1.07\text{ cm}$), P3 (Helicóptero y sonda en mar a 1.5 GHz, $\alpha=80.4\text{ Np/m}$, penetración $17.76\text{ cm}$), P4 (Slab 3 capas a 780 nm, $\beta=15.87\ \mu\text{m}^{-1}$, $n_1=1.48, n_2=2.00, n_3=1.00$).
   - *Final 18 Enero 2021:* P1 (Incidencia a 9 GHz en $n=3.46$ a $45^\circ$, elíptica RH a LH y Brewster a $73.88^\circ$), P2 (Slab asimétrico en modo TM a $1\ \mu\text{m}$, salto de $E_x$ por continuidad de $D_x$), P3 (Radar pulsado en agua dulce a 150 MHz, $L_R=20.17\text{ m}$, pared de roca estacionaria).
   - *Final 25 Enero 2022:* P1 (Prisma triangular isósceles a 532 nm, Brewster interno a $30^\circ$ y reflejada lineal pura), P2 (Detección en avalancha por interferometría nodal a 1 GHz y WiFi a 2.4 GHz), P3 (Slab simétrico con sondas evanescentes a $0.4\text{ cm}$ y $1.0\text{ cm} \implies \alpha=2.454\text{ Np/cm}, n_e=1.50$).
   - *Final 19 Enero 2022 (Examen B):* P1.1 (Panel 4 sensores $D=2.5\text{ m}$, pulsos de helicóptero sech y barco gaussiano con retardos $T_{31h}$ y $T_{21b}$), P1.2 (Sonda costera con ladera a $60^\circ \implies$ Brewster determina $n_c=3.0, \theta_t=30^\circ$), P1.3 (Interferometría costera con $\text{ROE}=100 \implies \sigma_c=73.19\text{ S/m}$), P2 (Guía con $f_{c,\text{TM}}=9\text{ GHz}, \lambda_g(\text{TE}_{10})=9\text{ cm} \implies a=3\text{ cm}, b=2\text{ cm}$, 5 modos a 12 GHz).
   - *Final 10 Enero 2024:* P1 (Láser 1552 nm con retardadores de media onda y cuarto de onda para elíptica LH), P2 (Bloque con pérdidas $n=1.5, L=50\text{ cm}, \tan\delta=0.2$, decaimiento de ida y vuelta), P3 (Slab asimétrico a 12 GHz, detector de apertura finita en campo evanescente).
   - *Final 7 Enero 2025:* P1 (Tanque de caracterización con 4 pruebas: pulsos, CW, atenuación $-31\text{ dB}$ en conductor pelicular y dieléctrico), P2 (Slab asimétrico modo $\text{TM}_2$ a $1\ \mu\text{m}$ y potencia en apertura evanescente), P3 (Láser 560 nm con elíptica LH, retardador $\lambda/4$ de 140 nm y orientaciones de linealización).
### 7.26 Catálogo de Motores Físicos — Parte 24: Cinemática Elemental 1D/2D y Movimiento Circular (2 motores generales universales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_cinematica_mru_mrua_parabolico` | `cinematica_elemental.py` | Movimiento Rectilíneo Uniforme ($x = x_0 + vt$), Movimiento Rectilíneo Uniformemente Acelerado ($v = v_0 + at$, $x = x_0 + v_0t + \frac{1}{2}at^2$, frenado), caída libre y tiro vertical ($y = y_0 + v_0t - \frac{1}{2}gt^2$, altura máxima, tiempo de vuelo e impacto), y tiro parabólico 2D (balística, descomposición cartesiana, alcance máximo y ángulo de impacto) | Identidad cinemática de Torricelli $v^2 - v_0^2 \equiv 2a\Delta x$ e invariancia estricta de energía mecánica por unidad de masa $\frac{1}{2}v(t)^2 + gy(t) \equiv \text{cte}$ | Cinemática 1D/2D |
| `calculadora_moviment_circular_mcu_mcua` | `cinematica_elemental.py` | Movimiento Circular Uniforme (MCU: $\omega, f, T, \text{rpm}$, velocidad lineal $v = \omega R$, aceleración centrípeta $a_c = \omega^2 R$, fuerza centrípeta y número de vueltas) y Acelerado (MCUA: $\alpha$, $\omega(t) = \omega_0 + \alpha t$, componentes intrínsecas $a_t = \alpha R$, $a_n = \omega^2 R$, aceleración total $a = \sqrt{a_t^2 + a_n^2}$ y ángulo del vector aceleración) | Coherencia estricta entre $a_c = \omega^2 R \equiv v^2/R$ e identidad de Torricelli angular $\omega^2 - \omega_0^2 \equiv 2\alpha\Delta\theta$ | Movimiento Circular |

### 7.27 Catálogo de Motores Físicos — Parte 25: Campo Gravitatorio Newtoniano, Órbitas y Satélites (1 motor general universal)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_camp_gravitatori_newtonia` | `camp_gravitatori.py` | Ley de gravitación universal de Newton, intensidad de campo gravitatorio $\vec{g}$, potencial gravitatorio $V(r)$, superposición de masas discretas 3D, órbitas de satélites circulares ($v_{\text{orb}} = \sqrt{GM/r}$, periodo $T$, energías cinética, potencial y mecánica total), satélites geoestacionarios ($T = 86164\text{ s}$, $h \approx 35786\text{ km}$), velocidad de escape en superficie y en órbita ($v_{\text{esc}} = \sqrt{2} v_{\text{orb}}$), energía de satelización y maniobras de cambio de órbita | Teorema del Virial estricto en órbita gravitatoria circular $2E_k + E_p \equiv 0 \implies E_m = -E_k$ y concordancia analítica con la 3ª ley de Kepler $T^2 / r^3 \equiv 4\pi^2 / (GM)$ | Campo Gravitatorio |

### 7.28 Catálogo de Motores Físicos — Parte 26: Electromagnetismo Canónico, Cargas, Lorentz e Inducción (1 motor general universal)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_electromagnetisme_canonico_pau` | `electromagnetisme_canonico.py` | Electrostática de cargas puntuales (Coulomb, campo $\vec{E}$, potencial $V$, trabajo para trasladar cargas $W = q(V_A - V_B)$), partículas en campos $\vec{E}$ y $\vec{B}$ (aceleración por $\Delta V$, fuerza deflectora de Lorentz $\vec{F} = q(\vec{v}\times\vec{B})$, radio de curvatura y ciclotrón $R = mv/(qB)$, periodo y selector de velocidades $E = vB$), fuentes de campo magnético (Biot-Savart en hilos rectilíneos indefinidos $B = \mu_0 I / (2\pi d)$, fuerza por unidad de longitud entre corrientes paralelas con atracción/repulsión), e inducción electromagnética de Faraday-Lenz (FEM cinética en barra móvil $\mathcal{E} = BLv$, corriente inducida, fuerza magnética de frenado, potencia mecánica y Joule, y alternador con espira giratoria $\mathcal{E}_0 = NBS\omega$) | Balance exacto de potencias en inducción cinética $P_{\text{mec}} \equiv P_{\text{Joule}}$, y coincidencia idéntica entre fuerza magnética de Lorentz $qvB$ y fuerza centrípeta $mv^2/R$ | Electromagnetismo Canónico |

### 7.29 Catálogo de Motores Físicos — Parte 27: Vibraciones, Ondas y Óptica Geométrica (1 motor general universal)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_vibracions_ones_harmonica_optica` | `vibracions_ones_optica.py` | Movimiento Armónico Simple (MAS: cinemática $x(t) = A\cos(\omega t + \phi_0)$, velocidad y aceleración, oscilador masa-muelle $k=m\omega^2$, péndulo simple, energías $E_k(t), E_p(t)$ y conservación estricta $E_m = \frac{1}{2}kA^2$), ondas armónicas 1D ($y(x,t) = A\sin(\omega t \mp kx + \phi_0)$, $\lambda = v/f$, velocidad transversal), interferencia y ondas estacionarias, y óptica geométrica paraxial de Gauss (lentes delgadas convergentes y divergentes $1/s' - 1/s = 1/f'$, potencia en dioptrías, aumento lateral $m=s'/s$, naturaleza de la imagen, y espejos esféricos cóncavos y convexos $1/s' + 1/s = 1/f$) | Invariancia estricta de la energía mecánica total en el MAS $E_k(t) + E_p(t) \equiv \frac{1}{2}kA^2$ en cualquier instante $t$, y consistencia dual entre ecuación de Gauss y trazado de rayos principales | Vibraciones, Ondas y Óptica |

### 7.30 Catálogo de Motores Físicos — Parte 28: Física Relativista, Nuclear y de Partículas (2 motores generales universales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_fisica_relativista_especial` | `relativitat_nuclear_particules.py` | Cinemática y dinámica de la Relatividad Especial de Einstein: factor de Lorentz $\gamma = 1/\sqrt{1-\beta^2}$, dilatación temporal del tiempo propio $\Delta t = \gamma \Delta t_0$, contracción espacial de Lorentz $L = L_0 / \gamma$, masa relativista $m = \gamma m_0$, momento lineal relativista $p = \gamma m_0 v$, energía en reposo $E_0 = m_0 c^2$, energía total $E = \gamma m_0 c^2$, energía cinética relativista $E_k = (\gamma - 1)m_0 c^2$ y comparación con la fórmula clásica | Invariante relativista estricto del cuadrimomento $E^2 - p^2 c^2 \equiv (m_0 c^2)^2$ con concordancia cuadrivectorial de orden de precisión de máquina | Relatividad Especial |
| `calculadora_fisica_nuclear_i_particules` | `relativitat_nuclear_particules.py` | Física cuántica, nuclear y de partículas: Modelo atómico de Bohr ($r_n = n^2 a_0, E_n = -13.6\text{ eV}/n^2$), fórmula de Rydberg para series espectrales (Lyman, Balmer, Paschen), hipótesis de De Broglie $\lambda = h/p$, defecto de masa nuclear $\Delta m = (Zm_p + Nm_n) - M_{\text{núcleo}}$, energía de enlace total $E_b$ y por nucleón $E_b/A$, balance de reacciones nucleares de fisión y fusión (valor $Q$), ley exponencial de desintegración radiactiva $N(t) = N_0 e^{-\lambda t}$, actividad $A(t)$ en Bq y Ci, periodo de semidesintegración $T_{1/2}$ y vida media $\tau$, y Modelo Estándar de la física de partículas (quarks $u,d,c,s,t,b$, leptones $e^-,\mu^-,\tau^-,\nu$, bosones mediadores, bariones $qqq$, mesones $q\bar{q}$ y leyes de conservación de carga $Q$, número bariónico $B$ y número leptónico $L$) | Identidad cuántica dual entre saltos de nivel de Bohr $\Delta E \equiv h c / \lambda$, equivalencia masa-energía de Einstein en defecto de masa $E_b \equiv \Delta m \cdot c^2$, y concordancia estricta de semivida exponencial $N(t) \equiv N_0 (1/2)^{t/T_{1/2}}$ | Cuántica, Nuclear y Partículas |

---

## 8. Interfaz de Usuario e Integración en AcademicCore

El Laboratorio de Física cuenta con una interfaz gráfica interactiva nativa basada en PySide6 (`PhysicsLabPanel` en `src/academic_core/ui/physics_lab.py`), conectada a la arquitectura general de navegación de la aplicación (`Route("learn/physics")` en `routes.py` y `main_window.py`):
1. **Selector de Dominios:** Clasificación en 21 bloques temáticos (`BLOQUES_FISICA` en `physics_lab.py`), sincronizados con el registro: sus 198 entradas son exactamente las operaciones de `OPERACIONES`, sin duplicados ni nombres ajenos al registro (incluye el bloque 21, «Metrología Experimental y Errores»). Lo garantiza la puerta `test_bloques_fisica_cubren_exactamente_el_registro`; el autocompletado del selector de operación también cubre las 198 registradas.
2. **Editor de Parámetros JSON con Muestras:** Editor integrado con autocompletado y botón "Cargar muestra" que importa instantáneamente casos canónicos y ejercicios de examen.
3. **Ejecución y Verificación Honesta:** Insignia visual destacada del Sello de Verificación (`VERIFIED` / `DISCREPANT`).
4. **Visor Secuencial de Traza:** Navegación interactiva paso a paso con controles de avance, retroceso y reproducción automática, mostrando la regla empleada, el estado antes/después y la justificación física (`why`).
5. **Informe y Magnitudes:** Tabla completa de magnitudes con unidades del Sistema Internacional e hipótesis físicas contrastadas.
6. **Asistente de enunciado:** Panel «Enunciado (texto)» que, desde el texto del ejercicio, sugiere la operación (índice determinista sobre identificador, módulo, docstring y claves de la muestra, más alias curados ES/CA; sin coincidencias no sugiere nada) y pre-rellena el editor JSON extrayendo los números con unidad/contexto que identifican una clave de la muestra sin ambigüedad (con conversiones cortas de unidades); el resto se anuncia como «faltan: …» en la pill de estado. No interpreta figuras ni PDF: el usuario confirma antes de calcular. Diseño: [`2026-12-11-fisica-asistente-enunciado-design.md`](../superpowers/specs/2026-12-11-fisica-asistente-enunciado-design.md).





