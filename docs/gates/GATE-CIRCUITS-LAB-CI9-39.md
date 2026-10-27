# Gate: CI-9 ola 39 — op-amp real: hojas, deriva térmica, CMRR/PSRR(f), dos polos y carga capacitiva

Fecha: 2026-10-27 · Spec: §10.5, CI-AN-20 a 23 · Rama: `claude/ci9-cierre-subolas`.
Cierra el §3 del gate CI9-34.

**Estado: hecha en su alcance.**

## 1. Hojas de datos

Cada fila de `opamp_lab.OPAMPS` lleva `_fuente` y `_contrastado`. Contrastado
con fragmentos de las hojas (ti.com no es accesible desde el entorno):

| Op-amp | Corregido | Contrastado | Sin contrastar |
|---|---|---|---|
| 741 (TI LM741) | PSRR 90 → **96 dB** | A0, GBW, Vos, IB, Ios, CMRR, PSRR | SR, Ri, Ro, Vsat, TCVos |
| TL081 | — | GBW, SR, IB, Ios, Ri, CMRR, PSRR, TCVos (onsemi; ST da 10 µV/°C) | A0, Vos, Ro, Vsat |
| LM358 (TI) | GBW 1 → **0,7 MHz**, Vos 2 → **3 mV**, IB 45 → **20 nA**, Ios 5 → **2 nA**, CMRR 85 → **80 dB** (eran de National) | A0, GBW, SR, Vos, IB, Ios, CMRR, PSRR, TCVos | Ri, Ro, Vsat |
| OPA277 | A0 140 → **134 dB** | todos salvo Ri, Ro, Vsat | Ri, Ro, Vsat |

## 2. Matriz

| Ítem | Implementación | Segundo camino | Oráculo de las pruebas | Resultado |
|---|---|---|---|---|
| Deriva de Vos e IB con T | `opamp_real_ext.deriva_termica` | MNA de continua con fuentes | **sympy** (5 casos); **ngspice `.op`** | 1e-25; 5e-8 (cifras de `wrdata`) |
| CMRR/PSRR(f) | `rechazo_en_frecuencia` | MNA de alterna con E/H/C | **sympy** (5 casos); **ngspice** | 1e-25; 1e-6 |
| Dos polos: fH, margen, pico | `respuesta_dos_polos` | MNA con dos RC | **mpmath** propio (4 casos); **ngspice** | 1e-25 / 1e-20°; 1e-6 |
| Margen con CL | `carga_capacitiva` | MNA con el lazo abierto en la fuente interna | **mpmath** (4 casos); **ngspice** (lazo abierto) | 1e-20°; 1e-4° |

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola39_opamp_real.py -q -n 4` | **28 passed** |
| regresión `ci9_6_opamp`, `ci9_6_ngspice` | **41 passed** |

## 4. Lo que no está probado

Los campos marcados «sin contrastar» de la tabla; IB(T) de las entradas
bipolares (sin dato `tcib` se declara no modelada); CMRR/PSRR con más de un
polo.

> Revisado en `GATE-CIRCUITS-LAB-CI9-42.md` (cierre de CI-9): estado actual de esta limitación allí.
