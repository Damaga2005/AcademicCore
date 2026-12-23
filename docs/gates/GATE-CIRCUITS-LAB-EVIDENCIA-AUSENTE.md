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


## 7. Franja §21.3 (b) PW: MIT 6.622 Spring 2023, Assessments #1–#10 (2026-12-15)

Fuente oficial: MIT OpenCourseWare, curso 6.622 Power Electronics (Spring 2023), sección
«Assessments» con PDF de enunciado y de soluciones por assessment (tipo de recurso OCW:
«Exams, Exam Solutions»). Leídos los PDF de soluciones #1, #2, #3, #5, #7 completos y los
enunciados de #4, #6, #8, #10. Verificación previa en scratch contra el motor y test
`tests/test_circuits_ci11_examen_mit622_2023.py` (**2 passed**):

| Caso | Clave oficial | Motor | Resultado |
|---|---|---|---|
| A5: MOSFET Cree C3M0016120D, Pdiss=6 W, TA=70 °C; RθJC=0.27 (datasheet), pad 4.0 °C·cm²/W ÷ 2.5 cm² = 1.6, RθSA=10 °C/W | TJ = 141.22 °C (ΣRθ=11.87) | `calc_red_termica`: Tj=141.22, Rth_total=11.87 | pasa exacto |
| A7 (a/b): inversor trifásico SPWM, Vdc=600 V, m=1 | pico fundamental línea-neutro 300 V; rms ≈212 V | `calc_spwm` medio_puente: Vo1=300.000… V (mf=15 y mf=21, la fundamental no depende de la portadora, que el enunciado no da) | pasa; la rms es la definición pico/√2 |
| A7 (c): corriente por fase ≈131 A (P=75 kW, kθ=0.9) | 131 A | sin entrada de potencia trifásica de inversor en el motor | **sin test** (exigiría P/(3·V·kθ) en el test); catalogado |

Catalogados sin test (simóblicos o sin entrada en el motor; no se fuerza ninguno):

- **A1** rectificador con corriente truncada: Pav=(GVs²/2)·(π−2β+sin2β)/π, kp=kd=√[(π−2β+sin2β)/π], kθ=1.
  El motor calcula el PF desde la lista de armónicos (`calc_potencia_armonicos`), no desde β;
  obtener los armónicos en el test sería hacer la solución.
- **A2** convertidor zeta («common-positives», inverso SEPIC): VC1=−V2, V2/V1=D/(1−D), solo V1>0.
  El motor no tiene topología zeta (`calc_dcdc`: buck, boost, buckboost, cuk, sepic); el ratio
  coincide con el SEPIC pero el circuito y la polaridad interna son otros.
- **A3** transformador de tres devanados: |I3|=(1/R)(N3/N1)V1+(1/R)(N3/N2)V2. Sin entrada
  multidevanado en el motor.
- **A4** tapped-inductor (ratio en función de D, N1, N2), **A6** inversor de fuente de corriente
  (sketch de conmutación sin tercer armónico), **A8** ecuaciones de estado promediadas de una
  patente, **A10** diseño de filtro de entrada (L, C, R con criterios): enunciados leídos;
  soluciones no verificadas contra el motor en esta franja.

Clase de la evidencia: **examen/assessment oficial + soluciones oficiales** (dominio `mit.edu`).
Cubre §21.3 (b) de PW solo en los casos A5/A7 nombrados; CI-11 sigue sin gate propio y con
25/26 ítems con límite declarado en la matriz.


## 8. Franja §21.3 (b) CT y ME (2026-12-15)

### CT: Portland State ECE317 Final (Bode), examen + soluciones oficiales

Fuente: <http://web.cecs.pdx.edu/~tymerski/ece317/> (`ECE 317 FINAL EXAM_final_Bode_Q.pdf` +
`_soln.pdf`, dominio oficial `pdx.edu`). Planta G0=50, Q=1.66, ω0=2π·1000, H=1/2.
Test `tests/test_circuits_ci12_examen_psu_ece317.py` (**2 passed**):

| Pregunta | Clave manuscrita | Motor (exacto) | Resultado |
|---|---|---|---|
| Q22 fc sin compensar | 5 kHz (d), asintótico | 5080 Hz (`margins`) | misma opción; aserción 4.5–5.5 kHz |
| Q23 PM sin compensar | 0° (d), fase asintótica −180° | 7.03° | misma opción; aserción \|PM\|<10° |
| Q24 Kp para fc=1500 Hz | 0.0619 (c) | con Kp=0.0619: fc=1502 Hz | pasa al 2% |
| Q25 PM con ese Kp | 35.86° (a) | 35.78° | pasa (<1°) |

Descartado verificado: el archivo de finales de Krstic (UCSD, `flyingv.ucsd.edu`) devuelve
404 en todas las rutas candidatas (`/krstic/teaching/finals`, `/teaching/finals/final00`,
`final01-win-solution`, `midterm09-sol`, con/sin `.pdf`/`.html`): el índice de Google está
obsoleto y el servidor reorganizó el sitio. No se cataloga como evidencia.

### ME: ejemplo práctico de la Universidad de Sevilla (NO es examen)

Fuente: repositorio oficial idUS (Universidad de Sevilla), artículo-ejemplo de Díaz-Montaña
et al. (IJARCS 5(1), 2018), determinación espectrofotométrica de pKa.
<https://idus.us.es/server/api/core/bitstreams/39a6c5dc-bd5f-4f74-9708-a02152e11740/content>
Clase declarada: **material/economía de ejemplo publicado en repositorio universitario oficial,
no examen** — no satisface §21.3 (b) por sí solo, pero sí aporta un caso numérico GUM contrastado.
Test `tests/test_circuits_ci12_examen_sevilla_gum.py` (**1 passed**): Tabla 1 (presupuesto de la
concentración del patrón C=1000·P·m/(M·V)): clave C=2.5e-3 M, u(C)=1.5e-5 M; motor GUM:
C=2.5017e-3, uc=1.5036e-5 (ambos <1%). El resto del artículo (regresión ponderada del pKa) no
tiene entrada directa en el motor y no se ha forzado.


## 9. Oráculos no evaluados: clasificación ítem a ítem de CI-CCE y CI-AC (2026-12-15)

Método: para cada ítem con «no evaluado» en `CIRCUITS_MATRIX.md` se buscan marcas de oráculo
independiente (`mpmath`, `sympy`, `ngspice`, «oráculo/segundo camino/independiente/contraste»,
«diferencial») en los ficheros de prueba enlazados en su fila, y marcas débiles (valores
`Fraction`/esperados). Es una clasificación a nivel de fichero enlazado, no de función: dos
casos se revisaron a mano (contexto de la marca) y dos se corrigieron (ver notas). Una pasada
anterior por símbolo se descartó: los símbolos genéricos (`ejecuta`) aparecen en ficheros ajenos.

Resumen (59 ítems): CON_ORACULO 56 · SOLO_DEBIL 2 · MARCA_GENERICA 1 · SIN_EVIDENCIA 0.
«SOLO_DEBIL» y «MARCA_GENERICA» necesitan la auditoría fina función a función; no se dan por cerrados.

| Ítem | Clase | Marcas / nota |
|---|---|---|
| CI-CCE-02 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-03 | CON_ORACULO | diferencial |
| CI-CCE-04 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-05 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-06 | CON_ORACULO | diferencial, oráculo_segundo_camino, sympy |
| CI-CCE-07 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-08 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-09 | MARCA_GENERICA | única marca en el docstring del fichero (`test_circuits_ci1.py`: «dos caminos independientes»); contraste nodal↔Thevenin/Norton probable pero no ligado a la función en esta pasada |
| CI-CCE-10 | CON_ORACULO | diferencial |
| CI-CCE-11 | CON_ORACULO | diferencial, oráculo_segundo_camino, sympy |
| CI-CCE-13 | CON_ORACULO | diferencial |
| CI-CCE-14 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-16 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-CCE-17 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-CCE-20 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-21 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-22 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-23 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-24 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-27 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-CCE-28 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-29 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-CCE-32 | CON_ORACULO | oráculo_segundo_camino |
| CI-CCE-34 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-CCE-35 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AC-01 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AC-02 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-AC-03 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-04 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AC-05 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AC-06 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-07 | CON_ORACULO | diferencial, ngspice, oráculo_segundo_camino |
| CI-AC-08 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-09 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-11 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-13 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AC-14 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-15 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-16 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-17 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-18 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-19 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-20 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-21 | SOLO_DEBIL | valores esperados numéricos en `test_puente_12v_con_10mf` (Vp=16.97056274847714), sin declarar el oráculo en el fichero |
| CI-AC-22 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino, sympy |
| CI-AC-23 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino, sympy |
| CI-AC-24 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-26 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-29 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-31 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-33 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AC-34 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AC-35 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-37 | SOLO_DEBIL | sin marcas en ficheros enlazados |
| CI-AC-38 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AC-41 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-43 | CON_ORACULO | oráculo_segundo_camino |
| CI-AC-44 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AC-46 | CON_ORACULO | oráculo_segundo_camino |

Controles manuales de esta pasada:

- CI-AC-21 (rectificador con filtro): `test_circuits_ci8_ola3.py` no contiene ninguna marca
  fuerte; sí hay valores esperados (`Vp=16.97056274847714` en `test_puente_12v_con_10mf`) sin
  oráculo declarado → SOLO_DEBIL.
- CI-AC-37 (Bode inverso): `test_circuits_ci2_bode.py` ejercita `sintesis_inversa` con valores
  esperados de la construcción (p. ej. `k == 100` desde pendientes ±20 dB/dec) → SOLO_DEBIL.
- CI-CCE-09 (Thevenin/Norton): la única marca está en el docstring de `test_circuits_ci1.py`
  → MARCA_GENERICA, pendiente de auditoría fina.
- CI-AC-46 (nota final): marca específica en la cabecera de `test_circuits_ci33_extras.py`
  («nota: barrido exhaustivo de la nota final en Fraction y propiedades») → CON_ORACULO se mantiene.


## 10. Oráculos no evaluados: clasificación de DEV/PW/RF/ME/AN/CT (2026-12-15)

Mismo método que §9 (marcas en los ficheros enlazados por la matriz) y controles manuales de
los cinco casos no-CON. Resultado (113 ítems): CON_ORACULO 108 · SOLO_DEBIL 4 · SIN_EVIDENCIA 1.
Con §9, el total de los 172 queda: CON_ORACULO 164 · SOLO_DEBIL 6 · MARCA_GENERICA 1 · SIN_EVIDENCIA 1.

