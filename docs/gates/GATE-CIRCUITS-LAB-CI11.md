# Gate: CI-11 — Potencia: convertidores, magnéticos, pérdidas, baterías y EMC (2026-12-16)

Fecha: 2026-12-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §12 (CI-PW-01 a 26), §21.2.2 ·
Código: `src/academic_core/domain/circuits/circuits/convertidores.py`,
`magneticos.py`, `tecnologia.py`, `potencia_ac.py`, `calc_potencia_conmutada.py`.
Hasta hoy **sin gate propio**; este gate audita el contenido ya presente y ejercitado,
incluidas las limitaciones implementadas el 2026-12-16 (abajo).

## 1. Veredicto

**Cerrada con desviaciones.** Con gate propio desde el 2026-12-16; la verificación es
solo local (sin CI de GitHub, por instrucción expresa).

## 2. Inventario (26 ítems de la matriz generada)

| Ítem | Título | Límite declarado |
|---|---|---|
| CI-PW-01 | Valor medio y eficaz de onda periódica a trozos; FF y CF | contrastado por cuadratura con mpmath en seno, cuadrada, triangular, diente y PWM ideales; no formas a trozos arbitrarias; en PWM el muestreo se alinea con D; si D·n entero pide más de 200 000 puntos (p. ej. D = 0,123456) no recibe sello ok (fallo cerrado, veredicto `difiere` con «SIN VERIFICAR»: el contrato no tiene veredicto «no verificado») |
| CI-PW-02 | Rectificador monofásico con filtro C: rizado, conducción, corriente de pico | — |
| CI-PW-03 | Rectificador trifásico controlado y solape | conducción continua con corriente constante; solape μ < 60° (si no, se declara fuera de rango) |
| CI-PW-04 | Potencia con armónicos, THD, PF, corrección | tensión senoidal pura; armónicos de corriente dados |
| CI-PW-05 | Buck CCM: `V_o`, rizados, `L` y `C` mínimos | componentes ideales salvo RL, Ron y VF; sin ESR del condensador; rizado del método voltios-segundo |
| CI-PW-06 | Boost CCM: `D`, corrientes, `ΔV_C` | componentes ideales salvo RL, Ron y VF; sin ESR del condensador |
| CI-PW-07 | Buck-boost, Ćuk, SEPIC | Ćuk y SEPIC solo en CCM ideal (sin parásitos); buck-boost con parásitos y DCM |
| CI-PW-08 | Frontera CCM/DCM y DCM | DCM de buck, boost y buck-boost; Ćuk/SEPIC no |
| CI-PW-09 | Convertidor con pérdidas y rendimiento | η con RL, Ron y VF; la fórmula de M con pérdidas del spec es aproximada y se compara con la solución periódica exacta |
| CI-PW-10 | Regulador lineal y disipación | regulador serie con I_q constante y θ_ja constante |
| CI-PW-11 | Flyback, forward | transformador ideal sin dispersión; la fórmula DCM del flyback del spec lleva un factor N2/N1 que no cuadra con el balance de energía: se usa V_o = V_g·D·√(R·T/(2·L_m)) |
| CI-PW-12 | Push-pull y puentes: balance de flujo | push-pull y puentes como buck equivalente; el balance de flujo se declara, no se simula |
| CI-PW-13 | Inversor SPWM: `m_a`, armónicos, THD, filtro LC | muestreo natural, zona lineal m_a ≤ 1, sin tiempo muerto; THD truncada a m ≤ m_max (la exacta se da aparte) |
| CI-PW-14 | Promediado y pequeña señal `G_vd(s)` | buck, boost y buck-boost ideales en CCM; sin compensación ni modo corriente |
| CI-PW-15 | Diseño de inductor con núcleo y entrehierro | entrehielo concentrado sin dispersión de bordes; sin saturación suave del núcleo |
| CI-PW-16 | Transformador: `V = 4,44fNA_eB_m`, `L_m`, `L_lk` | Faraday contrastado por integral (seno y cuadrada simétrica); L_m por AL o reluctancia con entrehierro sin franjas; L_lk por modelo T con dispersión repartida a partes iguales desde Loc y Lsc; núcleo lineal, sin pérdidas ni R_c |
| CI-PW-17 | Pérdidas de núcleo (Steinmetz) y cobre (pelicular) | Steinmetz solo en el rango ajustado; cobre: hilo redondo aislado sin proximidad (a) o devanado de m capas con el factor de Dowell (1-D, sinusoidal, capas llenas del ancho de ventana, sin entrehierro cercano ni efecto 2-D; hilo redondo por espesor equivalente d·√(π/4) y porosidad η; sin armónicos), contrastado con la integral de la ecuación de difusión (mpmath y diferencias finitas) |
| CI-PW-18 | Pérdidas del MOSFET y diodo | transiciones por el modelo de solape (el simultáneo lineal da 1/3); R_ds(on) lineal en T_j; la red térmica (CI-PW-19) no se calcula aquí |
| CI-PW-19 | Red térmica y `T_j` | serie de n etapas en régimen; transitorio Foster unión→ambiente con pulsos rectangulares periódicos (contrastado con solve_ivp y marcha exacta en mpmath); Cauer (escalera RC, 1 a 12 células, potencia en la unión) por su impedancia de punto motriz convertida a un Foster equivalente exacto, contrastado con la exponencial de matriz del espacio de estados en mpmath; no calcula la impedancia de transferencia a otros nudos ni potencia aplicada fuera de la unión |
| CI-PW-20 | Fotovoltaica: curva I-V implícita, MPP, dimensionado | un diodo con Rs y Rsh (I-V por Newton, contrastada con la W de Lambert en mpmath; MPP por bisección de dP/dV, contrastado con findroot); sin efecto de irradiancia ni T ni MPPT; dimensionado aislado sin pérdidas de cableado ni rendimiento de batería |
| CI-PW-21 | Baterías: Peukert, SOC, autonomía | Peukert con k constante y contaje de culombios; modelo de Thévenin de primer orden (R0 + R1‖C1) con corriente constante a tramos y V_oc lineal en el SOC o de Nernst (0 < SOC < 1), parámetros constantes, sin histéresis, autodescarga ni dependencia de T, contrastado con la cerrada en mpmath, solve_ivp y el motor transitorio MNA (V_oc lineal como condensador); mínimo de tensión por muestreo; Nernst con actividades dadas (sin coeficientes de actividad) validado contra OpenStax Chemistry 2e §17.4 (6 coinciden, 5 discrepan por redondeos o erratas del libro, 2 no soportadas); el modelo RC sin caso oficial resuelto |
| CI-PW-22 | dB en EMC y blindaje | onda plana en campo lejano; lámina plana; reflexión y absorción del metal sin estructura |
| CI-PW-23 | Acoplamiento capacitivo/inductivo, par trenzado | un condensador parásito / una inductancia mutua; el par trenzado solo cuenta áreas con signo alternado |
| CI-PW-24 | Filtros EMI y desacoplo con condensadores reales | LC de segundo orden y paralelo de condensadores reales; filtro de modo común con choke acoplado (L_cm = L(1+k), L_dm = L(1−k), Rw, Cy y Cx) con excitación simétrica pura, línea simétrica, choke lineal sin saturación ni pérdidas de núcleo, sin capacidad entre devanados ni parásitas de los condensadores y k constante, contrastado con la mutua explícita en mpmath y con el MNA (T-equivalente); sin excitación mixta ni LISN real |
| CI-PW-25 | Fiabilidad serie/paralelo y Arrhenius | λ constante, fallos independientes y sin reparación; hasta 14 componentes distintos |
| CI-PW-26 | Tolerancias, series E, peor caso y Monte Carlo | Monte Carlo del circuito: ver mna.analysis y metrology.o7 |

