# Gate: CI-9 — resistencia de base y Cπ, Cμ en el balance y en Floquet

Fecha: 2026-10-28 · Rama: `claude/ci9-51-espectro-floquet`. Sigue al CI9-51
(§5: «el modelo del transistor: sin capacidades de unión ni rb»). Linux,
Python 3.13, ngspice 42. Todo local, **no es CI** (§6).

| Pendiente (CI9-51 §5) | Estado |
|---|---|
| Transistor sin rb | **Hecho** con `r_bb` en `amplitud_balance_armonico` y `modelo="floquet"`; umbral a −0,03 % (Colpitts) y −0,027 % (Pierce) de ngspice con los mismos parásitos (§2) |
| Transistor sin capacidades de unión | **Parcial**: Cπ y Cμ **constantes** (ya estaban en la red; ahora contrastadas con ngspice dentro de Floquet). Las capacidades de unión que dependen de la tensión (CJE, CJC) **no** |
| Paso de ngspice fuera del Hartley y el Pierce | **Medido en el Colpitts con rbb**: 400 frente a 100 puntos por ciclo mueve el umbral −2,7·10⁻⁴ (§3) |
| Umbral lineal fuera de los 9 circuitos | 2 circuitos más (con parásitos); fuera de esos 11, sin medir |
| Cotas rigurosas del espectro | Sin cambios |
| CI | No ejecutado (§6) |

## 1. `r_bb`

`_circuito_hb(..., rbb=)`: el transistor ve la base interna `bi`
(`_base(rbb)`), unida a la base exterior `b` por `rbb`. En `bi` van la
exponencial (el `vbe` que lee `H`), la inyección de la corriente de base
(ic/β), Cπ y Cμ; el resto de la red (L, C2, RB, CB, el cristal) sigue en `b`.
`_NucleoBalance(..., rbb=)` guarda `base`; `H = (v_bi − v_e)/ic` y el espectro
de Floquet (`_mna_flotante`) usan esa base.

Entradas:

- `amplitud_balance_armonico(..., r_bb=)`: con rbb no se exige la fila «un
  armónico sin CB ni CE: es la función descriptiva» (la descriptiva no tiene
  rbb y solo da la semilla del Newton).
- `estabilidad_amplitud(..., modelo="floquet", r_bb=)`. El promediado del
  balance (que da las semillas y la semilla del umbral) monta la banda base
  a mano **sin rbb**: con `modelo="descriptiva"` o `"balance"` y `r_bb`, falla
  cerrado (`EntradaInvalida`). En Floquet con rbb las filas de la portadora
  son las de `amplitud_balance_armonico` **con rbb** (y se exige que la
  órbita de Floquet sea esa: `x` a 10⁻²⁰); las del promediado sin rbb son
  informativas. Los exponentes, el umbral y el espectro completo (CI9-51) son
  con rbb.
- Supuestos: «rbb = … Ω hasta la base interna…»; Cπ y Cμ se declaran
  **constantes (no de unión)**.

Límite encontrado: con rbb ≲ 0,1 Ω (Cπ 20 pF) la comprobación de polos de un
armónico (`MnaS.polos`, Durand–Kerner) no converge (polo en −1/(rbb·Cπ)) y
`amplitud_balance_armonico` lanza `EntradaInvalida`: falla cerrado, no da
un resultado sin comprobar.

## 2. Contraste con ngspice

ngspice con los **mismos parásitos** (`circuits_umbral_lineal_ngspice.transistor`):
resistencia `RBB` explícita y Cπ, Cμ lineales en la base interna; umbral
lineal por el polo de la envolvente (método del CI9-49/50), interpolado entre
dos CE.

| Circuito | ngspice (100 ppc) | Floquet con rbb | Floquet sin rbb (Cπ, Cμ) | Sin parásitos (CI9-50) |
|---|---|---|---|---|
| Colpitts 1 mA, rbb 100 Ω, Cπ 20 pF, Cμ 2 pF (12 armónicos) | 0,47777 µF | 0,477632 µF (**−0,03 %**) | 0,474993 µF (−0,58 %) | 0,47260 µF (−1,1 %) |
| Pierce 40 µA, rbb 200 Ω, Cπ 10 pF, Cμ 1 pF | 41,244 nF | 41,2334 nF (**−0,027 %**) | 42,1047 nF (+2,09 %) | 37,52 nF (−9 %) |