| Ítem | Clase | Marcas / nota |
|---|---|---|
| CI-DEV-01 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-02 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-03 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-04 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-05 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-06 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-09 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-10 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-11 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-12 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-13 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-14 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-17 | SOLO_DEBIL | mismo símbolo y fichero que CI-AC-21: valores esperados numéricos sin oráculo declarado |
| CI-DEV-18 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-19 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-20 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-21 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-22 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-23 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-24 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-25 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-26 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-28 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-29 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-30 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-31 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-32 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-33 | CON_ORACULO | mpmath, ngspice, oráculo_segundo_camino |
| CI-DEV-34 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-DEV-35 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-DEV-36 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-37 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-38 | CON_ORACULO | oráculo_segundo_camino |
| CI-DEV-40 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-DEV-41 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-01 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-AN-02 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-04 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-16 | CON_ORACULO | diferencial, ngspice, oráculo_segundo_camino, sympy |
| CI-AN-18 | CON_ORACULO | diferencial, ngspice, oráculo_segundo_camino, sympy |
| CI-AN-29 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-33 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-42 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-43 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-48 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-AN-50 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AN-51 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-AN-52 | CON_ORACULO | oráculo_segundo_camino |
| CI-AN-53 | CON_ORACULO | ngspice, oráculo_segundo_camino |
| CI-RF-01 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-RF-02 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-03 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-RF-04 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-05 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-06 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-07 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-08 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-09 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-10 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-11 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-12 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-13 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-14 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-15 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-17 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-21 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-22 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-23 | CON_ORACULO | oráculo_segundo_camino |
| CI-RF-24 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-01 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino |
| CI-PW-02 | SOLO_DEBIL | mismo símbolo y fichero que CI-AC-21: valores esperados numéricos sin oráculo declarado |
| CI-PW-03 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-04 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-05 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-06 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-07 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-08 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-09 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-11 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-12 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-13 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-14 | CON_ORACULO | mpmath, oráculo_segundo_camino, sympy |
| CI-PW-15 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-17 | CON_ORACULO | mpmath, oráculo_segundo_camino |
| CI-PW-18 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-21 | CON_ORACULO | diferencial, oráculo_segundo_camino |
| CI-PW-22 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-23 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-24 | CON_ORACULO | diferencial, mpmath, oráculo_segundo_camino |
| CI-PW-25 | CON_ORACULO | oráculo_segundo_camino |
| CI-PW-26 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-01 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-02 | SIN_EVIDENCIA | control manual: `test_e04_explainable_engineering_deep.py` solo aserta equivalencia entre dos envoltorios del mismo motor GUM (observadores), sin valores esperados ni oráculo |
| CI-ME-03 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-04 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-05 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-06 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-07 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-09 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-10 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-11 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-12 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-13 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-14 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-15 | CON_ORACULO | oráculo_segundo_camino |
| CI-ME-16 | CON_ORACULO | oráculo_segundo_camino |
| CI-CT-02 | SOLO_DEBIL | valores esperados de la factorización conocida (p. ej. polos −1/−10 en el comentario de `test_dominant_poles`); sin oráculo independiente |
| CI-CT-03 | SOLO_DEBIL | sin marcas en ficheros enlazados |
| CI-CT-06 | CON_ORACULO | oráculo_segundo_camino |
| CI-CT-07 | CON_ORACULO | oráculo_segundo_camino |
| CI-CT-08 | CON_ORACULO | oráculo_segundo_camino |
| CI-CT-09 | CON_ORACULO | oráculo_segundo_camino |
| CI-CT-11 | CON_ORACULO | oráculo_segundo_camino |

Controles manuales de esta pasada:

- CI-DEV-17 / CI-PW-02: mismo símbolo (`calc_rectificador`) y fichero que CI-AC-21 →
  SOLO_DEBIL (valores esperados `Vp=16.97056274847714…`, sin oráculo declarado).
- CI-CT-02: los tests de `dominant_poles` asertan sobre TFs factorizadas a mano (el propio
  test documenta «poles −1 and −10») → SOLO_DEBIL, no SIN_EVIDENCIA.
- CI-CT-03: SOLO_DEBIL confirmado (`e_ss == D(1)` exacto con comentario «K=2 -> e_ss = 2/K»,
  `kv == 0.5`); valores esperados correctos pero sin camino independiente.
- CI-ME-02: SIN_EVIDENCIA confirmado. El único test enlazado compara dos envoltorios del
  mismo motor GUM (`a.calls == b.calls`, mismas incertidumbres): auto-consistencia, no oráculo.
  Es el único de los 172 sin evidencia de oráculo ni valores esperados declarados.


## 11. Auditoría de fichas CI-8 (CALC) ítem a ítem (2026-12-15)

Método: importar todos los módulos del paquete (el registro se pobla por `registra()`),
enumerar `CALC` y las `calc_*` por AST, y buscar por ficha una función de test que la llame
y aserte `sello` en la misma función. La ficha lleva `metodo_alt` ejecutado por la propia
calculadora (`_res(..., ok=...)` produce el sello); la clase distingue dónde está la evidencia.

Inventario:

- **224 fichas** en `CALC`; **223 funciones** `calc_*`; 221 referencian su ficha vía
  `CALC[id]` en el cuerpo.
- **Las 2 «sin ficha» de la nota del 2026-11-03, identificadas:** `calc_excitacion_general`
  (ficha `CI-CALC-excitacion-general`) y `calc_fourier_filtro` (ficha `CI-CALC-fourier-filtro`),
  ambas en `respuesta_general.py`: la ficha existe y se empareja por nombre (convención del
  resolutor), pero el cuerpo no hace `CALC[id]` ni `_res` en su primer tramo.
- **1 ficha sin función `calc_*` homónima:** `CI-CALC-teoremas` (definida con `ID_CALC` en
  `teoremas.py`; su entrada no es una `calc_*` — queda como ficha servida por otra vía, a revisar).
- Por tanto **no queda ninguna `calc_*` sin ficha** tras el emparejamiento por nombre.

Segundo camino por ficha (221 fichas con función localizada por `CALC[id]`):

- **EJECUTA_CON_TEST (156):** hay función de test que llama a la calculadora y aserta el sello.
- **LLAMADA_SIN_SELLO (61):** se llama en tests pero sin asertar `sello` en esa función
  (el segundo camino se ejecuta dentro de la calculadora, pero el test no lo comprueba):
  `CI-CALC-aberrantes`, `CI-CALC-acoplamiento`, `CI-CALC-ajuste-lineal`, `CI-CALC-ajuste-linealizado`, `CI-CALC-amplificador-rf`, `CI-CALC-antialias`, `CI-CALC-armonico-pulsos`, `CI-CALC-barra`, `CI-CALC-bjt-componentes`, `CI-CALC-cascode`, `CI-CALC-conversion-amplificador`, `CI-CALC-dac`, `CI-CALC-diodo-ajuste`, `CI-CALC-doble-stub`, `CI-CALC-emc-db`, `CI-CALC-exceso-portadores`, `CI-CALC-fiabilidad`, `CI-CALC-figura-ruido`, `CI-CALC-filtro-emi`, `CI-CALC-guia-onda`, `CI-CALC-gvd`, `CI-CALC-howland`, `CI-CALC-inl-dnl`, `CI-CALC-instrumentacion`, `CI-CALC-interruptor-sh`, `CI-CALC-jfet-diseno`, `CI-CALC-jfet-fuente-corriente`, `CI-CALC-lazo-4-20`, `CI-CALC-led-serie`, `CI-CALC-linea-inversa`, `CI-CALC-linealizacion`, `CI-CALC-log-antilog`, `CI-CALC-margen-bjt`, `CI-CALC-microstrip`, `CI-CALC-mos-canal`, `CI-CALC-mos-gmb`, `CI-CALC-mos-ron`, `CI-CALC-multiseccion`, `CI-CALC-ni-temperatura`, `CI-CALC-nolineal-rf`, `CI-CALC-ntc`, `CI-CALC-onda-plana`, `CI-CALC-oscilador-rf`, `CI-CALC-ota-cfa`, `CI-CALC-par-diferencial`, `CI-CALC-perdidas-semiconductor`, `CI-CALC-plasma`, `CI-CALC-polos-inferiores`, `CI-CALC-potencia-armonicos`, `CI-CALC-pulso-linea`, `CI-CALC-rectificador-precision`, `CI-CALC-regulador`, `CI-CALC-rtd`, `CI-CALC-ruido-rf`, `CI-CALC-sensor-retardo`, `CI-CALC-sonda`, `CI-CALC-termopar-ucf`, `CI-CALC-transporte`, `CI-CALC-veracidad`, `CI-CALC-vfb`, `CI-CALC-vias-termicas`

- **Llamadas desde auxiliares (4)** (inicialmente «sin test» por buscar solo en funciones `test_*`):
  - `CI-CALC-fotorresistencia`: `calc_fotorresistencia` se llama desde `test_circuits_dispositivos_inversos.py` (auxiliares, fuera de funciones `test_*`).
  - `CI-CALC-inversor-cmos-tp`: `calc_inversor_cmos_tp` en `test_circuits_mit_ocw_6012_q2_spr01_motor.py`.
  - `CI-CALC-inversor-cmos-vm`: `calc_inversor_cmos_vm` en `test_circuits_mit_ocw_6012_q2_spr01_motor.py`.
  - `CI-CALC-poisson-tramos`: `calc_poisson_tramos` en `test_circuits_mit_ocw_6012_mathlab_motor.py`.

Pestaña §14.4 (buscador e historial): `busca()` está en `calculadoras.py` (por id, título,
asignatura y área, con términos dobles de §17.8) y el historial tiene su propio test
(`test_circuits_ci4_historial.py`). Ejecutados en esta pasada, verdes:
`pytest -k "buscador or historial"` sobre `test_circuits_ci8.py`,
`test_circuits_ci4_historial.py` y `test_circuits_ci16_terminos_dobles.py` → **10 passed**.

Conclusión acotada: las 166 fichas de la nota de 2026-11-03 son hoy 224; toda `calc_*` tiene
ficha emparejable y el buscador/historial tienen test verde. No se dan por cerradas las 61
fichas sin aserción de sello ni la ficha `CI-CALC-teoremas` sin `calc_*`: quedan señaladas.


## 12. CI-12.1 capa UI/pasos y CI-12.4 sin gate: auditoría (2026-12-15)

La fila del catálogo decía (2026-11-03) que la capa de pasos lab/UI de CI-12.1 seguía pendiente.
Auditada hoy: **la capa existe y está ejercitada**; lo que queda son huecos concretos (abajo).

### Inventario UI existente

- `src/academic_core/ui/control.py` (96 KB): `ControlPage` con pestañas
  compensación, estado, discretización, PID, polo-cero e identificación; lienzos
  (`pinta_plano_s/z/fases`, `pinta_escalon`, `pinta_bode`, `pinta_nyquist`) y **panel de pasos**
  (`_toggle_pasos`, 43 referencias a «paso»; la narrativa se formatea en la propia página).
- Llamadas al dominio verificadas en el código: `locus_steps` + `routh_of_tf` (Routh del lazo
  cerrado en la pestaña de compensación), `sample_locus`, `step_curve`, `bode_sweep`,
  `nyquist_curve` con narrativa regla a regla, `steady_state_error` (discretización),
  PID completo (Ziegler-Nichols de lazo y de reacción, filtro derivativo, anti-windup),
  `place_poles`/`ackermann_gain`/`observer_gain`/`lyapunov(_stability)`/`integral_action`,
  `kalman_decomposition`, identificación de 1.er/2.º orden y ARX, y discreto
  (`is_discrete_stable`, `matched_pole_zero`, `tustin`, `zoh`).
- `src/academic_core/ui/metrology.py`: `MetrologyDialog` (CI-12.3, con test UI propio).

### Evidencia ejecutada en esta pasada

- Batería UI: `test_circuits_ci12_control_ui.py`, `ci12_ola5_ui.py`, `ci12_disc_pid_ui.py`,
  `ci12_ui_render.py`, `ci12_ui_robustez.py`, `ci12_3_metrologia_ui.py` y
  `ci7_ola20_medidas_vistas.py` → **108 passed**.
- Dominio CI-12.4/metrología: `test_circuits_ci37_medida.py`, `test_circuits_ci12_3_metrologia.py`,
  `test_circuits_ci6_medidas.py` → 67 passed in 49.11s.

### Huecos concretos (no «la capa no existe»)

- **Jury sin UI:** `jury` tiene 0 referencias en `ui/control.py` (el criterio discreto se expone
  como `is_discrete_stable`, sin el detalle de Jury del dominio `stability.jury_of_poly`).
- **Constantes de error sin UI:** `error_constants` (Kp/Kv/Ka) no aparece en `ui/control.py`;
  sí se usa `steady_state_error` en la pestaña de discretización.
- **Carta de Nichols sin UI:** las 7 referencias a «nichols» en `ui/control.py` son
  Ziegler-Nichols (sintonía PID); la carta de Nichols del dominio (con sus 15 tests de dominio)
  no tiene vista.
