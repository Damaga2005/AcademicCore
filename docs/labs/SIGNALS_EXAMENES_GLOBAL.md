# SIGNALS_LAB — Validación oficial regla 11: corpus global (EE. UU., Europa, India, Corea) (SS-17)

> **Estado a 2026-12-23:** [`SIGNALS_ESTADO.md`](SIGNALS_ESTADO.md). Registro histórico de la búsqueda de fuentes. El 2026-12-23 se endureció el motor (las entradas no válidas fallan con `SignalsError`) y la última batería local dio 4217 tests, 0 fallos, 9 omitidos o con fallo esperado, sin CI.

Fecha de proceso: 2026-12-14. Método: búsqueda web (DuckDuckGo Lite vía fetch; el buscador
integrado devolvía HTTP 402) + descarga directa desde dominios oficiales (verificado %PDF y
HTTP 200 por fichero). Los PDF no se commitean; quedan fuera del repo.
Tests nuevos: `tests/test_signals_exam_global.py` (casos **ES-110..ES-136**, 27 tests).

| Fuente oficial | Examen | Cobertura ES |
|---|---|---|
| TU Delft (NL), sps.ewi.tudelft.nl | Resit EE2S11 Signals and Systems 8-7-2024 + soluciones | ES-110 (Q1), ES-111 (Q3), ES-112 (Q2 polos), ES-113 (Q4a/d), ES-114 (Q6) |
| MIT 6.003 (EE. UU.), ocw.mit.edu | Finales Fall 2011 / Spring 2010 / Fall 2009 + soluciones | ES-115..ES-118 (F11), ES-119..ES-122 (S10), ES-123 (F09) |
| Stanford EE261 (EE. UU.), see.stanford.edu | Midterms Fall 2006 / Fall 2007 (soluciones) | ES-124 (2006 Q1), ES-125 (2006 Q2); 2007 y resto de 2006: parciales (ver abajo) |
| ETH Zurich (CH), ethz.ch | Signals & Systems final 31-1-2014 + soluciones | ES-126 (P1), ES-127 (P2), ES-128 (P5), ES-129 (P6.1) |
| GATE EC 2026 (India, IIT Guwahati) | Papel EC + answer key oficial (gate2026.iitg.ac.in) | ES-130 (Q13), ES-131 (Q15), ES-132 (Q16), ES-133 (Q37/Q43), ES-134 (Q46), ES-135 (Q58) |
| Chungnam National Univ. (Corea), remilab.cnu.ac.kr | Signals & Systems final 16-12-2025, **solo enunciado** | ES-136 (**derivado**, no regla 11 oficial) |

## Erratas oficiales detectadas (valor correcto asertado)

- **TU Delft Q6**: la solución imprime polos −1,5±j√15/2; las raíces reales de
  z²+3z−6=0 son (−3±√33)/2 = (1,372; −4,372). Conclusión oficial (inestable) correcta;
  valores, no. (ES-114.)
- **TU Delft Q3c**: la identidad correcta es Σ_{k∈ℤ} 1/(1+k²) = π·coth(π) = 3,1533;
  la solución escribe al final «π·tanh(π)» (=3,1299), inversión coth/tanh. (ES-111.)

## Fronteras y convenciones registradas

- **ETH P2A**: la oficial exige Ts<3/8 estricto; el motor acepta la frontera
  fm=2f_max como «sin aliasing» (convención ya usada en ES-66). ES-127 aserta
  Ts=1/4 sin aliasing y fm=2,5 Hz con aliasing, sin depender de la frontera.
- **GATE**: la «respuesta oficial» es la answer key (opción/rango por pregunta),
  no una solución desarrollada; cada test transcribe enunciado + opción oficial
  y deja que el motor produzca el valor (p. ej. ES-134: la fracción DFT cruza
  0,99 exactamente entre 63/π y 64/π, como exige la opción B).

## Búsquedas sin fuente oficial utilizable (honesto)

- **Berkeley EE120** (HKN): PDF de soluciones descargado, pero escaneado sin capa
  de texto legible para las ecuaciones → parcial, sin tests.
- **UIUC ECE210**: la página oficial `old_exams.html` (2007–2024, examen+solución)
  enlaza PDF con HTTP 401 (tras login) en ambos hosts → inventariado, no descargable.
- **Imperial College**: servidor histórico (ee.imperial.ac.uk/pcheung) no responde.
- **Georgia Tech ECE2026** (barry.ece.gatech.edu): final Fall13 descargado, solo
  enunciado → derivado potencial, no convertido (sin solución oficial).
