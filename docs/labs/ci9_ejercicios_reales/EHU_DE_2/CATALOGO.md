# Catálogo de ejercicios nuevos EHU (UPV/EHU) contra el motor de circuitos

Colección: ejercicios de **Dispositivos Electrónicos** de la UPV/EHU (OCW), parejas
enunciado/solución `00`–`07` en
`C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf`.
Fecha: 2026-12-08. Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.
Primera pasada y revisión de sus 10 casos: `EHU_DE/CATALOGO.md` y `EHU_DE_2/REVISION.md`.

Este catálogo contiene **solo los 5 ejercicios nuevos** de la segunda pasada;
la revisión de los 10 de la primera está en `REVISION.md` y el recuento de los
15, en `INFORME.md`. Se mantienen las convenciones de la primera pasada:

- Solo se transcribe el enunciado, los datos en sus unidades y la respuesta
  oficial; nunca ecuaciones resueltas a mano ni la respuesta metida en el motor.
- Las figuras de los PDF son imágenes raster (comprobado: `get_images()` de
  PyMuPDF devuelve imágenes y el texto interior no es extraíble), así que los
  ejercicios cuyo circuito vive solo en una figura no se intentan.
- Estado por caso: `coincide` · `discrepa` · `parcial` · `no soportado` · `excluido`.
  Solo `coincide` cuenta como resuelto.

---

## EHU-SEM-09

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 7, ejercicio 9 (solución: `01_DE_semiconductores_sol_.pdf`, pág. 7).
- **Enunciado**: semiconductor homogéneo tipo n de longitud `2a`, iluminado uniformemente con `G_L` pares/cm³·s, con contactos óhmicos en `x = ±a` (recombinación superficial infinita). Calcular el exceso en el volumen sin flujo a las superficies, la forma del perfil con contactos óhmicos, el perfil numérico y las recombinaciones totales (volumen y superficies) frente a la generación total.
- **Datos**: `N_D = 10¹⁴ cm⁻³`; `2a = 200 µm`; `G_L = 10¹⁸ pares/cm³·s`; `µn = 1200 cm²/V·s`, `µp = 400 cm²/V·s`; `τp = 10⁻⁵ s`; `kT/q = 25 mV`; `ni = 10¹⁰ cm⁻³`; `A = 10⁻⁴ cm²`.
- **Se pide**: perfil del exceso `p'(x)` y recombinación total en volumen y en las dos superficies.
- **Respuesta oficial**: `p'(x) = G·τp·[1 − Ch(x/Lp)/Ch(a/Lp)]`; `R_VOL = 4,77·10¹¹ pares/cm²·s`; `R_SUP = 1,52·10¹² pares/cm²·s`; e) despreciando la recombinación en volumen, `p'(x) = (G/2Dp)(a² − x²)` y `F_p(x) = G·x`.
- **Netlist (transcrito)**: n/a (no es un circuito: es un problema de continuidad con generación y recombinación superficial).
- **Llamada al motor**: ninguna.
- **Respuesta del motor**: n/a.
- **Tolerancia**: n/a.
- **Revisión 2026-12-10**: `P.calc_barra_iluminada_contactos("1e18 cm^-3s^-1", "100 um", "1e-5 s", mu="400 cm^2/(V*s)", vt="25 mV", area="1e-4 cm2")` (`P = calc_dispositivos_fisica`; `a` es la mitad de `2a`) → `L = 100 µm`, `R_vol = 4,7681·10¹¹`, `R_sup = 1,5232·10¹²` pares/s; sello verificado (diferencias finitas; `R_vol + R_sup = G·2a·A`). **Coincide** al 0,5 %. La solución rotula «pares/cm²·s», pero sus cifras son totales con `A`, en pares/s. El perfil y el apartado e son simbólicos: excluidos. Prueba: `tests/test_circuits_ehu_de_oficial.py`.
- **Estado**: **no soportado** (hasta el 2026-12-10).
- **Motivo/nota**: el motor resuelve la difusión de minoritarios con un exceso impuesto en el borde (`calc_difusion_minoritarios`), no el régimen estacionario con generación uniforme en volumen y recombinación superficial en los contactos; no hay calculadora de la ecuación de continuidad con término de generación. Es la misma carencia que EHU-SEM-03 y EHU-SEM-12.

