# Gate — Circuitos: evidencia que falta (inventario vivo)
Fecha: 2026-12-15 · Rama: `circuits/evidencia-ausente` desde `origin/main` (`81ff6f02`).
Objetivo: reunir evidencia para todos los casos que faltan a los cierres formales de CI-8 a CI-16 y a §21.3 (b). Cada caso queda clasificado por la evidencia que necesita y su estado; «bloqueado» no es «resuelto».
## 1. Cuantificación desde la matriz generada (`CIRCUITS_MATRIX.md`, 260 ítems)
- ENLAZADO 260, SIN_PRUEBA 0, SIN_ENLACE 0 (cabecera de la matriz, verificada por conteo de filas).
- Con límite declarado: 126 ítems. Indicio de oráculo por nombre de fichero: 86. Oráculo «no evaluado» ítem a ítem: 172.

| Familia | Ítems | Con límite | Oráculo no evaluado |
|---|---:|---:|---:|
| CI-AC | 46 | 12 | 34 |
| CI-AN | 57 | 44 | 14 |
| CI-CCE | 35 | 8 | 25 |
| CI-CT | 15 | 2 | 7 |
| CI-DEV | 41 | 6 | 35 |
| CI-ME | 16 | 13 | 15 |
| CI-PW | 26 | 25 | 22 |
| CI-RF | 24 | 16 | 20 |

Clave de lectura: «con límite» es alcance declarado (no siempre falta una prueba); «oráculo no evaluado» sí es evidencia ausente: hay símbolo y prueba enlazados, pero nadie ha clasificado ítem a ítem si esa prueba contrasta con un oráculo independiente (precedente: `GATE-CIRCUITS-LAB-MATRIZ-NO-VERIFICADOS.md`, 8 ítems).
## 2. §21.3 (b): exámenes reales — evidencia ya presente en el repo
| Fichero | Tests aprox. | Fuente citada en cabecera |
|---|---:|---|
| `tests/test_circuits_ci2_examenes.py` | 4 | 2026, MIT, examen, examenes |
| `tests/test_circuits_examen_cce_20240112.py` | 7 | 2024, 2026, MIT, examen, Examen |
| `tests/test_circuits_examenes_tc_resueltos.py` | 53 | 2026, 2024, MIT, examen |
| `tests/test_circuits_mit_ocw_6003_examenes.py` | 3 | https://ocw.mit.edu/courses/6-003-signals-and-systems-fall-2011/, 2009, 2011, MIT, examen |
| `tests/test_circuits_mit_ocw_6012_examenes_motor.py` | 13 | 2026, 2009, MIT, examen |
| `tests/test_circuits_mit_ocw_6013_examen_motor.py` | 4 | 2009, 2026, MIT, examen |

Huecos §21.3 (b) por bloque (filas CI-9 a CI-12 del catálogo): CI-9 (DE y CA), CI-10 (RF), CI-11 (potencia), CI-12 (control y medida) sin comprobación de ejercicios reales propia; CI-13 conjunto dorado bloqueado (PDF del usuario fuera del repo) y CI-15 fila 5.4 = n/a bloqueado (CI-13).
## 3. Huecos por bloque que no son §21.3 (b)
- CI-8: comprobar una a una las fichas B.4/segundo camino (166 en `CALC`), identificar las 2 `calc_*` sin ficha, y buscador/historial §14.4.
- CI-12: capa pasos/UI de 12.1 pendiente; CI-12.4 sin gate propio.
- CI-13: ≥3 ejemplos en otros bloques, contraejemplo del corrector en el lienzo, asistente para tablas/imágenes.
- CI-14: LLM real sin probar (entorno).
- CI-15 §5: CI de GitHub, Windows/macOS, OneDrive y ficheros reales de otras marcas por probar.
- CI-16: A16 (lector de pantalla, solo usuario) y G3 (certificación final §20.3: requiere el resto de la matriz y la CI de GitHub) = los 2 «no hecho» de su matriz.

## 4. Bloqueados que solo desbloquea el usuario o el entorno
- PDFs del conjunto dorado de CI-13 (§21.3 b) fuera del repositorio.
- A16/G3 de CI-16 y cualquier decisión sobre excepciones de rendimiento ya documentadas.
- CI de GitHub (instrucción expresa de no ejecutarla), LLM real (sin entorno) y plataformas Windows/macOS/OneDrive (CI-15 §5).

## 5. Registro de avances
- 2026-12-15: inventario cuantificado (260 ítems; 126 con límite; 172 oráculo no evaluado) y auditoría de ficheros de examen ya presentes (tabla §2). Siguiente por franjas: (a) exámenes/soluciones oficiales por bloque (§21.3 b, RF/PW/CT/ME), (b) clasificación ítem a ítem del oráculo (172), (c) CI-8 fichas, (d) CI-12 UI 12.1/12.4.
