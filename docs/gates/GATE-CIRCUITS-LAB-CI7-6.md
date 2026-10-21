# Gate: CI-7 ola 6 — el multímetro

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (los
instrumentos: osciloscopio ✓, generador ✗, multímetro ✓, analizador de
espectro ✗, trazador ✗) · Código: `src/academic_core/ui/meter.py` (nuevo),
`src/academic_core/ui/simulation.py` · Pruebas:
`tests/test_circuits_ci7_multimetro.py` (5).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El multímetro como instrumento | ✅ | `ui/meter.py`: las lecturas de la corrida en tabla ✓ |
| La lectura **fallida** se dice fallida | ✅ | un `None` es «—» con su estado y su motivo ✓ — **nunca un 0** ✓ |
| Conectado | ✅ | la página de simulación lo muestra siempre ✓ |
| Los datos los da el dominio | ✅ | `lab.instruments.evaluate_meter` ✓ / `evaluate_transient_meter` ✓ |

## 2. Por qué este instrumento y no otro

La página de simulación **ya pedía** el voltímetro ✓ (`InstrumentKind.VOLTMETER` ✓)
en los análisis de punto de operación y transitorio ✓, y la corrida **ya traía**
las medidas ✓ — pero la vista las enseñaba **como texto suelto** ✓
(`• vdc [ok] 2,5 V` ✓), sin tabla ✓ y sin el motivo del fallo ✓.

El multímetro las presenta en **tabla** ✓ (magnitud, valor, unidad, estado ✓) ✓
y hace visible el **por qué** de un fallo ✓.

## 3. Lo que queda de CI-7

- Los instrumentos: **generador**, **analizador de espectro** y **trazador** ✗
  (el osciloscopio ✓ y el multímetro ✓ ya están ✓).
- Los gráficos: **Nyquist**, **lugar de raíces**, **diagrama polo-cero**,
  **trayectorias en la carta**, **diagrama de ojo**, **espectro**, **diagrama de
  bloques** y **parámetros S** ✗ — el núcleo ya los soporta ✓.
- Las **asíntotas superpuestas** del Bode ✗ (las tiene que dar el servicio ✓).

## 4. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_multimetro.py` (nuevo) | 5 |
| `tests/ -k circuits` | 1355 |
