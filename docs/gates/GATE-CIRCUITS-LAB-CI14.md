# Gate — Circuitos, CI-14 «Tutor y explicación» (2026-11-15)

**Estado: CI-14 hecha en su alcance salvo lo listado en §5 (el 2026-11-28, seis de los siete puntos abiertos cerrados en su alcance, §7; el LLM real sigue sin probar); no se declara «completa» ni «certificada». **Cierre con desviaciones (2026-12-15): cerrada en su alcance con las desviaciones de §8 (LLM real sin probar; CI de GitHub no ejecutada por instrucción expresa); verificación solo local.**
Local, Linux, Python 3.13, Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`, PySide6 6.12.0). **No es CI**: la CI de GitHub no
se ha ejecutado. Spec: `CIRCUITS_LAB.md` §16. Acompaña a `GATE-CIRCUITS-LAB-CI13-CIERRE.md` (lo que quedaba de CI-13).

## 1. Inventario (spec §16 → implementación → pruebas → estado)

| Punto del spec | Implementación | Pruebas | Estado |
|---|---|---|---|
| §16.1 traza → explicación (fuente de verdad) | `tutor/explicable.py`: adaptadores de `InformeDC` (§4) y `Resultado` de calculadoras a una forma común; el de `ExecutionTrace` E0 está en `application/circuits_tutor_e0.py` (el dominio de circuitos no importa la capa E0); no recalcula | `test_circuits_ci14_niveles.py`, `_extra.py`, `_cobertura.py` | **hecho** para los 3 orígenes; ver §3 para los **contenidos** que la traza no trae |
| §16.1 verificador «cada número del texto aparece en la traza» | `tutor/cifras.py` (cifras con redondeo y prefijo SI, signo, fracciones del motor, nombres de componente, unidades); `niveles.explica` lo aplica a cada texto y, si falla, devuelve la traza cruda | `test_circuits_ci14_cifras.py` (46) | **hecho**; verificador de **forma**, no de afirmaciones |
| §16.1 tabla de operaciones explicables (10 filas) | `application/circuits_tutor_cobertura.py` (15 operaciones con productor real) | `test_circuits_ci14_cobertura.py` (5) | **10/10 filas con productor**, los 5 niveles verificados en las 15; **23 de 58 contenidos no aparecían** el 2026-11-15; **el 2026-11-27, 58 de 58** (§3.4) |
| §16.2 cinco niveles | `tutor/niveles.py` | `test_circuits_ci14_niveles.py` (20) | **hecho**; el nivel «Demostración» usa un catálogo de 10 deducciones (§3.3) |
| §16.2 «el nivel se elige por pregunta y se recuerda por usuario» | migración 029 `circuit_tutor_levels`, `CircuitTutorService.nivel_de/fija_nivel` | `test_circuits_ci14_servicio_cuaderno.py` | **hecho** |
| §16.3 explicación sobre el esquema, anterior/siguiente y teclado | `ui/circuits_tutor.py` + botón «Explicar…»: ventana no modal, ←/→, selecciona los componentes y resalta el nudo del paso (`elementos_citados`) | `test_circuits_ci14_ui.py` (11, Qt sin pantalla) | **en parte**: resalta y selecciona, **no** dibuja las sustituciones como capas (§5) |
| §16.3 retroceder, cambiar un valor y reejecutar | `modos.propaga` (reejecuta la resolución DC con valores nuevos y lista lo que cambia) | `test_circuits_ci14_extra.py` | **hecho solo para DC lineal**; no reejecuta calculadoras ni trazas E0 |
| §16.4 modo estudio («predice y corrige») | `modos.preguntas_de/evalua/SesionEstudio` (lector de CI-13, error típico por patrón) | `test_circuits_ci14_modos.py` | **hecho** para DC (método, hipótesis, incógnitas) |
| §16.4 modo asistido | `modos.SesionAsistida` (método válido por **ejecución** de cada método + cada incógnita por equivalencia numérica) | ídem | **hecho en el servicio**; **sin UI** |
| §16.4 pista graduada con penalización | `modos.pista/efecto_pista/factor_maestria` + `CircuitExercisesService.evidencia(pistas=…)` | ídem + `servicio_cuaderno` (con `MasteryService` real) | **hecho**; la penalización es una **decisión de diseño** (ver §4) |
| §16.4 «qué pasaría si» con sensibilidad calculada | `modos.que_pasaria_si` (sensibilidad **analítica** de `mna/sensitivity` + recálculo exacto) | `test_circuits_ci14_modos.py` (contra la fórmula cerrada del divisor) | **hecho** para DC lineal (tensión de nudo) |
| §16.4 «encuentra el error» | `modos.desafio_error/evalua_error` (errores de `mistakes.CATALOGO`, tipo `dc`) | ídem (200 semillas) | **hecho** |
| §16.4 comparación de métodos | `modos.compara_metodos` (cada método aplicable, con el motivo de los que no) | ídem | **hecho**; «más corto» = menor coste del selector, no optimalidad |
| §16.5 LLM restringido | `CircuitTutorService._llm` (contexto = traza serializada, sin datos del alumno; texto verificado; por defecto `NullProvider`) | `servicio_cuaderno` con un proveedor falso | **hecho** y **probado solo con un proveedor falso**: no se ha probado con un modelo real |
| §16.6 honestidad (sello, hipótesis, límites, discrepancias, «óptimo/mínimo») | `tutor/honestidad.py` | `niveles`, `extra` | **hecho** (ver §4 sobre la clasificación de discrepancias) |
| §16.7 cuaderno y exportación | `tutor/cuaderno.py` (`Document` de `documents/`) → Markdown, HTML, LaTeX, DOCX; migración 029 `circuit_notebooks` | `servicio_cuaderno`, `ui` | **hecho** menos el **PDF** del cuaderno (§5); convenciones del Anexo C en cabecera, las no declaradas marcadas «supuesta» |
| §16.8 preguntas frecuentes con plantilla trazable | `tutor/faq.py` (5 tipos; devuelve paso e hipótesis) | `test_circuits_ci14_demostraciones_faq.py` | **hecho** para los 5 tipos; lo demás, LLM restringido o «no puedo responder» |

## 2. Evidencia

- **227 pruebas nuevas de CI-14** en 8 ficheros: cifras 46, niveles 20, demostraciones + FAQ 68, modos 28, extra 28,
  servicio y cuaderno 21, cobertura 5, UI 11.
- **Oráculos independientes**: Fraction con eliminación gaussiana propia (puente de 5 resistencias), fórmula cerrada del
  divisor (tensión, derivada, sensibilidad normalizada y recálculo), derivada numérica de 4.º orden, Runge–Kutta 4, `cmath`,
  una conmutación discretizada y el amplificador con ganancia finita para las 10 deducciones del nivel «Demostración».
- **Barridos finitos**: 200 semillas del desafío de error; todos los redondeos k = 1..8 en los dos modos de 8 valores del
  contexto; 4 tablas completas (nivel de pista × veredicto, 12 casos).
- **Mutaciones** (aplicación manual de cambios de una línea y repetición de las pruebas del módulo; ver `scratchpad/mutar.py`,
  no versionado): `cifras.py` 22 → 15 detectadas en la 1.ª pasada, 3 más tras añadir pruebas, 1 era código muerto (eliminado) y
  **3 equivalentes sin matar** (una guarda de signo redundante con la comparación, una alternativa de la máscara de índices
  redundante con otra y el tope de un cuantificador que solo afecta al tiempo); `niveles.py` 15/15 (2 tras pruebas nuevas);
  `honestidad.py` 11/11 (1 mutante mal formado no se aplicó); `faq.py` 10/10; `explicable.py` 9/9 (1 no aplicado);
  `modos.py` 33 → 31 detectadas, **2 vivas** (una guarda inalcanzable —un error del catálogo siempre cambia un valor no nulo— y un
  atajo cuyo efecto observable coincide con la excepción que haría el motor); `cuaderno.py` 10/10. El catálogo de demostraciones
  se prueba con **30 fórmulas equivocadas** (3 por deducción), todas detectadas.
- **Defectos reales hallados y corregidos al probar** (todos de código mío de esta fase):
  1. el verificador era **cuadrático** con letras seguidas sin dígitos (79 s con 10⁵ caracteres): cuantificadores acotados y tope de 60 000;
  2. un literal numérico ilegible (`1e999999999999`) se **saltaba en silencio** (fallaba abierto): ahora cuenta como cifra no verificada;
  3. con unidad, «2 µA» pasaba por «2 mA» (se comparaba también el número sin prefijo): solo se compara el valor en base;
  4. el entero «10» pasaba por redondeo de «11» (1 cifra): un entero se lee exacto;
  5. las pistas aceptaban `True` como nivel 1 (en Python `True == 1`);
  6. **capas**: la 1.ª pasada de la suite completa dio 6 fallos de arquitectura míos (`domain/circuits/tutor` importaba `application` y `domain.execution`, prohibido por
     `test_architecture`, `test_e0_execution_trace`, `test_f8q6/q7` y `test_e01_z04`); el adaptador E0 y la cobertura se movieron a `application/`. Y `test_migration` fijaba 28 migraciones (ahora 29).
- Salida `ruff --select F` limpia en los ficheros nuevos y tocados. El repositorio no tiene configuración de ruff ni mypy: no se ha pasado nada más.

## 3. Lo que la traza del motor no trae (hueco declarado, no del tutor)

`application/circuits_tutor_cobertura.py` reconoce, por **palabras clave** en la explicación detallada, cada contenido que §16.1 dice que la traza
lleva. Resultado observado (`test_inventario_de_huecos_congelado` lo congela): **35 de 58 contenidos aparecen; 23 no**:

| Operación | No aparece |
|---|---|
| DC nodal / mallas / MNA | matriz (nodal), ecuaciones y matriz (mallas), ecuaciones (MNA) |
| Superposición | qué se anula y por qué |
| Transitorio (`calc_rc_tau`) | estado inicial, solución homogénea + particular, condiciones en t=0⁺, valor final |
| AC (`calc_impedancia`) | H(jω), asíntotas, quiebros |
| Diodo/BJT/MOS (`calc_bjt_q`) | V_BE/V_ov, comprobación de la hipótesis, re-hipótesis si falla |
| Pequeña señal (`calc_bjt_ps`) | qué se sustituye, modelo elegido y por qué, parámetros, ganancia |
| Línea (`explain_reflection`) | giro en la carta con el ángulo, normalización, elección λ/4 o stub |
| GUM | combinación |

«No aparece» significa que ninguna de las palabras del contenido está en el texto; **no** prueba que el solver no haga
ese paso (puede hacerlo y no registrarlo, o registrarlo con otras palabras). Arreglarlo es cambiar la traza de cada solver, no el tutor
(que no inventa lo que la traza no dice). Cada productor se ha probado con **un** caso; no hay barrido de entradas por solver.

### 3.4 Actualización 2026-11-27: los 23 huecos cerrados en las trazas

Se cambió la traza de cada solver (no el tutor, que sigue sin inventar). `test_inventario_de_huecos_congelado` da ahora **58 de 58**.
Cada contenido nuevo tiene su prueba con oráculo escrito aparte en `tests/test_circuits_ci14_trazas_contenidos.py` (18).

| Operación | Qué se añadió | Defecto hallado y corregido |
|---|---|---|
| DC nodal / mallas / MNA | paso «matriz del sistema» (G·v = i, R·i = v) y «ecuaciones del sistema MNA (A·x = z)» fila a fila hasta 12 incógnitas; el MNA las toma del observador `mna_system`, que las descartaba; las KVL de mallas se llaman «ecuación KVL de la malla k» | la KCL de nodos unía los términos con un espacio y sin «= 0» |
| Superposición | qué se anula, en qué se convierte (0 V cortocircuito, 0 A abierto) y que las dependientes siguen activas | la suma de aportes salía del Decimal de 28 cifras: V(C) = 6818…819/10²⁷ en vez de 75/11; ahora MNA exacto |
| Transitorio | el productor es el solver de §4.7 (`solve_transitorio`, adaptador `desde_transitorio`, sello numérico), no la calculadora de τ; estado inicial, valor final y solución particular + homogénea | la fórmula escribía `/1/1000` sin paréntesis (se lee t/10⁶) |
| AC | el productor es el filtro RC de primer orden; impedancias, H(jω), asíntotas y quiebro | el «porqué» de la respuesta hablaba de la asíntota |
| BJT (punto Q) | hipótesis de región, su comprobación y la re-hipótesis; el productor es un divisor que satura | en saturación daba la VCE de activa (−16,55 V) y su sello DIFIERE; ahora VCE = VCE,sat con las dos mallas y β·IB ≥ IC comprobado |
| Pequeña señal | qué se sustituye, modelo y porqué, parámetros y ganancia, cada uno en su paso | — |
| Línea | normalización, elección λ/4 (carga real) o stub en paralelo (compleja) con su porqué y el giro 720°·d/λ (`rf/matching.py`); Z0 compleja se declara | — |
| GUM | nada: el paso «Varianza combinada» ya estaba; la palabra del detector solo buscaba «combinaci» | detector demasiado estrecho |
| Todas las calculadoras | — | `desde_resultado` usaba la regla («bjt-q») como título y perdía la etiqueta del paso |

Sigue siendo una comprobación **por palabras**: 58 de 58 significa que las palabras aparecen, no que cada explicación sea buena.
Cada productor sigue con **un** caso por operación (más los de la prueba nueva); no hay barrido de entradas por solver.

### 3.3 El nivel «Demostración»

Catálogo cerrado de **10** deducciones (g_m, divisor, carga RC, f_c, R_th, A_v no inversor, r_π, buck, λ/4, Γ), pertinentes por
palabras de la traza. Cada una se contrasta con un oráculo independiente; eso es **evidencia numérica de que la fórmula final es
correcta, no una demostración formal del paso algebraico** (el texto lo dice). El bloque va **fuera del verificador de cifras**
(es texto de catálogo, no sale de la traza) y se rotula como tal; sin deducción aplicable lo dice y no inventa una.

## 4. Lo que no se ha demostrado / decisiones declaradas

- El verificador comprueba **cifras, unidades y nombres**, no si una frase es **verdadera** («el diodo está en directa»): una afirmación
  falsa sin números pasa. No lee números escritos con letras.
- «Óptimo/mínimo» se detecta por palabras; una paráfrasis («la mejor opción») pasa.
- La **penalización de las pistas** (0.8 / 0.5 / 0) es una **decisión de diseño no validada**. `MasteryService` actualiza con peso fijo,
  así que la penalización real es **quitar el veredicto** (nivel 2: un acierto deja de contar; nivel 3: nada cuenta), no escalarlo; el
  multiplicador solo afecta a la puntuación informada.
- `discrepancia()` clasifica por **indicios** (redondeo, un error típico del catálogo, desconocida); «convención» es una hipótesis, no una certeza.
- El tutor con LLM solo se ha probado con un **proveedor falso**; con Ollama o con un modelo real no se ha ejecutado nada.
- No se han hecho pruebas con alumnos: que los niveles o los modos **enseñen** no está medido.
- Los modos de predicción, asistido, error y comparación son para **resoluciones DC lineales**; no hay modos sobre transitorio, AC ni dispositivos no lineales.
- La UI solo se ha ejercitado sin pantalla; no se ha revisado el aspecto ni la accesibilidad.
- La CI de GitHub.

## 5. Lo que sigue sin hacer o bloqueado (CI-14 **no** se cierra)

Estado de los siete puntos que había el 2026-11-27, revisados el 2026-11-28 (§7):

| # | Punto | Estado el 2026-11-28 |
|---|---|---|
| 1 | Traza→explicación en las familias sin adaptador probado | **hecho en su alcance**: 16 productores de las 8 familias (convertidores aislados, filtros, osciladores, PLL, ADC/DAC, RF, magnéticos, térmico) explican en los 5 niveles con el verificador pasando (`EXTRA` de `circuits_tutor_cobertura.py`). Un caso por productor, sin barrido de entradas; §16.1 no fija sus contenidos, así que no se mide qué traen. Defecto hallado: el PLL se descartaba entero (§7) |
| 2 | Sustituciones como capas sobre el esquema | **hecho**: `tutor/esquema.py`; capa L5 (rol y texto de la sustitución junto a la pieza) y L7 (hipótesis del paso). Reconoce 5 frases de los solvers; lo que un solver diga con otras palabras **no** se dibuja |
| 3 | PDF del cuaderno | **hecho** (desde el HTML, `ui/informe_pdf`); probado leyendo el texto del PDF con `pypdf` |
| 4 | UI del modo asistido y de la pista graduada | **hecho**: pestaña «Aplica tú el paso» |
| 5 | Reejecución al cambiar un valor en calculadoras y trazas E0 | **hecho**: `modos.propaga_productor` reejecuta el productor (calculadora `calc_*`, productor E0 o cualquier función explicable) con el valor nuevo. Solo en el servicio: la UI del tutor del esquema sigue siendo de DC |
| 6 | LLM real y variantes de enunciado | **variantes hechas** (`tutor/enunciados.py`, `variante_enunciado`). **LLM real: no probado, bloqueado** (ver abajo). Defecto hallado sin modelo: el tutor leía como texto plano lo que `OllamaProvider` pide en JSON (§7) |
| 7 | Recalcular al cambiar una convención y mostrar la diferencia | **hecho para los productores que declaran la convención** (`modos.cambia_convencion`): amplitud pico/eficaz del régimen sinusoidal (adaptador nuevo `desde_fasorial`) y dB 20·log/10·log; el cuaderno exporta la diferencia. Un productor que no declara convenciones se rehúsa |

Sigue abierto:

1. **LLM real.** Se intentó instalar Ollama en el contenedor el 2026-11-28 (descarga oficial de `ollama.com`, 1,6 GB); ejecutar el binario descargado quedó **bloqueado por la política de permisos del entorno** y no se forzó. Falta ejecutar con un modelo real (`OllamaProvider`) las preguntas libres y las variantes de enunciado; todo lo de §16.5 está probado solo con proveedores falsos y con el prompt real de `OllamaProvider` interceptado.
2. Comparar métodos y el modo asistido siguen siendo **de DC lineal** por naturaleza (los métodos son de DC); con reactivos se rehúsa con el motivo.
3. La UI del tutor del esquema solo resuelve en DC: la reejecución, el cambio de convención y los modos fuera de DC están en el servicio, sin pantalla propia.
4. Las capas reconocen frases concretas; no hay capas para transitorio o AC (el tutor del esquema no los resuelve).
5. Las variantes de enunciado se verifican por **forma** (cada número es un dato o una cifra del enunciado del motor, y están todos): una redacción que cambie «serie» por «paralelo» pasa. «bode-sintesis» no trae `datos` y se rehúsa.
6. Las calculadoras con varios resultados pierden la unidad de cada uno en el adaptador de `Resultado`: en «predice y corrige» se pide el número en SI y se dice.

CI-10 y siguientes no se han tocado en esta fase.

## 6. Comandos y resultados (local, no CI)

```text
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -o addopts="" tests -m "not slow and not perf and not external" -q -n 4
```
Resultado observado sobre el estado final de esta fase y del cierre de CI-13: **0 fallos, 21 155 pasan, 192 saltadas, 1 xfail**. La 1.ª pasada dio 7 fallos (6 de capas
míos y el de `ci12_ui_render`, ya atribuido); el detalle y las causas están en `GATE-CIRCUITS-LAB-CI13-CIERRE.md` §6. **Excluidas del comando**: `slow`, `perf` y `external`
(ngspice, LibreOffice, Word). **La CI de GitHub no se ha ejecutado**: ningún resultado de este gate es de CI.


## 7. Actualización 2026-11-28: puntos 1–7 de §5

Local, Linux, Python 3.13.18, PySide6 sin pantalla. **No es CI.**

Ficheros nuevos: `domain/circuits/tutor/esquema.py`, `domain/circuits/tutor/enunciados.py`; cambios en `explicable.py`
(`desde_fasorial`, cero sin «0e+0»), `modos.py` (`propaga_productor`, `cambia_convencion`, preguntas y desafío fuera de DC),
`cuaderno.py` (`diferencias`), `cifras.py` (nombres con decimal), `application/circuits_tutor.py`, `circuits_tutor_cobertura.py`
(`EXTRA`), `ui/circuits_tutor.py`, `ui/schematic.py` (texto de la sustitución en la capa L5) y `ui/circuits.py` (enganche al lienzo).

Pruebas nuevas (98): `test_circuits_ci14_capas_asistido.py` (19), `_convenciones_fasorial.py` (7), `_llm_enunciados.py` (47),
`_familias_extra.py` (18), `_modos_no_dc.py` (7) y la de pestañas de `_ui.py` ajustada (8 pestañas). Oráculos escritos aparte:
nudos a mano con `Fraction` (modo asistido), τ = RC, RL serie con X_L = R (|I| = 1/√2 A, P = 2,5 W con cualquier convención de
amplitud), Routh a mano (2 cambios de signo frente a 0), g_m = I_C/V_T y A_v = −g_m(R_C‖r_o) con V_T = 25,85 mV, 20 y 10 dB para la
razón 10. Barrido: las 16 plantillas del generador de CI-13 × 5 semillas para las variantes de enunciado.

Defectos hallados y corregidos:
1. **Formato del LLM**: `OllamaProvider` pide «a single JSON object», y el tutor trataba la respuesta como texto plano; con Ollama real
   el alumno habría visto el JSON o un texto descartado. Ahora se pide y se lee `{"texto": …}` (texto plano de otros proveedores sigue valiendo; otro JSON se descarta).
2. **PLL**: el resultado `engancha_1.2` dejaba la cifra «.2» suelta al enmascarar el identificador y la explicación entera se descartaba
   en 4 de 5 niveles. Regresión en `_familias_extra.py`.
3. `muestra(0, "rad")` escribía «0e+0 rad».
4. El modo asistido con un circuito no DC lanzaba la excepción del motor sin envolver; ahora es un `ValidationError` con el motivo.
5. Al probar las variantes: 7 de las 16 plantillas tienen cifras en su propio enunciado («2.º orden», «t = 0»); el verificador las rechazaba. Esas cifras también son del motor y se admiten (exactas).

Comando: `QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" -q -p no:cacheprovider tests/test_circuits_ci14_*.py` →
**343 passed** (las 227 del 2026-11-15 + las 18 del 2026-11-27 + las 98 nuevas que recogen estos ficheros con sus parámetros).
Arquitectura: `tests/test_architecture.py tests/test_e0_execution_trace.py` → 84 passed, 1 skipped. La suite completa: ver el informe de la sesión.

Lo que **no** se ha demostrado: que las capas, los modos o las variantes **enseñen** (sin alumnos); el aspecto en una pantalla real;
el LLM real; la corrección del sentido de una variante de enunciado; los modos con entradas fuera de los casos nombrados.


## 8. Cierre con desviaciones (2026-12-15)

Se declara **CI-14 cerrada con desviaciones**: verificación solo local (346 tests de
`ci14_*` + `ci16_llm` verdes el 2026-12-15; ver gate de evidencia §14). Desviaciones
declaradas: (1) el LLM real sigue sin probar (bloqueo de entorno, §5 punto 6: el
proveedor existe y está apagado por defecto; su contrato está probado con falsos);
(2) la CI de GitHub no se ha ejecutado, por instrucción expresa del usuario.
Los modos asistido/comparación siguen siendo de DC lineal por naturaleza (§5).