- **KTH** (Suecia): «Old exam exercises» de Signal Theory son problemas estocásticos
  sugeridos **sin soluciones** → fuera de regla 11.
- **China** (Tsinghua/SJT): no se encontró examen+solución en dominio universitario
  público (solo mirrors de terceros: wenku/book118/CSDN, excluidos por proveniencia;
  existe un archivo GitHub de estudiantes de Tsinghua, no oficial).
- **Japón** (Tokyo/Kyoto): solo slides de cursos y páginas de acceso, sin
  examen+solución público en dominio oficial localizado en esta pasada.
- **Corea (SNU/KAIST)**: sin PDF público en dominio oficial localizado; se cubre
  Corea con el final CNU 2025 (solo enunciado → derivados ES-136).

## Conteo honesto de la tanda global

- 6 fuentes institucionales descargadas y verificadas (TU Delft, MIT, Stanford, ETH,
  GATE-IIT Guwahati, CNU-Corea); 14 PDF oficiales en temp (fuera del repo).
- Contra solución/respuesta oficial: ES-110..ES-135 (26 tests).
- Derivados sin solución oficial (contabilizados aparte): ES-136.
- Parciales registrados: MIT Q3/Q5/Q7 (figuras/Bode), Stanford 2006 Q3 (figura F(s)),
  Q5 (Cauchy/probabilidad, sin entrada en el motor), 2007 Q2d (OCR de la solución
  degradado), ETH P3/P4/P6.2/P7 (MATLAB/state-space/identificación), TU Delft Q4b/c
  (ROC bilaterales), Q5/Q7 (figuras/bilineal gráfico), GATE Q22/Q36 (fuera del núcleo
  S&S o de comunicaciones), Berkeley/UIUC/Imperial/GeorgiaTech/KTH (ver arriba).
- Esto NO certifica «todas las universidades»: certifica los ejercicios nombrados
  contra su respuesta oficial. SS-17 seguía **en curso** en esa pasada (cerrado el 2026-12-14; ver «Cierre de SS-17» al final).


## Segunda pasada (2026-12-14): Berkeley, UT Austin, Tsinghua

Tests nuevos: `tests/test_signals_exam_global2.py` (**ES-137..ES-148**, 12 tests).

| Fuente | Examen | Cobertura |
|---|---|---|
| UC Berkeley EE120 Spring 2021 (vía TBP, tbp.studentorg.berkeley.edu) | Midterm 1 + soluciones mecanografiadas | ES-137 (P1 periodos), ES-138 (P2 clasificacion), ES-139 (P4.3 DSF), ES-140 (P4.6a pesos), ES-141 (P4.2 eco), ES-142 (P5 RL) |
| UT Austin EE313 (Bevans, users.ece.utexas.edu oficial) | Finales Fall 2024 y Fall 2023 + soluciones | ES-143 (F24 P2 convoluciones; el apartado (a) se pasa también por `convolution_frames`, la entrada de la animación, 2026-12-19), ES-144 (F23 P4 polo-cero), ES-145 (F24 P1 clasificacion), ES-146 (F24 P6b cubo) |
| Tsinghua (China) vía espejo GitHub de estudiantes | Finales 2019 y 2006 (solo enunciados, sin soluciones) | ES-147 (2019 Q2 circular/lineal), ES-148 (2019 Q3 Z bilateral) — **derivados, no oficiales** |

Notas de la segunda pasada:

- **Berkeley resuelto**: el PDF de HKN Fall 97 sigue ilegible (escaneado), pero TBP
  (Tau Beta Pi, organización oficial de estudiantes de Berkeley) publica el
  Midterm 1 Spring 2021 con soluciones en texto mecanografiado, del que salen
  ES-137..ES-142. El verificador de sistemas del motor confirma la tabla oficial
  P2 para #8 (no lineal, invariante, causal, estable); en #5 la invarianza
  oficial (invariante) no se aserta por artefacto de truncamiento finito.
- **UIUC**: las páginas de Physics enlazan al mismo `/secure/` con HTTP 401;
  sigue bloqueado sin credenciales institucionales (no se solicitan).
- **Imperial**: `site:imperial.ac.uk` solo devuelve el catálogo del módulo; el
  servidor histórico delprofesor sigue sin responder. Sin cambios.