- **CI-12.4 sin gate:** no existe `GATE-CIRCUITS-LAB-CI12-4*`. El contenido sí existe y está
  ejercitado: `circuits/medida.py` (12 `calc_*` registrados: ajuste lineal/linealizado, RTD, NTC,
  termopar UCF, ruido, interferencia, sonda, lazo 4–20 mA, aberrantes, veracidad/fidelidad,
  sensor-retardo), `circuits/sim_medidas.py`, `ui/medidas_import.py` y las vistas de medidas
  (tests `ci7_ola20_medidas_vistas`, incluidos en los 108 verdes de arriba). Falta el gate/auditoría
  formal de CI-12.4, no el contenido.

Conclusión acotada: la capa UI/pasos de CI-12.1 no está pendiente como bloque; quedan tres
huecos puntuales (Jury, constantes de error, carta de Nichols en UI) y el gate formal de CI-12.4.
La comprobación §21.3 (b) de control/medida sigue sin evidencia de examen real (la de CT de §8
es un caso de Bode de un final, no el barrido §21.3 b completo de la fase).


## 13. Pendientes de CI-13 punto a punto (2026-12-15)

Base: tabla §1 de `GATE-CIRCUITS-LAB-CI13-CIERRE.md` (6 puntos: 4 hechos, 1 en parte, 1 bloqueado),
re-auditada hoy contra el código. Tests de cierre ejecutados hoy, verdes:
`test_circuits_ci13_libro.py` + `ci13_cierre_enunciado.py` + `ci13_cierre_restricciones.py` +
`ci13_cierre_conceptos.py` + `ci13_cierre_pequena_senal.py` → **128 passed**.

| Punto | Estado hoy | Evidencia / hueco concreto |
|---|---|---|
| 1. Conjunto dorado de exámenes reales (§15.8) | **bloqueado (usuario)** | Sin implementar; semilla previa de 23 casos en `examenes.py`. Los PDF_source están fuera del repo (OneDrive del usuario) y no se transcriben sin ellos. Es el bloqueo que impide declarar CI-13 cerrada |
| 2. Asistente de enunciado (§15.7) | hecho en su alcance (solo texto) | `exercises/enunciado.py` (`analiza`/`construye`, determinista por regex, nunca pone la clave). **Hueco:** no lee tablas ni imágenes/PDF (0 hits de OCR/PDF en el módulo; límite declarado en su docstring, decisión D14) ni datos en prosa («el doble de R1») |
| 3a–3c. Restricciones, bloqueo de «resolver», cronómetro | hecho | `restricciones.py` + `ui/circuits.py`; tests de cierre verdes hoy |
| 3d. Destacar nudo en el lienzo (§15.4.3.4) | hecho (nodo) / **contraejemplo no cargado** | `restricciones.destacar` + `resalta_red` existen. El corrector sí genera el contraejemplo en texto (`exercises/circuito.py`: «contraejemplo en …, nodo …: se esperaba … y tu circuito da …», 4 sitios) y el panel §4.6 (`ui/hipotesis.py`) muestra el suyo para estados de diodo; pero cargar **el contraejemplo del corrector en el lienzo** está explícitamente fuera: docstring de `ui/circuits_ejercicios.py` («No hace: cargar el contraejemplo del corrector en el lienzo»). Hueco de implementación concreto y localizado |
| 4. Ejercicios → conceptos (§15.6) | hecho | `conceptos.py` (17 bloques); test con `MasteryService` real, verde hoy. Límite: un concepto por bloque |
| 5. ≥3 ejemplos de libro por bloque (§15.9) | hecho en 7 bloques, **incompleto** | `libro.py`: 21 ejemplos ×3 en CI-FE-DIV, CI-FE-PUENTE, CI-FE-RLC, CI-AN-CE, CI-AN-SK, CI-AF-LINEA, CI-EP-BUCK (test con oráculo `math` independiente, verde hoy). **Hueco:** los otros 10 bloques con plantilla no tienen ejemplos de libro |
| 6. `circuito` no lineal en alterna/pequeña señal | hecho | `_ss` con linealizador AC; test (32) verde hoy |

Resumen: CI-13 no está «sin hacer» en bloque; sus huecos reales son tres y pequeños —
(a) contraejemplo del corrector en el lienzo (implementación UI localizada, dominio ya lo produce),
(b) ejemplos de libro en 10 bloques con plantilla, (c) asistente de tablas/imágenes (límite D14) —
más el bloqueo del punto 1, que solo desbloquea el usuario aportando los PDF.


## 14. CI-14 (tutor) punto a punto (2026-12-15)

Inventario (`src/academic_core/domain/circuits/tutor/`): `explicable.py` (adaptadores
`desde_informe_dc/transitorio/fasorial/resultado`), `niveles.py` (5 niveles + bloque
«Demostración»), `cifras.py` (verificador de cifras/unidades/nombres contra la traza),
`honestidad.py` (sello, hipótesis visibles, límite de modelo, discrepancia),
`demostraciones.py` (12 oráculos `_o_*`: gm, divisor, RC, fc, Thevenin, no inversor, rπ,
buck, λ/4, Γ…), `faq.py`, `modos.py` (`SesionEstudio/SesionAsistida`, `pregunta/evalua`,
`pista` graduada, `que_pasaria_si`, `desafio_error`, `compara_metodos`, `propaga_productor`,
`cambia_convencion`), `cuaderno.py` (exporta md/html/latex/docx; PDF desde HTML en UI),
`esquema.py` (capas L5/L7 de sustitución), `enunciados.py` (variantes y revisión).
Proveedor LLM: `OllamaProvider` en `src/academic_core/infrastructure/llm.py:79`
(`127.0.0.1:11434`), apagado por defecto.

Evidencia ejecutada hoy: `pytest` sobre `tests/test_circuits_ci14_*.py` +
`test_circuits_ci16_llm.py` → **346 passed**. Ningún test hace una llamada LLM real
(sin hits de `11434`/`localhost`/`api/generate` en los tests): todo §16.5 está probado
con proveedores falsos y con el prompt real interceptado.

Estado de los 7 puntos de §5 del gate de CI-14 (re-auditado hoy; §7 ya los cerró en alcance):

| # | Punto | Estado |
|---|---|---|
| 1 | Familias sin adaptador | hecho en su alcance: 16 productores/8 familias × 5 niveles con verificador; un caso por productor, sin barrido de entradas |
| 2 | Sustituciones como capas | hecho (`esquema.py` L5/L7); solo reconoce 5 frases de solvers: otra redacción no se dibuja |
| 3 | PDF del cuaderno | hecho (desde HTML, probado leyendo el PDF con pypdf) |
| 4 | UI asistido/pista graduada | hecho (pestaña «Aplica tú el paso») |
| 5 | Reejecución al cambiar valor | hecho en el servicio (`propaga_productor`); la UI del tutor del esquema sigue siendo de DC lineal |
| 6 | Variantes de enunciado + LLM real | variantes hechas (`enunciados.py`). **LLM real: bloqueado** — sin ejecutar modelos reales; la instalación de Ollama quedó bloqueada por la política de permisos del entorno el 2026-11-28 y no se forzó. Defecto de formato JSON hallado sin modelo y corregido (§7 del gate CI-14) |
| 7 | Recalcular al cambiar convención | hecho para productores que declaran convención (`desde_fasorial`, dB); el que no declara, se rehúsa |

Huecos que quedan, concretos: (a) LLM real sin probar en ningún entorno disponible (bloqueo de
entorno, no de código: el proveedor existe, está apagado por defecto y su contrato JSON está
probado con falsos); (b) modo asistido y comparación de métodos solo en DC lineal (por
naturaleza de los métodos); (c) el punto 2 solo dibuja 5 redacciones de solver.


## 15. Auditoría fina: los 8 casos débiles/genérico/sin evidencia, resueltos (2026-12-15)

Test nuevo `tests/test_circuits_oraculos_fin_auditoria.py` (**6 passed**), con un oráculo
independiente declarado por caso (sin reutilizar el camino del motor bajo prueba):

| Ítem | Oráculo independiente del test | Resultado |
|---|---|---|
| CI-AC-21, CI-DEV-17, CI-PW-02 (mismo `calc_rectificador`) | Puente 12 V/50 Hz/10 mF/1 A: Vp=12√2, rizado=I/(2fC)=1 V, Vdc=Vp−rizado/2 (`math`) | motor = analítico a <1e-9 relativo |
| CI-AC-37 (`sintesis_inversa`) | H(s) conocida por construcción: k=100, polo en 10, cero en 1000, sin integradores (compara la forma completa, no solo k) | pasa exacto en Fraction |
| CI-CT-02 (`dominant_poles`) | Polos del lazo cerrado por fórmula cuadrática: s²+11s+10 → −1, −10; dominante −1 | pasa (valores, no solo conteos como antes) |
| CI-CT-03 (`steady_state_error`/`error_constants`) | L=K/(s(s+1)(s+2)) con K=2: Kv=K/2=1 → e_rampa=1/Kv=1, e_escalón=0 | pasa exacto |
| CI-CCE-09 (Thevenin) | Circuito nuevo con carga en el puerto (10 V, 1 k, 3 k‖6 k): Vth=20/3 V, Rth=2000/3 Ω por fracciones a mano, vía `resolver_dc(..., THEVENIN)` | pasa exacto con sello |
| CI-ME-02 (GUM) | Una entrada normal (u=2): uc=u exacta; U=k·u con k de la tabla t al 95% (ν=∞→1.959964, ν=10→2.228139) | pasa (<1e-4) |

Con esto, los 172 oráculos quedan: 164 con oráculo ya clasificado, 6 débiles y 1 genérico
ahora **resueltos con test de oráculo independiente**, y CI-ME-02 (el único SIN_EVIDENCIA)
resuelto con la tabla t. Ninguno de los ocho queda como estaba.


## 16. Gate formal de CI-12.4 creado (2026-12-15)

Creado `docs/gates/GATE-CIRCUITS-LAB-CI12-4.md` desde el contenido auditado en §12:
`medida.py` (12 calculadoras con ficha y segundo camino: aberrantes, veracidad, ajustes
lineal/linealizado, RTD, NTC, termopar UCF, sonda, ruido, interferencia, lazo 4–20 mA y
sensor-retardo), más el contenido afín ya ejercitado (`sim_medidas.py`, importación CSV en
vistas). Evidencia verde hoy: dominio de medida/metrología 67 passed, ola18 de medidas
43 passed y vistas dentro de la batería UI (108 passed en §12). El gate declara su alcance
exacto (§13.4.2–13.4.5 en `medida.py`; §13.4.6 queda fuera, en otros módulos) y la ausencia
de CI de GitHub. Con esto desaparece el hueco documental «CI-12.4 sin gate» del catálogo.


## 17. CI-13: contraejemplo del corrector cargado en el lienzo (§15.4.3.4) — implementado (2026-12-15)

Hueco que quedaba del punto 3d: el corrector producía el contraejemplo solo en texto y
`ui/circuits_ejercicios.py` declaraba no cargarlo en el lienzo. Implementado en vertical:

- **Dominio**: nueva `Contraejemplo` (tipo, entrada, nodo, esperado, dado) en `tipos.py` y campo
  en `Resultado`; el corrector de `circuito.py` la rellena en sus 4 sitios (puntos de prueba
  continua/alterna, continua no lineal, pequeña señal y transitorio), con los mismos valores
  que la nota textual (sin cambio de veredictos).
- **Corrector/servicio**: `PasoCorregido` la lleva y `correccion_a_dict` la expone por paso.
- **UI**: botón «Ver el contraejemplo en el lienzo» en el panel de ejercicios, habilitado solo
  tras un incorrecto con contraejemplo; carga la red del alumno en el laboratorio (con el
  estímulo Vin del contraejemplo en continua no lineal, vía nuevo parámetro `estimulo` de
  `abre_respuesta`) y abre con una sesión cuyo `destacar` es el nodo de salida —el mismo
  mecanismo que ya destacaba el nodo del ejercicio (`ui/circuits.py`, `resalta_red`).

