# Gate: CI-7 ola 26 — el Monte Carlo de la página se configura (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 (Monte Carlo) · Gates
previos `GATE-CIRCUITS-LAB-CI7-22.md` y `-24.md`, que dejaban abierto que la página usaba un
ejemplo fijo.

## 1. Veredicto

**Hecho para el divisor de la página. CI-7 sigue sin cierre formal.**

- `circuits/mc_config.py`:
  - `ConfigMC` (iteraciones, tolerancia en %, distribución y semilla) con validación;
  - `distribuciones` lo traduce a las distribuciones del motor;
  - `sigma_relativa` da σ_R/R.
- Convenciones declaradas:
  - **uniforme**: U[R(1 − t), R(1 + t)];
  - **normal**: t = 3σ, con los límites duros del motor en R(1 ± 2t) (6σ). Una muestra fuera es
    una iteración fallida, no se recorta. Por eso la normal exige t < 50 %.
- Vista `ui/mc_config.py`, visible solo con `MONTE_CARLO`. Acepta coma decimal y «%». Si la
  combinación no vale, lo dice. Con una configuración no válida la página **no corre**: no lanza
  el trabajo y lo dice en la salida y en el estado.
- Página: el `MONTE_CARLO` usa las iteraciones, la tolerancia, la distribución y la semilla del
  panel, con los valores nominales de R1 y R2 del circuito. Sin configuración (llamada directa a
  `_execute`) sale el ejemplo de la ola 22 con el mismo digest.

## 2. Evidencia

`tests/test_circuits_ci7_ola26_mc_config.py`: **26** pruebas.

| Qué | Oráculo |
|---|---|
| 14 rechazos y los bordes válidos (1, 10 000, 99,9 %, normal 49,99 %, semilla 0) | casos construidos |
| límites de las distribuciones (t = 1, 5, 12,5 %) | `Fraction` exacta |
| σ de la uniforme | (b − a)/√12 con `mpmath` (1e-25) |
| motor, uniforme 2 %, 60 iteraciones | todas las R dentro de [980, 1020] Ω y ocupando el intervalo |
| motor, normal 3 %, 400 iteraciones | media 1000 Ω y σ 10 Ω de R1 y R2, y σ_V = √2·(5/4000)·σ_R, ±3 errores típicos |
| semilla | misma semilla, mismo digest; otra semilla, otro |
| panel no válido | no se lanza el trabajo; con uno válido, el trabajo recibe la `ConfigMC` |

Las comprobaciones estadísticas valen para **esas** semillas y tamaños. No prueban el generador
del motor en general.

Mutaciones a mano: **19**, todas detectadas.
- Bordes de la validación.
- Las fórmulas de las dos distribuciones y de σ.
- La coma decimal y la revalidación al cambiar de distribución.
- La visibilidad del panel y que no se corra con una configuración no válida.
- Que el trabajo reciba la configuración, y que se usen sus iteraciones, su semilla y sus
  distribuciones.

Se ejecutaron con `-B` y sin `__pycache__` (ver el gate 24).

## 3. Lo que queda abierto

- Solo el divisor de la página: no se elige **qué** parámetros varían ni en un circuito del
  proyecto.
- Tolerancias distintas por componente; correlación entre parámetros.
- CI de GitHub: ver el gate 24.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 24 a 28: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf`
ni `external` (detalle en `docs/testing/TEST-SUITE.md`).
