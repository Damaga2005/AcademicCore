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


## 6. Franja §21.3 (b) RF: UCSB ECE145A/218A 2014 (2026-12-15)

Fuente oficial (dominio `ucsb.edu`, carpeta `exam_solutions` del profesor Rodwell):
<https://web.ece.ucsb.edu/Faculty/rodwell/Classes/ECE218a/exam_solutions/2014_MT_solution.pdf> —
Mid-Term 12-nov-2014, ECE145A (undergrad) / ECE218A (graduate), soluciones manuscritas del profesor
(PDF escaneado sin capa de texto; leído por páginas). El examen declara «5% accuracy is fine».
Verificación previa en scratch contra el motor y test
`tests/test_circuits_ci10_examen_ucsb_ece218a_2014.py` (**5 passed**):

| Caso | Clave oficial | Motor | Resultado |
|---|---|---|---|
| P1b: línea Z0=29 Ω, τ=250 ps, RL=150 Ω | Γ(DC)=0.5 → RL=150; Γ(1 GHz)=−0.8 → Zin=5.55 Ω, Z0=√(150·5.55)=29 Ω | Γ(DC)=0.5000; Γ(1 GHz)=−0.7983 (Zin=5.6067) | pasa (tolerancia 0.01) |
| P1c: línea Z0=50 Ω, τ=250 ps, RL=150 Ω | Γ(1 GHz)=−0.5 → Zin=16.66 Ω, Z0=50 Ω | Γ(1 GHz)=−0.5000 (Zin=16.6667) | pasa |
| P3b: microstrip 3 cm/5 mm/1 mm, εr=1 (Z0=75.4, τ=100 ps, C=1.333 pF, L=7.54 nH), RL=1 | Zin(100 MHz) ≈ 1+j4.74 Ω (aprox. lumped) | 1.0040+j4.7430 Ω (línea exacta) | pasa |
| P3c: idem a 2.5 GHz (λ/4) | Zin ≈ 5.74 kΩ manuscrito | 5685.2 Ω con Z0=75.4 y vp=3e8 exactos (=Z0²/RL) | pasa al 2%: la clave manuscrita difiere un 1% de su propio 75.4²=5685; se registra la discrepancia, no se fuerza |
| P4: ZA≈2+j2.3 (100+j115 Ω) a 1 GHz → 50 Ω | serie Cs=1.59 pF (1ª sol.) o Ls=15.9 nH (2ª), leídos de la carta | `lc_match`: Xs=−95.46 Ω → Cs=1.667 pF (4.8%); Xs=+95.46 Ω → Ls=15.19 nH (4.4%) | pasa al 5% del examen; el elemento shunt difiere del manuscrito porque el punto B se eligió sobre lecturas de carta (g≈0.2): ambas redes adaptan exactamente la carga exacta, se aserta solo el elemento serie |

Notas de método: P3a no entra como test —el motor de microstrip no reproduce la aproximación
«ignoring fringing» del examen—; sus totales oficiales (C=1.333 pF, L=7.54 nH) se transcriben en
P3b como datos del enunciado. Problemas 2 (parámetros Y/S simbólicos) y 5 (cascada S simbólica)
quedan catalogados sin test en esta franja: sus claves son expresiones algebraicas, no valores.

Clase de la evidencia: **examen + soluciones oficiales** (dominio oficial universitario).
Esto cubre §21.3 (b) solo para RF en los casos nombrados; no cierra CI-10 (sin gate propio;
quedan 16 ítems con límite y la comprobación completa de §21.3 b de RF).

### Búsquedas PW/CT/ME en esta franja (sin resultado utilizable todavía)

- Buscador integrado: HTTP 402/429 en todas las consultas. DuckDuckGo: reto antibot (202).
  Bing: resultados de diccionarios por locale. Google solo vía navegador real.
- PW («power electronics exam solutions»): guías docentes y programas (Zaragoza, UT Austin,
  Pittsburgh…), ningún examen con soluciones oficiales descargable.
- CT: manuales de soluciones de libros (Nise, Ogata) y el *Supplemental Exercises and Solutions*
  de Caltech CDS (`cds.caltech.edu`, material oficial de curso, no examen): candidato de otra
  clase, sin verificar en esta franja.
- ME: sin resultados parseables en la única consulta completada.
Quedan para la siguiente franja, con búsqueda por repositorios oficiales concretos.
