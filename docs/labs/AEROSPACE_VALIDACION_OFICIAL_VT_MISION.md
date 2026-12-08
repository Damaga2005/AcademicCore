# AerospaceLab — validación oficial: misión Tierra-Marte por cónicas empalmadas (Virginia Tech AOE 4134, cap. 7)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «7. Mission Analysis (Patched Conic Approach)»,
pp. 2-13. Es un ejemplo continuo de salida, llegada con captura y sobrevuelo. Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/7MissionAnalysis.pdf>.

**Tolerancia.** Una unidad del último dígito impreso.

## Misión completa (AS-13b)

- **Test:** `tests/test_aero_validacion_oficial_vt_mision.py`.
- **Entrada pública:** `problems.mision_conicas_empalmadas`. Motor: `patched_mission.patched_conic_mission` (`ae-patched-mission/1`).

**Enunciado transcrito:**
- **Transferencia:** tangente a la órbita terrestre, con periodo de 2 años («2 yr»; 1 año = 2π TU del Sol).
- **Radios:** r1 = 1 AU; r_Marte = 1.524 AU.
- **Velocidades de referencia:** 29.784852 km/s (Sol) y 7.9053661 km/s (Tierra).
- **Marte:** μ = 4.305×10⁴ km³/s², R = 3380 km.
- **Maniobras:** aparcamiento de 1.05 DU, captura a 1.1 DU y sobrevuelo «sobre» el planeta (β3 = β2 − δ).

| Tramo | En alcance | Coinciden | Discrepan (`xfail` estricto) |
|---|---:|---:|---:|
| Transferencia (a, e, V1) | 3 | 3 | 0 |
| Salida (ΔV1, V∞, V_bo, ΔV_bo, e, ν∞, β1, θL) | 8 | 8 | 0 |
| Llegada (V2, cos φ2, φ2, Vc2, V∞², V∞, tan β2, β2, SU, V∞ DU, V_p, ΔV_capt, e, ν∞, θ_capt) | 15 | 8 | 7 |
| Sobrevuelo (δ, β3, V3, tan φ3, φ3, En, h) | 7 | 6 | 1 |
| **Total** | **33** | **25** | **8** |

**Diagnósticos de las discrepancias.** Cada uno se reproduce en `test_diagnosticos`; además, `test_discrepancias_acotadas`
acota cuánto se aleja cada valor.
- **V∞ en DU de Marte, V_p, e y δ:** la fuente arrastra V∞ = 0.3071 AU/TU redondeado (0.3071·29.784852/3.5688 = 2.56303).
- **tan β2, β2 y θ_capt:** V2 cos φ2 − Vc2 ≈ −0.042 cancela y amplifica el redondeo de φ2 = 21.61°.
- **ΔV_capt = −1.9462:** transposición de cifras. Con los valores de la propia fuente sale −1.94264.

**Recuento.** 0 no soportados y 0 excluidos.

## Evidencia independiente y límites

**Comprobaciones internas del motor:**
- V∞ por componentes;
- conservación de h heliocéntrico;
- V∞·d = r_p·V_p (ec. 24);
- e² por h y En;
- V3 por componentes, y |V3 − Vc| = V∞ (el sobrevuelo conserva V∞).

**Tests de dominio** (`tests/test_aero_mision_conicas.py`):
- **Hohmann en forma cerrada** (3 destinos). El motor llega por otro camino: energía, h y ley de cosenos.
- **Simetría sobre/bajo** en Hohmann.
- **Periodo equivalente a a.**
- **Velocidad de referencia** desde (μ, R).
- **Fallos:** a ≤ r1; destino fuera del afelio o interior; periapsis bajo la superficie; datos ambiguos o en unidades inválidas.

**Mutaciones.** 9 de 10 muertas. El superviviente, θL = ν∞ (sin β1), es equivalente en el alcance: con salida
tangente en el perihelio, φ1 = 0 y β1 ≡ 0. El motor no admite otra geometría de salida.

**Lo que no está probado:**
- transferencias no tangentes en la salida;
- llegada tras el afelio (φ2 < 0);
- planetas interiores;
- órbitas no coplanarias.

El caso oficial valida solo el ejemplo con nombre (reglas 1-2).
