# Laboratorio de Física para la Ingeniería — Especificación de diseño (PHYSICS_LAB)

> **En la app nueva (QML, rama `ui/qml-base`, 2026-12-26), punto UI-9:** enunciado y datos, jugar con los datos, datos medidos y ejercicios. Además: corregir un desarrollo escrito y segunda lectura con IA local, optativa. Lo que hace cada una y sus límites, en [`PENDIENTES_MOTOR_REDISENO_UI.md`](../roadmap/PENDIENTES_MOTOR_REDISENO_UI.md); lo hecho, a medias y pendiente, en [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md), § 5. Que haya pantalla no certifica nada de este laboratorio.

> Auditoría integral de trazabilidad (seis dimensiones, 36 áreas): [PHYSICS_TRACEABILITY_AUDIT.md](PHYSICS_TRACEABILITY_AUDIT.md).  
> Inventario consolidado de funcionalidades y evidencias pendientes: [PHYSICS_PENDING_GAPS.md](PHYSICS_PENDING_GAPS.md). Informe documental; no sustituye la especificación ni la matriz de huecos.

Estado: **Aprobada la arquitectura y principios de diseño (Decisiones D1 a D5)** · Fecha: **2026-10-14** · Ámbito: **Mecánica Clásica, Termodinámica, Electromagnetismo, Ondas, Óptica y Física Cuántica / Estado Sólido** · Dependencia: `physics -> mathlab` (sin dependencias inversas).

---

> **Addendum normativo — 2026-12-11.** Las secciones históricas de este documento conservan el diseño, los inventarios y las decisiones de su fecha de redacción. La **PARTE 9** añade la especificación maestra multidisciplinar vigente de PhysicsLab: amplía el alcance por campos de la física, fija contratos transversales, visualización científica, simulación, verificación y criterios de aceptación. La **ampliación §§9.28–9.45** incorpora auditoría de código, contraste con planes universitarios e industria, ciencia e ingeniería de materiales, física de semiconductores, dispositivos, fotónica, fabricación/litografía, integración avanzada y una matriz corregida de cobertura; no exige prácticas experimentales como condición de cobertura. No convierte automáticamente inventarios, calculadoras ni pruebas históricas en capacidades implementadas, validadas o certificadas. Las cifras de operaciones y bloques de la UI que aparecen en secciones anteriores son fotografías históricas y deberán reconciliarse con el catálogo maestro antes de usarse como métricas actuales.

## Estado actual (2026-12-22) — leer primero

> Resumen de una página del estado vigente. El detalle por área está en `PHYSICS_GAP_MATRIX.md` (veredictos §9.4–§9.12), el inventario operación a operación en `PHYSICS_INVENTARIO_PHY.md` (332 operaciones) y la entrega por oleadas en §9.46–§9.433 de este documento. Las secciones anteriores a §9.46 son especificación normativa e historia: sus cifras son fotografías de su fecha (véase el addendum anterior).

**Exámenes: qué no cuenta como resuelto (regla 11, 2026-12-22).** Los 21 tests que hacían parte del trabajo se han revisado: 19 pasan ahora los datos al motor y comparan su salida, y 2 quedan **no soportados** (xfail, sin ejecutar): la σ de la interferometría costera (Final enero 2022 P1.3) y las cuestiones teóricas de noviembre de 2025. `tests/test_fisica_examenes_parciales_motor.py` vigila que no aparezcan nuevos. El análisis es sintáctico: no detecta números deducidos a mano y escritos como literales, así que no demuestra que el resto cumpla la regla.

Los enunciados solo constan como resumen en los propios tests. Sin el original quedan sin cotejar, entre otros datos: la intensidad de 17 W/m² del radar antártico, el convenio FWHM = 2,62·T del pulso de noviembre de 2025 y la suposición ε_r = n² del líquido de junio de 2024.

**Dos límites de transcripción, sin enunciado original en el repositorio para cotejarlos.** (1) Radar pulsado en agua (Final enero 2021 P3): el valor oficial α = 0,16 Np/m sale de n·tanδ/2 **sin k₀**; con k₀ a 150 MHz sería ≈ 0,50 Np/m y el alcance bajaría de 20,17 m a unos 6,4 m. Es dimensionalmente incompleto; el motor solo lo aplica si se pide con `alpha_incluye_k0=False` y lo declara en las hipótesis. (2) P2.6: la dirección de k, (c, 0, √3), no figura en el resumen del enunciado de `PHYSICS_EXAMS_UPC.md`; se ha conservado la que usaba el código. En P2.13 la condición temporal fija |A| y que A es imaginario, pero **no su signo**: el motor devuelve las dos raíces y toma la positiva por convenio.

**Vocabulario de esta tabla.** *Cubierto*: implementado con muestra canónica, tests y auditoría 332/332. *Parcial*: implementado con hueco concreto declarado (no cuenta como cubierto). *Excluido*: sin fuente completa en el repo o fuera de alcance declarado; nunca se inventan datos. *Validado externamente*: solo los casos enumerados de la matriz de validación (regla 11), no corrección general.

| Bloque | Estado | Evidencia (resumen) | Hueco / límite declarado |
|---|---|---|---|
| Registro y núcleo común (contrato, constantes, unidades, materiales canónicos Si/Ge/GaAs/GaN (§9.181), inventario PHY) | **Cubierto** | 332 operaciones registradas; `audita_laboratorio_fisica()` 332/332; suite de física 91 ficheros / 3.116 tests en verde en local el 2026-12-22, sin CI (`tools/physics_tests.py`, §9.433); suite completa del repositorio: **timeout de 7200 s al 15 % sin completar** (2026-12-13, con `tests/test_circuits_ci5_variantes_ngspice.py` excluido; §9.93) | — |
| Cobertura fundamental por áreas (§9.4–§9.12): mecánica, electromagnetismo, termodinámica, ondas, óptica, fluidos… | **Cubierto / Parcial-Cubierto (9.12.2)** (matriz re-auditada: 35 Cubierto, 1 Parcial-Cubierto (9.12.2), 0 Parcial de 36 filas; §9.195 cerró el último parcial y §§9.196–§9.406 acotan 9.12.2 sin cambio de veredictos) | Operaciones con doble camino y sello por familia; detalle fila a fila en la matriz | Ver filas parciales siguientes |
| Materiales y semiconductores (§9.10.2/§9.30–§9.31): cristalografía, difusión, vacantes, palanca, bandas/DOS, transporte, uniones | **Cubierto** | Catálogo canónico Si/Ge/GaAs/GaN (§9.181) + oleada 5 (`materiales_avanzados.py`) + magnetización Langevin/Brillouin e histéresis elemental play/Preisach + interacción de campo medio (§9.184) | — (acoplamiento de campo medio lineal como único modelo de interacción declarado, §9.184) |
| Cuántica, átomos, nuclear y partículas (§9.12.1–§9.12.4) | **Parcial-Cubierto** (solo 9.12.2) | Pozo/túnel, niveles hidrogenoides y esperanzas ⟨r⟩/⟨1/r⟩/⟨T⟩, escalera armónica y momento angular, oscilador cuántico 1D y oscilador 3D isótropo, rotor rígido, partícula en caja 3D, pozo finito 1D ligado, acoplamiento de momento angular sin interacción (espectro J y dimensiones; sin energías), sistema de dos, tres y N estados con evolución (Rabi), niveles moleculares hasta h_e/O_e (sexto orden) + dataset CCCBDB de 125 diatomicas, conservación y colisiones relativistas (creación, multicuerpo CM y elástica/inelástica dinámica con ángulo CM y cascada a tres cuerpos y reparto N-cuerpos en marco arbitrario (§9.183)) | Formalismo general de otros sistemas: hueco. La degeneración de los sistemas canónicos queda demostrada por enumeración en §9.182. Datos espectroscópicos más allá de CCCBDB (CO/SiS/SiO/PN/NaCl/KCl/CaO/41K35Cl/23Na37Cl/39K37Cl/41K37Cl sexto, HF/AlH/C2/CS/MgO/LiH/NaH/ScH/NaD/HeH+/3HeH+/HeD+/HD+/3He2H+/13C2/26AlH/AlD/N2/15N2/14N-15N cuarto desde ExoMol y HCl (6 isotopologos) completo Dunham (44 Ylj c/u) desde IAO, CO completo Dunham (31 Ylj, Pastorek 2021) desde JQSRT, HF/DF completo Dunham (41 Yij c/u, Horiai-Uehara 2011) desde Chem. Phys. y NaCl completo Dunham (23 Yij Watson, Cabezas 2016) desde ApJ, §9.196–§9.406) y términos aún superiores: huecos |
| Experimentación y simulación (§9.13–§9.14, oleada 4) | **Cubierto en su alcance** | Regresión con residuos/incertidumbre, calibración, integrador EDO Euler/RK4 con convergencia, calor explícito 1D/2D (FTCS) | Navier-Stokes numérico: **fuera de alcance** (NO04). Sin CFD |
| Visualización científica (§9.15, oleadas 3 + VIS-002…007) | **Cubierto en su alcance declarado** | Gráficas en 23 operaciones (las 23 muestran gráfica en el panel, §9.409), pestaña «Fórmulas» filtrable, pestaña Gráfica con animación coordinada, DCL editable con apoyos/polea/restricción, campo 3D con líneas y mallas equipotenciales, banda ±1σ/residuos, exportación SVG/PDF/PNG/CSV e informe HTML, snapshots por huella | Isosuperficies generales por ray-casting, niveles por capas y selección por clic implementados (§9.69, §9.72). Diagramas §9.15.3 implementados: DCL, secciones, niveles, red cristalina, rayos, circuito sencillo, experimento, superceldas, ciclo p-V, esquemas E/M (condensador con dieléctrico, conductor, espira, solenoide y fuente), volumen de control con balance, instrumentos detallados (multímetro, osciloscopio y termopar) y exportación SPICE a CircuitsLab desde Circuito (§9.52–§9.99) |
| Sellos, fórmulas y paso a paso (§9.409–§9.410) | **Parcial** | 34 métodos con comprobación externa propia y 186 rebajados por reformulación (§9.410); 770 fórmulas en 332 operaciones; desarrollo con datos, fórmulas, pasos del motor, sustituciones intermedias, resultados y comprobación; corrector de desarrollos; puerta `tools/physics_cert_gate.py` | 283 operaciones sin caso oficial (279 sin ningún caso externo); 0 ejemplos OpenStax sin soporte (114/114); 2 exámenes sin soporte en el motor (19 parciales resueltos el 2026-12-22); sin CI |
| Presentación del paso a paso (§9.412–§9.417) | **Parcial** | Símbolos de física (constantes y subíndices), unidades, comprobación plegada, fórmulas anchas partidas y reajustadas; 4.284 vistas con fórmula en el visor (QtWebEngine, Linux sin pantalla) sin errores ni desbordes | Sin probar en Windows ni con pantalla real; no revisadas en imagen una a una tras los últimos cambios; `PHYSICS_TIEMPOS.md` (2026-12-22, una máquina): cálculo, mediana 0,033 ms y 327 de 332 por debajo de 1 ms; con paso a paso, mediana 0,90 ms y 180 de 332 |
| Validación externa (regla 11, oleada 6 y §9.409) | **249 casos coincidentes** (§9.434) | Matriz ejecutable `physics/validacion_externa.py`: 243 oficiales (83 UPC/EAFO, 5 MIT, 27 Saskatchewan, 1 LMU, 2 NTNU, 13 UPC Dispositivos y 112 magnitudes de ejemplos de OpenStax), 2 oráculos analíticos, 4 referencias experimentales (PAU) — 249 coinciden, 0 difieren (reejecutado el 2026-12-22) | Solo 99 de 332 operaciones tienen caso oficial; ningún ejemplo elegido queda sin soporte. Algunas entradas se derivaron a mano del enunciado y 12 ejemplos necesitaron modos añadidos después de conocer la respuesta (§9.409). NO01–NO04 cerrados (§9.54, §9.181, §9.186–§9.187, §9.195) |
| Rankine con vapor real (saturado y sobrecalentado) | **Cubierto** (NO02 cerrado en §9.187) | Tablas de saturación y sobrecalentado IAPWS-IF97 integradas; Rankine resuelto desde el enunciado en ambos regímenes (§9.186–§9.187) | — (interpolación bilineal declarada en rejilla; salida de turbina como mezcla saturada declarada en la op con sobrecalentamiento) |

**Ajustes Dunham «sexto orden».** El nombre indica cuántos términos tiene el modelo, no que sea más preciso. Comparando los residuos declarados en `datos_dunham_exomol.py` para el mismo dominio (2026-12-22, 74 parejas), en nueve especies el ajuste de sexto orden queda más de un 5 % peor que el de cuarto: CS, CaO, 7Li37Cl, 6Li35Cl, 6Li37Cl, 13C32S, C2, 13C2 y 12C13C (en los dos últimos, ≈0,34 frente a ≈0,15 cm⁻¹). Es una propiedad de los ajustes declarados, no un error de copia (ver el párrafo siguiente).

**Contraste de los coeficientes con las fuentes (2026-12-22).** Se descargaron de nuevo las fuentes citadas en las 167 entradas `PROCEDENCIA_*` y se compararon: (a) en los 151 ajustes a ExoMol, el modelo se evaluó contra los niveles del fichero de estados y el residuo máximo en el dominio declarado coincide con el declarado (tolerancia 2·10⁻³ relativa o 2·10⁻⁶ cm⁻¹); (b) HCl y sus isotopólogos: las seis tablas completas coinciden término a término con el Anexo 1, su suma reproduce el Anexo 4 a menos de 10⁻⁷ cm⁻¹ y los seis residuos de cuarto orden coinciden; (c) CO (Pastorek, 31 términos), HF y DF (Horiai-Uehara, 41 cada uno) coinciden con sus tablas; (d) NaCl (Cabezas) coincide salvo U30: la columna «This Work» de la Tabla 5 imprime 0,030804 y el código usa 0,30804, que reproduce las 8 líneas calculadas de la banda 1-0 de la Tabla 12 a 0,0007 cm⁻¹ (con 0,030804, 0,018 cm⁻¹). El contraste prueba que lo transcrito y lo ajustado corresponde a esas fuentes; no prueba que las fuentes sean exactas, no cubre los dominios fuera de los declarados ni otras tablas de datos del Lab (nucleares, vapor, etc.), y los guiones usados no forman parte del repositorio.

**Cómo leer el resto del documento.** §9.1–§9.45 son la especificación (qué debe existir), §9.46–§9.59 el registro fechado de entregas (qué se hizo en cada oleada y sus límites de entonces, con notas de superación donde aplica). Ante cualquier conflicto, prevalecen esta tabla, la matriz de huecos y el inventario.

## Índice de la ampliación normativa

| Sección | Contenido |
|---|---|
| 9.1–9.3 | Visión, alcance, taxonomía de campos y arquitectura científica |
| 9.4–9.6 | Mecánica, dinámica, gravitación, fluidos y física de medios continuos |
| 9.7–9.9 | Electromagnetismo, circuitos físicos, ondas y acústica |
| 9.10–9.12 | Termodinámica, transferencia de calor, física estadística y materia |
| 9.13–9.15 | Óptica, física cuántica, atómica, nuclear, partículas y relatividad |
| 9.16–9.18 | Física experimental, métodos computacionales y visualización científica |
| 9.19–9.21 | Experiencia académica, interoperabilidad, requisitos no funcionales |
| 9.22–9.24 | Verificación, validación, cobertura y prioridades |
| 9.25–9.27 | Problemas de referencia, requisitos PHY-* y criterios globales de aceptación |
| 9.28–9.29 | Auditoría del código existente y reparto PhysicsLab / CircuitsLab / SignalsLab |
| 9.30–9.31 | Ciencia de materiales, estado sólido, semiconductores y energía de gap |
| 9.32–9.34 | Microfabricación y litografía DUV/EUV, dispositivos y fotónica |
| 9.35–9.37 | Mapa teórico EAFO, requisitos nuevos y primera hoja de ruta |
| 9.38–9.39 | Correcciones de auditoría, contraste universitario y alcance académico real |
| 9.40–9.41 | Cadena industrial de semiconductores, equipos, proceso e integración |
| 9.42–9.43 | Mapa de brechas: dispositivos, materiales, fotónica, empaquetado y modelos |
| 9.44–9.45 | No obligatoriedad de prácticas, criterios y roadmap priorizado |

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

Auditado mediante `academic_core.domain.circuits.physics.audita_laboratorio_fisica()`: **261 operaciones comprobadas, 0 fallos (`certifica: True`)**, verificado el 2026-12-11 ejecutando la auditoría (el registro creció desde las 198 de la auditoría de §9.38 con las oleadas 1–6; el catálogo operación a operación vigente es `docs/labs/PHYSICS_INVENTARIO_PHY.md`). Son las operaciones registradas en `OPERACIONES` contrastadas con su muestra canónica; no constituye una prueba de corrección general..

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
| `ona_electromagnetica_plana_relacions` | `ones_electromagnetiques_cw.py` | Ona plana en buit o dielèctric: relació fonamental $E = c B$ ($E = v B$), relació de dispersió $\omega = v k$, longitud d'ona $\lambda = v / f$, índex de refracció $n = \sqrt{\kappa_e}$, estats de polarització (lineal, circular dreta/esquerra) | Coincidència de l'equació d'ona de d'Alembert $\frac{\partial^2 E}{\partial x^2} - \frac{1}{c^2}\frac{\partial^2 E}{\partial t^2} = 0$ | Exemples 30.3, 30.4 |
| `vector_poynting_i_intensitat` | `ones_electromagnetiques_cw.py` | Flux d'energia electromagnètica pel vector de Poynting $\vec{S} = \frac{1}{\mu_0}(\vec{E}\times\vec{B})$, intensitat mitjana $I = \langle S \rangle = \frac{E_{\max}^2}{2\mu_0 c} = u_{av} c$, densitat d'energia mitjana $u_{av}$ | Teorema d'equipartició energètica estricta de l'ona $u_e \equiv u_m = \frac{1}{2}\varepsilon_0 E_{\text{rms}}^2 = \frac{B_{\text{rms}}^2}{2\mu_0}$ | Exemples 30.5, 30.6 |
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
| `ona_plana_direccio_arbitraria_i_retards` | `ones_electromagnetiques_cw.py` | Onda plana en dirección 3D arbitraria $\hat{u}_p$, tríada ortonormal $\hat{u}_p = \hat{u}_e \times \hat{u}_h$, campos espacio-temporales y cálculo de retardos en matrices de sensores $T_{k1} = (\vec{r}_k - \vec{r}_1)\cdot\hat{u}_p / v$ | Verificación de ortonormalidad estricta de la tríada de vectores unitarios y transversalidad electromagnética | Topic 1, Ejemplo 3, P1.1.11 |
| `lamina_corrent_emissio_ones_hertz` | `ones_electromagnetiques_pulsades.py` | Emisión bilateral de ondas planas por lámina de corriente uniforme $\vec{K}_f(t)$ en $z=0$, campos radiados hacia $z>0$ y $z<0$, y señales temporales en osciloscopio multicanal con retardo $z/c$ | Condición de contorno de discontinuidad de Ampère $\hat{z}\times(\vec{H}^+ - \vec{H}^-) \equiv \vec{K}_f(t)$ | Topic 1, P1.1.1 (Hertz idealizado) |
| `incidencia_normal_dielectric_reflexio_transmissio` | `guies_dones_i_incidencia.py` | Incidencia normal de pulso plano en frontera plana entre dos medios dieléctricos: coeficientes de reflexión $\rho$ y transmisión $\tau$ de Fresnel, reflectancia $R$, transmitancia $T$ y retardo de eco | Conservación estricta de potencia y energía $R + T \equiv 1$ | Topic 1, P1.1.8, P1.1.9 |
| `multiples_reflexions_slab_dielectric` | `guies_dones_i_incidencia.py` | Múltiples reflexiones y transmisiones sucesivas de pulsos en una lámina dieléctrica de grosor $d$ e índice $n$ (trenes de ecos con retardo $2T_m = 2dn/c$) | Coherencia en coeficientes cruzados $\rho_{10} \equiv -\rho_{01}$ y $1 - \rho_{01}^2 \equiv \tau_{01}\tau_{10}$ | Topic 1, P1.1.7 (REAVA 2022) |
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
| `ona_plana_condicions_contorn_fase_i_polaritzacio` | `guies_dones_i_incidencia.py` | Extracción del parámetro complejo de polarización $A$ a partir de la densidad de potencia y anulación instantánea $\vec{\mathcal{E}}(\vec{r}_0, t_0) = \vec{0}$ | Separación analítica de fase temporal $\omega t_0$ vs módulo de potencia $|A| = 2/\sqrt{3}$ | Tema 2, P2.13 |
| `difraccio_obertura_i_criteri_ona_plana` | `ones_electromagnetiques_cw.py` | Validez de la aproximación de onda plana frente a la difracción por apertura (criterio de Huygens-Rayleigh) | Contraste del criterio de onda plana frente a difracción de apertura | Tema 2, Sec. 2.3 |
### 7.15 Catálogo de Motores Universales — Parte 14: Ondas Electromagnéticas y Fotónica (7 motores generales)

| Operación | Módulo | Modelo físico | Segundo camino de verificación | Ámbito |
|---|---|---|---|---|
| `calculadora_ona_plana_general` | `ones_electromagnetiques_motor.py` | Onda plana armónica 3D en medio arbitrario, componentes complejas, transversales de Maxwell, polarización completa (Stokes), Poynting y flujo en aperturas | Doble vía analítica $\frac{1}{2}\text{Re}[\vec{E}\times\vec{H}^*] \equiv \frac{\|\vec{E}\|^2}{2\eta}\hat{u}_k$ y transversales $\vec{k}\cdot\vec{E}\equiv 0$ | Motor Universal 3D CW |
| `calculadora_polsos_electromagnetics` | `ones_electromagnetiques_motor.py` | Envolventes analíticas de pulsos (Gaussiana, Sech, Sech^2, Rectangular), FWHM a $T_0$, potencia pico/media, energía, fluencia, radar con atenuación y balances calorimétricos | Integral analítica de envolvente temporal vs balance de fluencia $F \equiv U_p / A$ | Metrología Temporal y Radar |
| `calculadora_polaritzacio_i_cascada_retardadors` | `optica_ondulatoria.py` | Estado de polarización general (elipse de polarización, parámetros de Stokes, polarización circular) y cascadas de polarizadores y retardadores ($\lambda/2$, $\lambda/4$) | Reconstrucción del estado a la salida de la cascada de Jones/Stokes frente a la entrada | Polarización y retardadores |
| `calculadora_medis_estratificats_slabs` | `guies_dones_i_incidencia.py` | Incidencia normal en frontera y láminas dieléctricas estratificadas (slabs), coeficientes de Fresnel ($\rho, \tau$), ecos múltiples y tiempos de tránsito | Conservación estricta de energía $R + T \equiv 1$ e identidad de Stokes $1 - \rho_{01}^2 \equiv \tau_{01}\tau_{10}$ | Interfaces y Dieléctricos |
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







# PARTE 9 — Especificación maestra multidisciplinar de PhysicsLab

## 9.1 Visión, misión y alcance del laboratorio

PhysicsLab será un laboratorio científico y académico integrado para **formular, resolver, experimentar, simular, visualizar, verificar y explicar fenómenos físicos**, desde la física general universitaria hasta modelos avanzados de ingeniería cuando exista justificación, datos y capacidad de validación.

No será una colección de calculadoras aisladas. El usuario podrá partir de un fenómeno o problema, identificar el sistema físico, declarar hipótesis, seleccionar leyes constitutivas, definir geometría y condiciones iniciales/frontera, resolverlo por métodos analíticos o numéricos, inspeccionar su evolución y contrastar el resultado con principios independientes o datos experimentales.

El alcance se organiza por disciplinas y subdisciplinas, evitando que «Mecánica», «Electromagnetismo» o «Termodinámica» sean categorías demasiado amplias para describir la cobertura real. Cada campo tendrá:
- Modelos físicos y ecuaciones aplicables, con dominio de validez.
- Magnitudes, unidades, constantes, parámetros y convenciones.
- Soluciones analíticas cuando existan y métodos numéricos cuando sean necesarios.
- Procedimientos de resolución explicados y trazables.
- Representaciones visuales específicas de la disciplina.
- Problemas académicos, ejercicios guiados y escenarios abiertos.
- Casos de referencia, pruebas de límites, oráculos independientes y evidencias.
- Estado explícito: especificado, implementado, probado, validado o certificado, sin confundirlos.

### 9.1.1 Objetivos de producto

1. **Comprensión física:** explicar por qué se aplica una ley, qué hipótesis exige y qué significa el resultado.
2. **Resolución rigurosa:** resolver problemas con datos explícitos, unidades coherentes y convenciones de signo declaradas.
3. **Exploración visual:** mostrar geometrías, vectores, campos, trayectorias, diagramas, curvas, superficies y evolución temporal.
4. **Experimentación:** permitir configurar experiencias, importar mediciones, ajustar modelos y cuantificar incertidumbre.
5. **Simulación:** estudiar sistemas dinámicos y distribuidos mediante integradores y discretizaciones adecuados.
6. **Verificación:** contrastar resultados por caminos realmente independientes, no por repetir la misma fórmula en otra función.
7. **Aprendizaje:** guiar desde la interpretación del enunciado hasta la comprobación de plausibilidad y la comunicación del resultado.
8. **Ingeniería:** conectar fenómenos físicos con sus aplicaciones en electrónica, telecomunicaciones, materiales, energía, mecánica y sistemas aeroespaciales, respetando las fronteras entre laboratorios.

### 9.1.2 Alcance y límites

PhysicsLab cubrirá física clásica, electromagnetismo, ondas, óptica, termodinámica, física estadística, física moderna, cuántica, atómica, nuclear, partículas y fundamentos de materia condensada/semiconductores. También incorporará métodos experimentales y computacionales transversales.

No pretende sustituir herramientas profesionales especializadas de CFD, FEM, CAD, simulación cuántica de muchos cuerpos, diseño de circuitos o software de adquisición certificado. Cuando se ofrezca una aproximación reducida, se declarará su fidelidad, hipótesis, límites y propósito docente. Las capacidades especializadas podrán crecer por módulos sin presentar un modelo de aula como herramienta industrial validada.

## 9.2 Taxonomía de campos y cobertura por disciplina

La navegación y el catálogo deben separar, como mínimo, las siguientes áreas. La clasificación será jerárquica y extensible; una operación podrá pertenecer a varias áreas mediante etiquetas, pero tendrá un identificador canónico único.

| Código | Campo | Subcampos principales |
|---|---|---|
| PHY-MEC | Mecánica clásica | Cinemática, estática, dinámica, trabajo y energía, sistemas de partículas, colisiones, rotación, sólido rígido, oscilaciones |
| PHY-GRA | Gravitación | Campo y potencial, órbitas, mareas, sistemas de masas, potenciales centrales |
| PHY-FLU | Fluidos | Hidrostática, hidrodinámica, viscosidad, flujo interno/externo, ondas en fluidos |
| PHY-ELC | Electrostática | Cargas, campo, potencial, Gauss, conductores, dieléctricos, condensadores |
| PHY-COR | Corriente y conducción | Corriente, resistividad, redes DC, potencia, conducción en materiales |
| PHY-MAG | Magnetismo | Lorentz, Biot-Savart, Ampère, materia magnética, circuitos magnéticos |
| PHY-IND | Inducción | Faraday-Lenz, inductancia, transitorios, energía y acoplamiento |
| PHY-MAX | Maxwell y ondas EM | Ecuaciones de Maxwell, potenciales, ondas, radiación, Poynting, condiciones de contorno |
| PHY-WAV | Ondas y vibraciones | MAS, amortiguamiento, forzamiento, resonancia, ondas mecánicas, interferencia |
| PHY-ACU | Acústica | Presión sonora, intensidad, impedancia acústica, Doppler, resonadores |
| PHY-TER | Termodinámica | Sistemas, estados, ecuaciones de estado, procesos, ciclos, leyes y entropía |
| PHY-CAL | Transferencia de calor | Conducción, convección, radiación y problemas transitorios |
| PHY-STA | Física estadística | Micro/macroestados, distribuciones, ensambles, fluctuaciones |
| PHY-OPT | Óptica | Geométrica, matricial, interferencia, difracción, polarización y óptica física |
| PHY-QNT | Física cuántica | Formalismo, estados, operadores, ecuación de Schrödinger y medición |
| PHY-ATM | Física atómica y molecular | Espectros, niveles, transiciones, enlaces y estructura |
| PHY-NUC | Física nuclear | Núcleo, desintegración, reacciones, energía de enlace y radiación |
| PHY-PAR | Física de partículas | Cinemática relativista, partículas, interacciones y leyes de conservación |
| PHY-REL | Relatividad | Especial, espacio-tiempo, cuadrivectores y fundamentos de relatividad general |
| PHY-MAT | Materia condensada y materiales | Redes, bandas, portadores, dieléctricos, magnetismo, superconductividad |
| PHY-EXP | Física experimental | Medición, calibración, incertidumbre, regresión, análisis de datos y laboratorio |
| PHY-CMP | Física computacional | EDO/EDP, métodos numéricos, Monte Carlo, optimización y simulación |

Los nombres son una taxonomía de producto, no una afirmación de que todas las subáreas ya estén implementadas. Los estados de cobertura se asignarán a cada requisito atómico.

## 9.3 Modelo científico común

### 9.3.1 Descripción de un problema físico

Toda ejecución se representará mediante un modelo versionado con:
- Sistema, subsistema, frontera y entorno.
- Geometría, topología y dimensionalidad (0D, 1D, 2D o 3D).
- Variables de estado, parámetros, magnitudes observables y unidades.
- Condiciones iniciales, condiciones de contorno y excitaciones.
- Leyes fundamentales y constitutivas seleccionadas.
- Hipótesis, idealizaciones, aproximaciones y régimen de validez.
- Constantes físicas, fuente y versión.
- Método de solución, tolerancias, discretización e integrador.
- Incertidumbre de entradas, parámetros y modelo.
- Resultados, residuos, balances, trazas y visualizaciones.
- Identificadores de las pruebas y referencias que respaldan el resultado.

### 9.3.2 Hipótesis físicas y regímenes

Las hipótesis no serán texto decorativo. Se validarán cuando sea posible: régimen estacionario/transitorio, lineal/no lineal, isotermo/adiabático, continuo/discreto, ideal/no ideal, campo débil/fuerte, aproximación paraxial, medio homogéneo/isótropo, régimen clásico/cuántico, no relativista/relativista, laminar/turbulento y equilibrio/no equilibrio.

Cuando una condición no pueda verificarse numéricamente, el sistema la marcará como asumida por el usuario. Una hipótesis incumplida deberá generar advertencia, rechazo o degradación explícita del modelo, nunca una respuesta aparentemente exacta.

### 9.3.3 Unidades, constantes y convenciones

- Integración con el motor de unidades común de AcademicCore y análisis dimensional completo.
- SI coherente como representación interna; unidades de aula y laboratorio en presentación.
- Tratamiento explícito de ángulos, temperatura absoluta/diferencial, magnitudes logarítmicas y unidades electromagnéticas.
- Catálogo de constantes con valor, incertidumbre, procedencia, versión y sistema de unidades.
- Convenciones de signo y orientación visibles: trabajo, calor, corriente, potencial, flujo, normales, ejes, fase y polarización.
- Prohibición de introducir valores por defecto silenciosos. Un dato requerido ausente debe producir error accionable; un valor derivado por una ley debe quedar identificado como tal.

### 9.3.4 Soluciones y contratos

Cada resultado contendrá, según proceda: formulación simbólica, solución analítica, aproximación numérica, unidades, hipótesis evaluadas, método, convergencia, incertidumbre, advertencias, residuos, balances, pasos explicados y referencias. Se distinguirán claramente:
- Solución exacta o simbólica.
- Solución analítica bajo hipótesis.
- Solución numérica convergida.
- Estimación de orden de magnitud.
- Resultado experimental ajustado.
- Resultado no soportado o fuera del dominio de validez.

## 9.4 Mecánica clásica: cinemática, estática y dinámica

### 9.4.1 Cinemática de partículas

- Movimiento rectilíneo y curvilíneo 1D/2D/3D.
- Posición, desplazamiento, velocidad y aceleración vectorial.
- Movimiento con aceleración dependiente de tiempo, velocidad o posición.
- Coordenadas cartesianas, polares, cilíndricas, esféricas y componentes intrínsecas.
- Movimiento circular, angular, helicoidal y relativo.
- Marcos móviles, rotatorios y acelerados; velocidades y aceleraciones relativas.
- Trayectorias paramétricas, curvatura, radio de curvatura, triedro de Frenet y hodógrafas.
- Movimiento con restricciones geométricas y vínculos cinemáticos.
- Cinemática de mecanismos simples cuando el modelo sea explícito.

**Visualizaciones:** trayectoria 2D/3D con vectores v y a; componentes tangencial/normal; gráficas x(t), v(t), a(t); diagramas paramétricos; hodógrafa; comparación entre marcos; animación de la partícula con cursor temporal y lectura de estado.

### 9.4.2 Estática y equilibrio

- Diagramas de cuerpo libre para partículas y cuerpos rígidos.
- Equilibrio traslacional y rotacional.
- Reacciones en apoyos, tensiones, poleas, cables, barras y estructuras isostáticas elementales.
- Rozamiento estático y dinámico, conos de fricción y condiciones de deslizamiento.
- Centro de gravedad, centroide y estabilidad.
- Equilibrio de cuerpos apoyados, vuelco y pérdida de contacto.
- Sistemas de fuerzas distribuidas y reducción a fuerza y momento resultantes.

**Visualizaciones:** dibujo de cuerpo libre editable, vectores con escala, apoyos y reacciones, momentos alrededor de puntos, mapa de fuerzas, polígono de fuerzas y representación de regiones de equilibrio. Las fuerzas desconocidas y las supuestas deben distinguirse.

### 9.4.3 Dinámica newtoniana

- Leyes de Newton en marcos inerciales.
- Sistemas con contacto, tensiones, muelles, rozamiento, arrastre lineal/cuadrático y fuerzas dependientes de posición.
- Planos inclinados, poleas, cuñas, bloques acoplados y sistemas con restricciones.
- Marcos no inerciales: fuerzas ficticias, centrífuga, Coriolis y Euler.
- Dinámica en coordenadas polares y trayectoria curva.
- Movimiento bajo fuerza variable y problemas inversos.
- Resistencia de medios y velocidad terminal.
- Dinámica de partículas cargadas cuando la fuerza electromagnética sea el modelo dominante, coordinada con PHY-ELC/MAG.

**Visualizaciones:** DCL por cuerpo, diagramas de interacción, aceleraciones y restricciones, gráficas de fuerzas y respuesta temporal, animación de sistemas acoplados y comparación de modelos con/sin rozamiento.

### 9.4.4 Trabajo, energía y potenciales

- Trabajo de fuerza constante y variable; integrales de línea.
- Energía cinética, potencial y mecánica.
- Fuerzas conservativas/no conservativas y potenciales escalares.
- Potenciales 1D/3D, puntos críticos, estabilidad, barreras y puntos de retorno.
- Potencia instantánea y media.
- Conservación y balances con disipación.
- Oscilaciones en pozos no armónicos y cuadraturas cuando sean convergentes.

**Visualizaciones:** U(x), F(x) = −dU/dx, niveles de energía, regiones permitidas/prohibidas, retratos de fase, curvas de energía cinética/potencial/total y mapas de potencial 2D/3D.

### 9.4.5 Sistemas de partículas y colisiones

- Centro de masas, marco del centro de masas y teorema de König.
- Momento lineal y angular total.
- Sistemas de masa variable en el alcance del modelo.
- Colisiones elásticas, inelásticas y explosiones en 1D/2D/3D.
- Coeficiente de restitución, impulso y fuerzas medias.
- Sistemas de partículas con vínculos y fuerzas internas/externas.
- Transferencia de momento y energía entre subsistemas.

**Visualizaciones:** posiciones y trayectorias antes/después, centro de masas, vectores de momento, diagramas de impulso, balances de energía y animación de colisiones.

### 9.4.6 Rotación y sólido rígido

- Cinemática angular y dinámica alrededor de ejes fijos.
- Tensor de inercia, ejes principales, Steiner y diagonalización.
- Momento angular y torque en 3D.
- Rodadura, deslizamiento y transición entre regímenes.
- Giroscopios y precesión en modelos adecuados.
- Rotación libre de cuerpos rígidos y ecuaciones de Euler.
- Cuerpos compuestos, poleas, ruedas, discos, cilindros y sistemas acoplados.

**Visualizaciones:** cuerpo 3D con ejes principales, tensor de inercia, vectores ω, L y τ, cono de precesión, energía rotacional, instantáneas de rodadura y curvas angulares.

## 9.5 Gravitación y mecánica celeste

- Ley de gravitación universal, campo, potencial y energía.
- Distribuciones esféricas y no esféricas dentro de modelos especificados.
- Órbitas keplerianas, energía orbital, momento angular, velocidad de escape y leyes de Kepler.
- Problema de dos cuerpos, masa reducida y coordenadas relativas.
- Potenciales centrales, órbitas y estabilidad.
- Mareas, potencial efectivo y fuerzas diferenciales.
- Problema de N cuerpos y simulación gravitatoria como capacidad avanzada.
- Conexión con AerospaceLab: aquí se cubren fundamentos y problemas físicos generales; la ingeniería de misión, propagación operacional y telecomunicaciones espaciales pertenecen a AerospaceLab.

**Visualizaciones:** líneas de campo y equipotenciales gravitatorias, superficies de potencial, órbitas, vectores de velocidad/fuerza, energía vs. tiempo, animaciones de sistemas de masas y mapas de estabilidad.

## 9.6 Fluidos y física de medios continuos

### 9.6.1 Hidrostática

- Presión absoluta/manométrica, variación hidrostática y manometría.
- Principios de Pascal y Arquímedes.
- Fuerzas sobre superficies planas y curvas.
- Centros de presión, flotación y estabilidad de cuerpos sumergidos.
- Interfaces, vasos comunicantes y fluidos estratificados cuando proceda.

### 9.6.2 Hidrodinámica

- Ecuación de continuidad y conservación de masa.
- Bernoulli con hipótesis, pérdidas y máquinas hidráulicas en modelos de alcance declarado.
- Caudal volumétrico/másico, velocidad media y perfiles.
- Viscosidad, ley de Newton de viscosidad y regímenes laminar/transicional/turbulento.
- Reynolds, Poiseuille, Couette, Hagen-Poiseuille y pérdidas de carga.
- Ecuaciones de Navier-Stokes como formulación y como objetivo de modelos numéricos avanzados.
- Flujo compresible e incompresible; ecuaciones de estado y ondas de presión cuando proceda.
- Tensión superficial, capilaridad y fenómenos interfaciales como extensión.

### 9.6.3 Continuo, elasticidad y deformación

- Esfuerzo y deformación, tensor de tensiones y deformaciones.
- Ley de Hooke generalizada y elasticidad lineal isotrópica.
- Módulos de Young, corte y compresibilidad; coeficiente de Poisson.
- Dilatación térmica, flexión y torsión en modelos de resistencia de materiales.
- Ondas elásticas y propagación en sólidos.
- Límites de elasticidad, plasticidad y viscoelasticidad como módulos avanzados.

**Visualizaciones:** líneas de corriente, trayectorias y líneas de emisión; perfiles de presión/velocidad; mapas de presión; vectores de velocidad; campos de tensión/deformación; secciones de flujo; diagramas de cuerpo libre de compuertas; curvas esfuerzo-deformación. Los campos CFD/FEM se etiquetarán como analíticos, reducidos o numéricos según corresponda.

## 9.7 Electromagnetismo — cobertura integral por subcampo

Electromagnetismo debe constituir un dominio principal con navegación propia y subcampos diferenciados. No se reducirá a una lista plana de fórmulas ni se confundirá el electromagnetismo físico con el diseño detallado de circuitos electrónicos, que mantiene frontera con CircuitsLab.

### 9.7.1 Cargas, electrostática y ley de Coulomb

- Cargas puntuales y distribuciones lineales, superficiales y volumétricas.
- Superposición, fuerza eléctrica y sistemas de cargas.
- Campo eléctrico vectorial y potencial escalar.
- Dipolos, multipolos y aproximaciones lejanas.
- Integración de campo y potencial en geometrías canónicas y arbitrarias cuando el método lo soporte.
- Trabajo, energía potencial, energía de ensamblado y fuerzas derivadas de energía.
- Movimiento de cargas en campos electrostáticos.

**Visualizaciones:** vectores E, líneas de campo, mapas de potencial, superficies equipotenciales, densidad de carga, geometría de fuentes y trazado de trayectorias de partículas de prueba.

### 9.7.2 Ley de Gauss y conductores

- Flujo eléctrico y ley de Gauss integral/diferencial.
- Simetrías esférica, cilíndrica y planar.
- Conductores en equilibrio, cavidades, inducción y apantallamiento.
- Cargas ligadas y libres, condiciones de contorno y puesta a tierra.
- Sistemas multicapa y discontinuidades de campo.
- Distribuciones no uniformes y soluciones por tramos.
- Singularidades, regiones interiores/exteriores y límites geométricos.

**Visualizaciones:** superficies gaussianas 3D, flujo por caras, mapas radiales, perfiles E(r) y V(r), potencial por tramos y comparación de condiciones de contorno.

### 9.7.3 Capacidad y dieléctricos

- Condensadores planos, cilíndricos, esféricos y geometrías especiales.
- Asociaciones serie/paralelo y redes electrostáticas.
- Dieléctricos lineales/no lineales, polarización y susceptibilidad.
- Permisividad, desplazamiento eléctrico D y condiciones de contorno.
- Dieléctricos multicapa, conductores intermedios y casos con Q o V constantes.
- Energía y densidad de energía, presión electrostática y fuerzas.
- Ruptura dieléctrica y límites de campo cuando existan datos.

**Visualizaciones:** cortes de condensadores, distribución de E y D por capas, polarización, potencial, densidad de energía, fuerza vs. separación y comparación de configuraciones.

### 9.7.4 Corriente eléctrica y conducción

- Corriente, densidad de corriente y velocidad de deriva.
- Conductividad, resistividad, dependencia térmica y geometría de conductores.
- Ley de Ohm local y global.
- Potencia y efecto Joule.
- Continuidad de carga y ecuación de continuidad.
- Conducción en materiales y medios con pérdidas.
- Redes DC y leyes de Kirchhoff como física de redes; análisis electrónico avanzado y componentes pertenecen a CircuitsLab.

**Visualizaciones:** mapas J y E, perfiles de potencial, densidad de potencia, flujo de corriente, pérdidas térmicas y diagramas de red cuando el problema sea de corriente continua.

### 9.7.5 Magnetostática y fuentes de campo

- Fuerza de Lorentz y movimiento de partículas cargadas.
- Fuerza sobre conductores y espiras.
- Biot-Savart y ley de Ampère.
- Hilos, espiras, polígonos, solenoides, toroides y distribuciones continuas.
- Momento dipolar, torque y energía magnética.
- Materiales magnéticos, magnetización, H, B y M.
- Diamagnetismo, paramagnetismo, ferromagnetismo y modelos de histéresis como extensión.
- Efectos Hall y aplicaciones fundamentales.

**Visualizaciones:** líneas de B, vectores, superficies y mapas de magnitud, cortes axiales, patrones de espiras/solenoides, fuerza entre conductores, trayectorias helicoidales y mapas de magnetización.

### 9.7.6 Inducción electromagnética

- Flujo magnético y ley de Faraday-Lenz.
- FEM por movimiento y por variación temporal del campo.
- Inductancia propia y mutua, acoplamiento y energía.
- Circuitos RL y transitorios físicos, con frontera para el diseño electrónico.
- Corrientes de Foucault y frenado electromagnético.
- Generación electromagnética y espiras móviles.
- Balance de energía mecánica, eléctrica, magnética y disipativa.

**Visualizaciones:** flujo vs. tiempo, FEM inducida, corriente, campo y potencia; diagramas de espiras y movimiento; animación de inducción; mapa de corrientes inducidas y balance energético.

### 9.7.7 Ecuaciones de Maxwell y potenciales

- Las cuatro ecuaciones de Maxwell en forma integral y diferencial.
- Forma macroscópica en medios materiales.
- Corriente de desplazamiento y continuidad.
- Potenciales escalar y vectorial.
- Gauge y transformaciones de gauge a nivel adecuado.
- Condiciones de contorno y problemas de interfaz.
- Conservación de carga y energía electromagnética.
- Teorema de Poynting y flujo de energía.

**Visualizaciones:** campos E/H/B/D sincronizados, superficies de flujo, diagramas de contorno, evolución de campos, flujo de Poynting y comparación entre formulación integral y diferencial.

### 9.7.8 Ondas electromagnéticas y propagación

- Ecuación de onda y soluciones planas, esféricas y cilíndricas cuando proceda.
- Polarización lineal, circular y elíptica.
- Velocidad de fase/grupo, longitud de onda, frecuencia y número de onda.
- Impedancia intrínseca, reflexión, transmisión y coeficientes de Fresnel.
- Incidencia normal y oblicua, medios dieléctricos, conductores y medios con pérdidas.
- Profundidad de penetración, atenuación, dispersión y absorción.
- Ondas estacionarias, interferencia, pulsos, paquetes y dispersión.
- Vector de Poynting instantáneo y promedio.
- Guías de onda y modos como extensión coordinada con SignalsLab/CircuitsLab según el nivel.

**Visualizaciones:** campos vectoriales E y H con fase, frentes de onda, polarización animada, elipses de polarización, diagramas espacio-tiempo (z,t), fasores, espectro, reflexión/transmisión, ondas estacionarias, perfiles de amplitud/fase y vector de Poynting.

### 9.7.9 Radiación y campos variables

- Dipolos eléctricos y magnéticos oscilantes en aproximaciones declaradas.
- Radiación, potencia y patrón angular.
- Campos cercanos/lejanos y condiciones de validez.
- Conservación de energía y momento de radiación.
- Radiación de cargas aceleradas como extensión avanzada, sin afirmar cobertura completa si solo se implementa una aproximación.

**Visualizaciones:** patrón polar y 3D, distribución angular de potencia, campos cercano/lejano, polarización y flujo radiado.

## 9.8 Ondas mecánicas, vibraciones y acústica

### 9.8.1 Oscilaciones

- MAS, osciladores amortiguados y forzados.
- Regímenes subamortiguado, crítico y sobreamortiguado.
- Resonancia, ancho de banda, fase y factor de calidad.
- Osciladores acoplados y modos normales.
- Péndulos físicos y simples, sistemas masa-muelle y torsionales.
- Respuesta transitoria y estacionaria.
- Vibración libre/forzada y aislamiento de vibraciones.

### 9.8.2 Ondas mecánicas

- Ecuación de onda, soluciones progresivas y estacionarias.
- Cuerdas, barras, membranas, fluidos y medios elásticos.
- Reflexión, transmisión, superposición, interferencia y batidos.
- Dispersión, velocidad de fase y de grupo.
- Energía, potencia, intensidad y transporte.
- Condiciones de contorno y resonancias.
- Pulsos, trenes de ondas y ondas no sinusoidales.

### 9.8.3 Acústica

- Presión sonora, intensidad, nivel de presión sonora y decibelios.
- Impedancia acústica, reflexión y transmisión.
- Fuentes, propagación, absorción y atenuación.
- Doppler, batidos, resonadores, tubos y cavidades.
- Modos acústicos y ondas estacionarias.
- Potencia acústica y directividad en modelos básicos.
- Ruido, espectro y análisis temporal.

**Visualizaciones:** desplazamiento, velocidad y presión como campos; animación de ondas; nodos y vientres; modos normales; curvas de resonancia; espectrogramas, FFT, espectros, mapas de presión sonora y diagramas de fase. Las amplitudes de presión, intensidad y potencia no se confundirán en escalas logarítmicas.

## 9.9 Termodinámica y transferencia de calor

### 9.9.1 Fundamentos y sistemas

- Sistema, entorno, frontera, propiedades intensivas/extensivas y estados.
- Equilibrio térmico y principio cero.
- Temperatura, escalas y termometría.
- Presión, volumen, composición y ecuaciones de estado.
- Sustancias puras, mezclas y cambios de fase cuando existan modelos/datos.
- Tablas y diagramas de propiedades con fuente, versión e interpolación declaradas.

### 9.9.2 Primer principio y procesos

- Energía interna, calor, trabajo, entalpía y capacidades caloríficas.
- Sistemas cerrados y volúmenes de control.
- Procesos isotermos, isóbaros, isócoros, adiabáticos y politrópicos.
- Gases ideales y modelos de gases reales con dominio de validez.
- Trabajo de frontera, trabajo de eje y balances de energía.
- Ciclos termodinámicos y máquinas térmicas.

### 9.9.3 Segundo principio y exergía

- Entropía, reversibilidad e irreversibilidad.
- Desigualdad de Clausius y generación de entropía.
- Ciclos de Carnot, motores, refrigeradores y bombas de calor.
- Rendimiento y COP.
- Exergía y destrucción de exergía como módulo avanzado.
- Balances de entropía en sistemas cerrados y abiertos.

### 9.9.4 Ciclos y sistemas térmicos

- Carnot, Otto, Diesel, Brayton, Rankine y Stirling en el nivel que permitan sus modelos.
- Compresión/expansión, turbinas, compresores, bombas, intercambiadores y cámaras.
- Ciclos reales con eficiencias isentrópicas y pérdidas declaradas.
- Refrigeración y bombas de calor.
- Sistemas combinados y análisis paramétrico.

### 9.9.5 Transferencia de calor

- Conducción estacionaria y transitoria, ley de Fourier y resistencias térmicas.
- Geometrías planas, cilíndricas y esféricas.
- Convección natural/forzada con correlaciones y rangos de validez.
- Radiación térmica, Stefan-Boltzmann, emisividad y factores de forma.
- Aletas, aislamiento, contactos térmicos e intercambiadores.
- Problemas 1D/2D/3D y redes térmicas reducidas.
- Números adimensionales: Biot, Fourier, Nusselt, Prandtl, Reynolds y Grashof según el modelo.

**Visualizaciones:** diagramas p-V, T-S, h-s y T-v; ciclos animados; tablas de estados; perfiles de temperatura; redes de resistencias; mapas térmicos; flujos de calor; curvas transitorias; balances energéticos y de entropía. Los diagramas termodinámicos deben indicar sentido del ciclo y convención de signos.

## 9.10 Física estadística y materia

### 9.10.1 Mecánica estadística

- Microestados, macroestados, multiplicidad y entropía de Boltzmann.
- Ensambles microcanónico, canónico y gran canónico en el alcance implementado.
- Distribuciones de Maxwell-Boltzmann, Bose-Einstein y Fermi-Dirac.
- Función de partición, energía media, fluctuaciones y capacidades caloríficas.
- Estadística clásica/cuántica y criterios de transición.
- Gases ideales clásicos y degenerados como modelos diferenciados.

### 9.10.2 Materia condensada y sólidos

- Redes cristalinas, celdas, planos, índices de Miller y difracción de rayos X a nivel básico.
- Vibraciones de red, fonones y capacidad calorífica.
- Bandas de energía, gap, densidad de estados y nivel de Fermi.
- Metales, aislantes y semiconductores.
- Portadores, dopaje, movilidad y conductividad.
- Dieléctricos, polarización, susceptibilidad y pérdidas.
- Magnetismo en sólidos, dominios e histéresis.
- Superconductividad y efecto Meissner en modelos introductorios.
- Propiedades mecánicas, térmicas y eléctricas de materiales con tablas trazables.

**Visualizaciones:** red cristalina 3D, planos y direcciones, diagramas E-k, bandas y gap, densidad de estados, ocupación de Fermi-Dirac, distribución de portadores, curvas I-V conceptuales, histéresis B-H y propiedades frente a temperatura.

## 9.11 Óptica geométrica y física

### 9.11.1 Óptica geométrica

- Reflexión y refracción, Snell, reflexión total interna y ángulo de Brewster.
- Espejos planos y esféricos, lentes delgadas y sistemas de lentes.
- Convenciones de signos, ecuación de Gauss y aumentos.
- Sistemas centrados y matrices ABCD.
- Dioptrios, interfaces y sistemas paraxiales.
- Instrumentos ópticos básicos: lupa, microscopio y telescopio.
- Aberraciones como extensión y con fidelidad declarada.

### 9.11.2 Óptica ondulatoria

- Interferencia de dos y múltiples fuentes.
- Young, películas delgadas, interferómetros y coherencia.
- Difracción de Fresnel/Fraunhofer, rendija, abertura circular y redes.
- Polarización, ley de Malus, Jones y Stokes cuando proceda.
- Birrefringencia, retardadores y actividad óptica.
- Dispersión cromática, velocidad de grupo y pulsos ópticos.
- Fibra óptica y guiado modal como extensión coordinada con SignalsLab.

**Visualizaciones:** diagramas de rayos editables, construcción de imágenes, matrices ABCD, frentes de onda, patrones de interferencia/difracción, distribución de intensidad, espectro, elipses de polarización, esfera de Poincaré cuando se implemente y animaciones de propagación. Las figuras deben respetar fase, coherencia, escala y condiciones de observación.

## 9.12 Física moderna, cuántica, atómica, nuclear y partículas

### 9.12.1 Fundamentos cuánticos

- Cuantización, fotones, cuerpo negro, fotoeléctrico y Compton.
- De Broglie, dualidad onda-partícula y principio de incertidumbre.
- Estados, funciones de onda, normalización, operadores y observables.
- Ecuación de Schrödinger independiente y dependiente del tiempo en sistemas abordables.
- Pozos, barreras, oscilador armónico, túnel y potenciales por tramos.
- Valores propios, degeneración y condiciones de contorno.
- Superposición, evolución temporal, medición y probabilidades.
- Espín y sistemas de dos niveles como extensión avanzada.

### 9.12.2 Física atómica y molecular

- Modelo de Bohr como aproximación histórica y espectros de hidrógeno.
- Niveles, transiciones, series espectrales y reglas de selección en el alcance.
- Estructura electrónica y orbitales atómicos a nivel declarado.
- Espectros moleculares rotacionales/vibracionales como extensión.
- Interacción luz-materia y absorción/emisión.

### 9.12.3 Física nuclear

- Estructura nuclear, defecto de masa y energía de enlace.
- Estabilidad, modelos nucleares introductorios y valle de estabilidad.
- Desintegración alfa, beta y gamma, actividad y semivida.
- Reacciones, fisión, fusión y valor Q.
- Interacción y atenuación de radiación en materia en modelos declarados.
- Dosimetría introductoria y protección radiológica solo con fuentes y límites adecuados.

### 9.12.4 Física de partículas

- Familias de partículas, leptones, quarks, hadrones y bosones.
- Carga, número bariónico/leptónico, sabor y otras cantidades conservadas.
- Cinemática relativista de colisiones y umbrales.
- Diagramas de interacción a nivel conceptual, sin confundirlos con cálculo exacto de amplitudes.
- Reacciones permitidas/prohibidas según leyes de conservación.
- Vida media, canales de desintegración y secciones eficaces cuando haya datos.

### 9.12.5 Relatividad

- Relatividad especial, transformaciones de Lorentz y simultaneidad.
- Tiempo propio, dilatación temporal, contracción y composición de velocidades.
- Cuadrivectores, energía-momento e invariantes.
- Colisiones y umbrales relativistas.
- Equivalencia masa-energía y dinámica relativista.
- Introducción a espacio-tiempo y relatividad general en nivel conceptual; soluciones exactas de Einstein no se asumirán cubiertas por el motor introductorio.

**Visualizaciones:** ψ(x), densidad de probabilidad, nodos y estados; niveles y transiciones; túnel y barreras; bandas; espectros; diagramas de energía-momento; diagramas espacio-tiempo y conos de luz; curvas de desintegración y balances de reacciones. La representación de una función de onda compleja deberá separar módulo, fase y densidad de probabilidad.

## 9.13 Física experimental, metrología y tratamiento de datos

- Magnitudes medidas, resolución, rango, calibración, trazabilidad y certificados de instrumentos.
- Errores sistemáticos, aleatorios, resolución, deriva y sesgo.
- Incertidumbre tipo A/B, incertidumbre combinada y expandida, propagación lineal y Monte Carlo.
- Cifras significativas y redondeo coherente con la incertidumbre.
- Regresión lineal/no lineal, mínimos cuadrados, ponderación y análisis de residuos.
- Ajuste de parámetros, intervalos de confianza, correlación y detección de outliers con criterios explícitos.
- Comparación entre modelo y experimento, residuos normalizados y pruebas de bondad de ajuste.
- Importación de CSV y formatos científicos, unidades por columna y metadatos de adquisición.
- Repetición de medidas, propagación de incertidumbre y registro de condiciones ambientales.
- Diseño de experimentos, variables controladas y análisis de sensibilidad.
- Informes de laboratorio reproducibles con datos originales, procesado y conclusiones separadas.

**Visualizaciones:** puntos experimentales con barras de error, curvas ajustadas, bandas de confianza/predicción, residuos, histogramas, distribución, correlaciones, calibraciones y comparación teoría-experimento. Nunca se dibujará una línea ideal ocultando la dispersión de los datos.

## 9.14 Física computacional y métodos numéricos

### 9.14.1 Métodos generales

- Resolución simbólica y simplificación bajo hipótesis.
- Raíces, optimización y sistemas algebraicos.
- Integración numérica, cuadratura adaptativa y tratamiento de singularidades.
- EDO: Euler, Runge-Kutta, métodos adaptativos, Verlet/symplectic cuando corresponda.
- EDP: diferencias finitas, volúmenes finitos, elementos finitos y métodos espectrales como familias, con implementación y validación separadas.
- Álgebra lineal, autovalores, autovectores y modos.
- Monte Carlo, muestreo, propagación de incertidumbre y análisis de sensibilidad.
- Ajuste de parámetros, problemas inversos y regularización.
- Estabilidad, convergencia, consistencia y estimación de error numérico.

### 9.14.2 Contrato de simulación

Toda simulación declarará:
- Variables de estado y ecuaciones.
- Condiciones iniciales y de frontera.
- Parámetros, unidades y escalas características.
- Método, paso temporal/espacial, tolerancias y criterio de parada.
- Conservación esperada y magnitudes monitorizadas.
- Convergencia y refinamiento de malla/paso.
- Error numérico, sensibilidad e incertidumbre.
- Coste computacional y límites.
- Datos y versión reproducible.

El sistema distinguirá error físico del modelo, error de discretización, error de integración, error de redondeo y error de datos.

## 9.15 Sistema de visualización científica obligatorio

**Las gráficas, dibujos, diagramas y animaciones son una parte esencial de PhysicsLab.** Cada campo tendrá visualizaciones diseñadas para explicar su física, no solo gráficas genéricas. La interfaz permitirá pasar de la ecuación a la geometría, de la geometría a la evolución temporal y de esta a los valores cuantitativos.

### 9.15.1 Reglas visuales transversales

- Cada figura indicará título, variables, unidades, ejes, escala, marco de referencia, condiciones y leyenda.
- Se distinguirán hipótesis, datos medidos, curvas ajustadas, resultados calculados, referencias y predicciones.
- Los vectores tendrán dirección, sentido y escala; los campos tendrán leyenda de magnitud y unidades.
- Los diagramas incluirán símbolos, conectores, nodos, referencias y convenciones de signo.
- El usuario podrá inspeccionar valores exactos y coordenadas; no se dependerá solo de una imagen.
- Se admitirán zoom, pan, selección, cursores, anotaciones, comparación y exportación.
- Se indicarán las escalas logarítmicas, normalizaciones, proyecciones y exageraciones geométricas.
- Los colores no serán el único canal informativo; se usarán trazos, símbolos, etiquetas y paletas accesibles.
- Se sincronizarán gráficas relacionadas y el instante seleccionado con la animación.
- Las figuras de informes tendrán calidad editorial y metadatos reproducibles.

### 9.15.2 Catálogo visual mínimo por campo

| Campo | Gráficas, dibujos y visualizaciones obligatorias |
|---|---|
| Cinemática | Trayectoria 2D/3D, x(t), v(t), a(t), hodógrafa, vectores, curvatura, comparación de marcos y animación |
| Estática | DCL editable, fuerzas y momentos, apoyos, reacciones, polígono de fuerzas y regiones de equilibrio |
| Dinámica | DCL por cuerpo, diagramas de interacción, fuerzas vs. tiempo, respuesta temporal, fase y animación de sistemas acoplados |
| Energía | U(x), F(x), niveles de energía, regiones permitidas, retrato de fase y balance energético |
| Partículas/colisiones | Centro de masas, vectores de momento, impulsos, trayectorias pre/post y balance de energía |
| Sólido rígido | Modelo 3D, ejes principales, tensor de inercia, ω/L/τ, precesión y curvas angulares |
| Gravitación | Líneas de campo, equipotenciales, superficies de potencial, órbitas, energía y animación de masas |
| Fluidos | Líneas de corriente, trayectorias, perfiles, mapas de presión/velocidad, secciones y campos vectoriales |
| Elasticidad | Geometría, cargas, apoyos, mallas, deformada, tensión, deformación y curva esfuerzo-deformación |
| Electrostática | Distribución de carga, líneas E, mapas V, equipotenciales, superficies gaussianas y perfiles por tramos |
| Capacidad/dieléctricos | Cortes técnicos, capas, E/D/P, potencial, energía, fuerzas y mapas de campo |
| Corriente | Diagramas de red, sentido de corriente, J/E, potencial, potencia y densidad de Joule |
| Magnetismo | Líneas B/H, vectores, cortes, trayectorias de Lorentz, espiras y mapas de magnetización |
| Inducción | Flujo, FEM, corriente, fuerza, potencia, campos inducidos y animación temporal |
| Maxwell | Campos E/B/H/D sincronizados, flujo, contornos, Poynting y propagación de campos |
| Ondas EM | Frentes de onda, E/H con fase, fasores, polarización, (z,t), espectro, reflexión/transmisión y Poynting |
| Oscilaciones | x/v/a, fase, retrato de fase, resonancia, amplitud/fase vs. frecuencia y modos normales |
| Ondas mecánicas | Perfiles espaciales, mapas x-t, ondas estacionarias, nodos, interferencia y animación |
| Acústica | Presión, intensidad, dB, espectro, espectrograma, resonancias, Doppler y mapas acústicos |
| Termodinámica | p-V, T-S, h-s, T-v, ciclos, estados, tablas y balances |
| Calor | Redes térmicas, perfiles, mapas de temperatura, flujos y respuesta transitoria |
| Estadística | Distribuciones, histogramas, partición, ocupación, fluctuaciones y comparación de ensambles |
| Óptica geométrica | Diagramas de rayos, lentes, espejos, imágenes, matrices ABCD y aberraciones |
| Óptica ondulatoria | Frentes, interferencia, difracción, intensidad, polarización, Jones/Stokes y espectro |
| Cuántica | Función de onda compleja, módulo, fase, probabilidad, nodos, niveles y animación de evolución |
| Atómica/nuclear | Niveles, espectros, transiciones, curvas de desintegración, balances y diagramas de reacción |
| Partículas/relatividad | Diagramas energía-momento, cuadrivectores, espacio-tiempo, conos de luz y colisiones |
| Materiales | Redes 3D, bandas E-k, DOS, Fermi, curvas I-V, B-H, propiedades vs. temperatura |
| Experimental | Puntos y barras de error, ajuste, residuos, calibración, histogramas y bandas de confianza |
| Computacional | Malla, condiciones de contorno, convergencia, mapas de error, campos, animaciones y Monte Carlo |

### 9.15.3 Dibujos técnicos y diagramas

Se requiere un editor/visor vectorial para:
- DCL, esquemas de fuerzas, restricciones, poleas, apoyos y geometría de sistemas.
- Esquemas de condensadores, conductores, dieléctricos, espiras, bobinas y fuentes.
- Diagramas de circuitos físicos sencillos, redes y convenciones de referencia, con enlace a CircuitsLab para electrónica detallada.
- Secciones de medios, interfaces, capas y condiciones de contorno.
- Diagramas de rayos, lentes, espejos, interferómetros y montajes ópticos.
- Esquemas de experimentos, sensores, instrumentos y conexiones.
- Redes cristalinas, celdas, planos y estructuras de materiales.
- Diagramas de energía, niveles, transiciones y reacciones.
- Diagramas de proceso, ciclos, volúmenes de control y balances.

Los elementos deberán ser seleccionables, editables cuando proceda, dimensionables, etiquetables y exportables como SVG/PDF. Si se requiere editar nodos y conectores, no se aceptará una imagen raster como sustituto.

### 9.15.4 Escenas 3D y campos

- Visualización de geometrías y sistemas de referencia.
- Vectores, campos, líneas de campo, superficies equipotenciales y mapas escalares.
- Cortes, secciones, isosuperficies, streamlines y glyphs.
- Mallas y condiciones de contorno para simulaciones.
- Control de cámara, capas, transparencia, escala y clipping.
- Selección de punto para consultar magnitudes y unidades.
- Comparación de escenas y estados temporales.

La densidad de líneas y la escala de vectores no se interpretarán como magnitudes físicas si son normalizaciones visuales; se declarará el criterio de dibujo.

### 9.15.5 Animaciones y controles temporales

Las animaciones representarán estados calculados, no transiciones arbitrarias. Incluirán reproducir/pausar, paso, velocidad, scrubber, tiempo físico, reinicio y consulta de magnitudes. Se contemplan movimiento, colisiones, oscilaciones, propagación de ondas, rotación, campos variables, inducción, transferencia de calor, procesos y ciclos, rayos, interferencia, evolución cuántica y simulaciones numéricas.

La interpolación entre pasos será identificada; no se presentará como un estado numérico resuelto. Las escalas temporales y espaciales podrán comprimirse para visualización, con indicación explícita.

### 9.15.6 Gráficas, informes y exportación

- Exportación de figuras vectoriales SVG/PDF y raster PNG con resolución configurable.
- Exportación de datos CSV y formatos científicos adecuados con unidades y metadatos.
- Guardado de diagramas editables dentro del proyecto.
- Inclusión de figura, pie, leyenda, método, unidades, hipótesis, fuente y versión en informes.
- Reproducción de figuras a partir del escenario guardado.
- No usar capturas de pantalla como único medio de exportación científica.

### 9.15.7 Verificación visual

- Comprobar ejes, unidades, escalas, transformaciones y convenciones.
- Contrastar vectores/campos con casos analíticos y simetrías.
- Comprobar integrales visualizadas frente a resultados numéricos.
- Validar la geometría de rayos, DCL, superficies, cortes y mallas.
- Probar sincronización entre animación, gráfica y tabla.
- Comprobar que el renderizador no altera resultados.
- Probar exportación, accesibilidad, rendimiento y regresión visual.
- Verificar que incertidumbre, datos ausentes y estados no soportados se representan correctamente.

## 9.16 Experiencia académica y flujo de resolución

El flujo común será:

1. Seleccionar disciplina y subcampo o describir el fenómeno.
2. Elegir un ejercicio oficial, una muestra canónica, un problema guiado o un escenario propio.
3. Interpretar el enunciado: incógnitas, datos, unidades, geometría y condiciones.
4. Dibujar/inspeccionar el sistema físico y definir ejes, signos y referencias.
5. Declarar hipótesis y seleccionar el modelo físico.
6. Formular ecuaciones y comprobar dimensiones.
7. Resolver analíticamente, numéricamente o mediante una combinación.
8. Mostrar desarrollo paso a paso, con explicación física y algebraica.
9. Verificar por un camino independiente y revisar balances.
10. Interpretar el resultado, comprobar órdenes de magnitud y límites.
11. Explorar gráficas, diagramas, escenas y parámetros.
12. Guardar la sesión, resultados, datos, evidencias y un informe reproducible.

### 9.16.1 Modos de aprendizaje

- **Aprender:** teoría contextual, definiciones, derivaciones, ejemplos y visualización manipulable.
- **Practicar:** ejercicios graduados, pistas, pasos y retroalimentación.
- **Resolver:** problema completo con procedimiento y verificación.
- **Experimentar:** configuración de montaje, adquisición/importación, ajuste e incertidumbre.
- **Simular:** condiciones iniciales/frontera, parámetros, método y análisis temporal/espacial.
- **Investigar:** escenario abierto, comparación de modelos, sensibilidad y exportación.
- **Examinar:** condiciones y formato de pruebas oficiales, sin revelar soluciones cuando el modo lo prohíba.

### 9.16.2 Corrector físico

El corrector distinguirá:
- Resultado numérico incorrecto.
- Unidad o dimensión incorrecta.
- Convención de signo o dirección equivocada.
- Hipótesis física incompatible.
- Ley física mal seleccionada.
- Procedimiento incompleto o inválido.
- Error algebraico o de cálculo.
- Aproximación aplicada fuera de su dominio.
- Redondeo prematuro o cifras significativas incorrectas.
- Resultado correcto por camino no justificado.
- Resultado no verificable por falta de datos.

No marcará como correcto un resultado que coincida por casualidad si el razonamiento contradice el modelo. Admitirá expresiones equivalentes, cambios de unidades y métodos alternativos válidos.

## 9.17 Fuentes académicas y trazabilidad de ejercicios

- Cada ejercicio tendrá identificador, fuente, edición, página, convocatoria, apartado y estado de transcripción.
- Se separarán ejercicios oficiales, ejercicios de libros, ejemplos docentes y ejercicios originales generados por reglas.
- La solución oficial será un oráculo para el caso concreto, no prueba de universalidad.
- Los enunciados, figuras y soluciones se conservarán con sus derechos y límites de uso.
- Los problemas de M. Net, exámenes UPC y módulos de fotónica se vincularán a las áreas pertinentes sin duplicar la fuente.
- La matriz ejercicio→operación→modelo→visualización→test→evidencia será consultable.
- Un enunciado ambiguo se marcará y no se usará como caso dorado hasta resolver la ambigüedad.

## 9.18 Interoperabilidad y formatos

- CSV/TSV para medidas y series tabulares con esquema de unidades.
- JSON versionado para peticiones, escenarios y resultados.
- SVG/PDF/PNG para figuras y diagramas.
- HDF5/NetCDF cuando el tamaño y estructura de datos científicos lo justifiquen.
- VTK/VTU u otro formato de malla interoperable cuando se incorporen campos numéricos 2D/3D.
- Formatos de datos experimentales y espectrales con metadatos y unidades.
- Exportación de expresiones LaTeX y tablas de resultados.
- Importación con validación de esquema, unidades, valores finitos y procedencia.

La interoperabilidad no autoriza a interpretar automáticamente un archivo ambiguo. Se mostrará una vista previa del mapeo de columnas, magnitudes y unidades antes de procesar.

## 9.19 Arquitectura de producto e interfaz

- PhysicsLab estará integrado en AcademicCore y reutilizará Learn, Practice, documentos, unidades comunes, resultados, evaluación y persistencia.
- La interfaz tendrá navegación por disciplina, subcampo, modelo, ejercicio y visualización.
- La experiencia debe evolucionar hacia la arquitectura nativa de AcademicCore; la migración PySide6/Qt Quick-QML seguirá el roadmap general y no se confundirá con el motor físico.
- Los motores serán independientes de la UI; las vistas consumirán resultados tipados y datos de visualización, no leerán internals de funciones.
- Las gráficas y diagramas compartirán una capa de presentación científica reutilizable, con adaptadores específicos por disciplina.
- Las operaciones largas mostrarán progreso, cancelación segura y estado.
- Se conservarán configuraciones, ejecuciones, figuras y trazas en proyectos reproducibles.
- No se exigirá conexión a servicios externos ni API keys para el núcleo determinista y científico.

## 9.20 Requisitos no funcionales

- Determinismo cuando el método y la semilla lo permitan.
- Precisión y tolerancias documentadas por operación.
- Rendimiento escalable y cancelación de simulaciones.
- Separación entre cálculo, presentación y persistencia.
- Seguridad al importar datos y procesar archivos.
- Accesibilidad, internacionalización y claridad de unidades.
- Compatibilidad Windows y empaquetado coherente con AcademicCore.
- Logs científicos sin pérdida de información crítica.
- Versionado de modelos, constantes, datos y formatos.
- Reproducibilidad de resultados y figuras.
- Manejo explícito de errores, singularidades, divergencias y datos fuera de dominio.

## 9.21 Fronteras con otros laboratorios

- **MathLab:** álgebra, cálculo, ecuaciones diferenciales, integración, matrices y análisis numérico genérico. PhysicsLab define el modelo físico y consume esas capacidades; MathLab no importa PhysicsLab.
- **CircuitsLab:** diseño y análisis detallado de circuitos eléctricos/electrónicos, componentes, redes y dispositivos. PhysicsLab cubre las leyes físicas de carga, campo, conducción, magnetismo e inducción.
- **SignalsLab:** tratamiento de señales, transformadas y sistemas de señal. PhysicsLab cubre la propagación física de ondas y su interacción con medios; el procesado de señales se delega.
- **DigitalLab:** lógica y sistemas digitales; solo se conecta cuando una práctica física requiera instrumentación o adquisición digital.
- **AerospaceLab:** dinámica orbital de misión, subsistemas y telecomunicaciones espaciales. PhysicsLab proporciona fundamentos físicos reutilizables; AerospaceLab es dueño del flujo de ingeniería aeroespacial.
- Los contratos entre laboratorios serán explícitos, tipados y versionados. No se duplicará un motor bajo otro nombre.

## 9.22 Verificación y validación por niveles

Se aplicarán niveles diferenciados:
- **V0 — contrato:** entradas, salidas, unidades, errores y datos requeridos.
- **V1 — fórmula:** identidades, límites y casos analíticos.
- **V2 — oráculo independiente:** segunda implementación o principio físico independiente.
- **V3 — casos oficiales:** comparación con soluciones publicadas o exámenes originales.
- **V4 — numérico:** convergencia, refinamiento de paso/malla y estabilidad.
- **V5 — propiedades físicas:** conservación, simetrías, positividad, reciprocidad y balances.
- **V6 — dominio:** barridos de parámetros, singularidades, casos límite y regímenes.
- **V7 — mutación:** capacidad de detectar errores introducidos deliberadamente.
- **V8 — visual:** representación, unidades, geometría, exportación y sincronización.
- **V9 — experimental:** contraste con datos medidos y su incertidumbre cuando existan.

Una operación no heredará el nivel de otra. Un test interno no es certificación; un caso oficial no valida todos los regímenes; una visualización correcta no prueba el cálculo subyacente.

### 9.22.1 Verificadores por disciplina

- Mecánica: energía/momento/momento angular, dinámica directa vs. integración y soluciones de referencia.
- Fluidos: continuidad, balances, soluciones canónicas y convergencia de malla.
- Electromagnetismo: Gauss, Ampère, Faraday, continuidad de carga, condiciones de contorno y Poynting.
- Ondas: ecuación de onda, relaciones de dispersión, energía, condiciones de contorno y espectro.
- Termodinámica: balances de masa/energía/entropía, ecuaciones de estado y límites reversibles.
- Óptica: trazado de rayos vs. matrices, Fresnel, conservación de energía y patrones analíticos.
- Cuántica: normalización, ortogonalidad, valores propios, probabilidades y límites clásicos.
- Física estadística: normalización de distribuciones, límites termodinámicos y relaciones entre ensambles.
- Experimental: residuos, incertidumbre, calibración y recuperación de parámetros sintéticos conocidos.

## 9.23 Matriz maestra y control de cobertura

Cada requisito atómico debe registrar:
- ID estable.
- Disciplina y subdisciplina.
- Descripción y alcance exacto.
- Modelo y ecuaciones.
- Datos, constantes y procedencia.
- Estado de implementación.
- Nivel de verificación/validación.
- Ruta de UI y flujo académico.
- Gráficas, dibujos y visualizaciones asociadas.
- Ejercicios y referencias.
- Tests, oráculos, tolerancias y limitaciones.
- Responsable de integración y dependencias.

Las cifras históricas de 138, 149, 196 o 198 elementos mencionadas en documentos distintos no se combinarán como si midieran la misma unidad. Antes de declarar cobertura global se normalizarán operaciones, alias, motores universales, casos de examen y entradas de UI en un catálogo canónico.

## 9.24 Priorización por oleadas

1. **Oleada 0 — reconciliación:** catálogo canónico, estado real, dependencias, trazabilidad y corrección de documentación histórica.
2. **Oleada 1 — núcleo común:** contratos, unidades, constantes, hipótesis, procedimientos, corrector y resultados tipados.
3. **Oleada 2 — cobertura física fundamental:** cerrar lagunas en mecánica, electromagnetismo, termodinámica, ondas y óptica; reutilizar motores ya existentes.
4. **Oleada 3 — visualización científica:** gráficas por disciplina, DCL, campos, rayos, ciclos, animaciones y paneles coordinados conectados a datos reales.
5. **Oleada 4 — experimentación y simulación:** datos experimentales, incertidumbre, EDO/EDP, convergencia y modelos numéricos.
6. **Oleada 5 — física moderna y materiales:** ampliar modelos cuánticos, estadísticos, nucleares, relativistas y de estado sólido con límites claros.
7. **Oleada 6 — validación externa:** casos publicados, oráculos independientes, referencias experimentales y revisión técnica de modelos avanzados.

No se añadirá un motor nuevo si una capacidad existente no está inventariada, expuesta, explicada y validada primero, salvo que sea una dependencia demostrada.

## 9.25 Escenarios y problemas de referencia

Se definen familias de escenarios integradores:
- **P-01 Mecánica de sistema acoplado:** poleas, bloques, rozamiento, tensiones, energía y pérdida de contacto.
- **P-02 Dinámica 2D/3D:** trayectoria, marcos, fuerza variable y comparación Newton-energía.
- **P-03 Sólido rígido:** rodadura, inercia, torque, energía y precesión.
- **P-04 Gravitación:** campo/potencial, órbita, energía y perturbación.
- **P-05 Fluido:** hidrostática, continuidad, Bernoulli, viscosidad y pérdidas.
- **P-06 Electrostática multicapa:** cargas, conductores, dieléctricos, Gauss, potencial y fuerza.
- **P-07 Red de corriente continua:** Kirchhoff, potencia, resistividad y calentamiento.
- **P-08 Magnetismo e inducción:** trayectoria de carga, flujo, FEM, corriente y balance energético.
- **P-09 Maxwell y onda EM:** campos, polarización, interfaz, Poynting y propagación.
- **P-10 Oscilador forzado:** transitorio, resonancia, fase, energía y factor Q.
- **P-11 Acústica:** fuente móvil, Doppler, resonancia y espectro.
- **P-12 Ciclo termodinámico:** estados, p-V, T-S, trabajo, calor y entropía.
- **P-13 Transferencia de calor:** conducción/convección/radiación y respuesta transitoria.
- **P-14 Óptica geométrica:** sistema de lentes, rayos, imagen y matrices ABCD.
- **P-15 Interferencia/difracción:** coherencia, patrón espacial y distribución de intensidad.
- **P-16 Cuántica 1D:** pozo, barrera, estados, normalización y túnel.
- **P-17 Física atómica/nuclear:** niveles, espectro, desintegración y balance energético.
- **P-18 Relatividad:** cuadrimomento, colisión y umbral.
- **P-19 Material semiconductor:** bandas, Fermi, portadores y temperatura.
- **P-20 Laboratorio experimental:** medidas, ajuste, incertidumbre y contraste con modelo.

Cada escenario tendrá una formulación reproducible, datos, hipótesis, solución de referencia, tolerancias, pruebas y visualizaciones esperadas.

## 9.26 Requisitos iniciales estables de PhysicsLab

Los siguientes IDs amplían el registro y deben mantenerse estables. Son objetivos de especificación, no afirmaciones de implementación.

| ID | Requisito | Prioridad |
|---|---|---|
| PHY-CORE-001 | Modelo físico versionado con geometría, condiciones, hipótesis y unidades | P0 |
| PHY-CORE-002 | Catálogo de constantes y convenciones trazables | P0 |
| PHY-CORE-003 | Contrato único de resultados, trazas, avisos e incertidumbre | P0 |
| PHY-CORE-004 | Corrector que diagnostica error físico, dimensional, algebraico y de procedimiento | P0 |
| PHY-MEC-001 | Cinemática vectorial y marcos de referencia | P0 |
| PHY-MEC-002 | Estática y DCL editable | P0 |
| PHY-MEC-003 | Dinámica newtoniana y sistemas acoplados | P0 |
| PHY-MEC-004 | Trabajo, energía, potenciales y estabilidad | P0 |
| PHY-MEC-005 | Sistemas de partículas, colisiones y momento | P1 |
| PHY-MEC-006 | Sólido rígido, tensor de inercia y rotación 3D | P1 |
| PHY-GRA-001 | Campo, potencial y dinámica gravitatoria | P1 |
| PHY-FLU-001 | Hidrostática e hidrodinámica con hipótesis | P1 |
| PHY-FLU-002 | Viscosidad, pérdidas y perfiles de flujo | P2 |
| PHY-ELC-001 | Cargas, campo, potencial y Gauss | P0 |
| PHY-ELC-002 | Conductores, dieléctricos y condiciones de contorno | P0 |
| PHY-ELC-003 | Capacidad, energía y fuerzas | P0 |
| PHY-COR-001 | Corriente, conducción y redes DC | P0 |
| PHY-MAG-001 | Lorentz, Biot-Savart y Ampère | P0 |
| PHY-IND-001 | Faraday-Lenz, inductancia y balances energéticos | P0 |
| PHY-MAX-001 | Maxwell, potenciales y continuidad | P1 |
| PHY-MAX-002 | Ondas EM, polarización, medios y Poynting | P1 |
| PHY-WAV-001 | Osciladores, amortiguamiento y resonancia | P0 |
| PHY-WAV-002 | Ondas mecánicas, estacionarias y dispersión | P1 |
| PHY-ACU-001 | Acústica, Doppler, espectro y resonadores | P1 |
| PHY-TER-001 | Estados, procesos y primer principio | P0 |
| PHY-TER-002 | Segundo principio, entropía y ciclos | P0 |
| PHY-CAL-001 | Conducción, convección y radiación térmica | P1 |
| PHY-STA-001 | Distribuciones y fundamentos de mecánica estadística | P2 |
| PHY-OPT-001 | Óptica geométrica y matrices ABCD | P0 |
| PHY-OPT-002 | Interferencia, difracción y polarización | P1 |
| PHY-QNT-001 | Estados, Schrödinger y problemas cuánticos 1D | P1 |
| PHY-ATM-001 | Niveles y espectros atómicos/moleculares | P2 |
| PHY-NUC-001 | Desintegración, reacciones y energía de enlace | P2 |
| PHY-PAR-001 | Partículas y leyes de conservación | P2 |
| PHY-REL-001 | Relatividad especial y cuadrivectores | P1 |
| PHY-MAT-001 | Bandas, portadores y materiales semiconductores | P1 |
| PHY-EXP-001 | Incertidumbre, calibración y propagación | P0 |
| PHY-EXP-002 | Regresión, residuos y comparación teoría-experimento | P0 |
| PHY-CMP-001 | Integradores y análisis de convergencia | P1 |
| PHY-CMP-002 | Solución numérica de campos/EDP por métodos declarados | P2 |
| PHY-VIS-001 | Motor de gráficas científicas con inspección y exportación | P0 |
| PHY-VIS-002 | Editor/visor de dibujos técnicos y diagramas físicos | P0 |
| PHY-VIS-003 | Visualización 2D/3D de campos, geometrías y mallas | P1 |
| PHY-VIS-004 | Animación temporal sincronizada con datos calculados | P1 |
| PHY-VIS-005 | Paneles coordinados y layouts reproducibles | P1 |
| PHY-VIS-006 | Pruebas visuales, científicas, accesibles y de rendimiento | P0 |
| PHY-VIS-007 | Visualización de incertidumbre, dispersión y residuos | P1 |
| PHY-ACA-001 | Flujo de aprendizaje, práctica, resolución y laboratorio | P0 |
| PHY-ACA-002 | Trazabilidad de ejercicios oficiales y fuentes | P0 |
| PHY-INT-001 | Interoperabilidad de datos, figuras y escenarios | P1 |

Prioridades: P0 = cimientos y requisitos sin los que el laboratorio no cumple su función; P1 = núcleo profesional/académico; P2 = capacidades avanzadas que requieren datos, modelos o infraestructura adicional.

## 9.27 Criterios globales de aceptación y mantenimiento

PhysicsLab no se considerará completo por acumular un número alto de calculadoras. Se exigirá:

- Cobertura por disciplina y subdisciplina, con huecos explícitos.
- Una sola definición canónica de cada operación y alias controlados.
- Hipótesis, unidades, constantes y convenciones visibles y validadas.
- Procedimientos físicos y matemáticos correctos, no solo resultado final.
- Segundo camino de verificación verdaderamente independiente.
- Casos oficiales y referencias con trazabilidad de fuente y alcance.
- Pruebas de límites, singularidades, regímenes y datos inválidos.
- Gráficas, dibujos y animaciones conectados a los datos del motor y verificados.
- Incertidumbre y limitaciones comunicadas correctamente.
- Integración en Learn/Practice/documentos y persistencia reproducible.
- Documentación sincronizada con código, matrices, tests y UI.

Toda implementación deberá actualizar simultáneamente:
1. Especificación del campo.
2. Catálogo canónico de operaciones y modelos.
3. Matriz de cobertura y estado.
4. Contratos y documentación de API.
5. Tests y oráculos independientes.
6. Muestras y ejercicios.
7. Rutas UI y visualizaciones.
8. Informes y changelog.

Un requisito no pasará a IMPLEMENTADO por existir una función con nombre similar; no pasará a VALIDADO por tener solo tests internos; no pasará a CERTIFICADO por una muestra o un examen aislado. Los estados y las evidencias serán por requisito y por régimen físico.

**Resultado esperado:** PhysicsLab será un laboratorio integrado y multidisciplinar de física, capaz de conectar teoría, procedimiento, cálculo, experimentación, simulación y visualización. Cada disciplina tendrá profundidad propia, instrumentos gráficos adecuados y rigor científico verificable, sin confundir amplitud de la especificación con madurez real de implementación.


---

# 9.28 Auditoría de implementación existente y límites reales (2026-12-11)

Esta sección se ha contrastado con el árbol y los archivos de código de la rama de PhysicsLab, no solo con títulos de documentación. Es una fotografía de auditoría estática: **no se han ejecutado tests en esta revisión**. La presencia de una función, test o gate no equivale por sí sola a certificación integral de toda la disciplina.

## 9.28.1 Capacidades físicas ya presentes

| Área | Evidencia localizada | Lectura correcta del estado |
|---|---|---|
| Electromagnetismo clásico y Maxwell | `physics/maxwell_ones.py`, `electromagnetisme_motor.py`, `electrostatica.py`, `camp_magnetic.py`, `induccio_magnetica.py` | Hay motores para Maxwell, campos, ondas, inducción, Poynting y problemas electromagnéticos. No debe reescribirse como si no existiera. |
| Ondas EM, polarización y pulsos | `ones_electromagnetiques_cw.py`, `ones_electromagnetiques_pulsades.py`, `ones_electromagnetiques_motor.py` | Cobertura sustancial de ondas armónicas y pulsadas, campos fasoriales/temporales, polarización, retardo, sensores y reflexiones. |
| Medios materiales y pérdidas | `medis_dielectrics_magnetics.py`, `medis_amb_perdues.py` | Hay modelos de dieléctricos, conductores, pérdidas, profundidad pelicular, impedancia compleja, Fresnel y balances de potencia. |
| Incidencia y guías | `guies_dones_i_incidencia.py` | Hay incidencia oblicua, contornos y guías rectangulares metálicas / estructuras tipo slab. No se debe inferir de ello un solver completo de fibra óptica o de guías dieléctricas arbitrarias. |
| Óptica | `optica_geometrica_abcd.py`, `optica_ondulatoria.py` | Hay Snell, reflexión total, lentes, ABCD, interferencia, películas, difracción, redes, Malus y Brewster. |
| Física cuántica y estado sólido básico | `physics/cuantica_estat_solid.py` | Hay Planck, fotoeléctrico, Compton, De Broglie, Schrödinger 1D, túnel, Fermi-Dirac, dopaje y conductividad en un modelo simplificado. |
| Materiales semiconductores | `circuits/circuits/fisica_semiconductores.py` | Hay tabla de Si, Ge y GaAs; gap, Nc/Nv/ni, Varshni, portadores, Fermi-Dirac degenerado, dopaje, cristales SC/BCC/FCC/diamante, índices de Miller, unión PN, perfil de carga y diagrama de bandas SVG. |
| Física de dispositivos | `circuits/circuits/calc_dispositivos.py`, `calc_dispositivos_fisica.py`, `fisica_semiconductores.py` | Hay cálculos de unión PN, potenciales, vaciamiento, MOS, transporte y parámetros de dispositivos, con límites explícitos en los modelos. |
| Optoelectrónica | `circuits/circuits/optoelectronica.py` | Hay heterouniones, relación Eg-longitud de onda, LED, láser, fotodiodos/APD, responsividad, ruido, NEP y células solares. Hay UI específica en `ui/optoelectronica.py`. |
| Dispositivos circuitales | Gates F8-H, F8-I, F8-J y F8-K; tests asociados | Hay modelos y análisis circuitales de diodos, BJT, MOSFET, JFET y variantes. Los límites de cada gate siguen siendo vinculantes. |
| Ejercicios EAFO | `tests/test_physics_examenes_parciales_eafo.py`, `...finales_eafo.py`, `...reevaluaciones_eafo.py` | Existe un corpus de pruebas basado en exámenes EAFO. Es evidencia de cobertura de problemas seleccionados, no un sustituto de un mapa completo del temario. |

## 9.28.2 Huecos de integración y afirmaciones que no deben hacerse

1. **PhysicsLab y CircuitsLab están separados en el código.** La UI `ui/physics_lab.py` expone grupos de física general, Maxwell, óptica y semiconductores básicos; la UI de láser, fotodetector, célula solar y otras capacidades optoelectrónicas se encuentra en la parte de ingeniería/circuitos. La especificación debe mostrar esa frontera y permitir navegación e intercambio de modelos sin duplicar fórmulas.
2. **El gap ya existe, pero no es un modelo completo de materiales.** El código calcula Eg y su relación con longitud de onda, y lo usa en bandas, portadores, heterouniones y LED. No hay que crear una segunda calculadora de Eg. Sí falta un modelo común, versionado y extensible de propiedades de materiales, composición, temperatura, incertidumbre y procedencia.
3. **La cristalografía existente no equivale a ciencia de materiales completa.** `calc_cristal` cubre redes y planos de algunas estructuras; no cubre por sí solo diagramas de fase, defectos, difusión, dislocaciones, transformaciones, tratamientos, fractura, fatiga, creep, películas delgadas ni caracterización integral.
4. **Los modelos de dispositivos tienen fronteras concretas.** F8-K documenta MOSFET Level 1, JFET cuadrático y diodos Zener/LED/Schottky/fotodiodo para punto de operación DC; declara fuera transitorio, capacitancias de unión, ruido, temperatura, BSIM/RF y dinámica óptica. F8-J certifica análisis AC de pequeña señal con diodo/BJT, pero declara MOSFET como elemento no soportado por ese camino. No presentar el conjunto como simulador universal de dispositivos.
5. **No se ha localizado un motor de litografía ni de fabricación de obleas.** La búsqueda de código y rutas no encontró un dominio dedicado a litografía, ASML/EUV, resistencias fotosensibles, exposición, overlay, OPC o integración de proceso. Es un hueco real de especificación e implementación.
6. **No se ha identificado un solver integral de fibra óptica.** La guía tipo slab y la óptica general son cimientos reutilizables; modos LP/HE/TE/TM de fibra, V-number, dispersión modal/material/de guía, pérdidas, acoplo y presupuesto óptico requieren cobertura explícita y verificación.
7. **F8-A no es el motor de física de dispositivos.** F8-A es una base de conocimiento y reconocimiento de conceptos de circuitos cuyo propio gate excluye modelos semiconductores y solvers. No debe usarse como prueba de cobertura de física de materiales ni de fabricación.

## 9.28.3 Reglas de estado

- **EXISTENTE-CÓDIGO:** existe implementación identificable; todavía hay que asociar cada requisito con tests, límites y verificación.
- **PARCIAL-CÓDIGO:** existe un caso, modelo o régimen, pero no la familia completa.
- **DOCUMENTADO-SIN-CÓDIGO:** la teoría está especificada, pero no hay implementación identificada.
- **PENDIENTE:** no se encontró implementación ni especificación suficiente.
- **CERTIFICADO:** solo se admite cuando el gate correspondiente y sus evidencias cubren exactamente el requisito y régimen indicado.

Los estados se asignarán a requisitos atómicos, nunca a una disciplina completa por extrapolación.

---

# 9.29 Reparto canónico: dónde vive cada teoría

PhysicsLab no absorberá toda la electrónica por el hecho de que sus fundamentos sean físicos. Se establecen las siguientes responsabilidades:

| Contenido | Laboratorio propietario | Relación / frontera |
|---|---|---|
| Electrostática, magnetostática, inducción y Maxwell | PhysicsLab | Física fundamental de campos y medios. |
| Ondas EM, polarización, reflexión, refracción, Poynting y radiación | PhysicsLab | Fundamentos de propagación y energía. |
| Óptica física, coherencia, interferencia, difracción y óptica de imagen | PhysicsLab | Base física de fotónica y litografía óptica. |
| Estado sólido, estructura de bandas, Eg, Fermi, portadores, dopaje y transporte microscópico | PhysicsLab | Modelo constitutivo que consumen los modelos de dispositivos. |
| Ciencia e ingeniería de materiales | PhysicsLab, dominio PHY-MAT | Propiedades y comportamiento físico de sólidos, películas y materiales funcionales. |
| Física de fabricación: deposición, difusión, implantación, oxidación, litografía, grabado y CMP | PhysicsLab, dominio PHY-FAB | Teoría física y modelos de proceso; no es una práctica obligatoria. |
| Diodos, BJT, MOSFET, JFET, HEMT y dispositivos como componentes | CircuitsLab | Modelos terminales, regiones de operación, punto Q, pequeña señal y circuito. La física microscópica se referencia desde PhysicsLab. |
| Amplificadores, redes, filtros, osciladores, RF y simulación de circuitos | CircuitsLab | No duplicar en PhysicsLab. |
| LED, láser, fotodiodo, APD y célula solar: física de generación/recombinación y conversión | PhysicsLab para el modelo físico; CircuitsLab para el modelo eléctrico y su uso en redes | Un único modelo material/dispositivo compartido, dos vistas de dominio. |
| Fibra óptica, guías dieléctricas, moduladores y enlaces ópticos | PhysicsLab para electromagnetismo/fotónica; SignalsLab/AerospaceLab para sistemas y enlace cuando corresponda | La frontera se decide por nivel físico frente a sistema. |
| Arquitectura de conocimiento de circuitos F8-A | CircuitsLab | No es propietario de la física de semiconductores ni de litografía. |

**Regla de dependencia:** PhysicsLab puede proporcionar propiedades físicas, ecuaciones constitutivas y modelos de materiales a CircuitsLab. CircuitsLab puede consumirlos para resolver componentes y circuitos. No se crearán dos fuentes independientes de Eg, movilidad, permitividad, temperatura o parámetros de material.

---

# 9.30 Ciencia e ingeniería de materiales (PHY-MAT)

El alcance debe ir más allá de la tabla de semiconductores. Incluirá materiales metálicos, cerámicos, polímeros, semiconductores, dieléctricos, magnéticos, superconductores, compuestos, materiales ópticos, materiales 2D y nanomateriales.

## 9.30.1 Estructura y cristalografía
- Redes de Bravais, celdas unidad, sistemas cristalinos y factores de empaquetamiento.
- SC, BCC, FCC, HCP, diamante, zincblenda, wurtzita, perovskitas y estructuras relevantes.
- Índices de Miller y Miller-Bravais, planos, direcciones, espaciados interplanares, densidades lineales/superficiales/volumétricas.
- Factor de estructura, difracción de rayos X, ley de Bragg, selección de reflexiones y estimación de parámetros de red.
- Materiales monocristalinos, policristalinos, amorfos, texturas y orientación.
- Anisotropía cristalina y propiedades tensoriales.

## 9.30.2 Defectos, difusión y microestructura
- Vacantes, intersticiales, sustitucionales, impurezas, dislocaciones, defectos de línea/superficie/volumen y límites de grano.
- Concentración de defectos en equilibrio y energía de formación.
- Difusión de Fick I/II, difusión dependiente de temperatura, Arrhenius, perfiles y profundidad de difusión.
- Difusión intersticial/sustitucional, mecanismos, difusión en superficie y fronteras de grano.
- Nucleación, crecimiento, recristalización, recuperación y tamaño de grano.
- Relación microestructura-propiedad y límites de los modelos efectivos.

## 9.30.3 Diagramas de fase y transformaciones
- Sistemas de uno y varios componentes, solubilidad, fases y regiones.
- Diagramas binarios, regla de la palanca, líneas liquidus/solidus/solvus y eutéctico/eutectoide/peritéctico.
- Transformaciones, cinética, nucleación y crecimiento; diagramas TTT/CCT cuando proceda.
- Tratamientos térmicos, temple, revenido, recocido y endurecimiento por precipitación.
- Equilibrio frente a cinética: no inferir microestructura final solo desde el diagrama de equilibrio.

## 9.30.4 Propiedades mecánicas y térmicas
- Elasticidad lineal, ley de Hooke generalizada, tensores de esfuerzo/deformación y constantes elásticas.
- Plasticidad, fluencia, endurecimiento, dislocaciones y curvas tensión-deformación.
- Dureza, tenacidad, fractura, fatiga, creep, pandeo y mecanismos de fallo.
- Expansión, capacidad calorífica, conductividad y difusividad térmica; anisotropía y contacto térmico.
- Materiales compuestos, reglas de mezclas, laminados y orientación de fibras.

## 9.30.5 Propiedades eléctricas, magnéticas y ópticas
- Conductividad, resistividad, movilidad, Hall, permitividad compleja, pérdidas y ruptura dieléctrica.
- Diamagnetismo, paramagnetismo, ferromagnetismo, ferrimagnetismo, antiferromagnetismo, histéresis y dominios.
- Superconductividad: transición, efecto Meissner, campos críticos y modelos constitutivos con límites.
- Absorción, transmisión, reflexión, índice complejo, dispersión, birrefringencia, electroóptica y magnetoóptica.
- Relación entre composición, estructura, defectos, temperatura y propiedades medidas.

## 9.30.6 Caracterización y selección
- XRD, SEM, TEM, AFM, espectroscopia, elipsometría, perfilometría, cuatro puntas, Hall, DSC/TGA y ensayos mecánicos.
- Ajuste de parámetros, incertidumbre, calibración, resolución, sensibilidad y limitaciones instrumentales.
- Selección multicriterio de material según requisitos térmicos, eléctricos, ópticos, mecánicos, coste y proceso.
- Biblioteca de materiales con composición, fase, proceso, temperatura, rango de validez, fuente, incertidumbre y versión.

**Visualizaciones:** celdas 3D y planos Miller; difractogramas XRD; diagramas de fase; curvas esfuerzo-deformación; perfiles de difusión; curvas B-H; bandas y DOS; mapas de propiedades y comparativas con incertidumbre.

---

# 9.31 Física del estado sólido y semiconductores (PHY-SEM)

Esta familia será el puente entre física cuántica, materiales, fotónica y electrónica de dispositivos.

## 9.31.1 Estructura electrónica
- Potenciales periódicos, teorema de Bloch, red recíproca y zonas de Brillouin.
- Modelo de electrones casi libres y tight-binding como niveles de aproximación.
- Bandas permitidas/prohibidas, curvatura, masa efectiva, extremos directos/indirectos y alineación de bandas.
- Estructura E(k), densidad de estados 1D/2D/3D y densidad conjunta de estados.
- Fermi-Dirac, potencial químico, nivel de Fermi, estadística de Boltzmann y transición degenerada/no degenerada.
- Gap dependiente de temperatura y composición; Varshni y modelos alternativos con dominio declarado.
- Aleaciones, bowing parameter, heteroestructuras y offsets de banda.

## 9.31.2 Portadores y transporte
- Electrones y huecos, concentración intrínseca/extrínseca, neutralidad y ley de acción de masas.
- Dopantes donadores/aceptores, ionización incompleta, freeze-out, régimen extrínseco e intrínseco.
- Movilidad, dispersión por fonones/impurezas, conductividad, resistividad y dependencia térmica.
- Ecuación de deriva-difusión, relación de Einstein, corrientes de deriva y difusión.
- Continuidad de portadores, recombinación/generación SRH, radiativa y Auger.
- Longitud/tiempo de difusión, cuasi-niveles de Fermi y no equilibrio.
- Efectos Hall, magnetorresistencia y transporte en campos.
- Límites de movilidad, alta inyección, degeneración y transporte balístico cuando se modele.

## 9.31.3 Uniones y heteroestructuras
- Unión PN abrupta/gradual, equilibrio, potencial interno, región de vaciamiento y Poisson.
- Polarización directa/inversa, capacitancia de unión, ruptura Zener/avalancha y recombinación.
- Heterouniones tipo I/II/III, regla de Anderson y límites de afinidad electrónica, alineación y confinamiento.
- Pozos cuánticos, barreras, superredes y túnel resonante.
- Contactos metal-semiconductor, Schottky, óhmicos y resistencia de contacto.
- Interfaces, estados superficiales, trampas, carga fija y estados de interfaz.

## 9.31.4 Optoelectrónica desde la física del sólido
- Transiciones interbanda directas/indirectas, absorción, emisión espontánea/estimulada y recombinación.
- Coeficientes de absorción, profundidad óptica, generación de pares electrón-hueco y respuesta espectral.
- Excitones y confinamiento cuántico cuando el modelo sea apropiado.
- Emisión radiativa/no radiativa, eficiencia cuántica interna/externa y extracción.
- Fotoconductividad, fotovoltaico, fotodiodo, APD, LED y láser como familias físicas.
- Fotodetectores: responsividad, eficiencia cuántica, corriente oscura, ruido shot/térmico, NEP y ancho de banda.
- Célula solar: generación, recombinación, curva I-V, VOC, ISC, factor de forma, MPP y eficiencia.

## 9.31.5 E_gap: fuente única de verdad
El gap (E_g) ya aparece en el código existente y **no se implementará como una calculadora aislada duplicada**. Debe convertirse en una propiedad canónica de material con:
- valor y unidad, temperatura, composición y fase;
- tipo de gap (directo/indirecto) y puntos de banda relevantes;
- dependencia con temperatura y composición, modelo usado y parámetros;
- incertidumbre, procedencia bibliográfica y versión;
- relación con (lambda_g = hc/E_g), absorción y emisión;
- compatibilidad entre la misma ficha de material usada por PhysicsLab, LED/láser/fotodiodo y modelos circuitales.

Se reconciliarán las fuentes actuales: tabla `MATERIALES` de `fisica_semiconductores.py`, constantes/valores de `calc_dispositivos.py` y funciones de `optoelectronica.py`. Las discrepancias de valores de libro, modelos de (n_i) y convenciones no se ocultarán: se versionarán y mostrarán.

**Visualizaciones:** E(k), bandas 1D/2D, DOS, nivel de Fermi, ocupación, bandas de unión PN y heterounión, perfil de potencial/campo/carga, recombinación, espectros de absorción/emisión y curvas I-V.

---

# 9.32 Microfabricación, tecnología de semiconductores y litografía (PHY-FAB)

La fabricación de circuitos integrados y dispositivos se incluye como teoría físico-tecnológica avanzada de PhysicsLab. Se cubrirá de forma neutral respecto al fabricante; ASML es un referente industrial de sistemas de litografía, no una dependencia ni una API del producto. **No se exige una práctica física de sala limpia ni un simulador industrial de producción para declarar cubierta la teoría.**

## 9.32.1 Flujo de fabricación de una oblea
- Sustrato, crecimiento de monocristal, lingote, corte, lapeado, pulido y limpieza.
- Oxidación térmica, nitruración y formación de dieléctricos.
- Deposición PVD, CVD, PECVD, LPCVD y ALD; conformalidad, cobertura, tasa y uniformidad.
- Fotolitografía, grabado húmedo/seco, plasma, RIE/DRIE y selectividad.
- Implantación iónica, energía/dosis/profundidad, canalización y recocido/activación.
- Difusión, epitaxia, deposición de metales, siliciuros, contactos y metalización.
- CMP, planarización, limpieza, contaminación y control de partículas.
- Integración FEOL/MEOL/BEOL, interconexiones, dieléctricos low-k/high-k, barreras y encapsulado.
- Secuencia de proceso, presupuesto térmico, compatibilidad de materiales y restricciones de integración.

## 9.32.2 Fotolitografía óptica
- Máscara/retícula, iluminación, condensador, apertura numérica, objetivo de proyección y wafer.
- Resolución y profundidad de foco; criterio de Rayleigh (CD = k_1lambda/NA) y (DOF = k_2lambda/NA^2), declarando convenciones y límites.
- DUV (incluido 248/193 nm), inmersión, múltiples patrones y límites de resolución.
- Resist positivo/negativo, química fotoactiva, exposición, post-exposure bake, revelado, contraste, sensibilidad y rugosidad de borde.
- Máscara, pellicle, defectos, contaminación, uniformidad y control de dosis.
- Difracción, coherencia parcial, aberraciones, polarización, pupil shaping y ventana de proceso.
- OPC, phase-shift masks, computational lithography, corrección de proximidad y patrones asistidos.
- Overlay, focus/dose control, CD uniformity, line-edge/line-width roughness y stochastic defects.
- Metrología de máscara/wafer, inspección, defectividad, rendimiento y control estadístico de proceso.

## 9.32.3 Litografía EUV y sistemas de alta NA
- Fuente EUV alrededor de 13,5 nm y generación/colección de radiación.
- Óptica reflectiva multicapa; ausencia de lentes refractivas convencionales por absorción, espejos, reflectividad, contaminación y degradación.
- Iluminación, máscara reflectiva, pellicle, vacío, transporte de energía y control térmico.
- NA, resolución, profundidad de foco, aberraciones, sombras de máscara y efectos 3D.
- EUV de alta NA, reducción de campo, stitching, overlay y retos de resist.
- Fotones discretos, shot noise, variación estocástica de resist, defectos aleatorios y trade-offs dosis-resolución-rugosidad.
- Comparación física DUV/EUV y límites de patrones múltiples, sin convertir especificaciones comerciales cambiantes en constantes del motor.

## 9.32.4 Grabado, deposición y control de proceso
- Cinética de reacción superficial, transporte de masa, plasma, sheath, energía iónica y anisotropía.
- Selectividad, perfil, aspect ratio, loading, microloading y uniformidad.
- ALD: ciclos de adsorción/saturación y crecimiento por ciclo; CVD/PVD y modelos de transporte.
- Implantación, stopping range, straggle, canalización y activación.
- Difusión y perfiles dopantes; junction depth y gradientes.
- CMP: retirada, presión, velocidad, selectividad, dishing y erosion.
- Presupuesto térmico acumulado y difusión de dopantes a través de pasos sucesivos.

## 9.32.5 Rendimiento, variabilidad y fiabilidad
- Variación de CD, overlay, espesor, dopaje, rugosidad y parámetros eléctricos.
- Defect density, yield, modelos estadísticos y sensibilidad paramétrica.
- Variabilidad intradado/interdado/oblea/lote, Monte Carlo y propagación a prestaciones.
- Electromigración, BTI, hot-carrier, TDDB, fatiga térmica y mecanismos de fallo.
- Control estadístico de proceso, cartas de control, capacidad de proceso y análisis de causa.

**Visualizaciones:** sección transversal de la oblea por pasos; stack de capas; rayos y pupila de proyección; PSF/MTF y patrón de intensidad; máscara-resist-wafer; perfiles de exposición y revelado; perfil de grabado; distribución de CD/overlay; mapas de oblea y rendimiento. Los modelos deberán declarar si son analíticos, semiempíricos, de campo o meramente ilustrativos.

---

# 9.33 Dispositivos electrónicos: frontera entre física y circuito (PHY-DEV / CIRCUITS)

PhysicsLab será propietario de la explicación física y de las ecuaciones microscópicas; CircuitsLab seguirá siendo propietario de los modelos terminales, análisis de circuito y simulación de redes.

## 9.33.1 Física del dispositivo
- Unión PN, diodos de señal/potencia, Zener, Schottky, varactor y PIN.
- BJT: inyección, transporte, recombinación, regiones de operación y efectos de alta inyección.
- MOS capacitor: acumulación, vaciamiento, inversión, flat-band, umbral, cargas y capacitancias.
- MOSFET: canal, regiones, transconductancia, modulación de longitud, cuerpo, subumbral y efectos de canal corto.
- JFET y MESFET; HEMT y heteroestructuras de alta movilidad.
- IGBT y dispositivos de potencia: deriva, bloqueo, conducción, conmutación y pérdidas.
- Diodos túnel, resonant tunneling y dispositivos de transporte cuántico como extensión.
- LED, láser, fotodiodo, APD, célula solar y moduladores electroópticos.
- Sensores Hall, magnetorresistivos, piezorresistivos y dispositivos MEMS cuando se justifique.

## 9.33.2 Modelos y niveles de fidelidad
- Modelo ideal y de primer orden para docencia.
- Modelos analíticos de carga, corriente y capacitancias.
- Modelo de pequeña señal derivado del punto de operación.
- Modelos de alta frecuencia, carga almacenada, tiempos de tránsito y parásitos.
- Modelos de potencia, térmicos y electro-térmicos.
- Modelos compactos industriales (p. ej. BSIM) solo mediante especificación/versionado y validación apropiada.
- Separación entre modelo físico, modelo compacto, tarjeta SPICE y circuito resuelto.

La implementación existente F8-H/I/J/K se reutiliza y sus límites se respetan. La ampliación no puede etiquetar como implementados los regímenes que los gates excluyen. La integración de pequeña señal MOS, transitorios con carga almacenada, capacitancias dependientes de tensión, temperatura, ruido y modelos avanzados queda como trabajo explícito si no existe evidencia posterior.

---

# 9.34 Fotónica y dispositivos ópticos (PHY-PHO)

## 9.34.1 Fundamentos
- Ondas en medios dispersivos y absorbentes; índice complejo, velocidad de grupo/fase y dispersión.
- Polarización, birrefringencia, retardadores y cristales anisótropos.
- Interferencia, coherencia temporal/espacial, cavidades, resonadores y factor Q.
- Difracción, guías dieléctricas, confinamiento, modos y acoplo.
- Materiales electroópticos, efecto Pockels/Kerr, modulación de fase/amplitud y límites de linealidad.
- Óptica integrada, guías de índice, acopladores, interferómetros y resonadores de anillo.
- Cristales fotónicos, bandgap fotónico, dispersión de Bloch y defectos como extensión avanzada.

## 9.34.2 Fibras ópticas y guías dieléctricas
- Fibra step-index/graded-index, perfil radial de índice y apertura numérica.
- Parámetro normalizado (V), corte monomodo, modos LP y soluciones vectoriales HE/EH/TE/TM según régimen.
- Dispersión modal, cromática/material/de guía y dispersión por polarización.
- Atenuación, absorción, scattering Rayleigh, pérdidas por curvatura y empalmes.
- Acoplo, reflexión de Fresnel, conectores, presupuesto de potencia y margen.
- Soluciones de modos, campos transversales, constante de propagación y velocidad de grupo.
- Diferencia entre fibra multimodo, monomodo y guías integradas.

La guía tipo slab existente será un punto de partida reutilizable, pero no acredita por sí sola la cobertura completa de fibra óptica.

## 9.34.3 Fuentes, amplificación y detección
- Emisión espontánea y estimulada, inversión de población, ganancia, cavidad y umbral láser.
- Modos longitudinales/transversales, linewidth, coherencia, estabilidad y ruido.
- LED y fuentes espontáneas; espectro, eficiencia y extracción.
- Fotodiodos PIN/APD, responsividad, quantum efficiency, dark current, shot noise, thermal noise y NEP.
- Células fotovoltaicas y respuesta espectral.
- Modulación directa/externa, moduladores electroópticos y fotodetección coherente como ampliación.
- Enlace óptico: presupuesto de potencia, dispersión, ancho de banda y sensibilidad del receptor; el sistema completo se coordina con SignalsLab/AerospaceLab.

Los motores actuales de láser, LED, fotodiodo, APD y célula solar se inventariarán como capacidades existentes de ingeniería y se expondrán en una vista coherente de fotónica, sin copiar sus fórmulas.

---

# 9.35 Mapa teórico de asignaturas y áreas

Este mapa organiza los contenidos por naturaleza científica, no por el nombre de una pantalla o de una asignatura. Los contenidos EAFO deben quedar identificables dentro de PhysicsLab; la teoría de estado sólido y (E_g) se enlaza con materiales y dispositivos; la electrónica de circuito se deriva a CircuitsLab.

| Familia de teoría | Destino principal | Contenidos que deben quedar localizables |
|---|---|---|
| Electromagnetismo aplicado (EAFO) | PhysicsLab / PHY-EM | Maxwell, ondas planas y pulsadas, potencia, Poynting, medios, pérdidas, incidencia, Fresnel, polarización y propagación. |
| Fotónica (EAFO) | PhysicsLab / PHY-PHO | Interferencia, coherencia, películas, polarización, láser, detección, guías y fibra óptica. |
| Estado sólido | PhysicsLab / PHY-SEM | Estructura cristalina, bandas, E(k), DOS, Fermi, portadores, dopaje y transporte. |
| Energía de banda prohibida (E_g) | PhysicsLab / PHY-SEM + catálogo PHY-MAT | Propiedad canónica del material, función de temperatura/composición y enlace con absorción/emisión. |
| Ciencia e ingeniería de materiales | PhysicsLab / PHY-MAT | Estructura, defectos, fases, difusión, propiedades, caracterización y selección. |
| Fabricación de semiconductores | PhysicsLab / PHY-FAB | Oblea, oxidación, deposición, litografía DUV/EUV, grabado, implantación, CMP, integración y yield. |
| Física de dispositivos | PhysicsLab / PHY-DEV | Transporte y funcionamiento microscópico de uniones y dispositivos. |
| Electrónica analógica/digital y modelos terminales | CircuitsLab | Diodos, BJT, MOS, JFET, amplificadores, filtros, polarización, pequeña señal, transitorio y SPICE. |
| Sistemas de comunicación óptica | SignalsLab / AerospaceLab según contexto | Enlace, modulación, canal, ruido, presupuesto y arquitectura; consume los modelos de fotónica. |

No se crearán bloques de prácticas como condición de aceptación. Los ejemplos, problemas resueltos, simulaciones teóricas y datasets sintéticos podrán utilizarse para verificar modelos, pero el alcance es la teoría y su capacidad de cálculo/representación.

---

# 9.36 Requisitos nuevos estables

| ID | Requisito | Estado tras auditoría | Prioridad |
|---|---|---|---|
| PHY-MAT-002 | Cristalografía ampliada y biblioteca de materiales con procedencia | PARCIAL-CÓDIGO | P1 |
| PHY-MAT-003 | Defectos, difusión, microestructura y diagramas de fase | PENDIENTE | P1 |
| PHY-MAT-004 | Propiedades mecánicas, térmicas, eléctricas, magnéticas y ópticas | PARCIAL-CÓDIGO | P1 |
| PHY-MAT-005 | Caracterización y selección multicriterio de materiales | PENDIENTE | P2 |
| PHY-SEM-001 | Estructura de bandas E(k), Brillouin y DOS | PARCIAL-CÓDIGO | P1 |
| PHY-SEM-002 | Eg canónico dependiente de material, temperatura y composición | PARCIAL-CÓDIGO | P0 |
| PHY-SEM-003 | Portadores, Fermi-Dirac degenerado, dopaje y freeze-out | PARCIAL-CÓDIGO | P1 |
| PHY-SEM-004 | Deriva-difusión, continuidad y recombinación completa | PARCIAL-CÓDIGO | P1 |
| PHY-SEM-005 | PN, MOS capacitor, heterouniones y contactos | PARCIAL-CÓDIGO | P1 |
| PHY-FAB-001 | Flujo completo de fabricación de obleas y procesos FEOL/MEOL/BEOL | PENDIENTE | P1 |
| PHY-FAB-002 | Litografía DUV, inmersión, resolución, DOF y resist | PENDIENTE | P1 |
| PHY-FAB-003 | Litografía EUV/High-NA, óptica reflectiva y efectos estocásticos | PENDIENTE | P1 |
| PHY-FAB-004 | Grabado, deposición, implantación, difusión, CMP y presupuesto térmico | PENDIENTE | P1 |
| PHY-FAB-005 | Overlay, defectividad, variabilidad, yield y fiabilidad | PENDIENTE | P2 |
| PHY-DEV-001 | Modelos físicos de dispositivos y regímenes de operación | PARCIAL-CÓDIGO | P0 |
| PHY-DEV-002 | Reconciliación de modelos físicos con F8-H/I/J/K y CircuitsLab | PARCIAL-CÓDIGO | P0 |
| PHY-PHO-001 | Láser, LED, fotodetector y célula solar como familias físicas unificadas | PARCIAL-CÓDIGO | P1 |
| PHY-PHO-002 | Fibra óptica, modos, V-number, dispersión y pérdidas | PARCIAL-CÓDIGO | P1 |
| PHY-PHO-003 | Guías dieléctricas, óptica integrada, moduladores y resonadores | PARCIAL-CÓDIGO | P2 |
| PHY-PHO-004 | Cristales fotónicos y fotónica avanzada | PENDIENTE | P2 |
| PHY-INT-002 | Catálogo compartido de materiales y parámetros entre PhysicsLab/CircuitsLab | PENDIENTE | P0 |
| PHY-INT-003 | Navegación UI entre teoría física y vista de dispositivo/circuito | PENDIENTE | P1 |

Los estados PARCIAL-CÓDIGO indican que existe una base identificable, no que la familia completa esté validada. Los requisitos P0/P1/P2 mantienen el significado de prioridad definido en §9.26.

---

# 9.37 Hoja de ruta revisada y aceptación

## Oleadas propuestas

1. **Reconciliación inmediata:** inventariar todas las operaciones, clases, registros, vistas UI, servicios y tests de semiconductores/optoelectrónica; enlazar cada símbolo de código a los IDs PHY y CIRCUITS correspondientes.
2. **Fuente única de materiales y Eg:** consolidar Si, Ge, GaAs y ampliar el esquema para composición, temperatura, fase, incertidumbre, fuente y modelos; eliminar valores duplicados o divergentes sin trazabilidad.
3. **Cerrar estado sólido:** E(k), DOS, masas efectivas, transporte, recombinación, heteroestructuras, contactos y modelos de no equilibrio; reutilizar Fermi-Dirac y Poisson existentes.
4. **Cerrar fotónica EAFO:** fibra y guías dieléctricas, dispersión, pérdidas, fuentes/detectores, modulación y visualizaciones; reutilizar óptica, Maxwell, láser y fotodetectores existentes.
5. **Añadir PHY-MAT:** defectos, difusión, fases, propiedades, caracterización y selección de materiales.
6. **Añadir PHY-FAB:** litografía DUV/EUV, óptica de proyección, resist, grabado, deposición, implantación, CMP, integración y rendimiento.
7. **Cerrar frontera de dispositivos:** mantener en CircuitsLab el punto Q, modelos terminales, pequeña señal y SPICE; hacer que consuma las propiedades físicas canónicas y ampliar los regímenes excluidos por F8-J/K mediante fases separadas.
8. **Validación y exposición:** pruebas independientes, casos de referencia, límites, sensibilidad, documentación, rutas UI y visualizaciones conectadas a los modelos.

## Criterios de aceptación específicos

- No duplicar la implementación de (E_g), Fermi-Dirac, portadores, LED, láser, fotodiodo, heterounión ni modelos de dispositivos ya existentes.
- Cada capacidad existente debe tener referencia a archivo, símbolo, tests, gate, régimen cubierto y limitaciones.
- La ficha de material debe ser la fuente única para valores compartidos por estado sólido, optoelectrónica y dispositivos.
- Distinguir estructura de bandas de modelo compacto de transistor; distinguir física de dispositivo de análisis de circuito.
- Resolver y representar al menos un caso de cada familia: banda/portadores, PN, MOS, heterounión, LED/láser/fotodetector, fibra/guía, exposición litográfica, deposición/etch y difusión.
- La litografía debe permitir explorar cuantitativamente longitud de onda, NA, (k_1), CD, DOF, dosis y variabilidad, con límites de modelo explícitos.
- Las visualizaciones de proceso deberán ser cortes esquemáticos basados en parámetros calculados; no presentarlas como simulación industrial validada.
- Ninguna práctica presencial o de laboratorio es requisito de completitud.
- Los gates F8-H/I/J/K se citarán con su alcance exacto; nunca se heredará su certificación a un modelo o régimen no incluido.
- Las pruebas de un examen EAFO no sustituyen la cobertura de teoría ni acreditan automáticamente litografía, materiales o fabricación.

**Conclusión normativa:** PhysicsLab será responsable de la física y teoría de campos, luz, materiales, estado sólido, semiconductores y procesos físicos de microfabricación. CircuitsLab será responsable del comportamiento terminal de dispositivos y de su integración en circuitos. La teoría compartida tendrá un único modelo canónico, trazable y reutilizable. El objetivo no es crear otra colección de calculadoras, sino un entorno coherente que conecte desde la estructura atómica y las bandas de energía hasta la fabricación del chip y el funcionamiento de sus dispositivos.


---

# 9.38 Segunda auditoría del repositorio: correcciones y estado real (2026-12-11)

Esta auditoría amplía y corrige §9.28. Se contrastaron el árbol completo de la rama, el catálogo maestro `COVERAGE_CATALOG.md`, `CIRCUITS_MATRIX.md`, los gates F8-H/I/J/K y CI-9.1/CI-9.7/CI-9.8/CI-9.38, código de dominio, UI y tests. No se ejecutó una suite nueva en esta auditoría.

## 9.38.1 Hallazgo crítico: el estado posterior a F8-K estaba infrarrepresentado

F8-K describe correctamente su alcance certificado original: MOSFET Level 1/Shichman-Hodges, JFET cuadrático y diodos Zener/LED/Schottky/fotodiodo en punto de operación DC. Sus exclusiones originales incluyen transitorio, capacitancias de unión, ruido, BSIM/RF, dinámica óptica y resistencias serie. **Pero F8-K no es el inventario actual completo**: hay trabajo posterior documentado en C-09 y en fases CI-9.

El catálogo C-09 registra, entre otras capacidades posteriores:
- Física de semiconductores: portadores, neutralidad, Fermi-Dirac degenerado, cristalografía, perfiles de unión abruptos/graduales, bandas SVG, dopaje y dependencia térmica.
- Transporte: deriva-difusión, relación de Einstein, Hall, difusión de minoritarios, continuidad, extracción C-V, perfiles de dopaje, movilidad dependiente de material/dopaje/temperatura y resistencia de barra.
- Diodos y dispositivos: generación-recombinación, corriente inversa, ruptura, capacidad de difusión, conmutación, ionización parcial, MOS de vaciamiento, umbral y efecto cuerpo, subumbral/EKV, Gummel-Poon DC y parámetros adicionales SPICE.
- Validación: contrastes ngspice para familias y parámetros concretos, incluidos casos térmicos, JFET, diodos y BJT.

La matriz `CIRCUITS_MATRIX.md` contiene **CI-DEV-01 a CI-DEV-41**. Sus estados ENLAZADO significan que hay símbolos y pruebas enlazados; no significan que cada familia esté evaluada o certificada. La propia matriz conserva numerosos campos de oráculo como «no evaluado», y C-09 continúa marcado PARCIAL. Por ello:
- No se debe decir que toda la física de dispositivos está ausente.
- Tampoco se debe decir que el conjunto está completo o certificado.
- F8-H/I/J/K certifican los contratos de sus gates, no automáticamente cada extensión posterior ni todos los regímenes de los modelos.

## 9.38.2 Inventario técnico corregido

| Subdominio | Código/evidencia localizada | Estado honesto |
|---|---|---|
| Portadores, dopaje y Fermi | `fisica_semiconductores.py`: Si/Ge/GaAs, Varshni, Boltzmann, Fermi-Dirac y dos cuadraturas | Implementación sustancial; catálogo de materiales reducido y límites de modelo |
| Cristalografía | SC/BCC/FCC/diamante, Miller, espaciado y densidades | Parcial; no sustituye una biblioteca cristalográfica general |
| Unión PN y bandas | Unión abrupta/gradual, Poisson integrado, C-V, diagrama de bandas SVG | Implementación sustancial en modelos declarados |
| Transporte | Arrastre/difusión, Einstein, Hall, difusión minoritaria, movilidad, resistividad | Implementación amplia pero con huecos materiales y de régimen |
| MOS | Umbral, vaciamiento, cuerpo, Q, pequeña señal paramétrica, subumbral/EKV en parte del stack | Parcial; no equivale a TCAD ni a un modelo compacto avanzado universal |
| BJT | Ebers-Moll y extensiones DC de Gummel-Poon/efectos Early y resistencias de base documentadas | Parcial por régimen; sensibilidades y otros análisis pueden rechazar parámetros |
| JFET y diodos | Ley cuadrática, modelo Sydney, uniones de puerta, temperatura y variantes SPICE | Parcial por modelo, importación y análisis |
| LED/láser/fotodetector/solar | Heterounión, LED, láser, PIN/APD, ruido, NEP, célula solar y módulo FV | Motores reales existentes; cobertura física y modelos no son exhaustivos |
| UI de física general | `ui/physics_lab.py`: 20 grupos de navegación, incluido un grupo de cuántica/semiconductores; docstring declara 189 operaciones | La pantalla no expone de forma granular toda la capacidad de C-09 |
| UI optoelectrónica | Paneles en `ui/optoelectronica.py`, llamados desde `ui/circuits.py` | Existe, pero la navegación pertenece a CircuitsLab/Engineering, no a una experiencia unificada de PhysicsLab |
| Materiales generales | No se identificó un dominio integral de ciencia de materiales | Pendiente |
| Litografía y fabricación | No se identificó motor de proceso/litografía, resist, OPC, overlay o flujo de oblea | Pendiente |
| Fibra y fotónica integrada | Hay óptica, Maxwell y guía slab; no se identificó solver integral de fibra ni fotónica integrada | Parcial / pendiente |

## 9.38.3 Corrección sobre (E_g) y datos de materiales

El código tiene una clase `Material` y tabla `MATERIALES` en `fisica_semiconductores.py` con Si, Ge y GaAs, incluyendo (E_g), (N_c), (N_v), (n_i), permitividad y parámetros de Varshni. Hay también valores de gap en otros módulos y valores de referencia de GaN en pruebas de optoelectrónica. Por tanto, la afirmación correcta es:
- Ya existe una tabla pequeña y funcional de semiconductores, no una base completa de materiales.
- (E_g) no es todavía una fuente única de verdad compartida por todos los motores.
- Los valores de (n_i), (N_c), (N_v), movilidad y (E_g(T,x)) deben conservar procedencia y modelo; no mezclar tablas incompatibles como si fueran una única constante universal.
- Hay que consolidar un catálogo versionado con composición, fase, orientación, temperatura, incertidumbre, modelo constitutivo y fuente.

## 9.38.4 Frontera real de la UI

La UI general de PhysicsLab agrupa teoría de física, Maxwell, óptica y una entrada genérica de semiconductores. Las funciones de LED, láser, fotodetector y célula solar tienen paneles específicos conectados desde la UI de circuitos. Los cálculos avanzados de C-09 también residen en paquetes de CircuitsLab. La carencia inmediata no es necesariamente escribir más fórmulas: es exponer la teoría y los resultados en una taxonomía coherente, enlazada y sin duplicación.

---



## 9.38.5 Discrepancia cuantitativa de catálogo y UI

El recuento estático de la rama auditada encontró:
- `physics/calculadoras.py`: **198 entradas** explícitas en el registro `CALCULADORAS`.
- `ui/physics_lab.py`: **20 grupos** de navegación y **53 nombres de operación** enumerados explícitamente en `BLOQUES_FISICA`.
- El docstring de esa UI afirma «189 operaciones físicas certificadas».

Estas tres cifras no son equivalentes y no deben presentarse como una única métrica. La diferencia 198 frente a 189 requiere explicar si hay alias, operaciones internas, retiradas o un recuento histórico. Las 53 entradas de UI tampoco prueban que las otras 145 estén ausentes: pueden existir rutas separadas o llamadas genéricas, pero no están enumeradas en esos grupos. Se requiere una reconciliación automática registry→UI→test→oráculo→PHY-ID y eliminar la palabra «certificadas» del docstring salvo que cada entrada tenga evidencia de certificación individual. Hasta entonces, el estado global de PhysicsLab permanece PARCIAL.


> **Actualización (rama `física`, 2026-12-11):** esta discrepancia quedó corregida en la misma fecha — el docstring de la UI ya dice «198 operaciones físicas registradas» (sin «certificadas»), `BLOQUES_FISICA` es una partición exacta de las 198 operaciones en 21 bloques (sin nombres ajenos al registro ni duplicados, §8.1) y la reconciliación automática registro↔UI quedó fijada por la puerta `test_bloques_fisica_cubren_exactamente_el_registro` y el test de navegación del panel en `test_fisica_latex_visor.py`. El texto anterior se conserva como registro de la auditoría previa a esa corrección.

# 9.39 Contraste con planes de universidades de referencia

El contraste se ha hecho con catálogos y descripciones oficiales de asignaturas, no con rankings. Se toman MIT, Stanford, UC Berkeley, Cornell y TU Delft como muestras complementarias. Sus planes no son idénticos ni todos los contenidos pertenecen a una única asignatura; el patrón importante es la progresión entre materiales, física de dispositivos, procesos, fotónica, integración y fiabilidad.

## 9.39.1 MIT

Los catálogos MIT incluyen:
- **3.155/6.2600 Micro/Nano Processing Technology:** grabado húmedo/seco, deposición química/física, litografía, procesos térmicos y caracterización.
- **3.156/3.46 Photonic Materials and Devices:** materiales ópticos, óptica geométrica/electromagnética/guiada, interacción luz-materia, LED, láser, fotodetectores, moduladores, fibra, guías, filtros, cristales fotónicos, deposición, grabado e integración.
- **3.43/6.6500 Integrated Microelectronic Devices:** unión PN, MOS, contactos metal-semiconductor, MOSFET, BJT y escalado de canal corto.
- **3.157 Organic Electronic Materials and Devices:** semiconductores orgánicos, OLED, OTFT, OPV, estructura molecular, dopaje, fotofísica y transporte.
- **3.008 Atoms to Devices:** cadena desde limpieza de oblea, difusión, litografía y metalización hasta dispositivo, coste y sostenibilidad.

Fuentes oficiales:
- MIT Course Catalog — [Materials Science and Engineering](https://catalog.mit.edu/schools/engineering/materials-science-engineering/)
- MIT Course Catalog — [Electrical Engineering and Computer Science](https://catalog.mit.edu/schools/engineering/electrical-engineering-computer-science/)
- MIT Electronic Materials Research Group — [Undergraduate Courses](https://photonics.mit.edu/academics/undergraduate-courses/)

## 9.39.2 Stanford

El catálogo de Stanford incluye explícitamente:
- EE 116: dispositivos semiconductores para energía y electrónica.
- EE 134: introducción a fotónica.
- EE 142: electromagnetismo de ingeniería.
- EE 212: procesos de fabricación de circuitos integrados.
- EE 216: principios y modelos de dispositivos semiconductores.
- EE 218: dispositivos y tecnología de potencia.
- EE 236A/B: óptica moderna y ondas guiadas.
- EE 247: comunicaciones por fibra óptica.

En materiales, Stanford permite concentraciones en propiedades electrónicas y fotónicas, y conecta materiales, dispositivos, fabricación, sensores y micro/nanofabricación.

Fuentes oficiales:
- [Stanford EE undergraduate curriculum](https://bulletin.stanford.edu/programs/undergraduate/electrical-engineering/bachelor-of-science)
- [Stanford MSE focus areas](https://mse.stanford.edu/academics-admissions/undergraduate-program/major/focus-area)

## 9.39.3 UC Berkeley

Berkeley presenta una cadena especialmente relevante:
- Enlace entre estructura electrónica, bandas, semiconductores intrínsecos/extrínsecos, transporte, recombinación, nanostructuras, uniones, células solares y LED.
- Procesado de semiconductores: crecimiento de cristales, defectos, dopaje, difusión, implantación, metalización, litografía y grabado.
- Caracterización estructural, eléctrica y óptica.
- Materiales dieléctricos/magnéticos, películas delgadas y materiales ópticos.

Fuentes oficiales:
- [Berkeley MSE courses](https://mse.berkeley.edu/courses/)
- [Berkeley graduate MSE course catalog](https://graduate.catalog.berkeley.edu/departments/MATSCI/courses)

## 9.39.4 Cornell

Cornell conecta explícitamente:
- Termodinámica de sistemas condensados.
- Cinética, difusión y transformaciones de fase.
- Estructura y propiedades electrónicas/mecánicas.
- Dispositivos semiconductores y fotónicos: PN, células solares, LED, láser, HBT, CMOS, FinFET, GaN HEMT, túnel, Flash y DRAM.
- Integración de materiales y empaquetado electrónico.

Fuentes oficiales:
- [Cornell MSE graduate program](https://courses.cornell.edu/programs/materials-science-engineering-meng/)
- [Cornell MSE courses](https://courses.cornell.edu/courses/mse/)

## 9.39.5 TU Delft

TU Delft confirma que la formación de ingeniería electrónica debe conectar:
- Física del estado sólido y física de dispositivos.
- Microfabricación y tecnología IC/MEMS.
- Fiabilidad de microelectrónica.
- Packaging avanzado e integración de sistemas.
- Fotónica, sensores, instrumentación y circuitos.

Fuente oficial:
- [TU Delft Electronic Components, Technology and Materials — courses](https://ectm.et.tudelft.nl/Education/courses.php)

## 9.39.6 Asia: Tsinghua, KAIST, NTU y Asia University

La muestra asiática confirma que la formación de semiconductores se organiza como una secuencia interdisciplinar y no como una extensión pequeña de electrónica básica:

- **Tsinghua University — Electronic Engineering:** su catálogo incluye Semiconductor Physics and Devices I/II, Microelectronic Fabrication Technologies, Fundamentals of Integrated Circuits, Introduction to Nanoelectronics, caracterización de materiales/dispositivos micro y nanoelectrónicos, Graphene and Two-Dimensional Nanoelectronic Technologies, Integrated Circuit Packaging Technologies y principios de nanofabricación para dispositivos electrónicos y fotónicos. La School of Materials Science añade procesamiento/caracterización de cerámicas, tecnologías avanzadas de procesado, modelado multiescala y fabricación avanzada de chips.
- **KAIST — Electrical Engineering:** la asignatura Introduction to Integrated Photonics cubre guías, acopladores, gratings, resonadores, moduladores y fotodetectores, y conecta fundamentos de fotónica con modelado/simulación de dispositivos. Understanding of Optoelectronic Devices enlaza física de semiconductores, emisores y fotodetectores.
- **Nanyang Technological University (NTU Singapore) — EEE:** el currículo incluye Semiconductor Fundamentals, Engineering Electromagnetics, Semiconductor Devices & Processing, Introduction to Photonics e Integrated Electronics. Es una evidencia de que dispositivos, procesos, fotónica, campos y circuitos deben poder navegarse como áreas relacionadas.
- **Asia University (Taiwán) — Bachelor Program of Semiconductor, cohorte 2026:** el programa integra electrónica, informática, ciencia de materiales y gestión; el plan publicado incluye Materials Science, Electronic Materials, Semiconductor Device Physics, Semiconductor Fabrication Technology y Semiconductor Packaging and Testing Technology. Es especialmente útil como referencia de itinerario vertical desde materiales hasta encapsulado.

Fuentes oficiales:
- Tsinghua — [Department of Electronic Engineering curriculum](https://www.ee.tsinghua.edu.cn/en/Academics/Curriculum.htm)
- KAIST — [Introduction to Integrated Photonics](https://ee.kaist.ac.kr/en/node/introduction-to-integrated-photonics/)
- NTU — [EEE undergraduate curriculum](https://www.ntu.edu.sg/eee/admissions/programmes/undergraduate-programmes/curriculum-%28eee%29-direct-entry)
- Asia University — [Semiconductor programme overview](https://semi.asia.edu.tw/en/Program_overview/overview) y [curriculum](https://semi.asia.edu.tw/en/Curriculum/curriculum)

**Lectura para AcademicCore:** esta comparación obliga a que PHY-MAT, PHY-SEM, PHY-DEV, PHY-FAB, PHY-PHO y PHY-PKG formen una ruta integrada, con dependencias explícitas. No basta con que cada una aparezca como un capítulo independiente.

## 9.39.7 Conclusión del contraste académico

La especificación anterior cubría bien la física general, Maxwell, óptica y parte de semiconductores, pero no alcanzaba el nivel de un itinerario universitario completo de materiales/dispositivos/procesos. Faltaban, como familias de primera clase:
1. Ciencia de materiales y relación proceso-estructura-propiedad.
2. Física avanzada de semiconductores y dispositivos.
3. Procesos de micro/nanofabricación.
4. Fotónica y materiales ópticos.
5. Fiabilidad, caracterización y empaquetado.
6. Memorias y dispositivos emergentes.

---

# 9.40 Contraste con la industria: qué tecnología existe fuera del aula

El objetivo no es copiar catálogos comerciales ni prometer simulación industrial. Es que el usuario pueda entender y calcular la física que hay detrás de las tecnologías reales.

## 9.40.1 Litografía y equipos: ASML, ZEISS e imec

La litografía moderna obliga a unir óptica, electromagnetismo, materiales, química de resist, mecánica de precisión, control, metrología y estadística:
- Proyección óptica DUV y EUV.
- Inmersión DUV y apertura numérica superior a uno.
- EUV de 13,5 nm, espejos multicapa y vacío.
- High-NA EUV con NA 0,55, óptica anamórfica y campos de exposición.
- Máscaras reflectivas, pellicles, contaminación, estabilidad térmica y vibración.
- OPC, máscaras de fase, stitching, overlay, foco/dosis y defectos estocásticos.
- Medida e inspección de máscara y oblea.

Fuentes industriales:
- ASML — [Lithography principles](https://www.asml.com/en/technology/lithography-principles)
- ASML — [Lenses and mirrors](https://www.asml.com/technology/lithography-principles/lenses-and-mirrors)
- ASML — [EUV lithography systems](https://www.asml.com/en/products/euv-lithography-systems)
- imec — [Advanced patterning](https://www.imec-int.com/en/expertise/cmos-advanced/patterning)
- imec — [High-NA EUV ecosystem and process integration](https://www.imec-int.com/en/articles/case-high-na-euv-unlocking-next-era-chip-manufacturing)

## 9.40.2 Materiales y procesos: Applied Materials y Lam Research

La fabricación industrial no se limita a litografía. La cadena de procesos incluye:
- Crecimiento epitaxial y preparación de superficies.
- PVD, CVD, PECVD, ALD y deposición selectiva.
- Grabado conductor/dieléctrico, RIE, DRIE, grabado criogénico y selectivo.
- Implantación iónica, modificación térmica y recocido.
- CMP, limpieza, strip, metalización y electroplating.
- Control de películas, defectos, uniformidad y perfiles de proceso.

Fuentes:
- Applied Materials — [Semiconductor products](https://www.appliedmaterials.com/us/en/semiconductor/products.html)
- Lam Research — [Etch](https://www.lamresearch.com/products/our-processes/etch/)
- Lam Research — [Products and process technologies](https://www.lamresearch.com/products/our-products/)

## 9.40.3 Metrología, inspección y rendimiento: KLA e imec

La tecnología de proceso depende de poder medir:
- Dimensiones críticas y colocación de patrones.
- Espesor, tensión y composición de películas.
- Overlay y alineamiento entre capas.
- Rugosidad, topografía y defectos.
- Uniformidad wafer-to-wafer, die-to-die y lot-to-lot.
- Variabilidad, rendimiento, capacidad de proceso y causa raíz.

Fuente: [KLA — SEC filing: process control and metrology](https://ir.kla.com/sec-filings/all-sec-filings/content/0000319201-26-000027/klac-20260630.htm)

## 9.40.4 Arquitectura de transistor y escalado: TSMC e Intel

La teoría de dispositivos debe ir más allá del MOSFET plano:
- FinFET y electrostática multi-gate.
- Gate-all-around y nanosheets.
- Escalado de longitud de canal, fugas y variabilidad.
- Contactos, resistencia y capacitancia parásita.
- Middle-of-Line y Back-End-of-Line.
- Alimentación por la cara posterior y redes de potencia.
- Cooptimización de transistor, interconexión, diseño y empaquetado.

Fuentes:
- TSMC — [Logic technology](https://www.tsmc.com/english/dedicatedFoundry/technology/logic)
- TSMC — [2 nm nanosheet technology research](https://research.tsmc.com/page/transistor-structure/59.html)
- Intel — [Process technology](https://www.intel.com/content/www/us/en/foundry/process.html)

## 9.40.5 Empaquetado avanzado y sistemas heterogéneos: TSMC y Micron

Un chip moderno no termina en el transistor ni en el die:
- Chiplets y partición funcional.
- Interposer de silicio y RDL.
- Integración 2.5D y apilado 3D.
- TSV, microbumps y hybrid bonding.
- HBM y apilado de memorias.
- Integridad de señal y potencia entre dies.
- Gestión térmica, tensiones, warpage y fiabilidad del paquete.

Fuentes:
- TSMC — [3DFabric](https://3dfabric.tsmc.com/english/dedicatedFoundry/technology/3DFabric.htm)
- TSMC — [CoWoS](https://3dfabric.tsmc.com/english/dedicatedFoundry/technology/cowos.htm)
- TSMC — [SoIC](https://www.tsmc.com/english/dedicatedFoundry/technology/SoIC_inDepth)
- Micron — [High-bandwidth memory](https://www.micron.com/products/memory/hbm)

## 9.40.6 Materiales de potencia y electrónica de energía: Infineon

La cobertura de semiconductores debe incluir materiales y dispositivos de potencia:
- Silicio, SiC y GaN.
- MOSFET de potencia, IGBT, diodos rápidos y Schottky.
- GaN HEMT y dispositivos de banda ancha.
- Campo crítico, movilidad, pérdidas de conducción y conmutación.
- Ruptura, avalancha, resistencia térmica, SOA y fiabilidad.
- Integración con convertidores, accionamientos, automoción y energía.

Fuentes:
- Infineon — [Power semiconductor portfolio](https://www.infineon.com/products/power)
- Infineon — [Power and sensing selection guide 2026](https://www.infineon.com/product-information/pmselectionguide)

---

# 9.41 Mapa de contenidos que faltan para una cobertura universitaria e industrial

La siguiente lista convierte el benchmark en requisitos técnicos. No implica que deban residir todos en el mismo módulo de interfaz; define el mapa conceptual y las dependencias.

## 9.41.1 Ciencia e ingeniería de materiales (PHY-MAT)

**Fundamentos y estructura**
- Enlace atómico, estructura electrónica, energía cohesiva y potenciales interatómicos.
- Redes de Bravais, cristalografía, simetría, redes recíprocas, difracción y textura.
- Cristales, policristales, amorfos, vidrios, cerámicas, metales, polímeros y compuestos.
- Superficies, interfaces, granos, límites de grano y películas delgadas.

**Termodinámica y cinética**
- Energía libre, potencial químico, equilibrio de fases y diagramas binarios/ternarios.
- Regla de fases, regla de la palanca, solvus/liquidus/solidus, eutéctico/eutectoide.
- Difusión, leyes de Fick, Arrhenius, difusión en volumen/superficie/grano.
- Nucleación, crecimiento, precipitación, transformaciones, TTT/CCT y tratamientos térmicos.

**Defectos y propiedades**
- Vacantes, intersticiales, sustitucionales, dislocaciones y defectos extendidos.
- Elasticidad, plasticidad, endurecimiento, fractura, fatiga, creep y tenacidad.
- Conductividad, permitividad, polarización, pérdidas y ruptura dieléctrica.
- Magnetismo, dominios, histéresis, anisotropía y espintrónica.
- Propiedades ópticas, índice complejo, absorción, dispersión, emisión y fotónica.
- Corrosión, oxidación, degradación y estabilidad ambiental.

**Materiales funcionales y emergentes**
- Si, Ge, GaAs, InP, GaN, AlGaN, SiC y aleaciones.
- Óxidos funcionales, high-k, ferroelectricos y piezoeléctricos.
- Materiales magnéticos, superconductores y multiferroicos.
- Semiconductores orgánicos, OLED/OPV, polímeros conductores.
- Materiales 2D, grafeno, dicalcogenuros y heteroestructuras van der Waals.
- Nanomateriales, puntos cuánticos, nanohilos y materiales fotónicos.

**Caracterización y selección**
- XRD, SEM, TEM, AFM, EDS, XPS, SIMS, RBS, elipsometría y perfilometría.
- Hall, cuatro puntas, C-V, I-V, espectroscopia óptica, PL y Raman.
- DSC/TGA, ensayos mecánicos y análisis de fallo.
- Extracción de parámetros, incertidumbre, resolución, sensibilidad y trazabilidad.

## 9.41.2 Física de semiconductores y dispositivos (PHY-SEM / PHY-DEV)

- Bandas E(k), zonas de Brillouin, masas efectivas, DOS y densidad conjunta.
- Estadística de Fermi-Dirac, potencial químico, degeneración y no equilibrio.
- Ionización incompleta, freeze-out, narrowing del gap y dependencia con temperatura/composición.
- Transporte drift-diffusion, ecuación de continuidad, Poisson, recombinación SRH/radiativa/Auger.
- Transporte balístico, cuasi-balístico, túnel, hot carriers y efectos de alta inyección.
- Unión PN, Schottky, contactos óhmicos, MOS capacitor y heterouniones.
- MOSFET planar, FinFET, GAA/nanosheet y escalado electrostático.
- HEMT/GaN, SiC MOSFET, IGBT, superjunction y dispositivos de potencia.
- BJT/HBT, JFET, MESFET y modelos de alta frecuencia.
- Diodos túnel, resonant tunneling y TFET como familias de investigación.
- DRAM, SRAM, NAND/NOR Flash, 3D NAND, MRAM, ReRAM, PCM y FeRAM.
- Sensores Hall, fotodetectores, CMOS image sensors, MEMS y NEMS.
- ESD, latch-up, hot-carrier degradation, BTI, TDDB, electromigración y SOA.
- Modelos compactos, extracción de parámetros, TCAD y límites de SPICE.

## 9.41.3 Microfabricación y proceso (PHY-FAB)

- Crecimiento de lingote, corte, pulido, limpieza y preparación de oblea.
- Oxidación térmica, nitruración, dieléctricos high-k y control de interfaz.
- Difusión, implantación iónica, daño de red, canalización, recocido y activación.
- Epitaxia, CVD, LPCVD, PECVD, MOCVD, MBE, PVD, ALD y deposición selectiva.
- Fotolitografía i-line, KrF, ArF, inmersión, EUV y High-NA EUV.
- Máscaras, retículas, pellicles, resist positivo/negativo, CAR, metal-oxide resist, underlayers y bake.
- Óptica de proyección, coherencia, NA, pupil, aberraciones, polarización, PSF/MTF y ventana de proceso.
- OPC, phase-shift, inverse lithography, source-mask optimization, multipatterning y stitching.
- Efectos estocásticos, shot noise, LER/LWR, defectos de resist y sensibilidad de dosis.
- Grabado húmedo, plasma, RIE, ICP, DRIE, ALE, selectividad y perfiles de alto aspect ratio.
- CMP, limpieza, strip, contaminación metálica/orgánica/partículas y control de superficie.
- FEOL, MOL/MEOL, BEOL, contactos, siliciuros, barreras, vias, interconexión Cu/Ru/Co y low-k.
- Metrología, inspección, overlay, CD, defect density, SPC, yield y process window.
- Integración de proceso, presupuesto térmico, compatibilidad de materiales y control de variabilidad.

## 9.41.4 Fotónica y optoelectrónica (PHY-PHO)

- Óptica guiada y electromagnetismo en medios dispersivos/absorbentes.
- Modos de fibra, V-number, LP/HE/EH/TE/TM, dispersión modal/cromática y pérdidas.
- Guías integradas, silicon photonics, acopladores, interferómetros y resonadores de anillo.
- Cristales fotónicos, plasmones, metamateriales y óptica nanofotónica.
- LED, OLED, láser semiconductor, DFB/DBR, VCSEL, láser de cascada cuántica.
- PIN/APD/SPAD, fotodetección coherente, responsividad, NEP y ancho de banda.
- Moduladores electroópticos, Pockels/Kerr, Mach-Zehnder y moduladores de anillo.
- WDM, acoplo, presupuesto óptico y enlaces datacom/telecom.
- Materiales ópticos: Si, SiN, InP, GaAs, LiNbO3, polímeros y heterointegración.

## 9.41.5 Integración avanzada y empaquetado (PHY-PKG)

- Interposer, RDL, TSV, microbumps, hybrid bonding y fan-out.
- 2.5D, 3D, chiplets, die-to-die y wafer-to-wafer.
- HBM y memorias apiladas; canales, ancho de banda y energía por bit.
- Integridad de señal, integridad de potencia, crosstalk, retorno, skew y SI/PI.
- Disipación térmica, resistencia de contacto, hotspots, expansión diferencial y warpage.
- Fiabilidad de uniones, ciclos térmicos, electromigración, fatiga y delaminación.

---

# 9.42 Reparto de propiedad entre laboratorios

| Tema | Propietario | Consumidores |
|---|---|---|
| Física general, campos, ondas, óptica y cuántica | PhysicsLab | AerospaceLab, SignalsLab, CircuitsLab |
| Materiales, estado sólido y propiedades constitutivas | PhysicsLab | CircuitsLab, DigitalLab, AerospaceLab |
| Física de dispositivos semiconductores | PhysicsLab | CircuitsLab |
| Modelo terminal y solver de circuitos de diodos/BJT/MOS/JFET | CircuitsLab | PhysicsLab como referencia de física |
| Proceso de fabricación, litografía y materiales de proceso | PhysicsLab / PHY-FAB | CircuitsLab, documentación y diseño de chips |
| Fotónica física, materiales, guías y dispositivos ópticos | PhysicsLab | SignalsLab, AerospaceLab |
| Circuitos fotónicos, drivers, TIA y redes eléctricas | CircuitsLab | SignalsLab |
| Modulación, canal, BER, DSP y enlace | SignalsLab | AerospaceLab |
| Empaquetado, interconexión, SI/PI y térmica de sistema | CircuitsLab con modelos materiales de PhysicsLab | DigitalLab, SignalsLab |
| Lógica, arquitectura digital, temporización y verificación RTL | DigitalLab | CircuitsLab y arquitectura de chips |

No se duplicará un modelo constitutivo por estar utilizado en dos disciplinas. El catálogo de materiales debe ser compartido; el modelo físico y el modelo terminal son capas distintas.

---

# 9.43 Simuladores teóricos que faltan y visualización necesaria

No se requiere reproducir software industrial cerrado. Sí se requieren modelos educativos y de ingeniería, de fidelidad declarada:

1. **Materiales:** diagrama de fase interactivo, difusión 1D, perfil de dopaje, curva esfuerzo-deformación, difractograma XRD y mapas de propiedades.
2. **Semiconductores:** bandas E(k), DOS, Fermi, Poisson 1D, PN, MOS capacitor, curvas I-V/C-V, recombinación y transporte.
3. **Dispositivos:** regiones de operación, familias I-V, pequeña señal, dependencia térmica, SOA y comparación entre modelos.
4. **Litografía:** máscara→óptica→imagen aérea→resist→patrón; explorar λ, NA, k1, dosis, foco, aberración, CD, DOF, OPC y variabilidad.
5. **Procesos:** sección transversal de la oblea por pasos, deposición, conformalidad, grabado isotrópico/anisotrópico, implantación, difusión y CMP.
6. **Metrología/yield:** mapas wafer, CD/overlay, distribución de defectos, SPC, rendimiento y sensibilidad de parámetros.
7. **Fotónica:** modos de guía/fibra, campo transversal, dispersión, resonadores, espectros, transferencia y presupuesto óptico.
8. **Packaging:** stack 2.5D/3D, TSV, interposer, HBM, RDL, perfil térmico y parásitos de interconexión.

Toda figura será generada desde parámetros calculados, con unidades y supuestos visibles. Los diagramas de proceso no se etiquetarán como simulación industrial calibrada si solo son modelos esquemáticos.

---

# 9.44 Sin prácticas obligatorias: alcance de teoría, cálculo y simulación

La completitud de PhysicsLab **no depende de prácticas presenciales, montaje físico, sala limpia, adquisición de medidas ni instrumentación real**. Los contenidos experimentales/metrológicos que se mantengan se limitarán a la teoría de medida, caracterización, interpretación de datos, incertidumbre y validación de modelos.

El producto debe ofrecer:
- Teoría explicada y derivaciones.
- Modelos analíticos y numéricos.
- Calculadoras con hipótesis y límites.
- Simulación y exploración paramétrica.
- Gráficas, diagramas, escenas y animaciones científicas.
- Ejemplos resueltos, problemas teóricos y datos de referencia.
- Comparación con fuentes y modelos publicados.

Los ejercicios de resolución y los datos sintéticos son instrumentos de aprendizaje/verificación, no prácticas de laboratorio. No se exigirá que el usuario controle equipos, fabrique muestras ni ejecute un protocolo experimental para completar una materia.

---

# 9.45 Criterios de aceptación y roadmap revisado

## 9.45.1 Auditoría de cobertura

Cada requisito nuevo debe enlazarse a:
- ID estable PHY-* o CI-DEV-*.
- Símbolo de código y archivo, si existe.
- Ruta UI real.
- Tests y oráculo independiente.
- Gate y alcance certificado, si existe.
- Limitaciones conocidas.
- Fuente académica o industrial.
- Estado: EXISTENTE-CÓDIGO, PARCIAL-CÓDIGO, DOCUMENTADO-SIN-CÓDIGO, PENDIENTE o CERTIFICADO.

«Existe un test» no equivale a cobertura total. «ENLAZADO» en CIRCUITS_MATRIX no equivale a oráculo evaluado. «CERTIFIED» de un gate no se hereda a parámetros o regímenes añadidos después.

## 9.45.2 Prioridades

1. **P0 — Reconciliación canónica:** incorporar PhysicsLab al catálogo maestro, reconciliar CI-DEV-01..41, UI y gates; corregir inventarios históricos y separar modelos compartidos.
2. **P0 — Catálogo único de materiales:** propiedades, composición, fase, temperatura, incertidumbre y procedencia; consolidar Eg/ni/movilidad/permitividad.
3. **P1 — Física avanzada de dispositivos:** completar modelos MOS escalados, GAA/nanosheet, FinFET, GaN/SiC, memorias y fiabilidad con niveles de fidelidad.
4. **P1 — Ciencia de materiales:** termodinámica, cinética, fases, defectos, difusión, propiedades y caracterización.
5. **P1 — Microfabricación:** flujo FEOL/MOL/BEOL, litografía, resist, deposición, grabado, implantación, CMP e integración.
6. **P1 — Metrología y yield:** CD, overlay, defectividad, incertidumbre, SPC y rendimiento.
7. **P1 — Fotónica:** fibra, guías, silicon photonics, moduladores, resonadores y dispositivos.
8. **P1 — Packaging:** 2.5D/3D, chiplets, HBM, TSV, hybrid bonding, SI/PI y térmica.
9. **P2 — Simulación avanzada:** TCAD educativo, modelos de proceso, óptica vectorial avanzada, materiales 2D, fotónica nanométrica y modelos estocásticos.
10. **P2 — Industria y sostenibilidad:** coste, consumo de materiales/agua/energía, impacto ambiental, seguridad de proceso y análisis de ciclo de vida.

## 9.45.3 Definition of Done

PhysicsLab no se considerará de nivel universitario-industrial por enumerar temas. Para cada familia P0/P1 debe existir una cadena comprobable de teoría→modelo→resultado→visualización→test/oráculo→límite declarado. La litografía debe poder calcular resolución, DOF, exposición y sensibilidad; los procesos deben representar secuencias y perfiles; los dispositivos deben distinguir física, modelo compacto y circuito; los materiales deben llevar fuente y rango de validez; y la integración debe conectar die, interposer, paquete y sistema.

**Conclusión:** el alcance correcto de PhysicsLab es la física y ciencia de materiales que permite entender desde la estructura atómica y los portadores hasta la fabricación, integración y fiabilidad de sistemas electrónicos y fotónicos modernos. CircuitsLab resuelve los circuitos y modelos terminales; PhysicsLab aporta la teoría y los modelos físicos compartidos. Las prácticas físicas no son requisito.

# 9.46 Oleada 1 implementada — núcleo común (rama `física`, 2026-12-11)

La oleada 1 de §9.24 queda implementada sobre el registro existente (198 operaciones, sin operaciones nuevas):

| Requisito | Entrega | Evidencia |
|---|---|---|
| PHY-CORE-001 | `ModeloFisico` versionado (sistema, geometría, dimensionalidad, condiciones, hipótesis, convenciones, versión de constantes) en `physics/contrato.py`; fusión de hipótesis en `calcular` | `tests/test_fisica_nucleo_comun.py` |
| PHY-CORE-002 | `physics/constantes.py`: catálogo único (19 constantes con unidad, incertidumbre cuando CODATA la da y procedencia); los ~24 módulos que duplicaban constantes importan de él | ídem + regresión part1–5/clásica/cuántica |
| PHY-CORE-003 | `ResultadoFisica.incertidumbre` poblado en propagación de errores y estadística experimental; `±` en `como_texto` | ídem |
| PHY-CORE-004 | `physics/corrector.py`: diagnóstico dimensional/signo/álgebra/magnitud/procedimiento con conversión de unidades acotada | ídem |
| PHY-INT-002 (+ §9.37 paso 2) | `physics/materiales.py`: Si/Ge/GaAs versionados (composición, fase, Eg Varshni, Nc/Nv/ni, εr, fuente Sze); `MATERIALES` de Circuits derivado sin cambiar valores ni API | ídem + `test_circuits_calc_dispositivos_fisica.py` |
| §9.37 paso 1 / §9.45.2 P0.1 | `physics/inventario.py` (`MAPA_PHY`) + inventario legible en `docs/labs/PHYSICS_INVENTARIO_PHY.md`, con puerta registro↔inventario | ídem |

Límites declarados de esta oleada: el corrector no evalúa texto libre ni procedimientos escritos (solo valores/unidades y si se aportó desarrollo); su parser dimensional cubre las unidades escolares habituales listadas en el módulo; el catálogo de materiales no incluye GaN (sin parámetros completos con procedencia en el repo, §9.38.3) ni aleaciones por composición; `EXISTENTE-CÓDIGO` en el inventario no es validación oficial (regla 11). Oleadas 2–6 de §9.24 quedan como especificación pendiente.

**Cierre de la oleada 1 (integración posterior, mismo día).** Sobre la entrega anterior:

- **Motor común de unidades integrado en el contrato (PHY-CORE-002):** nuevo adaptador `physics/unidades.py` sobre `domain/circuits/units.py` (tokens simples del motor; compuestas y tokens escolares —eV, rpm, °C→K, hora— del adaptador). `num()` acepta cantidades explícitas y `calcular` normaliza toda la entrada una vez (`normalizar_entradas`), así que también las operaciones que leen con `.get` reciben números en la unidad de la clave o en SI. `ResultadoFisica.dimensiones()` y `valores_si()` exponen dimensiones/conversiones del motor común, y el corrector delega en este adaptador (sin parser propio).
- **Tipo de solución tipado (§9.3.4):** campo `tipo_solucion` (`exacta`/`analitica`/`numerica_convergida`/`estimacion`/`experimental`/`no_soportada`) derivado del sello por defecto, sobrescribible por operación (`experimental` en estadística experimental) y validado en el builder; visible en `como_texto`. El procedimiento sigue siendo la traza paso a paso existente (`Trace` con `why`).
- **Inventario al nivel de §9.37 paso 1:** `SIMBOLOS_PHY` (62 símbolos públicos no-operación de los módulos de física, con puerta AST que falla si aparece uno sin enlazar), `UI_PHY` (paneles de física y optoelectrónica) y `GATES_PHY` (F8-H/I/J/K con su alcance) en `physics/inventario.py`, reflejados en las secciones B–D de `PHYSICS_INVENTARIO_PHY.md`.
- **GaN:** sigue pendiente como fila del catálogo canónico: en el repo solo hay valores de Eg sueltos en tests (p. ej. el barrido de `test_circuits_ci9_optoelectronica.py`), sin conjunto completo Nc/Nv/ni/Varshni con fuente trazable; no se inventa la fila. Asimismo, el inventario se extendió a los símbolos de Circuits de semiconductores/optoelectrónica (51 entradas con doble enlace PHY + CI-DEV y tests desde `CIRCUITS_MATRIX.md`; sección F del inventario), con dos huecos explícitos: `calc_cristal` sin fila CI-DEV propia y `ui/optoelectronica.HeterounionPanel` sin test directo.

# 9.47 Oleada 2 implementada — cobertura fundamental (rama `física`, 2026-12-11)

La oleada 2 de §9.24 (cerrar lagunas de cobertura fundamental reutilizando el núcleo común) añade 6 operaciones al registro (198 → 204), todas en `physics/cobertura_fundamental.py` con muestra canónica, doble camino y sello:

| Operación nueva | PHY-ID | Contenido | Segundo camino |
|---|---|---|---|
| `viga_biapoyada_cargas` | PHY-MEC-002 | Reacciones, cortante y momento flector de viga biapoyada con cargas puntuales | Residuo de momentos en el apoyo derecho |
| `elasticidad_deformacion` | PHY-FLU-001 | Tracción, torsión circular y voladizo en flexión (selector `modo` obligatorio) | Energía de deformación / Castigliano |
| `exergia_flujo_gas_ideal` | PHY-TER-002 | Exergía específica y total frente a un estado muerto dado | Descomposición isóbara + isoterma |
| `fibra_optica_parametros` | PHY-PHO-002 | NA, V, modos, λ de corte y pérdida de fibra escalonada | V desde λ de corte y NA desde el ángulo |
| `semiconductor_canonico` | PHY-MAT-001 | Eg Varshni, Nc/Nv/ni y portadores desde el catálogo canónico de materiales | Ley de acción de masas n·p = ni² (+ contraste con ni de libro) |
| `banda_parabolica_dos` | PHY-SEM-001 | E(k), velocidad de grupo y DOS de banda parabólica isótropa | v_g por derivada centrada de E(k) |

Límites declarados: la estática nueva cubre la viga biapoyada con cargas verticales (no hay aún solver general de equilibrio ni DCL editable — oleada 3 de visualización); la elasticidad es lineal y de tres modos cerrados; la fibra usa la aproximación escalonada de modos (V²/2); el semiconductor canónico es Boltzmann no degenerado (fuera de ahí el sello degrada a DISCREPANT con la hipótesis incumplida explícita); la banda es isótropa de banda única. El asistente de enunciado recomienda también estas operaciones (alias nuevos en `physics/enunciado.py`). Suite de física: 62 ficheros, 908 tests recogidos; `audita_laboratorio_fisica()` 289/289.

**Ampliación misma oleada (estado sólido y fotónica EAFO):** 7 operaciones más en `physics/estado_solido.py` y `physics/fotonica.py` (registro: 211) — `transporte_semiconductor_canonico` (PHY-SEM-004), `union_pn_canonica` (PHY-DEV-001), `heterounion_bandas` (PHY-SEM-005), `recombinacion_srh` (PHY-SEM-004), `contacto_metal_semiconductor` (PHY-SEM-005), `fibra_dispersion_modal` (PHY-PHO-002) y `enlace_optico_modulado` (PHY-PHO-001) — reutilizando portadores canónicos y el catálogo de materiales. La matriz de huecos §9.4–§9.12 contra `MAPA_PHY` vive en `docs/labs/PHYSICS_GAP_MATRIX.md`: las filas de mecánica/EM/ondas/óptica que siguen Parcial/Hueco (equilibrio general, tensor/precesión, hidrostática de superficies, Darcy, Poisson, destrucción de exergía, ciclos Diesel/Brayton, NTU, dispersión en viga, potencia acústica, instrumentos ópticos, superconductor) quedan planificadas con nombre de operación y se cierran en la siguiente tanda; no se dan por cerradas en esta oleada.

**Cierre de la oleada 2 (cobertura clásica):** las 14 operaciones planificadas en la matriz se implementaron en `physics/cobertura_clasica.py` (equilibrio general 2D, tensor de inercia 3D, fuerza hidrostática plana, Darcy-Weisbach, Poisson/corte, destrucción de exergía, ciclos Diesel/Brayton/Stirling, cambio de fase, intercambiador NTU, dispersión en viga, potencia acústica, instrumentos ópticos, superconductor y mareas; registro en 225 operaciones). La matriz `docs/labs/PHYSICS_GAP_MATRIX.md` queda actualizada: las filas §9.4–§9.11 están Cubierto o Parcial-justificado con el resto asignado explícitamente a las oleadas 3 (visualización/DCL), 4 (simulación) y 5/6 (datos con fuente y validación externa).

**Cierre definitivo de la oleada 2 (tanda final):** las operaciones planificadas restantes se implementaron en `physics/oleada2_cierre.py` (hoy `problemas_clasicos.py`) (equilibrio general 3D, precesión/rotación libre, osciladores acoplados, batidos, aleta/NTU cruzado, dispersión en viga, potencia acústica, instrumentos ópticos, aberración esférica por trazado exacto y potenciales/gauge) y el modo Rankine con entalpías suministradas en `ciclos_termicos_avanzados` (registro en 232 operaciones; las duplicadas heredadas de la tanda anterior se limpiaron del registro, las muestras, el inventario y la UI). La matriz `docs/labs/PHYSICS_GAP_MATRIX.md` refleja el cierre fila a fila.

**Cierre definitivo de la oleada 2 (tanda final):** las operaciones restantes de la matriz se implementaron en `physics/oleada2_cierre.py` (hoy `problemas_clasicos.py`) (rotación libre de Euler general con RK4, potencial efectivo orbital, tensión superficial por Laplace, tensor de tensiones 2D con Mohr y von Mises, histéresis desde puntos B-H suministrados, verificación de condiciones de contorno en interfase, régimen de campo cercano/lejano, transmisibilidad de vibraciones, modos de membrana circular, balance de volumen de control y números adimensionales) y el modo Rankine con entalpías suministradas en `ciclos_termicos_avanzados` (registro en 243 operaciones). La puerta sin-defaults cazó tres `.get` con defecto en el módulo nuevo, corregidos antes del cierre. Las filas §9.4–§9.11 de la matriz quedan Cubierto o Parcial-justificado con el resto asignado a las oleadas 3/4/5-6.

# 9.48 Oleada 3 implementada — visualización científica (rama `física`, 2026-12-11)

La oleada 3 de §9.24 (visualización científica, §9.15) queda implementada sobre el registro existente (sin operaciones nuevas):

- **Helpers** (`physics/graficas.py`): `serie_xy`, `grafica_xy` y `muestrear` (con filtrado de no-finitos) sobre el `Graph`/`Serie` del contrato común, con descripción accesible obligatoria.
- **Pestaña «Gráfica» en la UI de PhysicsLab**: reutiliza `PlotView` de `ui/lab_view.py` con la descripción textual de la gráfica; se limpia en los caminos de error y se anuncia «este resultado no tiene gráfica» cuando la operación no emite ninguna.
- **Operaciones con gráfica**: esta tanda añade gráfica a 11 operaciones representativas por familia (oscilador x(t), proceso p-V, onda en cuerda y(x), órbita kepleriana, |psi_n|^2 del pozo, pdf de Maxwell-Boltzmann, frenado en raíles v(t), perfil B(z) de solenoide finito, enfriamiento transitorio T(t), presión hidrostática p(y) y DOS de banda parabólica), que se suman a las 10 que ya emitían (electrostática/capacidad/magnetostática de exámenes UPC): **21 operaciones emiten gráfica** de las 247 registradas.
- **Límites declarados**: no hay aún editor de DCL ni animaciones temporales (PHY-VIS-002/004), ni visualización 3D de campos (PHY-VIS-003, oleada 3 en el spec §9.15.4 queda para la siguiente tanda de visualización), ni paneles coordinados (PHY-VIS-005); el ciclo de Carnot no emite gráfica porque su entrada no fija volúmenes absolutos (sería inventar el estado inicial). (Superado por §9.52–§9.58: DCL editable con elementos, campo 3D con mallas, animación temporal, paneles coordinados, VIS-006/007 cerradas en su alcance declarado.)

# 9.49 Oleada 4 implementada — experimentación y simulación (rama `física`, 2026-12-11)

La oleada 4 de §9.24 (experimentación y simulación: datos experimentales, incertidumbre, EDO/EDP, convergencia y modelos numéricos) queda implementada sobre el núcleo común:

| Capacidad | Entrega |
|---|---|
| PHY-EXP-002 regresión | `regresion_experimental` en `errores.py`: mínimos cuadrados con residuos, R², errores estándar de pendiente/intercepto, predicción en x de evaluación y gráfica datos+ajuste; tipo de solución `experimental` |
| PHY-EXP-001 calibración | `calibracion_instrumento`: sesgo frente a referencias, corrección recomendada, incertidumbre tipo A y cumplimiento de tolerancia, desde lecturas suministradas |
| PHY-CMP-001 integradores | `integrador_edo_convergencia` en `simulacion.py`: oscilador armónico y decaimiento exponencial con Euler o RK4, error frente a la solución analítica exacta y orden observado por duplicación de pasos |
| PHY-CMP-002 EDP declarada | `simulacion_calor_1d_explicita`: FTCS con r=0.4 declarado y subpasos automáticos hasta t_final, contraste con doble resolución espacial y con el perfil lineal estacionario |

Límites declarados: la regresión asume linealidad y residuos homocedásticos (sin ajuste ponderado ni diagnósticos avanzados); el integrador cubre dos casos clásicos con referencia analítica (no es un solver EDO general); la simulación de calor es 1D con extremos Dirichlet constantes y propiedades constantes; el segundo camino de convergencia es el mismo esquema con doble resolución, no un método independiente. La normalización central de entradas (oleada 1) cubre las cantidades con unidad en estas operaciones vía `num()`/`calcular`.

# 9.50 Oleada 5 implementada — física moderna y materiales (rama `física`, 2026-12-11)

La oleada 5 de §9.24 (física moderna y materiales) queda implementada sobre el catálogo de materiales y los motores existentes (10 operaciones nuevas, registro en 261):

| Operación | PHY-ID | Contenido |
|---|---|---|
| `cristalografia_reticular` | PHY-MAT-002 | Espaciado de Miller, densidad atómica y empaquetamiento SC/BCC/FCC/diamante |
| `difusion_arrhenius` | PHY-MAT-003 | D(T) de Arrhenius, longitud de difusión y perfil erfc con datos suministrados |
| `vacantes_concentracion` | PHY-MAT-003 | Fracción y número de vacantes en equilibrio (H_f, S_f de entrada) |
| `fracciones_fase_palanca` | PHY-MAT-003 | Regla de la palanca sobre composiciones de fase suministradas |
| `masas_efectivas_dos` | PHY-SEM-001 | Masa efectiva DOS desde Nc(T) |
| `cuasi_fermi_no_equilibrio` | PHY-SEM-004 | Separación cuasi-Fermi bajo inyección |
| `litografia_resolucion_dosis` | PHY-FAB-002 | Rayleigh k1·λ/NA, DOF λ/NA² y margen de dosis (DUV/EUV por régimen de λ) |
| `guia_canal_efectivo` | PHY-PHO-003 | Índice efectivo TE0 de guía slab simétrica por bisección de la característica |
| `niveles_atomicos_hidrogenoides` | PHY-ATM-001 | Niveles Z², Rydberg catalogado y λ de transición |
| `colision_relativista_conservacion` | PHY-PAR-001 | Colisión elástica 1D vía marco centro de masas, con conservación E/p verificada |

Límites declarados: GaN sigue sin fila en el catálogo canónico (sin conjunto completo Nc/Nv/ni/Varshni con fuente en el repo: solo Eg sueltos en tests); la cristalografía es cúbica ideal; la litografía es el modelo de Rayleigh con k1/dosis/umbral suministrados (sin flujo de fabricación completo FAB-001/004/005); la guía canal usa el método del índice efectivo sobre el slab equivalente (no un solver 2D); la colisión relativista es elástica 1D sin creación de partículas. Las filas §9.10.2 y §9.12.x de la matriz quedan actualizadas en consecuencia.

# 9.51 Oleada 6 implementada — validación externa (rama `física`, 2026-12-11)

La oleada 6 de §9.24 (validación externa: casos publicados, oráculos independientes, referencias experimentales) queda implementada como catálogo ejecutable `physics/validacion_externa.py` (PHY-VAL-001), que cumple la regla 11 de `AGENTS.md`: cada caso transcribe el enunciado en las claves de entrada del motor y la respuesta oficial publicada; el motor produce el valor comparado y el informe registra fuente, cantidad, esperado, valor del motor, diferencia relativa y tolerancia declarada por caso.

| Grupo | Casos | Resultado |
|---|---|---|
| Oficiales UPC (Final 2023 P2/P4, Final 2024 P1/P3/P4, Parcial 2022 P3, ETSETB P1.1.1/P1.1.7/P2.11) | 8 | 8 coinciden dentro de la tolerancia de redondeo oficial |
| Oráculo analítico independiente (identidad de Poynting = I²R) | 1 | Coincide (rel < 1e-9) |
| Referencias experimentales (año juliano/órbita terrestre, pico solar ~500 nm) | 2 | Coinciden dentro del 1 % declarado |
| **En alcance** | **11** | **11 coinciden, 0 difieren, 0 sin valor** |
| No soportados declarados (contados aparte, nunca como resueltos) | 4 | NO01 Parcial 2019 P2 (parcial: reparametrización rho_0 fuera del motor), NO02 Rankine con vapor real (sin tablas con fuente), NO03 GaN canónico (sin conjunto completo con fuente), NO04 Navier-Stokes numérico (fuera de alcance) |

Además, dos oráculos metamórficos independientes (linealidad electrostática al duplicar cargas y tercera ley de Kepler T ∝ a^3/2) y una puerta que falla cerrada: si un caso difiere, el informe lo marca `difiere` y el test exige 0 en esa categoría. Límites declarados: la matriz es una muestra finita (11 casos, predominio de electromagnetismo UPC) y valida solo esos ejercicios concretos; no prueba corrección general ni sustituye a los tests de exámenes EAFO/PAU ya existentes, que siguen siendo evidencia adicional fuera de esta matriz.

# 9.52 Segunda tanda de visualización implementada — DCL, campo 3D, animación y paneles coordinados (rama `física`, 2026-12-11)

La segunda tanda de §9.15.3–§9.15.5 (PHY-VIS-002..005) queda implementada en la UI de PhysicsLab, reutilizando `PlotView`/`PlotView3D` de `ui/lab_view.py`:

| Requisito | Entrega |
|---|---|
| PHY-VIS-002 DCL editable | Pestaña «DCL (editable)»: tabla editable Nombre/Fx/Fy con añadir/eliminar fuerza, lienzo vectorial `LienzoDCL` (flechas con escala lineal declarada por máximo) y resultante ΣF con estado de equilibrio en vivo |
| PHY-VIS-003 Campo 3D | Pestaña «Campo 3D» con `PlotView3D` (rotación por arrastre, zoom, orden de pintor) alimentado por `graficas.lineas_campo_carga_puntual`: líneas radiales en direcciones deterministas (Fibonacci), sentido saliente/entrante según el signo de Q y criterio de dibujo declarado en la propia pestaña (densidad/escala de escena normalizadas, no magnitudes) |
| PHY-VIS-004 Animación temporal | Scrubber + reproducir/pausar + paso en la pestaña «Gráfica» (§9.15.5): fotogramas = prefijos calculados de la serie del resultado (`graficas.fotogramas_prefijo`), sin interpolación; temporizador real de 60 ms |
| PHY-VIS-005 Paneles coordinados | Un único índice temporal (`_sincronizar_tiempo`) actualiza a la vez la gráfica (prefijo), la etiqueta de lectura con tiempo físico y valor del último punto calculado, y el estado de reproducción; en el DCL, editar la tabla actualiza lienzo y resultante en la misma pasada |

Límites declarados: el DCL cubre fuerzaspuntuales editables (sin poleas, apoyos, restricciones ni exportación SVG/PDF todavía, §9.15.6); la escena 3D es de líneas de una carga puntual (sin mallas, isosuperficies ni selección de punto con magnitudes); la animación reproduce prefijos de series ya calculadas (no resuelve estados nuevos por fotograma); la coordinación cubre gráfica↔lectura y tabla↔lienzo↔resultante, no un layout multilienzo completo. PHY-VIS-006 (regresión visual/exportación) y PHY-VIS-007 (incertidumbre/residuos visuales) siguen pendientes. GaN (NO03) y Rankine con vapor real (NO02) se mantienen como excluidos declarados: verificado el 2026-12-11 que en `src/` no hay parámetros GaN con fuente ni tablas de vapor/IAPWS en el repo; no se inventan datos.

# 9.53 Incertidumbre/residuos y exportación implementadas — PHY-VIS-007 y §9.15.6 (rama `física`, 2026-12-11)

| Pieza | Entrega |
|---|---|
| PHY-VIS-007 banda | `graficas.grafica_con_banda` (series central, +1σ, −1σ con σ escalar o por punto); la regresión experimental la emite con la banda ±1σ de la media ajustada, σ(x)=s·sqrt(1/n+(x−x̄)²/Sxx) |
| PHY-VIS-007 residuos | `graficas.serie_residuos` (observado − predicho); la regresión la incluye como quinta serie de su gráfica |
| PHY-VIS-007 UI | Pestaña «Incertidumbre» con dos `PlotView`: banda (datos+ajuste±1σ) y residuos con línea cero; texto descriptivo y limpieza en caminos de error |
| §9.15.6 exportación | Botones SVG/PDF (vectorial, vía `QSvgGenerator`/`QPdfWriter` + render del widget), PNG (raster) y CSV (`graficas.csv_de_grafica` con metadatos de ejes, descripción y filas por serie) en la pestaña «Gráfica» |

Límites declarados: la banda/residuos se emiten hoy solo en operaciones con ajuste (regresión experimental); el resto de operaciones con campo `incertidumbre` no dibujan banda automática. La exportación usa el render del widget actual (no un informe con pie/método/versión completo, §9.15.6 parcial). PHY-VIS-006 queda parcialmente cubierta (tests visuales de esta tanda y exportación), sin regresión visual por snapshots ni pruebas de rendimiento. Siguen excluidos declarados NO02/NO03 sin fuente en el repo (ver §9.52).

# 9.54 Caso NO01 resuelto — perfil rho=a·r^n desde el enunciado (rama `física`, 2026-12-11)

El caso parcial NO01 (UPC Parcial 03/04/2019 P2) queda resuelto directamente por el motor: `calculadora_electrostatica_continua_simetries` aceptaba el coeficiente `a` solo como clave raíz, y ahora también dentro de `perfil` (`perfil.a`, junto a `n`), que es la forma del enunciado ρ(r)=a·r^n. No se requirió reparametrizar a rho_0 fuera del motor.

- Caso V12 en `physics/validacion_externa.py`: R=8 cm, a=5 C/m^5, n=2 → Q_total oficial 4,1177·10⁻⁵ C, coincidente (tol. rel. 1e-3).
- Matriz de validación: 12 en alcance (9 oficiales UPC, 1 analítico, 2 experimentales), 12 coincidentes; no soportados restantes: NO02 (Rankine vapor real), NO03 (GaN), NO04 (Navier-Stokes).
- Nota de honestidad: el `~1.07e-2 J` de energía que citaba el docstring histórico del test de motores es inconsistente con su propia fórmula analítica (que da ≈105,8 J y coincide con el motor); por eso V12 valida Q_total y no esa cifra.
- Test dedicado `test_no01_resuelto_directo_con_a_en_perfil`: entrada en forma de enunciado y equivalencia con la forma `a` en raíz.

# 9.55 Matriz de validación externa ampliada a 18 casos (rama `física`, 2026-12-11)

Se amplía `physics/validacion_externa.py` transcribiendo casos adicionales ya presentes en los tests de exámenes del repo (entrada directa del enunciado, sin derivar datos):

| Casos nuevos | Fuente | Tipo | Cantidad validada |
|---|---|---|---|
| V13 | UPC EAFO Final 17/01/2020 P2 (guía 3 modos, 15 GHz) | oficial | dimension_a_cm = 2,50 cm |
| V14 | UPC EAFO Final 17/01/2020 P3 (mar, eps=81, sigma=4) | oficial | alpha = 80,4 Np/m |
| V15 | UPC EAFO Final 17/01/2020 P1 (Brewster n=√2) | oficial | angulo_brewster_deg = 54,7356 (tol. abs. 0,01°) |
| V16 | PAU modelo de Bohr 3→2 | experimental | λ(H-alfa) = 656,3 nm |
| V17 | PAU satélite geoestacionario | experimental | altura GEO = 35786 km |
| V18 | PAU tiro parabólico 45° | analítico | alcance = v0²·sin(2θ)/g = 40,816 m |

Matriz resultante: **18 en alcance (12 oficiales, 2 analíticos, 4 experimentales), 18 coincidentes, 0 difieren**; no soportados restantes NO02–NO04. El informe `ejecutar_validacion_externa()` incluye ahora también `tol_abs` por caso y la batería admite tolerancia absoluta pura (V15). Sigue siendo una muestra finita: predominan electromagnetismo/educación secundaria técnica; no prueba corrección general.

# 9.56 Mallas equipotenciales 3D en la escena de carga puntual (rama `física`, 2026-12-11)

La escena «Campo 3D» suma ahora las superficies equipotenciales de la carga puntual como mallas reales de `PlotView3D` (sombreado por normales y orden de pintor ya existentes):

- `graficas.malla_esfera_equipotencial(radio, n_lat, n_lon, centro)`: esfera parametrizada latitud×longitud con costura cerrada, en el formato mallas (nombre, nu, nv, puntos); todos los puntos a distancia exacta `radio` del centro (verificado en test).
- `graficas.mallas_equipotenciales_carga(q)`: una esfera por radio de escena (1,5 / 3,0 / 4,5 m) para cualquier Q≠0 —misma geometría, el signo de V lo da Q y se declara en la UI—; con Q=0 devuelve tupla vacía (V≡0 no define superficies).
- UI: `_actualizar_campo3d` pasa curvas y mallas a `set_datos`; la etiqueta declara V=kQ/r por esfera y el criterio de dibujo de §9.15.4. Render comprobado en test (pixmap no vacío, sin OpenGL).

Límites declarados: solo equipotenciales esféricas de carga puntual (sin isosuperficies de campos generales, sin cortes/clipping ni selección de punto con consulta de magnitud todavía).

# 9.57 Elementos DCL avanzados — apoyos, restricción lisa y polea (§9.15.3) (rama `física`, 2026-12-11)

El lienzo del DCL suma tipos de elemento editables y dibujados (`TIPOS_ELEMENTO_DCL`, validados en `LienzoDCL.anadir_elemento`):

| Tipo | Dibujo |
|---|---|
| `apoyo_simple` | Triángulo bajo el cuerpo con rayado del suelo |
| `apoyo_fijo` | Bloque con rayado diagonal |
| `polea_fija` | Disco sobre el cuerpo, soporte y dos ramales de cuerda hasta el cuerpo |
| `restriccion_lisa` | Superficie de contacto discontinua (trazo punteado) etiquetada |

Edición desde la pestaña DCL: selector de tipo + añadir/eliminar con lista sincronizada con el lienzo. Semántica declarada: son símbolos geométricos de apoyo/restricción (§9.15.3); no aportan fuerza por sí mismos — las reacciones se introducen explícitamente como filas de la tabla de fuerzas, de modo que añadir un elemento no altera ΣF (verificado en test). Límite: sin elementos geométricos adicionales (secciones, rayos, celdas cristalinas) ni exportación del diagrama como fichero editable de proyecto (§9.15.6 parcial, ya cubierta la exportación de gráficas en §9.53).

# 9.58 VIS-006 cerrada en su alcance declarado — informe completo, snapshots y rendimiento (rama `física`, 2026-12-11)

| Pieza | Entrega |
|---|---|
| Informe completo §9.15.6 | `graficas.informe_grafica_texto` (fuente, versión, método/sello, figura con ejes, series con puntos/unidades, hipótesis) y botón «Informe HTML» en la UI: documento autocontenido con la PNG de la gráfica embebida en base64, pie con la descripción accesible, bloque de informe y tabla de magnitudes con unidades |
| Snapshot de regresión visual | `graficas.huella_grafica`: sha256 determinista de ejes/descripción/series/puntos. Golden masters fijados para `oscilador_armonico_simple` y `regresion_experimental`; un cambio de datos genera mismatch y obliga a revisar si es intencionado |
| Rendimiento (smoke) | Muestreo de 10 000 puntos y auditoría completa de las 261 operaciones con cotas generosas (2 s y 10 s; medido en esta máquina: 0,009 s y 1,07 s). Son umbrales de humo anti-regresión grosera, no benchmarks |

Declarado: los snapshots son a nivel de datos, no de píxeles (fuentes y render varían entre máquinas); fijan estabilidad de representación, no corrección física — eso lo cubre la matriz de validación externa (§9.51–§9.55). Con esto, PHY-VIS-006 queda cerrada en el alcance anterior; los informes de proyecto con escenarios guardados reproducibles (§9.15.6) siguen fuera.

# 9.59 Matriz de validación externa ampliada a 22 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales, transcritos desde los tests de exámenes del repo con entrada directa del enunciado:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V19 | UPC Parcial EAFO 20/12/2019 (onda plana 3D, n=2) | frecuencia = 183,71 MHz |
| V20 | UPC Parcial EAFO 05/12/2019 (elíptica a derechas, n=1,5) | relación axial AR = 3 |
| V21 | UPC Problemes de medis amb pèrdues P2 (muro de piedra, 2,45 GHz) | Pr/Pi = 6,76 % |
| V22 | UPC Problemes de medis amb pèrdues P3 (semiespacio, tanδ=0,3) | n_r = 1,5186 |

Matriz resultante: **22 en alcance (16 oficiales, 2 analíticos, 4 experimentales), 22 coincidentes, 0 difieren**; no soportados restantes NO02 (Rankine vapor real), NO03 (GaN) y NO04 (Navier-Stokes). Sigue siendo una muestra finita, ahora con cobertura de parciales EAFO y problemas de clase además de finales.

# 9.60 Oleada 7 — cierre de huecos de física sin datos externos (rama `física`, 2026-12-11)

Cinco operaciones nuevas (registro: 266) que cierran huecos declarados en la matriz sin inventar datos de materiales:

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `simulacion_calor_2d_explicita` | PHY-CMP-002 | FTCS 2D en placa con bordes Dirichlet por lado y subpasos rx+ry=0,4; doble resolución espacial en el centro. Cierra el hueco de transitorio 2D de 9.9.5 |
| `magnetizacion_langevin_brillouin` | PHY-MAT-004 | M/Ms Langevin clásica o Brillouin BJ(x) con momento/J/g suministrados; promedio de Boltzmann numérico como segundo camino (integral/suma, sin la fórmula cerrada) |
| `viscoelasticidad_kelvin_voigt` | PHY-MAT-005 | Fluencia ε(t)=(σ0/E)(1−exp(−t/τ)); residuo de la EDO con derivada centrada como segundo camino |
| `niveles_moleculares_rotovibracionales` | PHY-ATM-002 | E(v,J) armónico/rígido declarado (sin acoplamiento vib-rot), ramas P/R; número de onda por dos caminos |
| `umbral_produccion_relativista` | PHY-PAR-002 | E_umbral en blanco fijo desde la masa total de productos suministrada; invariante s reconstruido como segundo camino |

Matriz tras la oleada: 9.9.5 pasa a Cubierto (recuento: 24 Cubierto, 2 Cubierto-Parcial, 1 Parcial-Cubierto, 9 Parcial); 9.6.2, 9.6.3, 9.10.2, 9.12.2 y 9.12.5 quedan Parcial con el hueco acotado al resto real (Navier-Stokes, tensor general 3D, histéresis microscópica + GaN, espectros con acoplamiento, creación de partículas). Corrección asociada: `m_p` del catálogo de constantes figuraba ×10⁻³ (sin consumidores en el código) y `mu_B` se ha añadido (CODATA) al necesitarlo Brillouin.

# 9.61 Oleada 8 — tensor de tensiones 3D y aberraciones de Seidel (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `tensor_tensiones_3d_principales` | PHY-FLU-001 | Principales 3D por solución trigonométrica del desviador (sin librerías externas), presión hidrostática, von Mises y Tresca. Segundo camino: invariantes I1/I2/I3 desde las componentes frente a los de las principales |
| `aberraciones_seidel_aplicacion` | PHY-OPT-001 | Suma de Seidel de tercer orden (esférica, coma, astigmatismo, curvatura de campo, distorsión) en el borde pupilar desde coeficientes **suministrados** en ondas. Segundo camino: identidad par/impar W(1,0)−W(1,π) = 2(W131·h + W311·h³) |

Registro: 268 operaciones. Matriz: 9.6.3 pasa a Cubierto (tensor general 3D implementado); recuento 25 Cubierto, 2 Cubierto-Parcial, 1 Parcial-Cubierto, 8 Parcial. 9.11.1 sigue Parcial: Seidel evalúa coma/astigmatismo/distorsión desde coeficientes, pero no los calcula desde superficies. Oráculos de test: uniaxial (von Mises = σ), cortante puro (σ_vm = √3·τ), diagonal ordenada, y términos de Seidel aislados.

# 9.62 Oleada 9 — oscilador cuántico armónico (rama `física`, 2026-12-11)

`oscilador_cuantico_armonico` (PHY-QNT-001) en `huecos_fisica.py` (hoy `cuantica_estados.py`): niveles E_n=ħω(n+1/2) desde masa y frecuencia suministradas, energía de punto cero, separación entre niveles e incertidumbres Δx/Δp en autoestados. Segundo camino por dos identidades independientes de la fórmula de E_n: Δx·Δp=ħ(n+1/2) y ⟨E⟩ reconstruida desde ⟨p²⟩/2m + ½mω²⟨x²⟩. Registro: 269 operaciones. La fila 9.12.1 sigue Parcial: queda el hueco de operadores/degeneración formales; el oscilador cuántico (antes «hueco») está implementado. Oráculos de test: ħ literal CODATA independiente, ratio E2/E0=5 y escalado Δx∝√(n+1/2).

# 9.63 Oleada 10 — colisión relativista con creación de partículas (rama `física`, 2026-12-11)

`colision_relativista_creacion` (PHY-PAR-002): colisión inelástica en blanco fijo con estado final declarado de dos cuerpos (masas de productos suministradas, cuya suma puede superar las masas iniciales: la masa creada procede de la energía cinética). En el CM, momento p* y energías fijados por el invariante s; energías y velocidades en el laboratorio por transformación de Lorentz. Segundo camino: conservación de E/p totales y reconstrucción de s desde el estado final. Por debajo del umbral del canal la operación falla declarada (`BAD_INPUT`), no inventa resultado. Registro: 270 operaciones. Las filas 9.12.4/9.12.5 siguen no cubiertas solo por los estados finales de varios cuerpos (hueco restante).

# 9.64 Oleada 11 — histéresis microscópica (Preisach/play) y acoplamiento vib-rot (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `histeresis_play_preisach_elemental` | PHY-MAT-004 | Hysterones independientes con semi-anchos y pesos suministrados sobre una historia de campo suministrada; conmutación estricta H>±c_i, inicio en saturación negativa declarado, trabajo neto ∮H·dM trapezoidal. Segundo camino: último cruce recorriendo la historia al revés |
| `niveles_moleculares_acoplados` | PHY-ATM-002 | E(v,J) con término −h·α_e(v+1/2)J(J+1) suministrado (sin anarmonicidad, declarado); segundo camino: ΔE como suma vibración + rotación − acoplamiento |

Registro: 272 operaciones. Matriz: 9.10.2 sigue Parcial (queda la interacción entre hysterones y GaN) y 9.12.2 Parcial-Cubierto (queda la anarmonicidad). Nota de borde verificada en test: en H exactamente igual a c_i el histerón no conmuta (desigualdad estricta).

# 9.65 Oleada 12 — secciones eficaces nucleares y anarmonicidad molecular (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `secciones_eficaces_reaccion` | PHY-NUC-001 | σ(E) por interpolación lineal **declarada** entre nodos suministrados (MeV/barn), sin extrapolación (error fuera de rango); camino libre medio 1/(nσ), probabilidad 1−exp(−d/λ) y tasa n·σ·v relativista. Segundo camino: σ por pesos de Lagrange de dos puntos |
| `niveles_moleculares_anarmonicos` | PHY-ATM-002 | E(v,J) con factor (1−x_e(v+1/2)) y acoplamiento α_e suministrados; segundo camino: ΔE como suma de términos vibracional (con corrección anarmónica), rotacional y de acoplamiento |

Registro: 274 operaciones. Matriz: 9.12.3 sigue Parcial acotada a datos tabulados globales con fuente (las evaluaciones nucleares no se inventan: los σ son de entrada) y 9.12.2 a términos de orden superior (distorsión centrífuga, x_e·y_e). Oráculos: interpolación exacta 1,5 barn a mitad de nodo con P=1−e⁻¹ para d=λ, rechazo fuera de rango, y R(0) anarmónico ΔE=h[ν(1−2x_e)+2B−3α].

# 9.66 Oleada 13 — dinámica inversa y Seidel desde trazado paraxial (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `dinamica_inversa_fuerza_variable` | PHY-MEC-007 | Fuerza variable F(t)=m·a(t) recuperada de posiciones muestreadas con paso uniforme declarado (diferencias centradas). Segundo camino: teorema trabajo-energía ∫F·dx frente a ΔEc entre puntos interiores (tolerancia de discretización declarada) |
| `seidel_desde_traza_paraxial` | PHY-OPT-001 | Sumas S_I/S_II/S_III y suma de Petzval S_IV desde radios, índices, alturas y ángulos incidentes suministrados por superficie, con la convención de signo declarada en el código (S_II con Δ(u/n) promediado marginal/principal). Segundo camino: residuo del invariante paraxial de refracción. S_V (distorsión) no se calcula: declarado |

Registro: 276 operaciones. Matriz: 9.4.3 sigue Cubierto-Parcial (inversa discreta implementada; el modelo continuo analítico sigue siendo la vía de integración existente) y 9.11.1 sigue Parcial (coeficientes desde trazado suministrado sí; desde geometría completa y S_V, no). Oráculos: parábola x=t² exacta para diferencias centradas (a=2, W=ΔEc exactos) y superficie única calculada a mano (S_I, S_III, Petzval=Φ/n′).

# 9.67 Oleada 14 — operadores escalera formales y distorsión centrífuga (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `operadores_escalera_armonico` | PHY-QNT-001 | Coeficientes √n y √(n+1) de a/a†, ⟨x²⟩ y ⟨p²⟩ en |n⟩ y [a,a†] evaluado por su acción. Segundo camino: rutas de escalera que regresan a |n⟩ (a·a† y a†·a por separado) para ⟨x²⟩/⟨p²⟩ y el conmutador |
| `niveles_moleculares_distorsion_centrifuga` | PHY-ATM-002 | Rotovibracional completo hasta −h·D_e[J(J+1)]² con D_e suministrado; segundo camino: ΔE como suma de los cinco términos |

Registro: 278 operaciones. Matriz: 9.12.1 sigue Parcial acotada al formalismo general (degeneración, otros sistemas) — la escalera del oscilador está implementada — y 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente y términos aún superiores. Oráculos: conmutador exacto 1 también para n=0 (a|0⟩=0), ⟨x²⟩ con ħ literal independiente, y R(0) con término centrífugo −4·h·D_e.

# 9.68 Proyecto DCL en JSON y consulta de punto en Campo 3D (rama `física`, 2026-12-11)

| Pieza | Entrega |
|---|---|
| Proyecto DCL (§9.15.6) | `graficas.proyecto_dcl_a_texto` / `proyecto_dcl_desde_texto`: JSON versionado (v1) con fuerzas y elementos, validado (versión, números finitos, elementos conocidos de `ELEMENTOS_PROYECTO_VALIDOS`, sincronizado con `TIPOS_ELEMENTO_DCL` de la UI). Botones guardar/cargar en la pestaña DCL; importación inválida no altera el estado |
| Consulta de punto (§9.15.4) | `graficas.campo_carga_puntual_en(Q, punto)` → (V, E, |E|) SI con la `ke_coulomb` del catálogo; singular en la carga declarada sin inventar valor. UI: spins (x,y,z) en la pestaña Campo 3D con lectura sincronizada al cambiar carga o punto |

Sin operaciones nuevas (278). Oráculos: V/E en (3,0,0) calculados a mano con 1/(4πε₀) literal, ida-y-vuelta completa del proyecto por la UI real (exportar, vaciar, importar, resultante restaurada) y rechazos de formato. Límite: la consulta es de carga puntual (sin malla de puntos ni selección por clic sobre la escena).

# 9.69 Isosuperficies generales por ray-casting y niveles por capas (rama `física`, 2026-12-11)

La escena «Campo 3D» suma un segundo modo, «Dos cargas iguales», con equipotenciales de configuraciones arbitrarias de cargas puntuales:

| Pieza | Entrega |
|---|---|
| `graficas.potencial_cargas_en` / `campo_cargas_en` | Superposición SI de cargas puntuales suministradas (singular declarado sobre cada carga); la consulta de punto de la UI los usa en este modo |
| `graficas.isosuperficie_potencial_cargas` | Ray-casting desde un centro: barrido radial con detección de cambio de signo y bisección (60 iteraciones) hasta V=V0, primer cruce por dirección; sin cruce → punto NaN declarado. Formato mallas de `PlotView3D` con costura duplicada |
| UI por capas | Selector de modo, separación entre cargas, nivel V editable con lista de niveles añadibles/eliminables; cada nivel es una malla en la escena y la consulta de punto se sincroniza con el modo |

Verificación: la isosuperficie de una carga recupera la esfera analítica R=kQ/V0 en todos los puntos de la rejilla; en dos cargas, **cada punto finito de la malla cumple |V(p)−V0|<10⁻⁴ V** recomputando el potencial por el helper independiente. Límite declarado: primer cruce desde el centro (geometrías que no cortan rayos no aparecen) y sin selección por clic sobre la escena (la consulta es por coordenadas suministradas).

# 9.70 Coeficientes de Seidel desde la geometría (trazado paraxial propio) (rama `física`, 2026-12-11)

`seidel_desde_geometria` (PHY-OPT-001) calcula las sumas S_I/S_II/S_III y la suma de Petzval ejecutando aquí el trazado paraxial completo desde radios, índices antes/después y espesores suministrados por superficie (refracción n'u' = n·u − y·Φ y transferencia y ← y + d·u′ para los rayos marginal y principal), con la misma convención de signo que `seidel_desde_traza_paraxial` — una superficie da idénticos S_I/S_III en ambas operaciones, verificado en test—. Segundo camino: el invariante de Lagrange H = n(ȳ·u − y·ū) se conserva de entrada a salida. La distorsión S_V sigue sin calcularse (declarado). Registro: 279 operaciones. La fila 9.11.1 sigue Parcial acotada a S_V y al trazado completo con stop/elementos reales.

# 9.71 Distorsión S_V en Seidel desde geometría (convención declarada) (rama `física`, 2026-12-11)

`seidel_desde_geometria` emite ahora también `S_V_distorsion_m` = −Σ Ā²·ȳ·Δ(ū/n̄) acumulada en el mismo trazado paraxial. Es la suma cruda en la convención de este código, **sin corrección de stop** (declarado en la hipótesis `sv_cruda_sin_correccion_stop`); sustituye la declaración «S_V no se calcula» de §9.70. Sin operaciones nuevas (279). Oráculo: superficie única convexa con S_V>0 calculado a mano (−Ā²·ȳ·Δ(ū/n̄) con Δ(ū/n̄) de la refracción paraxial). La fila 9.11.1 sigue Parcial acotada a la corrección de stop y al trazado completo con elementos reales.

# 9.72 Selección por clic en Campo 3D (rama `física`, 2026-12-11)

`VistaCampo3DConClic` (subclase de `PlotView3D` en la UI de PhysicsLab, sin tocar el widget compartido de otros laboratorios): un clic sin arrastre selecciona el vértice visible más cercano al píxel proyectándolo con la misma transformación del pintor (snap declarado, umbral de 40 px); el arrastre sigue rotando la cámara por el comportamiento heredado. La selección alimenta los spins (x,y,z) de la consulta de punto y refresca V/E al instante. Sin operaciones nuevas (279). Verificado con clics reales de robot de test: selecciona el vértice de una esfera equipotencial y un arrastre de 80 px rota sin seleccionar.

# 9.73 Diagramas §9.15.3 editables: secciones por capas y niveles de energía (rama `física`, 2026-12-11)

Dos lienzos vectoriales nuevos en la UI de PhysicsLab, con el mismo patrón validado que el DCL (datos en tabla/lista editable, lienzo sincronizado, validación en el widget):

| Lienzo | Pestaña | Modelo y validación |
|---|---|---|
| `LienzoSeccionCapas` | «Secciones» | Estratos (nombre, espesor relativo > 0) dibujados proporcionales a su espesor; tabla Nombre/Espesor editable con añadir/eliminar. Espesor inválido rechazado en el widget |
| `LienzoNivelesEnergia` | «Niveles» | Energías suministradas (eV) como líneas etiquetadas E_i y transiciones (i→j) como flechas con ΔE; eliminar un nivel remapea los índices de las transiciones y descarta las que lo tocaban |

Sin operaciones nuevas (279). Quedan de §9.15.3 los diagramas de rayos y redes cristalinas, entre otros tipos. Verificado por render (pixmap no vacío) y por edición completa desde el panel (presets SiO₂/Si y niveles −3,4/−1,5 eV incluidos).

# 9.74 Diagramas §9.15.3 restantes: red cristalina y rayos de lente delgada (rama `física`, 2026-12-11)

| Lienzo | Pestaña | Modelo declarado |
|---|---|---|
| `LienzoRedCristalina` | «Cristal» | Celda convencional cúbica (sc 8, bcc 9, fcc 14, diamante 18 posiciones fraccionarias) en proyección de gabinete declarada, con enlaces a vecinos más próximos (distancia mínima ×1,01). Selector de estructura validado |
| `LienzoRayosOptica` | «Rayos» | Lente delgada desde s, f (signo) y altura suministrados: imagen por 1/s+1/s′=1/f, rayos paralelo→foco, central y focal→paralelo dibujados; si s=f se declara «sin imagen» en vez de dibujar el infinito |

Sin operaciones nuevas (279). Oráculos: conteos atómicos por celda convencional, imagen convergente (s=30 cm, f=10 cm → s′=15 cm, aumento −0,5), divergente virtual y caso s=f sin imagen. Con esto quedan implementados los tipos de diagrama de §9.15.3 trabajados en esta serie (DCL, secciones, niveles, cristal, rayos); fuera quedan otros tipos del apartado (circuitos con enlace a CircuitsLab, esquemas de experimentos/instrumentos detallados y redes extendidas más allá de superceldas, redes cristalinas periódicas extendidas más allá de la celda).

# 9.75 Matriz de validación externa ampliada a 26 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales transcritos desde los tests de exámenes del repo (entrada directa, sin derivar datos):

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V23 | UPC Parcial EAFO 13/11/2019 (elíptica a izquierdas, RA=3) | relación axial = 3 |
| V24 | UPC Evaluación continua EAFO 03/11/2020 (onda −z, n=1,54, 5 GHz) | k = 161,27 rad/m |
| V25 | UPC Problemes de medis amb pèrdues P1 (túnel en roca, 600 MHz) | grosor máximo = 4,81 m |
| V26 | UPC Problemes de medis amb pèrdues P4 (conductor, 88,4 MHz) | δ piel = 75,7 µm |

Matriz resultante: **26 en alcance (20 oficiales, 2 analíticos, 4 experimentales), 26 coincidentes, 0 difieren**; no soportados restantes NO02 (Rankine vapor real), NO03 (GaN) y NO04 (Navier-Stokes). Sin operaciones nuevas (279) ni tests nuevos (886): solo cambia el catálogo ejecutado por la batería de validación.

# 9.76 Matriz de validación externa ampliada a 30 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales desde los tests de incidencia/guías y reevaluaciones EAFO del repo:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V27 | UPC Problemes d'incidència i guies P4 (guía TE10 4×2 cm, 2 mW) | E0 pico = 63,77 V/m |
| V28 | UPC Problemes d'incidència i guies P1 (guía monomodo 2×1 cm) | ancho monomodo = 7,5 GHz |
| V29 | UPC Reevaluación EAFO Junio 2020 P2 (muro con pérdidas) | α = 10,47 Np/m |
| V30 | UPC Reevaluación EAFO Junio 2020 P3 (guía monomodo 2,4–3,7 GHz) | λg = 30 cm a 2,6 GHz |

Matriz resultante: **30 en alcance (24 oficiales, 2 analíticos, 4 experimentales), 30 coincidentes, 0 difieren**; no soportados restantes NO02/NO03/NO04. Sin operaciones ni tests nuevos (279 / 886).

# 9.77 Matriz de validación externa ampliada a 34 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales desde las reevaluaciones EAFO 2021–2023 del repo:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V31 | UPC Reevaluación EAFO Julio 2021 P3 (nieve n=2,2) | n_r = 2,2 |
| V32 | UPC Reevaluación EAFO Junio 2023 P2 (guía 5×2 cm, 11 mW) | E0 pico = 144 V/m |
| V33 | UPC Reevaluación EAFO Junio 2023 P3 (suelo σ=186 S/m) | α = 303 Np/m |
| V34 | UPC Reevaluación EAFO Julio 2021 P2 (guía 5×3 cm, TE10) | λg = 6,51 cm a 5,5 GHz |

Matriz resultante: **34 en alcance (28 oficiales, 2 analíticos, 4 experimentales), 34 coincidentes, 0 difieren**; no soportados restantes NO02/NO03/NO04. Sin operaciones ni tests nuevos (279 / 886).

# 9.78 Matriz de validación externa ampliada a 38 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales desde las reevaluaciones EAFO 2021–2025 del repo:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V35 | UPC Reevaluación EAFO Julio 2021 P1 (cascada de retardadores) | AR = √3 |
| V36 | UPC Reevaluación EAFO Junio 2022 P2 (12 GHz, n=√3) | θ_Brewster = 60° |
| V37 | UPC Reevaluación EAFO Junio 2022 P3 (guía 5×2 cm TE10) | β = 83,78 rad/m |
| V38 | UPC Reevaluación EAFO Julio 2025 P2 (guía TM11) | λg = 6,88 cm |

Matriz resultante: **38 en alcance (32 oficiales, 2 analíticos, 4 experimentales), 38 coincidentes, 0 difieren**; no soportados restantes NO02/NO03/NO04. Sin operaciones ni tests nuevos (279 / 886).

# 9.79 Matriz de validación externa ampliada a 42 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales desde las reevaluaciones EAFO 2022–2026 del repo. El runner acepta ahora rutas punteadas en `cantidad` (p. ej. `rho_TE.modulo`) para cantidades anidadas de los motores:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V39 | UPC Reevaluación EAFO Junio 2022 P1 (continuo 625 MHz, n=4) | n_i = 0,36 |
| V40 | UPC Reevaluación EAFO Junio 2023 P1 (láser 680 nm, polarizador 30°) | potencia final = 12 mW |
| V41 | UPC Reevaluación EAFO Junio 2024 P1 (láser 680 nm a 45°, n=4,23) | \|rho_TE\| = 0,71 |
| V42 | UPC Reevaluación EAFO Julio 2026 P3 (guía TE10, fc=6 GHz) | λg = 3,75 cm a 10 GHz |

Matriz resultante: **42 en alcance (36 oficiales, 2 analíticos, 4 experimentales), 42 coincidentes, 0 difieren**; no soportados restantes NO02/NO03/NO04. Sin operaciones ni tests nuevos (279 / 886).

# 9.80 Matriz de validación externa ampliada a 46 casos (rama `física`, 2026-12-11)

Cuatro casos oficiales adicionales desde las reevaluaciones EAFO 2025–2026 del repo:

| Caso | Fuente | Cantidad validada |
|---|---|---|
| V43 | UPC Reevaluación EAFO Julio 2025 P1 (material con pérdidas) | n_i = 0,8 |
| V44 | UPC Reevaluación EAFO Julio 2025 P3 (prisma triangular) | θ_Brewster interno = 30° |
| V45 | UPC Reevaluación EAFO Julio 2026 P1 (entorno acuático eps=64) | n_i = 0,28 |
| V46 | UPC Reevaluación EAFO Julio 2026 P2 (láser 620 nm) | AR = 4 |

Matriz resultante: **46 en alcance (40 oficiales, 2 analíticos, 4 experimentales), 46 coincidentes, 0 difieren**; no soportados restantes NO02/NO03/NO04. Sin operaciones ni tests nuevos (279 / 886).

# 9.81 Diagrama de circuito sencillo editable (rama `física`, 2026-12-11)

`LienzoCircuitoSimple` + pestaña «Circuito»: componentes (resistencia, fuente, condensador, bobina) suministrados en tabla Tipo/Valor/Etiqueta y dibujados en orden sobre el lazo rectangular, con símbolos vectoriales declarados (zigzag, placas larga/corta, doble placa y arcos). Validación en el widget (tipo conocido, valor finito); filas inválidas en la tabla se omiten del dibujo sin inventar valores. Es un esquema de dibujo: el análisis eléctrico detallado vive en CircuitsLab, citado como enlace documental sin acoplamiento de código en este corte. Sin operaciones nuevas (279). Verificado por render de los cuatro símbolos y edición completa desde el panel (preset fuente 9 V + resistencia de 100 Ω).

# 9.82 Diagrama de experimento y redes extendidas (rama `física`, 2026-12-11)

| Pieza | Entrega |
|---|---|
| `LienzoExperimento` + pestaña «Experimento» | Banco lineal editable (fuente, muestra, detector, lente, pantalla, sensor) con glifos vectoriales declarados sobre la línea del banco y lista sincronizada; preset láser→muestra→detector. Esquema de disposición, no modelo del montaje |
| Superceldas cristalinas | `LienzoRedCristalina.fijar_estructura(tipo, celdas=1..4)`: réplica N×N×N de la celda convencional sin duplicados en las fronteras, enlaces a vecinos más próximos y pintado reescalado al rango (spin «Celdas/eje» en la pestaña Cristal) |

Sin operaciones nuevas (279). Verificado: conteo independiente del conjunto FCC 2×2×2 por enumeración en el test, validación de tipos/índices en ambos widgets y edición completa desde el panel. Quedan de §9.15.3 los esquemas de circuitos con enlace efectivo a CircuitsLab, los esquemas de experimentos/instrumentos detallados y las redes más allá de 4×4×4.

# 9.83 Estados finales multicuerpo en el CM (rama `física`, 2026-12-11)

`colision_relativista_multicuerpo` (PHY-PAR-002) extiende la creación de §9.63 a N productos: masas y momentos en el centro de masas suministrados, con cierre obligatorio Σ**p***=0 y ΣE\*=√s (si no, `BAD_INPUT` declarado: no se inventa el reparto). Cada producto se transforma al laboratorio por el boost de Lorentz. Segundo camino: conservación de E/p totales en laboratorio e invariante s reconstruido. Registro: 280 operaciones. Las filas 9.12.4/9.12.5 quedan acotadas al reparto dinámico de momentos desde la interacción (aquí los momentos son datos de entrada). Bug cazado por la auditoría al implementar: E\* usaba p²c⁴ en vez de p²c² (corregido; la muestra de 3 protones a 120° con p\*=m_p·c cierra ΣE\*=3√2·m_p·c²).

# 9.84 Corrección de stop en Seidel (desplazamiento ε del rayo principal) (rama `física`, 2026-12-11)

`seidel_con_stop_desplazado` (PHY-OPT-001) ejecuta el mismo trazado paraxial que §9.70 pero con el rayo principal desplazado ȳ′=ȳ+ε·y, ū′=ū+ε·u (combinación lineal de dos rayos paraxiales, válida por linealidad), con ε —el desplazamiento relativo del stop— suministrado. Devuelve S_I/S_II/S_III/S_V recalculadas con el rayo desplazado y la Petzval (invariante). Segundo camino: el invariante de Lagrange del rayo desplazado se conserva (H′=H porque ε(y·u−y·u)=0). Verificado el límite ε=0 contra la S_V cruda de §9.71 en una superficie, y ε=0,5 contra el cálculo a mano de la superficie única. Registro: 281 operaciones. La fila 9.11.1 sigue Parcial acotada al cálculo de ε desde el sistema y al trazado completo con elementos reales.

# 9.85 ε del stop derivado de su posición (rama `física`, 2026-12-11)

`seidel_stop_desde_posicion` (PHY-OPT-001) cierra el cálculo de ε de §9.84: con el stop centrado en el eje tras `superficies_antes_del_stop` superficies a `distancia_stop_m`, traza primero el rayo principal original hasta el plano del stop y elige ε = −ȳ_stop/y_stop para que el rayo desplazado ȳ+εy cruce el eje exactamente en el stop; después recalcula las sumas con ese rayo. Segundo camino: la altura reconstruida del rayo desplazado en el plano del stop es cero y su invariante de Lagrange se conserva. Verificado por coherencia cruzada con `seidel_con_stop_desplazado` (misma S_V para el mismo ε) y por el límite ε=0 cuando el rayo principal ya cruza el eje en el stop (reproduce la S_V cruda de §9.71). Registro: 282 operaciones. La fila 9.11.1 sigue Parcial acotada al trazado completo con elementos reales y stop físico.

# 9.86 Modelo continuo de la inversa (dinámica inversa analítica) (rama `física`, 2026-12-11)

`dinamica_inversa_analitica` (PHY-MEC-007) cierra el hueco 9.4.3 en su alcance declarado: desde coeficientes polinómicos suministrados de x(t) (orden creciente, ≥3), calcula v(t), a(t) y F(t)=m·a(t) analíticamente en el tiempo de evaluación. Segundo camino: segunda derivada numérica centrada con paso h=10⁻³·escala (declarado; exacta para grado ≤3 salvo cancelación, error O(h²·x⁗) acotado por la tolerancia 10⁻⁴ del sello — con h demasiado pequeño la cancelación catastrófica rompía el sello, cazado por la auditoría al implementar). Modelo declarado: solo polinomios. Registro: 283 operaciones; la fila 9.4.3 pasa a Cubierto (recuento: 26 Cubierto, 1 Cubierto-Parcial, 1 Parcial-Cubierto, 8 Parcial).

# 9.87 Diagrama de ciclo termodinámico p-V editable (rama `física`, 2026-12-11)

`LienzoCicloPV` + pestaña «Ciclo»: estados (etiqueta, p, V) suministrados en tabla editable se dibujan como polígono en el plano p-V con escalas lineales declaradas por los máximos; cada proceso entre estados consecutivos se clasifica desde los extremos (isobara si p cte, isócora si V cte, isoterma si pV cte, adiabática si p·V^γ cte con γ suministrado, en ese orden de chequeo) y se etiqueta en el segmento. El cierre del ciclo es opt-in por checkbox. Validación en el widget: ≥2 estados con p,V>0 finitos y γ≥1. Sin operaciones nuevas (279). Oráculos: triángulo isobara→isoterma→isócora clasificado segmento a segmento, adiabática exacta con p₂=p₁(V₁/V₂)^γ construida en el test, y preset del panel (1→2→3 cerrado).

# 9.88 Trazado óptico exacto con stop físico (rama `física`, 2026-12-11)

`trazado_optico_completo` (PHY-OPT-001) ejecuta el trazado meridional exacto (no paraxial) de los rayos marginal y principal desde un objeto puntual en el eje, a través de superficies esféricas suministradas (radios finitos o planos) con un stop físico centrado en el eje a posición y radio suministrados: intersección recta-esfera exacta y refracción de Snell vectorial por superficie, con la primera intersección positiva; la reflexión total interna se declara como error en vez de inventar la salida. Segundo camino: el trazado paraxial compañero conserva su invariante de Lagrange entrada-salida. Registro: 281 operaciones. La fila 9.11.1 sigue Parcial acotada a elementos reales completos (superficies no esféricas, tolerancias, cálculo de ε desde el sistema físico completo).

# 9.89 Momento angular orbital: L²/Lz y escalera L± (rama `física`, 2026-12-11)

`operadores_momento_angular` (PHY-QNT-001) implementa el formalismo de operadores para el momento angular orbital desde (l, m) suministrados: valores propios L²=ħ²l(l+1) y Lz=ħm, coeficientes de escalera ħ√(l(l+1)−m(m±1)) con los m resultantes, y los extremos correctos (L+|l,l⟩=0, |m|>l rechazado). Segundo camino algebraico independiente: L² reconstruido desde Lz² + ½(L+L− + L−L+) con los productos de coeficientes de subida/bajada, más la identidad coef_bajar² − coef_subir² = 2mħ². Registro: 285 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas y la degeneración.

# 9.90 Términos moleculares de orden superior y_e/H_e (rama `física`, 2026-12-11)

`niveles_moleculares_orden_superior` (PHY-ATM-002) extiende el modelo rotovibracional hasta los términos de segundo orden suministrados: anharmonicidad de segundo orden +h·ν_e·y_e(v+½)³ en la vibración y distorsión centrífuga de segundo orden −h·H_e[J(J+1)]³, sobre la base armónica/x_e/α_e/D_e de §9.64–§9.67 (truncamiento Dunham declarado). Segundo camino: ΔE como suma de los siete términos por separado (vibración armónica, x_e, y_e, rotación, acoplamiento, D_e y H_e). Registro: 286 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente y términos aún superiores. Oráculo: R(0) con ΔE/h = ν(1−2x_e+3,25y_e)+2B−3α−4D−8H derivado a mano en el test.

# 9.91 Rotor rígido y partícula en caja 3D (formalismo cuántico general) (rama `física`, 2026-12-11)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `rotor_rigido_energetico` | PHY-QNT-001 | E_l=ħ²l(l+1)/(2I) y degeneración 2l+1 desde I y l suministrados. Segundo camino: enumeración explícita de los m=−l..l e identidad de espaciado E_l−E_{l−1}=ħ²l/I |
| `particula_caja_3d` | PHY-QNT-001 | E=(π²ħ²/2m)Σn_i²/L_i² con (nx,ny,nz) suministrados; degeneración por enumeración acotada declarada de ternas con la misma energía. Segundo camino: E desde Σp_i²/2m con p_i=πħn_i/L_i |

Registro: 281 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas y la degeneración completa (aquí la degeneración se enumera con cota declarada, no se demuestra en general). Oráculos: l=1 con E=ħ²/I y degeneración 3; en cubo, (2,1,1) degenera 3 por permutación y E(211)/E(111)=2 exacto.

# 9.92 Valores esperados hidrogenoides (rama `física`, 2026-12-11)

`esperanzas_hidrogenoides` (PHY-QNT-001) calcula ⟨1/r⟩, ⟨r⟩, ⟨1/r²⟩ y ⟨T⟩ para autoestados (Z, n, l) suministrados, con a₀ derivado de las constantes catalogadas (α desde `ke_coulomb`, a₀=ħ/(m_e·c·α)) y E_n desde la Rydberg con h (no ħ: un factor 2π cazado por el test-oráculo al implementar). Segundo camino: la relación de Kramers con s=0, (1/n²)−(a₀/Z)⟨1/r⟩=0, y el teorema del virial ⟨T⟩=−E_n. Registro: 289 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas y la degeneración completa.

# 9.93 Suite completa del repositorio: timeout sin completar (rama `física`, 2026-12-13)

Intento de suite completa del repositorio con `pytest tests -q`, excluyendo únicamente `tests/test_circuits_ci5_variantes_ngspice.py` (en el primer intento sin exclusión crasheó en colección con `OSError: [WinError 6]` del subproceso ngspice en este entorno). Resultado real: **timeout de 7200 s sin completar**; el log (`fullrepo_suite.log`, 12314 bytes) llega al **15 %** de progreso, con al menos dos `F` visibles en la salida de progreso (13 % y 14 %) y sin resumen final que permita enumerar fallos. Tras el timeout no quedó ningún proceso pytest huérfano. Esto **no** es un resultado de la suite completa: ni pass ni fail global, y no se afirma cobertura del repositorio. Durante la ejecución se actualizaron solo documentos de física a petición expresa (el código no cambió; `git diff` de la sesión: únicamente `docs/labs/PHYSICS_LAB.md` y `docs/specs/FISICA-DATOS-OBLIGATORIOS.md`), limitación declarada de esta medición.

Re-auditoría documental asociada (2026-12-13): registro **289 operaciones** y auditoría **289/289**; inventario sin operaciones ausentes; matriz recomputada **26 Cubierto, 1 Cubierto-Parcial, 1 Parcial-Cubierto, 8 Parcial de 36 filas**; validación externa **46 casos**. Correcciones aplicadas solo a afirmaciones de estado actual en `PHYSICS_LAB.md` (261→289, oleadas §9.46–§9.92, filas de materiales, cuántica y experimentación) y a la cabecera de `FISICA-DATOS-OBLIGATORIOS.md` (nueva §6); las fotografías históricas fechadas (§9.91, §5/D1–D7) no se reescriben. Sin CI.

# 9.94 Pozo finito 1D y oscilador 3D isótropo (rama `física`, 2026-12-13)

| Operación | PHY | Contenido y segundo camino |
|---|---|---|
| `pozo_finito_1d_enlazados` | PHY-QNT-001 | Estados ligados del pozo simétrico (−a,a) de profundidad V0 suministrada, por bisección sobre ξ·tan(ξ−sπ/2)=η con ξ²+η²=R². Segundo camino: E desde k interior y desde κ exterior, y conteo por umbrales sπ/2<R frente a ⌊2R/π⌋+1 |
| `oscilador_3d_isotropo` | PHY-QNT-001 | E=ħω(2n_r+l+3/2) y ⟨r²⟩=(ħ/mω)(N+3/2) desde ω y m suministrados. Segundo camino: enumeración de (n_r,l,m) con 2n_r+l=N (degeneración total (N+1)(N+2)/2 y 2l+1 a l fijo), ⟨r²⟩ cartesiano y espaciado ħω |

Registro: 291 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas y la degeneración completa demostrada en general. Oráculos: ecuaciones par e impar del pozo comprobadas sobre los ξ,η devueltos, conteo de 3 estados ligados para R≈3,62 y límite de pozo profundo (R=40) frente al pozo infinito desde abajo; oscilador con N=3, E=9ħω/2, degeneración 10 y ⟨r²⟩=9b²/2. Un error de signo en el segundo camino del oscilador (N−½ por N+½ para el nivel anterior) fue cazado por la auditoría al implementar (291/290 con discrepancia) y corregido antes de verificar (291/291).

# 9.95 Acoplamiento de momento angular sin interacción (rama `física`, 2026-12-13)

`acoplamiento_momento_angular` (PHY-QNT-001) da, para j1 y j2 enteros o semienteros suministrados, los valores permitidos del momento angular total J=|j1−j2|..j1+j2 a paso 1 y sus dimensiones 2J+1. Sin interacción suministrada no hay energías: la operación declara expresamente ese límite. Segundo camino: la identidad Σ_J(2J+1)=(2j1+1)(2j2+1) enumerada frente al producto, más el conteo min(j1,j2)+1 de valores. Registro: 292 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas, la degeneración completa demostrada en general y los desdoblamientos con interacción. Oráculos: ½⊗½ con J=0,1 y dimensiones 1+3=4; 1⊗1 con J=0,1,2 y 1+3+5=9; 3/2⊗1 con J=½,3/2,5/2 y 2+4+6=12; rechazo de j=0,3.

# 9.96 Esquemas E/M: condensador, conductor, espira, solenoide y fuente (rama `física`, 2026-12-13)

Pestaña «Esquemas E/M» con `LienzoEsquemasEM` (§9.15.3): dibujo vectorial seleccionable de cinco esquemas de campo —condensador plano con dieléctrico suministrado (cargas, flechas de E, εr y d), conductor recto con corriente (líneas circulares de B y distancia r), espira (B en el centro), solenoide largo (B interior ideal con n e I) y fuente de fem (símbolo de placas)—; los parámetros se editan en la propia pestaña y el lienzo valida tipo, claves permitidas, finitud, positividad y εr≥1 con `ValueError`. Las magnitudes etiquetadas se calculan de los parámetros (E=V/d y D=ε0εrE en el condensador; B=μ0I/2πr en el conductor; B=μ0I/2R en el centro de la espira; B=μ0nI en el solenoide ideal; fem en la fuente), con longitudes del dibujo declaradas no a escala. Es complementario de `LienzoCircuitoSimple` (símbolos de circuito, cuyo cálculo detallado vive en CircuitsLab sin acoplamiento de código) y de `LienzoSeccionCapas` (estratos genéricos). Sin operaciones nuevas (292); la matriz de huecos no tiene fila §9.15 y ningún veredicto cambia en este bloque. El conteo histórico «21 operaciones con gráfica» de la fila Visualización no se ha recontado en este bloque y se mantiene sin verificar. Oráculos: las cinco magnitudes con μ0=4π×10⁻⁷ y ε0 CODATA literales en el test, los rechazos de validación, render por `grab()` y preset del panel (condensador) con edición a solenoide/conductor.

# 9.97 Volumen de control y balance (rama `física`, 2026-12-13)

Pestaña «Volumen de control» con `LienzoVolumenControl` (§9.15.3, diagramas de proceso y balances): los flujos de entrada/salida se editan en tabla (tipo, etiqueta y valor en W) y Q̇/Ẇ en spins, con la convención de signos declarada en el dibujo —Q̇>0 entra en el volumen de control, Ẇ>0 sale (trabajo realizado por el sistema), flujos ≥0 con su sentido en la etiqueta— y el balance etiquetado **dE/dt = Σentradas − Σsalidas + Q̇ − Ẇ**, con «estacionario» cuando el balance es cero. El lienzo valida etiquetas no vacías, finitud, positividad de flujos, Q̇/Ẇ finitos y al menos un flujo, con `ValueError`. Complementa a `LienzoCicloPV` (procesos p-V entre estados) sin duplicarlo: aquí el balance es la magnitud calculada y dibujada. Sin operaciones nuevas (292); la matriz de huecos no tiene fila §9.15 y ningún veredicto cambia en este bloque. Oráculos: balance del preset 5000−3000−500−1000=500 W y estacionario exacto 4000−3000+0−1000=0, rechazos de validación, render por `grab()` y edición del panel (Q̇, alta y baja de flujos).

# 9.98 Instrumentos detallados: multímetro, osciloscopio y termopar (rama `física`, 2026-12-13)

Pestaña «Instrumentos» con `LienzoInstrumentos` (§9.15.3, esquemas de instrumentos, sensores y conexiones): frentes de equipo vectoriales con pantalla/lectura, mando selector, terminales y sondas —multímetro en modo V/A/Ω (lectura=V, I o V/I suministrados), osciloscopio senoidal (dibujo con tiempo autoescalado declarado: 2 periodos en pantalla; pico, pico-pico, rms=A/√2, periodo=1/f y offset) y termopar (uniones de medida/referencia con V=S·(Tm−Tr) y S suministrado)—; los parámetros se editan en la pestaña y el lienzo valida tipo, modo, claves permitidas y finitud/positividad por parámetro, con `ValueError`. Es complementario de `LienzoExperimento` (disposición genérica de banco, sin modelo del montaje) y no lo sustituye. Sin operaciones nuevas (292); la matriz de huecos no tiene fila §9.15 y ningún veredicto cambia en este bloque. Oráculos: lecturas V/A/Ω del preset (12 V, 2 A, 6 Ω), senoide (pico 3 V, pico-pico 6 V, rms 3/√2 V, periodo 10⁻³ s) y termopar (salto 75 K → 3075 µV con S=41 µV/K), rechazos de validación, render por `grab()` y edición del panel (modo, instrumento y amplitud).

# 9.99 Enlace efectivo PhysicsLab→CircuitsLab: exportación SPICE del esquema en lazo (rama `física`, 2026-12-13)

La pestaña «Circuito» enlaza efectivamente con CircuitsLab: `circuito_a_netlist_spice(componentes)` en `ui/physics_lab.py` convierte los componentes del esquema sencillo en lazo (tipo, etiqueta, valor) a un netlist SPICE —referencias saneadas a letra+dígitos y únicas, serie en el orden de la tabla con nodos n1, n2… y la masa `0` en el cierre del anillo— y los botones «Exportar a CircuitsLab (.cir)» / «Copiar netlist SPICE» guardan el fichero o dejan el texto en el portapapeles para el diálogo Importar SPICE de CircuitsLab, con el estado del enlace etiquetado en el panel. Convenciones declaradas en la cabecera del netlist: valores en SI según el tipo (resistencia Ω, fuente V DC, condensador F, bobina H) y topología de un único lazo serie (sin ramas en paralelo, como el dibujo de partida); se exigen al menos 2 componentes. Sin operaciones nuevas (292); la matriz de huecos no tiene fila §9.15 y ningún veredicto cambia en este bloque. Oráculo: el test alimenta el netlist generado al parser real de CircuitsLab (`parse_spice` de `domain/circuits/circuits/spice.py`) y exige cero líneas ignoradas y cero avisos, con referencias, tipos y pines del anillo esperados (V1/R1/C1 sobre {0,n1}, {n1,n2}, {n2,0}), además de los botones del panel con diálogo de guardado simulado y portapapeles.

# 9.100 Trazado óptico exacto con superficies cónicas (rama `física`, 2026-12-13)

`trazado_optico_conico` (PHY-OPT-001) extiende el trazado exacto meridional con stop físico (§9.88) a dioptrios cónicos: misma interfaz y convenciones (`radios_m` con signo e infinitos para planos, `indices_antes/despues`, `espesores_siguientes_m`, `distancia_objeto_m`, `posicion_stop_m`, `radio_stop_m`) más `constantes_conicas_k` por superficie. Cada superficie es la cuádrica sagital Y²−2Rζ+(1+k)ζ²=0 (ζ=z−z_vértice): k=0 esfera, k=−1 paraboloide, k<−1 hiperboloide, −1<k<0 elipsoide; los planos ignoran su k. La intersección rayo-cuádrica es cuadrática exacta (primera raíz positiva) y la normal sale del gradiente para la misma Snell vectorial del trazado esférico. Segundo camino: el compañero paraxial (la cónica coincide paraxialmente con la esfera) y, como oráculo cruzado en el test, el límite k=0 reproduce las tres alturas de `trazado_optico_completo` a rel=10⁻⁹ en un sistema de dos superficies. Registro: 293 operaciones. La fila 9.11.1 sigue Parcial acotada a tolerancias (descentrados, errores de radio/constante) y al cálculo de ε desde el sistema físico completo. Oráculos: efecto asférico medible en paraboloides a stop dado y coincidencia paraxial con la esfera (rel=10⁻³) a stop diminuto, además del rechazo de una lista k incompleta.

# 9.101 Sensibilidad a tolerancias del trazado exacto (rama `física`, 2026-12-13)

`sensibilidad_tolerancias_optica` (PHY-OPT-001) cuantifica el efecto de tolerancias de una superficie sobre el trazado exacto cónico (§9.100): misma entrada que `trazado_optico_conico` más `superficie_afectada_j` (no plana), `paso_descentrado_m` y `paso_radio_m` no nulos suministrados como pasos de diferencias finitas. Traza el nominal y cuatro realizaciones ± (cuádrica descentrada en Y, radio ± paso con guarda de signo) y devuelve las alturas nominales, los Δ a un paso y las derivadas centradas de la altura marginal (primera superficie y salida) y principal (salida) frente a descentrado y a error de radio. Segundo camino: el acuerdo entre la derivada centrada y la unilateral dentro de la tolerancia de truncamiento declarada en el sello; oráculos en el test: la nominal contra `trazado_optico_conico` (rel=10⁻⁹), la derivada en radio por diferencias centradas cruzadas con esa operación (rel=10⁻⁶) y la de descentrado en la primera superficie contra la cuadrática implícita del paraboloide resuelta en el propio test. Alcance declarado: una superficie, sin correlaciones ni presupuesto estadístico. Registro: 281 operaciones. La fila 9.11.1 sigue Parcial acotada a tolerancias completas (error de constante cónica, varias superficies a la vez, presupuesto estadístico) y al cálculo de ε desde el sistema físico completo.

# 9.102 Presupuesto RSS de tolerancias multi-superficie (rama `física`, 2026-12-13)

`presupuesto_tolerancias_optica` (PHY-OPT-001) combina las tolerancias de todas las superficies en un presupuesto RSS sobre el trazado exacto cónico (§9.100–§9.101): entrada base cónica más los pasos FD `paso_descentrado_m`, `paso_radio_m` y `paso_constante_conica` (no nulos) y las sigmas por superficie `sigmas_descentrado_m`, `sigmas_radio_m` y `sigmas_constante_conica` (finitas, ≥0, alguna >0; nulas en superficies planas, donde esos parámetros no tienen efecto). Para cada superficie y parámetro con σ>0 calcula la derivada centrada de las alturas marginal (primera y salida) y principal (salida) y combina σ_h²=Σ_j(∂h/∂p_j·σ_j)² **bajo independencia declarada**, devolviendo las σ totales, los componentes por parámetro a la salida, la superficie dominante y su fracción de varianza. Segundo camino: la identidad de descomposición de varianzas por parámetro en el sello; oráculos en el test: una sola superficie en radio y en k contra diferencias centradas cruzadas sobre `trazado_optico_conico`, y el RSS multi-superficie en descentrado contra las derivadas de `sensibilidad_tolerancias_optica` superficie a superficie. Registro: 295 operaciones. La fila 9.11.1 sigue Parcial acotada al presupuesto correlacionado (covarianzas entre superficies) y al cálculo de ε desde el sistema físico completo.

# 9.103 Presupuesto correlacionado de tolerancias (rama `física`, 2026-12-13)

`presupuesto_tolerancias_correlacionado` (PHY-OPT-001) extiende el presupuesto RSS (§9.102) a tolerancias **correlacionadas**: misma entrada base cónica y pasos FD, pero las tolerancias se suministran como `matriz_covarianza` plana en el orden declarado (descentrados de todas las superficies, radios, constantes cónicas; las diagonales son las varianzas). La operación exige simetría, semidefinitud positiva verificada por pivotes LDL (con la regla necesaria de que una diagonal nula anula su fila/columna completa), covarianza nula en los parámetros de superficies planas y presupuesto no nulo; la varianza de cada altura es σ²=ΣᵢⱼJᵢJⱼCovᵢⱼ con J de diferencias centradas del trazado exacto, y devuelve además la σ independiente (solo diagonal) y su ratio. Segundo camino: la descomposición var_correlada=var_independiente+término cruzado reconstruida en el sello; oráculos en el test: con covarianza diagonal reproduce el RSS de §9.102, con ρ=0,5 entre descentrados de ambas superficies reproduce la varianza calculada desde las derivadas de `sensibilidad_tolerancias_optica`, y con ρ=−1 y σ proporcionales cancela (σ≤10⁻³·σ_independiente). Registro: 296 operaciones. La fila 9.11.1 sigue Parcial acotada al cálculo de ε del stop desde el sistema óptico completo (trazado exacto).

# 9.104 ε del stop desde el sistema completo con trazado exacto (rama `física`, 2026-12-13)

`epsilon_stop_trazado_exacto` (PHY-OPT-001) calcula ε del stop sin aproximación paraxial, cerrando el último punto nominal de la fila 9.11.1: mismas condiciones iniciales de rayos que `seidel_stop_desde_posicion` (altura/ángulo marginal y principal en el plano del primer vértice), sistema cónico completo (§9.100) y `posicion_stop_m` absoluta desde el primer vértice. Traza exacta marginal y principal por segmentos y evalúa ambas alturas en el plano del stop sobre su polilínea (prolongación final incluida si el plano queda tras la última superficie); ε=−y_principal(z_stop)/y_marginal(z_stop) con la convención de `seidel_con_stop_desplazado` (el principal desplazado cruza el eje en el stop en el límite paraxial). Devuelve además el ε y las alturas paraxiales compañeros. Segundo camino: las alturas en el stop reconstruidas por interpolación sobre los puntos de intersección almacenados frente a la evaluación directa origen+dirección por segmento. Dos defectos numéricos cazados por el test al implementar y corregidos antes de verificar: la raíz pequeña de la cuadrática del paraboloide (a=dy²→0) exigió la fórmula estable q=−½(b+sign(b)√Δ), y el rayo principal axial parte del propio vértice (t=0) y debe aceptarse. Registro: 297 operaciones. La fila 9.11.1 sigue Parcial acotada a asféricas polinómicas de orden superior, rayos skew fuera del plano meridional y catálogos reales de vidrios con fuente. Oráculos: resolución implícita independiente del paraboloide único (rel=10⁻⁹ en alturas y en ε), límite paraxial contra el compañero y contra `seidel_stop_desde_posicion` (rel=10⁻⁴ a condiciones iniciales diminutas), ε=0 con principal axial y rechazo de stop negativo.

# 9.105 Trazado asférico polinómico (rama `física`, 2026-12-13)

`trazado_optico_asferico` (PHY-OPT-001) extiende el trazado cónico (§9.100) a asféricas polinómicas: misma interfaz, convenciones y stop físico, más `coeficientes_asfericos_m` por superficie —listas [a4, a6, …] suministradas (1/m³, 1/m⁵, …) que se suman a la sagita cónica, con término cónico nulo en planos—. La intersección se resuelve por Newton sobre g(t)=ζ(t)−sag(Y(t)) partiendo de la intersección exacta con la cuádrica base (a=0), con amortiguación ante el dominio de la raíz cónica; si la base no es alcanzada o Newton no converge se declara error en vez de inventar una intersección. La normal usa la derivada de la sagita (implícita en la parte cónica, directa en el polinomio) y la refracción es la misma Snell vectorial. Segundo camino: el compañero paraxial (los términos asféricos son de orden superior) y, como oráculo cruzado, con coeficientes cero reproduce `trazado_optico_conico`. Registro: 298 operaciones. La fila 9.11.1 sigue Parcial acotada a rayos skew fuera del plano meridional y catálogos reales de vidrios con fuente. Oráculos: coeficientes cero contra la operación cónica (rel=10⁻⁹ en alturas), altura asférica de la primera superficie contra una bisección implícita independiente en el test (rel=10⁻⁹, con efecto >10⁻⁷ m frente a la cuádrica) y coincidencia paraxial (rel=10⁻³) a stop diminuto.

# 9.106 Trazado skew 3D y corrección del origen del rayo principal (rama `física`, 2026-12-13)

`trazado_optico_skew_3d` (PHY-OPT-001) generaliza el trazado cónico exacto a rayos skew: superficies de revolución cónicas centradas (sin descentrados en esta operación), objeto puntual en `(desplazamiento_objeto_x_m, desplazamiento_objeto_y_m, −distancia_objeto_m)`, stop circular centrado de `radio_stop_m` en `posicion_stop_m` y punto de borde marginal con azimut `angulo_marginal_stop_rad` suministrado (fuera del meridiano del objeto cuando el azimut no coincide con su dirección). Intersección exacta rayo-cuádrica 3D con raíces estables, normal del gradiente 3D y Snell vectorial; devuelve alturas radiales y coordenadas (x,y) de salida de ambos rayos. Segundo camino: el residuo n1·sin(i)−n2·sin(t) recalculado por productos vectoriales en cada refracción; oráculos en el test: reducción meridional a `trazado_optico_conico` (rel=10⁻⁹) con objeto en el eje y azimut π/2, simetría rotacional exacta (rotar objeto y borde conserva las alturas radiales y rota las coordenadas de salida) y skew genuino con y_marginal de salida ≠0.

**Corrección asociada (defecto cazado por el oráculo de reducción):** en `trazado_optico_completo`, `trazado_optico_conico`, `trazado_optico_asferico`, `sensibilidad_tolerancias_optica` y ambos presupuestos de tolerancias, el bucle de trazado reiniciaba **ambos** rayos en cada superficie desde el punto de intersección *marginal* (`oz, oy = pm`), así que la altura del rayo principal desde la segunda superficie era incorrecta (p. ej. 0,02516 m en vez de 0 para un principal axial en el sistema de dos superficies del test). Corregido a orígenes separados por rayo en las seis operaciones: sin efecto en sistemas de una superficie; las comparaciones cruzadas previas entre operaciones igualmente afectadas no lo detectaban. Registro: 299 operaciones. La fila 9.11.1 sigue Parcial acotada a catálogos reales de vidrios con fuente (dispersión incluida).

# 9.107 Colisión relativista elástica dinámica (rama `física`, 2026-12-13)

`colision_relativista_dinamica` (PHY-PAR-001) cierra el reparto dinámico elástico de las filas 9.12.4/9.12.5: con las mismas convenciones que sus hermanas (blanco en reposo en el laboratorio, proyectil +x con `energia_proyectil_total_J`, masas en kg y energías en J), el estado final ya no se suministra —la interacción se declara por el `angulo_cm_rad` de scattering del proyectil en el centro de masas, con plano de scattering x-z declarado (azimut 0)—. En el CM, E1* y p* salen del invariante s como en `colision_relativista_creacion`; el reparto final en laboratorio (momentos x/z y energías de ambos cuerpos) se obtiene rotando p1* al ángulo suministrado (p2* espalda con espalda, choque elástico: mismas masas y energías CM) y aplicando el boost de Lorentz a lo largo de x. Segundo camino: conservación de E/p totales en laboratorio y reconstrucción de s desde el estado final. Registro: 300 operaciones. Las filas 9.12.4/9.12.5 siguen Parciales acotadas al reparto inelástico general desde una interacción dinámica concreta. Oráculos: backscatter CM con masas iguales (el proyectil se para dentro de 10⁻⁶·p_a por cancelación flotante y el blanco se queda con E/p iniciales), ángulo cero = estado inicial, blanco doble de pesado con θ=π/2 (conservación, s invariante y ángulo CM reconstruidos desde la salida mediante el boost inverso del test) y rechazos de θ∉[0,π] y E<mc². Nota de implementación: la muestra inicial quedó bajo mc² por una escala GeV errónea (10⁻¹⁹ en vez de 10⁻¹⁰ J/GeV) y la cazó la auditoría antes de verificar.

# 9.108 Colisión relativista inelástica dinámica de dos cuerpos (rama `física`, 2026-12-13)

`colision_relativista_dinamica_inelastica` (PHY-PAR-002) generaliza el reparto dinámico elástico (§9.107) a productos de masas suministradas m1/m2 —creación o aniquilación de masa en el canal de dos cuerpos—: mismas convenciones (blanco en reposo, proyectil +x, plano de scattering x-z declarado con `angulo_cm_rad` del producto 1 en el CM), con E1* y p* desde el invariante s y umbral obligatorio √s≥(m1+m2)c²; el reparto en laboratorio sale por el boost a lo largo de x. Segundo camino: conservación de E/p totales y reconstrucción de s desde el estado final en laboratorio. Contraoráculos cruzados en el test: con m1/m2 iguales a las iniciales reproduce `colision_relativista_dinamica` (rel=10⁻⁹ en energías y momentos) y, hacia adelante (θ*=0), las energías de laboratorio de `colision_relativista_creacion` (rel=10⁻¹²), además de conservación/s en un canal p+2p y rechazos de ángulo>π y canal bajo umbral. Registro: 301 operaciones. Las filas 9.12.4/9.12.5 siguen Parciales acotadas al reparto dinámico general de N cuerpos desde una interacción concreta.

# 9.109 Sistema cuántico de dos estados (rama `física`, 2026-12-13)

`sistema_dos_estados_cuantico` (PHY-QNT-001) implementa el formalismo general de un sistema de dos niveles desde parámetros suministrados: Hamiltoniano real simétrico 2×2 (`h11_J`, `h22_J`, `h12_J`) y estado inicial real normalizado (`amplitud1_inicial`, `amplitud2_inicial`, con |c1|²+|c2|²=1 validado) en la misma base, a un `tiempo_s` ≥0. Con media=(h11+h22)/2, δ=(h11−h22)/2 y R=√(δ²+h12²), los autovalores son media±R y la evolución exacta usa la serie espectral c(t)=exp(−i·media·t/ħ)[cos(Rt/ħ)I−i·sin(Rt/ħ)M/R]c(0) con M=H−media·I (que cumple M²=R²I); si R=0 (H ∝ I) solo cambia la fase global. Devuelve autovalores, ángulo de mezcla, frecuencia de Rabi ΔE/ħ, amplitudes complejas en t y probabilidades |c_i(t)|². Segundo camino: la energía esperada ⟨H⟩ calculada desde las amplitudes en t coincide con la de t=0 (evolución unitaria) y los autovalores satisfacen traza y determinante. Registro: 302 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo general de otros sistemas (p. ej. tres niveles y redes) y a la degeneración completa demostrada en general. Oráculos: autovalores contra la cuadrática escrita en el test, amplitudes contra la serie de Taylor de exp(−iHt/ħ) en complejo (rel=10⁻⁹, camino numérico independiente), caso diagonal con probabilidades constantes, transferencia Rabi completa en el caso degenerado y rechazos de normalización y tiempo negativo.

# 9.110 Cascada de decaimientos a tres cuerpos (rama `física`, 2026-12-13)

`decaimiento_cascada_tres_cuerpos` (PHY-PAR-002) implementa el reparto dinámico de N=3 cuerpos como cadena de vértices de dos cuerpos: un padre de masa y momento de laboratorio suministrados decae P→p1+X y el intermedio X→p2+p3, con ángulos polar/azimut suministrados en el reposo de cada madre. Los frames son deterministas y declarados: eje z a lo largo del momento de laboratorio de la madre (eje z cartesiano si es nulo), eje x la componente del eje cartesiano menos alineado con z, e_y=e_z×e_x. Cada vértice es un decaimiento de dos cuerpos (E*/p* desde la masa invariante de la madre, umbral obligatorio por vértice) seguido del boost al laboratorio; el segundo vértice consume el 4-momento de laboratorio de X del primero, así que el reparto final de los tres productos se calcula desde la interacción declarada por los cuatro ángulos. Devuelve momentos y energías de laboratorio de los tres productos y del intermedio X. Segundo camino: conservación de E/p totales frente al padre e invariantes (p1+X)=(Mc²)² y (p2+p3)=(m_Xc²)² reconstruidos desde las salidas. Registro: 303 operaciones. Las filas 9.12.4/9.12.5 siguen Parciales acotadas al reparto dinámico general de N cuerpos arbitrario (más allá de cascadas de dos cuerpos encadenadas). Oráculos: conservación e invariantes de pares desde las salidas con padre en movimiento, ángulo/azimut del primer vértice reconstruidos con el boost inverso escrito en el test (frame x_lab: e_z=x, e_x=y, e_y=z), padre en reposo contra el p* escalar independiente del primer vértice y rechazos de umbral del segundo vértice y de ángulo fuera de [0,π].

# 9.111 Sistema cuántico de tres niveles (rama `física`, 2026-12-13)

`sistema_tres_niveles_cuantico` (PHY-QNT-001) extiende el sistema de dos estados (§9.109) a tres niveles desde parámetros suministrados: Hamiltoniano real simétrico 3×3 (`h11_J`, `h22_J`, `h33_J`, `h12_J`, `h13_J`, `h23_J`) y estado inicial real normalizado (`amplitud1/2/3_inicial`, con suma de cuadrados =1 validada) a un `tiempo_s` ≥0. Los autovalores/autovectores se calculan por rotaciones de Jacobi cíclicas (barridos sobre los pares (1,2), (1,3), (2,3) hasta que la norma fuera de la diagonal es ≤10⁻¹⁵ de la escala del Hamiltoniano; error declarado si no convergen), ordenados ascendentemente, y la evolución exacta es la descomposición espectral c(t)=V·exp(−iEt/ħ)·Vᵀc(0), válida también con degeneración (cualquier base ortonormal del autoespacio da el mismo proyector espectral). Devuelve autovalores ordenados, amplitudes complejas en t, probabilidades y energía esperada. Segundo camino: traza y determinante de los autovalores frente al Hamiltoniano, norma conservada y energía esperada conservada entre 0 y t en el sello. Registro: 304 operaciones. La fila 9.12.1 sigue Parcial acotada al formalismo de redes (N>3) y a la degeneración completa demostrada en general. Oráculos: invariantes traza/determinante de los autovalores devueltos, amplitudes contra la serie de Taylor de exp(−iHt/ħ) 3×3 en complejo escrita en el test (rel=10⁻⁹, camino numérico independiente), caso diagonal con autovalores y probabilidades exactos, y rechazos de normalización y tiempo negativo.

# 9.112 Sistema cuántico de N niveles (rama `física`, 2026-12-13)

`sistema_n_niveles_cuantico` (PHY-QNT-001) generaliza los sistemas de dos (§9.109) y tres (§9.111) estados a N arbitrario desde parámetros suministrados: Hamiltoniano real simétrico NxN como lista de listas `hamiltoniano_J` (anchura libre ≥2, simetría validada) y estado inicial real normalizado `amplitudes_iniciales` de longitud N a un `tiempo_s` ≥0. Los autovalores/autovectores se calculan por rotaciones de Jacobi cíclicas generalizadas (barridos sobre todos los pares hasta norma fuera de la diagonal ≤10⁻¹⁵ de la escala; error declarado si no converge), ordenados ascendentemente, y la evolución exacta es la descomposición espectral c(t)=V·exp(−iEt/ħ)·Vᵀc(0), válida también con degeneración por proyectores espectrales. Devuelve autovalores ordenados, amplitudes complejas y probabilidades por nivel, energía esperada y número de niveles. Segundo camino: traza y determinante (vía LU) de los autovalores frente al Hamiltoniano, norma conservada y energía esperada conservada en el sello. Registro: 305 operaciones. La fila 9.12.1 sigue Parcial acotada a la degeneración completa demostrada en general (las operaciones la enumeran y la tratan caso a caso, sin demostración general). Oráculos: reducciones N=2 y N=3 contra las operaciones dedicadas (autovalores y probabilidades), N=4 contra la serie de Taylor de exp(−iHt/ħ) 4×4 escrita en el test (rel=10⁻⁹) con invariantes traza, y rechazos de Hamiltoniano asimétrico, no cuadrado, amplitudes de longitud incorrecta y tiempo negativo.

# 9.113 Términos moleculares de tercer orden z_e/L_e (rama `física`, 2026-12-13)

`niveles_moleculares_tercer_orden` (PHY-ATM-002) extiende el Dunham de segundo orden (§9.90) con los términos de tercer orden suministrados, con la misma convención declarada de aquél: E(v,J) = h·νe[(v+½)(1−x_e(v+½)) + y_e(v+½)³ + z_e(v+½)⁴] + h·B_e·J(J+1) − h·α_e(v+½)J(J+1) − h·D_e[J(J+1)]² − h·H_e[J(J+1)]³ − h·L_e[J(J+1)]⁴, con `constante_z_e` (adimensional) y `constante_L_e_Hz` suministrados y Dunham truncado en tercer orden declarado. Segundo camino: ΔE como suma de los nueve términos por separado. Registro: 306 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente y términos cuárticos. Oráculos: R(0) derivado a mano (ΔE/h = νe(1−2x_e+3,25y_e+5z_e)+2B−3α−4D−8H−16L), términos z_e/L_e aislados, reducción a la operación de segundo orden con z_e=L_e=0 (rel=10⁻¹²) y rechazo de z_e no finito.

# 9.114 Términos moleculares de cuarto orden f_e/M_e (rama `física`, 2026-12-13)

`niveles_moleculares_cuarto_orden` (PHY-ATM-002) extiende el Dunham de tercer orden (§9.113) con los términos de cuarto orden suministrados, con la misma convención declarada: E(v,J) suma además +h·νe·f_e(v+½)⁵ (vibracional) y −h·M_e[J(J+1)]⁵ (rotacional), con `constante_f_e` (adimensional) y `constante_M_e_Hz` suministrados y Dunham truncado en cuarto orden declarado. Segundo camino: ΔE como suma de los once términos por separado. Registro: 307 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente en el repo y términos quínticos. Oráculos: R(0) derivado a mano (ΔE/h con +7,5625·f_e y −32·M_e sobre la fórmula de tercer orden), términos f_e/M_e aislados, reducción a la operación de tercer orden con f_e=M_e=0 (rel=10⁻¹²) y rechazo de f_e no finito.

# 9.115 Términos moleculares de quinto orden g_e/N_e (rama `física`, 2026-12-13)

`niveles_moleculares_quinto_orden` (PHY-ATM-002) extiende el Dunham de cuarto orden (§9.114) con los términos de quinto orden suministrados, con la misma convención declarada: E(v,J) suma además +h·νe·g_e(v+½)⁶ (vibracional) y −h·N_e[J(J+1)]⁶ (rotacional), con `constante_g_e` (adimensional) y `constante_N_e_Hz` suministrados y Dunham truncado en quinto orden declarado. Segundo camino: ΔE como suma de los trece términos por separado. Registro: 308 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente en el repo y términos séxticos. Oráculos: R(0) derivado a mano (ΔE/h con +11,375·g_e y −64·N_e sobre la fórmula de cuarto orden), términos g_e/N_e aislados, reducción a la operación de cuarto orden con g_e=N_e=0 (rel=10⁻¹²) y rechazo de g_e no finito.

# 9.116 Términos moleculares de sexto orden h_e/O_e (rama `física`, 2026-12-13)

`niveles_moleculares_sexto_orden` (PHY-ATM-002) extiende el Dunham de quinto orden (§9.115) con los términos de sexto orden suministrados, con la misma convención declarada: E(v,J) suma además +h·νe·h_e(v+½)⁷ (vibracional, `constante_h_e_vib` adimensional para distinguirla de la constante rotacional H_e) y −h·O_e[J(J+1)]⁷ (rotacional, `constante_O_e_Hz`), con Dunham truncado en sexto orden declarado. Segundo camino: ΔE como suma de los quince términos por separado. Registro: 309 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a datos espectroscópicos con fuente en el repo y términos séptimos. Oráculos: R(0) derivado a mano (ΔE/h con +17,078125·h_e y −128·O_e sobre la fórmula de quinto orden), términos h_e/O_e aislados, reducción a la operación de quinto orden con h_e=O_e=0 (rel=10⁻¹²) y rechazo de h_e no finito.

# 9.174 Limpieza Dunham: retirada de términos de orden >=7 (rama `física`, 2026-12-13)

A petición expresa, se retiran las 57 operaciones `niveles_moleculares_*` de séptimo (i_e/P_e) a sexagesimotercer (bm_e/BT_e) orden y sus secciones §9.117–§9.173 del cuerpo de este documento (el historial completo queda en git). Motivo: eran calculadoras correctas pero sin uso real —no existen coeficientes Dunham publicados de ese orden que las alimenten, y el dataset con fuente integrado (CCCBDB, 125 diatómicas, commit 10db7e1d) solo llega a `y_e/H_e` (orden superior). Quedan 9 funciones moleculares hasta sexto orden (rotovibracional, acoplados, anarmónicos, distorsión centrífuga, orden superior, tercero a sexto), cableadas en registro/muestra/inventario/UI/enunciador junto con el dataset. Registro: 309 operaciones. La fila 9.12.2 sigue Parcial-Cubierto acotada a coeficientes de orden >=7 con fuente (no publicados) y datos más allá de CCCBDB. Verificación: auditoría 309/309; suite de física 74 ficheros / 941 tests, exit 0, tras trocear huecos_fisica.py en seis módulos de dominio (optica_trazado, cuantica_estados, particulas_reacciones, niveles_moleculares, materiales_respuesta, mecanica_avanzada), renombrar oleada2_cierre.py a problemas_clasicos.py y renombrar los tests de oleada/part por su tema.

# 9.175 Auditoría EM/ondas: hogares canónicos por tema (rama `física`, 2026-12-13)

Auditoría de solapamientos sobre 17 módulos y 106 operaciones (sin funciones muertas: toda función pública está registrada). La duplicación estaba en onda plana/Poynting (4 módulos), incidencia/slab (4), polarización (3) y pulsos/radar (2). Se mueven 8 operaciones a su módulo canónico por tema, sin cambiar ningún nombre ni comportamiento: relaciones de onda plana y Poynting desde maxwell_ones y onda plana en dirección arbitraria desde pulsades pasan a ones_electromagnetiques_cw; incidencia normal, reflexiones múltiples en slab, slabs estratificados y condiciones de contorno pasan a guies_dones_i_incidencia; la cascada de polarizadores/retardadores pasa a optica_ondulatoria. Las mega-calculadoras parametrizables (canonico_pau, electromagnetisme_motor, medis_amb_perdues, ona_plana_general) se mantienen deliberadamente: son la capa de aplicación PAU/examen validada por los tests de exámenes y la validación externa, y quedan documentadas aquí como generación de aplicación sobre los módulos por tema, no como duplicado a borrar. Mapa canónico: onda plana CW→ones_electromagnetiques_cw; incidencia/guías/slabs→guies_dones_i_incidencia; polarización→optica_ondulatoria; pulsos/radar→ones_electromagnetiques_pulsades; Maxwell→maxwell_ones (resto); fuentes→fonts_camp_magnetic; partículas→camp_magnetic; inducción→induccio_magnetica. Sin cambio de conteos: 309 operaciones, auditoría 309/309, suite 74 ficheros / 941 tests, exit 0.

# 9.176 Dataset espectroscópico CCCBDB integrado (rama `física`, 2026-12-13)

El módulo `datos_espectroscopicos.py` contiene la transcripción literal de la tabla “Experimental diatomic data” de NIST CCCBDB (SRDB 101, Release 22; acceso 2026-12-13): 125 especies diatómicas neutras con omega_e, omega_e_x_e, B_e y alpha_e numéricos, omega_e_y_e y D_e cuando la tabla los trae (None en caso contrario, conversión a 0 declarada) y referencia por fila. Para CO, H2, HF, HCl, N2 y O2 se añade el ZPE “from fundamental vibrations” de su ficha individual tras cruzar que el omega_e de la ficha coincide con el de la tabla general; CO conserva además su ficha archivada (fundamental 2143 cm-1, ref. 1979HUB/HER). Validación a través del motor: el intervalo vibracional puro G(1)-G(0) calculado por `niveles_moleculares_orden_superior` desde el dataset coincide con el fundamental oficial tabulated dentro del redondeo de la fuente (±0,5 cm-1 en CO; ±1,0 cm-1 vía 2·ZPE en el subconjunto con ficha). Este dataset es la fuente de coeficientes de `niveles_moleculares.py` (entrada_diatomica_orden_superior); no sustituye coeficientes de orden >=7, inexistentes en la fuente. Sin cambio de conteos adicionales: 309 operaciones, suite 74 ficheros / 941 tests en su commit.

# 9.177 Unidades ampliadas: prefijos SI completos y magnitudes ausentes (rama `física`, 2026-12-13)

Auditoría del adaptador `unidades.py` sobre el motor común de Circuitos: faltaban 14 de los 24 prefijos SI (Q, R, Y, Z, E, P, h, da, d, a, z, y, r, q), tesla/weber, candela/lumen/lux, Fahrenheit afine, día, tonelada/libra/onza/dalton, torr/mmHg/psi, erg/kWh/BTU, hp/CV, Ah/mAh/carga elemental, grad, hectárea/litro/galón e imperiales de longitud (in/ft/yd/mi/AU/ly/Å). Se añaden en el adaptador de Física (sin tocar el motor común): tabla de prefijos SI completa con ``da`` deca distinguido de ``Da`` dalton, desambiguación por mayúscula ``T`` tesla frente a ``t`` tonelada (y ``mT``/``Mt``), especiales con factores exactos por definición donde existen (in/ft/yd/mi, lb/oz, kWh, hp vía lbf·ft/s) y ramas afines °F↔K/°C como las ya existentes de °C. La base de masa del motor común es el gramo: los factores de masa van en gramos (lb = 453,59237 g). Sin cambios en el registro: 309 operaciones; suite con el nuevo fichero test_fisica_unidades.py: 75 ficheros / 947 tests en su commit.

# 9.178 SI completo de unidades derivadas con nombre (rama `física`, 2026-12-13)

Comprobación empírica del adaptador sobre las 22 unidades derivadas con nombre del SI y las no-SI aceptadas en el SI: con la ampliación de §9.177 solo faltaban esterradián (sr), becquerel (Bq), gray (Gy), sievert (Sv) y katal (kat) —este último y arcmin/arcsec se parseaban mal por prefijos recursivos (kat daba masa×10^-9; arcmin, tiempo×10^-46)— y los símbolos ′/″ no se tokenizan. Se añaden sr/Bq/Gy/Sv/kat y las palabras arcmin/arcsec como especiales consultados antes que los prefijos, con sus dimensiones SI exactas. Quedan fuera deliberadamente las unidades logarítmicas (dB, bel, neper): su conversión es afine/logarítmica y el modelo multiplicativo de parse_unidad no las representa sin mentir. Con esto el SI nominal queda completo en el adaptador: 7 unidades de base, 24 prefijos, 22 derivadas con nombre y las no-SI enumeradas en §9.177. Sin cambio de operaciones (309); suite: 75 ficheros / 948 tests, exit 0.

# 9.179 Sincronización documental completa (rama `física`, 2026-12-13)

Auditoría de los cinco documentos de física contra el estado tras dataset (§9.176), limpieza y troceo (§9.174), hogares canónicos EM (§9.175) y unidades (§9.177–§9.178): las cabeceras ya estaban a 309/75/948; lo único vigente obsoleto era la columna de módulo fuente de las 8 operaciones movidas en el catálogo de este documento y en PHYSICS_INVENTARIO_PHY.md, ya actualizada a ones_electromagnetiques_cw/guies_dones_i_incidencia/optica_ondulatoria según el mapa de §9.175. Las menciones a oleada2_cierre.py y huecos_fisica.py dentro de secciones históricas fechadas llevan ahora su anotación «hoy problemas_clasicos.py / cuantica_estados.py». Sin cambio de conteos: 309 operaciones, suite 75 ficheros / 948 tests, exit 0.

# 9.180 Catálogo de vidrios SCHOTT con fuente: dispersión integrada (rama `física`, 2026-12-14)

Se cierra el hueco restante de 9.11.1 (catálogos reales de vidrios con fuente, dispersión incluida) con un dataset transcrito, no inventado: `datos_vidrios.py` recoge 156 de las 157 páginas del libro SCHOTT-optical de refractiveindex.info (base CC0, acceso 2026-12-14), cuyos YAML citan el catálogo Zemax de SCHOTT 2017-01-20b obtenido de schott.com, a 293 K: coeficientes de Sellmeier de tres términos, rango de validez, nd/Vd de catálogo y código de vidrio. LF7 (obsolete en la fuente, sin nd/Vd/código en su YAML) queda excluido declarado; P-SF68 y LASF35 no traen glass_code (codigo None declarado). Nueva op `dispersion_vidrio_catalogo` (PHY-OPT-001, en `optica_trazado.py`): pide el vidrio por id de catálogo, falla cerrado fuera del rango declarado de la fuente (sin extrapolar) y devuelve n(λ) con segundo camino nd/Vd reproducidos desde Sellmeier. Validación: las 156 entradas reproducen nd con |Δ| ≤ 5,005e-6 (tol. de test 1e-5; la fuente redondea nd a 5 decimales) y Vd con |Δ| ≤ 0,0092 (tol. 0,02): control de transcripción contra el catálogo de la misma fuente, no medición independiente. Matriz: la fila 9.11.1 pasa a Cubierto (27 Cubierto, 1 Cubierto-Parcial, 1 Parcial-Cubierto, 7 Parcial). Registro: 310 operaciones; suite 76 ficheros / 953 tests, exit 0.

# 9.181 GaN (wurtzita) en el catálogo canónico con fuente única (rama `física`, 2026-12-14)

Se cierra NO03: el catálogo canónico de `materiales.py` incorpora el GaN wurtzita con un conjunto completo transcrito de una única fuente, Ioffe NSM Archive (GaN, bandstr.html/basic.html, acceso 2026-12-14): Eg(0)=3,47 eV y Varshni α=7,7e-4 eV/K, β=600 K (Bougrov et al. 2001), que reproduce el Eg(300) tabulado de la misma fuente (3,39 eV, Chow & Ghezzo 1996) como 3,393 eV; Nc=2,3e18 cm-3 y Nv=4,6e19 cm-3 a 300 K; εr estático 8,9 (Bougrov et al. 2001). El ni(300) no está tabulado en la fuente: se calcula con la fórmula de la propia página, ni=(Nc·Nv)^1/2·exp(−Eg/2kT) con el Eg de Varshni a 300 K, y queda declarado como derivado en el campo modelo. Con esto, NO03 sale de `CASOS_NO_SOPORTADOS` en `validacion_externa.py` (quedan NO02 y NO04; la matriz de 46 casos no cambia). El consumidor de CircuitsLab deriva su tabla genéricamente del catálogo e incluye el GaN sin cambios (las etiquetas UI «(Si, Ge, GaAs)» de CircuitsLab no se han actualizado en esta wave). Sin operaciones nuevas (310); tests: +4 (catálogo, Varshni frente a Eg300 tabulado, identidad ni recomputada y `semiconductor_canonico` con GaN a través de `calcular`). Suite: 76 ficheros / 957 tests, exit 0. La fila 9.10.2 de la matriz sigue Parcial: queda solo la interacción entre hysterones.

# 9.182 Degeneración unificada demostrada por enumeración en los sistemas canónicos (rama `física`, 2026-12-14)

Se cierra el hueco de degeneración de 9.12.1 con la op `degeneracion_sistema_cuantico` (PHY-QNT-001, en `cuantica_estados.py`): unifica los sistemas canónicos del alcance —hidrogenoide n² (pares (l,m)) y con espín 2n², oscilador 3D isótropo (N+1)(N+2)/2, rotor rígido 2l+1 y caja 3D cúbica (permutaciones de (nx,ny,nz))— y demuestra cada fórmula cerrada por enumeración explícita de los estados del nivel como segundo camino (sello `formula_vs_enumeracion_explicita`). Alcance declarado: caja cúbica únicamente (la no cúbica no tiene degeneración por permutación) y sin campos ni interacciones que rompan la simetría; «en general» queda acotado a estos sistemas canónicos, no a potenciales arbitrarios. Validación: valores de nivel a mano (p. ej. hidrogenoide n=3: 9 y 18 con espín; oscilador N=5: 21; caja (1,2,3): 6) y oráculo cruzado con `rotor_rigido_energetico` en l=3; las entradas inválidas (sistema desconocido, enteros fuera de rango o no enteros) fallan cerrado. Matriz: la fila 9.12.1 pasa a Cubierto (28 Cubierto, 1 Cubierto-Parcial, 1 Parcial-Cubierto, 6 Parcial). Registro: 311 operaciones; suite 76 ficheros / 961 tests, exit 0.

# 9.183 Reparto N-cuerpos en marco arbitrario con cierre obligatorio (rama `física`, 2026-12-14)

Se cierra el hueco de reparto dinámico general de 9.12.4/9.12.5 con la op `colision_relativista_multicuerpo_laboratorio` (PHY-PAR-002, en `particulas_reacciones.py`): acepta masas y momentos tridimensionales de laboratorio de iniciales y finales en un marco arbitrario (sin blanco en reposo ni eje privilegiado), deriva las energías en capa, y exige el cierre del cuadrimomento total con tolerancia relativa 1e-9 (si no cierra, `BAD_INPUT`: no se inventa el reparto). Devuelve sqrt(s), Q de laboratorio, beta/gamma del CM y las energías/fracciones CM de cada final; segundo camino: sqrt(s) reconstruido desde el estado final y suma de energías CM tras el boost. Alcance declarado: los momentos finales son entrada (el reparto no se predice sin ellos), en esta op como en `colision_relativista_multicuerpo`. Validación: decaimiento en reposo y en movimiento (beta=0,6 recuperado), reparto a tres cuerpos no colineal (fracciones 0,4/0,3/0,3) y rechazo cerrado sin cierre o con datos inválidos. Matriz: 9.12.4 y 9.12.5 pasan a Cubierto (30 Cubierto, 1 Parcial-Cubierto, 5 Parcial). Registro: 312 operaciones; suite 76 ficheros / 965 tests, exit 0.

# 9.184 Interacción entre hysterones por campo medio lineal (rama `física`, 2026-12-14)

Se cierra el hueco de interacción de 9.10.2 con la op `histeresis_preisach_campo_medio` (PHY-MAT-004, en `materiales_respuesta.py`): la misma colección de hysterones relay de la op elemental, pero cada uno conmuta con el campo efectivo u = H + λ·M, con λ suministrado (T por A/m; positivo cooperativo, negativo desmagnetizante). En cada paso de la historia el punto fijo se resuelve de forma exacta sobre las configuraciones discretas (iteración desde el estado previo hasta repetir configuración); si aparece un ciclo sin punto fijo, la op falla cerrado en vez de inventar la rama. Con λ=0 se reduce exactamente a `histeresis_play_preisach_elemental` (verificado por oráculo cruzado entre operaciones: misma magnetización final, trabajo y conmutaciones). Validación adicional: relay único a mano (λ=0,02 retrasa la conmutación descendente de −0,25 T aplicado a −0,35 T y el trabajo sobre el campo aplicado pasa de 15 a 17 J/m3) y ciclo sin punto fijo con λ<0 rechazado. Matriz: la fila 9.10.2 pasa a Cubierto (31 Cubierto, 1 Parcial-Cubierto, 4 Parcial). Registro: 313 operaciones; suite 76 ficheros / 968 tests, exit 0.

# 9.185 Masas y valores Q desde la evaluación global AME2020 (rama `física`, 2026-12-14)

Se acota 9.12.3 con datos, no con invenciones: `datos_nucleares.py` transcribe las 3558 filas del fichero oficial mass.mas20 de la Atomic Mass Evaluation 2020 (Huang et al. y Wang et al., Chin. Phys. C 45, 030002/030003 (2021); acceso 2026-12-14 vía mirror de GitHub del fichero del AMDC/IAEA, cuya cabecera oficial se conserva: los hosts oficiales no fueron accesibles desde el entorno de trabajo). Dos ops nuevas (PHY-NUC-001): `energia_enlace_desde_ame` calcula B(A,Z)=Z·Δ(1H)+N·Δ(n)−Δ(A,Z) desde los excesos, con segundo camino en la columna de enlace por nucleón de la propia evaluación (tolerancia 1 keV/nucleón; máximo observado en la transcripción completa: 0,51 keV), y `valor_q_ame` calcula Q de una reacción con conservación A/Z obligatoria, con segundo camino desde la columna de masas atómicas micro-u. Validación: las 3558 entradas reproducen la columna de enlace (submuestra por zancada además a través del motor) y Qα(238U)=4,269858 MeV frente al 4,270 MeV publicado redondeado. Alcance declarado: masas/Q de la evaluación global sí; secciones eficaces evaluadas σ(E) siguen siendo de entrada (la fila 9.12.3 sigue Parcial). Registro: 315 operaciones; suite 76 ficheros / 972 tests, exit 0.

# 9.186 Vapor saturado IAPWS-IF97 y Rankine saturado desde el enunciado (rama `física`, 2026-12-14)

Se acota NO02 (9.9.1/9.9.4) con datos, no con invenciones: `datos_vapor.py` transcribe la tabla de saturación generada con la formulación industrial IAPWS-IF97 (Wagner y Pruss 2002) vía la librería iapws 1.5.5, en rejilla declarada de 21 temperaturas (0,01–350 °C, sin punto crítico), contrastada contra la tabla A-4 de Cengel (CSV de Steam_Ledger): diferencias relativas máximas por propiedad guardadas en la procedencia (≤0,26 % en presión y ≤0,17 % en hg; el máximo en hf procede de la fila casi nula a 0,01 °C). La op `propiedades_saturacion_agua` (PHY-TER-001) interpola linealmente entre filas (declarado) y falla cerrado fuera de rejilla. Con ella, el Rankine saturado se resuelve desde el enunciado alimentando `ciclos_termicos_avanzados` (modo rankine): validado con el ciclo saturado 200/25 °C (rendimiento 0,3269). Alcance declarado: sin sobrecalentado (sin tabla en el repo), así que 9.9.4 sigue Parcial y NO02 sale de los no soportados de la validación externa; la fila 9.9.1 (fundamentos con tablas con fuente) pasa a Cubierto. Registro: 316 operaciones; suite 76 ficheros / 976 tests, exit 0.

# 9.187 Vapor sobrecalentado IAPWS-IF97 y Rankine sobrecalentado (rama `física`, 2026-12-14)

Se cierra NO02 y la fila 9.9.4: la misma formulación IAPWS-IF97 genera la rejilla de sobrecalentado de `datos_vapor.py` (82 puntos: 11 presiones de 0,1 a 20 MPa × 200–600 °C, solo con T > Tsat(P)+5 °C), contrastada contra la tabla de sobrecalentado de Cengel vía Steam_Ledger (concordancia en puntos limpios <0,1 %; las diferencias máximas incluyen anomalías puntuales de esa transcripción, declaradas en la procedencia). Dos ops nuevas: `propiedades_sobrecalentado_agua` evalúa (P,T) con interpolación bilineal declarada (T por fila y luego P; segundo camino con el orden inverso P–T y sello NUMERIC_ONLY si no hay esquinas comunes) y falla cerrado fuera de rejilla o por debajo de Tsat; `rankine_sobrecalentado` resuelve el ciclo completo desde el enunciado (caldera sobrecalentada, bomba ideal declarada, turbina isentrópica con salida como mezcla saturada obligatoria). Validación: puntos 10 MPa/500 °C y 1 MPa/300 °C contrastados con Cengel A-6, interpolación y rechazos fuera de alcance, y Rankine 10 MPa/500 °C→25 °C con η=0,43007 (x2=0,76098). Matriz: 9.9.4 pasa a Cubierto (33 Cubierto, 1 Parcial-Cubierto, 2 Parcial). Registro: 318 operaciones; suite 76 ficheros / 980 tests, exit 0.

# 9.188 Secciones eficaces evaluadas rápidas de 235U (ENDF/B-VII.1) (rama `física`, 2026-12-14)

Se cierra 9.12.3 con el subconjunto declarado: `datos_secciones.py` transcribe las tablas interpretadas MF=3 (MT=1 total, MT=18 fisión, MT=102 captura) del material 92-U-235 de ENDF/B-VII.1 servidas por NNDC SigmaCalc (acceso 2026-12-14), filtradas a E ≥ 0,1 MeV (175/132/134 puntos hasta 20 MeV; sin térmica ni resonancias, declarado). La op `secciones_eficaces_235u_evaluadas` (PHY-NUC-001) interpola log-log entre nodos (declarado), falla cerrado fuera de rejilla y verifica por Lagrange sobre ln(E,σ). Validación: nodos contrastados (σf(2 MeV)=1,286722 b, σt(14 MeV)=5,83069 b, σγ(1 MeV)=0,10816 b), coherencia interna de la evaluación en la transcripción (σt = suma de parciales a 14 MeV) e integración alimentando `secciones_eficaces_reaccion` desde la rejilla evaluada. Matriz: 9.12.3 pasa a Cubierto (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 319 operaciones; suite 76 ficheros / 984 tests, exit 0.

# 9.189 Huecos menores sin datos: actividad óptica y transmisibilidad (rama `física`, 2026-12-14)

Dos ops sin datos externos nuevos: `actividad_optica` (PHY-OPT-002, en `optica_ondulatoria.py`) implementa la ley de Biot θ=[α]·l·c·ee con el exceso enantiomérico como entrada obligatoria (la puerta de ablación sin defaults del módulo la cubre como el resto de sus ops) y segundo camino por la ruta SI con conversión exacta; `aislamiento_vibraciones_transmisibilidad` (PHY-WAV-001, en `problemas_clasicos.py`) evalúa TR(r,ζ) de la excitación en base con segundo camino por módulo complejo y rechazo cerrado en resonancia sin amortiguamiento. Validación: casos a mano (sacarosa [α]=+66,5 → 6,65° a 1 dm y 0,1 g/mL; TR(3;0,05)=0,130412 (−17,69 dB); TR(1;0,1)=√26) y rechazos de entradas inválidas. La puerta sin defaults de ondas/óptica se actualizó a 13 ops del módulo. Matriz: los huecos menores de 9.8.1 y 9.11.2 quedan cerrados sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 321 operaciones; suite 76 ficheros / 987 tests, exit 0.

# 9.190 Período no armónico por cuadratura y multipolos hasta octupolo (rama `física`, 2026-12-14)

Dos huecos menores sin datos externos: `periodo_oscilacion_cuadratura` (PHY-MEC-004, en `energia.py`) integra T = 2∫√(m/2)·dx/√(E−U(x)) sobre el potencial muestreado suministrado (interpolación lineal declarada), con sustitución senoidal que elimina la singularidad integrable de los cruces (límite analítico en los extremos) y segundo camino Simpson a mitad de resolución (tol. rel. 1e-3 entre resoluciones, por los quiebros de la interpolación lineal de muestras); `multipolos_cargas_puntuales` (PHY-ELC-001, en `electrostatica.py`) descompone el potencial de cargas puntuales en monopolo, dipolo, cuadrupolo y octupolo de Legendre junto al exacto, con segundo camino de mejora monotona de la cola y dominio declarado |r| > max|r_i|. Ambas ops llevan su paso LaTeX (puertas de mecánica y electricidad actualizadas a 39 y 30 reglas; la de mecánica a 35 ops y la tupla fija de operaciones de mecánica incorpora la nueva op). Validación: armónico (rel. 4,9e-5 a 401 muestras frente a 2π√(m/k)) y cuártico (funciones Gamma) como oráculos analíticos del período; términos multipolares en eje y dipolo axial a mano frente a la suma directa. Matriz: huecos menores de 9.4.4 y 9.7.1 cerrados sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 323 operaciones; suite 76 ficheros / 993 tests, exit 0.

# 9.191 Hodógrafa y masa variable general (rama `física`, 2026-12-14)

Dos huecos menores sin datos externos: `hodografa_trayectoria` (PHY-MEC-001, en `cinematica.py`) construye la curva hodógrafa desde muestras planas de velocidad (longitud Σ|Δv_i|, área de abanico con signo y ángulo total de giro; segundo camino por determinantes desde el origen) y `masa_variable_general` (PHY-MEC-005, en `dinamica.py`) integra la ecuación de Meshchersky m·dv/dt = F_ext(t) − u·dm/dt con masas/fuerzas suministradas interpoladas linealmente (RK4 con 20 subpasos por intervalo; segundo camino por segmentos con empuje analítico u·ln(m0/mf) + Simpson de F/m, tol. rel. 1e-6). Ambas con paso LaTeX (puerta de mecánica a 41 reglas y tupla fija de operaciones actualizada; sin defaults de mecánica a 37 ops). Validación: hodógrafa circular (L=2πv0, área πv0², giro 2π) y rectilínea a mano; masa variable contra Tsiolkovsky exacto (rel. 7e-12), cohete con gravedad (u·ln(m0/mf) − g·T) y fuerza constante con masa constante. Matriz: huecos menores de 9.4.1 y 9.4.5 cerrados sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 325 operaciones; suite 76 ficheros / 996 tests, exit 0.

# 9.192 Vasos comunicantes estratificados y profundidad de penetración (rama `física`, 2026-12-14)

Dos huecos menores sin datos externos: `vasos_comunicantes_estratificados` (PHY-FLU-001, en `cobertura_clasica.py`) resuelve el equilibrio en tubo en U de dos ramas con dos líquidos inmiscibles (ρ_l·h_ligera = ρ_d·δ y conservación de volúmenes), con segundo camino por balance de presiones en el plano de la interfaz y rechazo cerrado si el ligero llega al fondo; `profundidad_penetracion_em` (PHY-MAX-002, en `ones_electromagnetiques_cw.py`) evalúa δ=1/α en medio con pérdidas (fórmula general y aproximación de buen conductor como contraste), con segundo camino por la constante de propagación compleja y régimen por tangente de pérdidas. Validación: vaso a mano (h1=1,1 m, δ=0,2 m) y secciones desiguales; penetración en cobre a 1 MHz (65,19 µm frente a ~66 µm de libro) y dieléctrico con pérdidas a 1 GHz (1,062 m). La puerta sin defaults de ondas se actualizó a 38 ops. Matriz: huecos menores de 9.6.1 y 9.7.8 cerrados sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 327 operaciones; suite 76 ficheros / 1000 tests, exit 0.

# 9.193 Volumen de control abierto y condiciones de contorno generales (rama `física`, 2026-12-14)

Dos huecos menores sin datos externos: `balance_volumen_control_abierto` (PHY-TER-001, en `termodinamica.py`) aplica los balances estacionarios de masa, energía y momento a corrientes suministradas (entrada/salida con puertos, áreas y normales exteriores), reporta los residuos y sella VERIFIED solo si cierran a tolerancia relativa 1e-9, con la fuerza de pared derivada del momento; `condiciones_contorno_em_general` (PHY-MAX-002, en `guies_dones_i_incidencia.py`) verifica las cuatro condiciones de contorno para fasores suministrados a ambos lados de una interfaz (con corriente y carga superficiales suministradas), reportando los residuos por condición. Validación: turbina a mano (W=4,8905 MW, pared x=3700 N; desbalance con residuo 1 kg/s y sello discrepante) e interfaz con continuidad exacta, caso con corriente superficial K y violación de E tangencial (residuo 0,1 V/m). Puertas sin defaults actualizadas (termo 19 ops, ondas 39 ops). Matriz: huecos menores de 9.7.7, 9.9.2 y 9.9.3 cerrados sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 329 operaciones; suite 76 ficheros / 1003 tests, exit 0.

# 9.194 Singularidades y límites geométricos electrostáticos (rama `física`, 2026-12-14)

Se cierra el hueco menor de 9.7.2 con la op `singularidades_campos_electrostaticos` (PHY-ELC-001, en `electrostatica.py`): modo punto (divergencia 1/r y 1/r² con factores exactos por década y segundo camino por diferencias centradas de V) y modo esfera conductora (E=0 y V constante en el interior, campo de carga puntual fuera, salto σ/ε0 en la superficie con límite exterior declarado; segundo camino por la forma de Gauss con ε0). Ambas ramas con paso LaTeX (puerta de electricidad a 31 reglas; sin defaults EM a 72 ops). Validación a mano: q=1e-6 a r=0,1 (V y E y factores ×10/×100), interior/exterior/superficie de la esfera y rechazos (tipo desconocido, radios no positivos). De paso se corrige el texto obsoleto de la fila 9.7.5 en la matriz: la histéresis ferromagnética ya quedó modelada en §9.184 (Preisach/play + campo medio), sin cambio de veredictos (34 Cubierto, 1 Parcial-Cubierto, 1 Parcial). Registro: 330 operaciones; suite 76 ficheros / 1005 tests, exit 0.

# 9.195 Solver Navier-Stokes 2D acotado en canal (NO04 cerrado por decisión de alcance) (rama `física`, 2026-12-14)

El usuario decidió ampliar el alcance declarado de NO04: se implementa `navier_stokes_canal_2d` (PHY-FLU-001, en `gravitacio_i_fluids.py`), solver incompresible 2D en canal periódico en x con paredes planas en rejilla MAC escalonada, paso fraccionado de Chorin (advección conservativa, difusión explícita, proyección de presión por FFT en x + tridiagonal en y) e inicio en reposo declarado. Modos cerrados couette (pared superior móvil) y poiseuille (gradiente de presión constante), con validación fail-closed de estabilidad explícita (difusión y CFL declaradas) y presupuesto de cálculo acotado (pasos·nx·ny ≤ 2e6). Segundo camino: el perfil estacionario analítico exacto de cada modo; el sello exige error de perfil ≤0,02 y divergencia residual pequeña (tiempos cortos se sellan DISCREPANT, no se fuerza la convergencia). Validación ejecutada: Couette (error 0,12 % en prototipo; u en el centro y velocidad máxima a mano) y Poiseuille (parábola, u_max=0,05 m/s) desde el reposo, discrepancia declarada a 10 pasos y rechazos por estabilidad/modo/rejilla. NO04 sale de los no soportados de la validación externa (queda vacía). Matriz: 9.6.2 pasa a Cubierto (35 Cubierto, 1 Parcial-Cubierto, 0 Parcial). Registro: 331 operaciones; suite 76 ficheros / 1009 tests, exit 0.

# 9.196 Datos Dunham de CO más allá de CCCBDB desde ExoMol Li2015 (derivado declarado) (rama `física`, 2026-12-14)

Se acota 9.12.2 con una segunda fuente publicada: `datos_dunham_exomol.py` integra los coeficientes Dunham de 12C16O derivados por ajuste declarado (mínimos cuadrados por etapas) a los 6383 niveles rovibracionales X 1Σ+ del fichero de estados Li2015 de ExoMol (Zenodo 10.5281/zenodo.5716770; Li et al., ApJS 216, 15 (2015): vibracional Chebyshev en (v+1/2) hasta v=12, rotacional por v≤9/J≤40). El ajuste alimenta la op de cuarto orden (z_e, f_e, L_e, M_e que CCCBDB no publica para ninguna especie) con residuo máximo en dominio de 0,0234 cm-1 y validación a través del motor contra niveles transcritos (R(0) y P(1) a ±0,05 cm-1; omega_e y x_e concuerdan con CCCBDB). Alcance declarado: solo CO y hasta cuarto orden; el resto de especies y los órdenes ≥5 con coeficientes publicados siguen siendo hueco, y los de orden ≥7 no existen publicados. Sin operaciones nuevas (331); suite 76 ficheros / 1012 tests, exit 0.

# 9.197 Dunham derivado ampliado: CO a sexto orden y HF a cuarto orden (ExoMol) (rama `física`, 2026-12-14)

Se amplía el ajuste Dunham derivado de §9.196 en dos direcciones: el CO 12C16O se reajusta a sexto orden (vibracional hasta (v+1/2)^7 y rotacional hasta [J(J+1)]^7, Chebyshev v≤12 y rotacional por etapas v≤9/J≤40; residuo máximo en dominio 0,0234 cm-1, sin degradación frente a cuarto orden) alimentando `niveles_moleculares_sexto_orden`, y se integra el HF 1H19F (Coxon-Hajig, Zenodo 5716696) a cuarto orden con dominio bajo declarado (v≤2, J≤10; residuo máximo medido 1,01 cm-1, honesto frente a la base de las ops, que no incluye el término gamma_e·(v+1/2)^2·J(J+1) relevante en HF). Búsqueda adicional evidenciada: no se localizó registro Zenodo de estados para el HCl diatómico (solo CH3Cl/OYT y otros hidruros en las consultas realizadas), ni coeficientes Dunham de orden ≥7 publicados para ninguna especie. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies y órdenes ≥5 (CO) / ≥7 (inexistentes). Sin operaciones nuevas (331); suite 76 ficheros / 1015 tests, exit 0.

# 9.198 Búsqueda evidenciada de datos Dunham adicionales (N2/HCl) sin integración (rama `física`, 2026-12-14)

Wave de evidencia documental (sin cambios de código): se buscó una segunda fuente más allá de CCCBDB para N2 y HCl y coeficientes Dunham de orden ≥7. Resultados: (1) NIST MolSpec (diperiodic.pl/mole.pl): servicio de búsqueda de líneas espectrales, sin tablas de constantes por molécula en las variantes consultadas; el nuevo portal NIST Diatomic Spectral Database publica texto de revisión sin tablas numéricas por molécula en el HTML consultado. (2) NIST WebBook (CO, Mask=800): sin tabla de constantes diatómicas. (3) Zenodo/ExoMol: CO Li2015 y HF Coxon-Hajig ya integrados (§9.196–§9.197); para 14N2 solo WCCRMT (5717009), cuyo fichero de estados contiene únicamente sistemas triplete (B3Pi_g, W3Delta_u, A3Sigma_u+; 0 líneas del fundamental X1Sigma_g+): un ajuste de la componente F3 del A3Sigma_u+ a la base de las ops da residuo máximo 2,08 cm-1 (v≤9, J≤25) porque la base no incluye los términos de espín del triplete, por lo que se excluye de la integración con los números conservados aquí (precedente LF7 de §9.180). (4) HCl: tres consultas a la API de Zenodo sin registro de estados del HCl diatómico (solo CH3Cl/OYT y otros hidruros). (5) CDMS: la página de la partícula 14N14N no existe aún en el catálogo clásico. Conclusión acotada a las fuentes consultadas en esta búsqueda: no se encontraron coeficientes Dunham publicados de orden ≥7 para ninguna especie, ni niveles X de N2 en ExoMol/Zenodo; la fila 9.12.2 permanece Parcial-Cubierto con ese alcance. Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1015 tests, exit 0.

# 9.199 AlH desde ExoMol AlHambra a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Se amplía el ajuste Dunham derivado a una tercera especie: el AlH 27Al1H (AlHambra, Zenodo 5362913) se ajusta por etapas (vibracional Chebyshev grado 5 a J=0 hasta v=8, residuo 0,0065 cm-1; rotacional por v) alimentando `niveles_moleculares_cuarto_orden`. El dominio declarado es estrecho a propósito (v≤1, J≤10, residuo máximo medido 0,113 cm-1): a v≥2 los niveles X de AlHambra están perturbados (residuos de cientos de cm-1 con la base de las ops, medidos en la generación) y a J>10 dominan los términos centrífugos fuera de la base; ambos quedan excluidos con los números conservados en la procedencia. Validación a través del motor: R(0) contra E(1,1)=1637,302492 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies (HCl sin fuente localizada, §9.198; N2 sin niveles X en las fuentes consultadas). Sin operaciones nuevas (331); suite 76 ficheros / 1017 tests, exit 0.

# 9.200 C2 desde ExoMol 8states a cuarto orden (rama `física`, 2026-12-14)

Cuarta especie integrada con el mismo ajuste por etapas: el C2 12C2 (8states, Zenodo 5716930) a cuarto orden (vibracional Chebyshev v≤8 a J=0; rotacional v≤4/J≤20), con residuo máximo en dominio de 0,205 cm-1 conservado en la procedencia. Homonuclear: en la fuente solo existen niveles con J par, así que las transiciones ΔJ=±1 que resuelve el motor caen en niveles ausentes por paridad (valores formales del modelo, declarado en los tests). El intento a sexto orden se descartó en la generación: el grado 7 degradaba el ajuste vibracional (residuo 0,21–19 cm-1 según dominio frente a 0,078 del grado 5 a v≤8). Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies y órdenes sin coeficientes publicados. Sin operaciones nuevas (331); suite 76 ficheros / 1019 tests, exit 0.

# 9.201 SiS desde ExoMol UCTY a cuarto y sexto orden (rama `física`, 2026-12-14)

Quinta especie integrada con el mismo ajuste por etapas: el SiS 28Si32S (UCTY, Zenodo 5717037) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,0064 cm-1 en ambos órdenes (sin degradación al subir de orden, a diferencia de C2) conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=745,079035 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1022 tests, exit 0.

# 9.202 CS desde ExoMol JnK a cuarto y sexto orden (rama `física`, 2026-12-14)

Sexta especie integrada con el mismo ajuste por etapas: el CS 12C32S (JnK, Zenodo 5716944) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,063 cm-1 (cuarto) y 0,078 cm-1 (sexto), conservados en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=1273,783714 cm-1 transcrito de JnK. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1025 tests, exit 0.

# 9.203 SiO desde ExoMol EBJT a cuarto y sexto orden (rama `física`, 2026-12-14)

Séptima especie integrada con el mismo ajuste por etapas: el SiO 28Si16O (EBJT, Zenodo 5716744) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,052 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=1231,054986 cm-1 transcrito de EBJT. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1028 tests, exit 0.

# 9.204 PN desde ExoMol YYLT a cuarto y sexto orden (rama `física`, 2026-12-14)

Octava especie integrada con el mismo ajuste por etapas: el PN 31P14N (YYLT, Zenodo 5717029) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,314 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=1324,70497 cm-1 transcrito de YYLT. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1031 tests, exit 0.

# 9.205 MgO desde ExoMol LiTY a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Séptima especie integrada con el mismo ajuste por etapas: el MgO 24Mg16O (LiTY, Zenodo 5716733) a cuarto orden (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤4/J≤20), con residuo máximo en dominio de 0,166 cm-1 conservado en la procedencia. El nivel v=6 de LiTY está perturbado (salto en la secuencia G(v) medido en la generación: la expansión no lo representa y las amplitudes entre dominios de ajuste oscilan), por lo que el dominio declarado se limita a v≤4/J≤20 y el ajuste vibracional es una interpolación local a v≤5, no una constante de Dunham global. Validación a través del motor: R(0) contra E(1,1)=775,87108 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1033 tests, exit 0.

# 9.206 Trazabilidad de sección en cabeceras de módulos de datos (rama `física`, 2026-12-14)

Pasada menor sin cambio de comportamiento: se añaden las referencias de sección del LAB (§9.180 vidrios, §9.185 AME2020, §9.186–§9.187 vapor, §9.188 secciones eficaces, §9.196–§9.205 Dunham ExoMol) a la cabecera de los cinco módulos `datos_*.py` creados desde §9.180, cumpliendo la regla permanente de nombres por contenido con trazabilidad de wave en el docstring/cabecera (nunca en el nombre de fichero). Sin cambio de operaciones ni de tests: 331 operaciones, suite 76 ficheros / 1033 tests, exit 0.

# 9.207 NaCl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Octava especie integrada con el mismo ajuste por etapas: el NaCl 23Na35Cl (Barton, Zenodo 5717023) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,110 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=361,287167 cm-1 transcrito de Barton. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1036 tests, exit 0.

# 9.208 LiH desde ExoMol CLT a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Undécima especie integrada con el mismo ajuste por etapas: el LiH 7Li1H (CLT, Zenodo 5362931) a cuarto orden (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤2/J≤10), con residuo máximo en dominio de 0,254 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa los niveles CLT (residuo máximo medido de 122,58 cm-1 en v≤9/J≤40 en la generación), por lo que el dominio se limita a v≤2/J≤10; el ajuste a sexto orden se descartó por mal condicionamiento vibracional (coeficientes no físicos, precedente C2 en §9.200). Validación a través del motor: R(0) contra E(1,1)=1374,877 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1038 tests, exit 0.

# 9.209 KCl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Duodécima especie integrada con el mismo ajuste por etapas: el KCl 39K35Cl (Barton, Zenodo 5716977) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,035 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=277,759558 cm-1 transcrito de Barton. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1041 tests, exit 0.

# 9.210 NaH desde ExoMol Rivlin a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Decimotercera especie integrada con el mismo ajuste por etapas: el NaH 23Na1H (Rivlin, Zenodo 5363263, isotopólogo principal) a cuarto orden (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤2/J≤10), con residuo máximo en dominio de 0,094 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa los niveles Rivlin (residuo máximo medido de 28,44 cm-1 en v≤9/J≤40 en la generación), por lo que el dominio se limita a v≤2/J≤10. El registro hermano 23Na2H es NaD (no NaH principal) y no se integró, declarado en la procedencia. Validación a través del motor: R(0) contra E(1,1)=1142,499841 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1043 tests, exit 0.

# 9.211 ScH desde ExoMol LYT a cuarto orden con dominio minimo declarado (rama `física`, 2026-12-14)

Decimocuarta especie integrada con el mismo ajuste por etapas: el ScH 45Sc1H (LYT, Zenodo 5363276) a cuarto orden con dominio minimo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤1/J≤10), con residuo máximo en dominio de 0,139 cm-1 conservado en la procedencia. El estado X de LYT está perturbado (secuencia G(v) irregular medida en la generación: con el ajuste estándar el residuo es 4452,56 cm-1 en v≤9/J≤40 y 1,35 cm-1 ya en v≤2/J≤10), por lo que el dominio declarado se limita a v≤1/J≤10 y el ajuste vibracional es una interpolación local a v≤5, no una constante de Dunham global. Validación a través del motor: R(0) contra E(1,1)=1557,540746 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1045 tests, exit 0.

# 9.212 Busqueda adicional acotada de coeficientes Dunham >=7 y de HCl/N2-X (rama `física`, 2026-12-14)

Ampliacion documental de la busqueda de §9.198, sin cambio de codigo ni de veredictos. Fuentes consultadas el 2026-12-14: API de Zenodo (consultas ExoMol HCl states, hydrogen chloride ExoMol line list, Dunham coefficients HCl y nitrogen N2 ground state; los resultados relevantes vuelven a ser HF/AlH/CH3Cl y afines, sin ningun registro de estados del HCl diatomico ni de niveles N2-X integrables, y ninguna tabla de coeficientes Dunham), paginas clasicas de CDMS (lista de moleculas y portada, HTTP 200; sin coeficientes Dunham en el indice consultado) y HITRANonline (portada HTTP 200; los ficheros de parametros requieren registro y no se obtuvieron coeficientes Dunham). La herramienta de busqueda web no estaba disponible durante esta wave (HTTP 402), por lo que la evidencia procede de la API de Zenodo y de las paginas CDMS/HITRANonline accesibles. Conclusion acotada: en las fuentes adicionales consultadas no se localizo ninguna fuente integrable de coeficientes de orden >=7 ni de estados HCl/N2-X; esto no es una prueba exhaustiva de inexistencia y la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin operaciones nuevas (331); suite 76 ficheros / 1045 tests, exit 0.

# 9.213 NaD desde ExoMol Rivlin a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Decimoquinta especie integrada con el mismo ajuste por etapas: el NaD 23Na2H (Rivlin, Zenodo 5363271) a cuarto orden (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤2/J≤10), con residuo máximo en dominio de 0,0205 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa los niveles Rivlin (residuo máximo medido de 11,37 cm-1 en v≤9/J≤40 en la generación). Es un isotopólogo distinto del 23Na1H integrado en §9.210, declarado en la procedencia. Validación a través del motor: R(0) contra E(1,1)=830,952968 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1047 tests, exit 0.

# 9.214 CaO desde ExoMol VBATHY a cuarto y sexto orden (rama `física`, 2026-12-14)

Decimosexta especie integrada con el mismo ajuste por etapas: el CaO 40Ca16O (VBATHY, Zenodo 5716731) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,193 cm-1 a cuarto orden y 0,244 cm-1 a sexto orden, conservados en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=723,331221 cm-1 transcrito de VBATHY (spot reproducido a 0,037 cm-1 a cuarto orden; tolerancia de test 0,05 declarada). Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1050 tests, exit 0.

# 9.215 HeH+ desde ExoMol ADJSAAM a cuarto orden con dominio minimo declarado (rama `física`, 2026-12-14)

Decimosseptima especie integrada con el mismo ajuste por etapas: el HeH+ 4He1H+ (ADJSAAM, Zenodo 5716914; cation molecular) a cuarto orden con dominio minimo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤1/J≤6, solo niveles ligados b), con residuo máximo en dominio de 0,305 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa ADJSAAM (residuos medidos en la generación: 187,13 cm-1 en v≤4/J≤20, 3,45 en v≤2/J≤10 y 1,87 en v≤1/J≤10), y el ajuste vibracional es una interpolación local a v≤5, no una constante de Dunham global. Validación a través del motor: R(0) contra E(1,1)=2972,586816 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1052 tests, exit 0.

# 9.216 3HeH+ desde ExoMol ADJSAAM a cuarto orden con dominio minimo declarado (rama `física`, 2026-12-14)

Decimoctava especie integrada con el mismo ajuste por etapas: el 3HeH+ 3He1H+ (ADJSAAM, Zenodo 5716910; cation molecular, isotopologo distinto del 4He1H+ de §9.215) a cuarto orden con dominio minimo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤1/J≤6, solo niveles ligados b), con residuo máximo en dominio de 0,351 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa ADJSAAM (residuos medidos en la generación, solo niveles b: 3,89 cm-1 en v≤2/J≤10 y 225,53 cm-1 en v≤4/J≤20), y el ajuste vibracional es una interpolación local a v≤5. El H2 RACPPK (Zenodo 5716975) se midió en la misma sonda y queda sin integrar en esta wave (formato de 5 tokens sin parsear). Validación a través del motor: R(0) contra E(1,1)=3060,469917 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1054 tests, exit 0.

# 9.217 Exclusion documentada de H2 RACPPK y HD ADJSAAM (rama `física`, 2026-12-14)

Sin codigo nuevo: se documentan con numeros medidos las exclusiones de dos candidatas sondeadas con el mismo ajuste por etapas (precedente N2-WCCRMT en §9.198). H2 RACPPK (Zenodo 5716975, 302 niveles, fichero de 5 tokens): residuo maximo medido 1490,58 cm-1 con el ajuste estandar (v≤9/J≤40), 17,63 cm-1 en v≤2/J≤10 y 1,31 cm-1 en el dominio minimo v≤1/J≤6. HD ADJSAAM (Zenodo 5716973, solo niveles ligados b, 402 niveles): 899,20 cm-1 con el ajuste estandar, 9,03 cm-1 en v≤2/J≤10 y 0,645 cm-1 en v≤1/J≤6. Ambos residuos minimos superan el rango aceptado en las especies de dominio minimo ya integradas (HeH+ 0,305 cm-1 en §9.215; 3HeH+ 0,351 cm-1 en §9.216), por lo que ninguna de las dos se integra: la expansion polinomica por etapas no representa estos hidruros ligeros ni siquiera en el dominio minimo. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0); sin fuente localizada para HCl, N2-X ni coeficientes >=7 en las busquedas realizadas (§9.198/§9.212). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1054 tests, exit 0.

# 9.218 HeD+ desde ExoMol ADJSAAM a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Decimonovena especie integrada con el mismo ajuste por etapas: el HeD+ 4He2H+ (ADJSAAM, Zenodo 5716916; cation molecular, isotopologo deuterado del 4He1H+ de §9.215) a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤2/J≤6, solo niveles ligados b), con residuo máximo en dominio de 0,200 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa ADJSAAM (residuos medidos en la generación, solo niveles b: 1,18 cm-1 en v≤2/J≤10 y 17,13 cm-1 en v≤4/J≤20), y el ajuste vibracional es una interpolación local a v≤5. Validación a través del motor: R(0) contra E(1,1)=2348,667146 cm-1 transcrito. En la misma wave se buscaron los cationes BeH+/CH+/MgH+ en Zenodo y solo aparecieron los neutros dobletes BeH/MgH/CH (Darby-Lewis/Yadin/MoLLIST), no integrables aqui ni integrados. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1056 tests, exit 0.

# 9.219 HD+ desde ExoMol ADJSAAM a cuarto orden con dominio minimo declarado (rama `física`, 2026-12-14)

Vigesima especie integrada con el mismo ajuste por etapas: el HD+ 1H2H+ (ADJSAAM, Zenodo 5716901; cation molecular) a cuarto orden con dominio minimo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤1/J≤6, solo niveles ligados b), con residuo máximo en dominio de 0,345 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa ADJSAAM (residuos medidos en la generación, solo niveles b: 4,96 cm-1 en v≤2/J≤10 y 112,01 cm-1 en v≤4/J≤20), y el ajuste vibracional es una interpolación local a v≤5. Validación a través del motor: R(0) contra E(1,1)=1954,837664 cm-1 transcrito. En la sonda previa se midió también el 3He2H+ ADJSAAM (Zenodo 5716912) viable en v≤2/J≤6 (0,257 cm-1); queda sin integrar en esta wave. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1058 tests, exit 0.

# 9.220 3He2H+ desde ExoMol ADJSAAM a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Vigesimoprimera especie integrada con el mismo ajuste por etapas: el 3He2H+ 3He2H+ (ADJSAAM, Zenodo 5716912; cation molecular 3HeD+), ya medido viable en la sonda de §9.219, a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional por etapas v≤2/J≤6, solo niveles ligados b), con residuo máximo en dominio de 0,257 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa ADJSAAM (residuos medidos en la generación, solo niveles b: 1,48 cm-1 en v≤2/J≤10 y 33,73 cm-1 en v≤4/J≤20), y el ajuste vibracional es una interpolación local a v≤5. Validación a través del motor: R(0) contra E(1,1)=2465,581051 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1060 tests, exit 0.

# 9.221 Busqueda adicional de singletes CuH/AuH/ZnO/SnO/BH y de HCl/N2-X/>=7 (rama `física`, 2026-12-14)

Ampliacion documental de §9.212, sin cambio de codigo ni de veredictos. Fuentes consultadas el 2026-12-14: API de Zenodo con las consultas CuH/AuH/ZnO/SnO/BH ExoMol states (ningun registro nuevo: solo AlHambra/Rivlin/XABC/8states ya conocidos o ajenos), HCl line list states e hydrochloric acid molecular states dataset (sin registro del HCl diatomico; aparecen NO, PH y CO2), N2 WCCRMT states (se reconfirma el registro 5717009 ya analizado en §9.198: solo estados tripletes, sin niveles X integrables) y Dunham coefficients diatomic published table (sin ninguna tabla de coeficientes en los resultados relevantes); las paginas HITRAN2020 consultadas devolvieron HTTP 404. El unico registro nuevo localizado, PH LaTY (Zenodo 5716703), tiene fundamental X3Sigma- (triplete): no es representable con las ops Dunham de singlete Sigma y no se integra, declarado aqui. Conclusion acotada: en las fuentes adicionales consultadas no se localizo ninguna especie singlete nueva integrable ni fuente de HCl/N2-X/coeficientes >=7; esto no es prueba exhaustiva de inexistencia y la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1060 tests, exit 0.

# 9.222 13C2 desde ExoMol 8states a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Vigesimosegunda especie integrada con el mismo ajuste por etapas: el 13C2 (8states, Zenodo 5716932; isotopologo del C2 de §9.200) a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤2/J≤10), con residuo máximo en dominio de 0,152 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa 8states (residuos medidos en la generación: 9,92 cm-1 con el ajuste estándar en v≤9/J≤40 y 0,97 cm-1 en v≤4/J≤20). El fichero enumera todos los J para cada v (homonuclear): el ajuste se declara sobre los niveles listados en el dominio, sin filtrar por estadística de espín nuclear. Validación a través del motor: R(0) contra E(1,1)=1759,938404 cm-1 transcrito. En la misma wave se buscaron AgH/TlH/RbCl en Zenodo sin registro localizado. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1062 tests, exit 0.

# 9.223 41K35Cl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Vigesimotercera especie integrada con el mismo ajuste por etapas: el 41K35Cl (Barton, Zenodo 5716981; isotopologo del KCl de §9.209) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,033 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=274,560981 cm-1 transcrito de Barton. En la misma wave se buscaron AlCl/GaF/LiF en Zenodo sin registro localizado (solo los Barton ya conocidos). Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1065 tests, exit 0.

# 9.224 23Na37Cl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Vigesimocuarta especie integrada con el mismo ajuste por etapas: el 23Na37Cl (Barton, Zenodo 5717025; isotopologo del NaCl de §9.207) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,105 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=357,42808 cm-1 transcrito de Barton. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1068 tests, exit 0.

# 9.225 39K37Cl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Vigesimoquinta especie integrada con el mismo ajuste por etapas: el 39K37Cl (Barton, Zenodo 5716979; isotopologo del KCl de §9.209) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,033 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=273,806909 cm-1 transcrito de Barton. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1071 tests, exit 0.

# 9.226 41K37Cl desde ExoMol Barton a cuarto y sexto orden (rama `física`, 2026-12-14)

Vigesimosexta especie integrada con el mismo ajuste por etapas: el 41K37Cl (Barton, Zenodo 5716983; isotopologo del KCl de §9.209) a cuarto y a sexto orden (vibracional Chebyshev hasta v=12; rotacional por etapas v≤9/J≤40), con residuo máximo en dominio de 0,031 cm-1 en ambos órdenes, conservado en las procedencias. Validación a través del motor: R(0) de cuarto y sexto orden contra E(1,1)=270,560524 cm-1 transcrito de Barton. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1074 tests, exit 0.

# 9.227 26AlH desde ExoMol AlHambra a cuarto orden con dominio bajo declarado (rama `física`, 2026-12-14)

Vigesimosseptima especie integrada con el mismo ajuste por etapas: el 26AlH 26Al1H (AlHambra, Zenodo 5362911; isotopologo del AlH de §9.199) a cuarto orden con dominio bajo declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤1/J≤10), con residuo máximo en dominio de 0,038 cm-1 conservado en la procedencia. Como en el isotopologo principal, v≥2 queda perturbado y fuera del dominio declarado (residuos medidos en la generación: 5221,81 cm-1 con el ajuste estándar en v≤9/J≤40 y 0,14 cm-1 en v≤2/J≤10). Validación a través del motor: R(0) contra E(1,1)=1638,399396 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1076 tests, exit 0.

# 9.228 AlD desde ExoMol AlHambra a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Vigesimoctava especie integrada con el mismo ajuste por etapas: el AlD 27Al2H (AlHambra, Zenodo 5362915; isotopologo deuterado del AlH de §9.199) a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional por etapas v≤2/J≤10), con residuo máximo en dominio de 0,0355 cm-1 conservado en la procedencia. Fuera del dominio declarado la expansión no representa AlHambra (residuo medido en la generación: 1521,64 cm-1 con el ajuste estándar en v≤9/J≤40). Validación a través del motor: R(0) contra E(1,1)=1188,370789 cm-1 transcrito. Matriz: 9.12.2 sigue Parcial-Cubierto con el hueco reducido a resto de especies sin fuente localizada (HCl, N2-X) y órdenes ≥7 inexistentes. Sin operaciones nuevas (331); suite 76 ficheros / 1078 tests, exit 0.

# 9.229 Busqueda adicional HCl/N2-X/>=7 en OpenAlex, Crossref, ExoMol e HITRAN (rama `física`, 2026-12-14)

Ampliacion documental de §9.221, sin cambio de codigo ni de veredictos. Fuentes consultadas el 2026-12-14: OpenAlex localiza referencias reales de coeficientes Dunham de HCl (Improved Dunham coefficients of HCl isotopologues, SPIE 2016, DOI 10.1117/12.2249239; On the numerical determination of Dunham coefficients applied to X1Sigma+HCl isotopomers, J. Mol. Struct. 2010, DOI 10.1016/j.theochem.2010.01.037), pero los textos completos/tablas no se obtuvieron (las paginas DOI devuelven solo stubs de redireccion de 212 y 2720 bytes; Crossref devolvio HTTP 429): ninguna tabla se transcribe ni se integra. La pagina de moleculas de ExoMol lista HCl, pero su pagina contiene unicamente ficheros .broad de ensanchamiento derivados de HITRAN (1H-35Cl y 2H-35Cl), sin dataset de lineas/estados enlazado (los listados /db/ devuelven HTTP 403). En OpenAlex, la busqueda de analisis Dunham del fundamental de N2 no localiza ninguna tabla de coeficientes en los resultados principales, y la pagina By-Molecule de HITRAN2020 consultada devolvio HTTP 404. Conclusion acotada: existen referencias publicadas de coeficientes Dunham de HCl tras paywall (no afirmamos su orden maximo sin las tablas), pero ninguna fuente integrable se obtuvo en esta wave; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1078 tests, exit 0.

# 9.230 Intento de obtencion de las tablas Dunham de HCl (OpenAlex/Unpaywall/Semantic Scholar) (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se intenta obtener el texto/tablas de las dos referencias localizadas en §9.229. OpenAlex devuelve el abstract de la referencia SPIE 2016 (ajuste de las posiciones de linea conocidas de HCl entre 7,4 y 18075 cm-1 y calculo de niveles vibracion-rotacion con parametros isotopicos independientes), pero declara acceso cerrado sin URL abierta y sin repositorio con texto completo; Unpaywall confirma is_oa=false y oa_status=closed para ambos DOI, y Semantic Scholar respondio HTTP 429. Sin las tablas no se transcribe ni integra ningun coeficiente (no se inventa ninguno). Conclusion acotada: las tablas Dunham de HCl de SPIE 2016 y J. Mol. Struct. 2010 existen tras paywall y no se obtuvieron por las vias abiertas consultadas el 2026-12-14; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1078 tests, exit 0.

# 9.231 Agotamiento acotado de fuentes singlete localizadas (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se documenta el cierre de la prospeccion de datasets singlete Sigma en la API de Zenodo. La serie AlHambra queda completa con lo ya integrado (27Al1H §9.199, 26Al1H §9.227, 27Al2H §9.228): la consulta AlHambra dataset 26Al2H no devuelve ningun registro 26Al2H. Las consultas ThO y VBATHY no devuelven ninguna otra especie singlete (VBATHY es solo CaO, ya integrado en §9.214). Sumado a las busquedas de §9.218 (cationes BeH+/CH+/MgH+), §9.221 (CuH/AuH/ZnO/SnO/BH), §9.222 (AgH/TlH/RbCl) y §9.223 (AlCl/GaF/LiF), sin registro nuevo en ninguna, y a las familias ya agotadas (Barton completo, ADJSAAM completo salvo HD/H2 excluidos en §9.217, 8states completo), no queda en las fuentes consultadas ningun dataset singlete localizado sin integrar. Esto no afirma inexistencia fuera de las fuentes consultadas ni cierra la fila: HCl (tablas tras paywall, §9.229-§9.230), N2-X (sin niveles X localizados, §9.198/§9.212/§9.221) y coeficientes >=7 siguen como hueco y 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1078 tests, exit 0.

# 9.232 Consulta directa a la Diatomic Spectral Database de NIST para HCl (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia el intento de §9.230 consultando los endpoints vivos de la base diatomica de NIST el 2026-12-14. El CGI mole.pl responde para HCl con los isotopologos 1H35Cl/1H37Cl/2H35Cl/2H37Cl/3H35Cl/3H37Cl, pero su busqueda disearch para 1H35Cl devuelve solo 3 lineas rotacionales con estructura hiperfina en vib=0 (625901,603 / 625918,756 / 625932,007 MHz), sin tabla de constantes Dunham; el enlace Constants Data de esa pagina apunta a la ruta estatica Tables/HCl.html, que devuelve HTTP 404 en protocolo y capitalizacion alternativos (4 variantes probadas); y la pagina general redirige a la landing de la nueva base sin volcar la tabla. Los autores de la referencia SPIE 2016 son T. I. Velichko (Industrial University of Tyumen) y S. N. Mikhailenko (Tomsk Polytechnic / V.E. Zuev Institute), sin copia abierta localizada en esta wave. Conclusion acotada: ninguna tabla Dunham de HCl integrable se obtuvo por vias abiertas el 2026-12-14; nada se transcribe ni integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1078 tests, exit 0.

# 9.233 HCl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Vigesimonovena especie integrada, primera no-ExoMol de esta serie: el HCl H35Cl desde los niveles calculados publicados por Velichko y Mikhailenko (Optika i Spektroskopiya 125(2), 2018, DOI 10.21883/OS.2018.08.46353.92-18; suplementos en ftp.iao.ru/pub/HCl). El Anexo 1 lista los parametros Dunham Ymj por isotopologo y el Anexo 4 los terminos Tvj (v≤8, J≤40): la suma Dunham completa reproduce el Anexo 4 a 9,5e-8 cm-1 (medido en la generación, validación cruzada del parseo). Sobre esos niveles se aplica el mismo ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), con residuo máximo en dominio de 0,119 cm-1 conservado en la procedencia; fuera del dominio la forma truncada de las ops (sin terminos cruzados Y21/Y12/...) falla (26,7 cm-1 medidos en v≤8/J≤40). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=2906,2463097 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1080 tests, exit 0.

# 9.234 H37Cl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima especie integrada, segunda desde IAO: el H37Cl desde los niveles calculados publicados del Anexo 4 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl), con el mismo ajuste por etapas a cuarto orden y dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), residuo máximo en dominio de 0,118 cm-1 conservado en la procedencia. Fuera del dominio la forma truncada falla (26,65 cm-1 medidos en v≤8/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=2904,1103164 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1082 tests, exit 0.

# 9.235 DCl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima primera especie integrada, tercera desde IAO: el D35Cl (DCl) desde los niveles calculados publicados del Anexo 4 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl), con el mismo ajuste por etapas a cuarto orden y dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), residuo máximo en dominio de 0,0279 cm-1 conservado en la procedencia. Fuera del dominio la forma truncada falla (7,89 cm-1 medidos en v≤8/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=2101,6178701 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1084 tests, exit 0.

# 9.236 D37Cl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima segunda especie integrada, cuarta desde IAO: el D37Cl desde los niveles calculados publicados del Anexo 4 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl), con el mismo ajuste por etapas a cuarto orden y dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), residuo máximo en dominio de 0,0277 cm-1 conservado en la procedencia. Fuera del dominio la forma truncada falla (7,87 cm-1 medidos en v≤8/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=2098,5878397 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1086 tests, exit 0.

# 9.237 T35Cl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima tercera especie integrada, quinta desde IAO: el T35Cl desde los niveles calculados publicados del Anexo 4 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl), con el mismo ajuste por etapas a cuarto orden y dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), residuo máximo en dominio de 0,0126 cm-1 conservado en la procedencia. Fuera del dominio la forma truncada falla (4,64 cm-1 medidos en v≤8/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=1746,7366856 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1088 tests, exit 0.

# 9.238 T37Cl desde IAO (Velichko-Mikhailenko 2018) a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima cuarta especie integrada, sexta y última desde IAO: el T37Cl desde los niveles calculados publicados del Anexo 4 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl), con el mismo ajuste por etapas a cuarto orden y dominio declarado (vibracional Chebyshev grado 5 sobre v≤6 a J=0; rotacional v≤2/J≤10), residuo máximo en dominio de 0,0124 cm-1 conservado en la procedencia. Fuera del dominio la forma truncada falla (4,61 cm-1 medidos en v≤8/J≤40 en la generación). Con ello quedan integrados los seis isotopólogos del Anexo 4 (H35Cl/H37Cl/D35Cl/D37Cl/T35Cl/T37Cl). Validación a través del motor: R(0) contra E(1,1)-E(0,0)=1743,0501326 cm-1 transcrito del Anexo 4. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y órdenes ≥7. Sin operaciones nuevas (331); suite 76 ficheros / 1090 tests, exit 0.

# 9.239 Consulta NIST mole.pl para N2: sin datos (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se consulta el endpoint vivo de la Diatomic Spectral Database de NIST para N2 (mismo procedimiento que para HCl en §9.232). El CGI mole.pl responde literalmente ERROR: Data not found, sin formulario de isotopologos: la base no tiene entrada para N2. La ruta estatica Tables/N2.html devuelve HTTP 404 y disearch.pl devuelve HTTP 500 sin datos. Es evidencia acotada coherente con §9.198/§9.212 (WCCRMT solo tripletes): el fundamental X1Sigma_g+ de N2, homonuclear sin momento dipolar, no esta en la base de espectros de NIST ni se localizaron niveles X integrables en las fuentes consultadas. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 331 operaciones, suite 76 ficheros / 1090 tests, exit 0.

# 9.240 Op Dunham completo y HCl H35Cl con los 44 Ylj (rama `física`, 2026-12-14)

Nueva operación 332: `niveles_moleculares_dunham_completo` evalúa la suma Dunham completa E(v,J) = h·Σ Ylj_Hz (v+1/2)^l [J(J+1)]^j con los 44 términos de orden total 1..8 suministrados en Hz, incluidos los cruzados (Y21, Y12, ...) que las ops truncadas omiten; segundo camino por contribución agrupada por grado vibracional y número de onda directo. Dataset transcrito sin ajuste: los 44 Ylj de H35Cl del Anexo 1 de Velichko-Mikhailenko 2018 (ftp.iao.ru/pub/HCl) en `HCL_Y_COMPLETO_CM1`, con entrada lista `entrada_hcl_completo`. Validación cruzada medida en la generación: la suma completa reproduce los términos Tvj del Anexo 4 (v≤8, J≤40, 369 niveles) con residuo máximo 9,5e-8 cm-1; en la suite, R(0) y P(1) contra valores transcritos del Anexo 4 (2906,2463097 y 2761,7359441 cm-1). Es la primera vía del laboratorio que usa coeficientes Dunham de orden total ≥7 publicados (términos l+j≥7 no nulos del Anexo 1, p. ej. Y(3,5) e Y(5,3)), aunque solo para H35Cl: el resto de especies sigue con las ops truncadas. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y >=7 fuera de HCl. Operaciones: 332; suite 76 ficheros / 1092 tests, exit 0.

# 9.241 Isotopologos HCl restantes con la op Dunham completo (rama `física`, 2026-12-14)

Se alimentan los cinco isotopologos restantes del Anexo 1 (Velichko-Mikhailenko 2018, ftp.iao.ru/pub/HCl) a la op `niveles_moleculares_dunham_completo` de §9.240, con transcripcion literal de sus 44 Ylj (sin ajuste) y validacion cruzada contra el Anexo 4 en cada caso (residuos maximos medidos en la generacion: H37Cl 8,6e-8, D35Cl 8,7e-8, D37Cl 5,7e-8, T35Cl 8,4e-8 y T37Cl 5,5e-8 cm-1, en v≤8/J≤40). Con ello los seis isotopologos HCl quedan disponibles tanto en la forma truncada de cuarto orden (§9.233-§9.238) como en la forma completa. Se completa ademas la trazabilidad de cabecera del modulo de datos con las secciones §9.240-§9.241. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a N2-X, resto de especies y >=7 fuera de HCl. Sin operaciones nuevas (332); suite 76 ficheros / 1102 tests, exit 0.

# 9.242 N2 desde ExoMol TRINITY a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Trigésima quinta especie integrada: el N2 14N2 en su estado fundamental X1Sigma_g+ desde la line list TRINITY de ExoMol (fichero de estados 14N2__TRINITY.states en exomol.com/db/N2/14N2/TRINITY; Clark-Brown, Yurchenko y Tennyson, MNRAS sometido 2021). Es una line list provisional (el propio portal advierte manuscript under review), declarado en la procedencia. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤8 a J=0; rotacional v≤4/J≤20), residuo máximo en dominio de 0,0267 cm-1. Homonuclear: el fichero enumera todos los J para cada v (sin filtrar por estadística de espín nuclear), declarado. Fuera del dominio la expansión no representa TRINITY (0,79 cm-1 medidos en v≤9/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1)=2333,855986 cm-1 transcrito. Con ello el hueco N2-X de §9.198-§9.239 queda cubierto por una fuente real localizada (TRINITY), aunque provisional. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y órdenes ≥7 fuera de HCl. Sin operaciones nuevas (332); suite 76 ficheros / 1104 tests, exit 0.

# 9.243 Isotopologos N2 15N2 y 14N-15N desde TRINITY (rama `física`, 2026-12-14)

Trigésima sexta y séptima especies integradas: el 15N2 y el 14N-15N desde los ficheros de estados TRINITY enlazados en sus subpáginas de ExoMol (exomol.com/db/N2/15N2/TRINITY y .../14N-15N/TRINITY; line list provisional, declarado en las procedencias), con el mismo ajuste por etapas a cuarto orden y dominio declarado v≤4/J≤20 en ambos casos (residuos máximos en dominio de 0,0231 y 0,0249 cm-1 respectivamente; fuera del dominio, 0,67 y 0,73 cm-1 medidos en v≤9/J≤40 en la generación). Validación a través del motor: R(0) contra E(1,1) transcritos de TRINITY (2255,762436 y 2295,151902 cm-1). Se corrige de paso un artefacto textual en la sección §9.242. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y órdenes ≥7 fuera de HCl. Sin operaciones nuevas (332); suite 76 ficheros / 1108 tests, exit 0.

# 9.244 Busqueda de tablas Dunham >=7 en acceso abierto para CO/HF/H2/N2 (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.229 buscando en OpenAlex (solo acceso abierto) tablas Dunham publicadas para otra especie que alimente la op completa de §9.240. Para CO se localiza el articulo abierto de 2010 Determination of Dunham coefficients... (DOI 10.3103/S0027134910050097, CyberLeninka), pero ese portal devuelve HTTP 403 tanto a la pagina HTML como al PDF incluso con cabeceras de navegador y Referer. La monografia NSRDS 5 del NIST (1966, DOI 10.6028/nbs.nsrds.5) se descarga completa (104 paginas, 8,6 MB), pero es un escaneo cuyo texto extraido mezcla las columnas numericas de las tablas (hay fragmentos de constantes de CO, p. ej. 2169.8233, entre columnas fusionadas): transcribir Ylj desde ese OCR no seria evidencia fiable y no se hace. Las consultas HF/H2/N2 en OpenAlex OA no devuelven ninguna tabla Dunham utilizable en los resultados principales. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1108 tests, exit 0.

# 9.245 Espejos alternativos de tablas Dunham CO/HF (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.244 con espejos y copias. Para el articulo CO 2010 (DOI 10.3103/S0027134910050097), las localizaciones de OpenAlex son unicamente el DOI tras paywall y CyberLeninka (HTTP 403 ya medido en §9.244): no hay espejo alternativo registrado. Para HF, el PDF de la tesis de Dalhousie en Scholaris devuelve una pagina-desafio antibot (Anubis, sin PDF), y el preprint abierto HF/DF/TF (arXiv:2110.01991, Padé potential) se descarga completo pero no contiene tabla Dunham alguna (0 ocurrencias de Dunham en el texto extraido; sus tablas dan solo energias vibracionales E(nu,0) en Hartree, sin niveles rotacionales ni coeficientes Ylj): nada transcribible para la op completa. Conclusion acotada: ninguna tabla Dunham de orden >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1108 tests, exit 0.

# 9.246 Via Springer y CORE para la tabla Dunham de CO 2010 (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.245 con la pagina del articulo en Springer (Moscow University Physics Bulletin): el abstract confirma que los autores calcularon las constantes de Dunham del estado fundamental de CO y niveles hasta v=40, J=60, pero la pagina es solo preview por suscripcion (log in via an institution) sin tabla accesible. La busqueda del titulo ruso en OpenAlex devuelve 0 resultados y la busqueda en CORE (v3) no devuelve copia abierta relevante en los primeros resultados. Conclusion acotada: la tabla Dunham de CO de 2010 sigue sin obtenerse en texto fiable por vias abiertas el 2026-12-14; nada se transcribe ni integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1108 tests, exit 0.

# 9.247 CO completo Dunham (31 Ylj de Pastorek et al. 2021) (rama `física`, 2026-12-14)

Segunda especie alimentada a la op Dunham completo de §9.240, y primera con coeficientes de orden total ≥7 transcritos de una tabla publicada en acceso abierto: los Ylj de la Tabla 1 de Pastorek et al. (J. Quant. Spectrosc. Radiat. Transf. 2021, DOI 10.1016/j.jqsrt.2021.107521; PDF abierto en UCL Discovery), columna Our value, 31 términos con l+j≤9 (incluidos Y(9,0), Y(8,0), Y(7,1) no nulos). Transcripción literal sin ajuste; los 13 términos de orden total ≤8 no publicados en la tabla se suministran como 0,0 (truncamiento declarado de la fuente). Validación cruzada medida en la generación: la suma completa reproduce los niveles Li2015 de ExoMol (ya integrados en forma truncada en §9.196-§9.197) con residuo máximo 0,0169 cm-1 en v≤9/J≤40 (410 niveles), conservado en la procedencia; en suite, R(0) contra E(1,1)=2147,0811 cm-1 transcrito de Li2015. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y ≥7 fuera de HCl/CO. Sin operaciones nuevas (332); suite 76 ficheros / 1110 tests, exit 0.

# 9.248 HF y DF completos Dunham (41 Yij de Horiai-Uehara 2011) (rama `física`, 2026-12-14)

Tercera y cuarta especies en la op Dunham completo de §9.240, con los 41 Yij transcritos de la Tabla 4 de Horiai y Uehara (Chem. Phys. 2011, DOI 10.1016/j.chemphys.2010.12.011; PDF abierto en el repositorio de la Universidad Josai), incluidos sus factores de escala 10^-n impresos, sin ajuste; los terminos Ylj no publicados en la tabla se suministran como 0,0 (declarado). La tabla llega a orden total 11 (Y(0,11)/Y(1,9) no nulos), pero la op consume hasta orden total 8. Validación: HF contra los niveles Coxon-Hajig ya integrados (residuo máximo 0,00125 cm-1 en v≤4/J≤20, medido); DF contra la Tabla 5 del mismo artículo (G(1)-G(0) reproducido a 1,8e-6 cm-1, medido). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y ≥7 fuera de HCl/CO/HF/DF. Sin operaciones nuevas (332); suite 76 ficheros / 1114 tests, exit 0.

# 9.249 Tabla Uij de NaCl (Cabezas et al. 2016) sin integracion por validacion cruzada insuficiente (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se obtiene y prueba la Tabla 5 de Cabezas et al. (ApJ 825:150, 2016, DOI 10.3847/0004-637X/825/2/150; PDF abierto en IOP), con los coeficientes masa-independientes Uij de NaCl y los terminos BOB Delta01(Cl)/Delta02(Cl). Convertidos a Yij para Na35Cl con la formula de Watson del propio articulo (mu=13,870686 amu de la Tabla 9), la suma completa reproduce el spot rotacional (0,1) de Barton a 5e-6 cm-1, pero los spots vibracionales quedan a 0,28-0,59 cm-1 de los niveles Barton ya integrados (ambas lecturas posibles de U30 en el texto extraido, 0.030804 y 0.30804, probadas; mejor dominio v<=4/J<=20 con residuo maximo 0,69 cm-1): por debajo del estandar de validacion de las especies integradas, no se integra. Los suplementos de IOP son line lists (Tablas 6-8), no Yij masa-dependientes convertidos. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie quedo validada en esta wave; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1114 tests, exit 0.

# 9.250 NaCl completo Dunham (Uij de Cabezas et al. 2016 convertidos) (rama `física`, 2026-12-14)

Resolución de §9.249: la conversión Watson de la Tabla 5 de Cabezas et al. (ApJ 825:150, 2016) era correcta; el desacuerdo con los estados Barton era de modelo (PEF de Barton 2014 frente al ajuste Dunham a líneas de Cabezas). Con U30=0,30804 (lectura corregida de la tabla), la suma completa reproduce las líneas calculadas del propio artículo (Tabla 12, banda 1-0: errores ≤0,0007 cm-1; Tabla 7, espaciados J=1-0 v≤8: ≤3e-6 cm-1; medido en la generación). Se integra el NaCl 23Na35Cl en la op Dunham completo con los 23 Yij convertidos (Uij This Work + BOB Delta01/Delta02(Cl), mu de la Tabla 9 del artículo), sin ajuste; los términos no publicados van a 0,0 declarados. Validación en suite: R(0) contra la línea observada 1-0 J=1-0 de la Tabla 12 (361,5828 cm-1). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1116 tests, exit 0.

# 9.251 Busqueda de tablas Dunham >=7 para KCl/LiH/SiO en acceso abierto (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.249 con busquedas OpenAlex OA para KCl, LiH y SiO. Para KCl, el candidato Barton et al. 2014 (MNRAS, NaCl/KCl) devuelve HTTP 403 en el PDF de Oxford Academic y no se localiza otra tabla Dunham en los resultados principales. Para LiH, el capitulo abierto de la Universidad Josai (2012, analisis no-BO) se descarga completo, pero no reproduce ninguna tabla numerica Yij de LiH (describe el analisis de Uehara-Ogilvie y remite a el; sin valores 1405/1359 en el texto). Para SiO no aparece ninguna tabla Dunham en los resultados OA principales. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.252 Referencia Uehara-Ogilvie 2001 de LiH identificada, sin texto abierto (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.251 identificando la fuente primaria citada por el capitulo Josai 2012 como ref. [8]: Uehara y Ogilvie, Evaluation of Expansion Coefficients from Optimal Fitting Parameters for the Analysis of Spectra of Diatomic Molecules and an Application to LiH, J. Mol. Spectrosc. 207(2), 143-152 (2001), DOI 10.1006/jmsp.2001.8333 (via Crossref). El texto completo no se obtuvo por vias abiertas el 2026-12-14: OpenAlex no registra copia OA (solo el capitulo Josai ya consultado en §9.251), los enlaces TDM de Elsevier devuelven HTTP 400 sin clave de API y el DOI resuelve solo a la cita Crossref. Sin la tabla de parametros/Yij de LiH no se integra nada. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.253 Copia Josai/CORE del Uehara-Ogilvie 2001 de LiH no obtenida (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.252 buscando copia en el repositorio Josai que alojo el Chem. Phys. 2011 de los mismos autores. El registro OpenAlex del DOI 10.1006/jmsp.2001.8333 declara acceso cerrado sin repositorio con texto completo (solo DOI y PubMed); la busqueda por titulo exacto en CORE devuelve el propio articulo como primer resultado pero sin URL de descarga y con fullText no disponible para usuarios publicos de la API; Zenodo no devuelve copia relevante. Conclusion acotada: la tabla de Uehara-Ogilvie 2001 de LiH sigue sin obtenerse en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.254 Busqueda de tablas Dunham >=7 OA para CS/SiS/PN (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.251 con consultas OpenAlex OA para CS, SiS y PN. Ninguna devuelve una tabla Dunham en los resultados principales. El candidato mas cercano, el estudio computacional JCTC 2025 sobre factores g vibracionales/rotacionales de LiH, LiF, CO, CS, SiO y otros (PDF abierto en curis.ku.dk, descargado y extraido: 33 paginas), no contiene tabla Ylj alguna (Dunham aparece una sola vez, en las referencias). Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.255 Repositorio Josai sin copia del Uehara-Ogilvie 2001 y sin tablas LiF/BF OA (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.253 con dos vias nuevas. (1) Repositorio Josai (libir.josai.ac.jp, que alojo el Chem. Phys. 2011 de los mismos autores): sus endpoints OAI y de descubrimiento devuelven HTTP 404 y la busqueda simple ensayada devuelve la pagina de error del repositorio; el registro OpenAlex del DOI 10.1006/jmsp.2001.8333 solo lista DOI y PubMed, sin localizacion Josai. (2) Consultas OpenAlex OA para LiF y BF: ningun resultado principal es una tabla Dunham utilizable (revisiones, baterias y otros temas ajenos). Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; la fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.256 Busqueda de tabla Dunham/Uij de KCl en acceso abierto (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.249 buscando el analogo de Cabezas et al. 2016 para KCl (mismo grupo, CAB/Valladolid) y tablas Dunham de KCl en OpenAlex OA. Las consultas (Dunham coefficients potassium chloride KCl Cabezas; mass-independent Dunham KCl; Cabezas Cernicharo potassium chloride spectroscopy) no devuelven ningun articulo con tabla Dunham/Uij de KCl en los resultados principales (el unico trabajo espectroscopico del grupo sobre haluros alcalinos localizado sigue siendo el de NaCl de §9.249-§9.250). Conclusion acotada: ninguna tabla Dunham >=7 de KCl se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.257 Busqueda de tablas Dunham >=7 OA para CS/MgO/BeO (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.256 con consultas OpenAlex OA para CS, MgO y BeO y una consulta Zenodo de datasets Dunham. Ningun resultado principal es una tabla Dunham Ylj utilizable: para CS aparecen tesis y articulos espectroscopicos sin tabla de coeficientes en los resultados principales; para MgO y BeO los resultados son ajenos al tema (materiales, plasmas, termodinamica); la consulta Zenodo devuelve resultados por colision de nombre (Dunham como apellido/proyecto) sin ningun dataset de coeficientes. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.258 Tesis 1966 de LiF/NaF/KCl y busqueda OA de LiF/SiO sin tabla Ylj (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.257. La tesis OA de Hollowell (UCRL-17019, 1966) sobre LiF/NaF/KCl se descarga completa (74 paginas, eScholarship), pero su texto extraido es OCR de escaneo con tablas y formulas degradadas (constantes espectroscopicas tradicionales por tablas XIII-XVI, sin tabla Ylj completa legible): no es transcripcion fiable para la op completo. Las consultas OpenAlex OA para LiF y SiO no devuelven ninguna tabla Dunham utilizable en los resultados principales. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.259 Busqueda de tablas Dunham >=7 OA para C2/IBr/H2 (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.258 con consultas OpenAlex OA para C2 (bandas Swan), IBr (interhalogeno) y H2 (coeficientes Yij). Ningun resultado principal es una tabla Dunham Ylj utilizable: para C2 aparece una revision de dicarbon en PMC y estudios de bandas/multipletes ajenos al fundamento; para IBr solo dos resultados ajenos; para H2, el modelo algebraico de 1982 y resultados sin tabla. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.260 Busqueda de tablas Dunham >=7 OA para SrO/BaO/CaO y copia DalSpace del Uehara-Ogilvie (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.259 con consultas OpenAlex OA para SrO, BaO y CaO (ningun resultado principal es una tabla Dunham utilizable: heterestructuras, suelos, plasmas y biomedicina), la busqueda en el repositorio DalSpace de Dalhousie (universidad de Ogilvie) para el articulo de 2001, que devuelve la pagina-desafio antibot de Anubis sin contenido descargable, y un reintento a Semantic Scholar por DOI que sigue devolviendo HTTP 429. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.261 Tabla Dunham de KCl (Barton 2014, arXiv) sin terminos >=7 (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.256 obteniendo por fin el texto de Barton et al. 2014 (ExoMol V, arXiv:1403.7952, PDF abierto tras el 403 de Oxford Academic en §9.251). Su Tabla 2 lista las constantes Dunham Yij de KCl X1Sigma+ (This Work: 15 terminos, de Y01 a Y41/Y30), pero el orden total maximo presente es 5 (Y41, Y23): no hay terminos >=7 que explotar, y el KCl ya esta integrado por ajuste por etapas sobre los mismos estados Barton en §9.209 (residuo 0,035 cm-1). Conclusion acotada: la tabla de KCl obtenida no aporta coeficientes >=7 ni mejora la integracion existente; nada se integra en esta wave. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.262 Busqueda de tablas Dunham >=7 OA para GeO/SnO y Uij de KCl (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.261 con consultas OpenAlex OA para GeO, SnO y un posible trabajo Uij de KCl del grupo Cabezas-Cernicharo (analogo al de NaCl de §9.249-§9.250). Ningun resultado principal es una tabla Dunham utilizable: para GeO aparecen tesis de espectroscopia FT y el estudio JCTC ya medido en §9.254; para SnO, el espectro rotacional de microondas de 1967 (De Gruyter) sin tabla Ylj en los resultados; y ninguna consulta devuelve un articulo Uij/Dunham de KCl del grupo. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.263 Busqueda de tablas Dunham >=7 OA para ZnO/CuH/RbCl y generica Yij (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.262 con consultas OpenAlex OA para ZnO, CuH y RbCl y una consulta generica de tablas Yij. Ningun resultado principal es una tabla Dunham utilizable: para ZnO aparecen materiales y oceanografia; para CuH, tesis espectroscopicas sin tabla en los resultados principales; para RbCl, un trabajo de 1967 sobre espectros Stark de RbF/RbCl/CsF/CsCl/NaI sin tabla Ylj en el registro; y la consulta generica solo devuelve el modelo algebraico de 1982 ya medido en §9.259 y resultados ajenos. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.264 Busqueda de tablas Dunham >=7 OA para SeO/CdO/ICl (rama `física`, 2026-12-14)

Sin cambio de codigo ni de veredictos: se amplia §9.263 con consultas OpenAlex OA para SeO, CdO e ICl. Ningun resultado principal es una tabla Dunham utilizable: para SeO solo una tesis de Dalhousie tras el mismo anti-bot de §9.255 y resultados ajenos; para CdO, fisioquimica de materiales y metales pesados; para ICl, un resumen de congreso sobre el sistema A-X y resultados ajenos. Conclusion acotada: ninguna tabla Dunham >=7 de otra especie se obtuvo en texto fiable por vias abiertas el 2026-12-14; nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1116 tests, exit 0.

# 9.265 LiF desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra una especie nueva: el LiF 7Li19F en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (7Li-19F__MoLLIST.states, Zenodo 5717001; dataset Bernath segun el .def del registro). Es la via fiable para LiF tras el OCR inutilizable de la tesis de 1966 (§9.258). Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,1646 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (24,37 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=896,97 cm-1 transcrito del fichero. En la misma comprobacion se localizaron los ficheros MoLLIST de NaF, KF, LiCl, AlF y AlCl (Zenodo 5717027, 5716985, 5716994, 5716926 y 5716922), no integrados aun. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1118 tests, exit 0.

# 9.266 NaF desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra otra especie: el NaF 23Na19F en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (23Na-19F__MoLLIST.states, Zenodo 5717027), localizado en §9.265 y aun no integrado entonces. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤10 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0220 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (1,47 cm-1 medidos en v≤9/J≤40 con este ajuste; el ajuste estandar v≤9/J≤40 da 0,53 cm-1). Validacion a traves del motor: R(0) contra E(1,1)=529,4274 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies (KF/LiCl/AlF/AlCl MoLLIST aun localizados sin integrar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1120 tests, exit 0.

# 9.267 KF desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra otra especie: el KF 39K19F en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (39K-19F__MoLLIST.states, Zenodo 5716985), localizado en §9.265. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤10 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,1491 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (3,39 cm-1 medidos en todo el fichero v≤10/J≤110 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=421,945699 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies (LiCl/AlF/AlCl MoLLIST aun localizados sin integrar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1122 tests, exit 0.

# 9.268 LiCl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra otra especie: el LiCl 7Li35Cl en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (7Li-35Cl__MoLLIST.states, Zenodo 5716994), localizado en §9.265. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0397 cm-1. El ajuste estandar v≤9/J≤40 da 1,02 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (10,68 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=635,464 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies (AlF/AlCl MoLLIST aun localizados sin integrar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1124 tests, exit 0.

# 9.269 AlF desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra otra especie: el AlF 27Al19F en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (27Al-19F__MoLLIST.states, Zenodo 5716926), localizado en §9.265. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0156 cm-1. El ajuste estandar v≤9/J≤40 da 0,38 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (1,47 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=793,77781 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies (AlCl MoLLIST aun localizado sin integrar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1126 tests, exit 0.

# 9.270 AlCl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra otra especie: el AlCl 27Al35Cl en su estado fundamental X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (27Al-35Cl__MoLLIST.states, Zenodo 5716922), localizado en §9.265. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0971 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (1553,85 cm-1 medidos en todo el fichero v≤11/J≤201 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=478,07739 cm-1 transcrito del fichero. Con AlCl queda agotada la lista MoLLIST localizada en §9.265 (LiF, NaF, KF, LiCl, AlF, AlCl integrados en §9.265-§9.270). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1128 tests, exit 0.

# 9.271 41KF desde ExoMol MoLLIST a cuarto orden (rama `física`, 2026-12-14)

En esta wave se comprobo primero la via >=7 localizada en §9.265: los PDF de Illinois de PtS y CH+ son abstracts de congreso de una pagina sin ninguna tabla de coeficientes (sin Yij/Uij legibles), y BH, HBr y ZrO no tienen fichero de estados en Zenodo (0 registros por slug exacto; la pagina ExoMol de BH/ZrO no enlaza dataset). Nada integrable por esa via. Se integra en cambio el isotopologo 41K19F en X1Sigma+ desde el fichero MoLLIST (41K-19F__MoLLIST.states, Zenodo 5716988), distinto del 39K19F de §9.267. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤10 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,1454 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (27,00 cm-1 medidos en todo el fichero v≤10/J≤109 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=418,592989 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1130 tests, exit 0.

# 9.272 7Li37Cl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra el isotopologo 7Li37Cl en X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (7Li-37Cl__MoLLIST.states, Zenodo 5716997), distinto del 7Li35Cl de §9.268. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0408 cm-1. El ajuste estandar v≤9/J≤40 da 1,00 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (27,59 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=632,623 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1132 tests, exit 0.

# 9.273 27Al37Cl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra el isotopologo 27Al37Cl en X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (27Al-37Cl__MoLLIST.states, Zenodo 5716924), distinto del 27Al35Cl de §9.270. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0925 cm-1. Fuera del dominio la expansion no representa los niveles MoLLIST (4669,99 cm-1 medidos en todo el fichero v≤11/J≤201 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=472,46447 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1134 tests, exit 0.

# 9.274 6Li19F desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra el isotopologo 6Li19F en X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (6Li-19F__MoLLIST.states, Zenodo 5716999), distinto del 7Li19F de §9.265; la consulta Zenodo de §9.271 habia devuelto HTTP 500 y al reintentar en esta wave el registro aparece con su fichero de estados. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,2199 cm-1. El ajuste estandar v≤9/J≤40 da 5,57 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (11,86 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=949,066 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1136 tests, exit 0.

# 9.275 6Li35Cl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra el isotopologo 6Li35Cl en X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (6Li-35Cl__MoLLIST.states, Zenodo 5716990), distinto del 7Li35Cl de §9.268. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0542 cm-1. El ajuste estandar v≤9/J≤40 da 1,35 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (23,81 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=677,538 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1138 tests, exit 0.

# 9.276 6Li37Cl desde ExoMol MoLLIST a cuarto orden con dominio declarado (rama `física`, 2026-12-14)

Se integra el isotopologo 6Li37Cl en X1Sigma+ desde el fichero de estados MoLLIST de ExoMol (6Li-37Cl__MoLLIST.states, Zenodo 5716992), distinto del 7Li37Cl de §9.272. Ajuste por etapas a cuarto orden con dominio declarado (vibracional Chebyshev grado 5 sobre v≤11 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0547 cm-1. El ajuste estandar v≤9/J≤40 da 1,32 cm-1 y no se acepta como dominio. Fuera del dominio la expansion no representa los niveles MoLLIST (9,55 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=674,88 cm-1 transcrito del fichero. Con este isotopologo quedan integrados los cuatro de LiCl (6/7Li x 35/37Cl: §9.268, §9.272, §9.275, §9.276) y los dos de LiF (§9.265, §9.274). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1140 tests, exit 0.

# 9.277 13CO desde ExoMol Li2015 a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 13C16O en X1Sigma+ desde el fichero de estados Li2015 de ExoMol (13C-16O__Li2015.states, Zenodo 5716776), distinto del 12C16O integrado en §9.196 con el mismo dataset. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0202 cm-1. Fuera del dominio la expansion no representa los niveles Li2015 (1037,87 cm-1 medidos en todo el fichero v≤41/J≤151 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=2099,7101 cm-1 transcrito del fichero. En la misma busqueda se localizaron otros isotopologos Li2015/EBJT/LiTY aun no integrados (12C18O, 25/26Mg16O, 24Mg18O, 29/30Si16O, 28Si18O). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13CO se integra solo a cuarto orden; su sexto orden y el completo quedan fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1142 tests, exit 0.

# 9.278 12C18O desde ExoMol Li2015 a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 12C18O en X1Sigma+ desde el fichero de estados Li2015 de ExoMol (12C-18O__Li2015.states, Zenodo 5716774; etiqueta de estado 53 en el fichero, unica en sus 6383 niveles), distinto del 12C16O de §9.196 y del 13C16O de §9.277. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0203 cm-1. Fuera del dominio la expansion no representa los niveles Li2015 (355,63 cm-1 medidos en todo el fichero v≤41/J≤151 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=2095,751 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies localizados sin integrar (MgO/SiO) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 12C18O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1144 tests, exit 0.

# 9.279 25Mg16O desde ExoMol LiTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 25Mg16O en X1Sigma+ desde el fichero de estados LiTY de ExoMol (25Mg-16O__LiTY.states, Zenodo 5716740; fichero extendido de 12 columnas con varios estados electronicos, se usan solo los 14225 niveles X1Sigma+), distinto del 24Mg16O de §9.205. Ajuste por etapas a cuarto orden con dominio bajo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,1262 cm-1. El nivel v=6 del fichero esta perturbado (salto visible en las diferencias J=0: 728,69 a 710,50 y 745,91 cm-1) y queda fuera del ajuste vibracional, como en el isotopologo principal (§9.205); los ajustes con v≤6 o mas en la fase vibracional degradan el dominio a >1 cm-1. Fuera del dominio la expansion no representa LiTY (219,29 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=769,703463 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (26Mg16O, 24Mg18O, SiO isotopologos) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1146 tests, exit 0.

# 9.280 26Mg16O desde ExoMol LiTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 26Mg16O en X1Sigma+ desde el fichero extendido LiTY de ExoMol (26Mg-16O__LiTY.states, Zenodo 5716742; se usan solo los 14471 niveles X1Sigma+), distinto del 24Mg16O de §9.205 y del 25Mg16O de §9.279. Ajuste por etapas a cuarto orden con dominio bajo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0992 cm-1. El nivel v=6 esta perturbado (diferencias J=0: 724,28 a 710,13 y 736,30 cm-1) y queda fuera del ajuste vibracional, como en los demas isotopologos MgO. Fuera del dominio la expansion no representa LiTY (191,00 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=763,98749 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (24Mg18O, SiO) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1148 tests, exit 0.

# 9.281 24Mg18O desde ExoMol LiTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 24Mg18O en X1Sigma+ desde el fichero extendido LiTY de ExoMol (24Mg-18O__LiTY.states, Zenodo 5716737; se usan solo los 14521 niveles X1Sigma+), distinto del 24Mg16O de §9.205. Ajuste por etapas a cuarto orden con dominio bajo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional v≤4/J≤20), residuo maximo en dominio de 0,0921 cm-1. El nivel v=6 esta perturbado (diferencias J=0: 722,84 a 709,65 y 733,75 cm-1) y queda fuera del ajuste vibracional, como en los demas isotopologos MgO. Fuera del dominio la expansion no representa LiTY (184,83 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=762,161468 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (SiO) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl. Sin operaciones nuevas (332); suite 76 ficheros / 1150 tests, exit 0.

# 9.282 29Si16O desde ExoMol EBJT a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 29Si16O en X1Sigma+ desde el fichero de estados EBJT de ExoMol (29Si-16O__EBJT.states, Zenodo 5716750; 6 columnas con v en el ultimo token), distinto del 28Si16O integrado en §9.203 con el mismo dataset. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0511 cm-1, como el isotopologo principal (0,052). Fuera del dominio la expansion no representa los niveles EBJT (3767061,63 cm-1 medidos en todo el fichero v≤95/J≤410 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1223,372591 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (30Si16O, 28Si18O) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 29Si16O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1152 tests, exit 0.

# 9.283 30Si16O desde ExoMol EBJT a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 30Si16O en X1Sigma+ desde el fichero de estados EBJT de ExoMol (30Si-16O__EBJT.states, Zenodo 5716752; 6 columnas con v en el ultimo token), distinto del 28Si16O de §9.203 y del 29Si16O de §9.282. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0500 cm-1. Fuera del dominio la expansion no representa los niveles EBJT (3155462,10 cm-1 medidos en todo el fichero v≤96/J≤413 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1216,173673 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (28Si18O) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 30Si16O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1154 tests, exit 0.

# 9.284 28Si18O desde ExoMol EBJT a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 28Si18O en X1Sigma+ desde el fichero de estados EBJT de ExoMol (28Si-18O__EBJT.states, Zenodo 5716748; 6 columnas con v en el ultimo token), distinto del 28Si16O de §9.203. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0453 cm-1. Fuera del dominio la expansion no representa los niveles EBJT (2502850,59 cm-1 medidos en todo el fichero v≤98/J≤423 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1187,010228 cm-1 transcrito del fichero. Con este isotopologo quedan integrados los cuatro localizados en §9.277 de las familias EBJT/LiTY/Li2015 (CO 13/18, MgO 25/26/18O, SiO 29/30/18O) salvo los cruces restantes no localizados en Zenodo por slug exacto en aquella busqueda. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos/especies sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 28Si18O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1156 tests, exit 0.

# 9.285 13C18O desde ExoMol Li2015 a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 13C18O en X1Sigma+ desde el fichero de estados Li2015 de ExoMol (13C-18O__Li2015.states, Zenodo 5716780; etiqueta de estado 55), distinto del 12C16O de §9.196, del 13C16O de §9.277 y del 12C18O de §9.278. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0176 cm-1. Fuera del dominio la expansion no representa los niveles Li2015 (518,70 cm-1 medidos en todo el fichero v≤41/J≤151 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=2047,1543 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos cruzados sin comprobar/integrar (29/30Si18O, 25/26Mg18O aun no consultados por slug exacto en esta wave) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C18O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1158 tests, exit 0.

# 9.286 12C17O desde ExoMol Li2015 a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Primero se comprobaron por slug exacto en Zenodo los isotopologos cruzados sugeridos 29Si-18O, 30Si-18O, 25Mg-18O y 26Mg-18O: los cuatro devuelven 0 registros (2026-12-15). Se amplio la busqueda a otros slugs exactos y aparecieron 13C-17O, isotopologos JnK de CS, UCTY de SiS, 31P-15N, 24Mg-17O y 28Si-17O con fichero de estados (no integrados aun; 40Ca-18O, 42Ca-16O y 45Sc-2H devuelven 0). Se integra el 12C17O en X1Sigma+ desde Li2015 (12C-17O__Li2015.states, Zenodo 5722864; etiqueta de estado 54), distinto del 12C16O de §9.196. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0216 cm-1. Fuera del dominio la expansion no representa los niveles Li2015 (413,84 cm-1 medidos en todo el fichero v≤41/J≤151 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=2120,0092 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (13C17O, CS/SiS/PN, 24Mg17O, 28Si17O) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 12C17O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1160 tests, exit 0.

# 9.287 13C17O desde ExoMol Li2015 a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 13C17O en X1Sigma+ desde el fichero de estados Li2015 de ExoMol (13C-17O__Li2015.states, Zenodo 5716778; etiqueta de estado 56), localizado en §9.286, distinto del 12C16O de §9.196. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0190 cm-1. Fuera del dominio la expansion no representa los niveles Li2015 (755,31 cm-1 medidos en todo el fichero v≤41/J≤151 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=2071,9994 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (CS/SiS/PN, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C17O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1162 tests, exit 0.

# 9.288 13C32S desde ExoMol JnK a cuarto orden con dominio minimo declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 13C32S en X1Sigma+ desde el fichero de estados JnK de ExoMol (13C-32S__JnK.states, Zenodo 5716952), localizado en §9.286, distinto del 12C32S de §9.202 (que admitia el dominio estandar v≤9/J≤40 con 0,063 cm-1). Este isotopologo presenta una perturbacion localizada en v=1 (Bv anomalo: 0,7841 frente a 0,7531 en v=0, medido de E(v,1)-E(v,0)): el ajuste estandar da 0,56 cm-1 y no se acepta. Se integra con dominio minimo declarado (vibracional Chebyshev grado 5 sobre v≤5 a J=0; rotacional v≤1/J≤40), residuo maximo en dominio de 0,0725 cm-1, con tolerancia de test 0,05 cm-1 documentada (precedente CaO). Fuera del dominio la expansion no representa JnK (0,57 cm-1 medidos en v≤9/J≤40 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1237,884152 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (12C34S, CS/SiS/PN restantes, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C32S se integra solo a cuarto orden y solo en su dominio minimo; sexto/completo fuera). Sin operaciones nuevas (332); suite 76 ficheros / 1164 tests, exit 0.

# 9.289 12C34S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 12C34S en X1Sigma+ desde el fichero de estados JnK de ExoMol (12C-34S__JnK.states, Zenodo 5716948), medido en §9.288 al descartar el 13C32S estandar, distinto del 12C32S de §9.202. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0495 cm-1. Fuera del dominio la expansion no representa los niveles JnK (5565,34 cm-1 medidos en todo el fichero v≤49/J≤258 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1263,622624 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (SiS/PN, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 12C34S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1166 tests, exit 0.

# 9.290 29Si32S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 29Si32S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (29Si-32S__UCTY.states, Zenodo 5717045; 5 columnas), localizado en §9.286, distinto del 28Si32S integrado en §9.201 con el mismo dataset. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0061 cm-1, como el isotopologo principal (0,0064). Fuera del dominio la expansion no representa los niveles UCTY (2073,42 cm-1 medidos en todo el fichero v≤42/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=738,234945 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (30Si32S, 28Si34S, PN, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 29Si32S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1168 tests, exit 0.

# 9.291 30Si32S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 30Si32S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (30Si-32S__UCTY.states, Zenodo 5717053; 5 columnas), localizado en §9.286, distinto del 28Si32S de §9.201 y del 29Si32S de §9.290. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0058 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (1607,51 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=731,802845 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (28Si34S, PN, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 30Si32S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1170 tests, exit 0.

# 9.292 28Si34S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 28Si34S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (28Si-34S__UCTY.states, Zenodo 5717041; 5 columnas), localizado en §9.286, distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0060 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (945,63 cm-1 medidos en todo el fichero v≤42/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=734,855522 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (PN, 24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 28Si34S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1172 tests, exit 0.

# 9.293 31P15N desde ExoMol YYLT a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 31P15N en X1Sigma+ desde el fichero de estados YYLT de ExoMol (31P-15N__YYLT.states, Zenodo 5717033; 6 columnas con v en el ultimo token), localizado en §9.286, distinto del 31P14N integrado en §9.204 con el mismo dataset. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,2825 cm-1, comparable al isotopologo principal (0,314). Fuera del dominio la expansion no representa los niveles YYLT (1267336,15 cm-1 medidos en todo el fichero v≤68/J≤366 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1294,309437 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos localizados sin integrar (24Mg17O, 28Si17O de §9.286) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 31P15N se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1174 tests, exit 0.

# 9.294 28Si17O desde ExoMol EBJT (y exclusion medida del 24Mg17O) (rama `física`, 2026-12-15)

Primero: el fichero LiTY del 24Mg17O (Zenodo 5716735) NO se integra: sus 14521 niveles X1Sigma+ son identicos, nivel a nivel, a los del 24Mg18O ya integrado en §9.281 (Zenodo 5716737), verificado por comparacion directa de ambas listas (E,J,v); los ficheros completos difieren en md5 (d4f27f6c... frente a d7fd5ae8...) pero el subconjunto X es el mismo, fisicamente imposible entre isotopologos 17O/18O. Integrarlo duplicaria los coeficientes del 18O con otra etiqueta: queda excluido con esta evidencia. Se integra en su lugar el 28Si17O en X1Sigma+ desde EBJT (28Si-17O__EBJT.states, Zenodo 5716746; 6 columnas con v en el ultimo token), localizado en §9.286, distinto del 28Si16O de §9.203. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0486 cm-1. Fuera del dominio la expansion no representa los niveles EBJT (3048558,69 cm-1 medidos en todo el fichero v≤97/J≤416 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1207,893465 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin fuente fiable localizada y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 28Si17O se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1176 tests, exit 0.

# 9.295 13C34S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se comprobaron primero por slug exacto en Zenodo los isotopologos cruzados 29Si-17O, 30Si-17O, 25Mg-17O y 26Mg-17O: los cuatro devuelven 0 registros (2026-12-15); quedan sin comprobar en esa lista 29Si-34S, 30Si-34S, 44Ca-16O, 48Ca-16O y los LiH/LiD con 6Li. El siguiente slug, 13C-34S, si tiene registro con fichero de estados, y se integra el 13C34S en X1Sigma+ desde JnK (13C-34S__JnK.states, Zenodo 5716956; 6 columnas con v en el ultimo token), distinto del 12C32S de §9.202. A diferencia del 13C32S perturbado (§9.288), este isotopologo cruzado admite el ajuste estandar: vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40, residuo maximo en dominio de 0,0402 cm-1. Fuera del dominio la expansion no representa los niveles JnK (1435,90 cm-1 medidos en todo el fichero v≤49/J≤258 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1227,380294 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar/fuente fiable localizada y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C34S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1178 tests, exit 0.

# 9.296 29Si34S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 29Si34S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (29Si-34S__UCTY.states, Zenodo 5717049; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0057 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (102,18 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=727,913536 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar en la lista de §9.295 (30Si-34S, 44Ca-16O, 48Ca-16O, variantes LiH/LiD) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 29Si34S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1180 tests, exit 0.

# 9.297 30Si34S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 30Si34S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (30Si-34S__UCTY.states, Zenodo 5717057; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0055 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (235,06 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=721,387691 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista de §9.295 (44Ca-16O, 48Ca-16O, variantes LiH/LiD con 6Li) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 30Si34S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1182 tests, exit 0.

# 9.298 12C36S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se comprobaron primero por slug exacto en Zenodo los restantes de la lista de §9.295: 44Ca-16O, 48Ca-16O, 6Li-1H, 7Li-2H y 6Li-2H devuelven 0 registros (2026-12-15); un lote adicional exacto (43Ca-16O, 46Ca-16O, 40Ca-17O, 42Ca-18O, 44Ca-18O, 23Na-3H) tambien devuelve 0 en todos los casos, y en ese mismo lote aparecen 12C-36S y 28Si-36S con fichero de estados. Se integra el 12C36S en X1Sigma+ desde JnK (12C-36S__JnK.states, Zenodo 5716950; 6 columnas con v en el ultimo token), distinto del 12C32S de §9.202. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0481 cm-1. Fuera del dominio la expansion no representa los niveles JnK (6047,28 cm-1 medidos en todo el fichero v≤49/J≤258 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1254,502866 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin fuente localizada en las busquedas acotadas (queda localizado sin integrar el 28Si36S de esta wave) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 12C36S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1184 tests, exit 0.

# 9.299 28Si36S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 28Si36S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (28Si-36S__UCTY.states, Zenodo 5717043; 5 columnas), localizado en §9.298, distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0056 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (2020,51 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=725,62849 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 28Si36S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1186 tests, exit 0.

# 9.300 12C33S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 12C33S en X1Sigma+ desde el fichero de estados JnK de ExoMol (12C-33S__JnK.states, Zenodo 5716946; 6 columnas con v en el ultimo token), distinto del 12C32S de §9.202. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0506 cm-1. Fuera del dominio la expansion no representa los niveles JnK (3915,83 cm-1 medidos en todo el fichero v≤49/J≤258 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1268,552617 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar/fuente localizada en las busquedas acotadas (restan por consultar en la lista de §9.295 los slugs 13C-33S, 13C-36S, 29Si-36S y 30Si-36S, no consultados en esta wave al aparecer el 12C-33S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 12C33S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1188 tests, exit 0.

# 9.301 13C33S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 13C33S en X1Sigma+ desde el fichero de estados JnK de ExoMol (13C-33S__JnK.states, Zenodo 5716954; 6 columnas con v en el ultimo token), distinto del 12C32S de §9.202. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0411 cm-1. Fuera del dominio la expansion no representa los niveles JnK (5015,63 cm-1 medidos en todo el fichero v≤49/J≤258 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1232,459184 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista de §9.295 (13C-36S, 29Si-36S, 30Si-36S, no consultados en esta wave al aparecer el 13C-33S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C33S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1190 tests, exit 0.

# 9.302 13C36S desde ExoMol JnK a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 13C36S en X1Sigma+ desde el fichero de estados JnK de ExoMol (13C-36S__JnK.states, Zenodo 5716958; 6 columnas con v en el ultimo token), distinto del 12C32S de §9.202. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0370 cm-1. Fuera del dominio la expansion no representa los niveles JnK (1765,51 cm-1 medidos en todo el fichero v≤49/J≤259 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=1218,005836 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista de §9.295 (29Si-36S, 30Si-36S, no consultados en esta wave al aparecer el 13C-36S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 13C36S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1192 tests, exit 0.

# 9.303 29Si36S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 29Si36S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (29Si-36S__UCTY.states, Zenodo 5717051; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0054 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (1509,34 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=718,59574 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista de §9.295 (30Si-36S, no consultado en esta wave al aparecer el 29Si-36S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 29Si36S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1194 tests, exit 0.

# 9.304 30Si36S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo cruzado 30Si36S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (30Si-36S__UCTY.states, Zenodo 5717059; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0051 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (4377,67 cm-1 medidos en todo el fichero v≤44/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=711,982985 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 30Si36S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1196 tests, exit 0.

# 9.305 28Si33S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 28Si33S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (28Si-33S__UCTY.states, Zenodo 5717039; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0062 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (1311,03 cm-1 medidos en todo el fichero v≤42/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=739,822875 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista abierta en §9.305 (29Si-33S, 30Si-33S, no consultados en esta wave al aparecer el 28Si-33S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 28Si33S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1198 tests, exit 0.

# 9.306 29Si33S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 29Si33S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (29Si-33S__UCTY.states, Zenodo 5717047; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0059 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (693,19 cm-1 medidos en todo el fichero v≤42/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=732,928795 cm-1 transcrito del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin comprobar de la lista abierta en §9.305 (30Si-33S, no consultado en esta wave al aparecer el 29Si-33S en primer lugar) y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 29Si33S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1200 tests, exit 0.

# 9.307 30Si33S desde ExoMol UCTY a cuarto orden con dominio declarado (rama `física`, 2026-12-15)

Se integra el isotopologo 30Si33S en X1Sigma+ desde el fichero de estados UCTY de ExoMol (30Si-33S__UCTY.states, Zenodo 5717055; 5 columnas), distinto del 28Si32S de §9.201. Ajuste por etapas a cuarto orden con dominio estandar declarado (vibracional Chebyshev grado 5 sobre v≤12 a J=0; rotacional v≤9/J≤40), residuo maximo en dominio de 0,0056 cm-1. Fuera del dominio la expansion no representa los niveles UCTY (240,18 cm-1 medidos en todo el fichero v≤43/J≤257 con este ajuste). Validacion a traves del motor: R(0) contra E(1,1)=726,448854 cm-1 transcrito del fichero. Con este isotopologo quedan integrados los 12 cruzados SiS (28/29/30Si x 32/33/34/36S). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) con el hueco reducido a resto de isotopologos sin fuente localizada en las busquedas acotadas y ordenes ≥7 fuera de HCl/CO/HF/DF/NaCl (el 30Si33S se integra solo a cuarto orden; sexto y completo fuera de esta wave). Sin operaciones nuevas (332); suite 76 ficheros / 1202 tests, exit 0.

# 9.308 Busqueda acotada de tablas Dunham >=7 en acceso abierto (enumeracion OpenAlex/arXiv) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se reenumero la busqueda de tablas Dunham >=7 filtrando los 183 trabajos OA con Dunham en el titulo (OpenAlex) por coefficient/spectroscopic/molecular/vibrational (6 candidatos) y la consulta arXiv all:Dunham AND all:coefficients. Resultado medido: (1) El dataset Figshare de 2022 de coeficientes Dunham del OH es para el estado fundamental X2Pi (doblete, Hamiltoniano efectivo con spin-orbit), no integrable en las ops Dunham 1Sigma existentes: excluido por alcance, no por falta de texto. (2) El arXiv:2608.08912 de Rb2 tabula coeficientes Dunham del estado excitado B1Piu (Tabla 3); los del fundamental X1Sigmag+ se mantienen fijos desde su Ref. [26] y no se tabulan (solo se cita Y01~0,0224 cm-1): no hay tabla del fundamental en el texto OA obtenido. (3) El candidato de 2008 (Extraction of Dunham Coefficients from Murrell-Sorbie Parameters, De Gruyter) devuelve HTTP 202 con 0 bytes (desafio antibot) y OpenAlex confirma que ningun repositorio tiene el texto completo: no obtenido en texto fiable. Los demas candidatos ya estaban descartados o integrados (NaCl Cabezas §9.250; CO 2010 CyberLeninka 403 en §9.244-§9.246; radicales doblete/triplete ND/LiSr/KCa/TiO en la lista arXiv). Conclusion acotada: ninguna tabla Dunham >=7 nueva de una especie singlete sin ella se obtuvo en texto fiable en esta busqueda acotada (no exhaustiva); nada se integra. La fila 9.12.2 permanece Parcial-Cubierto (35/1/0). Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1202 tests, exit 0.

# 9.309 13CO a sexto orden desde Li2015 (extension del 13CO de §9.277) (rama `física`, 2026-12-15)

Se extiende el 13C16O ya integrado a cuarto orden en §9.277 con el ajuste a sexto orden del mismo fichero Li2015 (Zenodo 5716776), con el metodo del CO principal (§9.197): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0198 cm-1 (el CO principal a sexto orden: 0,0234). Fuera del dominio el modelo no representa el fichero (validado solo en v≤9/J≤40, como el principal). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2099,7101 cm-1 y nivel (3,5)=6265,9801 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13CO no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies sin fuente en busquedas acotadas. Sin operaciones nuevas (332); suite 76 ficheros / 1204 tests, exit 0.

# 9.310 12C18O a sexto orden desde Li2015 (extension del 12C18O de §9.278) (rama `física`, 2026-12-15)

Se extiende el 12C18O ya integrado a cuarto orden en §9.278 con el ajuste a sexto orden del mismo fichero Li2015 (Zenodo 5716774), con el metodo del CO principal (§9.197): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0207 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2095,751 cm-1 y nivel (3,5)=6254,2311 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C18O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1206 tests, exit 0.

# 9.311 13C18O a sexto orden desde Li2015 (extension del 13C18O de §9.285) (rama `física`, 2026-12-15)

Se extiende el 13C18O ya integrado a cuarto orden en §9.285 con el ajuste a sexto orden del mismo fichero Li2015 (Zenodo 5716780), con el metodo del CO principal (§9.197): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0171 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2047,1543 cm-1 y nivel (3,5)=6109,9978 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C18O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1208 tests, exit 0.

# 9.312 12C17O a sexto orden desde Li2015 (extension del 12C17O de §9.286) (rama `física`, 2026-12-15)

Se extiende el 12C17O ya integrado a cuarto orden en §9.286 con el ajuste a sexto orden del mismo fichero Li2015 (Zenodo 5722864), con el metodo del CO principal (§9.197): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0216 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2120,0092 cm-1 y nivel (3,5)=6326,2139 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C17O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1210 tests, exit 0.

# 9.313 13C17O a sexto orden desde Li2015 (extension del 13C17O de §9.287) (rama `física`, 2026-12-15)

Se extiende el 13C17O ya integrado a cuarto orden en §9.287 con el ajuste a sexto orden del mismo fichero Li2015 (Zenodo 5716778), con el metodo del CO principal (§9.197): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0187 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2071,9994 cm-1 y nivel (3,5)=6183,7423 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C17O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Con esta extension quedan a sexto orden los seis combinaciones CO (12/13C x 16/17/18O): principal (§9.197) y los cinco isotopologos (§9.309-§9.313). Sin operaciones nuevas (332); suite 76 ficheros / 1212 tests, exit 0.

# 9.314 12C34S a sexto orden desde JnK (extension del 12C34S de §9.289) (rama `física`, 2026-12-15)

Se extiende el 12C34S ya integrado a cuarto orden en §9.289 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716948), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0493 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1263,622624 cm-1 y nivel (3,5)=3771,411524 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C34S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1214 tests, exit 0.

# 9.315 13C34S a sexto orden desde JnK (extension del 13C34S de §9.295) (rama `física`, 2026-12-15)

Se extiende el 13C34S ya integrado a cuarto orden en §9.295 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716956), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0405 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1227,380294 cm-1 y nivel (3,5)=3663,812825 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C34S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1216 tests, exit 0.

# 9.316 12C33S a sexto orden desde JnK (extension del 12C33S de §9.300) (rama `física`, 2026-12-15)

Se extiende el 12C33S ya integrado a cuarto orden en §9.300 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716946), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0503 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1268,552617 cm-1 y nivel (3,5)=3786,046285 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C33S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1218 tests, exit 0.

# 9.317 13C33S a sexto orden desde JnK (extension del 13C33S de §9.301) (rama `física`, 2026-12-15)

Se extiende el 13C33S ya integrado a cuarto orden en §9.301 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716954), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0411 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1232,459184 cm-1 y nivel (3,5)=3678,894461 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C33S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1220 tests, exit 0.

# 9.318 12C36S a sexto orden desde JnK (extension del 12C36S de §9.298) (rama `física`, 2026-12-15)

Se extiende el 12C36S ya integrado a cuarto orden en §9.298 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716950), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0478 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1254,502866 cm-1 y nivel (3,5)=3744,337727 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C36S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1222 tests, exit 0.

# 9.319 13C36S a sexto orden desde JnK (extension del 13C36S de §9.302) (rama `física`, 2026-12-15)

Se extiende el 13C36S ya integrado a cuarto orden en §9.302 con el ajuste a sexto orden del mismo fichero JnK (Zenodo 5716958), con el metodo del CS principal (§9.202): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0386 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1218,005836 cm-1 y nivel (3,5)=3635,902588 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C36S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1224 tests, exit 0.

# 9.320 29Si32S a sexto orden desde UCTY (extension del 29Si32S de §9.290) (rama `física`, 2026-12-15)

Se extiende el 29Si32S ya integrado a cuarto orden en §9.290 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717045), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0061 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=738,234945 cm-1 y nivel (3,5)=2206,518278 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 29Si32S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1226 tests, exit 0.

# 9.321 30Si32S a sexto orden desde UCTY (extension del 30Si32S de §9.291) (rama `física`, 2026-12-15)

Se extiende el 30Si32S ya integrado a cuarto orden en §9.291 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717053), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0058 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=731,802845 cm-1 y nivel (3,5)=2187,365711 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 30Si32S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1228 tests, exit 0.

# 9.322 28Si34S a sexto orden desde UCTY (extension del 28Si34S de §9.292) (rama `física`, 2026-12-15)

Se extiende el 28Si34S ya integrado a cuarto orden en §9.292 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717041), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0060 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=734,855522 cm-1 y nivel (3,5)=2196,455564 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 28Si34S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1230 tests, exit 0.

# 9.323 29Si34S a sexto orden desde UCTY (extension del 29Si34S de §9.296) (rama `física`, 2026-12-15)

Se extiende el 29Si34S ya integrado a cuarto orden en §9.296 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717049), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0057 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=727,913536 cm-1 y nivel (3,5)=2175,783906 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 29Si34S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1232 tests, exit 0.

# 9.324 30Si34S a sexto orden desde UCTY (extension del 30Si34S de §9.297) (rama `física`, 2026-12-15)

Se extiende el 30Si34S ya integrado a cuarto orden en §9.297 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717057), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0054 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=721,387691 cm-1 y nivel (3,5)=2156,350113 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 30Si34S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1234 tests, exit 0.

# 9.325 28Si36S a sexto orden desde UCTY (extension del 28Si36S de §9.299) (rama `física`, 2026-12-15)

Se extiende el 28Si36S ya integrado a cuarto orden en §9.299 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717043), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0056 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=725,628490 cm-1 y nivel (3,5)=2168,979171 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 28Si36S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1236 tests, exit 0.

# 9.326 29Si36S a sexto orden desde UCTY (extension del 29Si36S de §9.303) (rama `física`, 2026-12-15)

Se extiende el 29Si36S ya integrado a cuarto orden en §9.303 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717051), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0054 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=718,595740 cm-1 y nivel (3,5)=2148,035227 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 29Si36S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1238 tests, exit 0.

# 9.327 30Si36S a sexto orden desde UCTY (extension del 30Si36S de §9.304) (rama `física`, 2026-12-15)

Se extiende el 30Si36S ya integrado a cuarto orden en §9.304 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717059), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0051 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=711,982985 cm-1 y nivel (3,5)=2128,340629 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 30Si36S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1240 tests, exit 0.

# 9.328 28Si33S a sexto orden desde UCTY (extension del 28Si33S de §9.305) (rama `física`, 2026-12-15)

Se extiende el 28Si33S ya integrado a cuarto orden en §9.305 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717039), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0062 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=739,822875 cm-1 y nivel (3,5)=2211,246328 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 28Si33S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1242 tests, exit 0.

# 9.329 29Si33S a sexto orden desde UCTY (extension del 29Si33S de §9.306) (rama `física`, 2026-12-15)

Se extiende el 29Si33S ya integrado a cuarto orden en §9.306 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717047), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0059 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=732,928795 cm-1 y nivel (3,5)=2190,718443 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 29Si33S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1244 tests, exit 0.

# 9.330 30Si33S a sexto orden desde UCTY (extension del 30Si33S de §9.307) (rama `física`, 2026-12-15)

Se extiende el 30Si33S ya integrado a cuarto orden en §9.307 con el ajuste a sexto orden del mismo fichero UCTY (Zenodo 5717055), con el metodo del SiS principal (§9.201): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0056 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=726,448854 cm-1 y nivel (3,5)=2171,422331 cm-1 transcritos del fichero. Con esta extension, los 11 isotopologos SiS no principales integrados a cuarto orden (§9.290–§9.307) quedan tambien a sexto orden. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 30Si33S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1246 tests, exit 0.

# 9.331 29Si16O a sexto orden desde EBJT (extension del 29Si16O de §9.282) (rama `física`, 2026-12-15)

Se extiende el 29Si16O ya integrado a cuarto orden en §9.282 con el ajuste a sexto orden del mismo fichero EBJT (Zenodo 5716750), con el metodo del SiO principal (§9.203): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0509 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1223,372591 cm-1 y nivel (3,5)=3651,660060 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 29Si16O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1248 tests, exit 0.

# 9.332 30Si16O a sexto orden desde EBJT (extension del 30Si16O de §9.283) (rama `física`, 2026-12-15)

Se extiende el 30Si16O ya integrado a cuarto orden en §9.283 con el ajuste a sexto orden del mismo fichero EBJT (Zenodo 5716752), con el metodo del SiO principal (§9.203): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0498 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1216,173673 cm-1 y nivel (3,5)=3630,283339 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 30Si16O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1250 tests, exit 0.

# 9.333 28Si18O a sexto orden desde EBJT (extension del 28Si18O de §9.284) (rama `física`, 2026-12-15)

Se extiende el 28Si18O ya integrado a cuarto orden en §9.284 con el ajuste a sexto orden del mismo fichero EBJT (Zenodo 5716748), con el metodo del SiO principal (§9.203): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0452 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1187,010228 cm-1 y nivel (3,5)=3543,670461 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 28Si18O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1252 tests, exit 0.

# 9.334 28Si17O a sexto orden desde EBJT (extension del 28Si17O de §9.294) (rama `física`, 2026-12-15)

Se extiende el 28Si17O ya integrado a cuarto orden en §9.294 con el ajuste a sexto orden del mismo fichero EBJT (Zenodo 5716746), con el metodo del SiO principal (§9.203): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,0485 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1207,893465 cm-1 y nivel (3,5)=3605,694113 cm-1 transcritos del fichero. Con esta extension, los 4 isotopologos SiO integrados a cuarto orden (§9.282–§9.294) quedan tambien a sexto orden. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 28Si17O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1254 tests, exit 0.

# 9.335 PN15 a sexto orden desde YYLT (extension del 31P15N de §9.293) (rama `física`, 2026-12-15)

Se extiende el 31P15N ya integrado a cuarto orden en §9.293 con el ajuste a sexto orden del mismo fichero YYLT (Zenodo 5717033), con el metodo del PN principal (§9.204): vibracional Chebyshev grado 7 sobre v≤12 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤9/J≤40 validado, residuo maximo en dominio de 0,2825 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1294,309437 cm-1 y nivel (3,5)=3860,752007 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del PN15 no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1256 tests, exit 0.

# 9.336 25Mg16O a sexto orden en dominio bajo desde LiTY (extension del 25Mg16O de §9.279) (rama `física`, 2026-12-15)

Se extiende el 25Mg16O ya integrado a cuarto orden en §9.279 con la extension a sexto orden del mismo fichero LiTY (Zenodo 5716740), con el metodo del MgO principal: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (el nivel v=6 esta perturbado y queda fuera, como en cuarto; A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,1262 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=769,703463 cm-1 y nivel (3,5)=2291,537123 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 25Mg16O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1258 tests, exit 0.

# 9.337 26Mg16O a sexto orden en dominio bajo desde LiTY (extension del 26Mg16O de §9.280) (rama `física`, 2026-12-15)

Se extiende el 26Mg16O ya integrado a cuarto orden en §9.280 con la extension a sexto orden del mismo fichero LiTY (Zenodo 5716742), con el metodo del MgO principal: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (el nivel v=6 esta perturbado y queda fuera, como en cuarto; A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,0992 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=763,987490 cm-1 y nivel (3,5)=2274,682954 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 26Mg16O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1260 tests, exit 0.

# 9.338 24Mg18O a sexto orden en dominio bajo desde LiTY (extension del 24Mg18O de §9.281) (rama `física`, 2026-12-15)

Se extiende el 24Mg18O ya integrado a cuarto orden en §9.281 con la extension a sexto orden del mismo fichero LiTY (Zenodo 5716737), con el metodo del MgO principal: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (el nivel v=6 esta perturbado y queda fuera, como en cuarto; A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,0921 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=762,161468 cm-1 y nivel (3,5)=2269,297239 cm-1 transcritos del fichero. Con esta extension, los 3 isotopologos MgO integrados a cuarto orden (§9.279–§9.281) quedan tambien a sexto orden en dominio bajo. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 24Mg18O no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1262 tests, exit 0.

# 9.339 MgO principal a sexto orden en dominio bajo desde LiTY (extension del MgO de §9.205) (rama `física`, 2026-12-15)

Se extiende el MgO principal ya integrado a cuarto orden en §9.205 con la extension a sexto orden del mismo fichero LiTY (Zenodo 5716733, descargado en esta oleada; el fichero local de 24Mg17O no se usa: sus niveles X son identicos a los del 24Mg18O, §9.294), con el metodo del MgO a cuarto orden: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (el nivel v=6 esta perturbado y queda fuera, como en cuarto; A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,1655 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=775,871080 cm-1 y nivel (3,5)=2309,714329 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del MgO principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1264 tests, exit 0.

# 9.340 7Li37Cl a sexto orden desde MoLLIST (extension del 7Li37Cl de §9.272) (rama `física`, 2026-12-15)

Se extiende el 7Li37Cl ya integrado a cuarto orden en §9.272 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716997), con el metodo del LiCl principal (§9.268): vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0469 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=632,623 cm-1 y nivel (3,5)=1887,986 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 7Li37Cl no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1266 tests, exit 0.

# 9.341 27Al37Cl a sexto orden desde MoLLIST (extension del 27Al37Cl de §9.273) (rama `física`, 2026-12-15)

Se extiende el 27Al37Cl ya integrado a cuarto orden en §9.273 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716924), con el metodo del AlCl principal (§9.270): vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio estandar v≤9/J≤40 validado, residuo maximo en dominio de 0,0925 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=472,464470 cm-1 y nivel (3,5)=1410,857030 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 27Al37Cl no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1268 tests, exit 0.

# 9.342 6Li19F a sexto orden desde MoLLIST (extension del 6Li19F de §9.274) (rama `física`, 2026-12-15)

Se extiende el 6Li19F ya integrado a cuarto orden en §9.274 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716999), con el metodo del LiF principal (§9.265): vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,2243 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=949,066 cm-1 y nivel (3,5)=2828,101 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 6Li19F no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1270 tests, exit 0.

# 9.343 6Li35Cl a sexto orden desde MoLLIST (extension del 6Li35Cl de §9.275) (rama `física`, 2026-12-15)

Se extiende el 6Li35Cl ya integrado a cuarto orden en §9.275 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716990), con el metodo del LiCl principal (§9.268): vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0620 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=677,538 cm-1 y nivel (3,5)=2021,251 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 6Li35Cl no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1272 tests, exit 0.

# 9.344 6Li37Cl a sexto orden desde MoLLIST (extension del 6Li37Cl de §9.276) (rama `física`, 2026-12-15)

Se extiende el 6Li37Cl ya integrado a cuarto orden en §9.276 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716992), con el metodo del LiCl principal (§9.268): vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0640 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=674,88 cm-1 y nivel (3,5)=2013,369 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 6Li37Cl no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1274 tests, exit 0.

# 9.345 41KF a sexto orden desde MoLLIST (extension del 41KF de §9.271) (rama `física`, 2026-12-15)

Se extiende el 41KF ya integrado a cuarto orden en §9.271 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716988), con el metodo del KF principal (§9.267): vibracional Chebyshev grado 7 sobre v≤10 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio estandar v≤9/J≤40 validado, residuo maximo en dominio de 0,1456 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=418,592989 cm-1 y nivel (3,5)=1248,012435 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 41KF no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1276 tests, exit 0.

# 9.346 KF principal a sexto orden desde MoLLIST (extension del KF de §9.267) (rama `física`, 2026-12-15)

Se extiende el KF principal ya integrado a cuarto orden en §9.267 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716985), con el metodo del KF a cuarto orden: vibracional Chebyshev grado 7 sobre v≤10 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio estandar v≤9/J≤40 validado, residuo maximo en dominio de 0,1496 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=421,945699 cm-1 y nivel (3,5)=1257,944893 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del KF principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1278 tests, exit 0.

# 9.347 AlCl principal a sexto orden desde MoLLIST (extension del AlCl de §9.270) (rama `física`, 2026-12-15)

Se extiende el AlCl principal ya integrado a cuarto orden en §9.270 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716922), con el metodo del AlCl a cuarto orden: vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio estandar v≤9/J≤40 validado, residuo maximo en dominio de 0,0972 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=478,077390 cm-1 y nivel (3,5)=1427,539040 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del AlCl principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1280 tests, exit 0.

# 9.348 LiF principal a sexto orden desde MoLLIST (extension del LiF de §9.265) (rama `física`, 2026-12-15)

Se extiende el LiF principal ya integrado a cuarto orden en §9.265 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5717001), con el metodo del LiF a cuarto orden: vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,1640 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=896,97 cm-1 y nivel (3,5)=2673,887 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del LiF principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1282 tests, exit 0.

# 9.349 NaF principal a sexto orden desde MoLLIST (extension del NaF de §9.266) (rama `física`, 2026-12-15)

Se extiende el NaF principal ya integrado a cuarto orden en §9.266 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5717027), con el metodo del NaF a cuarto orden: vibracional Chebyshev grado 7 sobre v≤10 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0215 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=529,4274 cm-1 y nivel (3,5)=1577,4885 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del NaF principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1284 tests, exit 0.

# 9.350 LiCl principal a sexto orden desde MoLLIST (extension del LiCl de §9.268) (rama `física`, 2026-12-15)

Se extiende el LiCl principal ya integrado a cuarto orden en §9.268 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716994), con el metodo del LiCl a cuarto orden: vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0371 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=635,464 cm-1 y nivel (3,5)=1896,419 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del LiCl principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1286 tests, exit 0.

# 9.351 AlF principal a sexto orden desde MoLLIST (extension del AlF de §9.269) (rama `física`, 2026-12-15)

Se extiende el AlF principal ya integrado a cuarto orden en §9.269 con el ajuste a sexto orden del mismo fichero MoLLIST (Zenodo 5716926), con el metodo del AlF a cuarto orden: vibracional Chebyshev grado 7 sobre v≤11 a J=0; rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7, dominio v≤4/J≤20 validado, residuo maximo en dominio de 0,0155 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=793,777810 cm-1 y nivel (3,5)=2365,662320 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del AlF principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1288 tests, exit 0.

# 9.352 13C32S a sexto orden en dominio minimo desde JnK (extension del 13C32S de §9.288) (rama `física`, 2026-12-15)

Se extiende el 13C32S ya integrado a cuarto orden en §9.288 con la extension a sexto orden del mismo fichero JnK (Zenodo 5716952), con el metodo del CS principal: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0, como en cuarto); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1, dominio minimo v≤1/J≤40 validado, residuo maximo en dominio de 0,1190 cm-1 (fuera de ahi, 1,40 cm-1 en v≤9/J≤40 con este ajuste; la perturbacion localizada en v=1 limita el dominio util, como en cuarto). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1237,884152 cm-1 y nivel (0,1)=1,506231 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C32S no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1290 tests, exit 0.

# 9.353 AlH a sexto orden en dominio minimo desde AlHambra (extension del AlH de §9.199) (rama `física`, 2026-12-15)

Se extiende el AlH ya integrado a cuarto orden en §9.199 con la extension a sexto orden del mismo fichero AlHambra (Zenodo 5362913, descargado en esta oleada), con el metodo del AlH a cuarto orden: vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤10, dominio minimo v≤1/J≤10 validado, residuo maximo en dominio de 0,0711 cm-1 (a v>=2 los niveles X estan perturbados y a J>10 los terminos centrifugos dominan el residuo, excluidos como en cuarto). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1637,302492 cm-1 y nivel (0,1)=12,591906 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del AlH no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1292 tests, exit 0.

# 9.354 LiH a sexto orden en dominio minimo desde CLT (extension del LiH de §9.208) (rama `física`, 2026-12-15)

Se extiende el LiH ya integrado a cuarto orden en §9.208 con la extension a sexto orden del mismo fichero CLT (Zenodo 5362931, descargado en esta oleada), con el metodo del LiH a cuarto orden: vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0; el grado 7 vibracional se descarto por mal condicionamiento, como en cuarto); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio minimo v≤2/J≤10 validado, residuo maximo en dominio de 0,2540 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1374,877 cm-1 y nivel (0,1)=14,8251 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del LiH no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1294 tests, exit 0.

# 9.355 C2 a sexto orden desde 8states (extension del C2 de §9.200) (rama `física`, 2026-12-15)

Se extiende el C2 ya integrado a cuarto orden en §9.200 con la extension a sexto orden del mismo fichero 8states (Zenodo 5716930, descargado en esta oleada), con el metodo del C2 a cuarto orden: vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre J pares, dominio v≤4/J≤20 validado (solo J pares en la fuente), residuo maximo en dominio de 0,2726 cm-1. Validacion: niveles (1,2)=1838,238745 y (0,2)=10,874961 cm-1 transcritos del fichero dentro de tolerancia 0,05, y coherencia motor-modelo en la transicion formal R(2) (el nivel (1,3) no existe en la fuente por paridad homonuclear, como en cuarto). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del C2 no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1296 tests, exit 0.

# 9.356 26AlH a sexto orden en dominio minimo desde AlHambra (extension del 26AlH de §9.227) (rama `física`, 2026-12-15)

Se extiende el 26AlH ya integrado a cuarto orden en §9.227 con la extension a sexto orden del mismo fichero AlHambra (Zenodo 5362911, descargado en esta oleada), con el metodo del AlH principal (§9.199): vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤10, dominio minimo v≤1/J≤10 validado, residuo maximo en dominio de 0,0380 cm-1 (v>=2 perturbado, excluido como en cuarto). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1638,399396 cm-1 y nivel (0,1)=12,617218 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 26AlH no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1298 tests, exit 0.

# 9.357 NaH a sexto orden en dominio bajo desde Rivlin (extension del NaH de §9.210) (rama `física`, 2026-12-15)

Se extiende el NaH ya integrado a cuarto orden en §9.210 con la extension a sexto orden del mismo fichero Rivlin (Zenodo 5363263, descargado en esta oleada), con el metodo del NaH a cuarto orden: vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,0936 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1142,499841 cm-1 y nivel (0,1)=9,668285 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del NaH no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1300 tests, exit 0.

# 9.358 13C2 a sexto orden en dominio bajo desde 8states (extension del 13C2 de §9.222) (rama `física`, 2026-12-15)

Se extiende el 13C2 ya integrado a cuarto orden en §9.222 con la extension a sexto orden del mismo fichero 8states (Zenodo 5716932, descargado en esta oleada), con el metodo del C2 principal (§9.200): vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,3398 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1759,938404 cm-1 y nivel (0,1)=3,343343 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 13C2 no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1302 tests, exit 0.

# 9.359 NaD a sexto orden en dominio bajo desde Rivlin (extension del NaD de §9.213) (rama `física`, 2026-12-15)

Se extiende el NaD ya integrado a cuarto orden en §9.213 con la extension a sexto orden del mismo fichero Rivlin (Zenodo 5363271, descargado en esta oleada), con el metodo del NaH principal (§9.210): vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,0205 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=830,952968 cm-1 y nivel (0,1)=5,062240 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del NaD no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1304 tests, exit 0.

# 9.360 ScH a sexto orden en dominio minimo desde LYT (extension del ScH de §9.211) (rama `física`, 2026-12-15)

Se extiende el ScH ya integrado a cuarto orden en §9.211 con la extension a sexto orden del mismo fichero LYT (Zenodo 5363276, descargado en esta oleada), con el metodo del ScH a cuarto orden: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local, el estado X esta perturbado); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤10, dominio minimo v≤1/J≤10 validado, residuo maximo en dominio de 0,1427 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1557,540746 cm-1 y nivel (0,1)=10,725894 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del ScH no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1306 tests, exit 0.

# 9.361 AlD a sexto orden en dominio bajo desde AlHambra (extension del AlD de §9.228) (rama `física`, 2026-12-15)

Se extiende el AlD ya integrado a cuarto orden en §9.228 con la extension a sexto orden del mismo fichero AlHambra (Zenodo 5362915, descargado en esta oleada), con el metodo del AlH principal (§9.199): vibracional Chebyshev grado 5 sobre v≤6 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,0355 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1188,370789 cm-1 y nivel (0,1)=6,566756 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del AlD no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1308 tests, exit 0.

# 9.362 N2 principal a sexto orden en dominio bajo desde TRINITY (extension del N2 de §9.242) (rama `física`, 2026-12-15)

Se extiende el N2 principal ya integrado a cuarto orden en §9.242 con la extension a sexto orden del mismo fichero TRINITY (exomol.com/db/N2/14N2/TRINITY, descargado en esta oleada), con el metodo del N2 a cuarto orden: vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤4/J≤20, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,0267 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2333,855986 cm-1 y nivel (0,1)=3,979161 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del N2 principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1310 tests, exit 0.

# 9.363 14N15N a sexto orden en dominio bajo desde TRINITY (extension del 14N-15N de §9.243) (rama `física`, 2026-12-15)

Se extiende el 14N-15N ya integrado a cuarto orden en §9.243 con la extension a sexto orden del mismo fichero TRINITY (exomol.com/db/N2/14N-15N/TRINITY, descargado en esta oleada), con el metodo del N2 principal (§9.242): vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤4/J≤20, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,0248 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2295,151902 cm-1 y nivel (0,1)=3,847183 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 14N15N no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1312 tests, exit 0.

# 9.364 15N2 a sexto orden en dominio bajo desde TRINITY (extension del 15N2 de §9.243) (rama `física`, 2026-12-15)

Se extiende el 15N2 ya integrado a cuarto orden en §9.243 con la extension a sexto orden del mismo fichero TRINITY (exomol.com/db/N2/15N2/TRINITY, descargado en esta oleada), con el metodo del N2 principal (§9.242): vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤4/J≤20, dominio bajo v≤4/J≤20 validado, residuo maximo en dominio de 0,0231 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2255,762436 cm-1 y nivel (0,1)=3,715192 cm-1 transcritos del fichero. Con esta extension, los tres isotopologos N2 integrados (§9.242–§9.243) quedan tambien a sexto orden en dominio bajo. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 15N2 no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1314 tests, exit 0.

# 9.365 HeH principal a sexto orden en dominio minimo desde ADJSAAM (extension del HeH+ de §9.215) (rama `física`, 2026-12-15)

Se extiende el HeH+ principal ya integrado a cuarto orden en §9.215 con la extension a sexto orden del mismo fichero ADJSAAM (Zenodo 5716914, descargado en esta oleada), con el metodo del HeH+ a cuarto orden: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤6, dominio minimo v≤1/J≤6 validado, residuo maximo en dominio de 0,3047 cm-1 (solo niveles ligados b). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2972,586816 cm-1 y nivel (0,1)=67,054763 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del HeH+ principal no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1316 tests, exit 0.

# 9.366 3HeH a sexto orden en dominio minimo desde ADJSAAM (extension del 3HeH+ de §9.216) (rama `física`, 2026-12-15)

Se extiende el 3HeH+ ya integrado a cuarto orden en §9.216 con la extension a sexto orden del mismo fichero ADJSAAM (Zenodo 5716910, descargado en esta oleada), con el metodo del HeH+ principal (§9.215): vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤6, dominio minimo v≤1/J≤6 validado, residuo maximo en dominio de 0,3513 cm-1 (solo niveles ligados b). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=3060,469917 cm-1 y nivel (0,1)=71,369657 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 3HeH+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1318 tests, exit 0.

# 9.367 HeD a sexto orden desde ADJSAAM (extension del HeD+ de §9.218) (rama `física`, 2026-12-15)

Se extiende el HeD+ ya integrado a cuarto orden en §9.218 con la extension a sexto orden del mismo fichero ADJSAAM (Zenodo 5716916, descargado en esta oleada), con el metodo del HeH+ principal (§9.215): vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤6, dominio v≤2/J≤6 validado, residuo maximo en dominio de 0,1998 cm-1 (solo niveles ligados b). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2348,667146 cm-1 y nivel (0,1)=40,677227 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del HeD+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1320 tests, exit 0.

# 9.368 HD+ a sexto orden en dominio minimo desde ADJSAAM (extension del HD+ de §9.219) (rama `física`, 2026-12-15)

Se extiende el HD+ ya integrado a cuarto orden en §9.219 con la extension a sexto orden del mismo fichero ADJSAAM (Zenodo 5716901, descargado en esta oleada), con el metodo del HeH+ principal (§9.215): vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤6, dominio minimo v≤1/J≤6 validado, residuo maximo en dominio de 0,3446 cm-1 (solo niveles ligados b). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1954,837664 cm-1 y nivel (0,1)=43,862874 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del HD+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1322 tests, exit 0.

# 9.369 3HeD a sexto orden desde ADJSAAM (extension del 3He2H+ de §9.220) (rama `física`, 2026-12-15)

Se extiende el 3HeD+ ya integrado a cuarto orden en §9.220 con la extension a sexto orden del mismo fichero ADJSAAM (Zenodo 5716912, descargado en esta oleada), con el metodo del HeH+ principal (§9.215): vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤6, dominio v≤2/J≤6 validado, residuo maximo en dominio de 0,2571 cm-1 (solo niveles ligados b). Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=2465,581051 cm-1 y nivel (0,1)=45,055511 cm-1 transcritos del fichero. Con esta extension, los cuatro isotopologos HeH+/HeD+ integrados (§9.215–§9.220) quedan tambien a sexto orden en sus dominios declarados. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 3HeD+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1324 tests, exit 0.

# 9.370 Inventario de extensiones truncadas a sexto orden agotado (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se inventario el catalogo de datasets Dunham derivados en datos_dunham_exomol.py (80 bloques a cuarto orden). Medido: 73 tienen extension a sexto orden truncada integrada (§9.197–§9.369); los 7 restantes (HCl, HCl37, DCl, DCl37, Tcl, Tcl37 y HF) ya disponen de tabla completa Dunham >=7 transcrita y validada por el motor completo (familia HCl desde IAO y HF desde Horiai-Uehara 2011, §9.240–§9.250), de modo que una extension truncada adicional seria un duplicado estrictamente inferior y no se integra. Conclusion acotada: dentro del catalogo actual de datasets derivados, el inventario de extensiones a sexto orden truncadas queda agotado; esto no cierra la fila 9.12.2, que sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1324 tests, exit 0.

# 9.371 LiH+ desde ExoMol CLT a cuarto orden con dominio minimo declarado (nuevo dataset) (rama `física`, 2026-12-15)

Se integra un dataset nuevo no exploraado: el cation LiH+ (7Li1H+) desde el fichero CLT (Zenodo 5716918, enumeracion ADJSAAM/CLT vecina en esta oleada; Coppola et al.), distinto del LiH neutro de §9.208. El fichero enumera solo 75 niveles ligados (v<=6 con Jmax decreciente). Ajuste por etapas declarado: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (interpolacion local, G(v) saturando hacia disociacion); rotacional por v≤1/J≤6 con c1 lineal en (v+1/2) y constantes en v, dominio minimo v≤1/J≤6 validado, residuo maximo en dominio de 0,2514 cm-1. Validacion a traves del motor de cuarto orden: R(0) contra E(1,1)=360,9897 cm-1 y nivel (0,1)=7,4988 cm-1 transcritos del fichero. La enumeracion vecina descarto como fuera de alcance OH+ (X3Sigma-, triplete) y H3+/H3O+ (poliatomicos) y el trans-31P21H2H (poliatomico). Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el dataset LiH+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1326 tests, exit 0.

# 9.372 LiH+ a sexto orden en dominio minimo desde CLT (extension del LiH+ de §9.371) (rama `física`, 2026-12-15)

Se extiende el LiH+ ya integrado a cuarto orden en §9.371 con la extension a sexto orden del mismo fichero CLT (Zenodo 5716918), con el metodo del LiH+ a cuarto orden: vibracional Chebyshev grado 5 sobre v≤5 a J=0 (A6=A7=0; interpolacion local); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤1/J≤6, dominio minimo v≤1/J≤6 validado, residuo maximo en dominio de 0,2514 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=360,9897 cm-1 y nivel (0,1)=7,4988 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del LiH+ no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1328 tests, exit 0.

# 9.373 Enumeracion vecina Zenodo: Toto/VOMYT/SSYT excluidos por alcance (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716753–5716769 (vecinos de EBJT/Li2015 ya integrados) y 5717060–5717085 (tras el bloque ExoMol). Medido: la ventana 5717060–5717085 no contiene datasets ExoMol (solo registros ajenos); la ventana 5716753–5716769 contiene tres familias ExoMol no integradas, todas con estado fundamental no singlete-Sigma y por tanto fuera del alcance de las ops Dunham 1Sigma existentes (mismo criterio que las exclusiones de §9.308): Toto para 46/47/48/49/50Ti16O (5716753–5716762; TiO X3Delta, triplete), VOMYT para 51V16O (5716764; VO X4Sigma-, cuarteto) y SSYT para 89Y16O (5716767–5716768; YO X2Sigma+, doblete). Integrarlas bajo etiquetas Dunham 1Sigma seria incorrecto; quedan excluidas por alcance, no por falta de texto. Conclusion acotada: ninguna familia singlete nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1328 tests, exit 0.

# 9.374 Intento acotado de tabla Dunham >=7 de LiH (Uehara-Ogilvie 2001) via texto OA (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se intento obtener en texto fiable la tabla Dunham >=7 del LiH de Uehara-Ogilvie (2001) [ref. 8 del capitulo siguiente]. Medido en esta sesion: (1) la busqueda web del entorno devuelve HTTP 402 (no disponible); (2) Semantic Scholar API devuelve HTTP 429 (ya medido en §9.244–§9.246); (3) OpenAlex localiza un capitulo OA en el repositorio de la Universidad de Josai (Uehara, Non-Born-Oppenheimer analysis for diatomic molecules, 2012; PDF de 1017539 bytes y 32 paginas descargado y extraido): el capitulo describe cualitativamente el ajuste Uehara-Ogilvie del LiH (583 transiciones de 6,7LiH y 6,7LiD con 20 parametros moleculares, incluidas las constantes de potencial a1..a7) pero no tabula en su capa de texto ningun valor numerico de parametros ni de Yij del LiH; su unica tabla numerica (Tabla 1, parametros moleculares del HF) esta en imagen sin texto extraible y duplicaria el completo >=7 del HF ya integrado desde la ref. [14] en §9.247. Conclusion acotada: ninguna tabla Dunham >=7 del LiH se obtuvo en texto fiable en este intento acotado (no exhaustivo, y coherente con los bloqueos ya medidos en §9.244–§9.246: editorial cerrada, copia institucional DalSpace con antibot y Semantic Scholar 429); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1328 tests, exit 0.

# 9.375 Enumeracion vecina Zenodo 5716959-5716977: CaF excluido por alcance (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716959–5716977 (entre JnK y Barton). Medido: la ventana contiene los isotopologos MoLLIST 40/42/43/44/46/48Ca19F (5716959–5716971 por parejas), ADJSAAM 1H2 (5716972–5716973) y RACPPK 1H2H (5716974–5716975), mas el Barton 39K35Cl principal (5716976–5716977, ya integrado en §9.209/§9.223). El CaF tiene fundamental X2Sigma+ (doblete), fuera del alcance de las ops Dunham 1Sigma existentes (mismo criterio que §9.308/§9.373): excluido por alcance, no por falta de texto. El H2 y el HD ya fueron excluidos con evidencia medida en §9.217 (sin cambio). Conclusion acotada: ninguna familia singlete nueva se obtuvo en esta enumeracion acotada (no exhaustiva; queda sin enumerar la ventana 5716781–5716894); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1328 tests, exit 0.

# 9.376 Enumeracion vecina Zenodo 5716781-5716894: solo poliatomicos y NO X2Pi (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716781–5716894 (ventana pendiente de §9.375), filtrando los que traen fichero states: 30 registros. Medido: todos son especies poliatomicas (12C16O2 UCL-4000, 1H2H16O VTT, 1H217O/1H218O HotWat78, 1H232S AYT2, 1H12C14N Harris, 32S16O2 ExoAmes, 28Si1H2 CATS, 75As1H3 CYT18, 12C21H2 aCeTY, 12C1H3 AYYJ, 12C1H319F OYKYT, 15N1H3 BYTe-15 y trans-31P21H2 OY-Trans), fuera del alcance de las ops Dunham diatomicas 1Sigma, mas el 14N16O XABC (5716781–5716782) con fundamental X2Pi (doblete), tambien excluido por alcance (mismo criterio que §9.308/§9.373/§9.375). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva; los registros sin respuesta en la enumeracion no se cuentan como ausentes); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1328 tests, exit 0.

# 9.377 12C13C desde ExoMol 8states a cuarto orden con dominio bajo declarado (nuevo dataset) (rama `física`, 2026-12-15)

Se integra un dataset no explorado localizado en la enumeracion vecina Zenodo 5716921–5716943 de esta oleada: el isotopologo mixto 12C13C desde el fichero 8states (Zenodo 5716928), heteronuclear (g/u no aplica; todos los J presentes). Ajuste por etapas declarado: vibracional Chebyshev grado 5 sobre v≤8 a J=0 (como el C2 principal de §9.200); rotacional por v≤2/J≤10 con c1 lineal en (v+1/2) y constantes en v, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,1524 cm-1 (0,98 cm-1 en v≤4/J≤20 con este ajuste, fuera de ahi). Validacion a traves del motor de cuarto orden: R(0) contra E(1,1)=1795,869001 cm-1 y nivel (0,1)=3,482769 cm-1 transcritos del fichero. La misma enumeracion descarto por alcance CN Trihybrid (X2Sigma+, doblete) y CP MoLLIST (X2Sigma+, doblete), y confirmo ya integrados AlCl/AlF/C2/13C2/JnK de la ventana. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el dataset 12C13C no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1330 tests, exit 0.

# 9.378 12C13C a sexto orden en dominio bajo desde 8states (extension del 12C13C de §9.377) (rama `física`, 2026-12-15)

Se extiende el 12C13C ya integrado a cuarto orden en §9.377 con la extension a sexto orden del mismo fichero 8states (Zenodo 5716928), con el metodo del C2 principal (§9.200): vibracional Chebyshev grado 5 sobre v≤8 a J=0 (A6=A7=0); rotacional por etapas con c1 lineal en (v+1/2) y constantes en v hasta jj^7 sobre v≤2/J≤10, dominio bajo v≤2/J≤10 validado, residuo maximo en dominio de 0,3400 cm-1. Validacion a traves del motor de sexto orden: R(0) contra E(1,1)=1795,869001 cm-1 y nivel (0,1)=3,482769 cm-1 transcritos del fichero. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0): el sexto orden del 12C13C no cierra el hueco >=7 (sigue sin fuente >=7 fuera de HCl/CO/HF/DF/NaCl) ni el resto de isotopologos/especies. Sin operaciones nuevas (332); suite 76 ficheros / 1332 tests, exit 0.

# 9.379 Enumeracion vecina Zenodo 5716995-5717000 y 5717002-5717026 sin familias singlete nuevas (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716995–5717000 y 5717002–5717026 (huecos entre los bloques MoLLIST ya integrados). Medido: 5716996–5717000 son duplicados por parejas de 7Li37Cl, 6Li19F y 7Li19F ya integrados; 5717002–5717007 son los isotopologos MoLLIST 24/25/26Mg19F (MgF X2Sigma+, doblete: excluido por alcance de las ops 1Sigma, mismo criterio que §9.373/§9.375); 5717008–5717009 son un segundo dataset del 14N2 (WCCRMT) de una especie ya integrada desde TRINITY en §9.242/§9.362; 5717010–5717021 son los isotopologos SNaSH 14N32S/33S/34S/36S y 15N32S (NS X2Pi, doblete: excluido por alcance); 5717022–5717025 son el Barton 23Na35Cl/37Cl ya integrados (§9.2xx/§9.224). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.380 Enumeracion vecina Zenodo 5717028-5717036 sin familias singlete nuevas (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5717028–5717036 (ultimo hueco entre NaF/PN y UCTY). Medido: 5717028–5717029 son el YYLT 31P14N principal y 5717032–5717033 el YYLT 31P15N, ambos ya integrados (§9.204/§9.293); 5717036 es el UCTY 28Si32S principal, ya integrado; 5717034–5717035 son el dataset POPS del 31P32S (PS), con fundamental X2Pi (doblete), excluido por alcance de las ops Dunham 1Sigma (mismo criterio que §9.373/§9.375/§9.379). Con esta ventana queda enumerado todo el bloque Zenodo 5716914–5717085 explorado en §9.371–§9.380 salvo los registros sin respuesta ya declarados en cada enumeracion. Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.381 Enumeracion vecina Zenodo 5716700-5716743 sin familias singlete nuevas (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716700–5716732 y 5716743 (ventana previa al bloque LiTY). Medido: 5716700 es el MoLLIST del OH (X2Pi, doblete: excluido por alcance, como en §9.376); 5716702–5716703 el LaTY del PH (X3Sigma-, triplete: excluido); 5716704–5716713 los isotopologos GYT del SH (X2Pi, doblete: excluidos); 5716714–5716721 los isotopologos SiGHTLY del SiH (X2Pi, doblete: excluidos); 5716722–5716729 los isotopologos ATP del AlO (X2Sigma+, doblete: excluidos); 5716730–5716731 el VBATHY del 40Ca16O, segunda fuente de una especie ya integrada desde LiTY en §9.205 (duplicado, no familia nueva); 5716732 y 5716743 son los duplicados por parejas del LiTY MgO y el EBJT SiO ya integrados. Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.382 Reenumeracion acotada por especie (OpenAlex) de tablas Dunham >=7 (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se reenumeraron por especie via OpenAlex (busqueda principal no disponible en esta sesion, HTTP 402 medido en §9.374; Semantic Scholar API 429) tres consultas (N2, LiF, BeO; 423/167/27 resultados). Medido: (1) el candidato OA mas directo para N2, el trabajo arXiv 2607.21212 (Determination of fundamental properties of nitrogen from first principles II, calculado desde primeros principios; PDF de 335964 bytes y 16 paginas descargado y extraido), tabula solo constantes espectroscopicas de orden bajo (Re, De, D0, we, wexe, Be, ae, de en su Tabla X) sin ninguna tabla de coeficientes Yij de orden >=7 (la unica mencion Dunham es la relacion ae=-Y11): no integrable como completo >=7. (2) Para LiF el resultado OA principal es el articulo de line lists de 2018 (IOP), fuente del dataset MoLLIST ya derivado e integrado (§9.265/§9.342/§9.348), sin tabla Yij >=7 en el resumen OA. (3) Para BeO la consulta no devuelve ninguna tabla OA de coeficientes (tesis de 1987 de interacciones debiles y trabajos de calculo sin tabla): sin fuente. Conclusion acotada: ninguna tabla Dunham >=7 nueva de una especie singlete sin ella se obtuvo en esta reenumeracion acotada por especie (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.383 Enumeracion vecina Zenodo 5716650-5716699 sin familias singlete nuevas (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716650–5716699 (ventana previa a la de §9.381), filtrando los que traen fichero states. Medido: solo 8 registros traen states — 5716691–5716692 MoLLIST del 12C1H y 5716693–5716694 del 13C1H (CH X2Pi, doblete: excluidos por alcance), 5716695–5716696 Coxon-Hajig del 1H19F (HF ya integrado con completo >=7 en §9.247: duplicado de especie), 5716697–5716698 MoLLIST del 14N1H (NH X3Sigma-, triplete: excluido por alcance) y 5716699 MoLLIST del 16O1H (OH X2Pi, doblete ya excluido en §9.381). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva; los registros sin respuesta en la enumeracion no se cuentan como ausentes); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.384 Enumeracion vecina Zenodo 5716600-5716649 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716600–5716649 (ventana previa a la de §9.383), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.385 Enumeracion vecina Zenodo 5716550-5716599 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716550–5716599 (ventana previa a la de §9.384), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.386 Enumeracion vecina Zenodo 5716500-5716549 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716500–5716549 (ventana previa a la de §9.385), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.387 Enumeracion vecina Zenodo 5716450-5716499 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716450–5716499 (ventana previa a la de §9.386), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.388 Enumeracion vecina Zenodo 5716400-5716449 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716400–5716449 (ventana previa a la de §9.387), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.389 Intento acotado adicional de la tabla >=7 del LiH (Uehara-Ogilvie) via OpenAlex/Crossref (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se intento de nuevo obtener en texto fiable la tabla Dunham >=7 del LiH de Uehara-Ogilvie (2001) por vias distintas a las ya medidas en §9.374. Medido: (1) busqueda OpenAlex por texto completo (Uehara Ogilvie lithium hydride Dunham; 3 resultados) solo devuelve el capitulo OA de Josai ya examinado en §9.374 (sin valores numericos de LiH) y dos articulos de Acta Physica Polonica de 1997/1999 sin tabla >=7; (2) busqueda OpenAlex por LiH Ogilvie con filtro de anos 2000-2002 localiza el articulo de comparacion numerico/analitico de 2001 (PhysChemComm, DOI 10.1039/b104631b), pero OpenAlex lo registra cerrado (is_oa=false, any_repository_has_fulltext=false, best_oa_location=null), Unpaywall devuelve HTTP 422 para ese DOI, el aterrizaje del Knowledge Bank de Ohio State (hdl.handle.net/1811/20622) responde 200 con una pagina DSpace de 1813 bytes sin enlace a PDF, y el resolver del editor (doi.org) devuelve HTTP 403; Crossref por autor/titulo no devuelve el articulo de 2001 entre sus primeros resultados utiles. Conclusion acotada: ninguna copia autor/institucional en texto fiable de la tabla >=7 del LiH se obtuvo en este intento acotado adicional (no exhaustivo, y coherente con los bloqueos de §9.244–§9.246 y §9.374); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.390 Enumeracion vecina Zenodo 5716350-5716399 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716350–5716399 (ventana previa a la de §9.388), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.391 Enumeracion vecina Zenodo 5716300-5716349 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716300–5716349 (ventana previa a la de §9.390), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.392 Enumeracion vecina Zenodo 5716250-5716299 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716250–5716299 (ventana previa a la de §9.391), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.393 Enumeracion vecina Zenodo 5716200-5716249 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716200–5716249 (ventana previa a la de §9.392), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.394 Enumeracion vecina Zenodo 5716150-5716199 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716150–5716199 (ventana previa a la de §9.393), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.395 Enumeracion vecina Zenodo 5716100-5716149 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716100–5716149 (ventana previa a la de §9.394), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.396 Enumeracion vecina Zenodo 5716050-5716099 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716050–5716099 (ventana previa a la de §9.395), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.397 Enumeracion vecina Zenodo 5716000-5716049 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5716000–5716049 (ventana previa a la de §9.396), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.398 Enumeracion vecina Zenodo 5715950-5715999 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715950–5715999 (ventana previa a la de §9.397), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.399 Enumeracion vecina Zenodo 5715900-5715949 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715900–5715949 (ventana previa a la de §9.398), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.400 Enumeracion vecina Zenodo 5715850-5715899 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715850–5715899 (ventana previa a la de §9.399), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.401 Enumeracion vecina Zenodo 5715800-5715849 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715800–5715849 (ventana previa a la de §9.400), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.402 Enumeracion vecina Zenodo 5715750-5715799 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715750–5715799 (ventana previa a la de §9.401), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.403 Enumeracion vecina Zenodo 5715700-5715749 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715700–5715749 (ventana previa a la de §9.402), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.404 Enumeracion vecina Zenodo 5715650-5715699 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715650–5715699 (ventana previa a la de §9.403), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.405 Enumeracion vecina Zenodo 5715600-5715649 sin registros con states (oleada documental) (rama `física`, 2026-12-15)

Sin cambio de codigo ni de veredictos: se enumeraron por API los registros Zenodo 5715600–5715649 (ventana previa a la de §9.404), filtrando los que traen fichero states. Medido: ningun registro leido en la ventana trae fichero states (0 registros con states obtenidos; los registros sin respuesta en la enumeracion no se cuentan como ausentes). Conclusion acotada: ninguna familia singlete diatomica nueva se obtuvo en esta enumeracion acotada (no exhaustiva); la fila 9.12.2 sigue Parcial-Cubierto (35/1/0) por el hueco >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida y por isotopologos/especies restantes sin fuente localizada. Sin cambio de conteos: 332 operaciones, suite 76 ficheros / 1332 tests, exit 0.

# 9.407 Sincronización documental al estado vigente (rama `física`, 2026-12-15)

Oleada solo documental (sin código): reconcilia las cabeceras de estado vigente con el registro y la matriz vigentes.

- El resumen inicial de este documento pasa a 332 operaciones y auditoría 332/332 (antes 331 en las cabeceras), con el recuento de la matriz corregido a 35 Cubierto, 1 Parcial-Cubierto (9.12.2) y 0 Parcial de 36 filas, y la fila de cuántica/átomos/nuclear/partículas marcada Parcial-Cubierto (solo 9.12.2, como en la matriz).
- PHYSICS_INVENTARIO_PHY.md: conteos a 332 (la tabla A ya tenía 332 filas: verificado que las 332 claves de MAPA_PHY están presentes en ella) y nota de alcance de la sección B.
- PHYSICS_GAP_MATRIX.md: fecha y recuento vigente explícitos (35/1/0) en cabecera y cierre; PHYSICS_EXAMS_UPC.md y FISICA-DATOS-OBLIGATORIOS.md: fechas de reverificación al 2026-12-15.

Sin cambio de alcance: 9.12.2 sigue Parcial-Cubierto (35/1/0); sin operaciones nuevas (332); suite 76 ficheros / 1332 tests, exit 0.

# 9.408 Cierre de PhysicsLab en main (2026-12-16)

El lab se cierra en main: merge de la rama física a main (378 commits; único conflicto, CHANGELOG.md, resuelto conservando ambas historias) y corrección semántica posterior (import de DISCREPANT en guies_dones_i_incidencia.py, perdido en el auto-merge del bloque de imports y cazado por la suite sobre el árbol mergeado). Sin CI: verificación local únicamente.

Estado final declarado: 35 Cubierto, 1 Parcial-Cubierto (9.12.2), 0 Parcial de 36 filas. Los huecos residuales de 9.12.2 quedan como limitaciones declaradas, no como trabajo en curso: coeficientes Dunham de orden total >=7 fuera de HCl/CO/HF/DF/NaCl sin fuente fiable obtenida en texto, isotopólogos y especies restantes sin fuente localizada en las búsquedas acotadas, y H2/HD excluidos (§9.217). Sin operaciones nuevas (332); suite de física completa sobre el árbol final: 76 ficheros / 1332 tests, exit 0.

# 9.406 Optimizacion del coste computacional sin cambio de resultados (vectorizacion FTCS + cache AST) (rama `física`, 2026-12-15)

Oleada de optimizacion sin sacrificar verificacion: mismo numero de tests (1332), mismas aserciones y misma aritmetica por elemento. (1) Los integradores FTCS 1D/2D de simulacion.py se vectorizan con NumPy conservando la expresion exacta por elemento (temp + rx*(izq-2c+der) + ry*(arr-2c+abj)) y el orden de aplicacion de bordes (columnas, filas y esquinas promediadas); el perfil devuelto sigue siendo list[float]/list[list[float]] via tolist(). Medido: audita_laboratorio_fisica() pasa de 22,1 s a 10,0 s en reposo, con certifica=True en ambos casos y los tests de calor (incluida la convergencia centro/doble resolucion) en verde sin cambios. (2) tests/conftest.py anade arbol_ast(): cache por sesion de arboles AST (clave ruta+mtime_ns+tamano) reutilizado por los escaneos de la familia sin_defaults (mismos arboles que ast.parse directo; las aserciones no cambian), eliminando los reparseos repetidos de los mismos ficheros en la misma sesion. Matriz: 9.12.2 sigue Parcial-Cubierto (35/1/0) sin cambio de alcance. Sin operaciones nuevas (332); suite 76 ficheros / 1332 tests, exit 0.
## Registro consolidado de pendientes (resumen, 2026-12-16)

El detalle completo, con criterios de cierre y orden recomendado, está en [`PHYSICS_PENDING_GAPS.md`](PHYSICS_PENDING_GAPS.md) y [`PHYSICS_TRACEABILITY_AUDIT.md`](PHYSICS_TRACEABILITY_AUDIT.md). Esta tabla solo resume los bloques abiertos; no certifica nada.

| ID | Bloque | Pendiente principal |
|---|---|---|
| PHY-GAP-01 | Datos espectroscópicos y modelos moleculares | 9.12.2 sigue Parcial-Cubierto; no extrapolar coeficientes sin fuente ni inventar datos. |
| PHY-GAP-02 | Trazabilidad UI/visualización | Reconciliar las 36 áreas (operación → servicio → UI → visualización → test → oráculo) y auditar las gráficas. |
| PHY-GAP-03 | Diagramas científicos | Esquemas de experimentos, circuitos enlazados con CircuitsLab, redes >4×4×4 y tipos de §9.15.3. |
| PHY-GAP-04 | Corrector académico | Evaluar procedimientos y errores intermedios, no solo el resultado; contrato de entrada estructurado. |
| PHY-GAP-05 | Validación externa y certificación | Los 46 casos son una muestra finita: ampliar corpus, segundo camino, invariantes y análisis de convergencia. |

# 9.409 Sellos honestos, fórmulas filtrables, paso a paso, rendimiento y defectos corregidos (2026-12-22)

**Sellos** (cifras superadas por §9.410). 77 métodos declaraban «verificado» sin comparar nada. Ahora 76 tienen una comprobación
independiente (`physics/comprobaciones*.py`: relación inversa, balance, cuadratura o diferencias finitas)
y el restante (`perdues.radar_pulsat`) sale «solo numérico». Si la comprobación no cuadra, «discrepa»; si
no puede evaluarse con esos datos, «solo numérico». Límite: cada comprobación cubre la magnitud principal
de su método, no todas las salidas. Algunas son identidades cercanas a la fórmula (menor independencia que
una cuadratura o un balance).

**Defectos del motor encontrados y corregidos.**
- Semiespacio con pérdidas: ρ, τ y la potencia transmitida ignoraban `mu_r` (salía «verificado»).
- Lámina dieléctrica: la búsqueda se cortaba en 10 modos sin avisar (tope actual: 2000, con rechazo).
- Fuerza de Lorentz: podía devolver un módulo negativo.
- Alternador: un número de espiras no entero se truncaba en silencio; ahora se rechaza.
- Segmento de Biot-Savart: aceptaba ángulos fuera de ±90°; ahora se rechazan.
- Inversiones de incidencia oblicua: recortaban medidas incompatibles; ahora se rechazan.
- Excepciones internas de Python y resultados NaN: ahora son un rechazo legible o se omite la magnitud con aviso;
  los infinitos llevan aviso.
- Presupuestos de cálculo declarados en las operaciones iterativas que podían colgar la aplicación.

**Fórmulas y paso a paso.** `physics/formulas*.py` (una o varias fórmulas LaTeX por operación, por bloque y
área PHY) y pestaña «Fórmulas» con búsqueda y filtros (`ui/physics_formulas.py`). `ResultadoFisica.desarrollo()`
envuelve la traza del motor con datos, fórmulas, sustituciones, resultados y comprobación.

**Sustituciones intermedias** (`physics/sustituciones.py`). Al pedir el desarrollo se vuelve a ejecutar la
operación observando cada asignación del motor: las 332 muestran pasos (3204; 2657 en LaTeX, todos compilan
y, reevaluados, dan el valor del motor). Límites: llevan los nombres internos de las variables, de un bucle
solo sale la primera vuelta, y las expresiones no traducibles salen como texto. El cálculo normal no se
instrumenta.

**Corrector de desarrollos** (`physics/corrector_procedimiento.py`, pestaña «Corregir desarrollo»). Señala
el primer error propio y distingue arrastre, signo, factor, orden de magnitud, redondeo y error de cálculo.
Trabaja en 329 operaciones; no entiende prosa ni métodos distintos del que sigue el motor (esos pasos salen
como «desconocido»).

**Datos negativos.** Frecuencias, masas, temperaturas absolutas, áreas, radios, resistencias y `c` negativas
se rechazan (`physics/entradas_fisicas.py`, lista cerrada). Otras magnitudes siguen sin ese control.

**Ejemplos resueltos publicados.** 50 ejemplos de OpenStax *University Physics* (68 magnitudes) en
`physics/validacion_openstax.py`: coinciden las 68. Los tres que el 2026-12-22 estaban declarados sin soporte se
resuelven ese mismo día con modos nuevos: 1:11.1 (`rodadura_plano_inclinado` con `resultado_simbolico`; se comparan
los coeficientes 2/3 y 1/3 de la respuesta simbólica), 2:3.5 (isotermo a partir de `relacion_volumenes`) y 3:7.9
(número cuántico de una caja 1D a partir de `rapidez_m_s`, dentro de `particula_caja_3d`). Para 12 ejemplos hubo que
añadir modos al motor, así que en esos la coincidencia se logró después de conocer la respuesta. Son una muestra
elegida por casar con operaciones del motor, no un muestreo del libro; en los dos de rozamiento la respuesta se
transcribe con signo.

**Rendimiento** (medido en esta máquina Linux, orientativo): los 332 ejemplos pasan de unos 1,7–2,7 s a unos
0,4–0,5 s. Valores, sello, método y traza de los 332 ejemplos son idénticos a los del código anterior. Calor
2D: corte cuando el campo se repite bit a bit; Navier-Stokes: factorización de Thomas reutilizada. Lo más
lento que queda (≈0,2 s) es `operadors_diferencials_maxwell`, cuya cuadratura vive en el motor matemático
compartido y no se ha tocado.

**Evidencia** (local, Linux, sin CI): 83 ficheros de Física, 2240 pasan, 2 fallos esperados (`xfail`) y 1 fallo
que ya existía antes del cambio (`test_snapshots_dorados_de_graficas_canonicas`, huella de la gráfica del
oscilador); `audita_laboratorio_fisica()` 332/332; validación externa 108/108 (3 sin soporte declarados, resueltos después); `tools/physics_cert_gate.py` pasa;
barrido de valores: 0 errores inesperados en Física (antes 152).

**Contraste de las demás tablas de datos (2026-12-22).** Comparadas con sus fuentes descargadas ese día:

| Tabla | Referencia | Resultado |
|:---|:---|:---|
| `datos_nucleares` (3558 núcleos) | fichero oficial `mass_1.mas20` (OIEA) | sin diferencias ni filas sin transcribir |
| `datos_vidrios` (156) | YAML de refractiveindex.info | coinciden los 156 |
| `datos_espectroscopicos` (125 moléculas) | tabla de CCCBDB | coinciden las 125 |
| `datos_secciones` (441 puntos, n+235U) | NNDC SigmaCalc | sin diferencias |
| `datos_vapor` (21 filas saturadas, 82 sobrecalentadas) | IF97 (`iapws` 1.5.5) e IAPWS-95 (CoolProp, independiente) | igual a IF97 salvo redondeo; IAPWS-95 difiere < 0,04 % |
| `constantes` | NIST, lista CODATA 2022 | un error: RK-90 era 25812,8076 y es 25812,807 (corregido). Ocho valores son CODATA 2018 (diferencia ~1·10⁻⁹) y estaban etiquetados como 2022 o sin año; se ha corregido la etiqueta, no el valor |
| `materiales` (Si, Ge, GaAs, GaN) | Sze no accesible; Ioffe NSM como referencia secundaria | parcial: cuadran Eg, Varshni de Si/GaAs/GaN y permitividades (Ge 16,0 frente a 16,2); Nc, Nv y ni de Si, Ge y GaAs sin contrastar. En GaN, Ioffe tabula Nc = 2,3·10¹⁸ pero su propia fórmula da la mitad a 300 K |

No prueba que las fuentes sean exactas. Los guiones no forman parte del repositorio.

**Constantes escritas en el código (2026-12-22).** Barrido AST de los literales numéricos de `physics/` (comparados
con la lista NIST) y revisión de las constantes con nombre, el catálogo de unidades, las partículas y los ceros de
Bessel (iguales a SciPy). No se ha hallado ningún valor mal escrito. Se mantienen, a propósito, convenios
redondeados o anteriores que difieren del valor exacto: c = 3·10⁸ y η₀ = 120π en ondas (convenio docente),
µ₀ = 4π·10⁻⁷ en varios módulos (5·10⁻¹⁰ del CODATA), K = 8,98755·10⁹ en `dinamica.py`, anchuras de pulso
sech = 2,62·T₀ (exacto 2,634), sech² = 1,76·T₀ (1,763) y factor de energía 0,88 (0,881). Las constantes con dos o
menos cifras significativas (p. ej. 9,81) no entran en la comparación automática.

**Gráficas doradas (2026-12-22).** El fallo de `test_snapshots_dorados_de_graficas_canonicas` se ha corregido:
la huella usaba 17 cifras por punto y ahora usa 12 relativas a la escala de cada eje. En Linux el código de los
commits en que se fijó la huella ya daba otra distinta, así que no fue un cambio de gráfica en el repositorio; que
la causa sea la librería matemática de otra plataforma es una hipótesis no comprobada. Tras el cambio pasan todos
los ficheros `tests/test_fisica_*` y `tests/test_physics_*` y `test_architecture.py` (local, Linux). La CI de
`main` no arranca desde al menos el 2026-12-21 (GitHub: pagos fallidos o límite de gasto), así que Windows está
sin comprobar.

**No demostrado:** corrección general; las 279 operaciones sin ningún caso externo (283 sin caso oficial); las fórmulas del catálogo frente
al motor; comportamiento en Windows; láminas de miles de longitudes de onda (pueden faltar modos y salen
«discrepa»); frecuencias o velocidades de la luz negativas, que algunas operaciones aún no rechazan.

**Interfaz (añadido el 2026-12-22).** Al recorrer las 332 operaciones por el panel real aparecieron tres que
**nunca se mostraban** (incidencia oblicua, guías de ondas y medios con pérdidas): el motor devolvía las
hipótesis como texto suelto y el panel fallaba al pintarlas. Corregido. Las unidades no declaradas se
completan por el nombre de la magnitud o por una tabla escrita a mano (`physics/unidades_declaradas.py`), que
ninguna prueba contrasta con la física de cada operación; donde la unidad depende de los datos sale «según…». Resultado por operación en
`PHYSICS_TRAZABILIDAD_UI.md` (`tools/physics_trazabilidad_ui.py`), que no es una revisión visual.

**Operadores de Maxwell (añadido el 2026-12-22).** Ya no se integra numéricamente una expresión «0» ni se repite
una integral idéntica; los resultados de cinco campos de prueba son idénticos bit a bit. En esta máquina, los
campos con muchas integrales nulas bajan de unos 100–150 ms a 4–40 ms; el ejemplo canónico y los campos sin
ceros apenas cambian (0,1–0,45 s): su coste está en la cuadratura del motor matemático, que no se ha tocado.

**Rapidez del panel (añadido el 2026-12-22).** El coste que notaba quien usa la aplicación no estaba en el motor
sino en el paso a paso: el trazador de sustituciones recorría todas las asignaciones del fichero en cada línea
ejecutada, y el desarrollo se calculaba dos veces por resultado. Con las asignaciones indexadas por línea y el
desarrollo guardado en el resultado, al recorrer las 332 operaciones por el panel (misma máquina, sin pantalla)
el total de «calcular» pasa de 50,3 s a 5,9 s, el percentil 95 de 621 ms a 38 ms y el peor caso de 8,4 s a
0,64 s (operadores de Maxwell). El desarrollo de las 332 es idéntico carácter a carácter al anterior.

**Cuadratura de MathLab (añadido el 2026-12-22).** `mathlab/multiple_cuadratura.py` calcula una sola vez las
integrales interiores que no dependen de las variables exteriores y evalúa el nivel interior sin recursión. Es
un cambio en MathLab, autorizado por el usuario. Comparado con la versión anterior en 450 integrales generadas al
azar (errores incluidos), el resultado es idéntico bit a bit; no es una demostración para cualquier entrada.
Operadores de Maxwell, ejemplo canónico, en esta máquina: motor de unos 144 ms a 30 ms y desarrollo de unos
640 ms a 80 ms. El corrector de procedimiento deja además de usar `eval` (lo prohíbe la prueba F15-017, que
fallaba desde que se añadió el corrector) y recalcula con `physics/evaluacion_expresiones.py`.

**Repaso línea a línea, primera tanda (añadido el 2026-12-22).** Leídos `cinematica.py` y `dinamica.py`.
Corregido: masa variable con caudal distinto por tramo (el RK4 tomaba en la frontera el caudal del tramo
siguiente y se desviaba ~0,6 % en el caso probado); arrastre del movimiento relativo, que omitía los términos
de rotación; gravedad bajo tierra calculada con 1/r²; datos sin sentido que daban cero, DISCREPANTE o un error
interno (instantes repetidos, `delta_t = 0`, peralte ≥ 90°, persona fuera de la escalera, vectores de 2
componentes); y falsos DISCREPANTE por tolerancias absolutas con magnitudes grandes. Pendiente: una prueba de
estrés (entradas ×10⁶, ×10⁻⁶, cero y negativas) marca 80 operaciones más con DISCREPANTE; sin clasificar
todavía entre falsa alarma y entrada sin sentido. (Clasificadas en §9.411.)

# 9.410 Sellos que repetían el cálculo y cabeceras que prometían de más (2026-12-22)

**Criterio.** No es un segundo camino: la misma fórmula reordenada, la inversa que recupera el dato de
partida, una identidad cierta por construcción o la coherencia interna de una tabla. Esos sellos salen ahora
«solo numérico» (texto: «sin segundo camino independiente»); un «discrepa» se sigue mostrando.

**Cambios.** 186 métodos en `comprobaciones.REFORMULACIONES` (145 con comparación interna y 41 con
comprobación externa). En `darcy_doble_camino`, `conservacion_rotacional`, `doble_camino_modo` y
`polaritzacio.stokes_cascada` solo conserva «verificado» la rama que compara de verdad.
`maxwell.operadors_diferencials` conserva su comprobación interna por integrales; se quita la externa, que
solo releía sus indicadores. En los 332 ejemplos: de 329 verificados y 3 solo numéricos a 195 y 137.
El tipo de solución («analítica»/«numérica») sale ahora del cálculo, no del sello.

**Cabeceras.** Se quita «universal» de los módulos de motores, y el de exámenes de electromagnetismo deja de
decir que cubre las convocatorias completas.

**Límite.** La clasificación es una lectura manual de la condición de cada sello, sin demostración ni
medida automática. Entre los 195 que siguen «verificado» hay comprobaciones de fuerza desigual (invariantes y
formulaciones alternativas cercanas a la fórmula). No se ha revisado comentario por comentario todo el
código: la búsqueda fue por palabras («universal», «completa», «cubre», «certifica»…).

# 9.411 Falsos «discrepa» con entradas extremas (2026-12-22)

**Medida.** Cada entrada numérica de cada ejemplo ×10⁶, ×10⁻⁶, a cero y cambiada de signo (6928 variantes):
213 «discrepa» en 44 operaciones antes; 130 en 14 después.

**Cálculos corregidos** (el valor devuelto perdía precisión): raíz y relaciones de modos de los osciladores
acoplados; γ e invariante s en las colisiones; paso del RK4 de masa variable (ahora limita el cambio de masa al
1 % por paso); ancho de banda del oscilador forzado; calores del equilibrio térmico; amplitud del generador con
B negativo.

**Comprobaciones corregidas:** tolerancias escaladas con los términos que se restan; y cuando la diferencia cabe
en el redondeo (`contrato.veredicto_con_redondeo`) el sello sale «solo numérico», nunca «verificado».

**Entradas que ahora se rechazan:** espiras ≤ 0, `E_rms` negativa, `c` ≤ 0 en guías e incidencia, ε_r ≤ 0 o
pérdidas negativas en medios, índices negativos o que no enlazan entre superficies, gap no positivo en
semiconductores.

**Los 130 que quedan** son datos del usuario incompatibles entre sí, un régimen declarado que no corresponde al
Reynolds o simulaciones que no convergen. La lista y el motivo están en `tests/test_fisica_entradas_extremas.py`.

**Límite.** Se deforma una entrada cada vez, solo sobre los ejemplos, y en listas los cuatro primeros
elementos. No dice nada de otras combinaciones, ni de resultados erróneos con sello que no sea «discrepa».

# 9.412 Tiempos por operación y paso a paso en bucles largos (2026-12-22)

Tabla de las 332 operaciones en `docs/labs/PHYSICS_TIEMPOS.md`, generada con `tools/physics_tiempos.py`.
En esta máquina (Python 3.13, Linux, sobre los ejemplos): el cálculo baja de 1 ms en 325 de 332; el cálculo
más el paso a paso, en unas 225 (entre 223 y 235 según la ejecución).

**Cambio (`sustituciones.py`).** El 96 % del paso a paso era volver a ejecutar la operación observando cada
línea. Los cálculos cortos se siguen observando así; los que pasan de 2 000 líneas se repiten con
`sys.monitoring` (Python 3.12+), que apaga las líneas que ya no pueden aportar un paso. En 3.11 todo sigue
como antes. Suma de las 332: de 830–990 ms a 670–740 ms (tres ejecuciones alternadas); la mediana no cambia
de forma apreciable.

**Efecto en el texto.** Cinco operaciones con bucles largos enseñan ahora pasos posteriores al bucle que
antes se perdían al agotar el tope de líneas. En los ejemplos, valores y sellos son idénticos y ningún paso
anterior desaparece. `tests/test_fisica_trazador.py` compara los dos observadores.

**Sin cambiar.** El cálculo no se ha tocado. Las 7 operaciones que pasan de 1 ms son simulaciones,
integraciones numéricas o álgebra simbólica; lo que dice la tabla sobre compilarlas o vectorizarlas es una
estimación no probada.

# 9.413 Contenido del paso a paso (2026-12-22)

Medido sobre los ejemplos de las 332 operaciones (3.251 sustituciones):

- **Comprobaciones aparte.** 575 sustituciones de 256 operaciones solo sirven al sello (no llegan a ningún
  resultado). Se rotulan «Comprobación: …» y van juntas, después de los cálculos y antes de «Resultados».
  La clasificación sale del código de cada operación; lo que no se puede seguir queda como cálculo. Se ha
  revisado a mano una muestra, no las 575.
- **Números sustituidos.** Sin sustitución numérica quedaban 602 y quedan 178 (sobre todo `sum`/`max` de
  generadores y llamadas al integrador simbólico). Ahora se evalúan índices (`ts[i+1]`, `m[-1]`), constantes,
  datos leídos y funciones auxiliares; si no se puede, se muestra la fórmula y el resultado.
- **Legibilidad.** No se escribe la unidad «1»; en restas de números casi iguales se muestran más cifras.
- **LaTeX.** Las 3.506 fórmulas del desarrollo compilan con `pdflatex` (antes fallaban 3 de las del motor).

Valores y sellos de los ejemplos: idénticos. El paso a paso tarda un 5 % más (663 → 699 ms la suma, +0,06 ms
la mediana); `PHYSICS_TIEMPOS.md` se midió antes de este cambio.

# 9.414 Paso a paso sin código ni repeticiones (2026-12-22)

- **Símbolos** (`physics/simbolos_nombres.py`): los nombres internos se escriben como símbolos de física con
  subíndices y potencias (`t·t` → t², `xs[i+1]` → x_{i+1}, `v_h_plus` → v_{+h}). Si dos nombres de una
  operación darían el mismo símbolo, conservan el nombre completo. Muchas palabras sin símbolo habitual
  («semianchura», «pendiente») se escriben tal cual.
- **Sin código.** Las sustituciones ya no enseñan la expresión de Python. Las que no se pueden escribir como
  matemáticas (124 de 3.190) muestran solo símbolo y valor.
- **Sin repeticiones.** Se omite la sustitución que la fórmula del motor ya enseña con sus números, el
  «antes/después» cuyas cifras ya están a la vista y las expresiones `v(t)=…` repetidas en los resultados.
- **Datos y resultados** van maquetados. Si una lista no cabe en un paso se acorta.
- **Corregido** un fallo introducido en §9.413: `float()`/`int()` podían salir escritos como funciones.
- Las 4.286 fórmulas compilan en `pdflatex` y se interpretan con el KaTeX de la app. Se han mirado en imagen
  dos o tres operaciones, no las 332.

Valores y sellos de los ejemplos: idénticos. **Coste:** la suma del paso a paso de las 332 pasa de 542 a 750 ms
(+38 %, +0,4 ms en la operación típica); `PHYSICS_TIEMPOS.md` es anterior a §9.413 y §9.414.

### 9.415 Comprobación plegada y revisión en imagen del paso a paso (2026-12-22)

- **Plegado.** La pantalla oculta los pasos «Comprobación: …» y ofrece la casilla «Ver comprobación (N)».
  La traza y el informe los conservan.
- **Revisión en imagen.** Se miraron las 332 operaciones en 39 láminas a tamaño reducido (maquetación y
  símbolos; **no** se repasaron las cifras una a una).
- **Corregido a raíz de la revisión:**
  - unidades mal deducidas del nombre de la clave (J/kg salía como kg, kg/s y Pa·s como s, m⁻³ como m³,
    `T_H`/`T_C` como henrios y culombios) y el guion de «sin unidad», que se leía como un menos;
  - masas `m1`, `m2` escritas como potencias en el texto del motor;
  - derivadas (`dr_dt`) con punto encima; `inf`, `None`, `True`/`False`, `-0`;
  - subíndices Unicode largos en los títulos de paso;
  - fórmulas más anchas que la pantalla: ahora se parten en varias líneas o se reducen (`render.js`, solo en
    Física), y los registros largos de las tablas van con un elemento por línea.
- **Comprobado** con `render.js` en Chromium a 760 px: 332 páginas, 0 errores de KaTeX, 0 páginas que se
  salgan. Las 4.286 fórmulas compilan en `pdflatex`. Valores y veredictos de los 332 ejemplos, idénticos.
  Tras los arreglos se volvieron a mirar en imagen 8 operaciones, no las 332.
- Lo que quedaba aquí (7 fórmulas muy reducidas y sin probar en la app) se cierra en §9.416.

### 9.416 Fórmulas anchas, fila a fila, y comprobación dentro de la app (2026-12-22)

- Las tablas `aligned`/`gathered` del motor que no caben se componen fila a fila, y cada fila se parte; los
  paréntesis elásticos pasan a fijos solo si hace falta para partir.
- El ajuste se repite cuando cargan las fuentes de KaTeX (antes se medía sin ellas) y al cambiar el ancho.
- **Comprobado** en el propio `VisorTrazaFisica` con QtWebEngine (Linux, sin pantalla, panel de 689 px):
  las 4.286 vistas con fórmula de las 332 operaciones, 0 errores, 0 desbordes y ninguna fórmula por debajo
  del 75 %. El redimensionado se probó a 800, 1500 y 1100 px de ventana en 10 operaciones.
- **No comprobado:** en Windows ni con pantalla real; paneles mucho más estrechos pueden reducir más.

### 9.417 Constantes y subíndices con su símbolo en el paso a paso (2026-12-22)

- Las constantes del código se escriben con su símbolo (`R_GAS` → R, `K_COULOMB` → kₑ, `EPSILON_0` → ε₀,
  `C_LIGHT` → c, `hbar` → ħ, etc.).
- Los nombres pegados llevan subíndice (`TH` → T_H, `vx` → v_x, `Ez_aprox` → E_{z,aprox}). Es una lista
  cerrada leída del motor, para no convertir un diferencial (`dx`) en un subíndice; un nombre nuevo que no
  esté en la lista se escribe como en el código.
- Si dos nombres de una operación darían el mismo símbolo, ambos conservan el nombre completo.
- **Comprobado:** valores, veredicto y detalle del sello de las 332 sin cambios; las 4.284 vistas con
  fórmula en el visor (QtWebEngine, Linux sin pantalla) sin errores, desbordes ni fórmulas bajo el 75 %;
  las fórmulas compilan con pdflatex. Hay dos pasos menos (`dipol_electric_eixos`,
  `velocitat_deriva_densitat_corrent`): al coincidir el símbolo, se reconocen como repetidos del motor.
- **No comprobado:** no se han revisado en imagen las 332; en el texto del motor (no en las fórmulas)
  `T_H` sigue apareciendo como «T H».

### 9.418 Tiempos remedidos con el paso a paso actual (2026-12-22)

- `PHYSICS_TIEMPOS.md` regenerado con `tools/physics_tiempos.py` y `PHYSICS_TRAZABILIDAD_UI.md` comprobado con
  `tools/physics_trazabilidad_ui.py` (sin cambios: 332/332; 23 con gráfica).
- Cálculo solo: mediana 0,037 → 0,038 ms; 325 de 332 por debajo de 1 ms (igual que antes).
- Con paso a paso: mediana 0,74 → 1,98 ms y suma de las 332, 730 → 1145 ms; por debajo de 1 ms pasan de 226 a
  32. La medición anterior es previa a §9.413. No se ha aislado cuánto aporta cada cambio posterior; el perfil
  señala sobre todo la escritura en LaTeX de las sustituciones. No se ha optimizado en esta entrega.

### 9.419 Paso a paso más rápido y «T H» en el texto (2026-12-22)

- Caché de los símbolos (`simbolos_nombres.py`) y de la parte sin números de cada fórmula, y comparación barata
  antes de `ast.dump` (`sustituciones.py`). La salida del desarrollo de las 332 salió idéntica antes y después
  de este cambio.
- Antes y después medidos en la misma máquina con `tools/physics_tiempos.py`: cálculo, mediana 0,039 → 0,038 ms;
  con paso a paso, mediana 2,22 → 1,06 ms, suma 1317 → 876 ms y por debajo de 1 ms 19 → 148 de 332. No son
  comparables con las cifras de §9.418, tomadas en otra máquina. Es el tiempo de ejemplos repetidos: la primera
  vez que se pide cada fórmula la caché está vacía.
- En el texto del motor, un símbolo de una letra con subíndice sin Unicode se escribe pegado (`T_H` → «TH»).

### 9.420 Corrector sobre el texto del alumno (2026-12-22)

- La pestaña «Corregir desarrollo» deja de pedir JSON: se escribe una igualdad por línea y se devuelve el
  mismo texto marcado (bien, mal, arrastre, no evaluada), con el trozo señalado y la causa al lado.
  Módulos: `correccion_lectura.py`, `correccion_causas.py`, `correccion_escrita.py`. Sin IA y sin `eval`.
- Una causa solo se afirma si, con ese cambio, sale el número escrito. Con la fórmula delante se exige además
  que la fórmula cambiada coincida con la suya al variar los datos que nombra. Con solo el número se presenta
  como «Tu número sale así». Si nada lo explica, lo dice.
- **Comprobado:** escribiendo los resultados correctos del motor, 1.249 líneas en las 311 operaciones con
  plantilla, ninguna marcada como mal (comprobación contra el propio motor: solo demuestra que no hay falsos
  «mal» por lectura o nombres). Con números al azar, 950 «no sé», 1 causa (factor 2 por casualidad) y 2 sin
  marcar como mal. Errores puestos a propósito en `ciclo_carnot`: `tests/test_fisica_correccion_escrita.py`.
- **Límites:** no entiende prosa; las causas buscadas son una lista cerrada (logaritmo, seno/coseno, datos
  intercambiados, factor, término, signo, cociente, exponente, °C, grados, prefijos; como mucho dos a la vez y
  solo con fórmula); las causas se han probado caso a caso en pocas operaciones; no evalúa hipótesis físicas.
  21 operaciones no tienen plantilla (sus resultados no salen de un paso escalar).
- El corrector anterior por pasos (`corrector_procedimiento`) se conserva como API.

### 9.421 Corrector: unidades, dato culpable y sustitución (2026-12-22)

- Un banco de errores inyectados (`tools/physics_corrector_banco.py`) midió que §9.420 marcaba como mal 1.043
  de 1.045 respuestas correctas con prefijo (km, mV…), daba por buenas 1.041 con unidad de otra magnitud y
  casi nunca decía qué dato estaba mal.
- Añadido: conversión y comprobación de unidades (`correccion_unidades.py`); dato concreto sin convertir, al
  cuadrado, invertido, doble o mitad (`correccion_causas.por_dato`); número mal puesto al sustituir
  (`correccion_sustitucion.py`); número que es el de otra magnitud; magnitudes calculadas en varios pasos.
- **Medido tras el cambio** (mismo banco, el motor como referencia): 2.303 respuestas correctas y 751 con
  prefijo, ninguna marcada como mal; 751 con unidad equivocada, todas marcadas; en conversión sin hacer (×0,001)
  1.651 nombran el dato y 568 dan otra causa; con un dato al cuadrado, 2.007 y 81. «Nombra el dato» significa
  que la variable aparece entre las candidatas; a menudo son varias, porque en un producto dan el mismo número.
  Con números al azar: 950 «no sé», 1 causa casual.
- El banco comprueba qué dice el corrector ante errores generados por él mismo, no errores reales de alumnos.

### 9.422 Esquemas generados desde el cálculo (2026-12-22)

- Hasta ahora los diagramas §9.15.3 eran editores que se rellenaban a mano; ningún resultado llegaba a ellos.
  La pestaña «Esquema» dibuja ahora, al calcular, con los datos y resultados del motor, y exporta SVG, PDF y PNG.
- 31 operaciones (`physics/esquemas.py`): planos inclinados (3), choques (3), proyectil, Atwood, viga, escalera,
  fuerzas en un punto (2), movimiento circular, lente delgada, Snell, incidencia normal, circuitos (7), Carnot
  T-S, Otto p-V, proceso p-V, pared térmica, cargas puntuales (2), niveles hidrogenoides y pozo infinito.
- Si un modo no admite un dibujo honesto (reflexión total aparte, n > 6 en el pozo, cargas fuera de un plano
  de coordenadas, más de 6 ramas o montaje mixto) no se dibuja. Cada dibujo declara qué está a escala y qué no.
- **Comprobado:** los 31 con su caso de muestra: SVG válido, coordenadas dentro del lienzo, revisados en imagen;
  geometría contra el cálculo en refracción, lente, plano, rozamiento y choques
  (`tests/test_fisica_esquemas.py`). Con otros datos pueden solaparse rótulos: no está comprobado.
  Sin probar en Windows ni en pantalla real.
- Aviso previo, no causado por esto: una prueba que muestre un resultado en `PhysicsLabPanel` pasa, pero el
  proceso termina con violación de segmento al cerrar (perfil de QtWebEngine sin liberar).

### 9.423 Corrector: formas de escribir, todos los resultados y cierre sin caída (2026-12-22)

- **Formas de escribir** (`correccion_formato.py`): viñetas, conectores («por tanto», «⇒»), comentarios al
  final, «≈», potencias en superíndice o ×10^, millares con punto, «nombre: valor», cuentas en dos renglones,
  varias en uno, LaTeX, negrita Markdown y unidades dentro de la cuenta. Medido con
  `tools/physics_corrector_estilos.py` sobre 232 operaciones: antes 8 de 14 estilos no se entendían en ningún
  caso; después los 14 en todos, y con el valor multiplicado por 1,37 los 14 siguen saliendo mal.
- **Todos los resultados** (`correccion_resultados.py`): vectores, listas y diccionarios se piden componente a
  componente y se admite «v = (1, 2, 3)». Las 332 operaciones tienen plantilla (antes 311); rellenada con los
  valores del motor, 2.171 líneas y ninguna marcada mal (no prueba que el motor calcule bien).
- **Sigue sin hacer:** entender frases o razonamientos; plantillas de más de 30 renglones se cortan; de las
  series largas solo se piden máximo y mínimo cuando no hay otro resultado.
- **Caída al salir**: las páginas web se destruyen antes que su perfil (`latex_view.py`). Probado en las
  pruebas y abriendo y cerrando la vista en Linux sin pantalla.

### 9.424 Mapa del cálculo y rótulos que no se pisan (2026-12-22)

- **Mapa del cálculo** (`esquemas_calculo.py`): datos, pasos y resultados, con una flecha cuando un nombre
  aparece en la fórmula del siguiente. Sale de los pasos que ejecuta el motor; no es el montaje físico.
  329 de 332 operaciones (las 3 restantes solo devuelven ceros o series). **Límite:** 1.242 de 2.156
  resultados quedan unidos a un paso; el resto el motor lo calcula en código que la traza no observa
  (vectores, bucles) y se dibuja a trazos.
- **Rótulos**: el lienzo coloca los textos al final y aparta los que se pisan. Con
  `tools/physics_esquemas_banco.py` (datos multiplicados al azar por 0,3–3): antes 26 de 559 dibujos con
  rótulos montados; después 1 de 559 (1 de 2.796 en 100 vueltas). El ancho de letra es una estimación.

### 9.425 Sesenta operaciones con dibujo físico (2026-12-22)

- De 31 a 60: oscilador (libre y amortiguado), tubos, Doppler, doble rendija, red, fibra, Brewster, Venturi,
  flotación, compuerta, vasos comunicantes, intercambiador, peralte, cúpula, péndulo, frenado viscoso, río,
  Lennard-Jones, círculo de Mohr, Hohmann, órbita, carga en campo, selector, espectrómetro, hilos, varilla,
  cuerpo negro y regla de la palanca. Las otras 272 tienen solo el mapa del cálculo (§9.424).
- Revisando las imágenes salieron tres errores de dibujo (campo del selector al revés, impulsos de Hohmann sin
  invertir al bajar de órbita y líquido ligero en la rama equivocada), corregidos y con prueba propia.
- `tools/physics_esquemas_banco.py 40`: 2.112 dibujos sin rótulos montados (ancho de letra estimado); 270
  juegos de datos al azar rechazados por el motor y 18 sin dibujo (órdenes de difracción no visibles).
- **No probado:** la mayoría de los dibujos solo se han revisado a ojo con los datos de ejemplo.

### 9.426 Corrector: grados Celsius donde van kelvin (2026-12-22)

- Si el número sale con una o todas las temperaturas en °C (o con 273,15 sumado de más), se nombra la
  causa. Probado con dos casos de Carnot; la detección mira nombres que empiezan por «T».

### 9.427 Mapa del cálculo para las 332 operaciones (2026-12-22)

- Los resultados sin fórmula que los una a un dato se enlazan **por perturbación**: se cambia cada dato,
  se recalcula y se ve qué resultado se mueve (línea a trazos). Antes: 329 mapas y 1.242 de 2.156
  resultados enlazados. Ahora: 332 mapas y 2.091 de 2.171 (1.248 por fórmula y 843 por perturbación).
- 80 resultados quedan sueltos: no cambian con ningún dato numérico que el motor admita.
- Una perturbación muestra que hay dependencia con los datos de ese ejemplo; no que no la haya en otros.
- Medido aquí: mediana 3,1 ms, p95 50 ms, máximo 2,27 s (`navier_stokes_canal_2d`). Se calcula al elegirlo.

### 9.428 Vista «Cómo varía» (2026-12-22)

- Curva de un resultado frente a un dato, entre ×0,25 y ×2,5 de su valor, con cada punto calculado por
  el motor; se corta donde el motor rechaza el dato. Se eligen dato y resultado.
- Disponible en 307 de 332 operaciones (las demás no tienen un dato numérico suelto que mueva un resultado).
- Tiene un presupuesto de 1,5 s: en las operaciones lentas la curva sale con menos puntos.

### 9.429 Dibujo físico en 322 operaciones (2026-12-22)

- De 60 a 322. Módulos nuevos por tema: `esquemas_sistemas_opticos`, `esquemas_ondas_em`,
  `esquemas_niveles`, `esquemas_electrico`, `esquemas_particulas`, `esquemas_cuerpos`, `esquemas_medios`,
  `esquemas_curvas`, `esquemas_montajes`, `esquemas_fuentes`, `esquemas_diagramas`.
- Sin dibujo (10): acoplamiento de momento angular, pozo de potencial 1D por tipo, degeneración,
  ecuaciones de Maxwell en forma integral, masas efectivas, números adimensionales, operadores diferenciales, potenciales
  gauge, propagación de errores y verificación de contorno.
- No todos son dibujos del montaje: parte son gráficas, diagramas de niveles o de bloques. Cada uno dice
  al pie qué está a escala y qué es esquemático.
- Un dibujo solo se muestra en los modos que representa (p. ej. no hay telescopio para una lupa).
- La revisión visual encontró errores físicos, corregidos: barrera de la unión p-n (restaba la tensión
  inversa), rozamiento dibujado con Fr = 0, eje del disco y de la lámina en el plano en vez de
  perpendicular, y una fuerza nula dibujada como flecha.
- `tools/physics_esquemas_banco.py 25`: 6.878 dibujos con datos al azar sin rótulos montados (ancho de
  letra estimado); 1.159 juegos rechazados por el motor y 13 sin dibujo.
- **No probado:** los dibujos se han revisado a ojo, casi siempre con un único juego de datos; que no
  haya rótulos montados no demuestra que la física del dibujo sea correcta en otros casos. Solo unos
  pocos tienen prueba de geometría. Sin probar en Windows ni en la ventana real.

### 9.430 Auditoría automática de dibujos, mapa y fórmulas (2026-12-22)

- **Signo de los datos:** se cambió el signo de cada dato y se miró si el dibujo reaccionaba (71 casos sin
  reacción, revisados). Errores corregidos: la onda plana se dibujaba igual en cualquier dirección; el
  selector trazaba recta una partícula que se desvía; la doble rendija no situaba el punto pedido; el dipolo
  no seguía su eje; la fuerza sobre la espira no tenía sentido; el momento angular ignoraba r_CM y v_CM;
  el trazado de rayos perdía el signo de la altura; faltaban las cargas en los conductores concéntricos.
- **Datos ausentes o extremos:** ocho modos se quedaban sin dibujo por un dato opcional; seis ya dibujan.
  Los dos restantes son degenerados (velocidades nulas, tiempo de 10⁶ s).
- **Contraste:** los niveles vecinos que calcula el dibujo (hidrogenoide, oscilador, rotor) coinciden con
  los que da el motor al pedírselos.
- **Mapa:** salía código del programa en 190 de 2.086 fórmulas; ahora ninguna (las que no se pueden escribir
  se cuentan al pie). Con más de 40 flechas se abre siguiendo un solo resultado; se puede elegir otro o todos.
- **No probado:** la auditoría detecta dibujos que no reaccionan, no dibujos que reaccionen mal. Sigue sin
  haber revisión independiente de la física de cada dibujo, ni prueba en Windows.

### 9.431 Explorar el problema moviendo un dato (2026-12-22)

- En la vista «Dibujo»: se elige un dato y un control lo mueve de ×0,2 a ×3 (enteros, ±10); el motor
  recalcula, el dibujo se rehace y se ven los resultados junto a los del enunciado. «Animar» recorre el
  intervalo y «Volver» restaura. Si el motor rechaza el valor, se dice por qué.
- Disponible en las 298 operaciones con dibujo y algún dato numérico suelto. En 262 el dibujo cambia al
  mover el dato elegido por defecto; en las demás cambian los resultados escritos o nada visible.
- Probadas 5.420 posiciones (cuatro por dato): ninguna excepción; 9 tardaron más de 200 ms.
- Corregido: «transmitancia T» y dos fracciones salían con unidad (teslas, faradios, henrios).
- **No probado:** no hay prueba en ventana real ni en Windows. En una de las pasadas con cuatro procesos
  se cayó un proceso de pruebas (violación de segmento en la prueba del informe HTML); no se reprodujo en
  8 pasadas posteriores ni en 4 sin este cambio, y la causa no está determinada.

### 9.432 Seis operaciones más rápidas, con los mismos resultados (2026-12-22)

| Operación | Antes (ms) | Ahora (ms) | Cambio |
|---|--:|--:|---|
| `navier_stokes_canal_2d` | 79–98 | 38 | con divergencia exactamente nula la presión es nula: no se transforma |
| `esperanzas_hidrogenoides` | 2,4 | 0,73 | recurrencia sobre toda la malla |
| `rotacion_libre_euler_general` | 2,3 | 0,87 | RK4 por componentes, mismas operaciones y orden |
| `periodo_oscilacion_cuadratura` | 2,1–3,3 | 1,55 | la malla gruesa reutiliza los nodos de la fina |
| `simulacion_calor_1d` / `2d` | 8,0 / 12,4–12,7 | 7,0 / 11 | vistas de los búferes cortadas una vez |

- **Igualdad:** las 332 con su ejemplo (valores, sellos y pasos) y 720 casos al azar de estas seis (incluidos
  los rechazados) salen idénticos al código anterior. Los casos al azar no forman parte del repositorio.
- Tiempos de cálculo en una máquina de 4 hilos, mínimo de varias repeticiones; no son un umbral.
- `operadors_diferencials_maxwell` (17 ms) sigue igual: su tiempo es álgebra simbólica de MathLab.

### 9.433 Pruebas de Física más rápidas (2026-12-22)

- `python tools/physics_tests.py` ejecuta las pruebas de Física, arquitectura y LaTeX en paralelo, dando a
  pytest la carpeta y filtrando por nombre. Con los ficheros sueltos recorría `tests/` una vez por fichero:
  la recogida tardaba 14,6 s por proceso y ahora 2 s. Se recogen las mismas pruebas.
- La prueba de claves repetidas ya no retiene en memoria los árboles de los ~1.500 ficheros de prueba
  (12,7 → 6 s) y la de «hay mapa para todas» se reparte en ocho trozos.
- En una máquina de 4 hilos: 43–54 s en tres ejecuciones, frente a 59–78 s con la orden anterior. 3.241
  pasan, 1 omitida, 2 fallos esperados. CI no se ha cambiado.
- Las puertas de arquitectura de todo `src` leen y recorren cada fichero una sola vez y guardan solo
  importaciones, nombres visibles y anotaciones: el fichero pasa de 29,6 s a unos 14 s. Con un módulo con
  cuatro infracciones inyectadas, antes y después fallan igual.

# 9.434 Validación externa: exámenes universitarios resueltos y más ejemplos de OpenStax

Matriz ejecutable: **249 casos en alcance, 249 coinciden, 0 difieren** (antes 114): 83 UPC/EAFO, 5 de MIT, 27 de Saskatchewan, 1 de la LMU, 2 de la NTNU, 13 de Dispositivos Electrónicos UPC y 112 de OpenStax oficiales,
2 analíticos, 4 experimentales. Operaciones con caso oficial: **99 de 332** (233 sin él; 230 sin ningún caso externo).

- UPC (`validacion_examenes_upc.py`, U01–U18): Física (parciales 2018, 2020, 2021, 2021-22) y Electromagnetismo (parciales 2020, 2022, 2024, 2025 y finales
  2021–2024) y final EAFO 2024. Fuente leída como imagen: la capa de texto de esos PDF pierde los signos menos. Tolerancias 0,5–1 % por el
  redondeo y por K = 9·10⁹; una energía oficial truncada («13 µJ» por 13,5) lleva 4 %.
- OpenStax (`validacion_openstax.py`, OS51–OS78): impulso, rodadura, onda electromagnética, pozo, fisión, fuerza magnética, selector de velocidades, efecto Hall, ciclotrón, Biot-Savart, dieléctrico, Lorentz, inductancia mutua, calorimetría, tobera, solenoide, onda plana,
  resistencias, RL, fem de movimiento, reflexión total, cuerpo negro, cuantización, hidrógeno, degeneración y oscilador.
- **Discrepancias con la solución oficial, no incluidas en la matriz** (2): parcial 09/04/2025 P1b, la solución da
  Ex = −0,455·Ka/R y el motor +0,455 (con λ = a·sin(θ/4) la integral ∫sin(θ/4)·cos θ es negativa, luego Ex > 0:
  errata de signo); parcial 04/04/2022 P3d, la carga se imprime positiva (3,54·10⁻¹⁴ C) pese a ρ = −4ε₀.
- MIT 3.091SC (`validacion_examenes_mit.py`, M01–M02): fracción de vacantes en cobre. Para no derivar la entropía en el
  test, `vacantes_concentracion` admite ahora el prefactor A del enunciado.
- MIT 10.302 (M03): aguja con punta aislada; `aleta_e_intercambiador_cruzado` admite ahora `diametro_m`,
  `punta_adiabatica: true` y devuelve `T_extremo_K`.
- MIT 3.091SC (M04): longitud de difusión; `difusion_arrhenius` admite `D_m2_s` dado en lugar de `D0_m2_s` y `Q_J_mol`.
- University of Saskatchewan PHYS 117.3 (`validacion_examenes_usask.py`, S01–S14, respuestas oficiales de 2015, 2016, 2019 y 2021):
  empuje, continuidad, Venturi, Poiseuille, niveles sonoros, bloque contra muelle, tubo cerrado, desintegración y lente. Motor ampliado: cuerpo por
  masa (densidad o pesada sumergida), caudal másico, radios, Venturi y longitud por Poiseuille; fuente puntual solo con
  niveles; muelle fijo a una pared; velocidad del sonido por temperatura; decaimiento desde dos actividades. Un dato del fluido solo se omite declarando
  `fluido_ideal`, `horizontal`, `seccion_uniforme` o `solo_diferencia`.
- LMU München PN1 WS 2018/19 (`validacion_examenes_lmu.py`, L01): despegue vertical; `leyes_newton` admite `gravedad_m_s2`.
- NTNU Taiwán, final dic. 2025 (`validacion_examenes_ntnu.py`, N01): `rotacion_radio_variable`; la masa es relleno declarado.
- UPC Dispositivos Electrónicos (`validacion_examenes_dispositivos.py`, D01–D10): cuestiones de fundamentos, un examen final de 2020, un ejercicio de unión PN y una
  entrega resuelta. `calculadora_semiconductors_fermi_i_dopatge` admite `ni_m3` (sin Eg, Nc ni Nv) y
  `sin_transporte` (sin movilidades); `union_pn_canonica` admite `ni_m3` y `eps_r` en lugar de `material_id`. En D09 los
  índices h, k, l son relleno declarado.
- Cambio del comparador: `cantidad` admite índices de vector (`r_CM.1`).
- Descartados a propósito porque el test habría tenido que derivar un dato: generador (ω a partir de un cuarto de vuelta),
  sonido (rms a partir de la amplitud), Bernoulli (velocidades a partir del caudal), equilibrio térmico (capacidades m·c).

**No demostrado:** cada caso valida solo las magnitudes listadas. La búsqueda **no** ha recorrido todas las universidades ni
todos los cursos: copias locales de exámenes y material resuelto de UPC (parte), OpenStax vols. 1–3 (parte), algunos cursos de MIT OCW
(con casos solo de 3.091SC y 10.302) y una parte de los exámenes de Saskatchewan. De Europa fuera de la UPC solo se han abierto la LMU, Halle y TUM. En Asia: NTNU (Taiwán); el examen de ingreso de Kioto (2026) publica intenciones y respuestas simbólicas; la tarea resuelta de Chonnam (Corea) no incluye enunciados; en China solo se localizaron plataformas de documentos de terceros.

# 9.435 Interfaz del panel (2026-12-22)

Sin cambios en el motor. Módulos nuevos: `ui/physics_selector.py` (nombres legibles y buscador, Ctrl+F),
`ui/physics_formulario.py` (un campo por dato, sincronizado con el JSON, que sigue siendo la fuente de verdad) y
`ui/physics_resultados.py` (tabla de resultados e hipótesis; las series largas se recortan y completas quedan en «Informe»).

- Siete pestañas fijas; las herramientas interactivas, en el menú «Herramientas».
- Elegir una operación o editar un dato recalcula (150 ms después). El sello muestra solo el veredicto
  («Verificado», «Discrepante», «Solo numérico»); método y detalle, al pasar el ratón.
- Los lienzos usan los colores del tema; en el cuerpo libre las puntas de flecha se dibujaban al revés.
- Medido en un contenedor Linux sin pantalla, las 332 con su ejemplo (abrir y calcular): mediana 21 ms, percentil 95
  65 ms, máximo 490 ms (`operadors_diferencials_maxwell`, por el motor).
- Pruebas: `tests/test_fisica_interfaz.py`.

**Límites:** sin probar en Windows ni con pantalla real. Las tildes de nombres y etiquetas salen de una lista cerrada;
los nombres se derivan del identificador (quedaban algunos en catalán o abreviados; resuelto en §9.436). Las etiquetas de los resultados y de las
herramientas interactivas no se han revisado una a una.

### 9.436 Nombres en castellano, los diez dibujos que faltaban y revisión de los demás (2026-12-22)

**Nombres.** `physics/nombres_operaciones.py` da un nombre en castellano a cada una de las 332 operaciones (antes
se derivaba del identificador y salían en catalán o abreviados). El identificador no cambia. Una prueba exige que
estén las 332 y que no se repitan.

**Dibujos que faltaban.** Las diez operaciones sin dibujo ya lo tienen (`esquemas_campos.py`,
`esquemas_cuanticos.py`, `esquemas_medidas.py`). El de las ecuaciones de Maxwell es cualitativo y el pozo de
potencial solo cubre el tipo `racional_upc`.

**Revisión.** Se miraron en imagen las 332 sobre sus datos de ejemplo. Errores encontrados y corregidos:

- fuerza hidrostática: la flecha de presión no era perpendicular a la placa;
- condiciones de contorno generales: la normal (del medio 1 al 2) apuntaba al medio 1;
- reacción con varios cuerpos: se dibujaba un producto habiendo tres;
- desintegración de una partícula: se dibujaba como un proyectil contra un blanco;
- balances de volumen de control: las flechas de calor y trabajo no seguían el signo;
- textos: velocidad de deriva ausente, datos sin unidades, restos en catalán y expresiones con `*` y `^`; en el
  calor 2D, bordes fríos en rojo; en el choque relativista, ruido de redondeo rotulado como velocidad.

`tests/test_fisica_esquemas_fisica.py` lee la geometría del SVG y comprueba perpendicularidad, sentidos,
recuentos y proporciones en los casos corregidos y en parte de los nuevos.

**No comprobado:** la revisión la hizo quien generó los dibujos, no una persona independiente; las comprobaciones
automáticas cubren unas decenas de operaciones, no las 332; solo se miró el ejemplo de cada una (otros modos y
otros signos pueden tener errores); no se probó en Windows ni en pantalla real.

### 9.437 Corrector, datos sin signo, trazabilidad y bucles (2026-12-22)

**Corrector.** Tres añadidos, todos deterministas y sin IA:

- Frases (`correccion_prosa.py`): de «como el gas es ideal, QH = … J» o «η vale 0,5» se saca la igualdad. Solo si el nombre es una magnitud del problema (o el último de una frase de tres palabras o más antes del «=»); una frase negada no se toma.
- Otro método: un paso con una magnitud que el motor no calcula se comprueba como cuenta (marca «≡») y su valor sirve para las líneas siguientes. No se juzga si ese paso es físicamente el que toca. Solo se marca mal cuando la cuenta es de números puros; con nombres que no cuadran queda sin evaluar.
- Hipótesis (`correccion_hipotesis.py`), lista cerrada: con o sin rozamiento, sin amortiguamiento, choque elástico o inelástico y energía cinética, proceso isotermo, isobaro, isocoro o adiabático, y «no relativista». Si los datos no lo deciden, se dice que no se comprueba. Una frase fuera de la lista no se evalúa.

Banco de respuestas: ninguna respuesta correcta de `physics_corrector_banco.py` marcada como mal (2.434 de esas), y los 14 estilos de escritura reconocidos en 260 operaciones. Ese banco no prueba frases ni hipótesis: esas solo tienen los casos de `test_fisica_correccion_escrita.py`.

**Datos sin signo** (`entradas_fisicas.py`). Clasificación por clave, con excepciones por operación cuando la misma letra significa otra cosa. Quedan fuera a propósito cargas, corrientes, campos, posiciones, velocidades, temperaturas que pueden venir en °C, incrementos, radios de curvatura, índices, permitividades y la altura del taco sobre el centro de la bola. La clasificación es de criterio y solo cubre las claves que aparecen en los ejemplos.

**Trazabilidad de la interfaz.** `tools/physics_trazabilidad_ui.py` exporta el dibujo de las 332 (SVG, PDF, PNG) y las 23 gráficas (SVG, PDF, PNG, CSV, informe) y comprueba que cada archivo se abre y no está vacío; no mira su aspecto. La matriz por áreas usa `areas.py`: la asignación operación → área es nuestra, a partir del PHY-ID. Diez operaciones (experimentación, cómputo, fabricación, fotónica) no caben en las 36. Las áreas Maxwell y potenciales, Segundo principio, Ciclos y Partículas no tenían ninguna operación con caso oficial (estado posterior en §9.438).

**Bucles.** El paso a paso desarrolla las tres primeras vueltas de cada asignación de un bucle, numeradas, con un máximo de 24 pasos añadidos. Las demás vueltas, incluida la última, no se escriben.

### 9.438 Segundos caminos, casos nuevos y corrección paso a paso (2026-12-22)

**Segundos caminos** (`segundo_camino.py` y `segundos_*.py`). 116 operaciones vuelven a obtener magnitudes del resultado por una ruta distinta (integración o derivación numérica, raíces, balances, sumas de fasores). En los 332 ejemplos quedan 311 «verificado» y 21 «solo numérico»; antes eran 195 y 137. Límites:

- «verificado» cubre las magnitudes que la comprobación recalcula, no todas las del resultado; el detalle del sello dice cuántas son;
- los escribió quien escribió el motor: usan otro método, pero pueden compartir una mala interpretación del enunciado o una convención;
- varios solo cubren un modo de la operación (un tipo de lente, de proceso o de geometría);
- si no coinciden, ante el usuario el resultado queda «solo numérico» con el motivo, nunca «discrepa»: con ceros o factores de 10⁶ los métodos numéricos pierden precisión. La coincidencia exacta solo se exige en los ejemplos (puerta y pruebas);
- las 21 restantes son sustituciones directas en una fórmula, o no tienen una ruta independiente que se haya escrito.

**Fallos del motor encontrados al hacerlos, ya corregidos:**

- el momento lineal en el umbral de producción se dividía por c² en vez de por c, y salía con sello «verificado»;
- se admitía un rozamiento cinético mayor que el estático, y el bloque salía acelerando en contra;
- el sensor de combustible recortaba el nivel a [0, 1] sin avisar;
- la energía cinética umbral perdía precisión por cancelación.

**Ampliaciones:** `ciclo_carnot` admite el rendimiento en lugar de T_H, y el trabajo o el calor por ciclo en lugar de los datos del gas; `cambio_fase_energia` da ΔS (y la del universo si se da el foco); la conservación en partículas incluye π⁰, antiprotón, kaones y la extrañeza.

**Casos oficiales.** Diez ejemplos más de OpenStax (13 magnitudes): 262 de 262 coinciden en total. Cuatro ejemplos quedan declarados sin soporte (2:4.1, 2:4.9, 2:16.1 y 3:11.6). En una segunda tanda, cuatro problemas de final de capítulo con solución publicada (4.45, 4.55, 4.57 y 16.37; 7 magnitudes): 269 de 269 coinciden. Para el 16.37, `corrent_desplacament_camp_induit_condensador` admite área, separación y dV/dt en lugar de la corriente. Después, el problema 3:11.59 (π⁻ → μ⁻ + ν; 3 magnitudes) con una entrada alternativa de `decaimiento_cascada_tres_cuerpos` (desintegración en dos cuerpos en reposo, masas en MeV/c²): 272 de 272 coinciden, y las 36 áreas tienen al menos un caso oficial. Un caso por área no valida el resto de sus operaciones: siguen 228 de 332 sin ninguno. El modo de dos cuerpos tiene dibujo propio y pruebas en `test_fisica_desintegracion_dos_cuerpos.py`; en la interfaz se elige en «Forma de dar los datos», igual que la corriente desde la tensión y el Carnot inverso (`muestras.VARIANTES`). Última tanda: OpenStax 1:11.23a, 2:10.53 y 2:12.31 (7 magnitudes): 279 de 279 coinciden y quedan 225 de 332 operaciones sin caso oficial. 1:11.27 queda declarado sin resolver porque su respuesta publicada contradice la condición de rodadura con sus propios datos. Después se añadió 2:2.43b (energía de traslación por molécula): 280 de 280 y 224 operaciones sin caso oficial.

**Paso a paso** (`correccion_guiada.py`, botón «Paso a paso» del corrector). Lista los pasos del motor con su estado (bien, mal, arrastre, pendiente) y da una pista del siguiente en tres niveles: qué calcular, con qué fórmula y cuánto da. El orden de los pasos es el del motor; un desarrollo correcto por otro camino deja esos pasos como pendientes.

**Puerta.** `physics_cert_gate.py` exige además que cada segundo camino coincida en su ejemplo y detecte cada magnitud alterada un 7 %, y que ningún ejemplo quede «solo numérico» sin estar en una lista declarada. Sigue sin ser una certificación externa.

### 9.439 Endurecimiento de las 332 operaciones y segundos caminos (2026-12-23)

**Datos hostiles.** `test_fisica_endurecimiento.py` recorre las 332 operaciones (un caso por operación) cambiando cada dato de su ejemplo por valores hostiles. Se rechazan los infinitos y NaN donde no tienen sentido físico, se han puesto topes a pasos y estados que colgaban el cálculo y los fallos salen como errores del laboratorio. No cubre combinaciones arbitrarias de datos ni los modos que no tienen ejemplo.

**Segundos caminos.** Hay 327 registrados. En los ejemplos quedan 328 «verificado» y 4 «solo numérico» (antes 311 y 21). Sin segundo camino quedan cinco:

- `propiedades_sobrecalentado_agua` (consulta de tabla; su sello viene del motor);
- `reconstruccio_ona_restriccions_geometriches`, `actividad_optica`, `calculadora_fisica_nuclear_i_particules` y `secciones_eficaces_235u_evaluadas`, que quedan «solo numérico».

Límites, además de los de §9.438:

- los escribió quien escribió el motor; no son un oráculo externo;
- algunos (Dunham, secciones, Seidel) son la misma fórmula con otra implementación, que detecta errores de programación pero no de modelo;
- varios no se aplican fuera de las condiciones en que su ruta es válida (guiado débil, datos coherentes, un modo concreto); entonces el sello no cambia;
- la prueba de «sin falsas alarmas» usa seis variaciones aleatorias por operación, no todo el dominio.

**Errores de cálculo encontrados y corregidos:**

- `seidel_stop_desde_posicion`: con el stop entre superficies sumaba un espesor de más, y con el stop delante de la primera (índice 0) lo ponía detrás de ella. En el ejemplo, ε pasa de −0,496875 a −0,498986. El sello anterior no lo veía porque su comprobación compartía el error.
- `equilibrio_general_3d`: no normalizaba las direcciones, y la magnitud en newtons salía dividida por la longitud del vector dado (la versión 2D sí normalizaba).

**Convenciones que conviene revisar (no se han cambiado):**

- `niveles_moleculares_orden_superior` a `..._sexto_orden` usan E = … − H_e[J(J+1)]³ − L_e[J(J+1)]⁴…, como dice su documentación. Creo que la convención espectroscópica habitual es +H_e (sin verificar; contrastar con Huber–Herzberg). `..._dunham_completo` usa los Y con su signo;
- `fibra_dispersion_modal` usa la aproximación de guiado débil τ = L(n₁ − n₂)/c;
- `calculadora_medis_amb_perdues_general` mezcla c = 3·10⁸ con ε₀ de CODATA en la conductividad;
- varias operaciones de ondas planas toman η₀ = 120π aunque se dé c = 299 792 458 m/s;
- `triangulacio_radar_directe_i_reflexio_terra`: los datos del enunciado sobredeterminan la figura (en el ejemplo, unos 0,02 m en 108 m).

**Pruebas.** El recorrido del panel se reparte en ocho partes. Con `pytest-xdist` (ya en las dependencias de desarrollo), `tools/physics_tests.py` tarda unos 100–115 s en una máquina de 4 núcleos, frente a unos 240 s en serie: una medida de cada, sin repetir.

**Comprobado en local (2026-12-23):** 5.288 pruebas pasan, 1 omitida y 2 `xfail`; `physics_cert_gate.py` pasa; 280 de 280 magnitudes de la validación externa coinciden; 224 operaciones siguen sin caso oficial. No se ha ejecutado la CI ni se ha probado en Windows.

### 9.440 Signo de las constantes rotacionales superiores y tres rutas independientes (2026-12-23)

**Signo corregido.** En `niveles_moleculares_orden_superior` a `..._sexto_orden`, H_e, L_e, M_e, N_e y O_e entraban restando. Ahora suman: E = … − D_e[J(J+1)]² + H_e[J(J+1)]³ + L_e[J(J+1)]⁴ + … La referencia es la tabla de Dunham de Wikipedia (Y₀₃ = +He, Y₀₄ = +Le), que declara seguir a Huber y Herzberg (1979); no se ha consultado el libro. Para M_e en adelante se extiende la misma regla. Sustituye a las fórmulas de §9.90 y §9.113–§9.116.

`datos_dunham_exomol.py` compensaba el error cambiando el signo de los coeficientes ajustados, así que sus niveles no cambian (las pruebas contra ExoMol siguen pasando). Cambian los resultados de quien escribiera a mano una H_e o superior tabulada.

**Rutas nuevas**, que dejan en «solo numérico» dos ejemplos:

- `propiedades_sobrecalentado_agua`: ecuación IAPWS-IF97 de la región 2 (documento R7-97(2012), tablas 10 y 11; comprobada contra sus valores de control de la tabla 15). Solo verifica en nodos de la tabla. Entre nodos la interpolación no reproduce la ecuación y el sello es «solo numérico»; antes salía «verificado» por repetir la misma interpolación en otro orden. La región 3 no está cubierta.
- `calculadora_fisica_nuclear_i_particules`, modo defecto de masa: energía de enlace de AME2020, solo si la masa dada es la de ese nucleido (margen 2·10⁻⁶ u). Los demás modos no cambian.
- `reconstruccio_ona_restriccions_geometriches`: amplitud hallada con el vector de Poynting promediado en un periodo.

**Se quedan en «solo numérico» a propósito:** `actividad_optica` (la ley de Biot con la rotación específica dada es la propia definición) y `secciones_eficaces_235u_evaluadas` (entre nodos es una interpolación de datos evaluados, sin otra fuente en el repositorio). Marcarlas «verificado» sería repetir el mismo cálculo.

Comprobado en local: 5.302 pruebas pasan, 1 omitida, 2 `xfail`; la puerta pasa. Sin CI ni Windows.

### 9.441 Cinco ejemplos más de OpenStax (2026-12-23)

Casos OS99–OS103: ejemplos 2:9.5 y 2:9.6 (resistencia), 1:14.1 (fuerza sobre una presa) y 3:9.2 (niveles rotacionales del HCl, l = 1 y 2). Seis magnitudes nuevas; 286 de 286 coinciden y quedan 221 de 332 operaciones sin caso oficial (antes 224). Cubre tres operaciones que no tenían ninguno.

Para que el motor resolviera cada enunciado sin cálculos previos del test se admiten tres formas de entrada nuevas: el hilo por su diámetro o la resistencia a la temperatura de referencia (`R0_Ohm`), la molécula diatómica por sus dos masas y distancia, y la presa vertical por la profundidad del agua. La sustitución desde `R0_Ohm` sale «solo numérico». Tolerancias: las del redondeo impreso (2 % en 2:9.5, que da la resistencia con dos cifras).

Comprobado en local: 5.316 pruebas pasan, 1 omitida, 2 `xfail`; la puerta pasa. Sin CI ni Windows.

# 9.436 El corrector entiende los nombres que se enseñan (2026-12-25)

- `simbolos_nombres.con_nombres` deja a quien enseña el problema decir cómo llama a cada magnitud y en qué unidad la da. Con ello
  `correccion_escrita` y `correccion_guiada` leen y escriben esos nombres. Sin ese bloque, nada cambia salvo lo que sigue.
- `correccion_lectura` entiende «sen», «tg», «arctg», «raíz» y grados: «cos(30)» se prueba en radianes y en grados y vale el que explica
  el número escrito.
- Se avisa si el número es bueno pero la cuenta escrita da otro, y si se ha cambiado el seno por el coseno.
- Medido sobre los ejemplos de las operaciones, escribiendo cada resultado como lo enseña la app: antes, 563 bien, 84 falsos errores
  y 1626 sin entender; ahora, más del 99 % bien (`tests/test_physics_correct.py`). Es una medida de lectura, no de que corrija bien
  cualquier error de un alumno.
