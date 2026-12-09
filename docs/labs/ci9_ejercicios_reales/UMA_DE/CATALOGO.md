# CI-9 · UMA DE · Catálogo de casos

Colección: **Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)**, R. Navas-González,
Dpto. de Electrónica, Universidad de Málaga.
PDF: `31_DE_uma_examenes.pdf` (128 páginas). Las páginas citadas son las del **PDF**.
Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.

Fecha de esta pasada: 2026-12-07. Se han intentado **10 casos** (máximo permitido en esta
pasada: 15). La pasada se detiene aquí para dejar las redes y los resultados verificados;
el resto de la colección queda indexado en `INFORME.md`.

Convenio de signos: en SPICE la `M` del PMOS lleva `VTO` negativo (p. ej. `-1`) y el motor
trabaja con la magnitud (desde el 2026-12-08, con el umbral normalizado a la polaridad: `−VTO`, que es la magnitud en los de acumulación y ≤ 0 en los de vaciamiento); el enunciado da `VTP = 1 V`. Los diodos a tramos no se escriben como
`.model` SPICE: el netlist transcribe el elemento `D` y el modelo (`Vγ`, `RD`, ideal) se pasa
aparte como `ModeloDiodo`.

En los fragmentos de código, `c` es el `Circuit` que devuelve
`parse_spice(open("redes/<id>.net").read())` salvo donde el fragmento incluya esa línea.

---

## UMA-01

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 11 (enunciado) y pág. 13 (solución).
  Examen ordinario, ITIG, curso 02/03 (13-6-2003), problema 1.
- **Enunciado:** En el circuito de la Figura 1 el transistor bipolar Q trabaja en activa.
  Justificar el estado de todos los semiconductores, calcular I y V de cada elemento, y
  obtener `vo` y la potencia de VCC.
- **Datos:** `VCC = 10 V`; `RC = 10 kΩ`; `RB1 = RB2 = 1 MΩ`; `β = 100`;
  `VBEact = VBEon = VBEsat = 0.7 V`; `VCEsat = 0.2 V`; diodos DB y DE con modelo tensión
  umbral `Vγ = 0.7 V`.
- **Se pide:** estado de Q, DB y DE; corrientes y tensiones de todos los elementos; `vo`;
  potencia aportada por VCC.
- **Respuesta oficial:** Q en activa y DB y DE conduciendo.
  `IB = IDB = 5.8 µA`; `IDE = 585.8 µA`; `VBE = 0.7 V`; `IC = 580 µA`;
  `IRC = 580 µA`; `VRC = 5.8 V`; `VCE = 3.5 V`; `VRB1 = 7.9 V`;
  `IRB1 = 7.9 µA`; `VRB2 = 2.1 V`; `IRB2 = 2.1 µA`; `ICC = 587.9 µA`;
  `vo = 4.2 V`; `P(VCC) = 5.879 mW`.
- **Netlist (transcrito):** `redes/UMA-01.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=Fraction("0.7")),
                              "D2": ModeloDiodo("D2", kind="VGAMMA", vgamma=Fraction("0.7")),
                              "Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=Fraction("0.7"),
                                                    vce_sat=Fraction("0.2"))})
  ```
- **Respuesta del motor:** estados `D1 ON, D2 ON, Q1 ACTIVA` (sin alternativas).
  `IB = IDB = 5.8 µA`; `IDE = 585.8 µA`; `VBE = 0.7 V`; `IC = IRC = 580 µA`; `VRC = 5.8 V`;
  `VCE = 3.5 V`; `VRB1 = 7.9 V`; `IRB1 = 7.9 µA`; `VRB2 = 2.1 V`; `IRB2 = 2.1 µA`;
  `ICC = 587.9 µA`; `vo = 4.2 V`; `P(VCC) = 5.879 mW` (exactos).
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (15 magnitudes y los estados; prueba: `tests/test_circuits_tramos_bjt_oficial.py`)
- **Motivo/nota:** antes (2026-12-07) era «no soportado»: el resolutor a tramos solo admitía
  diodos y el no lineal exige Ebers-Moll. El 2026-12-08 se añadió `tramos_bjt` (BJT a tramos
  con `VBEon`, `β`, `VCEsat`, junto con diodos `Vγ`). No se inventa `Is`.

---

## UMA-02

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 11 (enunciado) y pág. 14 (solución).
  Examen ordinario, ITIG, curso 02/03, problema 2.