- **China**: en dominio `tsinghua.edu.cn` no se localizó examen+solución público;
  lo que existe es un archivo GitHub mantenido por estudiantes
  (Ngsanchong0801/Tsinghua-Department-of-Electrical-Engineering) con exámenes
  2006/2019 legibles pero **sin soluciones**. ES-147/ES-148 son derivados de la
  definición, contabilizados aparte, igual que ES-136 (Corea).
- **Japón**: el PDF oficial UTokyo `2025system-je.pdf` (15 pp.) es imagen
  escaneada sin capa de texto y no hay OCR (tesseract) disponible en el entorno;
  el espejo wiki de estudiantes (atwiki/eeic09) se excluye por proveniencia.
  Sigue sin cobertura japonesa certificada.
- Conteo actualizado: contra respuesta oficial ES-110..ES-146 (37 tests);
  derivados aparte: ES-136 (Corea) y ES-147/ES-148 (China).


## Tercera pasada (2026-12-14): NTNU, UTokyo (OCR), Cornell/TUe/NUS/HKUST

Tests nuevos en `tests/test_signals_exam_global2.py`: **ES-149..ES-152**.

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| NTNU (Noruega) TTT4120 Fall 2008, Suggested Solution (espejo dvikan.no del documento oficial NTNU) | Soluciones oficiales vía espejo | ES-149 (P2 h[n]), ES-150 (P2d/P4a autocorrelación r(m)=(6/5)(1/2)^m−(27/40)(1/3)^m, a=−5/7) |
| Univ. de Tokio (Japón), examen de ingreso de posgrado IPC 2025 (i.u-tokyo.ac.jp, escaneado sin texto; OCR con PyMuPDF+RapidOCR de las pp. EN 15–27) | **Derivado** (libreto sin soluciones) | ES-151 (P1.1 convolución/correlación de rects), ES-152 (P1.2b comb₃, P1.3b autocorr máx 3,5). P2 (circuitos) y P3 (control) fuera de alcance S&S |

Notas:

- **Japón cubierto por OCR**: se instalaron PyMuPDF y RapidOCR (onnxruntime) en el
  entorno y se transcribieron las páginas en inglés del libreto oficial UTokyo
  2025 (Problemas 1–3). ES-151/ES-152 son derivados de la definición (sin
  soluciones oficiales en el PDF), contabilizados aparte como ES-136/147/148.
- **NTNU**: el dominio `ntnu.no` no enlaza los LF públicamente; el espejo
  dvikan.no (y su repo GitHub old-ntnu-exams) reproduce los PDF oficiales de
  examen NTNU con sus soluciones. Clase: espejo de documento oficial, no
  dominio institucional (análogo a TBP-Berkeley, más débil).
- **Negativos de esta pasada**: Cornell ECE2100 OCW (oficial) solo publica
  homework/labs, sin exámenes; TU/e quedó en mirrors de pago (studeersnel);
  NUS examina vía biblioteca con login (solo repo de estudiante localizado);
  HKUST solo syllabus en dominio oficial + mirrors; SJTU `site:` devolvió
  captcha de búsqueda. Sin tests desde esas fuentes.
- Conteo: contra respuesta oficial (dominio o espejo de documento oficial)
  ES-110..ES-146 y ES-149/ES-150; derivados aparte: ES-136, ES-147, ES-148,
  ES-151, ES-152.


## Cuarta pasada (2026-12-14): SJTU, Kyoto, Polimi, ZJU — sin tests nuevos

Búsquedas dirigidas adicionales (China/Japón/UE) con resultado negativo
documentado; **ningún test nuevo** (la suite se mantiene en 501):

- **SJTU (China), min.sjtu.edu.cn (dominio oficial)**: descargados los PDF
  oficiales de curso `MIN_SS_chap1/2/3.pdf` (Hongkai Xiong, 2018-19; texto
  legible, HTTP 200, %PDF). Los ejemplos resueltos (convolución gráfica cap.2,
  onda cuadrada cap.3) son figuras sin valores numéricos en la capa de texto:
  no transcribibles con fiabilidad → sin tests. (La búsqueda `site:` posterior
  devolvió captcha 202.)
- **Kyoto Univ. (Japón), Ohta lab** (`bode.amp.i.kyoto-u.ac.jp/.../signals/`):
  índice y página de lecturas (2018) solo con bibliografía; sin materiales,
  ejercicios ni exámenes enlazados → negativo.
