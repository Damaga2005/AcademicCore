# Gate: CI-2 ola 4 — Laplace exacto: tabla, parciales y vuelta

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.8 (base matemática; el constructor del circuito transformado espera al MNA simbólico de §4.11) · Código: `src/academic_core/domain/engineering/circuits/laplace.py`

Cuarta ola de CI-2: polinomios en `Fraction`, raíces racionales por divisores, residuos por cover-up/derivadas, cuadráticas por coeficientes indeterminados, antitransformada evaluable en Decimal de 50 dígitos y teoremas con Routh certificado para el valor final.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Parciales exactas | ✔ | recombinación en puntos sembrados con igualdad de fracciones |
| Polos múltiples | ✔ | derivadas del cociente, t·e^−t exacto |
| Cuadrática irreducible | ✔ | completar cuadrado a e^σt·(cos, sin) |
| Antitransformada evaluable | ✔ | RC al escalón contra el canónico (25 cifras) |
| Valor final con Routh | ✔ | inestable o integrador ≥2 → se niega con motivo |
| Lo no exacto se niega | ✔ | grado alto sin raíces, impropia más allá de δ |

**18 pruebas** en `tests/test_circuits_ci2_laplace.py`.

## 2. Bugs cazados

| # | Bug |
|---|---|
| 1 | Cociente vacío indexado (`fracciones_parciales` de propia) |
| 2 | M = D/(s−r)^m calculado sobre el resto en vez del denominador |
| 3 | s³+1 como ejemplo sin raíces (tiene −1): s³+s+1 sí vale |
| 4 | `t_exp` solo servía a j=2; ahora k·t^p·e^(−at) con p! |
| 5 | `sen_cos` mezclaba ω con ω² entre construcción y evaluado |

## 3. Límites honestos

1. **Sin constructor transformado**: R→R, L→sL, C→1/sC con fuentes de c.i. espera al MNA simbólico (§4.11, laguna declarada del spec).
2. **Sin raíces irracionales**: grado > 2 sin racionales va por `control/poly` numérico.
3. **Sin fasores con pasos ni exámenes**: olas siguientes.
