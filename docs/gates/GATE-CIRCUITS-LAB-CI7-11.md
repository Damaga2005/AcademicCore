# Gate: CI-7 ola 11 — el diagrama de ojo

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («diagrama de ojo») ·
Código: `src/academic_core/domain/engineering/circuits/simulacion.py`,
`src/academic_core/ui/eye.py` (nuevo), `src/academic_core/ui/simulation.py` ·
Pruebas: `tests/test_circuits_ci7_ojo.py` (7).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El diagrama de ojo | ✅ | `circuits.simulacion.diagrama_ojo` + `ui/eye.py` ✅ |
| El periodo del símbolo es **del usuario** | ✅ | la caja de la vista ✅ (y recalcula al cambiarla ✅) |
| Conectado a la simulación | ✅ | sale de la forma de onda de la corrida ✅ |
| Con oráculo | ✅ | una onda cuadrada da dos niveles y todos los tramos empiezan en el origen ✅ |

## 2. La idea

El ojo superpone los **tramos de un periodo** de la señal ✅: se parte la señal
en trozos de un periodo ✅ y cada trozo se dibuja desde el origen ✅ (así todos
los ojos se ven a la vez ✅ y se ve cuanto se abre ✅).

El oráculo del test es la **geometría** ✅: con una onda cuadrada de periodo `T`
los tramos son rectas horizontales a dos niveles ✅ y el tiempo de cada tramo va
de 0 a `T` ✅.

## 3. Lo declarado

- El **tope de tramos** (64 ✅) se aplica y **se dice** ✅ (el ojo se ve igual ✅,
  con menos superposición ✅).

## 4. Lo que queda de CI-7

Con esta ola quedan **hechos** todos los gráficos de §17.5 que el laboratorio
puede sostener ✅: forma de onda con cursores ✅, Bode ✅, Nyquist ✅, lugar de
raíces ✅ (en la página de control ✅), diagrama polo-cero ✅ (ídem ✅), Smith con
trayectorias ✅, curvas I-V y rectas de carga ✅, diagrama de ojo ✅ y espectro ✅.

Quedan **tres** cosas, y las tres dependen de trabajo de otras fases ✅:

- Los **parámetros S** ✅: su motor (la conversión de la red a `S` ✅) es de
  **CI-10.1** ✅ (la alta frecuencia) ✅.
- El **generador** de señales ✅ y el **trazador** ✅: son instrumentos de
  stimulating ✅ y de medida ✅; el generador encaja con CI-13 (los ejercicios con
  estímulo propio ✅) y el trazador con el CI-9 (los dispositivos ✅).
- Las **asíntotas superpuestas** del Bode ✅: las tiene que dar el servicio ✅
  (las esquinas del circuito ✅).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_ojo.py` (nuevo) | 7 |
| `tests/ -k circuits` | 1391 |
