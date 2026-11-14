# Gate — Circuitos, CI-13 ola 4: `seleccion-metodo`, `verdadero-falso-justificado` y `funcion-transferencia` (2026-11-14)

**Estado: hecha en su alcance (§1), CI-13 sigue abierta (§5).** Local, Linux, Python 3.13, sin pantalla. **No es CI**:
la CI de GitHub no se ha ejecutado.

Petición: «Sigue con el lab de circuits». Tras las olas 1–3 (`GATE-CIRCUITS-LAB-CI13-1.md` a `-3.md`), esta añade tres
tipos de §15.1. Código: `domain/circuits/exercises/discretos.py` y `transferencia.py`, registrados en `tipos`.

## 1. Inventario

| Punto del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| `seleccion-metodo`: elección contra el **conjunto** de métodos válidos (§15.4.2) | `ofrecidos`, `validos` declarados por el autor; 9 métodos con sus sinónimos | alias, no ofrecido, desconocido, 4 métodos × 7 formas de razón | **hecho** |
| La razón es de una **lista cerrada** y **no puntúa**; solo retroalimentación | `razones`, `soporta`; razón ajena → nota, sin perder el método | exhaustivo: la puntuación depende solo del método | **hecho** |
| Que los métodos válidos lo sean para ese circuito | lo declara el autor; **no** se contrasta con el motor ni con el catálogo de §4 | — | **no verificado** |
| `verdadero-falso-justificado`: afirmación + razón de un banco | `verdadera`, `razones`, `validas`; 40 % valor, 60 % razón, la razón solo puntúa si el valor es correcto | tabla completa 2 valores × 4 razones × afirmación verdadera y falsa | **hecho** (el reparto 40/60 es decisión de esta ola, el spec no lo fija) |
| `funcion-transferencia`: polos, ceros y ganancia con tolerancia | `H = K·Π(s−z)/Π(s−p)` mónica en rad/s; conjuntos sin orden, tolerancia relativa exacta en `Fraction`, emparejamiento exhaustivo (≤ 6 raíces), 40/30/30 renormalizado | RLC contra `cmath`, borde exacto real y complejo, 24 permutaciones, cancelación polo-cero | **hecho** en polos/ceros/K |
| «…y de la respuesta en frecuencia en puntos de prueba» (H dada como cociente de polinomios) | — | solo como oráculo de la cancelación (50 frecuencias, `complex`) | **no**: para H completa está `expresion` |
| Ganancia en continua / forma de Bode normalizada | — | — | **no** |

## 2. Evidencia

- **Oráculo independiente**: las raíces de 5 RLC serie salen de la fórmula cuadrática en `cmath` (4 complejas y 1
  sobreamortiguada) y se pasan como respuesta; un error del 30 % en un polo se rechaza.
- **Bordes exactos**: |d| ≤ tol·|e| en `Fraction`; −1100 acepta y −1100,0000001 rechaza con tol 10 %; en el plano
  complejo, 3+4j con tol 20 % acepta |d| = 1 y rechaza 5,001j.
- **Emparejamiento óptimo**: caso donde uno voraz fallaría; 24/24 permutaciones de 4 raíces.
- **Cancelación polo-cero**: se contrasta que H con y sin el par cancelado coincide en 50 frecuencias (`complex`); la
  referencia solo se reduce con pares idénticos, y los del alumno con la tolerancia.
- **Enumeración finita declarada**: 4 métodos × 7 formas de razón (la puntuación solo depende del método);
  2 × 4 × 2 combinaciones de valor, razón y afirmación.
- **Fail closed**: respuesta vacía → `sin_respuesta`; ilegible o ambigua (coma entre dígitos, Hz, unidad, clave repetida,
  > 6 raíces, texto largo) → `ilegible`, sin puntos; ejercicio inválido (raíces no conjugadas, todo válido, razones
  repetidas, tolerancia absoluta…) → rehusado al cargar.
- **Mutaciones**: 35 en `discretos.py` y `transferencia.py`; 32/35 en la primera pasada; 3 vivas: el aviso de Hz (redundante
  con el de unidad: ahora la prueba exige el mensaje propio), la longitud máxima en `discretos` (añadida prueba) y el
  guardia «solo reintenta si algo se canceló», **equivalente** (sin cancelación el reintento repite el mismo
  emparejamiento y falla igual). Con las pruebas añadidas, **34/35, 1 equivalente**.

## 3. Comandos (local, no CI)

```text
PYTHONPATH=src pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci13_ola4.py \
  tests/test_circuits_ci13_circuito.py tests/test_circuits_ci13_tipos.py tests/test_circuits_ci13_corrector.py \
  tests/test_architecture.py tests/test_eng_security.py tests/test_mathlab_arch.py tests/test_circuits_ci2_examenes.py \
  tests/test_f9_correction.py tests/test_circuits_sintesis_series_e.py -m "not slow and not perf and not external"
# 470 passed, 1 skipped (100 nuevas en test_circuits_ci13_ola4.py)
```

Cambian `tipos.py` (registro) y el paquete `exercises/`; no se toca otro Lab. La batería de ~430 ficheros de circuitos
no se ha repetido.

## 4. Lo que no se ha demostrado

- Que un método declarado «válido» lo sea para el circuito del ejercicio.
- Que el reparto 40/60 y 40/30/30 sea el que el spec o la asignatura quieren.
- Polos y ceros con tolerancia relativa **no** garantizan una respuesta en frecuencia próxima (raíces cercanas al
  eje o al origen). No se compara H(jω).
- La CI de GitHub; la suite completa.

## 5. Huecos que quedan en CI-13

`grafica`, `grafica-asintotica`, `trazado`, `etiquetado-de-esquema`, `numerico-multiple` como tipo propio, consistencia
de `region-de-trabajo` con el motor; `circuito` con transitorio, esquema y no lineales; generador y plantillas (§15.3);
servicio, UI y maestría (§15.5–§15.6); exámenes reales (§15.8); pistas graduadas (§15.4.3.5).
