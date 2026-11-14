# Gate — Circuitos, ola 52: valores del esquema en notación de ingeniería (§6.9)

Fecha: 2026-11-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.9 («unidades escritas en notación de ingeniería
(`4,7 kΩ`, `10 µF`)») · Estado: **hecho en local, sin CI de GitHub y sin revisión en una pantalla real**.

## 1. Defecto

El lienzo escribía el valor de cada pieza con `Quantity.compact()`, que es la forma de netlist (`1kohm`, `10uF`). En
los pasos transformados, los valores calculados salían con unas 30 cifras y se solapaban
(`R9101 = 503.142822433575…ohm`). Se vio en las capturas de la ola 51 (`GATE-CIRCUITS-LAB-OPCIONALES-50-51.md`).

## 2. Arreglo

`etiqueta_valor` (`ui/schematic.py`) usa ahora `prefijos_si.valor_ingenieria`, del dominio, con `Decimal` y sin
floats:

- **Exacto** si la mantisa tiene 4 cifras significativas o menos. Lo que escribe el usuario se lee tal cual:
  `4,7 kΩ`, `10 µF`, `25,85 mV`.
- **Redondeado a 4 cifras y marcado `≈`** si tiene más: `≈503,1 Ω`, `≈198,8 mS`. Nunca se dibuja como exacto un
  número que no lo es.
- **Redondeo «mitad hacia arriba»**, como a mano: `1,2345 kΩ → ≈1,235 kΩ`.
- **Acarreo de prefijo:** `999,96 kΩ → ≈1 MΩ`.
- **Prefijos de f a T**, solo en unidades eléctricas (V, A, Ω, W, F, H, Hz, s, C, J, S, var, VA). Las demás (K, rad,
  adimensional) van con su unidad tal cual.
- **Tipografía:** coma decimal, signo menos tipográfico y espacio antes de la unidad.
- **Sin cambio en la vista simbólica:** las etiquetas simbólicas (`1/(s*C1)`) siguen ganando sobre el valor.

**Alcance:** cambia el texto de **todas** las etiquetas de valor del lienzo, no solo las de los pasos. Afecta
también a los SVG, PNG y GIF exportados. Las netlists, el guardado y CircuiTikZ no cambian: siguen con su propio
formato.

## 3. Evidencia (`tests/test_circuits_etiqueta_ingenieria.py`, 27 pruebas)

- 23 casos fijados: bordes de redondeo y acarreo (`999,94 k` / `999,96 k`), femto y tera, negativos, cero, sin
  prefijo y adimensional.
- **Propiedad con el analizador del proyecto (`parse_quantity`) como oráculo:**
  - 3000 cantidades aleatorias (de 1 a 8 cifras, de 10⁻¹⁵ a 10¹², 9 unidades, con signo);
  - sin `≈`, el texto devuelto a cantidad da el valor **exacto**;
  - con `≈`, el original tenía más de 4 cifras y el error relativo es como mucho 5·10⁻⁴;
  - la mantisa escrita queda en [0,001, 1000), salvo en los extremos f y T.
- **Mutaciones:** 8/8 detectadas (redondeo a par, borde de cifras, acarreo, tope femto, sin `≈`, punto decimal,
  Ω sin prefijo y guion).
- **Pruebas antiguas ajustadas:**
  - `test_circuits_ci3_ui.py::test_la_etiqueta_del_lienzo_prefiere_lo_simbolico` fijaba `compact()` y ahora espera
    `1 kΩ`;
  - la prueba de capas de la ola 51 buscaba `1kohm` y ahora busca `1 kΩ`.

## 4. Lo que no se ha demostrado

- **El solape no está resuelto:** las etiquetas son más cortas, pero el lienzo no detecta colisiones. §6.9 pide
  colocar sin solapar, con *halo*, y eso no se ha hecho.
- El aspecto en una pantalla real.
- La coma decimal es una convención de la vista, no una configuración: no hay opción para el punto.

## 5. Observación, sin corregir

`Quantity.format(figures=6)` (`domain/circuits/units.py`) **ignora** `figures`: siempre escribe el valor completo.
Tiene unos 100 usos en `src`. Cambiarlo afecta a resultados y textos de otras vistas, así que se deja anotado y fuera
de esta ola.

## 6. Comandos (local, no CI)

```text
python -m pytest -p no:cacheprovider tests/test_circuits_etiqueta_ingenieria.py    # 27 passed
```

Batería de regresión: ver §7.

## 7. Batería de regresión

Pendiente de completar en esta misma ola.
