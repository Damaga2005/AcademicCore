# Gate: CI-2 ola 10 — El circuito transformado, resuelto (de `V(s)` a `x(t)`)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.8 (Laplace paso a paso),
§4.11 (aritmética en `s`) y §4.12 (segundo camino independiente) · Código:
`src/academic_core/domain/engineering/circuits/laplace_circuito.py` (nuevo),
`laplace.py` (álgebra pública y dos arreglos de **texto**),
`application/engineering.py` (`respuesta_laplace`, `LaplaceView`) · Pruebas:
`tests/test_circuits_ci2_laplace_circuito.py` (nuevo).

La ola 4 dejó la tabla y las fracciones parciales **sobre un `N(s)/D(s)` ya dado**;
la ola 9 dejó el constructor transformado (`L → s·L`, `C → 1/(s·C)`) con `Z(s)` y
`H(s)` de un divisor. Faltaba el paso que ata las dos: **resolver el circuito
transformado** y volver al tiempo. Esta ola lo hace con aritmética **racional
exacta en `s`** (nunca `float`), las condiciones iniciales como fuentes, y el mismo
segundo camino que estrenó la ola 9 (en un `s` real el transformado es resistivo).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Constructor transformado **con condiciones iniciales** | ✔ | `C` con `v_C(0⁻)`: `1/(s·C)` en serie con `v_C(0⁻)/s`; `L` con `i_L(0⁻)`: `s·L` en serie con `−L·i_L(0⁻)` |
| MNA en `s` con los convenios del motor | ✔ | mismas ramas, nodos y fuentes que `mna/problem.py`, pero con funciones racionales |
| Aritmética racional exacta y canónica | ✔ | `Racional` simplifica por el mcd y deja el denominador mónico; `s/s = 1`, `6/(2s+2) = 3/(s+1)` |
| Eliminación de Gauss sobre `ℚ(s)` | ✔ | Gauss-Jordan con **pivote barato** (grado, determinista) y sin división por cero |
| `V_nodo(s)`, polos y `x(t)` por la tabla | ✔ | `5000/(s²+1000·s)`, polos `s·(s+1000)`, `x(t) = 5−5·e^(−1000·t)` |
| Teoremas de valor inicial y final | ✔ | `x(0⁺)=0`, `x(∞)=5` en el RC (exactos en `Fraction`), al lado del resultado |
| **Segundo camino**: MNA exacto en `s` real | ✔ | el transformado se hace resistivo y lo resuelve `resolver_dc`; coincide en 4 `s` (de `1/80` a `800`) |
| **Recombinación exacta** de la descomposición | ✔ | los residuos, re-sumados en el plano `s`, dan `V(s)` (igualdad exacta en 3 puntos) |
| Convenio del escalón, **declarado** | ✔ | la fuente DC entra como `V₀/s`; un divisor resistivo sale `8/s → 8` constante |
| Respuesta libre (ZIR) | ✔ | descarga RC: `5/(s+500) → 5·e^(−500·t)`; RL: `−12·e^(−2·t)` |
| Régimen permanente **previo** (un almacenador) | ✔ | `C` abierto ve su `Vth`, `L` en corto su `I_N`; `C1→5 V`, `L1→3 A` |
| Lo no cubierto se **declara** | ✔ | `D`/`E`… ⇒ `UNSUPPORTED`; 9 incógnitas ⇒ `LIMIT_EXCEEDED`; nudo/sin referencia/singular ⇒ `INVALID_INPUT` |
| Contraste de 2.º orden contra el motor numérico | ✔ | RLC al escalón (polos reales y complejos) frente a `simulacion` `TRAN` (< 10⁻³) |
| En la UI, sin ver el dominio | ✘ | `LaplaceView` vive en el servicio; la fila/pestaña que lo enseña es la **siguiente** ola |

**Pruebas**: 30 en `tests/test_circuits_ci2_laplace_circuito.py` — el álgebra
racional (canónica, suma/producto/división, `s/s`, textos), el álgebra de
polinomios pública, el **signo** de la fórmula del exponencial, el RC contra el
canónico `rc_escalon` (a 50 dígitos, en `t = τ`), el RL al escalón, el divisor
resistivo, el modo sin escalón (`δ`), dos respuestas libres, el RLC con polos
reales (`s·(s+2)·(s+1/2)`) y complejos (`s·(s²+s+1)`, sen/cos), el RLC contra `TRAN`,
las condiciones previas de `C` y `L` (y sus dos rechazos), el diodo y la fuente
dependiente declarados, el tope de incógnitas, el nudo de referencia e inexistente,
la referencia ausente, el sistema singular, el digest reproducible, la traza con sus
fases y su «por qué», y el servicio (con y sin `previo`). Sin regresiones en el lote
del área (circuitos, ingeniería y UI verdes; ver §3 de la ola 9 para el contexto).

## 2. Decisiones

