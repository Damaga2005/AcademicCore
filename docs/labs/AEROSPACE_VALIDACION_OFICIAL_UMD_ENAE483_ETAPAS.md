# AerospaceLab — validación oficial: cohetes por etapas (Universidad de Maryland, ENAE 483/788D, otoño 2024)

**Fuente.** University of Maryland, Space Systems Laboratory, ENAE 483/788D *Principles of Space Systems Design*
(D. L. Akin). Dos problemas de clase con solución publicada, descargados el 2026-12-08 y extraídos con `pdftotext`:
- «Lecture #02 (Rocket performance) problems»:
  <https://spacecraft.ssl.umd.edu/academics/483F24/483F24L02.performance/483F24L02_probs_solns.pdf>.
- «Lecture #03 (Systems analysis)»:
  <https://spacecraft.ssl.umd.edu/academics/483F24/483F24L03.sysanal/483F24L03_probs_solns.pdf>.

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_umd_enae483_etapas.py`.
- Tests de dominio: `tests/test_aero_etapas_dimensionado.py`. Incluyen:
  - barrido por fuerza bruta del reparto en tres etapas;
  - diferencias finitas de la carga a Δv constante;
  - equivalencia Isp ↔ c;
  - rechazos.

**Tolerancia.** Una unidad de la última cifra significativa impresa.
- En los enteros, los ceros finales son de relleno. La propia solución redondea a 3-4 cifras: «31,270» y «336,400»
  frente a los 31 269 y 336 419 que ella misma usa en (h). Lo comprueba `test_la_fuente_usa_las_masas_exactas`.
- En los decimales, los ceros finales cuentan.

**Motor nuevo:**
- `cohete_multietapa`: velocidad de salida por etapa (`exhaust_velocity`), vistas δ y ε por etapa, `gross_mass_kg`,
  `payload_per_inert(k)` y `payload_per_propellant(k)` (∂m_pl/∂m a Δv constante).
- `dimensionar_etapas(delta_v=[…] | delta_v_total=…)`, sobre `rocket.stage_sizing` y `rocket.optimal_stage_split`:
  - con los Δv dados: r = e^(−Δv/c), λ = r − δ, m0,k = m0,k+1/λk;
  - con el Δv total: reparto óptimo por Lagrange, rk = ck·μ·δk/(ck·μ − 1), con μ por bisección.
  - Segundo camino: las masas obtenidas, pasadas por `multistage`, reproducen los Δv.

| Problema | Cantidades | Coinciden |
|---|---|---:|
| L02 (1a)-(1e): m0, δ1, δ2, ε1, ε2, m0,2 del Atlas V 501 | 6 | 6 |
| L02 (1h)-(1j): mf,1, Δv1, mf,2, Δv2, Δv total | 5 | 5 |
| L02 (1k)-(1l): ∂mpl/∂min,1 = −0.1594, ∂mpl/∂mpr,1 = 0.02936 | 2 | 2 |
| L03 (1): r1, r2, λ1, λ2 y masas de las dos etapas (Δv = 4750 + 4750 m/s) | 10 | 10 |
| L03 (2): reparto óptimo Δv1 = 2822, Δv2 = 6679 m/s y masas | 8 | 8 |
| **Total** | **31** | **31** |

**Excluido (2):**
- L02 (1f)-(1g).
- L03 (3)-(5).

Usan las regresiones empíricas ε(M) de las diapositivas del curso, que no son un modelo del motor; L03 (4)-(5)
parten además de esos valores.

**No soportado (1):** L02 (2), etapas en paralelo, con aceleradores GEM 63 que se sueltan a mitad de la combustión
del núcleo.

**Ítems:**
- AM-14 pasa a OFICIAL.
- AM-14d (nuevo) es OFICIAL.

**Qué no prueba:**
- Solo estos dos problemas.
- No se cubren las etapas en paralelo.
- El reparto óptimo supone δ fija por etapa: es el modelo del problema.
