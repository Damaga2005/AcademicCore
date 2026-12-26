# Gate: CI-6 — cierre formal sin CI de GitHub (§8)

Fecha: 2026-12-14 · Spec `docs/labs/CIRCUITS_LAB.md` §8 y §21.2.2 (fila CI-6) ·
Gate previo `GATE-CIRCUITS-LAB-CI6-7.md` (su §6 es la lista de partida).

> Instrucción del usuario (2026-12-14): «haz ci-6 sin ci». Este cierre se hace
> **sin ejecutar la CI de GitHub**, y esa exclusión queda como desviación
> declarada (§4), no como un «cumple».

## 1. Veredicto

**CI-6 se declara cerrada con desviaciones.** El inventario implementable de
§8 que dejaban abiertos los gates CI6-2…CI6-7 tiene implementación y pruebas
con oráculos independientes (§2), y en esta sesión se ha re-verificado el
alcance CI-6 en un worktree limpio desde `793a0c26` (Windows, Python 3.12.10):
1126 pruebas pasan y las 5 de rendimiento de §8.15 cumplen en esta máquina
(§3). Quedan los límites declarados de §4/§5.

El árbol principal de la sesión tenía 291 ficheros con cambios ajenos sin
confirmar (un refactor de nombres en `mathlab/`/`control/`, con un
`SyntaxError` introducido en `circuits/laplace.py:766`); por eso la
verificación y este gate se han hecho en worktree limpio, sin tocar ese
trabajo. Nada de aquí está mergeado al árbol principal.

## 2. Inventario: ítem → evidencia → estado

| Ítem (§8) | Evidencia | Estado |
|---|---|---|
| 8 análisis de `corre` con segundo camino (OP, DC, AC, TRAN, MC, WORST, SENS, PARAM + TF, LAZO, OBJETIVO, OPTIM, NOISE) | gates CI6 (núcleo) y CI6-CIERRE (S6-1…S6-7); re-verificado hoy (§3) | hecho |
| Transitorio BE/TR/BDF2, paso adaptativo, troceado en quiebros, cruces por bisección, continuoión sin reiniciar el integrador | `sim_transitorio`; D2 de CI6-7; hoy | hecho |
| Medidas de forma de onda completas (§8.9.4) | `sim_medidas` (CI6-2) | hecho |
| OP no lineal: `.nodeset`, GMIN/source stepping, varias soluciones, `pnjlim` (apagado por defecto), hipótesis de región como paso VERIFY | `sim_op`, `mna/pnjlim.py` (CI6-2, CI6-5) | hecho |
| AC: Zin/Zout(f), métricas, MF/MG, retardo de grupo, lazo (Tian/Middlebrook), `.tf` | `sim_ac` (CI6-2) | hecho |
| Paramétrico hasta 3, objetivo, optimizador, TEMP | `sim_parametrico` (CI6-2, CI6-5) | hecho |
| MC: leyes completas, LOT/DEV, LHS, histograma, tabla MC/WCA/GUM; WCA por sensibilidad | `sim_mc` (CI6-2) | hecho |
| Fourier/ruido: ventanas, THD+N, SINAD/ENOB, IMD; ruido en `corre` | `sim_fourier`, `ruido_circuito` (CI6-2) | hecho |
| Cola en hilo aparte, parciales, cancelación/plazo (AC-SIM-003/004), reanudación de **todos** los análisis, botón «arreglar» (AC-SIM-001/002/005/006) | `application/simulacion_cola`, `ui/simulacion_cola`, `sim_control`, `sim_arreglos` (CI6-5, CI6-6, CI6-7) | hecho |
| Informe (`SimulationReport`) enlazado a ejercicio/tema/maestría, guardado en BD (migración 026) y creado desde la UI | `application/simulacion_maestria`, `PanelEnlaces` (CI6-5…CI6-7) | hecho |
| Línea `Z`: motor rápido y exacto, todos los análisis, con pérdidas (con/sin distorsión), NF, ruido por Twiss, SPICE T/LTRA | `mna/linea.py`, `mna/rapido.py`, `ac/problem.py` (CI6-6, CI6-7) | hecho, con los límites de §5 |
| Régimen permanente por disparo: continua, discontinua (Gear; con TR oscila → AC-SIM-006), con líneas, ondas periódicas o con límite | `sim_transitorio.estacionario` (CI6-6, CI6-7) | hecho, con los límites de §5 |
| Corpus §8.13: 67 circuitos + convertidores conmutados (buck/boost, diodo) + línea LC | `test_circuits_ci6_corpus.py`, `_corpus_conmutados.py` | hecho |
| T8-1…T8-10 | tabla de CI6-2 §4 (T8-11 es de CI-7/CI-16) | hecho en esos casos |
| Gummel-Poon **estático** (VAF, VAR, IKF, IKR, ISE/NE, ISC/NC) y RBM/IRB | entró el 2026-12-10/11 en `mna/bjt.py` (fuera ya de la lista de CI6-7 §6.0); pruebas `test_circuits_mna_bjt_early.py`, `test_circuits_spice_bjt_rbb.py` | hecho |
| Rendimiento §8.15 | medido hoy en esta máquina (§3.2) | cumple (en lineales; ver §4) |

