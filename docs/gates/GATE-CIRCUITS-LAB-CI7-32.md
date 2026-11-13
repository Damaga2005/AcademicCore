# Gate: CI-7 ola 32 — generador de funciones completo (§8.10)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.10 («Generador de funciones:
senoidal, cuadrada, triangular, diente de sierra, pulso, ruido, arbitraria, *chirp*, AM/FM» y «offset,
duty, amplitud en Vpp o Vrms declarada»).

## 1. Antes

Senoide, cuadrada, pulso y continua; offset siempre 0; «amplitud» sin convención. Además la cuadrada
pasaba el ciclo de trabajo del campo y `function_generator` la rehusaba si no era 0,5 (defecto,
corregido: la cuadrada ya no lo lee).

## 2. Qué se hizo

- `lab/generador_ondas.py`: cada forma nueva es una onda **del motor certificado** (`mna.transient`):
  triangular y diente de sierra como `pwl` periódica (`r = 0`; retorno del diente de sierra T/1000),
  ruido `noise` (σ = eficaz, muestras cada 1/(2B), sembrado), `am`, FM `sffm`, arbitraria `pwl` desde un
  CSV (`onda_csv`) y chirp lineal como `pwl` muestreada uniforme en fase (64 por ciclo; cota de error
  A·(2π/64)²/8 ≈ 1,2·10⁻³·A; se rehúsa por encima de 20 000 puntos; después de la duración queda
  constante). `con_onda` pone la onda en una **copia** del circuito y la valida con el motor.
- Convención de amplitud pico / Vpp / Vrms (k = √2 senoide, FM, chirp; √3 triangular y diente de
  sierra). El ruido solo admite eficaz y el AM solo pico, y se dice por qué. En pulso y cuadrada la
  amplitud es la altura del escalón (se rotula).
- `ui/generador.py`: formas nuevas, convención, offset, f moduladora, índice m/β, f final y duración
  del chirp, semilla y CSV, activados según la forma. `ui/simulation.py`: si la forma es del motor, la
  onda va en la fuente de la copia que se simula.
- **Esquema `f8n-lab/1` ampliado de forma aditiva** (`lab/serialize.py`): `pwl` (con `r`/`td`
  opcionales), `noise`, `am` y `sffm` (con `phc`/`phs` opcionales). No se tocó `StimulusSpec`: un campo
  nuevo habría cambiado el documento canónico, y el digest, de todas las sesiones guardadas, porque
  `canonical` escribe también los campos `None`.

## 3. Evidencia

`tests/test_circuits_ci7_ola32_generador.py`: **29** pruebas.

| Qué | Oráculo |
|---|---|
| triangular, diente de sierra | evaluadas por el motor (`_wave_value`) contra la forma cerrada a trozos, < 10⁻⁴⁰, tres periodos y tres offsets |
| convención rms / pp | **eficaz numérico** (trapecio, 20 000 pasos) de la onda del motor: triangular < 10⁻⁸, diente de sierra < 10⁻³ (retorno); pp medido |
| ruido | media y σ muestrales (4 000 muestras) contra offset y σ; reproducible con la semilla |
| AM, FM | contra la forma cerrada en `mpmath`, < 10⁻³⁰ |
| chirp | subida, bajada y constante contra sin(2π·φ(t)) en `mpmath`: error ≤ cota·1,05 y > cota/1000 (es una aproximación de verdad) |
| serialización | ida y vuelta exacta de las 7 formas; los documentos de `sine` y `pulse` son **los mismos literales** que da el código de `main` |
| extremo a extremo | la página simula la triangular y el canal `vin` del osciloscopio vale la forma cerrada |

Mutaciones a mano: **21**, 19 detectadas en la primera pasada; las 2 supervivientes (PWL con
`r = None` explícito, ruido en mV sin normalizar) tienen ahora prueba y se detectan.

## 4. Límites

- **El transitorio del laboratorio no fuerza un paso en los quiebros de una PWL** y el osciloscopio
  interpola entre pasos: en los vértices de la triangular el error llega a ~2,4·10⁻³ V (cota declarada
  en la prueba: pendiente × separación de muestras). Fuera de los vértices es exacto. Es del motor de
  CI-6 (el camino `sim_transitorio` sí respeta los quiebros); no se cambia aquí.
- El chirp es una aproximación PWL con su cota; el AM no admite offset (la onda `am` del motor no lo
  tiene).
