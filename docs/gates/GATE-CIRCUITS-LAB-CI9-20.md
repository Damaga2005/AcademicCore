# Gate: CI-9 ola 20 — GBW finita en el MNA (§10.11, «Cuidado»)

Fecha: 2026-10-23 · Código: `circuits/filtros_topologias.py` (`OpAmpReal`,
macromodelo en `componentes_netlist`), `circuits/filtros.py` · Pruebas:
`tests/test_circuits_ci9_filtros_reales.py`.

Cierra el límite F14 de `GATE-CIRCUITS-LAB-CI9-16.md`: hasta ahora la GBW
solo entraba por la regla `20·f0·Q`.

## 1. Matriz

| # | Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|---|
| B1 | Macromodelo de un polo | Cada `O` se sustituye por `E` (ganancia `A0` sobre `v+ − v−`), un RC con polo `ωa = 2π·GBW/A0` y un seguidor `E` de ganancia 1 | Seguidor del RC frente a la expresión cerrada `H_RC · A/(1+A)` a 50 kHz (≤ 1e-40) | Hecho |
| B2 | Filtro con op-amps reales | Cascada resuelta por MNA en los bordes y en la banda de paso muestreada (en paso alto y banda, hasta 10× el borde inferior) | Con `A0 = GBW = 1e12` coincide con el ideal (≤ 1e-6 dB); con `GBW = 20 kHz` la verificación falla | Hecho |
| B3 | Verificación | «con op-amps de GBW finita (un polo, MNA) se sigue cumpliendo la especificación» y la desviación máxima frente al ideal | Filas `Op-amp real · …` | Hecho |
| B4 | Regla `20·f0·Q` | Se conserva como hipótesis del spec | — | Sin cambio |

## 2. Cifras (Chebyshev I paso bajo, 1 kHz / 2 kHz, 1 dB / 40 dB, `A0 = 1e5`)

| GBW | Atenuación en fp | Atenuación en fs | Desviación máx. | Regla 20·f0·Q | MNA cumple |
|---|---|---|---|---|---|
| 10 MHz | 1,01106 dB | 45,3206 dB | 0,0146 dB | sí | **no** |
| 1 MHz | 1,07396 dB | 45,4479 dB | 0,1419 dB | sí | **no** |

**Lectura**: Chebyshev I y el elíptico ponen `Ap` **exactamente** en `fp`;
no queda margen y cualquier efecto real (aquí, `1/A0` y la GBW) lo supera.
La regla práctica dice que sí y el circuito dice que no: las dos cosas son
ciertas y se muestran juntas. Para tener margen hay que diseñar con un `Ap`
algo menor que el de la especificación.

## 3. Límites declarados

- Un solo polo: sin slew rate, offset, impedancia de salida, CMRR ni ruido.
- En paso alto la banda de paso se muestrea solo hasta 10× `fp`: más arriba
  la GBW la corta siempre, y eso se declara en la convención.
- El macromodelo añade tres elementos por op-amp; el MNA tarda más, pero en
  los casos medidos el diseño completo sigue por debajo de 3 s.

## Comprobaciones ejecutadas (olas 17–20, local, Linux, Python 3.13, sin ngspice)

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros*.py tests/test_ux_engineering.py tests/test_architecture.py -n 4` (código final) | 174 pasan |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa, antes de añadir la fila de desviación por GBW) | 13 218 pasan, 0 fallos, 139 saltadas, 1 xfail |

Las pruebas `external` (ngspice real) y CI no se han ejecutado.
