# Gate: CI-9 — familia con el protocolo limpio (nº 1, 5–8), error de órbita vs K, cotas rigurosas GP con K = 4 y 6

Fecha: 2026-10-31 · Rama: `claude/ci9-54-shooting-log0`. Sigue a CI9-55. Linux, Python 3.13, scipy 1.18,
ngspice 42 (y 47 compilada aparte solo para §6). **Todo local, no es CI.** Son medidas con scripts (no
pruebas del repositorio): `tests/circuits_familia_limpio.py`, `tests/circuits_orbita_truncacion.py`.

| Pendiente (CI9-55 §2, §4) | Estado |
|---|---|
| Nº 5 de la familia | **Medido** (§1). Fallaba por asentamiento corto y Newton sin amortiguar |
| Nº 6, 7, 8 (Pierce con cristal) | **Medidos** (§1), con un oráculo nuevo del Pierce (`circuits_shooting.pierce_em`) |
| Nº 0, 2, 4 | **Sin medida** (CI9-53 §4: ngspice aborta o el modo es real y rápido) |
| Causa del desacuerdo con ngspice | **Explicada en el nº 1 y el nº 5; no en el nº 7; no probada en el nº 6 y el nº 8** (§1) |
| Cota de la truncación y de la órbita | **No hay cota.** Evidencia de un caso (§2) |
| Cotas rigurosas GP con K ≥ 4 | **K = 4 validada; K = 6 encierro válido, validación independiente NO obtenida (el proceso murió con un reinicio del contenedor); K = 12 no ejecutado** (§3) |
| Hartley con GP / Pierce con GP | **Sin cambios respecto a CI9-55 §3** (§4) |
| Efectos GP restantes (TR, Early, alta inyección, XTF, PTF, XCJC < 1, sustrato) | **No hecho** (§5) |
| CI de GitHub | **No ejecutado.** El CI de `main` falla en 2 s sin logs (ver el informe de la sesión) |

## 1. Familia con el protocolo limpio

Procedimiento (el de CI9-54 aplicado a cada circuito): umbral por shooting (secante sobre Re λ de la
monodromía, DOP853/LSODA) con las constantes CODATA del dominio y con las de ngspice; ngspice con `uic` sobre
la órbita exacta del shooting, perturbación 2·10⁻³ en el modo lento, 20 000 ciclos, 100 ppc, σ de la
envolvente en CE·(0,99; 1; 1,01) del umbral del shooting con las constantes de ngspice.

Umbral del dominio frente al shooting (CODATA):

| Nº | Tipo | Armónicos del dominio | Dominio / shooting − 1 |
|---|---|---|---|
| 1 | Colpitts | 6 | +2,5·10⁻⁵ |
| 5 | Colpitts | 10 | **+3,9·10⁻⁸** |
| 6 | Pierce con cristal | 6 | −1,3·10⁻⁵ |
| 7 | Pierce con cristal | 6 | −1,4·10⁻⁵ |
| 8 | Pierce con cristal | 10 | −2,3·10⁻⁶ |

σ (1/s) en CE·1,0 del umbral del shooting (shooting: 0) con ngspice a 100 / 200 / 400 ppc, y lo que
supone en CE con la pendiente de σ del shooting (σ(0,99) y σ(1,01)):

| Nº | 100 ppc | 200 ppc | 400 ppc | Pendiente (1/s por unidad relativa de CE) | Umbral de ngspice frente al shooting |
|---|---|---|---|---|---|
| 1 | −3,59 | +1,15 | +0,21 | 1,39·10⁴ | 100 ppc: +2,6·10⁻⁴ · 400 ppc: −1,5·10⁻⁵ |
| 5 | +4,31 | −0,82 | +0,30 | 2,66·10⁴ | 100 ppc: −1,6·10⁻⁴ · 400 ppc: −1,1·10⁻⁵ |
| 6 | −1,34 | no medido | no medido | 1,93·10⁴ | 100 ppc: +6,9·10⁻⁵ |
| 7 | −2,31 | −2,45 | **−1,37** | 1,71·10⁴ | 100 ppc: +1,4·10⁻⁴ · 400 ppc: **+8,0·10⁻⁵** |
| 8 | −1,29 | no medido | no medido | 2,72·10⁴ | 100 ppc: +4,7·10⁻⁵ |

El umbral del dominio frente al de ngspice, a 100 ppc, es ≈ (dominio/shooting − 1) − (ngspice/shooting − 1):
nº 1 −2,3·10⁻⁴, nº 5 +1,6·10⁻⁴, nº 6 −8·10⁻⁵, nº 7 −1,5·10⁻⁴, nº 8 −5·10⁻⁵. El protocolo de rampa de CI9-53
dio, en esos cinco, desacuerdos de hasta 2,4·10⁻⁴ (el registro solo conserva «≤ 0,024 %»): con el protocolo
limpio a 100 ppc **solo el nº 1 llega a esa magnitud** y el nº 5 tiene el signo contrario. No se reproduce de
forma uniforme.

