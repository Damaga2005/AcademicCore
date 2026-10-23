# Gate: auditoría de la rama de circuitos (2026-10-23)

Fecha: 2026-10-23 · Rama auditada: `claude/circuits-continuacion` (`2cf93c1`,
123 commits por delante de `main`) · Rama con los arreglos:
`claude/sharp-albattani-gtj8up` (= `claude/circuits-continuacion` + `main`
fusionado + estos arreglos) · Reglas: `AGENTS.md`.

Esta puerta **no certifica** el laboratorio. Registra lo que la auditoría
encontró, qué se ha corregido, con qué pruebas, y qué sigue sin probar.

## 1. Matriz: hallazgo → arreglo → evidencia → estado

| # | Hallazgo | Arreglo | Pruebas / evidencia | Estado |
|---|---|---|---|---|
| A1 | La rama no fusionaba con `main`: conflicto en `CHANGELOG.md` y en `tests/test_circuits_auditoria.py` (add/add) | Fusión de `main`. El CHANGELOG conserva las entradas de las dos ramas; el test conserva la versión de la rama, que contiene íntegra la de `main` (PR #6) | `tests/test_circuits_auditoria.py`: 22/22. El código de los tres arreglos de PR #6 (`fasores.py`, `metodo_reduccion.py`, `solver.py`) era ya idéntico en las dos ramas | Corregido |
| A2 | `osciladores_verificacion.py` empezaba con un BOM (U+FEFF): 6 pruebas de arquitectura fallaban al parsearlo con `ast` | BOM quitado | `test_architecture.py` (2), `test_e0_execution_trace.py`, `test_f8q6_f15_logic_analyzer.py`, `test_f8q7_certification.py` (2): pasan | Corregido |
| A3 | Colores hexadecimales fijos en `ui/plot.py`, `ui/smith.py`, `ui/bloques.py` y `ui/control.py`; el gráfico pintaba fondo oscuro también en modo claro; `test_ux_shell.py::test_theme_pairs_meet_contrast_and_no_stray_hex` fallaba | Los cuatro leen `theme.live` al pintar; `plot.COLORES` nombra la serie categórica del tema; un color literal se sigue respetando | `test_ux_shell.py` pasa; nueva `test_circuits_ci7_plot.py::test_el_grafico_toma_los_colores_del_tema_activo` (claro y oscuro: fondo = `card`, serie = `series[0]`) | Corregido |
| A4 | Espectro: diezmaba sin filtro antialiasing (3 kHz a `fs = 8 kHz` → pico falso en 200 Hz; 900 Hz a 10 kHz → 275 Hz) | FIR paso bajo (sinc + Blackman, ≈ 74 dB) antes de diezmar; solo se muestra hasta `0,6` de la nueva Nyquist (`f_max`); se informa de `potencia_fuera` | `test_diezmar_no_crea_picos_falsos` (los dos casos), `test_la_potencia_fuera_de_banda_se_cuantifica` (20 % esperado, tolerancia 1 punto) | Corregido |
| A5 | Espectro: los dB dependían de N (30,1 dB con 64 muestras, 42,1 dB con 256, para la misma senoide) y se devolvía la mitad espejo | Amplitud de pico de una cara con su convención declarada; solo de 0 a Nyquist | `test_la_amplitud_no_depende_del_numero_de_muestras` (N = 64, 128, 256; A = 1 → 0 dB, A = 2 → 6,02 dB), `test_solo_se_devuelve_la_mitad_positiva_hasta_nyquist` | Corregido |
| A6 | Espectro: suponía paso uniforme mirando solo el primer intervalo; un error ocultaba el panel en silencio | Paso no uniforme → `EntradaInvalida`; la vista dice «Sin espectro: …» | `test_un_paso_de_muestreo_no_uniforme_se_declara`, `test_la_vista_dice_por_que_no_hay_espectro` | Corregido |
| A7 | Nyquist: solo ω > 0; «ω → 0» era la frecuencia mínima del barrido; −1 marcado sin decir que solo vale para la ganancia de lazo | Espejo `conj(H(jω))` para ω < 0 (discontinuo), marcador «f mín», `f_min`/`f_max` y aviso; no se da veredicto de estabilidad | `test_el_espejo_es_el_conjugado_para_frecuencias_negativas`; `test_la_vista_pinta_la_trayectoria_y_los_marcadores` y `test_la_vista_resume_la_trayectoria` actualizadas | Corregido |
| A8 | `GATE-CIRCUITS-LAB-CI7-CIERRE.md` daba el «trazador» por hecho: era la lectura bajo el cursor | Trazador de curvas del §8.10 marcado como **pendiente** en el gate, en `CIRCUITS_LAB.md` y en el README | — (es documentación) | Declarado, **no implementado** |
| A9 | `GATE-CIRCUITS-LAB-CI9-15.md`: «RF y cristal ✔» sin verificación independiente; recuento «en verde» sin la suite completa | RF/cristal pasa a ⏸; nota de corrección | — | Corregido en el gate |
| A10 | `CIRCUITS_LAB.md`: cabecera con 1078/1078 y fecha 2026-10-17; «CI-3 cerrada» y «CI-3 en curso» en el mismo estado; CI-7 y CI-9 ausentes; filas CI-2, CI-7 y CI-9 de §21.2.2 con columnas rotas; la fila CI-2 contenía las 12 olas de CI-7; fila CI-12 del plan desfasada | Cabecera y línea de progreso al día; filas reconstruidas con 4 columnas (barras de `\|H(jω)\|` escapadas) | Recuento de barras por fila fuera del código: 5 en las tres | Corregido |
| A11 | `CIRCUITS_LAB_README.md`: 1367 pruebas en 84 ficheros, CI-9 olas 1–10, CI-12.2 olas 21–28 | Al día (ver §2) | — | Corregido |

## 2. Comprobaciones ejecutadas (local, Linux, Python 3.13, `requirements-lock.txt` + `requirements-test-oracles.txt`)

| Comando | Resultado |
|---|---|
| `python -m compileall -q src` | OK |
| Antes de arreglar, en `claude/circuits-continuacion`: `python -m pytest -m "not external" -n 4` | 7 fallos (A2 y A3), 12 488 pasan, 141 saltadas, 1 xfail; las mismas 7 pruebas pasan en `main` |
| Después, en esta rama (copia exportada con `git archive`): `python -m pytest -m "not external" -n 4` | **42 fallos**, 12 795 pasan, 141 saltadas, 1 xfail |
| De esos 42: 41 en `test_mathlab_auditoria_2026_10_17.py` (15), `test_mathlab_oraculo_calculadoras.py` (13), `test_mathlab_auditoria_tablas.py` (10) y `test_mathlab_ml10.py` (3), ejecutados sobre `origin/main` limpio | fallan **igual** en `main`: llegan con la fusión y son de MathLab (p. ej. «cálculo desconocido «svd»»). CI de `main` está en rojo desde el 2026-10-17. **No se han tocado**: son de otro laboratorio |
| El fallo 42, `test_f8n_lab_valid.py::TestRegressionMarkers::test_n110_git_clean_certified`, en el repositorio real | pasa: exige un árbol git limpio y la copia exportada no es un repositorio |
| `tests/test_circuits*.py` (1478) y `tests/ -k circuits` (1623) | ninguno entre los fallos |

Los recuentos son de pruebas **recogidas** por pytest (con la parametrización),
no de funciones `def test_`.

## 3. Comprobaciones independientes de la auditoría (no son pruebas del repo)

- **Filtros** (`circuits/filtros.py`): orden, atenuación en `fp` y en `fs`
  contrastados con `scipy.signal` (`buttord`, `cheb1ord`, `freqs`) en cinco
  casos Butterworth/Chebyshev I: coinciden. Es evidencia para esos cinco
  casos, no para todo el espacio de entrada.
- **Fórmulas recalculadas a mano**: conmutación del BJT (15,08 / 0,843 /
  5,978 / 0,854 ns), 555 astable (5840,87 Hz, ciclo del 59,51 %), sobreimpulso
  del ejemplo de estabilidad (ζ = 0,50025 → 16,28 %): cuadran. Es la misma
  fórmula que usa el código, así que confirma la transcripción, no el modelo.

## 4. Lo que esta auditoría no prueba

- No se ha revisado línea a línea el diff de la rama (≈ 63 500 líneas). Los
  motores de control (CI-12), el MNA simbólico (CI-2) y el editor (CI-4) solo
  los cubren sus propias pruebas.
- El contraste con **ngspice** no se ha ejecutado contra el programa real (no
  está instalado; las pruebas de la UI lo sustituyen por un doble).
- CI en Windows y con Python 3.12 no se ha ejecutado: la rama no tiene un PR
  contra `main`, que es lo que dispara el workflow.
- Muchos gates anteriores ponen ✓ en casi cada frase, también sobre cosas
  pendientes o no verificadas. Solo se han corregido los gates citados arriba;
  el resto **no se ha revisado** marca por marca.
- El trazador de curvas (§8.10) y los parámetros S (CI-10.2) siguen sin hacer.
- La rama `claude/circuits-ci1-ci2-olas` parece obsoleta (sus tres commits
  tienen versiones posteriores con el mismo título en la rama activa), pero no
  se ha comprobado diferencia por diferencia ni se ha borrado.