- **Enunciado:** Inversor NMOS. Indicar los estados posibles de los transistores y las
  condiciones sobre `vo`; calcular `vo` y el consumo de potencia justificando la zona de
  trabajo.
- **Datos:** `VDD = 5 V`; `Vi = 5 V`; `βt = 12 µA/V²`; `VTt = -3 V`; `βb = 9 µA/V²`;
  `VTb = 1 V`.
- **Se pide:** `vo` y potencia consumida.
- **Respuesta oficial:** `vo = 2 V`; `P(VDD) = 270 µW`.
- **Netlist (transcrito):** `redes/UMA-02.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {})   # solo MOS: el de vaciamiento entra con Vto = −3 V
  ```
- **Respuesta del motor:** `vo = 2 V`; `P(VDD) = s.potencia_entregada("V1") = 270 µW`.
  ngspice 42 da lo mismo (`v(vo) = 2`, `i(v1) = −54 µA`).
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** desde el 2026-12-08 el nivel 1 admite umbral con signo (`Vto ≤ 0`, MOS de
  vaciamiento) y el importador SPICE lo lleva como `VTO` (NMOS) o `−VTO` (PMOS). Antes se
  rechazaba. `Mt` queda justo en la frontera triodo/saturación (`VDS = Vov = 3 V`); el motor la
  etiqueta como triodo, pero `vo` y la potencia no dependen de ello.

---

## UMA-03

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 19 (enunciado) y págs. 23-24 (solución).
  Examen extraordinario, ITIG, curso 02/03 (3-9-2003), problema 5.
- **Enunciado:** Inversor CMOS. (a) Intervalo de `Vi` con MP en saturación y MN en óhmica.
  (b) `vo` y potencia consumida en los extremos de ese intervalo.
- **Datos:** `VDD = 5 V`; `βN = βP = 25 µA/V²`; `VTN = VTP = 1 V`.
- **Se pide:** (a) intervalo; (b) `vo` y `P` en los extremos.
- **Respuesta oficial:** (a) `2.5 V ≤ Vi ≤ 4 V` (con `Vo = (Vi-1) - sqrt(6Vi-15)`);
  (b) `Vi = 2.5 V → vo = 1.5 V, P = 140.625 µW`; `Vi = 4 V → vo = 0 V, P = 0 W`.
