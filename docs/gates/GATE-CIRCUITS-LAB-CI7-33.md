# Gate: CI-7 ola 33 — prefijos SI y rótulos de los ejes (§8.9.3)

Fecha: 2026-11-13 · Rama `claude/focused-hamilton-3j8674` · Spec §8.9.3 («Unidades y prefijos
automáticos (mV, µA, kHz), eje rotulado magnitud (unidad)»).

## 1. Defectos encontrados

- Las marcas salían con `.4g` y sin prefijo (`0.0005`, `2.5e+04`).
- **Los rótulos de los ejes no se pintaban**: `Ejes.etiqueta_x/izq/der` se guardaban y solo los usaba
  la exportación. Ninguna gráfica del laboratorio decía qué magnitud llevaba cada eje.

## 2. Qué se hizo

- `circuits/prefijos_si.py`: un prefijo de ingeniería **por eje** (p…T) elegido por el mayor valor
  absoluto; dB, °, % y adimensional sin prefijo; en escala log, la unidad sin prefijo.
- `ui/plot.py`: `Ejes.unidad_x/izq/der` (opcionales: sin unidad todo sale como antes);
  `Trazo.rotulo_*`; los rótulos se pintan (x debajo, verticales girados).
- El osciloscopio y las curvas I-V declaran sus unidades (`t (µs)`, `v (mV)`).

## 3. Evidencia

`tests/test_circuits_ci7_ola33_prefijos.py`: **20** pruebas. Oráculo del exponente: contar dígitos en
el texto del número (2 000 valores aleatorios), no `Decimal.adjusted`; las marcas multiplicadas por el
factor reconstruyen el valor (500 rangos). Los rótulos pintados se comprueban interceptando
`QPainter.drawText`.

Mutaciones a mano: **10**, 5 detectadas en la primera pasada; 4 tienen ahora prueba y se detectan;
1 es **equivalente** (la guarda `not escala.log` en las marcas: en log el factor ya es `None`).

## 4. Límites

- Solo el osciloscopio y las I-V declaran unidad; Bode y espectro van en log o en dB (sin prefijo por
  definición), y las demás vistas siguen sin unidad declarada.
- La posición del rótulo es aproximada (4 px por carácter), sin medir el texto.