## 3. Comprobaciones ejecutadas hoy (2026-12-14)

Worktree limpio desde `793a0c26`, Windows, Python 3.12.10, `Qt offscreen`.
**No es CI de GitHub ni suite completa.**

| Orden | Resultado |
|---|---|
| `python -m pytest -q -p no:cacheprovider -o addopts='' tests/ -k ci6 -m 'not external and not slow and not perf' -n 4` | **1126 passed, 2 skipped** (830,8 s) |
| `python -m pytest -q -p no:cacheprovider -o addopts='' -m perf tests/test_circuits_ci6_perf.py -s` | **5 passed**: OP `solve_linear_dc` 9,9 ms; OP por `corre` sellado 13,7 ms; AC 200×100 0,108 s; transitorio 10⁴×50 0,89 s; MC 10³×50 0,45 s (umbrales sin tocar) |
| `python -m pytest -q -p no:cacheprovider -o addopts='' -m external tests/test_circuits_ci6_ngspice.py tests/test_circuits_ci6_linea_spice.py` | **13 skipped**: ngspice no está instalado en esta máquina; no ejecutado hoy |

La evidencia con ngspice 42 sigue siendo la de los gates CI6-2…CI6-7
(OP/AC/TRAN y línea: LTRA, 1,8·10⁻⁴ V; CA 19/19 frecuencias). No se ha vuelto
a medir en Linux/3.13 ni en el «equipo de referencia» abstracto del spec; sí
en esta máquina.

## 4. Desviaciones y decisión sobre §8.15 no lineal (CI6-7 §6.1)

1. **Sin CI de GitHub**, por instrucción expresa. El pipeline remoto no se ha
   ejecutado; la suite completa (35k pruebas) tampoco se ha pasado hoy: solo
   el alcance CI-6 de §3.
2. **§8.15 con no lineales grandes — decisión de cierre (2026-12-14):** no se
   añade ninguna dependencia (D11/D13 ya decididas). Los objetivos se miden
   con `test_circuits_ci6_perf.py` sobre circuitos lineales —el OP de
   100 nodos del spec es lineal por definición, y AC/transitorio/MC usan el
   dominio lineal del motor rápido—. Los circuitos no lineales grandes
   (>≈50 nodos) quedan en el motor exacto en `Decimal`: **sin garantía de
   tiempo** a ese tamaño. Es un límite declarado, no un «cumple».
3. **Gummel-Poon con cargas** (CJE/CJC/TF… en transitorio y pequeña señal) y
   **MOSFET nivel 2**: siguen sin implementar en el motor MNA. La decisión D10
   los deja como ampliables por `.model` sobre el nivel de aula
   (Ebers-Moll/GP estático y MOS nivel 1), y son modelos de dispositivo de
   CI-9 (§9/§10), no de la orquestación de simulación de §8. Quedan como
   límites declarados de este cierre y trabajo de CI-9.
4. ngspice no ejecutado hoy (13 skipped, §3).
5. Ajeno a CI-6: `test_el_documento_generado_esta_al_dia` (matriz trazable)
   ya fallaba en `793a0c26` limpio, sin los cambios de este gate (deriva en
   filas CI-AN); no se ha regenerado aquí. `test_architecture.py` y
   `test_f4_security.py` sí pasan con este gate.

## 5. Lo que este gate no prueba