σ medida (1/s), Colpitts: −220,6, −83,3, +67,1, +221,5 en 0,47; 0,475; 0,48 y
0,485 µF. Pierce: −410,2, −77,3, +239,1, +532,8 en 40, 41, 42 y 43 nF. La
prueba con rbb y sin ella separa los modelos: rbb no es despreciable aquí.

El Colpitts con rbb **necesita 12 armónicos**: con 6 la truncación de la
portadora y de Floquet pasa de 10⁻⁴ y la función falla cerrado
(`estable = None`); con 10, Floquet aún no pasa; con 12 pasan todas las
filas. El Pierce con rbb pasa con 6.

## 3. Paso de ngspice en el Colpitts

Con rbb el polo rápido `−1/(rbb·Cπ)` ≈ −4,6·10⁸ 1/s es más rápido que el paso
de 100 puntos por ciclo (5,6 ns). Con 400 puntos por ciclo: σ = −81,7 y
+73,1 1/s; umbral 0,477640 µF (−2,7·10⁻⁴ frente a 100 ppc); Floquet a
**−0,002 %**.

## 4. Pruebas sin ngspice

`tests/test_circuits_ci9_floquet_rbb.py`:

- `H` del dominio (Decimal, `MnaS`) frente a un **nodal escrito a mano** en
  numpy (nudos b, bi, c, m, e; sin `_circuito_hb` ni `MnaS`) en cuatro `s`:
  10⁻¹².
- Linealidad en rbb pequeña: el desplazamiento de f con 1 Ω es la décima
  parte del de 10 Ω (10⁻³) y el de x (10⁻²); con 0,1 Ω falla cerrado.
- Pierce y Colpitts con rbb en Floquet: todas las filas, umbrales fijados.
- Espectro con rbb frente al QZ de scipy (Pierce a 40 y 43 nF): mismos ceros
  de la banda central, 0 y 2 inestables.
- Con rbb y `modelo="descriptiva"`/`"balance"`: `EntradaInvalida`.
- **Mutaciones** (4/4 detectadas por el nodal a mano, > 10⁻⁹): Cπ en la base
  exterior, Cμ en la base exterior, la inyección de base en la base
  exterior, `vbe` leído en la base exterior.

## 5. Lo que no se ha probado

- **Capacidades de unión** que dependen de la tensión (CJE, CJC del modelo
  de Gummel–Poon) y la carga de difusión (TF): no están en el dominio. Cπ y
  Cμ son constantes en el dominio y en el contraste.
- rbb dependiente de la corriente (IRB, RBM): no.
- rbb en el promediado (`descriptiva`, `balance`): falla cerrado; las
  semillas de Floquet con rbb salen del promediado sin rbb.
- El umbral en más circuitos con parásitos: 2 medidos (11 en total contando
  los 9 del CI9-50).
- Cotas rigurosas del espectro (CI9-51 §5), sin cambios.
- CI (§6).

## 6. Comandos

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 4 -rP` sobre `test_circuits_ci9_floquet_rbb.py`, `test_circuits_ci9_floquet_rbb_ngspice.py` y los 12 ficheros de osciladores del CI9-51 (externas con ngspice 42 incluidas) | **174 passed** (39 min 45 s). Salida de las externas nuevas: Colpitts umbral ngspice 4,777688·10⁻⁷ F, Floquet −0,029 %, sin rbb −0,581 %; 400 ppc 4,776395·10⁻⁷ F (−2,70·10⁻⁴), Floquet −0,002 %; Pierce 4,124440·10⁻⁸ F, Floquet −0,027 %, sin rbb +2,086 % |
| `python tests/circuits_matriz_logica.py --write` | matriz regenerada (CI-AN-41) |
| suite completa `QT_QPA_PLATFORM=offscreen python -m pytest -m "not external" -q -n 4` (local) | **15 518 passed, 35 skipped, 1 xfailed, 2 failed** (recuento de la salida `-qq`). Los 2 fallos son los del CI9-51 (`test_circuits_ci9_lab_no_verificados_oraculos.py`: `pytest.approx` con tolerancia `Fraction` en pytest 9.2.0), que también fallan en `main`; no los toca este cambio |

CI de GitHub: **no ejecutado** (fusión a `main` sin CI, por decisión del usuario).
