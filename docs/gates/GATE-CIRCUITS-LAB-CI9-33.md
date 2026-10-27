# Gate: CI-9.1 (ola 33) — semiconductores en equilibrio y unión PN

Fecha: 2026-10-26 · Spec: `docs/labs/CIRCUITS_LAB.md` §9.1, §9.2, CI-DEV-01 a 14 ·
Rama: `claude/ci9-cierre-subolas`.

**Estado: hecha en su alcance.** Antes de esta ola CI-9.1 figuraba como
pendiente, aunque varias calculadoras ya existían (CI-8 ola 3 y las olas 30–34
de calculadoras). Aquí se inventaría §9.1/§9.2 entero, se completa lo que
faltaba y se contrasta con oráculos independientes.

## 1. Matriz (spec → implementación → oráculo)

| Ítem | Implementación | Segundo camino del dominio | Oráculo de las pruebas | Estado |
|---|---|---|---|---|
| ni(T) práctica y √(NcNv)exp(−Eg/2kT), Varshni, Si/Ge/GaAs | `fisica_semiconductores.calc_portadores` (**nuevo**), `dispositivos_ext.calc_temperatura_intrinseca` | bisección del nivel de Fermi | mpmath (8 casos: 3 materiales, 300–500 K, compensado, casi intrínseco, `nc_nv`) a 1e-25 | hecho |
| Acción de masas y neutralidad exacta/aproximada con su decisión (CI-DEV-01) | `calc_portadores` (**nuevo**) | idem | ejemplo del spec (p = 1e16, n = 1e4) | hecho |
| Nivel de Fermi y no degeneración (`EC − EF > 3kT`) | `calc_portadores` (**nuevo**) | idem | GaAs Nd = 1e17 ⇒ degenerado | hecho |
| Avisos: intrínseco, T > 450 K, congelación | `calc_portadores` (**nuevo**) | — | prueba de avisos | hecho |
| Arrastre/difusión, Einstein (DEV-03), Hall (DEV-05), continuidad (DEV-06), C-V (DEV-09), T (DEV-11), ruptura (DEV-14) | `semiconductores` (existentes) | los suyos | sus pruebas (`ci30`, `ci33`) | existente |
| Resistividad y barra (DEV-04) | `dispositivos_ext.calc_resistencia_barra` | R por dos vías | mpmath de Caughey-Thomas | **corregido** (ver §2) |
| Estructura cristalina: Miller, d_hkl, densidades (sc, bcc, fcc, diamante) | `calc_cristal` (**nuevo**) | conteo exacto de nudos en el plano por el origen | libro (Callister; Sze para el Si: 6,78/9,59/7,83·10¹⁴ cm⁻²) y conteo geométrico por disco (5 familias de índice alto, 3 %) | hecho; diamante solo {100}, {110}, {111} |
| Vbi, W, xn, xp, Emax, Cj (DEV-07/08) | `calc_union_perfil` (**nuevo**) y los existentes | Poisson integrado (Gauss-Legendre) | ejemplo del spec a tres cifras (0,774 V; 0,332 µm; 0,906 µm; 4,66·10⁴ V/cm; 3,12 pF; 1,14 pF; 0,302 y 0,030 µm) | hecho |
| Unilateral (razón > 10) | `calc_union_perfil` | — | mpmath (W exacta y aproximada, su error) | hecho |
| Gradual lineal (W cúbica, Vbi implícita) | `calc_union_perfil` | Poisson + residuo de la implícita | mpmath `findroot` | hecho |
| Cj con m y la recta de SPICE por encima de FC·Vbi | `calc_union_perfil` | continuidad en FC·Vbi | **ngspice** (`D` con CJO, VJ, M, FC) en 5 polarizaciones, 1e-6 | hecho |
| E-DEV-2 (ni 1e10 frente a 1,5e10) | `calc_union_perfil` | — | 21 mV | hecho |
| E-DEV-9 (unidades) / E-DEV-11 (m del otro perfil) | `_leer` con unidad obligatoria; aviso | — | pruebas | hecho |
| IS largo/corto (DEV-10), Cd (DEV-12) con diodo corto τt = W′²/2D | `calc_is_diodo`; `calc_capacidad_difusion` (**ampliado**) | dC/dV numérica | mpmath | hecho |
| Regla «IS se duplica cada 5 °C» con aviso empírico | `calc_diodo_temperatura` (**ampliado**: `T_duplica_IS`) | — | mpmath `diff` | hecho |
| Corriente inversa con generación SRH | `calc_corriente_inversa` (**nuevo**) | tasa SRH general integrada | mpmath (y √(Vbi+VR)) | hecho; fugas superficiales fuera (declarado) |
| Conmutación (DEV-13) | `control_carga` (ola 5) | RK4 | su gate | existente |
| Diagramas de bandas (§9.2.3) | `diagrama_bandas` + `svg_bandas` (**nuevo**), en la UI | Eg constante, curvatura q(Vbi−V), split de pseudoniveles qV, continuidad | mpmath de la curvatura | hecho |

## 2. Defectos encontrados y corregidos

1. `calc_resistencia_barra`: la movilidad del **minoritario** se evaluaba con la
   concentración de minoritarios (≈ µ_máx = 1414 cm²/V·s en un p de 1e18), y no
   con el dopaje. Regresión: `test_movilidad_de_minoritarios_depende_del_dopaje`.
2. `calc_semiconductor` (CI-8): su segundo camino era `n·p = n_i²` con
   `p = n_i²/n`, que no puede fallar. Ahora es la bisección del nivel de Fermi.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_1_semiconductores.py -q` | **49 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_1_ngspice.py -q` (ngspice 42) | **5 passed** |

## 4. Lo que no está probado

Movilidad de Caughey-Thomas de Ge y GaAs (la tabla es la del Si); estadística
de Fermi-Dirac (en degeneración solo se avisa); el diamante fuera de las tres
familias de bajo índice; la extracción de N(x) con ruido en la tabla C-V; los
ejercicios **reales** de examen de DE (no hay material en el repositorio).

## 5. Cierre (ola 38, 2026-10-27)

Ver `GATE-CIRCUITS-LAB-CI9-38.md`: movilidad de Ge (electrones) y GaAs,
Fermi-Dirac, diamante de cualquier familia y N(W) con ruido. Sigue sin ley
µp(N) del Ge (falla cerrado).
