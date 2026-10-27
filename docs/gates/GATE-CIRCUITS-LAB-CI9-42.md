# Gate: CI-9 cierre — las cuatro limitaciones de las olas 37–41

Fecha: 2026-10-27 · Rama: `claude/ci9-cierre-subolas`. Revisa el §4 de los
gates CI9-37 (squegging), CI9-38 (µp(N) del Ge), CI9-39 (campos sin
contrastar de la tabla de op-amps) y el §5 del CI9-41 (cascadas de grado > 32).

**Estado: dos cerradas en un alcance acotado, una cerrada con la tabla
reclasificada y una que sigue abierta (bloqueada).**

> Revisado por `GATE-CIRCUITS-LAB-CI9-43.md`: µp(N) del Ge implementada, las
> tres cascadas certificadas y el squegging ampliado a RE ∥ CE.

| Limitación | Estado | Alcance de lo que se cierra |
|---|---|---|
| Cascadas de grado > 32 | **Cerrada en parte** | 8 de los 11 casos que declaraban se certifican; 3 siguen declarando por otro motivo (§1) |
| Tabla de op-amps | **Cerrada** | ningún campo queda sin clasificar; un dato estaba mal (§2) |
| Squegging | **Cerrada para un montaje** | criterio para el Colpitts con R, CB e I∥CE; no es universal (§3) |
| µp(N) del Ge | **Abierta** | sigue fallando cerrado; la fuente candidata no es accesible (§4) |

## 1. Cascadas con función de red de grado > 32

**Causa medida.** La lectura real de la cascada no busca raíces (derivada
logarítmica y bisección); el tope venía de `control.tf.make_tf`, que rechaza
grado > 32 al **representar** la función. Chebyshev II n = 7 con el
macromodelo completo tiene 53 reactivos.

**Cambio.** `filtros_opamp._funcion_de_red`: `make_tf` hasta grado 32 y, por
encima, `_FuncionRedAlta` (N/D con Horner, sin tope). No se toca el contrato
de `control`. Lo que certifica la función no cambia: contraste con el MNA
directo a 1e-25 en la rejilla y sus puntos medios, y la guarda densa.

**Barrido** (los casos que el §2 del CI9-41 marcaba «declara»; cada etapa
certificada contra el pico de ngspice 42):

| Caso | Antes | Ahora | Peor |exacto/ngspice − 1| |
|---|---|---|---|
| Chebyshev II n = 7, 8, 9, 10 · completo | declara | certificado (todas las etapas) | 8,9e-13; 4,8e-11; 6,2e-10; 7,1e-11 |
| Chebyshev II n = 12 · gbw_ro | declara | certificado | 5,8e-10 |
| Elíptico n = 7, 8, 9 · completo | declara | certificado | 3,2e-11; 1,9e-11; 2,4e-11 |
| Chebyshev II n = 11, 12 · completo; elíptico n = 10 · completo | declara | **declara** | — |

**Lo que sigue abierto.** En los tres últimos la reconstrucción por DFT no
pasa el contraste de 1e-25 (n = 11: mejor radio 2,6e-25). Subir la precisión
ambiente a 90 cifras **no** lo mejora (6,5e-23 frente a 5,3e-23 en otro
radio): el suelo no es el contexto de `filtros_opamp`. No se ha aislado su
origen; no se relaja la tolerancia. Falla cerrado con el motivo «la función
de red de la cascada no coincide con el MNA directo en la banda».

## 2. Tabla de op-amps

Las hojas (ti.com, st.com, onsemi.com, analog.com) están **bloqueadas por la
política de red** del entorno (403 del proxy): se contrastó con fragmentos de
búsqueda, como en la ola 39. Cada fila tiene ahora `_contrastado`,
`_no_en_hoja` (la hoja no especifica el dato; el valor es de libro) y
`_condicion` (la carga o la variante a la que corresponde el contrastado). El
informe de `analiza_opamp_real` separa las dos listas.

| Op-amp | Contrastado ahora | La hoja no lo da | Corrección |
|---|---|---|---|
| 741 | SR, Ri, Ro (µA741 SLOS094 rev. E/G; la rev. H da 575 Ω a 1 MHz), Vsat (RL = 2 kΩ) | TCVos (la hoja solo da máx. 15 µV/°C del LM741A) | — |
| TL081 | A0 (200 V/mV, RL = 2 kΩ), Vos, Vsat (±13,5 V, RL = 10 kΩ) | Ro, `ib_dobla_c` | — |
| LM358 | Vsat (V+ − 1,5 V, hoja de Diodes) | Ri, Ro | — |
| OPA277 | Ri, Vsat ((V+) − 1,5 V con 2 kΩ) | Ro | **Ri 1e11 → 1e8 Ω** (diferencial 100 MΩ ∥ 3 pF; modo común 250 GΩ) |

Prueba: `test_tabla_no_deja_campos_sin_clasificar` (cada campo en una sola
lista; toda condición se refiere a un contrastado).

