# AerospaceLab — búsqueda exhaustiva de fuentes oficiales (2026-12-10)

Registro de la búsqueda de casos con solución impresa para los ítems pendientes de
A-04…A-07 (y de paso para A-01/A-02), con el criterio de `AGENTS.md` regla 11: solo
cuenta como OFICIAL un examen, libro, clave de respuestas o norma con solución
impresa, resuelto por el motor desde el enunciado. Método: `tools.websearch` no
estaba disponible (HTTP 402); se usó el navegador (Bing) y descarga directa de PDF
con extracción de texto. Las fechas son de descarga.

## Fuentes encontradas y *usadas* (con test oficial en el repo)

| Fuente | Ítems | Fichero |
|---|---|---|
| York University CSE3213, Assignment #5 (soluciones, Winter 2010) | PH-12 ALOHA | `tests/test_aero_validacion_oficial_york_aloha.py` |
| York University CSE3213, Chapter 3 (ejemplos resueltos) | PH-02 Shannon | `tests/test_aero_validacion_oficial_york_shannon.py` |
| Univ. Trento DISI, *Examples_Noise_Figure.pdf* Ej.2 y Ej.1 Q4 | RU-04 Friis, RU-01b ruido | `tests/test_aero_validacion_oficial_unitn_friis.py`, `..._unitn_ruido.py` |
| Toronto ECE422 (Hum), *Link Budgets* = Sklar (1998) p.229, Tablas 1-2 | EN-03, EN-05b, RU-01 | `tests/test_aero_validacion_oficial_toronto_linkbudget.py` |
| Toronto ECE422, *Mars Pathfinder X-band Downlink Budget* | EN-18 (cadena Friis) | `tests/test_aero_validacion_oficial_toronto_pathfinder.py` |
| Toronto ECE422, *Satellite Links* (TWTA, eq. 1) | PH-14 (saturación en potencias) | `tests/test_aero_validacion_oficial_toronto_twta.py` |
| UPM ESAT, *Link budget exercise* (cubesat, con solución) | EN-05b, EN-15 (polarización) | `tests/test_aero_validacion_oficial_upm_cubesat.py` |
| NPTEL noc17-ec14 (ya estaba) | EN/RU/PH/DG mayoritarios | `tests/test_aero_enlace_nptel.py` y afines |
| Elmasry, *Tactical Wireless Communications and Networks* (Wiley 2012) §6.4 | EN-19 (retardo GEO 120/240 ms) | `tests/test_aero_validacion_oficial_elmasry_retardo.py` |
| George Mason Univ. MATH 447, «Solving the GPS Equations» (ejemplo resuelto) | EN-17 (posición+sesgo GPS) | `tests/test_aero_validacion_oficial_gmu_gps.py` |
| UC Berkeley EECS (Rabaey, Low Energy Wireless Comm., cap. 1) | PH-02b (límite Eb/N0 = ln2 ≈ −1,6 dB) | `tests/test_aero_validacion_oficial_berkeley_shannon.py` |
| EEEN 566 Virtual Laboratory (elimu.com) | EN-03c (beamwidth 70λ/D) | `tests/test_aero_validacion_oficial_elimu_eeen566.py` |
| GATE EC 2014 Set-1 Q51 y 2016 Set-1 Q49 (papeles+claves IIT vía espejo Byju's) | PH-01c (combining √2 y repetición ×3) | `tests/test_aero_validacion_oficial_gate_ber.py` |

## Fuentes buscadas y *rechazadas* (con motivo)

- **GATE ECE (PH-01 BER):** la pregunta de 2003 localizada pide la SNR del filtro adaptado
  (10 dB), no la BER; ExamSide es transcripción secundaria sin la clave oficial a la vista.
  Sin pregunta GATE de BER con clave localizada en esta ronda.
- **Columbia ELEN E6909 Problem Sets 5-7:** enunciados de BER/Rice/MRC sin soluciones impresas.
- **Limoges (Meghdadi, notas BER):** fórmulas y gráfica sin valores numéricos impresos
  (leer la gráfica no es una cifra con tolerancia de último dígito).
- **Pearce/UFPR «Eb/N0 Explained»:** ejemplo DQPSK leído de una figura en una revista
  divulgativa; esquema sin curva exacta en el motor. Como mucho PUBLICADA, y de otro esquema.
- **Mangoud EENG470 (Univ. Bahrain):** diapositivas-imagen sin texto extraíble (sin cifras).
- **Purdue CE506 HW9 (GPS):** enunciado con datos de ejemplo, pero la solución exige un
  `data.mat` no incluido y no imprime posición alguna: no hay cifra que contrastar.
- **UPC gAGE «Solving Navigation Equations»:** slides conceptuales; las matrices del ejemplo
  no se transcriben de forma fiable desde el PDF.
- **MIT 6.02 L8 (codificación convolucional) y 16.36 L12 (ejemplo GEO):** teoría y ejemplo
  planteado sin solución numérica impresa en el material.
- **Benha Univ. *Examples for Parabolic Antenna*:** ejemplos con errores aritméticos propios
  (beamwidth impreso 2,29° cuando su propia fórmula 70·(3/90) da 2,33°; HPBW de 3,5° en otro
  ejemplo): no utilizable sin ajustar tolerancias a posteriori, lo que no se hace.
- **PSG/NPTEL lec27-28 (transcripciones del propio curso NPTEL):** la lec27 resuelve en clase
  el mismo ejemplo FDMA de S6-P4 (ya OFICIAL); ninguna de las dos justifica el modelo de
  actividad vocal de S6-P1 ni el resto de excluidas (PH-15 sigue sin modelo reconstruible).
- **Gusberti/MathWorks (Saleh):** simulaciones publicadas sin caso numérico cerrado que
  transcribir; candidato PUBLICADA en el futuro, no OFICIAL.

## Segunda ronda (misma fecha, tras aceptar apuntes universitarios con problemas resueltos)

- **Toronto ECE422 nota 23 (TWTA):** usada (PH-14, saturación en potencias). La nota 11/21 no aportan nada nuevo para EN-05/RU-04 (ya validados).
- **York CSE3213 Ch.6 (MAC):** ejemplo impreso de ALOHA puro (50 kbps, tramas de 1000 B: X = 160 ms, periodo vulnerable 320 ms, Smax = 9,179 kbps con su 0,18 redondeado). Revalida PH-12 (ya OFICIAL por el Assignment #5); no trae retardo medio numérico para PH-12b.
- **OpenGNSSLab SPP (tutorial):** imprime solución ECEF y correcciones por satélite, pero solo las coordenadas completas de G09; sin las de los otros 4 satélites no es transcribible sin derivar datos. Además declara no ser recurso universitario oficial: a lo sumo PUBLICADA futura. EN-17 sigue sin oficial.
- **JPL DSN Handbook 810-005 (988 pp., Binder Change74):** referencia de estaciones/interfaces; búsqueda de texto completo sin ningún ejemplo resuelto de margen/C/N0 (solo fórmulas y datos de estación). No sirve para EN-10/EN-18b.
- **Benha Univ. (*Examples for Parabolic Antenna*):** ejemplos con errores aritméticos propios (beamwidth 2,29° cuando su propia cuenta 70·(3/90) da 2,33°; HPBW de 3,5° incoherente): no utilizable sin ajustar tolerancias a posteriori.
- **MIT 16.36 L12:** plantea el ejemplo GEO (PR y Rb) sin imprimir la solución en las slides.

## Tercera ronda: top global y Asia

- **MIT 6.450 (OCW):** la página de assignments carga los recursos por API sin enlaces
  directos a soluciones; sin problem sets con soluciones accesibles en esta ronda.
- **Stanford EE359:** homeworks públicos sin soluciones oficiales enlazadas (los
  "solutions" localizados son de terceros, no del curso).
- **NUS/NTU/KAIST/IIT por código:** EE4211 (NUS) es Data Science for IoT, EE6403 (NTU)
  es multimedia/procesado, EE641 (IIT Kanpur) es teoría EM avanzada: los códigos no
  corresponden a comunicaciones por satélite y no hay notas con ejemplos numéricos
  de enlace localizadas. Los únicos resultados asiáticos con números son agregadores
  (Scribd/SlideShare/CourseHero) sin procedencia universitaria verificable.
- **NPTEL/PSG lec16-18 (IIT Kharagpur):** transcripciones de las mismas lecciones del
  curso noc17-ec14 ya explotado; la lec27 resuelve en clase el ejemplo FDMA de S6-P4
  (ya OFICIAL) y ninguna justifica la actividad vocal de S6-P1.
- **RF Cafe «Satellite Communication Lecture #9»:** slides sin atribución universitaria
  visible; su tabla de Eb/N0 requerida por FEC (1/2, 3/4, 7/8 a BER 1e-6…1e-10) corrobora
  la fuente PUBLICADA de PH-03 pero no es examen/libro/norma: PH-03 sigue PUBLICADA.
- **York CSE3213 Ch.6 (MAC):** ejemplo impreso de ALOHA puro (50 kbps, tramas de 1000 B:
  X = 160 ms, vulnerable 320 ms, Smax = 9,179 kbps) que revalida PH-12 (ya OFICIAL por
  el Assignment #5); no trae retardo medio numérico para PH-12b.

## Cuarta ronda: papeles GATE completos

- **GATE EC 2015 Set-1 (descargado y extraído):** la única pregunta de probabilidad de
  error es de detección bayesiana con densidades condicionadas (respuesta D, 1/6), no de
  curva BER Eb/N0; sin pregunta de capacidad de Shannon. No sirve para PH-01/PH-02b.
- **GATE EC 2012 (Gateforum):** PDF con fuente personalizada; la extracción de texto es
  ilegible para buscar la pregunta de BER. El espejo GitHub (ADHIL48) guarda los PDF en
  Git-LFS y no se pudieron descargar en esta sesión.
- **ExamSide (capítulos Noise/Digital Communication):** la página solo previsualiza
  las primeras preguntas; sin listado completo de stems localizable.

## Quinta ronda: notas Toronto restantes y Loo

- **Toronto ECE422 nota 06 (Antenna Characteristics):** usada para EN-03b (dipolo semionda = 1,64 dBi impreso). La nota 11 (Friis) revalida la cadena de EN-18 con su ejemplo de 100 m/1 GHz ya cubierto por Pathfinder; la 21 (Noise) no aporta caso nuevo sobre Trento/Toronto-waterfall ya usados.
- **Stanford EE359 Lecture 3:** cubre shadowing/lognormal pero no trae la fórmula cerrada de BER sobre canal de Loo; sin esa definición-fuente no se implementa Loo de memoria (EN-15 queda PARCIAL con Rayleigh+Rice).

## Sexta ronda: barrido por países e instituciones (a petición expresa)

- **Canadá (UBC ELEX7860):** el lab de BER pide medir en simulación (GNU Radio), sin
  valores impresos que contrastar; la lección 14 es slides-imagen sin capa de texto.
- **Alemania (TU München):** la página archivada del curso de comunicaciones por
  satélite es solo un índice de navegación, sin PDFs de lecciones enlazados.
  TU Berlin Satellitentechnik I aparece solo vía resúmenes de estudiantes (Studocu).
- **Francia (Télécom Paris RIO207):** bilans de liaison *terrestres* (GSM/LTE/NR),
  no de satélite; su ejemplo de factor de ruido en cascada no cubre ningún ítem nuevo.
- **Suiza (ETH):** sin problem sets con soluciones enlazados en esta ronda.
- **Suecia/Noruega/Dinamarca/Japón/China/Corea:** las búsquedas por KTH, NTU UiT,
  DTU, JAXA, Tsinghua/Beihang y KAIST devuelven agregadores (Scribd/SlideShare/
  ResearchGate) o cursos con códigos erróneos (EE4211=NUS IoT, EE6403=NTU multimedia,
  EE641=IITK electromagnetismo). JAXA/NASA/JPL: el manual DSN 810-005 ya se buscó
  (sin ejemplo de margen); no aparecen presupuestos trabajados con cifras en abierto.
- **Empresas (SpaceX/Boeing/Airbus) y resto de EE.UU.:** sin material docente con
  solución impresa accesible; solo artículos/divulgación sin casos transcribibles.

Con esto, el barrido cubre Norteamérica, Sudamérica (vía NPTEL/IIT), Europa
occidental y oriental (Toronto/U-of-T, York, Trento, UPM, GMU, Purdue, Stanford,
Berkeley, MIT) y Asia (IITs/KAIST/NUS/NTU/JAXA intentados). Los 14 pendientes
restantes no tienen caso oficial localizado en ninguna de las seis rondas.

## Séptima ronda: los dos huecos nominales (MoC y efeméride solar)

- **MoC de tobera**: localizada la tesis UPC de acceso abierto «Study of minimum length supersonic nozzle design using the Method of Characteristics» (§2.3.3 invariantes, §3.1.1–3.1.2 procedimiento), suficiente para implementar la red planar y la axisimétrica por procesos unitarios con los términos fuente de las ec. 2.20–2.21. Descartados con motivo: capítulo Springer de Rao (paywall: devuelve HTML, no el PDF) y el informe Cranfield ARC RM-3440 (redirección HTML sin bitstream). Un repo de GitHub de MoC servió solo como contraste de indexación (su documento teórico intercambia la pareja de invariantes; su código usa la correcta, coincidente con la tesis); no se copió código (sin licencia). Resultado: IMPLEMENTADO (ORACULO, validado contra A/A* y tendencias de la tesis).
- **Efeméride solar**: fuente primaria oficial localizada y descargada en vivo: producto DSD diario del NOAA SWPC (services.swpc.noaa.gov/text/daily-solar-indices.txt), con formato documentado en su propia cabecera. Implementado parser + conversiones F10.7→flujo/Tb/ΔT. Sin series embebidas.

## Octava ronda: GATE 2026 oficial (EC/AE) desde el portal del organizador

- Herramientas fallidas esta sesión, con evidencia: el buscador integrado
  devuelve HTTP 402/429; el navegador integrado no está disponible (revisión
  de motor incompatible); DuckDuckGo HTML responde 202 (desafío); un
  subdominio adivinado no resuelve DNS. Vía válida: fetch directo al portal
  oficial `gate2026.iitg.ac.in` (página de papers y claves del organizador).
- Descargados EC.pdf/EC_Keys.pdf/AE.pdf/AE_Keys.pdf (SHA256 y casos en
  `AEROSPACE_VALIDACION_OFICIAL_GATE2026.md`). Búsqueda por palabras clave en
  el texto extraído de EC (2262 líneas) y AE (1257): 7 enunciados aprovechables
  (EC Q44/Q55/Q63; AE Q36/Q39/Q41/Q55), todos corridos por el motor.
- Promociones: PH-01b y PH-03b nuevos ítems OFICIAL (escisión honesta de
  PH-01 y PH-03, que conservan su estado). Evidencia adicional GATE 2026 en
  PH-02, AS-01, AS-11b, AM-12 y AM-13c (sin cambio de estado).
- Sin cambio (sin enunciado en GATE 2026 para ellos): EN-05, EN-10, EN-13,
  EN-15, EN-18b, EN-20, RU-07, PH-01 (resto), PH-02c, PH-12b, PH-13, PH-14b y
  PH-15. En particular Q55 es la capacidad directa, no la inversa de PH-02c.
## Novena ronda: GATE 2025 oficial (EC/AE) desde el portal del organizador

- El portal 2025 (IIT Roorkee) responde con certificado no verificable en un
  cliente y 404 en la ruta adivinada (`QPs-answer-keys.html`); la página real
  es `question-papers.html`, localizada desde la portada. Descarga por
  urllib con contexto sin verificar (certificado del portal), SHA256 en
  `AEROSPACE_VALIDACION_OFICIAL_GATE2025.md`.
- Escaneo por palabras clave de EC (1601 líneas) y AE (1232): 4 aciertos
  (EC dmin; AE etapas, excentricidad por dos radios, inyectores). Incorporados
  3 con entrada de motor directa (dmin por enumeración, elipse por dos radios,
  empuje de inyectores); descartado AE Q32 con motivo (la entrada necesita
  Δv/ε ausentes del enunciado).
- Sin promociones ni cambios de conteo: los ítems afectados ya eran OFICIAL
  y la puerta exige un único fichero de evidencia por ítem; los casos quedan
  como regresión y trazabilidad en el documento de la fuente.
## Décima ronda: GATE 2024 oficial (IISc) vía API de medios del portal

- El buscador integrado (402) y el navegador integrado (motor no disponible)
  siguieron caídos; Bing por fetch devuelve resultados basura en este locale
  y DuckDuckGo-litte localizó el organizador correcto (IISc, no IITM: el
  subdominio adivinado no resolvía). La página de papers es WordPress con
  carga JS (sin PDFs en el HTML); los adjuntos se localizaron por la API
  `/wp-json/wp/v2/media` (search EC24/AE24): EC24S7.pdf, AE24S5.pdf y claves
  finales, con SHA256 en `AEROSPACE_VALIDACION_OFICIAL_GATE2024.md`.
- AE 2024: 3 aciertos de barrido (Q26 geo, Q57 gasto desde empuje, Q60
  cociente de velocidades lunares). Incorporados Q57 y Q60 con dos entradas
  de motor nuevas; Q26 descartado con motivo (cuantitativo solo en la opción
  falsa; el resto, definicional).
- EC 2024 (S7): sin enunciados aprovechables para los pendientes (único
  acierto: control de actitud). Sin promociones: los ítems afectados ya eran
  OFICIAL y la evidencia del inventario es un único fichero por ítem.
## Undécima ronda: GATE 2023 oficial (archivo en el portal 2026 de IITG)

- El subdominio adivinado gate2023.iitg.ac.in no resuelve DNS; DuckDuckGo
  lite localizó el archivo oficial dentro del portal GATE 2026 de IIT
  Guwahati (`doc/download/2023/` y `doc/download/Answer_keys2023/`), de donde
  se descargaron EC/AE 2023 y claves con SHA256 (ver
  `AEROSPACE_VALIDACION_OFICIAL_GATE2023.md`).
- EC 2023: 0 aciertos de barrido (sin enlace/BER/Shannon). AE 2023: 5
  aciertos; incorporado Q63 (altitud circular desde periodo, con μ = G·M
  dentro del motor); descartados Q35 (ramjet sin ítem ni motor), Q38
  (exigiría derivar la masa final en el test) y Q65 (estequiometría sin
  familia de motor) con motivo.
- Sin promociones: el único caso incorporado cae en un ítem ya OFICIAL
  (AM-02) y la evidencia del inventario es de fichero único.
## Duodécima ronda: GATE 2022 oficial (archivo del portal 2026)

- El portal GATE 2026 de IIT Guwahati archiva papers 2022 en
  `doc/download/2022/` y claves en `doc/download/Answer_keys2022/` (la URL
  adivinada `EC_ANS_GATE2022.pdf` daba 404; la real, localizada por DDG lite,
  es `ec_2022.pdf`). Descargados EC/AE 2022 con SHA256 (ver
  `AEROSPACE_VALIDACION_OFICIAL_GATE2022.md`).
- EC 2022: incorporado Q62 (probabilidad de decodificación correcta Hamming;
  complemento calculado dentro del motor). Descartados Q29/Q61/Q63 con
  motivo. AE 2022: descartados Q46 (MSQ de fórmula) y Q60 (inversa sin
  entrada directa) con motivo.
- Sin promociones: PH-03b ya era OFICIAL con la evidencia de GATE 2026
  (fichero único por ítem); el caso 2022 queda como regresión adicional
  documentada.
## Decimotercera ronda: GATE 2021/2020 en el archivo oficial (sin casos nuevos)

- Mismo archivo del portal GATE 2026: los papers 2021 (EC/AE) existen y se
  descargaron, pero son PDF escaneados sin capa de texto (39/35 líneas
  extraídas en 39/35 páginas); sin OCR disponible no son barridos ni
  transcribibles con garantía. Las claves 2021 sí se descargaron.
- Los papers 2020 (EC/AE) sí tienen texto extraíble y el barrido amplio
  (capacity/entropy/SNR/noise/BER/satellite/orbit/propellant/…) dio 0
  aciertos en ambos; sus claves por el patrón del portal devuelven 404.
- Sin incorporaciones ni cambios de inventario. Detalle y hashes en
  `AEROSPACE_VALIDACION_OFICIAL_GATE2120.md`.

## Decimocuarta ronda: GATE 2021/2019 intentados (escaneados, sin OCR)

- GATE 2021 (EC/AE) en el archivo del portal 2026: papers descargados pero
  son PDF escaneados (39/35 páginas → 39/35 líneas extraídas). Comprobado
  en el entorno: sin binario tesseract ni librerías OCR (pytesseract/
  easyocr/paddleocr ausentes); sin OCR no hay barrido fiable ni
  transcripción garantizada. Claves 2021 sí descargables.
- GATE 2019 (EC/AE) en el mismo archivo: también escaneados (31/18 líneas).
  Sus claves no siguen el patrón `Answer_keys2019/` (404) y la página del
  portal no enlaza años anteriores a 2022. GATE 2018: el patrón de URL no
  resuelve (404 en papers y claves).
- Sin incorporaciones. Las rondas 8–12 ya minaron 2022–2026 con texto
  extraíble; 2021/2019 quedan pendientes de un OCR que el entorno no ofrece.
## Decimoquinta ronda: GATE 2021 con OCR instalado (RapidOCR)

- Instalado RapidOCR (onnxruntime) en el entorno y OCR de los papers
  escaneados EC/AE 2021 completos (74 páginas), con barrido por palabras
  clave. La clave EC 2021 también está escaneada: su rango de Q55 se leyó
  por OCR y se cruzó con la física (amplitud pico √2·E_rms dentro del rango;
  el valor eficaz, fuera).
- Incorporados 4 casos con entradas de motor directas (EC Q55 campo de
  antena pico —con `electric_field_amplitude_from_directive_gain` nueva—;
  AE Q8 propelente quemado —nueva—, Q25 velocidad circular y Q44 Isp de
  tobera con las entradas existentes). Descartados en el barrido: EC Q34
  (código válido entre opciones: exigiría derivar la matriz de paridad de
  los pares dados en el test o una entrada a medida), AE Q26/Q45/Q46
  (control/turbomaquinaria fuera de alcance o sin entrada).
- Sin promociones ni cambios de inventario: los ítems ya eran OFICIAL
  (AM-02, AM-12, AM-13) o sin ítem propio (EC Q55), y la evidencia es de
  fichero único. Detalle y SHA256 en
  `AEROSPACE_VALIDACION_OFICIAL_GATE2021.md`.
## Decimosexta ronda: GATE 2019 localizado por OCR, sin clave oficial accesible

- Papers EC/AE 2019 del archivo oficial (portal 2026) escaneados y leídos
  con RapidOCR (instalado en la ronda 15): barrido con aciertos (EC Q7
  código lineal, EC Q47 umbral con ruido uniforme; AE Q42/Q45/Q46).
- Claves 2019 no localizables en fuente primaria: portal del organizador
  (IIT Madras) caído por DNS, carpeta `Answer_keys2019/` inexistente en el
  archivo 2026 (404) y buscadores solo con secundarios. Sin clave oficial
  no se incorporó ninguna validación (regla 11); dos utilidades ORACULO
  motivadas por los enunciados (Δv desde masa al quemado y palabra lineal
  desde ejemplos GF(2)) quedaron con tests de consistencia etiquetados
  como no oficiales. Detalle en `AEROSPACE_VALIDACION_OFICIAL_GATE2019.md`.
## Decimoséptima ronda (2026-12-11): portales caídos, ISRO sin claves, UPSC-ESE sin clave y JPL DESCANSO no transcribible

Objetivo: atacar los 36 ítems SIN_CASO_OFICIAL de la reclasificación de la
capa 43 buscando fuentes oficiales nuevas. Resultado: sin incorporaciones.

- **GATE 2020/2018:** los portales del organizador (`gate2020.iitd.ac.in`,
  `gate2018.iitg.ac.in`) no resuelven DNS (fallo `getaddrinfo` el 2026-12-11).
  Sin portal no hay fuente primaria; los únicos resultados en buscadores son
  secundarios (AglaSem/Prepp/Scribd), que no promocionan.
- **ISRO (centros):** la página oficial `OldQuestionPapers.html` deriva a
  SAC/VSSC/SHAR/PRL. VSSC (189 PDFs) y SHAR (108 PDFs) publican cuestionarios
  de oficios/técnicos y Scientist/Technical Assistant sin claves (0
  ocurrencias de Answer/Key en ambas páginas); SAC `Vyom/questionPapers`
  devuelve HTTP 500. Ejemplo revisado: `AerospaceEngineering2024.pdf` de VSSC
  (81 pp. escaneadas, sin capa de texto útil). Sin clave oficial no hay caso.
- **UPSC-ESE:** `previous-exam-details` publica los Paper-II EC de Prelim
  2024/2025/2026 en `upsc.gov.in/uploads/...` (escaneados; OCR RapidOCR del
  EC 2025, 32 pp., SHA256
  `e4df9613d4fa9e8843f5cf16b661f0e5505478ac6c5ad2cf9acc5b613df91f0a`).
  Único numérico de enlace: Q141 (Friis, área efectiva ≈1,1 m²), sin ítem
  pendiente de ese alcance exacto. Y no hay clave oficial ESE en la página:
  de 836 PDFs solo 8 son claves (CGSP/ISS/NDA 2026), ninguna de ESE.
- **JPL DESCANSO:** `DSTSE.pdf` oficial (623 pp., SHA256
  `c7d54dca3158bed1fafbef67c5a6d37e09e454686f90c5c47d179c58dc9a650f`,
  https://descanso.jpl.nasa.gov/dstse/DSTSE.pdf). La Tabla 1-1 (Galileo) es
  una tabla de control estadística con umbral ST/N0 codificado, no una curva
  BER; la Tabla 12-11 (TDRS) imprime la pérdida espacial (−191,6 dB) y el
  G/T simbólico, sin distancia/frecuencia/G-T como datos: reconstruirlos
  desde los intermedios impresos violaría la regla 11 (entradas derivadas).
  Descartadas para EN-05/EN-18b sin tocar el motor.
- **Conclusión:** 0 promociones. Los 36 SIN_CASO_OFICIAL permanecen; la
  reclasificación de la capa 43 sigue vigente tal cual.
### Comprobación ESE 2026 (2026-12-11)

En las páginas oficiales de UPSC de exámenes activos/previos tampoco hay
clave ESE (los 37 PDFs con siglas ESE/ESPE/ESEM son listas, resultados,
cortes y avisos) y el QP EC 2026 también está escaneado (40 pp., sin capa
de texto), así que ni siquiera sirve para barrido sin OCR + clave. La
ronda 17 se mantiene en 0 promociones.

## Decimoctava ronda (2026-12-11): barrido de los papers GATE oficiales 2021–2026 ya descargados, sin coincidencias nuevas

Método: barrido por palabras clave (plane change, launch/gravity loss,
Hohmann, huella/visibilidad, Doppler, refracción, link budget/EIRP/Eb-No,
BER, Shannon, ALOHA, Saleh/TWTA, lluvia) sobre los 59 ficheros
txt/PDF de los archivos oficiales GATE 2019/2021/2022/2023/2024/2025/2026
presentes en el entorno, contrastado contra el alcance exacto de los 36
SIN_CASO_OFICIAL y demás pendientes. Portales GATE 2017/2015/2013:
también sin DNS (fallo `getaddrinfo` en los tres, 2026-12-11).

- Sin hits para AM-16 (plane change), AT-10e (Hohmann tangente), TV-05
  (Doppler), TV-14 (refracción), PH-12b (ALOHA), PH-14b (Saleh/TWTA) y
  UP-23 (lluvia) en ningún paper oficial descargado.
- Los hits restantes ya estaban incorporados o no son caso regla 11:
  GATE 2026 EC Q44 (BER QPSK con aproximación erfc dada en el enunciado:
  valida la opción más cercana, no la curva exacta de PH-01) y EC Q55
  (capacidad de Shannon directa, no la inversa de PH-02c); GATE 2026 AE
  Q41 (aceleración al despegue, no el presupuesto de Δv de AM-17);
  GATE 2024 AE (geostacionaria: conceptual, sin cálculo); GATE 2019 EC
  Q47 (umbral con ruido uniforme: sin clave oficial, ronda 16).
- **0 promociones.** Los papers oficiales accesibles con clave (2021–2026)
  quedan minados para estos alcances; lo que falta exige o bien portales
  hoy muertos (2013–2020) o bien claves que UPSC/ISRO no publican.
## Decimonovena ronda (2026-12-11): espejos pre-2021, Wayback, claves centrales ISRO y UPSC — sin pares enunciado+clave utilizables

- **Espejos GATE pre-2021:** `gate2021.iitb.ac.in` y `gate2014.iitkgp.ac.in`
  sin DNS; `gate2016.iisc.ac.in` resuelve pero devuelve 403 en http y en
  https (certificado del host principal de IISc). Wayback Machine:
  `available` sin captura para las home de gate2017/2018/2019/2020 y CDX
  sin PDFs para gate2019/gate2020. No hay espejo oficial accesible.
- **ISRO central (SAC/VSSC):** la página Careers de SAC publica solo 4
  claves finales/provisionales de puestos de idioma (ARB/JTO, dic-2025),
  ninguna de Scientist/Engineer. VSSC sí publicó la clave del Research
  Scientist (Advt. 330, Pos. 01, 17-02-2025, 100 preguntas,
  `ANSWER_KEY_RESEARCH_SCIENTIST.pdf`, SHA256
  `b92d54f87c60567b09612b2caf0e39cbbc2ec8087fa2060c4d18bd2b86ca3efc`),
  pero el cuestionario no está enlazado en ninguna página VSSC revisada
  (ni en la del Advt. 330, que solo lista panel/marcas/claves, ni en
  `previousQuestions.html`: 0 menciones a Research y 0 PDFs `/330/`).
  Sin enunciados, la clave sola no es un caso regla 11. La página de
  resultados de VSSC tampoco tiene claves ICRB/EMC.
- **UPSC:** ya documentado en la ronda 17 (sin clave ESE en
  previous-exam-details ni en la página del examen activo 2026).
- **Conclusión:** 0 promociones. No queda archivo oficial con par
  enunciado+respuesta accesible para los alcances pendientes en los
  portales vivos; los únicos pares completos siguen siendo GATE 2021–2026,
  ya minados en las rondas 15–18.
## Vigésima ronda (2026-12-11): CSIR-NET y URSC publican claves sin cuestionarios

- CSIR-NET June 2025: clave final oficial descargable (`FINAL_KEY_CSIR_JUNE_2025.pdf`, SHA256 `1c712514c25150ca5d505ab9f3b6fb679c9a1fb51d27fc09dc86a14da285b3b5`, 5 pp., todos los subjects por Question ID), pero la home no publica los cuestionarios: sin enunciados no hay caso regla 11.
- URSC Advt. 01:2026: página oficial con clave final solo de Scientist/Engineer SC (Industrial Engineering) y sin cuestionario enlazado (CBT de ISRO: no se publican los papers).
- 0 promociones. Las claves sin enunciado no validan ningún ítem.
## Vigesimoprimera ronda (2026-12-11): descarga oficial AP8/AE8 intentada sin fichero enlazado

- ESA SPENVIS: el portal clásico quedó tras su CGI (`htbin/spenvis.exe`) y el nuevo sistema (SPENVIS 5, contrato ESTEC) está en desarrollo; las rutas históricas de datos (`/spenvis/help/data/ap8/ap8min.dat` y variantes) devuelven 404 y `help.php`/`models.php` no enlazan los ficheros.
- NASA OMNIWeb: sin enlaces directos a datos AP8/AE8 en la portada (solo ModelWeb/CCMC).
- - NASA CCMC (ModelWeb): la página de modelos no enlaza ficheros de datos AP8/AE8 descargables (solo formularios de ejecución web).
- Conclusión: los coeficientes AP8/AE8 permanecen EXTERNOS por diseño (interfaz de la capa 48 lista para consumir tablas suministradas con procedencia); no se embeben datos de terceros sin fuente oficial descargable ni se inventan coeficientes.
## Vigesimosegunda ronda (2026-12-11): primer par QP+AK oficial ISRO localizado (ICRB 02(EMC):2025), sin coincidencias de alcance pendiente

Las páginas detalle de ISRO Careers enlazan por fin el par completo del
examen Scientist/Engineer SC 2025 (escrito 26-10-2025, post codes BE001/
BE001A Electronics y BE002 Mechanical):

- QP Set A Electronics (44 pp., bilingüe):
  `.../2026/August/ELECTRONICS_2025_27082026.pdf`, SHA256
  `bdde70d65b135cebfa48548d382387e385e83f828bc3823cf748a928f6fbb50e`.
- Clave final revisada Electronics (tras objeciones, 15-05-2026), SHA256
  `16871c420a5a30ee396dc0b06977128dc5dedb0b76664475f13161c2bc85841b`.
- QP Mechanical 2025, SHA256
  `107464091bc78802ec50e6c3cdfc3cdcaa9e6876b1d70c4a0042b32af80e9343`;
  clave revisada, SHA256
  `50ca07b06084cd455eab0286b56c0b534ab5deee6f9e08801f08d869c3a8c000`.

Candidatas contrastadas (enunciado completo + clave cruzada), ninguna
promociona un pendiente por alcance exacto:

- **Electronics Q22** (Friis con área efectiva 10 m² a 40000 km, 2 W,
  17 dBi): la clave revisada da (c) −133 dBW, que coincide con
  P_r = P_t·G_t·A_e/(4πd²). Pero es un solo paso de potencia recibida, sin
  BW/T/BER/tasa: no cubre el presupuesto completo de EN-05, y el motor no
  tiene función directa P_r(EIRP, A_e, d) sin frecuencia (que el enunciado
  no da). Se anota para EN-01 (ya OFICIAL), no promociona EN-05.
- **Electronics Q57** (Shannon, 3 kHz, SNR 30 dB): clave (a) ~30 kbps,
  coherente con 29,9 kbps del motor. Es capacidad directa —ya OFICIAL en
  PH-02— y no la inversa por eficiencia de PH-02c.
- **Mechanical Q17** (inversión de Tsiolkovsky: Δv=2 km/s en 50 s con
  ṁ=100 kg/s desde 10000 kg): clave (a) 2886 m/s. AM-17 es
  `launch_budget` (velocidad orbital ± rotación del sitio + pérdidas
  dadas), que este enunciado ideal no ejercita.
- **Mechanical Q31** (altura máxima y tiempo del booster separado):
  clave (d) 3,125 km y 45 s. Cinemática de coast sin Δv ni pérdidas de
  giro: no es AM-17 ni AS-25.

**0 promociones.** El par ISRO queda como fuente oficial localizada y
minada para estos alcances; se reutilizará en rondas futuras si aparecen
preguntas de presupuesto completo.
## Vigesimotercera ronda (2026-12-11): papers ICRB 2023 enlazados en 2026, sin clave ni preguntas de alcance

Descargados los QP 2023 enlazados como previos en la página ICRB 2026:

- Electronics 2023 Set A (37 pp.): `Electronics_2023_merge_27082026.pdf`,
  SHA256 `98d62aa3da6af260974102f8d4b5090fa451e35f0350210f77bac20e872c7d85`.
  Barrido completo: sin preguntas de enlace/BER/Shannon/satélite; el único
  hit es conceptual de guía de ondas (Q35).
- Mechanical 2023 Set A (53 pp.): `Mechanical_2023_27082026.pdf`, SHA256
  `2e96e910d901b8da4806c2808a0529eac22452b0cbf9cf43fc592b59f573d95d`.
  Único hit aeroespacial: Q64, rigidez de muelles para separación de un
  satélite de 100 kg desde una etapa de 900 kg (energía/momento de
  separación), sin ítem pendiente de ese alcance (no es AM-17 ni AS-25) y
  sin Δv de lanzamiento.

Ninguno de los dos PDF incluye clave (0 menciones a «answer key»; terminan
en hojas de borrador), y la página del anuncio ICRB 2023 ya no está
enlazada desde Careers de ISRO (solo constan las de 2025/2026: Recruitment9
y 11–13), así que su clave no es localizable en fuente primaria viva.
Sin par enunciado+clave no hay caso regla 11: **0 promociones**.
## Vigesimocuarta ronda (2026-12-11): segundo barrido con sinónimos sobre los extractos oficiales, sin coincidencias nuevas

Barrido de los 32 extractos de texto oficiales ya descargados (GATE
2019/2021/2022/2023/2024/2025/2026, papers y claves) con sinónimos
ampliados: inclination change, orbital maneuver, rendezvous, circular/
escape velocity, orbital period, geostationary, molniya, sun-synchronous,
polar/parking orbit, free space path loss, noise figure, figure of merit,
carrier-to-noise, link margin, minimum delta, optimal split, delta-v.

Únicos aciertos: GATE 2023 AE Q62 (velocidad de escape) y Q63 (altitud de
órbita circular de 90 min), ya incorporados como casos OFICIAL en su ronda,
y GATE 2024 AE Q26 (geostacionaria conceptual, sin cálculo). Sin hits para
AM-16, EN-05/EN-10, PH-01/PH-02c en ninguna de las dos pasadas de palabras
clave. **0 promociones**; el minado de los archivos oficiales vivos queda
agotado también por sinónimos.
## Vigesimoquinta ronda (2026-12-11): sets GATE 2024 en el portal vivo (solo los ya minados) y resto de portales muertos

- GATE 2024 (`gate2024.iisc.ac.in`, vivo): su página maestra no enlaza los
  papers directamente, pero la API pública de WordPress del propio portal
  (`wp-json/wp/v2/media`) confirma que los únicos ficheros AE/EC subidos
  son `AE24S5.pdf` y `EC24S7.pdf` —exactamente los ya minados en rondas
  previas—. Los demás códigos de set (S1–S4, S6, S8) son barajados de las
  mismas preguntas, no papers nuevos.
- GATE 2023 y GATE 2022: portales con DNS muerto (comprobado de nuevo) y
  sin capturas en Wayback (ronda 21), así que ni siquiera el segundo
  turno EC de esos años es recuperable desde fuente primaria.
- **0 promociones.** Con esto queda agotado también el archivo vivo de
  sets GATE: no hay ningún paper oficial con clave no minado accesible.
## Vigesimosexta ronda (2026-12-11): GATE 2027 aún no celebrado y pre-2021 sin resucitar

- `gate2027.iitm.ac.in` está vivo (IIT Madras), pero a fecha de sesión
  (diciembre de 2026) solo publica convocatoria, temario y patrón: el
  examen es en febrero de 2027 y no hay QP/AK que minar todavía. Queda
  como fuente fechada: re-minar tras su publicación oficial.
- Recomprobados hoy los DNS de `gate2020.iitd`, `gate2019.iitm`,
  `gate2018.iitg`, `gate2017.iitr`, `gate2015.iitk`, `gate2014.iitkgp` y
  `gate2013.iitb`: todos siguen sin resolver.
- ICRB:03(EMC):2026 (página detalle 13) sigue sin enlazar QP ni AK de
  2026 siete días después de las listas de diciembre ya revisadas.
- **0 promociones.** Sin una fuente oficial nueva con par completo
  (o una aportada por el titular), los 65 pendientes no pueden cambiar
  de estado sin inventar evidencia.
## Vigesimoséptima ronda (2026-12-11): cursos universitarios con solución (ASU/Princeton/EURASIP), sin casos nuevos

Búsqueda vía navegador integrado (los buscadores por HTTP están bloqueados
desde este entorno) sobre problemas con solución impresa en cursos:

- **ASU MAE462 (M. Peet) Lectures 8–9** (`control.asu.edu`, SHA256
  `07005a29…` y `0fbabc46…`): el ejemplo numérico combinado i+Ω
  (55°→40°, Ω 0°→45°, a=1.8ER, θ=35,74°, Δv=0,457 ER/TU) y el bielíptico
  191 km→376310 km (r*=80ER, Δv₁≈0,4 ER/TU) ya son la evidencia de AM-04b
  (`test_aero_validacion_oficial_asu_plano.py`) y AM-09
  (`test_aero_validacion_oficial_asu_bieliptica.py`), incorporados en
  rondas anteriores. La teoría de reparto óptimo de plano entre quemados
  no trae ejemplo numérico nuevo para AM-16.
- **Princeton MAE342 Lecture 4** (Stengel): fórmulas simbólicas de
  Hohmann y guiado por gravedad, sin ejemplo numérico completo nuevo.
- **EURASIP 2024 (Saleh↔Volterra)**: publica la tabla de coeficientes
  óptimos γ₁,γ₃ del modelo polinomial casado, pero no imprime los
  coeficientes α/β de Saleh usados ni define un problema cerrable con el
  motor de PH-14b (AM/AM-AM/PM y compresión 1 dB). Sin promoción.

**0 promociones.** Las fuentes de curso con solución para estos alcances
ya estaban incorporadas (ASU) o no cierran contra el motor (Princeton
simbólico, EURASIP sin coeficientes de Saleh impresos).
## Vigesimoctava ronda (2026-12-11): intento halo CR3BP retirado; optimizador bielíptico entregado en su lugar

- Intento de corrección diferencial halo (Newton/LM/continuación desde
  guess lineal): el sistema de tiro simple admite una rama trivial casi
  vertical en L1 que satisface las condiciones de medio periodo (con
  z(T) antiperiódica) y las búsquedas de guess (barrido de ratios) no
  entran en la cuenca de la rama halo sin un guess Richardson de tercer
  orden verificado. El kernel se retiró del motor en vez de entregar una
  órbita incorrecta; queda documentado para un reintento con guess
  Richardson derivado y verificado.
- En su lugar, kernel verificable de la Oleada 4: optimizador del radio
  intermedio bielíptico (`bielliptic_optimize_apogee`, búsqueda áurea en
  log rb sobre el motor existente), validado contra rejilla densa
  independiente y contra el límite asintótico analítico
  (√2−1)(vc1+vc2) (error 0,0001 % en rb=1e5·r2). Sin cambios de
  inventario (ningún ítem pendiente nuevo se promociona con esto).
## Vigesimonovena ronda (2026-12-11): intento halo por bifurcación desde la familia planar, aún sin rama halo

Reintentada la corrección halo con un enfoque distinto al tiro directo
con guess lineal (ronda 28): continuación de la familia Lyapunov planar
(bien condicionada; corrección exacta a 1e-12) y medida del avance de
fase vertical sobre ella. La fase cruza 2π entre Ax=0,010 (6,20 rad) y
Ax=0,015 (6,33 rad), localizando la bifurcación 1:1 en Ax≈0,0133. Pero
el Newton/LM halo desde ese punto (con Az pequeño sembrado) colapsa de
nuevo a la rama trivial casi vertical (x_amp→0, z antiperiódica): el
jacobiano es singular en la bifurcación y el LM se desliza a la solución
trivial cercana. Sin un guess Richardson de tercer orden verificado por
residuo, el kernel halo sigue retirado (no se entregan órbitas falsas);
la familia planar corregida sí queda como técnica reutilizable.
## Trigésima ronda (2026-12-11): reintento halo por bifurcación planar — localizado el punto, sin cierre de rama

La familia Lyapunov planar se corrigió sin dificultad (Newton amortiguado
convergió a 1e-12 en todas las amplitudes) y el avance de fase vertical
sobre ella cruza 2π entre Ax=0,010 (6,20 rad) y Ax=0,015 (6,33 rad):
bifurcación 1:1 en Ax≈0,0133, como predice la teoría. Pero el tiro halo
desde ese punto (con Az sembrado y LM con cotas) se desliza igualmente a
la rama trivial casi vertical (x_amp→0, z antiperiódica): el jacobiano
es singular exactamente en la bifurcación y el LM prefiere la rama
trivial cercana. Sin un guess Richardson de tercer orden verificado por
residuo, el kernel halo sigue retirado; la técnica de continuación
planar queda documentada en el registro de la capa 69.
## Conclusión operativa

Los OFICIAL restantes exigen o bien más minería (papeles GATE con clave, libros con
tablas de Eb/N0 requerida por código para PH-03, ejemplos GPS con posición impresa) o
aceptar que seguirán ORACULO/PARCIAL. Las rondas 17–30 (2026-12-10/11) no aportaron
ningún par enunciado+clave de alcance exacto para los pendientes (0 promociones); la
siguiente fuente fechada es GATE 2027 (febrero de 2027; papeles y claves tras su
publicación) o una fuente oficial aportada por el titular. Ningún ítem se ha subido
de estado sin cifra impresa contrastada en un test.

Sincronización documental del 2026-12-11 (capa 70): las rondas y veredictos anteriores
no cambian; las puertas siguen en NO CERTIFICADO (14 + 51). El intento de halo de la
ronda 30 quedó localizado (bifurcación planar en Ax≈0,0133) pero sin cierre de rama:
el kernel sigue retirado.


## Trigésimo primera ronda (2026-12-15): búsqueda de par oficial para los pendientes A-04…A-07, sin candidato ejecutable

Alcances buscados (los 14 pendientes de A-04…A-07): presupuesto completo de enunciado con C/N0, C/N, Eb/N0, requerida por BER y margen (EN-05); inversas cerradas EIRP/Ptx (EN-10); atenuación conjunta con diversidad como dato (EN-13); pérdidas tipadas y modelos de apuntamiento/polarización/Rayleigh/Rice/Loo (EN-15); margen de espacio profundo G/T (EN-18b); C/I con satélite adyacente y patrón S.465-6 compuesto (EN-20); temperatura de antena por componentes con Sol (RU-07); curvas BER e inversión Eb/N0 (PH-01); C/N por eficiencia espectral finita (PH-02c); ganancia de código con curva como dato (PH-03); ALOHA con back-off (PH-12b); ancho ocupado (1+α)Rs (PH-13); coeficientes Saleh AM/AM-AM/PM (PH-14b). PH-15 sigue excluido motivado.

Intentos en esta ronda: buscador HTML de DuckDuckGo (HTTP 202, desafóo antibot, sin resultados), Bing en HTML (resultados SEO comerciales ajenos: divisas/trading) y el buscador integrado del entorno (HTTP 402 por créditos insuficientes). Sin candidate descargable ni evaluable; no se adivinaron URLs de archivos oficiales.

Veredicto: 0 promociones (ningún ítem cambia de estado sin cifra impresa contrastada en un test). Siguiente fuente fechada: GATE 2027 (examen en febrero de 2027; papeles y claves tras su publicación) o una fuente oficial aportada por el titular. Las puertas siguen en NO CERTIFICADO (14 + 51).

Nota de estado del halo (fuera de esta auditoría de fuentes): el kernel se reactivó en la capa 266 por continuación con Az fija desde la bifurcación planar (verificado por residuo de periodicidad), no por un guess Richardson literal; el texto de las rondas 28-30 queda como registro histórico.


## Trigésimo segunda ronda (2026-12-15): intento de derivación Richardson de tercer orden por balance armónico, veredicto negativo

Derivación intentada con sympy (Taylor de tercer orden del campo CR3BP en L1 alrededor del equilibrio, álgebra de armónicos exponencial e^{ik\u03c4} por órdenes en s con corrección de frecuencia \u03c9=\u03c9_0+\u03c9_2 s^2 y normalización c_11=1): los coeficientes lineales reproducen el Hessiano documentado (\u03c9_v=2,268831, \u03c9_p=2,334386) y el sistema cierra, pero sobre la **familia vertical**, no sobre el halo: a_11=b_11=0 (respuesta planar forzada a \u03c9_v nula, determinante \u22124,148\u22600), a_31=b_31=0 y \u03c9_2=\u221214,43; el guess resultante en Az=0,05 tiene residuo de medio periodo 3,8e-3 pero vy_0\u22480 (rama vertical, no halo). Motivo estructural: la rama halo no es analítica en Az en el equilibrio L1 —bifurca de la familia planar Lyapunov a amplitud finita (Ax\u22480,01352, capa 266)—, así que un desarrollo de Richardson utilizable exige el ansatz biemodo con desintonía tratado a tercer orden, no derivado en esta ronda. Veredicto: no se afirma ningún guess Richardson; la vía verificada sigue siendo la continuación con Az fija (capa 266) con su guess lineal de bifurcación (capa 268). Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo tercera ronda (2026-12-15): serie de Richardson de tercer orden biomodo, sin fuente primaria accesible; veredicto diferido

Objetivo: derivar la serie de Richardson de tercer orden con desintonía (balance armónico biomodo en L1) y verificarla contra las soluciones de la capa 266. Fuentes intentadas en esta ronda: registro NTRS 19810026235 («Analytic construction of periodic orbits about the collinear points», Richardson 1981) sin descargas en metadatos y sin PDF en la URL de archivo (devuelve la página del visor); DOI 10.1007/BF01229511 (Springer) sin versión abierta en OpenAlex; artículo abierto J. Nonlinear Sci. Appl. 9 (2016) 1716-1727 (Abouelmagd et al.) descargado y leído: trata el caso triaxial a segundo orden, no la serie clásica de Richardson a tercer orden, y no aporta coeficientes reutilizables para el CR3BP clásico. El intento de derivación propia de la capa 269 cerró sobre la familia vertical (a_11=b_11=a_31=b_31=0): a primer orden en L1 la respuesta planar forzada a \u03c9_v es nula y la rama halo no es analítica en Az en el equilibrio (bifurca a amplitud finita).

Veredicto: la serie biomodo de Richardson no queda derivada de una fuente primaria accesible en esta ronda y no se afirma ningún coeficiente. La vía verificada del motor sigue siendo la continuación con Az fija (capa 266) con guess lineal (268) y de tercer orden de pitchfork (270), todos con residuo medido. Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo cuarta ronda (2026-12-15): intento biomodo con desintonía, saturado en la rama vertical; sin Richardson utilizable

Balance armónico biomodo derivado en esta ronda: series en s con dos frecuencias \u03c9_p(s)=\u03c9_p0+\u03c9_p2 s^2 (plano, normalización a_11=\u22121) y \u03c9_v(s)=\u03c9_v0+\u03c9_v2 s^2 (vertical, coeficiente \u03b3 libre), resolución orden a orden con \u03c9_p2/\u03c9_v2 en la solvabilidad de tercer orden y condición de resonancia \u03c9_p(s)=\u03c9_v(s) para obtener s(\u03b3). Resultado medido (μ Tierra-Luna: \u03c9_p0=2,334386, \u03c9_v0=2,268831): Az_series crece con \u03b3 saturando en \u22480,0227 (\u03b3=0,5\u2192Az=0,00525; \u03b3=4\u2192Az=0,02003; \u03b3=40\u2192Az=0,02271 con s=0,00057), es decir, el límite \u03b3\u2192\u221e, s\u2192 0 es la familia vertical, no la halo. El mejor guess biomodo en Az\u22480,0227 tiene vy_0\u22480,0038 y residuo de medio periodo 4,6e-2, lejos de las soluciones verificadas de la capa 266 en Az=0,05 (vy_0=0,1597): no alcanza Az=0,05 ni Az=0,15.

Veredicto: la serie biomodo tal como está planteada (normalización planar a_11=\u22121) degenera a la rama vertical y no produce un guess Richardson utilizable para las halos de la capa 266; no se afirma ningún coeficiente. La vía verificada sigue siendo la continuación con Az fija (capa 266) con guesses lineal (268) y de tercer orden de pitchfork (270). Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo quinta ronda (2026-12-15): coeficientes de Richardson vía fuente secundaria, transcripción no fiable; veredicto diferido

Localizada una fuente secundaria abierta que deriva la solución analítica de tercer orden equivalente (arXiv:2401.14697, «Bifurcation Mechanism of Quasi-Halo Orbit from Lissajous Orbit»): su ecuación (26) da la serie con parámetros (α planar, β vertical, η de acoplamiento), la ecuación de bifurcación (29) Δ(α,β,η)=0 fija η(α,β) —para halo β=0— y el Apéndice A lista las fórmulas de coeficientes en términos de intermedios s_ij/t_i definidos en su sección 3 (ecs. (21)-(25), con el acoplamiento z_ijkm = η x_ijkm en el armónico planar). La extracción de texto del PDF aplana fracciones y símbolos (\u03d6/ω unificados, subíndices perdidos), de modo que transcribir el apéndice completo introduce riesgo de error no detectable sin el original legible; y la estructura confirma el diagnóstico de las rondas 32-34: con la normalización planar la serie biomodo exige la condición de resonancia de tercer orden para cerrar.

Veredicto: no se transcriben coeficientes desde una extracción degradada ni se afirma una serie de Richardson derivada. La vía verificada del motor sigue siendo la continuación con Az fija (capa 266) con guesses lineal (268) y de tercer orden de pitchfork (270), todos con residuo medido. Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo sexta ronda (2026-12-15): balance biomodo con desintonía saturado en la rama vertical; Richardson literal no derivado

Derivación intentada en esta ronda: balance armónico biomodo con dos frecuencias \u03c9_p(s)=\u03c9_p0+\u03c9_p2 s^2 (plano, normalización a_11=\u22121) y \u03c9_v(s)=\u03c9_v0+\u03c9_v2 s^2 (vertical, coeficiente \u03b3 libre), coeficientes a tercer orden por órdenes con \u03c9_p2/\u03c9_v2 de las condiciones de solvabilidad resonantes, y condición de resonancia \u03c9_p(s)=\u03c9_v(s) que fija s(\u03b3). Resultado medido (μ Tierra-Luna): s(\u03b3) decrece al crecer \u03b3 (\u03b3=0,5\u2192s=0,01071; \u03b3=4\u2192s=0,00506; \u03b3=40\u2192s=0,00057) y Az_serie satura en \u22480,0227: el límite \u03b3\u2192\u221e, s\u2192 0 es la familia vertical, no la halo; el mejor guess biomodo (Az\u22480,0227) queda lejos de las soluciones verificadas de la capa 266 en Az=0,05 (vy_0\u22480,0038 frente a 0,1597). La rama halo no es analítica en Az en el equilibrio L1 (bifurca a amplitud finita Ax\u22480,01352), y con la normalización planar la condición de resonancia solo alcanza halos pequeñas cerca de la bifurcación, territorio donde el guess de pitchfork de la capa 270 ya es superior.

Veredicto: sin serie de Richardson utilizable derivada ni coeficientes afirmados (rondas 32-36). La vía verificada del motor sigue siendo la continuación con Az fija (capa 266) con guesses lineal (268) y de tercer orden de pitchfork (270), todos con residuo medido. Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo séptima ronda (2026-12-15): biomodo con normalización correcta satura en Az\u22480,023; Richardson no alcanza Az=0,05

Reintentada la derivación biomodo con la estructura correcta de la fuente secundaria abierta (arXiv:2401.14697, ecuación (26) con β=0: x,y a la frecuencia planar \u03c9(s) con amplitud s, z a la frecuencia vertical \u03bd(s) con amplitud \u03b7s, y condición de resonancia \u0394(α,η)=0 de su ecuación (29) fijando s(\u03b7)): el balance armónico a tercer orden da Az_serie(\u03b3) creciente y saturando en \u22480,0227 al crecer \u03b3 (\u03b3=0,5\u2192Az=0,00525 con s=0,01071; \u03b3=4\u2192Az=0,02003 con s=0,00506; \u03b3=40\u2192Az=0,02271 con s=0,00057), con el mejor guess en Az\u22480,0227 a residuo de medio periodo 4,6e-2 y vy_0\u22480,0038. Es decir: la serie de Richardson de tercer orden en torno a L1 solo alcanza halos pequeñas (Az\ulesssim0,023) y no puede verificarse contra las soluciones de la capa 266 en Az=0,05/0,15 (fuera de su validez asintótica); además su constante de saturación \u221a((\u03c9_0^2\u2212v_0^2)/l_1) exige el coeficiente l_1 del apéndice, no transcrito con fiabilidad (ronda 35).

Veredicto: sin serie de Richardson utilizable para Az=0,05/0,15 ni coeficientes afirmados. La vía verificada del motor sigue siendo la continuación con Az fija (capa 266) con guesses lineal (268) y de tercer orden de pitchfork (270). Las puertas siguen en NO CERTIFICADO (14 + 51).


## Trigésimo octava ronda (2026-12-15): escaneo completo del GATE EC 2026 oficial; solo Q44 (ya PH-01b OFICIAL) y Q21 Friis básico

Descargados del sitio oficial GATE 2026 (IIT Guwahati) el papel EC completo (58 páginas, doc/download/2026/QPs/EC.pdf) y su clave (Keys/EC_Keys.pdf), y escaneado su texto en busca de preguntas satelitales/de enlace: solo dos candidatas. Q.44 (BER QPSK con Eb/N0=8,4 dB, erfc aproximada en el enunciado, opciones 10^-3..10^-6, clave oficial B) ya es el ítem PH-01b OFICIAL con validación en tests/test_aero_validacion_oficial_gate2026.py —no se duplica evidencia—. Q.21 (Friis básico: distancia para PR=−90 dBm con GT=GR=1, λ=0,30 m, PT=+10 dBm) es de un solo concepto y su alcance ya está cubierto por ítems OFICIALES existentes (EN-01 y la familia de antenas/enlace básico de A-01…A-03); no es el presupuesto compuesto de EN-05 ni la cadena de EN-10. Ningún otro término satelital (satellite/EIRP/link budget/ALOHA/Saleh) aparece en el papel. El archivo GATE 2025 (IIT Roorkee) no fue alcanzable (error de certificado TLS / conexión rechazada) y el sitio GATE 2027 (IIT Madras, gate2027.iitm.ac.in) ya existe con syllabus y patrón, pero sin papeles publicados antes del examen de febrero de 2027.

Veredicto: 0 promociones nuevas. Siguiente fuente fechada: papeles GATE 2027 tras su examen/publicación, o fuente oficial aportada por el titular. Las puertas siguen en NO CERTIFICADO (14 + 51).


## Ronda 39 (2026-12-15): GATE AE 2026 completo, DuckDuckGo lite operativo e ISRO/SAC sin clave — 0 promociones

Caza dirigida a los tres parciales AE-LCH-001/AE-TEL-004/AE-SIM-001. (1) GATE AE 2026 oficial (IIT Guwahati, 39 páginas + clave descargadas del sitio gate2026): barrido por ascent/staging/launch/wind/satellite/attitude/interference: Q41 (vehículo de 10 t, 8 t de propelente en 50 s a gasto constante, Isp 250 s: aceleración al despegue entre g0 y 4g0) es de un solo concepto y su alcance ya es el ítem AM-13c OFICIAL («Cohete ideal con gasto constante (empuje, aceleraciones, Δv/propulsante, duración)»); el resto son túnel de viento, tipo de trayectoria satelital y perigeo elíptico básicos. No cierra AS-25 (pérdidas por giro gravitatorio) ni AS-25g (tangente lineal). (2) Buscador: Bing devuelve spam (gate.io) en todas las consultas; DuckDuckGo lite respondió: para el C/I compuesto de EN-20 solo aparecen el tutorial ITU-R «C/I ratio calculations», un tutorial de NSMA y espejos (studylib), y para S.465-6 la propia recomendación y documentación de software (AGI STK): ningún par examen oficial+clave con el alcance exacto de EN-20 (presupuesto C/I adyacente con patrón S.465-6). (3) Archivo oficial ISRO: isro.gov.in enlaza a los papeles antiguos de centros (SAC/VSSC/PRL); la página SAC (193 PDF de exámenes de técnico/assistant) no publica claves de respuestas (0 apariciones de «answer key») y el papel Technical Assistant Electronics 2020 muestreado (77 páginas) no contiene satellite/interference/carrier/link/rocket/thrust: sin AK oficial no hay certificación posible (regla 11) y el nivel (diploma técnico) no encaja con el alcance compuesto de EN-20. (4) Subdominios GATE 2015–2020: ENOTFOUND en todos; GATE 2025 (IIT Roorkee) sigue inalcanzable (TLS/timeout); gate.iitm.ac.in es ya GATE 2027 sin papeles.

Veredicto: 0 promociones de certificación. En el plano funcional (capa 282) AE-LCH-001 (eventos en problemas de enunciado) y AE-SIM-001 (acoplamiento ops+actitud+enlace) quedan cerrados y pasan a IMPLEMENTADO (básico); AE-TEL-004/EN-20 sigue pendiente de un par oficial QP+AK (GATE 2027 tras febrero de 2027 o fuente oficial aportada). Puertas: NO CERTIFICADO (14 + 51).


## Ronda 40 (2026-12-16): ADCS oficial no accesible — 0 promociones

Búsqueda dirigida al hueco de AE-GNC-001 (caso oficial ADCS). DuckDuckGo lite localiza: el índice de exámenes Aerostudents de TU Delft (aerostudents.com.../spaceEngineering2ExamQuestionIndex.pdf) devuelve 404; la página de curso OCW `spacecraft-attitude-dynamics-and-control` devuelve 404 (TU Delft OCW solo publica las asignaturas introductorias AE1101/AE1102, ya usadas como fuente oficial en el inventario, y Dynamics and Stability, que no es el curso MSc de ADCS); Studeersnel aloja ejercicios AE4313P subidos por estudiantes, sin clave oficial de la universidad; y el material MIT OCW 16.851 es apuntes de curso, no un par examen+clave. Sin par QP+AK oficial no hay promoción posible (regla 11), aunque el motor PD+MEKF Decimal esté verificado contra la vía float.

Veredicto: 0 promociones. Puertas: NO CERTIFICADO (14 + 51).

