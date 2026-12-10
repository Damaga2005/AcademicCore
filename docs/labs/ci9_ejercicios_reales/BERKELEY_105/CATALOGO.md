# Catálogo · UC Berkeley EE 105 · Microelectronic Devices and Circuits (B. E. Boser)

Fecha: 2026-12-08 · Colección: BERKELEY_105 · Subagente del proyecto AcademicCore (Circuits).
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.

## Fuentes

Material abierto del curso, descargado con `curl.exe` (en PowerShell `curl` es alias de
`Invoke-WebRequest`; el ejecutable real es `curl.exe`):

- `https://people.eecs.berkeley.edu/~boser/courses/105/assignments/FINAL.pdf`
- `https://people.eecs.berkeley.edu/~boser/courses/105/assignments/FINAL_solution.pdf`
- `https://people.eecs.berkeley.edu/~boser/courses/105/assignments/H4.pdf`
- `https://people.eecs.berkeley.edu/~boser/courses/105/assignments/H4_Q2_solution.pdf`

En el curso solo están publicadas la solución del `FINAL` y la de la pregunta 2 de `H4`.
Además, las páginas 1-2 y 5-6 de `FINAL_solution.pdf` son **imágenes escaneadas** (sin capa
de texto): contienen las soluciones de las preguntas 1, 2, 5 y 6 del final, que no se pueden
leer sin OCR o visión. Las páginas 3-4 tienen texto y cubren las preguntas 3 y 4.

Constantes del enunciado del `FINAL` (pág. 1) usadas en los casos:

- BJT: `Is = 1 fA`, `β = 100`, `VA = 100 V` (salvo que un problema diga otra cosa).
- MOS: `|VTH| = 400 mV`, `λ = 0.02 V⁻¹`, `γ = 0`, `Lmin = 180 nm`, `Cox = 10 fF/µm²`,
  `Col = 0.2 fF/µm`, `CSB = CDB = 0`, `µn = 300 cm²/Vs`, `µp = 150 cm²/Vs`.
- `Vt = 25 mV`.

La hoja `H4` declara `Is = 10 fA`, `β → ∞`, `VA → ∞` para la pregunta 2, y pide respuestas
con un 5 % de exactitud.

## Alcance y exclusiones

Casos intentados: **10** (el máximo de esta pasada). Fuera de alcance, con motivo:

| Material | Motivo |
|---|---|
| H1, H2, H3, H5…H14, MT1, MT2 | el curso no publica soluciones de esas hojas ni de esos exámenes |
| FINAL, preguntas 1, 2, 5 y 6 | su solución está escaneada como imagen en `FINAL_solution.pdf` (págs. 1-2 y 5-6); no es legible sin OCR/visión |
| H4, preguntas 1, 3, 4 y 5 | no hay solución oficial publicada (solo la de H4 Q2) |
| H4 Q2, fila nominal `a)` | da 0 %/0 % por definición del punto nominal; no aporta un caso |

## Cómo se invoca el motor

Solo API pública del dominio. Para las redes:

```python
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo

c, inf = parse_spice(open("redes/BERKELEY-105-01a.net", encoding="utf-8").read(),
                     "BERKELEY-105-01a")
p = resuelve_dc_completo(c).particular
p["I(Q1:C)"]   # corriente de colector de Q1 (A)
p["V(3)"]      # tensión del colector (V)
```

Para las calculadoras:

```python
from academic_core.domain.circuits.circuits import calc_analogico as A
from academic_core.domain.circuits.circuits import calc_ac as AC
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import etapas as E

A.calc_espejo("1 mA", beta="50", va="1e12 V")
AC.calc_impedancia("C=10pF", "serie", "500 MHz")
E.calc_bjt_modelos("785 uA", "1e12", vt="25 mV", va="1e12 V")
D.calc_mos_ps("678 uA", None, vth="400 mV", lam="0.02", rd="1e12", rl="2k",
              mu_cox="0.0003", w_l="61.3889")
```

Convenio del motor BJT: el modelo Ebers-Moll usa `Is`, `Bf`, `Br`, `Nf`, `Nr`, `Vt` y
`polarity`; si el netlist no da `Vt`, toma `kT/q` a 300 K = **25,8649 mV** (el examen
declara 25 mV; la diferencia es del 3,4 %, dentro del 5 % del curso). Las `.temp` del
netlist se ignoran: no hay modelo de temperatura.

## Casos

