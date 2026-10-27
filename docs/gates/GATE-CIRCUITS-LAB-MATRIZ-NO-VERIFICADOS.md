# Gate: Circuitos — los ocho ítems «no verificado» de la matriz trazable

Fecha: 2026-10-27 · Rama: `claude/exciting-darwin-bnwpr8`. Revisa los ocho
ítems cuyo «Límite / hueco» en `docs/labs/CIRCUITS_MATRIX.md` decía
«no verificado»: CI-AN-13, CI-RF-16, CI-RF-18, CI-RF-19, CI-PW-16, CI-PW-19,
CI-PW-20 y CI-ME-08.

**Estado: los ocho tienen implementación y contraste con un oráculo
independiente en los casos y muestreos nombrados abajo. No quiere decir que
estén «completos»: cada fila conserva su límite declarado.** CI-PW-01
también contiene la palabra «no verificado», pero en otro sentido: describe
el veredicto del contrato y no es uno de estos ocho, así que no se toca.

## 1. Matriz: ítem → implementación → supuestos → prueba → oráculo → resultado → hueco

| Ítem | Implementación (nueva) | Supuestos / dominio | Pruebas | Oráculo independiente | Resultado | Hueco que queda |
|---|---|---|---|---|---|---|
| CI-AN-13 GBW de una etapa | `calc_dispositivos.calc_gbw_etapa` | híbrido-π EC sin rb ni Ccs; Rs > 0 | 4 puntos de diseño (uno con Cμ = Cπ) + dominio | H(s) derivada en **sympy** desde las dos KCL; −3 dB por **mpmath** `findroot` sobre \|H(jω)\| | fH y GBW a 1e-25 relativo; \|H\| decreciente en 6 décadas | Rs = 0 (un polo y un cero) se rechaza; sin rb |
| CI-RF-16 recíproca, sin pérdidas, multipuerto | `rf.multiport` (`SMatrix`, `analyse`, canónicos, `three_port_theorem`, `coupler_figures`) | N ≤ 8; tolerancia explícita; pasividad por **todos** los menores principales | redes reactivas N = 2, 3, 4, 6; 6 redes pasivas o activas; Sylvester; canónicos; 30 tres-puertas aleatorios; acoplador; validación | **numpy**: `SᴴS`, `eigvalsh(I − SᴴS)`, S desde Z | residuo = norma de numpy a 1e-13; pasividad igual al signo del autovalor mínimo | directividad con el signo de Pozar: el spec escribe `20·log10\|S41/S31\|`, que tiene el signo cambiado |
| CI-RF-18 círculos de estabilidad | `rf.margins.stability_circles` | lado estable decidido por el origen (\|S11\| o \|S22\| < 1) | 120 S sembrados con los rangos del spec; ejemplo K = 3; recta y \|S\| = 1 | definición del borde: \|Γ_in(Γ_L)\| = 1 y \|Γ_out(Γ_s)\| = 1 en **numpy**, y puntos al 0,9·r y al 1,1·r | borde a 1e-8; lado estable correcto en todos; aparecen los dos casos (dentro y fuera) | sin dibujo en Smith; borde recto y \|S_other\| = 1 se declaran sin decidir |
| CI-RF-19 G_A, G_P, unilateral | `rf.margins.available_gain`, `power_gain`, `unilateral_gain`, `unilateral_figure_of_merit`, `output_reflection_loaded` | puerta pasiva para G_A/G_P (si no: UNSUPPORTED) | 120 S sembrados; S12 = 0; cota de U en 60 S; dominio | **numpy**: sistema lineal de ondas (fuente, red, carga) y potencias medidas; G_A como G_T con la carga Γ_out* | G_T, G_P y G_A a 1e-8/1e-9; G_TU = G_T exacto con S12 = 0 | la cota de U solo en el diseño conjugado; sin G_max ni círculos de ganancia |
| CI-PW-16 transformador | `calc_ac.calc_transformador_nucleo` | núcleo lineal; B uniforme; entrehierro sin franjas; modelo T con dispersión repartida a partes iguales | seno y cuadrada; ejemplo de 50 kHz (N = 18); Lm por Ampère y AL; Llk con k = 0,9 / 0,99 / 0,999; dominio | **mpmath** `quad` de v = N·Ae·dB/dt (sin 4,44); Ampère con B continuo en **numpy**; L1, L2 y M medidas en impedancia | V a 1e-25; Lm a 1e-12; k y Lsc reproducidos a 1e-10 | sin R_c, pérdidas ni saturación; dispersión asimétrica no |
| CI-PW-19 red térmica | `calc_dispositivos.calc_red_termica` | serie de n etapas en régimen; Foster unión→ambiente; pulsos rectangulares | nudos; Pmax; 2 redes de Foster; τ = 30 s frente a T = 50 ms; dominio | nudos con **numpy**; **scipy** `solve_ivp` durante 60 periodos; marcha exacta de 30 000 ciclos en **mpmath** | 1e-12 (nudos), 1e-7 (ODE), 1e-18 (marcha) | Cauer no se acepta; pulsos no rectangulares no |
| CI-PW-20 FV: I-V implícita, MPP, dimensionado | `optoelectronica.modulo_fotovoltaico`, `dimensiona_fotovoltaica` | un diodo con Rs y Rsh; parámetros constantes | 3 módulos (uno con Rsh = ∞); `celula_solar` existente; 3 dimensionados; dominio | I(V) explícita por la **W de Lambert** (mpmath); MPP por `findroot` de d(V·I)/dV; búsqueda entera exhaustiva | Isc a 1e-24; V_mpp a 1e-20; módulos y baterías iguales | sin irradiancia ni T; sin MPPT; el MPP es por bisección, no Newton (se declara) |
| CI-ME-08 galgas | `calc_dc.calc_puente_galgas` | galgas lineales en ε; medida en alta impedancia; hilos solo en 1/4 de puente | 5 configuraciones × 3 deformaciones; fórmula del spec; 2 frente a 3 hilos; dominio | nodal en **sympy** con los hilos como resistencias y el voltímetro Rm → ∞ (límite); sensibilidad por `diff` simbólica | Vo y dVo/dε **exactos** (Fraction) | sin amplificador de instrumentación ni compensación térmica |

