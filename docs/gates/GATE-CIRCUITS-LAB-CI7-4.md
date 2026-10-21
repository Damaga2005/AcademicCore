# Gate: CI-7 ola 4 — la curva I-V con su recta de carga

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («curvas I-V y
rectas de carga») · Código:
`src/academic_core/domain/engineering/circuits/tramos.py`,
`src/academic_core/ui/iv.py` (nuevo), `src/academic_core/ui/plot.py`,
`src/academic_core/ui/engineering.py`,
`src/academic_core/application/engineering.py` · Pruebas:
`tests/test_circuits_ci7_iv.py` (10).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La curva I-V del diodo | ✅ | `circuits.tramos.caracteristica_i_v` ✓ |
| La **recta de carga** | ✅ | del equivalente de Thévenin de la red que rodea al diodo ✓ |
| El **punto de operación** (el corte) | ✅ | marcado y en texto ✓ |
| Conectado a la interfaz | ✅ | el botón «Curva I-V…» del panel de ingeniería ✓ y el servicio ✓ |
| Los **marcadores nombrados** del núcleo | ✅ | implementados en esta ola (el §17.5 los pide ✓) |

## 2. La física, verificada a mano

Con la red exterior `V2 = 5 V` en serie con `R2 = 1 kΩ` y un diodo con
`Vγ = 0,7 V` ✓:

- el **Thévenin** de la red exterior (sin la fuente de excitación y sin el
  diodo ✓) es `Vth = 5 V`, `Rth = 1 kΩ` ✓;
- la **recta de carga** va de `(0 A, 5 V)` a `(5 mA, 0 V)` ✓;
- el diodo conduce con `0,7 V` ✓ → la corriente es `(5 − 0,7)/1k = 4,3 mA` ✓;
- el **punto de operación** que da el motor: `(4,3 mA, 0,7 V)` ✓ — **exactamente
  el cálculo a mano** ✓.

El corte se busca por el **cambio de signo** de `vo(i) − (Vth − i·Rth)` entre
puntos consecutivos ✓ y se interpola linealmente dentro del tramo ✓ — la
característica a tramos es lineal a tramos ✓, así que la interpolación es
exacta dentro de él ✓.

## 3. Dos cosas que hubo que arreglar por el camino

1. **El Thévenin no se puede calcular sobre el circuito con el diodo** ✗: el
   motor rechaza los no lineales ✓. Ahora se calcula sobre la **red sin la
   fuente de excitación ni los diodos** ✓ (esa fuente es el barrido, no parte de
   la red ✓).
2. Los **marcadores nombrados** que el §17.5 pide y que la ola 1 anunciaba
   **no estaban implementados** ✗ → ahora sí ✓ (`Marcador` en el núcleo ✓, con
   su cruz y su etiqueta ✓).

## 4. Lo declarado

- El modelo del diodo es el **VGAMMA** con el `Vγ` que indique el usuario ✓ —
  una **simplificación declarada** ✓ (el diodo idealizado, no el de Shockley ✓).
- El corte se interpola **linealmente** ✓ (exacto dentro del tramo ✓, no fuera
  de él ✓).

## 5. Lo que queda de CI-7

- Las **asíntotas superpuestas** del Bode ✗ (las tiene que dar el servicio ✓).
- Los gráficos que faltan: **Nyquist**, **lugar de raíces**, **diagrama
  polo-cero**, **Smith**, **diagrama de ojo**, **espectro**, **diagrama de
  bloques** y **parámetros S** ✓ — el núcleo ya los soporta ✓.
- Los instrumentos que faltan: **generador**, **multímetro**, **analizador de
  espectro** y **trazador** ✓.

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_iv.py` (nuevo) | 10 |
| `tests/ -k circuits` | 1340 |
