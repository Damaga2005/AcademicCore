# Gate: CI-7 ola 27 — corrección del factor de potencia (§6.6.5 TR-PH-5)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §6.6.5 TR-PH-5 («Potencia:
`S=P+jQ`, `cosφ`, corrección de factor de potencia (el dibujo añade la batería de
condensadores)») y §8.9.1 (triángulo de potencias) · Gate previo `GATE-CIRCUITS-LAB-CI7-23.md`.

## 1. Veredicto

**Hecha la corrección del factor de potencia en el diagrama fasorial. CI-7 sigue sin cierre
formal.**

- `circuits/fasorial.correccion_fp(circuito, frecuencia, cos_objetivo)` calcula la C en paralelo
  con la fuente de tensión ideal: `C = 2·(Q − P·tan φ₂)/(ω·|V|²)`, con amplitud de pico (el
  convenio del motor).
- La C se añade a una **copia** del circuito, con metadato `correccion_fp`, y el **motor** la
  resuelve. Solo cuenta como verificado si el cos φ del motor es el objetivo (a 1e-25) y P no
  cambia. Si no, el resultado se marca «SIN VERIFICAR».
- Casos que se dicen en vez de forzarse:
  - carga capacitiva: hace falta una bobina;
  - la fuente no entrega potencia activa;
  - el cos φ ya alcanza el objetivo;
  - hay más de una fuente o una de corriente;
  - el motor no resuelve el circuito;
  - objetivo fuera de (0, 1].
- Vista: en la pestaña «Potencias» del fasorial, el cos φ objetivo, el botón «Calcular batería de
  condensadores», el texto del resultado y la «S corregida» sobre el triángulo. La página pasa su
  circuito al fasorial.
- **No hecho de TR-PH-5**: que el **esquema** dibuje la batería. Sale en el circuito corregido,
  no en el editor de esquemas.

## 2. Evidencia

`tests/test_circuits_ci7_ola27_correccion_fp.py`: **27** pruebas.

| Qué | Oráculo |
|---|---|
| C para cos φ = 0,8 / 0,9 / 0,95 / 0,99 / 1 en dos cargas R-L (50 Hz y 400 Hz) | fórmula de libro en **eficaces**, `C = P·(tan φ₁ − tan φ₂)/(ω·V_ef²)`, con `mpmath` (60 cifras), relativo 1e-30 |
| cos φ corregido | admitancias con `mpmath`, `S = ½·|V|²·Y*` con `Y = 1/Z + jωC`, a 1e-25 |
| cos φ antes | forma cerrada, 1e-30 |
| copia y original | el original no cambia; la C nueva es la siguiente libre; P igual |
| sin confirmación del motor | con la tolerancia a 0, el resultado sale «SIN VERIFICAR» |
| casos sin corrección y rechazos | casos construidos |
| fuente flotante | la batería va entre `+` y `−` de la fuente, no a tierra; verificado |
| el motor da el cos φ objetivo pero otra P (mock) | sin verificar |
| vista y página | Q corregida = P·tan φ₂ a 1e-25; la página pasa el circuito (la demo RC dice «bobina») |

Mutaciones a mano: **12**, ejecutadas con `-B` y sin `__pycache__`.
- Bordes del objetivo y de P, Q y cos φ.
- tan φ₂, el factor 2 de la C y la referencia nueva.
- Los pines de la batería y la comprobación de P.
- Una sola fuente de tensión, el botón sin circuito y que la página pase el circuito.

La primera tanda dejó dos supervivientes: la batería conectada a tierra en vez de al «−» de la
fuente, y la comprobación de P quitada. Ahora las detectan la prueba de la fuente flotante y la
del mock. La tanda final detecta las **12**.

## 3. Lo que queda abierto

- Dibujar la batería en el editor de esquemas (TR-PH-5 completo) y enlazar el esquema con el
  diagrama (TR-PH-4).
- Corrección de cargas capacitivas con bobina: se dice, no se calcula.
- CI de GitHub: ver el gate 24.

> **Nota posterior (2026-11-13):** el enlace del diagrama con el esquema (TR-PH-4) y la batería dibujada en el esquema se hicieron en `GATE-CIRCUITS-LAB-CI7-28.md`, dentro de la vista del fasorial (no en el editor de esquemas del proyecto).

## Suite completa (2026-11-13, local, no CI)

Después de las olas 24 a 28: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf`
ni `external` (detalle en `docs/testing/TEST-SUITE.md`).
