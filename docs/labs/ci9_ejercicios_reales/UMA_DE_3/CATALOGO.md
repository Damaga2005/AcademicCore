# CI-9 · UMA DE (3) · Catálogo de casos: exámenes 12-16

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)**, R. Navas-González,
Dpto. de Electrónica, Universidad de Málaga.
PDF: `31_DE_uma_examenes.pdf` (128 páginas). Páginas citadas: las del **PDF**.
Rango de esta pasada: **exámenes 12 a 16** (págs. 99-128), según el índice de
`docs/labs/ci9_ejercicios_reales/UMA_DE/INFORME.md`.
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`. Fecha: 2026-12-07.

Se han intentado **12 casos** (máximo permitido: 15): todos los problemas calculables de los
cinco exámenes. Los problemas de teoría (tipos de diodos, corriente en semiconductores,
inversor CMOS explicado, memorias RAM/ROM, estructura del BJT/MOS, unión PN, movilidad,
Schottky, PMOS...) no son magnitudes calculables y **no se cuentan como casos**.

Nota de fecha: el 2026-12-07 se corrigieron dos defectos del motor (`rd` del diodo en inversa
y sellado del OP con potencia nula). Los casos de esta pasada que dependen de esos arreglos
siguen bloqueados por otros motivos (se indica en cada uno).

Convenio de signos: en SPICE el `M` del PMOS lleva `VTO` negativo (p. ej. `-1.5`) y el motor
trabaja con la magnitud (desde el 2026-12-08, con el umbral normalizado a la polaridad: `−VTO`, que es la magnitud en los de acumulación y ≤ 0 en los de vaciamiento); el enunciado da `VTP` positivo. Los diodos con modelo tensión umbral
(`Vγ`) **no** se escriben como `.model` SPICE: no hay `Is`/`n` en el enunciado y no se
inventan. En los fragmentos, `c` es el `Circuit` que devuelve
`parse_spice(open("redes/<id>.net").read())` salvo donde el fragmento incluya esa línea.

---

## UMA-DE3-01

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 99 (enunciado) y pág. 101 (solución).
  Examen 12 (ITIS 06/07 septiembre, Málaga 5-9-2007), problema 1.
- **Enunciado:** El circuito de la Figura 1 se ha probado en el laboratorio y se han
  realizado las medidas de la tabla. A partir de ellas: (a) determinar `I1` e `I5` según la
  polaridad indicada; (b) determinar las fuentes `V1` y `V2`; (c) calcular la potencia
  consumida e indicar qué elementos la proporcionan.
- **Datos:** `R1 = R3 = R4 = R5 = R6 = 1 kΩ`; `R2 = 2 kΩ`; medidas `VAC = 2 V`,
  `VBC = 4 V`, `I6 = 9 mA`.
- **Se pide:** `I1`, `I5`, `V1`, `V2` y la potencia consumida.
- **Respuesta oficial:** `I1 = -1 mA`; `I5 = -6 mA`; `V1 = 1 V`; `V2 = 10 V`;
  potencia consumida `150 mW`, aportada únicamente por `V2` (`P(V2) = -150 mW`,
  `P(V1) = 10 mW` consumida).
- **Netlist (transcrito, 2026-12-09):** `redes/UMA-DE3-01.net`. Figura 1 transcrita del PDF;
  `C` es la referencia. Cada R está orientada según la flecha de su corriente (`I5` de B a E,
  como implica la solución con `I5 = −I4 − I3`). `V1` y `V2` llevan 0 como marcador.
- **Llamada al motor:**
  ```python
  from academic_core.domain.circuits.circuits.inverso_tramos import Medida, despeja_fuentes
  d = despeja_fuentes(c, {}, ["V1", "V2"], [Medida.tension("a", "0", 2),
                      Medida.tension("b", "0", 4), Medida.corriente("R6", "9E-3")])
  d.valores; d.solucion.corriente("R1"); d.solucion.corriente("R5")
  d.solucion.potencia_absorbida("V1"); d.solucion.balance_potencias()
  ```
- **Respuesta del motor:** exacta: `V1 = 1 V`; `V2 = 10 V`; `I1 = −1 mA`; `I5 = −6 mA`;
  `P(V1) = 10 mW`; `P(V2) = −150 mW`; potencia consumida 150 mW, aportada solo por `V2`. Única
  solución.
- **Tolerancia:** media unidad de la última cifra impresa (el motor es exacto).
- **Estado:** **coincide** (7 magnitudes y quién aporta la potencia).
- **Motivo/nota:** antes del 2026-12-09, no soportado (resolución inversa). Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-02

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 99 (enunciado) y pág. 102 (solución).
  Examen 12, problema 2.
- **Enunciado:** Inversor RTL de la Figura 2(a), con la característica de transferencia
  esbozada en 2(b) y los niveles lógicos medidos en la tabla. Determinar (a) el margen de
  ruido `NM`; (b) el fan-out; (c) los parámetros `VBEon`, `VCEsat` y `β` del modelo del BJT
  `Q`, justificando la respuesta.
- **Datos:** `VCC = 3 V`; `RBB/RC = 5`; `VIH = 0.912 V`, `VIL = 0.622 V`,
  `VOH = 3 V`, `VOL = 0.1 V`.
- **Se pide:** `NM`, fan-out `n`, `VBEon`, `VCEsat`, `β`.
- **Respuesta oficial:** `NML = 0.522 V`; `NMH = 2.088 V`; `NM = 0.522 V`;
  `n = 36`; `VBEon = 0.662 V` (así está impreso; la tabla da `VIL = 0.622 V` y con 0.622
  salen `n = 36` y `β = 50`); `VCEsat = 0.1 V`; `β = 50`.
- **Netlist (transcrito, 2026-12-09):** `redes/UMA-DE3-02.net`. Inversor RTL de la Figura 2(a)
  con `RC = 1 kΩ` y `RBB = 5 kΩ`: el enunciado solo da el cociente, y los parámetros no dependen
  de la escala (prueba aparte en `test_circuits_inverso_tramos.py`).
- **Llamada al motor:**
  ```python
  from academic_core.domain.circuits.circuits.inverso_tramos import (
      Incognita, Objetivo, identifica_parametros)
  r = identifica_parametros(c, {"Q1": ModeloBJTTramos("Q1", beta=100)}, "V2", "c", 0, 3,
      [Incognita("Q1", "beta"), Incognita("Q1", "vbe_on"), Incognita("Q1", "vce_sat")],
      [Objetivo.igual("vih", "0.912"), Objetivo.igual("vil", "0.622"), Objetivo.igual("vol", "0.1")])
  r.valores; r.niveles.nml; r.niveles.nmh; r.niveles.nm
  ```
  `VOH = VCC` no depende del modelo y no entra como especificación.
- **Respuesta del motor:** exacta: `β = 50`; `VCEsat = 0.1 V`; `VBEon = 0.622 V`; `NML = 0.522 V`;
  `NMH = 2.088 V`; `NM = 0.522 V`.
- **Tolerancia:** media unidad de la última cifra impresa.
- **Estado:** **discrepa**: 6 magnitudes coinciden (`NML`, `NMH`, `NM`, `VCEsat`, `β` y, desde el
  2026-12-09, el fan-out `n = 36`); `VBEon` discrepa.
- **Motivo/nota:** `VBEon = 0.662 V` impreso frente a 0.622 V del motor. La solución escribe
  `VBEon = VIL` y la tabla da `VIL = 0.622 V`: parece una errata, pero queda como discrepancia
  (`xfail` estricto). Fan-out: `fan_out(c, r.modelos, "V2", "c", r.niveles, alimentacion=("V1",))`
  carga la salida con `n` copias de la puerta y da `n = 36`: con 36 cargas `VOH = 0.912 V = VIH`
  justo, y con 37 baja a 0.905 V. Las copias se enumeran en el mismo estado (límite declarado). Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-03

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 99 (enunciado) y pág. 103 (solución).
  Examen 12, problema 3.
- **Enunciado:** Inversor CMOS de la Figura 3: (a) intervalo de `Vi` con `MP` en saturación y
  `MN` en óhmica, justificado; (b) `vo` y potencia consumida en los extremos del intervalo.
- **Datos:** `VDD = 5 V`; `βMN = βMP = 25 µA/V²`; `VTN = VTP = 1 V`.
- **Se pide:** (a) intervalo; (b) `vo` y `P` en los extremos.
- **Respuesta oficial:** **no está en el PDF**: la página 103 remite a la solución del
  Manual 70 de la UMA (pág. 347 y siguientes).
- **Netlist (transcrito):** no se transcribe (no hay respuesta oficial con la que comparar).
- **Llamada al motor:** no aplica.
- **Respuesta del motor:** no aplica.
- **Tolerancia:** no aplica.
- **Estado:** **excluido**
- **Motivo/nota:** sin respuesta oficial en el examen. Además es el **mismo ejercicio** que
  el Examen 2, problema 5, ya catalogado como `UMA-03` (parcial: con `Vi = 2.5 V`,
  `vo = 1.5 V` y `P = 140.625 µW`; con `Vi = 4 V`, `vo = 0` y `P = 0`; el intervalo no lo
  produce el motor). Repetirlo no añadiría evidencia.

---

## UMA-DE3-04

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 105 (enunciado) y págs. 107-108 (solución).
  Examen 13 (ITIS 07/08 junio, Málaga 11-6-2008), problema 5.
- **Enunciado:** Inversor NMOS con dos LED conectados a su salida. Con `Vi = 0 V`, `D1`
  se ilumina y `D2` permanece apagado: (a) indicar y justificar el estado de conducción de
  cada dispositivo con el modelo tensión umbral; (b) determinar `Vo`; (c) consumo de cada
  elemento y verificación del balance con la potencia aportada por `VDD`.
- **Datos:** `VDD = 5 V`; `βM1 = 100 µA/V²`, `VT1 = 1 V`; `βM2 = 200 µA/V²`,
  `VT2 = -1 V`; `R = 4 kΩ`; `VγD1 = 1.2 V`, `VγD2 = 2.25 V`.
- **Se pide:** estados, `Vo` y consumos.
- **Respuesta oficial:** `M1` en corte, `M2` en saturación, `D1` conduce (`ID1 = 100 µA`),
  `D2` en corte; `Vo = 1.6 V`; `P(D1) = 0.12 mW`, `P(D2) = 0`, `P(R) = 0.04 mW`,
  `P(M1) = 0`, `P(M2) = 0.34 mW`; total `0.5 mW`; `P(VDD) = -0.5 mW`.
- **Netlist (transcrito):** `redes/UMA-DE3-04.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("1.2")),
                              "D2": ModeloDiodo("D2", kind="VGAMMA", vgamma=Fraction("2.25"))})
  ```
- **Respuesta del motor:** `D1 ON`, `D2 OFF`, `M1` en corte, `M2` en saturación;
  `ID1 = 100 µA`; `Vo = 1.6 V`; `P(D1) = 0.12 mW`, `P(D2) = 0`, `P(R) = 0.04 mW`, `P(M1) = 0`,
  `P(M2) = 0.34 mW`; `P(VDD)` absorbida `= −0.5 mW`. El estado `D1 ON, D2 ON` se refuta por
  lazo de fuentes (Vγ distintos en paralelo).
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (9 magnitudes y los estados; prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** el «total 0.5 mW» se excluye como suma de consumos: su igual por balance,
  `P(VDD)`, sí se contrasta.

---

## UMA-DE3-05

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 105 (enunciado) y pág. 109 (solución).
  Examen 13, problema 6.
- **Enunciado:** En el circuito de la Figura 2 se ha medido `IC = 470 µA` por `RC`:
  (a) probar que `Q` trabaja en saturación; (b) determinar la corriente por las demás ramas;
  (c) determinar `VO`, la potencia aportada por `VCC` y la consumida por `RE`.
- **Datos:** `VCC = 5 V`; `RC = 9 kΩ`; `RE = 1 kΩ`; `RB1 = 2 kΩ`; `RB2 = 2/3 kΩ`;
  `VBEsat = 0.63 V`; `β = 100`; `VCEsat = 0.2 V`; `IC = 470 µA` (medida).
- **Se pide:** saturación probada, `IB`, `IB1`, `IB2`, `IE`, `ICC`, `VO`, `P(VCC)`,
  `P(RE)`.
- **Respuesta oficial:** `Q` en saturación; `IB = 0.1 mA`; `IB1 = 1.9 mA`; `IB2 = 1.8 mA`;
  `IE = 0.57 mA`; `ICC = -2.37 mA`; `VO = 0.57 V`; `P(VCC) = -11.85 mW`;
  `P(RE) = 0.3249 mW`.
- **Netlist (transcrito):** `redes/UMA-DE3-05.net`.
- **Llamada al motor (2026-12-09):**
  ```python
  s = solve_piecewise_bjt(c, {"Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=F("0.63"),
                                                    vbe_sat=F("0.63"), vce_sat=F("0.2"))})
  s.estados; s.corriente("Q1.B"); s.corriente("R2"); s.corriente("R3"); s.corriente("Q1.E")
  s.corriente("V1"); s.v("e"); s.potencia_absorbida("V1"); s.potencia_absorbida("R4")
  ```
  El enunciado da `VBEsat` y no `VBEon`: se usa el mismo valor; con `VBEon = 0.7 V` el estado y
  las tensiones son los mismos (comprobado). `RB2 = 2/3 kΩ` entra como `{2k/3}`.
- **Respuesta del motor:** `Q1` SATURACION (único estado); `IC = 0.47 mA` (la medida, que el motor
  reproduce); `IB = 0.1 mA`; `IB1 = 1.9 mA`; `IB2 = 1.8 mA`; `IE = 0.57 mA`; `ICC = −2.37 mA`;
  `VO = 0.57 V`; `P(VCC) = −11.85 mW`; `P(RE) = 0.3249 mW`.
- **Tolerancia:** media unidad de la última cifra impresa.
- **Estado:** **coincide** (9 magnitudes y el estado)
- **Motivo/nota:** hasta el 2026-12-08, parcial: solo la calculadora de punto Q (`CI-CALC-bjt-q`),
  que no daba `IB1`, `IB2`, `ICC` ni las potencias. Desde el 2026-12-09, con `tramos_bjt`. Prueba:
  `tests/test_circuits_tramos_potencias_oficial.py`.

---

## UMA-DE3-06

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 111 (enunciado) y págs. 113-115 (solución).
  Examen 14 (ITIS 07/08 septiembre, Málaga 3-9-2008), problema 1.
- **Enunciado:** Circuito de la Figura 1b, realizado con BJT y MOSFET, que implementa el
  sistema digital de la 1a: (a) analizarlo y calcular `VA`, `VO` y el consumo de potencia
  para `Vi = VDD` y `Vi = 0 V`, justificando el estado de todos los semiconductores;
  (b) rango de `Vi` para el que el LED está iluminado (modelo tensión umbral del diodo).
- **Datos:** `VDD = 5 V`; `RC = 6 kΩ`; `RB = 10 kΩ`; `RD = 12 kΩ`;
  `VBEact = VBEon = VBEsat = 0.7 V`; `VCEsat = 0.2 V`; `βQ = 60`;
  `VTM1 = VTM2 = 1.5 V`; `βM1 = βM2 = 50 µA/V²`; `Vγ = 1.4 V`.
- **Se pide:** `VA`, `VO`, `P` en los dos casos de `Vi`; intervalo de iluminación del LED.
- **Respuesta oficial:** `Vi = VDD`: `VA = 0.2 V`, `VO = 5 V`, `P = 4 mW`;
  `Vi = 0 V`: `VA = 3.8 V`, `VO = 0 V`, `P = 1 mW`; (b) LED iluminado para
  `Vi < 0.8 V`.
- **Netlist (transcrito):** `redes/UMA-DE3-06.net` (caso `Vi = 5 V`).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("1.4")),
                              "Q1": ModeloBJTTramos("Q1", beta=60)})   # Vi = 5 V y Vi = 0 V
  ```