- Que el disparo converja en general, ni que los tramos de línea con
  distorsión sean exactos (aproximación comprobada contra el doble de tramos
  y contra la línea distribuida en régimen senoidal; CI6-7 §3).
- La línea multiconductor, la dispersión de líneas planares y R(f) por efecto
  pelicular: fuera del alcance de CI-6 (spec §5/§11; CI-10).
- La exportación de la línea con pérdidas contrastada con ngspice en esta
  sesión: la evidencia es la del 2026-12-02 (CI6-7 §3).
- La UI se prueba sin pantalla (Qt `offscreen`).
- Que nada de §8 sea correcto fuera de los circuitos y casos nombrados.


## 6. Adenda 2026-12-14 (posterior al cierre, misma sesion)

Lo que quedaba como limite declarado en §4 se implemento despues, en la
rama `gp-cargas` (commits encadenados sobre este gate):

- **§4.3 (GP con cargas) CERRADO**: cargas de union del BJT (CJE/CJC/TF/TR)
  y del diodo (TT/CJO) en el transitorio exacto y el rapido, y en la AC de
  ambos caminos. Formulas contra integracion mpmath; transitorio contra
  ngspice 47 real (`external`: GP y diodo en match; rapido-vs-exacto a
  3e-6 V de nivel motor, 0,0028 V por corre a h=2 ns en el flanco).
- **MOS2 DC (subconjunto ngspice) CERRADO en lo implementado**: puerto de
  `mos2load.c` (movilidad UEXP/UCRIT, VMAX de Baum por la cuartica, gamma
  de canal corto XJ, NSUB->Phi/Gamma/Xd, eta de DELTA) validado contra
  ngspice en barridos (peor error relativo 3e-5). Puerto flotante propio
  en el rapido (sin puente Decimal). Siguen **rehusados** (fallo cerrado,
  no en silencio): NFS > 0, diodos de sustrato IS/JS > 0 y capacidades
  de Meyer en el transitorio MOS (este motor es estatico en MOS, como L1).
- **§4.2 (§8.15 no lineal) implementado y medido**: MC 1000/50 = 4,8 s
  (cumple <5), TRAN 10^4/50 por corre = 7,1 s (no cumple <2), AC 200/100
  = 0,86 s (no cumple <0,3) en esta maquina; las tres como puertas `perf`
  con los umbrales del spec, sin relajar. La decision de §4.2 queda
  superada por la implementacion; lo que queda abierto es el tiempo.
- **Suite completa por bloques** (solo queda el bloque a-h en curso al
  escribir esto): i-p, 7494 passed y 1 fallo ajeno a circuits
  (`test_product_windows::test_go_menu_complete`); q-z, 1203 passed y
  1 fallo ajeno (`test_theme_no_hex` en aero_advanced.py). Sin fallos en
  el alcance de circuits en esos bloques. La matriz trazable se regenero
  (§4.5 cerrado: el test pasa). ngspice 47 quedo alineado en la region
  inversa ISR (la 42 saltaba a la cola sin el termino).


## 7. Adenda 2026-12-15 (sustrato y subumbral MOS2)

- **Diodos de sustrato MOS2 (IS/JS) CERRADO**: corrientes B-D/B-S en
  `mos_terminal_currents`/`mos_jacobian` (Decimal) y en el flotante,
  mapeo SPICE (JS x Ad/As o IS, defecto ngspice 1e-14) y exportacion.
  Validado contra ngspice 47 en corte con directa en ambas uniones,
  con JS y por tensiones de nodo en PMOS. La diferencia residual en
  inversa es el gmin de ngspice (1e-12), omitido como en el resto del
  motor. Hallazgo colateral: el puerto devolvia gmbs en marco LVBS y
  el tuple compartido espera el marco VSB (signo cambiado en efecto
  cuerpo); corregido en Decimal y flotante, verificado por FD y
  contra los @gm/@gds/@gmb de ngspice.
- **Rama subumbral + NFS CERRADO**: von desplazado por estados
  superficiales rapidos (xn/argg de mos2load.c), vgsx = MAX(lvgs, von)
  en Grove/Baum y rama exponencial subumbral, en Decimal y flotante.
  Validado contra ngspice 47 en barridos debiles (ID a ~1e-3 relativo
  mas el gmin; gm/gds/gmb identicos a 6 digitos: las derivadas de C en
  subumbral son aproximadas y el FD difiere ~2-9% de ellas, no del
  puerto). Bug colateral corregido: _Unit mal construido al importar
  capacidades/areas MOS2 (fallaba con AD/AS o CGSO en tarjeta).
