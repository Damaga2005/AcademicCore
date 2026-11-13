# Gate: CI-7 ola 29 — cursores A/B y búsqueda de pico y cruce (§8.9.1, §8.9.3)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.9.1 («Formas de onda: cursores
A/B (Δt, ΔV, pendiente, 1/Δt)») y §8.9.3 («búsqueda de pico/cruce; delta») · Inventario
`docs/labs/CIRCUITS_CI7_MATRIX.md`.

## 1. Por qué

Al inventariar los detalles del §8.9.1 contra el código (`CIRCUITS_CI7_MATRIX.md`), el osciloscopio
solo tenía el cursor de **disparo**. El cierre del 2026-10-20 dio por hecho «forma de onda con cursores»
con ese único cursor.

## 2. Qué se hizo

- `domain/circuits/circuits/cursores.py` (dominio puro, `Decimal` a 50 cifras, rechaza `float`):
  `valor_en`, `lectura_ab` (Δt, ΔV, pendiente de la **cuerda**, 1/Δt), `pico` (máximo/mínimo en
  [A, B], primera ocurrencia en un empate), `cruces` y `siguiente_cruce` (la misma regla que las
  medidas de §8.9.4: tocar el nivel y volver no cuenta; llegar al nivel en la última muestra, sí).
  Abscisa repetida = salto: se lee la primera muestra y se avisa. Fuera de la traza: `None`, nunca una
  extrapolación.
- `ui/scope.py`: campos A y B, canal de los cursores, «A → máximo», «A → mínimo», «B → siguiente
  cruce» con nivel, y la lectura en texto (§17.7). Los cursores se dibujan con su etiqueta.

## 3. Evidencia

`tests/test_circuits_ci7_ola29_cursores.py`: **51** pruebas.

| Qué | Oráculo |
|---|---|
| lectura A/B | interpolación y restas rehechas con `Fraction` sobre 8 polilíneas aleatorias sembradas: < 10⁻⁴⁰ |
| pico | **evaluación densa por fuerza bruta** (4 000 puntos + muestras) en `Fraction`, no la regla del código |
| cruces | cada cruce evaluado vale el nivel (< 10⁻⁴⁰); número de cruces = cambios de signo contados aparte |
| periodo | senoide con `mpmath`: A–B a un periodo da `1/Δt = f` exacto |
| vista | lectura del diente de sierra, canal 2, botones de pico y cruce, error sin reventar |

Mutaciones a mano: **17** en la primera pasada, 14 detectadas. Se añadieron pruebas para dos
supervivientes (empate en el pico, cruce estrictamente posterior). La tercera es **equivalente**: sin
la guarda explícita de `float`, la rama final también lo rechaza («tipo float no admitido»).

## 4. Límites

- Los cursores están en el osciloscopio; las demás vistas siguen con la lectura del trazador.
- La pendiente es la de la cuerda A–B, no la derivada en un punto.
