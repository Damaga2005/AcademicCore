# Gate: CI-2 ola 14 — El MNA simbólico con fuentes dependientes (`Av0`)

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`domain/engineering/circuits/mna_simbolico.py` (estampado de las controladas E/G/H/F y
del op-amp O, ganancia simbólica y división por denominador constante),
`domain/engineering/circuits/simbolico.py` (`_resistivo` conserva las dependientes y
`_valores_reales` incluye su ganancia) y `application/engineering.py` (`_simbolos`
incluye las ganancias) · Pruebas: `tests/test_circuits_mna_dependientes.py`
(13 nuevas) y `tests/test_circuits_mna_simbolico.py` (1 reescrita). La UI no cambia:
solo viaja el texto.

La ola 13 dejó el MNA simbólico **sin fuentes dependientes**: un puente ya salía,
pero un amplificador con `Av0`/`gm` (lo que los exámenes piden) se declaraba. Esta
ola cierra esa laguna: las cuatro fuentes lineales controladas —**E** (VCVS), **G**
(VCCS), **H** (CCVS), **F** (CCCS)— y el op-amp ideal **O** entran en el MNA simbólico,
con la ganancia como **símbolo** o número.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Las cuatro controladas entran en `Z(s)`/`H(s)` | ✔ | E (VCVS), G (VCCS), H (CCVS) y F (CCCS): `test_la_vcvs_…`, `test_la_vccs_…`, `test_la_cccs_…`, `test_la_ccvs_…` |
| `Av0` como ganancia de una VCVS | ✔ | un amplificador con E1: `H(s) = A` (la ganancia del símbolo), `test_la_vcvs_da_la_ganancia_como_razon` |
| El op-amp ideal (`O`, nullor) | ✔ | el inversor da `H = -R2/R1`, `test_el_opamp_inversor_da_menos_r2_sobre_r1` |
| Aritmética **exacta**: nada de `float` | ✔ | las ganancias y el control se estampan como polinomios de Laurent con `Fraction` |
| El control es el del motor (no heurística) | ✔ | `cp`/`cn` para E/G y `control_ref` para H/F; la recursión de F copia `resolve_control` de `mna/problem.py` |
| Segundo camino **independiente** y exacto | ✔ | Thévenin para `Z`, `resolver_dc` para `H` y el motor de CA para `jω` llevan ya las dependientes (`_resistivo` las conserva) |
| Sin aproximar: lo no cubierto se declara | ✔ | control circular, control por L/C/diodo, ganancia sin valor → `_Fuera` → no es del módulo; > `TOPE_MNA` → `LIMIT_EXCEEDED` |
| El resultado sigue en el **árbol** del §4.11 | ✔ | mismo `Valor`/`Producto`/`Serie`/`Cociente`/`Neg`; `texto`, `evalua`, `simbolos_de` y el contraste a `jω` se reutilizan |
| Se sigue prefiriendo la forma UPC `//` cuando existe | ✔ | las 44 pruebas del `simbolico` serie/paralelo siguen verdes sin tocar sus textos |
| Sin Qt en el dominio | ✔ | `mna_simbolico.py` no importa Qt |

**Pruebas**: 13 en `tests/test_circuits_mna_dependientes.py` (la VCVS, el op-amp
inversor, la VCCS como admitancia negativa, la CCCS y la CCVS, la ganancia numérica
—con el texto ya dividido—, el contraste a `jω` con dependientes, el control circular
que se declara, la dependiente sin control, la ganancia sin valor y la fraccionaria
exacta, más el servicio), y 1 reescrita en `tests/test_circuits_mna_simbolico.py`
(codificaba el límite anterior: una VCVS **sin** control). Sin regresiones en el lote
del área (simbólico, dominio, CI-2/CI-3 y UI).

## 2. Decisiones

1. **Semántica de control compartida, no reinventada.** El estampado copia el de
   `mna/problem.py` (§F8-E) y usa `VOLTAGE_BRANCH_TYPES` de `mna/dependent.py`, que
   ya existe para que el motor DC y el de CA no diverjan: E/H llevan una incógnita de
   rama, G/F se estampan al estilo Norton, F y H se resuelven por recursión sobre la
   corriente de rama del `control_ref`. Un control circular se detecta en la
   recursión (`_Fuera`) en vez de colgarse.
2. **La ganancia vive donde el motor la lee.** No hay un campo nuevo: la ganancia es
   `c.value` (E/F adimensional, G en S, H en ohm) y su **símbolo** sale de
   `simbolos[c.ref]`, igual que `R1 → R1`. Así `Av0` es la ganancia simbólica de una
   VCVS, sin inventar tipos.
3. **El segundo camino se arregla, no se salta.** `_resistivo` (el transformado
   numérico del contraste) **descartaba** las dependientes: el contraste habría
   desmentido a un MNA correcto. Ahora las conserva con su ganancia sembrada, así
   que Thévenin/`resolver_dc`/CA —que ya soportan E/G/H/F/O— comprueban de verdad.
   `_valores_reales` incluye la ganancia para la doble vista numérica.
4. **El denominador constante se divide.** Una red toda numérica daba
   `Cociente(num, Valor("1/2000"))`, que se lee `(1/1)/2000`: falso como texto. Ahora
   `_ast_ratio` divide exacto cuando el denominador es constante (`1 kΩ // (−1/gm)`
   → `2000`), sin cambiar ninguna razón simbólica.

## 3. Límites que quedan

- **Transformadores (`T`) en el simbólico.** El motor los lleva; el MNA simbólico
  todavía no (`_en_alcance` los declara). Es la pieza natural que falta del §4.11.
- **La expresión puede no ser mínima.** Sin GCD polinómico, una razón puede llevar un
  factor común **polinómico** (no monomial) sin cancelar. Correcta y evaluable; se
  declara que no es canónica.
- **`TOPE_MNA = 8`.** La expansión de determinantes es factorial; una malla densa
  grande se declara `LIMIT_EXCEEDED` en vez de colgarse.
- **El barrido de frecuencias desde la UI** sigue pendiente (reutilizará el contraste
  a `jω` de la ola 12, que ahora también cubre dependientes).