- **Suite local**: grupo a-h/g1 terminado (4452 passed, 5 fallos
  ajenos de Aero/orbital, sin tocar); grupo b cortado por timeout al
  77% sin veredicto completo. Siguen abiertos: cargas de Meyer en
  transitorio MOS (estatico), CJSW, XTF, tiempos TRAN/AC y la CI de
  GitHub.


## 8. Adenda 2026-12-15 (II): CJSW y XTF

- **CJSW del diodo CERRADO**: segundo término de deplexión lateral
  (CJSW×PJ, VJSW/MJSW con defecto ngspice 1/0.33, mismo FC) en el
  transitorio exacto y el rápido flotante y en la AC de ambos caminos,
  con mapeo SPICE en importación (PJ de instancia o de tarjeta; sin PJ,
  ngspice multiplica por 0 y no hay término) y exportación. Validado
  contra ngspice 47 en transitorio a nivel de motor (error de flanco
  0,026 V a h=2 ns, convergente con h: truncación) y rápido-vs-exacto
  a 1e-3 V; AC rápido idéntica a la exacta (~1e-13 dB en el sonda).
  Bug colateral corregido en las variantes de diodo (Cjsw no llegaba a
  `DiodeVariantParams`) y un test preexistente de `ci4_dinamica`
  (CJO negativo: ahora avisa «parte dinámica no importada» en vez de
  perder el aviso; fallaba ya en el commit de cargas CJO).
- **XTF/VTF/ITF del GP CERRADO en transitorio**: dependencia de Tf con
  VBC (ovtf = 1/(1,44·VTF), factor literal de bjttemp.c) y con la
  corriente (ITF×AREA), incluido 1/qb, en Decimal y flotante; término
  cruzado dQbe/dVbc (geqcb de bjtload.c) sellado en los jacobianos
  transitorios exacto y rápido. Oráculos: FD de Qbe/Qbc contra las
  capacidades analíticas (rel ~1e-12) y nivel de carga contra ngspice
  47 (`@q1[qbe/qbc/cqbe/cqbc]` en AC: coincidencia a 6-7 dígitos con
  la Vt de ngspice; con 25.85 mV la diferencia es la de la propia Vt).
  En transitorio completo el error frente a ngspice es el de
  truncación de conmutación (0,045-0,11 V con/sin XTF: el control sin
  XTF da el mismo orden). **AC con XTF: no soportada declarada** en
  ambos caminos (desde 2026-12-26 sí se calcula, contra ngspice 42 en
  `tests/test_circuits_uniones_ngspice.py`; lo que sigue es de su fecha)
  (INVALID con diagnóstico en la exacta; el rápido cae
  a ella): el término cruzado no tiene sello de dos terminales en la
  pequeña señal actual. PTF (exceso de fase) sigue rehusado en AC.

## 9. Adenda 2026-12-15 (III): rendimiento §8.15 tras optimizar el rapido

Optimizaciones sin cambio de resultados (mismo residuo verificado, mismos
pivotes): preparacion de dispositivos cacheada por identidad en `evalua`
(constantes del diodo precomputadas), omision de los bloques del jacobiano
cuando la LU esta congelada (se reconstruyen al refactorizar), caches de
uniones pnjlim/gmax/prep, `factoriza` con una sola pasada de candidatos por
columna y un solo lookup en la eliminacion, y `map`-based max/isfinite.

Medido en esta maquina (2026-12-15, por `corre`): **AC 200/100 = 0,29 s
CUMPLE < 0,3** (antes 0,86 s); MC 1000/50 sigue cumpliendo (< 5 s);
**TRAN 10^4/50 = 5,4 s sigue sin cumplir < 2 s** (antes 7,1 s; el motor a
nivel de paso bajo de ~6,9 s a ~3,1 s por 10^4 pasos TR perfilado). La
puerta TRAN queda fallando con el umbral del spec intacto: cerrarla
exigiria cambiar la verificacion de residuo del Newton flotante (hoy cada
paso evalua el residuo dos veces), lo que no se hace por rendimiento.


