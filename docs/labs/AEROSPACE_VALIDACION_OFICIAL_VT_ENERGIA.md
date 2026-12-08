# AerospaceLab — validación oficial: ecuación de la energía (Virginia Tech AOE 4134, cap. 3)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «3. Angular Momentum and Energy», pp. 6-10,
cinco ejemplos. Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/3AngularMomentumEnergy.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_vt_energia.py`.
- **Tests de dominio:** `tests/test_aero_energia_orbital.py`.
- **Tolerancia:** una unidad del último dígito impreso.
- **Datos (JGM-2):** μ = 3.9860×10⁵ km³/s² y R = 6378.1363 km.

| Ejemplo | Entrada pública | En alcance | Coinciden | Discrepan (`xfail`) |
|---|---|---:|---:|---:|
| ej1: v a 300 km tras lanzar a 3 km/s (AS-32) | `energia_orbital` | 2 | 2 | 0 |
| ej2: φ = 30°, r_max/r_min, alturas y velocidades (AS-02) | `orbita_desde_apagado` | 8 | 6 | 2 (r_max, h_max) |
| ej3: lanzamiento vertical, altura máxima (AS-32) | `energia_orbital` | 2 | 0 | 2 (r_max, h_max) |
| ej4: 15 km/s, En y V∞ (AS-32 y AM-10) | `energia_orbital`, `exceso_hiperbolico` | 4 | 4 | 0 |
| ej5: v_esc desde la superficie (AS-32 y AM-10) | ídem | 2 | 2 | 0 |
| **Total** | | **18** | **14** | **4** |

**No soportado:** 1 valor, ej5 en mi/s (6.7469). El motor no admite millas; su rechazo se comprueba en el test.

**Diagnóstico.** Las cuatro discrepancias salen de En = −57.9947 redondeada. En ej3, r_max = 3.986×10⁵/57.9947. En
ej2, la fuente obtiene r_max como la suma de raíces de su cuadrática con el coeficiente redondeado,
6873.0418 − 363.6935. Se reproduce en `test_diagnosticos` y se acota a ≤ 0.01 km.

**Evidencia independiente** (dominio):
- la vis-viva coincide con la velocidad en el apoapsis de `burnout_orbit`;
- el escape coincide con `hyperbolic_excess`;
- el r_max vertical es el límite γ → 0 del apagado;
- caso en el borde de r_max (v² ligeramente negativo);
- En = 0 exacta;
- rechazos de entradas.

**Mutaciones.** 5 de 5 muertas.

**Alcance.** La validación cubre solo los ejemplos con nombre (reglas 1-2).
