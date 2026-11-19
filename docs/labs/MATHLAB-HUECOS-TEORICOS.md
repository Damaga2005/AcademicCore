# MathLab: inventario de operaciones, teorías y teoremas ausentes

Catálogo vivo, creado el 2026-11-19. Inventaria **funcionalidad que el propio repositorio
declara como no implementada**, no huecos de cobertura de tests (esos están en
`MATHLAB_VALIDACION_OFICIAL.md`) ni pasos sin LaTeX (en `PASOS-LATEX-COBERTURA.md`).

Regla de lectura (AGENTS.md, 1-2, 8): un ítem aparece aquí solo si hay una afirmación
documental o un mensaje de rechazo del motor que lo respalde. «No aparece con ese nombre»
es evidencia, no prueba de inexistencia: puede existir con otro nombre (p. ej. el teorema
del valor intermedio está implementado como `bolzano`).

## 1. Método y alcance

- Fuentes documentales: `docs/labs/MATH_LAB.md`, `docs/labs/COVERAGE_CATALOG.md`
  (familias M-00…M-19), `docs/roadmap/ROADMAP.md`, `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`,
  `README.md` y el spec de LaTeX.
- Fuente de código: ~130 módulos de `src/academic_core/domain/circuits/mathlab/` y los
  tests `tests/test_mathlab_*.py`. Búsqueda de `UnsupportedError`, `_no(...)`, `NO_RULE`,
  `NotImplementedError`, `TODO/FIXME` y de los nombres de teorema del syllabus.
- No se ejecutó la suite completa; sí se comprobaron las coincidencias de texto y se
  ejecutaron los casos señalados cuando era necesario.

## 2. Lo que sí hay (contexto para no sobreclamar)

129 operaciones registradas (`pulido.certifica()`, medido localmente el 2026-11-19;
125 antes de ML-24 y 127 después). Entre los teoremas/métodos implementados y con evidencia:
Rolle, Bolzano y valor medio (`calculo_extra.py`); función implícita e inversa, Weierstrass,
Schwarz/Clairaut (`teoremas_calculo.py`); Cayley-Hamilton, rango-nulidad, Gershgorin y
teorema espectral (`teoremas_lineales.py`); Green, Stokes, Gauss, Fubini y Leibniz; teorema
central del límite; KKT y Markowitz; Galois con certificado de Dedekind; Parseval y Bessel
en espacios de Hilbert; Cramér-Rao, Neyman-Pearson y ROC; teorema maestro, Liu-Layland, RTA,
Bellman, Kraft y Huffman; Euler-Cauchy, Clairaut, Picard, Wronskian, splines, QR y Jordan.

## 3. Huecos con nombre en el syllabus y sin implementación verificada

| # | Hueco | Fuente (línea) | Evidencia de ausencia | Estado |
|:-:|---|---|---|---|
| 1 | **Supremo e ínfimo** (T1, números reales) | `MATH_LAB.md:130`, `:1204` | 0 coincidencias de `supremo`/`ínfimo`/`infimo` en `src/` y tests | **Cerrado** (2026-11-19): operación `sup_inf`, commit `d2bea069` |
| 2 | **Cotas racionales** (justificar `2√2 < π`, `e < 3` sin calculadora) | `MATH_LAB.md:1168` | 0 coincidencias de `cotas racionales` | **Cerrado** (2026-11-19): operación `cotas`, commit `04bb32e1` |
| 3 | **Sustituciones de Euler** (integrales irracionales) | `MATH_LAB.md:1196` (la fila de Euler está en `:1197`) | 0 coincidencias de `sustitución de Euler`; el integrador usa completar cuadrados y sustituciones trig/hiperbólicas | **Cerrado** (2026-11-19, ampliado ML-26): operación `sustitucion_euler`; tres formas sobre √cuadrática, con √a irracional integrado sobre ℚ(√a) (`euler_torres.py`). Alcance: `P(x)·(√Q)^±1` con `P` polinómico racional; siguen fuera las integrandas con otros radicales o `P` no polinómica |
| 4 | **Ley de los grandes números** | `MATH_LAB.md:271` | Solo aparece como justificación; 0 coincidencias en código; sin operación ni test | **Cerrado** (2026-11-19, ampliado ML-26): operación `grandes_numeros`; ley débil iid para Bernoulli, binomial y uniforme discreta (convolución exacta), `n ≤ 2000` por recurrencia sobre `Fraction`, cota de Chebyshev y simulación sembrada con presupuesto explícito. La ley fuerte sigue fuera de alcance |
| 5 | **Teoría de grupos general** | `COVERAGE_CATALOG.md:525` («grupos/cuerpos cuando proceda») | Solo aritmética de cuerpos finitos y certificado de resolubilidad en `galois.py`; no hay motor de grupos | Parcial (cuerpos sí, grupos no) |
| 6 | **Demostrador formal general** | `MATH_LAB.md:220`, `:1637` | Declarado ausente; `teoremas_calculo.py` tiene 6 trazas axiomáticas fijas y `demuestra.py` patrones concretos | Fuera / limitación declarada |

