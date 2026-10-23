# Gate: CI-9 ola 13 — filtros activos paso bajo (§10.11)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.9
«filtros activos y osciladores» → olas 13-15) y §10.11 (filtros activos;
esta ola cubre el **paso bajo** y deja el resto declarado) · Código:
`src/academic_core/domain/engineering/circuits/filtros.py` (nuevo),
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/filtros.py` (nuevo),
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_filtros.py` (15).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| **Butterworth**: orden mínimo y polos | ✔ | `Ap = 1 dB`, `As = 40 dB`, `fs/fp = 2` ⇒ `n = 8`; `Ap` real `0,99999999999999999999999999999999999999999999999950 dB`; `As` real **42,296801989908895… dB** ✔ |
| **Chebyshev I**: orden mínimo, rizado y polos | ✔ | mismo ejemplo ⇒ `n = 5`; `Ap` real **1 dB**; `As` real **45,306046159825741… dB** ✔ |
| **Bessel-Thomson**: polos y `fp` a −3,01 dB | ✔ | `n` explícito (no hay fórmula cerrada de orden); `n = 4` ⇒ `Ap` real **3,010299956639811… dB** y `As` real **13,405394972580691… dB** ✔ |
| **Secciones**: polo real + biquads, ordenadas por `Q` | ✔ | Chebyshev `n = 5`: RC + dos Sallen-Key; `Q = 1,398792…` y `5,556441…` ✔ |
| **Sallen-Key** de ganancia unidad y `R1 = R2` | ✔ | ejemplo `f0 = 1023 Hz`, `Q = 0,707106781186547…`: `R1 = R2 = 10 000,8477312395 Ω`, `C1 = 22 nF`, `C2 = 11 nF`; `f0` y `Q` recuperados del denominador ✔ |
| **MFB** de ganancia −1 para `Q > 10` | ✔ | Chebyshev `n = 8`: última sección `Q = 14,240451023713722…`, MFB con `C1/C2 = 1 825,1140082291…` y `R1 = R2 = R3 = 373,6381367702 Ω` ✔ |
| **Bode, retardo de grupo y escalón** | ✔ | 25 puntos de Bode; retardo no negativo; Butterworth `n = 2` a 1 kHz: sobreimpulso **4,3111126979 %**, subida **346,124765662 µs**, asentamiento **994,718394324 µs** ✔ |
| **GBW**: regla `20·f0·Q` y desplazamiento estimado | ✔ | con `GBW = 10 MHz`: margen **707,106781…** y desplazamiento `≈f0Q/GBW = 7,0710678e-5`; con `10 kHz` la comprobación falla ✔ |
| Segundo camino con el motor `control` | ✔ | `TransferFunctionTF.evaluate`, `durand_kerner_roots` y `step_response`; error de raíces ≤ `1e-48 rad/s` y de magnitud ≤ `1e-46 dB` en los casos medidos ✔ |
| La UI enseña sin recalcular | ✔ | `FiltroPanel` (diseño + Bode + verificación) y botón «Filtros…» ✔ |

La ola **no cierra CI-9.9**: cierra la síntesis y realización del **filtro paso
bajo**. Los osciladores de §10.10, Chebyshev II, elíptico, las otras
respuestas (paso alto, banda, rechazo, todo), el biquad de estado, OTA/GIC/SC,
las series E, la sensibilidad a tolerancias y el MNA quedan pendientes y se
declaran en la sección 3.

## 2. Los oráculos (a mano)

### 2.1 Orden y atenuaciones

Especificaciones: `fp = 1 kHz`, `fs = 2 kHz`, `Ap = 1 dB`, `As = 40 dB`.

| Aproximación | Fórmula de orden | `n` | `Ap` real | `As` real |
|---|---|---:|---:|---:|
| Butterworth | `log10[(10^(As/10)−1)/(10^(Ap/10)−1)] / [2·log10(fs/fp)]` | **8** | **0,99999999999999999999999999999999999999999999999950 dB** | **42,296801989908895… dB** |
| Chebyshev I | `acosh(√[(10^(As/10)−1)/(10^(Ap/10)−1)]) / acosh(fs/fp)` | **5** | **0,99999999999999999999999999999999999999999999999822 dB** | **45,306046159825741… dB** |
| Bessel | no hay fórmula cerrada; `n` se pide | **4** (dado) | **3,010299956639811… dB** | **13,405394972580691… dB** |