- **Respuesta del motor:** `Vi = VDD`: `Q1` en saturación, `VA = V(c) = 0.2 V`, `VO = 5 V`,
  `P = 4 mW`; `Vi = 0`: `Q1` en corte, LED ON, `VA = 3.8 V`, `VO = 0 V`, `P = 1 mW`.
  (b) (2026-12-09): `caracteristica_bjt(c, modelos, "V2", "c", 0, 5)` aparta `M1` y `M2` (sus
  D/S/B solo tocan `vo`, `vdd` y masa; la puerta no lleva corriente) y da, exactas, las rupturas
  `7/10` (Q entra en activa), `4/5` (el LED se apaga) y `5/6` (Q satura);
  `intervalos_con("D1", "ON") = ((0, 4/5),)`: LED iluminado para `Vi < 0.8 V`. La entrada se
  recorre en su dominio lógico `[0, VDD]`; la cifra oficial no tiene extremo inferior. Contraste
  con el circuito completo (MOS incluidos, OP no lineal) en el punto medio de cada tramo:
  coinciden 3 de 4; el tramo `[4/5, 5/6]` queda **sin contrastar** (el OP no resuelve la
  conmutación del CMOS con λ = 0) y así se declara.
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (desde el 2026-12-09; antes **parcial**: (b) no soportado)
- **Motivo/nota:** BJT a tramos, LED y MOS en el mismo circuito. Para el BJT en activa con MOS,
  el verificador del OP de CI-6 admite desde el 2026-12-08 la fuente controlada F. Prueba: `tests/test_circuits_mos_tramos_oficial.py`.