1. **Transformada unilateral desde `t = 0`: la fuente DC es un escalón.** Para
   `t ≥ 0` una constante vale `V₀/s` en el plano `s`; el pasado del circuito **no**
   se pierde, va en las condiciones iniciales. Es lo que el alumno calcula («para
   `t > 0`) y lo que hace salir el RC cargándose (`5·(1−e^(−1000t))`) en vez de una
   respuesta al impulso. El modo `escalon=False` (fuente ya puesta, respuesta libre)
   queda disponible y probado.
2. **Racional exacto en `s`, no un CAS.** `V(s)` es una función racional de `s` con
   coeficientes `Fraction`: se representa `num/den` **canónico** (mónico, coprimo por
   el mcd) y se opera con eso. Así los grados no crecen, comparar y hashear funciona
   sin tolerancias, y el álgebra de polinomios es la que ya vivía en `laplace.py`
   (ahora pública: `suma`, `multiplica`, `divide`, `evalua`, `deriva`, `grado`,
   `limpia`, `mcd`). Con símbolos en los valores habría que saltar a álgebra
   **multivariable**: eso es el MNA simbólico, su propia ola XL.
3. **El `s` real sigue siendo el segundo camino.** Extiende el truco de la ola 9 a
   las condiciones iniciales (que entran como fuentes de valor numérico) y a los
   nudos: el transformado en `s ∈ ℝ⁺` es un circuito **resistivo** y lo resuelve el
   motor exacto certificado (`resolver_dc`). Se contrasta en cuatro `s`; si el motor
   no cubre el caso, se dice, no se aprueba por omisión.
4. **La descomposición se comprueba recombinando.** El resto que devuelve
   `fracciones_parciales` es el de la **división** (el numerador propio), no «lo que
   falta»; el criterio de que la descomposición está completa es que los residuos,
   re-sumados en `s`, reconstruyan `V(s)` con igualdad exacta. La impropia más allá
   de `δ` la rechaza ya `fracciones_parciales`.
5. **El signo de la condición inicial es del convenio de la rama.** `i_L(0⁻)` es la
   corriente **de pin 1 a pin 2** (el mismo `1→2` de `R`/`L`/`C` en todo el motor).
   Con `R` y `L` en paralelo y `i_L(0⁻) = 3 A` el nudo vale `−12·e^(−2t)`: la bobina
   empuja y el nudo cae. Un test lo fija para que no se «arregle» por intuición.
6. **Los teoremas acompañan; el sello decide.** `x(0⁺)` y `x(∞)` salen exactos en
   `Fraction` por los teoremas de valor inicial/final (y `x(∞)` solo si Routh
   certifica estabilidad, como ya hacía la ola 4). La garantía de que el resultado
   está bien la da el **sello** (`verificado` con el MNA en `s` real y la
   recombinación). `evalua` es decimal a 50 dígitos de trabajo; lo exacto son los
   teoremas, y el RC se compara con el canónico en `t = τ` a 50 dígitos.
7. **Dos arreglos de texto en `laplace.py` (el valor no cambiaba).** La fórmula del
   par exponencial escribía `e^(−r·t)` con el polo en `s = r` (debía ser `e^(r·t)`; el
   paréntesis de `params` y `Termino.evalua` ya eran correctos), y `√{ω²}` se leía
   «√3/4» en la cuadrática con `ω² = 3/4` (ahora `√(3/4)`). Se añaden dos tests que
   fijan la forma buena. El álgebra de polinomios pasa a pública.
8. **La UI no entra en esta ola.** El dominio y el servicio devuelven cadenas
   (`LaplaceView`); la fila/pestaña que enseña `V(s)`, los polos y `x(t)` —y la
   verificación de `H(s)` que quedó pendiente en la ola 9— es la siguiente.

## 3. Límites que quedan

- **MNA simbólico completo.** Sigue sin haber `Av0` ni expresiones con símbolos: esta
  ola resuelve con **valores numéricos** y `s` simbólica. El álgebra racional
  multivariable es su propia ola XL.
- **Sin vista en la UI.** `respuesta_laplace` está en el servicio y probado; falta el
  diálogo/pestaña que lo muestre (y la verificación de `H(s)`).
- **Contraste solo en `s` real.** El camino a `s = jω` contra `ac.frequency_response`
  (magnitud y fase) queda por añadir, como en la ola 9.
- **Un solo almacenador para el régimen previo.** Con dos no se mide elemento a
  elemento: se dan las condiciones a mano (y la respuesta con dos o más C/L sí se
  resuelve si las condiciones se dan).
- **Tope de 8 incógnitas** (nudos + fuentes de tensión) y elementos `R, L, C, V, I`.
  Dependientes, diodos, transistores, op-amp, interruptores y trafos se declaran.
- **Fuentes senoidales** (`V(t) = Vm·cos(ωt+φ)`) no entran por aquí: en `s` exigirían
  su transformada y el régimen permanente ya va por `fasores.py`/`calc_ac.py`.
