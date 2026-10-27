# Gate: Circuitos — los ocho ítems «no verificado» en la vista CI-9

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Cierra el primer
punto de §6 de `GATE-CIRCUITS-LAB-MATRIZ-NO-VERIFICADOS.md`: las
calculadoras de CI-AN-13, CI-RF-16, CI-RF-18/19, CI-PW-16, CI-PW-19,
CI-PW-20 y CI-ME-08 estaban en el dominio y no en la vista CI-9
(`application/ci9_lab.CALCULOS`, botón «Dispositivos y analógico…»).

**Estado: las ocho están en la vista, resuelven con sus valores por defecto
y todas sus comprobaciones salen verdaderas en esos casos. Lo nuevo es la
capa de aplicación (lectura de campos, presentación y, para RF y FV, las
comprobaciones por otro camino). Los límites del dominio de cada ítem no
cambian (siguen en la matriz).** La UI se ha probado con `pytest-qt`
sin pantalla (offscreen), no con una persona.

## 1. Matriz: ítem → clave de la vista → lectura → comprobación en la vista → oráculo de la prueba → hueco

| Ítem | Clave | Qué lee la vista | Comprobación que enseña | Oráculo de la prueba (sin el dominio) | Hueco |
|---|---|---|---|---|---|
| CI-AN-13 | `gbw_etapa` | gm, rπ, Cπ, Cμ, Rs, RL' con unidades | el sello del dominio (\|H(j2πfH)\|² = \|A0\|²/2) | cableado: igual a `calc_gbw_etapa` (el oráculo de la fórmula está en la prueba del gate anterior) | sin oráculo nuevo aquí |
| CI-RF-16 | `multipuerto` | canónico o matriz «S11, S12; …» con a+bj o módulo∠grados; tolerancia | pasiva ⇒ Σi\|Sij\|² ≤ 1; sin pérdidas ⇒ = 1; teorema del 3 puertos; I = C + D (N = 4) | veredictos de los cuatro canónicos; acoplador con C, D, I a mano (log10 de float); el caso con columnas < 1 y det(I − SᴴS) < 0 | la no pasividad que solo ve un menor de orden ≥ 2 **no** se confirma: la comprobación sale «no» (falla cerrada) |
| CI-RF-18/19 | `rf_ganancias` | S11…S22, Γs, ΓL (\|Γ\| < 1) | G_T = G_P·M_in; G_T = G_A·M_out; \|Γin\| = 1 y \|Γout\| = 1 en centro + radio de cada círculo | K, µ, G_T, G_A, G_P, centro y radio con `cmath` desde las fórmulas de libro; K = 1,195 y \|Δ\| = 0,488 de Pozar ej. 12.3 | si G_A/G_P/círculos no existen con esas Γ, la comprobación sale «no» (falla cerrada); sin dibujo en Smith |
| CI-PW-16 | `transformador_nucleo` | f, Ae, Bm, forma, N, V, AL o μr/le/lg, Loc/Lsc | el sello del dominio (N redondeado y modelo T) | V = 4·f·N·Ae·Bm, N = ⌈V/(4fAeBm)⌉, Lm = AL·N², k = √(1 − Lsc/Loc), k_seno = π√2 | — |
| CI-PW-19 | `red_termica` | P, Ta, etapas «nombre=Rθ; …», Foster «Ri, τi; …», tp, T, Tjmax | el sello del dominio (nudos y punto fijo periódico) | Tj y Pmax con aritmética exacta; pico periódico por **superposición explícita de 60 000 pulsos** en mpmath (no la serie geométrica cerrada) | — |
| CI-PW-20 | `fotovoltaico` | Iph, I0, n, T, Rs, Rsh (vacío = ∞), Ns | la ecuación implícita sustituida en ISC, VOC y MPP (escrita en la vista, aparte del Newton del dominio); 0 < V_mpp < VOC, FF < 1 | ISC y VOC por `mpmath.findroot`; MPP por búsqueda dorada de P(V) con I(V) por findroot | parámetros constantes: sin irradiancia ni T de la célula (se avisa) |
| CI-PW-20 | `fv_dimensionado` | consumo, P del módulo, HSP, η, autonomía, DoD, V y C de batería | minimalidad: con un módulo o una batería menos no se llega | búsqueda entera exhaustiva con `Fraction` | — |
| CI-ME-08 | `galgas` | Vs, R, GF, ε, configuración, hilos, R del hilo | el sello del dominio (MNA con los brazos) | 1/4 a 3 hilos y offset a 2 hilos con `Fraction` | — |

