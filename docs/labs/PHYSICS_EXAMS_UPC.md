# Catálogo de Exámenes Oficiales de Física (UPC 2018–2026): Mecánica, Termodinámica y Electromagnetismo

> **Actualización 2026-12-22** (detalle en `PHYSICS_LAB.md` §9.409): el registro tiene 332 operaciones; las cifras de 149, 198 y 309 de este catálogo son históricas. No se han añadido casos de exámenes UPC: la validación ejecutable pasa de 46 a 114 casos (108 marcados como oficiales, 2 analíticos, 4 experimentales) con ejemplos publicados de OpenStax.

Estado: **catálogo de fuentes; NO certifica el laboratorio** (revisado el 2026-12-08 y reverificado el 2026-12-11 en local: `audita_laboratorio_fisica()` comprueba 309/309 operaciones con sus muestras canónicas, sin comparar respuestas oficiales (esa comparación vive en la matriz de validación externa: 46 casos coincidentes, §9.80 de `PHYSICS_LAB.md`); véase §5) · Ámbito: **Física General, Electromagnetismo y Sistemas Fotónicos (GREELEC / ETSETB - UPC)** · Fecha: **Octubre 2026** · Repositorio: `AcademicCore` (`src/academic_core/domain/circuits/physics`).

---

## 0. Propósito y Alcance del Archivo Oficial de Exámenes

Este documento es el complemento formal y exhaustivo de [`PHYSICS_LAB.md`](PHYSICS_LAB.md). Sistematiza la totalidad del archivo oficial de exámenes del **Departament de Física de la Universitat Politècnica de Catalunya (ETSETB, grados GREELEC / TIC)**:
* **Archivo de Exámenes Finales:** 15 convocatorias de Mecánica y Termodinámica (168 páginas) + **4 convocatorias de Finales de Electromagnetismo** (2021 a 2024).
* **Archivo de Exámenes Parciales:** 11 exámenes parciales de Mecánica y Termodinámica (87 páginas) + **6 exámenes parciales de Electromagnetismo** (2019 a 2025).
* **Colección Oficial de Problemas de Aula:** *Problemes d'Electromagnetisme* (M. Net, Departament de Física UPC), con **141 problemas resueltos paso a paso** a lo largo de 6 capítulos fundamentales y respuestas oficiales detalladas.
* **Aviso (2026-12-22):** «resuelto» en este catálogo no implica que el motor resuelva el apartado entero; ver los tests parciales en `tests/test_fisica_examenes_parciales_motor.py`.
* **Módulo Oficial de Electromagnetismo Aplicado y Sistemas Fotónicos (ETSETB - UPC):** **25 problemas canónicos resueltos** (P1.1.1 a P1.1.12 y P2.1 a P2.13, incluyendo convocatorias REAVA 2022, 2024, Evaluación Continua Noviembre 2020 y Finales 2022 a 2026) y **5 ejercicios de sistemas de coordenadas y cálculo vectorial**.
* **Total Global:** **36 convocatorias universitarias oficiales completas, 141 problemas de referencia de M. Net y 30 problemas avanzados de fotónica, régimen pulsado y análisis espectral CW**, con sus enunciados, test de opciones múltiples, problemas de desarrollo y hojas de soluciones oficiales.

Su propósito es:
1. **Fuente de casos de validación:** Servir de catálogo de ejercicios con solución oficial contra los que contrastar las calculadoras del laboratorio. *(Revisado el 2026-12-08: la redacción original prometía «demostrar que las calculadoras resuelven cualquier ejercicio de la carrera»; un conjunto finito de casos solo valida esos casos — AGENTS.md, reglas 1 y 2.)*
2. **Complemento de teoría docente:** Explicitar los teoremas, convenios de signos, aproximaciones y justificaciones físicas requeridas por el tribunal docente.
3. **Catálogo de trampas, casos límite y excepciones:** Codificar las singularidades físicas recurrentes (conexiones a tierra y redistribución de cargas, dieléctricos multicapa, transición en vacío vs dieléctrico, conductores intermedios en condensadores, cilindros coaxiales y balances de Poynting, polígonos regulares, régimes pulsados y análisis espectral CW).
4. **Especificaciones para generación de gráficas correctas:** Definir los requisitos formales de visualización para perfiles de campo $E(r)$, potencial $V(r)$, potencial por tramos en conductores $V(x)$, convergencia poligonal $B_n(n)$, diagramas termodinámicos $p-V$, trazas multicanal de osciloscopio con trigger, diagramas $(z, t)$ y elipses de polarización.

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

### 1.6 Problemas Canónicos de Electromagnetismo Aplicado y Sistemas Fotónicos (ETSETB - UPC)

El temario de Fotónica y Régimen Pulsado introduce la ecuación de ondas temporal con perfiles arbitrarios (Gaussianos, Sech, Sech²), las condiciones de contorno de Maxwell con corrientes superficiales y dieléctricos, la instrumentación de medida en osciloscopio multicanal con retardo y trigger, y los sistemas de exploración por radar:

| N.º | Problema / Examen | Convocatoria / Ref. | Problemas Clave de la Evaluación Oficial | Calculadoras Asociadas |
|---|---|---|---|---|
| **E-01 a E-03** | **Coordenadas y Campos** | Tema 1 (p.1) | Conversión de campos vectoriales en hilo infinito $\vec{B} = \frac{\mu_0 I}{2\pi s}\hat{\phi}$, campo dipolar esférico $(A_r, A_\theta, A_\phi)$ y cilíndrico a coordenadas cartesianas $(A_x, A_y, A_z)$ en puntos 3D. | `transformacio_camps_coordenades_curvilinies` |
| **E-04 y E-05** | **Álgebra Vectorial y Versores** | Tema 1 (p.1–2) | Descomposición ortogonal de un vector $\vec{v} = \vec{p} + \vec{q}$ respecto a $\vec{u}$, y productos vectoriales cruzados entre versores curvilíneos $(\hat{s}, \hat{\phi}, \hat{r}, \hat{\theta}, \hat{z}, \hat{x})$. | `descomposicio_vectorial_i_projeccio` |
| **P1.1.1** | **Lámina de Corriente de Hertz** | Parcial 20/11/2024 (p.43–44, 55–57) | Lámina conductora cuadrada de $40\text{ cm}$ con $V(t) = 12\sum \text{sech}(t - 16m)$, resistencia $50\,\Omega$, densidad superficial $\vec{K}_f(t) = -0.6\hat{x}\text{sech}$, campos radiados $\vec{H}(0^+) = 0.3\hat{y}\text{sech}\text{ A/m}$, $\vec{E}(0^+) = -113.1\hat{x}\text{sech}\text{ V/m}$, Poynting $33.93\text{ W/m}^2$, y trazas de osciloscopio en CH1, CH2 ($z=3\text{ m}, \tau=10\text{ ns}$) y CH3 ($z=-1.8\text{ m}, \tau=6\text{ ns}$). | `lamina_corrent_emissio_ones_hertz`, `ona_pulsada_parametres_i_fwhm` |
| **P1.1.2** | **Radar Submarino con Atenuación** | Práctica Fotónica (p.45) | Radar submarino pulsado en agua ($n=4, \alpha = 0.16\text{ Np/m}$), pulso gaussiano $E_{pk} = 95\text{ V/cm}$, $T_{\text{FWHM}} = 12\text{ ns}$, área de captación $560\text{ cm}^2$ y umbral $U_{\min} = 1.2\text{ nJ}$: alcance máximo $L < 20.17\text{ m}$ y frecuencia máxima no ambigua $f < 1.86\text{ MHz}$. | `radar_pulsat_abast_atenuacio_i_ambiguitat` |
| **P1.1.3 y P1.1.10** | **Pulso Gaussiano y Semipotencia** | Práctica Fotónica (p.46, 52, 58) | Onda plana gaussiana en el vacío, ecuación de ondas, densidad electromagnética y balance de energía en cubo $L=2z_0$; determinación de planos de semipotencia $\mathcal{P}_0/2$ en $t=3t_0$: $x = (3\pm\sqrt{\ln 2})vt_0$. | `ona_pulsada_parametres_i_fwhm`, `ona_electromagnetica_propagacio_arbitraria` |
| **P1.1.4** | **Calentamiento Térmico por Pulso Sech** | Práctica Fotónica (p.46, 59) | Pulso magnético $\vec{H} = H_0 \hat{y}\text{sech}(\alpha(z-\chi t))$ que calienta un cilindro de agua ($R=1.5\text{ mm}, H=3\text{ mm}$) en $1^\circ\text{C}$ con $15\%$ de pérdidas por reflexión: balance calorimétrico e integración de Poynting ($H_0 \approx 10\text{ A/mm}$ de aula / $1028\text{ A/mm}$ SI). | `escalfament_termic_pols_electromagnetic` |
| **P1.1.5** | **Onda Plana Armónica** | Práctica Fotónica (p.47, 59) | Onda plana senoidal $\vec{E} = E_0\hat{y}\cos(\omega t - kz)$, verificación de la ecuación de ondas, relación $\omega/k = c$ y vector de Poynting instantáneo $\vec{\mathcal{P}}(z,t) = \frac{E_0^2}{\eta}\hat{z}\cos^2(\omega t - kz)$. | `ona_electromagnetica_plana_relacions`, `vector_poynting_i_intensitat` |
| **P1.1.6** | **Fuente de Luz Pulsada Biomédica** | Práctica Fotónica (p.47, 60) | Láser para depilación con fluencia $9\text{ J/cm}^2$, $T_{\text{FWHM}} = 1.5\text{ ms}$ y piel con $n=1.4$: potencia de pico $P_{pk} = 5.64\text{ kW/cm}^2$, campo eléctrico $E_{pk} = 1.23\text{ kV/cm}$ y campo magnético $H_{pk} = 4.58\text{ A/cm}$. | `ona_pulsada_parametres_i_fwhm` |
| **P1.1.7** | **Lámina Dieléctrica y Ecos Múltiples** | Convocatoria REAVA 2022 (p.48–49, 61–62) | Muestra dieléctrica sin pérdidas de grosor $d=1.2\text{ cm}, n=4$ entre antenas TX y RX a $L=12\text{ cm}$: tiempo de tránsito $T_m = 0.16\text{ ns}$, coeficientes $\rho_{01} = -0.6, \tau_{01} = 0.4, \tau_{10} = 1.6$, trenes de pulsos reflejados ($E_{r1} = -1.38\text{ V}, E_{r2} = 0.883\text{ V}$) y transmitidos ($E_{t1} = 1.472\text{ V}, E_{t2} = 0.53\text{ V}$). | `multiples_reflexions_slab_dielectric` |
| **P1.1.8** | **Caracterización de Medio Viscoso** | Convocatoria REAVA Junio 2024 (p.50, 63) | Generador de pulsos secante hiperbólica, reflectancia observada en osciloscopio $\rho = -0.2 \implies$ índice de refracción de la muestra $n = 1.5$, distancia al sensor $L_1 = 45\text{ cm}$ por retardo de eco $\Delta t = 3\text{ ns}$ y trazas temporales. | `incidencia_normal_dielectric_reflexio_transmissio` |
| **P1.1.9** | **Sensor en Líquido y Diagrama Espacio-Tiempo** | Examen Parcial Noviembre 2025 (p.51, 64–65) | Pulso láser de $120\,\mu\text{J}$, FWHM $65.5\text{ ps}$, líquido $n=1.5$, sensores en $z=-6, -15, -27\text{ cm}$ y $z=9\text{ cm}$: amplitudes $A = 942.8\text{ V}, B = -188.6\text{ V}$, retardos, energía captada en el fondo $U_s = 35.5\text{ pJ}$ y diagrama $(z, t)$. | `incidencia_normal_dielectric_reflexio_transmissio`, `ona_pulsada_parametres_i_fwhm` |
| **P1.1.11** | **Ondas Incidentes en Matriz de Sensores** | Examen Final 13/01/2022 (p.53, 66–68) | Ondas planas emitidas por helicóptero ($\theta_h=45^\circ$, pulso sech) y barco ($\theta_b=30^\circ$, pulso gaussiano) que inciden sobre matriz cuadrada de 4 sensores ($D=2.5\text{ m}$): vectores de propagación $\hat{u}_h, \hat{u}_b$, campos $\vec{E}, \vec{H}$, Poynting y retardos temporales ($T_{31h} = 5.89\text{ ns}, T_{21b} = 4.17\text{ ns}$). | `ona_plana_direccio_arbitraria_i_retards` |
| **P1.1.12** | **Triangulación Radar con Rayo Reflejado en Suelo** | Examen Final Enero 2026 (p.54, 69) | Localización de avión mediante dos antenas transmisoras a $H_T=67.5\text{ m}$ ($\theta_1=45^\circ, \theta_2=150^\circ$), rayo directo y rayo reflejado en suelo con retardo $\Delta T = 360\text{ ns}$: inversión trigonométrica exacta determinando altura $H_A = 252.0\text{ m}$ y distancia horizontal $L_A = 184.5\text{ m}$. | `triangulacio_radar_directe_i_reflexio_terra` |

### 1.7 Problemas Canónicos de Análisis Espectral y Régimen Continuo CW (ETSETB - UPC Tema 2)

El Tema 2 sistematiza el régimen sinusoidal continuo (CW), las transformaciones fasoriales rigurosas, la relación de dispersión en el espectro electromagnético, las ondas planas 3D en medios dieléctricos arbitrarios y el cálculo del vector de Poynting promedio:

| N.º | Problema / Examen | Convocatoria / Ref. | Problemas Clave de la Evaluación Oficial | Calculadoras Asociadas |
|---|---|---|---|---|
| **P2.1** | **Transformaciones Fasor-Temporal y Poynting** | Tema 2 (p.16) | Dualidad tiempo-frecuencia bajo convenio $\cos\varphi = \text{Re}[e^{j\varphi}]$, $\sin\varphi = \text{Re}[-je^{j\varphi}]$, fasores de ondas viajeras y estacionarias ($2\hat{x}\cos(kz)\cos(\omega t)$), y cálculo de vector de Poynting promedio. | `conversio_temporal_fasorial_i_poynting` |
| **P2.2** | **Propagación a través del Espectro Electromagnético** | Tema 2 (p.17, 25) | Ondas planas en el vacío para LW ($270\text{ kHz}, \lambda=1111\text{ m}$), FM ($92.5\text{ MHz}, \lambda=3.24\text{ m}$), UHF ($440\text{ MHz}, \lambda=0.68\text{ m}$), microondas ($2.5\text{ GHz}, \lambda=12\text{ cm}$) y luz visible ($5\times 10^{14}\text{ Hz}, \lambda=0.6\ \mu\text{m}$); efecto de medio dieléctrico $\varepsilon_r=9 \implies n=3$. | `espectre_freq_i_propagacio_medi` |
| **P2.3** | **Onda Plana Uniforme 1D en Aire a 100 MHz** | Tema 2 (p.17, 25) | Onda en $+z$ con $\vec{H}_0 = \frac{1}{\pi\sqrt{2}}(\hat{x}+\hat{y})\text{ A/m}$, deducción del fasor eléctrico $\vec{E}(z) = \frac{120}{\sqrt{2}}(\hat{x}-\hat{y})e^{-j\frac{2\pi}{3}z}\text{ V/m}$ y potencia promedio $\langle P \rangle = 19\hat{z}\text{ W/m}^2$. | `ona_plana_1d_harmonico_medi` |
| **P2.4** | **Examen Evaluación Continua Dieléctrico (Nov 2020)** | Evaluación Continua 03/11/2020 (p.18) | Onda propagating en $-\hat{z}$ en medio $n=1.54$ a $f=5\text{ GHz}$, $\vec{\mathcal{H}}(0,0) = 12.5(\hat{x}+\hat{y})\text{ mA/m}$: $\lambda=3.9\text{ cm}, k=161.27\text{ m}^{-1}$, fasores $\vec{H}(z), \vec{E}(z) = \frac{\eta_0}{n}H_0(\hat{y}-\hat{x})e^{jkz}$, y vector de Poynting $\vec{\mathcal{P}}_m = -38.25\hat{z}\ \mu\text{W/m}^2$. | `ona_plana_1d_harmonico_medi` |
| **P2.5** | **Onda 3D con Componentes Complejas y Transversales** | Tema 2 (p.19, 25–27) | Medio $n=3$, $\vec{E} = [D\hat{x} + \sqrt{6}(1+j)\hat{y} - (3+j)\hat{z}]e^{-j\pi(2x+\sqrt{3}y+\sqrt{2}z)}$: deducción de $D=-j\sqrt{2}\text{ V/m}$ por $\vec{k}\cdot\vec{E}=0$, $\lambda=2/3\text{ m}, f=150\text{ MHz}$, fasor magnético $\vec{H}$ y Poynting $\vec{\mathcal{P}}_m = \frac{1}{10\pi}(2\hat{x}+\sqrt{3}\hat{y}+\sqrt{2}\hat{z})\text{ W/m}^2$. | `ona_plana_3d_complexa_transversalitat` |
| **P2.6** | **Inversión Paramétrica y Flujo de Potencia a 600 MHz** | Tema 2 (p.20, 28–29) | Onda en vacío con $f=600\text{ MHz}, \langle P \rangle = 6\text{ mW/m}^2$, $\vec{E}_0 = E_0[\sqrt{3}(2-j)\hat{x} + 2(1+2j)\hat{y} - (a-j)\hat{z}]$: resolución del sistema algebraico dando $a=2, b=2\pi, c=1$ y amplitud $E_0 = 336.3\text{ mV/m}$. | `inversio_parametres_ona_plana_i_potencia` |
| **P2.7** | **Onda en Dieléctrico n=2 a 300 MHz** | Tema 2 (p.21, 30) | Campo $\vec{E} = E_0[(\sqrt{3}-j)\hat{x} + \sqrt{3}j\hat{y} - j\hat{z}]e^{-j2\pi(y+\sqrt{3}z)}$ en $n=2$: velocidad $v=1.5\times 10^8\text{ m/s}, f=300\text{ MHz}, \eta=60\pi\,\Omega$, y extracción de $E_0 = 68.6\text{ mV/m}$ para $P_0 = 100\ \mu\text{W/m}^2$. | `ona_plana_3d_complexa_transversalitat` |
| **P2.8** | **Onda Transversal con Componente kx Nula** | Tema 2 (p.21, 31) | Onda a $150\text{ MHz}$ en $n=2$ con $\vec{E} = E_0[(1-\sqrt{3}j)\hat{x} + j\hat{y} - \sqrt{3}j\hat{z}]e^{-j\vec{k}\cdot\vec{r}}$ y $k_x=0$: cálculo de $\vec{k} = \pi(\sqrt{3}\hat{y}+\hat{z})\text{ rad/m}$, fasores y Poynting $\vec{\mathcal{P}}_m = \frac{E_0^2}{30\pi}(\sqrt{3}\hat{y}+\hat{z})\text{ W/m}^2$. | `ona_plana_3d_complexa_transversalitat` |
| **P2.9** | **Permitividad eps_r=4 y Potencia Ajustada a Impedancia** | Tema 2 (p.22, 32) | Onda plana $\vec{E} = E_0[(1+j)\hat{x} + (j-1)\hat{z}]e^{j3\pi y}$ en $\varepsilon_r=4$: frecuencia $f=225\text{ MHz}$, impedancia $\eta=60\pi\,\Omega$, balance $|\vec{\mathcal{P}}_m| = \eta/2 \implies E_0 = 30\pi\text{ V/m} \approx 94.25\text{ V/m}$ y fasores. | `ona_plana_medi_permetivitat_i_potencia_ajustada` |
| **P2.10** | **Reconstrucción desde Tríada Ortogonal u_E y u_H** | Tema 2 (p.23, 33) | Campo magnético en $\hat{x}+3\hat{y}$ con $H_0=0.13\text{ A/m}$ y eléctrico en $3\hat{x}-\hat{y}+\sqrt{6}\hat{z}$ a $15\text{ MHz}$: comprobación $\vec{u}_E\cdot\vec{u}_H \equiv 0$, vector de propagación $\hat{u}_k$, $E_0 \approx 49\text{ V/m}$ y Poynting $\vec{\mathcal{P}}_m = 3.18\hat{u}_k\text{ W/m}^2$. | `ona_plana_triada_ortogonal_camp_i_propagacio` |
| **P2.11** | **Flujo de Poynting en Apertura Finita Rectangular** | Tema 2 (p.23, 33) | Onda en vacío $\vec{E} = E_0\hat{z}e^{j2\sqrt{2}\pi x}e^{-j2\sqrt{2}\pi y}$ a $600\text{ MHz}$ ($\lambda=0.5\text{ m}$): flujo de potencia $P=11.7\text{ mW}$ a través de apertura $2\lambda \times \lambda$ perpendicular, deducción rigurosa de $E_0 = 5.0\text{ V/m}$. | `flux_potencia_superficie_finita_apertura` |
| **P2.12** | **Onda con Ángulo pi/3 y Polarizaciones Desacopladas** | Tema 2 (p.24, 33–34) | Onda en vacío a $450\text{ MHz}$ con $\vec{E}\perp\hat{z}, \vec{H}\perp\hat{y}$, ángulo $\pi/3$ con $Y$ y $P=1\text{ W/m}^2$: demostración de $k_z=0$, $\hat{u}_k = (\sqrt{3}\hat{x}+\hat{y})/2$, $E_x = \sqrt{60\pi} \approx 13.73\text{ V/m}, E_y = -\sqrt{3}E_x$ y $\vec{H} = -\frac{2E_x}{\eta_0}\hat{z}$. | `reconstruccio_ona_restriccions_geometriches` |
| **P2.13** | **Parámetro Complejo de Polarización y Contorno Temporal** | Tema 2 (p.24, 33) | Onda en $n=3$ a $300\text{ MHz}$, $\vec{E} = E_0[A\hat{x} + j(\sqrt{3}\hat{y}-\hat{z})]e^{-j\alpha(y+\sqrt{3}z)}$ con $E_0=30\pi\text{ V/m}, \langle P \rangle = 60\pi\text{ W/m}^2$: $\alpha=3\pi\text{ m}^{-1}, |A|=2/\sqrt{3}$, y contorno $\vec{\mathcal{E}}(5,0,0, \pi/\omega)=\vec{0} \implies A = j 2/\sqrt{3}$. | `ona_plana_condicions_contorn_fase_i_polaritzacio` |