### BERKELEY-105-01
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `b)` (RL = 2 kΩ); solución: `H4_Q2_solution.pdf`, pág. 1.
- Enunciado: en los dos circuitos de la figura, `VB` y `RB` están ajustados para que `Io1 = Io2 = Io = 1 mA` a 300 K con los parámetros nominales. Manteniendo `VB` y `RB` constantes, se cambia `RL` de 1 kΩ a 2 kΩ y se pide el cambio relativo de `Io1` y de `Io2`.
- Datos: `VCC = 5 V`; `RL = 2 kΩ` (nominal 1 kΩ); `Is = 10 fA`; `β → ∞`; `VA → ∞`; `T = 300 K`.
- Se pide: `(Io1/Io − 1)·100` y `(Io2/Io − 1)·100`.
- Respuesta oficial: `0 %` y `0 %`.
- Netlist (transcrito/reconstruido): `redes/BERKELEY-105-01a.net` y `redes/BERKELEY-105-01b.net` (nominal: `redes/BERKELEY-105-nom-a.net`, `redes/BERKELEY-105-nom-b.net`).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
  c, inf = parse_spice(open("redes/BERKELEY-105-01a.net", encoding="utf-8").read(),
                       "BERKELEY-105-01a")
  p = resuelve_dc_completo(c).particular
  p["I(Q1:C)"]   # 0.000999995437201339... A
  ```
- Respuesta del motor: Io1 = 0,999995 mA (nominal 0,999995 mA) → **0 %**; Io2 = 0,99999997 mA (nominal 0,99999997 mA) → **0 %**.
- Tolerancia: 5 % porque el enunciado pide 5 % de exactitud y la tabla oficial redondea a porcentaje entero.
- Estado: **parcial**
- Motivo/nota: la figura del enunciado es una imagen y no se publican `VB` ni `RB`. Se reconstruyó la topología desde la descripción de la solución oficial y el punto de trabajo desde la condición nominal `Io = 1 mA` (`VB = 0,655118 V`, `RB = 4,344882 kΩ`). El motor reproduce el 0 %/0 % exacto, pero el test aporta esos dos valores de polarización.

### BERKELEY-105-02
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `c)` (VCC = 6 V); solución: `H4_Q2_solution.pdf`, pág. 1.
- Enunciado: misma tabla, con `VCC = 6 V` en lugar de 5 V.
- Datos: `VCC = 6 V`; `RL = 1 kΩ`; `Is = 10 fA`; `β → ∞`; `VA → ∞`; `T = 300 K`.
- Se pide: cambios relativos de `Io1` y `Io2`.
- Respuesta oficial: `0 %` y `23 %`.
- Netlist: `redes/BERKELEY-105-02a.net` y `redes/BERKELEY-105-02b.net`.
- Llamada al motor:
  ```python
  c, inf = parse_spice(open("redes/BERKELEY-105-02b.net", encoding="utf-8").read(),
                       "BERKELEY-105-02b")
  p = resuelve_dc_completo(c).particular
  p["I(Q2:C)"]   # 0.001228928660053727... A
  ```
- Respuesta del motor: Io1 = 0,999995 mA (nominal 0,999995 mA) → **0 %**; Io2 = 1,228929 mA (nominal 1,000000 mA) → **+22,893 %**.
- Tolerancia: 5 % (enunciado); el 22,893 % dista un 0,5 % del 23 % oficial.
- Estado: **parcial**
- Motivo/nota: igual que el caso 01: la polarización es una reconstrucción desde la condición nominal, no un dato del enunciado.

### BERKELEY-105-03
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `d)` (T = 240 K); solución: `H4_Q2_solution.pdf`, pág. 2.
- Enunciado: misma tabla, con `T = 240 K`; `dVBE(on)/dT = −2 mV/K`.
- Datos: `T = 240 K`; el resto nominal (`VCC = 5 V`, `RL = 1 kΩ`, `Is = 10 fA`, `β → ∞`, `VA → ∞`).
- Se pide: cambios relativos de `Io1` y `Io2`.
- Respuesta oficial: `Io1`: «big decrease»; `Io2`: «little change!» (cualitativas, sin cifra).
- Netlist: no aplica (el motor no tiene modelo de temperatura).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  c, inf = parse_spice(open("redes/BERKELEY-105-nom-b.net", encoding="utf-8").read()
                       + "\n.temp 240\n", "BERKELEY-105-nom-b-240K")
  # inf.analisis == []  y  Q2/Q3 conservan Vt = 25,8649 mV (300 K) e Is = 10 fA
  ```
