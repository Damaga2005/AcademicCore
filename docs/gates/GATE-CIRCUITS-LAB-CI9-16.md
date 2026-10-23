# Gate: CI-9 ola 16 — filtros activos paso alto y paso banda (§10.11)

Fecha: 2026-10-23 · Spec: `docs/labs/CIRCUITS_LAB.md` §21.2.1 (CI-9.9
«filtros activos y osciladores») y §10.11 (filtros activos) · Código:
`src/academic_core/domain/engineering/circuits/filtros.py`,
`src/academic_core/application/engineering.py`,
`src/academic_core/ui/filtros.py`, `src/academic_core/ui/engineering.py` ·
Pruebas: `tests/test_circuits_ci9_filtros_pa_pb.py` (34, nuevo) y
`tests/test_circuits_ci9_filtros.py` (15, de la ola 13, sin cambios de
contenido).

> **Actualización (mismo día)**: los pendientes F10 (rechazo de banda, paso
> todo), F11 (Chebyshev II, elíptico), F12 en lo que toca al biquad de estado
> (KHN, Tow-Thomas), F13 (series E y sensibilidad) y F14 (GBW finita en el
> circuito) se resuelven en las olas 17–20
> (`GATE-CIRCUITS-LAB-CI9-17.md` a `-20.md`). El tope `Q ≤ 50` pasa a 500.
> OTA/gm-C, GIC, condensadores conmutados y LC en escalera siguen fuera.
> Esta puerta se conserva tal como se escribió para la ola 16.

Esta puerta **no cierra CI-9.9**. Registra lo que la ola 16 añade, con qué
evidencia, y qué sigue sin hacer o sin probar.

## 1. Matriz: alcance → implementación → evidencia → estado

| # | Elemento del §10.11 | Implementación | Evidencia | Estado |
|---|---|---|---|---|
| F1 | **Paso alto** por `s → ωp/s` (Butterworth, Chebyshev I, Bessel) | `_a_paso_alto`: cada polo `p` del prototipo (`Ωp = 1`) pasa a `ωp/p`, con `n` ceros en el origen; orden mínimo con `Ωs = fp/fs` | Polos y `\|H(jω)\|` frente a `scipy.signal.lp2hp_zpk` en 4 casos (Butterworth 5, Chebyshev 5 y 4, Bessel 4; 6 frecuencias por caso, relativo ≤ 1e-9); orden frente a `buttord`/`cheb1ord` analógicos | Hecho |
| F2 | **Paso banda** por `s → (s² + ω0²)/(B·s)` | `_a_paso_banda`: cada polo real del prototipo da un biquad de centro `ω0` y `Q = ω0/(−pB)`; cada par conjugado da dos biquads; `ω0 = √(ωp1·ωp2)`, `B = ωp2 − ωp1`; `Ωs` = el menor de `\|f² − f0²\|/(B·f)` en los dos bordes de rechazo | Polos y `\|H(jω)\|` frente a `scipy.signal.lp2bp_zpk` en 4 casos (7 frecuencias por caso); orden frente a `buttord`/`cheb1ord` con bordes simétricos y asimétricos; `Ap` exacto (1e-30) en los dos bordes de paso y ganancia 1 en `f0` | Hecho |
| F3 | Sallen-Key paso alto (`Q ≤ 10`) | `_etapa_sallen_key_pa`: C1 = C2 = C, `R1 = 1/(2Q·ω0·C)`, `R2 = 2Q/(ω0·C)` | Valores a mano (orden 2: `R1 = 11 253,953951963826 Ω`, `R2/R1 = 2`); MNA de su netlist | Hecho |
| F4 | MFB paso alto (`10 < Q ≤ 50`) | `_etapa_mfb_pa`: C1 = C2 = C3 = C, `R1 = 1/(3Q·ω0·C)`, `R2 = 3Q/(ω0·C)`, ganancia −1 | MNA de su netlist (fórmula derivada por KCL en esta ola y contrastada; no viene del temario) | Hecho |
| F5 | CR paso alto de primer orden | `_etapa_cr` con seguidor | MNA | Hecho |
| F6 | MFB paso banda (Delyiannis-Friend) | `_etapa_mfb_pbanda`: C1 = C2 = C, `R3 = 2Q/(ω0·C)`, `R1 = Q/(H0·ω0·C)`, `R2 = Q/((2Q² − H0)·ω0·C)`, `H0 = min(1, Q²)` | MNA de su netlist | Hecho |
| F7 | **Comprobación por MNA del circuito realizado** (§10.11 paso 6, «H(s) por MNA del circuito vs. H(s) de diseño») | `circuito_etapa`, `circuito_filtro`, `contrasta_mna`: netlist con `R`, `C` y op-amp ideal `O` resuelto por `ac.response.frequency_response`; compara número complejo (módulo **y** fase) etapa a etapa y en la cascada | Las 7 topologías (las 3 de paso bajo de la ola 13 también) pasan; error relativo medido ≤ 1e-46 (tolerancia 1e-15); mutaciones detectadas (§3) | Hecho |
| F8 | Ganancia de ajuste en paso banda | Lo que las etapas no dan en el centro, por comparación de coeficientes principales; se declara y no se dibuja | El MNA de la cascada × ajuste × signo reproduce el `H(s)` ideal | Hecho (declarado) |
| F9 | Escalón en paso alto/banda | No se calculan métricas de paso bajo; motivo «no aplica» | Prueba de que no se fingen | Declarado |
| F10 | Rechazo de banda, paso todo | — | `EntradaInvalida` con el motivo | **Pendiente** |
| F11 | Chebyshev II, elíptico | — | — | **Pendiente** |
| F12 | Biquad de estado (KHN, Tow-Thomas), OTA/gm-C, GIC, condensadores conmutados, LC en escalera | — | `Q > 50` → `EntradaInvalida` que remite al biquad de estado | **Pendiente** |
| F13 | Series E y sensibilidad a tolerancias | — | — | **Pendiente** |
| F14 | GBW finita en el circuito | Solo la regla `20·f0·Q` (hipótesis del spec); el MNA usa op-amp ideal | — | **No modelado** |

