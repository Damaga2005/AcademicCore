# Gate: CI-9 — lo que el gate CI9-43 dejó abierto

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Revisa el §2
(barrido de la guarda tras el cambio de la DFT), el §3 (squegging con RE) y
el §1 (µp(N) del Ge) de `GATE-CIRCUITS-LAB-CI9-43.md`.

| Limitación (CI9-43) | Estado | Alcance |
|---|---|---|
| Desplazamiento del umbral por RE sin contrastar | **Cerrada en un punto** | RE = 600 Ω: el umbral de ngspice cae entre 0,975 y 1,00 × el del dominio con RE; el de la fuente queda un 14,6 % por debajo (§1) |
| Silla con RE contrastada solo cualitativamente (RE = 200 Ω) | **Medida en un punto** | RE = 400 Ω: el inicio de la silla del dominio queda ~6 % por encima del pliegue de ngspice (§2) |
| Barrido del CI9-41 sin repetir tras la DFT | **Cerrada** | 106 casos diseñables certificados; contraste con ngspice de todos ellos (§3) |
| µp(N) del Ge fuera de 300 K; frente a medidas a dopaje alto | **Sigue abierta** | no se ha tocado (§4) |

Entorno: Linux, Python 3.13, **ngspice 42** (el CI9-43 usó ngspice 47 en
Windows). Todo local, **no es CI**.

## 1. Squegging: el desplazamiento del umbral por RE

El CI9-43 solo tenía un punto con RE (2 kΩ), donde el factor `1 + α·re/RE`
desplaza el umbral un ~1 %, dentro de la horquilla de ±33 % de la prueba.
Exploración en el dominio (I y CB = 100 nF, RB = 1 kΩ): el desplazamiento
crece al bajar RE hasta que aparece la silla. Con I ≈ 0,5 mA:

| RE | CE_crít con RE / con fuente (dominio) |
|---|---|
| 5 kΩ | 1,021 |
| 1 kΩ | 1,105 |
| 600 Ω | 1,175 |
| 400 Ω | 1,262 |
| ≤ 300 Ω | silla (sin CE estable) |

**Punto contrastado: RE = 600 Ω, VEE = −0,83 V.** ngspice mide
I = 0,5145 mA (0,5151 mA tras 60 ms; el polo más lento del dominio es
−3500 s⁻¹, así que 5 ms bastan). CE_crít con RE = 0,6048 µF, con fuente
0,5165 µF (cociente 1,171).

| CE / CE_crít con RE | CE / CE_crít con fuente | ngspice (20 000 ciclos) |
|---|---|---|
| 0,80 | 0,937 | converge |
| 0,90 | 1,054 | converge (la envolvente baja ×3 cada 2000 ciclos) |
| 0,95 | 1,112 | converge |
| 0,975 | 1,142 | converge (lento) |
| 1,00 | 1,171 | ráfagas |
| 1,10, 1,20 | 1,29, 1,41 | ráfagas |

El umbral de ngspice está entre 0,975 y 1,00 × el del dominio con RE. El
modelo con fuente predice squegging en todo el intervalo 0,85–0,975 × y
ngspice converge ahí: **el término re/RE es necesario y su tamaño casa a
menos de un 2,5 %** en este punto.
Prueba: `test_re_desplaza_el_umbral` (0,95 × converge, 1,05 × ráfagas; el
dominio con fuente dice «squegging» a 0,95 ×). Mutación: quitar `−ve/RE`
de la fila del emisor ⇒ la prueba falla.

## 2. Squegging: la silla con RE = 400 Ω

Al buscar el punto de 0,5 mA con RE = 400 Ω, las simulaciones de 6000–9000
ciclos (3–5 ms) daban corrientes que no cuadraban (0,48 y 0,56 mA con la
misma VEE). Causa: el modo lento de la polarización cerca del pliegue tiene
τ ≈ 15 ms; 5 ms no bastan. Con 110 000–220 000 ciclos (60–120 ms):

| VEE | I final en ngspice | Régimen |
|---|---|---|
| −0,720 V | 0,2752 mA | pequeño, estable |
| −0,725 V | 0,3856 mA | pequeño, estable |
| −0,726 V | 0,4278 mA | pequeño, estable |
| −0,7265 V | 0,4589 mA | pequeño, estable |
| −0,727 V | 0,5224 mA | pequeño, estable (se acerca con razón ~0,45 cada 12 ms) |
| −0,7272 V | ~0,53 mA durante ~25 ms, luego 4,47 mA | escapa |
| −0,7275 V, −0,73 V | 4,47 mA (2,1 V en la base) | grande |