## 10. Adenda 2026-12-15 (IV): cargas Meyer MOS2 y clamp de vdsat

- **Meyer + uniones MOS2 en transitorio CERRADO** (exacto y rapido): puerto
  de DEVqmeyer (devsup.c) y de las cargas de deplexion B-D/B-S de
  mos2load.c, con la actualizacion incremental de ngspice
  (Q = Qprev + (V-Vprev)*(C(x)+C(previo)+solape); arranque TRANOP
  (2C+solape)*V), sellos de carga en los jacobianos de ambos motores y
  continuidad entre trozos (dyn_qm / dyn_qf). El MOS de nivel 1 sigue
  estatico en transitorio (declarado). Oráculos: capacidades Meyer
  contra `@m1[cgs/cgd/cgb]` de ngspice (2*C+solape a ~0,1-0,5%);
  transitorio exacto contra ngspice (flancos suaves de 100 ns: error
  0,039 V en el drenador, truncacion BE); rapido-vs-exacto a 6e-7 V.
  **AC con Meyer**: 2*C(x)+solape en el OP en la pequena senal exacta y
  en la matriz rapida (el factor 2 es el estado0+estado1 de mos2load
  en modo AC, medido en ngspice).
- **Clamp de vdsat coherente**: cuando la vdsat de Grove se recorta a 0,
  las derivadas dsdvgs/dsdvbs se anulan (como en la rama argv<=0) en
  ambos puertos. ngspice deja las derivadas sin anular tras MAX(vdsat,0)
  (su gm sale negativo ahi, medido: -3,6e-5 en el sonda historico); su
  Newton lo tolera por tolerancia de actualizacion y el nuestro exige
  descenso de residuo, con lo que el transitorio Meyer no convergia en
  el flanco (W=100 um, h=2 ns DIVERGED -> COMPLETED tras el arreglo).
  Desviacion declarada: en esa region de clamp, nuestro gm AC es 0
  donde ngspice reporta el artefacto negativo.
- Limitacion fetlim de ngspice (DEVfetlim) portada al Newton del driver
  exacto para los MOS con cargas (alpha inicial acotado en VGS/VGD).


## 11. Adenda 2026-12-15 (V): PTF en AC

- **Exceso de fase PTF CERRADO en AC**: factor de fase sobre gm,
  gm' = (gm+go)*exp(-j*omega*tau) - go con tau = PTF(rad)*TF (como
  bjtacld.c), en la pequena senal exacta (Decimal, ambos sitios de
  sellado: matriz y auditoria de corrientes) y en la matriz rapida
  (bloques del evalua y del contraste Decimal). Validado contra
  ngspice 47: magnitud en dB identica a 0,0000 dB en los puntos
  muestreados (TF=1 ns, PTF=90, hasta 1 GHz).
- **Transitorio con PTF: no modelado declarado**: el exacto devuelve
  INVALID con diagnostico y el rapido rehusa (NoSoportado) cayendo al
  exacto. La aproximacion de Weil en tiempo de ngspice no esta
  portada (quedaria como trabajo futuro si se necesita).
- Exportacion nativa del BJT: la tarjeta ahora incluye las cargas
  (TF/TR/CJE/VJE/MJE/CJC/VJC/MJC/FC/XTF/VTF/ITF/PTF), antes ausentes.


## 12. Adenda 2026-12-15 (VI): Meyer de nivel 1

- **Meyer MOS nivel 1 CERRADO** (transitorio exacto/rapido y AC): con
  TOX explicito en tarjeta (sin TOX, ngspice anula el factor de oxido y
  no hay cargas Meyer), von1 con la expansion linealizada de
  mos1load.c (sarg distinto del de MOS2), vdsat1 = max(vgst, 0) y el
  mismo DEVqmeyer. Parametros Tox/W/Le opcionales en el extractor L1
  (grupo completo o nada); la tarjeta .MODEL con TOX los siembra desde
  la instancia. Oráculos: capacidades contra `@m1[cgs/cgd/cgb]` de
  ngspice 47 (NMOS y PMOS, todos los digitos impresos: 2*C+solape);
  transitorio exacto contra ngspice (BE h=1 ns, flancos suaves: error
  de truncacion < 0,05 V en el drenador); rapido-vs-exacto a 6e-7 V.
  Sin TOX el nivel 1 sigue estatico en transitorio, como hasta ahora
  (declarado en el extractor y en la dinamica AC).


