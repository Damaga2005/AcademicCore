# Gate: CI-2 ola 12 — El contraste de `H(s)` a `s = jω` contra el motor de CA

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`domain/engineering/circuits/simbolico.py` (`contraste_frecuencia` y los
ayudantes del tercer camino; `evalua` pasa a ser *de campo*),
`application/engineering.py` (el servicio) y `ui/engineering.py` (el botón
«H(jω)…») + `ui/dialogs.py` (el copy del formulario) · Pruebas:
`tests/test_circuits_ci2_jw.py` (21 nuevas), `tests/test_circuits_simbolico.py`
(1 nueva del servicio) y `tests/test_ux_engineering.py` (1 nueva de la vista).

La ola 9 construyó `H(s) = Z2/(Z1+Z2)` y la contrastó en `s` **reales** contra el
motor exacto (Thévenin/MNA); dejó apuntado que **el contraste a `s = jω`** —para
`|H(jω)|` y la fase— seguía pendiente. Esta ola lo cierra: la misma `H(s)`
simbólica se evalúa en `s = jω` y se compara, fasor a fasor, con el **MNA
complejo** del motor de CA.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| El tercer camino de `H(s)`: `s = jω` contra el motor de CA | ✔ | `contraste_frecuencia` llama a `ac.response.frequency_response` y compara el fasor con la `H(s)` evaluada |
| La magnitud y la fase salen del contraste | ✔ | el informe da `|H(jω)|∠φ` (doble vista) y el veredicto cartesiano |
| `ω = 2πf` con **el mismo π** que el motor | ✔ | se toma `ACOperatingPoint.from_frequency(...).omega`; no se recalcula π |
| La evaluación no pierde exactitud por el camino | ✔ | `ω` es irracional y no cabe en `Fraction`/`RationalComplex`: se usa el mismo `DecimalComplex` que el motor (documentado) |
| La fuente de entrada no falsea el cociente | ✔ | se fuerza a 1 V (fase 0) y se garantiza el nudo de referencia `0`; el cociente no depende de la amplitud |
| R, L y C van tal cual al motor | ✔ | `_excitado` los conserva; el motor los lleva a `R`, `jωL` y `1/(jωC)` con su `ω` |
| Lo no cubierto se declara, no se aproxima | ✔ | no divisor → `UNSUPPORTED`; `f ≤ 0` / dimensión / `float` → `INVALID_INPUT`; dos fuentes en la rama de entrada → ambiguo |
| La UI no recalcula: las cadenas son del servicio | ✔ | el test compara fila a fila con `core.engineering.contraste_frecuencia` |
| El mismo árbol sirve para los dos campos | ✔ | `evalua(expr, valores, convierte=…)`; el camino real sigue devolviendo `Fraction` (test) |
| Sin Qt en el dominio; el formulario tiene copy | ✔ | `simbolico.py` no importa Qt; `FORM_COPY` gana «H(jω)» |

**Pruebas**: 21 en `tests/test_circuits_ci2_jw.py` (el divisor RC/RL/resistivo,
la coincidencia en un barrido, la frecuencia inválida, el no-divisor, los
terminales, la fuente nula, el sentido invertido, la evaluación en `jω` contra la
`H` analítica y la regresión del `evalua` real), 1 en
`tests/test_circuits_simbolico.py` (el servicio) y 1 en
`tests/test_ux_engineering.py` (la vista). Sin regresiones en el lote del área
(simbólico, dominio del área, circuitos CI-2/CI-3, UI del editor, diálogos y
aplicación verdes).

## 2. Decisiones

1. **El contraste es contra el MNA complejo, no contra una fórmula rehecha.** El
   valor de referencia es el `TransferFunction.value` de
   `ac.response.frequency_response` a la frecuencia pedida; la `H(s)` se evalúa
   **aparte** (fórmula del divisor). Comparar cartesianamente es más fuerte que
   comparar magnitudes y fases por separado: si el fasor coincide, `|H(jω)|` y
   `φ` coinciden.
2. **`ω` es irracional: el camino se declara.** `s = jω` no cabe ni en `Fraction`
   ni en `RationalComplex`. La evaluación usa el **mismo** `DecimalComplex` y **el
   mismo π** que el motor (`ACOperatingPoint.from_frequency`), de modo que la
   única diferencia posible sea la del camino y no la de π. No se finge
   exactitud: se documenta que el número es de precisión de trabajo.
3. **La entrada se excita con 1 V y se garantiza la referencia.** El cociente no
   depende de la amplitud (ni de la fase) de la fuente, así que forzarla a 1 V
   (fase 0) elimina dos grados de libertad inútiles: una fuente nula no deja el
   cociente indefinido y un desfase no lo desplaza. Si no hay fuente entre la
   entrada y el común, se añade una de prueba (como en el segundo camino de la
   ola 9); si no hay nudo `0`, se añade uno 0 V.
4. **`evalua` pasa a ser de campo.** El único punto donde el árbol se ata a un
   campo era la coacción del valor de cada símbolo. Se hace parámetro
   (`convierte=Fraction` por defecto): el camino real queda **idéntico** y el
   complejo pasa la identidad, porque los valores ya viven en el campo. Cero
   regresión; el test lo fija.
5. **Lo que no se cubre se declara.** Dos fuentes en la rama de entrada es
   ambiguo (una quedaría a 0 V = corto): se devuelve `UNSUPPORTED`, no un
   cociente inventado. La frecuencia no `f > 0` en Hz es `INVALID_INPUT`.

## 3. Límites que quedan

- **El MNA simbólico completo** (`Av0`, fuentes dependientes): esta familia
  resuelve con valores numéricos y `s` simbólica; el contraste a `jω` también
  parte de una `H(s)` de **divisor**.
- **Solo divisores.** El contraste hereda la hipótesis de `funcion_transferencia`:
  si la red no se comporta como un divisor, se declara (no se aproxima).
- **El dibujo del circuito transformado.** §4.8 pide *dibujar* el circuito en `s`
  (modo `s` de `dibujo.py`, §6): es su propia ola (ya hecha en CI-3 ola 4).
- **Una sola frecuencia por consulta.** No hay barrido desde la UI; el motor ya
  sabe barrer (`frequency_response` acepta una lista) y una ola futura puede
  llevarlo a la vista.
