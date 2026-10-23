# Gate: CI-9 ola 14 — osciladores y generadores de señal (§10.10)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.9
«filtros activos y osciladores» → olas 13-15) y §10.10 (osciladores y
generadores; esta ola cubre las **fórmulas de diseño**, Barkhausen y la
forma de onda de relajación) · Código:
`src/academic_core/domain/engineering/circuits/osciladores.py` (nuevo),
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/osciladores.py` (nuevo),
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_osciladores.py` (23).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Wien**: `f0`, `β=1/3`, `Av≥3` y arranque | ✔ | `R=10 kΩ`, `C=16 nF` ⇒ `f0 = 994,718394324345848… Hz`; `Av = 3,1` con `Rf = 21 kΩ`, margen **3,3333 %**; `|T(jω0)| = 1,033333…`, fase **0°** con `control.tf` ✔ |
| **Cuadratura**: dos integradores y 90° | ✔ | `R=10 kΩ`, `C=10 nF` ⇒ `f0 = 1 591,549430918953… Hz`; `|T(jω0)| = 1`, fase **0°**; desfase de salidas **90°**; `Av=1` es marginal y se declara ✔ |
| **Desfase RC** de tres etapas cargadas | ✔ | `R=10 kΩ`, `C=10 nF` ⇒ `f0 = 649,7473343613967… Hz`; red de paso alto `H(s)=s³R³C³/[s³R³C³+6s²R²C²+5sRC+1]`; `|H(jω0)| = 1/29`, `Av_min = 29`; `|T| = 0,9999999999999999999999999997416`, fase **7,25e-27°** ✔ |
| **Colpitts**: `f0` y `gmR≥C2/C1` | ✔ | `L=10 µH`, `C1=C2=1 nF` ⇒ `f0 = 2 250 790,790392765… Hz`, `Ceq = 0,5 nF`; con `gm=10 mS`, `R=1 kΩ`: `gmR=10`, mínimo `1`, margen **9** ✔ |
| **Hartley**: `f0` con `M` y condición | ✔ | `L1=L2=100 µH`, `M=0`, `C=100 pF` ⇒ `f0 = 1 125 395,395196382… Hz`, `Leff = 200 µH`; con `gmR=10` y mínimo `1`, margen **9** ✔ |
| **Cristal**: `fs`, `fp` y separación ppm | ✔ | `Ls=1 H`, `Cs=0,01 pF`, `C0=5 pF` ⇒ `fs = 1 591 549,430918953… Hz`, `fp = 1 593 140,185369938… Hz`, separación **999,5004993758737 ppm**; con `Rs=10 Ω`, `Q = 999 999,9999999999` ✔ |
| **Schmitt astable**: `T`, β, amplitud y SR | ✔ | `R=10 kΩ`, `C=10 nF`, `R1=10 kΩ`, `R2=20 kΩ`, `Vsat=10 V` ⇒ `β=1/3`, `T = 138,62943611198906 µs`, `f0 = 7 213,475204444817 Hz`, amplitud en C **3,3333 V**; `SR_min = 288 539,008177792… V/s` ✔ |
| **Triangular-cuadrada**: `T` y amplitud | ✔ | mismo ejemplo ⇒ `T = 200 µs`, `f0 = 5 kHz`, amplitud triangular **5 V**; `SR_min = 100 000 V/s`; duty **50 %** ✔ |
| **555 astable**: `f`, `tH`, `tL`, duty | ✔ | `RA=4,7 kΩ`, `RB=10 kΩ`, `C=10 nF` ⇒ `f0 = 5 840,870610886491… Hz`, `f(1,44) = 5 829,95951417004… Hz`, `tH = 101,89263554231196 µs`, `tL = 69,31471805599453 µs`, duty **59,51417004048583 %** ✔ |
| **555 monoestable**: `T=1,1RC` | ✔ | `R=10 kΩ`, `C=10 µF` ⇒ `T = 0,11 s`, `f_máx = 9,090909… Hz` ✔ |
| **Contenido armónico aproximado** de relajación | ✔ | cuadrada: **48,34258476086791 %**; triangular: **12,11529265193047 %**, por serie de Fourier; cinco armónicos en la tabla ✔ |
| **Segundo camino** de los lazos | ✔ | Wien, cuadratura y desfase RC con `control.tf.evaluate`; módulo y fase coinciden con la fórmula (diferencias ≤ `1e-26` en los casos medidos) ✔ |
| La UI enseña sin recalcular | ✔ | `OsciladorPanel` (diseño + armónicos + verificación) y botón «Osciladores…» ✔ |