## 13. Adenda 2026-12-15 (VII): sustrato de nivel 1 y suite completa

- **Diodos de sustrato MOS nivel 1 CERRADO**: mismos terminos IS/JS de
  ngspice (defecto IS=1e-14 al importar, JS*Ad/As si hay superficies) en
  corrientes terminales, jacobiano y AC de ambos caminos, con
  parametros Isbd/Isbs/Vt opcionales en el extractor L1. Validado
  contra ngspice 47 (defecto e IS=1e-12: corrientes identicas a 6
  digitos) y rapido-vs-exacto en OP con el diodo en directa.
- **Suite completa de Circuits** (`-k circuits`, arbol mergeado): ver el
  resultado al cierre de esta adenda en el log de la sesion; los fallos
  conocidos ajenos a estos cambios son la puerta perf TRAN (5,4 s > 2 s,
  §9) y la tolerancia 2e-8 de la cola inversa con ngspice 47 (medido
  4,9e-8; preexistente en el commit de cierre CI-6).


## 14. Adenda 2026-12-15 (VIII): cargas de union del JFET

- **Cargas CGS/CGD del JFET CERRADO** en el transitorio exacto y el
  rapido (deplexion con el exponente fijo 1/2 de jfetload.c, mismo FC
  formal que el diodo) y en la AC (nativa y rapida; la ruta por
  `dinamica` ya existia). Parametros Cgs/Cgd/Fc opcionales con Pb
  (defecto 1 V en tarjeta al importar; en nativo, Pb explicito). La
  ruta AC por metadatos conserva su desviacion previa: usa la M de la
  tarjeta donde ngspice usa 1/2 fijo (documentado en su test).
  Oráculos: transitorio exacto contra ngspice 47 (BE 5 ns, flancos de
  100 ns: 0,016 V) y rapido-vs-exacto a 2e-4 V.
- Nota de suite: `test_punto_de_trabajo_coincide_con_ngspice
  [n_ignorado_por_ngspice]` ya fallaba antes de estos cambios (en el
  arbol mergeado de la sesion anterior): ngspice 47 difiere del 42 en
  el tratamiento de N en el JFET; queda registrado, no tocado aqui.


## 15. Adenda 2026-12-15 (IX): derivaciones de tarjeta en nivel 1

- **KP derivado de U0·Cox y PHI/GAMMA/VTO derivados de NSUB CERRADO**
  en el importador de nivel 1 (mos1temp.c): con TOX en tarjeta, KP =
  U0·1e-4·Cox·W/Leff si falta (U0 por defecto 600), PHI =
  max(2·Vt·ln(NSUB/Ni), 0,1), GAMMA = sqrt(2·epsSi·q·NSUB)/Cox y VTO por
  puerta de polisilicio (TPG) con termino NSS en la tension de banda
  plana, cada uno solo si no viene en tarjeta. Sin TOX no hay
  derivacion (como en ngspice) y los parametros previos se siguen
  rehusando/avisaando segun el caso. Oráculos: corrientes contra
  ngspice 47 a 2e-8 (KP derivado) y 3e-5 (derivaciones NSUB, NMOS y
  PMOS en magnitud).


## 16. Adenda 2026-12-15 (X): suite completa de Circuits por tercios

La suite `test_circuits_*` (602 ficheros) no cabe en el timeout de una
sola corrida en esta maquina; se ejecuto en tres tercios secuenciales
(`-n 4`, arbol mergeado de la sesion, con merges ff entre tercios):

- **Tercio 0**: 4637 passed, 22 failed, 6 errors de invocacion.
- **Tercio 1**: 5152 passed, 116 failed, 7 errors (72 del diferencial
  por el literal `ngspice` en Windows, ya corregido a `ngspice_con`).
- **Tercio 2**: 4778 passed, 13 failed, 7 errors.

