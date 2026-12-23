# Gate: CI-10 — RF: líneas, adaptación, S, estabilidad, ruido y guías (2026-12-16)

Fecha: 2026-12-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §11 (CI-RF-01 a 24), §21.2.2 ·
Código: `src/academic_core/domain/circuits/rf/` (lines, matching, multiport, sparams…),
`circuits/rf_lineas.py`, `circuits/rf_sistemas.py`, `circuits/touchstone.py` (CI-15),
`ui/smith.py`, `ui/sparams.py`.
Hasta hoy **sin gate propio** (revisión del 2026-11-02); este gate audita el contenido
ya presente y ejercitado, con la evidencia §21.3 (b) de RF añadida en la rama de evidencia.

## 1. Veredicto

**Cerrada con desviaciones.** Con gate propio desde el 2026-12-16; la verificación es
solo local (sin CI de GitHub, por instrucción expresa). El Touchstone que la revisión de
2026-11-02 echaba en falta **ya está** en el laboratorio de Circuitos (CI-15:
`domain/circuits/touchstone.py`, `.s1p/.s2p/.sNp` en los dos sentidos, contrastado con
scikit-rf y conSVN los ficheros medidos de la especificación 2.0).

## 2. Inventario (24 ítems de la matriz generada)

| Ítem | Título | Límite declarado |
|---|---|---|
| CI-RF-01 | Conversión dB/dBm/Np y suma de potencias | contrastado con mpmath; la suma admite solo potencias en W (no niveles dBm como término); dBu con ref 0,775 V |
| CI-RF-02 | Potencia disponible del generador y adaptación conjugada | — |
| CI-RF-03 | Parámetros de la línea, bajas pérdidas, `α_c` y `α_d` | — |
| CI-RF-04 | Línea con pérdidas: `Z_in`, ondas, tabla de potencias, balance | contrastado con mpmath (contorno por ABCD y pérdida por integral) en línea RLGC con cargas Z/abierto/corto/adaptada; fasores de pico; sin porcentaje reflejado con Z0 complejo; Z_in infinita falla cerrado |
| CI-RF-05 | Problema inverso de línea (rama mínima) | ramas de k por Δφ módulo 2π: se devuelve la mínima con ε_r ≥ 1 |
| CI-RF-06 | ROE, módulo de Γ, pérdidas de retorno y de desadaptación | — |
| CI-RF-07 | Transitorio en línea, diagrama de rebotes | FDTD solo para carga reactiva con τ ≥ T/5 y t < 3T (si no, FUERA DE RANGO); N rebotes finitos |
| CI-RF-08 | Longitud mínima por no solapamiento y lectura de osciloscopio | ℓ_min con la regla de la línea larga del spec; sin dispersión |
| CI-RF-09 | Movimientos en la carta de Smith | — |
| CI-RF-10 | Adaptación con inversor λ/4 | — |
| CI-RF-11 | Adaptación con stub paralelo/serie, todas las soluciones | — |
| CI-RF-12 | Adaptación con doble stub y zona prohibida | zona prohibida g_L>1/sin²(βd) declarada, sin soluciones; stubs ideales sin pérdidas |
| CI-RF-13 | Red en L con L y C, dos topologías | — |
| CI-RF-14 | Transformador multisección y ancho de banda | binomial/Chebyshev por pequeñas reflexiones con corrección iterativa (borde de banda exacto ≈3 % de la teoría); sin dispersión |
| CI-RF-15 | Cascada ABCD y conversión a S | — |
| CI-RF-16 | Propiedades de S: recíproca, sin pérdidas, multipuerto | N ≤ 8 puertos; recíproca/sin pérdidas/pasiva/adaptada por residuo con tolerancia explícita (pasividad por todos los menores principales); contrastado con numpy en redes desde Z sembradas y en Wilkinson, branch-line, rat-race y circulador; directividad con el signo de Pozar (el spec la escribe invertida) |
| CI-RF-17 | Microstrip: `ε_eff`, `Z₀`, síntesis `W/h`, `λ_g`, longitud física | Hammerstad/Jensen, precisión típica ≈1 %; sin dispersión en frecuencia |
| CI-RF-18 | Estabilidad (K, μ, círculos) | círculos contrastados con \ |
| CI-RF-19 | Ganancias `G_T`, `G_A`, `G_P`, unilateral | G_T, G_A y G_P contrastadas con potencias de ondas resueltas en numpy (muestreo sembrado); G_A/G_P fallan cerrado con puerta activa; cota de U comprobada solo en el diseño conjugado Γs = S11*, ΓL = S22* |
| CI-RF-20 | Diseño de amplificador (`G_max`, redes de adaptación) | punto de frecuencia; G_max solo con K>1 y \ |
| CI-RF-21 | Oscilador: condición y arranque | Γ_in(f) tabulada con interpolación lineal; Leeson con f₀, Q_L, P_s dados; no resuelve el estado estacionario no lineal |
| CI-RF-22 | Friis, `T_e`, NF, MDS | ruido blanco a T₀; etapas independientes; entradas en dB convertidas a lineal |
| CI-RF-23 | P1dB, IIP₃, SFDR en cascada | no linealidad cúbica débil; la comparación con la composición de polinomios es algebraicamente equivalente (no independiente en cuanto al modelo) |
| CI-RF-24 | Guía rectangular: `f_c`, `λ_g`, `Z_TE`, modos | guía rectangular vacía/dieléctrico homogéneo, pared ideal; cavidad solo por resonancia geométrica |

## 3. Evidencia

- Dominio RF ejercitado por `test_circuits_ci44_rf.py`, `test_f8p3_rf.py`,
  `test_circuits_ci7_smith.py`, `test_circuits_ci7_sparams.py` y la matriz trazable
  (los 24 ítems enlazados con símbolo y prueba).
- §21.3 (b) RF: examen oficial UCSB ECE145A/218A 2014 verificado contra el motor
  (`tests/test_circuits_ci10_examen_ucsb_ece218a_2014.py`, 5 tests) — evidencia de la
  rama de evidencia, pendiente de merge a `main` como el resto de esa rama.

## 4. Desviaciones (límites que quedan, declarados)

- **Actualización 2026-12-17**: añadida dispersión en frecuencia de microstrip (Getsinger,
  `rf_dispersion.calc_microstrip_dispersion`), dispersión + pérdidas de pared de guía
  rectangular `TE_10` (`rf_dispersion.calc_guia_dispersion`), método exacto de características
  (Bergeron) en `calc_rebotes` (RF-07, sin límite `τ ≥ T/5` ni `t < 3T`) y estado estacionario
  no lineal de Kurokawa en `calc_oscilador_rf` (RF-21), verificados en
  `tests/test_circuits_ci10_ci11_ampliaciones.py` y `tests/test_circuits_limites_algoritmicos.py`.
- Quedan abiertos y declarados: borde de banda exacto del multisección ≈3 % (RF-14);
  zona prohibida del doble stub sin soluciones por construcción (RF-12);
  y propiedad canónica transversal de Friis/ruido frente a SignalsLab y AerospaceLab.
- La comprobación §21.3 (b) completa de RF (barrido de exámenes) no se ha hecho:
  solo el caso UCSB nombrado arriba.
