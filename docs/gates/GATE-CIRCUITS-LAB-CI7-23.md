# Gate: CI-7 ola 23 — diagrama fasorial y triángulo de potencias (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 («Diagrama fasorial | M5 |
fasores, suma vectorial, triángulo de potencias, enlazado al esquema (§6.6.5)»).

## 1. Veredicto

**Hecho salvo el enlace con el esquema. CI-7 sigue sin cierre formal.**

- `circuits/fasorial.diagrama_fasorial`: los fasores de tensión y de corriente de cada rama salen
  del motor AC de producción (`ac.solver.solve_ac`, que reconstruye las ramas y comprueba
  KCL/KVL), en su convenio: amplitud de pico, e^{+jωt}.
  - Potencia compleja absorbida por rama, S = ½·V·I*, y **Tellegen** (Σ S = 0) como
    comprobación.
  - Triángulo P, Q, \|S\| y cos φ de lo que entregan las fuentes, con su carácter.
  - **Suma vectorial**: las caídas punta con cola desde el `+` de la fuente, si el circuito es
    **un solo lazo** con una fuente de tensión. Si no lo es, se dice y no se inventa un lazo.
- Vista `ui/fasorial.py`, con dos pestañas:
  - «Fasores»: las tensiones y las corrientes, estas escaladas por una potencia de diez que se
    dice;
  - «Potencias»: el triángulo.
- **Página**: con una lectura de AC de un punto, el diagrama del circuito de la corrida a la
  frecuencia de la lectura.
- **Defecto previo corregido**: con un circuito del proyecto, la página no guardaba su circuito
  (`_circuito_ultima`), y el fasorial usaba el de una corrida anterior. Las asíntotas del Bode
  leen el mismo atributo (`_asintotas_del_bode`) y se benefician del arreglo, pero eso **no** se
  ha probado aparte.

## 2. Evidencia

`tests/test_circuits_ci7_ola23_fasorial.py`: **13** pruebas.

| Qué | Oráculo | Resultado |
|---|---|---|
| serie R-L-C a 100 Hz, 1 kHz, 1591 Hz y 20 kHz: los 8 fasores, P, Q y cos φ | `I = Vs/(R + jωL + 1/(jωC))` con `mpmath` a 60 cifras | < 1e-35 (cos φ < 1e-30) |
| potencias por rama (L y C solo Q; R solo P; la fuente entrega) | signos y ceros | < 1e-35 |
| la suma de caídas cierra en la fuente, también con C al revés | KVL | < 1e-35 |
| dos fuentes y dos mallas | Tellegen < 1e-35; sin suma, con aviso | — |
| ramas en paralelo, circuito que el motor no resuelve | avisos | — |
| vista, página y circuito del proyecto | — | — |

Mutaciones a mano: **11**, de las que **8** se detectaron a la primera.
- Dos son equivalentes dentro de los circuitos que el motor acepta: el filtro de grado 2 del lazo
  (el recorrido ya falla en un nudo de grado 3) y la comprobación de llegar por el `−` de la
  fuente (es la única forma de volver a ella).
- La tercera (no guardar el circuito del proyecto) tiene ya su prueba.

## 3. Lo que queda abierto

- **Enlazar el diagrama con el esquema** (§6.6.5): sin hacer.
- Suma vectorial en circuitos de más de un lazo (habría que elegir el lazo).
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 22 y 23: **18 852 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`,
`perf` ni `external` (detalle en `docs/testing/TEST-SUITE.md`).

> **Nota posterior (2026-11-13):** la suma vectorial en circuitos de más de un lazo se hizo en `GATE-CIRCUITS-LAB-CI7-25.md`, que también corrigió un defecto de esta ola: el transformador quedaba fuera de fasores y potencias, así que Tellegen no sumaba 0 con él.

> **Nota posterior (2026-11-13):** el enlace del diagrama con el esquema (TR-PH-4) y la batería dibujada en el esquema se hicieron en `GATE-CIRCUITS-LAB-CI7-28.md`, dentro de la vista del fasorial (no en el editor de esquemas del proyecto).
