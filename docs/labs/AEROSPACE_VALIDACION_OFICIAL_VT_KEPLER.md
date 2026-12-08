# AerospaceLab — validación oficial: estado tras Δν con funciones f y g (Virginia Tech AOE 4134, cap. 10)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «10. Kepler's Problem», pp. 9-11. Son dos
ejemplos con el mismo enunciado: uno en forma de anomalía verdadera y otro en forma de anomalía hiperbólica.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/10KeplersProblem.pdf>.

**Tolerancia.** Una unidad del último dígito impreso.

## Estado tras Δν (AS-21b)

- **Test:** `tests/test_aero_validacion_oficial_vt_kepler.py`.
- **Entrada pública:** `problems.estado_tras_delta_nu`. Motor: `state_vector.state_after_true_anomaly_change` (`ae-state-vector/3`).
- **Enunciado:** μ = 1 DU³/TU²; r0 = î + ĵ DU; V0 = 2 k̂ DU/TU; Δν = 60°. Se piden r y V. Es una hipérbola que parte del periapsis.

| Grupo | En alcance | Coinciden | Discrepan (`xfail` estricto) |
|---|---:|---:|---:|
| h (vector y módulo 2√2), En, a, e, φ0, ν0, ν | 10 | 10 | 0 |
| r, f, g, componentes de r, \|r\| | 7 | 6 | 1 (\|r\| = 2.4034: la fuente trunca 2.40345, obtenido de f y g redondeados; ella misma da r = 2.4035 en el paso 10) |
| ḟ, ġ, componentes de V, \|V\| | 6 | 6 | 0 |
| Ejemplo 2: F0, F, TOF | 3 | 2 | 1 (TOF = 1.0826: errata; la línea siguiente usa 1.0836, que es lo que da su propia expresión) |
| **Total** | **26** | **24** | **2** |

**Detalles del recuento:**
- |h| = 2√2 se compara con la expresión oficial evaluada (tolerancia 1E-45), no con un decimal elegido.
- **Excluidos** (pasos intermedios): cosh F, la energía recalculada «As before!» y 1/(2a).
- **No soportados:** 0.

## Evidencia independiente y límites

**Comprobaciones internas del motor:**
- f·ġ − ḟ·g = 1;
- conservación de h (3 componentes) y de la energía;
- |r| por la ecuación de la órbita;
- f y g por la forma en anomalía excéntrica o hiperbólica, con el tiempo de Kepler de `orbit_state` (otro módulo).

ḟ usa la forma sin singularidad, (μ/h)[(v_r0/h)(1 − cos Δν) − sen Δν/r0]. Es algebraicamente igual a la de
Lutze y Curtis, pero vale en Δν = 180°.

**Tests de dominio** (`tests/test_aero_estado_tras_delta_nu.py`):
- **28 casos generados** (20 elipses, 8 hipérbolas) contrastados con `propagate_state`: variables universales y Stumpff, otro algoritmo, a tolerancia 1E-18. En los 2 casos restantes ν0 + Δν cae fuera de las asíntotas, y el test exige ese error concreto.
- Ida y vuelta Δν / −Δν.
- Circular con tiempo exacto.
- Más de media vuelta y Δν = 180°.
- Hipérbola entrante que cruza el periapsis.
- Δν inválidos.
- Parábola: UNSUPPORTED.
- Mezcla de unidades.

**Mutaciones.** 8 de 8 muertas. Una mutación sin efecto se descartó.

**Lo que no está probado con caso oficial:**
- la elipse;
- Δν negativo;
- la parábola, que no está soportada.

El caso oficial valida solo el ejemplo con nombre (reglas 1-2).