## 3. Limitaciones implementadas el 2026-12-16 (evidencia: `tests/test_circuits_ci11_limitaciones.py`)

- **ESR del condensador** como parámetro en `calc_dcdc` (todas las topologías):
  `dVC_esr`/`dVC_total` con la corriente de rizo apropiada por topología; por defecto 0
  (sin cambios de comportamiento).
- **Frontera CCM/DCM de Ćuk/SEPIC declarada**: `modo_L1`/`modo_L2`/`K_L2`/`Kcrit_L2` con
  la frontera de L2 (K2 = 2L2/(RT) frente a 1−D) y de L1; en DCM el sello declara el hueco
  en vez de devolver la M de CCM en silencio.
- **Balance de flujo (PW-12)**: nuevo `calc_balance_flujo` — deriva de B por ciclo ante
  desbalance de voltios-segundo, simulación ciclo a ciclo como segundo camino, ciclos a
  saturación y declaración de saturación.
- **Baterías (PW-21)**: el perfil variable ya existía (`calc_bateria_thevenin` con perfil
  a tramos y RK4 como segundo camino); verificado hoy con conservación de carga exacta
  entre perfiles (mismo SOC final, distinta tensión por memoria RC).

## 4. Desviaciones (límites que quedan, declarados)

- **Actualización 2026-12-17**: añadidas en `potencia_avanzada.py` (verificadas en
  `tests/test_circuits_ci10_ci11_ampliaciones.py`): Ćuk/SEPIC con parásitos en CCM y
  fórmula cerrada en DCM (`calc_cuk_sepic_real`), compensador tipo II/III y estabilidad
  CMC (`calc_compensador_dcdc`, PW-14), saturación suave Fröhlich–Kennelly
  (`calc_saturacion_suave`, PW-15) y pérdidas de dispersión `L_lk` + enclavamiento RCD en
  flyback/forward (`calc_aislado_no_ideal`, PW-11).
- Quedan declarados: Steinmetz fuera de rango (PW-17); pérdidas de conmutación por
  modelo de solape (PW-18); balance de flujo simulado solo en el modelo de §3; tablas
  REBT Tabla 1 de ITC-BT-19 (imagen en BOE) e ITC-BT-06 fuera de alcance.
- §21.3 (b) de PW: verificado MIT 6.622 A5 (térmica, TJ=141.22 °C exacta) y A7 (SPWM,
  fundamental 300 V) en la rama de evidencia; A1/A2/A3 catalogados sin test con motivo
  (gate de evidencia §7). Barrido completo de exámenes de potencia: no hecho.
