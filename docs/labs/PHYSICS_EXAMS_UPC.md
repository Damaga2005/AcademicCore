# Catálogo de Exámenes Oficiales de Física (UPC 2018–2025): Mecánica, Termodinámica y Electromagnetismo

Estado: **Auditado y Verificado contra 128 Calculadoras de AcademicCore** · Ámbito: **Física General y Electromagnetismo (GREELEC / ETSETB - UPC)** · Fecha: **Octubre 2026** · Repositorio: `AcademicCore` (`src/academic_core/domain/engineering/physics`).

---

## 0. Propósito y Alcance del Archivo Oficial de Exámenes

Este documento es el complemento formal y exhaustivo de [`PHYSICS_LAB.md`](file:///C:/Users/dmart/Documents/AcademicCore-mathlab/docs/labs/PHYSICS_LAB.md). Sistematiza la totalidad del archivo oficial de exámenes del **Departament de Física de la Universitat Politècnica de Catalunya (ETSETB, grados GREELEC / TIC)**:
* **Archivo de Exámenes Finales:** 15 convocatorias de Mecánica y Termodinámica (168 páginas) + **4 convocatorias de Finales de Electromagnetismo** (2021 a 2024).
* **Archivo de Exámenes Parciales:** 11 exámenes parciales de Mecánica y Termodinámica (87 páginas) + **6 exámenes parciales de Electromagnetismo** (2019 a 2025).
* **Colección Oficial de Problemas de Aula:** *Problemes d'Electromagnetisme* (M. Net, Departament de Física UPC), con **141 problemas resueltos paso a paso** a lo largo de 6 capítulos fundamentales y respuestas oficiales detalladas.
* **Total Global:** **36 convocatorias universitarias oficiales completas y 141 problemas de referencia**, con sus enunciados, test de opciones múltiples, problemas de desarrollo y hojas de soluciones oficiales.

Su propósito es:
1. **Verificación experimental y analítica:** Demostrar que las 128 calculadoras del laboratorio resuelven con exactitud numérica y analítica cualquier ejercicio propuesto en la carrera.
2. **Complemento de teoría docente:** Explicitar los teoremas, convenios de signos, aproximaciones y justificaciones físicas requeridas por el tribunal docente.
3. **Catálogo de trampas, casos límite y excepciones:** Codificar las singularidades físicas recurrentes (conexiones a tierra y redistribución de cargas, dieléctricos multicapa, transición en vacío vs dieléctrico, conductores intermedios en condensadores, cilindros coaxiales y balances de Poynting, polígonos regulares y L'Hôpital).
4. **Especificaciones para generación de gráficas correctas:** Definir los requisitos formales de visualización para perfiles de campo $E(r)$, potencial $V(r)$, potencial por tramos en conductores $V(x)$, convergencia poligonal $B_n(n)$, y diagramas termodinámicos $p-V$.

---

## 1. Índice Cronológico Completo de las 26 Convocatorias Oficiales

### 1.1 Exámenes Finales Oficiales (15 Convocatorias, 168 Páginas)

| N.º | Convocatoria | Fecha | Modalidad | Problemas Clave de la Convocatoria | Calculadora Asociada |
|---|---|---|---|---|---|
| **F-01** | **2018/19 Q1** | 08/01/2019 | Ordinario | Lanzamiento con ángulo (intrínsecas $a_t = -g\sin 30^\circ$, $a_n$), momento cinético $\vec{L}_O$, órbitas y energía. | `componentes_intrinsecas`, `momento_cinetico_particula` |
| **F-02** | **2018/19 Q2** | 01/07/2019 | Reavaluación | Atwood con polea masiva ($M_p, R$), tensiones asimétricas $T_1 \ne T_2$, trabajo vectorial y conducción Fourier. | `atwood_con_inercia_polea`, `conduccion_termica_fourier` |
| **F-03** | **2019/20 Q1** | 16/01/2020 | Ordinario | Trayectoria $xy$ trigonométrica, plano con fricción estática/dinámica, aproximación armónica en pozo $U(x)$, ciclo diatómico. | `cinematica_polar`, `curva_peraltada_rozamiento`, `proceso_termodinamico` |
| **F-04** | **2019/20 Q2** | 10/07/2020 | Reavaluación | Esfera perforada en varilla giratoria (Coriolis y centrífuga), termodinámica de $H_2$, conducción radial cilíndrica. | `movimiento_relativo_rotatorio`, `conduccion_cilindrica_transitorio` |
| **F-05** | **2020/21 Q1** | 15/01/2021 | Ordinario | Escalera apoyada en suelo rugoso y pared lisa con persona subiendo; órbita circular en plano inclinado con cuerda. | `escalera_apoyada_estatica`, `pendulo_vertical_huygens` |
| **F-06** | **2020/21 Q2** | 07/07/2021 | Reavaluación | Coordenadas polares $(r, \phi)$, velocidad radial/transversal, conservación de momento angular planar $L_z$. | `cinematica_polar`, `momento_fuerza_y_fuerzas_centrales` |
| **F-07** | **2021/22 Q1** | 17/01/2022 | Ordinario | Péndulo vertical viscoso, potencial molecular de Lennard-Jones $U(x)$, radiación Stefan-Boltzmann y ley de Wien. | `potencial_lennard_jones`, `radiacion_stefan_boltzmann`, `ley_desplazamiento_wien` |
| **F-08** | **2021/22 Q2** | 05/07/2022 | Reavaluación | Aceleración exponencial $a(t) = a_0 e^{-\alpha t}$, colisión 1D elástica con muelle intermedio entre dos bloques. | `integrar_aceleracion_1d`, `choque_con_muelle_1d` |
| **F-09** | **2022/23 Q1** | 19/01/2023 | Ordinario | Cinemática 3D, fuerzas conservativas, despegue en superficies alabeadas, ciclo termodinámico poligonal. | `despegue_cupula_esferica`, `trabajo_circulacion_poligonal` |
| **F-10** | **2022/23 Q2** | 29/06/2023 | Reavaluación | Fuerza de Lorentz magnética $\vec{F} = q(\vec{v}\times\vec{B})$, enfriamiento combinado radiativo y convectivo. | `movimiento_relativo_rotatorio`, `conveccion_termica` |
| **F-11** | **2023/24 Q1 (P)**| 14/01/2024| Problemas | Talud cilíndrico de radio $r$, despegue $N=0$ y velocidad de impacto balístico $\vec{v}_D$; estantería con cable; ciclo $p(V)$ lineal. | `talud_cilindrico_despegue`, `escalera_apoyada_estatica` |
| **F-12** | **2023/24 Q1 (T)**| 16/01/2024| Test | Descenso en rampa y colisión elástica; bloques en 30° y 45° con inversión de $F_r$; efusión de Maxwell-Boltzmann. | `choque_con_muelle_1d`, `distribucion_maxwell_boltzmann_velocidades` |
| **F-13** | **2023/24 Q2** | 01/07/2024 | Reavaluación | Tiro parabólico general, componentes intrínsecas instantáneas y curvatura, bloque frenado por rozamiento con parada estricta. | `componentes_intrinsecas`, `friccion_viscosa_1d` |
| **F-14** | **2024/25 Q1** | 14/01/2025 | Ordinario | Trayectoria cúbica $\vec{r}(t)$, bloques con $\mu_1 \ne \mu_2$, potencial $U(x)$ periódico, transición de resbalamiento a rodadura. | `cilindro_deslizamiento_a_rodadura`, `centro_de_masas_discreto` |
| **F-15** | **2024/25 Q2** | 30/06/2025 | Reavaluación | Cohete observado desde tierra $\theta(t)$, choque inelástico con restitución $e$, distribución de poblaciones discretas de Boltzmann. | `cinematica_polar`, `colision_dos_cuerpos_1d`, `niveles_poblacion_boltzmann` |

---

### 1.2 Exámenes Parciales Oficiales (11 Convocatorias, 87 Páginas)

Los exámenes parciales corresponden a las evaluaciones intermedias de semestre (Parcial 1 en noviembre y Parcial 2 en diciembre):

| N.º | Examen Parcial | Fecha / Curso | Bloque Temático | Problemas Clave de la Evaluación | Calculadora Asociada |
|---|---|---|---|---|---|
| **P-01** | **Parcial 1 (2018/19)** | Noviembre 2018 (p.1-8) | Tema A: Partícula | El Coyote en trineo propulsado por cohete con rozamiento en rampa de 25°, potencial $F(x)$ a trozos, aceleración tangencial. | `curva_peraltada_rozamiento`, `analisis_pozo_potencial_1d`, `componentes_intrinsecas` |
| **P-02** | **Parcial 1 (2019/20)** | Noviembre 2019 (p.9-12) | Tema A: Partícula | El Coyote en cohete de 150 kg sobre rampa de 30° con $\mu = 0.8$; James Bond deslizándose sin fricción en cúpula esférica ($N=0$). | `leyes_newton`, `despegue_cupula_esferica`, `talud_cilindrico_despegue` |
| **P-03** | **Parcial 1 (2020/21)** | 09/11/2020 (p.13-19) | Tema A: Partícula | Trayectoria polar cúbica $r(t) = \alpha t^3, \theta(t) = \beta t$; cuña de 12 kg con bloque de 5 kg; bloque $m$ deslizando sobre $M$ con fricción mutua. | `cinematica_polar`, `cuna_sin_rozamiento`, `friccion_viscosa_1d` |
| **P-04** | **Primer Parcial EE (Turno 1)** | 02/11/2021 (p.20-29) | Tema A: Partícula | Partícula en rotor cilíndrico giratorio pegada a la pared por fricción estática; colisión elástica con muelle; pozo de potencial con aproximación armónica. | `curva_peraltada_rozamiento`, `choque_con_muelle_1d`, `oscilador_armonico_simple` |
| **P-05** | **Primer Parcial EE (Turno 2)** | 04/11/2021 (p.30-37) | Tema A: Partícula | Plano inclinado observado desde origen; atracción de feria (sillas voladoras excéntricas con ángulo $\theta$); parada por fricción $W_{Fr}, \mu, F_r$. | `cinematica_polar`, `curva_peraltada_rozamiento`, `friccion_viscosa_1d` |
| **P-06** | **Parcial EE (2023/24)** | 31/10/2023 (p.38-45) | Tema A: Partícula | Trayectoria elíptica $x(t) = a\cos\alpha t, y(t) = b\sin\alpha t$; aceleración intrínseca y radio $\rho$; partícula en superficie de cono invertido giratorio; pozo no armónico. | `componentes_intrinsecas`, `curva_peraltada_rozamiento`, `potencial_lennard_jones` |
| **P-07** | **Parcial II (2018/19)** | 19/12/2018 (p.46-55) | Tema B & C | Fonaments de la Física: Centro de masas de ensamblajes de varillas y esferas; momentos de inercia canónicos y teorema de Steiner. | `centro_de_masas_discreto`, `teorema_steiner`, `momento_inercia_geometrias` |
| **P-08** | **Parcial II (2019/20)** | 20/12/2019 (p.56-63) | Tema B & C | Choque 2D en sistema CM (energía de König $E_{k}'$); cilindro macizo giratorio con hilo y masa suspendida descendente; rodadura de disco; ciclo diatómico. | `teorema_konig_energia`, `atwood_con_inercia_polea`, `rodadura_rueda`, `proceso_termodinamico` |
| **P-09** | **Parcial 2 (2020/21)** | 22/12/2020 (p.64-70) | Tema B & C | Inercia de 4 masas en cuadrado respecto a ejes y diagonales; sistema de 2 esferas unidas por varilla; profesor en escalera apoyada sobre pared lisa; colisiones. | `momento_inercia_compuesto`, `escalera_apoyada_estatica`, `colision_dos_cuerpos_1d` |
| **P-10** | **Segon Parcial EE (2021/22)** | 20/12/2021 (p.71-77) | Tema B & C | El Coyote y el Correcaminos patinando en lago helado: Centro de Masas, momento angular $\vec{L}$, trabajo muscular del correcaminos, ciclo termodinámico. | `centro_de_masas_discreto`, `momento_cinetico_sistema`, `proceso_termodinamico` |
| **P-11** | **Segon Parcial EE (2022/23)** | 20/12/2022 (p.78-87) | Tema B & C | Choque 2D con velocidades baricéntricas $\vec{u}_1, \vec{u}_2$; cilindro en tobogán curvo con despegue parabólico; barras de Cu y Al en conducción; compresión adiabática rápida. | `colision_dos_cuerpos_1d`, `energia_solido_rodante`, `conduccion_termica_fourier`, `equiparticion_energia_gas` |

---

### 1.3 Exámenes Parciales Oficiales de Electromagnetismo UPC (6 Convocatorias, 2019–2025)

Las evaluaciones parciales de Electromagnetismo (GREELEC / TIC) abarcan electrostática en vacío y en medios materiales, distribuciones no uniformes, potencial 3D, conductores y dieléctricos, y corriente continua:

| N.º | Examen Parcial | Fecha / Curso | Problemas Clave de la Evaluación Oficial | Calculadoras Asociadas |
|---|---|---|---|---|
| **PEM-01** | **Parcial Electromagnetisme** | 03/04/2019 | Arco semicircular con densidad no uniforme $\lambda(\theta) = a\sin(\theta/2)$ con campo y potencial en el origen; esfera sólida con densidad radial $\rho(r) = ar$, campo por Gauss, potencial $V(r)$ y energía electrostática $U$; configuraciones de corrientes y campo $B$. | `distribucio_lineal_no_uniforme_arc_varetes`, `densitat_volum_no_uniforme_esfera_cilindre`, `camp_fil_rectilini_i_espira_poligonal` |
| **PEM-02** | **Parcial Electromagnetisme** | 15/04/2020 | Distribución volumétrica esférica no uniforme de carga; condensador plano con dieléctricos múltiples; red resistiva con leyes de Kirchhoff y balance de potencia; conductor bimetálico en paralelo y en serie (Ni/Cu) con densidades de corriente $j$, campo $E$ y caídas de tensión $V(x)$. | `condensador_multicapa_dielectrics`, `conductor_bimetal_lic_coaxial_paral_lel`, `lleis_kirchhoff_malles_nusos` |
| **PEM-03** | **Parcial Electromagnetisme** | 04/04/2022 | Tres varillas delgadas de longitud $L$ con cargas $+Q, +Q, -Q$ formando una 'U'; semicírculo no uniforme $\lambda=a\sin(\theta/4)$ con componentes $E_x, E_y$ y potencial; potencial polinómico 3D con cálculo de $\vec{E}$, laplaciano de Poisson $\rho = -\varepsilon_0 \nabla^2 V$ y flujo en cubo de lado $a$; cilindro con $\rho(r) = ar^2$; esferas conductoras concéntricas con puesta a tierra de la esfera interior ($V_1=0 \implies Q_1'$). | `distribucio_lineal_no_uniforme_arc_varetes`, `potencial_polinomic_i_flux_cub`, `densitat_volum_no_uniforme_esfera_cilindre`, `esferes_conductores_closca_connexio_terra` |
| **PEM-04** | **Parcial Electromagnetisme (A)** | 13/04/2022a | Esfera con densidad radial $\rho(r) = ar$; potencial polinómico 3D con coeficientes alternativos y flujo de Gauss en prisma cúbico; condensador plano con dieléctricos, cálculo de capacidad, campo neto y fuerzas. | `densitat_volum_no_uniforme_esfera_cilindre`, `potencial_polinomic_i_flux_cub`, `condensador_amb_dielectric_polaritzacio` |
| **PEM-05** | **Parcial Electromagnetisme** | 05/04/2024 | Arco circular no uniforme $\lambda=a\sin(\theta/4)$; corteza esférica con densidad radial $\rho(r) = ar$ entre $R_1$ y $R_2$; potencial cúbico 3D y flujo de campo eléctrico; condensador plano con placa metálica intermedia $t = d/2$ parcialmente insertada ($C(x)$ y fuerza atractiva de succión). | `distribucio_lineal_no_uniforme_arc_varetes`, `densitat_volum_no_uniforme_esfera_cilindre`, `potencial_polinomic_i_flux_cub`, `condensador_amb_placa_conductora_intermitja` |
| **PEM-06** | **Parcial Electromagnetisme** | 09/04/2025 | Distribución lineal no uniforme en arco; potencial polinómico 3D y determinación de densidad de carga mediante ecuación de Poisson; placa conductora intermedia en condensador (comparación entre régimen aislado $Q=\text{cte}$ vs régimen conectado a batería $V=\text{cte}$ y fuerza $F_x$); esferas concéntricas con conexión a tierra y cálculo de energía disipada. | `distribucio_lineal_no_uniforme_arc_varetes`, `potencial_polinomic_i_flux_cub`, `condensador_amb_placa_conductora_intermitja`, `esferes_conductores_closca_connexio_terra` |

---

### 1.4 Exámenes Finales Oficiales de Electromagnetismo UPC (4 Convocatorias, 2021–2024)

Las evaluaciones finales de Electromagnetismo (GREELEC / TIC) integran todo el temario: electrostática, magnetostática, medios materiales, inducción de Faraday, ecuaciones de Maxwell completas, vector de Poynting y ondas electromagnéticas:

| N.º | Examen Final | Fecha / Curso | Problemas Clave de la Evaluación Oficial | Calculadoras Asociadas |
|---|---|---|---|---|
| **FEM-01** | **Final Electromagnetisme** | 03/06/2021 | Varillas y semicírculo con distribuciones lineales; esferas conductoras concéntricas con conexión a tierra de la corteza o esfera interior; cable coaxial con alma conductora sólida, perfiles $B(r)$, densidad de energía $u_m(r)$, energía magnética interna $\frac{\mu_0 I^2}{16\pi}$ y en el hueco $\frac{\mu_0 I^2}{4\pi}\ln(b/a)$; solenoide largo con espira interior oblicua formando ángulo $\alpha$, inductancia mutua $M(\alpha)$ y fem inducida; hilo infinito y espira rectangular coplanaria (fuerza $F$ y fem); corteza dieléctrica esférica ($\varepsilon_r$) con carga central puntual $Q$ ($D, E, P$, cargas ligadas $\sigma_b$). | `esferes_conductores_closca_connexio_terra`, `cable_coaxial_energia_magnetica_densitat`, `solenoide_amb_espira_giratoria_acoblament`, `fil_indefinit_espira_rectangular_forca_i_fem`, `escorca_dielectrica_carrega_puntual` |
| **FEM-02** | **Final Electromagnetisme** | 03/06/2022 | Electrostática de conductores y dieléctricos; conductor bimetálico coaxial Ni/Cu en paralelo (densidad de corriente $j_1, j_2$, campo eléctrico $E$, resistencia equivalente y potencia Joule); circuito RL y transitorios de inducción; cable coaxial cilíndrico (campo $B$, energía magnética e inductancia por unidad de longitud); solenoide largo con espira giratoria a velocidad angular $\omega$, flujo magnético alternado, fem inducida y par resistente mecánico. | `conductor_bimetal_lic_coaxial_paral_lel`, `transitori_circuit_rl_i_superconductivitat`, `cable_coaxial_energia_magnetica_densitat`, `solenoide_amb_espira_giratoria_acoblament` |
| **FEM-03** | **Final Electromagnetisme** | 13/06/2023 | Esfera con densidad no uniforme $\rho(r) = ar^2$, campo por Gauss, potencial $V(r)$ y energía de formación electrostática $U = \frac{8a^2\pi R^9}{90\varepsilon_0}$; espira poligonal regular de $n$ lados inscrita en circunferencia de radio $R$ ($B_n = \frac{\mu_0 I}{2\pi R} n\tan(\pi/n)$, caso hexágono regular $B=\frac{\sqrt{3}\mu_0 I}{\pi R}$, y límite continuo de L'Hôpital $n\to\infty \implies \frac{\mu_0 I}{2R}$); cilindro con corriente azimutal variable $j_s(t) = at$, campo Faraday inducido y vector de Poynting entrante radialmente verificado con el ritmo de crecimiento de energía magnética $\oint \vec{S}\cdot d\vec{A} = dU_m/dt$; hilo infinito y espira rectangular coplanaria con fem; onda electromagnética plana funcional $B_0 f(\alpha x - \beta t)\hat{z}$, ecuaciones de Maxwell y vector de Poynting; corteza dieléctrica con carga central puntual ($D, E, P$, $\sigma_b$). | `densitat_volum_no_uniforme_esfera_cilindre`, `espira_poligonal_regular_biot_savart`, `cilindre_corrent_azimutal_faraday_poynting`, `fil_indefinit_espira_rectangular_forca_i_fem`, `ona_electromagnetica_propagacio_arbitraria`, `escorca_dielectrica_carrega_puntual` |
| **FEM-04** | **Final Electromagnetisme** | 29/05/2024 | Sistema de 3 radios concéntricos con esfera interior y corteza esférica con puesta a tierra ($V_1=0 \implies Q_1'$); condensador plano con dos dieléctricos adyacentes de espesores $d_1, d_2$ y permitividades $\varepsilon_1, \varepsilon_2$ (desplazamiento continuo $D=\sigma_f$, discontinuidad de $E_1 \ne E_2$, cargas de polarización $\sigma_b$ en bornes e interfaz, perfil $V(x)$ a trozos); cable coaxial con retorno de corriente por tubo conductor exterior delgado (campo óhmico, campo magnético $B(a)$, vector de Poynting entrando radialmente y balance exacto con la disipación óhmica $I^2 R$); solenoide largo y espira giratoria acoplada; propagación de onda plana electromagnética general $f(\alpha x - \beta t)$ con dispersión de Maxwell $\beta/\alpha = c = 1/\sqrt{\mu_0\varepsilon_0}$ y flujo de Poynting. | `esferes_conductores_closca_connexio_terra`, `condensador_multicapa_dielectrics`, `cable_coaxial_poynting_dissipacio`, `solenoide_amb_espira_giratoria_acoblament`, `ona_electromagnetica_propagacio_arbitraria` |

---

### 1.5 Colección Oficial de Problemas de Aula (*Problemes d'Electromagnetisme*, M. Net)

La colección de referencia de la UPC consta de 57 páginas y **141 problemas resueltos paso a paso** con hoja oficial de soluciones numéricas y analíticas (páginas 44–57). Se estructura en 6 capítulos fundamentales que cubren todo el espectro electromagnético de la ingeniería:

1. **Capítulo 1: Camp Elèctric en el Buit i Conductors (Problemas 1 a 48):**
   * *Problemas 1–15:* Cargas puntuales discretas, principio de superposición, líneas de campo, dipolo electrostático, desarrollo multipolar y distribuciones lineales continuas (varillas finitas, anillos cargados, arcos circulares).
   * *Problemas 16–30:* Ley de Gauss en geometrías de alta simetría (plano infinito, corteza esférica, esfera sólida homogénea y no homogénea $\rho=ar^n$, cilindros coaxiales indefinidos). Potencial electrostático como integral de línea y gradiente.
   * *Problemas 31–40:* Conductores en equilibrio electrostático, distribución superficial de carga $\sigma = \varepsilon_0 E$, teorema de Coulomb, cavidades conductoras y apantallamiento electrostático (jaula de Faraday), efecto de puntas en conductores interconectados.
   * *Problemas 41–48:* Capacidad de conductores y condensadores (placas plano-paralelas, coaxial cilíndrico, esferas concéntricas). Inserción de conductores intermedios flotantes o a tierra, variaciones de capacidad $\Delta C$, energía electrostática almacenada $U = \frac{1}{2}CV^2$ y fuerzas atractivas por trabajo virtual.
2. **Capítulo 2: Corrent Elèctric Estacionari (Problemas 1 a 19):**
   * *Problemas 1–8:* Densidad de corriente microscópica $\vec{J} = n q \vec{v}_d$, ley de Ohm microscópica $\vec{J} = \sigma \vec{E}$, resistencia de conductores homogéneos y bimetálicos en serie y en paralelo (cilindros coaxiales de níquel y cobre con secciones y conductividades distintas), perfiles de potencial $V(x)$.
   * *Problemas 9–15:* Circuitos de corriente continua, leyes de Kirchhoff (KCL y KVL), resolución de mallas con generadores reales de tensión, adaptación de impedancias y balance de potencias disipada vs generada (Teorema de Tellegen).
   * *Problemas 16–19:* Transitorios de carga y descarga en circuitos RC, balance energético de condensadores (50% almacenado, 50% disipado en la resistencia independientemente de su valor).
3. **Capítulo 3: Camp Magnètic en el Buit (Problemas 1 a 38):**
   * *Problemas 1–12:* Fuerza de Lorentz $\vec{F} = q(\vec{v}\times\vec{B})$ sobre partículas cargadas en movimiento, órbitas circulares y helicoidales, radio de ciclotrón, selector de velocidades de Wien y espectrómetros de masas. Fuerza magnética sobre conductores que transportan corriente $\vec{F} = I(\vec{L}\times\vec{B})$.
   * *Problemas 13–25:* Ley de Biot-Savart para espiras circulares sobre el eje, segmentos rectilíneos de longitud finita, espiras cuadradas y polígonos regulares de $n$ lados. Límite continuo cuando el número de lados tiende a infinito. Campo magnético de hilos rectilíneos indefinidos y fuerza magnética mutua entre corrientes paralelas.
   * *Problemas 26–38:* Ley de Ampère para corrientes estacionarias: conductores cilíndricos masivos con distribución volumétrica homogénea y no homogénea, cables coaxiales con corrientes de ida y retorno, solenoides largos y toroides de sección rectangular. Densidad volumétrica de energía magnética $u_m = B^2 / (2\mu_0)$ y cálculo de inductancias.
4. **Capítulo 4: Inducció Electromagnètica i Equacions de Maxwell (Problemas 1 a 20):**
   * *Problemas 1–10:* Ley de Faraday-Lenz y fuerza electromotriz inducida. Fems de movimiento en varillas deslizantes sobre raíles conductores con frenado magnético y balance disipativo. Espiras y bobinas giratorias en campos magnéticos uniformes (alternadores).
   * *Problemas 11–16:* Coeficientes de autoinducción e inductancia mutua. Circuitos RL en régimen transitorio, constante de tiempo $\tau = L/R$, almacenamiento de energía magnética y disipación en resistencias.
   * *Problemas 17–20:* Hipótesis de Maxwell y corriente de desplazamiento $I_d = \varepsilon_0 d\Phi_e / dt$. Vector de Poynting $\vec{S} = \frac{1}{\mu_0}(\vec{E}\times\vec{B})$: balance del flujo de energía entrante en condensadores durante la carga y en cables coaxiales disipativos con resistencia finita, verificando rigurosamente el teorema de Poynting $\oint \vec{S}\cdot d\vec{A} = -I^2 R$.
5. **Capítulo 5: Ones Electromagnètiques (Problemas 1 a 6):**
   * *Problemas 1–6:* Ecuación de ondas de d'Alembert deducida de las ecuaciones de Maxwell en el vacío. Propagación de ondas electromagnéticas planas sinusoidales y funcionales arbitrarias $f(\alpha x - \beta t)$. Relación fundamental $E_0 = c B_0$, velocidad de propagación $c = 1/\sqrt{\mu_0\varepsilon_0}$, estados de polarización (lineal, circular, elíptica), densidad volumétrica media de energía y vector de Poynting medio.
6. **Capítulo 6: Medis Dielèctrics i Magnètics en la Matèria (Problemas 1 a 10):**
   * *Problemas 1–6:* Polarización de la materia, vector desplazamiento $\vec{D} = \varepsilon_0 \vec{E} + \vec{P} = \varepsilon_r \varepsilon_0 \vec{E}$, densidades de carga de polarización superficial $\sigma_b = \vec{P}\cdot\hat{n}$ y volumétrica $\rho_b = -\vec{\nabla}\cdot\vec{P}$. Condensadores con dieléctricos multicapa adyacentes, corteza esférica dieléctrica con carga central puntual, discontinuidades de campo en las interfaces y teorema de Gauss para $\vec{D}$.
   * *Problemas 7–10:* Medios magnéticos, vector de magnetización $\vec{M}$, campo auxiliar $\vec{H}$, corrientes de magnetización superficiales y volumétricas, permeabilidad magnética $\mu = \mu_0(1+\chi_m)$ y susceptibilidad magnética.

---

## 2. Catálogo Extendido de Trampas, Casos Límite y Excepciones Teóricas

El cruce de las 36 convocatorias universitarias oficiales (26 de Mecánica/Termodinámica + 10 de Electromagnetismo) con los 141 problemas de la colección de M. Net permite formalizar **18 casos límite, trampas de corrección y excepciones teóricas canónicas**:

### 2.1 Trampa T1: Fricción en Frenado y Detención (No inversión no física)
* **Convocatorias:** Finales 16/01/2024, 01/07/2024, 30/06/2025; Parciales 04/11/2021, 31/10/2023.
* **El Problema:** Al calcular $v(t) = v_0 - \mu g t$ para tiempos $t > t_{\text{parada}} = v_0 / (\mu g)$, la aceleración debida al rozamiento cinético daría $v < 0$ (el móvil retrocedería acelerado por la fricción).
* **Solución en AcademicCore:** Cuando la celeridad se anula ($v = 0$), el rozamiento transmuta a régimen estático: si $\sum F_{\text{ext},\parallel} \le \mu_s N$, el cuerpo permanece en reposo ($a = 0, v = 0$).

### 2.2 Trampa T2: Inversión del Sentido de $F_r$ en Cuerpos Acoplados
* **Convocatorias:** Final 16/01/2024 (Problema 1).
* **El Problema:** Dos masas en planos inclinados de 30° y 45° con $\mu = 0.70$.
* **Solución:** La masa $B$ genera una tensión en la cuerda $T = m_B g(\sin 45^\circ - \mu\cos 45^\circ) > 0$. Si $T > m_A g \sin 30^\circ$, la cuerda tira de $A$ hacia arriba, forzando a que la fricción estática en $A$ apunte **hacia abajo del plano** ($F_{rA} < 0$) para mantener el reposo.

### 2.3 Trampa T3: Despegue Unilateral en Curvas y Cúpulas ($N = 0$)
* **Convocatorias:** Final 14/01/2024; Parciales 2019/20 (James Bond, p.11) y 20/12/2022 (Tobogán, p.83).
* **El Problema:** Tratar la superficie curva como ligadura bilateral permanente.
* **Solución:** La fuerza normal es unilateral ($N \ge 0$). Condición de despegue:
  $$N(\phi_C) = m g (3\sin\phi_C - 2) - m \frac{v_0^2}{r} = 0 \implies \sin\phi_C = \frac{2}{3} + \frac{v_0^2}{3 g r}$$
  Para $v_0 = 0$, el ángulo mínimo absoluto es $\phi_{C,\min} = \arcsin(2/3) \approx 41.81^\circ$. Si $v_0 \ge \sqrt{g r}$, el despegue es instantáneo en la cúspide. A partir del despegue, el móvil sigue una trayectoria balística parabólica libre con $a_y = -g, a_x = 0$.

### 2.4 Trampa T4: Estática de Cuerpos Apoyados y Altura Crítica
* **Convocatorias:** Finales 15/01/2021, 14/01/2024; Parcial 22/12/2020 (Profesor en escalera, p.65).
* **El Problema:** La distribución de fuerzas de contacto varía con la posición del móvil $x_p$.
* **Solución:** La normal contra la pared lisa es $N_{\text{pared}} = \frac{g}{\tan\alpha}\left(\frac{M}{2} + m_p \frac{x_p}{L}\right)$. El no deslizamiento exige $N_{\text{pared}} \le \mu (M + m_p)g$, determinando la distancia máxima de ascenso $x_{p,\max}$ antes del colapso.

### 2.5 Trampa T5: Pozos Moleculares no Armónicos y Escape de Confinamiento
* **Convocatorias:** Finales 17/01/2022, 14/01/2025; Parciales 09/11/2020, 02/11/2021, 31/10/2023.
* **El Problema:** Suponer que la aproximación armónica $\omega_0 = \sqrt{k/m}$ es válida para cualquier energía.
* **Solución:** Para potenciales como Lennard-Jones $U(x) = U_0 [(x_0/x)^{12} - 2(x_0/x)^6]$, el confinamiento requiere $-U_0 < E_{\text{mec}} < 0$. Si $E \ge 0$, la partícula no oscila: escapa al infinito con velocidad asintótica $v_\infty = \sqrt{2 E / m}$.

### 2.6 Trampa T6: Transición de Resbalamiento Inicial a Rodadura Pura
* **Convocatorias:** Final 14/01/2025; Parciales 20/12/2019, 20/12/2022.
* **El Problema:** Se lanza un cilindro con $v_0$ pero $\omega_0 = 0$.
* **Solución:** La fricción cinética $F_r = \mu M g$ frena el avance y acelera el giro hasta $v = \omega R$ en $t_{\text{rod}} = \frac{c}{1+c}\frac{v_0}{\mu g}$. En ese instante, $F_r \to 0$ y la velocidad final se estabiliza en $v_{\text{rod}} = \frac{v_0}{1+c}$, resultado idéntico al obtenido por conservación de $\vec{L}$ respecto al punto de contacto en el suelo.

### 2.7 Trampa T7: Ciclos Termodinámicos Poligonales y Máximos de Temperatura
* **Convocatorias:** Finales 19/01/2023, 14/01/2024, 14/01/2025; Parciales 20/12/2019, 20/12/2021.
* **El Problema:** Buscar el máximo de temperatura únicamente en los vértices del ciclo.
* **Solución:** En tramos rectilíneos $p(V) = aV + b$, $T(V) = \frac{aV^2+bV}{nR}$ es parabólica, y alcanza su máximo absoluto en el punto medio $V_{T,\max} = -b/(2a)$.

### 2.8 Trampa T8: Bloque sobre Bloque con Fricción Diferencial
* **Convocatorias:** Parcial 09/11/2020 (Problema 3, p.18); Final 14/01/2025 (Test 5-6).
* **El Problema:** Masa $m$ con velocidad $v_0$ que cae sobre masa $M$ en superficie lisa.
* **Solución:**
  - Aceleración de $m$: $a_m = -\mu g$.
  - Aceleración de $M$: $a_M = +\mu \frac{m}{M} g$.
  - Tiempo de acoplamiento: $t_f = \frac{v_0}{\mu g (1 + m/M)}$.
  - Velocidad común final: $v_f = \frac{m}{m + M} v_0$ (conservación estricta de momento lineal global $\sum P_x$).
  - Si el suelo tiene rozamiento $\mu_2$, el movimiento solidario exige $\mu_1 \ge \mu_2$, con aceleración conjunta $a = -\mu_2 g$.

### 2.9 Trampa T9: Péndulo Cónico de Atracción de Feria (Radio Excéntrico)
* **Convocatorias:** Parcial 04/11/2021 (Problema 2, p.34); Parcial 31/10/2023 (Problema 1, p.41).
* **El Problema:** Cable de longitud $L$ colgado de un disco giratorio de radio $R$ a velocidad angular $\omega$.
* **Solución:** El radio de la trayectoria circular no es $L\sin\alpha$ ni $R$, sino la suma excéntrica:
  $$r_{\text{eff}} = R + L \sin\alpha$$
  $$T \cos\alpha = m g, \quad T \sin\alpha = m \omega^2 (R + L \sin\alpha) \implies \tan\alpha = \frac{\omega^2 (R + L \sin\alpha)}{g}$$

### 2.10 Trampa T10: Cilindro Masivo con Hilo y Carga Descendente
* **Convocatorias:** Parcial 20/12/2019 (Problema 3-5, p.59); Final 01/07/2019.
* **El Problema:** Masa $m$ que desciende desenrollando un hilo de un cilindro libre de masa $M$ y radio $R$.
* **Solución:** El momento de inercia del cilindro es $I = \frac{1}{2}MR^2$. Las ecuaciones acopladas son:
  $$m g - T = m a, \quad T R = I \alpha = \left(\frac{1}{2}MR^2\right)\frac{a}{R} \implies T = \frac{1}{2} M a$$
  $$a = \frac{m}{m + M/2} g, \quad L_{\text{cilindro}} = I \omega = \frac{1}{2} M R v$$
  La tensión resta energía cinética a la traslación de $m$ y se la transfiere íntegramente a la rotación del cilindro.

### 2.11 Trampa T11: Puesta a Tierra en Conductores y Cargas Inducidas ($V = 0 \not\implies Q = 0$)
* **Convocatorias:** Finales 03/06/2021 (P2), 29/05/2024 (P1); Parciales 04/04/2022 (P5), 05/04/2024 (P4), 09/04/2025 (P4); M. Net Cap. 1 (P34–P40).
* **El Problema:** Creer erróneamente que al conectar un conductor a tierra ($V = 0$) su carga neta se anula ($Q = 0$).
* **Solución en AcademicCore:** Conectar a tierra fija el potencial de referencia en $V = 0$, permitiendo el flujo libre de portadores desde tierra hacia el conductor para cancelar la influencia electrostática exterior. Para una esfera conductora interior de radio $R_1$ rodeada por una corteza concéntrica de radios $R_2, R_3$ con carga $Q_2$:
  $$V_1 = \frac{1}{4\pi\varepsilon_0}\left[\frac{Q_1'}{R_1} + \frac{Q_2}{R_3} + Q_1'\left(\frac{1}{R_3} - \frac{1}{R_2}\right)\right] = 0$$
  $$Q_1' = -\frac{Q_2}{R_3 \left(\frac{1}{R_1} - \frac{1}{R_2} + \frac{1}{R_3}\right)} \ne 0$$
  La carga inducida es estrictamente no nula y de signo opuesto al potencial de la corteza. La variación de energía electrostática $\Delta U = U_f - U_i < 0$ se disipa en forma de calor Joule en el hilo de conexión a tierra.

### 2.12 Trampa T12: Dieléctricos Multicapa y Discontinuidad del Campo Eléctrico
* **Convocatorias:** Final 29/05/2024 (P2); Parcial 15/04/2020 (P2); M. Net Cap. 6 (P1–P5).
* **El Problema:** Suponer continuidad del campo eléctrico $\vec{E}$ en interfaces entre dieléctricos con permitividades distintas $\varepsilon_1 \ne \varepsilon_2$.
* **Solución en AcademicCore:** En ausencia de carga libre interfacial, la componente normal del desplazamiento $\vec{D}$ es continua ($D = \sigma_f$). El campo eléctrico salta bruscamente de valor:
  $$E_1 = \frac{D}{\varepsilon_1} = \frac{\sigma_f}{\varepsilon_0 \varepsilon_{r1}}, \quad E_2 = \frac{D}{\varepsilon_2} = \frac{\sigma_f}{\varepsilon_0 \varepsilon_{r2}}$$
  En la superficie de contacto ($x = d_1$) surge una carga superficial ligada neta de polarización:
  $$\sigma_{b,\text{int}} = P_{1x} - P_{2x} = \varepsilon_0 (E_1 - E_2) = D\left(\frac{1}{\varepsilon_{r2}} - \frac{1}{\varepsilon_{r1}}\right)$$
  El potencial electrostático $V(x)$ es continuo pero presenta un quiebro de pendiente angular en $x = d_1$ debido al salto $\Delta E$.

### 2.13 Trampa T13: Inserción de Conductor Intermedio ($Q = \text{cte}$ vs $V = \text{cte}$) y Fuerza de Succión
* **Convocatorias:** Parciales 05/04/2024 (P4), 09/04/2025 (P3); M. Net Cap. 1 (P48).
* **El Problema:** Confundir el signo del trabajo virtual en regímenes a carga constante versus potencial constante.
* **Solución en AcademicCore:** Una placa metálica de espesor $t$ reduce la distancia efectiva entre armaduras a $d - t$, elevando la capacidad a $C' = \frac{\varepsilon_0 A}{d - t}$. Para una inserción parcial a profundidad $x$ (longitud $L$, anchura $w$):
  $$C(x) = \frac{\varepsilon_0 w}{d}(L - x) + \frac{\varepsilon_0 w}{d - t} x = C_0 + \frac{\varepsilon_0 w t}{d(d - t)} x, \quad \frac{dC}{dx} = \frac{\varepsilon_0 w t}{d(d - t)} > 0$$
  - **Aislado ($Q = \text{cte}$):** $F_x = -\left(\frac{\partial U}{\partial x}\right)_Q = -\frac{\partial}{\partial x}\left(\frac{Q^2}{2C}\right) = +\frac{Q^2}{2C^2}\frac{dC}{dx} > 0$.
  - **Conectado a batería ($V = \text{cte}$):** $F_x = +\left(\frac{\partial U}{\partial x}\right)_V = +\frac{1}{2}V^2 \frac{dC}{dx} > 0$.
  En ambos regímenes la fuerza es idénticamente **atractiva** (positiva hacia el interior): el campo fringing en los bordes siempre succiona la placa conductora hacia el interior del condensador.

### 2.14 Trampa T14: Densidades Volumétricas No Uniformes $\rho(r) = a r^n$ e Integración de Gauss
* **Convocatorias:** Final 13/06/2023 (P1); Parciales 03/04/2019 (P2), 13/04/2022a (P2), 04/04/2022 (P4), 05/04/2024 (P2); M. Net Cap. 1 (P18, P20).
* **El Problema:** Tratar la densidad volumétrica como constante al aplicar Gauss, omitiendo la integral por capas esféricas.
* **Solución en AcademicCore:** Para distribuciones radiales $\rho(r) = a r^n$, la carga encerrada en una esfera de radio $r$ se calcula integrando por capas esféricas de volumen $dV = 4\pi r'^2 dr'$:
  $$q_{\text{enc}}(r) = \int_0^r \rho(r') 4\pi r'^2 dr' = 4\pi a \int_0^r r'^{n+2} dr' = \frac{4\pi a}{n+3} r^{n+3}$$
  Por la Ley de Gauss: $E(r) = \frac{q_{\text{enc}}(r)}{4\pi\varepsilon_0 r^2} = \frac{a}{\varepsilon_0 (n+3)} r^{n+1}$.
  Para $n=1$ ($\rho = ar$): $E(r) = \frac{a r^2}{4\varepsilon_0}$. Para $n=2$ ($\rho = ar^2$): $E(r) = \frac{a r^3}{5\varepsilon_0}$.
  La energía electrostática total $U = \int_0^\infty \frac{1}{2}\varepsilon_0 E(r)^2 4\pi r^2 dr$ exige descomponer en tramo interior ($r \le R$) y tramo exterior culombiano ($r \ge R$).

### 2.15 Trampa T15: Conductores Bimetálicos en Paralelo vs en Serie (Coaxial Ni/Cu)
* **Convocatorias:** Final 03/06/2022 (P2); Parcial 15/04/2020 (P4); M. Net Cap. 2 (P4, P5).
* **El Problema:** Aplicar incorrectamente la igualdad de corrientes a conductores en contacto lateral paralelo.
* **Solución en AcademicCore:**
  - **Paralelo (cilindros coaxiales con contacto en bornes):** Tienen el mismo campo eléctrico tangencial uniforme $E = V/L$. Las densidades de corriente difieren según las conductividades: $j_1 = \sigma_1 E$ y $j_2 = \sigma_2 E$. La corriente total se divide según las conductancias relativas: $I = E(\sigma_1 A_1 + \sigma_2 A_2)$.
  - **Serie (barras unidas a tope):** La corriente total $I$ es idéntica en toda sección. Las densidades $j_i = I/A_i$ y los campos $E_i = j_i / \sigma_i$ difieren, originando gradientes de potencial distintos en cada tramo.

### 2.16 Trampa T16: Balances del Vector de Poynting en Conductores con Pérdidas
* **Convocatorias:** Finales 13/06/2023 (P3), 29/05/2024 (P3); M. Net Cap. 4 (P17, P18).
* **El Problema:** Afirmar que el flujo de Poynting viaja en la dirección longitudinal de la corriente en un hilo conductor.
* **Solución en AcademicCore:** En un conductor cilíndrico de radio $a$ y conductividad $\sigma$ con corriente estacionaria $I$:
  - Campo eléctrico longitudinal: $\vec{E} = \frac{j}{\sigma}\hat{z}$.
  - Campo magnético azimutal en la superficie: $\vec{B} = \frac{\mu_0 I}{2\pi a}\hat{\phi}$.
  - Vector de Poynting: $\vec{S} = \frac{1}{\mu_0}(\vec{E}\times\vec{B}) = -\frac{E B}{\mu_0}\hat{r}$, dirigido **radialmente hacia el interior**.
  - Flujo neto entrante:
    $$P_{\text{in}} = \oint (-\vec{S})\cdot d\vec{A} = \left(\frac{E B}{\mu_0}\right)(2\pi a L) = E \cdot I \cdot L = (E L) I = V I = I^2 R$$
  El flujo de Poynting alimenta con exactitud matemática rigurosa la disipación Joule en el volumen del conductor.

### 2.17 Trampa T17: Polígonos Regulares Bajo Biot-Savart y el Límite de L'Hôpital
* **Convocatorias:** Final 13/06/2023 (P2); M. Net Cap. 3 (P20, P21).
* **El Problema:** Evaluar el campo en el centro de espiras poligonales sin demostrar la convergencia al círculo.
* **Solución en AcademicCore:** Para un polígono regular de $n$ lados inscrito en una circunferencia de radio $R$, la distancia al lado es $d = R\cos(\pi/n)$ y el semiángulo es $\theta = \pi/n$. La suma de los $n$ segmentos finitos da:
  $$B_n = \frac{\mu_0 I}{2\pi R} n \tan\left(\frac{\pi}{n}\right)$$
  Para el hexágono regular ($n = 6$): $B_6 = \frac{\sqrt{3}\mu_0 I}{\pi R}$.
  En el límite asintótico $n \to \infty$, aplicando L'Hôpital con $x = 1/n$:
  $$\lim_{n\to\infty} n\tan(\pi/n) = \lim_{x\to 0}\frac{\tan(\pi x)}{x} = \pi \implies \lim_{n\to\infty} B_n = \frac{\mu_0 I}{2R}$$
  recuperando de forma exacta el campo central de la espira circular.

### 2.18 Trampa T18: Ondas Electromagnéticas con Perfiles Funcionales Arbitrarios
* **Convocatorias:** Finales 13/06/2023 (P5), 29/05/2024 (P5); M. Net Cap. 5 (P1–P4).
* **El Problema:** Restringir el análisis de ondas electromagnéticas a funciones armónicas senoidales.
* **Solución en AcademicCore:** Toda función escalar diferenciable $f(\alpha x - \beta t)$ satisface la ecuación de ondas si la relación de dispersión cumple $\beta/\alpha = c = 1/\sqrt{\mu_0\varepsilon_0}$. Si $\vec{B}(x,t) = B_0 f(\alpha x - \beta t)\hat{z}$, la ley de Faraday exige:
  $$\vec{\nabla}\times\vec{E} = -\frac{\partial\vec{B}}{\partial t} \implies \vec{E}(x,t) = -c B_0 f(\alpha x - \beta t)\hat{y}$$
  El vector de Poynting instantáneo es estrictamente unidireccional:
  $$\vec{S}(x,t) = \frac{1}{\mu_0}(\vec{E}\times\vec{B}) = -\frac{c B_0^2}{\mu_0} [f(\alpha x - \beta t)]^2 \hat{x}$$
  transportando energía en sentido $-\hat{x}$ con velocidad $c$ para cualquier forma de onda.

---

## 3. Procedimientos Formales de Resolución según Ejercicio

### 3.1 Procedimiento PH-P1: Dinámica Acoplada y Bloques Superpuestos
```mermaid
flowchart TD
    A["Definir Masas m y M, Coeficientes μ1 y μ2"] --> B["DCL Separado para Cada Bloque"]
    B --> C["Calcular Fuerza Normal entre Bloques: N1 = mg"]
    C --> D["Fuerza de Fricción Relativa: Fr1 = μ1 N1"]
    D --> E{"¿Hay Rozamiento con el Suelo?"}
    E -->|Suelo Liso| F["am = -μ1 g, aM = +μ1 (m/M) g\nv_final = m/(m+M) v0"]
    E -->|Suelo Rugoso μ2| G{"¿μ1 >= μ2?"}
    G -->|Sí: Solidarios| H["Aceleración Común: a = -μ2 g\nFricción Interna: Fr = m a = μ2 m g"]
    G -->|No: Deslizamiento| I["am = -μ1 g, aM = -(μ2(m+M) - μ1 m)/M g"]
```

### 3.2 Procedimiento PH-P2: Conservación de Energía, Pérdida de Contacto y Balística
```mermaid
flowchart TD
    A["Estado Inicial en Cúspide: h = r, v0"] --> B["Conservación de Energía Mecánica:\nv^2(φ) = v0^2 + 2 g r (1 - sin φ)"]
    B --> C["Ecuación Dinámica Radial:\nN(φ) = mg(3 sin φ - 2) - m v0^2/r"]
    C --> D["Condición de Despegue: N(φ_c) = 0\nsin φ_c = 2/3 + v0^2 / (3 g r)"]
    D --> E["Velocidad de Despegue en C:\nv_c = (v_c sin φ_c, -v_c cos φ_c)"]
    E --> F["Tiro Parabólico Libre Post-Despegue:\nCaída desde y_c = r sin φ_c hasta y = 0"]
    F --> G["Impacto en el Suelo D:\nv_Dx = v_c sin φ_c (constante)\nv_Dy = -sqrt((v_c cos φ_c)^2 + 2 g r sin φ_c)"]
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

### 4.5 Gráfica G5: Perfiles de Campo y Potencial en Electromagnetismo
1. **Perfil radial $E(r)$ y $V(r)$ en esferas y cilindros concéntricos:**
   - Tramo interior macizo ($r \le R_1$): comportamiento lineal $\propto r$ para $\rho = \text{cte}$, parabólico $\propto r^2$ para $\rho = ar$, o cúbico $\propto r^3$ para $\rho = ar^2$.
   - Zonas conductoras en equilibrio ($R_1 \le r \le R_2$): $E(r) \equiv 0$ estricto y potencial constante $V(r) = V_{\text{conductor}}$.
   - Huecos y dieléctricos intermedios ($R_2 \le r \le R_3$): decaimiento coulombiano $E(r) \propto 1/(\varepsilon_r r^2)$, con discontinuidad de salto en interfaces dieléctricas.
   - Zona exterior ($r \ge R_3$): decaimiento asintótico $E(r) = \frac{Q_{\text{tot}}}{4\pi\varepsilon_0 r^2}$ y $V(r) = \frac{Q_{\text{tot}}}{4\pi\varepsilon_0 r} \to 0$ en el infinito.
   - Continuidad de $V(r)$: el potencial debe ser rigurosamente continuo en todas las fronteras, marcando con puntos de inflexión o cambios de pendiente angular las interfaces.
2. **Perfil longitudinal $V(x)$ en condensadores multicapa y bimetales:**
   - Trazado por tramos lineales continuos $V(x) = V_i - E_i (x - x_i)$.
   - Pendientes diferenciadas: mayor caída de potencial en el dieléctrico con menor permitividad ($E_1 > E_2 \iff \varepsilon_{r1} < \varepsilon_{r2}$).
   - Marcadores en interfaces de espesores $d_1, d_1+d_2$ con indicación de densidades de carga libre $\sigma_f$ y ligada $\sigma_b$.
3. **Convergencia poligonal $B_n(n)$ hacia la espira circular:**
   - Eje horizontal discreto: número de lados $n = 3, 4, 5, 6, 8, 12, \dots$
   - Eje vertical: cociente adimensional $B_n / B_{\text{circ}} = \frac{n}{\pi}\tan(\pi/n)$.
   - Línea horizontal asintótica en $y = 1.0$ (círculo continuo), mostrando convergencia monótona decreciente hacia el valor de la espira.
4. **Flujo de Poynting en cables disipativos:**
   - Representación vectorial con flechas radiales apuntando hacia el eje del conductor ($-\hat{r}$).
   - Densidad de potencia entrante proporcional a $S(a) = \frac{E B}{\mu_0} = \frac{I^2 R}{2\pi a L}$.

---

## 5. Auditoría y Certificación de las 128 Calculadoras

La ejecución de la auditoría formal en `academic_core.domain.engineering.physics.muestras` certifica las 128 calculadoras con las muestras canónicas extraídas de estas 36 convocatorias oficiales y los 141 problemas de la colección de M. Net:
```python
>>> from academic_core.domain.engineering.physics.muestras import audita_laboratorio_fisica
>>> audita_laboratorio_fisica()
{
    'total_operaciones': 128,
    'comprobadas': 128,
    'sin_muestra': [],
    'fallos': [],
    'certifica': True
}
```
Todos los tests unitarios (`test_physics_part1.py`, `test_physics_part2.py`, `test_physics_part3.py`, `test_physics_problemas_upc.py`, `test_physics_examens_upc_emg.py`) y de arquitectura (`test_architecture.py`) pasan con el 100% de éxito (139 tests de física + 14 tests arquitecturales), garantizando fidelidad matemática y física absoluta con los criterios de corrección oficiales de la universidad.