---

## 2. Catálogo Extendido de Trampas, Casos Límite y Excepciones Teóricas

El cruce de las 36 convocatorias universitarias oficiales (26 de Mecánica/Termodinámica + 10 de Electromagnetismo) con los 141 problemas de la colección de M. Net y los 17 problemas de fotónica y régimen pulsado permite formalizar **24 casos límite, trampas de corrección y excepciones teóricas canónicas**:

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

### 2.19 Trampa T19: FWHM en Amplitud de Campo Eléctrico vs Potencia en Pulsos Gaussianos
* **Convocatorias:** Problemas P1.1.2, P1.1.6, P1.1.10; Exámenes Fotónica UPC.
* **El Problema:** Confundir la anchura a media altura ($T_{\text{FWHM}}$) definida sobre la envolvente del campo eléctrico con la definida sobre la envolvente de potencia o intensidad.
* **Solución en AcademicCore:** Para un pulso gaussiano estándar:
  $$E(t) = E_0 e^{-4\ln 2 (t/T_{\text{FWHM},E})^2}$$
  El flujo de potencia electromagnética (vector de Poynting) es proporcional a $E^2(t)$:
  $$S(t) \propto E^2(t) = E_0^2 e^{-8\ln 2 (t/T_{\text{FWHM},E})^2} = E_0^2 e^{-4\ln 2 (t/T_{\text{FWHM},P})^2}$$
  Por lo tanto, la anchura a media altura de potencia es estrictamente menor por un factor $\sqrt{2}$:
  $$T_{\text{FWHM},P} = \frac{T_{\text{FWHM},E}}{\sqrt{2}} \approx 0.7071 T_{\text{FWHM},E}$$
  La integral temporal de energía por unidad de área (fluencia $F = \int S(t) dt$) debe incorporar este factor en el denominador: $\int e^{-8\ln 2 (t/T_E)^2} dt = \frac{T_E}{2}\sqrt{\frac{\pi}{2\ln 2}}$. La omisión de este factor produce un error del $29.3\%$ en la potencia media y el alcance de radar.

### 2.20 Trampa T20: Emisión Simétrica Bilateral por Láminas de Corriente de Hertz
* **Convocatorias:** Problema P1.1.1; Experimento canónico de Hertz.
* **El Problema:** Igualar la potencia de onda radiada a la potencia de un generador ideal $V\cdot I$ o asumir radiación unilateral.
* **Solución en AcademicCore:** Una lámina superficial infinita en $z=0$ con densidad de corriente $\vec{K}_f(t) = K_0 f(t)\hat{y}$ emite ondas planas simétricas tanto hacia el semiespacio $z > 0$ como hacia $z < 0$:
  $$\vec{H}(0^+, t) = -\frac{1}{2}K_0 f(t)\hat{x}, \quad \vec{H}(0^-, t) = +\frac{1}{2}K_0 f(t)\hat{x}$$
  cumpliendo rigurosamente la condición de contorno de salto de Ampère:
  $$\hat{n}_{1\to 2}\times(\vec{H}^+ - \vec{H}^-) = \hat{z}\times(-K_0 f(t)\hat{x}) = -K_0 f(t)\hat{y} = -\vec{K}_f(t)$$
  Por simetría y continuidad de Faraday, el campo eléctrico tangencial es continuo: $\vec{E}(0^+, t) = \vec{E}(0^-, t) = -\frac{1}{2}\eta K_0 f(t)\hat{y}$. La potencia radiada total por unidad de área es la suma de ambos semiespacios: $S_{\text{tot}} = S^+ + S^- = 2 \cdot \frac{1}{4}\eta K_0^2 f(t)^2 = \frac{1}{2}\eta K_0^2 f(t)^2$.

### 2.21 Trampa T21: Trenes de Pulsos por Reflexiones Internas Múltiples en Slabs Dieléctricos
* **Convocatorias:** Problema P1.1.7 (REAVA 2022); Exámenes Finales Fotónica UPC.
* **El Problema:** Asumir que solo existe un eco reflejado en una lámina dieléctrica de caras plano-paralelas de espesor $d$.
* **Solución en AcademicCore:** En régimen de pulsos cortos donde la duración del pulso es mucho menor que el tiempo de tránsito de ida y vuelta ($T_{\text{FWHM}} \ll 2 T_m$, con $T_m = d n / c$), los pulsos no interfieren en el dominio continuo sino que se resuelven como una secuencia discreta de ecos separados temporalmente por $\Delta t = 2 T_m$:
  - Primer pulso reflejado (interfaz 1): $E_{r1} = \rho_{12} E_0 = \frac{1 - n}{1 + n} E_0$ (con inversión de fase si $n > 1$).
  - Segundo pulso reflejado (fondo del slab): $E_{r2} = \tau_{12} \rho_{23} \tau_{21} E_0 = (1 - \rho_{12}^2)\rho_{23} E_0$.
  - Ecos subsiguientes de orden $k$: amplitudes que decaen geométricamente como $(-\rho_{12})^{2k-1}$.
  El osciloscopio en el canal de entrada o de salida registrará un tren de pulsos con retardos $t_k = t_0 + (k-1) 2 T_m$, permitiendo medir directamente el espesor óptico $n d$.