Butterworth escala los polos por
`ωc = ωp/(10^(Ap/10)−1)^(1/(2n))`, no por `ωp`; así `Ap` cae exactamente en
`fp` y el orden del temario sigue dando 8. Chebyshev I escala por `ωp` y usa
`ε = √(10^(Ap/10)−1)`. Bessel se escala por bisección hasta que `|H|` vale
`1/√2` en `fp`; **no usa `Ap`** y, con `n = 4`, no alcanza `As = 40 dB` a
`2·fp`: la verificación lo dice y no se disimula. Tampoco se promete que subir
`n` lo arregle: en esta normalización, `n = 8` da `13,6757… dB` y `n = 12` da
`12,8331… dB`; Bessel optimiza el retardo, no el rechazo a `2·fp`. El límite
se declara y no se fuerza un resultado que la aproximación no da.

Chebyshev de orden par normaliza el **máximo** de la banda de paso a 1; en
`n = 8` eso deja `H(0) = 1/√(1+ε²) = 0,8912509381337455…` y un atenuador de
entrada declarado. No se presenta como continua unitaria.

### 2.2 Polos y secciones

Los polos se agrupan en un polo real (orden impar) y en pares conjugados. Cada
par da `ω0 = √(Re²+Im²)`, `Q = ω0/(2|Re|)`, y se ordena por `Q` creciente.

| Caso | Secciones | `Q` |
|---|---|---:|
| Butterworth `n = 8` | 4 biquads | 0,509795…; 0,601344…; 0,899976…; 2,562915… |
| Chebyshev I `n = 5` | 1 RC + 2 biquads | 1,398792…; 5,556441… |
| Bessel `n = 4` | 2 biquads | 0,521934…; 0,805538… |

El denominador total se construye como `∏(s−p)`; la comprobación vuelve a
sacar sus raíces con `durand_kerner_roots` y las compara con los polos
sintetizados. En los casos medidos el error máximo es ≤ `1e-48 rad/s`.

### 2.3 Sallen-Key del temario

Con `f0 = 1023 Hz`, `Q = 0,707106781186547…` y `C2 = 11 nF`:

| Magnitud | Fórmula | Medido |
|---|---|---:|
| `R1 = R2` | `1/(2πf0·2Q·C2)` | **10 000,8477312395 Ω** |
| `C1` | `4Q²C2` | **22 nF** |
| `C2` | elegido | **11 nF** |
| `f0` recuperada | `1/(2πR√(C1C2))` | **1023,0000000000000000 Hz** |
| `Q` recuperada | `½√(C1/C2)` | **0,7071067811865475** |

La etapa realizada se contrasta con la ideal en magnitud en `fp`, `fs` y
`3fp`; el error es ≤ `1e-46 dB`. Sallen-Key es no inversora y de ganancia
unidad.

### 2.4 MFB para `Q > 10`

La forma usada es

`H(s) = −(R2/R1) / [1 + sC2(R2+R3+R2R3/R1) + s²R2R3C1C2]`,

con `R1 = R2 = R3 = R`, `G = R2/R1 = 1`, `ω0 = 1/(R·C2·3Q)` y
`C1 = (3Q)²C2`. En Chebyshev `n = 8`, la sección más selectiva da
`Q = 14,240451023713722…`, `C1/C2 = 1 825,1140082291…` y
`R = 373,6381367702 Ω`. El `Q` recuperado del denominador coincide con el de
la sección. La relación `C1/C2` crece como `9Q²`; se declara como precio de
esta topología y por eso solo se usa por encima de `Q = 10`. MFB invierte:
con un número impar de etapas MFB la fase de la topología lleva 180° de más,
aunque la **magnitud** —que es lo que se contrasta— sea la misma.

### 2.5 Respuesta

Para Butterworth `n = 2` a 1 kHz (`Ap = 3,010299956639812 dB`):

| Magnitud | Medido |
|---|---:|
| `Ap` en `fp` | **3,010299956639812 dB** |
| sobreimpulso del escalón | **4,311112697928724 %** |
| tiempo de subida 10-90 % | **0,000346124765662 s** |
| tiempo de asentamiento ±2 % | **0,000994718394324 s** |
| tiempo de pico | **0,000696302876027 s** |

El Bode tiene 25 puntos entre `fp/100` y `10·fs`; la fase se desenrolla y el
retardo de grupo se calcula por diferencia central de la fase desenrollada.
Para el filtro de orden 8 el retardo mínimo medido sigue siendo positivo; no
se acepta el `atan2` crudo, que introduce saltos de `2π`.