- **Politecnico di Milano (Italia), colaneri.faculty.polimi.it (oficial)**:
  descargados `SS/Dispensa/esercizio.PDF` (ejercicios resueltos) y el examen
  `SS-04-05-04.PDF` con soluciones. El curso SS de Colaneri es teoría de
  control (normas H2/H∞, factorización espectral, LMI): fuera del alcance del
  motor de Señales y Sistemas → catalogado, sin tests.
- **ZJU (China), QSCTech/zju-icicles (espejo de organización estudiantil)**:
  descargado `信号与系统课后习题答案.pdf` (176 págs., respuestas del libro
  de texto de 于慧敏, capa de texto legible). Los ejercicios numéricos
  aprovechables (p. ej. 2.5 convolución triangular) dependen de figuras del
  enunciado no transcribibles con fiabilidad → sin tests en esta pasada.
- **Corea** (búsqueda nativa `신호및시스템 기말고사 풀이`): solo mirrors
  (Scribd/CourseHero) y el mismo CNU de la primera pasada; SNU/KAIST sin PDF
  público en dominio oficial localizado.

Bloqueos que persisten (requieren al usuario o infraestructura externa):
UIUC (HTTP 401, credenciales institucionales), Imperial (servidor caído),
China en dominio oficial con examen+solución (SJT/USTC/ZJU no localizados).


## Quinta pasada (2026-12-14): Purdue, CMU, TU Berlin

Tests nuevos en `tests/test_signals_exam_global2.py`: **ES-153..ES-156**.

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| Purdue EE301 (EE. UU., engineering.purdue.edu oficial) | Final Spring 2019 + soluciones manuscritas (PDF con handwriting no legible en texto); Exam1/2/3+soluciones 2004–2020 en la misma página | Enunciado oficial + oráculo independiente (Parseval/DTFT), soluciones manuscritas no verificadas en texto | ES-153 (F19 P4a-c energías 1/2, 1/2, 1/4), ES-154 (P4d-f áreas 0 y 2/3), ES-155 (P4g-h energía sinc 4/pi), ES-156 (P2a Dirichlet 17 muestras) |
| CMU 18-290 (EE. UU., courses.ece.cmu.edu oficial) | Página de curso sondeada | Negativo: sin enlaces a exámenes (solo qualifying exam de PhD) | — |
| TU Berlin (DE), Freitagsrunde (org. estudiantil oficial TU) | Klausuren Signale und Systeme 1996–2022 descargadas; par examen+Musterlösung 2013 | Negativo para tests: la Musterlösung es escaneada sin texto; los enunciados solos no bastan para regla 11 | — |

Conteo: la clase «enunciado oficial + oráculo independiente» (ES-153..ES-156)
se contabiliza aparte de la regla 11 estricta contra respuesta oficial
legible (ES-110..ES-146, ES-149/ES-150) y de los derivados sin soluciones
(ES-136, ES-147, ES-148, ES-151, ES-152).


## Sexta pasada (2026-12-14): TU Berlin OCR + KIT

Tests nuevos en `tests/test_signals_exam_global2.py`: **ES-157..ES-161**.

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| TU Berlin (DE), Freitagsrunde | Klausur Signale und Systeme 15-7-2013 + Musterlösung escaneada (OCR PyMuPDF+RapidOCR) | Enunciado oficial (texto) + valores forzados; Musterlösung manuscrita OCR parcial | ES-157 (3.3 DFT de {1,0,2}: magnitudes [3,√3,√3]; **convención de signo DFT del motor conjugada** respecto a la del examen — se asertan magnitudes y valores conjugados documentados) |
| KIT (DE), vía espejo pasta.place del documento oficial IIIT | Klausur WS19-20 (11-2-2020) con Musterlösung | Espejo de documento oficial (como NTNU) | ES-158 (A1: |cos| T=1/2, c±1=2/(3π)), ES-159 (A1g: Y2(0)=π/2), ES-160 (A2: G1(s)=3/(s²+3s+7), polos −3/2±j√19/2), ES-161 (A2: G2 polos 0,−2 y ceros) |

Notas:

- TU Berlin 2013: del resto de la prueba (1.1b potencia periódica, 1.2
  convolución por tramos, 2.1 red RC, 2.2 muestreo, 2.3 álgebra de bloques,
  3.2 filtro discreto) los enunciados dependen de figuras y la OCR de la
  Musterlösung manuscrita es demasiado ambigua para transcribir valores con
  fiabilidad → catalogados como parciales sin tests.
