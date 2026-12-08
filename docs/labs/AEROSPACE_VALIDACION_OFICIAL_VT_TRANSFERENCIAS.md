# AerospaceLab — validación oficial: transferencias heliocéntricas canónicas (Virginia Tech AOE 4134, cap. 6)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «6. Changing Orbits», pp. 8-19, cinco ejemplos.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/6ChangingOrbits.pdf>.

- **Test:** `tests/test_aero_validacion_oficial_vt_transferencias.py`.
- **Tests de dominio:** `tests/test_aero_transferencia_canonica.py`.
- **Motor:** `orbital/canonical_trip.py` (`ae-canonical-trip/1`).
- **Entradas públicas:** `problems.transferencia_tangente_perihelio` y `problems.ida_y_vuelta_canonica`.
- **Tolerancia:** una unidad del último dígito impreso.
- **Datos:** unidades canónicas del Sol, μ = 1 AU³/TU², 1 AU/TU = 29.7848 km/s y 1 TU = 58.1328 días.

| Ejemplo | Ítem | En alcance | Coinciden | Discrepan (`xfail`) |
|---|---|---:|---:|---:|
| U-Hoh: Hohmann Tierra (1 AU) → Urano (19.28 AU), ΔV y TOF (pp. 8-9) | AT-10 | 12 | 9 | 3 (V_aT = 0.0175, 15.9378 km/s, 5896.956 d) |
| U-fase: ángulo de fase en el lanzamiento (p. 11) | AT-10 | 3 | 2 | 1 (111.348°) |
| esc: ΔV de escape del sistema solar desde 1 AU (p. 9) | AT-10 | 1 | 1 | 0 |
| U-par: parábola tangente en 1 AU, llegada no tangente a 19.28 AU (pp. 12-13) | AT-10 | 10 | 8 | 2 (φ, 10.413 km/s) |
| M: ida y vuelta Tierra → Marte (1.524 AU) con conjunción en la época (pp. 14-19) | AT-11 | 69 | 66 | 3 (espera 11.7586 TU y 683.56 d; Marte 44.46° en el diario) |
| **Total** | | **95** | **86** | **9** |

**No soportado:** ninguno.

## Diagnóstico de las discrepancias

Cada una se reproduce en `test_diagnosticos`.

**Intermedios redondeados:**
- 0.5351·29.7848 = 15.9378.
- 101.4394·58.1328 = 5896.956.
- π − 1.1982 = 1.94339 rad, es decir 111.348°.
- 0.3496·29.7848 = 10.413.
- **Espera hasta el lanzamiento en M.** Con n2 = 0.5315 redondeado sale 11.7585 TU. La fuente da 11.7586 y el
  motor 11.7593. No se reproduce exactamente; `test_espera_acotada` acota la diferencia a ≤ 1E-3 TU.

**Erratas:**
- V_aT se escribe 0.0175 y 0.0715 en líneas consecutivas.
- 153.671/2 = 76.8355, no 76.838.
- El diario da Marte en 44.46° en t_L1; la fase de la misma fila es 44.36°.

**Coinciden dentro de la tolerancia** aunque la fuente redondea o trunca: 16.15 años, 1.9434 rad, cos ν = −0.8962,
22.74 km/s, 5.5960 km/s y 1.8715 años.

## Evidencia independiente (dominio)

- **Oráculo en float** para seis transferencias (elipse y parábola):
  - el TOF por integración de Simpson de dt = r²/h dν;
  - ΔV2 como diferencia de vectores 2D.
- La Hohmann coincide con la elipse cuyo afelio está en r2.
- Una elipse no tangente cuesta más ΔV que la Hohmann y tarda menos.
- En la parábola, φ = ν/2 y ΔV1 = √2 − 1.
- Afelio con cos ν2 = −1 − 1E-49 por redondeo.
- Frontera justo fuera del afelio, que da UNSUPPORTED.
- **Ida y vuelta aleatoria** (20 casos), comprobada en float:
  - la fase de la época propagada;
  - la oposición en el regreso;
  - t4 = 2·TOF + espera;
  - las esperas caen en [0, periodo sinódico).
- Rechazos de entradas, como unidades SI mezcladas o μ ≠ 1.

## Mutaciones

Mueren 16 de 20. Las cuatro restantes no se cuentan como muertas:
- **Tres mutantes equivalentes** dentro del alcance:
  - la reducción de la fase a (−π, π], que en el alcance ya cae ahí;
  - el borde x ≥ π;
  - +π frente a −π módulo 2π.
- **Una rama muerta, eliminada:** w < 0 es inalcanzable porque r2 > r1.

## Alcance

La validación cubre solo los ejemplos con nombre (reglas 1-2).

**No probado con caso oficial:**
- la elipse dada por su semieje mayor (AT-10e, ORACULO);
- las transferencias hacia dentro (rechazadas como UNSUPPORTED);
- la ida y vuelta con fase no nula en la época, que solo tiene oráculo.
