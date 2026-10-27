# Gate: CI-9 ola 32 — osciladores de RF y de cristal (resto de CI-9.9)

Fecha: 2026-10-26 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.10 · Rama:
`claude/ci9-cierre-subolas`.

**Estado: hecha en su alcance.** Cierra lo que la ola 15 dejó declarado: «el
oscilador de RF y el de cristal sin transitorio, solo con la fórmula de `f0`».

## 1. Matriz

| Ítem del spec | Implementación | Supuestos | Segundo camino del dominio | Oráculo de las pruebas | Resultado | Hueco |
|---|---|---|---|---|---|---|
| Colpitts: `f0` y `gm·R ≥ C2/C1` | `osciladores.disena_colpitts` (ola 14) + `osciladores_rf.verifica_rf` | pequeña señal: `gm` ideal, sin `rπ`/`ro`; **C2 en la base y C1 en el colector** (convención fijada aquí) | polos de `det(G+sC)` (MnaS + Durand-Kerner) en la `gm` crítica: par sobre jω (\\|Re\\|/\\|p\\| ≤ 1e-20) y `Im p = ω0` (1e-20); transitorio F8-L trapezoidal, 400 pasos/ciclo | **sympy**: polinomio característico de las nodales escritas a mano y su solución en `jω` (la condición exacta `gm·R = C2/C1` y `ω0² = (C1+C2)/(L·C1·C2)`); **ngspice**: transitorio del modelo de pequeña señal y de un **BJT real** polarizado | `f0` a 1e-40 (sympy); transitorio 2·10⁻⁵ (el error de fase (ωh)²/12); ngspice 1e-5 (pequeña señal) y 2·10⁻⁵ en régimen con BJT real (cota de la prueba: 1 %) | el BJT real solo en ngspice; la amplitud estabilizada no se calcula |
| Hartley: `f0 = 1/[2π√((L1+L2+2M)C)]` | `disena_hartley` + `verifica_rf` | acoplamiento aditivo en T exacto (`L1+M`, `L2+M`, `−M`); **L2 en la base** | polos (MnaS); transitorio F8-L **solo con M = 0** | sympy con la matriz de inductancias (no el T); ngspice con `K` (M ≠ 0) | 1e-40; ngspice 1e-5 | **sin transitorio en el dominio con M ≠ 0**: F8-L no tiene acoplamiento ni admite L negativa (declarado en `motivo`) |
| Sentido del arranque | `verifica_rf(gm=…)` | — | signo de `Re p` con la `gm` dada | 4 factores alrededor del crítico (0,5; 0,999; 1,001; 3) | coincide | — |
| Cristal: `fs`, `fp`, `fL`, `Q` | `disena_cristal` + `verifica_rf` | Butterworth-Van Dyke | frecuencias naturales con terminales en corto (`fs`), abiertos (`fp`) y con `CL` (`fL`); `Q = \\|p\\|/(2\\|Re p\\|)` | sympy (ceros y polos de `Z(s)`); ngspice: mínimo y máximo de \\|Z\\| en alterna | 1e-40; ngspice 1e-7 | — |
| Pierce (condición del cristal) | `verifica_rf(pierce=(C1, C2, R))` | inversor `gm` con `R` de salida | `gm` crítica por bisección de `Re p` | sympy `nroots` a 50 cifras: par sobre jω en la `gm` del dominio, a izquierda y derecha con ±1e-6 | coincide; `f` a 3,8 ppm de `fL` | la frecuencia frente a `fL` es una **aproximación**, se da en ppm (cota de la fila: 100 ppm) |
| Integración | `osciladores_verificacion.verifica_oscilador` | — | usa `verifica_rf` en vez de declarar «sin transitorio» | `test_rf_y_cristal_se_verifican_por_polos_y_transitorio` | todas las filas verdaderas | el diálogo de la UI ya mostraba la verificación: ahora enseña estas filas |

## 2. Falsabilidad (mutaciones)

`test_mutacion_*`: un `f0` falseado un 0,1 % hace fallar «la frecuencia
natural coincide» y «el transitorio oscila a la frecuencia de la fórmula»; la
condición invertida (C1/C2) hace fallar «el par sobre el eje jω»; un `fs` del
cristal falseado 1 ppm hace fallar al menos una fila.

## 3. Hallazgo fuera de alcance (no tocado)

**F8-L**: con `tstop = N·h` la suma de los pasos se pasa por redondeo y el
motor intenta un último paso parcial de ~1e-26 s en el que Newton no converge
(se vio en el Hartley con M = 0). La ola lo evita con `tstop = (N − ½)·h` y
lo deja documentado en `osciladores_rf._transitorio`; el motor certificado no
se ha modificado (§21.3 d).

## 4. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_osciladores_rf.py -q` | **16 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_osciladores_rf_ngspice.py -q` (ngspice 42) | **5 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_osciladores_verificacion.py tests/test_circuits_ci9_osciladores.py -q` | **37 passed** |

## 5. Lo que no está probado

`rπ`, `ro`, las capacidades del transistor y la polarización en la condición
de arranque (el modelo es el ideal del temario); la amplitud estabilizada por
la no linealidad; el transitorio del Pierce (Q ~ 10⁵).

## 6. Cierre (olas 37 y F8-L 1.2, 2026-10-27)

Lo de §3 y §5 se cierra en `GATE-CIRCUITS-LAB-CI9-37.md` (rπ, ro, Cπ, Cμ,
polarización, amplitud estabilizada, transitorio del Pierce, Hartley con
M ≠ 0) y `GATE-F8L.md` (residuo de redondeo antes de `tstop`). Sigue sin
probarse un criterio general de «squegging».
