# AerospaceLab — estado, lo que falta y limitaciones (2026-12-08)

> **Sincronización documental 2026-12-11 (capa 70).** Recuentos y puertas verificados sin cambios tras la capa 69: NO CERTIFICADO (A-01…A-03: 51/151; A-04…A-07: 14/64); detalle por capa en §10 (ampliaciones 65–69: fidelidad, sensibilidad, calibración balística, benchmarks y SGP4-vs-numérico). La CI de GitHub sigue sin arrancar jobs por billing de la cuenta; la verificación vigente es local (pytest dirigido + ambas puertas). Esta capa no toca motor ni inventarios.

> Resumen honesto del estado del laboratorio aeroespacial al integrar la rama `claude/inspiring-bardeen-vnri8p`
> en `main`. Rige AGENTS.md: sin evidencia no hay afirmación. Este documento **no certifica nada**. La puerta
> de certificación de A-01, A-02 y A-03 sigue en **NO CERTIFICADO**.

## 1. Resumen en una tabla

| Pregunta | Respuesta |
|---|---|
| ¿Está certificado A-01/A-02/A-03? | **No.** `python tools/aero_cert_gate.py` sale con 1: 51 ítems pendientes de 151. |
| ¿Está implementado todo el inventario de A-01/A-02/A-03? | Sí, en el sentido de que **no queda ningún HUECO**. Cada ítem tiene código y tests. 7 ítems siguen PARCIAL (§4). |
| ¿Está validado todo con exámenes oficiales? | **No.** 87 ítems son OFICIAL. Los 51 restantes tienen solo fuente publicada no oficial, oráculos internos o una validación parcial. |
| ¿Cubre todo el laboratorio? | **No.** El inventario certificable solo abarca A-01 (mecánica orbital y propulsión), A-02 (Tierra, visibilidad y astrometría) y A-03 (propagación y antenas UIT). A-04 a A-07 (balance de enlace, ruido, capa física y diagramas de enlace) están ESPECIFICADO/PARCIAL en `COVERAGE_CATALOG.md` y, desde 2026-12-10, tienen inventario y puerta propios (`AEROSPACE_CERTIFICACION_A04_A07.md`), también en **NO CERTIFICADO** (14 pendientes de 64). |
| ¿Pasa la suite? | La suite completa `-k "aero or orbital"` **no se ha re-ejecutado en la sesión 2026-12-10** (la corrida histórica de 2026-12-08 dio 4105 pasan / 158 xfail antes de los últimos commits de entonces). En esta sesión se ejecutaron las suites dirigidas de cada capa (ver §8): todas en verde. La CI de GitHub no arranca jobs por billing de la cuenta (verificado en los runs de merge; la verificación es local dirigida, §8/§10). |

## 2. Cómo leer los estados

Los estados están definidos en `tools/aero_cert_inventario.py` y se resumen en `AEROSPACE_CERTIFICACION_A01_A03.md`.

- **OFICIAL**: el motor resuelve, por su entrada pública, un ejercicio de un examen, libro o norma con solución impresa, y coincide. La tolerancia es una unidad del último dígito impreso. Solo esto certifica.
- **PUBLICADA**: coincide con una fuente publicada no oficial (Braeunig, apuntes web, fuentes secundarias). No certifica.
- **ORACULO**: implementado y comprobado con identidades, segundos caminos, casos límite y mutaciones, pero sin caso oficial. No certifica.
- **PARCIAL**: el test tiene que aportar datos o pasos que no están en el enunciado. No cuenta como resuelto por el motor.
- **HUECO**: no implementado. Hoy no hay ninguno.
- **NA**: no aplica a certificación por examen (parser, arquitectura, presentación, interfaz), con motivo documentado.

## 3. Estado por familia (salida de la puerta, 2026-12-08)

| Familia | OFICIAL | PUBLICADA | ORACULO | PARCIAL | HUECO | NA | Pendientes |
|---|---:|---:|---:|---:|---:|---:|---:|
| A-01 Mecánica orbital y propulsión | 65 | 10 | 8 | 4 | 0 | 10 | 22 |
| A-02 Tierra, visibilidad y astrometría | 10 | 2 | 10 | 2 | 0 | 3 | 14 |
| A-03 Propagación y antenas (UIT) | 12 | 0 | 14 | 1 | 0 | 0 | 15 |
| **Total** | **87** | **12** | **32** | **7** | **0** | **13** | **51** |

La lista ítem a ítem, con su evidencia, está en `AEROSPACE_CERTIFICACION_A01_A03.md`. Se regenera con la puerta.

## 4. Lo que falta, por qué y qué haría falta

### A-01 (22 pendientes)

| Grupo | Ítems | Estado | Qué falta |
|---|---|---|---|
| Solo con Braeunig o una web publicada | AM-12b, AS-01b, AS-04, AS-06, AS-07, AS-08, AS-09, AS-13, AS-27, AS-28 | PUBLICADA | Un examen o libro con solución impresa que el motor reproduzca. Las fuentes revisadas no lo traen o no coinciden (lista de descartes en `AEROSPACE_VALIDACION_OFICIAL.md`). |
| Sin caso oficial | AT-10e, AM-16, AM-17, AS-11c, AS-23, AS-25, AS-25g, AS-33h | ORACULO | Caso oficial. AS-33h: el caso ASU L5 tiene una errata. AS-23: ASU L13 (Tundra) tiene una errata no reproducible y VT cap. 14 no trae solución. |
| El motor no lo resuelve entero desde el enunciado | AS-14b (garganta y tobera adaptada), AS-15 (cámara de combustión), AS-16b (Saint-Robert y densidad de mezcla) | PARCIAL | Ampliar el motor para que no tenga que aportar datos el test, y además un caso oficial. (AS-10 ya se resuelve desde el enunciado con `arrastre_desde_altitud` y US76-1976; discrepa de la tabla de Braeunig por modelo de atmósfera, ver su catálogo.) |

### A-02 (14 pendientes)

| Grupo | Ítems | Estado | Qué falta |
|---|---|---|---|
| Geometría de órbita general | TV-03 (subpunto), TV-04 (ángulos y ρ̇), TV-05 (Doppler), TV-06 (ventanas), TV-11 (sombra cónica), TV-15 (ventanas con J2), TV-20 (propagación J2) | ORACULO | Caso oficial. El ejemplo CTS de KFUPM se descartó por una errata en E (ver descartes). |
| Astrometría | TV-12 (nutación y oblicuidad), TV-21 (lugar aparente de una estrella) | PUBLICADA | Meeus solo a través de fuente secundaria: hace falta la edición impresa o un examen. |
| Astrometría | TV-13 (precesión), TV-14 (refracción), TV-17 (ángulos aparentes) | ORACULO | Caso oficial. La cadena IAU 1976/1980 sí es OFICIAL por SOFA, pero en otro motor (`earth_attitude`, ítem propio). |
| Validación parcial | TV-01 (Sol aparente), TV-22 (cobertura frente a una patente) | PARCIAL | TV-01: α discrepa 1,5E-5° del valor transcrito por la fuente secundaria (xfail). TV-22: la patente no es fuente oficial y el caso no es completo. |

### A-03 (15 pendientes)

| Ítems | Estado | Motivo |
|---|---|---|
| UP-11 (S.580), UP-12 (P.2145, 8 meses), UP-13 (diversidad no GSO), UP-14 (P.1511 ecs. 3-4), UP-15 (gases: ángulo negativo y reciprocidad), UP-16 (P.835 estacional), UP-17 (exceso de camino), UP-18 (vapor, método 2), UP-19 (XPD escalado), UP-20 (XPD estadística conjunta), UP-21 (Nwet desde t y H), UP-23 (lluvia, ecs. 24-26), UP-24 (S.465-6), UP-27 (RR Ap. 8) | ORACULO | Las Recomendaciones y las hojas de validación de la UIT no traen ejemplo numérico para esos apartados. Se validan con identidades, continuidad, implementaciones de referencia en float y mutaciones. |
| UP-25 (P.1511 §3, ángulos de visión) | PARCIAL | El radio GSO se adoptó tras ajustar contra el resultado. |

## 5. Limitaciones técnicas conocidas

- **Alcance de modelos:**
  - orientación terrestre solo IAU 1976/1980/1982/1994; IAU 2000A y 2006/2000A no están implementados;
  - J2 secular y arrastre educativos en el inventario A-01/A-02; fuera del inventario (extensiones ORACULO 2026-12-10) existen SGP4 near-Earth y deep-space completos validados contra la implementación de referencia, pila de fuerzas con J2 vectorial/arrastre exponencial/SRP canónico/tercer cuerpo puntual (posiciones como datos) y RK4 general. Sin efemérides de alta fidelidad de Sol/Luna ni propagación operacional tipo SGP4/TLE en el inventario certificado;
  - propulsión limitada a lo inventariado (tobera ideal, Tsiolkovsky, etapas y cámara de combustión con datos dados).
- **Fallo cerrado deliberado** (devuelve UNSUPPORTED o INVALID en vez de un valor dudoso):
  - lóbulo principal de S.465;
  - Apéndice 8 con Gmax ≤ 9,3 dB y en el solape φb ≤ φ < φr;
  - acimut de lanzamiento con órbitas retrógradas o ecuatoriales, o con i < |φ|;
  - fechas fuera de la tabla de segundos intercalares (válida hasta 2028);
  - transición de Barrowman con datos incompletos.
- **Precisión:**
  - el camino principal usa `Decimal` con precisión 50;
  - algunos segundos caminos y oráculos van en `float`: Simpson, Newton en la hipérbola, `itur` 0.4.0 para P.835, vectores. Las comparaciones con ellos llevan tolerancias amplias documentadas en cada test.
- **Mapas UIT:**
  - las recomendaciones que usan mapas digitales (P.837, P.839, P.836, P.840, P.453, P.1511, P.2145…) necesitan una caché local (`ACADEMIC_CORE_ITU_MAPS` o `<user_data_dir>/itu_maps`);
  - sin mapas, esos tests **se saltan como NO VERIFICADO**. Solo se descargan con `ACADEMIC_CORE_ITU_MAPS_DOWNLOAD=1`;
  - en la ejecución local citada en §1 los mapas estaban en caché, en la CI probablemente no. Un verde de CI no prueba esos casos.
- **Discrepancias oficiales:** 158 xfail estrictos. Son casos oficiales en los que el motor no coincide con la cifra impresa, casi siempre por redondeo intermedio o erratas de la fuente. Cada uno lleva su diagnóstico. Si alguno empezara a pasar, la suite fallaría (strict).
- **Tolerancia:** una unidad del último dígito impreso. Coincidir con 3-4 cifras no prueba que todas las cifras del motor sean exactas.

## 6. Qué no está demostrado

- Que el motor sea correcto en general. Cada coincidencia valida solo ese ejercicio con esos datos (reglas 1-2).
- Que el inventario de A-01/A-02/A-03 sea exhaustivo para un temario aeroespacial. Es el alcance que hemos definido.
- A-04 a A-07: desde 2026-12-10 tienen inventario y puerta propios (64 ítems: 44 OFICIAL, 1 PUBLICADA, 6 ORACULO, 6 PARCIAL, 1 HUECO, 6 NA; validación oficial en 2026-12-10: York CSE3213 (ALOHA PH-12 y Shannon PH-02), Univ. Trento (Friis RU-04 y ruido de cascada RU-01b), Toronto/Sklar y UPM (presupuesto por G/T, EN-05b; ganancia por diámetro, EN-03; densidad de ruido, RU-01); DG-02/DG-05 NA de arquitectura como AT-08/TV-10 en A-01), pero la puerta sigue en NO CERTIFICADO (14 pendientes), así que tampoco se puede afirmar su cobertura. El criterio NPTEL (opción múltiple, ≤ 5 %) valida la opción, no los decimales.
- Los ítems ORACULO: los oráculos son independientes de la implementación en lo posible, pero no sustituyen a una solución oficial.

## 7. Cómo reproducir

```bash
PYTHONPATH=src python3 tools/aero_cert_gate.py
PYTHONPATH=src python3 tools/aero_cert_gate_a04_a07.py
```

```bash
PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider tests/ -k "aero or orbital"
```

```bash
PYTHONPATH=src ACADEMIC_CORE_ITU_MAPS=/ruta/a/cache python3 -m pytest -q tests/test_aero_propagacion_lluvia_mapas.py
```

La puerta sale con 1 mientras haya pendientes. La suite completa tarda horas en local, sobre todo por los mapas UIT y los tests marcados `slow`.

## 8. Evidencia de ejecución en esta integración

- **Sesión 2026-12-10 (esta actualización):** suites dirigidas por capa en verde (Marcum/ACM/FSOC, orbital avanzado, SGP4 vs python-sgp4, equilibrio vs scipy, FEM/Fatiga, MoC planar+axisimétrico+streamlines, NOAA) y ambas puertas regeneradas (51 y 14 pendientes, salidas con código 1). La suite completa `-k "aero or orbital"` **no** se re-ejecutó en esta sesión; la corrida histórica de 2026-12-08 (4105 pasan, 158 xfail) queda como registro de su fecha.
- **Local, los 8 ficheros afectados por esos commits:** 181 pasan y 2 xfail.
- **CI de GitHub:** se ejecuta en el PR de integración a `main`. Su resultado consta en el PR, no en este documento.


## 10. Ampliación de motor (2026-12-10, sin certificar)

Construido tras la caza de fuentes (commit de esta sesión, **ORACULO** en todas las
piezas: validadas con oráculos float/scipy independientes, sin caso oficial; la puerta
A-04…A-07 sigue en 14 pendientes y ninguna pieza nueva entra en el inventario):

- **Enlace/capa física** (`satcom/link_problems.py`): Q de Marcum y outage Rice;
  DOP/covarianza GNSS (GDOP/PDOP/HDOP/VDOP/TDOP); ACM con la tabla DVB-S2X de
  ETSI TR 102 376-2 Tabla 1 embebida como datos citados (39 MODCODs, selección con
  margen e histéresis, caudal); TWTA de Saleh con memoria de envolvente de primer
  orden (modelo declarado); presupuesto FSOC (Friis óptico, puntería gaussiana,
  fotones/bit, scintilación Rytov); ancho de banda de coherencia y prefijo cíclico OFDM.
- **Órbita/vuelo** (`orbital/advanced_orbit.py`, fachada; implementación en los módulos por tema de la capa 255): pila de fuerzas componible (J2
  vectorial, arrastre exponencial con abultamiento subsolar simplificado, SRP canónico,
  tercer cuerpo puntual con posición dada) + RK4 general; bajo empuje (Edelbaum y
  espiral tangencial numérica); Clohessy-Wiltshire y rendezvous impulsivo;
  probabilidad de colisión 2D en el plano de encuentro; determinación orbital batch
  desde rangos (dos cuerpos); constelaciones de Walker con cobertura muestreada;
  TLE completo por columnas + **secular-lite** (sin cortoperiódicos, sin resonancia,
  sin arrastre SGP4: Bstar parseado, no aplicado); actitud por cuaterniones, campo
  dipolar y rueda de reacción; EPS/térmica básica; decaimiento circular numérico.

**Huecos que quedan (declarados, no disfrazados):** SGP4 completo (cortoperiódicos y
resonancias), determinación orbital con medidas de ángulos/Doppler y estaciones en
rotación, LVDT elíptico (Tschauner-Hempel), probabilidad de colisión con propagación
de la covarianza temporal, métodos de características para tobera Rao, equilibrio
químico tipo CEA (exige las tablas LOX/RP-1 no embebidas), efeméride de flujo solar,
y todo el capítulo de estructuras. Tests: `tests/test_aero_avanzado_enlace.py` y
`tests/test_aero_avanzado_orbita.py`.
### Ruido de cielo por la atmósfera (2026-12-24, sin certificar)

- `satcom/sky_noise.py`: ecs. (69) y (70) de P.618-14 § 3. Fuera del inventario de las puertas.
- Evidencia: la ec. (69) reescrita en coma flotante y sus límites (0 dB → 2,7 K; mucha atenuación → T_mr). Sin caso oficial resuelto.
- No incluye el Sol, la Luna, la galaxia, el suelo que ve la antena ni el efecto en Tsys.
- `application/aero_propagation.py` lo junta con lluvia (P.618/P.838/P.839) y gases (P.676) para «Balance de enlace».

### Ampliación 2 (2026-12-10, también sin certificar)

- **SGP4 near-Earth completo** (`orbital/sgp4.py`): traducción Decimal del algoritmo
  de Vallado (WGS-72/84; init con arrastre Lyddane, seculares y cortoperiódicos
  J2/J3/J4) validada contra la implementación de referencia `python-sgp4` a
  <5·10⁻⁶ km en 30 días.
- **LVDT elíptico numérico** (gradiente de gravedad en LVLH + variante exacta) y
  **OD multimedida** (rango, rango-rate, az/el con estaciones rotantes GMST).
- **Pc con covarianza propagada** por STM hasta el encuentro.
- **Equilibrio químico general** (`orbital/equilibrium.py`): núcleo tipo CEA con los
  datos NASA-7 como entrada (sin tablas embebidas; minimización de Gibbs TP con
  continuación y temperatura adiabática por bisección).
- **Estructuras básicas** (Euler, frecuencia de viga en voladizo, pared delgada,
  von Mises) y **Prandtl-Meyer** con inversión por Newton.
- Hallazgo de la validación cruzada: el STM CW inicial tenía mal Φrv[1][1]
  (sinθ/n en vez de (4sinθ−3θ)/n); lo cazó el LVDT numérico, independiente.
  Corregido y revalidado contra RK4 de las ecuaciones CW.

**Huecos que quedan tras la ampliación 2:** contorno
de tobera Rao por características, efeméride de flujo solar (exige datos medidos),
estructuras más allá de los modelos básicos, y cualquier validación oficial de todo
lo nuevo (sigue ORACULO). Tests: `tests/test_aero_sgp4.py`,
`tests/test_aero_avanzado2_orbita.py`, `tests/test_aero_equilibrio.py`.

### Ampliación 3 (2026-12-10, también sin certificar)

- **SGP4 deep-space completo**: traducción de `_dscom/_dpper/_dsinit/_dspace`
  (seculares lunisolares, resonancias 12h/24h Euler-Maclaurin y periódicos largos
  Lyddane). Validado contra `python-sgp4` en GEO (irez=1), Molniya (irez=2) y GPS
  (irez=0): <2,5 m en 30 días en los tres regímenes. La validación cazó y corrigió
  tres errores de transcripción (un factor (1+cos i) en f330, un signo en f522 y
  una multiplicación por suma en xnddt de irez=2), cada uno aislado comparando
  coeficientes con el oráculo Python puro de la referencia.
- **Estructuras**: placa simplemente apoyada, fórmula secante, margen de seguridad,
  σ combinada axial+flector, pandeo externo (von Mises) y diagrama de Goodman.

**Huecos que quedan:** contorno Rao por características, efeméride de flujo solar,
estructuras avanzadas (FEM, uniones, fatiga espectral), y validación oficial de
todo lo construido desde la ampliación 1 (sigue ORACULO; puertas sin cambios).

### Ampliación 4 (2026-12-10, también sin certificar)

- **Contorno bell de tobera** (`orbital/nozzle_contour.py`): aproximación
  Huzel-Rao declarada (arco de garganta 0.5·rt + cono + Hermite cúbica de retorno
  a axial, longitud bell = 0.8 × cono equivalente) con Mach isentrópico de Newton
  desde la relación área-Mach exacta. El MoC completo con reflexiones sigue como
  hueco declarado: la aproximación no resuelve la red de características.
- **FEM de barra axial 1D** (ensamblaje y resolución Decimal), **pandeo de placa**
  y **precarga de tornillo** T = K·d·F.

**Huecos que quedan:** MoC completo de tobera, efeméride de flujo solar,
FEM 2D/3D y uniones, fatiga espectral, y validación oficial (ORACULO; puertas sin cambios).

### Ampliación 6 (2026-12-10, también sin certificar)

- **Fatiga espectral**: puntos de inflexión, conteo rainflow de 3 puntos (ciclos
  interiores completos y residuales en mitades) y Miner directo desde la serie.
  Verificado con casos derivados a mano (ciclo interior anidado, senoidal,
  monótona) e invariante de recorrido total.
- **FEM de viga** de Euler-Bernoulli (cargas nodales; sin distribuida, declarado)
  verificado contra voladizo y biapoyada analíticos PL³/3EI y PL³/48EI.
- **FEM 2D CST** de tensiones planas verificado con patch test de tensión uniforme
  (σx exacta en ambos elementos, contracción de Poisson exacta).
- **Viga con carga distribuida** uniforme (vector de cargas consistente de Hermite):
  voladizo y biapoyada reproducen wL⁴/8EI y 5wL⁴/384EI exactos en nodos.
- **FEM Q4 bilineal** (Gauss 2×2) con patch test superado, y **conducción térmica
  1D** estacionaria con fuentes nodales, Dirichlet y convección (Robin), contra
  perfil lineal y resistencias térmicas en serie.

### Ampliación 7 (2026-12-10, también sin certificar)

- **FEM 3D hexaédrico** trilineal (Gauss 2×2×2) con patch test de tracción uniforme.
- **Térmico transitorio 1D** (Euler hacia atrás, masa consistente) contra la serie
  de Fourier de la barra con extremos fijos.
- **Tornillos a tracción excéntrica** y tensión de contacto (bearing).
- **Placa de Mindlin Q4** (flexión 2×2, cortante reducido) contra Navier (biapoyada
  uniforme) y contra Timoshenko (tira en voladizo).

### Ampliación 8 (2026-12-10): los dos huecos cerrados con fuentes fiables

Buscadas y verificadas en internet (2026-12-10), con fuentes primarias:

- **MoC planar completo** (`orbital/moc_nozzle.py`): procedimiento de Rao tal como
  lo sistematiza la tesis UPC «Study of minimum length supersonic nozzle design
  using the Method of Characteristics» (§2.3.3 invariantes/ec. 2.22 y §3.1.1
  zonas kernel/transición/rectificación, UPC Commons, acceso abierto) y el
  flujo clásico de procesos unitarios (abadico centrado en garganta → puntos en
  el eje → interiores → pared por C+ con K− = νe). Validado: salida exacta en
  Mach y θ=0 por construcción; ratio de alturas a <3,5 % de la relación
  isentrópica A/A* (Me=2,4/3,0); longitud decreciente con N como reporta la
  tesis. Queda fuera, declarado: la variante axisimétrica con términos fuente
  (∇· vía r finito, ec. 2.20–2.21 de la misma fuente) — la red actual es planar.
- **Efeméride solar desde datos medidos NOAA** (`satcom/link_problems.py`):
  parser del producto oficial DSD del SWPC (services.swpc.noaa.gov, formato
  documentado en la propia cabecera del fichero), conversión F10.7 (sfu) →
  densidad de flujo, Tb por RJ de disco uniforme (inversa exacta de la
  primitiva existente) y cadena a ΔT de antena. No se embebe ninguna serie:
  el motor consume el fichero diario oficial.

**Huecos que quedan:** MoC axisimétrico con términos fuente, FEM 3D avanzado y
uniones detalladas, y la validación oficial de todo lo construido (ORACULO;
puertas sin cambios: 14 y 51 pendientes).

### Ampliación 9 (2026-12-10): MoC axisimétrico

- Red axiimétrica por procesos unitarios con la integral del término fuente
  sinμ·sinθ/r (ec. 2.20–2.21 UPC) por punto medio e iteración de punto fijo
  amortiguada con semilla planar; bucle exterior secante sobre el ángulo del
  abanico que impone el Mach de salida exacto. Sin fuente reproduce la red
  planar a 7·10⁻¹³ (misma implementación, dos procesos). Longitud menor que la
  planar de igual diseño, como debe ser. Limitación declarada: sin líneas de
  corriente no se impone la conservación de masa, y (h/rt)² difiere de A/A*
  ~20 % (la tesis reporta déficit análogo en su red planar: 4,88 frente a 5,83).

**Huecos que quedan:** líneas de corriente con conservación de masa en la red
MoC, FEM 3D avanzado y uniones detalladas, validación oficial (ORACULO).

### Ampliación 10 (2026-12-10): líneas de corriente y conservación de masa en la red MoC

- Trazado de streamlines por el campo (θ,M) de las redes MoC planar y
  axisimétrica (campo ponderado por los 4 puntos más cercanos, paso fijo),
  diagnóstico de flujo másico por tubo garganta→salida y pared corregida como
  streamline del hombro. Planar: ratio medio 0,85 (cierre al 10–15 % con el
  campo discreto); axisimétrica: 0,75, consistente con el déficit de área
  conocido. El trazado diagnostica la inconsistencia sin streamlines en la
  construcción de la red; imponerla exigiría reconstruir la red con la
  conservación como condición de cierre (limitación declarada).

### Ampliación 11 (2026-12-11): cierre integral de masa en la red MoC axisimétrica

- Diagnóstico previo en float (validado contra la red Decimal a 9 dígitos): el déficit de área de la red sin cerrar crece al refinar (n=12/24/36: (h/rt)²/A* = 0,782/0,719/0,691), luego es estructural (abanico puntual en el hombro), no de discretización. Imponer solo la pared como streamline del hombro converge a un punto fijo con la altura aún baja (masa media 0,79), porque el campo interior no depende de la pared en esta topología.
- Solver nuevo 'moc_axisymmetric_nozzle_conserved' (float, ORACULO, en Decimal a la salida): bucle exterior por secante sobre λ, factor que escala el término fuente sinμ·sinθ/r, calibrado para imponer la altura isentrópica √(A/A*)·rt junto con el Mach de salida. λ observado: 0,85 (Me=1,8), 0,80 (Me=2,4), 0,67 (Me=3); longitudes siempre menores que la planar (5,37<7,82 a Me=2,4). La streamline del hombro trazada cierra al −3,7 % (Me=2,4) y la masa media por tubo es 0,94: cierre integral exacto, no local — limitación declarada en el resultado (λ y diagnóstico incluidos). A Me=3 la media por tubo medida es 0,66 (el trazador de campo cercano degrada a Me alto).
- La red Decimal sin cerrar queda intacta como contraste (λ=1); las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 12 (2026-12-11): pórtico espacial 3D y grupo soldado

- 'fem_frame3d_analysis': viga Euler-Bernoulli 3D (axil, torsión de Saint-Venant y flexión en dos planos) con transformación por ejes locales y dirección de referencia (fallback Y→Z documentado). Validación contra las soluciones analíticas de voladizo: PL³/3EI en ambos planos con Iy≠Iz (detecta intercambios de eje), PL²/2EI en giros con signo, TL/GJ, PL/EA, elemento inclinado en Y, dos elementos ensamblados y equilibrio de reacciones; todo a la precisión Decimal. Sin cargas distribuidas ni alabeo (declarado).
- 'weld_rectangular_group': cordones en ángulo en rectángulo cerrado por el método del área de garganta (cortante directo + torsor en el plano; J por los 4 segmentos). Validado contra integración numérica independiente del perímetro (J a 3e-8 relativo, resultante en esquina coincidente). Sin flexión fuera del plano (declarado).
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO). La red sin cerrar y el resto de capas quedan intactos.

### Ampliación 13 (2026-12-11): tetraedros 3D y propagación de grietas (Paris)

- 'fem_tetrahedra_3d': tetraedro lineal de deformación constante (1 punto de Gauss exacto, gradientes por inversa de la matriz nodal; un error de transposición aquí se detectó y corrigió con el patch test antes de darlo por válido). Patch test de tracción uniforme sobre cubo de Kuhn: σx exacto en los 6 elementos, resto ~0 y desplazamientos de Poisson exactos. Voladizo mallado 8×2×2: punta al 36 % de la solución de viga — locking tet4 declarado, fijado como cota en los tests.
- 'fatigue_paris_life' + 'critical_crack_length_m': ley de Paris con Y constante en unidades MPa/MPa√m (coherentes con Miner/Basquin), integración analítica validada contra Simpson numérico independiente (relativo <1e-6 en m=3,2 y en la rama logarítmica m=2), umbral ΔKth con parada en cycles=0, y ac desde Kc. Sin Y(a) ni retardación (declarado).
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 14 (2026-12-11): hexaedro cuadrático hex20

- 'fem_hex20_3d': serendípity de 20 nodos con Gauss 3×3×3, en float con entrada/salida Decimal (el Decimal puro ×27 Gauss ×60 GDL sería prohibitivo en tests; precedente: el trazado del MoC conservado). Derivadas de forma validadas por diferencias finitas en desarrollo; detJ ≤ 0 se rechaza (elemento invertido).
- Patch test de tracción uniforme en un elemento exacto (cargas consistentes por integración Gauss de cara reimplementada en el test). Voladizo de 4 elementos: punta al 96,5 % de la solución de viga (frente al 36 % del tet4: sin locking apreciable en flexión), fijado como cota 0,9–1,05 en tests.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 15 (2026-12-11): unión atornillada pretensada

- 'preloaded_bolted_joint': precarga (directa o por par vía 'bolt_preload') + reparto rígido por axil/momento de vuelco + reparto de rigideces Φ (tornillo +Φ·F_ext, apriete −(1−Φ)·F_ext), separación cuando el apriete se anula y utilización frente a carga de prueba. Validado contra aritmética cerrada (Φ=0,25: axil, flexión ±2000 N, separación a M=4000 N·m, ruta par→precarga 200 N·m→50 kN). Sin efecto palanca (prying) — declarado.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 16 (2026-12-11): validación oficial GATE 2026 (ronda 8)