### 2.22 Trampa T22: Atenuación Cuádruple en Radar y Sonar Pulsado con Detección Bidireccional
* **Convocatorias:** Problema P1.1.2; Exámenes de Radar y Microondas ETSETB.
* **El Problema:** Aplicar el factor de atenuación de Beer-Lambert $e^{-\alpha L}$ o $e^{-2\alpha L}$ en lugar del factor cuadrático de ida y vuelta sobre la energía.
* **Solución en AcademicCore:** Si el medio disipativo tiene constante de atenuación $\alpha$ (en Np/m):
  - El campo eléctrico en el blanco a distancia $L$ decae como $E(L) = E_0 e^{-\alpha L}$.
  - La densidad de energía reflejada por el blanco decae proporcional a $E^2(L) = E_0^2 e^{-2\alpha L}$.
  - El eco viaja de regreso una distancia $L$ adicional, atenuando el campo nuevamente por $e^{-\alpha L}$ y la energía por $e^{-2\alpha L}$.
  - La fluencia o energía total recibida decae según:
    $$U_{rx} = U_{tx} R_{\text{blanco}} e^{-4\alpha L}$$
  Para detectar un umbral mínimo $U_{\min}$, el alcance máximo es estrictamente:
  $$L_{\max} = \frac{1}{4\alpha} \ln\left(\frac{U_{tx} R_{\text{blanco}}}{U_{\min}}\right)$$
  Omitir el factor 4 en el denominador sobreestima el alcance máximo de detección por un factor de hasta 2 o 4 veces.

### 2.23 Trampa T23: Triangulación Geométrica Radar por Multicamino Directo y Reflejado
* **Convocatorias:** Problema P1.1.12 (Final Enero 2026); Sistemas de Localización y Radionavegación.
* **El Problema:** Asumir que la diferencia de tiempos entre el eco directo y el reflejado en el suelo proporciona directamente la distancia horizontal sin resolver el sistema de Fermat acoplado.
* **Solución en AcademicCore:** Para un radar a altura $H_R$ y un blanco a altura $H_A$ y distancia horizontal $L_A$:
  - Trayectoria directa: $d_1 = \sqrt{L_A^2 + (H_A - H_R)^2}$, tiempo $t_1 = d_1 / c$.
  - Trayectoria reflejada especular en el suelo ($z=0$): por el principio de Fermat y la imagen especular del radar a $-H_R$, la distancia es $d_2 = \sqrt{L_A^2 + (H_A + H_R)^2}$, tiempo $t_2 = d_2 / c$.
  - Retardo medido en osciloscopio: $\Delta T = t_2 - t_1 = \frac{d_2 - d_1}{c}$.
  Resolviendo algebraicamente con $d_1 = c t_1$:
  $$d_2^2 - d_1^2 = 4 H_A H_R \implies d_2 = d_1 + c \Delta T$$
  $$2 d_1 c \Delta T + (c \Delta T)^2 = 4 H_A H_R \implies H_A = \frac{2 d_1 c \Delta T + (c \Delta T)^2}{4 H_R}$$
  $$L_A = \sqrt{d_1^2 - (H_A - H_R)^2}$$
  Este procedimiento desacopla la altitud $H_A$ y la distancia de alcance horizontal $L_A$ con exactitud nanométrica.

### 2.24 Trampa T24: Mezcla de Unidades en Calorimetría Electromagnética
* **Convocatorias:** Problemas P1.1.4, Ejemplo 1; Bioelectromagnetismo e Hipertermia UPC.
* **El Problema:** Mezclar densidades de absorción volumétricas en $\text{J/cm}^3$ con parámetros del SI ($\text{J/(kg}\cdot\text{K)}$, $\text{kg/m}^3$, $\Omega/\text{m}$) al calcular el incremento térmico $\Delta T$.
* **Solución en AcademicCore:** El balance de energía térmica absorbing un pulso electromagnético uniforme de fluencia $F = \int S(t) dt$ a través de un área transversal $A$:
  $$Q = m c_e \Delta T = (\rho_{\text{masa}} V) c_e \Delta T$$
  La energía depositada por unidad de volumen es $u_v = Q / V = \rho_{\text{masa}} c_e \Delta T$.
  Para agua ($\rho_{\text{masa}} = 1000\text{ kg/m}^3 = 10^{-3}\text{ kg/cm}^3$, $c_e = 4184\text{ J/(kg}\cdot\text{K)}$):
  $$1\text{ cal/(g}\cdot^\circ\text{C)} = 4.184\text{ J/(cm}^3\cdot\text{K)} = 4.184\times 10^6\text{ J/(m}^3\cdot\text{K)}$$
  En exámenes oficiales, cuando se da la sección en $\text{cm}^2$ y la altura en $\text{cm}$, la conversión a metros cúbicos debe ser rigurosamente verificada por doble comprobación dimensional en la calculadora para evitar factores espurios de $10^3$ o $10^6$.

### 2.25 Trampa T25: Reglas de Signo y Cuadratura en la Transformación Temporal-Fasorial
* **Convocatorias:** Tema 2 (P2.1); Exámenes Oficiales de Fotónica y Teoría de Señales.
* **El Problema:** Confundir el convenio de signo fasorial para funciones senoidales $\sin(\omega t)$ al mapear a la base de exponencial compleja $e^{j\omega t}$.
* **Solución en AcademicCore:** Dado el convenio estándar $\vec{\mathcal{E}}(\vec{r},t) = \text{Re}[\vec{E}(\vec{r})e^{j\omega t}]$, la identidad analítica de Euler exige:
  $$\cos(\omega t + \varphi) = \text{Re}\left[e^{j\varphi} e^{j\omega t}\right] \implies \text{Fasor} = e^{j\varphi}$$
  $$\sin(\omega t + \varphi) = \cos\left(\omega t + \varphi - \frac{\pi}{2}\right) = \text{Re}\left[-j e^{j\varphi} e^{j\omega t}\right] \implies \text{Fasor} = -j e^{j\varphi} = e^{j(\varphi - \pi/2)}$$
  Escribir $+j$ en lugar de $-j$ para términos en seno introduce un error de fase de $180^\circ$ ($\pi$ rad), alterando radicalmente el estado de polarización y anulando falsamente la condición de transversalidad.

