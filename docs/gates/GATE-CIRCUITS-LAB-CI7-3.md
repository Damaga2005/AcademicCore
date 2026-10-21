# Gate: CI-7 ola 3 — la curva de un barrido

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5, §8 (los análisis
que se ven) · Código: `src/academic_core/ui/sweep.py` (nuevo),
`src/academic_core/ui/simulation.py` · Pruebas:
`tests/test_circuits_ci7_sweep.py` (6).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La curva de un barrido se ve | ✅ | `ui/sweep.py` + el cableado en la página de simulación ✓ |
| Los puntos **fallidos** no se dibujan | ✅ | un fallo es `None` ✓, nunca 0 ✓ (el dominio lo garantiza ✓) |
| El eje y las unidades llevan etiqueta | ✅ | `axis_label` y `unit_label` ✓ |
| Tabla de datos (§17.7) | ✅ | la segunda pestaña ✓ |
| Conectado de punta a punta | ✅ | la prueba de integración corre el servicio y comprueba la curva ✓ |

## 2. Lo que faltaba

La página de simulación **ya ejecutaba** el barrido en continua ✓ (el análisis
`DC_SWEEP` ✓) pero **sin el visor del barrido** ✓ → la corrida no traía la
curva ✓ → no había nada que pintar ✓. Dos cosas:

1. la página pide ahora el instrumento `sweep_viewer` ✓ (con su sonda ✓, que el
   modelo exige ✓) y la sonda del nodo de salida ✓;
2. `ui/sweep.py` pinta el `SweepData` ✓ sobre el núcleo compartido ✓.

Los datos los da el dominio (`lab.instruments.evaluate_sweep_viewer` ✓, que
reutiliza el resultado del motor **sin recalcular** ✓); la vista solo los
pinta ✓.

## 3. La prueba de integración

`test_la_corrida_del_barrido_trae_la_curva` ✓ corre el **servicio** de verdad ✓
(la app ✓, el análisis ✓, el instrumento ✓) y comprueba que la lectura trae el
`SweepData` ✓ y que la curva es la del divisor ✓ (al doblar `V1` se duplica la
tensión de salida ✓: de 0 a 2,5 V ✓).

Es la prueba que faltaba antes: hasta ahora se comprobaba el widget con datos
fabricados ✓, pero **no** que la corrida real trajera la curva ✓.

## 4. Lo que queda de CI-7

- **Las asíntotas superpuestas** del §17.5 ✗: las tiene que dar el servicio
  (el `BodeResult` certificado lleva puntos, cortes y bandas ✓, pero no las
  esquinas ✗).
- Los gráficos que faltan: **Nyquist**, **lugar de raíces**, **diagrama
  polo-cero**, **Smith**, **curvas I-V y rectas de carga**, **diagrama de
  ojo**, **espectro**, **diagrama de bloques** y **parámetros S** ✓ — el núcleo
  compartido ya los soporta ✓.
- Los instrumentos que faltan: **generador**, **multímetro**, **analizador de
  espectro** y **trazador** ✓.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_sweep.py` (nuevo) | 6 |
| `tests/ -k circuits` | 1330 |