- Respuesta del motor: no hay magnitud; el `.temp` se ignora y el modelo BJT no depende de la temperatura.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: el modelo Ebers-Moll del motor usa `Is`, `Bf`, `Br`, `Nf`, `Nr`, `Vt` y `polarity` fijos; no modela `Is(T)` ni `Vt(T)`. Calcular `Is(240 K)` y `Vt(240 K)` a mano sería hacer parte de la solución. Además la respuesta oficial es cualitativa.
- Revisión 2026-12-10: la importación SPICE aplica ya `.temp` a D y Q con el escalado de ngspice (`Vt`, `Is` con `EG`/`XTI`, β con `XTB`). Contrastado con ngspice en `tests/test_circuits_spice_temperatura.py`. El caso sigue **no soportado** por tres razones:
  - la respuesta oficial es cualitativa («big decrease»/«little change»), y clasificarla exigiría un umbral que no da el enunciado;
  - `VB` y `RB` siguen reconstruidos, no transcritos;
  - el dato `dVBE(on)/dT = −2 mV/K` del enunciado no es un parámetro de la tarjeta: el escalado de ngspice lo da implícito, con otro valor.

### BERKELEY-105-04
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `e)` (T = 360 K); solución: `H4_Q2_solution.pdf`, pág. 2.
- Enunciado: misma tabla, con `T = 360 K`.
- Datos: `T = 360 K`; resto nominal.
- Se pide: cambios relativos de `Io1` y `Io2`.
- Respuesta oficial: `Io1`: «big increase*»; `Io2`: «little change!» (cualitativas).
- Netlist: no aplica.
- Llamada al motor: la misma del caso 03 con `.temp 360`; el `.temp` se ignora igual.
- Respuesta del motor: no hay magnitud.
- Tolerancia: no aplica.
- Estado: **no soportado**
- Motivo/nota: mismo motivo que el caso 03. Desde el 2026-12-10 hay escalado con `.temp`, pero la respuesta oficial sigue siendo cualitativa y la polarización, reconstruida.

### BERKELEY-105-05
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `f)` (Is = 20 fA); solución: `H4_Q2_solution.pdf`, págs. 1-2.
- Enunciado: misma tabla, con `Is = 20 fA` (el diseño es con 10 fA).
- Datos: `Is = 20 fA`; resto nominal; `T = 300 K`.
- Se pide: cambios relativos de `Io1` y `Io2`.
- Respuesta oficial: `100 %` y `0 %`.
- Netlist: `redes/BERKELEY-105-05a.net` y `redes/BERKELEY-105-05b.net`.
- Llamada al motor:
  ```python
  c, inf = parse_spice(open("redes/BERKELEY-105-05a.net", encoding="utf-8").read(),
                       "BERKELEY-105-05a")
  p = resuelve_dc_completo(c).particular
  p["I(Q1:C)"]   # 0.001999990874402679... A
  ```
- Respuesta del motor: Io1 = 1,999991 mA (nominal 0,999995 mA) → **+100 %**; Io2 = 1,004102 mA (nominal 1,000000 mA) → **+0,410 %**.
- Tolerancia: 5 % para el 100 %; **±1 punto porcentual** para el 0 %, porque la tabla redondea a entero y la solución lo describe como «negligible».
- Estado: **parcial**
- Motivo/nota: igual que el caso 01 (polarización reconstruida). El +0,41 % del espejo es coherente con el «cambio mínimo» que describe la solución para el circuito (b).

