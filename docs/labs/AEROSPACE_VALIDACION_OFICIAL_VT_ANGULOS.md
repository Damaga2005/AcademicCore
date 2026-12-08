# AerospaceLab — validación oficial: ángulos de observación desde el sidéreo local (Virginia Tech AOE 4134, cap. 12)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «12. Satellite Look Angle», pp. 5-6.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/12SatelliteLookAngle.pdf>.

**Tolerancia.** Una unidad del último dígito impreso.

## Ángulos desde el ángulo sidéreo local (TV-16)

- **Test:** `tests/test_aero_validacion_oficial_vt_angulos.py`.
- **Entrada pública:** `problems.angulos_observacion`, con `local_sidereal` y longitudes en DU (modo canónico nuevo). Motor: `ground.look_angles`.
- **Enunciado:** GEO en el plano ecuatorial, r = (4.6669, 4.6669, 0) DU. La estación de Blacksburg está a latitud 37° 12.8' (se transcribe «37 deg 12.8 arcmin»), con ascensión recta de 90°. La Tierra es esférica y la estación está en R = 1 DU.

| Magnitud | Oficial | Motor | Resultado |
|---|---|---|---|
| ρ_N | −0.8225 DU | −2.822469 | **discrepa** (`xfail` estricto: errata; la fuente usa −2.8225 dos líneas después y su \|ρ\| lo confirma) |
| ρ_E | −4.6669 DU | −4.6669 | coincide |
| ρ_D | −2.7167 DU | −2.716669 | coincide |
| \|ρ\| | 6.0932 DU | 6.093158 | coincide |
| AZ | 238.83° | 238.8351° | coincide |
| EL | 26.48° | 26.4781° | coincide |

**Recuento.** 6 en alcance: 5 coinciden y 1 discrepa (errata). Hay 0 no soportados y 4 excluidos por ser pasos
intermedios no pedidos: la latitud decimal, r en NED, tan AZ y sen EL.

## Evidencia independiente y límites

Tests de dominio en `tests/test_aero_angulos_canonicos.py`:
- **Metamórfico:** el mismo caso en km, con R = 6378 km, da los mismos AZ/EL a 1E-40 y un alcance escalado.
- **Latitud** en grados y minutos con N/S, frente al valor decimal y por simetría.
- **NED = (−S, E, −Z).**
- **Rechazos:** fecha, refracción o altura SI en modo canónico; θ ausente; mezcla de unidades; minutos ≥ 60.

**Mutaciones.** 5 de 5 muertas: signo S, minutos/60, límite de minutos, etiqueta de unidades y signo de NED.

**Lo que no está probado con caso oficial:**
- el elipsoide (f > 0);
- la altura de la estación ≠ 0;
- ρ̇ y la ruta por fecha juliana, que van en TV-04.

El caso oficial valida solo el ejemplo con nombre (reglas 1-2).