### 2.26 Trampa T26: Transversalidad en Ondas 3D con Componentes Complejas ($\vec{k}\cdot\vec{E} = 0$)
* **Convocatorias:** Tema 2 (P2.5, P2.8); Exámenes de Electromagnetismo Aplicado ETSETB.
* **El Problema:** Despejar componentes complejas de campo (como $D$ en $\vec{E}_0 = [D\hat{x} + \sqrt{6}(1+j)\hat{y} - (3+j)\hat{z}]$) tratando la condición $\vec{k}\cdot\vec{E} = 0$ como una única ecuación escalar real.
* **Solución en AcademicCore:** Como el vector de onda $\vec{k}$ es puramente real en medios sin pérdidas, pero el fasor de campo $\vec{E}_0$ es complejo, la transversalidad desacopla en dos ecuaciones algebraicas independientes para la parte real y la imaginaria:
  $$\vec{k}\cdot\text{Re}[\vec{E}_0] = 0 \quad \text{y} \quad \vec{k}\cdot\text{Im}[\vec{E}_0] = 0$$
  Para P2.5 con $\vec{k} = \pi(2\hat{x}+\sqrt{3}\hat{y}+\sqrt{2}\hat{z})$, esto da:
  $$2 D_r + \sqrt{3}\sqrt{6} - \sqrt{2}(3) = 0 \implies 2 D_r + 3\sqrt{2} - 3\sqrt{2} = 0 \implies D_r = 0$$
  $$2 D_i + \sqrt{3}\sqrt{6}(1) - \sqrt{2}(1) = 0 \implies 2 D_i + 3\sqrt{2} - \sqrt{2} = 0 \implies D_i = -\sqrt{2}$$
  Por lo tanto, $D = -j\sqrt{2}\text{ V/m}$ es puramente imaginario. Omitir la separación causa errores dimensionales y no detecta la elipticidad del campo.

### 2.27 Trampa T27: Desacoplamiento de Ejes por Componentes de Campo Nulas
* **Convocatorias:** Tema 2 (P2.12); Problemas de Reconstrucción de Ondas con Polarización Lineal.
* **El Problema:** No deducir la anulación estricta de una componente del vector de onda a partir de componentes nulas en los campos.
* **Solución en AcademicCore:** Para una onda que viaja con $\vec{E}\perp\hat{z}$ ($E_z = 0$) y $\vec{H}\perp\hat{y}$ ($H_y = 0$):
  La ley de Maxwell $\vec{H} = \frac{1}{\eta}(\hat{k}\times\vec{E})$ en su componente $y$ establece:
  $$H_y = \frac{1}{\eta}(k_{zu} E_x - k_{xu} E_z) = \frac{1}{\eta} k_{zu} E_x = 0$$
  Dado que para existir onda no trivial $E_x \ne 0$ (si $E_x=0 \implies E_y=0 \implies \vec{E}=\vec{0}$), se deduce necesariamente:
  $$k_{zu} = 0$$
  La propagación está estrictamente confinada al plano $XY$. Este paso analítico reduce un problema tridimensional con infinitas soluciones a dos ramas ortogonales exactas en el plano $XY$ con $k_{xu} = \pm \sin\theta$.

### 2.28 Trampa T28: Fluctuación del Vector de Poynting Instantáneo vs Promedio en Régimen CW
* **Convocatorias:** Tema 2 (P2.1, P2.3); Finales 2021 a 2024.
* **El Problema:** Confundir el vector de Poynting instantáneo $\vec{\mathcal{P}}(\vec{r},t) = \vec{\mathcal{E}}\times\vec{\mathcal{H}}$ con su promedio temporal $\vec{\mathcal{P}}_{av} = \frac{1}{2}\text{Re}[\vec{E}\times\vec{H}^*]$.
* **Solución en AcademicCore:** En régimen continuo sinusoidal:
  $$\vec{\mathcal{P}}(\vec{r},t) = \frac{1}{2}\text{Re}\left[\vec{E}\times\vec{H}^*\right] + \frac{1}{2}\text{Re}\left[\vec{E}\times\vec{H} e^{j 2\omega_0 t}\right]$$
  El flujo de potencia real transportado es exclusivamente el primer término constante en el tiempo. El segundo término oscila a frecuencia doble $2\omega_0$ con promedio temporal nulo. En ondas estacionarias puras como $\vec{\mathcal{E}} = 2\hat{x}\cos(kz)\cos(\omega t)$, el desfase relativo entre $\vec{E}$ y $\vec{H}$ es de $\pi/2$ (en cuadratura), haciendo que $\vec{E}\times\vec{H}^*$ sea puramente imaginario y el flujo neto de energía promedio sea idénticamente cero ($\vec{\mathcal{P}}_{av} \equiv \vec{0}$).

### 2.29 Trampa T29: Integración de Flujo de Poynting sobre Aperturas Oblicuas
* **Convocatorias:** Tema 2 (P2.11); Antenas y Radiometría ETSETB.
* **El Problema:** Multiplicar la densidad de potencia $|\vec{\mathcal{P}}_{av}|$ directamente por el área física $A$ de una apertura sin proyectar con el versor normal $\hat{n}$.
* **Solución en AcademicCore:** El flujo de potencia electromagnética captado por una apertura plana de área $A$ y normal exterior $\hat{n}$ es:
  $$P = \iint_A \vec{\mathcal{P}}_{av} \cdot d\vec{A} = \left(\vec{\mathcal{P}}_{av}\cdot\hat{n}\right) A = |\vec{\mathcal{P}}_{av}| (\hat{k}\cdot\hat{n}) A$$
  Si la onda incide oblicuamente con un ángulo $\theta$ respecto a la normal del plano (como en P2.11 donde $\hat{k} = \frac{-\hat{x}+\hat{y}}{\sqrt{2}}$ y la apertura está en el plano $x = 2\lambda$ con normal $\hat{n} = -\hat{x}$), el factor de proyección es $\hat{k}\cdot\hat{n} = \frac{1}{\sqrt{2}} \approx 0.7071$. Omitir este coseno proyectivo sobreestima la potencia captada en un $41.4\%$ e invalida el cálculo del campo eléctrico $E_0$.

### 2.30 Trampa T30: Criterio de Aproximación de Onda Plana vs Difracción de Huygens-Rayleigh
* **Convocatorias:** Tema 2 (Sección 2.3); Óptica y Sistemas Fotónicos.
* **El Problema:** Asumir que un haz láser o una antena emite ondas planas uniformes válidas a cualquier distancia $L$ de propagación.
* **Solución en AcademicCore:** Una onda plana ideal requiere frentes de fase infinitos ($\partial/\partial x = \partial/\partial y = 0$). Un haz físico real con apertura o cintura $D = 2 w_0$ sufre difracción por el principio de Huygens-Fresnel, abriendo un ángulo de divergencia angular $\theta_d \approx 1.22 \lambda / D$.
  La aproximación de onda plana solo es rigurosa en el **campo cercano paraxial (rango de Rayleigh)**:
  $$L \ll z_R = \frac{\pi w_0^2}{\lambda} \iff N_F = \frac{w_0^2}{\lambda L} \gg 1$$
  A distancias $L > z_R$ (campo lejano de Fraunhofer), el frente de onda se curva esféricamente, la amplitud decae como $1/L$ y la aproximación de onda plana deja de ser aplicable.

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