- Búsquedas negativas de la pasada: Tohoku (solo materiales de curso sin
  exámenes localizados), SJT/USTC/ZJU en dominio oficial (sin examen+solución
  público; ZJU solo espejo estudiantil ya registrado).


## Séptima pasada (2026-12-14): UIUC-mirror, Imperial, USTC, Nagoya/Keio, ZJU — sin tests nuevos

Búsquedas dirigidas adicionales con resultado negativo documentado (la suite
se mantiene en 510):

- **UIUC ECE210**: el espejo público en GitHub (`dECEntStrike/ECE210`) está
  vacío (3 entradas, sin PDF). El archivo oficial sigue exigiendo login
  institucional (HTTP 401 en `courses.engr.illinois.edu/ECE210/secure/`).
  **Bloqueo pendiente de credenciales del usuario** (única fuente bloqueada
  solo por autenticación).
- **Imperial College**: el bitstream de Spiral localizado por búsqueda es un
  paper de IEEE Sensors (Velostat), no un examen. La página oficial EEE
  `examinations/` solo enlaza timetables/handbook; los past papers quedan
  tras SSO de Imperial. Sin cambios.
- **USTC (China)**: `staff.ustc.edu.cn/~wangxfu/jxkj/11.pdf` descargado es
  *Complex Digital System Design* (EDA/VHDL), no Señales y Sistemas.
- **Nagoya Univ. (Japón)**: página de lectures del lab Mizutani sin PDF de
  materiales/exámenes enlazados.
- **Keio (Japón)**: slides oficiales del lab Takamichi (github.io) descargadas
  (`2026/01.pdf`): son lecciones; los ejercicios se entregan por K-LMS
  (login) → no accesibles.
- **ZJU (China)**: en `ic.zju.edu.cn` hay un .doc oficial descargado (35 KB,
  OLE) sin relación de examen verificable; el resto son avisos de ISEE.
  Sin examen+solución en dominio oficial localizado.


## Octava pasada (2026-12-14): TU Ilmenau, NTU Taiwán, Keio

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| TU Ilmenau (DE, tu-ilmenau.de oficial) | Übungsaufgaben «Signale und Systeme» (Prof. Kreß, 2008) + Lösungen manuscritas escaneadas (OCR) | Enunciado oficial + oráculo independiente (Parseval/gcd); solución manuscrita OCR parcial | ES-162 (A4: C(0)=2,C(±1)=2,C(±2)=1 → P=14, DC=4, RMS=√14 legible en OCR), ES-163 (A6: líneas 4 kHz/2,5 kHz → f0=gcd=500 Hz) |
| NTU Taiwán (exam.lib.ntu.edu.tw, biblioteca oficial) | Examen de ingreso de posgrado 104 (2015) 通信原理 (Principios de Comunicaciones), escaneado | OCR parcial: el P5 (H(s) de dos polos) tiene signos ambiguos en OCR → sin tests | — |
| Keio (JP), Nagoya (JP) | Slides de curso (Takamichi lab, github.io) / lectures Mizutani | Negativo: ejercicios tras K-LMS / sin materiales enlazados | — |
| Stanford EE102A (EE. UU.) | Página oficial de soluciones | Negativo en esta pasada: HTTP 403 vía shell (sin reintento por fetch del runtime aún) | — |

Nota: los valores de Ilmenau (P=14, √14≈3,74 V, pico 64) son forzados por
las definiciones (Parseval) a partir de los coeficientes del enunciado; la
solución manuscrita oficial es coherente con ellos donde el OCR alcanza a
leerla (p. ej. «√14=3,74V»).


## Novena pasada (2026-12-14): Stanford EE102A (SSO), Meiji, Tohoku

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| Stanford EE102A (EE. UU., web.stanford.edu oficial) | Página Solutions/Midterm/Final públicas; PDF bajo `restricted/` | Negativo: los PDF devuelven la página de login SUNet (200 text/html, no %PDF) vía fetch del runtime — mismo patrón SSO que UIUC/Imperial | — |
| Meiji Univ. (Japón), lab oficial nalab.mind.meiji.ac.jp | Examen final Fourier 2024 (28-1-2025) + soluciones (OCR de las 5 págs.) | Solución oficial vía OCR (tipografía clara) | ES-164 (Q1 f(x)=½x‖x‖: c0=0, ‖c1‖=(π²−4)/(2π), ‖c2‖=π/4), ES-165 (Q1 g(x)=‖x‖: c0=π/2, ‖c1‖=2/π, c2=0, salto de f en ±π para Gibbs) |
| Tohoku Univ. (Japón), ecei.tohoku.ac.jp (oficial, cert. autofirmado) | Exámenes pasados de ingreso de posgrado (2019–2026) enlazados y descargado 202508_kisosenmon (escaneado, 3 chars de texto) | Inventariado sin tests: escaneado sin soluciones (clase libro de ingreso, como UTokyo) | — |