Tests: `tests/test_circuits_ci13_contraejemplo_lienzo.py` (**3 passed**: dominio estructurado,
dict del servicio y panel completo con callback de apertura y nodo destacado) y regresión
CI-13 cercana (`ci13_circuito`, `ci13_ui`, `ci13_transitorio`, `ci13_cierre_pequena_senal`,
`ci13_nolineal_esquema`) → **138 passed**. Sin cambios en veredictos ni notas existentes.


## 18. CI-13: ejemplos de libro en los 10 bloques que faltaban — implementado (2026-12-15)

`libro.EJEMPLOS` pasa de 21 (7 bloques) a **51 ejemplos, 3 por bloque en los 17 bloques** de
`conceptos.BLOQUES`. Nuevos: AF-SMITH (Γ, ROE, Zin a λ/8), AN-OA (inversor, no inversor,
sumador), DE-BJT (IC=β·IB, divisor con VCE, IE=(β+1)·IB), DE-MOS (ID=gm·Vov/2, gm=2·ID/Vov,
ro=ΔV/ΔI), FE-BODE (fc RC, ganancia dB, módulo a 10·fc), FE-DIODO (Shockley, rd, recta de
carga), FE-RC (τ 4,7 kΩ·47 µF, carga a 2τ, descarga a τ), FE-ROUTH (Kmax, ω límite, margen),
FE-THEV (Vth, Rth, carga adaptada) y SM-GUM (tipo B rectangular/triangular, RSS+U).
Cada objetivo mantiene el doble camino de los 7 bloques originales: `formula` + `esperado`
literal validado por `carga` al 1 %, y el test recalcula las cifras con un oráculo `math`
independiente (`tests/test_circuits_ci13_libro.py`, recuento actualizado a 51/17):
**104 passed**. Dos notas de honestidad de esta franja: las unidades `A/V2`/`mS/V` y `rad/s`
no las acepta el registro de unidades del motor, así que los ejemplos MOS se formularon con
gm y ΔV/ΔI (mismas magnitudes físicas) y ω quedó adimensional; el contenido quedó commiteado
junto con la actualización de la nota §15.9 del catálogo.


## 19. CI-13: asistente de enunciado con tablas y PDF/OCR (2026-12-15)

El asistente (`exercises/enunciado.py`) ya no rehúsa las tablas: su límite declarado
«ni enunciados con tablas» desaparece del docstring y queda sustituido por:

- **Tablas markdown** (cabecera `| Magnitud | Valor | Unidad |`, columnas localizadas por
  nombre) y **líneas CSV** (`R1, 4.7 kohm`; `R1; 4.7; kohm`): los datos entran en el mismo
  `vistos` que el texto corrido, con la misma regla de conflictos (un nombre con dos valores
  distintos —también tabla contra texto— no se resuelve solo) y sin avisos espurios de
  «valor sin nombre» (los spans de la tabla se registran como leídos).
- **PDF con capa de texto** (`analiza_pdf`, pypdf como extra opcional «pdf» ya declarado en
  `pyproject.toml`): extrae el texto y analiza igual; un PDF escaneado sin capa de texto se
  rehúsa declarando que hace falta OCR, sin inventar texto.
- **Imagen con OCR solo si hay `tesseract`** en el PATH (`analiza_imagen`); si no está, se
  rehúsa con «OCR no disponible» (verificado hoy: tesseract no está instalado en este entorno).
  El OCR, cuando exista, produce un borrador que se confirma a mano como cualquier texto.
- Servicio: `analiza_pdf_enunciado` / `analiza_imagen_enunciado` con la misma forma de dict
  que `analiza_enunciado` y `EnunciadoInvalido → ValidationError`.

Tests: `tests/test_circuits_ci13_enunciado_tablas.py` (tabla 3 columnas con construcción y
corrección de punta a punta, tabla 2 columnas, CSV coma/punto y coma, conflicto tabla↔texto,
PDF con capa de texto construido a mano —incl. tabla dentro del PDF—, PDF escaneado declarado
y OCR ausente declarado) + regresión del asistente existente: **21 passed** en conjunto.

Límites que quedan (declarados): esquemas dibujados y datos solo en prosa siguen fuera;
el OCR depende de una herramienta externa no instalada aquí, así que la vía de imagen
queda implementada y rehusada con mensaje, no verificada de punta a punta.


## 20. CI-13 §15.7: fidelidad del asistente de tablas/PDF/OCR (2026-12-15)

Mejora de fidelidad sobre la implementación de §19 (mismo contrato `Borrador`, sin tocar
`construye` ni los veredictos). Nuevas capacidades, todas con test
(`tests/test_circuits_ci13_enunciado_tablas_fidelidad.py`):

- **Markdown**: pipes escapados (`\|`) en celdas, unidad también en la cabecera
  («Valor (kΩ)» se aplica a las filas sin unidad), sin duplicar la unidad cuando la celda
  ya la trae, varias tablas en un enunciado y columnas extra ignoradas con seguridad.
- **CSV con cabecera**: columnas localizadas por nombre en cualquier orden y campos
  entrecomillados (decimal coma con `;`); sin cabecera siguen las líneas `R1, 4.7 kohm`.
- **HTML**: tablas `<table>` parseadas con `html.parser` (misma lógica de columnas).
- **Columnas alineadas por espacios** (≥2 espacios), el formato típico del texto extraído
  de un PDF; notación científica (`1e-14 A`) y miles con espacio (`1 000 ohm`) se leen y
  se normalizan una sola vez.
- **Equivalencia física sin falso conflicto**: dos textos del mismo valor en distinta
  unidad («1 kohm» y «1000 ohm») ya no se declaran en conflicto; la clave de agrupación
  es el valor en unidades base + unidad base canónica.
- **Fila ilegible avisada**: una fila de tabla con símbolo y valor no legible genera aviso
  («no se pudo leer el valor de … en la tabla») en vez de descartarse en silencio.
- **OCR**: `analiza_imagen` prueba `spa+eng`, cae a `eng` y por último a la configuración
  por defecto de tesseract; el camino completo está probado con un tesseract falso
  (monkeypatch de `which`/`subprocess.run` con fallback de idioma asertado). En este
  entorno tesseract no está instalado, así que la vía real sigue rehusándose declarada.

Evidencia: fidelidad (7 tests nuevos) + tablas (§19) + regresión del asistente
(`ci13_cierre_enunciado`) → **28 passed**.


## 21. CI-13 §15.7: fidelidad ultra del asistente de enunciado (2026-12-15)

Endurecimiento quirúrgico sobre §19–§20, mismo contrato `Borrador`:

- **Notación científica completa**: `1e-14`, `1×10^-14`, `1×10⁻¹⁴` (superíndices Unicode) y
  `2.5×10^3` parsean a `1e-14`/`2.5e3` (antes la regex capturaba ×10^ pero `parse_quantity`
  lo rechazaba: el dato se perdía con aviso). Signo menos Unicode (−) y Ω (U+2126) se
  normalizan; miles con espacio (`1 000 ohm`) incluidos.
- **PDF**: ligaduras expandidas (ﬁ/ﬂ/ﬀ/ﬃ/ﬄ) y palabras partidas con guion de fin de línea
  recompuestas antes del análisis (la estructura de tablas no se toca).
- **Propiedades aleatorias exactas** (semilla fija): 60 tablas Markdown y 30 CSV con cabecera
  reordenada generados con valores `Fraction` conocidos — el borrador recupera cada cantidad
  con igualdad física exacta (`to_base`) y cada `fragmento` es subcadena verbatim del
  enunciado. La equivalencia física (1 kohm ≡ 1000 ohm) no genera falsos conflictos.
- **Hostilidad medida**: tabla de 200 filas → `EnunciadoInvalido` por tope de datos (sin
  cuelgue); HTML sin cerrar, pipes desbalanceados y basura binaria → borrador vacío, nunca
  excepción rara ni datos inventados; PDF basura → `EnunciadoInvalido`; salida OCR basura
  (tesseract falso) → sin datos, no listo.
- **OCR**: fallback `spa+eng → eng → defecto` ya probado en §20; aquí se añade el camino de
  salida basura sin invenciones.

Evidencia: `tests/test_circuits_ci13_enunciado_fidelidad_ultra.py` (6 tests nuevos) +
tablas/fidelidad/cierre del asistente → **34 passed**. Ruff limpio en los ficheros nuevos.


## 22. CI-13 §15.7: fidelidad quirúrgica del asistente (2026-12-15)

Sobre §19–§21, endurecimiento completo del asistente de enunciado (mismo contrato):

- **Formatos de tabla**: Markdown con pipes escapados, unidad en cabecera
  («Valor (kΩ)») aplicada solo si la celda no trae unidad, sin duplicarla si ya la trae,
  varias tablas; **transpuestas** (símbolos como columnas, una fila de valores); **HTML**
  con entidades; **CSV con cabecera en cualquier orden** (coma/punto y coma/tab, campos
  entrecomillados con `skipinitialspace` en el lector); líneas **citadas** sin cabecera;
  columnas alineadas por espacios/tabulares de PDF.
- **Números fieles**: notación científica completa (`1e-14`, `1×10^-14`, `1×10⁻¹⁴`),
  fracciones (`1/2 kohm` → 0.5), decimales sin entero inicial (`,5`), miles con espacio,
  miles anglosajones inequívocos (`1,000.5`, `1,000,000` — la coma decimal española de
  un solo grupo no se toca), signo menos Unicode, Ω (U+2126) y unidades con espacio
  interno («k ohm», «k Ω»).
- **Procedencia por dato**: nuevo campo `fuente` en `Dato` (texto/tabla/csv/columnas/
  tabla-html, prefijos `pdf-`/`ocr-` vía `_con_prefijo_fuente`), expuesto también en el
  dict del servicio. Cada `fragmento` sigue siendo la subcadena verbatim de la fuente.
- **Conflictos con equivalencia física**: la clave de agrupación es (valor en unidades
  base, unidad base canónica) — «1 kohm» y «1000 ohm» ya no son conflicto.
- **PDF**: además de ligaduras y guiones (§21), se recomponen números partidos entre
  líneas (`4.\n7`, `12\nV`). **OCR**: sufijo por formato real (PNG/JPEG/GIF/BMP/TIFF)
  y prefijo de fuente `ocr`.
- **Hostilidad medida**: tabla de 200 filas rechazada por tope sin cuelgue, HTML anidado
  sin cerrar y garbage binario producen borrador vacío o rechazo declarado, nunca
  excepción rara ni datos inventados; fila de tabla ilegible genera aviso explícito.
- **Propiedades**: 60 tablas Markdown + 30 CSV + 25 HTML/columnas aleatorias con valores
  conocidos recobrados con igualdad física exacta y fragmento verbatim.

Evidencia: `tests/test_circuits_ci13_enunciado_fidelidad_ultra2.py` (9 tests nuevos con
los barridos aleatorios) + fidelidad/tablas/ultra/cierre → **43 passed**. Ruff limpio en
los ficheros nuevos (los I001 del servicio preexistentes quedan igual que en el padre).


## 23. CI-13 §15.7: fidelidad quirúrgica total del asistente (2026-12-15)

Sobre §19–§22, el asistente queda con esta cobertura verificada (166 tests en la familia
del asistente: cierre + tablas + fidelidad + ultra + ultra2):

- **Formatos de tabla** (matriz parametrizada 12 formatos × 5 unidades × 2 estilos
  decimales = 120 casos, cada uno con igualdad física exacta y `fuente` esperada):
  Markdown 3 cols, 2 cols con unidad en cabecera, sin separador, sin pipes exteriores,
  **transpuesta**; CSV coma/punto y coma/tab con cabecera en cualquier orden y campos
  citados sin cabecera; HTML con entidades; **LaTeX** (`tabular` con y sin cabecera);
  **JSON** (array de objetos); columnas por espacios.
