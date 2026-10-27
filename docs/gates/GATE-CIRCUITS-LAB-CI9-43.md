# Gate: CI-9 — lo que el gate CI9-42 dejó abierto

Fecha: 2026-10-27 · Rama: `claude/gate-circuits-lab-ci9-42-c3c36a`. Revisa
el §1 (tres cascadas que seguían declarando), el §3 (squegging de un solo
montaje) y el §4 (µp(N) del Ge) de `GATE-CIRCUITS-LAB-CI9-42.md`.

**Estado: µp(N) del Ge implementada con fuente completa; las tres cascadas que declaraban, certificadas;
squegging ampliado a la polarización por divisor (RE ∥ CE) y contrastado en
cinco puntos de diseño más. Sigue sin ser un criterio universal.**

| Limitación (CI9-42) | Estado | Alcance |
|---|---|---|
| µp(N) del Ge | **Cerrada** | ley de Bradley (2020) con sus cuatro parámetros; transcrita y contrastada con su forma original; dispersión frente a la deriva medida declarada (§1) |
| Tres cascadas de orden alto | **Cerrada** | causa aislada y corregida (§2) |
| Squegging de un solo montaje | **Ampliado, no universal** | emisor por I∥CE o RE∥CE; umbral contrastado con ngspice en 4 puntos con fuente y 1 con RE; caso sin régimen estable contrastado (§3) |

## 1. µp(N) del Ge

**Fuente.** La tesis de L. J. Bradley (Newcastle, 2020), *Modelling the
Cryogenic Properties of Germanium for Emerging Liquid…*, ahora accesible
(el proxy ya no la bloquea), tabla 3.2: modelo de Philips (Klaassen),
`1/µ = 1/µ_L + 1/µ_A`, con huecos µ_máx = 2100, µ_mín = 100 cm²/V·s,
α = 0,55, N_ref = 4·10¹⁷ cm⁻³, θ = 2. Los dos últimos coinciden con los
fragmentos del artículo del mismo grupo (IEEE TED 67, 4099, 2020) que el
gate CI9-42 ya citaba.

**Reducción.** A 300 K, sin compensar y para el mayoritario (N_sc =
N_sc,eff = n + p = N), `µ_A = µ_N·(N_ref/N)^α + µ_c` con
`µ_N = µ_máx²/(µ_máx − µ_mín)` y `µ_c = µ_máx·µ_mín/(µ_máx − µ_mín)`, y
`1/µ = 1/µ_máx + 1/µ_A` se reduce **exactamente** a Caughey–Thomas
`µ_mín + (µ_máx − µ_mín)/(1 + (N/N_ref)^α)`. Se usa el camino `ct` que ya
tenía `movilidad`; desaparece el modelo «red» (cota) y su código.

| Prueba | Oráculo | Resultado |
|---|---|---|
| µp(N), N = 0 … 1e21 (6 puntos) | forma de Philips de la tesis en **mpmath** (sin pasar por CT) | 1e-40 |
| Límite de red | deriva de Prince 1953 vía Ioffe (1900 ± 50) | 2100: **+10,5 %**; se declara, no se corrige |
| Barra Ge p, 1e16 | fórmula completa en mpmath (neutralidad, µp Philips, µn Hilsum) | 1e-15 |
| Barra Ge n, 1e16 | antes no se sellaba (minoritario solo acotado) | ahora se sella |

**Límites.** 300 K (no se implementa θ ni la dependencia en T); el
minoritario usa la misma ley que el mayoritario (Klaassen distingue
N_sc,eff del minoritario; no se modela); los electrones del Ge siguen con
Hilsum (Hall), así que una barra mezcla fuentes y lo avisa. No se ha
contrastado con medidas de µp(N) a dopaje alto (Golikova 1961 solo está en
figura).

## 2. Cascadas de orden alto

**Causa aislada.** `DecimalComplex` hace **todas** sus operaciones con
`make_context()` (50 cifras fijas), sea cual sea la precisión ambiente; por
eso subir el contexto a 90 cifras no cambiaba nada. Con un solo radio `R`
la DFT da `c_j` con un error absoluto ≈ `u·máx|P en el círculo|/R^j`; en
grado 53 y 2,6 décadas de banda eso deja ~1e-24 en la banda. Medido
(Chebyshev II n = 11, macromodelo completo, 53 reactivos):

| Medida | Resultado |
|---|---|
| desajuste en el mejor radio, 50 / 90 cifras ambiente | 7,3e-25 / 5,6e-25 |
| número de condición de Horner κ en la banda | ≤ 7,8e5 (no es la evaluación) |
| nodos de la DFT pulidos a la precisión ambiente | sin efecto (se descartó el cambio) |
| **mezcla de radios por coeficiente** | **2,2e-43** |

**Cambio.** `MnaS.funciones_de_red` acepta una tupla de radios y toma cada
coeficiente del radio que minimiza su cota `máx|P|/R^j` (num y den son los
polinomios de Cramer sin normalizar, así que casan). `filtros_opamp` lo
intenta **después** de los cinco radios sueltos: lo que ya se certificaba
no cambia de camino. El contraste con el MNA sigue a **1e-25**; no se
relaja nada.