Notas:

- Meiji Q2 (Fourier de la gaussiana, convención unitaria), Q3 (teorema de
  convolución cíclica —demostración—), Q4 (Nyquist/44,1 kHz cualitativo) y
  Q5 (definiciones) quedan catalogados como parciales sin tests.
- SJTU `course.sjtu.edu.cn`: sin resultados de búsqueda útiles en esta pasada.


## Décima pasada (2026-12-14): Chalmers, UCLA, BUPT, NTU Taiwán — sin tests nuevos

- **Chalmers (Suecia), fy.chalmers.se (oficial)**: descargados dos PDF de
  soluciones de examen (`Dynsys_Exam20170412_solution.pdf`,
  `Dynsys_test_exam_solution.pdf`, texto legible). El curso TIF155/FIM770
  «Dynamical Systems» es dinámica no lineal (bifurcaciones, flujo,
  exponentes de Lyapunov): fuera del alcance del motor S&S → catalogado.
- **UCLA (EE. UU.)**: búsqueda `site:ucla.edu` sin resultados de exámenes.
- **BUPT (China)**: página de curso docente devuelve HTTP 412 (WAF).
- **NTU Taiwán (cc.ee.ntu.edu.tw/~fengli)**: slides oficiales de introducción
  a Señales y Sistemas descargadas (con imágenes); sin ejercicios/exámenes
  resueltos localizables en esta pasada.


## Undécima pasada (2026-12-14): Linköping TSRT12, Columbia

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| Linköping Univ. (Suecia), isy.gitlab-pages.liu.se (oficial) | TSRT12 Reglerteknik, tentámenes 22-8-2025 y 21-8-2026 (soluciones cortas oficiales) | Oficial (dominio) | ES-166 (2026 P1a: G(s)=0.25/(s+2), a=2, b=0.25), ES-167 (2025 P1a: ganancia 2, τ=2), ES-168 (2025 P5: S/T con K=2, \|S(iω)\|<1) |
| Columbia EE (EE. UU.), ee.columbia.edu/~barryr | Página de exámenes ELEN3801 | Negativo: Cloudflare 403 («Just a moment...») tanto vía shell como vía fetch del runtime | — |
| TU Wien (Austria), VOWI (FS Informatik) | Beispielsammlung WS2021 | Negativo: el enlace devuelve HTML (protección), no PDF | — |


## Duodécima pasada (2026-12-14): Columbia vía navegador del usuario

| Fuente | Examen | Clase | Cobertura |
|---|---|---|---|
| Columbia ELEN E3801 (EE. UU., ee.columbia.edu/~barryr) | Midterm 1 Fall 2004 + Midterm 2 Fall 2004 + Midterm 1 Fall 2003 con soluciones (PDF escaneados) | Oficial (dominio) vía navegador real del usuario (fetch same-origin en pestaña; Cloudflare no bloqueó al navegador) | ES-169 (F04 I.3: cos5t−sin5t=√2cos(5t+π/4)), ES-170 (F03 II.2: −cos−sin=√2cos(ω0t+3π/4)), ES-171 (F04 IV/V: cos(x+2n) no lineal; cos(n−2)x[n−6] lineal variante) |

Notas:

- La descarga por fetch/shell devolvía 403 (Cloudflare); con el navegador
  in-app del usuario la página cargó y los PDF se descargaron por trozos
  base64 dentro de la pestaña (el primer intento con el plugin antiguo
  Rune/CDP se interrumpió por límite de 1 MiB y apagó el plugin; el nuevo
  namespace `tools.browser` funcionó). Soluciones manuscritas: OCR
  RapidOCR de las primeras 6 páginas de cada Midterm 1.
- **UIUC ECE210**: la pestaña del navegador quedó en «401 - Unauthorized»
  tras pulsar Solutions (sign-in HTTP real). Sigue pendiente de que el
  usuario inicie sesión con credenciales UIUC en esa pestaña (visible en
  su app) o facilite los PDF descargados. No se han pedido contraseñas
  por el chat.
- La instalación del Chromium de gstack `browse` quedó cancelada por un
  reinicio del servidor a mitad de descarga (build 1208 incompleto);
  quedó sustituida por el namespace `tools.browser` del harness.


