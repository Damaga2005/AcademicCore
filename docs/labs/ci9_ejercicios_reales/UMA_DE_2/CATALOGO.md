# CI-9 · UMA DE · Catálogo de casos (exámenes 7 a 11)

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)**, R. Navas-González,
Dpto. de Electrónica, Universidad de Málaga.
PDF: `31_DE_uma_examenes.pdf` (128 páginas). Las páginas citadas son las del **PDF**.
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.

Esta pasada cubre los **exámenes 7 a 11** (págs. 61-98). La pasada anterior (exámenes 1-6, con
UMA-01 a UMA-10) está en `../UMA_DE/CATALOGO.md`; aquí se continúa la numeración con UMA-11 en
adelante y se añade UMA-21 como **revisión** de UMA-05a. Fecha de la pasada: 2026-12-07, con
reejecución el 2026-12-08 tras los arreglos del motor del 2026-12-07 (rd del diodo en inversa y
sellado del OP con potencia nula).

Convenio de signos: en SPICE la `M` del PMOS lleva `VTO` negativo (p. ej. `-1`) y el motor
trabaja con la magnitud (desde el 2026-12-08, con el umbral normalizado a la polaridad: `−VTO`, que es la magnitud en los de acumulación y ≤ 0 en los de vaciamiento); el enunciado da `VTP = 1 V`. Los diodos a tramos no se escriben como
`.model` SPICE: el netlist transcribe el elemento `D` y el modelo (`Vγ`, ideal) se pasa aparte
como `ModeloDiodo`. Los modelos `DG`/`QP` de los ejercicios con modelo a tramos se dejan **sin
declarar** a propósito: declararlos obligaría a inventar `Is`, que el enunciado no da.

En los fragmentos de código, `c` es el `Circuit` que devuelve
`parse_spice(open("redes/<id>.net").read())` salvo donde el fragmento incluya esa línea.

---

## UMA-11

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 61 (enunciado) y págs. 63-66 (solución).
  Examen ordinario, ITIG, curso 04/05 (17-6-2005), problema 1.
- **Enunciado:** Para la puerta NOR de la Figura 1(a) (diodos + BJT) y su característica
  `vo(va)` con `vb = 0` (Figura 1(b)): definir y obtener niveles lógicos y margen de ruido,
  ancho de la transición y excursión lógica, consumo estático, y comparar con una puerta
  ideal. Diodos con modelo tensión umbral.
- **Datos:** `VCC = 5 V`; `RC = 2 kΩ`; `RB1 = 1.8 kΩ`; `RB2 = 1.2 kΩ`; `β = 100`;
  `VBEact = VBEon = VBEsat = 0.7 V`; `VCEsat = 0.2 V`; `Vγ = 0.7 V` (Da y Db).
- **Se pide:** `VOH, VOL, VIL, VIH`; `NML, NMH, NM`; `TW`; `LS`; `PCC`.
- **Respuesta oficial:** `VOH = 5 V`; `VOL = 0.2 V`; `VIL = 2.45 V`; `VIH = 2.49 V`;
  `NML = 2.25 V`; `NMH = 2.51 V`; `NM = 2.25 V`; `TW = 0.04 V`; `LS = 4.8 V`;
  `PCC = 12 mW`.
- **Netlist (transcrito):** `redes/UMA-11.net` (D1/D2 con `Vγ = 0.7 V`; Q1 a tramos).
- **Llamada al motor (2026-12-08):**
  ```python
  m = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("0.7")),
       "D2": ModeloDiodo("D2", kind="VGAMMA", vgamma=Fraction("0.7")),
       "Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=Fraction("0.7"), vce_sat=Fraction("0.2"))}
  n = niveles_logicos(caracteristica_bjt(c, m, "V2", "c", 0, 5))
  ```
- **Respuesta del motor:** `VOH = 5`; `VOL = 0.2`; `VIL = 2.45`; `VIH = 2.4932`;
  `NML = 2.25`; `NMH = 2.5068`; `NM = 2.25`; `TW = 0.0432`; `LS = 4.8` (V, exactos).
  `PCC`: el motor no lo calcula.
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (10 magnitudes, `PCC` incluido desde el 2026-12-09)
- **Motivo/nota:** la solución redondea a dos decimales (`2.49`, `2.51`, `0.04`). `PCC`: la
  solución (pág. 64, c) define el consumo estático como la potencia que aporta `VCC` con la salida a
  0 lógico (`PCC = VCC·IC`, `IC = 2.4 mA`). El motor lo da con
  `consumo_estatico(c, M, "V1", "V2", niveles).entrada_alta` = 12 mW exactos. Hasta el 2026-12-08
  no se ajustó, porque la definición no se había podido identificar (la media daría 6 mW).
  Prueba: `tests/test_circuits_tramos_bjt_oficial.py`.