## EHU-SEM-13

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 10-11, ejercicio 13 (solución: `01_DE_semiconductores_sol_.pdf`, pág. 8: «La solución se encuentra en el propio enunciado»).
- **Enunciado**: muestra de Si tipo n de longitud `w` en régimen estacionario, baja inyección; en `x = 0` se mantiene un exceso `p'(0)` conocido y en `x = w` la velocidad de recombinación superficial es infinita (`S = ∞`). Se conocen `τp`, `Dp` (y por tanto `Lp`). a) Demostrar la expresión del perfil; b) analizar los casos límite `Lp ≫ w` y `Lp ≪ w`; c) comprobar que `U = 0` cae en b1 y `w → ∞` en b2; d/e) flujos y recombinación en los dos regímenes.
- **Datos**: `p'(0)`, `τp`, `Dp`, `Lp = √(Dp·τp)`, `w` (simbólicos).
- **Se pide**: `p'(x)` y sus límites.
- **Respuesta oficial**: `p'(x) = p'(0)·[e^{(w−x)/Lp} − e^{−(w−x)/Lp}]/[e^{w/Lp} − e^{−w/Lp}] = p'(0)·sinh((w−x)/Lp)/sinh(w/Lp)`; b1) `Lp ≫ w ⇒ p'(x) ≈ p'(0)·(1 − x/w)`; b2) `Lp ≪ w ⇒ p'(x) ≈ p'(0)·exp(−x/Lp)`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `from academic_core.domain.circuits.circuits import semiconductores as sc`;
  `sc.calc_difusion_minoritarios("10 cm2/s", "1 us", "1e14 cm-3", ["0 um", "2 um", "5 um", "8 um", "10 um"], modo="corto", ancho="10 um")`
  y `sc.calc_difusion_minoritarios("10 cm2/s", "1 us", "1e14 cm-3", ["0 um", "2 um", "5 um"], modo="largo")`.
- **Respuesta del motor**: `L = 31,6228 µm`; modo corto: `p' = 1·10²⁰ / 7,952402·10¹⁹ / 4,938144·10¹⁹ / 1,968363·10¹⁹ / 0 m⁻³` en `x = 0/2/5/8/10 µm`; carga en exceso `4,958746·10¹⁴ m⁻²`; modo largo: `1·10²⁰ / 9,387129·10¹⁹ / 8,537525·10¹⁹ m⁻³` en `x = 0/2/5 µm`; carga `3,162278·10¹⁵ m⁻²`.
- **Tolerancia**: el perfil corto coincide con la fórmula oficial exacta a precisión de máquina (desviación máxima 4·10⁻¹⁴ %). Los límites b1/b2 son aproximaciones: con `w/Lp = 0,316`, b1 se desvía hasta −1,58 % en `x = 8 µm` (es el error propio de la aproximación, no del motor); b2 coincide con el modo largo a precisión de máquina.
- **Estado**: **parcial**.
- **Motivo/nota**: el motor evalúa exactamente las dos fórmulas oficiales (modo corto = perfil sinh; modo largo = exponencial), pero el enunciado es simbólico: la instancia numérica (`D`, `τ`, `w`, posiciones) la elige el test y los apartados d/e (flujos y recombinación) no son salidas del motor (solo el perfil y la carga en exceso). No hay valores oficiales numéricos que comparar.

## EHU-DIO-10

- **Fuente**: `02_DE_diodo.pdf`, pág. 8, ejercicio 10 (solución: `03_DE_diodo_sol_.pdf`, pág. 6).
- **Enunciado**: un diodo de avalancha regula a 50 V para un margen de corriente por el diodo de 5 mA a 40 mA; la tensión de alimentación es `V = 200 V`. a) Calcular `R` para que haya regulación desde `I_L = 0` hasta `I_max` y el valor máximo posible de `I_L`. b) Con esa `R` y `I_L = 25 mA`, límites entre los que puede variar `V` sin que el circuito deje de regular.
- **Datos**: `V_Z = 50 V`; `I_Z ∈ [5 mA, 40 mA]`; `V = 200 V`; `I_L = 25 mA` (apartado b).
- **Se pide**: `R`, `I_max`, `V_min`, `V_max`.
- **Respuesta oficial**: a) `R = 3,75 kΩ`; `I_max = 35 mA`; b) `V_min = 162,5 V`, `V_max = 293,75 V`.
- **Netlist (transcrito)**: n/a (regulador zéner con carga; el esquema está en la figura).
- **Llamada al motor**: ninguna.
- **Respuesta del motor**: n/a.
- **Tolerancia**: n/a.
- **Revisión 2026-12-10**: `P.calc_zener_diseno("50 V", "5 mA", "40 mA", "200 V")` y con `il="25 mA"` → `R = 3750 Ω`, `I_L,max = 35 mA`, `V_min = 162,5 V`, `V_max = 293,75 V`; sello verificado (`calc_zener_tres_estados` a tramos en las cotas). **Coincide** (zéner ideal, como la solución). Prueba: `tests/test_circuits_ehu_de_oficial.py`.
- **Estado**: **no soportado** (hasta el 2026-12-10).
- **Motivo/nota**: `calc_zener` es directo: exige `Rs` y `RL`, que son justamente lo que hay que calcular (con `RL` correspondiente a `I_max`, respuesta del apartado a). `calc_zener_peor_caso` calcula `Rs` a partir del rango de `Vin` y de `RL`, pero no acepta `RL = ∞` (la condición `I_L = 0`) ni el rango de `RL` (que sale de `I_max`), y no invierte `V(I_Z)`. No hay diseño inverso del regulador ni inversión de sus cotas.