---

## UMA-DE3-07

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 111 (enunciado) y pág. 116 (solución).
  Examen 14, problema 2.
- **Enunciado:** En el circuito de la Figura 2: (a) calcular `Rx` sabiendo que `I = 1 mA`;
  (b) calcular y dibujar los equivalentes Thévenin y Norton desde los terminales
  `A(+)` y `B(-)`.
- **Datos:** `V2 = 7 V`; `R1 = 1 kΩ`; `R2 = 2 kΩ`; `R3 = 3 kΩ`; `I = 1 mA` (corriente
  por `R1`).
- **Se pide:** `Rx`; `ETH`, `RTH`, `IN`, `RN`.
- **Respuesta oficial:** `Rx = 1 kΩ`; `ETH = 4.5 V`; `RTH = RN = 15/14 kΩ ≈ 1.071 kΩ`;
  `IN = 4.2 mA`.
- **Netlist (transcrito):** `redes/UMA-DE3-07.net`, revisado con el PDF el 2026-12-09. La rama
  izquierda es un hilo por el que baja `I`, así que `I` es la corriente de `R1` de C a masa.
  `parse_spice` renombra `Rx`, que en el netlist es `R4`, con un **marcador** de 1 Ω: antes llevaba
  la cifra oficial, 1 kΩ.