---

## UMA-12

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 71 (enunciado) y págs. 73-74 (solución).
  Examen de 21-9-2005, ITIG, curso 04/05, problema 1.
- **Enunciado:** Inversor RTL del que se conocen `NMH = 4·NML`, `TW = 0.29 V`, `LS = 2.9 V`
  y `RBB/RC = 5`. Determinar (a) niveles lógicos y `NM`; (b) `VBEon`, `VCEsat` y `β` del
  modelo del BJT; (c) `RC` para un consumo estático de 3 mW.
- **Datos:** `VCC = 3 V`; `RBB/RC = 5`; `NMH = 4·NML`; `TW = 0.29 V`; `LS = 2.9 V`.
- **Se pide:** `VOH, VOL, VIL, VIH, NM`; `VBEon, VCEsat, β`; `RC` para `PCC = 3 mW`.
- **Respuesta oficial:** `VOH = 3 V`; `VOL = 0.1 V`; `VIL = 0.622 V`; `VIH = 0.912 V`;
  `NM = 0.522 V`; `VBEon = 0.622 V`; `VCEsat = 0.1 V`; `β = 50`; `RC = 2.9 kΩ`.
- **Netlist (transcrito):** `redes/UMA-12.net` (simbólico: el enunciado solo da la relación
  `RBB/RC = 5`; se elige `RC = 1 kΩ`, `RBB = 5 kΩ`, con el BJT a tramos sin modelo).
- **Llamada al motor (2026-12-09):**
  ```python
  from academic_core.domain.circuits.circuits.inverso_tramos import (
      Incognita, Objetivo, identifica_parametros)
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos
  r = identifica_parametros(
      c, {"Q1": ModeloBJTTramos("Q1", beta=100)}, "V2", "c", 0, 3,
      [Incognita("Q1", "beta"), Incognita("Q1", "vbe_on"), Incognita("Q1", "vce_sat")],
      [Objetivo.relacion("nmh", "nml", 4), Objetivo.igual("tw", "0.29"),
       Objetivo.igual("ls", "2.9")])
  r.valores; r.niveles.voh; r.niveles.vol; r.niveles.vil; r.niveles.vih; r.niveles.nm
  ```
  El valor inicial de Newton es el modelo por omisión (β = 100, `VBEon = 0.7 V`,
  `VCEsat = 0.2 V`); desde β = 20, 0.5 V y 0.3 V sale lo mismo. Barrido de la entrada:
  `[0, VCC]`.
- **Respuesta del motor:** exacta (residuos nulos): `β = 50`; `VBEon = 311/500 = 0.622 V`;
  `VCEsat = 1/10 V`; `VOH = 3 V`; `VOL = 0.1 V`; `VIL = 0.622 V`; `VIH = 114/125 = 0.912 V`;
  `NM = 261/500 = 0.522 V`. No se prueba que la solución sea única (`unicidad_probada = False`).
  Antes del 2026-12-09: `corre` lanzaba `InvalidCircuitError` (BJT sin `Is`).
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (9 magnitudes: (a), (b) y, desde el 2026-12-09, (c))
- **Motivo/nota:** (c) `RC` para un consumo estático de 3 mW. La solución (pág. 74) lo define como
  la potencia que aporta `VCC` con la salida a 0 lógico. El motor resuelve
  `identifica_parametros(c, r.modelos, …, [Incognita("R1", proporcionales=("R2",))],
  [Objetivo.igual("consumo_entrada_alta", "3E-3")], alimentacion="V1")`, que conserva
  `RBB/RC = 5`, y da `RC = 2900 Ω` exactos. El netlist fija `RC = 1 kΩ` y `RBB = 5 kΩ` porque el enunciado solo da el cociente. Que
  (a) y (b) no dependen de esa escala se prueba aparte (`RC = 7 kΩ`, `RBB = 35 kΩ` da lo mismo).
  Prueba: `tests/test_circuits_inverso_oficial.py`.

---

