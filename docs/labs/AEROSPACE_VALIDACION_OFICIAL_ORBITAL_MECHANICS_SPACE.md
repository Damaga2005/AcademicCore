# AerospaceLab — validación con los ejemplos resueltos de *Orbital Mechanics Notes* (regla 11)

> **Estado 2026-12-08 (undécimo corte de A-01).** Primer caso publicado para cinco motores que no tenían ninguno:
> - elementos ↔ estado;
> - propagación de (r, v) con variables universales;
> - Kepler hiperbólico en el tiempo;
> - cónica desde (r, v, ν);
> - sombra con la línea de ápsides al Sol.
>
> **Resultado:** 58 cifras coinciden y 8 discrepan (`xfail` estricto con diagnóstico). Hay 0 no soportados y 1 excluido.
>
> Ejecutado en local (Linux, Python 3.13); **la CI de GitHub no se ha ejecutado**. Una coincidencia valida solo
> el apartado nombrado, no la corrección general del motor (reglas 1-2).

## Fuente

B. W. Weber, *Orbital Mechanics Notes*, University of Connecticut, licencia CC-BY-4.0:
<https://orbital-mechanics.space>, consultada el 2026-12-08. Páginas usadas, todas bajo ese dominio:

| Id | Página | Contenido |
|---|---|---|
| E0 | `/classical-orbital-elements/orbital-elements-and-the-state-vector/` | (r, v) → elementos y vuelta |
| E1 | `/time-since-periapsis-and-keplers-equation/elliptical-orbit-example/` | elipse: t hasta ν = 120°, ν tras 3 h |
| E2 | `/time-since-periapsis-and-keplers-equation/elliptical-orbit-time-in-shadow/` | sombra con los ápsides al Sol |
| E3 | `/time-since-periapsis-and-keplers-equation/hyperbolic-trajectory-example/` | hipérbola: t hasta ν = 100°, ν, r, v 3 h después |
| E4 | `/time-since-periapsis-and-keplers-equation/universal-variables-example/` | (r0, v0, ν0) → ν tras 1 h (χ) |
| E5 | `/time-since-periapsis-and-keplers-equation/universal-lagrange-coefficients-example/` | (r0, v0) → (r, v) tras 60 min |

**Qué tipo de fuente es.** Son apuntes de curso universitario con ejemplos resueltos y publicados por su autor.
**No** son un examen oficial ni una clave de respuestas. Se catalogan aparte, como Braeunig: son una referencia
publicada, no una verdad garantizada.

**Constantes.** μ (y el radio terrestre de E2 y E3) **solo aparece en los bloques de código** de cada ejemplo,
no en el texto. El test transcribe esos valores de la propia página:
- μ = 3,986004418×10⁵ km³/s² en E1–E5 (código Python; E1 también da una variante MATLAB con 3,986×10⁵);
- μ = 3,986×10⁵ km³/s² en E0;
- R = 6 378 km en E2 y R = 6 378,1 km en E3.

**Páginas no revisadas.** Cinco páginas teóricas del capítulo de Kepler no se revisaron en busca de más ejemplos:
`elliptical-orbits`, `parabolic-trajectories`, `hyperbolic-trajectories`, `the-lagrange-coefficients` y
`universal-variables`. El resto del sitio (Lambert, maniobras, interplanetario, etc.) tampoco se ha
revisado en este corte.

## Método

- Test: `tests/test_aero_validacion_publicada_orbital_mechanics_space.py`.
- Cada caso **solo transcribe** el enunciado como texto «valor unidad» (`"9600 km"`, `"3 hr"`, `"120 deg"`,
  `"19646.883 km^2/s"`) y la cifra impresa. El motor hace todas las cuentas a través de `problems.py`:
  - `elementos_desde_estado`, `estado_desde_elementos(h=...)` y `propagar_estado`;
  - `elipse_por_apsides`, `tiempo_entre_anomalias` y `anomalia_tras` (por perigeo y apogeo);
  - `sombra_linea_apsides`;
  - `hiperbola_desde_estado(altitude=...)`, `tiempo_hiperbolico` y `anomalia_tras_hiperbola` (por perigeo y su velocidad);
  - `anomalia_tras_desde_r_v`.

  El test no deriva datos ni opera con las salidas.