## 2. Cifras medidas (local, Python 3.13)

Especificaciones de referencia: paso alto `fp = 2 kHz`, `fs = 1 kHz`,
`Ap = 1 dB`, `As = 40 dB`; paso banda `fs1 = 600 Hz`, `fp1 = 900 Hz`,
`fp2 = 1100 Hz`, `fs2 = 1650 Hz` (`fs1·fs2 = fp1·fp2`), mismas `Ap` y `As`;
`C = 10 nF`.

| Caso | n (prototipo) | Orden de H | Atenuación en paso | Atenuación en rechazo | Etapas | MNA cascada (error relativo máx.) |
|---|---:|---:|---|---|---|---|
| Butterworth paso alto | 8 | 8 | 1 dB (error < 2e-48) | 42,296801989908895… dB | 4 × Sallen-Key PA, todas con `f0 = 1838,03 Hz` | 4,0e-49 |
| Chebyshev I paso alto | 5 | 5 | 1 dB | 45,306046159825741… dB | CR + 2 Sallen-Key PA | 2,4e-48 |
| Chebyshev I paso alto, `n = 8` | 8 | 8 | 1 dB | 79,62275450176… dB | 3 Sallen-Key PA + MFB PA (`Q = 14,24`) | 3,3e-48 |
| Butterworth paso banda | 4 | 8 | 1 dB en fp1 y fp2 | 51,74452009122… dB en fs1 y fs2 | 4 × MFB PB (`Q` 4,55; 4,55; 11,05; 11,05); ajuste 8,1139 | 9,6e-47 |
| Chebyshev I paso banda | 3 | 6 | 1 dB en fp1 y fp2 | 49,14293174609… dB | 3 × MFB PB (`Q` 10,07; 20,23; 20,23); ajuste 16,438 | 1,5e-47 |

Comprobaciones cruzadas que no dependen del código:

- La atenuación del paso alto Butterworth y Chebyshev en `fs` coincide con
  la del paso bajo de la ola 13 a `fs/fp = 2` (42,2968… y 45,3060… dB): es lo
  que exige la simetría `s → ωp/s`.
- En paso banda `Ωs = 5,25` (los dos bordes de rechazo dan el mismo valor
  porque `fs1·fs2 = fp1·fp2`), y las atenuaciones en fs1 y fs2 son iguales.
- `n` exacto 3,1846 (Butterworth) y 2,5506 (Chebyshev) ⇒ `n = 4` y `n = 3`,
  igual que `scipy.signal.buttord`/`cheb1ord`.

## 3. Independencia de la evidencia y mutaciones

- **scipy** es una implementación distinta en coma flotante (doble). Se
  compara con tolerancia relativa 1e-9. Para Butterworth, el prototipo de
  scipy (`buttap`, polos en el círculo unidad) se reescala en la prueba por
  `1/(10^(Ap/10) − 1)^(1/(2n))`, que es la convención declarada del dominio
  (`Ap` exacto en `fp`); esa normalización es por tanto una suposición
  compartida, no verificada por scipy. Chebyshev I (`cheb1ap`) y Bessel
  (`besselap(norm="mag")`) se usan tal cual.
- **El MNA** solo recibe el netlist (conexiones y valores). No usa las
  fórmulas cerradas de las topologías. Es el mismo motor de alterna
  certificado en F8-D/F8-F; si ese motor tuviera un error común con el
  dominio, este contraste no lo vería.