## UMA-13

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 71 (enunciado) y pág. 76 (solución).
  Examen de 21-9-2005, ITIG, curso 04/05, problema 3(a).
- **Enunciado:** Calcular la tensión de salida `Vo` y el consumo de potencia de la puerta
  NMOS de la Figura 3(a) (NOR de dos entradas construida solo con transistores de
  enriquecimiento) cuando las entradas son `Va = Vb = 0 V`.
- **Datos:** `VDD = 10 V`; `VTMA = VTMB = VTMt = 2 V`;
  `βMa = βMb = βMt = 0.05 mA/V²`; `Va = Vb = 0 V`.
- **Se pide:** `Vo` y consumo de potencia.
- **Respuesta oficial:** `VO = 8 V`; potencia consumida nula (no circula corriente por
  ningún elemento).
- **Netlist (transcrito):** `redes/UMA-13.net`.
- **Llamada al motor:**
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
  c, inf = parse_spice(open("redes/UMA-13.net").read())
  r = corre(c, Analisis("OP"))
  r.puntos["vo"]; r.medidas["potencias"]["V1"]
  ```
- **Respuesta del motor:** `V(vo) = 7.9999999913686305953553556715479536356018070098635 V`;
  `P(V1) = 0E-93 W` (potencia de VDD); `P(M1) = 3.7E-21 W`, `P(M2) = P(M3) = 0 W`.
- **Tolerancia:** 1·10⁻⁶ relativa: el punto de operación no lineal se obtiene por Newton con
  parada numérica (el valor exacto es `Vo = VDD − VT = 8 V`).
- **Estado:** **coincide**
- **Motivo/nota:** el error relativo de `Vo` es 1.1·10⁻⁹ y la potencia es nula dentro de la
  precisión del motor. Es el único caso del rango 7-11 que el motor resuelve entero.

---

## UMA-14

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 71 (enunciado) y págs. 76-77 (solución).
  Examen de 21-9-2005, ITIG, curso 04/05, problema 3(b).
- **Enunciado:** Misma puerta NOR NMOS pero con carga de empobrecimiento; calcular `Vo` y el
  consumo para `Va = Vb = 5 V`, verificando las zonas de trabajo.
- **Datos:** `VDD = 5 V`; `VTMA = VTMB = 2 V`; `βMa = βMb = 0.05 mA/V²`;
  `VTMt = -2 V`; `βMt = 0.05 mA/V²`; `Va = Vb = 5 V`.
- **Se pide:** `Vo` y consumo de potencia.
- **Respuesta oficial:** `VO = (3 − √7) V ≈ 0.354 V`; `PDD = 500 µW`.
- **Netlist (transcrito):** `redes/UMA-14.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos_bjt import solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {})   # solo MOS; la carga entra con Vto = −2 V
  s.v("vo"); s.potencia_entregada("V1")
  ```
- **Respuesta del motor:** `VO = 0.35424868893541 V` (coincide con `3 − √7` a 1e-20);
  `PDD = 500 µW`. ngspice 42: `v(vo) = 0.3542487`, `i(v1) = −100 µA`.
- **Tolerancia:** `0.354` a media unidad de su última cifra; la forma cerrada `3 − √7`, a 1e-20
  (Newton en `Decimal` de 50 cifras).
- **Estado:** **coincide** (prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** el motor no da la forma con radicales: se compara su número con la expresión
  impresa. La calculadora de inversor (`inversor_mos`) sigue exigiendo `Vtl > 0`; no se ha
  cambiado.

---

## UMA-15

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 79 (enunciado) y págs. 81-82 (solución).
  Examen ordinario, ITIG, curso 05/06 (23-6-2006), problema 1.
- **Enunciado:** Inversor RTL con una resistencia `RL` conectada a la salida. Obtener la
  expresión analítica de la característica de transferencia `vo(vi)` y representarla en los
  tramos en que Q está en corte y en saturación.
- **Datos:** `VCC = 5 V`; `RB1 = RB2 = 100 kΩ`; `RC = RL = 200 kΩ`; `β = 100`;
  `VBEon = 0.7 V`; `VCEsat = 0.2 V`.
- **Se pide:** `vo(vi)` analítica en corte y saturación.
- **Respuesta oficial:** corte (`vi ≤ 2·VBEon = 1.4 V`): `vo = 2.5 V`;
  saturación (`vi ≥ 1.423 V`): `vo = VCEsat = 0.2 V`.
- **Netlist (transcrito):** `redes/UMA-15.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  car = caracteristica_bjt(c, {"Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=Fraction("0.7"),
                                                     vce_sat=Fraction("0.2"))}, "V2", "c", 0, 5)
  car.tramos; car.intervalos_con("Q1", "CORTE"); car.tramo_de({"Q1": "SATURACION"})
  ```
- **Respuesta del motor:** corte en `[0, 1.4]` con `vo = 2.5` (pendiente 0); activa en
  `[1.4, 1.423]` con `vo = −100·vi + 142.5`; saturación en `[1.423, 5]` con `vo = 0.2`
  (pendiente 0). Exacto.
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (prueba: `tests/test_circuits_tramos_bjt_oficial.py`)
- **Motivo/nota:** la «expresión analítica» de cada región la da el motor como pendiente y
  ordenada exactas de cada tramo (`TramoBJT`). El barrido `[0, VCC]` lo elige la prueba.

---

## UMA-16

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 79 (enunciado) y págs. 83-85 (solución).
  Examen ordinario, ITIG, curso 05/06 (23-6-2006), problema 2.
- **Enunciado:** Puerta NOR formada por una etapa OR de diodos (`DA`, `DB`, `RG`) y un
  inversor NMOS con carga de enriquecimiento. Determinar `vo` para las cuatro combinaciones
  de `vA vB` verificando estados, e indicar la función lógica. Diodos con modelo tensión
  umbral.
- **Datos:** `VDD = 5 V`; `βt = 25 µA/V²`; `VTt = 1 V`; `βb = 200 µA/V²`; `VTb = 0.3 V`;
  `RG = 10 kΩ`; `Vγ = 0.7 V`.
- **Se pide:** tabla `vo(vA, vB)` para `00, 01, 10, 11` y función lógica.
- **Respuesta oficial:** `00 → vo = 4 V`; `01, 10, 11 → vo = 0.23 V`; función **NOR**.
- **Netlist (transcrito):** `redes/UMA-16.net` (`vA = vB = 0 V`; la tabla se recorre con las
  cuatro combinaciones).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("0.7")),
                              "D2": ModeloDiodo("D2", kind="VGAMMA", vgamma=Fraction("0.7"))})
  # las cuatro combinaciones: V2/V3 a 0 o 5 V
  ```
