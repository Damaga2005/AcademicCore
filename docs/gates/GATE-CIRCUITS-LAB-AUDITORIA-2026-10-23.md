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
| A8 | `GATE-CIRCUITS-LAB-CI7-CIERRE.md` daba el «trazador» por hecho: era la lectura bajo el cursor | Primero marcado como pendiente; después **implementado** (A14) | ver A14 | Corregido |
| A9 | `GATE-CIRCUITS-LAB-CI9-15.md`: «RF y cristal» sin verificación independiente; recuento «en verde» sin la suite completa | RF/cristal pasa a ⏸; nota de corrección | — | Corregido en el gate |
| A10 | `CIRCUITS_LAB.md`: cabecera con 1078/1078 y fecha 2026-10-17; «CI-3 cerrada» y «CI-3 en curso» en el mismo estado; CI-7 y CI-9 ausentes; filas CI-2, CI-7 y CI-9 de §21.2.2 con columnas rotas; la fila CI-2 contenía las 12 olas de CI-7; fila CI-12 del plan desfasada | Cabecera y línea de progreso al día; filas reconstruidas con 4 columnas (barras de `\|H(jω)\|` escapadas) | Recuento de barras por fila fuera del código: 5 en las tres | Corregido |
| A11 | `CIRCUITS_LAB_README.md`: 1367 pruebas en 84 ficheros, CI-9 olas 1–10, CI-12.2 olas 21–28 | Al día (ver §2) | — | Corregido |

| A12 | 41 pruebas de MathLab fallaban en `main`: `a4eab79` (PR #9) se hizo sobre `352306c`; al entrar en `main`, sus versiones de ocho ficheros de `mathlab/` pisaron lo que habían añadido los PR #3 y #4 (`svd`, proyector, nilpotentes, splines…) | Fusión a tres bandas por fichero (base `352306c`); las tres llamadas a `gram_schmidt` que pasaban la traza en el sitio de `G` (la firma cambió en `a4eab79`) van por nombre, y pasarla mal da un error claro | `tests/test_mathlab*.py`: 5409 pasan, 9 saltadas; prueba nueva del error claro | Corregido (fuera de circuitos, a petición del usuario) |
| A13 | Los parámetros S se daban por «motor de CI-10.2», pero `rf/sparams.abcd_to_s` y `ac/twoport` ya existían | `circuits/parametros_s.py`, servicio, `ui/sparams.py` y botón | `tests/test_circuits_ci7_sparams.py` (18); ver `GATE-CIRCUITS-LAB-CI7-14.md` | Implementado |
| A14 | El trazador de curvas del §8.10 no existía | `circuits/trazador.py`, servicio, `ui/trazador.py` y botón | `tests/test_circuits_ci7_trazador.py` (25), con oráculo de transporte en `mpmath` y prueba de mutación manual | Implementado |
| A15 | Con ngspice **real**, `application/oracle.py` escribía I, G y F con el signo canónico, contrario al de SPICE: ngspice resolvía el circuito espejo y el contraste decía `differs` en circuitos correctos (un puente con fuente de corriente: 9,58 V de diferencia) | Se niegan al escribir el netlist, como ya hacía `circuits/spice.py` | `tests/test_circuits_ngspice_real.py` (external): 5/5 coinciden con ngspice 42 y con 47 | Corregido |
| A16 | `contraste_ngspice` lanzaba `UnsupportedElementError` con diodos o BJT | Se resuelven con el Newton certificado (`solve_nonlinear_dc`) y se contrastan | mismos 5 circuitos (incluye diodo y etapa con BJT) | Corregido |
| A17 | `test_f8f_ideal_opamp.py::test_ngspice_version_recorded` ejecutaba una ruta fija de Windows (`C:\Users\dmart\...`); solo corre si hay un ngspice verificado, por eso CI no lo veía | Usa el ejecutable detectado y comprueba que la versión registrada es la del binario | pasa con ngspice 42 y 47 | Corregido |
| A18 | Los gates de circuitos ponían ✓ en casi cada frase, también sobre cosas pendientes | Se quitan las marcas positivas de la prosa y de las celdas de evidencia (1176 líneas en 40 ficheros); se conservan la columna de estado de las tablas, las ✗ y los ⏸ | revisión a mano de las filas con ✅ cuya evidencia habla de algo pendiente: todas legítimas | Corregido |
| A19 | La rama `claude/circuits-ci1-ci2-olas` parecía obsoleta | Comprobado: sus funciones del editor (copiar/pegar, selección múltiple, flechas, DRC, IEC/ANSI) están reimplementadas en la rama activa con sus pruebas. **No se ha podido borrar** desde esta sesión: `git push --delete` corta la conexión (solo se puede escribir en la rama asignada) y el conector de GitHub no borra ramas. SHA para recuperarla: `bcd8b3b49c70616521e82346c8b292366c8b6feb` | — | **Pendiente: borrarla desde GitHub** |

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

### 2.1 Segunda tanda (tras A12–A19)

Entorno: Linux, `requirements-lock.txt` + `requirements-test-oracles.txt`;
ngspice 42 de Debian instalado y ngspice 47 compilado desde el código fuente
oficial para las pruebas que exigen esa versión.

| Comando | Resultado |
|---|---|
| Python 3.13, en el repositorio (árbol git limpio): `python -m pytest -m "not external" -n 4` | **12 985 pasan, 0 fallos**, 37 saltadas, 1 xfail |
| Python 3.12.3, misma orden (copia exportada) | 12 980 pasan, 5 fallos: 4 del Monte Carlo con ngspice real (corregidos después, ver el commit de `test_f7b6`) y `test_n110_git_clean_certified` (la copia no es un repositorio). Esos cinco, vueltos a ejecutar con 3.12 en el repositorio: pasan |
| `python -m pytest -m external` con ngspice 47 | 17 pasan, 2 saltadas (`tasklist` es de Windows; Stirling necesita java+docker) |
| `python -m pytest -m external` con ngspice 42 | 14 pasan, 3 fallan: `test_f7a_runtime` (2) y `test_f7b1_simulation` (1) exigen exactamente ngspice 47 por diseño |
| `tests/test_mathlab*.py` | 5409 pasan, 9 saltadas |

Las 37 saltadas de la suite normal (frente a 141 antes) bajan porque con
ngspice instalado se ejecutan las pruebas que lo detectan.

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
- **CI en Windows** no se ha ejecutado: no hay forma de hacerlo en local y el
  workflow solo corre en un PR contra `main` (no se ha abierto ninguno).
  Python 3.12 sí se ha ejecutado en local (§2).
- El contraste con ngspice real cubre los cinco circuitos de
  `tests/test_circuits_ngspice_real.py`, no todo tipo de circuito.
- El trazador y los parámetros S tienen los límites declarados en
  `GATE-CIRCUITS-LAB-CI7-14.md`. Los demás instrumentos del §8.10 (fuente DC,
  SMU, vatímetro, puente LCR, analizador de red con calibración) siguen sin
  hacer.
- La limpieza de marcas (A18) quita marcas, no reescribe afirmaciones: una
  frase que exagera sin marca sigue exagerando si nadie la ha leído.
- En MathLab (A12) solo se ha comprobado que su suite pasa; no se ha auditado
  el contenido de los PR #3, #4 y #9.