### 2.6 GBW

Con `GBW = 10 MHz`, Butterworth `n = 2` a 1 kHz:

| Magnitud | Fórmula | Medido |
|---|---|---:|
| GBW necesaria | `20·f0·Q` | **14 142,135623730950… Hz** |
| margen | `GBW/necesaria` | **707,1067811865475…** |
| desplazamiento estimado | `≈f0·Q/GBW` | **7,071067811865475e-5** (0,00707 %) |

Con `GBW = 10 kHz` la regla falla y el desplazamiento estimado supera el 5 %;
el servicio lo muestra como verificación falsa, no como éxito. La fórmula del
desplazamiento es una **hipótesis de regla práctica**, no una simulación del
op-amp.

## 3. Qué se declara (hipótesis y límites)

- **Solo paso bajo.** Las topologías realizadas son RC, Sallen-Key paso bajo y
  MFB paso bajo. No hay paso alto, paso banda, rechazo, paso todo, biquad de
  estado, OTA/gm-C, GIC, conmutadas ni LC en esta ola.
- **Aproximaciones**: Butterworth, Chebyshev I y Bessel-Thomson. Chebyshev II
  y elíptico no se implementan; tampoco se simulan como si existieran.
- **Bessel** exige `n` explícito y no usa `Ap`; su `fp` es el punto de −3,01
  dB. No se promete que cumpla `As` a la misma `fs` que Butterworth o
  Chebyshev.
- **Chebyshev de orden par**: se normaliza el máximo de la banda a 1, no la
  continua; el atenuador de entrada `1/√(1+ε²)` se declara y no se dibuja.
- **Op-amp ideal** salvo la comprobación de GBW. No se modelan slew rate,
  ruido, CMRR, impedancia de salida, ni la ganancia finita. El desplazamiento
  por GBW es una estimación `f0·Q/GBW`, no una simulación.
- **Componentes ideales y sin tolerancias.** No se redondea a series E, no se
  calcula sensibilidad a tolerancias y no se elige el peor caso de
  condensadores/resistencias. Eso queda para una ola posterior.
- **Sin MNA.** La topología se resuelve en forma cerrada; el segundo camino es
  el motor `control` (`evaluate`, raíces y `step_response`), no un análisis
  nodal del filtro concreto.
- **Límites**: `n ≤ 12`, `Q ≤ 50`, `C` de referencia entre 1 fF y 1 mF,
  `fs > fp`, `As > Ap > 0`. Superar esos límites devuelve `EntradaInvalida`;
  no se inventa un resultado.
- **La UI no recalcula**: muestra filas, Bode, escalón y verificación del
  dominio.

## 4. Guardas

- `fp ≤ 0`, `fs ≤ 0`, `fs ≤ fp`, `Ap ≤ 0`, `As ≤ Ap` → `EntradaInvalida`.
- `n` no entero, `n < 1` o `n > 12` → `EntradaInvalida`.
- Bessel sin `n` → `EntradaInvalida` con el motivo.
- `C` fuera de `[1 fF, 1 mF]`, `GBW ≤ 0` → `EntradaInvalida`.
- `Q > 50` → `EntradaInvalida`; una sección tan selectiva pide el biquad de
  estado, que no está en esta ola.
- Tipo desconocido → `EntradaInvalida`; el servicio devuelve
  `INVALID_INPUT` con el motivo, nunca un número falso.

## 5. Pruebas

`tests/test_circuits_ci9_filtros.py`: **15/15** ✔ — síntesis (4) ✔,
topologías (3) ✔, respuesta (2) ✔, entradas y servicio (3) ✔, panel y botón
(3) ✔.

Circuitos: **1426/1426** ✔ (`tests/test_circuits*.py`, medido) · Control:
**483/483** ✔ (`tests/test_f8p1*.py`, medido).

Los 15 tests incluyen: orden 8 de Butterworth, `Q = 0,7071` de orden 2,
orden 5 de Chebyshev, Bessel con `n` explícito y su `fp` a −3,01 dB,
Sallen-Key del ejemplo, MFB con `Q > 10`, orden por `Q` creciente, Bode y
escalón, GBW alto/bajo, entradas inválidas, servicio con unidades, Bessel sin
orden, panel con datos, panel con motivo y botón del panel de ingeniería.