## 3. Criterio de squegging

`osciladores_rf_real.estabilidad_amplitud`. Sistema promediado linealizado en
el régimen de `amplitud_estabilizada`, con estados (vc, vb, ve, x = V1/VT):
corriente media `I = Is·e^{(vb−ve)/VT}·I0(x)`, red de polarización en banda
base con `L` en corto y envolvente `δx' = σ'·x·δG`, con `σ' = dRe(p)/dG` de
los polos del MNA. Decisión por Routh-Hurwitz sobre el polinomio
característico (Faddeev-LeVerrier); segundo camino por raíces (Durand-Kerner);
sin `CB` (base fija) hay además forma cerrada,
`CE_crít = 1/(α·σ'·x·(g·I1/I0 + g'))`.

**Hallazgo.** El primer modelo (base a tensión continua fija) predecía
squegging por encima de 7,7 nF en el montaje del contraste de la ola 37;
ngspice da una amplitud estable de 1 nF a 100 nF. La causa es que la base,
acoplada por `CB` y con `L` en corto en banda base, sigue a la tensión
continua del colector (factor CB/(CB + C2) ≈ 0,996). Esa realimentación por
`R` actúa sin el retardo de `CE`. El modelo final la incluye.

| Prueba | Oráculo | Resultado |
|---|---|---|
| Polinomio característico, 3 casos | **sympy** rehace el modelo desde las ecuaciones (G y ω por `nsolve`, σ' por derivación implícita, x por `mpmath.findroot`, `charpoly`) | coeficientes a 1e-15; σ' y x a 1e-12; misma decisión |
| Umbral sin CB | forma cerrada en **mpmath** | 1e-20 |
| Modo lento (I = 0,3 mA, CB = 1 µF, CE = 100 nF) | **ngspice**: tasa de la envolvente (ciclos 100–300) | −1,469e4 1/s (dominio) frente a −1,465e4 1/s; cota 3 % |
| Umbral (I = 1 mA, RB = 1 kΩ, CB = 100 nF) | **ngspice** con CE = 0,3 / 0,4 / 0,6 / 1 / 10 µF | dominio 0,475 µF; ngspice estable con 0,3 y 0,4 µF (amplitud 0,4571 V; dominio 0,4557 V) y squegging con 0,6, 1 y 10 µF |
| Falla cerrado | CE que no desacopla el emisor; polos rápidos; Hartley | `estable = None` / `EntradaInvalida` |

**Alcance.** No es un criterio universal: vale para **ese** montaje y para
los supuestos que se comprueban (primer armónico ≤ 5 %, emisor a masa de
señal, `CB` corto en la portadora, todos los polos con |λ| ≤ ω/10). Sin
alguno de ellos no hay veredicto. El umbral se ha contrastado en un solo
punto de diseño, con ±25 %, no en un barrido. No cubre el Hartley (que ya
falla cerrado por armónicos), otras redes de polarización (divisor resistivo
con RE∥CE) ni el squegging por la constante de tiempo de la base con `RB`
grande.

## 4. µp(N) del Ge — sigue abierta

No se encontró una ley publicada **con todos sus parámetros** accesible desde
el entorno. La candidata es Bradley, Horsfall y Dyson, *IEEE Trans. Electron
Devices* 67(10), 4099–4104 (2020): los fragmentos de búsqueda dan α = 0,55 y
N_ref = 4·10¹⁷ cm⁻³ para huecos, pero no µ_mín ni µ_máx. El PDF (Durham) y la
tesis de Newcastle están bloqueados por el proxy (403). Con dos de cuatro
parámetros no se implementa: `calc_resistencia_barra` sigue fallando cerrado
salvo cuando los huecos son minoritarios despreciables.

## 5. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_squegging.py -q` | **9 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_squegging_ngspice.py -q -n 2` (ngspice 42) | **2 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_cierre_grado32.py -q` (ngspice 42) | **4 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola39_opamp_real.py tests/test_circuits_ci9_6_opamp.py tests/test_circuits_ci9_6_ngspice.py tests/test_circuits_ci9_11_catalogo.py -q -n 4` | **121 passed** (antes de la reclasificación del TCVos del 741; `ola39` sola después: 30 passed) |
| `python -m pytest -o addopts="" tests/test_circuits_matriz_trazable.py -q` | **10 passed** |
| barrido §1 (script de sesión sobre `analiza_opamps` + ngspice) | tabla del §1 |

Suite completa: ver §6.

## 6. Suite completa

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" tests -q -n 4 -p no:cacheprovider`
(Linux, Python 3.13, ngspice 42), sobre `5a1a0df`: **15315 passed, 3 failed,
37 skipped, 1 xfailed** en 35 min 59 s. Los 3 fallos son los mismos del gate
CI9-41 (`test_f7a_runtime.py` ×2, `test_f7b1_simulation.py` ×1): exigen
literalmente ngspice 47 y el entorno tiene la 42; este cambio no toca esos
ficheros. **No es CI** (no hay PR).
