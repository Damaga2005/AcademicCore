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
| 9.4.2 Estática | Escalera, viga biapoyada (PHY-MEC-002, 2 ops) | Parcial | Solver general de equilibrio 2D/3D y DCL editable: op. `equilibrio_general_2d` planificada |
| 9.4.3 Dinámica | Newton, cuña, fricción viscosa (vel. terminal), marcos no inerciales (PHY-MEC-003) | Cubierto-Parcial | Problema inverso con fuerza variable solo vía integración de a(t)/a(v) existente |
| 9.4.4 Trabajo/energía | Trabajo/potencia, pozo 1D, péndulo, cúpula, Lennard-Jones (PHY-MEC-004) | Cubierto | Periodo de oscilaciones no armónicas por cuadratura: hueco menor |
| 9.4.5 Partículas/colisiones | CM, König, masa reducida, restitución, slingshot (PHY-MEC-005, 14 ops) | Cubierto | Masa variable solo en el caso de radio variable |
| 9.4.6 Rotación/sólido rígido | Inercias, Steiner, rodadura ×3, Atwood (PHY-MEC-006, 10 ops) | Parcial | Tensor de inercia 3D, giroscopio/precesión y rotación libre (Euler): op. `tensor_inercia_rotacion_3d` planificada |
| 9.5 Gravitación | Campo/potencial, Kepler, Hohmann, g(h) (PHY-GRA-001) | Parcial | Mareas y potencial efectivo: hueco |
| 9.6.1 Hidrostática | Arquímedes/Torricelli en motor de fluidos (PHY-FLU-001) | Parcial | Fuerza sobre superficies planas (compuerta): op. `fuerza_hidrostatica_plana` planificada |
| 9.6.2 Hidrodinámica | Continuidad/Bernoulli/Poiseuille/Reynolds en motor (PHY-FLU-001) | Parcial | Darcy-Weisbach turbulento: op. `perdida_carga_darcy` planificada; Navier-Stokes numérico = oleada 4 |
| 9.6.3 Elasticidad | Tracción/torsión/voladizo (oleada 2) | Parcial | Coeficiente de Poisson y tensor de tensiones: op. `elasticidad_poisson_corte` planificada |
| 9.7.1 Electrostática | Coulomb, dipolo, continuas canónicas, Gauss motor (PHY-ELC-001, 12 ops) | Cubierto | Multipolos de orden superior: hueco menor (dipolo lejano sí cubierto) |
| 9.7.2 Gauss/conductores | Multicapa, esferas, equilibrio, Van der Graaff (PHY-ELC-002) | Cubierto | Singularidades/límites geométricos: hueco menor |
| 9.7.3 Capacidad | Geometrías, energía/fuerza, asociaciones, dieléctricos (PHY-ELC-003) | Cubierto | — |
| 9.7.4 Corriente continua | Deriva, Ohm, Joule, Kirchhoff, RC, galvanómetros (PHY-COR-001) | Cubierto | — |
| 9.7.5 Magnetostática | Lorentz, Biot-Savart, Ampère, Hall (PHY-MAG-001, 16 ops) | Cubierto | Histéresis ferromagnética: hueco (extensión declarada en el spec) |
| 9.7.6 Inducción | Faraday-Lenz, raíles, RL, auto/mutua (PHY-IND-001) | Cubierto | — |
| 9.7.7 Maxwell/potenciales | Maxwell integral, operadores diferenciales, desplazamiento (PHY-MAX-001) | Parcial | Gauge formal y condiciones de contorno generales: hueco |
| 9.7.8 Ondas EM | 34 ops MAX-002 (planas, Poynting, medios, pulsadas, CW) | Cubierto | Profundidad de penetración solo vía motor de medios con pérdidas (1 op) |
| 9.7.9 Radiación | Antena dipolar, presión de radiación, Poynting (MAX-002) | Parcial | Criterios campo cercano/lejano explícitos: hueco menor |
| 9.8.1 Oscilaciones | MAS, amortiguado, forzado (PHY-WAV-001) | Cubierto | Osciladores acoplados/modos normales y aislamiento: hueco |
| 9.8.2 Ondas mecánicas | Cuerda, estacionarias/tubos (PHY-WAV-002) | Parcial | Dispersión en viga/barra: op. `ondas_dispersion_viga` planificada; membranas: hueco |
| 9.8.3 Acústica | Decibelios, Doppler (PHY-ACU-001, 2 ops) | Parcial | Potencia acústica/directividad y batidos: op. `acustica_potencia_directividad` planificada |
| 9.9.1 Fundamentos termo | Gas ideal, equipartición (PHY-TER-001) | Parcial | Tablas de propiedades, cambio de fase, mezclas: hueco (oleada 5/datos) |
| 9.9.2 Primer principio | Procesos IUPAC, Otto motor (PHY-TER-001) | Cubierto | Volúmenes de control: parcial vía procesos |
| 9.9.3 Segundo principio | Entropía ×2, Carnot, exergía de flujo (oleada 2) (PHY-TER-002) | Parcial | Destrucción de exergía explícita: op. `destruccion_exergia_proceso` planificada |
| 9.9.4 Ciclos | Carnot y Otto (PHY-TER-002) | Parcial | Diesel/Brayton/Rankine/Stirling: op. `ciclos_diesel_brayton` planificada (Rankine con tablas queda fuera) |
| 9.9.5 Transferencia de calor | Conducción, convección, radiación (PHY-CAL-001, 6 ops) | Parcial | Intercambiador NTU, aletas, números adimensionales: op. `intercambiador_calor_ntu` planificada |
| 9.10.1 Estadística | Maxwell-Boltzmann ×2, atmósfera, Boltzmann (PHY-STA-001) | Cubierto | — |
| 9.10.2 Materia condensada | Semiconductor canónico, transporte/Hall, PN, heterounión, SRH, contacto, banda/DOS (oleada 2 ampliada) | Parcial-Cubierto | Superconductividad/Meissner: op. `superconductor_criticos` planificada; magnetismo de sólidos/histéresis: hueco |
| 9.11.1 Óptica geométrica | Snell, lentes, ABCD (PHY-OPT-001) | Parcial | Instrumentos (lupa/microscopio/telescopio): op. `instrumentos_opticos_aumentos` planificada; aberraciones: hueco |
| 9.11.2 Óptica ondulatoria | Young, difracción ×2, polarización, retardadores, slab (PHY-OPT-002) | Cubierto | Actividad óptica: hueco menor |
| 9.12.1 Cuántica 1D | Planck, fotoeléctrico/Compton, Schrödinger pozo/túnel (PHY-QNT-001) | Parcial | Operadores/degeneración formales y oscilador cuántico: hueco |
| 9.12.2 Átomos/moléculas | Bohr/Rydberg dentro de la op. nuclear (PHY-NUC-001) | Parcial | Espectros moleculares: hueco |
| 9.12.3 Nuclear | Defecto de masa, decaimiento, Q (PHY-NUC-001) | Parcial | Secciones eficaces/reacciones detalladas: hueco |
| 9.12.4 Partículas | Conservación Q/B/L dentro de la op. nuclear | Parcial | Sin operación dedicada de conservación en colisiones relativistas |
| 9.12.5 Relatividad | Cinemática/dinámica relativista (PHY-REL-001) | Parcial | Colisiones relativistas y umbrales explícitos: hueco |

**Cierre de la oleada 2.** La oleada 2 (§9.24) llegará a Cubierto/Parcial-justificado en todas las filas cuando aterricen las
operaciones planificadas en §9.4.2 (equilibrio general), §9.4.6 (tensor/precesión),
§9.6.1–9.6.3 (hidrostática plana, Darcy, Poisson), §9.9.3–9.9.5 (destrucción de
exergía, ciclos Diesel/Brayton, intercambiador NTU), §9.8.2–9.8.3 (dispersión en
viga, potencia acústica), §9.11.1 (instrumentos ópticos) y §9.10.2
(superconductor), más el hueco de tablas de propiedades de §9.9.1, que exige
datos con fuente y no se rellena con constantes inventadas. Hasta entonces
esta matriz es el registro honesto de huecos, no una afirmación de cierre.