- E3 pregunta por el estado «3 h después» de ν = 100°. El test transcribe ν0 = 100° y Δt = 3 h. La página
  rotula el resultado «after 4.15 hr» desde el perigeo; esa cifra no se transcribe.
- Tolerancia: una unidad del último dígito impreso. En notación científica es una unidad del último
  dígito de la mantisa: 1,6318E+05 → 10 km. Los enteros (−3000, 9128, 3) tienen tolerancia 1.
- Las discrepancias son `xfail(strict=True)`. Si un día pasaran, el test fallaría y obligaría a revisar
  el diagnóstico.

## Motor nuevo o ampliado en este corte

Para que el motor dé lo que preguntan los enunciados, se añadió lo siguiente (detalle en `CHANGELOG.md`):

- `orbit_state` (`ae-orbit-state/2`):
  - `propagate_hyperbolic_anomaly`: Kepler hiperbólico por Newton. Segundo camino: r = a(1 − e cosh F) y el
    tiempo de vuelta con `hyperbolic_time`.
  - `propagate_from_radius_speed_anomaly`: e es la raíz única de a·e² + r cos ν·e + (r − a) = 0. Si hay
    dos raíces válidas, devuelve UNSUPPORTED. χ = √(−a)ΔF o √a·ΔE. Segundo camino: `propagate_state`
    sobre el estado plano.
  - `apse_line_shadow`: forma cerrada ν = φ ± asin(R/ρ). Segundo camino: bisección y arco de apogeo directo.
- `lambert.OrbitalElements` (`ae-lambert/2`): v_r, v_⊥, r_p y vistas en km de h, N y e.
- `state_vector` (`ae-state-vector/2`): entrada por h; componentes perifocales; χ en √km, α en 1/km, r0, v_r0 y
  r_p de (r0, v0).
- `statement`: magnitud `specific_angular_momentum` (m²/s, km²/s) y la unidad `hr`.

## Recuento

| Clase | Número |
|---|---:|
| En alcance (cifras impresas con su dato en la página) | 66 |
| Resueltas por el motor y coincidentes | 58 |
| Discrepantes (`xfail` estricto) | 8 |
| No soportadas | 0 |
| Excluidas con motivo | 1 |

**Lectura honesta del recuento:**
- Las tres cifras «E0-back-v» (3, 4 y 5 km/s) pasan con tolerancia entera. Son evidencia débil: la
  vuelta a r con los mismos elementos discrepa (ver abajo).
- Las cifras de una misma página no son independientes entre sí: todas salen del mismo cálculo.

## Casos