## EHU-DIO-16

- **Fuente**: `02_DE_diodo.pdf`, pág. 11, ejercicio 16 (solución: `03_DE_diodo_sol_.pdf`, pág. 7).
- **Enunciado**: diodo de unión pn de área `10⁻⁴ cm²` con cátodo `N_D = 10¹⁹ cm⁻³`, ánodo `N_A = 2·10¹⁴ cm⁻³`, longitudes neutras `w_n = 50 µm` y `w_p = 20 µm ≪ L_n`, resistividades `ρ_n = 10⁻² Ω·cm` y `ρ_p = 50 Ω·cm`, `µn = 1400 cm²/V·s`. Atravesado por `0,65 mA`: a) tensión total aplicada; b) cómo se reparte entre la zona dipolar y las zonas neutras.
- **Datos**: `A = 10⁻⁴ cm²`; `N_D = 10¹⁹ cm⁻³`; `N_A = 2·10¹⁴ cm⁻³`; `w_n = 50 µm`; `w_p = 20 µm`; `ρ_n = 10⁻² Ω·cm`; `ρ_p = 50 Ω·cm`; `µn = 1400 cm²/V·s`; `I = 0,65 mA`.
- **Se pide**: `V_j`, `V_ánodo`, `V_cátodo`.
- **Respuesta oficial**: `V_unión = 0,556 V`; `V_ánodo = 0,65 V`; `V_cátodo = 1,3 mV`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: ninguna.
- **Respuesta del motor**: n/a.
- **Tolerancia**: n/a.
- **Estado**: **no soportado**.
- **Motivo/nota**: para `V_j` haría falta `I_S` con `Dp` y `Lp`, que el enunciado no da: `Dp` exigiría invertir `ρp = 1/(q·µp·NA)` (la misma carencia que EHU-SEM-04) y `Lp` requiere `τp`, que no aparece. Las caídas en las zonas neutras son `I·ρ·w/A`, aritmética que el motor no ofrece como calculadora (`calc_resistencia_barra` parte del dopaje, no de `ρ`). Ninguna pieza produce las magnitudes pedidas desde los datos del enunciado.

## EHU-BJT-12

- **Fuente**: `04_DE_bjt.pdf`, pág. 16, ejercicio 12 (solución: `05_DE_bjt_sol_.pdf`, pág. 5).
- **Enunciado**: transistor con `β = 50` y `V_BE = 0,8 V` en un circuito de polarización por divisor con `V_CC = 20 V`, punto de trabajo `I_C = 2 mA`, `V_CE = 14 V`. Se sustituye por otro con `β = 200` y `V_BE = 0,6 V` y se desea que `I_C` no aumente más de 0,1 mA. Calcular `R_E`, `R_C`, `R_1` y `R_2`.
- **Datos**: `β = 50`; `V_BE = 0,8 V`; `V_CC = 20 V`; `I_C = 2 mA`; `V_CE = 14 V`; después `β = 200`, `V_BE = 0,6 V`, `I_C ≤ 2,2 mA`.
- **Se pide**: las cuatro resistencias de polarización.
- **Respuesta oficial**: `R_E = 1,87 kΩ`; `R_C = 1,09 kΩ`; `R_B1 = 18,66 kΩ`; `R_B2 = 5,88 kΩ`.
- **Netlist (transcrito)**: n/a (el motor resuelve el divisor desde sus parámetros).
- **Llamada al motor**: `from academic_core.domain.circuits.circuits import polarizacion_bjt as pb`;
  `pb.calc_bjt_diseno("20 V", "2 mA", "14 V", "50", vbe="0.8 V")`.
- **Respuesta del motor**: `R_E = 980,392 Ω`; `R_C = 2 kΩ`; `R_1 = 39,0909 kΩ`; `R_2 = 7 kΩ`; punto Q de vuelta `I_C = 2 mA`, `V_CE = 14 V`, activa.
- **Tolerancia**: n/a para la comparación directa (diseño distinto); si el test inyectara `V_E` y `k` de la solución, `R_E` y `R_C` coincidirían al 1 %.
- **Estado**: **parcial**.
- **Motivo/nota**: el motor hace el diseño inverso completo, pero con su política declarada (`V_E = V_CC/10 = 2 V`, `I_2 = 10·I_B`); la solución oficial usa `V_E ≈ 3,8 V` e `I_2 ≈ 19·I_B`, criterios que no están en el enunciado sino en la solución. Para reproducir los valores oficiales el test tendría que inyectar `V_E` y `k` deducidos de la respuesta (parte del trabajo). La segunda mitad (cuánto cambia `I_C` con `β = 200` y `V_BE = 0,6 V`) no tiene calculadora: habría que barrer el punto Q.
