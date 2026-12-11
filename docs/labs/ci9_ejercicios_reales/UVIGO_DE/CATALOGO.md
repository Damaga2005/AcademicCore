# Catálogo CI-9 · Dispositivos Electrónicos I (Universidade de Vigo)

Colección: `ejercicios_DE_CA_pdf/08..12_DE_uvigo_*` (Miguel Ángel Domínguez, curso UVigo DE I).
Documentos: cuatro exámenes resueltos de 2 páginas (un ejercicio cada uno) y una guía de
clases de diodos de 33 páginas (`12_DE_uvigo_tema4.pdf`).

Convenciones de la colección:

- Se transcriben solo el enunciado, los datos y la respuesta oficial del documento; la
  red se construye con ellos y la resuelve el motor (`solve_nonlinear_dc` de
  `academic_core.domain.circuits.mna`), sin ecuaciones resueltas a mano ni valores
  derivados en el netlist.
- El motor usa el modelo Shichman-Hodges nivel 1 del MOSFET
  (`ID = (Kp/2)·(VGS−Vt)²`) y el JFET cuadrático con `ID = Idss·(1 + VGS/Vp)²`
  (magnitudes positivas y `polarity` NCHAN/PCHAN). Cuando el enunciado usa la
  convención `ID = K·(VGS−VTH)²`, se declara `Kp = 2K` (es la misma ecuación, §9.0
  de `CIRCUITS_LAB.md`); no es un valor derivado de la respuesta.
- Las redes están en `redes/<id>.net`.
- No se ejecutó la suite completa: solo comandos dirigidos con
  `PYTHONPATH=src python -c "..."`.

---

### UVIGO-DE-01

- Fuente: `08_DE_uvigo_D00_5.pdf`, pág. 1, ejercicio 51 (Diciembre 2000; resuelto por A. A. Nogueiras Meléndez).
- Enunciado: Calcular la corriente de drenador del transistor T1 del circuito: NMOS de enriquecimiento con VDC, RD, RS y RG entre drenador y puerta.
- Datos: `VTH = 3,4 V`; `K = 20 mA/V²`; `VDC = 24 V`; `RS = 150 Ω`; `RG = 2·2 kΩ = 2,2 kΩ`; `RD = 180 Ω`.
- Se pide: `ID`.
- Respuesta oficial: `ID = 57,29519 mA` (con `VGS2 = 5,09256 V`; la otra raíz, 1,55592 V, se descarta por ser menor que VTH).
- Netlist (transcrito): ver `redes/UVIGO-DE-01.net`:
  ```
  V1 vdc 0 24V
  R1 vdc d 180ohm
  R2 s 0 150ohm
  R3 d g 2200ohm
  M1 d g s s M   ; NMOS: Vto=3,4 V, Kp=40 mA/V², λ=0, Φ=0,6 V, γ=0
  ```
- Llamada al motor: `from academic_core.domain.circuits.mna import solve_nonlinear_dc` → `solve_nonlinear_dc(c)`.
- Respuesta del motor: `status = CONVERGED`; `I(M1:D) = 57,295269057664 mA`; `V(d) = V(g) = 13,686851570 V`; `V(s) = 8,594290359 V` ⇒ `VGS = VDS = 5,092561211 V`.
- Tolerancia: 1·10⁻⁴ relativa. La respuesta oficial está redondeada a 6 cifras (`VGS = 5,09256 V` y luego el cuadrado); la desviación observada es 1,4·10⁻⁶.
- Estado: **coincide**. Prueba (2026-12-10): `tests/test_circuits_uvigo_de_oficial.py`.
- Motivo/nota: la solución oficial comprueba saturación con `VDS = VGS > VTH`; el motor converge al mismo punto (región de saturación, `IG = 0`).

---

### UVIGO-DE-02

