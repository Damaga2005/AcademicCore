# Gate: CI-9 ola 38 — semiconductores: movilidad de Ge y GaAs, Fermi-Dirac, diamante y C-V con ruido

Fecha: 2026-10-27 · Spec: §9.1, §9.2 · Rama: `claude/ci9-cierre-subolas`.
Cierra el §4 del gate CI9-33.

**Estado: hecha en su alcance.**

## 1. Matriz

| Ítem | Implementación | Segundo camino | Oráculo de las pruebas | Resultado |
|---|---|---|---|---|
| µ(N) de GaAs (e, h) | `dispositivos_ext.MOVILIDAD`, `movilidad` | — | transcripción con **mpmath** desde las constantes citadas (Sotoodeh, Khalid, Rezazadeh, *J. Appl. Phys.* 87, 2890, 2000); anclaje independiente: ≈ 340 cm²/V·s de huecos con 2·10¹⁶ cm⁻³ (trabajo que cita el modelo) | 1e-40; anclaje ±1 % |
| µ(N) de electrones de Ge | idem (Hilsum, *Electron. Lett.* 10, 1974, vía Ioffe NSM) | — | mpmath | 1e-40 |
| µ_p(N) de Ge | — | — | — | **no hay ley publicada contrastada**: solo como minoritario despreciable (< 1e-6 de σ), si no **falla cerrado**; se da el intervalo de R |
| Barra de Ge y GaAs | `calc_resistencia_barra(material=…)` | R por dos vías, n·p = n_i² | fórmula en mpmath | 1e-15 |
| `F_{1/2}(η)` | `fermi_dirac_medio` | doble exponencial / serie (η ≤ −1) y Gauss-Legendre graduado | **mpmath** `−Li_{3/2}(−e^η)` (12 η de −80 a 200) | 1e-24 y 1e-18 |
| Neutralidad degenerada | `calc_portadores_fd` | la otra cuadratura en el mismo E_F | **mpmath** `findroot` con polylog (5 casos) | E_F a 1e-20 eV |
| Diamante, cualquier familia | `calc_cristal` (`_diamante_general`) | conteo exacto de nudos en el plano | conteo geométrico por **disco** (6 familias de índice alto); coplanaridad de subredes | 3 % (disco); 1e-30 |
| N(W) de C-V con ruido | `semiconductores.calc_cv_perfil` | ecuaciones normales exactas (Fraction) | **numpy** `polyfit`; **Monte Carlo** de cobertura (200 réplicas × 24 ventanas, t de Student al 95 %) | pendientes 1e-9; cobertura 91–99 % |

## 2. Hallazgos

- Los dos ajustes publicados de electrones de GaAs (Sotoodeh frente a
  Hilsum) difieren hasta un **32 %** en 1e14–1e18 cm⁻³: es la incertidumbre
  del modelo empírico y se declara.
- Si 1e16 cm⁻³: Boltzmann yerra E_F en kT·e^η/2√2 ≈ 3 µeV (primer orden),
  medido.
- ti.com, ioffe.ru y researchgate.net no son accesibles desde el entorno
  (política de red): los datos se tomaron de fragmentos de búsqueda.

## 3. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_ola38_semiconductores.py -q -n 4` | **45 passed** |
| regresión `ci34`, `ci9_1`, `ci8`, `ci3x` | **442 passed** |

## 4. Lo que no está probado

µ_p(N) del Ge (no se calcula: falla cerrado); la ionización incompleta y la
reducción del gap por dopaje en degeneración; Caughey-Thomas con
temperatura distinta de 300 K para Ge/GaAs.

> Revisado en `GATE-CIRCUITS-LAB-CI9-42.md` (cierre de CI-9): estado actual de esta limitación allí.