| Caso | Página | Oficial impreso | Motor | Tolerancia | Resultado | Estado |
|---|---|---|---|---|---|---|
| E0-r | orbital-elements-and-the-state-vector | 8660.254 km | 8660.2540 | 0.001 | coincide | resuelto por el motor |
| E0-v | orbital-elements-and-the-state-vector | 7.071 km/s | 7.0711 | 0.001 | coincide | resuelto por el motor |
| E0-vr | orbital-elements-and-the-state-vector | 6.697 km/s | 6.6973 | 0.001 | coincide | resuelto por el motor |
| E0-vr-b | orbital-elements-and-the-state-vector | 6.6973 km/s | 6.69726 | 0.0001 | coincide | resuelto por el motor |
| E0-vperp | orbital-elements-and-the-state-vector | 2.269 km/s | 2.2686 | 0.001 | coincide | resuelto por el motor |
| E0-hX | orbital-elements-and-the-state-vector | -3000 km^2/s | -3000.0 | 1 | coincide | resuelto por el motor |
| E0-hY | orbital-elements-and-the-state-vector | 16000 km^2/s | 16000.0 | 1 | coincide | resuelto por el motor |
| E0-hZ | orbital-elements-and-the-state-vector | -11000 km^2/s | -11000.0 | 1 | coincide | resuelto por el motor |
| E0-h | orbital-elements-and-the-state-vector | 19646.883 km^2/s | 19646.8827 | 0.001 | coincide | resuelto por el motor |
| E0-i | orbital-elements-and-the-state-vector | 124.05 deg | 124.048 | 0.01 | coincide | resuelto por el motor |
| E0-NY | orbital-elements-and-the-state-vector | -3000 km^2/s | -3000.0 | 1 | coincide | resuelto por el motor |
| E0-raan | orbital-elements-and-the-state-vector | 190.62 deg | 190.620 | 0.01 | coincide | resuelto por el motor |
| E0-e | orbital-elements-and-the-state-vector | 0.948 - | 0.9475 | 0.001 | coincide | resuelto por el motor |
| E0-eZ | orbital-elements-and-the-state-vector | -0.6578 - | -0.65776 | 0.0001 | coincide | resuelto por el motor |
| E0-argp | orbital-elements-and-the-state-vector | 303.09 deg | 303.091 | 0.01 | coincide | resuelto por el motor |
| E0-nu | orbital-elements-and-the-state-vector | 159.61 deg | 159.612 | 0.01 | coincide | resuelto por el motor |
| E0-back-vX | orbital-elements-and-the-state-vector | 3 km/s | 3.0 | 1 | coincide | resuelto por el motor |
| E0-back-vY | orbital-elements-and-the-state-vector | 4 km/s | 4.0 | 1 | coincide | resuelto por el motor |
| E0-back-vZ | orbital-elements-and-the-state-vector | 5 km/s | 5.0 | 1 | coincide | resuelto por el motor |
| E1-e | elliptical-orbit-example | 0.3725 - | 0.37255 | 0.0001 | coincide | resuelto por el motor |
| E1-a | elliptical-orbit-example | 15300.00 km | 15300.000 | 0.01 | coincide | resuelto por el motor |
| E1-T | elliptical-orbit-example | 5.23 h | 5.232 | 0.01 | coincide | resuelto por el motor |
| E1-E1 | elliptical-orbit-example | 1.73 rad | 1.728 | 0.01 | coincide | resuelto por el motor |
| E1-M1 | elliptical-orbit-example | 1.36 rad | 1.360 | 0.01 | coincide | resuelto por el motor |
| E1-t1 | elliptical-orbit-example | 1.13 h | 1.133 | 0.01 | coincide | resuelto por el motor |
| E1-M2 | elliptical-orbit-example | 3.60 rad | 3.603 | 0.01 | coincide | resuelto por el motor |
| E1-E2 | elliptical-orbit-example | 3.48 rad | 3.479 | 0.01 | coincide | resuelto por el motor |
| E1-nu2 | elliptical-orbit-example | 193.16 deg | 193.156 | 0.01 | coincide | resuelto por el motor |
| E2-e | elliptical-orbit-time-in-shadow | 0.2465 - | 0.24649 | 0.0001 | coincide | resuelto por el motor |
| E2-a | elliptical-orbit-time-in-shadow | 9128 km | 9128.0 | 1 | coincide | resuelto por el motor |
| E2-T | elliptical-orbit-time-in-shadow | 2.41 h | 2.411 | 0.01 | coincide | resuelto por el motor |
| E2-nub | elliptical-orbit-time-in-shadow | 57.42 deg | 57.423 | 0.01 | coincide | resuelto por el motor |
| E2-nuc | elliptical-orbit-time-in-shadow | 143.36 deg | 143.360 | 0.01 | coincide | resuelto por el motor |
| E2-tb | elliptical-orbit-time-in-shadow | 14.45 min | 14.446 | 0.01 | coincide | resuelto por el motor |
| E2-sombra-apogeo-al-Sol | elliptical-orbit-time-in-shadow | 28.9 min | 28.89 | 0.1 | coincide | resuelto por el motor |
| E2-sombra-perigeo-al-Sol | elliptical-orbit-time-in-shadow | 45.3 min | 45.26 | 0.1 | coincide | resuelto por el motor |
| E3-e | hyperbolic-trajectory-example | 2.7696 - | 2.76962 | 0.0001 | coincide | resuelto por el motor |
| E3-nuinf | hyperbolic-trajectory-example | 111.17 deg | 111.165 | 0.01 | coincide | resuelto por el motor |
| E3-t1 | hyperbolic-trajectory-example | 1.15 h | 1.150 | 0.01 | coincide | resuelto por el motor |
| E3-nu2 | hyperbolic-trajectory-example | 107.78 deg | 107.780 | 0.01 | coincide | resuelto por el motor |
| E3-r2 | hyperbolic-trajectory-example | 1.6318E+05 km | 1.631835E+5 | 1E+1 | coincide | resuelto por el motor |
| E3-v2 | hyperbolic-trajectory-example | 10.51 km/s | 10.512 | 0.01 | coincide | resuelto por el motor |
| E4-a | universal-variables-example | -19654.94 km | -19654.940 | 0.01 | coincide | resuelto por el motor |
| E4-e | universal-variables-example | 1.46823 - | 1.468231 | 0.00001 | coincide | resuelto por el motor |
| E4-vr0 | universal-variables-example | 3.075 km/s | 3.0752 | 0.001 | coincide | resuelto por el motor |
| E4-chi | universal-variables-example | 128.511 km^0.5 | 128.5108 | 0.001 | coincide | resuelto por el motor |
| E4-F0 | universal-variables-example | 0.234 - | 0.2345 | 0.001 | coincide | resuelto por el motor |
| E4-nu | universal-variables-example | 100.04 deg | 100.040 | 0.01 | coincide | resuelto por el motor |
| E5-r0 | universal-lagrange-coefficients-example | 13999.692 km | 13999.6920 | 0.001 | coincide | resuelto por el motor |
| E5-vr0 | universal-lagrange-coefficients-example | -2.668 km/s | -2.6679 | 0.001 | coincide | resuelto por el motor |
| E5-chi | universal-lagrange-coefficients-example | 253.535 km^0.5 | 253.5348 | 0.001 | coincide | resuelto por el motor |
| E5-rI | universal-lagrange-coefficients-example | -3297.797 km | -3297.7972 | 0.001 | coincide | resuelto por el motor |
| E5-rJ | universal-lagrange-coefficients-example | 7413.38 km | 7413.380 | 0.01 | coincide | resuelto por el motor |
| E5-r | universal-lagrange-coefficients-example | 8113.795 km | 8113.7950 | 0.001 | coincide | resuelto por el motor |
| E5-vI | universal-lagrange-coefficients-example | -8.298 km/s | -8.2976 | 0.001 | coincide | resuelto por el motor |
| E5-vJ | universal-lagrange-coefficients-example | -0.964 km/s | -0.9641 | 0.001 | coincide | resuelto por el motor |
| E5-v | universal-lagrange-coefficients-example | 8.353 km/s | 8.3534 | 0.001 | coincide | resuelto por el motor |
| E5-rp | universal-lagrange-coefficients-example | 6999.744 km | 6999.7443 | 0.001 | coincide | resuelto por el motor |
| E0-back-rp | orbital-elements-and-the-state-vector | -8117.7120 km | -8148.30227 | 0.0001 | discrepa | `xfail` estricto |
| E0-back-rq | orbital-elements-and-the-state-vector | 3017.0767 km | 3028.70771 | 0.0001 | discrepa | `xfail` estricto |
| E0-back-vp | orbital-elements-and-the-state-vector | -7.0680 km/s | -7.06858 | 0.0001 | discrepa | `xfail` estricto |
| E0-back-vq | orbital-elements-and-the-state-vector | 0.2067 km/s | 0.21622 | 0.0001 | discrepa | `xfail` estricto |
| E0-back-rX | orbital-elements-and-the-state-vector | 1000 km | 1003.3 | 1 | discrepa | `xfail` estricto |
| E0-back-rY | orbital-elements-and-the-state-vector | 5000 km | 5019.1 | 1 | discrepa | `xfail` estricto |
| E0-back-rZ | orbital-elements-and-the-state-vector | 7000 km | 7026.3 | 1 | discrepa | `xfail` estricto |
| E5-alpha | universal-lagrange-coefficients-example | 7.143203731574636E-5 1/km | 7.1432037315746372741E-5 | 1E-20 | discrepa | `xfail` estricto |