- **Respuesta del motor:** `00 → vo = 3.99999999568 V` (`D1, D2 OFF`; `M2` en corte);
  `01, 10, 11 → vo = 0.22876 V` (`M2` en triodo). En `11` dos estados valen (`D1 ON/D2 OFF` y
  `D1 OFF/D2 ON`, misma salida): `alternativas = 1`. Función lógica (2026-12-09):
  `tabla_verdad(c, modelos, ["V2", "V3"], "vo", 0, 5).funcion = "NOR"` (bits `1, 0, 0, 0`;
  lectura en lógica positiva con los dos niveles de salida, el criterio de la solución; en `11`
  el otro estado consistente da el mismo bit).
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (desde el 2026-12-09; antes **parcial**: «función NOR» no soportada)
- **Motivo/nota:** el valor de `00` lleva un error de Newton de 4·10⁻⁹ V: `M1` está en
  saturación con corriente nula, donde la ley cuadrática es plana. Prueba: `tests/test_circuits_mos_tramos_oficial.py`.

---

## UMA-17

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 87 (enunciado) y pág. 89 (solución).
  Examen extraordinario, ITIG, curso 05/06 (6-9-2006), problema 2.
- **Enunciado:** Mismo inversor RTL con `RL` que UMA-15; obtener la expresión analítica de
  `vo(vi)` y el intervalo de `vi` en que Q trabaja en activa.
- **Datos:** `VCC = 5 V`; `RB1 = RB2 = 100 kΩ`; `RC = RL = 200 kΩ`; `β = 100`;
  `VBEon = 0.7 V`; `VCEsat = 0.2 V`.
- **Se pide:** `vo(vi)` y rango de `vi` para Q en activa.
- **Respuesta oficial:** activa para `1.4 V ≤ vi ≤ 1.423 V`, con
  `vo = −100·vi + 142.5 V`; en los extremos `vo = 2.5 V` y `vo = 0.2 V` (los tramos de
  corte y saturación de UMA-15).
- **Netlist (transcrito):** el mismo circuito que `redes/UMA-15.net` (se copia en
  `redes/UMA-17.net`).
