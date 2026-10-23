# Gate: CI-9 ola 19 — series E y sensibilidad (§10.11, paso 4 del solver)

Fecha: 2026-10-23 · Código: `circuits/filtros.py` (`valores_serie`,
`normaliza_serie`, `_sensibilidades`, `_etapa_redondeada`),
`circuits/filtros_topologias.py` (`tf_de_componentes`, `omega0_q`) ·
Pruebas: `tests/test_circuits_ci9_filtros_reales.py` (20, compartido con la
ola 20).

Cierra el límite F13 de `GATE-CIRCUITS-LAB-CI9-16.md`.

## 1. Matriz

| # | Elemento | Implementación | Evidencia | Estado |
|---|---|---|---|---|
| E1 | Series E6, E12, E24 | Tabla de la norma (no salen de una fórmula) | Comparadas con la tabla IEC 60063 copiada a mano en la prueba | Hecho |
| E2 | Series E48, E96 | `10^(i/N)` redondeado a tres cifras | 16 primeras y 8 últimas de E96 frente a la tabla de la norma | Hecho |
| E3 | Redondeo | El valor de la serie más cercano en escala logarítmica (`max(v/m, m/v)`), incluso cruzando de década | 6 casos a mano | Hecho |
| E4 | Recomprobación con valores de la serie | Cada etapa se reescribe con sus valores redondeados (`tf_de_componentes`), se recalculan `f0`, `Q`, Ap y As (bordes y muestreo) y el netlist redondeado pasa por el MNA | La atenuación en fp recalculada en la prueba por MNA del circuito redondeado coincide (1e-20 dB); una serie gruesa (E6) en un Chebyshev de orden 8 **incumple** y la verificación lo dice | Hecho |
| E5 | Sensibilidades `S^ω0_x`, `S^Q_x` | Diferencia central relativa (`h = 1e-20`, 50 cifras) sobre la `H(s)` escrita con los componentes | Valores del libro: Sallen-Key de R iguales (−½; ±½; 0), MFB (R1 no influye en ω0), Tow-Thomas (`S^Q_R2 = 1`, `S^ω0_R6 = +½`); homogeneidad `ΣS^ω0_R = ΣS^ω0_C = −1`, `ΣS^Q = 0` en el dominio y en las pruebas | Hecho |
| E6 | Peor caso con tolerancias | `Δf0/f0 ≈ Σ\|S^ω0\|·tol` y `ΔQ/Q ≈ Σ\|S^Q\|·tol` (lineal) con `tol_r` (1 %) y `tol_c` (5 %) por defecto | Sallen-Key de orden 2: 0,06 y 0,05, a mano | Hecho (lineal, declarado) |

## 2. Cifras (Butterworth paso bajo `n = 8`, 1 kHz / 2 kHz, 1 dB / 40 dB, C = 10 nF)

| Series (R / C) | Atenuación en fp | Atenuación en fs | ¿Cumple? |
|---|---|---|---|
| ideal | 1 dB | 42,2968 dB | sí |
| E96 / E12 | 0,63577 dB | 42,63675 dB | sí |
| E24 / E6 | 2,23593 dB | 42,18765 dB | **no** (Ap) |

## 3. Límites declarados

- El peor caso es la aproximación lineal de primer orden; no hay Monte Carlo
  de tolerancias en los filtros.
- Los condensadores derivados del diseño (p. ej. `C1 = 4Q²·C2` en
  Sallen-Key) también se redondean a su serie; no se busca la combinación
  de valores de la serie que mejor conserva `f0` y `Q`.
- La ganancia de ajuste se mantiene ideal al redondear.

## Comprobaciones ejecutadas (olas 17–20, local, Linux, Python 3.13, sin ngspice)

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_filtros*.py tests/test_ux_engineering.py tests/test_architecture.py -n 4` (código final) | 174 pasan |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa, antes de añadir la fila de desviación por GBW) | 13 218 pasan, 0 fallos, 139 saltadas, 1 xfail |

Las pruebas `external` (ngspice real) y CI no se han ejecutado.
