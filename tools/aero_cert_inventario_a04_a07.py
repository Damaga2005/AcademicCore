# SPDX-License-Identifier: MIT
"""Inventario canónico de certificación de A-04, A-05, A-06 y A-07 (AerospaceLab).

Cada ítem: (id, familia, alcance, estado, evidencia). Los estados son los mismos que en
``tools/aero_cert_inventario.py`` (A-01/A-02/A-03): ``OFICIAL`` solo con examen, libro, clave
de respuestas o norma con solución impresa resuelto por el motor y coincidente (regla 11);
``PUBLICADA`` es fuente publicada no oficial; ``ORACULO`` es evidencia independiente sin caso
oficial; ``PARCIAL`` es que el test aporta un dato derivado o solo una parte del alcance tiene
caso; ``HUECO`` es no implementado; ``NA`` no es validable por la regla 11 (arquitectura,
presentación) y lleva motivo.

Alcance: el de ``COVERAGE_CATALOG.md`` §A-04…§A-07 más las lagunas declaradas en la spec
(``AEROSPACE_LAB.md`` §1.4 y §2.8, L13…L26) que caen en estas familias. Los patrones de antena
(S.580, S.465, Apéndice 8) y la propagación UIT ya están inventariados en A-03: aquí solo se
cita el presupuesto de interferencia que los consumiría (EN-20), sin duplicar ítems.

Criterio NPTEL (única fuente oficial de A-04…A-07 salvo PH-03): respuesta de opción múltiple
aceptada, coincidente si la opción más cercana al valor del motor es la aceptada y la
desviación relativa es ≤ 5 % (enteros: igualdad). Es más débil que una tolerancia fina:
valida la opción, no los decimales. Ya se aplicó así en A-02 (TV-04b, TV-23).

La puerta (``tools/aero_cert_gate_a04_a07.py``) falla mientras haya ítems que no sean OFICIAL
o NA. Este fichero solo se cambia con evidencia: un ítem sube a OFICIAL cuando su test de
validación oficial existe y pasa (la puerta comprueba que el fichero citado exista).
"""

from __future__ import annotations

ESTADOS = ("OFICIAL", "PUBLICADA", "ORACULO", "PARCIAL", "HUECO", "NA")

ENL = "tests/test_aero_enlace_nptel.py"       # NPTEL noc17-ec14, semanas 3-8 (enlaces)
DIA = "tests/test_aero_diagrama_enlace.py"    # mismos ejercicios NPTEL como diagrama
F8 = "tests/test_f8p5_satcom.py"              # dominio/identidades F8-P5, sin caso oficial

