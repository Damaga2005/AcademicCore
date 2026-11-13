# Gate: CI-7 ola 35 — adquisición del osciloscopio: resolución vertical, ruido, promedio y 4 canales (§8.10)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.10 («Osciloscopio: 2-4 canales …
promedio … resolución vertical, ruido»).

## 1. Qué se hizo

- `circuits/adquisicion.py`: sobre la traza ya resuelta (después del ancho de banda de la ola 19), el
  osciloscopio suma ruido gaussiano sembrado (σ en V), cuantiza con un conversor de `bits` sobre 8
  divisiones centradas en el offset del canal (paso `8·V/div/2^bits`, redondeo a la mitad par,
  saturación en los extremos) y promedia `n` adquisiciones. V/div y offset se deducen de `coupled` e
  `y_div` del motor. El motor no cambia.
- `ui/scope.py`: resolución (ideal, 8, 10, 12 bits), ruido (mV σ) y promedios (1, 4, 16, 64). Por
  defecto, ideal: sin cambios para quien no lo pida.
- 4 canales: la vista ya pintaba N canales; ahora hay prueba con cuatro (la página de ejemplo sigue
  usando dos).

## 2. Evidencia

`tests/test_circuits_ci7_ola35_adquisicion.py`: **15** pruebas.

| Qué | Oráculo |
|---|---|
| cuantización | el nivel elegido es, por **fuerza bruta** sobre todos los niveles del conversor (`Fraction`), el más próximo; error ≤ q/2 en pantalla; saturación en los extremos |
| ruido, promedio | σ muestral (4 000 muestras) contra σ y σ/4 con 16 promedios (±6 %) |
| promedio sin ruido | no quita la cuantización (siempre el mismo nivel); con σ = q el promedio de 256 se acerca al valor (< q/4, *dither*) |
| offset | 10 V con offset −10 V y 0,05 V/div: cuantizado sin saturar |
| vista | 4 canales; ideal por defecto; 8 bits; ruido de 10 mV (desviación media 4–15 mV) y 64 promedios (error < 1/4) |

Mutaciones a mano: **10**, 8 detectadas en la primera pasada; las 2 supervivientes (offset del canal en
la vista, escala mV del ruido) tienen ahora prueba y se detectan.

## 3. Límites

- Disparo **auto/single**: no hecho (toca el motor de disparo del laboratorio, `lab/instruments.py`).
- El ruido es blanco y sin ancho de banda propio; el conversor es ideal (sin INL/DNL).