La ola **no cierra CI-9.9**: entrega las fórmulas y la condición de arranque
de los diez diseños del §10.10, pero **no** la simulación transitoria numérica,
la FFT, el histograma Monte Carlo al 5 %, la estabilización no lineal de
amplitud ni el diseño completo del transistor de RF. Esos puntos se declaran
en la sección 3 y quedan para la ola 15, junto con los filtros que faltan.

## 2. Los oráculos (a mano)

### 2.1 Wien

Con `R1=R2=R`, `C1=C2=C`:

`β(s) = sRC/(s²R²C²+3sRC+1)`, `β(jω0)=1/3`, `f0=1/(2πRC)`,
`Av=1+Rf/Rg`.

Para `R=10 kΩ`, `C=16 nF`, `Rg=10 kΩ`:

| Magnitud | Fórmula | Medido |
|---|---|---:|
| `f0` | `1/(2πRC)` | **994,718394324345848… Hz** |
| `β(jω0)` | `1/3` | **0,3333333333333333…** |
| `Rf mínimo` | `2Rg` | **20 000 Ω** |
| `Rf` por defecto | `2,1Rg` | **21 000 Ω** |
| `Av` | `1+Rf/Rg` | **3,1** |
| margen | `Av/3−1` | **0,0333333333333333…** (3,3333 %) |
| `T(jω0)` | `Av·β(jω0)` | **1,0333333333333333…**, fase **0°** |

`Rf=20 kΩ` deja `Av=3` y margen 0: la verificación marca que **no supera**
`2Rg`; el diseño se devuelve, pero no se presenta como arranque garantizado.
El valor por defecto `2,1Rg` da un 5 % de exceso en `Rf` (3,33 % en `Av`); la
estabilización de amplitud sigue siendo no lineal y no se simula.

### 2.2 Cuadratura y desfase RC

La cuadratura ideal usa dos integradores inversores y un inversor:
`T(s) = −Av/(s²R²C²)`; en `s=jω`, `T=Av/(ω²R²C²)`. En
`f0=1/(2πRC)` vale `Av`; con `Av=1` el lazo es marginal. Las dos salidas
están a 90° por construcción.

La red de desfase RC del temario es la **escalera cargada de paso alto** (C en
serie, R a tierra, sin aisladores):

`H(s) = s³R³C³/[s³R³C³+6s²R²C²+5sRC+1]`.

En `x=jωRC=j/√6`, el denominador vale `j·29/(6√6)` y el numerador
`−j/(6√6)`, así que `H(jω0)=−1/29` (fase −180°). El amplificador inversor
aporta 180° y `Av=29`; el lazo `T=−Av·H` vale `+1`.

| Magnitud | Fórmula | Medido |
|---|---|---:|
| `f0` | `1/(2πRC√6)` | **649,7473343613967… Hz** |
| `|H(jω0)|` | `1/29` | **0,034482758620689655…** |
| `Av mínimo` | `29` | **29** |
| `|T(jω0)|` | `Av/29` | **0,9999999999999999999999999997416** |
| fase | 0° | **7,25e-27°** |

No se usan tres secciones aisladas: darían `1/(2πRC√3)` y otra atenuación, y
no serían la red del temario.

### 2.3 Colpitts, Hartley y cristal