- Descargados del portal oficial gate2026.iitg.ac.in los papers EC/AE 2026 y sus claves (SHA256 en `AEROSPACE_VALIDACION_OFICIAL_GATE2026.md`); 7 casos corridos por el motor en `tests/test_aero_validacion_oficial_gate2026.py`.
- Promociones: PH-01b (BER QPSK con Eb/N0 en dB, EC Q44) y PH-03b (fallo de decodificador Hamming, EC Q63) como ítems OFICIAL nuevos; evidencia adicional en PH-02, AS-01, AS-11b, AM-12 y AM-13c. A-04…A-07: 64 ítems, 44 OFICIAL, 14 pendientes.
- Entradas de motor nuevas para producir lo preguntado sin derivar en el test: `block_decoder_failure_probability` y `shannon_capacity_bps_from_dbm` (satcom), `ideal_rocket_from_characteristic_velocity` (rocket) y `aceleracion_neta_despegue_gasto_constante` (problems).
- La inversa de Shannon (PH-02c) sigue sin caso oficial: Q55 valida la directa. Puertas: 14 y 51 pendientes, NO CERTIFICADO.

### Ampliación 17 (2026-12-11): validación oficial GATE 2025 (ronda 9)

- Papers y claves EC/AE 2025 del portal oficial (IIT Roorkee) descargados con SHA256 (`AEROSPACE_VALIDACION_OFICIAL_GATE2025.md`); 3 casos nuevos corridos por el motor: dmin de código (EC Q33), elipse por dos radios (AE Q53) e inyectores (AE Q63).
- AE Q32 (etapas idénticas) no incorporado con motivo: la entrada del motor necesita Δv/ε que el enunciado no da (producir la cantidad exigiría derivar en el test).
- Entradas nuevas: `minimum_distance_from_generator_matrix` (satcom), `injector_thrust` (rocket) y `orbita_desde_dos_radios` (problems). Sin cambios de inventario ni de conteos (64 ítems, 14 pendientes; NO CERTIFICADO).

### Ampliación 18 (2026-12-11): grupo soldado con flexión fuera del plano

- 'weld_rectangular_group_bending': axil + Mx/My fuera del plano por primeros principios (σ lineal en la garganta desde ∫y²ds/∫x²ds de los 4 cordones), complementando al grupo cortante/torsor de la capa 12. Validado contra integración numérica independiente del perímetro (área, Ix, Iy y tensiones de esquina a <1e-6). Sin cortante en el plano combinado (declarado; se compone con la capa 12).
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 19 (2026-12-11): tetraedro cuadrático tet10

- 'fem_tet10_3d': 10 nodos (4 vértices + 6 aristas, orden documentado), baricéntricas, Gauss de 4 puntos exacta grado 3, float con entrada/salida Decimal. Derivadas de forma validadas por diferencias finitas independientes en desarrollo.
- Patch test de tracción uniforme en un elemento (cargas consistentes derivadas a mano desde ∇L del tetraedro unidad): σx exacto a 5e-8, resto ~0. Voladizo Kuhn 4×1×1 con puntos medios compartidos: punta al 95,6 % de la solución de viga (tet4 lineal: 36 %); fijado como cota 0,88–1,02 en tests.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 20 (2026-12-11): validación oficial GATE 2024 (ronda 10)

- Papers y claves finales EC/AE 2024 del portal oficial (IISc Bengaluru) vía su API de medios, con SHA256 en `AEROSPACE_VALIDACION_OFICIAL_GATE2024.md`; 2 casos nuevos corridos por el motor (AE Q57 gasto másico, AE Q60 cociente de velocidades en ápsides lunares).
- Entradas nuevas: `mass_flow_from_thrust_and_specific_impulse` (rocket) y `razon_velocidades_apsides` (problems), para producir lo preguntado sin derivar μ ni ṁ en el test. AE Q26 descartado con motivo (definicional salvo la opción falsa cuantitativa).
- Sin cambios de inventario ni de conteos (64 ítems, 44 OFICIAL, 14 pendientes; NO CERTIFICADO).

### Ampliación 21 (2026-12-11): validación oficial GATE 2023 (ronda 11)

- Papers y claves EC/AE 2023 oficiales (archivo en el portal GATE 2026 de IITG) con SHA256 en `AEROSPACE_VALIDACION_OFICIAL_GATE2023.md`; barrido completo: EC sin casos aprovechables; AE con un caso incorporado (Q63, altitud circular desde periodo) y tres descartados con motivo (Q35 ramjet sin ítem/motor, Q38 exigiría derivar en el test, Q65 estequiometría sin familia).
- Entrada nueva `altitud_orbita_circular_desde_periodo` (problems): μ = G·M dentro del motor, para no derivar la constante en el test.
- Sin cambios de inventario ni de conteos (64 ítems, 44 OFICIAL, 14 pendientes; NO CERTIFICADO).

### Ampliación 22 (2026-12-11): validación oficial GATE 2022 (ronda 12)

- Archivo oficial 2022 en el portal GATE 2026 (papers `doc/download/2022/`, claves `doc/download/Answer_keys2022/`), SHA256 en `AEROSPACE_VALIDACION_OFICIAL_GATE2022.md`. Caso incorporado: EC Q62 (P(decodificación correcta) Hamming = 0,8503, clave 0,84–0,86) con la entrada nueva `block_decoder_success_probability`.
- Descartados con motivo: EC Q29/Q61/Q63 y AE Q46/Q60 (conceptuales, argmax en el test, detector ML ausente o inversa sin entrada). Sin cambios de inventario (64 ítems, 44 OFICIAL, 14 pendientes; NO CERTIFICADO).

### Ampliación 23 (2026-12-11): cercha espacial, palanca y pandeo de cilindro

- 'fem_truss3d_analysis': barras de dos fuerzas en 3D (EA/L rotada, solo traslaciones), validada contra PL/EA guiada y dos barras simétricas (estática + compatibilidad, N = −P/√2); mecanismo singular → ControlError por matriz singular, fijado en tests.
- 'bolted_joint_prying': efecto palanca simplificado de placa rígida (factor (a+b)/a en tracción desde el equilibrio ΣF/ΣM de la semibrida, contacto en el borde); sin flexibilidad de brida ni precarga (declarado). Validado contra la estática cerrada y los límites b=0 / a→∞.
- 'axial_shell_buckling_stress_pa': σ_cr clásico de Donnell con ν y knockdown como datos; validado contra la fórmula exacta y la aproximación 0,605·E·t/R.
- Ronda 14 de búsqueda (negativa): GATE 2021/2019 escaneados sin OCR disponible; 2018 sin patrón resoluble. Detalle en el registro de búsqueda.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 24 (2026-12-11): Paris con factor geométrico Y(a) variable

- 'fatigue_paris_life_variable_y': Y(a) polinómico como datos (coeficientes ascendentes), integración Simpson Decimal en ln a (400 paneles por defecto); el umbral ΔKth se evalúa solo en ai (declarado). Validado contra Simpson float independiente en el test (<1e-5) y contra la forma analítica de Y constante (recupera 'fatigue_paris_life' salvo error de cuadratura).
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 25 (2026-12-11): FEM axisimétrico (r, z) de sólidos de revolución

- 'fem_axisymmetric_rz': Q4 en el semiplano (r,z) con εθ = u_r/r y peso 2π·r (Gauss 2×2), Decimal como el resto del FEM; radios > 0 exigidos (sin nodos en el eje, declarado). Validado contra la solución exacta de Lamé de cilindro grueso a presión interior (σr/σθ en todo el espesor a <0,2 %, σz≈0): un primer humo con u_r fijado en un nodo destruía el campo —en axisimétrico el único modo rígido es u_z— y quedó fijado como lección en el test.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 26 (2026-12-11): pandeo FEM, Walker, Y de grieta centrada y ramjet

- 'fem_beam_buckling_load_n': autovalor mínimo K·φ = λ·Kg·φ por iteración inversa en float (dos arranques: uno simétrico queda ortogonal al fundamental con 1 elemento —12EI/L² exacto tras la corrección— y 8 elementos dejan el cociente sobre Euler en 1,00003; voladizo a 2×10⁻⁶ de π²EI/(4L²)).
- 'fatigue_walker_life': Walker con R y γ como datos (γ=1 → Paris, γ=0 → ΔK/(1−R) verificados por identidad), validado contra Simpson independiente (~1e-15). 'geometry_factor_center_crack_finite_width': Y = √(sec(πa/W)) clásica declarada.
- 'ramjet_specific_impulse_from_efficiency': incorpora el caso descartado GATE 2023 Q35 (4800 s, clave 4800–4900) ahora con entrada de motor; sin ítem nuevo.
- Evaluado y **no** construido, con motivo: conservación local del MoC (el intento de pared impuesta de la capa 11 ya probó el punto fijo falso; el acoplamiento completo queda como hueco de investigación), efemérides embebidas e IAU 2000A/2006 (sin coeficientes fiables en el entorno: las posiciones ya son computables desde elementos como dato), palanca con brida flexible (solo placa rígida, capa 23) y cierre de grieta de Elber (funciones empíricas no reproducibles de memoria con garantía).
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 27 (2026-12-11): caza de fallos — regresión permanente sin hallazgos de motor

- Checks independientes ejecutados sobre los motores: pórtico 3D en dirección arbitraria (1,2,2) contra la solución descompuesta en ejes locales (exacta), cercha aleatoria indeterminada contra ensamblaje float independiente en el test (diferencias ~1e-20 m), round-trip estado→elementos orbitales (a y e recuperados a 1e-9), inversa BER QPSK (8,4 dB recuperados), y déficit del MoC planar a Me=3 medido en −2,1 % en altura (0,979·A/A*; la tesis UPC reporta 0,837 con su discretización: este solver planar queda acotado >0,96 en tests).
- Los dos «fallos» iniciales de la caza eran del propio script (campo inexistente y métrica relativa sobre un GDL casi nulo, y una cercha mecanismo mal planteada que el motor rechaza correctamente como singular): quedan como tests de regresión en 'test_aero_hunt_regression.py', no como cambios de motor. Se añaden además patch tests exactos de Q4/CST y voladizo de Mindlin al 99,2 % de la teoría de viga+cortante.
- Sin cambios de motor ni de inventario (64 ítems, 14 pendientes; NO CERTIFICADO).

### Ampliación 28 (2026-12-11): validación oficial GATE 2021 con OCR (ronda 15)

- Instalado RapidOCR y barridos los papers escaneados EC/AE 2021 completos (74 páginas): 4 casos incorporados con el motor (campo de antena pico EC Q55, propelente quemado AE Q8, velocidad circular AE Q25 e Isp de tobera AE Q44), con claves cruzadas (EC por OCR de su clave escaneada con contraste pico/eficaz; AE por texto).
- Entradas nuevas: `electric_field_amplitude_from_directive_gain` (antennas) y `propellant_mass_burned` (rocket). Sin cambios de inventario (64 ítems, 44 OFICIAL, 14 pendientes; NO CERTIFICADO).
- Lo evaluado sinenconstruir de la capa 26 sigue igual: MoC local, efemérides embebidas/IAU2000, palanca flexible y cierre de grieta (motivos allí).

### Ampliación 29 (2026-12-11): utilidades de enunciados GATE 2019 localizados (ronda 16)

- 'delta_v_from_burnout_mass' (rocket) y 'linear_codeword_from_examples' (satcom, álgebra GF(2) con base de ejemplos): consistencia interna verificada (Δv = Ve·ln(1,72); palabra 0010 → 1100001 por linealidad). **No son validación oficial**: las claves GATE 2019 no fueron accesibles desde el portal del organizador (DNS caído; archivo 2026 sin claves 2019).
- Ronda 16 de búsqueda negativa para certificación (detalle en el registro); sin cambios de inventario (64 ítems, 44 OFICIAL, 14 pendientes; NO CERTIFICADO).

### Ampliación 30 (2026-12-11): panel «Aeroespacial avanzado» en la UI

- Nuevo 'ui/aero_advanced.py' integrado en OrbitPanel tras el balance de enlace: selector de 42 solvers (MoC planar/axisimétrico/conservado/diagnóstico, enlace y capa física, fatiga/estructuras/uniones, propulsión y FEM de malla frame/cercha/tet4/tet10/hex20/axisimétrico/pandeo) con formularios declarativos por firma; conversión texto→Decimal/int/tuplas en la UI y cálculo siempre en el motor (sin fórmulas en la vista salvo presets de malla editables generados desde los ejemplos de regresión).
- Errores del motor visibles tal cual ('error: …', estado ERROR); resultado formateado desde el dataclass devuelto (campos con nombre, sin decimales inventados).
- Tests offscreen: MoC conservado (h/req), preset de pórtico (vy analítico), error visible, e integración en OrbitPanel con la cercha preset.
- Todo ORACULO como el motor que expone; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 31 (2026-12-11): una mini-pestaña por tipo de solver en la UI

- El panel «Aeroespacial avanzado» deja el selector único agrupado: ahora es un QTabWidget con una mini-pestaña por solver (48 registrados; se corrige el «42» de la capa 30), cada una con su formulario, botón y resultado independientes (sin pisarse entre tipos). La API de tests se conserva por delegación a la página actual (`select_solver`/`calculate`/`last_result`/`_fields`).
- Todo ORACULO como el motor expuesto; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 32 (2026-12-11): mini-pestañas por familia en el panel avanzado

- El QTabWidget pasa de una pestaña por solver (48) a **ocho mini-pestañas por familia** —MoC, Enlace y BER, Shannon, Antena y Sol, Fatiga, Estructuras y uniones, Propulsión, FEM (mallas)— con selector de solver dentro de cada grupo y páginas conservadas por solver (los resultados no se pisan entre tipos).
- Todo ORACULO como el motor expuesto; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 33 (2026-12-11): constantes de todos los planetas (registro en bodies)

- Registro `PLANETS`/`ALL_BODIES` en `orbital/bodies.py`: Sol, los 8 planetas y la Luna con masa, radio medio y ecuatorial, μ pinneado convencional y procedencia por cuerpo (valores nominales NASA/JPL e IAU redondeados como se guardan; la Tierra reutiliza las constantes del repo —mu/masa/radio medio idénticos a `EARTH`— más el radio ecuatorial WGS84). Lookup insensible a mayúsculas con alias sol/luna/tierra; Plutón excluido deliberadamente (planeta enano desde 2006).
- Validación: escapes superficiales ecuatoriales recomputados desde μ/R almacenados contra los valores conocidos de referencia (11,19 Earth, 59,5 Jupiter, 617,7 Sun… a <0,5 %) y velocidad circular terrestre 7,906 km/s. Son constantes de referencia para diseño/educación, no efemérides (las posiciones siguen viniendo de elementos como dato).
- Todo ORACULO como datos de referencia; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 34 (2026-12-11): ala finita y turbomaquinaria media

- 'finite_wing_lift_slope_per_rad' + 'finite_wing_lift_coefficient' (línea sustentadora simple, datos en grados convertidos dentro del motor): valida GATE 2025 AE Q56 (CL=0,4405, clave 0,43–0,45) — caso antes descartado por falta de entrada, ahora incorporado como evidencia adicional de AM-13/AS-01 familia aero (sin ítem nuevo).
- 'turbomachinery_euler_specific_work_j_kg' (w = U2Vθ2 − U1Vθ1, signo declarado) y 'turbomachinery_temperature_rise_k' (ΔT0 = w/cp): media-line Euler sin pérdidas ni mapas (declarado).
- Todo ORACULO salvo el caso GATE citado; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 35 (2026-12-11): plasticidad uniaxial de barra

- 'elastoplastic_bar_stress_history': return-mapping radial 1D con endurecimiento isótropo lineal (σy(κ)=σy0+H·κ) e historia de deformación total impuesta; oráculos analíticos en tests (perfectamente plástico con fluencia inversa en el ciclo, endurecimiento resuelto por compatibilidad). Sin endurecimiento cinemático ni ablandamiento (declarado). Spec en el grupo Estructuras de la UI.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 36 (2026-12-11): palanca con brida flexible (modelo de viga declarado)

- 'bolted_joint_prying_flexible': semibrida como viga de dos tramos (raíz→tornillo→borde) con muelle del tornillo k_b y rigidez rotacional de raíz k_θ como datos, contacto unilateral en el borde por conjunto activo. Límites verificados: raíz blanda + brida gruesa → factor rígido (a+b)/a y contacto activo (T = P + Q); raíz guiada → sin contacto y T = P. El spike previo en float mostró que sin rigidez rotacional en raíz no hay contacto (T = P): la rigidez de raíz es un dato del modelo, declarado en la firma. Sin precarga en este modelo (la pretensada de la capa 15 no incluye palanca) — declarado.
- Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 37 (2026-12-11): pestaña Órbita avanzada en la UI (SGP4 + propagadores)

- Nuevo grupo «Órbita avanzada» en el panel: SGP4 desde las dos líneas TLE (preset con el ejemplo ISS del propio repo, Δt = 3600 s por defecto), Edelbaum, espiral de bajo empuje, Clohessy-Wiltshire y rendezvous CW, constelación Walker y LVDT (Tschauner-Hempel numérico), todos con presets editables de los ejemplos de regresión del motor.
- Entrada nueva `sgp4_propagate_tle_lines` (advanced_orbit): parseo TLE + propagación SGP4 en una sola llamada de enunciado.
- OD por lotes queda fuera del panel (entradas matriciales de estaciones/medidas; el motor sigue accesible por API) — declarado.
- Todo ORACULO como el motor expuesto; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 38 (2026-12-11): plots en el panel avanzado (MoC, deformadas, SGP4)

- Widget de dibujo propio en las páginas con plotter: contorno MoC (pared + eje) en los cuatro solvers MoC, forma deformada de pórtico/cercha (indeformada atenuada + deformada amplificada al 25 % del span) y axisimétrico (contornos por elemento), y trayectoria inercial SGP4 (19 puntos en 90 min recalculados por el motor desde las líneas TLE de la página). Un fallo del plotter no invalida el cálculo (queda el texto del motor).
- Todo ORACULO como el motor expuesto; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 288 (2026-12-16): Oleada 0 — auditoría documental cruzada (sin código)

- Auditoría de coherencia de los docs canónicos: RECON ≤→ matriz sin diferencias en los 35 requisitos; conteos de certificación exactos (A-01…A-03: 151 ítems, 87 OFICIAL, 51 pendientes; A-04…A-07: 64 ítems, 44 OFICIAL, 14 pendientes); última ronda de búsqueda: la 40. Los bloques fechados (ESTADO §1/§3 de diciembre, síntesis del LAB a la capa 69) se conservan como históricos etiquetados. Única corrección: la síntesis de `COVERAGE_CATALOG.md` (fechada 2026-12-10 pero con el conteo de capas actualizado por bumps) queda reescrita a estado actual de la capa 288 sin conteo en palabra que derive. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 287 (2026-12-16): Oleada 0 — sincronización documental completa (sin código)

- Actualizadas a la realidad de las capas 263-286 las afirmaciones que habían quedado atrás en LAB/RECON: la fila de huecos y la tabla de excluidos ya no dicen que AP8/AE8 son datos externos no embebidos (embebidos con procedencia radbelt BSD-3 desde la 263, nodo exacto verificado) ni que el halo CR3BP está retirado sin cerrar (resuelto por continuación en la 266, con Richardson biomodo contrastado en la 276); la nota de AE-OPS-001 ya no llama PARCIAL a AE-SIM-001 (básico desde la 282); las celdas de evidencia de la cabecera del LAB reflejan las capas 283-286 (flota en Workbench, biblioteca NASA-7 y de materiales, US76 y perfil de viento, ToF/Δv corregido, DVB-S2, campaña de fading, rango formal GNSS, factibilidad DTN y telemetría ops-sim) y deja de decir «texturas/3D completo: no» en AE-UI-001 (completo en web desde la 281). La fila AE-PRO-002 de la reconciliación ya no duplica el paréntesis del modelo sinc. Sin cambio de código, estados ni conteos de la matriz (26/5/3/1); solo docs. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 286 (2026-12-16): SYS-001/003 flota en Workbench, SYS-004 nueve artefactos, LCH-002 perfil de viento, PRO-002 quemado integrado, NET-001 factibilidad, REP-001 telemetría ops

- **AE-SYS-001/003:** `mission_model_from_dict` (inversa validada de `mission_model_to_dict`) + `mission_fleet_rollup_from_dicts` y solver de panel `mission_fleet_ui` cableado en el Workbench (familia System). Oráculo: roundtrip dict->modelo->rollup idéntico y panel con la flota por defecto (1 misión, 100 kg de seca).
- **AE-SYS-004:** tres PDF más archivados (exámenes oficiales TU Delft AE1102 Ene-2011 QP+AK y Ene-2012 con respuestas, desde OCW) en `docs/labs/sources/tudelft-ae1102/`; total archivados en el registro: 9 (GATE x4 + MIT + ETSI + TU Delft x3). El resto de fuentes citadas sigue como hash + cita. **Actualización 2026-12-21:** PDF retirados del repositorio; queda hash + URL.
  > **Corrección 2026-12-16 (sin capa nueva):** el registro de procedencia regenerado cuenta **6** ficheros archivados en el repo (GATE 2026 ×4 + MIT + ETSI). Los 3 PDF de TU Delft AE1102 no están versionados (`*.pdf` en `.gitignore`, sin excepción para `tudelft-ae1102/`): siguen como sha256 + cita, y la afirmación anterior de «9 archivados» se conserva como histórica. `tests/test_aero_provenance_registry.py` verifica el registro contra el disco.
- **AE-LCH-002:** perfil de viento tabular por altitud (h, wx, wy) con interpolación lineal y saturación en extremos en el ascenso multietapa, `gravity_turn` y las entradas de enunciado (`wind_profile`). Oráculos: perfil constante == viento constante exacto (Decimal a Decimal); rampa suave difiere; perfil desordenado/vacío INVALID. Declarado: viento en contra fuerte puede cerrar INVALID (trayectoria bajo el suelo en pasos RK4) o INCONSISTENT (verificación de paso mitad en enunciado) — comportamiento fail-closed previo del integrador, no regresión (la suite de viento existente sigue verde).
- **AE-PRO-002:** el optimizador integra el quemado finito: con `thrust_n` calcula el Δv corregido por sinc iterado con masa secuencial (UNSUPPORTED si el giro en quemado llega a media vuelta), selecciona por Δv corregido y el propelente del ganador se calcula sobre el corregido (`best_corrected_dv_m_s`); Edelbaum corregido = su Δv (continuo dirigido). Oráculo: LEO→GEO con F=10 kN: Hohmann Δv 3770,7 -> corregido 3777,0 (pérdida 6,2 m/s), sin empuje todo None como antes.
- **AE-NET-001:** `dtn_guarantee_feasibility` verifica la condición necesaria y suficiente del modelo fluido (suma garantizada <= tasa en cada ventana) con déficit cuantificado por ventana; sin contactos no factible. Si Σg supera la capacidad, ninguna disciplina puede garantizar todo a la vez: el diagnóstico lo declara en vez de prometerlo.
- **AE-REP-001:** `mission_report_from_ops_simulation` ejecuta la ops-sim del motor con los parámetros dados y alimenta el informe completo con su telemetría (anexo de operaciones). Declarado: es telemetría simulada, no datos de vuelo; los datos reales siguen siendo externos y no se inventan.
- **AE-TEL-003 / AE-STR-002 / AE-OPT-001 (límites):** CCSDS 131.0-B no publica tabla numérica Es/N0 (curvas BER) y EN 301 790 es señalización RCS: sin tabla oficial extraíble no se inventan valores; las propiedades fuera de ambiente no están en la tabla MIT embebida; el fading suma el ancla baja punto a punto de la campaña MDPI (σR²=0,015 con Cn²=1e-15 frente al SI mínimo medido 0,02, factor <2) además del contraste de régimen. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 285 (2026-12-16): STR-002 biblioteca completa, THM-001 extrapolación tabular, TEL-003 DVB-S2, OPT-001 contraste de campaña, GNSS-001 rango formal

- **AE-STR-002:** la biblioteca embebida pasa de 5 a **28 materiales** de la misma tabla MIT 3.11 (extracción por palabras del PDF con columnas por x; filtro de consistencia isotropa G≈E/2(1+ν) al 35% y ν<0,5: excluidos CFRP (fila inconsistente E/G), corcho, elastómeros ν=0,5 y spruce anisótropo, declarado). Las 5 filas previas se reverifican exactas contra la extracción automática.
- **AE-THM-001:** las tablas h(T)/ε(T) aceptan modo de extrapolación a elegir por BC: `("table", pares, "clamp"|"linear"|"error")` (defecto clamp). Oraculo unitario: a 900 K la tabla (300,1)-(600,2) da factor 2,0 (clamp), 3,0 (linear, igual que la potencia 1) y UNSUPPORTED (error); T_ref fuera de rango sigue INVALID al parsear.
- **AE-TEL-003:** perfil ACM `dvb-s2-tr102376-1-v1.2.1` con la tabla de 16 MODCOD de ETSI TR 102 376-1 Table D.2 embebida (short FECFRAME, predistorsión dinámica, margen de implementación y degradaciones de [i.11]; eficiencia con overhead incluido, declarado) y PDF ETSI archivado en `docs/labs/sources/` (sha256 en validación). `acm_select_modcod`/`_with_hysteresis`/`acm_throughput_bps` aceptan tabla; `AcmProfile.modcods` pincha la tabla del perfil (None = DVB-S2X, compatible). Oraculo: a Es/N0=2 dB con margen 1 dB, DVB-S2 elige QPSK 2/5 (0,745 bit/simb) y DVB-S2X QPSK 9/20; throughput S2 a 10 Msps = 6,208 Mbit/s. **Actualización 2026-12-21:** PDF retirados del repositorio; queda hash + URL.
- **AE-OPT-001:** contraste con la campaña de campo de Liu et al. (MDPI Photonics 13(1):63): λ=1550 nm, L=865 m, C_n² medido en el periodo fuerte entre 2,021e-14 y 1,138e-13 m^-2/3 (media 4,026e-14, r0 impreso 3,848 cm, régimen débil a moderado). El motor da σR²=0,31 (débil) y 1,74 (moderado) en los extremos: mismo régimen que la campaña en la cota inferior y cruce a moderado en la superior. Declarado sin maquillar: no es un ajuste punto a punto del SI medido (las tablas de SI del trabajo son ajustes PDF sobre los mismos datos de irradiancia); es consistencia de régimen con datos de campaña.
- **AE-GNSS-001:** `strapdown_observability_rank` calcula el rango formal de la matriz apilada H·Phi(t_k,0) del error-state 15D (misma F discreta que el diagnóstico por covarianza), con columnas normalizadas y eliminación gaussiana; `observable` solo si rango=15. Sin excitación (giro 0, aceleración constante vertical): rango 11/15, nulidad 4 y la columna de guiñada exactamente 0 (la garantizaría por covarianza no puede prometerse ahí); rotando con (0,1; 0,2; 0,3) rad/s: rango 12/15. Así, sin excitación el filtro declara no observable en vez de converger en silencio. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 284 (2026-12-16): PRO-002 ToF/pérdidas, STR-002 materiales embebidos MIT, THM-001 coeficientes tabulares; GNC-001 ronda 40 sin fuente oficial

- **AE-PRO-002:** `trajectory_transfer_optimize` gana ToF por candidato (elipses de transferencia; Edelbaum solo con `thrust_n`, Δv/(F/m0) declarado), selección por cota `max_tof_s` (UNSUPPORTED si ninguno cumple) y pérdidas de quemado finito informadas con `thrust_n` (modelo sinc declarado de quemado en dirección fija con masa secuencial; Edelbaum 0). Entrada de enunciado `transferencia_optimizada`. Oráculos: LEO→GEO Δv 3770,7 m/s con ToF Hohmann 5,33 h (π√a³/μ exacto) y bielíptica 17,29 h; con cota de 10 h gana Hohmann y con 1 h UNSUPPORTED; con F=10 kN la pérdida Hohmann es 6,18 m/s > 0.
- **AE-STR-002:** biblioteca embebida en `materials.py` desde la tabla MIT 3.11 (`embedded_material`/`embedded_materials`): Al 7075-T6, aceros 4340/1020/304 y Ti-6Al-4V con E/ν/ρ/α/σY tal cual los imprime la fuente, PDF archivado en `docs/labs/sources/mit-3-11-props.pdf` (sha256 en validación, marcado en el registro). Oráculo: acero 4340 -> onda en barra 5188,7 m/s y ΔT hasta fluencia σY/(Eα)=421,8 K recomputados en test. **Actualización 2026-12-21:** PDF retirados del repositorio; queda hash + URL.
- **AE-THM-001:** los coeficientes laterales h(T)/ε(T) de la placa 2D (estacionario y transitorio) aceptan además de la ley de potencias una tabla (T, coef) con interpolación lineal normalizada en T_ref y saturación declarada en los extremos; T_ref fuera de la tabla, tabla de <2 nodos o T no creciente -> INVALID. De paso se corrige una doble aplicación previa del factor en la radiación lateral transitoria (los tests existentes siguen verdes). Oráculos: tabla constante ≡ coeficiente constante y tabla lineal ≡ potencia 1, en estacionario y transitorio, a 1e-8.
- **AE-GNC-001 (ronda 40):** sin fuente oficial accesible de un caso ADCS con solución (OCW TU Delft solo publica exámenes de AE1101/AE1102 ya usados; el índice Aerostudents devuelve 404 y Studeersnel son subidas de estudiantes sin AK oficial). Sigue pendiente de evidencia; el motor PD+MEKF Decimal no cambia. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 283 (2026-12-15): SYS-003/SYS-004/LCH-002/PRO-001 al máximo (flota+actitud, artefactos archivados, US76 en Max-Q/MC, biblioteca NASA-7 embebida)

