# Gate: CI-9 — paso fino de ngspice en los nº 6, 7 y 8 (Pierce con cristal)

Fecha: 2026-10-31 · Rama: `claude/ci9-54-shooting-log0`. Sigue a CI9-56 §1 y §7. Linux, Python 3.13, scipy 1.18.
**Todo local, no es CI.** Medidas con `tests/circuits_familia_limpio.py ppc <n>`, no pruebas del repositorio.

## 1. Resultado

σ de ngspice (1/s) con `uic` sobre la órbita exacta, CE = umbral del shooting (shooting: ≈ 0), 20 000 ciclos:

| Nº | ngspice | 100 ppc | 200 ppc | 400 ppc |
|---|---|---|---|---|
| 6 | 42 | −1,34 | −1,78 | −0,46 |
| 7 | 42 (CI9-56) | −2,31 | −2,45 | −1,37 |
| 7 | **47** | −2,31 | −2,45 | −1,37 |
| 8 | 42 | −1,29 | −3,25 | −1,49 |

## 2. Lo que se puede decir

* **Nº 7: ngspice 47 da los mismos valores que la 42** (idénticos en las cifras impresas). El desacuerdo del nº 7 **no depende de la versión de ngspice** entre estas dos.
* **Hipótesis descartada: la VAF.** El `.model` del netlist lleva `VAF=1e9` (`circuits_familia_limpio.py`, líneas 83 y 114), de modo que el efecto Early es del orden de 10⁻⁸ y no puede explicar un residuo de ~1 1/s.
* **Los nº 6, 7 y 8 no convergen de forma monótona** al afinar el paso (nº 8: −1,29 → −3,25 → −1,49; nº 6: −1,34 → −1,78 → −0,46). La dispersión entre pasos (hasta ≈ 2 1/s) supera la resolución de ≈ 0,5 1/s medida con el Colpitts; para el Pierce la resolución del ajuste es peor (residuos de 0,008–0,026) y **no se midió**.
* Todos los valores son negativos (ngspice más estable que el shooting). Con las pendientes de CI9-56 §1 (1,7–2,7·10⁴ 1/s por unidad relativa de CE), −1 a −1,5 1/s equivalen a un umbral de ngspice ≈ 4·10⁻⁵ a 9·10⁻⁵ por encima; es la magnitud del desacuerdo, y no se distingue de una diferencia real pequeña ni de ruido del ajuste.

## 3. No establecido

* La causa del desacuerdo del nº 7 (ni versión ni VAF); si es ngspice sin converger, una diferencia real de modelo o la resolución del ajuste.
* Que el dominio coincida con ngspice en los nº 6–8 a mejor que ~10⁻⁴ (no se midió el umbral de ngspice, solo σ en un punto).
* Nº 0, 2, 4; Pierce con GP; Hartley con GP frente a una referencia; ítem 12; cotas K = 12; CI de GitHub (sin cambios respecto a CI9-56 §7).

## 4. Comandos

`PYTHONPATH=src python tests/circuits_familia_limpio.py ppc 6|8` (ngspice 42) y, con el prefijo de ngspice 47 al principio del `PATH`, `ppc 7`.