- **Números**: fracciones (`1/2 kohm`), decimales sin entero inicial, compactas RKM
  (`4k7 ohm`, `470R`, `4u7F` —con unidad explícita o sufijo R; la compacta pelada se
  avisa, no se inventa su unidad), miles con espacio, miles anglosajones inequívocos
  (`1,000.5`/`1,000,000`) sin tocar la coma decimal española de un grupo, notación
  científica completa (`1e-14`, `1×10^-14`, `1×10⁻¹⁴`, `2.5×10^3`), signo menos Unicode,
  Ω (U+2126) y unidades con espacio interno («k ohm», «k Ω»).
- **Procedencia**: `Dato.fuente` (texto/tabla/csv/columnas/tabla-html/tabla-latex/json,
  prefijos `pdf-`/`ocr-`) también en el dict del servicio; fragmentos verbatim asertados.
- **Avisos sin invención**: tolerancia (`±5%`) y rangos («entre 1 kohm y 2 kohm») se
  declaran en avisos sin incorporarse al valor; fila ilegible avisada.
- **PDF**: ligaduras, guiones de fin de línea y números partidos (`4.\n7`, `12\nV`)
  recompuestos; form-feeds tratados; escaneado sin capa de texto rehusado declarado.
- **OCR**: sufijo por formato real (PNG/JPEG/GIF/BMP/TIFF) asertado por captura del
  comando; fallback de idiomas ya cubierto en §20; salida basura sin invenciones.
- **Hostilidad medida**: pipes/HTML/JSON/LaTeX rotos y basura binaria producen borrador
  o rechazo declarado, nunca cuelgue ni excepción rara (parametrizado).


## 24. CI-13 §15.7: UI del asistente y cierre de límites (2026-12-15)

Lo que pedía la revisión («1, 3 y actualiza todos los docs») sobre la lista de huecos:

- **UI del asistente (antes inexistente)**: el panel de ejercicios gana la fila
  «Analizar enunciado pegado… / Analizar PDF… / Analizar imagen (OCR)… /
  Crear ejercicio desde el borrador». Los dos primeros abren diálogo, llaman al servicio
  y muestran el borrador (datos con su `fuente`, peticiones, conflictos y avisos);
  «Crear» pide fórmula o esperado por objetivo y carga el ejercicio resultante en el
  panel (construido solo vía `desde_enunciado`, que valida con `carga`). El dict del
  servicio expone además el `texto` original para ese flujo.
- **Límites del asistente reducidos**: HTML con `colspan` y tablas anidadas (pila de
  niveles); compactas peladas resueltas por el símbolo (`R1 = 4k7` → 4.7 kohm por la
  unidad del nombre; sin símbolo resoluble, aviso); relativos en prosa
  («R2 es el doble de R1», «la mitad de R1») derivados del dato ya leído, con aviso si
  la referencia falta o está en conflicto; transpuesta multinivel con conflictos.
  Siguen fuera, declarados: esquemas dibujados y datos en prosa sin referencia.
- **Docs sincronizados**: la fila CI-13 de §21.2.2 ya no lista como pendientes el
  contraejemplo, el libro ni el asistente (hechos en §17–§23); las dos menciones de
  CI-12.4 («sin gate propio») apuntan al gate creado en §16.

Tests: `tests/test_circuits_ci13_asistente_ui.py` (dominio nuevo + panel completo con
diálogos parcheados: analizar texto, crear y corregir en verde; analizar PDF con tabla;
imagen sin OCR declarada en la UI) junto a toda la familia del asistente y la UI de
CI-13 → **189 passed**.


## 25. CI-8 cerrada: sello asertado en 59 de las 61 fichas que faltaban (2 excepciones mpmath) + cierres documentales (2026-12-15)

- **61 fichas LLAMADA_SIN_SELLO resueltas**: insertado `assert <resultado>.sello.ok` tras la
  llamada en el test existente de cada ficha (AST, asignación simple; 17 ficheros, 61 sitios).
  Verificado: los 17 ficheros afectados + teoremas → verdes salvo los casos de abajo.
- **Excepciones honestas (2)**: `CI-CALC-diodo-ajuste` y `CI-CALC-jfet-diseno` (en
  `test_circuits_discrepancias_oficiales_auditoria.py`) desempaquetan el escalar con el helper
  `_motor`, así que no hay `Resultado` sobre el que asertar el sello; su evidencia sigue siendo
  el oráculo mpmath ya presente en esos tests. La aserción automática se retiró de ahí.
- **`CI-CALC-vfb`** corregida a mano (se conserva el `Resultado` completo y se aserta su sello).
- **Ficha `CI-CALC-teoremas`**: alias `calc_teoremas = teoremas_aplicables` en `teoremas.py`
  (mapeo por nombre del registro, como en el resolutor); su test existente pasa.
- **Fallo ajeno preexistente**: `test_el_transformador_multiseccion_baja_de_50_ms` da
  74 ms > 50 ms en esta máquina (la calculadora no se ha tocado; gate de timing de la clase
  ya clasificada en §16 — pasa sin competencia en la máquina de referencia).
- **Docs sincronizados en el mismo commit**: fila CI-8 («50 calculadoras» → cerrada con
  desviaciones, 224 fichas), fila CI-12 (fuera el «sigue pendiente» falso de la capa UI),
  CI-14 y CI-15 declaradas cerradas con desviaciones en catálogo y en sus gates
  (verificación solo local; CI de GitHub no ejecutada por instrucción expresa).


## 26. Cierres rápidos (2026-12-16)

- **CI-CALC-diodo-ajuste y CI-CALC-jfet-diseno**: las dos excepciones de §25 quedan con
  aserción de sello (se conserva el `Resultado` completo antes de desempaquetar con `_motor`).
  Con ello, las 61 fichas LLAMADA_SIN_SELLO de §11 quedan todas con sello asertado en test.
- **`CI-CALC-teoremas`**: verificado que su test ya aserta `sello.veredicto == VERIFICADO`
  (`test_circuits_ci27_teoremas.py`); con el alias `calc_teoremas` de §25, la ficha queda
  cerrada sin más trabajo.
- **Catálogo**: la cabecera de la fila CI-6 ya no abre con la auditoría de 2026-11-12
  («no cerrada») sino con el veredicto vigente de cierre con desviaciones.


## 27. CI-10/CI-11: limitaciones implementadas y gates formales (2026-12-16)

- **PW**: ESR como parámetro en `calc_dcdc` (ripio serie por topología), frontera
  CCM/DCM de Ćuk/SEPIC explícita (L1+L2, con hueco DCM declarado en vez de M de CCM
  silenciosa), nuevo `calc_balance_flujo` (PW-12, simulación ciclo a ciclo) y batería
  con perfil variable verificada por conservación de carga. Tests:
  `tests/test_circuits_ci11_limitaciones.py` (8) + regresión de convertidores/magnéticos.
  Bug cazado y corregido en la misma pasada: `Mref=None` en DCM de cuarto orden.
- **Gates formales** `GATE-CIRCUITS-LAB-CI10.md` y `CI11.md` generados desde la matriz
  (24 y 26 ítems con su límite declarado), con veredicto **cerrada con desviaciones**
  (solo local, sin CI de GitHub por instrucción) y las desviaciones restantes escritas
  sin maquillar (dispersión RF, DCM/parásitos de Ćuk/SEPIC, compensación PW-14,
  saturación suave). La fila CI-10 del catálogo se corrigió además en un dato falso:
  el Touchstone **sí** está en Circuits desde CI-15.
- Pendiente de merge de esta rama a `main` (21+ commits, 399 detrás): los gates y las
  filas actualizadas solo valen tras integrarlos.


## 28. Cierre de viñetas SIN_ENLACE y ampliaciones funcionales CI-9 / CI-10 / CI-11 / CI-12 / CI-14 (2026-12-17)

Trabajo ejecutado en `circuits/evidencia-ausente` con aritmética `Decimal`/`Fraction` (sin `float`),
traza de pasos y segundo camino independiente en cada calculadora nueva:

- **C-09 «límites» (`SIN_ENLACE` → `ENLAZADO`)**: nuevo módulo
  `domain/circuits/circuits/limites_dispositivos.py` (`calc_limites_soa`, ficha `CI-CALC-limites-soa`):
  SOA en continua estacionaria (ruptura / avalancha `BV_CEO = BV_CBO / β^(1/n)`, corriente máxima,
  derrateo térmico `P_max(T_a) = (T_j,max − T_a)/θ_ja`, puerta MOSFET y segunda ruptura opcional en BJT).
  Límite declarado: sin SOA pulsado.
- **C-13 «trazabilidad metrológica» (`SIN_ENLACE` → `ENLAZADO`) y «calibración» (`PARCIAL` → `ENLAZADO`)**:
  nuevo módulo `domain/circuits/circuits/trazabilidad_metrologica.py`:
  - `calc_calibracion_patron` (`CI-CALC-calibracion-patron`): calibración con patrón certificado e
    incertidumbre propia (tipo A + tipo B de patrón, resolución y deriva; Welch–Satterthwaite, `k` al 95 %,
    `E_n` y conformidad EMP).
  - `calc_trazabilidad_metrologica` (`CI-CALC-trazabilidad-metrologica`): cadena completa
    `instrumento → calibración (eslabones certificados hasta SI) → dato → incertidumbre → informe`,
    con vigencia de certificados, presupuesto al 100 % y TUR.
- **CI-12.1 UI (`ui/control.py`)**: cerrados los 3 huecos puntuales de §12:
  - criterio de **Jury** (`jury_of_poly`: condiciones y tabla completa en la pestaña Discretización);
  - **constantes de error continuas** (`error_constants`: tipo de sistema, `K_p`, `K_v`, `K_a` en el resumen);
  - **Carta de Nichols** (`nichols` + pintor `pinta_nichols` con contornos M/N y punto crítico `−180°, 0 dB`,
    en su propia pestaña).
- **C-01 «reciprocidad» (`PARCIAL` → `ENLAZADO`) y C-04 «convenciones RMS/pico» (`PARCIAL` → `ENLAZADO`)**:
  - `reciprocidad.py` (`calc_reciprocidad`, `CI-CALC-reciprocidad`): teorema de reciprocidad con pasos
    en redes lineales DC (`corriente_tension` y `tension_corriente`) y refutación en redes con fuentes dependientes.
  - `convenciones_ac.py` (`calc_convencion_rms_pico`, `CI-CALC-convencion-rms-pico`): conversión explícita
    RMS/pico/pp/medio/dBV/dBu/dBm (senoidal, cuadrada, triangular, pulsos) y fase fasorial (`cos↔sin`, `e^{+jωt}↔e^{−jωt}`).
- **CI-9 ampliaciones**:
  - `pll_sintesis.py` (`calc_pll_sintesis`, `CI-CALC-pll-sintesis`): divisores R/N, mezclador, filtro PI o
    atraso-adelanto (análisis y síntesis de `R_1, R_2`), error de fase estacionario y estimación de tiempo de captura.
  - `convertidores_datos.py` (`calc_diseno_adc_dac`, `CI-CALC-diseno-adc-dac`): diseño inverso
    (bits mínimos desde resolución o SQNR, `V_ref` desde `N` y LSB, y reloj mínimo SAR).
  - `sc_no_ideal.py` (`calc_sc_no_ideal`, `CI-CALC-sc-no-ideal`): establecimiento por `R_on` y ruido `kT/C`.
  - `tramos_bjt.py`: soporte de resistencia de salida por efecto Early (`ro`) en `ModeloBJTTramos` y soporte de
    **JFET** (`J`) junto a diodos/BJT a tramos vía OP no lineal.
  - Verificado que `calc_umbral_mos` ya admite `V_SB < 0` dentro del régimen de vaciamiento (`2φ_F + V_SB > 0`).
