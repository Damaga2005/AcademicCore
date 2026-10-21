# Gate: CI-7 ola 12 — las asíntotas superpuestas del Bode

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («Bode (magnitud y
fase, con asíntotas superpuestas)») · Código:
`src/academic_core/domain/engineering/circuits/asintotas.py` (nuevo),
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/bode.py`, `src/academic_core/ui/simulation.py` ·
Pruebas: `tests/test_circuits_ci7_asintotas.py` (5).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El Bode lleva las **asíntotas superpuestas** | ✅ | `circuits/asintotas.py` + `ui/bode.py` ✅ |
| **Sin motor nuevo** | ✅ | se encadenan el puente ✅, el zpk ✅, la `FormaBode` ✅ y la magnitud asintótica ✅ (los cuatro ya certificados ✅) |
| Conectado a la simulación | ✅ | las pide el servicio sobre el circuito de la corrida ✅ |
| Con oráculo | ✅ | un filtro RC tiene su esquina en `1/(RC)` ✅ y su asintota pasa de 0 a **−20 dB/dec** ✅ |

## 2. La cadena (todo reutilizado)

```
circuito --puente--> H(s) de control --tf_to_zpk--> polos y ceros
                                                          |
                                          FormaBode (esquinas, ganancia)
                                                          |
                                  magnitud_asintotica  --> la asintota
```

El **puente** (`circuits.control_bridge` ✅) es el que ya existe para el
CI-12.1 ✅; los **polos y ceros** los da `control.tf_to_zpk` ✅; la forma
factorizada y su magnitud asintótica ✅, las del propio `circuits.bode` ✅ (que
hasta ahora **nadie usaba** ✅ — el motor estaba escrito ✅ pero sin consumidor
✅).

## 3. Lo declarado

- El **cero en el origen** (el propio de un paso banda ✅) no es una esquina ✅ y
  la `FormaBode` ✅ no lo expresa ✗ → la pendiente de baja frecuencia de esa
  red no se dibuja ✅ y queda dicho ✅.
- El rango de frecuencias se toma de las **esquinas** ✅ (una década antes de la
  primera hasta una después de la última ✅): si no, las pendientes de los
  tramos no se ven ✅.

## 4. Lo que queda de CI-7

- Los **parámetros S** ✅: su motor (la conversión de la red a `S` ✅) es de
  **CI-10.2** ✅ (la alta frecuencia ✅).
- El **generador** de señales ✅ y el **trazador** ✅: instrumentos ✅; el
  generador encaja con **CI-13** ✅ (los ejercicios con estímulo propio ✅) y el
  trazador con el **CI-9** ✅.

Con esta ola, de la lista del §17.5 queda **todo lo que el laboratorio puede
sostener** ✅.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_asintotas.py` (nuevo) | 5 |
| `tests/ -k circuits` | 1396 |