ITEMS = [
    # ---------------------------------------------------------------- A-04 balance de enlace
    ("EN-01", "A-04", "PIRE en contorno y desde apertura efectiva", "OFICIAL", ENL),
    ("EN-02", "A-04", "Diámetro de antena transmisora desde el balance (NPTEL S3-P9)", "OFICIAL", ENL),
    ("EN-03", "A-04", "Ganancia desde apertura/diámetro y eficiencia (Toronto/Sklar: 51.6 y 35.1 dBi impresas "
     "para parábolas de 20 ft y 3 ft al 55.1 % a 8 GHz)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_linkbudget.py"),
    ("EN-03b", "A-04", "Conversión dBi<->dBd (referencia dipolo semionda = 1.64 dBi impresa, "
     "Toronto ECE422 nota 06)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_dbd.py"),
    ("EN-03c", "A-04", "Ancho de haz aproximado 70·lambda/D (EEEN 566 virtual lab: D=1 m a 10 GHz "
     "-> 2.1° impreso)", "OFICIAL",
     "tests/test_aero_validacion_oficial_elimu_eeen566.py"),
    ("EN-04", "A-04", "Pérdida en espacio libre y potencia recibida (primitivas, dentro de S3-P6)",
     "OFICIAL", ENL),
    ("EN-05", "A-04", "Cadena genérica LinkLeg/forward_budget y presupuesto completo de enunciado "
     "(statement_link_budget): C/N0, C/N, Eb/N0, requerida por BER y margen", "ORACULO",
     "tests de dominio F8-P5 y tests/test_aero_enlace_extendido.py (oráculo float con inversión BER por erfc); sin caso oficial directo"),
    ("EN-05b", "A-04", "Presupuesto por G/T desde componentes de enunciado: Toronto/Sklar Tabla 2 "
     "(margen C/N) y UPM cubesat (margen Eb/N0, polarización lineal-circular)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_linkbudget.py"),
    ("EN-06", "A-04", "Margen de subida desde el enunciado (NPTEL S3-P6)", "OFICIAL", ENL),
    ("EN-07", "A-04", "G/T: primitiva Grx-10·log10(Tsys) y por comparación de baliza (NPTEL S4-P4)",
     "OFICIAL", ENL),
    ("EN-08", "A-04", "Ganancia de estación terrena para saturar el transpondedor (SFD, NPTEL S4-P2)",
     "OFICIAL", ENL),
    ("EN-09", "A-04", "C/N0 total del transpondedor transparente con IBO/OBO (NPTEL S4-P7)", "OFICIAL", ENL),
    ("EN-10", "A-04", "Inversas cerradas: EIRP requerida (cadena y para C/N0 desde distancia/frecuencia), "
     "Ptx mínima, Rb máxima de módem y de Shannon", "ORACULO",
     "tests de dominio F8-P5 y tests/test_aero_enlace_extendido.py (inversa de PIRE con oráculo float); sin caso oficial de satélite"),
    ("EN-11", "A-04", "C/I total y SNR con interferentes (n-1) (NPTEL S4-P5, S4-P6)", "OFICIAL", ENL),
    ("EN-12", "A-04", "Reparto de potencia entre portadoras VSAT y acoplador (NPTEL S5-P4, S5-P9)",
     "OFICIAL", ENL),
    ("EN-13", "A-04", "Atenuación conjunta con diversidad (la ganancia de diversidad entra como dato; "
     "el cálculo desde lat/lon es A-03 UP-07)", "PARCIAL",
     "tests/test_aero_enlace_nptel.py (S5-P7: resta trivial con el dato oficial de S5-P1)"),
    ("EN-14", "A-04", "Atenuación por lluvia uniforme simplificada de enunciado (NPTEL S4-P3; "
     "modelo declarado, no es P.618)", "OFICIAL", ENL),
    ("EN-15", "A-04", "Pérdidas misceláneas tipadas sumadas (LossEntry) y modelos de apuntamiento "
     "(parabólica 12·(θ/θ_3dB)²), de polarización lineal ideal (cos²φ), de multicamino Rayleigh "
     "(margen/outage), BER media Rice (Craig+MGF) y BER media Loo (modelo declarado, shadowing lognormal)", "PARCIAL",
     "tests/test_f8p5_satcom.py (suma y límites) y tests/test_aero_perdidas_apunt_polariz.py "
     "(puntos de definición 3/12 dB, oráculo float, cruzadas UNSUPPORTED); sin caso oficial"),
    ("EN-16", "A-04", "TCP sobre satélite: arranque lento, RTO y caudal por ventana (NPTEL S8-P1/P2/P6/P8; "
     "KB = 1000 B declarado)", "OFICIAL", ENL),
    ("EN-17", "A-04", "Sesgo de reloj GPS y posición+sesgo desde seudorrangos (NPTEL S8-P9 con posición "
     "dada; ejemplo resuelto GMU MATH 447 con Newton multivariado: coordenadas y sesgo impresos)", "OFICIAL",
     "tests/test_aero_validacion_oficial_gmu_gps.py"),
    ("EN-18", "A-04", "Cadena Friis de espacio profundo desde el enunciado: ganancia por diámetro/"
     "eficiencia, FSPL y potencia recibida (Toronto Mars Pathfinder X-band: 68.0 dBi, 276.6 dB y "
     "-174.6 dBW impresos a 191×10⁶ km y 8.42 GHz)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_pathfinder.py"),
    ("EN-18b", "A-04", "Margen C/N0 de espacio profundo (G/T, pérdidas y requerida como datos; "
     "sin preset de misión ni de red DSN)", "ORACULO",
     "tests/test_aero_enlace_extendido.py (oráculo float a 1 UA); sin caso oficial"),
    ("EN-19", "A-04", "Latencia de propagación y RTT calculados desde la distancia (d/c y 2d/c, "
     "sin procesado ni cola; Elmasry §6.4: 120/240 ms impresos para GEO)", "OFICIAL",
     "tests/test_aero_validacion_oficial_elmasry_retardo.py"),
    ("EN-20", "A-04", "Presupuesto C/I con interferencia de satélite adyacente usando el patrón de "
     "antena S.465-6 (patrones ya inventariados en A-03)", "PARCIAL",
     "tests/test_aero_enlace_extendido.py (compuesto con oráculo float S.465); sin caso oficial compuesto"),
    ("EN-21", "A-04", "Álgebra dB con comprobación de etiquetas absolutas (DbValue)", "NA",
     "infraestructura de unidades; tests de dominio F8-P5"),
    ("EN-22", "A-04", "Informe SatcomDocument: determinismo, replay y serialización", "NA",
     "arquitectura/presentación; tests de dominio F8-P5"),
    ("EN-23", "A-04", "Traza E0 del balance de enlace (execution/linkbudget.py, segundo camino por G/T) "
     "e interfaz de la calculadora en la página Aeroespacial (sección Balance de enlace de OrbitPanel)", "NA",
     "presentación/arquitectura (criterio NA de A-01: AM-18/AM-19); tests/test_aero_e0_enlace.py y "
     "tests/test_product_link_diagram_panel.py"),
    # ---------------------------------------------------------------- A-05 ruido
    ("RU-01", "A-05", "Densidad de ruido N0 = k·T (Toronto/Sklar Tabla 1: TS = 4106 K -> "
     "N0 = -192.5 dBW/Hz impreso)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_linkbudget.py"),
    ("RU-01b", "A-05", "Potencia de ruido N = k·T·B y disponible a la salida de una cascada "
     "(Univ. Trento Ej.1 Q4: -109 dBW y -121 dBW impresos para B = 10 MHz)", "OFICIAL",
     "tests/test_aero_validacion_oficial_unitn_ruido.py"),
    ("RU-02", "A-05", "Densidad de ruido del receptor desde la figura de ruido NF (NPTEL S3-P4)", "OFICIAL", ENL),
    ("RU-03", "A-05", "Temperatura de sistema con antena, alimentador y receptor (NPTEL S3-P5)", "OFICIAL", ENL),
    ("RU-04", "A-05", "Friis genérica de temperatura equivalente, hasta 8 etapas (primitiva lineal "
     "y entrada en dB por etapas; Univ. Trento Examples_Noise_Figure Ej.2, 3 etapas en dB)", "OFICIAL",
     "tests/test_aero_validacion_oficial_unitn_friis.py"),
    ("RU-05", "A-05", "Factor de ruido en cascada LNB + receptor (NPTEL S3-P7)", "OFICIAL", ENL),
    ("RU-06", "A-05", "Factor Y: ruido de salida desde temperaturas caliente/fría (NPTEL S3-P8; "
     "respuesta oficial gruesa, la identidad salida(T1)-salida(T2) está en el test)", "OFICIAL", ENL),
    ("RU-07", "A-05", "Temperatura de antena por componentes: cielo por absorción, spillover "
     "(fracción x T_suelo), cósmica y Sol (S·Ae/(2k) con el flujo como dato, atenuado por el "
     "patrón según la separación angular antena-Sol), sumadas; flujo RJ de disco con Tb como dato y sin efeméride de flujo", "PARCIAL",
     "tests/test_aero_temperatura_cielo.py, tests/test_aero_componentes_ruido.py y tests/test_aero_temperatura_sol.py "
     "(oráculos float); sin caso oficial (NPTEL S1-P1 sigue excluida)"),
    ("RU-08", "A-05", "Conversiones figura de ruido <-> temperatura equivalente <-> factor (compuestas en "
     "S3-P7, S3-P8 y S7-P9)", "OFICIAL", ENL),
    # ---------------------------------------------------------------- A-06 capa física y acceso
    ("PH-01", "A-06", "Curvas BER exactas (BPSK/QPSK/BFSK/OOK), Eb/N0 requerida por inversión y "
     "entrada/salida en dB de ambas", "ORACULO",
     "tests de dominio F8-P5, oráculo erfinv de QPSK en test_aero_ganancia_codificacion.py y erfc en "
     "tests/test_aero_capa_fisica_extendida.py; sin ejercicio oficial de capa física de satélite (COVERAGE_CATALOG A-06)"),
    ("PH-01c", "A-06", "BER BPSK con combining coherente de canales idénticos y código de "
     "repetición por mayoría (GATE EC 2014 Q51 y 2016 Q49, claves oficiales)", "OFICIAL",
     "tests/test_aero_validacion_oficial_gate_ber.py"),
    ("PH-01b", "A-06", "BER QPSK con Eb/N0 en dB a la entrada del demodulador coherente "
     "(GATE EC 2026 Q44, clave oficial B)", "OFICIAL",
     "tests/test_aero_validacion_oficial_gate2026.py"),
    ("PH-02", "A-06", "Tasa máxima teórica de Shannon C = B·log2(1+SNR) (York CSE3213 Ch.3: "
     "3000 Hz/3162 -> 34,860 bps y 1 MHz/63 -> 6 Mbps impresos)", "OFICIAL",
     "tests/test_aero_validacion_oficial_york_shannon.py"),
    ("PH-02b", "A-06", "Límite de Shannon de Eb/N0 (ln2 ≈ -1.6 dB impreso, Berkeley/Rabaey ec. 1.5)",
     "OFICIAL", "tests/test_aero_validacion_oficial_berkeley_shannon.py"),
    ("PH-02c", "A-06", "C/N requerida por eficiencia espectral para eta finita (inversa de Shannon en dB)",
     "ORACULO", "tests de dominio (eta=1 -> 0 dB en tests/test_aero_capa_fisica_extendida.py); sin caso oficial"),
    ("PH-03", "A-06", "Ganancia de codificación con la curva del código como dato", "PUBLICADA",
     "tests/test_aero_ganancia_codificacion.py (tutorial Langton «Link Budgets», no examen ni norma)"),
    ("PH-03b", "A-06", "Probabilidad de fallo de palabra de un decodificador por distancia "
     "acotada dado el código (binomial; GATE EC 2026 Q63, clave oficial)", "OFICIAL",
     "tests/test_aero_validacion_oficial_gate2026.py"),
    ("PH-04", "A-06", "Ganancia de procesado CDMA: requerida y DS-CDMA (NPTEL S6-P2, S6-P3)", "OFICIAL", ENL),
    ("PH-05", "A-06", "Portadoras FDMA soportadas por un transpondedor (presupuesto por portadora; "
     "NPTEL S6-P4 da la FSPL como dato)", "OFICIAL", ENL),
    ("PH-06", "A-06", "Eficiencia de trama TDMA (NPTEL S6-P5)", "OFICIAL", ENL),
    ("PH-07", "A-06", "Instante de transmisión de ráfaga TDMA con retardo de un salto (NPTEL S7-P5)", "OFICIAL", ENL),
    ("PH-08", "A-06", "Productos de intermodulación de orden impar hasta el 5 (NPTEL S7-P2)", "OFICIAL", ENL),
    ("PH-09", "A-06", "IP3 de salida en cascada, coherente y no coherente (NPTEL S7-P4)", "OFICIAL", ENL),
    ("PH-10", "A-06", "SFDR y back-off de salida libre de espurios (NPTEL S7-P9; el criterio grueso lo "
     "completa una segunda transcripción en float)", "OFICIAL", ENL),
    ("PH-11", "A-06", "Ancho de búsqueda por incertidumbre Doppler y derivas de reloj (NPTEL S7-P3)", "OFICIAL", ENL),
    ("PH-12", "A-06", "ALOHA puro y ranurado: carga ofrecida, throughput, máximo teórico "
     "(en tramas/s) y proporción de slots vacíos (York CSE3213 Winter 2010 Assignment #5 Q1-Q2)", "OFICIAL",
     "tests/test_aero_validacion_oficial_york_aloha.py"),
    ("PH-12b", "A-06", "Intentos esperados sin límite y retardo ALOHA con back-off fijo declarado como dato",
     "PARCIAL", "tests/test_aero_aloha.py y tests/test_aero_capa_fisica_extendida.py (oráculos float); sin caso oficial"),
    ("PH-13", "A-06", "Ancho ocupado de enlace (1+α)·Rs y eficiencia espectral Rb/B con entrada "
     "satcom (directo: la guarda F8-P5 no permite importar comms/pulse)", "PARCIAL",
     "tests/test_aero_ancho_ocupado.py y tests/test_aero_capa_fisica_extendida.py (puntos de definición y dominio); "
     "la pregunta NPTEL S6-P7 está excluida por opciones incompletas"),
    ("PH-14", "A-06", "Saturación TWTA en forma de potencias de Saleh (Toronto ECE422 nota 23: "
     "ganancia nominal 30 dB, Wsat = 35 dBW, salida saturada a Pin = 10 dBW impresa)", "OFICIAL",
     "tests/test_aero_validacion_oficial_toronto_twta.py"),
    ("PH-14b", "A-06", "Saleh en coeficientes AM/AM-AM/PM del amplificador (TWTA) y amplitud de "
     "entrada de compresión de 1 dB", "ORACULO",
     "tests/test_aero_saleh.py (oráculo float, máximo AM/AM y saturación de fase, punto de 1 dB); sin caso oficial"),
    ("PH-15", "A-06", "Preguntas NPTEL excluidas sin modelo justificable: S6-P1 (FDMA con actividad "
     "vocal), S6-P8 (enunciado cortado), S7-P8 (relación IMD3 2:1), S7-P10 (desfase de reloj 45 días)",
     "HUECO", "docs/labs/AEROSPACE_VALIDACION_OFICIAL_NPTEL.md (excluidas con motivo); no se codifica "
     "una regla para el ejercicio"),
    # ---------------------------------------------------------------- A-07 diagramas de enlace
    ("DG-01", "A-07", "Diagrama de enlace v1 (evaluate/to_svg): niveles, C/N, C/N0 y margen; "
     "NPTEL S3-P1 y S3-P6 montados como diagrama (mismos ejercicios, no casos nuevos)", "OFICIAL", DIA),
    ("DG-02", "A-07", "Correspondencia SVG<->modelo (data-block-id = id del bloque) y escape de etiquetas",
     "NA", "propiedad de arquitectura (mismo criterio NA que AT-08/TV-10 en A-01); tests de dominio del diagrama"),
    ("DG-03", "A-07", "Cadena receptora ruidosa v2 y diagrama solo de ruido (Friis en el diagrama); "
     "NPTEL S3-P5 y S3-P7 como diagrama (mismos ejercicios)", "OFICIAL", DIA),
    ("DG-04", "A-07", "Diagrama de transpondedor transparente v3 (evaluate_bent_pipe/bent_pipe_svg); "
     "NPTEL S4-P7 como diagrama (mismo ejercicio)", "OFICIAL", DIA),
    ("DG-05", "A-07", "Fallo cerrado del diagrama: orden de bloques, tipos desconocidos y parámetros",
     "NA", "propiedad de arquitectura (mismo criterio NA que AT-08/TV-10 en A-01); tests de dominio del diagrama"),
    ("DG-06", "A-07", "Interfaz gráfica del diagrama de enlace integrada en la página Aeroespacial "
     "(LinkDiagramPanel dentro de OrbitPanel: evalúa y pinta el SVG del motor)", "NA",
     "presentación (criterio NA de A-01: AM-19/TV-18); tests/test_product_link_diagram_panel.py"),
]