**Lo probado.** (a) El umbral del dominio coincide con el del shooting, un método sin truncación y sin código
común, a ≤ 1,4·10⁻⁵ en los cinco circuitos. (b) En los nº 1 y 5 el desacuerdo con ngspice a 100 ppc desaparece
al afinar el paso hasta 400 ppc (queda en +0,21 y +0,30 1/s, dentro de la resolución del ajuste ≈ 0,5 1/s): se
debe en lo esencial al paso de ngspice, no al dominio.

**Lo no probado.** En el nº 7 el residuo de σ no baja de forma clara con el paso (−2,31 → −2,45 → −1,37 1/s:
no monótono, y −1,37 es ≈ 2,7 veces la resolución): **su desacuerdo con ngspice no está explicado** y no se
descarta una diferencia real de modelo (p. ej. la VAF del `.model`, que el oráculo omite) ni que 400 ppc siga
sin converger. Los nº 6 y 8 no se midieron con paso más fino. No se midió el umbral con ngspice a 400 ppc, solo
σ en un punto. La extrapolación de Richardson no se usa: con 0,5 1/s de resolución no es concluyente.

**Defecto del oráculo corregido.** El Newton del shooting (`circuits_shooting.orbita`) desbordaba `exp` en el
nº 5 (órbita de gran amplitud). Se añadió `amortigua=True` (opcional; por defecto el comportamiento anterior,
`test_circuits_ci9_54_shooting`: 9 passed), un periodo inicial estimado de los cruces del transitorio y un
asentamiento de 12 000 periodos para los nº 5–8 (a CE = 0,9·umbral la envolvente aún deriva a 2 000 periodos).

## 2. Error de la órbita y de la truncación (evidencia en un caso, **no es una cota**)

Colpitts A de CI9-54 en régimen (CE = 0,2 µF, estable), balance GP del dominio con K armónicos frente al
shooting GP (Radau 10⁻¹¹, CODATA, 24 armónicos de la forma de onda de v_b − v_e exterior), cada serie alineada
por la fase de su propia fundamental (el dominio no fija la fase 0 en la tensión exterior; una primera lectura
con la fase del shooting daba un L∞ constante ≈ 1,25·10⁻² que era mi artefacto):

| K | Comprobación de truncación del motor | f dom/sh − 1 | V₁ dom/sh − 1 | máx\|ΔV_n\|, n = 1…4 (V) | L∞ AC / V₁ |
|---|---|---|---|---|---|
| 3 | falla cerrado | +5,8·10⁻⁴ | +1,3·10⁻³ | 5,8·10⁻⁴ · 1,5·10⁻⁴ · 4,7·10⁻⁵ | 3,2·10⁻³ |
| 4 | falla cerrado | +2,7·10⁻⁴ | +1,3·10⁻³ | 5,7·10⁻⁴ · 7,7·10⁻⁵ · 2,5·10⁻⁵ · 1,5·10⁻⁵ | 2,5·10⁻³ |
| 6 | falla cerrado | −8,1·10⁻⁶ | +5,6·10⁻⁴ | 2,6·10⁻⁴ · 1,1·10⁻⁵ · 4,7·10⁻⁶ · 3,2·10⁻⁶ | 9,5·10⁻⁴ |
| 8 | pasa | −1,7·10⁻⁵ | +3,4·10⁻⁵ | 1,5·10⁻⁵ · 4,7·10⁻⁶ · 1,6·10⁻⁶ · 1,0·10⁻⁶ | 1,7·10⁻⁴ |
| 12 | pasa | +8,4·10⁻⁷ | −2,6·10⁻⁶ | 1,2·10⁻⁶ · 2,6·10⁻⁷ · 9,5·10⁻⁸ · 6,1·10⁻⁸ | 3,5·10⁻⁵ |

El error de la órbita baja con K y la comprobación de truncación del propio motor (4 armónicos más mueven x y f
< 10⁻⁴) coincide con el error real **en este caso**: falla donde el error de V₁ supera 10⁻⁴ y pasa donde baja
de él. Solo hay un circuito y un régimen; el error de f no es monótono (−8,1·10⁻⁶ en K = 6, −1,7·10⁻⁵ en K = 8).
El shooting es el único patrón (no se contrastó aquí con ngspice, hecho en CI9-54 §2). **No hay cota** de la
truncación ni de la órbita: es un error medido contra otro método numérico.

## 3. Cotas rigurosas del motor GP con K ≥ 4 (matriz de Hill **guardada**)

Mismo caso y criterio que CI9-54 §3 (Colpitts del squegging con el GP de CI9-53 §3):

