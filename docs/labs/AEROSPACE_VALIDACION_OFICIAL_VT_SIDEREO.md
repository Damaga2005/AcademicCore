# AerospaceLab — validación oficial: tiempo sidéreo local (Virginia Tech AOE 4134, cap. 13)

**Fuente.** Virginia Tech AOE 4134 *Astromechanics*, apuntes «13. Time Considerations - Local Sidereal Time», pp. 1-6.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/13LocalSiderealTime.pdf>.

**Test.** `tests/test_aero_validacion_oficial_vt_sidereo.py`.

**Entradas públicas.** `problems.tiempo_sidereo` y `problems.tiempo_sidereo_desde_epoca`.
Motor: `orbit_state.sidereal_time` y `orbit_state.sidereal_time_from_epoch`.

**Enunciado.**
- Hora: 1:45:30.0 PM EST del 5 de diciembre de 2001. Se transcribe como `13:45:30.0 UTC-05:00`, porque la fuente
  dice «add 5 hours».
- Lugar: Blacksburg, longitud 80° 24.5 min W.
- Método 1: θgST = 100.7147308° el 1-ene-2001 a las 0 h (dato del enunciado).

**Tolerancia.** Una unidad del último dígito impreso.

## Recuento

| Concepto | Valores |
|---|---:|
| En alcance | 10 |
| Coinciden | 5 |
| Discrepan (`xfail` estricto) | 5 |
| No soportados | 0 |
| Excluidos | 0 |

## Casos

| Caso | Oficial | Motor | Resultado |
|---|---|---|---|
| JD0 | 2452248.5 | 2452248.5 | coincide |
| T_UT1 | 0.01926078 | 0.019260780287 | coincide |
| θgST0 | 73.8635304° | 73.8635407° | **discrepa**: la fuente redondea T a 0.01926078; con ese T su polinomio da exactamente 793.8635304 |
| θgST (método 2) | 356.0089096° | 356.0089200° | **discrepa**: misma causa |
| θLST (método 2) | 275.6006° | 275.60059° | coincide |
| ED (método 1) | 338.78159722 | 338.78159722 | coincide |
| θgST sin reducir (método 1) | 122396.0089° | 122396.00892° | coincide |
| θgST (método 1) | 356.008896° | 356.0089198° | **discrepa**: errata de la fuente; su propia expresión da 356.0089197 |
| θLST (método 1) | 275.6005627° | 275.6005865° | **discrepa**: arrastra la errata |
| θLST (método 1, segundos) | 24.3506 s | 24.1408 s | **discrepa**: arrastra la errata (18h 22′ coinciden) |

Las 5 discrepancias se explican por defectos demostrados de la fuente: el redondeo de T y una errata aritmética.
No se ha cambiado el motor para reproducirlas.

## Otras comprobaciones

- **Tests de dominio** (`tests/test_aero_tiempo_sidereo.py`):
  - GMST frente a GMST82 de SOFA/ERFA, con 1E-5° en cualquier hora y 5E-8° a 0 h;
  - tasa sidérea;
  - desfase horario y longitud E/O;
  - entradas inválidas;
  - fallo cerrado.
- **Mutaciones:** 6 de 6 muertas.

**Alcance.** UT1 se toma igual a UT, sin DUT1. Coinciden estos 5 valores con nombre y eso no prueba la corrección
general.