El motor calcula con 50 dígitos; la tabla muestra una cifra más que la tolerancia.

## Diagnóstico de las discrepancias

- **E0-back (7 cifras).** La página vuelve de elementos a (r, v) con los valores **sin redondear** que
  guarda en sus variables de código. El test, en cambio, transcribe los elementos tal como se imprimen
  (h = 19 646,883 km²/s, e = 0,948, i = 124,05°, Ω = 190,62°, ω = 303,09°, ν = 159,61°).
  - Con esos elementos, el motor da un perifocal r = −8 148,302 p̂ + 3 028,708 q̂ km, frente a −8 117,7120 p̂ + 3 017,0767 q̂.
  - Al volver al marco inercial da r = (1 003,3; 5 019,1; 7 026,3) km.
  - La causa dominante es e = 0,948, impreso con 3 cifras; la del motor desde (r, v) es 0,94754.

  Para ver que la causa es el redondeo y no el algoritmo: con los elementos sin redondear, el
  ida-y-vuelta del motor recupera (1000, 5000, 7000) km con error relativo menor que 1E-30. Lo comprueba
  `test_e0_roundtrip_with_unrounded_elements_recovers_state`, pero no cuenta aquí, porque usaría salidas del
  motor como datos.
- **E5-alpha (1 cifra).** La página imprime α = 7,143203731574636×10⁻⁵ 1/km, con 16 cifras: es el `repr` de un
  float64. El motor, con 50 dígitos, da 7,1432037315746372741×10⁻⁵. La diferencia, 1,27×10⁻²⁰, es
  aproximadamente 1 ulp del double en 7,1×10⁻⁵ (1,36×10⁻²⁰). La última cifra impresa no es significativa
  en el cálculo de la fuente. No se amplía la tolerancia.