- **Llamada al motor (2026-12-09):**
  ```python
  from academic_core.domain.circuits.circuits.inverso_tramos import Medida, despeja
  d = despeja(c, {}, ["R4"], [Medida.corriente("R1", "1E-3")])
  d.valores["R4"]
  resolver_dc(d.circuito, "THEVENIN", ("0", "B")).equivalente   # Vth, Rth
  resolver_dc(d.circuito, "NORTON", ("0", "B")).equivalente     # In, Rn
  ```
  La R incógnita se sustituye por una fuente de corriente incógnita (el sistema sigue siendo lineal)
  y luego `R = V/I`.
- **Respuesta del motor:** exacta: `Rx = 1000 Ω` (única solución); `ETH = 4.5 V`;
  `RTH = RN = 7500/7 Ω = 15/14 kΩ`; `IN = 4.2 mA`.
- **Tolerancia:** media unidad de la última cifra impresa; `RTH` también como fracción exacta.
- **Estado:** **coincide** (5 magnitudes)
- **Motivo/nota:** hasta el 2026-12-08, parcial: (a) era un diseño inverso que el motor no resolvía,
  y `Rx` se tomaba de la respuesta oficial para montar (b). Desde el 2026-12-09 (b) se resuelve sobre
  la `Rx` del motor. Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-08

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 117 (enunciado) y pág. 119 (solución).
  Examen 15 (ITIS 08/09 junio, Málaga 10-6-2009), problema 1.
