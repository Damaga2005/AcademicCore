# Gate: CI-7 ola 14 — el trazador de curvas y los parámetros S

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §8.10 (trazador de curvas:
`Id-Vds`, `Ic-Vce`, `IV`, con rango y límite de potencia) y §17.5 (parámetros S,
rectangular y polar) · Código: `src/academic_core/domain/engineering/circuits/trazador.py`,
`src/academic_core/domain/engineering/circuits/parametros_s.py`,
`src/academic_core/application/engineering.py` (`trazador`, `parametros_s`),
`src/academic_core/ui/trazador.py`, `src/academic_core/ui/sparams.py`,
`src/academic_core/ui/engineering.py` · Pruebas: `tests/test_circuits_ci7_trazador.py` (25),
`tests/test_circuits_ci7_sparams.py` (18).

Son los dos ítems que `GATE-CIRCUITS-LAB-CI7-CIERRE.md` dejaba fuera.

## 1. Trazador de curvas

| Criterio | Estado | Evidencia |
|---|---|---|
| Diodo: I-V con su signo | ✅ | barrido de `mna.diode.shockley_current`; comparado con Shockley en `mpmath` (40 dígitos) en 13 puntos de −0,5 a 0,7 V, error relativo ≤ 1e-12 |
| BJT: familia `Ic-Vce` por escalones de `Ib` | ✅ | `Vbe` de cada punto por bisección sobre `mna.bjt.bjt_terminal_currents`; comparado con la **formulación de transporte** de Ebers-Moll resuelta aparte en `mpmath` (otra forma de las ecuaciones), error relativo ≤ 1e-9 en 20 puntos |
| MOSFET: familia `Id-Vds` por escalones de `Vgs` | ✅ | `mna.mosfet.mos_terminal_currents`; óhmica y saturación comparadas con la ley cuadrática a mano |
| Límite de potencia | ✅ | cada curva se detiene al superar `\|V·I\| > P_max`; se guarda el punto de corte y se dibuja `I = P_max/V`; todas las muestras dibujadas cumplen `\|V·I\| ≤ P_max` (prueba) |
| PNP y PMOS | ✅ | se trazan en magnitudes; iguales a su espejo NPN/NMOS (prueba) y se avisa |
| Segundo camino interno | ✅ | inversa del diodo; KCL, `Ib` hallada = impuesta e `Ic/Ib → βF` en el BJT; `Id(0) = 0`, continuidad en `Vds = Vov` y ley cuadrática en el MOSFET; si una comprobación falla, el estado es `UNVERIFIED` |
| Entradas malas | ✅ | `float`, rango al revés, < 2 puntos, `P_max ≤ 0`, polaridad desconocida, escalones negativos, vacíos, repetidos o > 12, `λ < 0` → `EntradaInvalida` |
| Servicio, vista y botón | ✅ | `EngineeringService.trazador` con los valores por defecto del formulario; `TrazadorPanel` (familia, hipérbola, marcadores de corte, verificación); botón «Trazador de curvas…» |

**Prueba de mutación** (manual, no automatizada): multiplicar la `Ic` del BJT por
1,0001 hace fallar `test_la_familia_ic_vce_coincide_con_la_formulacion_de_transporte`.

**Límites declarados**: el modelo es el del motor (Ebers-Moll sin Early ni
resistencias parásitas; MOSFET de nivel 1 sin efecto sustrato, porque fuente y
sustrato van a masa); la zona del BJT se clasifica por `Vbc > 0,4 V`, que es una
convención, no una frontera física; no hay trazado pulsado ni efectos térmicos.

## 2. Parámetros S

| Criterio | Estado | Evidencia |
|---|---|---|
| S de un circuito entre dos puertas, barrido en frecuencia | ✅ | ABCD del circuito (`ac.twoport.abcd_parameters`) → `rf.sparams.abcd_to_s` con `Z0` real |
| Segundo camino independiente | ✅ | Z (solo abiertos) y `S = (Z − Z0)(Z + Z0)⁻¹`, o Y (solo cortos) si Z no es finita; desviación < 1e-30 en las pruebas |
| Contra fórmula cerrada | ✅ | red en L (R serie + C paralelo) en 4 frecuencias, error < 1e-12 frente a `complex` de Python |
| Identidades | ✅ | red LC sin pérdidas unitaria (`SᴴS = I`, residuo < 1e-30); atenuador en T adaptado: `S11 = S22 = 0`, `\|S21\| = 1/2`; una VCCS rompe la reciprocidad |
| Lo que no se puede medir se dice | ✅ | una impedancia serie pura no tiene ABCD medible (la corriente de prueba no tiene retorno): S sale de Y y el punto queda `UNVERIFIED`, con aviso; sin ABCD ni Y, el punto va a `puntos_fallidos` |
| Vista | ✅ | `SParamsPanel`: módulo en dB y fase frente a f (escala log) y polar con el círculo unidad |

**Límites declarados**: `Z0` real e igual en las dos puertas; solo dos puertas;
las fuentes independientes se apagan para medir; sin Touchstone ni de-embedding;
hasta 200 frecuencias por barrido.

## 3. Comandos

```
pytest tests/test_circuits_ci7_trazador.py tests/test_circuits_ci7_sparams.py
```

43 pruebas, en verde en local (Linux, Python 3.13). La suite completa y la de
Python 3.12 se recogen en `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.