- **AE-SYS-003:** `mission_fleet_rollup` (flota multi-misión: totales, márgenes mínimos, ready conjunto, incidencias prefijadas; vacía o no-`MissionModel` -> INVALID) y adaptador `attitude_inputs` en el rollup fino (valida el dimensionado con `reaction_wheel_sizing` y suma la potencia de rueda como dato; inercia 0 -> INVALID). Oráculo: flota de 2 misiones (secas 100+50=150 kg, margen Δv mínimo −200 m/s, ready=False) y adaptador que lleva la potencia total a exactamente 25 W.
- **AE-SYS-004:** los cuatro PDF oficiales GATE 2026 usados en las rondas 38/39 quedan archivados en `docs/labs/sources/gate-2026/` (EC/AE QP+AK, ~17,7 MB, excepción en `.gitignore`) y el registro de procedencia los marca `in_repo` con `archived` (ruta/bytes) tras escanear `docs/labs/sources/`; sus sha256 se citan en `AEROSPACE_VALIDACION_OFICIAL.md` y un test reverifica hash+bytes contra disco. El resto de fuentes externas sigue como hash + cita (declarado). **Actualización 2026-12-21:** PDF retirados del repositorio; queda hash + URL.
- **AE-LCH-002:** `launch_ascent_maxq` y su Monte Carlo aceptan `atmosphere_model="us76"` (densidad US76 embebida: `rocket.standard_atmosphere` hasta 86 km y `us76_upper` hasta 1000 km; en este modo ρ0 es factor de escala sobre 1,225 kg/m³, declarado); "exponential" sigue siendo el defecto bit a bit. Oráculos: sin arrastre, ambas atmósferas dan trayectoria idéntica exacta; con arrastre difieren (Max-Q 120258,8 Pa exponencial frente a 128779,1 Pa US76 en el caso de humo) y el MC con sigmas 0 reproduce el determinista US76; modelo inválido -> INVALID.
- **AE-PRO-001:** nueva biblioteca `thermo_species.py` con coeficientes NASA-7 verbatim de GRI-Mech 3.0 (vía Cantera `gri30.yaml`, BSD-3) para H2/H/O/O2/OH/H2O/CH4/CO/CO2/N2/NO en intervalos bajo/alto, en la convención del motor. Verificada sin el propio motor: Cp/R a 298,15 K (H2 3,468; O2 3,533; H2O 4,040; CO2 4,466), ΔHf°298 (H2O −241,8; CO2 −393,5 kJ/mol) y continuidad low/high a 1000 K. Nueva entrada de enunciado `camara_equilibrio_adiabatica` (reactantes en intervalo bajo, productos en alto, bisección en entalpía): H2/O2 estequiométrico desde 298,15 K y 1 bar -> 3076,94 K con residuo de balance de −3,7 J. Límite declarado: el conjunto con CH4 en productos agota el Newton de equilibrio y la entrada falla cerrada con UNSUPPORTED (test que lo fija); AS-14b (garganta desde el caudal) ya tenía entrada y sigue PARCIAL en certificación por falta de par oficial, igual que AS-15. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 282 (2026-12-15): Oleada 0 — eventos de ascenso en problemas de enunciado + cosimulación ops+actitud+enlace; AE-LCH-001 y AE-SIM-001 pasan a IMPLEMENTADO (básico); ronda 39 de búsqueda oficial sin promoción de certificación

- **Lanzamiento (AE-LCH-001):** nuevo `ascenso_varias_etapas_con_eventos` en `problems.py` (capa de enunciado): el mismo enunciado que `ascenso_varias_etapas` (incluido guiado por tangente lineal) devuelve el `GravityTurn` del integrador y la `AscentEventSequence` (igniciones, kick de pitch, burnouts, staging y final), con cruce fail-closed: si el Δv ideal total de los eventos no reproduce el del integrador a rel 1e-9, UNSUPPORTED. El bucle de parseo de etapas se factoriza en `_parse_ascent_stages` (mismo comportamiento, tests existentes verdes). Oráculo: en el caso de humo los eventos son ignition@0, pitch_kick@10 s, burnout+jettison+ignition2@122,038311 s, burnout+final@331,246844 s y el Δv ideal coincide exacto con el integrador (6094,605478281976 m/s en ambos).
- **Simulación (AE-SIM-001):** nuevo preset `ops_attitude_link_cosimulation` sobre `coupled_cosimulation` con sectores reales: ops (`mission_operations_simulation`), actitud (`pointing_loss_db` satcom: L=12·(θ/θ_3dB)² con el error de apuntamiento como dato exógeno declarado), enlace (margen = base − pérdida − penalización −10·log10(payload/nominal) por alimentar el transmisor desde la carga, declarado) y derate (térmico + déficit de margen bajo el requerido, relaciones como datos). Cableado en panel (`cosim_ops_att_link`) y exportaciones (orbital + shim). Oráculos: con error=θ_3dB/2 la pérdida es exactamente 3 dB, el margen 10−3=7 dB y la carga queda en la nominal (convergido); con base 4 dB la carga cae al suelo de 200 W y el margen publicado reproduce 4−3−(-10·log10(0,2))=-5,989700 a 1e-3; beamwidth 0 -> INVALID. Con esto los huecos literales de AE-LCH-001 y AE-SIM-001 quedan cerrados: ambos pasan a IMPLEMENTADO (básico) (matriz 26/5/3/1).
- **Búsqueda oficial (ronda 39, sin promoción):** escaneado el GATE AE 2026 oficial completo (39 páginas): solo Q41 (aceleración al despegue con gasto constante e Isp, un concepto) cuyo alcance ya es el ítem AM-13c OFICIAL, más preguntas básicas de órbita/túnel de viento ya cubiertas; DuckDuckGo lite funcionó (Bing sigue devolviendo spam de gate.io): para EN-20 (C/I compuesto con patrón S.465-6) solo aparecen el tutorial ITU-R de C/I, un tutorial NSMA y documentación de software S.465 —ningún par examen+clave oficial—; el archivo oficial ISRO/SAC de papeles antiguos no publica claves de respuestas (0 hits) y el papel Electronics 2020 muestreado (77 p.) no contiene ningún término satelital/de enlace; los subdominios GATE 2015–2020 no resuelven DNS y GATE 2025 sigue inalcanzable. AE-TEL-004 sigue PARCIAL (caso oficial compuesto: no). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 281 (2026-12-15): Oleada 0/Workbench — visor WebGL 3D verificado por píxeles; AE-UI-001 pasa a IMPLEMENTADO (básico)

- Nuevo visor `src/academic_core/ui/globe3d_demo.html` (three.js 0.160.0 fijado por importmap CDN): esfera con la landmask real Natural Earth 110 m ya empaquetada (capa 264, sin assets nuevos), traza ISS SGP4 del mismo motor/TLE que el widget 2D (19 puntos embebidos y regenerables, verificados contra el motor en `tests/test_aero_globe3d_web.py`), suavizado visual Catmull-Rom «centripetal» a 181 muestras (solo interpolación de dibujo, datos intactos), Sol direccional desde `sun_position` ECI real, controles OrbitControls con amortiguación (suave), `touch-action:none` y distancia responsive `fitDist()` según aspect (la esfera ya no se recorta en vertical ni en retrato). Verificación por píxeles en el Chromium del harness (WebGL real, no offscreen Qt): calibración UV con luz frontal temporal sobre 8 puntos lon/lat conocidos frente a los píxeles de la propia PNG —mejor combinación flipY=true/rotY=0 con error total 79 (suma |RGB|; tierra exacta [255,255,255], océano [4,37,81] frente a [0,24,56] por el emissiveMap) frente a >=1370 en las demás rotaciones— y captura de la vista Atlántica (lon −20º, lat 38º) con continentes y traza correctos. Con ello el hueco «texturas/3D completo: no» de AE-UI-001 queda cerrado en el visor web: AE-UI-001 pasa a IMPLEMENTADO (básico). Límites declarados, sin maquillar: three.js se carga desde CDN (requiere red; el visor Qt 3D de la capa 264 sigue siendo la vía sin red) y el render Qt offscreen sigue sin verificación por píxeles en esta máquina (la evidencia por píxeles es la del Chromium del harness sobre el mismo asset y la misma convencion UV). Puertas de certificación sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 280 (2026-12-15): Oleada 0 — ronda 38: escaneo completo del GATE EC 2026 oficial (sin código)