- **Enunciado:** El circuito de la Figura 1 se ha probado en el laboratorio (tabla de
  medidas): (a) determinar `ID` e `I3`; (b) determinar las fuentes `V1` y `V2`;
  (c) calcular la potencia consumida e indicar qué elementos la proporcionan.
- **Datos:** `R1 = R2 = R4 = R5 = 1 kΩ`; `R3 = 2 kΩ`; `VAC = 2 V`, `VBC = 5 V`;
  diodo `D` con `Vγ = 0.7 V`.
- **Se pide:** `ID`, `I3`, `V1`, `V2` y la potencia consumida.
- **Respuesta oficial:** `ID = 0 A` (`VD = VAC - VBC = -3 V < Vγ`, diodo en corte);
  `I3 = -3 mA`; `V1 = 4 V`; `V2 = 10 V`; potencia consumida `80 mW`, aportada
  únicamente por `V2` (`P(V2) = -80 mW`; `P(V1) = 4 mW` consumida).
- **Netlist (transcrito, 2026-12-09):** `redes/UMA-DE3-08.net`. Figura 1 transcrita del PDF; `C`
  es la referencia. Diodo con ánodo en A y cátodo en B. `I3` va de D a E, como implica la
  solución con `I3 = (V1 − V2)/R3`.