- **CI-10 RF (`rf_dispersion.py`) y CI-11 Potencia (`potencia_avanzada.py`)**:
  - `calc_microstrip_dispersion` (Getsinger) y `calc_guia_dispersion` (`TE_10`: `v_p`, `v_g`, `λ_g` y pérdidas
    de pared `α_c`).
  - `calc_cuk_sepic_real` (CCM con parásitos `R_L1, R_L2, R_on, V_F` y DCM cerrado `M = D/√K_e`),
    `calc_compensador_dcdc` (tipo II/III por factor K + rampa de estabilización CMC, PW-14),
    `calc_saturacion_suave` (Fröhlich–Kennelly `B(H)`, `μ_diff`, `L(I)`, PW-15) y
    `calc_aislado_no_ideal` (dispersión `L_lk` y enclavamiento RCD, PW-11).
- **CI-14 Tutor**:
  - `tutor/esquema.py`: capas L5/L7 ampliadas a régimen DC (`C` abierto, `L` corto), pasivado, estados a tramos
    de diodos/BJT (`ON`/`OFF`/`CORTE`/`ACTIVA`/`SATURACION`) e impedancias de Laplace (`1/(s·C)`, `s·L`).
  - `tutor/modos.py`: `SesionAsistida.desde_explicable` permite el modo asistido paso a paso sobre cualquier
    `Explicable` (no solo DC lineal).
- **Límites que siguen abiertos (declarados, no simulados)**:
  - Propiedad canónica transversal de Friis/ruido frente a SignalsLab y AerospaceLab (requiere cambio entre labs).
  - REBT Tabla 1 de ITC-BT-19 (imagen en el BOE) e ITC-BT-06 (no inventadas).
  - FDTD de rebotes RF con τ < T/5, oscilador RF estacionario no lineal completo, `serie_global` óptimo global
    garantizado, OTA sin guarda numérica de 4096 puntos, op-amp real en todos los casos, discrepancias oficiales
    de fuentes externas (p. ej. `EHU-DIO-13`), unicidad general de Newton en `inverso_tramos`, y los bloqueos de
    usuario/entorno (conjunto dorado CI-13, A16/G3 de CI-16, CI de GitHub, LLM real, tesseract).
- **Inventarios regenerados**: `CIRCUITS_INVENTARIO_FAMILIAS.md` pasa a **0 `SIN_ENLACE`** (antes 2) y
  `CIRCUITS_INVENTARIO_CONTRATO.md` actualizado.


## 29. Levantamiento de límites algorítmicos y paso a paso resuelto (2026-12-17)

Sobre §28, se levantan los límites algorítmicos declarados en RF, filtros, SOA y problemas inversos,
manteniendo aritmética exacta (`Fraction`/`Decimal`), segundo camino independiente y `Traza` paso a paso:

- **RF rebotes (`rf_lineas.calc_rebotes`, CI-RF-07)**: sustituido el rechazo `FUERA DE RANGO` para
  `τ < T/5` o `t ≥ 3T` por el **método exacto de características (Bergeron)** con frontera reactiva
  trapezoidal A-estable (`_bergeron_reactiva`): sin dispersión espacial, válido para cualquier `τ > 0`
  y múltiples rebotes (`VL_multi_rebote`), contrastado contra la forma cerrada en `T < t < 3T` y por
  convergencia `dt/2` en `t ≥ 3T`.
- **Oscilador RF estacionario no lineal (`rf_sistemas.calc_oscilador_rf`, CI-RF-21)**: añadida la
  resolución del estado estacionario no lineal por saturación cúbica de resistencia negativa (Kurokawa,
  `R_neg(I) = −R_0(1 − αI²)`, `I_ss`, `P_out`, margen de arranque y alimentación directa a Leeson).
- **Certificado algebraico exacto de extremos de filtros y óptimo global en series E
  (`filtros_certificado.py`, CI-9 / C-08)**:
  - `calc_maximo_algebraico_filtro` (`CI-CALC-maximo-algebraico-filtro`): sucesión de Sturm exacta en
    `Fraction` sobre `A'(x)B(x) − A(x)B'(x) = 0` para certificar el máximo global de `|H(jω)|` y de
    `ω·|H(jω)|` (slew rate) sin depender de una guarda muestreada de 4096 puntos.
  - `calc_serie_e_optimo_global` (`CI-CALC-serie-e-optimo-global`): búsqueda exhaustiva certificada
    del óptimo global discreto `(R, C)` en series E6/E12/E24 sobre rango acotado.
- **SOA pulsado (`limites_dispositivos.calc_limites_soa`, C-09)**: añadido derrateo térmico transitorio
  `Z_θ(t_p, D) = θ_ja·(D + (1 − D)(1 − e^{−t_p/τ_th}))` y potencia máxima pulsada con pasos y segundo camino.
- **Certificado de unicidad local por Jacobiano (`inverso_tramos.identifica_parametros`)**: cálculo
  exacto en `Fraction` de `det(J)` en la solución convergida (`unicidad_local`, `det_jacobiano`, paso
  `VERIFY` en la traza; `unicidad_probada` sigue reservado para unicidad global, sin inflar afirmaciones).
- **Verificación del fallo histórico de Pierce**: `test_circuits_ci9_ola37_osciladores_reales.py::test_pierce_crece_a_la_tasa_del_polo`
  ejecutado hoy en `circuits/evidencia-ausente` → **1 passed**.


## 30. Tesseract real, conjunto dorado de exámenes CI-13 (§15.8), A16 y G3 en CI-16 (2026-12-17)

- **Tesseract real (CI-13 §15.7)**:
  - `domain/circuits/exercises/enunciado.py`: añadido `_busca_tesseract()` con resolución de ruta estándar
    en Windows (`C:\Program Files\Tesseract-OCR\tesseract.exe`) cuando `tesseract` no está en `PATH`
    (respetando los `monkeypatch` de `shutil.which` en pruebas).
  - `tests/test_circuits_ci13_ocr_real.py`: 2 pruebas de extremo a extremo contra **Tesseract 5.4.0**
    real (`R1/R2/Vs` y `R1/C1/f`), pasando junto con `test_circuits_ci13_enunciado_tablas.py` y
    `test_circuits_ci13_asistente_ui.py` (**15 passed**).
- **Conjunto dorado de exámenes reales (CI-13 §15.8 y Anexo E)**:
  - Creados fixtures JSON transcritos (sin PDF incrustado ni datos personales, D9 / §19.1) en
    `tests/fixtures/circuits_exams/`:
    - `sm/final_2023_2024.json` (UPC SM 230920 Final 2024-01-16, Problema 1a–e: Chauvenet `Dmax=3`,
      autocorrelación, `u_A=97,6 µV`, `u_B=94,6 µV`, `u_c=136 µV`, `V=3,31350 ± 0,00014 V`).
    - `sm/final_2024_2025.json` (UPC SM 230920 Final 2025-01-14, Ejercicio 4: lazo 4–20 mA → `20,625 kPa`).
    - `de/entrega1_semiconductores.json` (UPC DE Entrega 1, Problemas 1, 3 y 4: red fcc `a=5,2 Å`,
      `n(300 K)=2e15 cm⁻³`, `n_i(650 K)` y `n(650 K)` con tolerancia documentada por `k_B` redondeada).
    - `errata.json` (Anexo E: E-01 pico/RMS, E-02 10/20 dB en tensión, E-04 signo de fase `e^{+jωt}↔e^{−jωt}`).
  - Corredor `tests/test_circuits_ci13_dorado_examenes.py` marcado con `# datos: local-only (§19.1, D17)`
    (**9 passed**; 6 casos oficiales + 3 erratas Anexo E, todos verificados a través del motor real con sello).
- **CI-16 A16 (lector de pantalla) y G3 (certificación §20.3)**:
  - `tests/test_circuits_ci16_a16_uia_windows.py`: verificación automatizada de `QAccessibleInterface`
    en `ControlPage` (Carta de Nichols, Jury y constantes de error) y `EjerciciosPanel` (CI-13) (**2 passed**).
  - `docs/gates/GATE-CIRCUITS-LAB-CI16-A16-G3.md`: protocolo manual de 7 puntos para Narrador/NVDA
    (A16 queda **pendiente de firma manual**) y tabla completa de los 15 criterios globales de G3 (§20.3):
    11 cumplidos en local/decisión, 3 parciales (criterio 6 exámenes manuscritos/otras asignaturas,
    criterio 11 firma manual A16, criterio 13 hallazgos preexistentes en `test_circuits_ci16_distribucion.py`)
    y 1 pendiente (criterio 15: CI de GitHub).


## 31. Cierre de flecos D9, Anexo E completo, enumeración FET, EKV de vaciamiento y BJT alta frecuencia (2026-12-17)

- **D9 / distribución (`test_circuits_ci16_distribucion.py` → 9/9 passed)**:
  - Añadida la cabecera `# datos: local-only (§19.1, D17)` a los 4 ficheros de examen previos que
    faltaban (`test_circuits_ci10_examen_ucsb_ece218a_2014.py`, `test_circuits_ci11_examen_mit622_2023.py`,
    `test_circuits_ci12_examen_psu_ece317.py`, `test_circuits_ci12_examen_sevilla_gum.py`).
  - Excluida la carpeta local gitignored `guias_upc/` de la comprobación de PDFs y actualizada
    `test_la_rueda_solo_empaqueta_src` para permitir `package-data` sin `.pdf` ni `tests/`.
- **Conjunto dorado CI-13 (§15.8) y Anexo E completos (`test_circuits_ci13_dorado_examenes.py` → 13/13)**:
  - Añadido `tests/fixtures/circuits_exams/cce/bjt_pequena_senal_0203_0405.json` (UPC CCE 02/03 P y 04/05 P).
  - Completadas las **5 clases de errata del Anexo E** (`E-01`..`E-05`, incluyendo `E-03` superposición
    con VCVS en MNA y `E-05` factor $2\pi$ en resonancia RLC).
- **Cierre de 3 de las 4 viñetas `PARCIAL` de C-09 (`CIRCUITS_INVENTARIO_FAMILIAS.md` → 0 `SIN_ENLACE`, 1 `PARCIAL` solo REBT)**:
  - **MOSFET / JFET (`tramos_fet.py`)**: nuevas calculadoras `calc_regiones_fet` (`CI-CALC-regiones-fet`)
    con enumeración exhaustiva de `CORTE`, `SATURACION` y `TRIODO` (enriquecimiento, vaciamiento $V_{th}\le 0$
    y JFET N/P) y `calc_caracteristica_fet` (`CI-CALC-caracteristica-fet`) con puntos exactos de transición.
  - **EKV de vaciamiento (`mna/mosfet.py`)**: `_extract_ekv` acepta ahora cualquier `Vto` finito ($V_{T0}\le 0$).
  - **BJT híbrido-π y modelo T (`etapas.calc_bjt_modelos`)**: ampliado con `rb`, `rc`, `cpi`, `cmu` opcionales
    (`Rin_base = r_b + r_π`, `f_T = g_m / (2π(C_π + C_μ))`, `f_β = f_T / β`, verificado en el 2.º camino).
  - **Buscador `CALC` / UI**: los 11 módulos nuevos de §28–§31 quedan importados desde
    `domain/circuits/circuits/__init__.py` para que `calculadoras.busca(...)` los exponga todos en la UI.
  - **REBT (`cables`)** permanece honestamente `PARCIAL`: la Tabla 1 de ITC-BT-19 es una imagen en el BOE y
    no se transcribe a ojo ni se inventa (política de `rebt.py`).


## 32. Retirada de accesibilidad, paso a paso rico en LaTeX/KaTeX y optimización del motor (2026-12-17)

