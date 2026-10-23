# Gate: CI-2 ola 13 — El MNA simbólico: el puente deja de declararse

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`domain/engineering/circuits/mna_simbolico.py` (nuevo: polinomios de Laurent, MNA
y Cramer), `domain/engineering/circuits/simbolico.py` (el nodo `Neg` y el
respaldo del MNA en las dos entradas) y `application/engineering.py` (docstrings
del servicio) · Pruebas: `tests/test_circuits_mna_simbolico.py` (11 nuevas),
`tests/test_circuits_simbolico.py` (2 reescritas) y `tests/test_circuits_ci2_jw.py`
(1 reescrita). La UI no cambia: solo viaja el texto.

La ola 8 reducía serie/paralelo y **declaraba** `UNSUPPORTED` lo que no cerraba
—un **puente**—. El §4.11 lo listaba como laguna principal: «no hay solver
simbólico de circuitos». Esta ola entrega la **primera rebanada** del MNA
simbólico: `Z(s)` y `H(s)` de una red **arbitraria** sin fuentes dependientes,
como **razón exacta de polinomios** en `s` y en los símbolos.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El puente deja de declararse: `Z(s)` por MNA simbólico | ✔ | `equivalente_simbolico` resuelve el puente como `(R1*R2*R3+…)/(R1*R2+…)`, `SOLVED` con contraste |
| `H(s)` de una red que no es un divisor | ✔ | `funcion_transferencia` da la razón exacta (`R3/(s*C1*R1*R2+s*C1*R1*R3+R1+R2+R3)`) |
| Aritmética **exacta**: nada de `float` en el dominio | ✔ | polinomios de Laurent con coeficientes `Fraction`; sin `float` en todo el módulo |
| Sin aproximar: lo no cubierto se declara | ✔ | fuera de R/L/C/V/I → no es del módulo y manda el otro camino; > `TOPE_MNA` → `LIMIT_EXCEEDED`; sin coincidencia con el motor → `UNSUPPORTED` |
| El resultado entra en el **árbol** del §4.11 | ✔ | `Valor`/`Producto`/`Serie`/`Cociente` + el `Neg` nuevo; `texto` (`a-b`, `(a+b)/(c+d)`), `evalua` y `simbolos_de` lo recorren |
| Segundo camino **independiente** y exacto | ✔ | en un `s` **real** el transformado es resistivo: Thévenin para `Z`, `resolver_dc` para `H`, en varios `s` reales |
| Evaluable también a `s = jω` (ola 12) | ✔ | el mismo árbol del MNA se contrasta con el motor de CA (`test_el_contraste_a_jw_del_no_divisor`) |
| Se sigue prefiriendo la forma UPC `//` cuando existe | ✔ | las 44 pruebas del `simbolico` serie/paralelo siguen verdes sin tocar sus textos |
| La UI no recalcula: el texto es del servicio | ✔ | `test_el_servicio_resuelve_el_puente` compara el servicio; la UI solo pinta |
| Sin Qt en el dominio | ✔ | `mna_simbolico.py` no importa Qt |

**Pruebas**: 11 en `tests/test_circuits_mna_simbolico.py` (el nodo `Neg` —texto,
evaluación, símbolos—, el puente resistivo y con `C`, la razón evaluada a mano,
la `H(s)` del no-divisor, su contraste a `s = jω`, la fuente dependiente que
sigue fuera, el tope de incógnitas, la red abierta que no inventa informe y el
servicio), 2 reescritas en `tests/test_circuits_simbolico.py` y 1 en
`tests/test_circuits_ci2_jw.py` (las tres codificaban el límite anterior). Sin
regresiones en el lote del área (285 verdes: simbólico, dominio, CI-2/CI-3 y UI).

## 2. Decisiones

1. **MNA simbólico, no un CAS.** No se usa `mathlab/mvexpr` (dominio ajeno) ni un
   GCD de polinomios (no existe): la matriz de admitancias se resuelve por
   **Cramer** y el determinante se expande **por cofactores** (sin divisiones, que
   es lo que permite trabajar sobre polinomios). El límite —la expresión puede no
   ser **mínima**— se declara en la docstring, la cabecera y aquí. Cancelar el
   monomio común y limpiar exponentes negativos es todo lo que se hace sin GCD.
2. **El MNA es respaldo, no sustituto.** Cuando la red **sí** es serie/paralelo,
   `R1//R2+R3` se lee mejor que su polinomio expandido: las dos entradas intentan
   la reducción primero y **caen al MNA** solo si no cierra (o si el motor
   desmiente la hipótesis del divisor). Así ninguna salida histórica cambia.
3. **El resultado es el del árbol del §4.11.** En vez de un tipo propio con su
   impresor y su evaluador, la razón se convierte al árbol común. Solo hizo falta
   un nodo **`Neg`** (con su texto `a-b`, que parentiza el sustraendo compuesto),
   porque el álgebra anterior era toda de signo positivo. Regalo: `evalua` a
   `s = jω` (ola 12) funciona sobre el resultado del MNA **sin tocar nada**.
4. **Segundo camino con el motor de siempre.** El MNA no se cree a sí mismo: en un
   `s` **real** toda impedancia es una resistencia y el transformado lo resuelve
   el motor exacto —Thévenin para `Z` (fuente de prueba), `resolver_dc` para `H`—.
   Sin coincidencia, `UNSUPPORTED`. La red **abierta/singular** devuelve `None`
   (no un informe) para que manda el motivo del otro camino (`ABIERTO`).
5. **Lo que no se cubre se declara.** Fuentes **dependientes** (`E`/`G`/`F`/`H`,
   `Av0`), diodos, transistores y op-amp no son del módulo: `_en_alcance` lo dice
   y el informe del camino serie/paralelo (`cubre R, L, C, V e I`) manda. Por
   encima de `TOPE_MNA = 8` incógnitas (la expansión de determinantes es `n!`) →
   `LIMIT_EXCEEDED`; el tope de 12 símbolos del §4.11 se respeta igual.

## 3. Límites que quedan

- **Fuentes dependientes y `Av0`** (VCVS/VCCS/CCVS/CCCS, op-amp): es la siguiente
  rebanada del MNA simbólico. Sin ellas no se cubren los amplificadores con
  dependientes, que es lo que los exámenes piden con `A`/`gm`.
- **La expresión puede no ser mínima.** Sin GCD polinómico, una razón puede
  llevar un factor común polinómico (no monomial) sin cancelar. Es correcta y
  evaluable; se declara que no es canónica.
- **`TOPE_MNA = 8`.** La expansión de determinantes es factorial: una malla densa
  grande se declara `LIMIT_EXCEEDED` en vez de colgarse.
- **Una sola rebanada de `H`.** No hay `H(jω)` «nuevo» que no dé ya la ola 12: el
  contraste a `jω` **reutiliza** el resultado del MNA porque está en el mismo
  árbol. El **barrido** de frecuencias desde la UI sigue pendiente.