El lector de complejos (`_complejo`) acepta `a+bj`, `±j`, `i`, coma decimal y
`módulo∠grados` o `módulo@grados`; se contrasta con `cmath` en 11 casos y
rechaza 7 entradas malas. Hallazgo al probarlo: el paso de grados a radianes
en el contexto por defecto (28 cifras) dejaba ~2,6·10⁻²⁸ en cos(90°); ahora
se hace con el contexto de trabajo (< 10⁻⁴⁵).

## 2. Pruebas de mutación (capa de aplicación)

Cada mutación se aplicó, se ejecutaron
`tests/test_circuits_ci9_lab_no_verificados_oraculos.py` y
`tests/test_circuits_ci9_lab_ui.py`, y se restauró el código.

| Mutación | Pruebas que fallan |
|---|---|
| polar sin pasar a radianes | 5 |
| S12 y S21 cruzados al leer | 1 |
| residuo FV sin Ns | 2 |
| «no pasiva» siempre verdadera | 1 |
| red térmica sin el periodo | 1 |
| el lector corta en el signo del exponente | 2 |
| M_in/M_out sin denominador | 3 |

7/7 detectadas.

## 3. Comandos

Linux, Python 3.13; todo local, **no es CI**. Dependencias instaladas en este
contenedor desde `requirements*.txt` (y `pytest-xdist`); `libegl1` para Qt.
ngspice no está instalado.

| Comando | Resultado |
|---|---|
| `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q tests/test_circuits_ci9_lab_no_verificados_oraculos.py tests/test_circuits_ci9_lab_ui.py` | **71 passed** |
| mutaciones (§2), script local | 7/7 detectadas |
| `python tests/circuits_matriz_logica.py --write` | matriz regenerada: CI-AN-13 gana el enlace a la prueba nueva; recuentos sin cambios |
| `python -m compileall -q src` | sin errores |
| suite ampliada (§4) | **3730 passed, 1 skipped** |

## 4. Suite ampliada

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 8 -m "not external" tests/test_circuits*.py
tests/test_rf*.py tests/test_f8p3_rf.py tests/test_architecture.py tests/test_f8p5_satcom.py
tests/test_e04_explainable_engineering_deep.py tests/test_*security*.py`: **3730 passed, 1 skipped**
(7 min 41 s). Las pruebas `external` (ngspice) quedan **deseleccionadas** con `-m "not external"`,
como en el CI; por eso el recuento no es comparable 1:1 con el del gate anterior (que las contaba
como skipped). No se ha corrido la suite completa del repositorio.

## 5. Lo que no se ha probado

- **Interacción humana** con el diálogo; solo el flujo con `pytest-qt` y los
  diálogos sustituidos (como el resto de CI-9).
- **CI**: no se ha ejecutado.
- CI-AN-13 en la vista solo se contrasta con la función del dominio.
- La comprobación de RF-16 para «no pasiva» solo confirma la que se ve en un
  menor de orden 1; las demás quedan como «no» en la vista.
- Sigue abierto lo que listan el gate CI9-43 y el CHANGELOG del 27-10 (3):
  squegging como criterio universal, µp(N) del Ge fuera de 300 K, el resto
  del barrido del CI9-41 tras el cambio de la DFT.