| K | Grado exacto | Discos de un cero | Radio máx. | Raíces del motor en discos | Ceros exactos (mpmath, 150 cifras) en discos | Tiempo (encierro / mpmath) |
|---|---|---|---|---|---|---|
| 2, 3 | 30, 42 | todos | ≤ 1,1·10⁻¹² ω | sí | sí (CI9-54 §3) | 48 s / 285 s |
| 4 | **54** = 9·6 | **54 de 54** | 1,1·10⁻¹² ω (1,3·10⁻⁵ 1/s) | **sí** | **sí** | 1 224 s / 1 474 s |
| 6 | 78 = 13·6 | encierro **válido** | (ver nota) | (ver nota) | (ver nota) | 9 912 s / en curso |

Con K = 4 hay 8 ceros con Re > 0, **todos con |Im λ| ≈ k·ω** (k = 1, 2, 3, ≈ 5,06; Re de 1,2·10³ a 2,5·10⁶ 1/s),
es decir, **ninguno en la banda central |Im λ| ≤ ω/2**: son copias desplazadas por la truncación, no exponentes
de Floquet (el criterio es el de CI9-54 §3). El signo exacto del modo de fase en K = 4 no se guardó. K = 12 **no
se ejecutó**: por escalado (grado 150, exacto en fracciones) se estima en muchas horas (estimación, no medida).
Sigue sin cubrir la truncación, la órbita, el redondeo al guardar ni la relación con los exponentes sin truncar.

> Nota K = 6: el encierro salió válido (grado 78, 9 912 s), pero la validación independiente (ceros de `mpmath`
> a 150 cifras en los discos, raíces del motor en los discos, radios) **no se obtuvo**: el contenedor se reinició
> (uptime de 2 min al comprobarlo) y mató el proceso sin escribir `cotas_6.json`. Sin ella, K = 6 solo vale como
> «el encierro se calculó y su verificación interna dio válido», no como cotas validadas.

## 4. Hartley y Pierce con GP

Sin cambios respecto a CI9-55 §3: el dominio da 8,66454 nF con 12 armónicos para el Hartley GP, **sin contraste**
porque ngspice aborta con el `.model` GP completo en ese Hartley. El Pierce con GP **no se intentó**.

## 5. Efectos GP restantes (TR, Early, alta inyección, XTF, PTF, XCJC < 1, sustrato)

**No hecho.** Cada efecto exige (1) derivarlo en el núcleo de balance armónico en aritmética exacta
(`osciladores_rf_gp`, ≈ 1 000 líneas), (2) escribirlo en el oráculo independiente (`circuits_shooting`), (3)
contrastarlo con ngspice, y (4) ampliar `ModeloGP` y las filas de verificación. Hacer solo parte dejaría un modelo
que acepta parámetros que no verifica. Hoy `ModeloGP` no tiene campos para ellos, de modo que no se ignoran en
silencio: no se pueden especificar.

## 6. `external`: recuento completo y atribuible (marcador `external`, 159 pruebas, ngspice 42)

| Tanda | Pasadas | Falladas | Omitidas |
|---|---|---|---|
| ficheros posteriores a `cierre_grado32` incluido (112) | 107 | 3 | 2 |
| `ci9_53_ngspice`, `ci9_54_ngspice` (16) | 16 | 0 | 0 |
| anteriores restantes (31: `ci9_10_ngspice`, `ci9_1_ngspice`, `ci9_6_ngspice`, `ci9_balance_armonico`) | 31 | 0 | 0 |
| **Total (159)** | **154** | **3** | **2** |

Las 3 fallos son las pruebas de F7 que fijan `ngspice 47` (`NGSPICE_VERSION = "47"`) y aquí hay la 42: con la 47
compilada aparte (`PATH`) esas tres pasan (9 passed, 1 omitida). Omitidas: `tasklist` (solo Windows) y el arranque
en vivo de Stirling (pide Java y Docker, se ejecuta a mano). Los resultados de CI9 se midieron con la 42; no se
repitieron con la 47.

## 7. Lo que sigue sin establecerse

* La causa del desacuerdo con ngspice en el nº 7 (y la comprobación del paso en los nº 6 y 8).
* Cualquier cota (no medida) de la truncación y de la órbita; el caso de §2 es único.
* Cotas rigurosas GP para K = 6 (validación), K = 12.
* Pierce con GP; Hartley con GP frente a ngspice; efectos GP restantes; nº 0, 2, 4 de la familia.
* CI de GitHub.

## 8. Comandos

Prefijo: `PYTHONPATH=src`.

| Comando | Resultado |
|---|---|
| `python tests/circuits_familia_limpio.py umbral <1,5,6,7,8>` | §1, umbral por shooting |
| `python tests/circuits_familia_limpio.py sigma <1,5,6,7,8>` | §1, σ de ngspice (≈ 30–60 min por circuito) |
| `python tests/circuits_familia_limpio.py ppc <1,5,7>` | §1, 100/200/400 ppc (horas) |
| `python tests/circuits_orbita_truncacion.py 3 4 6 8 12` | §2 (reproducido K = 8 y 12 desde el repositorio) |
| `pytest -m external <ficheros>` | §6 |