- **Llamada al motor:**
  ```python
  d = despeja_fuentes(c, {"D1": ModeloDiodo("D1", vgamma=F("0.7"))}, ["V1", "V2"],
                      [Medida.tension("a", "0", 2), Medida.tension("b", "0", 5)])
  ```
- **Respuesta del motor:** exacta: diodo `OFF`; `ID = 0`; `I3 = −3 mA`; `V1 = 4 V`; `V2 = 10 V`;
  `P(V1) = 4 mW`; `P(V2) = −80 mW`; consumida 80 mW, aportada solo por `V2`. Única solución, sin
  estados indeterminados.
- **Tolerancia:** media unidad de la última cifra impresa.
- **Estado:** **coincide** (7 magnitudes, estado del diodo y quién aporta).
- **Motivo/nota:** antes del 2026-12-09, no soportado. Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-09

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 117 (enunciado) y págs. 120-121 (solución).
  Examen 15, problema 2.
- **Enunciado:** Niveles lógicos medidos del inversor RTL de la Figura 2(a) (tabla). Con dos
  inversores idénticos en la Figura 2(c): determinar `vo1` y `vo2` y justificar el estado de
  los semiconductores.
- **Datos:** `VCC = 3 V`; `VIH = 0.912 V`, `VIL = 0.622 V`, `VOH = 3 V`, `VOL = 0.1 V`;
  `Vin = 0 V`; `Vγ = 1.2 V`; `R = RB`; `RB = 5RC`.
- **Se pide:** `vo1` y `vo2`.
- **Respuesta oficial:** `vo1 ≈ 2.40 V`; `vo2 = VCEsat = VOL = 0.1 V`; `Q1` en corte,
  `Q2` en saturación y LED iluminado.
