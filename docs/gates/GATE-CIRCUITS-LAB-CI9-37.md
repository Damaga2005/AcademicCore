# Gate: CI-9 ola 37 — osciladores de RF con el transistor real

Fecha: 2026-10-27 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.10 · Rama:
`claude/ci9-cierre-subolas`. Cierra el §5 del gate CI9-32.

**Estado: hecha en su alcance.**

## 1. Matriz

| Ítem | Implementación | Segundo camino del dominio | Oráculo de las pruebas | Resultado |
|---|---|---|---|---|
| `gm` crítica y `f` con `rπ`, `ro`, `Cπ`, `Cμ` (Colpitts y Hartley) | `osciladores_rf_real.arranque_real`, `osciladores_rf.Transistor` | eliminación de `gm` en `det(G+sC) = P0 + gm·P1` frente a bisección de los polos (≤ 1e-20); transitorio F8-L en la crítica | **sympy** (nodales con los parásitos, 10 Colpitts + 6 Hartley); **ngspice**: tasa de la envolvente a 0,98 y 1,02·gm crítica | sympy 1e-25; ngspice σ a 1e-5 |
| Polarización e híbrido-π | `punto_q`, `hibrido_pi` | Newton de producción (Ebers-Moll) | Ebers-Moll cerrado (`IC = β·I/(β+1)`); **ngspice `.op`** (3 β) | 1e-9; ngspice 1e-6 (con `gmin = 1e-25`) |
| Amplitud estabilizada | `amplitud_estabilizada` (Clarke-Hess) | Bessel por serie y por cuadratura (1e-35); `G(x)` autoconsistente con `rπ = β/G` | **mpmath** (`besseli`, `findroot`); **ngspice** con BJT real, 3000 ciclos | Colpitts: `v_b` a 0,1 % (β = 10⁵) y 1 % (β = 100); `v_c` a 0,1–1 %; 2.º armónico a ≤ 5 % |
| Validez del primer armónico | idem (armónicos inyectados en la red pasiva) | fila que falla cerrado > 5 % | sympy + mpmath del 2.º armónico; ngspice | ver §2 |
| Hartley con M ≠ 0 en transitorio | `circuito_hartley_acoplado` (transformador ideal, sin L negativa) | F8-L | frecuencia de la trapezoidal `(2/h)·atan(ωh/2)` (1e-6); **mutación** del signo de `n` | 3 casos |
| Pierce (Q ≈ 1,6·10⁵) en transitorio | `crecimiento_pierce` | polo dominante transformado por la trapezoidal | **sympy** (`nroots`); **ngspice** | σ medida a 2·10⁻⁶ del polo discreto; ngspice σ a 7·10⁻⁶ |

## 2. Hallazgos

1. **Hartley y primer armónico.** En el Hartley los armónicos de la
   corriente de colector llegan a la base por `C` (en el Colpitts, `C2` los
   deriva a masa). El dominio estima 7,5 % en la base y **no** da la
   amplitud por buena; ngspice confirma que ese circuito (mismo esquema de
   polarización que el Colpitts) satura el colector y se bloquea
   («squegging»). Prueba: `test_hartley_fuera_del_primer_armonico_falla_cerrado`.
2. **Fuente de corriente del motor**: inyecta en su pin `+` (al revés que
   SPICE); el primer punto Q estaba mal orientado y el Newton daba un
   jacobiano singular.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola37_osciladores_reales.py -q -n 4` | **46 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola37_ngspice.py -q -n 4` (ngspice 42) | **10 passed** |

## 4. Lo que no está probado

Un criterio general de estabilidad de la amplitud («squegging»): no lo hay
en el dominio; cuando la función descriptiva no vale se declara. El
arranque desde el ruido. El Hartley con BJT real no tiene contraste de
amplitud porque el propio circuito no llega a régimen.

> Revisado en `GATE-CIRCUITS-LAB-CI9-42.md` (cierre de CI-9): estado actual de esta limitación allí.
