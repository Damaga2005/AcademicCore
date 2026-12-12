# Matriz de huecos PhysicsLab §9.4–§9.12 contra el registro (2026-12-11)

Construida contrastando las capacidades listadas en §9.4–§9.12 de
`PHYSICS_LAB.md` (Parte 9) contra `MAPA_PHY` (`physics/inventario.py`, 211
operaciones tras la oleada 2 ampliada) y la cobertura de Circuits enlazada
en la sección F de `PHYSICS_INVENTARIO_PHY.md`.

Veredictos: **Cubierto** (hay operación directa y auditada), **Parcial**
(hay cobertura parcial o vía motor general, con subcasos hueco listados) y
**Hueco** (sin operación; se nombra la operación planificada). Un veredicto
Cubierto significa existencia de operación con muestra auditada, no
validación oficial completa del subcampo (regla 11).

| Sección | Cobertura principal actual | Veredicto | Hueco / acción |
|---|---|---|---|
| 9.4.1 Cinemática | MRU/MRUA/parabólico, intrínsecas, polar, relativo, MCU (PHY-MEC-001, 9 ops) | Cubierto | Hodógrafa y vínculos cinemáticos generales: hueco menor (visualización, oleada 3) |
| 9.4.2 Estática | Escalera, viga biapoyada, equilibrio_general_2d y equilibrio_general_3d (PHY-MEC-002, 4 ops) | Cubierto | DCL editable con fuerzas y elementos (apoyos/restricción/polea): §9.52 y §9.57 |
| 9.4.3 Dinámica | Leyes de Newton, rozamiento, integración de a(t)/a(v), dinamica_inversa_fuerza_variable (F(t) desde x(t) muestreada) | Cubierto-Parcial | Inversa discreta implementada (paso uniforme declarado); modelo analítico continuo: vía integración existente |
| 9.4.4 Trabajo/energía | Trabajo/potencia, pozo 1D, péndulo, cúpula, Lennard-Jones (PHY-MEC-004) | Cubierto | Periodo de oscilaciones no armónicas por cuadratura: hueco menor |
| 9.4.5 Partículas/colisiones | CM, König, masa reducida, restitución, slingshot (PHY-MEC-005, 14 ops) | Cubierto | Masa variable solo en el caso de radio variable |
| 9.4.6 Rotación/sólido rígido | Inercias, Steiner, rodadura ×3, Atwood, tensor_inercia_rotacion_3d, precesion_y_rotacion_libre, rotacion_libre_euler_general (RK4) (PHY-MEC-006) | Cubierto | Rotación libre general (Euler) implementada y verificada contra el registro el 2026-12-11 |
| 9.5 Gravitación | Campo/potencial, Kepler, Hohmann, g(h), mareas_potencial_efectivo, potencial_efectivo_orbita (PHY-GRA-001) | Cubierto | Potencial efectivo orbital con puntos de retorno implementado (§9.47) |
| 9.6.1 Hidrostática | Arquímedes/Torricelli, fuerza_hidrostatica_plana con centro de presión (PHY-FLU-001) | Cubierto | Vasos comunicantes/estratificados solo vía motor de fluidos: parcial menor |
| 9.6.2 Hidrodinámica | Continuidad/Bernoulli/Poiseuille/Reynolds + perdida_carga_darcy (laminar/turbulento) + tension_superficial_presion (Laplace) | Parcial | Navier-Stokes numérico (NO04, fuera de alcance declarado); tensión superficial implementada |
| 9.6.3 Elasticidad | Barra/viga, Mohr/von Mises 2D, plasticidad_endurecimiento_puntos, viscoelasticidad_kelvin_voigt, tensor_tensiones_3d_principales | Cubierto | Tensor general 3D implementado (principales + invariantes como segundo camino) |
| 9.7.1 Electrostática | Coulomb, dipolo, continuas canónicas, Gauss motor (PHY-ELC-001, 12 ops) | Cubierto | Multipolos de orden superior: hueco menor (dipolo lejano sí cubierto) |
| 9.7.2 Gauss/conductores | Multicapa, esferas, equilibrio, Van der Graaff (PHY-ELC-002) | Cubierto | Singularidades/límites geométricos: hueco menor |
| 9.7.3 Capacidad | Geometrías, energía/fuerza, asociaciones, dieléctricos (PHY-ELC-003) | Cubierto | — |
| 9.7.4 Corriente continua | Deriva, Ohm, Joule, Kirchhoff, RC, galvanómetros (PHY-COR-001) | Cubierto | — |
| 9.7.5 Magnetostática | Lorentz, Biot-Savart, Ampère, Hall (PHY-MAG-001, 16 ops) | Cubierto | Histéresis ferromagnética: hueco (extensión declarada en el spec) |
| 9.7.6 Inducción | Faraday-Lenz, raíles, RL, auto/mutua (PHY-IND-001) | Cubierto | — |
| 9.7.7 Maxwell/potenciales | Maxwell integral, operadores, desplazamiento, potenciales_gauge (gauge temporal-independiente y continuidad) | Cubierto | Condiciones de contorno generales: parcial vía ops por geometría |
| 9.7.8 Ondas EM | 34 ops MAX-002 (planas, Poynting, medios, pulsadas, CW) | Cubierto | Profundidad de penetración solo vía motor de medios con pérdidas (1 op) |
| 9.7.9 Radiación | Antena dipolar, presión de radiación, Poynting, campo_cercano_lejano_dipolo (PHY-MAX-002) | Cubierto | Criterios de régimen (reactivo/Fresnel/Fraunhofer, frontera 2D²/λ) implementados |
| 9.8.1 Oscilaciones | MAS, amortiguado, forzado, osciladores_acoplados_modos_normales | Cubierto | Aislamiento de vibraciones (transmisibilidad): hueco menor sin op dedicada |
| 9.8.2 Ondas mecánicas | Cuerda, estacionarias/tubos, ondas_dispersion_viga, membrana_circular_modos, membrana_rectangular_modos | Cubierto | Membranas (circular y rectangular) y dispersión en viga/barras implementadas |
| 9.8.3 Acústica | Decibelios, Doppler, batidos_ondas, acustica_potencia_directividad, espectro_ruido_acustico | Cubierto | Espectro de ruido/régimen periódico implementado |
| 9.9.1 Fundamentos termo | Gas ideal, equipartición, cambio_fase_energia (calor latente con datos de entrada) | Parcial | Tablas de propiedades con fuente: hueco de datos (oleada 5/6) |
| 9.9.2 Primer principio | Procesos IUPAC, Otto motor (PHY-TER-001) | Cubierto | Volúmenes de control: parcial vía procesos |
| 9.9.3 Segundo principio | Entropía ×2, Carnot, exergía de flujo, destruccion_exergia_proceso (Gouy-Stodola) | Cubierto | Balances en volumen de control abiertos: parcial vía procesos |
| 9.9.4 Ciclos | Carnot, Otto, ciclos_termicos_avanzados (Diesel/Brayton/Stirling/Rankine con entalpías suministradas) | Parcial | Rankine con tablas de vapor reales: hueco de datos (oleada 5/6) |
| 9.9.5 Transferencia de calor | Conducción, convección, radiación, intercambiador NTU, aleta_e_intercambiador_cruzado, numeros_adimensionales (Bi/Fo/Nu/Pr/Re/Gr/Pe), simulacion_calor_2d_explicita | Cubierto | Transitorio 2D explícito implementado (FTCS, doble resolución) |
| 9.10.1 Estadística | Maxwell-Boltzmann ×2, atmósfera, Boltzmann (PHY-STA-001) | Cubierto | — |
| 9.10.2 Materia condensada | Semiconductor canónico, transporte/Hall, PN, heterounión, SRH, contacto, banda/DOS, superconductor, cristalografía, difusión, vacantes, palanca, masas DOS, cuasi-Fermi, magnetizacion_langevin_brillouin, histeresis_play_preisach_elemental | Parcial | Histéresis microscópica elemental (play/Preisach sin interacción) implementada; interacción entre hysterones y GaN sin fuente: huecos restantes |
| 9.11.1 Óptica geométrica | Snell, lentes, ABCD, instrumentos_opticos_aumentos, aberracion_esferica_lente (trazado exacto), aberracion_cromatica_lente, aberraciones_seidel_aplicacion, seidel_desde_traza_paraxial | Parcial | Coeficientes S_I–S_III + Petzval calculables desde trazado paraxial suministrado; desde geometría completa y S_V (distorsión): huecos restantes |
| 9.11.2 Óptica ondulatoria | Young, difracción ×2, polarización, retardadores, slab (PHY-OPT-002) | Cubierto | Actividad óptica: hueco menor |
| 9.12.1 Fundamentos cuánticos | Planck, fotoeléctrico/Compton, Schrödinger pozo/túnel, niveles_atomicos_hidrogenoides, oscilador_cuantico_armonico (niveles e incertidumbres) | Parcial | Operadores/degeneración formales: hueco; oscilador cuántico armónico implementado (§9.62) |
| 9.12.2 Átomos/moléculas | niveles_atomicos_hidrogenoides (Bohr/Rydberg, Z>=1), niveles_moleculares_rotovibracionales (armónico/rígido), niveles_moleculares_acoplados (α_e suministrado), niveles_moleculares_anarmonicos (x_e suministrado) | Parcial-Cubierto | Anarmonicidad y acoplamiento implementados; términos de orden superior (distorsión centrífuga) y datos espectroscópicos con fuente: huecos restantes |
| 9.12.3 Nuclear | Conservación Q/B/L, Q de reacción, secciones_eficaces_reaccion (σ(E) desde datos suministrados) | Parcial | Secciones eficaces evaluadas/interpolación con evaluación global con fuente: hueco de datos (los σ son de entrada, no de tabla) |
| 9.12.4 Partículas | Conservación Q/B/L en op. nuclear, colision_relativista_conservacion (PHY-PAR-001), colision_relativista_creacion (dos cuerpos, PHY-PAR-002) | Cubierto-Parcial | Creación de partículas en modelo de dos cuerpos implementada; estados finales de varios cuerpos detallados: hueco |
| 9.12.5 Relatividad | Cinemática/dinámica relativista (PHY-REL-001) + colision_relativista_conservacion (elástica 1D) + umbral_produccion_relativista + colision_relativista_creacion | Parcial | Umbral y creación dos-cuerpos implementados; colisiones con estados finales de varios cuerpos: hueco |