- **Mutaciones manuales** del dominio (cada una revertida después), todas
  detectadas por al menos una prueba: (1) `R2` del MFB paso banda con
  `+H0`; (2) el netlist de Sallen-Key PA con R1 y R2 cruzadas; (3) la
  transformación paso alto `p·ωp` en vez de `ωp/p`; (4) `Ωs` solo con el
  borde superior; (5) `B` doble; (6) el ajuste quitado del contraste; (7) el
  signo de las inversoras quitado; (8) el signo de la `H(s)` del MFB PA.
- **Mutaciones en las pruebas**: un componente desviado un 1 % hace fallar
  el contraste (error > 1e-4) en paso bajo, alto y banda; un RC **sin
  seguidor** conectado directamente a la Sallen-Key siguiente hace fallar el
  contraste de la cascada; si el MNA lanza una excepción, las dos
  comprobaciones salen falsas con el motivo (falla cerrado).

## 4. Corrección de la ola 13 que deja ver el MNA

La ola 13 realizaba el polo real de un orden impar con un **RC pasivo** y
calculaba la cascada como el producto de las funciones de red. Eso supone
que la etapa siguiente no carga al RC, sin decirlo. Ahora el RC (y el CR)
llevan un **seguidor** declarado en la tabla y en el netlist, y la prueba
`test_un_rc_sin_seguidor_lo_carga_la_etapa_siguiente` muestra que sin él la
cascada no es el producto. Las cifras de la ola 13 no cambian: describían el
circuito con el seguidor implícito.

## 5. Qué se declara (hipótesis y límites)

- Op-amp **ideal** en el MNA y en las fórmulas; la GBW solo entra por la
  regla `20·f0·Q`. Un paso alto real deja de pasar por encima de la GBW; no
  se modela.
- **Ganancia de ajuste** en paso banda: puede ser grande en bandas anchas
  (con `fp1 = 300 Hz`, `fp2 = 30 kHz` sale ≈ 2,4·10⁴) porque `H0 = min(1, Q²)`
  en cada MFB. Para bandas anchas lo habitual es una cascada paso bajo +
  paso alto, que no se ofrece en esta ola.
- **MFB paso banda para todo `Q ≤ 50`**: el spec prefiere el biquad de
  estado por encima de `Q ≈ 10`; no existe todavía.
- **Bessel transformado**: la transformación no conserva el retardo de grupo
  plano; se declara en la convención.
- Componentes ideales, sin series E ni tolerancias; límites de entrada como
  en la ola 13 (`n ≤ 12` del prototipo, `Q ≤ 50`, `C ∈ [1 fF, 1 mF]`).
- **Raíces del denominador**: Durand-Kerner se ejecuta ahora sobre el
  polinomio en `z = s/ωref` (`ωref` = ωp o ω0). Sin ese escalado, un paso
  banda de prototipo 12 tardaba 30,9 s; con él, 1,55 s medidos en local. La
  tolerancia del contraste pasa a ser relativa a la escala de los polos
  (`1e-12·max|p|`); los errores medidos son ≤ 1e-43 rad/s.

## 6. Comprobaciones ejecutadas (local, Linux, Python 3.13)

| Comando | Resultado |
|---|---|
| `python -m pytest tests/test_circuits_ci9_filtros_pa_pb.py tests/test_circuits_ci9_filtros.py -n 4` | 49 pasan (34 + 15), dos ejecuciones |
| `python -m pytest -o addopts="" tests/ -k circuits -m "not external" -n 4` | 1699 pasan, 1 saltada |
| `python -m pytest -o addopts="" tests/test_circuits*.py --collect-only -q` | 1560 recogidas (93 ficheros; 5 son `external`) |
| `python -m pytest -o addopts="" -m "not external" -n 4` (suite completa) | 13 141 pasan, 0 fallos, 139 saltadas, 1 xfail (17 min) |

`tests/test_circuits_ci9_filtros.py::test_el_panel_de_ingenieria_ofrece_el_boton`
podía tumbar el proceso de `xdist` si le tocaba un trabajador sin
`QApplication` creada (dependía del orden); ahora pide `qtbot`.

### 6.1 Suite completa

13 141 pasan y ningún fallo. Las 139 saltadas son, sobre todo, pruebas que
necesitan ngspice, que no está instalado en este entorno (en la auditoría,
con ngspice, eran 37); por eso esta ejecución **no** cubre el contraste con
ngspice real. Las pruebas `external` no se han ejecutado. CI no se ha
ejecutado.

## 7. Lo que esta puerta no prueba

- La corrección para **todo** el espacio de entrada: scipy y el MNA cubren
  los casos parametrizados de las pruebas, no cualquier combinación de
  `fp`, `fs`, `Ap`, `As` y `n`.
- El comportamiento con op-amp real (GBW, slew rate, offset, ruido) y con
  tolerancias de componentes.
- Las respuestas y topologías marcadas como pendientes en §1.