Por decisión explícita del usuario (2026-12-17):
- **Accesibilidad retirada de los specs de Circuitos**: `CIRCUITS_LAB.md` (§17.7, §20.1, §20.3.11),
  `CIRCUITS_CI16_MATRIX.md` (sección A / A16) y `GATE-CIRCUITS-LAB-CI16-A16-G3.md` marcan accesibilidad
  como `n/a (retirado por decisión del usuario)`. G3 queda en 12 cumplidos (local/decisión), 1 `n/a`,
  1 parcial (criterio 6: exámenes manuscritos/otras asignaturas en JSON) y 1 pendiente (criterio 15: CI de GitHub).
- **Paso a paso en LaTeX / KaTeX (`domain/circuits/circuits/latex_pasos.py`)**:
  - Conversor determinista (sin `float`) de expresiones, `Fraction`/`Decimal`, subíndices, griegas,
    operadores (`∥`, `∠`, `√`), notación científica y unidades a LaTeX listo para KaTeX.
  - Integrado en `pasos_comunes.py` (`_paso_fases` y `desde_paso_contrato` → `Step(latex=...)` para
    `ui/latex_view.py::LatexStepsView`), y como métodos `.a_markdown_latex()` / `.a_latex()` en
    `contrato.Traza`, `contrato.Resultado`, `pasos.Paso` y `pasos.Traza` (sin alterar digests).
- **Optimización del motor (exactitud preservada bit a bit / < 10⁻⁴⁸)**:
  - `mna/linear.py::solve_exact`: eliminación dispersa con limpieza de denominadores en `int` exacto
    (1 `gcd` por fila eliminada en vez de 2 por entrada no nula, con reducción periódica de contenido).
    Medido en rejilla 10×20 (F1, 200 nodos): **418,6 ms → 90,4 ms (4,63× más rápido)**, idéntico bit a bit
    a `solve_exact_denso`.
  - `math/trig.py::decimal_sin` / `decimal_cos`: reducción de cuadrante exacta a `[−π/4, π/4]` con
    denominadores precalculados y vía rápida `|x| ≤ π/4`. Medido en 500×(`sin+cos`) a 50 cifras:
    **128,1 ms → 52,9 ms (2,42× más rápido)**, error `< 10⁻⁴⁸` frente a `mpmath` a 70 cifras.
  - `math/trig.py::_arctan_series`: doble reducción de ángulo medio (`|t| > 0,25` → `|u| ≤ 0,20`) con
    denominadores precalculados. Medido en 500×`atan2` a 50 cifras: **93,0 ms → 67,2 ms (1,38× más rápido)**.
  - `math/linsolve/high_precision.py::_hp_solve_full` y `math/decimal_complex.py`: eliminación dispersa
    sobre entradas no nulas de la fila pivote (conservando la columna RHS idéntica bit a bit a `_replay`)
    y contexto reutilizado `_WORK_CTX` en `DecimalComplex`. Medido en matriz dispersa 80×80:
    **2 648,6 ms → 324,2 ms (8,17× más rápido)**, manteniendo `test_circuits_ci16_factorizacion.py`
    idéntico bit a bit.
  - `latex_pasos.py` ampliado con fracciones algebraicas inteligentes (`I_C/V_T → \frac{I_C}{V_T}`),
    alineación `aligned` para ecuaciones múltiples separadas por `;`, cajas `\boxed{...}` de resultado
    final y métodos `InformeDC.a_markdown_latex()` / `InformeDC.a_latex()`.


## 33. Cuatro rondas adicionales de optimización del motor y paso a paso LaTeX/KaTeX (2026-12-17)

- **Motor (exactitud bit a bit / `< 10⁻⁴⁸` preservada)**:
  - `math/linsolve/high_precision.py`: vía rápida real pura en `Decimal` dentro de `_hp_solve_full`
    (sin envolver `DecimalComplex` cuando `im == 0`), `_residual` saltando ceros exactos y clave de
    caché O(1) por identidad de tupla inmutable `A` para transitorios de paso fijo. Medido en matriz
    dispersa 80×80: **2 648,6 ms → 133,3 ms (19,87× más rápido)**, bit a bit idéntico en
    `test_circuits_ci16_factorizacion.py` (124/124).
  - `math/trig.py::decimal_sincos` + `decimal_complex.py::complex_from_polar`: reducción de cuadrante
    única compartida para `(sin, cos)` (500× `complex_from_polar` en **45,9 ms**).
  - `units.py::parse_unit`: `@lru_cache(maxsize=512)` + `_BASE_UNITS_SORTED`. Medido en 30 000
    `parse_quantity`: **280,2 ms → 102,6 ms (2,73× más rápido)**.
- **Paso a paso LaTeX / KaTeX**:
  - `latex_pasos.py`: añadidos `complejo_a_latex` (rectangular y polar), `polinomio_a_latex`,
    `funcion_transferencia_a_latex` y `matriz_sistema_a_latex` (`bmatrix`).
  - `salidas.py::informe_practica(..., traza=...)`: sección nativa «Desarrollo paso a paso» con
    nodos `A.equation(..., format="latex", display=True)` en MD/HTML/LaTeX.
  - `tutor/niveles.py::explica_latex`: explicación determinista en Markdown + LaTeX para los 5
    niveles pedagógicos, verificada extremo a extremo con `ui/latex_view.py::pasos_html` (`data-tex=`).


## 34. Segunda tanda de 4 rondas sobre todo el motor (scaling, transitorio, AC, LaTeX AC/transitorio) (2026-12-17)

- **Ronda 1 (`scaling.py` + `high_precision.py`)**: `_mk` y salto de ceros exactos en `equilibrate`,
  `unscale`, `_row_scales`/`_col_scales` y construcción diferida de `aug` en modo real de `_hp_solve_full`.
  Medido en matriz dispersa 80×80: **2 648,6 ms → 114,4 ms (23,15× sobre el original)**, bit a bit idéntico.
- **Ronda 2 (`high_precision.py::_replay` + `linsolve/problem.py`)**: vía rápida real pura en `_replay`
  y coerción rápida sin `__post_init__` en `_coerce_decimal`. Medido en `solve_transient` (500 pasos RC):
  **458,1 ms → 183,7 ms (2,49× más rápido)**.
- **Ronda 3 (`scaling.py` `squared_modulus` sin `sqrt` por entrada)**: comparación por módulo al cuadrado
  en `_row_scales` y `_col_scales` con una sola `sqrt` por fila/columna. Medido en 200× `solve_ac` (RLC):
  **573,9 ms → 281,5 ms (2,04× más rápido)**.
- **Ronda 4 (`latex_pasos.py`)**: añadidos `fasorial_a_markdown_latex` (rectangular + polar + `\boxed`)
  y `transitorio_a_markdown_latex` ($v(0), v_{\max}, v(t_{\text{fin}})$ + `\boxed`).


## 35. Cuatro pasadas completas sobre el benchmark integral del motor (2026-12-17)

Sobre un banco integral de 9 cargas (`linear_dc_10x20`, `hp_complex_30x30`, `nonlinear_12diodes`,
`transient_500_rc`, `ac_200_rlc`, `steps_dc_8node_latex`, `rf_multiseccion_N3`, `calcs_fet_bjt_pw`,
`trig_500_all`), cuatro pasadas iterativas de perfilado y optimización bajaron el total de **839,6 ms**
(Pasada 0) a **716,8 ms** (Pasada 4):

- **Pasada 1 (`high_precision.py`)**: rama compleja desenrollada en `(aug_re, aug_im)` sin objetos
  `DecimalComplex` temporales + `_backward_error` con `squared_modulus` (1 `sqrt` por norma):
  `hp_complex_30x30` **42,9 → 25,4 ms** (`1,69×`), `ac_200_rlc` **265,7 → 230,5 ms**.
- **Pasada 2 (`_complejos.py` + `rf_lineas.py`)**: `_mkz` y vía rápida escalar en `Z`, `Z.exp` con
  `decimal_sincos` y `_zin_secciones` en `Decimal` puro sin objetos `Z` intermedios:
  `rf_multiseccion_N3` **85,7 → 59,6 ms** (`1,44×`).
- **Pasada 3 (`linsolve/solver.py` + `mna/transient.py` + `mna/nonlinear.py`)**: parámetro
  `compute_digest=False` para pasos internos de transitorio y Newton (los digests públicos no cambian):
  `transient_500_rc` **172,4 → 137,7 ms** (`3,39×` sobre los 458,1 ms originales), `nonlinear_12diodes`
  **92,7 → 82,4 ms**.
- **Pasada 4 (`math/trig.py` + `ac/solver.py`)**: contextos de guarda reutilizados `_GUARD_CTX` /
  `_WORK_CTX_TRIG` y paso sin copia en `ac/solver.py`: total integral **839,6 → 716,8 ms**.


## 36. Fidelidad editorial LaTeX/paso a paso y 10 iteraciones de optimización en MathLab (2026-12-17)

- **Fidelidad editorial del motor paso a paso y LaTeX (`domain/circuits/circuits/latex_pasos.py`)**:
  - Funciones matemáticas estándar (`\sin, \cos, \tan, \arctan, \ln, \log_{10}, \exp, \operatorname{Re}, \operatorname{Im}, \left|\cdot\right|`) y nombres griegos ASCII aislados (`omega → \omega`, `phi → \phi`, `tau → \tau`, …).
  - Fracciones balanceadas anidadas `(...)/(...)` y `tok/(...)`, delimitadores autoajustables `\left(...\right)` alrededor de `\frac`/`\sqrt`, diccionario de fases en español (`FASE_ES`) y generador autónomo compilable `documento_latex_completo(...)`.
  - Verificación: `tests/test_circuits_latex_pasos_y_optimizacion.py` (6/6) + regresión Circuits (`test_circuits_ci16_factorizacion.py`, `test_circuits_ci1.py`, `test_circuits_ci6_op.py`, `test_circuits_ci13_dorado_examenes.py`, `test_circuits_fet_y_modelos_ampliados.py`, `test_circuits_ci44_rf.py -m "not perf"`): **240/240 passed** en 22 s.