## Excluido

| Caso | Motivo |
|---|---|
| E5-altitud «~622 km» | valor aproximado («~») y el ejemplo no da el radio terrestre con el que se restó |

## Evidencia independiente (no cuenta para la regla 11)

`tests/test_aero_kepler_hiperbola_sombra_universal.py` comprueba los motores nuevos con oráculos independientes:
- scipy `brentq` sobre Kepler hiperbólico;
- cuadratura de dt = r²/h dν para las sombras;
- muestreo denso de |r sin ν| = R;
- `ground.eclipse_fraction` en el caso circular;
- `propagate_state` frente a la propagación hiperbólica.

También cubre dominio, ambigüedad de la cónica (UNSUPPORTED), parábola, órbita circular y fallo cerrado.

**Mutaciones: 16 de 17 mueren.** Sobrevive el filtro «tipo de cónica coherente con el signo de a» de
`propagate_from_radius_speed_anomaly`. Para la elipse se demuestra que una raíz con e > 1 es imposible,
porque la raíz grande está en [r/a − 1, 1]. Para la hipérbola no se ha encontrado contraejemplo. Se trata como
mutante equivalente y se deja la guarda defensiva. Para la hipérbola no está demostrado.

## Qué no prueba este catálogo

- No prueba la corrección general de esos motores, solo los 58 apartados nombrados.
- No hay aún un **examen oficial** con estos temas. Esta fuente es publicada, pero no oficial.
- No se han probado las parábolas (Barker) ni las órbitas ecuatoriales o circulares en la vuelta (r, v) → elementos: el
  motor da UNSUPPORTED por diseño.
