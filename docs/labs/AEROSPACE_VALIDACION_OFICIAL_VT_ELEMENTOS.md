# AerospaceLab — validación oficial: elementos desde (r, v) en casos especiales (Virginia Tech AOE 4134, cap. 9)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «9. Orbit in Space», pp. 15-19: algoritmo,
casos especiales (ecs. 45-48) y ejemplo resuelto. Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/9OrbitInSpace.pdf>.

**Tolerancia.** Una unidad del último dígito impreso.

## Elementos desde (r, v), órbita ecuatorial (AS-11b)

- **Test:** `tests/test_aero_validacion_oficial_vt_elementos.py`.
- **Entrada pública:** `problems.elementos_orbitales`. Motor: `lambert.elements_from_state_general` (`ae-lambert/3`).
- **Enunciado:** μ = 1 DU³/TU²; r = −√(1/2) î + √(1/2) ĵ DU; V = 1/2 ĵ DU/TU. Las componentes se transcriben tal como las escribe la fuente: `sqrt(1/2)` y `1/2`.
- **Resultado de la fuente:** elipse ecuatorial retrógrada (i = 180°, n = 0). Ω y ω quedan indefinidos; la fuente da ϖ.

| Magnitud | Oficial | Motor | Resultado |
|---|---|---|---|
| r, V | 1 DU, 0.5 DU/TU | exactos | coinciden |
| En | −0.875 DU²/TU² | −0.875 | coincide |
| a | 0.5714 DU | 0.571429 | coincide |
| h_z, h | −0.3535, 0.3535 DU²/TU | −0.353553 | coinciden (la fuente trunca; está dentro de una unidad) |
| e_x, e_y | 0.5303, −0.7071 | 0.530330, −0.707107 | coinciden |
| e | 0.8839 | 0.883883 | coincide |
| i | 180° | 180° | coincide |
| n | 0 | 0 | coincide |
| Ω, ω | indefinidos | `None` | coinciden |
| ϖ | 306.87° | 306.8699° | coincide |
| ν | 171.85° | 171.8699° | **discrepa** (`xfail` estricto) |

**Diagnóstico de ν.** La fuente redondea cos ν a −0.9899 antes de aplicar arccos. Con los datos sin redondear,
cos ν = −0.875/0.883883 = −0.989949, que da 171.870°; arccos(−0.9899) = 171.854°. Además, su denominador impreso
«(1)(0.8939)» es una errata: usa 0.8839.

**Recuento.** 13 en alcance: 12 coinciden y 1 discrepa. Hay 0 no soportados y 2 excluidos por ser pasos
intermedios no pedidos (1/a y cos ϖ). Los «indefinidos» de Ω y ω se comprueban aparte.

**Convención.** Para órbitas retrógradas, ϖ y l son ángulos geométricos desde X, como en Lutze. Vallado (la
convención que sigue `state_vector.state_from_elements`) da 360° − ϖ. Los tests de ida y vuelta fijan esa
relación.

**Erratas de la fuente que no afectan al resultado.**
- En la ec. 45, la regla del cuadrante de u está invertida («r·k < 0 → u < 180°»).
- En la ec. 48, la regla de l usa r·k en lugar de r·ĵ.
- El motor usa r_z ≥ 0 para u y r_y ≥ 0 para l.
- Ninguno de los dos casos interviene en el ejemplo.

## Evidencia independiente y límites

Tests de dominio en `tests/test_aero_elementos_casos_especiales.py`:
- **Ida y vuelta** con `state_from_elements`, que tiene su propia rotación 3-1-3 y sus propios casos especiales. Son 40 casos generados: general, ecuatorial (pro/retrógrado), circular inclinada y circular ecuatorial.
- **Caso general** idéntico a `elements_from_state`, ya validado en AS-11.
- **Casos cerrados a mano.**
- **Hipérbola.**
- **Fallo cerrado:** cerca de la parábola, |En| ≤ 1E-30·μ/r da UNSUPPORTED; más cerca aún, p = a(1 − e²) cancela y la comprobación lo rechaza.
- **Entradas inválidas** y mezcla de unidades canónicas y SI.

**Comprobación interna del motor.** Reconstruye r y v desde (p, e, ángulos) y los compara con los datos.

**Mutaciones.** 9 de 9 muertas: cuadrantes de ϖ, l y u, sentido retrógrado en ϖ y l, umbrales de ecuatorial y circular, ángulo de la circular inclinada y signo de la entrada exacta.

**Lo que no está probado con caso oficial:**
- los casos circulares (u y l);
- la elipse ecuatorial prograda;
- el umbral de degeneración 1E-30, que es una elección del motor y no viene de la fuente.

El caso oficial valida solo el ejemplo con nombre (reglas 1-2).