- Fuente: `09_DE_uvigo_S06_4.pdf`, pág. 1, ejercicio 41 (Septiembre 2006; resuelto por A. A. Nogueiras Meléndez).
- Enunciado: Establecer razonadamente el rango de la tensión de entrada UE para que el circuito se comporte como consumo de corriente constante e indicar el valor de la corriente consumida. Serie R1-D1-J1 alimentada por UE, con la puerta del JFET unida al surtidor.
- Datos: `R1 = 1,2 kΩ` (`PR1 = 500 mW`); `D1`: `Vγ = 0,7 V`, `Rf = 220 mΩ`, `Rr = 150 MΩ`, `PD1 = 145 mW`; `J1`: `IDss = 16 mA`, `|VP| = 3,7 V`, `VDSmax = 23 V`, `PJ1 = 320 mW`.
- Se pide: rango de `UE` (`UEmin`, `UEmax`) y corriente consumida.
- Respuesta oficial: `I = IDss = 16 mA`; `UEmin = 23,6035 V`; `UEmax = 39,9035 V` (con `UDSmax = 23 V` daría 42,9035 V, pero la potencia del JFET limita `UDS` a `320 mW / 16 mA = 20 V`).
- Netlist (transcrito): ver `redes/UVIGO-DE-02.net`:
  ```
  V1 ue 0 {UE}
  R1 ue a 1.2kohm
  D1 a b D      ; por tramos: Vγ=0,7 V, Rf=220 mΩ
  J1 b 0 0 J    ; N-JFET: Idss=16 mA, Vp=3,7 V
  ```
- Llamada al motor (desde 2026-12-10): `calc_jfet_fuente_corriente("16 mA", "3.7 V", "1.2 kohm", vgamma="0.7 V", rf="220 mohm", vds_max="23 V", p_max="320 mW", p_r_max="500 mW", p_d_max="145 mW")`.
- Respuesta del motor: `I = 0,016 A`; `UE_min = 23,60352 V`; `UE_max = 39,90352 V`; `limita = P_J,max`. Sin `p_max`, `UE_max = 42,90352 V`, el valor que la solución descarta. El sello sale `verificado`.
- Tolerancia: 1·10⁻⁵ relativa (6 cifras oficiales).
- Estado: **coincide**. Prueba: `tests/test_circuits_uvigo_de_oficial.py`.
- Motivo/nota: antes del 2026-12-10 el caso era **no soportado**: `solve_piecewise` respondía `ModeloInconsistente`, porque no admite el JFET.
  - Sigue sin haber un solver general JFET + diodo por tramos; la calculadora cubre la topología serie del enunciado.
  - El valor 16 mA es `IDss` con `VGS = 0`.

---

### UVIGO-DE-03

- Fuente: `10_DE_uvigo_D00_4.pdf`, pág. 1, ejercicio 41 (Diciembre 2000; resuelto por A. A. Nogueiras Meléndez).
- Enunciado: Determinar VDS en el circuito de la figura: P-JFET con divisor de puerta (RG1, RG2), RS en el surtidor y alimentación VDC.
- Datos: `RG1 = 220 kΩ`, `RG2 = 120 kΩ`, `RS = 22 kΩ`, `VDC = 15 V`, `|IDss| = 27 mA`, `|VP| = 6 V`.
- Se pide: `VDS`.
- Respuesta oficial: `VDS = −4,50353 V` (convención de signos de la figura 2; `|VDS| = 4,50353 V`), con `VGS2 = 5,20241 V` e `ID = −477,11236 µA`.
- Netlist (transcrito): ver `redes/UVIGO-DE-03.net`:
  ```
  V1 0 vdd 15V        ; la solución oficial usa VDC = −15 V: V(vdd) = −15 V
  R1 vdd g 220kohm
  R2 g 0 120kohm
  R3 s 0 22kohm
  J1 vdd g s J        ; P-JFET: Idss=27 mA, Vp=6 V, λ=0
  ```
- Llamada al motor: `from academic_core.domain.circuits.mna import solve_nonlinear_dc` → `solve_nonlinear_dc(c)`.
- Respuesta del motor: `status = CONVERGED`; `V(g) = −5,294117647 V`; `V(s) = −10,496525604 V`; `V(vdd) = −15 V` ⇒ `VDS = −4,503474396 V`; `I(J1:D) = −477,114800 µA`; `VGS = 5,202407957 V`.
- Tolerancia: 1·10⁻⁴ relativa. La respuesta oficial redondea `VGS` a 5,20241 V y `ID` a 477,11236 µA; la desviación observada en VDS es 1,2·10⁻⁵.
- Estado: **coincide**. Prueba (2026-12-10): `tests/test_circuits_uvigo_de_oficial.py` (VDS desde `sim_op.dispositivos`).
- Motivo/nota: el enunciado da `VDC = 15 V`; la solución oficial escribe `VDC = −15` en todas sus ecuaciones y obtiene tensiones y corrientes negativas salvo VGS, que declara positiva. La red se transcribe con el terminal positivo de la fuente en masa para que `V(vdd) = −15 V`, tal como la resuelve la fuente (no se ha derivado ningún valor de la respuesta).