- **MathLab — 10 iteraciones medidas de optimización** (exactitud preservada; `symbolic/` intacto por `test_mathlab_arch.py`):
  Sobre el banco de 8 cargas (`charpoly_6x6_x10`, `autovalores_num_6x6`, `raices_complejas_d6`, `cramer_6x6_x10`, `gram_schmidt_5x5_x10`, `pseudoinversa_4x4_x5`, `svd_3x3_x5`, `algebraico_torre_x5`):
  - **Iter 0 (Base)**: **1 132,4 ms** (`charpoly` 144,4; `autoval_num` 207,0; `cramer` 355,5; `svd` 231,6; `algebraico` 152,9 ms).
  - **Iter 1** (`lineal_sobre_cuerpo.py::escalonar`): guarda `trace is None` y salto de ceros → **1 094,8 ms**.
  - **Iter 2** (`lineal_sobre_cuerpo.py::determinante`/`inversa`/`nucleo`/`_laplace`): guarda `trace is None`, casos base 2×2/3×3 Sarrus y elección de fila más dispersa en Laplace → **949,4 ms**.
  - **Iter 3** (`lineal_sobre_cuerpo.py::Racionales` + `gram_schmidt_proyectores.py::cramer`): vía rápida `type(x) is Fraction` y guarda `trace is None` → **767,4 ms** (`cramer` 197,3 → 80,4 ms).
  - **Iter 4** (`autovalores_exactos.py::_leverrier`): Faddeev–LeVerrier en enteros limpios de denominadores (1 producto matricial por paso y traza solo en diagonal en el último) → **596,4 ms** (`charpoly` 127,0 → 19,1 ms).
  - **Iter 5** (`autovalores_exactos.py::raices_complejas`): sustitución de Durand–Kerner por **Aberth–Ehrlich** cúbico Gauss–Seidel con radio de Fujiwara → **439,2 ms** (`autoval_num` 158,0 → 42,0 ms).
  - **Iter 6** (`descomposicion_svd.py`): racionalización aritmética directa `_fmt_div_raiz` + caché `_raiz_partes` y `_eval_mx_float` (sin pasar entradas racionales/radicales por el simplificador trigonométrico) → **299,4 ms** (`svd` 156,8 → 16,3 ms).
  - **Iter 7** (`numeros_algebraicos.py`): eliminación del recálculo `h` veces en `Torre.multiplica`, conjugación recursiva `_inv_vec` en `Elem.inversa`, respaldo gaussiano `O(n)` y factoría `Elem._raw` → **197,4 ms** (`algebraico` 123,5 → 16,8 ms).
  - **Iter 8** (`lineal_sobre_cuerpo.py::determinante`): determinante entero sin fracciones **Bareiss** (`_bareiss_det_int`) + segundo camino independiente `_laplace_int` en `int` puro → **136,9 ms** (`cramer` 71,1 → 10,7 ms).
  - **Iter 9** (`autovalores_exactos.py`): criterio de parada de **Adams** en Horner (error de redondeo relativo) en `raices_complejas` + guarda `trace is None` en `polinomio_caracteristico` → **86,3 ms** (`autoval_num` 39,4 → 3,5 ms; `charpoly` 9,2 ms).
  - **Iter 10** (`gram_schmidt_proyectores.py`): caché de normas en `gram_schmidt`, vía directa `A⁻¹` / `(AᵀA)⁻¹Aᵀ` / `Aᵀ(AAᵀ)⁻¹` en `pseudoinversa` y `_prod` saltando ceros → **71,8 ms** (**15,77× más rápido** que la base de 1 132,4 ms).
  - Verificación MathLab: `test_mathlab_arch.py`, `test_mathlab_algebraico.py`, `test_mathlab_autovectores_irracionales.py` (116/116) y `test_mathlab_algebra_certificacion_upc.py` (33/33 tras añadir guarda `if trace is not None:` en `nucleo`) → **149/149 passed** en local.


## 37. Endurecimiento del paso a paso LaTeX en ambos motores y optimización amplia (2026-12-17)

- **Auditoría y blindaje del paso a paso LaTeX (`latex_pasos.py` + `mathlab/trace.py`)**:
  - Corregidos 7 fallos reales detectados en la batería de 26 expresiones complejas:
    subíndices multilínea/anidados en `_TOK_ATOM` (`P_max/(theta_ja)` y `c/sqrt(eps_eff)` ya no parten `\sqrt` ni dejan `_ja` fuera de `\frac`), prefijos de 2–3 letras (`BV_CEO`, `BV_CBO`), escape automático de `% → \%`, `|| → \parallel`, `ᵀ → ^{\mathsf{T}}`, `x̂ → \hat{x}`, `∫ → \int`, `→ → \to`, `\lim_` y `\ln|`.
  - Añadido validador sintáctico `validar_latex(tex)` (llaves balanceadas, `\left/\right`, entornos `\begin/\end`, porcentajes sin escapar, `\sqrt` partido dentro de `\frac` y símbolos Unicode residuales).
  - Añadidos `Step.latex_auto()`, `Trace.a_markdown_latex()`, `Trace.a_latex()` y `Trace.documento_latex()` en `domain/circuits/mathlab/trace.py` sin alterar la serialización 1.1/1.2 ni `LatexStepsView.sin_latex`.
  - Auditoría de estrés sobre **98 fórmulas paso a paso** (Circuits DC/AC/transitorio + 9 flujos de MathLab con `Trace()` activo): **0 incidencias**.
- **Optimización amplia en ambos motores** (banco de 12 cargas: **511,6 ms → 275,7 ms**, **1,86× más rápido**):
  - **MathLab** (`279,3 ms → 156,3 ms`):
    - `derive_mv.py::differentiate`: evita traducir pasos E0.1 a `Trace` cuando `trace is None` (`ml_derivada_x10`: **139,4 → 83,7 ms**).
    - `trig_motor_reglas.py`: atajo de hojas + detección `_tiene_trig(expr)` + `@lru_cache(512)` en `simplify_ex`; `mvexpr_walk.py::_variables_libres` en una sola pasada con atajo de hojas; `cubica.py::_raices_monica` con `@lru_cache(512)` (`ml_cubica_cardano_x5`: **87,4 → 20,2 ms**, **4,3×**).
  - **Circuits** (`232,3 ms → 119,4 ms`):
    - `ac/response.py`: `frequency_response` reutiliza `solve_ac_problem(problem, ...)` (elimina el segundo `build_ac_problem` por punto) y `network_transfer` reutiliza `solution` cuando no hay otras fuentes independientes que desactivar; `math/logarithm.py::_ln_of` reduce el argumento con hasta 4 raíces cuadradas + denominadores precalculados (`ci_bode_40pts`: **138,7 → 69,3 ms**, **2,0×**).
    - `circuits/latex_pasos.py`: regex precompilados fuera de `_aplica_fracciones`, atajo `isascii()`, cortes tempranos y `@lru_cache(2048)` (`ci_paso_dc_latex_x10`: **66,2 → 24,8 ms**, **2,7×**).
- **Verificación local**:
  - Circuits regresión + nuevo test `test_validar_latex_casos_complejos_y_trazas_mathlab`: **241/241 passed** (16 s).
  - Circuits Bode y logaritmos (`test_f8d6_bode.py`, `test_circuits_ci2_bode.py`): **75/75 passed** (16 s).
  - MathLab (`test_mathlab_arch.py`, `test_mathlab_algebraico.py`, `test_mathlab_algebra_certificacion_upc.py`): **133/133 passed** (2 m 28 s).


## 38. Hoja completa de estudio/examen en ambos motores y optimización adicional (2026-12-17)

- **Paso a paso completo para estudiante (`latex_pasos.py` + `mathlab/trace.py`)**:
  - `guia_estudiante_markdown_latex(...)` y `guia_estudiante_latex_doc(...)` en `domain/circuits/circuits/latex_pasos.py` (para `Resultado`, `InformeDC`, `ACSolution` y `TransientResult`): integran en una sola hoja de examen **1) Enunciado y datos de partida**, **2) Ley/fórmula principal**, **3) Desarrollo paso a paso en LaTeX validado**, **4) Resultado final en caja `\boxed{...}` + tabla de magnitudes** (corregido el fallo de backticks que impedía renderizar KaTeX en la primera columna de `resultado_a_markdown_latex`), **5) Comprobación independiente («¿Cómo sé que está bien?»)** con sello de segundo camino o balance físico KCL/KVL/potencia, y **6) Hipótesis, límites de validez y errores típicos a evitar** según el tema (AC/RMS/dB, semiconductores/SOA, DC/fuentes dependientes, transitorios, metrología).
  - `Trace.guia_estudiante_markdown_latex(...)` en `domain/circuits/mathlab/trace.py`: equivalente completo para MathLab con desarrollo paso a paso, alternativas descartadas, caja `\boxed{...}`, comprobaciones (`VERIFICACION`), hipótesis, convenciones y errores típicos de examen.
- **Optimización adicional en ambos motores**:
  - **Circuits**: `units.py::_mul_exact` con `@lru_cache(4096)` (evita `localcontext()` y `as_tuple()` repetidos en `Quantity.to_base()`), `decimal_complex.py` con vías directas en `__add__`/`__sub__`/`__mul__`/`__truediv__` sin el marco `_binary`.
  - **MathLab**: `polinomios_multivariables.py` (`mono_mul` con vía rápida univariante y `mul`/`add` sin `Fraction(0)` repetidos), `primitivas_fracciones_integracion.py::fracciones_simples` (guarda `trace is None` y `resolver_sistema(..., None)` → `ml_fracciones_x10` **25,6 → 17,5 ms**) y `autovalores_exactos.py` (`autovalores`/`autovectores`/`_verifica_autovalores`: evita llamar a `L.cuerpo("Q")` $n^2$ veces, reutiliza `coefs[0]` para `det(A)` y guarda `trace is None` → `svd_3x3_x5` **15,0 → 12,1 ms**, **19,1×** sobre la base).
  - Métodos directos `Resultado.guia_estudiante()` / `guia_estudiante_latex()` (`contrato.py`) e `InformeDC.guia_estudiante()` / `guia_estudiante_latex()` (`solver.py`).
- **Verificación local**:
  - `tests/test_circuits_latex_pasos_y_optimizacion.py` + `tests/test_mathlab_arch.py` + `tests/test_mathlab_algebra_certificacion_upc.py`: **53/53 passed** (33 s; incluye `test_guia_estudiante_completa_circuits_y_mathlab` con métodos directos).
  - `tests/test_circuits_ci16_factorizacion.py`, `tests/test_f8d6_bode.py`, `tests/test_circuits_ci2_bode.py`: **199/199 passed**.


## 39. Optimización algorítmica avanzada en ambos motores sin sacrificios de precisión (2026-12-17)

- **Circuits — trigonometría y álgebra lineal de alta precisión (exactitud bit a bit / `< 10⁻⁴⁸` frente a `mpmath`)**:
  - `math/trig.py`: reducción por ángulo triple ($\sin 3u = 3\sin u - 4\sin^3 u$, 3 pasos) en `_sin_series_small`, ángulo doble ($\cos 2u = 2\cos^2 u - 1$, 4 pasos) en `_cos_series_small`, `cos(r) = sqrt(1 - s²)` en `decimal_sincos` y 4 pasos de ángulo medio (`|t| > 0,08`) en `_arctan_series` (`trig_500_all`: **98,8 → 90,2 ms**; `rf_multiseccion_N3`: **60,3 → 57,9 ms**).
  - `math/linsolve/high_precision.py`: `_residual` desenrollado en `Decimal` puro para sistemas reales y en `(acc_re, acc_im)` sin objetos `DecimalComplex` temporales para complejos, más `_max_mod_seq` en `_full_rank_tail` (`hp_complex_30x30`: **30,0 → 27,8 ms**; `transient_500_rc`: **143,7 → 138,5 ms**).
- **MathLab — torres algebraicas en enteros puros (`numeros_algebraicos.py`)**:
  - `Torre.multiplica`: limpieza de denominadores por mcm y multiplicación directa en `int` exacto para $\mathbb{Q}(\sqrt{a})$ (grado 2) y torres bicuadráticas $\mathbb{Q}(\sqrt{a}, \sqrt{b})$ (grado 4, 16 productos enteros y solo 4 `Fraction` al final).
  - Medido en `algebraico_torre_x5`: **15,9 ms → 6,2 ms** (**2,56×** en esta ronda; **24,7×** sobre la base de 152,9 ms). Total del banco MathLab de 8 cargas: **1 132,4 ms → 65,8 ms** (**17,2× más rápido**).
- **Verificación local**:
  - Circuits (`test_circuits_latex_pasos_y_optimizacion.py`, `test_circuits_ci16_factorizacion.py`, `test_f8d6_bode.py`, `test_circuits_ci1.py`): **229/229 passed** (16 s).
  - MathLab (`test_mathlab_arch.py`, `test_mathlab_algebraico.py`, `test_mathlab_algebra_certificacion_upc.py`): **133/133 passed** (2 m 31 s).





### Nota de arquitectura (2026-12-23)

`analiza_pdf`, `analiza_imagen` y la búsqueda de `tesseract` pasan de
`domain/circuits/exercises/enunciado.py` a
`infrastructure/circuits_enunciado_archivos.py`: el dominio no puede usar el
sistema de ficheros ni lanzar programas. Comportamiento sin cambios. Las
menciones anteriores a `_con_prefijo_fuente` son ahora `con_prefijo_fuente`.
`test_ocr_real_con_tesseract_instalado` falla en el contenedor (Tesseract no lee
«VS») antes y después del cambio.