## 4. Rechazos explícitos del motor (teoría no disponible)

Cada fila es un mensaje real de `UnsupportedError` (o `NO_RULE`), no una inferencia.

| Área | Mensaje / código | Significado |
|---|---|---|
| Polinomios | `cubica.py:167` «grado = 5: no hay fórmula general por radicales (Abel-Ruffini)»; `algebra.py:223`; `primitivas.py` | Factores irreducibles de grado ≥ 5 sin primitiva exacta |
| EDO | `edo.py:1314-1317` «no es de ningún tipo con solución exacta conocido …» | EDO no lineales fuera de las familias reconocidas → numérico |
| Integración | `integracion.py:323` «sin primitiva de …»; `MATH_LAB.md:438` (caso Risch no elemental) | Primitivas no elementales |
| Límites | `limite.py:768` (Puiseux no implementada), `:1320-1321` (`ln(ln)`, `ln(ln(ln))`), `:1369` (escala superexponencial) | Límites fuera de la escala del motor |
| Funciones especiales | `gamma.py:41` «solo enteros y semienteros tienen forma cerrada exacta» | Γ exacta parcial |
| Distribuciones | `distribuciones.py:493` (δ·δ indefinido), `:721` (convolución solo con deltas) | Operaciones no definidas |
| Álgebra lineal | `algebra.py:350` (autovectores irracionales), `:745` (SVD exacta U,V), `matrices_avanzadas.py:1201`, `espacios.py:722-723` | Descomposiciones/rango paramétrico no disponibles |
| Operadores | `operadores.py:376-377` «cambio directo entre dos sistemas curvilíneos … no implementado» | Requiere pasar por cartesianas |
| Señales/física | `fasores.py:326-332` (fases no π/2), `campos.py:447` (modo en corte), `fisica.py:276` (energías no confinadas), `senales.py:576` (colas exponenciales solo numéricas) | Cifras numéricas o rechazo |
| Derivada direccional | `multivar`/`direccional` calcula `∇f·û` y lanza `UnsupportedError` en puntos no diferenciables | La definición por límite sí funciona (ver `MATHLAB_VALIDACION_OFICIAL.md`) |

Los rechazos son **fail-closed por diseño**: `mvexpr.py:1925` exige `UnsupportedError` con
motivo en español y prohíbe el fallback silencioso. No hay `xfail` que oculte estos huecos:
se codifican con `pytest.raises(UnsupportedError)` en 12 ficheros de tests.

## 5. Familias del catálogo en estado PENDIENTE/PARCIAL

17 de 20: M-00 (PARCIAL), M-02/M-03/M-09 (PARCIAL), M-04/M-10…M-16/M-18/M-19 (PENDIENTE),
M-05/M-07 (PENDIENTE/PARCIAL), M-17 (PARCIAL, frontera SIGNALS_LAB). Solo M-01 está
COMPLETADA y M-06/M-08 CERTIFICADAS.

**Conflicto documental:** `MATH_LAB.md:64` y `:1968-2010` afirman que esas familias están
implementadas y certificadas, y sus operaciones (`discreta`, `codigos`, `informacion`,
`refuerzo`, `aprende`, `finanzas`, `deteccion`, `campos`, `hilbert`…) sí están registradas.
Estos estados son una deuda de sincronización documental, **no** una prueba de código ausente.

## 6. Fuera de alcance decidido

MATLAB; propiedades de sistemas y respuesta en frecuencia (SIGNALS_LAB); cuantización SQNR
salvo la calculadora; lectura de figuras del enunciado (sin OCR); criterios 4 y 9 del gate
(juicio y orden de entrega). `MATH_LAB.md:1655` marca como fuera temas que §17 da luego por
implementados: otra contradicción pendiente de reconciliar.

## 7. Límites

- No se afirma que no exista una implementación equivalente con otro nombre.
- No se inventaron teorías ausentes que el syllabus no menciona (Banach, martingalas,
  programación lineal y teoría de categorías no aparecen en el syllabus de MathLab).
- No se ejecutó la suite completa ni CI. Los estados de §3-§6 son inventario, no certificación.
