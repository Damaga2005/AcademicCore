# Gate: CI-7 ola 34 — multímetro con R, continuidad, diodo, capacidad y precisión (§8.10)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.10 («Multímetro: V DC/AC (RMS), I,
R, continuidad, diodo, capacidad … precisión ±(% lectura + dígitos)»).

## 1. Antes

El multímetro enseñaba las lecturas de tensión y corriente de la corrida, con la carga del
instrumento real (olas 6, 15, 17). No medía R, continuidad, diodo ni capacidad, y la precisión
existía en el dominio (`realismo.precision`) sin salir en la vista.

## 2. Qué se hizo

- `lab/multimetro_pasivo.py`: las cuatro funciones se miden **sin alimentar**, sobre una copia: fuentes
  independientes apagadas (V en corto, I abierta; las dependientes se quedan) y una señal de prueba
  entre la punta roja `p` y la negra `n`.
  - R: 1 mA de continua; `R = ΔV/I` (equivalente DC: C abiertos, L en corto).
  - Continuidad: la misma R contra un umbral de 50 Ω (declarado).
  - Diodo: probador de 3,3 V con 2,7 kΩ (≈ 1 mA a 0,6 V); «OL» por encima de 2 V. Una fuente ideal de
    corriente no sirve: el Newton del motor se estanca en la exponencial desde tensión cero.
  - Capacidad: 1 A de alterna a 1 kHz; `C = −1/(ω·Im Z)`, la **capacidad serie equivalente**; si
    `Im Z ≥ 0` no hay C que leer.
  - Sin punto de trabajo, red singular o puntas mal puestas: sin lectura y con el motivo.
- `ui/meter.py`: función, puntas y «Medir sin alimentar» (sobre el circuito de la última corrida), y
  una quinta columna «Precisión» con el modelo declarado ±(0,5 % + 2 dígitos) de una pantalla de 4
  cifras. Se actualizó `test_circuits_ci7_multimetro.py`, que fijaba 4 columnas.

## 3. Evidencia

`tests/test_circuits_ci7_ola34_multimetro_pasivo.py`: **9** pruebas (y las 5 de
`test_circuits_ci7_multimetro.py` pasan).

| Qué | Oráculo |
|---|---|
| R | tres medidas en una red con V e I apagadas contra la equivalente en `Fraction` (< 10⁻²⁰) |
| continuidad | 10 Ω pita, 60 Ω no |
| diodo | Shockley con la malla del probador resuelta por **bisección** en `mpmath` (< 10⁻⁹ V); al revés, «OL» |
| capacidad | C pura y C con R en serie dan la C exacta; con R en paralelo, `−1/(ω·Im Z)` con Z cerrada |
| vista | lectura con prefijo (608,7 Ω), continuidad, sin circuito, sin punta; precisión de 2,5 V y 1234 Ω |

Mutaciones a mano: **13**, todas detectadas.

## 4. Límites

- La capacidad es la serie equivalente a 1 kHz: con una R en paralelo no coincide con el C del
  componente (como en un capacímetro real midiendo en el circuito).
- El modelo de precisión es uno solo (no por rango ni por función).
- El óhmetro con elementos no lineales puede no converger (se dice).

> **Nota posterior (2026-11-13):** el detalle de la prueba de diodo usaba `float(` y `test_f8n_lab_valid::test_n109_float_free` lo prohíbe en `lab/`; ahora se escribe con `Decimal.quantize`.