## Decimotercera pasada (2026-12-14): UIUC-mirror ZJUI, Imperial por navegador — sin tests nuevos

- **UIUC ECE210 vía espejo ZJUI** (instituto conjunto Zhejiang–Illinois,
  repo GitHub de estudiante `jiadong5/ECE210_SP22_ZJUI`): descargado
  `ECE210_Midterm_2022.pdf` (2,7 MB) y OCR de 8 páginas. El documento es la
  **copia entregada por un estudiante** (nombre/ID en portada, respuestas
  manuscritas del alumno a los Ques. 1–6 de circuitos/phasors), no la
  solución oficial → no utilizable como respuesta oficial regla 11.
  El usuario confirma que **no tiene cuenta UIUC**: la vía de credenciales
  queda cerrada salvo aportación propia de ficheros.
- **Imperial College vía navegador real**: la página EEE enlaza «Past
  papers» a `intranet.ee.ic.ac.uk/.../listpp.aspx`; la navegación en el
  navegador del usuario termina en `ERR_CONNECTION_TIMED_OUT` (host de
  intranet inalcanzable desde fuera). Confirmado también por navegador,
  no solo por shell.
- **UIUC directo**: la pestaña del navegador quedó en «401 - Unauthorized»
  sobre `ECE210_FA24_EXAM1_sol.pdf` (sign-in HTTP real de Illinois).

## Cierre de SS-17 (2026-12-14)

Por decisión del usuario, SS-17 se cierra con el corpus certificado hasta
ES-171 (520 tests de señales en verde, gate exit 0 en el momento del cierre).
Las fuentes inaccesibles (UIUC ECE210 HTTP 401 sin cuenta del usuario,
Imperial intranet inalcanzable, Stanford EE102A tras SUNet SSO, China sin
examen+solución en dominio oficial) quedan inventariadas como **fuera del
alcance certificado**, no como resueltas. Reapertura solo con nuevas fuentes
oficiales aportadas (p. ej. ficheros UIUC descargados por el usuario).


## Pasada de renderers (2026-12-19): retardo de grupo, P_FA/P_D, superficie de error, barridos e histograma (ES-172..ES-178)

Casos en `tests/test_signals_exam_group_delay_detection.py`, resueltos por el motor (`SignalsService.group_delay`, `binary_performance_ml`, `binary_statistic_densities`). Las respuestas oficiales son cualitativas; el test transcribe el sistema y compara la propiedad oficial.

| Caso | Fuente oficial | Enunciado transcrito | Respuesta oficial | Motor | Resultado |
|---|---|---|---|---|---|
| ES-172 | MIT OCW 6.341 F05 PS2 2.2(a) + soluciones (ocw.mit.edu) | B(z) = 1 − ½ z⁻¹ (causal) | FALSO: τ(ω) negativo cerca de ω = 0 | τ_g(0) = −1 < 0 | coincide |
| ES-173 | MIT OCW 6.341 F05 PS2 2.2(b) + soluciones | H(z) = 1 + 2z⁻¹ + z⁻² | FALSO: τ entero positivo constante sin ser retardo puro | τ_g constante = 1 en F < 0,5 (variación < 1e-9) | coincide |
| ES-174 | UIUC ECE 313 FA2017 Final 11(d) con soluciones (courses.physics.illinois.edu) | H0: N(0,1), H1: N(1,1), regla ML | TRUE: P_FA = P_miss | P_FA = P_miss = 0,30854 (\|Δ\| < 1e-12) | coincide |
| ES-175 | UMD ENEE630 F12, Recitación II «w/ solution», P7(b2) (ece.umd.edu) | r(0)=1,25, r(±1)=0,5, r(k)=0 si \|k\|≥2; predecir u(n+1) con u(n), u(n−1) | w = (10/21, −4/21), MSE = 1,25 − 5/21 | `autocorrelation_mse_statistics` + `error_surface`: w_o y J_min iguales (1e-12) | coincide |
| ES-176 | UMD ENEE630 F12, Recitación II, P7(b3) | igual, con u(n), u(n−2) | w = (2/5, 0), MSE = 1,05 | w_o = (0,4, 0), J_min = 1,05 | coincide |
| ES-177 | MIT OCW 6.341 F05 PS2 2.3(a) + soluciones | H(z) = (1−2z⁻¹)(1−0,75z⁻¹)/(z⁻¹(1−0,5z⁻¹)) = fase mínima × paso todo de ganancia unidad | fase mínima: cero en 3/4; paso todo: cero en 2, polo en 1/2 y polo en ∞; única salvo escala | `minimum_phase_allpass`: mismas raíces; barrido §19.3 del paso todo con \|H_ap\| = 0 dB (< 1e-9 dB) en 61 fotogramas | coincide |
| ES-66 (barrido) | UPC control 29-05-2019 Ej2b (ya en el corpus) | espectro hasta 1 kHz | f_m ≥ 2000 | fotograma de Nyquist del barrido: f_m = 2000, sin aliasing; el anterior, con aliasing | coincide |
| ES-76 (barrido) | UPC parcial 20-12-2022 Ej1, ap. 6-8 (ya en el corpus) | 4cos(2π·2 kHz·t), f_m = 1 kHz | salida constante: alias en 0 Hz | fotograma con `fm_values=[1000]`: aliasing, 2000 → 0 Hz | coincide |
| ES-178 | UNR CS474 Sample Midterm Solutions, P5 (cse.unr.edu; solución manuscrita, página 6) | imagen 3×3 [[3,1,1],[1,7,6],[0,2,1]], niveles 0..7 | n_r = 1,4,1,1,0,0,1,1; s = 1,4,5,5,5,5,6,7; ecualizada [[5,4,4],[4,7,6],[1,5,4]] | `histogram_equalization` (histograma de `histogram_density`): todo igual | coincide |