## 2. Pruebas de mutación

Se inyectaron nueve errores, uno por fórmula. Cada uno se aplicó, se
ejecutaron las pruebas afectadas y se restauró el código. Las nueve
mutaciones quedaron detectadas (fallan las pruebas):

| Mutación | Pruebas que fallan |
|---|---|
| GBW sin el cero `Cμ/gm` en la cuadrática | 4 |
| pico periódico sin el denominador `1 − e^(−T/τ)` | 3 |
| `k = 4,44` en lugar de π√2 | 1 |
| `k_acoplo` sin la raíz | 3 |
| FV sin Rs en la exponencial | 3 |
| 3 hilos sin el hilo en el brazo adyacente | 3 |
| lado estable invertido | 4 |
| G_A calculada con Γ_in | 3 |
| Sylvester solo con los menores dominantes | 1 |

## 3. Cambio en la heurística de la matriz

`tests/circuits_matriz_logica.py` enlazaba una prueba a `ct.margins:margins`
con que contuviera la palabra «margins», y esa palabra también aparece en
quien importa `rf.margins`. Ahora, **solo** cuando el símbolo se llama igual
que su módulo y ese nombre de módulo existe en otro paquete, se exige la
mención cualificada (`control.margins` o `control import margins`). Efecto:
CI-AN-29 y CI-CT-06 pierden 6 enlaces falsos que ya existían (entre ellos
`test_f8p3_rf.py`) y no ganan como falso «indicio de oráculo» la prueba
nueva de RF. Ninguna otra fila cambia.

Recuento regenerado: 260 ENLAZADO; 124 con límite declarado; indicio de
oráculo por nombre de fichero 70 → 78 (los siete de estos ocho que no lo
tenían, más CI-DEV-39, cuya `celula_solar` ahora se contrasta con mpmath).

## 4. Comandos

Linux, Python 3.13.17; todo local, **no es CI**. ngspice no está instalado
en este entorno.

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -p no:pytestqt tests/test_rf_ci_rf16_18_19_oraculos.py -q` | **28 passed** |
| `python -m pytest -o addopts="" -p no:pytestqt tests/test_circuits_cierre_no_verificados_oraculos.py -q` | **44 passed** |
| mutaciones (§2), script local | 9/9 detectadas |
| `python tests/circuits_matriz_logica.py --write` | matriz regenerada |
| `python -m pytest -o addopts="" -p no:pytestqt tests/test_circuits_matriz_trazable.py -q` | **10 passed** |
| suite ampliada (§5) | **3681 passed, 102 skipped** |

## 5. Suite ampliada

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -n 8 tests/test_circuits*.py
tests/test_rf*.py tests/test_f8p3_rf.py tests/test_architecture.py tests/test_f8p5_satcom.py
tests/test_e04_explainable_engineering_deep.py tests/test_*security*.py`: **3681 passed,
102 skipped** (11 min 17 s). Los skipped incluyen las pruebas `external` contra ngspice,
que no está instalado aquí. No se ha corrido la suite completa del repositorio.

## 6. Lo que no se ha probado

- La **UI**: las calculadoras nuevas están en el catálogo `CALC` y no en la
  vista CI-9 (`application/ci9_lab.CALCULOS`).
  *(Cerrado después en `GATE-CIRCUITS-LAB-MATRIZ-NO-VERIFICADOS-UI.md`.)*
- **CI**: no se ha ejecutado.
- Los muestreos son sembrados y finitos; los contrastes con numpy se hacen
  en doble precisión (~1e-10).
- No hay ejercicios reales de examen de estos temas en el repositorio.
