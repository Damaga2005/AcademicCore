# Gate — Circuitos, CI-13 ola 2: cuatro tipos de pregunta más (2026-11-14)

**Estado: hecha en su alcance (§1), CI-13 sigue abierta (§6).** Local, Linux, Python 3.13, sin pantalla. **No es CI**:
la CI de GitHub no se ha ejecutado.

Petición: «sigue». Tras la ola 1 (corrector numérico, `GATE-CIRCUITS-LAB-CI13-1.md`), esta ola añade cuatro tipos de la
tabla de §15.1 que se pueden corregir con motores que ya existen, sin simulación: `expresion`, `incertidumbre`,
`valores-normalizados` y `region-de-trabajo`. Código: `domain/circuits/exercises/tipos.py`, cableado en `ejercicio.carga` y
`corrector.corrige`.

## 1. Inventario

| Tipo (§15.1) | Cómo se corrige aquí | Pruebas | Estado |
|---|---|---|---|
| `expresion` | Equivalencia **demostrada** por forma normal (`symbolic.normal.equivalent`, suficiente y no necesaria) o, si no, **evidencia numérica**: 7 puntos sembrados (SHA-256 del id, racionales en [1/2, 11/2]) con el evaluador certificado y acuerdo relativo 10⁻²⁰. `definiciones` permite `ω_c = 1/(R·C)` (el ejemplo de §15.4.1.6). Menos de 7 puntos evaluables de 40 → `no_verificado`, sin puntos y en `pendiente_revision` | 8 equivalentes, 6 no equivalentes, 60 racionales sembradas contra `Fraction`, coincidencia en un solo punto, 9 rechazos al cargar | **hecho** |
| `incertidumbre` | `x ± U unidad, k = n`: valor (1 %), `U` (5 %) y `k` (exacto) con 40/40/20 % de los puntos; presentación del Anexo C (2 cifras de `U` si la primera es 1 o 2, si no 1; valor al mismo decimal); `exige_presentacion` quita la parte de `U` si está mal presentada | 6 formas, créditos por parte, 9 casos de la regla a mano, 5 ilegibles, 8 rechazos | **hecho** |
| `valores-normalizados` (+ §15.10) | Cada valor en su serie E (exacto con `Fraction`, cualquier década) y cada condición (fórmula del lenguaje cerrado con `min`/`max`, sobre datos, objetivos anteriores y componentes) cumplida. El ejercicio **tiene que traer un `ejemplo` que la cumpla**: si no, se rehúsa | tabla E12 a mano en 9 décadas, **enumeración exhaustiva** de 1728 parejas E12×E24 contra `Fraction`, bordes exactos, 7 lecturas, 10 rechazos | **hecho** para valores; el tipo `circuito` (simular el esquema del alumno) **no** |
| `region-de-trabajo` | Estado de cada BJT/MOS/diodo/Zener con sinónimos (`ZAD`, `triodo`, `no conduce`, `zona Zener`…; «activa» en un MOS se lee como saturación y se anota), crédito parcial por dispositivo | 3 juegos de sinónimos, crédito parcial, ajenos, repetidos, 4 rechazos | **en parte**: la «comprobación de consistencia» del spec (que un motor confirme la clave) **no** se hace; la clave es literal |

## 2. Defectos y hallazgos

- **Una especificación sin solución, cazada por el `ejemplo`**: el no inversor `G ∈ [9,5; 10,5]` con R1 y R2 en E12 no
  tiene solución (los cocientes de E12 saltan de 8,2 a 10). Al escribir la prueba se puso un ejemplo con G = 11 y la carga
  lo rehusó; queda como prueba (`test_una_especificacion_sin_solucion_en_la_serie_se_detecta_por_el_ejemplo`).
- **Errores propios en las pruebas**, no en el código: 10²/390 Ω = 0,256 W (no cumplía «≤ 0,25 W»), y el muestreo
  aleatorio de parejas casi no daba soluciones válidas (3 de 300); se cambió por la enumeración exhaustiva.

## 3. Mutaciones (copia aparte del árbol)

27 en `tipos.py` y el cableado: primera pasada 23/27. Las 4 vivas eran huecos de las pruebas (coincidir en un solo punto,
borde exacto del mínimo, y los mensajes de «no decidible» y de componente repetido, que con la mutación cambiaban de
texto y no de estado); con las pruebas añadidas, **27/27**. Las 26 de la ola 1, repetidas sobre el corrector cambiado:
**26/26**.

## 4. Comandos (local, no CI)

```text
pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci13_tipos.py tests/test_circuits_ci13_corrector.py \
  tests/test_architecture.py tests/test_eng_security.py tests/test_mathlab_arch.py \
  tests/test_circuits_ci2_examenes.py tests/test_f9_correction.py tests/test_circuits_sintesis_series_e.py \
  -m "not slow and not perf and not external"
# 323 passed, 1 skipped (106 nuevas en test_circuits_ci13_tipos.py)
```

Solo cambian `exercises/` (paquete de la ola 1) y su prueba de la salida (`pendiente_revision` es una clave nueva). La
batería de ~430 ficheros de circuitos no se ha repetido.

## 5. Lo que no se ha demostrado

- La coincidencia en 7 puntos es **evidencia, no demostración**: dos expresiones distintas que coincidan en esos 7
  puntos se darían por equivalentes (el paso lo dice en su nota). La forma normal sí demuestra, pero no siempre concluye.
- Los sinónimos de `region-de-trabajo` son los de los apuntes que cita el spec, no extraídos de respuestas reales.
- La CI de GitHub; la suite completa.

## 6. Huecos de CI-13 que quedan

- Tipos `funcion-transferencia`, `circuito` (§15.4.3, por comportamiento), `seleccion-metodo`, `grafica`,
  `grafica-asintotica` (§15.4.4), `trazado`, `verdadero-falso-justificado`, `etiquetado-de-esquema`.
- Consistencia de la clave de `region-de-trabajo` con el motor.
- Generador y plantillas (§15.3), apertura en el laboratorio y UI (§15.5), maestría (§15.6), importación (§15.7),
  exámenes reales transcritos (§15.8, requiere D32), servicio de aplicación.
