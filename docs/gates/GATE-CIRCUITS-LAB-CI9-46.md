# Gate: CI-9 — causa del 0,2 % de amplitud y la ionización del Ge p

Fecha: 2026-10-27 · Rama: `claude/ci9-vista-no-verificados`. Revisa dos
pendientes: §2 del CI9-44 (por qué la amplitud del primer armónico del
dominio sale un 0,2 % baja) y §5 del CI9-45 (ionización incompleta del Ge).

| Pendiente | Estado |
|---|---|
| Amplitud del primer armónico ~0,2 % baja frente a ngspice | **Causa aislada y fijada como prueba** (efecto Groszkowski); no se corrige (§1) |
| Ionización incompleta del Ge p en µp(N, T) | **No se modela; ahora falla cerrado** por debajo de 150 K si no se da la concentración ionizada (§2) |
| UI con T | **Hecha**: cálculo «movilidad» en la vista CI-9 (§2 bis) |
| Resistencia de la barra con T | **Pendiente**: falta µn(T) del Ge (la fuente se contradice para electrones) |

Entorno: Linux, Python 3.13, ngspice 42. Todo local, **no es CI**.

## 1. Amplitud del primer armónico: efecto Groszkowski

Punto de prueba: el Colpitts del squegging (L = 10 µH, C1 = 1 nF, C2 = 4 nF,
R = RB = 1 kΩ), fuente de corriente, CE = 0,3 µF. Se descartan tres
hipótesis y se confirma una:

| Hipótesis | Prueba | Resultado |
|---|---|---|
| Los armónicos de vbe cambian la G **en fase** | G en fase de la exponencial con la vbe real frente a la de coseno puro (misma V1) | difieren 0,009 %: **descartada** |
| CB en serie con L (el tanque del dominio no la tiene) | ngspice con CB = 1 y 10 µF | f pasa a coincidir con el dominio (0,04 %), pero G en fase sigue 0,14 % baja: **no es la causa** |
| Emisor no a masa ideal (1/(ωCE) ≈ 0,3 Ω) | gm crítica de la red lineal con y sin CE (MNA propio en mpmath) | CE añade +0,014 %: **despreciable** |
| **Componente en cuadratura de la fundamental** | parte imaginaria de ic₁/vbe₁ en ngspice; red lineal resuelta con esa G compleja | **confirmada** |

Medido en ngspice (CB = 10 µF):

| I | G en fase / gm_crít del dominio | B/G (cuadratura) | x ngspice / dominio |
|---|---|---|---|
| 0,30 mA | −0,142 % | 1,37 % | +0,17 % |
| 0,55 mA | −0,231 % | 2,15 % | +0,23 % |

Con G compleja = G_fase + j·B medida, la red lineal (escrita sin el dominio)
reproduce la frecuencia de ngspice a 10⁻⁶ y pide un factor de escala
k = 1 a 3·10⁻⁸. La B sale entera de la exponencial con la vbe real (igual a
la medida a 6·10⁻⁶); con solo la fundamental de vbe, B ≈ 0.

**Mecanismo.** Los armónicos de vbe (h2 ≈ 1 %) dan a la fundamental de ic
una componente en cuadratura. Esa componente baja la frecuencia (efecto
Groszkowski), y fuera del cruce lineal la red pide menos G en fase: la
amplitud sube. La función descriptiva del dominio supone vbe sinusoidal y
no la ve. Esto explica el ~85 % del desfase del pliegue con RE = 400 Ω del
CI9-44; el resto es la rectificación con armónicos.