### BERKELEY-105-06
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `g)` (β = 50); solución: `H4_Q2_solution.pdf`, pág. 2.
- Enunciado: misma tabla, con `β = 50` (nominal `β → ∞`); se pide el cambio relativo de `Io2` (espejo).
- Datos: `Iref = Io = 1 mA`; `β = 50`; `VA → ∞`.
- Se pide: `(Io2/Io − 1)·100`.
- Respuesta oficial: `−4 %`.
- Netlist: no aplica (calculadora de espejo).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits import calc_analogico as A
  r = A.calc_espejo("1 mA", beta="50", va="1e12 V")
  r.valor["error"]   # 0.0384615...
  ```
- Respuesta del motor: `Iout = 0,961538 mA`; `error = 0,0384615` → **−3,846 %**.
- Tolerancia: 5 % (el enunciado pide 5 % de exactitud; la tabla da −4 % entero). El 3,846 % dista un 3,8 % del 4 %.
- Estado: **coincide**. Prueba (desde 2026-12-10; antes no había ninguna con su id): `tests/test_circuits_berkeley_105_oficial.py`, con la nueva salida `cambio_relativo` = −0,03846, que es lo que se pide, con signo.
- Motivo/nota: el caso cubre solo la columna `Io2`. La columna `Io1` (0 %) no se cuenta: no hay calculadora dedicada y el solver DC necesitaría la polarización reconstruida.

### BERKELEY-105-07
- Fuente: `H4.pdf`, pág. 1, problema 2, fila `h)` (VA = 50 V); solución: `H4_Q2_solution.pdf`, pág. 2.
- Enunciado: misma tabla, con `VA = 50 V` (nominal `VA → ∞`).
- Datos: `VA = 50 V`; `VCE ≈ VCC − Io·RL − VBE ≈ 3,3 V`; resto nominal.
- Se pide: cambios relativos de `Io1` y `Io2`.
- Respuesta oficial: `6,6 %` y `6,6 %`.
- Netlist: no aplica (calculadora de espejo).
- Llamada al motor:
  ```python
  r = A.calc_espejo("1 mA", beta="1e12", va="50 V", vce="3.3 V")
  r.valor["Iout"], r.valor["Rout"]   # 0.001 A, 50000 Ω
  ```
- Respuesta del motor: `Iout = 1 mA` (sin cambio), `Rout = 50 kΩ`.
- Tolerancia: no aplica (no hay valor de corriente que comparar).
- Estado: **no soportado** (sin cambio el 2026-12-10). Desde esa fecha `calc_espejo(…, vbe=)` aplica el Early a la corriente, con ρ = (1 + V_CE/V_A)/(1 + V_BE/V_A). Con V_BE = 0,65 V daría +5,2 %, no +6,6 %. El 6,6 % oficial es V_CE/V_A (desprecia el Early de la referencia), y la V_CE ≈ 3,3 V sale de la solución, no del enunciado; sin la figura no se puede transcribir el caso sin hacer parte de la solución.
- Motivo/nota (anterior): `calc_espejo` usa `VA` solo para `Rout`, no para desplazar `Iout`; el modelo BJT del solver DC tampoco tiene parámetro `VA` (efecto Early). El 6,6 % oficial sale del factor `(1 + VCE/VA)` sobre la corriente, que el motor no aplica.

### BERKELEY-105-08
- Fuente: `FINAL.pdf`, pág. 4, problema 3 (transimpedancia); solución: `FINAL_solution.pdf`, pág. 3.
- Enunciado: diseñar el circuito del recuadro para que `zx = vo/is = Rx/(1 + s/ωb)` con `Rx = 1 kΩ`, `ωb = 2π·500 MHz` y `Cs = 10 pF`, minimizando el consumo. La solución oficial usa una etapa con `Rin = 1/gm`, de modo que `ωb = 1/(Cs·Rin)`.
- Datos: `Rx = 1 kΩ`; `f = 500 MHz`; `Cs = 10 pF`.
- Se pide: `Rin` y `gm` de la etapa de entrada.
- Respuesta oficial: `Rin = 31,8 Ω`; `gm = 31,4 mS`.
- Netlist: no aplica (diseño; la figura del circuito no está en la capa de texto).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits import calc_ac as AC
  r = AC.calc_impedancia("C=10pF", "serie", "500 MHz")
  r.valor["Z_mod"]   # 31.830988618379067... Ω
  r.valor["Y_mod"]   # 0.031415926535897932... S
  ```
- Respuesta del motor: `|Z| = 31,8310 Ω`; `|Y| = 31,4159 mS`.
- Tolerancia: 1 % porque la solución oficial da 3 cifras significativas (31,8 Ω; 31,4 mS).
- Estado: **parcial**
- Motivo/nota: el motor calcula la reactancia y la admitancia del condensador a 500 MHz; identificarlas con `Rin` y `gm` es la relación de diseño de la solución oficial (`Rin = 1/gm`, `ωb = 1/(Cs·Rin)`), no una salida del motor. El motor no diseña la etapa ni da `IC`.