- **Netlist (transcrito, 2026-12-09):** `redes/UMA-DE3-09a.net` (inversor de la Figura 2(a), cuyos
  niveles se midieron) y `redes/UMA-DE3-09.net` (cadena de la Figura 2(c)/2.1: dos RTL y el LED
  con su `R`). `RC = 1 kΩ` y `RB = R = 5 kΩ`, porque el enunciado solo da `RB = 5·RC` y `R = RB`.
- **Llamada al motor:** `identifica_parametros` sobre la Figura 2(a) con los niveles medidos
  (`VIH`, `VIL`, `VOL`), como en DE3-02. Después, `solve_piecewise_bjt` sobre la cadena, con ese
  modelo para `Q1` y `Q2` («inversores idénticos») y el LED con `Vγ = 1.2 V`.
- **Respuesta del motor:** `Q1` CORTE, `Q2` SATURACION, LED ON (única combinación);
  `vo1 = 2.40314… V`; `vo2 = 0.1 V`.
- **Tolerancia:** media unidad de la última cifra impresa (`≈ 2.40`).
- **Estado:** **coincide** (2 magnitudes y los estados).
- **Motivo/nota:** antes del 2026-12-09, no soportado (sin netlist ni modelo). Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-10

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 117 (enunciado) y pág. 122 (solución).
  Examen 15, problema 3.
- **Enunciado:** Circuito NMOS de la Figura 3: (a) para `Vi = 7 V`, `vo`, corriente
  suministrada por `VDD` y potencia disipada en `MN`; (b) para `Vi = 0 V`, `vo`, corriente
  de `VDD` y potencia disipada en `RD`; justificando el estado de los semiconductores.
- **Datos:** `VDD = 7 V`; `βMN = 100 µA/V²`; `VTN = 1 V`; `RD = 10 kΩ`; `RG = 1 MΩ`;
  `Vγ = 1.2 V`.
- **Se pide:** (a) `vo`, `IDD`, `P(MN)`; (b) `vo`, `IDD`, `P(RD)`.
- **Respuesta oficial:** (a) `vo = 0.88 V`; `IDD = -0.491 mA`; `P(MN) = 3.44 mW`.
  (b) `vo = 5.8 V`; `IDD = 0`; `P(RD) = 0`.