Clasificacion de los fallos (verificados uno a uno en directo cuando
hacia falta): los de expectativas obsoletas por las adendas de esta
sesion (ci4 PTF/TOX, tramos, vaciamiento) estan corregidos y verdes en
directo; los ci16 de separadores/rutas Windows, corregidos; los de
temporizacion (puertas de 50 ms y perf bajo carga xdist) pasan en
directo sin competencia. Quedan, preexistentes y ajenos a esta sesion:
la puerta perf TRAN (5,4 s > 2 s, §9), la tolerancia 2e-8 de la cola
inversa con ngspice 47 (medido 4,9e-8; 3 tests + 2 de sensibilidad de
la misma familia), el caso N del JFET con ngspice 47 (§14) y los
simbolicos de Windows sin privilegio (4 tests). Los errores de
importacion por ficheros explicitos (`No module named 'tests'`) son
un artefacto de esa invocacion: en modo directorio esos ficheros
recogen y pasan. Matriz trazable e inventario de familias
regenerados con sus propios generadores en esta sesion.


## 17. Adenda 2026-12-15 (XI): PTF en transitorio (Weil)

- **PTF en transitorio CERRADO**: la aproximacion de Weil de bjtload.c
  (estado lagged S_new = cc_weil + cex/qb, actualizacion incremental
  con delta/deltaOld) en el transitorio exacto (dyn_qp con siembra
  TRANOP, continuacion entre trozos y sellos cruzados en el jacobiano)
  y en el rapido flotante (dyn_qp_f con la misma recurrencia, aportes
  y bloque cruzado en el Newton). tau = PTF(rad)*TF, como en AC.
  Oráculos: exacto contra ngspice 47 (BE 0,5 ns: 0,061 V, misma
  truncacion que el control sin PTF, 0,069 V) y rapido-vs-exacto a
  4,3e-4 V. Ya no queda ningun limite declarado de PTF: ni AC ni
  transitorio lo rehusan.
- Con esto, los limites declarados abiertos de las adendas anteriores
  se reducen a: la puerta de rendimiento TRAN (5,4 s > 2 s, §9) y la
  CI de GitHub (no ejecutada por instruccion expresa).


## 18. Adenda 2026-12-15 (XII): puerta TRAN intentada (sigue sin cumplir)

Sobre la optimizacion de §9 se anadieron, con regresion verde
(rapido_no_lineal + cargas GP/diodo/JFET/MOS2, 37 passed en la corrida
de esta adenda): residuo G*x con `map`/`mul` en C, `evalua` con
preparacion cacheada (ya en §9), aceptación por delta en el Newton del
transitorio (solo con LU congelada, paso completo y correccion
<= 1e-7*escala con residuo previo <= 1e-6 de escala; desviacion
documentada en el docstring: el punto aceptado queda a O(delta) del
verificado, y el contraste TR/TR-2 de `corre` sigue acotando la
trayectoria) y OP congelado solo en modo estado (arranque en caliente
entre trozos; el OP frio sigue sin congelar porque convergia mucho
mas lento: 126 iteraciones medidas en el circuito AC de la puerta).

Medido en esta maquina (2026-12-15): motor TR 10^4 pasos = 1,28 s
(antes 1,76 s tras §9); `corre` TRAN 10^4/50 = 5,14 s (TR 1,28 + TR/2
2,56 + overhead de troceado/ensamblado/contraste ~1,3 s). **La puerta
sigue sin cumplirse (5,14 s > 2 s)** con el umbral del spec intacto:
bajar de 2 s exigiria vectorizar con una dependencia nueva (numpy/
scipy, decision D11/D13 en contra) o aceptar pasos sin verificar de
forma mas amplia, lo que no se hace. La AC (0,29 s) y la MC (< 5 s)
siguen cumpliendo.


## 19. Adenda 2026-12-15 (XIII): merge a main (PR #304)

El trabajo de las adendas §6-§18 se publico en la **PR #304** y se
mergeo a `main` (merge commit `db0272cb`, 2026-12-15) **sin CI remota,
por instruccion expresa del usuario** (excepcion aprobada en §17/§18).
La rama del PR fue limpia desde `origin/main` con cherry-pick de los
49 commits de Circuits (conflictos solo en `CHANGELOG.md`, resueltos
conservando ambas entradas); verificado en esa rama exacta antes del
merge (bateria dirigida de 191 tests; solo las dos puertas de
rendimiento en rojo) y en el arbol mergeado (45 passed de MOS2/GP/JFET).
La verificacion completa por tercios (§16) es del arbol de sesion
previo al merge, con los merges intermedios ya declarados alli.
