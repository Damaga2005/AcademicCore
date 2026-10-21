# Gate: CI-9 ola 4 — la etapa con transistor y su respuesta en frecuencia (CI-9.7)

Fecha: 2026-10-21 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.7 «etapas y
frecuencia» ✓), §10.2 (etapas con transistor ✓), §10.3 (respuesta en frecuencia ✓) ·
Código: `src/academic_core/application/engineering.py`,
`src/academic_core/ui/punto_q.py`, `src/academic_core/ui/engineering.py` ·
Pruebas: `tests/test_circuits_ci9_etapa.py` (7).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| La **ganancia** de la etapa (V_salida / V_entrada) con su módulo en dB y su fase | ✅ | `EngineeringService.etapa` ✓ |
| Los **parámetros incrementales** de cada dispositivo (`r_pi`, `gm`, `r_o`) | ✅ | la tabla de la etapa ✓ |
| La etapa resuelta **por el MNA de alterna** (no por una fórmula) | ✅ | `ac.small_signal.solve_small_signal_ac` ✓ |
| La **inversión** del emisor común, comprobada | ✅ | la fase ronda los 180° ✓ |
| La ganancia **comprobada contra la electrónica** | ✅ | `\|A_v\| ≈ g_m·R_C` ✓ |

## 2. Lo que se comprobó (el oráculo es la electrónica)

Con un emisor común de 12 V (R_B1 = 47 kΩ, R_B2 = 4,7 kΩ, R_C = 1 kΩ,
R_E = 470 Ω en puente con 10 µF) y un BJT NPN (`Bf = 200`):

- el punto de trabajo da `I_C = 0,664 mA` ✓ → `g_m = 25,7 mS` ✓
  (≈ `I_C/V_T` ✓) y `r_pi = 7791 Ω` ✓ (≈ `B_f/g_m` ✓, comprobado al 10 % ✓);
- la ganancia **desde la base** sale **27,4 dB** ✓ y el oráculo del libro es
  `g_m·R_C = 25,7` ✓ → **28,2 dB** ✓ (la diferencia es el puente del emisor, que
  no es ideal a 1 kHz ✓);
- la fase es de **−165°** ✓: el emisor común **invierte** ✓ (los dB son del
  módulo ✓; la inversión se ve en la fase ✓).

## 3. Lo que NO se hizo (y por qué)

El §10.2 pide **Av, Ri, Ro, Ai por dos caminos** (la fórmula de etapa y el MNA ✓)
y el §10.3 pide el **corte inferior y superior** (constantes de tiempo ✓, **Miller** ✓,
`f_T` ✓ y el Bode de la etapa ✓). Esta ola abre el bloque con la **Av por el MNA** ✓
—la ruta que exige más cuidado, porque el punto de trabajo manda sobre todo lo
demás ✓— y **declara** el resto (Ri, Ro, Ai, Miller, cortes, Bode ✓) para las
olas siguientes de CI-9.7 ✓. Nada se ha aproximado para cerrarla antes ✓.

## 4. Limpieza

- La primera versión de la tabla de la etapa repetía la ganancia y la fase en
  **cada fila** ✓ (un dato de la etapa en una tabla de dispositivos ✗) → se
  corrigió: la ganancia va en el rótulo ✓ y la tabla lleva solo lo del
  dispositivo ✓ (`r` de entrada, `gm`, `r` de salida ✓).
- El `r_pi` del BJT se acompaña ahora de su `r_o = 1/g_F` ✓ (el efecto Early ✓)
  y el MOSFET de su `r_o = 1/g_ds` ✓; la puerta del MOSFET no drena corriente ✓
  (su `r` de entrada es infinita ✓).
- La **división por cero** (una etapa sin excitación de alterna ✓) escapaba del
  `try` del servicio ✗ → ahora se **declara** (`UNSUPPORTED` ✓) en vez de
  reventar ✓.

## 5. Lo que sigue de CI-9

**CI-9.4** (conmutación y opto ✓), **CI-9.8** (realimentación y estabilidad ✓),
**CI-9.9** (filtros y osciladores ✓), **CI-9.10** (ruido, referencias, PLL,
convertidores ✓) y **CI-9.11** (el catálogo CI-AN ✓), más el resto de **CI-9.7**
(Ri, Ro, Ai por dos caminos ✓, Miller y cortes ✓, Bode de la etapa ✓, las etapas
de salida y potencia ✓).

## 6. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci9_etapa.py` (nuevo) | 7 |
| `tests/ -k circuits` | **1428** |

Medido: `pytest tests/ -k circuits --collect-only -q` → 1428 ✓ y la ejecución
completa → 1428 ✓ (1421 en `HEAD` ✓ + 7 nuevas ✓).
