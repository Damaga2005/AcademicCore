# AerospaceLab — validación oficial: órbita sol-síncrona e inclinación crítica (Virginia Tech AOE 4134, cap. 14)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «15. Topics In Astrodynamics» (fichero
`14AstrodynamicTopics.pdf`), pp. 1-2. Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/14AstrodynamicTopics.pdf>.

- **Tests:** `tests/test_aero_validacion_oficial_vt_j2.py`, que incluye los tests de dominio del modo canónico.
- **Tolerancia:** una unidad del último dígito impreso.

| Ítem | Magnitud | Oficial | Motor | Resultado |
|---|---|---|---|---|
| AS-23c | inclinación crítica | 63.4349° | 63.43495° | coincide |
| AS-22 | Ω̇ requerida | 0.9856°/día | 0.985626 | coincide |
| AS-22 | a | 1.0627 DU | 1.062714 | coincide |
| AS-22 | n | 0.9128 rad/TU | 0.912799 | coincide |
| AS-22 | cos i | −0.1224 | −0.122387 | coincide |
| AS-22 | i | 97.03° | 97.0299° | coincide |

**Recuento.** 6 en alcance y 6 coinciden. Hay 0 discrepancias, 0 no soportados y 1 excluido: la línea de
conversión de unidades, que es aritmética de la fuente.

**Modo canónico nuevo.** `orbita_sol_sincrona(mu="1 DU^3/TU^2", body_radius=DU, time_unit=TU)`: el motor pasa μ a SI
y expone `a_du`, `mean_motion_rad_tu` y `cos_inclination`. `inclinacion_critica` es una entrada pública nueva.

**Evidencia independiente:**
- igualdad con la ruta SI;
- simetría prógrada/retrógrada;
- rechazos (falta TU, AU, μ SI con TU, `a_du` sin unidades canónicas);
- la comprobación interna existente, Ω̇ por `j2_rates` = 360°/año.

**Mutaciones.** 4 de 4 muertas.

**Lo que no está probado:**
- el diseño Molniya (AS-23): la fuente da e = 0.7, i = 63.4° y T = 12 h sin desarrollo resuelto;
- las órbitas sol-síncronas excéntricas.