### BERKELEY-105-09
- Fuente: `FINAL.pdf`, pág. 4, problema 3; solución: `FINAL_solution.pdf`, pág. 3.
- Enunciado: con `gm = 31,4 mS` y `Vt = 25 mV`, hallar la corriente de polarización `IC` del transistor.
- Datos: `IC = 785 µA` (respuesta oficial); `Vt = 25 mV`; `β → ∞`.
- Se pide: comprobar `gm = IC/VT` y `Rin = 1/gm` con la `IC` oficial.
- Respuesta oficial: `IC = 785 µA`; `gm = 31,4 mS`; `Rin = 31,8 Ω`.
- Netlist: no aplica.
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits import etapas as E
  r = E.calc_bjt_modelos("785 uA", "1e12", vt="25 mV", va="1e12 V")
  r.valor["gm"], r.valor["re"]   # 0.0314 S, 31.847133... Ω
  ```
- Respuesta del motor: `gm = 31,4 mS`; `re = 31,8471 Ω`.
- Tolerancia: 1 %.
- Revisión 2026-12-10: `E.calc_bjt_desde_gm("31.4 mS", vt="25 mV")` → `IC = 785 µA`, `re = 31,847 Ω`; sello verificado (`calc_bjt_modelos` a la inversa). **Coincide** al 1 %. Prueba: `tests/test_circuits_berkeley_105_oficial.py`. Aviso: en la solución `gm` sale del apartado anterior (`Rin = 1/gm`), y lo que se valida es el paso gm → IC.
- Estado: **coincide** (era parcial hasta el 2026-12-10)
- Motivo/nota (anterior): el motor comprobaba la relación directa `IC → gm, re`, pero la `IC` es una salida de la solución oficial que el test introduce como dato; no hay calculadora inversa `gm → IC` (ni un diseño de la polarización).

### BERKELEY-105-10
- Fuente: `FINAL.pdf`, pág. 5, problema 4 (etapa MOS); solución: `FINAL_solution.pdf`, págs. 3-4.
- Enunciado: con todos los transistores en saturación y `VO = 0 V`, determinar `VBias,min` para que M1 siga en saturación y `W`, `IDD` para `avo = 10` y `fB = 800 MHz`, minimizando `IDD`. La solución obtiene `gm = 5 mS`, `W ≈ 11,05 µm`, `ID = 678 µA`, `Vdsat = 270 mV`, `VGS = 670 mV`, `VBias,min = 940 mV` y `ro = 73,7 kΩ`.
- Datos: `|VTH| = 400 mV`; `λ = 0.02 V⁻¹`; `Cox = 10 fF/µm²`; `Col = 0.2 fF/µm`; `µn = 300 cm²/Vs`; `L = 180 nm`; `avo = 10`; `fB = 800 MHz`. `RL = 2 kΩ`, `Rs = 10 kΩ`, `W = 11,05 µm` e `ID = 678 µA` son resultados oficiales que se usan como entrada de la comprobación.
- Se pide: comprobar `gm`, `ro`, `Vov` y `VGS` del diseño oficial.
- Respuesta oficial: `gm = 5 mS`; `ro = 73,7 kΩ`; `Vdsat = 270 mV`; `VGS = 670 mV`.
- Netlist: no aplica (diseño; la figura no está en la capa de texto y el motor no tiene diseño inverso de la etapa).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits import calc_dispositivos as D
  r = D.calc_mos_ps("678 uA", None, vth="400 mV", lam="0.02", rd="1e12", rl="2k",
                    mu_cox="0.0003", w_l="61.3889")
  r.valor["gm"], r.valor["ro"], r.valor["Vov"], r.valor["Vgs"], r.valor["Av"]
  ```
- Respuesta del motor: `gm = 4,9973 mS`; `ro = 73,746 kΩ`; `Vov = 271,35 mV`; `Vgs = 671,35 mV`; `Av = −9,731` (con `RD → ∞` y `RL = 2 kΩ`).
- Tolerancia: 5 % porque la solución redondea (`W ≈ 11,05 µm`, `678 µA`, `5 mS`, `73,7 kΩ`) y desprecia `ro` para `avo = 10` (el motor sí lo incluye: `Av = −9,73`, un 2,7 % menos).
- Estado: **parcial**
- Motivo/nota: el motor verifica los parámetros de pequeña señal del diseño, pero `W` e `ID` son salidas oficiales que el test introduce; no hay calculadora inversa que obtenga `W` o `IDD` de `fB` y `avo`. La ecuación de ancho de banda del enunciado (`ω3dB = 1/(Rs(Cgs + 2Cov))`, con `Cgd` visto por el nodo cascodo) tampoco se reproduce: `calc_gbw_etapa` es híbrido-π y con `RL = 2 kΩ` daría `fH ≈ 420 MHz`, no 800 MHz.