# Catálogo de ejercicios reales UPV/EHU (Dispositivos Electrónicos) contra el motor de circuitos

Colección: ejercicios de **Dispositivos Electrónicos** de la UPV/EHU (OCW), parejas
enunciado/solución `00`–`07` en
`C:\Users\dmart\.local\share\opencode\files\docs\ejercicios_DE_CA_pdf`.
Fecha: 2026-12-07. Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md`.
Motor: `src/academic_core/domain/circuits/` (este repositorio).

Convenciones generales de la transcripción:

- De cada PDF se transcribe solo el enunciado, los datos en sus unidades y la
  respuesta oficial (PDF de soluciones). Nunca se copia al netlist la respuesta.
- Cuando el enunciado no fija una convención que la solución oficial sí usa
  (p. ej. `VT = 25 mV`), se declara en el caso como *convención de la solución
  oficial* y se pasa al motor como dato (`vt=`), nunca se deduce.
- Las figuras de los PDF son imágenes raster: no se pueden transcribir como
  texto. Los ejercicios cuyo circuito vive solo en una figura se catalogan como
  no intentados (ver `INFORME.md`), no se adivinan.
- Unidades: las del enunciado (cm⁻³, cm²/V·s, µm, V, A) entrando por los
  parámetros con unidad del motor.
- Estado por caso: `coincide` · `discrepa` · `parcial` · `no soportado` · `excluido`.
  Solo `coincide` cuenta como resuelto.

---

## EHU-SEM-01

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 3, ejercicio 1, apartado a (solución en `01_DE_semiconductores_sol_.pdf`, pág. 3).
- **Enunciado**: muestra de material semiconductor a temperatura ambiente; con los datos, calcular las concentraciones de portadores en equilibrio.
- **Datos**: `kT = 0,025 eV`; `ni = 1,5·10¹⁰ cm⁻³`; `NA = 10¹⁷ cm⁻³`; `τn = 10⁻⁷ s` (no interviene en el apartado a).
- **Se pide**: `p0` y `n0` en equilibrio.
- **Respuesta oficial**: `p0 ~ NA = 10¹⁷ cm⁻³`; `p0 = ni²/p0 = 2250 cm⁻³` (el segundo valor es `n0` por acción de masas; errata de etiqueta en la solución).
- **Netlist (transcrito)**: n/a (no es un circuito; calculadora de dispositivo).
- **Llamada al motor**: `from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_portadores`;
  `calc_portadores("Si", "300 K", "0 cm-3", "1e17 cm-3", ni="1.5e10 cm-3")`.
- **Respuesta del motor**: `p = 1.0000000000000225e17 cm⁻³`, `n = 2249.9999999999494 cm⁻³`, tipo P; sello OK
  («la bisección del nivel de Fermi reproduce n, p y E_F − E_i»).
- **Tolerancia**: 10⁻⁶ relativa en `p0` (la solución oficial redondea `p0 ≈ NA`; la neutralidad exacta del motor difiere 2,25·10⁻¹³) y en `n0` (2,25·10⁻¹⁴).
- **Estado**: **coincide**. Prueba de regla 11 (desde 2026-12-10; antes no había ninguna con su id): `tests/test_circuits_ehu_de_oficial.py`.

## EHU-SEM-02

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 3, ejercicio 2 (solución: `01…`, pág. 3).
- **Enunciado**: Si con `ND = 10¹⁷ cm⁻³` y `NA = 10¹⁸ cm⁻³`; para cada temperatura se conoce el porcentaje de impurezas ionizadas (igual para ambos tipos) y `ni(T)`; calcular las concentraciones de portadores en equilibrio.
- **Datos**: `ND = 10¹⁷ cm⁻³`, `NA = 10¹⁸ cm⁻³`; tabla T = 0/200/248/249/250/251/300/400/500/>500 K con % ionizado = 0/0/0/1/99/100/100/100/100/100 y `ni` = 0/1E5/7E7/7E7/7E7/7E7/1E10/6E12/3E14/1E19 cm⁻³.
- **Se pide**: `p(T)` y `n(T)` en las diez filas.
- **Respuesta oficial**: p = 0 / 1E5 / 7E7 / 9E15 / 8.9E17 / 9E17 / 9E17 / 9E17 / 9E17 / 1.05E19; n = 0 / 1E5 / 7E7 / 0.54 / 0.0055 / 0.0055 / 111 / 4E7 / 1E11 / 9.5E18.
- **Netlist (transcrito)**: n/a (calculadora de dispositivo).
- **Llamada al motor**: `calc_portadores("Si", "300 K", "1e17 cm-3", "1e18 cm-3", ni="1e10 cm-3")`.
- **Respuesta del motor**: `p = 9.000000000000001e17 cm⁻³`, `n = 111.1111 cm⁻³`; aviso «E_F a menos de 3kT de una banda: degenerado, Boltzmann no vale» (la solución oficial no lo comenta).
- **Tolerancia**: 0,5 % (la solución imprime `9E17` y `111`: media unidad de la tercera cifra). El 0,1 % que figuraba aquí lo incumplía `n` por poco (+0,10 %). `p` coincide a 1,2·10⁻¹⁶. Prueba de la fila de 300 K (parcial): `tests/test_circuits_ehu_de_oficial.py`.
- **Llamada al motor (2026-12-10)**: por fila, `D.calc_portadores_ionizacion("1e17 cm^-3", "1e18 cm^-3", "<ni de la tabla> cm^-3", "<% de la tabla> %")` (`D = calc_dispositivos`); la fracción ionizada y la `ni` de cada fila entran como datos.
- **Respuesta del motor (2026-12-10)**: p = 0 / 1e5 / 7e7 / 9e15 / 8,91e17 / 9e17 / 9e17 / 9e17 / 9e17 / 1,046e19; n = 0 / 1e5 / 7e7 / 0,5444 / 0,005499 / 0,005444 / 111,1 / 4e7 / 1e11 / 9,56e18 (sellos verificados).
- **Estado (2026-12-10)**: **discrepa** en una celda de 20. Coinciden 19 con tolerancia relativa del 1 %: la solución imprime 1-3 cifras y a veces trunca, como en 1,046e19 → «1,05E19» o 9,56e18 → «9,5E18». La celda de 251 K, `n = 0,0055`, no se reproduce: la neutralidad exacta da 0,005444 (−1,0 %), y la solución parece repetir el valor de la fila del 99 %. Va como xfail estricto en `tests/test_circuits_ehu_de_oficial.py`.
- **Estado anterior**: **parcial**.
- **Motivo/nota**: solo es verificable la fila de 300 K (ionización 100 %, `ni` dada). El motor asume ionización total (no acepta el porcentaje de ionización) y su parámetro `ni` está anclado a 300 K y se escala con `T`, así que no puede recibir `ni(T)` de la tabla a `T ≠ 300 K`; además la fila `>500 K` no es una temperatura numérica. Las demás filas exigirían que el test calculase antes las concentraciones ionizadas (%,·dopaje), que es parte de la solución.

## EHU-SEM-03

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 3-4, ejercicio 3 (solución: `01…`, pág. 3).
- **Enunciado**: Si doped con `10¹⁴ cm⁻³` de boro, iluminado uniformemente con `G = 10¹² pares/cm³·s`, `τn = 100 µs`, `ni = 10¹⁰ cm⁻³`; a) concentraciones tras un tiempo largo con luz; b) concentraciones 1 ms después de apagarla.
- **Datos**: `NA = 10¹⁴ cm⁻³`, `G = 10¹² cm⁻³s⁻¹`, `τn = 100 µs`, `ni = 10¹⁰ cm⁻³`.
- **Se pide**: exceso de portadores `n', p'` en a) y b).
- **Respuesta oficial**: a) `n' = p' = 10⁸ cm⁻³`; b) `n' = p' = 4,54·10³ cm⁻³`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `D.calc_exceso_portadores("1e12 cm^-3s^-1", "100 us", t="1 ms", na="1e14 cm^-3", ni="1e10 cm^-3")` (2026-12-10).
- **Respuesta del motor**: a) `n' = p' = 1,000·10⁸ cm⁻³`; b) `4,540·10³ cm⁻³` (sello verificado: RK4 de `dδ/dt`).
- **Tolerancia**: relativa 0,5 %.
- **Estado**: **coincide**.
- **Motivo/nota**: hasta el 2026-12-10, no soportado (no había calculadora de generación-recombinación). Prueba: `tests/test_circuits_dispositivos_inversos_oficial.py`.

## EHU-SEM-04

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 4, ejercicio 4, apartado a (solución: `01…`, pág. 4).
- **Enunciado**: Si tipo n con `ρ = 10 Ω·cm` a temperatura ambiente, `ni = 10¹⁰ cm⁻³`, `q = 1,6·10⁻¹⁹ C`; si `μn = 1350 cm²/V·s`, calcular a partir de los gráficos disponibles las concentraciones en equilibrio y `μp`.
- **Datos**: `ρ = 10 Ω·cm`, `ni = 10¹⁰ cm⁻³`, `μn = 1350 cm²/V·s`, tipo n.
- **Se pide**: `n0`, `p0`, `μp`.
- **Respuesta oficial**: `μp = 460 cm²/V·s`; `n0 = ND = 4,63·10¹⁴ cm⁻³`; `p0 = 2,16·10⁵ cm⁻³`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `D.calc_dopado_desde_resistividad(rho="10 Ω·cm", tipo="n", mu_n="1350 cm^2/(V*s)", ni="1e10 cm^-3", q="1.6e-19 C")` (2026-12-10). Para `μp`, ninguna: sale de gráficas.
- **Respuesta del motor**: `n0 = 4,6296·10¹⁴ cm⁻³`, `p0 = 2,1600·10⁵ cm⁻³` (sello verificado); `μp`: n/a.
- **Tolerancia**: relativa 0,5 % (3 cifras impresas).
- **Estado**: **parcial**: `n0` y `p0` **coinciden**; `μp` **no soportado**.
- **Motivo/nota**: hasta el 2026-12-10 faltaba la calculadora inversa `ρ → N` (no soportado). `μp = 460` sigue sin soporte: sale de las gráficas del texto y el modelo de movilidad del motor es empírico (Caughey–Thomas), así que un ajuste manual no sería el mismo dato. Prueba: `tests/test_circuits_dopado_inverso_oficial.py`.

## EHU-SEM-06

- **Fuente**: `00_DE_semiconductores.pdf`, pág. 5-6, ejercicio 6 (solución: `01…`, pág. 5).
- **Enunciado**: fotorresistencia de Si intrínseco de `L = 1 cm` y sección `0,005 cm²`; `U = (1/τ0)·(pn − ni²)/(n + p + 2ni)` con `τ0 = 3,18·10⁻⁶ s`, `ni = 1,5·10¹⁰ cm⁻³`, `μn = 1350`, `μp = 480 cm²/V·s`; iluminación uniforme de `2,36·10¹⁸ pares/cm³·s`. a) expresión simplificada de `U`, b) `τ`, c) exceso estacionario, d) relación de resistencias oscuridad/iluminación, e) `R` un tiempo `τ` después de apagar.
- **Datos**: los anteriores.
- **Se pide**: `τ`, `R_osc`, exceso, cociente `R_osc/R_ilum`, `R(t = τ)`.
- **Respuesta oficial**: `τ_nuevo = 2τ0 = 6,36 µs`; `R_oscuridad = 45,5 MΩ`; `n' = p' = 1,5·10¹³ cm⁻³`; `R_iluminación = 45,5 kΩ = R_osc/1000`; `R(t = 63,6 µs) = 123 kΩ`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `from academic_core.domain.circuits.circuits import calc_dispositivos as cd`;
  `cd.calc_semiconductor(t="300 K", nd="0", na="0", ni="1.5e16", mu_n="0.135", mu_p="0.048")`
  (`ni` en m⁻³ y `μ` en m²/V·s, como pide la firma).
- **Respuesta del motor**: `ρ = 2273,7738 Ω·m` (`n = p = 1,5·10¹⁶ m⁻³`); sello OK.
- **Tolerancia**: 0,1 % para `R_osc`: `R = ρ·L/A = 2273,7738·0,01/5·10⁻⁷ = 45,475 MΩ` frente a `45,5 MΩ` (−0,054 %; la solución oficial da 3 cifras).
- **Llamada al motor (2026-12-10)**: `P.calc_fotorresistencia("1 cm", "0.005 cm2", "1.5e10 cm^-3", "1350 cm^2/(V*s)", "480 cm^2/(V*s)", "3.18e-6 s", "2.36e18 cm^-3s^-1", t_sobre_tau="1")` (`P = calc_dispositivos_fisica`).
- **Respuesta del motor (2026-12-10)**: `τ = 6,36 µs`, `δ = 1,501·10¹³ cm⁻³`, `R_osc = 45,475 MΩ`, `R_ilum = 45,401 kΩ`, `cociente = 1001,6`, `R(t = τ) = 123,20 kΩ`; sello verificado (RK4 con la U de SRH completa).
- **Estado**: **coincide** desde el 2026-12-10 (tolerancia relativa 0,5 % en todo; peor desviación `R_ilum` −0,22 %, que la solución da como «R_osc/1000»). El apartado a (expresión de U) es simbólico: **excluido**. Prueba: `tests/test_circuits_dispositivos_inversos_oficial.py`. «Un tiempo τ después» entra como `t_sobre_tau="1"`; la solución escribe «t = 63,6 µs», pero sus 123 kΩ son los de t = τ = 6,36 µs.
- **Motivo/nota** (estado anterior, parcial): el motor solo producía `ρ` intrínseca; el paso a `R` lo hacía el test. `τ` a alta inyección, el exceso, `R` iluminada y el transitorio no tienen calculadora, y `calc_resistencia_barra` no admite dopaje 0 ni movilidades del enunciado.

## EHU-DIO-01

- **Fuente**: `02_DE_diodo.pdf`, pág. 3, ejercicio 1 (solución: `03_DE_diodo_sol_.pdf`, pág. 3).
- **Enunciado**: unión pn abrupta de germanio, `NA = 5·10¹⁴ cm⁻³`, `ND = 10¹⁶ cm⁻³`, `εr = 16,3`, `ε0 = 8,854·10⁻¹² F/m`, `ni² = 6·10²⁶ cm⁻⁶`; a) potencial de contacto a 300 K; b) campo máximo y anchura de la zona de carga para `V = 0` y `V = −20 V`.
- **Datos**: los anteriores.
- **Se pide**: `ΦT`, `l` y `|Emax|`.
- **Respuesta oficial**: a) `ΦT = 0,226 V`; b) `V = 0`: `l = 0,933 µm`, `|Emax| = 0,4845 V/µm`; `V = −20 V`: `l = 8,75 µm`, `|Emax| = 4,6231 V/µm`.
- **Netlist (transcrito)**: n/a (unión, calculadora de dispositivo).
- **Llamada al motor**: `from academic_core.domain.circuits.circuits.fisica_semiconductores import calc_union_perfil`;
  `calc_union_perfil("abrupta", na="5e14 cm-3", nd="1e16 cm-3", v="0 V", area="1 cm2", ni="2.449489742783178e13 cm-3", eps_r="16.3")`, idem con `v="-20 V"`
  (`ni = √(6·10²⁶)`, el dato del enunciado está en forma de `ni²`; el área no interviene en `ΦT`, `l` ni `Emax`).
  Desde el 2026-12-10 la raíz la hace el motor: `ni2="6e26 cm-6"` en lugar de `ni=` (antes el test habría tenido que derivar la entrada).
- **Respuesta del motor**: `V = 0`: `Vbi = 0,233392 V`, `W = 0,939682 µm`, `Emax = 0,496747 V/µm`;
  `V = −20 V`: `W = 8,749273 µm`, `Emax = 4,625160 V/µm`.
- **Tolerancia**: 5 % porque la solución oficial usa `kT = 0,025 eV` (redondeado) frente a 25,852 mV del motor a 300 K, y no es autoconsistente (su `l(0) = 0,933 µm` corresponde a ≈25,85 mV mientras que su `ΦT` es de 25 mV). Desviaciones: `ΦT` +3,3 %; `l(0)` +0,7 %; `Emax(0)` +2,5 %; `l(−20)` −0,008 %; `Emax(−20)` +0,045 %.
- **Estado**: **coincide**. Prueba de regla 11 (desde 2026-12-10; antes no había ninguna con su id): `tests/test_circuits_ehu_de_oficial.py`.

## EHU-DIO-02

- **Fuente**: `02_DE_diodo.pdf`, pág. 3, ejercicio 2, filas `V = 0,2 / 0,4 / 0,6 / 0,7 / −0,5 V` (solución: `03…`, pág. 3).
- **Enunciado**: calcular la corriente del diodo para varios valores de tensión.
- **Datos**: `ND = 10¹⁴ cm⁻³`, `NA = 10¹⁸ cm⁻³`, `ni = 1,5·10¹⁰ cm⁻³`, `A = 0,5 cm²`, `Dp = 15 cm²/s`, `Dn = 6 cm²/s`, `τp = 50 µs`, `τn = 0,5 ms`.
- **Se pide**: `I(V)` para `V = 0,2; 0,4; 0,6; 0,7; −0,5 V`.
- **Respuesta oficial**: `2,9·10⁻⁷ / 8,75·10⁻⁴ / 2,6 / 142,5 / −9,86·10⁻¹¹ A`.
- **Netlist (transcrito)**: n/a (diodo de unión, calculadora de dispositivo).
- **Llamada al motor** (tubería de dos pasos, cada uno del motor):
  1. `from academic_core.domain.circuits.circuits import semiconductores as sc`;
     `ln = sc.calc_difusion_minoritarios("6 cm2/s", "0.5 ms", "0 cm-3", ["0 m"]).valor["L"]`;
     `lp = sc.calc_difusion_minoritarios("15 cm2/s", "50 us", "0 cm-3", ["0 m"]).valor["L"]`.
  2. `from academic_core.domain.circuits.circuits import dispositivos_ext as dx`;
     `dx.calc_is_diodo("6 cm2/s", "15 cm2/s", f"{ln} m", f"{lp} m", "1e18 cm-3", "1e14 cm-3", "0.5 cm2", ni="1.5e10 cm-3", v="<V>", vt="25 mV")`.
  Desde el 2026-12-10, en una sola llamada con los datos del enunciado: `dx.calc_is_diodo("6 cm2/s", "15 cm2/s", None, None, "1e18 cm-3", "1e14 cm-3", "0.5 cm2", ni="1.5e10 cm-3", v="<V>", vt="25 mV", tau_n="0.5 ms", tau_p="50 us")` (mismos resultados).
- **Respuesta del motor**: `Ln = 547,72 µm`, `Lp = 273,86 µm`, `IS = 9,87262·10⁻¹¹ A`;
  `I(0,2) = 2,941998·10⁻⁷ A`, `I(0,4) = 8,772914·10⁻⁴ A`, `I(0,6) = 2,615169 A`, `I(0,7) = 142,7834 A`, `I(−0,5) = −9,872616·10⁻¹¹ A`; sellos OK.
- **Tolerancia**: 2 % (la solución oficial da 2-3 cifras y usa `VT = 25 mV`, convención no escrita en el enunciado pero reproducida por su tabla; el motor la acepta como dato `vt=`). Desviación máxima +1,45 % (fila 0,2 V); `IS` y las demás filas ≤0,6 %.
- **Estado**: **coincide**. Prueba de regla 11 (desde 2026-12-10; antes no había ninguna con su id): `tests/test_circuits_ehu_de_oficial.py`.

## EHU-DIO-02b

- **Fuente**: `02_DE_diodo.pdf`, pág. 3, ejercicio 2, fila `V = −10 V`.
- **Enunciado/Datos**: los mismos del caso EHU-DIO-02.
- **Se pide**: `I(−10 V)`.
- **Respuesta oficial**: `−9,86·10⁻¹¹ A`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: la misma de EHU-DIO-02 con `v="-10 V"`.
- **Respuesta del motor**: 2026-12-07, excepción `decimal.DivisionByZero` en `dispositivos_ext.py` (`rd = vt / (i_v + i_s)`). Tras la corrección de `r_d` en inversa (revisión `EHU_DE_2/REVISION.md`): `I(−10 V) = −9,872616·10⁻¹¹ A`, sello verificado.
- **Tolerancia**: 2 %, la de EHU-DIO-02.
- **Estado**: **coincide** (desde la revisión `EHU_DE_2`; este catálogo seguía diciendo «no soportado» hasta el 2026-12-10, sin prueba con su id). Prueba: `tests/test_circuits_ehu_de_oficial.py`.
- **Motivo/nota**: el 2026-12-07 era un defecto del motor al calcular `r_d` en polarización inversa grande; ya corregido.

## EHU-DIO-05

- **Fuente**: `02_DE_diodo.pdf`, pág. 4, ejercicio 5 (solución: `03…`, pág. 5).
- **Enunciado**: diodo ideal de unión abrupta unidimensional sin generación ni recombinación resultante en la zona de carga; a) fracción aproximada de la corriente debida a electrones; b) corriente de saturación con sección `10⁻² cm²`.
- **Datos**: ánodo `NA = 6,25·10¹⁶ cm⁻³`, `Dn = 50 cm²/s`, `τn = 2 µs`; cátodo `ND = 6,25·10¹⁵ cm⁻³`, `Dp = 50 cm²/s`, `τp = 2 µs`; `ni = 2,5·10¹³ cm⁻³`.
- **Se pide**: a) fracción electrónica de `I`; b) `ISAT`.
- **Respuesta oficial**: a) `1/11` (aproximadamente); b) `ISAT = 0,88 µA`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `dx.calc_is_diodo("50 cm2/s", "50 cm2/s", f"{ln} m", f"{lp} m", "6.25e16 cm-3", "6.25e15 cm-3", "1e-2 cm2", ni="2.5e13 cm-3", v="0.6 V", vt="25 mV")`
  con `ln = lp = sc.calc_difusion_minoritarios("50 cm2/s", "2 us", "0 cm-3", ["0 m"]).valor["L"]`.
- **Respuesta del motor**: `IS = 8,811971·10⁻⁷ A = 0,8812 µA`; sello OK. Desde el 2026-12-10 (`tau_n="2 us"`, `tau_p="2 us"` y salida `fraccion_electrones`): fracción `0,0909091 = 1/11`.
- **Tolerancia**: 1 % en `ISAT` (solución oficial con 2 cifras: +0,14 %) y en la fracción («1/11 aproximadamente»).
- **Estado**: **coincide** (era parcial hasta el 2026-12-10). Prueba: `tests/test_circuits_ehu_de_oficial.py`.
- **Motivo/nota**: antes (a), la fracción `1/11`, no la devolvía el motor (solo daba `IS` total).

## EHU-DIO-12

- **Fuente**: `02_DE_diodo.pdf`, pág. 9, ejercicio 12 (solución: `03…`, pág. 6).
- **Enunciado**: circuito de la figura: calcular `ID` con `V = 15 V`, `Isat = 100 nA`, `R = 100 Ω`; se considera despreciable la resistencia de las zonas neutras.
- **Datos**: `V = 15 V`, `Isat = 10⁻⁷ A`, `R = 100 Ω`.
- **Se pide**: `ID`.
- **Respuesta oficial**: `ID = 0,146 A`.
- **Netlist (transcrito)**: `redes/EHU-DIO-12.net` (malla serie `V1–R1–D1`; la figura es una imagen raster y no se puede leer como texto: la malla serie es la lectura estándar y la única compatible con los datos y con la nota del enunciado).
- **Llamada al motor**:
  - `cd.calc_diodo(is_="100 nA", vcc="15 V", r="100 ohm")` (`cd = …circuits.calc_dispositivos`);
  - segundo camino con el netlist: `spice.parse_spice(texto)` + `academic_core.domain.circuits.mna.nonlinear.solve_nonlinear_dc(c)`.
- **Respuesta del motor**: `Q_Id = 0,1463303 A` (`Q_Vd = 0,366972 V`), sello OK; netlist: `I(D1) = 0,1463282 A`, `V(2) = 0,367183 V`.
- **Tolerancia**: 1 % (solución oficial con 3 cifras: +0,23 %).
- **Estado**: **coincide**. Prueba de regla 11 (desde 2026-12-10; antes no había ninguna con su id): `tests/test_circuits_ehu_de_oficial.py`.
- **Motivo/nota**: los dos caminos del motor coinciden entre sí; queda el límite de que la topología de la figura la pone el test.

## EHU-DIO-13

- **Fuente**: `02_DE_diodo.pdf`, pág. 9, ejercicio 13 (solución: `03…`, pág. 7).
- **Enunciado**: ajustar la característica de un diodo real a `I = I0·[exp(V/mVT) − 1]` y extraer los parámetros del modelo lineal.
- **Datos**: `I1 = 0,25 mA`, `V1 = 0,6 V`; `I2 = 100 mA`, `V2 = 0,85 V`; `VT = kT/q = 25 mV`.
- **Se pide**: a) `m` e `I0`; b) `Vγ` y `Rf`.
- **Respuesta oficial**: a) `I = 100 pA·exp[V/(1,67·VT) − 1]` ⇒ `m = 1,67`, `I0 = 100 pA`; b) `V = 0,6 V + 2,5 Ω·I`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor**: `D.calc_diodo_ajuste("0.25 mA", "0.6 V", "100 mA", "0.85 V", "25 mV")` (2026-12-10).
- **Respuesta del motor**: `m = 1,669`, `I0 = 142,2 pA`, `Vγ = 0,5994 V`, `Rf = 2,506 Ω` (sello verificado).
- **Tolerancia**: relativa 0,5 %.
- **Estado**: **discrepa** en una cifra: `m`, `Vγ` y `Rf` **coinciden**; `I0 = 100 pA` oficial no se reproduce (142 pA; 143 pA con m = 1,67 redondeada). Va como `xfail` estricto en `tests/test_circuits_dispositivos_inversos_oficial.py`.

## EHU-BJT-06

- **Fuente**: `04_DE_bjt.pdf`, pág. 4, ejercicio 6 (solución: `05_DE_bjt_sol_.pdf`, pág. 3).
- **Enunciado**: transistor de Si en activa con datos tecnológicos; calcular a) componentes internas de corriente ligadas a los flujos de portadores, b) eficiencia de inyección `γ`, c) factor de transporte `αT`, d) `α`, `β`, `IC0`, e) `IE`, `IB`, `IC`.
- **Datos**: emisor `NE = 10¹⁸ cm⁻³`, `LnE = 0,3 µm`, `wE = 3 µm`, `DnE = 5 cm²/s`; base `NB = 10¹⁵ cm⁻³`, `LpB = 50 µm`, `wB = 2 µm`, `DpB = 7 cm²/s`; colector `NC = 10¹⁶ cm⁻³`, `LnC = 20 µm`, `wC = 200 µm`, `DnC = 6 cm²/s`; `ni = 1,5·10¹⁰ cm⁻³`; `VT = 25 mV`.
- **Se pide**: `γ`, `αT`, `α`, `β`, `IC0` (y las corrientes).
- **Respuesta oficial**: `γ = 0,9953`; `αT = 0,9992`; `α = 0,9945`, `β = 180,94`; `IC0 = −1,08·10⁻¹¹ A/cm²`.
- **Netlist (transcrito)**: n/a.
- **Llamada al motor** (2026-12-10): `cf.calc_bjt_componentes("pnp", "1e18 cm-3", "1e15 cm-3", "1e16 cm-3", "3 um", "2 um", "200 um", "5 cm2/s", "7 cm2/s", "6 cm2/s", "0.3 um", "50 um", "20 um", ni="1.5e10 cm-3", vt="25 mV")`.
- **Respuesta del motor**: `γ = 0,995263`, `αT = 0,999201`, `α = 0,994467`, `β = 179,750`, `I_C0 = −1,0815·10⁻¹¹ A/cm²` (y `I_CBO` de Ebers–Moll `−1,880·10⁻¹¹ A/cm²`); sello verificado (perfil de la base por diferencias finitas).
- **Tolerancia**: absoluta 5·10⁻⁵ en `γ`, `αT`, `α` (impresas con 4 decimales, cerca de 1); relativa 0,5 % en `β` e `I_C0`.
- **Estado**: **discrepa** en una cifra: `γ`, `αT`, `α` e `I_C0` **coinciden**; `β = 180,94` oficial no se reproduce (179,75, −0,66 %). Va como `xfail` estricto en `tests/test_circuits_dispositivos_inversos_oficial.py`.
- **Motivo/nota**: β = α/(1 − α) es muy sensible a α (1 − α ≈ 0,0055). Hipótesis no confirmada: el 180,94 oficial sale de multiplicar `γ` y `αT` ya redondeados (0,9953·0,9992 = 0,99450). `I_C0` se compara con la salida «minoritarios del colector con la unión C en inversa fuerte» (convención de corrientes entrando, de ahí el signo); el `I_CBO` de Ebers–Moll con emisor abierto no coincide con el oficial. El apartado e (corrientes) no se cataloga porque el catálogo no transcribió la tensión ni las cifras oficiales. Antes (`calc_bjt_base_corta`) era no soportado: solo daba `β_F = 1071`.

## EHU-FET-01

- **Fuente**: `06_DE_fet.pdf`, pág. 3, ejercicio 1 (solución: `07_DE_fet_sol_.pdf`, pág. 3).
- **Enunciado**: autopolarización; se desea `ID = IDSS/2` y `VD = 9 V` con `VDD = 12 V`; calcular `RD`, `RS` y `RG`; la curva de transferencia da `IDSS = 15 mA`, `VP = −8 V`.
- **Datos**: `VDD = 12 V`, `ID = IDSS/2`, `VD = 9 V`, `IDSS = 15 mA`, `VP = −8 V`.
- **Se pide**: `RD`, `RS`, `RG`.
- **Respuesta oficial**: `RD = 400 Ω`; `RS = 320 Ω`; `RG = ?` (muy alta, del orden de MΩ).
- **Netlist (transcrito)**: n/a (el circuito es una figura; el enunciado da los elementos, no los valores a calcular).
- **Llamada al motor**: `D.calc_jfet_diseno("15 mA", "-8 V", "12 V", "9 V", fraccion_idss="1/2")` (2026-12-10).
- **Respuesta del motor**: `VGS = −2,343 V`, `RS = 312,4 Ω`, `RD = 400 Ω` (sello verificado: `calc_jfet` con esas R da la misma `ID`).
- **Tolerancia**: relativa 0,5 %.
- **Estado**: **discrepa** en una cifra: `RD` **coincide**; `RS = 320 Ω` oficial frente a 312,4 Ω (2,4 %), y `RG` se **excluye** (la solución no da valor).
- **Motivo/nota**: hasta el 2026-12-10, no soportado (sin diseño inverso de JFET). La solución parece leer `VGS ≈ −2,4 V` de la gráfica de transferencia; sin la gráfica no se puede confirmar. `RS` va como `xfail` estricto en `tests/test_circuits_dispositivos_inversos_oficial.py`.

## EHU-FET-05

- **Fuente**: `06_DE_fet.pdf`, pág. 5, ejercicio 5; solución numerada 6 en `07_DE_fet_sol_.pdf`, pág. 3 (por sus valores corresponde a este enunciado: `VGS = −0,71 V`, `VDS = 11,3 V`, `ID = 1,5 mA`, `Av = −21,13`).
- **Enunciado**: amplificador con `RD = 12 kΩ`, `RG = 1 MΩ`, `RS = 470 Ω`, `VDD = 30 V`, `IDSS = 3 mA`, `|VP| = 2,4 V`, `rd >> RD`; a) punto de trabajo; b) ganancia de tensión.
- **Datos**: los anteriores.
- **Se pide**: `ID`, `VGS`, `VDS`, `Av`.
- **Respuesta oficial**: `VGS = −0,71 V`, `VDS = 11,3 V`, `ID = 1,5 mA`, `Av = −21,13`.
- **Netlist (transcrito)**: `redes/EHU-FET-05.net` (autopolarización: `VDD–RD–D`, `S–RS–masa`, `G–RG–masa`).
- **Llamada al motor**: `cd.calc_jfet(idss="3 mA", vp="2.4 V", rs="470 ohm", rd="12 kohm", vcc="30 V")`;
  segundo camino con el netlist: `spice.parse_spice(texto)` + `solve_nonlinear_dc(c)`.
- **Respuesta del motor**: `ID = 1,498015·10⁻³ A`, `VGS = −0,704067 V`, `VDS = 11,31975 V`, `gm = 1,766597·10⁻³ S`; netlist: `I(J1:D) = 1,498015·10⁻³ A`, `V(3) = 0`, `V(4) = 0,704067 V`, `V(2) = 12,02382 V`.
- **Tolerancia**: 1 % en el punto Q (solución oficial con 2-3 cifras; peor desviación −0,84 % en `VGS`).
- **Estado**: **parcial**.
- **Motivo/nota**: el punto Q coincide (`ID` −0,13 %, `VGS` −0,84 %, `VDS` +0,18 %). `Av` no la devuelve `calc_jfet` (solo `gm`); `−gm·RD = −21,20` exigiría que el test multiplicara, y la figura no permite saber si `RS` está desacoplado (con `RS` sin desacoplar la ganancia sería otra).

---

## Recuento

| Estado | Casos | Ids |
|---|---|---|
| coincide | 8 | EHU-SEM-01, EHU-SEM-03, EHU-SEM-06, EHU-DIO-01, EHU-DIO-02, EHU-DIO-02b, EHU-DIO-05, EHU-DIO-12 |
| parcial | 2 | EHU-SEM-04, EHU-FET-05 |
| no soportado | 0 | — |
| discrepa | 4 | EHU-SEM-02, EHU-DIO-13, EHU-FET-01, EHU-BJT-06 (una cifra cada uno) |
| excluido | 0 | — |
| **Total catalogado** | **14** | |