| Caso (`1000/1/4000/40`, macromodelo completo) | Antes | Ahora (cada etapa frente al pico de ngspice 47) |
|---|---|---|
| Chebyshev II n = 7 (regresión) | certificado | certificado, < 1e-6 |
| Chebyshev II n = 11 | declara | **certificado**, < 1e-6 |
| Chebyshev II n = 12 | declara | **certificado**, < 1e-6 |
| Elíptico n = 10 | declara | **certificado**, < 1e-6 |

La prueba (`test_cascada_de_grado_alto_completo_contra_ngspice`) exige
`real_motivo == ""`, una excursión por etapa y |exacto/ngspice − 1| < 1e-6;
no imprime el peor error por caso, así que aquí no se da (el CI9-42 daba
~1e-10 con su barrido). Prueba unitaria sin ngspice
(`test_mezcla_de_radios_por_coeficiente`): un radio en tupla es idéntico al
escalar, y la mezcla (radio bajo + alto) queda < 1e-40 y por debajo del
radio bajo solo. Alcance: los cuatro casos nombrados; Chebyshev II n = 12
con `gbw_ro` y los otros del barrido del CI9-41 no se han vuelto a correr
con ngspice tras el cambio (siguen por el camino de un radio, que no cambia).

## 3. Squegging

**Ampliación.** `estabilidad_amplitud(..., r_emisor=RE)`: emisor por RE ∥ CE
a tensión fija (polarización por divisor; `RB` es su Thévenin). En el
promediado, `CE·ve' = δI/α − ve/RE`. Sin `CB`, forma cerrada:
`CE_crít = (1/α + re/RE)/(σ'·x·(g·I1/I0 + g'))` (`re = VT/I`), con
determinante positivo solo si `−g'/α > re·(g·I1/I0 + g')/RE`. Si no, el
promediado es una silla: la rectificación sube I con la amplitud más de lo
que g(x) la baja, y **no hay CE estable** (con los valores de prueba, para
RE ≲ 8·re).

| Prueba | Oráculo | Resultado |
|---|---|---|
| Polinomio característico con RE, 3 casos | **sympy** desde las ecuaciones | coeficientes a 1e-15; misma decisión |
| Umbral sin CB con RE = 10 k y 100 kΩ | traza 2×2 en **mpmath** | 1e-20 |
| RE = 1 kΩ con re ≈ 517 Ω (sin CB) | det < 0 | sin umbral; polo real positivo |
| Umbral con fuente, 3 puntos más: (2 mA, 100 nF, 1 kΩ), (0,5 mA, 100 nF, 2,2 kΩ), (1 mA, 1 µF, 1 kΩ) | **ngspice 47**, CE = 0,75 y 1,33 × umbral | los tres: 0,75 × converge a la amplitud del dominio (±2 %; con 1 µF: 0,4565 V frente a 0,4557 V); 1,33 ×: ráfagas (< 1 % y > régimen) |
| Umbral con RE = 2 kΩ (I media medida en ngspice) | **ngspice 47** | 0,75 × umbral: converge a la amplitud del dominio; 1,33 ×: ráfagas |
| RE = 200 Ω (silla) | **ngspice 47** | el dominio no da CE estable; ngspice no se asienta en la amplitud del dominio |
| RE = 500 Ω | — | la rectificación lleva I a 5,6 mA y un polo pasa de ω/10: **sin veredicto** (falla cerrado) |

**Hallazgos.** Con `CB` = 1 µF o `RB` = 2,2 kΩ el modo lento necesita
~30 000 ciclos: con 9000 la envolvente aún oscila y la prueba parecía un
fallo. Con RE la corriente media en régimen no es la de continua (la
rectificación la sube): la `I` que pide el dominio es la del régimen.

**Alcance.** Sigue sin ser universal: un solo tanque (L, C1, C2, R), el
Hartley no se acepta, el umbral se contrasta con una horquilla de ±33 %
(0,75–1,33), no se ha medido el umbral exacto de ngspice. Con RE el único
punto contrastado tiene RE ≫ re (el factor `1 + α·re/RE` es ~1 %), así que
el término nuevo solo está contrastado por su predicción de silla, no por
el desplazamiento del umbral.

## 4. Comandos

Windows 11, Python 3.14, ngspice 47 (en `PATH`); todo local, **no es CI**.

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola38_semiconductores.py -q` | **53 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_grado32.py tests/test_circuits_ci9_ola41_filtros_real.py -q -n 4` | **16 passed** (1 h 31 min; sin la prueba de la mezcla, añadida después) |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_grado32.py -q -k mezcla` | **1 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_squegging_ngspice.py -q -n 4` | 6 passed, 1 failed (el punto de 0,5 mA con 9000 ciclos); con 30 000 ciclos: **1 passed** |
| `python -m pytest -o addopts="" <filtros, mna, dispositivos, semiconductores, osciladores, squegging, ola37, ola41_catalogo, matriz> -q -n 4` (31 ficheros) | **756 passed** |
| `python tests/circuits_matriz_logica.py --write` | matriz regenerada |

**No ejecutado:** la suite completa (el CI9-42 la corrió en Linux sobre
`5a1a0df`), el barrido del §2 del CI9-41 entero con ngspice tras el cambio
de la DFT, y CI.
