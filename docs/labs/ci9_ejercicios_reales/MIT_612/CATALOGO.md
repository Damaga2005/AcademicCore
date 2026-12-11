# Catálogo · MIT 6.012 Microelectronic Devices and Circuits · exámenes con solución

Fecha: 2026-12-08 · Colección: MIT_612 · Subagente del proyecto AcademicCore (Circuits).

Fuentes, todas en `C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf\MIT_612\`
(los nombres de fichero llevan un prefijo hash; aquí se citan por su nombre corto):

| Examen | Enunciado | Solución oficial |
|---|---|---|
| Examen 1 · otoño 2009 (F09) | MIT6_012F09_exam1.pdf | MIT6_012F09_exam1_sol.pdf |
| Examen 1 · primavera 2006 (S06) | MIT6_012F09_exam1_s06.pdf | MIT6_012F09_exam1_s06_sol.pdf |
| Examen 1 · primavera 2008 (S08) | MIT6_012F09_exam1_s08.pdf | MIT6_012F09_exam1_s08_sol.pdf |
| Examen 2 · otoño 2009 (F09) | MIT6_012F09_exam2.pdf | MIT6_012F09_exam2_sol.pdf |
| Examen 2 · primavera 2006 (S06) | MIT6_012F09_exam2_s06.pdf | MIT6_012F09_exam2_s06_sol.pdf |
| Examen 2 · primavera 2008 (S08) | MIT6_012F09_exam2_s08.pdf | MIT6_012F09_exam2_s08_sol.pdf |

Los exámenes finales (`..._final.pdf`, `..._final_s06.pdf`, `..._final_s08.pdf`) **no** se usan:
en la carpeta no hay solución oficial de ellos (solo hojas de fórmulas). Las hojas de fórmulas
(`*_formula.pdf`) sí se citan cuando fijan una constante (εSi ≈ 10⁻¹² F/cm en el examen 1 de F09).

## Cómo se invoca el motor

Solo API pública del dominio:

```python
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F
from academic_core.domain.circuits.circuits import inversor_mos as INV
from academic_core.domain.circuits.circuits import calc_dc as DC

