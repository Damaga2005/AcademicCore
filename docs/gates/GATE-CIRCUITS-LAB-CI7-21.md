# Gate: CI-7 ola 21 — diagrama de Nichols del laboratorio con rejilla M/N (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 («Nichols | T(jω) |
rejilla M/N») · `GATE-CIRCUITS-LAB-CI7-CIERRE.md` lo deja fuera de la fila de CI-7; se hace aquí.

## 1. Veredicto

**Hecho, CI-7 sigue sin cierre formal.**

- `circuits/nichols_traza.nichols_desde_bode`: la curva (fase desenvuelta en °, dB) **desde la
  traza** del laboratorio. La página de control ya tenía `control.nichols`, pero parte de una
  función de transferencia.
  - **Rejilla**: contornos M (\|L/(1+L)\| constante, en dB) y N (∠L/(1+L) constante), trazados
    parametrizando el lazo cerrado y despejando L = T/(1 − T).
  - **M_r**: el máximo sobre las muestras. Es una cota inferior del pico real, y se avisa.
- Vista `ui/nichols.py`: punto crítico (−180°, 0 dB), casilla «es ganancia de lazo» (sin ella
  no hay rejilla ni M_r, y se dice) y tabla de datos. En la página aparece con el barrido AC,
  junto al Nyquist.

## 2. Evidencia

`tests/test_circuits_ci7_ola21_nichols.py`: **17** pruebas.

| Qué | Oráculo | Resultado |
|---|---|---|
| contornos M (−3, 0, 0,5, 3 y 6 dB) | \|L/(1+L)\| = M con `mpmath`, reconstruyendo L | < 1e-30 |
| contornos N (−150°, −90°, −30° y −10°) | ∠L/(1+L) = N | < 1e-28 |
| M_r del lazo ωn²/(s(s+2ζωn)), ζ = 0,3, con la muestra en ω_r | 1/(2ζ√(1−ζ²)) y ω_r = ωn√(1−2ζ²) | < 1e-25 dB; f < 1e-30 |
| rejilla gruesa | M_r por debajo del real, con aviso | — |
| curva sin envolver, L = −1, traza vacía, vista con y sin lazo, la página | — | — |

Mutaciones a mano: **12** en el dominio, la vista y la página. Se detectaron 11. La que
sobrevivía (el Nichols debe empezar oculto) tiene ya su prueba.

## 3. Lo que queda abierto

- Ancho de banda en lazo cerrado leído del Nichols (no se da).
- Histograma de Monte Carlo y diagrama fasorial del §8.9.1, sin hacer en esta tanda.
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, tras las olas 19–21; local, no CI)

**18 810 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf` ni `external`. Los 13
ficheros que leen la documentación, repetidos después de editarla: 875 pasan. Detalle en
`docs/testing/TEST-SUITE.md`.
