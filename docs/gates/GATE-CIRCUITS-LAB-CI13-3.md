# Gate — Circuitos, CI-13 ola 3: pregunta `circuito` por comportamiento (2026-11-14)

**Estado: hecha en su alcance (§1), CI-13 sigue abierta (§6).** Local, Linux, Python 3.13, sin pantalla. **No es CI**:
la CI de GitHub no se ha ejecutado.

Petición: «Sigue». Tras las olas 1–2 (`GATE-CIRCUITS-LAB-CI13-1.md`, `-2.md`), esta hace el tipo `circuito` de §15.1 con
la corrección por comportamiento de §15.4.3. Código: `domain/circuits/exercises/circuito.py`, registrado en `tipos`.

## 1. Inventario de §15.4.3

| Punto del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| Entrega: esquema **o** netlist | netlist (líneas SPICE sin título, por `circuits/spice.parse_spice`) | — | **en parte**: el esquema `circuits/1` no se admite todavía |
| 1. Validez (DRC): sin nodos flotantes, con tierra, sin lazo de fuentes de tensión, sin corte de fuentes de corriente | lectura sin pérdidas (lo que el lector no trae rehúsa la respuesta), puertos presentes, pines colgantes fuera de los puertos, y el estado del motor (sin solución → incorrecto con su diagnóstico) | 6 + lazo de fuentes | **hecho** |
| 2. Restricciones: n.º de componentes, solo E12, tipos | `max_componentes`, `serie`, `tipos` | 4 | **hecho** («solo NPN», «sin condensadores» se expresan con `tipos`; los transistores no entran, ver §5) |
| 3. Equivalencia funcional con los mismos estímulos | el corrector pone el estímulo (1 V de continua y 1∠0° entre la entrada y `0`) y compara `V(salida)` en continua (C abierto, L corto) y en 5 frecuencias logarítmicas o las declaradas; `|Hₐ − Hᵣ| ≤ max(tol·|Hᵣ|, tol_abs)` en `Fraction` (módulo y fase a la vez) | 4 equivalentes, 3 distintas, 144 exhaustivas, divisor, dependientes, suelo absoluto, tolerancia, borde exacto | **hecho** en continua y alterna; **transitorio (10 instantes) no** |
| 4. Contraejemplo: primer punto donde difiere | «contraejemplo en 1000Hz, nudo OUT: se esperaba 0,8467 ∠ −32,1° y tu circuito da …» | 3 | **hecho** en el texto; **cargarlo en el esquema y destacar el nudo (UI) no** |
| 5. Pistas graduadas | — | — | **no** (modo asistido de §16) |

Además:

- **Fail closed**: la referencia se valida al cargar (se resuelve en todos los puntos y cumple sus propias
  restricciones); lo que el motor no resuelve en la respuesta queda `no_verificado` (sin puntos, en
  `pendiente_revision`), nunca correcto ni incorrecto por defecto.
- **`M` es mili en SPICE**: el aviso del lector se pasa a las notas (si no, «1M» por «1 MΩ» sería una lectura silenciosa).
- El op-amp ideal `O` **no** entra: en SPICE el lector lo trata como macromodelo y lo rehúsa.

## 2. Evidencia

- **Oráculo independiente del MNA**: H(jω) = 1/(1 + jωRC) escrita en la prueba, en `complex` de Python, y divisores
  con `Fraction`. **Enumeración exhaustiva** de las 144 parejas R ∈ E12 (1–8,2 kΩ) × C ∈ E12 (10–82 nF) contra la
  referencia 2,2 kΩ · 47 nF: el veredicto coincide con el oráculo en todas (2 equivalentes: 2,2k·47n y 4,7k·22n);
  ningún caso a menos de 10⁻⁶ del borde.
- El fasor de referencia a 1 kHz coincide con la fórmula del RC a 10⁻¹².
- **Mutaciones**: 20 en `circuito.py`, 18/20 en la primera pasada; las 2 vivas eran el borde exacto (`≤` frente a `<`,
  ahora probado con un divisor cuyo fasor es racional exacto: 101/400 = ¼ · 1,01) y la referencia sin solución en
  alterna (inalcanzable con frecuencias decimales, porque ω = 2πf es irracional; probada forzando el motor). Con las
  pruebas añadidas, **20/20**. Las 27 de la ola 2, repetidas: **27/27**.

## 3. Comandos (local, no CI)

```text
pytest -p no:cacheprovider -o addopts="" tests/test_circuits_ci13_circuito.py tests/test_circuits_ci13_tipos.py \
  tests/test_circuits_ci13_corrector.py tests/test_architecture.py tests/test_eng_security.py \
  tests/test_mathlab_arch.py tests/test_circuits_ci2_examenes.py tests/test_f9_correction.py \
  tests/test_circuits_sintesis_series_e.py -m "not slow and not perf and not external"
# 370 passed, 1 skipped (47 nuevas en test_circuits_ci13_circuito.py)
```

Solo cambia el paquete `exercises/`. La batería de ~430 ficheros de circuitos no se ha repetido.

## 4. Lo que no se ha demostrado

- Coincidir en 6 puntos (continua + 5 frecuencias) **no** es equivalencia en todas las frecuencias: dos redes con la
  misma respuesta en esos puntos y distinta entre ellos se darían por buenas (la nota lo dice). Para redes de orden
  n, n + 1 frecuencias distintas bastan para fijar una H(s) racional de grado n conocido; eso no se aprovecha aún.
- La CI de GitHub; la suite completa.

## 5. Huecos que quedan

- `circuito`: transitorio, esquema `circuits/1` como entrega, contraejemplo en el lienzo, dispositivos no lineales
  (diodos, transistores: necesitan el punto de trabajo no lineal) y redes con varias entradas o salidas.
- Del resto de CI-13: `funcion-transferencia`, `grafica`, `grafica-asintotica`, `seleccion-metodo`, `trazado`,
  `verdadero-falso-justificado`, `etiquetado-de-esquema`; consistencia de `region-de-trabajo` con el motor; generador
  y plantillas (§15.3); servicio, UI y maestría (§15.5–§15.6); exámenes reales (§15.8, D32).
