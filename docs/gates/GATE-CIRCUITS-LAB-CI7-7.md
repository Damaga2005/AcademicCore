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

## 5. Corrección (auditoría 2026-10-23)

Lo que esta puerta daba por bueno y no lo era:

- **Solo se dibujaba ω > 0.** El criterio de Nyquist necesita el contorno
  entero. Ahora el resultado trae el espejo `H(−jω) = conj(H(jω))`, que la
  vista dibuja en discontinua.
- **«ω → 0» no era ω → 0**: era el primer punto del barrido. El marcador se
  llama ahora «f mín» y el resultado lleva `f_min` y `f_max`.
- **El −1 se marcaba sin decir su alcance.** Solo decide la estabilidad si la
  `H` es la ganancia de lazo `L(jω)`, no la del circuito ya cerrado, y faltan
  los tramos de ω → 0 y ω → ∞ que el barrido no cubre. La vista lo dice
  (`ResultadoNyquist.aviso`) y no se da veredicto de estabilidad ni se cuentan
  vueltas.

Pruebas: `tests/test_circuits_ci7_nyquist.py` (9; nueva
`test_el_espejo_es_el_conjugado_para_frecuencias_negativas`). Detalle en
`GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.