| Oscilador | Fórmula | Ejemplo | Medido |
|---|---|---|---:|
| Colpitts | `f0=1/[2π√(L·C1C2/(C1+C2))]` | `L=10 µH`, `C1=C2=1 nF` | **2 250 790,790392765… Hz** |
| Colpitts | `gmR≥C2/C1` | `gm=10 mS`, `R=1 kΩ` | `gmR=10`, mínimo `1`, margen **9** |
| Hartley | `f0=1/[2π√((L1+L2+2M)C)]` | `L1=L2=100 µH`, `M=0`, `C=100 pF` | **1 125 395,395196382… Hz** |
| Hartley | `gmR≥(L1+M)/(L2+M)` | `gmR=10`, mínimo `1` | margen **9** |
| Cristal | `fs=1/(2π√(LsCs))` | `Ls=1 H`, `Cs=0,01 pF` | **1 591 549,430918953… Hz** |
| Cristal | `fp=fs√(1+Cs/C0)` | `C0=5 pF` | **1 593 140,185369938… Hz** |
| Cristal | `(fp/fs−1)·10⁶` | — | **999,5004993758737 ppm** |

La condición de Hartley con `M` es la **analogía declarada** de Colpitts con
las inductancias efectivas; no se ha derivado de un MNA del transistor. En el
cristal, `Q=ωsLs/Rs` con `Rs=10 Ω` da **999 999,9999999999**; `fL` con
`CL=10 pF` queda entre `fs` y `fp`. La separación en ppm **no** es la
tolerancia de fabricación.

### 2.4 Schmitt y triangular-cuadrada

Con `β=R1/(R1+R2)`:

`T = 2RC·ln[(1+β)/(1−β)] = 2RC·ln(1+2R1/R2)`.

Para `R=10 kΩ`, `C=10 nF`, `R1=10 kΩ`, `R2=20 kΩ`:

| Magnitud | Fórmula | Medido |
|---|---|---:|
| `β` | `R1/(R1+R2)` | **0,3333333333333333…** |
| `T` | `2RC·ln2` | **138,62943611198906 µs** |
| `f0` | `1/T` | **7 213,475204444817 Hz** |
| amplitud en C | `β·Vsat` | **3,333333333333333 V** |
| `SR_min` | `4·Vsat/T` | **288 539,008177792… V/s** |
| THD cuadrada | `√(π²/8−1)` | **48,34258476086791 %** |

El generador triangular-cuadrada usa `A=Vsat·R1/R2` y
`T=4RC·R1/R2`. Con el mismo ejemplo y `Vsat=10 V`: `A=5 V`, `T=200 µs`,
`f0=5 kHz`, `SR_min=4A/T=100 000 V/s`, THD triangular
`√(π⁴/96−1)=12,11529265193047 %`.

El `SR` solo se comprueba si se da; si se da sin `Vsat`, el dominio rechaza la
petición porque no puede calcular el mínimo. El `SR` del Schmitt se exige
`4·Vsat/T` para que el borde de la cuadrada quepa en `T/2`; es una condición
declarada, no una simulación del AO.

### 2.5 555

Con `tH=ln2·(RA+RB)C` y `tL=ln2·RB·C`:

`T=tH+tL`, `f0=1/T`, `duty=(RA+RB)/(RA+2RB)`, `f(1,44)=1,44/[(RA+2RB)C]`.

Para `RA=4,7 kΩ`, `RB=10 kΩ`, `C=10 nF`:

| Magnitud | Medido |
|---|---:|
| `f0` | **5 840,870610886491… Hz** |
| `f(1,44)` | **5 829,95951417004… Hz** |
| `tH` | **101,89263554231196 µs** |
| `tL` | **69,31471805599453 µs** |
| `T` | **171,2073535983065 µs** |
| duty | **59,51417004048583 %** |

La fórmula `1,44` es una aproximación de `ln2`; el dominio usa `ln2` para
`tH` y `tL` y muestra `f(1,44)` aparte. El monoestable es `T=1,1RC`; con
`R=10 kΩ` y `C=10 µF` da **0,11 s**.

### 2.6 Contenido armónico

