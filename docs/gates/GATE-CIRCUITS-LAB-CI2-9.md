# Gate: CI-2 ola 9 — Constructor transformado (impedancias en `s`, `Z(s)` y `H(s)`)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`src/academic_core/domain/engineering/circuits/simbolico.py`,
`application/engineering.py` (`equivalente_simbolico`, `funcion_transferencia`) y
`ui/engineering.py` (el diálogo «Thévenin/Norton…»).

Novena ola de CI-2: se ataca el límite «sin `s`» de la ola 8. Cada elemento se
lleva a su **impedancia en `s`** (`R → R`, `L → s·L`, `C → 1/(s·C)`) y se añaden el
producto y el cociente al álgebra mínima, con lo que salen `Z(s)` y la función de
transferencia `H(s) = Z2/(Z1+Z2)` de un **divisor**. La novedad de fondo es el
**segundo camino**: en un `s` **real** toda impedancia es una resistencia, así que
el circuito transformado se vuelve resistivo y lo resuelve el motor **exacto**
(Thévenin para `Z`, MNA para `H`), sin CA y sin usar las reglas de reducción.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Constructor transformado `R/L/C → Z(s)` | ✔ | `1/(s*C1)`, `s*L1`, `1/(s*C1)//R1`, `R1+1/(s*C1)+s*L1` |
| Producto y cociente en el álgebra mínima | ✔ | `s*R1`, `1/(s*R1)`, `(R1+s)/R1`; precedencia `*`,`/` > `//` > `+` |
| `H(s) = Z2/(Z1+Z2)` de un divisor | ✔ | paso bajo RC: `1/(s*C1)/(R1+1/(s*C1))`; escalera: `(R3//R4)/(R1+R2+R3//R4)` |
| La fuente que excita se aparta (no se anula) | ✔ | paso «excitación»; las demás fuentes sí se anulan |
| Segundo camino **independiente y exacto** | ✔ | en un `s` real la red es resistiva: `analyze_thevenin` (Z) y `resolver_dc` (H) dan el mismo valor; se prueba en 4 `s` (de `1/80` a `800`) |
| `H(s)` declara si la red **no** es un divisor | ✔ | un tercer camino in→0 ⇒ `UNSUPPORTED` («la red no se comporta como un divisor») |
| Lo no reducible se sigue declarando | ✔ | el puente de la ola 8 ⇒ `UNSUPPORTED`; tope de 12 símbolos ⇒ `LIMIT_EXCEEDED` |
| Poda tras cada fusión | ✔ | la rama colgando del extremo se poda y la escalera llega a `Z1 = R1+R2` |
| En la UI, sin ver el dominio | ✔ | la fila «Equivalente simbólico» enseña `Z(s)` también para R/L/C; el panel recibe `SimbolicoView` |

**Pruebas**: 42 en `tests/test_circuits_simbolico.py` (20 de la ola 8 más 22 nuevas:
`Z(s)` de C, L, serie RL, paralelo RC, serie RLC, cuatro topologías contrastadas en
varios `s`, el truco del `s` real (`s=1` ⇒ 1 µF = 1 MΩ), `H(s)` de divisor RC,
resistivo y escalera, la fuente de entrada que se aparta, la red declarada cuando
**no** es divisor, los terminales inválidos de `H`, el texto de producto/cociente,
`evalua` con `s`, el servicio y la fila en el diálogo con R/L/C). Sin regresiones en
el lote del área (circuitos, ingeniería, UI y UX verdes).

## 2. Decisiones

1. **El `s` real es el segundo camino natural.** En vez de estrenar el motor de CA,
   se aprovecha que para `s ∈ ℝ⁺` toda impedancia es una resistencia positiva: el
   circuito transformado es un circuito **resistivo** y lo resuelve el motor exacto
   que ya está certificado. Cubre interior y límites (`s` muy pequeño y muy grande),
   de una vez y sin ambigüedad de fase. `ac.frequency_response` a `s = jω` queda como
   complemento para `|H(jω)|` y la fase.
2. **`H(s)` solo para divisores, y comprobado.** `H(s) = Z2/(Z1+Z2)` es correcto si y
   solo si la salida es el único camino hacia el común. En lugar de intentar detectar
   la forma, se **calcula y se contrasta** con el MNA; si discrepa, se declara
   `UNSUPPORTED`. La garantía la da la comprobación, no una precondición frágil.
3. **La fuente de entrada se aparta, no se anula.** En `Z(s)` las fuentes se anulan
   (Thévenin); en `H(s)` la que excita el divisor **es** el generador, así que se
   saca del cálculo y las demás se anulan. Se distingue por el puerto de entrada
   (`entrada`, `común`), no por el puerto de la reducción.
4. **Precedencia publicada.** `*` y `/` ligan más que `//`, que liga más que `+`. El
   cociente parentiza el numerador compuesto y **siempre** el denominador compuesto
   (`1/(s*C1)`, `(R3//R4)/(R1+R2+…)`), de modo que lo escrito se relee sin ambigüedad.
5. **Valores y puntos «redondos».** Los valores sembrados son potencias de 10 y los
   `s` potencias de 10 (o inversas): el circuito de comprobación pasa por `Decimal` y
   así cae en decimales finitos. Aun así se acepta `rel ≤ 1e-12` en el contraste (el
   último dígito de `Decimal`), y el mensaje del informe lo hace explícito.
6. **`Z` es una prueba; `H` es una validación.** Una discrepancia en `Z` (que sale de
   un cálculo exacto) se deja **visible** en el informe; en `H` (que parte de una
   hipótesis) **degrada** a `UNSUPPORTED`. Es la diferencia entre un error propio y
   un caso fuera de alcance.
7. **La fila del diálogo se generaliza.** «Equivalente simbólico» enseña `Rth` para
   redes resistivas y `Z(s)` cuando hay L o C, sin depender de que exista el
   equivalente numérico de Thévenin (los circuitos con C/L no lo tienen).

## 3. Límites que quedan

- **MNA simbólico completo.** Sin fuentes dependientes no hay `Av0 = −gm·RD/(1+gm·RS1)`
  ni expresiones de nudos: eso es su propia ola XL (álgebra racional multivariable).
- **`H(s)` solo de divisores.** Otras topologías (puentes, realimentación) se
  declaran mientras no haya MNA simbólico.
- **Sin tabla ni antitransformada.** El constructor transformado da `Z(s)`/`H(s)`;
  la tabla de pares y la vuelta al tiempo siguen pendientes.
- **Contraste solo real.** El camino a `s = jω` contra `ac.frequency_response`
  (magnitud y fase) queda por añadir.
- **`H(s)` sin vista propia.** Vive en el dominio y el servicio; la UI entra por la
  fila de `Z(s)`. La verificación de `H(s)` en pantalla es el siguiente paso natural.
