# MathLab: validación del motor contra soluciones oficiales (AGENTS.md, regla 11)

Catálogo vivo, creado el 2026-11-19 a raíz de la auditoría de MathLab. Cada fila de la §2
significa: **el motor resuelve el ejercicio** por una entrada pública y su salida se compara
con la cifra o clasificación impresa en la solución oficial. Solo cuenta lo que ejecuta el
motor; los tests que comprueban álgebra escrita en el propio test se registran como
exclusiones (§3), no como evidencia de la regla 11.

 Referencia de diseño: `docs/gates/GATE-MATH-LAB-CERTIFICATION.md`,
 `docs/labs/COVERAGE_CATALOG.md` y `docs/specs/PASOS-LATEX-COBERTURA.md`.

## 1. Fuentes y recuento (medido el 2026-11-19)

Comando: `PYTHONPATH=src python -m pytest <los 11 ficheros de abajo> -q -p no:cacheprovider -n 4`
→ **286 passed, 0 failed, exit 0**. Recuento por `pytest --collect-only -q`.

| Fuente oficial citada | Fichero | Tests | Entrada al motor |
|---|---|---:|---|
| Exámenes UPC Càlcul Vectorial 2016-2025 (9 convocatorias + parciales) | `tests/test_mathlab_examenes_upc.py` | 26 | 8 usos de `C.calcular`; el resto, funciones de dominio |
| Exámenes UPC EDT (guías de J. Jiménez Urroz) | `tests/test_mathlab_examenes_upc_edt.py` | 15 | funciones de dominio |
| Exámenes UPC Probabilitat i Processos 2022-2026 (13 convocatorias) | `tests/test_mathlab_examenes_upc_probabilitat_processos.py` | 15 | `C.calcular` + funciones de dominio |
| Cuaderno oficial Càlcul Vectorial (ETSETB-UPC, 29 p., 121 problemas) | `tests/test_mathlab_problemes_calcul_vectorial.py` | 26 | 1 uso de `C.calcular` (reparado); el resto, dominio |
| Cuadernos Temáticos Probabilitat i Processos (189 p.) | `tests/test_mathlab_problemes_probabilitat_processos_tematics.py` | 22 | funciones de dominio |
| Auditoría de estrés P i P (3 documentos UPC) | `tests/test_mathlab_probabilitat_processos_stress_audit.py` | 16 | `C.calcular` + dominio |
| Batería Cálculo UPC 2015-2022 | `tests/test_mathlab_calculo_certificacion_upc.py` | 16 | funciones de dominio |
| Exámenes Álgebra UPC 2002-2024 | `tests/test_mathlab_algebra_certificacion_upc.py` | 33 | funciones de dominio |
| Certificación gráfica UPC | `tests/test_mathlab_calculo_graficas_certificacion_upc.py` | 15 | `C.calcular` |
| Libro oficial *Problemes d'Electromagnetisme* (M. Net, UPC, 57 p.) | `tests/test_physics_problemes_electromagnetisme_net.py` | 36 | funciones de dominio |
| Auditoría de estrés Electromagnetismo UPC | `tests/test_physics_electromagnetisme_stress_audit.py` | 66 | funciones de dominio |
| **Total** | **11 ficheros** | **286** | |

Estos 286 tests pasan, pero **no son todos evidencia de la regla 11**: la tabla inventaría las
fuentes; la §2 inventaría los casos con comparación trazable y la §3 los excluidos.

## 2. Casos con respuesta oficial trazable

Tolerancia declarada: `1e-9` en integrales, `1e-12` en Stokes y en el ángulo, `1e-9` en el
volumen. Las cifras del motor se obtuvieron ejecutando las entradas publicadas aquí, no
copiando la respuesta. Los tres casos marcados **(reparado)** eran tautologías hasta el
2026-11-19 y ahora ejercitan el motor.