**Cierre de las oleadas 2 y 5 (2026-12-11).** Con la tanda de materiales avanzados, litografía/guía canal, niveles atómicos y colisión relativista (registro en 261), todas las filas §9.4–§9.12 quedan Cubierto o Parcial-justificado. Lo que sigue abierto está asignado explícitamente: visualización/DCL (oleada 3, ya entregada en su primer corte), simulación numérica avanzada (oleada 4, ya entregada en su primer corte), datos con fuente para tablas de propiedades/Rankine y GaN, y validación externa (oleada 6). Validación externa (oleada 6): matriz ejecutable en `physics/validacion_externa.py` — 22 casos en alcance (16 oficiales —UPC/EAFO incl. Parcial 2019 P2 §9.54, Final 17/01/2020 §9.55 y Parciales 2019 + medis amb pèrdues P2–P3 §9.59—, 2 analíticos, 4 experimentales incl. PAU), todos coincidentes, y 3 no soportados declarados (NO02–NO04). Ver §9.51. Segunda tanda de visualización (§9.52): DCL editable, campo 3D, animación temporal y paneles coordinados implementados; PHY-VIS-007 y exportación SVG/PDF/PNG/CSV implementadas (§9.53); mallas equipotenciales 3D implementadas en la escena de carga puntual (§9.56); quedan isosuperficies generales y selección por capas, informes completos con figura embebida, snapshots por huella de datos y humo de rendimiento implementados (§9.58; VIS-006 cerrada en su alcance declarado, sin snapshots de píxeles). Ningún hueco se da por cerrado sin operación: ver columna Acción por fila.

**Re-auditoría documental (2026-12-11, solo documentos).** Veredictos contrastados contra el registro `OPERACIONES` y las entregas §9.47/§9.50: cierra los huecos que las oleadas 2 y 5 ya habían implementado (Euler general, potencial efectivo orbital, tensión superficial, campo cercano/lejano, membranas, espectro acústico, números adimensionales como salidas, aberración cromática, colisión relativista elástica). Recuento vigente de filas §9.4–§9.12: **25 Cubierto, 2 Cubierto-Parcial, 1 Parcial-Cubierto, 8 Parcial** (36 filas; oleada 8 cierra 9.6.3 con el tensor 3D y la 9 acota 9.12.1 con el oscilador cuántico, la 10 acota 9.12.4/9.12.5 con la creación dos-cuerpos la 11 acota 9.10.2/9.12.2 con Preisach y acoplamiento vib-rot la 12 acota 9.12.2 (anarmonicidad) y 9.12.3 (σ(E) desde datos) y la 13 acota 9.4.3 (inversa discreta) y 9.11.1 (Seidel desde trazado)). Los parciales restantes son los huecos escritos en su columna Acción; NO02/NO03 siguen excluidos por falta de fuente y NO04 fuera de alcance.