---

### UVIGO-DE-04

- Fuente: `11_DE_uvigo_J00_4.pdf`, pág. 1, ejercicio 41 (Junio 2000; resuelto por A. A. Nogueiras Meléndez).
- Enunciado: Hallar el valor de la tensión en el punto A del circuito e indicar el sentido de la corriente que atraviesa el resistor R. Dos JFET en serie entre VDD1 y VDD2 con R del punto A a masa y ambas puertas unidas a su surtidor.
- Datos: `T1`: `|VP| = 6 V`, `|IDss| = 3 mA`; `T2`: `|VP| = 5 V`, `|IDss| = 8 mA`; `VDD1 = 10 V`; `VDD2 = −10 V`; `R = 470 Ω`.
- Se pide: `VA` y sentido de la corriente por R.
- Respuesta oficial: `VA = −2,35 V`; `IR = −5 mA` (el sentido supuesto era el contrario: 5 mA de masa a A); `VDS1 = 12,35 V`; `VDS2 = −7,65 V`.
- Netlist (transcrito): ver `redes/UVIGO-DE-04.net`:
  ```
  V1 vdd1 0 10V
  V2 0 vdd2 10V      ; VDD2 = −10 V
  R1 a 0 470ohm
  J1 vdd1 a a J      ; N-JFET: Idss=3 mA, Vp=6 V
  J2 vdd2 a a J      ; P-JFET: Idss=8 mA, Vp=5 V
  ```
- Llamada al motor: `from academic_core.domain.circuits.mna import solve_nonlinear_dc` → `solve_nonlinear_dc(c)`.
- Respuesta del motor: `status = CONVERGED`; `V(a) = −2,35 V`; `I(R1) = −5 mA` (convención `pin1 = a → pin2 = 0`); `I(J1:D) = 3 mA`; `I(J2:D) = −8 mA`; `VDS1 = 12,35 V`; `VDS2 = −7,65 V`.
- Tolerancia: 1·10⁻⁹ relativa (todos los datos son decimales exactos y la solución es exacta: 5 mA · 470 Ω = 2,35 V).
- Estado: **coincide**. Prueba (2026-12-10): `tests/test_circuits_uvigo_de_oficial.py`.
- Motivo/nota: el signo negativo de `I(R1)` con la convención A→masa es el sentido contrario indicado por la solución oficial (la corriente real va de masa a A).

---

### UVIGO-DE-05

- Fuente: `12_DE_uvigo_tema4.pdf`, pág. 29-30 («Filtrado con condensadores», «Ejemplo de cálculo»).
- Enunciado: Rectificador de onda completa con filtro de condensador y rizado bajo; se deduce la tensión de continua y el rizado de salida.
- Datos: ninguno numérico (`Vm`, `f`, `C`, `Idc` simbólicos; hipótesis `RL·C >> T/2`).
- Se pide: `Vdc` y `Vr`.
- Respuesta oficial: `Vr = Idc·T/(2C) = Idc/(2fC)`; `Vdc = Vm − Vr/2 = Vm − Idc/(4fC)`.
- Netlist (transcrito): no aplica (no hay valores de componentes).
- Llamada al motor: no aplica.
- Respuesta del motor: no aplica.
- Tolerancia: no aplica.
- Estado: **excluido**.
- Motivo/nota: la guía es teoría de diodos y no contiene ejercicios numéricos resueltos; su único ejemplo de cálculo es simbólico. No hay respuesta oficial numérica que comparar y elegir valores de entrada convertiría la respuesta esperada en un cálculo del propio test (prohibido por el protocolo).

---

## Nota sobre la colección

Los cuatro exámenes son ejercicios de dispositivos (MOSFET, JFET y diodo) ya resueltos
por el autor; la guía de 33 páginas no incluye problemas con solución numérica.