- **Netlist (transcrito):** `redes/UMA-DE3-10.net` (caso `Vi = 7 V`).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("1.2"))})   # Vi = 7 V y Vi = 0 V
  ```
- **Respuesta del motor:** (a) LED ON, `MN` en triodo, `vo = 0.88445 V`,
  `IDD = corriente("V1") = −0.49156 mA`, `P(MN) = 0.4348 mW` (`I_D·V_DS`);
  `potencia_entregada("V1") = 3.4409 mW`. (b) `vo = 5.8 V`, `IDD = 0`, `P(RD) = 0`; el estado
  LED OFF queda sin resolver (nodo flotante: `MN` en corte y LED abierto) y se avisa.
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **discrepa** (4 magnitudes coinciden; `IDD (a)` y `P(MN) (a)` no)
- **Motivo/nota:** `IDD = −0.491 mA` impreso frente a −0.49156 mA: la solución parece truncar
  (redondeado, −0.492). `P(MN) = 3.44 mW` impreso coincide con la potencia que entrega `VDD`
  (7 V × 0.4916 mA), no con la que disipa `MN`. **Revisado en el PDF el 2026-12-09** (pág. 122):
  la solución escribe `PMN = 0.88 V × 0.491 mA = 3.44 mW`, pero ese producto da 0.432 mW. Es un
  error aritmético de la solución; el motor da 0.435 mW porque usa `VDS = 0.885 V`. Queda como
  discrepancia (`xfail` estricto en `tests/test_circuits_mos_tramos_oficial.py`), no se ajusta.

---

## UMA-DE3-11

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 123 (enunciado) y págs. 125-126 (solución).
  Examen 16 (ITIS 08/09 septiembre, Málaga 2-9-2009), problema 1.
- **Enunciado:** Se desea `vo = 1.7 V` en el circuito de la Figura 1. Analizarlo y
  determinar, justificando: (a) la tensión de entrada `vi`; (b) la potencia aportada por
  cada fuente (`VCC` y `vi`); (c) la potencia consumida por el diodo `D` y por el
  transistor `Q`.
- **Datos:** `VCC = 5 V`; `RC = 1.1 kΩ`; `RB = 10 kΩ`; `RL = 1 kΩ`;
  `RB1 = RB2 = 100 kΩ`; `Vγ = 0.7 V`; `VBEact = VBEon = VBEsat = 0.7 V`;
  `VCEsat = 0.2 V`; `β = 100`; `vo = 1.7 V`.
- **Se pide:** `vi`, `P(VCC)`, `P(vi)`, `P(D)`, `P(Q)`.
- **Respuesta oficial:** `vi = 0.9 V`; `P(VCC) = -15.205 mW` (aportada);
  `P(vi) = 9.9 µW` (consumida); `P(D) = 0.7 mW`; `P(Q) = 3.414 mW`.
- **Netlist (transcrito, 2026-12-09):** `redes/UMA-DE3-11.net`. Figura 1 transcrita del PDF;
  `parse_spice` renombra `RB`, `RC`…, así que el netlist usa `R1`–`R5` con la correspondencia en
  su cabecera. `vi` (`V2`) lleva 0 como marcador.
- **Llamada al motor:**
  ```python
  d = despeja_fuentes(c, {"D1": ModeloDiodo("D1", vgamma=F("0.7")),
                          "Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=F("0.7"), vce_sat=F("0.2"))},
                      ["V2"], [Medida.tension("o", "0", "1.7")])
  ```
- **Respuesta del motor:** exacta: D ON, Q ACTIVA (única solución); `vi = 0.9 V`;
  `P(VCC) = −15.205 mW`; `P(D) = 0.7 mW`; `P(Q) = 3.414 mW`; `P(vi) = 10.8 µW`.
- **Tolerancia:** media unidad de la última cifra impresa.
- **Estado:** **discrepa**: 4 magnitudes y los estados coinciden; `P(vi)` no.
- **Motivo/nota:** `P(vi) = 9.9 µW` impreso. La solución calcula
  `Ii = IRB1 − (IB + IRB2) = 0.041 − (0.02 + 0.009)` mA y escribe 0.011 mA, cuando la resta da
  0.012 mA (0.9 V × 0.012 mA = 10.8 µW, lo que da el motor). Es un error aritmético de la
  solución; queda como discrepancia (`xfail` estricto), no se ajusta. Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-DE3-12

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 123 (enunciado) y págs. 127-128 (solución).
  Examen 16, problema 2.
- **Enunciado:** En el circuito de la Figura 2, calcular `Vo` y el consumo de potencia para
  `Vi = 5 V` y `Vi = 0 V`, probando en cada caso el estado de conducción de todos los
  semiconductores (modelo tensión umbral para el LED).
- **Datos:** `VDD = 5 V`; `βMn = 75 µA/V²`, `VTn = 1 V`; `βMp = 20 µA/V²`,
  `VTp = 1.5 V`; `R = 100 kΩ`; `Vγ = 1.25 V`.
- **Se pide:** `Vo` y `P` con `Vi = 5 V` y con `Vi = 0 V`.
- **Respuesta oficial:** `Vi = 0 V`: `Vo = 4.5 V`, `P = 162.5 µW`; `Vi = 5 V`:
  `Vo = 0 V`, `P = 0`.
- **Netlist (transcrito):** `redes/UMA-DE3-12.net` (caso `Vi = 0 V`).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("1.25"))})
  # Vi = 0 V y Vi = 5 V
  ```
- **Respuesta del motor:** `Vi = 0 V`: LED ON, `Vo = 4.5 V`, `P = 162.5 µW`; `Vi = 5 V`: LED OFF,
  `Vo = 0 V`, `P = 0`.
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** el caso `Vi = 5 V` (corriente y potencia nulas) también sale.