- **Llamada al motor (2026-12-08):** la de UMA-15 con `redes/UMA-17.net`, y
  `car.intervalos_con("Q1", "ACTIVA")`, `car.tramo_de({"Q1": "ACTIVA"})`.
- **Respuesta del motor:** activa en `[1.4, 1.423]` (un único intervalo), con
  `vo = −100·vi + 142.5`.
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (prueba: `tests/test_circuits_tramos_bjt_oficial.py`)
- **Motivo/nota:** se mantiene aparte de UMA-15 porque pide además el intervalo de activa.

---

## UMA-18

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 87 (enunciado) y págs. 90-92 (solución).
  Examen extraordinario, ITIG, curso 05/06 (6-9-2006), problema 3.
- **Enunciado:** Puerta NOR formada por la etapa OR de diodos (`DA`, `DB`, `RG`) y un
  inversor con carga PMOS (`Mt`) y excitador NMOS (`Mb`). Determinar `vo` para las cuatro
  combinaciones de `vA vB`, verificando estados, e indicar la función lógica.
- **Datos:** `VDD = 5 V`; `βt = 25 µA/V²`; `VTt = 1 V`; `βb = 200 µA/V²`; `VTb = 0.3 V`;
  `RG = 10 kΩ`; `Vγ = 0.7 V`.
- **Se pide:** tabla `vo(vA, vB)` para `00, 01, 10, 11` y función lógica.
- **Respuesta oficial:** `00 → vo = 4 V`; `01, 10, 11 → vo = 0.23 V`; función **NOR**.
- **Netlist (transcrito):** `redes/UMA-18.net` (`vA = vB = 0 V`).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo(...), "D2": ModeloDiodo(...)}   # Vγ = 0.7 V)
  ```
- **Respuesta del motor:** la misma tabla que UMA-16 (`4 V`; `0.22876 V` en `01, 10, 11`);
  `tabla_verdad` da **NOR** (2026-12-09).
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (desde el 2026-12-09; antes **parcial**: «función NOR» no soportada)
- **Motivo/nota:** carga PMOS en diodo. Prueba: `tests/test_circuits_mos_tramos_oficial.py`.

---

## UMA-19

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 93 (enunciado) y págs. 95-96 (solución).
  Examen ITIS, curso 06/07, junio (13-6-2007), problema 5.
- **Enunciado:** Inversor CMOS con un LED (modelo tensión umbral) y una resistencia en serie
  desde `VDD` hasta la salida. Calcular `Vo` y el consumo para `Vi = 5 V` y `Vi = 0 V`,
  probando en cada caso el estado de los dispositivos.
- **Datos:** `VDD = 5 V`; `Vγ(LED) = 1.25 V`; `βMn = 20 µA/V²`; `VTn = 1.5 V`;
  `βMp = 75 µA/V²`; `VTp = 1 V`; `R = 100 kΩ`.
- **Se pide:** `Vo` y consumo para `Vi = 5 V` y `Vi = 0 V`.
- **Respuesta oficial:** `Vi = 5 V → Vo = 0.5 V, P = 162.5 µW`;
  `Vi = 0 V → Vo = 5 V, P = 0`.
- **Netlist (transcrito):** `redes/UMA-19.net` (`Vi = 5 V`).
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("1.25"))})   # Vi = 5 V y Vi = 0 V
  ```
- **Respuesta del motor:** `Vi = 5 V`: LED ON, `Vo = 0.5 V`, `P = 162.5 µW`; `Vi = 0 V`: LED OFF,
  `Vo = 5 V`, `P = 0`.
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** el LED con modelo `Vγ` se enumera y los MOS van por el OP no lineal en cada
  estado (`tramos_bjt`, 2026-12-08).

---

## UMA-20

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 93 (enunciado) y págs. 97-98 (solución).
  Examen ITIS, curso 06/07, junio (13-6-2007), problema 6.
- **Enunciado:** Inversor con BJT y diodo `Ds`. (a) Rango de `vi` con `Ds` en conducción y
  Q en activa; (b) `vo` y potencia aportada por `VCC`.
- **Datos:** `RB = 0.1 MΩ`; `VCC = 5 V`; `VBEact = VBEon = VBEsat = 0.7 V`; `β = 100`;
  `VCEsat = 0.2 V`; `Vγ(Ds) = 0.4 V`; `RC = 10 kΩ`.
