# Gate: CI-7 ola 2 — el diagrama de Bode

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (Bode con
asíntotas superpuestas), §17.7 · Código: `src/academic_core/ui/bode.py` (nuevo),
`src/academic_core/ui/simulation.py` · Pruebas:
`tests/test_circuits_ci7_bode.py` (6).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| Bode de **magnitud y fase** con dos ejes | ✅ | `ui/bode.py`: la dB a la izquierda y la fase a la derecha ✓ |
| Eje de frecuencia **logarítmico** | ✅ | `Ejes.x_log` ✓ |
| **Banda de paso** marcada | ✅ | los cursores `bandwidth_lo/hi` ✓ y el resumen en texto ✓ |
| Marcadores nombrados | ✅ | `Cursor(x, "paso")` ✓ |
| **Tabla de datos** (§17.7) | ✅ | la segunda pestaña ✓ |
| Conectado a la simulación | ✅ | el análisis `AC_SWEEP` **ya pedía** el instrumento de respuesta en frecuencia ✓; ahora se pinta ✓ |

## 2. Lo que ya estaba y lo que faltaba

La corrida del análisis en alterna **ya traía** el `BodeData` ✓ (el dominio lo
construye en `lab.instruments.evaluate_fr_viewer` ✓ a partir del Bode
certificado ✓) y la página de simulación **ya pedía** ese instrumento ✓ — pero
los datos **no se veían** ✗: la vista solo enseñaba el texto de las medidas ✓.
Esta ola los pinta ✓.

El widget es una **vista** ✓: no calcula ni un milímetro ✓ (los datos, las
fases y la banda vienen del dominio ✓).

## 3. Lo que queda de CI-7

- **Las asíntotas superpuestas** que pide el §17.5 ✗: salen del circuito (sus
  esquinas ✓) y el `BodeData` no las trae ✗ → hace falta que el servicio las
  dé ✓ → ola siguiente ✓.
- El **Nyquist**, el **lugar de raíces**, el **diagrama polo-cero**, el
  **Smith**, las **curvas I-V** y rectas de carga, el **diagrama de ojo**, el
  **espectro**, el **diagrama de bloques** y los **parámetros S** ✓: el núcleo
  ya los soporta ✓ (es lo que se dijo en la ola 1 ✓) ✓.
- Los instrumentos que faltan: **generador**, **multímetro**, **analizador de
  espectro** y **trazador** ✓.

## 4. Las pruebas

`tests/test_circuits_ci7_bode.py` (6) ✓: las dos curvas con su eje ✓, el eje
logarítmico ✓, la banda marcada ✓, el texto de la banda ✓, la pestaña de
datos ✓, un punto sin fase **no rompe** la curva ✓ y la tabla lleva las dos
curvas ✓.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_bode.py` (nuevo) | 6 |
| `tests/ -k circuits` | 1324 |