**Corrección posible, no hecha:** un balance armónico de primer orden
(fases de los armónicos desde la red, G compleja, resolver x y ω juntos).
Arrastraría al modelo del squegging (σ', g(x)) y a sus contrastes; se deja
propuesta.

Prueba: `test_causa_del_desfase_de_amplitud_groszkowski` (`external`):

- −3 % < B/G < −1 % (signo de fasores e^{jωt});
- la B de la exponencial con la vbe real igual a la medida a 10⁻³;
- la red con G compleja: k − 1 y la frecuencia a < 10⁻⁵;
- la gm crítica de la red sin cuadratura igual a la del dominio a 3·10⁻⁴;
- ngspice opera con un 0,1–0,3 % menos de G en fase.

## 2. Ionización del Ge p en µp(N, T)

En el modelo de Klaassen, N_sc es la concentración de impurezas
**ionizadas**. La tesis de Bradley da un modelo de congelación (ecs. 3.21 y
3.26), pero no se puede implementar sin inventar parte:

- no da E_A,0 del Ga ni g_A;
- las unidades de la ec. 3.26 son ambiguas: con N en cm⁻³ y meV, E_A se
  anula hacia 2·10¹⁶, y el texto dice «por encima de 10¹⁷»;
- los datos experimentales (ref. [154]) solo están en figura.

Su fig. 3.1(b), digitalizada (fracción ionizada respecto a la meseta de
190 K):

| N_A | 30 K | 50 K | 100 K | 150 K |
|---|---|---|---|---|
| 2,4·10¹⁶ | 0,33 | 0,58 | 0,88 | 0,97 |
| 9,0·10¹⁵ | 0,27 | 0,58 | 0,92 | 0,985 |
| 1,4·10¹⁵ | 0,36 | 0,80 | 0,985 | 1,00 |
| 7,5·10¹⁴ | 0,33 | 0,81 | 0,985 | 0,99 |

La frase del capítulo 2 («congelación por debajo de 20 K en germanio») es
para resistividad de muestras n; para huecos la figura 3.1(b) la
contradice.

**Cambio.** `movilidad(..., temperatura=T, ionizada=)`: por debajo de
`GE_P_T_IONIZACION = 150 K`, con N > 0, exige `ionizada=True` (la N pasada
es N_A⁻) y si no falla cerrado. De 150 K para arriba el error de tomar la
total es ≤ 3 % en la fracción ionizada hasta 2,4·10¹⁶ (y menos en µ, que va
con N^−0,55 solo en µ_A). Medido: con la total en vez de la ionizada a
100 K y 2,4·10¹⁶, µ sale un 4,6 % baja.

Prueba: `test_por_debajo_de_150_k_exige_la_concentracion_ionizada`.

## 2 bis. La movilidad en la vista CI-9

`application/ci9_lab.CALCULOS["movilidad"]`: material, portador, N
ionizada, T (vacío = 300 K) e «ionizada». Comprobación que enseña: para Ge p,
la forma de Philips de Bradley evaluada a 300 K frente a la Caughey–Thomas de
la tabla (otro código; 1e-40). Para el resto solo hay ley de 300 K y la
comprobación sale «no» (falla cerrada: nada contrastado). Avisa de la
dispersión declarada en T. Prueba: `test_la_vista_ci9_de_la_movilidad`, y
la prueba de UI parametrizada resuelve el cálculo con sus valores por
defecto.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_movilidad_ge_temperatura.py tests/test_circuits_ci9_ola38_semiconductores.py` | **122 passed** |
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_cierre_squegging_ngspice.py -k groszkowski` | **1 passed** (27 s) |
| `python -m pytest -o addopts="" -q tests/test_circuits_ci9_movilidad_ge_temperatura.py tests/test_circuits_ci9_lab_ui.py tests/test_circuits_ci9_lab_no_verificados_oraculos.py` | **142 passed** |
| `python tests/circuits_matriz_logica.py --write` y `tests/test_circuits_matriz_trazable.py` | matriz regenerada (CI-DEV-04, CI-AN-41); **10 passed** |

Exploración (scripts locales, no en el repositorio): ngspice con CB = 1 y
10 µF; con el emisor a tensión fija (no arranca: sin fuente de corriente la
amplitud no se estabiliza, descartado como experimento); MNA en mpmath.

## 4. Lo que no se ha probado

- La corrección por balance armónico (§1).
- Un modelo de ionización incompleta del Ge (falta la fuente completa).
- `calc_resistencia_barra` con temperatura (falta µn(T) del Ge).
- La UI del cálculo «movilidad» con una persona (solo `pytest-qt` sin pantalla).
- CI (no hay PR).