- **Netlist (transcrito):** `redes/UMA-03a.net` (Vi = 2.5 V) y `redes/UMA-03b.net` (Vi = 4 V).
- **Llamada al motor:**
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
  c, inf = parse_spice(open("redes/UMA-03a.net").read())
  r = corre(c, Analisis("OP"))
  r.puntos            # vo
  r.medidas["potencias"]["V1"]   # potencia de VDD (convenio pasivo)
  ```
  (ídem con `UMA-03b.net`)
- **Respuesta del motor:** `Vi = 2.5 V`: `vo = 1.4999999973574 V`;
  `P(V1) = -140.625 µW` (potencia aportada por VDD = 140.625 µW).
  `Vi = 4 V`: `vo = 0 V`; `P(V1) = 0 W`.
- **Tolerancia:** 1·10⁻⁶ relativa: el punto de operación no lineal se obtiene por Newton con
  parada numérica (el valor exacto de `vo` en Vi = 2.5 V es 1.5 V).
- **Estado:** **coincide** (desde el 2026-12-09; antes **parcial**)
- **Motivo/nota:** los dos extremos del apartado (b) coinciden con la solución oficial. Hasta
  el 2026-12-09 el intervalo (a) se tomaba de la solución oficial. Desde entonces:
  `intervalos_regiones(c, {}, "V2", 0, 5, {"M1": "saturation", "M2": "triode"})` da un solo
  intervalo, con corchetes `[2.49999995, 2.5]` y `[3.9999999997, 4.0000000004]`. La frontera
  inferior no se afina más porque justo por debajo de 2.5 el OP no converge (pendiente
  infinita con λ = 0), y se declara. (b) se resuelve con `soluciones_interiores()` en los
  puntos del motor: `vo = 1.4999999974 V`, `P = 140.625 µW`; `vo ≈ 1.5e-20 V`, `P ≈ 5.6e-24 W`.
  Método numérico (muestreo de 200 puntos y bisección), no exacto. Prueba:
  `tests/test_circuits_mos_tramos_oficial.py`.

---

## UMA-04

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 27 (enunciado) y pág. 29 (solución).
  Examen ordinario, II, curso 03/04 (25-6-2004), problema 1.
- **Enunciado:** Inversor con dos BJT. (a) Niveles lógicos y margen de ruido;
  (b) para `vi = 1.5 V`: `vo`, potencia de VCC y corriente de base de Q2; (c) interpretar
  `vi = 1.5 V` como valor lógico.
- **Datos:** `VCC = 5 V`; `RC = 10 kΩ`; `RB = 0.8 MΩ`; `β = 100`;
  `VBEact = VBEon = VBEsat = 0.7 V`; `VCEsat = 0.2 V`; `vi = 1.5 V`.
- **Se pide:** `VOH, VOL, VIL, VIH`, `NM`; y para `vi = 1.5 V`: `vo`, `P(VCC)`, `IB2`.
- **Respuesta oficial:** `VOH = 5 V`; `VOL = 0.9 V`; `VIL = 1.4 V`; `VIH = 4.68 V`;
  `NM = 0.32 V`. Para `vi = 1.5 V`: `vo = 4.875 V`; `P(VCC) = 62.5 µW`;
  `IB2 = 0.125 µA`. En `vi = 1.5 V` no es asignable ningún valor lógico.
- **Netlist (transcrito):** `redes/UMA-04.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  m = {"Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=Fraction("0.7"), vce_sat=Fraction("0.2")),
       "Q2": ModeloBJTTramos("Q2", beta=100, vbe_on=Fraction("0.7"), vce_sat=Fraction("0.2"))}
  n = niveles_logicos(caracteristica_bjt(c, m, "V2", "c1", 0, 5))   # (a)
  s = solve_piecewise_bjt(c, m)                                     # (b), vi = 1.5 V
  n.valor_logico(Fraction("1.5"))                                   # (c)
  ```
- **Respuesta del motor:** `VOH = 5`; `VOL = 0.9`; `VIL = 1.4`; `VIH = 4.68`; `NM = 0.32` V.
  `vo = 4.875 V`; `P(VCC) = 62.5 µW`; `IB2 = 0.125 µA`; `valor_logico(1.5) = None`.
- **Tolerancia:** media unidad de la última cifra impresa (el motor da fracciones exactas).
- **Estado:** **coincide** (prueba: `tests/test_circuits_tramos_bjt_oficial.py`)
- **Motivo/nota:** los niveles salen del criterio de rupturas de `niveles_logicos` (VIL y VIH
  en los extremos de la transición, extremos planos exigidos); es el que usa la solución.
  El barrido `[0, VCC]` lo elige la prueba (recorrido de una entrada lógica).

---

## UMA-05

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 27 (enunciado) y págs. 32-33 (solución).
  Examen ordinario, II, curso 03/04, problema 2.
- **Enunciado:** Inversor CMOS. Calcular `vo` y potencia de VDD para (a) `VI = 0 V` y
  (b) `VI = VDD`, verificando la zona de trabajo de ambos transistores.
- **Datos:** `VDD = 5 V`; `βn = 64 µA/V²`; `βp = 15 µA/V²`; `VTn = VTp = 1 V`;
  `RG = 1 MΩ` (puerta del PMOS a masa).
- **Se pide:** `vo` y `P(VDD)` con `VI = 0 V` y con `VI = 5 V`.
- **Respuesta oficial:** `VI = 0 V → vo = 5 V, P = 0 W`;
  `VI = VDD → vo = 0.5 V, P = 600 µW`.
- **Netlist (transcrito):** `redes/UMA-05a.net` (VI = 0 V) y `redes/UMA-05b.net` (VI = 5 V).
- **Llamada al motor:**
  ```python
  c, inf = parse_spice(open("redes/UMA-05b.net").read())
  r = corre(c, Analisis("OP"))
  r.puntos; r.medidas["potencias"]["V1"]
  ```
- **Respuesta del motor:**
  `VI = 5 V`: `vo = 0.49999999999999 V`; `P(V1) = -600 µW` (aportados por VDD).
  `VI = 0 V`: el motor aborta con `InvarianteRota: OP no lineal: KCL propia
  5.651403450671536932E-36 A o balance 5.323060160377025794844232109E-67 W fuera de 1E-9`.
- **Tolerancia:** 1·10⁻⁶ relativa para `VI = 5 V` (Newton).
- **Estado:** **coincide** (desde el 2026-12-09, con prueba de regla 11 en
  `tests/test_circuits_mos_tramos_oficial.py`; antes **parcial**: ver la revisión UMA-21 de
  `../UMA_DE_2/CATALOGO.md`)
- **Motivo/nota:** con `VI = 5 V` coincide (0.5 V, 600 µW). Con `VI = 0 V` el punto de
  operación (corriente nula) no se sella: el balance de potencias relativo falla porque la
  potencia bruta del circuito es cero y el residuo, aunque ínfimo, no es exactamente cero.
  Es un defecto del sellado del motor, no del modelo del ejercicio; se cataloga, no se corrige aquí.

---

## UMA-06

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 37 (enunciado) y pág. 39 (solución).
  Examen extraordinario, II, curso 03/04 (25-9-2004), problema 1(a).
- **Enunciado:** Circuito con un diodo. Determinar `Vo` e `Io` justificando el estado del
  diodo.
- **Datos:** `R = 10 kΩ`; `E1 = -8 V`; `E2 = 12 V`; modelo linealizado del diodo
  `Vγ = 0.7 V, RD = 50 Ω`.
- **Se pide:** `Vo` e `Io`.
- **Respuesta oficial:** D en corte; `Io = 0`; `Vo = 8 V`.
- **Netlist (transcrito):** `redes/UMA-06.net`.
- **Llamada al motor:**
  ```python
  from fractions import Fraction
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
  s = solve_piecewise(c, {"D1": ModeloDiodo("D1", kind="VGAMMA_RS",
                                           vgamma=Fraction(7, 10), rs=Fraction(50))})
  s.estados; s.solucion.tensiones; s.solucion.corrientes
  ```
- **Respuesta del motor:** `{'D1': 'OFF'}`; `V(vo) = 8 V`; `I(R1) = I(D1) = 0 A`.
- **Tolerancia:** 1·10⁻¹² (aritmética exacta con `Fraction`).
- **Estado:** **coincide**
- **Motivo/nota:** `Io` es la corriente de la rama del diodo; el motor la da nula.

---

## UMA-07

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 37 (enunciado) y pág. 40 (solución).
  Examen extraordinario, II, curso 03/04, problema 1(b).
- **Enunciado:** Circuito con dos diodos. Determinar `Vo` e `Io` justificando el estado de
  cada diodo.
- **Datos:** `R = 0.95 kΩ`; `E1 = E2 = 10 V`; `Vγ = 0.7 V`; `RD = 50 Ω`.
- **Se pide:** `Vo` e `Io`.
- **Respuesta oficial:** DA en corte y DB conduciendo; `IDB = 9.3 mA`; `Vo = 1.165 V`;
  `Io = -9.3 mA`.
- **Netlist (transcrito):** `redes/UMA-07.net` (`D1 = DB`, `D2 = DA`;
  `Io` es la corriente de R con referencia `vo → E2`).
- **Llamada al motor:**
  ```python
  s = solve_piecewise(c, {"D1": ModeloDiodo("D1", kind="VGAMMA_RS",
                                           vgamma=Fraction(7, 10), rs=Fraction(50)),
                          "D2": ModeloDiodo("D2", kind="VGAMMA_RS",
                                           vgamma=Fraction(7, 10), rs=Fraction(50))})
  s.estados; s.solucion.tensiones["vo"]; s.solucion.corrientes["R1"]
  ```
- **Respuesta del motor:** `{'D1': 'ON', 'D2': 'OFF'}`; `V(vo) = 233/200 V = 1.165 V`;
  `I(D1) = 93/10000 A = 9.3 mA`; `I(R1) = -93/10000 A = -9.3 mA`.
- **Tolerancia:** 1·10⁻¹² (aritmética exacta).
- **Estado:** **coincide**
- **Motivo/nota:** el motor reproduce estado, tensión y ambas corrientes.

---

## UMA-08

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 61 (enunciado) y págs. 67-68 (solución).
  Examen ordinario, ITIG, curso 04/05 (17-6-2005), problema 2.
- **Enunciado:** Puerta NAND NMOS con carga de empobrecimiento. Calcular `vo` y potencia de
  VDD para `VI = VDD`, verificando las zonas de trabajo.
- **Datos:** `VDD = 5 V`; `VI = VA = VDD`; `VB = VDD`; `βMA = βMB = 10 µA/V²`;
  `VTMA = VTMB = 1.5 V`; `βMt = 20 µA/V²`; `VTMt = -1.05 V`.
- **Se pide:** `vo` y `P(VDD)`.
- **Respuesta oficial:** `vo = 0.7 V`; `P(VDD) = 55.125 µW`.
- **Netlist (transcrito):** `redes/UMA-08.net`.
- **Llamada al motor (2026-12-08):**
  ```python
  from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
  from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt
  s = solve_piecewise_bjt(c, {})
  ```
- **Respuesta del motor:** `vo = 0.7 V`; `P(VDD) = 55.125 µW`. Newton desde cero tiene el
  jacobiano singular; el OP lo rescata con GMIN stepping (consta en la traza). ngspice 42:
  `v(vo) = 0.7000002`, `i(v1) = −11.025 µA`.
- **Tolerancia:** media unidad de la última cifra impresa (camino con MOS: Newton en `Decimal` de 50 cifras, no exacto; su error es muy inferior).
- **Estado:** **coincide** (prueba: `tests/test_circuits_mos_tramos_oficial.py`)
- **Motivo/nota:** carga de vaciamiento (`VTMt = −1.05 V`), admitida desde el 2026-12-08.

---

## UMA-09

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 71 (enunciado) y págs. 74-75 (solución).
  Examen extraordinario, ITIG, curso 04/05 (21-9-2005), problema 2.
- **Enunciado:** Red con diodos ideales, resistencias, una fuente de tensión y una de
  corriente. (a) Demostrar que ambos diodos no pueden conducir a la vez.
  (b) Determinar `vo` y el consumo de potencia.
- **Datos:** `V = 6 V`; `I = 1 mA`; `R1 = 3 kΩ`; `R2 = R3 = 1 kΩ`; `R4 = 2 kΩ`;
  `D1` y `D2` ideales.
- **Se pide:** `vo` y potencia consumida.
- **Respuesta oficial:** D1 en corte y D2 conduciendo; `vo = 3 V`; `P = 7.5 mW`
  (`P(V) = 3 mW` y `P(I) = 4.5 mW` aportados).
- **Netlist (transcrito):** `redes/UMA-09.net`.
- **Llamada al motor (2026-12-09):**
  ```python
  s = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", kind="IDEAL", vgamma=Fraction(0)),
                              "D2": ModeloDiodo("D2", kind="IDEAL", vgamma=Fraction(0))})
  s.estados; s.v("y"); s.balance_potencias(); s.potencia_absorbida("V1"); s.potencia_absorbida("I1")
  ```
- **Respuesta del motor:** `{'D1': 'OFF', 'D2': 'ON'}`; `vo = V(y) = 3 V` (tensión en `R4`,
  `vo = R4·ID2` en la solución); potencia consumida 7.5 mW; `P(V) = −3 mW` y `P(I) = −4.5 mW`
  (aportadas); aportan `I1` y `V1`. Exacto.
- **Tolerancia:** media unidad de la última cifra impresa.
- **Estado:** **coincide** (vo, estados, potencia consumida y la de cada fuente)
- **Motivo/nota:** hasta el 2026-12-08, parcial: la API `tramos` no devolvía potencias y la prueba
  las habría tenido que componer. Desde el 2026-12-09, `balance_potencias` y `potencia_absorbida` de
  `tramos_bjt` las dan. Prueba: `tests/test_circuits_tramos_potencias_oficial.py` (antes no había
  prueba en el repositorio).

---

## UMA-10

- **Fuente:** `31_DE_uma_examenes.pdf`, pág. 87 (enunciado) y pág. 89 (solución).
  Examen extraordinario, ITIG, curso 05/06 (6-9-2006), problema 1.
- **Enunciado:** Red lineal de resistencias y una fuente de corriente. Determinar `vo` y
  la potencia aportada por ICC.
- **Datos:** `ICC = 0.01 mA`; `R1 = R2 = R3 = R4 = R5 = R6 = 300 kΩ`.
- **Se pide:** `vo` y `P(ICC)`.
- **Respuesta oficial:** `vo = 1 V`; `P(ICC) = -0.02 mW` (20 µW aportados, criterio
  de elemento pasivo).
- **Netlist (transcrito):** `redes/UMA-10.net`.
- **Llamada al motor:**
  ```python
  c, inf = parse_spice(open("redes/UMA-10.net").read())
  r = corre(c, Analisis("OP"))
  r.puntos; r.medidas["potencias"]["I1"]
  ```
- **Respuesta del motor:** `V(vo) = 1 V`; `V(top) = 2 V`; `P(I1) = -1/50000 W = -20 µW`.
- **Tolerancia:** 1·10⁻¹² (solución lineal exacta en `Fraction`).
- **Estado:** **coincide**
- **Motivo/nota:** el signo negativo es potencia aportada por ICC (convenio pasivo), como en
  la solución oficial.
