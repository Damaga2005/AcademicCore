# Gate: CI-7 ola 7 — la curva de Nyquist

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (Nyquist) ·
Código: `src/academic_core/domain/engineering/circuits/nyquist.py` (nuevo),
`src/academic_core/ui/nyquist.py` (nuevo), `src/academic_core/ui/simulation.py`
· Pruebas: `tests/test_circuits_ci7_nyquist.py` (8).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La curva de Nyquist | ✅ | `circuits/nyquist.py` + `ui/nyquist.py` ✓ |
| El punto crítico (−1) marcado | ✅ | un **marcador nombrado** ✓, no solo color ✓ (§17.7 ✓) |
| El punto de arranque (ω → 0) marcado | ✅ | un segundo marcador ✓ |
| Conectado a la simulación | ✅ | la página de simulación la pinta ✓ |
| **Sin motor nuevo** | ✅ | sale del `BodeData` que la corrida ya traía ✓ |

## 2. La idea

La Nyquist es la trayectoria de `H(jω)` en el plano complejo ✓. El análisis
en alterna **ya traía** el Bode ✓ (con la magnitud en dB y la fase ✓), así que
la Nyquist sale de ahí ✓ **sin motor nuevo** ✓:

```
|H| = 10^(dB/20)      y      H = |H|·(cos φ + j·sin φ) ✓
```

El oráculo del test es esa misma cuenta **a mano** ✓: con −20 dB y 90° de
fase, `H = j·0,1` ✓ ✓ (comprobado con el trigonométrico **exacto** del repo,
`math.trig.decimal_cos` ✓, no con `math.cos` ✗).

Los puntos **sin** magnitud o sin fase (fallidos ✓) se saltan ✓: un punto
fallido no es un punto ✓.

## 3. Lo que queda de CI-7

- Los instrumentos: **generador**, **analizador de espectro** y **trazador** ✗.
- Los gráficos: **lugar de raíces**, **diagrama polo-cero**, **trayectorias en la
  carta**, **diagrama de ojo**, **espectro**, **diagrama de bloques** y
  **parámetros S** ✗ — el núcleo ya los soporta ✓.
- Las **asíntotas superpuestas** del Bode ✗ (las tiene que dar el servicio ✓).

## 4. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_nyquist.py` (nuevo) | 8 |
| `tests/ -k circuits` | 1363 |