El dominio da estable por debajo de **0,5585 mA** y silla por encima. El
pliegue de ngspice está entre 0,5224 mA y ~0,53 mA: **el del dominio queda
~6 % por encima**. Coherente con ello, la tasa del modo lento en 0,5224 mA
es −65 s⁻¹ en ngspice (de la razón de aproximación) y −87 s⁻¹ en el
dominio (más lejos de su pliegue). Se mide; **no se corrige** ni se conoce
la causa (el promediado al primer armónico es la candidata, no comprobada).
Prueba: `test_re_400_silla_contra_ngspice` (inicio de la silla del dominio
en 0,55–0,57 mA; −0,725 V estable y el dominio dice estable; −0,727 V
estable entre 0,9 y 1,0 × el inicio del dominio; −0,7275 V escapa a > 4 mA).

Lo que **no** dice: el régimen grande (4,47 mA, 2,1 V en la base) no lo
modela el dominio (fuera del primer armónico); la silla solo se ha medido
en este RE.

## 3. Barrido de la guarda tras el cambio de la DFT

`PYTHONPATH=src python tests/circuits_barrido_guarda.py <familias>` (5
familias × n = 2…12 × macromodelos `gbw_ro` y completo; 4 procesos):

| Familia | `gbw_ro` | completo |
|---|---|---|
| Butterworth, Chebyshev I, Bessel | OK en todos | OK en todos |
| Chebyshev II | OK en todos (n = 12 declaraba en el CI9-41) | OK en todos (n ≥ 7 declaraba en el CI9-41) |
| Elíptico n = 2…10 | OK en todos | OK en todos (n ≥ 7 declaraba en el CI9-41) |
| Elíptico n = 11, 12 | no se diseña (Q = 851 y 1784 > máximo de la topología) | idem |

106 casos diseñables, **106 certificados** (contraste interno con el MNA a
1e-25); 0 declaran. El más lento: Chebyshev II n = 12 completo, 488 s.

Contraste con ngspice de los 106 (excursión real de cada etapa frente al
pico de ngspice por barrido AC grueso + fino, como
`test_cascada_de_grado_alto_completo_contra_ngspice`; script
`tests/circuits_barrido_guarda_ngspice.py`): **106/106 dentro de 5,5e-9** en todas las etapas. Peores:
Chebyshev I n = 5 completo 5,4e-9; elíptico n = 10 completo 1,6e-9; elíptico n = 8 `gbw_ro` 1,4e-9.
La prueba existente exige < 1e-6. No se ha separado de dónde viene ese 1e-9 (lo más probable es la
resolución del barrido AC de ngspice, 2000 puntos/década + 4001 lineales; no comprobado).

## 4. µp(N) del Ge

No se ha tocado. Para salir de 300 K hace falta la dependencia en T del
modelo de Klaassen (θ y las de µ_mín, N_ref, α) de una fuente con todos sus
parámetros; no se ha consultado ninguna en esta sesión y no se escribe de
memoria. Siguen sin contraste las medidas a dopaje alto (Golikova 1961 solo
en figura).

## 5. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_cierre_squegging_ngspice.py -k "con_re or re_pequena or contra_ngspice"` (ngspice 42) | **3 passed** (las del CI9-43, ahora con ngspice 42) |
| `… -k desplaza` | **1 passed** (3 min 15 s) |
| `… -k silla` | **1 passed** (5 min 34 s; dos intentos fallaron antes por la prueba: 110 000 ciclos no bastaban para el escape y un umbral 8 × mal puesto) |
| mutación `−ve/RE` | detectada |
| barrido de la guarda (§3) | 106/106 OK |
| barrido con ngspice (§3) | 106/106, peor 5,4e-9 |

## 6. Lo que no se ha probado

- El squegging sigue sin ser un criterio universal: un tanque, Hartley
  fuera, dos puntos con RE contrastados en umbral/pliegue.
- La causa del ~6 % en el pliegue con RE = 400 Ω.
- µp(N) del Ge fuera de 300 K.
- Suite completa del repositorio y CI.