- **Se pide:** rango de `vi`; `vo`; `P(VCC)`.
- **Respuesta oficial:** `vi ≥ 1.17 V`; `vo = 0.3 V`; `P(VCC) = 2.35 mW`
  (la solución imprime «2,35mA»; dimensionalmente es potencia: `5 V × 0.47 mA`).
- **Netlist (transcrito):** `redes/UMA-20.net` (`vi = 2 V`; D1 = Ds entre base y colector).
- **Llamada al motor (2026-12-08):**
  ```python
  m = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("0.4")),
       "Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=Fraction("0.7"), vce_sat=Fraction("0.2"))}
  caracteristica_bjt(c, m, "V2", "c", 0, 5).intervalos_con({"D1": "ON", "Q1": "ACTIVA"})  # (a)
  s = solve_piecewise_bjt(c, m); s.v("c"); s.potencia_entregada("V1")                      # (b)
  ```
- **Respuesta del motor:** (a) `[1.17, 5]` (un intervalo hasta el final del barrido);
  (b) `D1 ON, Q1 ACTIVA`, `vo = 0.3 V`, `P(VCC) = 2.35 mW`.
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (prueba: `tests/test_circuits_tramos_bjt_oficial.py`)
- **Motivo/nota:** «vi ≥ 1.17 V» se contrasta en el extremo inferior; que siga valiendo por
  encima de `VCC = 5 V` (fin del barrido que elige la prueba) no se comprueba.

---

## UMA-21 (revisión)

- **Fuente:** revisión del caso UMA-05a de `../UMA_DE/CATALOGO.md` (Examen II 03/04,
  pág. 27, problema 2, `VI = 0 V`).
- **Enunciado (del caso original):** Inversor CMOS; calcular `vo` y potencia de `VDD` para
  `VI = 0 V` (apartado a de UMA-05), verificando las zonas de trabajo.
- **Datos:** `VDD = 5 V`; `βN = 64 µA/V²`; `βP = 15 µA/V²`; `VTN = VTP = 1 V`;
  `RG = 1 MΩ` (puerta del PMOS a masa); `VI = 0 V`.
- **Se pide:** `vo` y `P(VDD)`.
- **Respuesta oficial:** `vo = 5 V`; `P = 0 W`.
- **Netlist (transcrito):** `redes/UMA-21.net` (idéntico a `../UMA_DE/redes/UMA-05a.net`).
- **Llamada al motor:**
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
  c, inf = parse_spice(open("redes/UMA-21.net").read())
  r = corre(c, Analisis("OP"))
  r.puntos["vo"]; r.medidas["potencias"]["V1"]
  ```
- **Respuesta del motor:** `V(vo) = 5.0000000000000000000000000000000941900575111922822 V`;
  `P(V1) = 0E-88 W`; `P(M1) = 5.3E-67 W`; `P(M2) = P(R1) = 0 W`.
- **Tolerancia:** 1·10⁻⁶ relativa (Newton; el punto tiene corriente nula y la potencia es
  exactamente cero).
- **Estado:** **coincide** (revisión)
- **Motivo/nota:** el 2026-12-07 se corrigió el sellado del OP con potencia nula. Antes, este
  caso abortaba con `InvarianteRota` (balance `5.32E-67 W` frente a bruto `0`); ahora el OP
  se sella y da `vo = 5 V`, `P = 0`. Revisa a la baja el estado «parcial» de UMA-05 en el
  catálogo anterior: los dos puntos (`VI = 0 V` y `VI = 5 V`) coinciden ya con la solución
  oficial.

---

## Resumen del catálogo

(Tabla sincronizada el 2026-12-11 con el estado de cada ficha; antes conservaba los estados de la pasada inicial.)

| Id | Examen | Problema | Estado |
|---|---|---|---|
| UMA-11 | 7 | P1 | **coincide** |
| UMA-12 | 8 | P1 | **coincide** |
| UMA-13 | 8 | P3(a) | **coincide** |
| UMA-14 | 8 | P3(b) | **coincide** |
| UMA-15 | 9 | P1 | **coincide** |
| UMA-16 | 9 | P2 | **coincide** |
| UMA-17 | 10 | P2 | **coincide** |
| UMA-18 | 10 | P3 | **coincide** |
| UMA-19 | 11 | P5 | **coincide** |
| UMA-20 | 11 | P6 | **coincide** |
| UMA-21 | (revisión de UMA-05a) | — | **coincide** |