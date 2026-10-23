# Gate: CI-7 — CIERRE (gráficas e instrumentos)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (gráficas), §17.7
(accesibilidad), §8 (los análisis que se ven) · Código: `src/academic_core/ui/`
(`plot.py`, `scope.py`, `bode.py`, `sweep.py`, `iv.py`, `smith.py`, `nyquist.py`,
`meter.py`, `generador.py`, `spectrum.py`, `eye.py`, `mason.py`),
`src/academic_core/domain/engineering/circuits/` (`asintotas.py`, `smith.py`,
`nyquist.py`, `simulacion.py`) · Pruebas: 13 ficheros nuevos de CI-7.

CI-7 («Gráficas e instrumentos») estaba **pendiente** y es la fase que más
engañaba: el panel parecía completo y **no había ni una gráfica del
laboratorio**. Esta puerta lleva **13 olas** y la cierra con el §17.5 revisado
punto por punto.

## 1. Veredicto: el §17.5, ítem por ítem

| Ítem del §17.5 | Estado | Dónde |
|---|---|---|
| Forma de onda con **cursores** y **medidas** | ✅ | `ui/scope.py` (ola 1) |
| **Bode** (magnitud y fase, con **asíntotas superpuestas**) | ✅ | `ui/bode.py` (ola 2) + `circuits/asintotas.py` (ola 12) |
| **Nyquist** | ✅ | `ui/nyquist.py` (ola 7) |
| **Lugar de raíces** (con selección de K) | ✅ | la página de control (plano s y el cursor de K) |
| **Diagrama polo-cero** | ✅ | la página de control (plano z) |
| **Smith** (Z **y** Y, con círculos de VSWR y **trayectorias**) | ✅ | `ui/smith.py` (olas 5, 8 y 13) |
| **Curvas I-V** y **rectas de carga** | ✅ | `ui/iv.py` (ola 4) |
| **Diagrama de ojo** | ✅ | `ui/eye.py` (ola 11) |
| **Espectro** | ✅ | `ui/spectrum.py` (ola 10) |
| **Diagrama de bloques** | ✅ | la página de control + `ui/mason.py` (ola 9, con la fórmula de Mason) |
| **Parámetros S** (rectangular y polar) | ✅ | `circuits/parametros_s.py` + `ui/sparams.py` (2026-10-23, `GATE-CIRCUITS-LAB-CI7-14.md`): módulo, fase y polar, con segundo camino por Z o Y. Esta puerta lo dejaba para CI-10.2 por falta de motor, pero la conversión ya existía (`rf/sparams.abcd_to_s`) |

Y «para todas»: **zoom/pan**, **escala lineal/log**, **marcadores nombrados**,
**exportar a PNG/SVG/CSV** y **tabla de datos** equivalente — todo en el
núcleo compartido (`ui/plot.py`), que es lo que pedía el §17.5.

## 2. Los instrumentos del §17.5

| Instrumento | Estado | Dónde |
|---|---|---|
| **Osciloscopio** | ✅ | `ui/scope.py` (ola 1) |
| **Generador** de señales | ✅ | `ui/generador.py` (ola 13) |
| **Multímetro** | ✅ | `ui/meter.py` (ola 6) |
| **Analizador de espectro** | ✅ | `ui/spectrum.py` (ola 10) |
| **Trazador** de curvas (§8.10: `Id-Vds`, `Ic-Vce`, I-V con rango y límite de potencia) | ✅ | `circuits/trazador.py` + `ui/trazador.py` (2026-10-23, `GATE-CIRCUITS-LAB-CI7-14.md`). Hasta entonces no existía: lo que la ola 13 llamó «trazador» era la lectura bajo el cursor (`valor_en`) |

## 3. El núcleo compartido

`ui/plot.py`: el modelo, la geometría **pura** (comprobable exactamente),
el widget con zoom/pan, escala log, dos ejes verticales, marcadores
nombrados, la **tabla de datos** y la exportación a **CSV/PNG/SVG**.

Es lo que el §17.5 pedía literalmente («un único núcleo de gráficas
compartido»).

## 4. Lo que queda (y por qué)

Nada del §17.5 ni de los instrumentos del §8.10 que esta fase cubre. Los dos
ítems que quedaban (el trazador de curvas y los parámetros S) se hicieron el
2026-10-23 (`GATE-CIRCUITS-LAB-CI7-14.md`). Los demás instrumentos del §8.10
(fuente DC con límite, SMU, vatímetro, puente LCR, analizador de red con
calibración…) **no** forman parte de este cierre y siguen sin hacer.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_*.py` (13 ficheros nuevos, a 2026-10-20) | 118 |
| `tests/ -k circuits` | 1406 |

## 6. Auditoría 2026-10-23

- **Espectro** (ola 10): diezmaba sin filtro antialiasing y daba picos falsos
  (3 kHz a `fs = 8 kHz` salía en 200 Hz), y sus dB dependían del número de
  muestras. Corregido; ver el §6 de `GATE-CIRCUITS-LAB-CI7-10.md`.
- **Nyquist** (ola 7): solo ω > 0, «ω → 0» que era la frecuencia mínima del
  barrido y un −1 sin decir que solo vale para la ganancia de lazo. Corregido;
  ver el §5 de `GATE-CIRCUITS-LAB-CI7-7.md`.
- **Colores**: `ui/plot.py` y `ui/smith.py` pintaban con colores fijos y fondo
  oscuro también en modo claro, y la prueba de tokens del tema
  (`test_ux_shell.py`) fallaba. Ahora leen `theme.live`.
- **Trazador**: ver la tabla del §2.
- **Conteo actual**: `tests/test_circuits_ci7_*.py` son 13 ficheros con 119
  pruebas. Los recuentos del §5 son los del 2026-10-20 y no se midieron con
  la suite completa.

Detalle y comandos en `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.

## 7. Conteo al 2026-10-23

`tests/test_circuits_ci7_*.py`: 15 ficheros, 162 pruebas recogidas (con los
dos nuevos: `test_circuits_ci7_trazador.py`, 25, y `test_circuits_ci7_sparams.py`, 18).
