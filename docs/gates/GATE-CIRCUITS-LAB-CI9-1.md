# Gate: CI-9 ola 1 — el panel de hipótesis

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.6 (el panel de
hipótesis ✓), §9.1–9.3 (los dispositivos) · Código:
`src/academic_core/domain/engineering/circuits/tramos.py`,
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/hipotesis.py` (nuevo),
`src/academic_core/ui/engineering.py` · Pruebas:
`tests/test_circuits_ci9_hipotesis.py` (8).

CI-9 («Dispositivos y analógico») es **la última fase grande** del laboratorio
(11 sub-olas ✓) y la abro por su pieza de interfaz, que el spec pide de forma
explícita ✓ y que **no existía** ✗ (§4.6 ✓).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El panel lista cada elemento condicional con su **estado supuesto** | ✅ | `circuits.tramos.panel_hipotesis` ✓ + `ui/hipotesis.py` ✓ |
| Dice **qué lo confirma o refuta** | ✅ | el veredicto va en su propia columna ✓ |
| Da el **contraejemplo numérico** | ✅ | «D1 OFF con V(A)−V(K) = 5/2 > 7/10: debería conducir» ✓ |
| Botón «**probar el otro estado**» | ✅ | `prueba_estado` ✓ (la hipótesis contraria, con su veredicto ✓) |
| Conectado | ✅ | el botón «Hipótesis…» del panel de ingeniería ✓ |

## 2. Lo que ya estaba (y por qué esta ola es pequeña)

Los motores de los dispositivos **ya existen** y están certificados ✓:
`mna/diode.py` ✓, `mna/bjt.py` ✓, `mna/mosfet.py` ✓, `mna/jfet.py` ✓,
`mna/nonlinear.py` ✓, `ac/small_signal.py` ✓, `circuits/calc_dispositivos.py` ✓,
`circuits/calc_analogico.py` ✓.

Y el motor de estados a tramos ✓ **ya daba el contraejemplo numérico** ✓ (la
comprobación de la hipótesis ✓: «`D1 ON con i(A→K) = …`: la corriente va al
 revés» ✓). Lo que faltaba era **enseñarlo** ✓ y **poder probar la hipótesis
contraria** ✓ — que es justo lo que hace el panel ✓.

## 3. Lo declarado

- El modelo del diodo por defecto es el **VGAMMA** ✓ con el `Vγ` indicado ✓ (una
  simplificación declarada ✓): el ideal daría infinitas soluciones ✓.
- El panel trabaja con **diodos** ✓; los transistores tienen su propio motor
  (Ebers–Moll ✓) pero su estado a tramos no está modelado ✗ → **CI-9.3** ✓.

## 4. Lo que sigue de CI-9

Las sub-olas que faltan ✓: **CI-9.1** (la unión PN explicada ✓), **CI-9.3**
(el transistor en el panel ✓), **CI-9.4** (conmutación por control de carga ✓),
**CI-9.5** (JFET ✓), **CI-9.6** (op-amp real: errores y GBW ✓), **CI-9.7**
(etapas con transistor ✓), **CI-9.9** (filtros activos y osciladores ✓),
**CI-9.10** (ruido, referencias, PLL, ADC/DAC ✓) y **CI-9.11** (el catálogo
CI-AN ✓).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_hipotesis.py` (nuevo) | 8 |
| `tests/ -k circuits` | 1414 |