Revisadas sin caso utilizable: UIUC ECE313 SP2024 Midterm 2 (detección discreta, no gaussiana), SP2009 Hour Exam II (sin soluciones), segunda afirmación de FA2017 11(d) (es una fórmula, no un cálculo del motor). Motor ampliado para que el test no haga parte de la solución: `binary_performance_ml`, P_miss en las densidades, `autocorrelation_mse_statistics`, `minimum_phase_allpass` (módulo nuevo `minimum_phase.py`), `fm_values` en el barrido de f_m y `histogram_equalization`. Recuento de esta pasada: 9 casos en alcance, 9 resueltos por el motor y coincidentes, 0 discrepantes, 0 no soportados. Las respuestas de ES-172..174 son cualitativas. Estos casos validan solo esos ejercicios, no la corrección general.

## Auditoría estricta de la regla 11 (2026-12-19)

Revisión a mano, prueba a prueba, de si el motor resuelve el ejercicio y la prueba solo
transcribe enunciado y respuesta oficial (detalle y criterios en
[`SIGNALS_REGLA11_AUDITORIA.md`](SIGNALS_REGLA11_AUDITORIA.md), generado por
`python tools/signals_regla11_audit.py --write`). **Esta auditoría corrige a la baja los
recuentos de «resuelto por el motor» de las secciones anteriores**: solo «cumple» cuenta
como resuelto por el motor; «parcial» (la prueba hace parte de la solución: entradas
deducidas, cuentas sobre la salida, barridos de un parámetro, fórmulas del valor pedido),
«derivado» (la entrada es la respuesta oficial o una instancia elegida por la prueba),
«sin motor» y «discrepancia» (la prueba aserta el valor del motor y no el oficial) no cuentan. Todas las pruebas de examen tienen veredicto a mano.

- `test_signals_exam_global.py` (27 pruebas): **cumple** 26 (ES-110, ES-111, ES-112, ES-113, ES-114, ES-115, ES-116, ES-117, ES-118, ES-119, ES-120, ES-121, ES-122, ES-123, ES-124, ES-125, ES-126, ES-127, ES-128, ES-129, ES-130, ES-131, ES-132, ES-133, ES-134, ES-135); **excluido** 1 (ES-136).
- `test_signals_exam_global2.py` (36 pruebas): **cumple** 28 (ES-137, ES-138, ES-139, ES-140, ES-141, ES-142, ES-143, ES-143A, ES-144, ES-145, ES-146, ES-149, ES-150, ES-157, ES-158, ES-159, ES-160, ES-161, ES-162, ES-163, ES-164, ES-165, ES-166, ES-167, ES-168, ES-169, ES-170, ES-171); **excluido** 8 (ES-147, ES-148, ES-151, ES-152, ES-153, ES-154, ES-155, ES-156).
- `test_signals_exam_group_delay_detection.py` (9 pruebas): **cumple** 9 (ES-172, ES-173, ES-174, ES-175, ES-176, ES-177, ES-66, ES-76, ES-178).