- Descargados del sitio oficial GATE 2026 (IIT Guwahati) el papel EC completo y su clave, y escaneados en busca de preguntas satelitales: solo Q44 (BER QPSK, ya ítem PH-01b OFICIAL con clave B) y Q21 (Friis básico, alcance ya cubierto por OFICIALES existentes; no es el presupuesto compuesto EN-05). El archivo GATE 2025 no fue alcanzable (TLS/conexión) y el sitio GATE 2027 (IIT Madras) ya existe con syllabus, pero sin papeles antes del examen de febrero de 2027. Veredicto: 0 promociones nuevas (ronda 38 en `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 279 (2026-12-15): Oleada 0/Workbench — tasas keplerianas de M y u (delegados exactos)

- Dos helpers puros nuevos en `aero_orbit_geometry` (módulo por tema) que cierran la matriz de tasas analíticas: `_mean_anomaly_rate_deg_s_kepler` (\u1e60=n constante kepleriana; delega en `_mean_motion_deg_s_kepler` sin duplicar la fórmula, declarado en su docstring) y `_argument_of_latitude_rate_deg_s_kepler` (u\u0307=\u03bd\u0307 en Kepler con \u03c9 constante; delega en `_true_anomaly_rate_deg_s_kepler`). El widget las muestra como «Tasa M Kepler» (junto al movimiento medio) y «Tasa u Kepler» (junto a la tasa \u03bd Kepler), y el *shim* las re-exporta con identidad verificada por test. Oráculos verificados: igualdad exacta con sus delegados en sintéticos, `None` en inválidos, y en ISS concordancia con las tasas por muestras a dif. relativa 3,4e-4 (M) y 5,0e-4 (u). AE-UI-001 sigue PARCIAL: verificación por píxeles del render pendiente (capa 265). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 278 (2026-12-15): Oleada 0/Workbench — matriz completa de conversiones desde la media (AE-UI-001)

- Siete helpers puros nuevos en `aero_orbit_geometry` (módulo por tema) que completan la matriz de conversiones desde la anomalía media: `_radius_from_mean_km`, `_altitude_from_mean_km`, `_radial_velocity_from_mean_km_s`, `_transverse_velocity_from_mean_km_s`, `_speed_from_mean_km_s`, `_flight_path_angle_from_mean_deg` (vía E(M) por Newton, `None` si no está definida) y `_time_between_true_anomalies_s` (directo entre \u03bd vía M(\u03bd), solo elíptico). El widget las muestra junto a las versiones desde E/\u03bd (solo con e\u22650,01) y el *shim* las re-exporta con identidad verificada por test. Oráculos verificados: cerrados en M=0/180 (radio perigeo/apogeo, altitud, vt=v=9,392122213768898 km/s, vr=\u03b3=0), identidades exactas frente a las versiones desde E en M=40/200/320 e ISS, dt entre verdaderas \u03c0/n y 20\u00b0/n cerrados exactos, `None` en inválidos. Con esto la matriz anomalía<->radio/altitud/velocidad queda cerrada en las tres anomalías (E, \u03bd, M) en ambos sentidos. AE-UI-001 sigue PARCIAL: texturas/3D completo no (verificación por p\u00edxeles pendiente, capa 265). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 277 (2026-12-15): Oleada 0/Workbench — solvers de halo en el panel (continuación y Richardson)

- Dos solvers nuevos en el grupo «Órbita avanzada»: `cr3bp_halo` (`cr3bp_halo_orbit` de la capa 266, por defecto Tierra-Luna Az=0,05: periodo 2,758531 TU verificado por el panel) y `cr3bp_richardson` (`cr3bp_richardson_guess` de la capa 276, residuo <0,15 y x0 a <1e-3 de la solución corregida, ambos por defecto). El cálculo del halo por continuación tarda decenas de segundos (síncroneidad del panel declarada por el propio tiempo de test). Sin cambios de motor. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 276 (2026-12-15): Oleada 4 — Richardson biomodo de tercer orden en el motor, verificado contra la capa 266

- Nuevo `cr3bp_richardson_guess` en `cr3bp_halo.py`: la serie biomodo de tercer orden derivada por balance armónico en torno a L1 (Taylor analítico a tercer orden de F en coordenadas desplazadas, álgebra de armónicos exp(i(k\u03c9_p t + m\u03c9_v t)) con dos frecuencias acopladas, coeficientes por órdenes con las solvabilidades resonantes fijando \u03c9_p2/\u03c9_v2 y la condición de resonancia \u03c9_p(s)=\u03c9_v(s) fijando s(\u03b3) por secante sobre \u03b3). Corrección clave frente al intento de la ronda 36: el sistema de tercer orden completo (18 ecuaciones con los coeficientes resonantes y_{3,10}/z_{3,10} incluidos y la ecuación \u03b6(1,0)) da \u03c9_p2\u2248\u2212178 (no \u2212570 del mínimos cuadrados mal planteado). Oráculos verificados contra las soluciones de la capa 266: resonancia bloqueada (\u03c9_p=\u03c9_v=2,23230917 en Az=0,05), ICs a 1,9e-4 (x0) / 7,3e-3 (vy0) / 5,6e-2 (T) y residuo de medio periodo 8,3e-2 (mejor que el lineal 268, peor que el pitchfork 270: se documenta y el test lo fija); en Az=0,15 el guess devuelve residuo medido 0,163 (fuera del rango asint\u00f3tico: no es una solución, usar `cr3bp_halo_orbit`). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 275 (2026-12-15): Oleada 4 — ronda 37: biomodo Richardson saturado en Az\u22480,023 (sin código)

- Reintentada la derivación biomodo con la normalización correcta (z a la frecuencia vertical, x/y a la planar, resonancia \u0394=0 fijando s(\u03b3)): Az_serie satura en \u22480,0227 al crecer \u03b3 (límite \u03b3\u2192\u221e, s\u21920 = rama vertical), y el mejor guess biomodo (Az\u22480,0227, residuo 4,6e-2, vy_0\u22480,0038) queda lejos de las soluciones verificadas de la capa 266 en Az=0,05/0,15. La serie de Richardson de tercer orden solo alcanza halos pequeñas junto a la bifurcación, territorio donde el guess de pitchfork de la capa 270 ya es superior y está verificado; no se afirma ningún coeficiente de Richardson. Detalle en la ronda 37 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 274 (2026-12-15): Oleada 4 — ronda 36: biomodo Richardson saturado en vertical (sin código)

- Derivación biomodo con desintonía intentada (dos frecuencias con condición de resonancia \u03c9_p(s)=\u03c9_v(s) fijando s(\u03b3)): Az_serie satura en \u22480,0227 al crecer \u03b3 (s\u21920), degenerando a la familia vertical; el mejor guess biomodo queda lejos de las soluciones verificadas de la capa 266 en Az=0,05/0,15. Veredicto negativo en la ronda 36: sin Richardson utilizable ni coeficientes afirmados. La vía verificada sigue siendo la continuación con Az fija (266) con guesses lineal (268) y de tercer orden de pitchfork (270). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 273 (2026-12-15): Oleada 4 — ronda 35: coeficientes Richardson vía secundaria no fiables (sin código)

- Localizada y descargada una fuente secundaria abierta con la solución analítica de tercer orden equivalente (arXiv:2401.14697: ecuación (26), condiciones de bifurcación (29)-(32) y coeficientes del Apéndice A). Su estructura confirma el diagnóstico de las rondas 32-34 (acoplamiento z=\u03b7x en el armónico planar y condición de resonancia a tercer orden), pero la extracción de texto del PDF aplana fracciones y símbolos: transcribir el apéndice completo desde esa extracción introduciría riesgo de error no detectable, así que **no se transcriben coeficientes ni se afirma una serie de Richardson derivada**. La vía verificada del motor sigue siendo la continuación con Az fija (266) con guesses lineal (268) y de tercer orden de pitchfork (270). Detalle en la ronda 35 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 272 (2026-12-15): Oleada 4 — intento biomodo Richardson saturado en la rama vertical (sin código)

- Derivación biomodo intentada (dos frecuencias \u03c9_p(s)/\u03c9_v(s) con condición de resonancia, balance armónico a tercer orden en torno a L1): Az_series satura en \u22480,0227 al crecer \u03b3 (s\u21920), es decir degenera a la familia vertical; el mejor guess biomodo (Az\u22480,0227) tiene vy_0\u22480,0038 y residuo 4,6e-2, lejos de las soluciones verificadas de la capa 266 en Az=0,05/0,15. Veredicto negativo documentado en la ronda 34: sin Richardson utilizable ni coeficientes afirmados; la vía verificada sigue siendo la continuación con Az fija (266) con guesses lineal (268) y de tercer orden de pitchfork (270). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 271 (2026-12-15): Oleada 4 — ronda 33: Richardson biomodo sin fuente primaria accesible (sin código)

- Intentada la derivación biomodo de Richardson (balance armónico con desintonía): la fuente primaria (Richardson 1981, NTRS 19810026235) no ofrece descarga en NTRS y el DOI Springer no tiene versión abierta (OpenAlex); el artículo abierto localizado (JNSA 2016) es el caso triaxial a segundo orden, no aplicable al CR3BP clásico. Sumado al veredicto de la capa 269 (el balance en L1 cierra sobre la familia vertical), la serie biomodo queda **no derivada y no afirmada**; la vía verificada del motor sigue siendo la continuación con Az fija (266) con guesses lineal (268) y de tercer orden de pitchfork (270), todos con residuo medido. Detalle en la ronda 33 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 270 (2026-12-15): Oleada 4 — guess de tercer orden por forma normal de pitchfork (halo)

- `cr3bp_halo_guess` pasa del modo lineal (capa 268) a la **forma normal de tercer orden alrededor de la bifurcación**: correcciones S2 (cuadrática) y S3 (cúbica) por colocación de Fourier sobre la órbita planar de bifurcación, con \u03c9_2 fijado por la solvabilidad vertical a tercer orden (\u03c9_2\u2248\u22128,58 en Tierra-Luna; el intento de fijarlo a segundo orden en el plano dejaba residuo O3 de 85, corregido: la solvabilidad planar a O2 es automática). NO es el desarrollo de Richardson en torno a L1 (capa 269: cierra sobre la familia vertical porque la rama halo no es analítica en Az en el equilibrio); es la expansión correcta alrededor del punto de bifurcación, que es donde la rama nace. Oráculos verificados contra las soluciones de la capa 266: residuo de medio periodo 1,0e-2 en Az=0,05 (18\u00d7 mejor que el lineal, 0,18), distancias en x0/vy0/T de 1,3e-3/1,2e-2/1,0e-2; en Az=0,15 el residuo sube a 0,42 (fuera del rango asintótico: el corrector sigue necesitando continuación, documentado en test). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 269 (2026-12-15): Oleada 4 — intento Richardson de tercer orden documentado, veredicto negativo (sin código)

- Derivación intentada con sympy (Taylor a tercer orden en L1 + balance armónico exponencial por órdenes con corrección de frecuencia): cierra sobre la **familia vertical** (a_11=b_11=a_31=b_31=0, \u03c9_2=\u221214,43; residuo 3,8e-3 en Az=0,05 pero vy_0\u22480, rama equivocada), porque a primer orden en L1 la respuesta planar a \u03c9_v es nula (determinante \u22124,148\u22600; \u03c9_v=2,268831 frente a \u03c9_p=2,334386 reproducidos) y la rama halo no es analítica en Az en el equilibrio: bifurca a amplitud finita (Ax\u22480,01352). Un Richardson utilizable exige el ansatz biemodo con desintonía a tercer orden, no derivado aquí; **no se afirma ningún guess Richardson**. La vía verificada sigue siendo la continuación con Az fija (capa 266) más el guess lineal de bifurcación (capa 268). Detalle en la ronda 32 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 268 (2026-12-15): Oleada 4 — guess lineal de bifurcación para el halo (residuo verificado, sin Richardson de tercer orden)

- Nuevo `cr3bp_halo_guess(mu, az)` en `cr3bp_halo.py`: IC = solución planar en la bifurcación 1:1 (semilla factorizada a `_bifurcation_seed`, compartida con `cr3bp_halo_orbit` sin cambiar su comportamiento) más (0,0,Az,0,0,0), con el residuo de medio periodo medido. Honestidad de alcance: es el **modo lineal de la bifurcación** (autovector vertical con vz/z\u22482e-8 verificado numéricamente en el cruce), **no** el desarrollo de Richardson de tercer orden en torno a L1, cuyo balance armónico no se ha derivado aquí y no se afirma. Verificado: residuo del guess 1,2e-2 en Az=0,01 / 0,18 en Az=0,05 (O(Az)); el corrector con Az fija converge desde el guess a las soluciones de la capa 266 para Az\u22640,05 (distancias en x0/vy0/T < 0,04) y en Az=0,15 sin continuación salta a la rama de doble periodo (T\u22485,37), lo que documenta por qué la continuación sigue siendo el camino robusto. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 267 (2026-12-15): Oleada 0 — ronda 31 de búsqueda de fuentes oficiales, sin candidato (sin cambio de código)

- Registrada la ronda 31 en `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`: búsqueda de un par oficial QP+AK de alcance exacto para los 14 pendientes de A-04…A-07 (presupuestos compuestos de enlace, C/I S.465, espacio profundo, BER/Saleh/ALOHA, temperatura de antena). Intentos fechados sin candidato ejecutable: DuckDuckGo HTML devolvió HTTP 202 (desafóo antibot, sin resultados), Bing en HTML solo resultados comerciales ajenos, y el buscador integrado del entorno falló con HTTP 402 (créditos). No se adivinaron URLs. Veredicto: 0 promociones; siguiente fuente fechada GATE 2027 (tras febrero de 2027) o fuente oficial aportada por el titular. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 266 (2026-12-15): Oleada 4 — halo CR3BP reactivado por continuación con Az fija (sin puerta de certificación)

- Nuevo módulo por tema `cr3bp_halo.py`: el kernel retirado en las rondas 28-30 se reactiva con un planteamiento distinto al que colapsaba —corrector halo con **Az fijada** como parámetro de continuación (incógnitas x0/vy0/T, condiciones (y,vx,vz)(T/2)=0), que excluye por construcción la rama trivial Az=0 a la que se deslizaba el LM libre— sembrado desde la bifurcación 1:1 de la familia Lyapunov planar localizada por bisección sobre la parte imaginaria vertical (Ax\u22480,01352 para Tierra-Luna, coherente con lo documentado en la ronda 30) y continuado con pasos adaptativos en Az. Verificación obligatoria antes de devolver: propagaci\u00f3n de periodo completo con residuo <1e-7; si cualquier etapa no converge, UNSUPPORTED (nunca una \u00f3rbita falsa). Oráculos verificados: Az=0,05 → x0=0,82384466, vy0=0,15970398, T=2,758531 (id\u00e9nticos al experimento independiente con numpy a ~1e-6), residuo de medio periodo 4,7e-12 y periodicidad 1,8e-10; Az=0,15 tambi\u00e9n convergido (x0\u22480,83753, T=2,738173). Sin cambios de inventario ni de puertas: NO CERTIFICADO (14 + 51).

### Ampliación 265 (2026-12-15): Oleada 0/Workbench — traza orbital sobre la esfera 3D (AE-UI-001)

- La esfera del `Globe3DWidget` pasa de `QSphereMesh` a geometría propia en marco ECI (posiciones/normales unitarias y UV equirectangulares u=(lon+180)/360, v=(lat+90)/180, coherentes por construcción con `is_land` y con los puntos de traza del globo 2D). Nuevo `set_track`/`set_track_from_result` (misma lectura `position_m` que el 2D) que dibuja la traza como segmentos de línea Qt3D a radio (r/R)·1,02 sobre la esfera, con entidad reemplazable en cada cálculo; al conmutar a la vista 3D, el panel sincroniza la traza actual del globo 2D. Nota de verificación: el render offscreen de Qt3D en esta máquina no llega a producir framebuffer usable (capturas blancas/cuelgues al cerrar), así que la alineación textura/traza se sostiene por construcción matemática (mismo marco ECI y UV declarados) y por los tests de construcción/geometría, no por inspección de píxeles —declarado aquí en vez de afirmar un render no verificado—. AE-UI-001 sigue PARCIAL: la verificación visual del render y el resto de capas del workbench quedan pendientes. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 264 (2026-12-15): Oleada 0/Workbench — esfera 3D texturizada con landmask real (AE-UI-001)

- Textura real obtenida por descarga directa: contornos Natural Earth 110 m (dominio público, geojson oficial `nvkelso/natural-earth-vector`, sha256 en `ui/data/earth_landmask_PROVENANCE.txt`), rasterizados localmente con shapely a un landmask equirectangular 1440x720 empaquetado en `ui/data/` (con excepción acotada al `data/` global del `.gitignore` y entrada package-data). Nuevo módulo `aero_globe_texture`: loader `QImage`, consulta pura `is_land(lon,lat)` y `Globe3DWidget` (esfera Qt3D con `QTextureMaterial`, cámara orbital y luz; degrada a etiqueta si Qt3D no está disponible). La pestaña Globo del panel gana un conmutador «Vista 3D texturizada» (creación perezosa) entre el globo 2D interactivo (que sigue siendo la vista con traza SGP4) y la esfera texturizada. Oráculos verificados: imagen 1440x720 no nula, tierra en Madrid/Sáhara/Antártida y océano en el Pacífico, widget 3D disponible offscreen y toggle del panel conmutando el stack. AE-UI-001 sigue PARCIAL: la traza orbital aún no se dibuja sobre la esfera 3D y no hay más assets (nubes, sonido, relieve) que el landmask. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 263 (2026-12-15): Oleada 1 — tablas AP-8/AE-8 empaquetadas con procedencia (entorno de radiación)

- Nuevo módulo por tema `ap8_ae8.py` con las cuatro tablas oficiales `.asc` (AE-8/AP-8 mínimo 1964 y máximo 1970) empaquetadas en `orbital/data/aep8/` desde el repositorio `jacobwilliams/radbelt` (licencia BSD-3 incluida en `LICENSE.radbelt.txt`; datos originales GSFC/ModelWeb, conjunto NSSDC PT-11B), e registrada como package-data. La interpolación TRARA1/TRARA2 se translitera fielmente de `trmfun.f90` (parseo por columnas fijas I6 —el formato no garantiza espacios—, log10 interpolado en (L,B/B0) por mapa de energía y lineal en energía con el tratamiento especial de flujo cero del Fortran). API: `ap8_ae8_integral_flux_cm2_s` (float cm^-2 s^-1, con cotas L≤15,6 y B/B0≥1 del Fortran declaradas; energía fuera de tabla UNSUPPORTED sin extrapolar) y `ap8_ae8_bin_fluences_cm2` (diferencias entre bordes como Decimal), re-exportadas por el shim `spacecraft_systems`. Oráculos verificados: nodo exacto de la tabla cruda (10^(5907/1024) en E=0,04 MeV, L=1,2, B/B0=1), monotonía en energía y en B/B0, cero en el borde interior (L=1,1), suma telescópica de bins y dominio cerrado. Nota de alcance: es el modelo AP8/AE8 (GSFC, épocas 1964/1970) con B/B0 y L como datos —sin IGRF/trazado de campo—; no es un dato oficial de certificación ni cambia ninguna puerta (NO CERTIFICADO 14 + 51).

### Ampliación 262 (2026-12-15): Oleada 0/Workbench — velocidades desde la verdadera (AE-UI-001)

- Helpers puros nuevos en `aero_orbit_geometry` (módulo por tema): `_radial_velocity_from_true_km_s` ((μ/h)·e·sinν), `_transverse_velocity_from_true_km_s` (h/r(ν)), `_speed_from_true_km_s` (vis-viva con r(ν)) y `_flight_path_angle_from_true_deg` (atan2(e·sinν, 1+e·cosν)); `None` sin h/a/r válidos o con e fuera de [0,1). El widget las muestra junto a Vr/Vt/V/γ Kepler desde E (solo con e≥0,01) y el *shim* las re-exporta con identidad verificada por test. Oráculos verificados: vr(ν=90°,e=0,2)=1,5653537022948165 km/s cerrado, vt(ν=90°)=7,826768511474082, v(ν=0)=v_c·√1,5 exacto, γ(ν=90°)=11,309932474020215°, identidades frente a las versiones desde E vía conversión ν→E exactas en sintéticos e ISS (dif. ≤ 2e-15), √(vr²+vt²)=v y None en inválidos. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 261 (2026-12-15): Oleada 4 — viento en la dispersión Monte Carlo de lanzamiento (AE-LCH-001/002)

- `launch_ascent_maxq` (ascenso vertical 1-GDL) acepta `wind_vertical_m_s`/`wind_horizontal_m_s` como datos: el arrastre axial usa v_rel=(v−wv, −wh) firmado (|v_rel|·(v−wv)), y q/Mach se informan sobre |v_rel| (declarado); con viento cero la rama conserva las fórmulas previas y reproduce el modelo bit a bit. `launch_ascent_monte_carlo` suma el escenario de viento fijo del determinista y dispersión gaussiana opcional de la componente horizontal por muestra (`wind_horizontal_sigma_m_s`, registrada como 10.ª componente de cada muestra; sin consumo de RNG si sigma=0), con el guiado vertical 1-GDL declarado (el giro gravitatorio sigue siendo el modelo de `ascent.py`). Cableado en el solver `launch_mc` del panel. Oráculos verificados: cero bit-exacto en apogeo/Max-Q/velocidad; viento horizontal 20 m/s baja el apogeo (453290,18 < 453422,58 m) y el vertical +10 m/s lo sube (459282,38 m); MC con viento fijo y sigmas 0 reproduce su determinista con viento; dispersión de viento reproducible por semilla y distinta con otra; sigma negativa INVALID. AE-LCH-001 sigue PARCIAL por los eventos en enunciados oficiales. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 260 (2026-12-15): Oleada 0 — auditoría de gigantes restantes sin partición (regla «Module organization»)

- Auditoría de los siete archivos mayores restantes del dominio (inventario AST + docstrings): `problems.py` (2801 líneas, 162 defs) es la capa única de entradas por enunciado sobre los motores (transfers/cohete/elipses/perturbaciones comparten el parseo de enunciado); `link_problems.py` (2399, 148) es su gemela satcom declarada (`ae-link-problems/1`: balances, ruido, ACM, retardos). `orbit_state.py` (1934, 70) es un solo tema —estados cónicos y su tiempo/propagación (elipse, hipérbola, parábola, tasas seculares)—; `rocket.py` (1642, 71) propulsión de primer orden; `maneuvers.py` (1514, 46) maniobras impulsivas y optimizadores; `moc_nozzle.py` (1212, 48) un solo método (características planar/axisimétrico/conservado); `aero_solvers.py` (1153) es el catálogo único de solvers del panel (partirlo por familias dispersaría el registro que consumen panel y presets sin ganar coherencia). Conclusión: tamaño ≠ incoherencia; ninguno mezcla subsistemas no relacionados como el antiguo `advanced_orbit.py`, así que no se parten en esta capa (sin cambio de código). Si un fichero creciera incorporando un subsistema nuevo ajeno, la regla de `AGENTS.md` exigiría partirlo entonces. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 259 (2026-12-15): Oleada 0/Workbench — cableado UI de viento y cosim EPS (AE-LCH-001/AE-SIM-001)

- Dos solvers nuevos en el panel avanzado: `cosim_ops_eps` (preset de la capa 257 con sus parámetros EPS/SOC; por defecto soc_ref=0,95 convergido a ≈671 W) en el grupo «Misión y sistemas», y `ascent_wind` (`multistage_ascent` con `wind_m_s` mesh `(0,-1)` por defecto) en «Propulsión». Para alimentarlo desde el panel, `_prepare` normaliza en la misma capa las componentes del viento no-Decimal (enteros mesh del panel, como ya hacían las etapas tupla en `ascent_event_sequence`) y acepta etapas tupla de 4 normalizadas en `multistage_ascent` (antes solo `AscentStage`), manteniendo el rechazo INVALID de bool/texto/longitud incorrecta verificado por los tests de dominio existentes. Oráculos: ambos solvers calculan sin error desde el panel (convergido/verificado) en los tests nuevos. AE-LCH-001 y AE-SIM-001 siguen PARCIALES por sus restos de evidencia/acoplamiento. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 258 (2026-12-15): Oleada 3 — B&B exacto hasta 1240 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1220 a 1240 y el presupuesto de nodos por defecto de 750000 a 800000 (la estructurada de 1240 lo excedía y fallaba cerrado, como debe ser), conservando cotas de capacidad, memoización por dominancia, poda de empates y la guarda fail-closed. Oráculo verificado: instancia estructurada de 1240 tareas (BIG+S1+S2+1237 rellenos imposibles) resuelta en 769421 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 257 (2026-12-15): Oleada 5 — preset multi-dominio ops+EPS+térmica (AE-SIM-001)

- Preset nuevo `ops_eps_thermal_cosimulation` en `mission_operations` con tres sectores sobre el estado compartido: ops (`mission_operations_simulation`: min_soc/temp_max), EPS (`eps_orbit_power_profile` con la carga compartida como carga en sol y eclipse y la misma energía Wh/bus_V: eps_min_soc) y derate (potencia desde la nominal por exceso térmico Y por déficit de SOC EPS bajo `soc_ref`, con suelo). Oráculos verificados: con `soc_ref=0` reproduce exactamente el preset EPS-térmico previo en payload/min_soc/temp_max (diferencias 0,0 a 833,9866945544312 W / 308,3006652728991 K); con soc_ref=0,95 el derate SOC reduce la carga a 671,19 W (convergido) y repetir ops-sim y perfil EPS con la carga convergida reproduce las variables compartidas a <1e-9; parámetros EPS/SOC inválidos fallan cerrado INVALID. AE-SIM-001 sigue PARCIAL: falta el acoplamiento multi-dominio completo con los demás sectores (actitud/enlace) y los casos oficiales. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 256 (2026-12-15): Oleada 4 — viento constante en el ascenso (AE-LCH-001)

- `multistage_ascent` acepta `wind_m_s=(wx, wy)` (viento constante inercial como dato, m/s Decimal; por defecto cero): v_rel = v − ω×r − viento en el integrador, en el kick de pitch (se gira v_rel con viento y se restituye al volver a velocidad inercial) y en la velocidad relativa final informada. El viento no altera tiempos/masas de staging ni el Δv ideal (KMdot constante por etapa), como ya documenta `ascent_event_sequence`. Oráculos verificados: viento cero reproduce el modelo previo campo a campo (igualdad Decimal exacta); viento de frente (0,−1) y a favor (0,+5) aumentan la pérdida por arrastre (78,51 y 78,69 frente a 71,17 m/s) con el mismo Δv ideal y masa final; viento inválido (longitud, bool, no Decimal, no tupla) falla cerrado INVALID; con guiado lineal y viento −5 en y la identidad de presupuesto pasa (1,7e-10) aunque el check de paso mitad de arrastre supera su tolerancia (4,9e-5 > 1e-5) y `verified=False` lo declara —comportamiento honesto del modelo, no convergencia fingida—; un viento de frente fuerte en modo giro gravitatorio puede llevar la trayectoria al suelo (INVALID del integrador), también declarado. AE-LCH-001 sigue PARCIAL: quedan los eventos en problemas de enunciado oficiales. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 255 (2026-12-15): Oleada 0 — módulos por tema de advanced_orbit (motor orbital avanzado)

- Partición de `advanced_orbit.py` (6366 líneas, 201 definiciones que mezclaban órbita, FEM, estructuras, fatiga, materiales y uniones) en módulos por contenido: `orbit_common`, `orbit_perturbations`, `low_thrust_rendezvous`, `collision_avoidance`, `orbit_determination`, `constellations_tle`, `attitude_dynamics`, `spacecraft_sizing`, `structures_mechanics`, `fem_structures`, `fem_solids`, `fem_thermal`, `materials`, `bolted_welded_joints`, `fatigue_fracture`, `propulsion_aero`, `monte_carlo_cr3bp` y `propagation_benchmarks`; `advanced_orbit.py` queda como fachada que re-exporta todos los nombres originales (sin cambio de comportamiento). Aplicación de la regla general de `AGENTS.md` («Module organization») al último archivo-cajón del dominio orbital en esta línea. Cuatro definiciones quedaron fuera del primer corte automático (`_asin_dec`, `eccentric_column_max_stress_pa`, `margin_of_safety`, `elastosplastic_bar_stress_history`) y se recuperaron de git en la misma capa antes de verificar. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 254 (2026-12-12): Oleada 3 — B&B exacto hasta 1220 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1200 a 1220 conservando el presupuesto por defecto de 750000 nodos y las cotas/memoización vigentes (guarda fail-closed). Oráculo verificado: instancia estructurada de 1220 tareas (BIG+S1+S2+1217 rellenos imposibles) resuelta en 744811 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 253 (2026-12-12): Oleada 0/Workbench — altitud desde la verdadera (AE-UI-001)

- Helper puro nuevo `_altitude_from_true_km` (r(ν) de la capa 251 menos el radio terrestre dado; None sin radio kepleriano) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Alt. Kepler ν» junto a Vr/Vt/V/γ/Radio/Alt./h/Radio-ν Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular → 407,0 km exacto, perigeo/apogeo e=0,2 cerrados exactos (−948,6 y 1762,6 km), identidad frente a alt(E) vía conversión ν→E exacta en sintéticos, None en inválidos, y en ISS concordancia con la altitud por muestras a 0,096 km. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 252 (2026-12-12): Oleada 3 — B&B exacto hasta 1200 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1180 a 1200 y el presupuesto de nodos por defecto de 700000 a 750000 (la estructurada de 1200 lo excedía y fallaba cerrado, como debe ser), conservando cotas de capacidad, memoización por dominancia, poda de empates y la guarda fail-closed. Oráculo verificado: instancia estructurada de 1200 tareas (BIG+S1+S2+1197 rellenos imposibles) resuelta en 720601 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 251 (2026-12-12): Oleada 0/Workbench — radio desde la anomalía verdadera (AE-UI-001)

- Helper puro nuevo `_radius_from_true_km` (p/(1+e·cosν) con p=a(1−e²), en km; None sin semieje válido o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Radio Kepler ν» junto a Vr/Vt/V/γ/Radio/Alt./h Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular → 6778,0 km, perigeo/apogeo e=0,2 cerrados exactos (5422,4 y 8133,6 km), ν=90° → 6506,88 km, identidad frente a r(E) vía conversión ν→E exacta en sintéticos (dif. ≤ 2e-12), None en inválidos, y en ISS concordancia con el radio de cabeza a 0,096 km. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 250 (2026-12-12): Oleada 3 — B&B exacto hasta 1180 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1160 a 1180 conservando el presupuesto por defecto de 700000 nodos y las cotas/memoización vigentes (guarda fail-closed). Oráculo verificado: instancia estructurada de 1180 tareas (BIG+S1+S2+1177 rellenos imposibles) resuelta en 696791 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 249 (2026-12-12): Oleada 0/Workbench — momento angular kepleriano (AE-UI-001)

- Helper puro nuevo `_angular_momentum_kepler_km2s` (n·a²·√(1−e²) en km²/s, constante sin E; None sin n/a o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «h Kepler» junto a Vr/Vt/V/γ/Radio/Alt. Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular → √(μ·a)=51978,01260648968 km²/s exacto, e=0,2 → ×√0,96 exacto, identidad h=v_t·r exacta a 0,0 frente a las capas 238/243 en sintéticos e ISS, None en inválidos (la h de cuerda ISS difiere ~2 %: otra cantidad, no comparable). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 248 (2026-12-12): Oleada 3 — B&B exacto hasta 1160 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1140 a 1160 conservando el presupuesto por defecto de 700000 nodos y las cotas/memoización vigentes (guarda fail-closed). Oráculo verificado: instancia estructurada de 1160 tareas (BIG+S1+S2+1157 rellenos imposibles) resuelta en 673381 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 247 (2026-12-12): Oleada 0/Workbench — altitud kepleriana en E (AE-UI-001)

- Helper puro nuevo `_altitude_from_eccentric_km` (r(E) de la capa 243 menos el radio terrestre dado, por defecto 6371 km; None sin radio kepleriano) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Alt. Kepler» junto a Vr/Vt/V/γ/Radio Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular → 407,0 km exacto, perigeo/apogeo e=0,2 cerrados exactos (−948,6 y 1762,6 km, sintéticos bajo superficie incluidos como fórmula), identidad alt=r−R exacta, None en inválidos, y en ISS concordancia con la altitud por muestras a 0,096 km. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 246 (2026-12-12): Oleada 3 — B&B exacto hasta 1140 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1120 a 1140 y el presupuesto de nodos por defecto de 650000 a 700000 (la estructurada de 1140 lo excedía por 371 nodos y fallaba cerrado, como debe ser), conservando cotas de capacidad, memoización por dominancia, poda de empates y la guarda fail-closed. Oráculo verificado: instancia estructurada de 1140 tareas (BIG+S1+S2+1137 rellenos imposibles) resuelta en 650371 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 245 (2026-12-12): Oleada 0/Workbench — duración total de pases GS (AE-UI-001)

- Helper puro nuevo `_visibility_total_duration_s` (∑(t1−t0) de las ventanas de `_visibility_windows`, que ya traen bordes refinados en segundos; 0,0 sin ventanas) en `aero_visibility_geometry` (módulo por tema); el widget muestra «Pases GS total ≈ X s» cuando hay ventanas y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: 240,0 s cerrado exacto en sintético de dos ventanas, 0,0 sin ventanas, 15,0 s con una, y en el preset ISS una ventana de 418,50389214178085 s reproducida exactamente. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 244 (2026-12-12): Oleada 3 — B&B exacto hasta 1120 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1100 a 1120 conservando el presupuesto por defecto de 650000 nodos y las cotas/memoización vigentes (guarda fail-closed). Oráculo verificado: instancia estructurada de 1120 tareas (BIG+S1+S2+1117 rellenos imposibles) resuelta en 627761 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 243 (2026-12-12): Oleada 0/Workbench — radio kepleriano en E (AE-UI-001)

- Helper puro nuevo `_radius_from_eccentric_km` (a(1−e·cosE) en km; None sin semieje válido o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Radio Kepler» junto a Vr/Vt/V/γ Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular → 6778,0 km para cualquier E, perigeo/apogeo e=0,2 cerrados exactos (5422,4 y 8133,6 km) con media = a exacta, E=90° → a, None en inválidos, y en ISS concordancia con el radio de cabeza por muestras a 0,096 km (extremos discretos). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 242 (2026-12-12): Oleada 3 — B&B exacto hasta 1100 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1080 a 1100 y el presupuesto de nodos por defecto de 600000 a 650000 (la estructurada de 1100 lo excedía y fallaba cerrado, como debe ser), conservando cotas de capacidad, memoización por dominancia, poda de empates y la guarda fail-closed. Oráculo verificado: instancia estructurada de 1100 tareas (BIG+S1+S2+1097 rellenos imposibles) resuelta en 605551 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 241 (2026-12-12): Oleada 0/Workbench — ángulo de vuelo kepleriano (AE-UI-001)

- Helper puro nuevo `_flight_path_angle_deg_kepler` (atan2(e·sinE, √(1−e²)) en grados, independiente de a/n pero exigiendo radios/μ válidos como sus hermanas; None en caso contrario) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Ángulo de vuelo Kepler» junto a Vr/Vt/V Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: E=90°/e=0,2 → 11,53695903281549° cerrado exacto y E=270° su negativo, independencia exacta de los radios (6778 vs 7000 km), 0 en E=0/180 y con e=0, identidad atan2(vr,vt) exacta frente a las capas 237/238 en sintéticos e ISS, None en inválidos. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 240 (2026-12-12): Oleada 3 — B&B exacto hasta 1080 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1060 a 1080 conservando el presupuesto por defecto de 600000 nodos y las cotas/memoización vigentes (guarda fail-closed). Oráculo verificado: instancia estructurada de 1080 tareas (BIG+S1+S2+1077 rellenos imposibles) resuelta en 583741 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 239 (2026-12-12): Oleada 0/Workbench — velocidad kepleriana por vis-viva (AE-UI-001)

- Helper puro nuevo `_speed_km_s_kepler` (√(μ/a·(1+e·cosE)/(1−e·cosE)) en km/s; None sin a o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Velocidad Kepler» junto a Vr/Vt Kepler (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular e=0 y E=90°/e=0,2 → √(μ/a) exacto, E=0/180 cerrados exactos (v·√1,5 y v·√(2/3)) con razón 1,5, identidad √(vr²+vt²)=v exacta a 0,0 frente a las capas 237/238, None en inválidos, y en ISS concordancia con la vis-viva por track a dif. 0,000109 km/s (rel. 1,4e-5). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 238 (2026-12-12): Oleada 0/Workbench — velocidad transversa kepleriana (AE-UI-001)

- Helper puro nuevo `_transverse_velocity_km_s_kepler` (n·a·√(1−e²)/(1−e·cosE) en km/s; None sin n/a o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Vt Kepler» junto a Vr Kepler/Vr-Vt por cuerda (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular e=0 → √(μ/a)=7,668635675197652 km/s exacto para cualquier E, E=90°/e=0,2 → 7,513697771015119 cerrado exacto, razón perigeo/apogeo 1,5 exacta, h=v_t·r constante entre E=0 y E=90 (7,513697771015119), None en inválidos, e ISS consistencia entre helpers (a y n por sus vías). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 237 (2026-12-12): Oleada 0/Workbench — velocidad radial kepleriana (AE-UI-001)

- Helper puro nuevo `_radial_velocity_km_s_kepler` (n·a·e·sinE/(1−e·cosE) en km/s; None sin n/a o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Vr Kepler» junto a la Vr/Vt por cuerda (solo con e≥0,01; son cantidades distintas: la de cuerda incluye el artefacto geométrico del intervalo y no es comparable) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: e=0 → 0 exacto, E=90°/e=0,2 → 1,5337271350395305 km/s cerrado exacto en circular de 6778 km y E=270° su negativo exacto, E=0/180 → 0, None en inválidos, e ISS consistencia entre helpers (a y n por sus vías). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 236 (2026-12-12): Oleada 3 — B&B exacto hasta 1060 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1040 a 1060 y el presupuesto de nodos por defecto de 550000 a 600000 (la estructurada de 1060 lo excedía y fallaba cerrado, como debe ser), conservando cotas de capacidad, memoización por dominancia, poda de empates y la guarda fail-closed. Oráculo verificado: instancia estructurada de 1060 tareas (BIG+S1+S2+1057 rellenos imposibles) resuelta en 562331 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las aleatorias duras siguen UNSUPPORTED por presupuesto. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 235 (2026-12-12): Oleada 0/Workbench — tasa de E kepleriana analítica (AE-UI-001)

- Helper puro nuevo `_eccentric_anomaly_rate_deg_s_kepler` (n/(1−e·cosE) en °/s; None sin n o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Tasa E Kepler» junto a la tasa por muestras (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: e=0 → Ħ=n exacto para cualquier E, E=0/180 con e=0,2 cerrados exactos (n/0,8 y n/1,2) con razón 1,5 exacta, E=90° → n exacto, None en los casos inválidos, y en ISS concordancia con la diferencia finita a dif. relativa 0,00042. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 234 (2026-12-12): Oleada 0/Workbench — tasa de ν kepleriana analítica (AE-UI-001)

- Helper puro nuevo `_true_anomaly_rate_deg_s_kepler` (n(1+e·cosν)²/(1−e²)^(3/2) en °/s; None sin n o con e fuera de [0,1)) en `aero_orbit_geometry` (módulo por tema); el widget muestra «Tasa ν Kepler» junto a la tasa por muestras (solo con e≥0,01) y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: circular e=0 → ν̇=n exacto, perigeo/apogeo e=0,2 cerrados exactos (0,09924184190027027 y 0,04410748528900903 °/s) con razón 2,25 exacta, None en los casos inválidos, y en ISS concordancia con la tasa por diferencia finita a dif. relativa 0,00049 (<0,1 %). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 233 (2026-12-12): Oleada 0/Workbench — tiempo entre anomalías medias (AE-UI-001)

- Helper puro nuevo `_time_between_mean_anomalies_s` (ΔM directo en ° → rad / n kepleriano; None sin movimiento medio) en `aero_orbit_geometry` (módulo por tema); el widget muestra «T. a perigeo Kepler» desde la anomalía media de la cabeza y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: 308,5253276088817 s cerrados exactos de 350°→10° (y 5244,93 s de 10°→350°) en circular de 6778 km, 0,0 sin avance, cuarto de periodo exacto para 90°, None sin radios o con μ=0, y en ISS identidad exacta con (360−M)/n. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 232 (2026-12-12): Oleada 0/Workbench — sombra máxima por intervalo (AE-UI-001)

- Helper puro nuevo `_eclipse_max_duration_s` (intervalo de sombra más largo × paso muestral, vía `_eclipse_intervals`; None sin paso positivo, 0,0 sin sombra) en `aero_visibility_geometry` (módulo por tema); el widget muestra «Sombra máx. ≈ X s» junto a la total de la capa 231 y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: 30,0 s cerrado exacto en sintético (intervalos de 1/3/1 muestras × 10 s), 0,0 sin banderas o sin sombra, 10,0 s con intervalo final de 2×5 s, None con paso nulo/negativo/ausente, máx ≤ total, y en el preset ISS intervalo único (1,8) → 2100 s = total. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 231 (2026-12-12): Oleada 0/Workbench — duración en sombra (AE-UI-001)

- Helper puro nuevo `_eclipse_duration_s` (muestras en sombra × paso muestral; None sin paso positivo, 0,0 sin banderas) en `aero_visibility_geometry` (módulo por tema); el widget muestra «Sombra total ≈ X s» y el *shim* lo re-exporta con identidad verificada por test. Oráculos verificados: 30,0 s cerrado exacto en sintético (3/5 muestras × 10 s), 0,0 sin banderas o sin sombra, None con paso nulo/negativo/ausente, identidad fracción×n×paso, y en el preset ISS 7/19 muestras × 300 s = 2100 s exactos. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 230 (2026-12-12): Oleada 0/Workbench — movimiento medio en rad/s (AE-UI-001)

- Helper puro nuevo `_mean_motion_rad_s_sample` (2π/periodo muestral) en `aero_orbit_geometry` (módulo por tema) y exposición en el widget de ambas vías en rad/s (`_mean_motion_rad_s_kepler`, hasta ahora solo usada vía °/s, y la nueva por muestras); el *shim* re-exporta la nueva con identidad verificada por test. Oráculos verificados: n=√(μ/a³) cerrado exacto para circular de 6778 km (0,0011314009553257084 rad/s, con radios en metros), None con μ≤0 o sin radios, n·T=2π en la vía Kepler y en la muestral del preset ISS, e identidad grados(rad/s) = °/s. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 229 (2026-12-12): Oleada 3 — B&B exacto hasta 1040 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1020 a 1040 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 1040 tareas (BIG+S1+S2+1037 rellenos imposibles) resuelta en 541321 nodos (dentro del presupuesto por defecto de 550000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 228 (2026-12-12): Oleada 0/Workbench — conversiones M↔E en aero_orbit_geometry (AE-UI-001)

- Helpers puros `_mean_anomaly_from_eccentric_deg` (M=E−e·sinE) y `_eccentric_anomaly_from_mean_deg` (Newton sobre E−e·sinE=M, 60 iteraciones, tol. 1e-12 rad, solo elíptico 0≤e<1) en `aero_orbit_geometry` (módulo por tema); el widget muestra M desde E y E desde M solo con e≥0,01 y el *shim* las re-exporta con identidad verificada por test. Oráculos verificados: M=78,54084409738354° cerrada exacta desde E=90°/e=0,2 y su inversa exacta, 0°/180° exactos, None fuera del rango elíptico, ida-vuelta E→M→E exacta en sintéticos e identidad a 0,0 con las anomalías geométricas directas en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 227 (2026-12-12): Oleada 0/Workbench — ν desde la media en aero_orbit_geometry (AE-UI-001)

- Helper puro `_true_anomaly_from_mean_deg` (Newton sobre E−e·sinE=M con 60 iteraciones y tolerancia 1e-12 rad, solo elíptico 0≤e<1) en `aero_orbit_geometry` (módulo por tema); el widget muestra ν desde M solo con e≥0,01 y el *shim* la re-exporta con identidad verificada por test. Oráculos verificados: ν=101,537° cerrada exacta desde M(E=90°, e=0,2), 0°/180° exactos, None fuera del rango elíptico, ida-vuelta ν→E→M→ν exacta en sintéticos e identidad a 0,0 con la ν geométrica directa en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 226 (2026-12-12): Oleada 3 — B&B exacto hasta 1020 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 1000 a 1020 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 1020 tareas (BIG+S1+S2+1017 rellenos imposibles) resuelta en 520711 nodos (dentro del presupuesto por defecto de 550000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 225 (2026-12-12): Oleada 0/Workbench — anomalía verdadera desde la excéntrica (AE-UI-001)

- Helper puro `_true_anomaly_from_eccentric_deg` (ν=atan2(√(1−e²)·sinE, cosE−e), inversa de la conversión de la capa 215) en `aero_orbit_geometry` (módulo por tema, no en el *shim*); el widget la usa para mostrar ν desde E solo con e≥0,01. Oráculos verificados: ν=101,537° cerrado exacto desde E=90°/e=0,2, 0°/180° exactos en perigeo/apogeo, ida-vuelta ν→E→ν exacta en sintéticos e identidad a 0,0 con la ν directa en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 224 (2026-12-12): Oleada 0/Workbench — módulos por tema de aero_advanced (AE-UI-001)

- Partición de `aero_advanced.py` (4000 líneas) en módulos por contenido: `aero_solvers` (registro de solvers y presets), `aero_visibility_geometry` (horizonte/visibilidad/eclipses), `aero_orbit_geometry` (elementos, anomalías, Kepler y energías), `aero_station_geometry` (alcance, ángulos y tasas de estación), `aero_globe_widget` y `aero_panel` (historial, plots y páginas); `aero_advanced.py` queda como fachada re-exportando todos los nombres. `_central_angle_deg` vive en `aero_orbit_geometry` para evitar un ciclo estación↔órbita. Sin cambio de comportamiento (misma batería `-k globe` y de panel). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 223 (2026-12-12): Oleada 3 — módulos por tema de spacecraft_systems (AE-GND-001)

- Partición de `spacecraft_systems.py` (4780 líneas, 25 bloques temáticos) en módulos por contenido: `spacecraft_common`, `spacecraft_attitude`, `spacecraft_power`, `spacecraft_thermal`, `spacecraft_structures`, `spacecraft_reliability`, `spacecraft_environment`, `contact_scheduling`, `optical_pat`, `gnss_ins_navigation`, `mission_operations` y `launch_ascent`; `spacecraft_systems.py` queda como fachada que re-exporta los 121 nombres originales (sin cambio de comportamiento: mismas funciones y mismos oráculos). Aplicación retroactiva al archivo mayor del Lab de la regla general de organización de módulos de `AGENTS.md` (nombres por tema, un tema por archivo, *shim* al partir). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 222 (2026-12-12): Oleada 3 — B&B exacto hasta 1000 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 980 a 1000 y el presupuesto de nodos por defecto de 500000 a 550000 (la estructurada de 1000 necesita 500501 nodos y habría excedido el anterior por 501), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 1000 tareas (BIG+S1+S2+997 rellenos imposibles) resuelta en 500501 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 221 (2026-12-12): Oleada 0/Workbench — tasas de estación desde la cabeza (AE-UI-001)

- Helpers puros `_station_direction_from_head_azimuth_rate_deg_s` (diferencia finita del acimut de la estación desde la cabeza, wrap) y `_station_direction_from_head_elevation_rate_deg_s` (diferencia finita de su elevación); el resumen del globo añade ambas tasas. Oráculos verificados: tasa de acimut cerrada exacta contra construcción independiente de la base (lat=30°, lon −10°→10°: 0,129503 °/s) y tasa de elevación cerrada exacta en cenit→lat30° (0,228398 °/s), None sin paso válido o sin dos muestras, y preset ISS realista (acimut +0,375 °/s, elevación +0,0015 °/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 220 (2026-12-12): Oleada 3 — B&B exacto hasta 980 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 960 a 980 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 980 tareas (BIG+S1+S2+977 rellenos imposibles) resuelta en 480691 nodos (dentro del presupuesto por defecto de 500000) con el óptimo conocido (S1=10, S2=20, 20 bits). La búsqueda recursa por tarea: el motor eleva el límite de recursión a len(tareas)+2000 si el actual es menor (guarda documentada; sin ella, 980 tareas excedían el límite de 1000 bajo pytest); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 219 (2026-12-12): Oleada 0/Workbench — ángulos normal/plano-Sol (AE-UI-001)

- Helpers puros `_orbit_normal_sun_angle_deg` (acos(n·ŝ)) y `_sun_to_orbit_plane_angle_deg` (asin(|n·ŝ|) en [0,90]); el resumen del globo añade ambos ángulos. Oráculos verificados: 51,6°/38,4° exactos con Sol cenital en la inclinada sintética, 90°/0° con Sol nodal y 0°/90° con Sol en la normal, None sin normal o con Sol nulo, e identidad ángulo-plano=|β| en el preset ISS (121,4°/31,4° frente a β=−31,4°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 218 (2026-12-12): Oleada 3 — B&B exacto hasta 960 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 940 a 960 y el presupuesto de nodos por defecto de 450000 a 500000 (la estructurada de 960 necesita 461281 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 960 tareas (BIG+S1+S2+957 rellenos imposibles) resuelta en 461281 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 217 (2026-12-12): Oleada 0/Workbench — estación desde la cabeza (AE-UI-001)

- Helpers puros `_station_direction_from_head_azimuth_deg` (acimut horario desde el norte local de la muestra; None en polo/nadir) y `_station_direction_from_head_elevation_deg` (asin(dir·u)); el resumen del globo añade ambas lecturas inversas. Oráculos verificados: cenit az indefinido/elevación −90° exactos, lat=30° az=180° y elevación −21,4805° cerrados exactos, None en el polo de la muestra o el punto coincidente, y preset ISS realista (az≈142,8°, elevación≈−21,9°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 216 (2026-12-12): Oleada 3 — B&B exacto hasta 940 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 920 a 940 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 940 tareas (BIG+S1+S2+937 rellenos imposibles) resuelta en 442271 nodos (dentro del presupuesto por defecto de 450000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 215 (2026-12-12): Oleada 0/Workbench — ángulos Sol en el globo (AE-UI-001)

- Helpers puros `_station_sun_angle_deg` (acos(s·ŝ)) y `_head_station_sun_angle_deg` (ángulo en la cabeza entre la dirección a la estación y el Sol); el resumen del globo añade ambos ángulos. Oráculos verificados: 0°/90°/180° exactos en estación (cenit/rasante/nadir) y 180° en cabeza cenital con Sol cenital, 81,4805° cerrado exacto a lat=30°, None con Sol nulo o en el punto coincidente, y preset ISS realista (estación-Sol 102,4°, cabeza-Sol 97,2°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 214 (2026-12-12): Oleada 3 — B&B exacto hasta 920 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 900 a 920 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 920 tareas (BIG+S1+S2+917 rellenos imposibles) resuelta en 423661 nodos (dentro del presupuesto por defecto de 450000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 213 (2026-12-12): Oleada 0/Workbench — tasa del vector alcance (AE-UI-001)

- Helper puro `_range_vector_rate_km_s` (diferencia finita del vector alcance entre las dos primeras muestras); el resumen del globo añade su tasa por componentes. Oráculos verificados: componentes cerradas exactas en cenit→lat30° (−3,0238/0/+11,285 km/s), None sin paso válido o sin dos muestras, e identidad con el vector velocidad por cuerda (estación fija en el marco) a 2e-15 en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 212 (2026-12-12): Oleada 3 — B&B exacto hasta 900 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 880 a 900 y el presupuesto de nodos por defecto de 400000 a 450000 (la estructurada de 900 necesita 405451 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 900 tareas (BIG+S1+S2+897 rellenos imposibles) resuelta en 405451 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 211 (2026-12-12): Oleada 0/Workbench — tasa de dirección a la estación (AE-UI-001)

- Helper puro `_station_direction_rate` (diferencia finita de la dirección unitaria cabeza→estación entre las dos primeras muestras); el resumen del globo añade su tasa por componentes. Oráculos verificados: componentes cerradas exactas en cenit→lat30° ((0,0038272, 0, −0,0032966) /s), None sin paso válido, sin dos muestras o en el punto coincidente, y preset ISS realista (−0,00112/−0,00452/+0,00109 /s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 210 (2026-12-12): Oleada 3 — B&B exacto hasta 880 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 860 a 880 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 880 tareas (BIG+S1+S2+877 rellenos imposibles) resuelta en 387641 nodos (dentro del presupuesto por defecto de 400000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 209 (2026-12-12): Oleada 0/Workbench — dirección a la estación (AE-UI-001)

- Helper puro `_station_direction_from_head` ((R·s−r·u)/|R·s−r·u|, dirección unitaria cabeza→estación; None si el vector es nulo); el resumen del globo añade la dirección a la estación por componentes. Oráculos verificados: (−1,0,0) exacto en el cenit, componentes cerradas exactas a lat=30°, None en el punto coincidente, e identidad dirección = −alcance unitario (dot −1) en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 208 (2026-12-12): Oleada 3 — B&B exacto hasta 860 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 840 a 860 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 860 tareas (BIG+S1+S2+857 rellenos imposibles) resuelta en 370231 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 207 (2026-12-12): Oleada 0/Workbench — vectores posición y alcance (AE-UI-001)

- Helpers puros `_position_vector_km` (r·u/1000 de una muestra) y `_range_vector_km` (r·u−R·s en km); el resumen del globo añade el vector posición y el vector alcance de la cabeza por componentes. Oráculos verificados: cenit (6771,0,0) y alcance cenital (400,0,0) exactos, alcance a lat=30° cerrado exacto (−507,14/0/+3385,5 km), e identidades |posición|=r y |alcance vector|=alcance escalar en el preset ISS (a 2e-13). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 206 (2026-12-12): Oleada 3 — B&B exacto hasta 840 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 820 a 840 y el presupuesto de nodos por defecto de 350000 a 400000 (la estructurada de 840 necesita 353221 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 840 tareas (BIG+S1+S2+837 rellenos imposibles) resuelta en 353221 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 205 (2026-12-12): Oleada 0/Workbench — movimiento medio por muestras y cenit solar (AE-UI-001)

- Helpers puros `_mean_motion_deg_s_sample` (360/periodo por paso angular medio) y `_solar_zenith_angle_deg` (ángulo muestra-Sol en la cabeza); el resumen del globo añade ambas lecturas. Oráculos verificados: 360/10800 °/s cerrado exacto en el circular de 10°/300 s, cenit solar 0°/90°/180° exactos (cenit/rasante/nadir) y None con Sol nulo, y preset ISS realista (movimiento medio 0,06457 °/s, cenit solar 99,97°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 204 (2026-12-12): Oleada 3 — B&B exacto hasta 820 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 800 a 820 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 820 tareas (BIG+S1+S2+817 rellenos imposibles) resuelta en 336611 nodos (dentro del presupuesto por defecto de 350000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 203 (2026-12-12): Oleada 0/Workbench — razón Kepler/muestras (AE-UI-001)

- Helper puro `_kepler_to_sample_period_ratio` (periodo Kepler por semieje de muestras dividido por el periodo por paso angular medio; 1,0 si ambas vías concuerdan); el resumen del globo añade la razón como indicador de consistencia. Oráculos verificados: 0,513413 cerrado exacto en el circular inconsistente de 10°/300 s (5544,9/10800), None sin alguna de las dos vías, y preset ISS a 0,99975 (las dos vías independientes concuerdan a 0,025%). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 202 (2026-12-12): Oleada 3 — B&B exacto hasta 800 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 780 a 800 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 800 tareas (BIG+S1+S2+797 rellenos imposibles) resuelta en 320401 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 201 (2026-12-12): Oleada 0/Workbench — movimiento medio kepleriano (AE-UI-001)

- Helpers puros `_mean_motion_rad_s_kepler` (√(μ/a³) con a por muestras y μ de los presets del panel) y `_mean_motion_deg_s_kepler` (su conversión a °/s); el resumen del globo añade el movimiento medio kepleriano. Oráculos verificados: valores cerrados exactos a a=6771 km (0,00113316 rad/s y 0,064925 °/s), None sin semieje positivo o con μ≤0, y consistencia con la velocidad angular por muestras en el preset ISS a 0,25% (0,06458 frente a 0,06474 °/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 200 (2026-12-12): Oleada 3 — B&B exacto hasta 780 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 760 a 780 y el presupuesto de nodos por defecto de 300000 a 350000 (la estructurada de 780 necesita 304591 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 780 tareas (BIG+S1+S2+777 rellenos imposibles) resuelta en 304591 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 199 (2026-12-12): Oleada 0/Workbench — salida de sombra (AE-UI-001)

- Helper puro `_time_to_eclipse_exit_s` (extrapolación lineal declarada del margen: 0,0 si ya está fuera de sombra, None si no se aleja estando dentro); el resumen del globo añade el tiempo estimado de salida solo cuando está en sombra y saliendo. Oráculos verificados: 2106,22 s cerrados exactos en el sintético saliendo (180°→190°), 0,0 ya fuera, None profundizando o sin paso válido, y preset ISS realista (0,0 fuera de sombra en la cabeza). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 198 (2026-12-12): Oleada 3 — B&B exacto hasta 760 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 740 a 760 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 760 tareas (BIG+S1+S2+757 rellenos imposibles) resuelta en 289181 nodos (dentro del presupuesto por defecto de 300000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 197 (2026-12-12): Oleada 0/Workbench — tasa de margen de eclipse (AE-UI-001)

- Helpers puros `_eclipse_margin_rate_deg_s` (diferencia finita del margen de eclipse entre las dos primeras muestras) y `_time_to_eclipse_entry_s` (extrapolación lineal declarada: 0,0 si ya está en sombra, None si no se acerca); el resumen del globo añade la tasa del margen de eclipse y, si entra, el tiempo estimado hasta la sombra. Oráculos verificados: 80/300 °/s y 74,22 s cerrados exactos en el sintético (ρ−α), 0,0 ya en sombra, None alejándose o sin paso válido, y preset ISS realista (tasa +0,0539 °/s, sombra estimada en ≈188 s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 196 (2026-12-12): Oleada 3 — B&B exacto hasta 740 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 720 a 740 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 740 tareas (BIG+S1+S2+737 rellenos imposibles) resuelta en 274171 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 195 (2026-12-12): Oleada 0/Workbench — energía total específica (AE-UI-001)

- Helper puro `_total_specific_energy_km2s2` (cinética por cuerda del primer intervalo + potencial −μ/r en la cabeza); el resumen del globo añade la energía específica total junto a las componentes de la capa 193. Oráculos verificados: suma circular cerrada exacta (−51,1298 km²/s²), None sin velocidad por cuerda o sin radio válido, y preset ISS consistente con la energía por semieje a 1,02% (−29,631 frente a −29,331 km²/s², la aproximación de cuerda declarada). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 194 (2026-12-12): Oleada 3 — B&B exacto hasta 720 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 700 a 720 y el presupuesto de nodos por defecto de 250000 a 300000 (la estructurada de 720 necesita 259561 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 720 tareas (BIG+S1+S2+717 rellenos imposibles) resuelta en 259561 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 193 (2026-12-12): Oleada 0/Workbench — energías específicas (AE-UI-001)

- Helpers puros `_specific_kinetic_energy_km2s2` (|v|²/2 por cuerda del primer intervalo) y `_specific_potential_energy_km2s2` (−μ/r en la cabeza, μ de los presets del panel); el resumen del globo añade ambas energías junto a la orbital por semieje existente. Oráculos verificados: KE circular cerrada exacta (7,7390 km²/s²) y PE circular cerrada exacta (−58,8688), None sin paso válido o con r≤0/μ≤0, y preset ISS consistente (KE+PE frente a ε por semieje a 1,02%, la aproximación de cuerda declarada). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 192 (2026-12-12): Oleada 3 — B&B exacto hasta 700 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 680 a 700 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 700 tareas (BIG+S1+S2+697 rellenos imposibles) resuelta en 245351 nodos (dentro del presupuesto por defecto de 250000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 191 (2026-12-12): Oleada 0/Workbench — vector velocidad (AE-UI-001)

- Helper puro `_velocity_vector_km_s` ((p1−p0)/Δt de la primera cuerda en km); el resumen del globo añade el vector velocidad por componentes junto a la velocidad-cuerda escalar existente. Oráculos verificados: componentes cerradas exactas en la ecuatorial (−0,3429/+3,9192/0 km/s) y vz inclinada cerrada exacta (vz=vy_eq·sin51,6°), None sin paso válido o sin dos muestras, e identidad |v vector|=velocidad-cuerda a 9e-16 en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 190 (2026-12-12): Oleada 3 — B&B exacto hasta 680 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 660 a 680 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 680 tareas (BIG+S1+S2+677 rellenos imposibles) resuelta en 231541 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 189 (2026-12-12): Oleada 0/Workbench — vector momento angular (AE-UI-001)

- Helper puro `_angular_momentum_vector_km2s` ((p0×p1)/Δt de la primera cuerda en km); el resumen del globo añade el vector momento angular por componentes junto al módulo escalar existente. Oráculos verificados: hz cerrado exacto en la ecuatorial (26537,17 km²/s), componentes inclinadas cerradas exactas (0, −20797,01, +16483,50), None sin paso válido o sin dos muestras, e identidad |h vector|=|h| escalar a 7e-12 en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 188 (2026-12-12): Oleada 3 — B&B exacto hasta 660 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 640 a 660 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 660 tareas (BIG+S1+S2+657 rellenos imposibles) resuelta en 218131 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 187 (2026-12-12): Oleada 0/Workbench — fracción orbital y span (AE-UI-001)

- Helpers puros `_orbit_fraction_completed` (recorrido angular total/360) y `_track_time_span_s` ((n−1)·paso); el resumen del globo añade la fracción orbital cubierta por las muestras y su span temporal. Oráculos verificados: 30/360 y 900 s cerrados exactos en tres pasos ecuatoriales de 10° a 300 s, None sin dos muestras o sin paso válido, e identidades fracción×360=recorrido y span=(n−1)·paso en el preset ISS (0,9685 órbitas, 5400 s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 186 (2026-12-12): Oleada 3 — B&B exacto hasta 640 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 620 a 640 y el presupuesto de nodos por defecto de 200000 a 250000 (la estructurada de 640 necesita 205121 nodos y habría excedido el anterior), conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 640 tareas (BIG+S1+S2+637 rellenos imposibles) resuelta en 205121 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 185 (2026-12-12): Oleada 0/Workbench — dirección del momento angular (AE-UI-001)

- Helper puro `_orbit_normal_ra_dec_deg` ((RA, Dec) de la normal del plano orbital: RA=atan2 en [0,360) o None en los polos, Dec=asin(nz)); el resumen del globo añade la dirección del momento angular de la cabeza. Oráculos verificados: RA270°/Dec+38,4° exactos en la prograda sintética y RA90°/Dec−38,4° en la retrógrada, RA indefinida con Dec=90° en la ecuatorial, None sin normal, y preset ISS realista (RA≈157,4°, Dec≈+38,4°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 184 (2026-12-12): Oleada 3 — B&B exacto hasta 620 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 600 a 620 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 620 tareas (BIG+S1+S2+617 rellenos imposibles) resuelta en 192511 nodos (dentro del presupuesto por defecto de 200000) con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 183 (2026-12-12): Oleada 0/Workbench — recorrido total del subpunto (AE-UI-001)

- Helpers puros `_subpoint_total_angle_deg` (suma de ángulos centrales entre muestras consecutivas) y `_subpoint_total_arc_km` (R×recorrido en radianes); el resumen del globo añade el recorrido angular y el arco total del subpunto sobre la trayectoria de muestras. Oráculos verificados: 30° y 3335,85 km cerrados exactos en tres pasos ecuatoriales de 10°, 0 con muestras idénticas, None sin dos muestras, e identidad arco=R·recorrido en el preset ISS (348,66°, 38769 km). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 182 (2026-12-12): Oleada 3 — B&B exacto hasta 600 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 580 a 600 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 600 tareas (BIG+S1+S2+597 rellenos imposibles) resuelta en 180301 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 181 (2026-12-12): Oleada 0/Workbench — velocidad angular y arco del subpunto (AE-UI-001)

- Helpers puros `_subpoint_angular_speed_deg_s` (ángulo central/Δt entre las dos primeras muestras) y `_subpoint_arc_length_km` (R·ángulo central en radianes del primer intervalo); el resumen del globo añade ambas lecturas. Oráculos verificados: 10/300 °/s y 1111,95 km cerrados exactos en 10° ecuatoriales, 0 con muestras idénticas, None sin paso válido o sin dos muestras, y preset ISS realista (0,0647 °/s, arco 2160 km en el intervalo de 300 s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 180 (2026-12-12): Oleada 3 — B&B exacto hasta 580 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 560 a 580 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 580 tareas (BIG+S1+S2+577 rellenos imposibles) resuelta en 168491 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 179 (2026-12-12): Oleada 0/Workbench — velocidad superficial (AE-UI-001)

- Helper puro `_subpoint_ground_speed_km_s` (|u1−u0|·R/Δt de las dos primeras muestras); el resumen del globo añade la velocidad superficial del subpunto. Oráculos verificados: 3,7018 km/s cerrados exactos en 10° ecuatoriales y meridianos (2R·sin5°/Δt), 0 con muestras idénticas, None sin paso válido o sin dos muestras, y preset ISS realista (7,165 km/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 178 (2026-12-12): Oleada 3 — B&B exacto hasta 560 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 540 a 560 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 560 tareas (BIG+S1+S2+557 rellenos imposibles) resuelta en 157081 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 177 (2026-12-12): Oleada 0/Workbench — tasa vertical GS (AE-UI-001)

- Helper puro `_station_vertical_rate_km_s` (diferencia finita de la componente vertical del alcance entre las dos primeras muestras, completando la terna N/E/U); el resumen del globo añade la tasa vertical con signo. Oráculos verificados: −3,0238 km/s cerrados exactos en cenit→lat30°, −8,2612 km/s cerrados en lat30°→60° (opuesto exacto de la tasa norte a esas latitudes), None sin paso válido, e identidad √(Nr²+Er²+Vr²)=|cuerda del alcance|/Δt exacta (0,0) en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 176 (2026-12-12): Oleada 3 — B&B exacto hasta 540 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 520 a 540 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 540 tareas (BIG+S1+S2+537 rellenos imposibles) resuelta en 146071 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 175 (2026-12-12): Oleada 0/Workbench — tasas N/E del alcance (AE-UI-001)

- Helpers puros `_station_north_rate_km_s` y `_station_east_rate_km_s` (diferencias finitas de las componentes norte/este del alcance entre las dos primeras muestras sobre el helper compartido de la capa 173); el resumen del globo añade ambas tasas con signo. Oráculos verificados: N=0/E=6,7883 km/s cerrados exactos en lat=30° lon −10°→10°, N=8,2612 km/s cerrado exacto en lat 30°→60°, None sin paso válido o en un polo, y preset ISS realista (−1,97/+7,37 km/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 174 (2026-12-12): Oleada 3 — B&B exacto hasta 520 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 500 a 520 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 520 tareas (BIG+S1+S2+517 rellenos imposibles) resuelta en 135461 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 173 (2026-12-12): Oleada 0/Workbench — componentes N/E del alcance (AE-UI-001)

- Helpers puros `_station_range_components_km` ((norte, este) del alcance en km, None en un polo), `_station_north_range_km` y `_station_east_range_km`; `_station_azimuth_deg` y `_station_horizontal_distance_km` se refactorizan sobre el primero sin cambio (regresión cubierta por los tests de las capas 119/123/169 y verificación de acimut ISS idéntico a 330,23°); el resumen del globo añade el alcance N/E con signo de la cabeza. Oráculos verificados: N=3385,5 km/E=0 exactos a lat=30°/lon=0°, E=1018,25 km cerrado a lon=10°, N=−3385,5 km al sur, None en el polo, hipotenusa N/E = distancia horizontal en el preset ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 172 (2026-12-12): Oleada 3 — B&B exacto hasta 500 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 480 a 500 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 500 tareas (BIG+S1+S2+497 rellenos imposibles) resuelta en 125251 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 171 (2026-12-12): Oleada 0/Workbench — altura vertical GS (AE-UI-001)

- Helper puro `_station_vertical_range_km` (componente del alcance a lo largo de la vertical local: (r·(u·s)−R)/1000, con signo); el resumen del globo añade la altura vertical GS de la cabeza. Oráculos verificados: 400 km exactos en el cenit, −507,14 km cerrados a lat=30° y −13142 km en el antipodal, e identidad vertical²+horizontal²=alcance² exacta (0,0) en el preset ISS (239,57/1528,41/1547,07 km). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 170 (2026-12-12): Oleada 3 — B&B exacto hasta 480 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 460 a 480 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 480 tareas (BIG+S1+S2+477 rellenos imposibles) resuelta en 115441 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 169 (2026-12-12): Oleada 0/Workbench — distancia horizontal y cenital GS (AE-UI-001)

- Helpers puros `_station_horizontal_distance_km` (norma de las componentes norte/este del alcance; 0 en el cenit, None en un polo) y `_station_zenith_angle_deg` (90°−elevación); el resumen del globo añade la distancia horizontal GS y el ángulo cenital de la cabeza. Oráculos verificados: 3385,5 km exactos a lat=30°/lon=0° (r·sin30°) y 3535,31 km cerrados con componente este a lon=10°, 0 en el cenit y None en el polo, cenital 0° cenital y 98,52° exactos a lat=30°, y preset ISS realista (1528 km, cenital 81,1°). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 168 (2026-12-12): Oleada 3 — B&B exacto hasta 460 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 440 a 460 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 460 tareas (BIG+S1+S2+457 rellenos imposibles) resuelta en 106031 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 167 (2026-12-12): Oleada 0/Workbench — tasas central y de margen (AE-UI-001)

- Helpers puros `_central_angle_rate_deg_s` y `_horizon_margin_rate_deg_s` por diferencia finita entre las dos primeras muestras (esta última con el radio de cada muestra); el resumen del globo añade ambas tasas con signo. Oráculos verificados: ±10/300 °/s exactos en el sintético ecuatorial (ψ 0°→10° y reverso, margen opuesto exacto a radio constante), None sin paso válido o sin dos muestras, y preset ISS realista (ψ +0,0029 °/s alejándose en ángulo central, margen −0,0028 °/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 166 (2026-12-12): Oleada 3 — B&B exacto hasta 440 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 420 a 440 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 440 tareas (BIG+S1+S2+437 rellenos imposibles) resuelta en 97021 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 165 (2026-12-12): Oleada 0/Workbench — ángulo central y margen al horizonte (AE-UI-001)

- Helpers puros `_central_angle_deg` (acos del producto escalar entre direcciones unidad) y `_horizon_margin_deg` (ψ_hor−ψ con ψ_hor=acos(R/r), positivo sobre el horizonte geométrico); el resumen del globo añade el ángulo central GS de la cabeza y su margen al horizonte. Oráculos verificados: ψ sintético exacto a 30°/0°/180°, horizonte acos(6371/6771)=19,7926° exacto a r=6771 km con márgenes cenital/+19,79° y a 30°/−10,21° exactos, None con r≤0, y preset ISS consistente (margen +7,10° con elevación +8,91°, mismos signos). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 164 (2026-12-12): Oleada 3 — B&B exacto hasta 420 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 400 a 420 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 420 tareas (BIG+S1+S2+417 rellenos imposibles) resuelta en 88411 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 163 (2026-12-12): Oleada 0/Workbench — tasa de elevación GS (AE-UI-001)

- Helper puro `_station_elevation_rate_deg_s` (diferencia finita de la elevación GS entre las dos primeras muestras); el resumen del globo añade la tasa de elevación con signo. Oráculos verificados: tasas cerradas exactas en sintéticos (lat 30°→60° sobre el ecuador de la estación: −0,061543 °/s por alejamiento; cenit→10°: −0,252725 °/s), None sin paso válido o sin dos muestras, y preset ISS realista (−0,0043 °/s, cerca del máximo de elevación del pase). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 162 (2026-12-12): Oleada 3 — B&B exacto hasta 400 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 380 a 400 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 400 tareas (BIG+S1+S2+397 rellenos imposibles) resuelta en 80201 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 161 (2026-12-12): Oleada 0/Workbench — tasa de acimut GS (AE-UI-001)

- Helper puro `_station_azimuth_rate_deg_s` (diferencia finita del acimut GS entre las dos primeras muestras, wrap a [−180,180), None si el acimut es indefinido en alguna); el resumen del globo añade la tasa de acimut con signo. Oráculos verificados: tasas cerradas exactas en sintéticos a lat=30° (lon −10°→10°: 0,111597 °/s; cruce por el norte −2°→2°: 0,023061 °/s), None sin paso válido o en el cenit, y preset ISS realista (0,3097 °/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 160 (2026-12-12): Oleada 3 — B&B exacto hasta 380 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 360 a 380 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 380 tareas (BIG+S1+S2+377 rellenos imposibles) resuelta en 72391 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 159 (2026-12-12): Oleada 0/Workbench — tasa del argumento de latitud (AE-UI-001)

- Helper puro `_argument_of_latitude_rate_deg_s` (diferencia finita de u entre las dos primeras muestras con la base nodal fija de la trayectoria completa, wrap en la diferencia); el resumen del globo añade la tasa del argumento de latitud sin guarda de excentricidad. Oráculos verificados: 10/300 °/s exactos en la inclinada sintética (u=310°→320°) y cruzando el nodo ascendente (350°→0°), None sin nodo o sin paso válido, y preset ISS realista (0,0647 °/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 158 (2026-12-12): Oleada 3 — B&B exacto hasta 360 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 340 a 360 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 360 tareas (BIG+S1+S2+357 rellenos imposibles) resuelta en 64981 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 157 (2026-12-12): Oleada 0/Workbench — tasa de anomalía excéntrica (AE-UI-001)

- Helper puro `_eccentric_anomaly_rate_deg_s` (diferencia finita de E entre las dos primeras muestras con perigeo, normal y e por extremos fijos, wrap en la diferencia); el resumen del globo la muestra solo con e≥0,01. Oráculos verificados: tasas cerradas exactas en el sintético excéntrico (ν=80°→90°: 0,032104 °/s; wrap 350°→0°: 0,027240 °/s), None sin paso válido o sin dos muestras, y preset ISS realista (0,0647 °/s, oculta por e<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 156 (2026-12-12): Oleada 3 — B&B exacto hasta 340 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 320 a 340 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 340 tareas (BIG+S1+S2+337 rellenos imposibles) resuelta en 57971 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 155 (2026-12-12): Oleada 0/Workbench — anomalía excéntrica (AE-UI-001)

- Helper puro `_eccentric_anomaly_deg` (E de la cabeza desde ν por muestras y e por extremos), con la conversión ν→E extraída a `_eccentric_anomaly_from_nu_deg` (`_mean_anomaly_from_nu_deg` se refactoriza sobre ella sin cambio, cubierto por los tests de las capas 126/153); el resumen del globo la muestra solo con e≥0,01. Oráculos verificados: E sintética exacta a ν=90° (78,463°), 180° en el apogeo y ≡0 en el perigeo, identidad M refactorizada contra la cerrada de la capa 126, None sin muestra válida, y preset ISS definida (≈11,3°, oculta por e<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 154 (2026-12-12): Oleada 3 — B&B exacto hasta 320 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 300 a 320 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 320 tareas (BIG+S1+S2+317 rellenos imposibles) resuelta en 51361 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 153 (2026-12-12): Oleada 0/Workbench — tasa de anomalía media (AE-UI-001)

- Helper puro `_mean_anomaly_rate_deg_s` (diferencia finita de M entre las dos primeras muestras con perigeo, normal y e por extremos fijos, wrap en la diferencia), con la conversión ν→M extraída a `_mean_anomaly_from_nu_deg` (`_mean_anomaly_deg` se refactoriza sobre ella sin cambio, cubierto por el test de la capa 126); el resumen del globo la muestra solo con e≥0,01. Oráculos verificados: tasas cerradas exactas en el sintético excéntrico (ν=80°→90°: 0,030298 °/s; wrap 350°→0°: 0,021810 °/s), identidad del refactor con la M de la capa 126, None sin paso válido, y preset ISS realista (0,0646 °/s, oculta por e<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 152 (2026-12-12): Oleada 3 — B&B exacto hasta 300 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 280 a 300 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 300 tareas (BIG+S1+S2+297 rellenos imposibles) resuelta en 45151 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 151 (2026-12-12): Oleada 0/Workbench — tasa de anomalía verdadera (AE-UI-001)

- Helper puro `_true_anomaly_rate_deg_s` (diferencia finita de ν entre las dos primeras muestras con el perigeo por muestras y la normal fijos, wrap a [−180,180)); el resumen del globo la muestra solo con e≥0,01. Oráculos verificados: 10/300 °/s exactos en el sintético excéntrico (ν=80°→90°) y cruzando el perigeo (350°→0°), None sin paso válido o sin dos muestras, y preset ISS realista (0,0647 °/s, oculta en pantalla por e=0,0015<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 150 (2026-12-12): Oleada 3 — B&B exacto hasta 280 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 260 a 280 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 280 tareas (BIG+S1+S2+277 rellenos imposibles) resuelta en 39341 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 149 (2026-12-12): Oleada 0/Workbench — semieje menor y foco (AE-UI-001)

- Helpers puros `_semiminor_axis_km` (a·√(1−e²)) y `_focus_offset_km` (c=a·e) con a/e por radios extremos; el resumen del globo añade semieje menor y desplazamiento focal por muestras. Oráculos verificados: b=8818,16 km y c=1800 km exactos en el sintético a=9000/e=0,2, circular b=r/c=0 exactos, None sin radios, y preset ISS casi circular (b=6794,93 km, c=10,27 km). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 148 (2026-12-12): Oleada 3 — B&B exacto hasta 260 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 240 a 260 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 260 tareas (BIG+S1+S2+257 rellenos imposibles) resuelta en 33931 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 147 (2026-12-12): Oleada 0/Workbench — velocidades circular y de escape (AE-UI-001)

- Helpers puros `_circular_speed_km_s` (√(μ/r)) y `_escape_speed_km_s` (√(2μ/r)) en la cabeza, con μ de los presets del panel; el resumen del globo añade ambas como referencia junto a la vis-viva. Oráculos verificados: valores cerrados exactos a r=6771 km (7,6726 y 10,8507 km/s, razón √2 exacta), None con r≤0 o μ≤0, y preset ISS realista (7,665/10,840 km/s a la cabeza). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 146 (2026-12-12): Oleada 3 — B&B exacto hasta 240 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 220 a 240 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 240 tareas (BIG+S1+S2+237 rellenos imposibles) resuelta en 28921 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 145 (2026-12-12): Oleada 0/Workbench — semilato recto (AE-UI-001)

- Helper puro `_semilatus_rectum_km` (p=h²/μ con el |h| por cuerda de la primera muestra y μ de los presets del panel; sesgo de cuerda declarado: en circular constante vale r·(sinΔ/Δ)²); el resumen del globo añade el semilato recto estimado. Oráculos verificados: valor cerrado exacto r·(sinΔ/Δ)²=6514,2 km en el circular consistente con Kepler (Δ=19,478° a 300 s), None sin |h| o con μ≤0, y preset ISS a 3,8% del semieje por muestras (6535,8 frente a 6794,9 km), coherente con el factor de cuerda. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 144 (2026-12-12): Oleada 3 — B&B exacto hasta 220 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 200 a 220 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 220 tareas (BIG+S1+S2+217 rellenos imposibles) resuelta en 24311 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 143 (2026-12-12): Oleada 0/Workbench — vis-viva y energía orbital (AE-UI-001)

- Helpers puros `_vis_viva_speed_km_s` (√(μ(2/r−1/a)) en la cabeza con a por muestras y μ de los presets del panel) y `_specific_orbital_energy_km2s2` (−μ/(2a)); el resumen del globo añade la velocidad vis-viva y la energía orbital específica. Oráculos verificados: circular exacta √(μ/6771)=7,6726 km/s, perigeo elíptico cerrado exacto (8,1507 km/s con a=9000/r=7200), energía circular cerrada exacta, None sin semieje válido, y preset ISS consistente (vis-viva 7,6703 frente a cuerda 7,6311 km/s, desvío 0,5%; identidad ε=v²/2−μ/r a 4e-15). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 142 (2026-12-12): Oleada 3 — B&B exacto hasta 200 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 180 a 200 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 200 tareas (BIG+S1+S2+197 rellenos imposibles) resuelta en 20101 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 141 (2026-12-12): Oleada 0/Workbench — periodo kepleriano (AE-UI-001)

- Helper puro `_kepler_period_s` (2π√(a³/μ) con a el semieje por muestras y μ=398600,4418 km³/s², el de los presets de μ del propio panel); el resumen del globo añade el periodo kepleriano en minutos. Oráculos verificados: valor cerrado exacto a a=6771 km (5544,9 s), None sin semieje positivo o con μ≤0, y consistencia con el periodo por muestras en el preset ISS a 0,025% (5574,3 s frente a 5575,7 s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 140 (2026-12-12): Oleada 3 — B&B exacto hasta 180 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 160 a 180 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 180 tareas (BIG+S1+S2+177 rellenos imposibles) resuelta en 16291 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 139 (2026-12-12): Oleada 0/Workbench — tasas del subpunto (AE-UI-001)

- Helper puro `_subpoint_rates_deg_s` ((dlat/dt, dlon/dt) por diferencia finita hacia adelante entre las dos primeras muestras, dlon con wrap a [−180,180) y sin sentido junto a los polos, declarado en el docstring); el resumen del globo añade las tasas en °/min. Oráculos verificados: dlat cerrada exacta en la inclinada de 10°, (0, 2,0°/min) exactos en ecuatorial, +0,4°/min exactos cruzando el antimeridiano (179°→−179°), None sin paso válido o sin dos muestras, y preset ISS realista (−1,18/+5,61 °/min). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 138 (2026-12-12): Oleada 3 — B&B exacto hasta 160 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 140 a 160 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 160 tareas (BIG+S1+S2+157 rellenos imposibles) resuelta en 12881 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 137 (2026-12-12): Oleada 0/Workbench — radio angular terrestre y elevación solar (AE-UI-001)

- Helpers puros `_earth_angular_radius_deg` (asin(R/r) desde la cabeza) y `_satellite_sun_elevation_deg` (asin(u·s) sobre el horizonte local de la cabeza); el resumen del globo añade el radio angular terrestre aparente y la elevación solar del satélite. Oráculos verificados: 70,2074° exactos a r=6771 km y 90° en superficie, elevaciones solares ±90°/0° exactas (cenit/rasante/nadir) y None con r≤0 o Sol nulo, y preset ISS realista (radio angular 69,9°, elevación solar −10,0° bajo el horizonte local sin eclipse, consistente con el flag). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 136 (2026-12-12): Oleada 3 — B&B exacto hasta 140 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 120 a 140 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 140 tareas (BIG+S1+S2+137 rellenos imposibles) resuelta en 9871 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 135 (2026-12-12): Oleada 0/Workbench — elevación y velocidad radial GS (AE-UI-001)

- Helper puro `_station_range_rate_km_s` ((alcance1−alcance0)/Δt del primer intervalo; media del intervalo por muestras) y línea de elevación de la cabeza con el `_elevation_deg` existente; el resumen del globo añade la elevación GS con signo y la velocidad radial GS de la cabeza. Oráculos verificados: 0,3333 km/s exactos en radial saliente cenital, (r1−400)/300 cerrado exacto en cenit→10° (2,7091 km/s), None sin paso válido o sin dos muestras, elevación cenital 90° exacta y preset ISS realista (elevación 8,9°, velocidad radial GS 0,32 km/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 134 (2026-12-12): Oleada 3 — B&B exacto hasta 120 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 100 a 120 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 120 tareas (BIG+S1+S2+117 rellenos imposibles) resuelta en 7261 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 133 (2026-12-12): Oleada 0/Workbench — velocidad radial/transversal (AE-UI-001)

- Helper puro `_head_radial_transverse_km_s` (componentes paralela/perpendicular a u0 de la cuerda del primer intervalo divididas por el paso; dirección media del intervalo, misma convención declarada que el ángulo de vuelo por cuerda); el resumen del globo añade Vr/Vt por cuerda de la cabeza. Oráculos verificados: vr/vt circulares cerrados exactos (r(cos10°−1)/Δt y r·sin10°/Δt), radial saliente (0,333 km/s, 0) exacto, None sin paso válido o sin dos muestras, identidad vr²+vt²=|v|² a 2e-14 en el preset ISS (vr=−1,28 km/s media del intervalo de 300 s, vt=7,52 km/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 132 (2026-12-12): Oleada 0/Workbench — ángulo de vuelo y subsolar (AE-UI-001)

- Helpers puros `_flight_path_angle_deg` (asin((v·u0)/|v|) con v la cuerda del primer intervalo; dirección media del intervalo, declarada: en circular constante vale −Δ/2 frente a la instantánea 0) y `_subsolar_label` (lat/lon del punto subsolar normalizado); el resumen del globo añade el ángulo de vuelo por cuerda y el punto subsolar. Oráculos verificados: −5° exacto en circular de paso 10°, ±90° exactos en radial saliente/entrante, None con cuerda nula o sin muestras, subsolar sintético 0°/90° N/90° S exacto y preset ISS realista (vuelo −9,67° por cuerda, subsolar 23,4° S). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 131 (2026-12-12): Oleada 0/Workbench — tiempos al apogeo (AE-UI-001)

- Helpers puros `_time_to_apogee_s` (((180−M) mod 360)/360·periodo) y `_time_since_apogee_s` (((M−180) mod 360)/360·periodo), con la tasa angular media por muestras; el resumen del globo los muestra solo con e≥0,01. Oráculos verificados: 0/0 en el apogeo (ν=180°), medio periodo exacto al/desde el apogeo desde el perigeo (ν=0°), suma al+desde = periodo exacta a ν=90° y en el preset ISS, y None sin paso o sin muestra válida. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 130 (2026-12-12): Oleada 3 — B&B exacto hasta 100 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 80 a 100 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 100 tareas (BIG+S1+S2+97 rellenos imposibles) resuelta en 5051 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 129 (2026-12-12): Oleada 0/Workbench — tiempos a eventos orbitales (AE-UI-001)

- Helpers puros `_time_to_descending_node_s` (((180−u) mod 360)/360·periodo) y `_time_to_perigee_s` ((periodo−tiempo desde perigeo) mod periodo), ambos con la tasa angular media por muestras; el resumen del globo añade el tiempo estimado al próximo nodo descendente y, solo con e≥0,01, el tiempo estimado hasta el próximo perigeo. Oráculos verificados: 6900 s exactos al descendente con u=310° (10°/300 s) y ≈0 en el propio nodo descendente, medio periodo exacto hasta el perigeo desde el apogeo y ≈0 en el perigeo, None sin cruce/paso, y preset ISS realista (descendente en ≈1309 s dentro del periodo). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 128 (2026-12-12): Oleada 3 — B&B exacto hasta 80 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 60 a 80 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 80 tareas (BIG+S1+S2+77 rellenos imposibles) resuelta en 3241 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 127 (2026-12-12): Oleada 0/Workbench — rev/día y tiempo desde el perigeo (AE-UI-001)

- Helpers puros `_revolutions_per_day` (86400/periodo medio) y `_time_since_perigee_s` ((M mod 360)/360·periodo, estimación con tasa angular media); el resumen del globo añade las revoluciones/día y, solo con e≥0,01, el tiempo estimado desde el último perigeo. Oráculos verificados: 8,0 rev/día exactos en el circular de 10°/300 s, identidad t=(M/360)·periodo a ν=90° y t=periodo/2 exacto a ν=180°, None sin paso, y preset ISS realista (15,496 rev/día; tiempo desde perigeo definido pero oculto por e=0,0015<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 126 (2026-12-12): Oleada 0/Workbench — anomalía media (AE-UI-001)

- Helper puro `_mean_anomaly_deg` (E=atan2(√(1−e²)·sinν, e+cosν) y M=E−e·sinE desde ν por muestras y e por extremos); el resumen del globo la muestra solo con e≥0,01, junto a ω/ν. Oráculos verificados: M sintético exacto a ν=90° (67,2354°), ≡0 en el perigeo y 180° en el apogeo con e=0,2 por extremos exacto, None sin muestra válida, y preset ISS con M definida (≈11,3°, oculta en pantalla por e=0,0015<0,01). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 125 (2026-12-12): Oleada 0/Workbench — tiempo al nodo y momento angular (AE-UI-001)

- Helpers puros `_time_to_ascending_node_s` (((360−u) mod 360)/360·periodo medio; estimación por muestras con tasa angular media, no predicción de efemérides) y `_head_angular_momentum_km2s` (|p0×p1|/Δt de la primera cuerda); el resumen del globo añade el tiempo estimado al próximo nodo ascendente y |h| de la cabeza. Oráculos verificados: 1500 s exactos en el sintético con u=310° (10°/300 s) y ≈0 en el nodo, None sin cruce ascendente o sin paso, |h| circular exacto r²·sin10°/Δt y None sin paso válido, y preset ISS realista (nodo en ≈4097 s dentro del periodo, |h|≈51041 km²/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 124 (2026-12-12): Oleada 0/Workbench — longitud de trayectoria y semieje (AE-UI-001)

- Helpers puros `_track_arc_length_km` (suma de cuerdas entre muestras consecutivas con los radios de cada muestra) y `_semimajor_axis_km` ((rmin+rmax)/2 por muestras); el resumen del globo añade la longitud de trayectoria y el semieje aproximado. Oráculos verificados: arco circular exacto (17 cuerdas de 10° a r=6771 km), radial telescópico de 250 km exacto, semieje sintético 6835,5 km exacto, None sin muestras o con radios desalineados, y preset ISS realista (41160 km en 18 intervalos, semieje por muestras 6794,9 km entre el perigeo y el apogeo por muestras). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 123 (2026-12-12): Oleada 0/Workbench — acimut GS y margen de sombra (AE-UI-001)

- Helpers puros `_station_azimuth_deg` (acimut desde el norte horario de la cabeza vista desde la estación; None en el cenit o en un polo) y `_eclipse_margin_deg` (ρ−α al borde de la sombra cilíndrica, positivo dentro); el resumen del globo añade el acimut GS y el margen de sombra de la cabeza. Oráculos verificados: acimut sintético exacto a 0°/90°/180° (norte/este/sur) con None cenital y polar, márgenes sintéticos exactos ρ=70,2074°/ρ−180/ρ−90 y None con r=0, y preset ISS (acimut 330,2°, margen −10,1° fuera de sombra, consistente con el flag de eclipse de la cabeza). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 122 (2026-12-12): Oleada 0/Workbench — argumento del perigeo y anomalía verdadera (AE-UI-001)

- Helpers puros `_node_basis` (nodo ascendente + e2 prograde; `_argument_of_latitude` se refactoriza sobre él sin cambio) y `_perigee_angles_deg` (ω desde el nodo a la muestra de radio mínimo y ν prograde desde ahí a la cabeza, con n×p); el resumen del globo muestra ω/ν solo si la excentricidad por muestras es ≥0,01 (guarda de presentación: por debajo el perigeo por muestras está mal condicionado; el preset ISS, e=0,0015, no lo muestra). Oráculos verificados: sintético excéntrico (e=0,2) con ω=30°/ν=180° exactos y cabeza-en-perigeo con ν≡0, identidad ω+ν≡u a 0 (módulo 360°) en sintéticos y a 1,6e-5° en el preset ISS casi coplanar, y None sin base o con radios desalineados. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 121 (2026-12-12): Oleada 0/Workbench — beta, AR del nodo y alcance GS (AE-UI-001)

- Helpers puros `_beta_angle_deg` (asin(n·s), ángulo del Sol sobre el plano orbital con la normal orientada al movimiento), `_raan_deg` (atan2 del nodo ascendente en [0,360)) y `_station_range_km` (|r·u − R·s| de la cabeza a la estación); el resumen en pantalla del globo añade beta, AR del nodo y alcance inclinado a la estación. Oráculos verificados: beta sintético exacto a 0°/38,4° (=90°−inclinación)/90°, RAAN sintética exacta a 40° tras rotar el plano y None sin nodo, alcance cenital 400 km y antipodal 13142 km exactos, y preset ISS realista (beta −31,4°, RAAN 247,2° ≡ 112,8° O del nodo, alcance 1547 km ≥ altitud). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 120 (2026-12-12): Oleada 0/Workbench — inclinación y extremos orbitales (AE-UI-001)

- Helpers puros `_orbit_normal`/`_inclination_deg` (normal del plano desde el primer par no colineal, orientada al movimiento) y `_altitude_extremes` (perigeo/apogeo en km y excentricidad (rmax−rmin)/(rmax+rmin) desde los radios de la trayectoria); el widget marca perigeo (secundario) y apogeo (acento) sobre la trayectoria y añade al resumen la inclinación y los extremos con excentricidad. Oráculos verificados: inclinación sintética exacta a 51,6° y retrógrada a 128,4°, extremos sintéticos exactos (400/529 km, e=0,009436) y preset ISS realista (51,62°, 413,7/434,2 km, e=0,0015). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 119 (2026-12-12): Oleada 0/Workbench — cobertura de estación y argumento de latitud (AE-UI-001)

- Helpers puros `_argument_of_latitude` (ángulo de la cabeza desde el nodo ascendente dentro del plano orbital, con base prograde tomada del par que cruza el nodo —la primera versión espejaba el signo y el humo la cazó—) y círculo de cobertura de la estación terrena (`_station_cap_points` sobre `_cap_boundary` con el cosψ de la cabeza), dibujado en discontinua; el resumen en pantalla añade el argumento de latitud de la cabeza. Oráculos verificados: argumento sintético exacto a 310° (cabeza 50° antes del nodo), cap de estación con dot=cosψ a 1e-16 sobre el preset, y argumento ISS ≈95,5°. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 118 (2026-12-12): Oleada 0/Workbench — nodo descendente, vértice y periodo (AE-UI-001)

- Helpers puros `_equator_crossing_unit` (cruce ecuatorial ascendente/descendente por bisección slerp; `_ascending_node_unit` se refactoriza sobre él sin cambio), `_vertex_latitude` (extremo de latitud refinado por búsqueda ternaria sobre slerp entre vecinos) y `_orbit_period_s` (periodo desde el paso angular medio); el widget marca el nodo descendente con un círculo, añade al resumen su lat/lon junto al ascendente, la latitud extrema y el periodo estimado en minutos. Oráculos verificados: nodos sintéticos exactos en (1,0,0)/(−1,0,0), vértice sintético a 51,6°, periodo circular exacto (10800 s a paso 10°/300 s) y preset ISS (nodo descendente real, |lat máx|≈51,6°, periodo ≈92,9 min). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 117 (2026-12-12): Oleada 0/Workbench — nodo ascendente y altitud/velocidad (AE-UI-001)

- Helpers puros `_ascending_node_unit` (primer cruce ecuatorial ascendente refinado por bisección sobre slerp) y `_head_altitude_speed` (altitud de la cabeza y velocidad-cuerda entre las dos primeras muestras con el paso conocido); el widget marca el nodo ascendente con una cruz de acento cuando está en el frente y añade al resumen en pantalla sus lat/lon y la lectura altitud/velocidad de cabeza. Oráculos verificados: nodo sintético exacto en (1,0,0) con z<1e-12, solo-descendente sin nodo, velocidad-cuerda circular exacta (2r·sin(5°)/Δt) y preset ISS con nodo real (z≈0, altitud 414 km, 7,63 km/s). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 116 (2026-12-12): Oleada 3 — B&B exacto hasta 60 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 40 a 60 conservando cotas de capacidad, memoización por dominancia de estados, poda de empates y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculo verificado: instancia estructurada de 56 tareas (BIG+S1+S2+53 rellenos imposibles) resuelta en 1597 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); las instancias aleatorias duras siguen declaradas UNSUPPORTED por presupuesto cuando no se pueden explotar. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 115 (2026-12-12): Oleada 0/Workbench — crepúsculo y rumbo en el globo (AE-UI-001)

- Helpers puros `_sun_elevation_circle` (círculo a elevación solar dada; el terminador de la capa 49 se refactor.tagiza sobre él con elevación 0 e idénticos puntos) y `_head_tangent` (tangente unitaria en cabeza perpendicular al radio). El widget dibuja la banda crepuscular a −6° en punteado fino y una flecha de rumbo desde la cabeza de la trayectoria. Oráculos verificados: puntos crepusculares con dot(p,sol)=sin(−6°) a 1e-16 y norma 1, terminador como caso elevación 0 idéntico al helper, y tangente preset exactamente perpendicular al radio de la cabeza. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 114 (2026-12-12): Oleada 0/Workbench — próximo pase y subpunto en el globo (AE-UI-001)

- Helpers puros `_next_pass_line` (en curso hasta t1 / en t0 / sin pases, desde las ventanas de visibilidad) y `_subpoint_label` (lat/lon del subpunto de la cabeza formateados con hemisferios); el widget los añade al resumen en pantalla junto a pases, sombra, declinación e intervalos de eclipse. Oráculos verificados: formatos exactos sobre sintéticos (cenit 90°, ecuador, oeste 90°) y preset ISS (próximo pase en curso hasta ~419 s, subpunto 51,3° N 14,0° O). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 113 (2026-12-12): Oleada 3 — B&B con memoización hasta 40 tareas (AE-GND-001)

- El B&B con deadlines incorpora memoización por dominancia de estados (mismo conjunto restante, libres de estación/satélite componentwise menores o iguales, objetivo y prefijo lexicográfico no peores) además de las cotas de capacidad de la capa 99; el límite de tareas exactas sube de 30 a 40 con la misma guarda de presupuesto de nodos (UNSUPPORTED fail-closed, nunca un subóptimo como óptimo). Oráculos verificados: instancia estructurada de 36 tareas resuelta en 667 nodos con el óptimo conocido (S1+S2, 20 bits); instancia aleatoria de 24 que excede el presupuesto y se declara UNSUPPORTED; la corrección frente a fuerza bruta en instancias pequeñas sigue cubierta por las suites de las capas 83/99. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 112 (2026-12-12): Oleada 3 — B&B exacto hasta 30 tareas (AE-GND-001)

- El límite de tareas del óptimo exacto con deadlines sube de 20 a 30 conservando las cotas de capacidad por ventana, la poda de empates por prefijo lexicográfico, las heurísticas iniciales y la guarda de presupuesto de nodos (UNSUPPORTED fail-closed si se excede, nunca un subóptimo presentado como óptimo). Oráculos verificados: instancia estructurada de 26 tareas (BIG+S1+S2+23 rellenos imposibles) resuelta en 352 nodos con el óptimo conocido (S1=10, S2=20, 20 bits); instancia aleatoria de 24 tareas que excede el presupuesto y se declara UNSUPPORTED en vez de devolver un subóptimo. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 111 (2026-12-12): Oleada 0/Workbench — intervalos de eclipse en el globo (AE-UI-001)

- Helper puro `_eclipse_intervals` (rachas de sombra por muestra como intervalos [inicio, fin) en índices); el widget marca con cruces la entrada/salida de cada intervalo sobre la trayectoria en sombra y añade al resumen en pantalla la línea de intervalos de eclipse (con el instante de inicio en s si la trayectoria es el preset con paso conocido; sin paso para trayectorias cargadas). Oráculos verificados: intervalos sintéticos exactos (incluidos vacío y todo-sombra) y preset ISS con un único intervalo (muestras 1–7, 7/19 en sombra). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 110 (2026-12-12): Oleada 0/Workbench — plano orbital y subsolar en el globo (AE-UI-001)

- Helpers puros `_orbit_plane_points` (círculo del plano orbital desde los dos primeros puntos no colineales de la trayectoria, base ortonormal) y `_solar_declination_deg`; el widget dibuja el plano orbital en discontinua, el punto subsolar cuando está en el frente y añade la declinación solar como tercera línea del resumen en pantalla. Oráculos verificados: todos los puntos del plano sintético cumplen dot(p,n)=0 a 5e-17 y |p|=1; declinación del preset −23,44° (correcta para el epoch del TLE); plano ISS con 37 puntos. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 109 (2026-12-12): Oleada 2 — coeficientes laterales h(T)/ε(T) (AE-THM-001)

- Las entradas laterales de convección y radiación (estacionario y transitorio) aceptan un quinto elemento opcional: exponente de la ley de potencias h_i(T)=h_i·(T/Tinf)^n (radiación: ε_i(T)=ε_i·(T/Tsur)^n sobre el coeficiente linealizado), evaluado con la temperatura media del segmento (Picard en estacionario, paso anterior en transitorio); exponente 0 reproduce el caso constante y se exige referencia >0 si n>0. Oráculos verificados: reducción 1D con h(T) contra la raíz por bisección del balance en la cara (316,515139 K), equivalencia exp=0↔constante, balance global con h(T) variable por segmento y equilibrio transitorio→estacionario <1e-5. AE-THM-001 sigue IMPLEMENTADO (básico): otras dependencias funcionales no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 108 (2026-12-12): Oleada 2 — coeficientes laterales por segmento (AE-THM-001)

- Las entradas laterales de convección y radiación (estacionario y transitorio) aceptan una tupla opcional de coeficientes por segmento de arista (h_i o ε_i; la forma escalar sigue siendo válida y equivale a repetir el valor): la matriz consistente y las cargas se aplican segmento a segmento, y la radiación usa el ε_i de cada segmento en Picard/semiimplícita. Oráculos verificados: equivalencia exacta uniforme↔por-segmento en estacionario, balance global con h/ε variables por segmento, equilibrio transitorio→estacionario con h variable (200/0/200) a <1e-5 y parche uniforme con ε variable inalterado. AE-THM-001 sigue IMPLEMENTADO (básico): coeficientes constantes por segmento (sin dependencia de T). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 107 (2026-12-12): Oleada 2 — radiación lateral transitoria (AE-THM-001)

- Radiación lateral por arista en `fem_thermal_plate_2d_transient`: segmentos con h_rad semiimplícita por paso (media del segmento en el paso anterior), matriz consistente de segmento añadida por paso y carga h_rad·L·t·Tsur/2 por nodo; reacciones finales del sistema linealizado completo (S+Hrad)·T−load_r, consistentes con el estacionario de la capa 106. Oráculos verificados: equilibrio transitorio→estacionario con convección+radiación laterales y generación a <1e-5 (120000 s), balance final Σreacciones+generación = conv_out+rad_linealizada a 1e-6, y parche uniforme a 350 K inalterado con radiación en las cuatro aristas. AE-THM-001 sigue IMPLEMENTADO (básico): coeficientes laterales uniformes por arista. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 106 (2026-12-12): Oleada 2 — BC laterales continuas en placa 2D (AE-THM-001)

- BC laterales por arista en el estacionario: convección distribuida con matriz consistente de segmento (h·L·t/6)[[2,1],[1,2]] y carga h·L·t·Tinf/2 por nodo, radiación lateral con h_rad de Picard por segmento (temperatura media del segmento); en el transitorio, convección lateral con la misma matriz. Las reacciones en Dirichlet se calculan del sistema linealizado final completo (S+Hrad)·T−load_r, con lo que el balance Σreacciones+generación = conv_out+rad_out linealizada cierra al dígito (incluye la corrección de signo de la salida radiativa en nodos Dirichlet y la activación de Picard también con solo radiación de arista). Oráculos verificados: reducción 1D exacta con convección lateral derecha (perfil lineal a Tcar=320 K), balance global con convección+radiación laterales y generación, y equilibrio transitorio→estacionario con convección lateral <1e-5. AE-THM-001 sigue IMPLEMENTADO (básico): la radiación lateral transitoria no está. Solvers con parámetros laterales en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 105 (2026-12-12): Oleada 3 — diagnóstico de observabilidad strapdown (AE-GNSS-001)

- 'strapdown_observability': propaga determinísticamente solo la covarianza 15D del EKF de la capa 104 (Φ/Q/Joseph idénticos, sin sorteos ni correcciones) sobre la nominal con sesgos iniciales y devuelve σ finales por bloque (posición, velocidad, actitud, sesgo accel, sesgo gyro), σθ inicial y bandera `attitude_observable` con el criterio declarado σθ_final<½·σθ_inicial en norma. Oráculos verificados: en estático sin excitación Var(θ)=Pθ0+Pbg0·T² exacta (0,304 rad a 60 s, no observable); rotando con accel los σθ x/y caen de 0,05 a ~0,014 rad (el criterio global ½ no se alcanza por el eje z, declarado en el resultado); sin fixes σθ crece sobre la inicial. AE-GNSS-001 sigue IMPLEMENTADO (básico). Solver 'ins_observability' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 104 (2026-12-12): Oleada 3 — EKF strapdown+GNSS con actitud 15D (AE-GNSS-001)

- 'strapdown_gnss_ekf_attitude': extiende el EKF 9D de la capa 103 a 15D [δpos, δvel, δθ, δb_accel, δb_gyro] con corrección de actitud q̂←q̂⊗exp(δθ) en los fixes GNSS, Φ con acoplamientos −R(q̂) (δvel←δb_accel), −R(q̂)[a_corr]× (δvel←δθ, signo fijado empíricamente contra la INS sola en el humo) y −[ω̂]×/＋I en δθ←δb_gyro, covarianzas extendidas con bloques de actitud y sesgo de gyro, y la misma secuencia de sorteos. Oráculos verificados: caso rotando con sesgos —posición 0,44 m frente a 43,9 m de la INS sola, actitud final 0,0289 rad frente a 0,0304 rad sin corregir (RMS 0,0255), sesgos a 0,031/0,0025— y caso sin sesgos ni ruido casi exacto. AE-GNSS-001 sigue IMPLEMENTADO (básico): la observabilidad de actitud depende de la excitación. Solver 'ins_strapdown_attitude' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 103 (2026-12-12): Oleada 3 — fusión strapdown+GNSS EKF 9D (AE-GNSS-001)

- 'strapdown_gnss_ekf': EKF error-state [δpos, δvel, δbias_accel] 9D sobre la mecanización strapdown (nominal con accel corregida del sesgo estimado; Φ=I+F·dt+½(F·dt)² con −R(q̂) en δvel←δbias y gradiente gravitatorio puntual si mu>0; fixes GNSS de posición con Joseph y la misma secuencia de sorteos gyro→accel→fix). La actitud nominal viene del gyro sin corrección (declarado). Oráculos verificados: caso rotando con sesgo (error final 0,31 m frente a 35,45 m de la INS sola, sesgo a 0,025 m/s²), órbita circular con gravedad (0,40 m frente a 190,8 m) y caso sin sesgos/ruido casi exacto. AE-GNSS-001 sigue IMPLEMENTADO (básico): la actitud no se corrige en la fusión. Solver 'ins_strapdown_gnss' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 102 (2026-12-12): Oleada 3 — mecanización strapdown INS (AE-GNSS-001)

- 'strapdown_ins_propagate': mecanización strapdown float con giro y aceleración constantes en ejes cuerpo (tramo único declarado): actitud por cuaternión renormalizado, aceleración de medida rotada a inercial con R(q) y gravedad puntual opcional −μr/|r|³. Oráculos analíticos verificados: cuerpo girando a ω constante con aceleración constante en cuerpo (posición inercial cerrada, acuerdo a 1e-4 m en 10 s), identidad sin giro (½at² exacto) y cuarto de órbita circular con gravedad (posición/velocidad analíticas a <5 m / 0,05 m/s). AE-GNSS-001 sigue IMPLEMENTADO (básico): la fusión strapdown+GNSS con error-state no está. Solver 'ins_strapdown' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 101 (2026-12-12): Oleada 0/Workbench — resumen pases/sombra en el globo (AE-UI-001)

- Helper puro `_pass_eclipse_summary`: líneas de resumen en pantalla con el número de pases GS sobre la estación y su elevación máxima entre ventanas, y la fracción de sombra de eclipse con conteo de muestras; el widget las dibuja en la esquina inferior y sustituyen a la lectura suelta de sombra de la capa 100. Oráculos verificados: formato exacto sobre entradas sintéticas (sin pases, cenit 90°, 2/3 en sombra) y preset ISS (1 pase, elev. máx 8,9°, sombra 0,37 con 7/19). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 100 (2026-12-12): Oleada 0/Workbench — sombra de eclipse en el globo (AE-UI-001)

- Helpers puros `_eclipse_flags`/`_eclipse_fraction`: sombra cilíndrica de la Tierra por muestra (dot(u,−sol) ≥ √(1−(R/r)²), r≤R como sombra) sobre la trayectoria SGP4 con la dirección solar del epoch del TLE; el widget la recomputa al cargar trayectoria y dibuja los arcos en sombra en gris con lectura de fracción en pantalla. Oráculos verificados: casos sintéticos anti-solar/solar/lateral exactos, borde a ±0,001 rad de asin(R/r) correcto, y preset ISS con 7/19 muestras en sombra (0,368). AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 99 (2026-12-12): Oleada 3 — B&B con cotas de capacidad hasta 20 tareas (AE-GND-001)

- 'contact_schedule_deadlines_optimal' reforzado: cota superior de completaciones por capacidad restante de ventanas (suma de los volúmenes menores que caben) y de bits por el mínimo entre volumen restante y capacidad, poda de empates por prefijo lexicográfico y heurística inicial por volumen; el límite de tareas exactas sube de 14 a 20 (presupuesto de nodos como guarda UNSUPPORTED). Oráculos verificados: instancia estructurada de 16 tareas resuelta en 137 nodos con el óptimo conocido (S1+S2, 20 bits) e instancia aleatoria de 12 tareas autoconsistente en 68527 nodos; la corrección frente a fuerza bruta en instancias pequeñas sigue cubierta por la suite de la capa 83. AE-GND-001 sigue IMPLEMENTADO (básico). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 98 (2026-12-12): Oleada 3 — tasas garantizadas GPS en DTN (AE-NET-001)

- 'dtn_guaranteed_rate_schedule': GPS fluido sobre un cuello de botella directo (ventanas no solapadas como datos): cada clase recibe servicio proporcional a su tasa garantizada en bps como peso mientras está pendiente (FIFO dentro de la clase), con llegadas y huecos entre ventanas; devuelve completions, servicio/tasa lograda por clase, makespan y bandera de sobrecompromiso cuando la suma de pesos activos supera la tasa de la ventana. Oráculos manuales verificados: reparto 10/90 a tasa 100 (gold acaba en 10, best en 11), llegada tardía (gold 20, best 21) y hueco entre ventanas (acaba en 25 con 15 s ocupados). AE-NET-001 sigue IMPLEMENTADO (básico): la garantía simultánea con Σ pesos > capacidad se marca, no se cumple. Solver 'dtn_guaranteed' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 97 (2026-12-12): Oleada 3 — QoS dinámico preemptivo DTN (AE-NET-001)

- 'dtn_preemptive_schedule': simulación por eventos con bundles que llegan en su instante listo sobre contactos dirigidos (serialización estación/satélite), preempción estricta por prioridad dentro del contacto (fragmentos con reanudación en el mismo u otro contacto directo), truncamiento al expirar el TTL y segments/deliveries/undelivered con hops por contacto. Modelo de un salto directo por bundle declarado (el ruteo multi-salto sigue en las capas 57/73); sin clases con garantía de tasa. Oráculos manuales verificados: HIGH (prioridad 10, listo en 10) segmenta LOW en [0,10]+[20,60] y acaba en 20; igual prioridad no preempta; expiración a los 15 s trunca a 15 bits; reanudación entre contactos acaba en 35 s. Solver 'dtn_preemptive' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 96 (2026-12-12): Oleada 3 — fading atmosférico Rytov declarado (AE-OPT-001)

- 'optical_atmospheric_fading': extinción Beer–Lambert con profundidad óptica como dato; turbulencia débil de onda plana (σR²=1,23·Cn²·k^(7/6)·L^(11/6), Cn²/L/λ como datos) con promediado de apertura de Andrews para onda esférica, amplitud logarítmica χ∼N(−σχ²,σχ²) y margen de desvanecimiento por disponibilidad (cuantil normal); bandera de régimen débil σR²<1. Modelo declarado, no validación con datos de campaña. Oráculos verificados a mano: extinción, Rytov, factor de apertura, scintilación y margen coinciden con el cálculo float independiente; cero exacto sin Cn² ni τ; régimen fuerte marcado con Cn²=1e-12. AE-OPT-001 sigue IMPLEMENTADO (básico). Solver 'pat_fading' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 95 (2026-12-12): Oleada 3 — dinámica temporal del lazo PAT (AE-OPT-001)

- 'optical_pat_tracking_dynamics': lazo de primer orden dest/dt = ωc·((d(t)+sesgo+ruido retenido por paso) − est) con ωc=2π·fc, perturbación suma de senoides (freq/amplitud/fase como datos), RK4 Decimal y semilla determinista; devuelve RMS/pico/amplitud estacionaria del residuo, estimación final y pérdida desde el RMS. Oráculos de función de transferencia verificados: decaimiento DC exp(−ωc·t), amplitud senoidal estacionaria A·ωd/√(ωd²+ωc²) a <1e-3 relativo, residuo estacionario −sesgo con sesgo constante y cero exacto sin perturbación ni ruido. AE-OPT-001 sigue IMPLEMENTADO (básico): queda el fading atmosférico. Solver 'pat_dynamics' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 94 (2026-12-12): Oleada 0/Workbench — ventanas de visibilidad en el globo (AE-UI-001)

- Helpers puros `_visibility_windows`/`_slerp_unit`/`_elevation_deg`: ventanas en las que el subpunto está sobre el horizonte de la estación con bordes refinados por bisección sobre slerp (objetivo cosψ medio), pico y elevación máxima; el widget las recomputa al cambiar estación/trayectoria, marca las muestras visibles y dibuja los arcos visibles sobre la trayectoria. Oráculos verificados: ventana sintética exacta contra ψ=arccos(Re/r) (1206,22–2393,78 s, pico a 90° en el cenit), estación antípoda sin ventanas, y preset Madrid con ventana desde t=0 sobre la trayectoria ISS. AE-UI-001 sigue PARCIAL: texturas/3D completo no. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 93 (2026-12-12): Oleada 2 — biblioteca de materiales con procedencia (AE-STR-002)

- 'MaterialSpec'/'validate_material'/'material_derived_properties'/'material_from_registry'/'material_from_data': registro de materiales aportados por el llamante con fuente citada obligatoria (sin ninguna tabla embebida: los valores son datos con procedencia), validación de rangos físicos (E,ρ>0; Poisson en (−1,0,5); α de cualquier signo; σy>0 si se da) y propiedades derivadas (rigidez específica, velocidad de onda en barra, tensión térmica, deformación de fluencia y ΔT hasta fluencia). Oráculos verificados a mano: E/ρ, √(E/ρ), E·α·ΔT, σy/E y σy/(E·α) sobre el ejemplo del llamante; búsqueda en registro con disponibles listados si falta. AE-STR-002 sigue IMPLEMENTADO (básico): los valores concretos con fuente archivada los aporta el llamante. Solver 'material_lib' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 92 (2026-12-12): Oleada 1 — MEKF en Decimal (AE-GNC-002)

- 'attitude_ekf_decimal': espejo Decimal del MEKF float existente —error-state [δθ, δb] 6D, PD sobre el cuaternión estimado y el gyro corregido, medidas periódicas con ruido, covarianza de Joseph y la misma secuencia de sorteos (gyro por paso, medida por instante)—, con matrices 6×6 en Decimal. Oráculos verificados contra el kernel float: errores de estimación/RMS/sesgo reproducidos a ~1e-6–1e-5 y cuaterniones a <6e-5 tras 120 pasos con sesgo+ruido; sin medidas la estimación deriva más que con medidas. AE-GNC-002 sigue IMPLEMENTADO (básico): la estimación Decimal comparte el alcance del float. Solver 'attitude_mekf_decimal' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 91 (2026-12-12): Oleada 1 — lazo PD cerrado Decimal (AE-GNC-001/002)

- 'attitude_closed_loop_decimal': espejo Decimal de la ley PD float existente (error de cuaternión con signo, par saturado por rueda y capacidad de momento con la misma lógica de saturación, gyro con sesgo y ruido con la misma secuencia de sorteos por semilla, conocimiento ideal declarado) sobre el RK4 Decimal de la capa 90. Oráculos verificados contra el kernel float: sin ruido acuerdo a 1e-12 en cuaternión/velocidad/rueda y error inicial de 10° exacto (final <1e-3 rad); con sesgo+ruido+par exterior acuerdo <1e-3 y mismos pasos saturados; escenario saturado con pasos >0. AE-GNC-001/002 siguen IMPLEMENTADO (básico): el MEKF sigue en float. Solver 'attitude_pd_decimal' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 90 (2026-12-12): Oleada 1 — propagación Decimal del sólido rígido (AE-GNC-001)

- 'attitude_propagate_decimal': cinemática de cuaternión y dinámica de Euler en Decimal (RK4 clásico, renormalización por paso, par constante en ejes cuerpo como dato) como camino Decimal frente al float del lazo cerrado. Oráculos verificados: invariantes torque-free (momento angular y energía, error relativo <1e-9 frente a los iniciales), acuerdo con un RK4 float independiente escrito en el test (<1e-9), giro sobre eje principal (cuaternión analítico a π/4) y par constante sobre eje principal (ωz lineal, ángulo ½αt²). AE-GNC-001 sigue IMPLEMENTADO (básico): el lazo PD/MEKF completo sigue en float. Solver 'attitude_decimal' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 89 (2026-12-12): Oleada 2 — BC de convección/radiación en placa 2D (AE-THM-001)

- Convección nodal (h, Tinf) y radiación nodal (ε, Tsur) con áreas compartidas de la placa en el estacionario y el transitorio: convección exacta lineal; radiación linealizada εσ(T+Tsur)(T²+Tsur²) con Picard en estacionario (tol 1e-10, UNSUPPORTED si no converge) y semiimplícita con el paso anterior en transitorio; reacciones en Dirichlet corregidas por la salida radiativa exacta εσA(T⁴−Tsur⁴). Oráculos verificados: parche uniforme a 350 K exacto en ambas BC, balance global Σreacciones+generación = conv_out+rad_out calculado desde las temperaturas devueltas, y equilibrio transitorio→estacionario con convección <1e-5. AE-THM-001 sigue IMPLEMENTADO (básico): las BC son de cara nodales, no laterales continuas. Solvers con BC en la UI ('thermal_plate2d_bc' nuevo y parámetros en 'thermal_plate2d_tr'). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 88 (2026-12-12): Oleada 2 — transitorio térmico 2D (AE-THM-001)

- 'fem_thermal_plate_2d_transient': backward Euler con masa concentrada (área nodal compartida) sobre el ensamblaje Q4 compartido con el estacionario (helper '_thermal_plate2d_system', refactorizado y reverificado), Dirichlet constantes, paso ajustado a duration/n y pico por nodo. Oráculos verificados: equilibrio a 20000 s contra el estacionario con error <1e-6 (100 pasos), enfriamiento monótono de parche 380→350 K con pico en el inicial, y parche constante inalterado. AE-THM-001 sigue IMPLEMENTADO (básico): quedan convección/radiación en placa. Solver 'thermal_plate2d_tr' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 87 (2026-12-12): Oleada 0/Workbench — informe completo de misión (AE-REP-001)

- 'mission_full_report_markdown'/'mission_full_report_from_budgets': extiende el informe por modelo con resumen de estado y conteos por estado de requisito, márgenes de masa/potencia/enlace, detalle completo por subsistema (datos y térmica incluidos) y anexos opcionales validados por campos de sectores ya calculados (operaciones, enlace y secuencia de ascenso con sus eventos). Determinista, sin marcas de tiempo. Oráculos verificados: márgenes/totales/menciones a mano desde el modelo de test, anexos alimentados con resultados reales de la ops-sim, forward_budget y la secuencia de eventos, igualdad byte a byte en doble llamada y rechazo de anexos sin campos. AE-REP-001 sigue IMPLEMENTADO (básico): falta informe alimentado con telemetría/datos reales de misión. Solver 'mission_full_report' en el Workbench. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 86 (2026-12-12): Oleada 0 — registro unificado de procedencia (AE-SYS-004)

- Nuevo generador determinista 'tools/aero_provenance_registry.py' → 'docs/labs/AEROSPACE_PROVENANCE_REGISTRY.json': unifica el registro SHA256 de la matriz (16 artefactos del repo con ruta/bytes) y los 71 SHA únicos citados en los docs de validación oficial y de búsqueda (papers/claves externas no archivados: quedan como hash+fuente con fichero y líneas), 87 en total sin solape. Oráculo verificado en test: el conjunto esperado se recomputa por escaneo regex independiente y los hashes de la matriz se reverifican contra los ficheros (LF). AE-SYS-004 sigue IMPLEMENTADO (básico): los artefactos externos no están en el repo por reproducibilidad de terceros, se registra su hash y fuente. Sin cambios de motor. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 85 (2026-12-12): Oleada 0 — presupuestos finos integrados en el rollup (AE-SYS-003)

- 'mission_rollup_from_fine_budgets': el rollup acepta presupuestos finos por subsistema calculados con sus kernels en vez de tecleados — potencia desde 'eps_orbit_power_profile' (media ponderada sol/eclipse; el perfil además valida SOC), rechazo térmico desde 'thermal_node_network_steady_state' (suma de potencias externas, balance estacionario), Δv capacidad desde 'tsiolkovsky' y margen de enlace desde 'forward_budget' menos la Eb/N0 requerida (leg+requerida juntos o ninguno)—. Entradas alineadas por subsistema, None deja el campo a 0. Oráculos verificados: media EPS 718,5185 W, térmica 500 W y Δv 2748,87 m/s a mano, y margen de enlace igual al Eb/N0 directo del leg menos 5 dB. AE-SYS-003 sigue IMPLEMENTADO (básico): la cobertura multi-misión crece por adaptadores. Solver 'fine_rollup' en el Workbench. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 84 (2026-12-12): Oleada 2 — placa térmica 2D Q4 (AE-THM-001)

- 'fem_thermal_plate_2d': FEM estacionario de placa rectangular con elementos Q4 bilineales (malla nx×ny ≤20, conductividad/espesor uniformes, Dirichlet nodales, generación volumétrica uniforme, lados libres adiabáticos; float declarado con el solver del módulo). Oráculos analíticos verificados: reducción 1D exacta con lados adiabáticos (perfil lineal 300→400 K en todas las filas, reacciones ±150 W de k·t·Ly·ΔT/L) y balance con generación (7,5 W fuera por Dirichlet, centro a 350,25 K; parche constante a 350 K sin generación). AE-THM-001 sigue IMPLEMENTADO (básico): quedan transitorio 2D y convección/radiación. Solver 'thermal_plate2d' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 83 (2026-12-12): Oleada 3 — óptimo exacto con deadlines por B&B (AE-GND-001)

- 'contact_schedule_deadlines_optimal': tareas con deadline absoluto (segmentos que acaban ≤ deadline; None = sin deadline), relleno voraz por tarea como en el greedy pero con ese tope, y búsqueda branch-and-bound sobre el orden de atención (≤14 tareas y presupuesto de nodos; si se excede, UNSUPPORTED sin devolver subóptimos como óptimos), objetivo lexicográfico (completadas, bits) con desempate por ids e inicialización heurística (orden dado y por deadline). Oráculos verificados: contraejemplo con deadlines (greedy 1 completada/15 bits frente a óptimo S1+S2+BIG parcial, 2 completadas/30 bits, 14 nodos) y fuerza bruta independiente (relleno reimplementado en el test) sobre 4 instancias aleatorias con deadlines. AE-GND-001 sigue IMPLEMENTADO (básico): el óptimo exacto queda acotado a ≤14 tareas. Solver 'contact_deadline_opt' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 82 (2026-12-12): Oleada 3 — planificación óptima exacta de contactos (AE-GND-001)

- 'contact_schedule_optimal': búsqueda exacta sobre todas las órdenes de prioridad (≤8 tareas; por encima UNSUPPORTED declarado) aplicando la misma regla de relleno por ventanas del greedy (serialización estación/satélite idéntica), con objetivo lexicográfico (tareas completadas, bits totales) y desempate por tupla de ids. Oráculos verificados: contraejemplo manual donde el greedy completa 1 tarea (BIG) y el óptimo 2 (S1+S2, mismos 20 bits), y fuerza bruta independiente sobre 6 instancias pequeñas pseudoaleatorias (orden, objetivo y completions idénticos a la enumeración del test). AE-GND-001 sigue IMPLEMENTADO (básico): quedan >8 tareas y objetivos con deadlines. Solver 'contact_opt' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 81 (2026-12-12): Oleada 0/Workbench — globo con cobertura y estación terrena (AE-UI-001)

- El globo wireframe dibuja ahora las huellas de cobertura (círculos de horizonte) en cinco puntos de la trayectoria SGP4 y una estación terrena (preset Madrid, declarado) con marcador GS y segmento LOS cuando la cabeza de la trayectoria es visible sobre el horizonte de la estación. Geometría extraída a helpers puros (`_horizon_cos_psi`, `_cap_boundary`, `_latlon_to_unit`). Oráculos verificados: todo punto de huella cumple dot(p,u)=Re/r a 1e-16 y |p|=1; estación en el subpunto visible con segmento dentro del disco, antípoda no visible y sin segmento. AE-UI-001 sigue PARCIAL: texturas y modelo 3D completo no (sin datos de textura inventados). Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 80 (2026-12-12): Oleada 5 — co-simulación general con solvers sectoriales (AE-SIM-001)

- 'coupled_cosimulation': motor Gauss-Seidel con amortiguación sobre solvers sectoriales externos (callables que leen el estado compartido y devuelven sus variables), convergencia por cambio máximo < tol con 'converged=False' histórico si no converge (nunca se declara convergido lo que no lo está), validación de claves/salidas finitas. 'ops_power_thermal_cosimulation' es el preset construido con sectores existentes: la ops-sim (carga nominal = potencia compartida, safe = fracción) publica SOC mínimo y Tmax, y el sector térmico aplica derating por K sobre la nominal con suelo de potencia. Oráculos verificados: punto fijo analítico x=y=4/3 de un sistema lineal acoplado, divergencia declarada a las 20 iteraciones, oscilación domada con amortiguación 0,5, y preset convergido en 18 barridos a 834 W / 308,3 K reproduciendo la Tmax al repetir la ops-sim con la carga convergida. AE-SIM-001 sigue PARCIAL: falta el acoplamiento multi-dominio completo. Solver 'cosim_ops' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 79 (2026-12-12): Oleada 3 — presupuesto C/I agregado (AE-TEL-004)

- 'carrier_interference_budget': C/I agregado multiinterferente con el diagrama S.465-6 existente por interferente (PIRE/pérdida/φ como datos), suma lineal de interferencias, C/(N+I) combinando C/N (desde C/N0 en cielo claro y ancho de banda como datos) con C/I vía 'combine_ratios_db', lluvia como atenuación dato solo sobre el enlace deseado y veredicto frente a C/N0 requerida si se pasa. Oráculo manual float verificado al último dígito impreso del escenario (C=−120 dBW, dos interferentes iguales a φ=3°: C/I=16,9177 dB, C/N0 efectivo 75,1807 dBHz, degradación 4,8193 dB); un solo interferente reproduce 'adjacent_satellite_ci_db' y el lóbulo principal sigue UNSUPPORTED por S.465. AE-TEL-004 sigue PARCIAL: falta el caso oficial compuesto (EN-20 sigue pendiente en el inventario). Solver 'ci_budget' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 78 (2026-12-12): Oleada 4 — eventos de staging/guiado (AE-LCH-001)

- 'ascent_event_sequence': secuencia completa de eventos (ignición, kick de pitch en el instante del giro, cambio a tangente lineal desde la etapa indicada, burnout, jettison de la seca salvo la última y final) con la misma secuencia de masas/tiempos del integrador multietapa (ṁ=T/(Isp·g0) constante por etapa) y Δv ideal de Tsiolkovsky por etapa; acepta AscentStage o tuplas de 4 (formato mesh de la UI). Oráculos verificados: Tsiolkovsky a mano por etapa (quema 122,0/209,2 s, Δv total 8430,4 m/s, masa final 5000 kg) y Δv ideal total idéntico al de 'multistage_ascent' en el mismo escenario con pérdidas y guiado lineal. AE-LCH-001 sigue PARCIAL: quedan los eventos integrados en los problemas de enunciado. Solver 'ascent_events' en la UI. Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 77 (2026-12-12): Oleada 4 — optimización de estrategia de transferencia (AE-PRO-002)

- 'trajectory_transfer_optimize': elige el menor Δv (y propelente a igual Isp por Tsiolkovsky) entre Hohmann con reparto óptimo del plano, bielíptica con el plano combinado en el apoapsis común (rb por búsqueda áurea en log₁₀ reutilizando 'bielliptic_transfer'; a igual radio, vis-viva directo porque los kernels rechazan r1=r2) y Edelbaum de baja aceleración. Oráculos verificados: el mejor es el mínimo exacto de la tupla; coplanar_x2 empata Hohmann/bielíptica (2146,5 m/s); con Δi=1,2 rad gana la bielíptica en la cota de búsqueda (5678 frente a 7181 m/s del split, límite asintótico como en el bielíptico base); a igual radio degenera al plano puro 2·vc·sin(Δi/2) a mano. Sin pérdidas ni optimización de tiempo de vuelo (declarado): AE-PRO-002 sigue IMPLEMENTADO (básico). Solver 'traj_opt' en «Maniobras». Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 76 (2026-12-12): Oleada 3 — INS 3D traslacional por ejes (AE-GNSS-001)

- 'gnss_ins_fusion_3d': reutiliza el Kalman 1D [posición, velocidad, sesgo] por eje con streams de ruido separados declarados (semilla+eje*1000003), fixes vectoriales con la misma cadencia y salida por eje (sin velocidad estimada, como el 1D). Alcance declarado: traslación 3D por ejes, sin actitud, giroscopios ni factor de escala. Oráculos verificados: cada eje reproduce bit a bit el 1D con su semilla; sin ruido de acelerómetro la deriva INS-only es exactamente ½·sesgo·T² (90/54/36 m para T=60 s); con ruido, error final fusionado 0,20/0,06/0,10 m frente a 91/54/37 m de la INS sola y errores de sesgo <0,001 m/s². AE-GNSS-001 sigue IMPLEMENTADO (básico) con actitud/giroscopios como hueco. Solver 'gnss_ins_3d' en «Misión y sistemas». Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 75 (2026-12-12): Oleada 3 — lazo PAT fino RSS (AE-OPT-001)

- 'optical_pat_fine_tracking': modelo RSS estático declarado sobre el presupuesto base — la perturbación abierta (sesgo+jitter) se suprime por 1/(1+K) con la ganancia de lazo como dato y se suma en RSS el suelo del sensor (ruido RSS + sesgo, datos); pérdida con la misma parábola 12·(θ/θ3dB)². Oráculo manual float verificado: escenario base 1,5 dB abierto → 0,165 dB cerrado con K=9 y suelo de sensor (mejora 1,335 dB); K=0 reproduce el abierto y K→∞ deja solo el suelo. Sin dinámica temporal del lazo ni fading atmosférico (declarado): AE-OPT-001 sigue IMPLEMENTADO (básico) con ese hueco. Solver 'pat_fine' en «Misión y sistemas». Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 74 (2026-12-12): Oleada 4 — dispersión Monte Carlo del ascenso (AE-LCH-002)

- 'launch_ascent_monte_carlo': dispersión con semilla fija sobre el ascenso vertical determinista (factores gaussianos multiplicativos sobre empuje, ρ0 y Cd·A como datos; gasto másico nominal declarado, sin viento ni guiado —eso es AE-LCH-001—), con estadísticas de apogeo/Max-Q (media, σ, min/max, p05/p95 por interpolación lineal) y las muestras con sus factores. Oráculo verificado: con sigmas 0 la media/min/max/p05/p95 coinciden bit a bit con el determinista y σ=0; misma semilla reproduce exacto, otra semilla cambia la media, y el cuartil superior de empuje da apogeo medio mayor que el inferior (508 km frente a 397 km de media en el escenario de humo). AE-LCH-002 sigue IMPLEMENTADO (básico): el hueco restante es viento/guiado (AE-LCH-001) y atmósfera exponencial como datos. Solver 'launch_mc' en «Propulsión». Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 73 (2026-12-11): Oleada 3/5 — QoS por prioridad estática en DTN (AE-NET-001)

- 'dtn_route_bundles_prioritized': planificación offline por prioridad (mayor entero = más urgente) con desempate por plazo (ready+TTL), luego instante listo e id; serialización sin preempción y TTL como en la base, salida en orden de entrada. Oráculo manual verificado: en ventana única de 10 s a tasa 1 con bundles de 6, FIFO entrega primero al de baja prioridad y prioritizado entrega al de prioridad 10 en t=6 dejando fuera al de prioridad 1; el desempate por plazo y el caso multihop también se verifican a mano, y un prioritario expirado no reserva ni bloquea. QoS dinámico/preemptivo y clases con garantía de tasa: no (declarado). AE-NET-001 sigue IMPLEMENTADO (básico) con ese hueco restante. Solver 'dtn_priority' en «Misión y sistemas». Puertas sin cambios: NO CERTIFICADO (14 + 51).
### Ampliación 72 (2026-12-11): qué falta para que un «básico» sea completo

- La página «Estado actual» de `AEROSPACE_LAB.md` gana la tabla «Qué falta para que un básico sea completo/profesional»: los 23 básicos fila a fila contra la cláusula de alcance de la reconciliación (8 con «…: no» explícito — dispersión Monte Carlo de ascenso, tablas oficiales embebidas, optimización de trayectorias, resto de estándares ACM, lazo PAT fino, INS 3D completo, QoS DTN y coeficientes AP8/AE8 embebidos — y el resto con su hueco de alcance o declarado «sin hueco nombrado», donde el salto es de evidencia oficial). Más cuatro requisitos transversales: caso oficial por ítem, Decimal donde hoy hay float declarado, datos con procedencia embebida y CI verde. Ningún estado cambia por documentarlo. Puertas: NO CERTIFICADO (14 + 51).
### Ampliación 71 (2026-12-11): página única «Estado actual» en AEROSPACE_LAB.md

- Nueva sección al principio de `AEROSPACE_LAB.md` que consolida en dos tablas el estado completo sin abrir el código: las 35 filas AE de la reconciliación con bucket (implementado y cubierto / implementado con oráculo / parcial con hueco concreto, con el hueco nombrado en su fila) y las piezas excluidas o sin fuente (halo retirado sin guess Richardson verificado, coeficientes AP8/AE8 externos sin fichero oficial localizado, datos experimentales reales sin incorporar, PH-15 excluido motivado y los 65 pendientes sin par oficial de alcance exacto). No cambia ningún estado: la fuente de cada fila sigue siendo `AEROSPACE_SPEC_RECONCILIACION.md` (y `AEROSPACE_SPEC_MATRIX.json` regenerada tras tocarla). Puntero añadido en la cabecera de la reconciliación. Puertas: NO CERTIFICADO (14 + 51).
### Ampliación 70 (2026-12-11): sincronización documental de todos los docs aero

- Solo documentación, sin código ni inventarios: banner fechado en `AEROSPACE_LAB.md` (la especificación remite el estado vigente a este §10 y a la reconciliación), cabeceras de `AEROSPACE_CERTIFICACION_A01_A03.md` y `_A04_A07.md` (CI: jobs no arrancados por billing, ya no «no ejecutada»), las 4 matrices `AEROSPACE_AE_*_MATRIX.md` (su corte y su evidencia no cambian), conclusión de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md` (rondas 17–30 sin promociones; GATE 2027 como siguiente fuente fechada), índice de anexos en `AEROSPACE_VALIDACION_OFICIAL.md`, y notas en este ESTADO, en la reconciliación y en `COVERAGE_CATALOG.md`. Los anexos `AEROSPACE_VALIDACION_OFICIAL_*.md` son registros fechados de evidencia y no se reescriben: quedan catalogados desde el doc principal. `AEROSPACE_SPEC_MATRIX.json` y `AEROSPACE_PENDIENTES_RECLASIFICACION.md` se regeneran sin cambios de conteo. Puertas: NO CERTIFICADO (14 + 51).
### Ampliación 69 (2026-12-11): Oleada 6 — comparación SGP4-vs-numérico

- 'sgp4_numerical_comparison': desde el estado epoch SGP4 de un TLE, propaga Kepler analítico y RK4 con gravedad+J2 (constantes del sistema SGP4 elegido, sin arrastre —declarado—) y mide la divergencia contra SGP4 por muestras diarias, más la regresión nodal numérica frente a la tasa secular J2 analítica. En el ISS a 7 días: numérico a 21,5 km de SGP4 frente a 4954 km del Kepler, y regresión nodal −34,693° numérica frente a −34,772° analítica (0,23 %).
- Solver 'sgp4_benchmark' en «Órbita avanzada». El nuevo intento halo por bifurcación planar quedó documentado (ronda 30) y el kernel sigue retirado. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 68 (2026-12-11): Oleada 6 - benchmarks de rendimiento/escalabilidad

- 'engine_performance_benchmark': tiempos mínimo-de-reps (perf_counter) de cargas representativas con ratios de escalado: Kepler por llamada ×1,01 al duplicar llamadas, RK4 ×2,02 al duplicar pasos (lineal en pasos), FEM de viga ×9,6 por llamada de 5 a 20 elementos (superlineal por la resolución densa) y Pc a 269 ms por llamada en esta máquina (integral Decimal 24×180). Los tiempos absolutos dependen de la máquina; los ratios son la señal.
- Solver 'performance_benchmark' en «Órbita avanzada». Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 67 (2026-12-11): Oleada 6 — calibración balística por mínimos cuadrados

- 'fit_ballistic_coefficient': Gauss-Newton con jacobiano por diferencias finitas y búsqueda amortiguada sobre altitudes observadas, con el modelo directo de la pila de fuerzas del motor (arrastre exponencial como datos). Recuperación sintética verificada: Bc verdadero 50 kg/m² inyectado, ruido σ=2 m en 18 observaciones cada 600 s, estimado 49,45 kg/m² (error 1,1 %) con RMS residual 1,76 m desde guess 80. Limitación declarada: mismo modelo directo en generación y ajuste (la evidencia cubre identificabilidad y optimizador, no física independiente).
- Solver 'fit_ballistic' en «Órbita avanzada». Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 66 (2026-12-11): Oleada 6 — sensibilidad Monte Carlo

- 'monte_carlo_sensitivity': sensibilidad paramétrica sobre la ops-sim (factor de array, escala de carga, jitter de SOC; sin inyección de fallos, declarado) con Pearson/Spearman por entrada contra SOC mínimo y descarga, y coeficientes de regresión centrados. En el escenario de test el factor de array domina (Spearman 0,917; coeficientes con signo analítico +, −, + frente al modelo lineal soc₀+0,667·fa−1,333·ls derivado a mano). Helpers `_pearson`/`_spearman` verificados con valores exactos (incluidos empates).
- Solver 'monte_carlo_sensitivity' en «Misión y sistemas». Intento halo por bifurcación planar documentado en BUSQUEDA (ronda 29): la continuación colapsa a la rama trivial sin guess Richardson verificado; el kernel sigue retirado.
- Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 65 (2026-12-11): Oleada 6 (arranque) — benchmark de fidelidad de propagación

- 'propagation_fidelity_benchmark': mismo estado inicial propagado con Kepler analítico, RK4 dos-cuerpos y RK4 con pila de fuerzas completa (`PerturbedAcceleration` con J2/arrastre como datos), por segmentos con divergencias final/máxima/RMS en km. En LEO (5000 s, paso 5 s): RK4 dos-cuerpos a 0,9 mm del Kepler (error del integrador aislado) y efecto J2 de 116 km (física separada del error numérico); sin fuerzas, divergencia entre modelos RK4 exactamente cero.
- Validación independiente: DOP853 scipy dos-cuerpos contra Kepler y con J2 (fórmula estándar escrita en el test) contra el RK4 completo, a <0,05 km. Solver 'fidelity_benchmark' en «Órbita avanzada». Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 64 (2026-12-11): Oleada 5 — Monte Carlo de misión y expediente replayable

- 'mission_monte_carlo_availability': Monte Carlo determinista sobre la ops-sim (factor de array, escala de carga, jitter de SOC y fallo de batería aleatorio opcional, todo con semilla); métricas de disponibilidad (fracción sin safe, recuperadas, downlink medio, SOC mínimo medio/p5/peor). Determinista por semilla y sin incertidumbre reproduce el caso base.
- 'mission_evidence_export'/'mission_replay_from_evidence': expediente JSON con parámetros codificados (Decimal tipado), telemetría y digest SHA256; el replay re-ejecuta y verifica telemetría recomputada y digest — la manipulación de un frame se detecta (test).
- Solver 'mission_mc' en «Misión y sistemas». AE-SIM-001 sigue PARCIAL (co-simulación general con solvers sectoriales externos, no). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 63 (2026-12-11): Oleada 5 (arranque) — simulación integrada de operaciones

- 'mission_operations_simulation' (AE-OPS-001 básico): bucle determinista que acopla batería (array/cargas por modo sol/eclipse), térmica de un nodo, error de apuntado (decaimiento nominal, deriva en safe/fallo) y enlace por contactos como datos; fallos inyectados por subsistema con severidad/duración, detección por umbrales con entrada en safe-mode e histéresis de recuperación, telecomandos programados (enter_safe/exit_safe/reset_pointing) y telemetría periódica con bits descargados.
- Validación analítica por construcción: SOC a una órbita exacto (0,600), instante de detección en el eclipse (4200±100 s), descarga con fallo de enlace a la mitad (2,7 Mbit), SOC con fallo de batería en banda analítica y recuperación a nominal tras la recarga.
- Solver 'mission_ops' en «Misión y sistemas». AE-OPS-001 pasa a IMPLEMENTADO (básico); AE-SIM-001 sigue PARCIAL (co-simulación general no). Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 62 (2026-12-11): Oleada 4 — porkchop lambertiano Tierra–Marte

- 'lambert_porkchop_search' (maneuvers): búsqueda del mínimo |v∞| de salida+llegada sobre (época, TOF) con planetas circulares coplanares como datos, rejilla + refinado por patrón. El Lambert flotante es por tiro directo RK4 (Newton/LM sobre v1) porque la formulación BMW de variables universales convergía a una raíz espuria en Δν≈170° (verificado propagando: error de llegada de 22616 km frente a 0,2 km del tiro directo).
- Validación: el Lambert flotante reproduce v1/v2 del motor Decimal (`lambert_p_iteration`) a <2 m/s en geometría de 170°; con fases alineadas el porkchop recupera el óptimo de Hohmann (Δv total a <1 % del analítico de vis-viva, TOF a <2 %). Solver 'porkchop' en «Órbita avanzada».
- Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 61 (2026-12-11): Oleada 4 — optimizador bielíptico (halo retirado tras el intento documentado)

- 'bielliptic_optimize_apogee' (maneuvers): búsqueda áurea en log₁₀(rb) del Δv bielíptico mínimo con coste del motor recalculado en Decimal; devuelve rb óptimo, Δv óptimo, Δv de Hohmann y ahorro. Validación: rejilla densa independiente en float (Δv a <1,5 %) y asíntota analítica (√2−1)(vc1+vc2) con error 0,0001 % a rb=1e5·r2; ratio 20 ahorra 5,2 % y ratio 5 degenera a Hohmann en la frontera, como exige la teoría.
- Intento halo CR3BP: Newton/LM/continuación convergen a una rama trivial casi vertical en L1 (z antiperiódica) o no convergen sin guess Richardson de tercer orden verificado; el kernel se ha retirado del motor en vez de entregar órbitas incorrectas (detalle en BUSQUEDA, ronda 28). Solver 'bielliptic_opt' en «Órbita avanzada». Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 60 (2026-12-11): Oleada 4 — ascenso con arrastre, Max-Q y cargas

- 'launch_ascent_maxq' (AE-LCH-002 básico): ascenso vertical 1-GDL con empuje/gasto constantes hasta consumir el propelente, arrastre con atmósfera exponencial como datos, gravedad μ/(R+h)² y costa al apogeo; reporta burnout, apogeo, Max-Q con refinado parabólico, Mach máximo y carga axial máxima del quemado. Validado contra integración DOP853 independiente (burnout/apogeo/Max-Q a <2 %) y contra el déficit gravitatorio sin arrastre (Tsiolkovsky menos ∫g dt).
- Solver 'launch_ascent' en «Propulsión». AE-LCH-002 pasa a IMPLEMENTADO (básico); la dispersión Monte Carlo del ascenso queda fuera. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 59 (2026-12-11): Oleada 4 (arranque) — optimización de evitación de colisión

- 'collision_avoidance_maneuver' (AE-ORB-005 básico): desplazamiento mínimo en el plano de encuentro a lo largo del autovector mayor de la covarianza proyectada (bisección sobre la Pc linealizada hasta el objetivo), Δv de norma mínima en el quemado vía Φ_rv del STM, y verificación no lineal propagando el quemado. Escenario de test (encuentro a 600 s, miss 150 m): Δv = 0,69 m/s en t=0 y 1,51 m/s quemando en t=300 s, Pc verificada por debajo del objetivo (1,30e-5 frente a 1,67e-5) y en acuerdo de factor <2 con la integral float scipy independiente; medio Δv empeora la Pc ×25 (oráculo del camino existente).
- Solver 'avoidance' en «Órbita avanzada». AE-ORB-005 pasa a IMPLEMENTADO (básico) con la linealización declarada. Resto de la Oleada 4 (lanzamiento de mayor fidelidad, exploración/CR3BP halo, transferencias optimizadas): capas siguientes. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 58 (2026-12-11): Oleada 3 (2ª parte) - PAT, fusión GNSS/INS y perfiles ACM

- 'optical_pat_budget' (AE-OPT-001 básico): pérdida de apuntamiento parabólica 12·(θ/θ3dB)² con sesgo+jitter RSS y tiempo de adquisición por barrido del cono de incertidumbre; validado a mano (1,5 dB, 100 posiciones, 10 s). El lazo PAT fino/turbulencia queda fuera, declarado.
- 'gnss_ins_fusion' (AE-GNSS-001 básico): Kalman 1D [posición, velocidad, sesgo] con predicción INS y fixes GNSS periódicos; error RMS 0,27 m frente a 90,9 m de la INS sola en el escenario de test y sesgo estimado a 7,5e-4 m/s². INS 3D completo: no.
- 'acm_profile'/'acm_select_with_profile' (AE-TEL-003 básico): perfil versionado DVB-S2X (ETSI TR 102 376-2 V1.2.1) con margen e histéresis declarados del perfil. Resto de estándares: no.
- Solvers 'optical_pat', 'gnss_ins' y 'acm_profile_select' en «Misión y sistemas». AE-OPT-001, AE-GNSS-001 y AE-TEL-003 pasan a IMPLEMENTADO (básico) con límites escritos. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 57 (2026-12-11): Oleada 3 (1ª parte) — cadena regenerativa, contactos y DTN

- 'regenerative_transponder_budget' (satcom): demodulación a bordo con selección ACM DVB-S2X de subida, regeneración y remodulación de bajada con presupuesto propio (EIRP/FSPL/G-T); tasa entregada = mínimo de enlaces con cuello declarado y cero si un enlace no tiene MODCOD viable. Validado contra C/N0 recomputado en float.
- 'contact_schedule' (AE-GND-001): planificador greedy por prioridad sin solapes de estación/satélite sobre ventanas como datos (la geometría sigue en `ground`), con completaciones y volumen no programado explícitos.
- 'dtn_route_bundles' (AE-NET-001 básico): store-and-forward con llegada más temprana temporal, serialización por contacto, TTL y límite de saltos; QoS/prioridades quedan fuera.
- Solvers 'regen_budget', 'contact_sched' y 'dtn_route' en «Misión y sistemas». AE-TEL-001, AE-GND-001 y AE-NET-001 pasan a IMPLEMENTADO (básico) con límites escritos. Segunda mitad de la oleada (PAT, fusión GNSS/INS, perfiles versionados): capa siguiente. Puertas sin cambios: NO CERTIFICADO (14 + 51).

### Ampliación 56 (2026-12-11): ronda 27, cursos con solución ya incorporados o sin cierre contra el motor

- ASU MAE462 Lectures 8–9 re-descargadas: su ejemplo combinado i+Ω es la evidencia ya existente de AM-04b y el bielíptico la de AM-09; la teoría de reparto óptimo no trae numérico nuevo para AM-16.
- Princeton MAE342 L4: simbólico sin ejemplo completo. EURASIP 2024 (Saleh↔Volterra): tabla γ sin coeficientes α/β de Saleh impresos ni función de motor para el matching; PH-14b intacto.
- Detalle en BUSQUEDA (ronda 27). 0 promociones; puertas NO CERTIFICADO (14 + 51).

### Ampliación 55 (2026-12-11): cierre total de lo empezado en esta rama

- Esta rama (`aero/cert-a04-a07`, capas 39–55) se integra en `main` vía PR y merge, como las integraciones anteriores de AerospaceLab. Es el último commit de la rama; el historial de `main` registra el merge.
- Auditoría de cierre de lo empezado en la sesión: Oleada 0 cerrada (capas 39–41, con la CI remota declarada no disponible por billing), Oleadas 1–2 cerradas a nivel de diseño preliminar (capas 42–52) con los límites escritos en cada requisito.
- Lo que permanece abierto y por qué, sin maquillar: (1) la certificación de 65 ítems (NO CERTIFICADO, 14 + 51) exige pares enunciado+clave oficiales que ningún archivo vivo publica para esos alcances (26 rondas documentadas; próxima fuente fechada: GATE 2027 tras febrero de 2027, o una fuente aportada); (2) los coeficientes AP8/AE8 quedan externos (interfaz por tablas de la capa 48 lista; SPENVIS/OMNI/CCMC sin fichero enlazado); (3) el workbench 3D completo con texturas no está construido (wireframe ortográfico interactivo con huella/terminador/sombra en su lugar); (4) la CI de GitHub no ejecuta jobs por billing/spending limit de la cuenta (acción manual del titular, runs de 2–4 s sin arrancar).

### Ampliación 54 (2026-12-11): ronda 26, GATE 2027 futuro y pre-2021 sin resucitar

- `gate2027.iitm.ac.in` vivo pero solo con convocatoria/temario (examen en febrero de 2027): sin QP/AK publicables hoy; queda como fuente fechada a re-minar tras su publicación.
- DNS recomprobado hoy: gate2013–gate2020 siguen muertos. ICRB:03(EMC):2026 sin QP/AK nuevos enlazados.
- Detalle en BUSQUEDA (ronda 26). 0 promociones; puertas NO CERTIFICADO (14 + 51). Bloqueo declarado: la certificación necesita una fuente oficial con par completo (futura o aportada), no más motor.

### Ampliación 53 (2026-12-11): ronda 25, sets del portal GATE 2024 ya minados y resto sin espejo

- La API de medios del portal vivo GATE 2024 (`wp-json`) confirma que solo existen AE24S5/EC24S7 ya minados; los otros códigos de set son barajados del mismo paper. GATE 2023/2022 siguen sin DNS y sin capturas Wayback.
- Detalle en la ronda 25 de BUSQUEDA. 0 promociones; puertas NO CERTIFICADO (14 + 51). El globo interactivo con huella/terminador/sombra (capas 48–52) y la interfaz AP8/AE8 por tablas externas (capa 48) quedan como el alcance entregado de AE-UI-001/AE-ENV-001, con sus límites declarados.

### Ampliación 52 (2026-12-11): globo con sombreado día/noche y ronda 24 sin coincidencias

- Globo 3D: sombreado del lado nocturno por muestreo de la rejilla lat/lon contra la dirección solar real (puntos dentro del disco, verificados en test) y flecha «Sol» hacia el Sol proyectado cuando está en el hemisferio visible. El workbench sigue siendo wireframe ortográfico declarado (AE-UI-001 PARCIAL, sin texturas).
- Ronda 24: segundo barrido por sinónimos (inclinación, rendezvous, G/T, figura de mérito, delta-v…) sobre los 32 extractos oficiales GATE 2019/2021–2026: solo hits ya incorporados (2023 Q62/Q63) o conceptuales (2024 AE Q26). 0 promociones; puertas NO CERTIFICADO (14 + 51).

### Ampliación 51 (2026-12-11): ronda 23, papers ICRB 2023 sin clave enlazada ni preguntas de alcance

- Descargados y barridos los QP ICRB 2023 de Electronics (37 pp.) y Mechanical (53 pp.) enlazados en la página del anuncio 2026: sin clave incorporada (0 menciones) y sin preguntas de los alcances pendientes (único hit aeroespacial: Q64 de separación por muelles, fuera de AM-17/AS-25).
- La página del anuncio 2023 ya no está enlazada desde Careers de ISRO, así que su clave no es localizable en fuente primaria. Detalle y SHA256 en BUSQUEDA (ronda 23). 0 promociones; puertas NO CERTIFICADO (14 + 51).

### Ampliación 50 (2026-12-11): ronda 22, par ISRO ICRB 2025 localizado sin coincidencia de alcance

- Localizado el primer par oficial completo fuera de GATE: QP Set A + clave final revisada del Scientist/Engineer SC 2025 (ISRO ICRB:02(EMC):2025, escrito 26-10-2025), con SHA256 de ambos PDF en BUSQUEDA (ronda 22).
- Candidatas cruzadas con clave y descartadas por alcance exacto: Electronics Q22 (Friis paso único, no el presupuesto completo de EN-05 y sin función de motor desde A_e sin frecuencia), Q57 (Shannon directo, PH-02 ya OFICIAL, no la inversa PH-02c), Mechanical Q17 (Tsiolkovsky ideal, no el `launch_budget` de AM-17) y Q31 (coast del booster, ni AM-17 ni AS-25).
- 0 promociones; puertas NO CERTIFICADO (14 + 51), sin cambios de inventario.

### Ampliación 49 (2026-12-11): globo con huella/terminador y descarga AP8/AE8 intentada

- Globo 3D: círculo de huella de cobertura desde la altitud del punto inicial de la trayectoria (Tierra esférica declarada) y terminador día/noche desde la dirección solar real (`ground.sun_position`, Meeus baja precisión) para el JD de ejemplo; arrastre y track del resultado se mantienen.
- AP8/AE8: intento de descarga oficial (SPENVIS reestructurado tras CGI con rutas de datos en 404; OMNIWeb sin enlaces; CCMC según ronda 21 en BUSQUEDA). Los coeficientes quedan explícitamente EXTERNOS y trazables como datos de entrada de 'trapped_dose_from_spectrum_table' (capa 48); no se inventan.
- Sin promociones oficiales nuevas; puertas NO CERTIFICADO (14 + 51).

### Ampliación 48 (2026-12-11): interfaz AP8/AE8 por tablas suministradas y globo 3D interactivo

- 'trapped_dose_from_spectrum_table' en 'spacecraft_systems.py': dosis desde tablas de espectro suministradas por el usuario (formato AP8/AE8 o cualquier tabla) con interpolación log-log entre nodos y extrapolación prohibida; los coeficientes oficiales AP8/AE8 no se embeben ni se inventan (quedan como dato externo trazable). Solver 'trapped_dose' en la UI; test con ley de potencias exacta.
- Globo 3D interactivo: arrastre para rotar/inclinar (con topes), trayectoria que se actualiza con el resultado SGP4 calculado en el panel y rotación automática en reposo. AE-UI-001 sigue PARCIAL (wireframe ortográfico declarado, sin texturas ni modelo 3D completo).
- Ronda 20 (CSIR-NET/URSC): la clave final CSIR June-2025 es oficial pero los cuestionarios no se publican (solo IDs de pregunta); URSC 2026 publica clave solo de Industrial Engineering y sin QP. Sin pares utilizables: 0 promociones (detalle en BUSQUEDA ronda 20).

### Ampliación 47 (2026-12-11): ronda 19, espejos y claves centrales sin pares utilizables

- Pre-2021 GATE: gate2021/gate2014 sin DNS, gate2016 con 403 en ambos esquemas y Wayback sin capturas (available=None, CDX 0 PDFs) para 2017–2020.
- SAC publica solo claves de puestos ARB/JTO; VSSC publica la clave Research Scientist Advt. 330 (SHA256 en BUSQUEDA) pero no enlaza su cuestionario en ningún sitio revisado — sin enunciados no hay caso. UPSC sigue sin clave ESE (ronda 17).
- Detalle en la ronda 19 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. 0 promociones; puertas NO CERTIFICADO (14 + 51).

### Ampliación 46 (2026-12-11): ronda 18, barrido de papers GATE oficiales sin coincidencias nuevas

- Barrido por palabras clave de los 59 ficheros oficiales GATE 2019/2021–2026 del entorno contra el alcance exacto de los pendientes (AM-16, AM-17/AS-25, AT-10e, TV-03…TV-20, EN-05/10/18b, PH-01/02c/12b/14b, UP-23): sin hits nuevos; los únicos aciertos son los casos 2026 ya incorporados (Q44/Q55) o conceptuales/sin clave (2019 Q47).
- GATE 2017/2015/2013 también con DNS muerto. Detalle en la ronda 18 de `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md`. 0 promociones; puertas NO CERTIFICADO (14 + 51), reclasificación vigente.

### Ampliación 45 (2026-12-11): red EPS detallada, FMEA tabular y globo mínimo

- 'eps_distribution_network' (Decimal): cargas en buses secundarios tras convertidores (eficiencias como datos) sobre bus principal, con arnés I²R y margen de fuente; validado contra fracciones exactas en tests.
- FMEA tabular: 'fmea_table'/'fmea_critical_items' con RPN=S·O·D (escalas 1–10 como juicio del usuario, sin datos de campo inventados) y ordenación por criticidad.
- Globo 3D mínimo en el panel avanzado: esfera wireframe ortográfica giratoria (retícula lat/lon + trayectoria SGP4 ISS de ejemplo), Tierra esférica declarada y sin rotación terrestre; solvers 'eps_dist', 'fmea' y 'fmea_crit' cableados en «Misión y sistemas».
- Comprobación ESE 2026 en UPSC: tampoco hay clave oficial ESE (37 PDFs ESE = listas/resultados) y el QP EC 2026 también es escaneado; la ronda 17 sigue en 0 promociones. Puertas sin cambios: 14 + 51 pendientes.

### Ampliación 44 (2026-12-11): ronda 17 de búsqueda de fuentes oficiales (sin promociones)

- Caza sobre los 36 SIN_CASO_OFICIAL: GATE 2020/2018 con DNS muerto; ISRO VSSC/SHAR con cuestionarios sin claves (0 Answer/Key) y SAC en 500; UPSC-ESE con papers EC escaneados y OCR (Q141 Friis sin ítem propio) pero sin clave oficial ESE entre sus 836 PDFs; JPL DESCANSO (`DSTSE.pdf`, 623 pp., SHA256 en BUSQUEDA) con tablas no transcribibles sin derivar entradas (Galileo ST/N0 codificado; TDRS con pérdida espacial y G/T simbólicos).
- Detalle y veredictos en `AEROSPACE_BUSQUEDA_FUENTES_2026-12-10.md` (ronda 17). Sin cambios de inventario: puertas NO CERTIFICADO (14 + 51), reclasificación de la capa 43 vigente.

### Ampliación 43 (2026-12-11): EKF de actitud, historial persistente y reclasificación de pendientes

- 'attitude_ekf_closed_loop_simulation' (MEKF error-state [δθ, δb] en 'spacecraft_systems.py'): el PD controla sobre la estimación (gyro con sesgo/ruido + medidas de actitud periódicas ruidosas) en vez del conocimiento ideal de la capa 42. Con medidas cada 1 s: error de estimación final 0,037°, sesgo estimado a 1,5e-5 rad/s y apuntado verdadero 0,025°; sin medidas la estimación deriva 49° en 60 s (caso de comparación en tests). Solver 'gnc_ekf' en «Misión y sistemas».
- Historial persistente del panel avanzado: cada cálculo correcto añade un registro JSONL (solver, texto, instante) en el directorio de datos (ACORE_DATA_DIR o storage de Settings); `AeroAdvancedPanel.history_records()` lo relee entre instancias.
- Reclasificación formal de los 65 pendientes: 'tools/aero_pendientes_reclasificacion.py' genera 'AEROSPACE_PENDIENTES_RECLASIFICACION.md' con categoría de bloqueo y siguiente acción por ítem (sin cambiar estados: las puertas siguen NO CERTIFICADO, 14 + 51).

### Ampliación 42 (2026-12-11): cierre de las Oleadas 1 y 2

- Oleada 2 (kernels de diseño preliminar en 'spacecraft_systems.py'): ADCS en bucle cerrado float (cuerpo rígido, PD con saturación de par/momento de rueda y gyro con sesgo/ruido; conservación de H/KE a 1e-15 en giro libre y convergencia PD en tests), perfil EPS por órbita con SOC (oráculo de fracciones), red térmica nodal transitoria/estacionaria (350/450 K a mano), modos FEM de viga (Cholesky+Jacobi propios; <0,03 % vs analítico y coincidencia con NumPy en el humo), fiabilidad serie/paralelo y árbol de fallos (cortes mínimos + probabilidad exacta), dosis por espectro dado y presión de viento solar como datos, y bisagra de despliegue con latch.
- Oleada 1 (producto): pestaña «Misión y sistemas» en el panel avanzado con los 13 solvers nuevos, Workbench inicial operable por filas de presupuesto ('mission_rollup_from_budgets') e informe de misión reproducible ('mission_report_from_budgets', AE-REP-001).
- Reconciliación: AE-GNC-001/002, AE-EPS-001, AE-THM-001, AE-STR-001/002, AE-ENV-001, AE-REL-001 y AE-PRO-001 pasan a IMPLEMENTADO (básico) con límites declarados (estimación ideal en GNC, sin AP8/AE8, sin FMEA tabular, sin tablas oficiales de propulsión). AE-UI-001 sigue PARCIAL (sin 3D/globo). Puertas sin cambios: 14 y 51 pendientes, NO CERTIFICADO. Quedan abiertas las oleadas 3–6.

### Ampliación 41 (2026-12-11): cierre de la Oleada 0 (AE-SYS-001…004)

- 'system_model.py': modelo común de misión versionado (cuerpo canónico, marco del conjunto cerrado ECI/ORBITAL, epoch JD gregoriano, SI Decimal), requisitos AE-* fail-closed sin evidencia no hay IMPLEMENTADO (§9.31), procedencia con SHA256 y rollup integrado masa/potencia/datos/térmico/Δv/enlace con `ready` fail-closed.
- 'tools/aero_spec_matrix.py' genera 'docs/labs/AEROSPACE_SPEC_MATRIX.json' desde la reconciliación (35 requisitos, estados normalizados, rutas de evidencia) con registro de procedencia SHA256 de artefactos del repo; test que regenera y compara, comprueba rutas y rehashes.
- Cierre documentado en la reconciliación: contratos, estado por commit (09c30a48 base, 39, 40, 41) y sin CI disponible (run 48876883247 en main: jobs no arrancados por billing/spending limit de GitHub, no fallo de código). Puertas sin cambios: 14 y 51 pendientes, NO CERTIFICADO. Las oleadas 1–6 siguen abiertas.

### Ampliación 40 (2026-12-11): OD secuencial EKF de rangos (AE-ORB-004)

- 'sequential_range_orbit_determination' (Decimal): predicción Kepler con STM por diferencias finitas y actualización escalar de rango con covarianza de Joseph; Q discreta opcional por predicción, σ escalar o por medida, estado inicial en 'initial_time_s' y covarianza devuelta en el epoch de la última medida. Estaciones fijas inerciales; sin sesgo de reloj ni medidas no-rango.
- Validación ORACULO: verdad analítica float de órbita circular inclinada (51,6°) con σ=5 m; error final 5,8 m y coincidencia con el OD batch retropropagado a 0,073 m en el epoch 0. Specs en Órbita avanzada de la UI.
- AE-ORB-004 pasa a IMPLEMENTADO (ORACULO) en la reconciliación para rango secuencial; el filtro multimedida sigue sin construir. Puertas sin cambios: 64 ítems (44 OFICIAL, 14 pendientes) y 151 ítems (51 pendientes), NO CERTIFICADO.

### Ampliación 39 (2026-12-11): Monte Carlo orbital, CR3BP y reconciliación Oleada 0

- 'monte_carlo_orbital_propagation' (float declarado, semilla determinista): muestreo gaussiano del estado inicial (Cholesky propio, no-PSD → UNSUPPORTED) + RK4 dos-cuerpos; validado contra la propagación Kepler Decimal del motor con covarianza cero, reproducibilidad por semilla y escala de dispersión ×2.
- 'cr3bp_collinear_points' + 'cr3bp_propagate': Lagrange colineales por bisección con exclusión de singularidades (Tierra-Luna: −1,00506 / 0,83692 / 1,15568) y RK4 plano con constante de Jacobi como invariante verificado (equilibrio en L1 exacto).
- Oleada 0 (§9.28): anexo `AEROSPACE_SPEC_RECONCILIACION.md` con el mapa requisito→estado→evidencia de §9.30 y el cierre real de L1–L30 tras las capas 1–38 (el snapshot §2 del spec quedó obsoleto al mergearse).
- Specs de UI en Órbita avanzada (Monte Carlo, puntos de Lagrange, propagación CR3BP). Todo ORACULO; las puertas no cambian (14 y 51 pendientes, NO CERTIFICADO).

### Ampliación 5 (2026-12-10, también sin certificar)

- **Tobera cónica**: CF ideal 1D, factor de divergencia λ=(1+cosθ)/2 y modelo
  declarado de fricción lineal con coeficiente como dato; barrido del ángulo
  óptimo (crece con la fricción, como debe). El MoC completo con reflexiones
  sigue hueco declarado: reconstruirlo de memoria sin fuente verificable
  produciría un contorno falso con aspecto correcto.
- **Fatiga**: Basquin y daño de Miner. **Grupo de tornillos**: cortante directo
  más torsor F_i = T·r_i/Σr².
## 9. Documentos relacionados

- `AEROSPACE_CERTIFICACION_A01_A03.md`: salida completa de la puerta, ítem a ítem.
- `AEROSPACE_CERTIFICACION_A04_A07.md`: inventario y puerta de A-04…A-07 (balance, ruido, capa física, diagramas), también NO CERTIFICADO.
- `AEROSPACE_VALIDACION_OFICIAL.md`: índice de validaciones oficiales y lista de fuentes descartadas (con el motivo).
- `AEROSPACE_VALIDACION_OFICIAL_*.md`: un documento por fuente (casos, tolerancias, xfail con diagnóstico).
- `AEROSPACE_AE_*_MATRIX.md`: matrices de trazabilidad por motor.
- `COVERAGE_CATALOG.md` §A-01 a §A-07 y `AEROSPACE_LAB.md` (especificación y alcance excluido, §1.4).