# red (caso MIT-612-15), desde redes/MIT-612-15.net
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.ac import solve_small_signal_ac, magnitude
circuito, _ = parse_spice(open("redes/MIT-612-15.net", encoding="utf-8").read(), "MIT-612-15")
sol = solve_small_signal_ac(circuito, "1 kHz")
Av = float(magnitude(sol.voltage_of("o")))
```

Convenios de las fuentes: ni = 1e10 cm⁻³, kT/q = 0,025 V y regla de 60 mV/década (los propios
enunciados). Las concentraciones se pasan al motor en m⁻³ (×1e6 desde cm⁻³) y las longitudes con unidad.

## Casos

### MIT-612-01
- Fuente: MIT6_012F09_exam1_s06.pdf, pág. 2-3, Problema 1(a) iii–v (solución: MIT6_012F09_exam1_s06_sol.pdf, pág. 1)
- Enunciado: barra de Si dopada uniformemente con B = 2×10¹⁶ cm⁻³ y As = 1×10¹⁶ cm⁻³, en equilibrio a temperatura ambiente; el apartado pide concentraciones de portadores y conductividad. Las partes i–ii (dopados) son datos del enunciado.
- Datos: B (aceptor) = 2×10¹⁶ cm⁻³; As (donador) = 1×10¹⁶ cm⁻³; µe = 1600 cm²/V·s; µh = 600 cm²/V·s; ni = 10¹⁰ cm⁻³.
- Se pide: p₀, n₀ y σ₀.
- Respuesta oficial: p₀ ≈ 10¹⁶ cm⁻³; n₀ = 10⁴ cm⁻³; σ₀ ≈ q·p₀·µh = 0,96 S/cm.
- Netlist (transcrito): no aplica (semiconductor, no red).
- Llamada al motor:
  ```python
  r = D.calc_semiconductor("300 K", nd="1e22", na="2e22", ni="1e16", mu_n="0.16", mu_p="0.06")
  ```
- Respuesta del motor: p = 1,0000×10¹⁶ cm⁻³; n = 1,0000×10⁴ cm⁻³; σ = 96,13 S/m = 0,9613 S/cm; veredicto «verificado».
- Tolerancia: 1 % porque la solución oficial imprime 2 cifras significativas (0,96).
- Estado: coincide
- Motivo/nota: desde el 2026-12-10 el apartado vi (φp = −0,36 V) **coincide** con `F.calc_potencial_equilibrio("1e16 cm^-3", "2e16 cm^-3", "1e10 cm^-3", phi_decada="0.06 V")` → −0,3600 V (dopado neto, regla de 60 mV de los enunciados); prueba en `tests/test_circuits_dispositivos_inversos_oficial.py`. Antes no se cubría: no hay calculadora de potencial a partir de p₀ y `calc_pn_potenciales` parte de los dopados brutos (con NA = 2×10¹⁶ daría −0,378 V, no el −0,36 V del dopado neto).

### MIT-612-02
- Fuente: MIT6_012F09_exam1_s06.pdf, pág. 8, Problema 3(a) i–ii con NA1 = NA2 = 10¹⁵ cm⁻³ (solución: MIT6_012F09_exam1_s06_sol.pdf, pág. 2)
- Enunciado: unión n⁺-p asimétrica con ND = 10¹⁹ cm⁻³ y p = 10¹⁵ cm⁻³; sin polarizar. Potencial de contacto y anchura de la zona de vaciamiento en el lado p.
- Datos: ND = 10¹⁹ cm⁻³; NA = 10¹⁵ cm⁻³; ni = 10¹⁰ cm⁻³; regla de 60 mV/década; εSi ≈ 10⁻¹² F/cm.
- Se pide: φb y xp.
- Respuesta oficial: φb = 0,84 V; xp = 1 µm.
- Netlist (transcrito): no aplica (unión PN).
- Llamada al motor:
  ```python
  r = F.calc_pn_potenciales("1e21", "1e25", ni="1e16", phi_decada="0.06 V")
  ```
- Respuesta del motor: φ_B = 0,84 V; x_po = 1,042185 µm; φ_n = 0,54 V; φ_p = −0,30 V; veredicto «verificado».
- Tolerancia: 5 % para xp porque la solución oficial imprime 1 µm con una sola cifra significativa (el valor exacto con εSi = 10⁻¹² F/cm es ≈ 1,04 µm); φb exacto.
- Estado: coincide
- Motivo/nota: para el apartado ii el motor resuelve el lado p directamente con los dopados transcritos.

### MIT-612-03
- Fuente: MIT6_012F09_exam1.pdf, págs. 5-7, Problema 2(a) y 2(d-g) (solución: MIT6_012F09_exam1_sol.pdf, págs. 2-3)
- Enunciado: diodo de Si de 4 µm con región p (NA = 10¹⁷ cm⁻³), región n (ND = 10¹⁷ cm⁻³) y 2 µm intermedios de dopado neto lineal. (a) potenciales en los extremos y salto de potencial interno. (b) Aplicada una polarización con zona de vaciamiento total de 1 µm y xN = |xP| = 0,5 µm: (d) salto de potencial en la zona vaciada, (e) salto en la zona n cuasineutra graduada, (g) tensión aplicada VAB.
- Datos: NA = ND = 10¹⁷ cm⁻³ en los extremos; xP = −0,5 µm, xN = +0,5 µm; kT/q = 0,025 V; regla de 60 mV; εSi ≈ 10⁻¹² F/cm (hoja de fórmulas del examen).
- Se pide: φ(−1,5 µm), φ(+1,5 µm), Δφb; ΔφDepl.Reg.; ΔφnQNR; VAB.
- Respuesta oficial: φ(−1,5 µm) = −0,42 V; φ(1,5 µm) = 0,42 V; Δφb = 0,84 V; ΔφDepl.Reg. = 13,34 V; Δφ = 0,018 V entre x = 0,5 µm y 1,0 µm; VAB = −12,54 V.
- Netlist (transcrito): no aplica (perfil de dopado, no red).
- Llamada al motor:
  ```python
  r1 = F.calc_pn_potenciales("1e23", "1e23", ni="1e16", phi_decada="0.06 V")
  r2 = F.calc_diodo_tramos_polarizado(
      "-2e-6:-1e23;-1e-6:-1e23;1e-6:1e23;2e-6:1e23",
      "-0.5 um", "0.5 um", ni="1e16", eps_s="1e-10", regla_60mv=True)
  ```
- Respuesta del motor: r1: φ_p = −0,42 V, φ_n = 0,42 V, φ_B = 0,84 V. r2: φ_b = 0,84 V; Δφ_qn,p = Δφ_qn,n = 0,018062 V; Δφ_vaciamiento = 13,35147 V; V_AB = −12,54760 V; veredicto «verificado».
- Tolerancia: 0,5 % porque la solución oficial redondea a 4 cifras (13,34 y −12,54).
- Estado: coincide
- Motivo/nota: ε_s = 10⁻¹⁰ F/m es el valor de la hoja de fórmulas (εSi ≈ 10⁻¹² F/cm). Con εSi = 11,7·ε0 el motor daría 12,89 V de vaciamiento; la diferencia es solo la constante del curso, no el método.

### MIT-612-04
- Fuente: MIT6_012F09_exam1.pdf, pág. 2, Problema 1(a) i–ii (solución: MIT6_012F09_exam1_sol.pdf, pág. 1)
- Enunciado: muestra de Si n-type con resistividad 100 Ω·cm y µe = 1600 cm²/V·s; hallar n₀ y p₀.
- Datos: ρ = 100 Ω·cm; µe = 1600 cm²/V·s; ni = 10¹⁰ cm⁻³.
- Se pide: n₀ y p₀.
- Respuesta oficial: n₀ = 1/(ρqµe) = 3,9×10¹³ cm⁻³ ≈ 4×10¹³ cm⁻³; p₀ = ni²/n₀ = 2,56×10⁶ cm⁻³.
- Netlist (transcrito): no aplica.
- Llamada al motor: `D.calc_dopado_desde_resistividad(rho="100 Ω·cm", tipo="n", mu_n="1600 cm^2/(V*s)", ni="1e10 cm^-3")` (2026-12-10).
- Respuesta del motor: n₀ = 3,9009·10¹³ cm⁻³; p₀ = 2,5635·10⁶ cm⁻³ (sello verificado).
- Tolerancia: relativa 1,3 % para n₀ (2 cifras impresas) y 0,5 % para p₀.
- Estado: coincide
- Motivo/nota: hasta el 2026-12-10, no soportado (no había calculadora inversa ρ → dopado). `q` no la da el enunciado: se usa la del SI. Prueba: `tests/test_circuits_dopado_inverso_oficial.py`.

### MIT-612-05
- Fuente: MIT6_012F09_exam1_s08.pdf, pág. 3, Problema 1(b) i (solución: MIT6_012F09_exam1_s08_sol.pdf, pág. 1)
- Enunciado: condensador MOS con sustrato p, tox = 30 nm, εox = 3,5×10⁻¹³ C/V·cm, φm = 0,3 V y φp = −0,36 V (NAp = 10¹⁶ cm⁻³). Se pide VFB en banda plana (apartado i).
- Datos: tox = 30 nm; εox = 3,5×10⁻¹³ F/cm; φm = 0,3 V; NAp = 10¹⁶ cm⁻³; φp = −0,36 V.
- Se pide: VFB.
- Respuesta oficial: VFB = φp − φm = −0,36 − 0,30 = −0,66 V. (Apartado ii con Qox = 2×10⁻⁸ C/cm²: VFB = −0,83 V.)
- Netlist (transcrito): no aplica (condensador MOS).
- Llamada al motor:
  ```python
  r = F.calc_mos_estructura("1e22", "30 nm", phi_g="0.3 V", ni="1e16", vt="0.025 V")
  ```
- Respuesta del motor: VFB = −0,645388 V; φ_F = 0,345388 V; veredicto «verificado».
- Tolerancia: 3 % porque la solución usa la regla de 60 mV/década (φp = −0,36) y el motor usa kT/q = 0,025 V exacto (φF = 0,3454).
- Estado: coincide
- Motivo/nota: desde el 2026-12-10 `calc_mos_estructura` acepta el φp del enunciado (`phi_p="-0.36 V"`) y la carga de óxido (`qox="2e-8 C/cm^2"`): i da −0,66 V y ii −0,8314 V (oficial −0,83), los dos **coinciden** al 0,5 %; prueba en `tests/test_circuits_dispositivos_inversos_oficial.py`. Antes el apartado ii quedaba fuera: `calc_mos_estructura` no acepta carga en el óxido, y `calc_vfb` sí la acepta pero exige un dopado de puerta en vez del φm dado.

### MIT-612-06
- Fuente: MIT6_012F09_exam1_s08.pdf, pág. 5, Problema 2(a) i–ii (solución: MIT6_012F09_exam1_s08_sol.pdf, pág. 2)
- Enunciado: en la región 3 del diodo de tres regiones, calcular la corriente de difusión de electrones y de huecos que cruzan la unión B a partir de los perfiles de portadores minoritarios dibujados.
- Datos: (n'): 10¹³ cm⁻³ en x = 3×10⁻⁴ cm y 0 en x = 5×10⁻⁴ cm; (p'): 5×10¹⁴ cm⁻³ en x = 2×10⁻⁴ cm y 10¹⁴ cm⁻³ en x = 3×10⁻⁴ cm; De = 40 cm²/s; Dh = 15 cm²/s.
- Se pide: JElectron-B y JHole-B (e I₃).
- Respuesta oficial: JElectron-B = −0,32 A/cm²; JHole-B = 9,6 A/cm²; I₃ ≈ 0,93 mA.
- Netlist (transcrito): no aplica (regiones cuasineutras).
- Llamada al motor:
  ```python
  Je = F.calc_transporte("0.16", dpdx="-5e24", vt="0.025 V", portador="n")
  Jh = F.calc_transporte("0.06", dpdx="-4e26", vt="0.025 V")
  ```
- Respuesta del motor: Je: J_dif = −3204,353 A/m² = −0,3204 A/cm²; Jh: J_dif = 96130,598 A/m² = 9,6131 A/cm²; ambos «verificado».
- Tolerancia: 1 % porque los perfiles se leen de una figura y la solución da 2 cifras significativas.
- Estado: parcial
- Motivo/nota: el test calcula las pendientes dp/dx a partir de los perfiles (el motor no tiene calculadora de perfil completo); (I_3) suma las dos densidades y multiplica por el área fuera del motor.

### MIT-612-07
- Fuente: MIT6_012F09_exam2_s06.pdf, págs. 5-7, Problema 2 (solución: MIT6_012F09_exam2_s06_sol.pdf, págs. 1-2)
- Enunciado: transistor npn con WE = 0,25 µm, WB = 0,5 µm, WC = 1,0 µm, AE = AC = 10⁻⁴ cm², Dh = 10 y De = 20 cm²/s, τmin = ∞, NDC = 5×10¹⁶ cm⁻³, VA = 100 V y un Gummel plot con iB = 92,5 µA e iC = 9,25 mA a vBE = 0,7 V. Se pide βF, δB, r = (wE,eff·NDE)/(wB,eff·NAB), NAB y NDE.
- Datos: los del enunciado; ni = 10¹⁰ cm⁻³; kT/q = 0,025 V.
- Se pide: βF, δB, r, NAB, NDE.
- Respuesta oficial: βF = 100; δB = 0; r = 50; NAB = 1×10¹⁷ cm⁻³; NDE = 1×10¹⁹ cm⁻³.
- Netlist (transcrito): no aplica (transistor BJT).
- Llamada al motor (2026-12-10): `P.calc_bjt_gummel("9.25 mA", "92.5 uA", "0.7 V", "1e-4 cm2", "0.25 um", "0.5 um", "20 cm2/s", "10 cm2/s", tau_min=None, ni="1e10 cm-3", vt="0.025 V")` (`P = calc_dispositivos_fisica`).
- Respuesta del motor: `βF = 100`, `δB = 0`, `δE = 0,01`, `r = 50`, `NAB = 1,0020·10¹⁷ cm⁻³`, `NDE = 1,0020·10¹⁹ cm⁻³`; sello verificado (`calc_bjt_base_corta` hacia delante con esos dopados da `βF` y la `iC` dada).
- Tolerancia: relativa 0,5 %; `δB` absoluta 1e-12. La solución no da `q`: con la del SI `NAB`, `NDE` salen +0,20 %.
- Estado: coincide
- Motivo/nota: hasta el 2026-12-10, no soportado. Prueba: `tests/test_circuits_dispositivos_inversos_oficial.py`. `VA`, `NDC`, `WC` no intervienen en lo pedido. Nota previa: `calc_bjt_base_corta` calcula βF hacia adelante desde NDE/NAB y `beta_objetivo` solo reescala a partir de un dopado ya conocido; no invierte los datos del Gummel plot (iC, iB a vBE) a dopados, y δB no está en su salida. Pasar NAB = 10¹⁷ (la respuesta) como entrada sería el caso especial prohibido; tampoco se hace.

### MIT-612-08
- Fuente: MIT6_012F09_exam2_s06.pdf, pág. 8, Problema 3(a) (solución: MIT6_012F09_exam2_s06_sol.pdf, pág. 2)
- Enunciado: sistema MOS de Si con región p⁻ de NA = 10¹⁵ cm⁻³, puerta de polisilicio n⁺ (φn⁺ = 0,54 V), región p⁺ (φp⁺ = −0,54 V), xox = 5 nm, xA = 10 nm. Se pide VFB.
- Datos: NA = 10¹⁵ cm⁻³ (región p⁻); φn⁺ = 0,54 V; xox = 5 nm; εr,SiO₂ ≈ 4; kT/q = 0,025 V.
- Se pide: VFB.
- Respuesta oficial: VFB = −(φn⁺ − φp) = −[0,54 − (−0,30)] = −0,84 V.
- Netlist (transcrito): no aplica (condensador MOS).
- Llamada al motor:
  ```python
  r = F.calc_mos_estructura("1e21", "5 nm", phi_g="0.54 V")
  ```
- Respuesta del motor: VFB = −0,827150 V; φ_F = 0,287150 V; veredicto «verificado».
- Tolerancia: 2 % porque la solución usa φp = −0,30 V con la regla de 60 mV y el motor da φF = 0,2872 V con kT/q = 0,025 V.
- Estado: coincide

### MIT-612-09
- Fuente: MIT6_012F09_exam2.pdf, pág. 8, Problema 3(a) (solución: MIT6_012F09_exam2_sol.pdf, pág. 1)
- Enunciado: NMOS mínimo de una tecnología CMOS: tox = 1 nm, εox = 3,5×10⁻¹³ F/cm, Lmin = 35 nm, Wmin = 135 nm, VDD = 1 V, VT,n = 0,4 V, µe = 500 cm²/V·s, α ≈ 1, λn = 10⁻³ V⁻¹. Con VGS = VDS = 1 V, calcular ID,sat con el modelo de canal gradual.
- Datos: los anteriores.
- Se pide: ID,sat.
- Respuesta oficial: ID,sat ≈ 1,2 mA.
- Netlist (transcrito): no aplica (dispositivo MOS, calculadora).
- Llamada al motor:
  ```python
  r = F.calc_mos_canal(None, "135 nm", "35 nm", "0.05", "1 V", "1 V",
                       vt="0.4 V", tox="1 nm", eps_ox="3.5e-11")
  ```
- Respuesta del motor: región «saturación»; ID = 1,215 mA; Qn0 = 0,0210 C/m²; Vt = 0,4 V; veredicto «verificado».
- Tolerancia: 2 % porque la solución oficial redondea a 1,2 mA y desprecia el factor (1 + λ(VDS − VDSsat)) = 1,0006.
- Estado: coincide

### MIT-612-10
- Fuente: MIT6_012F09_exam2.pdf, pág. 10, Problema 3(g) ii (solución: MIT6_012F09_exam2_sol.pdf, pág. 3)
- Enunciado: con VGS = VDS = 1 V y la corriente de saturación del apartado (a), calcular la velocidad media de los electrones en el canal suponiendo carga de inversión uniforme.
- Datos: los del caso MIT-612-09; ID = 1,2 mA (solución) o 1 mA (si no se hizo (a)).
- Se pide: v(0) ≈ velocidad media con ID de (a).
- Respuesta oficial: ≈ 4,2×10⁷ cm/s con ID = 1,2 mA (≈ 0,88×10⁷ cm/s con 250 µA medidos).
- Netlist (transcrito): no aplica.
- Llamada al motor:
  ```python
  r = F.calc_mos_canal(None, "135 nm", "35 nm", "0.05", "1 V", "1 V",
                       id_="1.215 mA", tox="1 nm", eps_ox="3.5e-11")
  ```
- Respuesta del motor: v0 = 428571,4 m/s = 4,2857×10⁷ cm/s (Qn0 = 0,0210 C/m²); veredicto «verificado».
- Tolerancia: 3 % porque el ID encadenado del motor es 1,215 mA frente a los 1,2 mA redondeados de la solución.
- Estado: coincide
- Motivo/nota: el ID = 1,215 mA es la salida del motor del caso MIT-612-09, realimentada aquí (no un número elegido). La solución oficial llama «media» a iD/(W·|Qn(0)|), que es v(0); `v_media` del motor (1,43×10⁸ cm/s) no es esa magnitud.

### MIT-612-11
- Fuente: MIT6_012F09_exam2.pdf, pág. 9, Problema 3(d) (solución: MIT6_012F09_exam2_sol.pdf, pág. 2)
- Enunciado: inversor CMOS con Ln = Lp = Lmin y anchos escalados para que Kn = Kp, con la puerta más estrecha en Wmin. Dar Wn y Wp en múltiplos de Wmin.
- Datos: µe = 500 cm²/V·s; µh = 200 cm²/V·s; Ln = Lp = Lmin; Kn = Kp.
- Se pide: Wn,Inverter y Wp,Inverter.
- Respuesta oficial: Wn = Wmin; Wp = (µe/µh)·Wmin = 2,5 Wmin.
- Netlist (transcrito): no aplica.
- Llamada al motor:
  ```python
  r = INV.calc_inversor_cmos_vm("1 V", "0.5 V", "0.4 V", "0.4 V", "500 cm2/vs", "200 cm2/vs")
  ```
- Respuesta del motor: Wp_Wn = 2,5.
- Tolerancia: 1e-9 (relación exacta).
- Estado: coincide
- Motivo/nota: el sello interno dice «difiere» por un artefacto de la aritmética exacta: su segundo camino obtiene V_M = 0,499999…9996 V frente a 0,5 V pedidos (diferencia 4×10⁻³¹ V); el valor devuelto, 2,5, es exacto.

### MIT-612-12
- Fuente: MIT6_012F09_exam2.pdf, pág. 8, Problema 3(b) (solución: MIT6_012F09_exam2_sol.pdf, pág. 1)
- Enunciado: resistencia de salida ro del modelo de pequeña señal del NMOS en saturación con VGS = 1 V.
- Datos: λn = 10⁻³ V⁻¹; ID ≈ 1,2 mA (del apartado a).
- Se pide: ro.
- Respuesta oficial: ro = 1/go = 1/(λn·ID) = 10⁻⁶/1,2 ≈ 800 000 Ω.
- Netlist (transcrito): no aplica.
- Llamada al motor:
  ```python
  r = D.calc_mos_ps("1.2 mA", "3.375e-3", "0.4 V", lam="1e-3", rd="1e12 ohm")
  ```
- Respuesta del motor: ro = 833333,3 Ω; gm = 4,0249 mS; veredicto «verificado».
- Tolerancia: 5 % porque la solución oficial redondea ID a 1,2 mA y escribe ≈ 800 000 Ω (1/(10⁻³·1,2×10⁻³) = 833 333 Ω).
- Estado: parcial
- Motivo/nota: K = 3,375×10⁻³ A/V² lo calcula el test desde ½·µe·Cox·W/L (el motor solo lo calcula si recibe µCox y W/L por separado, que también habría que multiplicar antes).

### MIT-612-13
- Fuente: MIT6_012F09_exam2.pdf, pág. 4, Problema 1(c) iii (solución: MIT6_012F09_exam2_sol.pdf, págs. 1-2)
- Enunciado: transistor de grafeno con iD = 10⁻⁷(10·vGS+1)·vDS, VDD = 3 V y puerta a 1 V, como amplificador. Elegir RL para VOUT = 1,5 V y calcular la ganancia.
- Datos: iD = 10⁻⁷(10·vGS+1)·vDS; VDD = 3 V; VGS = 1 V; VOUT = 1,5 V.
- Se pide: RL y Av = vout/vin.
- Respuesta oficial: RL ≈ 900 000 Ω; Av ≈ −0,7.
- Netlist (transcrito): no aplica (el motor no tiene modelo de FET de grafeno).
- Llamada al motor:
  ```python
  r = DC.calc_ohm_potencia({"V": "1.5 V", "I": "1.65 uA"})
  ```
- Respuesta del motor: R = 909090,9 Ω (P = 2,475 µW); veredicto «verificado».
- Tolerancia: 2 % para RL (la solución da ≈ 900 kΩ).
- Estado: parcial
- Motivo/nota: el test calcula ID = 10⁻⁷·11·1,5 = 1,65 µA a partir de la ecuación del enunciado; el motor solo resuelve la ley de Ohm con esos dos datos. Av no se calcula: exigiría gm y go derivados por el test (el motor no tiene modelo de grafeno).

### MIT-612-14
- Fuente: MIT6_012F09_exam2_s08.pdf, pág. 6, Problema 2(c) (solución: MIT6_012F09_exam2_s08_sol.pdf, pág. 2)
- Enunciado: MOSFET n de canal ideal con tox = 10 nm, εox = 3,5×10⁻¹³ F/cm, W = 50 µm, L = 10 µm, IDsat = 10 mA, VDS,sat = 5 V, VT = 1 V. Calcular la carga de inversión por unidad de área en el extremo de fuente y en el de drenador en el punto de polarización A (VDS = 2,5 V, VGS = 6 V).
- Datos: tox, εox, W, L, IDsat, VDS,sat, VT; punto A con VDS = 2,5 V sobre la curva cuyo codo es VDS,sat = 5 V (VGS = 6 V es la respuesta del apartado a: el motor la obtiene como VT + VDS,sat, no se le da).
- Se pide: qN*(0) y qN*(L).
- Respuesta oficial: qN*(0) = −1,75×10⁻⁶ C/cm²; qN*(L) = −8,75×10⁻⁷ C/cm².
- Netlist (transcrito): no aplica.
- Llamada al motor: `P.calc_mos_canal(None, "50 um", "10 um", None, None, "2.5 V", vt="1 V", tox="10 nm", eps_ox="3.5e-13 F/cm", vds_sat="5 V")` (2026-12-10).
- Respuesta del motor: qN*(0) = −1,75·10⁻⁶ C/cm²; qN*(L) = −8,75·10⁻⁷ C/cm² (sello verificado).
- Tolerancia: relativa 0,5 %.
- Estado: coincide
- Motivo/nota: hasta el 2026-12-10, no soportado (`calc_mos_canal` exigía µ). Ahora admite `mu=None` (solo cargas) y `vds_sat`. Prueba: `tests/test_circuits_dispositivos_inversos_oficial.py`.

### MIT-612-15
- Fuente: MIT6_012F09_exam2_s08.pdf, pág. 9, Problema 3(d) (solución: MIT6_012F09_exam2_s08_sol.pdf, pág. 3)
- Enunciado: inversor CMOS del problema 3 con QN y QP en saturación en el punto de conmutación; obtener la ganancia de pequeña señal Av = vout/vin. La puerta del p-MOS está fija en VGG (señal de entrada solo en la puerta del n-MOS).
- Datos: VDD = 5 V; VGG = 2,5 V; LN = LP = 1 µm; WN = 10 µm; WP = 25 µm; µe = 500 cm²/V·s; µh = 200 cm²/V·s; VTN = 1 V; VTP = −1 V; C*ox = 6×10⁻⁷ F/cm²; λN = λP = 0,1 V⁻¹; VGSn = 2,5 V.
- Se pide: Av.
- Respuesta oficial: Av = −gmn/(gon+gop) = −2/[(VGSn−VTn)(λn+λp)] = −6,6.
- Netlist (transcrito): `redes/MIT-612-15.net` (inversor CMOS con M1 NMOS, M2 PMOS, VDD = 5 V, VGG = 2,5 V, vIN = 2,5 V + 1 V de CA y una terminación R1 = 1 GΩ declarada).
- Llamada al motor:
  ```python
  from academic_core.domain.circuits.circuits.spice import parse_spice
  from academic_core.domain.circuits.ac import solve_small_signal_ac, magnitude
  c, _ = parse_spice(open("redes/MIT-612-15.net", encoding="utf-8").read(), "MIT-612-15")
  sol = solve_small_signal_ac(c, "1 kHz")
  Av = float(magnitude(sol.voltage_of("o")))
  ```
- Respuesta del motor: Av = −8,3333 (ACStatus.SOLVED; punto de trabajo VOUT = 2,499996 V).
- Tolerancia: no aplica (discrepa).
- Estado: discrepa
- Motivo/nota: el motor deriva gm de Shichman-Hodges con el factor (1+λVDS) (gm = 5,625 mS) y obtiene −8,33; la solución oficial usa gm = 2ID/(VGS−VT) sin ese factor (4,5 mS) y obtiene −6,6. Además, sin carga en la salida el punto de trabajo del motor queda con Jacobiano singular: la R1 = 1 GΩ es una terminación numérica declarada (efecto < 0,01 % en Av), no un elemento del enunciado.