### 3.4 Procedimiento PH-P4: Análisis de Propagación de Ondas Pulsadas y Trazas de Osciloscopio con Disparo (Trigger)
```mermaid
flowchart TD
    A["Definir Perfil de Pulso f(t) y Parámetros:\nE_pic, T_FWHM, Dirección u_p, Polarización u_e"] --> B["Calcular Vector de Onda y Velocidad de Fase:\nv = c / n, u_h = u_p × u_e, η = η_0 / n"]
    B --> C["Determinar Retardos Espaciales a Sensores:\nRetardo T_k = r_k · u_p / v"]
    C --> D["Identificar Evento de Sincronismo (Trigger):\nCanal de disparo CH_trig, Umbral V_trig, Pendiente (+/-)"]
    D --> E["Calcular Tiempo de Disparo Absoluto t_trig:\nV_trig(t_trig) = V_umbral"]
    E --> F["Mapear Eje Temporal en Pantalla de Osciloscopio:\nt_osc = t - t_trig"]
    F --> G["Generar Trazas Multicanal V_k(t_osc):\nIncluir factores de antena/sonda y atenuación"]
```

### 3.5 Procedimiento PH-P5: Reflexión Múltiple en Láminas Dieléctricas (Régimen Pulsado Fabry-Pérot)
```mermaid
flowchart TD
    A["Lámina Dieléctrica: Espesor d, Índice n2 entre n1 y n3"] --> B["Coeficientes de Fresnel en Fronteras:\nρ12 = (n1-n2)/(n1+n2), τ12 = 2n1/(n1+n2)\nρ23 = (n2-n3)/(n2+n3), τ21 = 2n2/(n1+n2)"]
    B --> C["Calcular Tiempo de Tránsito de Ida y Vuelta:\nΔt_echo = 2 d n2 / c"]
    C --> D{"¿T_FWHM << Δt_echo?"}
    D -->|Sí: Pulsos Separados| E["Descomponer en Tren Discreto de Ecos:\nEco 1: E_r1 = ρ12 E0 en t = t0\nEco 2: E_r2 = τ12 ρ23 τ21 E0 en t = t0 + Δt_echo\nEco k: E_rk con factor (ρ21 ρ23)^(k-2)"]
    D -->|No: Interferencia Continua| F["Aplicar Teoría de Capas Antirreflejantes Continuas:\nMatriz de Transferencia de Capa Delgada"]
    E --> G["Trazar Señal en CH1 (Reflexión) y CH2 (Transmisión)"]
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

### 4.6 Gráfica G6: Trazas Multicanal de Osciloscopio con Sincronismo (CH1, CH2, CH3) y Diagramas Espacio-Tiempo $(z, t)$
1. **Trazas de Osciloscopio en el Dominio Temporal ($t - t_{\text{trig}}$):**
   - **Eje horizontal calibrado:** Tiempo relativo en pantalla respecto al evento de disparo (trigger), con graduación por división (ns/div o µs/div).
   - **Sincronismo de Disparo (Trigger):** Canal fuente especificado (ej. CH1), nivel de tensión de umbral ($V_{\text{trig}}$, típicamente al 50% de pico) y flanco de transición (subida/bajada). El evento de disparo define estrictamente el origen $t_{\text{osc}} = 0$.
   - **Trazas multicanal diferenciadas:**
     * **CH1 (Amarillo):** Pulso incidente emitido o señal en la posición de referencia $z_1$.
     * **CH2 (Azul Cian):** Pulso recibido en el sensor espacial $z_2$ o eco reflejado con retardo de propagación $\Delta t = (z_2 - z_1)/v$.
     * **CH3 (Magenta):** Señal transmitida al medio exterior o secuencia de ecos internos múltiples espaciados por $2 T_m = 2dn/c$.
   - **Cursores de medición ($\Delta t, \Delta V$):** Marcadores superpuestos indicando la diferencia de tiempo entre crestas y el factor de atenuación o reflexión, permitiendo al usuario validar visualmente la velocidad de fase $v = \Delta z / \Delta t$ y el índice de refracción $n$.
2. **Diagramas Espacio-Tiempo $(z, t)$ (Trayectorias de Fase de Onda):**
   - **Eje horizontal:** Coordenada espacial de propagación $z$ (m).
   - **Eje vertical:** Tiempo transcurrido $t$ (s o ns).
   - **Líneas de propagación hacia adelante ($z - vt = \text{cte}$):** Rayos con pendiente $dt/dz = +1/v = n/c$.
   - **Líneas de propagación reflejadas ($z + vt = \text{cte}$):** Rayos con pendiente invertida $dt/dz = -1/v = -n/c$.
   - **Interfaces y medios estratificados ($z = 0, z = d$):** Líneas verticales que marcan las discontinuidades materiales; en medios con mayor índice $n$, la pendiente de la recta se incrementa proporcionalmente a la reducción de velocidad ($v = c/n$).
   - **Puntos de dispersión y amplitudes:** Marcadores en las interfaces con los coeficientes de Fresnel correspondientes ($\rho_{12}, \tau_{12}, \rho_{23}, \tau_{23}$).

### 4.7 Gráfica G7: Elipses de Polarización Fasorial y Tríadas Ortonormales 3D $(\hat{k}, \hat{u}_E, \hat{u}_H)$
1. **Elipse de Polarización en el Plano Transversal $(\hat{u}_1, \hat{u}_2)$:**
   - **Plano ortogonal al vector de propagación $\hat{k}$:** Definido por versores base $\hat{u}_1, \hat{u}_2$ perpendiculares a $\hat{k}$.
   - **Trayectoria cerrada instantánea $\vec{\mathcal{E}}_\perp(t)$:** Trazado del vector campo eléctrico en un ciclo completo $0 \le t \le T$.
   - **Estados canónicos:**
     * **Lineal:** Segmento rectilíneo inclinado a un ángulo $\psi = \arctan(E_{02}/E_{01})$ si la diferencia de fase es $\Delta\varphi = 0$ o $\pi$.
     * **Circular:** Circunferencia de radio $E_0$ si $E_{01} = E_{02}$ y $\Delta\varphi = \pm \pi/2$ (Dextrógira si gira en sentido horario mirando en la dirección de propagación, Levógira si antihorario).
     * **Elíptica general:** Elipse con semiejes mayor $a$ y menor $b$, ángulo de inclinación $\psi$ y relación axial $AR = a/b$.
   - **Flecha de sentido temporal:** Marcadores direccionales que indican el sentido de giro al avanzar el tiempo.
2. **Tríada Ortonormal 3D en el Espacio $(\hat{k}, \hat{u}_E, \hat{u}_H)$:**
   - **Origen de coordenadas:** Punto espacial de referencia $\vec{r}_0$.
   - **Vectores tridimensionales normalizados:**
     * Versor de propagación $\hat{k}$ en rojo, señalando la dirección de avance de fase y del vector de Poynting $\vec{\mathcal{P}}_{av}$.
     * Versor de campo eléctrico $\hat{u}_E$ en azul, contenido en el plano de polarización.
     * Versor de campo magnético $\hat{u}_H$ en verde, perpendicular tanto a $\hat{k}$ como a $\hat{u}_E$.
   - **Regla de la mano derecha explícita:** Verificación visual de $\hat{u}_k = \hat{u}_E \times \hat{u}_H$.

---

## 5. Auditoría de muestras de las calculadoras (no es certificación)

> **Revisión del 2026-12-15 (§9.407; las cifras de tests y casos son de esa fecha, ver la actualización del 2026-12-22 al inicio).** `audita_laboratorio_fisica()` devuelve 332/332 operaciones y la suite de física recogida es de 76 ficheros / 1332 tests (exit 0 en local el 2026-12-15). La validación de regla 11 ya existe como matriz ejecutable (`physics/validacion_externa.py`, 46 casos: 40 oficiales, 2 analíticos, 4 experimentales; §9.51–§9.80 de `PHYSICS_LAB.md`). Las cifras 198 / 420 / 24 ficheros de la revisión siguiente son históricas del 2026-12-08.
>
> **Revisión del 2026-12-08.** Este apartado se titulaba «Auditoría y Certificación de las 149 Calculadoras». Comprobado en el código y ejecutado hoy en local:
>
> - `audita_laboratorio_fisica()` devuelve ahora `total_operaciones: 198`, `comprobadas: 198`, sin fallos y sin operaciones sin muestra (la cifra de 149 es histórica).
> - Lo que comprueba (`physics/muestras.py`): ejecuta **una muestra por operación** y exige que el sello interno de la propia calculadora salga verificado. **No compara con ninguna respuesta oficial** ni comprueba que las muestras procedan de los exámenes. Es una prueba de humo con oráculo interno, no una validación de regla 11.
> - `python -m pytest tests/test_physics*.py`: **420 passed** (24 ficheros, 2026-12-08, local; CI de GitHub no ejecutada). La cifra de 204 + 14 tests de abajo es histórica.
> - Los casos con respuesta oficial que sí existen (libro de M. Net, auditoría de estrés de Electromagnetismo) llaman a funciones de dominio y se cuentan en `MATHLAB_VALIDACION_OFICIAL.md`; no hay un catálogo por apartado con fuente, respuesta oficial, respuesta del motor y estado para este laboratorio.
>
> El texto original se conserva debajo como registro histórico. Sus expresiones «certifica las 149 calculadoras» y «fidelidad matemática y física absoluta» no deben leerse como evidencia vigente.


(Texto histórico:) la ejecución de la auditoría formal en `academic_core.domain.circuits.physics.muestras` comprueba las 198 operaciones registradas con las muestras canónicas extraídas de estas 36 convocatorias oficiales, los 141 problemas de la colección de M. Net y los 30 problemas avanzados de fotónica, régimen pulsado y análisis espectral CW:
```python
>>> from academic_core.domain.circuits.physics.muestras import audita_laboratorio_fisica
>>> audita_laboratorio_fisica()
{
    'total_operaciones': 198,
    'comprobadas': 198,
    'sin_muestra': [],
    'fallos': [],
    'certifica': True
}
```
La suite de física actual —`tests/test_physics_*.py` y `tests/test_fisica_*.py` (76 ficheros, 1332 tests recogidos)— se ejecutó el 2026-12-15 en local con resultado verde (código de salida 0). Esta auditoría documental no ejecutó la suite completa del repositorio ni la CI; los tests contrastan los casos catalogados y no prueban la corrección general del motor.

---

## 6. Auditoría de Estrés Anti-Overfitting, Trazabilidad Formal y Verificación Cruzada por Doble Camino

Siguiendo la directriz estricta para evitar sobreajuste (overfitting) y garantizar que el motor resuelve analítica y canónicamente desde el enunciado abstracto sin atajos prefijados, se implementó la suite `tests/test_physics_electromagnetisme_stress_audit.py` (18 comprobaciones de estrés y escalado):

1. **Resolución canónica y Anti-Overfitting (Scaling Invariance & Arbitrary Parameters):**
   - **Escalado continuo de carga y energía electrostática:** Comprobación de invariancia de escala $Q \to k Q \implies V \to k V$, $U \to k^2 U$ en distribuciones esféricas concéntricas sobre múltiples órdenes de magnitud ($k \in [0.1, 10.0]$).
   - **Teorema de Poynting y balance Joule exacto paramétrico:** Comprobación para cualquier combinación arbitraria de conductividad $\sigma$, radios coaxial $a, b$, corriente $I$ y longitud $L$: $\oint \vec{S}\cdot d\vec{A} \equiv I^2 R$ con residuo $|P_{\text{Poynting}} - P_{\text{Joule}}| < 10^{-12}\text{ W}$.
   - **Leyes de escala para distribuciones radiales $\rho(r) = a r^n$:** Carga total y campo exterior escalan exactamente con el radio de la esfera sin memorización de constantes fijas.

2. **Auditoría Formal de la Traza Paso a Paso (`Trace`):**
   - Toda operación genera pasos obligatorios de tipo `kind="metodo"` con regla canónica (`rule`), etiquetas estructuradas (`before`, `after`) y justificación física sustantiva (`why`), sin cadenas vacías ni pasos meramente numéricos.
   - Verificación de hipótesis físicas explícitas (`hipotesis`) en cada cálculo (ej. equilibrio electrostático, calibre de Coulomb, aproximación de solenoide largo, propagación en vacío).

3. **Verificación Cruzada por Doble Camino Independiente (`Seal` / `VERIFIED`):**
   - **Energía electrostática:** Camino 1 ($U = \frac{1}{2}\sum Q_i V_i$) vs Camino 2 ($U = \int \frac{1}{2}\varepsilon_0 E^2 dV$), coincidencia estricta con diferencia $< 10^{-12}\text{ J}$.
   - **Fuerza e inducción mutua en espiras coplanares:** Camino 1 (Integración de Lorentz $d\vec{F} = I d\vec{L}\times\vec{B}$ en lados paralelos) vs Camino 2 (Derivada del flujo acoplado $F = I_2 \frac{\partial \Phi}{\partial a} = I_1 I_2 \frac{\partial M}{\partial a}$).
   - **Biot-Savart poligonal vs L'Hôpital continuo:** Camino 1 (Sumatorio discreto de lados rectos $B_n = \frac{\mu_0 I}{2\pi R} n \tan(\pi/n)$) vs Camino 2 (Límite analítico de L'Hôpital $n \to \infty \implies B_\infty = \frac{\mu_0 I}{2R}$), verificando convergencia monótona.
   - **Conservación de energía en transitorios cilíndricos:** Vector de Poynting entrante radialmente $\oint \vec{S}\cdot d\vec{A}$ coincide con la tasa de incremento de energía magnética en el interior $dU_m/dt$.