Para la cuadrada ideal, la fundamental relativa es 1 y los armónicos impares
valen `1/n`; la THD es `√(π²/8−1)=48,34258476086791 %`. Para la triangular,
los armónicos impares valen `1/n²`; la THD es
`√(π⁴/96−1)=12,11529265193047 %`. La tabla muestra los cinco primeros
armónicos impares. **No es una FFT**: es la serie de Fourier de la forma de
onda ideal, y así se declara.

## 3. Qué se declara (hipótesis y límites)

- **Sin transitorio numérico ni FFT.** No se simula la EDO de arranque, no se
  calculan cruces por cero de una onda temporal y no se mide la frecuencia por
  FFT. La frecuencia sale de la fórmula y, en los lazos lineales, del módulo y
  la fase de `T(jω0)` con `control.tf`. La THD de relajación es analítica.
- **Sin Monte Carlo ni histograma del 5 %.** No se sortean tolerancias de
  componentes ni se estima la dispersión de `f0`; queda para la ola 15.
- **Amplitud no estabilizada.** Wien, cuadratura y desfase RC son lineales:
  se comprueba el arranque (`Av≥Av_min`) pero no se modela la lámpara, los
  diodos, el JFET o el limitador que fija la amplitud. Por eso no se da un THD
  de sinusoidal.
- **Op-amp, comparador y 555 ideales.** No se modelan slew-rate salvo la
  comprobación declarada, ni tiempos de conmutación, retardo, corrientes de
  fuga, saturación asimétrica, CMRR o impedancia de salida.
- **Colpitts, Hartley y cristal son de pequeña señal.** `gmR≥C2/C1` y su
  análoga de Hartley son condiciones aproximadas; no hay polarización,
  parásitos, MNA ni diseño del transistor Pierce/Colpitts. La estabilidad en
  ppm del cristal es la separación serie-paralelo, no una tolerancia de
  fabricación.
- **555**: umbrales 1/3 y 2/3 de `Vcc`, descarga ideal y conmutación
  instantánea. No se implementa la variante con diodo para duty < 50 % ni el
  monoestable con AO.
- **Sin VCO, sin temporizadores con AO** (salvo el Schmitt astable), sin
  series E, sin tolerancias y sin sensibilidad.
- **La UI no recalcula**: muestra `filas`, `armonicos`, `verificacion` y
  `convencion` del dominio.

## 4. Guardas

- `R`, `C`, `L`, `C1`, `C2`, `Rg`, `Rf`, `Ls`, `Cs`, `C0`, `RA`, `RB`,
  `Vsat`, `SR`, `gm` y `CL` tienen que ser positivos; `M` puede ser cero.
- `β=R1/(R1+R2)` tiene que quedar entre 0 y 1; con resistencias positivas se
  cumple, pero se comprueba.
- `gm` y `R` se dan juntos o no se comprueba `gmR`; dar solo uno es
  `EntradaInvalida`.
- `SR` exige `Vsat` para poder calcular el mínimo; si falta, es
  `EntradaInvalida`.
- Tipo desconocido → `EntradaInvalida` en el dominio y `INVALID_INPUT` en el
  servicio, con el motivo; nunca un número inventado.

## 5. Pruebas

`tests/test_circuits_ci9_osciladores.py`: **23/23** ✔ — tipos (1) ✔,
sinusoidales (5) ✔, RF y cristal (4) ✔, relajación y 555 (6) ✔, entradas y
servicio (4) ✔, panel y botón (3) ✔.

Circuitos: **1449/1449** ✔ (`tests/test_circuits*.py`, medido) · Control:
**483/483** ✔ (`tests/test_f8p1*.py`, medido).

Los 23 tests incluyen: Wien del ejemplo y `Rf=2Rg` sin margen; cuadratura;
desfase RC cargado y `Av` insuficiente; Colpitts con y sin `gm`; Hartley con
`M`; cristal con `Q` y `fL`; Schmitt con `SR` alto/bajo; triangular con
`SR` alto/bajo; 555 astable y monoestable; entradas inválidas; servicio con
unidades y `V/us`; tipo desconocido; panel con armónicos y motivo; botón del
panel de ingeniería.