| Caso (fuente / ejercicio) | Oficial | Motor | Resultado | Entrada al motor |
|---|---:|---:|:---:|---|
| UPC, final 01-06-2017, P4 | 25π/6 = 13.0899693900 | 13.0899693900 | coincide | `C.calcular("multiple", iterada)` |
| UPC, final 20-06-2016, P4 | 8/3 = 2.6666666667 | 2.6666666667 | coincide | `C.calcular("multiple", iterada)` |
| UPC, final 15-01-2018, P2 | silla (0,0); mínimos (1,1), (1,-1) | mismo texto | coincide | `C.calcular("multivar", criticos)` |
| UPC, final 15-01-2018, P3 | 9π/64 = 0.4417864669 | 0.4417864669 | coincide | `C.calcular("multiple", iterada)` |
| UPC, final 01-06-2021, P2 | silla (0,0); mínimos (1,1), (-3,3) | mismo texto | coincide | `C.calcular("multivar", criticos)` |
| UPC, final 12-06-2023, P2 | 64π/5 = 40.2123859659 | 40.2123859659 | coincide | `C.calcular("multiple", iterada)` |
| UPC, final 14-06-2024, P1 | sillas (0,0), (-3,-3) | mismo texto | coincide | `C.calcular("multivar", criticos)` |
| UPC, final 20-06-2016, P2 **(reparado)** | π/2 = 1.5707963267948966 | 1.5707963267948966 | coincide | `DF.recta_tangente` + `DF.tangente_interseccion` |
| UPC, final 28-05-2025, P1 **(reparado)** | −π = −3.1415926536 | −3.1415926536 (exacto `-pi`) | coincide | `C.calcular("vectorial", stokes)` |
| Cuaderno Càlcul Vectorial, secció 6 P12 **(reparado)** | (4/3)π·2·3·4 = 100.5309649149 | 100.5309649149 | coincide | `C.calcular("multiple", iterada)` |

**Recuento de la §2:** 10 casos en alcance, 10 coinciden, 0 discrepancias, 0 no soportados,
0 excluidos *de esta tabla*. No se afirma que sean todos los casos oficiales del repositorio.

## 3. Exclusiones y huecos declarados

- **Tests que comprueban álgebra escrita en el test, sin llamar al motor.** Verificados por
  lectura del cuerpo en `test_mathlab_examenes_upc.py`:
  - `test_upc_2021_06_01_problema_1_inversa_local`: `det_dg = -y_val; assert det_dg == -2.0`.
  - `test_upc_2023_06_12_problema_1_direccional`: diferencia finita escrita a mano sobre la
    fórmula del enunciado, comparada con `sqrt(2)/4`.
  - `test_upc_2025_05_28_problema_3_gauss_cono`: `int_div - flujo_tapa` calculado a mano.
  - `test_mathlab_problemes_calcul_vectorial.py::test_seccio1_problema2_corbes_de_nivell`:
    completa cuadrados en Python y compara identidad consigo mismo.
  No cuentan como validación regla 11. Quedan como **gap pendiente de reparación**, no como
  fallo: pasan, pero no dicen nada del motor.
- **Sin trazabilidad de documento.** Ningún test de MathLab registra PDF, SHA ni página; como
  mucho, convocatoria + número de problema en la docstring. Circuitos sí lo hace en
  `CIRCUITS_VERIFICACION_PDF.md`. La procedencia de las cifras de la §2 es la que declara cada
  docstring de test, no una lectura programática del PDF.
- **Cobertura parcial de las colecciones.** El gate afirma «casos concretos… no la colección
  entera» (`GATE-MATH-LAB-CERTIFICATION.md:21`). Los 121 problemas del cuaderno y los 13
  exámenes no están recorridos exercise-by-exercise en esta tabla.
- **Filosofía documental.** `MATH_LAB.md:1613` dice «ninguna solución oficial es oráculo» y
  `:1810` prefiere la verificación por segundo camino. Es un diseño defendible, pero no
  sustituye a la comparación exigida por la regla 11; este catálogo es el primer intento de
  hacerla explícita para MathLab.
- **Cifras históricas no reproducibles desde el documento.** El gate dice «240 pruebas en 8
  ficheros»; el recuento actual es 286 en 11 (§1). `COVERAGE_CATALOG.md:468` dice «49 pruebas»
  para `test_mathlab_examenes_upc_probabilitat_processos.py`, que define 15 y no tiene
  `parametrize`. Ambas cifras se corrigen en esta revisión.
- **CI remoto no ejecutado** para esta revisión; la ejecución de 286 tests es local.

## 4. Lo que NO prueba

Que los solvers sean correctos para toda entrada; que las 286 pruebas cubran todos los
problemas de las fuentes citadas; que el renderizador KaTeX funcione en pantalla real o en el
`.exe`; que la suite completa o el CI pasen. Los 10 casos de la §2 validan **solo esos 10
casos** (AGENTS.md, reglas 1-2 y 11).
